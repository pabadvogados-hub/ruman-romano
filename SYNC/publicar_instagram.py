# -*- coding: utf-8 -*-
"""Publica no Instagram o que um sócio aprovou e pôs na fila, na data e hora marcadas, e lê os números depois.

    python SYNC/publicar_instagram.py               # ensaio: mostra o que sairia agora
    python SYNC/publicar_instagram.py --publicar    # publica (cron a cada 5 minutos)
    python SYNC/publicar_instagram.py --metricas    # alcance, curtidas, comentários e salvamentos (1 vez por dia)

Peça com mais de 2 horas de atraso não sai sozinha: alguém decide na tela.
"""
import argparse
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'SISTEMA', 'backend'))

import app.whatsapp.models  # noqa: E402,F401  (registra as tabelas do CRM)
from app.database import AsyncSessionLocal, init_db  # noqa: E402
from app.marketing import servico as S  # noqa: E402


async def main(publicar, metricas):
    await init_db()
    async with AsyncSessionLocal() as db:
        if metricas:
            print('metricas: %d atualizadas, %d falhas' % await S.atualizar_metricas(db))
            return
        ids = await S.agendados(db)
    for i in ids:
        if not publicar:
            print('item %d sairia agora (ensaio)' % i)
            continue
        try:
            async with AsyncSessionLocal() as db:
                p = await S.reservar_publicacao(db, i)
            if p['status'] == 'publicando':
                p = await S.executar_publicacao(i)
            print('item %d: %s. %s %s' % (i, p['status'], p['mensagem'], p['permalink']))
        except ValueError as e:
            print('item %d: nada publicado. %s' % (i, e))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--publicar', action='store_true')
    ap.add_argument('--metricas', action='store_true')
    a = ap.parse_args()
    asyncio.run(main(a.publicar, a.metricas))
