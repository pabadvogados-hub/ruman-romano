# -*- coding: utf-8 -*-
"""Guarda no dossiê o que o cliente mandou no WhatsApp. Só com autorização registrada, só mensagem DO CLIENTE.

Os arquivos ficam em pasta própria, fora da pasta pública de mídia, com SHA-256 (mostra que o arquivo não mudou desde
que entrou aqui; não prova quem o fez nem quando).
"""
import asyncio
import hashlib
import os
import re
from pathlib import Path

from sqlalchemy import select, update

from ..whatsapp import transcricao as TR
from ..whatsapp.models import Mensagem
from . import extracao as EX
from .modelo import ATIVO, FatoDossie, RegistroDossie

MAX_BYTES = 40 * 1024 * 1024
TIPOS_ARQUIVO = ('audio', 'imagem', 'doc', 'video')
EXTS = {'ogg', 'opus', 'mp3', 'm4a', 'wav', 'jpg', 'jpeg', 'png', 'webp', 'pdf', 'docx', 'doc', 'mp4', 'txt'}
_ASSINATURAS = ((b'%PDF', 'pdf'), (b'\xff\xd8\xff', 'jpg'), (b'\x89PNG', 'png'), (b'OggS', 'ogg'), (b'ID3', 'mp3'),
                (b'PK\x03\x04', 'docx'))
MIN_MENSAGEM = 12


def pasta(dossie_id):
    raiz = Path(os.getenv('ESC_DOSSIE_DIR') or Path(__file__).resolve().parents[2] / 'uploads' / 'dossies')
    p = raiz / str(int(dossie_id))
    p.mkdir(parents=True, exist_ok=True)
    return p


def _extensao(dados, nome):
    for marca, ext in _ASSINATURAS:
        if dados.startswith(marca):
            return ext
    if dados[8:12] == b'WEBP':
        return 'webp'
    m = re.search(r'\.([A-Za-z0-9]{2,5})(?:\?|$)', nome or '')
    return m.group(1).lower() if m and m.group(1).lower() in EXTS else 'bin'


def guardar(reg, dados, nome=''):
    """Grava o original e carimba o registro (que já precisa ter id)."""
    arquivo = '%05d.%s' % (reg.id, _extensao(dados, nome))
    (pasta(reg.dossie_id) / arquivo).write_bytes(dados)
    reg.arquivo, reg.sha256, reg.arquivo_status = arquivo, hashlib.sha256(dados).hexdigest(), 'guardado'


def _ler(url):
    """Mídia já salva pelo atendimento (MEDIA_DIR) ou ainda no provedor."""
    if '/media/' in (url or ''):
        p = Path(os.getenv('MEDIA_DIR') or '/opt/escritorio/media') / Path(url.split('/media/')[-1]).name
        if p.is_file():
            return p.read_bytes()
    return TR.baixar(url) if (url or '').startswith('http') else b''


def _texto_do_doc(dados):
    if not dados.startswith(b'%PDF'):
        return ''
    from ..documentos.pdf import texto_do_pdf
    return texto_do_pdf(dados)[:30000].strip()


async def capturar(db, dossie):
    """Idempotente: traz o que falta e tenta de novo arquivo ou transcrição que não tinha saído. -> quantos novos."""
    if dossie.situacao != ATIVO or not dossie.conversa_id:
        return 0
    q = select(Mensagem).where(Mensagem.conversa_id == dossie.conversa_id, Mensagem.origem == 'contato')
    if not dossie.inclui_anteriores:
        q = q.where(Mensagem.criado_em >= dossie.autorizado_em)
    msgs = (await db.execute(q.order_by(Mensagem.id))).scalars().all()
    ja = {r.mensagem_id: r for r in (await db.execute(select(RegistroDossie).where(
        RegistroDossie.dossie_id == dossie.id, RegistroDossie.mensagem_id.isnot(None)))).scalars()}
    novos = 0
    for m in msgs:
        texto, com_arquivo = (m.conteudo or '').strip(), m.tipo in TIPOS_ARQUIVO and bool(m.midia_url)
        reg = ja.get(m.id)
        if reg is None:
            if not com_arquivo and len(texto) < MIN_MENSAGEM:       # "ok", "bom dia"
                continue
            reg = RegistroDossie(dossie_id=dossie.id, mensagem_id=m.id, origem='whatsapp', tipo=m.tipo, texto=texto,
                                 natureza='prova' if m.tipo in ('imagem', 'doc') else 'relato', recebido_em=m.criado_em,
                                 arquivo_status='indisponivel' if com_arquivo else 'sem_arquivo', criado_por='whatsapp')
            db.add(reg)
            await db.flush()
            novos += 1
        elif not reg.texto and texto:                                # a transcrição chegou depois
            reg.texto, reg.analisado = texto, False
        await db.commit()                                            # não segura o banco durante o download
        if com_arquivo and reg.arquivo_status != 'guardado':
            dados = await asyncio.to_thread(_ler, m.midia_url)
            if dados and len(dados) <= MAX_BYTES:
                guardar(reg, dados, m.midia_url)
                if m.tipo == 'doc' and not reg.texto:
                    reg.texto = await asyncio.to_thread(_texto_do_doc, dados)
                await db.commit()
    return novos


async def analisar(db, dossie, limite=10):
    """Propõe fatos dos registros ainda não lidos. -> {'lidos', 'fatos', 'restam', 'ia'}"""
    if dossie.situacao != ATIVO:
        return {'lidos': 0, 'fatos': 0, 'restam': 0, 'ia': True}
    fila = [r for r in (await db.execute(select(RegistroDossie).where(
        RegistroDossie.dossie_id == dossie.id, RegistroDossie.analisado.is_(False)).order_by(RegistroDossie.id))).scalars()
        if len((r.texto or '').strip()) >= EX.MIN_TEXTO]
    lidos = fatos = 0
    for r in fila[:limite]:
        await db.commit()
        achados = await asyncio.to_thread(EX.extrair, r.texto, r.recebido_em)
        if achados is None:
            return {'lidos': lidos, 'fatos': fatos, 'restam': len(fila) - lidos, 'ia': False}
        # marca e grava juntos: se outra pessoa ou a rotina leu enquanto a IA respondia, não duplica os fatos
        meu = await db.execute(update(RegistroDossie).where(
            RegistroDossie.id == r.id, RegistroDossie.analisado.is_(False)).values(analisado=True))
        lidos += 1
        if not meu.rowcount:
            await db.rollback()
            continue
        for f in achados:
            db.add(FatoDossie(dossie_id=dossie.id, registro_id=r.id, status='sugerido', sugerido_por='ia', **f))
            fatos += 1
        await db.commit()
    return {'lidos': lidos, 'fatos': fatos, 'restam': len(fila) - lidos, 'ia': True}
