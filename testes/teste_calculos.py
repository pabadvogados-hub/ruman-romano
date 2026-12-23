# -*- coding: utf-8 -*-
"""Teste offline dos cálculos por área (C4). Sem rede e sem IA.

As contas esperadas foram feitas à mão e estão escritas em cada caso (salário, datas, meses, avos, percentuais).
Rode a partir da raiz:  python -X utf8 testes/teste_calculos.py
"""
import io
import sys
from datetime import date
from decimal import Decimal as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _apoio import ok, fim, app_teste  # noqa: E402  (ajusta o caminho do backend)

from app.calculos_motor import bancario as BC  # noqa: E402
from app.calculos_motor import maternidade as MT  # noqa: E402
from app.calculos_motor import planilha as PL  # noqa: E402
from app.calculos_motor import trabalhista as TR  # noqa: E402
from app.calculos_motor import tabelas as T  # noqa: E402
from app.calculos_motor.base import ErroCalculo, meses_fracao  # noqa: E402


def igual(obtido, esperado, nome):
    ok(obtido == esperado, '%s (obtido %s, esperado %s)' % (nome, obtido, esperado))


def verba(r, chave):
    for v in r['verbas']:
        if v['chave'] == chave:
            return D(v['valor'])
    return None


def erra(fn, nome):
    try:
        fn()
    except ErroCalculo:
        return ok(True, nome)
    ok(False, nome + ' (deveria dar erro)')


# ---------------------------------------------------------------- contagem de meses
igual(meses_fracao(date(2020, 1, 10), date(2020, 3, 20)), 3, 'meses: 10/01 a 20/03 = Jan (22 dias), Fev, Mar (20 dias)')
igual(meses_fracao(date(2020, 1, 16), date(2020, 2, 15)), 2, 'meses: 16/01 a 15/02 = Jan (16 dias) e Fev (15 dias)')
igual(meses_fracao(date(2020, 1, 17), date(2020, 2, 14)), 1, 'meses: 17/01 a 14/02 = Jan (15 dias) e Fev (14 dias, nao conta)')

# ---------------------------------------------------------------- trabalhista: contas feitas à mão
# T1 sem justa causa. Admissão 01/01/2024, saída 31/05/2026, salário 3.000.
#   anos completos 2 -> aviso 30 + 6 = 36 dias -> 3.000/30 x 36 = 3.600,00; fim projetado 06/07/2026
#   saldo: 30 dias (dia 31 vira 30) = 3.000,00
#   13º: 6 avos (jan a jun; julho com 6 dias não conta) = 3.000 x 6/12 = 1.500,00
#   férias: período iniciado em 01/01/2026, 6 avos = 1.500,00 + 1/3 (500,00) = 2.000,00
#   FGTS: 29 meses de contrato: 3.000 x 29 x 8% = 6.960,00; 13º: 3.000 x 29/12 = 7.250,00 x 8% = 580,00;
#         aviso: 3.600 x 8% = 288,00; total 7.828,00; multa 40% = 3.131,20
r = TR.calcular_rescisao(admissao='2024-01-01', saida='2026-05-31', modalidade='sem_justa_causa', salario='3000')
igual(verba(r, 'saldo_salario'), D('3000.00'), 'T1 saldo de salario')
igual(verba(r, 'aviso_previo'), D('3600.00'), 'T1 aviso 36 dias')
igual(verba(r, 'decimo_terceiro'), D('1500.00'), 'T1 13o proporcional')
igual(verba(r, 'ferias_proporcionais'), D('2000.00'), 'T1 ferias + 1/3')
igual(r['totais']['verbas'], '10100.00', 'T1 total das verbas')
igual(r['totais']['fgts'], '10959.20', 'T1 FGTS a depositar + multa')
igual(r['totais']['geral'], '21059.20', 'T1 total geral')
igual(r['resumo']['data_fim_projetada'], '2026-07-06', 'T1 fim projetado com aviso')

# T2 pedido de demissão. Mesmo contrato e salário, sem aviso e sem multa.
#   saldo 3.000,00; 13º 5 avos = 1.250,00; férias 5 avos = 1.250,00 + 416,67 = 1.666,67
#   FGTS: 6.960,00 + 580,00 = 7.540,00 (sem multa). Verbas 5.916,67; geral 13.456,67
r = TR.calcular_rescisao(admissao='2024-01-01', saida='2026-05-31', modalidade='pedido_demissao', salario='3000')
igual(verba(r, 'decimo_terceiro'), D('1250.00'), 'T2 13o: 5 avos')
igual(verba(r, 'ferias_proporcionais'), D('1666.67'), 'T2 ferias 1250 + 1/3 = 1666,67')
igual(r['totais']['verbas'], '5916.67', 'T2 total das verbas')
igual(r['totais']['geral'], '13456.67', 'T2 total geral sem multa')

# T3 justa causa. Só saldo e férias vencidas (1 período): 3.000 + 3.000 + 1.000 = 7.000,00. Sem 13º e sem férias
# proporcionais (Sumula 171 do TST). FGTS 7.540,00 sem multa. Geral 14.540,00
r = TR.calcular_rescisao(admissao='2024-01-01', saida='2026-05-31', modalidade='justa_causa', salario='3000',
                         ferias_vencidas=1)
igual(verba(r, 'ferias_vencidas'), D('4000.00'), 'T3 ferias vencidas 3000 + 1/3')
igual(verba(r, 'decimo_terceiro'), None, 'T3 sem 13o proporcional na justa causa')
igual(r['totais']['verbas'], '7000.00', 'T3 total das verbas')
igual(r['totais']['geral'], '14540.00', 'T3 total geral')

# T4 horas extras com reflexos. Salário 2.200 / 220 = 10,00 a hora. Maio/2026: 10 h a 50% = 150,00.
#   Maio/2026 tem 31 dias, 5 domingos, 0 feriados: DSR = 150 / 26 x 5 = 28,85 (28,846)
#   13º sobre HE = 150/12 = 12,50; férias sobre HE = 12,50 x 4/3 = 16,67
#   13º proporcional 5/12 de 2.200 = 916,67; férias 916,67 + 305,56 = 1.222,23
#   FGTS: 2.200 x 29 x 8% = 5.104,00; 13º 5.316,67 x 8% = 425,33; HE (150 + 28,85 + 12,50) x 8% = 15,31; total 5.544,64
#   Total verbas 4.546,92; geral 10.091,56
r = TR.calcular_rescisao(admissao='2024-01-01', saida='2026-05-31', modalidade='pedido_demissao', salario='2200',
                         horas_extras=[{'competencia': '05/2026', 'horas': '10', 'percentual': 50}])
igual(verba(r, 'horas_extras'), D('150.00'), 'T4 horas extras 10 h a 50%')
igual(verba(r, 'dsr_horas_extras'), D('28.85'), 'T4 DSR com 5 domingos em 26 dias uteis')
igual(verba(r, 'reflexo_13_horas_extras'), D('12.50'), 'T4 13o sobre HE')
igual(verba(r, 'reflexo_ferias_horas_extras'), D('16.67'), 'T4 ferias sobre HE')
igual(verba(r, 'ferias_proporcionais'), D('1222.23'), 'T4 ferias proporcionais + 1/3')
igual(r['totais']['verbas'], '4546.92', 'T4 total das verbas')
igual(r['totais']['fgts'], '5544.64', 'T4 FGTS (sem multa)')
igual(r['totais']['geral'], '10091.56', 'T4 total geral')

# T5 periculosidade. Salário 2.000: adicional 30% = 600,00 por mês x 29 meses = 17.400,00.
#   13º sobre o adicional = 17.400/12 = 1.450,00; férias = 1.450 x 4/3 = 1.933,33
#   Saldo 2.000; 13º 833,33; férias 1.111,11. Verbas 24.727,77; FGTS: 4.640,00 + 386,67 + 8% x (17.400 + 1.450) 1.508,00 = 6.534,67
#   Geral 31.262,44
r = TR.calcular_rescisao(admissao='2024-01-01', saida='2026-05-31', modalidade='pedido_demissao', salario='2000',
                         periculosidade=True)
igual(verba(r, 'adicional_contrato'), D('17400.00'), 'T5 periculosidade 30% x 29 meses')
igual(verba(r, 'reflexo_13_adicional'), D('1450.00'), 'T5 13o sobre o adicional')
igual(verba(r, 'reflexo_ferias_adicional'), D('1933.33'), 'T5 ferias sobre o adicional')
igual(r['totais']['verbas'], '24727.77', 'T5 total das verbas')
igual(r['totais']['geral'], '31262.44', 'T5 total geral')

# T6 insalubridade 20% com salário mínimo de 2025 (1.518,00). Adicional 303,60 x 29 = 8.804,40
#   13º sobre o adicional = 733,70; férias = 733,70 x 4/3 = 978,27
#   Verbas 14.460,81; FGTS: 4.640,00 + 386,67 + 8% x (8.804,40 + 733,70) = 763,05 -> 5.789,72; geral 20.250,53
r = TR.calcular_rescisao(admissao='2024-01-01', saida='2026-05-31', modalidade='pedido_demissao', salario='2000',
                         insalubridade_grau=20, ano_sm=2025)
igual(verba(r, 'adicional_contrato'), D('8804.40'), 'T6 insalubridade 20% do minimo 2025 x 29 meses')
igual(verba(r, 'reflexo_ferias_adicional'), D('978.27'), 'T6 ferias sobre o adicional')
igual(r['totais']['verbas'], '14460.81', 'T6 total das verbas')
igual(r['totais']['geral'], '20250.53', 'T6 total geral')

# T7 acordo 484-A. Aviso pela metade: 36 / 2 = 18 dias x 100 = 1.800,00; 13º e férias integrais (6 avos)
#   FGTS: 6.960,00 + 580,00 + 8% x 1.800 (144,00) = 7.684,00; multa de 20% = 1.536,80
#   Verbas 8.300,00; geral 17.520,80
r = TR.calcular_rescisao(admissao='2024-01-01', saida='2026-05-31', modalidade='acordo_484a', salario='3000')
igual(verba(r, 'aviso_previo'), D('1800.00'), 'T7 aviso pela metade (18 dias)')
igual(r['totais']['verbas'], '8300.00', 'T7 total das verbas')
igual(r['totais']['fgts'], '9220.80', 'T7 FGTS diferenca + multa 20%')
igual(r['totais']['geral'], '17520.80', 'T7 total geral')

# T8 contrato curto. Admissão 10/04/2026, saída 20/06/2026, salário 1.500, zero anos -> aviso 30 dias = 1.500,00
#   saldo 20 dias = 1.000,00; 13º 4 avos (abr 21 dias, mai, jun, jul 1 a 20) = 500,00
#   férias 4 avos = 500,00 + 166,67 = 666,67; FGTS: 3 meses (abr, mai, jun) 360,00 + 30,00 + 8% x 1.500 (120,00) = 510,00
#   multa 40% = 204,00. Verbas 3.666,67; geral 4.380,67
r = TR.calcular_rescisao(admissao='2026-04-10', saida='2026-06-20', modalidade='sem_justa_causa', salario='1500')
igual(verba(r, 'saldo_salario'), D('1000.00'), 'T8 saldo 20 dias')
igual(verba(r, 'decimo_terceiro'), D('500.00'), 'T8 13o 4 avos')
igual(verba(r, 'ferias_proporcionais'), D('666.67'), 'T8 ferias 4 avos + 1/3')
igual(r['totais']['geral'], '4380.67', 'T8 total geral')

# T9 término de prazo determinado. Janeiro a março/2026, salário 1.800: saldo 1.800,00; 13º 3/12 = 450,00;
#   férias 450,00 + 150,00 = 600,00. FGTS 432,00 + 36,00 = 468,00, sem multa. Geral 3.318,00
r = TR.calcular_rescisao(admissao='2026-01-01', saida='2026-03-31', modalidade='termino_prazo', salario='1800')
igual(r['totais']['verbas'], '2850.00', 'T9 total das verbas')
igual(r['totais']['geral'], '3318.00', 'T9 total geral (sem multa)')

# validações da trabalhista
erra(lambda: TR.calcular_rescisao(admissao='2026-05-01', saida='2026-04-01', modalidade='sem_justa_causa',
                                  salario='1000'), 'V1 saida antes da admissao')
erra(lambda: TR.calcular_rescisao(admissao='2024-01-01', saida='2026-05-31', modalidade='sem_justa_causa',
                                  salario=3000.5), 'V2 salario em float e recusado')
erra(lambda: TR.calcular_rescisao(admissao='2024-01-01', saida='2026-05-31', modalidade='pedido_demissao',
                                  salario='2000', insalubridade_grau=20), 'V3 insalubridade sem ano do salario minimo')
# V4 insalubridade 20% com salario minimo de 2026 (1.621,00, Decreto 12.797/2025): 324,20 x 29 meses = 9.401,80
r = TR.calcular_rescisao(admissao='2024-01-01', saida='2026-05-31', modalidade='pedido_demissao', salario='2000',
                         insalubridade_grau=20, ano_sm=2026)
igual(verba(r, 'adicional_contrato'), D('9401.80'), 'V4 insalubridade 20% do minimo 2026 x 29 meses')
# V6 salario minimo de 2023 muda em maio: sem o ano basta o erro; o ano sem mes tambem da erro
erra(lambda: TR.calcular_rescisao(admissao='2024-01-01', saida='2026-05-31', modalidade='pedido_demissao',
                                  salario='2000', insalubridade_grau=20, ano_sm=2023),
     'V6 salario minimo de 2023 sem mes: erro claro')
erra(lambda: TR.calcular_rescisao(admissao='2024-01-01', saida='2026-05-31', modalidade='pedido_demissao',
                                  salario='2000', horas_extras=[{'competencia': '05/2026', 'horas': '10',
                                                                 'percentual': 75}]), 'V5 hora extra de 75% recusada')

# ---------------------------------------------------------------- bancario (Price)
# B1 valor 1.000 + tarifa 100 = 1.100 financiados; 1 parcela de 1.210 -> taxa 10% ao mes.
#   taxa média 2% -> parcela 1.100 x 1,02 = 1.122,00; diferença 1.210 - 1.122 = 88,00 (uma parcela)
r = BC.calcular_revisional(valor_financiado='1000', parcela='1210', prazo=1, taxa_media_mensal_pct='2',
                           tarifas='100', parcelas_pagas=0)
igual(r['resumo']['taxa_contratada_am_pct'], '10.0000', 'B1 taxa contratada implícita 10% ao mes')
igual(r['resumo']['parcela_revisada'], '1122.00', 'B1 parcela Price com 2% ao mes')
igual(r['totais']['diferenca_no_prazo'], '88.00', 'B1 diferenca no prazo')
igual(r['totais']['pago_a_maior_ate_agora'], '0.00', 'B1 nada pago ainda')

# B2 mesmo caso com 1 parcela paga: pago a maior 88,00; saldos zerados nos dois cenarios (tolerancia de centavo)
r = BC.calcular_revisional(valor_financiado='1000', parcela='1210', prazo=1, taxa_media_mensal_pct='2',
                           tarifas='100', parcelas_pagas=1)
igual(r['totais']['pago_a_maior_ate_agora'], '88.00', 'B2 pago a maior com 1 parcela paga')
ok(abs(D(r['totais']['saldo_devedor_diferenca'])) < D('0.01'), 'B2 saldos zerados nos dois cenarios')

# B3 taxa contratada abaixo da média (média 12%): sem indício, diferença zero
r = BC.calcular_revisional(valor_financiado='1000', parcela='1100', prazo=1, taxa_media_mensal_pct='12')
ok(r['resumo']['sem_indicio_de_revisao'] is True, 'B3 sem indicio quando taxa nao esta acima da media')
igual(r['totais']['diferenca_no_prazo'], '0.00', 'B3 diferenca zero, nunca negativa')

# B4 média de 0%: Price vira divisão simples. 1.000 em 2 parcelas = 500,00 cada. Contrato 576,19 (10% ao mes)
#   diferença 76,19 por parcela; no prazo 152,38
r = BC.calcular_revisional(valor_financiado='1000', parcela='576.19', prazo=2, taxa_media_mensal_pct='0')
igual(r['resumo']['parcela_revisada'], '500.00', 'B4 parcela com taxa zero = 1000 / 2')
igual(r['totais']['diferenca_no_prazo'], '152.38', 'B4 diferenca no prazo = 76,19 x 2')
ok(D('9.9') < D(r['resumo']['taxa_contratada_am_pct']) < D('10.1'), 'B4 taxa implicita perto de 10% ao mes')

# B5 leitura da série: pega o último valor até a data de referência, nunca um posterior
valor, dia = BC.ultimo_valor_sgs([{'data': '01/04/2026', 'valor': '2.10'}, {'data': '01/05/2026', 'valor': '2.15'},
                                  {'data': '01/06/2026', 'valor': '9.99'}], date(2026, 5, 20))
igual((str(valor), dia.isoformat()), ('2.15', '2026-05-01'), 'B5 ultimo valor ate a data de referencia')
erra(lambda: BC.ultimo_valor_sgs([{'data': '01/06/2026', 'valor': '9.99'}], date(2026, 5, 20)),
     'B6 serie sem valor ate a data: erro, nao chuta')
erra(lambda: BC.calcular_revisional(valor_financiado='1000', parcela='1100', prazo=1, taxa_media_mensal_pct=None),
     'B7 sem taxa media: erro')

# ---------------------------------------------------------------- salario-maternidade
# M1 empregada, remuneração 2.000, parto em 01/03/2025: início 01/02/2025 (28 dias antes), 120 dias, fim 31/05/2025.
#   4 parcelas de 2.000 = 8.000,00, tudo do INSS (abaixo do teto de 8.157,41)
r = MT.calcular_salario_maternidade(categoria='empregada', data_parto='2025-03-01', remuneracao='2000')
igual((r['resumo']['inicio'], r['resumo']['fim'], r['resumo']['dias']), ('2025-02-01', '2025-05-31', 120),
      'M1 periodo de 120 dias a partir de 28 dias antes')
igual(r['totais']['beneficio_total'], '8000.00', 'M1 total')
igual(len(r['resumo']['parcelas']), 4, 'M1 quatro parcelas')

# M2 empregada, remuneração 10.000: INSS paga até o teto 8.157,41; empresa paga 1.842,59 por mês
#   total 40.000,00; INSS 8.157,41 x 4 = 32.629,64; empresa 1.842,59 x 4 = 7.370,36
r = MT.calcular_salario_maternidade(categoria='empregada', data_parto='2025-03-01', remuneracao='10000')
igual(r['totais']['beneficio_total'], '40000.00', 'M2 total')
igual(r['totais']['parte_inss'], '32629.64', 'M2 parte do INSS no teto')
igual(r['totais']['parte_empresa'], '7370.36', 'M2 parte da empresa acima do teto')

# M3 empresa cidadã: 180 dias (6 parcelas de 2.000 = 12.000,00); fim 30/07/2025
r = MT.calcular_salario_maternidade(categoria='empregada', data_parto='2025-03-01', remuneracao='2000',
                                    prorrogacao_empresa_cidada=True)
igual((r['resumo']['dias'], r['resumo']['fim'], r['totais']['beneficio_total']), (180, '2025-07-30', '12000.00'),
      'M3 prorrogacao de 60 dias')

# M4 doméstica com último salário de 1.500 (abaixo do mínimo de 1.518): piso -> 1.518 x 4 = 6.072,00
r = MT.calcular_salario_maternidade(categoria='empregada_domestica', data_parto='2025-03-01', ultimo_salario='1500')
igual(r['totais']['beneficio_total'], '6072.00', 'M4 piso do salario minimo')

# M5 contribuinte individual: 11 x 2.000 + 10.000 (limitado a 8.157,41) = 30.157,41 / 12 = 2.513,12 (2.513,1175)
#   total 2.513,12 x 4 = 10.052,48
r = MT.calcular_salario_maternidade(categoria='contribuinte_individual', data_parto='2025-03-01',
                                    salarios_contribuicao=['2000'] * 11 + ['10000'])
igual(r['totais']['beneficio_total'], '10052.48', 'M5 media dos 12 salarios com teto individual')

# M6 segurada especial: um salário mínimo por mês (1.518 x 4 = 6.072,00)
r = MT.calcular_salario_maternidade(categoria='segurada_especial', data_parto='2025-03-01')
igual(r['totais']['beneficio_total'], '6072.00', 'M6 segurada especial: um minimo por mes')

# M7 adoção de criança de 2 anos: 120 dias sem faixa de idade (Lei 8.213, art. 71-A, texto lido);
#   de 01/02 a 31/05/2025, 4 parcelas de 2.000 = 8.000,00, pago pelo INSS (abaixo do teto)
r = MT.calcular_salario_maternidade(categoria='empregada', adocao_idade_anos=2, data_inicio='2025-02-01',
                                    remuneracao='2000')
igual((r['resumo']['dias'], r['resumo']['fim'], r['totais']['beneficio_total']), (120, '2025-05-31', '8000.00'),
      'M7 adocao de 2 anos: 120 dias')
igual(r['resumo']['pagador'], 'INSS paga diretamente (adoção, Lei 8.213, art. 71-A, § 1º)', 'M7 adocao paga pelo INSS')
# M7b adoção de criança de 9 anos: continua 120 dias (a regra por idade nao existe mais na lei lida)
r = MT.calcular_salario_maternidade(categoria='empregada', adocao_idade_anos=9, data_inicio='2025-02-01',
                                    remuneracao='2000')
igual(r['resumo']['dias'], 120, 'M7b adocao de 9 anos: 120 dias')

# M8 ano 2026: minimo confirmado (1.621 x 4 = 6.484,00); segurada especial nao usa teto
r = MT.calcular_salario_maternidade(categoria='segurada_especial', data_parto='2026-03-01')
igual(r['totais']['beneficio_total'], '6484.00', 'M8 segurada especial 2026: um minimo de 1.621 por mes')
# M8b contribuinte individual 2026: teto de 2026 ainda nao conferido: calcula, mas sai com pendencia
r = MT.calcular_salario_maternidade(categoria='contribuinte_individual', data_parto='2026-03-01',
                                    salarios_contribuicao=['2000'])
igual(r['totais']['beneficio_total'], '8000.00', 'M8b contribuinte individual 2026: 2.000 x 4')
ok(any('teto do INSS de 2026' in p and 'sem conferência' in p for p in r['pendencias']),
   'M8b teto de 2026 sai com pendencia de conferencia')

# M11 salario minimo de 2023 muda em maio: o mes entra na conta (1.302 ate abril, 1.320 de maio)
r = MT.calcular_salario_maternidade(categoria='segurada_especial', data_parto='2023-02-01')  # inicio 04/01/2023
igual(r['totais']['beneficio_total'], '5208.00', 'M11 2023 em janeiro: 1.302 x 4')
r = MT.calcular_salario_maternidade(categoria='segurada_especial', data_parto='2023-06-01')  # inicio 04/05/2023
igual(r['totais']['beneficio_total'], '5280.00', 'M11 2023 em maio: 1.320 x 4')
igual((T.valor_do_ano('salario_minimo', 2023, 3), T.valor_do_ano('salario_minimo', 2023, 5)),
      (D('1302.00'), D('1320.00')), 'M11 tabela 2023 por mes')
erra(lambda: T.valor_do_ano('salario_minimo', 2023), 'M11 2023 sem mes: erro claro')
ok(T.aviso_conferencia('salario_minimo', 2024) is None, 'M11 minimo de 2024 conferido (sem aviso)')
ok(T.aviso_conferencia('salario_minimo', 2026) is None, 'M11 minimo de 2026 conferido (sem aviso)')
ok(T.aviso_conferencia('teto_inss', 2025) is not None, 'M11 teto de 2025 ainda sem conferencia (aviso)')
ok(T.aviso_conferencia('salario_minimo', 2023, 5) is not None, 'M11 minimo de 2023 sem conferencia (aviso)')
erra(lambda: MT.calcular_salario_maternidade(categoria='contribuinte_individual', data_parto='2025-03-01',
                                             prorrogacao_empresa_cidada=True, salarios_contribuicao=['2000']),
     'M9 prorrogacao so para empregada')
erra(lambda: MT.calcular_salario_maternidade(categoria='empregada', data_parto='2025-03-01'),
     'M10 empregada sem remuneracao: erro')

# ---------------------------------------------------------------- planilha
r = TR.calcular_rescisao(admissao='2024-01-01', saida='2026-05-31', modalidade='sem_justa_causa', salario='3000')
bts = PL.planilha_xlsx(r)
ok(bts[:2] == b'PK', 'planilha .xlsx gerada (zip)')
from openpyxl import load_workbook  # noqa: E402
abas = load_workbook(io.BytesIO(bts)).sheetnames
igual(abas, ['Resumo', 'Memoria', 'Pendencias'], 'planilha com as tres abas')

# ---------------------------------------------------------------- rotas (login, landing, sem valor ao cliente)
with app_teste() as (c, h):
    corpo = {'admissao': '2024-01-01', 'saida': '2026-05-31', 'modalidade': 'sem_justa_causa', 'salario': '3000'}
    ok(c.post('/api/calculos/trabalhista', json=corpo).status_code == 401, 'rota trabalhista sem login: 401')
    ok(c.post('/api/calculos/bancario', json={}).status_code == 401, 'rota bancario sem login: 401')
    ok(c.post('/api/calculos/maternidade', json={}).status_code == 401, 'rota maternidade sem login: 401')
    ok(c.get('/api/calculos/tabelas').status_code == 401, 'tabelas sem login: 401')
    ok(c.post('/api/calculos/trabalhista', json=corpo,
              headers={'Authorization': 'Bearer token-invalido'}).status_code == 401, 'token invalido: 401')

    r = c.post('/api/calculos/trabalhista', json=corpo, headers=h)
    ok(r.status_code == 200 and r.json()['totais']['geral'] == '21059.20', 'trabalhista com login: total 21059.20')
    ok(r.json()['pode_mostrar_ao_cliente'] is False, 'resultado marcado como nao mostrar ao cliente')

    r = c.post('/api/calculos/trabalhista', json=dict(corpo, salario=3000.5), headers=h)
    ok(r.status_code == 422, 'float no salario: 422 com mensagem')

    r = c.post('/api/calculos/trabalhista', json=dict(corpo, modalidade='outra'), headers=h)
    ok(r.status_code == 422, 'modalidade fora da lista: 422')

    lan = c.post('/api/calculos/trabalhista', json=dict(corpo, origem='landing'), headers=h).json()
    ok('R$' not in lan.get('mensagem_cliente', '') and lan.get('mensagem_cliente'),
       'landing: texto ao cliente sem valor')

    r = c.post('/api/calculos/trabalhista?planilha=1', json=corpo, headers=h)
    ok(r.status_code == 200 and 'spreadsheetml' in r.headers.get('content-type', '') and r.content[:2] == b'PK',
       'planilha pelo parametro ?planilha=1')

    r = c.post('/api/calculos/bancario', json={'valor_financiado': '1000', 'parcela': '1100', 'prazo': 1}, headers=h)
    ok(r.status_code == 422, 'bancario sem taxa nem serie SGS: 422')

    r = c.post('/api/calculos/bancario', json={'valor_financiado': '1000', 'parcela': '1210', 'prazo': 1,
                                              'tarifas_financiadas': '100', 'taxa_media_mensal_pct': '2'}, headers=h)
    igual(r.json().get('totais', {}).get('diferenca_no_prazo'), '88.00', 'rota bancario com taxa informada')

    r = c.post('/api/calculos/maternidade', json={'categoria': 'empregada', 'data_parto': '2025-03-01',
                                                  'remuneracao': '2000'}, headers=h)
    igual(r.json().get('totais', {}).get('beneficio_total'), '8000.00', 'rota maternidade com login')

    r = c.get('/api/calculos/tabelas', headers=h)
    ok(r.status_code == 200 and any(t['ano'] == 2025 for t in r.json()['tabelas']), 'tabelas com fonte e ano')

fim()
