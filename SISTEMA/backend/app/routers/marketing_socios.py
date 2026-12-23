# -*- coding: utf-8 -*-
"""Rotas do marketing por socio (tela /marketing). Regra de acesso:
  - dinheiro (painel com gasto, propor pausa ou verba, listar propostas): requer_financeiro (socio ou quem tem financeiro)
  - executar na Meta, aprovar conteudo, mandar para a fila e publicar: requer_admin (socio, com confirmacao na tela)
  - conteudo e fila de rascunho, roteiro, revisao e metricas: qualquer login
"""
import asyncio

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from .. import nucleos as N
from ..database import Usuario, get_db
from ..deps import requer_admin, requer_financeiro, usuario_atual
from ..marketing import midias as MD
from ..marketing import servico as S
from ..marketing import tecnicas as T

router = APIRouter(prefix='/api/marketing-socios', tags=['marketing-socios'])
_tarefas = set()         # segura a publicacao em andamento: sem referencia, o asyncio pode descartar


class AcaoIn(BaseModel):
    socio: str
    tipo: str = Field(max_length=20)
    campanha_id: str = Field(max_length=60)
    campanha_nome: str = Field(default='', max_length=200)
    valor_atual: float | None = None
    valor_novo: float | None = None
    justificativa: str = Field(default='', max_length=1000)


class ConteudoIn(BaseModel):
    socio: str
    titulo: str = Field(max_length=200)
    formato: str = Field(max_length=20)
    canal: str = Field(max_length=20)
    data_prevista: str = Field(default='', max_length=10)
    briefing: str = Field(default='', max_length=4000)
    area: str = Field(default='', max_length=20)
    tecnica: str = Field(default='', max_length=30)


class SemanaIn(BaseModel):
    socio: str
    area: str = Field(max_length=20)
    inicio: str = Field(max_length=10)
    quantidade: int = 5
    canal: str = Field(default='instagram', max_length=20)


class EdicaoIn(BaseModel):
    roteiro: str | None = Field(default=None, max_length=20000)
    legenda: str | None = Field(default=None, max_length=6000)
    data_prevista: str | None = Field(default=None, max_length=10)
    hora: str | None = Field(default=None, max_length=5)


class BriefingIn(BaseModel):
    briefing: str = Field(default='', max_length=4000)


class MotivoIn(BaseModel):
    motivo: str = Field(default='', max_length=500)


class MetricasIn(BaseModel):
    horario_publicacao: str = Field(default='', max_length=5)
    alcance: int | None = None
    curtidas: int | None = None
    comentarios: int | None = None
    salvamentos: int | None = None


def _erro(e: Exception):
    if isinstance(e, LookupError):
        raise HTTPException(404, str(e))
    if isinstance(e, PermissionError):
        raise HTTPException(403, str(e))
    raise HTTPException(400, str(e))


def _quem(user: Usuario) -> str:
    return user.email


# ------------------------------------------------------------------ painel e acoes (dinheiro)
@router.get('/socios')
async def socios(user: Usuario = Depends(usuario_atual)):
    return [{'chave': k, 'tratamento': v['tratamento'],
             'areas': [N.NUCLEOS[c].rotulo for c in N.areas_do_socio(k)],
             'nucleos': [{'chave': c, 'rotulo': N.NUCLEOS[c].rotulo} for c in N.areas_do_socio(k) if N.ligado(c)]} for k, v in N.SOCIOS.items()]


@router.get('/painel')
async def painel(socio: str, dias: int = 7, db: AsyncSession = Depends(get_db),
                 user: Usuario = Depends(requer_financeiro)):
    try:
        return await S.painel(db, socio, dias)
    except ValueError as e:
        _erro(e)


@router.get('/painel/leads')
async def leads(socio: str, dias: int = 7, situacao: str = 'todos', origem: str = '',
                db: AsyncSession = Depends(get_db), user: Usuario = Depends(requer_financeiro)):
    try:
        return await S.leads(db, socio, dias, situacao, origem)
    except ValueError as e:
        _erro(e)


@router.get('/anuncios')
async def anuncios(socio: str, dias: int = 30, db: AsyncSession = Depends(get_db),
                   user: Usuario = Depends(requer_financeiro)):
    try:
        return await S.anuncios(db, socio, dias)
    except ValueError as e:
        _erro(e)


@router.get('/fechamento')
async def fechamento(socio: str, db: AsyncSession = Depends(get_db), user: Usuario = Depends(requer_financeiro)):
    try:
        return await S.fechamento(db, socio)
    except ValueError as e:
        _erro(e)


@router.get('/acoes')
async def acoes(socio: str = '', status: str = '', db: AsyncSession = Depends(get_db),
                user: Usuario = Depends(requer_financeiro)):
    try:
        return await S.listar_acoes(db, socio or None, status or None)
    except ValueError as e:
        _erro(e)


@router.post('/acoes')
async def propor(corpo: AcaoIn, db: AsyncSession = Depends(get_db), user: Usuario = Depends(requer_financeiro)):
    """Propoe. Nao mexe na Meta: fica pendente ate um socio confirmar."""
    try:
        a = await S.propor_acao(db, corpo.socio, corpo.tipo, corpo.campanha_id, corpo.campanha_nome,
                                corpo.valor_novo, corpo.valor_atual, corpo.justificativa, _quem(user))
    except ValueError as e:
        _erro(e)
    return S.acao_dict(a)


@router.post('/acoes/{acao_id}/confirmar')
async def confirmar(acao_id: int, db: AsyncSession = Depends(get_db), user: Usuario = Depends(requer_admin)):
    try:
        return S.acao_dict(await S.confirmar_acao(db, acao_id, _quem(user)))
    except (ValueError, LookupError) as e:
        _erro(e)


@router.post('/acoes/{acao_id}/cancelar')
async def cancelar(acao_id: int, db: AsyncSession = Depends(get_db), user: Usuario = Depends(requer_financeiro)):
    try:
        return S.acao_dict(await S.cancelar_acao(db, acao_id, _quem(user)))
    except (ValueError, LookupError) as e:
        _erro(e)


# ------------------------------------------------------------------ conteudo (operacional)
@router.get('/conteudos')
async def conteudos(socio: str, db: AsyncSession = Depends(get_db), user: Usuario = Depends(usuario_atual)):
    try:
        return await S.calendario(db, socio)
    except ValueError as e:
        _erro(e)


@router.post('/conteudos')
async def criar(corpo: ConteudoIn, db: AsyncSession = Depends(get_db), user: Usuario = Depends(usuario_atual)):
    try:
        c = await S.criar_conteudo(db, corpo.model_dump(), _quem(user))
    except ValueError as e:
        _erro(e)
    return S.conteudo_dict(c)


@router.get('/tecnicas')
async def tecnicas(socio: str, user: Usuario = Depends(usuario_atual)):
    if socio not in N.SOCIOS:
        raise HTTPException(400, 'Socio desconhecido.')
    return {'tecnicas': T.catalogo(), 'areas': [{'chave': c, 'rotulo': N.NUCLEOS[c].rotulo, 'linhas': T.matriz(c)}
                                                for c in N.areas_do_socio(socio) if N.ligado(c)]}


@router.post('/semana')
async def semana(corpo: SemanaIn, db: AsyncSession = Depends(get_db), user: Usuario = Depends(usuario_atual)):
    try:
        return await S.criar_semana(db, corpo.socio, corpo.area, corpo.inicio, corpo.quantidade, corpo.canal, _quem(user))
    except ValueError as e:
        _erro(e)


@router.put('/conteudos/{cid}')
async def editar(cid: int, corpo: EdicaoIn, db: AsyncSession = Depends(get_db), user: Usuario = Depends(usuario_atual)):
    try:
        return await S.editar_conteudo(db, cid, corpo.model_dump(), user.papel == 'admin')
    except (ValueError, LookupError, PermissionError) as e:
        _erro(e)


@router.post('/conteudos/{cid}/midia')
async def midia(cid: int, arquivo: UploadFile = File(...), db: AsyncSession = Depends(get_db),
                user: Usuario = Depends(usuario_atual)):
    dados = await arquivo.read(MD.MAX_VIDEO + 1)
    try:
        return await S.anexar_midia(db, cid, dados, user.papel == 'admin')
    except (ValueError, LookupError, PermissionError) as e:
        _erro(e)


@router.delete('/conteudos/{cid}/midias')
async def limpar_midias(cid: int, db: AsyncSession = Depends(get_db), user: Usuario = Depends(usuario_atual)):
    try:
        return await S.limpar_midias(db, cid, user.papel == 'admin')
    except (ValueError, LookupError, PermissionError) as e:
        _erro(e)


@router.post('/conteudos/{cid}/artes')
async def artes(cid: int, db: AsyncSession = Depends(get_db), user: Usuario = Depends(usuario_atual)):
    try:
        return await S.gerar_artes(db, cid, user.papel == 'admin')
    except (ValueError, LookupError, PermissionError) as e:
        _erro(e)


@router.post('/conteudos/{cid}/roteiro')
async def roteiro(cid: int, corpo: BriefingIn, db: AsyncSession = Depends(get_db),
                  user: Usuario = Depends(usuario_atual)):
    try:
        return await S.gerar_roteiro(db, cid, corpo.briefing, _quem(user))
    except (ValueError, LookupError) as e:
        _erro(e)


@router.post('/conteudos/{cid}/revisar')
async def revisar(cid: int, db: AsyncSession = Depends(get_db), user: Usuario = Depends(usuario_atual)):
    try:
        return await S.revisar(db, cid)
    except (ValueError, LookupError) as e:
        _erro(e)


@router.post('/conteudos/{cid}/enviar-aprovacao')
async def enviar_aprovacao(cid: int, db: AsyncSession = Depends(get_db), user: Usuario = Depends(usuario_atual)):
    try:
        return await S.enviar_revisao(db, cid, _quem(user))
    except (ValueError, LookupError) as e:
        _erro(e)


@router.post('/conteudos/{cid}/aprovar')
async def aprovar(cid: int, db: AsyncSession = Depends(get_db), user: Usuario = Depends(requer_admin)):
    try:
        return await S.aprovar(db, cid, _quem(user))
    except (ValueError, LookupError) as e:
        _erro(e)


@router.post('/conteudos/{cid}/reprovar')
async def reprovar(cid: int, corpo: MotivoIn, db: AsyncSession = Depends(get_db),
                   user: Usuario = Depends(requer_admin)):
    try:
        return await S.reprovar(db, cid, corpo.motivo, _quem(user))
    except (ValueError, LookupError) as e:
        _erro(e)


@router.post('/conteudos/{cid}/fila')
async def para_fila(cid: int, db: AsyncSession = Depends(get_db), user: Usuario = Depends(requer_admin)):
    try:
        return await S.enfileirar(db, cid, _quem(user))
    except (ValueError, LookupError) as e:
        _erro(e)


# ------------------------------------------------------------------ fila e horarios
@router.get('/fila')
async def listar_fila(socio: str = '', db: AsyncSession = Depends(get_db), user: Usuario = Depends(usuario_atual)):
    try:
        return await S.fila(db, socio or None)
    except ValueError as e:
        _erro(e)


@router.post('/fila/{pub_id}/publicar')
async def publicar(pub_id: int, db: AsyncSession = Depends(get_db), user: Usuario = Depends(requer_admin)):
    """Responde na hora com 'publicando'; o resultado real aparece na fila. Sem conta: 409 com o motivo."""
    try:
        p = await S.reservar_publicacao(db, pub_id)
    except (ValueError, LookupError) as e:
        _erro(e)
    if p['status'] != 'publicando':
        raise HTTPException(409, p['mensagem'])
    tarefa = asyncio.create_task(S.executar_publicacao(pub_id))
    _tarefas.add(tarefa)
    tarefa.add_done_callback(_tarefas.discard)
    return p


@router.post('/fila/{pub_id}/metricas')
async def metricas(pub_id: int, corpo: MetricasIn, db: AsyncSession = Depends(get_db),
                   user: Usuario = Depends(usuario_atual)):
    try:
        return await S.registrar_metricas(db, pub_id, corpo.model_dump())
    except (ValueError, LookupError) as e:
        _erro(e)


@router.get('/horarios')
async def horarios(socio: str, canal: str, db: AsyncSession = Depends(get_db),
                   user: Usuario = Depends(usuario_atual)):
    try:
        return await S.horarios(db, socio, canal)
    except ValueError as e:
        _erro(e)
