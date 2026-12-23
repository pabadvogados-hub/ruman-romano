# -*- coding: utf-8 -*-
"""Card que entra em Contratação: abre o lote de documentos e a pasta do cliente (C5).

Idempotente por card: o mesmo card não abre dois lotes. Os documentos que já chegaram antes ficam no lote
de recebimento; aqui só se cria o lote de contratação com a pasta, que é o que a equipe usa depois.
Sem Google conectado a pasta fica neste computador e o retorno avisa.
"""
import json

from sqlalchemy import select

from .. import nucleos as N
from . import pasta as PS
from .modelo import LoteDocumentos

ORIGEM_PREFIXO = 'card:'


async def abrir_para_card(db, area, nome_cliente, conversa_ref):
    """-> {'id', 'criado', 'pasta', 'aviso'}. Não envia nada ao cliente."""
    if N.nucleo(area) is None:
        raise ValueError('área desconhecida')
    socio = N.socio_da_area(area)
    origem = ORIGEM_PREFIXO + str(conversa_ref)
    lote = (await db.execute(select(LoteDocumentos).where(
        LoteDocumentos.criado_por == origem, LoteDocumentos.area == area).limit(1))).scalar_one_or_none()
    info = PS.criar(socio, area, nome_cliente or 'SEM NOME')
    if lote is not None:
        return {'id': lote.id, 'criado': False, 'pasta': info['caminho'], 'aviso': info['aviso']}
    lote = LoteDocumentos(area=area, socio=socio, cliente_nome=(nome_cliente or '')[:200], tribunal='',
                          status='em_contratacao', criado_por=origem[:200], pasta=info['caminho'])
    lote.resultado = json.dumps({'pasta_cliente': info['caminho'], 'itens': [], 'faltando': [],
                                 'avisos': [info['aviso']] if info.get('aviso') else []}, ensure_ascii=False)
    db.add(lote)
    await db.flush()
    return {'id': lote.id, 'criado': True, 'pasta': info['caminho'], 'aviso': info['aviso']}
