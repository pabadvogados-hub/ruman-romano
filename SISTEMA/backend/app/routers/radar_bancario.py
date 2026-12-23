# -*- coding: utf-8 -*-
"""Rotas do radar bancario (B1). Prefixo /api/radar-bancario.

Leitura: usuario logado. Mudar status e subir a inicial: usuario logado (decisao da equipe, nada sai).
Mandar para a fila de abordagem e disparar a varredura do DJEN: so admin (sócios).
"""
import asyncio
import re
from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import Usuario, get_db
from ..deps import requer_admin, usuario_atual
from ..radar import djen, inicial, servico as S
from ..radar.modelos import APROVADO, RadarProcesso

router = APIRouter(prefix='/api/radar-bancario', tags=['radar-bancario'])
TAMANHO_MAX_PDF = 25 * 1024 * 1024
TRIBUNAL = r'^[A-Z]{2,5}$'


class MudancaStatus(BaseModel):
    status: str = Field(max_length=30)


class Varredura(BaseModel):
    dias: int = Field(1, ge=1, le=30)
    tribunais: Optional[list[str]] = None
    comarca: Optional[str] = Field(None, max_length=120)


async def _do_processo(db: AsyncSession, pid: int) -> RadarProcesso:
    linha = await db.get(RadarProcesso, pid)
    if linha is None:
        raise HTTPException(404, 'Processo não encontrado no radar.')
    return linha


@router.get('/funil')
async def funil(user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    return await S.funil(db)


@router.get('/processos')
async def processos(status: str = '', pessoa: str = '', tipo: str = '', credor: str = '', comarca: str = '',
                    fase: str = '', urgencia_min: int = 0, valor_min: float = 0, sem_advogado: str = '',
                    q: str = '', limite: int = 200, user: Usuario = Depends(usuario_atual),
                    db: AsyncSession = Depends(get_db)):
    filtros = {'status': status, 'pessoa': pessoa, 'tipo': tipo, 'credor': credor[:120], 'comarca': comarca[:120],
               'fase': fase, 'urgencia_min': urgencia_min, 'valor_min': valor_min, 'sem_advogado': sem_advogado,
               'q': q[:120]}
    linhas = await S.listar(db, filtros, limite)
    total = await S.contar(db, filtros)
    return {'total': total, 'itens': [S.ficha(l) for l in linhas]}


@router.get('/processos/{pid}')
async def processo(pid: int, user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    return S.ficha(await _do_processo(db, pid))


@router.post('/processos/{pid}/status')
async def mudar_status(pid: int, corpo: MudancaStatus, user: Usuario = Depends(usuario_atual),
                       db: AsyncSession = Depends(get_db)):
    if corpo.status == APROVADO:
        raise HTTPException(400, 'Para enviar à abordagem use o botão próprio (só administradores).')
    await _do_processo(db, pid)
    try:
        linha = await S.mudar_status(db, pid, corpo.status, user.email)
    except S.StatusInvalido as e:
        raise HTTPException(400, str(e))
    return S.ficha(linha)


@router.post('/processos/{pid}/enviar-abordagem')
async def enviar_abordagem(pid: int, user: Usuario = Depends(requer_admin), db: AsyncSession = Depends(get_db)):
    await _do_processo(db, pid)
    try:
        linha = await S.mudar_status(db, pid, APROVADO, user.email)
    except S.StatusInvalido as e:
        raise HTTPException(400, str(e))
    return S.ficha(linha)


@router.post('/processos/{pid}/leitura-inicial')
async def subir_inicial(pid: int, arquivo: UploadFile = File(...), user: Usuario = Depends(usuario_atual),
                        db: AsyncSession = Depends(get_db)):
    linha = await _do_processo(db, pid)
    nome = (arquivo.filename or '').lower()
    if not nome.endswith('.pdf') and arquivo.content_type not in ('application/pdf', 'application/octet-stream'):
        raise HTTPException(400, 'Envie o PDF da inicial.')
    conteudo = await arquivo.read(TAMANHO_MAX_PDF + 1)
    if len(conteudo) > TAMANHO_MAX_PDF:
        raise HTTPException(413, 'PDF maior que 25 MB.')
    try:
        campos = await asyncio.to_thread(inicial.analisar_pdf, conteudo, linha.numero_processo)
    except ValueError as e:
        raise HTTPException(400, str(e))
    linha.leitura_inicial = {**campos, 'arquivo': arquivo.filename or 'inicial.pdf', 'por': user.email,
                             'lido_em': date.today().isoformat()}
    linha.atualizado_por = user.email
    await db.commit()
    return S.ficha(linha)


@router.post('/processos/{pid}/pre-parecer')
async def pre_parecer(pid: int, user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    linha = await _do_processo(db, pid)
    try:
        texto = await asyncio.to_thread(S.pre_parecer_texto, linha.devedor, linha.credor, linha.classe, linha.trecho)
    except S.SemIA as e:
        raise HTTPException(503, str(e))
    linha.pre_parecer = texto
    linha.atualizado_por = user.email
    await db.commit()
    return S.ficha(linha)


@router.post('/varrer')
async def varrer(corpo: Varredura, user: Usuario = Depends(requer_admin), db: AsyncSession = Depends(get_db)):
    cfg = S.configuracao()
    tribunais = [t.strip().upper() for t in (corpo.tribunais or cfg['tribunais'])]
    if not tribunais or any(not re.match(TRIBUNAL, t) for t in tribunais):
        raise HTTPException(400, 'Tribunal inválido (use a sigla, como TJSP).')
    ate = date.today()
    desde = ate - timedelta(days=corpo.dias)
    comarca = corpo.comarca if corpo.comarca is not None else cfg['comarca']
    casos, lidas = await asyncio.to_thread(S.coletar, djen.buscar, tribunais, desde.isoformat(), ate.isoformat(), comarca)
    resultado = await S.gravar(db, casos)
    return {'desde': desde.isoformat(), 'ate': ate.isoformat(), 'tribunais': tribunais, 'comarca': comarca,
            'publicacoes_lidas': lidas, 'processos_banco': len(casos), **resultado}
