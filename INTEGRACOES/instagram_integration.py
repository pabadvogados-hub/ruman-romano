# -*- coding: utf-8 -*-
"""Publicação no Instagram (Content Publishing API), uma conta por sócio.

config/.env: INSTAGRAM_TOKEN_ELAINE / INSTAGRAM_ID_ELAINE, e o mesmo com _DANIEL.
Permissões do token: instagram_basic, instagram_content_publish e instagram_manage_insights.

Exigências da API: mídia em link https público, imagem JPEG, carrossel de 2 a 10 itens. A publicação é imediata
(quem segura o horário é SYNC/publicar_instagram.py) e não existe função para apagar: remover é no aplicativo.
"""
import os
import time
from datetime import datetime, timedelta

import requests

BASE = 'https://graph.facebook.com/v24.0'
SOCIOS = ('elaine', 'daniel')
ESPERA = {'imagem': 120, 'video': 600}      # vídeo demora mais para processar
INTERVALO = 5


class ErroInstagram(Exception):
    """Mensagem curta e segura para mostrar a uma pessoa (nunca traz token nem URL)."""


def credenciais(socio):
    if socio not in SOCIOS:
        raise ErroInstagram('sócio desconhecido')
    nomes = ['INSTAGRAM_TOKEN_%s' % socio.upper(), 'INSTAGRAM_ID_%s' % socio.upper()]
    valores = [(os.getenv(n) or '').strip() for n in nomes]
    faltam = [n for n, v in zip(nomes, valores) if not v]
    if faltam:
        raise ErroInstagram('Instagram não conectado para este sócio. Falta no config/.env: %s' % ', '.join(faltam))
    return tuple(valores)


def configurado(socio):
    try:
        return bool(credenciais(socio))
    except ErroInstagram:
        return False


def _api(metodo, caminho, token, **dados):
    dados['access_token'] = token
    try:
        r = requests.request(metodo, '%s/%s' % (BASE, caminho), timeout=120,
                             **{'params' if metodo == 'GET' else 'data': dados})
        d = r.json()
    except (requests.RequestException, ValueError):
        raise ErroInstagram('não foi possível falar com o Instagram agora')
    if r.status_code not in (200, 201) or 'error' in d:
        raise ErroInstagram('Instagram respondeu: %s' % str((d.get('error') or {}).get('message') or r.status_code)[:200])
    return d


def _aguardar(container, token, tipo):
    limite = time.time() + ESPERA[tipo]
    while time.time() < limite:
        st = _api('GET', container, token, fields='status_code').get('status_code')
        if st == 'FINISHED':
            return
        if st in ('ERROR', 'EXPIRED'):
            raise ErroInstagram('o Instagram não conseguiu processar a mídia')
        time.sleep(INTERVALO)
    raise ErroInstagram('a mídia demorou demais para processar')


def ja_no_ar(conta, token, legenda, dias=90):
    """Link da publicação com o mesmo começo de legenda nos últimos 90 dias, para nunca repetir peça."""
    corte = datetime.utcnow() - timedelta(days=dias)
    inicio = ' '.join(legenda.split())[:90]
    for m in _api('GET', '%s/media' % conta, token, fields='id,caption,timestamp,permalink', limit=100).get('data') or []:
        quando = datetime.strptime(m['timestamp'][:19], '%Y-%m-%dT%H:%M:%S')
        if quando >= corte and ' '.join((m.get('caption') or '').split())[:90] == inicio:
            return m
    return None


def publicar(socio, formato, urls, legenda):
    """formato: video | carrossel | estatico. -> {'id', 'permalink', 'repetida'}. Falha vira ErroInstagram."""
    token, conta = credenciais(socio)
    repetida = ja_no_ar(conta, token, legenda)
    if repetida:
        return {'id': repetida['id'], 'permalink': repetida.get('permalink') or '', 'repetida': True}
    media = '%s/media' % conta
    if formato == 'video':
        c = _api('POST', media, token, media_type='REELS', video_url=urls[0], caption=legenda, share_to_feed='true')['id']
        _aguardar(c, token, 'video')
    elif len(urls) == 1:
        c = _api('POST', media, token, image_url=urls[0], caption=legenda)['id']
        _aguardar(c, token, 'imagem')
    else:
        filhos = [_api('POST', media, token, image_url=u, is_carousel_item='true')['id'] for u in urls]
        c = _api('POST', media, token, media_type='CAROUSEL', children=','.join(filhos), caption=legenda)['id']
        _aguardar(c, token, 'imagem')
    mid = _api('POST', '%s/media_publish' % conta, token, creation_id=c)['id']
    try:
        link = _api('GET', mid, token, fields='permalink').get('permalink') or ''
    except ErroInstagram:       # já publicou: a falta do link não pode virar "falhou"
        link = ''
    return {'id': mid, 'permalink': link, 'repetida': False}


def metricas(socio, media_id):
    token, _ = credenciais(socio)
    d = _api('GET', '%s/insights' % media_id, token, metric='reach,likes,comments,saved')
    v = {x['name']: int(((x.get('values') or [{}])[0]).get('value') or 0) for x in d.get('data') or []}
    return {'alcance': v.get('reach'), 'curtidas': v.get('likes'), 'comentarios': v.get('comments'),
            'salvamentos': v.get('saved')}


if __name__ == '__main__':
    for s in SOCIOS:        # só diz se está configurado; não publica nada
        print(s, 'conectado' if configurado(s) else 'não configurado')
