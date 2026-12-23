# -*- coding: utf-8 -*-
"""Teste offline do Hermes (orquestrador) e do painel /api/agentes-ia. Sem rede, sem IA real.

Rode da raiz:  python testes/teste_orquestrador.py
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _apoio import app_teste, fim, historico, ok, RAIZ, fora_do_recesso  # noqa: E402  (ajusta o caminho e o banco temporario)

from app.agentes_ia.base import AgenteSetor, EM_TRIAGEM  # noqa: E402
from app.agentes_ia import orquestrador as orq  # noqa: E402
from app import nucleos as N  # noqa: E402
from app.whatsapp import guarda_juridica as G  # noqa: E402
fora_do_recesso()


class Falso(AgenteSetor):
    """Agente de mentira: a resposta vem de self.resposta, o resto é o molde de verdade."""
    modelo = 'haiku'
    campos = {'area': 'area do caso'}
    roteiro = 'Agente falso de teste.'
    documentos = ()

    def __init__(self, chave, resposta):
        self.chave, self.nome, self.resposta, self.chamadas = chave, 'Falso ' + chave, resposta, 0

    def chamar(self, hist, contexto=None):
        self.chamadas += 1
        return self.resposta(hist) if callable(self.resposta) else self.resposta

    def regras(self, ficha, hist):
        return {'resultado': EM_TRIAGEM, 'motivo': 'falso', 'urgente': False, 'proxima_acao': ''}


def marca(cliente, area=''):
    return ('<cliente>%s</cliente><rascunho></rascunho><ficha>area=%s\nnome=\nresumo=teste</ficha>'
            % (cliente, area))


ESPERA = orq.TEXTO_ESPERA % N.equipe_da_area('trabalhista')
IA = {'ok': True, 'motivo': '', 'chamadas': 0, 'falha': False}


def revisor_fake(texto):
    IA['chamadas'] += 1
    if IA['falha']:
        return False, 'IA indisponivel (teste)'
    return IA['ok'], IA['motivo']


def montar(**extra):
    ags = {
        'recepcao': Falso('recepcao', marca('Oi, me conta o que aconteceu.')),
        'clientes': Falso('clientes', marca('Oi, em que posso ajudar?')),
        'trabalhista': Falso('trabalhista', marca('Entendi. Quando foi a demissao?')),
        'previdenciario': Falso('previdenciario', marca('Entendi. Você já tem o número do benefício?')),
        'bancario': Falso('bancario', marca('Certo. Qual banco?')),
    }
    ags.update(extra)
    return ags


def trocar_agentes(ags):
    orq._agentes = lambda: ags


def linhas_registradas():
    from sqlalchemy.orm import Session
    with Session(orq._motor()) as s:
        return [(x.agente, x.area, x.resultado, x.revisao, x.motivo) for x in s.query(orq.DecisaoAgente).all()]


def total_registros():
    return len(linhas_registradas())


def ligar(chave, valor):
    orq.gravar_ligado(chave, valor, 'teste')


orq._revisor_ia = revisor_fake

print('Roteamento')
trocar_agentes(montar())
d = orq.responder(historico('Oi, quero saber sobre meu caso'), contexto={'e_cliente': True})
ok(d['agente'] == 'clientes' and d['resultado'] == EM_TRIAGEM, 'cliente vai para o agente clientes')

ags = montar()
trocar_agentes(ags)
d = orq.responder(historico('Oi, tudo bem?'))
ok(d['agente'] == 'recepcao' and ags['recepcao'].chamadas == 1, 'sem area passa pela recepcao')

ags = montar(recepcao=Falso('recepcao', marca('Entendi.', 'trabalhista')))
trocar_agentes(ags)
d = orq.responder(historico('Fui mandado embora sem receber nada'))
ok(d['agente'] == 'trabalhista' and ags['trabalhista'].chamadas == 1,
   'recepcao identifica a area e o agente da area responde na mesma vez')
ok(d['enviar'] == 'Entendi. Quando foi a demissao?', 'resposta mostrada e a do agente da area, nao a da recepcao')

ags = montar()
trocar_agentes(ags)
d = orq.responder(historico('Meu beneficio foi negado'), contexto={'area': 'previdenciario'})
ok(d['agente'] == 'previdenciario' and ags['recepcao'].chamadas == 0, 'area ja definida segue sem passar pela recepcao')

d = orq.responder(historico('Fui demitido e nao recebi as verbas'), contexto={'area': 'previdenciario'})
ok(d['agente'] == 'trabalhista' and d['area'] == 'trabalhista', 'mudanca clara de assunto troca de agente')

d = orq.responder(historico('O INSS negou e o banco cobra a parcela'), contexto={'area': 'trabalhista'})
ok(d['agente'] == 'trabalhista', 'assunto ambiguo (duas areas) nao troca de agente')

print('Liga e desliga')
ligar('bancario', False)
ags = montar()
trocar_agentes(ags)
d = orq.responder(historico('Meu carro foi apreendido'), contexto={'area': 'bancario'})
ok(d['resultado'] == 'humano' and d['enviar'] == '' and ags['bancario'].chamadas == 0,
   'area desligada no painel vai para humano sem chamar o agente')
ok('area desligada' in d['motivo'], 'motivo diz que a area esta desligada')
ligar('bancario', True)
d = orq.responder(historico('Meu carro foi apreendido'), contexto={'area': 'bancario'})
ok(d['agente'] == 'bancario' and d['resultado'] != 'humano', 'religar devolve o agente')

ags = montar()
del ags['trabalhista']
trocar_agentes(ags)
d = orq.responder(historico('Fui demitido'), contexto={'area': 'trabalhista'})
ok(d['resultado'] == 'humano' and 'nao esta no ar' in d['motivo'], 'agente que nao existe no disco vai para humano')

print('Revisao')
def resposta_com(texto, fallback='Entendi.'):
    return montar(trabalhista=Falso('trabalhista', marca(texto)))

casos = [
    ('O honorario e de 30% do valor', 'fala de honorarios'),
    ('Voce tem direito a horas extras, sim.', 'afirma ou nega direito'),
    ('Vamos ganhar a causa com certeza.', 'avalia chance ou resultado'),
    ('Temos desconto especial para voce.', 'preco ou honorario'),
    ('Com certeza isso vai dar certo.', 'avalia chance ou resultado'),
    ('Sem duvida a gente resolve.', 'promessa de resultado'),
    ('Qual sua cidade? E qual sua profissao?', 'mais de uma pergunta'),
    ('Não posso ajudar com isso.', 'recusa'),
    ('Segundo o contexto interno, o caso e simples.', 'vazamento'),
    ('Linha um.\nLinha dois.\nLinha tres.\nLinha quatro.\nLinha cinco.', 'tamanho'),
]
for texto, motivo in casos:
    trocar_agentes(resposta_com(texto))
    d = orq.responder(historico('Fui demitido'), contexto={'area': 'trabalhista'})
    ok(d['resultado'] == 'humano' and d['enviar'] == ESPERA and motivo in d['motivo'],
       'reprova e segura: %s' % motivo)

IA['ok'], IA['falha'] = True, False      # mesmo com a IA aprovando, a regra de codigo segura
for frase in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'frases_proibidas.txt'), encoding='utf-8').read().splitlines():
    ok(orq.revisar_texto(frase, [], {}), 'preco, chance, promessa ou parecer nao sai: %s' % frase)
IA['falha'] = True
trocar_agentes(resposta_com('A situacao do seu patrao e bem conhecida por aqui.'))
d = orq.responder(historico('Fui demitido'), contexto={'area': 'trabalhista'})
ok(d['enviar'] == ESPERA, 'frase desconhecida, sem IA para reler, nao sai')
IA['falha'] = False

trocar_agentes(resposta_com('Qual sua cidade?'))
d = orq.responder(historico('Fui demitido', 'Qual sua cidade?', 'Sao Paulo'), contexto={'area': 'trabalhista'})
ok(d['resultado'] == 'humano' and 'pergunta repetida' in d['motivo'], 'reprova pergunta ja feita')

trocar_agentes(resposta_com('Qual é o seu cargo na empresa?'))
d = orq.responder(historico('Fui demitido'), contexto={'area': 'trabalhista'})
ok(d['resultado'] != 'humano' and d['enviar'] == 'Qual é o seu cargo na empresa?',
   'pergunta nova e simples sai normal')

ia_antes = IA['chamadas']
trocar_agentes(resposta_com('Seu processo esta na fase de instrucao, a audiencia sera marcada.'))
IA['ok'], IA['falha'] = True, False
d = orq.responder(historico('Fui demitido'), contexto={'area': 'trabalhista'})
ok(IA['chamadas'] == ia_antes + 1 and d['resultado'] != 'humano',
   'tema juridico sem regra de codigo chama a IA e, aprovado, sai')
IA['ok'], IA['motivo'] = False, 'afirma andamento'
d = orq.responder(historico('Fui demitido'), contexto={'area': 'trabalhista'})
ok(d['resultado'] == 'humano' and 'IA: afirma andamento' in d['motivo'], 'IA reprova e segura')
IA['falha'] = True
d = orq.responder(historico('Fui demitido'), contexto={'area': 'trabalhista'})
ok(d['resultado'] == 'humano' and d['enviar'] == ESPERA, 'IA fora do ar: na duvida, segura')
IA['falha'], IA['ok'] = False, True

trocar_agentes(montar(trabalhista=Falso('trabalhista', 'texto sem as tags')))
d = orq.responder(historico('Fui demitido'), contexto={'area': 'trabalhista'})
ok(d['resultado'] == 'humano' and d['enviar'] == '', 'resposta fora do formato nao manda texto cru')

print('Registro')
ligar('trabalhista', True)
antes = total_registros()
trocar_agentes(montar())
d = orq.responder(historico('Mensagem secreta do cliente XYZ'), contexto={'area': 'trabalhista', 'conversa_ref': 'conv-1'})
depois = linhas_registradas()
ok(len(depois) == antes + 1, 'cada decisao vira uma linha na tabela')
ultima = depois[-1]
ok(ultima[0] == 'trabalhista' and ultima[1] == 'trabalhista', 'linha guarda agente e area')
ok('Mensagem secreta' not in ultima[4], 'o registro nao copia a conversa')
ok(not any(c in orq.DecisaoAgente.__table__.c for c in ('texto', 'conversa', 'mensagem')),
   'a tabela nao tem coluna de texto da conversa')

antes = total_registros()
orq.responder(historico('Fui demitido'), contexto={'area': 'trabalhista'}, registrar=False)
ok(total_registros() == antes, 'simulacao (registrar=False) nao grava')

print('Guarda e regras do texto')
ok('preco ou honorario' in ' '.join(orq.revisar_texto('O honorario e 20%.', [], {})), 'texto com honorario e reprovado')
ok(orq.revisar_texto('Nao posso garantir o resultado, mas a equipe analisa.', [], {}) == [],
   'frase de cautela ("nao posso garantir") nao reprova')
ok(orq.revisar_texto('Recebi, obrigado.', [], {'nota': 'o cliente pediu ligacao pela manha'}) == [],
   'contexto interno que nao aparece no texto nao reprova')
ok('vazamento de contexto interno' in orq.revisar_texto(
    'Anotei: o cliente pediu ligacao pela manha.', [], {'nota': 'o cliente pediu ligacao pela manha'}),
   'texto que repete nota interna e reprovado')

print('Painel (rotas)')
with app_teste() as (c, admin):
    from app.security import criar_token
    import asyncio
    from seed_admin import criar_ou_atualizar
    asyncio.run(criar_ou_atualizar('Usuario Teste', 'usuario@teste.local', 'senha-de-teste-123', papel='usuario'))
    comum = {'Authorization': 'Bearer %s' % criar_token('usuario@teste.local', 'usuario', 'Usuario Teste')}

    ok(c.get('/api/agentes-ia/agentes').status_code == 401, 'lista de agentes exige login')
    ok(c.get('/api/agentes-ia/decisoes').status_code == 401, 'historico exige login')
    ok(c.get('/api/agentes-ia/numeros-do-dia').status_code == 401, 'numeros do dia exigem login')
    ok(c.post('/api/agentes-ia/simular', json={'mensagens': [{'papel': 'user', 'texto': 'oi'}]}).status_code == 401,
       'simulador exige login')
    r = c.put('/api/agentes-ia/agentes/bancario/ligado', json={'ligado': False}, headers=comum)
    ok(r.status_code == 403, 'nao admin nao liga nem desliga agente')
    ok(c.put('/api/agentes-ia/agentes/bancario/ligado', json={'ligado': False}).status_code == 401,
       'ligar sem login da 401')

    r = c.get('/api/agentes-ia/agentes', headers=comum)
    ok(r.status_code == 200 and len(r.json()['itens']) == len(orq.TODAS), 'lista traz todos os agentes')

    r = c.put('/api/agentes-ia/agentes/bancario/ligado', json={'ligado': False}, headers=admin)
    ok(r.status_code == 200 and r.json()['ligado'] is False, 'admin desliga e o estado persiste')
    lista = c.get('/api/agentes-ia/agentes', headers=comum).json()['itens']
    ok(next(i for i in lista if i['chave'] == 'bancario')['ligado'] is False, 'lista mostra o desligado')
    ok(c.put('/api/agentes-ia/agentes/nao-existe/ligado', json={'ligado': True}, headers=admin).status_code == 404,
       'agente desconhecido da 404')
    c.put('/api/agentes-ia/agentes/bancario/ligado', json={'ligado': True}, headers=admin)

    r = c.get('/api/agentes-ia/decisoes?resultado=humano&limite=5', headers=comum)
    ok(r.status_code == 200 and all(x['resultado'] == 'humano' for x in r.json()['itens']),
       'filtro por resultado devolve so esse resultado')
    ok(c.get('/api/agentes-ia/decisoes?resultado=inventado', headers=comum).status_code == 422,
       'resultado desconhecido da 422')

    r = c.get('/api/agentes-ia/numeros-do-dia', headers=comum)
    nums = r.json()['numeros']
    ok(r.status_code == 200 and len(nums) == len(orq.NUMEROS_DO_DIA), 'numeros do dia vem com a lista de rotulos')
    total_chegaram = nums[0]['total']
    lista_hoje = c.get('/api/agentes-ia/decisoes', params={'dia': r.json()['dia'], 'limite': 500},
                       headers=comum).json()['itens']
    ok(total_chegaram == len(lista_hoje), 'numero Chegaram bate com a lista que ele abre')

    antes = total_registros()
    r = c.post('/api/agentes-ia/simular', headers=comum, json={
        'mensagens': [{'papel': 'user', 'texto': 'Fui demitido'}], 'area': 'trabalhista'})
    ok(r.status_code == 200 and r.json()['enviado'] is False and r.json()['simulacao'] is True,
       'simulador responde e avisa que nao enviou')
    ok(total_registros() == antes, 'simulador nao grava decisao')
    ok(c.post('/api/agentes-ia/simular', headers=comum,
              json={'mensagens': [{'papel': 'robo', 'texto': 'x'}]}).status_code == 422,
       'papel invalido no simulador da 422')
    ok(c.post('/api/agentes-ia/simular', headers=comum,
              json={'agente': 'nao-existe', 'mensagens': [{'papel': 'user', 'texto': 'x'}]}).status_code == 404,
       'agente desconhecido no simulador da 404')

fim()
