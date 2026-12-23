# -*- coding: utf-8 -*-
"""Verbas rescisórias, reflexos e FGTS do motorista (ou de qualquer trabalhador CLT), por modalidade de saída.

Regras de divisão (mesma lógica de cálculo do PJe-Calc, simplificada e com a conta escrita em cada linha):
- base = salário + média de variáveis. Saldo, aviso, 13º, férias e FGTS usam essa base.
- adicional de periculosidade/insalubridade: vira linha própria pelo contrato inteiro, com reflexos em 13º e férias.
- meses de contrato e avos: fração de 15 dias conta mês inteiro.
- aviso indenizado conta como tempo de contrato: 13º e férias são calculados até a data projetada.
- FGTS: 8% sobre salários e 13º do contrato, aviso, horas extras com reflexos, noturno, intrajornada e adicionais.
Tudo em Decimal. Cada valor sai arredondado no centavo ao ser gravado.
"""
from datetime import timedelta
from decimal import Decimal

from . import tabelas as T
from .base import (ZERO, UM, ErroCalculo, Verba, brl, cent, competencia_de, data_de, dec, dias_do_mes,
                   domingos_do_mes, inicio_periodo_ferias, meses_fracao, anos_completos, resultado_padrao, soma)

MODALIDADES = {
    'sem_justa_causa': {'rotulo': 'Dispensa sem justa causa', 'aviso': 'integral', 'decimo': True,
                        'ferias_prop': True, 'multa': T.MULTA_FGTS_SEM_JUSTA_CAUSA},
    'rescisao_indireta': {'rotulo': 'Rescisão indireta (art. 483 da CLT)', 'aviso': 'integral', 'decimo': True,
                          'ferias_prop': True, 'multa': T.MULTA_FGTS_SEM_JUSTA_CAUSA},
    'acordo_484a': {'rotulo': 'Acordo (art. 484-A da CLT)', 'aviso': 'metade', 'decimo': True,
                    'ferias_prop': True, 'multa': T.MULTA_FGTS_484A},
    'pedido_demissao': {'rotulo': 'Pedido de demissão', 'aviso': None, 'decimo': True,
                        'ferias_prop': True, 'multa': ZERO},
    'termino_prazo': {'rotulo': 'Término de contrato por prazo determinado', 'aviso': None, 'decimo': True,
                      'ferias_prop': True, 'multa': ZERO},
    'justa_causa': {'rotulo': 'Dispensa por justa causa', 'aviso': None, 'decimo': False,
                    'ferias_prop': False, 'multa': ZERO},
}

LEI = {
    'saldo': 'CLT, arts. 457 e 459 (remuneração e pagamento do salário)',
    'aviso': 'Lei 12.506/2011, art. 1 e parágrafo único (texto lido: 30 dias + 3 por ano completo, até 90 dias); '
             'CF, art. 7, XXI e CLT, art. 487, 1: não lidos',
    'aviso_484a': 'CLT, art. 484-A, I, a (aviso pela metade)',
    'decimo': 'Lei 4.090/1962, art. 1 (texto lido: gratificação de dezembro) e art. 3 (rescisão: gratificação sobre '
              'a remuneração do mês da rescisão, texto lido); fração de 15 dias = mês: § 2º do art. 1 (resumido, conferir)',
    'ferias': 'CLT, art. 130, caput (texto lido: direito a férias a cada 12 meses); CF, art. 7, XVII e Sumula 171 '
              'do TST (férias proporcionais): não lidos',
    'ferias_vencidas': 'CLT, art. 146, caput (texto lido: remuneração na cessação, simples ou em dobro); '
                       'o 1/3 constitucional vem da CF, art. 7, XVII (não lido)',
    'terco': 'CF, art. 7, XVII (1/3 de férias)',
    'he': 'CF, art. 7, XVI (no mínimo 50%); CLT, art. 59, 1',
    'dsr': 'Lei 605/1949, art. 7; Sumula 172 do TST (repouso remunerado sobre horas extras)',
    'noturno': 'CLT, art. 73 (20% e hora noturna de 52 min 30 s)',
    'peric': 'CLT, art. 193, § 1º (texto lido: 30% sobre o salário, sem gratificações); Lei 12.740/2012: não lida',
    'insal': 'CLT, art. 192 (texto lido: 10%, 20% ou 40% do salário mínimo); Sumula Vinculante 4 do STF: não lida',
    'intra': 'CLT, art. 71, § 4º (texto lido: intervalo não concedido, acréscimo de 50%); Sumula 437 do TST: não lida',
    'fgts': 'Lei 8.036/1990, art. 15 (texto lido: 8% sobre a remuneração)',
    'multa': 'Lei 8.036/1990, art. 18, § 1º (texto lido: 40% do total dos depósitos, na dispensa sem justa causa)',
    'multa_484a': 'CLT, art. 484-A, I, b (texto lido: metade da indenização do FGTS, 20%)',
}


def calcular_rescisao(*, admissao, saida, modalidade, salario, variaveis=None, periculosidade=False,
                      insalubridade_grau=0, ano_sm=None, ferias_vencidas=0, divisor=None,
                      horas_extras=(), noturnas=(), intrajornada=None, outras_verbas=(), fgts_depositado=None):
    adm = data_de(admissao, 'Data de admissão')
    sai = data_de(saida, 'Data de saída')
    if sai < adm:
        raise ErroCalculo('A data de saída é anterior à admissão.')
    if modalidade not in MODALIDADES:
        raise ErroCalculo('Modalidade de saída desconhecida.')
    mod = MODALIDADES[modalidade]
    sal = dec(salario, 'Salário')
    if sal == 0:
        raise ErroCalculo('Informe o salário.')
    var = dec(variaveis, 'Média de variáveis', padrao='0')
    div = int(divisor or T.DIVISOR_PADRAO)
    if div <= 0:
        raise ErroCalculo('O divisor de horas precisa ser maior que zero.')
    grau = int(insalubridade_grau or 0)
    if grau not in T.INSALUBRIDADE_GRAUS:
        raise ErroCalculo('Insalubridade: use 0, 10, 20 ou 40.')
    if periculosidade and grau:
        raise ErroCalculo('Periculosidade e insalubridade não se somam (CLT, art. 193, 2). Escolha uma.')
    ferias_venc = int(ferias_vencidas or 0)
    if ferias_venc < 0:
        raise ErroCalculo('Férias vencidas não podem ser negativas.')

    base = sal + var
    base_hora = base / div
    anos = anos_completos(adm, sai)
    aviso_cheio = min(30 + 3 * anos, 90)
    if mod['aviso'] == 'integral':
        aviso_dias = Decimal(aviso_cheio)
    elif mod['aviso'] == 'metade':
        aviso_dias = Decimal(aviso_cheio) / 2
    else:
        aviso_dias = ZERO
    fim_proj = sai + timedelta(days=int(aviso_dias))
    pendencias = []
    if fim_proj.year > sai.year:
        pendencias.append('O aviso atravessa o fim do ano: 13º e férias do ano seguinte não foram calculados.')

    verbas = []
    memo_base = 'Base: %s (salário %s + variáveis %s)' % (brl(base), brl(sal), brl(var))

    # saldo de salário
    dias_saldo = min(sai.day, 30)
    saldo = cent(base * dias_saldo / 30)
    verbas.append(Verba('saldo_salario', 'Saldo de salário', saldo,
                        [memo_base, '%s / 30 x %d dias trabalhados no mês da saída' % (brl(base), dias_saldo)],
                        [LEI['saldo']]))

    # aviso prévio indenizado
    aviso_valor = ZERO
    if aviso_dias > 0:
        aviso_valor = cent(base * aviso_dias / 30)
        memo = ['Contrato de %d ano(s) completo(s): 30 + 3 x %d = %d dias (máximo 90)' % (anos, anos, aviso_cheio)]
        if mod['aviso'] == 'metade':
            memo.append('Acordo do art. 484-A: metade, %s dias' % _txt_dias(aviso_dias))
        memo.append('%s / 30 x %s dias' % (brl(base), _txt_dias(aviso_dias)))
        verbas.append(Verba('aviso_previo', 'Aviso prévio indenizado', aviso_valor, memo,
                            [LEI['aviso_484a'] if mod['aviso'] == 'metade' else LEI['aviso']]))

    # 13º proporcional
    if mod['decimo']:
        fim_ano = min(fim_proj, _fim_do_ano(sai))
        avos_13 = meses_fracao(max(adm, _inicio_do_ano(sai)), fim_ano)
        v13 = cent(base * avos_13 / 12)
        verbas.append(Verba('decimo_terceiro', '13º salário proporcional', v13,
                            [memo_base, '%d/12 avos no ano de %d (fração de 15 dias conta mês)' % (avos_13, sai.year),
                             '%s x %d / 12' % (brl(base), avos_13)], [LEI['decimo']]))

    # férias proporcionais + 1/3
    if mod['ferias_prop']:
        ini_per = inicio_periodo_ferias(adm, fim_proj)
        avos_f = min(meses_fracao(ini_per, fim_proj), 12)
        vf = cent(base * avos_f / 12)
        terco = cent(vf / 3)
        verbas.append(Verba('ferias_proporcionais', 'Férias proporcionais + 1/3', vf + terco,
                            [memo_base, '%d/12 avos do período aquisitivo iniciado em %s' % (avos_f, ini_per.strftime('%d/%m/%Y')),
                             '%s x %d / 12 = %s' % (brl(base), avos_f, brl(vf)),
                             '1/3 constitucional: %s' % brl(terco)], [LEI['ferias'], LEI['terco']]))

    # férias vencidas (período completo não gozado)
    if ferias_venc:
        vv = cent(base * ferias_venc)
        tv = cent(vv / 3)
        verbas.append(Verba('ferias_vencidas', 'Férias vencidas + 1/3', vv + tv,
                            [memo_base, '%d período(s) vencido(s) x %s = %s' % (ferias_venc, brl(base), brl(vv)),
                             '1/3 constitucional: %s' % brl(tv)], [LEI['ferias_vencidas'], LEI['terco']]))

    # horas extras e reflexos
    he_total = he_dsr = he_13 = he_fer = ZERO
    he_linhas = []
    for item in horas_extras or ():
        ano, mes = competencia_de(item.get('competencia'), 'Competência da hora extra')
        horas = dec(item.get('horas'), 'Horas extras de %s' % item.get('competencia'))
        pct = int(item.get('percentual', 50))
        if pct not in (50, 100):
            raise ErroCalculo('Hora extra: o percentual precisa ser 50 ou 100.')
        feriados = int(item.get('feriados') or 0)
        domingos = domingos_do_mes(ano, mes)
        uteis = dias_do_mes(ano, mes) - domingos - feriados
        if uteis <= 0:
            raise ErroCalculo('Competência %s sem dias úteis com esses domingos e feriados.' % item.get('competencia'))
        valor = cent(horas * base_hora * (UM + Decimal(pct) / 100))
        dsr = cent(valor / uteis * (domingos + feriados))
        he_total += valor
        he_dsr += dsr
        if mod['decimo']:
            he_13 += cent(valor / 12)
        if mod['ferias_prop']:
            he_fer += cent(cent(valor / 12) * 4 / 3)
        he_linhas.append('%s: %s h x %s (valor da hora) x %s = %s' % (
            item.get('competencia'), horas, brl(base_hora), '{:.2f}'.format(UM + Decimal(pct) / 100), brl(valor)))
        he_linhas.append('   DSR: %s / %d dias úteis x %d (domingos e feriados) = %s' % (
            brl(valor), uteis, domingos + feriados, brl(dsr)))
        if not item.get('feriados'):
            pendencias.append('Hora extra de %s: feriados não informados (DSR calculado só com domingos).' % item.get('competencia'))
    if he_linhas:
        verbas.append(Verba('horas_extras', 'Horas extras', he_total,
                            ['Valor da hora = base / %d = %s' % (div, brl(base_hora))] + he_linhas,
                            [LEI['he']]))
        verbas.append(Verba('dsr_horas_extras', 'DSR sobre horas extras', he_dsr,
                            ['Soma dos DSR de cada mês listado'], [LEI['dsr']]))
        if he_13:
            verbas.append(Verba('reflexo_13_horas_extras', '13º sobre horas extras', he_13,
                                ['Cada mês listado contribui com 1/12 do seu valor'], [LEI['decimo']]))
        if he_fer:
            verbas.append(Verba('reflexo_ferias_horas_extras', 'Férias + 1/3 sobre horas extras', he_fer,
                                ['Cada mês contribui com 1/12, mais 1/3 constitucional'], [LEI['ferias'], LEI['terco']]))

    # adicional noturno
    noturno_total = ZERO
    noturno_linhas = []
    for item in noturnas or ():
        ano, mes = competencia_de(item.get('competencia'), 'Competência do noturno')
        horas = dec(item.get('horas'), 'Horas noturnas de %s' % item.get('competencia'))
        reduzidas = horas * 60 / T.NOTURNO_MINUTOS_HORA
        valor = cent(reduzidas * base_hora * T.NOTURNO_ADICIONAL)
        noturno_total += valor
        noturno_linhas.append('%s: %s h reais = %s h reduzidas x %s x 20%% = %s' % (
            item.get('competencia'), horas, '{:.2f}'.format(reduzidas), brl(base_hora), brl(valor)))
    if noturno_linhas:
        verbas.append(Verba('adicional_noturno', 'Adicional noturno', noturno_total, noturno_linhas, [LEI['noturno']]))
        pendencias.append('Reflexos do adicional noturno (DSR, 13º, férias) não calculados.')

    # intervalo intrajornada não concedido
    intra_total = ZERO
    if intrajornada:
        dias_i = int(intrajornada.get('dias') or 0)
        minutos = dec(intrajornada.get('minutos_por_dia'), 'Minutos de intervalo por dia', padrao='0')
        if dias_i > 0 and minutos > 0:
            horas_i = Decimal(dias_i) * minutos / 60
            intra_total = cent(horas_i * base_hora * (UM + T.INTRAJORNADA_ADICIONAL))
            verbas.append(Verba('intervalo_intrajornada', 'Intervalo intrajornada não concedido', intra_total,
                                ['%d dia(s) x %s min = %s h' % (dias_i, minutos, '{:.2f}'.format(horas_i)),
                                 'Hora x 1,5 (valor da hora %s)' % brl(base_hora)], [LEI['intra']]))
            pendencias.append('Reflexos do intervalo intrajornada não calculados.')

    # adicionais de periculosidade ou insalubridade, pelo contrato inteiro
    meses_contrato = meses_fracao(adm, sai)
    adic_mensal = ZERO
    adic_nome = ''
    if periculosidade:
        adic_mensal = cent(sal * T.PERICULOSIDADE)
        adic_nome = 'Adicional de periculosidade (30%)'
        memo_adic = ['30%% de %s (salário sem variáveis) = %s por mês' % (brl(sal), brl(adic_mensal))]
        base_legal_adic = [LEI['peric']]
    elif grau:
        if ano_sm is None:
            raise ErroCalculo('Insalubridade: informe o ano do salário mínimo (a base muda de ano para ano).')
        sm = T.valor_do_ano('salario_minimo', ano_sm)
        aviso_sm = T.aviso_conferencia('salario_minimo', ano_sm)
        if aviso_sm:
            pendencias.append(aviso_sm)
        adic_mensal = cent(sm * grau / 100)
        adic_nome = 'Adicional de insalubridade (%d%%)' % grau
        memo_adic = ['%d%% de %s (salário mínimo de %s) = %s por mês' % (grau, brl(sm), ano_sm, brl(adic_mensal))]
        base_legal_adic = [LEI['insal']]
        pendencias.append('Insalubridade usa o salário mínimo do ano %s para todo o período. Conferir se houve '
                          'mudança de base no contrato.' % ano_sm)
    adic_total = cent(adic_mensal * meses_contrato)
    adic_13 = cent(adic_total / 12) if (adic_total and mod['decimo']) else ZERO
    adic_fer = cent(cent(adic_total / 12) * 4 / 3) if (adic_total and mod['ferias_prop']) else ZERO
    if adic_total:
        verbas.append(Verba('adicional_contrato', adic_nome + ' no contrato', adic_total,
                            memo_adic + ['%s x %d meses de contrato' % (brl(adic_mensal), meses_contrato)],
                            base_legal_adic))
        if adic_13:
            verbas.append(Verba('reflexo_13_adicional', '13º sobre o adicional', adic_13,
                                ['Total do adicional / 12'], [LEI['decimo']]))
        if adic_fer:
            verbas.append(Verba('reflexo_ferias_adicional', 'Férias + 1/3 sobre o adicional', adic_fer,
                                ['Total do adicional / 12, mais 1/3'], [LEI['ferias'], LEI['terco']]))
        pendencias.append('Adicional de periculosidade/insalubridade não entrou na base de saldo, aviso, 13º e férias '
                          'da rescisão (só como linha própria). Conferir se foi pago na folha.')

    # outras verbas informadas pelo usuário (ex.: 13º de anos anteriores)
    outras_fgts = ZERO
    for i, o in enumerate(outras_verbas or ()):
        desc = str(o.get('descricao') or 'Outra verba').strip()[:120]
        valor = dec(o.get('valor'), 'Valor de %s' % desc)
        verbas.append(Verba('outra_%d' % (i + 1), desc, valor, ['Valor informado pelo usuário (conferir a fonte)'], []))
        if o.get('fgts'):
            outras_fgts += valor
    if outras_verbas:
        pendencias.append('Outras verbas entram como informadas. Conferir a fonte de cada valor.')

    # FGTS do contrato, com 8%
    aliq = T.ALIQUOTA_FGTS
    comp_fgts = [
        ('salários do contrato', cent(aliq * base * meses_contrato)),
        ('13º sobre salários do contrato', cent(aliq * cent(base * meses_contrato / 12))),
        ('aviso prévio indenizado', cent(aliq * aviso_valor)),
        ('horas extras, DSR e 13º sobre horas extras', cent(aliq * (he_total + he_dsr + he_13))),
        ('adicional noturno e intrajornada', cent(aliq * (noturno_total + intra_total))),
        ('adicionais de contrato e 13º sobre eles', cent(aliq * (adic_total + adic_13))),
        ('outras verbas marcadas como FGTS', cent(aliq * outras_fgts)),
    ]
    fgts_devido = soma(v for _, v in comp_fgts)
    if fgts_depositado in (None, ''):
        dep = ZERO
        pendencias.append('FGTS depositado não informado: o cálculo considera zero. Conferir o extrato da Caixa.')
    else:
        dep = dec(fgts_depositado, 'FGTS depositado')
    diferenca = cent(max(fgts_devido - dep, ZERO))
    memo_fgts = ['%s: %s' % (nome, brl(v)) for nome, v in comp_fgts if v]
    memo_fgts.append('Total devido: %s; depositado: %s' % (brl(fgts_devido), brl(dep)))
    fgts_itens = [Verba('fgts_diferenca', 'FGTS a depositar (diferença)', diferenca, memo_fgts, [LEI['fgts']])]
    multa = cent(mod['multa'] * fgts_devido)
    if multa:
        fgts_itens.append(Verba('multa_fgts', 'Multa do FGTS (%d%%)' % int(mod['multa'] * 100), multa,
                                ['%d%% x %s (FGTS total devido)' % (int(mod['multa'] * 100), brl(fgts_devido))],
                                [LEI['multa_484a'] if modalidade == 'acordo_484a' else LEI['multa']]))
    pendencias.extend([
        'Valores brutos: sem INSS e IRRF, sem correção monetária e sem juros de mora.',
        'Horas de espera do motorista, descanso interjornada e 35 horas de descanso em viagens longas não calculados.',
        'Prescrição e prazos não avaliados nesta conta.',
        'Média de variáveis informada como valor mensal fixo; sem histórico mês a mês.',
    ])
    if modalidade == 'justa_causa':
        pendencias.append('Justa causa: 13º e férias proporcionais não são devidos; 13º vencido de anos anteriores só '
                          'entra se informado em outras verbas.')

    verbas_total = soma(v.valor for v in verbas)
    fgts_total = soma(v.valor for v in fgts_itens)
    geral = cent(verbas_total + fgts_total)
    resumo = {
        'modalidade': mod['rotulo'], 'admissao': adm.isoformat(), 'saida': sai.isoformat(),
        'data_fim_projetada': fim_proj.isoformat(), 'anos_completos': anos, 'aviso_dias': str(aviso_dias),
        'meses_contrato': meses_contrato, 'base': str(cent(base)), 'valor_hora': str(base_hora),
    }
    fontes = [LEI['saldo'], LEI['aviso'], LEI['decimo'], LEI['ferias'], LEI['fgts'], LEI['multa']]
    return resultado_padrao(
        'Verbas rescisórias (%s)' % mod['rotulo'], verbas + fgts_itens, pendencias,
        {'verbas': verbas_total, 'fgts': fgts_total, 'geral': geral}, resumo, fontes)


def _txt_dias(d):
    return str(int(d)) if d == int(d) else '{:.1f}'.format(d)


def _inicio_do_ano(d):
    return d.replace(month=1, day=1)


def _fim_do_ano(d):
    return d.replace(month=12, day=31)
