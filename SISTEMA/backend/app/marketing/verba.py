# -*- coding: utf-8 -*-
"""Régua de verba: passo pequeno, espaço entre passos e conjunto aprendendo não se mexe.

Mudança grande de verba pode reabrir a fase de aprendizado da Meta e encarecer o contato. Por isso o sistema recusa
o salto e mostra a escada até o valor desejado.
"""
LIMITE = 0.20
DIAS_ENTRE = 3


def passo(atual, alvo):
    if not atual or atual <= 0:
        return round(alvo, 2)
    if alvo >= atual:
        return round(min(alvo, atual * (1 + LIMITE)), 2)
    return round(max(alvo, atual * (1 - LIMITE)), 2)


def escada(atual, alvo):
    passos, v = [], round(float(atual), 2)
    while abs(v - alvo) > 0.005 and len(passos) < 60:
        novo = passo(v, alvo)
        if novo == v:           # valor tão baixo que 20% não chega a um centavo
            break
        v = novo
        passos.append(v)
    return passos


def motivo_para_recusar(atual, novo, dias_do_ultimo=None):
    """Texto do motivo, ou '' quando a mudança cabe na régua."""
    if atual and abs(novo - atual) > atual * LIMITE + 0.01:
        caminho = ', '.join(('%.2f' % v).replace('.', ',') for v in escada(atual, novo)[:6])
        return ('Mudança acima de 20%% de uma vez. Caminho sugerido, um passo a cada %d dias: R$ %s.' % (DIAS_ENTRE, caminho))
    if dias_do_ultimo is not None and dias_do_ultimo < DIAS_ENTRE:
        return 'A verba desta campanha mudou há menos de %d dias. Espere completar para comparar.' % DIAS_ENTRE
    return ''
