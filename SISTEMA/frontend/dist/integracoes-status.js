/* Integracoes e saude (D6). Painel so para administrador: mostra cada integracao como conectada,
   nao testada, falta credencial, erro ou dependente do fornecedor, com o ultimo sucesso e o que fazer.
   Nunca mostra valor de credencial (o servidor manda so os nomes das variaveis que faltam).
   Tambem tem a importacao de planilha do Infinitum: simula primeiro, grava so com confirmacao.
   Depende de identidade-base.js (window.ESCR). Nao mexe no bundle. */
(function () {
  "use strict";
  if (window.__escIntegracoes || !window.ESCR) return;
  window.__escIntegracoes = true;
  var R = window.ESCR, el = R.el;
  var API = "/api/integracoes-status", IMPORT = "/api/infinitum/importar", HASH = "#integracoes-status";
  var ROTULO = {
    conectada: "Conectada", nao_testada: "Não testada", falta_credencial: "Falta credencial",
    erro: "Erro no último teste", depende_fornecedor: "Depende do fornecedor"
  };
  var TOM = { conectada: "ok", nao_testada: "neutro", falta_credencial: "alerta", erro: "alerta", depende_fornecedor: "neutro" };
  var aberta = null, ficheiro = null, simulacao = null;

  /* ---------------------------------------------------------------- estilo (uma vez) */
  function estilo() {
    if (document.getElementById("esc-integracoes-css")) return;
    var s = el("style", { id: "esc-integracoes-css" });
    s.textContent =
      ".ig-grade{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px;margin-top:8px}" +
      ".ig-card{border:1px solid var(--line,rgba(0,0,0,.12));border-radius:12px;padding:14px;min-width:0;display:flex;flex-direction:column;gap:6px}" +
      ".ig-card.ig-alerta{border-color:var(--esc-vermelho,#b42318)}" +
      ".ig-nome{font-weight:700;font-size:15px;margin:0}" +
      ".ig-tag{align-self:flex-start;font-size:12px;padding:2px 8px;border-radius:999px;border:1px solid var(--line,rgba(0,0,0,.2))}" +
      ".ig-tag.ig-ok{border-color:var(--esc-verde,#2e7d32)}" +
      ".ig-tag.ig-alerta{border-color:var(--esc-vermelho,#b42318);color:var(--esc-vermelho,#b42318)}" +
      ".ig-txt{font-size:13px;line-height:1.5;margin:0;color:var(--muted,#6b6b6b)}" +
      ".ig-rot{font-size:12px;color:var(--esc-rotulo,var(--muted,#6b6b6b))}" +
      ".ig-falta{font-size:12px;margin:0;padding-left:16px}" +
      ".ig-sec{margin:22px 0 6px;font-size:12px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--esc-rotulo,var(--muted,#6b6b6b))}" +
      ".ig-linha{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:6px 0}" +
      ".ig-vazio{padding:14px;border-radius:10px;border:1px dashed var(--line,rgba(0,0,0,.2));font-size:13px;color:var(--muted,#6b6b6b);line-height:1.5}" +
      ".ig-lista{max-height:240px;overflow:auto;margin:6px 0;font-size:13px}" +
      ".ig-lista div{padding:6px 0;border-bottom:1px solid var(--line,rgba(0,0,0,.1));line-height:1.4}" +
      "@media (max-width:480px){.ig-grade{grid-template-columns:1fr}}";
    document.head.appendChild(s);
  }

  /* ---------------------------------------------------------------- formatos */
  function quando(iso) {
    if (!iso) return "nunca";
    var d = new Date(iso);
    return isNaN(d.getTime()) ? "nunca" : d.toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
  }
  function erroDe(e) { return (e && e.message) || "Não consegui concluir agora."; }

  /* ---------------------------------------------------------------- menu lateral */
  function montarMenu() {
    var bar = document.querySelector(".sidebar");
    if (!bar || !R.token()) return;
    var item = bar.querySelector("[data-esc-integracoes]");
    var ancora = bar.querySelector('a.nav-item[href="/chat"]') || bar.querySelector(".nav-sep");
    if (!ancora) return;
    if (!item) {
      item = el("a", { class: "nav-item", href: HASH, "data-esc-integracoes": "1", role: "button", title: "Integrações e saúde",
                        on: { click: function (ev) { ev.preventDefault(); abrir(); } } });
      item.innerHTML = '<span class="ico">' + R.ico("lista", 18) + '</span><span class="ry-nav-txt">Integrações</span>';
    }
    if (ancora.nextElementSibling !== item) ancora.insertAdjacentElement("afterend", item);
    item.querySelector(".ry-nav-txt").hidden = bar.classList.contains("collapsed");
  }

  /* ---------------------------------------------------------------- tela */
  function abrir() {
    if (aberta) return;
    estilo();
    var g = R.gaveta({ titulo: "Integrações e saúde",
                       sub: "Cada conexão e o que fazer. Credenciais nunca aparecem aqui.", largura: 960 });
    aberta = g;
    g.aoFechar = function () { aberta = null; if (location.hash === HASH) history.replaceState(null, "", location.pathname + location.search); };
    g.corpo.appendChild(el("div", { id: "ig-saude" }));
    g.corpo.appendChild(el("div", { id: "ig-importar" }));
    carregar();
    desenharImportacao();
  }

  function carregar() {
    var corpo = document.getElementById("ig-saude");
    if (!corpo) return;
    corpo.innerHTML = "";
    corpo.appendChild(el("div", { class: "ig-vazio", text: "Verificando as integrações..." }));
    R.api(API + "/").then(function (d) { desenharSaude(d.itens || []); }).catch(function (e) {
      corpo.innerHTML = "";
      corpo.appendChild(el("div", { class: "ig-vazio", text: "Não consegui carregar as integrações. " + erroDe(e) }));
      corpo.appendChild(R.botao("Tentar de novo", "atualizar", "ry-peq", carregar));
    });
  }

  function desenharSaude(itens) {
    var corpo = document.getElementById("ig-saude");
    if (!corpo) return;
    corpo.innerHTML = "";
    corpo.appendChild(el("div", { class: "ig-sec", text: "Conexões" }));
    if (!itens.length) { corpo.appendChild(el("div", { class: "ig-vazio", text: "Nenhuma integração cadastrada." })); return; }
    var grade = el("div", { class: "ig-grade" });
    itens.forEach(function (it) { grade.appendChild(cartao(it)); });
    corpo.appendChild(grade);
  }

  function cartao(it) {
    var tom = TOM[it.situacao] || "neutro";
    var c = el("article", { class: "ig-card" + (tom === "alerta" ? " ig-alerta" : ""), "aria-label": it.nome });
    c.appendChild(el("h3", { class: "ig-nome", text: it.nome }));
    c.appendChild(el("span", { class: "ig-tag ig-" + tom, text: ROTULO[it.situacao] || it.situacao }));
    c.appendChild(el("p", { class: "ig-txt", text: it.detalhe || "" }));
    if (it.faltando && it.faltando.length) {
      c.appendChild(el("div", { class: "ig-rot", text: "Falta no config/.env (só os nomes):" }));
      var lista = el("ul", { class: "ig-falta" });
      it.faltando.forEach(function (n) { lista.appendChild(el("li", { text: n })); });
      c.appendChild(lista);
    }
    c.appendChild(el("div", { class: "ig-rot", text: "Último sucesso: " + quando(it.ultimo_sucesso) }));
    if (it.ultimo_erro) c.appendChild(el("div", { class: "ig-rot", text: "Último erro: " + quando(it.ultimo_erro) + (it.mensagem_erro ? " - " + it.mensagem_erro : "") }));
    c.appendChild(el("p", { class: "ig-txt", text: "O que fazer: " + (it.o_que_fazer || "") }));
    if (it.testavel) {
      var btn = R.botao("Testar agora", "atualizar", "ry-peq", function () { testar(it.chave, btn); });
      c.appendChild(btn);
    }
    return c;
  }

  function testar(chave, botao) {
    if (botao) botao.disabled = true;
    R.api(API + "/" + encodeURIComponent(chave) + "/testar", { method: "POST" }).then(function (r) {
      R.aviso(r.ok ? "Conexão testada: ok." : "Teste falhou. Veja a mensagem na integração.", r.ok ? "ok" : "erro");
      carregar();
    }).catch(function (e) {
      R.aviso(erroDe(e), "erro");
      if (botao) botao.disabled = false;
    });
  }

  /* ---------------------------------------------------------------- importacao de planilha (Infinitum) */
  function desenharImportacao() {
    var sec = document.getElementById("ig-importar");
    if (!sec) return;
    sec.innerHTML = "";
    sec.appendChild(el("div", { class: "ig-sec", text: "Importar processos para o Infinitum" }));
    sec.appendChild(el("p", { class: "ig-txt", text: "Use a planilha CSV com cabeçalho: processo, cliente, ato, tribunal, termo_final (DD/MM/AAAA), fundamento. Primeiro simula; nada é gravado até você confirmar. Processo que já existe não é duplicado." }));
    var entrada = el("input", { type: "file", accept: ".csv,text/csv", "aria-label": "Planilha CSV",
                                on: { change: function (ev) { ficheiro = ev.target.files[0] || null; simulacao = null; resultado(); } } });
    sec.appendChild(el("div", { class: "ig-linha" }, [entrada]));
    sec.appendChild(el("div", { class: "ig-linha" }, [
      R.botao("Simular", "lista", "ry-peq", simular),
      R.botao("Confirmar gravação", "ok", "ry-peq", confirmar, { id: "ig-confirmar", disabled: true })
    ]));
    sec.appendChild(el("div", { id: "ig-resultado" }));
  }

  function simular() {
    if (!ficheiro) { R.aviso("Escolha a planilha CSV primeiro.", "erro"); return; }
    var f = new FormData();
    f.append("arquivo", ficheiro);
    R.api(IMPORT + "/simular", { body: f }).then(function (d) {
      simulacao = d;
      resultado();
    }).catch(function (e) { R.aviso(erroDe(e), "erro"); });
  }

  function confirmar() {
    if (!ficheiro || !simulacao || !simulacao.novos || !simulacao.novos.length) return;
    if (!window.confirm("Gravar " + simulacao.novos.length + " processo(s) novo(s) no Infinitum?")) return;
    var f = new FormData();
    f.append("arquivo", ficheiro);
    f.append("confirmar", "true");
    R.api(IMPORT + "/confirmar", { body: f }).then(function (d) {
      R.aviso("Gravados " + d.criados + " processo(s). Erros: " + d.erros.length + ".", d.erros.length ? "erro" : "ok");
      simulacao = null;
      resultado();
    }).catch(function (e) { R.aviso(erroDe(e), "erro"); });
  }

  function grupo(titulo, linhas, mostrar) {
    var bloco = el("div", null, [el("div", { class: "ig-rot", text: titulo + ": " + linhas.length })]);
    if (linhas.length) {
      var lista = el("div", { class: "ig-lista" });
      linhas.slice(0, 50).forEach(function (x) {
        lista.appendChild(el("div", { text: "Linha " + x.linha + " - " + (x.processo || "(sem número)") + (mostrar && x.motivo ? " - " + x.motivo : "") }));
      });
      bloco.appendChild(lista);
    }
    return bloco;
  }

  function resultado() {
    var box = document.getElementById("ig-resultado");
    var botaoOk = document.getElementById("ig-confirmar");
    if (!box) return;
    box.innerHTML = "";
    if (botaoOk) botaoOk.disabled = !(simulacao && simulacao.pode_confirmar && ficheiro);
    if (!simulacao) return;
    box.appendChild(el("div", { class: "ig-sec", text: "Simulação: " + simulacao.total + " linha(s)" }));
    box.appendChild(grupo("Novos (serão gravados)", simulacao.novos, false));
    box.appendChild(grupo("Já existem no Infinitum (não duplicados)", simulacao.ja_existem, true));
    box.appendChild(grupo("Repetidos na planilha", simulacao.repetidas, true));
    box.appendChild(grupo("Inválidos (corrigir na planilha)", simulacao.invalidas, true));
  }

  /* ---------------------------------------------------------------- arranque */
  function iniciar() {
    montarMenu();
    if (location.hash === HASH) abrir();
  }
  window.addEventListener("hashchange", function () { if (location.hash === HASH) abrir(); });
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciar);
  else iniciar();
  /* o item de menu vem de menu-grupos.js (ESCMenu) */
})();
