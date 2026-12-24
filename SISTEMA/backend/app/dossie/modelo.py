# -*- coding: utf-8 -*-
"""Tabelas do Dossiê Vivo e do Mapa de Direitos (criadas pelo create_all do app)."""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base

# situação da autorização do cliente
AGUARDANDO, ATIVO, REVOGADO = 'aguardando_autorizacao', 'ativo', 'revogado'


class Dossie(Base):
    __tablename__ = 'dossies'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    area: Mapped[str] = mapped_column(String(30), index=True)
    cliente_nome: Mapped[str] = mapped_column(String(200))
    cliente_telefone: Mapped[str] = mapped_column(String(30), default='')
    conversa_id: Mapped[int] = mapped_column(Integer, nullable=True, index=True)
    situacao: Mapped[str] = mapped_column(String(30), default=AGUARDANDO, index=True)
    autorizado_em: Mapped[datetime] = mapped_column(DateTime, nullable=True)      # UTC
    autorizacao_como: Mapped[str] = mapped_column(String(300), default='')
    autorizacao_por: Mapped[str] = mapped_column(String(200), default='')         # quem registrou
    inclui_anteriores: Mapped[bool] = mapped_column(Boolean, default=False)
    revogado_em: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    demonstracao: Mapped[bool] = mapped_column(Boolean, default=False)
    criado_por: Mapped[str] = mapped_column(String(200), default='')
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class RegistroDossie(Base):
    """O que o cliente mandou, como chegou. O original nunca é alterado pelo sistema."""
    __tablename__ = 'dossie_registros'
    __table_args__ = (UniqueConstraint('dossie_id', 'mensagem_id', name='uq_dossie_mensagem'),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dossie_id: Mapped[int] = mapped_column(Integer, index=True)
    mensagem_id: Mapped[int] = mapped_column(Integer, nullable=True)
    origem: Mapped[str] = mapped_column(String(20), default='whatsapp')           # whatsapp | equipe
    tipo: Mapped[str] = mapped_column(String(20), default='texto')                # texto | audio | imagem | doc | video
    natureza: Mapped[str] = mapped_column(String(20), default='relato')           # relato | prova
    rotulo: Mapped[str] = mapped_column(String(200), default='')
    texto: Mapped[str] = mapped_column(Text, default='')                          # mensagem ou transcrição
    arquivo: Mapped[str] = mapped_column(String(300), default='')                 # nome dentro da pasta do dossiê
    sha256: Mapped[str] = mapped_column(String(64), default='')
    # sem_arquivo | guardado | indisponivel
    arquivo_status: Mapped[str] = mapped_column(String(20), default='sem_arquivo')
    recebido_em: Mapped[datetime] = mapped_column(DateTime)                       # UTC
    analisado: Mapped[bool] = mapped_column(Boolean, default=False)
    criado_por: Mapped[str] = mapped_column(String(200), default='')


class LeituraImagem(Base):
    """Texto que a IA copiou de uma foto ou print. Separado das palavras do cliente."""
    __tablename__ = 'dossie_leituras'
    registro_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    dossie_id: Mapped[int] = mapped_column(Integer, index=True)
    situacao: Mapped[str] = mapped_column(String(20))                             # lido | sem_texto | ilegivel
    texto: Mapped[str] = mapped_column(Text, default='')
    analisado: Mapped[bool] = mapped_column(Boolean, default=False)


class Contraditorio(Base):
    """Uma rodada do Advogado do outro lado. Estudo interno."""
    __tablename__ = 'dossie_contraditorios'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dossie_id: Mapped[int] = mapped_column(Integer, index=True)
    status: Mapped[str] = mapped_column(String(20), default='rodando')            # rodando | pronto | erro
    peca_nome: Mapped[str] = mapped_column(String(200), default='')
    pontos: Mapped[str] = mapped_column(Text, default='[]')
    descartados: Mapped[int] = mapped_column(Integer, default=0)
    criado_por: Mapped[str] = mapped_column(String(200), default='')
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class FatoDossie(Base):
    __tablename__ = 'dossie_fatos'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dossie_id: Mapped[int] = mapped_column(Integer, index=True)
    registro_id: Mapped[int] = mapped_column(Integer, nullable=True)              # de onde o fato saiu
    categoria: Mapped[str] = mapped_column(String(40))
    descricao: Mapped[str] = mapped_column(Text)
    trecho: Mapped[str] = mapped_column(Text, default='')                         # palavras do cliente, literais
    data: Mapped[str] = mapped_column(String(10), default='', index=True)         # AAAA-MM-DD ou vazio
    precisao: Mapped[str] = mapped_column(String(10), default='sem_data')         # dia | mes | ano | sem_data
    data_deduzida: Mapped[bool] = mapped_column(Boolean, default=False)
    pessoas: Mapped[str] = mapped_column(String(300), default='')                 # quem viu ou participou
    provas: Mapped[str] = mapped_column(Text, default='[]')                       # ids de registros que sustentam
    status: Mapped[str] = mapped_column(String(20), default='sugerido', index=True)   # sugerido|confirmado|descartado
    sugerido_por: Mapped[str] = mapped_column(String(200), default='ia')
    decidido_por: Mapped[str] = mapped_column(String(200), default='')
    decidido_em: Mapped[datetime] = mapped_column(DateTime, nullable=True)


class AcessoDossie(Base):
    __tablename__ = 'dossie_acessos'
    __table_args__ = (UniqueConstraint('dossie_id', 'email', name='uq_dossie_acesso'),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dossie_id: Mapped[int] = mapped_column(Integer, index=True)
    email: Mapped[str] = mapped_column(String(200), index=True)
    liberado_por: Mapped[str] = mapped_column(String(200), default='')
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class TrilhaDossie(Base):
    """Quem abriu, baixou, decidiu ou compartilhou."""
    __tablename__ = 'dossie_trilha'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dossie_id: Mapped[int] = mapped_column(Integer, index=True)
    quem: Mapped[str] = mapped_column(String(200))
    acao: Mapped[str] = mapped_column(String(60))
    detalhe: Mapped[str] = mapped_column(String(300), default='')
    em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Possibilidade(Base):
    """Uma possibilidade do Mapa de Direitos. Só vira caso por decisão de advogado."""
    __tablename__ = 'mapa_possibilidades'
    __table_args__ = (UniqueConstraint('dossie_id', 'chave', name='uq_mapa_chave'),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dossie_id: Mapped[int] = mapped_column(Integer, index=True)
    chave: Mapped[str] = mapped_column(String(60))
    area: Mapped[str] = mapped_column(String(30), index=True)
    socio: Mapped[str] = mapped_column(String(30), index=True)
    fatos: Mapped[str] = mapped_column(Text, default='[]')
    # sugerida | confirmada | descartada | encaminhada | aceita | recusada
    status: Mapped[str] = mapped_column(String(20), default='sugerida', index=True)
    motivo: Mapped[str] = mapped_column(String(500), default='')
    cliente_autorizou: Mapped[bool] = mapped_column(Boolean, nullable=True)       # None = ainda não perguntado
    cliente_autorizou_como: Mapped[str] = mapped_column(String(300), default='')
    cliente_autorizou_em: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    # resumo congelado na hora do envio: é tudo o que o outro sócio vê
    resumo: Mapped[str] = mapped_column(Text, default='{}')
    decidido_por: Mapped[str] = mapped_column(String(200), default='')
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
