"""Resumo da tela inicial."""
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from ..deps import usuario_atual
from ..database import get_db, Usuario
from ..whatsapp.models import Conversa, Fluxo, Pipeline

router = APIRouter(prefix='/api/dashboard', tags=['dashboard'])


@router.get('/resumo')
async def resumo(user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    agora = datetime.utcnow()
    inicio_hoje = agora.replace(hour=0, minute=0, second=0, microsecond=0)
    inicio_semana = inicio_hoje - timedelta(days=6)
    inicio_serie = inicio_hoje - timedelta(days=13)

    async def _count(where=None):
        q = select(func.count(Conversa.id))
        if where is not None:
            q = q.where(where)
        return (await db.execute(q)).scalar() or 0

    total = await _count()
    nao_lidas = await _count(Conversa.nao_lidas > 0)
    novos_hoje = await _count(Conversa.criado_em >= inicio_hoje)
    novos_semana = await _count(Conversa.criado_em >= inicio_semana)

    tag_rows = (await db.execute(
        select(Conversa.tag, func.count(Conversa.id)).group_by(Conversa.tag))).all()
    por_tag = {}
    for t, c in tag_rows:
        t = (t or '').strip()
        if t:
            por_tag[t] = c

    fx = (await db.execute(
        select(Fluxo.tipo, func.count(Fluxo.id)).where(Fluxo.ativo == True).group_by(Fluxo.tipo))).all()
    fluxos_ativos = {t: c for t, c in fx}

    pipe = (await db.execute(select(Pipeline.id).where(Pipeline.nome == 'Produção'))).scalar_one_or_none()
    em_producao, producao_fases = 0, {}
    if pipe:
        em_producao = await _count(Conversa.pipeline_id == pipe)
        pf = (await db.execute(
            select(Conversa.etapa, func.count(Conversa.id))
            .where(Conversa.pipeline_id == pipe).group_by(Conversa.etapa))).all()
        producao_fases = {e: c for e, c in pf if e}

    serie_rows = (await db.execute(
        select(func.date(Conversa.criado_em), func.count(Conversa.id))
        .where(Conversa.criado_em >= inicio_serie)
        .group_by(func.date(Conversa.criado_em)))).all()
    mapa = {str(d): c for d, c in serie_rows}
    serie = []
    for i in range(14):
        dia = (inicio_serie + timedelta(days=i)).date()
        serie.append({'dia': dia.isoformat(), 'valor': mapa.get(dia.isoformat(), 0)})

    return {
        'conversas_total': total,
        'nao_lidas': nao_lidas,
        'novos_hoje': novos_hoje,
        'novos_semana': novos_semana,
        'fluxos_ativos': fluxos_ativos,
        'fluxos_total': sum(fluxos_ativos.values()),
        'em_producao': em_producao,
        'producao_fases': producao_fases,
        'por_tag': por_tag,
        'serie_novos': serie,
    }
