# -*- coding: utf-8 -*-
"""Onde o robô de atendimento larga o card do lead.

  - área identificada e ligada, triagem em andamento -> quadro da área, coluna "Em Triagem";
  - triagem terminada (robô encaminhou)              -> quadro da área, coluna "Aguardando a equipe";
  - área desligada em nucleos                        -> Triagem, coluna "Área a definir";
  - área não identificada                            -> fica onde está (Triagem) para gente olhar.
"""
from . import funis
from .. import nucleos as N

QUALIFICADO = funis.AGUARDANDO_EQUIPE


def destino(area, pronto):
    """(quadro, coluna) para o card, ou None quando a área ainda não é conhecida."""
    n = N.nucleo(area)
    if not n:
        return None
    if not N.ligado(n.chave):
        return funis.TRIAGEM, funis.AREA_A_DEFINIR
    return n.quadro, (funis.AGUARDANDO_EQUIPE if pronto else funis.EM_TRIAGEM)


async def escolher(db, conv, historico=None):
    """Compatibilidade com o router antigo: coluna de quem foi encaminhado."""
    return QUALIFICADO
