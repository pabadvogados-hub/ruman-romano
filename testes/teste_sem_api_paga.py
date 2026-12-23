# -*- coding: utf-8 -*-
"""Teste offline dos caminhos sem API paga: sem a assinatura do Claude, nada cai na API nem na IA de reserva.

Cobre o que antes ficou sem teste (relatório de juridico-e-rotinas, 23/12):
  - routers/agentes._sem_assinatura: apaga a mensagem pendente e levanta erro honesto;
  - routers/assistente._escrever: PlanoIndisponivel vira RuntimeError (o resumo fica sem texto);
  - juridico/intake_escritorio.analisar: PlanoIndisponivel não derruba o intake;
  - nenhum módulo do backend importa o SDK da Anthropic nem a reserva Gemini (ia_reserva);
  - routers/peca.py (stub): todo /api/peca/* responde 410 com substituto, e exige login.

Rode da raiz:  python testes/teste_sem_api_paga.py
"""
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _apoio import app_teste, fim, ok, RAIZ, fora_do_recesso  # noqa: E402  (ajusta o caminho e o banco temporario)

from app import claude_plano as cp  # noqa: E402
from app.routers import agentes as AG  # noqa: E402
from app.routers import assistente as AS  # noqa: E402
from app.juridico import intake_escritorio as IE  # noqa: E402
fora_do_recesso()

BACK = RAIZ / 'SISTEMA' / 'backend' / 'app'

print('1) agentes: sem assinatura, a mensagem pendente sai da fila')
con = sqlite3.connect(':memory:')
con.execute('CREATE TABLE agente_mensagens (id INTEGER PRIMARY KEY, texto TEXT)')
con.execute("INSERT INTO agente_mensagens (id, texto) VALUES (7, 'oi')")
con.execute("INSERT INTO agente_mensagens (id, texto) VALUES (8, 'outra')")
try:
    AG._sem_assinatura(con, 7)
    ok(False, '_sem_assinatura levanta erro')
except RuntimeError as e:
    ok('assinatura do Claude' in str(e), '_sem_assinatura levanta erro honesto: %s' % str(e)[:60])
ok(con.execute('SELECT COUNT(*) FROM agente_mensagens WHERE id=7').fetchone()[0] == 0, 'mensagem 7 apagada da fila')
ok(con.execute('SELECT COUNT(*) FROM agente_mensagens WHERE id=8').fetchone()[0] == 1, 'outra mensagem preservada')

print('2) assistente: resumo do dia sem assinatura não quebra em texto cru')
_original = cp.perguntar


def _sem_plano(*a, **k):
    raise cp.PlanoIndisponivel('plano Max: teste sem assinatura [429]')


cp.perguntar = _sem_plano
try:
    AS._escrever({'usuario': {'primeiro_nome': 'Teste'}, 'dia_semana': 'segunda', 'assistente': 'Assistente', 'tarefas': {'atrasadas': [], 'hoje': [], 'amanha': [], 'semana': [], 'sem_prazo': [], 'conferir': [], 'depois': []}, 'comentarios': [], 'audiencias': []})
    ok(False, '_escrever levanta erro quando o plano não atende')
except RuntimeError as e:
    ok('assinatura do Claude indisponivel' in str(e), '_escrever: erro honesto (sem texto de IA)')
finally:
    cp.perguntar = _original

print('3) intake: plano indisponível vira erro honesto (a ficha não sai inventada)')
_original_perguntar = cp.perguntar
cp.perguntar = _sem_plano
try:
    IE.analisar('transcricao de teste', 'documentos de teste')
    ok(False, 'intake levanta erro quando o plano não atende')
except RuntimeError as e:
    ok('assinatura do Claude' in str(e), 'intake: erro honesto, sem ficha inventada')
finally:
    cp.perguntar = _original_perguntar

print('4) código do backend: nada de SDK da Anthropic nem reserva Gemini')
proibidos = re.compile(r'^\s*(import anthropic|from anthropic )|from \. import ia_reserva|from \.\. import ia_reserva|import ia_reserva',
                       re.M)
achados = []
for arq in BACK.rglob('*.py'):
    if '__pycache__' in arq.parts:
        continue
    if proibidos.search(arq.read_text(encoding='utf-8', errors='replace')):
        achados.append(str(arq.relative_to(BACK)))
ok(not achados, 'nenhum módulo do backend importa o SDK da Anthropic ou a reserva Gemini (%s)' % (achados or 'ok'))

print('5) stub de peça: 410 com substituto, e exige login')
with app_teste() as (c, admin_h):
    r = c.post('/api/peca/gerar', json={}, headers=admin_h)
    ok(r.status_code == 410, '/api/peca/* responde 410 para quem tem login (%s)' % r.status_code)
    ok('pecas-area' in (r.text or ''), 'o 410 aponta /api/pecas-area')
    r = c.post('/api/peca/gerar', json={})
    ok(r.status_code in (401, 403), '/api/peca/* sem login é recusado (%s)' % r.status_code)

fim()
