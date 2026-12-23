# -*- coding: utf-8 -*-
"""GERID (INSS): referencia para a leitura do sistema previdenciario. Protocolo DESLIGADO.

Referencia de estudo: C:/AUTOMAÇÕES CLIENTES/_BASE_PREV/LEIA-ME.md (so leitura, nao copiado aqui).
- Robo de leitura de outro escritorio: roda no Windows, faz login com certificado A3 e nunca protocola.
- Motor de protocolo de outro fornecedor: feito para Mac. Adaptar a guarda das senhas e o agendamento
  antes de usar; ainda nao foi decidido.

Regra de confianca: o protocolo no INSS so pode ser ligado se o escritorio pedir, com aprovacao humana
antes de qualquer envio. Sem GERID_PROTOCOLO_ON=1 no config/.env, este modulo nao protocola nada e nao
oferece nenhum botao de protocolo. Este arquivo nao tem funcao de protocolo de proposito.
"""
import os
import sys

try:
    import escritorio_config as _CFG
except Exception:      # chamado de fora de INTEGRACOES
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import escritorio_config as _CFG

CHAVE = 'gerid'
NOME = 'GERID (INSS)'


def protocolo_ligado() -> bool:
    return (_CFG.valor('GERID_PROTOCOLO_ON', '') or '').strip().lower() in ('1', 'true', 'sim', 'on')


def status() -> dict:
    return {
        'chave': CHAVE,
        'nome': NOME,
        'situacao': 'depende_fornecedor',
        'faltando': [],
        'protocolo': 'ligado' if protocolo_ligado() else 'desligado',
        'detalhe': 'Leitura do GERID depende do robo que o escritorio escolher para o Windows. '
                   'Protocolo no INSS desligado.',
        'o_que_fazer': 'Escolher o robo de leitura e decidir com os socios se o protocolo sera ligado.',
    }
