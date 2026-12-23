# -*- coding: utf-8 -*-
"""Fila, lote e disparo do primeiro contato. Quem envia de verdade é `montar_envio`; o ciclo recebe o envio
por parâmetro, o que deixa os testes sem rede."""
import asyncio
import re
from datetime import datetime, timedelta

from sqlalchemy import func, select, update

from ..whatsapp import zapi
from ..whatsapp.models import NumeroWhatsapp
from . import bloqueio as B
from . import fila as F
from . import mensagens as M
from . import regras as R
from .modelos import AbordagemControle, AbordagemContato, AbordagemEnvio, AbordagemLote


async def numero_da_assessoria(db):
    """(numero, '') ou (None, motivo). Só aceita o número de papel 'abordagem' que não atende IA."""
    if not R.numero_id():
        return None, 'ABORDAGEM_NUMERO_ID nao configurado'
    n = (await db.execute(select(NumeroWhatsapp).where(NumeroWhatsapp.id == R.numero_id()))).scalars().first()
    if n is None or not n.ativo:
        return None, 'numero da assessoria nao encontrado ou inativo'
    if n.papel != 'abordagem' or n.atende_ia:
        return None, 'numero escolhido nao e o da assessoria de abordagem'
    return n, ''


def montar_envio():
    """Envio real: texto (sem assinatura automática, o texto já diz quem é) e, se houver, o áudio padrão."""
    def enviar(numero, telefone, texto):
        ok, info = zapi.enviar_texto(numero, telefone, texto, remetente='')
        if ok and R.audio_url():
            zapi.enviar_audio(numero, telefone, R.audio_url())
        return ok, info
    return enviar


async def _controle(db, agora: datetime) -> AbordagemControle:
    c = await db.get(AbordagemControle, 1)
    if c is None:
        c = AbordagemControle(id=1, enviados_dia=0, no_bloco=0, indice_bloco=0, falhas_seguidas=0,
                              parado=False, motivo_parada='')
        db.add(c)
    if c.dia != agora.date():
        c.dia = agora.date()
        c.enviados_dia = 0
    return c


async def lote_em_andamento(db):
    res = await db.execute(select(AbordagemLote).where(AbordagemLote.status == 'aprovado').order_by(AbordagemLote.id))
    return res.scalars().first()


async def informar_contato(db, processo_id, telefone, nome, origem_dado, quem, agora: datetime):
    """Uma pessoa informa o contato e de onde veio o dado. Commita. Levanta ValueError se não pode entrar."""
    tel = B.telefone_valido(telefone)
    if not tel:
        raise ValueError('telefone precisa ter DDI 55, DDD e numero')
    origem = (origem_dado or '').strip()
    if origem not in M.ORIGENS:
        raise ValueError('escolha de onde veio o dado: ' + ', '.join(M.ORIGENS))
    if (nome or '').strip() and not re.fullmatch(r"[^\W\d_][^\W\d_'.\- ]*(?: [^\W\d_][^\W\d_'.\- ]*)*", nome.strip()):
        raise ValueError('nome deve ter so letras')
    if processo_id not in await F.processos_aprovados(db):
        raise ValueError('processo nao esta com status aprovado_abordagem no radar')
    if await B.bloqueado(db, tel):
        raise ValueError('telefone esta na lista de bloqueio')
    existe = (await db.execute(select(AbordagemContato.id).where(AbordagemContato.telefone == tel))).first()
    if existe:
        raise ValueError('telefone ja informado: uma mensagem por pessoa')
    c = AbordagemContato(processo_id=processo_id, telefone=tel, nome=(nome or '').strip()[:200], origem_dado=origem[:300],
                         informado_por=quem, informado_em=agora, status='na_fila', atualizado_em=agora)
    db.add(c)
    await db.commit()
    return c


async def montar_lote(db, contato_ids, quem, agora: datetime):
    """Cria um lote em 'montado' com contatos que estão na fila. Commita."""
    ids = list(dict.fromkeys(contato_ids or []))
    if not ids:
        raise ValueError('lote vazio')
    contatos = (await db.execute(select(AbordagemContato).where(AbordagemContato.id.in_(ids)))).scalars().all()
    if len(contatos) != len(ids):
        raise ValueError('contato nao encontrado')
    aprovados = await F.processos_aprovados(db)
    for c in contatos:
        if c.status != 'na_fila' or c.lote_id is not None:
            raise ValueError('contato %s ja esta em lote ou ja foi tratado' % c.id)
        if c.processo_id not in aprovados:
            raise ValueError('processo %s nao esta aprovado para abordagem' % c.processo_id)
        if await B.bloqueado(db, c.telefone):
            raise ValueError('contato %s esta na lista de bloqueio' % c.id)
    lote = AbordagemLote(status='montado', criado_por=quem, criado_em=agora)
    db.add(lote)
    await db.flush()
    for c in contatos:
        c.lote_id = lote.id
    await db.commit()
    return lote


async def aprovar_lote(db, lote_id, quem, agora: datetime):
    """Só o admin chama (a rota exige requer_admin). Lote aprovado congela a lista. Commita."""
    lote = await db.get(AbordagemLote, lote_id)
    if lote is None or lote.status != 'montado':
        raise ValueError('lote nao esta montado')
    lote.status = 'aprovado'
    lote.aprovado_por = quem
    lote.aprovado_em = agora
    await db.commit()
    return lote


async def parar(db, motivo, agora: datetime):
    c = await _controle(db, agora)
    c.parado = True
    c.motivo_parada = (motivo or 'parada manual')[:300]
    await db.commit()


async def retomar(db, agora: datetime):
    c = await _controle(db, agora)
    c.parado = False
    c.motivo_parada = ''
    c.falhas_seguidas = 0
    await db.commit()


async def registrar_resposta(db, telefone, texto, agora: datetime) -> bool:
    """Chamar quando chegar resposta de quem recebeu o primeiro contato (webhook de WhatsApp).
    Se for pedido de saída, bloqueia para sempre. Commita. True se bloqueou."""
    tel = B.telefone_valido(telefone)
    if not tel:
        return False
    if not B.e_pedido_de_saida(texto):
        if not B.e_negativa_curta(texto):
            return False
        # "não, obrigado" só vale como saída de quem recebeu o primeiro contato (cliente responde "não" à triagem)
        abordado = (await db.execute(select(AbordagemContato.id).where(
            AbordagemContato.telefone == tel, AbordagemContato.status == 'enviado').limit(1))).first()
        if not abordado:
            return False
    bloqueou = await B.bloquear(db, tel, 'pedido de saida: ' + str(texto)[:200], 'resposta', agora)
    await db.commit()
    return bloqueou


async def _avancar_bloco(c: AbordagemControle, agora: datetime):
    """Depois de cada tentativa: próxima mensagem em alguns segundos, ou pausa ao fim do bloco."""
    c.no_bloco += 1
    tamanho, pausa_min = R.BLOCOS[c.indice_bloco % len(R.BLOCOS)]
    if c.no_bloco >= tamanho:
        c.no_bloco = 0
        c.indice_bloco += 1
        c.proximo_em = agora + timedelta(minutes=pausa_min)
    else:
        c.proximo_em = agora + timedelta(seconds=R.INTERVALOS_S[c.no_bloco % len(R.INTERVALOS_S)])


_TRAVA_CICLO = asyncio.Lock()


async def rodar_ciclo(db, agora: datetime, enviar) -> dict:
    """Um ciclo por vez neste processo; entre processos (cron e tela), a reserva do contato no banco decide."""
    async with _TRAVA_CICLO:
        return await _rodar_ciclo(db, agora, enviar)


async def _rodar_ciclo(db, agora: datetime, enviar) -> dict:
    """Uma passada. `enviar(numero, telefone, texto) -> (ok, info)`. Devolve {'acao', 'motivo'}.
    Toda pergunta ao banco é feita antes de enviar; cada trava sozinha impede o envio."""
    lote = await lote_em_andamento(db)
    motivo = R.travas(agora, lote)
    if motivo:
        return {'acao': 'bloqueado', 'motivo': motivo}
    if not R.dentro_da_janela(agora):
        return {'acao': 'espera', 'motivo': 'fora da janela de 9h30 a 17h em dia util'}
    c = await _controle(db, agora)
    if c.parado:
        await db.commit()
        return {'acao': 'parado', 'motivo': c.motivo_parada}
    if c.proximo_em and c.proximo_em > agora:
        await db.commit()
        return {'acao': 'espera', 'motivo': 'pausa entre mensagens ou blocos'}
    if c.enviados_dia >= R.teto_diario():
        await db.commit()
        return {'acao': 'espera', 'motivo': 'teto diario atingido'}
    numero, erro = await numero_da_assessoria(db)
    if numero is None:
        await db.commit()
        return {'acao': 'bloqueado', 'motivo': erro}

    contato = (await db.execute(select(AbordagemContato).where(
        AbordagemContato.lote_id == lote.id, AbordagemContato.status == 'na_fila')
        .order_by(AbordagemContato.id))).scalars().first()
    if contato is None:
        lote.status = 'encerrado'
        await db.commit()
        return {'acao': 'lote_encerrado', 'motivo': 'todos os contatos do lote foram tratados'}
    if await B.bloqueado(db, contato.telefone):
        contato.status = 'saiu'
        contato.atualizado_em = agora
        await db.commit()
        return {'acao': 'pulado', 'motivo': 'na lista de bloqueio'}
    if contato.processo_id not in await F.processos_aprovados(db):
        contato.status = 'removido'
        contato.atualizado_em = agora
        await db.commit()
        return {'acao': 'pulado', 'motivo': 'processo saiu do status aprovado_abordagem'}

    # Reserva ANTES de enviar. Se o processo cair no meio, o contato fica 'enviando' e não recebe de novo.
    texto = M.texto_primeiro_contato(contato.nome, contato.origem_dado)
    reserva = await db.execute(update(AbordagemContato).where(
        AbordagemContato.id == contato.id, AbordagemContato.status == 'na_fila')
        .values(status='enviando', atualizado_em=agora).execution_options(synchronize_session=False))
    await db.commit()
    if reserva.rowcount != 1:
        return {'acao': 'espera', 'motivo': 'contato ja esta sendo tratado por outra rodada'}
    for obj in (contato, lote, c, numero):
        await db.refresh(obj)
    ok, info = await asyncio.to_thread(enviar, numero, contato.telefone, texto)
    db.add(AbordagemEnvio(contato_id=contato.id, lote_id=lote.id, enviado_em=agora, ok=bool(ok),
                          info=str(info or '')[:300]))
    contato.status = 'enviado' if ok else 'falhou'
    contato.atualizado_em = agora
    c.enviados_dia += 1
    c.falhas_seguidas = 0 if ok else c.falhas_seguidas + 1
    await _avancar_bloco(c, agora)

    if c.falhas_seguidas >= R.LIMITE_FALHAS_SEGUIDAS:
        c.parado = True
        c.motivo_parada = '%d falhas seguidas de envio' % c.falhas_seguidas
    enviados = await db.scalar(select(func.count()).select_from(AbordagemEnvio).where(
        AbordagemEnvio.lote_id == lote.id, AbordagemEnvio.ok.is_(True))) or 0
    saidas = await db.scalar(select(func.count()).select_from(AbordagemContato).where(
        AbordagemContato.lote_id == lote.id, AbordagemContato.status == 'saiu')) or 0
    if R.excesso_de_saidas(enviados, saidas):
        c.parado = True
        c.motivo_parada = 'pedidos de saida acima de %d%% no lote' % round(R.TAXA_SAIDA_MAX * 100)
    await db.commit()
    return {'acao': 'enviado' if ok else 'falhou', 'motivo': '' if ok else str(info or '')[:200]}


async def rodar_agora(db, agora: datetime | None = None) -> dict:
    """Entrada do cron e da rota de disparo manual. As travas valem igual nos dois casos."""
    return await rodar_ciclo(db, agora or R.agora_brasilia(), montar_envio())


async def painel(db, agora: datetime) -> dict:
    """Números para a tela. Cada número aponta para a lista que o compõe (rotas de /contatos e /lotes)."""
    travas = R.travas(agora, await lote_em_andamento(db))
    cont = dict((await db.execute(select(AbordagemContato.status, func.count()).group_by(
        AbordagemContato.status))).all())
    c = await db.get(AbordagemControle, 1)
    return {
        'ligada': R.ligada(), 'data_minima': R.DATA_MINIMA.isoformat(), 'motivo_bloqueio': travas,
        'dentro_da_janela': R.dentro_da_janela(agora), 'teto_diario': R.teto_diario(),
        'contatos': cont, 'parado': bool(c and c.parado), 'motivo_parada': (c.motivo_parada if c else ''),
        'enviados_hoje': (c.enviados_dia if c and c.dia == agora.date() else 0),
    }
