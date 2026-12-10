/* Performance > ETMs > Análise (04/12/2026): a página da planilha de análise de ETM da Engenharia (sugestão de um
   engenheiro da Engenharia, 16/11/2026; Levi, 04/12/2026: "Inclua essa sugestão [...] desenha, sobe").

   A leitura e as contas são do servidor (nexus/performance/etm/analise.py): aqui só se manda o arquivo, ou o texto
   colado, com as escolhas da tela, e se desenha a resposta. O arquivo fica guardado na página e vai de novo a cada troca
   de coluna, de filtro, de ordem da data ou de dia: uma conta só, em Python, e nada fica no servidor entre um pedido e
   outro. Desde a revisão de 04/12/2026 ele é lido do disco UMA vez e guardado comprimido (gzip, CompressionStream): o
   logger de 12 MB subia 12 MB a cada clique; sem o CompressionStream, vai o arquivo como é, lido para a memória do mesmo
   jeito (a troca seguinte não relê o disco). Nenhuma conta que vire número na tela é feita aqui: as porcentagens, os
   somados e a média por dia vêm prontos (`quadro`). Todo texto que vem do arquivo (o nome das colunas, a usina, o motivo
   da linha ilegível) entra pelo textContent.

   A organização (Levi, 05/12/2026: "tão organizado quanto no mockup [...] com tudo no mesmo canto"): a entrada se
   recolhe numa linha depois de analisar; os ajustes ficam numa faixa só; o parecer e os números na frente; o detalhe em
   abas (Por dia, Curva do dia, Buracos, Resumo), uma aberta por vez. O gráfico de uma aba escondida não tem largura: ele
   é desenhado quando a aba abre (e de novo quando a janela muda de tamanho).

   As funções PURAS (o número em pt-BR, a data, os trechos da curva, a linha da entrada, os avisos, os números da frente,
   a aba do teclado) carregam no node sem `document`, para o teste. */
(function (raiz) {
  "use strict";

  /* O POA vem na frente do GHI em tudo o que se lê (10/12/2026, Levi: "pôr sempre na frente do GHI [...] tanto nos
     gráficos quanto na tabela"): a ordem desta lista é a das colunas, das barras, da legenda e dos números. `j` é a
     posição do sensor no ponto da curva que o servidor manda ([segundo, GHI, POA, POARI]), que não muda. */
  var SENS = [{k: "poa", nome: "POA", j: 2}, {k: "ghi", nome: "GHI", j: 1}, {k: "poari", nome: "POARI", j: 3}];
  var SERIES = SENS.concat([{k: "diferenca", nome: "Diferença"}, {k: "razao", nome: "Razão"}]);
  // severidade é cor e palavra juntas (DESIGN.md): a palavra do parecer em cada nível
  var NIVEL = {critico: "Crítico", alerta: "Atenção", info: "Para saber", ok: "Bom"};
  var LIMITE_MB = 24;          // o Nexus aceita 25 MB por pedido (MAX_CONTENT_LENGTH) e abre o comprimido até 25 MB
  var ABAS = ["dias", "curva", "gaps", "resumo"];

  function num(v, casas, max) {
    if (v == null || isNaN(v)) return "—";
    return Number(v).toLocaleString("pt-BR", {minimumFractionDigits: casas, maximumFractionDigits: max == null ? casas : max});
  }
  function diaBR(iso) { return iso ? iso.slice(8, 10) + "/" + iso.slice(5, 7) + "/" + iso.slice(0, 4) : ""; }
  function dataHora(iso) { return iso ? diaBR(iso) + " " + iso.slice(11, 16) : ""; }
  function hhmm(seg) {
    var h = Math.floor(seg / 3600), m = Math.floor(seg % 3600 / 60), s = Math.floor(seg % 60);
    return (h < 10 ? "0" : "") + h + ":" + (m < 10 ? "0" : "") + m + (s ? ":" + (s < 10 ? "0" : "") + s : "");
  }
  /* Os trechos de uma linha da curva: quebra no vazio (o zero, o fora da faixa) e no buraco (duas leituras a mais de
     `quebra` segundos), para a linha não ligar por cima do que faltou. pontos = [[segundo do dia, GHI, POA, POARI]]. */
  function trechos(pontos, j, quebra) {
    var out = [], cur = null, ant = null;
    pontos.forEach(function (p) {
      var v = p[j];
      if (v == null) { cur = null; return; }
      if (!cur || p[0] - ant > quebra) { cur = []; out.push(cur); }
      cur.push([p[0], v]);
      ant = p[0];
    });
    return out;
  }
  /* O eixo de um gráfico: o passo "redondo" (1, 2, 2,5 ou 5 × 10^n) que dá até 4 divisões, e o topo e o fundo no passo
     (1.122 W/m² vai a 1.500 de 500 em 500, não a 2.000; o fundo só desce com valor negativo). */
  function redondo(v) {
    var e = Math.pow(10, Math.floor(Math.log10(v))), passos = [1, 2, 2.5, 5, 10];
    for (var i = 0; i < passos.length; i++) if (passos[i] * e >= v) return passos[i] * e;
    return 10 * e;
  }
  function eixo(mx, mn) {
    mx = mx > 0 ? mx : 0; mn = mn < 0 ? mn : 0;
    var amp = mx - mn;
    if (!(amp > 0)) return {topo: 1, fundo: 0, passo: 0.25};
    var passo = redondo(amp / 4);
    return {topo: passo * Math.ceil(mx / passo - 1e-9) || passo, fundo: -passo * Math.ceil(-mn / passo - 1e-9), passo: passo};
  }
  /* O arquivo que não deu para ler do disco: o que mudou (ou sumiu) depois de escolhido falha com NotReadableError
     (NotFoundError) na leitura; a pessoa lê a frase, não o nome do erro. */
  function motivoDoArquivo(e) {
    var n = e && e.name;
    if (n === "NotReadableError" || n === "NotFoundError") return "O arquivo mudou no disco: escolha de novo.";
    return "Não deu para ler o arquivo: escolha de novo.";
  }

  /* A entrada recolhida numa linha (Levi, 05/12/2026: o arquivo, quantas leituras e de que dia a que dia, e a troca).
     O dia vai curto (DD/MM) e ganha o ano quando a série vira o ano; o "como foi lido" diz o separador e o decimal em
     palavras: o nome da codificação (UTF-8, latin-1) é jargão e não ajuda quem confere. */
  function curtoBR(iso, ano) { return iso.slice(8, 10) + "/" + iso.slice(5, 7) + (ano ? "/" + iso.slice(0, 4) : ""); }
  function linhaDaEntrada(j) {
    var L = j.leitura, a = L.primeira, b = L.ultima, ano = a.slice(0, 4) !== b.slice(0, 4);
    var n = L.linhas === 1 ? "1 leitura" : num(L.linhas, 0) + " leituras";
    var quando = a.slice(0, 10) === b.slice(0, 10) ? " em " + curtoBR(a, false)
      : " de " + curtoBR(a, ano) + " a " + curtoBR(b, ano);
    var como = [L.origem || "",
                L.formato === "longo" ? "formato do SCADA (um sensor por linha)" : "",
                L.separador ? "colunas separadas por " + L.separador : "",
                L.decimal ? "decimal com " + L.decimal : ""].filter(Boolean).join("; ");
    return {nome: j.arquivo || "Texto colado", usina: j.usina || "", texto: n + quando,
            como: como ? como.charAt(0).toUpperCase() + como.slice(1) + "." : ""};
  }

  /* Os avisos curtos que ficam junto da faixa dos ajustes (a data ambígua tem o seu, com a troca): o que pede atenção
     primeiro (a coluna que falta, a linha que não deu para ler, com a lista) e depois o que é só para saber. */
  function avisosDaLeitura(j) {
    var L = j.leitura, out = [];
    j.avisos_colunas.forEach(function (t) { out.push({nivel: "alerta", texto: t}); });
    if (L.ignoradas_total)
      out.push({nivel: "alerta", linhas: L.ignoradas, mais: L.ignoradas_total - L.ignoradas.length,
                texto: L.ignoradas_total > 1 ? num(L.ignoradas_total, 0) + " linhas não deram para ler e ficaram fora."
                                             : "1 linha não deu para ler e ficou fora."});
    // o que a leitura fez e a pessoa precisa saber (09/12/2026: a coluna calculada do acumulado do supervisório)
    (L.notas || []).forEach(function (t) { out.push({nivel: "info", texto: t}); });
    if (L.fora_de_ordem)
      out.push({nivel: "info", texto: "O arquivo não estava em ordem de horário: as leituras foram postas em ordem."});
    if (L.repetidas)
      out.push({nivel: "info", texto: L.repetidas > 1
        ? num(L.repetidas, 0) + " leituras com horário repetido saíram (fica a primeira)."
        : "1 leitura com horário repetido saiu (fica a primeira)."});
    return out;
  }

  /* Os números da frente, na ordem pedida (Levi, 05/12/2026): leituras no filtro, passo, buracos e o maior, congeladas,
     POA abaixo do GHI, fora da faixa física e o kWh/m² médio por dia. Os valores vêm prontos do servidor (j.quadro):
     aqui só se escreve (o teste confere que esta função não faz conta). Logo depois dela, a aba que a tecla escolhe: as
     setas andam em volta, Home e End vão às pontas, outra tecla não muda nada (null). A cor do número (10/12/2026) é a
     do item do parecer que fala dele (o servidor marca o item com "kpi"); sem item, neutro. */
  function kpisDe(j) {
    var R = j.resumo, F = j.filtro, Q = j.quadro, out = [], tom = {};
    (j.parecer || []).forEach(function (p) { if (p.kpi && (p.nivel === "critico" || p.nivel === "alerta")) tom[p.kpi] = p.nivel; });
    function k(rot, v, nota, chave) { out.push({rot: rot, v: v, nota: nota, tom: (chave && tom[chave]) || ""}); }
    k("Leituras no filtro", num(F.visiveis, 0), "de " + num(F.total, 0) + " no arquivo");
    k("Passo", j.passo.texto || "—", "o intervalo mais comum");
    k("Buracos", num(R.gaps, 0), j.maior_gap && R.gaps ? "o maior de " + j.maior_gap.texto : "nenhum no filtro", "buracos");
    var C = Q.congeladas;
    if (C) k("Congeladas", num(C.n, 0), C.n ? "no " + C.nome + (C.texto ? " (" + C.texto + " das leituras)" : "") : "nenhuma", "congeladas");
    if (Q.poa_abaixo) k("POA abaixo do GHI", Q.poa_abaixo.texto, "das " + num(Q.poa_abaixo.total, 0) + " leituras com os dois", "poa");
    var FF = Q.fora_faixa;
    k("Fora da faixa", num(FF.n, 0), FF.n_arquivo !== FF.n
      ? "no filtro; " + num(FF.n_arquivo, 0) + " no arquivo inteiro" : "leituras fora das contas", "fora");
    ["poa", "ghi"].forEach(function (s) {
      var x = Q.somado[s];
      if (!x) return;
      k((s === "ghi" ? "GHI" : "POA") + " por dia", x.dias ? num(x.media, 2) : "—",
        x.dias ? "kWh/m², média de " + x.dias + (x.dias > 1 ? " dias" : " dia") : "sem valor no filtro");
    });
    return out;
  }
  function proximaAba(i, tecla, n) {
    if (tecla === "ArrowRight") return (i + 1) % n;
    if (tecla === "ArrowLeft") return (i + n - 1) % n;
    if (tecla === "Home") return 0;
    if (tecla === "End") return n - 1;
    return null;
  }
  /* O dia vizinho na lista dos dias do filtro (as setas da Curva do dia; 10/12/2026): passo -1 ou +1; null na ponta ou
     com o dia fora da lista. */
  function diaVizinho(dias, dia, passo) {
    var i = (dias || []).indexOf(dia);
    if (i < 0) return null;
    var k = i + passo;
    return k >= 0 && k < dias.length ? dias[k] : null;
  }
  raiz.EtmAnalise = {num: num, diaBR: diaBR, hhmm: hhmm, trechos: trechos, eixo: eixo, motivoDoArquivo: motivoDoArquivo,
                     linhaDaEntrada: linhaDaEntrada, avisosDaLeitura: avisosDaLeitura, kpisDe: kpisDe,
                     proximaAba: proximaAba, diaVizinho: diaVizinho};
  if (typeof document === "undefined" || !document.getElementById("ea-config")) return;

  var cfg = JSON.parse(document.getElementById("ea-config").textContent);
  function $(id) { return document.getElementById(id); }
  function el(tag, cls, txt) { var e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; }
  var NS = "http://www.w3.org/2000/svg";
  function sv(tag, at) { var e = document.createElementNS(NS, tag); for (var k in at) e.setAttribute(k, at[k]); return e; }

  var entrada = null, res = null, pedido = 0, preparo = 0, seq = 0, ultimoEnvio = "", ultimoSemDia = "", aba = "dias";

  function estado(t) {
    $("ea-estado").textContent = t || "";
    // os números que estão na tela são do pedido anterior enquanto a conta nova não volta: a tela diz que está ocupada
    if (t && res) $("ea-res").setAttribute("aria-busy", "true"); else $("ea-res").removeAttribute("aria-busy");
  }
  function erro(t) { $("ea-erro-txt").textContent = t || ""; $("ea-erro").hidden = !t; }

  function lerEntrada() {
    var f = $("ea-arquivo").files[0];
    if (f) {
      if (f.size > LIMITE_MB * 1024 * 1024)
        throw new Error("O arquivo tem " + num(f.size / 1048576, 1) + " MB e o limite é " + LIMITE_MB + " MB: exporte um período menor ou cole só os dias que quer ver.");
      return {arquivo: f};
    }
    var t = $("ea-texto").value;
    if (!t.trim()) throw new Error("Cole o texto da ETM ou escolha o arquivo da estação.");
    return {texto: t};
  }

  /* A entrada guardada para todas as trocas: lida uma vez e comprimida em gzip ({corpo, nome, colado}); sem o
     CompressionStream, o arquivo vai como é (lido para a memória) e o texto colado vai no campo de texto, como antes. */
  function preparar(e) {
    var gz = typeof CompressionStream === "function" && typeof Response === "function" && Blob.prototype.stream;
    if (!gz && !e.arquivo) return Promise.resolve({texto: e.texto});
    // o disco é lido uma vez, pelo arrayBuffer: o erro do arquivo que mudou chega com o nome (NotReadableError); pelo
    // stream com o Response ele vira um "Failed to fetch" sem nome (visto no navegador, 04/12/2026)
    var lido = e.arquivo ? e.arquivo.arrayBuffer() : Promise.resolve(null);
    return lido.then(function (buf) {
      var bruto = buf ? new Blob([buf]) : new Blob([e.texto], {type: "text/plain;charset=utf-8"});
      return gz ? new Response(bruto.stream().pipeThrough(new CompressionStream("gzip"))).blob() : bruto;
    }).then(function (corpo) {
      return {corpo: corpo, nome: e.arquivo ? e.arquivo.name : "texto-colado.txt", colado: !e.arquivo};
    });
  }

  /* As escolhas da tela. Coluna vazia = a proposta da tela (o servidor devolve qual foi). */
  function escolhas() {
    var o = {usina: $("ea-usina").value.trim()};
    if (!res) return o;
    SENS.forEach(function (s) { o[s.k] = $("ea-c-" + s.k).value.trim(); });
    var r = document.querySelector("input[name=ea-ordem]:checked");
    if (r && res.leitura.data.ambigua) o.ordem = r.value;
    o.de = $("ea-de").value; o.ate = $("ea-ate").value;
    o.hora_de = $("ea-hora-de").value; o.hora_ate = $("ea-hora-ate").value;
    o.dia = $("ea-dia").value.trim();
    return o;
  }

  /* `novo` = a 1ª conta de um arquivo: a entrada se recolhe e o detalhe abre na 1ª aba. As trocas seguintes (coluna,
     filtro, dia) deixam a aba onde a pessoa estava. */
  function enviar(o, novo) {
    var chave = JSON.stringify(o);
    if (res && chave === ultimoEnvio) return;
    // só o dia da Curva mudou: o resultado guarda a altura (rodada 3 do QA, 10/12/2026: a página pulava 266 a 376 px). A
    // comparação é com as escolhas da tela depois do último desenho (o 1º pedido manda só a usina, sem as colunas)
    var soDia = !novo && !!res && semDia(o) === ultimoSemDia;
    ultimoEnvio = chave;
    var fd = new FormData();
    if (entrada.corpo) {
      fd.append("arquivo", entrada.corpo, entrada.nome);
      if (entrada.colado) fd.append("colado", "1");
    } else fd.append("texto", entrada.texto);
    Object.keys(o).forEach(function (k) { if (o[k] != null && o[k] !== "") fd.append(k, o[k]); });
    var meu = ++pedido;
    estado(res ? "Recalculando…" : "Lendo o arquivo…");
    carregando(res ? (o.dia ? "Carregando a curva de " + o.dia + "…" : "Recalculando…") : "");
    $("ea-analisar").disabled = true;
    nexusPedir(cfg.processar, {method: "POST", body: fd}).then(function (j) {
      if (meu !== pedido) return;
      carregando("");
      $("ea-analisar").disabled = false;
      estado(""); erro("");
      res = j;
      if (novo) { aba = "dias"; marcarAbas(); }
      desenhar(j, soDia);
      ultimoSemDia = semDia(escolhas());
      if (novo) {
        entradaRecolhida(true);
        // o Analisar (onde o foco estava) acabou de sumir com a entrada e o foco cairia no <body>: quem usa teclado ou
        // leitor de tela continua do parecer, o começo do resultado (revisão de 05/12/2026)
        $("ea-h-parecer").focus();
      }
    }).catch(function (e) {
      if (meu !== pedido) return;
      carregando("");
      $("ea-analisar").disabled = false;
      ultimoEnvio = "";
      estado("");
      erro(e.status === 413 ? "O arquivo passa do limite do Nexus (25 MB): exporte um período menor."
           : (e.message || "Não deu para analisar agora: tente de novo em instantes."));
    });
  }

  /* A barra de carregamento da Curva do dia (10/12/2026, Levi: "quando estiver carregando a curva, tenha alguma barra de
     load"): a mesma da Satélite (.sat-carga, que anda também com o movimento reduzido do Windows), ao lado do dia, com o
     que está buscando e, a partir de 2 s, há quanto tempo. Guarda o lugar (só some da vista): aparecer não empurra o
     gráfico. Texto vazio desliga. */
  var relogio = null;
  function carregando(txt) {
    var c = $("ea-curva-carga"), t = c.querySelector(".sat-carga-texto");
    clearInterval(relogio);
    c.setAttribute("data-ligada", txt ? "sim" : "nao");
    t.textContent = txt;
    if (!txt) return;
    var t0 = Date.now();
    relogio = setInterval(function () {
      var s = Math.round((Date.now() - t0) / 1000);
      t.textContent = txt + (s >= 2 ? " · " + s + " s" : "");
    }, 1000);
  }

  // ── a entrada, e ela recolhida numa linha depois de analisar ──
  function entradaRecolhida(sim) {
    $("ea-form").hidden = sim && !!res;
    $("ea-arq").hidden = !(sim && res);
    $("ea-voltar").hidden = !res;
  }
  $("ea-form").addEventListener("submit", function (ev) {
    ev.preventDefault();
    var bruta;
    try { bruta = lerEntrada(); } catch (e) { erro(e.message); return; }
    var meu = ++preparo;
    erro(""); estado("Preparando o arquivo…"); $("ea-analisar").disabled = true;
    preparar(bruta).then(function (e) {
      if (meu !== preparo) return;
      // o arquivo novo apaga o resultado do anterior: os ajustes e os números de lá não valem para ele
      entrada = e; res = null; ultimoEnvio = "";
      $("ea-res").hidden = true; entradaRecolhida(false);
      ["ea-de", "ea-ate", "ea-hora-de", "ea-hora-ate", "ea-dia"].forEach(function (id) { $(id).value = ""; });
      document.querySelectorAll("input[name=ea-ordem]").forEach(function (r) { r.checked = false; });
      enviar(escolhas(), true);
    }).catch(function (e) {
      if (meu !== preparo) return;
      $("ea-analisar").disabled = false; estado("");
      erro(motivoDoArquivo(e));
    });
  });
  $("ea-arquivo").addEventListener("change", function () { if ($("ea-arquivo").files[0]) $("ea-texto").value = ""; });
  $("ea-texto").addEventListener("input", function () { if ($("ea-texto").value) $("ea-arquivo").value = ""; });
  $("ea-trocar").addEventListener("click", function () { entradaRecolhida(false); $("ea-arquivo").focus(); });
  $("ea-voltar").addEventListener("click", function () { entradaRecolhida(true); $("ea-trocar").focus(); });
  $("ea-limpar").addEventListener("click", function () {
    $("ea-form").reset(); entrada = null; res = null; ultimoEnvio = ""; pedido++; preparo++; carregando("");
    $("ea-analisar").disabled = false;
    $("ea-res").hidden = true; erro(""); estado("");
    entradaRecolhida(false);
  });

  // ── as trocas que refazem a conta (sem subir de novo) ──
  function recalcular() { if (entrada && res) enviar(escolhas()); }
  function semDia(o) { return JSON.stringify(Object.assign({}, o, {dia: ""})); }
  function opcoesDe(campo) {
    var no = $(campo.getAttribute("data-lista"));
    try { return JSON.parse(no ? no.textContent : "[]"); } catch (e) { return []; }
  }
  function ligarCampoDeLista(campo) {
    // a escolha na lista (o lista-sugestoes dispara "input") vale na hora; o texto digitado vale ao sair do campo
    campo.addEventListener("input", function () { if (opcoesDe(campo).indexOf(campo.value) >= 0) recalcular(); });
    campo.addEventListener("change", recalcular);
  }
  SENS.forEach(function (s) { ligarCampoDeLista($("ea-c-" + s.k)); });
  ligarCampoDeLista($("ea-dia"));
  // as setas do dia: o anterior e o seguinte da lista do filtro, sem abrir a lista
  function passoDia(n) {
    var C = res && res.curva, d = C && diaVizinho(C.dias, C.dia, n);
    if (!d) return;
    $("ea-dia").value = diaBR(d);
    recalcular();
  }
  $("ea-dia-ant").addEventListener("click", function () { passoDia(-1); });
  $("ea-dia-prox").addEventListener("click", function () { passoDia(1); });
  // a barra do dia (aba Por dia) abre a curva daquele dia (10/12/2026, Levi: "ao clicar nas barras já direcionar para a
  // curva do dia")
  function irParaCurva(iso) {
    $("ea-dia").value = diaBR(iso);
    mostrarAba("curva");
    recalcular();
  }
  document.querySelectorAll("input[name=ea-ordem]").forEach(function (r) { r.addEventListener("change", recalcular); });
  $("ea-barra").addEventListener("submit", function (ev) { ev.preventDefault(); recalcular(); });
  $("ea-filtro-limpar").addEventListener("click", function () {
    ["ea-de", "ea-ate", "ea-hora-de", "ea-hora-ate"].forEach(function (id) { $(id).value = ""; });
    recalcular();
  });
  $("ea-baixar").addEventListener("click", function () {
    if (!res) return;
    var nome = "analise-etm" + (res.usina ? "-" + res.usina.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^A-Za-z0-9]+/g, "-").replace(/^-|-$/g, "").toLowerCase() : "")
      + (res.filtro.primeira ? "-" + res.filtro.primeira.slice(0, 10) : "") + ".csv";
    var a = el("a");
    a.href = URL.createObjectURL(new Blob(["﻿" + res.csv], {type: "text/csv;charset=utf-8"}));
    a.download = nome;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
  });

  // ── as abas do detalhe (o padrão acessível: tablist, roving tabindex, setas, Home e End) ──
  function marcarAbas() {
    ABAS.forEach(function (k) {
      var t = $("ea-aba-" + k), on = k === aba;
      t.setAttribute("aria-selected", on ? "true" : "false");
      t.tabIndex = on ? 0 : -1;
      $("ea-p-" + k).hidden = !on;
    });
  }
  function mostrarAba(k, foco) {
    // a página não pula ao trocar de aba (10/12/2026, a rodada de QA visual: de Por dia para Buracos a barra subia ~130 px
    // e o clique seguinte caía na aba errada): o resultado não encolhe enquanto se anda pelas abas; volta ao natural a
    // cada análise nova
    var r = $("ea-res");
    r.style.minHeight = Math.max(parseFloat(r.style.minHeight) || 0, r.offsetHeight) + "px";
    aba = k;
    marcarAbas();
    if (foco) $("ea-aba-" + k).focus();
    if (res) graficos(res);
  }
  ABAS.forEach(function (k, i) {
    var t = $("ea-aba-" + k);
    t.addEventListener("click", function () { mostrarAba(k); });
    t.addEventListener("keydown", function (ev) {
      var n = proximaAba(i, ev.key, ABAS.length);
      if (n == null) return;
      ev.preventDefault();
      mostrarAba(ABAS[n], true);
    });
  });

  /* A lista de um campo digitável que muda a cada arquivo: um <script> novo com outro id, porque o lista-sugestoes guarda
     a lista pelo id (o mesmo jeito da gaveta das ETMs, etm.html). */
  function novaLista(prefixo, itens, campos) {
    var id = prefixo + (++seq);
    var s = document.createElement("script");
    s.type = "application/json"; s.id = id; s.textContent = JSON.stringify(itens);
    document.body.appendChild(s);
    campos.forEach(function (c) {
      var velho = c.getAttribute("data-lista");
      c.setAttribute("data-lista", id);
      var n = velho && velho !== id && $(velho);
      if (n && !document.querySelector("[data-lista='" + velho + "']")) n.remove();
    });
  }

  // ── o desenho ──
  function desenhar(j, manterAltura) {
    var R0 = $("ea-res");
    R0.hidden = false;
    if (manterAltura) R0.style.minHeight = Math.max(parseFloat(R0.style.minHeight) || 0, R0.offsetHeight) + "px";
    else R0.style.minHeight = "";
    var L = j.leitura, F = j.filtro, E = linhaDaEntrada(j);
    $("ea-arq-nome").textContent = E.nome;
    $("ea-arq-usina").textContent = E.usina ? " · " + E.usina : "";
    $("ea-arq-leituras").textContent = E.texto;
    $("ea-arq-como").textContent = E.como;

    $("ea-data").hidden = !L.data.ambigua;
    if (L.data.ambigua) {
      $("ea-data-lida").textContent = L.data.ordem === "md" ? "mês/dia" : "dia/mês";
      document.querySelectorAll("input[name=ea-ordem]").forEach(function (r) { r.checked = r.value === L.data.ordem; });
    }
    avisos(j);

    novaLista("ea-cols-", ["sem"].concat(j.colunas), SENS.map(function (s) { return $("ea-c-" + s.k); }));
    SENS.forEach(function (s) { $("ea-c-" + s.k).value = j.escolha[s.k] || "sem"; });
    $("ea-passo").textContent = j.passo.texto || "sem passo (uma leitura só)";

    $("ea-de").min = $("ea-ate").min = L.primeira.slice(0, 10);
    $("ea-de").max = $("ea-ate").max = L.ultima.slice(0, 10);
    $("ea-de").value = F.de; $("ea-ate").value = F.ate; $("ea-hora-de").value = F.hora_de; $("ea-hora-ate").value = F.hora_ate;
    $("ea-conta").textContent = F.visiveis
      ? num(F.visiveis, 0) + " de " + num(F.total, 0) + " leituras no filtro, de " + dataHora(F.primeira) + " a " + dataHora(F.ultima) + "."
      : "Nenhuma das " + num(F.total, 0) + " leituras cai no filtro.";

    var P = $("ea-parecer"); P.innerHTML = "";
    j.parecer.forEach(function (p) {
      var li = el("li", "ea-p ea-p--" + p.nivel);
      li.appendChild(el("span", "gc-status gc-status--" + p.nivel, NIVEL[p.nivel] || p.nivel));
      li.appendChild(el("span", null, p.texto));
      P.appendChild(li);
    });
    kpis(j);

    dias(j);
    curva(j);
    buracos(j);
    resumo(j);
    frequencia(j);
    fora(j);
    graficos(j);
    // depois de tudo escrito: os campos já têm o que o servidor usou (a coluna proposta, o dia da curva), e uma troca
    // que não muda nada não pede a conta de novo
    ultimoEnvio = JSON.stringify(escolhas());
  }

  function avisos(j) {
    var ul = $("ea-avisos"); ul.innerHTML = "";
    avisosDaLeitura(j).forEach(function (a) {
      var li = el("li", "ea-aviso ea-aviso--" + a.nivel), ic = el("i", "ph " + (a.nivel === "info" ? "ph-info" : "ph-warning"));
      ic.setAttribute("aria-hidden", "true");
      li.appendChild(ic);
      if (a.linhas && a.linhas.length) {
        // as linhas que não deram para ler: o aviso diz quantas; a lista (com o número e o motivo) abre no clique
        var d = el("details", "ea-aviso-det"), s = el("summary", null, a.texto + " "), lista = el("ul", "ea-ign");
        s.appendChild(el("span", "ea-ver", "Ver quais"));
        a.linhas.forEach(function (x) { lista.appendChild(el("li", null, "Linha " + x.linha + ": " + x.motivo + ".")); });
        if (a.mais > 0) lista.appendChild(el("li", "mudo", "e mais " + num(a.mais, 0) + "."));
        d.appendChild(s); d.appendChild(lista); li.appendChild(d);
      } else li.appendChild(el("p", null, a.texto));
      ul.appendChild(li);
    });
  }

  function kpis(j) {
    var K = $("ea-kpis"); K.innerHTML = "";
    kpisDe(j).forEach(function (k) {
      var d = el("div", "sat-kpi");
      d.appendChild(el("span", "sat-kpi-rot", k.rot));
      d.appendChild(el("b", "sat-kpi-v" + (k.tom ? " sat-kpi-v--" + k.tom : ""), k.v));
      d.appendChild(el("span", "sat-kpi-nota mudo", k.nota));
      K.appendChild(d);
    });
  }

  function tabela(T, cab, linhas) {
    T.innerHTML = "";
    var th = el("thead"), tr = el("tr");
    cab.forEach(function (c, i) {
      // a unidade entre parênteses fica fora da maiúscula do cabeçalho ("KWH/M²" é outra unidade; rodada 2, 10/12/2026)
      var m = /^(.*) (\([^)]*\))$/.exec(c), x = el("th", i ? "sat-n-col" : null, m ? m[1] + " " : c);
      if (m) x.appendChild(el("span", "sat-un", m[2]));
      x.scope = "col"; tr.appendChild(x);
    });
    th.appendChild(tr); T.appendChild(th);
    var tb = el("tbody");
    linhas.forEach(function (l) {
      var r = el("tr");
      l.forEach(function (c, i) {
        var x = el(i ? "td" : "th", i ? "sat-n-col" : null);
        if (!i) x.scope = "row";
        if (c && typeof c === "object") { x.textContent = c.t; if (c.title) x.title = c.title; } else x.textContent = c;
        r.appendChild(x);
      });
      tb.appendChild(r);
    });
    T.appendChild(tb);
  }

  // ── aba Resumo: as contas de cada coluna, quem é maior e o que ficou fora das contas ──
  function resumo(j) {
    var R = j.resumo, S = SERIES.filter(function (s) { return R[s.k]; });
    function v(s, k) {
      var x = R[s.k][k], razao = s.k === "razao";
      if (k === "leituras") return num(x, 0);
      if (k === "contagem_moda") return x == null ? {t: "—", title: "nenhum valor se repete"} : num(x, 0);
      if (k === "congelamentos") return x == null ? "—" : num(x, razao ? 2 : 0, razao ? 2 : 0);
      if (k === "moda" && x == null) return {t: "—", title: "nenhum valor se repete"};
      if (razao) return num(x, 3);
      return k === "media" ? num(x, 1) : num(x, 0, 2);
    }
    var linhas = [["Leituras com valor", "leituras"], ["Média", "media"], ["Moda", "moda"], ["Máximo", "maximo"],
                  ["Mínimo", "minimo"], ["Contagem da moda", "contagem_moda"], ["Congelamentos", "congelamentos"]]
      .map(function (l) { return [l[0]].concat(S.map(function (s) { return v(s, l[1]); })); });
    tabela($("ea-resumo"), [""].concat(S.map(function (s) { return s.nome + (s.k === "razao" ? "" : " (W/m²)"); })), linhas);
    $("ea-resumo-nota").textContent = R.diferenca
      ? "Congelamentos da Diferença = os do POA menos os do GHI; da Razão = os do POA ÷ os do GHI." : "";
  }

  var SENTIDO = {POA: "POA maior que o GHI (o esperado)", GHI: "POA menor que o GHI", IGUAL: "os dois iguais",
                 NEGATIVO: "um dos dois negativo"};
  function frequencia(j) {
    var F = j.frequencia;
    $("ea-freq-sec").hidden = !F;
    if (!F) return;
    tabela($("ea-freq"), ["Maior", "Leituras", "Relativa"], ["POA", "GHI", "IGUAL", "NEGATIVO"].map(function (k) {
      return [k + " · " + SENTIDO[k], num(F[k].n, 0), F[k].texto || "—"];
    }).concat([["Total com os dois", num(F.total, 0), F.total ? "100%" : "—"]]));
  }

  function fora(j) {
    tabela($("ea-fora"), ["Coluna", "Fora da faixa", "Primeiro", "Último", "Não é número"],
           sensDe(j).map(function (s) {
             var f = j.fora_faixa[s.k];
             return [s.nome, num(f.n, 0), f.primeiro ? dataHora(f.primeiro) : "—", f.ultimo ? dataHora(f.ultimo) : "—", num(j.nao_numericos[s.k], 0)];
           }));
  }

  // ── aba Buracos ──
  function buracos(j) {
    var n = j.gaps_total, T = $("ea-gaps");
    $("ea-gaps-total").textContent = num(n, 0);
    if (!j.passo.segundos) {
      $("ea-gaps-nota").textContent = "Só uma leitura: sem passo para conferir os buracos.";
      T.innerHTML = "";
      return;
    }
    if (!n) {
      $("ea-gaps-nota").textContent = "Nenhum buraco no filtro: cada leitura a " + j.passo.texto + " da seguinte.";
      T.innerHTML = "";
      return;
    }
    // a noite: o arquivo sem as leituras da noite conta o salto como buraco (a regra fiel da planilha); quem lê a lista
    // precisa saber que o filtro de horas tira
    $("ea-gaps-nota").textContent = (n > 1 ? num(n, 0) + " buracos no filtro, o maior de " : "1 buraco no filtro, de ")
      + j.maior_gap.texto + ". Buraco é a leitura seguinte a mais de um passo (" + j.passo.texto + "). Arquivo sem as "
      + "leituras da noite conta o salto da noite como buraco: o filtro de horas (por exemplo, 06:00 a 18:00) tira.";
    tabela(T, ["De", "Até", "Tamanho"], j.gaps.map(function (g) { return [dataHora(g.de) + g.de.slice(16, 19), dataHora(g.ate) + g.ate.slice(16, 19), g.texto]; }));
    if (n > j.gaps.length) {
      var tr = el("tr"), td = el("td", "mudo", "Mostrando os " + num(j.gaps.length, 0) + " primeiros de " + num(n, 0) + "; o arquivo baixado traz todos.");
      td.colSpan = 3; tr.appendChild(td); T.querySelector("tbody").appendChild(tr);
    }
  }

  function legenda(ul, sens, tipo) {
    ul.innerHTML = "";
    sens.forEach(function (s) {
      var li = el("li"), a = sv("svg", {width: 22, height: 10, "aria-hidden": "true"});
      a.appendChild(tipo === "barra" ? sv("rect", {x: 4, y: 1, width: 14, height: 8, "class": "ea-b-" + s.k})
                                     : sv("line", {x1: 1, y1: 5, x2: 21, y2: 5, "class": "sat-s ea-s-" + s.k}));
      li.appendChild(a); li.appendChild(document.createTextNode(s.nome)); ul.appendChild(li);
    });
  }
  function sensDe(j) { return SENS.filter(function (s) { return j.escolha[s.k]; }); }

  /* as linhas da grade de passo em passo, com o rótulo à esquerda; a do zero mais forte */
  function grade(g, E, py, m, W, casas) {
    for (var v = E.fundo, k = 0; v <= E.topo + E.passo / 1000 && k < 12; v = E.fundo + E.passo * (++k)) {
      var vv = Math.abs(v) < E.passo / 1000 ? 0 : v;
      g.appendChild(sv("line", {x1: m.e, x2: W - m.d, y1: py(vv), y2: py(vv), "class": vv === 0 ? "sat-eixo" : "sat-grade"}));
      var t = sv("text", {x: m.e - 8, y: py(vv) + 4, "class": "sat-rot", "text-anchor": "end"}); t.textContent = num(vv, 0, casas); g.appendChild(t);
    }
  }

  /* o gráfico só da aba aberta: o da escondida não tem largura e sairia com 320 px */
  function graficos(j) {
    if (aba === "dias") diasGraf(j);
    else if (aba === "curva") curvaGraf(j);
  }

  // ── aba Por dia: o gráfico de barras e a tabela dos acumulados ──
  function dias(j) {
    var D = j.dias, S = sensDe(j);
    $("ea-dias-n").textContent = num(D.length, 0);
    tabela($("ea-dias"), ["Dia"].concat(S.map(function (s) { return s.nome + " (kWh/m²)"; })).concat(["Leituras"]),
           D.map(function (d) { return [diaBR(d.dia)].concat(S.map(function (s) { return num(d[s.k], 3); })).concat([num(d.leituras, 0)]); }));
    legenda($("ea-dias-legenda"), S, "barra");
  }
  function diasGraf(j) {
    var D = j.dias, S = sensDe(j), area = $("ea-dias-graf");
    area.innerHTML = "";
    if (!D.length || !S.length) { area.appendChild(el("p", "mudo", "Sem dia no filtro.")); return; }
    var W = Math.max(320, area.clientWidth), H = 240, m = {e: 44, d: 12, t: 12, b: 28};
    var mx = 0, mn = 0;
    D.forEach(function (d) { S.forEach(function (s) { if (d[s.k] != null) { mx = Math.max(mx, d[s.k]); mn = Math.min(mn, d[s.k]); } }); });
    var E = eixo(mx, mn), topo = E.topo, fundo = E.fundo;
    var py = function (v) { return m.t + (topo - v) / (topo - fundo) * (H - m.t - m.b); };
    var larg = W - m.e - m.d, grupo = larg / D.length, barra = Math.max(1, Math.min(18, grupo * 0.8 / S.length));
    var g = sv("svg", {width: W, height: H, viewBox: "0 0 " + W + " " + H, role: "img",
                       "aria-label": "Irradiação somada por dia, em kWh/m². A tabela abaixo tem os valores."});
    grade(g, E, py, m, W, 2);
    var cada = Math.max(1, Math.ceil(D.length / Math.max(2, Math.floor(larg / 52))));
    D.forEach(function (d, i) {
      var x0 = m.e + i * grupo + (grupo - barra * S.length) / 2;
      var gd = sv("g", {"class": "ea-dia-g"}), fundo = sv("rect", {x: m.e + i * grupo, y: m.t, width: grupo, height: H - m.t - m.b, "class": "ea-dia-fundo"});
      var tf = sv("title", {}); tf.textContent = diaBR(d.dia) + ": clique para ver a curva do dia"; fundo.appendChild(tf);
      gd.appendChild(fundo);
      S.forEach(function (s, jj) {
        var val = d[s.k];
        if (val == null) return;
        var y = py(Math.max(val, 0)), h = Math.abs(py(val) - py(0));
        var r = sv("rect", {x: x0 + jj * barra, y: y, width: Math.max(1, barra - 1), height: Math.max(1, h), "class": "ea-b-" + s.k});
        var tt = sv("title", {}); tt.textContent = diaBR(d.dia) + " · " + s.nome + ": " + num(val, 3) + " kWh/m² (clique para ver a curva do dia)"; r.appendChild(tt);
        gd.appendChild(r);
      });
      gd.addEventListener("click", function () { irParaCurva(d.dia); });
      g.appendChild(gd);
      if (i % cada === 0) {
        var t = sv("text", {x: m.e + i * grupo + grupo / 2, y: H - 8, "class": "sat-rot", "text-anchor": "middle"});
        t.textContent = d.dia.slice(8, 10) + "/" + d.dia.slice(5, 7); g.appendChild(t);
      }
    });
    area.appendChild(g);
  }

  // ── aba Curva do dia ──
  function curva(j) {
    var C = j.curva;
    novaLista("ea-dias-", C.dias.map(diaBR), [$("ea-dia")]);
    $("ea-dia").value = diaBR(C.dia);
    var i = C.dias.indexOf(C.dia);
    $("ea-dia-ant").disabled = i <= 0;
    $("ea-dia-prox").disabled = i < 0 || i >= C.dias.length - 1;
    $("ea-dia-n").textContent = C.dias.length > 1 && i >= 0 ? (i + 1) + "º de " + C.dias.length + " dias no filtro" : "";
    $("ea-curva-tit").textContent = C.dia ? "Irradiação em " + diaBR(C.dia) : "Irradiação";
    var notas = [];
    if (C.por_problema) notas.push("Abriu no 1º dia com problema: o trecho sem leitura fica hachurado e a leitura fora da faixa física aparece marcada em cima ou embaixo, com o valor lido.");
    if (C.a_cada > 1) notas.push("O dia tem muitas leituras: o gráfico mostra 1 a cada " + C.a_cada + ".");
    $("ea-curva-nota").textContent = notas.join(" ");
    legenda($("ea-curva-legenda"), sensDe(j), "linha");
  }
  function curvaGraf(j) {
    var C = j.curva, S = sensDe(j), area = $("ea-curva-graf"), dica = $("ea-curva-dica");
    area.innerHTML = ""; dica.hidden = true;
    var P = C.pontos;
    if (!P.length || !S.length) { area.appendChild(el("p", "mudo", "Sem leitura neste dia.")); return; }
    var W = Math.max(320, area.clientWidth), H = 260, m = {e: 48, d: 14, t: 12, b: 28};
    // o dia inteiro, de 00h a 24h, com ou sem leitura (10/12/2026, Levi: "eu quero ele com um espaço para 24 horas [...]
    // onde estiver dado, vai ter linha. Onde não estiver, não vai ter linha [...] para entender onde é que tá esses furos
    // de dados"); antes o eixo ia só da 1ª à última leitura
    var x0 = 0, x1 = 86400;
    var mx = 0, mn = 0;
    P.forEach(function (p) { for (var i = 1; i <= 3; i++) if (p[i] != null) { mx = Math.max(mx, p[i]); mn = Math.min(mn, p[i]); } });
    var E = eixo(mx, mn), topo = E.topo, fundo = E.fundo, larg = W - m.e - m.d;
    var px = function (x) { return m.e + (x - x0) / (x1 - x0) * larg; };
    var py = function (v) { return m.t + (topo - v) / (topo - fundo) * (H - m.t - m.b); };
    var g = sv("svg", {width: W, height: H, viewBox: "0 0 " + W + " " + H, role: "img",
                       "aria-label": "Irradiação de " + diaBR(C.dia) + ", em W/m², de " + S.map(function (s) { return s.nome; }).join(", ") + "."});
    grade(g, E, py, m, W, 0);
    // o que o parecer acusa, no gráfico (10/12/2026, a rodada de QA visual): o buraco hachurado e a leitura fora da faixa
    // física marcada na borda, com o valor lido (ela não entra na linha, que é só o que vale)
    var B = (C.buracos || []).filter(function (b) { return b[1] > b[0]; });
    if (B.length) {
      var defs = sv("defs", {}), pat = sv("pattern", {id: "ea-hachura", width: 6, height: 6, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)"});
      pat.appendChild(sv("line", {x1: 0, y1: 0, x2: 0, y2: 6, "class": "ea-hachura-l"}));
      defs.appendChild(pat); g.appendChild(defs);
      B.forEach(function (b) {
        var xa = px(Math.max(b[0], x0)), xb = px(Math.min(b[1], x1));
        g.appendChild(sv("rect", {x: xa, y: m.t, width: Math.max(2, xb - xa), height: H - m.t - m.b, fill: "url(#ea-hachura)", "class": "ea-buraco"}));
        if (xb - xa > 64) { var tb = sv("text", {x: (xa + xb) / 2, y: m.t + 14, "class": "sat-rot ea-buraco-rot", "text-anchor": "middle"}); tb.textContent = "sem leitura"; g.appendChild(tb); }
      });
    }
    (C.fora || []).forEach(function (f) {
      if (f[0] < x0 || f[0] > x1 || f[2] == null) return;
      var emCima = f[2] > topo, y = emCima ? m.t + 5 : H - m.b - 5, x = px(f[0]);
      g.appendChild(sv("circle", {cx: x, cy: y, r: 4, "class": "ea-fora"}));
      var tf = sv("text", {x: x + 8, y: y + 4, "class": "sat-rot ea-fora-rot"});
      tf.textContent = num(f[2], 0) + " W/m² às " + hhmm(f[0]).slice(0, 5); g.appendChild(tf);
    });
    var horas = (x1 - x0) / 3600, passoH = Math.max(1, Math.ceil(horas / Math.max(2, Math.floor(larg / 56))));
    while (24 % passoH) passoH++;            // 1, 2, 3, 4, 6, 8, 12 h: o 24h fecha o eixo
    for (var h = x0; h <= x1; h += passoH * 3600) {
      var tx = sv("text", {x: px(h), y: H - 8, "class": "sat-rot", "text-anchor": h === x0 ? "start" : h === x1 ? "end" : "middle"});
      tx.textContent = (h < 36000 ? "0" : "") + h / 3600 + "h"; g.appendChild(tx);
    }
    var quebra = 1.5 * (j.passo.segundos || 60) * (C.a_cada || 1);
    S.forEach(function (s) {
      trechos(P, s.j, quebra).forEach(function (tr) {
        if (tr.length === 1) { g.appendChild(sv("circle", {cx: px(tr[0][0]), cy: py(tr[0][1]), r: 2.5, "class": "ea-ponto ea-pt-" + s.k})); return; }
        g.appendChild(sv("path", {d: tr.map(function (q, i) { return (i ? "L" : "M") + px(q[0]).toFixed(1) + " " + py(q[1]).toFixed(1); }).join(" "),
                                  "class": "sat-s ea-s-" + s.k}));
      });
    });
    // o passar do mouse: a leitura mais perto e os três valores; longe de toda leitura (o furo, a noite sem dado), a hora
    // e "sem leitura"
    var guia = sv("line", {y1: m.t, y2: H - m.b, "class": "sat-guia", visibility: "hidden"}); g.appendChild(guia);
    var alvo = sv("rect", {x: m.e, y: 0, width: larg, height: H, fill: "transparent"}); g.appendChild(alvo);
    alvo.addEventListener("mousemove", function (ev) {
      var r = g.getBoundingClientRect(), x = x0 + (ev.clientX - r.left - m.e) / larg * (x1 - x0), i = 0, d = Infinity;
      x = Math.max(x0, Math.min(x1 - 1, x));
      P.forEach(function (p, k) { var dd = Math.abs(p[0] - x); if (dd < d) { d = dd; i = k; } });
      var p = P[i], perto = d <= quebra, t = perto ? p[0] : x;
      guia.setAttribute("x1", px(t)); guia.setAttribute("x2", px(t)); guia.setAttribute("visibility", "visible");
      dica.innerHTML = "";
      dica.appendChild(el("b", null, perto ? hhmm(t) : hhmm(Math.floor(t / 60) * 60)));
      if (perto) S.forEach(function (s) { dica.appendChild(el("span", "sat-dica-lin", s.nome + ": " + (p[s.j] == null ? "vazio" : num(p[s.j], 1) + " W/m²"))); });
      else dica.appendChild(el("span", "sat-dica-lin mudo", "sem leitura"));
      dica.hidden = false;
      var dx = px(t) + 14;
      dica.style.left = Math.max(0, dx + 190 > W ? px(t) - 14 - 190 : dx) + "px";
    });
    alvo.addEventListener("mouseleave", function () { guia.setAttribute("visibility", "hidden"); dica.hidden = true; });
    area.appendChild(g);
  }

  var tam = null;
  window.addEventListener("resize", function () {
    clearTimeout(tam);
    tam = setTimeout(function () { if (res) graficos(res); }, 200);
  });
})(typeof window !== "undefined" ? window : globalThis);
