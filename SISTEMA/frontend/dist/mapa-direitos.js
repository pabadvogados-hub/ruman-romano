/* Mapa de Direitos, em /mapa-direitos e dentro do Dossiê Vivo (window.ESCMapaDireitos).
   Possibilidade é algo a verificar: o advogado decide. Para o outro sócio só vai o resumo que o cliente autorizou.
   Depende de identidade-base.js (window.ESCR). */
(function () {
  "use strict";
  if (window.__escMapaDireitos || !window.ESCR) return;
  window.__escMapaDireitos = true;
  var R = window.ESCR, el = R.el, API = "/api/mapa-direitos";
  var STATUS = { sugerida: "Para o advogado decidir", confirmada: "Vale estudar", descartada: "Descartada",
                 encaminhada: "Encaminhada, sem resposta", aceita: "Aceita", recusada: "Recusada" };
  var bloco = null;

  function estilo() {
    if (document.getElementById("esc-mapa-css")) return;
    var s = el("style", { id: "esc-mapa-css" });
    s.textContent = ".md h2,.md h3{margin:0;color:var(--text)}.md h3{font-size:16px;margin:22px 0 2px}.md p{margin:4px 0;line-height:1.5}" +
      ".md-item{padding:14px 0;border-top:1px solid var(--border);overflow-wrap:anywhere}.md-item ul{margin:6px 0;padding-left:20px}.md-item li{margin:3px 0}" +
      ".md-cab{display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center}.md-ac{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}" +
      ".md-marca{display:flex;gap:8px;align-items:flex-start;margin:6px 0}@media(max-width:600px){.md-ac .ry-btn{min-height:44px}}";
    document.head.appendChild(s);
  }
  function falha(e) { R.aviso((e && e.message) || "Falha de conexão", "erro"); }
  function gav(o) { var g = R.gaveta(o); g.corpo.classList.add("md"); return g; }
  function p(t, c) { return el("p", { class: c || "", text: t }); }
  function post(id, acao, corpo) { return R.api(API + "/" + id + "/" + acao, { body: corpo }); }

  function pedirTexto(titulo, rotulo, ok, extra) {
    var g = gav({ titulo: titulo, largura: 520 }), t = el("textarea", { class: "ry-inp", rows: "3", maxlength: "300" });
    if (extra) g.corpo.appendChild(extra);
    g.corpo.appendChild(R.campo(rotulo, t, null, true));
    var b = R.botao("Registrar", "check", "ry-ok", function () {
      b.disabled = true;
      ok(t.value.trim()).then(g.fechar).catch(function (e) { b.disabled = false; falha(e); });
    });
    g.corpo.appendChild(el("div", { class: "md-ac" }, [b]));
  }

  function item(x, refazer, comNome) {
    var ac = [], feito = function (msg) { return function () { R.aviso(msg); refazer(); }; };
    if (x.status === "sugerida") {
      ac.push(R.botao("Vale estudar", "check", "ry-ok", function () { post(x.id, "decidir", { acao: "confirmar" }).then(feito("Possibilidade confirmada para estudo.")).catch(falha); }));
      ac.push(R.botao("Descartar", "x", "", function () {
        pedirTexto("Descartar possibilidade", "Motivo", function (t) { return post(x.id, "decidir", { acao: "descartar", motivo: t }).then(feito("Descartada.")); });
      }));
    }
    if (x.status === "confirmada" && x.outro_socio) {
      if (x.cliente_autorizou !== true) ac.push(R.botao("Registrar resposta do cliente", "chat", "", function () {
        var sel = R.selecao([["sim", "Autorizou compartilhar com " + x.socio_nome], ["nao", "Não autorizou"]], "sim");
        pedirTexto("Autorização para compartilhar", "Como e quando ele respondeu", function (t) {
          return post(x.id, "autorizacao", { autorizou: sel.value === "sim", como: t }).then(feito("Resposta registrada."));
        }, R.campo("Resposta", sel, null, true));
      }));
      else ac.push(R.botao("Encaminhar para " + x.socio_nome, "check", "ry-ok", function () { encaminhar(x, refazer); }));
    }
    if (x.status === "confirmada" || x.status === "descartada") ac.push(R.botao("Reabrir", "atualizar", "", function () { post(x.id, "decidir", { acao: "reabrir" }).then(feito("Reaberta.")).catch(falha); }));
    if (comNome) ac.push(el("a", { class: "ry-btn", href: "/dossie#" + x.dossie_id, text: "Abrir dossiê" }));
    return el("article", { class: "md-item" }, [
      el("div", { class: "md-cab" }, [el("strong", { text: x.titulo }), el("span", { class: "ry-chip" + (x.status === "aceita" ? " k-verde" : ""), text: STATUS[x.status] })]),
      comNome ? p(x.cliente_nome) : null,
      p(x.area_nome + ", com " + x.socio_nome + (x.outro_socio && x.status === "confirmada" ? (x.cliente_autorizou === true ? ". O cliente autorizou compartilhar." :
        x.cliente_autorizou === false ? ". O cliente não autorizou compartilhar." : ". Antes de encaminhar, o cliente precisa autorizar.") : "."), "ry-muted"),
      p("Fatos que apontam para isto"), el("ul", {}, x.fatos.map(function (f) { return el("li", { text: f.data_texto + ": " + f.descricao }); })),
      p("O que verificar"), el("ul", {}, x.verificar.map(function (v) { return el("li", { text: v }); })),
      x.motivo ? p("Motivo: " + x.motivo, "ry-muted") : null, el("div", { class: "md-ac" }, ac)]);
  }

  function encaminhar(x, refazer) {
    var g = gav({ titulo: "Encaminhar para " + x.socio_nome, sub: "Vai só o que estiver marcado, com nome e telefone do cliente. O dossiê continua fechado.", largura: 560 });
    var marcas = x.fatos.map(function (f) {
      var m = el("input", { type: "checkbox", value: String(f.id) }); m.checked = true;
      g.corpo.appendChild(el("label", { class: "md-marca" }, [m, el("span", { text: f.data_texto + ": " + f.descricao })])); return m;
    });
    var obs = el("textarea", { class: "ry-inp", rows: "3", maxlength: "500" });
    g.corpo.appendChild(R.campo("Observação (opcional)", obs, null, true));
    var b = R.botao("Encaminhar", "check", "ry-ok", function () {
      b.disabled = true;
      post(x.id, "encaminhar", { observacao: obs.value, fatos: marcas.filter(function (m) { return m.checked; }).map(function (m) { return +m.value; }) })
        .then(function () { g.fechar(); R.aviso("Encaminhado."); refazer(); }).catch(function (e) { b.disabled = false; falha(e); });
    });
    g.corpo.appendChild(el("div", { class: "md-ac" }, [b]));
  }

  function recebida(x, refazer) {
    var r = x.resumo, ac = [];
    function responder(aceitar, motivo) {
      return R.api(API + "/recebidas/" + x.id + "/responder", { body: { aceitar: aceitar, motivo: motivo || "" } }).then(function (d) {
        R.aviso(!aceitar ? "Recusa registrada." : d.tarefa ? "Aceito. A tarefa está na sua lista." : "Aceito, mas a tarefa não foi criada. Crie pela tela Tarefas.", aceitar && !d.tarefa ? "erro" : "ok"); refazer();
      });
    }
    if (x.status === "encaminhada") {
      ac.push(R.botao("Aceitar", "check", "ry-ok", function () { responder(true).catch(falha); }));
      ac.push(R.botao("Recusar", "x", "", function () { pedirTexto("Recusar encaminhamento", "Motivo", function (t) { return responder(false, t); }); }));
    }
    return el("article", { class: "md-item" }, [
      el("div", { class: "md-cab" }, [el("strong", { text: "Nº " + x.id + ": " + x.titulo }), el("span", { class: "ry-chip" + (x.status === "aceita" ? " k-verde" : ""), text: x.status === "encaminhada" ? "Aguardando você" : STATUS[x.status] })]),
      p(r.cliente_nome + (r.cliente_telefone ? ", " + r.cliente_telefone : "")), p(x.area_nome + ", enviado por " + r.de, "ry-muted"),
      el("ul", {}, (r.fatos || []).map(function (f) { return el("li", { text: f.data + ": " + f.descricao + (f.com_prova ? " (com prova)" : " (só relato)") }); })),
      r.observacao ? p("Observação: " + r.observacao) : null, p("Autorização do cliente: " + r.autorizacao, "ry-muted"),
      x.motivo ? p("Motivo: " + x.motivo, "ry-muted") : null, el("div", { class: "md-ac" }, ac)]);
  }

  function carregar(c, dossie) {
    estilo();
    c.classList.add("md");
    R.api(API + (dossie ? "?dossie_id=" + dossie : "")).then(function (d) {
      var refazer = function () { carregar(c, dossie); };
      c.innerHTML = "";
      if (!dossie) {
        c.appendChild(el("h2", { text: "Mapa de Direitos" }));
        c.appendChild(p("Um mesmo caso pode ter mais de um caminho. O sistema aponta o que verificar; quem decide é o advogado.", "ry-muted"));
        if (d.recebidas.length) {
          c.appendChild(el("h3", { text: "Recebidos do outro sócio" }));
          d.recebidas.forEach(function (x) { c.appendChild(recebida(x, refazer)); });
        }
        c.appendChild(el("h3", { text: "Nos dossiês que você acompanha" }));
      } else c.appendChild(p("São pontos a verificar, não conclusões. Saem só dos fatos confirmados.", "ry-muted"));
      if (!d.possibilidades.length) c.appendChild(el("div", { class: "ry-vazio", text: "Nenhuma possibilidade ainda. Elas aparecem quando os fatos são confirmados no Dossiê Vivo." }));
      d.possibilidades.forEach(function (x) { c.appendChild(item(x, refazer, !dossie)); });
    }).catch(function (e) { c.innerHTML = ""; c.appendChild(el("div", { class: "ry-alerta", role: "alert", text: "Não consegui carregar o mapa: " + e.message })); });
  }
  window.ESCMapaDireitos = carregar;

  R.vigiar(function () {
    var conteudo = document.querySelector(".main .content");
    if (location.pathname !== "/mapa-direitos" || !conteudo) { if (bloco) { bloco.remove(); bloco = null; } return; }
    if (bloco && conteudo.contains(bloco)) return;
    bloco = el("section", { class: "ry-card", "data-esc-mapa": "1" });
    conteudo.appendChild(bloco);
    carregar(bloco);
  });
})();
