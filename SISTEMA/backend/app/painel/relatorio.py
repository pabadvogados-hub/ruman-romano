# -*- coding: utf-8 -*-
"""Relatório semanal para os sócios (D3): texto curto, sem nome de cliente e sem dinheiro.

Quem envia é SYNC/relatorio_semanal_socios.py. Aqui só se monta o texto, a partir da apuração.
"""
from collections import Counter

from .. import nucleos as N
from . import numeros as NU

MAX_MOTIVOS = 3


def _motivos(itens):
    cont = Counter(it.get('motivo') or 'Motivo não registrado' for it in itens)
    return [f'{m} ({n})' for m, n in cont.most_common(MAX_MOTIVOS)]


def _linha(rotulo, apuracao, chave, socio):
    atual = len(NU.lista(apuracao, chave, socio=socio))
    ind = apuracao[chave]
    if ind.get('anterior') is None:
        return f'{rotulo}: {atual}'
    ant = len(NU.lista(apuracao, chave, socio=socio, periodo='anterior'))
    return f'{rotulo}: {atual} (semana anterior: {ant})'


def montar(socio, apuracao, hoje, dias=7):
    """apuracao = {'comercial': {...}, 'juridico': {...}} (ver leitura.apurar_tudo). Devolve o texto."""
    com, jur = apuracao['comercial'], apuracao['juridico']
    areas = [N.NUCLEOS[a].rotulo for a in N.areas_do_socio(socio) if N.ligado(a)]
    trat = N.SOCIOS[socio]['tratamento']
    linhas = [
        f'Relatório semanal ({dias} dias até {hoje.strftime("%d/%m/%Y")})',
        f'{trat}: áreas {", ".join(areas) or "nenhuma ligada"}.',
        '',
        'Comercial',
        _linha('Leads que chegaram', com, 'chegaram', socio),
        _linha('Qualificados', com, 'qualificados', socio),
        _linha('Fechados na semana', com, 'fechados_semana', socio),
        f'Desqualificados: {len(NU.lista(com, "desqualificados", socio=socio))}',
    ]
    motivos = _motivos(NU.lista(com, 'desqualificados', socio=socio))
    if motivos:
        linhas.append('Por que não fechou: ' + '; '.join(motivos))
    linhas += [
        f'Aguardando resposta da equipe: {len(NU.lista(com, "aguardando_resposta", socio=socio))}, '
        f'sendo {len(NU.lista(com, "sem_resposta_cobrar", socio=socio))} com mais de 24 h',
        '',
        'Jurídico',
        f'Processos ativos: {len(NU.lista(jur, "processos_ativos", socio=socio))}',
        f'Prazos abertos: {len(NU.lista(jur, "prazos_abertos", socio=socio))}',
        f'Peças na fila: {len(NU.lista(jur, "pecas_fila", socio=socio))}',
        f'Audiências nos próximos 30 dias: {len(NU.lista(jur, "audiencias_proximas", socio=socio))}',
    ]
    return '\n'.join(linhas)
