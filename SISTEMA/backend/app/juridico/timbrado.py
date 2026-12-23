# -*- coding: utf-8 -*-
"""Formatacao no TIMBRADO do Ruman & Romano Advogados (docx): formatar_no_timbrado().

Usado por juridico/intake_escritorio.py (ficha do cliente) e pela skill .claude/skills/timbrado.
Substitui o antigo juridico/peca_engine.py, que tambem gerava peca pela IA (motor antigo, removido).
Sem IA e sem API paga: so monta o .docx.
"""
import os
import re
from pathlib import Path


AQUI = Path(__file__).resolve().parent
DNA = AQUI / 'DNA_ESCRITORIO.md'
TIMBRADO = Path(os.getenv('ESC_TIMBRADO_DOCX') or (AQUI / 'modelos' / 'TIMBRADO.docx'))
MODELO = os.getenv('ESC_MODELO_PECA', 'claude-opus-5-5')
FONTE = os.getenv('ESC_FONTE_PECA', 'Verdana')
TAMANHO = float(os.getenv('ESC_TAMANHO_PECA') or '12')
ENTRELINHA = float(os.getenv('ESC_ENTRELINHA_PECA') or '1.5')
RECUO_CM = float(os.getenv('ESC_RECUO_PECA_CM') or '1.25')
# margens dos modelos da Dra. (3/3/2), com a inferior em 2,5 cm para nao invadir o rodape do timbrado
MARGENS_CM = {k: float(os.getenv('ESC_MARGEM_%s_CM' % k.upper()) or v)
              for k, v in (('sup', '3'), ('inf', '2.5'), ('esq', '3'), ('dir', '2'))}
from .equipe import pessoa_do_papel as _papel  # noqa: E402
_TIT = _papel('titular')
ADVOGADA = os.getenv('ESC_ADVOGADA_NOME') or re.sub(r'^Dra?\. ', '', _TIT.get('nome') or '').upper() or 'ADVOGADA TITULAR'
OAB = os.getenv('ESC_ADVOGADA_OAB') or _TIT.get('oab') or '[PREENCHER: OAB]'
AZUL_DOC = '0070C0'



def limpar(texto):
    t = (texto or '').replace('\r\n', '\n')
    t = re.sub(r'^\s*#+\s*', '', t, flags=re.M)
    t = t.replace('**', '')
    t = re.sub(r'^```\w*\s*$', '', t, flags=re.M)
    return re.sub(r'\n{3,}', '\n\n', t).strip()


MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro',
         'novembro', 'dezembro']


def data_extenso(d):
    return '%d de %s de %d' % (d.day, MESES[d.month - 1], d.year)


# ---------------------------------------------------------------- formatacao
_ENDERECAMENTO = re.compile(r'^(EXCELENT[IÍ]SSIM|ILUSTR[IÍ]SSIM|AO\s|AOS\s|À\s|AS\s|EGR[EÉ]GI|COLEND|MERIT[IÍ]SSIM)', re.I)
_PROCESSO = re.compile(r'^(Processo|Autos)\s*(n[º°o.]|número)', re.I)
_TITULO = re.compile(r'^[IVXL]+\s*[—–-]\s+\S')
_SUBTITULO = re.compile(r'^[IVXL]+(\.\d+)+\s*[—–-]\s+\S')
_ALINEA = re.compile(r'^(\[[^\]]{0,6}\]|[a-z]{1,2})\)\s')
_NUMERADO = re.compile(r'^\d{1,2}\.\s')
_PARTES = re.compile(r'^(Cliente|Área|Data|Recorrentes?|Recorrid[oa]s?(\(a\))?|Apelantes?|Apelad[oa]s?(\(a\))?|Processo de origem|Origem|'
                     r'Agravantes?|Agravad[oa]s?|Embargantes?|Embargad[oa]s?|Segurad[oa]|NB|Benefício)\s*:', re.I)
_FECHO = re.compile(r'^(Termos em que|Nestes termos|Pede deferimento)', re.I)
_DATA_LOCAL = re.compile(r"^[A-ZÀ-Ú][\wÀ-ú .'/-]{1,40}, (\d{1,2}º?|\[[^\]]+\]) de ([a-zç]+|\[[^\]]+\]) de (\d{4}|\[[^\]]+\])\.?$")
_OAB_LINHA = re.compile(r'^OAB/[A-Z]{2}\s*(n[º°o.]\s*)?\d{1,3}(\.\d{3})*$', re.I)
_TABELA = re.compile(r'\S\s*\|\s*\S.*\|')
_DESTAQUES = re.compile(r'(?P<doc>\bDOC\s?\d{2,3}\b)|(?P<marca>\[(?:PREENCHER|CONFERIR|ATENÇÃO|ATENCAO)[^\]]*\])')
_CAIXA_ALTA = re.compile(r"(?<![\wÀ-ú])((?:[A-ZÀ-Ý0-9][A-ZÀ-Ý0-9ºª().'/&-]*)(?:[ ]+(?:[–—-][ ]+)?[A-ZÀ-Ý0-9][A-ZÀ-Ý0-9ºª().'/&-]*)+)")


def _so_caixa_alta(s):
    letras = re.sub(r'[^A-Za-zÀ-ú]', '', s)
    return len(letras) > 3 and s.upper() == s


def _eh_titulo(p):  # compat: usado por quem importava daqui
    s = p.strip()
    return 3 < len(s) <= 160 and _so_caixa_alta(s) and not s.endswith((';', ','))


def _eh_rotulo(s):
    return (len(s) <= 80 and not s.endswith(('.', ';', ':', ',', '?', '!')) and ':' not in s and not _so_caixa_alta(s)
            and not _ALINEA.match(s) and not _NUMERADO.match(s) and len(s.split()) <= 10)


def _ajustar_marca_dagua(doc):
    """A folha timbrada vem como imagem no cabecalho centralizada na MARGEM; com margens assimetricas ela
    sairia deslocada. Passa a posicao para a PAGINA (centralizada), em todos os cabecalhos."""
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    vml = '{urn:schemas-microsoft-com:vml}shape'
    w10 = '{urn:schemas-microsoft-com:office:word}wrap'
    for rel in doc.part.rels.values():
        if rel.reltype not in (RT.HEADER, RT.FOOTER):
            continue
        el = rel.target_part.element
        for sh in el.iter(vml):
            st = sh.get('style') or ''
            st = re.sub(r'mso-position-horizontal-relative:\s*margin', 'mso-position-horizontal-relative:page', st)
            st = re.sub(r'mso-position-vertical-relative:\s*margin', 'mso-position-vertical-relative:page', st)
            st = re.sub(r'margin-(left|top):[^;]*;?', '', st)
            sh.set('style', st)
        for wr in el.iter(w10):
            for k in ('anchorx', 'anchory'):
                if wr.get(k) == 'margin':
                    wr.set(k, 'page')


def formatar_no_timbrado(texto, out_path, modelo=None):
    """Grava `texto` no timbrado do escritorio, no padrao do DNA/modelos da Dra. Devolve o caminho."""
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor

    base = Path(modelo or TIMBRADO)
    doc = Document(str(base)) if base.exists() else Document()
    corpo = doc.element.body
    for el in list(corpo):  # mantem cabecalho/rodape (sectPr), limpa o corpo do modelo
        if el.tag != qn('w:sectPr'):
            corpo.remove(el)
    for s in doc.sections:
        s.top_margin, s.bottom_margin = Cm(MARGENS_CM['sup']), Cm(MARGENS_CM['inf'])
        s.left_margin, s.right_margin = Cm(MARGENS_CM['esq']), Cm(MARGENS_CM['dir'])
    _ajustar_marca_dagua(doc)
    try:
        normal = next(st for st in doc.styles if st.type == 1 and (st.name or '').lower() == 'normal')
        normal.font.name, normal.font.size = FONTE, Pt(TAMANHO)
        normal.paragraph_format.line_spacing = ENTRELINHA
    except Exception:
        pass
    doc.core_properties.author = 'Ruman & Romano Advogados'
    doc.core_properties.last_modified_by = 'Ruman & Romano Advogados'

    def fonte(r, tam=None):
        r.font.name = FONTE
        r.font.size = Pt(tam or TAMANHO)
        rpr = r._element.get_or_add_rPr()
        rf = rpr.find(qn('w:rFonts'))
        if rf is None:
            rf = rpr.makeelement(qn('w:rFonts'), {})
            rpr.insert(0, rf)
        for k in ('w:ascii', 'w:hAnsi', 'w:cs', 'w:eastAsia'):
            rf.set(qn(k), FONTE)

    def escrever(p, txt, negrito=False, caixa_alta_negrito=False, tam=None):
        """Quebra o texto em runs: DOC01 negrito azul, [PREENCHER..] amarelo, nomes em CAIXA ALTA em negrito."""
        spans = []  # (ini, fim, tipo)
        for m in _DESTAQUES.finditer(txt):
            spans.append((m.start(), m.end(), 'doc' if m.group('doc') else 'marca'))
        if caixa_alta_negrito:
            for m in _CAIXA_ALTA.finditer(txt):
                trecho = m.group(1).strip(' -–—')
                if len(re.sub(r'[^A-ZÀ-Ý]', '', trecho)) < 6 or ADVOGADA in trecho or trecho.startswith('OAB'):
                    continue
                ini = m.start(1) + m.group(1).find(trecho)
                if not any(a < ini + len(trecho) and ini < b for a, b, _ in spans):
                    spans.append((ini, ini + len(trecho), 'caixa'))
        spans.sort()
        pos = 0
        pedacos = []
        for a, b, tipo in spans:
            if a > pos:
                pedacos.append((txt[pos:a], None))
            pedacos.append((txt[a:b], tipo))
            pos = b
        if pos < len(txt):
            pedacos.append((txt[pos:], None))
        for trecho, tipo in pedacos:
            r = p.add_run(trecho)
            fonte(r, tam)
            r.bold = negrito or tipo in ('doc', 'caixa')
            if tipo == 'doc':
                r.font.color.rgb = RGBColor.from_string(AZUL_DOC)
            elif tipo == 'marca':
                r.font.highlight_color = WD_COLOR_INDEX.YELLOW

    def par(txt, negrito=False, recuo=True, esq=0.0, alin=WD_ALIGN_PARAGRAPH.JUSTIFY, antes=0, depois=6,
            manter=False, caixa_alta_negrito=False):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.alignment = alin
        pf.first_line_indent = Cm(RECUO_CM) if recuo else Cm(0)
        pf.left_indent = Cm(esq)
        pf.line_spacing = ENTRELINHA
        pf.space_before = Pt(antes)
        pf.space_after = Pt(depois)
        if manter:
            pf.keep_with_next = True
        if txt:
            escrever(p, txt, negrito, caixa_alta_negrito)
        return p

    def tabela(linhas):
        rows = [[c.strip() for c in l.strip().strip('|').split('|')] for l in linhas]
        ncol = max(len(r) for r in rows)
        t = doc.add_table(rows=len(rows), cols=ncol)
        t.style = 'Table Grid' if 'Table Grid' in [s.name for s in doc.styles] else t.style
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, r in enumerate(rows):
            for j in range(ncol):
                cel = t.cell(i, j)
                cel.text = ''
                p = cel.paragraphs[0]
                p.paragraph_format.space_after = Pt(2)
                p.paragraph_format.line_spacing = 1.0
                escrever(p, r[j] if j < len(r) else '', negrito=(i == 0 or r[0].upper().startswith('TOTAL')), tam=TAMANHO - 2)
        _bordas(t)
        par('', recuo=False, depois=0)

    linhas = [l.strip() for l in limpar(texto).split('\n')]
    linhas = [l for l in linhas if l]
    estado = 'inicio'  # inicio -> cabecalho (enderecamento/processo) -> corpo
    i = 0
    ultimo_vazio = False
    while i < len(linhas):
        s = linhas[i]
        if _TABELA.search(s):
            grupo = []
            while i < len(linhas) and _TABELA.search(linhas[i]):
                if not re.fullmatch(r'[\s|:\-–—]+', linhas[i]):
                    grupo.append(linhas[i])
                i += 1
            if grupo:
                tabela(grupo)
            continue
        i += 1
        if s.upper() == ADVOGADA.upper():
            if not ultimo_vazio:
                par('', recuo=False, depois=0)
            par(s, negrito=True, recuo=False, alin=WD_ALIGN_PARAGRAPH.CENTER, depois=0, manter=True)
        elif _OAB_LINHA.match(s):
            par(s, recuo=False, alin=WD_ALIGN_PARAGRAPH.CENTER, depois=12)
        elif _DATA_LOCAL.match(s):
            par(s, recuo=False, alin=WD_ALIGN_PARAGRAPH.RIGHT, depois=6, manter=True)
        elif estado == 'inicio' and _so_caixa_alta(s):
            # enderecamento: negrito, sem recuo, espaco grande antes da qualificacao
            par(s, negrito=True, recuo=False, depois=48 if _ENDERECAMENTO.match(s) else 12)
            estado = 'cabecalho'
        elif estado in ('inicio', 'cabecalho') and _PROCESSO.match(s):
            par(s, negrito=True, recuo=False, depois=12)
            estado = 'cabecalho'
        elif estado == 'cabecalho' and len(s) > 120:
            # qualificacao / abertura: sem recuo, partes e nome da acao em negrito
            par(s, recuo=False, antes=0, depois=6, caixa_alta_negrito=True)
            estado = 'corpo'
        elif _SUBTITULO.match(s):
            par(s, negrito=True, recuo=False, antes=10, depois=6, manter=True)
            estado = 'corpo'
        elif _TITULO.match(s):
            par(s, negrito=True, recuo=False, antes=18, depois=10, manter=True)
            estado = 'corpo'
        elif _so_caixa_alta(s) and len(s) <= 220 and not s.endswith((';', ',')):
            # nome da acao em linha propria, "RAZOES DO RECURSO...", "EGREGIO TRIBUNAL..., COLENDA TURMA"
            par(s, negrito=True, recuo=False, alin=WD_ALIGN_PARAGRAPH.CENTER, antes=12, depois=12, manter=True)
            estado = 'corpo'
        elif _PARTES.match(s):
            par(s, recuo=False, depois=4)
        elif _ALINEA.match(s) or _NUMERADO.match(s):
            par(s, recuo=False, esq=RECUO_CM)
        elif _FECHO.match(s):
            par(s, depois=6, manter=True)
        elif _eh_rotulo(s) and estado == 'corpo':
            par(s, negrito=True, recuo=False, antes=6, depois=6, manter=True)
        else:
            par(s, caixa_alta_negrito=(estado == 'cabecalho'))
            estado = 'corpo'
        ultimo_vazio = False
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out))
    return str(out)


def _bordas(tabela):
    from docx.oxml.ns import qn
    tbl = tabela._tbl
    tblpr = tbl.tblPr
    b = tblpr.find(qn('w:tblBorders'))
    if b is None:
        b = tblpr.makeelement(qn('w:tblBorders'), {})
        tblpr.append(b)
    for lado in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        e = b.find(qn('w:' + lado))
        if e is None:
            e = b.makeelement(qn('w:' + lado), {})
            b.append(e)
        e.set(qn('w:val'), 'single')
        e.set(qn('w:sz'), '4')
        e.set(qn('w:color'), '7F7F7F')


