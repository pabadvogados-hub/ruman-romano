"""
Integracao com a Meta Marketing API (Facebook/Instagram Ads).

Token: System User permanente (nao expira). Guardado em config/.env como META_ADS_TOKEN.
Conta padrao (tela legada de campanhas): META_AD_ACCOUNT no config/.env. Sem ela, nada e consultado.

Funcoes principais:
  get_token()                                   -> str | None
  listar_contas()                               -> [ {name, id, ...} ]
  listar_campanhas(account_id, ativas=False)    -> [ {name, status, objective, ...} ]
  insights(obj_id, level, date_preset, ...)     -> [ rows ]
  conversas(actions)                            -> int   (conversas WhatsApp)
  custo_por(cost_per_action_type, tipo)         -> float
  achar_campanha(account_id, nome_parcial)      -> dict | None
  resumo_campanha(camp_id, date_preset)         -> dict  (gasto, conversas, cpconv, ctr...)

Endpoints (Graph API v21):
  GET /me/adaccounts
  GET /{account_id}/campaigns
  GET /{object_id}/insights
"""
import os
import json
import logging
import requests

log = logging.getLogger('integracoes.meta_ads')


def conta_padrao():
    c = (os.getenv('META_AD_ACCOUNT') or '').strip()
    return c if not c or c.startswith('act_') else 'act_' + c


def __getattr__(nome):      # meta.CONTA_PADRAO e lida na hora do uso, depois que o .env foi carregado
    if nome == 'CONTA_PADRAO':
        return conta_padrao()
    raise AttributeError(nome)


BASE = 'https://graph.facebook.com/v21.0'

# acao que representa "lead" real numa campanha de WhatsApp
CONV = 'onsite_conversion.messaging_conversation_started_7d'


def get_token():
    """Retorna o System User token do .env. None se ausente."""
    tok = os.getenv('META_ADS_TOKEN')
    if not tok:
        log.warning('META_ADS_TOKEN ausente no config/.env')
    return tok


def _get(path, params=None):
    """GET na Graph API com token. Retorna dict (json) ou {} em erro."""
    tok = get_token()
    if not tok or path.startswith('/'):     # sem token ou sem conta configurada
        return {}
    params = dict(params or {})
    params['access_token'] = tok
    try:
        r = requests.get(f'{BASE}/{path}', params=params, timeout=60)
    except Exception as e:
        log.warning(f'GET {path}: {e}')
        return {}
    if r.status_code != 200:
        log.warning(f'GET {path} {r.status_code}: {r.text[:200]}')
        return {}
    return r.json() or {}


def _post(obj_id, data):
    """POST (alteracao) na Graph API. Retorna (ok, resp_json)."""
    tok = get_token()
    if not tok:
        return False, {}
    payload = dict(data or {})
    payload['access_token'] = tok
    try:
        r = requests.post(f'{BASE}/{obj_id}', data=payload, timeout=60)
    except Exception as e:
        log.warning(f'POST {obj_id}: {e}')
        return False, {}
    ok = r.status_code in (200, 201)
    if not ok:
        log.warning(f'POST {obj_id} {r.status_code}: {r.text[:200]}')
    return ok, (r.json() or {})


# ============================================================
# LEITURA
# ============================================================

def listar_contas():
    """Todas as contas de anuncio acessiveis."""
    d = _get('me/adaccounts', {
        'fields': 'name,account_id,currency,account_status,amount_spent',
        'limit': 100,
    })
    return d.get('data', [])


def listar_campanhas(account_id=None, ativas=False):
    """Campanhas de uma conta. ativas=True filtra so as ACTIVE."""
    d = _get(f'{account_id or conta_padrao()}/campaigns', {
        'fields': 'name,status,effective_status,objective,daily_budget,lifetime_budget',
        'limit': 200,
    })
    camps = d.get('data', [])
    if ativas:
        camps = [c for c in camps if c.get('effective_status') == 'ACTIVE']
    return camps


def insights(obj_id, level='campaign', date_preset='last_7d',
             time_increment=None, fields=None):
    """
    Insights de campanha/conjunto/anuncio.
    level: 'campaign' | 'adset' | 'ad'
    date_preset: 'today','yesterday','last_7d','last_14d','last_30d','maximum'...
    time_increment: 1 para serie diaria
    """
    if fields is None:
        fields = ('spend,impressions,reach,clicks,ctr,cpc,frequency,'
                  'actions,cost_per_action_type')
    params = {'level': level, 'fields': fields, 'date_preset': date_preset, 'limit': 500}
    if time_increment:
        params['time_increment'] = time_increment
    return _get(f'{obj_id}/insights', params).get('data', [])


def conversas(actions):
    """Extrai o numero de conversas WhatsApp de uma lista de actions."""
    for a in (actions or []):
        if a.get('action_type') == CONV:
            return int(float(a['value']))
    return 0


def custo_por(cost_per_action_type, tipo=CONV):
    """Custo por acao (ex: por conversa)."""
    for a in (cost_per_action_type or []):
        if a.get('action_type') == tipo:
            return round(float(a['value']), 2)
    return 0.0


def achar_campanha(account_id=None, nome_parcial=''):
    """Acha a 1a campanha cujo nome contem nome_parcial (case-insensitive)."""
    for c in listar_campanhas(account_id):
        if nome_parcial.lower() in (c.get('name', '').lower()):
            return c
    return None


def resumo_campanha(camp_id, date_preset='last_7d'):
    """Resumo pronto de uma campanha no periodo."""
    rows = insights(camp_id, level='campaign', date_preset=date_preset)
    if not rows:
        return {}
    r = rows[0]
    return {
        'gasto': round(float(r.get('spend', 0)), 2),
        'conversas': conversas(r.get('actions')),
        'custo_por_conversa': custo_por(r.get('cost_per_action_type')),
        'impressoes': int(r.get('impressions', 0)),
        'alcance': int(r.get('reach', 0)),
        'cliques': int(r.get('clicks', 0)),
        'ctr': round(float(r.get('ctr', 0)), 2),
        'cpc': round(float(r.get('cpc', 0)), 2),
        'periodo': f"{r.get('date_start')} a {r.get('date_stop')}",
    }


# ============================================================
# ALTERACAO (usar com cautela - muda a conta de verdade)
# ============================================================

def pausar(obj_id):
    """Pausa uma campanha/conjunto/anuncio."""
    return _post(obj_id, {'status': 'PAUSED'})[0]


def ativar(obj_id):
    """Ativa uma campanha/conjunto/anuncio."""
    return _post(obj_id, {'status': 'ACTIVE'})[0]


def definir_orcamento_diario(adset_id, reais):
    """Define orcamento diario de um conjunto (em reais)."""
    return _post(adset_id, {'daily_budget': int(reais * 100)})[0]


# ============================================================
# POR SOCIO (Ruman & Romano): uma conta de anuncio por socio, credenciais com sufixo _ELAINE / _DANIEL.
# Usado por marketing/servico.py. As funcoes acima (legado das campanhas) continuam como estavam.
#   META_ADS_TOKEN_ELAINE / META_AD_ACCOUNT_ID_ELAINE, e o mesmo com _DANIEL.
# Leitura por padrao. Alteracao (pausar, orcamento) so e chamada depois da confirmacao de um socio.
# ============================================================
SOCIOS = ('elaine', 'daniel')
# a Graph API so aceita nome/id de campanha e anuncio nos niveis abaixo da conta
CAMPOS_BASE = 'spend,impressions,reach,clicks,inline_link_clicks,ctr,frequency,actions'
CAMPOS_NIVEL = {'account': '', 'campaign': ',campaign_id,campaign_name',
                'ad': ',ad_id,ad_name,campaign_id,campaign_name,video_p25_watched_actions,video_p75_watched_actions'}
FORM = 'lead'   # formulario de cadastro


class ErroMeta(Exception):
    """Mensagem curta e segura para mostrar a uma pessoa (nunca traz token nem URL)."""


def credenciais(socio):
    if socio not in SOCIOS:
        raise ErroMeta('socio desconhecido: %s' % socio)
    s = socio.upper()
    token = (os.getenv('META_ADS_TOKEN_%s' % s) or '').strip()
    conta = (os.getenv('META_AD_ACCOUNT_ID_%s' % s) or '').strip()
    faltam = [n for n, v in (('META_ADS_TOKEN_%s' % s, token), ('META_AD_ACCOUNT_ID_%s' % s, conta)) if not v]
    if faltam:
        raise ErroMeta('Meta Ads nao configurado para este socio. Falta no config/.env: %s' % ', '.join(faltam))
    if not conta.startswith('act_'):
        conta = 'act_' + conta
    return token, conta


def configurado(socio) -> bool:
    try:
        credenciais(socio)
        return True
    except ErroMeta:
        return False


def _chamar(metodo, caminho, token, params=None):
    """Chamada na Graph API. Erro vira ErroMeta com texto curto, sem o token."""
    dados = dict(params or {})
    dados['access_token'] = token
    try:
        if metodo == 'GET':
            r = requests.get('%s/%s' % (BASE, caminho), params=dados, timeout=60)
        else:
            r = requests.post('%s/%s' % (BASE, caminho), data=dados, timeout=60)
    except requests.RequestException:
        raise ErroMeta('nao foi possivel falar com a Meta agora (rede ou tempo esgotado)')
    if r.status_code not in (200, 201):
        try:
            msg = (r.json().get('error') or {}).get('message', '')
        except ValueError:
            msg = ''
        raise ErroMeta('Meta respondeu %s%s' % (r.status_code, (': ' + msg[:200]) if msg else ''))
    try:
        return r.json() or {}
    except ValueError:
        return {}


def _paginado(caminho, token, params):
    """Segue as paginas da Graph API (data + paging.next)."""
    linhas = []
    d = _chamar('GET', caminho, token, params)
    while True:
        linhas.extend(d.get('data') or [])
        proxima = ((d.get('paging') or {}).get('next') or '')
        if not proxima:
            return linhas
        try:
            r = requests.get(proxima, timeout=60)
            d = r.json() if r.status_code == 200 else {}
        except (requests.RequestException, ValueError):
            raise ErroMeta('falha ao ler a proxima pagina da Meta')
        if not d:
            return linhas


def campanhas_socio(socio):
    token, conta = credenciais(socio)
    return _paginado('%s/campaigns' % conta, token, {
        'fields': 'name,status,effective_status,objective,daily_budget', 'limit': 200})


def insights_socio(socio, level='campaign', desde='', ate=''):
    """Metricas do periodo (datas AAAA-MM-DD) para a conta do socio. level: account | campaign | ad."""
    token, conta = credenciais(socio)
    if not (desde and ate):
        raise ErroMeta('periodo sem data inicial ou final')
    if level not in CAMPOS_NIVEL:
        raise ErroMeta('nivel de insight desconhecido: %s' % level)
    return _paginado('%s/insights' % conta, token, {
        'level': level, 'fields': CAMPOS_BASE + CAMPOS_NIVEL[level], 'limit': 500,
        'time_range': json.dumps({'since': desde, 'until': ate})})


def formularios(actions):
    for a in (actions or []):
        if a.get('action_type') == FORM:
            try:
                return int(float(a.get('value') or 0))
            except (TypeError, ValueError):
                return 0
    return 0


def pausar_campanha_socio(socio, campanha_id):
    token, _ = credenciais(socio)
    return bool(_chamar('POST', str(campanha_id), token, {'status': 'PAUSED'}).get('success', True))


def situacao_verba(socio, campanha_id):
    """-> (verba diaria atual em reais ou None, True se algum conjunto ativo ainda esta aprendendo)."""
    token, _ = credenciais(socio)
    c = _chamar('GET', str(campanha_id), token, {'fields': 'daily_budget'})
    conjuntos = _paginado('%s/adsets' % campanha_id, token, {'fields': 'effective_status,learning_stage_info', 'limit': 200})
    aprendendo = any(x.get('effective_status') == 'ACTIVE'
                     and (x.get('learning_stage_info') or {}).get('status') == 'LEARNING' for x in conjuntos)
    return (float(c['daily_budget']) / 100 if c.get('daily_budget') else None), aprendendo


def orcamento_socio(socio, campanha_id, reais):
    """Orcamento diario da campanha, em reais (a Meta pede centavos)."""
    if reais <= 0:
        raise ErroMeta('orcamento precisa ser maior que zero')
    token, _ = credenciais(socio)
    return bool(_chamar('POST', str(campanha_id), token,
                        {'daily_budget': int(round(reais * 100))}).get('success', True))


if __name__ == '__main__':
    # smoke test rapido
    import sys
    envp = os.path.join(os.path.dirname(__file__), '..', 'config', '.env')
    if os.path.exists(envp):
        for line in open(envp, encoding='utf-8', errors='ignore'):
            line = line.strip()
            if '=' in line and not line.startswith('#'):
                k, v = line.split('=', 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    print('Token presente:', bool(get_token()))
    for c in listar_contas():
        print(' Conta:', c.get('name'), c.get('id'))
