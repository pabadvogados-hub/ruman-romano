# -*- coding: utf-8 -*-
"""Relatorio diario de marketing por socio: Meta (duas contas) cruzada com o CRM.

Gera o texto e mostra na tela. NAO envia para WhatsApp nem para ninguem: o envio aos sócios passa pela
aprovacao do sistema. Sem credencial da Meta, o relatorio diz o que falta e mostra so o CRM.

    python SYNC/relatorio_meta_socios.py                  # os dois socios, ultimo dia
    python SYNC/relatorio_meta_socios.py --socio elaine --dias 7
    python SYNC/relatorio_meta_socios.py --semana         # fechamento: repetir, cortar e 3 acoes
"""
import argparse
import asyncio
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, 'SISTEMA', 'backend'))

from sqlalchemy.exc import OperationalError  # noqa: E402

import app.whatsapp.models  # noqa: E402,F401  (registra as tabelas do CRM)
from app.database import AsyncSessionLocal  # noqa: E402
from app.marketing import servico as S  # noqa: E402
from app import nucleos as N  # noqa: E402


def linhas(p):
    out = []
    nome = N.SOCIOS[p['socio']]['tratamento']
    out.append('=== %s · %s a %s ===' % (nome, p['periodo']['desde'], p['periodo']['ate']))
    if p['meta']['erro']:
        out.append('Meta: %s' % p['meta']['erro'])
    c = p['conta']
    out.append('Investido: %s | Leads Meta: %s | Leads CRM: %s | Qualificados: %s | Desqualificados: %s'
               % (S.reais(c['gasto']), c['leads_meta'] if c['leads_meta'] is not None else 'sem dado',
                  c['leads_crm'], c['qualificados'], c['desqualificados']))
    out.append('Custo por lead: %s | Custo por qualificado: %s' % (S.reais(c['cpl']), S.reais(c['cpl_qualificado'])))
    for x in p['campanhas']:
        out.append('- %s [%s]: investido %s, leads CRM %d, qualificados %d, CPL qualificado %s'
                   % (x['nome'], x['status'], S.reais(x['gasto']), x['leads_crm'], x['qualificados'],
                      S.reais(x['cpl_qualificado'])))
    for s in p['sugestoes']:
        out.append('> %s (%s): %s' % (s['texto'], s['campanha'], s['por_que']))
    return out


def linhas_semana(f, socio):
    out = ['=== Fechamento da semana, %s ===' % N.SOCIOS[socio]['tratamento']]
    if f['aviso']:
        out.append('Meta: %s' % f['aviso'])
    for titulo, chave in (('Repetir', 'repetir'), ('Cortar', 'cortar'), ('Ações da semana', 'acoes')):
        out.append('%s:' % titulo)
        out += ['- %s' % x for x in f[chave]] or ['- Sem dado suficiente.']
    return out


async def main(socios, dias, semana=False):
    blocos = []
    async with AsyncSessionLocal() as db:
        for socio in socios:
            try:
                if semana:
                    blocos.append('\n'.join(linhas_semana(await S.fechamento(db, socio), socio)))
                    continue
                p = await S.painel(db, socio, dias)
            except OperationalError:
                sys.exit('Tabelas do CRM ainda nao existem neste banco. Rode o sistema uma vez para criá-las.')
            blocos.append('\n'.join(linhas(p)))
    print('\n\n'.join(blocos))
    print('\nNada foi enviado. Envio aos socios passa pela aprovacao do sistema.')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--socio', default='todos', choices=['todos'] + list(N.SOCIOS))
    ap.add_argument('--dias', type=int, default=1)
    ap.add_argument('--semana', action='store_true')
    a = ap.parse_args()
    if not 1 <= a.dias <= 90:
        sys.exit('--dias vai de 1 a 90.')
    lista = list(N.SOCIOS) if a.socio == 'todos' else [a.socio]
    asyncio.run(main(lista, a.dias, a.semana))
