# -*- coding: utf-8 -*-
"""Painel dos agentes de atendimento: liga/desliga por agente, histórico de decisões, números do dia e simulador.

Leitura: qualquer pessoa logada. Liga/desliga: só admin. O simulador conversa com um agente sem enviar
nada e sem gravar decisão.
"""
import asyncio
from datetime import date
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..agentes_ia import orquestrador as orq
from ..database import get_db, Usuario
from ..deps import requer_admin, usuario_atual

router = APIRouter(prefix='/api/agentes-ia', tags=['agentes-ia'])


class LigadoIn(BaseModel):
    ligado: bool


class MensagemIn(BaseModel):
    papel: Literal['user', 'assistant']
    texto: str = Field(min_length=1, max_length=2000)


class SimulacaoIn(BaseModel):
    agente: str = Field('', max_length=40)
    mensagens: list[MensagemIn] = Field(min_length=1, max_length=30)
    nome_cliente: str = Field('', max_length=120)
    area: str = Field('', max_length=40)
    e_cliente: bool = False


def _item(chave, itens):
    for it in itens:
        if it['chave'] == chave:
            return it
    return None


@router.get('/agentes')
async def agentes_lista(user: Usuario = Depends(usuario_atual)):
    return {'itens': await asyncio.to_thread(orq.catalogo)}


@router.put('/agentes/{chave}/ligado')
async def agente_ligar(chave: str, corpo: LigadoIn, user: Usuario = Depends(requer_admin)):
    if chave not in orq.TODAS:
        raise HTTPException(404, 'Agente desconhecido')
    await asyncio.to_thread(orq.gravar_ligado, chave, corpo.ligado, user.email)
    itens = await asyncio.to_thread(orq.catalogo)
    return _item(chave, itens)


@router.get('/decisoes')
async def decisoes(
    agente: str = '', area: str = '', resultado: str = '', revisao: str = '',
    de: Optional[date] = None, ate: Optional[date] = None, dia: Optional[date] = None,
    limite: int = Query(100, ge=1, le=500),
    user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db),
):
    if resultado and resultado not in orq.RESULTADOS:
        raise HTTPException(422, 'Resultado desconhecido')
    if revisao and revisao not in orq.REVISOES:
        raise HTTPException(422, 'Revisao desconhecida')
    if dia:
        de = ate = dia
    st = orq.consulta_decisoes(agente=agente, area=area, resultado=resultado, revisao=revisao, de=de, ate=ate)
    linhas = (await db.execute(st.limit(limite))).scalars().all()
    return {'itens': [orq.serializa(x) for x in linhas], 'limite': limite}


@router.get('/numeros-do-dia')
async def numeros_do_dia(dia: Optional[date] = None, user: Usuario = Depends(usuario_atual),
                         db: AsyncSession = Depends(get_db)):
    d = dia or orq.dia_local()
    numeros = []
    for rotulo, filtro in orq.NUMEROS_DO_DIA:
        filtros = dict(filtro, de=d, ate=d)
        total = (await db.execute(orq.contagem(filtros))).scalar_one()
        # o painel abre a lista com este mesmo filtro em /decisoes
        numeros.append({'rotulo': rotulo, 'total': total,
                        'filtro': dict(filtro, dia=d.isoformat())})
    return {'dia': d.isoformat(), 'numeros': numeros}


@router.post('/simular')
async def simular(corpo: SimulacaoIn, user: Usuario = Depends(usuario_atual)):
    if corpo.agente and corpo.agente not in orq.TODAS:
        raise HTTPException(404, 'Agente desconhecido')
    historico = [{'role': m.papel, 'content': m.texto} for m in corpo.mensagens]
    ctx = {'area': corpo.area} if corpo.area else {}
    if corpo.e_cliente:
        ctx['e_cliente'] = True
    decisao = await asyncio.to_thread(
        orq.responder, historico, False, None, corpo.nome_cliente, ctx,
        registrar=False, agente=corpo.agente or None)
    return {'simulacao': True, 'enviado': False, 'decisao': decisao}
