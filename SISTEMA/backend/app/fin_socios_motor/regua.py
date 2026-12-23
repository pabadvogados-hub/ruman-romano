# -*- coding: utf-8 -*-
"""Régua de cobrança: qual aviso cabe a cada cobrança no dia, sem tocar em banco nem em rede.

Etapas (contadas a partir do vencimento):
  antes     3 dias antes: lembrete
  no_dia    no dia do vencimento
  atraso_N  N dias depois (1, 5 e 10): um aviso em cada um desses dias
Quem já pagou some: o status é consultado NA HORA, antes de entrar no lote e de ser enviado.
Cliente na lista de não cobrar nunca entra.
"""
from datetime import date

ANTES_DIAS = 3
ATRASOS = (1, 5, 10)
ABERTAS = ('PENDING', 'OVERDUE')

ETAPA_TEXTO = {
    'antes': 'Lembrete: vence em %d dias' % ANTES_DIAS,
    'no_dia': 'Vence hoje',
    'atraso_1': 'Venceu há 1 dia',
    'atraso_5': 'Venceu há 5 dias',
    'atraso_10': 'Venceu há 10 dias',
}


def etapa_do_dia(vencimento, hoje):
    """'antes', 'no_dia', 'atraso_N' ou None (hoje não é dia de aviso). vencimento e hoje: date."""
    dias = (vencimento - hoje).days
    if dias == ANTES_DIAS:
        return 'antes'
    if dias == 0:
        return 'no_dia'
    if -dias in ATRASOS:
        return 'atraso_%d' % -dias
    return None


def aberta(status) -> bool:
    return (status or '').upper() in ABERTAS


def planejar(cobrancas, hoje, nao_cobrar=(), status_agora=None):
    """Monta os avisos do dia.

    cobrancas: payments do Asaas (dict com id, customer, dueDate, value, status, deleted).
    nao_cobrar: ids de cliente (Asaas) que a régua não toca.
    status_agora(payment_id) -> dict do Asaas com o status atual, ou None se não conseguiu consultar.
    Devolve {'itens': [...], 'ignorados': [{'payment_id', 'motivo'}]}. Sem consulta, não há aviso.
    """
    nao = set(nao_cobrar or ())
    itens, ignorados = [], []
    for c in cobrancas or []:
        pid = c.get('id')
        if c.get('deleted'):
            continue
        try:
            venc = date.fromisoformat(str(c.get('dueDate') or '')[:10])
        except ValueError:
            ignorados.append({'payment_id': pid, 'motivo': 'vencimento inválido'})
            continue
        etapa = etapa_do_dia(venc, hoje)
        if not etapa:
            continue
        if c.get('customer') in nao:
            ignorados.append({'payment_id': pid, 'motivo': 'nao_cobrar'})
            continue
        agora = status_agora(pid) if status_agora else None
        if agora is None:
            ignorados.append({'payment_id': pid, 'motivo': 'status não consultado'})
            continue
        if not aberta(agora.get('status')):
            ignorados.append({'payment_id': pid, 'motivo': 'pago_na_hora', 'status': agora.get('status')})
            continue
        if agora.get('customer') in nao:
            ignorados.append({'payment_id': pid, 'motivo': 'nao_cobrar'})
            continue
        itens.append({
            'chave': '%s:%s:%s' % (pid, etapa, venc.isoformat()),
            'payment_id': pid,
            'customer_id': agora.get('customer') or c.get('customer') or '',
            'cliente_nome': agora.get('customerName') or c.get('customerName') or '',
            'valor': float(agora.get('value') or c.get('value') or 0),
            'vencimento': venc.isoformat(),
            'etapa': etapa,
        })
    return {'itens': itens, 'ignorados': ignorados}
