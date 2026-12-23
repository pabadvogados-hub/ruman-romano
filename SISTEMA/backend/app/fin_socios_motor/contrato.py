# -*- coding: utf-8 -*-
"""Contrato assinado -> rascunho de cobrança na conta do sócio da área (D4).

O card, quando chega em 'Assinado' (quadro de Contratação), chama `gatilho_assinado`. O rascunho só nasce com
os dados que faltam no card (CPF/CNPJ e vencimento), que o sócio informa na ficha do contrato. Nada é inventado:
sem a ficha completa, o gatilho devolve o que falta e não cria nada. O rascunho continua pedindo aprovação
e só depois vira cobrança (fluxo de servico.aprovar_rascunho / emitir_rascunho).
"""
import re
from datetime import date, datetime

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .. import nucleos as N
from ..database import Base
from . import servico as S

ORIGEM = 'contrato-assinado'


class FinContratoFicha(Base):
    """Dados de cobrança de um contrato (um por card). Preenchidos pelo sócio, não pela IA."""
    __tablename__ = 'fin_socios_contrato_ficha'
    conversa_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cpf_cnpj: Mapped[str] = mapped_column(String(20), default='')
    vencimento: Mapped[str] = mapped_column(String(10), default='')    # AAAA-MM-DD
    descricao: Mapped[str] = mapped_column(Text, default='')
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    atualizado_por: Mapped[str] = mapped_column(String(200), default='')


def _so_digitos(v):
    return re.sub(r'\D', '', str(v or ''))


def documento_valido(doc):
    """Dígitos verificadores de CPF ou CNPJ (numérico)."""
    if len(doc) not in (11, 14) or len(set(doc)) == 1:
        return False
    for n in (len(doc) - 2, len(doc) - 1):
        pesos = range(n + 1, 1, -1) if len(doc) == 11 else [((n - 1 - i) % 8) + 2 for i in range(n)]
        resto = sum(int(c) * p for c, p in zip(doc[:n], pesos)) % 11
        if int(doc[n]) != (0 if resto < 2 else 11 - resto):
            return False
    return True


def _data_iso(v):
    t = str(v or '').strip()
    for fmt in ('%Y-%m-%d', '%d/%m/%Y'):
        try:
            return datetime.strptime(t, fmt).date().isoformat()
        except ValueError:
            continue
    raise ValueError('vencimento deve ser DD/MM/AAAA')


async def gravar_ficha(db, conversa_id, cpf_cnpj, vencimento, descricao, quem):
    cpf = _so_digitos(cpf_cnpj)
    if len(cpf) not in (11, 14):
        raise ValueError('CPF deve ter 11 dígitos ou CNPJ 14 dígitos')
    if not documento_valido(cpf):
        raise ValueError('CPF ou CNPJ inválido: confira os números')
    venc = _data_iso(vencimento)
    if date.fromisoformat(venc) < date(2000, 1, 1):
        raise ValueError('vencimento inválido')
    f = await db.get(FinContratoFicha, conversa_id) or FinContratoFicha(conversa_id=conversa_id)
    f.cpf_cnpj, f.vencimento = cpf, venc
    f.descricao = (descricao or '').strip()[:500]
    f.atualizado_em, f.atualizado_por = datetime.utcnow(), (quem or '')[:200]
    db.add(f)
    await db.commit()
    return f


def faltando(ficha, valor):
    """Lista do que impede o rascunho. Vazia = pode criar."""
    falta = []
    if ficha is None or not ficha.cpf_cnpj:
        falta.append('CPF ou CNPJ')
    if ficha is None or not ficha.vencimento:
        falta.append('vencimento da cobrança')
    if not valor or float(valor) <= 0:
        falta.append('valor do contrato no card')
    return falta


async def gatilho_assinado(db, conv, area):
    """-> {'criado': bool, 'id': int|None, 'socio': str, 'motivo': str}. Idempotente por card."""
    if N.nucleo(area) is None:
        return {'criado': False, 'id': None, 'socio': '', 'motivo': 'contrato sem área definida'}
    ficha = await db.get(FinContratoFicha, conv.id)
    falta = faltando(ficha, conv.valor)
    if falta:
        return {'criado': False, 'id': None, 'socio': N.socio_da_area(area),
                'motivo': 'rascunho de cobrança não criado: falta ' + ', '.join(falta)}
    dados = {'cliente_nome': conv.contato_nome or '', 'cpf_cnpj': ficha.cpf_cnpj, 'valor': float(conv.valor),
             'vencimento': ficha.vencimento, 'descricao': ficha.descricao or 'Honorários contratados'}
    try:
        r, criado = await S.abrir_rascunho(db, area, dados, origem=ORIGEM, origem_ref='conv-%d' % conv.id)
    except ValueError as e:
        return {'criado': False, 'id': None, 'socio': N.socio_da_area(area), 'motivo': str(e)}
    return {'criado': criado, 'id': r.id, 'socio': r.socio, 'motivo': ''}
