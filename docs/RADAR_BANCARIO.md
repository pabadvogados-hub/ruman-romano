# Radar bancário (B1)

Lê o diário oficial (DJEN, CNJ, gratuito) atrás de **busca e apreensão** e **execução** em que um **banco ou financeira** é o autor, organiza o caso e leva para uma tela de triagem. Ninguém é procurado pelo radar: ele só lê e organiza. Quem decide o que fazer é a equipe, com aprovação humana. O primeiro contato é o módulo `abordagem` (B2), fora deste radar.

## O que faz
1. **Coleta** no DJEN por tribunal (padrão TJSP, configurável) e por dois termos, com paginação. Publicações repetidas entre termos contam uma vez.
2. **Filtro de comarca** por texto do órgão (sem acento, parte do nome).
3. **Consolida** por processo: banco como autor, devedor identificado, fase mais urgente, valor da causa quando o texto traz, tipo de ação, pessoa física ou empresa.
4. **Não entra**: processo em segredo de justiça (em nenhum caso), autor que não é banco, processo encerrado (acordo, extinção, arquivamento).
5. **Grava sem repetir** processo entre dias: o que já existe só atualiza fase e última publicação. Mudança de fase vai para o histórico.
6. **Status** de cada processo: `novo`, `em_analise`, `aprovado_abordagem`, `descartado`, `nao_abordar`.
7. **Retenção**: descartado há mais de N dias (`RADAR_RETENCAO_DIAS`, padrão 30) sai da base na rotina diária.
8. **Leitura da inicial**: o PDF dos autos enviado na tela é lido e separa número, valor da causa, autor, réu, contrato, placas e datas. O que o texto não traz vai para "não encontrado no PDF". PDF digitalizado (sem texto) avisa que precisa de OCR.
9. **Pré-parecer** por IA pela assinatura do Claude (`claude_plano`), só com o texto publicado, para conferência.

## Telas e rotas
Tela: `/radar-bancario` (funil, filtros, lista em cartões, ficha do processo). Todo número do funil abre a lista com o mesmo filtro.

| Rota | Quem | O que faz |
| --- | --- | --- |
| `GET /api/radar-bancario/funil` | logado | totais por status, pessoa, sem advogado e urgência |
| `GET /api/radar-bancario/processos` | logado | lista com filtros (status, pessoa, tipo, comarca, banco, fase, urgência, valor, sem advogado, busca) |
| `GET /api/radar-bancario/processos/{id}` | logado | ficha completa, histórico, inicial lida, pré-parecer |
| `POST /api/radar-bancario/processos/{id}/status` | logado | `em_analise`, `descartado`, `nao_abordar` (`aprovado_abordagem` recusado aqui) |
| `POST /api/radar-bancario/processos/{id}/enviar-abordagem` | **admin** | põe o processo na fila de abordagem |
| `POST /api/radar-bancario/processos/{id}/leitura-inicial` | logado | PDF da inicial (até 25 MB) |
| `POST /api/radar-bancario/processos/{id}/pre-parecer` | logado | pré-parecer por IA (503 se a IA não estiver disponível) |
| `POST /api/radar-bancario/varrer` | **admin** | consulta o DJEN (dias de 1 a 30) e grava |

Regras de status: "não abordar" é definitivo (a varredura não reabre, nenhuma transição sai dele). Descartado volta para análise. Enviar para abordagem só de novo ou em análise.

## Rotina diária
```bash
python SYNC/radar_bancario_diario.py                       # simula: lê o DJEN e mostra totais, não grava
python SYNC/radar_bancario_diario.py --enviar              # grava no radar e aplica a retenção
python SYNC/radar_bancario_diario.py --data 2026-12-22 --paginas 2   # um dia fixo
python SYNC/radar_bancario_diario.py --arquivo pubs.json   # publicações salvas, sem rede
```
Não manda mensagem para ninguém. Grava só na tabela `radar_processos`.

## Configuração (variáveis de ambiente RADAR_*)
O servidor precisa exportar estas variáveis ao processo (pedido ao dono de `main_vps.py`/systemd; ver `docs/CONTRATO_TECNICO.md`). Sem elas valem os padrões.
- `RADAR_TRIBUNAIS` (padrão `TJSP`)
- `RADAR_COMARCA` (vazio = todas)
- `RADAR_RETENCAO_DIAS` (padrão `30`)

## Limites (leia antes de usar)
- **Telefone e e-mail não vêm do DJEN.** `enriquecer()` em `app/radar/servico.py` é o ponto de encaixe para um serviço de dados de contato. Hoje não faz nada: nenhum contato é inventado. Antes de ligar, validar base legal e aviso de origem do dado (LGPD).
- **"Parece sem advogado" é estimativa.** Advogado que aparece em 3 ou mais processos do lote é tratado como advogado do banco. Conferir nos autos.
- **Fase, urgência e pessoa física/empresa** saem de palavras-chave e do nome. Conferir antes de qualquer contato.
- **Valor da causa** só aparece quando o texto traz "valor da causa" (ou equivalente) com R$. Sem isso fica vazio.
- **Download automático dos autos** não existe: `baixar_autos()` em `app/radar/inicial.py` é ponto de encaixe e devolve o motivo. Hoje o PDF é enviado pela tela.
- **A API do DJEN é instável**: responde "sucesso" com zero itens às vezes. A consulta tenta de novo, mas zero não prova que o dia não tem publicação.
- **Uso comercial da lista**: antes de qualquer abordagem, a sócia responsável deve validar o modelo (quem contata, o que pode ser oferecido) e a LGPD. O radar só organiza informação pública.

## Testes
`python testes/teste_radar_bancario.py`: offline, sem DJEN nem IA reais. Cobre as regras (segredo, banco como autor, pessoa física e empresa, sem advogado, valor, comarca), a gravação sem repetição, "não abordar" definitivo, retenção, leitura do PDF, paginação e as permissões de cada rota.
