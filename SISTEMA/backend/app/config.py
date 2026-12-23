"""Configuracoes do Sistema Ruman & Romano Advogados.

Tudo que e do escritorio (nome, CNPJ, OAB, dominio, telefones, chaves) vem do
config/.env central (modelo em config/.env.example). Um .env local em
SISTEMA/backend/.env tem prioridade sobre o central (util para testes).

Nada aqui tem valor real de producao: os padroes sao neutros e vazios.
"""
import logging
import os
import re
import secrets
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# app -> backend -> SISTEMA -> raiz do projeto
PROJETO_ROOT = Path(__file__).parent.parent.parent.parent
ENV_CENTRAL = PROJETO_ROOT / 'config' / '.env'
ENV_LOCAL = Path(__file__).parent.parent / '.env'

_log = logging.getLogger('config')


def carregar_env_para_os(*arquivos):
    """Põe no os.environ o que está no config/.env (e no .env local). Quem já tem valor no ambiente
    não é sobrescrito. Sem isso, os módulos que leem os.getenv (credenciais por sócio, recesso, radar,
    abordagem, régua) não enxergam o que está no arquivo: o pydantic só lê o que é campo de Settings."""
    for arq in arquivos:
        try:
            linhas = Path(arq).read_text(encoding='utf-8').splitlines()
        except OSError:
            continue
        for linha in linhas:
            linha = linha.strip()
            if not linha or linha.startswith('#') or '=' not in linha:
                continue
            if linha.startswith('export '):
                linha = linha[7:]
            chave, valor = linha.split('=', 1)
            chave = chave.strip()
            valor = valor.strip()
            if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in ('"', "'"):
                valor = valor[1:-1]
            elif ' #' in valor:
                valor = valor.split(' #', 1)[0].rstrip()
            if chave and valor and chave not in os.environ:   # chave vazia = não configurada: vale o padrão do código
                os.environ[chave] = valor


def caminho_sqlite():
    """Arquivo do banco SQLite pela mesma DATABASE_URL que o SQLAlchemy usa (relativo ao diretório atual,
    igual ao SQLAlchemy). Quem abre o banco por sqlite3 direto usa este caminho, não um arquivo fixo."""
    url = settings.DATABASE_URL
    for prefixo in ('sqlite+aiosqlite:///', 'sqlite:///'):
        if url.startswith(prefixo):
            return os.path.abspath(url[len(prefixo):])
    return ''


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(ENV_CENTRAL), str(ENV_LOCAL)),
        env_file_encoding='utf-8',
        env_ignore_empty=True,
        extra='ignore',
    )

    # ===== Ambiente =====
    # 'producao' exige JWT_SECRET definido; 'dev' gera um segredo temporario.
    AMBIENTE: str = 'dev'

    # ===== Escritorio (white-label) =====
    ESCRITORIO_NOME: str = 'Ruman & Romano Advogados'
    ESCRITORIO_NOME_CURTO: str = 'Ruman & Romano Advogados'
    ESCRITORIO_RAZAO_SOCIAL: str = ''
    ESCRITORIO_CNPJ: str = ''
    ESCRITORIO_OAB_SOCIEDADE: str = ''
    ESCRITORIO_ENDERECO: str = ''
    ESCRITORIO_CIDADE: str = 'Cidade'
    ESCRITORIO_UF: str = 'SP'
    ESCRITORIO_EMAIL: str = ''
    ESCRITORIO_DOMINIO: str = ''          # ex.: sistema.escritorio.adv.br (A CONFIRMAR)
    ADVOGADO_TITULAR_NOME: str = ''
    ADVOGADO_TITULAR_OAB: str = ''
    ADVOGADA_RESPONSAVEL_NOME: str = ''   # quem assina, revisa e e dona das tarefas
    ADVOGADA_RESPONSAVEL_OAB: str = ''
    ADVOGADA_RESPONSAVEL_TEL: str = ''    # WhatsApp que recebe alertas de prazo

    # ===== Auth self-hosted =====
    JWT_SECRET: str = ''
    JWT_EXPIRE_HORAS: int = 12
    # Token do cron (motor de fluxos roda sem login, protegido por este token)
    CRON_TOKEN: str = ''
    # Segredo do webhook do WhatsApp (/webhook/{id}/{WEBHOOK_SECRET})
    WEBHOOK_SECRET: str = ''

    # ===== IA =====
    ANTHROPIC_API_KEY: str = ''
    JURISPRUDENCIAS_AI_TOKEN: str = ''

    # ===== Sistema juridico =====
    # Astrea (so liga se o plano tiver API). ADVBOX fica opcional/legado.
    ASTREA_API_TOKEN: str = ''
    ADVBOX_API_TOKEN: str = ''

    # ===== Publicacoes / Controladoria (SNC ou SYNC) =====
    SYNC_API_TOKEN: str = ''
    SYNC_API_BASE: str = ''
    SYNC_CACHE_SEGUNDOS: int = 300
    CONTROLADORIA_ALERTA_ON: bool = True
    CONTROLADORIA_ALERTA_TEL: str = ''    # WhatsApp que recebe intimacao com prazo
    CONTROLADORIA_LEMBRETE_ON: bool = True
    CONTROLADORIA_LEMBRETE_DIAS: int = 3

    # ===== Transcricao de audio (STT) — Groq ou OpenAI =====
    STT_API_KEY: str = ''
    STT_BASE_URL: str = 'https://api.groq.com/openai/v1'
    STT_MODEL: str = 'whisper-large-v3-turbo'

    # ===== CORS =====
    CORS_ORIGINS: str = 'http://localhost:5173,http://localhost:3000'

    # ===== Banco =====
    # Caminho relativo vale a partir de SISTEMA/backend, nao da pasta de onde o comando foi chamado (cron, teste).
    DATABASE_URL: str = 'sqlite+aiosqlite:///./sistema_esc.db'

    @field_validator('DATABASE_URL')
    @classmethod
    def _banco_absoluto(cls, url):
        m = re.match(r'(sqlite(?:\+aiosqlite)?:///)(.+)', url)
        if m and not os.path.isabs(m.group(2)) and m.group(2) != ':memory:':
            return m.group(1) + (Path(__file__).parent.parent / m.group(2)).resolve().as_posix()
        return url

    @property
    def cors_origins_list(self) -> list[str]:
        origens = [o.strip() for o in self.CORS_ORIGINS.split(',') if o.strip()]
        if self.ESCRITORIO_DOMINIO:
            origens.append(f'https://{self.ESCRITORIO_DOMINIO.strip()}')
        return origens


settings = Settings()
carregar_env_para_os(ENV_CENTRAL, ENV_LOCAL)

if not settings.JWT_SECRET:
    if settings.AMBIENTE.lower() in ('producao', 'produção', 'prod'):
        raise RuntimeError(
            'JWT_SECRET nao definido em config/.env. Em producao ele e obrigatorio. '
            'Gere um com: python -c "import secrets; print(secrets.token_urlsafe(48))"'
        )
    # Dev: segredo temporario (os logins caem a cada reinicio)
    settings.JWT_SECRET = secrets.token_urlsafe(48)
    _log.warning('JWT_SECRET vazio: usando segredo temporario (so para desenvolvimento).')
