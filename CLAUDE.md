# Ruman & Romano Advogados: regras para quem mexer no sistema

Sistema do escritório: dois sócios, um sistema. Dra. Elaine Ruman (comercial, trabalhista, previdenciário,
salário-maternidade) e Dr. Daniel Romano (operação jurídica, bancário, alvará; imobiliário na 2ª etapa).
O nome "Ruman & Romano Advogados" é provisório. Escopo: `docs/ESCOPO.md`. Regras técnicas: `docs/CONTRATO_TECNICO.md`.
Estado atual: `docs/STATUS.md`. O que depende dos sócios: `docs/PENDENCIAS_DOS_SOCIOS.md`.

## Antes de mexer
- Leia o contrato técnico. Um dono por arquivo: arquivo compartilhado (`main_vps.py`, `index.html`, `nucleos/`,
  `agentes_ia/base.py`, `whatsapp/*`, `routers/atendimento.py`, `config/.env.example`, `deploy/crontab.txt`,
  `juridico/equipe.json`) não muda sem pedido ao dono.
- Área, sócio e o que está ligado sempre vêm de `app/nucleos`. Credencial por sócio usa sufixo `_ELAINE` / `_DANIEL`.

## Regras de negócio que não se quebram
- Nada sai para fora (WhatsApp, cobrança, post, protocolo, e-mail) sem aprovação de pessoa ou chave explícita no
  `.env`, desligada por padrão. Mensagem jurídica ao cliente entra na fila `whatsapp/aprovacao`.
- Robô não cita preço nem honorário, não promete resultado, não faz ligação, não manda procurar outro advogado.
- IA só pelo `app.claude_plano` (assinatura, ponte). Nada de API paga nova. Sem IA: caminho de reserva honesto.
- Nunca inventar dado, jurisprudência, publicação, prazo ou lei. Não confirmado aparece como pendente ou "CONFERIR".
- Financeiro e RH: só os sócios (`requer_financeiro`). Ligar, desligar e disparar: `requer_admin`.
- Toda rota exige login (`deps.usuario_atual`).

## Dados e segredos
- Chaves, tokens, telefones e OAB reais ficam só em `config/.env` (fora do git). O repositório tem nomes de variável
  e exemplos fictícios.
- Não abrir `config/.env`, tokens ou arquivos de credencial para copiar valores. Não colar credencial em conversa,
  e-mail ou WhatsApp.
- Nenhum nome, número ou dado de outro escritório entra no repositório.

## Código e testes
- Python: `python -X utf8 <arquivo>`. Testes offline: `python -X utf8 testes/teste_<modulo>.py` (sem rede, sem IA real,
  banco temporário). Rode o teste do módulo que mexeu, e `teste_permissoes.py` se criou ou mudou rota.
- Telas: usar `window.ESCR` e as cores `--esc-*`. Sem emoji. Textos em português com acento. Funciona em 390 px.
  Lista vazia e erro têm mensagem própria. Todo número de painel abre a lista que o compõe.
- Tabela nova: modelo SQLAlchemy no próprio módulo. Nada de ALTER em tabela alheia.
- Variável nova lida pelo código entra no `config/.env.example` na mesma mudança. Rotina nova entra no
  `deploy/crontab.txt` comentada, com a linha "LIGAR DEPOIS DE".

## Deploy e VPS
- Não fazer commit, push ou deploy sem pedido explícito. Não usar a VPS sem pedido.
- Deploy só por `python SISTEMA/deploy/deploy.py`: `--puxar` antes, mudança, `--simular`, depois o deploy.
  Nunca copiar a pasta `app/` inteira para a VPS. Frontend (`SISTEMA/frontend/dist`) não sobe por esse script:
  mudança de tela entra como bloco novo, combinado antes.
- Instalação nova: `docs/HANDOFF.md`. Não rodar `deploy/personalizar.py` na base de trabalho (troca a marca em todos os arquivos).

## Economia de tokens
- Buscar antes de abrir. Em arquivo grande, ler só o trecho. Não abrir `frontend/dist/assets/*.js` inteiro.
- Rodar só o teste do módulo mexido e mostrar só as falhas. Instalação do RTK: `docs/ECONOMIA_DE_TOKENS.md`.

## Documentação
- Documento só quando serve a alguém que vai usar. Não criar relatório .md de cada tarefa.
- Texto para os sócios: linguagem simples, sem jargão de código, sem emoji.
