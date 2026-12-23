# -*- coding: utf-8 -*-
"""Roteiro de video e texto de carrossel, pela assinatura do Claude (claude_plano). Nunca pela API paga.

O texto gerado e rascunho: passa pela revisao de publicidade (oab.py) e pela aprovacao de um socio antes de qualquer uso.
Sem IA disponivel, a resposta diz que nao gerou; nada e inventado no lugar.
"""
import re

from .. import nucleos as N
from . import tecnicas as T

ORIGEM = 'marketing-socios'

SISTEMA = """Voce escreve rascunhos de conteudo para as redes sociais de um escritorio de advocacia.
Regras que valem sempre:
- Informativo e sobrio. Linguagem simples, frases curtas, sem juridiques.
- Nunca prometa resultado, nunca diga que a pessoa vai ganhar ou receber, nunca use percentual de sucesso.
- Nunca cite preco, honorario, desconto ou gratuidade.
- Nunca compare com outros advogados e nao se diga o melhor.
- Nunca use caso real de cliente. Use exemplos genericos e claramente ficticios.
- Nao crie urgencia para contratar. Nao peca para indicar em troca de algo.
- Sem emojis. Sem travessao.
- Afirmacao juridica que nao esteja no pedido da equipe recebe [CONFERIR] ao lado. Nunca invente lei, prazo, sumula ou numero.
- Nao diga nem insinue que quem le esta gravida, doente, desempregada ou endividada: fale do tema, nao da pessoa.
- Termine com uma orientacao para procurar a equipe, sem prometer analise nem resposta em prazo."""


def _formato_pedido(formato):
    if formato == 'video':
        return ('Escreva um ROTEIRO DE VIDEO curto em cenas numeradas. Cada cena: o que aparece na tela, '
                'o que a pessoa fala (em linha propria, comecando com "Fala:") e o tempo aproximado. Ate 60 segundos no total e '
                'gancho com ate 14 palavras. Estrutura: gancho nos 3 primeiros segundos, '
                'desenvolvimento em 2 ou 3 cenas, fechamento informativo.')
    if formato == 'carrossel':
        return ('Escreva o TEXTO DE CARROSSEL com 5 a 8 slides. Formato exato: uma linha "Slide 1: titulo" (ate 7 palavras) '
                'e, na linha seguinte, um texto de no maximo 25 palavras. O primeiro slide e o gancho, o ultimo e o fechamento informativo.')
    return 'Escreva um TEXTO DE PUBLICACAO estatico, com um titulo curto e um paragrafo de no maximo 60 palavras.'


def areas_do_socio_texto(socio):
    return ', '.join(N.NUCLEOS[c].rotulo for c in N.areas_do_socio(socio)) or 'areas do escritorio'


def gerar(conteudo, socio, briefing=''):
    """-> {'ok': bool, 'texto': str, 'motivo': str}. Nunca levanta excecao para quem chama."""
    from .. import claude_plano
    area = N.nucleo(conteudo.get('area'))
    prompt = ('Area do conteudo: %s.\nTitulo de trabalho: %s\nCanal: %s\n%s\n%s\n%s\n\nPedido da equipe:\n%s'
              % (area.rotulo if area else areas_do_socio_texto(socio), conteudo.get('titulo', ''),
                 conteudo.get('canal', ''), _formato_pedido(conteudo.get('formato')), T.instrucao(conteudo.get('tecnica')),
                 'Depois do texto, escreva uma linha so com LEGENDA: e, abaixo, a legenda da publicacao (ate 80 palavras, '
                 'no maximo 5 hashtags).', (briefing or conteudo.get('briefing') or '').strip()
                 or 'Sem briefing extra: use um tema informativo sobre a area.'))
    try:
        r = claude_plano.perguntar(prompt, system=SISTEMA, origem=ORIGEM, timeout=180)
    except Exception as e:  # plano indisponivel, rede ou ponte fora: a pessoa escreve a mao
        return {'ok': False, 'texto': '', 'motivo': 'IA indisponivel agora (%s). Escreva o roteiro a mao.' % type(e).__name__}
    texto = (r.get('texto') or '').strip()
    if not texto:
        return {'ok': False, 'texto': '', 'motivo': 'A IA devolveu texto vazio. Tente de novo ou escreva a mao.'}
    partes = re.split(r'(?im)^[\W_]*legenda[\W_]*$', texto, maxsplit=1)
    return {'ok': True, 'texto': partes[0].strip(), 'legenda': partes[1].strip() if len(partes) > 1 else '', 'motivo': ''}
