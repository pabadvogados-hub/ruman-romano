# -*- coding: utf-8 -*-
"""Marca, configuracao e instalacao: offline, sem tocar na base de trabalho.

Roda de dentro da raiz:  python testes/teste_marca.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _apoio import ok, fim, RAIZ  # noqa: E402

sys.path.insert(0, os.path.join(RAIZ, 'deploy'))
import personalizar as P  # noqa: E402

PROIBIDOS = re.compile(r'caminhone|cabine|carreteir|\bfrota\b|Escrit[oó]rio Modelo|Cidade/UF|anthropic\.Anthropic\(',
                       re.I)
# Chaves lidas por nome montado em tempo de execucao (prefixo + campo); nao aparecem como texto literal.
DINAMICAS = ('WA_', 'META_DATASET_ID_', 'META_PAGE_ID_', 'INFINITUM_CAMPO_', 'PRODUTO_VALOR_', 'ESC_MARGEM_', 'ESC_USUARIO_')


def ler(p):
    with open(os.path.join(RAIZ, p), encoding='utf-8', errors='ignore') as f:
        return f.read()


def arquivos_de_codigo():
    # Rastreados e ainda nao adicionados (sem o que estiver no .gitignore): e o codigo que vai para o servidor.
    saida = subprocess.run(['git', '-C', RAIZ, 'ls-files', '-co', '--exclude-standard'], capture_output=True,
                           text=True).stdout.split('\n')
    return [r for r in saida if r.endswith(('.py', '.js', '.sh', '.html')) and not r.startswith(('config/', 'docs/'))
            and os.path.isfile(os.path.join(RAIZ, r))]


def repo_temporario(arquivos):
    pasta = tempfile.mkdtemp(prefix='marca_teste_')
    subprocess.run(['git', '-C', pasta, 'init', '-q'], check=True)
    for rel, texto in arquivos.items():
        caminho = os.path.join(pasta, rel)
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        with open(caminho, 'w', encoding='utf-8', newline='') as f:
            f.write(texto)
    subprocess.run(['git', '-C', pasta, 'add', '-A'], check=True)
    return pasta


def teste_personalizar():
    marca = 'Ruman & Romano Advogados'
    texto = ('<title>%s</title>\nSistema Ruman &amp; Romano\nRUMAN & ROMANO ADVOGADOS\n'
             'Ruman & Romano Advogados em São Paulo/SP\nRuman & Romano\n') % marca
    pasta = repo_temporario({'app/tela.html': texto, 'app/logo.png': 'binario-fake', 'app/sem_marca.txt': 'nada'})
    try:
        simulado = P.main(['--nome', 'Silva & Souza Advogados', '--curto', 'Silva & Souza', '--cidade', 'Campinas',
                           '--uf', 'sp', '--raiz', pasta, '--simular'])
        depois_simular = ler_em(pasta, 'app/tela.html')
        ok(simulado == 0 and depois_simular == texto, 'simular nao grava nada')

        P.main(['--nome', 'Silva & Souza Advogados', '--curto', 'Silva & Souza', '--cidade', 'Campinas',
                '--uf', 'sp', '--raiz', pasta])
        novo = ler_em(pasta, 'app/tela.html')
        ok('Silva & Souza Advogados' in novo and 'SILVA & SOUZA ADVOGADOS' in novo, 'nome completo e maiusculas trocados')
        ok('Silva &amp; Souza' in novo and 'Campinas/SP' in novo, 'nome escapado em HTML e cidade trocados')
        ok('Ruman' not in novo and 'ROMANO' not in novo, 'nenhum resto da marca antiga no arquivo')
        ok(ler_em(pasta, 'app/logo.png') == 'binario-fake', 'arquivo binario fica intacto')
    finally:
        shutil.rmtree(pasta, ignore_errors=True)


def ler_em(pasta, rel):
    with open(os.path.join(pasta, rel), encoding='utf-8') as f:
        return f.read()


def teste_marca_padrao_e_nomes():
    ok(P.MARCA_ATUAL == 'Ruman & Romano Advogados', 'marca atual do personalizar bate com a tela')
    pares = P.trocas('Nome Novo', 'Nome', 'Recife', 'PE')
    ok(('São Paulo/SP', 'Recife/PE') in pares, 'cidade e UF entram nos pares')


def teste_termos_proibidos():
    owned = ['SISTEMA/frontend/dist/escritorio-config.js', 'SISTEMA/frontend/dist/identidade.css',
             'deploy/personalizar.py', 'deploy/instalar_vps.sh', 'config/.env.example', 'README.md']
    achados = [(p, m.group(0)) for p in owned for m in PROIBIDOS.finditer(ler(p))]
    ok(not achados, 'arquivos do escopo sem termo proibido (%s)' % (achados[:3] or 'nenhum'))
    # Uso do SDK pago fora do claude_plano nos arquivos do escopo
    ia = [p for p in ('SISTEMA/backend/app/portal/resumo.py', 
                      'SYNC/mensagem_personalizada.py') if 'anthropic.Anthropic(' in ler(p)]
    ok(not ia, 'nenhum arquivo do escopo chama anthropic.Anthropic (%s)' % (ia or 'ok'))


def le_chave_do_socio(chave, prefixo, socio, texto):
    """Credencial por socio (PREFIXO_ELAINE / PREFIXO_DANIEL) e lida so por um destes padroes exatos:
      env_do_socio('PREFIXO', ...)        -> nucleos.env_do_socio monta PREFIXO_<SOCIO>
      'PREFIXO_%s' % ...                  -> formatacao de string
      f'PREFIXO_{...}'                    -> f-string
      'PREFIXO_' + ...                    -> concatenacao
    A chave escrita inteira num comentario ou doc nao conta como leitura."""
    p = re.escape(prefixo)
    padroes = (
        r"env_do_socio\(\s*['\"]%s['\"]" % p,
        r"['\"]%s_%%s['\"]" % p,
        r"['\"]%s_\{" % p,
        r"['\"]%s_['\"]\s*\+" % p,
    )
    return any(re.search(pat, texto) for pat in padroes)


def teste_env_example():
    chaves = [l.split('=', 1)[0] for l in ler('config/.env.example').splitlines()
              if re.match(r'^[A-Z][A-Z0-9_]*=', l)]
    texto = '\n'.join(ler(p) for p in arquivos_de_codigo())
    sem_leitura = []
    for k in chaves:
        if k.startswith(DINAMICAS) or re.match(r'^(TETO|PRODUTO_VALOR)_[A-Z]+$|^NUCLEO_[A-Z]+_ON$', k):   # montadas por area no codigo
            continue
        m = re.match(r'^(.+)_(ELAINE|DANIEL)$', k)
        if m:
            lida = le_chave_do_socio(k, m.group(1), m.group(2), texto)
        else:
            lida = k in texto
        if not lida:
            sem_leitura.append(k)
    ok(not sem_leitura, 'toda chave do .env.example tem codigo que a le (sem leitura: %s)' % (sem_leitura or 'nenhuma'))
    for socio in ('ELAINE', 'DANIEL'):
        ok('EQUIPE_EMAIL_' + socio in chaves, 'e-mail de login do socio %s no .env.example' % socio)


def teste_instalador():
    sh = ler('deploy/instalar_vps.sh')
    ok('VERSION_ID:-}" != "24.04"' in sh, 'instalador recusa outra versao que nao Ubuntu 24.04')
    ok('--workers 1' in ler('deploy/systemd/esc-sistema.service'), 'servico sobe com 1 worker (SQLite)')
    ok('swapfile' in sh, 'instalador cria swap')


def teste_identidade_provisoria():
    css = ler('SISTEMA/frontend/dist/identidade.css')
    ok('PROVISORIO' in css and '--esc-ouro: #5C5C5C' in css, 'paleta da logo marcada como provisoria e neutra')


def teste_logos_abrem_inteiros():
    import xml.dom.minidom
    from PIL import Image
    svgs = subprocess.run(['git', '-C', RAIZ, 'ls-files', '*.svg'], capture_output=True, text=True).stdout.split()
    ruins = []
    for f in svgs:
        try:
            xml.dom.minidom.parse(os.path.join(RAIZ, f))
        except Exception:
            ruins.append(f)
    ok(svgs and not ruins, 'todo SVG da marca abre (com defeito: %s)' % (ruins or 'nenhum'))
    for f in ('dist/logo-esc-branco.png', 'portal/logo-esc-navy.png'):
        im = Image.open(os.path.join(RAIZ, 'SISTEMA', 'frontend', f)).convert('RGBA')
        e, t, d, b = im.getchannel('A').getbbox()
        ok(e > 0 and t > 0 and d < im.width and b < im.height, 'nome inteiro, com margem: %s' % f)


if __name__ == '__main__':
    teste_personalizar()
    teste_marca_padrao_e_nomes()
    teste_termos_proibidos()
    teste_env_example()
    teste_instalador()
    teste_identidade_provisoria()
    teste_logos_abrem_inteiros()
    fim()
