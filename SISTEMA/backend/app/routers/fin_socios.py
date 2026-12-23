# -*- coding: utf-8 -*-
"""FINANCEIRO POR SÓCIO (ESCOPO D4). Só a Dra. Elaine e o Dr. Daniel acessam, em todas as rotas.

  GET  /api/fin-socios/eu                      quem está logado, e a situação de cada conta Asaas
  GET  /api/fin-socios/resumo                  visão separada por sócio e somada
  GET  /api/fin-socios/lista?situacao=         cobranças que compõem um número do resumo
  GET  /api/fin-socios/regua?status=           avisos da régua (da própria conta)
  POST /api/fin-socios/regua/gerar             monta os avisos de hoje (não envia nada)
  POST /api/fin-socios/regua/decidir           {ids, acao: aprovar|recusar}; aprovar confere o status na hora
  GET  /api/fin-socios/nao-cobrar              lista de não cobrar
  POST /api/fin-socios/nao-cobrar              {customer_id, nome, motivo}
  DELETE /api/fin-socios/nao-cobrar/{id}
  GET  /api/fin-socios/rascunhos               cobranças propostas
  POST /api/fin-socios/rascunhos               {area, cliente_nome, cpf_cnpj, valor, vencimento, descricao}: só rascunho
  POST /api/fin-socios/rascunhos/{id}/aprovar  decisão humana
  POST /api/fin-socios/rascunhos/{id}/emitir   cria a cobrança na conta da área (exige aprovação)

A conta do Asaas nunca vem da tela: sai da área (fin_socios_motor.contas).
"""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..deps import requer_financeiro
from ..fin_socios_motor import contas as C
from ..fin_socios_motor import servico as S
from ..fin_socios_motor import contrato as FC

router = APIRouter(prefix='/api/fin-socios', tags=['financeiro-socios'])

_SO_SOCIOS = 'Financeiro por sócio é só para a Dra. Elaine e o Dr. Daniel'


async def _sessao(user=Depends(requer_financeiro)):
    """(socio, usuario). Quem não é um dos dois sócios recebe 403, mesmo sendo admin."""
    socio = C.socio_do_usuario(user.id)
    if not socio:
        raise HTTPException(403, _SO_SOCIOS)
    return socio, user


def _erro(e):
    if isinstance(e, LookupError):
        return HTTPException(404, str(e) or 'não encontrado')
    if isinstance(e, PermissionError):
        return HTTPException(403, str(e))
    return HTTPException(422, str(e))


class DecisaoRegua(BaseModel):
    ids: List[int]
    acao: str


class NaoCobrarIn(BaseModel):
    customer_id: str
    nome: Optional[str] = ''
    motivo: Optional[str] = ''


class RascunhoIn(BaseModel):
    area: str
    cliente_nome: str
    cpf_cnpj: str
    valor: float
    vencimento: str
    descricao: Optional[str] = ''


@router.get('/eu')
async def eu(sessao=Depends(_sessao)):
    socio, user = sessao
    return {'socio': socio, 'nome': user.nome, 'contas': C.estado_das_contas()}


@router.get('/resumo')
async def resumo(sessao=Depends(_sessao)):
    return await S.resumo()


@router.get('/lista')
async def lista(situacao: str, conta: Optional[str] = None, sessao=Depends(_sessao)):
    """Lista que compõe um número do resumo. `conta` pode ser qualquer um dos dois sócios: os dois veem os dois."""
    socio, _ = sessao
    conta = conta or socio
    if conta not in C.SOCIOS:
        raise HTTPException(422, 'conta desconhecida')
    try:
        return {'conta': conta, 'itens': await S.lista_cobrancas(conta, situacao)}
    except ValueError as e:
        raise _erro(e)


@router.get('/regua')
async def regua(status: Optional[str] = None, sessao=Depends(_sessao), db: AsyncSession = Depends(get_db)):
    socio, _ = sessao
    return {'itens': await S.listar_regua(db, socio, status)}


@router.post('/regua/gerar')
async def regua_gerar(sessao=Depends(_sessao), db: AsyncSession = Depends(get_db)):
    socio, _ = sessao
    return await S.gerar_lote(db, socio)


@router.post('/regua/decidir')
async def regua_decidir(corpo: DecisaoRegua, sessao=Depends(_sessao), db: AsyncSession = Depends(get_db)):
    socio, user = sessao
    try:
        return await S.decidir_itens(db, socio, corpo.ids, corpo.acao, user.nome)
    except ValueError as e:
        raise _erro(e)


@router.get('/nao-cobrar')
async def nao_cobrar(sessao=Depends(_sessao), db: AsyncSession = Depends(get_db)):
    socio, _ = sessao
    return {'itens': await S.listar_nao_cobrar(db, socio)}


@router.post('/nao-cobrar')
async def nao_cobrar_incluir(corpo: NaoCobrarIn, sessao=Depends(_sessao), db: AsyncSession = Depends(get_db)):
    socio, _ = sessao
    try:
        n, criado = await S.incluir_nao_cobrar(db, socio, corpo.customer_id, corpo.nome, corpo.motivo)
    except ValueError as e:
        raise _erro(e)
    return {'id': n.id, 'criado': criado}


@router.delete('/nao-cobrar/{nid}')
async def nao_cobrar_remover(nid: int, sessao=Depends(_sessao), db: AsyncSession = Depends(get_db)):
    socio, _ = sessao
    if not await S.remover_nao_cobrar(db, socio, nid):
        raise HTTPException(404, 'não encontrado nesta conta')
    return {'ok': True}


@router.get('/rascunhos')
async def rascunhos(sessao=Depends(_sessao), db: AsyncSession = Depends(get_db)):
    socio, _ = sessao
    return {'itens': await S.listar_rascunhos(db, socio)}


@router.post('/rascunhos')
async def rascunho_criar(corpo: RascunhoIn, sessao=Depends(_sessao), db: AsyncSession = Depends(get_db)):
    socio, _ = sessao
    try:
        if C.conta_da_area(corpo.area) != socio:
            raise PermissionError('essa área é da conta do outro sócio')
        r, criado = await S.abrir_rascunho(db, corpo.area, corpo.model_dump())
    except (ValueError, PermissionError) as e:
        raise _erro(e)
    return {'id': r.id, 'criado': criado, 'status': r.status}


@router.post('/rascunhos/{rid}/aprovar')
async def rascunho_aprovar(rid: int, sessao=Depends(_sessao), db: AsyncSession = Depends(get_db)):
    socio, user = sessao
    try:
        r = await S.aprovar_rascunho(db, socio, rid, user.nome)
    except LookupError as e:
        raise _erro(e)
    return S.rascunho_dict(r)


@router.post('/rascunhos/{rid}/emitir')
async def rascunho_emitir(rid: int, sessao=Depends(_sessao), db: AsyncSession = Depends(get_db)):
    socio, user = sessao
    try:
        r = await S.emitir_rascunho(db, socio, rid, user.nome)
    except (LookupError, ValueError, PermissionError) as e:
        raise _erro(e)
    return S.rascunho_dict(r)


class FichaContratoIn(BaseModel):
    cpf_cnpj: str
    vencimento: str            # DD/MM/AAAA ou AAAA-MM-DD
    descricao: str = ''


async def _contrato_do_socio(db, conversa_id, socio):
    """(conversa, área) se o card é de uma área deste sócio; senão 404 ou 403."""
    from ..whatsapp.models import Conversa
    from ..whatsapp import areas as AREAS
    from .. import nucleos as N
    conv = await db.get(Conversa, conversa_id)
    if conv is None:
        raise HTTPException(404, 'Conversa não encontrada')
    area = AREAS.area_da_tag(conv.tag) or (conv.produto if N.nucleo(conv.produto) else '') or ''
    if not area or N.socio_da_area(area) != socio:
        raise HTTPException(403, 'Esse contrato é da conta do outro sócio ou a área não está definida')
    return conv, area


@router.put('/contratos/{conversa_id}/ficha')
async def contrato_ficha(conversa_id: int, corpo: FichaContratoIn, sessao=Depends(_sessao),
                         db: AsyncSession = Depends(get_db)):
    """Dados de cobrança do contrato (CPF/CNPJ, vencimento) que o card não tem. Só o sócio preenche."""
    socio, user = sessao
    await _contrato_do_socio(db, conversa_id, socio)
    try:
        ficha = await FC.gravar_ficha(db, conversa_id, corpo.cpf_cnpj, corpo.vencimento, corpo.descricao, user.nome)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {'conversa_id': ficha.conversa_id, 'cpf_cnpj': ficha.cpf_cnpj, 'vencimento': ficha.vencimento}


@router.post('/regua/enviar')
async def regua_enviar(sessao=Depends(_sessao), db: AsyncSession = Depends(get_db)):
    """Envia pelo WhatsApp do sócio os avisos já aprovados. Só com FIN_REGUA_WHATSAPP_ON ligado no .env."""
    socio, user = sessao
    return await S.enviar_avisos_aprovados(db, socio, user.nome)


@router.post('/contratos/{conversa_id}/gerar-rascunho')
async def contrato_gerar_rascunho(conversa_id: int, sessao=Depends(_sessao), db: AsyncSession = Depends(get_db)):
    """Gera o rascunho de cobrança de um contrato já assinado, quando a ficha ficou completa depois do card
    entrar em Assinado. Só o sócio da área do card gera (a cobrança cai na conta dele)."""
    socio, user = sessao
    conv, area = await _contrato_do_socio(db, conversa_id, socio)
    res = await FC.gatilho_assinado(db, conv, area)
    return res
