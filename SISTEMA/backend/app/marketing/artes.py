# -*- coding: utf-8 -*-
"""Artes do carrossel e do estático (JPEG 1080x1350) a partir do roteiro, com Pillow. Sem navegador e sem IA.

Cores e fonte no config/.env: MKT_COR_FUNDO, MKT_COR_TEXTO, MKT_COR_DESTAQUE, MKT_FONTE, MKT_FONTE_NEGRITO.
Sem configurar, sai em tons neutros: a identidade do escritório ainda não foi definida.
"""
import os
import re

L, A, M = 1080, 1350, 96
_SLIDE = re.compile(r'(?im)^\W*slide\s*(\d+)\W*(.*)$')
_FONTES = (('MKT_FONTE_NEGRITO', '/usr/share/fonts/truetype/montserrat/Montserrat-Bold.ttf',
            '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 'C:/Windows/Fonts/arialbd.ttf'),
           ('MKT_FONTE', '/usr/share/fonts/truetype/montserrat/Montserrat-Regular.ttf',
            '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 'C:/Windows/Fonts/arial.ttf'))


def slides_do_roteiro(roteiro, formato):
    """[(titulo, texto)]. Carrossel: blocos 'Slide N: título' + texto. Estático: primeira linha é o título."""
    texto = re.sub(r'[*_#`]+', '', roteiro or '').strip()
    if formato == 'estatico':
        linhas = [x.strip() for x in texto.splitlines() if x.strip()]
        return [(linhas[0], ' '.join(linhas[1:]))] if linhas else []
    marcas, saida = list(_SLIDE.finditer(texto)), []
    for i, m in enumerate(marcas):
        fim = marcas[i + 1].start() if i + 1 < len(marcas) else len(texto)
        titulo = m.group(2).strip(' :.-')
        linhas = [re.sub(r'(?i)^(t[ií]tulo|texto)\s*:\s*', '', x).strip()
                  for x in texto[m.end():fim].splitlines() if x.strip()]
        if not titulo and linhas:
            titulo = linhas.pop(0)
        if titulo or linhas:
            saida.append((titulo, ' '.join(linhas)))
    return saida


def _fonte(negrito, tam):
    from PIL import ImageFont
    env, *caminhos = _FONTES[0 if negrito else 1]
    for c in [os.getenv(env) or ''] + caminhos:
        if c and os.path.exists(c):
            return ImageFont.truetype(c, tam)
    raise ValueError('Nenhuma fonte encontrada no servidor. Informe MKT_FONTE e MKT_FONTE_NEGRITO.')


def _quebrar(d, texto, fonte, largura):
    linhas, atual = [], ''
    for p in texto.split():
        teste = (atual + ' ' + p).strip()
        if atual and d.textlength(teste, font=fonte) > largura:
            linhas.append(atual)
            atual = p
        else:
            atual = teste
    return linhas + ([atual] if atual else [])


def _caber(d, texto, negrito, maior, menor, altura):
    """Maior fonte em que o texto cabe na largura e na altura. Não cabe nem na menor: erro, nunca corte calado."""
    for tam in range(maior, menor - 1, -4):
        f = _fonte(negrito, tam)
        linhas = _quebrar(d, texto, f, L - 2 * M)
        if len(linhas) * tam * 1.3 <= altura and all(d.textlength(x, font=f) <= L - 2 * M for x in linhas):
            return f, linhas, int(tam * 1.3)
    raise ValueError('Texto longo demais para a arte: "%s...". Encurte o roteiro.' % texto[:40])


def desenhar(slides, assinatura, destino):
    """Grava os JPEGs pelo gerador `destino()` (caminho novo a cada chamada) e devolve os caminhos."""
    from PIL import Image, ImageDraw
    fundo = os.getenv('MKT_COR_FUNDO') or '#F4F4F2'
    cor = os.getenv('MKT_COR_TEXTO') or '#2F3336'
    destaque = os.getenv('MKT_COR_DESTAQUE') or '#6B7075'
    prontos, total = [], len(slides)
    for i, (titulo, texto) in enumerate(slides, 1):
        capa = i == 1
        im = Image.new('RGB', (L, A), cor if capa else fundo)
        d = ImageDraw.Draw(im)
        frente = fundo if capa else cor
        d.rectangle((M, 120, M + 90, 128), fill=destaque)
        blocos = []
        if titulo:
            blocos.append(_caber(d, titulo, True, 92 if capa else 68, 40, 560))
        if texto:
            blocos.append(_caber(d, texto, False, 48, 32, 480))
        y = max(190, (A - sum(len(x[1]) * x[2] for x in blocos) - 40 * (len(blocos) - 1)) // 2)
        for f, linhas, passo in blocos:
            for linha in linhas:
                d.text((M, y), linha, font=f, fill=frente)
                y += passo
            y += 40
        f = _fonte(False, 28)
        for k, linha in enumerate(assinatura):
            d.text((M, A - 130 + k * 38), linha, font=f, fill=frente)
        if total > 1:
            n = '%d/%d' % (i, total)
            d.text((L - M - d.textlength(n, font=f), A - 92), n, font=f, fill=frente)
        p = destino()
        im.save(p, 'JPEG', quality=92)
        prontos.append(p)
    return prontos
