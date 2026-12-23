# -*- coding: utf-8 -*-
"""Tabelas com valor, vigência e fonte. Ano sem valor aqui dá erro claro: nunca se chuta um número.

Cada valor vem com `conferido`. Quando False, o valor foi lançado de referência ou veio de fonte secundária e
precisa ser conferido no ato oficial antes do uso em petição. O cálculo continua, mas sai com pendência
("Valor ... não conferido"), e a tela mostra esse status. Fontes e datas da conferência: docs/FONTES.md.

Ano com mais de um valor (salário mínimo de 2023 mudou em maio): a entrada tem 'por_mes' e quem chama precisa
informar o mês; sem o mês dá erro.
"""
from decimal import Decimal

from .base import ErroCalculo, brl

ALIQUOTA_FGTS = Decimal('0.08')            # Lei 8.036/1990, art. 15 (texto lido em planalto.gov.br)
MULTA_FGTS_SEM_JUSTA_CAUSA = Decimal('0.40')  # Lei 8.036/1990, art. 18, 1 (texto lido em planalto.gov.br)
MULTA_FGTS_484A = Decimal('0.20')          # CLT, art. 484-A, I, b: metade da indenização de 40% (texto lido)
PERICULOSIDADE = Decimal('0.30')           # CLT, art. 193, 1 (texto lido em planalto.gov.br)
INSALUBRIDADE_GRAUS = (0, 10, 20, 40)      # CLT, art. 192 (texto lido: 40%, 20%, 10% do salario minimo)
NOTURNO_ADICIONAL = Decimal('0.20')        # CLT, art. 73, caput (texto lido: pelo menos 20%)
NOTURNO_MINUTOS_HORA = Decimal('52.5')     # CLT, art. 73, 1 (texto lido: 52 min 30 s)
INTRAJORNADA_ADICIONAL = Decimal('0.50')   # CLT, art. 71, 4 (texto lido: acrescimo de 50%). Sumula 437 do TST: nao lida
DIVISOR_PADRAO = 220                       # 44 h semanais x 5 = 220 h mensais (pode ser ajustado no pedido)

_DEC_SM = 'Decreto de cada ano (Planalto), art. 1º. Texto lido em planalto.gov.br em 23/12/2026.'
FONTE_TETO = ('Teto do salário de contribuição do INSS, fixado por portaria interministerial de cada ano. '
              'Portaria não lida no DOU: conferir antes do uso.')

# ano -> valor, vigência, fonte e status de conferência
SALARIO_MINIMO = {
    2023: {
        'por_mes': {1: Decimal('1302.00'), 2: Decimal('1302.00'), 3: Decimal('1302.00'), 4: Decimal('1302.00'),
                    5: Decimal('1320.00'), 6: Decimal('1320.00'), 7: Decimal('1320.00'), 8: Decimal('1320.00'),
                    9: Decimal('1320.00'), 10: Decimal('1320.00'), 11: Decimal('1320.00'), 12: Decimal('1320.00')},
        'vigencia': '01/01/2023 a 30/04/2023: R$ 1.302,00 (MP 1.143/2022); a partir de 01/05/2023: R$ 1.320,00',
        'fonte': 'MP 1.143/2022 (R$ 1.302,00) e MP 1.172/2023, convertida em lei (R$ 1.320,00 a partir de 01/05/2023). '
                 'Valores vistos em notícias da Agência Brasil e Exame; ato não lido no Planalto.',
        'conferido': False,
    },
    2024: {'valor': Decimal('1412.00'), 'vigencia': '01/01/2024 a 31/12/2024',
           'fonte': 'Decreto 11.864, de 27/12/2023, art. 1º. ' + _DEC_SM, 'conferido': True},
    2025: {'valor': Decimal('1518.00'), 'vigencia': '01/01/2025 a 31/12/2025',
           'fonte': 'Decreto 12.342, de 30/12/2024, art. 1º. ' + _DEC_SM, 'conferido': True},
    2026: {'valor': Decimal('1621.00'), 'vigencia': '01/01/2026 a 31/12/2026',
           'fonte': 'Decreto 12.797, de 23/12/2025, art. 1º. ' + _DEC_SM, 'conferido': True},
}

TETO_INSS = {
    2023: {'valor': Decimal('7507.49'), 'vigencia': '01/01/2023 a 31/12/2023', 'fonte': FONTE_TETO, 'conferido': False},
    2024: {'valor': Decimal('7786.02'), 'vigencia': '01/01/2024 a 31/12/2024', 'fonte': FONTE_TETO, 'conferido': False},
    2025: {'valor': Decimal('8157.41'), 'vigencia': '01/01/2025 a 31/12/2025', 'fonte': FONTE_TETO, 'conferido': False},
    2026: {'valor': Decimal('8475.55'), 'vigencia': '01/01/2026 a 31/12/2026',
           'fonte': 'Portaria Interministerial MPS/MF 13, de 09/01/2026, art. 2º, citada em fontes secundárias; '
                    'portaria não lida no DOU.', 'conferido': False},
}

_NOMES = {'salario_minimo': 'O salário mínimo', 'teto_inss': 'O teto do INSS'}
_TABELAS = {'salario_minimo': SALARIO_MINIMO, 'teto_inss': TETO_INSS}


def _registro(tabela, ano):
    try:
        return _TABELAS[tabela][int(ano)]
    except KeyError:
        raise ErroCalculo('%s de %s não está na tabela do sistema. Confira o valor do ano e inclua em '
                          'calculos_motor/tabelas.py antes de calcular.' % (_NOMES[tabela], ano))


def valor_do_ano(tabela, ano, mes=None):
    """Valor da tabela no ano (e no mês, quando o ano tem mais de um valor). Ano fora da tabela vira erro."""
    reg = _registro(tabela, ano)
    if 'por_mes' in reg:
        if mes is None:
            raise ErroCalculo('%s de %s mudou no meio do ano (%s). Informe o mês de referência.'
                              % (_NOMES[tabela], ano, reg['vigencia']))
        return reg['por_mes'][int(mes)]
    return reg['valor']


def aviso_conferencia(tabela, ano, mes=None):
    """Texto de pendência quando o valor usado no cálculo não foi conferido no ato oficial; None se conferido."""
    reg = _registro(tabela, ano)
    if reg.get('conferido'):
        return None
    valor = brl(valor_do_ano(tabela, ano, mes))
    return ('%s de %s (%s) usado sem conferência no ato oficial: conferir antes do uso. Fonte: %s'
            % (_NOMES[tabela], ano, valor, reg['fonte']))


def resumo():
    """O que a tela mostra em 'Tabelas usadas': valor, vigência, fonte e se foi conferido."""
    saida = []
    for nome, t in (('salario_minimo', SALARIO_MINIMO), ('teto_inss', TETO_INSS)):
        for ano in sorted(t):
            linha = dict(t[ano])
            if 'por_mes' in linha:
                linha.pop('por_mes')
                linha['valor'] = None
                linha['valor_texto'] = '1.302,00 até 30/04/2023; 1.320,00 de 01/05/2023'
            else:
                linha['valor'] = str(linha['valor'])
                linha['valor_texto'] = brl(Decimal(linha['valor']))
            saida.append({'tabela': nome, 'ano': ano, **linha})
    return {
        'tabelas': saida,
        'aliquotas': {
            'fgts': str(ALIQUOTA_FGTS), 'multa_fgts': str(MULTA_FGTS_SEM_JUSTA_CAUSA),
            'multa_fgts_484a': str(MULTA_FGTS_484A), 'periculosidade': str(PERICULOSIDADE),
            'insalubridade_graus': list(INSALUBRIDADE_GRAUS), 'noturno': str(NOTURNO_ADICIONAL),
            'intrajornada': str(INTRAJORNADA_ADICIONAL), 'divisor_padrao': DIVISOR_PADRAO,
        },
    }
