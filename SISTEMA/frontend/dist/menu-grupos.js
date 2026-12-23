/* Menu lateral agrupado: Atendimento, Jurídico e Gestão.
   - O catálogo (Ul) fica no bundle e traz o campo grupo. Telas em JS avulso (externo: true) levam o
     caminho do servidor ou #ancora; o menu chama a tela certa com um clique.
   - O bundle chama window.ESCMenu no lugar da lista antiga de "Módulos". As telas em JS avulso não
     criam mais o próprio item de menu (o item vem daqui).
   - Quem não tem permissão não vê o item: o filtro por acesso (todos, admin, financeiro) já vem do bundle. */
(function () {
  "use strict";
  var ORDEM = ["Atendimento", "Jurídico", "Gestão"];
  var ICONE_EXTERNO = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" ' +
    'stroke-width="2" stroke-linecap="round" aria-hidden="true"><rect x="4" y="4" width="16" height="16" rx="3"/>' +
    '<path d="M8 9h8M8 13h8M8 17h5"/></svg>';

  function ativo(it, caminho, hash) {
    if (!it.externo) return caminho === it.rota;
    var partes = String(it.rota).split("#");
    if (partes[1]) return caminho === "/" && hash === "#" + partes[1];
    return caminho === partes[0];
  }

  // Primeiro nome para a saudação, sem o tratamento (Dra., Dr.).
  window.ESCPrimeiroNome = function (nome) {
    var partes = String(nome || "").trim().split(/\s+/).filter(function (p) {
      return p && !/^(dra?|sra?)\.?$/i.test(p);
    });
    return partes[0] || "";
  };

  // J: { jsx, jsxs, Link } vindos do bundle. itens: catálogo já filtrado por permissão.
  window.ESCMenu = function (J, itens, recolhida, fechar) {
    var caminho = location.pathname, hash = location.hash, saida = [];
    ORDEM.forEach(function (grupo) {
      var lista = itens.filter(function (it) { return it.grupo === grupo && it.id !== "usuarios"; });
      if (!lista.length) return;
      saida.push(J.jsx("div", { className: "nav-sep", children: grupo }, "sep-" + grupo));
      lista.forEach(function (it) {
        var on = ativo(it, caminho, hash);
        var titulo = it.nome;
        var icone = J.jsx("span", { className: "ico", dangerouslySetInnerHTML: { __html: ICONE_EXTERNO } });
        if (!it.externo) {
          saida.push(J.jsxs(J.Link, {
            to: it.rota, className: function (p) { return "nav-item " + (p.isActive ? "active" : ""); },
            onClick: fechar, title: titulo, "data-esc-menu": it.id,
            children: [icone, !recolhida && it.nome]
          }, it.id));
        } else {
          saida.push(J.jsxs("a", {
            href: it.rota, className: "nav-item" + (on ? " active" : ""), onClick: fechar, title: titulo,
            "data-esc-menu": it.id,
            children: [icone, !recolhida && it.nome]
          }, it.id));
        }
      });
    });
    return saida;
  };
})();
