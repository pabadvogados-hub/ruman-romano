# Financeiro por sócio (D4)

Dois Asaas, um por sócio. ZapSign único, com reserva por sócio. Régua de cobrança com aprovação humana.
Só a Dra. Elaine Ruman e o Dr. Daniel Romano acessam (a tela e as rotas).

## Quem paga o quê

- A **área** decide a conta: `nucleos.socio_da_area`. Previdenciário, trabalhista e salário-maternidade
  são da Dra. Elaine; bancário, alvará e imobiliário são do Dr. Daniel.
- A conta do Asaas sai sempre da área, nunca de um campo vindo da tela. Cobrança de bancário não nasce na
  conta da Dra. Elaine (teste `testes/teste_fin_socios.py`, seção 4).
- Visão separada por sócio e somada (só contas conectadas). Sem token, a tela diz "não conectado" e não mostra número.

## Variáveis (config/.env, nunca versionar)

| Variável | Uso |
| --- | --- |
| `ASAAS_API_TOKEN_ELAINE` | conta Asaas da Dra. Elaine |
| `ASAAS_API_TOKEN_DANIEL` | conta Asaas do Dr. Daniel |
| `ZAPSIGN_API_TOKEN` | ZapSign único (conta do escritório) |
| `ZAPSIGN_API_TOKEN_ELAINE` / `_DANIEL` | reserva por sócio: só usada se o token único faltar e a chamada disser de qual sócio é |

`ASAAS_API_TOKEN` (sem sufixo) continua valendo para quem já usa `asaas_integration` sem `socio=`.

## Régua de cobrança

Etapas, contadas a partir do vencimento (`fin_socios_motor/regua.py`):

- `antes`: 3 dias antes (lembrete)
- `no_dia`: no dia do vencimento
- `atraso_1`, `atraso_5`, `atraso_10`: 1, 5 e 10 dias depois

Regras:

1. O status da cobrança é consultado no Asaas **na hora**, ao montar o aviso e de novo ao aprovar. Quem já pagou sai como `pago_na_hora`.
2. Cliente na lista de não cobrar nunca entra (lista por conta do sócio).
3. Sem conseguir consultar o status, não há aviso.
4. A mesma cobrança, na mesma etapa e no mesmo vencimento, entra uma vez só.
5. Aprovar exige uma pessoa (botão na tela). **Aprovar não envia nada.**

Rotina diária: `SYNC/regua_cobranca_socios.py` só monta os avisos de hoje como pendentes. Sugestão de cron
(diário, 8h30): `30 8 * * * cd /opt/escritorio && python SYNC/regua_cobranca_socios.py`. Ajustar o caminho na VPS.

## Cobrança nunca nasce direto

Contrato assinado (ou cadastro manual) abre um **rascunho** em `POST /api/fin-socios/rascunhos`:

1. rascunho (criar não fala com o Asaas; mesmo pedido duas vezes = o mesmo rascunho);
2. aprovação (`/aprovar`), por pessoa;
3. emissão (`/emitir`): cliente garantido na conta da área e cobrança criada com
   `externalReference = fin-socios-rascunho-<id>`, então repetir não cria segunda cobrança.

## Rotas (todas: login, acesso financeiro e ser um dos dois sócios)

`GET /eu`, `GET /resumo`, `GET /lista?situacao=&conta=`, `GET|POST /regua`, `POST /regua/gerar`,
`POST /regua/decidir`, `GET|POST /nao-cobrar`, `DELETE /nao-cobrar/{id}`, `GET|POST /rascunhos`,
`POST /rascunhos/{id}/aprovar`, `POST /rascunhos/{id}/emitir`.

Um sócio aprova e emite só o que é da própria conta. Os dois veem os dois números e as listas.

## Tabelas (criadas pelo próprio módulo)

- `fin_socios_rascunhos`: cobrança proposta; único por (origem, origem_ref)
- `fin_socios_regua`: aviso por cobrança e etapa; única por chave
- `fin_socios_nao_cobrar`: única por (sócio, cliente)

## Pendências

- **Envio dos avisos ao cliente**: não ligado. Depende do canal de WhatsApp aprovado pelos sócios
  (`whatsapp/aprovacao`). Hoje o aviso para em "aprovado".
- **Gatilho do contrato assinado**: nada chama `POST /rascunhos` sozinho. Falta ligar ao sync de assinados
  (dono: SYNC), com valor e vencimento vindos da ficha.
- **Dados do cliente no Asaas**: a régua pega o nome quando o Asaas devolve `customerName`; se não vier, a tela mostra o id.
- Testes com Asaas e ZapSign reais não foram rodados: o teste usa um falso.
