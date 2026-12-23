# -*- coding: utf-8 -*-
"""Nada do modelo de origem pode aparecer para o usuário nem entrar nas instruções da IA.

Lê só o texto que roda (comentário e docstring ficam de fora) e confere também que nome com título é tratado certo e que
nenhuma rotina manda card para coluna que não existe no funil.
"""
import ast
import re
import sys

from _apoio import BACK, RAIZ, fim, ok

sys.path.insert(0, str(BACK))
from app.juridico import equipe as EQ  # noqa: E402
from app.whatsapp import funis  # noqa: E402

MODELO = re.compile(r'Dra\. Advogada|Dra?\. Titular|Advogada Respons[aá]vel|OAB/UF 000|(?:de|em) Cidade[,;.]|[Ff]ast-?food|'
                    r'DRA\. TITULAR')
COLUNAS_VELHAS = re.compile(r'^(Lead Quente|Lead Qualificado|Contatado|Em Negocia[cç][aã]o|Em Qualifica[cç][aã]o)$')


def textos(arq):
    arvore = ast.parse(arq.read_text(encoding='utf-8'))
    docs = {id(n.value) for n in ast.walk(arvore) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}
    return [(n.lineno, n.value) for n in ast.walk(arvore)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs]


arquivos = [p for raiz in (BACK / 'app', RAIZ / 'SYNC', RAIZ / 'INTEGRACOES') for p in raiz.rglob('*.py')] + list(RAIZ.glob('*.py'))
achados, colunas = [], []
for arq in arquivos:
    for linha, texto in textos(arq):
        if MODELO.search(texto):
            achados.append('%s:%d' % (arq.name, linha))
        if arq.parent.name == 'SYNC' and COLUNAS_VELHAS.match(texto):
            colunas.append('%s:%d %s' % (arq.name, linha, texto))
ok(not achados, 'nenhum texto do modelo de origem em %d arquivos %s' % (len(arquivos), achados[:6]))
ok(not colunas, 'nenhuma rotina usa coluna que nao existe no funil %s' % colunas[:6])
tela = [p.name for p in (RAIZ / 'SISTEMA/frontend/dist').glob('*.js') if MODELO.search(p.read_text(encoding='utf-8'))]
ok(not tela, 'nenhum texto do modelo nas telas %s' % tela)

ok(EQ.chamado('Dra. Elaine Ruman') == 'Dra. Elaine' and EQ.chamado('Ana Souza') == 'Ana', 'nome com titulo')
ok(EQ.mesma_pessoa('Dr. Daniel Romano', 'daniel') and not EQ.mesma_pessoa('Dr. Daniel Romano', 'Dr. Paulo'),
   'dois "Dr." nao sao a mesma pessoa')
ok('176.468' in EQ.descricao() and 'Daniel' in EQ.descricao(), 'a IA recebe a descricao dos dois socios')
from app import motor_tarefas as MT  # noqa: E402
ok(MT.quem('Dr. Daniel')['id'] == 2 and MT.quem('Dra. Elaine')['id'] == 1, 'tarefa vai para o socio certo')
ok(funis.QUALIFICADO in funis.COLUNAS[funis.BANCARIO], 'coluna de qualificado existe no funil')
fim()
