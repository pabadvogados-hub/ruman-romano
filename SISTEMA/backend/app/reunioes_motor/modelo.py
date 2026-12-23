# -*- coding: utf-8 -*-
"""Tabela do modulo reunioes. Criada pelo create_all do app (Base de app.database)."""
from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base


class Reuniao(Base):
    __tablename__ = 'reunioes_ia'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    area: Mapped[str] = mapped_column(String(30), index=True)
    socio: Mapped[str] = mapped_column(String(30), default='')
    cliente_nome: Mapped[str] = mapped_column(String(200), default='')
    origem: Mapped[str] = mapped_column(String(20), default='texto')          # texto | audio
    texto: Mapped[str] = mapped_column(Text, default='')                      # transcricao
    # relatorio_pronto | sem_ia | sem_transcricao
    status: Mapped[str] = mapped_column(String(30), default='relatorio_pronto')
    relatorio: Mapped[str] = mapped_column(Text, default='{}')                # JSON
    rascunhos: Mapped[str] = mapped_column(Text, default='[]')                # JSON, cada um com status
    criado_por: Mapped[str] = mapped_column(String(200), default='')
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
