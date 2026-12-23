# -*- coding: utf-8 -*-
"""Comercial por área e por sócio (D1). Função pura: recebe dicionários já lidos do banco (ver leitura.py).

Conversa esperada: id, nome, produto (chave da área ou ''), socio_numero, etapa, status, criado_em,
atualizado_em, nao_lidas, responsavel, motivo (motivo do robô para desqualificar, se houver).
Mensagem: conversa_id, origem ('contato' | 'ia' | 'atendente'), criado_em.
Movimento: conversa_id, para_etapa, bloqueado, criado_em (cada troca de coluna no CRM).
"""

from .. import nucleos as N
from ..whatsapp import funis as F
from . import regras as R

ASSINADOS = {F.GANHO, 'Assinado'}
QUALIFICADOS = {F.AGUARDANDO_EQUIPE, F.CONSULTA, F.DOCUMENTOS, F.CONTRATO, 'Requerimento / Recurso no INSS'} | ASSINADOS
SEM_MOTIVO = 'Motivo não registrado'


def _socio(c):
    area = R.chave_area(c.get('produto'))
    return N.socio_da_area(area) if area else (c.get('socio_numero') or '')


def _item(c, socio, quando=None, horas=None, extra=None):
    area = R.chave_area(c.get('produto'))
    it = {'tipo': 'conversa', 'id': c['id'], 'titulo': c.get('nome') or 'Contato sem nome', 'area': area,
          'socio': socio, 'etapa': c.get('etapa') or '', 'responsavel': c.get('responsavel') or '',
          'quando': quando or c.get('atualizado_em'), 'motivo': '', 'horas': horas}
    it.update(extra or {})
    return it


def _primeiras(mensagens):
    """conversa_id -> (primeiro contato, primeira resposta da equipe ou da IA depois dele)."""
    contatos, respostas = {}, {}
    for m in mensagens:
        cid, quando = m['conversa_id'], m['criado_em']
        if m['origem'] == 'contato':
            if cid not in contatos or quando < contatos[cid]:
                contatos[cid] = quando
        elif m['origem'] in ('ia', 'atendente'):
            respostas.setdefault(cid, []).append(quando)
    saida = {}
    for cid, primeiro in contatos.items():
        depois = [q for q in respostas.get(cid, []) if q >= primeiro]
        saida[cid] = (primeiro, min(depois) if depois else None)
    return saida


def apurar(conversas, mensagens, movimentos, motivos, hoje, dias=7):
    """-> apuracao (ver numeros.py). `motivos`: {conversa_id ou telefone: motivo} do robô."""
    agora = R.agora()
    atual, ant = R.janelas(hoje, dias)
    por_id = {c['id']: c for c in conversas}
    primeiras = _primeiras(mensagens)

    def com_motivo(c):
        return motivos.get(c['id']) or motivos.get(c.get('telefone')) or SEM_MOTIVO

    chegaram = [c for c in conversas if R.na_janela(c['criado_em'], atual)]
    chegaram_ant = [c for c in conversas if R.na_janela(c['criado_em'], ant)]

    def tempo(janela):
        saida = []
        for c in conversas:
            if not R.na_janela(c['criado_em'], janela) or c['id'] not in primeiras:
                continue
            _, resp = primeiras[c['id']]
            if resp is None:
                continue
            horas = R.horas_entre(primeiras[c['id']][0], resp)
            saida.append(_item(c, _socio(c), quando=resp, horas=horas))
        return saida

    def fechados(janela):
        vistos, saida = set(), []
        for mv in sorted(movimentos, key=lambda m: m['criado_em']):
            c = por_id.get(mv['conversa_id'])
            if c is None or mv['bloqueado'] or mv['para_etapa'] not in ASSINADOS:
                continue
            if not R.na_janela(mv['criado_em'], janela) or c['id'] in vistos:
                continue
            vistos.add(c['id'])
            saida.append(_item(c, _socio(c), quando=mv['criado_em']))
        return saida

    aguardando = [c for c in conversas if c.get('nao_lidas', 0) > 0 and c.get('status') != 'fechado']
    sem_resposta = [c for c in aguardando
                    if R.horas_entre(c['atualizado_em'], agora) >= R.HORAS_SEM_RESPOSTA]

    def de(lista, extra=None):
        return [_item(c, _socio(c), extra=extra(c) if extra else None) for c in lista]

    # pós-venda (A8): cliente que escreveu e a equipe/IA não respondeu há 24 h ou mais
    ultimo_contato, ultima_saida = {}, {}
    for m in mensagens:
        cid, quando = m['conversa_id'], m['criado_em']
        if m['origem'] == 'contato':
            ultimo_contato[cid] = max(quando, ultimo_contato.get(cid, quando))
        elif m['origem'] in ('ia', 'atendente'):
            ultima_saida[cid] = max(quando, ultima_saida.get(cid, quando))
    clientes_sem = []
    for c in conversas:
        if not (c.get('papel_numero') == 'clientes' or c.get('pipeline_id') == F.CLIENTES):
            continue                                  # mesmo critério de e_cliente do orquestrador
        ult = ultimo_contato.get(c['id'])
        if ult is None or (ultima_saida.get(c['id']) and ultima_saida[c['id']] >= ult):
            continue
        if R.horas_entre(ult, agora) >= R.HORAS_SEM_RESPOSTA:
            clientes_sem.append(c)

    def ind(rotulo, itens, anterior=None, tempo=False):
        d = {'rotulo': rotulo, 'itens': itens, 'anterior': anterior}
        if tempo:
            d['tempo'] = True
        return d

    return {
        'chegaram': ind('Chegaram', de(chegaram), de(chegaram_ant)),
        'qualificados': ind('Qualificados', de([c for c in conversas if c['etapa'] in QUALIFICADOS])),
        'desqualificados': ind('Desqualificados', de(
            [c for c in conversas if c['etapa'] == F.DESQUALIFICADO],
            extra=lambda c: {'motivo': com_motivo(c)})),
        'aguardando_contrato': ind('Aguardando contrato', de([c for c in conversas if c['etapa'] == F.CONTRATO])),
        'assinados': ind('Assinados', de([c for c in conversas if c['etapa'] in ASSINADOS])),
        'fechados_semana': ind('Fechados na semana', fechados(atual), fechados(ant)),
        'aguardando_resposta': ind('Aguardando resposta', de(aguardando)),
        'sem_resposta_cobrar': ind('Sem resposta há mais de 24 h', de(sem_resposta)),
        'clientes_sem_resposta': ind('Clientes sem resposta há 24 h ou mais', de(clientes_sem)),
        'primeira_resposta': ind('Tempo da primeira resposta', tempo(atual), tempo(ant), tempo=True),
    }
