# -*- coding: utf-8 -*-
"""Cron do primeiro contato do radar: uma passada por execução (sugerido a cada 5 min, seg a sex).
Sem ABORDAGEM_ON=1 no config/.env não envia nada. As regras estão em app/abordagem/regras.py.
Uso: python SYNC/abordagem_disparo.py"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'SISTEMA' / 'backend'))


async def main():
    from app.database import AsyncSessionLocal, engine, Base
    import app.abordagem.modelos  # noqa: F401
    import app.whatsapp.models  # noqa: F401
    from app.abordagem import servico as S

    tabelas = [t for n, t in Base.metadata.tables.items() if n.startswith('abordagem_')]
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all, tables=tabelas)
    async with AsyncSessionLocal() as db:
        resultado = await S.rodar_agora(db)
    print(resultado)


if __name__ == '__main__':
    asyncio.run(main())
