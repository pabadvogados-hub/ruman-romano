# Peças por área (jurídico): catálogo fechado, rascunho em Word e revisão humana

Entrega C3 do contrato (`docs/ESCOPO.md`): peças completas por área, com imagens recortadas dos documentos no ponto do
fato, precedentes clicáveis e nada de precedente inventado. Áreas: **salário-maternidade**, **previdenciário**,
**trabalhista (reclamante)**, **bancário (defesa do devedor)** e **alvará de menores**. Foro: São Paulo, TRT2, TJSP, TRF3.

Nada aqui protocola, envia ou cobra. A peça gerada é um arquivo `.docx` que fica **aguardando revisão humana**.

## Onde fica cada coisa

| O quê | Arquivo | Dono |
|---|---|---|
| Rota da API (`/api/pecas-area`) | `SISTEMA/backend/app/routers/pecas_area.py` | este módulo |
| Catálogo fechado: 5 áreas, 5 peças cada, variantes, esqueleto, pontos de atenção | `SISTEMA/backend/app/juridico/agentes_pecas.json` | este módulo |
| Checklist de documentos por área e por peça | `SISTEMA/backend/app/juridico/checklists_documentos.json` | este módulo |
| Resolver do catálogo e conferência (`python -m app.juridico.catalogo`) | `SISTEMA/backend/app/juridico/catalogo.py` | este módulo |
| Prompts: redatora comum e um por área | `SISTEMA/backend/app/juridico/agentes/*.md` | este módulo |
| Montagem da peça (texto marcado -> .docx, hiperlinks, recortes, assinatura) | `SISTEMA/backend/app/juridico/documento.py` | este módulo |
| Pedido à IA e busca de precedentes | `SISTEMA/backend/app/juridico/redacao.py` | este módulo |
| Cliente da jurisprudência (API) | `SISTEMA/backend/app/juridico/jurisprudencia.py` | este módulo |
| Formato provisório (fonte, margens, cabeçalho neutro) | `SISTEMA/backend/app/juridico/formato.json` | este módulo |
| Perfil de estilo a partir de peças reais | `SISTEMA/backend/app/juridico/extrair_dna.py` e `DNA_ESCRITORIO.md` | este módulo |
| Equipe e OAB (lido, não editado aqui) | `SISTEMA/backend/app/juridico/equipe.json` | dono da equipe |
| Tela | `SISTEMA/frontend/dist/pecas-area.js` e `peca-agentes.js` (cartão da área e checklist) | este módulo |
| Teste offline | `testes/teste_pecas_area.py` | este módulo |

Peças e anexos ficam em `ESC_PECAS_DIR/pecas_area/` (padrão: `SISTEMA/backend/pecas_geradas/pecas_area/`).
Cada peça tem o `.docx` e um `.json` com o texto marcado e a contagem de pontos para conferir.

## Fluxo

1. A tela manda área, peça e variante. `catalogo.resolver()` confere na lista fechada; fora dela, 400.
2. Documentos: `POST /upload` (PDF, PNG, JPG, DOCX, TXT; até 15 MB). Imagem pode ser recortada na tela
   (`x0,y0,x1,y1` em frações). O recorte da equipe vale sobre o que o modelo sugerir.
3. Precedentes: `POST /jurisprudencia/buscar` pesquisa nos tribunais da área (`redacao.TRIBUNAIS_POR_AREA`) e devolve
   itens numerados com link. Só itens dessa busca, do próprio usuário e da mesma área entram na peça.
4. `POST /gerar`: a IA (assinatura do Claude, `claude_plano`) escreve o texto com as marcações. Se a IA não responde,
   a rota devolve 503 e nada é gravado.
5. `documento.montar()` converte para `.docx`. A rota devolve contagem e `status: aguardando_revisao`.

## Marcações no Word

| Marcação no texto | Aparece no .docx | Quando |
|---|---|---|
| `[CONFERIR: ...]` | vermelho, negrito | fato sem documento no caso |
| `[PREENCHER: ...]` | amarelo | dado que não veio no caso |
| `[PENDENTE: ...]` | vermelho | dado que falta no cadastro (OAB do Dr. Daniel) |
| `[IMAGEM: id \| x0,y0,x1,y1]` | recorte do anexo no ponto do fato | prova em documento |
| `[JUR: n]` | link clicável com processo, órgão e data | precedente verificado (da busca) |
| `[JURBUSCA: termo \| tribunal]` | vermelho + link de busca no site do tribunal | tese sem precedente verificado |

Também vira `[CONFERIR]` automaticamente número de processo (padrão CNJ) que não veio de precedente verificado, e
`[JUR: n]` fora da lista.

## Jurisprudência

- Nunca inventada: a IA só cita o número de um resultado da busca. Ementa, número e órgão vêm da busca.
- Link de busca (`google.com/search` com `site:` do tribunal) não é precedente: fica em vermelho no Word até alguém achar a decisão.
- Tribunais usados: TRF3 (maternidade e previdenciário), TRT2 e TST (trabalhista), TJSP e STJ (bancário e alvará).
  Os códigos de tribunal na API do Jurisprudencias.ai devem ser conferidos na documentação antes de usar em produção.

## Sócio e assinatura

- Maternidade, previdenciário e trabalhista: Dra. Elaine Ruman (OAB/SP 176.468, de `equipe.json`).
- Bancário e alvará: Dr. Daniel Romano. A OAB ainda não está cadastrada: a peça sai com `[PENDENTE: OAB ...]` em vermelho.
- O cabeçalho é neutro e provisório (`formato.json`). Timbrado definitivo: pendente, depende da Dra. Elaine.

## Testar

Na raiz do projeto, sem rede e sem IA de verdade:

    python -X utf8 testes/teste_pecas_area.py

Confere o catálogo, abre o `.docx` gerado (marcações, hiperlinks, imagem recortada, assinatura), a extração do DNA e as
permissões da API (401 sem login, 404 para anexo ou peça de outra pessoa, 400 para peça fora da lista, 503 sem IA).

## Pendências e limites

- **DNA**: estilo do escritório pendente. Ver `DNA_ESCRITORIO.md`. O formato atual é provisório.
- **Timbrado**: pendente. O cabeçalho é texto neutro.
- **OAB do Dr. Daniel**: não cadastrada. Campo vermelho até o cadastro (`juridico/equipe.json`, dono da equipe).
- **PDF e Word enviados**: o texto não é lido nesta versão; ficam como referência. Só imagem é recortada.
  Para inserir página de PDF como imagem, é preciso renderizar a página (ainda não feito).
- **Jurisprudência**: só o que a busca devolver. Sem token do Jurisprudencias.ai, a busca volta vazia e a peça segue marcada.
- **Revisão humana**: toda peça passa por advogada antes de protocolar. A rota não tem botão de envio.
- **Ajuste do catálogo**: editar `agentes_pecas.json` mantendo os `id` já usados, depois `python -m app.juridico.catalogo`.
- **Imobiliário**: é a 2a etapa (fev/mar de 2027). Não tem peças nesta entrega.

## Git

O `.gitignore` bloqueia `*.json` por padrão. Para os arquivos deste módulo entrarem no repositório, incluir:

    !SISTEMA/backend/app/juridico/agentes_pecas.json
    !SISTEMA/backend/app/juridico/checklists_documentos.json
    !SISTEMA/backend/app/juridico/formato.json
