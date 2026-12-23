/* Peças por área (C3): escolhe área e peça da lista fechada, confere os documentos, envia os anexos (com recorte
   de imagem), busca precedentes com link, gera o .docx e baixa. A peça fica "aguardando revisão": daqui nada sai
   para cliente, tribunal ou WhatsApp. Depende de identidade-base.js (window.ESCR) e de peca-agentes.js.
   - Item no menu lateral, abaixo do Painel por área (ou #pecas-area abre direto).
   - Precedente só entra se veio de busca real (com link); o restante aparece marcado no Word. */
(function () {
  "use strict";
  if (window.__escPecasArea || !window.ESCR || !window.ESC_PECA_AGENTES) return;
  window.__escPecasArea = true;
  var R = window.ESCR, el = R.el, AG = window.ESC_PECA_AGENTES;
  var API = "/api/pecas-area", HASH = "#pecas-area", TIPOS = ".pdf,.png,.jpg,.jpeg,.docx,.txt";
  var ESTADO = { areas: [], aberta: null, anexos: [], buscas: [], marcados: {} };
  var C = {};   // controles da tela (preenchidos em montar)

  /* ---------------------------------------------------------------- estilo (uma vez) */
  function estilo() {
    if (document.getElementById("esc-pecas-area-css")) return;
    var s = el("style", { id: "esc-pecas-area-css" });
    s.textContent =
      ".pc-grade{display:grid;grid-template-columns:1fr;gap:12px}" +
      "@media (min-width:720px){.pc-grade{grid-template-columns:1fr 1fr}.pc-cheio{grid-column:1/-1}}" +
      ".pc-bloco{margin-top:18px}" +
      ".pc-bloco h3{font-size:13px;font-weight:700;margin:0 0 8px;letter-spacing:.03em;text-transform:uppercase;color:var(--esc-rotulo,var(--muted,#6b6b6b))}" +
      ".pc-item{padding:10px 0;border-bottom:1px solid var(--line,rgba(0,0,0,.1))}" +
      ".pc-item b{font-size:14px;word-break:break-word}" +
      ".pc-item small{display:block;font-size:12px;color:var(--muted,#6b6b6b);margin-top:2px;line-height:1.5}" +
      ".pc-acoes{display:flex;flex-wrap:wrap;gap:8px;margin-top:6px}" +
      ".pc-vazio{padding:12px 14px;border-radius:10px;border:1px dashed var(--line,rgba(0,0,0,.2));font-size:13px;line-height:1.5;color:var(--muted,#6b6b6b)}" +
      ".pc-erro{border-color:var(--esc-vermelho,#b42318);color:var(--esc-vermelho,#b42318)}" +
      ".pc-check{display:flex;gap:8px;align-items:flex-start;font-size:13px;line-height:1.5;padding:6px 0}" +
      ".pc-check a{word-break:break-all}" +
      ".pc-palco{position:relative;max-width:100%;touch-action:none;user-select:none;margin-top:8px}" +
      ".pc-img{display:block;max-width:100%;height:auto;pointer-events:none}" +
      ".pc-caixa{position:absolute;border:2px solid var(--gold,#c9a227);background:rgba(201,162,39,.18);pointer-events:none;display:none}" +
      ".pc-acoes-fim{display:flex;flex-wrap:wrap;gap:10px;margin-top:14px;align-items:center}";
    document.head.appendChild(s);
  }

  /* ---------------------------------------------------------------- helpers */
  function campo(rotulo, controle, ajuda, cheio) {
    var c = R.campo(rotulo, controle, ajuda, false);
    if (cheio) c.classList.add("pc-cheio");
    return c;
  }
  function area() { return ESTADO.areas.filter(function (a) { return a.id === C.area.value; })[0] || null; }
  function peca() {
    var a = area();
    if (!a) return null;
    return a.pecas.filter(function (p) { return p.id === C.peca.value; })[0] || null;
  }
  function clamp(v) { return Math.max(0, Math.min(1, v)); }
  function aviso(txt) { R.aviso(txt, "erro"); }
  function bloco(titulo, filhos) {
    var b = el("section", { class: "pc-bloco" });
    b.appendChild(el("h3", { text: titulo }));
    filhos.forEach(function (f) { b.appendChild(f); });
    return b;
  }

  /* ---------------------------------------------------------------- gaveta principal */
  function abrir() {
    if (ESTADO.aberta) return;
    estilo();
    var g = R.gaveta({ titulo: "Peças por área",
                       sub: "Escolha a área e a peça da lista. Toda peça vai para revisão humana antes de protocolar.",
                       largura: 980 });
    ESTADO.aberta = g;
    g.aoFechar = function () {
      ESTADO.aberta = null;
      if (location.hash === HASH) history.replaceState(null, "", location.pathname + location.search);
    };
    g.corpo.appendChild(el("div", { class: "pc-vazio", text: "Carregando as áreas..." }));
    R.api(API + "/areas").then(function (r) {
      ESTADO.areas = r.areas || [];
      g.corpo.innerHTML = "";
      g.corpo.appendChild(montar());
      listarMinhas();
    }).catch(function (e) {
      g.corpo.innerHTML = "";
      g.corpo.appendChild(el("div", { class: "pc-vazio pc-erro", text: "Não consegui abrir as áreas. " + e.message }));
    });
  }

  function montar() {
    estilo();
    var raiz = el("div", {});

    C.area = el("select", { class: "ry-inp", id: "pc-area" });
    C.area.appendChild(el("option", { value: "", text: "Escolha a área" }));
    ESTADO.areas.forEach(function (a) {
      C.area.appendChild(el("option", { value: a.id, text: a.nome + (a.ligado === false ? " (desligada)" : ""),
                                        disabled: a.ligado === false }));
    });
    C.peca = el("select", { class: "ry-inp", id: "pc-peca" });
    C.peca.appendChild(el("option", { value: "", text: "Escolha a área primeiro" }));
    C.varBox = el("div", {});
    C.info = el("div", {});
    C.area.addEventListener("change", function () { ao_trocar_area(); });
    C.peca.addEventListener("change", function () { ao_trocar_peca(); });

    C.cliente = el("input", { class: "ry-inp", type: "text", maxlength: "300" });
    C.processo = el("input", { class: "ry-inp", type: "text", maxlength: "60" });
    C.fatos = el("textarea", { class: "ry-inp", rows: 6, maxlength: "8000" });
    C.pedidos = el("textarea", { class: "ry-inp", rows: 3, maxlength: "3000" });
    C.obs = el("textarea", { class: "ry-inp", rows: 3, maxlength: "3000" });

    var envio = el("input", { type: "file", multiple: true, accept: TIPOS, id: "pc-envio" });
    envio.addEventListener("change", function () { enviar_arquivos(envio); });
    C.anexos = el("div", {});
    C.buscaTermo = el("input", { class: "ry-inp", type: "text", maxlength: "200",
                                 placeholder: "Palavra-chave da tese (mínimo 3 letras)" });
    C.buscaBtn = R.botao("Buscar precedentes", null, "", buscar_precedentes);
    C.buscas = el("div", {});
    C.gerarBtn = R.botao("Gerar peça", null, "", gerar);
    C.resultado = el("div", {});
    C.minhas = el("div", {});

    raiz.appendChild(bloco("1. Área e peça", [
      el("div", { class: "pc-grade" }, [campo("Área", C.area), campo("Peça", C.peca), C.varBox]),
      C.info
    ]));
    raiz.appendChild(bloco("2. Fatos do caso", [
      el("div", { class: "pc-grade" }, [
        campo("Cliente", C.cliente), campo("Número do processo (se já existir)", C.processo),
        campo("Fatos (o que aconteceu, em ordem)", C.fatos, "Escreva como contou o cliente. Fato sem documento vai marcado para conferir.", true),
        campo("Pedidos do cliente", C.pedidos, "", true),
        campo("Observações da equipe", C.obs, "Orienta a redação. O advogado confere antes de usar.", true)
      ])
    ]));
    raiz.appendChild(bloco("3. Documentos", [
      campo("Enviar documentos", envio, "PDF, PNG, JPG, DOCX ou TXT, até 15 MB cada. Imagem pode ser recortada na parte que prova o fato."),
      C.anexos
    ]));
    raiz.appendChild(bloco("4. Jurisprudência", [
      el("div", { class: "pc-grade" }, [campo("Tese a pesquisar", C.buscaTermo, "Só entram decisões com link da busca. O que faltar fica marcado no Word.", true)]),
      el("div", { class: "pc-acoes" }, [C.buscaBtn]),
      C.buscas
    ]));
    raiz.appendChild(bloco("5. Gerar", [
      el("div", { class: "pc-acoes-fim" }, [C.gerarBtn,
        el("small", { text: "A peça fica aguardando revisão. Nada é protocolado nem enviado." })]),
      C.resultado
    ]));
    raiz.appendChild(bloco("Peças geradas", [C.minhas]));

    desenhar_anexos();
    desenhar_buscas();
    return raiz;
  }

  function ao_trocar_area() {
    var a = area();
    C.peca.innerHTML = "";
    C.peca.appendChild(el("option", { value: "", text: a ? "Escolha a peça" : "Escolha a área primeiro" }));
    if (a) a.pecas.forEach(function (p) { C.peca.appendChild(el("option", { value: p.id, text: p.nome })); });
    C.info.innerHTML = "";
    if (a) C.info.appendChild(AG.cartao(a));
    ao_trocar_peca();
  }

  function ao_trocar_peca() {
    var p = peca(), a = area();
    C.varBox.innerHTML = "";
    C.sel_var = null;
    if (p && p.exige_variante) {
      C.sel_var = el("select", { class: "ry-inp", id: "pc-var" });
      C.sel_var.appendChild(el("option", { value: "", text: "Escolha" }));
      p.variantes.forEach(function (v) { C.sel_var.appendChild(el("option", { value: v.id, text: v.nome })); });
      C.varBox.appendChild(campo(p.rotulo_variante || "Tipo", C.sel_var));
    }
    C.info.querySelectorAll(".pc-lista-doc").forEach(function (n) { n.remove(); });
    if (a && p) {
      var lista = AG.checklist(a.id, p.id);
      lista.classList.add("pc-lista-doc");
      C.info.appendChild(lista);
    }
  }

  /* ---------------------------------------------------------------- anexos */
  function enviar_arquivos(envio) {
    var arquivos = Array.prototype.slice.call(envio.files || []);
    envio.value = "";
    arquivos.reduce(function (antes, f) {
      return antes.then(function () {
        var fd = new FormData();
        fd.append("arquivo", f);
        return R.api(API + "/upload", { body: fd }).then(function (r) {
          ESTADO.anexos.push({ id: r.id, nome: r.nome, tipo: r.tipo, recorte: null });
          desenhar_anexos();
        });
      });
    }, Promise.resolve()).catch(function (e) { aviso("Um arquivo não foi enviado. " + e.message); });
  }

  function desenhar_anexos() {
    C.anexos.innerHTML = "";
    if (!ESTADO.anexos.length) {
      C.anexos.appendChild(el("div", { class: "pc-vazio", text: "Nenhum documento enviado ainda." }));
      return;
    }
    ESTADO.anexos.forEach(function (a, i) {
      var nota = a.tipo === "imagem"
        ? (a.recorte ? "Recorte marcado: só a parte escolhida entra na peça" : "Página inteira entra na peça")
        : "Documento: entra como referência. O texto não é lido nesta versão.";
      var linha = el("div", { class: "pc-item" }, [el("b", { text: a.nome }), el("small", { text: nota })]);
      var acoes = el("div", { class: "pc-acoes" });
      if (a.tipo === "imagem") acoes.appendChild(R.botao("Recortar", null, "", function () { recortar(a); }));
      acoes.appendChild(R.botao("Tirar da peça", null, "", function () { ESTADO.anexos.splice(i, 1); desenhar_anexos(); }));
      linha.appendChild(acoes);
      C.anexos.appendChild(linha);
    });
  }

  function recortar(a) {
    var g = R.gaveta({ titulo: "Recortar documento",
                       sub: "Arraste sobre a parte que prova o fato. Sem arrastar, entra a página inteira.", largura: 760 });
    var img = el("img", { class: "pc-img", alt: "Documento: " + a.nome });
    var caixa = el("div", { class: "pc-caixa" });
    var palco = el("div", { class: "pc-palco" }, [img, caixa]);
    var ajuda = el("small", { class: "pc-item", text: "" });
    var rect = a.recorte ? { x0: a.recorte[0], y0: a.recorte[1], x1: a.recorte[2], y1: a.recorte[3] } : null;
    var inicio = null;

    function desenhar() {
      if (!rect) { caixa.style.display = "none"; return; }
      caixa.style.display = "block";
      caixa.style.left = (rect.x0 * 100) + "%";
      caixa.style.top = (rect.y0 * 100) + "%";
      caixa.style.width = ((rect.x1 - rect.x0) * 100) + "%";
      caixa.style.height = ((rect.y1 - rect.y0) * 100) + "%";
    }
    function ponto(ev) {
      var b = img.getBoundingClientRect();
      return { x: clamp((ev.clientX - b.left) / b.width), y: clamp((ev.clientY - b.top) / b.height) };
    }
    palco.addEventListener("pointerdown", function (ev) {
      if (ev.target !== img && ev.target !== palco) return;
      inicio = ponto(ev);
      palco.setPointerCapture(ev.pointerId);
      ev.preventDefault();
    });
    palco.addEventListener("pointermove", function (ev) {
      if (!inicio) return;
      var p = ponto(ev);
      rect = { x0: Math.min(inicio.x, p.x), y0: Math.min(inicio.y, p.y), x1: Math.max(inicio.x, p.x), y1: Math.max(inicio.y, p.y) };
      desenhar();
    });
    palco.addEventListener("pointerup", function () { inicio = null; });

    g.corpo.appendChild(el("div", { class: "pc-vazio", text: "Carregando a imagem..." }));
    R.fetch(API + "/uploads/" + encodeURIComponent(a.id), { headers: { Authorization: "Bearer " + R.token() } })
      .then(function (r) {
        if (!r.ok) throw new Error("Não consegui abrir a imagem (" + r.status + ").");
        return r.blob();
      })
      .then(function (b) {
        img.src = URL.createObjectURL(b);
        g.corpo.innerHTML = "";
        g.corpo.appendChild(palco);
        g.corpo.appendChild(ajuda);
        g.corpo.appendChild(el("div", { class: "pc-acoes-fim" }, [
          R.botao("Usar este recorte", null, "", function () {
            if (!rect || rect.x1 - rect.x0 < 0.02 || rect.y1 - rect.y0 < 0.02) { aviso("Arraste uma área maior."); return; }
            a.recorte = [rect.x0, rect.y0, rect.x1, rect.y1].map(function (v) { return Math.round(v * 10000) / 10000; });
            desenhar_anexos();
            g.fechar();
          }),
          R.botao("Página inteira", null, "", function () { a.recorte = null; desenhar_anexos(); g.fechar(); })
        ]));
        desenhar();
      })
      .catch(function (e) {
        g.corpo.innerHTML = "";
        g.corpo.appendChild(el("div", { class: "pc-vazio pc-erro", text: e.message }));
      });
  }

  /* ---------------------------------------------------------------- precedentes */
  function buscar_precedentes() {
    var termo = C.buscaTermo.value.trim();
    if (!C.area.value) { aviso("Escolha a área antes de buscar."); return; }
    if (termo.length < 3) { aviso("Digite pelo menos 3 letras."); return; }
    C.buscaBtn.disabled = true;
    R.api(API + "/jurisprudencia/buscar", { body: { area: C.area.value, termo: termo } })
      .then(function (r) {
        ESTADO.buscas.unshift({ busca: r.busca, termo: termo, itens: r.itens || [], aviso: r.aviso || "" });
        desenhar_buscas();
      })
      .catch(function (e) { aviso("A busca não rodou. " + e.message); })
      .then(function () { C.buscaBtn.disabled = false; });
  }

  function desenhar_buscas() {
    C.buscas.innerHTML = "";
    ESTADO.buscas.forEach(function (b) {
      var bloco_ = el("div", { class: "pc-item" }, [el("b", { text: "Busca: " + b.termo })]);
      if (!b.itens.length) bloco_.appendChild(el("small", { text: b.aviso || "Nenhum resultado com link." }));
      b.itens.forEach(function (it) {
        var chave = b.busca + "|" + it.n;
        var marca = el("input", { type: "checkbox", checked: !!ESTADO.marcados[chave] });
        marca.addEventListener("change", function () { ESTADO.marcados[chave] = marca.checked; });
        var rotulo = [it.processo, it.orgao, it.data].filter(Boolean).join(", ") || "Decisão";
        bloco_.appendChild(el("label", { class: "pc-check" }, [
          marca,
          el("span", {}, [
            el("span", { text: rotulo + " " }),
            el("a", { href: it.link, target: "_blank", rel: "noopener noreferrer", text: "(abrir decisão)" }),
            el("small", { text: it.trecho || "" })
          ])
        ]));
      });
      C.buscas.appendChild(bloco_);
    });
  }

  /* ---------------------------------------------------------------- gerar e baixar */
  function gerar() {
    var a = area(), p = peca();
    if (!a || !p) { aviso("Escolha a área e a peça."); return; }
    var variante = C.sel_var ? C.sel_var.value : "";
    if (C.sel_var && !variante) { aviso("Escolha " + (p.rotulo_variante || "o tipo") + "."); return; }
    if (!C.fatos.value.trim()) { aviso("Escreva os fatos do caso."); return; }
    var escolhidos = Object.keys(ESTADO.marcados).filter(function (k) { return ESTADO.marcados[k]; }).map(function (k) {
      var partes = k.split("|");
      return { busca: partes[0], n: parseInt(partes[1], 10) };
    });
    var corpo = {
      area: a.id, peca: p.id, variante: variante,
      caso: { cliente: C.cliente.value.trim(), numero_processo: C.processo.value.trim(), fatos: C.fatos.value.trim(),
              pedidos: C.pedidos.value.trim(), observacoes: C.obs.value.trim() },
      anexos: ESTADO.anexos.map(function (x) { return { id: x.id, recorte: x.recorte }; }),
      precedentes: escolhidos
    };
    C.gerarBtn.disabled = true;
    C.resultado.innerHTML = "";
    C.resultado.appendChild(el("div", { class: "pc-vazio", text: "Gerando a peça. Pode levar alguns minutos." }));
    R.api(API + "/gerar", { body: corpo })
      .then(mostrar_resultado)
      .catch(function (e) {
        C.resultado.innerHTML = "";
        C.resultado.appendChild(el("div", { class: "pc-vazio pc-erro", text: e.message }));
      })
      .then(function () { C.gerarBtn.disabled = false; });
  }

  function mostrar_resultado(r) {
    C.resultado.innerHTML = "";
    var marcas = r.pendencias
      ? r.pendencias + " ponto(s) marcado(s) para conferir (vermelho ou amarelo no Word)."
      : "Nenhum ponto marcado.";
    C.resultado.appendChild(el("div", { class: "pc-item" }, [
      el("b", { text: r.rotulo }),
      el("small", { text: "Peça pronta para revisão humana. Nada foi enviado nem protocolado." }),
      el("small", { text: marcas })
    ]));
    C.resultado.appendChild(el("div", { class: "pc-acoes" }, [
      R.botao("Baixar .docx", null, "", function () { R.baixar(r.download, "peca.docx"); })
    ]));
    listarMinhas();
  }

  function listarMinhas() {
    if (!C.minhas) return;
    R.api(API + "/pecas").then(function (r) {
      C.minhas.innerHTML = "";
      if (!r.itens || !r.itens.length) {
        C.minhas.appendChild(el("div", { class: "pc-vazio", text: "Nenhuma peça gerada ainda." }));
        return;
      }
      r.itens.forEach(function (it) {
        var quando = (it.criado_em || "").replace("T", " ").slice(0, 16);
        C.minhas.appendChild(el("div", { class: "pc-item" }, [
          el("b", { text: it.rotulo }),
          el("small", { text: quando + " · pontos para conferir: " + it.pendencias + " · aguardando revisão" }),
          el("div", { class: "pc-acoes" }, [
            R.botao("Baixar", null, "", function () { R.baixar(it.download, "peca.docx"); })
          ])
        ]));
      });
    }).catch(function (e) {
      C.minhas.innerHTML = "";
      C.minhas.appendChild(el("div", { class: "pc-vazio pc-erro", text: "Não consegui listar as peças. " + e.message }));
    });
  }

  /* ---------------------------------------------------------------- menu e partida */
  function montarMenu() {
    var bar = document.querySelector(".sidebar");
    if (!bar || !R.token()) return;
    var item = bar.querySelector("[data-esc-pecas]");
    var ancora = bar.querySelector("[data-esc-painel]") || bar.querySelector('a.nav-item[href="/chat"]') || bar.querySelector(".nav-sep");
    if (!ancora) return;
    if (!item) {
      item = el("a", { class: "nav-item", href: HASH, "data-esc-pecas": "1", role: "button", title: "Peças por área",
                        on: { click: function (ev) { ev.preventDefault(); abrir(); } } });
      item.innerHTML = '<span class="ico">' + R.ico("lista", 18) + '</span><span class="ry-nav-txt">Peças por área</span>';
    }
    if (ancora.nextElementSibling !== item) ancora.insertAdjacentElement("afterend", item);
    var recolhida = bar.classList.contains("collapsed");
    item.querySelector(".ry-nav-txt").hidden = recolhida;
  }

  /* o item de menu vem de menu-grupos.js (ESCMenu) */
  window.addEventListener("hashchange", function () { if (location.hash === HASH && R.token()) abrir(); });
  if (location.hash === HASH) setTimeout(function () { if (R.token()) abrir(); }, 700);
  window.ESCPecasArea = { abrir: abrir };
})();
