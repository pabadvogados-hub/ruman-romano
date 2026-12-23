# -*- coding: utf-8 -*-
"""Lê a fila do radar. A tabela radar_processos é do módulo radar (outro dono); aqui só se consulta."""
from sqlalchemy import text
from sqlalchemy.exc import OperationalError, ProgrammingError


async def processos_aprovados(db) -> set:
    """ids de radar_processos com status 'aprovado_abordagem'. Sem a tabela ainda, a fila fica vazia."""
    try:
        res = await db.execute(text("SELECT id FROM radar_processos WHERE status = 'aprovado_abordagem'"))
    except (OperationalError, ProgrammingError):
        await db.rollback()
        return set()
    return {int(r[0]) for r in res.fetchall()}
