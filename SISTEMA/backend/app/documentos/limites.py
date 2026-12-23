# -*- coding: utf-8 -*-
"""Limite de tamanho por arquivo, por tribunal (C5).

Os valores abaixo NAO estao confirmados em ato vigente: as fontes encontradas conflitam e algumas sao antigas.
`confirmado` fica False ate alguem conferir o ato atual do tribunal; a tela mostra essa marca. Para trocar um
valor, edite esta tabela (um dono so) e marque `confirmado: True` com a data e a fonte.
"""

TABELA = {
    'TJSP': {
        'mb_por_arquivo': 30, 'confirmado': False,
        'fonte': 'Pagina de peticionamento do Juizado Especial (TJSP), sem data de vigencia. Consulta de 23/12/2026: '
                 'fontes secundarias dizem 10 MB no PJe e 10 a 30 MB no e-SAJ; nenhuma fonte oficial lida.',
        'obs': 'Valor do Juizado Especial. Conferir se vale para vara comum e para cada sistema (PJe, e-SAJ, eproc).',
    },
    'TRT2': {
        'mb_por_arquivo': 3, 'confirmado': False,
        'fonte': 'CSJT Ato 89 (PJe-JT): 3 MB por arquivo e 20 documentos por lote, segundo noticia do TST de '
                 '04/05/2017 (https://www.tst.jus.br/en/web/pje/). Consulta de 23/12/2026: vigencia atual no TRT2 nao confirmada.',
        'obs': 'Fonte de 2017. Conferir o limite exibido na tela de envio do PJe do TRT2 e o ato atual do CSJT.',
    },
    'TRF3': {
        'mb_por_arquivo': 10, 'confirmado': False,
        'fonte': 'FAQ do TRF3 e Resolucao PRES 482 (fontes secundarias, citadas em busca de 23/12/2026); '
                 'o site do TRF3 nao respondeu na consulta. Uma versao anterior do ato fixava 3 MB.',
        'obs': 'Conflito entre versoes do ato. Conferir o vigente no site do TRF3.',
    },
    'PADRAO': {
        'mb_por_arquivo': 1.5, 'confirmado': False,
        'fonte': 'Piso citado para os tribunais na Resolucao CNJ 185 (redacao dada pela Resolucao 656/2025), '
                 'segundo fonte secundaria; ato nao lido na consulta de 23/12/2026.',
        'obs': 'Usado quando o tribunal nao esta na tabela. Conservador de proposito.',
    },
}


def info(tribunal):
    """Dados do tribunal; tribunal fora da tabela cai no PADRAO (e avisa)."""
    chave = (tribunal or '').strip().upper()
    if chave in TABELA:
        return dict(TABELA[chave], tribunal=chave, fora_da_tabela=False)
    return dict(TABELA['PADRAO'], tribunal=chave or 'PADRAO', fora_da_tabela=True)


def limite_bytes(tribunal):
    return int(info(tribunal)['mb_por_arquivo'] * 1024 * 1024)
