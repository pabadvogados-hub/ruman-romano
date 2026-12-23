# -*- coding: utf-8 -*-
"""Cliente do DJEN (Comunica API do CNJ): fonte oficial e gratuita. So leitura.

A API responde 'ocupado' ou vazio falso nas horas de pico: a consulta tenta de novo com espera crescente.
"""
import time

import requests

API = 'https://comunicaapi.pje.jus.br/api/v1/comunicacao'
TERMOS_PADRAO = ('busca e apreensão em alienação fiduciária', 'execução de título extrajudicial')
CABECALHO = {'User-Agent': 'Mozilla/5.0 radar-bancario'}


def consultar(params, tentativas=6):
    j = {}
    espera = 2
    for i in range(tentativas):
        try:
            j = requests.get(API, params=params, timeout=60, headers=CABECALHO).json()
            if j.get('status') == 'success' and (j.get('count') or j.get('items')):
                return j
            if j.get('status') == 'success' and i >= 2:
                return j                              # vazio repetido: provavelmente vazio de verdade
        except (requests.RequestException, ValueError):
            pass
        time.sleep(espera)
        espera = min(espera * 1.6, 20)
    return j


def buscar(tribunal, termo, desde, ate, max_paginas=5):
    """Publicacoes de um termo num tribunal entre duas datas (AAAA-MM-DD). Para em pagina incompleta."""
    itens = []
    for pagina in range(1, max_paginas + 1):
        j = consultar({'siglaTribunal': tribunal, 'texto': termo, 'dataDisponibilizacaoInicio': desde,
                       'dataDisponibilizacaoFim': ate, 'itensPorPagina': 100, 'pagina': pagina})
        lote = j.get('items') or []
        itens += lote
        if len(lote) < 100:
            break
    return itens
