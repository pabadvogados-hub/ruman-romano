# -*- coding: utf-8 -*-
"""Regras de leitura do painel: datas, janelas de semana e a classificação da operação (D2)."""
import re
import statistics
import unicodedata
from datetime import date, datetime, timedelta, timezone

from .. import nucleos as N

NOVA, ANTERIOR, A_CLASSIFICAR = 'nova', 'anterior', 'a_classificar'
ANO_OPERACAO_NOVA = 2027          # distribuído a partir de 2027 é operação nova (ESCOPO D2)
HORAS_SEM_RESPOSTA = 24           # ESCOPO A8: resposta em até 24h; passou disso, cobrar a equipe
BRT = timezone(timedelta(hours=-3))  # o Brasil não tem horário de verão desde 2019


def agora():
    return datetime.now(BRT).replace(tzinfo=None)


def sem_acento(texto):
    t = unicodedata.normalize('NFKD', str(texto or '')).encode('ascii', 'ignore').decode()
    return re.sub(r'\s+', ' ', t).strip().lower()


def data_de(valor):
    """'2027-01-05', '2027-01-05 10:00:00', '2027-01-05T10:00Z', '05/01/2027' -> date. Outro valor -> None."""
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    s = str(valor or '').strip()
    m = re.match(r'^(\d{4})-(\d{2})-(\d{2})', s)
    if m:
        return _data(m.group(1), m.group(2), m.group(3))
    m = re.match(r'^(\d{2})/(\d{2})/(\d{4})', s)
    if m:
        return _data(m.group(3), m.group(2), m.group(1))
    return None


def _data(ano, mes, dia):
    try:
        return date(int(ano), int(mes), int(dia))
    except ValueError:
        return None


def socios_de(texto):
    """Quais sócios aparecem num nome de advogado: 'Dr. Daniel Romano' -> ('daniel',)."""
    t = sem_acento(texto)
    achados = []
    for socio in (N.ELAINE, N.DANIEL):
        if socio in t and socio not in achados:
            achados.append(socio)
    return tuple(achados)


def classificar_operacao(data_distribuicao, advogados):
    """D2. `advogados` são as chaves dos sócios no processo ('elaine', 'daniel').

    - sem data válida, ou sem nenhum advogado cadastrado: a classificar (não se chuta);
    - Dr. Daniel aparece no processo: operação nova (vale para qualquer ano);
    - distribuído em 2027 ou depois: nova;
    - o resto (até 2026, só com a Dra. Elaine): anterior.
    """
    d = data_de(data_distribuicao)
    chaves = {a for a in (advogados or ()) if a in (N.ELAINE, N.DANIEL)}
    if d is None or not chaves:
        return A_CLASSIFICAR
    if N.DANIEL in chaves or d.year >= ANO_OPERACAO_NOVA:
        return NOVA
    return ANTERIOR


def janelas(hoje, dias=7):
    """(atual, anterior): cada uma é (inicio, fim) com datas inclusivas. Ex.: dias=7 -> 7 dias cada."""
    fim_atual = hoje
    ini_atual = hoje - timedelta(days=dias - 1)
    fim_ant = ini_atual - timedelta(days=1)
    ini_ant = fim_ant - timedelta(days=dias - 1)
    return (ini_atual, fim_atual), (ini_ant, fim_ant)


def na_janela(quando, janela):
    d = quando.date() if isinstance(quando, datetime) else data_de(quando)
    return d is not None and janela[0] <= d <= janela[1]


def horas_entre(inicio, fim):
    return round((fim - inicio).total_seconds() / 3600.0, 1)


def estatisticas_horas(valores):
    """-> (media, mediana) arredondadas, ou (None, None) quando não há nenhum tempo medido."""
    if not valores:
        return None, None
    return round(statistics.fmean(valores), 1), round(statistics.median(valores), 1)


def _slug(valor):
    return sem_acento(valor).replace(' ', '_').replace('-', '_')


def chave_area(valor):
    """Área do processo ou do card ('Trabalhista', 'TRABALHISTA', 'Salário-maternidade') -> chave de nucleos, ou ''."""
    t = _slug(valor)
    if t in N.NUCLEOS:
        return t
    for n in N.NUCLEOS.values():
        if _slug(n.rotulo) == t:
            return n.chave
    return ''
