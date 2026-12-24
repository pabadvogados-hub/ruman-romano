/* Dossiê Vivo, em /dossie. Linha do tempo do caso montada com o que o cliente manda: a IA propõe, uma pessoa confirma.
   A régua no topo mostra mês a mês onde há prova, onde só há relato e onde não há nada.
   Depende de identidade-base.js (window.ESCR). Texto do cliente entra sempre como texto, nunca como HTML. */
(function () {
  "use strict";
  if (window.__escDossie || !window.ESCR) return;
  window.__escDossie = true;
  var R = window.ESCR, el = R.el, API = "/api/dossie";
  var AREAS = [["trabalhista", "Trabalhista"], ["previdenciario", "Previdenciário"], ["maternidade", "Salário-maternidade"],
               ["bancario", "Bancário"], ["alvara", "Alvará"], ["imobiliario", "Imobiliário"]];
  var TIPO = { texto: "Mensagem", audio: "Áudio", imagem: "Foto ou print", doc: "Documento", video: "Vídeo" };
  var SITUACAO = { aguardando_autorizacao: "Aguardando autorização", ativo: "Autorizado", revogado: "Autorização retirada" };
  var PRECISAO = [["dia", "Dia certo"], ["mes", "Só o mês"], ["ano", "Só o ano"], ["sem_data", "Sem data"]];
  var bloco = null, D = null, aba = "linha", mes = "";

  function estilo() {
    if (document.getElementById("esc-dossie-css")) return;
    var s = el("style", { id: "esc-dossie-css" });
    s.textContent =
      ".ds-topo{display:flex;flex-wrap:wrap;gap:10px;align-items:flex-start;justify-content:space-between}" +
      ".ds-topo h2,.ds h3{margin:0;color:var(--text)}.ds h3{font-size:16px;margin:20px 0 8px}" +
      ".ds-topo p,.ds p{margin:4px 0;line-height:1.5}.ds-acoes{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}" +
      ".ds-linha{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;justify-content:space-between;padding:13px 0;border-top:1px solid var(--border)}" +
      ".ds-linha>div:first-child{min-width:0;flex:1 1 240px}.ds .ry-abas{margin:16px 0 4px}" +
      ".ds-regua{display:flex;gap:3px;overflow-x:auto;padding:14px 0 4px;margin-top:8px}" +
      ".ds-mes{flex:1 0 46px;min-width:46px;border:0;background:none;padding:0 0 4px;color:var(--muted);font:inherit;font-size:12px;cursor:pointer;font-variant-numeric:tabular-nums}" +
      ".ds-mes:disabled{cursor:default}.ds-mes:focus-visible{outline:2px solid var(--gold);outline-offset:2px}" +
      ".ds-barra{display:flex;flex-direction:column;justify-content:flex-end;gap:2px;border-bottom:2px solid var(--border);margin-bottom:5px}" +
      ".ds-barra i{display:block;height:13px;border-radius:2px;border:1.5px solid var(--gold);box-sizing:border-box}.ds-barra i.p{background:var(--gold)}" +
      ".ds-mes:disabled .ds-barra{border-bottom:2px dashed var(--esc-ambar)}" +
      ".ds-mes[aria-pressed=true]{color:var(--text);font-weight:700}.ds-mes[aria-pressed=true] .ds-barra{border-color:var(--gold)}" +
      ".ds-leg{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:13px;color:var(--muted)}.ds-leg span{display:inline-flex;align-items:center;gap:6px}" +
      ".ds-leg i{width:18px;height:11px;border:1.5px solid var(--gold);border-radius:2px;box-sizing:border-box}.ds-leg i.p{background:var(--gold)}.ds-leg i.v{height:0;border:0;border-bottom:2px dashed var(--esc-ambar)}" +
      ".ds-fato{display:grid;grid-template-columns:104px minmax(0,1fr);gap:16px;padding:12px 0 16px}" +
      ".ds-fato>time{font-variant-numeric:tabular-nums;font-weight:600;text-align:right;padding-top:1px}.ds-fato>time small{display:block;font-weight:400;color:var(--muted)}" +
      ".ds-fato>div{border-left:2px solid var(--border);padding-left:18px;position:relative;overflow-wrap:anywhere}" +
      ".ds-fato>div:before{content:'';position:absolute;left:-7px;top:5px;width:12px;height:12px;box-sizing:border-box;border-radius:50%;border:2px solid var(--gold);background:var(--surface-solid)}" +
      ".ds-fato.p>div:before{background:var(--gold)}.ds blockquote{margin:6px 0;color:var(--muted);font-style:italic}" +
      ".ds-texto{white-space:pre-wrap;overflow-wrap:anywhere}.ds-hash{font-family:monospace;font-size:12px;overflow-wrap:anywhere}" +
      ".ds-marca{display:flex;gap:8px;align-items:center;margin:4px 0}" +
      "@media(max-width:600px){.ds-fato{grid-template-columns:1fr;gap:4px}.ds-fato>time{text-align:left}.ds-fato>time small{display:inline;margin-left:6px}.ds-acoes .ry-btn{min-height:44px}}";
    document.head.appendChild(s);
  }

  function falha(e) { R.aviso((e && e.message) || "Falha de conexão", "erro"); }
  function alerta(txt) { return el("div", { class: "ry-alerta", text: txt }); }
  function p(txt, cls) { return el("p", { class: cls || "", text: txt }); }
  function gav(o) { var g = R.gaveta(o); g.corpo.classList.add("ds"); return g; }
  function vazio(txt) { return el("div", { class: "ry-vazio", text: txt }); }
  function url(x) { return API + "/" + D.id + (x || ""); }

  function montar() {
    var conteudo = document.querySelector(".main .content");
    if (location.pathname !== "/dossie" || !conteudo) {
      if (bloco) { bloco.remove(); bloco = null; D = null; }
      return;
    }
    if (bloco && conteudo.contains(bloco)) return;
    estilo();
    bloco = el("section", { class: "ry-card ds", "data-esc-dossie": "1" });
    conteudo.appendChild(bloco);
    var m = /^#(\d+)$/.exec(location.hash);
    if (m) abrir(+m[1]); else lista();
  }

  /* ------------------------------------------------------------------ lista */
  function lista() {
    D = null;
    if (location.hash) history.replaceState({}, "", "/dossie");
    bloco.innerHTML = "";
    var corpo = el("div", {}, [vazio("Carregando")]);
    bloco.appendChild(el("div", { class: "ds-topo" }, [
      el("div", {}, [el("h2", { text: "Dossiê Vivo" }),
        p("O caso se monta com o que o cliente manda. Você confere cada fato e vê o que ainda falta provar.", "ry-muted")]),
      el("div", { class: "ds-acoes" }, [
        R.botao("Abrir dossiê", "mais", "ry-ok", novo),
        R.eu().admin ? R.botao("Ver caso fictício", "lista", "", function () {
          R.api(API + "/demonstracao", { method: "POST" }).then(receber).catch(falha);
        }) : null])
    ]));
    bloco.appendChild(corpo);
    R.api(API).then(function (ds) {
      corpo.innerHTML = "";
      if (!ds.length) corpo.appendChild(vazio("Nenhum dossiê para você ainda. Abra o primeiro ou veja o caso fictício."));
      ds.forEach(function (d) {
        corpo.appendChild(el("div", { class: "ds-linha" }, [
          el("div", {}, [el("strong", { text: d.cliente_nome }),
            p(d.area_nome + ", " + SITUACAO[d.situacao].toLowerCase() + ". " + d.registros + " registro(s), " + d.confirmados +
              " fato(s) confirmado(s)" + (d.a_conferir ? ", " + d.a_conferir + " para conferir" : "") + ".", "ry-muted")]),
          R.botao("Abrir", "pasta", "", function () { abrir(d.id); })
        ]));
      });
    }).catch(function (e) { corpo.innerHTML = ""; corpo.appendChild(alerta("Não consegui carregar os dossiês: " + e.message)); });
  }

  function novo() {
    var g = gav({ titulo: "Abrir dossiê", sub: "Nada é coletado antes de registrar a autorização do cliente.", largura: 560 });
    var area = R.selecao(AREAS, "trabalhista"), nome = el("input", { class: "ry-inp", maxlength: "200" });
    var busca = el("input", { class: "ry-inp", placeholder: "Nome ou telefone" }), escolhida = null;
    var achados = el("div");
    var ligada = p("Sem conversa ligada: os registros serão incluídos pela equipe.", "ry-muted");
    g.corpo.appendChild(el("div", { class: "ry-grade" }, [R.campo("Área", area), R.campo("Nome do cliente", nome),
      R.campo("Conversa do WhatsApp", busca, "Ligue para o sistema trazer sozinho o que o cliente mandar.", true)]));
    g.corpo.appendChild(el("div", { class: "ds-acoes" }, [R.botao("Buscar conversa", "lupa", "", procurar)]));
    g.corpo.appendChild(achados); g.corpo.appendChild(ligada);
    var btn = R.botao("Abrir dossiê", "check", "ry-ok", function () {
      btn.disabled = true;
      R.api(API, { body: { area: area.value, cliente_nome: nome.value.trim(), conversa_id: escolhida && escolhida.id } })
        .then(function (d) { g.fechar(); aba = "acesso"; receber(d); }).catch(function (e) { btn.disabled = false; falha(e); });
    });
    g.corpo.appendChild(el("div", { class: "ds-acoes" }, [btn]));
    function procurar() {
      var q = busca.value.trim().toLowerCase(), num = q.replace(/\D/g, "");
      if (q.length < 3) { R.aviso("Digite ao menos 3 letras ou números.", "erro"); return; }
      R.api("/api/atendimento/conversas").then(function (cs) {
        achados.innerHTML = "";
        cs = cs.filter(function (c) {
          return (c.contato_nome || "").toLowerCase().indexOf(q) >= 0 || (num.length > 2 && (c.contato_telefone || "").indexOf(num) >= 0);
        }).slice(0, 8);
        if (!cs.length) achados.appendChild(vazio("Nenhuma conversa encontrada entre as 200 mais recentes."));
        cs.forEach(function (c) {
          achados.appendChild(el("div", { class: "ds-linha" }, [
            el("div", { text: (c.contato_nome || "Sem nome") + ", " + c.contato_telefone }),
            R.botao("Usar esta", "check", "", function () {
              escolhida = c; if (!nome.value.trim()) nome.value = c.contato_nome || "";
              achados.innerHTML = ""; ligada.textContent = "Conversa ligada: " + (c.contato_nome || "") + ", " + c.contato_telefone;
            })]));
        });
      }).catch(falha);
    }
  }

  /* ------------------------------------------------------------------ dossiê */
  function abrir(id) { R.api(API + "/" + id).then(receber).catch(function (e) { falha(e); lista(); }); }
  function receber(d) {
    if (!bloco) return;
    if (!D || D.id !== d.id) { mes = ""; if (!D && aba !== "acesso") aba = "linha"; }
    D = d;
    history.replaceState({}, "", "/dossie#" + d.id);
    desenhar();
  }
  function fatos(st) { return D.fatos.filter(function (f) { return f.status === st; }); }

  function desenhar() {
    bloco.innerHTML = "";
    var ativo = D.situacao === "ativo", sug = fatos("sugerido").length;
    bloco.appendChild(el("div", {}, [R.botao("Todos os dossiês", "lista", "", function () { aba = "linha"; lista(); })]));
    if (D.demonstracao) bloco.appendChild(el("div", { style: "margin-top:12px" }, [
      alerta("Caso fictício, criado para demonstração. Nenhuma pessoa ou documento é real.")]));
    var at = R.botao("Trazer novidades", "atualizar", "", function () { atualizar(at); });
    bloco.appendChild(el("div", { class: "ds-topo", style: "margin-top:14px" }, [
      el("div", {}, [el("h2", { text: D.cliente_nome }), p(D.area_nome + ", " + SITUACAO[D.situacao].toLowerCase(), "ry-muted")]),
      el("div", { class: "ds-acoes", style: "margin:0" }, [
        ativo && !D.demonstracao ? at : null,
        R.botao("Dossiê em Word", "baixar", "", function () { R.baixar(url("/documento"), "Dossie.docx").catch(falha); }),
        R.botao("Pacote com originais", "pasta", "", function () { R.baixar(url("/pacote"), "Dossie.zip").catch(falha); })])
    ]));
    if (D.situacao === "aguardando_autorizacao") bloco.appendChild(alerta("Falta a autorização do cliente. Até ela ser registrada, nada é coletado nem analisado."));
    if (D.situacao === "revogado") bloco.appendChild(alerta("O cliente retirou a autorização em " + R.dataBR(D.revogado_em) + ". Nada novo entra aqui."));
    regua();
    var abas = el("div", { class: "ry-abas", role: "tablist" });
    [["linha", "Linha do tempo" + (sug ? " (" + sug + " para conferir)" : "")], ["registros", "Recebidos (" + D.registros.length + ")"],
     ["falta", "O que falta (" + D.lacunas.length + ")"], ["contra", "Outro lado"], ["mapa", "Mapa de Direitos"], ["acesso", "Autorização e acesso"]].forEach(function (a) {
      abas.appendChild(el("button", { type: "button", role: "tab", class: "ry-aba", "aria-selected": aba === a[0] ? "true" : "false", text: a[1],
        on: { click: function () { aba = a[0]; desenhar(); } } }));
    });
    bloco.appendChild(abas);
    var corpo = el("div", { role: "tabpanel" });
    bloco.appendChild(corpo);
    ({ linha: linha, registros: registros, falta: falta, contra: contra, mapa: mapa, acesso: acesso })[aba](corpo);
  }

  function regua() {
    if (!D.regua.length) return;
    var alto = 2 + 15 * D.regua.reduce(function (n, m) { return Math.max(n, Math.min(m.fatos, 4)); }, 1);
    var r = el("div", { class: "ds-regua", role: "group", "aria-label": "Fatos por mês" });
    D.regua.forEach(function (m) {
      var barra = el("span", { class: "ds-barra", style: "height:" + alto + "px" }), i;
      for (i = 0; i < Math.min(m.fatos, 4); i++) barra.appendChild(el("i", { class: i >= Math.min(m.fatos, 4) - m.com_prova ? "p" : "" }));
      var rot = m.mes.slice(5) + "/" + m.mes.slice(2, 4), resumo = m.fatos + " fato(s), " + m.com_prova + " com prova";
      r.appendChild(el("button", { type: "button", class: "ds-mes", disabled: !m.fatos, title: rot + ": " + resumo,
        "aria-label": rot + ", " + resumo, "aria-pressed": mes === m.mes ? "true" : "false",
        on: { click: function () { mes = mes === m.mes ? "" : m.mes; aba = "linha"; desenhar(); } } }, [barra, rot]));
    });
    bloco.appendChild(r);
    bloco.appendChild(el("div", { class: "ds-leg" }, [
      el("span", {}, [el("i", { class: "p" }), "Com prova"]), el("span", {}, [el("i"), "Só relato"]),
      el("span", {}, [el("i", { class: "v" }), "Nada registrado"]), el("span", { text: "Toque em um mês para ver só ele" })]));
  }

  function atualizar(btn) {
    btn.disabled = true;
    btn.querySelector("span").textContent = "Lendo as mensagens";
    R.api(url("/atualizar"), { method: "POST" }).then(function (d) {
      var a = d.atualizacao;
      receber(d);
      R.aviso(!a.ia ? a.novos + " registro(s) novo(s). A IA não respondeu: a leitura fica na fila." :
        a.novos + " registro(s) novo(s) e " + a.fatos + " fato(s) para conferir" + (a.restam ? ". Ainda há " + a.restam + " na fila." : "."), a.ia ? "ok" : "erro");
    }).catch(function (e) { falha(e); desenhar(); });
  }

  function linha(c) {
    var sug = fatos("sugerido"), conf = fatos("confirmado"), desc = fatos("descartado");
    if (mes) {
      var no = function (f) { return f.data.slice(0, 7) === mes && f.precisao !== "ano"; };
      sug = sug.filter(no); conf = conf.filter(no); desc = [];
      c.appendChild(el("div", { class: "ds-acoes" }, [R.botao("Mostrar todos os meses", "x", "", function () { mes = ""; desenhar(); })]));
    }
    if (sug.length) {
      c.appendChild(el("h3", { text: "Para conferir" }));
      c.appendChild(p("Sugestões da IA. Compare com as palavras do cliente ou com a imagem antes de confirmar.", "ry-muted"));
      sug.forEach(function (f) { c.appendChild(fato(f)); });
    }
    c.appendChild(el("h3", { text: "Fatos confirmados" }));
    if (!conf.length) c.appendChild(vazio("Nenhum fato confirmado" + (mes ? " neste mês." : " ainda.")));
    conf.forEach(function (f) { c.appendChild(fato(f)); });
    if (D.situacao === "ativo") c.appendChild(el("div", { class: "ds-acoes" }, [R.botao("Incluir fato", "mais", "", function () { editar(null); })]));
    if (desc.length) {
      var det = el("details", { style: "margin-top:16px" }, [el("summary", { text: "Descartados (" + desc.length + ")" })]);
      desc.forEach(function (f) { det.appendChild(fato(f)); });
      c.appendChild(det);
    }
  }

  function fato(f, simples) {
    var quando = el("time", {}, [f.data_texto, f.data_deduzida ? el("small", { text: "data deduzida" }) : null]);
    var provas = f.com_prova ? "Prova: " + f.provas.map(function (i) { return "registro " + i; }).join(", ") : "Só relato, sem prova anexada";
    return el("article", { class: "ds-fato" + (f.com_prova ? " p" : "") }, [quando, el("div", {}, [
      el("span", { class: "ry-chip", text: D ? D.categorias[f.categoria] : "" }),
      p(f.descricao), f.trecho ? el("blockquote", { text: "“" + f.trecho + "”" }) : null,
      f.pessoas ? p("Quem viu ou participou: " + f.pessoas, "ry-muted") : null, p(provas, "ry-muted"),
      simples ? null : el("div", { class: "ds-acoes" }, [
        f.status !== "confirmado" ? R.botao("Confirmar", "check", "ry-ok", function () { gravar(f, corpoDe(f, "confirmado")).catch(falha); }) : null,
        R.botao(f.status === "sugerido" ? "Ajustar" : "Editar", "caneta", "", function () { editar(f); }),
        f.status === "sugerido" ? R.botao("Descartar", "x", "", function () { gravar(f, corpoDe(f, "descartado")).catch(falha); }) : null,
        f.registro_id ? R.botao("Ver registro", "chat", "", function () { verRegistro(f.registro_id); }) : null])
    ])]);
  }
  function corpoDe(f, st) {
    return { categoria: f.categoria, descricao: f.descricao, data: f.data, precisao: f.precisao, pessoas: f.pessoas,
      provas: f.provas, registro_id: f.registro_id, status: st };
  }
  function gravar(f, corpo) {
    return R.api(url("/fatos" + (f ? "/" + f.id : "")), { method: f ? "PUT" : "POST", body: corpo }).then(function (d) {
      receber(d); R.aviso(corpo.status === "descartado" ? "Fato descartado." : "Fato confirmado.");
    });
  }

  function editar(f) {
    var g = gav({ titulo: f ? "Conferir fato" : "Incluir fato", largura: 620 });
    f = f || { categoria: "outro", descricao: "", data: "", precisao: "dia", pessoas: "", provas: [], novo: true };
    var cat = R.selecao(Object.keys(D.categorias).map(function (k) { return [k, D.categorias[k]]; }), f.categoria);
    var desc = el("textarea", { class: "ry-inp", rows: "3", maxlength: "500" }); desc.value = f.descricao;
    var data = el("input", { class: "ry-inp", type: "date" }); data.value = f.data;
    var prec = R.selecao(PRECISAO, f.precisao), viu = el("input", { class: "ry-inp", maxlength: "300" }); viu.value = f.pessoas;
    if (f.trecho) g.corpo.appendChild(el("blockquote", { text: "“" + f.trecho + "”" }));
    g.corpo.appendChild(el("div", { class: "ry-grade" }, [R.campo("O que aconteceu", desc, "Só o que foi dito ou mostrado, sem conclusão.", true),
      R.campo("Tipo", cat), R.campo("Quem viu ou participou", viu), R.campo("Data", data, "Só o mês? Use o dia 1 e marque ao lado."), R.campo("Certeza da data", prec)]));
    var provas = D.registros.filter(function (r) { return r.natureza === "prova"; }), marcas = [];
    g.corpo.appendChild(el("h3", { text: "Provas deste fato" }));
    if (!provas.length) g.corpo.appendChild(p("Nenhum registro marcado como prova ainda.", "ry-muted"));
    provas.forEach(function (r) {
      var m = el("input", { type: "checkbox", value: String(r.id) }); m.checked = f.provas.indexOf(r.id) >= 0; marcas.push(m);
      g.corpo.appendChild(el("label", { class: "ds-marca" }, [m, "Registro " + r.id + ": " + (r.rotulo || TIPO[r.tipo])]));
    });
    var btn = R.botao("Confirmar fato", "check", "ry-ok", function () {
      btn.disabled = true;
      gravar(f.novo ? null : f, { categoria: cat.value, descricao: desc.value.trim(), data: prec.value === "sem_data" ? "" : data.value,
        precisao: data.value ? prec.value : "sem_data", pessoas: viu.value, registro_id: f.registro_id, status: "confirmado",
        provas: marcas.filter(function (m) { return m.checked; }).map(function (m) { return +m.value; }) })
        .then(g.fechar).catch(function (e) { btn.disabled = false; falha(e); });
    });
    g.corpo.appendChild(el("div", { class: "ds-acoes" }, [btn, f.status === "confirmado" ? R.botao("Descartar fato", "x", "ry-perigo", function () {
      gravar(f, corpoDe(f, "descartado")).then(g.fechar).catch(falha);
    }) : null]));
  }

  function verRegistro(id) {
    var r = D.registros.filter(function (x) { return x.id === id; })[0];
    if (!r) return;
    var g = gav({ titulo: "Registro " + r.id, sub: (r.rotulo || TIPO[r.tipo]) + ", recebido em " + R.dataBR(r.recebido_em), largura: 620 });
    g.corpo.appendChild(el("p", { class: "ds-texto", text: r.texto || (r.tipo === "imagem" ? "" : "Sem texto. Abra o original para ver o conteúdo.") }));
    if (r.texto_imagem) {
      g.corpo.appendChild(p("Texto copiado da imagem pela IA. Confira com o original.", "ry-muted"));
      g.corpo.appendChild(el("blockquote", { class: "ds-texto", text: r.texto_imagem }));
    }
    if (r.arquivo_status === "guardado") {
      if (r.tipo === "imagem" || r.tipo === "audio") {
        var vista = el("div"); g.corpo.appendChild(vista);
        R.fetch(url("/registros/" + r.id + "/arquivo"), { headers: { Authorization: "Bearer " + R.token() } })
          .then(function (x) { if (!x.ok) throw new Error(); return x.blob(); }).then(function (b) {
            var u = URL.createObjectURL(new Blob([b], { type: r.tipo === "imagem" ? "image/*" : "audio/ogg" }));
            vista.appendChild(r.tipo === "imagem" ? el("img", { src: u, alt: r.rotulo || "Imagem recebida", style: "max-width:100%;border-radius:8px" })
              : el("audio", { src: u, controls: true, style: "width:100%" }));
            g.aoFechar = function () { URL.revokeObjectURL(u); };
          }).catch(function () { vista.appendChild(alerta("Não consegui abrir o original aqui. Tente baixar.")); });
      }
      g.corpo.appendChild(el("div", { class: "ds-acoes" }, [R.botao("Baixar original", "baixar", "", function () {
        R.baixar(url("/registros/" + r.id + "/arquivo"), r.arquivo).catch(falha); })]));
      g.corpo.appendChild(p("Código de conferência do arquivo (SHA-256)", "ry-muted"));
      g.corpo.appendChild(el("div", { class: "ds-hash", text: r.sha256 }));
    }
  }

  function registros(c) {
    if (D.situacao === "ativo") c.appendChild(el("div", { class: "ds-acoes" }, [R.botao("Incluir relato ou arquivo", "mais", "ry-ok", incluirRegistro)]));
    if (D.na_fila) c.appendChild(p(D.na_fila + " registro(s) ainda não lido(s) pela IA. Use Trazer novidades.", "ry-muted"));
    if (!D.registros.length) c.appendChild(vazio("Nada recebido ainda."));
    D.registros.slice().reverse().forEach(function (r) {
      var nat = R.selecao([["relato", "Relato do cliente"], ["prova", "Prova"]], r.natureza);
      nat.style.width = "auto"; nat.setAttribute("aria-label", "Natureza do registro " + r.id);
      nat.addEventListener("change", function () { R.api(url("/registros/" + r.id), { method: "PATCH", body: { natureza: nat.value } }).then(receber).catch(function (e) { falha(e); desenhar(); }); });
      var situ = r.arquivo_status === "indisponivel" ? "O arquivo ainda não foi recuperado do WhatsApp." :
        r.tipo === "audio" && !r.texto ? "Áudio sem transcrição. Ouça o original." :
        r.leitura === "sem_texto" ? "Imagem sem texto. A IA não descreve fotos: inclua o fato você mesmo." :
        r.leitura === "ilegivel" ? "A IA não conseguiu ler esta imagem. Abra o original." :
        r.leitura === "lido" ? "Lido na imagem: " + (r.texto_imagem.length > 160 ? r.texto_imagem.slice(0, 160) + "..." : r.texto_imagem) : "";
      c.appendChild(el("div", { class: "ds-linha" }, [
        el("div", {}, [el("strong", { text: "Registro " + r.id + ": " + (r.rotulo || TIPO[r.tipo]) }), p("Recebido em " + R.dataBR(r.recebido_em), "ry-muted"),
          r.texto ? p(r.texto.length > 180 ? r.texto.slice(0, 180) + "..." : r.texto) : null, situ ? p(situ, "ry-muted") : null]),
        el("div", { class: "ds-acoes", style: "margin:0" }, [nat, R.botao("Abrir", "doc", "", function () { verRegistro(r.id); })])
      ]));
    });
  }

  function incluirRegistro() {
    var g = gav({ titulo: "Incluir relato ou arquivo", largura: 560 });
    var txt = el("textarea", { class: "ry-inp", rows: "5" }), arq = el("input", { class: "ry-inp", type: "file" });
    var rot = el("input", { class: "ry-inp", maxlength: "200", placeholder: "Ex.: atestado de 5 dias" });
    var nat = R.selecao([["relato", "Relato do cliente"], ["prova", "Prova (documento, foto, print, gravação)"]], "relato");
    var dia = el("input", { class: "ry-inp", type: "date" });
    arq.addEventListener("change", function () { var a = arq.files[0]; if (a && !/^audio/.test(a.type)) nat.value = "prova"; });
    g.corpo.appendChild(el("div", { class: "ry-grade" }, [R.campo("Palavras do cliente", txt, "Escreva como ele disse.", true), R.campo("Arquivo", arq, "Até 40 MB. O áudio é transcrito.", true),
      R.campo("Nome do registro", rot), R.campo("Natureza", nat), R.campo("Recebido em", dia, "Vazio usa hoje.")]));
    var btn = R.botao("Guardar", "check", "ry-ok", function () {
      var fd = new FormData();
      fd.append("texto", txt.value); fd.append("rotulo", rot.value); fd.append("natureza", nat.value); fd.append("recebido", dia.value);
      if (arq.files[0]) fd.append("arquivo", arq.files[0], arq.files[0].name);
      btn.disabled = true;
      R.api(url("/registros"), { body: fd }).then(function (d) { g.fechar(); aba = "registros"; receber(d); R.aviso("Registro guardado."); })
        .catch(function (e) { btn.disabled = false; falha(e); });
    });
    g.corpo.appendChild(el("div", { class: "ds-acoes" }, [btn]));
  }

  function falta(c) {
    c.appendChild(p("Calculado sobre os fatos confirmados. As perguntas pedem o que a pessoa já tem, sem sugerir resposta.", "ry-muted"));
    if (!D.lacunas.length) c.appendChild(vazio(fatos("confirmado").length ? "Nenhuma lacuna apontada. A conferência do advogado continua necessária." : "Confirme os primeiros fatos para ver o que falta."));
    D.lacunas.forEach(function (x) {
      c.appendChild(el("div", { class: "ds-linha" }, [el("div", {}, [el("strong", { text: x.titulo }), p(x.texto)]),
        el("div", { class: "ds-acoes", style: "margin:0" }, [
          R.botao("Ver fatos", "lista", "", function () {
            var g = gav({ titulo: x.titulo, largura: 620 });
            var cx = el("div", { class: "ds" }); g.corpo.appendChild(cx);
            D.fatos.filter(function (f) { return x.fatos.indexOf(f.id) >= 0; }).forEach(function (f) { cx.appendChild(fato(f, true)); });
          }), R.botao("Perguntar ao cliente", "chat", "", function () { perguntar(x.pergunta, "Perguntar ao cliente"); })])]));
    });
  }

  function perguntar(texto, titulo) {
    var g = gav({ titulo: titulo, sub: D.conversa_id ? "O texto vai para Aguardando aprovação. Só sai depois que um sócio aprovar." : "Este dossiê não está ligado ao WhatsApp. Copie o texto se precisar.", largura: 560 });
    var t = el("textarea", { class: "ry-inp", rows: "9", maxlength: "2000", "aria-label": "Mensagem ao cliente" }); t.value = texto;
    g.corpo.appendChild(t);
    var btn = R.botao(D.conversa_id ? "Mandar para aprovação" : "Copiar texto", "check", "ry-ok", function () {
      if (!D.conversa_id) { navigator.clipboard.writeText(t.value).then(function () { R.aviso("Texto copiado."); }, function () { t.select(); }); return; }
      btn.disabled = true;
      R.api(url("/pedir"), { body: { texto: t.value } }).then(function () { g.fechar(); R.aviso("Pergunta na fila de aprovação."); })
        .catch(function (e) { btn.disabled = false; falha(e); });
    });
    g.corpo.appendChild(el("div", { class: "ds-acoes" }, [btn]));
  }

  /* ------------------------------------------------------------------ Advogado do outro lado */
  var FORCA = { alta: "Risco alto", media: "Risco médio", baixa: "Risco baixo" }, rodada = 0;
  function contra(c) {
    var id = D.id;
    c.appendChild(p("Carregando", "ry-muted"));
    R.api(url("/contraditorio")).then(function (r) { if (c.isConnected && D && D.id === id) desenharContra(c, r); })
      .catch(function (e) { c.innerHTML = ""; c.appendChild(alerta("Não consegui carregar: " + e.message)); });
  }
  function desenharContra(c, r) {
    var id = D.id, x = r.rodadas.filter(function (y) { return y.id === rodada; })[0] || r.rodadas[0];
    c.innerHTML = "";
    c.appendChild(el("h3", { text: "Advogado do outro lado" }));
    c.appendChild(p("A IA defende " + r.adversario + " e ataca o caso antes que o outro lado ataque. É estudo interno: não vai para o Word nem para o cliente.", "ry-muted"));
    var rodando = r.rodadas.some(function (y) { return y.status === "rodando"; });
    if (rodando) {
      c.appendChild(el("p", { role: "status", text: "Analisando o caso. Pode levar alguns minutos, e você pode sair desta tela." }));
      setTimeout(function () {
        if (!c.isConnected || !D || D.id !== id) return;
        R.api(url("/contraditorio")).then(function (n) { if (c.isConnected && D && D.id === id) desenharContra(c, n); }).catch(function () {
          if (c.isConnected) c.appendChild(alerta("Perdi a conexão. Abra a aba de novo para ver o resultado."));
        });
      }, 4000);
    } else if (D.situacao === "ativo") c.appendChild(el("div", { class: "ds-acoes" }, [
      R.botao("Atacar o caso", "escudo", "ry-ok", function () { rodar(c, new FormData()).catch(falha); }),
      R.botao("Atacar uma peça", "doc", "", function () { atacarPeca(c); })]));
    if (r.rodadas.length > 1) {
      var s = R.selecao(r.rodadas.map(function (y) { return [String(y.id), R.dataBR(y.criado_em) + ", " + (y.peca_nome || "só o caso") + " (" + y.id + ")"]; }), String(x.id));
      s.addEventListener("change", function () { rodada = +s.value; desenharContra(c, r); });
      c.appendChild(R.campo("Análise", s, null, true));
    }
    if (!x) { c.appendChild(vazio("Nenhuma análise ainda. Ela usa os fatos confirmados e o que falta.")); return; }
    if (x.status === "erro") { c.appendChild(alerta("Esta análise não terminou. Tente de novo.")); return; }
    if (x.status !== "pronto") return;
    var feitos = x.pontos.filter(function (q) { return q.resolvido; }).length;
    c.appendChild(p((x.peca_nome ? "Peça: " + x.peca_nome + ". " : "") + x.pontos.length + " ponto(s), " + feitos + " resolvido(s)." +
      (x.descartados ? " " + x.descartados + " descartado(s) por citar lei ou não ter apoio no material." : ""), "ry-muted"));
    if (!x.pontos.length) c.appendChild(vazio("Nenhum ponto com apoio no material. Isso não quer dizer que o caso não tenha risco."));
    x.pontos.forEach(function (q) {
      var usados = D.fatos.filter(function (f) { return q.fatos.indexOf(f.id) >= 0; });
      c.appendChild(el("article", { class: "ds-linha" }, [el("div", {}, [
        el("span", { class: "ry-chip", text: q.resolvido ? "Resolvido" : FORCA[q.forca] }),
        el("p", {}, [el("strong", { text: q.titulo })]), p(q.ataque),
        q.trecho ? el("blockquote", { text: "“" + q.trecho + "”" }) : null,
        el("p", {}, [el("strong", { text: "Para se preparar: " }), q.preparo]),
        el("div", { class: "ds-acoes" }, [
          usados.length ? R.botao("Ver fatos", "lista", "", function () {
            var g = gav({ titulo: q.titulo, largura: 620 });
            usados.forEach(function (f) { g.corpo.appendChild(fato(f, true)); });
          }) : null,
          R.botao(q.resolvido ? "Reabrir" : "Marcar como resolvido", "check", "", function () {
            R.api(url("/contraditorio/" + x.id + "/" + q.n), { method: "PATCH", body: { resolvido: !q.resolvido } })
              .then(function (novo) {
                r.rodadas = r.rodadas.map(function (y) { return y.id === novo.id ? novo : y; });
                if (c.isConnected) desenharContra(c, r);
              }).catch(falha);
          })])
      ])]));
    });
  }
  function rodar(c, fd) {
    return R.api(url("/contraditorio"), { body: fd }).then(function (n) { rodada = n.id; if (c.isConnected) { c.innerHTML = ""; contra(c); } });
  }
  function atacarPeca(c) {
    var g = gav({ titulo: "Atacar uma peça", sub: "A IA compara a peça com os fatos confirmados. O texto da peça não fica guardado, só os pontos.", largura: 620 });
    var t = el("textarea", { class: "ry-inp", rows: "9" }), a = el("input", { class: "ry-inp", type: "file", accept: ".docx,.pdf" });
    g.corpo.appendChild(R.campo("Cole a peça", t, null, true));
    g.corpo.appendChild(R.campo("Ou envie o arquivo", a, "Word (.docx) ou PDF com texto.", true));
    var btn = R.botao("Atacar a peça", "escudo", "ry-ok", function () {
      if (!t.value.trim() && !a.files[0]) { R.aviso("Cole o texto ou escolha um arquivo.", "erro"); return; }
      var fd = new FormData();
      if (a.files[0]) fd.append("arquivo", a.files[0], a.files[0].name); else fd.append("texto", t.value);
      btn.disabled = true;
      rodar(c, fd).then(g.fechar).catch(function (e) { btn.disabled = false; falha(e); });
    });
    g.corpo.appendChild(el("div", { class: "ds-acoes" }, [btn]));
  }

  function mapa(c) {
    if (window.ESCMapaDireitos) window.ESCMapaDireitos(c, D.id);
    else c.appendChild(alerta("O Mapa de Direitos não carregou. Atualize a página."));
  }

  function acesso(c) {
    c.appendChild(el("h3", { text: "Autorização do cliente" }));
    if (D.situacao === "ativo") {
      c.appendChild(p("Registrada em " + R.dataBR(D.autorizado_em) + " por " + D.autorizacao_por + ". " + D.autorizacao_como));
      if (!D.demonstracao) c.appendChild(el("div", { class: "ds-acoes" }, [R.botao("O cliente retirou a autorização", "x", "ry-perigo", function () {
        if (confirm("Registrar que o cliente retirou a autorização? A coleta para na hora.")) R.api(url("/revogar"), { method: "POST" }).then(receber).catch(falha);
      })]));
    } else {
      var como = el("input", { class: "ry-inp", maxlength: "300", placeholder: "Ex.: respondeu AUTORIZO no WhatsApp hoje às 14h" });
      var ant = el("input", { type: "checkbox" });
      c.appendChild(el("div", { class: "ds-acoes" }, [R.botao("Pedir autorização ao cliente", "chat", "", function () { perguntar(D.pedido_autorizacao, "Pedir autorização"); })]));
      c.appendChild(R.campo("Como o cliente autorizou", como, null, true));
      c.appendChild(el("label", { class: "ds-marca" }, [ant, "Ele também autorizou usar as mensagens que já tinha mandado"]));
      c.appendChild(el("div", { class: "ds-acoes" }, [R.botao("Registrar autorização", "check", "ry-ok", function () {
        R.api(url("/autorizacao"), { body: { como: como.value.trim(), inclui_anteriores: ant.checked } }).then(function (d) { receber(d); R.aviso("Autorização registrada."); }).catch(falha);
      })]));
    }
    c.appendChild(el("h3", { text: "Quem pode abrir" }));
    c.appendChild(p("O sócio da área, quem abriu o dossiê e as pessoas liberadas aqui. Ser administrador não basta."));
    if (!D.acessos.length) c.appendChild(p("Ninguém mais foi liberado.", "ry-muted"));
    D.acessos.forEach(function (a) {
      c.appendChild(el("div", { class: "ds-linha" }, [el("div", { text: a.email }), D.sou_socio ? R.botao("Retirar", "x", "", function () {
        R.api(url("/acessos/" + encodeURIComponent(a.email)), { method: "DELETE" }).then(receber).catch(falha); }) : null]));
    });
    if (D.sou_socio) {
      var em = el("input", { class: "ry-inp", type: "email" });
      c.appendChild(R.campo("Liberar para (e-mail de login)", em, null, true));
      c.appendChild(el("div", { class: "ds-acoes" }, [R.botao("Liberar", "check", "", function () { R.api(url("/acessos"), { body: { email: em.value } }).then(receber).catch(falha); })]));
    }
    c.appendChild(el("h3", { text: "Histórico" }));
    if (!D.trilha.length) c.appendChild(p("Nada ainda.", "ry-muted"));
    D.trilha.forEach(function (t) { c.appendChild(p(R.dataBR(t.em) + ", " + t.quem + " " + t.acao + (t.detalhe ? ": " + t.detalhe : ""), "ry-muted")); });
    if (D.demonstracao) c.appendChild(el("div", { class: "ds-acoes" }, [R.botao("Apagar caso fictício", "x", "ry-perigo", function () {
      if (confirm("Apagar o caso fictício?")) R.api(url("/demonstracao"), { method: "DELETE" }).then(function () { aba = "linha"; lista(); }).catch(falha);
    })]));
  }

  R.vigiar(montar);
})();
