# -*- coding: utf-8 -*-
"""Contagem de prazos (TJSP, TRT2, TRF3) conferida a mao. Offline: sem DJEN, sem Infinitum, sem IA.

Cada caso traz a conta feita a mao (dias uteis, recesso 20/12-20/01, feriados nacionais) e o resultado
esperado. Feriados estaduais e municipais de SP ainda nao entram na contagem (calendario do tribunal
pendente): os casos abaixo evitam essas datas de proposito.

    python testes/teste_prazos_infinitum.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _apoio import ok, fim  # noqa: E402  (ajusta o sys.path do backend)

from app.controladoria_motor import prazos_tribunal as PT  # noqa: E402

HOJE = '2026-12-23'


def calc(disp, dias, tribunal, orgao='Vara Civel', classe=''):
    return PT.calcular(disp, dias, tribunal, orgao=orgao, classe=classe, comarca='', hoje=HOJE)


print('Contagem a mao (8+ casos)')

# 1. Segunda 02/03/2026, sem feriado. Publicacao 03/03 (ter); inicio 04/03 (qua).
#    15 dias uteis: 04,05,06,09,10,11,12,13,16,17,18,19,20,23,24 -> termo 24/03 (ter).
#    Interno = 22/03 (dom) -> 21/03 (sab) -> 20/03 (sex).
r = calc('2026-03-02', 15, 'TJSP')
ok(r['publicacao'] == '2026-03-03' and r['inicio_contagem'] == '2026-03-04', 'civel: publicacao 03/03 e inicio 04/03')
ok(r['termo_final'] == '2026-03-24', 'civel 15 dias uteis a partir de 04/03 -> termo 24/03/2026')
ok(r['vencimento_interno'] == '2026-03-20', 'interno = termo - 2 (22/03 dom) recua para sexta 20/03')

# 2. Quinta 17/12/2026 -> publicacao 18/12 (sex). Inicio: 19/12 a 20/01 suspensos -> 21/01/2027 (qui).
#    2 dias uteis: 21/01 e 22/01 -> termo 22/01/2027. Interno 20/01/2027 (qua, expediente normal).
r = calc('2026-12-17', 2, 'TJSP')
ok(r['publicacao'] == '2026-12-18' and r['inicio_contagem'] == '2027-01-21', 'recesso: inicio so em 21/01/2027')
ok(r['termo_final'] == '2027-01-22', 'recesso: 2 dias uteis a partir de 21/01 -> termo 22/01/2027')
ok(r['vencimento_interno'] == '2027-01-20', 'recesso: interno 20/01/2027 (suspensao nao tira expediente)')

# 3. Quarta 16/12/2026 -> publicacao 17/12 (qui). Inicio 18/12 (sex, ultimo dia util antes do recesso).
#    3 dias uteis: 18/12 (1); 19 sab, 20-31 suspensos, 01/01 a 20/01 suspensos; 21/01 (2); 22/01 (3) -> termo 22/01/2027.
r = calc('2026-12-16', 3, 'TRT2', orgao='1a Vara do Trabalho de Sao Paulo', classe='ATOrd')
ok(r['inicio_contagem'] == '2026-12-18', 'trabalhista: 18/12 e o inicio (ultimo dia antes do recesso)')
ok(r['termo_final'] == '2027-01-22', 'trabalhista: 3 dias uteis atravessando o recesso -> termo 22/01/2027')
ok(r['ramo'] == 'trabalhista' and 'CLT art. 775' in r['fundamento'], 'trabalhista: fundamento CLT art. 775')

# 4. Sexta 17/04/2026: pula o feriado nacional de 21/04 (terca) no inicio.
#    Disponibilizacao 17/04/2026 (sex) -> publicacao 20/04 (seg); inicio: 21/04 e feriado -> 22/04 (qua).
#    4 dias uteis: 22(1), 23(2), 24(3), 27(4) -> termo 27/04. Interno 25/04 (sab) -> 24/04 (sex).
r = calc('2026-04-17', 4, 'TJSP')
ok(r['inicio_contagem'] == '2026-04-22', 'feriado Tiradentes 21/04 pulado no inicio')
ok(r['termo_final'] == '2026-04-27', 'feriado no meio: termo 27/04/2026')
ok(r['vencimento_interno'] == '2026-04-24', 'interno 24/04 (25/04 sab)')

# 5. Disponibilizacao 29/10/2026 (qui). Publicacao 30/10 (sex). Inicio: 02/11 (Finados, feriado) -> 03/11 (ter).
#    5 dias uteis: 03(1), 04(2), 05(3), 06(4), 09(5) -> termo 09/11 (seg). Interno 07/11 (sab) -> 06/11 (sex).
r = calc('2026-10-29', 5, 'TRF3', orgao='2a Vara Federal de Sao Paulo')
ok(r['inicio_contagem'] == '2026-11-03', 'Finados 02/11 pulado no inicio (federal)')
ok(r['termo_final'] == '2026-11-09', 'federal: 5 dias uteis -> termo 09/11/2026')
ok(r['vencimento_interno'] == '2026-11-06', 'interno 06/11 (07/11 sab)')

# 6. Quarta 18/11/2026 -> publicacao 19/11 (qui). Inicio: 20/11 (Consciencia Negra, nacional) -> 23/11 (seg).
#    2 dias uteis: 23(1), 24(2) -> termo 24/11. Interno 22/11 (dom) -> 20/11 e feriado -> 19/11 (qui).
r = calc('2026-11-18', 2, 'TJSP')
ok(r['inicio_contagem'] == '2026-11-23', 'Consciencia Negra 20/11 pulada no inicio')
ok(r['termo_final'] == '2026-11-24', 'Consciencia Negra: termo 24/11/2026')
ok(r['vencimento_interno'] == '2026-11-19', 'interno recua da sexta feriada 20/11 e do domingo: 19/11')

# 7. Quinta 10/12/2026 -> publicacao 11/12 (sex). Inicio 14/12 (seg). 5 dias uteis: 14..18/12 -> termo 18/12.
#    Interno 16/12 (qua). Fora do recesso, sem feriado.
r = calc('2026-12-10', 5, 'TJSP')
ok(r['inicio_contagem'] == '2026-12-14' and r['termo_final'] == '2026-12-18', 'antes do recesso: termo 18/12/2026')
ok(r['vencimento_interno'] == '2026-12-16', 'antes do recesso: interno 16/12/2026')

# 8. Quarta 02/12/2026 -> publicacao 03/12 (qui). Inicio 04/12 (sex). 6 dias uteis: 04(1), 07(2), 08(3), 09(4),
#    10(5), 11(6) -> termo 11/12. Interno 09/12 (qua). Sem feriado nacional no intervalo.
r = calc('2026-12-02', 6, 'TRT2', orgao='3a Vara do Trabalho de Sao Paulo')
ok(r['termo_final'] == '2026-12-11', 'trabalhista 6 dias uteis em dezembro -> termo 11/12/2026')
ok(r['vencimento_interno'] == '2026-12-09', 'trabalhista: interno 09/12/2026')

print('Avisos de calendario')

# 9. TJSP, TRT2 e TRF3 estao sem datas cadastradas: todo prazo sai com aviso de conferir.
for tri in ('TJSP', 'TRT2', 'TRF3'):
    r = calc('2026-03-02', 15, tri)
    ok(any('NAO cadastrado' in a for a in r['avisos']), '%s sem calendario gera aviso de conferir' % tri)

# 10. Prazo nao identificado no texto nao chuta numero.
r = PT.calcular('2026-03-02', None, 'TJSP', orgao='Vara Civel', hoje=HOJE)
ok(r.get('pendente_dias') is True and r['termo_final'] is None, 'sem numero de dias: prazo pendente, sem termo')

print('Prazo ja vencido')
r = calc('2026-01-05', 5, 'TJSP')
ok(any('JA PASSOU' in a for a in r['avisos']), 'termo ja passado aparece como aviso urgente')

fim()
