# -*- coding: utf-8 -*-
"""Planilha .xlsx opcional do resultado: aba Resumo (valores e totais), Memoria (linha a linha) e Pendencias."""
from decimal import Decimal
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

from .base import AVISO_ESTIMATIVA


def _cabecalho(ws, colunas):
    ws.append(colunas)
    for c in ws[ws.max_row]:
        c.font = Font(bold=True)
    for letra, largura in zip('ABCD', (46, 16, 70, 60)):
        ws.column_dimensions[letra].width = largura


def _quebra(ws):
    for linha in ws.iter_rows():
        for c in linha:
            c.alignment = Alignment(wrap_text=True, vertical='top')


def planilha_xlsx(resultado):
    """Devolve os bytes do .xlsx. O aviso de estimativa vai no topo de cada aba."""
    wb = Workbook()
    ws = wb.active
    ws.title = 'Resumo'
    ws.append([resultado['titulo']])
    ws['A1'].font = Font(bold=True, size=13)
    ws.append([AVISO_ESTIMATIVA])
    ws.append([])
    _cabecalho(ws, ['Item', 'Valor (R$)', 'Memória de cálculo', 'Base legal (conferir no texto)'])
    for v in resultado['verbas']:
        ws.append([v['descricao'], Decimal(v['valor']), '\n'.join(v['memoria']), '\n'.join(v['base_legal'])])
        ws.cell(row=ws.max_row, column=2).number_format = '#,##0.00'
    ws.append([])
    for nome, valor in resultado['totais'].items():
        ws.append(['Total: ' + nome.replace('_', ' '), Decimal(valor)])
        ws.cell(row=ws.max_row, column=2).number_format = '#,##0.00'
        ws.cell(row=ws.max_row, column=1).font = Font(bold=True)
    _quebra(ws)

    wm = wb.create_sheet('Memoria')
    wm.append([AVISO_ESTIMATIVA])
    _cabecalho(wm, ['Item', 'Linha de memória'])
    for v in resultado['verbas']:
        for linha in v['memoria']:
            wm.append([v['descricao'], linha])
    _quebra(wm)

    wp = wb.create_sheet('Pendencias')
    _cabecalho(wp, ['Pendência'])
    for p in resultado['pendencias']:
        wp.append([p])
    _quebra(wp)

    saida = BytesIO()
    wb.save(saida)
    return saida.getvalue()
