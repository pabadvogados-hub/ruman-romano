# -*- coding: utf-8 -*-
"""O que cada area pede ao cliente, e o que falta no lote. Lista POR AREA a confirmar pela socia responsavel:
os itens abaixo sao a base combinada (documento pessoal, CTPS ou nome da reclamada, comprovante de endereco)
mais o que e obvio por area. Nada aqui e exigencia juridica fechada."""

from .. import nucleos as N

# (rotulo, tipos que satisfazem o item)
BASE = [
    ('CNH ou RG', ['cnh', 'rg']),
    ('CPF', ['cpf']),
    ('Comprovante de endereco', ['comprovante_endereco']),
]
CTPS_OU_RECLAMADA = ('CTPS (ou o nome da empresa reclamada por escrito)', ['ctps'])

ITENS_POR_AREA = {
    N.TRABALHISTA: BASE + [CTPS_OU_RECLAMADA, ('Contracheque ou holerite', ['contracheque']),
                           ('Termo de rescisao, se houve', ['termo_rescisao'])],
    N.PREVIDENCIARIO: BASE + [('Laudo ou atestado medico', ['laudo_medico']),
                              ('Notificacao ou carta do INSS', ['notificacao'])],
    N.MATERNIDADE: BASE + [CTPS_OU_RECLAMADA, ('Certidao de nascimento do bebe, se ja nasceu',
                                             ['certidao_nascimento'])],
    N.BANCARIO: BASE + [('Contrato com o banco', ['contrato']), ('Notificacao ou citacao', ['notificacao'])],
    N.ALVARA: BASE + [('Certidao de nascimento do menor', ['certidao_nascimento'])],
    N.IMOBILIARIO: BASE + [('Contrato de financiamento', ['contrato'])],
}


def checklist(area):
    return [rotulo for rotulo, _ in ITENS_POR_AREA.get(area, BASE)]


def faltando(area, tipos_presentes):
    """Rotulos dos itens que nenhum documento do lote cobre. Vazio = lote completo para a area."""
    presentes = set(tipos_presentes or [])
    return [rotulo for rotulo, aceitos in ITENS_POR_AREA.get(area, BASE)
            if not presentes.intersection(aceitos)]
