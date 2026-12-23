# -*- coding: utf-8 -*-
"""Orquestra um lote de documentos do cliente (C5): classifica, renomeia, junta imagens, divide pelo limite,
confere o checklist da area e escreve o resumo. Nao grava nada em disco e nao envia nada: quem guarda e a rota.
Os arquivos de entrada nunca sao alterados ou apagados."""
from collections import OrderedDict

from . import checklist as CK
from . import classificador as CL
from . import limites as LM
from . import pdf as PD
from .pasta import nome_pasta


def _nome_base(n, tipo, cliente):
    return 'DOC%02d_%s_%s' % (n, CL.rotulo(tipo), nome_pasta(cliente).replace(' ', '_'))


def processar(arquivos, area, tribunal='', cliente_nome=''):
    """arquivos: lista de (nome_original, bytes).
    -> (resultado, conteudo) onde conteudo e lista de (nome_gerado, bytes) para a rota guardar."""
    info = LM.info(tribunal)
    limite = LM.limite_bytes(tribunal)
    avisos = []
    if info['fora_da_tabela']:
        avisos.append('Tribunal fora da tabela: usado o limite padrao (%s MB), conferir.' % info['mb_por_arquivo'])
    if not info['confirmado']:
        avisos.append('Limite de %s (%s MB) nao confirmado em ato vigente.' % (info['tribunal'], info['mb_por_arquivo']))

    entradas, recusados = [], []
    for nome, dados in arquivos:
        if PD.e_pdf(nome):
            texto = PD.texto_do_pdf(dados)
            c = CL.classificar(nome, texto)
            flags = [] if texto.strip() else ['PDF sem texto (digitalizado): conferir se esta legivel']
            entradas.append({'nome': nome, 'kind': 'pdf', 'dados': dados, 'tipo': c['tipo'],
                             'confianca': c['confianca'], 'flags': flags})
        elif PD.e_imagem(nome):
            try:
                flags = PD.avaliar_imagem(dados)
                imagem = PD.abrir_imagem(dados)
            except ValueError as e:
                recusados.append({'nome': nome, 'motivo': str(e)})
                continue
            c = CL.classificar(nome)
            entradas.append({'nome': nome, 'kind': 'img', 'imagem': imagem, 'tipo': c['tipo'],
                             'confianca': c['confianca'], 'flags': flags})
        else:
            recusados.append({'nome': nome, 'motivo': 'formato nao suportado (envie PDF, JPG, PNG ou WEBP)'})

    # PDF vai sozinho; foto e print do mesmo tipo viram um PDF so (frente e verso da CNH, varios prints)
    grupos = OrderedDict()
    for i, e in enumerate(entradas):
        chave = ('pdf', i) if e['kind'] == 'pdf' else ('img', e['tipo'])
        grupos.setdefault(chave, []).append(e)

    itens, conteudo = [], []
    for n, membros in enumerate(grupos.values(), start=1):
        tipo = membros[0]['tipo']
        base = _nome_base(n, tipo, cliente_nome)
        if membros[0]['kind'] == 'pdf':
            r = PD.pdf_em_partes(membros[0]['dados'], limite)
        else:
            r = PD.imagens_em_pdf([m['imagem'] for m in membros], limite)
        flags = sorted({f for m in membros for f in m['flags']})
        if tipo == 'nao_identificado':
            flags.append('tipo nao identificado: classificar manualmente')
        if r['acima_do_limite']:
            flags.append('pagina acima do limite do tribunal: reduzir ou dividir essa pagina antes de protocolar')
        partes = r['partes']
        for k, p in enumerate(partes, start=1):
            nome_gerado = base + ('_parte%d.pdf' % k if len(partes) > 1 else '.pdf')
            conteudo.append((nome_gerado, p))
            itens.append({'nome': nome_gerado, 'tipo': tipo, 'rotulo': CL.rotulo(tipo),
                          'confianca': membros[0]['confianca'], 'origens': [m['nome'] for m in membros],
                          'paginas': r['paginas'], 'bytes': len(p), 'flags': flags})

    tipos_presentes = {e['tipo'] for e in entradas if e['tipo'] != 'nao_identificado'}
    faltando = CK.faltando(area, tipos_presentes)
    nao_id = sum(1 for e in entradas if e['tipo'] == 'nao_identificado')
    resumo = _resumo(len(arquivos), itens, recusados, faltando, nao_id)
    resultado = {
        'arquivos_recebidos': len(arquivos), 'itens': itens, 'recusados': recusados,
        'checklist': CK.checklist(area), 'faltando': faltando, 'resumo': resumo, 'avisos': avisos,
        'limite': {'tribunal': info['tribunal'], 'mb_por_arquivo': info['mb_por_arquivo'],
                   'confirmado': info['confirmado'], 'fonte': info['fonte']},
    }
    return resultado, conteudo


def _resumo(recebidos, itens, recusados, faltando, nao_id):
    if not recebidos:
        return 'Nenhum arquivo recebido.'
    rotulos = list(OrderedDict.fromkeys(i['rotulo'] for i in itens))
    partes = ['%d arquivo(s) recebido(s), %d documento(s) gerado(s)' % (recebidos, len(itens))]
    if rotulos:
        partes.append('tipos: ' + ', '.join(rotulos))
    if recusados:
        partes.append('%d recusado(s)' % len(recusados))
    if nao_id:
        partes.append('%d sem classificacao' % nao_id)
    partes.append(('faltam: ' + '; '.join(faltando)) if faltando else 'nada faltando no checklist da area')
    return '. '.join(partes) + '.'
