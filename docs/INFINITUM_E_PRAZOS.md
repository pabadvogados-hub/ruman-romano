# Infinitum, controle de prazos e pré-protocolo

Este documento cobre os itens **d** (controle de prazos), **e** (pré-protocolo) e **g** (integrações) do contrato.
WhatsApp pelo Infinitum e leitura de Clientes/Processos: [`INFINITUM_ATENDIMENTO_E_GESTAO.md`](INFINITUM_ATENDIMENTO_E_GESTAO.md).
O sistema jurídico do escritório é o **Infinitum** (Kanban/CRM). Tudo o que o robô calcula sai marcado
**PARA CONFERÊNCIA**: a conta é automática, mas a responsabilidade técnica pelo prazo é da advogada.

| Item | O que roda | Onde |
|---|---|---|
| d) prazos | leitura diária do DJEN pela OAB, cálculo do termo final, card + tarefa no Infinitum, evento no Google Agenda 2 dias antes do termo final e resumo diário | `SYNC/prazos_djen_diario.py` (cron) |
| e) pré-protocolo | peça final em PDF + documentos `DOC01_Nome.pdf` na pasta do caso no Drive + tarefa "Protocolar" no Infinitum | `SYNC/preprotocolo.py` e `POST /api/controladoria/preprotocolo` |
| g) integrações | Google Drive (pré-protocolo), Google Agenda (prazos), Gmail (cópia do resumo), Infinitum (cards e tarefas), WhatsApp (resumo) | ver "Como ligar" |

Arquivos:

- `INTEGRACOES/infinitum.py`: cliente da API pública (cache de leitura, merge no PUT, `--testar`, `--mapa`).
- `INTEGRACOES/sistema_juridico.py`: adaptador; com `SISTEMA_JURIDICO=infinitum`, `criar_tarefa`, `lancar_andamento` e `buscar_processo` vão para o Infinitum.
- `SYNC/djen_comunica.py`: leitura do DJEN (Comunica API do CNJ) pela OAB.
- `SISTEMA/backend/app/controladoria_motor/prazos_tribunal.py`: contagem por tribunal e vencimento interno.
- `SISTEMA/backend/app/controladoria_motor/prazos_djen.py`: análise, payloads, estado (idempotência) e resumo.
- `SISTEMA/backend/app/controladoria_motor/preprotocolo.py`: montagem dos PDFs, Drive e tarefa.
- `SISTEMA/backend/app/controladoria_motor/feriados_locais.json`, chave `TRIBUNAIS`: calendário forense por tribunal.
- `testes/teste_prazos_infinitum.py`: teste offline (sem token, sem rede).

---

## 1. Como ligar

### 1.1 Infinitum

1. **Token.** Na tela do Infinitum: barra lateral **Integrações → API Pública**. Copie o token para
   `INFINITUM_PUBLIC_TOKEN` no `config/.env` e ponha `SISTEMA_JURIDICO=infinitum`.
2. **Quadros (POPs).** Crie na tela (ou confirme que já existem) dois procedimentos. Sugestão:
   - **CONTROLE DE PRAZOS**: fases `1. Novos (para conferência)` → `2. Conferido` → `3. Em produção` → `4. Protocolado`.
   - **PRÉ-PROTOCOLO**: fases `1. Pronto para protocolo` → `2. Protocolado`.
     Sem esse quadro, os cards de pré-protocolo caem no de prazos.
3. **Campos** (Formulário do POP). O robô grava os campos abaixo quando o uuid está no `.env`. Campo sem uuid
   não quebra nada: o dado continua no título do card e no texto da tarefa.

   | Variável | Tipo sugerido | Conteúdo |
   |---|---|---|
   | `INFINITUM_CAMPO_PROCESSO` | texto | número do processo (é por ele que `buscar_processo` acha o card) |
   | `INFINITUM_CAMPO_CLIENTE` | texto | partes intimadas |
   | `INFINITUM_CAMPO_ATO` | texto | ato / providência |
   | `INFINITUM_CAMPO_TRIBUNAL` | texto | tribunal e órgão |
   | `INFINITUM_CAMPO_DISPONIBILIZACAO` | data | data no DJEN |
   | `INFINITUM_CAMPO_TERMO_FINAL` | data | termo final |
   | `INFINITUM_CAMPO_VENCIMENTO_INTERNO` | data | 2 dias antes do termo |
   | `INFINITUM_CAMPO_FUNDAMENTO` | texto | base da contagem (CPC 219, CLT 775…) |
   | `INFINITUM_CAMPO_LINK` | url | link da publicação |
   | `INFINITUM_CAMPO_PASTA_DRIVE` | url | pasta do pré-protocolo |
   | `INFINITUM_CAMPO_STATUS` | texto | `PARA CONFERENCIA` |
   | `INFINITUM_CAMPO_OBSERVACOES` | texto longo | todos os prazos e avisos |
   | `INFINITUM_CAMPO_ANDAMENTOS` | texto longo | histórico de `lancar_andamento` |
   | `INFINITUM_CAMPO_CHAVE` | texto | chave do robô (idempotência; recomendado) |

4. **IDs.** Rode `python INTEGRACOES/infinitum.py --mapa`: ele lista organização, usuários, POPs, fases e
   campos, e sugere o `INFINITUM_CAMPO_*` de cada campo pelo nome. Copie para o `.env`:
   `INFINITUM_ORG_ID`, `INFINITUM_POP_PRAZOS`, `INFINITUM_FASE_PRAZOS` (fase de entrada),
   `INFINITUM_POP_PREPROTOCOLO`, `INFINITUM_FASE_PREPROTOCOLO`, `INFINITUM_RESPONSAVEL_ID` (user_id de quem
   recebe as tarefas) e os `INFINITUM_CAMPO_*`. **Nenhum ID fica no código.**
5. `python INTEGRACOES/infinitum.py --testar` confirma o token.

### 1.2 Google (projeto Cloud do escritório, conta da advogada)

- **Agenda:** uma vez, `py INTEGRACOES/gcalendar_esc.py --auth` (gera `config/token_esc_calendar.json`).
  `GCAL_ESC_ID` = id da agenda (vazio = agenda principal da conta). `AGENDA_CONVIDADOS` (opcional) recebe convite.
- **Drive:** o token do intake (`config/token.json`, escopo drive). Sem ele o pré-protocolo para com erro claro;
  nunca abre navegador no servidor. `GOOGLE_PASTA_RECLAMANTE` = pasta-mãe dos clientes (usada quando a tela não
  informa a pasta do caso).
- **Gmail (opcional):** cópia do resumo em `PRAZOS_RESUMO_EMAIL`, enviada pela caixa ligada em
  `app/lua_email.py` (`python -m app.lua_email link` e `trocar`, uma vez).

### 1.3 Prazos, WhatsApp e cidade

- `PRAZOS_OABS=000000/UF` (já no modelo). Mais de uma OAB: separe por vírgula.
- `PRAZOS_RESUMO_TEL` = WhatsApp da advogada (55DDDNÚMERO). Vazio = `TEL_REVISORA`. O envio sai pelo canal de
  `ATENDIMENTO_CANAL` (padrão `infinitum`: o card desse telefone no POP de atendimento dispara o WhatsApp da
  organização; sem card, o resumo vira tarefa no Infinitum). Ver [`INFINITUM_ATENDIMENTO_E_GESTAO.md`](INFINITUM_ATENDIMENTO_E_GESTAO.md).
- `ESC_CIDADE_ESCRITORIO=`: o vencimento interno também evita os feriados municipais da cidade do escritório.

### 1.4 Servidor

- Conversão `.docx → PDF`: `apt-get install -y libreoffice-writer` (o instalador não põe). Sem LibreOffice, o
  próprio Google Drive converte a `.docx` (sobe como Google Docs, exporta PDF, apaga o temporário).
- Ensaio, sem gravar nada: `python SYNC/prazos_djen_diario.py` (lê o DJEN e mostra prazos, payloads e o resumo).
- Depois, tire o `#` das duas linhas "PRAZOS PELO DJEN" do `deploy/crontab.txt` (7h30 com resumo; 18h sem resumo).
- **Não** ligue `SYNC/tarefas_conferir.py`: ele é do espelho ADVBOX e não serve para o Infinitum.

---

## 2. Rotina diária de prazos (item d)

`SYNC/prazos_djen_diario.py` (seg a sex):

1. **Leitura.** DJEN (Comunica API do CNJ, `comunicaapi.pje.jus.br`) pela OAB, últimos `PRAZOS_DIAS_JANELA` dias
   (padrão 4, para cobrir fim de semana). A API alterna entre "ocupado", falso-vazio e dados certos para a
   mesma consulta: a primeira página é repetida com espera crescente até 10 vezes.
2. **Identificação.** O classificador da controladoria (`catalogo_atos.json`, editável) decide o ato, o prazo
   (texto do despacho > tabela legal) e de quem é o prazo. Sentença abre recurso **e** embargos.
   Juizado: apelação vira **recurso inominado de 10 dias** (Lei 9.099/1995, art. 42).
3. **Contagem** (`prazos_tribunal.py`), sem IA:
   - publicação = 1º dia útil após a disponibilização; início = 1º dia útil após a publicação
     (Lei 11.419/2006, art. 4º, §§ 3º e 4º; CPC art. 224);
   - dias úteis: **CPC art. 219** (cível e previdenciário), **CLT art. 775** (trabalhista),
     **Lei 9.099/1995 art. 12-A** (JEC; JEF pela Lei 10.259/2001);
   - suspensão de 20/12 a 20/01 (CPC art. 220; CLT art. 775-A);
   - feriados nacionais + calendário do tribunal e da comarca (abaixo).
4. **Vencimento interno = termo final − 2 dias**; se cair em fim de semana ou feriado (do tribunal, da comarca
   ou da cidade do escritório), recua para o dia útil anterior.
5. **Lançamento** (só com `--enviar`):
   - Infinitum: **1 card por publicação** no POP de prazos (título `ATO | processo | interno dd/mm/aaaa`,
     campos acima) e **1 tarefa por prazo** dentro do card, com `due_date` = vencimento interno e responsável
     `INFINITUM_RESPONSAVEL_ID`;
   - Google Agenda: **1 evento de dia inteiro por prazo** no vencimento interno, com termo final, fundamento,
     dias não úteis considerados, avisos e link da publicação; lembrete 1 dia antes.
   - Ciência, cópia da parte contrária e publicação cancelada não geram card; aparecem no resumo.
   - Prazo que não sai do texto: card "DEFINIR PRAZO" com tarefa para o próximo dia útil.
6. **Idempotência.** Estado em SQLite (`PRAZOS_ESTADO_DB`, padrão `SISTEMA/backend/prazos_djen.db`, fora do git).
   Se o estado se perder: o card é achado pela `CHAVE` (campo do POP) e o evento tem id fixo (`djen` + hash),
   que o Google recusa repetir. Rodar de novo, no mesmo dia ou no seguinte, não duplica nada.
7. **Resumo** por WhatsApp (e e-mail, se configurado), uma vez por dia: publicações novas, prazos lançados
   (termo e interno), "definir prazo", ciências, vencimentos internos dos próximos 7 dias e falhas.

A tela pode ler o que a rotina gravou em `GET /api/controladoria/prazos-djen`.

### Calendário forense (`feriados_locais.json` → `TRIBUNAIS`)

Regra da casa: **só entra feriado com fonte oficial conferida**. Feriado falso empurra o vencimento para a
frente; na dúvida, fica de fora e o prazo sai com aviso.

| Tribunal | O que está cadastrado | Fonte (conferida em 25/11/2026) |
|---|---|---|
| TJMG 2026 | feriados e dias sem expediente do art. 1º (inclui Carnaval, Cinzas, 01-03/04, 20/04, 30/10, 07/12, 08/12, recesso); municipais de **Extrema** (03/04, 22/05, 04/06, 05/06, 18/09) e **Pouso Alegre** (03/04, 04/06, 05/06, 06/08, 19/10) | Portaria Conjunta TJMG/CGJ 1.798/PR/2026, alterada pelas PCs 1.814, 1.828 e 1.860/2026 (o aniversário de Extrema ficou em 18/09 pela PC 1.860) |
| TRT3 2026 | calendário institucional (Carnaval, Cinzas, Semana Santa 01-03/04, 20/04, 14/08, 30/10, 08/12, recessos); municipais de Extrema e Pouso Alegre **sem** o 05/06 | Resolução Administrativa TRT3 n. 109/2025 (item III: os órgãos observam os feriados locais pela norma municipal) |
| TRF6 (todo ano) | Lei 5.010/1966, art. 62: recesso 20/12-06/01, quarta e quinta santas, Carnaval, 11/08, 01/11, 02/11, 08/12 | planalto.gov.br/ccivil_03/leis/l5010.htm |

**Ainda vazio, com aviso no prazo:**

- TJMG e TRT3 de **2027**: as normas anuais ainda não foram conferidas. Cadastrar quando saírem
  (`anos → "2027" → datas`), senão os prazos que entram em 2027 saem com aviso.
- TRF6: portaria anual (pontos facultativos, Quarta-feira de Cinzas) e feriados municipais das subseções (ex.:
  Pouso Alegre). A Quarta de Cinzas é contada como dia útil, com aviso.
- TRT3: o anexo de feriados locais (Portaria SEGP 991/2025) não pôde ser lido; os municipais usados vêm da lei
  municipal consolidada pelo TJMG. O 05/06 depende de comunicação prévia à SGP e ficou fora.

---

## 3. Pré-protocolo (item e)

Entrada: a peça final (`.docx` ou `.pdf`) e os documentos do caso (PDF, imagem ou `.docx`). Um PDF com vários
documentos pode ser **separado por páginas**.

Saída:

- `PECA_<Titulo>.pdf` e `DOC01_<Nome>.pdf`, `DOC02_...` na ordem enviada, **sem acento nem caractere
  especial** (ex.: "Comprovante de residência (conta de luz)" vira `DOC03_Comprovante_de_residencia_conta_de_luz.pdf`);
- no Drive: pasta do caso (a informada ou a do cliente em `GOOGLE_PASTA_RECLAMANTE`), subpasta
  `PRE-PROTOCOLO_<AAAA-MM-DD>_<Titulo>`. Rodar de novo **substitui** os arquivos de mesmo nome, sem duplicar;
- no Infinitum: card no POP de pré-protocolo (`PROTOCOLAR | peça | processo`, link da pasta) com tarefa
  "Protocolar …" na data informada. **O protocolo continua com a advogada.**

Linha de comando:

```bash
# simula: só monta os PDFs na pasta local
python SYNC/preprotocolo.py --cliente "NOME" --titulo "Peticao inicial" --peca peca.docx --docs pasta_docs/
# de verdade
python SYNC/preprotocolo.py --cliente "NOME" --titulo "Peticao inicial" --peca peca.docx --docs pasta_docs/ \
       --processo 0000000-00.0000.0.00.0000 --prazo 2026-12-10 --pasta-drive <id ou link> --enviar
# PDF único separado por páginas
python SYNC/preprotocolo.py ... --manifesto docs.json   # [{"arquivo":"tudo.pdf","nome":"Contrato","paginas":"1-3"}, ...]
```

Tela: `POST /api/controladoria/preprotocolo` (multipart): `cliente`, `titulo`, `processo`, `pasta_drive`,
`prazo`, `enviar` (true/false), `peca` (arquivo), `documentos` (arquivos, na ordem), `nomes` e `paginas`
(listas JSON na mesma ordem). Com `enviar=false` só devolve os nomes (prévia).

---

## 4. Adaptador `sistema_juridico`

Com `SISTEMA_JURIDICO=infinitum`:

- `criar_tarefa(processo, tipo, responsavel, texto, data, titulo=, campos=, quadro='prazos'|'preprotocolo', chave=, executar=)`:
  cria o card (ou reaproveita pela `chave`) e a tarefa com `due_date = data`. `executar=False` devolve só os payloads.
- `buscar_processo(numero)`: card do processo nos POPs de prazos e pré-protocolo (compara só os dígitos).
- `lancar_andamento(processo, texto, data)`: acrescenta uma linha ao campo `ANDAMENTOS` (com merge, sem apagar os
  outros campos); sem esse campo, cria uma tarefa "Andamento" no card.
- Falta de token ou de ID: devolve `ok=False` com o motivo; não inventa nada e não derruba o robô.

---

## 5. Limitações da API do Infinitum (cláusula de viabilidade)

| Limitação | Como ficou |
|---|---|
| O card não tem data de vencimento própria | o prazo vai em campos de data do POP (termo final e interno) **e** numa tarefa com `due_date` dentro do card |
| `description` do card aceita o PUT, mas não grava | o texto vai no campo `OBSERVACOES` e na descrição da tarefa |
| `PUT /cards/{id}` sobrescreve todos os `values[]` | `atualizar_valores` lê o card e faz merge antes de gravar |
| `phase_id` no PUT é ignorado | mover só por `PUT /cards/{id}/move` com `{"new_phase_id", "position": 0}` |
| Não há DELETE de card documentado | o robô nunca cria card repetido (estado local + chave) |
| Rotas de **Tasks** estão na documentação nova (docs.infinitum.app.br), mas ainda **não foram testadas com token real** | se a tarefa falhar, o card fica criado com as datas e a falha aparece no resumo do dia; o evento do Google Agenda continua sendo o alarme do vencimento |
| A API só lista POPs não restritos | os POPs de prazos e pré-protocolo precisam estar visíveis para o token |
| POP e fase pela API (`POST /organizations/{org}/pops`, `POST /pops/{id}/phases`) existem na doc, mas não foram testados | os quadros são criados na tela; o robô só lê os IDs |

Se alguma dessas rotas não funcionar no plano dela, o substituto já está no fluxo (campos de data + Google
Agenda + resumo diário) e deve ser comunicado por escrito, como pede o contrato.

---

## 6. Testes

```bash
python testes/teste_prazos_infinitum.py      # imprime TUDO OK
```

Sem token e sem rede (qualquer chamada externa derruba o teste). Cobre: contagem conferida à mão (TRT3, TJMG
com recesso e Carnaval, feriado municipal só na comarca certa, TRF6 pela Lei 5.010, JEF), recuo do interno
(sábado, feriado, aniversário da cidade do escritório), payload do card, da tarefa e do evento, idempotência
(inclusive com o estado local perdido), merge do `lancar_andamento`, resumo e o pré-protocolo completo
(docx → PDF, imagem → PDF, PDF separado por páginas, nomes, Drive falso sem duplicar, tarefa no Infinitum).

## 7. O que falta da advogada

1. Token da API Pública do Infinitum e os POPs/campos criados (depois o `--mapa` dá os IDs).
2. Autorizar o Google na conta dela: Agenda (`gcalendar_esc.py --auth`), Drive (`config/token.json`) e, se quiser a
   cópia do resumo por e-mail, Gmail (`app.lua_email`). O `config/oauth_credentials.json` vem do projeto Cloud do escritório.
3. WhatsApp que recebe o resumo (`PRAZOS_RESUMO_TEL`) e um card com esse telefone no POP de atendimento do Infinitum.
4. Conferir os primeiros resumos lado a lado com o controle atual dela antes de confiar só no robô.
