# -*- coding: utf-8 -*-
"""API do Mapa de Direitos: possibilidades dos dossiês que a pessoa pode ver, e o que veio do outro sócio.

Para o outro sócio só vai um resumo congelado, e só com a autorização do cliente registrada."""
import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import nucleos as N
from ..database import Usuario, get_db
from ..deps import usuario_atual
from ..dossie import direitos as DR
from ..dossie import servico as SV
from ..dossie.modelo import Dossie, Possibilidade

router = APIRouter(prefix='/api/mapa-direitos', tags=['mapa-direitos'])


class Decisao(BaseModel):
    acao: str                       # confirmar | descartar | reabrir
    motivo: str = Field('', max_length=500)


class AutorizacaoCliente(BaseModel):
    autorizou: bool
    como: str = Field(min_length=5, max_length=300)


class Envio(BaseModel):
    fatos: list[int]
    observacao: str = Field('', max_length=500)


class Resposta(BaseModel):
    aceitar: bool
    motivo: str = Field('', max_length=500)


def _dict(p, d, fatos=()):
    return {'id': p.id, 'dossie_id': d.id, 'cliente_nome': d.cliente_nome, 'demonstracao': bool(d.demonstracao),
            'chave': p.chave, 'titulo': DR.titulo(p.chave), 'verificar': DR.verificar(p.chave), 'area': p.area,
            'area_nome': N.nucleo(p.area).rotulo, 'socio_nome': N.SOCIOS[p.socio]['tratamento'],
            'outro_socio': p.socio != N.socio_da_area(d.area), 'status': p.status, 'motivo': p.motivo,
            'cliente_autorizou': p.cliente_autorizou, 'cliente_autorizou_como': p.cliente_autorizou_como,
            'fatos': [f for f in fatos if f['id'] in SV.lista(p.fatos)], 'decidido_por': p.decidido_por,
            'atualizado_em': SV.iso(p.atualizado_em)}


def _recebida(p):
    """O que o outro sócio vê: só o resumo congelado."""
    return {'id': p.id, 'titulo': DR.titulo(p.chave), 'verificar': DR.verificar(p.chave), 'area': p.area,
            'area_nome': N.nucleo(p.area).rotulo, 'status': p.status, 'motivo': p.motivo,
            'resumo': json.loads(p.resumo or '{}'), 'atualizado_em': SV.iso(p.atualizado_em)}


async def _minha(db, poss_id, user):
    p = await db.get(Possibilidade, poss_id)
    if p is None:
        raise HTTPException(404, 'Possibilidade não encontrada')
    return p, await SV.abrir(db, p.dossie_id, user)


async def _devolver(db, p, d, user, acao):
    p.decidido_por, p.atualizado_em = (user.email or '').lower(), datetime.utcnow()
    SV.anotar(db, d.id, user, acao, DR.titulo(p.chave))
    await db.commit()
    return _dict(p, d, await SV.fatos(db, d.id))


@router.get('')
async def listar(dossie_id: int | None = None, user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    q = select(Possibilidade, Dossie).join(Dossie, Dossie.id == Possibilidade.dossie_id).where(SV.filtro_de_acesso(user))
    if dossie_id:
        q = q.where(Dossie.id == dossie_id)
    linhas = (await db.execute(q.order_by(Dossie.id.desc(), Possibilidade.id).limit(500))).all()
    fatos = {i: await SV.fatos(db, i) for i in {d.id for _, d in linhas}}
    recebidas, socio = [], SV.socio_do_usuario(user)
    if socio and not dossie_id:
        r = await db.execute(select(Possibilidade).where(
            Possibilidade.socio == socio, Possibilidade.status.in_(('encaminhada', 'aceita', 'recusada')))
            .order_by(Possibilidade.atualizado_em.desc()).limit(200))
        recebidas = [_recebida(p) for p in r.scalars()]
    return {'possibilidades': [_dict(p, d, fatos[d.id]) for p, d in linhas], 'recebidas': recebidas}


@router.post('/{poss_id}/decidir')
async def decidir(poss_id: int, corpo: Decisao, user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    p, d = await _minha(db, poss_id, user)
    SV.exigir_socio(d, user)
    if corpo.acao == 'reabrir' and p.status in ('confirmada', 'descartada'):
        p.status, p.motivo = 'sugerida', ''
        titulo = DR.titulo(p.chave)
        await SV.recalcular(db, d.id)                 # se os fatos mudaram, a possibilidade pode deixar de existir
        SV.anotar(db, d.id, user, 'reabriu possibilidade', titulo)
        await db.commit()
        return {'ok': True}
    if corpo.acao not in ('confirmar', 'descartar'):
        raise HTTPException(400, 'Decisão desconhecida ou fora de hora')
    if p.status != 'sugerida':
        raise HTTPException(409, 'Esta possibilidade já foi decidida')
    if corpo.acao == 'descartar' and not corpo.motivo.strip():
        raise HTTPException(400, 'Escreva o motivo')
    p.status = 'confirmada' if corpo.acao == 'confirmar' else 'descartada'
    p.motivo = corpo.motivo.strip()
    return await _devolver(db, p, d, user, '%s possibilidade' % ('confirmou' if corpo.acao == 'confirmar' else 'descartou'))


@router.post('/{poss_id}/autorizacao')
async def autorizacao(poss_id: int, corpo: AutorizacaoCliente, user: Usuario = Depends(usuario_atual),
                      db: AsyncSession = Depends(get_db)):
    """Registra se o cliente deixa compartilhar este assunto com o outro sócio."""
    p, d = await _minha(db, poss_id, user)
    if p.status != 'confirmada' or p.socio == N.socio_da_area(d.area):
        raise HTTPException(409, 'Só para possibilidade confirmada da área do outro sócio')
    p.cliente_autorizou, p.cliente_autorizou_como, p.cliente_autorizou_em = (corpo.autorizou, corpo.como.strip(),
                                                                          datetime.utcnow())
    return await _devolver(db, p, d, user, 'registrou que o cliente %s compartilhar'
                           % ('autorizou' if corpo.autorizou else 'não autorizou'))


@router.post('/{poss_id}/encaminhar')
async def encaminhar(poss_id: int, corpo: Envio, user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    p, d = await _minha(db, poss_id, user)
    SV.exigir_socio(d, user)
    if p.status != 'confirmada' or p.socio == N.socio_da_area(d.area):
        raise HTTPException(409, 'Só para possibilidade confirmada da área do outro sócio')
    if d.situacao != 'ativo' or p.cliente_autorizou is not True:
        raise HTTPException(409, 'Falta a autorização do cliente para compartilhar')
    if not corpo.fatos or set(corpo.fatos) - set(SV.lista(p.fatos)):
        raise HTTPException(400, 'Escolha ao menos um dos fatos desta possibilidade')
    escolhidos = [f for f in await SV.fatos(db, d.id, 'confirmado') if f['id'] in corpo.fatos]
    if len(escolhidos) != len(set(corpo.fatos)):
        raise HTTPException(409, 'Um dos fatos deixou de estar confirmado. Reabra a possibilidade')
    p.resumo = json.dumps({
        'cliente_nome': d.cliente_nome, 'cliente_telefone': d.cliente_telefone, 'demonstracao': bool(d.demonstracao),
        'de': N.SOCIOS[N.socio_da_area(d.area)]['tratamento'], 'observacao': corpo.observacao.strip(),
        'autorizacao': p.cliente_autorizou_como,
        'fatos': [{'data': f['data_texto'], 'descricao': f['descricao'], 'com_prova': f['com_prova']} for f in escolhidos],
    }, ensure_ascii=False)
    p.status = 'encaminhada'
    return await _devolver(db, p, d, user, 'encaminhou para %s' % N.SOCIOS[p.socio]['tratamento'])


@router.post('/recebidas/{poss_id}/responder')
async def responder(poss_id: int, corpo: Resposta, user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    p = await db.get(Possibilidade, poss_id)
    if p is None or p.status not in ('encaminhada', 'aceita', 'recusada') or p.socio != SV.socio_do_usuario(user):
        raise HTTPException(404, 'Encaminhamento não encontrado')
    if p.status != 'encaminhada':
        raise HTTPException(409, 'Este encaminhamento já foi respondido')
    if not corpo.aceitar and not corpo.motivo.strip():
        raise HTTPException(400, 'Escreva o motivo')
    p.status, p.motivo = 'aceita' if corpo.aceitar else 'recusada', corpo.motivo.strip()
    p.decidido_por, p.atualizado_em = (user.email or '').lower(), datetime.utcnow()
    SV.anotar(db, p.dossie_id, user, 'aceitou o encaminhamento' if corpo.aceitar else 'recusou o encaminhamento',
              DR.titulo(p.chave))
    if corpo.aceitar:
        # tarefa privada, sem o conteúdo do caso no texto
        from . import tarefas as TK
        r = json.loads(p.resumo or '{}')
        await db.commit()
        try:
            await run_in_threadpool(TK.criar, TK.TarefaIn(
                tipo='ACOMPANHAMENTO', titulo='%sAnalisar encaminhamento do Mapa de Direitos nº %d'
                % ('[DEMONSTRAÇÃO] ' if r.get('demonstracao') else '', p.id),
                descricao='Abra Mapa de Direitos, Recebidos, nº %d.' % p.id, privada=True), user)
        except Exception as e:
            print('[mapa-direitos] tarefa do encaminhamento %s nao gravada: %s' % (p.id, type(e).__name__), flush=True)
            return {**_recebida(p), 'tarefa': False}
        return {**_recebida(p), 'tarefa': True}
    await db.commit()
    return _recebida(p)
