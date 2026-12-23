# -*- coding: utf-8 -*-
"""Texto marcado -> peça em .docx.

Marcações (a redatora escreve; ver agentes/base_redatora.md):
  [CONFERIR: x]          vermelho e negrito: fato sem documento no caso
  [PREENCHER: x]         amarelo: dado que não veio no caso
  [PENDENTE: x]          vermelho: dado que falta no cadastro (ex.: OAB do sócio)
  [IMAGEM: id | x0,y0,x1,y1]   recorte do anexo, no ponto do fato (frações 0 a 1)
  [JUR: n]               precedente da lista VERIFICADA (link clicável)
  [JURBUSCA: termo | tr] precedente NÃO verificado: vermelho com link de busca
Número de processo (CNJ) que não veio de precedente verificado vira [CONFERIR] automaticamente.

O cabeçalho e as margens vêm de formato.json, que é PROVISÓRIO: trocar pelo padrão extraído dos
documentos reais do escritório (ver DNA_ESCRITORIO.md) e pelo timbrado quando a Dra. Elaine mandar.
"""
import io
import json
import re
from pathlib import Path
from urllib.parse import quote_plus

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Cm, Pt, RGBColor

from . import equipe as EQ

AQUI = Path(__file__).resolve().parent
FORMATO = json.loads((AQUI / 'formato.json').read_text(encoding='utf-8'))

VERMELHO = RGBColor(0xB4, 0x23, 0x18)
AZUL = '1F4E9E'
MARCA = re.compile(r'\[(CONFERIR|PREENCHER|PENDENTE|IMAGEM|JURBUSCA|JUR)(?::\s*([^\]]*))?\]')
CNJ = re.compile(r'\b\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}\b')
SITE_TRIBUNAL = {'trt2': 'trt2.jus.br', 'tst': 'tst.jus.br', 'tjsp': 'tjsp.jus.br', 'trf3': 'trf3.jus.br',
                 'stj': 'stj.jus.br', 'stf': 'stf.jus.br'}
SOCIO_NOME = {'elaine': 'Dra. Elaine Ruman', 'daniel': 'Dr. Daniel Romano'}


def _contagem():
    return {'conferir': 0, 'preencher': 0, 'pendente': 0, 'imagens': 0, 'imagens_faltando': 0,
            'jur_verificada': 0, 'jur_busca': 0, 'jur_fora_da_lista': 0, 'cnj_sem_fonte': 0}


def _link(par, url, texto, cor=AZUL):
    """Hiperlink real do Word (relação externa no pacote), com o texto sublinhado."""
    rid = par.part.relate_to(url, RT.HYPERLINK, is_external=True)
    h = OxmlElement('w:hyperlink')
    h.set(qn('r:id'), rid)
    r = OxmlElement('w:r')
    rpr = OxmlElement('w:rPr')
    c = OxmlElement('w:color')
    c.set(qn('w:val'), cor)
    u = OxmlElement('w:u')
    u.set(qn('w:val'), 'single')
    rpr.append(c)
    rpr.append(u)
    r.append(rpr)
    t = OxmlElement('w:t')
    t.set(qn('xml:space'), 'preserve')
    t.text = texto
    r.append(t)
    h.append(r)
    par._p.append(h)


def _texto(par, txt, negrito=False, vermelho=False, marca=None):
    run = par.add_run(txt)
    run.bold = negrito or vermelho
    if vermelho:
        run.font.color.rgb = VERMELHO
    if marca == 'amarelo':
        run.font.highlight_color = WD_COLOR_INDEX.YELLOW
    return run


def _recorte(caminho, coords):
    """Recorta o anexo (PNG/JPG). Sem coordenadas, a página inteira. Devolve bytes PNG ou None."""
    from PIL import Image
    try:
        im = Image.open(caminho).convert('RGB')
    except Exception:
        return None
    if coords:
        w, h = im.size
        x0, y0, x1, y1 = [min(max(v, 0.0), 1.0) for v in coords]
        if x1 > x0 and y1 > y0:
            im = im.crop((int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h)))
    buf = io.BytesIO()
    im.save(buf, format='PNG')
    return buf.getvalue()


def _coords(texto):
    try:
        v = [float(x) for x in texto.split(',')]
        return v if len(v) == 4 else None
    except ValueError:
        return None


def _site_busca(termo, tribunal):
    dom = SITE_TRIBUNAL.get((tribunal or '').strip().lower())
    q = (('site:' + dom + ' ') if dom else '') + termo
    return 'https://www.google.com/search?q=' + quote_plus(q)


class _Montagem:
    def __init__(self, anexos, precedentes):
        self.anexos = anexos or {}                  # id -> caminho do arquivo (imagem)
        self.precedentes = precedentes or []        # verificados: {processo, orgao, data, link}
        self.cont = _contagem()
        self.processos = {p.get('processo', '') for p in self.precedentes}

    def preencher(self, par, linha):
        pos = 0
        for m in MARCA.finditer(linha):
            self._plano(par, linha[pos:m.start()])
            self._marca(par, m.group(1), (m.group(2) or '').strip())
            pos = m.end()
        self._plano(par, linha[pos:])

    def _plano(self, par, txt):
        if not txt:
            return
        pedacos = CNJ.split(txt)
        achados = CNJ.findall(txt)
        for i, p in enumerate(pedacos):
            if p:
                _texto(par, p)
            if i < len(achados):
                n = achados[i]
                if n in self.processos:
                    _texto(par, n)
                else:
                    self.cont['cnj_sem_fonte'] += 1
                    _texto(par, '[CONFERIR: número ' + n + ' sem fonte verificada]', vermelho=True)

    def _marca(self, par, tipo, conteudo):
        if tipo == 'CONFERIR':
            self.cont['conferir'] += 1
            _texto(par, '[CONFERIR: ' + conteudo + ']', vermelho=True)
        elif tipo == 'PREENCHER':
            self.cont['preencher'] += 1
            _texto(par, '[PREENCHER: ' + conteudo + ']', marca='amarelo')
        elif tipo == 'PENDENTE':
            self.cont['pendente'] += 1
            _texto(par, '[PENDENTE: ' + conteudo + ']', vermelho=True)
        elif tipo == 'IMAGEM':
            self._imagem(par, conteudo)
        elif tipo == 'JUR':
            self._jur(par, conteudo)
        elif tipo == 'JURBUSCA':
            termo, _, tribunal = conteudo.partition('|')
            termo, tribunal = termo.strip(), tribunal.strip()
            self.cont['jur_busca'] += 1
            _texto(par, '[JURISPRUDÊNCIA NÃO VERIFICADA: ' + termo + '] ', vermelho=True)
            _link(par, _site_busca(termo, tribunal), 'buscar no ' + (tribunal or 'tribunal') + ' (link de busca)',
                  cor='B42318')

    def _imagem(self, par, conteudo):
        ident, _, coords = conteudo.partition('|')
        ident = ident.strip()
        caminho = self.anexos.get(ident)
        png = _recorte(caminho, _coords(coords)) if caminho else None
        if not png:
            self.cont['imagens_faltando'] += 1
            _texto(par, '[CONFERIR: imagem do anexo ' + (ident or '?') + ' não encontrada]', vermelho=True)
            return
        self.cont['imagens'] += 1
        par.add_run().add_picture(io.BytesIO(png), width=Cm(FORMATO['largura_imagem_cm']))

    def _jur(self, par, conteudo):
        try:
            n = int(conteudo.strip())
        except ValueError:
            n = 0
        if not 1 <= n <= len(self.precedentes):
            self.cont['jur_fora_da_lista'] += 1
            _texto(par, '[CONFERIR: precedente ' + (conteudo or '?') + ' fora da lista verificada]', vermelho=True)
            return
        p = self.precedentes[n - 1]
        if not str(p.get('link', '')).startswith(('https://', 'http://')):
            self.cont['jur_fora_da_lista'] += 1
            _texto(par, '[CONFERIR: precedente sem link de fonte]', vermelho=True)
            return
        self.cont['jur_verificada'] += 1
        rotulo = ', '.join(x for x in (p.get('processo'), p.get('orgao'), p.get('data')) if x)
        _link(par, p['link'], rotulo or 'precedente verificado')


def _paragrafo(doc):
    par = doc.add_paragraph()
    pf = par.paragraph_format
    pf.line_spacing = FORMATO['entrelinha']
    pf.space_after = Pt(FORMATO.get('espaco_depois_pt', 6))
    return par


def _assinatura(doc, socio, mont):
    par = _paragrafo(doc)
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    par.paragraph_format.space_before = Pt(24)
    _texto(par, SOCIO_NOME.get(socio, '[PENDENTE: advogado responsável]'), negrito=True)
    par2 = _paragrafo(doc)
    par2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    oab = (EQ.PESSOAS.get(socio) or {}).get('oab', '').strip()
    if oab:
        _texto(par2, oab)
    else:
        mont.cont['pendente'] += 1
        _texto(par2, '[PENDENTE: OAB de ' + SOCIO_NOME.get(socio, 'advogado responsável') + ']', vermelho=True)


def montar(texto, socio, anexos=None, precedentes=None):
    """Devolve (bytes do .docx, contagem de marcações). Nada é enviado para fora: só monta o arquivo."""
    if socio not in SOCIO_NOME:
        raise ValueError('sócio responsável desconhecido')
    mont = _Montagem(anexos, precedentes)
    doc = Document()
    st = doc.styles['Normal']
    st.font.name = FORMATO['fonte']
    st.font.size = Pt(FORMATO['tamanho'])
    st.element.rPr.rFonts.set(qn('w:eastAsia'), FORMATO['fonte'])
    m = FORMATO['margens_cm']
    sec = doc.sections[0]
    sec.top_margin, sec.left_margin = Cm(m['sup']), Cm(m['esq'])
    sec.right_margin, sec.bottom_margin = Cm(m['dir']), Cm(m['inf'])
    cab = sec.header.paragraphs[0]
    _texto(cab, FORMATO['cabecalho'])
    cab.alignment = WD_ALIGN_PARAGRAPH.CENTER

    for linha in (texto or '').splitlines():
        linha = linha.rstrip()
        if not linha.strip():
            continue
        if linha.startswith('# '):
            par = _paragrafo(doc)
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
            mont.preencher(par, linha[2:].strip().upper())
            for r in par.runs:
                r.bold = True
        elif linha.startswith('## '):
            par = _paragrafo(doc)
            par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            mont.preencher(par, linha[3:].strip())
            for r in par.runs:
                r.bold = True
        else:
            par = _paragrafo(doc)
            par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            par.paragraph_format.first_line_indent = Cm(FORMATO['recuo_cm'])
            mont.preencher(par, linha.strip())
    _assinatura(doc, socio, mont)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue(), mont.cont
