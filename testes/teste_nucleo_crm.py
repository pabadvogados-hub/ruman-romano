# -*- coding: utf-8 -*-
"""Teste offline: os núcleos (áreas, sócios e quadros) ligados ao CRM e ao atendimento.

Sem rede e sem IA de verdade: o orquestrador e o atendente são substituídos por falsos.

    python testes/teste_nucleo_crm.py     -> imprime TUDO OK se nada falhar
"""
import asyncio
import os
import sqlite3
import sys
import types
from types import SimpleNamespace

from _apoio import app_teste, ok, fim, historico, fora_do_recesso

import app.nucleos as N                                   # noqa: E402
from app.whatsapp import funis as F, areas as A, coluna_lead as C   # noqa: E402
from app import produto_card as PC                        # noqa: E402
fora_do_recesso()

print('\n1) Núcleos (fonte única das áreas)')
ok(N.ORDEM == ('maternidade', 'previdenciario', 'trabalhista', 'bancario', 'alvara', 'imobiliario'),
   'ordem das seis áreas')
ok({c: n.quadro for c, n in N.NUCLEOS.items()} == {
    'maternidade': 44, 'previdenciario': 40, 'trabalhista': 41, 'bancario': 43, 'alvara': 45, 'imobiliario': 46},
   'quadros fixos 40, 41, 43, 44, 45, 46')
ok(not N.ligado('imobiliario') and N.ligado('bancario'), 'imobiliário nasce desligado; bancário ligado')
ok(N.socio_da_area('previdenciario') == 'elaine' and N.socio_da_area('maternidade') == 'elaine',
   'previdenciário e maternidade: Dra. Elaine')
ok(N.socio_da_area('bancario') == 'daniel' and N.socio_da_area('alvara') == 'daniel'
   and N.socio_da_area('imobiliario') == 'daniel', 'bancário, alvará e imobiliário: Dr. Daniel')
ok(N.equipe_da_area('bancario') == 'a equipe do Dr. Daniel', 'texto da equipe usa o sócio da área')

print('\n2) Quadros e colunas (whatsapp/funis.py)')
ok(30 not in F.ORDEM and 42 not in F.ORDEM, 'quadros de empresas (30) e cível (42) saíram do CRM')
ok(not any('Aguardando a Dra.' in v for v in F.COLUNAS.values()), 'nenhuma coluna "Aguardando a Dra."')
ok(F.AGUARDANDO_EQUIPE in F.COLUNAS[F.PREVIDENCIARIO] and F.AGUARDANDO_EQUIPE in F.COLUNAS[F.BANCARIO],
   'coluna "Aguardando a equipe" nas áreas')
ok(F.NOME[F.PREVIDENCIARIO] == 'Previdenciário' and F.NOME[F.BANCARIO] == 'Bancário', 'nomes dos quadros')
ok(F.quadro_da_origem(F.CAMPANHA_FAMILIA) is None, 'campanha de família não leva card a quadro nenhum')
ok(F.quadro_da_origem(F.CAMPANHA_BPC) == (40, F.EM_TRIAGEM), 'campanha BPC leva ao quadro previdenciário')
ok(F.origem_pela_frase('Oi, quero falar com a Dra. Elaine') == F.CAMPANHA_GERAL, 'frase de anúncio geral')

print('\n3) Onde o card para (whatsapp/coluna_lead.py)')
ok(C.destino('bancario', False) == (43, 'Em Triagem'), 'área ligada, triagem em andamento')
ok(C.destino('bancario', True) == (43, 'Aguardando a equipe'), 'triagem terminada: aguardando a equipe')
ok(C.destino('imobiliario', True) == (10, 'Área a definir'), 'área desligada: Área a definir na Triagem')
ok(C.destino('civel', False) is None and C.destino(None, False) is None, 'área desconhecida fica sem destino')

print('\n4) Áreas do robô (whatsapp/areas.py)')
ok(set(A.AREAS) == set(N.ORDEM), 'o robô conhece exatamente as áreas de nucleos')
ok(A.detectar_area('estou gravida e estou desempregada') == 'maternidade', 'gravidez -> salário-maternidade')
ok(A.detectar_area('o banco pegou meu carro, veio a busca e apreensao') == 'bancario',
   'busca e apreensão -> bancário')
ok(A.detectar_area('fui mandado embora sem carteira assinada') == 'trabalhista', 'demissão -> trabalhista')
ok(A.detectar_area('quero pensao alimenticia para meu filho') is None,
   'pensão alimentícia não é área do escritório: fica sem área')
ok(A.rotulo('civel') == 'Área a definir', 'área inexistente não tem rótulo próprio')
ok(all(A.AREAS[a]['documentos'] and A.AREAS[a]['perguntas'] for a in N.ORDEM),
   'toda área tem perguntas e documentos (conferir com os sócios)')

print('\n5) Produto do card (app/produto_card.py)')
ok(PC.PRODUTOS == N.ORDEM, 'produto = área de nucleos')
ok(PC.QUADRO_DO_PRODUTO['bancario'] == 43 and PC.produto_do_quadro(44) == 'maternidade', 'produto x quadro')
ok(PC.produto_da_frase('quero saber sobre busca e apreensao') == 'bancario', 'frase -> produto bancário')
ok(PC.ROTULO_CURTO['maternidade'] == 'Salário-maternidade', 'rótulo do produto')
con = sqlite3.connect(':memory:')
con.execute('CREATE TABLE wa_conversas (id INTEGER PRIMARY KEY, produto TEXT, pipeline_id INTEGER, etapa TEXT, '
            'contato_nome TEXT, atendente_email TEXT, valor REAL, criado_em TEXT)')
PC.criar_esquema(con)
con.execute("INSERT INTO wa_conversas (id, produto) VALUES (1, 'bancario')")
ok(True, 'gatilho aceita produto de área ligada')
for ruim in ('civel', 'empresarial'):
    try:
        con.execute("INSERT INTO wa_conversas (id, produto) VALUES (2, ?)", (ruim,))
        ok(False, 'gatilho recusa %s' % ruim)
    except sqlite3.Error:
        ok(True, 'gatilho recusa %s' % ruim)
    con.rollback()
try:
    PC.trocar_produto(con, 1, 'civel', 'bancario', SimpleNamespace(email='x@t', papel='admin'))
    ok(False, 'troca para produto fora da lista é recusada')
except PC.ProdutoInvalido:
    ok(True, 'troca para produto fora da lista é recusada')

print('\n6) Despacho para o orquestrador (routers/atendimento.py)')
import app.routers.atendimento as AT   # noqa: E402

import app.agentes_ia as PKG                           # noqa: E402
ORIGINAL_ORQ = getattr(PKG, 'orquestrador', None)
PKG.orquestrador = None                                 # sem orquestrador: a reserva (atendente) responde
ok(AT._orquestrador() is None, 'sem o orquestrador, a reserva (atendente) fica no comando')
fake = types.ModuleType('app.agentes_ia.orquestrador')
capturado = {}


def responder_falso(hist, pre, dados, nome, contexto):
    capturado.update(contexto=contexto, nome=nome)
    return {'enviar': 'Certo, anotei.', 'segurar': [], 'area': 'bancario', 'resultado': 'em_triagem',
            'motivo': '', 'urgente': False, 'proxima_acao': '', 'pronto': False, 'ficha': {}}


fake.responder = responder_falso
PKG.orquestrador = fake                                 # o despacho lê o atributo do pacote
conv = SimpleNamespace(id=7, contato_nome='Ana', pipeline_id=F.TRIAGEM, tag='', origem='')
numero = SimpleNamespace(socio='', papel='comercial', agente='atendimento')
hist = historico('o banco vai pegar meu carro, ja veio a busca e apreensao')
decisao = asyncio.run(AT._decidir(conv, numero, 'atendimento', hist, False, None))
ok(decisao.get('enviar') == 'Certo, anotei.', 'com o orquestrador, a decisão dele é usada')
ok(capturado['contexto'].get('area') == 'bancario' and capturado['contexto'].get('papel_numero') == 'comercial'
   and capturado['contexto'].get('socio') == 'daniel' and capturado['contexto'].get('conversa_ref') == '7'
   and capturado['contexto'].get('agente_atual') == 'atendimento', 'contexto: área, papel, sócio, conversa e agente')


def responder_quebrado(*_a, **_k):
    raise RuntimeError('IA fora do ar')


fake.responder = responder_quebrado
import app.whatsapp.atendente as ATE   # noqa: E402
ATE.responder = lambda *a, **k: {'enviar': 'reserva', 'segurar': [], 'resultado': 'em_triagem'}
decisao = asyncio.run(AT._decidir(conv, numero, 'atendimento', hist, False, None))
ok(decisao.get('enviar') == 'reserva', 'orquestrador falhou: a reserva (atendente) responde')
del ATE.responder
PKG.orquestrador = ORIGINAL_ORQ

print('\n7) Rotas que gravam: permissão e validação (app de teste, banco temporário)')
from seed_admin import criar_ou_atualizar   # noqa: E402
from app.security import criar_token        # noqa: E402

with app_teste() as (c, H):
    asyncio.run(criar_ou_atualizar('Usuaria Comum', 'comum@teste.local', 'senha-de-teste-123',
                                   papel='usuario', financeiro=False))
    HC = {'Authorization': 'Bearer %s' % criar_token('comum@teste.local', 'usuario', 'Usuaria Comum')}
    corpo = {'nome': 'Comercial Dr. Teste', 'telefone': '5511900000001', 'socio': 'daniel', 'papel': 'comercial'}
    r = c.post('/api/atendimento/numeros', json=corpo)
    ok(r.status_code in (401, 403), 'criar número sem login é recusado (%s)' % r.status_code)
    r = c.post('/api/atendimento/numeros', json=corpo, headers=HC)
    ok(r.status_code == 403, 'criar número por usuário comum é recusado (%s)' % r.status_code)
    r = c.post('/api/atendimento/numeros', json=dict(corpo, socio='joao'), headers=H)
    ok(r.status_code == 422, 'sócio fora de elaine/daniel é recusado (%s)' % r.status_code)
    r = c.post('/api/atendimento/numeros', json=dict(corpo, papel='empresas'), headers=H)
    ok(r.status_code == 422, 'papel fora de comercial/clientes é recusado (%s)' % r.status_code)
    r = c.post('/api/atendimento/numeros', json=corpo, headers=H)
    ok(r.status_code == 200, 'admin cria o comercial do Dr. Daniel (%s)' % r.status_code)
    lista = c.get('/api/atendimento/numeros', headers=H).json()
    lista = lista if isinstance(lista, list) else lista.get('items', lista.get('numeros', []))
    ok(any(x.get('socio') == 'daniel' and x.get('papel') == 'comercial' for x in lista),
       'o número aparece com sócio e papel')
    r = c.get('/api/atendimento/numeros', headers=HC)
    ok(r.status_code == 200, 'leitura da lista exige só login (%s)' % r.status_code)

    print('\n8) Banco: quadros, migração, entrada em Clientes e resultado')
    ids = {p['id'] for p in c.get('/api/atendimento/pipelines', headers=H).json()}
    ok({40, 41, 43, 44, 45, 46} <= ids and 30 not in ids and 42 not in ids,
       'quadros do CRM: áreas de nucleos, sem empresas nem cível')

    async def cenario():
        from sqlalchemy import select, text
        from app.database import AsyncSessionLocal
        from app.whatsapp.models import Conversa, Mensagem, NumeroWhatsapp
        async with AsyncSessionLocal() as db:
            # a tabela de tarefas e criada pelo modulo de tarefas no banco de producao; aqui, o minimo
            await db.execute(text('CREATE TABLE IF NOT EXISTS tarefas (id INTEGER PRIMARY KEY AUTOINCREMENT, '
                                  'tipo TEXT, titulo TEXT, descricao TEXT, status TEXT, origem TEXT, origem_ref TEXT, '
                                  'prioridade TEXT, data TEXT, conversa_id INTEGER, contato_nome TEXT, '
                                  'contato_telefone TEXT, criado_por TEXT, criado_em TEXT, atualizado_em TEXT)'))
            await db.execute(text('CREATE TABLE IF NOT EXISTS tarefa_responsaveis (id INTEGER PRIMARY KEY AUTOINCREMENT, '
                                  'tarefa_id INTEGER, usuario_id INTEGER, nome TEXT, importante INTEGER, urgente INTEGER)'))
            # migração leve é idempotente
            await AT._migrar_numeros()
            await AT._migrar_numeros()
            cols = {r[1] for r in (await db.execute(text('PRAGMA table_info(wa_numeros)'))).fetchall()}
            ok({'socio', 'papel'} <= cols, 'wa_numeros tem socio e papel')
            cli = NumeroWhatsapp(nome='Clientes Daniel', telefone='5511900000002', zapi_instance='', zapi_token='',
                                 zapi_client_token='', atende_ia=False, agente='atendimento',
                                 so_reclamante=False, ativo=True, socio='daniel', papel='clientes')
            db.add(cli)
            await db.commit()
            await db.refresh(cli)
            com = NumeroWhatsapp(nome='Comercial Daniel', telefone='5511900000003', zapi_instance='', zapi_token='',
                                 zapi_client_token='', atende_ia=True, agente='atendimento',
                                 so_reclamante=False, ativo=True, socio='daniel', papel='comercial')
            db.add(com)
            await db.commit()
            await db.refresh(com)

            def nova(nome_tel, pipe, etapa, tag):
                return Conversa(numero_id=com.id, pipeline_id=pipe, etapa=etapa, contato_telefone=nome_tel,
                                contato_nome='Pessoa Teste', tag=tag)
            c1 = nova('5511977770001', F.TRIAGEM, F.EM_TRIAGEM, 'BANCARIO')
            db.add(c1)
            await db.commit()
            await db.refresh(c1)

            await AT._tratar_resultado(db, c1, None, {'resultado': 'desqualificado', 'motivo': 'sem prova'},
                                       'bancario')
            ok(c1.pipeline_id == F.QUADRO_DA_AREA['bancario'] and c1.etapa == F.DESQUALIFICADO,
               'desqualificado vai para a coluna dele no quadro da área')
            nota = (await db.execute(select(Mensagem.conteudo).where(Mensagem.conversa_id == c1.id,
                                                                     Mensagem.origem == 'nota'))).scalars().all()
            ok(any('[DESQUALIFICADO] sem prova' in t for t in nota), 'o motivo fica gravado numa nota')

            c2 = nova('5511977770002', F.TRIAGEM, F.EM_TRIAGEM, 'BANCARIO')
            db.add(c2)
            await db.commit()
            await db.refresh(c2)
            for _ in range(2):   # sem telefone do sócio no .env: nada sai, a nota aparece uma vez só
                await AT._tratar_resultado(db, c2, None, {'resultado': 'humano', 'motivo': 'quer reunião',
                                                          'proxima_acao': 'marcar'}, 'bancario')
            notas = (await db.execute(select(Mensagem.conteudo).where(Mensagem.conversa_id == c2.id,
                                                                      Mensagem.origem == 'nota'))).scalars().all()
            ok(sum(1 for t in notas if t.startswith(AT.MARK_ALERTA)) == 1, 'alerta ao sócio: uma nota só')

            c3 = nova('5511977770003', F.QUADRO_DA_AREA['bancario'], F.AGUARDANDO_EQUIPE, 'BANCARIO')
            db.add(c3)
            await db.commit()
            await db.refresh(c3)
            movido = await AT._mover_automatico(db, c3, F.CLIENTES, 'Novo Cliente', 'auto:teste', 'teste')
            await db.commit()
            await db.refresh(c3)
            ok(movido and c3.pipeline_id == F.CLIENTES, 'card entra no quadro Clientes')
            ok(c3.numero_id == cli.id, 'conversa passa para o número de clientes do sócio da área')
            try:
                n_tar = (await db.execute(text("select count(*) from tarefas where origem='entrada-clientes' "
                                               "and conversa_id=:c"), {'c': c3.id})).scalar()
                ok(n_tar == 1, 'uma tarefa para o sócio ao entrar em Clientes')
                await AT._entrar_em_clientes(db, c3, 'bancario')
                n_tar2 = (await db.execute(text("select count(*) from tarefas where origem='entrada-clientes' "
                                                "and conversa_id=:c"), {'c': c3.id})).scalar()
                ok(n_tar2 == 1, 'entrar de novo não duplica a tarefa')
            except Exception as e:
                ok(False, 'tabela tarefas disponível no teste (%s)' % e)

    asyncio.run(cenario())

fim()
