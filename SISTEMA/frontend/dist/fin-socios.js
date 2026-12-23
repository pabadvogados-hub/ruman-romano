/* Financeiro por sócio (ESCOPO D4): dois Asaas, régua com aprovação, rascunhos de cobrança e não cobrar.
   Item "Financeiro dos sócios" no menu lateral (#fin-socios). Só os dois sócios: o servidor recusa os demais.
   Aprovar um aviso NÃO envia nada: o envio ao cliente depende do canal de WhatsApp, ainda não ligado.
   Depende de identidade-base.js (window.ESCR). Sem emoji. */
(function () {
  "use strict";
  if (window.__escFinSocios || !window.ESCR) return;
  window.__escFinSocios = true;
  var R = window.ESCR, el = R.el;
  var API = "/api/fin-socios", HASH = "#fin-socios";
  var aberta = null, corpo = null, sessao = null;

  var ETAPA = { antes: "Lembrete", no_dia: "Vence hoje", atraso_1: "1 dia de atraso", atraso_5: "5 dias de atraso", atraso_10: "10 dias de atraso" };
  var STATUS_REGUA = { pendente: "Pendente", aprovado: "Aprovado", recusado: "Recusado", pago_na_hora: "Já pagou", nao_cobrar: "Não cobrar", enviado: "Enviado" };
  var STATUS_RASC = { rascunho: "Rascunho", aprovado: "Aprovado, falta emitir", emitido: "Cobrança criada", recusado: "Recusado" };

  function dinheiro(v) {
    return "R$ " + Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  function msg(e) { return (e && e.message) || "erro desconhecido"; }
  function vazio(txt) { return el("div", { class: "fs-vazio", text: txt }); }
  function titulo(txt) { return el("h3", { class: "fs-tit", text: txt }); }
  function bloco(tit, conteudo) { return el("section", { class: "fs-bloco" }, [titulo(tit), conteudo]); }
  function linha(rot, valor) {
    return el("div", { class: "fs-linha" }, [el("span", { class: "fs-rot", text: rot }), el("b", { text: valor })]);
  }
  function botaoAcao(texto, classe, fn) {
    return el("button", { type: "button", class: "ry-btn fs-btn " + (classe || ""), on: { click: fn } }, [el("span", { text: texto })]);
  }
  function campo(rot, controle) {
    return el("label", { class: "fs-campo" }, [el("span", { text: rot }), controle]);
  }
  function entrada(tipo, valor) {
    var i = el("input", { type: tipo || "text", class: "fs-in" });
    if (valor != null) i.value = valor;
    return i;
  }
  function aviso(txt, erro) { R.aviso(txt, erro ? "erro" : "ok"); }

  function style() {
    if (document.getElementById("esc-fin-socios-css")) return;
    var s = el("style", { id: "esc-fin-socios-css" });
    s.textContent =
      ".fs-corpo{display:flex;flex-direction:column;gap:16px}" +
      ".fs-bloco{border:1px solid var(--esc-borda,#3a3a3a);border-radius:10px;padding:14px;min-width:0}" +
      ".fs-tit{margin:0 0 10px;font-size:15px}" +
      ".fs-grade{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}" +
      ".fs-cartao{border:1px solid var(--esc-borda,#3a3a3a);border-radius:10px;padding:12px;min-width:0}" +
      ".fs-linha{display:flex;justify-content:space-between;gap:8px;padding:4px 0;flex-wrap:wrap}" +
      ".fs-rot{opacity:.8}" +
      ".fs-num{background:none;border:0;padding:0;color:inherit;font:inherit;font-weight:700;cursor:pointer;text-decoration:underline}" +
      ".fs-status{font-size:12px;opacity:.85}" +
      ".fs-lista{display:flex;flex-direction:column;gap:8px}" +
      ".fs-item{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;border-bottom:1px solid var(--esc-borda,#3a3a3a);padding:8px 0;min-width:0}" +
      ".fs-item>div{min-width:0;overflow-wrap:anywhere}" +
      ".fs-acoes{display:flex;gap:6px;flex-wrap:wrap}" +
      ".fs-form{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px;align-items:end}" +
      ".fs-campo{display:flex;flex-direction:column;gap:4px;font-size:13px;min-width:0}" +
      ".fs-in{width:100%;box-sizing:border-box;padding:8px;border-radius:8px;border:1px solid var(--esc-borda,#3a3a3a);background:transparent;color:inherit;font:inherit}" +
      ".fs-vazio{opacity:.75;padding:8px 0;font-size:14px}" +
      ".fs-nota{font-size:12px;opacity:.8;margin:0 0 8px}" +
      "@media (max-width:480px){.fs-item{flex-direction:column}}";
    document.head.appendChild(s);
  }

  /* ------------------------------------------------------------ abrir / carregar */
  function abrir() {
    if (aberta) return;
    style();
    var g = R.gaveta({ titulo: "Financeiro dos sócios",
                       sub: "Uma conta do Asaas por sócio. Só os dois sócios veem esta tela.", largura: 1100 });
    aberta = g;
    g.aoFechar = function () {
      aberta = null;
      if (location.hash === HASH) history.replaceState(null, "", location.pathname + location.search);
    };
    corpo = el("div", { class: "fs-corpo", id: "fs-corpo" });
    g.corpo.appendChild(corpo);
    carregar();
  }

  function carregar() {
    if (!corpo) return;
    corpo.innerHTML = "";
    corpo.appendChild(vazio("Carregando..."));
    R.api(API + "/eu").then(function (d) {
      sessao = d;
      corpo.innerHTML = "";
      corpo.appendChild(bloco("Contas do Asaas", contasDesenho(d.contas)));
      var resumoBox = el("div", { id: "fs-resumo" }, [vazio("Carregando os números...")]);
      corpo.appendChild(bloco("Cobranças por sócio", resumoBox));
      corpo.appendChild(bloco("Avisos da régua de cobrança", el("div", { id: "fs-regua" })));
      corpo.appendChild(bloco("Rascunhos de cobrança", el("div", { id: "fs-rascunhos" })));
      corpo.appendChild(bloco("Não cobrar", el("div", { id: "fs-nao" })));
      resumo();
      regua();
      rascunhos();
      naoCobrar();
    }).catch(function (e) {
      corpo.innerHTML = "";
      corpo.appendChild(vazio(msg(e)));
      corpo.appendChild(botaoAcao("Tentar de novo", "", carregar));
    });
  }

  function contasDesenho(contas) {
    var grade = el("div", { class: "fs-grade" });
    Object.keys(contas || {}).forEach(function (s) {
      var c = contas[s];
      var estado = c.conectado ? "Conectado" : "Não conectado (falta o token desta conta no config/.env)";
      var cartao = el("div", { class: "fs-cartao" }, [
        el("b", { text: c.nome }),
        el("div", { class: "fs-status", text: estado }),
        el("div", { class: "fs-status", text: "Áreas: " + (c.areas || []).map(function (a) { return a.rotulo; }).join(", ") })
      ]);
      grade.appendChild(cartao);
    });
    return grade;
  }

  function nomeDaConta(s) {
    return (sessao && sessao.contas && sessao.contas[s] && sessao.contas[s].nome) || s;
  }

  /* ------------------------------------------------------------ resumo */
  function numero(texto, conta, situacao) {
    return el("button", { type: "button", class: "fs-num", text: texto, on: { click: function () { lista(conta, situacao); } } });
  }

  function resumo() {
    var box = document.getElementById("fs-resumo");
    if (!box) return;
    R.api(API + "/resumo").then(function (d) {
      box.innerHTML = "";
      var grade = el("div", { class: "fs-grade" });
      Object.keys(d.socios || {}).forEach(function (s) {
        var c = d.socios[s];
        var cartao = el("div", { class: "fs-cartao" }, [el("b", { text: nomeDaConta(s) })]);
        if (!c.conectado) {
          cartao.appendChild(el("div", { class: "fs-status", text: "Não conectado. Sem número por enquanto." }));
        } else if (c.erro) {
          cartao.appendChild(el("div", { class: "fs-status", text: c.erro }));
        } else {
          cartao.appendChild(linhaNumero("Vencidas", c.vencidas, s, "vencidas"));
          cartao.appendChild(linhaNumero("A vencer em 7 dias", c.a_vencer_7_dias, s, "a_vencer_7_dias"));
        }
        grade.appendChild(cartao);
      });
      box.appendChild(grade);
      if (d.somado) {
        var soma = el("div", { class: "fs-cartao" }, [el("b", { text: "Somado (contas conectadas)" })]);
        soma.appendChild(linha("Vencidas", quantosValor(d.somado.vencidas)));
        soma.appendChild(linha("A vencer em 7 dias", quantosValor(d.somado.a_vencer_7_dias)));
        box.appendChild(soma);
      } else {
        box.appendChild(vazio("Nenhuma conta conectada: sem totais para mostrar."));
      }
    }).catch(function (e) {
      box.innerHTML = "";
      box.appendChild(vazio("Não consegui carregar os números agora. " + msg(e)));
    });
  }

  function quantosValor(o) { return o.quantidade + " (" + dinheiro(o.valor) + ")"; }

  function linhaNumero(rot, o, conta, situacao) {
    var valor = el("span", {}, [numero(String(o.quantidade), conta, situacao), document.createTextNode(" ( " + dinheiro(o.valor) + ")")]);
    return el("div", { class: "fs-linha" }, [el("span", { class: "fs-rot", text: rot }), valor]);
  }

  function lista(conta, situacao) {
    var g = R.gaveta({ titulo: (situacao === "vencidas" ? "Vencidas" : "A vencer em 7 dias") + " · " + nomeDaConta(conta),
                       sub: "Cobranças da conta deste sócio no Asaas.", largura: 900 });
    var conteudo = el("div", { class: "fs-lista" }, [vazio("Carregando...")]);
    g.corpo.appendChild(conteudo);
    R.api(API + "/lista?situacao=" + encodeURIComponent(situacao) + "&conta=" + encodeURIComponent(conta)).then(function (d) {
      conteudo.innerHTML = "";
      if (!d.itens.length) { conteudo.appendChild(vazio("Nenhuma cobrança nesta situação.")); return; }
      d.itens.forEach(function (it) {
        conteudo.appendChild(el("div", { class: "fs-item" }, [
          el("div", {}, [el("b", { text: dinheiro(it.valor) }), el("div", { class: "fs-status", text: "Vence em " + R.dataBR(it.vencimento) })]),
          el("div", { class: "fs-status", text: "Cliente no Asaas: " + (it.cliente_id || "-") + " · " + (it.status || "") })
        ]));
      });
    }).catch(function (e) { conteudo.innerHTML = ""; conteudo.appendChild(vazio(msg(e))); });
  }

  /* ------------------------------------------------------------ régua */
  function regua() {
    var box = document.getElementById("fs-regua");
    if (!box) return;
    box.innerHTML = "";
    box.appendChild(el("p", { class: "fs-nota", text: "Aprovar confirma o aviso, conferindo antes se a cobrança ainda está em aberto. Nada é enviado ao cliente daqui." }));
    box.appendChild(el("div", { class: "fs-acoes" }, [
      botaoAcao("Montar avisos de hoje", "", function () {
        R.api(API + "/regua/gerar", { method: "POST" }).then(function (d) {
          if (d.conectado === false) return aviso("Esta conta ainda não está conectada.", true);
          if (d.erro) return aviso(d.erro, true);
          aviso(d.novos ? d.novos + " aviso(s) novo(s) para aprovar." : "Nenhum aviso novo hoje.");
          regua();
        }).catch(function (e) { aviso(msg(e), true); });
      })
    ]));
    var lista = el("div", { class: "fs-lista" }, [vazio("Carregando...")]);
    box.appendChild(lista);
    R.api(API + "/regua").then(function (d) {
      lista.innerHTML = "";
      if (!d.itens.length) { lista.appendChild(vazio("Nenhum aviso na régua. Monte os avisos de hoje para começar.")); return; }
      var pendentes = d.itens.filter(function (i) { return i.status === "pendente"; }).map(function (i) { return i.id; });
      if (pendentes.length) {
        lista.appendChild(el("div", { class: "fs-acoes" }, [
          botaoAcao("Aprovar todos pendentes (" + pendentes.length + ")", "", function () { decidirRegua(pendentes, "aprovar"); })
        ]));
      }
      d.itens.forEach(function (it) {
        var acoes = el("div", { class: "fs-acoes" });
        if (it.status === "pendente") {
          acoes.appendChild(botaoAcao("Aprovar", "", function () { decidirRegua([it.id], "aprovar"); }));
          acoes.appendChild(botaoAcao("Recusar", "", function () { decidirRegua([it.id], "recusar"); }));
        }
        lista.appendChild(el("div", { class: "fs-item" }, [
          el("div", {}, [el("b", { text: (it.cliente || "Cliente sem nome") + " · " + dinheiro(it.valor) }),
                         el("div", { class: "fs-status", text: it.etapa_texto + " (vencimento " + R.dataBR(it.vencimento) + ")" })]),
          el("div", {}, [el("div", { class: "fs-status", text: STATUS_REGUA[it.status] || it.status }), acoes])
        ]));
      });
    }).catch(function (e) { lista.innerHTML = ""; lista.appendChild(vazio(msg(e))); });
  }

  function decidirRegua(ids, acao) {
    R.api(API + "/regua/decidir", { method: "POST", body: { ids: ids, acao: acao } }).then(function (d) {
      var partes = [];
      if (d.aprovados) partes.push(d.aprovados + " aprovado(s)");
      if (d.pagos_na_hora) partes.push(d.pagos_na_hora + " já pago(s), saíram da lista");
      if (d.sem_consulta) partes.push(d.sem_consulta + " não conferido(s) no Asaas, seguem pendentes");
      if (d.recusados) partes.push(d.recusados + " recusado(s)");
      aviso(partes.join("; ") || "Nada mudou.", false);
      regua();
    }).catch(function (e) { aviso(msg(e), true); });
  }

  /* ------------------------------------------------------------ rascunhos */
  function rascunhos() {
    var box = document.getElementById("fs-rascunhos");
    if (!box) return;
    box.innerHTML = "";
    box.appendChild(el("p", { class: "fs-nota", text: "Cobrança nasce aqui como rascunho. Só vira cobrança no Asaas depois de aprovada e emitida, na conta da área." }));
    box.appendChild(formRascunho());
    var lista = el("div", { class: "fs-lista" }, [vazio("Carregando...")]);
    box.appendChild(lista);
    R.api(API + "/rascunhos").then(function (d) {
      lista.innerHTML = "";
      if (!d.itens.length) { lista.appendChild(vazio("Nenhum rascunho ainda.")); return; }
      d.itens.forEach(function (r) {
        var acoes = el("div", { class: "fs-acoes" });
        if (r.status === "rascunho") acoes.appendChild(botaoAcao("Aprovar", "", function () { acaoRascunho(r.id, "aprovar"); }));
        if (r.status === "aprovado") acoes.appendChild(botaoAcao("Emitir cobrança", "", function () { acaoRascunho(r.id, "emitir"); }));
        var info = [el("b", { text: (r.cliente || "Sem nome") + " · " + dinheiro(r.valor) }),
                    el("div", { class: "fs-status", text: "Vence em " + R.dataBR(r.vencimento) + " · origem: " + (r.origem === "manual" ? "cadastro manual" : "contrato assinado") })];
        if (r.erro) info.push(el("div", { class: "fs-status", text: "Não emitiu: " + r.erro }));
        lista.appendChild(el("div", { class: "fs-item" }, [
          el("div", {}, info),
          el("div", {}, [el("div", { class: "fs-status", text: STATUS_RASC[r.status] || r.status }), acoes])
        ]));
      });
    }).catch(function (e) { lista.innerHTML = ""; lista.appendChild(vazio(msg(e))); });
  }

  function formRascunho() {
    var area = el("select", { class: "fs-in" });
    var lista = ((sessao && sessao.contas && sessao.contas[sessao.socio] && sessao.contas[sessao.socio].areas) || []);
    lista.forEach(function (a) { area.appendChild(el("option", { value: a.chave, text: a.rotulo })); });
    var nome = entrada("text"), doc = entrada("text"), valor = entrada("number"), venc = entrada("date"), desc = el("textarea", { class: "fs-in", rows: "2" });
    var botao = botaoAcao("Criar rascunho", "", function () {
      if (!lista.length) return aviso("Sua conta não tem áreas.", true);
      var corpoJson = { area: area.value, cliente_nome: nome.value.trim(), cpf_cnpj: doc.value.trim(),
                        valor: parseFloat(valor.value), vencimento: venc.value, descricao: desc.value.trim() };
      if (!corpoJson.cliente_nome || !corpoJson.cpf_cnpj || !(corpoJson.valor > 0) || !corpoJson.vencimento) {
        return aviso("Preencha nome, CPF ou CNPJ, valor e vencimento.", true);
      }
      R.api(API + "/rascunhos", { method: "POST", body: corpoJson }).then(function (d) {
        aviso(d.criado ? "Rascunho criado." : "Esse rascunho já existia.");
        rascunhos();
      }).catch(function (e) { aviso(msg(e), true); });
    });
    return el("div", { class: "fs-form" }, [
      campo("Área", area), campo("Nome do cliente", nome), campo("CPF ou CNPJ", doc),
      campo("Valor (R$)", valor), campo("Vencimento", venc), campo("Descrição", desc), botao
    ]);
  }

  function acaoRascunho(id, acao) {
    R.api(API + "/rascunhos/" + id + "/" + acao, { method: "POST" }).then(function (r) {
      if (r.erro) aviso("Não emitiu: " + r.erro, true);
      else aviso(acao === "aprovar" ? "Rascunho aprovado." : "Cobrança criada na conta da área.");
      rascunhos();
    }).catch(function (e) { aviso(msg(e), true); });
  }

  /* ------------------------------------------------------------ não cobrar */
  function naoCobrar() {
    var box = document.getElementById("fs-nao");
    if (!box) return;
    box.innerHTML = "";
    box.appendChild(el("p", { class: "fs-nota", text: "Clientes que a régua nunca toca. Use o id do cliente no Asaas." }));
    var id = entrada("text"), nome = entrada("text"), motivo = entrada("text");
    box.appendChild(el("div", { class: "fs-form" }, [
      campo("Id do cliente no Asaas", id), campo("Nome", nome), campo("Motivo", motivo),
      botaoAcao("Incluir", "", function () {
        if (!id.value.trim()) return aviso("Informe o id do cliente.", true);
        R.api(API + "/nao-cobrar", { method: "POST", body: { customer_id: id.value.trim(), nome: nome.value.trim(), motivo: motivo.value.trim() } })
          .then(function () { aviso("Incluído na lista de não cobrar."); naoCobrar(); })
          .catch(function (e) { aviso(msg(e), true); });
      })
    ]));
    var lista = el("div", { class: "fs-lista" }, [vazio("Carregando...")]);
    box.appendChild(lista);
    R.api(API + "/nao-cobrar").then(function (d) {
      lista.innerHTML = "";
      if (!d.itens.length) { lista.appendChild(vazio("Ninguém na lista.")); return; }
      d.itens.forEach(function (n) {
        lista.appendChild(el("div", { class: "fs-item" }, [
          el("div", {}, [el("b", { text: n.nome || "Sem nome" }), el("div", { class: "fs-status", text: "Id " + n.customer_id + (n.motivo ? " · " + n.motivo : "") })]),
          el("div", { class: "fs-acoes" }, [botaoAcao("Tirar da lista", "", function () {
            R.api(API + "/nao-cobrar/" + n.id, { method: "DELETE" }).then(function () { naoCobrar(); }).catch(function (e) { aviso(msg(e), true); });
          })])
        ]));
      });
    }).catch(function (e) { lista.innerHTML = ""; lista.appendChild(vazio(msg(e))); });
  }

  /* ------------------------------------------------------------ menu lateral */
  function montarMenu() {
    var bar = document.querySelector(".sidebar");
    if (!bar || !R.token()) return;
    var item = bar.querySelector("[data-esc-fin-socios]");
    var ancora = bar.querySelector('a.nav-item[href="/chat"]') || bar.querySelector(".nav-sep");
    if (!ancora) return;
    if (!item) {
      item = el("a", { class: "nav-item", href: HASH, "data-esc-fin-socios": "1", role: "button", title: "Financeiro dos sócios",
                        on: { click: function (ev) { ev.preventDefault(); abrir(); } } });
      item.innerHTML = '<span class="ico">' + R.ico("balanca", 18) + '</span><span class="ry-nav-txt">Financeiro dos sócios</span>';
    }
    if (ancora.nextElementSibling !== item) ancora.insertAdjacentElement("afterend", item);
    item.querySelector(".ry-nav-txt").hidden = bar.classList.contains("collapsed");
  }

  function iniciar() {
    /* o item de menu vem de menu-grupos.js (ESCMenu) */
    if (location.hash === HASH) abrir();
    window.addEventListener("hashchange", function () { if (location.hash === HASH) abrir(); });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciar);
  else iniciar();
})();
