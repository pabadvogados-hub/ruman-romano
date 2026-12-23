# Variáveis de ambiente: jurídico, controladoria, tarefas e peças

Modelo completo com comentários: `config/.env.example`.

## Sistema jurídico

- `SISTEMA_JURIDICO`: `infinitum` liga a integração Infinitum (`docs/INFINITUM_E_PRAZOS.md`). Vazio = desligado.
- Infinitum: token (Infinitum > Integrações > API Pública); ids saem de `python INTEGRACOES/infinitum.py --mapa`.
- `ESC_RESPONSAVEL_PROCESSO`: responsável padrão do processo (a definir pelos sócios).

## Prazos pelo DJEN

- `OAB` lidas no DJEN, no formato `numero/UF`, separadas por vírgula. Precisa da OAB de cada sócio: pendência
  dos sócios.
- Dias para trás lidos a cada rodada (folga para fim de semana e instabilidade).
- `TEL_REVISORA` ou o telefone próprio recebe o resumo diário; e-mail opcional em cópia.
- Estado da rotina: banco próprio (padrão `SISTEMA/backend/prazos_djen.db`).

## Pré-protocolo e peças

- `ESC_PRODUCAO_DIR`: pasta dos PDFs montados (padrão `/opt/escritorio/producao`).
- `ESC_TIMBRADO_DOCX`, `ESC_MODELO_PECA`, `ESC_TAMANHO_PECA`, `ESC_RECUO_PECA_CM`, `ESC_MARGEM_*_CM`: modelo e
  layout das peças. Timbrado e DNA de escrita: pendência dos sócios.
- Peça não sai sem revisão humana.

## Controladoria e tarefas

- `TAREFAS_COORDENACAO_IDS`: quem pode criar rotina de tarefa para outras pessoas.
- `RH_CONTAS_ROBO`: contas que são robô e não entram como pessoa.

## Cálculos e teses

- Cálculos seguem a regra de cada área e a data de corte combinada. Valores de referência: pendência dos sócios.
- Nada de lei ou índice inventado: o que não estiver confirmado fica marcado "conferir".
