# -*- coding: utf-8 -*-
"""Tabela do modulo documentos_ia. Criada pelo create_all do app (Base de app.database)."""
from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base


class LoteDocumentos(Base):
    __tablename__ = 'documentos_ia_lotes'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    area: Mapped[str] = mapped_column(String(30), index=True)
    socio: Mapped[str] = mapped_column(String(30), default='')
    cliente_nome: Mapped[str] = mapped_column(String(200), default='')
    tribunal: Mapped[str] = mapped_column(String(20), default='')
    # recebido | pronto | em_contratacao
    status: Mapped[str] = mapped_column(String(30), default='pronto')
    resultado: Mapped[str] = mapped_column(Text, default='{}')   # JSON: arquivos, faltando, resumo, avisos
    pasta: Mapped[str] = mapped_column(Text, default='')
    criado_por: Mapped[str] = mapped_column(String(200), default='')
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
