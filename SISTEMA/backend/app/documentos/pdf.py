# -*- coding: utf-8 -*-
"""Fotos e prints viram PDF legivel; PDFs acima do limite do tribunal sao divididos por pagina.

Nada aqui altera o original: os bytes de entrada ficam intactos, o resultado e sempre um arquivo novo.
"""
import io

from PIL import Image
from pypdf import PdfReader, PdfWriter

EXT_IMAGEM = ('.jpg', '.jpeg', '.png', '.webp', '.bmp', '.gif')
LADOS = (2000, 1400, 1000)   # tentativas de compressao, da melhor para a mais leve
MIN_LADO_LEGIVEL = 500


def e_imagem(nome):
    return (nome or '').lower().endswith(EXT_IMAGEM)


def e_pdf(nome):
    return (nome or '').lower().endswith('.pdf')


def abrir_imagem(dados):
    """Abre a imagem ou levanta ValueError (formato nao suportado, ex.: HEIC sem plugin)."""
    try:
        im = Image.open(io.BytesIO(dados))
        im.load()
    except Exception as e:
        raise ValueError('imagem nao pode ser aberta: %s' % e.__class__.__name__)
    return im.convert('RGB')


def avaliar_imagem(dados):
    """Sinais de ilegibilidade. Devolve lista de textos (vazia = nada a sinalizar)."""
    im = abrir_imagem(dados)
    sinais = []
    if min(im.size) < MIN_LADO_LEGIVEL:
        sinais.append('imagem pequena (%dx%d): pode estar ilegivel' % im.size)
    cinza = im.convert('L')
    desvio = _desvio(cinza)
    if desvio < 18:
        sinais.append('pouco contraste: pode estar escura, clara ou embaçada')
    return sinais


def _desvio(im_l):
    px = list(im_l.resize((64, 64)).getdata())
    media = sum(px) / len(px)
    return (sum((p - media) ** 2 for p in px) / len(px)) ** 0.5


def imagem_para_pagina(im, lado_max):
    """Uma imagem vira um PDF de uma pagina, reduzida ao lado maximo informado."""
    copia = im.copy()
    copia.thumbnail((lado_max, lado_max))
    b = io.BytesIO()
    copia.save(b, 'PDF', resolution=150.0)
    return b.getvalue()


def _mesclar(partes):
    w = PdfWriter()
    for p in partes:
        w.append(PdfReader(io.BytesIO(p)))
    b = io.BytesIO()
    w.write(b)
    return b.getvalue()


def dividir_por_limite(paginas, limite):
    """paginas: lista de PDFs de uma pagina. Agrupa em partes que nao passam do limite.
    Pagina sozinha acima do limite vira parte propria: quem chama deve sinalizar (`acima_do_limite`)."""
    partes, atual = [], []
    for p in paginas:
        tentativa = _mesclar(atual + [p]) if atual else p
        if atual and len(tentativa) > limite:
            partes.append(_mesclar(atual))
            atual = [p]
        else:
            atual.append(p)
    if atual:
        partes.append(_mesclar(atual) if len(atual) > 1 else atual[0])
    return partes


def imagens_em_pdf(imagens, limite):
    """Junta imagens (objetos PIL) num PDF, comprimindo aos poucos ate caber no limite.

    -> {'partes': [bytes], 'paginas': n, 'acima_do_limite': bool, 'lado_usado': int}
    """
    melhor = None
    for lado in LADOS:
        paginas = [imagem_para_pagina(im, lado) for im in imagens]
        partes = dividir_por_limite(paginas, limite)
        melhor = {'partes': partes, 'paginas': len(paginas), 'lado_usado': lado}
        if len(partes) == 1:
            break
    melhor['acima_do_limite'] = any(len(p) > limite for p in melhor['partes'])
    return melhor


def pdf_em_partes(dados, limite):
    """PDF pronto: se cabe no limite, volta igual; senao divide por pagina sem recomprimir."""
    if len(dados) <= limite:
        return {'partes': [dados], 'paginas': len(PdfReader(io.BytesIO(dados)).pages), 'acima_do_limite': False}
    leitor = PdfReader(io.BytesIO(dados))
    paginas = []
    for pg in leitor.pages:
        w = PdfWriter()
        w.add_page(pg)
        b = io.BytesIO()
        w.write(b)
        paginas.append(b.getvalue())
    partes = dividir_por_limite(paginas, limite)
    return {'partes': partes, 'paginas': len(paginas),
            'acima_do_limite': any(len(p) > limite for p in partes)}


def texto_do_pdf(dados, max_paginas=3):
    """Texto das primeiras paginas (vazio se for digitalizacao sem camada de texto)."""
    try:
        leitor = PdfReader(io.BytesIO(dados))
        return '\n'.join((pg.extract_text() or '') for pg in leitor.pages[:max_paginas])
    except Exception:
        return ''
