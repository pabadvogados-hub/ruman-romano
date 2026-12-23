# -*- coding: utf-8 -*-
"""API das publicacoes triadas (C1 e C2). Leitura: qualquer usuario logado. Qualquer gravacao, aviso ou agenda: admin.

Nada aqui envia mensagem ao cliente: o aviso vira rascunho na fila de aprovacao da conversa.
"""
import logging
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import Usuario, get_db
from ..deps import requer_admin, usuario_atual
from ..publicacoes import fluxo as FX
from ..publicacoes.modelo import AGUARDANDO, PublicacaoCliente

router = APIRouter(prefix='/api/publicacoes-cliente', tags=['publicacoes-cliente'])
log = logging.getLogger('publicacoes_cliente')


class Registro(BaseModel):
    processo: str
    tribunal: str
    area: str
    texto: str
    disponibilizacao: str                 # AAAA-MM-DD
    orgao: str = ''
    classe: str = ''
    cliente_nome: str = ''
    conversa_id: int | None = None
    quando: str = ''                      # data e hora da audiencia ou pericia, em texto


class Decisao(BaseModel):
    acao: str                              # aprovar | descartar | enviar_aviso
    proximo_passo: str | None = None
    aviso_cliente: str | None = None
    motivo: str = ''


def _dict(p: PublicacaoCliente) -> dict:
    return {
        'id': p.id, 'processo': p.processo, 'tribunal': p.tribunal, 'orgao': p.orgao, 'area': p.area,
        'socio': p.socio, 'cliente_nome': p.cliente_nome, 'conversa_id': p.conversa_id, 'texto': p.texto,
        'disponibilizacao': p.disponibilizacao, 'tipo': p.tipo, 'confianca': p.confianca,
        'proximo_passo': p.proximo_passo, 'peca_sugerida': p.peca_sugerida, 'termo_final': p.termo_final,
        'vencimento_interno': p.vencimento_interno, 'fundamento': p.fundamento, 'avisos': p.avisos or [],
        'aviso_cliente': p.aviso_cliente, 'status': p.status, 'decisao': p.decisao,
        'revisado_por': p.revisado_por, 'agenda_status': p.agenda_status,
        'pronto_para_protocolar': FX.pronto_para_protocolar(p),
    }


async def _pegar(db: AsyncSession, pid: int) -> PublicacaoCliente:
    p = await db.get(PublicacaoCliente, pid)
    if p is None:
        raise HTTPException(404, 'Publicacao nao encontrada')
    return p


@router.get('')
async def listar(status: str = '', area: str = '', limite: int = 200,
                 db: AsyncSession = Depends(get_db), user: Usuario = Depends(usuario_atual)):
    q = select(PublicacaoCliente).order_by(PublicacaoCliente.disponibilizacao.desc(), PublicacaoCliente.id.desc())
    if status:
        q = q.where(PublicacaoCliente.status == status)
    if area:
        q = q.where(PublicacaoCliente.area == area)
    rows = (await db.execute(q.limit(max(1, min(limite, 500))))).scalars().all()
    return [_dict(p) for p in rows]


@router.get('/resumo')
async def resumo(db: AsyncSession = Depends(get_db), user: Usuario = Depends(usuario_atual)):
    """Cada numero do painel abre a lista de mesmo filtro (status ou tipo)."""
    por_status = dict((s, n) for s, n in (await db.execute(
        select(PublicacaoCliente.status, func.count()).group_by(PublicacaoCliente.status))).all())
    por_tipo = dict((t, n) for t, n in (await db.execute(
        select(PublicacaoCliente.tipo, func.count()).group_by(PublicacaoCliente.tipo))).all())
    limite = date.today() + timedelta(days=2)
    vencendo = (await db.execute(select(func.count()).select_from(PublicacaoCliente).where(
        PublicacaoCliente.status == AGUARDANDO, PublicacaoCliente.vencimento_interno != '',
        PublicacaoCliente.vencimento_interno <= limite.isoformat()))).scalar()
    return {'por_status': por_status, 'por_tipo': por_tipo, 'vencendo_em_2_dias': vencendo}


@router.get('/{pid}')
async def detalhe(pid: int, db: AsyncSession = Depends(get_db), user: Usuario = Depends(usuario_atual)):
    return _dict(await _pegar(db, pid))


@router.post('/registrar')
async def registrar(corpo: Registro, db: AsyncSession = Depends(get_db), user: Usuario = Depends(requer_admin)):
    try:
        pub, criada = await FX.registrar(db, corpo.model_dump())
    except ValueError as e:
        raise HTTPException(422, str(e))
    await db.commit()
    return {'criada': criada, 'publicacao': _dict(pub)}


@router.post('/varredura')
async def varredura(db: AsyncSession = Depends(get_db), user: Usuario = Depends(requer_admin)):
    """Rotina diaria (idempotente): so le o estado. Lista o que vence em ate 2 dias e o que espera revisao."""
    limite = (date.today() + timedelta(days=2)).isoformat()
    rows = (await db.execute(select(PublicacaoCliente).where(
        PublicacaoCliente.status == AGUARDANDO))).scalars().all()
    vencendo = [_dict(p) for p in rows if p.vencimento_interno and p.vencimento_interno <= limite]
    return {'aguardando_revisao': len(rows), 'vencendo_em_2_dias': vencendo,
            'sem_conversa': sum(1 for p in rows if p.tipo in ('sentenca', 'ata', 'audiencia_designada', 'pericia')
                                and not p.conversa_id)}


@router.post('/{pid}/decidir')
async def decidir(pid: int, corpo: Decisao, db: AsyncSession = Depends(get_db),
                  user: Usuario = Depends(requer_admin)):
    p = await _pegar(db, pid)
    conversa = None
    if corpo.acao == 'enviar_aviso' and p.conversa_id:
        from ..whatsapp.models import Conversa
        conversa = await db.get(Conversa, p.conversa_id)
    try:
        await FX.decidir(db, p, user.email, corpo.acao, proximo_passo=corpo.proximo_passo,
                         aviso_cliente=corpo.aviso_cliente, conversa=conversa, motivo=corpo.motivo)
    except ValueError as e:
        raise HTTPException(422, str(e))
    await db.commit()
    return _dict(p)


# ---------------------------------------------------------------- agenda por botão, com aprovação (C1)
from fastapi.concurrency import run_in_threadpool  # noqa: E402
from ..publicacoes import agenda as AGD  # noqa: E402
from ..whatsapp import aprovacao as PA  # noqa: E402


class AgendaIn(BaseModel):
    tipo: str                    # prazo | audiencia
    data: str                    # AAAA-MM-DD
    hora: str = ''               # HH:MM (audiência)
    titulo: str = ''
    processo: str = ''


def _agenda_dict(a: AGD.PedidoAgenda) -> dict:
    return {'id': a.id, 'publicacao_id': a.publicacao_id, 'tipo': a.tipo, 'titulo': a.titulo, 'data': a.data,
            'hora': a.hora, 'processo': a.processo, 'status': a.status, 'pedido_por': a.pedido_por,
            'decidido_por': a.decidido_por, 'evento_ref': a.evento_ref, 'erro': a.erro}


@router.post('/{pid}/agenda', status_code=201)
async def pedir_agenda(pid: int, corpo: AgendaIn, db: AsyncSession = Depends(get_db),
                       user: Usuario = Depends(requer_admin)):
    """Botão 'Lançar na agenda'. Só cria o PEDIDO: nada vai ao Google antes da aprovação de um sócio."""
    p = await _pegar(db, pid)
    try:
        data, hora = AGD.validar(corpo.tipo, corpo.data, corpo.hora)
    except ValueError as e:
        raise HTTPException(422, str(e))
    titulo = (corpo.titulo or '').strip() or ('%s - %s' % ('Prazo' if corpo.tipo == 'prazo' else 'Audiência',
                                                          p.processo or 'processo'))
    a = AGD.PedidoAgenda(publicacao_id=p.id, tipo=corpo.tipo, titulo=titulo[:200], data=data, hora=hora,
                         processo=(corpo.processo or p.processo or '')[:60], status=AGD.PENDENTE,
                         pedido_por=(user.email or '')[:200])
    db.add(a)
    p.agenda_status = 'aguardando_aprovacao'
    await db.commit()
    return _agenda_dict(a)


@router.get('/{pid}/agenda')
async def listar_agenda(pid: int, db: AsyncSession = Depends(get_db), user: Usuario = Depends(usuario_atual)):
    await _pegar(db, pid)
    rows = (await db.execute(select(AGD.PedidoAgenda).where(
        AGD.PedidoAgenda.publicacao_id == pid).order_by(AGD.PedidoAgenda.id))).scalars().all()
    return {'itens': [_agenda_dict(a) for a in rows]}


async def _pedido(db: AsyncSession, aid: int) -> AGD.PedidoAgenda:
    a = await db.get(AGD.PedidoAgenda, aid)
    if a is None:
        raise HTTPException(404, 'Pedido de agenda nao encontrado')
    return a


@router.post('/agenda/{aid}/aprovar')
async def aprovar_agenda(aid: int, db: AsyncSession = Depends(get_db), user: Usuario = Depends(usuario_atual)):
    """Só os sócios aprovam. Aprovado cria o evento no Google Agenda; se o Google falhar, fica 'falhou'."""
    if not PA.pode_aprovar(user):
        raise HTTPException(403, 'Só os sócios aprovam lançamento na agenda')
    a = await _pedido(db, aid)
    if a.status not in (AGD.PENDENTE, AGD.FALHOU):
        raise HTTPException(409, 'Pedido já foi decidido: %s' % a.status)
    a.decidido_por = (user.email or '')[:200]
    try:
        a.evento_ref = await run_in_threadpool(AGD.criar_evento, a)
        a.status, a.erro = AGD.CRIADO, ''
    except Exception as e:
        a.status, a.erro = AGD.FALHOU, ('%s: %s' % (type(e).__name__, e))[:500]
    pub = await db.get(PublicacaoCliente, a.publicacao_id)
    if pub is not None:
        pub.agenda_status = 'criado' if a.status == AGD.CRIADO else 'falhou'
    await db.commit()
    return _agenda_dict(a)


@router.post('/agenda/{aid}/recusar')
async def recusar_agenda(aid: int, db: AsyncSession = Depends(get_db), user: Usuario = Depends(usuario_atual)):
    if not PA.pode_aprovar(user):
        raise HTTPException(403, 'Só os sócios decidem lançamento na agenda')
    a = await _pedido(db, aid)
    if a.status not in (AGD.PENDENTE, AGD.FALHOU):
        raise HTTPException(409, 'Pedido já foi decidido: %s' % a.status)
    a.status, a.decidido_por = AGD.RECUSADO, (user.email or '')[:200]
    await db.commit()
    return _agenda_dict(a)
