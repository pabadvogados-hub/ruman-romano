/* Painel por área (D1) e comparação com a semana anterior (D2 aparece como números de operação).
   - Item no menu lateral, logo abaixo do Chat (ou #painel-areas abre direto).
   - Cada número abre a lista exata que o compõe (GET /api/painel-areas/lista), a mesma base da contagem.
   - Sócio pode filtrar por sócio; quem é da equipe vê só o que está no nome dela (o servidor decide).
   - Sem dinheiro nesta tela. Depende de identidade-base.js (window.ESCR). Nao mexe no bundle. */
(function () {
  "use strict";
  if (window.__escPainelAreas || !window.ESCR) return;
  window.__escPainelAreas = true;
  var R = window.ESCR, el = R.el;
  var API = "/api/painel-areas", HASH = "#painel-areas";
  var ORDEM_COM = ["chegaram", "qualificados", "desqualificados", "aguardando_contrato", "assinados",
                   "fechados_semana", "aguardando_resposta", "sem_resposta_cobrar", "primeira_resposta"];
  var ORDEM_JUR = ["processos_ativos", "prazos_abertos", "pecas_fila", "audiencias_proximas",
                   "operacao_nova", "operacao_anterior", "operacao_a_classificar"];
  var ESTADO = { dias: 7, area: "", socio: "" };
  var NOMES_SOCIO = { "": "Todos os sócios", elaine: "Dra. Elaine", daniel: "Dr. Daniel" };
  var aberta = null, dados = null, areas = {};

  /* ---------------------------------------------------------------- estilo (uma vez) */
  function estilo() {
    if (document.getElementById("esc-painel-areas-css")) return;
    var s = el("style", { id: "esc-painel-areas-css" });
    s.textContent =
      ".pa-barra{display:flex;flex-wrap:wrap;gap:8px;align-items:flex-end;margin-bottom:6px}" +
      ".pa-barra .ry-campo{min-width:140px;flex:1 1 140px}" +
      ".pa-sec{margin:20px 0 8px;font-size:12px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--esc-rotulo,var(--muted))}" +
      ".pa-grade{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}" +
      ".pa-tile{border:1px solid var(--line,rgba(0,0,0,.12));border-radius:12px;padding:12px 14px;min-width:0}" +
      ".pa-tile.pa-alerta{border-color:var(--esc-vermelho,#b42318)}" +
      ".pa-num{display:block;background:none;border:0;padding:0;margin:4px 0;font:inherit;font-size:30px;font-weight:700;color:inherit;cursor:pointer;text-align:left}" +
      ".pa-num:focus-visible{outline:2px solid var(--gold,#c9a227);outline-offset:2px}" +
      ".pa-rot{font-size:12px;color:var(--esc-rotulo,var(--muted))}" +
      ".pa-comp{font-size:12px;color:var(--muted,#6b6b6b)}" +
      ".pa-vazio{padding:14px;border-radius:10px;border:1px dashed var(--line,rgba(0,0,0,.2));font-size:13px;color:var(--muted,#6b6b6b);line-height:1.5}" +
      ".pa-tabela-wrap{overflow-x:auto;margin-top:4px}" +
      ".pa-tabela-wrap .pa-num{font-size:15px;font-weight:600;margin:0;padding:2px 0}" +
      ".pa-item{padding:10px 0;border-bottom:1px solid var(--line,rgba(0,0,0,.1))}" +
      ".pa-item b{font-size:14px}" +
      ".pa-item small{display:block;font-size:12px;color:var(--muted,#6b6b6b);margin-top:2px;line-height:1.5}";
    document.head.appendChild(s);
  }

  /* ---------------------------------------------------------------- formatos */
  function num(n) { return (n == null ? 0 : n).toLocaleString("pt-BR"); }
  function horas(h) { return h == null ? "sem medida" : h.toFixed(1).replace(".", ",") + " h"; }
  function qs(extra) {
    var p = ["dias=" + ESTADO.dias];
    if (ESTADO.area) p.push("area=" + encodeURIComponent(ESTADO.area));
    if (ESTADO.socio) p.push("socio=" + encodeURIComponent(ESTADO.socio));
    (extra || []).forEach(function (x) { p.push(x); });
    return "?" + p.join("&");
  }
  function periodoTxt(p) {
    if (!p || !p.length) return "";
    return R.dataBR(p[0]).slice(0, 5) + " a " + R.dataBR(p[1]).slice(0, 5);
  }
  function comparacao(ind) {
    if (ind.media_horas !== undefined) return "mediana " + horas(ind.mediana_horas) + " em " + num(ind.n) + " conversa(s)";
    if (ind.anterior == null) return "agora";
    var d = ind.n - ind.anterior;
    var txt = d > 0 ? "+" + d : d < 0 ? "-" + Math.abs(d) : "igual";
    return txt + " na semana (antes: " + num(ind.anterior) + ")";
  }

  /* ---------------------------------------------------------------- menu lateral */
  function montarMenu() {
    var bar = document.querySelector(".sidebar");
    if (!bar || !R.token()) return;
    var item = bar.querySelector("[data-esc-painel]");
    var ancora = bar.querySelector('a.nav-item[href="/chat"]') || bar.querySelector(".nav-sep");
    if (!ancora) return;
    if (!item) {
      item = el("a", { class: "nav-item", href: HASH, "data-esc-painel": "1", role: "button", title: "Painel por área",
                        on: { click: function (ev) { ev.preventDefault(); abrir(); } } });
      item.innerHTML = '<span class="ico">' + R.ico("lista", 18) + '</span><span class="ry-nav-txt">Painel por área</span>';
    }
    if (ancora.nextElementSibling !== item) ancora.insertAdjacentElement("afterend", item);
    var recolhida = bar.classList.contains("collapsed");
    item.querySelector(".ry-nav-txt").hidden = recolhida;
  }

  /* ---------------------------------------------------------------- tela principal */
  function abrir() {
    if (aberta) return;
    estilo();
    var g = R.gaveta({ titulo: "Painel por área",
                       sub: "Comercial e jurídico por área. Cada número abre a lista que o compõe.", largura: 1100 });
    aberta = g;
    g.aoFechar = function () { aberta = null; if (location.hash === HASH) history.replaceState(null, "", location.pathname + location.search); };
    g.corpo.appendChild(el("div", { class: "pa-barra", id: "pa-barra" }));
    g.corpo.appendChild(el("div", { id: "pa-corpo" }));
    carregar();
  }

  function carregar() {
    var corpo = document.getElementById("pa-corpo");
    if (!corpo) return;
    corpo.innerHTML = "";
    corpo.appendChild(el("div", { class: "pa-vazio", text: "Carregando os números..." }));
    R.api(API + "/resumo" + qs()).then(function (d) {
      dados = d;
      (d.areas || []).forEach(function (a) { areas[a.chave] = a; });
      desenhar(d);
    }).catch(function (e) {
      corpo.innerHTML = "";
      corpo.appendChild(el("div", { class: "pa-vazio", text: "Não consegui carregar o painel agora. " + e.message }));
      corpo.appendChild(R.botao("Tentar de novo", "atualizar", "ry-peq", carregar));
    });
  }

  function barra(d) {
    var b = document.getElementById("pa-barra");
    if (!b) return;
    b.innerHTML = "";
    var dias = el("select", { class: "ry-inp", "aria-label": "Período" });
    [[7, "Últimos 7 dias"], [14, "Últimos 14 dias"], [30, "Últimos 30 dias"]].forEach(function (o) {
      dias.appendChild(el("option", { value: o[0], text: o[1] }));
    });
    dias.value = ESTADO.dias;
    dias.onchange = function () { ESTADO.dias = parseInt(dias.value, 10); carregar(); };
    var area = el("select", { class: "ry-inp", "aria-label": "Área" });
    area.appendChild(el("option", { value: "", text: "Todas as áreas" }));
    (d.areas || []).filter(function (a) { return a.ligada; }).forEach(function (a) {
      area.appendChild(el("option", { value: a.chave, text: a.rotulo }));
    });
    area.value = ESTADO.area;
    area.onchange = function () { ESTADO.area = area.value; carregar(); };
    b.appendChild(R.campo("Período", dias));
    b.appendChild(R.campo("Área", area));
    if (d.escopo && d.escopo.eh_socio) {
      var socio = el("select", { class: "ry-inp", "aria-label": "Sócio" });
      Object.keys(NOMES_SOCIO).forEach(function (k) { socio.appendChild(el("option", { value: k, text: NOMES_SOCIO[k] })); });
      socio.value = ESTADO.socio;
      socio.onchange = function () { ESTADO.socio = socio.value; carregar(); };
      b.appendChild(R.campo("Sócio", socio));
    }
  }

  function desenhar(d) {
    var corpo = document.getElementById("pa-corpo");
    if (!corpo) return;
    corpo.innerHTML = "";
    barra(d);
    var sem = el("div", { class: "ry-muted", style: "font-size:12px;margin:2px 0 4px",
                          text: "Semana de " + periodoTxt(d.semana.atual) + ", comparada com " + periodoTxt(d.semana.anterior) + "." });
    corpo.appendChild(sem);
    if (d.vazio) {
      corpo.appendChild(el("div", { class: "pa-vazio", text: "Ainda não há contatos, processos ou prazos neste filtro. " +
        "Os números aparecem sozinhos quando chegarem. Se achar que faltou algo, confira o filtro de área e sócio." }));
    }
    corpo.appendChild(secao("Comercial", "comercial", ORDEM_COM, d.comercial));
    corpo.appendChild(secao("Jurídico e operação", "juridico", ORDEM_JUR, d.juridico));
    corpo.appendChild(tabelaAreas(d));
  }

  function secao(titulo, grupo, ordem, valores) {
    var wrap = el("div", {});
    wrap.appendChild(el("div", { class: "pa-sec", text: titulo }));
    var grade = el("div", { class: "pa-grade" });
    ordem.forEach(function (k) { if (valores[k]) grade.appendChild(tile(valores[k], grupo, k)); });
    wrap.appendChild(grade);
    return wrap;
  }

  function tile(ind, grupo, chave) {
    var alerta = chave === "sem_resposta_cobrar" && ind.n > 0;
    var t = el("div", { class: "pa-tile" + (alerta ? " pa-alerta" : "") });
    t.appendChild(el("div", { class: "pa-rot", text: ind.rotulo }));
    var valor = ind.media_horas !== undefined ? horas(ind.valor) : num(ind.n);
    var btn = el("button", { type: "button", class: "pa-num", text: valor,
                             title: "Ver a lista: " + ind.rotulo,
                             on: { click: function () { abrirLista(grupo, chave, ind.rotulo); } } });
    t.appendChild(btn);
    t.appendChild(el("div", { class: "pa-comp", text: comparacao(ind) }));
    return t;
  }

  function tabelaAreas(d) {
    var wrap = el("div", {});
    wrap.appendChild(el("div", { class: "pa-sec", text: "Por área" }));
    var cols = [["comercial", "qualificados", "Qualificados"], ["comercial", "aguardando_resposta", "Aguardando resposta"],
                ["juridico", "processos_ativos", "Processos"], ["juridico", "prazos_abertos", "Prazos"],
                ["juridico", "audiencias_proximas", "Audiências"]];
    var tab = el("table", { class: "ry-tabela" });
    var cab = el("tr", {});
    cab.appendChild(el("th", { text: "Área" }));
    cols.forEach(function (c) { cab.appendChild(el("th", { text: c[2] })); });
    tab.appendChild(el("thead", {}, [cab]));
    var corpo = el("tbody", {});
    (d.areas || []).filter(function (a) { return a.ligada; }).forEach(function (a) {
      var tr = el("tr", {});
      tr.appendChild(el("td", { text: a.rotulo }));
      cols.forEach(function (c) {
        var ind = d[c[0]][c[1]];
        var n = ind.por_area ? ind.por_area[a.chave] || 0 : 0;
        var td = el("td", {});
        td.appendChild(el("button", { type: "button", class: "pa-num", text: num(n),
                                      on: { click: function () { abrirLista(c[0], c[1], ind.rotulo, a.chave); } } }));
        tr.appendChild(td);
      });
      corpo.appendChild(tr);
    });
    tab.appendChild(corpo);
    wrap.appendChild(el("div", { class: "pa-tabela-wrap" }, [tab]));
    return wrap;
  }

  /* ---------------------------------------------------------------- lista que compõe o número */
  function abrirLista(grupo, chave, rotulo, area) {
    var titulo = rotulo + (area && areas[area] ? " - " + areas[area].rotulo : "");
    var g = R.gaveta({ titulo: titulo, sub: "Esta é a lista exata que compõe o número.", largura: 860 });
    var topo = el("div", { class: "pa-barra" });
    var conteudo = el("div", {});
    g.corpo.appendChild(topo);
    g.corpo.appendChild(conteudo);
    var periodo = "atual";
    function ver(p) {
      periodo = p;
      topo.innerHTML = "";
      var trocar = null;
      var ind = dados && dados[grupo] && dados[grupo][chave];
      if (ind && ind.anterior != null) {
        trocar = R.botao(p === "atual" ? "Ver a semana anterior" : "Ver esta semana", null, "ry-peq", function () { ver(p === "atual" ? "anterior" : "atual"); });
        topo.appendChild(trocar);
      }
      conteudo.innerHTML = "";
      conteudo.appendChild(el("div", { class: "pa-vazio", text: "Carregando a lista..." }));
      var extra = ["grupo=" + grupo, "indicador=" + encodeURIComponent(chave), "periodo=" + p];
      if (area) extra.push("area=" + encodeURIComponent(area));
      R.api(API + "/lista" + qs(extra)).then(function (r) {
        conteudo.innerHTML = "";
        conteudo.appendChild(el("div", { class: "ry-muted", style: "font-size:12px;margin-bottom:6px",
                                         text: num(r.n) + (r.n === 1 ? " item" : " itens") + (p === "anterior" ? " na semana anterior" : " nesta semana") }));
        if (!r.itens.length) {
          conteudo.appendChild(el("div", { class: "pa-vazio", text: "Nenhum item nesta lista. Quando aparecer algo, ele entra aqui sozinho." }));
          return;
        }
        r.itens.forEach(function (it) { conteudo.appendChild(linhaItem(it)); });
      }).catch(function (e) {
        conteudo.innerHTML = "";
        conteudo.appendChild(el("div", { class: "pa-vazio", text: "Não consegui abrir a lista. " + e.message }));
      });
    }
    ver(periodo);
  }

  function linhaItem(it) {
    var partes = [];
    if (it.area && areas[it.area]) partes.push(areas[it.area].rotulo);
    if (it.etapa) partes.push(it.etapa);
    if (it.responsavel) partes.push("responsável: " + it.responsavel);
    if (it.quando) partes.push(R.dataBR(it.quando));
    if (it.horas != null) partes.push("resposta em " + horas(it.horas));
    var linha = el("div", { class: "pa-item" });
    linha.appendChild(el("b", { text: it.titulo || "Sem título" }));
    linha.appendChild(el("small", { text: partes.join("  ·  ") }));
    if (it.motivo) linha.appendChild(el("small", { text: "Motivo: " + it.motivo }));
    return linha;
  }

  /* ---------------------------------------------------------------- partida */
  /* o item de menu vem de menu-grupos.js (ESCMenu) */
  window.addEventListener("hashchange", function () { if (location.hash === HASH && R.token()) abrir(); });
  if (location.hash === HASH) setTimeout(function () { if (R.token()) abrir(); }, 700);
  window.ESCPainelAreas = { abrir: abrir };
})();
