# -*- coding: utf-8 -*-
"""Documentos do cliente (C5): classificacao, limites, PDF de fotos e prints, checklist, rotas e permissao.
Offline: imagens e PDFs sao gerados aqui. Nao toca no Drive.

    python testes/teste_documentos_ia.py
"""
import io
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _apoio import app_teste, ok, fim, PASTA  # noqa: E402

from PIL import Image, ImageDraw  # noqa: E402
from pypdf import PdfReader  # noqa: E402

from app.documentos import checklist as CK  # noqa: E402
from app.documentos import classificador as CL  # noqa: E402
from app.documentos import limites as LM  # noqa: E402
from app.documentos import pdf as PD  # noqa: E402
from app.documentos import servico as SV  # noqa: E402
from app.security import criar_token  # noqa: E402

os.environ['ESC_DOCUMENTOS_DIR'] = str(Path(PASTA) / 'docs_clientes')


def imagem_texto(largura=1200, altura=1600, texto='CARTEIRA NACIONAL DE HABILITACAO'):
    im = Image.new('RGB', (largura, altura), (235, 235, 230))
    d = ImageDraw.Draw(im)
    for y in range(40, altura, 120):
        d.rectangle([60, y, largura - 60, y + 60], outline=(20, 20, 20), width=4)
        d.text((80, y + 20), texto, fill=(0, 0, 0))
    return im


def png_bytes(im):
    b = io.BytesIO()
    im.save(b, 'PNG')
    return b.getvalue()


def pdf_bytes_de_imagens(ims):
    b = io.BytesIO()
    ims[0].save(b, 'PDF', save_all=True, append_images=ims[1:])
    return b.getvalue()


print('Classificacao')
ok(CL.classificar('CNH frente.jpg')['tipo'] == 'cnh', 'nome com CNH -> cnh (confianca alta)')
ok(CL.classificar('Carteira_de_Trabalho.pdf')['tipo'] == 'ctps', 'nome sem acento -> ctps')
ok(CL.classificar('scan0001.pdf', 'CONTA DE LUZ enel fatura de energia')['tipo'] == 'comprovante_endereco',
   'sem nome util: classifica pelo texto (confianca media)')
ok(CL.classificar('foto_011.jpg')['tipo'] == 'nao_identificado', 'nome e texto sem pista -> nao_identificado')
ok(CL.classificar('print whatsapp conversa.png')['tipo'] == 'print_conversa', 'print de WhatsApp')
ok(CL.classificar('rgb_teste.png')['tipo'] == 'nao_identificado', 'RG nao casa dentro de outra palavra')
ok(CL.rotulo('cnh') == 'CNH' and CL.rotulo('xyz') == 'Documento_a_classificar', 'rotulo do nome do arquivo')

print('Limites por tribunal')
ok(LM.info('TJSP')['mb_por_arquivo'] == 30, 'TJSP na tabela')
ok(all(v['confirmado'] is False for v in LM.TABELA.values()), 'nenhum limite marcado como confirmado (fontes conflitam)')
ok(LM.info('XYZ')['fora_da_tabela'] is True and LM.limite_bytes('XYZ') == int(1.5 * 1024 * 1024),
   'tribunal fora da tabela cai no padrao e avisa')

print('Imagens e PDF')
ok(not any('pequena' in s for s in PD.avaliar_imagem(png_bytes(imagem_texto()))), 'foto boa nao gera alerta de tamanho')
ok(any('pequena' in s for s in PD.avaliar_imagem(png_bytes(Image.new('RGB', (200, 150), (10, 10, 10))))),
   'imagem pequena e sinalizada como possivelmente ilegivel')
ok(any('contraste' in s for s in PD.avaliar_imagem(png_bytes(Image.new('RGB', (900, 900), (128, 128, 128))))),
   'imagem lisa (sem contraste) e sinalizada')
try:
    PD.abrir_imagem(b'nao e imagem')
    ok(False, 'lixo nao deveria abrir')
except ValueError:
    ok(True, 'arquivo que nao e imagem e recusado com ValueError')

ims = [imagem_texto(), imagem_texto(texto='VERSO')]
r = PD.imagens_em_pdf(ims, limite=50 * 1024 * 1024)
ok(len(r['partes']) == 1 and r['paginas'] == 2 and not r['acima_do_limite'], 'duas fotos viram um PDF de 2 paginas')
ok(len(PdfReader(io.BytesIO(r['partes'][0])).pages) == 2, 'PDF gerado abre com 2 paginas')

uma_pagina = PD.imagem_para_pagina(imagem_texto(), 1000)
limite_pequeno = len(uma_pagina) * 2 + 100          # cabem duas paginas por parte
r2 = PD.imagens_em_pdf([imagem_texto() for _ in range(4)], limite=limite_pequeno)
ok(len(r2['partes']) > 1 and not r2['acima_do_limite'] and
   all(len(p) <= limite_pequeno for p in r2['partes']),
   'limite pequeno divide em partes e nenhuma passa do limite')
r2b = PD.imagens_em_pdf([imagem_texto()], limite=len(uma_pagina) // 4)
ok(r2b['acima_do_limite'] is True, 'pagina sozinha acima do limite e sinalizada (nao some em silencio)')
ok(sum(len(PdfReader(io.BytesIO(p)).pages) for p in r2['partes']) == 4, 'nenhuma pagina se perde ao dividir')

original = pdf_bytes_de_imagens([imagem_texto(), imagem_texto(), imagem_texto()])
r3 = PD.pdf_em_partes(original, limite=len(original) // 2)
ok(len(r3['partes']) >= 2 and sum(len(PdfReader(io.BytesIO(p)).pages) for p in r3['partes']) == 3,
   'PDF acima do limite e dividido por pagina sem perder nenhuma')
ok(PD.pdf_em_partes(original, limite=len(original) + 10)['partes'] == [original],
   'PDF dentro do limite volta identico (original nao muda)')

print('Servico do lote')
cnh_png = png_bytes(imagem_texto())
cnh_verso = png_bytes(imagem_texto(texto='VERSO CNH'))
resultado, conteudo = SV.processar(
    [('CNH frente.png', cnh_png), ('CNH verso.png', cnh_verso), ('ctps_digital.pdf', original),
     ('minuta.docx', b'x'), ('foto_011.png', cnh_png)],
    area='trabalhista', tribunal='TRT2', cliente_nome='Maria da Silva Teste')
nomes = [n for n, _ in conteudo]
ok(any(n.startswith('DOC01_CNH_MARIA_DA_SILVA_TESTE') for n in nomes),
   'frente e verso da CNH viram um PDF so, nomeado DOC01_CNH_...')
ok(any('CTPS' in n for n in nomes), 'PDF de CTPS recebe o nome DOC_CTPS_...')
ok(len(resultado['recusados']) == 1 and resultado['recusados'][0]['nome'] == 'minuta.docx',
   'formato nao suportado e recusado com nome, nao some')
ok(any('nao identificado' in f for it in resultado['itens'] for f in it['flags']),
   'foto sem pista de tipo fica sinalizada para classificar a mao')
ok('Comprovante de endereco' in resultado['faltando'] and not any('CNH' in f for f in resultado['faltando']),
   'checklist trabalhista: aponta o comprovante que falta e nao cobra a CNH ja enviada')
ok(any('nao confirmado' in a for a in resultado['avisos']), 'aviso de limite nao confirmado aparece')
ok(all(isinstance(b, bytes) and b[:4] == b'%PDF' for _, b in conteudo), 'tudo que sai e PDF de verdade')
ok(sorted(CK.faltando('trabalhista', {'cnh', 'cpf', 'comprovante_endereco', 'ctps', 'contracheque',
                                      'termo_rescisao'})) == [],
   'lote completo para a area nao aponta falta')

print('Rotas e permissao')
with app_teste() as (c, admin):
    from seed_admin import criar_ou_atualizar
    import asyncio
    asyncio.run(criar_ou_atualizar('Equipe Teste', 'equipe@teste.local', 'senha-de-teste-123', papel='usuario',
                                   financeiro=False))
    equipe = {'Authorization': 'Bearer %s' % criar_token('equipe@teste.local', 'usuario', 'Equipe Teste')}

    ok(c.get('/api/documentos-ia/checklist/trabalhista').status_code == 401, 'checklist sem login: 401')
    ok(c.post('/api/documentos-ia/lotes', data={'area': 'trabalhista'}).status_code in (401, 422),
       'envio sem login: recusado')
    ok(c.get('/api/documentos-ia/checklist/trabalhista', headers=equipe).json()['itens'][0] == 'CNH ou RG',
       'checklist com login da equipe')
    ok(c.get('/api/documentos-ia/checklist/nada', headers=equipe).status_code == 404, 'area inexistente: 404')

    envio = [('arquivos', ('CNH frente.png', cnh_png, 'image/png')),
             ('arquivos', ('ctps.pdf', original, 'application/pdf'))]
    rl = c.post('/api/documentos-ia/lotes', headers=equipe,
                data={'area': 'trabalhista', 'cliente_nome': 'Maria Teste', 'tribunal': 'TRT2'}, files=envio)
    ok(rl.status_code == 201, 'equipe envia documentos: 201 (%s)' % rl.status_code)
    lote = rl.json()
    ok(lote['status'] == 'pronto' and lote['itens'], 'lote pronto com itens renomeados')
    nome_gerado = lote['itens'][0]['nome']
    baixou = c.get('/api/documentos-ia/lotes/%d/arquivo/%s' % (lote['id'], nome_gerado), headers=equipe)
    ok(baixou.status_code == 200 and baixou.content[:4] == b'%PDF', 'arquivo gerado baixa como PDF')
    ok(c.get('/api/documentos-ia/lotes/%d/arquivo/..%%2Fsecreto.txt' % lote['id'], headers=equipe).status_code == 404,
       'nome fora do lote nao baixa (sem caminho para fora da pasta)')

    ok(c.post('/api/documentos-ia/lotes/%d/contratacao' % lote['id'], headers=equipe).status_code == 403,
       'equipe comum NAO abre pasta de contratacao: 403')
    ok(c.post('/api/documentos-ia/lotes/%d/contratacao' % lote['id']).status_code == 401,
       'contratacao sem login: 401')
    rc = c.post('/api/documentos-ia/lotes/%d/contratacao' % lote['id'], headers=admin)
    ok(rc.status_code == 200 and rc.json()['status'] == 'em_contratacao', 'admin abre contratacao')
    caminho = Path(rc.json()['caminho'])
    ok(all((caminho / s).is_dir() for s in ('ATOS INTERNOS', 'DOCUMENTOS DO CLIENTE', 'PASTA DO CLIENTE')),
       'pasta do cliente tem as tres subpastas')
    ok(rc.json()['modo'] == 'local' and 'Google' in rc.json()['aviso'], 'sem Google: guarda local e avisa')
    ok((caminho / 'DOCUMENTOS DO CLIENTE' / nome_gerado).is_file(), 'PDF gerado copiado para DOCUMENTOS DO CLIENTE')
    rc2 = c.post('/api/documentos-ia/lotes/%d/contratacao' % lote['id'], headers=admin)
    ok(rc2.status_code == 200 and rc2.json()['copiados'] == 0, 'segunda chamada nao copia de novo (idempotente)')
    ok(c.get('/api/documentos-ia/lotes', headers=equipe).json()[0]['id'] == lote['id'], 'lista mostra o lote')
    ok(c.get('/api/documentos-ia/limites', headers=equipe).status_code == 200, 'tabela de limites')

fim()
