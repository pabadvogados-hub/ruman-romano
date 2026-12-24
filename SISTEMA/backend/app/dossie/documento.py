# -*- coding: utf-8 -*-
"""Dossiê em Word (uso interno, para inicial e perícia) e pacote .zip com os originais e a lista de conferência."""
import io
import zipfile

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from .. import nucleos as N
from ..juridico.documento import FORMATO
from . import direitos as DR
from .captura import pasta
from .extracao import BRT, CATEGORIAS
from .lacunas import data_br, tem_prova

TIPO = {'texto': 'Mensagem', 'audio': 'Áudio', 'imagem': 'Foto ou print', 'doc': 'Documento', 'video': 'Vídeo'}
FICTICIO = 'CASO FICTÍCIO DE DEMONSTRAÇÃO. Nenhuma pessoa, empresa ou documento é real.'


def hora_br(quando):
    from datetime import timezone
    return quando.replace(tzinfo=timezone.utc).astimezone(BRT).strftime('%d/%m/%Y %H:%M') if quando else ''


def _tabela(doc, cabecalho, linhas, larguras):
    t = doc.add_table(rows=1, cols=len(cabecalho))
    t.style = 'Table Grid'
    t.autofit = False
    for col, larg in zip(t.columns, larguras):
        col.width = Cm(larg)
    for linha, valores in [(t.rows[0], cabecalho)] + [(t.add_row(), v) for v in linhas]:
        for cel, valor, larg in zip(linha.cells, valores, larguras):
            cel.width = Cm(larg)
            par = cel.paragraphs[0]
            par.paragraph_format.space_after = Pt(2)
            r = par.add_run(str(valor))
            r.font.size = Pt(9)
            r.bold = valores is cabecalho
    marca = t.rows[0]._tr.get_or_add_trPr()
    marca.append(marca.makeelement(qn('w:tblHeader'), {}))       # repete o cabeçalho em cada página
    doc.add_paragraph()


def montar(dossie, fatos, registros, lacunas, possibilidades):
    """fatos: só confirmados. Devolve os bytes do .docx."""
    doc = Document()
    st = doc.styles['Normal']
    st.font.name, st.font.size = FORMATO['fonte'], Pt(11)
    st.element.rPr.rFonts.set(qn('w:eastAsia'), FORMATO['fonte'])
    m, sec = FORMATO['margens_cm'], doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.top_margin, sec.left_margin = Cm(m['sup']), Cm(m['esq'])
    sec.right_margin, sec.bottom_margin = Cm(m['dir']), Cm(m['inf'])
    cab = sec.header.paragraphs[0]
    cab.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cab.add_run(FICTICIO if dossie.demonstracao else FORMATO['cabecalho'])

    def titulo(txt):
        par = doc.add_paragraph()
        par.paragraph_format.space_before = Pt(10)
        par.paragraph_format.keep_with_next = True
        par.add_run(txt).bold = True

    def texto(txt, estilo=None):
        par = doc.add_paragraph(style=estilo)
        par.paragraph_format.space_after = Pt(4)
        par.add_run(txt)

    par = doc.add_paragraph()
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = par.add_run('DOSSIÊ DO CASO')
    r.bold, r.font.size = True, Pt(14)
    texto('Cliente: %s' % dossie.cliente_nome)
    texto('Área: %s' % N.nucleo(dossie.area).rotulo)
    texto('Autorização do cliente: %s, %s' % (hora_br(dossie.autorizado_em) or 'não registrada',
                                             dossie.autorizacao_como or 'sem descrição'))
    texto('Uso interno e sigiloso. Contém relato do cliente, a conferir antes de usar em peça ou perícia.')

    por_id = {x.id: x for x in registros}
    titulo('1. Linha do tempo')
    if not fatos:
        texto('Nenhum fato confirmado.')
    else:
        linhas = []
        for f in fatos:
            fala = '\n"%s"' % f['trecho'] if f['trecho'] else ''
            viu = '\nQuem viu ou participou: %s' % f['pessoas'] if f['pessoas'] else ''
            provas = ', '.join('nº %d' % i for i in f['provas'] if i in por_id)
            origem = 'registro nº %d' % f['registro_id'] if f['registro_id'] in por_id else 'incluído pela equipe'
            linhas.append((data_br(f['data'], f['precisao']) + ('\n(data deduzida)' if f['data_deduzida'] else ''),
                           '%s: %s%s%s' % (CATEGORIAS[f['categoria']], f['descricao'], fala, viu),
                           (provas if tem_prova(f) else 'só relato') + '\n(%s)' % origem))
        _tabela(doc, ('Data', 'Fato e trecho literal', 'Prova'), linhas, (2.6, 10, 3.4))

    titulo('2. O que ainda falta')
    for x in lacunas:
        texto('%s. %s' % (x['titulo'], x['texto']), 'List Bullet')
    if not lacunas:
        texto('Nenhuma lacuna apontada pelas regras do sistema. Isso não dispensa a conferência do advogado.')

    titulo('3. Possibilidades confirmadas para estudo')
    for p in possibilidades:
        texto('%s (%s). A verificar: %s.' % (DR.titulo(p.chave), N.nucleo(p.area).rotulo,
                                             '; '.join(DR.verificar(p.chave)).lower()), 'List Bullet')
    if not possibilidades:
        texto('Nenhuma possibilidade confirmada por advogado até agora.')

    titulo('4. Registros recebidos')
    if registros:
        _tabela(doc, ('Nº', 'Recebido em', 'Tipo', 'Descrição', 'SHA-256 do arquivo'),
                [(x.id, hora_br(x.recebido_em), TIPO.get(x.tipo, x.tipo), x.rotulo or (x.texto or '')[:120] or '-',
                  x.sha256 or ('arquivo não recuperado' if x.arquivo_status == 'indisponivel' else '-'))
                 for x in registros], (1.2, 2.8, 2.2, 5.3, 4.5))
    texto('O código SHA-256 permite conferir que o arquivo é o mesmo que entrou no sistema. Ele não comprova autoria, '
          'data de criação nem veracidade.')
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def pacote(dossie, docx, registros, leituras=()):
    """.zip: dossiê, originais numerados, transcrições e lista SHA-256."""
    buf, lista = io.BytesIO(), []
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('Dossie.docx', docx)
        for r in registros:
            if r.arquivo_status == 'guardado':
                p = pasta(r.dossie_id) / r.arquivo
                if p.is_file():
                    z.write(p, 'Originais/%s' % r.arquivo)
                    lista.append('%s  Originais/%s' % (r.sha256, r.arquivo))
                else:
                    lista.append('ARQUIVO AUSENTE NO SERVIDOR: registro %d' % r.id)
        z.writestr('Relatos.txt', '\n\n'.join(
            'Registro nº %d | %s | %s\n%s' % (r.id, hora_br(r.recebido_em), TIPO.get(r.tipo, r.tipo), r.texto)
            for r in registros if r.texto))
        if leituras:
            z.writestr('Texto_lido_das_imagens.txt', 'Copiado pela IA. Conferir com a imagem original.\n\n' + '\n\n'.join(
                'Registro nº %d\n%s' % (x.registro_id, x.texto) for x in leituras if x.texto))
        z.writestr('Conferencia_SHA256.txt', '\n'.join(lista) or 'Sem arquivos.')
    return buf.getvalue()
