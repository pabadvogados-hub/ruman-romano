"""Modulo Gerar Peca (ANTIGO) - APOSENTADO.

O motor antigo de pecas (lista de agentes civel/trabalhista, IA direta e Gerar Peca por tipo) saiu
do escritorio. A geracao de pecas por area e a analise de documentos estao em /api/pecas-area
(routers/pecas_area.py, catalogo por area e IA pela assinatura).

Esta rota so existe para a tela antiga (peca-agentes.js) receber uma resposta clara em vez de
um erro estranho. Toda chamada responde 410 Gone.
"""
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from ..deps import usuario_atual

router = APIRouter(prefix='/api/peca', tags=['peca'])

_MSG = {'detail': 'Gerar peca antigo foi desativado. Use /api/pecas-area (pecas por area).',
        'substituto': '/api/pecas-area'}


@router.api_route('/{caminho:path}', methods=['GET', 'POST', 'PUT', 'PATCH', 'DELETE'], include_in_schema=False)
async def aposentado(caminho: str, user=Depends(usuario_atual)):
    return JSONResponse(_MSG, status_code=410)
