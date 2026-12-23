# -*- coding: utf-8 -*-
"""Única parte do painel que lê o banco. Entrega listas de dicionários para comercial.py e juridico.py.

Lê com SQLAlchemy (conversas, mensagens, processos, trilha do CRM) e, em sqlite direto, as tabelas que
os robôs já gravam (prazos DJEN, fila de peças, audiências, motivo do robô). Tabela que ainda não existe
no banco conta como vazia: o painel mostra o vazio, não quebra.
"""
import asyncio
import sqlite3
from datetime import datetime, timedelta

from sqlalchemy import select

from ..config import settings
from ..juridico.models import Processo
from ..whatsapp.models import Conversa, Mensagem, MoveBoard, NumeroWhatsapp
from . import comercial, juridico
from . import regras as R

JANELA_HISTORICO_DIAS = 60   # mensagens e trilha do CRM mais antigas que isso não entram na conta


def _caminho_sqlite():
    url = settings.DATABASE_URL
    return url.split(':///', 1)[1] if ':///' in url else ''


def _tem_tabela(c, nome):
    return c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (nome,)).fetchone() is not None


def _ler_sqlite(caminho, limite_historico):
    saida = {'prazos': [], 'pecas': [], 'audiencias': [], 'motivos': {}}
    if not caminho:
        return saida
    try:
        c = sqlite3.connect(caminho, timeout=30)
    except sqlite3.Error:
        return saida
    c.row_factory = sqlite3.Row
    try:
        if _tem_tabela(c, 'djen_prazos'):
            for r in c.execute('SELECT chave, processo, ato, vencimento_interno FROM djen_prazos'):
                saida['prazos'].append({'chave': r['chave'], 'processo': r['processo'] or '', 'ato': r['ato'] or '',
                                        'vencimento': R.data_de(r['vencimento_interno'])})
        if _tem_tabela(c, 'producao_fila'):
            for r in c.execute('SELECT id, processo_numero, skill, status, criado_em FROM producao_fila'):
                quando = datetime.fromtimestamp(r['criado_em']).isoformat() if r['criado_em'] else ''
                saida['pecas'].append({'id': r['id'], 'processo': r['processo_numero'] or '', 'skill': r['skill'] or '',
                                       'status': r['status'] or '', 'criado_em': quando})
        if _tem_tabela(c, 'audiencia_registro'):
            for r in c.execute('SELECT processo, data, subtipo, status FROM audiencia_registro'):
                saida['audiencias'].append({'processo': r['processo'] or '', 'data': R.data_de(r['data']),
                                            'subtipo': r['subtipo'] or '', 'status': r['status'] or ''})
        if _tem_tabela(c, 'agentes_ia_decisoes'):
            for r in c.execute('SELECT conversa_ref, motivo FROM agentes_ia_decisoes '
                               "WHERE resultado = 'desqualificado' AND conversa_ref <> '' ORDER BY id"):
                ref = r['conversa_ref']
                chave = int(ref) if ref.isdigit() else ref
                saida['motivos'][chave] = r['motivo'] or ''
    finally:
        c.close()
    return saida


async def apurar_tudo(db, hoje=None, dias=7):
    """-> {'hoje', 'dias', 'comercial': apuracao, 'juridico': apuracao} (ver numeros.py)."""
    hoje = hoje or R.agora().date()
    agora = R.agora()
    desde = datetime.combine(hoje - timedelta(days=JANELA_HISTORICO_DIAS), datetime.min.time())
    numeros = {n.id: n for n in (await db.execute(select(NumeroWhatsapp))).scalars()}

    conversas = []
    for c in (await db.execute(select(Conversa))).scalars():
        n = numeros.get(c.numero_id)
        conversas.append({'id': c.id, 'nome': c.contato_nome or '', 'telefone': c.contato_telefone or '',
                          'produto': c.produto or '', 'socio_numero': (n.socio if n else '') or '',
                          'etapa': c.etapa or '', 'status': c.status or '',
                          'criado_em': c.criado_em or agora, 'atualizado_em': c.atualizado_em or c.criado_em or agora,
                          'nao_lidas': c.nao_lidas or 0, 'responsavel': c.atendente_email or '',
                          'papel_numero': (n.papel if n else '') or '', 'pipeline_id': c.pipeline_id or 0})

    mensagens = [{'conversa_id': m.conversa_id, 'origem': m.origem, 'criado_em': m.criado_em}
                 for m in (await db.execute(select(Mensagem).where(Mensagem.criado_em >= desde))).scalars()]

    movimentos = []
    for mv in (await db.execute(select(MoveBoard).where(MoveBoard.bloqueado == 0))).scalars():
        quando = _quando(mv.criado_em)
        if quando is None or quando < desde:
            continue
        movimentos.append({'conversa_id': mv.conversa_id, 'para_etapa': mv.para_etapa or '',
                           'bloqueado': mv.bloqueado or 0, 'criado_em': quando})

    processos = [{'id': p.id, 'numero': p.numero or '', 'area': p.area or '', 'fase': p.fase or '',
                  'responsavel': p.responsavel or '', 'data_distribuicao': p.data_processo or '',
                  'encerrado': bool(p.encerrado)}
                 for p in (await db.execute(select(Processo))).scalars()]

    bruto = await asyncio.to_thread(_ler_sqlite, _caminho_sqlite(), desde)

    com = comercial.apurar(conversas, mensagens, movimentos, bruto['motivos'], hoje, dias)
    jur = juridico.apurar(processos, bruto['prazos'], bruto['pecas'], bruto['audiencias'], hoje)
    return {'hoje': hoje, 'dias': dias, 'comercial': com, 'juridico': jur}


def _quando(valor):
    if isinstance(valor, datetime):
        return valor
    s = str(valor or '').strip().replace('Z', '')
    try:
        return datetime.fromisoformat(s.replace(' ', 'T'))
    except ValueError:
        d = R.data_de(s)
        return datetime.combine(d, datetime.min.time()) if d else None
