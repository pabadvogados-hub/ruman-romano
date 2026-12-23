# -*- coding: utf-8 -*-
"""Tabelas próprias do financeiro por sócio. Tudo novo: nada de ALTER em tabela alheia.

  fin_socios_rascunhos  cobrança proposta (contrato assinado ou manual); só vira cobrança depois de aprovada
  fin_socios_regua      um aviso da régua por cobrança e etapa; começa pendente e só vai com aprovação
  fin_socios_nao_cobrar clientes que a régua nunca toca (por conta do sócio)
"""
from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base


class FinRascunhoCobranca(Base):
    __tablename__ = 'fin_socios_rascunhos'
    # um rascunho por documento de origem: o mesmo contrato assinado não abre dois
    __table_args__ = (UniqueConstraint('origem', 'origem_ref', name='uq_fin_rascunho_origem'),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    area: Mapped[str] = mapped_column(String(30))
    socio: Mapped[str] = mapped_column(String(20))            # sempre = conta_da_area(area)
    origem: Mapped[str] = mapped_column(String(40), default='manual')
    origem_ref: Mapped[str] = mapped_column(String(120), default='')
    cliente_nome: Mapped[str] = mapped_column(String(200), default='')
    cpf_cnpj: Mapped[str] = mapped_column(String(20), default='')
    valor: Mapped[float] = mapped_column(Float, default=0.0)
    vencimento: Mapped[str] = mapped_column(String(10))        # AAAA-MM-DD
    descricao: Mapped[str] = mapped_column(Text, default='')
    status: Mapped[str] = mapped_column(String(20), default='rascunho')  # rascunho|aprovado|emitido|recusado
    aprovado_por: Mapped[str] = mapped_column(String(120), default='')
    payment_id: Mapped[str] = mapped_column(String(60), default='')
    erro: Mapped[str] = mapped_column(Text, default='')
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class FinReguaItem(Base):
    __tablename__ = 'fin_socios_regua'
    # a mesma cobrança na mesma etapa e no mesmo vencimento entra uma vez só
    __table_args__ = (UniqueConstraint('chave', name='uq_fin_regua_chave'),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    chave: Mapped[str] = mapped_column(String(160))            # payment_id:etapa:vencimento
    socio: Mapped[str] = mapped_column(String(20))
    area_ref: Mapped[str] = mapped_column(String(30), default='')
    payment_id: Mapped[str] = mapped_column(String(60))
    customer_id: Mapped[str] = mapped_column(String(60), default='')
    cliente_nome: Mapped[str] = mapped_column(String(200), default='')
    valor: Mapped[float] = mapped_column(Float, default=0.0)
    vencimento: Mapped[str] = mapped_column(String(10))
    etapa: Mapped[str] = mapped_column(String(20))             # antes | no_dia | atraso_1 | atraso_5 | atraso_10
    lote: Mapped[str] = mapped_column(String(10))              # dia em que a régua gerou o aviso
    status: Mapped[str] = mapped_column(String(20), default='pendente')
    # pendente | aprovado | recusado | pago_na_hora | nao_cobrar | enviado
    motivo: Mapped[str] = mapped_column(String(200), default='')
    decidido_por: Mapped[str] = mapped_column(String(120), default='')
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class FinNaoCobrar(Base):
    __tablename__ = 'fin_socios_nao_cobrar'
    __table_args__ = (UniqueConstraint('socio', 'customer_id', name='uq_fin_nao_cobrar'),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    socio: Mapped[str] = mapped_column(String(20))
    customer_id: Mapped[str] = mapped_column(String(60))
    nome: Mapped[str] = mapped_column(String(200), default='')
    motivo: Mapped[str] = mapped_column(String(200), default='')
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
