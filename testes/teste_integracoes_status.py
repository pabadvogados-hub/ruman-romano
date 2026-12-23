# -*- coding: utf-8 -*-
"""Teste offline do painel de integracoes (D6): permissao, nada de credencial na resposta, importacao
de planilha do Infinitum sem duplicar, LegalMail (so parse e status), DAINEX sem API.

    python -X utf8 testes/teste_integracoes_status.py

Sem rede: o Infinitum recebe um transporte falso. Sem IA. Credenciais de mentira no ambiente do teste.
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _apoio import app_teste, fim, historico, ok  # noqa: E402

SEGREDO = 'TOKEN_FALSO_SO_DO_TESTE_9f8e7d'
os.environ.update({
    'INFINITUM_PUBLIC_TOKEN': SEGREDO,
    'INFINITUM_ORG_ID': 'org-teste',
    'INFINITUM_POP_IMPORTACAO': 'pop-teste',
    'INFINITUM_FASE_IMPORTACAO': 'fase-teste',
    'INFINITUM_CAMPO_PROCESSO': 'uuid-processo',
    'INFINITUM_CAMPO_CLIENTE': 'uuid-cliente',
    'INFINITUM_CAMPO_TERMO_FINAL': 'uuid-termo',
    'LEGALMAIL_IMAP_HOST': '',
})

import dainex as DX  # noqa: E402
import infinitum as INF  # noqa: E402
import legalmail as LM  # noqa: E402
import prevsempre as PS  # noqa: E402
import gerid as GE  # noqa: E402

P1 = '0000001-23.2026.8.26.0100'     # ja existe no Infinitum
P2 = '0000002-23.2026.8.26.0100'     # novo
P3 = '0000003-23.2026.5.05.0001'     # novo, trabalhista
P_RUIM = '123'

CSV = ('processo;cliente;ato;tribunal;termo_final;fundamento\n'
       '%s;Cliente Um;Intimacao;TJSP;10/12/2026;CPC 219\n'
       '%s;Cliente Dois;Sentenca;TJSP;15/01/2027;CPC 219\n'
       '%s;Cliente Dois;Sentenca;TRT5;15/01/2027;CLT 775\n'
       '%s;Cliente Dois;Repetido;TJSP;15/01/2027;CPC 219\n'
       '%s;Cliente Tres;Ato;TJSP;31-12-2026;CPC 219\n'
       '%s;Cliente Quatro;Ato;TJSP;;CPC 219\n') % (P1, P2, P3, P2, P_RUIM, P_RUIM)


class Transporte:
    """Imita o Infinitum: GET /cards devolve o card existente; POST /cards grava e fica registrado."""
    def __init__(self):
        self.posts = []

    def __call__(self, method, url, headers, params, json):
        if method == 'GET' and url.endswith('/organizations/my'):
            return 200, [{'id': 'org-teste'}]
        if method == 'GET' and url.endswith('/cards'):
            card = {'id': 'card-1', 'title': 'Antigo', 'values': [{'field_id': 'uuid-processo', 'value': P1}]}
            return 200, ([card] if (params or {}).get('page', 1) == 1 else [])
        if method == 'POST' and url.endswith('/cards'):
            self.posts.append(json)
            return 200, {'id': 'novo-%d' % len(self.posts)}
        return 404, {'message': 'nao previsto no teste'}


def pura():
    print('Logica pura')
    ok(LM.tribunal_do_cnj('0000001-23.2026.8.26.0100') == 'TJSP', 'CNJ 8.26 vira TJSP')
    ok(LM.tribunal_do_cnj('0000001-23.2026.9.99.0100') == 'Justica Militar Estadual (9.99)',
       'segmento sem sigla cai em Justica J.TR')
    itens = LM.parse_texto('Intimacao: %s disponibilizada em 10/12/2026. Prazo de 15 (quinze) dias.\n'
                           'Outro: %s, prazo de 5 dias.' % (P1, P2))
    ok(len(itens) == 2 and itens[0]['prazo'] == 15 and itens[1]['prazo'] == 5, 'parse separa um item por processo e le o prazo')
    ok(itens[0]['data_disponibilizacao'] == '10/12/2026', 'parse le a data de disponibilizacao')
    arq = LM.parse_arquivo('intimacoes.txt', ('%s prazo de 3 dias' % P1).encode('utf-8'))
    ok(arq['total'] == 1 and arq['modo'] == 'upload', 'upload manual de .txt funciona sem IMAP')
    try:
        LM.parse_arquivo('x.exe', b'x')
        ok(False, 'formato sem leitor deve recusar')
    except ValueError:
        ok(True, 'formato sem leitor e recusado')
    st = LM.status()
    ok(st['configurado'] is False and st['modo'] == 'upload' and 'LEGALMAIL_IMAP_HOST' in st['faltando'],
       'sem IMAP: status diz o que falta pelo nome, sem valor')
    ok(LM.testar()['ok'] is True, 'testar sem IMAP nao faz rede e diz que so o upload existe')

    ok(DX.status()['situacao'] == 'depende_fornecedor', 'DAINEX: situacao a confirmar com o fornecedor')
    try:
        DX.listar_conversas()
        ok(False, 'DAINEX nao pode fingir leitura')
    except DX.NaoConfirmado:
        ok(True, 'DAINEX recusa leitura ate haver documentacao')
    ok(PS.status()['situacao'] == 'depende_fornecedor', 'Prevsempre: viabilidade a confirmar')
    ok(GE.status()['protocolo'] == 'desligado' and not hasattr(GE, 'protocolar'),
       'GERID: protocolo desligado e sem funcao de protocolo')

    linhas = INF.ler_planilha_csv(CSV.encode('utf-8'))
    ok(len(linhas) == 6 and linhas[0]['cliente'] == 'Cliente Um', 'CSV com ponto e virgula le o cabecalho')
    ok(INF.data_br_iso('10/12/2026') == '2026-12-10' and INF.data_br_iso('31-12-2026') is None,
       'data DD/MM/AAAA vira ISO e outro formato e recusado')
    sim = INF.simular_importacao(linhas, [P1])
    ok(len(sim['novos']) == 2, 'simulacao: dois processos novos')
    ok(len(sim['ja_existem']) == 1 and sim['ja_existem'][0]['processo'] == P1, 'simulacao: processo existente nao e duplicado')
    ok(len(sim['repetidas']) == 1, 'simulacao: processo repetido na planilha e marcado')
    ok(len(sim['invalidas']) == 2, 'simulacao: processo curto e termo fora do formato sao invalidos')
    ok(sim['total'] == 6, 'simulacao conta todas as linhas')
    lat = INF.ler_planilha_csv(('processo;cliente\n%s;Jo\u00e3o S\u00e1\n' % P2).encode('cp1252'))
    ok(lat and lat[0]['cliente'] == 'Jo\u00e3o S\u00e1', 'CSV em cp1252 le acentos')


def com_app():
    with app_teste() as (c, admin):
        print('Painel e permissao')
        ok(c.get('/api/integracoes-status/').status_code in (401, 403), 'sem login: painel recusado')
        ok(c.post('/api/infinitum/importar/simular').status_code in (401, 403, 422), 'sem login: simulacao recusada')

        r = c.get('/api/integracoes-status/', headers=admin)
        ok(r.status_code == 200, 'admin ve o painel')
        corpo = r.text
        ok(SEGREDO not in corpo, 'resposta do painel nao contem o valor da credencial')
        itens = {i['chave']: i for i in r.json()['itens']}
        ok(itens['infinitum']['situacao'] == 'nao_testada', 'Infinitum com token e sem teste: nao testada')
        ok(itens['legalmail']['situacao'] == 'falta_credencial' and 'LEGALMAIL_IMAP_HOST' in itens['legalmail']['faltando'],
           'LegalMail sem IMAP: falta credencial, com o nome da variavel')
        ok(itens['dainex']['situacao'] == 'depende_fornecedor' and itens['dainex']['testavel'] is False,
           'DAINEX aparece como dependente do fornecedor e sem botao de teste')
        ok(all(k in itens for k in ('prevsempre', 'gerid', 'google', 'astrea')), 'todas as integracoes do D6 estao no painel')

        ok(c.post('/api/integracoes-status/dainex/testar', headers=admin).status_code == 409,
           'teste de integracao sem teste recusa com 409')

        def falso_erro(method, url, headers, params, json):
            return 401, {'message': 'token invalido ' + SEGREDO}
        INF._PADRAO = INF.Infinitum(token=SEGREDO, org='org-teste', transporte=falso_erro)
        r = c.post('/api/integracoes-status/infinitum/testar', headers=admin)
        ok(r.status_code == 200 and r.json()['ok'] is False, 'teste com token recusado grava o erro')
        ok(SEGREDO not in r.text, 'mensagem de erro nao repete o token')
        lista = c.get('/api/integracoes-status/', headers=admin).json()['itens']
        ok(any(i['chave'] == 'infinitum' and i['situacao'] == 'erro' for i in lista),
           'painel mostra erro depois do teste')

        transporte = Transporte()
        INF._PADRAO = INF.Infinitum(token=SEGREDO, org='org-teste', transporte=transporte)
        r = c.post('/api/integracoes-status/infinitum/testar', headers=admin)
        ok(r.status_code == 200 and r.json()['ok'] is True, 'teste com transporte falso dado como sucesso (sem rede)')
        lista = c.get('/api/integracoes-status/', headers=admin).json()['itens']
        ok(any(i['chave'] == 'infinitum' and i['situacao'] == 'conectada' for i in lista),
           'painel mostra conectada depois do sucesso')

        print('Importacao da planilha')
        dados = {'arquivo': ('processos.csv', CSV.encode('utf-8'), 'text/csv')}
        r = c.post('/api/infinitum/importar/simular', headers=admin, files=dados)
        ok(r.status_code == 200 and len(r.json()['novos']) == 2, 'simulacao: dois novos, nada gravado')
        ok(transporte.posts == [], 'simulacao nao grava no Infinitum')
        ok(r.json()['pode_confirmar'] is True, 'simulacao libera a confirmacao')

        ok(c.post('/api/infinitum/importar/confirmar', headers=admin,
                  files={'arquivo': ('processos.csv', CSV.encode('utf-8'), 'text/csv')},
                  data={'confirmar': 'false'}).status_code == 400, 'confirmar sem confirmar=true recusa')
        r = c.post('/api/infinitum/importar/confirmar', headers=admin,
                   files={'arquivo': ('processos.csv', CSV.encode('utf-8'), 'text/csv')},
                   data={'confirmar': 'true'})
        ok(r.status_code == 200 and r.json()['criados'] == 2, 'confirmacao cria so os 2 processos novos')
        ok(len(transporte.posts) == 2 and all(p['pop_id'] == 'pop-teste' for p in transporte.posts),
           'Infinitum recebe 2 cards no POP de importacao')
        ok(not any(P1 in str(p) for p in transporte.posts), 'processo que ja existia nao foi enviado de novo')

        r = c.post('/api/infinitum/importar/simular', headers=admin, files={'arquivo': ('x.csv', b'', 'text/csv')})
        ok(r.status_code == 400, 'planilha vazia recusada')


if __name__ == '__main__':
    pura()
    com_app()
    fim()
