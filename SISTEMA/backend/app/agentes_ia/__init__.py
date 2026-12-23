# -*- coding: utf-8 -*-
"""Agentes de atendimento, um por departamento, e o orquestrador (Hermes) que escolhe, revisa e registra.

Cada arquivo <area>.py expõe `AGENTE`, uma instância de `base.AgenteSetor`. Contrato em docs/CONTRATO_TECNICO.md.
"""
import importlib
import importlib.util

MODULOS = ('maternidade', 'previdenciario', 'trabalhista', 'bancario', 'alvara', 'imobiliario',
           'recepcao', 'clientes')


def carregar():
    """{chave: AGENTE} do que existe no disco. Um agente quebrado não derruba os outros."""
    out = {}
    for m in MODULOS:
        if importlib.util.find_spec('%s.%s' % (__name__, m)) is None:
            continue
        try:
            out[m] = importlib.import_module('.%s' % m, __name__).AGENTE
        except Exception as e:
            print('[agentes_ia] %s indisponivel: %r' % (m, e), flush=True)
    return out
