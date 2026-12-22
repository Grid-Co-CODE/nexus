/* static/cliente-ocorrencias.js — as Ocorrências do cliente (22/12/2026): os filtros na própria página, o gráfico da
   disponibilidade por dia e o link do Excel, que leva o que está filtrado.

   Levi: "eu preferia que mostrasse um gráfico [...] Eu quero mais filtros [...] traz o gráfico da disponibilidade, baseado
   nas ocorrências". As linhas e a disponibilidade de cada usina já vêm na página; aqui se escolhe o que aparece.
   - o filtro da usina vale para a tabela, os números e o gráfico (a média de quem ficou, pesada pela potência); os outros
     filtros são só da tabela: a disponibilidade de um dia não muda porque se olha só um tipo de falha;
   - o gráfico abre por usina, da pior para a melhor, e o clique numa usina mostra os dias dela, com o valor em todos (Levi:
     "AQUI MOSTRE POR USINA, SE A PESSOA CLICA NA USINA AÍ SIM APARECE POR DIA");
   - clicar num dia mostra as ocorrências abertas em algum momento dele; clicar de novo volta.
   A regra dos filtros é a mesma de campo/versao_cliente.filtrar_ocorrencias, que faz o Excel. As listas digitáveis e o
   Aplicar são do static/filtros-os.js (data-fo="local"). */
(function () {
  "use strict";
  var form = document.getElementById("cli-oc-filtros"), tab = document.querySelector(".cli-oc-tb");
  var caixa = document.getElementById("cli-disp"), json = document.getElementById("cli-disp-dados");
  var dados = json ? JSON.parse(json.textContent) : null;
  var linhas = tab ? Array.prototype.slice.call(tab.querySelectorAll("tbody tr")) : [];
  var dia = tab ? tab.getAttribute("data-dia") || "" : "";
  var SEMANA = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];

  function sem(s) { return String(s || "").normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase().trim(); }
  function pct(v) { return v.toFixed(1).replace(".", ",") + "%"; }
  function curto(iso) { return iso.slice(8, 10) + "/" + iso.slice(5, 7); }
  function el(tag, classe, texto) {
    var e = document.createElement(tag);
    if (classe) e.className = classe;
    if (texto !== undefined) e.textContent = texto;
    return e;
  }
  function duracao(m) {           // a duracao() do servidor: minutos e horas, nunca dias
    m = Math.max(0, Math.trunc(m));
    if (m < 60) return m + " min";
    var h = Math.floor(m / 60), r = m % 60;
    return r ? h + " h " + (r < 10 ? "0" : "") + r : h + " h";
  }
  function mediana(v) {
    if (!v.length) return "—";
    v.sort(function (a, b) { return a - b; });
    var meio = Math.floor(v.length / 2);
    return duracao(v.length % 2 ? v[meio] : (v[meio - 1] + v[meio]) / 2);
  }
  function numero(nome, valor) {
    var e = document.querySelector('[data-cli-n="' + nome + '"]');
    if (e) e.textContent = valor;
  }

  // ── o que está escolhido ──
  function escolhido(nome) {
    var s = form && form.querySelector('select[name="' + nome + '"]');
    if (!s) return [];
    return Array.prototype.filter.call(s.options, function (o) { return o.selected && o.value; })
      .map(function (o) { return o.value; });
  }
  var NOMES = form ? Array.prototype.map.call(form.querySelectorAll("select"), function (s) { return s.name; }) : [];
  var busca = form && form.querySelector('input[name="q"]');

  function passa(l, pedido, q) {
    for (var k in pedido) {
      if (!pedido[k].length) continue;
      var tem = (l.getAttribute("data-" + k) || "").split("|");
      if (!pedido[k].some(function (v) { return tem.indexOf(v) >= 0; })) return false;
    }
    if (q && l.getAttribute("data-busca").indexOf(q) < 0) return false;
    return !dia || noDia(l, dia);
  }
  function noDia(l, iso) {
    var ini = l.getAttribute("data-ini"), fim = l.getAttribute("data-fim");
    return !!ini && ini <= iso && (!fim || fim >= iso);
  }

  // no celular a lista abre em partes (static/cliente-celular.js)
  var mais = document.querySelector("[data-cli-mais]");
  var lista = mais && window.CliCelular ? window.CliCelular.partes(mais, function () {
    return linhas.filter(function (l) { return !l.hidden; }); }) : null;

  function aplicar() {
    var pedido = {}, q = busca ? sem(busca.value) : "", n = 0, abertas = 0, tempos = [];
    NOMES.forEach(function (k) { pedido[k] = escolhido(k); });
    linhas.forEach(function (l) {
      var ve = passa(l, pedido, q);
      l.hidden = !ve;
      if (!ve) return;
      n++;
      if (l.getAttribute("data-situacao") === "andamento") abertas++;
      if (l.hasAttribute("data-min")) tempos.push(Number(l.getAttribute("data-min")));
    });
    if (linhas.length) {
      numero("andamento", abertas);
      numero("normalizadas", n - abertas);
      numero("mediana", mediana(tempos));
      var nada = document.getElementById("cli-oc-nada"), chip = document.querySelector("[data-cli-dia]");
      nada.hidden = n > 0;
      nada.textContent = dia ? "Nenhuma ocorrência desta lista passa por " + curto(dia) + "." : "Nenhuma ocorrência com esses filtros.";
      chip.hidden = !dia;
      document.querySelector("[data-cli-sem-dia]").hidden = !!dia;
      if (dia) chip.querySelector(".fo-chip-v").textContent = curto(dia);
    }
    if (lista) lista.aplicar(true);
    desenhar(pedido.usina || []);
    // o endereço e o Excel acompanham
    var u = new URLSearchParams();
    NOMES.forEach(function (k) { pedido[k].forEach(function (v) { u.append(k, v); }); });
    if (busca && busca.value.trim()) u.set("q", busca.value.trim());
    if (dia) u.set("dia", dia);
    var t = u.toString(), x = document.querySelector("[data-cli-xlsx]");
    if (form) history.replaceState(history.state, "", location.pathname + (t ? "?" + t : ""));
    if (x) x.href = x.getAttribute("href").split("?")[0] + "?formato=xlsx" + (t ? "&" + t : "");
  }

  // ── o gráfico: uma barra por usina e, com uma usina só escolhida, os dias dela ──
  var dica = null, sozinha = "", antes = [];
  var titulo = document.getElementById("cli-disp-t"), volta = document.querySelector("[data-cli-disp-volta]");

  function valor(v) { return v >= 99.95 ? "100%" : v < 0.05 ? "0%" : pct(v); }

  function desenhar(ids) {
    if (!caixa || !dados) return;
    if (!ids.length && sozinha) ids = [sozinha];
    var us = dados.usinas.filter(function (u) { return !ids.length || ids.indexOf(String(u.id)) >= 0; });
    var foco = document.activeElement && caixa.contains(document.activeElement) ? document.activeElement.getAttribute("data-dia") : "";
    var porDia = us.length === 1;
    titulo.textContent = porDia ? "Disponibilidade por dia em " + us[0].n : "Disponibilidade por usina";
    volta.hidden = !porDia || dados.usinas.length === 1;
    document.querySelector('[data-cli-nota="usina"]').hidden = porDia;
    document.querySelector('[data-cli-nota="dia"]').hidden = !porDia;
    caixa.textContent = "";
    dica = null;
    if (!us.length) {
      numero("disp", "—");
      caixa.appendChild(el("p", "mudo", "Sem leitura da disponibilidade para essa escolha."));
      return;
    }
    // a média de quem ficou, pesada pela potência
    var tot = us.reduce(function (s, u) { return s + (u.k || 1); }, 0);
    numero("disp", pct(us.reduce(function (s, u) { return s + (u.k || 1) * u.m; }, 0) / tot));
    if (porDia) desenharDias(us[0], foco);
    else desenharUsinas(us);
  }

  // a parte parada ao lado da parte pronta: a barra boa é calma, e o que pede atenção é o vermelho que cresce
  function partes(trilho, v, lado) {
    if (v < 99.95) {
      var fora = el("i", "cli-disp--fora");
      fora.style[lado] = (100 - v) + "%";          // a parada pequena tem 2 pixels no mínimo, no CSS
      trilho.appendChild(fora);
    }
    if (v >= 0.05) trilho.appendChild(el("i", "cli-disp--ok"));
    return trilho;
  }
  // um ponto de parada no Tab; as setas andam pelas barras
  function setas(b) {
    b.addEventListener("keydown", function (e) {
      var passo = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
      if (!passo) return;
      var outro = passo > 0 ? b.nextElementSibling : b.previousElementSibling;
      if (!outro || outro.tagName !== "BUTTON") return;
      e.preventDefault();
      b.tabIndex = -1;
      outro.tabIndex = 0;
      outro.focus();
    });
  }

  // as usinas vêm da pior para a melhor (campo/disponibilidade_cliente.para_o_grafico)
  function desenharUsinas(us) {
    var lista = el("div", "cli-disp-us" + (us.length <= 10 ? " cli-disp-us--poucas" : ""));
    us.forEach(function (u, i) {
      var b = el("button", "cli-disp-u"), nome = el("span", "cli-disp-n", u.n);
      b.type = "button";
      b.tabIndex = i ? -1 : 0;
      b.setAttribute("aria-label", u.n + ": " + valor(u.m) + ". Ver por dia");
      nome.title = u.n;
      b.appendChild(nome);
      b.appendChild(partes(el("span", "cli-disp-h"), u.m, "width"));
      b.appendChild(el("span", "cli-disp-m", valor(u.m)));
      b.addEventListener("click", function () { abrir(String(u.id)); });
      setas(b);
      lista.appendChild(b);
    });
    caixa.appendChild(lista);
  }

  // o clique na usina é o filtro dela: a tabela, os números e o Excel vão junto. Sem a lista na página, só o gráfico muda
  function escolher(ids) {
    var s = form && form.querySelector('select[name="usina"]');
    if (!s) { sozinha = ids.length === 1 ? ids[0] : ""; aplicar(); return; }
    Array.prototype.forEach.call(s.options, function (o) { o.selected = ids.indexOf(o.value) >= 0; });
    s.dispatchEvent(new Event("change", { bubbles: true }));
  }
  function mostrarQuadro() { document.querySelector(".cli-disp").scrollIntoView({ block: "nearest" }); }
  function abrir(id) {
    antes = escolhido("usina");
    escolher([id]);
    volta.focus({ preventScroll: true });
    mostrarQuadro();
  }
  if (volta) volta.addEventListener("click", function () {
    dia = "";
    escolher(antes.length > 1 ? antes : []);
    var b = caixa.querySelector("button");
    if (b) b.focus({ preventScroll: true });
    mostrarQuadro();
  });

  function desenharDias(u, foco) {
    var eixo = el("div", "cli-disp-eixo"), rola = el("div", "cli-disp-rola"), cols = el("div", "cli-disp-cols");
    eixo.setAttribute("aria-hidden", "true");
    ["100%", "50%", "0%"].forEach(function (t) { eixo.appendChild(el("span", "", t)); });
    cols.style.setProperty("--dias", dados.n);
    for (var i = 0; i < dados.n; i++) cols.appendChild(i < u.d.length ? barra(i, u) : vazio(i));
    rola.appendChild(cols);
    caixa.appendChild(eixo);
    caixa.appendChild(rola);
    dica = el("div", "cli-mapa-dica cli-disp-dica");
    dica.hidden = true;
    caixa.appendChild(dica);
    var bs = cols.querySelectorAll("button"), alvo = cols.querySelector('[data-dia="' + (foco || dia) + '"]') || bs[bs.length - 1];
    if (!alvo) return;
    alvo.tabIndex = 0;
    rola.scrollLeft = alvo.offsetLeft + alvo.offsetWidth - rola.clientWidth;      // no celular os dias rolam: abre no último
    if (foco) alvo.focus({ preventScroll: true });
  }
  function rotulo(i) {
    var r = el("span", "cli-disp-r", String(i + 1));
    r.setAttribute("aria-hidden", "true");
    return r;
  }
  function vazio(i) {
    var c = el("span", "cli-disp-d cli-disp-d--vazio");
    c.appendChild(el("span", "cli-disp-t"));
    c.appendChild(rotulo(i));
    return c;
  }
  function barra(i, u) {
    var iso = dados.dias[i], v = u.d[i], b = el("button", "cli-disp-d" + (dia && dia !== iso ? " cli-disp-d--fora" : ""));
    b.type = "button";
    b.tabIndex = -1;
    b.setAttribute("data-dia", iso);
    b.setAttribute("aria-label", curto(iso) + ": " + valor(v));
    b.setAttribute("aria-pressed", dia === iso ? "true" : "false");
    var trilho = partes(el("span", "cli-disp-t"), v, "height");
    trilho.appendChild(el("em", "cli-disp-v", valor(v)));
    b.appendChild(trilho);
    b.appendChild(rotulo(i));
    function mostra() {
      var n = linhas.filter(function (l) {
        return l.getAttribute("data-usina").split("|").indexOf(String(u.id)) >= 0 && noDia(l, iso);
      }).length;
      dica.textContent = "";
      dica.appendChild(el("b", "", SEMANA[new Date(iso + "T12:00:00").getDay()] + ", " + curto(iso) + " · " + valor(v)));
      dica.appendChild(el("span", "", !n ? "nenhuma ocorrência" : n === 1 ? "1 ocorrência" : n + " ocorrências"));
      dica.hidden = false;
      var q = caixa.getBoundingClientRect(), r = b.getBoundingClientRect(), meia = dica.offsetWidth / 2;
      dica.style.left = Math.max(meia, Math.min(q.width - meia, r.left - q.left + r.width / 2)) + "px";
    }
    b.addEventListener("mouseenter", mostra);
    b.addEventListener("focus", mostra);
    b.addEventListener("mouseleave", function () { dica.hidden = true; });
    b.addEventListener("blur", function () { if (dica) dica.hidden = true; });
    b.addEventListener("click", function () {
      if (!linhas.length) return;
      dia = dia === iso ? "" : iso;
      aplicar();
    });
    setas(b);
    return b;
  }

  // ── os ouvintes ──
  if (form) {
    form.addEventListener("change", aplicar);
    form.addEventListener("submit", function (e) { e.preventDefault(); });
    var espera;
    busca.addEventListener("input", function () { clearTimeout(espera); espera = setTimeout(aplicar, 150); });
    document.querySelector("[data-cli-dia] button").addEventListener("click", function () { dia = ""; aplicar(); });
  }
  // a linha inteira abre o card; o número continua sendo o link (static/cliente-os.js o abre na janela)
  linhas.forEach(function (l) {
    l.addEventListener("click", function (e) {
      var a = l.querySelector(".vc-os");
      if (a && !e.target.closest("a") && !String(window.getSelection())) a.click();
    });
  });
  aplicar();
})();
