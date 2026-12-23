# -*- coding: utf-8 -*-
"""Tabela das publicacoes triadas (pc_publicacoes). Criada pelo create_all do database.py."""
import hashlib
from datetime import datetime

from sqlalchemy import Integer, String, Text, DateTime, JSON
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base

AGUARDANDO, APROVADA, DESCARTADA, AVISO_NA_FILA = 'aguardando_revisao', 'aprovada', 'descartada', 'aviso_na_fila'


class PublicacaoCliente(Base):
    __tablename__ = 'pc_publicacoes'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    chave: Mapped[str] = mapped_column(String(64), unique=True, index=True)   # idempotencia
    processo: Mapped[str] = mapped_column(String(40), index=True)
    tribunal: Mapped[str] = mapped_column(String(20), default='')
    orgao: Mapped[str] = mapped_column(String(200), default='')
    area: Mapped[str] = mapped_column(String(30), default='')              # chave de nucleos
    socio: Mapped[str] = mapped_column(String(20), default='')
    cliente_nome: Mapped[str] = mapped_column(String(200), default='')
    conversa_id: Mapped[int] = mapped_column(Integer, nullable=True)        # conversa do WhatsApp, se houver
    texto: Mapped[str] = mapped_column(Text, default='')
    disponibilizacao: Mapped[str] = mapped_column(String(10), default='')  # AAAA-MM-DD
    tipo: Mapped[str] = mapped_column(String(30), default='andamento')
    confianca: Mapped[str] = mapped_column(String(10), default='baixa')
    proximo_passo: Mapped[str] = mapped_column(Text, default='')
    peca_sugerida: Mapped[str] = mapped_column(String(200), default='')
    termo_final: Mapped[str] = mapped_column(String(10), default='')
    vencimento_interno: Mapped[str] = mapped_column(String(10), default='')
    fundamento: Mapped[str] = mapped_column(String(300), default='')
    avisos: Mapped[list] = mapped_column(JSON, default=list)
    aviso_cliente: Mapped[str] = mapped_column(Text, default='')
    status: Mapped[str] = mapped_column(String(20), default=AGUARDANDO, index=True)
    decisao: Mapped[str] = mapped_column(Text, default='')
    revisado_por: Mapped[str] = mapped_column(String(120), default='')
    revisado_em: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    agenda_status: Mapped[str] = mapped_column(String(40), default='')
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


def chave_de(processo: str, disponibilizacao: str, texto: str) -> str:
    base = '%s|%s|%s' % (processo.strip(), disponibilizacao.strip(), ' '.join(texto.split())[:500])
    return hashlib.sha256(base.encode('utf-8')).hexdigest()
