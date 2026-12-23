# -*- coding: utf-8 -*-
"""Teste offline das rotinas (SYNC e rotinas da raiz) e do que elas tocam.

Verifica, sem rede e sem IA:
  1. cada rotina do SYNC importa (em processo separado, com o banco de teste do _apoio);
  2. nenhuma rotina ou modulo owned fala com a API paga da Anthropic (so claude_plano ou a CLI da assinatura);
  3. nenhum texto especifico de outra area (motorista, caminhao, cabine, tacografo, PLAYBOOK, CT-e, MDF-e)
     nem nome de cliente de outro escritorio aparece nos arquivos do escritorio.

Rodar a partir da raiz:  python -X utf8 testes/teste_rotinas.py
"""
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _apoio import ok, fim, PASTA, RAIZ, BACK  # noqa: E402  (banco temporario, sem rede)

APP = BACK / 'app'
SYNC = RAIZ / 'SYNC'

# arquivos owned que devem estar limpos de API paga e de texto de outra area
OWNED = [
    *sorted(SYNC.glob('*.py')),
    *[RAIZ / n for n in ('audiencias_vigia.py', 'lembretes_compromisso.py', 'relatorio_audiencias_semana.py',
                         'transcrever_ligacoes.py')],
    *sorted((APP / 'juridico').glob('*.py')),
    APP / 'routers' / 'peca.py', APP / 'routers' / 'pecas_area.py', APP / 'routers' / 'agentes.py',
    APP / 'routers' / 'assistente.py', APP / 'routers' / 'intake.py',
    *sorted(APP.glob('agentes_*.py')),
    *sorted((APP / 'portal').glob('*.py')),
]
PROIBIDO_API = re.compile(r'^\s*(import anthropic|from anthropic)|api\.anthropic\.com|x-api-key', re.M)
PROIBIDO_AREA = re.compile(r'motorista|caminhoneir|caminhão|cabine|tacógrafo|tacografo|PLAYBOOK|\bCT-e\b|\bMDF-e\b|'
                           r'\bBimbo\b|\bDinho\b', re.I)
# rotinas que precisam de caminho extra no sys.path (no VPS o PYTHONPATH traz estes diretorios)
CAMINHOS = [str(APP), str(RAIZ / 'INTEGRACOES'), str(RAIZ / 'SYNC'), str(BACK)]


def _texto(p):
    return p.read_text(encoding='utf-8', errors='ignore')


def checar_estatico():
    for p in OWNED:
        if not p.exists():
            continue
        t = _texto(p)
        ok(not PROIBIDO_API.search(t), 'sem API paga da Anthropic: %s' % p.relative_to(RAIZ))
        achados = sorted({m.group(0) for m in PROIBIDO_AREA.finditer(t)})
        ok(not achados, 'sem texto de outra area: %s %s' % (p.relative_to(RAIZ), ','.join(achados)))


def checar_importacao():
    env = os.environ.copy()
    env['PYTHONPATH'] = os.pathsep.join(CAMINHOS)
    for p in sorted(SYNC.glob('*.py')):
        if p.name.startswith('__'):
            continue
        cmd = [sys.executable, '-X', 'utf8', '-c',
               'import importlib,sys\nsys.argv=["x"]\nimportlib.import_module(%r)\nprint("IMPORT_OK")' % p.stem]
        try:
            r = subprocess.run(cmd, cwd=str(SYNC), env=env, capture_output=True, text=True, timeout=60)
            saida = (r.stdout or '') + (r.stderr or '')
            # rotina que sai de proposito (ex.: vigia sem sistema externo) conta como passou, se disser por que
            passou = r.returncode == 0 and ('IMPORT_OK' in r.stdout or 'SISTEMA_JURIDICO' in r.stdout)
            motivo = '' if passou else (saida.strip().splitlines() or ['sem saida'])[-1][:140]
        except subprocess.TimeoutExpired:
            passou, motivo = False, 'timeout de 60 s na importacao'
        ok(passou, 'rotina importa: SYNC/%s %s' % (p.name, motivo))


if __name__ == '__main__':
    checar_estatico()
    checar_importacao()
    fim()
