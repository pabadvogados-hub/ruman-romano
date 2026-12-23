# -*- coding: utf-8 -*-
"""Como um número do painel nasce: sempre de uma lista. valor = len(itens), e a tela abre essa mesma lista.

`apuracao` é o dicionário que comercial.apurar e juridico.apurar devolvem:
  {chave: {'rotulo', 'itens', 'anterior' (lista ou None), 'tempo' (True só no tempo de resposta)}}
"""
from .. import nucleos as N
from .regras import estatisticas_horas


def filtrar(itens, area='', socio='', dono=None):
    """Mantém os itens da área e do sócio pedidos. `dono(item) -> bool` é o recorte de quem é da equipe."""
    saida = []
    for it in itens or ():
        if area and it.get('area') != area:
            continue
        if socio and it.get('socio') != socio:
            continue
        if dono is not None and not dono(it):
            continue
        saida.append(it)
    return saida


def lista(apuracao, chave, area='', socio='', dono=None, periodo='atual'):
    """Os itens exatos por trás de um número. periodo='anterior' abre a semana passada."""
    bruto = apuracao[chave]['itens' if periodo == 'atual' else 'anterior']
    return filtrar(bruto or [], area, socio, dono)


def resumo(apuracao, area='', socio='', dono=None):
    """Um número por indicador, com a sua lista (n), a semana anterior e o total por área."""
    saida = {}
    for chave, ind in apuracao.items():
        atual = filtrar(ind['itens'], area, socio, dono)
        ant = None
        if ind.get('anterior') is not None:
            ant = len(filtrar(ind['anterior'], area, socio, dono))
        bloco = {'chave': chave, 'rotulo': ind['rotulo'], 'n': len(atual), 'valor': len(atual),
                 'anterior': ant, 'por_area': {}}
        if ind.get('tempo'):
            media, mediana = estatisticas_horas([it['horas'] for it in atual if it.get('horas') is not None])
            bloco.update(valor=media, media_horas=media, mediana_horas=mediana)
        for a in N.ORDEM:
            bloco['por_area'][a] = len(filtrar(ind['itens'], a, socio, dono))
        saida[chave] = bloco
    return saida
