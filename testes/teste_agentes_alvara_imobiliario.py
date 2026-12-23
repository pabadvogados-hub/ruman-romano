# -*- coding: utf-8 -*-
"""Teste offline dos agentes do alvará para menores (Helena) e do imobiliário (Marcos).

Sem rede e sem IA: a IA é trocada por um falso cliente que conta as chamadas.

    python -X utf8 testes/teste_agentes_alvara_imobiliario.py
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _apoio import ok, fim, historico  # noqa: E402

from app import nucleos as N  # noqa: E402
from app.agentes_ia import base as BASE  # noqa: E402
from app.agentes_ia import alvara as AL  # noqa: E402
from app.agentes_ia import imobiliario as IM  # noqa: E402
from app.agentes_ia.base import DESQUALIFICADO, EM_TRIAGEM, HUMANO, QUALIFICADO  # noqa: E402

A = AL.AGENTE
I = IM.AGENTE


class _Bloco:
    type = 'text'

    def __init__(self, text):
        self.text = text


class _Resposta:
    def __init__(self, text):
        self.content = [_Bloco(text)]


class _FalsoCliente:
    """Conta as chamadas à IA. Responde o que `texto` mandar, ou falha se `texto` for None."""
    chamadas = 0
    texto = None

    @property
    def messages(self):
        return self

    def create(self, **kw):
        _FalsoCliente.chamadas += 1
        if _FalsoCliente.texto is None:
            raise RuntimeError('IA fora do ar (teste)')
        return _Resposta(_FalsoCliente.texto)


BASE.cliente_ia = lambda origem: _FalsoCliente()
os.environ.pop('NUCLEO_IMOBILIARIO_ON', None)     # estado padrão: desligado, como nasce no nucleos

print('Alvará para menores (Helena)')
ok(A.chave == 'alvara' and A.nome == 'Helena', 'agente do alvará com nome Helena')
ok(N.socio_da_area('alvara') == N.DANIEL and 'Dr. Daniel' in A.equipe, 'alvará responde ao Dr. Daniel')
ok(N.ligado('alvara'), 'alvará nasce ligado')
ok(A.regras({}, historico('oi'))['resultado'] == EM_TRIAGEM, 'ficha vazia: triagem')
ok(A.regras({'idade_menor': '16'}, historico('oi'))['resultado'] == EM_TRIAGEM,
   'com idade e sem finalidade: pergunta para que é o alvará')
r16 = A.regras({'idade_menor': '16 anos', 'finalidade': 'viagem'}, historico('oi'))
ok(r16['resultado'] == HUMANO and 'escopo do produto' in r16['motivo'],
   'menor com finalidade: vai para uma pessoa, com escopo do produto como pendência')
ok(A.regras({'idade_menor': '0', 'finalidade': 'receber valor'}, historico('oi'))['resultado'] == HUMANO,
   'bebê (0 anos) é menor: entra no fluxo')
ok(A.regras({'idade_menor': '18', 'finalidade': 'viagem'}, historico('oi'))['resultado'] == HUMANO
   and 'fora do produto' in A.regras({'idade_menor': '18', 'finalidade': 'viagem'}, historico('oi'))['motivo'],
   'maior de 18 anos não entra como menor: uma pessoa confere')
ok(A.regras({'idade_menor': '', 'finalidade': 'viagem'}, historico('oi'))['resultado'] == EM_TRIAGEM,
   'idade vazia continua em triagem')
ok(A.regras({'idade_menor': 'dezessete', 'finalidade': 'viagem'}, historico('oi'))['resultado'] == EM_TRIAGEM,
   'idade em palavra sem número pergunta de novo')
ok(A.regras({'idade_menor': '15', 'finalidade': 'viagem', 'ja_tem_advogado': 'sim'},
            historico('oi'))['resultado'] == HUMANO, 'já tem advogado: pessoa, sem falar com o advogado atual')
ok('processo' in A.regras({'idade_menor': '15', 'finalidade': 'viagem', 'ja_tem_processo': 'sim'},
                          historico('oi'))['motivo'], 'processo já existente vai para a conferência')
ok(A.regras({'idade_menor': '15', 'finalidade': 'viagem'}, historico('oi'))['resultado'] != QUALIFICADO,
   'o robô nunca qualifica alvará antes de o escopo ser confirmado')

print('Alvará: mensagem ao cliente')
d = A.decidir({'cliente': 'Procure outro advogado para isso.', 'rascunho': '', 'ficha': {}, 'formato_ok': True},
              historico('oi'))
ok('outro advogado' not in d['enviar'] and 'Dr. Daniel' in d['enviar'],
   'mensagem que manda procurar outro advogado é trocada por frase segura')
d = A.decidir({'cliente': 'Vai sair R$ 800 de taxa.', 'rascunho': '', 'ficha': {}, 'formato_ok': True},
              historico('quanto custa?'))
ok('R$' not in d['enviar'] and any(s['tipo'] == 'resposta' for s in d['segurar']),
   'valor de taxa não sai para o cliente')
d = A.decidir({'cliente': 'Vai dar certo.', 'rascunho': 'Sugestão: a equipe confere a viabilidade.',
               'ficha': {}, 'formato_ok': True}, historico('vai dar certo?'))
ok(any(s['tipo'] == 'duvida' for s in d['segurar']) and 'viabilidade' not in d['enviar'],
   'pergunta de chance vai ao rascunho do advogado')
d = A.decidir({'cliente': 'texto solto', 'rascunho': '', 'ficha': {}, 'formato_ok': False}, historico('oi'))
ok(d['resultado'] == HUMANO and d['enviar'] == '', 'resposta fora do formato não é enviada')

print('Alvará: briefing e sistema')
b = A.briefing({'nome': 'Fulano', 'idade_menor': '14', 'finalidade': 'viagem internacional'}, historico('oi'))
ok('NOTA INTERNA' in b and 'Idade do menor: 14' in b and 'viagem internacional' in b, 'briefing traz idade e finalidade')
ok('Pendente de definição' in b and 'Falta confirmar' in b, 'briefing aponta o que o Dr. Daniel ainda define')
b0 = A.briefing({}, historico('oi'))
ok('sem nome' in b0 and 'idade do menor' in b0, 'briefing sem dados não quebra')
s = A.system({'Contexto': 'teste'})
ok('Helena' in s and 'NÃO é advogado' in s and 'idade_menor=' in s, 'prompt traz persona e campos')

print('Alvará: IA fora do ar')
_FalsoCliente.texto = None
out = A.responder(historico('oi'), nome_cliente='Fulano')
ok(out['resultado'] == HUMANO and out['enviar'] == '' and out['formato_ok'] is False,
   'IA fora do ar: nada é enviado e o caso vai para uma pessoa')
_FalsoCliente.texto = ('<cliente>Oi! Sou a Helena. Qual é o seu nome?</cliente>'
                       '<rascunho></rascunho><ficha>nome=Fulano</ficha>')
_FalsoCliente.chamadas = 0
out = A.responder(historico('oi'), nome_cliente='')
ok(_FalsoCliente.chamadas == 1 and 'Helena' in out['enviar'], 'com IA no ar, a resposta da IA é usada')

print('Imobiliário (Marcos): desligado por padrão')
ok(I.chave == 'imobiliario' and I.nome == 'Marcos', 'agente imobiliário com nome Marcos')
ok(N.socio_da_area('imobiliario') == N.DANIEL, 'imobiliário responde ao Dr. Daniel')
ok(not N.ligado('imobiliario'), 'imobiliário nasce desligado')
_FalsoCliente.chamadas = 0
_FalsoCliente.texto = '<cliente>Oi, sou o Marcos.</cliente><rascunho></rascunho><ficha>nome=Fulano</ficha>'
out = I.responder(historico('oi'), nome_cliente='Fulano')
ok(_FalsoCliente.chamadas == 0, 'desligado: não chama a IA')
ok(out['enviar'] == '' and out['segurar'] == [] and out['pronto'] is False,
   'desligado: não envia, não segura nada e não fica pronto para pessoa')
ok('NUCLEO_IMOBILIARIO_ON' in out['motivo'] and out['nome'] == 'Fulano', 'desligado: motivo registrado')

print('Imobiliário: ligado pelo config/.env')
os.environ['NUCLEO_IMOBILIARIO_ON'] = '1'
try:
    ok(N.ligado('imobiliario'), 'NUCLEO_IMOBILIARIO_ON=1 liga a área')
    _FalsoCliente.chamadas = 0
    out = I.responder(historico('oi'), nome_cliente='Fulano')
    ok(_FalsoCliente.chamadas == 1 and out['enviar'] == 'Oi, sou o Marcos.',
       'ligado: atende e a resposta da IA passa pela triagem')
finally:
    os.environ.pop('NUCLEO_IMOBILIARIO_ON', None)
ok(not N.ligado('imobiliario'), 'depois de desligar de novo, volta a não atender')

print('Imobiliário: regras de quitação')
ok(I.regras({}, historico('oi'))['resultado'] == EM_TRIAGEM, 'ficha vazia: triagem')
ok(I.regras({'imovel_financiado': 'não'}, historico('oi'))['resultado'] == DESQUALIFICADO,
   'imóvel não financiado: desqualificado')
ok(I.regras({'imovel_financiado': 'sim'}, historico('oi'))['resultado'] == EM_TRIAGEM,
   'financiado sem saber se está quitado: pergunta')
ok(I.regras({'imovel_financiado': 'sim', 'financiamento_quitado': 'não'}, historico('oi'))['resultado'] == HUMANO,
   'financiamento ainda em andamento: uma pessoa vê o saldo')
rq = I.regras({'imovel_financiado': 'sim', 'financiamento_quitado': 'sim', 'banco': 'Banco X'}, historico('oi'))
ok(rq['resultado'] == QUALIFICADO and 'banco não informado' not in rq['motivo'], 'quitado com banco: qualificado')
ok('banco não informado' in I.regras({'imovel_financiado': 'sim', 'financiamento_quitado': 'sim'},
                                     historico('oi'))['motivo'], 'quitado sem banco: pendência no motivo')
ok(I.regras({'imovel_financiado': 'sim', 'ja_tem_advogado': 'sim'}, historico('oi'))['resultado'] == HUMANO,
   'já tem advogado: uma pessoa, sem falar com o advogado atual pelo robô')

print('Imobiliário: briefing')
bi = I.briefing({'nome': 'Fulano', 'imovel_financiado': 'sim', 'financiamento_quitado': 'sim', 'banco': 'Banco X'},
                historico('oi'))
ok('NOTA INTERNA' in bi and 'quitação' in bi and 'Banco X' in bi, 'briefing de quitação traz banco e caso')
ok('Pendente de definição' in bi, 'briefing registra o que o Dr. Daniel ainda define')
bi0 = I.briefing({}, historico('oi'))
ok('sem nome' in bi0 and 'Falta confirmar' in bi0, 'briefing vazio não quebra')
d_fmt = I.decidir({'cliente': 'texto solto', 'rascunho': '', 'ficha': {}, 'formato_ok': False}, historico('oi'))
ok(d_fmt['enviar'] == '' and d_fmt['resultado'] == HUMANO, 'imobiliário: resposta fora do formato não é enviada')

fim()
