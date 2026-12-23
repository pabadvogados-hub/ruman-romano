/* Tela "Marketing" (rota /marketing): painel por socio com as duas contas Meta e o CRM cruzado, fechamento da semana,
   anuncios comparados por quem se qualificou, propostas de pausa ou verba (so viram Meta com confirmacao de admin),
   semana de conteudo pela matriz de cada area, tecnicas, artes, revisao de publicidade, fila e melhor horario. Usa window.ESCR (identidade-base.js).
   Nada e publicado aqui sem conta conectada: a fila mostra o estado real. Sem emoji. */
(function () {
  "use strict";
  var ESC = window.ESCR;
  if (!ESC || window.__escMarketingSocios) return;
  window.__escMarketingSocios = true;

  var ROTA = "/marketing", TELA = "esc-mkt-tela", ESTILO = "esc-mkt-estilo", API = "/api/marketing-socios";
  var E = { socio: "elaine", dias: 7, aba: "painel", admin: false, socios: [], catalogo: {} };
  var CANAIS = [["instagram", "Instagram"], ["tiktok", "TikTok"], ["youtube", "YouTube"]];
  var FORMATOS = [["video", "Vídeo"], ["carrossel", "Carrossel"], ["estatico", "Estático"]];
  var STATUS_CONTEUDO = { rascunho: "Rascunho", em_revisao: "Em aprovação", aprovado: "Aprovado",
                          reprovado: "Reprovado", na_fila: "Na fila" };
  var SITUACAO = { todos: "Todos os contatos", qualificados: "Qualificados", desqualificados: "Desqualificados",
                   triagem: "Em triagem" };
  var STATUS_FILA = { aguardando_conta: "Na fila: ainda não publicado", publicando: "Publicando agora", publicado: "Publicado", falhou: "Não foi publicado" };

  function el(t, p, f) { return ESC.el(t, p, (f || []).filter(Boolean)); }
  function reais(v) {
    if (v == null) return "sem dado";
    return "R$ " + Number(v).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  function inteiro(v) { return v == null ? "sem dado" : Number(v).toLocaleString("pt-BR"); }
  function vazio(t) { return el("p", { class: "mkt-vazio", text: t }); }
  function erro(e) { ESC.aviso((e && e.message) || "Não foi possível concluir agora.", "erro"); }
  function bt(t, cls, fn) { return ESC.botao(t, null, cls || "", fn); }
  function sec(titulo, filhos) { return el("section", { class: "mkt-sec" }, [el("h2", { text: titulo })].concat(filhos)); }
  function nomeSocio() {
    var s = E.socios.filter(function (x) { return x.chave === E.socio; })[0];
    return s ? s.tratamento : E.socio;
  }
  function areas() {
    var s = E.socios.filter(function (x) { return x.chave === E.socio; })[0];
    return ((s && s.nucleos) || []).map(function (n) { return [n.chave, n.rotulo]; });
  }
  function catalogo() {
    if (!E.catalogo[E.socio]) {
      E.catalogo[E.socio] = ESC.api(API + "/tecnicas?socio=" + E.socio).catch(function (e) { delete E.catalogo[E.socio]; throw e; });
    }
    return E.catalogo[E.socio];
  }
  function redesenhar() { if (document.getElementById(TELA)) desenhar(); }

  /* chamada que muda algo: mostra o aviso e redesenha */
  function fazer(caminho, corpo, msg, metodo) {
    return ESC.api(API + caminho, { method: metodo || "POST", body: corpo || {} }).then(function () {
      if (msg) ESC.aviso(msg);
      redesenhar();
    }).catch(erro);
  }

  function estilo() {
    if (document.getElementById(ESTILO)) return;
    document.head.appendChild(el("style", { id: ESTILO, text:
      "#" + TELA + "{" +
      "color:var(--text);box-sizing:border-box;font-size:14px;min-width:0}" +
      ".content.mkt-dentro>*:not(#" + TELA + "){display:none!important}" +
      "#" + TELA + " *{box-sizing:border-box}" +
      ".mkt-topo{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between;margin-bottom:12px}" +
      ".mkt-topo h1{font-size:20px;margin:0}" +
      ".mkt-abas{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:12px}" +
      ".mkt-abas button[aria-pressed=true]{font-weight:700;text-decoration:underline}" +
      ".mkt-sec{background:var(--surface-solid);border:1px solid var(--border);border-radius:10px;padding:14px;margin:0 0 14px}" +
      ".mkt-sec h2{font-size:16px;margin:0 0 10px}" +
      ".mkt-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:8px;margin-bottom:14px}" +
      ".mkt-kpi{background:var(--surface-solid);border:1px solid var(--border);border-radius:10px;padding:10px;" +
      "text-align:left;cursor:pointer;font:inherit;color:inherit}" +
      ".mkt-kpi small{display:block;color:var(--muted)}.mkt-kpi strong{font-size:18px}" +
      ".mkt-card{border:1px solid var(--border);border-radius:8px;padding:10px;margin-bottom:8px}" +
      ".mkt-grade{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:6px 12px;margin:6px 0}" +
      ".mkt-grade span{display:block;color:var(--muted);font-size:12px}" +
      ".mkt-num{background:none;border:0;padding:0;font:inherit;color:inherit;text-decoration:underline;cursor:pointer}" +
      ".mkt-linha{display:flex;flex-wrap:wrap;gap:10px}.mkt-linha>*{flex:1 1 160px}" +
      ".mkt-aviso{background:var(--esc-ambar-bg);color:var(--esc-ambar);border:1px solid var(--border);margin:0 0 14px;border-radius:8px;padding:10px}" +
      ".mkt-vazio{color:var(--muted);margin:6px 0}.mkt-erro{color:var(--esc-vermelho)}" +
      ".mkt-texto{white-space:pre-wrap;word-break:break-word;background:var(--chip);border-radius:8px;padding:10px;margin:8px 0}" +
      ".mkt-item{border-bottom:1px solid var(--border);padding:8px 0}" +
      ".mkt-midias{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0}" +
      ".mkt-midias img,.mkt-midias video{width:104px;height:130px;object-fit:cover;border:1px solid var(--border);border-radius:6px}" +
      ".mkt-card details{margin:8px 0}.mkt-card summary{cursor:pointer}" +
      ".mkt-acoes{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}" +
      "@media (max-width:600px){.mkt-sec{padding:10px}}" }));
  }

  /* ---------------------------------------------------------------- painel */
  function kpi(rotulo, valor, fn) {
    return el("button", { type: "button", class: "mkt-kpi", on: { click: fn } }, [
      el("small", { text: rotulo }), el("strong", { text: valor })]);
  }

  function listaLeads(situacao, origem) {
    var g = ESC.gaveta({ titulo: SITUACAO[situacao] + (origem ? " · " + origem : ""),
                         sub: "Conversas do CRM de " + nomeSocio() + ", no período", largura: 520 });
    g.corpo.appendChild(vazio("Carregando..."));
    var q = "?socio=" + E.socio + "&dias=" + E.dias + "&situacao=" + situacao +
            (origem ? "&origem=" + encodeURIComponent(origem) : "");
    ESC.api(API + "/painel/leads" + q).then(function (lista) {
      g.corpo.innerHTML = "";
      if (!lista.length) return g.corpo.appendChild(vazio("Nenhuma conversa nesta situação no período."));
      lista.forEach(function (l) {
        g.corpo.appendChild(el("div", { class: "mkt-item" }, [
          el("strong", { text: l.nome }),
          el("div", { text: "Final " + l.telefone_final + " · " + (l.area || "sem área") + " · " + (l.etapa || "") }),
          l.motivo ? el("small", { text: "Motivo: " + l.motivo }) : null]));
      });
    }).catch(function (e) { g.corpo.innerHTML = ""; g.corpo.appendChild(vazio(e.message)); });
  }

  function cardCampanha(c) {
    var numLead = function (v, situacao) {
      return el("button", { type: "button", class: "mkt-num", text: inteiro(v),
                            on: { click: function () { listaLeads(situacao, c.nome); } } });
    };
    var motivos = c.motivos.slice(0, 3).map(function (m) { return m.motivo + " (" + m.total + ")"; }).join("; ");
    return el("div", { class: "mkt-card" }, [
      el("strong", { text: c.nome }),
      el("div", { text: "Situação na Meta: " + c.status }),
      el("div", { class: "mkt-grade" }, [
        el("div", null, [el("span", { text: "Orçamento diário" }), el("b", { text: reais(c.orcamento_diario) })]),
        el("div", null, [el("span", { text: "Investido" }), el("b", { text: reais(c.gasto) })]),
        el("div", null, [el("span", { text: "Leads na Meta" }), el("b", { text: inteiro(c.leads_meta) })]),
        el("div", null, [el("span", { text: "Leads no CRM" }), numLead(c.leads_crm, "todos")]),
        el("div", null, [el("span", { text: "Qualificados" }), numLead(c.qualificados, "qualificados")]),
        el("div", null, [el("span", { text: "Desqualificados" }), numLead(c.desqualificados, "desqualificados")]),
        el("div", null, [el("span", { text: "Custo por lead" }), el("b", { text: reais(c.cpl) })]),
        el("div", null, [el("span", { text: "Custo por qualificado" }), el("b", { text: reais(c.cpl_qualificado) })]),
        el("div", null, [el("span", { text: "Frequência" }), el("b", { text: c.frequencia ? c.frequencia.toFixed(1) : "sem dado" })])
      ]),
      motivos ? el("small", { text: "Motivos de desqualificação: " + motivos }) : null
    ]);
  }

  function propor(s) {
    var a = s.acao;
    var corpo = { socio: E.socio, tipo: a.tipo, campanha_id: a.campanha_id, campanha_nome: a.campanha_nome,
                  valor_atual: a.valor_atual, valor_novo: a.valor_novo, justificativa: s.por_que };
    fazer("/acoes", corpo, "Proposta criada. Um sócio confirma antes de mudar a Meta.");
  }

  function sugestoes(lista) {
    if (!lista.length) return vazio("Nenhuma sugestão agora. Elas aparecem quando há gasto e leads suficientes para comparar.");
    return el("div", null, lista.map(function (s) {
      return el("div", { class: "mkt-card" }, [
        el("strong", { text: s.texto }), el("div", { text: s.campanha }), el("small", { text: s.por_que }),
        s.acao ? el("div", { class: "mkt-acoes" }, [bt("Propor esta mudança", "", function () { propor(s); })]) : null]);
    }));
  }

  function propostas(lista) {
    if (!lista.length) return vazio("Nenhuma proposta pendente.");
    return el("div", null, lista.map(function (a) {
      var mudanca = a.tipo === "pausar" ? "Pausar a campanha"
        : "Verba diária de " + reais(a.valor_atual) + " para " + reais(a.valor_novo);
      var botoes = [];
      if (E.admin) botoes.push(bt("Confirmar na Meta", "", function () {
        if (window.confirm("Confirmar: " + mudanca.toLowerCase() + " em \"" + a.campanha_nome + "\" na conta da Meta?")) {
          fazer("/acoes/" + a.id + "/confirmar", {}, "");
        }
      }));
      botoes.push(bt("Cancelar", "", function () { fazer("/acoes/" + a.id + "/cancelar", {}, "Proposta cancelada."); }));
      return el("div", { class: "mkt-card" }, [
        el("strong", { text: mudanca }), el("div", { text: a.campanha_nome || a.campanha_id }),
        el("small", { text: "Proposta por " + a.proposta_por + ". " + (a.justificativa || "") }),
        el("div", { class: "mkt-acoes" }, botoes)]);
    }));
  }

  function desenhar() {
    var corpo = document.getElementById("mkt-corpo");
    if (!corpo) return;
    corpo.innerHTML = "";
    if (E.aba === "painel") return painel(corpo);
    if (E.aba === "anuncios") return anuncios(corpo);
    if (E.aba === "conteudo") return conteudo(corpo);
    if (E.aba === "tecnicas") return tecnicas(corpo);
    return fila(corpo);
  }

  function painel(corpo) {
    corpo.appendChild(vazio("Carregando o painel..."));
    Promise.all([ESC.api(API + "/painel?socio=" + E.socio + "&dias=" + E.dias),
                 ESC.api(API + "/acoes?socio=" + E.socio + "&status=pendente")]).then(function (r) {
      var p = r[0], pend = r[1], c = p.conta;
      corpo.innerHTML = "";
      var tabela = el("div", { id: "mkt-tabela" }, [el("h2", { text: "Campanhas" })]);
      var irTabela = function () { tabela.scrollIntoView({ behavior: "smooth", block: "start" }); };
      if (p.meta.erro) corpo.appendChild(el("p", { class: "mkt-aviso", text: p.meta.erro }));
      corpo.appendChild(el("div", { class: "mkt-kpis" }, [
        kpi("Investido", reais(c.gasto), irTabela),
        kpi("Leads na Meta", inteiro(c.leads_meta), irTabela),
        kpi("Leads no CRM", inteiro(c.leads_crm), function () { listaLeads("todos", ""); }),
        kpi("Qualificados", inteiro(c.qualificados), function () { listaLeads("qualificados", ""); }),
        kpi("Desqualificados", inteiro(c.desqualificados), function () { listaLeads("desqualificados", ""); }),
        kpi("Custo por lead", reais(c.cpl), irTabela),
        kpi("Custo por qualificado", reais(c.cpl_qualificado), irTabela)]));
      if (!p.campanhas.length) tabela.appendChild(vazio("Nenhuma campanha nem conversa de anúncio no período."));
      p.campanhas.forEach(function (x) { tabela.appendChild(cardCampanha(x)); });
      var fecho = el("div", null, [bt("Ver o fechamento", "", function () { fechamento(fecho); })]);
      corpo.appendChild(sec("Fechamento da semana", [fecho]));
      corpo.appendChild(sec("Sugestões de otimização", [sugestoes(p.sugestoes)]));
      corpo.appendChild(sec("Propostas pendentes (só viram Meta com confirmação)", [propostas(pend)]));
      corpo.appendChild(el("section", { class: "mkt-sec" }, [tabela]));
    }).catch(function (e) {
      corpo.innerHTML = "";
      corpo.appendChild(el("p", { class: "mkt-erro", text: e.message + " Este painel mostra gasto e leads: precisa de acesso ao financeiro." }));
    });
  }

  function listaOu(titulo, itens, semNada) {
    return el("div", null, [el("strong", { text: titulo }),
      itens.length ? el("ul", null, itens.map(function (t) { return el("li", { text: t }); })) : vazio(semNada)]);
  }
  function fechamento(saida) {
    saida.innerHTML = "";
    saida.appendChild(vazio("Montando o fechamento..."));
    ESC.api(API + "/fechamento?socio=" + E.socio).then(function (f) {
      saida.innerHTML = "";
      if (f.aviso) saida.appendChild(el("p", { class: "mkt-aviso", text: f.aviso }));
      saida.appendChild(el("p", { text: "De " + ESC.dataBR(f.periodo.desde) + " a " + ESC.dataBR(f.periodo.ate) + ": " +
        inteiro(f.conta.leads_crm) + " contatos, " + inteiro(f.conta.qualificados) + " qualificados, investimento " +
        reais(f.conta.gasto) + "." }));
      saida.appendChild(listaOu("Repetir", f.repetir, "Ainda não há resultado suficiente para indicar o que repetir."));
      saida.appendChild(listaOu("Cortar", f.cortar, "Nada com gasto e volume suficientes para cortar."));
      saida.appendChild(listaOu("Próximas ações", f.acoes, "Nenhuma ação sugerida."));
    }).catch(function (e) { saida.innerHTML = ""; saida.appendChild(vazio(e.message)); });
  }

  /* ---------------------------------------------------------------- anuncios */
  function pct(v) { return v == null ? "sem dado" : Number(v).toLocaleString("pt-BR") + "%"; }
  function cardAnuncio(a) {
    var par = function (r, v) { return el("div", null, [el("span", { text: r }), el("b", { text: v })]); };
    return el("div", { class: "mkt-card" }, [
      el("strong", { text: a.nome }), a.campanha ? el("div", { text: a.campanha }) : null,
      el("div", { class: "mkt-grade" }, [
        par("Investido", reais(a.gasto)), par("Contatos no CRM", inteiro(a.leads_crm)), par("Qualificados", inteiro(a.qualificados)),
        par("Desqualificados", inteiro(a.desqualificados)), par("Custo por qualificado", reais(a.custo_qualificado)),
        par("Cliques por exibição", pct(a.ctr)), par("Assistem 25%", pct(a.segura_25)), par("Dos que viram 25%, chegam a 75%", pct(a.segura_75))])]);
  }
  function anuncios(corpo) {
    corpo.appendChild(vazio("Carregando os anúncios..."));
    ESC.api(API + "/anuncios?socio=" + E.socio + "&dias=" + E.dias).then(function (r) {
      corpo.innerHTML = "";
      if (r.erro) corpo.appendChild(el("p", { class: "mkt-aviso", text: r.erro }));
      corpo.appendChild(sec("Anúncios de " + nomeSocio(), [
        el("p", { text: "Em ordem de quem trouxe mais pessoas qualificadas, e não de quem teve mais clique." }),
        r.anuncios.length ? el("div", null, r.anuncios.map(cardAnuncio)) : vazio("Nenhum anúncio com dado no período.")]));
    }).catch(function (e) { corpo.innerHTML = ""; corpo.appendChild(vazio(e.message)); });
  }

  /* ---------------------------------------------------------------- tecnicas */
  function tecnicas(corpo) {
    corpo.appendChild(vazio("Carregando..."));
    catalogo().then(function (r) {
      corpo.innerHTML = "";
      corpo.appendChild(sec("Técnicas de conteúdo", r.tecnicas.map(function (t) {
        return el("div", { class: "mkt-card" }, [el("strong", { text: t.nome }), el("div", { text: t.quando }),
          el("p", { text: t.como }),
          el("small", { text: "Funciona em: " + t.formatos.map(function (f) { return FORMATOS_NOME[f].toLowerCase(); }).join(", ") })]);
      })));
      r.areas.forEach(function (a) {
        corpo.appendChild(sec("Matriz de " + a.rotulo, a.linhas.length ? a.linhas.map(function (l) {
          return el("div", { class: "mkt-card" }, [el("strong", { text: l.tema }), el("div", { text: "Dor: " + l.dor }),
            el("div", { text: "Objeção: " + l.objecao }), el("div", { text: "O que guardar: " + l.prova })]);
        }) : [vazio("Área sem matriz.")]));
      });
    }).catch(function (e) { corpo.innerHTML = ""; corpo.appendChild(vazio(e.message)); });
  }

  /* ---------------------------------------------------------------- conteudo */
  function editar(c) {
    var g = ESC.gaveta({ titulo: "Editar peça", sub: c.titulo, largura: 640 });
    var aberto = c.status !== "aprovado" && c.status !== "na_fila";
    var roteiro = el("textarea", { class: "ry-inp", rows: "14", maxlength: "20000" });
    var legenda = el("textarea", { class: "ry-inp", rows: "7", maxlength: "6000" });
    var data = el("input", { class: "ry-inp", type: "date" }), hora = el("input", { class: "ry-inp", type: "time" });
    roteiro.value = c.roteiro; legenda.value = c.legenda; data.value = c.data_prevista; hora.value = c.hora;
    roteiro.readOnly = !aberto;
    g.corpo.appendChild(ESC.campo("Roteiro", roteiro, aberto ? "Mudou o texto, a revisão de publicidade roda de novo."
                                                              : "Roteiro aprovado não muda.", true));
    g.corpo.appendChild(ESC.campo("Legenda", legenda, null, true));
    g.corpo.appendChild(el("div", { class: "mkt-linha" }, [ESC.campo("Data", data), ESC.campo("Horário", hora)]));
    g.corpo.appendChild(el("p", { class: "mkt-vazio", text: "Aprovada e na fila, a peça com data e horário sai sozinha quando a rotina de publicação estiver ligada." }));
    g.corpo.appendChild(bt("Salvar", "", function () {
      var corpo = { legenda: legenda.value, data_prevista: data.value, hora: hora.value };
      if (aberto) corpo.roteiro = roteiro.value;
      ESC.api(API + "/conteudos/" + c.id, { method: "PUT", body: corpo }).then(function () {
        g.fechar(); ESC.aviso("Peça salva."); redesenhar();
      }).catch(erro);
    }));
  }

  /* envia um arquivo por vez, na ordem escolhida: a ordem vira a ordem do carrossel */
  function enviarMidias(c, arquivos) {
    var i = 0;
    ESC.aviso("Enviando...");
    (function proximo() {
      if (i >= arquivos.length) { ESC.aviso("Mídia anexada."); return redesenhar(); }
      var fd = new FormData();
      fd.append("arquivo", arquivos[i++]);
      ESC.api(API + "/conteudos/" + c.id + "/midia", { method: "POST", body: fd }).then(proximo)
        .catch(function (e) { erro(e); redesenhar(); });
    })();
  }
  function anexar(c) {
    var i = el("input", { type: "file", accept: c.formato === "video" ? "video/mp4" : "image/jpeg,image/png" });
    i.multiple = c.formato === "carrossel";
    i.addEventListener("change", function () { if (i.files.length) enviarMidias(c, [].slice.call(i.files)); });
    i.click();
  }
  function miniaturas(c) {
    if (!c.midias.length) return null;
    return el("div", { class: "mkt-midias" }, c.midias.map(function (u, i) {
      return el("a", { href: u, target: "_blank", rel: "noopener", "aria-label": "Abrir mídia " + (i + 1) }, [
        /\.mp4$/.test(u) ? el("video", { src: u, preload: "metadata", muted: true })
                         : el("img", { src: u, loading: "lazy", alt: "Imagem " + (i + 1) + " de " + c.titulo })]);
    }));
  }

  function cardConteudo(c) {
    var st = c.status, botoes = [];
    if (st === "rascunho" || st === "reprovado" || st === "em_revisao") {
      botoes.push(bt("Gerar roteiro", "", function () {
        fazer("/conteudos/" + c.id + "/roteiro", { briefing: c.briefing },
              "Roteiro gerado. Revise a publicidade antes de mandar para aprovação.");
      }));
    }
    if (st !== "aprovado" && st !== "na_fila") {
      botoes.push(bt("Revisar publicidade", "", function () {
        fazer("/conteudos/" + c.id + "/revisar", {}, "Revisão feita. Veja os pontos abaixo.");
      }));
    }
    if ((st === "rascunho" || st === "reprovado") && c.revisao_ok) {
      botoes.push(bt("Mandar para aprovação", "", function () {
        fazer("/conteudos/" + c.id + "/enviar-aprovacao", {}, "Enviado para aprovação de um sócio.");
      }));
    }
    if (st === "em_revisao" && E.admin) {
      botoes.push(bt("Aprovar", "", function () { fazer("/conteudos/" + c.id + "/aprovar", {}, "Conteúdo aprovado."); }));
      botoes.push(bt("Reprovar", "", function () {
        var motivo = window.prompt("Motivo da reprovação (opcional):", "");
        if (motivo !== null) fazer("/conteudos/" + c.id + "/reprovar", { motivo: motivo }, "Conteúdo reprovado.");
      }));
    }
    if (st === "aprovado" && E.admin) {
      botoes.push(bt("Mandar para a fila", "", function () {
        fazer("/conteudos/" + c.id + "/fila", {}, "Entrou na fila de publicação. Nada foi publicado ainda.");
      }));
    }
    if ((st !== "aprovado" && st !== "na_fila") || E.admin) {
        botoes.push(bt("Editar", "", function () { editar(c); }));
        if (c.formato !== "video" && c.roteiro) botoes.push(bt("Gerar artes", "", function () {
          if (c.midias.length && !window.confirm("As imagens atuais desta peça serão substituídas. Continuar?")) return;
          fazer("/conteudos/" + c.id + "/artes", {}, "Artes prontas. Confira cada imagem antes de aprovar.");
        }));
        botoes.push(bt(c.formato === "video" ? "Anexar vídeo" : "Anexar imagem", "", function () { anexar(c); }));
        if (c.midias.length) botoes.push(bt("Remover mídias", "", function () {
          if (window.confirm("Remover as mídias desta peça?")) fazer("/conteudos/" + c.id + "/midias", null, "Mídias removidas.", "DELETE");
        }));
    }
    var pontos = (c.revisao || []).map(function (p) {
      return el("li", null, [el("strong", { text: p.gravidade === "bloqueia" ? "Bloqueia: " : "Atenção: " }),
                             el("span", { text: p.motivo }), p.trecho ? el("small", { text: " \u201C" + p.trecho + "\u201D" }) : null]);
    });
    return el("div", { class: "mkt-card" }, [
      el("strong", { text: c.titulo }),
      el("div", { text: [(c.data_prevista ? ESC.dataBR(c.data_prevista) : "sem data") + (c.hora ? " às " + c.hora : ""),
                         rotuloArea(c.area), FORMATOS_NOME[c.formato], CANAIS_NOME[c.canal],
                         STATUS_CONTEUDO[st] || st].filter(Boolean).join(" · ") }),
      c.briefing && !c.roteiro ? el("div", { class: "mkt-texto", text: c.briefing }) : null,
      c.roteiro ? el("details", null, [el("summary", { text: "Ver roteiro" }), el("div", { class: "mkt-texto", text: c.roteiro })]) : null,
      c.legenda ? el("details", null, [el("summary", { text: "Ver legenda" }), el("div", { class: "mkt-texto", text: c.legenda })]) : null,
      miniaturas(c),
      pontos.length ? el("ul", null, pontos) : null,
      c.decidido_por ? el("small", { text: "Última decisão: " + c.decidido_por }) : null,
      el("div", { class: "mkt-acoes" }, botoes)]);
  }
  var FORMATOS_NOME = {}, CANAIS_NOME = {};
  FORMATOS.forEach(function (f) { FORMATOS_NOME[f[0]] = f[1]; });
  CANAIS.forEach(function (c) { CANAIS_NOME[c[0]] = c[1]; });

  function rotuloArea(k) {
    var a = areas().filter(function (x) { return x[0] === k; })[0];
    return a ? a[1] : "";
  }

  function montarSemana() {
    var hoje = new Date(), seg = new Date(hoje.getFullYear(), hoje.getMonth(), hoje.getDate() + (8 - (hoje.getDay() || 7)));
    var dois = function (n) { return (n < 10 ? "0" : "") + n; };
    var area = ESC.selecao(areas()), canal = ESC.selecao(CANAIS, "instagram");
    var inicio = el("input", { class: "ry-inp", type: "date", value: seg.getFullYear() + "-" + dois(seg.getMonth() + 1) + "-" + dois(seg.getDate()) });
    var quantas = ESC.selecao([1, 2, 3, 4, 5, 6, 7].map(function (n) { return [n, String(n)]; }), "5");
    return sec("Montar a semana", [
      el("p", { text: "Cria os rascunhos com técnica, dor, objeção e prova da área. O roteiro é gerado depois, peça por peça." }),
      el("div", { class: "mkt-linha" }, [ESC.campo("Área", area), ESC.campo("Semana de", inicio),
                                          ESC.campo("Peças", quantas), ESC.campo("Canal", canal)]),
      bt("Montar rascunhos", "", function () {
        if (!inicio.value) return ESC.aviso("Escolha a semana.", "erro");
        fazer("/semana", { socio: E.socio, area: area.value, inicio: inicio.value, quantidade: parseInt(quantas.value, 10),
                           canal: canal.value }, "Semana montada. Gere e revise cada roteiro.");
      })]);
  }

  function conteudo(corpo) {
    corpo.appendChild(montarSemana());
    var area = ESC.selecao(areas(), "", "Sem área definida"), tecnica = ESC.selecao([], "", "Livre");
    catalogo().then(function (r) {
      r.tecnicas.forEach(function (t) { tecnica.appendChild(el("option", { value: t.chave, text: t.nome })); });
    }).catch(erro);
    var titulo = el("input", { class: "ry-inp", type: "text", maxlength: "200", placeholder: "Ex.: Direitos no contrato" });
    var formato = ESC.selecao(FORMATOS, "carrossel");
    var canal = ESC.selecao(CANAIS, "instagram");
    var data = el("input", { class: "ry-inp", type: "date" });
    var briefing = el("textarea", { class: "ry-inp", rows: "3", maxlength: "4000",
                                    placeholder: "Tema e o que a pessoa precisa entender. Sem cliente real e sem preço." });
    corpo.appendChild(sec("Peça avulsa", [
      ESC.campo("Título", titulo, null, true),
      el("div", { class: "mkt-linha" }, [ESC.campo("Formato", formato), ESC.campo("Canal", canal), ESC.campo("Data prevista", data)]),
      el("div", { class: "mkt-linha" }, [ESC.campo("Área", area), ESC.campo("Técnica", tecnica)]),
      ESC.campo("Briefing", briefing, "O roteiro sai daqui. Nada é enviado sem revisão e aprovação.", true),
      bt("Criar rascunho", "", function () {
        if (titulo.value.trim().length < 3) return ESC.aviso("Dê um título com pelo menos 3 letras.", "erro");
        fazer("/conteudos", { socio: E.socio, titulo: titulo.value, formato: formato.value, canal: canal.value,
                              data_prevista: data.value, briefing: briefing.value,
                              area: area.value, tecnica: tecnica.value }, "Rascunho criado.");
      })]));
    corpo.appendChild(el("section", { class: "mkt-sec" }, [el("h2", { text: "Calendário de " + nomeSocio() })]));
    ESC.api(API + "/conteudos?socio=" + E.socio).then(function (lista) {
      if (!lista.length) return corpo.appendChild(vazio("Nenhum conteúdo ainda. Crie um rascunho acima."));
      lista.forEach(function (c) { corpo.appendChild(cardConteudo(c)); });
    }).catch(function (e) { corpo.appendChild(vazio(e.message)); });
  }

  /* ---------------------------------------------------------------- fila e horarios */
  function campoNumero(rotulo) {
    return ESC.campo(rotulo, el("input", { class: "ry-inp", type: "number", min: "0", step: "1" }));
  }

  function registrarMetricas(p, bloco) {
    var hora = el("input", { class: "ry-inp", type: "time" });
    var n = { alcance: campoNumero("Alcance"), curtidas: campoNumero("Curtidas"),
              comentarios: campoNumero("Comentários"), salvamentos: campoNumero("Salvamentos") };
    var valores = function (nome) { return n[nome].querySelector("input").value; };
    bloco.appendChild(el("div", { class: "mkt-linha" }, [ESC.campo("Horário da publicação", hora),
                                                          n.alcance, n.curtidas, n.comentarios, n.salvamentos]));
    bloco.appendChild(bt("Salvar métricas", "", function () {
      var corpo = { horario_publicacao: hora.value };
      ["alcance", "curtidas", "comentarios", "salvamentos"].forEach(function (k) {
        if (valores(k) !== "") corpo[k] = parseInt(valores(k), 10);
      });
      fazer("/fila/" + p.id + "/metricas", corpo, "Métricas salvas.");
    }));
  }

  function itemFila(p) {
    var publicado = p.status === "publicado";
    var bloco = el("div", { class: "mkt-card" }, [
      el("strong", { text: p.titulo }),
      el("div", { text: [CANAIS_NOME[p.canal] || p.canal, STATUS_FILA[p.status] || p.status,
                         p.data_prevista ? ESC.dataBR(p.data_prevista) + (p.hora ? " às " + p.hora : "") : ""].filter(Boolean).join(" · ") }),
      p.mensagem ? el("div", null, [el("small", { text: p.mensagem })]) : null,
      /^https:\/\//.test(p.permalink) ? el("a", { href: p.permalink, target: "_blank", rel: "noopener", text: "Abrir a publicação" }) : null]);
    if (E.admin && !publicado && p.status !== "publicando") {
      bloco.appendChild(el("div", { class: "mkt-acoes" }, [bt("Publicar agora", "", function () {
        if (!window.confirm("Publicar \"" + p.titulo + "\" agora?")) return;
        ESC.api(API + "/fila/" + p.id + "/publicar", { method: "POST", body: {} }).then(function () {
          ESC.aviso("Envio iniciado. O resultado aparece aqui na fila."); redesenhar();
        }).catch(function (e) { ESC.aviso(e.message, "erro"); redesenhar(); });
      })]));
    }
    var caixa = el("div", { hidden: "hidden" });
    registrarMetricas(p, caixa);
    bloco.appendChild(bt("Métricas e horário", "", function () {
      caixa.hidden = !caixa.hidden;
    }));
    bloco.appendChild(caixa);
    return bloco;
  }

  function horariosBloco(canal, saida) {
    saida.innerHTML = "";
    saida.appendChild(vazio("Calculando..."));
    ESC.api(API + "/horarios?socio=" + E.socio + "&canal=" + canal).then(function (h) {
      saida.innerHTML = "";
      saida.appendChild(el("p", { text: h.explicacao }));
      if (h.sem_dado && h.faltam) saida.appendChild(el("small", { text: "Faltam " + h.faltam + " publicações medidas." }));
      h.faixas.forEach(function (f) {
        saida.appendChild(el("div", { class: "mkt-item", text: f.hora + " · " + f.publicacoes + " publicações · engajamento médio " +
                                     Number(f.engajamento_medio).toLocaleString("pt-BR") + "%" }));
      });
    }).catch(function (e) { saida.innerHTML = ""; saida.appendChild(vazio(e.message)); });
  }

  function fila(corpo) {
    var saida = el("div");
    var canal = ESC.selecao(CANAIS, "instagram");
    corpo.appendChild(sec("Melhor horário (dado real, sem chute)", [
      ESC.campo("Canal", canal), bt("Ver horários", "", function () { horariosBloco(canal.value, saida); }), saida]));
    var lista = el("div");
    corpo.appendChild(sec("Fila de publicação", [lista]));
    ESC.api(API + "/fila?socio=" + E.socio).then(function (itens) {
      if (!itens.length) return lista.appendChild(vazio("A fila está vazia. Aprove um conteúdo para enviar."));
      itens.forEach(function (p) { lista.appendChild(itemFila(p)); });
      if (itens.some(function (p) { return p.status === "publicando"; })) {
        setTimeout(function () { if (E.aba === "fila" && document.body.contains(lista)) redesenhar(); }, 20000);
      }
    }).catch(function (e) { lista.appendChild(vazio(e.message)); });
  }

  /* ---------------------------------------------------------------- casca da tela */
  function abas() {
    var nomes = [["painel", "Painel e campanhas"], ["anuncios", "Anúncios"], ["conteudo", "Conteúdo"],
                 ["tecnicas", "Técnicas"], ["fila", "Fila e horários"]];
    return el("div", { class: "mkt-abas" }, nomes.map(function (n) {
      return bt(n[1], "", function () { E.aba = n[0]; montarCasca(); });
    }).map(function (b, i) { b.setAttribute("aria-pressed", String(E.aba === nomes[i][0])); return b; }));
  }

  function montarCasca() {
    var tela = document.getElementById(TELA);
    if (!tela) return;
    tela.innerHTML = "";
    var socio = ESC.selecao(E.socios.map(function (s) { return [s.chave, s.tratamento]; }), E.socio);
    socio.addEventListener("change", function () { E.socio = socio.value; desenhar(); });
    var dias = ESC.selecao([[7, "Últimos 7 dias"], [14, "Últimos 14 dias"], [30, "Últimos 30 dias"]], String(E.dias));
    dias.addEventListener("change", function () { E.dias = parseInt(dias.value, 10); desenhar(); });
    tela.appendChild(el("div", { class: "mkt-topo" }, [
      el("h1", { text: "Marketing por sócio" }),
      el("div", { class: "mkt-linha" }, [ESC.campo("Sócio", socio), ESC.campo("Período", dias)])]));
    tela.appendChild(abas());
    tela.appendChild(el("div", { id: "mkt-corpo" }));
    desenhar();
  }

  function montar(conteudo) {
    estilo();
    var eu = ESC.eu ? ESC.eu() : { admin: false };
    E.admin = !!eu.admin;
    var tela = el("div", { id: TELA, role: "region", "aria-label": "Marketing por sócio" });
    conteudo.classList.add("mkt-dentro");
    conteudo.appendChild(tela);
    tela.appendChild(vazio("Carregando..."));
    ESC.api(API + "/socios").then(function (lista) {
      E.socios = lista;
      if (!lista.some(function (s) { return s.chave === E.socio; }) && lista.length) E.socio = lista[0].chave;
      montarCasca();
    }).catch(function (e) { tela.innerHTML = ""; tela.appendChild(el("p", { class: "mkt-erro", text: e.message })); });
  }

  function fechar() {
    var t = document.getElementById(TELA);
    if (t) t.remove();
    var c = document.querySelector(".content.mkt-dentro");
    if (c) c.classList.remove("mkt-dentro");
  }

  ESC.vigiar(function () {
    var no = location.pathname === ROTA;
    var aberta = !!document.getElementById(TELA);
    var conteudo = document.querySelector(".main .content");
    if (no && conteudo && !aberta) montar(conteudo);
    else if (!no && aberta) fechar();
  });
})();
