# Integrações e saúde (D6)

Painel em **Integrações** no menu lateral (só administrador). Mostra cada conexão como **conectada**, **não testada**,
**falta credencial**, **erro** ou **depende do fornecedor**, com o último sucesso, o último erro e o que fazer.
O painel nunca mostra valor de credencial: só os **nomes** das variáveis que faltam no `config/.env`.

| Chave | Integração | Situação hoje | Testável pelo painel |
|---|---|---|---|
| `infinitum` | Infinitum (gestão, prazos, tarefas, WhatsApp) | depende do token; sem teste até o admin clicar em "Testar agora" | sim |
| `legalmail` | LegalMail (intimações por e-mail, IMAP só leitura) | falta IMAP; o upload manual de arquivo funciona sem credencial | sim |
| `google` | Google Drive e Agenda | não testada pelo painel | não |
| `dainex` | DAINEX (unifica WhatsApps) | **a confirmar com o fornecedor**: não há API pública encontrada | não |
| `prevsempre` | Preve Sempre (cobranças e descontos) | **viabilidade a confirmar** | não |
| `gerid` | GERID (INSS) | leitura depende do robô escolhido; **protocolo desligado** | não |
| `astrea` | Astrea (sistema anterior, em paralelo) | sem API; migração por planilha | não |

Arquivos:

- `SISTEMA/backend/app/routers/integracoes_status.py`: `GET /api/integracoes-status/` (admin) e
  `POST /api/integracoes-status/{chave}/testar` (admin; só `infinitum` e `legalmail`; as outras devolvem 409).
  O resultado do teste fica na tabela `saude_integracoes`.
- `SISTEMA/frontend/dist/integracoes-status.js`: a tela (usa `window.ESCR`).
- `INTEGRACOES/legalmail.py`: leitura IMAP (só leitura, `BODY.PEEK`) e upload de `.eml`, `.txt`, `.html`, `.pdf`, `.json`.
- `INTEGRACOES/dainex.py`, `INTEGRACOES/prevsempre.py`, `INTEGRACOES/gerid.py`: só situação. Nenhuma chamada de rede.
  O adaptador da DAINEX define a interface (`listar_conversas`, `ler_mensagens`, `enviar_mensagem`) e recusa a
  chamada com `NaoConfirmado` até haver documentação.
- `INTEGRACOES/infinitum.py` (planilha) e `SISTEMA/backend/app/routers/infinitum_webhook.py` (rotas de importação).

## Importação de planilha para o Infinitum (Astrea em paralelo)

1. `POST /api/infinitum/importar/simular` (admin, arquivo CSV): classifica cada linha em **novos**, **já existem**,
   **repetidas na planilha** e **inválidas**. Não grava nada.
2. `POST /api/infinitum/importar/confirmar` (admin, mesmo arquivo, `confirmar=true`): grava **só os novos**, um card por
   processo no POP de importação. Recalcula a simulação no servidor antes de gravar.

Colunas (cabeçalho, em qualquer ordem): `processo` (obrigatório, 20 dígitos CNJ), `cliente`, `ato`, `tribunal`,
`termo_final` (DD/MM/AAAA), `fundamento`. Separador `;` ou `,`; UTF-8 ou cp1252. Até 300 linhas e 2 MB por arquivo.

Duplicidade: o número do processo é comparado com o campo `INFINITUM_CAMPO_PROCESSO` dos cards do POP. Sem esse campo
configurado, a importação não grava nada (falta de configuração é recusada, não ignorada).

## Variáveis (nomes apenas; valores ficam no `config/.env`, nunca neste documento)

- Infinitum: `INFINITUM_PUBLIC_TOKEN`, `INFINITUM_ORG_ID`, `INFINITUM_POP_IMPORTACAO`, `INFINITUM_FASE_IMPORTACAO`,
  `INFINITUM_CAMPO_PROCESSO` (e os demais `INFINITUM_CAMPO_*` já descritos em `docs/INFINITUM_E_PRAZOS.md`).
- LegalMail: `LEGALMAIL_IMAP_HOST`, `LEGALMAIL_IMAP_PORTA`, `LEGALMAIL_IMAP_USUARIO`, `LEGALMAIL_IMAP_SENHA`,
  `LEGALMAIL_IMAP_PASTA`, `LEGALMAIL_REMETENTE`, `LEGALMAIL_IMAP_DIAS`.
- GERID: `GERID_PROTOCOLO_ON` (padrão desligado; só ligar com decisão dos sócios e aprovação humana antes do envio).
- DAINEX e Preve Sempre: `DAINEX_API_URL`, `DAINEX_API_TOKEN`, `PREVSEMPRE_API_URL`, `PREVSEMPRE_API_TOKEN`
  (sem uso até a documentação chegar).

## Pendências (de quem depende)

- DAINEX: documentação da API (base, autenticação, mensagens, webhook) vinda do fornecedor. Até lá, nada de WhatsApp dela.
- Preve Sempre: documentação e conta de teste; confirmar se o desconto automático é possível pela API.
- GERID: escolher o robô de leitura para o Windows; decisão dos sócios sobre o protocolo.
- Google: o painel ainda não testa Drive nem Agenda.
- Infinitum: criar o POP e a fase de importação e preencher as variáveis; conferir uma planilha de teste na tela antes de confirmar.
- Astrea: exportação da planilha pela equipe, em CSV com cabeçalho.
- Teste de conexão com credencial real: não feito (não há `config/.env` neste ambiente).
