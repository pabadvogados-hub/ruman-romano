# -*- coding: utf-8 -*-
"""Publicacoes (C1, C2): classificacao, triagem, aviso ao cliente, permissao e idempotencia. Offline, sem IA.

    python testes/teste_publicacoes_cliente.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _apoio import app_teste, ok, fim  # noqa: E402

from app.publicacoes import avisos as AV  # noqa: E402
from app.publicacoes import classificador as CL  # noqa: E402
from app.publicacoes import fluxo as FX  # noqa: E402
from app.publicacoes.modelo import APROVADA  # noqa: E402
from app.security import criar_token  # noqa: E402

HOJE = '2026-12-23'
SENTENCA = 'Vistos. JULGO PROCEDENTE EM PARTE o pedido. Sentenca publicada. Intime-se.'
ATA = 'Foi lavrada a ata de audiencia de instrucao. Partes ouvidas.'
AUDIENCIA = 'Designo audiencia de instrucao e julgamento para 10/05/2027, 14h30.'
PERICIA = 'Nomeio perito. Apresentem quesitos no prazo de 15 dias.'
ANDAMENTO = 'Juntada de comprovante. Cumpra-se a parte autora.'

print('Classificacao')
ok(CL.classificar(SENTENCA)['tipo'] == 'sentenca' and CL.classificar(SENTENCA)['confianca'] == 'alta', 'sentenca com confianca alta')
ok(CL.classificar(ATA)['tipo'] == 'ata', 'ata de audiencia')
ok(CL.classificar(AUDIENCIA)['tipo'] == 'audiencia_designada', 'audiencia designada')
ok(CL.classificar(PERICIA)['tipo'] == 'pericia', 'pericia (nomeacao de perito)')
ok(CL.classificar(ANDAMENTO)['tipo'] == 'andamento' and CL.classificar(ANDAMENTO)['confianca'] == 'baixa', 'andamento com confianca baixa')

print('Avisos ao cliente')
ok(AV.texto('sentenca') and 'prazo' not in AV.texto('sentenca').lower(), 'aviso de sentenca sem prazo')
ok(AV.texto('audiencia_designada') == '', 'audiencia sem data nao gera aviso')
ok(AV.texto('andamento') == '', 'andamento nao gera aviso ao cliente')
ok(AV.seguro('Seu processo ganhou prazo de 15 dias.') is False, 'aviso com prazo/ganhou e recusado')
ok(AV.seguro('Foi marcada uma audiencia \u2014 confira.') is False, 'aviso com travessao e recusado')
ok(all(AV.seguro(AV.texto(t, 'dia 10/05/2027, 14h30') or 'x') for t in ('sentenca', 'ata', 'audiencia_designada', 'pericia')),
   'modelos padrao passam na checagem')

print('Triagem e contagem')
t = FX.triar({'texto': SENTENCA, 'processo': '0001', 'disponibilizacao': '2026-03-02', 'tribunal': 'TJSP',
              'orgao': 'Vara Civel de Sao Paulo', 'area': 'previdenciario'}, hoje=HOJE)
ok(t['termo_final'] == '2026-03-24' and t['vencimento_interno'] == '2026-03-20',
   'sentenca civel: recurso de 15 dias uteis, termo 24/03/2026 (conta a mao)')
ok('CPC art. 1.003' in t['fundamento'], 'fundamento do recurso cita a norma com (conferir)')
t2 = FX.triar({'texto': SENTENCA, 'processo': '0002', 'disponibilizacao': '2026-03-02', 'tribunal': 'TRT2',
               'orgao': '1a Vara do Trabalho de Sao Paulo', 'classe': 'ATOrd', 'area': 'trabalhista'}, hoje=HOJE)
ok(t2['termo_final'] == '2026-03-13' and t2['vencimento_interno'] == '2026-03-11',
   'sentenca trabalhista: recurso de 8 dias uteis, termo 13/03/2026 (conta a mao)')
t3 = FX.triar({'texto': ANDAMENTO, 'processo': '0003', 'disponibilizacao': '2026-03-02', 'tribunal': 'TJSP',
               'orgao': 'Vara Civel', 'area': 'previdenciario'}, hoje=HOJE)
ok(t3['termo_final'] == '' and not any('nao identificado' in a for a in t3['avisos']),
   'andamento: sem prazo calculado e sem aviso falso de prazo')
ok(t['socio'] == 'elaine' and t['area'] == 'previdenciario', 'area e socio vem de nucleos')

print('API: permissao, registro e decisao')
with app_teste() as (c, admin):
    from seed_admin import criar_ou_atualizar
    import asyncio
    asyncio.run(criar_ou_atualizar('Equipe Teste', 'equipe@teste.local', 'senha-de-teste-123', papel='equipe',
                                   financeiro=False))
    equipe = {'Authorization': 'Bearer %s' % criar_token('equipe@teste.local', 'equipe', 'Equipe Teste')}
    corpo = {'processo': '0100001-00.2026.8.26.0100', 'tribunal': 'TJSP', 'orgao': 'Vara Civel de Sao Paulo',
             'area': 'previdenciario', 'texto': SENTENCA, 'disponibilizacao': '2026-03-02', 'cliente_nome': 'Cliente Ficticio'}

    ok(c.get('/api/publicacoes-cliente').status_code == 401, 'lista sem login: 401')
    ok(c.post('/api/publicacoes-cliente/registrar', json=corpo).status_code == 401, 'registrar sem login: 401')
    ok(c.post('/api/publicacoes-cliente/registrar', json=corpo, headers=equipe).status_code == 403,
       'registrar por quem nao e admin: 403')
    ok(c.post('/api/publicacoes-cliente/varredura', headers=equipe).status_code == 403, 'varredura por equipe: 403')
    r = c.post('/api/publicacoes-cliente/registrar', json=corpo, headers=admin)
    ok(r.status_code == 200 and r.json()['criada'] is True, 'admin registra a publicacao')
    pid = r.json()['publicacao']['id']
    r2 = c.post('/api/publicacoes-cliente/registrar', json=corpo, headers=admin)
    ok(r2.status_code == 200 and r2.json()['criada'] is False, 'mesma publicacao de novo nao duplica')
    ok(c.post('/api/publicacoes-cliente/registrar', json=dict(corpo, area='inventada'), headers=admin).status_code == 422,
       'area desconhecida: 422')
    ok(c.get('/api/publicacoes-cliente', headers=equipe).json()[0]['id'] == pid, 'equipe le a lista')
    ok(c.post('/api/publicacoes-cliente/%d/decidir' % pid, json={'acao': 'enviar_aviso'}, headers=admin).status_code == 422,
       'enviar aviso sem conversa vinculada: 422 (fica so rascunho)')
    ok(c.post('/api/publicacoes-cliente/%d/decidir' % pid, json={'acao': 'enviar_aviso'}, headers=equipe).status_code == 403,
       'decidir por equipe: 403')
    ok(c.post('/api/publicacoes-cliente/%d/decidir' % pid, json={'acao': 'aprovar'}, headers=admin).json()['status'] == APROVADA,
       'admin aprova e fica pronto para protocolar (ponto de encaixe)')
    ok(c.post('/api/publicacoes-cliente/%d/decidir' % pid, json={'acao': 'x'}, headers=admin).status_code == 422,
       'acao invalida: 422')
    res = c.get('/api/publicacoes-cliente/resumo', headers=equipe).json()
    ok(res['por_status'].get('aprovada') == 1 and res['por_tipo'].get('sentenca') == 1, 'resumo bate com a lista')
    v = c.post('/api/publicacoes-cliente/varredura', headers=admin)
    ok(v.status_code == 200 and v.json()['aguardando_revisao'] == 0, 'varredura e so leitura e acha 0 aguardando')
    p2 = c.post('/api/publicacoes-cliente/registrar', json=dict(corpo, processo='0100002', texto=AUDIENCIA, quando=''),
                headers=admin).json()['publicacao']
    ok(p2['aviso_cliente'] == '' and any('sem data' in a for a in p2['avisos']), 'audiencia sem data: sem aviso e com pendencia')
    ok(c.post('/api/publicacoes-cliente/%d/decidir' % p2['id'], json={'acao': 'descartar'}, headers=admin).json()['status']
       == 'descartada', 'descartar grava o status')

fim()
