---
name: novela
description: Escreve e produz a novela curta do escritório (vídeo vertical de 20 a 30 segundos com personagens fixos). Usar em "episódio novo", "novela", "vídeo com personagens".
---

# novela

Motor: `MARKETING/NOVELA/novela.py`. Exemplo: `MARKETING/NOVELA/episodios/exemplo_ponto/episodio.json`.

## Uma vez só
1. Copiar `serie.exemplo.json` para `serie.json` e definir nome, perfil, personagens, cores e fecho com os sócios.
2. Aprovar a ficha dos personagens em `personagens/ficha_personagens.png` (criar a pasta). Todas as cenas usam a mesma ficha.
3. Preencher `HEYGEN_API_KEY` no `config/.env`, com a conta do escritório.

## Cada episódio
1. **Roteiro** com três cenas: a personagem traz a dor, a outra explica o tema, a primeira sabe o que fazer. O fecho entra sozinho.
   Cena de 5 a 9 segundos, até 2,5 palavras por segundo, legenda em até 3 linhas.
2. **Conferência jurídica.** `copy_validada` diz quem conferiu e quando. Sem isso o motor não segue.
3. `validar`, depois `imagens`. Olhar cada cena: mãos, rosto, roupa igual à ficha, nada escrito na imagem.
4. `custo` mostra o valor. **Parar e pedir o ok de um sócio para aquele valor.** Só então `clipes --ok-custo`.
5. `montar` e `conferir`. Ouvir as falas marcadas como REVISAR.
6. Anexar o MP4 na peça, na tela Marketing, e seguir a aprovação normal.

Personagens são fictícios. Nunca retratar cliente, juiz, empresa ou pessoa real.
