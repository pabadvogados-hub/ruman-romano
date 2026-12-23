# -*- coding: utf-8 -*-
"""Extrai o perfil de estilo do escritório a partir de peças reais (.docx) entregues pelo escritório.

Não cria estilo: só mede o que já está nos documentos (fonte, tamanho, entrelinha, alinhamento, recuo,
margens, títulos em negrito, bloco de assinatura, cabeçalho). Quem decide o que vale é a advogada.

Uso (na pasta SISTEMA/backend), com a pasta de peças FORA do repositório:
    python -m app.juridico.extrair_dna "C:/caminho/pecas_reais" --saida "C:/caminho/perfil_dna.json"
O perfil NÃO é commitado com dados de cliente: só as medidas e o bloco de assinatura (que é do escritório).
"""
import argparse
import json
import statistics
from collections import Counter
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH

ALINHAMENTO = {WD_ALIGN_PARAGRAPH.JUSTIFY: 'justificado', WD_ALIGN_PARAGRAPH.CENTER: 'centro',
               WD_ALIGN_PARAGRAPH.LEFT: 'esquerda', WD_ALIGN_PARAGRAPH.RIGHT: 'direita', None: 'herdado'}


def _cm(v):
    return round(v.cm, 2) if v is not None else None


def _estilo_do_paragrafo(par, normal_fonte, normal_tam):
    fontes = [r.font.name for r in par.runs if r.font.name] or [normal_fonte]
    tams = [r.font.size.pt for r in par.runs if r.font.size] or [normal_tam]
    pf = par.paragraph_format
    return {
        'fonte': fontes[0], 'tamanho': tams[0],
        'alinhamento': ALINHAMENTO.get(par.alignment, 'outro'),
        'entrelinha': pf.line_spacing if isinstance(pf.line_spacing, float) else None,
        'recuo_primeira_cm': _cm(pf.first_line_indent),
        'negrito': bool(par.runs) and all(r.bold for r in par.runs if r.text.strip()),
    }


def perfil(arquivos):
    """Mede uma lista de .docx. Devolve um dicionário com as contagens e as medianas."""
    fontes, tamanhos, alinhas, recuos, entrelinhas = Counter(), Counter(), Counter(), [], []
    margens, cabecalhos, assinaturas, titulos = [], Counter(), [], Counter()
    pecas = 0
    for arq in arquivos:
        doc = Document(str(arq))
        pecas += 1
        normal = doc.styles['Normal']
        n_fonte = normal.font.name or 'herdado'
        n_tam = normal.font.size.pt if normal.font.size else None
        sec = doc.sections[0]
        margens.append({'sup': _cm(sec.top_margin), 'inf': _cm(sec.bottom_margin),
                        'esq': _cm(sec.left_margin), 'dir': _cm(sec.right_margin)})
        for cab in sec.header.paragraphs:
            if cab.text.strip():
                cabecalhos[cab.text.strip()[:120]] += 1
        pars = [p for p in doc.paragraphs if p.text.strip()]
        for p in pars:
            e = _estilo_do_paragrafo(p, n_fonte, n_tam)
            fontes[e['fonte']] += 1
            tamanhos[e['tamanho']] += 1
            alinhas[e['alinhamento']] += 1
            if e['recuo_primeira_cm'] is not None:
                recuos.append(e['recuo_primeira_cm'])
            if e['entrelinha']:
                entrelinhas.append(e['entrelinha'])
            if e['negrito'] and len(p.text) < 120:
                titulos[p.text.strip()] += 1
        # bloco de assinatura: as últimas linhas do documento (o escritório repete o mesmo texto)
        assinaturas.append([p.text.strip() for p in pars[-4:]])
    return {
        'pecas_lidas': pecas,
        'fonte_mais_usada': fontes.most_common(3),
        'tamanho_mais_usado': tamanhos.most_common(3),
        'alinhamento': dict(alinhas),
        'recuo_primeira_linha_cm_mediana': round(statistics.median(recuos), 2) if recuos else None,
        'entrelinha_mediana': round(statistics.median(entrelinhas), 2) if entrelinhas else None,
        'margens_cm_mediana': {k: statistics.median([m[k] for m in margens if m[k] is not None])
                               for k in ('sup', 'inf', 'esq', 'dir')} if margens else {},
        'cabecalhos_repetidos': [t for t, n in cabecalhos.most_common(5) if n >= 2],
        'titulos_em_negrito_mais_comuns': [t for t, n in titulos.most_common(15) if n >= 2],
        'bloco_final_mais_comum': Counter(tuple(a) for a in assinaturas).most_common(1)[0][0] if assinaturas else [],
    }


def main():
    ap = argparse.ArgumentParser(description='Mede o estilo de peças reais (.docx) do escritório.')
    ap.add_argument('pasta', help='pasta com os .docx de peças entregues (fora do repositório)')
    ap.add_argument('--saida', help='arquivo .json de saída (fora do repositório)')
    a = ap.parse_args()
    arquivos = sorted(Path(a.pasta).rglob('*.docx'))
    if len(arquivos) < 5:
        print('Atenção: %d peça(s). O DNA pede 5 a 10 peças reais; com menos, o perfil é fraco.' % len(arquivos))
    if not arquivos:
        raise SystemExit('Nenhum .docx encontrado.')
    dados = perfil(arquivos)
    texto = json.dumps(dados, ensure_ascii=False, indent=2)
    if a.saida:
        Path(a.saida).write_text(texto, encoding='utf-8')
        print('Perfil gravado em', a.saida)
    else:
        print(texto)


if __name__ == '__main__':
    main()
