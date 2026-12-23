# -*- coding: utf-8 -*-
"""Rascunhos que saem do relatorio (tarefa, pedido de documento, cobranca). Nenhum e enviado ou lancado aqui:
cada um fica 'rascunho' ate uma pessoa confirmar ou descartar. Cobranca so confirma quem tem acesso financeiro.
"""
from datetime import datetime

TIPOS = ('tarefa', 'pedido_documento', 'cobranca')


def de_relatorio(rel):
    out = []

    def add(tipo, texto):
        out.append({'idx': len(out), 'tipo': tipo, 'texto': texto, 'status': 'rascunho',
                    'confirmado_por': '', 'decidido_em': ''})

    for p in rel.get('proximos_passos', []):
        add('tarefa', p)
    for d in rel.get('documentos_pedidos', []):
        add('pedido_documento', 'Pedir ao cliente: ' + d)
    for c in rel.get('cobrancas', []):
        add('cobranca', c)
    return out


def decidir(rascunhos, idx, acao, quem, texto=None):
    """acao: 'confirmar' ou 'descartar'. Devolve a lista nova; erro se nao existe ou ja foi decidido."""
    if acao not in ('confirmar', 'descartar'):
        raise ValueError('acao invalida')
    novos = [dict(r) for r in rascunhos]
    alvo = next((r for r in novos if r['idx'] == idx), None)
    if alvo is None:
        raise KeyError('rascunho nao encontrado')
    if alvo['status'] != 'rascunho':
        raise ValueError('rascunho ja foi decidido')
    if texto and texto.strip():
        alvo['texto'] = texto.strip()[:600]
    alvo['status'] = 'confirmado' if acao == 'confirmar' else 'descartado'
    alvo['confirmado_por'] = quem
    alvo['decidido_em'] = datetime.utcnow().isoformat()
    return novos
