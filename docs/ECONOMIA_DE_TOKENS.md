# Economia de tokens no Claude Code

O RTK (https://github.com/rtk-ai/rtk) encurta a saída dos comandos antes de o Claude ler. É gratuito, roda no próprio computador e vem com
o envio de estatísticas desligado. Usamos a edição `oss` (licença Apache-2.0), em versão fixa e com o arquivo conferido na instalação.

- **Windows:** `powershell -ExecutionPolicy Bypass -File deploy\windows\economia_tokens.ps1`
- **Servidor Linux:** `bash deploy/economia_tokens.sh`, com o usuário que usa o Claude Code
- **Ver a economia:** `rtk gain`
- **Desfazer:** `rtk init -g --uninstall`

A instalação vale para todos os projetos daquele usuário, não só este. Reinicie o Claude Code depois.

## O que medimos neste projeto (23/12/2026)

| Comando | Antes | Depois | Corte |
| --- | --- | --- | --- |
| Rodar um teste | 5.375 | 184 | 97% |
| Listar uma pasta | 4.973 | 1.208 | 76% |
| Histórico do git | 1.408 | 714 | 49% |
| Buscar texto | 7.399 | 4.900 | 34% |
| Procurar arquivos | 877 | 719 | 18% |
| Ver uma mudança grande | 29.350 | 27.507 | 6% |

Números em caracteres de saída. É o corte na saída do comando, não na conta inteira.

## O que ele não reduz

Conversa, leitura de PDF, redação de peça e as respostas dos agentes no WhatsApp. Nesses casos, o que economiza é:

1. Um assunto por conversa. Terminou, `/clear`.
2. Modelo mais leve no dia a dia; o mais forte para peça e estratégia.
3. Pedir o trecho ou as páginas que interessam, não o processo inteiro.
4. Usar as skills prontas em vez de colar a instrução toda vez.
