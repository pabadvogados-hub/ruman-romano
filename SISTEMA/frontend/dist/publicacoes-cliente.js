/* Publicacoes do DJEN na Controladoria (contrato C1 e C2).
   Na tela /controladoria, um bloco com o resumo por status; cada numero abre a lista com o mesmo filtro.
   Clicar numa publicacao abre a gaveta com o tipo, o proximo passo, a peca sugerida, o prazo (PARA CONFERENCIA),
   os avisos da contagem e o rascunho de aviso ao cliente. Quem decide e admin. Nada sai daqui para o cliente:
   "Mandar aviso" so coloca o rascunho na fila de aprovacao da conversa.
   Depende de identidade-base.js (window.ESCR). Sem emoji. */
(function () {
  "use strict";
  if (window.__escPubCliente || !window.ESCR) return;
  window.__escPubCliente = true;
  var R = window.ESCR, el = R.el;
  var API = "/api/publicacoes-cliente";
  var STATUS = [
    ["", "Todas"], ["aguardando_revisao", "Aguardando revisão"], ["aprovada", "Aprovadas"],
    ["aviso_na_fila", "Aviso na fila"], ["descartada", "Descartadas"]
  ];
  var TIPOS = { sentenca: "Sentença", ata: "Ata de audiência", audiencia_designada: "Audiência designada",
                pericia: "Perícia", andamento: "Andamento" };
  var bloco = null, filtro = "aguardando_revisao";

  function alerta(tipo, txt) {
    var a = el("div", { class: "ry-alerta " + (tipo || ""), text: txt });
    return a;
  }
  function data(iso) {
    if (!iso) return "não calculado";
    var p = String(iso).split("-");
    return p.length === 3 ? p[2] + "/" + p[1] + "/" + p[0] : iso;
  }
  function erroDe(e) { return (e && e.message) || "Falha de conexão"; }

  function cuidar() {
    var content = document.querySelector(".main .content");
    if (location.pathname !== "/controladoria" || !content) {
      if (bloco && bloco.isConnected) bloco.remove();
      return;
    }
    if (!bloco) {
      bloco = el("section", { class: "ry-card", "data-esc-pub-cliente": "1" });
      carregar();
    }
    if (!bloco.isConnected) content.insertBefore(bloco, content.firstChild);
  }

  function carregar() {
    bloco.innerHTML = "";
    bloco.appendChild(el("h3", { text: "Publicações para o cliente" }));
    var chips = el("div", { class: "ry-linha" });
    STATUS.forEach(function (s) {
      chips.appendChild(el("button", {
        type: "button", class: "ry-chip " + (filtro === s[0] ? "k-azul" : "k-cinza"), text: s[1],
        on: { click: function () { filtro = s[0]; carregar(); } }
      }));
    });
    bloco.appendChild(chips);
    var corpo = el("div", { class: "ry-carregando", text: "Carregando..." });
    bloco.appendChild(corpo);
    var q = filtro ? "?status=" + encodeURIComponent(filtro) : "";
    R.api(API + q).then(function (rows) {
      corpo.remove();
      if (!rows.length) { bloco.appendChild(el("div", { class: "ry-vazio", text: "Nenhuma publicação nesta lista." })); return; }
      rows.forEach(function (p) { bloco.appendChild(linha(p)); });
    }).catch(function (e) {
      corpo.remove();
      bloco.appendChild(alerta("erro", "Não consegui carregar as publicações: " + erroDe(e)));
    });
  }

  function linha(p) {
    var nome = p.cliente_nome || "cliente não informado";
    return el("button", {
      type: "button", class: "ry-linha-lista", on: { click: function () { abrir(p.id); } }
    }, [
      el("strong", { text: (TIPOS[p.tipo] || p.tipo) + " | " + p.processo }),
      el("span", { class: "ry-muted", text: " " + nome + " | disponibilizada em " + data(p.disponibilizacao) })
    ]);
  }

  function abrir(id) {
    var eu = R.eu();
    R.api(API + "/" + id).then(function (p) {
      var g = R.gaveta({ titulo: TIPOS[p.tipo] || p.tipo, sub: p.processo + " | " + (p.orgao || p.tribunal) });
      var c = g.corpo;
      c.appendChild(alerta("", "PARA CONFERÊNCIA. Cálculo automático: confira o texto da publicação antes de agir."));
      c.appendChild(el("p", { class: "ry-p", text: "Confiança da classificação: " + p.confianca + "." }));
      c.appendChild(el("h4", { text: "Texto da publicação" }));
      c.appendChild(el("pre", { class: "ry-p", style: "white-space:pre-wrap", text: p.texto }));
      c.appendChild(el("h4", { text: "Próximo passo" }));
      var passo = el("textarea", { class: "ry-campo", rows: "3", value: p.proximo_passo });
      passo.value = p.proximo_passo;
      c.appendChild(passo);
      c.appendChild(el("p", { class: "ry-p", text: "Peça sugerida: " + (p.peca_sugerida || "nenhuma") }));
      c.appendChild(el("p", { class: "ry-p", text: "Termo final: " + data(p.termo_final) + " | vencimento interno: " + data(p.vencimento_interno) }));
      if (p.fundamento) c.appendChild(el("p", { class: "ry-p ry-muted", text: "Fundamento: " + p.fundamento }));
      (p.avisos || []).forEach(function (a) { c.appendChild(alerta("", a)); });
      c.appendChild(el("h4", { text: "Aviso ao cliente (rascunho)" }));
      var aviso = el("textarea", { class: "ry-campo", rows: "4" });
      aviso.value = p.aviso_cliente || "";
      c.appendChild(aviso);
      if (!p.aviso_cliente) c.appendChild(el("p", { class: "ry-p ry-muted", text: "Este tipo não tem aviso padrão ou falta a data: escreva o texto se for avisar." }));
      if (!eu.admin) { c.appendChild(alerta("erro", "Só a Dra. Elaine e o Dr. Daniel decidem. Você pode ver, não decidir.")); return; }
      var msg = el("div", { class: "ry-p" });
      c.appendChild(msg);
      function gravar(acao) {
        var corpo = { acao: acao, proximo_passo: passo.value, aviso_cliente: aviso.value };
        if (acao === "descartar") corpo.motivo = "descartada pela equipe";
        return R.api(API + "/" + id + "/decidir", { method: "POST", body: corpo }).then(function () {
          R.aviso(acao === "enviar_aviso" ? "Rascunho enviado para a fila de aprovação." : "Decisão gravada.");
          g.fechar();
          carregar();
        }).catch(function (e) { msg.textContent = erroDe(e); msg.className = "ry-p ry-erro"; });
      }
      var acoes = el("div", { class: "ry-linha" });
      acoes.appendChild(R.botao("Aprovar passo e aviso", "check", "ry-peq", function () { gravar("aprovar"); }));
      acoes.appendChild(R.botao("Descartar", "alerta", "ry-peq", function () { gravar("descartar"); }));
      if (p.conversa_id) {
        acoes.appendChild(R.botao("Mandar aviso para aprovação", "doc", "ry-peq", function () { gravar("enviar_aviso"); }));
      } else {
        c.appendChild(alerta("", "Sem conversa do WhatsApp vinculada: o aviso fica só como rascunho."));
      }
      c.appendChild(acoes);
    }).catch(function (e) { R.aviso(erroDe(e), "erro"); });
  }

  R.vigiar(cuidar);
})();
