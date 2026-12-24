# -*- coding: utf-8 -*-
"""Dossiê Vivo e Mapa de Direitos: autorização, captura, trava de trecho, lacunas, sigilo entre sócios, Word e pacote.
Offline, sem IA real.

    python -X utf8 testes/teste_dossie.py
"""
import asyncio
import hashlib
import io
import json
import os
import sys
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _apoio import PASTA, app_teste, fim, ok  # noqa: E402

os.environ['ESC_DOSSIE_DIR'] = PASTA + '/dossies'
from docx import Document  # noqa: E402
from sqlalchemy import select  # noqa: E402
from app import claude_plano  # noqa: E402
from app.database import AsyncSessionLocal  # noqa: E402
from app.dossie import captura as CP  # noqa: E402
from app.dossie import contraditorio as CT  # noqa: E402
from app.dossie import leitura as LT  # noqa: E402
from app.dossie import direitos as DR  # noqa: E402
from app.dossie import extracao as EX  # noqa: E402
from app.dossie import lacunas as LC  # noqa: E402
from app.security import criar_token  # noqa: E402
from app.whatsapp import transcricao as TR  # noqa: E402
from app.whatsapp.models import Aprovacao, Conversa, Mensagem, NumeroWhatsapp  # noqa: E402
from app.dossie.modelo import Contraditorio  # noqa: E402


LER = LT.ler
LT.ler = lambda dados: ('sem_texto', '')      # a leitura de imagem tem bloco próprio, mais abaixo


def ia_fora(*a, **k):
    raise claude_plano.PlanoIndisponivel('fora [429]')


print('Extração')
FALA = 'Ontem o supervisor gritou comigo na frente da Joana, por causa do meu ombro.'
bom = {'categoria': 'assedio', 'descricao': 'Supervisor gritou com a cliente.', 'trecho': 'o supervisor gritou comigo',
       'data': '2026-08-03', 'precisao': 'dia', 'data_deduzida': True, 'pessoas': 'Joana'}
aceitos, rec = EX.conferir({'fatos': [bom, {**bom, 'trecho': 'ele me empurrou'}, {**bom, 'trecho': ''}, 'lixo']}, FALA,
                           date(2026, 8, 4))
ok(len(aceitos) == 1 and rec == 3, 'trecho que o cliente não disse derruba o fato')
ok(not EX.trecho_existe('visor gritou', FALA), 'pedaço de palavra não vale como trecho')
ok(EX.conferir({'fatos': [{**bom, 'data': '2027-01-01'}]}, FALA, date(2026, 8, 4))[0][0]['precisao'] == 'sem_data',
   'data futura vira sem data')
ok(EX.conferir({'fatos': [{**bom, 'categoria': 'x'}]}, FALA, date(2026, 8, 4))[0][0]['categoria'] == 'outro',
   'tipo desconhecido vira outro')
ok(EX.data_valida('2026-08-19', 'mes') == ('2026-08-01', 'mes'), 'só o mês: dia 1')
ok(EX.dia_local(datetime(2026, 8, 5, 1, 0)) == date(2026, 8, 4), 'mensagem de 22h conta no dia certo de Brasília')
claude_plano.perguntar_json = ia_fora
ok(EX.extrair(FALA, datetime(2026, 8, 4, 15)) is None, 'IA fora: nada inventado')

print('Lacunas e mapa')


def f(i, cat, data='', prec='dia', prova=False, pessoas=''):
    return {'id': i, 'categoria': cat, 'data': data, 'precisao': prec if data else 'sem_data', 'com_prova': prova,
            'pessoas': pessoas, 'descricao': 'Fato %d.' % i}


chaves = lambda fs: {x['chave'] for x in LC.calcular(fs)}  # noqa: E731
ok(chaves([]) == set() and LC.regua([]) == [], 'sem fato: sem lacuna e sem régua')
ok('sem_atendimento' in chaves([f(1, 'sintoma', '2026-03-01', 'mes')]), 'dor sem atendimento médico')
x = LC.calcular([f(1, 'sintoma', '2026-03-01', 'mes'), f(2, 'atendimento_medico', '2026-06-22', prova=True)])
ok(any(i['chave'] == 'intervalo_medico' and '03/2026' in i['texto'] and '22/06/2026' in i['texto'] for i in x),
   'intervalo entre o sintoma e o primeiro atendimento, com as datas')
ok('intervalo_medico' not in chaves([f(1, 'sintoma', '2026-06-10'), f(2, 'atendimento_medico', '2026-06-22')]),
   'intervalo curto não aponta')
ok('assedio_so_relato' in chaves([f(1, 'assedio', '2026-08-03')])
   and 'assedio_so_relato' not in chaves([f(1, 'assedio', '2026-08-03', pessoas='Joana')]), 'humilhação sem quem viu')
ok('sem_data' in chaves([f(1, 'outro')]) and 'periodo_vazio' in chaves([f(1, 'outro', '2026-01-01'), f(2, 'outro', '2026-05-01')]),
   'fato sem data e período vazio')
r = LC.regua([f(1, 'outro', '2025-12-10', prova=True), f(2, 'outro', '2026-02-01', 'mes')])
ok([(m['mes'], m['fatos'], m['com_prova']) for m in r] == [('2025-12', 1, 1), ('2026-01', 0, 0), ('2026-02', 1, 0)],
   'régua atravessa o ano e mostra o mês vazio')
m = {p['chave']: p for p in DR.calcular([f(1, 'sintoma'), f(2, 'ordem_trabalho'), f(3, 'divida_banco')])}
ok(set(m) == {'doenca_trabalho', 'divida'} and m['divida']['socio'] == 'daniel' and m['doenca_trabalho']['fatos'] == [1, 2],
   'mapa cruza as áreas dos dois sócios')
ok(DR.calcular([f(1, 'sintoma')]) == [], 'um sintoma sozinho não vira possibilidade')

JPG = b'\xff\xd8\xff' + b'foto' * 50


async def preparar():
    async with AsyncSessionLocal() as db:
        n = NumeroWhatsapp(nome='Teste', telefone='5511900000000')
        db.add(n)
        await db.flush()
        c = Conversa(numero_id=n.id, contato_telefone='5511911111111', contato_nome='Cliente Exemplo')
        db.add(c)
        await db.flush()
        db.add(Mensagem(conversa_id=c.id, origem='contato', tipo='texto', conteudo='Mensagem anterior à autorização, antiga.',
                        criado_em=datetime.utcnow() - timedelta(days=5)))
        await db.commit()
        return c.id


async def chegou(cid):
    async with AsyncSessionLocal() as db:
        agora = datetime.utcnow() + timedelta(seconds=1)
        db.add_all([Mensagem(conversa_id=cid, origem='contato', tipo='audio', conteudo=FALA, midia_url='', criado_em=agora),
                    Mensagem(conversa_id=cid, origem='contato', tipo='texto', conteudo='ok', criado_em=agora),
                    Mensagem(conversa_id=cid, origem='atendente', tipo='texto', conteudo='Resposta longa da equipe aqui.', criado_em=agora),
                    Mensagem(conversa_id=cid, origem='contato', tipo='imagem', midia_url='http://provedor/foto.jpg', criado_em=agora)])
        await db.commit()


async def fila():
    async with AsyncSessionLocal() as db:
        return (await db.execute(select(Aprovacao))).scalars().all()

print('Rotas, sigilo e fluxo')
with app_teste() as (c, elaine):
    from seed_admin import criar_ou_atualizar

    def usuario(nome, email, papel='usuario'):
        asyncio.run(criar_ou_atualizar(nome, email, 'senha-de-teste-123', papel=papel, financeiro=False))
        return {'Authorization': 'Bearer %s' % criar_token(email, papel, nome)}
    daniel = usuario('Daniel Teste', 'daniel@teste.local', 'admin')      # id 2: sócio
    equipe = usuario('Equipe Teste', 'equipe@teste.local')
    admin3 = usuario('Admin Tres', 'admin3@teste.local', 'admin')        # administrador que não é sócio
    A, M = '/api/dossie', '/api/mapa-direitos'
    ok(c.get(A).status_code == 401 and c.get(M).status_code == 401, 'sem login: 401')
    cid = asyncio.run(preparar())
    d = c.post(A, headers=elaine, json={'area': 'trabalhista', 'conversa_id': cid})
    ok(d.status_code == 201 and d.json()['cliente_nome'] == 'Cliente Exemplo', 'abre pela conversa, com o nome de lá')
    u = '%s/%d' % (A, d.json()['id'])
    ok(c.post(A, headers=elaine, json={'area': 'trabalhista', 'conversa_id': cid}).status_code == 409, 'não duplica')
    for quem, nome in ((daniel, 'outro sócio'), (equipe, 'equipe'), (admin3, 'administrador que não é sócio')):
        ok(all(c.get(u + s, headers=quem).status_code == 404 for s in ('', '/documento', '/pacote'))
           and c.get(A, headers=quem).json() == [], '%s não abre nem vê na lista' % nome)
    ok(c.post(u + '/atualizar', headers=elaine).status_code == 409
       and c.post(u + '/registros', headers=elaine, data={'texto': 'x' * 30}).status_code == 409,
       'antes da autorização nada entra')
    ok(c.post(u + '/pedir', headers=elaine, json={'texto': d.json()['pedido_autorizacao']}).status_code == 200,
       'pedido de autorização vai para a fila')
    fl = asyncio.run(fila())
    ok(len(fl) == 1 and fl[0].status == 'aguardando' and fl[0].tipo == 'dossie', 'nada saiu: espera um sócio aprovar')
    ok(c.post(u + '/autorizacao', headers=elaine, json={'como': 'Respondeu AUTORIZO no WhatsApp'}).json()['situacao'] == 'ativo',
       'autorização registrada')

    asyncio.run(chegou(cid))
    TR.baixar = lambda url: b''
    n = c.post(u + '/atualizar', headers=elaine).json()
    ok(n['atualizacao']['novos'] == 2 and n['atualizacao']['ia'] is False and n['na_fila'] == 1,
       'traz áudio e foto; ignora "ok", a equipe e o que veio antes; sem IA fica na fila')
    ok(any(x['arquivo_status'] == 'indisponivel' for x in n['registros']), 'foto que não baixou aparece como pendente')
    TR.baixar = lambda url: JPG
    claude_plano.perguntar_json = lambda *a, **k: {'fatos': [
        {**bom, 'data': EX.dia_local(datetime.utcnow()).isoformat()}, {**bom, 'trecho': 'frase inventada pela IA'}]}
    n = c.post(u + '/atualizar', headers=elaine).json()
    foto = next(x for x in n['registros'] if x['tipo'] == 'imagem')
    ok(n['atualizacao']['novos'] == 0 and n['atualizacao']['fatos'] == 1, 'segunda vez não duplica e recusa o trecho inventado')
    ok(foto['arquivo_status'] == 'guardado' and foto['sha256'] == hashlib.sha256(JPG).hexdigest(), 'original recuperado e carimbado')
    ok(c.post(u + '/atualizar', headers=elaine).json()['atualizacao']['fatos'] == 0, 'registro lido não é lido de novo')
    fato = n['fatos'][0]
    ok(fato['status'] == 'sugerido' and n['lacunas'] == [] and c.get(M, headers=elaine).json()['possibilidades'] == [],
       'sugestão da IA não conta antes de uma pessoa confirmar')
    corpo = {k: fato[k] for k in ('categoria', 'descricao', 'data', 'precisao', 'pessoas')}
    n = c.put('%s/fatos/%d' % (u, fato['id']), headers=elaine, json={**corpo, 'provas': [foto['id']], 'status': 'confirmado'}).json()
    ok(n['fatos'][0]['com_prova'] and n['fatos'][0]['trecho'] == bom['trecho'], 'confirmado com a foto; trecho literal mantido')
    ok(c.put('%s/fatos/%d' % (u, fato['id']), headers=elaine, json={**corpo, 'provas': [9999], 'status': 'confirmado'}).status_code == 400,
       'prova de fora do dossiê é recusada')
    ok(c.post(u + '/fatos', headers=elaine, json={**corpo, 'data': '2099-01-01'}).status_code == 400, 'fato no futuro: 400')
    base = {'categoria': 'divida_banco', 'descricao': 'Atrasou parcelas do carro.', 'precisao': 'sem_data'}
    c.post(u + '/fatos', headers=elaine, json=base)
    doc_txt = c.post(u + '/registros', headers=elaine, data={'texto': 'Relato por telefone, longo o bastante.'},
                     files={'arquivo': ('a.txt', b'conteudo', 'text/plain')})
    ok(doc_txt.status_code == 201 and any(x['arquivo'].endswith('.txt') for x in doc_txt.json()['registros']), 'equipe inclui relato e arquivo')

    print('Encaminhamento entre sócios')
    ps = {x['chave']: x for x in c.get(M, headers=elaine).json()['possibilidades']}
    ok(set(ps) == {'assedio_moral', 'divida'} and ps['divida']['outro_socio'], 'possibilidades das duas áreas')
    pu = '%s/%d' % (M, ps['divida']['id'])
    envio = {'fatos': [x['id'] for x in ps['divida']['fatos']]}
    ok(c.post(pu + '/decidir', headers=daniel, json={'acao': 'confirmar'}).status_code == 404, 'o outro sócio não decide aqui')
    c.post(u + '/acessos', headers=elaine, json={'email': 'equipe@teste.local'})
    ok(c.get(u, headers=equipe).status_code == 200, 'pessoa liberada abre')
    ok(c.post(pu + '/decidir', headers=equipe, json={'acao': 'confirmar'}).status_code == 403
       and c.post(u + '/acessos', headers=equipe, json={'email': 'daniel@teste.local'}).status_code == 403,
       'pessoa liberada não decide possibilidade nem libera outros')
    ok(c.post(pu + '/decidir', headers=elaine, json={'acao': 'confirmar'}).json()['status'] == 'confirmada', 'sócia confirma')
    ok(c.post(pu + '/encaminhar', headers=elaine, json=envio).status_code == 409, 'sem autorização do cliente não encaminha')
    c.post(pu + '/autorizacao', headers=elaine, json={'autorizou': False, 'como': 'Disse que não quer'})
    ok(c.post(pu + '/encaminhar', headers=elaine, json=envio).status_code == 409, 'cliente disse não: não encaminha')
    ok(c.get(M, headers=daniel).json()['recebidas'] == [], 'antes disso o outro sócio não vê nada')
    c.post(pu + '/autorizacao', headers=elaine, json={'autorizou': True, 'como': 'Autorizou por mensagem'})
    ok(c.post(pu + '/encaminhar', headers=elaine, json={'fatos': [fato['id']]}).status_code == 400, 'fato de outro assunto não vai')
    ok(c.post(pu + '/encaminhar', headers=elaine, json=envio).status_code == 200, 'encaminha')
    rb = c.get(M, headers=daniel).json()
    ok(len(rb['recebidas']) == 1 and rb['possibilidades'] == [] and 'supervisor' not in str(rb).lower()
       and 'dossie_id' not in rb['recebidas'][0], 'Dr. Daniel recebe só o resumo da dívida, nada da saúde ou do assédio')
    ok(c.get(u, headers=daniel).status_code == 404, 'o dossiê continua fechado para ele')
    ru = '%s/recebidas/%d/responder' % (M, ps['divida']['id'])
    ok(c.post(ru, headers=elaine, json={'aceitar': True}).status_code == 404, 'só quem recebeu responde')
    ac = c.post(ru, headers=daniel, json={'aceitar': True}).json()
    ok(ac['status'] == 'aceita' and ac['tarefa'] is True, 'aceite cria a tarefa')
    ok(c.post(ru, headers=daniel, json={'aceitar': True}).status_code == 409, 'não responde duas vezes')

    print('Word, pacote e autorização retirada')
    w = c.get(u + '/documento', headers=elaine)
    d_ = Document(io.BytesIO(w.content))
    texto = '\n'.join([p.text for p in d_.paragraphs] + [x.text for t in d_.tables for l in t.rows for x in l.cells])
    ok(w.status_code == 200 and bom['trecho'] in texto and foto['sha256'] in texto and 'Dívida com banco' in texto,
       'Word traz as palavras do cliente, o código do arquivo e a possibilidade')
    ok('Possível assédio moral' not in texto, 'possibilidade não confirmada fica fora do Word')
    z = zipfile.ZipFile(io.BytesIO(c.get(u + '/pacote', headers=elaine).content))
    ok(z.read('Originais/' + foto['arquivo']) == JPG and foto['sha256'] in z.read('Conferencia_SHA256.txt').decode(),
       'pacote leva o original intacto')
    ok(c.get('%s/registros/%d/arquivo' % (u, foto['id']), headers=daniel).status_code == 404, 'original fechado para o outro sócio')
    c.delete(u + '/acessos/equipe@teste.local', headers=elaine)
    ok(c.get(u, headers=equipe).status_code == 404, 'acesso retirado fecha na hora')
    ok(c.delete(u + '/demonstracao', headers=elaine).status_code == 409, 'dossiê de verdade não se apaga pela demonstração')
    # outro encaminhamento ainda sem resposta é recolhido quando o cliente retira a autorização
    c.post(u + '/fatos', headers=elaine, json={**base, 'categoria': 'falecimento', 'descricao': 'Pai faleceu.'})
    al = next(x for x in c.get(M, headers=elaine).json()['possibilidades'] if x['chave'] == 'alvara')
    au = '%s/%d' % (M, al['id'])
    c.post(au + '/decidir', headers=elaine, json={'acao': 'confirmar'})
    c.post(au + '/autorizacao', headers=elaine, json={'autorizou': True, 'como': 'Autorizou por mensagem'})
    c.post(au + '/encaminhar', headers=elaine, json={'fatos': [x['id'] for x in al['fatos']]})
    antes = len(c.get(M, headers=daniel).json()['recebidas'])
    print('Leitura de imagem')
    IMG = 'Atestado de 5 dias\nMotivo: dor em ombro direito'
    ok(LER(b'nao e imagem') == ('ilegivel', ''), 'arquivo que não é imagem: ilegível, sem erro')

    def nova_foto(nome):
        z = c.post(u + '/registros', headers=elaine, data={'natureza': 'prova', 'rotulo': nome}, files={'arquivo': (nome + '.jpg', JPG + nome.encode(), 'image/jpeg')})
        return max(x['id'] for x in z.json()['registros']), z.json()
    fila0 = c.get(u, headers=elaine).json()['na_fila']
    fid, n = nova_foto('atestado')
    ok(n['na_fila'] == fila0 + 1, 'foto nova entra na fila de leitura')
    LT.ler = lambda dados: (None, '')
    n = c.post(u + '/atualizar', headers=elaine).json()
    ok(n['na_fila'] == fila0 + 1 and n['atualizacao']['ia'] is False and next(x for x in n['registros'] if x['id'] == fid)['leitura'] == '',
       'IA fora: a foto continua na fila')
    LT.ler = lambda dados: ('lido', IMG)
    lido = {**bom, 'categoria': 'atendimento_medico', 'trecho': 'Motivo: dor em ombro direito', 'data': '', 'precisao': 'sem_data', 'data_deduzida': False}
    claude_plano.perguntar_json = lambda *a, **k: {'fatos': [lido, {**lido, 'trecho': 'CID que não está na imagem'}]}
    n = c.post(u + '/atualizar', headers=elaine).json()
    ft = [x for x in n['fatos'] if x['registro_id'] == fid]
    rg = next(x for x in n['registros'] if x['id'] == fid)
    ok(len(ft) == 1 and ft[0]['status'] == 'sugerido' and ft[0]['provas'] == [fid] and n['na_fila'] == 0,
       'fato da imagem vem como sugestão, ligado a ela, e trecho que não está nela é recusado')
    ok(rg['texto'] == '' and rg['texto_imagem'] == IMG, 'o lido na imagem não se mistura com as palavras do cliente')
    ok(c.post(u + '/atualizar', headers=elaine).json()['atualizacao']['fatos'] == 0, 'imagem lida não é lida de novo')
    z = zipfile.ZipFile(io.BytesIO(c.get(u + '/pacote', headers=elaine).content))
    ok('dor em ombro' in z.read('Texto_lido_das_imagens.txt').decode(), 'pacote leva o texto lido em arquivo separado')

    print('Advogado do outro lado')
    pt = {'titulo': 'Só relato', 'ataque': 'Ninguém confirma.', 'preparo': 'Ver quem estava lá.', 'fatos': [fato['id']], 'lacuna': '', 'trecho': '', 'forca': 'baixa'}
    fs, lac = [{'id': fato['id']}], [{'chave': 'sem_data'}]
    ac_, fora = CT.conferir({'pontos': [pt, {**pt, 'fatos': [9999]}, {**pt, 'ataque': 'Viola o art. 818.'}, {**pt, 'preparo': ''},
                                        {**pt, 'fatos': [], 'trecho': 'frase que não está na peça'},
                                        {**pt, 'fatos': [], 'trecho': 'sempre avisou a empresa', 'forca': 'alta'}, 'lixo']}, fs, lac, 'A autora sempre avisou a empresa.')
    ok([x['forca'] for x in ac_] == ['alta', 'baixa'] and fora == 5, 'sem apoio, citando lei ou incompleto: descartado; o mais grave primeiro')
    X = u + '/contraditorio'
    visto = {}

    def ia_ataca(prompt, **k):
        visto.update(k, prompt=prompt)
        return {'texto': 'Segue: ' + json.dumps({'pontos': [pt]})}
    original = claude_plano.perguntar
    claude_plano.perguntar = ia_ataca
    ok(c.get(X, headers=daniel).status_code == 404 and c.post(X, headers=daniel).status_code == 404, 'fechado para o outro sócio')
    ok(c.post(X, headers=elaine, data={'texto': ''}).status_code == 202, 'começa em segundo plano')
    rd = c.get(X, headers=elaine).json()['rodadas'][0]
    ok(rd['status'] == 'pronto' and len(rd['pontos']) == 1 and 'a empresa' in visto['system'], 'resultado pronto; a IA defende a empresa')
    ok('dor em ombro' not in visto['prompt'], 'fato ainda não confirmado não entra')
    ok(c.patch('%s/%d/1' % (X, rd['id']), headers=elaine, json={'resolvido': True}).json()['pontos'][0]['resolvido']
       and c.patch('%s/%d/99' % (X, rd['id']), headers=elaine, json={'resolvido': True}).status_code == 404, 'marca o ponto como resolvido')
    pc = Document()
    pc.add_paragraph('A autora sempre avisou a empresa das dores, desde o primeiro dia de trabalho.')
    mem = io.BytesIO()
    pc.save(mem)
    ok(c.post(X, headers=elaine, files={'arquivo': ('Inicial.docx', mem.getvalue())}).json()['peca_nome'] == 'Inicial.docx'
       and 'desde o primeiro dia' in visto['prompt'], 'lê a peça em Word')
    ok(c.post(X, headers=elaine, files={'arquivo': ('x.docx', b'PK quebrado')}).status_code == 400
       and c.post(X, headers=elaine, data={'texto': 'x' * (CT.MAX_PECA + 1)}).status_code == 413, 'arquivo ilegível ou longo demais: recusa, não corta calado')
    claude_plano.perguntar = ia_fora
    c.post(X, headers=elaine, data={'texto': ''})
    ok(c.get(X, headers=elaine).json()['rodadas'][0]['status'] == 'erro', 'IA fora: mostra erro, nada inventado')
    claude_plano.perguntar = original

    async def travar():
        async with AsyncSessionLocal() as db:
            x = Contraditorio(dossie_id=d.json()['id'])
            db.add(x)
            await db.commit()
            return x.id

    async def envelhecer(i):
        async with AsyncSessionLocal() as db:
            (await db.get(Contraditorio, i)).criado_em = datetime.utcnow() - timedelta(hours=1)
            await db.commit()
    preso = asyncio.run(travar())
    ok(c.post(X, headers=elaine, data={'texto': ''}).status_code == 409, 'uma análise por vez')
    asyncio.run(envelhecer(preso))
    ok(c.get(X, headers=elaine).json()['rodadas'][0]['status'] == 'erro', 'análise interrompida não fica rodando para sempre')
    w = Document(io.BytesIO(c.get(u + '/documento', headers=elaine).content))
    ok('Ninguém confirma' not in '\n'.join([p.text for p in w.paragraphs] + [x.text for t in w.tables for l in t.rows for x in l.cells]),
       'o ataque nunca entra no Word')
    c.post(u + '/revogar', headers=elaine)
    ok(c.post(X, headers=elaine, data={'texto': ''}).status_code == 409, 'autorização retirada: não analisa mais')
    ok(antes == 2 and len(c.get(M, headers=daniel).json()['recebidas']) == 1, 'retirada recolhe o que não foi respondido')
    ok(c.post(u + '/atualizar', headers=elaine).status_code == 409, 'autorização retirada: nada novo entra')

    print('Caso fictício')
    ok(c.post(A + '/demonstracao', headers=equipe).status_code == 403, 'só administrador abre a demonstração')
    demo = c.post(A + '/demonstracao', headers=elaine).json()
    ok(demo['demonstracao'] and len(demo['registros']) == 6 and len(demo['lacunas']) >= 3 and len(demo['regua']) == 9,
       'caso fictício tem registros, lacunas e régua de 9 meses')
    ok(all(EX.trecho_existe(x['trecho'], next(r['texto'] or r['texto_imagem'] for r in demo['registros'] if r['id'] == x['registro_id']))
           for x in demo['fatos'] if x['trecho']), 'todo trecho do caso fictício existe no relato')
    ok(c.post(A + '/demonstracao', headers=elaine).json()['id'] == demo['id'], 'não cria dois')
    dx = c.get('%s/%d/contraditorio' % (A, demo['id']), headers=elaine).json()['rodadas'][0]
    conf = {x['id'] for x in demo['fatos'] if x['status'] == 'confirmado'}
    ok(len(dx['pontos']) >= 3 and all(set(q['fatos']) <= conf for q in dx['pontos']), 'caso fictício já traz o ataque, apoiado só em fato confirmado')
    dw = Document(io.BytesIO(c.get('%s/%d/documento' % (A, demo['id']), headers=elaine).content))
    ok('FICTÍCIO' in dw.sections[0].header.paragraphs[0].text, 'Word do caso fictício vem marcado em toda página')
    pasta_demo = CP.pasta(demo['id'])
    ok(c.delete('%s/%d/demonstracao' % (A, demo['id']), headers=elaine).status_code == 200 and not list(pasta_demo.iterdir()),
       'apagar o caso fictício leva os arquivos dele')
fim()
