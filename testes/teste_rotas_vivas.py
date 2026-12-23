# -*- coding: utf-8 -*-
"""Sobe o servidor de verdade num banco recem-criado e chama toda rota de leitura (GET sem parametro de caminho)
como sócia e como equipe, em paralelo. Nenhuma pode responder 500: instalacao nova tem de abrir todas as telas,
mesmo vazias. Sem rede externa.

    python -X utf8 testes/teste_rotas_vivas.py
"""
import asyncio
import os
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import requests

from _apoio import BACK, PASTA, fim, ok

from app.database import init_db
from app.security import criar_token
from seed_admin import criar_ou_atualizar

asyncio.run(init_db())
asyncio.run(criar_ou_atualizar('Admin Teste', 'admin@teste.local', 'senha-de-teste-123', papel='admin', financeiro=True))
asyncio.run(criar_ou_atualizar('Equipe', 'eq@teste.local', 'senha-de-teste-123', papel='usuario', financeiro=False))

with socket.socket() as s:
    s.bind(('127.0.0.1', 0))
    porta = s.getsockname()[1]
SERVIDOR = """
import requests, uvicorn
def desligada(*a, **k): raise requests.exceptions.ConnectionError('rede desligada no teste')
requests.sessions.Session.request = desligada
uvicorn.run('app.main_vps:app', port=%d, log_level='error')
""" % porta
log = open(os.path.join(PASTA, 'servidor.log'), 'w+', encoding='utf-8')
srv = subprocess.Popen([sys.executable, '-X', 'utf8', '-c', SERVIDOR], cwd=BACK, stdout=log, stderr=log)
base = 'http://127.0.0.1:%d' % porta
try:
    for _ in range(80):
        try:
            requests.get(base + '/health', timeout=2)
            break
        except requests.RequestException:
            time.sleep(0.5)
    from app.main_vps import app
    rotas = sorted(p for p, v in app.openapi()['paths'].items() if 'get' in v and '{' not in p)

    def chamar(p, cab):
        try:
            with requests.get(base + p, headers=cab, timeout=25, stream=True) as r:
                return p, r.status_code
        except requests.RequestException as e:
            return p, type(e).__name__

    for quem, email, papel in (('socia', 'admin@teste.local', 'admin'), ('equipe', 'eq@teste.local', 'usuario')):
        cab = {'Authorization': 'Bearer %s' % criar_token(email, papel, quem)}
        with ThreadPoolExecutor(6) as pool:       # cada rota duas vezes, juntas: pega corrida no primeiro acesso
            r = list(pool.map(lambda p: chamar(p, cab), [p for p in rotas for _ in (0, 1)]))
        ruins = sorted({(p, c) for p, c in r if c == 500 or isinstance(c, str)})
        for p, c in ruins:
            print('     %s %s' % (c, p))
        ok(not ruins, '%s: %d rotas de leitura sem erro 500' % (quem, len(rotas)))
        ok(sum(c == 200 for _, c in r) > 60, '%s: %d de %d respostas 200' % (quem, sum(c == 200 for _, c in r), len(r)))
finally:
    srv.terminate()
    srv.wait(10)
    log.seek(0)
    erros = [ln.strip() for ln in log.read().splitlines() if 'Error' in ln and not ln.startswith(' ')]
    for e in sorted(set(erros))[:25]:
        print('     log:', e[:200])
fim()
