# -*- coding: utf-8 -*-
"""Salário-maternidade: período, parcelas e valor por categoria de segurada.

Piso de um salário mínimo e teto do INSS vêm de calculos_motor/tabelas.py, pelo ano (e mês, em 2023) de início.
Ano sem valor dá erro; valor sem conferência sai com pendência. Não verifica qualidade de segurada nem carência:
isso vira pendência.
"""
from datetime import timedelta
from decimal import Decimal

from . import tabelas as T
from .base import ErroCalculo, Verba, brl, cent, data_de, dec, resultado_padrao

CATEGORIAS = {
    'empregada': 'Empregada (CLT, urbana ou rural)',
    'trabalhadora_avulsa': 'Trabalhadora avulsa',
    'empregada_domestica': 'Empregada doméstica',
    'contribuinte_individual': 'Contribuinte individual ou MEI',
    'facultativo': 'Segurada facultativa',
    'segurada_especial': 'Segurada especial (rural)',
}
DIAS_PARTO = 120
DIAS_PRORROGACAO = 60
ANTES_DO_PARTO = 28

LEI = [
    'Lei 8.213/1991, art. 71 (120 dias, início até 28 dias antes do parto), texto lido em planalto.gov.br',
    'CLT, art. 392 (licença-maternidade de 120 dias), texto lido em planalto.gov.br',
    'Lei 11.770/2008 (prorrogação de 60 dias na empresa cidadã): não lida',
    'Lei 8.213/1991, art. 71-A (redação da Lei 12.873/2013: adoção, 120 dias, sem faixa de idade) e CLT, '
    'art. 392-A e 392-C, texto lido em planalto.gov.br',
    'Lei 8.213/1991, art. 25, III (carência de 10 contribuições mensais para contribuinte individual e facultativa) '
    'e art. 26, VI (sem carência para empregada, avulsa e doméstica), texto lido em planalto.gov.br',
    'CF, art. 201, 2 (nenhum benefício abaixo do salário mínimo): não lida',
    'Lei 8.213/1991, art. 39, parágrafo único (segurada especial: um salário mínimo): não lida',
    'Lei 8.213/1991, art. 28 e 29, 2 (salário de contribuição; teto por mês): não lida',
]


def dias_adocao(idade_anos):
    """Adoção: 120 dias para qualquer idade (Lei 8.213, art. 71-A, redação da Lei 12.873/2013, texto lido).
    A idade continua obrigatória para o registro e para conferir a regra."""
    if idade_anos is None:
        raise ErroCalculo('Adoção: informe a idade da criança em anos.')
    idade = int(idade_anos)
    if idade < 0:
        raise ErroCalculo('Idade da criança inválida.')
    return DIAS_PARTO


def calcular_salario_maternidade(*, categoria, data_parto=None, data_inicio=None, adocao_idade_anos=None,
                                 prorrogacao_empresa_cidada=False, remuneracao=None, ultimo_salario=None,
                                 salarios_contribuicao=(), ano=None):
    if categoria not in CATEGORIAS:
        raise ErroCalculo('Categoria de segurada desconhecida.')
    pendencias = [
        'Carência e qualidade de segurada não conferidas aqui: 10 contribuições mensais para contribuinte individual '
        'e facultativa (Lei 8.213, art. 25, III). Segurada especial segue outra regra (art. 39, parágrafo único), não lida.',
        'Conferir no CNIS e no requerimento: vínculos, datas e se o benefício já foi pedido.',
        'Valores brutos, sem descontos. Estimativa para conferência.',
    ]
    adocao = adocao_idade_anos is not None
    if adocao:
        dias = dias_adocao(adocao_idade_anos)
        inicio = data_de(data_inicio, 'Data de início (guarda ou adoção)') if data_inicio else None
        if inicio is None:
            raise ErroCalculo('Adoção: informe a data da guarda ou do termo de adoção.')
        if prorrogacao_empresa_cidada:
            raise ErroCalculo('A prorrogação de 60 dias vale para parto, não para adoção.')
        pendencias.append('Adoção: pagamento direto pelo INSS (Lei 8.213, art. 71-A, § 1º). Se o valor passar do teto, '
                          'a parte acima aparece como "parte empresa" e precisa ser conferida: regra não lida.')
        memo_periodo = ['Adoção de criança com %d ano(s): %d dias (Lei 8.213, art. 71-A, 120 dias sem faixa de idade)'
                        % (adocao_idade_anos, dias)]
    else:
        dpp = data_de(data_parto, 'Data prevista ou real do parto')
        inicio = dpp - timedelta(days=ANTES_DO_PARTO)
        dias = DIAS_PARTO
        memo_periodo = ['Início 28 dias antes do parto (%s); 120 dias no total (28 antes + 92 depois)'
                        % dpp.strftime('%d/%m/%Y')]
        if prorrogacao_empresa_cidada:
            if categoria != 'empregada':
                raise ErroCalculo('A prorrogação de 60 dias (empresa cidadã) vale só para empregada.')
            dias += DIAS_PRORROGACAO
            memo_periodo.append('Prorrogação de 60 dias pela empresa cidadã: total de %d dias' % dias)
            pendencias.append('Prorrogação: conferir se a empresa está no Programa Empresa Cidadã (Lei 11.770/2008: não lida).')
    if dias % 30:
        raise ErroCalculo('Período que não fecha em meses de 30 dias: conferir.')
    fim = inicio + timedelta(days=dias - 1)
    ano_ref = int(ano or inicio.year)
    mes_ref = inicio.month if ano_ref == inicio.year else None
    if fim.year != inicio.year:
        pendencias.append('O benefício atravessa o ano: teto e salário mínimo do ano de início foram usados.')

    sm = T.valor_do_ano('salario_minimo', ano_ref, mes_ref)
    aviso_sm = T.aviso_conferencia('salario_minimo', ano_ref, mes_ref)
    if aviso_sm:
        pendencias.append(aviso_sm)
    memo_mensal = []
    inss_mes = empresa_mes = Decimal('0')
    if categoria == 'segurada_especial':
        mensal = sm
        memo_mensal.append('Segurada especial: um salário mínimo de %s por mês' % brl(sm))
        pagador = 'INSS'
    else:
        teto = T.valor_do_ano('teto_inss', ano_ref)
        aviso_teto = T.aviso_conferencia('teto_inss', ano_ref)
        if aviso_teto:
            pendencias.append(aviso_teto)
        if categoria in ('empregada', 'trabalhadora_avulsa'):
            rem = dec(remuneracao, 'Remuneração mensal integral')
            bruto = rem
            mensal = max(rem, sm)
            inss_mes = min(mensal, teto)
            empresa_mes = mensal - inss_mes
            pagador = 'Empresa paga e é compensada pelo INSS até o teto' if categoria == 'empregada' \
                else 'Pago pelo órgão gestor de mão de obra ou sindicato, com compensação'
            memo_mensal.append('Remuneração integral: %s' % brl(bruto))
            memo_mensal.append('INSS arca até o teto de %s: %s' % (brl(teto), brl(inss_mes)))
            if empresa_mes:
                memo_mensal.append('Diferença acima do teto, paga pela empresa: %s' % brl(empresa_mes))
            if bruto < sm:
                memo_mensal.append('Remuneração abaixo do salário mínimo: piso de %s' % brl(sm))
        elif categoria == 'empregada_domestica':
            ult = dec(ultimo_salario, 'Último salário')
            base = min(ult, teto)
            mensal = max(base, sm)
            inss_mes = mensal
            pagador = 'INSS paga diretamente'
            memo_mensal.append('Último salário %s, limitado ao teto de %s' % (brl(ult), brl(teto)))
            if base < sm:
                memo_mensal.append('Piso de um salário mínimo: %s' % brl(sm))
        else:  # contribuinte_individual ou facultativo
            lista = [dec(s, 'Salário de contribuição') for s in (salarios_contribuicao or ())]
            if not lista:
                raise ErroCalculo('Informe os salários de contribuição dos últimos meses (até 12).')
            if len(lista) > 12:
                raise ErroCalculo('São aceitos até 12 salários de contribuição.')
            limitados = [min(s, teto) for s in lista]
            media = cent(sum(limitados, Decimal('0')) / len(lista))
            mensal = max(media, sm)
            inss_mes = mensal
            pagador = 'INSS paga diretamente'
            memo_mensal.append('Média de %d salário(s) de contribuição, cada um limitado ao teto de %s: %s'
                               % (len(lista), brl(teto), brl(media)))
            pendencias.append('Conferir a média: a regra usa os 12 últimos salários de contribuição (art. 29, 2).')
            if media < sm:
                memo_mensal.append('Piso de um salário mínimo: %s' % brl(sm))
    if adocao:
        pagador = 'INSS paga diretamente (adoção, Lei 8.213, art. 71-A, § 1º)'
    mensal = cent(mensal)
    inss_mes = cent(inss_mes)
    empresa_mes = cent(empresa_mes)
    parcelas_n = dias // 30
    parcelas = [{'parcela': k + 1, 'valor': str(mensal), 'valor_formatado': brl(mensal),
                 'inss': str(inss_mes), 'empresa': str(empresa_mes)} for k in range(parcelas_n)]
    total = cent(mensal * parcelas_n)
    total_inss = cent(inss_mes * parcelas_n)
    total_empresa = cent(empresa_mes * parcelas_n)

    memo = memo_periodo + ['Período: %s a %s (%d dias)' % (inicio.strftime('%d/%m/%Y'), fim.strftime('%d/%m/%Y'), dias)]
    memo += memo_mensal
    memo.append('%d parcela(s) mensal(is) de %s = %s' % (parcelas_n, brl(mensal), brl(total)))
    verbas = [Verba('salario_maternidade', 'Salário-maternidade (total do período)', total, memo, LEI)]
    resumo = {
        'categoria': CATEGORIAS[categoria], 'inicio': inicio.isoformat(), 'fim': fim.isoformat(), 'dias': dias,
        'ano_tabelas': ano_ref, 'pagador': pagador, 'parcelas': parcelas,
        'valor_mensal': str(mensal), 'salario_minimo_usado': str(sm),
    }
    totais = {'beneficio_total': total, 'parte_inss': total_inss, 'parte_empresa': total_empresa}
    return resultado_padrao('Salário-maternidade (%s)' % CATEGORIAS[categoria], verbas, pendencias, totais,
                            resumo, LEI)
