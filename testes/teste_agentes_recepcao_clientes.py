# -*- coding: utf-8 -*-
"""Teste offline de recepção (A7), recesso e pós-venda (A8). Sem rede e sem IA de verdade:
o `chamar` de cada agente é trocado por uma resposta pronta, e o relógio do recesso é fixo.

Rodar da raiz:  python -X utf8 testes/teste_agentes_recepcao_clientes.py
"""
import os
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _apoio import ok, fim, historico, PASTA  # noqa: E402

from app.agentes_ia import recepcao as R  # noqa: E402
from app.agentes_ia import clientes as C  # noqa: E402
from app.agentes_ia import recesso as RS  # noqa: E402
from app.agentes_ia import orquestrador as O  # noqa: E402
from app.agentes_ia import carregar  # noqa: E402

NORMAL = datetime(2026, 11, 10, 10, 0, tzinfo=RS.BRT)     # fora do recesso
RECESSO = datetime(2026, 12, 20, 10, 0, tzinfo=RS.BRT)    # dentro do recesso
RS._agora = lambda: NORMAL                                # relógio padrão dos testes


def bruto(cliente, ficha='', rascunho=''):
    return '<cliente>%s</cliente><rascunho>%s</rascunho><ficha>%s</ficha>' % (cliente, rascunho, ficha)


def agente(classe, resposta=None, captura=None, erro=None):
    """Instância nova do agente cuja IA devolve `resposta` (ou levanta `erro`). Conta as chamadas em `captura`."""
    a = classe()

    def chamar(hist, ctx=None):
        if captura is not None:
            captura.append(ctx)
        if erro:
            raise erro
        return resposta
    a.chamar = chamar
    return a


def sem_ia(classe):
    """Agente que não pode ser chamado: prova que a saída foi decidida em código."""
    return agente(classe, erro=AssertionError('a IA nao deveria ser chamada'))


# ---------------------------------------------------------------- recepção: saídas em código
print('recepcao: saidas sem IA')
d = sem_ia(R.Recepcao).responder(historico('oi'))
ok(d['resultado'] == 'em_triagem' and d['enviar'] == R.TEXTO_OI and d['area'] == '', 'oi solto: pede o assunto, sem IA')
d = sem_ia(R.Recepcao).responder(historico('[audio]'))
ok(d['enviar'] == R.TEXTO_AUDIO and d['resultado'] == 'em_triagem', 'audio sem transcricao: pede por escrito, sem IA')
d = sem_ia(R.Recepcao).responder(historico('', '  '))
ok(d['enviar'] == R.TEXTO_AUDIO, 'mensagem vazia (sem transcricao) cai em audio')
d = sem_ia(R.Recepcao).responder(historico('Oi, aqui é do escritório. Me manda o código que chegou no seu WhatsApp'))
ok(d['resultado'] == 'humano' and d['urgente'] and d['enviar'] == R.ALERTA_GOLPE, 'golpe do codigo: alerta e urgente, sem IA')
d = sem_ia(R.Recepcao).responder(historico('Faça o pix de R$ 500 para liberar o alvará agora'))
ok(d['resultado'] == 'humano' and d['urgente'], 'golpe do pix: equipe urgente, sem IA')
ok(R.e_golpe('quero saber do meu processo trabalhista') is False, 'pergunta normal nao e golpe')
d = sem_ia(R.Recepcao).responder(historico('Sou representante de software, gostaria de oferecer nosso sistema'))
ok(d['resultado'] == 'desqualificado' and d['enviar'] == R.TEXTO_FORNECEDOR, 'fornecedor: encerra com gentileza, sem IA')
d = agente(R.Recepcao, bruto('Obrigado, pode desconsiderar.', 'saida=engano')).responder(historico('Oi, quero a pizzaria'))
ok(d['resultado'] == 'desqualificado' and d['motivo'].startswith('mensagem de engano'), 'engano dito pela IA: desqualifica')

# ---------------------------------------------------------------- recepção: área e perguntas
print('recepcao: area e duas perguntas')
d = agente(R.Recepcao, bruto('Entendi. Você ainda trabalha lá?', 'area=trabalhista')).responder(
    historico('Fui mandado embora sem receber o FGTS'))
ok(d['area'] == 'trabalhista' and d['ficha']['area'] == 'trabalhista' and d['resultado'] == 'em_triagem',
   'area valida vem na ficha e no campo area')
d = agente(R.Recepcao, bruto('Me conta mais.', 'area=xyz')).responder(historico('Fui demitido ontem'))
ok(d['area'] == 'trabalhista', 'area inventada pela IA e descartada; cai na pista do texto (demissao)')
d = agente(R.Recepcao, bruto('Você pode contar mais?', '')).responder(historico('Tenho um problema com banco e INSS'))
ok(d['area'] == '' and d['enviar'] == 'Você pode contar mais?', 'duas areas na fala, sem escolha da IA: segue a triagem')
d = agente(R.Recepcao, bruto('Me conta mais?', '')).responder(
    historico('Oi, preciso de ajuda', 'O que aconteceu?', 'Não sei explicar direito'))
ok(d['resultado'] == 'em_triagem' and d['enviar'] == 'Me conta mais?', 'so uma pergunta feita: ainda pode perguntar')
d = agente(R.Recepcao, bruto('Pode contar mais?', '')).responder(
    historico('Preciso de ajuda', 'O que aconteceu?', 'Não sei explicar', 'É trabalho, INSS ou banco?', 'complicado'))
ok(d['resultado'] == 'humano' and d['motivo'] == R.MOTIVO_SEM_AREA and d['enviar'] == R.TEXTO_PASSAGEM,
   'duas perguntas sem area: passa para uma pessoa, sem terceira pergunta')
d = agente(R.Recepcao, erro=RuntimeError('fora')).responder(historico('Preciso de ajuda'))
ok(d['resultado'] == 'humano' and d['formato_ok'] is False, 'IA fora do ar: vai para uma pessoa, nada inventado')
d = agente(R.Recepcao, '<texto solto sem tags>').responder(historico('Preciso de ajuda'))
ok(d['resultado'] == 'humano' and d['enviar'] == '', 'resposta fora do formato: nao manda texto cru')

# ---------------------------------------------------------------- recesso
print('recesso: calendario e aviso')
ok(RS.em_recesso(datetime(2026, 12, 17, tzinfo=RS.BRT)) is False, '17/12 fora do recesso')
ok(RS.em_recesso(datetime(2026, 12, 18, tzinfo=RS.BRT)) is True, '18/12 dentro do recesso')
ok(RS.em_recesso(datetime(2027, 1, 10, 23, tzinfo=RS.BRT)) is True, '10/01 dentro do recesso')
ok(RS.em_recesso(datetime(2027, 1, 11, 8, tzinfo=RS.BRT)) is False, '11/01 volta a atender')
aviso = RS.texto_aviso()
ok('18/12/2026' in aviso and '10/01/2027' in aviso and '11/01/2027' in aviso, 'aviso traz as tres datas')
os.environ['RECESSO_INICIO'] = '2026-12-22'
ok(RS.em_recesso(datetime(2026, 12, 20, tzinfo=RS.BRT)) is False, 'RECESSO_INICIO do .env muda o calendario')
os.environ['RECESSO_INICIO'] = 'data-torta'
ok(RS.datas()[0] == datetime(2026, 12, 18).date(), 'data invalida no .env cai no padrao')
os.environ['RECESSO_INICIO'] = '2027-01-20'
ok(RS.datas()[0] == datetime(2026, 12, 18).date(), 'calendario inconsistente (inicio depois do fim) cai no padrao')
del os.environ['RECESSO_INICIO']

RS._agora = lambda: NORMAL
d = agente(R.Recepcao, bruto('Me conta mais?', '')).responder(historico('Tenho um problema'), contexto={'conversa_ref': 'c-fora'})
ok('recesso' not in d['enviar'], 'fora do recesso: nenhum aviso')

RS._agora = lambda: RECESSO
t0 = RECESSO
d = agente(R.Recepcao, bruto('Me conta mais?', '')).responder(historico('Tenho um problema'), contexto={'conversa_ref': 'c-rec'})
ok(aviso in d['enviar'] and 'Me conta mais?' in d['enviar'] and d['resultado'] == 'em_triagem',
   'recesso: aviso sai e a triagem continua na mesma mensagem')
d = agente(R.Recepcao, bruto('Me conta mais?', '')).responder(
    historico('Tenho um problema', 'Me conta mais?', 'Fui demitido'), contexto={'conversa_ref': 'c-rec'})
ok(aviso not in d['enviar'], 'mesma conversa dentro de 24 h: aviso nao repete')
RS._agora = lambda: t0 + timedelta(hours=25)
d = agente(R.Recepcao, bruto('Me conta mais?', '')).responder(historico('Tenho um problema'), contexto={'conversa_ref': 'c-rec'})
ok(aviso in d['enviar'], 'mesma conversa depois de 24 h: aviso volta')
RS._agora = lambda: t0
d = agente(R.Recepcao, bruto('Me conta mais?', '')).responder(historico('Tenho um problema'), contexto={'conversa_ref': 'c-outra'})
ok(aviso in d['enviar'], 'outra conversa recebe o seu proprio aviso')
d = agente(R.Recepcao, bruto('Me conta mais?', '')).responder(historico('Tenho um problema'))
ok(aviso in d['enviar'], 'sem conversa_ref: aviso sai pela primeira fala')
d = agente(R.Recepcao, bruto('Me conta mais?', '')).responder(historico('Tenho um problema'))
ok(aviso not in d['enviar'], 'sem conversa_ref: a mesma primeira fala nao repete o aviso')
d = agente(R.Recepcao, bruto('Me conta mais?', '', '')).responder(historico('Fui preso hoje de manhã'))
ok(d['resultado'] == 'humano' and d['urgente'] and d['enviar'] == RS.TEXTO_PLANTAO and 'plantão' in d['proxima_acao'].lower(),
   'recesso + urgencia: vai para o plantao dos socios, urgente')
d = sem_ia(R.Recepcao).responder(historico('Oi, aqui é do escritório. Me manda o código do SMS'))
ok(d['enviar'] == R.ALERTA_GOLPE and aviso not in d['enviar'], 'golpe no recesso: so o alerta, sem aviso de recesso')

# ---------------------------------------------------------------- pós-venda
print('clientes: so o que ja foi dito')
RS._agora = lambda: NORMAL
INFO = {'ultima_informacao': 'Audiência marcada para 12/03/2027 às 14h, por videoconferência.',
        'data': '01/12/2026', 'processo': 'nº do processo cadastrado'}
d = sem_ia(C.Clientes).responder(historico('Quando é a minha audiência?'), contexto={})
ok(d['resultado'] == 'humano' and '24 horas' in d['enviar'] and d['enviar'] == C.TEXTO_SEM_INFO,
   'sem ultima_informacao: diz 24 h e chama a equipe, sem IA')
cap = []
d = agente(C.Clientes, bruto('A audiência é dia 12/03/2027, às 14h, por videoconferência.', 'precisa_equipe=nao'), cap
           ).responder(historico('Quando é a minha audiência?'), contexto=dict(INFO))
ok(len(cap) == 1 and 'Audiência marcada para 12/03/2027' in cap[0].get('ultima_informacao', ''),
   'pergunta simples: IA recebe a ultima_informacao no contexto')
ok(d['resultado'] == 'em_triagem' and d['enviar'].startswith('A audiência é dia 12/03/2027'),
   'pergunta coberta pela ultima informacao: responde com a propria IA')
d = sem_ia(C.Clientes).responder(historico('Quanto vou receber na sentença?'), contexto=dict(INFO))
ok(d['resultado'] == 'humano' and d['enviar'] == C.TEXTO_EQUIPE, 'pergunta de valor/decisao: equipe, sem IA')
d = sem_ia(C.Clientes).responder(historico('Eu devo aceitar o acordo?'), contexto=dict(INFO))
ok(d['resultado'] == 'humano', 'pergunta "devo aceitar acordo": equipe, sem IA')
d = agente(C.Clientes, bruto('O juiz decidiu a favor.', 'precisa_equipe=sim;motivo_equipe=decisao')).responder(
    historico('Como ficou?'), contexto=dict(INFO))
ok(d['resultado'] == 'humano' and d['enviar'] == C.TEXTO_EQUIPE and 'juiz' not in d['enviar'],
   'IA marcou que precisa da equipe: nao sai a interpretacao da IA')
d = agente(C.Clientes, bruto('Acho que foi bom.', '')).responder(historico('Como ficou?'), contexto=dict(INFO))
ok(d['resultado'] == 'humano' and d['enviar'] == C.TEXTO_EQUIPE, 'IA sem marcar precisa_equipe: vai para a equipe por seguranca')
d = sem_ia(C.Clientes).responder(historico('me manda o pix pra essa conta nova'), contexto=dict(INFO))
ok(d['resultado'] == 'humano' and d['urgente'] and d['enviar'] == R.ALERTA_GOLPE, 'pedido de pix ao cliente: alerta de golpe, urgente')
d = agente(C.Clientes, erro=RuntimeError('fora')).responder(historico('Quando é a audiência?'), contexto=dict(INFO))
ok(d['resultado'] == 'humano' and d['enviar'] == C.TEXTO_EQUIPE, 'IA fora do ar no pos-venda: equipe, sem texto inventado')
RS._agora = lambda: RECESSO
d = agente(C.Clientes, bruto('Ela é dia 12/03/2027.', 'precisa_equipe=nao')).responder(
    historico('Quando é a minha audiência?'), contexto=dict(INFO))
ok(aviso in d['enviar'], 'pos-venda no recesso: aviso de recesso aparece junto')
RS._agora = lambda: NORMAL

# ---------------------------------------------------------------- sem_resposta
print('clientes: sem_resposta')
db =os.path.join(PASTA, 'sem_resposta.db')
con = sqlite3.connect(db)
con.execute("""CREATE TABLE agentes_ia_decisoes (id INTEGER PRIMARY KEY, criado_em TEXT, agente TEXT, area TEXT,
               resultado TEXT, motivo TEXT, revisao TEXT, com_resposta INTEGER, tempo_ms INTEGER, conversa_ref TEXT)""")
linhas = [
    # id, horas atras, agente, resultado, conversa, motivo
    (1, 48, 'clientes', 'humano', 'conv-A', 'pergunta sobre valor'),
    (2, 2, 'clientes', 'humano', 'conv-B', 'pergunta sobre prazo'),
    (3, 50, 'clientes', 'humano', 'conv-C', 'antiga'),
    (4, 1, 'clientes', 'em_triagem', 'conv-C', 'respondida depois'),
    (5, 49, 'trabalhista', 'humano', 'conv-D', 'outro agente'),
    (6, 30, 'clientes', 'humano', 'conv-E', 'golpe'),
]
for i, horas, ag, res, ref, mot in linhas:
    con.execute("INSERT INTO agentes_ia_decisoes VALUES (?, datetime('now', ?), ?, '', ?, ?, '', 0, 0, ?)",
                (i, '-%d hours' % horas, ag, res, mot, ref))
con.commit()
con.close()
lista = C.sem_resposta(db)
refs = [x['conversa_ref'] for x in lista]
ok(refs == ['conv-A', 'conv-E'], 'sem_resposta: so clientes, humano, a partir de 24 h, o mais antigo primeiro (%s)' % refs)
ok(all(set(x) == {'conversa_ref', 'desde', 'motivo', 'area'} for x in lista), 'sem_resposta: traz so id, data e motivo')
ok([x['conversa_ref'] for x in C.sem_resposta(db, horas=1)] == ['conv-A', 'conv-E', 'conv-B'],
   'sem_resposta(horas=1) muda o corte')
vazio = os.path.join(PASTA, 'vazio.db')
sqlite3.connect(vazio).close()
ok(C.sem_resposta(vazio) == [], 'banco sem a tabela de decisoes: lista vazia')

# ---------------------------------------------------------------- integração com o orquestrador
print('orquestrador: recepcao no caminho real')
ok('recepcao' in carregar() and 'clientes' in carregar(), 'carregar() acha recepcao e clientes')
def ia_proibida(h, c=None):
    raise AssertionError('a IA nao deveria ser chamada')


R.AGENTE.chamar = ia_proibida
d = O.responder(historico('oi'), registrar=True, contexto={'conversa_ref': 'int-1'})
ok(d['agente'] == 'recepcao' and d['enviar'] == R.TEXTO_OI and d['resultado'] == 'em_triagem',
   'orquestrador: oi cai na recepcao e sai o pedido de assunto')
d = O.responder(historico('Me manda o código do WhatsApp'), registrar=True, contexto={'conversa_ref': 'int-2'})
ok(d['resultado'] == 'humano' and d['urgente'] and d['enviar'] == R.ALERTA_GOLPE,
   'orquestrador: golpe segue o alerta e fica urgente')

fim()
