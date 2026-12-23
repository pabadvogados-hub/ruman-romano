# -*- coding: utf-8 -*-
"""Teste offline do financeiro por sócio (ESCOPO D4). Sem rede: o Asaas é substituído por um falso que
anota por qual conta (token) cada chamada passou.

    "C:/Users/Admin/AppData/Local/Temp/claude/s/738391676340/scratchpad/venv/Scripts/python" -X utf8 testes/teste_fin_socios.py
"""
import asyncio
import os
from datetime import date, timedelta

from _apoio import ok, fim, PASTA, RAIZ

# tokens de MENTIRA: só para o código achar que a conta está conectada
os.environ['ASAAS_API_TOKEN_ELAINE'] = 'token-falso-elaine'
os.environ['ASAAS_API_TOKEN_DANIEL'] = 'token-falso-daniel'
os.environ.pop('ASAAS_API_TOKEN', None)
os.environ.pop('ZAPSIGN_API_TOKEN', None)

from sqlalchemy import select                                         # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine   # noqa: E402

from app.database import Base                                         # noqa: E402
from app.fin_socios_motor import contas as C, regua as R, modelos as M, servico as S   # noqa: E402
from app.juridico import equipe as EQ                                 # noqa: E402

HOJE = date(2026, 12, 23)
CHAMADAS = []        # (funcao, socio) de cada conversa com o Asaas falso
COBRANCAS = {}       # payment_id -> dict do Asaas (status atual)


class AsaasFalso:
    def listar_cobrancas(self, status=None, due_date_ge=None, due_date_le=None, socio=None, **_):
        CHAMADAS.append(('listar', socio))
        return [c for c in COBRANCAS.values() if c['_conta'] == socio and c['status'] == status]


class CobrancaFalsa:
    def obter_cobranca(self, payment_id, socio=None):
        CHAMADAS.append(('obter', socio))
        c = COBRANCAS.get(payment_id)
        return dict(c) if c and c['_conta'] == socio else None

    def garantir_cliente(self, nome, cpf, executar=False, socio=None):
        CHAMADAS.append(('cliente', socio))
        return {'id': 'cus_' + socio}, True, []

    def criar_cobranca(self, customer_id, valor, vencimento, descricao, ext, executar=False, socio=None):
        CHAMADAS.append(('criar', socio))
        return {'id': 'pay_' + ext, 'customer': customer_id}, False, []


def _falso():
    return AsaasFalso(), CobrancaFalsa()


S._asaas = _falso          # o único ponto de contato com as integrações


def cobranca(pid, conta, dias, status='PENDING', cliente='cus_x', deleted=False):
    venc = (HOJE + timedelta(days=dias)).isoformat()
    return {'id': pid, 'customer': cliente, 'customerName': 'Cliente %s' % pid, 'dueDate': venc,
            'value': 1500.0, 'status': status, '_conta': conta, 'deleted': deleted}


async def main():
    motor = create_async_engine('sqlite+aiosqlite:///%s/motor_fin.db' % PASTA)
    async with motor.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    Sessao = async_sessionmaker(motor, expire_on_commit=False)

    print('\n1) Conta da área (nucleos.socio_da_area)')
    ok(C.conta_da_area('bancario') == 'daniel' and C.conta_da_area('alvara') == 'daniel',
       'bancário e alvará saem da conta do Dr. Daniel')
    ok(C.conta_da_area('previdenciario') == 'elaine' and C.conta_da_area('trabalhista') == 'elaine',
       'previdenciário e trabalhista saem da conta da Dra. Elaine')
    try:
        C.conta_da_area('area_inventada')
        ok(False, 'área desconhecida recusada')
    except ValueError:
        ok(True, 'área desconhecida recusada (nunca cai numa conta padrão)')
    ok(C.conectado('elaine') and C.conectado('daniel'), 'as duas contas aparecem conectadas com token')
    os.environ.pop('ASAAS_API_TOKEN_DANIEL')
    ok(not C.conectado('daniel') and C.estado_das_contas()['daniel']['conectado'] is False,
       'sem token: conta aparece como não conectada')
    os.environ['ASAAS_API_TOKEN_DANIEL'] = 'token-falso-daniel'

    print('\n2) Régua: etapa do dia e lista de avisos')
    ok([R.etapa_do_dia(HOJE + timedelta(days=d), HOJE) for d in (3, 0, -1, -5, -10, -2, 1)]
       == ['antes', 'no_dia', 'atraso_1', 'atraso_5', 'atraso_10', None, None],
       'antes (3 dias), no dia, atraso 1, 5 e 10; fora dessas datas não há aviso')
    COBRANCAS.clear()
    COBRANCAS.update({
        'p_ok': cobranca('p_ok', 'elaine', 3),
        'p_pago': cobranca('p_pago', 'elaine', 0, status='RECEIVED'),
        'p_nao': cobranca('p_nao', 'elaine', 0, cliente='cus_lista'),
        'p_apagada': cobranca('p_apagada', 'elaine', 0, deleted=True),
    })
    dados = [dict(c) for c in COBRANCAS.values()]
    for d in dados:
        d.pop('_conta', None)
    plano = R.planejar(dados, HOJE, nao_cobrar=['cus_lista'],
                       status_agora=lambda pid: dict(COBRANCAS[pid]))
    ok([i['payment_id'] for i in plano['itens']] == ['p_ok'], 'só a cobrança aberta e fora da lista entra')
    motivos = {g['payment_id']: g['motivo'] for g in plano['ignorados']}
    ok(motivos.get('p_pago') == 'pago_na_hora', 'quem já pagou some (status conferido na hora)')
    ok(motivos.get('p_nao') == 'nao_cobrar', 'cliente da lista de não cobrar nunca entra')
    sem_status = R.planejar(dados[:1], HOJE, status_agora=lambda pid: None)
    ok(sem_status['itens'] == [] and sem_status['ignorados'][0]['motivo'] == 'status não consultado',
       'sem conseguir consultar o status, não há aviso')

    print('\n3) Régua no banco: gerar, idempotência, aprovar com conferência, recusar')
    async with Sessao() as db:
        COBRANCAS.clear()
        COBRANCAS['p_b1'] = cobranca('p_b1', 'daniel', 3, cliente='cus_b1')
        COBRANCAS['p_b2'] = cobranca('p_b2', 'daniel', -5, status='OVERDUE', cliente='cus_b2')
        COBRANCAS['p_b3'] = cobranca('p_b3', 'daniel', 0, cliente='cus_b3')
        CHAMADAS.clear()
        r1 = await S.gerar_lote(db, 'daniel', HOJE)
        ok(r1['novos'] == 3, 'gera os três avisos da conta do Dr. Daniel')
        ok(all(s == 'daniel' for _, s in CHAMADAS), 'todas as consultas do lote foram na conta do Dr. Daniel')
        r2 = await S.gerar_lote(db, 'daniel', HOJE)
        ok(r2['novos'] == 0, 'gerar de novo não duplica aviso (chave única)')
        itens = await S.listar_regua(db, 'daniel')
        ids = [i['id'] for i in itens]
        COBRANCAS['p_b1']['status'] = 'RECEIVED'       # pagou depois de o aviso ser montado
        res = await S.decidir_itens(db, 'daniel', ids, 'aprovar', 'Dr. Daniel')
        ok(res['pagos_na_hora'] == 1 and res['aprovados'] == 2, 'ao aprovar, quem pagou depois sai, os outros são aprovados')
        ok(await S.decidir_itens(db, 'elaine', ids, 'aprovar', 'Dra. Elaine') == {
            'aprovados': 0, 'pagos_na_hora': 0, 'sem_consulta': 0, 'recusados': 0},
           'a Dra. Elaine não aprova aviso da conta do Dr. Daniel')
        pend = await S.listar_regua(db, 'daniel', status='pendente')
        ok(pend == [], 'nenhum aviso sobrou pendente')

    print('\n4) Rascunho de cobrança: nasce rascunho, aprovação, emissão na conta da área')
    async with Sessao() as db:
        CHAMADAS.clear()
        dados_r = {'cliente_nome': 'Cliente Fictício', 'cpf_cnpj': '123.456.789-09', 'valor': 2500,
                   'vencimento': '2027-01-15', 'descricao': 'Honorários de teste'}
        rasc, criado = await S.abrir_rascunho(db, 'previdenciario', dados_r)
        ok(criado and rasc.status == 'rascunho' and rasc.socio == 'elaine', 'rascunho da área previdenciária é da Dra. Elaine')
        ok(CHAMADAS == [], 'criar rascunho não fala com o Asaas')
        rasc2, criado2 = await S.abrir_rascunho(db, 'previdenciario', dados_r)
        ok(not criado2 and rasc2.id == rasc.id, 'mesmo pedido duas vezes = mesmo rascunho')
        try:
            await S.emitir_rascunho(db, 'elaine', rasc.id)
            ok(False, 'não emite sem aprovação')
        except ValueError:
            ok(True, 'não emite sem aprovação humana')
        ok(not CHAMADAS or all(s != 'elaine' or f != 'criar' for f, s in CHAMADAS), 'nada criado antes da aprovação')
        await S.aprovar_rascunho(db, 'elaine', rasc.id, 'Dra. Elaine')
        CHAMADAS.clear()
        emitido = await S.emitir_rascunho(db, 'elaine', rasc.id, 'Dra. Elaine')
        ok(emitido.status == 'emitido' and emitido.payment_id == 'pay_fin-socios-rascunho-%d' % rasc.id,
           'emitida com referência idempotente')
        ok(('criar', 'elaine') in CHAMADAS and all(s == 'elaine' for _, s in CHAMADAS),
           'cobrança criada só na conta da Dra. Elaine')
        CHAMADAS.clear()
        de_novo = await S.emitir_rascunho(db, 'elaine', rasc.id, 'Dra. Elaine')
        ok(de_novo.status == 'emitido' and CHAMADAS == [], 'emitir de novo não cria segunda cobrança')
        try:
            await S.emitir_rascunho(db, 'daniel', rasc.id)
            ok(False, 'o Dr. Daniel não enxerga rascunho da Dra. Elaine')
        except LookupError:
            ok(True, 'o Dr. Daniel não enxerga nem emite rascunho da Dra. Elaine')

    print('\n5) Não cobrar: por conta do sócio, sem duplicar')
    async with Sessao() as db:
        _, criado = await S.incluir_nao_cobrar(db, 'daniel', 'cus_b9', 'Cliente Fictício', 'acordo')
        _, criado_de_novo = await S.incluir_nao_cobrar(db, 'daniel', 'cus_b9', 'Cliente Fictício', 'acordo')
        ok(criado and not criado_de_novo, 'incluir duas vezes não duplica')
        ok(await S.listar_nao_cobrar(db, 'elaine') == [], 'a lista de não cobrar é separada por sócio')

    print('\n6) Resumo: sem conexão não mostra número')
    os.environ.pop('ASAAS_API_TOKEN_ELAINE')
    os.environ.pop('ASAAS_API_TOKEN_DANIEL')
    r = await S.resumo(HOJE)
    ok(r['socios']['elaine'] == {'conectado': False} and r['somado'] is None,
       'nenhuma conta conectada: sem número e sem total somado')
    os.environ['ASAAS_API_TOKEN_ELAINE'] = 'token-falso-elaine'
    os.environ['ASAAS_API_TOKEN_DANIEL'] = 'token-falso-daniel'
    COBRANCAS.clear()
    COBRANCAS['v1'] = cobranca('v1', 'elaine', -3, status='OVERDUE')
    COBRANCAS['v2'] = cobranca('v2', 'daniel', 2, status='PENDING')
    r = await S.resumo(HOJE)
    ok(r['socios']['elaine']['vencidas']['quantidade'] == 1 and r['socios']['daniel']['a_vencer_7_dias']['quantidade'] == 1,
       'cada sócio vê a sua conta')
    ok(r['somado']['vencidas']['quantidade'] == 1 and r['somado']['a_vencer_7_dias']['quantidade'] == 1,
       'o total soma as duas contas')

    print('\n7) Permissão: só os dois sócios (juridico/equipe.json)')
    ok(EQ.PESSOAS['elaine']['id'] == 1 and EQ.PESSOAS['daniel']['id'] == 2, 'ids dos sócios vêm da equipe.json')
    ok(C.socio_do_usuario(1) == 'elaine' and C.socio_do_usuario(2) == 'daniel' and C.socio_do_usuario(77) == '',
       'só os ids dos dois sócios viram sócio')

    await motor.dispose()


asyncio.run(main())

print('\n8) Rotas HTTP (login, financeiro e sócio)')
from fastapi.testclient import TestClient                    # noqa: E402
from app.security import criar_token                        # noqa: E402
import sqlite3                                              # noqa: E402
from datetime import datetime                               # noqa: E402
import app.main_vps as APP                                  # noqa: E402

with TestClient(APP.app) as cli:
    # usuários entram direto no SQLite (o loop do TestClient é outro; não misturar conexões)
    banco = sqlite3.connect(os.path.join(PASTA, 't.db'))
    for uid, email, nome, papel, fin in [
        (1, 'elaine@teste.local', 'Dra. Elaine Teste', 'usuario', 1),
        (2, 'daniel@teste.local', 'Dr. Daniel Teste', 'usuario', 1),
        (50, 'admin@teste.local', 'Admin Teste', 'admin', 1),        # admin com financeiro, mas não é sócio
        (51, 'equipe@teste.local', 'Equipe Teste', 'usuario', 0),    # sem acesso financeiro
    ]:
        banco.execute('INSERT OR IGNORE INTO usuarios (id, email, nome, senha_hash, papel, acesso_financeiro, '
                      'pode_trocar_board, ativo, criado_em) VALUES (?,?,?,?,?,?,0,1,?)',
                      (uid, email, nome, '', papel, fin, datetime.now().isoformat()))
    banco.commit()
    banco.close()

    def cab(uid, email, nome, papel='usuario'):
        return {'Authorization': 'Bearer ' + criar_token(email, papel, nome)}

    ELA = cab(1, 'elaine@teste.local', 'Dra. Elaine Teste')
    DAN = cab(2, 'daniel@teste.local', 'Dr. Daniel Teste')
    ADM = cab(50, 'admin@teste.local', 'Admin Teste', 'admin')
    EQP = cab(51, 'equipe@teste.local', 'Equipe Teste')

    ok(cli.get('/api/fin-socios/eu').status_code == 401, 'sem login: 401')
    ok(cli.get('/api/fin-socios/eu', headers=EQP).status_code == 403, 'equipe sem acesso financeiro: 403')
    ok(cli.get('/api/fin-socios/eu', headers=ADM).status_code == 403, 'admin que não é sócio: 403')
    r = cli.get('/api/fin-socios/eu', headers=ELA)
    ok(r.status_code == 200 and r.json()['socio'] == 'elaine', 'a Dra. Elaine entra')
    ok('token-falso' not in r.text, 'a tela de contas nunca devolve o token')
    ok(cli.post('/api/fin-socios/rascunhos', headers=ELA, json={
        'area': 'bancario', 'cliente_nome': 'X', 'cpf_cnpj': '1', 'valor': 10, 'vencimento': '2027-01-10'
    }).status_code == 403, 'Dra. Elaine não cria rascunho na área do Dr. Daniel')
    corpo = {'area': 'previdenciario', 'cliente_nome': 'Cliente Fictício Rota', 'cpf_cnpj': '987.654.321-00',
             'valor': 900, 'vencimento': '2027-02-01', 'descricao': 'Teste de rota'}
    r = cli.post('/api/fin-socios/rascunhos', headers=ELA, json=corpo)
    ok(r.status_code == 200 and r.json()['criado'] is True, 'rascunho criado pela sócia da área')
    rid = r.json()['id']
    ok(cli.post('/api/fin-socios/rascunhos', headers=ELA, json=corpo).json()['criado'] is False,
       'o mesmo rascunho duas vezes não duplica (idempotente)')
    ok(cli.post('/api/fin-socios/rascunhos/%d/emitir' % rid, headers=ELA).status_code == 422,
       'emitir sem aprovação: recusado')
    ok(cli.post('/api/fin-socios/rascunhos/%d/aprovar' % rid, headers=DAN).status_code == 404,
       'o Dr. Daniel não aprova rascunho da Dra. Elaine')
    ok(cli.post('/api/fin-socios/rascunhos/%d/emitir' % rid, headers=ADM).status_code == 403,
       'admin sem ser sócio não emite cobrança')
    ok(cli.post('/api/fin-socios/nao-cobrar', headers=DAN, json={'customer_id': 'cus_rota', 'nome': 'Y'}).status_code == 200,
       'Dr. Daniel inclui na lista de não cobrar da conta dele')
    lista_ela = cli.get('/api/fin-socios/nao-cobrar', headers=ELA).json()['itens']
    ok(all(i['customer_id'] != 'cus_rota' for i in lista_ela), 'a lista do Dr. Daniel não aparece para a Dra. Elaine')
    ok(cli.post('/api/fin-socios/regua/decidir', headers=EQP, json={'ids': [1], 'acao': 'aprovar'}).status_code == 403,
       'equipe não aprova aviso da régua')
    ok(cli.get('/api/fin-socios/lista?situacao=vencidas', headers=DAN).status_code == 200,
       'lista do resumo para sócio logado responde')

fim()
