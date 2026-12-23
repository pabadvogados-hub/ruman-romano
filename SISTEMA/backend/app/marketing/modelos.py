# -*- coding: utf-8 -*-
"""Tabelas do marketing por socio. Criadas pelo create_all do database.py; nao altera tabela alheia."""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base

# acao sobre campanha: proposta -> confirmada | cancelada | falhou
ACAO_PENDENTE, ACAO_CONFIRMADA, ACAO_CANCELADA, ACAO_FALHOU = 'pendente', 'confirmada', 'cancelada', 'falhou'


class MktAcao(Base):
    """Pausa ou mudanca de verba proposta por alguem da equipe. So vira Meta depois da confirmacao de um socio."""
    __tablename__ = 'mkt_acoes'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    socio: Mapped[str] = mapped_column(String(20), index=True)
    tipo: Mapped[str] = mapped_column(String(20))            # pausar | orcamento
    campanha_id: Mapped[str] = mapped_column(String(60))
    campanha_nome: Mapped[str] = mapped_column(String(200), default='')
    valor_atual: Mapped[float] = mapped_column(Float, nullable=True)     # orcamento diario antes (R$)
    valor_novo: Mapped[float] = mapped_column(Float, nullable=True)      # orcamento diario proposto (R$)
    justificativa: Mapped[str] = mapped_column(Text, default='')
    status: Mapped[str] = mapped_column(String(20), default=ACAO_PENDENTE, index=True)
    proposta_por: Mapped[str] = mapped_column(String(200), default='')
    proposta_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    decidida_por: Mapped[str] = mapped_column(String(200), default='')
    decidida_em: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    resultado: Mapped[str] = mapped_column(Text, default='')


# conteudo: rascunho -> em_revisao -> aprovado -> na_fila (ou reprovado, que volta a rascunho)
CONTEUDO_RASCUNHO, CONTEUDO_REVISAO, CONTEUDO_APROVADO = 'rascunho', 'em_revisao', 'aprovado'
CONTEUDO_REPROVADO, CONTEUDO_FILA = 'reprovado', 'na_fila'
FORMATOS = ('video', 'carrossel', 'estatico')
CANAIS = ('instagram', 'tiktok', 'youtube')


class MktConteudo(Base):
    __tablename__ = 'mkt_conteudos'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    socio: Mapped[str] = mapped_column(String(20), index=True)
    titulo: Mapped[str] = mapped_column(String(200))
    formato: Mapped[str] = mapped_column(String(20))
    canal: Mapped[str] = mapped_column(String(20))
    data_prevista: Mapped[str] = mapped_column(String(10), default='', index=True)   # AAAA-MM-DD
    hora: Mapped[str] = mapped_column(String(5), default='')                         # HH:MM: publica sozinho nesse horario
    area: Mapped[str] = mapped_column(String(20), default='')                        # chave de app.nucleos
    tecnica: Mapped[str] = mapped_column(String(30), default='')                     # chave de tecnicas.TECNICAS
    briefing: Mapped[str] = mapped_column(Text, default='')
    legenda: Mapped[str] = mapped_column(Text, default='')
    midias: Mapped[str] = mapped_column(Text, default='[]')                          # JSON: nomes em media/marketing
    roteiro: Mapped[str] = mapped_column(Text, default='')
    # pontos da revisao de publicidade, em JSON (lista de {trecho, motivo, gravidade})
    revisao: Mapped[str] = mapped_column(Text, default='[]')
    revisao_ok: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), default=CONTEUDO_RASCUNHO, index=True)
    criado_por: Mapped[str] = mapped_column(String(200), default='')
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    decidido_por: Mapped[str] = mapped_column(String(200), default='')
    decidido_em: Mapped[datetime] = mapped_column(DateTime, nullable=True)


class MktPublicacao(Base):
    """Item da fila: aguardando_conta | publicando | publicado | falhou. Sem canal conectado nada e publicado."""
    __tablename__ = 'mkt_publicacoes'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conteudo_id: Mapped[int] = mapped_column(Integer, ForeignKey('mkt_conteudos.id'), index=True)
    socio: Mapped[str] = mapped_column(String(20), index=True)
    canal: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default='aguardando_conta', index=True)
    mensagem: Mapped[str] = mapped_column(Text, default='')
    iniciado_em: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    publicado_em: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    media_id: Mapped[str] = mapped_column(String(60), default='')
    permalink: Mapped[str] = mapped_column(String(300), default='')
    # metricas digitadas ou vindas do conector depois da publicacao (base do melhor horario)
    horario_publicacao: Mapped[str] = mapped_column(String(5), default='')   # HH:MM
    alcance: Mapped[int] = mapped_column(Integer, nullable=True)
    curtidas: Mapped[int] = mapped_column(Integer, nullable=True)
    comentarios: Mapped[int] = mapped_column(Integer, nullable=True)
    salvamentos: Mapped[int] = mapped_column(Integer, nullable=True)
