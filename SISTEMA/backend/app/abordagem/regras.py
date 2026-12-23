# -*- coding: utf-8 -*-
"""Regras fixas do primeiro contato. Mudar aqui é decisão do Dr. Daniel, não ajuste técnico."""
import os
from datetime import date, datetime, time, timedelta, timezone

# Fixa no código de propósito: nenhum lote sai antes dela, mesmo com as outras travas ligadas.
DATA_MINIMA = date(2027, 1, 11)
BRASILIA = timezone(timedelta(hours=-3))   # Brasil não tem horário de verão desde 2019
JANELA_INICIO = time(9, 30)
JANELA_FIM = time(17, 0)
# (mensagens no bloco, minutos de pausa depois do bloco). Variado de propósito.
BLOCOS = ((5, 10), (10, 8), (7, 12), (6, 9), (8, 11))
# Segundos entre duas mensagens do mesmo bloco.
INTERVALOS_S = (75, 120, 60, 150, 90)
# Data fixa: nacionais, 25/01 (São Paulo) e 09/07 (Estado de SP). Os móveis saem da Páscoa, em eh_feriado.
FERIADOS_FIXOS = ((1, 1), (1, 25), (4, 21), (5, 1), (7, 9), (9, 7), (10, 12), (11, 2), (11, 15), (11, 20), (12, 25))
LIMITE_FALHAS_SEGUIDAS = 3
TAXA_SAIDA_MAX = 0.03       # acima disso, o lote para sozinho
AMOSTRA_MINIMA_SAIDA = 20   # a taxa só conta depois de tantos envios no lote


def ligada() -> bool:
    return (os.getenv('ABORDAGEM_ON') or '').strip() == '1'


def numero_id() -> int:
    try:
        return int(os.getenv('ABORDAGEM_NUMERO_ID') or 0)
    except ValueError:
        return 0


def teto_diario() -> int:
    """ABORDAGEM_TETO_DIA; valor inválido vira 0 (não envia)."""
    try:
        return max(0, int(os.getenv('ABORDAGEM_TETO_DIA') or 20))
    except ValueError:
        return 0


def audio_url() -> str:
    return (os.getenv('ABORDAGEM_AUDIO_URL') or '').strip()


def agora_brasilia() -> datetime:
    return datetime.now(BRASILIA).replace(tzinfo=None)


def eh_feriado(d: date) -> bool:
    """Nacionais, Consciência Negra, Carnaval, Sexta-feira Santa, Corpus Christi e os da cidade de São Paulo."""
    from ..controladoria_motor.feriados import _pascoa
    moveis = {_pascoa(d.year) + timedelta(days=n) for n in (-48, -47, -46, -2, 60)}
    return (d.month, d.day) in FERIADOS_FIXOS or d in moveis


def dentro_da_janela(agora: datetime) -> bool:
    if agora.weekday() >= 5 or eh_feriado(agora.date()):
        return False
    return JANELA_INICIO <= agora.time() < JANELA_FIM


def travas(agora: datetime, lote) -> str:
    """Motivo para NÃO disparar, ou '' se as três travas estão abertas. Cada uma, sozinha, barra."""
    if not ligada():
        return 'ABORDAGEM_ON desligado'
    if agora.date() < DATA_MINIMA:
        return 'antes de 11/01/2027'
    if lote is None or lote.status != 'aprovado' or not lote.aprovado_por:
        return 'sem lote aprovado por admin'
    return ''


def excesso_de_saidas(enviados: int, saidas: int) -> bool:
    return enviados >= AMOSTRA_MINIMA_SAIDA and saidas / enviados > TAXA_SAIDA_MAX
