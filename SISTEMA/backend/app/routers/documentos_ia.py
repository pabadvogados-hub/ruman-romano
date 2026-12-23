# -*- coding: utf-8 -*-
"""API dos documentos do cliente (C5). Login para receber, listar e baixar; so admin cria a pasta de contratacao.

Nada aqui envia mensagem ao cliente nem chama o Drive. Os originais sao sempre guardados e nunca apagados.
"""
import json
import re
import shutil
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import nucleos as N
from ..database import Usuario, get_db
from ..deps import requer_admin, usuario_atual
from ..documentos import checklist as CK
from ..documentos import limites as LM
from ..documentos import pasta as PS
from ..documentos import servico as SV
from ..documentos.modelo import LoteDocumentos

router = APIRouter(prefix='/api/documentos-ia', tags=['documentos-ia'])
MAX_ARQUIVOS = 60
MAX_ARQUIVO_BYTES = 40 * 1024 * 1024


def _seguro(nome):
    base = Path(nome or 'arquivo').name
    return re.sub(r'[^\w.\- ]', '_', base)[:120] or 'arquivo'


def _area_valida(area):
    n = N.nucleo(area)
    if n is None:
        raise HTTPException(404, 'Area desconhecida')
    return n


def _lido(lote):
    try:
        return json.loads(lote.resultado or '{}')
    except ValueError:
        return {}


def _resumo_lote(lote, res):
    return {'id': lote.id, 'area': lote.area, 'socio': lote.socio, 'cliente_nome': lote.cliente_nome,
            'tribunal': lote.tribunal, 'status': lote.status, 'pasta_cliente': res.get('pasta_cliente', ''),
            'criado_em': lote.criado_em.isoformat() if lote.criado_em else None,
            'resumo': res.get('resumo', ''), 'faltando': res.get('faltando', []),
            'avisos': res.get('avisos', []), 'itens': res.get('itens', []),
            'recusados': res.get('recusados', []), 'checklist': res.get('checklist', [])}


@router.get('/checklist/{area}')
async def ver_checklist(area: str, user: Usuario = Depends(usuario_atual)):
    _area_valida(area)
    return {'area': area, 'itens': CK.checklist(area)}


@router.get('/limites')
async def ver_limites(user: Usuario = Depends(usuario_atual)):
    return {'tribunais': [LM.info(t) for t in LM.TABELA]}


@router.post('/lotes', status_code=201)
async def criar_lote(area: str = Form(...), cliente_nome: str = Form(''), tribunal: str = Form(''),
                     arquivos: list[UploadFile] = File(...),
                     user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    _area_valida(area)
    if not N.ligado(area):
        raise HTTPException(409, 'Area desligada')
    if not arquivos or len(arquivos) > MAX_ARQUIVOS:
        raise HTTPException(400, 'Envie de 1 a %d arquivos' % MAX_ARQUIVOS)
    lidos = []
    for f in arquivos:
        dados = await f.read()
        if len(dados) > MAX_ARQUIVO_BYTES:
            raise HTTPException(413, 'Arquivo acima de 40 MB: %s' % _seguro(f.filename))
        lidos.append((f.filename or 'arquivo', dados))

    res, conteudo = SV.processar(lidos, area, tribunal, cliente_nome)
    lote = LoteDocumentos(area=area, socio=N.socio_da_area(area), cliente_nome=(cliente_nome or '')[:200],
                          tribunal=(tribunal or '').upper()[:20], status='pronto',
                          criado_por=(user.email or '')[:200])
    db.add(lote)
    await db.flush()

    pasta_lote = PS.raiz_local() / 'lotes' / str(lote.id)
    (pasta_lote / 'originais').mkdir(parents=True, exist_ok=True)
    (pasta_lote / 'gerados').mkdir(parents=True, exist_ok=True)
    for i, (nome, dados) in enumerate(lidos, start=1):
        (pasta_lote / 'originais' / ('%03d_%s' % (i, _seguro(nome)))).write_bytes(dados)
    for nome, dados in conteudo:
        (pasta_lote / 'gerados' / _seguro(nome)).write_bytes(dados)

    lote.pasta = str(pasta_lote)
    lote.resultado = json.dumps(res, ensure_ascii=False)
    await db.commit()
    return _resumo_lote(lote, res)


@router.get('/lotes')
async def listar_lotes(user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(LoteDocumentos).order_by(LoteDocumentos.id.desc()).limit(100))).scalars().all()
    return [_resumo_lote(l, _lido(l)) for l in rows]


@router.get('/lotes/{lote_id}')
async def ver_lote(lote_id: int, user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    lote = await db.get(LoteDocumentos, lote_id)
    if lote is None:
        raise HTTPException(404, 'Lote nao encontrado')
    return _resumo_lote(lote, _lido(lote))


@router.get('/lotes/{lote_id}/arquivo/{nome}')
async def baixar_arquivo(lote_id: int, nome: str, user: Usuario = Depends(usuario_atual),
                         db: AsyncSession = Depends(get_db)):
    lote = await db.get(LoteDocumentos, lote_id)
    if lote is None or not lote.pasta:
        raise HTTPException(404, 'Lote nao encontrado')
    conhecidos = {i['nome'] for i in _lido(lote).get('itens', [])}
    if nome not in conhecidos:
        raise HTTPException(404, 'Arquivo nao faz parte deste lote')
    caminho = Path(lote.pasta) / 'gerados' / _seguro(nome)
    if not caminho.is_file():
        raise HTTPException(404, 'Arquivo sumiu do disco')
    return FileResponse(caminho, filename=nome, media_type='application/pdf')


@router.post('/lotes/{lote_id}/contratacao')
async def abrir_contratacao(lote_id: int, admin: Usuario = Depends(requer_admin),
                            db: AsyncSession = Depends(get_db)):
    """Card entrou em Contratacao: cria a pasta do cliente e copia os PDFs gerados para ela (originais ficam)."""
    lote = await db.get(LoteDocumentos, lote_id)
    if lote is None:
        raise HTTPException(404, 'Lote nao encontrado')
    try:
        info = PS.criar(lote.socio, lote.area, lote.cliente_nome or 'SEM NOME')
    except ValueError as e:
        raise HTTPException(400, str(e))
    copiados = 0
    if lote.status != 'em_contratacao':
        destino = Path(info['caminho']) / 'DOCUMENTOS DO CLIENTE'
        for item in _lido(lote).get('itens', []):
            origem = Path(lote.pasta) / 'gerados' / _seguro(item['nome'])
            if origem.is_file():
                shutil.copy2(origem, destino / _seguro(item['nome']))
                copiados += 1
        lote.status = 'em_contratacao'
        res = _lido(lote)
        res['pasta_cliente'] = info['caminho']
        lote.resultado = json.dumps(res, ensure_ascii=False)
        await db.commit()
    return {'id': lote.id, 'status': lote.status, 'modo': info['modo'], 'caminho': info['caminho'],
            'copiados': copiados, 'aviso': info['aviso']}
