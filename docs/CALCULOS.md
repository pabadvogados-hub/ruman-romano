# Cálculos por área (C4)

Estimativas para conferir no PJe-Calc. Nada é gravado nem enviado. Não é valor prometido ao cliente.

## Onde está

| Peça | Arquivo |
| --- | --- |
| Rotas (login obrigatório) | `SISTEMA/backend/app/routers/calculos.py` |
| Motor (puro, sem banco, sem rede, sem IA) | `SISTEMA/backend/app/calculos_motor/` |
| Tela | `SISTEMA/frontend/dist/calculos.js` (menu "Cálculos por área" ou `#calculos`) |
| Testes offline | `testes/teste_calculos.py` (109 verificações, contas feitas à mão) |

Motor:
- `base.py`: Decimal, arredondamento em centavo, fração de 15 dias, memória (`Verba`) e formato único de resultado.
- `tabelas.py`: salário mínimo, teto do INSS e alíquotas, cada valor com vigência, fonte e `conferido`.
- `trabalhista.py`: saldo, aviso proporcional, 13º, férias + 1/3, férias vencidas, FGTS e multa, horas extras com DSR e reflexos, noturno, intrajornada, adicional de periculosidade ou insalubridade.
- `bancario.py`: Price, taxa contratada por bisseção, taxa média informada ou lida da série SGS, diferença e saldo.
- `maternidade.py`: período, parcelas e valor por categoria (empregada, avulsa, doméstica, contribuinte individual/MEI, facultativa, segurada especial), adoção e prorrogação.
- `planilha.py`: .xlsx com abas Resumo, Memoria e Pendencias.

## Rotas

Todas exigem login (`deps.usuario_atual`). Nenhuma grava nem envia.

| Método | Rota | Uso |
| --- | --- | --- |
| GET | `/api/calculos/tabelas` | valores, vigência, fonte e status de conferência |
| POST | `/api/calculos/trabalhista` | rescisão e verbas, por modalidade de saída |
| POST | `/api/calculos/bancario` | revisional (indício) |
| POST | `/api/calculos/maternidade` | salário-maternidade por categoria |

`?planilha=1` em qualquer POST devolve o .xlsx em vez do JSON.

Campo `origem`: `interno` (padrão) ou `landing`. Com `landing` a resposta traz `mensagem_cliente`, um texto
sem valor. Em qualquer caso, `pode_mostrar_ao_cliente` vem `false`.

Dinheiro entra em texto (`"1500,00"` ou `"1500.00"`). Número em float é recusado com 422, porque perde centavo.

## Regras de cálculo

- Base de saldo, aviso, 13º, férias e FGTS = salário + média de variáveis.
- Fração de 15 dias ou mais conta mês inteiro.
- Aviso indenizado: 30 + 3 dias por ano completo, até 90. Conta como tempo de contrato, então 13º e férias
  vão até a data projetada.
- Modalidades: `sem_justa_causa` e `rescisao_indireta` (aviso integral, multa 40%); `acordo_484a` (aviso pela metade,
  multa 20%); `pedido_demissao` e `termino_prazo` (sem aviso, sem multa); `justa_causa` (só saldo e férias vencidas).
- Hora extra: valor da hora = (salário + variáveis) / divisor (220 por padrão). DSR = valor / dias úteis x (domingos
  + feriados). 13º e férias sobre HE: cada mês contribui com 1/12.
- Adicional de periculosidade (30% do salário sem variáveis) ou insalubridade (grau x salário mínimo do ano informado):
  linha própria pelo contrato inteiro, com 13º e férias sobre ele. Não entra na base de saldo e aviso.
- FGTS: 8% sobre salários e 13º do contrato, aviso, HE com reflexos, noturno, intrajornada e adicionais.
  Multa sobre o FGTS total devido.
- Bancário: taxa contratada = taxa que iguala o valor financiado (mais tarifas) às parcelas. Parcela revisada com a taxa
  média. Diferença nunca negativa: quando não há diferença, a tela diz "sem indício".
- Maternidade: 120 dias começando até 28 dias antes do parto (Lei 8.213, art. 71, texto lido); prorrogação de
  60 dias só para empregada de empresa cidadã (Lei 11.770/2008, não lida).
  Adoção: 120 dias para qualquer idade da criança (Lei 8.213, art. 71-A, redação da Lei 12.873/2013, texto lido),
  pago diretamente pelo INSS. A faixa antiga de 120/60/30 dias por idade saiu do cálculo: não está no texto lido.
  Piso de um salário mínimo; teto do INSS limita a parte paga pelo INSS na empregada e a base do contribuinte individual.
  Carência: 10 contribuições mensais para contribuinte individual e facultativa (Lei 8.213, art. 25, III); sem carência
  para empregada, avulsa e doméstica (art. 26, VI). O sistema não verifica carência; aparece como pendência.

## Tabelas e anos sem valor

`calculos_motor/tabelas.py` traz salário mínimo de 2023 a 2026 e teto do INSS de 2023 a 2026. Ano fora da tabela dá
erro com a mensagem "não está na tabela do sistema". Nunca se chuta valor.

- Salário mínimo: 2024 (Decreto 11.864/2023), 2025 (Decreto 12.342/2024) e 2026 (Decreto 12.797/2025) estão
  `conferido: True`, lidos no Planalto. 2023 tem dois valores no ano (R$ 1.302,00 até 30/04 e R$ 1.320,00 a partir de
  01/05): quem chama tem de informar o mês; sem o mês o sistema dá erro. Os valores de 2023 estão `conferido: False`.
- Teto do INSS: todos `conferido: False`. Os de 2023 a 2025 não foram lidos em portaria; o de 2026 (R$ 8.475,55)
  vem de fonte secundária. Sai como pendência no cálculo.
- Quando um valor usado não está conferido, o resultado traz a pendência "... usado sem conferência no ato oficial".
  Para usar em petição, conferir o ato, trocar o flag e registrar a fonte em `docs/FONTES.md`.

## Pendências que o sistema não calcula

O resultado lista as pendências de cada conta. Em geral:
- INSS, IRRF, correção monetária, juros de mora, prescrição.
- Horas de espera do motorista, descanso interjornada e 35 horas de descanso (viagens longas).
- Reflexos do adicional noturno e da intrajornada.
- Verbas de anos anteriores (13º e férias vencidas de outros anos) só entram se informadas.
- Qualidade de segurada e carência (maternidade).
- Insalubridade usa um único salário mínimo para o período todo.
- Multa do art. 477, § 8º da CLT (atraso no pagamento da rescisão) e a regra do art. 467 (50% das verbas
  incontroversas, quando há controvérsia na Justiça): não calculadas. O texto do 467 foi lido; o cálculo não existe.
- Férias: a regra da férias concedidas fora do prazo (art. 137, em dobro) não é calculada.

## Bancário: fonte da taxa

Informe a taxa média (% ao mês) com a fonte, ou o código da série SGS e a data da contratação. Com série, o
sistema lê o último valor até a data, em `api.bcb.gov.br`. Falha de rede vira erro claro; não há taxa inventada.
Conferir a unidade da série (ao mês) e a modalidade (pessoa física, mesma linha de crédito).
A série precisa ser de taxa mensal. A série 432 (Selic meta) é anual e não serve para isso.

## Como testar

```
python -X utf8 testes/teste_calculos.py
```

Roda em cerca de 15 segundos, sem rede e sem IA. As contas esperadas estão escritas em cada caso do teste.

## Limites deste módulo

- Não há cálculo final de rescisão nem de benefício. É estimativa para conferência.
- As citações legais: parte lida no texto oficial (CLT arts. 71, § 4º, 73, 130, 146, 192, 193, 467; art. 477, § 8º só
  em parte; Lei 8.036
  arts. 15 e 18, § 1º; Lei 12.506; Lei 8.213 arts. 25, 26, 71 e 71-A; Lei 4.090 arts. 1 e 3). O resto segue sem
  conferência (ver `docs/FONTES.md`) e `fontes_status` na resposta diz isso.
- A tela não grava histórico do cálculo.
