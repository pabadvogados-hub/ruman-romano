# DNA do escritório: estilo das peças (Ruman & Romano Advogados)

**Estado: PENDENTE.** Nenhum estilo foi inventado para este escritório. Até as peças reais chegarem,
o `formato.json` usa um padrão provisório (Times New Roman 12, entrelinha 1,5, justificado, recuo de 1,25 cm,
cabeçalho neutro). Esse padrão não é o do escritório e não deve ser tratado como tal.

## O que falta para fechar o DNA
1. A Dra. Elaine e o Dr. Daniel enviam de 5 a 10 peças reais já protocoladas (.docx), de áreas diferentes se possível.
   Pedir o arquivo Word original, não PDF: o PDF não traz fonte, recuo e entrelinha de forma confiável.
2. Essas peças ficam FORA do repositório (pasta de trabalho local). Nada de cliente vai para o git.
3. Rodar a extração (mede, não decide):

       cd SISTEMA/backend
       python -m app.juridico.extrair_dna "C:/caminho/pecas_reais" --saida "C:/caminho/perfil_dna.json"

   O relatório traz: fonte e tamanho mais usados, alinhamento, recuo mediano da primeira linha, entrelinha mediana,
   margens, cabeçalhos que se repetem, títulos em negrito que se repetem e o bloco final (assinatura).
4. Com o perfil em mãos, a advogada confere item por item e aprova. Só então o `formato.json` muda.
   Cada valor que vier do perfil vira linha nova no `formato.json` com a data e a peça de origem no campo `_doc`.
5. O bloco de assinatura é do sócio responsável pela área (Dra. Elaine Ruman, Dr. Daniel Romano). Nome e OAB vêm de
   `juridico/equipe.json`. A OAB do Dr. Daniel ainda não está cadastrada: sai em vermelho como pendência.

## Regras de estilo que já valem (fixas, não vêm das peças)
- Português formal e claro, sem travessão, sem emoji.
- Título em maiúsculas e negrito; subtítulo em negrito; citação de lei só com texto ou referência verificada.
- Número de processo só quando estiver no caso ou em precedente verificado.

## Quando o DNA entrar
Trocar `formato.json` e, se as peças mostrarem outro padrão de título ou de fecho, ajustar `agentes/base_redatora.md`
(seção "Estrutura e linguagem"). Não mexer no motor (`documento.py`) para isso.
