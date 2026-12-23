# -*- coding: utf-8 -*-
"""API das reunioes e ligacoes transcritas (C6). Login para registrar, ler e decidir rascunhos.

Confirmar cobranca exige acesso financeiro. Nada sai daqui: confirmar so marca o rascunho como decidido.
"""
import json
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import nucleos as N
from ..database import Usuario, get_db
from ..deps import usuario_atual
from ..reunioes_motor import rascunhos as RS
from ..reunioes_motor import relatorio as RL
from ..reunioes_motor.modelo import Reuniao
from ..whatsapp import transcricao as TR
from ..whatsapp import aprovacao as PA

router = APIRouter(prefix='/api/reunioes', tags=['reunioes'])
MAX_AUDIO_BYTES = 40 * 1024 * 1024


class Texto(BaseModel):
    area: str
    cliente_nome: str = ''
    texto: str


class Edicao(BaseModel):
    texto: str | None = None


def _area_ligada(area):
    if N.nucleo(area) is None:
        raise HTTPException(404, 'Area desconhecida')
    if not N.ligado(area):
        raise HTTPException(409, 'Area desligada')


def _dict(r: Reuniao):
    return {'id': r.id, 'area': r.area, 'socio': r.socio, 'cliente_nome': r.cliente_nome, 'origem': r.origem,
            'status': r.status, 'texto': r.texto, 'relatorio': json.loads(r.relatorio or '{}'),
            'rascunhos': json.loads(r.rascunhos or '[]'),
            'criado_em': r.criado_em.isoformat() if r.criado_em else None, 'criado_por': r.criado_por}


async def _guardar(db, user, area, cliente, origem, texto, status_extra=None):
    rel = RL.gerar(texto, area)
    status = status_extra or ('relatorio_pronto' if rel.get('ia') else 'sem_ia')
    r = Reuniao(area=area, socio=N.socio_da_area(area), cliente_nome=(cliente or '')[:200], origem=origem,
                texto=texto or '', status=status, relatorio=json.dumps(rel, ensure_ascii=False),
                rascunhos=json.dumps(RS.de_relatorio(rel), ensure_ascii=False),
                criado_por=(user.email or '')[:200], criado_em=datetime.utcnow())
    db.add(r)
    await db.commit()
    return r


@router.post('/texto', status_code=201)
async def reuniao_por_texto(corpo: Texto, user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    _area_ligada(corpo.area)
    if not corpo.texto.strip():
        raise HTTPException(400, 'Cole a transcricao')
    r = await _guardar(db, user, corpo.area, corpo.cliente_nome, 'texto', corpo.texto)
    return _dict(r)


@router.post('/audio', status_code=201)
async def reuniao_por_audio(area: str = Form(...), cliente_nome: str = Form(''), arquivo: UploadFile = File(...),
                            user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    _area_ligada(area)
    dados = await arquivo.read()
    if not dados or len(dados) > MAX_AUDIO_BYTES:
        raise HTTPException(400, 'Audio vazio ou acima de 40 MB')
    texto = TR.transcrever_bytes(dados)
    status = None if texto else 'sem_transcricao'
    r = await _guardar(db, user, area, cliente_nome, 'audio', texto, status_extra=status)
    return _dict(r)


@router.get('')
async def listar(user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Reuniao).order_by(Reuniao.id.desc()).limit(100))).scalars().all()
    return [_dict(r) for r in rows]


@router.get('/{reuniao_id}')
async def ver(reuniao_id: int, user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    r = await db.get(Reuniao, reuniao_id)
    if r is None:
        raise HTTPException(404, 'Reuniao nao encontrada')
    return _dict(r)


async def _decidir(reuniao_id, idx, acao, user, db, texto=None):
    r = await db.get(Reuniao, reuniao_id)
    if r is None:
        raise HTTPException(404, 'Reuniao nao encontrada')
    lista = json.loads(r.rascunhos or '[]')
    alvo = next((x for x in lista if x['idx'] == idx), None)
    if alvo is None:
        raise HTTPException(404, 'Rascunho nao encontrado')
    if alvo['tipo'] == 'cobranca' and not PA.pode_aprovar(user):
        raise HTTPException(403, 'Cobranca so pode ser decidida pelos socios')
    try:
        nova = RS.decidir(lista, idx, acao, user.email or '', texto)
    except ValueError as e:
        raise HTTPException(409, str(e))
    if acao == 'confirmar' and alvo['tipo'] == 'tarefa':
        # confirmar tarefa de reunião LANÇA a tarefa de verdade no sistema (routers/tarefas), não só marca o rascunho.
        # Se não gravar, o rascunho continua pendente e a pessoa vê o erro.
        from ..routers import tarefas as TK
        titulo = next(x['texto'] for x in nova if x['idx'] == idx).strip()[:200] or 'Tarefa de reunião'
        dados = TK.TarefaIn(tipo='ACOMPANHAMENTO', titulo=titulo, prioridade='normal',
                            descricao='Criada a partir da reunião #%d (rascunho %d). Confirmada por %s.'
                                      % (r.id, idx, user.email or ''))
        try:
            feita = await run_in_threadpool(TK.criar, dados, user)
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(502, 'Tarefa não foi gravada no sistema (%s). O rascunho continua pendente.'
                                % type(e).__name__)
        for x in nova:
            if x['idx'] == idx:
                x['tarefa_id'] = (feita or {}).get('id') if isinstance(feita, dict) else None
    r.rascunhos = json.dumps(nova, ensure_ascii=False)
    await db.commit()
    return _dict(r)


@router.post('/{reuniao_id}/rascunhos/{idx}/confirmar')
async def confirmar(reuniao_id: int, idx: int, corpo: Edicao | None = None,
                    user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    return await _decidir(reuniao_id, idx, 'confirmar', user, db, corpo.texto if corpo else None)


@router.post('/{reuniao_id}/rascunhos/{idx}/descartar')
async def descartar(reuniao_id: int, idx: int, user: Usuario = Depends(usuario_atual),
                    db: AsyncSession = Depends(get_db)):
    return await _decidir(reuniao_id, idx, 'descartar', user, db)
