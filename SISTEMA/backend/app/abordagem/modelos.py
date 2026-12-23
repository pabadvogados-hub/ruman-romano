# -*- coding: utf-8 -*-
"""Tabelas do primeiro contato. Prefixo abordagem_ e só deste módulo."""
from datetime import date, datetime
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base


class AbordagemLote(Base):
    __tablename__ = 'abordagem_lotes'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    status: Mapped[str] = mapped_column(String(20), default='montado')  # montado | aprovado | suspenso | encerrado
    criado_por: Mapped[str] = mapped_column(String(200), default='')
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    aprovado_por: Mapped[str] = mapped_column(String(200), default='')
    aprovado_em: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class AbordagemContato(Base):
    __tablename__ = 'abordagem_contatos'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    processo_id: Mapped[int] = mapped_column(Integer, index=True)       # radar_processos.id (tabela do radar)
    telefone: Mapped[str] = mapped_column(String(20), unique=True)      # 55DDDNUMERO, só dígitos
    nome: Mapped[str] = mapped_column(String(200), default='')
    origem_dado: Mapped[str] = mapped_column(String(300))               # de onde veio o contato, dito por quem informou
    informado_por: Mapped[str] = mapped_column(String(200), default='')
    informado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    lote_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey('abordagem_lotes.id'), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default='na_fila')  # na_fila | enviado | saiu | falhou | removido
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AbordagemEnvio(Base):
    """Um registro por contato: é o que impede repetir a mensagem para a mesma pessoa."""
    __tablename__ = 'abordagem_envios'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contato_id: Mapped[int] = mapped_column(Integer, ForeignKey('abordagem_contatos.id'), unique=True)
    lote_id: Mapped[int] = mapped_column(Integer, index=True)
    enviado_em: Mapped[datetime] = mapped_column(DateTime)
    ok: Mapped[bool] = mapped_column(Boolean, default=False)
    info: Mapped[str] = mapped_column(String(300), default='')


class AbordagemBloqueio(Base):
    """Lista de bloqueio permanente: vale para qualquer lote, nunca é apagada pelo sistema."""
    __tablename__ = 'abordagem_bloqueios'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telefone: Mapped[str] = mapped_column(String(20), unique=True)
    motivo: Mapped[str] = mapped_column(String(300), default='')
    origem: Mapped[str] = mapped_column(String(20), default='resposta')  # resposta | manual
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AbordagemControle(Base):
    """Uma linha só (id=1): estado do disparo entre uma execução do cron e a próxima."""
    __tablename__ = 'abordagem_controle'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dia: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    enviados_dia: Mapped[int] = mapped_column(Integer, default=0)
    no_bloco: Mapped[int] = mapped_column(Integer, default=0)
    indice_bloco: Mapped[int] = mapped_column(Integer, default=0)
    proximo_em: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    falhas_seguidas: Mapped[int] = mapped_column(Integer, default=0)
    parado: Mapped[bool] = mapped_column(Boolean, default=False)
    motivo_parada: Mapped[str] = mapped_column(String(300), default='')
