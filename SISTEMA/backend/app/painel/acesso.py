# -*- coding: utf-8 -*-
"""O que cada pessoa vê. Sócio vê tudo do escritório. Quem é da equipe vê só o que está no nome dela.

Dinheiro não entra neste painel em nenhum dos dois casos; a leitura financeira é do módulo fin_socios
(só sócio). Quem não é sócio nunca recebe o relatório semanal (ver routers/painel_areas.py).
"""
from .regras import sem_acento


def escopo(usuario_id, nome, email, ids_socios):
    """ids_socios: {'elaine': id_da_usuaria, 'daniel': id_do_usuario} (vem de juridico/equipe.json)."""
    socio = next((s for s, uid in ids_socios.items() if uid is not None and uid == usuario_id), '')
    if socio:
        return {'eh_socio': True, 'socio': socio, 'dono': None}
    return {'eh_socio': False, 'socio': '', 'dono': dono_de(nome, email)}


def dono_de(nome, email):
    """Predicado: o item é desta pessoa quando o responsável do item é o nome ou o e-mail dela."""
    mine = {sem_acento(nome), sem_acento(email)} - {''}

    def dono(item):
        return sem_acento(item.get('responsavel')) in mine
    return dono
