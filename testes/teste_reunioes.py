# -*- coding: utf-8 -*-
"""Reunioes e ligacoes transcritas (C6): relatorio, rascunhos, decisao humana e permissao. Offline, sem IA real.

    python testes/teste_reunioes.py
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _apoio import app_teste, ok, fim  # noqa: E402

from app import claude_plano  # noqa: E402
from app.reunioes_motor import rascunhos as RS  # noqa: E402
from app.reunioes_motor import relatorio as RL  # noqa: E402
from app.security import criar_token  # noqa: E402
from app.whatsapp import transcricao as TR  # noqa: E402

RESPOSTA_IA = {
    'dados': {'nome': 'Joao Teste', 'assunto': 'verbas rescisorias'},
    'combinados': ['Cliente envia a CTPS ate sexta'],
    'proximos_passos': ['Ligar de volta na segunda para checar a CTPS'],
    'documentos_pedidos': ['Contracheques dos ultimos 3 meses'],
    'cobrancas': ['Pagamento da parcela de entrada combinado para dia 10'],
    'pendencias': ['Nao ficou claro o nome da empresa'],
}


def ia_fake(resposta):
    def falsa(*a, **k):
        return resposta
    return falsa


def ia_fora(*a, **k):
    raise claude_plano.PlanoIndisponivel('plano Max: ponte fora do ar [429]')


print('Relatorio')
claude_plano.perguntar_json = ia_fora
vazio = RL.gerar('', 'trabalhista')
ok(vazio['ia'] is False and vazio['pendencias'], 'sem transcricao: relatorio vazio com pendencia')
sem_ia = RL.gerar('Cliente falou muito sobre a demissao.', 'trabalhista')
ok(sem_ia['ia'] is False and sem_ia['proximos_passos'] == [] and sem_ia['cobrancas'] == [],
   'IA fora do ar: nada inventado, pendencia escrita')

claude_plano.perguntar_json = ia_fake(RESPOSTA_IA)
rel = RL.gerar('transcricao qualquer', 'trabalhista')
ok(rel['ia'] is True and rel['combinados'] == ['Cliente envia a CTPS ate sexta'], 'resposta da IA estruturada')
ok(rel['dados'] == {'nome': 'Joao Teste', 'assunto': 'verbas rescisorias'}, 'dados pessoais ficam em dados')
claude_plano.perguntar_json = ia_fake({'proximos_passos': ['x' * 900, '   ', 5], 'dados': 'nao e objeto'})
lim = RL.gerar('t', 'bancario')
ok(len(lim['proximos_passos'][0]) == 300 and lim['proximos_passos'][1] == '5' and lim['dados'] == {},
   'resposta mal formada: texto cortado, vazios fora, dados invalidos viram vazio')

print('Rascunhos')
rascunhos = RS.de_relatorio(rel)
tipos = [r['tipo'] for r in rascunhos]
ok(tipos == ['tarefa', 'pedido_documento', 'cobranca'], 'rascunhos saem do relatorio: tarefa, documento, cobranca')
ok(all(r['status'] == 'rascunho' for r in rascunhos), 'todo rascunho nasce pendente de pessoa')
ok(rascunhos[1]['texto'].startswith('Pedir ao cliente: '), 'pedido de documento sai com texto para a pessoa')
nova = RS.decidir(rascunhos, 0, 'confirmar', 'advogada@teste.local', texto='Ligar segunda cedo')
ok(nova[0]['status'] == 'confirmado' and nova[0]['texto'] == 'Ligar segunda cedo' and rascunhos[0]['status'] == 'rascunho',
   'confirmar marca e troca o texto, sem mexer na lista original')
nova2 = RS.decidir(nova, 1, 'descartar', 'advogada@teste.local')
ok(nova2[1]['status'] == 'descartado', 'descartar marca como descartado')
try:
    RS.decidir(nova, 0, 'confirmar', 'x')
    ok(False, 'decidir duas vezes deveria falhar')
except ValueError:
    ok(True, 'decidir de novo um rascunho ja decidido e recusado')
try:
    RS.decidir(nova, 99, 'confirmar', 'x')
    ok(False, 'rascunho inexistente deveria falhar')
except KeyError:
    ok(True, 'rascunho inexistente e recusado')

print('Rotas e permissao')
claude_plano.perguntar_json = ia_fake(RESPOSTA_IA)
with app_teste() as (c, admin):
    from seed_admin import criar_ou_atualizar
    # ids: admin=1 (Elaine na equipe.json). O proximo usuario criado ganha id 2 = Dr. Daniel, socio que aprova.
    # Criamos o socio primeiro para que o id 2 seja dele e nao da equipe.
    asyncio.run(criar_ou_atualizar('Socio Teste', 'socio@teste.local', 'senha-de-teste-123', papel='usuario',
                                   financeiro=False))
    criar_token('socio@teste.local', 'usuario', 'Socio Teste')  # so ocupa o id 2
    asyncio.run(criar_ou_atualizar('Equipe Teste', 'equipe@teste.local', 'senha-de-teste-123', papel='usuario',
                                   financeiro=False))
    equipe = {'Authorization': 'Bearer %s' % criar_token('equipe@teste.local', 'usuario', 'Equipe Teste')}

    ok(c.post('/api/reunioes/texto', json={'area': 'trabalhista', 'texto': 'x'}).status_code == 401,
       'registrar reuniao sem login: 401')
    ok(c.post('/api/reunioes/audio', data={'area': 'trabalhista'},
              files={'arquivo': ('a.ogg', b'x', 'audio/ogg')}).status_code == 401,
       'enviar audio sem login: 401')
    ok(c.post('/api/reunioes/texto', headers=equipe, json={'area': 'trabalhista', 'texto': '  '}).status_code == 400,
       'transcricao vazia: 400')
    ok(c.post('/api/reunioes/texto', headers=equipe, json={'area': 'nada', 'texto': 'x'}).status_code == 404,
       'area inexistente: 404')

    r = c.post('/api/reunioes/texto', headers=equipe,
               json={'area': 'trabalhista', 'cliente_nome': 'Joao Teste', 'texto': 'transcricao'})
    ok(r.status_code == 201 and r.json()['status'] == 'relatorio_pronto', 'texto vira relatorio (com IA)')
    rid = r.json()['id']
    rasc = r.json()['rascunhos']
    idx_cobranca = next(x['idx'] for x in rasc if x['tipo'] == 'cobranca')
    idx_tarefa = next(x['idx'] for x in rasc if x['tipo'] == 'tarefa')

    ok(c.post('/api/reunioes/%d/rascunhos/%d/confirmar' % (rid, idx_cobranca), headers=equipe).status_code == 403,
       'equipe sem financeiro NAO confirma cobranca: 403')
    ok(c.post('/api/reunioes/%d/rascunhos/%d/confirmar' % (rid, idx_cobranca), headers=admin).status_code == 200,
       'admin (Dra. Elaine, titular) confirma cobranca')
    ok(c.post('/api/reunioes/%d/rascunhos/%d/confirmar' % (rid, idx_tarefa), headers=equipe).status_code == 200,
       'equipe confirma tarefa')
    d = c.post('/api/reunioes/%d/rascunhos/%d/confirmar' % (rid, idx_tarefa), headers=equipe)
    ok(d.status_code == 409, 'confirmar tarefa duas vezes: 409')
    ok(c.post('/api/reunioes/%d/rascunhos/99/confirmar' % rid, headers=equipe).status_code == 404,
       'rascunho inexistente: 404')
    ok(c.post('/api/reunioes/%d/rascunhos/%d/descartar' % (rid, idx_tarefa)).status_code == 401,
       'descartar sem login: 401')

    lido = c.get('/api/reunioes/%d' % rid, headers=equipe).json()
    st = {x['idx']: x['status'] for x in lido['rascunhos']}
    ok(st[idx_cobranca] == 'confirmado' and st[idx_tarefa] == 'confirmado',
       'decisoes ficam gravadas; nenhuma cobranca saiu sozinha')

    claude_plano.perguntar_json = ia_fora
    semia = c.post('/api/reunioes/texto', headers=equipe, json={'area': 'bancario', 'texto': 'outra conversa'}).json()
    ok(semia['status'] == 'sem_ia' and semia['relatorio']['pendencias'], 'sem IA: status sem_ia com pendencia visivel')

    TR.transcrever_bytes = lambda b: ''
    au = c.post('/api/reunioes/audio', headers=equipe, data={'area': 'trabalhista', 'cliente_nome': 'X'},
                files={'arquivo': ('ligacao.ogg', b'OggS' + b'0' * 200, 'audio/ogg')})
    ok(au.status_code == 201 and au.json()['status'] == 'sem_transcricao', 'audio sem transcricao: avisa, nao inventa')
    TR.transcrever_bytes = lambda b: 'Cliente pediu os contracheques.'
    claude_plano.perguntar_json = ia_fake({'documentos_pedidos': ['Contracheques']})
    au2 = c.post('/api/reunioes/audio', headers=equipe, data={'area': 'trabalhista'},
                 files={'arquivo': ('ligacao.ogg', b'OggS' + b'0' * 200, 'audio/ogg')})
    ok(au2.status_code == 201 and au2.json()['origem'] == 'audio' and au2.json()['rascunhos'][0]['tipo'] ==
       'pedido_documento', 'audio transcrito vira relatorio e pedido de documento')
    ok(c.get('/api/reunioes', headers=equipe).status_code == 200 and c.get('/api/reunioes').status_code == 401,
       'lista exige login')

fim()
