# -*- coding: utf-8 -*-
"""Teste OFFLINE do marketing por socio. Sem rede, sem Meta de verdade, sem IA de verdade.

    python testes/teste_marketing_socios.py      -> termina com "N verificacoes, 0 falha(s)"
"""
import asyncio
import os
import shutil
import subprocess

from _apoio import BACK, RAIZ, fim, ok

import app.database as D
import app.whatsapp.models  # noqa: F401  (registra as tabelas do CRM no Base)
from app.marketing import horarios as H
from app.marketing import modelos as MO
from app.marketing import oab
from app.marketing import servico as S
from app.security import criar_token

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.routers.marketing_socios import router

# ---------------------------------------------------------------- 1. revisao de publicidade
print('1. revisao de publicidade (OAB)')
r = oab.revisar('Garantimos a sua indenizacao em poucos dias.')
ok(not r['ok'] and any(p['regra'] == 'promessa de resultado' and p['gravidade'] == 'bloqueia' for p in r['pontos']),
   'promessa de resultado bloqueia')
r = oab.revisar('Somos o melhor escritorio da regiao.')
ok(not r['ok'] and any(p['regra'] == 'autopromocao' for p in r['pontos']), 'superlativo sobre si bloqueia')
r = oab.revisar('Indique um amigo e ganhe comissao.')
ok(not r['ok'] and any(p['regra'] == 'captacao' for p in r['pontos']), 'comissao por indicacao bloqueia')
r = oab.revisar('Nao sabe se tem direito? Converse com a equipe e tire sua duvida, sem compromisso.')
ok(r['ok'] and all(p['gravidade'] == 'atencao' for p in r['pontos']), 'texto informativo passa sem bloqueio')
r = oab.revisar('Consulta com valor de R$ 500 e parcelado.')
ok(r['ok'] and any(p['gravidade'] == 'atencao' for p in r['pontos']), 'preco e parcelamento pedem decisao, nao bloqueiam')
ok(not oab.revisar('   ')['ok'], 'texto vazio nao passa')
ok(not oab.revisar('Taxa de 90% de sucesso nas causas.')['ok'], 'percentual de sucesso bloqueia')

# ---------------------------------------------------------------- 2. melhores horarios (so dado real)
print('2. melhor horario so com dado real')
def pub(hora, eng=5, alc=100):
    return {'canal': 'instagram', 'horario_publicacao': hora, 'alcance': alc, 'curtidas': eng,
            'comentarios': 0, 'salvamentos': 0}
ok(H.melhores_horarios([pub('09:00')] * 3, 'instagram')['sem_dado'] is True, 'poucas publicacoes: sem sugestao')
ok(H.melhores_horarios([pub('09:00', 1)] * 9 + [{'canal': 'instagram', 'horario_publicacao': '09:00'}],
                       'instagram')['medidas'] == 9, 'publicacao sem alcance nao entra na conta')
lista = [pub('09:00', 2)] * 6 + [pub('18:00', 9)] * 6
h = H.melhores_horarios(lista, 'instagram')
ok(not h['sem_dado'] and h['faixas'][0]['hora'] == '18:00', 'faixa de maior engajamento vem primeiro')
ok(H.melhores_horarios(lista, 'tiktok')['sem_dado'] is True, 'canal sem dado nao herda o de outro canal')

# ---------------------------------------------------------------- 3. Meta sem credencial nao chama a rede
print('3. Meta sem credencial')
import meta_ads_integration as M  # noqa: E402  (pasta INTEGRACOES esta no path pelo _apoio? garantimos abaixo)
for k in list(os.environ):
    if k.startswith('META_'):
        os.environ.pop(k)
ok(M.configurado('elaine') is False and M.configurado('daniel') is False, 'sem .env: nenhum socio configurado')
try:
    M.insights_socio('elaine', 'campaign', '2026-12-01', '2026-12-07')
    ok(False, 'insights sem credencial deveria falhar')
except M.ErroMeta as e:
    ok('META_ADS_TOKEN_ELAINE' in str(e), 'erro diz qual variavel falta (sem valor)')
try:
    M.pausar_campanha_socio('daniel', '123')
    ok(False, 'pausar sem credencial deveria falhar')
except M.ErroMeta:
    ok(True, 'pausar sem credencial recusa antes de falar com a Meta')
try:
    M.campanhas_socio('marciano')
    ok(False, 'socio desconhecido deveria falhar')
except M.ErroMeta:
    ok(True, 'socio fora de Elaine e Daniel e recusado')

# ---------------------------------------------------------------- 4. sugestoes explicadas
print('4. sugestoes')
camp = {'campanha_id': '111', 'nome': 'Campanha A', 'gasto': 150.0, 'leads_meta': 8, 'leads_crm': 6,
        'qualificados': 0, 'desqualificados': 6, 'motivos': [{'motivo': 'fora da area', 'total': 6}],
        'cpl': 18.75, 'cpl_qualificado': None, 'frequencia': 1.2, 'orcamento_diario': 50.0, 'status': 'ACTIVE'}
s = S.sugestoes([camp])
pausa = [x for x in s if x['acao'] and x['acao']['tipo'] == 'pausar']
ok(len(pausa) == 1 and pausa[0]['acao']['campanha_id'] == '111' and 'fora da area' in pausa[0]['por_que'],
   'gasto sem qualificado vira proposta de pausa, com o motivo mais comum')
boa = dict(camp, campanha_id='222', nome='B', qualificados=4, cpl_qualificado=20.0, gasto=80.0, leads_crm=5)
ruim = dict(camp, campanha_id='333', nome='C', qualificados=3, cpl_qualificado=60.0, gasto=180.0, leads_crm=5)
s = S.sugestoes([boa, ruim])
aumento = [x for x in s if x['acao'] and x['acao']['tipo'] == 'orcamento' and x['acao']['campanha_id'] == '222']
ok(len(aumento) == 1 and abs(aumento[0]['acao']['valor_novo'] - 55.0) < 0.01, 'verba sobe 10% so na campanha mais barata')
ok(not any(x['acao'] and x['acao']['campanha_id'] == '333' for x in s), 'campanha cara nao recebe acao de verba')
ok(all(x['por_que'] for x in s), 'toda sugestao traz o porque')

# ---------------------------------------------------------------- 5. banco e rotas (sem Meta, sem IA)
print('5. rotas e permissoes')
async def _preparar():
    async with D.engine.begin() as conn:
        await conn.run_sync(D.Base.metadata.create_all)
    async with D.AsyncSessionLocal() as s_:
        s_.add_all([
            D.Usuario(email='equipe@teste.local', nome='Equipe', papel='usuario', acesso_financeiro=False),
            D.Usuario(email='fin@teste.local', nome='Financeiro', papel='usuario', acesso_financeiro=True),
            D.Usuario(email='admin@teste.local', nome='Admin', papel='admin', acesso_financeiro=True)])
        await s_.commit()

async def _crm():
    """Conversas de anuncio: duas da Dra. (area maternidade), uma sem origem (fora), uma do Dr. (bancario)."""
    from app.whatsapp import funis
    from app.whatsapp.models import Conversa, Mensagem
    async with D.AsyncSessionLocal() as s_:
        c1 = Conversa(numero_id=1, contato_telefone='5511900000001', contato_nome='Pessoa 1', produto='maternidade',
                      origem='Campanha A', etapa=funis.AGUARDANDO_EQUIPE)
        c2 = Conversa(numero_id=1, contato_telefone='5511900000002', contato_nome='Pessoa 2', produto='maternidade',
                      origem='Campanha A', etapa=funis.DESQUALIFICADO)
        c3 = Conversa(numero_id=1, contato_telefone='5511900000003', contato_nome='', produto='maternidade',
                      origem='', etapa=funis.AGUARDANDO_EQUIPE)
        c4 = Conversa(numero_id=1, contato_telefone='5511900000004', contato_nome='Pessoa 4', produto='bancario',
                      origem='Campanha B', etapa=funis.AGUARDANDO_EQUIPE)
        s_.add_all([c1, c2, c3, c4])
        await s_.flush()
        s_.add(Mensagem(conversa_id=c2.id, origem='nota', autor='sistema', tipo='texto',
                        conteudo='[DESQUALIFICADO] fora da area'))
        await s_.commit()

async def _ajustar_roteiro(cid, texto):
    async with D.AsyncSessionLocal() as s_:
        c = await s_.get(MO.MktConteudo, cid)
        c.roteiro = texto
        await s_.commit()

async def _contar(modelo):
    from sqlalchemy import select, func
    async with D.AsyncSessionLocal() as s_:
        return (await s_.execute(select(func.count()).select_from(modelo))).scalar()

asyncio.run(_preparar())
asyncio.run(_crm())
print('5b. CRM cruzado com o painel (sem Meta)')


async def _consultas():
    async with D.AsyncSessionLocal() as s_:
        painel_e = await S.painel(s_, 'elaine', 7)
        painel_d = await S.painel(s_, 'daniel', 7)
        qual = await S.leads(s_, 'elaine', 7, 'qualificados')
        desq = await S.leads(s_, 'elaine', 7, 'desqualificados')
        pela_origem = await S.leads(s_, 'elaine', 7, 'todos', 'campanha a')
        return painel_e, painel_d, qual, desq, pela_origem


pe, pd, qual, desq, pela_origem = asyncio.run(_consultas())
ok(pe['conta']['leads_crm'] == 2 and pe['conta']['qualificados'] == 1 and pe['conta']['desqualificados'] == 1,
   'painel da Dra. conta so as conversas de anuncio das areas dela')
ok(pe['conta']['gasto'] is None and pe['meta']['configurado'] is False,
   'sem Meta configurada: gasto aparece como sem dado, nunca zero')
ok(pd['conta']['leads_crm'] == 1, 'painel do Dr. so tem a area dele')
ok(len(qual) == 1 and qual[0]['nome'] == 'Pessoa 1' and qual[0]['telefone_final'] == '0001',
   'lista de qualificados abre so as qualificadas, com telefone reduzido')
ok(len(desq) == 1 and desq[0]['motivo'] == 'fora da area', 'desqualificado traz o motivo da nota')
ok(len(pela_origem) == 2, 'filtro por origem da lista bate com o numero do painel')
ok(any(c['nome'] == 'Campanha A' and c['leads_crm'] == 2 for c in pe['campanhas']),
   'campanha sem Meta aparece pela origem do CRM')

app = FastAPI()
app.include_router(router)


def cab(email, papel, nome):
    return {'Authorization': 'Bearer %s' % criar_token(email, papel, nome)}


EQ = cab('equipe@teste.local', 'usuario', 'Equipe')
FIN = cab('fin@teste.local', 'usuario', 'Financeiro')
ADM = cab('admin@teste.local', 'admin', 'Admin')
P = '/api/marketing-socios'

with TestClient(app) as c:
    st = c.get(P + '/painel?socio=elaine').status_code
    ok(st in (401, 403), 'painel sem login: recusado')
    ok(c.get(P + '/painel?socio=elaine', headers=EQ).status_code == 403, 'painel (dinheiro) para a equipe: 403')
    ok(c.get(P + '/painel/leads?socio=elaine', headers=EQ).status_code == 403, 'lista de leads com dinheiro: 403')
    ok(c.get(P + '/acoes', headers=EQ).status_code == 403, 'propostas de verba para a equipe: 403')

    corpo = {'socio': 'elaine', 'tipo': 'pausar', 'campanha_id': '111', 'campanha_nome': 'Campanha A',
             'justificativa': 'teste'}
    ok(c.post(P + '/acoes', json=corpo, headers=EQ).status_code == 403, 'equipe nao propoe pausa: 403')
    antes = asyncio.run(_contar(MO.MktAcao))
    r1 = c.post(P + '/acoes', json=corpo, headers=FIN)
    ok(r1.status_code == 200 and r1.json()['status'] == 'pendente', 'financeiro propoe: fica pendente, Meta intocada')
    acao_id = r1.json()['id'] if r1.status_code == 200 else 0
    ok(c.post(P + '/acoes', json=corpo, headers=FIN).status_code == 400, 'proposta igual pendente e recusada')
    ok(c.post('%s/acoes/%d/confirmar' % (P, acao_id), headers=FIN).status_code == 403,
       'financeiro sem admin nao confirma acao na Meta: 403')
    r2 = c.post('%s/acoes/%d/confirmar' % (P, acao_id), headers=ADM)
    ok(r2.status_code == 200 and r2.json()['status'] == 'falhou' and 'Nada foi alterado' in r2.json()['resultado'],
       'admin confirma sem credencial: falha honesta, nada alterado')
    ok(c.post('%s/acoes/%d/cancelar' % (P, acao_id), headers=FIN).status_code == 400,
       'acao ja decidida nao muda de estado')
    ok(asyncio.run(_contar(MO.MktAcao)) == antes + 1, 'so uma proposta gravada')

    conteudo = {'socio': 'elaine', 'titulo': 'Direitos no contrato', 'formato': 'carrossel', 'canal': 'instagram',
                'data_prevista': '2027-01-12', 'briefing': 'Tema informativo'}
    r3 = c.post(P + '/conteudos', json=conteudo, headers=EQ)
    ok(r3.status_code == 200 and r3.json()['status'] == 'rascunho', 'equipe cria rascunho de conteudo')
    cid = r3.json()['id']
    ok(c.post(P + '/conteudos', json=dict(conteudo, data_prevista='12/01/2027'), headers=EQ).status_code == 400,
       'data fora do formato AAAA-MM-DD e recusada')
    r4 = c.post('%s/conteudos/%d/roteiro' % (P, cid), json={'briefing': ''}, headers=EQ)
    ok(r4.status_code == 400 and 'IA indisponivel' in r4.json()['detail'],
       'sem IA: roteiro nao e inventado, aviso honesto')
    ok(c.post('%s/conteudos/%d/enviar-aprovacao' % (P, cid), headers=EQ).status_code == 400,
       'sem revisao: nao vai para aprovacao')

    asyncio.run(_ajustar_roteiro(cid, 'Sinais de que vale conversar com a equipe. Traga seus documentos.'))
    rv = c.post('%s/conteudos/%d/revisar' % (P, cid), headers=EQ)
    ok(rv.status_code == 200 and rv.json()['revisao_ok'] is True, 'revisao libera texto informativo')
    ok(c.post('%s/conteudos/%d/enviar-aprovacao' % (P, cid), headers=EQ).status_code == 200,
       'equipe manda para aprovacao')
    ok(c.post('%s/conteudos/%d/aprovar' % (P, cid), headers=EQ).status_code == 403, 'equipe nao aprova: 403')
    ok(c.post('%s/conteudos/%d/fila' % (P, cid), headers=ADM).status_code == 400,
       'nao entra na fila sem aprovacao')
    ra = c.post('%s/conteudos/%d/aprovar' % (P, cid), headers=ADM)
    ok(ra.status_code == 200 and ra.json()['status'] == 'aprovado', 'admin aprova depois da revisao')
    rf = c.post('%s/conteudos/%d/fila' % (P, cid), headers=ADM)
    ok(rf.status_code == 200 and rf.json()['status'] == 'aguardando_conta', 'entra na fila como aguardando conta')
    pid = rf.json()['id']
    ok(c.post('%s/fila/%d/publicar' % (P, pid), headers=EQ).status_code == 403, 'equipe nao publica: 403')
    rp = c.post('%s/fila/%d/publicar' % (P, pid), headers=ADM)
    ok(rp.status_code == 409 and 'nada foi publicado' in rp.json()['detail'].lower(),
       'publicar sem conta conectada: 409 dizendo que nada foi publicado')
    ok(c.post(P + '/fila/%d/metricas' % pid, json={'horario_publicacao': '25:00'}, headers=EQ).status_code == 400,
       'horario invalido nas metricas e recusado')
    ok(c.get(P + '/horarios?socio=elaine&canal=instagram', headers=EQ).json()['sem_dado'] is True,
       'horario sem publicacao medida: sem sugestao')
    ok(c.get(P + '/painel?socio=elaine&dias=7', headers=FIN).status_code == 200,
       'painel com financeiro responde mesmo sem Meta configurada')

# ---------------------------------------------------------------- 6. tecnicas, semana, qualidade e verba
print('6. tecnicas, qualidade e verba')
import io  # noqa: E402
import json  # noqa: E402
from datetime import date, datetime, timedelta  # noqa: E402

from PIL import Image  # noqa: E402

import instagram_integration as IG  # noqa: E402
from app import nucleos as N  # noqa: E402
from app.marketing import fila as F  # noqa: E402
from app.marketing import qualidade as Q  # noqa: E402
from app.marketing import tecnicas as T  # noqa: E402
from app.marketing import verba as V  # noqa: E402

ok(all(T.matriz(k) for k in N.NUCLEOS), 'toda area tem matriz de conteudo')
planos = [T.plano_da_semana(k, date(2027, 1, 11) + timedelta(weeks=w), 7, canal)
          for k in N.NUCLEOS for w in range(6) for canal in ('instagram', 'tiktok')]
ok(all(x['formato'] in T.TECNICAS[x['tecnica']][3] for p in planos for x in p), 'tecnica sempre combina com o formato')
ok(not any(oab.revisar(x['titulo'] + '. ' + x['briefing'])['ok'] is False for p in planos for x in p),
   'nenhum tema da matriz bate na trava de publicidade')
ok(T.segunda_da('2027-01-14') == date(2027, 1, 11), 'qualquer dia da semana vira a segunda-feira')
ok(any(p['gravidade'] == 'bloqueia' for p in Q.conferir('Prazo [CONFERIR]', '', 'video', 'instagram')), '[CONFERIR] bloqueia')
ok(any(p['gravidade'] == 'bloqueia' for p in Q.conferir('ok', 'a' * 2201, 'video', 'instagram')), 'legenda acima do limite bloqueia')
ok(any('segundos' in p['motivo'] for p in Q.conferir('Fala: ' + 'palavra ' * 200, '', 'video', 'tiktok')), 'fala longa demais avisa')
ok(V.escada(50, 100) == [60.0, 72.0, 86.4, 100], 'escada de verba sobe no maximo 20% por passo')
ok(V.motivo_para_recusar(50, 55) == '' and '20%' in V.motivo_para_recusar(50, 100), 'salto de verba e recusado')
ok('3 dias' in V.motivo_para_recusar(50, 55, 1), 'segundo ajuste antes de 3 dias e recusado')

# ---------------------------------------------------------------- 7. da semana ate a publicacao
print('7. semana, artes, midias e publicacao')
ROTEIRO = """Slide 1: Fez hora a mais e nao apareceu no holerite?
Isso acontece mais do que parece.
Slide 2: O que guardar
Mensagens, escala e fotos do ponto.
Slide 3: Ficou com duvida?
Salve este post e converse com a equipe."""
LEGENDA = 'O que guardar quando a hora a mais nao aparece no holerite. Conteudo informativo.'


def png(w=1080, h=1350):
    b = io.BytesIO()
    Image.new('RGB', (w, h), '#888888').save(b, 'PNG')
    return b.getvalue()


def limpar_env():
    for k in [k for k in os.environ if k.startswith('INSTAGRAM_')]:
        os.environ.pop(k)


limpar_env()
with TestClient(app) as c:
    sem = {'socio': 'elaine', 'area': 'trabalhista', 'inicio': '2027-01-13', 'quantidade': 5, 'canal': 'instagram'}
    r = c.post(P + '/semana', json=sem, headers=EQ)
    pecas = r.json()
    ok(r.status_code == 200 and [x['data_prevista'] for x in pecas] == ['2027-01-%d' % d for d in range(11, 16)],
       'semana nasce com uma peca por dia, a partir da segunda')
    ok(len({x['tecnica'] for x in pecas}) == 5 and len({x['briefing'] for x in pecas}) == 5, 'semana nao repete tecnica nem dor')
    ok(c.post(P + '/semana', json=sem, headers=EQ).status_code == 400, 'montar a mesma semana duas vezes e recusado')
    ok(c.post(P + '/semana', json=dict(sem, area='bancario'), headers=EQ).status_code == 400, 'area do outro socio e recusada')
    t = c.get(P + '/tecnicas?socio=elaine', headers=EQ).json()
    ok(len(t['tecnicas']) == 8 and {a['chave'] for a in t['areas']} == {'maternidade', 'previdenciario', 'trabalhista'},
       'tela de tecnicas traz as areas da Dra.')

    peca = next(x for x in pecas if x['formato'] == 'carrossel')
    U = '%s/conteudos/%d' % (P, peca['id'])
    ok(c.post(U + '/artes', headers=EQ).status_code == 400, 'sem roteiro nao ha arte')
    r = c.put(U, json={'roteiro': ROTEIRO, 'legenda': LEGENDA, 'hora': '18:30'}, headers=EQ)
    ok(r.status_code == 200 and r.json()['legenda'] == LEGENDA, 'equipe escreve roteiro, legenda e horario')
    ok(c.put(U, json={'hora': '27:00'}, headers=EQ).status_code == 400, 'horario invalido e recusado')
    r = c.post(U + '/artes', headers=EQ)
    ok(r.status_code == 200 and len(r.json()['midias']) == 3, 'artes: uma imagem por slide do roteiro')
    from app.marketing import midias as MD
    arqs = [MD.caminho(m.rsplit('/', 1)[1]) for m in r.json()['midias']]
    ok(all(a and Image.open(a).size == (1080, 1350) and Image.open(a).format == 'JPEG' for a in arqs), 'artes em JPEG 1080x1350')
    ok(c.post(U + '/midia', files={'arquivo': ('x.jpg', b'nao e imagem')}, headers=EQ).status_code == 400, 'arquivo falso e recusado')
    ok(c.post(U + '/midia', files={'arquivo': ('x.png', png(3000, 500))}, headers=EQ).status_code == 400, 'proporcao fora do Instagram e recusada')
    r = c.post(U + '/midia', files={'arquivo': ('x.png', png())}, headers=EQ)
    ok(r.status_code == 200 and len(r.json()['midias']) == 4 and r.json()['midias'][-1].endswith('.jpg'), 'PNG enviado vira JPEG e entra no fim')
    ok(MD.caminho('../../config/.env') is None, 'nome de midia nao sobe pasta')

    ok(c.post(U + '/revisar', headers=EQ).json()['revisao_ok'], 'peca pronta passa na revisao')
    c.post(U + '/enviar-aprovacao', headers=EQ)
    ok(c.post(U + '/aprovar', headers=ADM).json()['status'] == 'aprovado', 'socio aprova')
    ok(c.put(U, json={'legenda': 'outra'}, headers=EQ).status_code == 403, 'depois de aprovada, equipe nao muda a legenda: 403')
    ok(c.delete(U + '/midias', headers=EQ).status_code == 403, 'depois de aprovada, equipe nao troca midia: 403')
    ok(c.put(U, json={'roteiro': 'outro'}, headers=ADM).status_code == 400, 'roteiro aprovado nao muda nem pelo socio')
    ok(c.put(U, json={'legenda': 'Garantimos o resultado.'}, headers=ADM).status_code == 400, 'legenda proibida nao entra depois da aprovacao')
    item = c.post(U + '/fila', headers=ADM).json()['id']
    linha = [x for x in c.get(P + '/fila?socio=elaine', headers=EQ).json() if x['id'] == item][0]
    ok(linha['titulo'] == peca['titulo'] and linha['hora'] == '18:30', 'fila mostra titulo, data e horario')

    # Instagram falso: grava o que seria enviado, sem rede
    enviados = []

    def _api(metodo, caminho, token, **d):
        enviados.append((metodo, caminho, d))
        if caminho.endswith('/media') and metodo == 'GET':
            return {'data': []}
        if caminho.endswith('/insights'):
            return {'data': [{'name': n, 'values': [{'value': v}]} for n, v in (('reach', 900), ('likes', 40), ('saved', 12))]}
        return {'id': '777', 'status_code': 'FINISHED', 'permalink': 'https://www.instagram.com/p/teste/'}

    IG._api = _api
    os.environ.update(INSTAGRAM_TOKEN_ELAINE='falso', INSTAGRAM_ID_ELAINE='1')
    os.environ.pop('PUBLIC_BASE_URL', None)
    ok(c.post('%s/fila/%d/publicar' % (P, item), headers=ADM).status_code == 400 and not enviados, 'sem endereco https do sistema: nada sai')
    os.environ['PUBLIC_BASE_URL'] = 'https://sistema.exemplo.com.br'

    async def _agenda(quando):
        async with D.AsyncSessionLocal() as s_:
            return await S.agendados(s_, quando)

    data = datetime.strptime(peca['data_prevista'] + ' 18:30', '%Y-%m-%d %H:%M')
    ok(asyncio.run(_agenda(data - timedelta(minutes=1))) == [], 'antes do horario nada sai')
    ok(asyncio.run(_agenda(data + timedelta(minutes=5))) == [item], 'no horario, a peca entra na rodada')
    ok(asyncio.run(_agenda(data + timedelta(hours=3))) == [], 'com mais de 2 horas de atraso, nao sai sozinha')

    async def _publicar():
        async with D.AsyncSessionLocal() as s_:
            um = await S.reservar_publicacao(s_, item)
        try:
            async with D.AsyncSessionLocal() as s_:
                await S.reservar_publicacao(s_, item)
            duas = True
        except ValueError:
            duas = False
        return um['status'], duas, await S.executar_publicacao(item)

    st, duas, fim_pub = asyncio.run(_publicar())
    ok(st == 'publicando' and duas is False, 'duas rodadas ao mesmo tempo: so uma publica')
    ok(fim_pub['status'] == 'publicado' and fim_pub['permalink'].startswith('https://www.instagram.com'), 'publicado com o link real')
    fotos = [d for m, k, d in enviados if m == 'POST' and d.get('is_carousel_item')]
    ok(len(fotos) == 4 and all(d['image_url'].startswith('https://sistema.exemplo.com.br/media/marketing/') for d in fotos),
       'carrossel leva as 4 imagens por link https')
    ok(sum(1 for m, k, d in enviados if k.endswith('media_publish')) == 1, 'uma unica publicacao')
    ok(c.post('%s/fila/%d/publicar' % (P, item), headers=ADM).status_code == 400, 'publicar de novo e recusado')
    ok(c.put(U, json={'legenda': 'x'}, headers=ADM).status_code == 400, 'peca no ar nao muda aqui')

    async def _met():
        async with D.AsyncSessionLocal() as s_:
            return await S.atualizar_metricas(s_)

    ok(asyncio.run(_met()) == (1, 0), 'numeros lidos do Instagram')
    ok([x for x in c.get(P + '/fila?socio=elaine', headers=EQ).json() if x['id'] == item][0]['alcance'] == 900, 'alcance aparece na fila')

    def _cai(*a, **k):
        raise IG.ErroInstagram('fora do ar')

    IG._api = _cai
    ok(F.publicar('instagram', 'elaine', 'estatico', ['a.jpg'], 'x')['status'] == 'falhou', 'Instagram fora do ar vira falhou, nunca publicado')
    ok(F.publicar('tiktok', 'elaine', 'video', ['a.mp4'], 'x')['status'] == 'aguardando_conta', 'TikTok sem conector fica aguardando')
    limpar_env()
    ok(c.get(P + '/anuncios?socio=elaine', headers=EQ).status_code == 403, 'anuncios (dinheiro) para a equipe: 403')
    ok(c.get(P + '/anuncios?socio=elaine', headers=FIN).status_code == 200, 'anuncios abre sem Meta, com o aviso')
    f = c.get(P + '/fechamento?socio=elaine', headers=FIN).json()
    ok(f['aviso'] and any('900 pessoas' in x for x in f['repetir']), 'fechamento da semana usa o alcance real e avisa o que falta')

# ---------------------------------------------------------------- 8. verba confirmada so dentro da regua
print('8. verba na Meta')
real_sit, real_orc = M.situacao_verba, M.orcamento_socio
mudou = []
M.orcamento_socio = lambda s_, cid, v: mudou.append(v) or True


async def _verba(atual, aprendendo, novo, camp_id):
    M.situacao_verba = lambda s_, cid: (atual, aprendendo)
    async with D.AsyncSessionLocal() as s_:
        a = await S.propor_acao(s_, 'elaine', 'orcamento', camp_id, 'C', novo, 50.0, '', 'fin')
        return (await S.confirmar_acao(s_, a.id, 'admin')).status


ok(asyncio.run(_verba(50.0, True, 55.0, 'v1')) == 'falhou' and not mudou, 'campanha em aprendizado nao muda de verba')
ok(asyncio.run(_verba(20.0, False, 55.0, 'v2')) == 'falhou' and not mudou, 'proposta velha: confere com a verba real e recusa')
ok(asyncio.run(_verba(50.0, False, 55.0, 'v3')) == 'confirmada' and mudou == [55.0], 'dentro da regua: aplica')
M.situacao_verba, M.orcamento_socio = real_sit, real_orc

# ---------------------------------------------------------------- 9. retorno para a Meta
print('9. retorno de qualificados para a Meta')
import retorno_meta_socios as RM  # noqa: E402


class _Resp:
    def __init__(self, st_, corpo):
        self.status_code, self._c = st_, corpo

    def json(self):
        return self._c


os.environ.update(META_ADS_TOKEN_ELAINE='falso', META_DATASET_ID_ELAINE='1', META_PAGE_ID_ELAINE='2')
pedido = []


def _resposta(st_, corpo):
    RM.requests.post = lambda url, **k: pedido.append((url, k)) or _Resp(st_, corpo)


real_post = RM.requests.post
_resposta(200, {'events_received': 1})
ok(RM.enviar('elaine', 'QualifiedLead', 1, 'clid')[0] == 'enviado', 'evento aceito')
_resposta(400, {'error': {'code': 190, 'message': 'token'}})
ok(RM.enviar('elaine', 'QualifiedLead', 1, 'clid')[0] == 'conta', 'token vencido para a rodada e nao marca')
_resposta(400, {'error': {'code': 100, 'is_transient': False, 'message': 'clid'}})
ok(RM.enviar('elaine', 'QualifiedLead', 1, 'clid')[0] == 'recusado', 'recusa de um evento nao trava os outros')
ok(not any(t_ in json.dumps(k.get('json') or k.get('data') or {}) for _, k in pedido for t_ in ('55119', 'Pessoa')),
   'nome e telefone nao vao para a Meta')
RM.requests.post = real_post

# ---------------------------------------------------------------- 10. tela e novela
print('10. tela e novela')
nov = RAIZ / 'MARKETING' / 'NOVELA'
import sys  # noqa: E402
p = subprocess.run([sys.executable, '-X', 'utf8', str(nov / 'novela.py'), 'validar', 'exemplo_ponto'], capture_output=True,
                   text=True, encoding='utf-8', timeout=120)
saida = json.loads(p.stdout) if p.stdout.startswith('{') else {'problemas': [p.stderr]}
ok(p.returncode == 1 and len(saida['problemas']) == 1 and 'copy_validada' in saida['problemas'][0],
   'novela: o exemplo so falta a conferencia juridica')
js = RAIZ / 'SISTEMA' / 'frontend' / 'dist' / 'marketing-socios.js'
if shutil.which('node') and js.exists():
    p = subprocess.run(['node', '--check', str(js)], capture_output=True, text=True, timeout=30)
    ok(p.returncode == 0, 'marketing-socios.js passa no node --check')
else:
    ok(False, 'node ou marketing-socios.js ausente')

fim()
