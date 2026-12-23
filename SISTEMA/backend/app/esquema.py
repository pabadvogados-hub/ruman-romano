# -*- coding: utf-8 -*-
"""Coluna nova em tabela existente, para os modulos que abrem o SQLite direto."""
import sqlite3


def coluna_nova(con, sql):
    """Roda um ALTER TABLE ... ADD COLUMN. Duas requisicoes no primeiro acesso podem ver a coluna faltando ao mesmo
    tempo: a segunda encontra a coluna pronta, e isso nao e erro."""
    try:
        con.execute(sql)
    except sqlite3.OperationalError as e:
        if 'duplicate column' not in str(e):
            raise


# Tabelas lidas por telas e rotinas que nenhum modelo declara. Criadas no init_db, vazias.
TABELAS = (
    """CREATE TABLE IF NOT EXISTS lead_termometro (
        conversa_id INTEGER PRIMARY KEY, temperatura TEXT, situacao TEXT, violacoes TEXT, resumo TEXT,
        ultima_msg_id INTEGER, classificado_em TEXT, modelo TEXT, comercial TEXT)""",
    """CREATE TABLE IF NOT EXISTS portal_campanha (
        id INTEGER PRIMARY KEY AUTOINCREMENT, campanha TEXT, cliente_id INTEGER, grupo TEXT,
        contato TEXT, celular TEXT, enviado_em REAL, ok INTEGER, info TEXT)""",
    """CREATE TABLE IF NOT EXISTS portal_convite (
        id INTEGER PRIMARY KEY AUTOINCREMENT, cliente_id INTEGER, contato_id INTEGER,
        celular TEXT, enviado_em REAL, ok INTEGER)""",
    """CREATE TABLE IF NOT EXISTS portal_economia_pendencia (
        numero TEXT PRIMARY KEY, cliente_id INTEGER, empresa TEXT, parte TEXT, motivo TEXT, visto_em TEXT,
        legado INTEGER DEFAULT 0, dispensado TEXT, avisado_em REAL, resolvido_em TEXT)""",
    """CREATE TABLE IF NOT EXISTS rh_leitura (
        id INTEGER PRIMARY KEY AUTOINCREMENT, colaborador_id INTEGER NOT NULL, documento TEXT NOT NULL,
        versao TEXT, lido_em INTEGER NOT NULL, ip TEXT, origem TEXT, UNIQUE (colaborador_id, documento, versao))""",
    """CREATE TABLE IF NOT EXISTS rh_pagamentos (
        id INTEGER PRIMARY KEY AUTOINCREMENT, colaborador_id INTEGER NOT NULL, advbox_id INTEGER UNIQUE,
        data_pagamento TEXT, competencia TEXT, categoria TEXT, rotulo TEXT, descricao TEXT, valor REAL,
        banco TEXT, fonte TEXT, sincronizado_em INTEGER)""",
)
