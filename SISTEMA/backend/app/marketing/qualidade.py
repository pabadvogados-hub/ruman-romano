# -*- coding: utf-8 -*-
"""Trava de qualidade: tamanho da legenda, duração do vídeo e texto com cara de robô. Soma-se à revisão da OAB."""
import re

from .oab import ATENCAO, BLOQUEIA

LIMITE_LEGENDA = {'instagram': 2200, 'tiktok': 2200, 'youtube': 5000}
MAX_HASHTAGS = 5
SEGUNDOS_MAX = 60
PALAVRAS_POR_SEGUNDO = 2.6
CARA_DE_ROBO = ('\u2014', 'no mundo atual', 'nos dias de hoje', 'cenário atual', 'vale ressaltar', 'é importante destacar',
                'em resumo', 'mergulhar', 'desvendar', 'revolucion', 'potencializ', 'alavanc', 'descubra como',
                'imagine um mundo', 'não é apenas')
_FALA = re.compile(r'(?im)^\s*(?:fala|narra[cç][aã]o)[^:\n]*:\s*(.+)$')


def _ponto(gravidade, motivo, trecho=''):
    return {'trecho': trecho, 'motivo': motivo, 'gravidade': gravidade, 'regra': 'qualidade'}


def segundos_de_fala(roteiro):
    """Tempo estimado só das falas marcadas. None quando o roteiro não separa as falas."""
    falas = ' '.join(_FALA.findall(roteiro or ''))
    return round(len(falas.split()) / PALAVRAS_POR_SEGUNDO) if falas else None


def conferir(roteiro, legenda, formato, canal):
    pontos, tudo = [], ('%s\n%s' % (roteiro or '', legenda or '')).lower()
    limite = LIMITE_LEGENDA[canal]
    if len(legenda or '') > limite:
        pontos.append(_ponto(BLOQUEIA, 'Legenda com %d caracteres. O limite do canal é %d.' % (len(legenda), limite)))
    tags = len(re.findall(r'#\w+', legenda or ''))
    if tags > MAX_HASHTAGS:
        pontos.append(_ponto(ATENCAO, '%d hashtags. Até %d é suficiente.' % (tags, MAX_HASHTAGS)))
    seg = segundos_de_fala(roteiro) if formato == 'video' else None
    if seg and seg > SEGUNDOS_MAX:
        pontos.append(_ponto(ATENCAO, 'Falas somam cerca de %d segundos. O alvo é até %d.' % (seg, SEGUNDOS_MAX)))
    pontos += [_ponto(ATENCAO, 'Expressão com cara de texto automático: reescrever.', s) for s in CARA_DE_ROBO if s in tudo]
    if '[conferir' in tudo:
        pontos.append(_ponto(BLOQUEIA, 'Há um ponto marcado como [CONFERIR]. Resolva antes de aprovar.', '[CONFERIR]'))
    return pontos
