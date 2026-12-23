# -*- coding: utf-8 -*-
"""Painel por área (D1), operação nova x anterior (D2) e relatório semanal (D3).

Toda rota exige login. Quem não é sócio vê só os itens que estão no nome dela (painel/acesso.py).
O relatório semanal é só para sócio e aqui só se monta o texto: o envio é do SYNC, com chave ligada.
Todo número vem com `n` (tamanho da lista) e /lista devolve essa mesma lista.
"""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from .. import nucleos as N
from ..database import get_db, Usuario
from ..deps import usuario_atual
from ..juridico import equipe as EQ
from ..painel import acesso, leitura, numeros as NU, relatorio, regras as R

router = APIRouter(prefix='/api/painel-areas', tags=['painel-areas'])

GRUPOS = ('comercial', 'juridico')
Socio = Literal['', 'elaine', 'daniel']
Periodo = Literal['atual', 'anterior']


def _ids_socios():
    return {s: EQ.PESSOAS.get(s, {}).get('id') for s in (N.ELAINE, N.DANIEL)}


def _escopo(user: Usuario):
    return acesso.escopo(user.id, user.nome, user.email, _ids_socios())


def _area_valida(area):
    if area and area not in N.NUCLEOS:
        raise HTTPException(400, 'Área desconhecida')
    return area


@router.get('/resumo')
async def resumo(dias: int = Query(7, ge=1, le=31), area: str = Query(''), socio: Socio = Query(''),
                 user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    esc = _escopo(user)
    ap = await leitura.apurar_tudo(db, dias=dias)
    _area_valida(area)
    socio_filtro = socio if esc['eh_socio'] else ''
    filtros = dict(area=area, socio=socio_filtro, dono=esc['dono'])
    res = {
        'escopo': {'eh_socio': esc['eh_socio'], 'socio': esc['socio']},
        'semana': {'dias': dias,
                   'atual': _periodo(R.janelas(ap['hoje'], dias)[0]),
                   'anterior': _periodo(R.janelas(ap['hoje'], dias)[1])},
        'comercial': NU.resumo(ap['comercial'], **filtros),
        'juridico': NU.resumo(ap['juridico'], **filtros),
        'areas': [{'chave': n.chave, 'rotulo': n.rotulo, 'socio': n.socio, 'ligada': N.ligado(n.chave)}
                  for n in (N.NUCLEOS[c] for c in N.ORDEM)],
    }
    total = sum(b['n'] for g in ('comercial', 'juridico') for b in res[g].values())
    res['vazio'] = total == 0
    return res


@router.get('/lista')
async def lista(grupo: Literal['comercial', 'juridico'], indicador: str, dias: int = Query(7, ge=1, le=31),
                area: str = Query(''), socio: Socio = Query(''), periodo: Periodo = Query('atual'),
                user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    esc = _escopo(user)
    ap = await leitura.apurar_tudo(db, dias=dias)
    apuracao = ap[grupo]
    if indicador not in apuracao:
        raise HTTPException(404, 'Indicador desconhecido')
    if periodo == 'anterior' and apuracao[indicador]['anterior'] is None:
        raise HTTPException(400, 'Este número não tem semana anterior para comparar')
    _area_valida(area)
    itens = NU.lista(apuracao, indicador, area=area, socio=socio if esc['eh_socio'] else '',
                     dono=esc['dono'], periodo=periodo)
    return {'grupo': grupo, 'indicador': indicador, 'rotulo': apuracao[indicador]['rotulo'],
            'periodo': periodo, 'n': len(itens), 'itens': itens}


@router.get('/relatorio')
async def relatorio_semanal(socio: Literal['elaine', 'daniel'], dias: int = Query(7, ge=1, le=31),
                            user: Usuario = Depends(usuario_atual), db: AsyncSession = Depends(get_db)):
    """Texto do relatório de um sócio. Só sócio lê; nada é enviado daqui."""
    if not _escopo(user)['eh_socio']:
        raise HTTPException(403, 'O relatório semanal é só para os sócios')
    ap = await leitura.apurar_tudo(db, dias=dias)
    return {'socio': socio, 'texto': relatorio.montar(socio, ap, ap['hoje'], dias)}


def _periodo(janela):
    return [janela[0].isoformat(), janela[1].isoformat()]
