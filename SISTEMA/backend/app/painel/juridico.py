# -*- coding: utf-8 -*-
"""Jurídico por área (D1) e operação nova x anterior (D2). Função pura: recebe dicionários lidos (leitura.py).

Processo: id, numero, area (texto guardado no processo), fase, responsavel (nome do advogado),
  data_distribuicao, encerrado.
Prazo: chave, processo (número), ato, vencimento (date ou None).
Peça (fila de produção): id, processo (número), skill, status, criado_em.
Audiência: processo, data (date), subtipo, status.
"""
from datetime import timedelta

from .. import nucleos as N
from . import regras as R



def _responsaveis(processo):
    return R.socios_de(processo.get('responsavel'))


def _item_processo(p):
    area = R.chave_area(p.get('area'))
    operacao = R.classificar_operacao(p.get('data_distribuicao'), _responsaveis(p))
    return {'tipo': 'processo', 'id': p['id'], 'titulo': p.get('numero') or 'Sem número', 'area': area,
            'socio': N.socio_da_area(area) if area else '', 'etapa': p.get('fase') or '',
            'responsavel': p.get('responsavel') or '', 'quando': p.get('data_distribuicao') or '',
            'operacao': operacao, 'motivo': '', 'horas': None}


def _de_processo(p, tipo, quando, etapa, chave):
    it = _item_processo(p)
    it.update(tipo=tipo, id=chave, etapa=etapa, quando=quando)
    return it


def apurar(processos, prazos, pecas, audiencias, hoje):
    ativos = [p for p in processos if not p.get('encerrado')]
    por_numero = {p['numero']: p for p in ativos if p.get('numero')}

    def do_processo(numero):
        return por_numero.get(numero)

    prazos_abertos = []
    for pr in prazos:
        p = do_processo(pr['processo'])
        if p is None or pr.get('vencimento') is None or pr['vencimento'] < hoje:
            continue
        prazos_abertos.append(_de_processo(p, 'prazo', pr['vencimento'].isoformat(), pr.get('ato') or '',
                                           pr['chave']))

    pecas_fila = []
    for pc in pecas:
        p = do_processo(pc['processo'])
        if p is None or pc.get('status') != 'aguardando':
            continue
        pecas_fila.append(_de_processo(p, 'peca', pc.get('criado_em') or '', pc.get('skill') or '', pc['id']))

    limite = hoje + timedelta(days=30)
    audiencias_prox = []
    for au in audiencias:
        p = do_processo(au['processo'])
        if p is None or au.get('status') != 'ativa' or au.get('data') is None:
            continue
        if not hoje <= au['data'] <= limite:
            continue
        audiencias_prox.append(_de_processo(p, 'audiencia', au['data'].isoformat(), au.get('subtipo') or '',
                                            '%s|%s' % (au['processo'], au['data'].isoformat())))

    itens_ativos = [_item_processo(p) for p in ativos]
    ind = {
        'processos_ativos': {'rotulo': 'Processos ativos', 'itens': itens_ativos, 'anterior': None},
        'prazos_abertos': {'rotulo': 'Prazos abertos', 'itens': prazos_abertos, 'anterior': None},
        'pecas_fila': {'rotulo': 'Peças na fila', 'itens': pecas_fila, 'anterior': None},
        'audiencias_proximas': {'rotulo': 'Audiências nos próximos 30 dias', 'itens': audiencias_prox,
                                'anterior': None},
    }
    for op, rotulo in (('nova', 'Operação nova'), ('anterior', 'Operação anterior'),
                       ('a_classificar', 'A classificar')):
        ind['operacao_' + op] = {'rotulo': rotulo,
                                 'itens': [it for it in itens_ativos if it['operacao'] == op],
                                 'anterior': None}
    return ind
