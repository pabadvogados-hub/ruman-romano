# -*- coding: utf-8 -*-
"""Régua de cobrança por sócio: monta os avisos de HOJE para aprovação (ESCOPO D4).

Rotina diária (cron, ver docs/FINANCEIRO_DOIS_SOCIOS.md). Ela SÓ grava os avisos como 'pendente'
na tabela fin_socios_regua. Não envia nada: o aviso vai ao cliente só depois de aprovado por
um dos sócios na tela, e o envio ao cliente ainda não está ligado.

Uso:
    python SYNC/regua_cobranca_socios.py
"""
import asyncio
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / 'SISTEMA' / 'backend'))


async def main():
    from app.database import engine, AsyncSessionLocal, Base
    import app.fin_socios_motor.modelos  # noqa: F401  (registra as tabelas em Base)
    from app.fin_socios_motor import servico as S, contas as C

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with AsyncSessionLocal() as db:
        for socio in C.SOCIOS:
            r = await S.gerar_lote(db, socio)
            if not r.get('conectado'):
                print('%s: conta não conectada, nada a fazer' % socio)
            elif r.get('erro'):
                print('%s: %s' % (socio, r['erro']))
            else:
                print('%s: %d aviso(s) novo(s) para aprovar; deixados de fora: %s'
                      % (socio, r['novos'], r.get('nao_entraram') or 'nenhum'))


if __name__ == '__main__':
    asyncio.run(main())
