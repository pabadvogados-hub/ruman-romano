# -*- coding: utf-8 -*-
"""Tabela do radar: um registro por processo (numero CNJ unico), atualizado a cada varredura."""
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base

NOVO, EM_ANALISE, APROVADO, DESCARTADO, NAO_ABORDAR = 'novo', 'em_analise', 'aprovado_abordagem', 'descartado', 'nao_abordar'
STATUS = (NOVO, EM_ANALISE, APROVADO, DESCARTADO, NAO_ABORDAR)
ROTULO_STATUS = {NOVO: 'Novo', EM_ANALISE: 'Em análise', APROVADO: 'Enviado para abordagem',
                 DESCARTADO: 'Descartado', NAO_ABORDAR: 'Não abordar'}


class RadarProcesso(Base):
    __tablename__ = 'radar_processos'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    numero_processo: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    numero_mascara: Mapped[str] = mapped_column(String(40), default='')
    tribunal: Mapped[str] = mapped_column(String(12), default='', index=True)
    comarca: Mapped[str] = mapped_column(String(120), default='', index=True)
    orgao: Mapped[str] = mapped_column(String(300), default='')
    classe: Mapped[str] = mapped_column(String(200), default='')
    tipo: Mapped[str] = mapped_column(String(30), default='outro', index=True)
    pessoa: Mapped[str] = mapped_column(String(15), default='indefinida', index=True)
    devedor: Mapped[str] = mapped_column(String(300), default='')
    credor: Mapped[str] = mapped_column(String(300), default='', index=True)
    fase: Mapped[str] = mapped_column(String(60), default='')
    urgencia: Mapped[int] = mapped_column(Integer, default=0, index=True)
    valor_causa: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    sem_advogado: Mapped[bool] = mapped_column(Boolean, default=False)
    advogados: Mapped[str] = mapped_column(Text, default='')
    trecho: Mapped[str] = mapped_column(Text, default='')
    link: Mapped[str] = mapped_column(String(600), default='')
    ultima_publicacao: Mapped[str] = mapped_column(String(10), default='')
    publicacoes: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(30), default=NOVO, index=True)
    historico: Mapped[list] = mapped_column(JSON, default=list)
    leitura_inicial: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    pre_parecer: Mapped[str] = mapped_column(Text, default='')
    primeira_vista: Mapped[str] = mapped_column(String(10), default='')
    ultima_varredura: Mapped[str] = mapped_column(String(10), default='')
    descartado_em: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    atualizado_por: Mapped[str] = mapped_column(String(200), default='')
