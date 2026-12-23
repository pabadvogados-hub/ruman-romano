# -*- coding: utf-8 -*-
"""Preve Sempre: plataforma de gestao de cobrancas (descontos e parcelas de previdenciario).

Situacao: viabilidade a confirmar. Ainda nao ha documentacao tecnica nem acesso de teste, e nao
foi confirmado se a plataforma oferece API para o desconto automatico de pagamentos.
Este modulo so informa a situacao. Nenhuma chamada e feita daqui.
"""
import os
import sys

try:
    import escritorio_config as _CFG
except Exception:      # chamado de fora de INTEGRACOES
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import escritorio_config as _CFG

CHAVE = 'prevsempre'
NOME = 'Preve Sempre (cobrancas)'
VARS_PREVISTAS = ('PREVSEMPRE_API_URL', 'PREVSEMPRE_API_TOKEN')


def status() -> dict:
    return {
        'chave': CHAVE,
        'nome': NOME,
        'situacao': 'depende_fornecedor',
        'faltando': [n for n in VARS_PREVISTAS if not _CFG.valor(n)],
        'detalhe': 'Viabilidade a confirmar: nao ha documentacao de API nem acesso de teste. '
                   'O desconto automatico de pagamentos depende do que a plataforma oferece.',
        'o_que_fazer': 'Pedir ao fornecedor a documentacao da API e uma conta de teste antes de contar com a integracao.',
    }
