# -*- coding: utf-8 -*-
"""Roda as baterias embutidas nos módulos (python -m app.<modulo>), que não entram sozinhas nos outros testes."""
import os
import subprocess
import sys

from _apoio import BACK, fim, ok

MODULOS = ('motor_tarefas', 'controladoria_motor.autotrato', 'controladoria_motor.classificador',
           'controladoria_motor.audiencia', 'controladoria_motor.motor_prazos', 'controladoria_motor.teor_autos',
           'controladoria_motor.titularidade', 'tarefas_atividade', 'tarefas_tipos', 'autos_consulta', 'juridico.agentes')
for m in MODULOS:
    r = subprocess.run([sys.executable, '-X', 'utf8', '-m', 'app.' + m], cwd=str(BACK), capture_output=True, text=True,
                       encoding='utf-8', errors='replace', env=dict(os.environ, PYTHONIOENCODING='utf-8'), timeout=120)
    ultima = ((r.stdout.strip() or r.stderr.strip()).splitlines() or [''])[-1]
    ok(r.returncode == 0, '%s: %s' % (m, ultima[:90]))
fim()
