# -*- coding: utf-8 -*-
"""Mapa de Direitos: regras fixas que cruzam os fatos CONFIRMADOS com as áreas dos dois sócios.

Cada regra aponta algo A VERIFICAR, com o que a acionou e o que falta conferir. Não cita lei, não promete, não calcula
prazo. Quem decide é o advogado da área.
"""
from .. import nucleos as N

# chave: (área, título, categorias exigidas (todas; cada item pode ser uma alternativa), o que verificar)
REGRAS = {
    'doenca_trabalho': (N.TRABALHISTA, 'Possível doença relacionada ao trabalho', [('sintoma',), ('ordem_trabalho', 'jornada')],
                        ['Laudo que trate da relação com o trabalho', 'Função e atividades exercidas',
                         'Se a empresa foi avisada']),
    'acidente_trabalho': (N.TRABALHISTA, 'Possível acidente de trabalho', [('acidente',)],
                          ['Se ocorreu no trabalho ou no trajeto', 'Se houve comunicação do acidente',
                           'Atendimento médico do dia']),
    'assedio_moral': (N.TRABALHISTA, 'Possível assédio moral', [('assedio',)],
                      ['Repetição e período', 'Quem presenciou', 'Mensagens ou outros registros']),
    'jornada_extra': (N.TRABALHISTA, 'Possíveis diferenças de jornada', [('jornada',)],
                      ['Horários reais de entrada, saída e intervalo', 'Controle de ponto', 'Contracheques']),
    'saida_com_problema_saude': (N.TRABALHISTA, 'Saída da empresa com problema de saúde ou gestação',
                                 [('demissao',), ('sintoma', 'afastamento', 'acidente', 'gestacao')],
                                 ['Data e forma da saída', 'O que a empresa sabia', 'Exame demissional']),
    'incapacidade': (N.PREVIDENCIARIO, 'Possível benefício por incapacidade',
                     [('sintoma', 'acidente'), ('afastamento', 'atendimento_medico')],
                     ['Contribuições ao INSS', 'Período e laudo do afastamento', 'Pedido já feito ao INSS']),
    'inss_pedido': (N.PREVIDENCIARIO, 'Pedido ou decisão do INSS a revisar', [('beneficio_inss',)],
                    ['Carta de decisão do INSS', 'Data em que a pessoa soube', 'Documentos entregues']),
    'salario_maternidade': (N.MATERNIDADE, 'Possível salário-maternidade', [('gestacao',)],
                            ['Situação de trabalho e contribuições', 'Data prevista ou do nascimento',
                             'Se já recebeu ou pediu']),
    'divida': (N.BANCARIO, 'Dívida com banco a analisar', [('divida_banco',)],
               ['Contrato', 'Se já existe processo ou apreensão', 'Parcelas pagas e em atraso']),
    'alvara': (N.ALVARA, 'Possível liberação de valores por alvará', [('falecimento',)],
               ['Certidões da família', 'Se há menor de idade', 'Quais valores existem e onde']),
}


def titulo(chave):
    return REGRAS[chave][1] if chave in REGRAS else chave


def verificar(chave):
    return REGRAS[chave][3] if chave in REGRAS else []


def calcular(fatos):
    """fatos confirmados -> [{chave, area, socio, fatos}] das áreas ligadas."""
    out = []
    for chave, (area, _, exigidas, _v) in REGRAS.items():
        if not N.ligado(area):
            continue
        grupos = [[f['id'] for f in fatos if f['categoria'] in alternativas] for alternativas in exigidas]
        if all(grupos):
            out.append({'chave': chave, 'area': area, 'socio': N.socio_da_area(area),
                        'fatos': sorted({i for g in grupos for i in g})})
    return out
