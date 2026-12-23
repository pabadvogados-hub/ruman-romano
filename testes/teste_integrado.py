# -*- coding: utf-8 -*-
"""Teste integrado: cada área entra pelo WEBHOOK do WhatsApp e percorre o caminho inteiro, offline.

Com IA falsa (sem rede, sem Claude), Z-API falsa (nada sai de verdade) e banco temporário:
  - webhook -> recepção identifica a área -> agente da área -> decisão com motivo (agentes_ia_decisoes);
  - card no quadro da área, desfecho, painel (número igual ao tamanho da lista);
  - card em Contratação -> lote e pasta do cliente; card 'Assinado' com ficha -> rascunho de cobrança na
    conta do sócio da área (e não na do outro);
  - mensagem jurídica fica presa na fila de aprovação e não sai; só um sócio aprova;
  - cliente (papel clientes) cai no agente de clientes; SAIR entra na lista de bloqueio da abordagem;
  - aviso de recesso sai junto com a resposta da área quando a recepção já passou o caso.

Rode da raiz:  python testes/teste_integrado.py
"""
import asyncio
import os
import sqlite3
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _apoio import app_teste, fim, ok, fora_do_recesso, historico  # noqa: E402
from pathlib import Path as _P  # noqa: E402  (banco temporario, IA e rede falsas)

PASTA_DOCS = tempfile.mkdtemp(prefix='esc_docs_teste_')
os.environ['ESC_DOCUMENTOS_DIR'] = PASTA_DOCS
os.environ['NUCLEO_ALVARA_ON'] = '1'
os.environ['CRON_TOKEN'] = 'cron-teste-123'

from app.config import settings, caminho_sqlite  # noqa: E402
from app import claude_plano  # noqa: E402
from app.whatsapp import zapi  # noqa: E402
from app.routers import atendimento as AT  # noqa: E402
from app.agentes_ia import recesso as RS  # noqa: E402

settings.WEBHOOK_SECRET = 'segredo-webhook-teste'
SEGREDO = settings.WEBHOOK_SECRET

# ------------------------------------------------------------------ IA falsa e Z-API falsa
ESTADO = {'recepcao_area': '', 'resposta_area': None, 'chamadas': []}
ENVIADOS = []           # (telefone, texto) que realmente sairiam pelo WhatsApp
NOMES = {'Assistente da recepção': 'recepcao', 'Assistente de clientes': 'clientes', 'Clara': 'previdenciario',
         'Renata': 'trabalhista', 'Otávio': 'bancario', 'Lívia': 'maternidade', 'Helena': 'alvara',
         'Marcos': 'imobiliario'}


def _tag(texto, cliente='', rascunho='', ficha=''):
    return ('<cliente>%s</cliente>\n<rascunho>%s</rascunho>\n<ficha>%s</ficha>' % (cliente, rascunho, ficha))


class _Bloco:
    type = 'text'

    def __init__(self, t):
        self.text = t


class _Resp:
    def __init__(self, t):
        self.content = [_Bloco(t)]
        self.stop_reason = 'end_turn'


class _Msgs:
    def create(self, **kw):
        system = kw.get('system') or ''
        ESTADO['chamadas'].append(system[:60])
        for nome, chave in NOMES.items():
            if ('Você é %s,' % nome) in system:
                break
        else:
            chave = 'outro'
        if chave == 'recepcao':
            texto = _tag('', 'Entendi, vou te passar para a equipe certa.', '',
                         'area=%s' % ESTADO['recepcao_area'])
        elif chave == 'clientes':
            texto = _tag('', 'Ainda não há novidade. A equipe segue acompanhando e responde por aqui.', '',
                         'precisa_equipe=nao')
        else:
            r = ESTADO['resposta_area'] or {}
            texto = _tag('', r.get('cliente', 'Entendi. Me conta mais sobre o caso.'), r.get('rascunho', ''),
                         r.get('ficha', 'nome=Cliente Teste\nresumo=caso de teste'))
        return _Resp(texto)


class FakeAnthropic:
    def __init__(self, origem=None, **_):
        self.messages = _Msgs()


claude_plano.Anthropic = FakeAnthropic
claude_plano.perguntar_json = lambda *a, **k: {'ok': True, 'motivo': ''}   # revisão por IA: sempre aprova no teste
zapi.enviar_texto = lambda numero, tel, texto, remetente=None: (ENVIADOS.append((tel, texto)) or True, 'msg')
zapi.marcar_lido = lambda *a, **k: None
zapi.digitando = lambda *a, **k: None
AT._tempo_de_digitacao = lambda texto: 0.0
fora_do_recesso()   # o calendario real esta em recesso (18/12 a 10/01): cada bloco liga o relogio quando precisa


# ------------------------------------------------------------------ utilidades
def banco():
    return sqlite3.connect(caminho_sqlite())


def conversa_de(tel):
    con = banco()
    try:
        row = con.execute('SELECT id, pipeline_id, etapa, tag, produto, numero_id FROM wa_conversas '
                          'WHERE contato_telefone = ? ORDER BY id DESC LIMIT 1', (tel,)).fetchone()
    finally:
        con.close()
    return row


def decisoes_de(conv_id):
    con = banco()
    try:
        return con.execute('SELECT agente, area, resultado, motivo, revisao, com_resposta FROM agentes_ia_decisoes '
                           'WHERE conversa_ref = ? ORDER BY id', (str(conv_id),)).fetchall()
    finally:
        con.close()


def webhook(c, numero_id, tel, texto, nome='Cliente Teste', mid=None):
    corpo = {'phone': tel, 'fromMe': False, 'text': {'message': texto}, 'senderName': nome,
             'messageId': mid or ('m-%s-%d' % (tel, len(texto) + int(datetime.utcnow().timestamp() * 1000) % 100000))}
    r = c.post('/api/atendimento/webhook/%d/%s' % (numero_id, SEGREDO), json=corpo)
    return r


def cabecalho(email, papel='admin'):
    from app.security import criar_token
    return {'Authorization': 'Bearer %s' % criar_token(email, papel, email)}


def criar_numero(c, admin, nome, papel, socio, telefone='5511900000000'):
    r = c.post('/api/atendimento/numeros', headers=admin, json={
        'nome': nome, 'telefone': telefone, 'atende_ia': True, 'agente': 'atendimento',
        'socio': socio, 'papel': papel})
    assert r.status_code in (200, 201), (r.status_code, r.text[:200])
    return r.json()['id']


def painel_bate(c, admin, indicador):
    """O número do painel é o tamanho da lista que ele abre."""
    res = c.get('/api/painel-areas/resumo?dias=7', headers=admin).json()
    n = res['comercial'][indicador]['n']
    lst = c.get('/api/painel-areas/lista?grupo=comercial&indicador=%s&dias=7' % indicador, headers=admin).json()
    return n, lst.get('n'), len(lst.get('itens') or [])


with app_teste() as (c, admin):
    elaine_h = admin                                   # admin id 1 = Dra. Elaine (equipe.json)
    daniel_h = cabecalho('daniel@teste.local')
    # Dr. Daniel precisa existir como usuario de id 2 (equipe.json); cria pelo seed antes de qualquer chamada
    from seed_admin import criar_ou_atualizar
    asyncio.run(criar_ou_atualizar('Dr. Daniel Romano', 'daniel@teste.local', 'senha-de-teste-123', papel='admin',
                                   financeiro=True))
    equipe_h = cabecalho('equipe@teste.local', 'usuario')
    asyncio.run(criar_ou_atualizar('Equipe Teste', 'equipe@teste.local', 'senha-de-teste-123', papel='usuario',
                                   financeiro=False))

    n_comercial = criar_numero(c, admin, 'Comercial Elaine', 'comercial', 'elaine', '5511911111111')
    n_daniel = criar_numero(c, admin, 'Comercial Daniel', 'comercial', 'daniel', '5511922222222')
    n_clientes = criar_numero(c, admin, 'Clientes Daniel', 'clientes', 'daniel', '5511933333333')

    print('Cada área entra pelo webhook')
    casos = [
        ('maternidade', 'Lívia', 'Estou grávida e fui mandada embora', 'Sinto muito. Quantas semanas você tem?'),
        ('previdenciario', 'Clara', 'O INSS negou meu auxílio doença', 'Entendi. Você tem o comunicado da negativa?'),
        ('trabalhista', 'Renata', 'Fui mandado embora sem receber nada', 'Quando foi a demissão?'),
        ('bancario', 'Otávio', 'O banco vai pegar meu carro, veio a busca e apreensão', 'Quando o carro foi apreendido?'),
        ('alvara', 'Helena', 'Preciso de alvará para viajar com meu filho', 'Qual a idade da criança?'),
        ('imobiliario', 'Marcos', 'Quero quitar o financiamento do meu imóvel', 'Você tem o contrato?'),
    ]
    convs = {}
    for area, _robo, frase, resposta in casos:
        n_id = n_daniel if area in ('bancario', 'alvara', 'imobiliario') else n_comercial
        tel = '5511900%05d' % (len(convs) * 111 + 1)
        ESTADO['recepcao_area'] = area
        ESTADO['resposta_area'] = {'cliente': resposta, 'ficha': 'nome=Cliente %s\nresumo=%s' % (area, frase)}
        ENVIADOS.clear()
        r = webhook(c, n_id, tel, frase, nome='Cliente %s' % area)
        ok(r.status_code == 200, '%s: webhook aceito (%s)' % (area, r.status_code))
        conv = conversa_de(tel)
        ok(conv is not None, '%s: card criado no CRM' % area)
        if conv is None:
            continue
        convs[area] = (conv[0], tel)
        dec = decisoes_de(conv[0])
        ok(len(dec) >= 1, '%s: decisão registrada em agentes_ia_decisoes' % area)
        if area == 'imobiliario':
            ok(dec and dec[-1][2] == 'humano' and 'desligad' in dec[-1][3],
               'imobiliario desligado: vai para a equipe com motivo, sem chamar o agente')
        else:
            ok(dec and dec[-1][1] == area, '%s: a área da decisão é %s' % (area, area))
            ok(dec and bool(dec[-1][3]), '%s: desfecho com motivo gravado' % area)
            ok(any(t == tel for t, _ in ENVIADOS), '%s: a resposta chega ao WhatsApp (Z-API falsa)' % area)
        ok(bool(dec) and dec[-1][2] in ('em_triagem', 'qualificado', 'desqualificado', 'humano'),
           '%s: resultado é um dos quatro desfechos' % area)

    print('Painel bate com a lista')
    for indicador in ('chegaram', 'desqualificados', 'qualificados'):
        n, n_lista, tam = painel_bate(c, admin, indicador)
        ok(n == n_lista == tam, 'painel %s: número %d = lista %d = itens %d' % (indicador, n, n_lista, tam))

    print('Card em Contratação: lote e pasta')
    if 'trabalhista' in convs:
        cid, tel = convs['trabalhista']
        r = c.post('/api/atendimento/conversas/%d/etapa' % cid, headers=admin,
                   json={'etapa': 'Fechou! Boas-vindas e Documentos', 'pipeline_id': 20})
        ok(r.status_code == 200, 'trabalhista: card movido para Contratação (%s)' % r.status_code)
        con = banco()
        lote = con.execute("SELECT id, status, pasta FROM documentos_ia_lotes WHERE criado_por = ?",
                           ('card:%d' % cid,)).fetchone()
        con.close()
        ok(lote is not None and lote[1] == 'em_contratacao', 'trabalhista: lote de documentos aberto em contratação')
        ok(lote is not None and os.path.isdir(lote[2]) and 'ATOS INTERNOS' in os.listdir(lote[2]),
           'trabalhista: pasta do cliente criada com as subpastas')
        r2 = c.post('/api/atendimento/conversas/%d/etapa' % cid, headers=admin,
                    json={'etapa': 'Fechou! Boas-vindas e Documentos', 'pipeline_id': 20})
        con = banco()
        n_lotes = con.execute("SELECT COUNT(*) FROM documentos_ia_lotes WHERE criado_por = ?",
                              ('card:%d' % cid,)).fetchone()[0]
        con.close()
        ok(n_lotes == 1, 'trabalhista: repetir o movimento não abre outro lote')

    print('Contrato assinado: cobrança em rascunho na conta do sócio certo')
    if 'bancario' in convs:
        cid, tel = convs['bancario']
        r = c.patch('/api/atendimento/conversas/%d/dados' % cid, headers=admin, json={'valor': 2500.0})
        ok(r.status_code == 200, 'bancário: valor do contrato no card')
        r = c.post('/api/atendimento/conversas/%d/etapa' % cid, headers=admin,
                   json={'etapa': 'Assinado', 'pipeline_id': 20})
        ok(r.status_code == 200, 'bancário: card em Assinado')
        r_f = c.get('/api/fin-socios/rascunhos', headers=daniel_h)
        ok(r_f.status_code == 200 and not any(x.get('origem') == 'contrato-assinado' for x in r_f.json()['itens']),
           'bancário: sem ficha de cobrança, nenhum rascunho é criado (falta CPF e vencimento)')
        r_p = c.put('/api/fin-socios/contratos/%d/ficha' % cid, headers=daniel_h,
                    json={'cpf_cnpj': '123.456.789-09', 'vencimento': '2027-02-10', 'descricao': 'Honorários'})
        ok(r_p.status_code == 200, 'bancário: sócio Dr. Daniel preenche CPF e vencimento (%s)' % r_p.status_code)
        r_g = c.post('/api/fin-socios/contratos/%d/gerar-rascunho' % cid, headers=elaine_h)
        ok(r_g.status_code == 403, 'bancário: a Dra. Elaine não gera cobrança do contrato do Dr. Daniel (%s)' % r_g.status_code)
        r_g = c.post('/api/fin-socios/contratos/%d/gerar-rascunho' % cid, headers=daniel_h)
        ok(r_g.status_code == 200 and r_g.json().get('criado') is True,
           'bancário: o Dr. Daniel gera o rascunho com a ficha completa (%s)' % r_g.status_code)
        r_d = c.get('/api/fin-socios/rascunhos', headers=daniel_h).json()['itens']
        r_e = c.get('/api/fin-socios/rascunhos', headers=elaine_h)
        mine = [x for x in r_d if x.get('origem') == 'contrato-assinado']
        ok(len(mine) == 1 and mine[0]['area'] == 'bancario', 'bancário: rascunho criado na conta do Dr. Daniel')
        ok(r_e.status_code == 403 or not any(x.get('origem') == 'contrato-assinado' and x.get('area') == 'bancario'
                                             for x in (r_e.json().get('itens') or [])),
           'bancário: a conta da Dra. Elaine não recebe o rascunho do Dr. Daniel')

    print('Mensagem jurídica presa na aprovação')
    tel_j = '5511955550000'
    ESTADO['recepcao_area'] = 'trabalhista'
    ESTADO['resposta_area'] = {'cliente': 'Entendi, vou anotar.',
                               'rascunho': 'Você tem direito a receber as horas extras e o FGTS.',
                               'ficha': 'nome=Cliente Juridico\nresumo=pergunta de direito'}
    ENVIADOS.clear()
    webhook(c, n_comercial, tel_j, 'Tenho direito às horas extras que não recebi?', nome='Cliente Juridico')
    conv_j = conversa_de(tel_j)
    ok(conv_j is not None, 'pergunta jurídica: card criado')
    ok(not any('direito a receber' in t for _, t in ENVIADOS), 'pergunta jurídica: o rascunho jurídico não sai ao cliente')
    lista = c.get('/api/atendimento/aprovacoes?status=aguardando', headers=elaine_h).json()
    itens = lista.get('items') if isinstance(lista, dict) else lista
    item = next((i for i in itens or [] if i.get('conversa_id') == conv_j[0]), None)
    ok(item is not None, 'pergunta jurídica: o rascunho está na fila de aprovação')
    if item:
        r_neg = c.post('/api/atendimento/aprovacoes/%d/aprovar' % item['id'], json={'texto': None}, headers=equipe_h)
        ok(r_neg.status_code == 403, 'equipe não aprova a mensagem jurídica (%s)' % r_neg.status_code)
        r_ok = c.post('/api/atendimento/aprovacoes/%d/aprovar' % item['id'], json={'texto': None}, headers=daniel_h)
        ok(r_ok.status_code == 200, 'sócio aprova a mensagem jurídica (%s)' % r_ok.status_code)

    print('Cliente cai no agente de clientes')
    tel_cli = '5511966660000'
    webhook(c, n_clientes, tel_cli, 'Oi, tudo bem?', nome='Cliente Pós-venda')
    conv_c = conversa_de(tel_cli)
    if conv_c:
        # a informação já passada ao cliente (mensagem enviada pelo robô). Mensagem de atendente humano pausaria a IA.
        con = banco()
        con.execute("INSERT INTO wa_mensagens (conversa_id, origem, autor, tipo, conteudo, midia_url, midia_drive, "
                    "remote_id, criado_em) VALUES (?, 'ia', '', 'texto', ?, '', '', '', ?)",
                    (conv_c[0], 'Seu processo segue em andamento, a equipe acompanha.',
                     datetime.utcnow().isoformat(sep=' ')))
        con.commit()
        con.close()
        ENVIADOS.clear()
        webhook(c, n_clientes, tel_cli, 'E aí, alguma novidade?', nome='Cliente Pós-venda')
        dec = decisoes_de(conv_c[0])
        ok(any(d[0] == 'clientes' for d in dec), 'cliente: a decisão é do agente de clientes')
        ok(any(t == tel_cli and 'novidade' in x for t, x in ENVIADOS) or any('segue acompanhando' in x for _, x in ENVIADOS),
           'cliente: a resposta do pós-venda chega ao WhatsApp')
    else:
        ok(False, 'cliente: card de cliente criado')

    print('SAIR na abordagem')
    tel_saida = '5511977770000'
    webhook(c, n_comercial, tel_saida, 'Oi, quero saber', nome='Quem Sai')
    r_s = webhook(c, n_comercial, tel_saida, 'SAIR', nome='Quem Sai')
    bloqueios = c.get('/api/abordagem/bloqueios', headers=admin)
    texto_bloq = bloqueios.text
    ok(bloqueios.status_code == 200 and tel_saida[-8:] in texto_bloq, 'SAIR: número entra na lista de bloqueio')

    print('Recesso sai junto com a resposta da área')
    tel_rec = '5511988880000'
    RS._agora = lambda: datetime(2026, 12, 20, 10, 0, tzinfo=RS.BRT)
    ESTADO['recepcao_area'] = 'trabalhista'
    ESTADO['resposta_area'] = {'cliente': 'Entendi. Quando foi a demissão?', 'ficha': 'nome=Recesso'}
    ENVIADOS.clear()
    webhook(c, n_comercial, tel_rec, 'Fui mandado embora sem receber nada', nome='Recesso')
    texto_rec = ' '.join(t for tel, t in ENVIADOS if tel == tel_rec)
    ok('recesso' in texto_rec and 'demiss' in texto_rec,
       'recesso: aviso sai junto com a resposta da área (recepção já passou o caso)')
    fora_do_recesso()

    print('Cliente sem resposta em 24 h aparece no painel')
    n_fraco = criar_numero(c, admin, 'Clientes sem IA', 'clientes', 'elaine', '5511999990000')
    con = banco()
    con.execute('UPDATE wa_numeros SET atende_ia = 0 WHERE id = ?', (n_fraco,))
    con.commit()
    con.close()
    tel_sem = '5511999991111'
    webhook(c, n_fraco, tel_sem, 'Oi, queria uma informação do meu processo', nome='Sem Resposta')
    con = banco()
    antigo = (datetime.utcnow().replace(microsecond=0)).__class__.fromtimestamp(datetime.utcnow().timestamp() - 2 * 86400)
    con.execute("UPDATE wa_mensagens SET criado_em = ? WHERE conversa_id IN "
                "(SELECT id FROM wa_conversas WHERE contato_telefone = ?) AND origem = 'contato'",
                (antigo.isoformat(sep=' '), tel_sem))
    con.execute("UPDATE wa_conversas SET atualizado_em = ? WHERE contato_telefone = ?",
                (antigo.isoformat(sep=' '), tel_sem))
    con.commit()
    con.close()
    n, n_lista, tam = painel_bate(c, admin, 'clientes_sem_resposta')
    ok(n >= 1 and n == n_lista == tam, 'painel: cliente sem resposta há 2 dias conta e abre a lista (%d)' % n)

    print('Régua: aviso aprovado só sai com a chave ligada')
    from app.fin_socios_motor import servico as FS

    class _AI:
        @staticmethod
        def obter_cliente(customer_id, socio=None):
            return {'mobilePhone': '11988887777', 'name': 'Cliente Régua'}

        @staticmethod
        def formatar_telefone_para_whatsapp(t):
            return '5511988887777' if t else ''

    class _AC:
        @staticmethod
        def obter_cobranca(payment_id, socio=None):
            return {'status': 'PENDING'}

    FS._asaas = lambda: (_AI, _AC)
    con = banco()
    con.execute("INSERT INTO fin_socios_regua (chave, socio, area_ref, payment_id, customer_id, cliente_nome, valor, "
                "vencimento, etapa, lote, status, motivo, decidido_por, criado_em) VALUES "
                "('regua-teste-1', 'daniel', 'bancario', 'pay_teste_1', 'cus_teste_1', 'Cliente Régua', 350.0, "
                "'2027-01-20', 'antes', '2027-01-15', 'aprovado', '', 'Dr. Daniel', ?)", (datetime.utcnow().isoformat(sep=' '),))
    con.commit()
    con.close()
    os.environ.pop('FIN_REGUA_WHATSAPP_ON', None)
    ENVIADOS.clear()
    r_off = c.post('/api/fin-socios/regua/enviar', headers=daniel_h)
    ok(r_off.status_code == 200 and r_off.json().get('ligado') is False and not ENVIADOS,
       'régua: com a chave desligada, o aviso aprovado não sai (%s)' % r_off.status_code)
    os.environ['FIN_REGUA_WHATSAPP_ON'] = '1'
    r_on = c.post('/api/fin-socios/regua/enviar', headers=daniel_h)
    ok(r_on.status_code == 200 and r_on.json().get('enviados') == 1 and ENVIADOS and ENVIADOS[0][0] == '5511988887777',
       'régua: com a chave ligada, sai pelo WhatsApp do Dr. Daniel (%s)' % r_on.status_code)
    con = banco()
    st = con.execute("SELECT status FROM fin_socios_regua WHERE chave = 'regua-teste-1'").fetchone()[0]
    con.close()
    ok(st == 'enviado', 'régua: o item vira enviado depois do WhatsApp')
    os.environ.pop('FIN_REGUA_WHATSAPP_ON', None)

    print('Configuração e regras de código')
    import tempfile as _tf
    from app import config as CF
    arq = os.path.join(_tf.mkdtemp(), 'x.env')
    with open(arq, 'w', encoding='utf-8') as fh:
        fh.write('TESTE_CHAVE_NOVA=valor-do-arquivo\nTESTE_JA_EXISTE=do-arquivo\n')
    os.environ['TESTE_JA_EXISTE'] = 'do-ambiente'
    CF.carregar_env_para_os(arq)
    ok(os.environ.get('TESTE_CHAVE_NOVA') == 'valor-do-arquivo', 'config: o config/.env entra no os.environ')
    ok(os.environ.get('TESTE_JA_EXISTE') == 'do-ambiente', 'config: valor que já está no ambiente não é sobrescrito')
    from app.routers import tarefas as TK
    ok(TK._DB == CF.caminho_sqlite(), 'tarefas: o banco é o mesmo do DATABASE_URL, sem caminho fixo')
    raiz_app = Path(__file__).resolve().parent.parent / 'SISTEMA' / 'backend' / 'app'
    suspeitos = []
    for pasta in ('agentes_ia', 'whatsapp', 'nucleos', 'abordagem', 'radar', 'fin_socios_motor', 'documentos',
                  'reunioes_motor', 'publicacoes', 'painel', 'marketing'):
        for arq_py in (raiz_app / pasta).rglob('*.py'):
            txt = arq_py.read_text(encoding='utf-8')
            if 'import anthropic' in txt or 'Anthropic(api_key' in txt:
                suspeitos.append(arq_py.name)
    ok(not suspeitos, 'IA só por claude_plano: nenhum módulo dos atendentes chama a API paga %s' % suspeitos)

    from app.agentes_ia import orquestrador as OQ
    hist_cli = historico('Trabalho na Empresa Exemplo Ltda desde 2020')
    ok(OQ.revisar_texto('Entendi, então você trabalhava na Empresa Exemplo Ltda.', hist_cli,
                        {'empresa': 'Empresa Exemplo Ltda'}) == [],
       'vazamento: repetir o que o próprio cliente disse não segura a resposta')
    ok('vazamento de contexto interno' in OQ.revisar_texto('Seu caso está na pasta XYZ Interna Secreta.', hist_cli,
                                                          {'pasta': 'XYZ Interna Secreta'}),
       'vazamento: valor interno que o cliente não disse segura a resposta')

fim()
