# -*- coding: utf-8 -*-
"""Dossiê Vivo: traz as mensagens novas de quem autorizou e propõe fatos para uma pessoa conferir.

Não manda mensagem para ninguém. Sem --gravar só mostra quantos dossiês entrariam.

  python SYNC/dossie_diario.py             # simula
  python SYNC/dossie_diario.py --gravar
"""
import argparse
import asyncio
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / 'SISTEMA' / 'backend'))


async def rodar(gravar):
    from sqlalchemy import select
    from app.database import AsyncSessionLocal, init_db
    from app.dossie import captura as CP
    from app.dossie.modelo import ATIVO, Dossie
    await init_db()
    async with AsyncSessionLocal() as db:
        ds = (await db.execute(select(Dossie).where(Dossie.situacao == ATIVO, Dossie.conversa_id.isnot(None),
                                                    Dossie.demonstracao.is_(False)))).scalars().all()
        print('Dossiês ativos com conversa ligada: %d' % len(ds))
        if not gravar:
            print('SIMULAÇÃO: nada foi gravado. Use --gravar.')
            return 0
        falhas = 0
        for d in ds:
            numero = d.id
            try:
                novos = await CP.capturar(db, d)
                r = await CP.analisar(db, d)
                print('Dossiê %d: %d registro(s) novo(s), %d fato(s) para conferir, %d na fila%s'
                      % (numero, novos, r['fatos'], r['restam'], '' if r['ia'] else ' (IA fora do ar)'))
                if not r['ia']:
                    break
            except Exception as e:                      # um dossiê com problema não para os outros
                await db.rollback()
                falhas += 1
                print('Dossiê %d: falhou (%s)' % (numero, type(e).__name__))
        return 1 if falhas else 0


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    p = argparse.ArgumentParser()
    p.add_argument('--gravar', action='store_true', help='grava os registros e os fatos sugeridos')
    sys.exit(asyncio.run(rodar(p.parse_args().gravar)))
