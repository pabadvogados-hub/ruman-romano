/* Tela "Agentes" (rota /agentes-ia): números do dia, agentes ligados ou desligados, histórico de decisões e simulador.
   Usa window.ESCR (identidade-base.js). Números abrem a lista com o mesmo filtro. Simulador não envia nem grava nada. */
(function () {
  "use strict";
  var ESC = window.ESCR;
  if (!ESC || window.__escAgentesIa) return;
  window.__escAgentesIa = true;

  var ROTA = "/agentes-ia", TELA = "esc-agentes-ia-tela", ESTILO = "esc-agentes-ia-estilo";
  var RESULTADO = { em_triagem: "Em triagem", qualificado: "Qualificado", desqualificado: "Desqualificado", humano: "Para a equipe" };
  var REVISAO = { liberado: "Liberado", liberado_ia: "Liberado pela IA", segurado: "Segurado", sem_envio: "Sem envio" };
  var ESTADO = { rotulos: {}, agentes: [], admin: false };

  function el(t, p, f) { return ESC.el(t, p, f); }
  function vazio(txt) { return el("p", { class: "aia-vazio", text: txt }); }
  function erroBox(txt) { return el("p", { class: "aia-erro", text: txt }); }

  function estilo() {
    if (document.getElementById(ESTILO)) return;
    var s = el("style", { id: ESTILO, text:
      "#" + TELA + "{position:relative;min-width:0;background:transparent;color:var(--text);font-family:inherit;padding:0 0 24px}" +
      "#" + TELA + " *{box-sizing:border-box}" +
      ".aia-topo{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:12px}" +
      ".aia-topo h1{font-size:20px;margin:0;color:var(--text)}" +
      ".aia-sec{background:var(--surface-solid,#fff);border:1px solid var(--esc-chip-borda,#e3ded5);border-radius:10px;padding:14px;margin:0 0 14px}" +
      ".aia-sec h2{font-size:16px;margin:0 0 10px;color:var(--text)}" +
      ".aia-nums{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px}" +
      ".aia-num{text-align:left;border:1px solid var(--esc-chip-borda,#e3ded5);background:var(--esc-cinza-bg,#f3f1ec);border-radius:8px;padding:10px;cursor:pointer;font:inherit}" +
      ".aia-num b{display:block;font-size:22px}" +
      ".aia-grade{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px}" +
      ".aia-card{border:1px solid var(--esc-chip-borda,#e3ded5);border-radius:8px;padding:10px;display:flex;flex-direction:column;gap:6px}" +
      ".aia-card small{color:var(--muted)}" +
      ".aia-est{font-weight:600}.aia-on{color:var(--esc-verde,#2d6a3e)}.aia-off{color:var(--esc-vermelho,#9b2c2c)}" +
      ".aia-btn{border:1px solid var(--esc-azul,#24466b);background:var(--surface-solid,#fff);color:var(--esc-azul,#24466b);border-radius:6px;padding:8px 12px;cursor:pointer;font:inherit;min-height:40px}" +
      ".aia-btn[disabled]{opacity:.5;cursor:not-allowed}" +
      ".aia-btn-forte{background:var(--esc-azul,#24466b);color:var(--esc-sobre,#fff)}" +
      ".aia-filtros{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}" +
      ".aia-filtros label,.aia-form label{display:flex;flex-direction:column;gap:4px;font-size:13px;color:var(--muted)}" +
      ".aia-campo{border:1px solid var(--esc-chip-borda,#cfc8bb);border-radius:6px;padding:8px;font:inherit;min-height:40px;background:var(--surface-solid,#fff);color:inherit}" +
      "textarea.aia-campo{min-height:120px;width:100%}" +
      ".aia-lista{display:flex;flex-direction:column;gap:6px}" +
      ".aia-linha{border-bottom:1px solid var(--esc-chip-borda,#eee);padding:8px 0;font-size:14px;display:flex;flex-direction:column;gap:2px}" +
      ".aia-linha small{color:var(--muted)}" +
      ".aia-erro{color:var(--esc-vermelho,#9b2c2c)}.aia-vazio{color:var(--muted)}" +
      ".aia-res{border-left:3px solid var(--esc-azul,#24466b);padding:8px 10px;background:var(--esc-cinza-bg,#f3f1ec);margin-top:10px;white-space:pre-wrap}" +
      "@media (max-width:480px){#" + TELA + "{padding:12px}.aia-topo h1{font-size:18px}}"
    });
    document.head.appendChild(s);
  }

  function data(iso) { return ESC.dataBR(iso); }
  function rotulo(chave) { return ESTADO.rotulos[chave] || chave || "-"; }

  /* ---------------- números do dia: cada um abre a lista com o mesmo filtro */
  function secaoNumeros(corpo) {
    var caixa = el("div", { class: "aia-nums" }, [vazio("Carregando os números de hoje...")]);
    corpo.appendChild(el("section", { class: "aia-sec" }, [el("h2", { text: "Hoje" }), caixa]));
    ESC.api("/api/agentes-ia/numeros-do-dia").then(function (r) {
      caixa.innerHTML = "";
      r.numeros.forEach(function (n) {
        caixa.appendChild(el("button", { class: "aia-num", type: "button", on: { click: function () {
          var f = Object.assign({}, n.filtro);
          preencherFiltros(f);
          carregarDecisoes();
          var alvo = document.getElementById("aia-decisoes");
          if (alvo) alvo.scrollIntoView({ behavior: "smooth", block: "start" });
        } } }, [el("span", { text: n.rotulo }), el("b", { text: String(n.total) })]));
      });
    }).catch(function (e) { caixa.innerHTML = ""; caixa.appendChild(erroBox("Não consegui carregar os números: " + e.message)); });
  }

  /* ---------------- agentes: liga e desliga (só administrador) */
  function secaoAgentes(corpo) {
    var grade = el("div", { class: "aia-grade" }, [vazio("Carregando os agentes...")]);
    var nota = ESTADO.admin ? null : el("p", { class: "aia-vazio", text: "Só administrador liga ou desliga um agente." });
    corpo.appendChild(el("section", { class: "aia-sec" }, [el("h2", { text: "Agentes" }), nota, grade]));
    ESTADO.gradeEl = grade;
    carregarAgentes();
  }

  function carregarAgentes() {
    var grade = ESTADO.gradeEl;
    if (!grade) return;
    ESC.api("/api/agentes-ia/agentes").then(function (r) {
      ESTADO.agentes = r.itens || [];
      ESTADO.rotulos = {};
      ESTADO.agentes.forEach(function (a) { ESTADO.rotulos[a.chave] = a.rotulo; });
      grade.innerHTML = "";
      if (!ESTADO.agentes.length) { grade.appendChild(vazio("Nenhum agente cadastrado.")); return; }
      ESTADO.agentes.forEach(function (a) {
        var liga = el("button", { class: "aia-btn", type: "button",
          text: a.ligado ? "Desligar" : "Ligar", disabled: !ESTADO.admin,
          on: { click: function () { alternar(a); } } });
        grade.appendChild(el("div", { class: "aia-card" }, [
          el("strong", { text: a.rotulo }),
          el("small", { text: [a.robo, a.socio].filter(Boolean).join(" · ") || (a.tipo === "apoio" ? "Apoio" : "") }),
          el("span", { class: "aia-est " + (a.ligado ? "aia-on" : "aia-off"), text: a.ligado ? "Ligado" : "Desligado" }),
          a.no_disco ? null : el("small", { text: "Ainda não está no ar (agente não encontrado)." }),
          liga
        ]));
      });
    }).catch(function (e) { grade.innerHTML = ""; grade.appendChild(erroBox("Não consegui carregar os agentes: " + e.message)); });
  }

  function alternar(a) {
    ESC.api("/api/agentes-ia/agentes/" + encodeURIComponent(a.chave) + "/ligado", { method: "PUT", body: { ligado: !a.ligado } })
      .then(function () { ESC.aviso(a.rotulo + (a.ligado ? " desligado" : " ligado"), "ok"); carregarAgentes(); })
      .catch(function (e) { ESC.aviso("Não foi possível mudar: " + e.message, "erro"); });
  }

  /* ---------------- decisões: histórico com filtros */
  function secaoDecisoes(corpo) {
    var selAgente = el("select", { class: "aia-campo", id: "aia-f-agente" }, [el("option", { value: "", text: "Todos" })]);
    Object.keys(ESTADO.rotulos).forEach(function (k) { selAgente.appendChild(el("option", { value: k, text: ESTADO.rotulos[k] })); });
    var selResultado = el("select", { class: "aia-campo", id: "aia-f-resultado" }, [el("option", { value: "", text: "Todos" })]);
    Object.keys(RESULTADO).forEach(function (k) { selResultado.appendChild(el("option", { value: k, text: RESULTADO[k] })); });
    var selRevisao = el("select", { class: "aia-campo", id: "aia-f-revisao" }, [el("option", { value: "", text: "Todas" })]);
    Object.keys(REVISAO).forEach(function (k) { selRevisao.appendChild(el("option", { value: k, text: REVISAO[k] })); });
    var campoDia = el("input", { class: "aia-campo", type: "date", id: "aia-f-dia" });
    var lista = el("div", { class: "aia-lista" });
    ESTADO.lista = lista;
    ESTADO.campos = { agente: selAgente, resultado: selResultado, revisao: selRevisao, dia: campoDia };
    corpo.appendChild(el("section", { class: "aia-sec", id: "aia-decisoes" }, [
      el("h2", { text: "Decisões" }),
      el("div", { class: "aia-filtros" }, [
        el("label", null, [el("span", { text: "Agente" }), selAgente]),
        el("label", null, [el("span", { text: "Resultado" }), selResultado]),
        el("label", null, [el("span", { text: "Revisão" }), selRevisao]),
        el("label", null, [el("span", { text: "Dia" }), campoDia])
      ]),
      el("div", { class: "aia-filtros" }, [
        el("button", { class: "aia-btn aia-btn-forte", type: "button", text: "Filtrar", on: { click: carregarDecisoes } }),
        el("button", { class: "aia-btn", type: "button", text: "Limpar", on: { click: function () { preencherFiltros({}); carregarDecisoes(); } } })
      ]),
      lista
    ]));
    carregarDecisoes();
  }

  function preencherFiltros(f) {
    var c = ESTADO.campos;
    if (!c) return;
    c.agente.value = f.agente || "";
    c.resultado.value = f.resultado || "";
    c.revisao.value = f.revisao || "";
    c.dia.value = f.dia || "";
  }

  function carregarDecisoes() {
    var c = ESTADO.campos, lista = ESTADO.lista;
    if (!c || !lista) return;
    var q = new URLSearchParams();
    if (c.agente.value) q.set("agente", c.agente.value);
    if (c.resultado.value) q.set("resultado", c.resultado.value);
    if (c.revisao.value) q.set("revisao", c.revisao.value);
    if (c.dia.value) q.set("dia", c.dia.value);
    lista.innerHTML = "";
    lista.appendChild(vazio("Carregando..."));
    ESC.api("/api/agentes-ia/decisoes?" + q.toString()).then(function (r) {
      lista.innerHTML = "";
      if (!r.itens.length) { lista.appendChild(vazio("Nenhuma decisão com esses filtros.")); return; }
      r.itens.forEach(function (d) {
        lista.appendChild(el("div", { class: "aia-linha" }, [
          el("strong", { text: rotulo(d.agente) + " · " + (RESULTADO[d.resultado] || d.resultado) }),
          el("span", { text: d.motivo || "Sem motivo registrado" }),
          el("small", { text: data(d.criado_em) + " · revisão: " + (REVISAO[d.revisao] || d.revisao || "-") +
            (d.com_resposta ? " · com resposta" : " · sem resposta") + " · " + d.tempo_ms + " ms" })
        ]));
      });
    }).catch(function (e) { lista.innerHTML = ""; lista.appendChild(erroBox("Não consegui carregar as decisões: " + e.message)); });
  }

  /* ---------------- simulador: nada é enviado nem gravado */
  function secaoSimulador(corpo) {
    var selAgente = el("select", { class: "aia-campo", id: "aia-s-agente" }, [el("option", { value: "", text: "Hermes (escolhe o agente)" })]);
    ESTADO.agentes.forEach(function (a) { selAgente.appendChild(el("option", { value: a.chave, text: a.rotulo })); });
    var selArea = el("select", { class: "aia-campo", id: "aia-s-area" }, [el("option", { value: "", text: "Sem área definida" })]);
    ESTADO.agentes.filter(function (a) { return a.tipo === "area"; }).forEach(function (a) {
      selArea.appendChild(el("option", { value: a.chave, text: a.rotulo }));
    });
    var cliente = el("input", { type: "checkbox", id: "aia-s-cliente" });
    var texto = el("textarea", { class: "aia-campo", id: "aia-s-texto", placeholder: "cliente: Fui mandado embora sem receber nada\nrobo: Entendi. Quando foi?" });
    var saida = el("div");
    corpo.appendChild(el("section", { class: "aia-sec" }, [
      el("h2", { text: "Simulador" }),
      el("p", { class: "aia-vazio", text: "Conversa de teste. Nada é enviado nem fica registrado." }),
      el("div", { class: "aia-form" }, [
        el("label", null, [el("span", { text: "Agente" }), selAgente]),
        el("label", null, [el("span", { text: "Área já definida" }), selArea]),
        el("label", null, [el("span", { text: "É cliente já contratado" }), cliente]),
        el("label", null, [el("span", { text: "Conversa (uma fala por linha: cliente: ... ou robo: ...)" }), texto])
      ]),
      el("div", { class: "aia-filtros" }, [el("button", { class: "aia-btn aia-btn-forte", type: "button", text: "Simular",
        on: { click: function () { simular(selAgente.value, selArea.value, cliente.checked, texto.value, saida); } } })]),
      saida
    ]));
  }

  function simular(agente, area, eCliente, bruto, saida) {
    saida.innerHTML = "";
    var mensagens = [], erro = "";
    (bruto || "").split("\n").forEach(function (ln) {
      var t = ln.trim();
      if (!t) return;
      var m = /^(cliente|robo)\s*:\s*(.+)$/i.exec(t);
      if (!m) { erro = "Linha sem 'cliente:' ou 'robo:' -> " + t.slice(0, 60); return; }
      mensagens.push({ papel: m[1].toLowerCase() === "cliente" ? "user" : "assistant", texto: m[2] });
    });
    if (erro) { saida.appendChild(erroBox(erro)); return; }
    if (!mensagens.length || mensagens[mensagens.length - 1].papel !== "user") {
      saida.appendChild(erroBox("A última fala tem que ser do cliente.")); return;
    }
    var corpo = { agente: agente, mensagens: mensagens, area: area, e_cliente: eCliente };
    saida.appendChild(el("p", { class: "aia-vazio", text: "Simulando..." }));
    ESC.api("/api/agentes-ia/simular", { method: "POST", body: corpo }).then(function (r) {
      var d = r.decisao || {};
      saida.innerHTML = "";
      saida.appendChild(el("div", { class: "aia-res" }, [
        el("strong", { text: "Agente: " + rotulo(d.agente) + " · " + (RESULTADO[d.resultado] || d.resultado || "-") }),
        el("div", { text: d.enviar ? d.enviar : "Nada seria enviado ao cliente." }),
        el("small", { text: "Motivo: " + (d.motivo || "-") })
      ]));
      (d.segurar || []).forEach(function (s) {
        saida.appendChild(el("p", { class: "aia-erro", text: "Segurado (" + (s.tipo || "") + "): " + (s.motivo || "") }));
      });
      saida.appendChild(el("p", { class: "aia-vazio", text: "Simulação: nada foi enviado nem gravado." }));
    }).catch(function (e) { saida.innerHTML = ""; saida.appendChild(erroBox("Não consegui simular: " + e.message)); });
  }

  /* ---------------- tela */
  function fechar() {
    var t = document.getElementById(TELA);
    if (t) t.remove();
    ESTADO.gradeEl = ESTADO.lista = ESTADO.campos = null;
  }

  function montar() {
    estilo();
    var tela = el("div", { id: TELA, role: "region", "aria-label": "Agentes de atendimento" });
    tela.appendChild(el("div", { class: "aia-topo" }, [el("h1", { text: "Agentes" })]));
    var corpo = el("div");
    tela.appendChild(corpo);
    var alvo = document.querySelector(".main .content");
    if (!alvo) return;
    alvo.insertBefore(tela, alvo.firstChild);
    secaoNumeros(corpo);
    secaoAgentes(corpo);
    ESC.api("/api/agentes-ia/agentes").then(function (r) {
      (r.itens || []).forEach(function (a) { ESTADO.rotulos[a.chave] = a.rotulo; });
      secaoDecisoes(corpo);
      secaoSimulador(corpo);
    }).catch(function (e) { corpo.appendChild(erroBox("Não consegui carregar a tela: " + e.message)); });
  }

  var eu = ESC.eu ? ESC.eu() : { admin: false };
  ESTADO.admin = !!eu.admin;

  ESC.vigiar(function () {
    var no = location.pathname === ROTA;
    var aberta = !!document.getElementById(TELA);
    if (no && !aberta && document.querySelector(".main .content")) montar();
    else if (!no && aberta) fechar();
  });
})();
