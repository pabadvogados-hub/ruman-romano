/* Radar bancario (B1): funil, filtros, lista e ficha dos processos de banco vindos do DJEN.
   Tela em /radar-bancario. So leitura e decisao da equipe: a tela nao manda nada para ninguem.
   Depende de identidade-base.js (window.ESCR). Nao mexe no bundle. */
(function () {
  "use strict";
  if (window.__escRadarBancario || !window.ESCR) return;
  window.__escRadarBancario = true;
  var R = window.ESCR, el = R.el, ico = R.ico;
  var API = "/api/radar-bancario";
  var ROTA = "/radar-bancario";
  var BRL = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
  var ROTULO_STATUS = { novo: "Novo", em_analise: "Em análise", aprovado_abordagem: "Enviado para abordagem", descartado: "Descartado", nao_abordar: "Não abordar" };
  var ROTULO_PESSOA = { fisica: "Pessoa física", juridica: "Empresa", indefinida: "Não identificada" };
  var ROTULO_TIPO = { busca_apreensao: "Busca e apreensão", execucao: "Execução", outro: "Outro" };
  var PADRAO = { status: "ativos", pessoa: "", tipo: "", comarca: "", credor: "", urgencia_min: 0, sem: false, q: "", valor_min: "" };
  var estado = {};
  var raiz = null, eAdmin = false, tempo = null;

  function resetar() { estado = JSON.parse(JSON.stringify(PADRAO)); }
  resetar();

  function parametros() {
    var p = [];
    function add(k, v) { if (v !== "" && v != null && v !== 0 && v !== false) p.push(encodeURIComponent(k) + "=" + encodeURIComponent(v)); }
    add("status", estado.status); add("pessoa", estado.pessoa); add("tipo", estado.tipo);
    add("comarca", estado.comarca); add("credor", estado.credor); add("urgencia_min", estado.urgencia_min);
    add("sem_advogado", estado.sem ? "sim" : ""); add("q", estado.q); add("valor_min", estado.valor_min);
    return p.length ? "?" + p.join("&") : "";
  }

  function chipFase(p) {
    var k = p.urgencia >= 3 ? "k-vermelho" : p.urgencia === 2 ? "k-ambar" : "k-ouro";
    return el("span", { class: "ry-chip " + k, text: p.fase || "Sem fase" });
  }
  function chipStatus(s) {
    var k = s === "aprovado_abordagem" ? "k-verde" : s === "nao_abordar" || s === "descartado" ? "k-cinza" : "k-ouro";
    return el("span", { class: "ry-chip " + k, text: ROTULO_STATUS[s] || s });
  }
  function dinheiro(v) { return v == null ? "não consta na publicação" : BRL.format(v); }
  function erroTexto(e) { return (e && e.message) || "Algo não funcionou. Tente de novo."; }

  /* ------------------------------------------------------------ funil */
  var funilEl = null;
  function carregarFunil() {
    if (!funilEl) return;
    R.api(API + "/funil").then(function (f) {
      var itens = [
        ["Total no radar", f.total, { status: "todos" }],
        ["Novos", f.status.novo, { status: "novo" }],
        ["Em análise", f.status.em_analise, { status: "em_analise" }],
        ["Enviados para abordagem", f.status.aprovado_abordagem, { status: "aprovado_abordagem" }],
        ["Parecem sem advogado", f.sem_advogado, { status: "ativos", sem: true }],
        ["Com urgência (média ou alta)", f.urgentes, { status: "ativos", urgencia_min: 2 }],
        ["Pessoa física", f.pessoa.fisica, { status: "ativos", pessoa: "fisica" }],
        ["Empresa", f.pessoa.juridica, { status: "ativos", pessoa: "juridica" }],
        ["Descartados", f.status.descartado, { status: "descartado" }],
        ["Não abordar", f.status.nao_abordar, { status: "nao_abordar" }]
      ];
      funilEl.innerHTML = "";
      itens.forEach(function (it) {
        funilEl.appendChild(el("button", { type: "button", class: "rb-fase ry-card", on: { click: function () {
          resetar(); Object.keys(it[2]).forEach(function (k) { estado[k] = it[2][k]; });
          sincronizarFiltros(); carregarLista();
        } } }, [el("b", { class: "rb-num", text: String(it[1]) }), el("span", { text: it[0] })]));
      });
    }).catch(function (e) {
      funilEl.innerHTML = "";
      funilEl.appendChild(el("div", { class: "ry-alerta", text: "Não foi possível carregar o funil: " + erroTexto(e) }));
    });
  }

  /* ------------------------------------------------------------ filtros */
  var controles = {};
  function montarFiltros() {
    var box = el("div", { class: "rb-filtros ry-card" });
    controles.status = R.selecao([["ativos", "Ativos (sem descartados nem não abordar)"], ["novo", "Novos"], ["em_analise", "Em análise"],
      ["aprovado_abordagem", "Enviados para abordagem"], ["descartado", "Descartados"], ["nao_abordar", "Não abordar"], ["todos", "Todos"]], null);
    controles.pessoa = R.selecao([["fisica", "Pessoa física"], ["juridica", "Empresa"], ["indefinida", "Não identificada"]], null, "Todas as pessoas");
    controles.tipo = R.selecao([["busca_apreensao", "Busca e apreensão"], ["execucao", "Execução"], ["outro", "Outro"]], null, "Todos os tipos");
    controles.urgencia = R.selecao([["2", "Citação, penhora ou mais"], ["3", "Liminar ou apreensão"]], null, "Qualquer urgência");
    controles.comarca = el("input", { type: "text", class: "ry-inp", maxlength: "120", "aria-label": "Comarca" });
    controles.credor = el("input", { type: "text", class: "ry-inp", maxlength: "120", "aria-label": "Banco" });
    controles.q = el("input", { type: "search", class: "ry-inp", maxlength: "120", "aria-label": "Devedor ou número do processo" });
    controles.valor = el("input", { type: "number", class: "ry-inp", min: "0", step: "1000", "aria-label": "Valor mínimo da causa" });
    controles.sem = el("input", { type: "checkbox" });
    var mudou = function () { lerFiltros(); carregarLista(); };
    var digitou = function () { clearTimeout(tempo); tempo = setTimeout(mudou, 350); };
    ["status", "pessoa", "tipo", "urgencia"].forEach(function (k) { controles[k].addEventListener("change", mudou); });
    controles.sem.addEventListener("change", mudou);
    ["comarca", "credor", "q", "valor"].forEach(function (k) { controles[k].addEventListener("input", digitou); });
    box.appendChild(R.campo("Situação", controles.status, null));
    box.appendChild(R.campo("Pessoa", controles.pessoa, null));
    box.appendChild(R.campo("Tipo de ação", controles.tipo, null));
    box.appendChild(R.campo("Urgência", controles.urgencia, null));
    box.appendChild(R.campo("Comarca", controles.comarca, "Parte do nome da comarca, ex.: Sorocaba"));
    box.appendChild(R.campo("Banco", controles.credor, null));
    box.appendChild(R.campo("Devedor ou processo", controles.q, null));
    box.appendChild(R.campo("Valor mínimo da causa (R$)", controles.valor, "Só entram processos com valor no texto"));
    box.appendChild(el("label", { class: "rb-marca" }, [controles.sem, el("span", { text: "Só os que parecem sem advogado (estimativa)" })]));
    box.appendChild(el("button", { type: "button", class: "ry-btn", text: "Limpar filtros", on: { click: function () {
      resetar(); sincronizarFiltros(); carregarLista();
    } } }));
    return box;
  }
  function lerFiltros() {
    estado.status = controles.status.value;
    estado.pessoa = controles.pessoa.value;
    estado.tipo = controles.tipo.value;
    estado.urgencia_min = Number(controles.urgencia.value) || 0;
    estado.comarca = controles.comarca.value.trim();
    estado.credor = controles.credor.value.trim();
    estado.q = controles.q.value.trim();
    estado.valor_min = controles.valor.value;
    estado.sem = controles.sem.checked;
  }
  function sincronizarFiltros() {
    controles.status.value = estado.status;
    controles.pessoa.value = estado.pessoa;
    controles.tipo.value = estado.tipo;
    controles.urgencia.value = estado.urgencia_min ? String(estado.urgencia_min) : "";
    controles.comarca.value = estado.comarca;
    controles.credor.value = estado.credor;
    controles.q.value = estado.q;
    controles.valor.value = estado.valor_min;
    controles.sem.checked = !!estado.sem;
  }

  /* ------------------------------------------------------------ lista */
  var listaEl = null, contagemEl = null;
  function cartao(p) {
    var chips = [chipFase(p), chipStatus(p.status)];
    if (p.sem_advogado) chips.push(el("span", { class: "ry-chip k-ambar", text: "parece sem advogado" }));
    if (p.valor_causa != null) chips.push(el("span", { class: "ry-chip k-ouro", text: BRL.format(p.valor_causa) }));
    return el("button", { type: "button", class: "rb-cartao ry-card", on: { click: function () { abrirFicha(p.id); } } }, [
      el("span", { class: "rb-bloco rb-nome", text: p.devedor || "Devedor não identificado" }),
      el("span", { class: "rb-bloco rb-sub", text: (ROTULO_PESSOA[p.pessoa] || "") + " · " + (p.credor || "Banco não identificado") }),
      el("span", { class: "rb-bloco rb-sub", text: [p.comarca, ROTULO_TIPO[p.tipo]].filter(Boolean).join(" · ") }),
      el("span", { class: "rb-bloco rb-chips" }, chips),
      el("span", { class: "rb-bloco rb-sub rb-num", text: p.numero_processo + " · última publicação " + R.dataBR(p.ultima_publicacao) })
    ]);
  }
  function carregarLista() {
    if (!listaEl) return;
    listaEl.innerHTML = "";
    listaEl.appendChild(el("div", { class: "ry-carregando", text: "Carregando..." }));
    R.api(API + "/processos" + parametros()).then(function (d) {
      listaEl.innerHTML = "";
      contagemEl.textContent = d.total + (d.total === 1 ? " processo" : " processos") +
        (d.total > d.itens.length ? " (mostrando os " + d.itens.length + " mais urgentes)" : "");
      if (!d.itens.length) {
        listaEl.appendChild(el("div", { class: "ry-vazio", text: "Nenhum processo com esses filtros. Tente limpar os filtros." }));
        return;
      }
      d.itens.forEach(function (p) { listaEl.appendChild(cartao(p)); });
    }).catch(function (e) {
      listaEl.innerHTML = "";
      listaEl.appendChild(el("div", { class: "ry-alerta", text: "Não foi possível carregar a lista: " + erroTexto(e) }));
    });
  }

  /* ------------------------------------------------------------ ficha */
  function linha(rot, valor) {
    return el("div", { class: "rb-linha" }, [el("span", { class: "rb-rot", text: rot }), el("b", { text: valor || "—" })]);
  }
  function desenharFicha(g, f) {
    var c = g.corpo;
    c.innerHTML = "";
    c.appendChild(el("div", { class: "rb-chips" }, [chipFase(f), chipStatus(f.status),
      f.sem_advogado ? el("span", { class: "ry-chip k-ambar", text: "parece sem advogado (conferir nos autos)" }) : null]));
    c.appendChild(el("div", { class: "ry-card rb-grade" }, [
      linha("Banco (credor)", f.credor), linha("Devedor", f.devedor), linha("Tipo de pessoa", ROTULO_PESSOA[f.pessoa]),
      linha("Tipo de ação", ROTULO_TIPO[f.tipo]), linha("Fase", f.fase), linha("Valor da causa", dinheiro(f.valor_causa)),
      linha("Vara / órgão", f.orgao), linha("Comarca", f.comarca), linha("Classe", f.classe),
      linha("Advogados nas publicações", f.advogados || "nenhum identificado"),
      linha("Número", f.numero_processo), linha("Última publicação", R.dataBR(f.ultima_publicacao)),
      linha("Primeira vez no radar", R.dataBR(f.primeira_vista))
    ]));
    c.appendChild(el("p", { class: "rb-ajuda", text: "Sem telefone: o diário oficial não traz contato. Quem busca o contato decide a equipe, com a origem do dado." }));
    if (f.link) c.appendChild(el("p", {}, [el("a", { href: f.link, target: "_blank", rel: "noopener", text: "Abrir a publicação no diário oficial" })]));
    c.appendChild(bloco("Trecho da publicação", el("p", { class: "rb-trecho", text: f.trecho || "Sem texto." })));
    c.appendChild(bloco("Histórico", historico(f.historico)));
    c.appendChild(bloco("Inicial (PDF dos autos)", inicialBox(g, f)));
    c.appendChild(bloco("Pré-parecer (IA, para conferência)", preParecerBox(g, f)));
    c.appendChild(bloco("Decisão da equipe", acoes(g, f)));
  }
  function bloco(titulo, conteudo) {
    return el("section", { class: "ry-card rb-bloco-ficha" }, [el("h3", { text: titulo }), conteudo]);
  }
  function historico(h) {
    if (!h || !h.length) return el("p", { class: "rb-ajuda", text: "Sem eventos." });
    var ul = el("ul", { class: "rb-lista-simples" });
    h.slice().reverse().forEach(function (e) {
      ul.appendChild(el("li", { text: R.dataBR(e.data) + " · " + e.evento + (e.fase ? " (" + e.fase + ")" : "") + (e.por ? " · " + e.por : "") }));
    });
    return ul;
  }
  function inicialBox(g, f) {
    var box = el("div");
    var li = f.leitura_inicial;
    if (li) {
      box.appendChild(el("div", { class: "rb-grade" }, [
        linha("Arquivo", li.arquivo), linha("Número no PDF", li.numero_processo), linha("Valor da causa", dinheiro(li.valor_causa)),
        linha("Autor", li.autor), linha("Réu", li.reu), linha("Contrato", li.contrato),
        linha("Placas", (li.placas || []).join(", ")), linha("Datas", (li.datas || []).join(", ")), linha("Páginas", String(li.paginas || ""))
      ]));
      if ((li.pendencias || []).length) {
        box.appendChild(el("p", { class: "rb-ajuda", text: "Não encontrado no PDF: " + li.pendencias.join("; ") + "." }));
      }
    } else {
      box.appendChild(el("p", { class: "rb-ajuda", text: "Nenhuma inicial lida ainda. Envie o PDF dos autos para separar as informações." }));
    }
    var arq = el("input", { type: "file", accept: "application/pdf,.pdf", "aria-label": "PDF da inicial" });
    var btn = R.botao("Ler PDF da inicial", "doc", "ry-peq", function () {
      if (!arq.files || !arq.files.length) { R.aviso("Escolha o PDF antes de ler.", "erro"); return; }
      var fd = new FormData();
      fd.append("arquivo", arq.files[0]);
      btn.disabled = true;
      R.api(API + "/processos/" + f.id + "/leitura-inicial", { method: "POST", body: fd }).then(function (nova) {
        R.aviso("Inicial lida.");
        desenharFicha(g, nova);
      }).catch(function (e) { R.aviso(erroTexto(e), "erro"); btn.disabled = false; });
    });
    box.appendChild(el("div", { class: "rb-linha-acao" }, [arq, btn]));
    return box;
  }
  function preParecerBox(g, f) {
    var box = el("div");
    if (f.pre_parecer) box.appendChild(el("p", { class: "rb-trecho", text: f.pre_parecer }));
    else box.appendChild(el("p", { class: "rb-ajuda", text: "Ainda não há pré-parecer. A IA lê só o texto publicado e não define estratégia." }));
    var btn = R.botao(f.pre_parecer ? "Gerar de novo" : "Gerar pré-parecer", "caneta", "ry-peq", function () {
      btn.disabled = true;
      R.api(API + "/processos/" + f.id + "/pre-parecer", { method: "POST" }).then(function (nova) {
        R.aviso("Pré-parecer pronto para conferência.");
        desenharFicha(g, nova);
      }).catch(function (e) { R.aviso(erroTexto(e), "erro"); btn.disabled = false; });
    });
    box.appendChild(el("div", { class: "rb-linha-acao" }, [btn]));
    return box;
  }
  function acoes(g, f) {
    var box = el("div", { class: "rb-linha-acao" });
    function mudar(status, pergunta) {
      if (pergunta && !window.confirm(pergunta)) return;
      R.api(API + "/processos/" + f.id + "/status", { method: "POST", body: { status: status } }).then(function (nova) {
        R.aviso("Status: " + ROTULO_STATUS[nova.status] + ".");
        desenharFicha(g, nova); carregarFunil(); carregarLista();
      }).catch(function (e) { R.aviso(erroTexto(e), "erro"); });
    }
    if (f.status === "novo") box.appendChild(R.botao("Marcar em análise", "lupa", "ry-peq", function () { mudar("em_analise"); }));
    if (f.status !== "nao_abordar" && f.status !== "descartado") {
      box.appendChild(R.botao("Descartar", "x", "ry-peq", function () { mudar("descartado"); }));
      box.appendChild(R.botao("Não abordar", "alerta", "ry-peq", function () {
        mudar("nao_abordar", "Marcar como não abordar? Essa marcação não volta atrás e a varredura não reabre este processo.");
      }));
    }
    if (f.status === "descartado") box.appendChild(R.botao("Voltar para análise", "atualizar", "ry-peq", function () { mudar("em_analise"); }));
    if (eAdmin && (f.status === "novo" || f.status === "em_analise")) {
      box.appendChild(R.botao("Enviar para abordagem", "check", "ry-peq", function () {
        if (!window.confirm("Enviar este processo para a fila de abordagem? Confira os autos antes.")) return;
        R.api(API + "/processos/" + f.id + "/enviar-abordagem", { method: "POST" }).then(function (nova) {
          R.aviso("Enviado para a fila de abordagem.");
          desenharFicha(g, nova); carregarFunil(); carregarLista();
        }).catch(function (e) { R.aviso(erroTexto(e), "erro"); });
      }));
    }
    if (!eAdmin) box.appendChild(el("p", { class: "rb-ajuda", text: "Só a equipe autorizada envia para a abordagem." }));
    return box;
  }
  function abrirFicha(id) {
    var g = R.gaveta({ titulo: "Processo do radar", sub: "Conferir nos autos antes de qualquer contato.", largura: 780 });
    g.corpo.appendChild(el("div", { class: "ry-carregando", text: "Carregando..." }));
    R.api(API + "/processos/" + id).then(function (f) {
      g.raiz.setAttribute("aria-label", f.devedor || "Processo");
      desenharFicha(g, f);
    }).catch(function (e) {
      g.corpo.innerHTML = "";
      g.corpo.appendChild(el("div", { class: "ry-alerta", text: "Não foi possível abrir o processo: " + erroTexto(e) }));
    });
  }

  /* ------------------------------------------------------------ varredura (admin) */
  function barraVarredura() {
    if (!eAdmin) return null;
    var dias = R.selecao([["1", "Ontem e hoje"], ["3", "Últimos 3 dias"], ["7", "Últimos 7 dias"]], "1");
    var btn = R.botao("Buscar publicações no DJEN", "atualizar", "ry-peq", function () {
      btn.disabled = true;
      var texto = btn.querySelector("span");
      texto.textContent = "Buscando...";
      R.api(API + "/varrer", { method: "POST", body: { dias: Number(dias.value) } }).then(function (r) {
        R.aviso(r.publicacoes_lidas + " publicações lidas, " + r.processos_banco + " processos de banco, " + r.novos + " novos.");
        carregarFunil(); carregarLista();
      }).catch(function (e) { R.aviso(erroTexto(e), "erro"); }).then(function () {
        btn.disabled = false; texto.textContent = "Buscar publicações no DJEN";
      });
    });
    return el("div", { class: "rb-varredura" }, [R.campo("Período", dias, null), btn]);
  }

  /* ------------------------------------------------------------ tela */

  /* ------------------------------------------------------------ abordagem (primeiro contato) */
  var AB = "/api/abordagem";
  var ROTULO_CONTATO = {
    na_fila: "Na fila, sem lote", montado: "No lote, aguardando aprovação", aprovado: "Lote aprovado",
    enviando: "Enviando", falhou: "Falhou no envio", enviado: "Primeiro contato enviado", saiu: "Pediu para sair", removido: "Removido", encerrado: "Encerrado"
  };
  var ROTULO_LOTE = { montado: "Aguardando aprovação", aprovado: "Aprovado", encerrado: "Encerrado" };
  var ROTULO_TRAVA = {
    "ABORDAGEM_ON desligado": "A abordagem está desligada no servidor. Nada sai.",
    "antes de 11/01/2027": "A abordagem só começa em 11/01/2027. Nada sai antes disso.",
    "sem lote aprovado por admin": "Falta um lote aprovado por um administrador. Nada sai sem ele."
  };
  var abBox = null, abEstado = { status: null, fila: [], lotes: [], bloqueios: [], marcados: {} };

  function textoTrava(t) {
    if (!t) return "Todas as travas estão abertas.";
    return ROTULO_TRAVA[t] || ("Parado pelo bloqueio: " + t + ".");
  }

  function chipLinha(rotulo, valor, cls) {
    return el("span", { class: "ry-chip " + (cls || "k-cinza") }, [rotulo + ": " + valor]);
  }

  function abStatus(box) {
    var topo = el("div", { class: "rb-ab-painel ry-card" });
    var s = abEstado.status;
    if (!s) { topo.appendChild(el("p", { class: "rb-ajuda", text: "Carregando o estado da abordagem..." })); box.appendChild(topo); return; }
    var clareza = s.ligada && !s.motivo_bloqueio && !s.parado ? "Pronta para enviar dentro da janela." : textoTrava(s.motivo_bloqueio);
    topo.appendChild(el("p", { class: "rb-trava", text: s.parado ? "Parada pela equipe" + (s.motivo_parada ? ": " + s.motivo_parada : "") + ". Nada sai até alguém retomar." : clareza }));
    topo.appendChild(el("div", { class: "rb-chips" }, [
      chipLinha("Ligada", s.ligada ? "sim" : "não", s.ligada ? "k-verde" : "k-cinza"),
      chipLinha("Dentro da janela", s.dentro_da_janela ? "sim, 9h30 às 17h" : "não", s.dentro_da_janela ? "k-verde" : "k-cinza"),
      chipLinha("Teto por dia", String(s.teto_diario), "k-ouro"),
      chipLinha("Enviados hoje", String(s.enviados_hoje || 0), "k-ouro")
    ]));
    var c = s.contatos || {};
    var partes = Object.keys(ROTULO_CONTATO).filter(function (k) { return c[k]; })
      .map(function (k) { return c[k] + " " + ROTULO_CONTATO[k].toLowerCase(); });
    topo.appendChild(el("p", { class: "rb-ajuda", text: partes.length ? "Contatos: " + partes.join(" · ") : "Nenhum contato informado ainda." }));
    box.appendChild(topo);
  }

  function abInformar(box) {
    var pid = el("input", { type: "number", min: "1", placeholder: "Nº do processo no radar", class: "ctrl-inp", "aria-label": "Número do processo no radar" });
    var tel = el("input", { type: "tel", placeholder: "Telefone com DDD", class: "ctrl-inp", "aria-label": "Telefone" });
    var nome = el("input", { type: "text", placeholder: "Nome da pessoa (opcional)", class: "ctrl-inp", "aria-label": "Nome" });
    var origem = el("select", { class: "ctrl-inp", "aria-label": "De onde veio o telefone" },
      [el("option", { value: "", text: "De onde veio o telefone" })].concat((abEstado.origens || []).map(function (o) {
        return el("option", { value: o.valor, text: o.rotulo });
      })));
    var msg = el("p", { class: "rb-ajuda rb-erro" });
    var btn = R.botao("Informar contato", "check", "ry-peq", function () {
      msg.textContent = "";
      if (!origem.value) { msg.textContent = "Escolha de onde veio o telefone. Sem origem o contato não entra."; return; }
      btn.disabled = true;
      R.api(AB + "/contatos", { method: "POST", body: { processo_id: Number(pid.value), telefone: tel.value.trim(),
        nome: nome.value.trim(), origem_dado: origem.value.trim() } }).then(function () {
        R.aviso("Contato informado. Ele entra na fila, sem lote."); pid.value = ""; tel.value = ""; nome.value = ""; origem.value = "";
        recarregarAbordagem();
      }).catch(function (e) { msg.textContent = erroTexto(e); }).then(function () { btn.disabled = false; });
    });
    box.appendChild(el("details", { class: "rb-ab-bloco ry-card" }, [
      el("summary", { class: "rb-ab-sum", text: "Informar contato (telefone obtido fora do sistema)" }),
      el("div", { class: "rb-ab-form" }, [
        el("p", { class: "rb-ajuda", text: "O telefone precisa de origem. O robô não busca contato sozinho: a equipe informa e confere." }),
        pid, tel, nome, origem, btn, msg
      ])
    ]));
  }

  function rotuloOrigem(v) {
    var o = (abEstado.origens || []).filter(function (x) { return x.valor === v; })[0];
    return o ? o.rotulo : v;
  }

  function abFila(box) {
    var itens = abEstado.fila;
    box.appendChild(el("h3", { class: "rb-ab-sub", text: "Contatos informados (" + itens.length + ")" }));
    if (!itens.length) { box.appendChild(el("p", { class: "rb-ajuda", text: "Nenhum contato informado ainda. Quando a equipe informar um, ele aparece aqui." })); return; }
    itens.forEach(function (c) {
      var marcar = null;
      if (eAdmin && c.status === "na_fila") {
        marcar = el("input", { type: "checkbox", checked: !!abEstado.marcados[c.id], "aria-label": "Incluir " + (c.nome || c.telefone) + " no próximo lote" });
        marcar.addEventListener("change", function () { abEstado.marcados[c.id] = marcar.checked; });
      }
      var acoes = [];
      if (c.status === "na_fila") {
        acoes.push(R.botao("Remover", "x", "ry-peq", function () {
          if (!window.confirm("Remover este contato da fila?")) return;
          R.api(AB + "/contatos/" + c.id, { method: "DELETE" }).then(function () { R.aviso("Contato removido."); recarregarAbordagem(); })
            .catch(function (e) { R.aviso(erroTexto(e), "erro"); });
        }));
      }
      box.appendChild(el("div", { class: "rb-ab-contato ry-card" }, [
        el("div", { class: "rb-ab-topo" }, [
          marcar ? el("label", { class: "rb-ab-marca" }, [marcar, el("span", { text: "Incluir no lote" })]) : null,
          chipStatusContato(c.status)
        ]),
        el("div", { class: "rb-nome", text: (c.nome || "Nome não informado") + " · " + c.telefone }),
        el("div", { class: "rb-sub", text: "Processo do radar nº " + c.processo_id + (c.no_radar === false ? " (saiu do radar)" : "") }),
        el("div", { class: "rb-sub", text: "Origem do dado: " + rotuloOrigem(c.origem_dado) }),
        el("div", { class: "rb-sub", text: "Informado por " + (c.informado_por || "não registrado") + (c.informado_em ? " em " + new Date(c.informado_em).toLocaleString("pt-BR") : "") }),
        acoes.length ? el("div", { class: "rb-linha-acao" }, acoes) : null
      ]));
    });
  }

  function chipStatusContato(s) {
    var k = s === "enviado" || s === "aprovado" ? "k-verde" : s === "saiu" || s === "removido" || s === "encerrado" ? "k-cinza" : "k-ouro";
    return el("span", { class: "ry-chip " + k, text: ROTULO_CONTATO[s] || s });
  }

  function abLotes(box) {
    var lotes = abEstado.lotes;
    box.appendChild(el("h3", { class: "rb-ab-sub", text: "Lotes" }));
    if (eAdmin) {
      var n = Object.keys(abEstado.marcados).filter(function (k) { return abEstado.marcados[k]; }).length;
      box.appendChild(el("div", { class: "rb-linha-acao" }, [R.botao("Montar lote com os " + n + " contato(s) marcados", "check", "ry-peq", function () {
        var ids = Object.keys(abEstado.marcados).filter(function (k) { return abEstado.marcados[k]; }).map(Number);
        if (!ids.length) { R.aviso("Marque ao menos um contato na fila.", "erro"); return; }
        R.api(AB + "/lotes", { method: "POST", body: { contato_ids: ids } }).then(function () {
          abEstado.marcados = {}; R.aviso("Lote montado. Falta a aprovação de um administrador."); recarregarAbordagem();
        }).catch(function (e) { R.aviso(erroTexto(e), "erro"); });
      })]));
    }
    if (!lotes.length) { box.appendChild(el("p", { class: "rb-ajuda", text: "Nenhum lote montado." })); return; }
    lotes.forEach(function (l) {
      var acoes = [], previa = el("div", { class: "rb-ab-previa" });
      if (eAdmin && l.status === "montado") {
        // Ninguém aprova sem ver: o botão de aprovar só nasce depois que as mensagens aparecem na tela.
        var ver = R.botao("Ver as mensagens e aprovar", "check", "ry-peq", function () {
          ver.disabled = true;
          R.api(AB + "/lotes/" + l.id + "/previa").then(function (p) {
            previa.innerHTML = "";
            p.itens.forEach(function (m) {
              previa.appendChild(el("div", { class: "rb-sub", text: (m.nome || "Sem nome") + " · " + m.telefone }));
              previa.appendChild(el("p", { class: "rb-ajuda", text: m.texto }));
            });
            previa.appendChild(R.botao("Aprovar estas " + p.itens.length + " mensagem(ns)", "check", "ry-peq", function () {
              if (!window.confirm("Aprovar o lote " + l.id + "? Ele só sai na janela de envio, depois de 11/01/2027.")) return;
              R.api(AB + "/lotes/" + l.id + "/aprovar", { method: "POST" }).then(function () { R.aviso("Lote aprovado."); recarregarAbordagem(); })
                .catch(function (e) { R.aviso(erroTexto(e), "erro"); });
            }));
          }).catch(function (e) { ver.disabled = false; R.aviso(erroTexto(e), "erro"); });
        });
        acoes.push(ver);
      }
      box.appendChild(el("div", { class: "rb-ab-contato ry-card" }, [
        el("div", { class: "rb-nome", text: "Lote nº " + l.id }),
        el("div", { class: "rb-sub", text: (ROTULO_LOTE[l.status] || l.status) + " · montado por " + (l.criado_por || "não registrado") + (l.aprovado_por ? " · aprovado por " + l.aprovado_por : "") }),
        acoes.length ? el("div", { class: "rb-linha-acao" }, acoes) : null, previa
      ]));
    });
  }

  function abControles(box) {
    if (!eAdmin) { box.appendChild(el("p", { class: "rb-ajuda", text: "Parar, retomar e disparar são da administração. Você vê o estado e informa contatos." })); return; }
    var s = abEstado.status || {};
    box.appendChild(el("div", { class: "rb-linha-acao" }, [
      R.botao(s.parado ? "Retomar" : "Parar tudo", s.parado ? "atualizar" : "alerta", "ry-peq", function () {
        var rota = s.parado ? "/retomar" : "/parar";
        var corpo = s.parado ? undefined : { motivo: "parada pela equipe na tela" };
        if (!window.confirm(s.parado ? "Retomar a abordagem?" : "Parar a abordagem agora? Nada mais sai até retomar.")) return;
        R.api(AB + rota, { method: "POST", body: corpo }).then(function () { R.aviso(s.parado ? "Abordagem retomada." : "Abordagem parada."); recarregarAbordagem(); })
          .catch(function (e) { R.aviso(erroTexto(e), "erro"); });
      }),
      R.botao("Disparar agora", "caneta", "ry-peq", function () {
        if (!window.confirm("Disparar agora? As travas continuam valendo: se alguma estiver fechada, nada sai.")) return;
        R.api(AB + "/disparar", { method: "POST" }).then(function (r) { R.aviso((r && r.motivo) || "Disparo feito."); recarregarAbordagem(); })
          .catch(function (e) { R.aviso(erroTexto(e), "erro"); });
      })
    ]));
  }

  function abSaidas(box) {
    var tel = el("input", { type: "tel", placeholder: "Telefone que pediu para sair", class: "ctrl-inp", "aria-label": "Telefone que pediu para sair" });
    var msg = el("p", { class: "rb-ajuda rb-erro" });
    var btn = R.botao("Registrar pedido de saída", "x", "ry-peq", function () {
      msg.textContent = "";
      R.api(AB + "/saidas", { method: "POST", body: { telefone: tel.value.trim() } }).then(function () {
        R.aviso("Saída registrada. Esse número não recebe mais nada."); tel.value = ""; recarregarAbordagem();
      }).catch(function (e) { msg.textContent = erroTexto(e); });
    });
    box.appendChild(el("details", { class: "rb-ab-bloco ry-card" }, [
      el("summary", { class: "rb-ab-sum", text: eAdmin ? "Bloqueios (" + abEstado.bloqueios.length + ")" : "Pedido de saída" }),
      el("div", { class: "rb-ab-form" }, [
        el("p", { class: "rb-ajuda", text: "Quem pediu para sair, por WhatsApp ou pela equipe, entra aqui e não recebe mais nenhum envio." }),
        tel, btn, msg
      ].concat(abEstado.bloqueios.map(function (b) {
        return el("div", { class: "rb-sub", text: b.telefone + " · " + (b.motivo || "sem motivo") + " · " + (b.origem || "") });
      })))
    ]));
  }

  function desenharAbordagem() {
    if (!abBox) return;
    abBox.innerHTML = "";
    abStatus(abBox);
    abInformar(abBox);
    abControles(abBox);
    abFila(abBox);
    abLotes(abBox);
    abSaidas(abBox);
  }

  function recarregarAbordagem() {
    if (!abBox) return;
    if (!eAdmin) {      // a fila tem dado de quem não é cliente: a equipe só registra pedido de saída
      abBox.innerHTML = "";
      abBox.appendChild(el("p", { class: "rb-ajuda", text: "A fila de contatos é dos sócios. Se alguém pediu para não receber mensagens, registre aqui." }));
      abSaidas(abBox);
      return;
    }
    Promise.all([R.api(AB + "/status"), R.api(AB + "/fila"), R.api(AB + "/lotes"), R.api(AB + "/bloqueios")]).then(function (r) {
      abEstado.status = r[0];
      abEstado.fila = (r[1] && r[1].itens) || [];
      abEstado.origens = (r[1] && r[1].origens) || [];
      abEstado.lotes = (r[2] && r[2].itens) || [];
      abEstado.bloqueios = (r[3] && r[3].itens) || [];
      desenharAbordagem();
    }).catch(function (e) {
      abBox.innerHTML = "";
      abBox.appendChild(el("p", { class: "rb-ajuda rb-erro", text: "Não consegui carregar a abordagem agora. " + erroTexto(e) }));
    });
  }

  function alternar(aba) {
    var naAbordagem = aba === "abordagem";
    if (radarBox) radarBox.hidden = naAbordagem;
    if (abBox) abBox.hidden = !naAbordagem;
    abas.forEach(function (b) { b.setAttribute("aria-selected", String((b.dataset.aba === aba))); });
    if (naAbordagem) recarregarAbordagem();
  }
  var radarBox = null, abas = [];

  function montar(content) {
    raiz = el("section", { class: "rb-raiz", "data-esc-radar": "1" });
    raiz.appendChild(el("header", { class: "rb-cab" }, [
      el("h2", { text: "Radar bancário" }),
      el("p", { class: "rb-ajuda", text: "Processos de busca e apreensão e execução movidas por banco, lidos do diário oficial. Só a equipe decide o que fazer." })
    ]));
    var vv = barraVarredura();
    if (vv) raiz.appendChild(vv);
    funilEl = el("div", { class: "rb-funil" });
    raiz.appendChild(funilEl);
    raiz.appendChild(montarFiltros());
    contagemEl = el("p", { class: "rb-ajuda rb-contagem" });
    raiz.appendChild(contagemEl);
    listaEl = el("div", { class: "rb-lista-cartoes" });
    raiz.appendChild(listaEl);
    radarBox = el("div", { class: "rb-ab-radar" }, []);
    while (raiz.children.length > 1) { radarBox.appendChild(raiz.children[1]); }
    abas = [
      el("button", { type: "button", class: "ry-btn rb-aba", "data-aba": "radar", role: "tab", "aria-selected": "true", text: "Radar" }),
      el("button", { type: "button", class: "ry-btn rb-aba", "data-aba": "abordagem", role: "tab", "aria-selected": "false", text: "Abordagem" })
    ];
    abas.forEach(function (b) { b.addEventListener("click", function () { alternar(b.dataset.aba); }); });
    raiz.insertBefore(el("div", { class: "rb-abas", role: "tablist" }, abas), raiz.children[1]);
    raiz.appendChild(radarBox);
    abBox = el("div", { class: "rb-ab-raiz" });
    abBox.hidden = true;
    raiz.appendChild(abBox);
    content.insertBefore(raiz, content.firstChild);
    sincronizarFiltros();
    carregarFunil();
    carregarLista();
  }

  var CSS = ".rb-raiz{display:flex;flex-direction:column;gap:14px;min-width:0}" +
    ".rb-cab h2{margin:0 0 4px;font-size:20px;color:var(--text)}" +
    ".rb-ajuda{margin:0;font-size:13px;color:var(--muted);line-height:1.5;overflow-wrap:anywhere}" +
    ".rb-funil>*,.rb-lista-cartoes>*{margin:0!important}.rb-funil{margin:12px 0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}" +
    ".rb-fase{display:flex;flex-direction:column;gap:4px;text-align:left;cursor:pointer;padding:12px;font:inherit;color:var(--text);min-width:0}" +
    ".rb-num{font-size:20px;font-variant-numeric:tabular-nums}" +
    ".rb-filtros{display:grid;grid-template-columns:1fr;gap:10px}" +
    ".rb-marca{display:flex;gap:8px;align-items:center;font-size:14px;color:var(--text)}" +
    ".rb-lista-cartoes{display:grid;grid-template-columns:1fr;gap:10px;min-width:0}" +
    ".rb-cartao{display:flex;flex-direction:column;gap:6px;text-align:left;cursor:pointer;font:inherit;color:var(--text);min-width:0;width:100%}" +
    ".rb-bloco{display:block;min-width:0;overflow-wrap:anywhere}" +
    ".rb-nome{font-weight:600;font-size:15px}" +
    ".rb-sub{font-size:13px;color:var(--muted)}" +
    ".rb-chips{display:flex;flex-wrap:wrap;gap:6px}" +
    ".rb-varredura{display:flex;flex-wrap:wrap;gap:10px;align-items:flex-end}" +
    ".rb-grade{display:grid;grid-template-columns:1fr;gap:8px}" +
    ".rb-linha{display:flex;flex-direction:column;gap:2px;min-width:0;overflow-wrap:anywhere}" +
    ".rb-rot{font-size:12px;color:var(--muted)}" +
    ".rb-trecho{white-space:pre-wrap;font-size:14px;line-height:1.5;color:var(--text);overflow-wrap:anywhere}" +
    ".rb-bloco-ficha{margin-top:12px}" +
    ".rb-bloco-ficha h3{margin:0 0 10px;font-size:15px;color:var(--text)}" +
    ".rb-lista-simples{margin:0;padding-left:18px;font-size:13px;color:var(--muted);line-height:1.6}" +
    ".rb-linha-acao{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:8px}" +
    ".rb-abas{display:flex;gap:6px;flex-wrap:wrap}" +
    ".rb-aba[aria-selected=true]{background:var(--esc-azul-bg);color:var(--text);font-weight:700}" +
    ".rb-trava{margin:0 0 8px;font-size:14px;font-weight:600;color:var(--text);overflow-wrap:anywhere}" +
    ".rb-ab-painel,.rb-ab-contato,.rb-ab-bloco{display:flex;flex-direction:column;gap:6px;min-width:0;padding:12px}" +
    ".rb-ab-raiz{display:flex;flex-direction:column;gap:12px;min-width:0}" +
    ".rb-ab-sub{margin:8px 0 0;font-size:15px;color:var(--text)}" +
    ".rb-ab-sum{cursor:pointer;font-weight:600;font-size:14px}" +
    ".rb-ab-form{display:flex;flex-direction:column;gap:8px;margin-top:8px}" +
    ".rb-ab-topo{display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;align-items:center}" +
    ".rb-ab-marca{display:flex;gap:6px;align-items:center;font-size:13px;color:var(--muted)}" +
    ".rb-erro{color:var(--esc-vermelho)}" +
    "@media (min-width:720px){.rb-funil{grid-template-columns:repeat(5,minmax(0,1fr))}" +
    ".rb-filtros{grid-template-columns:repeat(3,minmax(0,1fr))}.rb-grade{grid-template-columns:repeat(2,minmax(0,1fr))}}" +
    "@media (min-width:1000px){.rb-lista-cartoes{grid-template-columns:repeat(2,minmax(0,1fr))}}";

  function estilo() {
    if (document.getElementById("rb-estilo")) return;
    document.head.appendChild(el("style", { id: "rb-estilo", text: CSS }));
  }

  function cuidar() {
    var naRota = location.pathname === ROTA;
    var content = document.querySelector(".main .content");
    if (!naRota || !content) { if (raiz && raiz.isConnected) raiz.remove(); return; }
    if (raiz && raiz.isConnected) { if (content.firstElementChild !== raiz) content.insertBefore(raiz, content.firstChild); return; }
    estilo();
    eAdmin = !!R.eu().admin;
    resetar();
    montar(content);
  }

  R.vigiar(cuidar);
  window.ESCRadarBancario = { recarregar: function () { carregarFunil(); carregarLista(); } };
})();
