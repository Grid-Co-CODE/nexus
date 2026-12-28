/* O mapa das usinas no Início do cliente (22/12/2026 no Comando; no Início desde 23/12/2026). Levi gostou do fundo e da
   legenda ("Eu gostei do mapa que você fez, o estilo, pode manter") e não do jeito das usinas ("está meio estranho [...] as
   bolinhas, coloca ali que nem tá no mapa do COS, avisando onde está cada usina"): cada usina é uma bolinha na cor da
   situação, e a parada é o losango vermelho com o "!", como no Monitoramento do COS (static/cos/monitoramento-v4-mapa.js). As
   do mesmo lugar se abrem numa espiral, com um fio até o ponto de verdade; nenhuma cobre a outra e nenhuma some dentro de um
   número. O nome da parada aparece sempre; o das outras, com o zoom, ao passar o mouse e quando a situação dela é escolhida
   no painel (`grupo`: só aquelas acesas, com o nome de cada uma).
   A posição vem do servidor já no plano do desenho (nexus/cos/mapa.py): a coordenada nunca chega aqui. O contorno é o do
   mapa do COS (static/cos/mapa-brasil.json). O mapa ocupa a janela toda: `vao()` diz o que o painel e os cartões tomam de
   cada lado (as usinas se encaixam no que sobra) e `ocupados()`, as caixas que nenhum nome pode cobrir. */
(function () {
"use strict";
var PESO = {critico: 0, alerta: 1, semcom: 1.5, neutro: 2, ok: 3}, RAIO = {critico: 8.5, alerta: 6.2, semcom: 6, neutro: 5.2, ok: 5.6};
var POUCAS = 15;                                        // até aqui, o nome de todas; acima, os nomes cobririam o mapa
var ZOOM_NOME = {critico: 0, alerta: 1.9, semcom: 1.9, neutro: 1.9, ok: 3};

// ── as contas, sem página (o teste as roda no node) ──
/* onde cada usina fica na tela (dx, dy), a partir do lugar dela (sx, sy): as do mesmo lugar numa espiral, a do girassol;
   depois todas se afastam só o bastante para não se cobrirem, puxadas de volta ao seu lugar */
function afastar(pts, zoom) {
  var z = Math.max(.85, Math.min(1.45, .86 + zoom * .14)), lugares = {}, i, j;
  pts.forEach(function (p) {
    p.rr = RAIO[p.tom] * z; p.tx = 0; p.ty = 0;
    var k = Math.round(p.sx) + "," + Math.round(p.sy); (lugares[k] = lugares[k] || []).push(p);
  });
  Object.keys(lugares).forEach(function (k) {
    var g = lugares[k]; if (g.length < 2) return;
    g.sort(function (a, b) { return PESO[a.tom] - PESO[b.tom] || a.n.localeCompare(b.n, "pt-BR", {numeric: true}); });
    var maior = g.reduce(function (m, p) { return Math.max(m, p.rr); }, 0), c = (2 * maior + 3) / 1.55;
    g.forEach(function (p, i) { var a = i * 2.39996 - Math.PI / 2, d = c * Math.sqrt(i + .7); p.tx = Math.cos(a) * d; p.ty = Math.sin(a) * d; });
  });
  pts.forEach(function (p) { p.ox = p.tx; p.oy = p.ty; });
  for (var it = 0; it < 220; it++) {
    var mexeu = false;
    for (i = 0; i < pts.length; i++) for (j = i + 1; j < pts.length; j++) {
      var a = pts[i], b = pts[j], min = a.rr + b.rr + 2.5, dx = (b.sx + b.ox) - (a.sx + a.ox), dy = (b.sy + b.oy) - (a.sy + a.oy);
      if (Math.abs(dx) > min || Math.abs(dy) > min) continue;
      var d = Math.hypot(dx, dy); if (d >= min - .02) continue;
      if (d < .01) { dx = (i % 7) - 3 || 1; dy = (j % 5) - 2 || 1; d = Math.hypot(dx, dy); }
      var e = (min - Math.min(d, min)) / 2, ux = dx / d, uy = dy / d;
      a.ox -= ux * e; a.oy -= uy * e; b.ox += ux * e; b.oy += uy * e; mexeu = true;
    }
    if (!mexeu) break;
    if (it < 60) pts.forEach(function (p) { p.ox += (p.tx - p.ox) * .08; p.oy += (p.ty - p.oy) * .08; });     // depois, só afasta
  }
  pts.forEach(function (p) { p.dx = p.sx + p.ox; p.dy = p.sy + p.oy; });
  return pts;
}

/* o nome de cada usina que aparece: colado nela (à direita, à esquerda, acima, abaixo) e, na parada e na escolhida, mais
   longe com um fio quando não há lugar. Nome não cobre bolinha, outro nome, nem o que está em `ocupado` (os botões).
   `o` = {zoom, sel, grupo, largura(p), ocupado}; devolve [{id, x, y, w, h, fio}] */
function nomes(pts, W, H, o) {
  var alto = 18, caixas = (o.ocupado || []).slice(), out = [];
  pts.forEach(function (p) { caixas.push({x: p.dx - p.rr, y: p.dy - p.rr, w: 2 * p.rr, h: 2 * p.rr}); });
  function livre(c) {
    return c.x >= 4 && c.y >= 4 && c.x + c.w <= W - 4 && c.y + c.h <= H - 4 && !caixas.some(function (b) {
      return c.x < b.x + b.w && c.x + c.w > b.x && c.y < b.y + b.h && c.y + c.h > b.y; });
  }
  function forte(p) { return p.id === o.sel || (o.grupo ? p.g === o.grupo : p.tom === "critico"); }
  pts.slice().sort(function (a, b) { return (b.id === o.sel) - (a.id === o.sel) || PESO[a.tom] - PESO[b.tom] || a.n.localeCompare(b.n, "pt-BR", {numeric: true}); })
    .forEach(function (p) {
      if (p.dx < 0 || p.dy < 0 || p.dx > W || p.dy > H) return;                     // fora da vista
      if (o.grupo && p.g !== o.grupo) return;
      if (!forte(p) && pts.length > POUCAS && o.zoom < ZOOM_NOME[p.tom]) return;
      var w = o.largura(p), r = p.rr + 4, x = p.dx, y = p.dy, h = alto;
      var cs = [[x + r, y - h / 2], [x - r - w, y - h / 2], [x - w / 2, y - r - h], [x - w / 2, y + r]], perto = cs.length;
      if (forte(p)) for (var k = 1; k <= 11; k++) { var s = k * 13;
        cs.push([x - w / 2, y - r - h - s], [x - w / 2, y + r + s], [x + r + s, y - h / 2 - s], [x - r - s - w, y - h / 2 - s],
          [x + r + s, y - h / 2 + s], [x - r - s - w, y - h / 2 + s], [x + r + 2 * s, y - h / 2], [x - r - 2 * s - w, y - h / 2]); }
      for (var i = 0; i < cs.length; i++) {
        var c = {x: cs[i][0], y: cs[i][1], w: w, h: h}; if (!livre(c)) continue;
        caixas.push(c); c.id = p.id; c.fio = i >= perto; out.push(c); return;
      }
    });
  return out;
}
if (typeof module !== "undefined" && module.exports) { module.exports = {afastar: afastar, nomes: nomes}; return; }

function montar(el, usinas, geo, aoEscolher, vao, ocupados) {
  var NS = "http://www.w3.org/2000/svg", ESC = 20, LNG0 = -54.4, G = Math.PI / 180;
  var NOMES = {AC:'Acre',AL:'Alagoas',AM:'Amazonas',AP:'Amapá',BA:'Bahia',CE:'Ceará',DF:'Distrito Federal',ES:'Espírito Santo',GO:'Goiás',MA:'Maranhão',MG:'Minas Gerais',MS:'Mato Grosso do Sul',MT:'Mato Grosso',PA:'Pará',PB:'Paraíba',PE:'Pernambuco',PI:'Piauí',PR:'Paraná',RJ:'Rio de Janeiro',RN:'Rio Grande do Norte',RO:'Rondônia',RR:'Roraima',RS:'Rio Grande do Sul',SC:'Santa Catarina',SE:'Sergipe',SP:'São Paulo',TO:'Tocantins'};
  var merc = function (a) { return Math.log(Math.tan(Math.PI / 4 + a * G / 2)) / G; }, M0 = (merc(5.3) + merc(-33.8)) / 2;
  var pl = function (c) { return [(c[0] - LNG0) * ESC, -(merc(c[1]) - M0) * ESC]; };
  function no(t, a, pai) { var n = document.createElementNS(NS, t); for (var k in a) n.setAttribute(k, a[k]); if (pai) pai.appendChild(n); return n; }
  function div(classe, pai) { var n = document.createElement("div"); n.className = classe; pai.appendChild(n); return n; }

  // o fundo: o Brasil, com os estados do cliente acesos
  var doCliente = {}; usinas.forEach(function (u) { u.py = -u.y; u.px = u.x; doCliente[u.uf] = 1; });
  var svg = no("svg", {"aria-hidden": "true"}, el), defs = no("defs", {}, svg);
  var cel = no("pattern", {id: "cli-celulas", width: 14, height: 14, patternUnits: "userSpaceOnUse"}, defs);
  no("path", {d: "M14 0H0V14", fill: "none", stroke: "var(--cli-mapa-celula)", "stroke-width": 1}, cel);
  no("path", {d: "M7 0V14", fill: "none", stroke: "var(--cli-mapa-celula)", "stroke-width": .35}, cel);
  var g = no("g", {}, svg), siglas = [];
  function d(rs) { return rs.map(function (r) { return "M" + r.map(function (c) { var p = pl(c); return p[0].toFixed(2) + " " + p[1].toFixed(2); }).join("L") + "Z"; }).join(""); }
  no("path", {d: d(geo.viz), "class": "viz"}, g);
  geo.ufs.slice().sort(function (a, b) { return (doCliente[a.s] || 0) - (doCliente[b.s] || 0); }).forEach(function (u) {
    var c = !!doCliente[u.s], cam = d(u.r); no("path", {d: cam, "class": "uf" + (c ? " uf-c" : "")}, g); if (c) no("path", {d: cam, "class": "cel"}, g);
    var maior = u.r.reduce(function (m, r) { return r.length > m.length ? r : m; }, u.r[0]), a = 0, cx = 0, cy = 0;
    for (var i = 0; i < maior.length - 1; i++) { var p = pl(maior[i]), q = pl(maior[i + 1]), k = p[0] * q[1] - q[0] * p[1]; a += k; cx += (p[0] + q[0]) * k; cy += (p[1] + q[1]) * k; }
    var s = document.createElement("span"); s.className = "cli-mapa-uf" + (c ? " cli-mapa-uf--c" : ""); s.textContent = c ? NOMES[u.s] : u.s; el.appendChild(s);
    siglas.push({x: cx / (3 * a), y: cy / (3 * a), el: s});
  });
  // os fios até o lugar de verdade e até o nome afastado, o ponto do lugar, as bolinhas e os nomes, nessa ordem
  var fios = no("path", {"class": "cli-fio"}, svg), lugares = no("path", {"class": "cli-lugar"}, svg);
  var camada = div("cli-pts", el), rotulos = div("cli-nomes", el), dica = div("cli-mapa-dica", el); dica.hidden = true;
  rotulos.setAttribute("aria-hidden", "true");                                       // o nome já está no botão da bolinha
  var z = div("cli-mapa-zoom", el);
  z.innerHTML = '<button type="button" data-z="1" aria-label="Aproximar" title="Aproximar"><i class="ph ph-plus"></i></button><button type="button" data-z="-1" aria-label="Afastar" title="Afastar"><i class="ph ph-minus"></i></button><button type="button" data-z="0" aria-label="Ver todas as usinas" title="Ver todas as usinas"><i class="ph ph-corners-out"></i></button>';
  // quem pede atenção por último no desenho, para ficar por cima do brilho das outras; e um ponto de parada só no Tab
  var porId = {}, ordem = usinas.slice().sort(function (a, b) { return PESO[b.tom] - PESO[a.tom] || a.n.localeCompare(b.n, "pt-BR", {numeric: true}); });
  ordem.forEach(function (u) {
    porId[u.id] = u;
    var b = u.b = document.createElement("button"); b.type = "button"; b.className = "cli-pt cli-pt--" + u.tom; b.tabIndex = -1; b.setAttribute("data-id", u.id);
    b.setAttribute("aria-label", u.n + ", " + u.uf + ": " + u.st); camada.appendChild(b);
    var r = u.r = div("cli-nome cli-nome--" + u.tom, rotulos); r.textContent = u.n; u.larg = r.offsetWidth || u.n.length * 6.4 + 14;
  });
  if (ordem.length) ordem[ordem.length - 1].b.tabIndex = 0;

  var v = {cx: 0, cy: 0, k: 1}, base = 1, sel = null, grupo = null, lim = null, W = 0, H = 0, OX = 0, OY = 0, pedido = 0;
  // o Início ocupa a janela toda: o desenho se encaixa no vão que sobra entre o painel e os cartões
  function encaixar() {
    W = el.clientWidth; H = el.clientHeight; var f = vao(), LW = W - f.l - f.r, LH = H - f.t - f.b;
    OX = f.l + LW / 2; OY = f.t + LH / 2;
    // sem nenhuma usina com posição, a vista é a do Brasil inteiro
    var vistos = usinas.length ? usinas.map(function (u) { return [u.px, u.py]; }) : [pl([-73, 5]), pl([-35, -33])];
    var xs = vistos.map(function (p) { return p[0]; }), ys = vistos.map(function (p) { return p[1]; });
    var x0 = Math.min.apply(0, xs), x1 = Math.max.apply(0, xs), y0 = Math.min.apply(0, ys), y1 = Math.max.apply(0, ys);
    v.cx = (x0 + x1) / 2; v.cy = (y0 + y1) / 2; lim = [x0 - 30, x1 + 30, y0 - 30, y1 + 30];
    // quem tem poucas usinas juntas ainda vê o desenho do Brasil, e não um pedaço de um estado só
    v.k = base = Math.min((LW - 40) / Math.max(x1 - x0, W < 821 ? 250 : 420), (LH - 40) / Math.max(y1 - y0, W < 821 ? 220 : 300));
  }
  function tela(x, y) { return [(x - v.cx) * v.k + OX, (y - v.cy) * v.k + OY]; }
  function desenhar() {
    pedido = 0;
    g.setAttribute("transform", "translate(" + (OX - v.cx * v.k) + " " + (OY - v.cy * v.k) + ") scale(" + v.k + ")");
    cel.setAttribute("patternTransform", "scale(" + 1 / v.k + ")");
    usinas.forEach(function (u) { var p = tela(u.px, u.py); u.sx = p[0]; u.sy = p[1]; });
    afastar(usinas, v.k / base);
    var fio = "", lugar = "";
    usinas.forEach(function (u) {
      u.b.style.cssText = "--r:" + u.rr.toFixed(1) + "px;transform:translate(" + u.dx.toFixed(1) + "px," + u.dy.toFixed(1) + "px)";
      if (Math.hypot(u.ox, u.oy) > u.rr + 2) { fio += "M" + u.sx.toFixed(1) + " " + u.sy.toFixed(1) + "L" + u.dx.toFixed(1) + " " + u.dy.toFixed(1); lugar += "M" + u.sx.toFixed(1) + " " + u.sy.toFixed(1) + "h0"; }
      u.r.hidden = true;
    });
    var tapa = ocupados(), ns = nomes(usinas, W, H, {zoom: v.k / base, sel: sel, grupo: grupo, largura: function (u) { return u.larg; }, ocupado: tapa});
    ns.forEach(function (n) { var u = porId[n.id]; u.r.hidden = false; u.r.style.transform = "translate(" + Math.round(n.x) + "px," + Math.round(n.y) + "px)";
      if (n.fio) { var cx = Math.max(n.x, Math.min(n.x + n.w, u.dx)), cy = Math.max(n.y, Math.min(n.y + n.h, u.dy)); fio += "M" + u.dx.toFixed(1) + " " + u.dy.toFixed(1) + "L" + cx.toFixed(1) + " " + cy.toFixed(1); } });
    fios.setAttribute("d", fio); lugares.setAttribute("d", lugar);
    // o nome do estado só onde não cobre nada
    var ocupado = ns.concat(tapa, usinas.map(function (u) { return {x: u.dx - u.rr, y: u.dy - u.rr, w: 2 * u.rr, h: 2 * u.rr}; }));
    siglas.forEach(function (s) { var p = tela(s.x, s.y), w = s.w = s.w || s.el.offsetWidth || 60, c = {x: p[0] - w / 2 - 3, y: p[1] - 9, w: w + 6, h: 18};
      s.el.style.left = p[0] + "px"; s.el.style.top = p[1] + "px";
      s.el.style.visibility = c.x < 0 || c.x + c.w > W || c.y < 0 || c.y + c.h > H || ocupado.some(function (q) { return c.x < q.x + q.w && c.x + c.w > q.x && c.y < q.y + q.h && c.y + c.h > q.y; }) ? "hidden" : "visible"; });
  }
  function redesenhar() { if (!pedido) pedido = requestAnimationFrame(desenhar); }

  // ── o nome e o número de uma usina, por cima dela ──
  function mostrar(u) {
    usinas.forEach(function (o) { o.b.classList.toggle("aceso", o === u); });
    dica.hidden = !u; if (!u) return;
    dica.innerHTML = "<b></b><span></span>"; dica.firstChild.textContent = u.n + " · " + u.uf; dica.lastChild.textContent = u.st + (u.det ? " · " + u.det : "");
    var w = dica.offsetWidth, h = dica.offsetHeight, y = u.dy - u.rr - h - 9;
    dica.style.left = Math.max(6, Math.min(W - w - 6, u.dx - w / 2)) + "px"; dica.style.top = (y < 4 ? u.dy + u.rr + 9 : y) + "px";
  }
  function perto(ev) {                            // a bolinha é pequena: vale a mais próxima do cursor ou do dedo
    var q = el.getBoundingClientRect(), x = ev.clientX - q.left, y = ev.clientY - q.top, alcance = ev.pointerType === "touch" ? 16 : 5, m = null, dm = 1e9;
    usinas.forEach(function (u) { var d = Math.hypot(u.dx - x, u.dy - y); if (!(grupo && u.g !== grupo) && d < u.rr + alcance && d < dm) { dm = d; m = u; } });
    return m;
  }

  // ── arrastar, aproximar (botões, Ctrl com a roda, dois dedos), passar o mouse e clicar ──
  // o meio da vista nunca sai de perto das usinas: não dá para se perder no mar
  function prender() { v.cx = Math.max(lim[0], Math.min(lim[1], v.cx)); v.cy = Math.max(lim[2], Math.min(lim[3], v.cy)); }
  function zoom(f, x, y) {
    var k = Math.max(base * .7, Math.min(base * 24, v.k * f)); x = x == null ? OX : x; y = y == null ? OY : y;
    var mx = (x - OX) / v.k + v.cx, my = (y - OY) / v.k + v.cy; v.k = k; v.cx = mx - (x - OX) / k; v.cy = my - (y - OY) / k; prender(); mostrar(null); redesenhar();
  }
  z.addEventListener("click", function (ev) { var b = ev.target.closest("button"); if (!b) return; if (b.dataset.z === "0") { encaixar(); mostrar(null); redesenhar(); } else zoom(b.dataset.z === "1" ? 1.6 : 1 / 1.6); });
  el.addEventListener("wheel", function (ev) { if (!ev.ctrlKey && !el.dataset.roda) return; ev.preventDefault(); var q = el.getBoundingClientRect(); zoom(ev.deltaY < 0 ? 1.25 : .8, ev.clientX - q.left, ev.clientY - q.top); }, {passive: false});
  var dedos = {}, puxa = null, moveu = false;
  function abertura() { var k = Object.keys(dedos); return k.length < 2 ? 0 : Math.hypot(dedos[k[0]].x - dedos[k[1]].x, dedos[k[0]].y - dedos[k[1]].y); }
  el.addEventListener("pointerdown", function (ev) {
    if (ev.target.closest(".cli-mapa-zoom")) return;
    dedos[ev.pointerId] = {x: ev.clientX, y: ev.clientY}; moveu = false;
    puxa = {x: ev.clientX, y: ev.clientY, cx: v.cx, cy: v.cy, d: abertura()};
  });
  el.addEventListener("pointermove", function (ev) {
    if (!dedos[ev.pointerId] || !puxa) { if (ev.pointerType !== "touch") { var u = ev.target.closest(".cli-mapa-zoom") ? null : perto(ev); mostrar(u); el.style.cursor = u ? "pointer" : ""; } return; }
    dedos[ev.pointerId] = {x: ev.clientX, y: ev.clientY};
    var dd = abertura();
    if (dd) { if (puxa.d) { var q = el.getBoundingClientRect(), k = Object.keys(dedos); moveu = true; zoom(dd / puxa.d, (dedos[k[0]].x + dedos[k[1]].x) / 2 - q.left, (dedos[k[0]].y + dedos[k[1]].y) / 2 - q.top); } puxa.d = dd; return; }
    var dx = ev.clientX - puxa.x, dy = ev.clientY - puxa.y;
    if (!moveu && Math.abs(dx) + Math.abs(dy) < 5) return;
    if (!moveu) { moveu = true; el.setPointerCapture(ev.pointerId); el.classList.add("cli-mapa--arrasta"); mostrar(null); }
    v.cx = puxa.cx - dx / v.k; v.cy = puxa.cy - dy / v.k; prender(); redesenhar();
  });
  ["pointerup", "pointercancel"].forEach(function (e) { el.addEventListener(e, function (ev) { delete dedos[ev.pointerId]; puxa = null; el.classList.remove("cli-mapa--arrasta"); }); });
  el.addEventListener("pointerleave", function () { mostrar(null); });
  el.addEventListener("click", function (ev) {
    if (ev.target.closest(".cli-mapa-zoom")) return;
    var b = ev.target.closest(".cli-pt"), u = b ? porId[b.getAttribute("data-id")] : moveu ? null : perto(ev);        // o Enter chega pelo botão
    if (u) aoEscolher(u.id);
  });
  // no teclado: um Tab chega ao mapa, as setas andam pelas usinas, quem pede atenção primeiro
  camada.addEventListener("focusin", function (ev) { mostrar(porId[ev.target.getAttribute("data-id")]); });
  camada.addEventListener("focusout", function () { mostrar(null); });
  camada.addEventListener("keydown", function (ev) {
    var passo = {ArrowRight: -1, ArrowDown: -1, ArrowLeft: 1, ArrowUp: 1}[ev.key]; if (!passo) return;
    ev.preventDefault(); var i = ordem.indexOf(porId[ev.target.getAttribute("data-id")]), o = ordem[(i + passo + ordem.length) % ordem.length];
    ev.target.tabIndex = -1; o.b.tabIndex = 0; o.b.focus({preventScroll: true});
  });
  new ResizeObserver(function () { if (el.clientWidth !== W || el.clientHeight !== H) { encaixar(); desenhar(); } }).observe(el);
  encaixar(); desenhar();
  // a letra que chega depois da página muda a largura dos nomes: mede de novo
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { usinas.forEach(function (u) { u.r.hidden = false; u.larg = u.r.offsetWidth || u.larg; }); siglas.forEach(function (s) { s.w = 0; }); desenhar(); });
  return {
    escolher: function (id) { sel = +id; usinas.forEach(function (u) { u.b.classList.toggle("sel", u.id === sel); }); redesenhar(); },
    grupo: function (t) { grupo = t; usinas.forEach(function (u) { u.b.classList.toggle("apagada", !!t && u.g !== t); }); mostrar(null); redesenhar(); },
    usinas: usinas, svg: svg, fios: fios, lugares: lugares, rotulos: rotulos, refazer: function () { encaixar(); desenhar(); },
    acender: function (id) { mostrar(id == null ? null : porId[id]); },
    // a leitura nova nas mesmas usinas, sem mexer na vista de quem está olhando; com outras usinas, false
    trocar: function (novos) {
      if (novos.length !== usinas.length || novos.some(function (n) { return !porId[n.id]; })) return false;
      novos.forEach(function (n) {
        var u = porId[n.id]; u.g = n.g; u.tom = n.tom; u.st = n.st; u.det = n.det;
        u.b.className = "cli-pt cli-pt--" + u.tom + (grupo && u.g !== grupo ? " apagada" : ""); u.r.className = "cli-nome cli-nome--" + u.tom;
        u.b.setAttribute("aria-label", u.n + ", " + u.uf + ": " + u.st);
      });
      redesenhar(); return true;
    }
  };
}

window.NexusMapaCliente = montar;
})();
