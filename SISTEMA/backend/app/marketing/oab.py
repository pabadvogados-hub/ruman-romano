# -*- coding: utf-8 -*-
"""Revisao automatica de publicidade da advocacia antes da aprovacao de socio.

Triagem por regras, de proposito simples e explicavel. Nao substitui a leitura humana e nao decide sozinha
se o texto pode ir ao ar: so aponta. "bloqueia" impede a aprovacao; "atencao" pede que o socio olhe e assuma.
Base: Provimento 205/2021 do Conselho Federal da OAB (publicidade informativa, sobria, sem promessa de resultado,
sem captacao indevida, sem comparacao e sem autopromocao desleal). Texto do caput e do paragrafo 2 do art. 4 lido em
oab.org.br em 23/12/2026: vigente, sem alteracao ou revogacao no repositorio. Revisao em andamento na OAB (sem texto
novo publicado ate 17/11/2026, segundo fontes secundarias). Ver docs/FONTES.md. Nao substitui a leitura humana.
"""
import json
import re
import unicodedata

BLOQUEIA, ATENCAO = 'bloqueia', 'atencao'

# (gravidade, regex sobre o texto normalizado, motivo, regra)
REGRAS = (
    (BLOQUEIA, r'\bgarant\w*', 'Promessa de resultado ("garante", "garantia").', 'promessa de resultado'),
    (BLOQUEIA, r'\b100\s?%|\bcem por cento\b', 'Percentual absoluto de sucesso ou certeza.', 'promessa de resultado'),
    (BLOQUEIA, r'\d+\s?%\s+de\s+(sucesso|exito|aprovacao|vitoria)',
     'Taxa de sucesso informada sem base verificavel.', 'promessa de resultado'),
    (BLOQUEIA, r'\bcerteza de (ganho|vitoria|sucesso|resultado|receber)|\bsem risco\b|\bsem chance de perder\b',
     'Certeza ou ausencia de risco no resultado.', 'promessa de resultado'),
    (BLOQUEIA, r'\bvoce (vai|va) (ganhar|receber)|\bganhar a causa\b|\bganhar o processo\b',
     'Afirma que a pessoa vai ganhar ou receber.', 'promessa de resultado'),
    (BLOQUEIA, r'\bmelhor (que|do que) (os|outros|o outro|todos|a concorrencia)|\bmais barat\w* (que|do que)',
     'Comparacao com outros advogados ou escritorios.', 'comparacao'),
    (BLOQUEIA, r'\bo melhor (advogado|escritorio)|\bmelhor advogad\w+ d[oa]|\bo maior escritorio\b',
     'Superlativo sobre a propria atuacao, sem comprovacao.', 'autopromocao'),
    (BLOQUEIA, r'\bindique\b.{0,60}\b(ganhe|receba|comissao|recompensa)|\bcomissao\b',
     'Oferta de comissao ou recompensa por indicacao (captacao indevida).', 'captacao'),
    (BLOQUEIA, r'\b(decisao|sentenca|acordao|liminar|tutela) (favoravel|ganha|vitoriosa)'
               r'|\b(ganhamos|ganhei|conseguimos|conseguiu|obtivemos|obteve|obtive)\b.{0,40}'
               r'\b(causa|processo|indeniza\w*|aposentadoria|beneficio|revisao|vitoria|sucesso|exito|resultado|acordo)',
     'Referencia a decisao judicial ou resultado obtido em processo (Provimento 205/2021, art. 4, paragrafo 2).',
     'resultado de processo'),
    (ATENCAO, r'r\$\s?\d', 'Valor em reais: honorarios e precos so com decisao do socio.', 'honorarios'),
    (ATENCAO, r'\b(gratis|gratuit[oa]|desconto|promocao|parcelad[oa]|sem custo)\b',
     'Gratuidade, desconto ou parcelamento: tratar como honorario, com decisao do socio.', 'honorarios'),
    (ATENCAO, r'\b(depoimento|meu cliente|nosso cliente|caso real|cliente (ganhou|recebeu))',
     'Caso de cliente: so com autorizacao por escrito e sem identificacao.', 'sigilo do cliente'),
    (ATENCAO, r'\bespecialista\b|\bespecializad[oa]\b',
     'Especialidade so pode ser anunciada com titulo ou area comprovada.', 'especializacao'),
    (ATENCAO, r'\b(ultimas vagas|ultima chance|so hoje|somente hoje|corra|urgente)\b',
     'Urgencia que pressiona a contratacao (captacao).', 'captacao'),
    (ATENCAO, r'\bem \d+ dias\b|\bem \d+ meses\b|\brapid[oa] e facil\b',
     'Prazo ou facilidade prometida: conferir se e verdade e se cabe em publicidade.', 'promessa de prazo'),
)
_COMPILADAS = tuple((g, re.compile(p), m, r) for g, p, m, r in REGRAS)


def _normalizar(texto):
    sem_acento = unicodedata.normalize('NFKD', texto or '')
    sem_acento = ''.join(c for c in sem_acento if not unicodedata.combining(c))
    return sem_acento.lower().replace('\u2013', '-').replace('\u2014', '-')


def revisar(texto):
    """-> {'ok': bool, 'pontos': [{trecho, motivo, gravidade, regra}]}. ok = nenhum ponto 'bloqueia'."""
    original = (texto or '').strip()
    if not original:
        return {'ok': False, 'pontos': [{'trecho': '', 'motivo': 'Nada para revisar: o texto esta vazio.',
                                         'gravidade': BLOQUEIA, 'regra': 'texto vazio'}]}
    norm = _normalizar(original)
    pontos, vistos = [], set()
    for gravidade, rx, motivo, regra in _COMPILADAS:
        for m in rx.finditer(norm):
            chave = (regra, m.start() // 80)
            if chave in vistos:
                continue
            vistos.add(chave)
            # trecho do texto original na mesma posicao (normalizacao preserva o comprimento na maioria dos casos)
            ini, fim = max(0, m.start() - 20), min(len(norm), m.end() + 20)
            pontos.append({'trecho': original[ini:fim].strip() if len(original) == len(norm) else m.group(0),
                           'motivo': motivo, 'gravidade': gravidade, 'regra': regra})
    ok = not any(p['gravidade'] == BLOQUEIA for p in pontos)
    return {'ok': ok, 'pontos': pontos}


def pontos_json(resultado):
    return json.dumps(resultado.get('pontos') or [], ensure_ascii=False)


def pontos_de(texto_json):
    try:
        return json.loads(texto_json or '[]')
    except ValueError:
        return []
