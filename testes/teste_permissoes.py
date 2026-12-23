# -*- coding: utf-8 -*-
"""Teste de permissões de TODAS as rotas do app. Offline, sem IA e sem rede.

1. Percorre cada rota registrada (todo método) SEM login e exige 401 ou 403. A única exceção é a lista
   PUBLICAS abaixo: login, webhooks (que checam segredo na própria URL) e o portal do cliente (token próprio).
2. Usuário comum (papel 'usuario', sem financeiro, não é sócio) não vê financeiro nem RH, não liga/desliga
   agentes e não aprova nada da fila jurídica.

Rode da raiz:  python testes/teste_permissoes.py
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _apoio import app_teste, fim, ok  # noqa: E402  (ajusta o caminho e o banco temporario)

from fastapi.routing import APIRoute  # noqa: E402

# Rotas que NÃO exigem login, e por quê. Qualquer outra que responda sem login é falha.
PUBLICAS = {
    ('POST', '/api/auth/login'),        # entrada do sistema
    ('GET', '/api/health'),             # sinal de vida, sem dado
    ('GET', '/health'),
    ('GET', '/'),                       # casca da tela (o JS pede os dados com login)
    # pagina do widget do Pluggy: HTML fixo, sem dado; a tela pega o token do login (localStorage) e chama a API
    ('GET', '/api/fin/pluggy/conectar'),
}
# Rotas com chave propria no proprio endpoint (fora do login). Cada uma tem a verificacao abaixo.
CHAVE_PROPRIA = {
}
# Prefixos que têm autenticação própria (segredo na URL ou token do portal), fora do usuario_atual.
PREFIXOS_PROPRIOS = ('/api/portal', '/portal')
# Qualquer caminho com /webhook/ tem segredo na URL (checado no próprio endpoint)
TEM_SEGREDO_NA_URL = ('/webhook/',)
# Rotas de arquivo estático / documentação / SPA não são API
IGNORAR = ('/docs', '/redoc', '/openapi.json', '/static', '/favicon')

METODOS_OK = {'GET', 'POST', 'PUT', 'PATCH', 'DELETE'}


def _preenche(path):
    """/api/x/{id}/{nome} -> /api/x/1/1 (valor neutro: a autenticação vem antes de qualquer validação)."""
    return re.sub(r'\{[^}]+\}', '1', path)


def _rotas(app):
    """Todas as rotas efetivas (com o prefixo de cada router). O FastAPI novo guarda os routers incluídos
    de forma preguiçosa, então a lista sai do esquema OpenAPI, que é gerado das mesmas rotas."""
    saida = []
    for caminho, operacoes in app.openapi()['paths'].items():
        if ':path' in caminho:         # catch-all de SPA: serve o index.html, não é API
            continue
        if any(caminho.startswith(p) for p in IGNORAR):
            continue
        for m in operacoes:
            if m.upper() in METODOS_OK:
                saida.append((m.upper(), caminho))
    return sorted(saida)


print('Rotas sem login')
with app_teste() as (c, admin_h):
    import app.main_vps as M
    rotas = _rotas(M.app)
    ok(len(rotas) > 50, 'o app tem rotas para varrer (%d)' % len(rotas))
    falhas = []
    publicas_vistas = []
    proprias = 0
    for metodo, caminho in rotas:
        if (metodo, caminho) in PUBLICAS:
            publicas_vistas.append((metodo, caminho))
            continue
        if (metodo, caminho) in CHAVE_PROPRIA:
            proprias += 1
            continue
        if caminho.startswith(PREFIXOS_PROPRIOS) or any(t in caminho for t in TEM_SEGREDO_NA_URL):
            proprias += 1
            continue
        try:
            r = c.request(metodo, _preenche(caminho), json={} if metodo in ('POST', 'PUT', 'PATCH') else None)
        except Exception as e:                       # erro não tratado no caminho sem login também é falha
            falhas.append((metodo, caminho, 'excecao %s' % type(e).__name__))
            continue
        if r.status_code not in (401, 403):
            falhas.append((metodo, caminho, r.status_code))
    ok(not falhas, 'nenhuma rota responde sem login (%d varridas; %d com segredo/token próprio)'
       % (len(rotas) - len(publicas_vistas) - proprias, proprias))
    for metodo, caminho, status in falhas[:40]:
        print('     FALHA: %s %s -> %s' % (metodo, caminho, status))
    ok(('POST', '/api/auth/login') in rotas, 'o login existe no app e continua na lista pública')

    print('Usuário comum')
    import asyncio
    from app.security import criar_token
    from seed_admin import criar_ou_atualizar
    # o admin do teste é o id 1 (Dra. Elaine, em equipe.json). Um sócio de mentira no id 2 (Dr. Daniel) e a
    # equipe no id 3: quem aprova é decidido pelo id, então a equipe não pode cair no id de um sócio.
    asyncio.run(criar_ou_atualizar('Socio Teste', 'socio@teste.local', 'senha-de-teste-123', papel='admin',
                                   financeiro=True))
    asyncio.run(criar_ou_atualizar('Equipe Teste', 'equipe@teste.local', 'senha-de-teste-123', papel='usuario',
                                   financeiro=False))
    comum = {'Authorization': 'Bearer %s' % criar_token('equipe@teste.local', 'usuario', 'Equipe Teste')}

    r = c.get('/api/fin-socios/resumo', headers=comum)
    ok(r.status_code == 403, 'financeiro dos sócios: usuário comum recebe 403 (%s)' % r.status_code)
    r = c.get('/api/fin-socios/lista', headers=comum)
    ok(r.status_code == 403, 'cobranças dos sócios: usuário comum recebe 403 (%s)' % r.status_code)
    r = c.get('/api/fin/', headers=comum)
    ok(r.status_code in (403, 404, 405), 'financeiro próprio: usuário comum não lê (%s)' % r.status_code)
    r = c.get('/api/rh/', headers=comum)
    ok(r.status_code in (403, 404, 405), 'RH: usuário comum não lê (%s)' % r.status_code)
    r = c.put('/api/agentes-ia/agentes/bancario/ligado', json={'ligado': False}, headers=comum)
    ok(r.status_code == 403, 'liga/desliga de agente: usuário comum recebe 403 (%s)' % r.status_code)
    r = c.post('/api/fin-socios/regua/enviar', headers=comum)
    ok(r.status_code == 403, 'envio da régua: usuário comum recebe 403 (%s)' % r.status_code)
    r = c.post('/api/publicacoes-cliente/agenda/1/aprovar', headers=comum)
    ok(r.status_code == 403, 'aprovar lançamento de agenda: usuário comum recebe 403 (%s)' % r.status_code)
    r = c.post('/api/atendimento/aprovacoes/1/aprovar', json={'texto': None}, headers=comum)
    ok(r.status_code == 403, 'aprovar fila jurídica: usuário comum recebe 403 (%s)' % r.status_code)
    r = c.get('/api/voz/credenciais', headers=comum)
    ok(r.status_code in (403, 404), 'voz: sem ramal responde 404 e não 500 (%s)' % r.status_code)
fim()
