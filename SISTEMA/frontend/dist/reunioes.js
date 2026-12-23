/* Ligacoes e reunioes transcritas (contrato C6). Tela em /reunioes: a equipe cola a transcricao ou envia o audio.
   O sistema monta o relatorio (dados, combinados, proximos passos, documentos pedidos) e cria rascunhos de tarefa,
   pedido de documento e cobranca. Nada sai sozinho: cada rascunho so vira decisao quando uma pessoa confirma ou
   descarta. Cobranca so confirma quem tem acesso ao Financeiro. Depende de identidade-base.js. Sem emoji. */
(function () {
  "use strict";
  if (window.__escReunioes || !window.ESCR) return;
  window.__escReunioes = true;
  var R = window.ESCR, el = R.el;
  var API = "/api/reunioes";
  var AREAS = [["trabalhista", "Trabalhista"], ["previdenciario", "Previdenciário"],
               ["maternidade", "Salário-maternidade"], ["bancario", "Bancário"],
               ["alvara", "Alvará"], ["imobiliario", "Imobiliário"]];
  var TIPO = { tarefa: "Tarefa", pedido_documento: "Pedido de documento", cobranca: "Cobrança" };
  var STATUS = { rascunho: "Aguardando decisão", confirmado: "Confirmado", descartado: "Descartado" };
  var bloco = null, formBox = null, detalheBox = null, listaBox = null;

  function erroDe(e) { return (e && e.message) || "Falha de conexão"; }
  function alerta(tipo, txt) { return el("div", { class: "ry-alerta " + (tipo || ""), role: tipo === "erro" ? "alert" : "status", text: txt }); }
  function nomeArea(a) {
    var x = AREAS.filter(function (p) { return p[0] === a; })[0];
    return x ? x[1] : a;
  }

  function montar() {
    var conteudo = document.querySelector(".main .content");
    if (location.pathname !== "/reunioes" || !conteudo) {
      if (bloco) { bloco.remove(); bloco = null; }
      return;
    }
    if (bloco && conteudo.contains(bloco)) return;
    bloco = el("section", { class: "ry-card", "data-esc-reunioes": "1" });
    bloco.appendChild(el("h2", { class: "ry-titulo", text: "Ligações e reuniões" }));
    bloco.appendChild(el("p", { class: "ry-p ry-muted", text: "Cole a transcrição ou envie o áudio. O relatório fica para conferência; os rascunhos só viram tarefa, pedido ou cobrança depois que uma pessoa confirmar." }));
    formBox = el("div");
    detalheBox = el("div");
    listaBox = el("div");
    bloco.appendChild(formBox);
    bloco.appendChild(detalheBox);
    bloco.appendChild(el("h3", { class: "ry-sub", text: "Reuniões recentes" }));
    bloco.appendChild(listaBox);
    conteudo.appendChild(bloco);
    desenharFormulario();
    carregarLista();
  }

  function desenharFormulario() {
    formBox.innerHTML = "";
    var area = R.selecao(AREAS, "trabalhista");
    var nome = el("input", { class: "ry-inp", type: "text", maxlength: "200", placeholder: "Nome do cliente (opcional)" });
    var texto = el("textarea", { class: "ry-inp", rows: "8", placeholder: "Cole aqui a transcrição da ligação ou reunião" });
    var audio = el("input", { class: "ry-inp", type: "file", accept: "audio/*,.ogg,.mp3,.m4a,.wav,.opus" });
    var btn = R.botao("Gerar relatório", "chat", "ry-btn-primario", function () {
      enviar({ area: area, nome: nome, texto: texto, audio: audio, btn: btn });
    });
    formBox.appendChild(el("div", { class: "ry-grade" }, [
      R.campo("Área", area), R.campo("Cliente", nome),
      R.campo("Transcrição", texto, null, true),
      R.campo("Ou envie o áudio", audio, "Se a transcrição estiver vazia, o áudio é transcrito pelo sistema.", true)
    ]));
    formBox.appendChild(el("div", { class: "ry-acoes" }, [btn]));
  }

  function enviar(v) {
    var arq = v.audio.files && v.audio.files[0];
    var pedidoTexto = !!v.texto.value.trim();
    if (!pedidoTexto && !arq) { R.aviso("Cole a transcrição ou envie um áudio.", "erro"); return; }
    v.btn.disabled = true;
    var chamada;
    if (pedidoTexto) {
      chamada = R.api(API + "/texto", { body: { area: v.area.value, cliente_nome: v.nome.value.trim(), texto: v.texto.value } });
    } else {
      var fd = new FormData();
      fd.append("area", v.area.value);
      fd.append("cliente_nome", v.nome.value.trim());
      fd.append("arquivo", arq, arq.name);
      chamada = R.api(API + "/audio", { body: fd });
    }
    chamada.then(function (r) {
      R.aviso("Relatório gerado.", "ok");
      v.texto.value = "";
      v.audio.value = "";
      mostrar(r);
      carregarLista();
    }).catch(function (e) {
      R.aviso(erroDe(e), "erro");
    }).then(function () { v.btn.disabled = false; });
  }

  function mostrar(r) {
    detalheBox.innerHTML = "";
    var rel = r.relatorio || {};
    detalheBox.appendChild(el("h3", { class: "ry-sub", text: "Reunião " + r.id + " · " + nomeArea(r.area) +
      (r.cliente_nome ? " · " + r.cliente_nome : "") }));
    if (r.status === "sem_transcricao") detalheBox.appendChild(alerta("erro", "A transcrição não saiu do áudio. Cole o texto ou tente o áudio de novo."));
    if (r.status === "sem_ia") detalheBox.appendChild(alerta("erro", "A IA não respondeu agora: o relatório precisa ser preenchido por uma pessoa."));
    secao("Dados", rel.dados ? Object.keys(rel.dados).map(function (k) { return k + ": " + rel.dados[k]; }) : []);
    secao("Combinados", rel.combinados);
    secao("Próximos passos", rel.proximos_passos);
    secao("Documentos pedidos", rel.documentos_pedidos);
    secao("Cobranças mencionadas", rel.cobrancas);
    secao("Pendências", rel.pendencias);
    detalheBox.appendChild(el("h3", { class: "ry-sub", text: "Rascunhos para confirmar" }));
    if (!r.rascunhos || !r.rascunhos.length) {
      detalheBox.appendChild(el("div", { class: "ry-vazio", text: "Nenhum rascunho nesta reunião." }));
    }
    (r.rascunhos || []).forEach(function (x) { detalheBox.appendChild(linhaRascunho(r.id, x)); });
  }

  function secao(titulo, itens) {
    var txt = itens && itens.length ? null : "Nada registrado.";
    var corpo = el("div", { class: "ry-muted", text: txt || "" });
    if (!txt) {
      corpo = el("ul", { class: "ry-lista" }, itens.map(function (i) { return el("li", { text: i }); }));
    }
    detalheBox.appendChild(el("div", { class: "ry-item" }, [el("strong", { text: titulo }), corpo]));
  }

  function linhaRascunho(reuniaoId, x) {
    var fechado = x.status !== "rascunho";
    var cabeca = el("strong", { text: TIPO[x.tipo] + " · " + STATUS[x.status] });
    var acoes = el("div", { class: "ry-acoes" });
    if (!fechado) {
      acoes.appendChild(R.botao("Confirmar", "check", "ry-btn-primario", function () { decidir(reuniaoId, x.idx, "confirmar"); }));
      acoes.appendChild(R.botao("Descartar", "x", "", function () { decidir(reuniaoId, x.idx, "descartar"); }));
    }
    return el("div", { class: "ry-item" }, [cabeca, el("div", { text: x.texto }), acoes]);
  }

  function decidir(reuniaoId, idx, acao) {
    R.api(API + "/" + reuniaoId + "/rascunhos/" + idx + "/" + acao, { method: "POST" }).then(function (r) {
      R.aviso(acao === "confirmar" ? "Rascunho confirmado." : "Rascunho descartado.", "ok");
      mostrar(r);
    }).catch(function (e) {
      R.aviso(erroDe(e), "erro");
    });
  }

  function carregarLista() {
    R.api(API).then(function (rows) {
      listaBox.innerHTML = "";
      if (!rows.length) { listaBox.appendChild(el("div", { class: "ry-vazio", text: "Nenhuma reunião registrada ainda." })); return; }
      rows.forEach(function (r) {
        var abertos = (r.rascunhos || []).filter(function (x) { return x.status === "rascunho"; }).length;
        listaBox.appendChild(el("div", { class: "ry-item" }, [
          el("strong", { text: "Reunião " + r.id + " · " + nomeArea(r.area) + (r.cliente_nome ? " · " + r.cliente_nome : "") }),
          el("div", { class: "ry-muted", text: (r.origem === "audio" ? "Áudio" : "Texto") + " · " + abertos + " rascunho(s) aguardando decisão" }),
          R.botao("Abrir", "lista", "", function () { mostrar(r); })
        ]));
      });
    }).catch(function (e) {
      listaBox.innerHTML = "";
      listaBox.appendChild(alerta("erro", "Não consegui carregar as reuniões: " + erroDe(e)));
    });
  }

  R.vigiar(montar);
})();
