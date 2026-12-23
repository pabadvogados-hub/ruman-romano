# -*- coding: utf-8 -*-
"""Recesso do escritório: aviso automático (A7/A8) sem parar a triagem.

Calendário padrão: fechado de 18/12/2026 a 10/01/2027, equipe volta em 11/01/2027. Muda pelo config/.env:
  RECESSO_INICIO=2026-12-18   primeiro dia fechado (inclusive)
  RECESSO_FIM=2027-01-10      último dia fechado (inclusive)
  RECESSO_VOLTA=2027-01-11    primeiro dia de volta

Regras:
  - o aviso sai uma vez por conversa e de novo só depois de 24 h;
  - a triagem não para: o aviso é colado na resposta normal do agente;
  - urgência durante o recesso não recebe o aviso comum: a decisão vai para o plantão dos sócios.
"""
import hashlib
import os
import re
import sys
from contextvars import ContextVar
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import Boolean, DateTime, String, create_engine
from sqlalchemy.orm import Mapped, Session, mapped_column

from ..config import settings
from ..database import Base
from ..whatsapp import guarda_juridica as G

BRT = timezone(timedelta(hours=-3))
JANELA = timedelta(hours=24)
PADRAO = {'RECESSO_INICIO': date(2026, 12, 18), 'RECESSO_FIM': date(2027, 1, 10), 'RECESSO_VOLTA': date(2027, 1, 11)}
HUMANO = 'humano'

# Pedido de socorro. Não decide sozinho quem é urgente: só leva para o plantão quando a pessoa fala disso.
URGENCIA = re.compile(
    r'\b(preso|presa|prisao|apreenderam|busca e apreensao|penhora\w*|despejo|bloquearam|intimad\w*|citad\w*|'
    r'audiencia (de )?(hoje|amanha)|urgente|socorro|ameaca\w*|violencia|agredi\w*|internad\w*|hospital)\b')

TEXTO_PLANTAO = 'Entendi que é urgente. Estou encaminhando agora para o plantão dos sócios, que responde por aqui.'


class AvisoRecesso(Base):
    __tablename__ = 'agentes_ia_recesso_avisos'
    chave: Mapped[str] = mapped_column(String(160), primary_key=True)
    enviado_em: Mapped[datetime] = mapped_column(DateTime)


_MOTOR = None


def _motor():
    global _MOTOR
    if _MOTOR is None:
        url = settings.DATABASE_URL.replace('sqlite+aiosqlite', 'sqlite')
        _MOTOR = create_engine(url, connect_args={'timeout': 30} if url.startswith('sqlite') else {})
        Base.metadata.create_all(_MOTOR, tables=[AvisoRecesso.__table__])
    return _MOTOR


def _data_env(nome):
    bruto = (os.getenv(nome) or '').strip()
    if not bruto:
        return PADRAO[nome]
    try:
        return date.fromisoformat(bruto)
    except ValueError:
        print('[recesso] %s invalido (%r), usando o padrao' % (nome, bruto), file=sys.stderr, flush=True)
        return PADRAO[nome]


def datas():
    """(inicio, fim, volta) do recesso. Calendário inconsistente volta ao padrão."""
    ini, fim, volta = (_data_env(n) for n in ('RECESSO_INICIO', 'RECESSO_FIM', 'RECESSO_VOLTA'))
    if fim < ini or volta <= fim:
        print('[recesso] calendario inconsistente, usando o padrao', file=sys.stderr, flush=True)
        return PADRAO['RECESSO_INICIO'], PADRAO['RECESSO_FIM'], PADRAO['RECESSO_VOLTA']
    return ini, fim, volta


def _agora():
    return datetime.now(BRT)


def _local(agora=None):
    if agora is None:
        agora = _agora()
    if agora.tzinfo is None:
        return agora.replace(tzinfo=BRT)
    return agora.astimezone(BRT)


def em_recesso(agora=None) -> bool:
    ini, fim, _ = datas()
    return ini <= _local(agora).date() <= fim


def texto_aviso() -> str:
    ini, fim, volta = datas()
    f = '%d/%m/%Y'
    return ('O escritório está em recesso de %s a %s e a equipe volta a atender em %s. '
            'Já anotei sua mensagem e a equipe responde por aqui assim que voltar.'
            % (ini.strftime(f), fim.strftime(f), volta.strftime(f)))


def e_urgente(texto) -> bool:
    return bool(URGENCIA.search(G._sa(texto)))


def chave_conversa(contexto, historico) -> str:
    """Identifica a conversa para o aviso não repetir. Usa conversa_ref quando o orquestrador passa;
    sem ele, cai na primeira fala da pessoa (estável dentro da mesma conversa)."""
    ref = str((contexto or {}).get('conversa_ref') or '').strip()
    if ref:
        return ref[:120]
    primeira = next((h.get('content', '') for h in historico or [] if h.get('role') == 'user'), '')
    return 'h:' + hashlib.sha1(str(primeira).encode('utf-8')).hexdigest()[:16]


def _utc_naive(dt):
    return dt.astimezone(timezone.utc).replace(tzinfo=None)


def deve_avisar(chave, agora=None) -> bool:
    """True se a conversa nunca recebeu o aviso ou se o último foi há 24 h ou mais.
    Erro de banco não manda aviso: melhor silêncio do que mensagem repetida."""
    agora = _utc_naive(_local(agora))
    try:
        with Session(_motor()) as s:
            linha = s.get(AvisoRecesso, chave)
            return linha is None or agora - linha.enviado_em >= JANELA
    except Exception as e:
        print('[recesso] nao consegui ler o aviso: %r' % (e,), file=sys.stderr, flush=True)
        return False


def registrar_aviso(chave, agora=None):
    agora = _utc_naive(_local(agora))
    try:
        with Session(_motor()) as s:
            linha = s.get(AvisoRecesso, chave) or AvisoRecesso(chave=chave)
            linha.enviado_em = agora
            s.add(linha)
            s.commit()
    except Exception as e:
        print('[recesso] aviso nao registrado: %r' % (e,), file=sys.stderr, flush=True)


# Ligado pelo simulador: o aviso não é aplicado nem gravado, venha a chamada de onde vier.
SIMULACAO = ContextVar('recesso_simulacao', default=False)


def aplicar(decisao, chave, ultima_fala, agora=None):
    """Mexe na decisão do agente (mesmas chaves de AgenteSetor.decidir). Fora do recesso não muda nada.

    - urgente no recesso: vira HUMANO urgente, com a mensagem de plantão no lugar da resposta;
    - caso contrário, o aviso entra antes da resposta normal, uma vez por conversa a cada 24 h.
    """
    if SIMULACAO.get() or not em_recesso(agora):
        return decisao
    d = dict(decisao)
    if e_urgente(ultima_fala):
        d.update(resultado=HUMANO, pronto=True, urgente=True, enviar=TEXTO_PLANTAO,
                 proxima_acao='Plantão dos sócios: conferir agora (recesso)',
                 motivo=((d.get('motivo') or '') + ' | recesso: urgencia').strip(' |'))
        return d
    if deve_avisar(chave, agora):
        aviso = texto_aviso()
        d['enviar'] = aviso + '\n' + d['enviar'] if d.get('enviar') else aviso
        registrar_aviso(chave, agora)
    return d
