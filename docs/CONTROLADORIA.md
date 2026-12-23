# Controladoria: publicações, próximo passo e aviso ao cliente (C1, C2)

Dono: squad de publicações. Arquivos: `SISTEMA/backend/app/publicacoes/`, `SISTEMA/backend/app/routers/publicacoes_cliente.py`,
`SISTEMA/backend/app/controladoria_motor/` (contagem de prazos), `SISTEMA/frontend/dist/publicacoes-cliente.js`,
`SYNC/djen_comunica.py`, `SYNC/prazos_djen_diario.py`, `SYNC/preprotocolo.py`.

## Fluxo

1. **Publicação.** Entra pelo `POST /api/publicacoes-cliente/registrar` (admin) ou pela rotina do DJEN (`SYNC/`).
   Idempotente: a chave é processo + data + início do texto. Mesma publicação não duplica.
2. **Classificação** (`publicacoes/classificador.py`, por regras, sem IA): sentença, ata, audiência designada,
   perícia ou andamento. Na dúvida vira andamento com confiança baixa.
3. **Próximo passo, peça e prazo** (`publicacoes/passos.py`). Sentença abre prazo de recurso pelo ramo
   (cível/federal 15 dias úteis, trabalhista 8, JEC/JEF 10). Essas normas ainda não foram lidas no texto oficial
   (CPC art. 1.003 e CLT art. 895 não conferidos): seguem marcadas "(conferir)". Os demais tipos não têm prazo
   fixo: a equipe lê o despacho.
4. **Contagem** (`controladoria_motor/prazos_tribunal.py`): dias úteis, suspensão 20/12 a 20/01 (CPC art. 220,
   lido em planalto.gov.br), vencimento interno 2 dias antes do termo final. Calendário cadastrado só para o TJSP
   de 2027 (cartaz oficial do TJSP, Provimento CSM 2.850/2026 citado). TJSP 2026, TRT2 (2026 e 2027) e TRF3
   (2026 e 2027) continuam sem datas: o prazo sai com aviso "calendario ... NAO cadastrado, conferir".
   Feriado da comarca e ponto facultativo do Carnaval e do Corpus Christi: ver pendências.
5. **Aviso ao cliente** (`publicacoes/avisos.py`): modelos simples para sentença, ata, audiência e perícia. Antes
   de entrar na fila, o texto passa por checagem (sem prazo, honorário, percentual, "ganhou", travessão, emoji).
   Andamento não tem aviso.
6. **Revisão.** O admin (Dr. Daniel vê a triagem inteira) aprova, descarta ou manda o rascunho para a fila.
   `enviar_aviso` só chama `whatsapp/aprovacao.enfileirar`: nada sai para o cliente sem aprovação humana.
   Publicação sem conversa do WhatsApp fica só como rascunho.
7. **Protocolo.** `fluxo.pronto_para_protocolar(pub)` é o ponto de encaixe do LegalMail/SYNC: verdadeiro só depois de
   aprovação com revisor identificado. Nenhum protocolo é feito hoje.

## Permissões

- Leitura (`GET`): qualquer usuário logado.
- Registrar, varredura, decidir: `requer_admin`.

## Varredura diária

`POST /api/publicacoes-cliente/varredura` é só leitura: lista o que vence em até 2 dias e o que espera revisão.
Rodar duas vezes dá o mesmo resultado. Agendamento no crontab fica com o dono de `deploy/crontab.txt`.

## Verificação

- `python testes/teste_prazos_infinitum.py`: 27 verificações, contagem conferida à mão (inclui recesso 20/12 a 20/01 e Consciência Negra).
- `python testes/teste_publicacoes_cliente.py`: 32 verificações (classificação, avisos, triagem, permissão, idempotência).
- `python testes/teste_intimacoes_pacote.py`: pacote de intimações (sem alteração nesta rodada).

## Pendências

- Calendário oficial (detalhes e fontes em `docs/FONTES.md`):
  - TJSP 2027: cadastrado a partir do cartaz oficial (Carnaval 08 e 09/02, Endoenças 25/03, Corpus Christi 27/05,
    suspensões 28/05, 06/09, 11/10, 01/11, Dia da Justiça 08/12). Texto do Provimento CSM 2.850/2026 não lido.
  - TJSP 2027, Dia do Servidor (28/10): NÃO cadastrado, porque o cartaz não marca suspensão. Conferir.
  - TJSP 2026: não cadastrado (só fontes secundárias sobre o Provimento CSM 2.813/2025).
  - TRT2 (2026 e 2027) e TRF3 (2026 e 2027): NÃO cadastrados. As portarias não foram acessadas (sites com
    erro 403 e sem resposta); as fontes secundárias divergem, sobretudo sobre o Corpus Christi.
  - Suspensão de prazos da Justiça do Trabalho em 21 e 22/01/2027 (TST/CSJT, segundo fontes secundárias): NÃO aplicada.
    Sem ela a contagem fica mais cedo, lado seguro; conferir antes de contar prazo nesses dias.
  - Feriados estaduais e municipais de SP: 09/07 (estado) entra por UF; 25/01 (capital) não entra, porque o cartaz
    TJSP 2027 não o lista. Feriados municipais por comarca não entram.
- Agenda: o prazo e a audiência não são lançados no Google Agenda ainda (`agenda_google.criar_prazo` existe, falta a rota).
- Tarefa no Infinitum: não é criada por este módulo ainda.
- Revisor: hoje qualquer admin decide. Se for só o Dr. Daniel, ajustar `requer_admin` nesta rota.
- Varredura: hoje só lê o estado; o disparo automático do DJEN para `registrar` depende da rotina de `SYNC/`.
