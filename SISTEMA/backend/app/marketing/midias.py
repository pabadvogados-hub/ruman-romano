# -*- coding: utf-8 -*-
"""Arquivos das peças. Ficam num endereço público de nome aleatório porque a Meta baixa a mídia por link."""
import io
import os
import re
import uuid
from pathlib import Path

NOME = re.compile(r'^[0-9a-f]{32}\.(jpg|mp4)$')
MAX_IMAGEM, MAX_VIDEO, MAX_ITENS = 15 * 1024 * 1024, 100 * 1024 * 1024, 10


def pasta() -> Path:
    p = Path(os.getenv('ESC_MEDIA_DIR') or os.getenv('MEDIA_DIR') or '/opt/escritorio/media') / 'marketing'
    p.mkdir(parents=True, exist_ok=True)
    return p


def novo(ext):
    return pasta() / ('%s.%s' % (uuid.uuid4().hex, ext))


def caminho(nome):
    """Caminho do arquivo, ou None. Só aceita nome gerado aqui (nada de subir pasta)."""
    if not NOME.match(nome or ''):
        return None
    p = pasta() / nome
    return p if p.is_file() else None


def apagar(nomes):
    for n in nomes:
        p = caminho(n)
        if p:
            p.unlink(missing_ok=True)


def guardar(dados: bytes, formato):
    """Confere o conteúdo (não a extensão) e grava. Imagem vira JPEG, que é o que o Instagram aceita."""
    if formato == 'video':
        if len(dados) > MAX_VIDEO:
            raise ValueError('Vídeo acima de 100 MB.')
        if dados[4:8] != b'ftyp':
            raise ValueError('Envie o vídeo em MP4.')
        p = novo('mp4')
        p.write_bytes(dados)
        return p.name
    if len(dados) > MAX_IMAGEM:
        raise ValueError('Imagem acima de 15 MB.')
    from PIL import Image, ImageOps
    try:
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(dados))).convert('RGB')
    except Exception:
        raise ValueError('Arquivo de imagem inválido. Use JPG ou PNG.')
    if not 0.79 <= im.width / im.height <= 1.92:
        raise ValueError('Proporção fora do que o Instagram aceita. Use 1080x1350 (4:5) ou quadrada.')
    im.thumbnail((1440, 1800))
    p = novo('jpg')
    im.save(p, 'JPEG', quality=92)
    return p.name


def url_publica(nome):
    base = (os.getenv('PUBLIC_BASE_URL') or '').strip().rstrip('/')
    if not base.startswith('https://'):
        raise ValueError('Falta PUBLIC_BASE_URL (endereço https do sistema) no config/.env.')
    return '%s/media/marketing/%s' % (base, nome)
