# Infinitum: atendimento (WhatsApp) e gestão (clientes e processos)

A advogada usa o **Infinitum** para tudo: o WhatsApp do escritório está conectado lá (Atendimento) e os
cadastros de **Clientes** e **Processos** também. Não existe outra linha de WhatsApp nem outro cadastro.
Por isso o sistema trata o Infinitum como **canal** (por onde as mensagens entram e saem) e como **fonte da
verdade** da gestão. Prazos e pré-protocolo estão em [`INFINITUM_E_PRAZOS.md`](INFINITUM_E_PRAZOS.md).

## 1. O que a API pública do Infinitum permite (conferido em 25/11/2026)

Fonte: a referência oficial, `https://docs.infinitum.app.br/reference/<grupo>/<rota>`. São **61 rotas em 14
grupos**: Cards, Organizations, POPs, Phases, Tags, Fields, Databases, Database Fields, Database Records,
Database Exports, Organization Users, Tasks, Pop Automations e Finance (Asaas).

| Assunto | O que a API tem | Página |
|---|---|---|
| **WhatsApp / Atendimento** | **nada**: nenhuma rota de conversa, mensagem, envio, anexo ou webhook | (não existe grupo) |
| Cards | listar, buscar, criar, atualizar `values[]` (sobrescreve tudo: fazer merge), mover | [/reference/cards/get-api-v1-public-cards](https://docs.infinitum.app.br/reference/cards/get-api-v1-public-cards) |
| Cadastros (Databases) | listar, buscar, criar, atualizar, apagar | [/reference/databases/get-api-v1-public-databases](https://docs.infinitum.app.br/reference/databases/get-api-v1-public-databases) |
| Registros dos cadastros | listar (**paginado, sem filtro de busca**), criar, atualizar, salvar valores; `values` = `{field_id: valor}` | [/reference/database-records/get-api-v1-public-database-records](https://docs.infinitum.app.br/reference/database-records/get-api-v1-public-database-records), [/values](https://docs.infinitum.app.br/reference/database-records/post-api-v1-public-database-records-values) |
| Campos dos cadastros | listar, criar, tipos (texto, e-mail, telefone, data, CPF, anexo, seleção…) | `/reference/database-fields/...` |
| Tasks | tarefa na organização ou no card (`title`, `due_date`, `assigned_to_ids`, `priority`, `status`), buscar, atualizar, apagar, concluir | [/reference/tasks/post-api-v1-public-pops-id-cards-card-id-tasks](https://docs.infinitum.app.br/reference/tasks/post-api-v1-public-pops-id-cards-card-id-tasks) |
| Automações do POP | listar, criar, atualizar, apagar, com o mesmo `workflow` (nós e ligações) da tela. O único exemplo documentado é o gatilho `phase_changed` com a ação `create_task`; os nomes técnicos dos gatilhos e ações de WhatsApp **não estão documentados** | [/reference/pop-automations/post-api-v1-public-pop-automations](https://docs.infinitum.app.br/reference/pop-automations/post-api-v1-public-pop-automations) |
| Membros | `organization-users` (o `user_id` vai em `assigned_to_ids`) | `/reference/organization-users/...` |

O que já foi testado com token real em outra organização: cards (criar, atualizar com merge, mover com
`new_phase_id` + `position`), cadastros (criar registro) e leitura de tasks, automações e membros.
**Nada foi testado com o token da Dra.** (este trabalho não chamou a API real).

### O que a tela do Infinitum faz sem código (dentro de cada POP, botão **Navegação ▾**)

- **Automações** (`+ Nova automação`): "Sempre que…" inclui *Um card for criado*, *Um card entrar em uma
  fase*, *Campo atualizado*, *Card atualizado*, *Mensagem no WhatsApp*, *Palavra-chave no WhatsApp*,
  *Primeiro contato no WhatsApp*. "Faça isso…" inclui *Inteligência Artificial*, *Atualize um campo*,
  *Crie card / registro*, *Mova um card*, *Criar/Atualizar tarefa*, *Envie WhatsApp da organização*.
- **Integrações** (`+ Nova integração` → *Enviar Webhook*): dispara quando *Card entrou na fase*, *Card criado*,
  *Card atualizado* ou *Campo atualizado*, com o link e o método (GET/POST) que a gente informar. **Não há
  webhook direto de mensagem de WhatsApp**: a mensagem precisa antes cair num campo do card.
- **Agentes de IA** (barra lateral): agente nativo do Infinitum. Se ele estiver ligado no mesmo WhatsApp,
  **desligue-o no POP de atendimento**, senão o cliente recebe duas respostas. O nosso robô tem a guarda
  jurídica e a fila de aprovação; o nativo não.

## 2. Arquitetura escolhida

```
CLIENTE --WhatsApp--> Infinitum (Atendimento)
   automação nativa: "Mensagem no WhatsApp" -> "Atualize um campo" WA_MENSAGEM = mensagem
   integração nativa: "Campo atualizado (WA_MENSAGEM)" -> POST /api/infinitum/webhook/<segredo>
SISTEMA
   lê o card (GET /cards/{id}): telefone (WA_TELEFONE) + mensagem (WA_MENSAGEM)
   grava a mensagem na conversa do sistema (tela de Atendimento) e chama o atendente (app/whatsapp/atendente.py)
   jurídico  -> fila "Aguardando aprovação" (app/whatsapp/aprovacao.py) + espelho em WA_PENDENTE
                + aviso para APROVACAO_ALERTA_TEL pelo mesmo canal
   operacional -> PUT no card (com merge): WA_RESPOSTA = texto, WA_ENVIO_ID = id novo
Infinitum
   automação nativa: "Campo atualizado (WA_ENVIO_ID)" -> "Envie WhatsApp da organização" com o texto {WA_RESPOSTA}
CLIENTE <--WhatsApp-- Infinitum
```

- O `WA_ENVIO_ID` muda a cada envio: duas respostas iguais seguidas também disparam a automação.
- **Não duplica**: o webhook pode chegar repetido (inclusive disparado pelo nosso próprio PUT). A mesma mensagem
  do mesmo contato em 30 minutos é ignorada; com `WA_MENSAGEM_ID` mapeado, a chave passa a ser o id da mensagem.
- **Respeita o humano**: se alguém da equipe escreveu na conversa pelo sistema, a IA não responde sozinha; ela
  também para depois de 12 respostas sem encaminhar o caso (igual ao atendimento padrão).
- **Andamento**: quando o cliente pergunta do processo, o rascunho sai dos **cadastros do Infinitum** (processos
  do cliente achado pelo telefone) e vai para a fila de aprovação; nada sai sem a advogada.
- **Aprovação**: `POST /api/infinitum/aprovacoes/{id}/aprovar` envia pelo Infinitum, assinado por quem aprovou.
- **Avisos dos robôs** (resumo diário de prazos, alerta de aprovação): pelo card do telefone de destino no POP de
  atendimento; se esse telefone não tiver card, viram **tarefa** no Infinitum para `INFINITUM_RESPONSAVEL_ID`.
- `ATENDIMENTO_CANAL=dapi` volta tudo para a D-API (só se um dia houver outra linha).

### Gestão (clientes e processos)

Com `SISTEMA_JURIDICO=infinitum`, o adaptador `INTEGRACOES/sistema_juridico.py` lê os cadastros:

| Função | O que faz |
|---|---|
| `buscar_cliente(termo)` | por nome (sem acento, parcial), CPF/CNPJ ou telefone (com ou sem 55 e nono dígito) |
| `listar_clientes(termo)` | todos os que batem |
| `listar_processos(cliente=None, telefone=None)` | processos do cliente pela relação do cadastro (id do registro) ou pelo nome |
| `buscar_processo(numero)` | pelo número (só dígitos); sem cadastro, cai no card do POP de prazos |
| `ficha_cliente(termo)` | cliente + processos (para peça e análise de documentos) |
| `processos_para_andamento(telefone)` | no formato do rascunho de andamento |

A API não filtra registros: o sistema pagina o cadastro inteiro e guarda 5 minutos em cache. A tela pode usar
`GET /api/infinitum/clientes?q=`, `/ficha?q=`, `/processos?cliente=&telefone=`, `/processo?numero=` e
`/status` (admin).

## 3. O que configurar no Infinitum da Dra. (passo a passo)

1. **Token**: Integrações → API Pública. No `config/.env`: `INFINITUM_PUBLIC_TOKEN`, `SISTEMA_JURIDICO=infinitum`,
   `ATENDIMENTO_CANAL=infinitum`.
2. **POP de atendimento** (o procedimento onde caem os cards dos contatos do WhatsApp). Crie nele os campos:
   - `WA Telefone` (telefone), se o card do contato ainda não tiver o telefone num campo;
   - `WA Mensagem` (texto longo): última mensagem recebida;
   - `WA Resposta` (texto longo): o que o sistema quer mandar;
   - `WA Envio` (texto curto): gatilho de envio;
   - opcionais: `WA Mensagem ID` (texto) e `WA Pendente` (texto longo).
3. **Automação A (chegada)**: Navegação → Automações → `+ Nova automação`:
   *Sempre que* **Mensagem no WhatsApp** → *Faça isso* **Atualize um campo** `WA Mensagem` = a mensagem recebida.
   Se o contato ainda não tiver card, junte *Primeiro contato no WhatsApp* → **Crie card** neste POP (com o telefone).
4. **Integração (webhook)**: Navegação → Integrações → `+ Nova integração` → *Enviar Webhook* → quando
   **Campo atualizado**, campo `WA Mensagem`, método **POST**, link `https://<domínio do sistema>/api/infinitum/webhook/<INFINITUM_WEBHOOK_SECRET>`.
5. **Automação B (saída)**: *Sempre que* **Campo atualizado** `WA Envio` → *Faça isso* **Envie WhatsApp da
   organização**, mensagem = variável do campo `WA Resposta`.
6. **Agente de IA nativo**: desligado neste POP (ou só fora do horário, se ela preferir; nunca os dois juntos).
7. **IDs**: `python INTEGRACOES/infinitum.py --mapa --gravar-mapa` lista POPs, fases, campos, usuários e
   cadastros, sugere cada `INFINITUM_CAMPO_*` e grava `config/infinitum_campos.json` (mapa dos campos de
   Clientes e Processos; ajuste à mão o que vier errado, ele não sobrescreve ajuste manual).
8. **Card da advogada** no POP de atendimento com o telefone dela, para os avisos (resumo diário e alerta de
   aprovação) chegarem no WhatsApp. Sem esse card, os avisos viram tarefa no Infinitum.

### Variáveis lidas pelo código (entram no `config/.env`)

`ATENDIMENTO_CANAL`, `INFINITUM_POP_ATENDIMENTO`, `INFINITUM_WEBHOOK_SECRET`, `INFINITUM_DB_CLIENTES`,
`INFINITUM_DB_PROCESSOS`, `INFINITUM_ESTADO_DB` (opcional), `INFINITUM_CAMPO_WA_TELEFONE`,
`INFINITUM_CAMPO_WA_MENSAGEM`, `INFINITUM_CAMPO_WA_MENSAGEM_ID`, `INFINITUM_CAMPO_WA_RESPOSTA`,
`INFINITUM_CAMPO_WA_ENVIO_ID`, `INFINITUM_CAMPO_WA_PENDENTE`. Já existentes e reaproveitadas:
`APROVACAO_ALERTA_TEL`, `WHATSAPP_ESCRITORIO`, `INFINITUM_RESPONSAVEL_ID`, `PRAZOS_RESUMO_TEL`.

## 4. O que ainda depende de testar com o token e a tela dela

| Ponto | Por que | Plano B |
|---|---|---|
| "Atualize um campo" aceita a **mensagem recebida** como variável | não documentado | se não aceitar: *Mensagem no WhatsApp* → **Mova o card** para uma fase "Nova mensagem" + webhook *Card entrou na fase*; o sistema lê a mensagem pela variável que o webhook mandar (o leitor aceita `mensagem`, `message`, `text`, `body`, `content` em qualquer nível do JSON) |
| "Envie WhatsApp da organização" aceita a **variável de um campo** no texto | não documentado | se não aceitar, a saída automática não é viável pela API pública: usar a rota interna do app (capturar no F12 o envio da tela de Atendimento, como foi feito com o `/move`) **ou** a resposta fica no card para a equipe enviar com um clique |
| Formato do corpo do webhook | não documentado | o sistema sempre relê o card pelo id (`card_id`, `cardId`, `card.id`, `data.id` ou `id`) |
| Rotas de Tasks e de cadastros com o token dela | documentadas, testadas só em outra organização | falha vira motivo no log e no resumo; nada é inventado |
| Nomes técnicos dos gatilhos e ações de WhatsApp no `workflow` | o único exemplo é `phase_changed`/`create_task` | depois de criar as automações na tela, `GET /pop-automations` mostra o JSON; aí dá para recriá-las por API |
| Áudio, imagem e documento recebidos | a API não expõe mídia | a automação só passa texto; mídia fica no Atendimento do Infinitum |

## 5. Para quem mantém o sistema

- A fila padrão (`app/whatsapp/aprovacao.aprovar`) envia por `zapi.enviar_texto`, que não conhece o Infinitum.
  Para o botão "Aprovar" da tela de Atendimento servir às conversas do Infinitum, ou a tela chama
  `POST /api/infinitum/aprovacoes/{id}/aprovar`, ou `zapi.enviar_texto` ganha um desvio de duas linhas:
  `if infinitum_whatsapp.eh_infinitum(numero): return infinitum_whatsapp.enviar_texto(numero, telefone, mensagem, remetente)`.
  O mesmo desvio faz a resposta manual pelo chat do sistema sair pelo Infinitum.
- O número do canal é a linha `wa_numeros` com `zapi_instance = "infinitum:<org>"`, criada sozinha no primeiro webhook.

## 6. Testes

```bash
python testes/teste_infinitum_atendimento.py    # 44 verificações -> TUDO OK (precisa do requirements do backend)
python testes/teste_prazos_infinitum.py         # prazos e pré-protocolo -> TUDO OK
```

Sem token e sem rede. Cobre a chegada pelo webhook (formatos, segredo, repetição), a saída (merge no card,
gatilho novo a cada envio, telefone com e sem 55 e nono dígito), avisos (card, tarefa, D-API), a gestão (nome,
CPF, telefone, relação cliente→processo, mapa de campos) e o fluxo inteiro com banco em memória e o atendente de
verdade (só a chamada ao modelo é simulada): o operacional sai, o jurídico fica na fila, a aprovação sai assinada,
o andamento usa o cadastro do Infinitum e a IA se cala quando um humano entra na conversa.
