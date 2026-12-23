# -*- coding: utf-8 -*-
"""Melhor horario por canal, so com dado real de publicacoes ja feitas.

Sem numero minimo de publicacoes medidas, a resposta e "ainda nao ha dado": nada de horario chutado.
"""
from collections import defaultdict

MINIMO_PUBLICACOES = 10          # abaixo disso, a media por horario e ruido
MINIMO_POR_HORARIO = 2


def engajamento(pub):
    """(curtidas + comentarios + salvamentos) / alcance. None se faltar alcance ou alguma metrica."""
    if not pub.get('alcance'):
        return None
    partes = [pub.get(k) for k in ('curtidas', 'comentarios', 'salvamentos')]
    if any(p is None for p in partes):
        return None
    return round(sum(partes) / pub['alcance'] * 100, 2)


def melhores_horarios(publicacoes, canal):
    """publicacoes: dicts com canal, horario_publicacao (HH:MM), alcance, curtidas, comentarios, salvamentos."""
    medidas = [p for p in publicacoes if p.get('canal') == canal and p.get('horario_publicacao')
               and engajamento(p) is not None]
    if len(medidas) < MINIMO_PUBLICACOES:
        return {'sem_dado': True, 'canal': canal, 'medidas': len(medidas), 'faltam': MINIMO_PUBLICACOES - len(medidas),
                'faixas': [], 'explicacao': 'Ainda nao ha publicacoes medidas suficientes neste canal. '
                                            'Publique, registre as metricas e o horario, e a sugestao aparece aqui.'}
    grupos = defaultdict(list)
    for p in medidas:
        grupos[p['horario_publicacao'][:2] + ':00'].append(engajamento(p))
    faixas = [{'hora': h, 'publicacoes': len(v), 'engajamento_medio': round(sum(v) / len(v), 2)}
              for h, v in grupos.items() if len(v) >= MINIMO_POR_HORARIO]
    faixas.sort(key=lambda f: -f['engajamento_medio'])
    return {'sem_dado': not faixas, 'canal': canal, 'medidas': len(medidas), 'faltam': 0, 'faixas': faixas,
            'explicacao': ('Media de engajamento por faixa de horario, so com horas que tiveram pelo menos '
                           '%d publicacoes.' % MINIMO_POR_HORARIO) if faixas else
            'Cada horario tem menos de %d publicacoes: ainda nao da para comparar.' % MINIMO_POR_HORARIO}
