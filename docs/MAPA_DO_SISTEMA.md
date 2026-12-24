# Mapa do sistema

## Peças principais

| Parte | Onde está | O que faz |
| --- | --- | --- |
| API | `SISTEMA/backend/app/main_vps.py` | Sobe os módulos (lista `MODULOS`) em 127.0.0.1:8000 |
| Serviço | `esc-sistema.service` (usuário `escsistema`) | Mantém a API no ar |
| Tela | `SISTEMA/frontend/dist/` | Menu e telas no navegador |
| Portal do Cliente | `SISTEMA/frontend/portal/` | Acesso do cliente |
| Robôs | `SYNC/` e `crontab.txt` | Rotinas automáticas (ver abaixo) |
| Conexões | `INTEGRACOES/` | Google, ZapSign, Asaas, Meta, e-mail, Infinitum |
| Áreas | `SISTEMA/backend/app/nucleos/` | Maternidade, previdenciário, trabalhista, bancário, alvará; imobiliário depois |
| IA | `app.claude_plano` | Único ponto de IA. Usa a assinatura do Claude pela ponte local (`esc-claude-ponte`) |
| Banco | `sistema_esc.db` | Dados do sistema (SQLite). Cópia às 3h |

Estado dos módulos: `GET /api/sistema/modulos`.

## Telas do menu

- **Atendimento:** Chat ao Vivo, CRM, Contatos, Raio-x bancário, Agentes, Aguardando aprovação.
- **Jurídico:** Tarefas, Processos, Clientes e Processos, Intimações, Agenda, Publicações, Peças, Cálculos,
  Documentos, Reuniões, Dossiê Vivo, Mapa de Direitos, Assinatura Digital (em construção).
- **Gestão:** Painel por área, Financeiro dos sócios, Marketing, RH, Financeiro / Asaas,
  Resultado do Portal, Integrações, Usuários.

Quem pode ver cada tela: `docs/COMECE_AQUI.md`. Uso de cada tela: `docs/GUIA_DOS_SOCIOS.md`.

## Rotinas automáticas

Hoje ligadas por padrão no `deploy/crontab.txt`:

- backup do banco, todo dia às 3h (14 dias de retenção);
- transcrição de ligações, a cada minuto.

Todas as outras rotinas estão comentadas com a condição para ligar ("LIGAR DEPOIS DE ...").

## Serviços de apoio

- `nginx` (HTTPS, certificado pelo certbot) na frente da API.
- `esc-claude-ponte` (porta 8791) para a IA pela assinatura.
- Backend Python em venv `/opt/escritorio/venv`.

Instalação e ordem de ligar: `docs/HANDOFF.md`.
