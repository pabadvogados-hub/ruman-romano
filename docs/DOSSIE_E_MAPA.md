# Dossiê Vivo, Advogado do outro lado e Mapa de Direitos

## Para que serve
**Dossiê Vivo:** o cliente conta o que acontece pelo WhatsApp, por áudio, foto ou mensagem. O sistema guarda o original,
propõe os fatos com data e com as palavras do cliente, e uma pessoa confirma. O resultado é uma linha do tempo com o que
tem prova, o que é só relato e o que ainda falta.

**Advogado do outro lado:** a IA defende a parte contrária e ataca o caso, ou a peça já escrita, para a equipe se
preparar antes do protocolo.

**Mapa de Direitos:** dos fatos confirmados, o sistema aponta o que vale verificar em cada área dos dois sócios. É um
ponto a estudar, não uma conclusão. Quem decide é o advogado.

## Como usar
1. **Abra o dossiê** (menu Jurídico, Dossiê Vivo), de preferência ligado à conversa do WhatsApp.
2. **Peça a autorização do cliente.** O texto sugerido vai para Aguardando aprovação. Quando ele responder, registre em
   Autorização e acesso. Antes disso nada é coletado.
3. **Clique em Trazer novidades.** Chegam os áudios, fotos e mensagens do cliente, e a IA sugere os fatos.
4. **Confira cada sugestão** com as palavras do cliente: confirme, ajuste ou descarte. Ligue as provas ao fato.
5. **Veja O que falta** e mande a pergunta ao cliente, que também passa pela aprovação.
6. **Na aba Outro lado**, peça o ataque ao caso ou à peça (texto colado, Word ou PDF com texto). Marque o que for resolvido.
7. **Baixe** o dossiê em Word ou o pacote com os originais.
8. **No Mapa de Direitos**, marque Vale estudar ou descarte. Se for da área do outro sócio, registre se o cliente
   autoriza compartilhar e encaminhe. O outro sócio recebe só os fatos escolhidos, com nome e telefone do cliente.

Para apresentar: **Ver caso fictício**, na lista de dossiês (só administrador). Ele vem marcado e pode ser apagado.

## Quem pode ver
- Abre o dossiê: o sócio da área, quem o criou e quem o sócio liberar pelo nome. Administrador, sozinho, não abre.
- Consultas, downloads, decisões e encaminhamentos ficam no histórico.
- **O Chat ao Vivo não muda:** quem já vê a conversa continua vendo as mensagens. O sigilo daqui vale para o dossiê.
- Quem administra o servidor tem acesso técnico ao banco e aos arquivos.

## Limites que precisam ser conhecidos
- Só entra mensagem enviada pelo cliente depois da autorização, salvo se ele também autorizar as anteriores.
- A IA lê texto, áudio transcrito, PDF com texto e **o texto escrito em fotos e prints** (atestado, conversa, comunicado).
  Ela copia o que está escrito e não descreve a cena: foto sem texto continua com a pessoa, que inclui o fato.
- O que foi lido na imagem fica separado das palavras do cliente. Letra ruim pode sair errada: confira com o original.
- O Advogado do outro lado só aponta o que se apoia em fato confirmado, em algo que falta ou em trecho da peça. Ponto que
  cita lei ou julgado é descartado, porque o sistema não confere jurisprudência. Não prevê resultado e pode não ver um risco.
- O ataque é estudo interno: não entra no Word, no pacote nem no encaminhamento. O texto da peça não é guardado.
- Fato só é aceito se o trecho citado existir no que o cliente mandou. Data calculada ("ontem") aparece como deduzida.
- As lacunas e o mapa são regras fixas do sistema. Não calculam prazo, não citam lei e podem deixar algo de fora.
- O código SHA-256 mostra que o arquivo é o mesmo que entrou no sistema. Não prova autoria, data nem veracidade.
- Se o cliente retira a autorização, a coleta para e o encaminhamento sem resposta é recolhido. O que já foi guardado
  continua lá: guardar ou eliminar é decisão do advogado responsável.
- O texto de autorização é um modelo e precisa ser aprovado pelos sócios.

## Para quem instala
- Originais: `ESC_DOSSIE_DIR` (vazio usa `SISTEMA/backend/uploads/dossies`). Nunca apontar para a pasta pública de mídia.
- `backup_db.sh` copia também os originais. Se mudar `ESC_DOSSIE_DIR`, informe a mesma pasta na linha do backup.
- Rotina de hora em hora: `SYNC/dossie_diario.py --gravar`, comentada no `deploy/crontab.txt`. Não manda mensagem.
- Transcrição de áudio precisa de `STT_API_KEY`. A leitura dos fatos usa a ponte da assinatura.
- Regras: `app/dossie/lacunas.py` e `app/dossie/direitos.py`. Teste: `testes/teste_dossie.py`.
