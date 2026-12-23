# -*- coding: utf-8 -*-
"""Triagem de uma publicacao: classifica, sugere proximo passo e peca, calcula prazo e prepara o aviso (C1, C2).

Tudo fica como AGUARDANDO REVISAO. Quem decide e a equipe (aprovar, descartar, mandar aviso). O aviso so entra
na fila de aprovacao (whatsapp/aprovacao) e nunca sai sozinho. Sem rede e sem IA aqui.
"""
from datetime import date, datetime

from sqlalchemy import select

from .. import nucleos as N
from ..controladoria_motor import prazos_tribunal as PT
from . import avisos as AV
from . import classificador as CL
from . import passos as PS
from .modelo import AGUARDANDO, APROVADA, AVISO_NA_FILA, DESCARTADA, PublicacaoCliente, chave_de

OBRIGATORIOS = ('processo', 'texto', 'disponibilizacao', 'tribunal', 'area')


def _data(v):
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    return date.fromisoformat(str(v)[:10])


def triar(dados: dict, hoje=None) -> dict:
    """Calcula tudo o que a revisao precisa ver. Nao grava nada."""
    tipo_info = CL.classificar(dados['texto'])
    tipo = tipo_info['tipo']
    passo = PS.passo_do(tipo)
    area = N.nucleo(dados['area'])
    ramo = PT.ramo(dados['tribunal'], dados.get('orgao', ''), dados.get('classe', ''))
    dias = PS.prazo_recurso_dias(tipo, ramo)
    # sem prazo fixo (andamento, ata, audiencia, pericia): nao calcula termo, a equipe le o despacho
    cal = PT.calcular(dados['disponibilizacao'], dias, dados['tribunal'], orgao=dados.get('orgao', ''),
                      classe=dados.get('classe', ''), hoje=hoje) if dias is not None else {}
    quando = dados.get('quando', '')
    aviso = AV.texto(tipo, quando)
    if aviso and not AV.seguro(aviso):
        aviso = ''
    avisos = list(cal.get('avisos') or [])
    if tipo_info['confianca'] == 'baixa':
        avisos.append('Classificacao por regra fraca (andamento): abrir a publicacao e confirmar o tipo.')
    if not aviso and tipo in AV.MODELOS:
        avisos.append('Aviso ao cliente sem data da audiencia ou pericia: preencher antes de aprovar.')
    return {
        'tipo': tipo, 'confianca': tipo_info['confianca'], 'proximo_passo': passo['proximo_passo'],
        'peca_sugerida': passo['peca_sugerida'], 'termo_final': cal.get('termo_final') or '',
        'vencimento_interno': cal.get('vencimento_interno') or '',
        'fundamento': PS.fundamento_recurso(tipo, ramo),
        'avisos': avisos, 'aviso_cliente': aviso, 'area': area.chave if area else '',
        'socio': N.socio_da_area(dados['area']) if area else '',
    }


async def registrar(db, dados: dict, hoje=None):
    """Grava a publicacao triada. Idempotente pela chave (processo + data + texto).
    -> (publicacao, criada). Nao commita: quem chama faz o commit."""
    falta = [c for c in OBRIGATORIOS if not str(dados.get(c) or '').strip()]
    if falta:
        raise ValueError('campos obrigatorios faltando: %s' % ', '.join(falta))
    if N.nucleo(dados['area']) is None:
        raise ValueError('area desconhecida: %s' % dados['area'])
    disp = _data(dados['disponibilizacao']).isoformat()
    chave = chave_de(dados['processo'], disp, dados['texto'])
    ja = (await db.execute(select(PublicacaoCliente).where(PublicacaoCliente.chave == chave))).scalars().first()
    if ja:
        return ja, False
    t = triar(dict(dados, disponibilizacao=disp), hoje=hoje)
    pub = PublicacaoCliente(
        chave=chave, processo=dados['processo'].strip(), tribunal=dados['tribunal'].strip(),
        orgao=(dados.get('orgao') or '')[:200], area=t['area'], socio=t['socio'],
        cliente_nome=(dados.get('cliente_nome') or '')[:200], conversa_id=dados.get('conversa_id'),
        texto=dados['texto'], disponibilizacao=disp, tipo=t['tipo'], confianca=t['confianca'],
        proximo_passo=t['proximo_passo'], peca_sugerida=t['peca_sugerida'], termo_final=t['termo_final'],
        vencimento_interno=t['vencimento_interno'], fundamento=t['fundamento'], avisos=t['avisos'],
        aviso_cliente=t['aviso_cliente'], status=AGUARDANDO, criado_em=datetime.utcnow())
    db.add(pub)
    await db.flush()
    return pub, True


async def decidir(db, pub, usuario_email: str, acao: str, *, proximo_passo=None, aviso_cliente=None,
                  conversa=None, motivo=''):
    """Decisao da equipe. acao: 'aprovar' | 'descartar' | 'enviar_aviso'.
    'enviar_aviso' so cria o rascunho na fila de aprovacao da conversa; o envio e de outra pessoa."""
    if acao not in ('aprovar', 'descartar', 'enviar_aviso'):
        raise ValueError('acao invalida')
    if pub.status == AVISO_NA_FILA and acao == 'enviar_aviso':
        return pub
    if proximo_passo is not None:
        pub.proximo_passo = proximo_passo.strip()[:2000]
    if aviso_cliente is not None:
        pub.aviso_cliente = aviso_cliente.strip()[:2000]
    pub.revisado_por = usuario_email
    pub.revisado_em = datetime.utcnow()
    if acao == 'descartar':
        pub.status = DESCARTADA
        pub.decisao = (motivo or 'descartada pela equipe')[:500]
        return pub
    pub.status = APROVADA
    pub.decisao = (motivo or '')[:500]
    if acao == 'enviar_aviso':
        if not pub.aviso_cliente or not AV.seguro(pub.aviso_cliente):
            raise ValueError('aviso vazio ou com termo proibido: revisar o texto')
        if conversa is None:
            raise ValueError('publicacao sem conversa do WhatsApp: aviso fica so como rascunho')
        from ..whatsapp import aprovacao as AP
        await AP.enfileirar(db, conversa, pub.aviso_cliente, motivo='aviso de publicacao: %s' % pub.tipo,
                            tipo='resposta', pergunta='', area=pub.area, criado_por=usuario_email)
        pub.status = AVISO_NA_FILA
    return pub


def pronto_para_protocolar(pub) -> bool:
    """Ponto de encaixe do LegalMail/SYNC: so depois de aprovacao humana. Hoje nao protocola nada."""
    return pub.status in (APROVADA, AVISO_NA_FILA) and bool(pub.revisado_por)
