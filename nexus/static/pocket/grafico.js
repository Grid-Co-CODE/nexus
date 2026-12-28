/* Os gráficos do Nexus Pocket (27/12/2026), feitos para o dedo: a curva do dia (inversor, tracker, ETM), as barras do mês
   (Análise) e a mesa do tracker no ângulo dela. O dedo arrasta de lado para ler a hora; para cima e para baixo, a página
   rola. O valor lido aparece em texto acima do gráfico (`ler`), e não numa caixa que o dedo cobre.
   A primeira parte não toca na página: tests/test_pocket_js_27_12.py a roda no Node. */
(function () {
  "use strict";
  /* os traços do eixo: de 0 (ou do mínimo) ao primeiro número redondo que cabe o máximo, em 3 ou 4 passos iguais */
  function degraus(max, min) {
    var alto = Math.max(max || 0, 0), baixo = Math.min(min || 0, 0), vao = alto - baixo || 1, passo = Math.max(0.1, Math.pow(10, Math.floor(Math.log10(vao / 3)))), t = [], i;
    [1, 2, 2.5, 5, 10].some(function (k) { if (vao / (passo * k) <= 4 && (k !== 2.5 || passo >= 1)) { passo *= k; return true; } });      // o rótulo tem uma casa: 0,25 viraria "0,3"
    for (i = Math.floor(baixo / passo + 1e-9); i <= Math.ceil(alto / passo - 1e-9); i++) t.push(+(i * passo).toFixed(6));
    return t.length > 1 ? t : [0, passo];
  }
  /* o ponto mais perto da hora tocada, entre os que têm valor em alguma série */
  function maisPerto(x, series, onde) {
    var m = -1;
    x.forEach(function (q, i) {
      if (!series.some(function (s) { return s.y[i] != null; })) return;
      if (m < 0 || Math.abs(q - onde) < Math.abs(x[m] - onde)) m = i;
    });
    return m;
  }
  /* o traço: onde falta leitura, a linha se interrompe (o furo não vira reta) */
  function traco(x, y, X, Y) {
    var d = "", ligado = false;
    y.forEach(function (v, i) {
      if (v == null) { ligado = false; return; }
      var so = !ligado && (y[i + 1] == null);                       // um ponto sozinho entre dois furos: um risco curto, para não sumir
      d += (ligado ? "L" : "M") + X(x[i]).toFixed(1) + " " + Y(v).toFixed(1) + (so ? "h.1" : "");
      ligado = true;
    });
    return d;
  }
  var contas = {degraus: degraus, maisPerto: maisPerto, traco: traco};
  if (typeof window === "undefined") { module.exports = contas; return; }

  var NP = window.NP, h = NP.h, lista = NP.lista, NS = "http://www.w3.org/2000/svg", vivos = [];
  function s(tag, at) {
    var e = document.createElementNS(NS, tag), i;
    Object.keys(at || {}).forEach(function (k) { if (at[k] != null) e.setAttribute(k, at[k]); });
    for (i = 2; i < arguments.length; i++) [].concat(arguments[i]).forEach(function (f) { if (f != null) e.appendChild(typeof f === "object" ? f : document.createTextNode(f)); });
    return e;
  }
  /* girou o celular: o gráfico se refaz na largura nova, sem o movimento da entrada */
  var larg = innerWidth;
  addEventListener("resize", function () {
    if (innerWidth === larg) return;                                 // o teclado muda a altura, e não a largura
    larg = innerWidth; vivos = vivos.filter(function (v) { return v.host.isConnected; });
    vivos.forEach(function (v) { v.refazer(); });
  });
  function lembrar(host, refazer) { vivos = vivos.filter(function (v) { return v.host !== host && v.host.isConnected; }); vivos.push({host: host, refazer: refazer}); }
  /* o dedo, o mouse e as setas do teclado: `em(i)` acende, `solta()` volta à última leitura */
  function dedo(svg, acha, em, solta, n, ultimo) {
    var k = -1;
    function toca(ev) { var i = acha(ev); if (i >= 0) em(k = i); }
    svg.addEventListener("pointerdown", toca);
    svg.addEventListener("pointermove", function (ev) { if (ev.pointerType === "mouse" || ev.buttons) toca(ev); });
    svg.addEventListener("pointerleave", function (ev) { if (ev.pointerType === "mouse") { k = -1; solta(); } });
    svg.addEventListener("blur", function () { k = -1; solta(); });
    svg.addEventListener("keydown", function (ev) {
      var d = ev.key === "ArrowLeft" ? -1 : ev.key === "ArrowRight" ? 1 : 0;
      if (!d) return;
      ev.preventDefault(); k = Math.max(0, Math.min(n - 1, (k >= 0 ? k : ultimo >= 0 ? ultimo : n - 1) + d)); em(k);
    });
  }

  /* a curva do dia. `o`: {x: [minutos do dia], series: [{y, cor, larg, traco, opaco, frente, ponto}], ticks, un, nome,
     de, ate (minutos), marca: {x, texto}, mexe, ler(i, tocado),
     repouso: o ponto lido sem o dedo; sem ele, o último} */
  NP.grafico = function (host, o) {
    var t0 = o.ticks[0], t1 = o.ticks[o.ticks.length - 1], de = o.de == null ? 330 : o.de, ate = o.ate == null ? 1125 : o.ate;
    function rot(t) { return NP.num(t, Number.isInteger(t) ? 0 : 1) + (o.un === "°" ? "°" : ""); }
    // a escala começa na margem da página: a folga da esquerda segue o rótulo mais largo
    var W = host.clientWidth || innerWidth, H = 216, ml = 24 + Math.ceil(Math.max.apply(0, o.ticks.map(function (t) { return rot(t).length; })) * 6.6), mr = 14, mt = 14, mb = 26, cw = W - ml - mr, ch = H - mt - mb;
    function X(m) { return ml + (m - de) / (ate - de) * cw; }
    function Y(v) { return mt + (1 - (Math.max(t0, Math.min(t1, v)) - t0) / (t1 - t0)) * ch; }
    var linhas = s("g", {"class": "linhas"}), mira = s("line", {"class": "mira", y1: mt, y2: H - mb, visibility: "hidden"});
    o.series.map(function (q, i) { return [q, i]; }).sort(function (a, b) { return (a[0].frente || 0) - (b[0].frente || 0) || a[1] - b[1]; }).forEach(function (p) {
      var q = p[0];
      linhas.appendChild(s("path", {d: traco(o.x, q.y, X, Y), style: "stroke:" + q.cor + ";stroke-width:" + (q.larg || 2) + ";opacity:" + (q.opaco || 1) + (q.traco ? ";stroke-dasharray:" + q.traco : "")}));
    });
    var pontos = o.series.map(function (q) { return q.ponto ? s("circle", {r: 5.5, style: "fill:" + q.cor, visibility: "hidden"}) : null; });
    var svg = s("svg", {viewBox: "0 0 " + W + " " + H, height: H, role: "img", "aria-label": o.nome || "Curva do dia", tabindex: 0},
      o.ticks.map(function (t) {
        return s("g", {}, s("line", {"class": t === 0 ? "e" : "g", x1: ml, x2: W - mr, y1: Y(t), y2: Y(t)}), s("text", {x: ml - 8, y: Y(t) + 4, "text-anchor": "end"}, rot(t)));
      }),
      [6, 9, 12, 15, 18].map(function (x) { return x * 60 >= de && x * 60 <= ate ? s("text", {x: X(x * 60), y: H - 6, "text-anchor": "middle"}, x + "h") : null; }),
      o.marca ? [s("line", {"class": "mira", "stroke-dasharray": "3 3", x1: X(o.marca.x), x2: X(o.marca.x), y1: mt, y2: H - mb}),
        s("text", {"class": "r", x: X(o.marca.x) + (o.marca.x > (de + ate) / 2 ? -7 : 7), y: mt + 12, "text-anchor": o.marca.x > (de + ate) / 2 ? "end" : "start"}, o.marca.texto)] : null,
      linhas, mira, pontos, s("rect", {x: 0, y: 0, width: W, height: H, fill: "transparent"}));
    host.replaceChildren(svg);
    var ultimo = o.repouso >= 0 ? o.repouso : maisPerto(o.x, o.series, 1e9);
    function em(i, tocado) {
      if (i < 0) { o.ler(-1, false); return; }
      mira.setAttribute("visibility", tocado ? "visible" : "hidden"); mira.setAttribute("x1", X(o.x[i])); mira.setAttribute("x2", X(o.x[i]));
      pontos.forEach(function (p, k) {
        if (!p) return;
        var v = o.series[k].y[i];
        p.setAttribute("visibility", v == null ? "hidden" : "visible");
        if (v != null) { p.setAttribute("cx", X(o.x[i])); p.setAttribute("cy", Y(v)); }
      });
      o.ler(i, !!tocado);
    }
    em(ultimo);
    dedo(svg, function (ev) { var b = svg.getBoundingClientRect(); return maisPerto(o.x, o.series, de + ((ev.clientX - b.left) * W / b.width - ml) / cw * (ate - de)); },
      function (i) { em(i, true); }, function () { em(ultimo); }, o.x.length, ultimo);
    if (o.mexe) {
      NP.anima(linhas, [{clipPath: "inset(-10px 100% -10px 0)"}, {clipPath: "inset(-10px -10px -10px 0)"}], 900, {easing: "cubic-bezier(.4,0,.2,1)"});
      pontos.forEach(function (p) { if (p) NP.anima(p, [{opacity: 0}, {opacity: 1}], 240, {delay: 820}); });
    }
    lembrar(host, function () { NP.grafico(host, Object.assign({}, o, {mexe: false})); });
  };

  /* as barras do mês, um dia por barra. `o`: {n: dias do mês, v: [valor ou null], ref: [valor ou null], nome, ler(i, tocado)} */
  NP.barras = function (host, o) {
    var tudo = o.v.concat(o.ref || []).filter(function (x) { return x != null; }), ticks = degraus(Math.max.apply(0, tudo.concat(0))), alto = ticks[ticks.length - 1];
    var W = host.clientWidth || innerWidth, H = 190, ml = 24 + Math.ceil(Math.max.apply(0, ticks.map(function (t) { return NP.num(t, Number.isInteger(t) ? 0 : 1).length; })) * 6.6), mr = 14, mt = 12, mb = 26, cw = (W - ml - mr) / o.n, ch = H - mt - mb;
    function Y(q) { return mt + (1 - q / alto) * ch; }
    var barras = o.v.map(function (q, i) { return s("rect", {"class": "b", x: (ml + cw * i + 1.5).toFixed(1), y: Y(q || 0).toFixed(1), width: Math.max(1, cw - 3).toFixed(1), height: Math.max(0, H - mb - Y(q || 0)).toFixed(1), style: "transform-origin:50% " + (H - mb) + "px"}); });
    var svg = s("svg", {viewBox: "0 0 " + W + " " + H, height: H, role: "img", "aria-label": o.nome, tabindex: 0},
      ticks.map(function (t) { return s("g", {}, s("line", {"class": t ? "g" : "e", x1: ml, x2: W - mr, y1: Y(t), y2: Y(t)}), s("text", {x: ml - 8, y: Y(t) + 4, "text-anchor": "end"}, NP.num(t, Number.isInteger(t) ? 0 : 1))); }),
      [1, 10, 20, o.n].map(function (d) { return s("text", {x: ml + cw * (d - 0.5), y: H - 6, "text-anchor": "middle"}, String(d)); }), barras,
      // a referência, em degraus da largura do dia: num mês ela é uma reta só, e o tracejado segue inteiro
      s("path", {"class": "ref", d: (o.ref || []).map(function (q, i, r) { return q == null ? "" : (i && r[i - 1] != null ? "V" : "M" + (ml + cw * i).toFixed(1) + " ") + Y(q).toFixed(1) + "H" + (ml + cw * (i + 1)).toFixed(1); }).join("")}),
      s("rect", {x: 0, y: 0, width: W, height: H, fill: "transparent"}));
    host.replaceChildren(svg);
    var ultimo = -1; o.v.forEach(function (q, i) { if (q != null) ultimo = i; });
    function em(i, tocado) { barras.forEach(function (b, k) { b.classList.toggle("sel", !!tocado && k === i); }); o.ler(i, !!tocado); }
    em(ultimo);
    dedo(svg, function (ev) { var b = svg.getBoundingClientRect(); return Math.max(0, Math.min(o.v.length - 1, Math.floor(((ev.clientX - b.left) * W / b.width - ml) / cw))); }, function (i) { em(i, true); }, function () { em(ultimo); }, o.v.length, ultimo);
    if (o.mexe) barras.forEach(function (b, i) { NP.anima(b, [{transform: "scaleY(0)"}, {transform: "none"}], 520, {delay: 100 + i * 14}); });
    lembrar(host, function () { NP.barras(host, Object.assign({}, o, {mexe: false})); });
  };

  /* a mesa do tracker: a linha cheia é o ângulo em que está; a tracejada, o ângulo em que devia estar. `at` nulo: sem leitura */
  NP.mesa = function (at, alvo, tom) {
    return s("svg", {"class": "np-mesa np-mesa--" + (tom || "ok"), viewBox: "-26 -17 52 34", "aria-hidden": "true"}, s("path", {"class": "pe", d: "M0 0V16"}),
      alvo == null ? null : s("path", {"class": "alvo", style: "transform:rotate(" + -alvo + "deg)", d: "M-24 0H24"}), at == null ? null : s("path", {"class": "at", style: "transform:rotate(" + -at + "deg)", d: "M-22 0H22"}));
  };
  /* uma leitura da linha de cima do gráfico: o traço na cor da série, o valor e o nome */
  NP.leitura = function (valor, nome, cor, tracejada) { return h("span", {style: "--c:" + cor + (tracejada ? ";--tr:dashed" : "")}, h("b", {}, valor), nome); };
  /* o período com as duas setas; a rota nula apaga a seta */
  NP.passo = function (texto, antes, depois, o) {
    function seta(ir, icone, nome) {
      return ir ? h("a", {"class": "pk-ico", href: NP.endereco(ir), "data-troca": "", "aria-label": nome}, NP.ico("caret-" + icone)) : h("span", {"class": "pk-ico", "aria-disabled": "true"}, NP.ico("caret-" + icone));
    }
    return h("div", {"class": "np-dia"}, seta(antes, "left", o + " anterior"), h("b", {}, texto), seta(depois, "right", o + " seguinte"));
  };
  /* o dia da curva, até `ate` dias para trás */
  NP.dias = function (r, ate) {
    var hoje = NP.hoje(), d = r.dia || hoje, atras = Math.round((Date.parse(hoje) - Date.parse(d)) / 86400000);
    function ir(n) { return n >= 0 && n <= ate ? Object.assign({}, r, {dia: n ? NP.hoje(n) : ""}) : null; }
    return NP.passo(NP.diaPorExtenso(d), ir(atras + 1), ir(atras - 1), "Dia");
  };
  Object.assign(NP, contas);
})();
