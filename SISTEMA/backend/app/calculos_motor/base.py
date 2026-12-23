# -*- coding: utf-8 -*-
"""Base dos cálculos: dinheiro sempre em Decimal, contagem de meses por fração de 15 dias e a memória de cada linha.

Nada aqui chama rede nem IA. Resultado é estimativa para conferência humana (e no PJe-Calc), nunca valor prometido.
"""
import calendar
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

ZERO = Decimal('0')
UM = Decimal('1')
CENTAVO = Decimal('0.01')

AVISO_ESTIMATIVA = ('Estimativa para conferência. Não é cálculo final nem promessa de valor ao cliente. '
                    'Conferir no PJe-Calc (ou ferramenta homologada) e nos documentos do caso antes de qualquer uso.')


class ErroCalculo(ValueError):
    """Dado faltando, inválido ou fora da tabela confirmada. A rota responde 422 com esta mensagem."""


def cent(v):
    """Arredonda para centavos (meio para cima, como no uso comum de planilha)."""
    return Decimal(v).quantize(CENTAVO, rounding=ROUND_HALF_UP)


def dec(v, campo, padrao=None, positivo=True):
    """Converte entrada em Decimal. Aceita texto ('1.500,00' ou '1500.00'), inteiro e Decimal.
    Float é recusado: dinheiro que chega como float já perdeu centavos."""
    if v is None or (isinstance(v, str) and not v.strip()):
        if padrao is None:
            raise ErroCalculo('Informe %s.' % campo)
        return Decimal(padrao)
    if isinstance(v, bool) or isinstance(v, float):
        raise ErroCalculo('%s: envie o valor em texto, por exemplo "1500,00".' % campo)
    if isinstance(v, Decimal):
        d = v
    elif isinstance(v, int):
        d = Decimal(v)
    else:
        t = str(v).strip()
        if ',' in t:
            t = t.replace('.', '').replace(',', '.')
        try:
            d = Decimal(t)
        except InvalidOperation:
            raise ErroCalculo('%s: valor inválido (%s).' % (campo, v))
    if not d.is_finite():
        raise ErroCalculo('%s: valor inválido.' % campo)
    if positivo and d < 0:
        raise ErroCalculo('%s não pode ser negativo.' % campo)
    return d


def data_de(v, campo):
    """Aceita date, 'AAAA-MM-DD' ou 'DD/MM/AAAA'."""
    if isinstance(v, date):
        return v
    t = str(v or '').strip()
    for formato in ('%Y-%m-%d', '%d/%m/%Y'):
        try:
            return datetime.strptime(t, formato).date()
        except ValueError:
            pass
    raise ErroCalculo('%s: use a data como DD/MM/AAAA.' % campo)


def brl(v):
    """1234.5 -> 'R$ 1.234,50'."""
    s = '{:,.2f}'.format(cent(v))
    return 'R$ ' + s.replace(',', '#').replace('.', ',').replace('#', '.')


def meses_fracao(ini, fim):
    """Meses de contrato pela regra da fração: cada mês do calendário conta 1 se houve 15 dias ou mais no período."""
    if fim < ini:
        return 0
    total = 0
    ano, mes = ini.year, ini.month
    while (ano, mes) <= (fim.year, fim.month):
        ultimo = calendar.monthrange(ano, mes)[1]
        a = max(ini, date(ano, mes, 1))
        b = min(fim, date(ano, mes, ultimo))
        if (b - a).days + 1 >= 15:
            total += 1
        mes += 1
        if mes == 13:
            ano, mes = ano + 1, 1
    return total


def anos_completos(ini, fim):
    return fim.year - ini.year - (1 if (fim.month, fim.day) < (ini.month, ini.day) else 0)


def _aniversario(data_base, ano):
    try:
        return data_base.replace(year=ano)
    except ValueError:  # 29 de fevereiro em ano sem 29
        return date(ano, 2, 28)


def inicio_periodo_ferias(admissao, ref):
    """Início do período aquisitivo que contém `ref` (aniversário do contrato)."""
    ani = _aniversario(admissao, ref.year)
    if ani > ref:
        ani = _aniversario(admissao, ref.year - 1)
    return ani


def dias_do_mes(ano, mes):
    return calendar.monthrange(ano, mes)[1]


def domingos_do_mes(ano, mes):
    return sum(1 for d in range(1, dias_do_mes(ano, mes) + 1) if date(ano, mes, d).weekday() == 6)


def competencia_de(texto, campo):
    """'05/2026' -> (2026, 5)."""
    try:
        mes, ano = str(texto).strip().split('/')
        mes, ano = int(mes), int(ano)
        if not (1 <= mes <= 12 and 1900 <= ano <= 2999):
            raise ValueError
        return ano, mes
    except (ValueError, AttributeError):
        raise ErroCalculo('%s: use a competência como MM/AAAA.' % campo)


@dataclass
class Verba:
    """Uma linha do resultado. `memoria` mostra a conta; `base_legal` cita a norma (a conferir no texto oficial)."""
    chave: str
    descricao: str
    valor: Decimal
    memoria: list = field(default_factory=list)
    base_legal: list = field(default_factory=list)

    def para_dict(self):
        return {'chave': self.chave, 'descricao': self.descricao, 'valor': str(cent(self.valor)),
                'valor_formatado': brl(self.valor), 'memoria': self.memoria, 'base_legal': self.base_legal}


def soma(valores):
    return cent(sum((Decimal(v) for v in valores), ZERO))


def resultado_padrao(titulo, verbas, pendencias, totais, resumo, fontes):
    """Formato único das três áreas: o gerador de planilha e a tela leem sempre este formato."""
    return {
        'titulo': titulo,
        'aviso': AVISO_ESTIMATIVA,
        'resumo': resumo,
        'verbas': [v.para_dict() for v in verbas],
        'totais': {k: str(cent(v)) for k, v in totais.items()},
        'totais_formatados': {k: brl(v) for k, v in totais.items()},
        'pendencias': pendencias,
        'fontes': fontes,
        'fontes_status': 'Citações: parte lida no texto oficial (docs/FONTES.md); as demais seguem sem conferência. '
                         'Valores sem conferência saem como pendência. Conferir antes de usar.',
    }
