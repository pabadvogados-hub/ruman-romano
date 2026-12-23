# -*- coding: utf-8 -*-
"""Prazo e audiência na Agenda, por botão, com aprovação (C1).

Fluxo: quem está na controladoria pede (botão) -> vira PEDIDO pendente -> um dos dois sócios aprova ->
só então o evento é criado no Google Agenda (agenda_google). Recusado não cria nada. Falha no Google
fica registrada no pedido (status 'falhou') e pode ser tentada de novo por quem aprova.
Nada aqui envia mensagem ao cliente.
"""
import re
from datetime import date, datetime

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base

PENDENTE, APROVADO, RECUSADO, CRIADO, FALHOU = 'pendente', 'aprovado', 'recusado', 'criado', 'falhou'
TIPOS = ('prazo', 'audiencia')


class PedidoAgenda(Base):
    __tablename__ = 'publicacoes_agenda_pedidos'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    publicacao_id: Mapped[int] = mapped_column(Integer, index=True)
    tipo: Mapped[str] = mapped_column(String(20))              # prazo | audiencia
    titulo: Mapped[str] = mapped_column(String(200), default='')
    data: Mapped[str] = mapped_column(String(10))              # AAAA-MM-DD
    hora: Mapped[str] = mapped_column(String(5), default='')   # HH:MM (só audiência)
    processo: Mapped[str] = mapped_column(String(60), default='')
    status: Mapped[str] = mapped_column(String(20), default=PENDENTE)
    pedido_por: Mapped[str] = mapped_column(String(200), default='')
    decidido_por: Mapped[str] = mapped_column(String(200), default='')
    evento_ref: Mapped[str] = mapped_column(String(200), default='')
    erro: Mapped[str] = mapped_column(Text, default='')
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


def validar(tipo, data, hora=''):
    if tipo not in TIPOS:
        raise ValueError('tipo deve ser prazo ou audiência')
    try:
        d = date.fromisoformat(str(data)[:10])
    except ValueError:
        raise ValueError('data deve ser AAAA-MM-DD')
    h = (hora or '').strip()
    if tipo == 'audiencia' and h and not re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d', h):
        raise ValueError('hora deve ser HH:MM')
    return d.isoformat(), h if tipo == 'audiencia' else ''


def criar_evento(pedido):
    """Chama o Google Agenda. Devolve a referência do evento. Qualquer erro sobe para quem chama."""
    from .. import agenda_google as AG
    if pedido.tipo == 'prazo':
        ev = AG.criar_prazo(pedido.titulo, pedido.data, descricao=pedido.processo and 'Processo %s' % pedido.processo or '',
                            processo=pedido.processo or '')
    else:
        ev = AG.criar_audiencia(pedido.titulo, pedido.data, hora=pedido.hora or None,
                                descricao=pedido.processo and 'Processo %s' % pedido.processo or '',
                                processo=pedido.processo or '')
    if isinstance(ev, dict):
        return str(ev.get('id') or ev.get('htmlLink') or 'criado')[:200]
    return str(ev or 'criado')[:200]
