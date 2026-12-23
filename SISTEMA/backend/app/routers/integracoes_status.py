# -*- coding: utf-8 -*-
"""Painel de saude das integracoes (D6). So admin ve: mostra o estado, nunca o valor de uma credencial.

GET  /api/integracoes-status/            cada integracao: situacao, ultimo sucesso, o que fazer
POST /api/integracoes-status/{chave}/testar  roda o teste da integracao (so as que tem teste) e grava o resultado

Situacoes: conectada | nao_testada | falta_credencial | erro | depende_fornecedor.
Quando a integracao nao pode ser testada (DAINEX, Preve Sempre, GERID, Astrea), o painel diz isso.
"""
import asyncio
import os
import sys
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import Column, DateTime, String, Text, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import Base, Usuario, get_db
from ..deps import requer_admin

_INTEG = str(Path(__file__).resolve().parents[4] / 'INTEGRACOES')
if _INTEG not in sys.path:
    sys.path.insert(0, _INTEG)
import escritorio_config as CFG  # noqa: E402
import infinitum as INF  # noqa: E402
import legalmail as LM  # noqa: E402
import dainex as DX  # noqa: E402
import prevsempre as PS  # noqa: E402
import gerid as GE  # noqa: E402

router = APIRouter(prefix='/api/integracoes-status', tags=['integracoes-status'])

SITUACOES = ('conectada', 'nao_testada', 'falta_credencial', 'erro', 'depende_fornecedor')
TESTAVEIS = ('infinitum', 'legalmail')


class SaudeIntegracao(Base):
    """Ultimo sucesso e ultimo erro de cada integracao testada pelo painel. Tabela propria deste modulo."""
    __tablename__ = 'saude_integracoes'
    chave = Column(String(40), primary_key=True)
    ultimo_sucesso = Column(DateTime, nullable=True)
    ultimo_erro = Column(DateTime, nullable=True)
    mensagem_erro = Column(Text, nullable=True)


def _iso(dt):
    return dt.isoformat(timespec='minutes') if dt else None


def _limpa(msg, *segredos):
    """Tira qualquer credencial que tenha vindo dentro de uma mensagem de erro."""
    texto = str(msg or '')[:300]
    for s in segredos:
        if s and len(str(s)) >= 6:
            texto = texto.replace(str(s), '[oculto]')
    return texto


def _situacao_testada(saude, faltando):
    """Com credencial: conectada / nao_testada / erro, pelo que foi gravado no ultimo teste."""
    if faltando:
        return 'falta_credencial'
    if saude is None or saude.ultimo_sucesso is None and saude.ultimo_erro is None:
        return 'nao_testada'
    if saude.ultimo_erro and (saude.ultimo_sucesso is None or saude.ultimo_erro > saude.ultimo_sucesso):
        return 'erro'
    return 'conectada'


def _item(chave, nome, situacao, detalhe, o_que_fazer, faltando=(), saude=None, testavel=False, extra=None):
    return dict({'chave': chave, 'nome': nome, 'situacao': situacao, 'detalhe': detalhe,
                 'o_que_fazer': o_que_fazer, 'faltando': list(faltando),
                 'ultimo_sucesso': _iso(saude.ultimo_sucesso) if saude else None,
                 'ultimo_erro': _iso(saude.ultimo_erro) if saude else None,
                 'mensagem_erro': (saude.mensagem_erro or '') if saude and saude.ultimo_erro else '',
                 'testavel': testavel}, **(extra or {}))


def _montar(saudes):
    """Estado de cada integracao. Nada aqui devolve valor de credencial: so nomes de variaveis que faltam."""
    itens = []

    cli = INF.cliente()
    falta_inf = []
    if not cli.configurado():
        falta_inf.append('INFINITUM_PUBLIC_TOKEN')
    if not cli.org:
        falta_inf.append('INFINITUM_ORG_ID')
    falta_imp = [n for n in ('INFINITUM_POP_IMPORTACAO', 'INFINITUM_FASE_IMPORTACAO') if not CFG.valor(n)]
    sit = _situacao_testada(saudes.get('infinitum'), falta_inf)
    itens.append(_item('infinitum', 'Infinitum (sistema de gestao)', sit,
                       'Processos, prazos, tarefas e WhatsApp do escritorio. Importacao por planilha: ' +
                       ('pronta.' if not falta_imp else 'falta ' + ', '.join(falta_imp) + '.'),
                       _acao(sit, 'Conferir o token em Infinitum > Integracoes > API Publica e rodar o teste.'),
                       falta_inf, saudes.get('infinitum'), testavel=True,
                       extra={'faltando_importacao': falta_imp}))

    st = LM.status()
    sit = _situacao_testada(saudes.get('legalmail'), st['faltando']) if st['configurado'] else 'falta_credencial'
    itens.append(_item('legalmail', 'LegalMail (intimacoes por e-mail)', sit,
                       'Leitura da caixa de intimacoes. Upload manual de arquivo segue funcionando sem IMAP.',
                       _acao(sit, 'Configurar a caixa IMAP do LegalMail. Enquanto isso, usar o upload do arquivo.'),
                       st['faltando'], saudes.get('legalmail'), testavel=True))

    itens.append(_item('google', 'Google Drive e Agenda', 'nao_testada',
                       'Pastas dos clientes, pre-protocolo e eventos de prazo. Este painel ainda nao testa o Google.',
                       'Confirmar a autorizacao da conta do escritorio e rodar um teste de pasta no Drive.',
                       [], None))

    dx = DX.status()
    itens.append(_item(DX.CHAVE, DX.NOME, dx['situacao'], dx['detalhe'], dx['o_que_fazer'], dx['faltando']))

    ps = PS.status()
    itens.append(_item(PS.CHAVE, PS.NOME, ps['situacao'], ps['detalhe'], ps['o_que_fazer'], ps['faltando']))

    ge = GE.status()
    itens.append(_item(GE.CHAVE, GE.NOME, ge['situacao'], ge['detalhe'], ge['o_que_fazer'], ge['faltando'],
                       extra={'protocolo': ge['protocolo']}))

    itens.append(_item('astrea', 'Astrea (sistema anterior, em paralelo)', 'depende_fornecedor',
                       'Sem API usada aqui. A migracao para o Infinitum entra pela importacao de planilha, '
                       'com simulacao antes de gravar e sem duplicar processo.',
                       'Exportar a planilha em CSV e usar a importacao do Infinitum (simular antes de confirmar).'))
    return itens


def _acao(sit, padrao):
    if sit == 'conectada':
        return 'Nada a fazer. Repetir o teste se algo parecer parado.'
    if sit == 'erro':
        return 'Ver a mensagem de erro, corrigir e rodar o teste de novo.'
    if sit == 'falta_credencial':
        return 'Preencher as variaveis que faltam no config/.env (sem colar o valor aqui).'
    return padrao


async def _saudes(db: AsyncSession):
    linhas = (await db.execute(select(SaudeIntegracao))).scalars().all()
    return {x.chave: x for x in linhas}


@router.get('/')
async def listar(user: Usuario = Depends(requer_admin), db: AsyncSession = Depends(get_db)):
    saudes = await _saudes(db)
    itens = await asyncio.to_thread(_montar, saudes)
    return {'itens': itens, 'gerado_em': datetime.now().isoformat(timespec='minutes')}


def _testar_infinitum():
    cli = INF.cliente()
    try:
        cli.minhas_orgs()
        return True, 'Token aceito pelo Infinitum.'
    except INF.InfinitumErro as e:
        return False, _limpa(e, cli.token)


def _testar_legalmail():
    r = LM.testar()
    return bool(r.get('ok')), _limpa(r.get('mensagem'), CFG.valor('LEGALMAIL_IMAP_SENHA'))


TESTES = {'infinitum': _testar_infinitum, 'legalmail': _testar_legalmail}


@router.post('/{chave}/testar')
async def testar(chave: str, user: Usuario = Depends(requer_admin), db: AsyncSession = Depends(get_db)):
    if chave not in TESTES:
        raise HTTPException(409, 'sem teste pelo painel: depende do fornecedor (%s)' % chave)
    ok, msg = await asyncio.to_thread(TESTES[chave])
    agora = datetime.now()
    linha = await db.get(SaudeIntegracao, chave)
    if linha is None:
        linha = SaudeIntegracao(chave=chave)
        db.add(linha)
    if ok:
        linha.ultimo_sucesso = agora
        linha.mensagem_erro = None
    else:
        linha.ultimo_erro = agora
        linha.mensagem_erro = msg
    await db.commit()
    return {'chave': chave, 'ok': ok, 'mensagem': msg, 'quando': _iso(agora)}
