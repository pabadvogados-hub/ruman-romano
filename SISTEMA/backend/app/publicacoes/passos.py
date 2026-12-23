# -*- coding: utf-8 -*-
"""Proximo passo, peca sugerida e prazo por tipo de publicacao (C1).

Conteudo juridico: tudo aqui e sugestao para o advogado conferir. A peca e so o NOME do tipo de peca,
nunca o texto. `prazo_dias` None = o prazo nao e fixo pela tipo e precisa ser lido no despacho.
"""
from . import classificador as C

PASSOS = {
    C.SENTENCA: {
        'proximo_passo': 'Ler a sentenca inteira, conferir o resultado e decidir sobre recurso dentro do prazo.',
        'peca_sugerida': 'Recurso (apelacao, recurso ordinario ou recurso inominado, conforme o ramo)',
        'prazo_dias': 'recurso',          # resolvido por ramo em prazo_recurso_dias()
        'prazo_recurso': {'civel': 15, 'federal': 15, 'trabalhista': 8, 'jec': 10, 'jef': 10},
        'base': {'civel': 'CPC art. 1.003, par. 5', 'federal': 'CPC art. 1.003, par. 5',
                 'trabalhista': 'CLT art. 895, I', 'jec': 'Lei 9.099/1995 art. 42', 'jef': 'Lei 10.259/2001 art. 5'},
        'agenda': False,
    },
    C.ATA: {
        'proximo_passo': 'Ler a ata, conferir o que foi combinado ou determinado e explicar ao cliente o que vem depois.',
        'peca_sugerida': '', 'prazo_dias': None, 'agenda': False,
    },
    C.AUDIENCIA: {
        'proximo_passo': 'Lançar a audiencia na agenda, avisar o cliente e preparar a pauta com a equipe.',
        'peca_sugerida': 'Rol de testemunhas ou documentos, se o despacho pedir', 'prazo_dias': None, 'agenda': True,
    },
    C.PERICIA: {
        'proximo_passo': 'Lançar a pericia na agenda, avisar o cliente e conferir o prazo de quesitos no despacho.',
        'peca_sugerida': 'Quesitos e indicacao de assistente tecnico', 'prazo_dias': None, 'agenda': True,
    },
    C.ANDAMENTO: {
        'proximo_passo': 'Ler o andamento e decidir se exige alguma providencia.',
        'peca_sugerida': '', 'prazo_dias': None, 'agenda': False,
    },
}


def passo_do(tipo: str) -> dict:
    return PASSOS.get(tipo, PASSOS[C.ANDAMENTO])


def prazo_recurso_dias(tipo: str, ramo: str):
    """Dias do recurso da sentenca pelo ramo; None quando o tipo nao tem prazo fixo."""
    p = passo_do(tipo)
    if p['prazo_dias'] != 'recurso':
        return None
    return p['prazo_recurso'].get(ramo, p['prazo_recurso']['civel'])


def fundamento_recurso(tipo: str, ramo: str) -> str:
    p = passo_do(tipo)
    if p['prazo_dias'] != 'recurso':
        return ''
    return p['base'].get(ramo, p['base']['civel']) + ' (conferir)'
