# Atendimento por WhatsApp

## Como funciona

- Cada área tem um agente de atendimento. O agente responde a primeira mensagem, faz as perguntas de triagem da área
  e registra a conversa no CRM. Os nomes dos agentes são definidos pelos sócios (pendência na lista de sócios).
- A Clara é o nome padrão do atendimento geral (`ATENDIMENTO_IA_NOME`). Ajustável.
- Horário de atendimento: `ATENDIMENTO_HORARIO` (padrão seg a sex, 9h às 18h). Fora do horário o agente avisa e
  registra a mensagem.
- Recesso forense: enquanto o recesso estiver em vigor, o agente só responde com o aviso de recesso aprovado pelos
  sócios. O texto do aviso ainda depende dos sócios.

## Regras que não mudam

- **Nenhuma resposta jurídica sai sem aprovação.** A resposta vai para "Aguardando aprovação" e só é enviada por
  uma pessoa autorizada (`APROVACAO_EMAILS`, mais os administradores).
- Quando entra item na fila, o aviso vai para `APROVACAO_ALERTA_TEL`.
- O robô não cita honorários, não promete resultado, não pede documento de identidade pelo chat e não manda o
  cliente procurar outro advogado.
- Ligação não é feita pelo robô. Ligação e discagem são de pessoa.
- A IA escreve rascunhos de andamento só se `ANDAMENTO_IA=1`. Mesmo assim o rascunho vai para a fila de aprovação.

## Linhas de WhatsApp

- A linha do escritório é `WA_ATENDIMENTO_*` (telefone, instância, token, nome exibido).
- Cada sócio pode ter linha própria com o sufixo `_ELAINE` ou `_DANIEL`, conforme `config/.env.example`.
- Linha vazia = canal desligado. O resto do sistema continua funcionando.
- O provedor de cada linha (Z-API, D-API ou Infinitum) é escolhido por configuração. Credenciais: `docs/HANDOFF.md`.

## Quem atende e quem aprova (a definir)

| Papel | Quem | Situação |
| --- | --- | --- |
| Aprova resposta jurídica | sócios e quem eles indicarem | a definir |
| Recebe alerta da fila | a definir | a definir |
| Atendimento trabalhista | a definir por sócio | a definir |

Ver `docs/PENDENCIAS_DOS_SOCIOS.md`.

## Como conferir

- Mande uma mensagem de teste de um celular que não é cliente. A conversa aparece no CRM e no Chat ao Vivo.
- Confira que a resposta jurídica de teste aparece em "Aguardando aprovação" e não sai sozinha.
- `GET /api/sistema/modulos` deve listar o módulo de atendimento como carregado.
