# -*- coding: utf-8 -*-
"""Conta para a Meta qual clique de anúncio virou contato qualificado, para ela procurar gente parecida.

Vai só o código do clique (ctwa_clid) e o nome do evento. Nunca nome, telefone, área ou conteúdo da conversa.
Maternidade e previdenciário ficam fora por padrão, porque tratam de saúde e família (META_RETORNO_AREAS).

    python SYNC/retorno_meta_socios.py            # prévia, não envia
    python SYNC/retorno_meta_socios.py --enviar

config/.env por sócio: META_ADS_TOKEN_*, META_DATASET_ID_*, META_PAGE_ID_*.
"""
import asyncio
import calendar
import os
import sys
from datetime import datetime, timedelta

import requests

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'SISTEMA', 'backend'))

from sqlalchemy import text  # noqa: E402

import app.whatsapp.models  # noqa: E402,F401
from app import nucleos as N  # noqa: E402
from app.database import AsyncSessionLocal, init_db  # noqa: E402
from app.marketing import servico as S  # noqa: E402
from app.whatsapp import ctwa  # noqa: E402
from app.whatsapp.models import Conversa  # noqa: E402

JANELA_DIAS = 6     # a Meta recusa evento com mais de 7 dias
CRIAR = 'create table if not exists mkt_retorno (clid text, evento text, resultado text, em text, primary key (clid, evento))'
AREAS = {x.strip() for x in (os.getenv('META_RETORNO_AREAS') or 'trabalhista,bancario,alvara').split(',') if x.strip()}


def enviar(socio, evento, quando, clid):
    """-> (resultado, motivo). 'enviado' | 'recusado' (só este evento, não repete) | 'conta' (vale para todos, tenta depois)."""
    chaves = ('META_ADS_TOKEN', 'META_DATASET_ID', 'META_PAGE_ID')
    v = [N.env_do_socio(k, socio) for k in chaves]
    faltam = ['%s_%s' % (k, N.SOCIOS[socio]['env']) for k, x in zip(chaves, v) if not x]
    if faltam:
        return 'conta', 'falta %s' % ', '.join(faltam)
    corpo = {'data': [{'event_name': evento, 'event_time': quando, 'action_source': 'business_messaging',
                       'messaging_channel': 'whatsapp', 'user_data': {'ctwa_clid': clid, 'page_id': v[2]}}],
             'access_token': v[0]}
    try:
        r = requests.post('https://graph.facebook.com/v21.0/%s/events' % v[1], json=corpo, timeout=45)
        d = r.json()
    except (requests.RequestException, ValueError):
        return 'conta', 'sem resposta da Meta'
    if r.status_code == 200:
        return 'enviado', ''
    e = d.get('error') or {}
    # token vencido (190), pagina fora do conjunto de dados (2804131) ou falha passageira: a rodada para e tenta depois
    conta = e.get('code') == 190 or e.get('error_subcode') == 2804131 or e.get('is_transient', True)
    return 'conta' if conta else 'recusado', str(e.get('message') or r.status_code)[:200]


async def main(valendo):
    await init_db()
    corte = datetime.utcnow() - timedelta(days=JANELA_DIAS)
    parados, enviados, previa = set(), 0, 0
    async with AsyncSessionLocal() as db:
        await db.execute(text(ctwa.CRIAR))
        await db.execute(text(CRIAR))
        feitos = {tuple(x) for x in (await db.execute(text('select clid, evento from mkt_retorno'))).all()}
        cliques = (await db.execute(text(
            "select conversa_id, ctwa_clid from wa_ctwa where coalesce(ctwa_clid, '') <> ''"))).all()
        for cid, clid in cliques:
            c = await db.get(Conversa, cid)
            if c is None or c.produto not in AREAS or N.nucleo(c.produto) is None or not S._qualificado(c):
                continue
            socio = N.socio_da_area(c.produto)
            if socio in parados:
                continue
            # hora do fato: a ultima mudanca de coluna (gravada em UTC); sem historico, a chegada da conversa
            mexeu = (await db.execute(text('select max(criado_em) from wa_board_hist where conversa_id=:c and bloqueado=0'),
                                      {'c': cid})).scalar()
            quando = datetime.fromisoformat(str(mexeu)[:19]) if mexeu else c.criado_em
            if quando < corte:
                continue
            eventos = ['LeadSubmitted'] + (['InitiateCheckout'] if c.pipeline_id in S.QUADROS_CONTRATOU else [])
            for ev in eventos:
                if (clid, ev) in feitos:
                    continue
                if not valendo:
                    previa += 1
                    print('[previa] conversa %d: %s' % (cid, ev))
                    continue
                resultado, motivo = enviar(socio, ev, calendar.timegm(quando.timetuple()), clid)
                if resultado == 'conta':      # vale para todos: para este socio e nao marca nada
                    parados.add(socio)
                    print('%s parou: %s' % (N.SOCIOS[socio]['tratamento'], motivo))
                    break
                await db.execute(text('insert into mkt_retorno values (:c, :e, :r, :q)'),
                                 {'c': clid, 'e': ev, 'r': resultado, 'q': datetime.utcnow().isoformat(timespec='seconds')})
                await db.commit()
                enviados += resultado == 'enviado'
        await db.commit()
    print('enviados=%d previa=%d' % (enviados, previa))


if __name__ == '__main__':
    asyncio.run(main('--enviar' in sys.argv))
