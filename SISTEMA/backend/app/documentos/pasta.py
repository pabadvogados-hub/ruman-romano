# -*- coding: utf-8 -*-
"""Pasta do cliente, criada SO quando o card entra em Contratacao (C5).

Estrutura: <raiz>/<SOCIO>/<AREA>/<NOME DO CLIENTE>/{ATOS INTERNOS, DOCUMENTOS DO CLIENTE, PASTA DO CLIENTE}.
Sem Google conectado, a pasta fica neste computador e o retorno avisa. Ligacao com o Drive ainda nao existe
neste modulo: quando existir, entra aqui sem mudar quem chama.
"""
import os
import re
import unicodedata
from pathlib import Path

from .. import nucleos as N

SUBPASTAS = ('ATOS INTERNOS', 'DOCUMENTOS DO CLIENTE', 'PASTA DO CLIENTE')
AVISO_SEM_DRIVE = ('Google nao conectado: a pasta ficou guardada neste computador. '
                   'Envie para o Drive quando a conexao estiver ativa.')


def raiz_local():
    return Path(os.getenv('ESC_DOCUMENTOS_DIR') or Path(__file__).resolve().parents[2] / 'uploads' / 'documentos_clientes')


def nome_pasta(nome):
    t = unicodedata.normalize('NFKD', nome or '')
    t = ''.join(c for c in t if not unicodedata.combining(c)).upper()
    t = re.sub(r'[^A-Z0-9 ._-]+', ' ', t)
    t = re.sub(r'\s+', ' ', t).strip(' ._-')
    return t[:80] or 'SEM NOME'


def criar(socio, area, nome_cliente):
    """Cria as tres subpastas (idempotente). Devolve modo, caminho e aviso."""
    if socio not in N.SOCIOS:
        raise ValueError('socio desconhecido')
    if N.nucleo(area) is None:
        raise ValueError('area desconhecida')
    base = raiz_local() / N.SOCIOS[socio]['env'] / N.nucleo(area).tag / nome_pasta(nome_cliente)
    for sub in SUBPASTAS:
        (base / sub).mkdir(parents=True, exist_ok=True)
    return {'modo': 'local', 'caminho': str(base), 'subpastas': list(SUBPASTAS), 'aviso': AVISO_SEM_DRIVE}
