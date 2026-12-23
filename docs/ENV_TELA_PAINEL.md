# Variáveis de ambiente: tela, painel, portal, financeiro e RH

Modelo completo com comentários: `config/.env.example`.

## Financeiro

- `FIN_COM_A_NOME`, `FIN_COM_B_NOME`, `FIN_COM_A_PCT`, `FIN_COM_A_EXTRA_PCT`, `FIN_COM_B_PCT`: comissões. Padrão 0.
  Percentuais: pendência dos sócios.
- `FIN_COM_A_EXCLUIR`, `FIN_COM_B_EXCLUIR`, `FIN_EXCLUIR_FATURAMENTO`: lançamentos que não entram.
- `FIN_COM_VENCIMENTO_DIA`: dia de pagamento das comissões.
- `FIN_SMTP_*`: envio de e-mail do financeiro. `FIN_NF_AUTO_ATIVO=0`: nota fiscal automática desligada até
  haver data de corte e serviço definidos.
- `PLUGGY_*`: Open Finance. Dormente sem chave.
- Asaas: chave e ids conforme `docs/HANDOFF.md`; regras em `docs/FINANCEIRO_DOIS_SOCIOS.md`.

## Portal do Cliente

- `PORTAL_RESULTADO_EMAILS`: quem recebe o resumo de resultado.
- `PORTAL_VIDEOS_URL`: página de vídeos do portal.
- `PORTAL_CADASTRO_TESTE_EQUIPE`: cadastro de teste da equipe; vazio = nenhum.

## RH

- `RH_DOMINIO_EQUIPE`: domínio de e-mail da equipe.
- `RH_PAGAMENTO_DIVIDIDO_IDS`: pessoas com pagamento dividido (a definir).
- `RH_ARQUIVOS_DIR`: pasta dos arquivos de RH no servidor.

## Google e e-mail

- `ESC_TOKEN_GOOGLE`: token gerado em uma máquina com navegador e copiado para o servidor (`docs/HANDOFF.md`).
- `ESC_GOOGLE_SA`: conta de serviço, se usada.
- `ESC_SMTP_*`, `ESC_EMAIL_REMETENTE`: envio de e-mail do escritório.
