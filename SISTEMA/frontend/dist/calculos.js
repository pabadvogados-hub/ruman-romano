/* Cálculos por área (C4): trabalhista, revisional bancária e salário-maternidade.
   - Item no menu lateral (ou #calculos abre direto). Depende de identidade-base.js (window.ESCR).
   - Resultado é estimativa: cada linha abre a memória de cálculo e a base legal (a conferir no texto oficial).
   - Nada é gravado nem enviado. Planilha .xlsx pelo botão. Sem cor fixa, sem emoji. */
(function () {
  "use strict";
  if (window.__escCalculos || !window.ESCR) return;
  window.__escCalculos = true;
  var R = window.ESCR, el = R.el;
  var API = "/api/calculos", HASH = "#calculos";
  var AREAS = [["trabalhista", "Trabalhista"], ["bancario", "Bancário (revisional)"], ["maternidade", "Salário-maternidade"]];
  var MODALIDADES = [
    ["sem_justa_causa", "Dispensa sem justa causa"], ["rescisao_indireta", "Rescisão indireta"],
    ["acordo_484a", "Acordo (art. 484-A da CLT)"], ["pedido_demissao", "Pedido de demissão"],
    ["termino_prazo", "Término de prazo determinado"], ["justa_causa", "Dispensa por justa causa"]
  ];
  var CATEGORIAS = [
    ["empregada", "Empregada (CLT)"], ["trabalhadora_avulsa", "Trabalhadora avulsa"],
    ["empregada_domestica", "Empregada doméstica"], ["contribuinte_individual", "Contribuinte individual ou MEI"],
    ["facultativo", "Segurada facultativa"], ["segurada_especial", "Segurada especial (rural)"]
  ];
  var ROTULOS_TOTAL = {
    verbas: "Verbas", fgts: "FGTS e multa", geral: "Total estimado", beneficio_total: "Total do benefício",
    parte_inss: "Parte do INSS", parte_empresa: "Parte da empresa",
    pago_a_maior_ate_agora: "Pago a maior até agora (valor simples)", diferenca_no_prazo: "Diferença no prazo do contrato",
    saldo_devedor_diferenca: "Diferença no saldo devedor"
  };
  var ESTADO = { area: "trabalhista", landing: false };
  var aberta = null, ultimo = null, tabelasCache = null;

  /* ---------------------------------------------------------------- estilo (uma vez) */
  function estilo() {
    if (document.getElementById("esc-calculos-css")) return;
    var s = el("style", { id: "esc-calculos-css" });
    s.textContent =
      ".ca-abas{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px}" +
      ".ca-abas .ry-btn[aria-pressed='true']{border-color:var(--gold,#c9a227);font-weight:700}" +
      ".ca-form{display:grid;gap:10px}" +
      ".ca-grupo{margin-top:14px;font-size:12px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--esc-rotulo,var(--muted))}" +
      ".ca-linha{display:grid;grid-template-columns:1fr;gap:10px}" +
      ".ca-lista{display:grid;gap:8px}" +
      ".ca-row{display:grid;grid-template-columns:1fr;gap:8px;padding:10px;border:1px solid var(--line,rgba(0,0,0,.12));border-radius:10px}" +
      ".ca-check{display:flex;gap:8px;align-items:center;font-size:13px}" +
      ".ca-acoes{display:flex;flex-wrap:wrap;gap:8px;margin-top:6px}" +
      ".ca-tit{margin:0 0 6px;font-size:16px}" +
      ".ca-aviso{padding:10px 12px;border-radius:10px;border:1px solid var(--line,rgba(0,0,0,.12));font-size:12px;line-height:1.5;color:var(--muted,#6b6b6b);margin:8px 0}" +
      ".ca-aviso.ca-cliente{border-color:var(--esc-vermelho,#b42318);color:inherit}" +
      ".ca-totais{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:10px;margin:10px 0}" +
      ".ca-tile{border:1px solid var(--line,rgba(0,0,0,.12));border-radius:12px;padding:10px 12px;min-width:0}" +
      ".ca-tile b{display:block;font-size:18px;margin-top:4px;overflow-wrap:anywhere}" +
      ".ca-rot{font-size:12px;color:var(--esc-rotulo,var(--muted))}" +
      ".ca-verba{border-bottom:1px solid var(--line,rgba(0,0,0,.1));padding:8px 0}" +
      ".ca-verba summary{cursor:pointer;display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;font-size:14px}" +
      ".ca-verba ul{margin:6px 0 0 18px;padding:0;font-size:12px;line-height:1.5;color:var(--muted,#6b6b6b)}" +
      ".ca-verba .ca-base{font-size:11px}" +
      ".ca-vazio{padding:14px;border-radius:10px;border:1px dashed var(--line,rgba(0,0,0,.2));font-size:13px;color:var(--muted,#6b6b6b);line-height:1.5}" +
      ".ca-pend{font-size:13px;line-height:1.5;padding-left:18px}" +
      ".ca-tab{width:100%;border-collapse:collapse;font-size:12px}" +
      ".ca-tab td{padding:4px 6px;border-bottom:1px solid var(--line,rgba(0,0,0,.1));vertical-align:top}" +
      "@media (min-width:640px){.ca-linha{grid-template-columns:1fr 1fr}.ca-row{grid-template-columns:1fr 1fr 1fr auto}}";
    document.head.appendChild(s);
  }

  /* ---------------------------------------------------------------- campos e leitura */
  function inp(tipo, k, valor, ajuda) {
    var props = { class: "ry-inp", type: tipo, "data-k": k };
    if (valor != null && valor !== "") props.value = String(valor);
    if (tipo === "text" && ajuda) props.placeholder = ajuda;
    if (tipo === "text" && /^(horas|salario|variaveis|valor|parcela|tarifas|remuneracao|ultimo|taxa|fgts|minutos)/.test(k)) props.inputmode = "decimal";
    return el("input", props);
  }
  function sel(k, opcoes, valor) {
    var s = el("select", { class: "ry-inp", "data-k": k });
    opcoes.forEach(function (o) { s.appendChild(el("option", { value: o[0], text: o[1] })); });
    if (valor != null) s.value = String(valor);
    return s;
  }
  function areaDeSelecao(root, k) {
    var c = root.querySelector('[data-k="' + k + '"]');
    if (!c) return "";
    return c.type === "checkbox" ? c.checked : c.value.trim();
  }
  function nulo(x) { return x === "" || x == null ? null : x; }
  function inteiro(x) { var n = parseInt(x, 10); return isNaN(n) ? null : n; }
  function campo(rot, ctl, ajuda, cheio) { return R.campo(rot, ctl, ajuda, cheio); }
  function linha(filhos) { return el("div", { class: "ca-linha" }, filhos); }
  function grupo(t) { return el("div", { class: "ca-grupo", text: t }); }
  function check(k, rot, marcado) {
    var c = el("input", { type: "checkbox", "data-k": k });
    c.checked = !!marcado;
    return el("label", { class: "ca-check" }, [c, el("span", { text: rot })]);
  }
  function botaoTexto(t, fn) {
    return el("button", { type: "button", class: "ry-btn ry-peq", text: t, on: { click: fn } });
  }

  /* ---------------------------------------------------------------- formulário trabalhista */
  function linhaHoras(valor) {
    var r = el("div", { class: "ca-row", "data-linha": "he" }, [
      campo("Competência (MM/AAAA)", inp("text", "comp", valor && valor.comp, "05/2026")),
      campo("Horas", inp("text", "horas", valor && valor.horas, "10")),
      campo("Percentual", sel("pct", [["50", "50%"], ["100", "100%"]], valor && valor.pct)),
      campo("Feriados no mês", inp("number", "fer", valor && valor.fer || "0"))
    ]);
    r.appendChild(botaoTexto("Remover este mês", function () { r.remove(); }));
    return r;
  }
  function linhaNoturno() {
    var r = el("div", { class: "ca-row", "data-linha": "noturno" }, [
      campo("Competência (MM/AAAA)", inp("text", "comp", "", "05/2026")),
      campo("Horas noturnas (reais)", inp("text", "horas", "", "40"))
    ]);
    r.appendChild(botaoTexto("Remover este mês", function () { r.remove(); }));
    return r;
  }
  function formTrabalhista() {
    var f = el("div", { class: "ca-form", "data-area": "trabalhista" });
    f.appendChild(grupo("Contrato e saída"));
    f.appendChild(linha([
      campo("Admissão", inp("date", "admissao")),
      campo("Saída", inp("date", "saida"))
    ]));
    f.appendChild(linha([
      campo("Modalidade de saída", sel("modalidade", MODALIDADES, "sem_justa_causa")),
      campo("Divisor de horas", inp("number", "divisor", "220"), "220 para 44 h semanais")
    ]));
    f.appendChild(grupo("Remuneração"));
    f.appendChild(linha([
      campo("Salário mensal (R$)", inp("text", "salario", "", "2.500,00")),
      campo("Média de variáveis (R$)", inp("text", "variaveis", "", "0,00"), "Comissão ou prêmio habitual, média mensal")
    ]));
    f.appendChild(linha([
      campo("Férias vencidas (períodos)", inp("number", "ferias_vencidas", "0")),
      campo("FGTS já depositado (R$)", inp("text", "fgts_depositado", "", "0,00"), "Extrato da Caixa. Vazio = zero")
    ]));
    var insal = sel("insalubridade", [["0", "Não"], ["10", "10%"], ["20", "20%"], ["40", "40%"]], "0");
    var anoSm = inp("number", "ano_sm", "", "2025");
    var boxInsal = campo("Ano do salário mínimo (insalubridade)", anoSm, "Obrigatório se houver insalubridade");
    boxInsal.hidden = true;
    insal.addEventListener("change", function () { boxInsal.hidden = insal.value === "0"; });
    f.appendChild(linha([campo("Insalubridade", insal), boxInsal]));
    f.appendChild(check("periculosidade", "Periculosidade (30%, inflamáveis, explosivos, eletricidade ou segurança)", false));
    f.appendChild(grupo("Horas extras (uma linha por mês)"));
    var listaHE = el("div", { class: "ca-lista", "data-lista-he": "1" });
    f.appendChild(listaHE);
    f.appendChild(el("div", { class: "ca-acoes" }, [botaoTexto("Adicionar mês de horas extras", function () {
      listaHE.appendChild(linhaHoras());
    })]));
    f.appendChild(grupo("Adicional noturno (uma linha por mês)"));
    var listaNo = el("div", { class: "ca-lista", "data-lista-no": "1" });
    f.appendChild(listaNo);
    f.appendChild(el("div", { class: "ca-acoes" }, [botaoTexto("Adicionar mês com noturno", function () {
      listaNo.appendChild(linhaNoturno());
    })]));
    f.appendChild(grupo("Intervalo intrajornada não concedido"));
    f.appendChild(linha([
      campo("Dias com intervalo suprimido", inp("number", "intra_dias", "0")),
      campo("Minutos suprimidos por dia", inp("text", "intra_min", "", "60"))
    ]));
    return f;
  }
  function payloadTrabalhista(root) {
    var he = [], no = [];
    root.querySelectorAll('[data-linha="he"]').forEach(function (r) {
      var comp = areaDeSelecao(r, "comp"), horas = areaDeSelecao(r, "horas");
      if (comp || horas) he.push({ competencia: comp, horas: horas, percentual: inteiro(areaDeSelecao(r, "pct")) || 50, feriados: inteiro(areaDeSelecao(r, "fer")) || 0 });
    });
    root.querySelectorAll('[data-linha="noturno"]').forEach(function (r) {
      var comp = areaDeSelecao(r, "comp"), horas = areaDeSelecao(r, "horas");
      if (comp || horas) no.push({ competencia: comp, horas: horas });
    });
    var intraDias = inteiro(areaDeSelecao(root, "intra_dias")) || 0;
    var grau = inteiro(areaDeSelecao(root, "insalubridade")) || 0;
    return {
      admissao: areaDeSelecao(root, "admissao"), saida: areaDeSelecao(root, "saida"),
      modalidade: areaDeSelecao(root, "modalidade"), salario: areaDeSelecao(root, "salario"),
      variaveis: nulo(areaDeSelecao(root, "variaveis")), periculosidade: !!areaDeSelecao(root, "periculosidade"),
      insalubridade_grau: grau, ano_sm: grau ? inteiro(areaDeSelecao(root, "ano_sm")) : null,
      ferias_vencidas: inteiro(areaDeSelecao(root, "ferias_vencidas")) || 0,
      divisor: inteiro(areaDeSelecao(root, "divisor")) || 220,
      fgts_depositado: nulo(areaDeSelecao(root, "fgts_depositado")),
      horas_extras: he, noturnas: no,
      intrajornada: intraDias > 0 ? { dias: intraDias, minutos_por_dia: nulo(areaDeSelecao(root, "intra_min")) } : null
    };
  }

  /* ---------------------------------------------------------------- formulário bancário */
  function formBancario() {
    var f = el("div", { class: "ca-form", "data-area": "bancario" });
    f.appendChild(grupo("Contrato"));
    f.appendChild(linha([
      campo("Valor financiado (R$)", inp("text", "valor_financiado", "", "50.000,00")),
      campo("Valor da parcela (R$)", inp("text", "parcela", "", "1.850,00"))
    ]));
    f.appendChild(linha([
      campo("Número de parcelas", inp("number", "prazo", "", "48")),
      campo("Parcelas já pagas", inp("number", "parcelas_pagas", "0"))
    ]));
    f.appendChild(linha([
      campo("Tarifas financiadas (R$)", inp("text", "tarifas", "", "0,00"), "TAC, seguro e outras embutidas"),
      campo("Data da contratação", inp("date", "data_contrato"), "Mês usado para buscar a taxa média")
    ]));
    f.appendChild(grupo("Taxa média do Banco Central"));
    f.appendChild(linha([
      campo("Taxa média (% ao mês)", inp("text", "taxa", "", "2,15"), "Se souber a taxa, informe com a fonte"),
      campo("Código da série SGS", inp("number", "serie", "", "20741"), "Deixe a taxa vazia para o sistema ler a série")
    ]));
    f.appendChild(campo("Fonte da taxa", inp("text", "fonte", "", "BCB/SGS, série e mês"), null, true));
    return f;
  }
  function payloadBancario(root) {
    var serie = inteiro(areaDeSelecao(root, "serie"));
    return {
      valor_financiado: areaDeSelecao(root, "valor_financiado"), parcela: areaDeSelecao(root, "parcela"),
      prazo: inteiro(areaDeSelecao(root, "prazo")), parcelas_pagas: inteiro(areaDeSelecao(root, "parcelas_pagas")) || 0,
      tarifas_financiadas: nulo(areaDeSelecao(root, "tarifas")), data_contrato: nulo(areaDeSelecao(root, "data_contrato")),
      taxa_media_mensal_pct: nulo(areaDeSelecao(root, "taxa")), serie_sgs: serie,
      fonte_taxa: areaDeSelecao(root, "fonte") || ""
    };
  }

  /* ---------------------------------------------------------------- formulário maternidade */
  function formMaternidade() {
    var f = el("div", { class: "ca-form", "data-area": "maternidade" });
    var cat = sel("categoria", CATEGORIAS, "empregada");
    f.appendChild(campo("Categoria da segurada", cat, "A regra e o valor mudam por categoria", true));
    f.appendChild(grupo("Período"));
    f.appendChild(linha([
      campo("Data do parto (prevista ou real)", inp("date", "data_parto")),
      campo("Idade da criança em adoção (anos)", inp("number", "adocao_idade_anos", ""), "Só para adoção ou guarda")
    ]));
    f.appendChild(linha([
      campo("Data da guarda ou adoção", inp("date", "data_inicio"), "Só para adoção"),
      campo("Ano das tabelas (opcional)", inp("number", "ano", "", "2025"), "Vazio = ano do início")
    ]));
    var prorroga = check("prorrogacao", "Empresa cidadã (prorroga para 180 dias)", false);
    prorroga.setAttribute("data-cats", "empregada");
    f.appendChild(prorroga);
    f.appendChild(grupo("Valores"));
    var remu = campo("Remuneração mensal integral (R$)", inp("text", "remuneracao", "", "2.500,00"));
    remu.setAttribute("data-cats", "empregada trabalhadora_avulsa");
    var ultimo = campo("Último salário (R$)", inp("text", "ultimo_salario", "", "1.500,00"));
    ultimo.setAttribute("data-cats", "empregada_domestica");
    var salarios = el("textarea", { class: "ry-inp", "data-k": "salarios", rows: "4",
                                    placeholder: "Um salário por linha, até 12 meses (R$)" });
    var boxSal = campo("Salários de contribuição (até 12)", salarios, "Usados para contribuinte individual, MEI e facultativa");
    boxSal.setAttribute("data-cats", "contribuinte_individual facultativo");
    f.appendChild(remu);
    f.appendChild(ultimo);
    f.appendChild(boxSal);
    cat.addEventListener("change", function () { mostrarPara(f, cat.value); });
    mostrarPara(f, cat.value);
    return f;
  }
  function mostrarPara(root, cat) {
    root.querySelectorAll("[data-cats]").forEach(function (n) {
      n.hidden = n.getAttribute("data-cats").split(" ").indexOf(cat) < 0;
    });
  }
  function payloadMaternidade(root) {
    var salarios = areaDeSelecao(root, "salarios").split(/[\n;]+/).map(function (s) { return s.trim(); }).filter(Boolean);
    return {
      categoria: areaDeSelecao(root, "categoria"), data_parto: nulo(areaDeSelecao(root, "data_parto")),
      data_inicio: nulo(areaDeSelecao(root, "data_inicio")),
      adocao_idade_anos: inteiro(areaDeSelecao(root, "adocao_idade_anos")),
      prorrogacao_empresa_cidada: !!areaDeSelecao(root, "prorrogacao"),
      remuneracao: nulo(areaDeSelecao(root, "remuneracao")), ultimo_salario: nulo(areaDeSelecao(root, "ultimo_salario")),
      salarios_contribuicao: salarios, ano: inteiro(areaDeSelecao(root, "ano"))
    };
  }

  /* ---------------------------------------------------------------- resultado */
  function erroDe(e) { return (e && e.message) || "Não consegui calcular agora."; }
  function dataTxt(v) { return v ? R.dataBR(v) : "-"; }

  function resumoAreaHtml(res, area) {
    var r = res.resumo || {};
    var linhas = [];
    if (area === "trabalhista") {
      linhas = [["Modalidade", r.modalidade], ["Período", dataTxt(r.admissao) + " a " + dataTxt(r.saida)],
                ["Fim projetado (com aviso)", dataTxt(r.data_fim_projetada)], ["Meses de contrato", r.meses_contrato],
                ["Anos completos", r.anos_completos], ["Base de cálculo", r.base && ("R$ " + r.base.replace(".", ","))]];
    } else if (area === "bancario") {
      linhas = [["Taxa contratada (ao mês)", r.taxa_contratada_am_pct + "%"], ["Taxa contratada (ao ano)", r.taxa_contratada_aa_pct + "%"],
                ["Taxa média informada (ao mês)", r.taxa_media_am_pct + "%"], ["Fonte da taxa", r.fonte_taxa || "não informada"],
                ["Parcela do contrato", r.parcela_contrato], ["Parcela revisada", r.parcela_revisada]];
    } else {
      linhas = [["Categoria", r.categoria], ["Período", dataTxt(r.inicio) + " a " + dataTxt(r.fim) + " (" + r.dias + " dias)"],
                ["Pagador", r.pagador], ["Valor mensal", r.valor_mensal && ("R$ " + r.valor_mensal.replace(".", ","))]];
    }
    var tab = el("table", { class: "ca-tab" });
    linhas.forEach(function (l) {
      if (l[1] == null || l[1] === "") return;
      tab.appendChild(el("tr", {}, [el("td", { text: l[0] }), el("td", { text: String(l[1]) })]));
    });
    return tab;
  }

  function mostrarResultado(res, area) {
    var box = document.getElementById("ca-resultado");
    if (!box) return;
    box.innerHTML = "";
    box.appendChild(el("h3", { class: "ca-tit", text: res.titulo }));
    if (res.mensagem_cliente) {
      box.appendChild(el("div", { class: "ca-aviso ca-cliente", text: "Texto para o cliente, sem valor: " + res.mensagem_cliente }));
    }
    box.appendChild(el("div", { class: "ca-aviso", text: res.aviso }));
    var tiles = el("div", { class: "ca-totais" });
    Object.keys(res.totais_formatados || {}).forEach(function (k) {
      tiles.appendChild(el("div", { class: "ca-tile" }, [
        el("span", { class: "ca-rot", text: ROTULOS_TOTAL[k] || k.replace(/_/g, " ") }),
        el("b", { text: res.totais_formatados[k] })
      ]));
    });
    box.appendChild(tiles);
    box.appendChild(resumoAreaHtml(res, area));
    if (area === "maternidade" && res.resumo && res.resumo.parcelas) {
      var pl = el("ul", { class: "ca-pend" });
      res.resumo.parcelas.forEach(function (p) {
        pl.appendChild(el("li", { text: "Parcela " + p.parcela + ": " + p.valor_formatado }));
      });
      box.appendChild(pl);
    }
    box.appendChild(el("div", { class: "ca-grupo", text: "Memória de cálculo" }));
    (res.verbas || []).forEach(function (v) {
      var d = el("details", { class: "ca-verba" });
      d.appendChild(el("summary", {}, [el("span", { text: v.descricao }), el("b", { text: v.valor_formatado })]));
      d.appendChild(el("ul", {}, (v.memoria || []).map(function (m) { return el("li", { text: m }); })));
      if (v.base_legal && v.base_legal.length) {
        d.appendChild(el("ul", { class: "ca-base" }, v.base_legal.map(function (b) { return el("li", { text: "Base: " + b }); })));
      }
      box.appendChild(d);
    });
    box.appendChild(el("div", { class: "ca-grupo", text: "Pendências para conferir" }));
    box.appendChild(el("ul", { class: "ca-pend" }, (res.pendencias || []).map(function (p) { return el("li", { text: p }); })));
    box.appendChild(el("div", { class: "ca-acoes" }, [
      botaoTexto("Baixar planilha (.xlsx)", function (ev) { baixarPlanilha(ev.currentTarget); })
    ]));
  }

  function baixarPlanilha(botao) {
    if (!ultimo) return;
    botao.disabled = true;
    R.fetch(API + "/" + ultimo.area + "?planilha=1", {
      method: "POST",
      headers: { Authorization: "Bearer " + R.token(), "Content-Type": "application/json" },
      body: JSON.stringify(ultimo.corpo)
    }).then(function (r) {
      if (!r.ok) {
        return r.json().catch(function () { return {}; }).then(function (j) {
          var d = j && j.detail;
          if (Array.isArray(d)) d = d.map(function (x) { return x && x.msg; }).join("; ");
          throw new Error(String(d || "Erro " + r.status));
        });
      }
      return r.blob();
    }).then(function (b) {
      var url = URL.createObjectURL(b), a = document.createElement("a");
      a.href = url; a.download = "calculo-" + ultimo.area + ".xlsx";
      document.body.appendChild(a); a.click();
      setTimeout(function () { URL.revokeObjectURL(url); a.remove(); }, 1500);
    }).catch(function (e) {
      R.aviso("Não consegui gerar a planilha. " + erroDe(e), "erro");
    }).then(function () { botao.disabled = false; });
  }

  /* ---------------------------------------------------------------- tela */
  function formDaArea(area) {
    if (area === "bancario") return formBancario();
    if (area === "maternidade") return formMaternidade();
    return formTrabalhista();
  }
  function payloadDaArea(area, root) {
    var p = area === "bancario" ? payloadBancario(root) : area === "maternidade" ? payloadMaternidade(root) : payloadTrabalhista(root);
    p.origem = ESTADO.landing ? "landing" : "interno";
    return p;
  }

  function desenharAba(corpo) {
    ESTADO.area = ESTADO.area || "trabalhista";
    corpo.innerHTML = "";
    var abas = el("div", { class: "ca-abas", role: "group", "aria-label": "Área do cálculo" });
    AREAS.forEach(function (a) {
      var b = botaoTexto(a[1], function () { ESTADO.area = a[0]; desenharAba(corpo); });
      b.setAttribute("aria-pressed", ESTADO.area === a[0] ? "true" : "false");
      abas.appendChild(b);
    });
    corpo.appendChild(abas);
    var form = formDaArea(ESTADO.area);
    corpo.appendChild(form);
    var marcaLanding = el("input", { type: "checkbox", id: "ca-landing" });
    marcaLanding.checked = ESTADO.landing;
    marcaLanding.addEventListener("change", function () { ESTADO.landing = marcaLanding.checked; });
    corpo.appendChild(el("label", { class: "ca-check" }, [
      marcaLanding, el("span", { text: "Dados vindos da landing page (uso interno, sem prometer valor)" })
    ]));
    var botao = R.botao("Calcular", null, "", function () {
      var corpoReq = payloadDaArea(ESTADO.area, form);
      ultimo = { area: ESTADO.area, corpo: corpoReq };
      botao.disabled = true;
      var out = document.getElementById("ca-resultado");
      if (out) { out.innerHTML = ""; out.appendChild(el("div", { class: "ca-vazio", text: "Calculando..." })); }
      R.api(API + "/" + ESTADO.area, { body: corpoReq }).then(function (res) {
        mostrarResultado(res, ESTADO.area);
      }).catch(function (e) {
        if (out) { out.innerHTML = ""; out.appendChild(el("div", { class: "ca-vazio", text: "Não consegui calcular. " + erroDe(e) })); }
      }).then(function () { botao.disabled = false; });
    });
    corpo.appendChild(el("div", { class: "ca-acoes" }, [botao]));
    corpo.appendChild(el("div", { id: "ca-resultado", style: "margin-top:16px" }, [
      el("div", { class: "ca-vazio", text: "Preencha os dados e clique em Calcular. O resultado é uma estimativa para conferir no PJe-Calc." })
    ]));
    corpo.appendChild(tabelasBloco());
  }

  function tabelasBloco() {
    var d = el("details", { class: "ca-verba", style: "margin-top:16px" });
    d.appendChild(el("summary", {}, [el("span", { text: "Tabelas usadas (salário mínimo, teto do INSS, alíquotas)" })]));
    var conteudo = el("div", {}, [el("div", { class: "ca-vazio", text: "Carregando as tabelas..." })]);
    d.appendChild(conteudo);
    d.addEventListener("toggle", function () {
      if (!d.open || tabelasCache) return;
      R.api(API + "/tabelas").then(function (t) {
        tabelasCache = t;
        conteudo.innerHTML = "";
        var tab = el("table", { class: "ca-tab" });
        (t.tabelas || []).forEach(function (x) {
          var nome = x.tabela === "teto_inss" ? "Teto do INSS" : "Salário mínimo";
          var status = x.conferido ? "conferido" : "a conferir no ato oficial";
          tab.appendChild(el("tr", {}, [
            el("td", { text: nome + " " + x.ano }),
            el("td", { text: "R$ " + String(x.valor).replace(".", ",") }),
            el("td", { text: "Vigência " + x.vigencia + " (" + status + ")" })
          ]));
        });
        conteudo.appendChild(tab);
      }).catch(function (e) {
        conteudo.innerHTML = "";
        conteudo.appendChild(el("div", { class: "ca-vazio", text: "Não consegui carregar as tabelas. " + erroDe(e) }));
      });
    });
    return d;
  }

  function abrir() {
    if (aberta) return;
    estilo();
    var g = R.gaveta({ titulo: "Cálculos por área",
                       sub: "Estimativas para conferir no PJe-Calc. Não são valor prometido ao cliente.", largura: 920 });
    aberta = g;
    g.aoFechar = function () { aberta = null; if (location.hash === HASH) history.replaceState(null, "", location.pathname + location.search); };
    desenharAba(g.corpo);
  }

  /* ---------------------------------------------------------------- menu lateral */
  function montarMenu() {
    var bar = document.querySelector(".sidebar");
    if (!bar || !R.token()) return;
    var item = bar.querySelector("[data-esc-calculos]");
    var ancora = bar.querySelector('a.nav-item[href="/chat"]') || bar.querySelector(".nav-sep");
    if (!ancora) return;
    if (!item) {
      item = el("a", { class: "nav-item", href: HASH, "data-esc-calculos": "1", role: "button", title: "Cálculos por área",
                        on: { click: function (ev) { ev.preventDefault(); abrir(); } } });
      item.innerHTML = '<span class="ico">' + R.ico("balanca", 18) + '</span><span class="ry-nav-txt">Cálculos por área</span>';
    }
    if (ancora.nextElementSibling !== item) ancora.insertAdjacentElement("afterend", item);
    var recolhida = bar.classList.contains("collapsed");
    item.querySelector(".ry-nav-txt").hidden = recolhida;
  }

  /* ---------------------------------------------------------------- partida */
  /* o item de menu vem de menu-grupos.js (ESCMenu) */
  window.addEventListener("hashchange", function () { if (location.hash === HASH && R.token()) abrir(); });
  if (location.hash === HASH) setTimeout(function () { if (R.token()) abrir(); }, 700);
  window.ESCCalculos = { abrir: abrir };
})();
