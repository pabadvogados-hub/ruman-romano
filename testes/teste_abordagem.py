# -*- coding: utf-8 -*-
"""Teste offline do primeiro contato do radar (B2). Relógio e envio são falsos: nada sai para ninguém.
Cada trava é testada sozinha: com as outras abertas, a que falta ainda impede o envio."""
import asyncio
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _apoio import ok, fim  # noqa: E402  (define o banco temporario antes do app)

from sqlalchemy import text  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import database as D  # noqa: E402
from app.abordagem import bloqueio as B  # noqa: E402
from app.abordagem import regras as R  # noqa: E402
from app.abordagem import servico as S  # noqa: E402
from app.abordagem import mensagens as M  # noqa: E402
from app.abordagem.modelos import AbordagemControle, AbordagemContato  # noqa: E402
from app.whatsapp.models import NumeroWhatsapp  # noqa: E402
from app.routers import abordagem as ROTAS  # noqa: E402
from app.security import criar_token  # noqa: E402

SEG = datetime(2027, 1, 11, 10, 0)     # segunda-feira, 10h, dentro da janela
LOTE_OK = SimpleNamespace(status='aprovado', aprovado_por='admin@teste.local')


def ajustar_env(on=None, numero=None, teto=None):
    for nome, valor in (('ABORDAGEM_ON', on), ('ABORDAGEM_NUMERO_ID', numero), ('ABORDAGEM_TETO_DIA', teto)):
        if valor is None:
            os.environ.pop(nome, None)
        else:
            os.environ[nome] = str(valor)


class EnvioFalso:
    def __init__(self, resultado=(True, 'id-1')):
        self.chamadas, self.resultado = [], resultado

    def __call__(self, numero, telefone, texto):
        self.chamadas.append(telefone)
        return self.resultado


async def preparar():
    tabelas = [t for n, t in D.Base.metadata.tables.items() if n.startswith('abordagem_') or n in ('wa_numeros', 'usuarios')]
    async with D.engine.begin() as conn:
        await conn.run_sync(D.Base.metadata.create_all, tables=tabelas)
        await conn.execute(text('CREATE TABLE IF NOT EXISTS radar_processos (id INTEGER PRIMARY KEY, status TEXT)'))
    async with D.AsyncSessionLocal() as db:
        for pid in range(1, 16):
            await db.execute(text('INSERT OR REPLACE INTO radar_processos (id, status) VALUES (:i, :s)'),
                             {'i': pid, 's': 'aprovado_abordagem' if pid != 9 else 'em_analise'})
        db.add(NumeroWhatsapp(id=1, nome='Abordagem', telefone='', papel='abordagem', atende_ia=False, ativo=True))
        db.add(NumeroWhatsapp(id=2, nome='Comercial', telefone='', papel='comercial', atende_ia=True, ativo=True))
        db.add(D.Usuario(email='comum@teste.local', nome='Comum', papel='usuario', ativo=True))
        db.add(D.Usuario(email='admin@teste.local', nome='Admin Teste', papel='admin', ativo=True))
        await db.commit()


async def rodar_ate_o_fim(db, t, env, limite=10):
    """Roda no horário t, avança para depois da pausa (ou da próxima mensagem) e repete."""
    resultados = []
    for _ in range(limite):
        r = await S.rodar_ciclo(db, t, env)
        resultados.append(r)
        if r['acao'] in ('parado', 'bloqueado'):
            break
        c = await db.get(AbordagemControle, 1)
        t = (c.proximo_em + timedelta(seconds=1)) if (c and c.proximo_em and c.proximo_em > t) else t + timedelta(seconds=1)
    return resultados, t


async def cenarios():
    print('Travas (cada uma sozinha barra)')
    ajustar_env(on=None)
    ok(R.travas(SEG, LOTE_OK) == 'ABORDAGEM_ON desligado', 'sem ABORDAGEM_ON nada sai, mesmo com lote aprovado')
    ajustar_env(on=1)
    ok(R.travas(datetime(2027, 1, 10, 10, 0), LOTE_OK) == 'antes de 11/01/2027', 'um dia antes de 11/01/2027 nao sai')
    ok(R.travas(datetime(2026, 12, 23, 10, 0), LOTE_OK) != '', 'hoje (2026) nao sai')
    ok(R.travas(SEG, None) == 'sem lote aprovado por admin', 'sem lote nao sai')
    ok(R.travas(SEG, SimpleNamespace(status='montado', aprovado_por='')) != '', 'lote montado (nao aprovado) nao sai')
    ok(R.travas(SEG, SimpleNamespace(status='aprovado', aprovado_por='')) != '', 'aprovado sem admin nao sai')
    ok(R.travas(SEG, LOTE_OK) == '', 'com as tres travas abertas, libera')
    ajustar_env(on='0')
    ok(R.travas(SEG, LOTE_OK) != '', 'ABORDAGEM_ON=0 continua desligado')
    ajustar_env(on=None)

    print('Janela 9h30 a 17h, dia util, horario de Brasilia')
    ok(not R.dentro_da_janela(datetime(2027, 1, 11, 9, 29)), '9h29 fora')
    ok(R.dentro_da_janela(datetime(2027, 1, 11, 9, 30)), '9h30 dentro')
    ok(R.dentro_da_janela(datetime(2027, 1, 11, 16, 59)), '16h59 dentro')
    ok(not R.dentro_da_janela(datetime(2027, 1, 11, 17, 0)), '17h fora')
    ok(not R.dentro_da_janela(datetime(2027, 1, 16, 10, 0)), 'sabado fora')
    ok(not R.dentro_da_janela(datetime(2027, 1, 17, 10, 0)), 'domingo fora')
    ok(not R.dentro_da_janela(datetime(2027, 4, 21, 10, 0)), 'feriado fixo (21/04) fora')

    print('Pedido de saida e texto')
    for t in ('Sair', 'pare', 'Não quero mais', 'quero sair da lista', 'NAO ME MANDE MAIS', 'me tire daí'):
        ok(B.e_pedido_de_saida(t), 'pedido de saida reconhecido: %s' % t)
    for t in ('Oi, tudo bem?', 'Quero saber do processo', 'Sim, pode falar'):
        ok(not B.e_pedido_de_saida(t), 'mensagem normal nao bloqueia: %s' % t)
    txt = M.texto_primeiro_contato('Maria da Silva', 'processo_publico')
    ok('SAIR' in txt and 'consulta a processo público' in txt and 'Daniel' in txt and 'promessa' in txt,
       'texto diz quem e, de onde veio o dado e como sair')
    ok(all(ord(c) < 0x2000 for c in txt) and '\u2014' not in txt and '\u2013' not in txt, 'texto sem emoji nem travessao')

    for t in open(os.path.join(os.path.dirname(__file__), 'frases_saida.txt'), encoding='utf-8').read().splitlines():
        ok(B.e_pedido_de_saida(t), 'pedido de saida reconhecido: %s' % t)
    ok(B.telefone_valido('551187654321') == B.telefone_valido('5511987654321') != '', 'celular com e sem o 9 e o mesmo numero')
    ok(not R.dentro_da_janela(datetime(2027, 3, 26, 10, 0)), 'Sexta-feira Santa fora')
    ok(not R.dentro_da_janela(datetime(2027, 5, 27, 10, 0)), 'Corpus Christi fora')
    ok(not R.dentro_da_janela(datetime(2027, 2, 9, 10, 0)), 'Carnaval fora')

    print('Teto de saidas por lote')
    ok(not R.excesso_de_saidas(19, 5), 'amostra menor que 20 nao para o lote')
    ok(not R.excesso_de_saidas(100, 3), '3% nao para')
    ok(R.excesso_de_saidas(100, 4), '4% para o lote')

    print('Fila e disparo (banco temporario)')
    async with D.AsyncSessionLocal() as db:
        agora = SEG
        for i in range(1, 9):
            await S.informar_contato(db, i, '5511900000%03d' % i, 'Pessoa ' + 'ABCDEFGH'[i - 1],
                                     'processo_publico', 'comum@teste.local', agora)
        for args, motivo in (((9, '5511900000909', 'X', 'processo_publico'), 'processo fora do aprovado'),
                             ((1, '5511900000001', 'X', 'processo_publico'), 'telefone repetido'),
                             ((10, '119', 'X', 'processo_publico'), 'telefone sem DDI'),
                             ((10, '5511900000010', 'X', 'Garantimos 100% de exito'), 'origem fora da lista'),
                             ((10, '5511900000010', 'Ganhe R$ 5.000', 'processo_publico'), 'nome com preco')):
            try:
                await S.informar_contato(db, args[0], args[1], args[2], args[3], 'x', agora)
                ok(False, 'deveria recusar: ' + motivo)
            except ValueError:
                ok(True, 'recusa: ' + motivo)

        c_ids = [c.id for c in (await db.execute(text('SELECT id FROM abordagem_contatos ORDER BY id'))).all()]
        lote1 = await S.montar_lote(db, c_ids[:6], 'comum@teste.local', agora)
        ok(lote1.status == 'montado', 'lote montado, ainda nao aprovado')

        ajustar_env(on=None, numero=1)
        env = EnvioFalso()
        r = await S.rodar_ciclo(db, SEG, env)
        ok(r['acao'] == 'bloqueado' and env.chamadas == [], 'trava 1 (ON desligado): nada sai')

        ajustar_env(on=1, numero=1)
        r = await S.rodar_ciclo(db, datetime(2027, 1, 10, 10, 0), env)
        ok(r['acao'] == 'bloqueado' and env.chamadas == [], 'trava 2 (antes de 11/01/2027): nada sai')
        r = await S.rodar_ciclo(db, SEG, env)
        ok(r['acao'] == 'bloqueado' and env.chamadas == [], 'trava 3 (lote so montado): nada sai')

        await S.aprovar_lote(db, lote1.id, 'admin@teste.local', agora)
        r = await S.rodar_ciclo(db, datetime(2027, 1, 16, 10, 0), env)
        ok(r['acao'] == 'espera' and env.chamadas == [], 'sabado: espera, nada sai')
        r = await S.rodar_ciclo(db, datetime(2027, 1, 11, 9, 0), env)
        ok(r['acao'] == 'espera' and env.chamadas == [], 'antes das 9h30: espera')

        r = await S.rodar_ciclo(db, SEG, env)
        ok(r['acao'] == 'enviado' and env.chamadas == ['5511900000001'], 'primeira mensagem sai no horario certo')
        r = await S.rodar_ciclo(db, SEG, env)
        ok(r['acao'] == 'espera' and len(env.chamadas) == 1, 'mesmo minuto: espera a pausa entre mensagens')

        t = SEG + timedelta(minutes=1)
        resultados, t = await rodar_ate_o_fim(db, t, env, limite=20)
        enviados = [x for x in resultados if x['acao'] == 'enviado']
        ok(len(env.chamadas) == 6 and len(set(env.chamadas)) == 6,
           'lote de 6: cada pessoa recebe uma mensagem e so uma (%d envios)' % len(env.chamadas))
        # o primeiro envio saiu antes do laco: 5 aqui + 1 la em cima
        ok(any(x['acao'] == 'lote_encerrado' for x in resultados) and len(enviados) == 5, 'lote encerra depois dos 6')
        c = await db.get(AbordagemControle, 1)
        ok(c.indice_bloco >= 1, 'pausa de bloco foi aplicada (blocos de 5 e pausa de 10 min)')
        r = await S.rodar_ciclo(db, t, EnvioFalso())
        ok(r['acao'] == 'lote_encerrado' or r['acao'] == 'bloqueado', 'depois do lote, nada mais sai')

        print('Teto diario')
        ajustar_env(on=1, numero=1, teto=2)
        lote2 = await S.montar_lote(db, c_ids[6:8], 'comum@teste.local', agora)
        await S.aprovar_lote(db, lote2.id, 'admin@teste.local', agora)
        env2 = EnvioFalso()
        dia_seguinte = datetime(2027, 1, 12, 10, 0)
        resultados, t = await rodar_ate_o_fim(db, dia_seguinte, env2, limite=5)
        ok(len(env2.chamadas) == 2, 'teto 2: so dois envios no dia')
        r = await S.rodar_ciclo(db, t + timedelta(hours=1), env2)
        ok(r['acao'] == 'espera' and 'teto' in r['motivo'], 'teto atingido: espera ate o dia seguinte')
        ajustar_env(on=1, numero=1)

        print('Falhas seguidas param o lote')
        ids_falha = []
        for i in range(10, 13):
            cc = await S.informar_contato(db, i, '5511900000%03d' % (i + 100), 'Falha',
                                          'processo_publico', 'comum@teste.local', agora)
            ids_falha.append(cc.id)
        lote3 = await S.montar_lote(db, ids_falha, 'comum@teste.local', agora)
        await S.aprovar_lote(db, lote3.id, 'admin@teste.local', agora)
        env_falha = EnvioFalso((False, 'erro da API'))
        resultados, t = await rodar_ate_o_fim(db, datetime(2027, 1, 13, 10, 0), env_falha, limite=30)
        c = await db.get(AbordagemControle, 1)
        ok(c.parado and 'falhas' in c.motivo_parada, 'tres falhas seguidas param o disparo')
        ok(len(env_falha.chamadas) == 3, 'parou no terceiro envio falho')
        r = await S.rodar_ciclo(db, t + timedelta(days=1), EnvioFalso())
        ok(r['acao'] == 'parado', 'parado: nada sai mesmo em horario certo')
        await S.retomar(db, t)
        ok(not (await db.get(AbordagemControle, 1)).parado, 'retomar libera de novo (so o admin chama)')

        print('Pedido de saida vale para qualquer lote')
        ids_saida = []
        for i in range(12, 15):
            cc = await S.informar_contato(db, i, '5511900000%03d' % (i + 200), 'Saida',
                                          'processo_publico', 'comum@teste.local', agora)
            ids_saida.append(cc.id)
        lote4 = await S.montar_lote(db, ids_saida, 'comum@teste.local', agora)
        await S.aprovar_lote(db, lote4.id, 'admin@teste.local', agora)
        pessoa = ids_saida[0]
        tel_saida = (await db.get(AbordagemContato, pessoa)).telefone
        ok(await S.registrar_resposta(db, tel_saida, 'quero sair', agora), 'resposta "quero sair" bloqueia')
        ok((await db.get(AbordagemContato, pessoa)).status == 'saiu', 'contato vira saiu')
        env4 = EnvioFalso()
        await rodar_ate_o_fim(db, datetime(2027, 1, 14, 10, 0), env4, limite=10)
        ok(tel_saida not in env4.chamadas and len(env4.chamadas) == 2, 'quem saiu nao recebe; os outros dois recebem')
        try:
            await S.montar_lote(db, [ids_saida[0]], 'comum@teste.local', agora)
            ok(False, 'bloqueado nao entra em lote novo')
        except ValueError:
            ok(True, 'bloqueado nao entra em lote novo, em nenhum lote')
        try:
            await S.informar_contato(db, 1, tel_saida, 'Repetida', 'processo_publico', 'x', agora)
            ok(False, 'bloqueado nao pode ser informado de novo')
        except ValueError:
            ok(True, 'bloqueado nao pode ser informado de novo')

        print('Duas rodadas ao mesmo tempo')
        cc = await S.informar_contato(db, 14, '5511900000777', 'Corrida', 'processo_publico', 'x', agora)
        lc = await S.montar_lote(db, [cc.id], 'x', agora)
        await S.aprovar_lote(db, lc.id, 'admin@teste.local', agora)
        env_c = EnvioFalso()

        async def uma_rodada():
            async with D.AsyncSessionLocal() as db2:
                return await S.rodar_ciclo(db2, datetime(2027, 1, 14, 15, 0), env_c)
        await asyncio.gather(uma_rodada(), uma_rodada())
        ok(env_c.chamadas.count('5511900000777') == 1, 'disparo duplo manda uma mensagem so (%d)' % len(env_c.chamadas))
        ok(not await S.registrar_resposta(db, '5511911112222', 'nao', agora), '"nao" de quem nao foi abordado nao bloqueia')
        ok(await S.registrar_resposta(db, '5511900000777', 'Não, obrigado', agora), '"nao, obrigado" de quem foi abordado bloqueia')
        await rodar_ate_o_fim(db, datetime(2027, 1, 14, 16, 0), env_c, limite=3)

        print('Numero errado nunca envia')
        cc = await S.informar_contato(db, 15, '5511900000315', 'Numero Errado', 'processo_publico', 'x', agora)
        lote5 = await S.montar_lote(db, [cc.id], 'comum@teste.local', agora)
        await S.aprovar_lote(db, lote5.id, 'admin@teste.local', agora)
        ajustar_env(on=1, numero=2)
        env5 = EnvioFalso()
        r = await S.rodar_ciclo(db, datetime(2027, 1, 15, 10, 0), env5)
        ok(r['acao'] == 'bloqueado' and 'nao e o da assessoria' in r['motivo'] and env5.chamadas == [],
           'numero do comercial (papel comercial, IA ligada) nao envia, mesmo com lote aprovado')
        ajustar_env(on=None, numero=None)
    await D.engine.dispose()

    print('Rotas: permissao')
    app = FastAPI()
    app.include_router(ROTAS.router)
    cli = TestClient(app)
    tok_admin = {'Authorization': 'Bearer %s' % criar_token('admin@teste.local', 'admin', 'Admin Teste')}
    tok_comum = {'Authorization': 'Bearer %s' % criar_token('comum@teste.local', 'usuario', 'Comum')}
    ok(cli.post('/api/abordagem/disparar').status_code == 401, 'disparar sem token: 401')
    ok(cli.post('/api/abordagem/disparar', headers=tok_comum).status_code == 403, 'disparar como usuario comum: 403')
    ok(cli.post('/api/abordagem/lotes/1/aprovar', headers=tok_comum).status_code == 403, 'aprovar lote como comum: 403')
    ok(cli.post('/api/abordagem/parar', json={}, headers=tok_comum).status_code == 403, 'parar como comum: 403')
    ok(cli.post('/api/abordagem/retomar', headers=tok_comum).status_code == 403, 'retomar como comum: 403')
    ok(cli.post('/api/abordagem/lotes', json={'contato_ids': [1]}, headers=tok_comum).status_code == 403,
       'montar lote como comum: 403')
    r = cli.post('/api/abordagem/disparar', headers=tok_admin)
    ok(r.status_code == 200 and r.json()['acao'] == 'bloqueado', 'disparar como admin sem travas: bloqueado, nada sai')
    for rota in ('status', 'fila', 'lotes', 'bloqueios', 'lotes/1/previa'):
        ok(cli.get('/api/abordagem/' + rota, headers=tok_comum).status_code == 403, 'equipe nao ve %s: 403' % rota)
    r = cli.get('/api/abordagem/lotes/1/previa', headers=tok_admin)
    ok(r.status_code == 200 and 'responda SAIR' in r.json()['itens'][0]['texto'], 'previa mostra o texto exato de cada pessoa')
    ok(cli.post('/api/abordagem/saidas', json={'telefone': '551188887777'}, headers=tok_comum).status_code == 200,
       'qualquer login registra pedido de saida')


async def main():
    await preparar()
    await cenarios()


asyncio.run(main())
fim()
