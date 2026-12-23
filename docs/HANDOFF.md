# Handoff: instalação e operação na VPS

Para quem vai instalar e manter o sistema. Os sócios estão em `docs/GUIA_DOS_SOCIOS.md`. O que ainda depende deles
está em `docs/PENDENCIAS_DOS_SOCIOS.md`. O estado de cada item do escopo está em `docs/STATUS.md`.

## 0. Antes de começar

Não instale enquanto estes três pontos não estiverem resolvidos:

1. **Acesso ao repositório.** O código está num repositório privado. Quem instala precisa de acesso de leitura (chave de
   deploy na VPS).
2. **Domínio.** `sistema.escritorio.adv.br` é um nome provisório. Com o nome real, o DNS aponta o registro A para o IP da VPS.
3. **Credenciais dos fornecedores** (Asaas, ZapSign, Meta, WhatsApp, Infinitum, Groq, etc.) entregues pelos sócios
   diretamente ao técnico, por canal seguro. Não por WhatsApp nem e-mail comum.

## 1. VPS

- Ubuntu 24.04, root com chave SSH. Mínimo 1 vCPU e 4 GB de RAM (o instalador avisa abaixo de 4 GB). Sistema de banco
  SQLite, um processo só.
- O servico roda com **um** processo (`--workers 1`). Nao aumente: filas e travas ficam na memoria.
- Fuso: `timedatectl set-timezone America/Sao_Paulo` (o instalador já tenta).
- Firewall: o instalador libera SSH e Nginx Full e ativa o `ufw`. Não feche a sessão de SSH antes de testar.

## 2. Ordem de instalação (uma vez)

Rodar como root, na VPS, nesta ordem.

```bash
# 2.1 código em /opt/escritorio (depende do item 0.1)
git clone <endereco-do-repositorio> /opt/escritorio
cd /opt/escritorio

# 2.2 configuração: copiar o modelo e preencher o mínimo (secao 4, linha "Base")
cp config/.env.example config/.env
nano config/.env
#   AMBIENTE=producao (ja vem)
#   ESCRITORIO_NOME, ESCRITORIO_NOME_CURTO, ESCRITORIO_CIDADE, ESCRITORIO_UF, ESCRITORIO_EMAIL
#   EQUIPE_EMAIL_ELAINE, EQUIPE_EMAIL_DANIEL, EQUIPE_EMAIL_AUTOMACAO
#   SOCIO_ALERTA_TEL_ELAINE, SOCIO_ALERTA_TEL_DANIEL (WhatsApp pessoal, so digitos com DDI)

# 2.3 instalador (usuario escsistema, venv, banco, servico, nginx, firewall, HTTPS)
bash deploy/instalar_vps.sh sistema.escritorio.adv.br email-do-escritorio@dominio
#   o instalador gera JWT_SECRET e CRON_TOKEN no config/.env sozinho e
#   grava ESCRITORIO_DOMINIO. Ele NAO liga as rotinas do crontab.

# 2.4 primeiros usuarios (banco vazio, ids fixos 1, 2 e 3)
cd /opt/escritorio/SISTEMA/backend
sudo -u escsistema ESC_CONFIG_ENV=/opt/escritorio/config/.env \
  /opt/escritorio/venv/bin/python seed_equipe.py \
  "$(grep ^EQUIPE_EMAIL_ELAINE= /opt/escritorio/config/.env | cut -d= -f2)" \
  "$(grep ^EQUIPE_EMAIL_DANIEL= /opt/escritorio/config/.env | cut -d= -f2)" \
  "$(grep ^EQUIPE_EMAIL_AUTOMACAO= /opt/escritorio/config/.env | cut -d= -f2)"
#   As senhas aparecem UMA vez. Anote e entregue a cada socio. Nao ficam gravadas.
#   Rode UMA vez. Para trocar senha depois, use --redefinir-senhas (sem isso, quem ja existe nao muda).
#   Se o banco nao estiver vazio, o seed avisa que os ids nao batem: pare e confira.

# 2.5 rotinas: so backup e transcricao ficam ativos (deploy/crontab.txt)
crontab -u escsistema /opt/escritorio/deploy/crontab.txt
crontab -u escsistema -l
```

## 3. Como conferir a instalação

| Passo | Comando ou tela | Resultado esperado |
| --- | --- | --- |
| Servico no ar | `systemctl is-active esc-sistema` | `active` |
| Health | `curl -s http://127.0.0.1:8000/health` | resposta com status ok |
| Log de partida | `journalctl -u esc-sistema -n 200 --no-pager` | sem traceback no inicio |
| Modulos | login de admin, depois `GET /api/sistema/modulos` | todos carregados, nenhum com falha |
| Tela | `https://<dominio>` | tela de login; entra com a conta da socia; menu aparece |
| HTTPS | navegador | cadeado valido (o certbot precisa do DNS apontado) |
| Backup | `/opt/escritorio/backup_db.sh` rodado a mao | linha "backup ok" e arquivo `.db.gz` em `/opt/escritorio/backups` |
| Rotinas | `crontab -u escsistema -l` | so as linhas de backup e de transcricao sem `#` |

Erro de JWT_SECRET no log: `config/.env` sem o segredo. Rode de novo `deploy/instalar_vps.sh` ou gere o valor.

## 4. Credenciais por módulo

Tudo entra em `config/.env` (modelo em `config/.env.example`, com comentário por variável). Não coloque valor
no código nem no repositório. A coluna "sem isso" diz o que fica parado; o resto do sistema continua.

| Módulo | Variáveis | Quem fornece | Sem isso |
| --- | --- | --- | --- |
| Base | `AMBIENTE`, `JWT_SECRET`, `CRON_TOKEN`, `WEBHOOK_SECRET`, `ESCRITORIO_*`, `ESCRITORIO_DOMINIO` | instalador, socios (nomes, endereço, OAB da sociedade) | sistema não sobe em producao sem JWT |
| Equipe | `EQUIPE_EMAIL_ELAINE`, `EQUIPE_EMAIL_DANIEL`, `EQUIPE_EMAIL_AUTOMACAO`, `SOCIO_ALERTA_TEL_ELAINE`, `SOCIO_ALERTA_TEL_DANIEL` | socios | sem alerta pessoal; avisos ficam so como nota interna |
| WhatsApp do escritorio | `WA_ATENDIMENTO_TELEFONE`, `WA_ATENDIMENTO_INSTANCIA`, `WA_ATENDIMENTO_TOKEN`, `WA_ATENDIMENTO_CLIENT_TOKEN`, `WA_ATENDIMENTO_NOME` | provedor de WhatsApp (Z-API ou D-API, conforme a conta) | atendimento e agentes sem canal |
| WhatsApp por socio | `WA_COMERCIAL_ELAINE_*`, `WA_CLIENTES_ELAINE_*`, `WA_COMERCIAL_DANIEL_*`, `WA_CLIENTES_DANIEL_*` (mesmos 5 campos) | provedor, uma linha por socio e papel | numero do socio nao aparece na fila |
| Aprovacao | `APROVACAO_EMAILS`, `APROVACAO_ALERTA_TEL` | socios | mensagem ao cliente fica na fila sem aviso |
| IA pela assinatura | `ESC_CLAUDE_PONTE`, `ESC_PONTE_TOKEN`, `ESC_PONTE_PORTA`, `ESC_CLAUDE_BIN`, `CLAUDE_CODE_OAUTH_TOKEN` | assinatura do Claude (login feito na VPS, ver secao 5.1) | agentes e pecas caem no caminho honesto de "pessoa assume" |
| Transcricao | `STT_API_KEY`, `STT_BASE_URL`, `STT_MODEL` | conta do Groq (ou OpenAI) | reunioes e ligacoes sem transcricao |
| Infinitum (sistema juridico) | `INFINITUM_PUBLIC_TOKEN`, `INFINITUM_BASE_URL`, `INFINITUM_ORG_ID`, `INFINITUM_RESPONSAVEL_ID`, `INFINITUM_POP_*`, `INFINITUM_FASE_*`, `INFINITUM_CAMPO_*`, `INFINITUM_DB_CLIENTES`, `INFINITUM_DB_PROCESSOS`, `INFINITUM_WEBHOOK_SECRET`, `ATENDIMENTO_CANAL` | Infinitum (API publica) | prazos, cadastros e atendimento pelo Infinitum param |
| Prazos (DJEN) | `PRAZOS_OABS`, `PRAZOS_DIAS_JANELA`, `PRAZOS_RESUMO_TEL`, `PRAZOS_RESUMO_EMAIL`, `PRAZOS_ESTADO_DB` | OAB dos advogados (dado dos socios) | nao le o DJEN |
| Controladoria (publicacoes) | `SYNC_API_TOKEN`, `SYNC_API_BASE`, `SYNC_CACHE_SEGUNDOS`, `CONTROLADORIA_ALERTA_TEL`, `CONTROLADORIA_LEMBRETE_*` | fornecedor da fonte de publicacoes (SNC/SYNC) | tela Publicacoes mostra "SYNC nao configurado" (503) |
| Google (Drive, Agenda) | `GOOGLE_OAUTH_CREDENTIALS` (arquivo `config/oauth_credentials.json`), `ESC_TOKEN_GOOGLE` (`config/token.json`), `GOOGLE_PASTA_RECLAMANTE`, `GCAL_ESC_ID`, `GOOGLE_SHEETS_CONTRATOS_ID` | conta Google do escritorio e projeto Google Cloud | documentos ficam so na pasta local; sem agenda |
| E-mail | `ESC_SMTP_USUARIO`, `ESC_SMTP_SENHA`, `ESC_EMAIL_REMETENTE`, `ESC_GMAIL_ESCRITORIO_TOKEN` | conta de e-mail do escritorio | sem envio de copia e sem leitura de intimacoes por e-mail |
| LegalMail (IMAP) | `LEGALMAIL_IMAP_HOST`, `LEGALMAIL_IMAP_PORTA`, `LEGALMAIL_IMAP_USUARIO`, `LEGALMAIL_IMAP_SENHA`, `LEGALMAIL_IMAP_PASTA`, `LEGALMAIL_REMETENTE`, `LEGALMAIL_IMAP_DIAS` | LegalMail | integracao aparece como "falta credencial" |
| ZapSign (assinatura) | `ZAPSIGN_API_TOKEN_ELAINE`, `ZAPSIGN_API_TOKEN_DANIEL`, `ZAPSIGN_AUTH_MODE`, `ZAPSIGN_ADVOGADA_EMAIL`, `ZAPSIGN_ADVOGADA_NOME` | conta ZapSign de cada socio | contrato nao vai para assinatura |
| Asaas (cobranca) | `ASAAS_API_TOKEN_ELAINE`, `ASAAS_API_TOKEN_DANIEL` | conta Asaas de cada socio | tela Financeiro dos socios sem cobranca |
| Financeiro (envio) | `FIN_SMTP_HOST`, `FIN_SMTP_PORTA`, `FIN_SMTP_USUARIO`, `FIN_SMTP_SENHA`, `FIN_ANEXOS_DIR`, `FIN_NF_*` (nota fiscal, so com decisao) | conta de e-mail do financeiro | sem envio de cobranca por e-mail |
| Meta (marketing) | `META_ADS_TOKEN_ELAINE`, `META_AD_ACCOUNT_ID_ELAINE`, `META_ADS_TOKEN_DANIEL`, `META_AD_ACCOUNT_ID_DANIEL` | portfolio Meta de cada socio | tela Marketing sem dados |
| Retorno para a Meta | `META_DATASET_ID_*`, `META_PAGE_ID_*`, `META_RETORNO_AREAS` | conjunto de dados e pagina de cada socio | a Meta nao sabe quem se qualificou |
| Instagram | `INSTAGRAM_TOKEN_*`, `INSTAGRAM_ID_*` e `PUBLIC_BASE_URL` com https | conta profissional de cada socio, ligada a pagina | a peca fica na fila; nada e publicado |
| Artes e novela | `MKT_COR_*`, `MKT_FONTE*`, `HEYGEN_API_KEY` (servico pago, so para a novela) | identidade definida pelos socios; conta HeyGen do escritorio | artes nas cores provisorias; novela sem video |
| Radar bancario | `RADAR_TRIBUNAIS` (padrao TJSP), `RADAR_COMARCA` (vazio = todas), `RADAR_RETENCAO_DIAS` (30) | nenhuma: DJEN e publico | sem radar; nada a obter |
| Abordagem | `ABORDAGEM_ON` (0), `ABORDAGEM_NUMERO_ID`, `ABORDAGEM_TETO_DIA` (20), `ABORDAGEM_AUDIO_URL` | numero separado da assessoria (decisao do Dr. Daniel) | fica desligada. So liga com parecer e a partir de 11/01/2027 |
| Painel e relatorio semanal | `PAINEL_WHATSAPP_ELAINE`, `PAINEL_WHATSAPP_DANIEL`, `PAINEL_RELATORIO_ENVIO` (0) | socios | relatorio nao sai |
| Recesso | `RECESSO_INICIO`, `RECESSO_FIM`, `RECESSO_VOLTA` | ja no modelo (18/12/2026 a 10/01/2027; volta 11/01/2027) | padrao do codigo |
| Areas de IA | `NUCLEO_<AREA>_ON` (1; imobiliario 0), `PRODUTO_VALOR_<AREA>` (0) | socios | liga e desliga por area sem codigo |
| Pecas | `ESC_PECAS_DIR`, `ESC_MODELOS_PECAS_DIR`, `ESC_MARGEM_*_CM`, `ESC_TAMANHO_PECA`, `ESC_ENTRELINHA_PECA`, `ESC_RECUO_PECA_CM`, `JURISPRUDENCIAS_AI_TOKEN` | socios (timbrado e DNA de escrita); conta Jurisprudencias.ai | pecas saem com [PENDENTE] |
| Portal do cliente | `PORTAL_RESULTADO_EMAILS`, `PORTAL_VIDEOS_URL`, `PUBLIC_BASE_URL` | socios | tela Resultado do Portal da 403 para todos |
| Voz dos agentes internos (opcional) | `ELEVENLABS_API_KEY` | decisao dos socios | desligada: os agentes internos respondem so por texto. E servico pago, fora da assinatura |

Ferramentas de conferência que já existem no repositório (rodar na VPS, sem `--enviar` onde houver):

- Infinitum: `python INTEGRACOES/infinitum.py --testar`, depois `--mapa` (lista ids e imprime as linhas do `.env`).
- Asaas: `python INTEGRACOES/asaas_integration.py` (testa a conexao com os tokens do `.env`).
- Painel "Integracoes" (menu, so admin): cada conexao aparece como conectada, nao testada, falta credencial ou erro.

## 5. Ligar, em ordem

Ligue uma etapa por vez. Para cada uma: colocar a variável em `config/.env`, `systemctl restart esc-sistema`,
conferir a coluna "Como conferir", e só então seguir. Desfazer: secao 7.

### 5.1 IA pela assinatura (ponte)
1. Instalar o Claude Code como root na VPS e fazer o login (`claude login`), com a conta de assinatura do escritorio.
2. Criar `config/claude_ponte.json` com os tetos diarios (formato no `SYNC/claude_ponte.py`).
3. `systemctl enable --now esc-claude-ponte` (o instalador copia a unidade, mas nao liga).
4. Conferir: `cd /opt/escritorio/SISTEMA/backend && sudo -u escsistema ESC_CONFIG_ENV=/opt/escritorio/config/.env /opt/escritorio/venv/bin/python -m app.claude_plano`. A bateria tem que terminar sem falha.

### 5.2 Equipe e alertas
- Conferir na tela Usuarios (admin) que a Dra. Elaine, o Dr. Daniel e a automacao existem com os e-mails certos.
- Mandar um alerta de teste pelo painel ou conferir o log; o aviso so sai quando `SOCIO_ALERTA_TEL_*` esta preenchido.

### 5.3 WhatsApp do escritorio
1. Preencher `WA_ATENDIMENTO_*` e reiniciar. A linha aparece em Chat ao Vivo.
2. Mandar mensagem de um celular de teste. Ela aparece no Chat. **Nenhum agente responde ainda**: a resposta automatica depende das areas ligadas (5.5).
3. Depois, `WA_COMERCIAL_*` e `WA_CLIENTES_*` de cada socio, com a mesma conferencia.
- Conferir: a mensagem de teste chega ao Chat com o numero certo, e o numero da socio aparece em Contatos/CRM.

### 5.4 Painel por area e Controladoria
- Painel por area (menu Gestao): nao precisa de credencial. Conferir que as quatro contagens abrem a lista que as compoe.
- Controladoria: `SYNC_API_TOKEN` e `SYNC_API_BASE`. Conferir: a tela Publicacoes deixa de mostrar 503.
- Prazos pelo DJEN: `PRAZOS_OABS` e `PRAZOS_RESUMO_TEL`. Rodar `python SYNC/prazos_djen_diario.py` **sem** `--enviar` (so simula). Se o resultado estiver certo, descomentar a linha `30 7` e a de `18` do crontab.

### 5.5 Areas dos agentes
- Cada area liga em `NUCLEO_<AREA>_ON` (padrao 1; imobiliario 0). Ligar uma area so depois que os socios revisaram as conversas de teste (`docs/exemplos/CONVERSAS.md` mostra o tipo de resposta esperada).
- Pausar um agente sem mexer na VPS: tela Agentes (admin) ou `NUCLEO_<AREA>_ON=0`.
- Conferir: a conversa de teste cai na area certa e, nos casos de pessoa, aparece em "Aguardando aprovacao" ou com a equipe.

### 5.6 Infinitum
- Preencher `INFINITUM_*` (use `--mapa` para os ids). Conferir com `--testar`. Na tela Integracoes a conexao vira "conectada".

### 5.7 Reunioes e documentos
- `STT_API_KEY`. Conferir: enviar um audio curto de teste em Reunioes; a transcricao aparece.
- Documentos: funciona com a pasta local. Conectar o Google Drive so depois de 5.8.

### 5.8 Google (Drive e Agenda)
- O fluxo de autorizacao do Google (`InstalledAppFlow.run_local_server`) abre um navegador. Na VPS, sem navegador, gerar o `token.json` numa maquina com navegador, usando o mesmo `oauth_credentials.json`, e copiar para `config/token.json` (permissoes `640`, dono `root:escsistema`).
- Fluxo exato a confirmar: o repositorio nao tem um comando dedicado para isso. Conferir: Integracoes mostra Google como conectado.

### 5.9 Financeiro dos socios
- `ASAAS_API_TOKEN_ELAINE` e `ASAAS_API_TOKEN_DANIEL`, `ZAPSIGN_API_TOKEN_*`. Conferir: tela Financeiro dos socios (so socios) mostra as cobrancas de cada conta.
- Regua de cobranca: linha de `SYNC/regua_cobranca_socios.py` so depois de os socios aprovarem o texto e o canal. O aviso ao cliente nao sai sem aprovacao.
- Nota fiscal (`FIN_NF_*`): nao ligar sem decisao dos socios. `FIN_NF_AUTO_ATIVO` fica 0.

### 5.10 Marketing (Meta)
- `META_ADS_TOKEN_*` e `META_AD_ACCOUNT_ID_*` por socio. Conferir: tela Marketing (so socios) mostra o gasto e os leads da conta.
- Instagram: `INSTAGRAM_TOKEN_*` e `INSTAGRAM_ID_*`. Permissoes: `instagram_basic`, `instagram_content_publish`, `instagram_manage_insights`. Conferir: na tela, aprovar uma peca simples, por na fila e clicar em "Publicar agora"; o link aparece na fila. So depois descomentar as linhas de `publicar_instagram.py`.
- TikTok e YouTube: sem conector. A peca fica na fila e alguem publica no aplicativo.
- Retorno de qualificados: rodar `python SYNC/retorno_meta_socios.py` sem `--enviar`, conferir a lista e so entao descomentar a linha. Depende de decisao dos socios.

### 5.11 Radar bancario e abordagem
- Radar: sem credencial. Antes de ligar a linha das 7h, rodar `python SYNC/radar_bancario_diario.py` sem `--enviar` num dia com publicacao conhecida. Se o resultado vier vazio sem explicacao, nao ligar (ver pendencias do STATUS, item B1).
- Abordagem: `ABORDAGEM_ON=0` ate a decisao do Dr. Daniel e o parecer. Nao antes de 11/01/2027. Ver `docs/ABORDAGEM_E_COMPLIANCE.md`.

### 5.12 Relatorio semanal
- `PAINEL_WHATSAPP_*` e `PAINEL_RELATORIO_ENVIO=1`. Descomentar a linha de segunda das 8h. Conferir: chega a mensagem de teste (rode `SYNC/relatorio_semanal_socios.py` sem `--enviar` antes).

### 5.13 Rotinas do crontab restantes
Ative uma linha de cada vez, na ordem em que o bloco aparece, e só depois que a integracao dela estiver conferida.
Linhas que mandam mensagem a cliente ou a socio nao entram sem aprovacao dos socios (ver o comentario de cada bloco).

## 6. Checklist de saúde (depois de ligar)

- `journalctl -u esc-sistema --since "1 hour ago" --no-pager | grep -i traceback` sem resultado novo.
- `/var/log/escritorio/*.log` sem erro repetido a cada minuto.
- Backup diario: `ls -la /opt/escritorio/backups` com um arquivo por dia (14 dias).
- Certificado: `certbot certificates` com validade acima de 30 dias (renovacao automatica do certbot).

## 7. Como voltar atrás

- **Desligar uma área, um agente, a abordagem ou o relatório:** colocar `0` na variável (`NUCLEO_<AREA>_ON`, `ABORDAGEM_ON`, `PAINEL_RELATORIO_ENVIO`) e `systemctl restart esc-sistema`. Não precisa mexer no código.
- **Desligar uma rotina do crontab:** comentar a linha, depois `crontab -u escsistema /opt/escritorio/deploy/crontab.txt` (ou reinstalar a versão salva; ver próximo item).
- **Voltar o crontab inteiro:** antes de trocar, guardar com `crontab -u escsistema -l > /opt/escritorio/backups/crontab_antes.txt`. Para voltar: `crontab -u escsistema /opt/escritorio/backups/crontab_antes.txt`.
- **Voltar o `.env`:** guardar uma cópia antes de cada mudança (`cp config/.env config/.env.antes-AAAAMMDD`). Para voltar, copiar de volta e reiniciar.
- **Voltar o banco:** parar o servico, restaurar o backup e subir de novo:
  ```bash
  systemctl stop esc-sistema
  mkdir -p /opt/escritorio/backups/fora-de-uso
  # mova (nao apague) os arquivos -wal e -shm do banco, se existirem, para fora-de-uso
  gunzip -c /opt/escritorio/backups/sistema_esc_AAAAMMDD_HHMMSS.db.gz > /opt/escritorio/SISTEMA/backend/sistema_esc.db
  chown escsistema:escsistema /opt/escritorio/SISTEMA/backend/sistema_esc.db
  systemctl start esc-sistema
  ```
  Restaurar o banco apaga tudo que foi feito depois do backup. Avise os socios antes.
- **Voltar uma mudanca de código na VPS:** o deploy guarda cópia dos arquivos substituídos em `backend/_deploy_backups/<data>/` na própria VPS. Copie de volta o arquivo daquela pasta e reinicie.
- **Parar tudo:** `systemctl stop esc-sistema` (o site fica fora). O crontab pode ficar; as linhas ativas são só backup e transcrição.

## 8. Pendências técnicas (para quem mantém o código)

Nada disso bloqueia a instalação.

1. **Instalação nunca feita numa VPS.** `instalar_vps.sh`, nginx e systemd foram lidos e conferidos, não executados.
   Reserve tempo para ajuste na primeira vez.
2. **Radar bancário sem caso real.** As consultas ao DJEN em 22 e 23/12 voltaram vazias. Confira num dia útil com
   publicação conhecida antes de ligar a rotina.
3. **Landing pages trabalhistas.** Falta mapear os campos do cálculo de rescisão e do quiz de assédio: depende das páginas.
4. **Publicação em redes sociais.** Não existe conector de Instagram, TikTok ou YouTube. A fila guarda o conteúdo aprovado.
5. **Calendários e tetos.** Prazos de TJSP, TRT2 e TRF3 e valores do INSS não confirmados em ato oficial
   (`docs/FONTES.md`). Os prazos saem com aviso de conferir.
6. **Responsável padrão das tarefas.** Sem indicação, a tarefa vai para o Dr. Daniel (`dona_das_tarefas` em
   `juridico/equipe.json`). Os sócios ainda vão dizer quem recebe e protocola o trabalhista.
7. **Ramal de voz.** O console do navegador mostra 404 em `/api/voz/credenciais` para quem não tem ramal. É esperado.
8. **Rotinas e módulos retirados.** Discagem automática, trilha de metas por vendedora, painel de TV e rotinas de leads
   de outro desenho saíram do código. Quem desenvolveu guarda a versão anterior.
9. **Comentários antigos.** Alguns comentários do código falam em "Dra. Advogada" ou "Dr. Titular" como papel. Não
   aparecem na tela nem nos textos da IA.
10. **Nome do escritório.** `deploy/personalizar.py` troca a marca em todos os arquivos. Rode numa cópia, com
    `--simular` primeiro, quando os sócios decidirem o nome.

## 9. Arquivos de referencia

- `config/.env.example`: todas as variáveis, com comentário.
- `deploy/crontab.txt`: rotinas, com a condição para ligar cada uma.
- `deploy/instalar_vps.sh`, `deploy/systemd/`, `deploy/nginx/`: instalação e serviços.
- `SISTEMA/deploy/deploy.py`: envio de mudanças para a VPS (rodar do computador de quem faz a mudança, com `VPS_*` no `.env`).
- `docs/MAPA_DO_SISTEMA.md`: módulos, telas e robôs.
- `CLAUDE.md`: regras para quem mexer depois.
