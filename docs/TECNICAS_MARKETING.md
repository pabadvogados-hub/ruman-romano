# Técnicas de marketing

O que está no sistema, para que serve e como usar. A parte técnica está em `MARKETING.md`.

## O caminho de uma peça

Dor (gancho), objeção, tema que explica, prova a guardar, convite sóbrio. Cada área tem uma matriz com essas quatro colunas, na aba
**Técnicas** da tela Marketing. São temas, não afirmações de direito: quem confere é o sócio, na aprovação.

| Técnica | Quando usar | Formatos |
| --- | --- | --- |
| Quem está certo? | Conflito do dia a dia que divide opiniões | vídeo, carrossel |
| Pergunta direta | Dúvida que a pessoa nunca perguntou | todos |
| Mito ou verdade | Crença errada muito repetida | todos |
| O que guardar | "Não tenho prova" | todos |
| Antes de assinar | Decisão tomada com pressa | vídeo, carrossel |
| A regra em português claro | Tema com nome difícil | vídeo, carrossel |
| Como funciona | Medo do processo ou da demora | vídeo, carrossel |
| Novela curta | Criar lembrança com personagens fixos | vídeo |

## Rotina da semana

1. **Segunda:** ler o Fechamento da semana e montar a próxima.
2. **Terça:** gerar e ajustar os roteiros, revisar a publicidade, mandar para aprovação.
3. **Quarta:** gravar tudo em um bloco. Gerar as artes dos carrosséis.
4. **Quinta:** anexar os vídeos e pôr na fila, com data e horário.
5. **Todo dia:** responder comentário e mensagem. Conteúdo sem resposta perde a pessoa.

## Modelo de campanha para WhatsApp

- **Uma campanha por área**, com objetivo de leads e destino WhatsApp. O nome da campanha é igual ao campo origem do CRM.
- **Mesmo público e mesmo texto, vídeos diferentes.** Só assim dá para saber qual vídeo venceu.
- **Verba no conjunto** no começo, para nenhum vídeo ficar sem entrega. Subir pausada, conferir e só então ligar.
- **Mensagem inicial** com o assunto da área, para o atendimento saber de onde a pessoa veio.
- **Comparar pelo custo por pessoa qualificada**, na aba Anúncios. Vídeo com muito clique e pouca gente qualificada sai.
- **Trocar o vídeo** quando a frequência passar de 3,5. Se a pessoa já viu várias vezes, verba não resolve.
- **Fim de semana, feriado e recesso:** decidir se há quem responda. Sem resposta, é melhor reduzir a verba antes.
- **Público:** sem lista comprada e sem afirmar condição pessoal (gestante, doente, endividado) no texto do anúncio.

## Régua de verba

O sistema recusa mudança acima de 20% de uma vez, ou a menos de 3 dias da anterior, e mostra a escada até o valor desejado. Também não
mexe em campanha que a Meta ainda está aprendendo. Ao confirmar, confere de novo a verba real.

## Retorno de qualificados para a Meta

`SYNC/retorno_meta_socios.py` avisa a Meta quando alguém que clicou no anúncio se qualificou ou contratou, para a entrega buscar perfis
parecidos. Vai só o identificador do clique: sem nome, telefone, conversa ou área. Nasce desligado. Maternidade e previdenciário ficam fora
por padrão, porque envolvem saúde. Ligar depende de decisão dos sócios.

## Skills do Claude Code

`semana-conteudo`, `estrategia-marketing`, `carrossel-e-copy` e `novela`, em `.claude/skills/`.
