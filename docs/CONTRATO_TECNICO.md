# Contrato técnico entre os módulos

1. **Um dono por arquivo.** Arquivos compartilhados (`main_vps.py`, `index.html`, `nucleos/`, `agentes_ia/base.py`,
   `whatsapp/*`, `routers/atendimento.py`, `config/.env.example`, `deploy/crontab.txt`, `equipe.json`) só mudam pela
   mão do dono. Precisa de algo lá? Peça no relatório final (`pedidos`), não edite.
2. Rotas e telas novas já estão registradas em `main_vps.py` e `index.html`: basta criar
   `routers/<modulo>.py` com `router = APIRouter(prefix='/api/<modulo-com-hifen>')` e `frontend/dist/<modulo-com-hifen>.js`.
3. Área, sócio e o que está ligado: sempre de `app.nucleos`. Chaves: maternidade, previdenciario, trabalhista,
   bancario, alvara, imobiliario. Credencial por sócio: sufixo `_ELAINE` / `_DANIEL` (`nucleos.env_do_socio`).
4. Agente de atendimento: herda `agentes_ia.base.AgenteSetor`, expõe `AGENTE`. Decisão de negócio em `regras()`.
5. IA só por `app.claude_plano` (`Anthropic(origem=...)`, `perguntar`, `perguntar_json`). Sem IA: caminho de reserva honesto.
6. Tabela nova: modelo SQLAlchemy sobre `app.database.Base`, no próprio módulo (o `create_all` cria). Nada de ALTER em tabela alheia.
7. Toda rota exige login (`deps.usuario_atual`); dinheiro exige `requer_financeiro`; ligar, desligar e disparar exige `requer_admin`.
8. Nada sai para fora (WhatsApp, cobrança, post, protocolo) sem aprovação de pessoa ou chave explícita no `.env`, desligada por padrão.
   Mensagem jurídica ao cliente entra na fila `whatsapp/aprovacao.enfileirar`.
9. Tela: usa `window.ESCR` (`identidade-base.js`: api, el, gaveta, aviso...) e as variáveis de cor `--esc-*`. Sem emoji,
   sem cor fixa, textos em português com acento, funciona em 390 px. Lista vazia e erro têm mensagem própria.
   Todo número de painel abre a lista que o compõe.
10. Teste offline em `testes/teste_<modulo>.py` usando `testes/_apoio.py`. Sem rede e sem IA real.
11. Nada de dado pessoal, chave ou nome de outro escritório no repositório. Exemplo usa nome fictício óbvio.
