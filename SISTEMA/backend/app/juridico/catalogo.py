# -*- coding: utf-8 -*-
"""Catálogo fechado de peças por área e checklists de documentos.

Fonte: agentes_pecas.json (peças e variantes) e checklists_documentos.json. Peça fora da lista não é
gerada: `resolver()` levanta ValueError e a rota responde 400. Conferência: `python -m app.juridico.catalogo`
(na pasta SISTEMA/backend).
"""
import json
from pathlib import Path

from .. import nucleos as N

AQUI = Path(__file__).resolve().parent
PASTA_AGENTES = AQUI / 'agentes'
_PECAS = json.loads((AQUI / 'agentes_pecas.json').read_text(encoding='utf-8'))['areas']
_CHECK = json.loads((AQUI / 'checklists_documentos.json').read_text(encoding='utf-8'))['areas']
PECAS_POR_AREA = 5


def areas():
    return [{'id': k, 'nome': v['nome'], 'socio': v['socio'],
             'pecas': [_resumo_peca(p) for p in v['pecas']]} for k, v in _PECAS.items()]


def areas_ids():
    return list(_PECAS)


def existe_peca(area, peca_id):
    a = _PECAS.get(area) or {}
    return any(x['id'] == peca_id for x in a.get('pecas', []))


def _resumo_peca(p):
    return {'id': p['id'], 'nome': p['nome'], 'exige_variante': bool(p.get('exige_variante')),
            'rotulo_variante': p.get('rotulo_variante', ''),
            'variantes': [dict(v) for v in p.get('variantes', [])]}


def resolver(area, peca_id, variante=''):
    """Confere área, peça e variante na lista fechada. Devolve o dicionário da peça com o contexto."""
    a = _PECAS.get((area or '').strip())
    if not a:
        raise ValueError('Área desconhecida')
    p = next((x for x in a['pecas'] if x['id'] == (peca_id or '').strip()), None)
    if not p:
        raise ValueError('Peça fora da lista desta área')
    v = (variante or '').strip()
    if p.get('exige_variante'):
        if not any(x['id'] == v for x in p.get('variantes', [])):
            raise ValueError('Escolha a variante: %s' % p.get('rotulo_variante', 'tipo'))
        nome_var = next(x['nome'] for x in p['variantes'] if x['id'] == v)
    else:
        v, nome_var = '', ''
    return {'area': area, 'area_nome': a['nome'], 'socio': a['socio'], 'peca': p['id'], 'peca_nome': p['nome'],
            'variante': v, 'variante_nome': nome_var, 'esqueleto': list(p.get('esqueleto', [])),
            'conferir': list(p.get('conferir', [])), 'agente': a.get('agente', '')}


def checklist(area, peca_id=''):
    """Itens de documento da área e, se informada, da peça. Cada item: {item, pontos}."""
    c = _CHECK.get(area) or {}
    itens = list(c.get('base', []))
    if peca_id:
        itens += list((c.get('pecas') or {}).get(peca_id, []))
    return itens


def texto_agente(area):
    """Prompt da área (agentes/<area>.md) junto da redatora comum. Só lê arquivos do próprio catálogo."""
    a = _PECAS.get(area)
    if not a:
        return ''
    partes = []
    for nome in ('base_redatora.md', Path(a.get('agente', '')).name):
        arq = PASTA_AGENTES / nome
        if nome and arq.is_file():
            partes.append(arq.read_text(encoding='utf-8'))
    return '\n\n'.join(partes)


def conferir():
    """Lista de problemas do catálogo (vazia = ok)."""
    erros = []
    # imobiliário é a 2a etapa (fev/mar de 2027): não tem peças nesta entrega
    esperadas = set(N.NUCLEOS) - {N.IMOBILIARIO}
    if set(_PECAS) != esperadas:
        erros.append('áreas do catálogo %s diferem de nucleos %s' % (sorted(_PECAS), sorted(esperadas)))
    for k, a in _PECAS.items():
        ids = [p['id'] for p in a['pecas']]
        if len(a['pecas']) != PECAS_POR_AREA:
            erros.append('%s: %d peças (precisa de %d)' % (k, len(a['pecas']), PECAS_POR_AREA))
        if len(set(ids)) != len(ids):
            erros.append('%s: id de peça repetido' % k)
        if a.get('socio') not in ('elaine', 'daniel'):
            erros.append('%s: sócio responsável inválido' % k)
        if not (PASTA_AGENTES / Path(a.get('agente', '')).name).is_file():
            erros.append('%s: prompt do agente não existe' % k)
        for p in a['pecas']:
            if p.get('exige_variante') and not p.get('variantes'):
                erros.append('%s/%s: exige variante e não tem nenhuma' % (k, p['id']))
    if not (PASTA_AGENTES / 'base_redatora.md').is_file():
        erros.append('falta agentes/base_redatora.md')
    return erros


if __name__ == '__main__':
    import sys
    problemas = conferir()
    for e in problemas:
        print('ERRO:', e)
    print('catálogo: %d áreas, %d peças' % (len(_PECAS), sum(len(a['pecas']) for a in _PECAS.values())))
    sys.exit(1 if problemas else 0)
