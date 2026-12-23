# -*- coding: utf-8 -*-
"""Relatorio estruturado a partir da transcricao. Quem estrutura e a IA pela assinatura (claude_plano).

Sem IA, nada e inventado: o relatorio volta vazio com a pendencia escrita, e uma pessoa preenche.
"""
from datetime import datetime

LISTAS = ('combinados', 'proximos_passos', 'documentos_pedidos', 'cobrancas', 'pendencias')
MAX_ITENS = 30

PROMPT_SISTEMA = """Voce organiza a transcricao de uma ligacao ou reuniao de um escritorio de advocacia.
Responda SOMENTE um objeto JSON com as chaves:
- dados: objeto com os dados da pessoa que aparecerem (nome, telefone, empresa, assunto); so o que foi dito;
- combinados: lista de frases curtas do que ficou combinado;
- proximos_passos: lista de tarefas que alguem da equipe precisa fazer;
- documentos_pedidos: lista de documentos que a pessoa precisa enviar;
- cobrancas: lista de cobrancas ou pagamentos combinados (so se a conversa tratou disso);
- pendencias: lista do que ficou confuso ou nao foi dito.
Nao invente nada. Nao cite preco, honorario, percentual nem prazo de lei. Se faltar informacao, use pendencias."""


def _vazio(motivo):
    return {'dados': {}, 'combinados': [], 'proximos_passos': [], 'documentos_pedidos': [], 'cobrancas': [],
            'pendencias': [motivo], 'ia': False, 'gerado_em': datetime.utcnow().isoformat()}


def normalizar(bruto):
    """Limpa a resposta da IA: so texto, listas curtas, dados so com valores em texto."""
    dados = bruto.get('dados') if isinstance(bruto.get('dados'), dict) else {}
    out = {'dados': {str(k)[:40]: str(v)[:200] for k, v in list(dados.items())[:12] if str(v).strip()}}
    for chave in LISTAS:
        itens = bruto.get(chave) if isinstance(bruto.get(chave), list) else []
        out[chave] = [str(x).strip()[:300] for x in itens if str(x).strip()][:MAX_ITENS]
    out['ia'] = True
    out['gerado_em'] = datetime.utcnow().isoformat()
    return out


def gerar(texto, area):
    texto = (texto or '').strip()
    if not texto:
        return _vazio('Sem transcricao: relatorio nao gerado')
    try:
        from .. import claude_plano
        bruto = claude_plano.perguntar_json(texto[:60000], system=PROMPT_SISTEMA, origem='reunioes-' + area)
    except Exception:
        bruto = None
    if not isinstance(bruto, dict):
        return _vazio('IA indisponivel: uma pessoa preenche o relatorio a partir da transcricao')
    return normalizar(bruto)
