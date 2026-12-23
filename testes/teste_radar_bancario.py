# -*- coding: utf-8 -*-
"""Teste offline do radar bancario (B1): regras, gravacao sem repeticao, status, retencao, PDF e permissoes.

Sem rede (DJEN e IA trocados por falsos), sem IA real. Rode da raiz:  python testes/teste_radar_bancario.py
"""
import asyncio
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _apoio import app_teste, fim, ok  # noqa: E402  (ajusta o caminho e o banco temporario)

from app.radar import djen, inicial, regras, servico as S  # noqa: E402
from app.radar.modelos import APROVADO, DESCARTADO, EM_ANALISE, NAO_ABORDAR, NOVO, RadarProcesso  # noqa: E402
from app.database import Base  # noqa: E402

PUB = [  # publicacoes fictias, no formato do DJEN
    {'id': 1, 'numero_processo': '0000001-11.2026.8.26.0001', 'numeroprocessocommascara': '0000001-11.2026.8.26.0001',
     'siglaTribunal': 'TJSP', 'nomeOrgao': '1ª Vara Cível da Comarca de Sorocaba', 'nomeClasse': 'Busca e Apreensão em Alienação Fiduciária',
     'destinatarios': [{'nome': 'BANCO EXEMPLO S/A', 'polo': 'A'}, {'nome': 'FULANO DE TAL', 'polo': 'P'}],
     'destinatarioadvogados': [{'advogado': {'nome': 'ADV DO BANCO', 'numero_oab': '111111', 'uf_oab': 'SP'}}],
     'texto': 'Defiro a liminar. Expeça-se mandado de busca e apreensão. Valor da causa: R$ 150.000,00',
     'data_disponibilizacao': '2026-12-22', 'link': 'https://exemplo.invalid/1'},
    {'id': 2, 'numero_processo': '0000001-11.2026.8.26.0001', 'siglaTribunal': 'TJSP',
     'nomeOrgao': '1ª Vara Cível da Comarca de Sorocaba', 'nomeClasse': 'Busca e Apreensão em Alienação Fiduciária',
     'destinatarios': [{'nome': 'BANCO EXEMPLO S/A', 'polo': 'A'}, {'nome': 'FULANO DE TAL', 'polo': 'P'}],
     'destinatarioadvogados': [{'advogado': {'nome': 'ADV DO BANCO', 'numero_oab': '111111', 'uf_oab': 'SP'}}],
     'texto': 'Auto de busca e apreensão cumprido. Veículo apreendido.', 'data_disponibilizacao': '2026-12-23'},
    {'id': 3, 'numero_processo': '0000002-22.2026.8.26.0002', 'siglaTribunal': 'TJSP',
     'nomeOrgao': 'Vara de Execuções da Comarca de Campinas', 'nomeClasse': 'Execução de Título Extrajudicial',
     'destinatarios': [{'nome': 'BANCO EXEMPLO S/A', 'polo': 'A'}, {'nome': 'EMPRESA EXEMPLO LTDA', 'polo': 'P'}],
     'destinatarioadvogados': [{'advogado': {'nome': 'ADV DO BANCO', 'numero_oab': '111111', 'uf_oab': 'SP'}}],
     'texto': 'Cite-se o executado para pagamento em 3 dias.', 'data_disponibilizacao': '2026-12-22'},
    {'id': 4, 'numero_processo': '0000003-33.2026.8.26.0003', 'siglaTribunal': 'TJSP',
     'nomeOrgao': '2ª Vara Cível da Comarca de Sorocaba', 'nomeClasse': 'Busca e Apreensão em Alienação Fiduciária',
     'destinatarios': [{'nome': 'BANCO EXEMPLO S/A', 'polo': 'A'}, {'nome': 'CICLANO DA SILVA', 'polo': 'P'}],
     'destinatarioadvogados': [{'advogado': {'nome': 'ADV DO BANCO', 'numero_oab': '111111', 'uf_oab': 'SP'}}],
     'texto': 'Processo em segredo de justiça. Liminar deferida.', 'data_disponibilizacao': '2026-12-22'},
    {'id': 5, 'numero_processo': '0000004-44.2026.8.26.0004', 'siglaTribunal': 'TJSP',
     'nomeOrgao': '3ª Vara Cível da Comarca de Sorocaba', 'nomeClasse': 'Busca e Apreensão em Alienação Fiduciária',
     'destinatarios': [{'nome': 'BANCO EXEMPLO S/A', 'polo': 'A'}, {'nome': 'BELTRANO PEREIRA', 'polo': 'P'}],
     'destinatarioadvogados': [{'advogado': {'nome': 'ADV DO BANCO', 'numero_oab': '111111', 'uf_oab': 'SP'}},
                               {'advogado': {'nome': 'ADV DO DEVEDOR', 'numero_oab': '222222', 'uf_oab': 'SP'}}],
     'texto': 'Liminar deferida. Valor da causa: R$ 42.500,00', 'data_disponibilizacao': '2026-12-21'},
    {'id': 6, 'numero_processo': '0000005-55.2026.8.26.0005', 'siglaTribunal': 'TJSP',
     'nomeOrgao': '1ª Vara Cível da Comarca de Sorocaba', 'nomeClasse': 'Procedimento Comum',
     'destinatarios': [{'nome': 'FULANO DE TAL', 'polo': 'A'}, {'nome': 'BANCO EXEMPLO S/A', 'polo': 'P'}],
     'texto': 'Cite-se.', 'data_disponibilizacao': '2026-12-22'},
    {'id': 7, 'numero_processo': '0000006-66.2026.8.26.0006', 'siglaTribunal': 'TJSP',
     'nomeOrgao': '1ª Vara Cível da Comarca de Sorocaba', 'nomeClasse': 'Execução de Título Extrajudicial',
     'destinatarios': [{'nome': 'BANCO EXEMPLO S/A', 'polo': 'A'}, {'nome': 'DEVEDOR ENCERRADO', 'polo': 'P'}],
     'texto': 'Homologo o acordo. Extinção do processo.', 'data_disponibilizacao': '2026-12-22'},
]


def casos_da_amostra():
    return regras.consolidar([dict(p) for p in PUB])


def cenario_regras():
    print('Regras (funcoes puras)')
    casos = {c['numero_processo']: c for c in casos_da_amostra()}
    ok('0000001-11.2026.8.26.0001' in casos and '0000002-22.2026.8.26.0002' in casos, 'banco como autor entra no radar')
    ok('0000003-33.2026.8.26.0003' not in casos, 'processo em segredo de justica fica fora')
    ok('0000005-55.2026.8.26.0005' not in casos, 'autor que nao e banco fica fora')
    ok('0000006-66.2026.8.26.0006' not in casos, 'processo encerrado (acordo, extincao) fica fora')
    a = casos['0000001-11.2026.8.26.0001']
    ok(a['publicacoes'] == 2 and a['fase'] == 'veículo apreendido' and a['urgencia'] == 3,
       'duas publicacoes viram um caso, com a fase mais urgente')
    ok(a['valor_causa'] == 150000.0, 'valor da causa so quando o texto traz')
    ok(casos['0000002-22.2026.8.26.0002']['valor_causa'] is None, 'sem valor no texto, valor fica vazio (nao inventa)')
    ok(a['comarca'] == 'Sorocaba' and a['tipo'] == 'busca_apreensao', 'comarca e tipo lidos do orgao e da classe')
    ok(casos['0000002-22.2026.8.26.0002']['tipo'] == 'execucao', 'execucao de titulo classificada como execucao')
    ok(a['sem_advogado'] is True, 'so o advogado do banco aparece: "sem advogado aparente"')
    ok(casos['0000004-44.2026.8.26.0004']['sem_advogado'] is False, 'advogado fora da massa do banco: tem advogado')
    ok(regras.pessoa_de('EMPRESA EXEMPLO LTDA') == 'juridica' and regras.pessoa_de('FULANO DE TAL') == 'fisica'
       and regras.pessoa_de('') == 'indefinida', 'pessoa fisica e empresa separadas; sem nome fica indefinida')
    ok(regras.sem_acento('Execução') == 'execucao', 'comparacao sem acento')
    ok(all('telefone' not in c and 'email' not in c for c in casos.values()), 'nenhum contato vem do DJEN')


def cenario_coleta():
    print('Coleta (DJEN falso, sem rede)')
    chamadas = []

    def falso(trib, termo, desde, ate, max_paginas=5):
        chamadas.append(termo)
        return [dict(p) for p in PUB]

    casos, lidas = S.coletar(falso, ['TJSP'], '2026-12-20', '2026-12-23', comarca='sorocaba')
    ok(len(chamadas) == 2 and lidas == 6, 'dois termos, publicacoes repetidas entre termos contam uma vez')
    ok(all(c['comarca'] == 'Sorocaba' for c in casos), 'filtro de comarca aplica antes de consolidar')
    original = djen.consultar
    paginas = []

    def pagina(params, tentativas=6):
        paginas.append(params['pagina'])
        return {'status': 'success', 'count': 103, 'items': [{'id': i} for i in range(100)] if params['pagina'] == 1
                else [{'id': 200 + i} for i in range(3)]}
    djen.consultar = pagina
    try:
        itens = djen.buscar('TJSP', 'termo', '2026-12-20', '2026-12-23', max_paginas=5)
    finally:
        djen.consultar = original
    ok(len(itens) == 103 and paginas == [1, 2], 'paginacao para na pagina incompleta')


def cenario_inicial():
    print('Leitura da inicial (texto e PDF)')
    texto = ('AUTOR: BANCO EXEMPLO S/A\nRÉU: FULANO DE TAL\nProcesso 0000001-11.2026.8.26.0001\n'
             'Contrato n° 98765-4 de 10/03/2024. Veículo placa ABC1D23.\nValor da causa: R$ 150.000,00\n')
    campos = inicial.extrair_campos(texto)
    ok(campos['numero_processo'] == '0000001-11.2026.8.26.0001' and campos['valor_causa'] == 150000.0,
       'numero do processo e valor da causa extraidos')
    ok(campos['placas'] == ['ABC1D23'] and campos['datas'] == ['10/03/2024'], 'placa e datas extraidas')
    ok(campos['pendencias'] == [], 'nada faltando quando o texto traz tudo')
    vazio = inicial.extrair_campos('')
    ok('texto do PDF vazio (documento digitalizado: precisa de OCR)' in vazio['pendencias'],
       'PDF sem texto vira pendencia de OCR, nao dado inventado')
    try:
        inicial.ler_pdf(b'isto nao e um pdf')
        ok(False, 'arquivo que nao e PDF e recusado')
    except ValueError:
        ok(True, 'arquivo que nao e PDF e recusado')
    ok(inicial.baixar_autos('0000001-11.2026.8.26.0001')['ok'] is False, 'download de autos sem credencial: honesto, nao baixa')


async def _sessao():
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    eng = create_async_engine(os.environ['DATABASE_URL'])
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    return eng, async_sessionmaker(eng, expire_on_commit=False)()


async def _cenario_banco():
    print('Gravacao, status, retencao e funil (banco temporario)')
    eng, db = await _sessao()
    try:
        casos = casos_da_amostra()
        r1 = await S.gravar(db, casos, hoje='2026-12-22')
        ok(r1['novos'] == len(casos) and r1['ja_conhecidos'] == 0, 'primeira varredura: todos entram como novos')
        r2 = await S.gravar(db, casos, hoje='2026-12-23')
        total = len((await db.execute(__import__('sqlalchemy').select(RadarProcesso))).scalars().all())
        ok(r2['novos'] == 0 and total == len(casos), 'segunda varredura no dia seguinte nao repete processo')
        mudou = [dict(c) for c in casos]
        mudou[0]['fase'] = 'sentença'
        await S.gravar(db, mudou, hoje='2026-12-24')
        linha = (await S.listar(db, {'q': '0000001-11'}))[0]
        ok(any(h.get('evento') == 'mudou de fase' for h in linha.historico), 'mudanca de fase fica no historico')
        ok(linha.status == NOVO, 'varredura nao muda status')

        await S.mudar_status(db, linha.id, NAO_ABORDAR, 'admin@teste.local')
        await S.gravar(db, casos, hoje='2026-12-25')
        await db.refresh(linha)
        ok(linha.status == NAO_ABORDAR, '"nao abordar" sobrevive a nova varredura')
        try:
            await S.mudar_status(db, linha.id, EM_ANALISE, 'admin@teste.local')
            ok(False, '"nao abordar" nao volta atras')
        except S.StatusInvalido:
            ok(True, '"nao abordar" nao volta atras')

        outra = (await S.listar(db, {'q': '0000002-22'}))[0]
        await S.mudar_status(db, outra.id, APROVADO, 'admin@teste.local')
        ok((await S.listar(db, {'status': APROVADO}))[0].numero_processo == '0000002-22.2026.8.26.0002',
           'enviado para abordagem aparece na fila')

        velho_caso, recente_caso = dict(casos[0]), dict(casos[0])
        velho_caso['numero_processo'], recente_caso['numero_processo'] = '0000009-99.2026.8.26.0009', '0000010-10.2026.8.26.0010'
        await S.gravar(db, [velho_caso, recente_caso], hoje='2026-12-26')
        for numero in ('0000009-99.2026.8.26.0009', '0000010-10.2026.8.26.0010'):
            l = (await S.listar(db, {'q': numero}))[0]
            await S.mudar_status(db, l.id, DESCARTADO, 'admin@teste.local')
        velho = (await S.listar(db, {'q': '0000009-99'}))[0]
        velho.descartado_em = datetime.utcnow() - timedelta(days=40)
        await db.commit()
        apagados = await S.apagar_descartados(db, 30)
        ok(apagados == 1, 'retencao: descartado ha 40 dias sai; descartado recente fica')
        restantes = await S.listar(db, {'status': DESCARTADO})
        ok(len(restantes) == 1, 'so o descartado recente permanece')
        ativos = await S.listar(db, {'status': 'ativos'})
        ok(all(l.status not in (DESCARTADO, NAO_ABORDAR) for l in ativos) and len(ativos) >= 1,
           'filtro "ativos" deixa de fora descartados e "nao abordar"')

        f = await S.funil(db)
        ok(f['status'][APROVADO] == 1 and f['status'][NAO_ABORDAR] == 1, 'funil conta por status')
        ok(f['sem_advogado'] >= 1 and f['pessoa']['juridica'] + f['pessoa']['fisica'] >= 1,
           'funil conta sem advogado e por tipo de pessoa')
        sem = await S.listar(db, {'sem_advogado': 'sim'})
        ok(all(l.sem_advogado for l in sem), 'filtro "parece sem advogado" so traz esses')
        fisica = await S.listar(db, {'pessoa': 'fisica'})
        ok(all(l.pessoa == 'fisica' for l in fisica), 'filtro de pessoa fisica separa empresa')
        try:
            await S.mudar_status(db, 99999, EM_ANALISE, 'x')
        except S.StatusInvalido:
            pass
        ok(await S.mudar_status(db, 99999, EM_ANALISE, 'x') is None, 'processo inexistente nao quebra')
    finally:
        await db.close()
        await eng.dispose()


def cenario_rotas():
    print('Rotas e permissoes (HTTP)')
    from seed_admin import criar_ou_atualizar
    from app.security import criar_token
    original = djen.buscar
    djen.buscar = lambda trib, termo, desde, ate, max_paginas=5: [dict(p) for p in PUB]
    try:
        with app_teste() as (c, admin):
            asyncio.run(criar_ou_atualizar('Usuario Teste', 'usuario@teste.local', 'senha-de-teste-123', papel='usuario'))
            comum = {'Authorization': 'Bearer %s' % criar_token('usuario@teste.local', 'usuario', 'Usuario Teste')}
            base = '/api/radar-bancario'
            ok(c.get(base + '/funil').status_code == 401, 'sem login: funil recusado')
            ok(c.post(base + '/varrer', json={'dias': 1}, headers=comum).status_code == 403,
               'usuario comum nao dispara a varredura do DJEN')
            r = c.post(base + '/varrer', json={'dias': 1, 'comarca': ''}, headers=admin)
            ok(r.status_code == 200 and r.json()['processos_banco'] == 3, 'admin dispara a varredura (3 processos de banco)')
            ok(c.post(base + '/varrer', json={'dias': 1}, headers=admin).json()['novos'] == 0,
               'nova varredura pela tela nao repete processo')
            ok(c.post(base + '/varrer', json={'tribunais': ['TJ SP!']}, headers=admin).status_code == 400,
               'sigla de tribunal invalida recusada')
            lista = c.get(base + '/processos', headers=comum).json()
            itens = lista['itens']
            ok(lista['total'] == len(itens) and all('telefone' not in i for i in itens), 'lista sem contato inventado')
            ok(c.get(base + '/processos?pessoa=juridica', headers=comum).json()['total'] == 1,
               'filtro de pessoa na lista')
            ok(c.get(base + '/funil', headers=comum).json()['total'] == lista['total'], 'funil responde ao usuario logado')
            novo = next(i for i in itens if i['status'] == NOVO)
            outro = next(i for i in itens if i['id'] != novo['id'] and i['status'] not in (NAO_ABORDAR, DESCARTADO))
            pid, pid2 = novo['id'], outro['id']
            ok(c.post(f'{base}/processos/{pid}/enviar-abordagem', headers=comum).status_code == 403,
               'usuario comum nao envia para abordagem')
            ok(c.post(f'{base}/processos/{pid}/status', json={'status': APROVADO}, headers=comum).status_code == 400,
               'status "enviado" so pelo botao de admin')
            ok(c.post(f'{base}/processos/{pid}/enviar-abordagem', headers=admin).json()['status'] == APROVADO,
               'admin envia para a fila de abordagem')
            ok(c.post(f'{base}/processos/{pid2}/status', json={'status': NAO_ABORDAR}, headers=comum).status_code == 200,
               'usuario logado marca "nao abordar"')
            ok(c.post(f'{base}/processos/{pid2}/status', json={'status': EM_ANALISE}, headers=comum).status_code == 400,
               '"nao abordar" e definitivo')
            ok(c.post(f'{base}/processos/999999/status', json={'status': EM_ANALISE}, headers=comum).status_code == 404,
               'processo inexistente: 404')
            ok(c.post(f'{base}/processos/{pid}/pre-parecer', headers=comum).status_code == 503,
               'sem IA disponivel: pre-parecer recusa com aviso, nao inventa')
            ok(c.post(f'{base}/processos/{pid}/leitura-inicial', headers=comum,
                      files={'arquivo': ('x.txt', b'oi', 'text/plain')}).status_code == 400,
               'upload que nao e PDF recusado')
            ok(c.post(f'{base}/processos/{pid}/leitura-inicial', headers=comum,
                      files={'arquivo': ('inicial.pdf', b'nao e pdf', 'application/pdf')}).status_code == 400,
               'PDF falso recusado sem gravar')
            ok(c.get(f'{base}/processos/{pid}', headers=comum).json().get('leitura_inicial') is None,
               'leitura da inicial nao grava quando o arquivo e invalido')
    finally:
        djen.buscar = original


def main():
    cenario_regras()
    cenario_coleta()
    cenario_inicial()
    asyncio.run(_cenario_banco())
    cenario_rotas()
    fim()


if __name__ == '__main__':
    main()
