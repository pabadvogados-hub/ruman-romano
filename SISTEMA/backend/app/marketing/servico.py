# -*- coding: utf-8 -*-
"""Regras do marketing por socio: painel (Meta + CRM), acoes com confirmacao, conteudo, fila e horarios.

Dinheiro (painel, propostas de pausa e verba) exige financeiro na rota; executar exige admin (socio).
Nada e enviado para a Meta sem uma acao confirmada, e nada e publicado sem conector conectado (fila.py).
"""
import asyncio
import json
import re
import sys
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import or_, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from .. import nucleos as N
from ..database import AsyncSessionLocal
from ..juridico import equipe as EQ
from ..whatsapp import ctwa, funis
from ..whatsapp.models import Conversa, Mensagem
from . import artes as A
from . import fila as F
from . import horarios as H
from . import ia as IA
from . import midias as MD
from . import oab as OAB
from . import qualidade as Q
from . import tecnicas as T
from . import verba as V
from .modelos import (ACAO_CANCELADA, ACAO_CONFIRMADA, ACAO_FALHOU, ACAO_PENDENTE, CANAIS, CONTEUDO_APROVADO,
                      CONTEUDO_FILA, CONTEUDO_RASCUNHO, CONTEUDO_REPROVADO, CONTEUDO_REVISAO, FORMATOS,
                      MktAcao, MktConteudo, MktPublicacao)

QUALIFICADAS = (funis.AGUARDANDO_EQUIPE, funis.CONSULTA, funis.DOCUMENTOS, funis.CONTRATO)
QUADROS_CONTRATOU = (funis.CONTRATACAO, funis.PRODUCAO, funis.CLIENTES)
MARCA_DESQ = '[DESQUALIFICADO]'
TETO_ORCAMENTO = 5000.0
SITUACOES = ('todos', 'qualificados', 'desqualificados', 'triagem')
BRT = ZoneInfo('America/Sao_Paulo')
PRESA = timedelta(minutes=20)        # 'publicando' ha mais tempo que isso: a rodada morreu, pode tentar de novo
JANELA_AGENDADO = timedelta(hours=2)
_DATA = re.compile(r'^\d{4}-\d{2}-\d{2}$')
_HORA = re.compile(r'^([01]\d|2[0-3]):[0-5]\d$')


# ------------------------------------------------------------------ util
def _socio(s):
    if s not in N.SOCIOS:
        raise ValueError('Socio desconhecido.')
    return s


def _dias(d):
    if not 1 <= int(d) <= 90:
        raise ValueError('O periodo vai de 1 a 90 dias.')
    return int(d)


def _periodo(dias):
    """Fecha em ONTEM: o dia corrente ainda esta incompleto na Meta."""
    ate = date.today() - timedelta(days=1)
    return ate - timedelta(days=dias - 1), ate


def reais(v):
    if v is None:
        return 'sem dado'
    return 'R$ ' + f'{float(v):,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


def _qualificado(c):
    """Quem ja contratou sai do quadro da area: tambem conta como qualificado."""
    return c.etapa in QUALIFICADAS or c.etapa == funis.GANHO or c.pipeline_id in QUADROS_CONTRATOU


def _meta():
    """Modulo INTEGRACOES/meta_ads_integration.py. Carrega pelo caminho do repositorio se nao estiver no path."""
    raiz = Path(__file__).resolve().parents[4] / 'INTEGRACOES'
    if str(raiz) not in sys.path:
        sys.path.insert(0, str(raiz))
    import meta_ads_integration
    return meta_ads_integration


async def _conversas_do_socio(db: AsyncSession, socio, dias):
    """Conversas que vieram de anuncio (origem preenchida) nas areas do socio, e o motivo de cada desqualificacao."""
    desde = datetime.combine(_periodo(dias)[0], datetime.min.time())
    res = await db.execute(select(Conversa).where(
        Conversa.produto.in_(N.areas_do_socio(socio)), Conversa.origem != '', Conversa.criado_em >= desde))
    convs = res.scalars().all()
    motivos = {}
    if convs:
        rs = await db.execute(select(Mensagem.conversa_id, Mensagem.conteudo).where(
            Mensagem.conversa_id.in_([c.id for c in convs]), Mensagem.origem == 'nota',
            Mensagem.conteudo.like(MARCA_DESQ + '%')).order_by(Mensagem.id))
        for cid, txt in rs.all():
            motivos.setdefault(cid, txt[len(MARCA_DESQ):].strip() or 'sem motivo informado')
    return convs, motivos


# ------------------------------------------------------------------ painel
def _linha(chave, camp, ins, meta, lista, motivos):
    gasto = float(ins.get('spend') or 0) if ins else 0.0
    leads_meta = (meta.conversas(ins.get('actions')) + meta.formularios(ins.get('actions'))) if ins else 0
    qualificados = sum(1 for c in lista if _qualificado(c))
    desq = [c for c in lista if c.etapa == funis.DESQUALIFICADO]
    contagem = Counter(motivos.get(c.id, 'sem motivo registrado') for c in desq)
    orcamento = float(camp['daily_budget']) / 100 if camp and camp.get('daily_budget') else None
    nome = (camp or {}).get('name') or (ins or {}).get('campaign_name') or (lista[0].origem if lista else chave)
    return {
        'campanha_id': (camp or {}).get('id') or (ins or {}).get('campaign_id') or '',
        'nome': nome,
        'status': (camp or {}).get('effective_status') or (camp or {}).get('status') or 'sem dado da Meta',
        'orcamento_diario': orcamento,
        'gasto': round(gasto, 2),
        'leads_meta': leads_meta,
        'leads_crm': len(lista),
        'qualificados': qualificados,
        'desqualificados': len(desq),
        'motivos': [{'motivo': m, 'total': t} for m, t in contagem.most_common()],
        'cpl': round(gasto / leads_meta, 2) if leads_meta and gasto else None,
        'cpl_qualificado': round(gasto / qualificados, 2) if qualificados and gasto else None,
        'frequencia': float((ins or {}).get('frequency') or 0),
    }


def sugestoes(campanhas):
    """Cada sugestao explica o porque. So 'pausar' e 'orcamento' viram acao, e acao so vira Meta com confirmacao."""
    cpls = [c['cpl_qualificado'] for c in campanhas if c['cpl_qualificado']]
    media = sum(cpls) / len(cpls) if cpls else None
    saida = []
    for c in campanhas:
        nome, gasto = c['nome'], c['gasto']
        if c['campanha_id'] and gasto >= 100 and c['qualificados'] == 0 and c['leads_crm'] >= 5:
            motivo = c['motivos'][0]['motivo'] if c['motivos'] else 'sem motivo registrado'
            saida.append({'campanha': nome, 'texto': 'Pausar para revisar',
                          'por_que': 'Gastou %s e gerou %d leads no CRM, nenhum qualificado. Motivo mais comum na '
                                     'triagem: %s. Antes de pausar, conferir a triagem e o anuncio.'
                                     % (reais(gasto), c['leads_crm'], motivo),
                          'acao': {'tipo': 'pausar', 'campanha_id': c['campanha_id'], 'campanha_nome': nome,
                                   'valor_atual': c['orcamento_diario'], 'valor_novo': None}})
        elif (c['campanha_id'] and media and c['cpl_qualificado'] and c['qualificados'] >= 3
              and c['cpl_qualificado'] <= media * 0.8 and c['orcamento_diario']):
            novo = round(c['orcamento_diario'] * 1.10, 2)
            saida.append({'campanha': nome, 'texto': 'Aumentar a verba 10%%: de %s para %s por dia' % (
                reais(c['orcamento_diario']), reais(novo)),
                'por_que': 'Custo por lead qualificado de %s, abaixo da media das campanhas com qualificados (%s). '
                           'Aumento pequeno para nao mexer demais no aprendizado da Meta.'
                           % (reais(c['cpl_qualificado']), reais(media)),
                'acao': {'tipo': 'orcamento', 'campanha_id': c['campanha_id'], 'campanha_nome': nome,
                         'valor_atual': c['orcamento_diario'], 'valor_novo': novo}})
        if c['frequencia'] >= 3.5:
            saida.append({'campanha': nome, 'texto': 'Trocar o criativo antes de mexer na verba',
                          'por_que': 'Frequencia de %.1f: o mesmo publico ja viu o anuncio muitas vezes.'
                                     % c['frequencia'], 'acao': None})
        if gasto >= 50 and c['leads_meta'] > 0 and c['leads_crm'] == 0:
            saida.append({'campanha': nome, 'texto': 'Conferir a origem no CRM',
                          'por_que': 'A Meta registra %d leads, mas o CRM nao recebeu nenhum com o nome desta '
                                     'campanha. Sem esse cruzamento, o custo por qualificado nao tem leitura.'
                                     % c['leads_meta'], 'acao': None})
        if gasto >= 50 and c['leads_meta'] == 0:
            saida.append({'campanha': nome, 'texto': 'Conferir o evento de conversao',
                          'por_que': '%s gastos e nenhum lead registrado. Antes de concluir que a campanha e ruim, '
                                     'conferir se o evento esta marcado certo.' % reais(gasto), 'acao': None})
    return saida


async def painel(db: AsyncSession, socio, dias=7):
    socio, dias = _socio(socio), _dias(dias)
    desde, ate = _periodo(dias)
    convs, motivos = await _conversas_do_socio(db, socio, dias)
    info = {'configurado': False, 'erro': ''}
    camps, ins_rows, conta = [], [], None
    try:
        meta = _meta()
    except ImportError:
        meta = None
        info['erro'] = 'Modulo de integracao com a Meta nao encontrado no repositorio.'
    if meta is not None:
        info['configurado'] = meta.configurado(socio)
        if not info['configurado']:
            info['erro'] = 'Meta Ads deste sócio ainda não conectada. O CRM aparece mesmo assim.'
        else:
            try:
                camps = await asyncio.to_thread(meta.campanhas_socio, socio)
                ins_rows = await asyncio.to_thread(meta.insights_socio, socio, 'campaign', desde.isoformat(), ate.isoformat())
                conta_rows = await asyncio.to_thread(meta.insights_socio, socio, 'account', desde.isoformat(), ate.isoformat())
                conta = conta_rows[0] if conta_rows else None
            except meta.ErroMeta as e:
                info['erro'] = str(e)
                camps, ins_rows, conta = [], [], None
    camp_por_id = {str(c.get('id')): c for c in camps}
    ins_por_id = {str(r.get('campaign_id')): r for r in ins_rows}
    por_origem = {}
    for c in convs:
        por_origem.setdefault((c.origem or '').strip().lower(), []).append(c)
    ids = list(dict.fromkeys(list(camp_por_id) + list(ins_por_id)))
    campanhas = []
    casados = set()
    for cid in ids:
        camp, ins = camp_por_id.get(cid), ins_por_id.get(cid)
        nome = ((camp or {}).get('name') or (ins or {}).get('campaign_name') or '').strip().lower()
        lista = por_origem.get(nome, [])
        casados.add(nome)
        campanhas.append(_linha(cid, camp, ins, meta, lista, motivos))
    for chave, lista in por_origem.items():
        if chave not in casados:
            campanhas.append(_linha(chave, None, None, meta, lista, motivos))
    campanhas.sort(key=lambda c: (-c['gasto'], -c['leads_crm']))
    if conta is not None:
        total = _linha('total', None, conta, meta, convs, motivos)
        resumo = {'gasto': total['gasto'], 'leads_meta': total['leads_meta'], 'leads_crm': total['leads_crm'],
                  'qualificados': total['qualificados'], 'desqualificados': total['desqualificados'],
                  'cpl': total['cpl'], 'cpl_qualificado': total['cpl_qualificado']}
    else:  # sem Meta: o CRM continua mostrando o que tem; gasto fica "sem dado", nunca zero
        resumo = {'gasto': None, 'leads_meta': None, 'leads_crm': len(convs),
                  'qualificados': sum(1 for c in convs if _qualificado(c)),
                  'desqualificados': sum(1 for c in convs if c.etapa == funis.DESQUALIFICADO),
                  'cpl': None, 'cpl_qualificado': None}
    return {
        'socio': socio, 'periodo': {'desde': desde.isoformat(), 'ate': ate.isoformat(), 'dias': dias},
        'meta': info,
        'conta': resumo,
        'campanhas': campanhas,
        'sugestoes': sugestoes(campanhas),
    }


async def leads(db: AsyncSession, socio, dias=7, situacao='todos', origem=''):
    """Lista que abre ao clicar num numero do painel. Mesmo recorte do painel."""
    socio, dias = _socio(socio), _dias(dias)
    if situacao not in SITUACOES:
        raise ValueError('Situacao desconhecida.')
    convs, motivos = await _conversas_do_socio(db, socio, dias)
    if origem:
        convs = [c for c in convs if (c.origem or '').strip().lower() == origem.strip().lower()]
    if situacao == 'qualificados':
        convs = [c for c in convs if _qualificado(c)]
    elif situacao == 'desqualificados':
        convs = [c for c in convs if c.etapa == funis.DESQUALIFICADO]
    elif situacao == 'triagem':
        convs = [c for c in convs if not _qualificado(c) and c.etapa != funis.DESQUALIFICADO]
    return [{'id': c.id, 'nome': c.contato_nome or 'sem nome', 'telefone_final': (c.contato_telefone or '')[-4:],
             'area': c.produto, 'origem': c.origem, 'etapa': c.etapa, 'motivo': motivos.get(c.id, ''),
             'criado_em': c.criado_em.isoformat() if c.criado_em else None} for c in convs]


# ------------------------------------------------------------------ anuncios (qual video traz quem se qualifica)
def _soma(lista):
    return sum(int(float(x.get('value') or 0)) for x in lista or [])


def _linha_anuncio(ad_id, ins, etapas):
    gasto, imp = float(ins.get('spend') or 0), int(ins.get('impressions') or 0)
    quali = sum(1 for e in etapas if e == 'qualificado')
    p25, p75 = _soma(ins.get('video_p25_watched_actions')), _soma(ins.get('video_p75_watched_actions'))
    return {'ad_id': ad_id, 'nome': ins.get('ad_name') or 'Anúncio %s' % ad_id, 'campanha': ins.get('campaign_name') or '',
            'gasto': round(gasto, 2) if ins else None, 'ctr': round(float(ins.get('ctr') or 0), 2) if ins else None,
            'frequencia': float(ins.get('frequency') or 0), 'leads_crm': len(etapas), 'qualificados': quali,
            'desqualificados': sum(1 for e in etapas if e == 'desqualificado'),
            'custo_qualificado': round(gasto / quali, 2) if quali and gasto else None,
            'segura_25': round(100 * p25 / imp, 1) if imp and p25 else None,
            'segura_75': round(100 * p75 / p25, 1) if p25 else None}


async def anuncios(db: AsyncSession, socio, dias=30):
    """Compara os anuncios pelo que importa: quem se qualificou, nao so o clique. O id do anuncio vem do WhatsApp."""
    socio, dias = _socio(socio), _dias(dias)
    desde, ate = _periodo(dias)
    await db.execute(text(ctwa.CRIAR))
    pares = (await db.execute(text("select distinct ad_id, conversa_id from wa_ctwa where coalesce(ad_id, '') <> ''"))).all()
    convs = {c.id: c for c in (await db.execute(select(Conversa).where(
        Conversa.produto.in_(N.areas_do_socio(socio)),
        Conversa.criado_em >= datetime.combine(desde, datetime.min.time())))).scalars().all()}
    por_ad = {}
    for ad, cid in pares:
        c = convs.get(cid)
        if c:
            por_ad.setdefault(str(ad), []).append(
                'qualificado' if _qualificado(c) else 'desqualificado' if c.etapa == funis.DESQUALIFICADO else 'triagem')
    erro, ins = '', {}
    try:
        meta = _meta()
        ins = {str(r.get('ad_id')): r for r in await asyncio.to_thread(
            meta.insights_socio, socio, 'ad', desde.isoformat(), ate.isoformat())}
    except ImportError:
        erro = 'Integração com a Meta não encontrada.'
    except meta.ErroMeta as e:
        erro = str(e)
    linhas = [_linha_anuncio(a, ins.get(a) or {}, por_ad.get(a) or []) for a in dict.fromkeys([*ins, *por_ad])]
    linhas.sort(key=lambda x: (-x['qualificados'], x['custo_qualificado'] or 1e9, -(x['gasto'] or 0)))
    return {'erro': erro, 'periodo': {'desde': desde.isoformat(), 'ate': ate.isoformat()}, 'anuncios': linhas}


async def fechamento(db: AsyncSession, socio):
    """Fechamento da semana: o que repetir, o que cortar e ate 3 acoes. So com numero que existe."""
    p, a = await painel(db, socio, 7), await anuncios(db, socio, 7)
    custos = [x['custo_qualificado'] for x in a['anuncios'] if x['custo_qualificado']]
    media = sum(custos) / len(custos) if custos else None
    repetir = ['%s: %d qualificados a %s cada.' % (x['nome'], x['qualificados'], reais(x['custo_qualificado']))
               for x in a['anuncios'] if media and x['custo_qualificado'] and x['qualificados'] >= 2
               and x['custo_qualificado'] <= media]
    cortar = ['%s: %s gastos, %d contatos e nenhum qualificado.' % (x['nome'], reais(x['gasto']), x['leads_crm'])
              for x in a['anuncios'] if (x['gasto'] or 0) >= 50 and x['leads_crm'] >= 5 and not x['qualificados']]
    corte = datetime.utcnow() - timedelta(days=7)
    q = select(MktPublicacao, MktConteudo).join(MktConteudo, MktConteudo.id == MktPublicacao.conteudo_id).where(
        MktPublicacao.socio == socio, MktPublicacao.publicado_em >= corte, MktPublicacao.alcance.isnot(None))
    organico = sorted((await db.execute(q)).all(), key=lambda x: -(x[0].alcance or 0))
    if organico:
        pub, c = organico[0]
        repetir.append('Publicação "%s": alcançou %d pessoas.' % (c.titulo, pub.alcance))
    return {'periodo': p['periodo'], 'conta': p['conta'], 'aviso': p['meta']['erro'] or a['erro'],
            'repetir': repetir[:4], 'cortar': cortar[:4],
            'acoes': ['%s (%s). %s' % (x['texto'], x['campanha'], x['por_que']) for x in p['sugestoes'][:3]]}


# ------------------------------------------------------------------ acoes (mudam a Meta: so com confirmacao)
def acao_dict(a: MktAcao):
    return {'id': a.id, 'socio': a.socio, 'tipo': a.tipo, 'campanha_id': a.campanha_id,
            'campanha_nome': a.campanha_nome, 'valor_atual': a.valor_atual, 'valor_novo': a.valor_novo,
            'justificativa': a.justificativa, 'status': a.status, 'proposta_por': a.proposta_por,
            'proposta_em': a.proposta_em.isoformat() if a.proposta_em else None,
            'decidida_por': a.decidida_por, 'resultado': a.resultado}


async def _dias_da_ultima_verba(db, campanha_id):
    ultima = (await db.execute(select(MktAcao.decidida_em).where(
        MktAcao.campanha_id == str(campanha_id), MktAcao.tipo == 'orcamento', MktAcao.status == ACAO_CONFIRMADA)
        .order_by(MktAcao.id.desc()).limit(1))).scalar()
    return (datetime.utcnow() - ultima).days if ultima else None


async def propor_acao(db: AsyncSession, socio, tipo, campanha_id, campanha_nome, valor_novo, valor_atual,
                      justificativa, quem):
    socio = _socio(socio)
    if tipo not in ('pausar', 'orcamento'):
        raise ValueError('Tipo de acao desconhecido.')
    if not str(campanha_id or '').strip():
        raise ValueError('Campanha sem identificacao da Meta.')
    if tipo == 'orcamento':
        if valor_novo is None or not 1 <= float(valor_novo) <= TETO_ORCAMENTO:
            raise ValueError('Orcamento diario entre R$ 1 e R$ 5.000.')
        valor_novo = round(float(valor_novo), 2)
        motivo = V.motivo_para_recusar(valor_atual, valor_novo, await _dias_da_ultima_verba(db, campanha_id))
        if motivo:
            raise ValueError(motivo)
    else:
        valor_novo = None
    igual = await db.execute(select(MktAcao.id).where(
        MktAcao.socio == socio, MktAcao.campanha_id == str(campanha_id), MktAcao.tipo == tipo,
        MktAcao.status == ACAO_PENDENTE))
    if igual.first():
        raise ValueError('Ja existe uma proposta pendente igual para esta campanha.')
    a = MktAcao(socio=socio, tipo=tipo, campanha_id=str(campanha_id), campanha_nome=(campanha_nome or '')[:200],
                valor_atual=valor_atual, valor_novo=valor_novo, justificativa=(justificativa or '')[:1000],
                proposta_por=quem)
    db.add(a)
    await db.commit()
    await db.refresh(a)
    return a


async def _fechar_acao(db, a, status, resultado, quem):
    a.status, a.resultado, a.decidida_por, a.decidida_em = status, resultado, quem, datetime.utcnow()
    await db.commit()
    return a


async def confirmar_acao(db: AsyncSession, acao_id, quem):
    """Chamado so por admin (socio). Aplica na Meta e registra o resultado real, inclusive quando falha."""
    a = await db.get(MktAcao, acao_id)
    if a is None:
        raise LookupError('Proposta nao encontrada.')
    if a.status != ACAO_PENDENTE:
        raise ValueError('Esta proposta ja foi decidida.')
    try:
        meta = _meta()
    except ImportError:
        return await _fechar_acao(db, a, ACAO_FALHOU, 'Integracao com a Meta nao encontrada. Nada foi alterado.', quem)
    try:
        if a.tipo == 'pausar':
            ok = await asyncio.to_thread(meta.pausar_campanha_socio, a.socio, a.campanha_id)
        else:
            # confere de novo com a verba REAL: a proposta pode ter ficado velha
            atual, aprendendo = await asyncio.to_thread(meta.situacao_verba, a.socio, a.campanha_id)
            if atual is None:
                motivo = 'A verba desta campanha fica nos conjuntos. Mude no Gerenciador da Meta.'
            elif aprendendo:
                motivo = 'A Meta ainda está na fase de aprendizado desta campanha. Espere terminar.'
            else:
                motivo = V.motivo_para_recusar(atual, a.valor_novo, await _dias_da_ultima_verba(db, a.campanha_id))
            if motivo:
                return await _fechar_acao(db, a, ACAO_FALHOU, 'Nada foi alterado. %s' % motivo, quem)
            ok = await asyncio.to_thread(meta.orcamento_socio, a.socio, a.campanha_id, a.valor_novo)
    except meta.ErroMeta as e:
        return await _fechar_acao(db, a, ACAO_FALHOU, 'Nada foi alterado. %s' % e, quem)
    if not ok:
        return await _fechar_acao(db, a, ACAO_FALHOU, 'A Meta nao confirmou a mudanca. Conferir no Gerenciador.', quem)
    return await _fechar_acao(db, a, ACAO_CONFIRMADA, 'Aplicado na Meta.', quem)


async def cancelar_acao(db: AsyncSession, acao_id, quem):
    a = await db.get(MktAcao, acao_id)
    if a is None:
        raise LookupError('Proposta nao encontrada.')
    if a.status != ACAO_PENDENTE:
        raise ValueError('Esta proposta ja foi decidida.')
    return await _fechar_acao(db, a, ACAO_CANCELADA, 'Cancelada antes de aplicar. Nada foi alterado.', quem)


async def listar_acoes(db: AsyncSession, socio=None, status=None):
    q = select(MktAcao).order_by(MktAcao.id.desc()).limit(200)
    if socio:
        q = q.where(MktAcao.socio == _socio(socio))
    if status:
        q = q.where(MktAcao.status == status)
    return [acao_dict(a) for a in (await db.execute(q)).scalars().all()]


# ------------------------------------------------------------------ conteudo (rascunho -> revisao -> aprovado -> fila)
def conteudo_dict(c: MktConteudo):
    return {'id': c.id, 'socio': c.socio, 'titulo': c.titulo, 'formato': c.formato, 'canal': c.canal,
            'data_prevista': c.data_prevista, 'hora': c.hora, 'area': c.area, 'tecnica': c.tecnica,
            'briefing': c.briefing, 'roteiro': c.roteiro, 'legenda': c.legenda,
            'midias': ['/media/marketing/%s' % n for n in json.loads(c.midias or '[]')],
            'revisao': OAB.pontos_de(c.revisao), 'revisao_ok': bool(c.revisao_ok), 'status': c.status,
            'criado_por': c.criado_por, 'decidido_por': c.decidido_por}


async def _conteudo(db, cid) -> MktConteudo:
    c = await db.get(MktConteudo, cid)
    if c is None:
        raise LookupError('Conteudo nao encontrado.')
    return c


def _data(valor):
    data = (valor or '').strip()
    if data and not _DATA.match(data):
        raise ValueError('Data prevista no formato AAAA-MM-DD.')
    return data


def _novo_conteudo(dados, socio, quem):
    titulo = (dados.get('titulo') or '').strip()
    if not 3 <= len(titulo) <= 200:
        raise ValueError('Titulo entre 3 e 200 caracteres.')
    if dados.get('formato') not in FORMATOS:
        raise ValueError('Formato: video, carrossel ou estatico.')
    if dados.get('canal') not in CANAIS:
        raise ValueError('Canal: instagram, tiktok ou youtube.')
    area, tecnica = dados.get('area') or '', dados.get('tecnica') or ''
    if area and area not in N.areas_do_socio(socio):
        raise ValueError('Esta área não é deste sócio.')
    if tecnica and tecnica not in T.TECNICAS:
        raise ValueError('Técnica desconhecida.')
    return MktConteudo(socio=socio, titulo=titulo, formato=dados['formato'], canal=dados['canal'],
                       data_prevista=_data(dados.get('data_prevista')), area=area, tecnica=tecnica,
                       briefing=(dados.get('briefing') or '')[:4000], criado_por=quem)


async def criar_conteudo(db: AsyncSession, dados: dict, quem):
    c = _novo_conteudo(dados, _socio(dados.get('socio')), quem)
    db.add(c)
    await db.commit()
    await db.refresh(c)
    return c


async def criar_semana(db: AsyncSession, socio, area, inicio, quantidade, canal, quem):
    """Rascunhos da semana pela matriz da área. Não gasta IA: o roteiro sai peça a peça, quando a equipe pedir."""
    socio = _socio(socio)
    if area not in N.areas_do_socio(socio) or not N.ligado(area):
        raise ValueError('Escolha uma área ativa deste sócio.')
    if not 1 <= int(quantidade) <= 7:
        raise ValueError('A semana vai de 1 a 7 peças.')
    if canal not in CANAIS:
        raise ValueError('Canal: instagram, tiktok ou youtube.')
    segunda = T.segunda_da(inicio)
    ja = await db.execute(select(MktConteudo.id).where(
        MktConteudo.socio == socio, MktConteudo.area == area, MktConteudo.canal == canal,
        MktConteudo.data_prevista >= segunda.isoformat(),
        MktConteudo.data_prevista <= (segunda + timedelta(days=6)).isoformat()).limit(1))
    if ja.first():
        raise ValueError('Esta semana já tem conteúdo desta área neste canal.')
    novos = [_novo_conteudo(x, socio, quem) for x in T.plano_da_semana(area, segunda, int(quantidade), canal)]
    db.add_all(novos)
    await db.commit()
    return [conteudo_dict(c) for c in novos]


ABERTOS = (CONTEUDO_RASCUNHO, CONTEUDO_REPROVADO, CONTEUDO_REVISAO)


async def _pode_mexer(db, c, admin):
    """Antes da aprovação, a equipe mexe. Depois, só sócio. Peça no ar não muda aqui."""
    if c.status not in ABERTOS and not admin:
        raise PermissionError('Depois da aprovação, só um sócio muda a peça.')
    q = select(MktPublicacao.id).where(MktPublicacao.conteudo_id == c.id,
                                       MktPublicacao.status.in_((F.PUBLICANDO, F.PUBLICADO))).limit(1)
    if (await db.execute(q)).first():
        raise ValueError('Esta peça já foi publicada ou está sendo publicada.')


def _voltar_para_rascunho(c):
    if c.status in ABERTOS:
        c.status, c.revisao, c.revisao_ok = CONTEUDO_RASCUNHO, '[]', False


async def editar_conteudo(db: AsyncSession, cid, dados: dict, admin):
    """Edição à mão. Mudou o texto antes da aprovação, a revisão anterior deixa de valer."""
    c = await _conteudo(db, cid)
    await _pode_mexer(db, c, admin)
    if dados.get('roteiro') is not None and dados['roteiro'] != c.roteiro:
        if c.status not in ABERTOS:
            raise ValueError('O roteiro aprovado não muda. Crie outra peça.')
        c.roteiro = dados['roteiro'][:20000]
        _voltar_para_rascunho(c)
    if dados.get('legenda') is not None and dados['legenda'] != c.legenda:
        if c.status not in ABERTOS and any(p['gravidade'] == OAB.BLOQUEIA for p in _pontos(c, dados['legenda'])):
            raise ValueError('A legenda nova tem ponto que bloqueia a publicidade.')
        c.legenda = dados['legenda'][:6000]
        _voltar_para_rascunho(c)
    if dados.get('data_prevista') is not None:
        c.data_prevista = _data(dados['data_prevista'])
    if dados.get('hora') is not None:
        if dados['hora'] and not _HORA.match(dados['hora']):
            raise ValueError('Horario no formato HH:MM.')
        c.hora = dados['hora']
    await db.commit()
    return conteudo_dict(c)


async def anexar_midia(db: AsyncSession, cid, dados: bytes, admin):
    c = await _conteudo(db, cid)
    await _pode_mexer(db, c, admin)
    atuais = json.loads(c.midias or '[]')
    if c.formato == 'carrossel' and len(atuais) >= MD.MAX_ITENS:
        raise ValueError('O carrossel já tem 10 imagens.')
    nome = await asyncio.to_thread(MD.guardar, dados, c.formato)
    if c.formato == 'carrossel':
        c.midias = json.dumps(atuais + [nome])
    else:                                   # video e estatico levam um arquivo: o novo substitui
        c.midias = json.dumps([nome])
        MD.apagar(atuais)
    _voltar_para_rascunho(c)
    await db.commit()
    return conteudo_dict(c)


async def limpar_midias(db: AsyncSession, cid, admin):
    c = await _conteudo(db, cid)
    await _pode_mexer(db, c, admin)
    antigas, c.midias = json.loads(c.midias or '[]'), '[]'
    _voltar_para_rascunho(c)
    await db.commit()
    MD.apagar(antigas)
    return conteudo_dict(c)


def _assinatura(socio):
    p = EQ.PESSOAS[socio]
    return [x for x in ('%s%s' % (p['nome'], ', ' + p['oab'] if p.get('oab') else ''), 'Conteúdo informativo') if x]


async def gerar_artes(db: AsyncSession, cid, admin):
    """Desenha as imagens a partir do roteiro. Substitui as que estavam na peça."""
    c = await _conteudo(db, cid)
    await _pode_mexer(db, c, admin)
    if c.formato == 'video':
        raise ValueError('Vídeo não tem arte automática. Grave ou monte o vídeo e anexe o MP4.')
    slides = A.slides_do_roteiro(c.roteiro, c.formato)
    if c.formato == 'carrossel' and not 2 <= len(slides) <= MD.MAX_ITENS:
        raise ValueError('O roteiro precisa ter de 2 a 10 blocos no formato "Slide 1: título".')
    if not slides:
        raise ValueError('Escreva o roteiro antes de gerar as artes.')
    prontos = await asyncio.to_thread(A.desenhar, slides, _assinatura(c.socio), lambda: MD.novo('jpg'))
    antigas, c.midias = json.loads(c.midias or '[]'), json.dumps([p.name for p in prontos])
    _voltar_para_rascunho(c)
    await db.commit()
    MD.apagar(antigas)
    return conteudo_dict(c)


async def calendario(db: AsyncSession, socio):
    q = select(MktConteudo).where(MktConteudo.socio == _socio(socio)).order_by(MktConteudo.data_prevista,
                                                                               MktConteudo.id)
    return [conteudo_dict(c) for c in (await db.execute(q)).scalars().all()]


async def gerar_roteiro(db: AsyncSession, cid, briefing, quem):
    c = await _conteudo(db, cid)
    if c.status not in (CONTEUDO_RASCUNHO, CONTEUDO_REPROVADO, CONTEUDO_REVISAO):
        raise ValueError('Conteudo ja aprovado: volte para rascunho antes de gerar outro roteiro.')
    texto_pedido = (briefing or c.briefing or '').strip()[:4000]
    r = await asyncio.to_thread(IA.gerar, {'titulo': c.titulo, 'formato': c.formato, 'canal': c.canal,
                                            'area': c.area, 'tecnica': c.tecnica},
                                c.socio, texto_pedido)
    if not r['ok']:
        raise ValueError(r['motivo'])
    c.roteiro, c.briefing, c.status = r['texto'], texto_pedido, CONTEUDO_RASCUNHO
    c.legenda = r.get('legenda') or c.legenda
    c.revisao, c.revisao_ok = '[]', False
    await db.commit()
    return conteudo_dict(c)


def _pontos(c, legenda=None):
    """Publicidade (roteiro e legenda) mais a trava de qualidade."""
    legenda = c.legenda if legenda is None else legenda
    pontos = OAB.revisar(c.roteiro)['pontos']
    if (legenda or '').strip():
        pontos = pontos + OAB.revisar(legenda)['pontos']
    if not EQ.PESSOAS[c.socio].get('oab'):
        pontos = pontos + [{'trecho': '', 'gravidade': OAB.ATENCAO, 'regra': 'identificacao',
                            'motivo': 'Falta o número da OAB deste sócio no cadastro: a peça sai sem ele.'}]
    return pontos + Q.conferir(c.roteiro, legenda, c.formato, c.canal)


def _revisar(c):
    pontos = _pontos(c)
    c.revisao, c.revisao_ok = OAB.pontos_json({'pontos': pontos}), not any(p['gravidade'] == OAB.BLOQUEIA for p in pontos)
    return c.revisao_ok


async def revisar(db: AsyncSession, cid):
    """Revisao de publicidade. Resultado fica salvo; so 'ok' libera o envio para aprovacao."""
    c = await _conteudo(db, cid)
    if c.status in (CONTEUDO_APROVADO, CONTEUDO_FILA):
        raise ValueError('Conteudo ja aprovado: a revisao so roda antes da aprovacao.')
    _revisar(c)
    await db.commit()
    return conteudo_dict(c)


async def enviar_revisao(db: AsyncSession, cid, quem):
    c = await _conteudo(db, cid)
    if c.status not in (CONTEUDO_RASCUNHO, CONTEUDO_REPROVADO):
        raise ValueError('So um rascunho ou um reprovado vai para aprovacao.')
    if not c.revisao_ok:
        raise ValueError('Rode a revisao de publicidade e resolva os pontos que bloqueiam antes de enviar.')
    c.status = CONTEUDO_REVISAO
    await db.commit()
    return conteudo_dict(c)


async def aprovar(db: AsyncSession, cid, quem):
    """Chamado so por admin (socio). Revisa de novo: o texto pode ter mudado depois da revisao."""
    c = await _conteudo(db, cid)
    if c.status != CONTEUDO_REVISAO:
        raise ValueError('So um conteudo em revisao pode ser aprovado.')
    if not _revisar(c):
        await db.commit()
        raise ValueError('Ainda ha pontos que bloqueiam a publicidade. Corrija o texto e revise de novo.')
    c.status, c.decidido_por, c.decidido_em = CONTEUDO_APROVADO, quem, datetime.utcnow()
    await db.commit()
    return conteudo_dict(c)


async def reprovar(db: AsyncSession, cid, motivo, quem):
    c = await _conteudo(db, cid)
    if c.status != CONTEUDO_REVISAO:
        raise ValueError('So um conteudo em revisao pode ser reprovado.')
    c.status, c.decidido_por, c.decidido_em = CONTEUDO_REPROVADO, quem, datetime.utcnow()
    if (motivo or '').strip():
        c.briefing = (c.briefing + '\nReprovado: ' + motivo.strip())[:4000]
    await db.commit()
    return conteudo_dict(c)


async def enfileirar(db: AsyncSession, cid, quem):
    c = await _conteudo(db, cid)
    if c.status != CONTEUDO_APROVADO:
        raise ValueError('So um conteudo aprovado entra na fila.')
    c.status = CONTEUDO_FILA
    pub = MktPublicacao(conteudo_id=c.id, socio=c.socio, canal=c.canal, status=F.AGUARDANDO,
                        mensagem='' if F.conectado(c.canal, c.socio) else F.aviso_sem_conta(c.canal))
    db.add(pub)
    await db.commit()
    await db.refresh(pub)
    return pub_dict(pub)


def pub_dict(p: MktPublicacao):
    return {'id': p.id, 'conteudo_id': p.conteudo_id, 'socio': p.socio, 'canal': p.canal, 'status': p.status,
            'mensagem': p.mensagem, 'horario_publicacao': p.horario_publicacao, 'alcance': p.alcance,
            'permalink': p.permalink, 'conectado': F.conectado(p.canal, p.socio),
            'curtidas': p.curtidas, 'comentarios': p.comentarios, 'salvamentos': p.salvamentos}


async def fila(db: AsyncSession, socio=None):
    q = select(MktPublicacao, MktConteudo).join(MktConteudo, MktConteudo.id == MktPublicacao.conteudo_id).order_by(
        MktPublicacao.id.desc()).limit(200)
    if socio:
        q = q.where(MktPublicacao.socio == _socio(socio))
    return [dict(pub_dict(p), titulo=c.titulo, data_prevista=c.data_prevista, hora=c.hora)
            for p, c in (await db.execute(q)).all()]


async def reservar_publicacao(db: AsyncSession, pub_id):
    """Confere tudo e marca 'publicando'. Só uma rodada consegue a reserva. Sem conta, devolve 'aguardando_conta'."""
    p = await db.get(MktPublicacao, pub_id)
    if p is None:
        raise LookupError('Item da fila nao encontrado.')
    if p.status == F.PUBLICADO:
        raise ValueError('Este item ja foi publicado.')
    c = await _conteudo(db, p.conteudo_id)
    if not F.conectado(p.canal, p.socio):
        p.status, p.mensagem = F.AGUARDANDO, F.aviso_sem_conta(p.canal)
        await db.commit()
        return pub_dict(p)
    if not (c.legenda or '').strip():
        raise ValueError('Escreva a legenda antes de publicar.')
    if any(x['gravidade'] == OAB.BLOQUEIA for x in _pontos(c)):
        raise ValueError('A peça tem ponto que bloqueia a publicidade. Nada foi publicado.')
    nomes = json.loads(c.midias or '[]')
    F.conferir_midias(c.formato, nomes)
    MD.url_publica(nomes[0])
    agora = datetime.utcnow()
    r = await db.execute(update(MktPublicacao).where(
        MktPublicacao.id == pub_id, MktPublicacao.status != F.PUBLICADO,
        or_(MktPublicacao.status != F.PUBLICANDO, MktPublicacao.iniciado_em < agora - PRESA))
        .values(status=F.PUBLICANDO, iniciado_em=agora, mensagem='Enviando ao Instagram. Vídeo leva alguns minutos.')
        .execution_options(synchronize_session=False))
    await db.commit()
    if r.rowcount != 1:
        raise ValueError('Este item já está sendo publicado.')
    await db.refresh(p)
    return pub_dict(p)


async def executar_publicacao(pub_id):
    """Fala com o Instagram fora do laço do servidor e grava o resultado real. Sessão própria."""
    async with AsyncSessionLocal() as db:
        p = await db.get(MktPublicacao, pub_id)
        c = await _conteudo(db, p.conteudo_id)
        pedido = (p.canal, p.socio, c.formato, json.loads(c.midias or '[]'), c.legenda)
    r = await asyncio.to_thread(F.publicar, *pedido)
    async with AsyncSessionLocal() as db:
        p = await db.get(MktPublicacao, pub_id)
        p.status, p.mensagem = r['status'], r['mensagem']
        if r['status'] == F.PUBLICADO:
            p.publicado_em, p.media_id, p.permalink = datetime.utcnow(), r['media_id'], r['permalink']
            p.horario_publicacao = datetime.now(BRT).strftime('%H:%M')
        await db.commit()
        return pub_dict(p)


async def agendados(db: AsyncSession, agora=None):
    """Itens da fila com data e hora vencidas há no máximo 2 horas. Atraso maior não sai sozinho."""
    agora = agora or datetime.now(BRT).replace(tzinfo=None)
    q = select(MktPublicacao.id, MktConteudo.data_prevista, MktConteudo.hora).join(
        MktConteudo, MktConteudo.id == MktPublicacao.conteudo_id).where(
        MktPublicacao.status == F.AGUARDANDO, MktConteudo.data_prevista != '', MktConteudo.hora != '')
    return [i for i, d, h in (await db.execute(q)).all()
            if timedelta(0) <= agora - datetime.strptime(d + h, '%Y-%m-%d%H:%M') <= JANELA_AGENDADO]


async def atualizar_metricas(db: AsyncSession, dias=30):
    """Lê do Instagram os números das publicações recentes. -> (atualizadas, falhas)."""
    ig, ok, falhas = F._instagram(), 0, 0
    q = select(MktPublicacao).where(MktPublicacao.media_id != '',
                                    MktPublicacao.publicado_em >= datetime.utcnow() - timedelta(days=dias))
    for p in (await db.execute(q)).scalars().all():
        try:
            m = await asyncio.to_thread(ig.metricas, p.socio, p.media_id)
        except ig.ErroInstagram:
            falhas += 1
            continue
        for campo, v in m.items():
            if v is not None:
                setattr(p, campo, v)
        ok += 1
    await db.commit()
    return ok, falhas


async def registrar_metricas(db: AsyncSession, pub_id, dados: dict):
    p = await db.get(MktPublicacao, pub_id)
    if p is None:
        raise LookupError('Item da fila nao encontrado.')
    hora = (dados.get('horario_publicacao') or '').strip()
    if hora and not _HORA.match(hora):
        raise ValueError('Horario no formato HH:MM.')
    for campo in ('alcance', 'curtidas', 'comentarios', 'salvamentos'):
        v = dados.get(campo)
        if v is not None and (not isinstance(v, int) or v < 0):
            raise ValueError('Metricas sao numeros inteiros, zero ou mais.')
    p.horario_publicacao = hora or p.horario_publicacao
    for campo in ('alcance', 'curtidas', 'comentarios', 'salvamentos'):
        if dados.get(campo) is not None:
            setattr(p, campo, dados[campo])
    await db.commit()
    return pub_dict(p)


async def horarios(db: AsyncSession, socio, canal):
    if canal not in CANAIS:
        raise ValueError('Canal: instagram, tiktok ou youtube.')
    q = select(MktPublicacao).where(MktPublicacao.socio == _socio(socio), MktPublicacao.canal == canal)
    pubs = [pub_dict(p) for p in (await db.execute(q)).scalars().all()]
    return H.melhores_horarios(pubs, canal)
