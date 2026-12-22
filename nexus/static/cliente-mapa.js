/* O mapa das usinas no Comando do cliente (22/12/2026, Levi: "o mapa refaça e me mostre um esboço"; "Gostei do estilo dos
   mapas"). Cada usina é um módulo na cor do status; as do mesmo lugar ficam lado a lado, como uma mesa de módulos, e
   nenhuma some dentro de um número. A posição vem do servidor já no plano do desenho (nexus/cos/mapa.py): a coordenada
   nunca chega aqui. O contorno é o do mapa do COS (static/cos/mapa-brasil.json).
   O módulo e a linha da tabela andam juntos: clicar num escolhe no outro, passar o mouse na linha acende o módulo. */
(function () {
"use strict";
function montar(el, usinas, geo, aoEscolher) {
  var NS = 'http://www.w3.org/2000/svg', ESC = 20, LNG0 = -54.4, G = Math.PI / 180;
  var NOMES = {AC:'Acre',AL:'Alagoas',AM:'Amazonas',AP:'Amapá',BA:'Bahia',CE:'Ceará',DF:'Distrito Federal',ES:'Espírito Santo',GO:'Goiás',MA:'Maranhão',MG:'Minas Gerais',MS:'Mato Grosso do Sul',MT:'Mato Grosso',PA:'Pará',PB:'Paraíba',PE:'Pernambuco',PI:'Piauí',PR:'Paraná',RJ:'Rio de Janeiro',RN:'Rio Grande do Norte',RO:'Rondônia',RR:'Roraima',RS:'Rio Grande do Sul',SC:'Santa Catarina',SE:'Sergipe',SP:'São Paulo',TO:'Tocantins'};
  var merc = function (a) { return Math.log(Math.tan(Math.PI / 4 + a * G / 2)) / G; }, M0 = (merc(5.3) + merc(-33.8)) / 2;
  var pl = function (c) { return [(c[0] - LNG0) * ESC, -(merc(c[1]) - M0) * ESC]; };
  usinas.forEach(function (u) { u.px = u.x; u.py = -u.y; });
  var doCliente = {}; usinas.forEach(function (u) { doCliente[u.uf] = 1; });
  function no(t, a, pai) { var n = document.createElementNS(NS, t); for (var k in a) n.setAttribute(k, a[k]); if (pai) pai.appendChild(n); return n; }
  var svg = no('svg', {'aria-hidden': 'true'}, el), defs = no('defs', {}, svg);
  var cel = no('pattern', {id: 'cli-celulas', width: 14, height: 14, patternUnits: 'userSpaceOnUse'}, defs);
  no('path', {d: 'M14 0H0V14', fill: 'none', stroke: 'var(--cli-mapa-celula)', 'stroke-width': 1}, cel);
  no('path', {d: 'M7 0V14', fill: 'none', stroke: 'var(--cli-mapa-celula)', 'stroke-width': .35}, cel);
  var g = no('g', {}, svg), siglas = [];
  function d(rs) { return rs.map(function (r) { return 'M' + r.map(function (c) { var p = pl(c); return p[0].toFixed(2) + ' ' + p[1].toFixed(2); }).join('L') + 'Z'; }).join(''); }
  no('path', {d: d(geo.viz), 'class': 'viz'}, g);
  geo.ufs.slice().sort(function (a, b) { return (doCliente[a.s] || 0) - (doCliente[b.s] || 0); }).forEach(function (u) {
    var c = !!doCliente[u.s], cam = d(u.r); no('path', {d: cam, 'class': 'uf' + (c ? ' uf-c' : '')}, g); if (c) no('path', {d: cam, 'class': 'cel'}, g);
    var maior = u.r.reduce(function (m, r) { return r.length > m.length ? r : m; }, u.r[0]), a = 0, cx = 0, cy = 0;
    for (var i = 0; i < maior.length - 1; i++) { var p = pl(maior[i]), q = pl(maior[i + 1]), k = p[0] * q[1] - q[0] * p[1]; a += k; cx += (p[0] + q[0]) * k; cy += (p[1] + q[1]) * k; }
    var s = document.createElement('span'); s.className = 'cli-mapa-uf' + (c ? ' cli-mapa-uf--c' : ''); s.textContent = c ? NOMES[u.s] : u.s; el.appendChild(s);
    siglas.push({x: cx / (3 * a), y: cy / (3 * a), el: s, c: c, r: maior.map(pl)});
  });
  var camada = document.createElement('div'); el.appendChild(camada);
  var dica = document.createElement('div'); dica.className = 'cli-mapa-dica'; dica.hidden = true; el.appendChild(dica);
  var z = document.createElement('div'); z.className = 'cli-mapa-zoom';
  z.innerHTML = '<button type="button" data-z="1" aria-label="Aproximar" title="Aproximar"><i class="ph ph-plus"></i></button><button type="button" data-z="-1" aria-label="Afastar" title="Afastar"><i class="ph ph-minus"></i></button><button type="button" data-z="0" aria-label="Ver todas as usinas" title="Ver todas as usinas"><i class="ph ph-corners-out"></i></button>'; el.appendChild(z);
  var v = {cx: 0, cy: 0, k: 1}, base = 1, sel = null, W = 0, H = 0;
  function encaixar(us) {
    W = el.clientWidth; H = el.clientHeight; us = us || usinas; var xs = us.map(function (u) { return u.px; }), ys = us.map(function (u) { return u.py; });
    var x0 = Math.min.apply(0, xs), x1 = Math.max.apply(0, xs), y0 = Math.min.apply(0, ys), y1 = Math.max.apply(0, ys);
    v.cx = (x0 + x1) / 2; v.cy = (y0 + y1) / 2; v.k = Math.min((W - 260) / Math.max(x1 - x0, us === usinas ? 62 : 12), (H - 96) / Math.max(y1 - y0, us === usinas ? 40 : 8)); if (us === usinas) base = v.k;
  }
  function tela(x, y) { return [(x - v.cx) * v.k + W / 2, (y - v.cy) * v.k + H / 2]; }
  function caixa(m) { var c = Math.ceil(Math.sqrt(m.u.length * .62)); if (m.u.length === 2) c = 2; var l = Math.ceil(m.u.length / c); m.c = c; m.w = c * 21 - 2; m.h = l * 15 - 2; return m; }
  function bate(a, b, f) { return Math.abs(a.x - b.x) < (a.w + b.w) / 2 + f && Math.abs(a.y - b.y) < (a.h + b.h) / 2 + f; }
  function desenhar() {
    g.setAttribute('transform', 'translate(' + (W / 2 - v.cx * v.k) + ' ' + (H / 2 - v.cy * v.k) + ') scale(' + v.k + ')');
    cel.setAttribute('patternTransform', 'scale(' + 1 / v.k + ')');
    camada.textContent = '';
    var ms = usinas.map(function (u) { var p = tela(u.px, u.py); return caixa({x: p[0], y: p[1], u: [u]}); });
    for (var mudou = true; mudou;) { mudou = false;
      for (var i = 0; i < ms.length && !mudou; i++) for (var j = i + 1; j < ms.length; j++) if (bate(ms[i], ms[j], 4)) {
        var a = ms[i], b = ms[j], n = a.u.length + b.u.length;
        ms[i] = caixa({x: (a.x * a.u.length + b.x * b.u.length) / n, y: (a.y * a.u.length + b.y * b.u.length) / n, u: a.u.concat(b.u)}); ms.splice(j, 1); mudou = true; break; } }
    var ocup = ms.map(function (m) { return {x: m.x, y: m.y, w: m.w + 6, h: m.h + 6}; });
    ocup.push({x: W - 28, y: 65, w: 44, h: 122});
    var peso = {critico: 0, alerta: 1, neutro: 2, ok: 3};
    ms.sort(function (a, b) { return Math.min.apply(0, a.u.map(function (u) { return peso[u.tom]; })) - Math.min.apply(0, b.u.map(function (u) { return peso[u.tom]; })); });
    ms.forEach(function (m) {
      var e = document.createElement('div'); e.className = 'cli-mesa'; e.style.cssText = 'left:' + m.x + 'px;top:' + m.y + 'px;grid-template-columns:repeat(' + m.c + ',19px)';
      m.u.sort(function (a, b) { return peso[a.tom] - peso[b.tom] || a.n.localeCompare(b.n); });
      m.u.forEach(function (u) { var b = document.createElement('button'); b.type = 'button'; b.className = 'cli-mod cli-mod--' + u.tom + (u.id === sel ? ' sel' : ''); b.dataset.id = u.id;
        b.setAttribute('aria-label', u.n + ': ' + u.st); e.appendChild(b); });
      camada.appendChild(e);
      var r = document.createElement('div'); r.className = 'cli-rot'; camada.appendChild(r);
      if (m.u.length <= 3) m.u.forEach(function (u) { var l = document.createElement('div'); l.textContent = u.n + ' '; if (u.perf) { var pf = document.createElement('span'); pf.textContent = u.perf; l.appendChild(pf); } r.appendChild(l); });
      else r.innerHTML = '<button type="button" class="cli-rot-b" title="Aproximar nestas usinas">' + m.u.length + ' usinas</button>';
      var bt = r.querySelector('.cli-rot-b'); if (bt) bt.addEventListener('click', function () { encaixar(m.u); desenhar(); });
      var w = r.offsetWidth, h = r.offsetHeight, op = [[m.x + m.w / 2 + 9 + w / 2, m.y, 'left'], [m.x - m.w / 2 - 9 - w / 2, m.y, 'right'], [m.x, m.y + m.h / 2 + 6 + h / 2, 'center'], [m.x, m.y - m.h / 2 - 6 - h / 2, 'center']];
      var ok = op.filter(function (o) { var c = {x: o[0], y: o[1], w: w, h: h}; return c.x - w / 2 > 6 && c.x + w / 2 < W - 6 && c.y - h / 2 > 6 && c.y + h / 2 < H - 6 && !ocup.some(function (q) { return bate(c, q, 1) && !(q.x === m.x && q.y === m.y); }); })[0];
      if (!ok) { r.remove(); return; }
      r.style.left = ok[0] - w / 2 + 'px'; r.style.top = ok[1] - h / 2 + 'px'; r.style.textAlign = ok[2]; ocup.push({x: ok[0], y: ok[1], w: w, h: h});
    });
    siglas.forEach(function (s) { var p = tela(s.x, s.y), w = s.el.offsetWidth || 60; var c = {x: p[0], y: p[1], w: w, h: 14};
      s.el.style.left = p[0] + 'px'; s.el.style.top = p[1] + 'px'; s.el.style.visibility = p[0] < w / 2 || p[0] > W - w / 2 || p[1] < 10 || p[1] > H - 10 || ocup.some(function (q) { return bate(c, q, 3); }) ? 'hidden' : 'visible'; });
  }
  var porId = {}; usinas.forEach(function (u) { porId[u.id] = u; });
  function aceso(id, sim) { camada.querySelectorAll('.cli-mod').forEach(function (b) { b.classList.toggle('aceso', sim && b.dataset.id === String(id)); }); }
  camada.addEventListener('mouseover', function (ev) { var b = ev.target.closest('.cli-mod'); if (!b) return; var u = porId[b.dataset.id], r = b.getBoundingClientRect(), q = el.getBoundingClientRect();
    dica.innerHTML = '<b></b><span></span>'; dica.firstChild.textContent = u.n; dica.lastChild.textContent = u.st + (u.perf ? ' · ' + u.perf + ' do esperado' : ''); dica.hidden = false;
    var x = r.left - q.left + r.width / 2 - dica.offsetWidth / 2; dica.style.left = Math.max(6, Math.min(W - dica.offsetWidth - 6, x)) + 'px'; var y = r.top - q.top - dica.offsetHeight - 9; dica.style.top = (y < 4 ? r.bottom - q.top + 9 : y) + 'px'; });
  camada.addEventListener('mouseout', function () { dica.hidden = true; });
  camada.addEventListener('click', function (ev) { var b = ev.target.closest('.cli-mod'); if (b) aoEscolher(b.dataset.id); });
  function zoom(f, x, y) { var k = Math.max(base * .6, Math.min(base * 24, v.k * f)); x = x == null ? W / 2 : x; y = y == null ? H / 2 : y;
    var mx = (x - W / 2) / v.k + v.cx, my = (y - H / 2) / v.k + v.cy; v.k = k; v.cx = mx - (x - W / 2) / k; v.cy = my - (y - H / 2) / k; desenhar(); }
  z.addEventListener('click', function (ev) { var b = ev.target.closest('button'); if (!b) return; if (b.dataset.z === '0') { encaixar(); desenhar(); } else zoom(b.dataset.z === '1' ? 1.6 : 1 / 1.6); });
  el.addEventListener('wheel', function (ev) { if (!ev.ctrlKey) return; ev.preventDefault(); var q = el.getBoundingClientRect(); zoom(ev.deltaY < 0 ? 1.25 : .8, ev.clientX - q.left, ev.clientY - q.top); }, {passive: false});
  var puxa = null;
  el.addEventListener('pointerdown', function (ev) { if (ev.target.closest('button')) return; puxa = [ev.clientX, ev.clientY, v.cx, v.cy]; el.setPointerCapture(ev.pointerId); el.classList.add('cli-mapa--arrasta'); });
  el.addEventListener('pointermove', function (ev) { if (!puxa) return; v.cx = puxa[2] - (ev.clientX - puxa[0]) / v.k; v.cy = puxa[3] - (ev.clientY - puxa[1]) / v.k; desenhar(); });
  ['pointerup', 'pointercancel'].forEach(function (e) { el.addEventListener(e, function () { puxa = null; el.classList.remove('cli-mapa--arrasta'); }); });
  new ResizeObserver(function () { if (el.clientWidth !== W || el.clientHeight !== H) { encaixar(); desenhar(); } }).observe(el);
  encaixar(); desenhar();
  return {escolher: function (id) { sel = +id; desenhar(); }, acender: aceso};
}

var el = document.getElementById('cli-mapa'), dados = document.getElementById('cli-mapa-dados');
if (!el || !dados) return;
var linha = function (id) { return document.querySelector('.vc-linha[data-vc="' + id + '"]'); };
fetch(el.dataset.geo, {credentials: 'same-origin'}).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }).then(function (geo) {
  var m = montar(el, JSON.parse(dados.textContent), geo, function (id) { var l = linha(id); if (l) l.click(); });
  document.addEventListener('cliente:usina', function (e) { m.escolher(e.detail); });
  document.querySelectorAll('.vc-linha').forEach(function (l) {
    l.addEventListener('mouseenter', function () { m.acender(l.dataset.vc, true); });
    l.addEventListener('mouseleave', function () { m.acender(l.dataset.vc, false); });
  });
  var s = document.querySelector('.vc-linha.vc-sel');
  if (s) m.escolher(s.dataset.vc);
}).catch(function () { el.closest('.cli-mapa-q').hidden = true; });      // sem o contorno, a tabela segue inteira
})();
