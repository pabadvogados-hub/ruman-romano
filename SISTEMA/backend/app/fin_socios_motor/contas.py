# -*- coding: utf-8 -*-
"""Qual conta do Asaas responde por cada área, e se a conta está ligada.

A área decide o sócio (app.nucleos.socio_da_area). A conta é do sócio. Quem pede uma cobrança
informa só a ÁREA; a conta sai daqui, nunca de um campo vindo da tela. Assim uma cobrança de
bancário não tem como nascer na conta da Dra. Elaine.
"""
from .. import nucleos as N

SOCIOS = (N.ELAINE, N.DANIEL)


def conta_da_area(chave_area) -> str:
    """'elaine' ou 'daniel' para uma área conhecida. Área desconhecida: erro, nunca conta padrão."""
    if not N.nucleo(chave_area):
        raise ValueError('área desconhecida: %r' % (chave_area,))
    return N.socio_da_area(chave_area)


def token_do_socio(socio) -> str:
    """ASAAS_API_TOKEN_ELAINE / _DANIEL. Usado só para saber se está conectado: nunca é exibido."""
    if socio not in SOCIOS:
        raise ValueError('sócio desconhecido: %r' % (socio,))
    return N.env_do_socio('ASAAS_API_TOKEN', socio)


def conectado(socio) -> bool:
    return bool(token_do_socio(socio))


def estado_das_contas() -> dict:
    """Para a tela: {socio: {'nome', 'conectado', 'areas'}}. Sem token, sem número."""
    return {
        s: {
            'nome': N.SOCIOS[s]['tratamento'],
            'conectado': conectado(s),
            'areas': [{'chave': c, 'rotulo': N.NUCLEOS[c].rotulo} for c in N.areas_do_socio(s)],
        }
        for s in SOCIOS
    }


def socio_do_usuario(usuario_id) -> str:
    """'elaine' / 'daniel' se o id do usuário é de um dos dois sócios (juridico/equipe.json); senão ''."""
    from ..juridico import equipe as EQ
    for s in SOCIOS:
        try:
            if int(EQ.PESSOAS.get(s, {}).get('id')) == int(usuario_id):
                return s
        except (TypeError, ValueError):
            continue
    return ''

