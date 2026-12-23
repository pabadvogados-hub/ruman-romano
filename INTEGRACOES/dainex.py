# -*- coding: utf-8 -*-
"""DAINEX: unifica os WhatsApps deles num lugar so.

Situacao: a confirmar com o fornecedor. Na pesquisa de 23/12/2026 nao foi achada documentacao publica
de API da DAINEX. Por isso este arquivo so define a interface que o sistema usa e deixa os metodos
recusando chamada: nenhuma rota de envio ou leitura pode fingir que a DAINEX esta conectada.

Quando o fornecedor entregar a documentacao (base, autenticacao, listar conversas, ler mensagens,
enviar mensagem, webhook), implementar SO os metodos abaixo, com teste offline.
Variaveis previstas (ainda sem uso): DAINEX_API_URL, DAINEX_API_TOKEN.
"""
import os
import sys

try:
    import escritorio_config as _CFG
except Exception:      # chamado de fora de INTEGRACOES
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import escritorio_config as _CFG

CHAVE = 'dainex'
NOME = 'DAINEX (WhatsApps unificados)'
INTERFACE = ('listar_conversas', 'ler_mensagens', 'enviar_mensagem')
VARS_PREVISTAS = ('DAINEX_API_URL', 'DAINEX_API_TOKEN')


class NaoConfirmado(RuntimeError):
    """A operacao depende de documentacao do fornecedor que ainda nao foi recebida."""


def status() -> dict:
    return {
        'chave': CHAVE,
        'nome': NOME,
        'situacao': 'depende_fornecedor',
        'faltando': [n for n in VARS_PREVISTAS if not _CFG.valor(n)],
        'detalhe': 'Nao foi encontrada API publica da DAINEX. Sem documentacao, nada de WhatsApp '
                   'e lido ou enviado por ela.',
        'o_que_fazer': 'Pedir ao fornecedor a documentacao da API (base, autenticacao, mensagens e webhook).',
    }


def listar_conversas():
    raise NaoConfirmado('DAINEX: API a confirmar com o fornecedor.')


def ler_mensagens(conversa_id):
    raise NaoConfirmado('DAINEX: API a confirmar com o fornecedor.')


def enviar_mensagem(numero, texto):
    raise NaoConfirmado('DAINEX: API a confirmar com o fornecedor.')
