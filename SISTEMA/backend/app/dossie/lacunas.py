# -*- coding: utf-8 -*-
"""O que ainda falta provar, por regra (sem IA), sobre os fatos CONFIRMADOS. As perguntas são neutras: pedem o que a
pessoa já tem, nunca sugerem resposta."""
from datetime import date

INTERVALO_MEDICO_DIAS = 30
SILENCIO_DIAS = 60


def data_br(iso, precisao='dia'):
    if not iso:
        return 'sem data'
    a, m, d = iso.split('-')
    return {'mes': '%s/%s' % (m, a), 'ano': a}.get(precisao, '%s/%s/%s' % (d, m, a))


def _dias(a, b):
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def tem_prova(fato):
    return bool(fato['com_prova'])


def calcular(fatos):
    """fatos: dicts confirmados, com 'com_prova'. -> lista de {chave, titulo, texto, fatos, pergunta}"""
    out = []

    def add(chave, titulo, texto, ids, pergunta=''):
        out.append({'chave': chave, 'titulo': titulo, 'texto': texto, 'fatos': ids, 'pergunta': pergunta})

    def da(*cats):
        return sorted((f for f in fatos if f['categoria'] in cats), key=lambda f: f['data'] or '9999')

    sintomas = [f for f in da('sintoma', 'acidente') if f['data']]
    medicos = [f for f in da('atendimento_medico') if f['data']]
    if sintomas:
        s = sintomas[0]
        depois = [m for m in medicos if m['data'] >= s['data'] or m['precisao'] != 'dia']
        inicio = data_br(s['data'], s['precisao'])
        if not depois:
            add('sem_atendimento', 'Sem atendimento médico na linha do tempo',
                'Há relato de dor, sintoma ou acidente desde %s e nenhum atendimento médico com data.' % inicio, [s['id']],
                'Você passou por algum atendimento médico depois de %s? Se passou, pode mandar foto do que recebeu: '
                'atestado, receita, exame ou ficha.' % inicio)
        elif _dias(s['data'], depois[0]['data']) > INTERVALO_MEDICO_DIAS:
            m = data_br(depois[0]['data'], depois[0]['precisao'])
            add('intervalo_medico', 'Intervalo entre o sintoma e o primeiro atendimento',
                'O primeiro relato é de %s e o primeiro atendimento médico é de %s.' % (inicio, m),
                [s['id'], depois[0]['id']],
                'Entre %s e %s você passou por algum atendimento médico, ainda que rápido? Se passou, tem algum papel '
                'ou mensagem desse dia?' % (inicio, m))
    if da('sintoma', 'acidente') and not da('aviso_empresa'):
        add('empresa_sabia', 'Não consta se a empresa foi avisada',
            'Nenhum fato confirmado mostra se a empresa soube do problema de saúde.',
            [f['id'] for f in da('sintoma', 'acidente')][:3],
            'Alguém da empresa ficou sabendo do que você estava sentindo? Se sim, quem, quando e como foi avisado?')
    sem_viu = [f for f in da('assedio') if not f['pessoas'] and not tem_prova(f)]
    if sem_viu:
        add('assedio_so_relato', 'Humilhação ou pressão só com o relato',
            '%d episódio(s) sem prova anexada e sem pessoa que tenha visto.' % len(sem_viu), [f['id'] for f in sem_viu],
            'Sobre os episódios que você contou: alguém estava perto ou ficou sabendo na época? Existe mensagem, '
            'e-mail ou outro registro?')
    so_relato = [f for f in fatos if not tem_prova(f) and f['categoria'] in
                 ('atendimento_medico', 'afastamento', 'demissao', 'beneficio_inss', 'acidente', 'divida_banco')]
    if so_relato:
        add('documento_faltando', 'Fatos que costumam ter documento, ainda sem documento',
            '; '.join('%s (%s)' % (f['descricao'].rstrip('.'), data_br(f['data'], f['precisao'])) for f in so_relato[:5]),
            [f['id'] for f in so_relato],
            'Você tem algum documento ou foto sobre estes pontos: %s?' %
            '; '.join(f['descricao'].rstrip('.') for f in so_relato[:3]))
    sem_data = [f for f in fatos if not f['data']]
    if sem_data:
        add('sem_data', 'Fatos sem data', '%d fato(s) confirmados ainda sem data.' % len(sem_data),
            [f['id'] for f in sem_data],
            'Você lembra quando aconteceu: %s? Se não lembrar o dia, pode ser o mês ou algo que ajude a situar.'
            % '; '.join(f['descricao'].rstrip('.') for f in sem_data[:2]))
    datados = sorted((f for f in fatos if f['data'] and f['precisao'] in ('dia', 'mes')), key=lambda f: f['data'])
    maior = max(((_dias(a['data'], b['data']), a, b) for a, b in zip(datados, datados[1:])),
                key=lambda t: t[0], default=None)
    if maior and maior[0] > SILENCIO_DIAS:
        _, a, b = maior
        ini, fim = data_br(a['data'], a['precisao']), data_br(b['data'], b['precisao'])
        add('periodo_vazio', 'Período sem nenhum registro', 'Nada consta entre %s e %s.' % (ini, fim),
            [a['id'], b['id']], 'Entre %s e %s aconteceu algo que você queira contar sobre este assunto?' % (ini, fim))
    return out


def regua(fatos):
    """Um item por mês, do primeiro ao último fato datado: quantos fatos e quantos com prova."""
    datados = [f for f in fatos if f['data'] and f['precisao'] in ('dia', 'mes')]
    if not datados:
        return []
    meses = {}
    for f in datados:
        m = meses.setdefault(f['data'][:7], [0, 0])
        m[0] += 1
        m[1] += tem_prova(f)
    a, m = map(int, min(meses).split('-'))
    out = []
    while '%04d-%02d' % (a, m) <= max(meses):
        k = '%04d-%02d' % (a, m)
        n, p = meses.get(k, (0, 0))
        out.append({'mes': k, 'fatos': n, 'com_prova': p})
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    return out
