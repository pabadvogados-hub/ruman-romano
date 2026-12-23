# -*- coding: utf-8 -*-
"""Rotas do primeiro contato do radar. Só os sócios (admin): a fila tem nome e telefone de quem não é cliente.
Registrar pedido de saída: qualquer login, porque é proteção. Nada aqui manda mensagem fora do disparo, e o disparo passa pelas três travas."""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..abordagem import bloqueio as B
from ..abordagem import fila as F
from ..abordagem import mensagens as M
from ..abordagem import regras as R
from ..abordagem import servico as S
from ..abordagem.modelos import AbordagemBloqueio, AbordagemContato, AbordagemLote
from ..database import Usuario, get_db
from ..deps import requer_admin, usuario_atual

router = APIRouter(prefix='/api/abordagem', tags=['abordagem'])


class ContatoIn(BaseModel):
    processo_id: int
    telefone: str = Field(min_length=8, max_length=30)
    nome: str = Field(default='', max_length=200)
    origem_dado: str = Field(min_length=5, max_length=300)


class LoteIn(BaseModel):
    contato_ids: list[int] = Field(min_length=1, max_length=200)


class SaidaIn(BaseModel):
    telefone: str = Field(min_length=8, max_length=30)
    motivo: str = Field(default='pedido de saida registrado pela equipe', max_length=300)


class MotivoIn(BaseModel):
    motivo: str = Field(default='parada manual', max_length=300)


def _erro(e: ValueError):
    raise HTTPException(400, str(e))


def _contato_dict(c: AbordagemContato) -> dict:
    return {'id': c.id, 'processo_id': c.processo_id, 'telefone': c.telefone, 'nome': c.nome,
            'origem_dado': c.origem_dado, 'informado_por': c.informado_por, 'status': c.status,
            'lote_id': c.lote_id, 'informado_em': c.informado_em.isoformat() if c.informado_em else None}


@router.get('/status')
async def status(db: AsyncSession = Depends(get_db), user: Usuario = Depends(requer_admin)):
    return await S.painel(db, R.agora_brasilia())


@router.get('/fila')
async def fila(db: AsyncSession = Depends(get_db), user: Usuario = Depends(requer_admin)):
    """Contatos informados, com o processo do radar ao lado. 'no_radar' diz se ainda está aprovado."""
    aprovados = await F.processos_aprovados(db)
    res = await db.execute(select(AbordagemContato).order_by(AbordagemContato.id.desc()).limit(500))
    itens = [dict(_contato_dict(c), no_radar=c.processo_id in aprovados) for c in res.scalars().all()]
    return {'itens': itens, 'processos_aprovados': len(aprovados),
            'origens': [{'valor': k, 'rotulo': v} for k, v in M.ORIGENS.items()]}


@router.post('/contatos', status_code=201)
async def informar(body: ContatoIn, db: AsyncSession = Depends(get_db), user: Usuario = Depends(requer_admin)):
    try:
        c = await S.informar_contato(db, body.processo_id, body.telefone, body.nome, body.origem_dado,
                                     user.email, R.agora_brasilia())
    except ValueError as e:
        _erro(e)
    return _contato_dict(c)


@router.delete('/contatos/{contato_id}')
async def remover_contato(contato_id: int, db: AsyncSession = Depends(get_db),
                          user: Usuario = Depends(requer_admin)):
    """Só tira da fila contato que ainda não está em lote. Não apaga: fica como 'removido'."""
    c = await db.get(AbordagemContato, contato_id)
    if c is None:
        raise HTTPException(404, 'contato nao encontrado')
    if c.status != 'na_fila' or c.lote_id is not None:
        raise HTTPException(400, 'contato ja esta em lote ou ja foi tratado')
    c.status = 'removido'
    c.atualizado_em = R.agora_brasilia()
    await db.commit()
    return {'ok': True}


@router.get('/lotes')
async def lotes(db: AsyncSession = Depends(get_db), user: Usuario = Depends(requer_admin)):
    res = await db.execute(select(AbordagemLote).order_by(AbordagemLote.id.desc()).limit(100))
    return {'itens': [{'id': l.id, 'status': l.status, 'criado_por': l.criado_por,
                       'aprovado_por': l.aprovado_por} for l in res.scalars().all()]}


@router.post('/lotes', status_code=201)
async def montar(body: LoteIn, db: AsyncSession = Depends(get_db), user: Usuario = Depends(requer_admin)):
    try:
        lote = await S.montar_lote(db, body.contato_ids, user.email, R.agora_brasilia())
    except ValueError as e:
        _erro(e)
    return {'id': lote.id, 'status': lote.status}


@router.get('/lotes/{lote_id}/previa')
async def previa(lote_id: int, db: AsyncSession = Depends(get_db), user: Usuario = Depends(requer_admin)):
    """O texto exato que cada pessoa do lote vai receber. A tela mostra isto antes de aprovar."""
    if await db.get(AbordagemLote, lote_id) is None:
        raise HTTPException(404, 'lote nao encontrado')
    res = await db.execute(select(AbordagemContato).where(AbordagemContato.lote_id == lote_id)
                           .order_by(AbordagemContato.id))
    return {'itens': [{'id': c.id, 'nome': c.nome, 'telefone': c.telefone,
                       'texto': M.texto_primeiro_contato(c.nome, c.origem_dado)} for c in res.scalars().all()]}


@router.post('/lotes/{lote_id}/aprovar')
async def aprovar(lote_id: int, db: AsyncSession = Depends(get_db), user: Usuario = Depends(requer_admin)):
    try:
        lote = await S.aprovar_lote(db, lote_id, user.email, R.agora_brasilia())
    except ValueError as e:
        _erro(e)
    return {'id': lote.id, 'status': lote.status, 'aprovado_por': lote.aprovado_por}


@router.post('/parar')
async def parar(body: MotivoIn, db: AsyncSession = Depends(get_db), user: Usuario = Depends(requer_admin)):
    await S.parar(db, body.motivo, R.agora_brasilia())
    return {'ok': True}


@router.post('/retomar')
async def retomar(db: AsyncSession = Depends(get_db), user: Usuario = Depends(requer_admin)):
    await S.retomar(db, R.agora_brasilia())
    return {'ok': True}


@router.post('/disparar')
async def disparar(db: AsyncSession = Depends(get_db), user: Usuario = Depends(requer_admin)):
    """Uma passada manual. Sem as três travas abertas, não envia nada e diz qual trava barrou."""
    return await S.rodar_agora(db)


@router.post('/saidas')
async def registrar_saida(body: SaidaIn, db: AsyncSession = Depends(get_db),
                          user: Usuario = Depends(usuario_atual)):
    tel = B.telefone_valido(body.telefone)
    if not tel:
        raise HTTPException(400, 'telefone precisa ter DDI 55, DDD e numero')
    novo = await B.bloquear(db, tel, body.motivo, 'manual', R.agora_brasilia())
    await db.commit()
    return {'bloqueado': True, 'novo': novo}


@router.get('/bloqueios')
async def bloqueios(db: AsyncSession = Depends(get_db), user: Usuario = Depends(requer_admin)):
    res = await db.execute(select(AbordagemBloqueio).order_by(AbordagemBloqueio.id.desc()).limit(500))
    return {'itens': [{'telefone': b.telefone, 'origem': b.origem, 'motivo': b.motivo,
                       'criado_em': b.criado_em.isoformat()} for b in res.scalars().all()]}
