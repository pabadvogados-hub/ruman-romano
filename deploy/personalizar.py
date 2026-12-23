# -*- coding: utf-8 -*-
"""
TROCA A MARCA DO SISTEMA (nome do escritorio, nome curto e cidade) EM TODOS OS ARQUIVOS DE TEXTO DO REPOSITORIO.

O nome conjunto "Ruman & Romano Advogados" e PROVISORIO: os socios ainda nao o definiram. Quando definirem,
um comando troca em tudo (telas, mensagens, documentos, configuracao, scripts):

    python deploy/personalizar.py --nome "Nome Novo Advogados" --curto "Nome Novo" --cidade "Sao Paulo" --uf SP --simular
    python deploy/personalizar.py --nome "Nome Novo Advogados" --curto "Nome Novo" --cidade "Sao Paulo" --uf SP

Rode primeiro com --simular (so conta os arquivos) e, se estiver certo, sem ele. Rode numa COPIA, nunca na
base de trabalho, e confira o diff antes de commitar.

O que NAO e trocado por este comando (fica como pendencia, nao e texto solto):
  - logos e favicon ......... SISTEMA/frontend/dist/logo-esc-*.{svg,png}, favicon.svg (sao arquivos de imagem)
  - cores da marca .......... SISTEMA/frontend/dist/identidade.css (variaveis --esc-*)
  - timbrado e modelos .docx  (ficam fora do git)
  - nomes de socios e OAB ... ver docs/HANDOFF.md
"""
import argparse
import html
import os
import subprocess
import sys

# Marca atual (provisoria). Mudar aqui so quando a marca atual mudar.
MARCA_ATUAL = "Ruman & Romano Advogados"
CURTO_ATUAL = "Ruman & Romano"
CIDADE_ATUAL = "São Paulo"
UF_ATUAL = "SP"

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
EXTENSOES_BINARIAS = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".webp", ".pdf", ".docx", ".xlsx", ".woff", ".woff2",
                      ".ttf", ".otf", ".mp3", ".wav", ".ogg", ".mp4", ".zip", ".db", ".sqlite"}
SEM_ACENTO = str.maketrans("áàâãéêíóôõúçÁÀÂÃÉÊÍÓÔÕÚÇ", "aaaaeeiooouc" + "AAAAEEIOOOUC")
ESTE_ARQUIVO = os.path.basename(__file__)


def trocas(nome, curto, cidade, uf):
    """Pares (de, para). Os mais longos vem primeiro para o nome completo ganhar do curto."""
    nome_sa, curto_sa = nome.translate(SEM_ACENTO), curto.translate(SEM_ACENTO)
    pares = [
        (MARCA_ATUAL, nome),
        (MARCA_ATUAL.upper(), nome.upper()),
        (html.escape(MARCA_ATUAL, quote=False), html.escape(nome, quote=False)),
        (MARCA_ATUAL.translate(SEM_ACENTO), nome_sa),
        (CURTO_ATUAL, curto),
        (CURTO_ATUAL.upper(), curto.upper()),
        (html.escape(CURTO_ATUAL, quote=False), html.escape(curto, quote=False)),
        (CURTO_ATUAL.translate(SEM_ACENTO), curto_sa),
        ("%s/%s" % (CIDADE_ATUAL, UF_ATUAL), "%s/%s" % (cidade, uf)),
    ]
    return [(de, para) for de, para in pares if de != para]


def trocar_marca(raiz, arquivos, pares, simular=False):
    """Aplica os pares nos arquivos (caminhos relativos a raiz). Devolve os caminhos que mudariam ou mudaram."""
    mudados = []
    for rel in arquivos:
        p = os.path.join(raiz, rel)
        if os.path.splitext(p)[1].lower() in EXTENSOES_BINARIAS or not os.path.isfile(p):
            continue
        if os.path.basename(p) == ESTE_ARQUIVO:
            continue
        try:
            with open(p, encoding="utf-8", newline="") as f:
                texto = f.read()
        except UnicodeDecodeError:
            continue
        novo = texto
        for de, para in pares:
            novo = novo.replace(de, para)
        if novo != texto:
            mudados.append(rel.replace("\\", "/"))
            if not simular:
                with open(p, "w", encoding="utf-8", newline="") as f:
                    f.write(novo)
    return mudados


def arquivos_do_git(raiz):
    saida = subprocess.run(["git", "-C", raiz, "ls-files", "-z"], capture_output=True, check=True).stdout
    return [r for r in saida.decode("utf-8").split("\0") if r]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Troca a marca do sistema pela do escritorio.")
    ap.add_argument("--nome", required=True, help='nome completo, ex.: "Silva & Souza Advogados"')
    ap.add_argument("--curto", help='nome curto, ex.: "Silva & Souza" (padrao: o nome completo)')
    ap.add_argument("--cidade", default=CIDADE_ATUAL)
    ap.add_argument("--uf", default=UF_ATUAL)
    ap.add_argument("--raiz", default=RAIZ, help="pasta do repositorio (padrao: este projeto)")
    ap.add_argument("--simular", action="store_true", help="so mostra quantos arquivos mudariam")
    a = ap.parse_args(argv)

    nome = a.nome.strip()
    curto = (a.curto or nome).strip()
    mudados = trocar_marca(a.raiz, arquivos_do_git(a.raiz), trocas(nome, curto, a.cidade.strip(), a.uf.strip().upper()),
                           simular=a.simular)
    print("%s %d arquivo(s)." % ("Mudariam" if a.simular else "Alterados", len(mudados)))
    for rel in mudados[:50]:
        print("  " + rel)
    if not a.simular and mudados:
        print("Confira: escritorio-config.js, identidade.css (cores), logos, timbrado e modelos .docx.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
