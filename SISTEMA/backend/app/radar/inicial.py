# -*- coding: utf-8 -*-
"""Leitura da inicial (PDF dos autos enviado na tela): separa as informacoes que o texto traz.

Nao baixa autos sozinho: baixar_autos() e o ponto de encaixe para quando houver credencial de acesso.
CPF nunca e extraido nem guardado. Quando o texto nao traz um dado, ele vai para 'pendencias'.
"""
import io
import re

from pypdf import PdfReader

PROCESSO = re.compile(r'\b\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}\b')
VALOR_CAUSA = re.compile(r'valor (?:da causa|dado a causa)[^R\d]{0,30}R\$\s*([\d.]+,\d{2})', re.I)
PLACA = re.compile(r'\b[A-Z]{3}[- ]?\d[A-Z0-9]\d{2}\b')
CONTRATO = re.compile(r'contrato(?:\s+n[ºo°.]*)?\s*(?:n[ºo°.]*\s*)?([\dA-Za-z./-]{5,30})', re.I)
DATA = re.compile(r'\b\d{2}/\d{2}/\d{4}\b')
AUTOR = re.compile(r'(?:AUTOR|REQUERENTE|EXEQUENTE)[A-Z()]*\s*:?\s*([^\n]{3,120}?)(?=\n|REU\b|R[ÉE]U\b|$)', re.I)
REU = re.compile(r'(?:R[ÉE]U|REQUERID[OA]|EXECUTAD[OA])[A-Z()]*\s*:?\s*([^\n]{3,120}?)(?=\n|$)', re.I)
MAX_PAGINAS = 200


def ler_pdf(conteudo: bytes) -> dict:
    """Texto das primeiras paginas. PDF digitalizado (sem texto) volta com texto vazio: precisa de OCR."""
    if not (conteudo or b'').lstrip().startswith(b'%PDF'):
        raise ValueError('O arquivo não é um PDF.')
    leitor = PdfReader(io.BytesIO(conteudo))
    if leitor.is_encrypted:
        try:
            leitor.decrypt('')
        except Exception:
            raise ValueError('O PDF está protegido por senha.')
    paginas = leitor.pages[:MAX_PAGINAS]
    texto = '\n'.join((p.extract_text() or '') for p in paginas)
    return {'texto': texto, 'paginas': len(leitor.pages)}


def extrair_campos(texto: str) -> dict:
    texto = texto or ''
    campos = {}
    pend = []
    m = PROCESSO.search(texto)
    campos['numero_processo'] = m.group(0) if m else ''
    if not m:
        pend.append('número do processo')
    v = VALOR_CAUSA.search(texto)
    campos['valor_causa'] = float(v.group(1).replace('.', '').replace(',', '.')) if v else None
    if not v:
        pend.append('valor da causa')
    a, r = AUTOR.search(texto), REU.search(texto)
    campos['autor'] = a.group(1).strip(' .') if a else ''
    campos['reu'] = r.group(1).strip(' .') if r else ''
    if not (campos['autor'] and campos['reu']):
        pend.append('partes (autor e réu)')
    c = CONTRATO.search(texto)
    campos['contrato'] = c.group(1).strip(' .') if c else ''
    if not c:
        pend.append('número do contrato')
    placas = []
    for p in PLACA.findall(texto):
        if p not in placas:
            placas.append(p)
    campos['placas'] = placas[:5]
    if not placas:
        pend.append('veículo (placa)')
    datas = sorted(set(DATA.findall(texto)), key=lambda d: (d[6:], d[3:5], d[:2]))
    campos['datas'] = datas[:12]
    if not texto.strip():
        pend.append('texto do PDF vazio (documento digitalizado: precisa de OCR)')
    campos['pendencias'] = pend
    return campos


def analisar_pdf(conteudo: bytes, numero_esperado: str = '') -> dict:
    lido = ler_pdf(conteudo)
    campos = extrair_campos(lido['texto'])
    campos['paginas'] = lido['paginas']
    if numero_esperado and campos['numero_processo'] and campos['numero_processo'] != numero_esperado:
        campos['pendencias'].append('número do processo no PDF é diferente do radar: conferir')
    return campos


def baixar_autos(numero_processo: str):
    """Ponto de encaixe: baixar os autos do tribunal exige credencial de acesso ainda nao configurada.

    Devolve None com o motivo, em vez de inventar um download.
    """
    return {'ok': False, 'motivo': 'Download automático dos autos depende de credencial de acesso aos autos, '
                                   'ainda não configurada. Envie o PDF da inicial pela tela.'}
