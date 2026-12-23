# -*- coding: utf-8 -*-
"""Financeiro por sócio: o que fala com o Asaas e grava no banco.

Regras que valem aqui (e são testadas em testes/teste_fin_socios.py):
  - a conta do Asaas sai SEMPRE de contas.conta_da_area(area); nunca de um campo da tela;
  - cobrança nunca nasce direto: contrato assinado (ou cadastro manual) vira RASCUNHO, uma pessoa
    aprova, e só então a cobrança é emitida;
  - toda criação é idempotente (rascunho por origem_ref; cobrança por external_reference; aviso por chave);
  - aviso da régua só vira 'aprovado' depois de conferir o status NA HORA; nada é enviado daqui.
Chamadas ao Asaas são síncronas (requests): rodam em thread para não travar o servidor.
"""
import asyncio
import hashlib
import os
import sys
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy import select, update

from . import contas as C
from . import modelos as M
from . import regua as R

# SISTEMA/backend/app/fin_socios_motor/servico.py -> raiz do projeto
_INTEGRACOES = Path(__file__).resolve().parents[4] / 'INTEGRACOES'


def _asaas():
    """(asaas_integration, asaas_cobranca) carregados da pasta INTEGRACOES."""
    if str(_INTEGRACOES) not in sys.path:
        sys.path.insert(0, str(_INTEGRACOES))
    import asaas_integration as ai
    import asaas_cobranca as ac
    return ai, ac


def _data(texto):
    return date.fromisoformat(str(texto)[:10])


# ------------------------------------------------------------------ régua

def _planejar_sync(socio, hoje, nao_cobrar):
    ai, ac = _asaas()
    cobrancas = []
    cobrancas += ai.listar_cobrancas(status='PENDING', due_date_ge=hoje.isoformat(),
                                     due_date_le=(hoje + timedelta(days=R.ANTES_DIAS)).isoformat(), socio=socio)
    cobrancas += ai.listar_cobrancas(status='OVERDUE', due_date_ge=(hoje - timedelta(days=max(R.ATRASOS))).isoformat(),
                                     due_date_le=hoje.isoformat(), socio=socio)
    return R.planejar(cobrancas, hoje, nao_cobrar,
                      status_agora=lambda pid: ac.obter_cobranca(pid, socio=socio))


async def _ids_nao_cobrar(db, socio):
    res = await db.execute(select(M.FinNaoCobrar.customer_id).where(M.FinNaoCobrar.socio == socio))
    return [r for r in res.scalars().all()]


async def gerar_lote(db, socio, hoje=None):
    """Monta os avisos de hoje da conta do sócio. Só grava o que é novo (chave única)."""
    if not C.conectado(socio):
        return {'conectado': False, 'novos': 0}
    hoje = hoje or date.today()
    nao = await _ids_nao_cobrar(db, socio)
    try:
        plano = await asyncio.to_thread(_planejar_sync, socio, hoje, nao)
    except Exception:
        return {'conectado': True, 'erro': 'O Asaas não respondeu agora. Tente de novo em instantes.', 'novos': 0}
    novos = 0
    for it in plano['itens']:
        ja = await db.scalar(select(M.FinReguaItem.id).where(M.FinReguaItem.chave == it['chave']))
        if ja:
            continue
        db.add(M.FinReguaItem(socio=socio, lote=hoje.isoformat(), status='pendente', **it))
        novos += 1
    await db.commit()
    motivos = {}
    for ig in plano['ignorados']:
        motivos[ig['motivo']] = motivos.get(ig['motivo'], 0) + 1
    return {'conectado': True, 'novos': novos, 'lote': hoje.isoformat(), 'nao_entraram': motivos}


async def listar_regua(db, socio, status=None):
    q = select(M.FinReguaItem).where(M.FinReguaItem.socio == socio)
    if status:
        q = q.where(M.FinReguaItem.status == status)
    res = await db.execute(q.order_by(M.FinReguaItem.vencimento, M.FinReguaItem.id))
    return [item_regua_dict(i) for i in res.scalars().all()]


def item_regua_dict(i):
    return {
        'id': i.id, 'payment_id': i.payment_id, 'cliente': i.cliente_nome, 'valor': i.valor,
        'vencimento': i.vencimento, 'etapa': i.etapa, 'etapa_texto': R.ETAPA_TEXTO.get(i.etapa, i.etapa),
        'status': i.status, 'lote': i.lote, 'decidido_por': i.decidido_por,
    }


async def decidir_itens(db, socio, ids, acao, quem):
    """acao: 'aprovar' ou 'recusar'. Só mexe nos itens da conta do próprio sócio e ainda pendentes.
    Aprovar confere o status no Asaas NA HORA: quem já pagou sai como pago_na_hora."""
    if acao not in ('aprovar', 'recusar'):
        raise ValueError('ação inválida')
    res = await db.execute(select(M.FinReguaItem).where(
        M.FinReguaItem.id.in_(list(ids)), M.FinReguaItem.socio == socio, M.FinReguaItem.status == 'pendente'))
    contagem = {'aprovados': 0, 'pagos_na_hora': 0, 'sem_consulta': 0, 'recusados': 0}
    ai, ac = _asaas()
    for it in res.scalars().all():
        if acao == 'recusar':
            it.status, it.decidido_por = 'recusado', quem
            contagem['recusados'] += 1
            continue
        agora = await asyncio.to_thread(ac.obter_cobranca, it.payment_id, socio=socio)
        if agora is None:
            contagem['sem_consulta'] += 1          # sem confirmar, não aprova
            continue
        if not R.aberta(agora.get('status')):
            it.status, it.motivo, it.decidido_por = 'pago_na_hora', agora.get('status') or '', quem
            contagem['pagos_na_hora'] += 1
            continue
        it.status, it.decidido_por = 'aprovado', quem
        contagem['aprovados'] += 1
    await db.commit()
    return contagem


# ------------------------------------------------------------------ não cobrar

async def listar_nao_cobrar(db, socio):
    res = await db.execute(select(M.FinNaoCobrar).where(M.FinNaoCobrar.socio == socio)
                           .order_by(M.FinNaoCobrar.nome))
    return [{'id': n.id, 'customer_id': n.customer_id, 'nome': n.nome, 'motivo': n.motivo} for n in res.scalars().all()]


async def incluir_nao_cobrar(db, socio, customer_id, nome='', motivo=''):
    customer_id = (customer_id or '').strip()
    if not customer_id:
        raise ValueError('informe o id do cliente no Asaas')
    ja = await db.scalar(select(M.FinNaoCobrar).where(
        M.FinNaoCobrar.socio == socio, M.FinNaoCobrar.customer_id == customer_id))
    if ja:
        return ja, False
    n = M.FinNaoCobrar(socio=socio, customer_id=customer_id, nome=nome or '', motivo=motivo or '')
    db.add(n)
    await db.commit()
    return n, True


async def remover_nao_cobrar(db, socio, nid):
    n = await db.get(M.FinNaoCobrar, nid)
    if n is None or n.socio != socio:
        return False
    await db.delete(n)
    await db.commit()
    return True


# ------------------------------------------------------------------ rascunhos de cobrança

def _ref_manual(area, cpf, valor, vencimento, descricao):
    base = '|'.join([area, cpf, '%.2f' % float(valor), vencimento, descricao or ''])
    return 'manual-' + hashlib.sha1(base.encode('utf-8')).hexdigest()[:16]


async def abrir_rascunho(db, area, dados, origem='manual', origem_ref=''):
    """Cria o rascunho. Não fala com o Asaas. Mesmo pedido duas vezes = o mesmo rascunho."""
    socio = C.conta_da_area(area)
    nome = (dados.get('cliente_nome') or '').strip()
    cpf = ''.join(ch for ch in str(dados.get('cpf_cnpj') or '') if ch.isdigit())
    try:
        valor = float(dados.get('valor') or 0)
        vencimento = _data(dados.get('vencimento')).isoformat()
    except (TypeError, ValueError):
        raise ValueError('valor ou vencimento inválido')
    if not nome or valor <= 0 or not cpf:
        raise ValueError('informe nome, CPF ou CNPJ e um valor maior que zero')
    descricao = (dados.get('descricao') or '').strip()[:500]
    ref = origem_ref or _ref_manual(area, cpf, valor, vencimento, descricao)
    ja = await db.scalar(select(M.FinRascunhoCobranca).where(
        M.FinRascunhoCobranca.origem == origem, M.FinRascunhoCobranca.origem_ref == ref))
    if ja:
        return ja, False
    r = M.FinRascunhoCobranca(area=area, socio=socio, origem=origem, origem_ref=ref, cliente_nome=nome,
                              cpf_cnpj=cpf, valor=valor, vencimento=vencimento, descricao=descricao)
    db.add(r)
    await db.commit()
    return r, True


async def listar_rascunhos(db, socio):
    res = await db.execute(select(M.FinRascunhoCobranca).where(M.FinRascunhoCobranca.socio == socio)
                           .order_by(M.FinRascunhoCobranca.id.desc()).limit(200))
    return [rascunho_dict(r) for r in res.scalars().all()]


def rascunho_dict(r):
    return {'id': r.id, 'area': r.area, 'cliente': r.cliente_nome, 'valor': r.valor, 'vencimento': r.vencimento,
            'descricao': r.descricao, 'origem': r.origem, 'status': r.status, 'aprovado_por': r.aprovado_por,
            'payment_id': r.payment_id, 'erro': r.erro}


async def _do_socio(db, rid, socio):
    r = await db.get(M.FinRascunhoCobranca, rid)
    if r is None or r.socio != socio:
        return None
    return r


async def aprovar_rascunho(db, socio, rid, quem):
    r = await _do_socio(db, rid, socio)
    if r is None:
        raise LookupError('rascunho não encontrado')
    if r.status == 'rascunho':
        r.status, r.aprovado_por = 'aprovado', quem
        await db.commit()
    return r


_EMITINDO = set()      # rascunhos em emissão agora neste processo


async def emitir_rascunho(db, socio, rid, quem=''):
    """Emite a cobrança na conta da área. Precisa estar aprovado. Repetir não cria segunda cobrança.

    A trava vem ANTES de ler o rascunho: se a leitura viesse primeiro, o segundo clique podia ler 'aprovado', esperar a
    primeira emissão terminar e emitir de novo."""
    if rid in _EMITINDO:
        raise ValueError('essa cobrança já está sendo emitida')
    _EMITINDO.add(rid)
    try:
        return await _emitir_com_trava(db, socio, rid)
    finally:
        _EMITINDO.discard(rid)


async def _emitir_com_trava(db, socio, rid):
    r = await _do_socio(db, rid, socio)
    if r is None:
        raise LookupError('rascunho não encontrado')
    if r.status == 'emitido':
        return r
    if r.status not in ('aprovado', 'emitindo'):
        raise ValueError('aprove o rascunho antes de emitir a cobrança')
    conta = C.conta_da_area(r.area)              # a conta vem da área, não do registro nem da tela
    if conta != socio or not C.conectado(conta):
        raise PermissionError('conta do Asaas desta área não está conectada ou não é a sua')
    ai, ac = _asaas()

    # 'emitindo' que sobrou de uma queda do serviço pode ser retomado: criar_cobranca procura no Asaas pela
    # referência antes de criar.
    return await _emitir_reservado(db, r, conta, ai, ac)


async def _emitir_reservado(db, r, conta, ai, ac):
    reserva = await db.execute(update(type(r)).where(type(r).id == r.id, type(r).status == r.status)
                               .values(status='emitindo').execution_options(synchronize_session=False))
    await db.commit()
    if reserva.rowcount != 1:            # mudou entre a leitura e a reserva
        raise ValueError('essa cobrança já está sendo emitida')
    await db.refresh(r)

    def _emitir():
        cliente, _criado, erros = ac.garantir_cliente(r.cliente_nome, r.cpf_cnpj, executar=True, socio=conta)
        if not cliente:
            return None, erros
        cobranca, _ja, erros = ac.criar_cobranca(
            cliente['id'], r.valor, r.vencimento, r.descricao, 'fin-socios-rascunho-%d' % r.id,
            executar=True, socio=conta)
        return cobranca, erros

    try:
        cobranca, erros = await asyncio.to_thread(_emitir)
    except Exception as e:
        cobranca, erros = None, [str(e)[:200]]
    if not cobranca or not cobranca.get('id'):
        r.status = 'aprovado'
        r.erro = '; '.join(erros or ['falha ao emitir'])[:500]
        await db.commit()
        return r
    r.status, r.payment_id, r.erro = 'emitido', cobranca['id'], ''
    await db.commit()
    return r


# ------------------------------------------------------------------ envio do aviso aprovado

ENVIO_LIGADO_VARIAVEL = 'FIN_REGUA_WHATSAPP_ON'


def envio_ligado():
    """Chave do .env. Desligada por padrão: sem ela, o aviso aprovado fica aprovado e não sai."""
    return (os.getenv(ENVIO_LIGADO_VARIAVEL) or '').strip().lower() in ('1', 'true', 'sim', 'on')


def texto_aviso(it):
    """Aviso curto e sem promessa: valor, vencimento e o que fazer se já pagou. Nada de honorário ou prazo legal."""
    try:
        venc = date.fromisoformat(str(it.vencimento)[:10]).strftime('%d/%m/%Y')
    except ValueError:
        venc = str(it.vencimento)
    valor = ('R$ {:,.2f}'.format(float(it.valor or 0))).replace(',', 'X').replace('.', ',').replace('X', '.')
    nome = (it.cliente_nome or '').strip().split(' ')[0] if it.cliente_nome else ''
    cumprimento = 'Olá, %s.' % nome if nome else 'Olá.'
    if it.etapa == 'antes':
        corpo = 'Passando para lembrar da cobrança de %s com vencimento em %s.' % (valor, venc)
    elif it.etapa == 'no_dia':
        corpo = 'Hoje vence a cobrança de %s.' % valor
    else:
        corpo = 'A cobrança de %s, com vencimento em %s, consta em aberto.' % (valor, venc)
    return '%s %s Se já pagou, desconsidere esta mensagem.' % (cumprimento, corpo)


async def numero_do_socio(db, socio):
    """WhatsApp do sócio para o aviso: o de clientes primeiro, depois o comercial. None se não houver."""
    from ..whatsapp.models import NumeroWhatsapp
    for papel in ('clientes', 'comercial'):
        n = await db.scalar(select(NumeroWhatsapp).where(
            NumeroWhatsapp.socio == socio, NumeroWhatsapp.papel == papel, NumeroWhatsapp.ativo == True))  # noqa: E712
        if n is not None:
            return n
    return None


async def enviar_avisos_aprovados(db, socio, quem):
    """Manda pelo WhatsApp do sócio os avisos da régua já APROVADOS. Só com FIN_REGUA_WHATSAPP_ON ligado.
    Cada item é conferido no Asaas antes (ainda aberto) e só vira 'enviado' se o WhatsApp confirmar."""
    if not envio_ligado():
        return {'ligado': False, 'enviados': 0, 'falhas': 0, 'sem_telefone': 0,
                'motivo': 'envio desligado (%s)' % ENVIO_LIGADO_VARIAVEL}
    numero = await numero_do_socio(db, socio)
    if numero is None:
        return {'ligado': True, 'enviados': 0, 'falhas': 0, 'sem_telefone': 0,
                'motivo': 'o sócio não tem WhatsApp ativo cadastrado'}
    from ..whatsapp import zapi
    ai, ac = _asaas()
    res = await db.execute(select(M.FinReguaItem).where(
        M.FinReguaItem.socio == socio, M.FinReguaItem.status == 'aprovado'))
    contagem = {'ligado': True, 'enviados': 0, 'falhas': 0, 'sem_telefone': 0, 'motivo': ''}
    for it in res.scalars().all():
        agora = await asyncio.to_thread(ac.obter_cobranca, it.payment_id, socio=socio)
        if agora is None:
            continue                               # sem conferir no Asaas, não envia
        if not R.aberta(agora.get('status')):
            it.status, it.decidido_por = 'pago_na_hora', quem
            continue
        cli = await asyncio.to_thread(ai.obter_cliente, it.customer_id, socio=socio) if it.customer_id else None
        bruto = (cli or {}).get('mobilePhone') or (cli or {}).get('phone') or ''
        tel = ai.formatar_telefone_para_whatsapp(bruto) if bruto else ''
        if not tel:
            contagem['sem_telefone'] += 1
            continue
        ok, _info = await asyncio.to_thread(zapi.enviar_texto, numero, tel, texto_aviso(it), '')
        if ok:
            it.status, it.decidido_por = 'enviado', quem
            contagem['enviados'] += 1
        else:
            contagem['falhas'] += 1
    await db.commit()
    return contagem


# ------------------------------------------------------------------ painel

def _resumo_sync(socio, hoje):
    ai, _ac = _asaas()
    vencidas = ai.listar_cobrancas(status='OVERDUE', due_date_le=hoje.isoformat(), socio=socio)
    a_vencer = ai.listar_cobrancas(status='PENDING', due_date_ge=hoje.isoformat(),
                                   due_date_le=(hoje + timedelta(days=7)).isoformat(), socio=socio)
    return {'vencidas': vencidas, 'a_vencer': a_vencer}


def _soma(lista):
    return {'quantidade': len(lista), 'valor': round(sum(float(c.get('value') or 0) for c in lista), 2)}


async def resumo(hoje=None):
    """Visão separada por sócio e somada (só as contas conectadas). Sem conexão, sem número."""
    hoje = hoje or date.today()
    saida, somado = {}, {'vencidas': {'quantidade': 0, 'valor': 0.0}, 'a_vencer_7_dias': {'quantidade': 0, 'valor': 0.0}}
    algum = False
    for s in C.SOCIOS:
        if not C.conectado(s):
            saida[s] = {'conectado': False}
            continue
        try:
            dados = await asyncio.to_thread(_resumo_sync, s, hoje)
        except Exception:
            saida[s] = {'conectado': True, 'erro': 'O Asaas não respondeu agora.'}
            continue
        algum = True
        v, a = _soma(dados['vencidas']), _soma(dados['a_vencer'])
        saida[s] = {'conectado': True, 'vencidas': v, 'a_vencer_7_dias': a}
        somado['vencidas']['quantidade'] += v['quantidade']
        somado['vencidas']['valor'] = round(somado['vencidas']['valor'] + v['valor'], 2)
        somado['a_vencer_7_dias']['quantidade'] += a['quantidade']
        somado['a_vencer_7_dias']['valor'] = round(somado['a_vencer_7_dias']['valor'] + a['valor'], 2)
    return {'socios': saida, 'somado': somado if algum else None}


async def lista_cobrancas(socio, situacao, hoje=None):
    """Lista que compõe um número do resumo: situacao 'vencidas' ou 'a_vencer_7_dias'."""
    if situacao not in ('vencidas', 'a_vencer_7_dias'):
        raise ValueError('situação inválida')
    if not C.conectado(socio):
        return []
    hoje = hoje or date.today()
    dados = await asyncio.to_thread(_resumo_sync, socio, hoje)
    brutos = dados['vencidas'] if situacao == 'vencidas' else dados['a_vencer']
    return [{'payment_id': c.get('id'), 'cliente_id': c.get('customer'), 'valor': float(c.get('value') or 0),
             'vencimento': c.get('dueDate'), 'status': c.get('status')} for c in brutos]
