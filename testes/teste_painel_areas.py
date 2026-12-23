# -*- coding: utf-8 -*-
"""Teste offline do painel por área (D1), operação nova x anterior (D2) e relatório semanal (D3).

Dados fictícios e fixos. Os totais esperados foram contados à mão sobre esses dados.
Prova central: todo número é o tamanho da lista que a tela abre, com e sem filtro de área, sócio e equipe.
"""
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _apoio import ok, fim, app_teste  # noqa: E402

from app import nucleos as N  # noqa: E402
from app.painel import acesso, comercial, juridico, numeros as NU, regras as R, relatorio  # noqa: E402

HOJE = date(2026, 12, 23)
AGORA = R.agora()


def dt(d, h=0, m=0):
    return datetime(d.year, d.month, d.day, h, m)


def d(ano, mes, dia):
    return date(ano, mes, dia)


print('D2: classificação da operação (casos de borda)')
E, D = N.ELAINE, N.DANIEL
ok(R.classificar_operacao(None, [E]) == R.A_CLASSIFICAR, 'sem data -> a classificar')
ok(R.classificar_operacao('', [E, D]) == R.A_CLASSIFICAR, 'data vazia -> a classificar')
ok(R.classificar_operacao('2027-01-01', []) == R.A_CLASSIFICAR, 'sem advogado cadastrado -> a classificar')
ok(R.classificar_operacao('lixo', [E]) == R.A_CLASSIFICAR, 'data inválida -> a classificar')
ok(R.classificar_operacao('2026-12-31', [E]) == R.ANTERIOR, '31/12/2026 só com a Dra. Elaine -> anterior')
ok(R.classificar_operacao('31/12/2026', [E]) == R.ANTERIOR, 'data no formato DD/MM/AAAA também conta')
ok(R.classificar_operacao('2026-06-01', [E, D]) == R.NOVA, 'até 2026 mas com o Dr. Daniel -> nova')
ok(R.classificar_operacao('2026-01-01', [D]) == R.NOVA, 'Dr. Daniel sozinho em 2026 -> nova')
ok(R.classificar_operacao('2027-01-01', [E]) == R.NOVA, '01/01/2027 -> nova (limite do ano)')
ok(R.classificar_operacao('2027-01-01T10:00:00', [E]) == R.NOVA, 'data com hora (ISO) -> nova')
ok(R.classificar_operacao('2026-12-31 23:59:59', [E]) == R.ANTERIOR, 'data com hora em 2026 -> anterior')
ok(R.socios_de('Dr. Daniel Romano') == (D,), 'nome do Dr. Daniel vira a chave daniel')
ok(R.socios_de('Dra. Elaine Ruman') == (E,), 'nome da Dra. Elaine vira a chave elaine')

print('Janelas da semana')
atual, ant = R.janelas(HOJE, 7)
ok(atual == (d(2026, 12, 17), d(2026, 12, 23)), 'semana atual são 7 dias até hoje')
ok(ant == (d(2026, 12, 10), d(2026, 12, 16)), 'semana anterior termina no dia antes da atual')
ok(R.chave_area('Salário-maternidade') == 'maternidade', 'rótulo com acento e hífen vira a chave')
ok(R.chave_area('Área inventada') == '', 'área desconhecida não vira chave')

# ------------------------------------------------------------------ dados fixos (comercial)
CONVERSAS = [
    {'id': 1, 'nome': 'Ana', 'telefone': '5511', 'produto': 'trabalhista', 'socio_numero': '', 'etapa': 'Aguardando a equipe',
     'status': 'aberto', 'criado_em': dt(d(2026, 12, 20), 9), 'atualizado_em': dt(d(2026, 12, 20), 9, 10),
     'nao_lidas': 0, 'responsavel': 'Dra. Elaine Ruman'},
    {'id': 2, 'nome': 'Bruno', 'telefone': '5522', 'produto': 'bancario', 'socio_numero': '', 'etapa': 'Lead Desqualificado',
     'status': 'aberto', 'criado_em': dt(d(2026, 12, 18), 10), 'atualizado_em': dt(d(2026, 12, 18), 10),
     'nao_lidas': 0, 'responsavel': ''},
    {'id': 3, 'nome': 'Carla', 'telefone': '5533', 'produto': 'previdenciario', 'socio_numero': '', 'etapa': 'Contrato / Assinatura',
     'status': 'aberto', 'criado_em': dt(d(2026, 12, 12), 8), 'atualizado_em': dt(d(2026, 12, 12), 8),
     'nao_lidas': 0, 'responsavel': ''},
    {'id': 4, 'nome': 'Dani', 'telefone': '5544', 'produto': 'bancario', 'socio_numero': '', 'etapa': 'Ganho',
     'status': 'fechado', 'criado_em': dt(d(2026, 12, 5), 8), 'atualizado_em': dt(d(2026, 12, 21), 15),
     'nao_lidas': 0, 'responsavel': ''},
    {'id': 5, 'nome': 'Eva', 'telefone': '5555', 'produto': '', 'socio_numero': 'elaine', 'etapa': 'Em Triagem',
     'status': 'aberto', 'criado_em': dt(d(2026, 12, 22), 10), 'atualizado_em': AGORA - timedelta(hours=30),
     'nao_lidas': 2, 'responsavel': ''},
    {'id': 6, 'nome': 'Fabio', 'telefone': '5566', 'produto': 'trabalhista', 'socio_numero': '', 'etapa': 'Em Triagem',
     'status': 'aberto', 'criado_em': dt(d(2026, 12, 22), 8), 'atualizado_em': AGORA - timedelta(hours=2),
     'nao_lidas': 1, 'responsavel': 'Maria Silva'},
    {'id': 7, 'nome': 'Gi', 'telefone': '5577', 'produto': 'maternidade', 'socio_numero': '', 'etapa': 'Aguardando a equipe',
     'status': 'fechado', 'criado_em': dt(d(2026, 12, 11), 8), 'atualizado_em': dt(d(2026, 12, 11), 8),
     'nao_lidas': 3, 'responsavel': ''},
]
MENSAGENS = [
    {'conversa_id': 1, 'origem': 'contato', 'criado_em': dt(d(2026, 12, 20), 9)},
    {'conversa_id': 1, 'origem': 'ia', 'criado_em': dt(d(2026, 12, 20), 9, 30)},            # 0,5 h
    {'conversa_id': 6, 'origem': 'contato', 'criado_em': dt(d(2026, 12, 22), 8)},
    {'conversa_id': 6, 'origem': 'atendente', 'criado_em': dt(d(2026, 12, 22), 12)},        # 4,0 h
    {'conversa_id': 5, 'origem': 'contato', 'criado_em': dt(d(2026, 12, 22), 10)},          # sem resposta
    {'conversa_id': 3, 'origem': 'contato', 'criado_em': dt(d(2026, 12, 12), 8)},
    {'conversa_id': 3, 'origem': 'ia', 'criado_em': dt(d(2026, 12, 12), 10)},               # 2,0 h (semana anterior)
]
MOVIMENTOS = [{'conversa_id': 4, 'para_etapa': 'Ganho', 'bloqueado': 0, 'criado_em': dt(d(2026, 12, 21), 15)},
              {'conversa_id': 7, 'para_etapa': 'Ganho', 'bloqueado': 1, 'criado_em': dt(d(2026, 12, 21), 16)}]
MOTIVOS = {2: 'Sem dívida acima de R$ 100 mil'}

COM = comercial.apurar(CONVERSAS, MENSAGENS, MOVIMENTOS, MOTIVOS, HOJE, 7)

print('D1 comercial: contagens fixas')
ids = lambda k, periodo='atual': sorted(i['id'] for i in NU.lista(COM, k, periodo=periodo))
ok(ids('chegaram') == [1, 2, 5, 6], 'chegaram na semana: 4 contatos')
ok(ids('chegaram', 'anterior') == [3, 7], 'chegaram na semana anterior: 2')
ok(ids('qualificados') == [1, 3, 4, 7], 'qualificados: 4 (inclui assinado e contrato)')
ok(ids('desqualificados') == [2], 'desqualificados: 1')
ok(NU.lista(COM, 'desqualificados')[0]['motivo'] == 'Sem dívida acima de R$ 100 mil', 'desqualificado traz o motivo')
ok(ids('aguardando_contrato') == [3], 'aguardando contrato: 1')
ok(ids('assinados') == [4], 'assinados: 1')
ok(ids('fechados_semana') == [4], 'fechados na semana: 1 (o bloqueado pela trava não conta)')
ok(ids('fechados_semana', 'anterior') == [], 'fechados na semana anterior: nenhum')
ok(ids('aguardando_resposta') == [5, 6], 'aguardando resposta: conversas abertas com mensagem não lida')
ok(ids('sem_resposta_cobrar') == [5], 'sem resposta há mais de 24 h: só a Eva (30 h)')
tempo = COM['primeira_resposta']
ok(sorted(i['id'] for i in tempo['itens']) == [1, 6], 'tempo de resposta: só quem já foi respondido')
ok(sorted(i['id'] for i in tempo['anterior']) == [3], 'tempo de resposta da semana anterior: 1 conversa')
ok([i['horas'] for i in tempo['itens'] if i['id'] == 6] == [4.0], 'horas medidas: 4,0 h para a Fabio')

print('D1 comercial: o número é o tamanho da lista (todas as combinações)')
combos = [('', '', None), ('trabalhista', '', None), ('bancario', '', None), ('previdenciario', '', None),
          ('', 'elaine', None), ('', 'daniel', None), ('', '', 'dono'), ('maternidade', 'elaine', 'dono')]
dono_maria = acesso.dono_de('Maria Silva', 'maria@x')
tudo_ok = True
for area, socio, quem in combos:
    dono = dono_maria if quem else None
    res = NU.resumo(COM, area=area, socio=socio, dono=dono)
    for k in COM:
        n_lista = len(NU.lista(COM, k, area=area, socio=socio, dono=dono))
        if res[k]['n'] != n_lista or res[k]['valor'] != n_lista and 'media_horas' not in res[k]:
            tudo_ok = False
            print('   divergencia', k, area, socio, quem, res[k]['n'], n_lista)
        if res[k]['anterior'] is not None:
            if res[k]['anterior'] != len(NU.lista(COM, k, area=area, socio=socio, dono=dono, periodo='anterior')):
                tudo_ok = False
ok(tudo_ok, 'em 8 combinações de filtro, cada número bate com a lista que a tela abre')

print('D1 comercial: separação por sócio e por equipe')
ok(len(NU.lista(COM, 'chegaram', socio='elaine')) == 3, 'chegaram da Dra. Elaine: 3 (Ana, Eva, Fabio)')
ok(len(NU.lista(COM, 'chegaram', socio='daniel')) == 1, 'chegaram do Dr. Daniel: 1 (Bruno)')
ok(len(NU.lista(COM, 'chegaram', dono=dono_maria)) == 1, 'a Maria vê só o contato que está no nome dela')
ok(len(NU.lista(COM, 'chegaram', dono=acesso.dono_de('Outra Pessoa', 'outra@x'))) == 0,
   'quem não tem nada no nome vê lista vazia (não o escritório)')

# ------------------------------------------------------------------ jurídico
PROCESSOS = [
    {'id': 1, 'numero': '0001', 'area': 'trabalhista', 'fase': 'Inicial', 'responsavel': 'Dra. Elaine Ruman',
     'data_distribuicao': '2026-03-10', 'encerrado': False},
    {'id': 2, 'numero': '0002', 'area': 'Bancário', 'fase': 'Citação', 'responsavel': 'Dr. Daniel Romano',
     'data_distribuicao': '2026-06-01', 'encerrado': False},
    {'id': 3, 'numero': '0003', 'area': 'previdenciario', 'fase': 'Perícia', 'responsavel': 'Dra. Elaine Ruman',
     'data_distribuicao': '2027-02-01', 'encerrado': False},
    {'id': 4, 'numero': '0004', 'area': 'maternidade', 'fase': '', 'responsavel': 'Dra. Elaine Ruman',
     'data_distribuicao': '', 'encerrado': False},
    {'id': 5, 'numero': '0005', 'area': 'trabalhista', 'fase': '', 'responsavel': 'Dra. Elaine Ruman',
     'data_distribuicao': '2025-01-01', 'encerrado': True},
    {'id': 6, 'numero': '0006', 'area': 'alvara', 'fase': '', 'responsavel': '', 'data_distribuicao': '2026-01-01',
     'encerrado': False},
]
PRAZOS = [
    {'chave': 'a', 'processo': '0001', 'ato': 'Intimação', 'vencimento': d(2026, 12, 30)},
    {'chave': 'b', 'processo': '0001', 'ato': 'Intimação', 'vencimento': d(2026, 12, 1)},      # já passou
    {'chave': 'c', 'processo': '0002', 'ato': 'Citação', 'vencimento': d(2027, 1, 5)},
    {'chave': 'd', 'processo': '0005', 'ato': 'Intimação', 'vencimento': d(2026, 12, 30)},     # encerrado
    {'chave': 'e', 'processo': '9999', 'ato': 'Intimação', 'vencimento': d(2026, 12, 30)},     # sem processo
]
PECAS = [
    {'id': 1, 'processo': '0001', 'skill': 'inicial', 'status': 'aguardando', 'criado_em': '2026-12-20T09:00:00'},
    {'id': 2, 'processo': '0003', 'skill': 'recurso', 'status': 'concluido', 'criado_em': '2026-12-20T09:00:00'},
    {'id': 3, 'processo': '0002', 'skill': 'contestacao', 'status': 'aguardando', 'criado_em': '2026-12-21T09:00:00'},
]
AUDIENCIAS = [
    {'processo': '0003', 'data': d(2026, 12, 30), 'subtipo': 'UNA', 'status': 'ativa'},
    {'processo': '0003', 'data': d(2027, 3, 1), 'subtipo': 'UNA', 'status': 'ativa'},          # depois de 30 dias
    {'processo': '0001', 'data': d(2026, 12, 24), 'subtipo': 'UNA', 'status': 'realizada'},
    {'processo': '0002', 'data': d(2026, 12, 22), 'subtipo': 'UNA', 'status': 'ativa'},       # já passou
]
JUR = juridico.apurar(PROCESSOS, PRAZOS, PECAS, AUDIENCIAS, HOJE)

print('D1 jurídico e D2 na prática')
ok(sorted(i['id'] for i in JUR['processos_ativos']['itens']) == [1, 2, 3, 4, 6], 'processos ativos: 5 (o encerrado sai)')
ok(sorted(i['id'] for i in JUR['prazos_abertos']['itens']) == ['a', 'c'], 'prazos abertos: 2 (passado, encerrado e sem processo ficam de fora)')
ok(sorted(i['id'] for i in JUR['pecas_fila']['itens']) == [1, 3], 'peças na fila: 2 (só as aguardando)')
ok(sorted(i['id'] for i in JUR['audiencias_proximas']['itens']) == ['0003|2026-12-30'], 'audiências em 30 dias: 1')
ok(len(JUR['operacao_nova']['itens']) == 2, 'operação nova: Dr. Daniel (0002) e 2027 (0003)')
ok(len(JUR['operacao_anterior']['itens']) == 1, 'operação anterior: só a Dra. Elaine até 2026 (0001)')
ok(len(JUR['operacao_a_classificar']['itens']) == 2, 'a classificar: sem data (0004) e sem advogado (0006)')
soma_op = sum(len(JUR[k]['itens']) for k in ('operacao_nova', 'operacao_anterior', 'operacao_a_classificar'))
ok(soma_op == len(JUR['processos_ativos']['itens']), 'as três operações somam os processos ativos')
JUR_T = NU.resumo({'x': dict(JUR['prazos_abertos'], itens=JUR['prazos_abertos']['itens'])}, area='trabalhista')
ok(JUR_T['x']['n'] == 1 and JUR_T['x']['por_area']['trabalhista'] == 1, 'prazos da trabalhista: 1 (filtro por área)')
ok(len(NU.lista(JUR, 'processos_ativos', area='alvara')) == 1, 'processo de alvará aparece na área de alvará')

print('D1 jurídico: o número é o tamanho da lista')
bate = True
for area in ('', 'trabalhista', 'bancario', 'previdenciario', 'maternidade', 'alvara'):
    res = NU.resumo(JUR, area=area)
    for k in JUR:
        if res[k]['n'] != len(NU.lista(JUR, k, area=area)):
            bate = False
ok(bate, 'para todas as áreas, cada número jurídico bate com a lista')

print('Acesso: sócio vê tudo, equipe vê o que é dela')
ids_socios = {E: 1, D: 2}
esc_socio = acesso.escopo(1, 'Dra. Elaine Ruman', 'elaine@x', ids_socios)
esc_equipe = acesso.escopo(9, 'Maria Silva', 'maria@x', ids_socios)
ok(esc_socio['eh_socio'] and esc_socio['socio'] == E and esc_socio['dono'] is None, 'sócia: sem recorte, vê tudo')
ok(not esc_equipe['eh_socio'] and esc_equipe['dono'] is not None, 'equipe: recorte por nome')
ok(esc_equipe['dono']({'responsavel': 'maria silva'}), 'recorte ignora maiúsculas e acento')
ok(esc_equipe['dono']({'responsavel': 'maria@x'}), 'recorte aceita o e-mail do responsável')
ok(not esc_equipe['dono']({'responsavel': 'Dra. Elaine Ruman'}), 'equipe não vê processo da sócia')

print('D3 relatório semanal')
texto = relatorio.montar(E, {'comercial': COM, 'juridico': JUR}, HOJE, 7)
ok('Leads que chegaram: 3 (semana anterior: 2)' in texto, 'relatório da Dra. Elaine: 3 leads, 2 na semana anterior')
ok('Fechados na semana: 0' in texto, 'relatório da Dra. Elaine: nenhum fechado (o fechamento é do Dr. Daniel)')
ok('Por que não fechou' not in texto, 'sem desqualificados da Dra. Elaine, não lista motivos')
ok('Ana' not in texto and 'Fabio' not in texto, 'relatório não cita nome de cliente')
ok('R$' not in texto, 'relatório não traz dinheiro')
texto_d = relatorio.montar(D, {'comercial': COM, 'juridico': JUR}, HOJE, 7)
ok('Por que não fechou: Sem dívida acima de R$ 100 mil (1)' in texto_d, 'relatório do Dr. Daniel traz o motivo da desqualificação')
ok('Fechados na semana: 1' in texto_d, 'relatório do Dr. Daniel: 1 fechado na semana')

print('Rotas (login e permissão)')
import app.routers.painel_areas as PA  # noqa: E402

with app_teste() as (cli, cab):
    ok(cli.get('/api/painel-areas/resumo').status_code == 401, 'resumo sem login -> 401')
    ok(cli.get('/api/painel-areas/relatorio?socio=elaine').status_code == 401, 'relatório sem login -> 401')
    PA._ids_socios = lambda: {E: 999, D: 998}          # admin de teste não é sócia
    r = cli.get('/api/painel-areas/relatorio?socio=elaine', headers=cab)
    ok(r.status_code == 403, 'relatório semanal para quem não é sócio -> 403')
    r = cli.get('/api/painel-areas/resumo', headers=cab)
    ok(r.status_code == 200 and r.json()['escopo']['eh_socio'] is False, 'resumo da equipe responde 200 sem ser sócia')
    res_http = r.json()
    ok(res_http['vazio'] is True and res_http['comercial']['chegaram']['n'] == 0,
       'banco vazio: estado de vazio, sem número inventado')
    r = cli.get('/api/painel-areas/lista?grupo=comercial&indicador=nao_existe', headers=cab)
    ok(r.status_code == 404, 'indicador desconhecido -> 404')
    r = cli.get('/api/painel-areas/lista?grupo=juridico&indicador=operacao_nova&area=xx', headers=cab)
    ok(r.status_code == 400, 'área desconhecida -> 400')
    r = cli.get('/api/painel-areas/lista?grupo=comercial&indicador=chegaram&periodo=anterior', headers=cab)
    ok(r.status_code == 200 and r.json()['n'] == 0, 'lista da semana anterior vazia responde 200 com n=0')
    r = cli.get('/api/painel-areas/lista?grupo=comercial&indicador=primeira_resposta&periodo=anterior', headers=cab)
    ok(r.status_code == 200, 'tempo de resposta tem semana anterior')
    PA._ids_socios = lambda: {E: 1, D: 998}            # o admin de teste passa a ser a Dra. Elaine
    r = cli.get('/api/painel-areas/relatorio?socio=elaine', headers=cab)
    ok(r.status_code == 200 and 'Relatório semanal' in r.json()['texto'], 'sócia lê o relatório semanal')

fim()
