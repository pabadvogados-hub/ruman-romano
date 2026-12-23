# -*- coding: utf-8 -*-
"""Peças por área (C3): lista fechada, precedentes de busca real, recortes de documentos e .docx.

Toda rota exige login. Anexo e busca só são usados por quem enviou (o servidor confere o dono).
Peça e busca são guardadas no disco da pasta ESC_PECAS_DIR (padrão: SISTEMA/backend/pecas_geradas).
Gerar a peça só monta o arquivo: protocolo, envio e assinatura são de uma pessoa, depois da revisão.
"""
import datetime
import json
import os
import re
import uuid
from pathlib import Path
from urllib.parse import quote
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from pydantic import BaseModel, Field, field_validator

from .. import nucleos as N
from ..database import Usuario
from ..deps import usuario_atual
from ..juridico import catalogo as CAT
from ..juridico import documento as DOC
from ..juridico import redacao as RED

router = APIRouter(prefix='/api/pecas-area', tags=['pecas-area'])

EXTS = {'.pdf', '.png', '.jpg', '.jpeg', '.docx', '.txt'}
IMAGENS = {'.png', '.jpg', '.jpeg'}
MAX_BYTES = 15 * 1024 * 1024
MIME_DOCX = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
MARCAS_PARA_REVISAO = ('conferir', 'preencher', 'pendente', 'imagens_faltando', 'jur_busca',
                       'jur_fora_da_lista', 'cnj_sem_fonte')


def _pasta(sub):
    raiz = os.getenv('ESC_PECAS_DIR') or str(Path(__file__).resolve().parents[2] / 'pecas_geradas')
    p = Path(raiz) / 'pecas_area' / sub
    p.mkdir(parents=True, exist_ok=True)
    return p


def _ler(arq):
    try:
        return json.loads(arq.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def _meu_ou_admin(meta, user):
    return meta and (user.papel == 'admin' or meta.get('dono') == user.id)


def _nome_seguro(nome):
    return Path(nome or 'arquivo').name[:120]


class CasoIn(BaseModel):
    cliente: str = Field('', max_length=300)
    numero_processo: str = Field('', max_length=60)
    fatos: str = Field('', max_length=8000)
    pedidos: str = Field('', max_length=3000)
    observacoes: str = Field('', max_length=3000)


class EscolhaPrecedente(BaseModel):
    busca: str
    n: int = Field(..., ge=1, le=100)


class AnexoIn(BaseModel):
    id: str                          # id devolvido por /upload (só os do próprio usuário)
    recorte: Optional[List[float]] = None   # x0,y0,x1,y1 em frações da página; None = página inteira

    @field_validator('recorte')
    @classmethod
    def _recorte_valido(cls, v):
        if v is not None and (len(v) != 4 or not all(0.0 <= x <= 1.0 for x in v)):
            raise ValueError('recorte precisa de 4 frações entre 0 e 1')
        return v


class GerarIn(BaseModel):
    area: str
    peca: str
    variante: str = ''
    caso: CasoIn = CasoIn()
    anexos: List[AnexoIn] = []
    precedentes: List[EscolhaPrecedente] = []


class BuscaIn(BaseModel):
    area: str
    termo: str = Field(..., min_length=3, max_length=200)


def _anexo(a, user):
    meta = _ler(_pasta('uploads') / (Path(a.id).name + '.json'))
    if not _meu_ou_admin(meta, user):
        raise HTTPException(404, 'Anexo não encontrado')
    return {'id': a.id, 'nome': meta['nome'], 'tipo': meta['tipo'], 'caminho': meta['caminho'],
            'recorte': a.recorte}


def _aplicar_recortes(texto, anexos):
    """O recorte escolhido pela equipe vale sobre o que o modelo sugerir para o mesmo anexo."""
    for a in anexos:
        if a['tipo'] != 'imagem' or not a['recorte']:
            continue
        marca = '[IMAGEM: %s | %s]' % (a['id'], ','.join('%g' % x for x in a['recorte']))
        texto = re.sub(r'\[IMAGEM:\s*%s\s*(\|[^\]]*)?\]' % re.escape(a['id']), lambda m: marca, texto)
    return texto


def _precedentes(escolhas, user, area):
    """Só entra precedente de busca salva pelo próprio usuário, na mesma área, com link."""
    usados, out = set(), []
    for e in escolhas:
        meta = _ler(_pasta('buscas') / (e.busca + '.json'))
        if not _meu_ou_admin(meta, user) or meta.get('area') != area:
            raise HTTPException(400, 'Busca de jurisprudência inválida para esta área')
        itens = meta.get('itens') or []
        if not 1 <= e.n <= len(itens) or (e.busca, e.n) in usados:
            raise HTTPException(400, 'Precedente escolhido não existe na busca')
        usados.add((e.busca, e.n))
        out.append(RED.normalizar_precedente(itens[e.n - 1]))
    return out


def _resumo(meta):
    cont = meta.get('contagem') or {}
    return {
        'id': meta['id'], 'rotulo': meta['rotulo'], 'area': meta['area'], 'peca': meta['peca'],
        'variante': meta.get('variante', ''), 'socio': meta['socio'], 'criado_em': meta['criado_em'],
        'status': 'aguardando_revisao', 'revisao_humana': True,
        'pendencias': sum(int(cont.get(k, 0)) for k in MARCAS_PARA_REVISAO),
        'contagem': cont, 'download': '/api/pecas-area/pecas/%s/download' % meta['id'],
    }


@router.get('/areas')
async def areas(user: Usuario = Depends(usuario_atual)):
    lista = CAT.areas()
    for a in lista:
        a['ligado'] = N.ligado(a['id'])
        a['socio_nome'] = N.SOCIOS[a['socio']]['tratamento']
    return {'areas': lista, 'pecas_por_area': CAT.PECAS_POR_AREA}


@router.get('/checklist')
async def checklist(area: str, peca: str = '', user: Usuario = Depends(usuario_atual)):
    if area not in N.NUCLEOS:
        raise HTTPException(400, 'Área desconhecida')
    if peca and not CAT.existe_peca(area, peca):
        raise HTTPException(400, 'Peça fora da lista desta área')
    return {'area': area, 'peca': peca, 'itens': [{'item': c['item']} for c in CAT.checklist(area, peca)]}


@router.get('/uploads/{anexo_id}')
async def ver_anexo(anexo_id: str, user: Usuario = Depends(usuario_atual)):
    """Pré-visualização do próprio anexo (a tela desenha o recorte em cima dela)."""
    aid = Path(anexo_id).name
    meta = _ler(_pasta('uploads') / (aid + '.json'))
    if not _meu_ou_admin(meta, user) or meta.get('tipo') != 'imagem':
        raise HTTPException(404, 'Anexo não encontrado')
    tipo = 'image/png' if meta['caminho'].lower().endswith('.png') else 'image/jpeg'
    return Response(Path(meta['caminho']).read_bytes(), media_type=tipo)


@router.post('/upload')
async def upload(arquivo: UploadFile = File(...), user: Usuario = Depends(usuario_atual)):
    nome = _nome_seguro(arquivo.filename)
    ext = Path(nome).suffix.lower()
    if ext not in EXTS:
        raise HTTPException(400, 'Tipo de arquivo não aceito (PDF, PNG, JPG, DOCX ou TXT)')
    dados = await arquivo.read(MAX_BYTES + 1)
    if len(dados) > MAX_BYTES:
        raise HTTPException(413, 'Arquivo maior que 15 MB')
    if not dados:
        raise HTTPException(400, 'Arquivo vazio')
    anexo_id = uuid.uuid4().hex[:12]
    caminho = _pasta('uploads') / (anexo_id + ext)
    caminho.write_bytes(dados)
    tipo = 'imagem' if ext in IMAGENS else 'documento'
    meta = {'id': anexo_id, 'dono': user.id, 'nome': nome, 'tipo': tipo, 'caminho': str(caminho)}
    (_pasta('uploads') / (anexo_id + '.json')).write_text(json.dumps(meta, ensure_ascii=False), encoding='utf-8')
    return {'id': anexo_id, 'nome': nome, 'tipo': tipo}


@router.post('/jurisprudencia/buscar')
async def buscar(p: BuscaIn, user: Usuario = Depends(usuario_atual)):
    if p.area not in CAT.areas_ids():
        raise HTTPException(400, 'Área desconhecida')
    itens = await run_in_threadpool(RED.buscar_precedentes, p.area, p.termo.strip())
    busca_id = uuid.uuid4().hex[:12]
    meta = {'id': busca_id, 'dono': user.id, 'area': p.area, 'termo': p.termo.strip(), 'itens': itens}
    (_pasta('buscas') / (busca_id + '.json')).write_text(json.dumps(meta, ensure_ascii=False), encoding='utf-8')
    return {'busca': busca_id, 'itens': [dict(p_, n=i) for i, p_ in enumerate(itens, 1)],
            'aviso': '' if itens else 'Nenhum resultado com link. Não há precedente para citar; a peça segue marcada.'}


@router.post('/gerar')
async def gerar(p: GerarIn, user: Usuario = Depends(usuario_atual)):
    try:
        resolvido = CAT.resolver(p.area, p.peca, p.variante)
    except ValueError as e:
        raise HTTPException(400, str(e))
    anexos = [_anexo(a, user) for a in p.anexos]
    precedentes = _precedentes(p.precedentes, user, p.area)
    texto = await run_in_threadpool(
        RED.redigir, resolvido, p.caso.model_dump(),
        [{k: a[k] for k in ('id', 'nome', 'tipo')} for a in anexos], precedentes)
    if texto is None:
        raise HTTPException(503, 'IA indisponível agora: nada foi gerado. Uma pessoa da equipe assume a peça.')
    texto = _aplicar_recortes(texto, anexos)
    imagens = {a['id']: a['caminho'] for a in anexos if a['tipo'] == 'imagem'}
    docx, cont = await run_in_threadpool(DOC.montar, texto, resolvido['socio'], imagens, precedentes)
    peca_id = uuid.uuid4().hex[:12]
    (_pasta('pecas') / (peca_id + '.docx')).write_bytes(docx)
    rotulo = resolvido['area_nome'] + ' - ' + resolvido['peca_nome']
    if resolvido['variante_nome']:
        rotulo += ' - ' + resolvido['variante_nome']
    meta = {'id': peca_id, 'dono': user.id, 'dono_nome': user.nome, 'rotulo': rotulo, 'area': p.area,
            'peca': p.peca, 'variante': p.variante, 'socio': resolvido['socio'], 'texto': texto,
            'contagem': cont, 'criado_em': datetime.datetime.now().isoformat(timespec='seconds')}
    (_pasta('pecas') / (peca_id + '.json')).write_text(json.dumps(meta, ensure_ascii=False), encoding='utf-8')
    return _resumo(meta)


@router.get('/pecas')
async def listar(user: Usuario = Depends(usuario_atual)):
    itens = []
    for arq in sorted(_pasta('pecas').glob('*.json'), reverse=True):
        meta = _ler(arq)
        if _meu_ou_admin(meta, user):
            itens.append(_resumo(meta))
    return {'itens': itens[:200]}


@router.get('/pecas/{peca_id}')
async def detalhe(peca_id: str, user: Usuario = Depends(usuario_atual)):
    meta = _ler(_pasta('pecas') / (Path(peca_id).name + '.json'))
    if not _meu_ou_admin(meta, user):
        raise HTTPException(404, 'Peça não encontrada')
    return dict(_resumo(meta), texto=meta.get('texto', ''))


@router.get('/pecas/{peca_id}/download')
async def baixar(peca_id: str, user: Usuario = Depends(usuario_atual)):
    pid = Path(peca_id).name
    meta = _ler(_pasta('pecas') / (pid + '.json'))
    if not _meu_ou_admin(meta, user):
        raise HTTPException(404, 'Peça não encontrada')
    arq = _pasta('pecas') / (pid + '.docx')
    if not arq.is_file():
        raise HTTPException(404, 'Arquivo da peça não existe mais')
    nome = '%s - %s.docx' % (meta['rotulo'], meta['criado_em'][:10])
    # nome com acento vai em filename*=UTF-8 (cabeçalho HTTP é latin-1); o ascii fica de reserva
    ascii_ = 'peca-%s.docx' % pid
    disposicao = "attachment; filename=\"%s\"; filename*=UTF-8''%s" % (ascii_, quote(nome))
    return Response(arq.read_bytes(), media_type=MIME_DOCX, headers={'Content-Disposition': disposicao})
