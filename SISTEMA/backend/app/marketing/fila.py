# -*- coding: utf-8 -*-
"""Publicação de verdade. Instagram: pela API oficial, quando a conta do sócio está no config/.env.

TikTok e YouTube ainda não têm conector: o item fica 'aguardando_conta' e a mensagem diz isso. Nada é marcado como
publicado sem publicação real.
"""
import sys
from pathlib import Path

from . import midias as MD

CANAIS_NOME = {'instagram': 'Instagram', 'tiktok': 'TikTok', 'youtube': 'YouTube'}
AGUARDANDO, PUBLICANDO, PUBLICADO, FALHOU = 'aguardando_conta', 'publicando', 'publicado', 'falhou'


def _instagram():
    raiz = str(Path(__file__).resolve().parents[4] / 'INTEGRACOES')
    if raiz not in sys.path:
        sys.path.insert(0, raiz)
    import instagram_integration
    return instagram_integration


def conectado(canal, socio) -> bool:
    return canal == 'instagram' and _instagram().configurado(socio)


def aviso_sem_conta(canal):
    return ('A conta do %s ainda não está conectada ao sistema. Nada foi publicado. O item fica na fila até a conexão.'
            % CANAIS_NOME.get(canal, canal))


def conferir_midias(formato, nomes):
    """Erro de quantidade ou de tipo aparece antes de falar com o Instagram."""
    if formato == 'video' and len(nomes) != 1:
        raise ValueError('Anexe o vídeo da peça antes de publicar.')
    if formato == 'estatico' and len(nomes) != 1:
        raise ValueError('Peça estática leva uma imagem.')
    if formato == 'carrossel' and not 2 <= len(nomes) <= MD.MAX_ITENS:
        raise ValueError('Carrossel leva de 2 a 10 imagens.')
    if any(MD.caminho(n) is None for n in nomes):
        raise ValueError('Uma das mídias desta peça não está mais no servidor. Anexe de novo.')
    if any(n.endswith('.mp4') != (formato == 'video') for n in nomes):
        raise ValueError('O tipo do arquivo não combina com o formato da peça.')


def publicar(canal, socio, formato, nomes, legenda):
    """Demorado (vídeo leva minutos): chamar fora do laço do servidor. Falha vira status, nunca exceção."""
    if not conectado(canal, socio):
        return {'status': AGUARDANDO, 'mensagem': aviso_sem_conta(canal)}
    ig = _instagram()
    try:
        r = ig.publicar(socio, formato, [MD.url_publica(n) for n in nomes], legenda)
    except (ValueError, ig.ErroInstagram) as e:
        return {'status': FALHOU, 'mensagem': 'Não publicado: %s' % e}
    except Exception as e:
        return {'status': FALHOU, 'mensagem': 'Falha inesperada (%s). Confira no aplicativo antes de tentar de novo.'
                                              % type(e).__name__}
    return {'status': PUBLICADO, 'media_id': r['id'], 'permalink': r['permalink'],
            'mensagem': 'Já estava no ar com a mesma legenda.' if r['repetida'] else 'Publicado.'}
