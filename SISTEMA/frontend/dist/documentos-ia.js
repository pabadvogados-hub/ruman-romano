/* Documentos do cliente (contrato C5). Tela em /documentos-ia: a equipe envia fotos, prints e PDFs de um cliente.
   O sistema renomeia, junta imagens num PDF, divide pelo limite do tribunal, confere o checklist da area e mostra
   o que falta. Os originais sao guardados, nunca apagados. Abrir a pasta de contratacao e so do admin.
   Depende de identidade-base.js (window.ESCR). Sem emoji. */
(function () {
  "use strict";
  if (window.__escDocIA || !window.ESCR) return;
  window.__escDocIA = true;
  var R = window.ESCR, el = R.el;
  var API = "/api/documentos-ia";
  var AREAS = [["trabalhista", "Trabalhista"], ["previdenciario", "Previdenciário"],
               ["maternidade", "Salário-maternidade"], ["bancario", "Bancário"],
               ["alvara", "Alvará"], ["imobiliario", "Imobiliário"]];
  var TRIBUNAIS = [["", "Outro ou não sei (limite padrão)"], ["TJSP", "TJSP"], ["TRT2", "TRT2"], ["TRF3", "TRF3"]];
  var bloco = null, formBox = null, resBox = null, listaBox = null, limiteBox = null;
  var limites = [];

  function erroDe(e) { return (e && e.message) || "Falha de conexão"; }
  function alerta(tipo, txt) { return el("div", { class: "ry-alerta " + (tipo || ""), role: tipo === "erro" ? "alert" : "status", text: txt }); }
  function kb(n) {
    return n < 1024 * 1024 ? Math.max(1, Math.round(n / 1024)) + " KB" : (n / 1024 / 1024).toFixed(1).replace(".", ",") + " MB";
  }
  function nomeArea(a) {
    var x = AREAS.filter(function (p) { return p[0] === a; })[0];
    return x ? x[1] : a;
  }
  function limiteDe(t) {
    return limites.filter(function (l) { return l.tribunal === t; })[0] || null;
  }

  function montar() {
    var conteudo = document.querySelector(".main .content");
    if (location.pathname !== "/documentos-ia" || !conteudo) {
      if (bloco) { bloco.remove(); bloco = null; }
      return;
    }
    if (bloco && conteudo.contains(bloco)) return;
    bloco = el("section", { class: "ry-card", "data-esc-doc-ia": "1" });
    bloco.appendChild(el("h2", { class: "ry-titulo", text: "Documentos do cliente" }));
    bloco.appendChild(el("p", { class: "ry-p ry-muted", text: "Envie fotos, prints e PDFs. O sistema renomeia, junta as imagens num PDF, divide pelo limite do tribunal e mostra o que falta. Os arquivos originais são guardados e não são apagados." }));
    formBox = el("div");
    resBox = el("div");
    listaBox = el("div");
    bloco.appendChild(formBox);
    bloco.appendChild(resBox);
    bloco.appendChild(el("h3", { class: "ry-sub", text: "Lotes recentes" }));
    bloco.appendChild(listaBox);
    conteudo.appendChild(bloco);
    desenharFormulario();
    carregarLimites();
    carregarLotes();
  }

  function carregarLimites() {
    R.api(API + "/limites").then(function (j) {
      limites = j.tribunais || [];
      atualizarLimite();
    }).catch(function () { /* sem a tabela a tela segue; o servidor ja aplica o padrao */ });
  }

  function atualizarLimite() {
    if (!limiteBox) return;
    var t = limiteBox.dataset.tribunal || "";
    var l = limiteDe(t) || limiteDe("PADRAO");
    limiteBox.textContent = l
      ? "Limite " + (t || "padrão") + ": " + l.mb_por_arquivo + " MB por arquivo. " +
        (l.confirmado ? "Confirmado em ato vigente." : "Não confirmado em ato vigente: conferir antes de protocolar.")
      : "";
  }

  function desenharFormulario() {
    formBox.innerHTML = "";
    var area = R.selecao(AREAS, "trabalhista");
    var nome = el("input", { class: "ry-inp", type: "text", maxlength: "200", placeholder: "Nome completo do cliente" });
    var tribunal = R.selecao(TRIBUNAIS, "");
    limiteBox = el("small", { class: "ry-ajuda" });
    limiteBox.dataset.tribunal = "";
    tribunal.addEventListener("change", function () { limiteBox.dataset.tribunal = tribunal.value; atualizarLimite(); });
    var arquivos = el("input", { class: "ry-inp", type: "file", multiple: true, accept: ".pdf,.jpg,.jpeg,.png,.webp" });
    var btn = R.botao("Processar documentos", "doc", "ry-btn-primario", function () {
      enviar({ area: area, nome: nome, tribunal: tribunal, arquivos: arquivos, btn: btn });
    });
    formBox.appendChild(el("div", { class: "ry-grade" }, [
      R.campo("Área", area), R.campo("Cliente", nome), R.campo("Tribunal", tribunal, null),
      R.campo("Arquivos (PDF, JPG, PNG ou WEBP)", arquivos, "Pode escolher vários de uma vez. Fotos do mesmo tipo viram um PDF só.", true)
    ]));
    formBox.appendChild(limiteBox);
    formBox.appendChild(el("div", { class: "ry-acoes" }, [btn]));
  }

  function enviar(v) {
    var files = v.arquivos.files;
    if (!files || !files.length) { R.aviso("Escolha pelo menos um arquivo.", "erro"); return; }
    if (!v.nome.value.trim()) { R.aviso("Informe o nome do cliente para nomear os arquivos.", "erro"); return; }
    var fd = new FormData();
    fd.append("area", v.area.value);
    fd.append("cliente_nome", v.nome.value.trim());
    fd.append("tribunal", v.tribunal.value);
    Array.prototype.forEach.call(files, function (f) { fd.append("arquivos", f, f.name); });
    v.btn.disabled = true;
    resBox.innerHTML = "";
    resBox.appendChild(el("p", { class: "ry-p ry-muted", text: "Processando " + files.length + " arquivo(s)..." }));
    R.api(API + "/lotes", { body: fd }).then(function (lote) {
      R.aviso("Lote processado.", "ok");
      mostrarLote(lote);
      carregarLotes();
    }).catch(function (e) {
      resBox.innerHTML = "";
      resBox.appendChild(alerta("erro", "Não consegui processar: " + erroDe(e)));
    }).then(function () { v.btn.disabled = false; });
  }

  function mostrarLote(lote) {
    resBox.innerHTML = "";
    resBox.appendChild(el("h3", { class: "ry-sub", text: "Lote " + lote.id + " · " + nomeArea(lote.area) +
      (lote.cliente_nome ? " · " + lote.cliente_nome : "") }));
    resBox.appendChild(el("p", { class: "ry-p", text: lote.resumo }));
    (lote.avisos || []).forEach(function (a) { resBox.appendChild(alerta("", a)); });
    if (lote.faltando && lote.faltando.length) {
      resBox.appendChild(alerta("erro", "Falta no checklist: " + lote.faltando.join("; ") + "."));
    } else {
      resBox.appendChild(alerta("ok", "Nada faltando no checklist desta área."));
    }
    if (lote.itens && lote.itens.length) {
      var lista = el("ul", { class: "ry-lista" });
      lote.itens.forEach(function (it) {
        var info = it.rotulo + " · " + it.paginas + " pág. · " + kb(it.bytes) +
          (it.origens && it.origens.length ? " · de: " + it.origens.join(", ") : "");
        var item = el("li", { class: "ry-item" }, [
          el("strong", { text: it.nome }), el("div", { class: "ry-muted", text: info })
        ]);
        (it.flags || []).forEach(function (f) { item.appendChild(alerta("erro", f)); });
        item.appendChild(R.botao("Baixar PDF", "baixar", "", function () {
          R.baixar(API + "/lotes/" + lote.id + "/arquivo/" + encodeURIComponent(it.nome), it.nome)
            .catch(function (e) { R.aviso(erroDe(e), "erro"); });
        }));
        lista.appendChild(item);
      });
      resBox.appendChild(lista);
    }
    (lote.recusados || []).forEach(function (r) {
      resBox.appendChild(alerta("erro", "Não entrou: " + r.nome + " (" + r.motivo + ")."));
    });
    resBox.appendChild(blocoContratacao(lote));
  }

  function blocoContratacao(lote) {
    var c = el("div", { class: "ry-acoes" });
    if (lote.status === "em_contratacao") {
      c.appendChild(el("p", { class: "ry-p", text: "Em contratação. Pasta do cliente: " + (lote.pasta_cliente || "não informada") }));
      return c;
    }
    if (!R.eu().admin) {
      c.appendChild(el("p", { class: "ry-p ry-muted", text: "A pasta do cliente é aberta pela administração quando o card entra em Contratação." }));
      return c;
    }
    var btn = R.botao("Abrir contratação e criar pasta do cliente", "pasta", "ry-btn-primario", function () {
      btn.disabled = true;
      R.api(API + "/lotes/" + lote.id + "/contratacao", { method: "POST" }).then(function (r) {
        R.aviso("Pasta criada.", "ok");
        if (r.aviso) resBox.appendChild(alerta("", r.aviso));
        return R.api(API + "/lotes/" + lote.id);
      }).then(function (novo) {
        mostrarLote(novo);
        carregarLotes();
      }).catch(function (e) {
        R.aviso(erroDe(e), "erro");
        btn.disabled = false;
      });
    });
    c.appendChild(btn);
    return c;
  }

  function carregarLotes() {
    R.api(API + "/lotes").then(function (rows) {
      listaBox.innerHTML = "";
      if (!rows.length) { listaBox.appendChild(el("div", { class: "ry-vazio", text: "Nenhum lote ainda." })); return; }
      rows.forEach(function (l) {
        var falta = l.faltando && l.faltando.length ? l.faltando.length + " item(ns) faltando" : "checklist completo";
        listaBox.appendChild(el("div", { class: "ry-item" }, [
          el("strong", { text: "Lote " + l.id + " · " + nomeArea(l.area) + (l.cliente_nome ? " · " + l.cliente_nome : "") }),
          el("div", { class: "ry-muted", text: (l.status === "em_contratacao" ? "Em contratação" : "Pronto") + " · " + falta }),
          R.botao("Abrir", "lista", "", function () {
            R.api(API + "/lotes/" + l.id).then(mostrarLote).catch(function (e) { R.aviso(erroDe(e), "erro"); });
          })
        ]));
      });
    }).catch(function (e) {
      listaBox.innerHTML = "";
      listaBox.appendChild(alerta("erro", "Não consegui carregar os lotes: " + erroDe(e)));
    });
  }

  R.vigiar(montar);
})();
