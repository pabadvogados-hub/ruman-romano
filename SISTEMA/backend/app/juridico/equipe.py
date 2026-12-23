# -*- coding: utf-8 -*-
"""Equipe do escritorio para o motor das tarefas, lida de juridico/equipe.json.

EQUIPE: chave (minuscula, sem acento) -> {'id', 'nome'}; inclui pessoas, papeis e apelidos.
pessoa_do_papel('revisora') -> {'id','nome'}. Ids podem vir do .env: ESC_USUARIO_ADVOGADA_ID etc.
"""
import json
import os
from pathlib import Path

ARQ = Path(__file__).resolve().parent / 'equipe.json'


def _carregar():
    try:
        cfg = json.loads(ARQ.read_text(encoding='utf-8'))
    except Exception:
        cfg = {'pessoas': {'titular': {'id': 1, 'nome': 'Titular'}, 'advogada': {'id': 2, 'nome': 'Advogada'},
                           'automacao': {'id': 3, 'nome': 'Assistente IA (automacao)'}},
               'papeis': {}, 'apelidos': {}}
    pessoas = {}
    for k, v in (cfg.get('pessoas') or {}).items():
        p = dict(v)
        env = os.getenv('ESC_USUARIO_%s_ID' % k.upper())
        if env and env.lstrip('-').isdigit():
            p['id'] = int(env)
        pessoas[k] = p
    equipe = dict(pessoas)
    for grupo in ('papeis', 'apelidos'):
        for k, alvo in (cfg.get(grupo) or {}).items():
            if alvo in pessoas:
                equipe.setdefault(k, pessoas[alvo])
    return pessoas, equipe, cfg.get('papeis') or {}


PESSOAS, EQUIPE, PAPEIS = _carregar()


def pessoa_do_papel(papel):
    chave = PAPEIS.get(papel, papel)
    return dict(PESSOAS.get(chave) or EQUIPE.get(chave) or {})


def chamado(nome):
    """Como a pessoa é chamada: 'Dra. Elaine Ruman' -> 'Dra. Elaine'; 'Ana Souza' -> 'Ana'."""
    p = str(nome or '').split()
    return ' '.join(p[:2] if p and p[0].lower().rstrip('.') in ('dr', 'dra') else p[:1])


def mesma_pessoa(nome, alvo):
    """O primeiro nome bate, com ou sem o título ('elaine', 'Dra. Elaine' e 'Dra. Elaine Ruman')."""
    def limpo(n):
        p = [x for x in str(n or '').lower().split() if x.rstrip('.') not in ('dr', 'dra')]
        return p[0] if p else ''
    return bool(limpo(nome)) and limpo(nome) == limpo(alvo)


def descricao():
    """O escritório em uma frase, para as instruções da IA."""
    e, d = PESSOAS.get('elaine') or {}, PESSOAS.get('daniel') or {}
    if not (e and d):
        return 'escritório de advocacia'
    com_oab = lambda p: p['nome'] + (' (%s)' % p['oab'] if p.get('oab') else '')
    return ('escritório de dois sócios: %s cuida de trabalhista (lado do trabalhador), previdenciário e '
            'salário-maternidade; %s cuida de bancário (lado do devedor) e alvará, e da operação jurídica'
            % (com_oab(e), com_oab(d)))


def primeiro_nome(papel):
    return chamado(pessoa_do_papel(papel).get('nome'))
