# -*- coding: utf-8 -*-
"""Regras do radar, todas puras (sem rede, sem banco), para o teste rodar offline.

Estimativas por palavra-chave: fase, sem advogado e tipo de parte saem do texto publicado.
Quem decide e a equipe, conferindo nos autos antes de qualquer contato.
"""
import re
import unicodedata
from collections import defaultdict

# (rotulo, urgencia 0-3, padrao) - a primeira que casar vence; urgencia -1 = encerrado (fica fora)
FASES = [
    ('encerrado', -1, r'extin[cç][aã]o|extingo|arquiv|desist[eê]ncia|homologo o acordo|acordo homologado|tr[aâ]nsito em julgado'),
    ('veículo apreendido', 3, r'auto de (busca e )?apreens[aã]o|(foi|fora|restou|ja) apreendido|apreens[aã]o (foi )?(cumprida|realizada)|mandado cumprido|cumprido o mandado|bem foi apreendido'),
    ('liminar deferida', 3, r'defiro (a |o pedido de )?liminar|liminar(mente)? deferid|deferi?(mento)? da liminar|expe[cç]a-se mandado de busca'),
    ('citação / prazo de defesa', 2, r'cita[cç][aã]o|cite-se|citado|prazo para (contesta|defesa|embargos|pagamento)|purga[cç][aã]o da mora|purgar a mora'),
    ('penhora / bloqueio', 2, r'penhora|sisbajud|bacenjud|bloqueio de (valores|ativos)|renajud|restri[cç][aã]o'),
    ('sentença', 1, r'senten[cç]a|julgo procedente|julgo improcedente'),
    ('andamento', 1, r'.'),
]

# Bancos e financeiras (autor). Lista publica de nomes; o match e por palavra inteira.
CREDORES = re.compile(
    r'\b(banco|bco|financeira|financiamento|cr[eé]dito|leasing|cons[oó]rcio|cooperativa de cr[eé]dito|'
    r'aymor[eé]|santander|bradesco|ita[uú]|caixa econ|votorantim|\bbv\b|omni|pan\b|safra|daycoval|'
    r'sicoob|sicredi|bmg|agibank|crefisa|portoseg|porto seguro|rci brasil|toyota|honda|yamaha|volkswagen|'
    r'mercedes|gm\b|chevrolet|psa|stellantis|fiat|hyundai|creditas|banrisul|mercantil|sofisa|digimais|'
    r'losango|itaucard|hipercard|dibens|bancoob|cetelem|paran[aá] banco)\b', re.I)

PESSOA_JURIDICA = re.compile(r'(\bltda\b|\beireli\b|\bs\s*/\s*a\b|\bs\.\s*a\.?|\bme\b|\bepp\b|\bcia\b|\bcompanhia\b|'
                             r'\bbanco\b|\bcomercio\b|\bservicos\b|\bindustria\b|\bempreendimentos\b)')

# Processo em segredo de justica nao entra no radar, em nenhum caso.
SEGREDO = re.compile(r'segredo de justi[cç]a|sob sigilo|em sigilo|processo sigiloso|sigilosos?', re.I)

VALOR_CAUSA = re.compile(r'valor (?:da causa|dado a causa|total da causa|do d[eé]bito|da d[ií]vida|atualizado)'
                         r'[^R\d]{0,40}R\$\s*([\d.]+,\d{2})', re.I)
COMARCA = re.compile(r'comarca (?:de|do|da|dos|das) ([^,;\-\n\(\)]+)', re.I)


def sem_acento(s):
    return unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()


def eh_segredo(item):
    """Publicacao marcada como segredo ou com a palavra no texto: fica de fora."""
    if any(v is True and 'segredo' in str(k).lower() for k, v in item.items()):
        return True
    return bool(SEGREDO.search(item.get('texto') or ''))


def banco_de(nome):
    return bool(CREDORES.search(nome or ''))


def pessoa_de(nome):
    """'juridica' (empresa) | 'fisica' (pessoa natural) | 'indefinida' (sem nome ou sem sinal claro)."""
    n = sem_acento(nome).strip()
    if not n:
        return 'indefinida'
    if PESSOA_JURIDICA.search(n) or banco_de(n):
        return 'juridica'
    return 'fisica'


def fase(texto):
    t = sem_acento(texto)
    for rotulo, urg, padrao in FASES:
        if re.search(sem_acento(padrao), t):
            return rotulo, urg
    return 'andamento', 1


def valor_causa(texto):
    """Valor so quando o texto traz 'valor da causa' (ou equivalente) com R$. Sem isso, None."""
    m = VALOR_CAUSA.search(texto or '')
    if not m:
        return None
    return float(m.group(1).replace('.', '').replace(',', '.'))


def comarca_de(orgao):
    m = COMARCA.search(orgao or '')
    return m.group(1).strip() if m else ''


def tipo_de(classe, texto):
    t = sem_acento(classe + ' ' + (texto or '')[:400])
    if 'apreens' in t:
        return 'busca_apreensao'
    if 'execu' in t:
        return 'execucao'
    return 'outro'


def _partes_do_texto(texto):
    """'AUTOR: Banco X S/A - REU: Fulano' dentro do texto publicado (quando o DJEN nao traz as partes)."""
    autor = re.search(r'(?:AUTOR|REQUERENTE|EXEQUENTE|CREDOR)[A-Z()]*\s*:\s*(.+?)(?:\s+-\s+|\s{2,}|REU|R[ÉE]U|REQUERID|EXECUTAD|$)', texto or '')
    reu = re.search(r'(?:R[ÉE]U|REQUERID[OA]|EXECUTAD[OA]|DEVEDOR)[A-Z()]*\s*:\s*(.+?)(?:\s+-\s+|\s{2,}|ADV|$)', texto or '')
    return (autor.group(1).strip(' .') if autor else ''), (reu.group(1).strip(' .') if reu else '')


def _advogados_de_banco(itens):
    """OAB em 3 ou mais processos do lote: advogado de massa (do banco), nao do devedor."""
    por_oab = defaultdict(set)
    for it in itens:
        for a in it.get('destinatarioadvogados') or []:
            adv = a.get('advogado') or {}
            por_oab[f"{adv.get('numero_oab')}/{adv.get('uf_oab')}"].add(it.get('numero_processo'))
    return {oab for oab, procs in por_oab.items() if len(procs) >= 3}


def consolidar(itens):
    """Publicacoes do DJEN -> um caso por processo, so com banco como autor e devedor identificado.

    Sem telefone: o DJEN nao traz contato. 'sem_advogado' e estimativa (ver docs/RADAR_BANCARIO.md).
    """
    itens = [i for i in itens if i.get('numero_processo') and not eh_segredo(i)]
    massa = _advogados_de_banco(itens)
    por_proc = defaultdict(list)
    for it in itens:
        por_proc[it['numero_processo']].append(it)
    casos = []
    for numero, pubs in por_proc.items():
        pubs.sort(key=lambda p: p.get('data_disponibilizacao') or '')
        ult = pubs[-1]
        texto_todo = ' '.join(p.get('texto') or '' for p in pubs)
        autor_txt, reu_txt = _partes_do_texto(ult.get('texto') or '')
        ativos = [d.get('nome', '') for p in pubs for d in (p.get('destinatarios') or []) if d.get('polo') == 'A']
        passivos = [d.get('nome', '') for p in pubs for d in (p.get('destinatarios') or []) if d.get('polo') == 'P']
        credor = next((n for n in ativos if banco_de(n)), '') or (autor_txt if banco_de(autor_txt) else '')
        if not credor:
            continue
        devedor = next((n for n in passivos if n and not banco_de(n)), '') or (reu_txt if reu_txt and not banco_de(reu_txt) else '')
        if not devedor:
            continue
        fases = [fase(p.get('texto') or '') for p in pubs]
        if any(f[1] < 0 for f in fases):
            continue                                   # encerrado: nao e mais alvo
        i = max(range(len(fases)), key=lambda k: (fases[k][1], k))   # mais urgente; empate: a publicacao mais nova
        rotulo, urg = fases[i]
        advs = {}
        for p in pubs:
            for a in p.get('destinatarioadvogados') or []:
                adv = a.get('advogado') or {}
                advs[f"{adv.get('numero_oab')}/{adv.get('uf_oab')}"] = adv.get('nome', '')
        fora_massa = [o for o in advs if o not in massa]
        tem_advogado = len(advs) >= 2 and bool(fora_massa)
        casos.append({
            'numero_processo': numero, 'numero_mascara': ult.get('numeroprocessocommascara') or numero,
            'tribunal': ult.get('siglaTribunal') or '', 'comarca': comarca_de(ult.get('nomeOrgao')),
            'orgao': ult.get('nomeOrgao') or '', 'classe': (ult.get('nomeClasse') or '').title(),
            'tipo': tipo_de(ult.get('nomeClasse') or '', texto_todo), 'pessoa': pessoa_de(devedor),
            'devedor': devedor, 'credor': credor, 'fase': rotulo, 'urgencia': urg,
            'valor_causa': valor_causa(texto_todo), 'sem_advogado': not tem_advogado,
            'advogados': '; '.join(f'{nome} ({oab})' for oab, nome in advs.items()),
            'trecho': ' '.join((ult.get('texto') or '').split())[:600], 'link': ult.get('link') or '',
            'ultima_publicacao': (ult.get('data_disponibilizacao') or '')[:10], 'publicacoes': len(pubs),
        })
    casos.sort(key=lambda c: (-c['urgencia'], -(c['valor_causa'] or 0)))
    return casos
