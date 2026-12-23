# Fontes conferidas (leis, prazos, valores, calendários)

Consultas feitas em 23/12/2026. Cada linha diz o que foi afirmado, onde, quando, um trecho curto e a situação.

- **Confirmado**: o texto do ato oficial (planalto.gov.br, oab.org.br, cartaz oficial do tribunal) foi lido. Quando
  a leitura veio por ferramenta de resumo, a transcrição não é literal: conferir a palavra exata antes de citar em peça.
- **Não confirmado**: só fonte secundária (blog, site de calculadora, notícia), página oficial fora do ar, ou
  texto truncado. O valor ou a regra continua marcada no sistema, e o sistema avisa.

Nada aqui é parecer jurídico. Calendário e prazo se conferem no ato do tribunal no dia do uso.

## 1. Prazos processuais

| Afirmação | Endereço | Trecho curto | Situação |
| --- | --- | --- | --- |
| Busca e apreensão do DL 911/1969 pode ser decidida em plantão; liminar | https://www.planalto.gov.br/ccivil_03/decreto-lei/1965-1988/del0911.htm | "podendo ser apreciada em plantão judiciário" | Confirmado |
| DL 911, art. 3º, § 1º: cinco dias após executada a liminar, consolidação da propriedade | mesmo | "Cinco dias após executada a liminar" | Confirmado |
| DL 911, art. 3º, § 2º: pagamento integral dentro desse prazo devolve o bem | mesmo | "poderá pagar a integralidade da dívida pendente" | Confirmado |
| DL 911, art. 3º, § 3º: resposta em quinze dias da execução da liminar | mesmo | "apresentará resposta no prazo de quinze dias da execução da liminar" | Confirmado |
| Endereço https://www.planalto.gov.br/ccivil_03/decreto-lei/del0911.htm (sem o subdiretório 1965-1988) | https://www.planalto.gov.br/ccivil_03/decreto-lei/del0911.htm | HTTP 404 em duas consultas | Endereço errado; o correto é o da primeira linha da seção |
| CPC art. 219: prazo em dias conta só dias úteis | https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2015/lei/L13105compilada.htm | "computar-se-ão somente os dias úteis" | Confirmado |
| CPC art. 220, caput: suspensão de 20/12 a 20/01, inclusive | mesmo | "Suspende-se o curso do prazo processual nos dias compreendidos entre 20 de dezembro e 20 de janeiro, inclusive." | Confirmado |
| CPC art. 220, § 1º: juízes e advogados públicos atuam no período, ressalvados férias e feriados legais | mesmo | "exercerão suas atribuições durante o período previsto no caput" | Confirmado |
| CPC art. 335, caput: contestação em 15 dias | mesmo | "no prazo de 15 (quinze) dias, cujo termo inicial será a data" | Confirmado (em dias úteis, pelo art. 219) |
| CPC art. 915: embargos à execução em 15 dias | mesmo | página truncada antes do livro da execução | Não confirmado (citado em `catalogo_atos.json`) |
| CLT art. 775: prazos processuais em dias úteis (Lei 13.467/2017) | secundárias: legjur.com, vLex, JusDocs | redação citada por três sites | Não confirmado no Planalto (CLT compilada truncada em art. 682) |
| CLT art. 775-A: suspensão de 20/12 a 20/01 (Lei 13.545/2017, segundo LegJur) | https://www.legjur.com/legislacao/art/dcl_00054521943-775-A | "suspendem o curso do prazo processual de 20 de dezembro a 20 de janeiro" | Não confirmado no Planalto |
| Justiça do Trabalho suspende também 21 e 22/01/2027 (ato nacional TST/CSJT; TRT2 Portaria GP/CR 30/2026) | TRT4 (trt4.jus.br, notícia de recesso); busca de fontes secundárias | "21 e 22 de janeiro de 2027" | Não confirmado. Não aplicado no código: a contagem fica mais cedo (lado seguro) |
| Feriados nacionais fixos usados (inclui Consciência Negra 20/11 desde 2024) | código `feriados.py` | lista do código | Não confirmado na lei (Lei 14.759/2023 não lida) |

## 2. Calendário forense

| Afirmação | Endereço | Trecho curto | Situação |
| --- | --- | --- | --- |
| TJSP 2027: feriados, suspensões e recesso (cartaz oficial, citando o Provimento CSM 2.850/2026) | https://www.tjsp.jus.br//Download/PrimeiraInstancia/Cartazes/Calendario-2027-acessivel-v3.pdf (linkado em https://www.tjsp.jus.br/) | Carnaval 8 e 9/02; Cinzas 10/02 (horário diferenciado); Endoenças 25/03; Corpus-Christi 27/05; suspensão 28/05, 06/09, 11/10, 01/11; Dia da Justiça 08/12; Dia do Servidor 28/10 sem marca de suspensão; recesso 20 a 31/12 e 1º a 6/01 | Confirmado no cartaz (texto extraído do PDF). Provimento CSM 2.850/2026 (DJE 17/11/2026) NÃO lido |
| TJSP 2027: Data Magna do Estado 09/07 | mesmo cartaz | "9 – Data Magna do Estado de SP" | Confirmado (já era UF SP no código) |
| TJSP 2026: suspensões 20/04, 05/06, 10/07, 07/12 e recesso 20 a 31/12 (Provimento CSM 2.813/2025) | blogs e calculadoras (busca) | "não há expediente em 20/04, 05/06, 10/07 e 07/12 de 2026" | Não confirmado. Não cadastrado |
| TRT2 2026: Portaria GP 50/2025 (02/10/2025) | AASP e calculadoras (busca); basis.trt2.jus.br | calendário 2026 | Não confirmado. Não cadastrado |
| TRT2 2027: Portaria GP 19/2026 (12/08/2026, DEJT 14/08/2026) | https://basis.trt2.jus.br/handle/123456789/18580 (retornou HTTP 403) | Corpus Christi 27/05/2027: fontes divergem | Não confirmado. Não cadastrado |
| TRF3 2026: Portaria CATRF3R 48/2025 (29/08/2025), alterada pela 58/2026 | https://web.trf3.jus.br/atos-normativos/atos-normativos-dir/Conselho%20de%20Administra%C3%A7%C3%A3o/Portarias/2025/Portaria0048.htm (listado em busca) e calendário PDF do site do TRF3 (sem resposta na consulta) | "não haverá expediente nos dias 20 de abril e 05 de junho de 2026" (secundária) | Não confirmado. Não cadastrado |
| TRF3 2027: Portaria CATRF3R 59/2026 (27/08/2026) | https://www.trf3.jus.br/documentos/seju/Feriados/2027/Portaria_CATRF3R_13451408.pdf (sem resposta na consulta) | 28/05, 06/09 e 11/10 sem expediente (art. 2º, segundo fontes); Diário e PDF divergem no art. 1º | Não confirmado. Não cadastrado |

## 3. Salário mínimo e teto do INSS

| Afirmação | Endereço | Trecho curto | Situação |
| --- | --- | --- | --- |
| Salário mínimo 2026 = R$ 1.621,00 (Decreto 12.797, de 23/12/2025, art. 1º) | https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/decreto/d12797.htm | "A partir de 1º de janeiro de 2026, o valor do salário mínimo será de R$ 1.621,00" | Confirmado |
| Salário mínimo 2025 = R$ 1.518,00 (Decreto 12.342, de 30/12/2024, art. 1º) | https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2024/decreto/d12342.htm | "A partir de 1º de janeiro de 2025 ... R$ 1.518,00" | Confirmado |
| Salário mínimo 2024 = R$ 1.412,00 (Decreto 11.864, de 27/12/2023, art. 1º) | https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2023/decreto/d11864.htm | "A partir de 1º de janeiro de 2024 ... R$ 1.412,00" | Confirmado |
| Salário mínimo 2023: R$ 1.302,00 de janeiro a abril; R$ 1.320,00 a partir de 01/05/2023 | notícias: Agência Brasil (mai/2023, "entra em vigor nesta segunda") e Exame; ato: MP 1.143/2022 e MP 1.172/2023 (lei de conversão citada por busca, número não confirmado) | "entra em vigor nesta segunda" | Não confirmado no ato. Sistema pede o mês para 2023 |
| Teto do INSS 2026 = R$ 8.475,55 (Portaria Interministerial MPS/MF 13, de 09/01/2026, art. 2º) | fontes secundárias (blogs e calculadoras, busca) | "R$ 8.475,55" | Não confirmado. Sai como pendência |
| Teto do INSS 2025 = R$ 8.157,41; 2024 = R$ 7.786,02; 2023 = R$ 7.507,49 | portarias MPS/MF de cada ano; não lidas | valores citados em sites | Não confirmado |

## 4. Trabalhista e previdenciário (textos lidos)

| Afirmação | Endereço | Trecho curto | Situação |
| --- | --- | --- | --- |
| FGTS: 8% sobre a remuneração (Lei 8.036, art. 15) | https://www.planalto.gov.br/ccivil_03/leis/l8036consol.htm | "a importância correspondente a 8% (oito por cento) da remuneração paga ou devida" | Confirmado |
| Multa de 40% do FGTS na dispensa sem justa causa (Lei 8.036, art. 18, § 1º) | mesmo | "importância igual a quarenta por cento do montante de todos os depósitos" | Confirmado |
| Acordo (CLT 484-A, I): aviso pela metade e indenização do FGTS pela metade | https://www.planalto.gov.br/ccivil_03/decreto-lei/del5452compilado.htm (CLT compilada, parte do art. 484-A) | "por metade: o aviso prévio, se indenizado" e "a indenização sobre o saldo do FGTS" | Confirmado (20% = metade de 40%) |
| Aviso prévio: 30 dias, mais 3 por ano, até 90 (Lei 12.506/2011, art. 1º e parágrafo único) | https://www.planalto.gov.br/ccivil_03/_ato2011-2014/2011/lei/l12506.htm | "será concedido na proporção de 30 (trinta) dias" e "3 (três) dias por ano ... total de até 90" | Confirmado |
| Adicional noturno: 20% e hora noturna de 52 min 30 s (CLT 73, caput e § 1º) | CLT compilada, início do texto | "acréscimo de 20 % ... pelo menos" e "computada como de 52 minutos e 30 segundos" | Confirmado |
| Intervalo intrajornada não concedido: acréscimo de 50% (CLT 71, § 4º, Lei 13.467/2017) | CLT compilada | "acréscimo de 50% (cinquenta por cento)" | Confirmado (Súmula 437 do TST não lida) |
| Insalubridade: 40%, 20% ou 10% do salário mínimo (CLT 192) | CLT compilada | "40% (quarenta por cento), 20% (vinte por cento) e 10% (dez por cento) do salário-mínimo da região" | Confirmado (Súmula Vinculante 4 não lida) |
| Periculosidade: 30% sobre o salário sem gratificações (CLT 193, § 1º) | CLT compilada | "um adicional de 30% (trinta por cento) sobre o salário" | Confirmado (Lei 12.740/2012 não lida) |
| Férias: direito a cada 12 meses de vigência (CLT 130, caput) | CLT compilada | "Após cada período de 12 (doze) meses de vigência do contrato" | Confirmado (proporções e 1/3 não lidos) |
| Férias vencidas na cessação: remuneração simples ou em dobro (CLT 146, caput) | CLT compilada | "será devida ao empregado a remuneração simples ou em dobro" | Confirmado (caput) |
| Férias concedidas fora do prazo: pagamento em dobro (CLT 137, caput) | CLT compilada | "o empregador pagará em dobro a respectiva remuneração" | Confirmado |
| Verba incontroversa na rescisão com controvérsia: 50% a mais se não paga (CLT 467) | CLT compilada | "havendo controvérsia sobre o montante das verbas rescisórias" (resto não transcrito) | Confirmado em resumo; cálculo não implementado |
| Multa do art. 477, § 8º: atraso no pagamento da rescisão | CLT compilada | "sujeitará o infrator à multa de 160 BTN" (redação antiga) e multa em favor do empregado equivalente ao seu salário | Parcial: redação atual não confirmada; cálculo não implementado |
| 13º salário: gratificação de dezembro (Lei 4.090/1962, art. 1º, caput) | https://www.planalto.gov.br/ccivil_03/leis/l4090.htm | "No mês de dezembro de cada ano ... uma gratificação salarial" | Confirmado (texto do caput) |
| 13º na rescisão sem justa causa: sobre a remuneração do mês da rescisão (Lei 4.090, art. 3º) | mesmo | "calculada sobre a remuneração do mês da rescisão" | Confirmado |
| Fração de 15 dias conta como mês (Lei 4.090, § 2º do art. 1º) | mesmo | (resumo da leitura) | Parcial: conferir o texto literal. Antes o código citava Lei 4.749/1965, que não foi lida |
| Lei 4.749/1965, Súmula 171, Súmula 172 do TST, Lei 605/1949, Lei 12.740/2012, Súmula Vinculante 4 | não lidos | - | Não confirmado |

## 5. Salário-maternidade

| Afirmação | Endereço | Trecho curto | Situação |
| --- | --- | --- | --- |
| Benefício de 120 dias, início até 28 dias antes do parto (Lei 8.213, art. 71) | https://www.planalto.gov.br/ccivil_03/leis/l8213cons.htm | "durante 120 (cento e vinte) dias, com início no período entre 28 (vinte e oito) dias antes do parto" | Confirmado |
| Adoção: 120 dias para qualquer idade (Lei 8.213, art. 71-A, caput, redação da Lei 12.873/2013) | mesmo | "é devido salário-maternidade pelo período de 120 (cento e vinte) dias" | Confirmado. As faixas de 120/60/30 por idade são de redação anterior e saíram do código |
| Adoção paga diretamente pela Previdência (Lei 8.213, art. 71-A, § 1º) | mesmo | "será pago diretamente pela Previdência Social" (redação anterior, numerada hoje como § 1º) | Confirmado em resumo |
| Carência de 10 contribuições mensais para contribuinte individual, facultativa e especial (Lei 8.213, art. 25, III) | mesmo | "10 (dez) contribuições mensais" | Confirmado (o inciso cita os incisos V e VII do art. 11 e o art. 13) |
| Sem carência para empregada, avulsa e doméstica (Lei 8.213, art. 26, VI) | mesmo | "salário-maternidade para as seguradas empregada, trabalhadora avulsa e empregada doméstica" | Confirmado |
| Empregada: 120 dias de licença, sem prejuízo do emprego (CLT 392, caput) | https://www.planalto.gov.br/ccivil_03/decreto-lei/del5452compilado.htm (parte do art. 392) | "licença-maternidade de 120 (cento e vinte) dias" | Confirmado |
| Adoção de empregada: aplica o art. 392 (CLT 392-A e 392-C) | mesmo | "será concedida licença-maternidade nos termos do art. 392" | Confirmado |
| Prorrogação de 60 dias pela empresa cidadã (Lei 11.770/2008) | não lida | - | Não confirmado |
| Compensação pela empresa do salário-maternidade da empregada (Lei 8.213, art. 72) | Lei 8.213 (parte lida) | redação posterior não menciona a compensação no caput | Parcial. O código usa a regra de compensação; conferir o § 1º do art. 72 |
| Piso de um salário mínimo (CF, art. 201, § 2º) e segurada especial (Lei 8.213, art. 39, parágrafo único) | não lidos | - | Não confirmado |

## 6. Limite de tamanho de arquivo por tribunal

| Afirmação | Endereço | Trecho curto | Situação |
| --- | --- | --- | --- |
| PJe da Justiça do Trabalho: 3 MB por arquivo e 20 documentos por lote (CSJT Ato 89) | https://www.tst.jus.br/en/web/pje/inicio/-/asset_publisher/Acc2/content/csjt-aumenta-tamanho-de-arquivos-e-quantidade-de-documentos-suportados-no-pje | "não podem ultrapassar o tamanho de três megabytes (3 MB)" | Notícia de 04/05/2017. Vigência atual para o TRT2 não confirmada |
| TRF3: 10 MB por arquivo | FAQ e Resolução PRES 482 (fontes secundárias; site do TRF3 sem resposta) | "10 MB" | Não confirmado |
| TJSP: 10 MB (PJe) ou 30 MB (Juizado, e-SAJ) | fontes secundárias e página de peticionamento do Juizado | - | Não confirmado; conflito entre sistemas |
| Padrão do sistema, 1,5 MB | Resolução CNJ 185 (redação da Resolução 656/2025), citada em fonte secundária | - | Não confirmado |

## 7. Publicidade da advocacia (Provimento 205/2021)

| Afirmação | Endereço | Trecho curto | Situação |
| --- | --- | --- | --- |
| Provimento 205/2021 vigente; publicado no DEOAB em 21/07/2021; entra em vigor 30 dias depois (art. 13) | https://www.oab.org.br/leisnormas/legislacao/provimentos/205-2021 | "Art. 13" e data do DEOAB; nenhuma revogação ou alteração indicada na página | Confirmado |
| Art. 2º, VIII: captação de clientela é o marketing que, de forma ativa, se destina a angariar clientes | mesmo | "pela indução à contratação dos serviços ou estímulo do litígio" | Confirmado |
| Art. 2º, VI e VII: publicidade ativa e passiva | mesmo | "número indeterminado de pessoas" / "somente público certo que tenha buscado informações" | Confirmado |
| Art. 4º, caput: publicidade ativa ou passiva admitida sem mercantilização nem captação | mesmo | "desde que não esteja incutida a mercantilização, a captação de clientela" | Confirmado |
| Art. 4º, § 2º: veda referência a decisões judiciais e resultados em procedimentos patrocinados | mesmo | "vedada a referência ou menção a decisões judiciais e resultados de qualquer natureza" | Confirmado |
| Anexo Único: mala direta a uma coletividade é expressamente vedada; exceção para clientes e relacionamento pessoal | mesmo (Anexo Único, item "Correspondências e comunicados") | "O envio de cartas e comunicações a uma coletividade ('mala direta') é expressamente vedado." | Confirmado |
| Anexo Único: grupos de WhatsApp só de pessoas determinadas | mesmo (Anexo Único) | "desde que se trate de grupo de pessoas determinadas" | Confirmado |
| Revisão do provimento: grupo de trabalho criado em 26/05/2025 (Portaria 806/2025); nenhum texto novo até 17/11/2026 | https://www.oab.org.br/noticia/63140/grupo-de-trabalho-da-oab-atualizara-normas-sobre-publicidade-na-advocacia e fontes secundárias | "Grupo de trabalho da OAB atualizará normas" | Notícia da OAB lida em busca; ausência de texto novo segundo fontes secundárias. Não confirmado no ato |
| Proposta do Colégio de Presidentes sobre o art. 4º, § 2º (permitir divulgar decisões favoráveis) | https://www.oab.org.br/noticia/62987/colegio-de-presidentes-da-oab-recomenda-mudanca-em-provimento-sobre-publicidade-de-resultados | proposta, não alteração | Não confirmado como alteração. Provimento segue com o texto lido |
| Código de Ética e Disciplina da OAB | não lido | - | Não confirmado. Não citado |

## 8. Pendências de conferência (não resolvidas nesta rodada)

- Calendários TJSP 2026, TRT2 (2026 e 2027), TRF3 (2026 e 2027): portarias não acessadas. Cadastrar em
  `SISTEMA/backend/app/controladoria_motor/feriados_locais.json` (TRIBUNAIS) só com o texto oficial lido.
- TJSP 2027: texto do Provimento CSM 2.850/2026 (DJE de 17/11/2026) e a situação do Dia do Servidor (28/10/2027).
- CLT 775 e 775-A, CPC 915, CPC 1.003 (apelação) e CLT 895 (recurso ordinário): ler no texto oficial.
- Suspensão da Justiça do Trabalho em 21 e 22/01/2027: confirmar a norma antes de usar para contar prazo.
- Salário mínimo de 2023 (ato de maio): confirmar no ato oficial.
- Teto do INSS 2023 a 2026: confirmar nas portarias MPS/MF.
- Art. 477, § 8º, CLT: redação atual do valor da multa.
- Limites de arquivo por tribunal (seção 6): confirmar no ato ou na tela de envio de cada sistema.
- Cálculo da multa do art. 477 e da regra do art. 467 não existe no motor; ver `docs/CALCULOS.md`.
