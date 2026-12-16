/* ===== O mapa do Monitoramento do COS (16/12/2026): a etapa 2 do desenho do protótipo v4, aprovado pelo dono =====
   Grade | Mapa no alto da aba. Cada usina no seu lugar, na cor do cartão, todas ligadas ao COS (Fortaleza): as sub-usinas
   do mesmo lugar abrem numa espiral em volta dele, os nomes aparecem pelo zoom, e o painel de alertas lista o que não está
   gerando. Clicar na usina abre a janela dos inversores (a do Nexus).
   SÓ a aba Monitoramento. A POSIÇÃO de cada usina vem do servidor, no plano do mapa (`data-px`/`data-py` do cartão,
   nexus/cos/mapa.py): o número da coordenada nunca chega aqui. O contorno (o IBGE e os vizinhos, geografia pública) é o
   static/cos/mapa-brasil.json, lido na primeira vez que o mapa abre. Sem o GSAP, o mapa não abre e a grade fica. */
(function () {
  "use strict";
  var ESCOPO = document.querySelector(".cos-mon-v4"), RAIZ = document.documentElement;
  var corpo = document.getElementById("cos-mon-corpo"), wrap = document.getElementById("mv-mapa");
  if (!ESCOPO || !corpo || !wrap || !window.gsap || !window.Flip) { return; }
  var D = { geo: null };
  /* o plano do servidor (nexus/cos/mapa.py): x = (lng − LNG0) × ESCALA, y = (merc(lat) − M0) × ESCALA */
  var ESCALA = 20;
  function anormal(el) { var m = /\bcos-mon-u--(parada|inversor|semcom|velha)\b/.exec(el.className); return m ? m[1] : ""; }
  function cartaoDe(gid) { return corpo.querySelector('.cos-mon-u[data-gid="' + gid + '"]'); }
  function abrirInversores(gid) { var el = cartaoDe(gid); if (el && el.hasAttribute("tabindex")) { el.click(); } }
  var hhmmss = function (t) { return new Date(t).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit", second: "2-digit" }); };
  var dicaTimer = null;
  function toast(t) { var el = document.getElementById("mv-mapa-nota"); if (!el) { return; } el.textContent = t; el.hidden = false;
    clearTimeout(dicaTimer); dicaTimer = setTimeout(function () { el.hidden = true; }, 3200); }
  /* o selo "agora"/"voltou" da troca (static/cos/monitoramento-v4.js) ordena o painel: a mudança mais nova em cima */
  var selos = window.NexusCosSelos || {};
  var dlg = document.getElementById("cos-inv-dlg");
  /* ===== Grade | Mapa ===== */
  var bGrade = document.querySelector('.mv-modo [data-modo="grade"]'), bMapa = document.querySelector('.mv-modo [data-modo="mapa"]');
  function modo(m) {
    var mapa = m === "mapa";
    ESCOPO.classList.toggle("mv-modo-mapa", mapa);
    bGrade.setAttribute("aria-pressed", String(!mapa)); bMapa.setAttribute("aria-pressed", String(mapa));
    if (mapa) { mapaLigado = true; carregarContorno(); atualizarMapa(); gsap.fromTo(view, { k: .86 }, { k: view.k > .9 ? view.k : 1, duration: 1.1, ease: "expo.out" });
      gsap.fromTo("#mv-mapa", { opacity: 0, y: 12 }, { opacity: 1, y: 0, duration: .55, ease: "expo.out" }); desenhar(); }
    else { mapaLigado = false; gsap.from(corpo.querySelectorAll(".cos-mon-u, .cos-mon-at-i"), { opacity: 0, y: 14, duration: .45, ease: "expo.out", stagger: .004, clearProps: "all" }); }
  }
  bGrade.addEventListener("click", function () { modo("grade"); });
  bMapa.addEventListener("click", function () { modo("mapa"); });

  /* ===== o mapa: as usinas com as coordenadas do cadastro, cada uma na cor do cartão ===== */
  var cv = document.getElementById("mv-mapa-cv"), x2 = cv.getContext("2d"), dicaM = document.getElementById("mv-dica-mapa");
  var view = { k: 1, x: 0, y: 0, res: null }, PAN = 0, mapaLigado = false, pts = [], hoverItem = null, desenhados = [], tMapa = 0, layoutChave = "";
  /* ===== O MAPA (15/12/2026, noite). O dono: "melhora a qualidade do mapa, a distribuição das usinas (sem agrupar) e
     deixa evidente o COS no mapa".
     - O contorno vem de UMA fonte (os estados do IBGE, simplificados e embutidos no arquivo; os países vizinhos ao fundo).
       O de antes juntava o litoral de um mapa com os estados de outro, e as linhas não batiam. Projeção de Mercator, a dos
       mapas que todo mundo conhece. O fundo é desenhado uma vez por posição e reaproveitado a cada quadro.
     - Cada usina no seu ponto, sem agrupar: as que dividem o mesmo lugar (as sub-usinas de uma planta) abrem numa espiral em
       volta dele, com um raio até o centro; as vizinhas só se afastam o mínimo para não se cobrirem, presas ao lugar certo.
     - O COS é o centro da rede: a marca dele, o radar, o nome, e todas as linhas chegando nele. */
  var GRAU = Math.PI / 180;
  function merc(lat) { return Math.log(Math.tan(Math.PI / 4 + lat * GRAU / 2)) / GRAU; }
  var LNG0 = -54.4, M0 = (merc(5.3) + merc(-33.8)) / 2, COS = { lat: -3.73, lng: -38.52, nome: "COS · Centro de Operações", lugar: "Fortaleza · CE" };
  /* os anéis já em [lng, y de Mercator], em vetor plano: desenhar é só uma conta por ponto */
  function prepararAneis(rs) { return rs.map(function (r) { var a = new Float64Array(r.length * 2); r.forEach(function (c, j) { a[2 * j] = c[0]; a[2 * j + 1] = merc(c[1]); }); return a; }); }
  var UFS = [], VIZ = [], contornoPedido = false;
  function carregarContorno() {
    if (contornoPedido) { return; } contornoPedido = true;
    fetch(wrap.getAttribute("data-contorno"), { credentials: "same-origin" }).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (g) { if (g) { D.geo = g; prepararContorno(); baseChave = ""; desenhar(); } else { toast("O contorno do mapa não carregou agora."); } },
        function () { contornoPedido = false; toast("O contorno do mapa não carregou agora: abra o mapa de novo daqui a pouco."); });
  }
  function prepararContorno() {
    var G = D.geo; if (!G) { return; }
    VIZ = prepararAneis(G.viz || []);
    UFS = (G.ufs || []).map(function (u) {
      var rs = prepararAneis(u.r), maior = rs.reduce(function (m, a) { return a.length > m.length ? a : m; }, rs[0] || new Float64Array(0));
      var x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
      for (var j = 0; j < maior.length; j += 2) { x0 = Math.min(x0, maior[j]); x1 = Math.max(x1, maior[j]); y0 = Math.min(y0, maior[j + 1]); y1 = Math.max(y1, maior[j + 1]); }
      return { s: u.s, r: rs, cx: (x0 + x1) / 2, cy: (y0 + y1) / 2 };
    });
  }
  var tokCache = {};
  function tok(n) { if (!(n in tokCache)) { tokCache[n] = getComputedStyle(wrap).getPropertyValue("--" + n).trim(); } return tokCache[n]; }
  function rgb(n) { var c = tok(n); if (c.charAt(0) === "#") { var h = c.slice(1); if (h.length === 3) { h = h.replace(/./g, "$&$&"); }
      return [0, 2, 4].map(function (i) { return parseInt(h.substr(i, 2), 16); }).join(","); }
    var m = /rgba?\(([^)]+)\)/.exec(c); return m ? m[1].split(",").slice(0, 3).join(",") : "255,255,255"; }
  new MutationObserver(function () { tokCache = {}; baseChave = ""; }).observe(RAIZ, { attributes: true, attributeFilter: ["data-tema"] });
  function kwDe(txt) { var m = /([\d.,]+)\s*(MW|kW)/.exec(txt || ""); if (!m) { return 0; } var v = parseFloat(m[1].replace(/\./g, "").replace(",", ".")); return m[2] === "MW" ? v * 1000 : v; }
  function vermelho(p) { return p.estado === "parada" || p.estado === "inversor"; }
  var semLugar = 0;
  function atualizarMapa() {
    var vistos = {};
    pts = []; semLugar = 0;
    corpo.querySelectorAll(".cos-mon-u[data-gid]").forEach(function (el, i) {
      var gid = el.getAttribute("data-gid"); if (vistos[gid]) { return; } vistos[gid] = 1;
      var px = parseFloat(el.getAttribute("data-px")), py = parseFloat(el.getAttribute("data-py")); if (isNaN(px) || isNaN(py)) { semLugar++; return; }
      var n = el.querySelector(".n"), kwEl = el.querySelector(".kw"), st = el.querySelector(".st");
      var velho = pontoDe[gid];
      var p = { gid: gid, nome: n ? n.textContent.trim() : gid, cliente: el.getAttribute("data-cliente") || "", estado: anormal(el) || "ok",
        kwTxt: kwEl ? kwEl.textContent.trim() : "", st: st ? st.textContent.replace(/agora$|voltou$/, "").trim() : "",
        lng: LNG0 + px / ESCALA, my: M0 + py / ESCALA, ph: velho ? velho.ph : (i * 2.39) % 6.28, lugar: px + "," + py };
      p.kw = kwDe(p.kwTxt);
      /* o tamanho diz a potência, sem exagero: a maior usina tem pouco mais que o dobro da menor */
      p.rb = p.estado === "ok" ? 2.4 + Math.min(2.4, Math.sqrt(p.kw) / 18) : 3.3;
      pts.push(p); pontoDe[gid] = p;
    });
    layoutChave = ""; montarPainel();
    var nota = document.getElementById("mv-mapa-fora");
    if (nota) { nota.textContent = semLugar ? semLugar + (semLugar === 1 ? " usina sem coordenada no cadastro fica" : " usinas sem coordenada no cadastro ficam") + " só na grade" : ""; nota.hidden = !semLugar; }
  }
  var pontoDe = {};
  /* o enquadramento: o Brasil inteiro na área LIVRE do mapa (sem o título em cima e sem o painel de alertas à direita);
     recolher o painel faz o mapa deslizar para o meio, sem salto */
  function reservaDireita(W) { return W >= 900 && !alertasRecolhido ? 340 : 0; }
  function quadro(W, H) {
    var res = view.res || 0, wd = Math.max(200, W - res - 48), hd = Math.max(200, H - 96);
    return { sc: Math.min(wd / 40, hd / 42.5), ox: 24 + wd / 2, oy: 72 + hd / 2 };
  }
  function proj(lat, lng, W, H) {
    var q = quadro(W, H), a = q.sc * view.k;
    return [q.ox + view.x + (lng - LNG0) * a, q.oy + view.y - (merc(lat) - M0) * a];
  }
  function projM(my, lng, W, H) {
    var q = quadro(W, H), a = q.sc * view.k;
    return [q.ox + view.x + (lng - LNG0) * a, q.oy + view.y - (my - M0) * a];
  }
  /* o fundo do mapa, numa tela à parte: só é refeito quando o mapa mexe (zoom, arraste, tamanho, tema) */
  var base = document.createElement("canvas"), bx = base.getContext("2d"), baseChave = "";
  function tracar(c, aneis, T, tol) {
    aneis.forEach(function (r) {
      var n = r.length, lx = 0, ly = 0;
      for (var j = 0; j < n; j += 2) {
        var X = T.ox + (r[j] - LNG0) * T.a, Y = T.oy - (r[j + 1] - M0) * T.a;
        if (j === 0) { c.moveTo(X, Y); lx = X; ly = Y; }
        else if (j === n - 2 || Math.abs(X - lx) + Math.abs(Y - ly) > tol) { c.lineTo(X, Y); lx = X; ly = Y; }
      }
      c.closePath();
    });
  }
  function desenharBase(W, H, dpr) {
    var ch = [view.k.toFixed(4), view.x.toFixed(1), view.y.toFixed(1), (view.res || 0).toFixed(1), W, H, dpr, RAIZ.getAttribute("data-tema") || ""].join("|");
    if (ch === baseChave) { return; } baseChave = ch;
    if (base.width !== W * dpr || base.height !== H * dpr) { base.width = W * dpr; base.height = H * dpr; }
    var c = bx; c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, W, H);
    var q = quadro(W, H), T = { a: q.sc * view.k, ox: q.ox + view.x, oy: q.oy + view.y }, tinta = rgb("tinta"), ok = rgb("ok"), claro = RAIZ.getAttribute("data-tema") === "claro";
    /* a grade de meridianos e paralelos, de 5 em 5 graus */
    c.beginPath();
    for (var lng = -85; lng <= -25; lng += 5) { var X = T.ox + (lng - LNG0) * T.a; c.moveTo(X, 0); c.lineTo(X, H); }
    for (var lat = -45; lat <= 15; lat += 5) { var Y = T.oy - (merc(lat) - M0) * T.a; c.moveTo(0, Y); c.lineTo(W, Y); }
    c.strokeStyle = "rgba(" + tinta + "," + (claro ? .06 : .04) + ")"; c.lineWidth = 1; c.stroke();
    /* os vizinhos, só para situar */
    if (VIZ.length) { c.beginPath(); tracar(c, VIZ, T, .8); c.fillStyle = "rgba(" + tinta + "," + (claro ? .045 : .03) + ")"; c.fill();
      c.strokeStyle = "rgba(" + tinta + "," + (claro ? .16 : .1) + ")"; c.lineWidth = .8; c.stroke(); }
    if (!UFS.length) { return; }
    /* o Brasil: o brilho do litoral (camadas, mais barato que sombra), a linha firme, a terra por cima (cobre a metade de
       dentro e as divisas, que viriam com brilho) e, então, as divisas finas */
    c.beginPath(); UFS.forEach(function (u) { tracar(c, u.r, T, .45); });
    c.lineJoin = "round";
    [[16, .035], [9, .07], [4.5, .16]].forEach(function (g) { c.strokeStyle = "rgba(" + ok + "," + g[1] + ")"; c.lineWidth = g[0]; c.stroke(); });
    c.strokeStyle = "rgba(" + ok + "," + (claro ? .9 : .8) + ")"; c.lineWidth = 2.2; c.stroke();
    c.fillStyle = tok("fundo"); c.fill();
    var cB = proj(-14, -52, W, H), gr = c.createRadialGradient(cB[0], cB[1], 0, cB[0], cB[1], 30 * T.a);
    gr.addColorStop(0, "rgba(" + ok + "," + (claro ? .13 : .09) + ")"); gr.addColorStop(1, "rgba(" + ok + "," + (claro ? .05 : .03) + ")");
    c.fillStyle = gr; c.fill();
    c.beginPath(); UFS.forEach(function (u) { tracar(c, u.r, T, .45); });
    c.strokeStyle = "rgba(" + tinta + "," + (claro ? .22 : .15) + ")"; c.lineWidth = .8; c.stroke();
    /* a sigla de cada estado, bem discreta */
    c.font = "600 " + Math.round(Math.min(15, 9 + T.a / 14)) + "px Poppins,sans-serif"; c.textAlign = "center"; c.textBaseline = "middle";
    c.fillStyle = "rgba(" + tinta + "," + (claro ? .28 : .2) + ")";
    UFS.forEach(function (u) { c.fillText(u.s, T.ox + (u.cx - LNG0) * T.a, T.oy - (u.cy - M0) * T.a); });
    c.textBaseline = "alphabetic";
  }
  function desenhar() {
    if (!mapaLigado) { return; }
    var W = wrap.clientWidth, H = wrap.clientHeight, dpr = Math.min(2, devicePixelRatio || 1);
    if (cv.width !== W * dpr || cv.height !== H * dpr) { cv.width = W * dpr; cv.height = H * dpr; }
    var alvoRes = reservaDireita(W); view.res = view.res == null ? alvoRes : view.res + (alvoRes - view.res) * .14;
    if (Math.abs(alvoRes - view.res) < .4) { view.res = alvoRes; }
    desenharBase(W, H, dpr);
    x2.setTransform(1, 0, 0, 1, 0, 0); x2.clearRect(0, 0, cv.width, cv.height); x2.drawImage(base, 0, 0);
    x2.setTransform(dpr, 0, 0, dpr, 0, 0); tMapa += .016;
    var ok = rgb("ok"), am = rgb("alerta"), rd = rgb("critico"), linhaRgb = rgb("tinta"), verdeRgb = rgb("verde");
    var f = proj(COS.lat, COS.lng, W, H), fx = f[0], fy = f[1];
    pts.forEach(function (p) { var q = projM(p.my, p.lng, W, H); p.sx = q[0]; p.sy = q[1]; });
    /* onde cada usina fica (só refeito quando o zoom ou o tamanho mudam; o arraste só desloca) */
    var ch = [view.k.toFixed(4), (view.res || 0).toFixed(1), W, H, pts.length].join("|");
    if (ch !== layoutChave) { layoutChave = ch; afastar(); }
    pts.forEach(function (p) { p.dx = p.sx + p.ox; p.dy = p.sy + p.oy; });
    /* as linhas até o COS: verde com fluxo, vermelho tracejado sem fluxo, amarelo tracejado sem leitura */
    pts.forEach(function (p) {
      var x = p.dx, y = p.dy, col = vermelho(p) ? rd : p.estado === "ok" ? ok : am;
      var semFluxo = p.estado === "parada" || p.estado === "semcom" || p.estado === "velha";
      var d = Math.hypot(fx - x, fy - y), cx = (x + fx) / 2, cy = Math.min(y, fy) - d * .2;
      x2.beginPath(); x2.moveTo(x, y); x2.quadraticCurveTo(cx, cy, fx, fy);
      if (semFluxo) { x2.setLineDash([3, 6]); x2.strokeStyle = "rgba(" + col + ",.38)"; x2.lineWidth = 1; }
      else { x2.setLineDash([]); x2.strokeStyle = "rgba(" + col + "," + (col === ok ? .1 : .4) + ")"; x2.lineWidth = .6 + Math.min(1, Math.sqrt(p.kw) / 45); }
      x2.stroke(); x2.setLineDash([]);
      if (semFluxo) { return; }
      var t = (tMapa * .12 + p.ph / 6.28) % 1, px = (1 - t) * (1 - t) * x + 2 * (1 - t) * t * cx + t * t * fx, py = (1 - t) * (1 - t) * y + 2 * (1 - t) * t * cy + t * t * fy;
      x2.beginPath(); x2.arc(px, py, 1.5, 0, 7); x2.fillStyle = "rgba(" + col + ",.95)"; x2.fill();
    });
    /* o lugar de verdade: com a usina afastada, um ponto pequeno no lugar e o raio até ela */
    var lugares = {};
    pts.forEach(function (p) {
      var mov = Math.hypot(p.ox, p.oy); if (mov < p.rr + 2) { return; }
      var col = vermelho(p) ? rd : p.estado === "ok" ? ok : am;
      x2.beginPath(); x2.moveTo(p.sx, p.sy); x2.lineTo(p.dx, p.dy); x2.strokeStyle = "rgba(" + col + ",.42)"; x2.lineWidth = .9; x2.stroke();
      lugares[p.lugar] = p;
    });
    Object.keys(lugares).forEach(function (k) { var p = lugares[k];
      x2.beginPath(); x2.arc(p.sx, p.sy, 2.2, 0, 7); x2.fillStyle = "rgba(" + linhaRgb + ",.75)"; x2.fill(); });
    /* o que fica por cima do mapa (o título, os botões de zoom, a legenda, o painel de alertas) é lugar ocupado: nome de
       usina não vai para baixo dele */
    var caixas = [], rw = wrap.getBoundingClientRect();
    wrap.querySelectorAll(".mv-ui").forEach(function (u) { if (!u.offsetWidth) { return; } var b = u.getBoundingClientRect();
      caixas.push({ x: b.left - rw.left - 4, y: b.top - rw.top - 4, w: b.width + 8, h: b.height + 8 }); });
    function caixaLivre(c) { return !caixas.some(function (o) { return c.x < o.x + o.w && c.x + c.w > o.x && c.y < o.y + o.h && c.y + c.h > o.y; }); }
    /* o nome de uma usina fica colado nela: tenta acima, abaixo, à direita e à esquerda; sem lugar, sobe com uma linha até
       o ponto (antes ele só subia, e ia parar longe dele, perto do nome de outra). `r` é o raio do ponto; sem `r`, a caixa
       só sobe a partir de y (o selo da parada, no alto do feixe) */
    function rotulo(txt, x, y, cor, fundo, borda, r) {
      x2.font = "600 11px Poppins,sans-serif"; var w = x2.measureText(txt).width + 14, h = 17, cands = [], k;
      if (r != null) { cands.push([x - w / 2, y - r - 4 - h], [x - w / 2, y + r + 4], [x + r + 5, y - h / 2], [x - r - 5 - w, y - h / 2]);
        for (k = 1; k <= 6; k++) { cands.push([x - w / 2, y - r - 4 - h - k * 19], [x - w / 2, y + r + 4 + k * 19]); } }
      else { for (k = 0; k < 8; k++) { cands.push([x - w / 2, y - h - k * 19]); } }
      for (var i = 0; i < cands.length; i++) {
        var c = { x: cands[i][0], y: cands[i][1], w: w, h: h }; if (!caixaLivre(c)) { continue; }
        caixas.push(c);
        if (r != null && i >= 4) { x2.beginPath(); x2.moveTo(x, y - r); x2.lineTo(x, c.y + h); x2.strokeStyle = borda; x2.lineWidth = 1; x2.stroke(); }
        x2.fillStyle = fundo; x2.beginPath(); x2.roundRect(c.x, c.y, w, h, 5); x2.fill(); x2.strokeStyle = borda; x2.lineWidth = 1; x2.stroke();
        x2.fillStyle = cor; x2.textAlign = "center"; x2.fillText(txt, c.x + w / 2, c.y + h - 5); return;
      }
    }
    /* acima de que zoom cada nome aparece: o da parada sempre; o do alerta a partir de 2x; o das que geram, de 3,4x (antes
       de 1,9x: o mapa virava uma floresta de nomes, e os nomes cobriam as usinas) */
    function mostraNome(p, sob) { return sob || vermelho(p) || (p.estado !== "ok" ? view.k >= 2 : view.k >= 3.4); }
    /* o COS: o radar que gira, as ondas, a marca e o nome; a caixa do nome é reservada antes dos nomes das usinas */
    var raio = 14 + Math.min(10, view.k * 3);
    if (x2.createConicGradient) {
      var cg = x2.createConicGradient(tMapa * 1.1, fx, fy);
      cg.addColorStop(0, "rgba(" + verdeRgb + ",.32)"); cg.addColorStop(.16, "rgba(" + verdeRgb + ",0)"); cg.addColorStop(1, "rgba(" + verdeRgb + ",0)");
      x2.beginPath(); x2.moveTo(fx, fy); x2.arc(fx, fy, raio * 2.8, 0, 7); x2.fillStyle = cg; x2.fill();
    }
    for (var k = 0; k < 3; k++) { var to = (tMapa * .32 + k / 3) % 1;
      x2.beginPath(); x2.arc(fx, fy, raio * .7 + to * raio * 2.1, 0, 7); x2.strokeStyle = "rgba(" + verdeRgb + "," + (1 - to) * .55 + ")"; x2.lineWidth = 1.4; x2.stroke(); }
    x2.beginPath(); x2.arc(fx, fy, raio * 2.8, 0, 7); x2.strokeStyle = "rgba(" + verdeRgb + ",.16)"; x2.lineWidth = 1; x2.setLineDash([2, 5]); x2.stroke(); x2.setLineDash([]);
    var bw = 38, bh = 24;
    x2.save(); x2.shadowColor = "rgba(" + verdeRgb + ",.9)"; x2.shadowBlur = 22;
    x2.beginPath(); x2.roundRect(fx - bw / 2, fy - bh / 2, bw, bh, 7); x2.fillStyle = tok("verde"); x2.fill(); x2.restore();
    x2.beginPath(); x2.roundRect(fx - bw / 2, fy - bh / 2, bw, bh, 7); x2.strokeStyle = "rgba(255,255,255,.35)"; x2.lineWidth = 1; x2.stroke();
    x2.fillStyle = tok("sobre-verde"); x2.font = "800 11.5px Poppins,sans-serif"; x2.textAlign = "center"; x2.fillText("COS", fx, fy + 4);
    x2.font = "700 12.5px Poppins,sans-serif"; var w1 = x2.measureText(COS.nome).width;
    x2.font = "500 11px Poppins,sans-serif"; var sub = COS.lugar + " · " + pts.length + " usinas no mapa", w2 = x2.measureText(sub).width;
    /* o nome fica acima da marca, no mar ao norte de Fortaleza: à direita ele caía debaixo do painel de alertas */
    var lw = Math.max(w1, w2) + 22, lh = 40, lx = Math.max(8, Math.min(W - (view.res || 0) - 16 - lw, fx - lw / 2)), ly = fy - bh / 2 - 16 - lh;
    caixas.push({ x: Math.min(lx, fx - bw / 2) - 4, y: ly - 4, w: Math.max(lx + lw, fx + bw / 2) - Math.min(lx, fx - bw / 2) + 8, h: fy + bh / 2 - ly + 8 });
    x2.beginPath(); x2.moveTo(fx, fy - bh / 2); x2.lineTo(fx, ly + lh); x2.strokeStyle = "rgba(" + verdeRgb + ",.6)"; x2.lineWidth = 1; x2.stroke();
    x2.beginPath(); x2.roundRect(lx, ly, lw, lh, 9); x2.fillStyle = tok("mv-flutua") || tok("superficie"); x2.fill();
    x2.strokeStyle = "rgba(" + verdeRgb + ",.55)"; x2.lineWidth = 1; x2.stroke();
    x2.textAlign = "left"; x2.fillStyle = tok("tinta"); x2.font = "700 12.5px Poppins,sans-serif"; x2.fillText(COS.nome, lx + 11, ly + 17);
    x2.fillStyle = tok("mudo"); x2.font = "500 11px Poppins,sans-serif"; x2.fillText(sub, lx + 11, ly + 32);
    /* as usinas: as que gerando primeiro, as em alerta por cima, as paradas por cima de todas */
    var ordem = pts.slice().sort(function (a, b) { return (vermelho(a) ? 2 : a.estado === "ok" ? 0 : 1) - (vermelho(b) ? 2 : b.estado === "ok" ? 0 : 1); });
    desenhados = ordem;
    ordem.forEach(function (p) {
      var x = p.dx, y = p.dy, sob = hoverItem === p;
      if (vermelho(p)) {
        for (var k = 0; k < 3; k++) { var t = (tMapa * .55 + p.ph + k / 3) % 1; x2.beginPath(); x2.arc(x, y, 6 + t * 24, 0, 7); x2.strokeStyle = "rgba(" + rd + "," + (1 - t) * .7 + ")"; x2.lineWidth = 2; x2.stroke(); }
        var ultimoRed = window.NexusCosUltimaParada;      /* a parada mais nova, do aviso da aba (monitoramento-v4.js) */
        if (ultimoRed && ultimoRed.gid === p.gid) {
          var feixe = x2.createLinearGradient(x, y - 150, x, y); feixe.addColorStop(0, "rgba(" + rd + ",0)"); feixe.addColorStop(1, "rgba(" + rd + ",.5)");
          x2.fillStyle = feixe; x2.beginPath(); x2.moveTo(x - 3, y); x2.lineTo(x + 3, y); x2.lineTo(x + 16, y - 150); x2.lineTo(x - 16, y - 150); x2.closePath(); x2.fill();
          rotulo((ultimoRed.tipo === "inversor" ? "INVERSOR DESLIGADO" : "PARADA") + " · " + hhmmss(ultimoRed.at), x, y - 158, tok("mv-sobre-critico"), tok("critico"), "rgba(" + rd + ",.8)");
        }
        var r = (sob ? 1.25 : 1) * p.rr, bob = Math.sin(tMapa * 3 + p.ph) * 1.4;
        x2.save(); x2.translate(x, y + bob); x2.rotate(Math.PI / 4); x2.beginPath(); x2.rect(-r * .72, -r * .72, r * 1.44, r * 1.44);
        x2.fillStyle = tok("critico"); x2.shadowColor = "rgba(" + rd + ",1)"; x2.shadowBlur = 14; x2.fill(); x2.shadowBlur = 0; x2.restore();
        x2.fillStyle = tok("mv-sobre-critico"); x2.font = "bold " + Math.round(r * 1.15) + "px Poppins,sans-serif"; x2.textAlign = "center"; x2.fillText("!", x, y + bob + r * .42);
        p.rotulo = [p.nome, x, y + bob, r];
        return;
      }
      var col = p.estado === "ok" ? ok : am, rr = sob ? p.rr * 1.5 : p.rr;
      var hg = x2.createRadialGradient(x, y, 0, x, y, rr * 3.2); hg.addColorStop(0, "rgba(" + col + ",.26)"); hg.addColorStop(1, "rgba(" + col + ",0)");
      x2.beginPath(); x2.arc(x, y, rr * 3.2, 0, 7); x2.fillStyle = hg; x2.fill();
      x2.beginPath(); x2.arc(x, y, rr, 0, 7); x2.fillStyle = "rgba(" + col + ",1)"; x2.fill();
      x2.lineWidth = 1; x2.strokeStyle = tok("fundo"); x2.stroke();
      if (rr > 3.4) { x2.beginPath(); x2.arc(x, y, rr * .36, 0, 7); x2.fillStyle = tok("fundo"); x2.fill(); }
      if (p.estado !== "ok") { var br = Math.max(3.4, rr * .62); x2.beginPath(); x2.arc(x + rr * .9, y - rr * .9, br, 0, 7); x2.fillStyle = tok("alerta"); x2.fill();
        x2.lineWidth = 1; x2.strokeStyle = tok("fundo"); x2.stroke();
        x2.fillStyle = tok("mv-sobre-alerta"); x2.font = "bold " + Math.round(br * 1.6) + "px Poppins,sans-serif"; x2.textAlign = "center"; x2.fillText("!", x + rr * .9, y - rr * .9 + br * .55); }
      p.rotulo = [p.nome, x, y, rr];
    });
    /* os nomes por último, por cima de tudo: primeiro os das paradas, então os do zoom */
    ordem.slice().reverse().sort(function (a, b) { return (b === hoverItem) - (a === hoverItem); }).forEach(function (p) { if (!p.rotulo) { return; }
      if (!mostraNome(p, hoverItem === p)) { return; }
      if (vermelho(p)) { rotulo(p.rotulo[0], p.rotulo[1], p.rotulo[2], tok("tinta"), tok("superficie-2"), "rgba(" + rd + ",.55)", p.rotulo[3]); }
      else { rotulo(p.rotulo[0], p.rotulo[1], p.rotulo[2], tok("tinta"), tok("superficie-2"), tok("linha-forte"), p.rotulo[3]); } });
    requestAnimationFrame(desenhar);
  }
  /* onde cada usina fica: as do mesmo lugar numa espiral (a do girassol, que nunca empilha), depois todas se afastam só o
     bastante para não se cobrirem, cada uma puxada de volta ao seu lugar */
  function afastar() {
    var zs = Math.min(1.75, .9 + (view.k - 1) * .28);
    pts.forEach(function (p) { p.rr = vermelho(p) ? 7.2 * Math.min(1.3, .95 + (view.k - 1) * .1) : p.rb * zs; });
    var grupos = {};
    pts.forEach(function (p) { (grupos[p.lugar] = grupos[p.lugar] || []).push(p); });
    Object.keys(grupos).forEach(function (k) {
      var g = grupos[k].sort(function (a, b) { return a.nome.localeCompare(b.nome, "pt-BR", { numeric: true }); });
      if (g.length === 1) { g[0].tx = 0; g[0].ty = 0; return; }
      var rmax = g.reduce(function (m, p) { return Math.max(m, p.rr); }, 0), c = (2 * rmax + 3) / 1.55;
      g.forEach(function (p, i) { var a = i * 2.39996 - Math.PI / 2, d = c * Math.sqrt(i + .7); p.tx = Math.cos(a) * d; p.ty = Math.sin(a) * d; });
    });
    pts.forEach(function (p) { p.ox = p.tx; p.oy = p.ty; });
    for (var it = 0; it < 60; it++) {
      var mexeu = false;
      for (var i = 0; i < pts.length; i++) { for (var j = i + 1; j < pts.length; j++) {
        var a = pts[i], b = pts[j], minD = a.rr + b.rr + 2.5;
        var dx = (b.sx + b.ox) - (a.sx + a.ox), dy = (b.sy + b.oy) - (a.sy + a.oy);
        if (Math.abs(dx) > minD || Math.abs(dy) > minD) { continue; }
        var d = Math.hypot(dx, dy);
        if (d < minD) { if (d < .01) { dx = (i % 7) - 3 || 1; dy = (j % 5) - 2 || 1; d = Math.hypot(dx, dy); }
          var e = (minD - d) / 2, ux = dx / d, uy = dy / d; a.ox -= ux * e; a.oy -= uy * e; b.ox += ux * e; b.oy += uy * e; mexeu = true; } } }
      pts.forEach(function (p) { p.ox += (p.tx - p.ox) * .08; p.oy += (p.ty - p.oy) * .08; });
      if (!mexeu && it > 2) { break; }
    }
  }
  /* arrastar, zoom, passar o mouse, clicar; o que fica por cima do mapa (painel, legenda, zoom) não mexe nele */
  var arrasto = null, moveu = false;
  wrap.addEventListener("pointerdown", function (e) { if (e.target.closest(".mv-ui")) { return; } arrasto = { x: e.clientX, y: e.clientY, vx: view.x, vy: view.y }; moveu = false; });
  addEventListener("pointermove", function (e) {
    if (arrasto) { var dx = e.clientX - arrasto.x, dy = e.clientY - arrasto.y; if (Math.abs(dx) + Math.abs(dy) > 4) { moveu = true; } view.x = arrasto.vx + dx; view.y = arrasto.vy + dy; return; }
    if (!mapaLigado || (e.target.closest && e.target.closest(".mv-ui"))) { return; }
    var r = wrap.getBoundingClientRect(), mx = e.clientX - r.left, my = e.clientY - r.top, melhor = 1e9; hoverItem = null;
    desenhados.forEach(function (p) { var d = Math.hypot(p.dx - mx, p.dy - my); if (d < Math.max(9, p.rr + 4) && d < melhor) { melhor = d; hoverItem = p; } });
    if (hoverItem) {
      var p = hoverItem, cls = p.estado === "parada" || p.estado === "inversor" ? "mv-r" : p.estado === "ok" ? "" : "mv-a";
      dicaM.innerHTML = "<b></b> · <span></span><br>" + (cls ? '<span class="' + cls + '"></span>' : '<span class="mv-m"></span>');
      dicaM.querySelector("b").textContent = p.nome; dicaM.children[1].textContent = p.cliente;
      dicaM.lastChild.textContent = cls ? p.st : p.kwTxt + " · " + p.st;
      dicaM.style.left = p.dx + "px"; dicaM.style.top = p.dy + "px"; gsap.to(dicaM, { opacity: 1, duration: .15 }); wrap.style.cursor = "pointer";
    } else { gsap.to(dicaM, { opacity: 0, duration: .15 }); wrap.style.cursor = "grab"; }
  });
  addEventListener("pointerup", function () { arrasto = null; });
  wrap.addEventListener("click", function (e) { if (e.target.closest(".mv-ui")) { return; } if (!moveu && hoverItem) { abrirInversores(hoverItem.gid); } });
  wrap.addEventListener("wheel", function (e) { if (e.target.closest(".mv-ui")) { return; } e.preventDefault();
    gsap.to(view, { k: Math.max(.8, Math.min(6, view.k * (e.deltaY < 0 ? 1.14 : .88))), duration: .45, ease: "power3.out" }); }, { passive: false });
  document.getElementById("mv-zin").onclick = function () { gsap.to(view, { k: Math.min(6, view.k * 1.35), duration: .55, ease: "expo.out" }); };
  document.getElementById("mv-zout").onclick = function () { gsap.to(view, { k: Math.max(.8, view.k / 1.35), duration: .55, ease: "expo.out" }); };
  document.getElementById("mv-zcasa").onclick = function () { gsap.to(view, { k: 1, x: PAN, y: 0, duration: .8, ease: "expo.out" }); };
  function verNoMapa(gid) {
    if (dlg && dlg.open) { dlg.close(); }
    if (!mapaLigado) { modo("mapa"); }
    setTimeout(function () {
      var p = pontoDe[gid], W = wrap.clientWidth, H = wrap.clientHeight, nk = Math.max(2.6, view.k), q = quadro(W, H), meio = (W - (view.res || 0)) / 2;
      if (!p || p.sx == null) { toast("Esta usina não tem coordenada no cadastro do Nexus."); return; }
      wrap.scrollIntoView({ behavior: "smooth", block: "center" });
      gsap.to(view, { k: nk, x: meio - q.ox - (p.sx - q.ox - view.x) * (nk / view.k), y: H / 2 + 20 - q.oy - (p.sy - q.oy - view.y) * (nk / view.k), duration: 1.15, ease: "expo.out" });
      hoverItem = p;
    }, 80);
  }

  /* ── o painel de alertas do mapa: por grupo, na ordem do Nexus ── */
  var GRUPOS = [["parada", "Parada", "red"], ["inversor", "Inversor desligado", "red"], ["semcom", "Sem comunicação", "amb"], ["velha", "Sem leitura nova", "amb"]];
  var fechados = {}, alertasRecolhido = false, selecionada = null;
  function montarPainel() {
    var el = document.getElementById("mv-alertas"), antesP = mapaLigado && !alertasRecolhido ? Flip.getState("#mv-alertas li") : null;
    var lista = pts.filter(function (p) { return p.estado !== "ok"; }), red = lista.filter(function (p) { return p.estado === "parada" || p.estado === "inversor"; }).length;
    el.classList.toggle("mv-red", red > 0); el.classList.toggle("mv-amb", !red && lista.length > 0); el.classList.toggle("mv-recolhido", alertasRecolhido);
    var agora = Date.now();
    var html = '<div class="mv-cab"><b>Alertas</b><span class="mv-tot">' + (lista.length ? lista.length + (lista.length === 1 ? " usina" : " usinas") : "nenhuma usina") + "</span>" +
      (red ? '<span class="mv-conta mv-red" title="parada ou inversor desligado"><i></i>' + red + "</span>" : "") +
      (lista.length - red ? '<span class="mv-conta mv-amb" title="sem comunicação ou sem leitura nova"><i></i>' + (lista.length - red) + "</span>" : "") +
      '<button type="button" class="mv-x" title="' + (alertasRecolhido ? "Abrir a lista" : "Recolher a lista") + '">' + (alertasRecolhido ? "+" : "−") + "</button></div><div class=\"mv-lista\">";
    GRUPOS.forEach(function (g) {
      var ps = lista.filter(function (p) { return p.estado === g[0]; }); if (!ps.length) { return; }
      ps.sort(function (a, b) { var sa = selos[a.gid], sb = selos[b.gid]; return (sb ? sb.ate : 0) - (sa ? sa.ate : 0) || a.nome.localeCompare(b.nome, "pt-BR"); });
      html += '<section class="mv-' + g[2] + (fechados[g[0]] ? " mv-fechado" : "") + '" data-g="' + g[0] + '"><h4 tabindex="0" role="button">' + g[1] + "<span>" + ps.length +
        '</span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg></h4><ul>';
      ps.forEach(function (p) {
        var s = selos[p.gid], novo = s && s.txt === "agora", chegou = novo && agora - (s.ate - 60000) < 2500;
        html += '<li tabindex="0" data-gid="' + p.gid + '" data-flip-id="m:' + p.gid + '" class="mv-' + g[2] + (chegou ? " mv-chegou" : "") + (selecionada === p.gid ? " mv-sel" : "") +
          '"><i class="mv-ponto"></i><div class="mv-tx"><span class="mv-nome"></span><span class="mv-sub"></span></div>' + (novo ? '<span class="mv-selo mv-' + g[2] + '">agora</span>' : "<span></span>") +
          '<button type="button" class="mv-ab">inversores</button></li>';
      });
      html += "</ul></section>";
    });
    if (!lista.length) { html += '<p class="mv-vazio">Nenhuma usina em alerta agora.</p>'; }
    el.innerHTML = html + "</div>";
    el.querySelectorAll("li[data-gid]").forEach(function (li) {
      var p = pontoDe[li.getAttribute("data-gid")];
      li.querySelector(".mv-nome").textContent = p.nome; li.querySelector(".mv-sub").textContent = p.cliente + " · " + p.st;
      li.onmouseenter = li.onfocus = function () { hoverItem = p; };
      li.onmouseleave = li.onblur = function () { if (hoverItem === p) { hoverItem = null; } };
      li.onclick = function (e) { if (e.target.closest(".mv-ab")) { abrirInversores(p.gid); return; }
        selecionada = p.gid; el.querySelectorAll("li.mv-sel").forEach(function (x) { x.classList.remove("mv-sel"); }); li.classList.add("mv-sel"); verNoMapa(p.gid); };
      li.onkeydown = function (e) { if (e.key === "Enter" && e.target === li) { e.preventDefault(); li.click(); } };
    });
    el.querySelector(".mv-x").onclick = function () { alertasRecolhido = !alertasRecolhido; montarPainel(); };
    el.querySelectorAll("h4").forEach(function (h) { h.onclick = function () { var g = h.parentNode.getAttribute("data-g"); fechados[g] = !fechados[g]; montarPainel(); };
      h.onkeydown = function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); h.click(); } }; });
    if (antesP) { Flip.from(antesP, { targets: "#mv-alertas li", duration: .42, ease: "power3.inOut",
      onEnter: function (n) { return gsap.fromTo(n, { opacity: 0, x: 16 }, { opacity: 1, x: 0, duration: .38, ease: "power3.out" }); } }); }
  }
  atualizarMapa();


  /* a troca de 30 s: o mapa acompanha o corpo novo */
  document.addEventListener("cos-mon:depois-da-troca", function () { selos = window.NexusCosSelos || selos; if (mapaLigado) { atualizarMapa(); } });
  window.NexusCosMapa = { verNoMapa: function (gid) { if (!mapaLigado) { modo("mapa"); } verNoMapa(gid); }, temPosicao: function (gid) { var el = cartaoDe(gid); return !!(el && el.hasAttribute("data-px")); } };
})();
