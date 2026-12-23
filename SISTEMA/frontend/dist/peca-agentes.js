/* Agentes de peça: cartão da área e checklist de documentos da peça (apoio da tela Peças por área).
   So mostra o que a peça costuma pedir: nao envia nada e nao redige. Depende de identidade-base.js (window.ESCR).
   Uso: ESC_PECA_AGENTES.cartao(area) e ESC_PECA_AGENTES.checklist(area, peca) devolvem elementos DOM. */
(function () {
  "use strict";
  if (window.ESC_PECA_AGENTES || !window.ESCR) return;
  var R = window.ESCR, el = R.el, API = "/api/pecas-area";

  function estilo() {
    if (document.getElementById("esc-peca-agentes-css")) return;
    var s = el("style", { id: "esc-peca-agentes-css" });
    s.textContent =
      ".pag-cartao{border:1px solid var(--line,rgba(0,0,0,.12));border-radius:12px;padding:12px 14px;margin:6px 0}" +
      ".pag-cartao b{font-size:14px}" +
      ".pag-cartao small{display:block;font-size:12px;line-height:1.5;color:var(--muted,#6b6b6b);margin-top:2px}" +
      ".pag-cartao.pag-desligada{border-style:dashed}" +
      ".pag-tit{font-size:12px;font-weight:700;margin:10px 0 4px;color:var(--esc-rotulo,var(--muted,#6b6b6b))}" +
      ".pag-lista{margin:0;padding-left:18px;font-size:13px;line-height:1.6}" +
      ".pag-vazio{padding:10px 12px;border-radius:10px;border:1px dashed var(--line,rgba(0,0,0,.2));" +
      "font-size:13px;color:var(--muted,#6b6b6b);line-height:1.5}";
    document.head.appendChild(s);
  }

  /* Cartão com o nome da área, o sócio responsável e o aviso de revisão humana. */
  function cartao(area) {
    estilo();
    var nota = area.ligado === false ? "Área desligada no momento: a peça não pode ser gerada." :
      "Responsável: " + (area.socio_nome || "") + ". A peça vai para revisão humana antes de protocolar.";
    return el("div", { class: "pag-cartao" + (area.ligado === false ? " pag-desligada" : "") }, [
      el("b", { text: area.nome }),
      el("small", { text: nota })
    ]);
  }

  /* Lista de documentos que a peça costuma pedir. Vazia quando a peça não tem checklist cadastrado. */
  function checklist(area, peca) {
    estilo();
    var caixa = el("div", { class: "pag-caixa" }, [el("div", { class: "pag-vazio", text: "Carregando o checklist..." })]);
    R.api(API + "/checklist?area=" + encodeURIComponent(area) + "&peca=" + encodeURIComponent(peca || ""))
      .then(function (r) {
        caixa.innerHTML = "";
        if (!r.itens || !r.itens.length) {
          caixa.appendChild(el("div", { class: "pag-vazio", text: "Esta peça não tem lista de documentos cadastrada." }));
          return;
        }
        caixa.appendChild(el("p", { class: "pag-tit", text: "Documentos que a peça costuma pedir (conferir o que chegou)" }));
        var ul = el("ul", { class: "pag-lista" });
        r.itens.forEach(function (it) { ul.appendChild(el("li", { text: it.item })); });
        caixa.appendChild(ul);
      })
      .catch(function (e) {
        caixa.innerHTML = "";
        caixa.appendChild(el("div", { class: "pag-vazio", text: "Não consegui carregar o checklist. " + e.message }));
      });
    return caixa;
  }

  window.ESC_PECA_AGENTES = { cartao: cartao, checklist: checklist };
})();
