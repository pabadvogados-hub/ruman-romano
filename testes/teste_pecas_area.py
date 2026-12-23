# -*- coding: utf-8 -*-
"""Teste offline das peças por área: catálogo, .docx gerado (marcações, links, imagem) e permissões da API.

Sem rede e sem IA de verdade: a redação e a busca são trocadas por respostas fixas.
Rodar a partir da raiz:  python -X utf8 testes/teste_pecas_area.py
"""
import asyncio
import io
import os
import sys
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _apoio import app_teste, ok, fim, PASTA, BACK  # noqa: E402  (ajusta sys.path e o banco de teste)

os.environ['ESC_PECAS_DIR'] = PASTA
os.environ['ESC_CLAUDE_PONTE'] = 'http://127.0.0.1:9'   # IA indisponível de verdade (conexão recusada)

from PIL import Image  # noqa: E402
from docx import Document  # noqa: E402
from docx.shared import Cm, Pt, RGBColor  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.opc.constants import RELATIONSHIP_TYPE as RT  # noqa: E402

from app.juridico import catalogo as CAT  # noqa: E402
from app.juridico import documento as DOC  # noqa: E402
from app.juridico import redacao as RED  # noqa: E402

VERM = RGBColor(0xB4, 0x23, 0x18)
LINK_FAKE = 'https://jurisprudencias.exemplo.test/decisao/123'
CNJ_FAKE = '0000000-00.0000.0.00.0000'


def png_teste(tam=(200, 100)):
    im = Image.new('RGB', tam, (200, 30, 30))
    buf = io.BytesIO()
    im.save(buf, format='PNG')
    return buf.getvalue()


def texto_vermelho(par, trecho):
    return any(trecho in r.text and r.font.color.rgb == VERM for r in par.runs)


def paragrafos_com(doc, trecho):
    return [p for p in doc.paragraphs if trecho in p.text]


def links(doc):
    out = []
    for h in doc.element.body.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}hyperlink'):
        rid = h.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')
        out.append((doc.part.rels[rid].target_ref, ''.join(t.text or '' for t in h.iter(
            '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t'))))
    return out


def secao_catalogo():
    print('Catálogo')
    ok(CAT.conferir() == [], 'catálogo sem erro de conferência')
    areas = CAT.areas()
    ok(len(areas) == 5, 'cinco áreas (maternidade, previdenciário, trabalhista, bancário, alvará)')
    ok(all(len(a['pecas']) == 5 for a in areas), 'cinco peças por área')
    ok(all(a['socio'] in ('elaine', 'daniel') for a in areas), 'cada área tem sócio responsável')
    r = CAT.resolver('bancario', 'embargos_execucao')
    ok(r['socio'] == 'daniel' and r['variante'] == '', 'peça sem variante resolve')
    for area, peca, var in (('bancario', 'peca_que_nao_existe', ''), ('trabalhista', 'purgacao_mora', ''),
                            ('bancario', 'revisional_bancaria', ''), ('bancario', 'revisional_bancaria', 'x')):
        try:
            CAT.resolver(area, peca, var)
            ok(False, 'peça fora da lista recusada: %s/%s/%s' % (area, peca, var))
        except ValueError:
            ok(True, 'peça fora da lista ou variante inválida recusada: %s/%s/%s' % (area, peca, var))
    ok(CAT.checklist('alvara', 'alvara_levantamento'), 'checklist da peça devolve itens')


def secao_documento():
    print('Documento .docx')
    png = png_teste()
    img_path = Path(PASTA) / 'recorte_teste.png'
    img_path.write_bytes(png)
    rec = DOC._recorte(str(img_path), [0, 0, 0.5, 0.5])
    ok(Image.open(io.BytesIO(rec)).size == (100, 50), 'recorte de imagem respeita a fração (100x50)')
    ok(Image.open(io.BytesIO(DOC._recorte(str(img_path), None))).size == (200, 100), 'sem recorte, página inteira')

    texto = '\n'.join([
        '# AÇÃO DE TESTE',
        '## I - DOS FATOS',
        'A parte assinou o contrato em [CONFERIR: data da assinatura].',
        'Endereço do autor: [PREENCHER: endereço completo].',
        'Prova do contrato: [IMAGEM: img1 | 0,0,0.5,0.5]',
        'Tese com precedente verificado [JUR: 1].',
        'Tese sem precedente verificado [JURBUSCA: capitalização de juros | tjsp].',
        'Citação inventada de precedente [JUR: 9].',
        'Imagem não enviada: [IMAGEM: naoexiste].',
        'Processo citado sem fonte: ' + CNJ_FAKE + '.',
        'Nestes termos, pede deferimento.',
    ])
    precedentes = [{'processo': 'PROC-TESTE-1', 'orgao': 'Turma de teste', 'data': '01/01/2025',
                    'link': LINK_FAKE, 'trecho': ''}]
    dados, cont = DOC.montar(texto, 'daniel', anexos={'img1': str(img_path)}, precedentes=precedentes)
    arq = Path(PASTA) / 'peca_teste.docx'
    arq.write_bytes(dados)
    doc = Document(str(arq))   # o .docx gerado abre no python-docx (pacote válido)

    ok(bool(paragrafos_com(doc, 'AÇÃO DE TESTE')), 'título principal presente')
    par = paragrafos_com(doc, 'data da assinatura')[0]
    ok(texto_vermelho(par, '[CONFERIR: data da assinatura]'), 'CONFERIR aparece em vermelho')
    par = paragrafos_com(doc, 'endereço completo')[0]
    ok(any('endereço completo' in r.text and r.font.highlight_color is not None for r in par.runs),
       'PREENCHER aparece destacado')
    ls = links(doc)
    ok(any(t == LINK_FAKE and 'PROC-TESTE-1' in txt for t, txt in ls), 'precedente verificado vira hiperlink')
    ok(any('tjsp.jus.br' in unquote(t) and t.startswith('https://www.google.com/search') for t, _ in ls),
       'precedente não verificado leva a link de busca do tribunal')
    ok(any(texto_vermelho(p, '[JURISPRUDÊNCIA NÃO VERIFICADA') for p in doc.paragraphs),
       'precedente não verificado aparece em vermelho')
    ok(len(doc.inline_shapes) == 1, 'uma imagem recortada inserida (a que não existe vira CONFERIR)')
    ok(bool(paragrafos_com(doc, '[CONFERIR: imagem do anexo naoexiste')), 'imagem inexistente marcada')
    ok(bool(paragrafos_com(doc, '[CONFERIR: precedente 9 fora da lista')), 'número de precedente fora da lista marcado')
    ok(bool(paragrafos_com(doc, 'sem fonte verificada')), 'número de processo sem fonte marcado')
    ok(any('PENDENTE' in p.text and 'OAB' in p.text for p in doc.paragraphs),
       'OAB do Dr. Daniel fica como pendência em vermelho')
    ok(cont['conferir'] == 1 and cont['preencher'] == 1 and cont['imagens'] == 1 and cont['imagens_faltando'] == 1
       and cont['jur_verificada'] == 1 and cont['jur_busca'] == 1 and cont['jur_fora_da_lista'] == 1
       and cont['cnj_sem_fonte'] == 1, 'contagem de marcações confere')

    dados_e, _ = DOC.montar('# PETIÇÃO\nTexto.\n', 'elaine', anexos={}, precedentes=[])
    doc_e = Document(io.BytesIO(dados_e))
    ok(any('OAB/SP 176.468' in p.text for p in doc_e.paragraphs), 'assinatura da Dra. Elaine com OAB do cadastro')
    ok(not any('PENDENTE' in p.text for p in doc_e.paragraphs), 'sem pendência quando a OAB existe')


def secao_api(c, admin_h):
    print('API e permissões')
    from seed_admin import criar_ou_atualizar
    from app.security import criar_token
    asyncio.run(criar_ou_atualizar('Outra Pessoa', 'outra@teste.local', 'senha-de-teste-456', papel='usuario'))
    outra_h = {'Authorization': 'Bearer %s' % criar_token('outra@teste.local', 'usuario', 'Outra Pessoa')}
    base = '/api/pecas-area'
    corpo_gerar = {'area': 'bancario', 'peca': 'embargos_execucao', 'caso': {'fatos': 'x'}}

    ok(c.get(base + '/areas').status_code == 401, 'areas sem login: 401')
    ok(c.post(base + '/gerar', json=corpo_gerar).status_code == 401, 'gerar sem login: 401')
    ok(c.get(base + '/pecas/x/download').status_code == 401, 'download sem login: 401')
    ok(c.post(base + '/upload', files={'arquivo': ('a.png', png_teste(), 'image/png')}).status_code == 401,
       'upload sem login: 401')

    r = c.get(base + '/areas', headers=admin_h)
    ok(r.status_code == 200 and len(r.json()['areas']) == 5, 'areas com login: 200 com cinco áreas')
    ok(c.post(base + '/gerar', json={'area': 'imobiliario', 'peca': 'x'}, headers=admin_h).status_code == 400,
       'área fora do catálogo: 400')
    ok(c.post(base + '/gerar', json={'area': 'bancario', 'peca': 'purgacao_mora_inexistente'},
              headers=admin_h).status_code == 400, 'peça fora da lista: 400')
    ok(c.post(base + '/gerar', json={'area': 'bancario', 'peca': 'revisional_bancaria'},
              headers=admin_h).status_code == 400, 'variante obrigatória ausente: 400')
    ok(c.post(base + '/upload', files={'arquivo': ('virus.exe', b'MZ', 'application/octet-stream')},
              headers=admin_h).status_code == 400, 'tipo de arquivo não aceito: 400')

    up = c.post(base + '/upload', files={'arquivo': ('contrato.png', png_teste(), 'image/png')}, headers=admin_h)
    ok(up.status_code == 200 and up.json()['tipo'] == 'imagem', 'upload de imagem pelo dono: 200')
    anexo = up.json()['id']
    ok(c.post(base + '/gerar', json=dict(corpo_gerar, anexos=[{'id': anexo}]), headers=outra_h).status_code == 404,
       'outra pessoa não usa anexo alheio: 404')
    ok(c.get(base + '/uploads/%s' % anexo, headers=admin_h).status_code == 200, 'pré-visualização do dono: 200')
    ok(c.get(base + '/uploads/%s' % anexo, headers=outra_h).status_code == 404, 'pré-visualização alheia: 404')
    ok(c.post(base + '/gerar', json=dict(corpo_gerar, anexos=[{'id': anexo, 'recorte': [0, 0, 2, 1]}]),
              headers=admin_h).status_code == 422, 'recorte fora de 0 a 1: 422')

    # IA fora do ar: nada é gerado e a resposta diz isso
    antes = len(list((Path(PASTA) / 'pecas_area' / 'pecas').glob('*.docx')))
    r = c.post(base + '/gerar', json=dict(corpo_gerar, anexos=[{'id': anexo}]), headers=admin_h)
    ok(r.status_code == 503, 'IA indisponível: 503 e nada inventado')
    ok(len(list((Path(PASTA) / 'pecas_area' / 'pecas').glob('*.docx'))) == antes, 'IA indisponível não grava .docx')

    # IA e busca simuladas, para passar pela rota inteira
    RED.redigir = lambda resolvido, caso, anexos, precedentes: (
        '# AÇÃO DE EMBARGOS À EXECUÇÃO\n'
        'Fato com prova: [IMAGEM: %s]\n'
        'Tese: [JUR: 1]. Fato sem prova: [CONFERIR: valor do débito].\n' % anexo)
    RED.buscar_precedentes = lambda area, termo: [{'process_number': 'PROC-TESTE-2', 'adjudicating_body': 'Turma',
                                                    'publication_date': '02/02/2025', 'url': LINK_FAKE,
                                                    'excerpt': 'trecho de teste'}]
    b = c.post(base + '/jurisprudencia/buscar', json={'area': 'bancario', 'termo': 'embargos teste'},
               headers=admin_h)
    ok(b.status_code == 200 and b.json()['itens'][0]['n'] == 1, 'busca devolve itens numerados')
    busca = b.json()['busca']
    ok(c.post(base + '/jurisprudencia/buscar', json={'area': 'bancario', 'termo': 'abc'},
              headers=outra_h).status_code == 200, 'busca por outra pessoa também é do dono dela')
    ok(c.post(base + '/gerar', json=dict(corpo_gerar, precedentes=[{'busca': busca, 'n': 1}]),
              headers=outra_h).status_code == 400, 'busca alheia não entra na peça: 400')
    ok(c.post(base + '/gerar', json=dict(corpo_gerar, precedentes=[{'busca': busca, 'n': 5}]),
              headers=admin_h).status_code == 400, 'precedente que não existe na busca: 400')

    r = c.post(base + '/gerar', json=dict(corpo_gerar, anexos=[{'id': anexo, 'recorte': [0, 0, 0.5, 1]}],
                                          precedentes=[{'busca': busca, 'n': 1}]), headers=admin_h)
    ok(r.status_code == 200, 'peça gerada com IA simulada: 200')
    j = r.json()
    ok(j['status'] == 'aguardando_revisao' and j['revisao_humana'] is True, 'peça sai aguardando revisão humana')
    ok(j['contagem']['imagens'] == 1 and j['contagem']['jur_verificada'] == 1, 'contagem da peça: imagem e precedente')
    ok(j['pendencias'] >= 2, 'pendências somam o que falta conferir (CONFERIR e OAB)')
    pid = j['id']

    d = c.get(base + '/pecas/%s/download' % pid, headers=admin_h)
    ok(d.status_code == 200 and d.content[:2] == b'PK', 'download do .docx pelo dono: 200 e arquivo Word')
    doc = Document(io.BytesIO(d.content))
    ok(len(doc.inline_shapes) == 1, 'o .docx baixado tem a imagem recortada')
    forma = doc.inline_shapes[0]
    ok(abs(forma.width / forma.height - 1.0) < 0.02, 'recorte da equipe (metade da largura) vale sobre o do modelo')
    ok(any(t == LINK_FAKE for t, _ in links(doc)), 'o .docx baixado tem o precedente clicável')
    ok(c.get(base + '/pecas/%s/download' % pid, headers=outra_h).status_code == 404,
       'outra pessoa não baixa a peça: 404')
    ok(c.get(base + '/pecas/%s' % pid, headers=outra_h).status_code == 404, 'outra pessoa não vê o texto: 404')
    ok(any(i['id'] == pid for i in c.get(base + '/pecas', headers=admin_h).json()['itens']),
       'lista do dono traz a peça')
    ok(c.get(base + '/pecas', headers=outra_h).json()['itens'] == [], 'lista de outra pessoa não traz peça alheia')


def secao_dna():
    print('Extração do DNA (perfil de estilo a partir de .docx)')
    from app.juridico import extrair_dna as X
    pasta = Path(PASTA) / 'pecas_reais_teste'
    pasta.mkdir(exist_ok=True)
    arquivos = []
    for i in range(3):
        d = Document()
        d.styles['Normal'].font.name = 'Garamond'
        d.styles['Normal'].font.size = Pt(12)
        d.add_paragraph('TITULO DE TESTE %d' % i).runs[0].bold = True
        par = d.add_paragraph('Corpo do texto de teste sem dado real.')
        par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        par.paragraph_format.first_line_indent = Cm(2)
        par.paragraph_format.line_spacing = 1.5
        d.add_paragraph('Assinatura de teste')
        arq = pasta / ('peca_%d.docx' % i)
        d.save(str(arq))
        arquivos.append(arq)
    dados = X.perfil(arquivos)
    ok(dados['pecas_lidas'] == 3, 'lê as três peças')
    ok(dados['fonte_mais_usada'][0][0] == 'Garamond', 'mede a fonte usada')
    ok(dados['alinhamento'].get('justificado', 0) >= 3, 'mede o alinhamento')
    ok(dados['recuo_primeira_linha_cm_mediana'] == 2.0, 'mede o recuo da primeira linha')
    ok(dados['entrelinha_mediana'] == 1.5, 'mede a entrelinha')
    ok('TITULO DE TESTE 0' not in dados['titulos_em_negrito_mais_comuns'], 'títulos comuns só entram se repetidos')


if __name__ == '__main__':
    secao_catalogo()
    secao_documento()
    secao_dna()
    with app_teste() as (cliente, admin_h):
        secao_api(cliente, admin_h)
    fim()
