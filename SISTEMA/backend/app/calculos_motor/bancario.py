# -*- coding: utf-8 -*-
"""Revisional de financiamento em Price: taxa contratada x taxa média do Banco Central.

Resultado é INDÍCIO para o advogado revisar, nunca promessa de valor. A taxa média vem de quem chama
(informada com fonte ou lida da série SGS). Não há rede dentro do cálculo; a leitura SGS é função separada.
"""
import json
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
import urllib.request

from .base import ZERO, UM, ErroCalculo, Verba, brl, cent, dec, data_de, resultado_padrao

SGS_URL = 'https://api.bcb.gov.br/dados/serie/bcdata.sgs.%d/dados?formato=json&dataInicial=%s&dataFinal=%s'
LEI = ['CDC, art. 6, V (revisão de cláusulas desproporcionais)',
       'STJ, Súmula 382 (juros acima de 12% ao ano não são abusivos por si só: a taxa média é o parâmetro)']


def pmt(pv, i, n):
    """Parcela Price. `i` em fração mensal (0,02 = 2%)."""
    if i == 0:
        return pv / n
    return pv * i / (UM - (UM + i) ** (-n))


def taxa_implicita(pv, parcela, n):
    """Taxa mensal que faz as `n` parcelas valerem o valor financiado (bisseção)."""
    if parcela * n <= pv:
        return ZERO
    lo, hi = ZERO, UM
    for _ in range(200):
        meio = (lo + hi) / 2
        if pmt(pv, meio, n) > parcela:
            hi = meio
        else:
            lo = meio
    return (lo + hi) / 2


def saldo_devedor(pv, i, n, pagas):
    """Saldo após `pagas` parcelas na Price."""
    p = pmt(pv, i, n)
    if i == 0:
        return pv - p * pagas
    return pv * (UM + i) ** pagas - p * (((UM + i) ** pagas - UM) / i)


def calcular_revisional(*, valor_financiado, parcela, prazo, taxa_media_mensal_pct, parcelas_pagas=0,
                        tarifas=None, fonte_taxa='', data_contrato=None):
    vf = dec(valor_financiado, 'Valor financiado')
    par = dec(parcela, 'Valor da parcela')
    if par == 0:
        raise ErroCalculo('Informe o valor da parcela.')
    try:
        n = int(prazo)
    except (TypeError, ValueError):
        raise ErroCalculo('Prazo: informe o número de parcelas.')
    if not 1 <= n <= 360:
        raise ErroCalculo('Prazo: entre 1 e 360 parcelas.')
    pagas = int(parcelas_pagas or 0)
    if not 0 <= pagas <= n:
        raise ErroCalculo('Parcelas pagas: entre 0 e %d.' % n)
    tar = dec(tarifas, 'Tarifas financiadas', padrao='0')
    media_pct = dec(taxa_media_mensal_pct, 'Taxa média do BCB (% a.m.)')
    pv = vf + tar
    i_con = taxa_implicita(pv, par, n)
    i_med = media_pct / 100
    par_rev = cent(pmt(pv, i_med, n))
    dif_bruta = cent(par - par_rev)
    sem_indicio = dif_bruta <= 0
    dif = max(dif_bruta, ZERO)
    pago_maior = cent(dif * pagas)
    diff_prazo = cent(dif * n)
    saldo_con = cent(saldo_devedor(pv, i_con, n, pagas))
    saldo_rev = cent(saldo_devedor(pv, i_med, n, pagas))
    taxa_pct = (i_con * 100).quantize(Decimal('0.0001'))
    taxa_aa = (((UM + i_con) ** 12 - UM) * 100).quantize(Decimal('0.01'))
    razao = (i_con / i_med).quantize(Decimal('0.001')) if i_med else None

    memo_pagas = [
        'Valor financiado + tarifas financiadas = %s' % brl(pv),
        'Taxa contratada (implícita nas parcelas): %s%% ao mês' % taxa_pct,
        'Taxa média informada: %s%% ao mês (%s)' % (media_pct, fonte_taxa or 'fonte não informada'),
        'Parcela Price com a taxa média: %s' % brl(par_rev),
        'Diferença por parcela: %s - %s = %s' % (brl(par), brl(par_rev), brl(dif_bruta)),
        '%d parcela(s) paga(s) x %s = %s (sem juros, correção ou dobro)' % (pagas, brl(dif), brl(pago_maior)),
    ]
    verbas = [Verba('diferenca_pagas', 'Diferença nas parcelas já pagas (valor simples)', pago_maior,
                    memo_pagas, LEI)]
    pendencias = [
        'Indício, não promessa: o resultado depende da taxa média da mesma modalidade e mês da contratação.',
        'Conferir no contrato: CET, tarifas, seguro, capitalização e a data de contratação.',
        'Repetição de indébito (simples ou em dobro), correção monetária, juros e prescrição não calculados aqui.',
        'Conferir a unidade da série (% ao mês) antes de usar a taxa média.',
    ]
    if sem_indicio:
        pendencias.insert(0, 'A taxa contratada não está acima da taxa média informada: sem indício de revisão '
                             'por este critério.')
    resumo = {
        'valor_financiado_total': str(cent(pv)), 'parcela_contrato': str(cent(par)),
        'parcela_revisada': str(par_rev), 'diferenca_por_parcela': str(cent(dif)),
        'taxa_contratada_am_pct': str(taxa_pct), 'taxa_contratada_aa_pct': str(taxa_aa),
        'taxa_media_am_pct': str(media_pct), 'razao_contratada_sobre_media': str(razao) if razao else None,
        'prazo': n, 'parcelas_pagas': pagas, 'saldo_contrato': str(saldo_con),
        'saldo_revisado': str(saldo_rev), 'sem_indicio_de_revisao': sem_indicio,
        'fonte_taxa': fonte_taxa, 'data_contrato': data_contrato,
    }
    totais = {'pago_a_maior_ate_agora': pago_maior, 'diferenca_no_prazo': diff_prazo,
              'saldo_devedor_diferenca': cent(saldo_con - saldo_rev)}
    return resultado_padrao('Revisional de financiamento (Price)', verbas, pendencias, totais, resumo, LEI)


def ultimo_valor_sgs(registros, data_ref):
    """registros: [{'data': 'dd/mm/aaaa', 'valor': '2.15'}]. Devolve (valor, data) do último até `data_ref`."""
    melhor = None
    for r in registros or []:
        try:
            d = datetime.strptime(str(r['data']), '%d/%m/%Y').date()
            v = Decimal(str(r['valor']))
        except (KeyError, TypeError, ValueError, InvalidOperation):
            continue
        if d <= data_ref and (melhor is None or d > melhor[1]):
            melhor = (v, d)
    if melhor is None:
        raise ErroCalculo('A série do BCB não tem valor até essa data. Informe a taxa média manualmente.')
    return melhor


def consultar_sgs(codigo, data_ref, janela_dias=62):
    """Leitura da série SGS do BCB (só leitura). Falha de rede vira erro claro: não inventa taxa."""
    codigo = int(codigo)
    if codigo <= 0:
        raise ErroCalculo('Código da série SGS inválido.')
    data_ref = data_de(data_ref, 'Data de referência')
    ini = data_ref - timedelta(days=janela_dias)
    url = SGS_URL % (codigo, ini.strftime('%d/%m/%Y'), data_ref.strftime('%d/%m/%Y'))
    req = urllib.request.Request(url, headers={'Accept': 'application/json', 'User-Agent': 'calculos-escritorio/1.0'})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            registros = json.loads(resp.read().decode('utf-8'))
    except (OSError, ValueError):
        raise ErroCalculo('Não consegui ler a série %d do BCB agora. Informe a taxa média manualmente.' % codigo)
    valor, d = ultimo_valor_sgs(registros, data_ref)
    return {'taxa_media_mensal_pct': valor, 'data_do_valor': d.isoformat(), 'serie_sgs': codigo,
            'fonte': 'Banco Central do Brasil, SGS, série %d, valor de %s' % (codigo, d.strftime('%d/%m/%Y'))}
