# Ruman & Romano Advogados: sistema do escritório

Central de operação do escritório: atendimento por WhatsApp com agentes por área, radar de processos bancários,
controladoria (publicações e prazos), peças e cálculos por área, documentos, reuniões, financeiro e marketing de
cada sócio, painel por área e Portal do Cliente.

Sócios: **Dra. Elaine Ruman** (comercial, trabalhista, previdenciário, salário-maternidade) e **Dr. Daniel Romano**
(operação jurídica, bancário, alvará; imobiliário na 2ª etapa). O nome conjunto é provisório.

## Por onde começar

| Quem | Leia |
| --- | --- |
| Sócios | `docs/GUIA_DOS_SOCIOS.md` (uso, tela por tela) e `docs/PENDENCIAS_DOS_SOCIOS.md` (o que falta decidir) |
| Equipe | `docs/COMECE_AQUI.md` |
| Quem vai instalar | `docs/HANDOFF.md` (ordem de instalação, credenciais, como conferir e como voltar atrás) |
| Quem vai manter | `CLAUDE.md`, `docs/CONTRATO_TECNICO.md`, `docs/STATUS.md`, `docs/MAPA_DO_SISTEMA.md` |
| Escopo combinado | `docs/ESCOPO.md` |

Variáveis de ambiente: `config/.env.example` (todas, com comentário) e os resumos por área em
`docs/ENV_COMERCIAL.md`, `docs/ENV_JURIDICO.md` e `docs/ENV_TELA_PAINEL.md`.

## Estrutura

```
SISTEMA/
  backend/             API FastAPI. app/main_vps.py e a entrada de producao
  backend/app/         modulos: routers/, agentes_ia/, nucleos/ (areas e socios), controladoria_motor/, calculos_motor/
  frontend/dist/       a tela no ar (bundle e blocos .js)
  frontend/portal/     Portal do Cliente
  deploy/deploy.py     envio de mudancas para a VPS, com trava
INTEGRACOES/           Google, ZapSign, Asaas, Meta, e-mail, Infinitum, LegalMail (modulos de conexao)
SYNC/                  rotinas automaticas (ligadas pelo crontab)
deploy/                instalador da VPS, systemd, nginx, crontab, teste local no Windows
config/.env.example    modelo de configuracao (o config/.env real fica fora do git)
docs/                  documentacao
testes/                testes offline (teste_<modulo>.py)
```

## Rodar os testes

```bash
python -X utf8 testes/teste_permissoes.py      # um modulo por vez; cada um roda em menos de um minuto
```

Estado da ultima rodada: `docs/STATUS.md`.

## Instalar e operar

Instalacao na VPS Ubuntu 24.04: `docs/HANDOFF.md`. Teste local no Windows: `deploy\windows\iniciar.bat`
(cria `config\.env` a partir do modelo na primeira vez).

Mudanca depois de no ar: `python SISTEMA/deploy/deploy.py --puxar`, a mudanca, `--simular`, depois o deploy.
Regras completas em `CLAUDE.md`.

## Seguranca

- `config/.env`, banco, midia, documentos de cliente e tokens **nunca** vao para o git (`.gitignore`).
- Em producao (`AMBIENTE=producao`) o sistema nao sobe sem `JWT_SECRET`.
- A documentacao automatica da API (`/docs`) fica desligada.
- Nada sai para cliente, banco ou fornecedor sem aprovacao de uma pessoa (ver `CLAUDE.md`).

Os documentos internos citados aqui (escopo, pendencias, abordagem e status) ficam so no repositorio privado dos socios.
