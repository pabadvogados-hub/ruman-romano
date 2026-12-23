# Variáveis de ambiente: comercial e atendimento

Modelo completo com comentários: `config/.env.example`. Valores reais só em `config/.env` (fora do git).

## Escritório

- `ESC_CIDADE_ESCRITORIO`, `ESC_ADVOGADA_NOME`, `ESC_ADVOGADA_OAB`: aparecem em telas, peças e contratos.
  Os dados de OAB e CNPJ/CPF são preenchidos pelos sócios. Não inventar.
- `ESC_USUARIO_ELAINE_ID`, `ESC_USUARIO_DANIEL_ID`, `ESC_USUARIO_AUTOMACAO_ID`: ids dos usuários da equipe
  (criados por `seed_equipe.py`).
- `EQUIPE_EMAIL_ELAINE`, `EQUIPE_EMAIL_DANIEL`, `EQUIPE_EMAIL_AUTOMACAO`: e-mails de login.

## Atendimento

- `ATENDIMENTO_IA_NOME`, `ATENDIMENTO_HORARIO`, `APROVACAO_EMAILS`, `APROVACAO_ALERTA_TEL`, `ANDAMENTO_IA`.
- `WA_ATENDIMENTO_TELEFONE`, `WA_ATENDIMENTO_INSTANCIA`, `WA_ATENDIMENTO_TOKEN`, `WA_ATENDIMENTO_CLIENT_TOKEN`,
  `WA_ATENDIMENTO_NOME`: linha do escritório. Linhas de sócio usam o sufixo `_ELAINE` ou `_DANIEL`.
- `TEL_REVISORA`: telefone que recebe os resumos de prazo.

Regra: nenhuma resposta jurídica sai sem aprovação (`docs/ATENDIMENTO_WHATSAPP.md`).

## Comercial e CRM

- `PRODUTO_VALOR_<AREA>`: valor padrão do card por área (MATERNIDADE, PREVIDENCIARIO, TRABALHISTA, BANCARIO,
  ALVARA, IMOBILIARIO). `0` = definido no contrato.
- `PRODUTO_CARD_VENDEDORAS`: quem recebe os cards de venda.
- `SDR_ADVOGADA_RESPONSAVEL`: advogado responsável pelo lead (a definir pelos sócios).

## Áreas ligadas

- `NUCLEO_<AREA>_ON=1` liga a área; `0` desliga. Padrão: maternidade, previdenciário, trabalhista, bancário e
  alvará ligados; imobiliário desligado até a 2ª etapa.
- `TETO_<AREA>`: teto mensal de mídia por área (`campanhas_produto.py`). `TETO_EMPRESARIAL` é legado; deixar vazio.

## Legado (não preencher)

- `LUA_*`: assistente interna da equipe (opcional). Pode ficar vazio.
