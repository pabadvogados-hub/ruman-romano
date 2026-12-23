# Marketing por sócio

Módulo `marketing_socios`: duas contas de anúncio da Meta (uma por sócio), custo por lead qualificado cruzado com o CRM,
propostas de otimização com confirmação, conteúdo com revisão de publicidade, fila de publicação e melhor horário.

## O que o módulo faz

| Parte | Onde | Como funciona |
| --- | --- | --- |
| Painel | `SISTEMA/backend/app/marketing/servico.py` (`painel`) | Gasto, leads na Meta, leads no CRM, qualificados e desqualificados por campanha. Cruza pelo nome da campanha na origem da conversa. |
| Listas | `painel/leads` | Cada número do painel abre a lista de conversas que o compõe (mesmo período e mesmo filtro). |
| Sugestões | `servico.sugestoes` | Cada sugestão traz o motivo em texto. Pausa e verba viram proposta, nunca mudança direta. |
| Propostas | `/api/marketing-socios/acoes` | Proposta fica pendente. Só um admin (sócio) confirma, e só então a Meta é alterada. |
| Conteúdo | `marketing/ia.py`, `marketing/oab.py` | Roteiro de vídeo e texto de carrossel pela assinatura do Claude. Revisão automática antes de aprovar. |
| Técnicas e semana | `marketing/tecnicas.py` | 8 técnicas e matriz por área. "Montar a semana" cria de 1 a 7 rascunhos, sem gastar IA. |
| Qualidade | `marketing/qualidade.py` | Tamanho da legenda, tempo de fala, texto com cara de robô e `[CONFERIR]` pendente. |
| Artes | `marketing/artes.py` | Imagens 1080x1350 a partir do roteiro, nas cores de `MKT_COR_*`. |
| Mídias | `marketing/midias.py` | MP4 até 100 MB e imagem até 15 MB, em `media/marketing`, com nome aleatório e endereço público. |
| Anúncios | `servico.anuncios` | Compara cada anúncio por quem se qualificou e por quanto do vídeo as pessoas assistem. |
| Fechamento | `servico.fechamento` | O que repetir, o que cortar e até 3 ações, com os últimos 7 dias. |
| Régua de verba | `marketing/verba.py` | Até 20% por passo, 3 dias entre passos. Confere de novo a verba real ao confirmar. |
| Fila | `marketing/fila.py`, `SYNC/publicar_instagram.py` | Publica no Instagram na hora marcada ou pelo botão. TikTok e YouTube ficam aguardando. |
| Retorno à Meta | `SYNC/retorno_meta_socios.py` | Avisa quem se qualificou, só com o identificador do clique. Nasce desligado. |
| Novela | `MARKETING/NOVELA/novela.py` | Vídeo com personagens fixos. Usa o HeyGen, que é pago. |
| Horário | `marketing/horarios.py` | Só calcula com dado real de publicações medidas (mínimo de 10 por canal). |
| Relatório | `SYNC/relatorio_meta_socios.py` | Texto diário por sócio. Não envia nada. |

## Quem pode o quê

- **Painel, leads, propostas e cancelar proposta**: quem tem acesso ao financeiro (sócios ou pessoas liberadas).
- **Confirmar mudança na Meta, aprovar conteúdo, reprovar, mandar para a fila, publicar**: admin (sócio), com confirmação na tela.
- **Criar rascunho, gerar roteiro, revisar, mandar para aprovação, registrar métricas**: qualquer login.

## Fluxo do conteúdo

1. Rascunho com título, formato (vídeo, carrossel ou estático), canal, data prevista e briefing.
2. Roteiro gerado pela IA (ou escrito à mão). Mudou o texto, a revisão anterior deixa de valer.
3. Revisão de publicidade. Só um texto sem pontos que bloqueiam pode seguir.
4. Envio para aprovação. Um sócio revisa de novo e aprova ou reprova com motivo.
5. Aprovado entra na fila. A publicação só acontece com a conta do canal conectada.

Com data e horário, a rotina publica sozinha. Peça com mais de 2 horas de atraso não sai: alguém decide na tela. Legenda repetida nos
últimos 90 dias não é publicada de novo.

## Revisão de publicidade (triagem automática)

A revisão aponta, não decide. Ela marca dois níveis:

- **Bloqueia** (impede a aprovação): promessa de resultado ("garantimos", "sem risco", "100%"), taxa de sucesso sem
  base, comparação com outros advogados, superlativo sobre si ("o melhor escritório"), oferta de comissão por indicação.
- **Atenção** (o sócio decide): valores, honorários, desconto ou gratuidade, caso de cliente ou depoimento, "especialista",
  urgência de contratação, prazo prometido.

Base: Código de Ética e Provimento 205/2021 do Conselho Federal da OAB. **Pendência:** a sócia responsável deve conferir
o texto vigente e a lista de regras em `oab.py` antes de usar em escala. A triagem nunca substitui a leitura humana.

## Meta: configuração

No `config/.env` (valores nunca vão para o repositório):

```
META_ADS_TOKEN_ELAINE=        # token de usuário do sistema da conta da primeira sócia (permissão de leitura)
META_AD_ACCOUNT_ID_ELAINE=    # id da conta de anúncios (act_...)
META_ADS_TOKEN_DANIEL=        # o mesmo, para a conta do segundo sócio
META_AD_ACCOUNT_ID_DANIEL=
```

Instagram, retorno à Meta e cores das artes: ver os campos em `config/.env.example`. As técnicas e a rotina da semana estão em
`TECNICAS_MARKETING.md`.

Sem as quatro variáveis, o painel mostra "Meta não configurada" e continua mostrando o CRM. Alterar campanha exige
permissão de escrita no token; se faltar, a Meta recusa e o sistema registra "nada foi alterado".

## Pendências

- Conectar o Instagram de cada sócio. O código foi testado com respostas simuladas, nunca com conta real.
- TikTok e YouTube não têm conector.
- Confirmar qual login é o do sócio para a confirmação de ações (hoje: admin do sistema).
- Padrão de nome: o cruzamento com o CRM usa o campo "origem" da conversa igual ao nome da campanha na Meta. Definir o padrão
  com a equipe de tráfego antes de ligar o painel.
- Motivo de desqualificação: o módulo lê a nota `[DESQUALIFICADO] motivo` gravada pela triagem. Confirmar que o
  atendimento grava essa nota em todos os casos.
- Métricas: no Instagram, `publicar_instagram.py --metricas` preenche sozinho. Nos outros canais, digitar na fila.
- Link no menu: a tela abre em `/marketing`. Conferir se o item de menu aponta para essa rota.
- Dados de tráfego para o funil de janeiro e a campanha de maternidade: ver `FUNIL_PALESTRA.md` e
  `CAMPANHA_MATERNIDADE.md`.

## Regras da casa para qualquer peça

- Sem promessa de resultado, sem percentual de sucesso, sem "garantido", sem "rápido e fácil" como promessa.
- Sem preço, honorário, desconto ou gratuidade no criativo. Sem comparação com outros advogados.
- Sem caso real de cliente. Depoimento só com autorização por escrito e sem identificação.
- Sem urgência para contratar ("últimas vagas", "só hoje").
- Sem atributo pessoal sensível no criativo ou na segmentação (por exemplo, dizer ou sugerir que a pessoa está grávida,
  desempregada ou doente). Conferir também as restrições de segmentação da Meta para temas de saúde.
- Lista de contatos só com consentimento (LGPD). Nada de lista comprada de terceiros.
- Sem emoji no texto do sistema.

## Testes e comandos

- Teste offline: `python testes/teste_marketing_socios.py` (sem Meta, sem IA e sem rede).
- Relatório: `python SYNC/relatorio_meta_socios.py --socio todos --dias 1`.
