# -*- coding: utf-8 -*-
"""Apoio dos testes: banco temporario, sem rede e sem IA de verdade.

    from _apoio import app_teste, ok, fim, historico
    with app_teste() as (cliente_http, cabecalho_admin): ...
"""
import os
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BACK = RAIZ / 'SISTEMA' / 'backend'
_t = tempfile.mkdtemp(prefix='esc_teste_').replace('\\', '/')
os.environ.update(AMBIENTE='dev', DATABASE_URL='sqlite+aiosqlite:///%s/t.db' % _t, SISTEMA_DB='%s/t.db' % _t,
                  ESC_CONFIG_DIR=_t, ESC_MEDIA_DIR=_t, MEDIA_DIR=_t, ESC_PRODUCAO_DIR=_t, JWT_SECRET='x' * 50,
                  ESC_CLAUDE_PONTE='http://127.0.0.1:9')
for p in (str(BACK), str(RAIZ / 'INTEGRACOES'), str(RAIZ / 'SYNC')):
    sys.path.insert(0, p)
PASTA = _t
_n = {'ok': 0, 'falha': 0}


def ok(cond, nome):
    _n['ok' if cond else 'falha'] += 1
    print('  [%s] %s' % ('ok' if cond else 'FALHOU', nome))


def fim():
    print('\n%d verificacoes, %d falha(s)' % (_n['ok'] + _n['falha'], _n['falha']))
    sys.exit(1 if _n['falha'] else 0)


def fora_do_recesso():
    """O calendario do recesso e real (18/12/2026 a 10/01/2027). Testes de atendimento rodam com o relogio em
    10/11/2026 para o aviso nao aparecer por acidente; o teste do recesso troca o relogio sozinho."""
    from datetime import datetime
    from app.agentes_ia import recesso as RS
    RS._agora = lambda: datetime(2026, 11, 10, 10, 0, tzinfo=RS.BRT)


def historico(*falas):
    """Falas alternadas, comecando pelo cliente."""
    return [{'role': 'user' if i % 2 == 0 else 'assistant', 'content': f} for i, f in enumerate(falas)]


@contextmanager
def app_teste():
    import asyncio
    from fastapi.testclient import TestClient
    import app.main_vps as m
    from app.security import criar_token
    from seed_admin import criar_ou_atualizar
    with TestClient(m.app) as c:
        asyncio.run(criar_ou_atualizar('Admin Teste', 'admin@teste.local', 'senha-de-teste-123', papel='admin',
                                       financeiro=True))
        yield c, {'Authorization': 'Bearer %s' % criar_token('admin@teste.local', 'admin', 'Admin Teste')}
