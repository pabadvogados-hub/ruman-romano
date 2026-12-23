# -*- coding: utf-8 -*-
"""Regressão dos achados da revisão independente de 23/12/2026: cobrança dupla, instalação com o .env modelo,
seed repetido, prazo na suspensão, dado de prospect e documento inválido. Sem rede.

    python -X utf8 testes/teste_revisao_independente.py
"""
import asyncio
import os
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

from _apoio import BACK, RAIZ, app_teste, fim, ok

import asaas_cobranca as AC
from app import config
from app.controladoria_motor import prazos_tribunal as PT
from app.fin_socios_motor import contas as C, contrato as FC, modelos as M, servico as S

print('Cobranca: resposta perdida nao cria segundo boleto')
no_asaas, posts = [], []


def falso(resposta_perdida, busca_ok=True):
    def req(metodo, rota, params=None, json_data=None, retries=2, socio=None):
        if metodo == 'GET':
            return (200, {'data': list(no_asaas)}) if busca_ok else (0, {'erro_conexao': 'fora'})
        posts.append(retries)
        no_asaas.append({'id': 'pay_1', 'status': 'PENDING', 'externalReference': json_data['externalReference']})
        return (0, {'erro_conexao': 'tempo esgotado'}) if resposta_perdida else (200, no_asaas[-1])
    return req


original, AC.time.sleep = AC._req, lambda s: None
AC._req = falso(True)
arg = dict(customer_id='c', valor=10, vencimento='2027-02-01', descricao='x', external_reference='r1', executar=True)
p, _, e = AC.criar_cobranca(**arg)
ok(p and p['id'] == 'pay_1' and posts == [0], 'POST sem repeticao automatica; acha a que nasceu')
AC.criar_cobranca(**arg)
ok(len(posts) == 1, 'segunda chamada nao cria outra')
AC._req = falso(False, busca_ok=False)
p, _, e = AC.criar_cobranca(**arg)
ok(p is None and e and len(posts) == 1, 'se a busca falha, nao cria: %s' % e)
AC._req = original

print('Cobranca: dois cliques')


async def dois_cliques():
    from app.database import AsyncSessionLocal, init_db
    await init_db()
    os.environ['ASAAS_API_TOKEN_ELAINE'] = 'falso'
    chamadas = []

    class Cob:
        def garantir_cliente(self, *a, **k):
            return {'id': 'c'}, False, []

        def criar_cobranca(self, *a, **k):
            import time
            chamadas.append(1)
            time.sleep(0.3)
            return {'id': 'pay_x'}, False, []
    S._asaas = lambda: (None, Cob())
    async with AsyncSessionLocal() as db:
        db.add(M.FinRascunhoCobranca(socio='elaine', area='trabalhista', cliente_nome='Teste', cpf_cnpj='52998224725',
                                     valor=10, vencimento='2027-02-01', descricao='x', origem='manual', origem_ref='t1',
                                     status='aprovado'))
        await db.commit()

    async def clique():
        async with AsyncSessionLocal() as db:
            return (await S.emitir_rascunho(db, 'elaine', 1)).status
    lento, vez = S._do_socio, []

    async def leitura_atrasada(*a):
        r = await lento(*a)
        vez.append(1)
        if len(vez) == 2:                # o segundo clique leu antes e so continua depois que o primeiro terminou
            await asyncio.sleep(0.8)
        return r
    S._do_socio = leitura_atrasada
    r = await asyncio.gather(clique(), clique(), return_exceptions=True)
    S._do_socio = lento
    ok(len(chamadas) == 1 and 'emitido' in r, 'dois cliques: uma emissao (%s)' % r)
    async with AsyncSessionLocal() as db:
        ok((await S.emitir_rascunho(db, 'elaine', 1)).payment_id == 'pay_x' and len(chamadas) == 1, 'ja emitido nao repete')


asyncio.run(dois_cliques())

print('CPF e CNPJ')
ok(FC.documento_valido('52998224725') and FC.documento_valido('11222333000181'), 'validos aceitos')
ok(not any(map(FC.documento_valido, ('52998224724', '11111111111', '11222333000180', '123'))), 'invalidos recusados')

print('Prazo com publicacao na suspensao: leitura mais cedo')
r = PT.calcular('2026-12-18', 8, 'TRT2', hoje='2026-12-23')
ok(r['publicacao'] == '2026-12-21' and r['inicio_contagem'] == '2027-01-21' and r['termo_final'] == '2027-02-01',
   'disp. 18/12, 8 dias uteis: termo %s' % r['termo_final'])
ok(any('suspensao' in a for a in r['avisos']), 'avisa que a advogada confere')
r = PT.calcular('2027-03-01', 15, 'TJSP', hoje='2026-12-23')
ok(r['termo_final'] == '2027-03-23', 'fora da suspensao nada muda: %s' % r['termo_final'])

print('Instalacao com o .env modelo sem preencher')
tmp = Path(tempfile.mkdtemp())
(tmp / 'x.env').write_text('VAZIA_TESTE=\nCHEIA_TESTE=1\n', encoding='utf-8')
config.carregar_env_para_os(tmp / 'x.env')
ok('VAZIA_TESTE' not in os.environ and os.environ.get('CHEIA_TESTE') == '1', 'chave vazia nao apaga o padrao do codigo')
# pior caso: outra porta de entrada (load_dotenv, systemd) poe o vazio no ambiente
env = dict(os.environ, DATABASE_URL='sqlite+aiosqlite:///%s' % (tmp / 'v.db').as_posix())
for linha in (RAIZ / 'config' / '.env.example').read_text(encoding='utf-8').splitlines():
    k, _, v = linha.partition('=')
    if k.isupper() and not linha.startswith('#') and not v.strip():
        env.setdefault(k, '')
codigo = ('import importlib,app.main_vps as m\n'
          'from fastapi.testclient import TestClient\n'
          'with TestClient(m.app) as c: print("SAUDE", c.get("/health").json())\n'
          'from app.routers import campanhas_produto as P; print("TETO", P._teto("trabalhista"))\n'
          'from app.juridico import timbrado as T; print("TIMBRADO", T.TAMANHO)\n')
s = subprocess.run([sys.executable, '-X', 'utf8', '-c', codigo], cwd=BACK, env=env, capture_output=True, text=True,
                   encoding='utf-8')
print('   ', [ln for ln in s.stdout.splitlines() if ln[:4] in ('SAUD', 'TETO', 'TIMB')], s.stderr[-300:] if s.returncode else '')
ok("'modulos_falha': 0" in s.stdout, 'nenhum modulo falha ao subir')
ok('TETO 1500' in s.stdout and 'TIMBRADO 12' in s.stdout, 'padroes numericos valem')

print('Seed repetido')
env['DATABASE_URL'] = 'sqlite+aiosqlite:///%s' % (tmp / 's.db').as_posix()
subprocess.run([sys.executable, '-X', 'utf8', '-c', 'import asyncio;from app.database import init_db;asyncio.run(init_db())'],
               cwd=BACK, env=env, capture_output=True)
cmd = [sys.executable, '-X', 'utf8', 'seed_equipe.py', 'e@teste.invalid', 'd@teste.invalid', 'a@teste.invalid']
um, dois, tres = (subprocess.run(cmd + x, cwd=BACK, env=env, capture_output=True, text=True, encoding='utf-8')
                  for x in ([], [], ['--redefinir-senhas']))
ok(um.returncode == 0 and um.stdout.count('senha:') == 3, 'primeira vez cria os tres')
ok(dois.returncode == 1 and 'senha:' not in dois.stdout, 'segunda vez nao troca senha de ninguem')
ok(tres.returncode == 0 and tres.stdout.count('senha:') == 3, 'troca so com --redefinir-senhas')

print('Equipe ve so nome e id dos colegas')
with app_teste() as (http, adm):
    from app.security import criar_token
    from seed_admin import criar_ou_atualizar
    asyncio.run(criar_ou_atualizar('Equipe', 'eq@teste.local', 'senha-de-teste-123', papel='usuario', financeiro=False))
    eq = {'Authorization': 'Bearer %s' % criar_token('eq@teste.local', 'usuario', 'Equipe')}
    itens = http.get('/api/auth/usuarios', headers=eq).json()['items']
    ok(itens and all(set(i) == {'id', 'nome', 'ativo'} for i in itens), 'sem e-mail nem papel')
    ok(http.get('/api/auth/usuarios').status_code == 401, 'sem login: 401')
    r = http.put('/api/fin-socios/contratos/99999/ficha', headers=adm, json={'cpf_cnpj': '52998224725', 'vencimento': '01/02/2027'})
    ok(r.status_code in (403, 404), 'ficha de cobranca exige contrato do proprio socio (%s)' % r.status_code)

print('Robo nao chama o cliente por nome que ninguem disse')
from app.agentes_ia import orquestrador as _orq  # noqa: E402
_casa = _orq._nomes_da_casa()
for _texto, _conversa, _espera in [
    ('Obrigada por me contar, Fulano. Qual a sua idade?', 'oi', 'Obrigada por me contar. Qual a sua idade?'),
    ('Oi Fulano! Tudo bem?', 'oi', 'Oi! Tudo bem?'),
    ('Fulano, entendo a sua dor.', 'oi', 'Entendo a sua dor.'),
    ('Prazer, Dani. Obrigada.', 'me chamo Daniela', 'Prazer, Dani. Obrigada.'),
    ('Diego, entendo.', 'diego exemplo', 'Diego, entendo.'),
    ('A equipe do Dr. Daniel, que assume, responde.', 'oi', 'A equipe do Dr. Daniel, que assume, responde.')]:
    _saiu = _orq.tirar_nome_estranho(_texto, _conversa, _casa)
    ok(_saiu == _espera, _saiu)
fim()
