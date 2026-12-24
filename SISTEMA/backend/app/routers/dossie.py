# -*- coding: utf-8 -*-
"""API do Dossiê Vivo. Login e acesso por dossiê (dossie/servico.py). Nada sai para o cliente sem a fila de aprovação."""
import json
from datetime import date, datetime, timedelta
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import nucleos as N
from ..database import AsyncSessionLocal, Usuario, get_db
from ..deps import requer_admin, usuario_atual
from ..dossie import captura as CP
from ..dossie import contraditorio as CT
from ..dossie import demo as DM
from ..dossie import documento as DOC
from ..dossie import extracao as EX
from ..dossie import lacunas as LC
from ..dossie import servico as SV
from ..dossie.modelo import (AGUARDANDO, ATIVO, REVOGADO, AcessoDossie, Contraditorio, Dossie, FatoDossie, LeituraImagem,
                             Possibilidade, RegistroDossie, TrilhaDossie)
from ..whatsapp import aprovacao as AP
from ..whatsapp import transcricao as TR
from ..whatsapp.models import Conversa

router = APIRouter(prefix='/api/dossie', tags=['dossie'])
DOCX = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
PEDIDO_AUTORIZACAO = (
    'Olá%s! Para organizar o seu caso, queremos montar uma linha do tempo com os relatos, áudios, fotos e documentos que '
    'você nos mandar por aqui, inclusive informações de saúde. Usamos inteligência artificial para transcrever e '
    'organizar, e uma pessoa da equipe confere tudo. O acesso fica restrito a quem cuida do seu caso. Você pode pedir '
    'para parar quando quiser. Você autoriza? Se sim, responda: AUTORIZO.')


class Novo(BaseModel):
    area: str
    cliente_nome: str = Field('', max_length=200)
    cliente_telefone: str = Field('', max_length=30)
    conversa_id: int | None = None


class Autorizacao(BaseModel):
    como: str = Field(min_length=5, max_length=300)
    inclui_anteriores: bool = False


class FatoIn(BaseModel):
    categoria: str
    descricao: str = Field(min_length=3, max_length=500)
    data: str = ''
    precisao: str = 'dia'
    pessoas: str = Field('', max_length=300)
    registro_id: int | None = None
    provas: list[int] = []


class Decisao(FatoIn):
    status: str = 'confirmado'


class RegistroEdicao(BaseModel):
    rotulo: str | None = Field(None, max_length=200)
    natureza: str | None = None


class Pedido(BaseModel):
    texto: str = Field(min_length=5, max_length=2000)


class Acesso(BaseModel):
    email: str


def _resumo(d, contagem=None):
    return {'id': d.id, 'area': d.area, 'area_nome': N.nucleo(d.area).rotulo, 'cliente_nome': d.cliente_nome,
            'cliente_telefone': d.cliente_telefone, 'conversa_id': d.conversa_id, 'situacao': d.situacao,
            'autorizado_em': SV.iso(d.autorizado_em), 'autorizacao_como': d.autorizacao_como,
            'autorizacao_por': d.autorizacao_por, 'inclui_anteriores': bool(d.inclui_anteriores),
            'revogado_em': SV.iso(d.revogado_em), 'demonstracao': bool(d.demonstracao), 'criado_em': SV.iso(d.criado_em),
            **(contagem or {})}


def _reg(r, leitura=None):
    return {'id': r.id, 'origem': r.origem, 'tipo': r.tipo, 'natureza': r.natureza, 'rotulo': r.rotulo, 'texto': r.texto,
            'arquivo': r.arquivo, 'arquivo_status': r.arquivo_status, 'sha256': r.sha256,
            'recebido_em': SV.iso(r.recebido_em), 'analisado': bool(r.analisado),
            'leitura': leitura.situacao if leitura else '', 'texto_imagem': leitura.texto if leitura else ''}


async def _inteiro(db, d, user):
    regs = await SV.registros(db, d.id)
    todos = await SV.fatos(db, d.id, regs=regs)
    confirmados = [f for f in todos if f['status'] == 'confirmado']
    acessos = (await db.execute(select(AcessoDossie).where(AcessoDossie.dossie_id == d.id))).scalars().all()
    leituras = {x.registro_id: x for x in (await db.execute(select(LeituraImagem).where(
        LeituraImagem.dossie_id == d.id))).scalars()}
    trilha = (await db.execute(select(TrilhaDossie).where(TrilhaDossie.dossie_id == d.id)
                               .order_by(TrilhaDossie.id.desc()).limit(60))).scalars().all()
    return {**_resumo(d), 'registros': [_reg(r, leituras.get(r.id)) for r in regs], 'fatos': todos, 'lacunas': LC.calcular(confirmados),
            'regua': LC.regua(confirmados), 'categorias': EX.CATEGORIAS,
            'sou_socio': SV.socio_do_usuario(user) == N.socio_da_area(d.area),
            'na_fila': sum(not r.analisado and len((r.texto or '').strip()) >= EX.MIN_TEXTO for r in regs)
            + sum(not x.analisado for x in leituras.values())
            + sum(r.tipo == 'imagem' and r.arquivo_status == 'guardado' and r.id not in leituras for r in regs),
            'acessos': [{'email': a.email, 'liberado_por': a.liberado_por} for a in acessos],
            'trilha': [{'quem': t.quem, 'acao': t.acao, 'detalhe': t.detalhe, 'em': SV.iso(t.em)} for t in trilha],
            'pedido_autorizacao': PEDIDO_AUTORIZACAO % (' ' + d.cliente_nome.split()[0] if d.cliente_nome.split() else '')}


def _exigir_ativo(d):
    if d.situacao != ATIVO:
        raise HTTPException(409, 'O cliente ainda não autorizou' if d.situacao == AGUARDANDO
                            else 'O cliente retirou a autorização: nada novo entra neste dossiê')


async def _conversa(db, conversa_id, user):
    from .atendimento import _pipelines_bloqueados
    conv = await db.get(Conversa, conversa_id)
    if conv is None or conv.pipeline_id in (await _pipelines_bloqueados(db, user)):
        raise HTTPException(404, 'Conversa não encontrada')
    return conv


async def _do_dossie(db, modelo, item_id, dossie_id):
    x = await db.get(modelo, item_id)
    if x is None or x.dossie_id != dossie_id:
        raise HTTPException(404, 'Item não encontrado neste dossiê')
    return x


async def _campos_do_fato(db, dossie_id, corpo):
    if corpo.categoria not in EX.CATEGORIAS:
        raise HTTPException(400, 'Tipo de fato desconhecido')
    if corpo.precisao not in EX.PRECISOES:
        raise HTTPException(400, 'Precisão da data desconhecida')
    data, precisao = '', 'sem_data'
    if corpo.data:
        data, precisao = EX.data_valida(corpo.data, corpo.precisao, EX.dia_local(datetime.utcnow()))
        if not data and corpo.precisao != 'sem_data':
            raise HTTPException(400, 'Data inválida ou no futuro')
    validos = {r.id for r in await SV.registros(db, dossie_id)}
    if set(corpo.provas) - validos or (corpo.registro_id and corpo.registro_id not in validos):
        raise HTTPException(400, 'Registro não pertence a este dossiê')
    return {'categoria': corpo.categoria, 'descricao': corpo.descricao.strip(), 'data': data, 'precisao': precisao,
            'pessoas': corpo.pessoas.strip(), 'provas': json.dumps(sorted(set(corpo.provas)))}


@router.get('')
async def listar(user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    ds = (await db.execute(select(Dossie).where(SV.filtro_de_acesso(user)).order_by(Dossie.id.desc()).limit(300))
          ).scalars().all()
    ids = [d.id for d in ds]

    async def conta(modelo, *cond):
        return dict((await db.execute(select(modelo.dossie_id, func.count()).where(modelo.dossie_id.in_(ids), *cond)
                                      .group_by(modelo.dossie_id))).all())
    regs = await conta(RegistroDossie)
    conf = await conta(FatoDossie, FatoDossie.status == 'confirmado')
    sug = await conta(FatoDossie, FatoDossie.status == 'sugerido')
    return [_resumo(d, {'registros': regs.get(d.id, 0), 'confirmados': conf.get(d.id, 0),
                        'a_conferir': sug.get(d.id, 0)}) for d in ds]


@router.post('', status_code=201)
async def criar(corpo: Novo, user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    if N.nucleo(corpo.area) is None:
        raise HTTPException(404, 'Área desconhecida')
    if not N.ligado(corpo.area):
        raise HTTPException(409, 'Área desligada')
    nome, tel = corpo.cliente_nome.strip(), corpo.cliente_telefone.strip()
    if corpo.conversa_id:
        conv = await _conversa(db, corpo.conversa_id, user)
        nome, tel = nome or conv.contato_nome, conv.contato_telefone
        ja = (await db.execute(select(Dossie.id).where(
            Dossie.conversa_id == conv.id, Dossie.area == corpo.area).limit(1))).first()
        if ja:
            raise HTTPException(409, 'Esta conversa já tem dossiê nesta área')
    if not nome:
        raise HTTPException(400, 'Informe o nome do cliente')
    d = Dossie(area=corpo.area, cliente_nome=nome, cliente_telefone=tel, conversa_id=corpo.conversa_id,
               criado_por=(user.email or '').lower())
    db.add(d)
    await db.flush()
    SV.anotar(db, d.id, user, 'abriu o dossiê')
    await db.commit()
    return await _inteiro(db, d, user)


@router.post('/demonstracao', status_code=201)
async def demonstracao(user: Usuario = Depends(requer_admin), db: AsyncSession = Depends(get_db)):
    """Caso fictício. Se quem pede já tem um, devolve o mesmo."""
    d = (await db.execute(select(Dossie).where(Dossie.demonstracao.is_(True), Dossie.criado_por == user.email.lower())
                          .limit(1))).scalar_one_or_none()
    if d is None:
        d = await DM.criar(db, user.email.lower())
        await SV.recalcular(db, d.id)
        await db.commit()
    return await _inteiro(db, d, user)


@router.delete('/{dossie_id}/demonstracao')
async def apagar_demonstracao(dossie_id: int, user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    d = await SV.abrir(db, dossie_id, user)
    if not d.demonstracao:
        raise HTTPException(409, 'Só o caso fictício pode ser apagado por aqui')
    arquivos = [CP.pasta(d.id) / r.arquivo for r in await SV.registros(db, d.id) if r.arquivo]
    for modelo in (RegistroDossie, LeituraImagem, Contraditorio, FatoDossie, AcessoDossie, TrilhaDossie, Possibilidade):
        await db.execute(delete(modelo).where(modelo.dossie_id == d.id))
    await db.delete(d)
    await db.commit()
    for a in arquivos:
        a.unlink(missing_ok=True)
    return {'ok': True}


@router.get('/{dossie_id}')
async def ver(dossie_id: int, user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    d = await SV.abrir(db, dossie_id, user)
    saida = await _inteiro(db, d, user)
    SV.anotar(db, d.id, user, 'consultou')
    await db.commit()
    return saida


@router.post('/{dossie_id}/autorizacao')
async def autorizar(dossie_id: int, corpo: Autorizacao, user: Usuario = Depends(usuario_atual),
                    db: AsyncSession = Depends(get_db)):
    d = await SV.abrir(db, dossie_id, user)
    if d.situacao == ATIVO:
        raise HTTPException(409, 'A autorização já está registrada')
    d.situacao, d.autorizado_em, d.revogado_em = ATIVO, datetime.utcnow(), None
    d.autorizacao_como, d.autorizacao_por = corpo.como.strip(), (user.email or '').lower()
    d.inclui_anteriores = corpo.inclui_anteriores
    SV.anotar(db, d.id, user, 'registrou a autorização do cliente', corpo.como)
    await db.commit()
    return await _inteiro(db, d, user)


@router.post('/{dossie_id}/revogar')
async def revogar(dossie_id: int, user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    d = await SV.abrir(db, dossie_id, user)
    _exigir_ativo(d)
    d.situacao, d.revogado_em = REVOGADO, datetime.utcnow()
    # o que foi encaminhado e ainda não teve resposta volta: o outro sócio deixa de ver
    for p in (await db.execute(select(Possibilidade).where(
            Possibilidade.dossie_id == d.id, Possibilidade.status == 'encaminhada'))).scalars():
        p.status, p.cliente_autorizou, p.resumo = 'confirmada', False, '{}'
    SV.anotar(db, d.id, user, 'registrou que o cliente retirou a autorização')
    await db.commit()
    return await _inteiro(db, d, user)


@router.post('/{dossie_id}/atualizar')
async def atualizar(dossie_id: int, user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    """Traz as mensagens novas do WhatsApp e pede à IA os fatos do que ainda não foi lido."""
    d = await SV.abrir(db, dossie_id, user)
    _exigir_ativo(d)
    novos = await CP.capturar(db, d)
    analise = await CP.analisar(db, d)
    return {**(await _inteiro(db, d, user)), 'atualizacao': {'novos': novos, **analise}}


@router.post('/{dossie_id}/registros', status_code=201)
async def incluir_registro(dossie_id: int, texto: str = Form(''), rotulo: str = Form(''), natureza: str = Form('relato'),
                           recebido: str = Form(''), arquivo: UploadFile | None = File(None),
                           user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    d = await SV.abrir(db, dossie_id, user)
    _exigir_ativo(d)
    if natureza not in ('relato', 'prova'):
        raise HTTPException(400, 'Natureza desconhecida')
    quando = datetime.utcnow()
    if recebido:
        try:
            dia = date.fromisoformat(recebido)
        except ValueError:
            raise HTTPException(400, 'Data de recebimento inválida')
        if dia > EX.dia_local(quando):
            raise HTTPException(400, 'Data de recebimento no futuro')
        if dia != EX.dia_local(quando):
            quando = datetime(dia.year, dia.month, dia.day, 15)
    dados = await arquivo.read(CP.MAX_BYTES + 1) if arquivo else b''
    if len(dados) > CP.MAX_BYTES:
        raise HTTPException(413, 'Arquivo acima de 40 MB')
    texto = texto.strip()
    if not dados and not texto:
        raise HTTPException(400, 'Escreva o relato ou envie um arquivo')
    tipo, mime = 'texto', (arquivo.content_type or '') if arquivo else ''
    if dados:
        tipo = {'audio': 'audio', 'image': 'imagem', 'video': 'video'}.get(mime.split('/')[0], 'doc')
        if tipo == 'audio' and not texto:
            texto = await run_in_threadpool(TR.transcrever_bytes, dados)
        elif tipo == 'doc' and not texto:
            texto = await run_in_threadpool(CP._texto_do_doc, dados)
    r = RegistroDossie(dossie_id=d.id, origem='equipe', tipo=tipo, natureza=natureza, rotulo=rotulo.strip()[:200],
                       texto=texto, recebido_em=quando, criado_por=(user.email or '').lower())
    db.add(r)
    await db.flush()
    if dados:
        CP.guardar(r, dados, arquivo.filename or '')
    SV.anotar(db, d.id, user, 'incluiu registro', 'nº %d' % r.id)
    await db.commit()
    return await _inteiro(db, d, user)


@router.patch('/{dossie_id}/registros/{registro_id}')
async def editar_registro(dossie_id: int, registro_id: int, corpo: RegistroEdicao,
                          user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    """Só o rótulo e a natureza. Texto, data de chegada e arquivo não mudam."""
    d = await SV.abrir(db, dossie_id, user)
    r = await _do_dossie(db, RegistroDossie, registro_id, d.id)
    if corpo.natureza is not None:
        if corpo.natureza not in ('relato', 'prova'):
            raise HTTPException(400, 'Natureza desconhecida')
        r.natureza = corpo.natureza
    if corpo.rotulo is not None:
        r.rotulo = corpo.rotulo.strip()
    SV.anotar(db, d.id, user, 'classificou registro', 'nº %d: %s %s' % (r.id, r.natureza, r.rotulo))
    await db.commit()
    return await _inteiro(db, d, user)


@router.get('/{dossie_id}/registros/{registro_id}/arquivo')
async def baixar_registro(dossie_id: int, registro_id: int, user: Usuario = Depends(usuario_atual),
                          db: AsyncSession = Depends(get_db)):
    d = await SV.abrir(db, dossie_id, user)
    r = await _do_dossie(db, RegistroDossie, registro_id, d.id)
    p = CP.pasta(d.id) / r.arquivo if r.arquivo else None
    if p is None or not p.is_file():
        raise HTTPException(404, 'Arquivo não encontrado')
    SV.anotar(db, d.id, user, 'baixou o original', 'nº %d' % r.id)
    await db.commit()
    return FileResponse(p, media_type='application/octet-stream', filename='registro-%s' % r.arquivo)


@router.post('/{dossie_id}/fatos', status_code=201)
async def incluir_fato(dossie_id: int, corpo: FatoIn, user: Usuario = Depends(usuario_atual),
                       db: AsyncSession = Depends(get_db)):
    d = await SV.abrir(db, dossie_id, user)
    _exigir_ativo(d)
    email = (user.email or '').lower()
    db.add(FatoDossie(dossie_id=d.id, registro_id=corpo.registro_id, status='confirmado', sugerido_por=email,
                      decidido_por=email, decidido_em=datetime.utcnow(), **await _campos_do_fato(db, d.id, corpo)))
    await SV.recalcular(db, d.id)
    SV.anotar(db, d.id, user, 'incluiu fato', corpo.descricao)
    await db.commit()
    return await _inteiro(db, d, user)


@router.put('/{dossie_id}/fatos/{fato_id}')
async def decidir_fato(dossie_id: int, fato_id: int, corpo: Decisao, user: Usuario = Depends(usuario_atual),
                       db: AsyncSession = Depends(get_db)):
    """Confirma (com ou sem ajuste) ou descarta. O trecho literal do cliente não se edita."""
    d = await SV.abrir(db, dossie_id, user)
    if corpo.status not in ('confirmado', 'descartado'):
        raise HTTPException(400, 'Decisão desconhecida')
    f = await _do_dossie(db, FatoDossie, fato_id, d.id)
    campos = await _campos_do_fato(db, d.id, corpo)
    if (campos['data'], campos['precisao']) != (f.data, f.precisao):
        f.data_deduzida = False                                  # uma pessoa informou a data
    for k, v in campos.items():
        setattr(f, k, v)
    f.status, f.decidido_por, f.decidido_em = corpo.status, (user.email or '').lower(), datetime.utcnow()
    await SV.recalcular(db, d.id)
    SV.anotar(db, d.id, user, '%s fato' % ('confirmou' if corpo.status == 'confirmado' else 'descartou'), f.descricao)
    await db.commit()
    return await _inteiro(db, d, user)


@router.post('/{dossie_id}/pedir')
async def pedir_ao_cliente(dossie_id: int, corpo: Pedido, user: Usuario = Depends(usuario_atual),
                           db: AsyncSession = Depends(get_db)):
    """Põe a pergunta na fila Aguardando aprovação. Um sócio lê e envia; daqui não sai nada."""
    d = await SV.abrir(db, dossie_id, user)
    if d.situacao == REVOGADO:
        _exigir_ativo(d)
    if not d.conversa_id:
        raise HTTPException(409, 'Este dossiê não está ligado a uma conversa do WhatsApp')
    conv = await _conversa(db, d.conversa_id, user)
    item = await AP.enfileirar(db, conv, corpo.texto, motivo='dossiê %d: pergunta ao cliente' % d.id, tipo='dossie',
                               area=d.area, criado_por=(user.email or '').lower())
    SV.anotar(db, d.id, user, 'enviou pergunta para aprovação', corpo.texto)
    await db.commit()
    return {'ok': True, 'aprovacao_id': item.id}


@router.post('/{dossie_id}/acessos')
async def liberar(dossie_id: int, corpo: Acesso, user: Usuario = Depends(usuario_atual),
                  db: AsyncSession = Depends(get_db)):
    d = await SV.abrir(db, dossie_id, user)
    SV.exigir_socio(d, user)
    email = corpo.email.strip().lower()
    if not (await db.execute(select(Usuario.id).where(Usuario.email == email, Usuario.ativo.is_(True)))).first():
        raise HTTPException(404, 'Não há usuário ativo com este e-mail')
    if not (await db.execute(select(AcessoDossie.id).where(AcessoDossie.dossie_id == d.id, AcessoDossie.email == email))
            ).first():
        db.add(AcessoDossie(dossie_id=d.id, email=email, liberado_por=(user.email or '').lower()))
        SV.anotar(db, d.id, user, 'liberou acesso', email)
        await db.commit()
    return await _inteiro(db, d, user)


@router.delete('/{dossie_id}/acessos/{email}')
async def tirar_acesso(dossie_id: int, email: str, user: Usuario = Depends(usuario_atual),
                       db: AsyncSession = Depends(get_db)):
    d = await SV.abrir(db, dossie_id, user)
    SV.exigir_socio(d, user)
    await db.execute(delete(AcessoDossie).where(AcessoDossie.dossie_id == d.id, AcessoDossie.email == email.lower()))
    SV.anotar(db, d.id, user, 'retirou acesso', email)
    await db.commit()
    return await _inteiro(db, d, user)


async def _montar_documento(db, d):
    regs = await SV.registros(db, d.id)
    confirmados = await SV.fatos(db, d.id, 'confirmado', regs)
    poss = (await db.execute(select(Possibilidade).where(
        Possibilidade.dossie_id == d.id, Possibilidade.status.in_(('confirmada', 'encaminhada', 'aceita'))))).scalars().all()
    return regs, await run_in_threadpool(DOC.montar, d, confirmados, regs, LC.calcular(confirmados), poss)


def _anexo(dados, mime, nome):
    return Response(dados, media_type=mime, headers={
        'Content-Disposition': "attachment; filename=\"dossie\"; filename*=UTF-8''%s" % quote(nome)})


@router.get('/{dossie_id}/documento')
async def documento(dossie_id: int, user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    d = await SV.abrir(db, dossie_id, user)
    _, docx = await _montar_documento(db, d)
    SV.anotar(db, d.id, user, 'baixou o dossiê em Word')
    await db.commit()
    return _anexo(docx, DOCX, '%s - Dossiê.docx' % d.cliente_nome)


@router.get('/{dossie_id}/pacote')
async def pacote(dossie_id: int, user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    d = await SV.abrir(db, dossie_id, user)
    regs, docx = await _montar_documento(db, d)
    leituras = (await db.execute(select(LeituraImagem).where(LeituraImagem.dossie_id == d.id)
                                 .order_by(LeituraImagem.registro_id))).scalars().all()
    dados = await run_in_threadpool(DOC.pacote, d, docx, regs, leituras)
    SV.anotar(db, d.id, user, 'baixou o pacote com os originais')
    await db.commit()
    return _anexo(dados, 'application/zip', '%s - Dossiê e originais.zip' % d.cliente_nome)


# ---------------------------------------------------------------- Advogado do outro lado
PRAZO_RODADA = timedelta(minutes=12)


def _rodada(x):
    status = x.status
    if status == 'rodando' and datetime.utcnow() - x.criado_em > PRAZO_RODADA:      # o servidor reiniciou no meio
        status = 'erro'
    return {'id': x.id, 'status': status, 'peca_nome': x.peca_nome, 'pontos': SV.lista(x.pontos),
            'descartados': x.descartados, 'criado_por': x.criado_por, 'criado_em': SV.iso(x.criado_em)}


async def _rodadas(db, dossie_id):
    return (await db.execute(select(Contraditorio).where(Contraditorio.dossie_id == dossie_id)
                             .order_by(Contraditorio.id.desc()).limit(20))).scalars().all()


async def _rodar_contraditorio(rodada_id, area, fatos, lacunas, peca):
    """Em segundo plano: a resposta pode levar minutos."""
    try:
        pontos, fora = await run_in_threadpool(CT.atacar, area, fatos, lacunas, peca)
    except Exception as e:
        print('[dossie] contraditorio %s falhou: %s' % (rodada_id, type(e).__name__), flush=True)
        pontos, fora = None, 0
    async with AsyncSessionLocal() as db:
        x = await db.get(Contraditorio, rodada_id)
        if x is None:
            return
        x.status, x.descartados = ('erro' if pontos is None else 'pronto'), fora
        x.pontos = json.dumps(pontos or [], ensure_ascii=False)
        await db.commit()


@router.get('/{dossie_id}/contraditorio')
async def ver_contraditorio(dossie_id: int, user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    d = await SV.abrir(db, dossie_id, user)
    return {'adversario': CT.ADVERSARIO.get(d.area, 'a parte contrária'), 'rodadas': [_rodada(x) for x in await _rodadas(db, d.id)]}


@router.post('/{dossie_id}/contraditorio', status_code=202)
async def rodar_contraditorio(dossie_id: int, bg: BackgroundTasks, texto: str = Form(''), arquivo: UploadFile | None = File(None),
                              user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    """Ataca o caso; com texto, .docx ou .pdf da peça, ataca também a peça. A peça não é guardada."""
    d = await SV.abrir(db, dossie_id, user)
    _exigir_ativo(d)
    confirmados = await SV.fatos(db, d.id, 'confirmado')
    if not confirmados:
        raise HTTPException(409, 'Confirme ao menos um fato antes')
    if any(_rodada(x)['status'] == 'rodando' for x in await _rodadas(db, d.id)):
        raise HTTPException(409, 'Já há uma análise em andamento')
    peca, nome = texto.strip(), 'Texto colado' if texto.strip() else ''
    if arquivo and arquivo.filename:
        dados = await arquivo.read(CP.MAX_BYTES + 1)
        if len(dados) > CP.MAX_BYTES:
            raise HTTPException(413, 'Arquivo acima de 40 MB')
        peca, nome = (await run_in_threadpool(_texto_da_peca, dados)).strip(), arquivo.filename[:200]
        if len(peca) < 50:
            raise HTTPException(400, 'Não consegui ler o texto. Envie .docx ou PDF com texto, ou cole a peça')
    if len(peca) > CT.MAX_PECA:
        raise HTTPException(413, 'Peça acima de %d caracteres. Envie por partes' % CT.MAX_PECA)
    x = Contraditorio(dossie_id=d.id, peca_nome=nome, criado_por=(user.email or '').lower())
    db.add(x)
    SV.anotar(db, d.id, user, 'chamou o Advogado do outro lado', nome)
    await db.commit()
    bg.add_task(_rodar_contraditorio, x.id, d.area, confirmados, LC.calcular(confirmados), peca)
    return _rodada(x)


def _texto_da_peca(dados):
    if dados.startswith(b'%PDF'):
        from ..documentos.pdf import texto_do_pdf
        return texto_do_pdf(dados, 200)
    try:
        import io
        from docx import Document
        return '\n'.join(p.text for p in Document(io.BytesIO(dados)).paragraphs)
    except Exception:
        return ''


class Resolvido(BaseModel):
    resolvido: bool


@router.patch('/{dossie_id}/contraditorio/{rodada_id}/{n}')
async def resolver_ponto(dossie_id: int, rodada_id: int, n: int, corpo: Resolvido, user: Usuario = Depends(usuario_atual),
                         db: AsyncSession = Depends(get_db)):
    d = await SV.abrir(db, dossie_id, user)
    x = await _do_dossie(db, Contraditorio, rodada_id, d.id)
    pontos = SV.lista(x.pontos)
    alvo = next((p for p in pontos if p['n'] == n), None)
    if alvo is None:
        raise HTTPException(404, 'Ponto não encontrado')
    alvo['resolvido'] = corpo.resolvido
    x.pontos = json.dumps(pontos, ensure_ascii=False)
    await db.commit()
    return _rodada(x)
