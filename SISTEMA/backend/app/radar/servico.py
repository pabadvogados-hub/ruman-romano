# -*- coding: utf-8 -*-
"""Operacao do radar: coleta no DJEN, grava sem repetir processo, funil, filtros, status e retencao.

Quem chama: routers/radar_bancario.py e SYNC/radar_bancario_diario.py. Sem envio para ninguem.
"""
import os
from datetime import date, datetime, timedelta

from sqlalchemy import delete, func, select

from .. import claude_plano
from . import djen, regras
from .modelos import (APROVADO, DESCARTADO, EM_ANALISE, NAO_ABORDAR, NOVO, ROTULO_STATUS, STATUS, RadarProcesso)

CAMPOS_DA_VARREDURA = ('numero_mascara', 'tribunal', 'comarca', 'orgao', 'classe', 'tipo', 'pessoa', 'devedor',
                       'credor', 'fase', 'urgencia', 'valor_causa', 'sem_advogado', 'advogados', 'trecho', 'link',
                       'ultima_publicacao', 'publicacoes')
TRANSICOES = {
    NOVO: (EM_ANALISE, APROVADO, DESCARTADO, NAO_ABORDAR),
    EM_ANALISE: (NOVO, APROVADO, DESCARTADO, NAO_ABORDAR),
    APROVADO: (EM_ANALISE, NAO_ABORDAR),
    DESCARTADO: (EM_ANALISE, NAO_ABORDAR, NOVO),
    NAO_ABORDAR: (),
}


class SemIA(RuntimeError):
    pass


class StatusInvalido(ValueError):
    pass


def hoje_iso():
    return date.today().isoformat()


def configuracao():
    """Variaveis de ambiente RADAR_* (chegam ao processo pelo ambiente do servidor), com padroes seguros."""
    return {
        'tribunais': [t.strip().upper() for t in (os.getenv('RADAR_TRIBUNAIS') or 'TJSP').split(',') if t.strip()],
        'comarca': (os.getenv('RADAR_COMARCA') or '').strip(),
        'retencao_dias': _inteiro(os.getenv('RADAR_RETENCAO_DIAS'), 30),
    }


def _inteiro(v, padrao):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return padrao


def coletar(buscar, tribunais, desde, ate, comarca='', termos=djen.TERMOS_PADRAO, max_paginas=5):
    """Le o DJEN (buscar injetado: a tela e o teste usam o mesmo caminho). Devolve (casos, publicacoes_lidas).

    Bloqueante: chamar por fora do loop de eventos (asyncio.to_thread).
    """
    itens, vistos = [], set()
    for trib in tribunais:
        for termo in termos:
            for it in buscar(trib, termo, desde, ate, max_paginas):
                chave = it.get('id') or (it.get('numero_processo'), it.get('data_disponibilizacao'), (it.get('texto') or '')[:80])
                if chave not in vistos:
                    vistos.add(chave)
                    itens.append(it)
    if comarca:
        alvo = regras.sem_acento(comarca)
        itens = [i for i in itens if alvo in regras.sem_acento(i.get('nomeOrgao'))]
    casos = [enriquecer(c) for c in regras.consolidar(itens)]
    return casos, len(itens)


def enriquecer(caso):
    """Ponto de encaixe para contato (servico de dados, com base legal validada). Hoje nao faz nada:
    o DJEN nao traz telefone e nenhum contato e inventado."""
    return caso


async def gravar(db, casos, hoje=None):
    """Grava os casos sem repetir processo: o que ja existe so atualiza; so o novo entra como 'novo'."""
    hoje = hoje or hoje_iso()
    novos = ja_conhecidos = 0
    for c in casos:
        linha = (await db.execute(select(RadarProcesso).where(
            RadarProcesso.numero_processo == c['numero_processo']))).scalar_one_or_none()
        if linha is None:
            linha = RadarProcesso(numero_processo=c['numero_processo'], status=NOVO, primeira_vista=hoje,
                                  historico=[{'data': hoje, 'evento': 'primeira vez no radar', 'fase': c['fase']}])
            db.add(linha)
            novos += 1
        else:
            ja_conhecidos += 1
            if linha.fase != c['fase']:
                linha.historico = (linha.historico or []) + [{'data': hoje, 'evento': 'mudou de fase', 'fase': c['fase']}]
        for campo in CAMPOS_DA_VARREDURA:
            setattr(linha, campo, c[campo])
        linha.ultima_varredura = hoje
        linha.atualizado_em = datetime.utcnow()
    await db.commit()
    return {'novos': novos, 'ja_conhecidos': ja_conhecidos}


async def mudar_status(db, pid, novo, quem=''):
    if novo not in STATUS:
        raise StatusInvalido('Status inválido.')
    linha = await db.get(RadarProcesso, pid)
    if linha is None:
        return None
    if novo not in TRANSICOES.get(linha.status, ()):
        raise StatusInvalido(f'Não dá para passar de "{ROTULO_STATUS[linha.status]}" para "{ROTULO_STATUS[novo]}".')
    agora = datetime.utcnow()
    linha.historico = (linha.historico or []) + [{'data': agora.date().isoformat(), 'evento': 'status: ' + ROTULO_STATUS[novo],
                                                   'por': quem}]
    linha.status = novo
    linha.descartado_em = agora if novo == DESCARTADO else None
    linha.atualizado_em, linha.atualizado_por = agora, quem
    await db.commit()
    return linha


async def apagar_descartados(db, dias, agora=None):
    """Retencao: descartado ha mais de N dias sai da base. Devolve quantos saíram."""
    limite = (agora or datetime.utcnow()) - timedelta(days=dias)
    res = await db.execute(delete(RadarProcesso).where(
        RadarProcesso.status == DESCARTADO, RadarProcesso.descartado_em < limite))
    await db.commit()
    return res.rowcount or 0


def _filtros(q, f):
    st = f.get('status')
    if st == 'ativos':                                  # o que a equipe ainda pode trabalhar
        q = q.where(RadarProcesso.status.notin_([DESCARTADO, NAO_ABORDAR]))
    elif st and st != 'todos':
        q = q.where(RadarProcesso.status == st)
    if f.get('pessoa'):
        q = q.where(RadarProcesso.pessoa == f['pessoa'])
    if f.get('tipo'):
        q = q.where(RadarProcesso.tipo == f['tipo'])
    if f.get('credor'):
        q = q.where(RadarProcesso.credor.ilike('%%%s%%' % f['credor']))
    if f.get('comarca'):
        q = q.where(RadarProcesso.comarca.ilike('%%%s%%' % f['comarca']))
    if f.get('fase'):
        q = q.where(RadarProcesso.fase == f['fase'])
    if f.get('urgencia_min'):
        q = q.where(RadarProcesso.urgencia >= int(f['urgencia_min']))
    if f.get('valor_min'):
        q = q.where(RadarProcesso.valor_causa >= float(f['valor_min']))
    if f.get('sem_advogado') in (True, 'sim', '1', 'true'):
        q = q.where(RadarProcesso.sem_advogado.is_(True))
    if f.get('q'):
        termo = '%%%s%%' % f['q']
        q = q.where((RadarProcesso.devedor.ilike(termo)) | (RadarProcesso.numero_processo.ilike(termo)))
    return q


async def listar(db, filtros, limite=200):
    q = _filtros(select(RadarProcesso), filtros or {})
    q = q.order_by(RadarProcesso.urgencia.desc(), RadarProcesso.valor_causa.desc().nulls_last(),
                   RadarProcesso.ultima_publicacao.desc()).limit(min(max(int(limite), 1), 500))
    return list((await db.execute(q)).scalars().all())


async def contar(db, filtros):
    q = _filtros(select(func.count(RadarProcesso.id)), filtros or {})
    return (await db.execute(q)).scalar_one()


async def funil(db):
    """Numeros do painel. Cada numero abre a lista com o mesmo filtro (a tela faz isso)."""
    por_status = dict((await db.execute(select(RadarProcesso.status, func.count(RadarProcesso.id))
                                        .group_by(RadarProcesso.status))).all())
    por_pessoa = dict((await db.execute(select(RadarProcesso.pessoa, func.count(RadarProcesso.id))
                                        .where(RadarProcesso.status.notin_([DESCARTADO, NAO_ABORDAR]))
                                        .group_by(RadarProcesso.pessoa))).all())
    ativos = (RadarProcesso.status.notin_([DESCARTADO, NAO_ABORDAR]))
    sem_adv = (await db.execute(select(func.count(RadarProcesso.id)).where(
        ativos, RadarProcesso.sem_advogado.is_(True)))).scalar_one()
    urgentes = (await db.execute(select(func.count(RadarProcesso.id)).where(
        ativos, RadarProcesso.urgencia >= 2))).scalar_one()
    return {
        'total': sum(por_status.values()),
        'status': {s: por_status.get(s, 0) for s in STATUS},
        'pessoa': {'fisica': por_pessoa.get('fisica', 0), 'juridica': por_pessoa.get('juridica', 0),
                   'indefinida': por_pessoa.get('indefinida', 0)},
        'sem_advogado': sem_adv, 'urgentes': urgentes,
    }


def pre_parecer_texto(devedor, credor, classe, trecho):
    """Pre-analise curta pela assinatura (claude_plano). So le o texto publicado, nao define estrategia."""
    system = ('Você lê uma publicação do diário oficial sobre um processo de banco contra uma pessoa. Escreva uma '
              'PRÉ-ANÁLISE para a equipe, no máximo 5 linhas, texto puro: o que aconteceu no processo, em que fase '
              'está, qual o risco imediato para a pessoa e o que a equipe precisa conferir nos autos. Não invente fatos, '
              'não defina tese, não prometa resultado.')
    prompt = f'Classe: {classe}\nCredor: {credor}\nDevedor: {devedor}\nPublicação: {trecho}'
    try:
        r = claude_plano.perguntar(prompt, system=system, model='haiku', origem='radar-bancario', timeout=120)
    except Exception as e:
        raise SemIA('IA indisponível agora (assinatura do Claude). Tente mais tarde.') from e
    texto = (r.get('texto') or '').strip()
    if not texto:
        raise SemIA('A IA não devolveu texto. Tente de novo.')
    return texto


def ficha(l):
    """Tudo que a tela mostra de um processo. Sem telefone: o DJEN nao traz contato."""
    return {
        'id': l.id, 'numero_processo': l.numero_processo, 'numero_mascara': l.numero_mascara,
        'tribunal': l.tribunal, 'comarca': l.comarca, 'orgao': l.orgao, 'classe': l.classe, 'tipo': l.tipo,
        'pessoa': l.pessoa, 'devedor': l.devedor, 'credor': l.credor, 'fase': l.fase, 'urgencia': l.urgencia,
        'valor_causa': l.valor_causa, 'sem_advogado': bool(l.sem_advogado), 'advogados': l.advogados,
        'trecho': l.trecho, 'link': l.link, 'ultima_publicacao': l.ultima_publicacao,
        'publicacoes': l.publicacoes, 'status': l.status, 'rotulo_status': ROTULO_STATUS.get(l.status, l.status),
        'historico': l.historico or [], 'leitura_inicial': l.leitura_inicial, 'pre_parecer': l.pre_parecer,
        'primeira_vista': l.primeira_vista, 'ultima_varredura': l.ultima_varredura,
        'atualizado_por': l.atualizado_por,
    }
