/* O campo de trackers atrás dos cartões do Nexus Pocket (27/12/2026, Levi: "pode ter uma arte atrás"): fileiras em
   perspectiva, no ângulo que um tracker teria nesta hora. Na abertura a luz vem do horizonte e cada mesa gira até o sol; depois
   a cena fica parada, sem gastar bateria. A cor é dos tokens --np-* do nexus.css, nos dois temas. */
(function (NP) {
  "use strict";
  var c = NP.el("np-campo"), g = c.getContext("2d"), L = 0, A = 0, giro = 0, cores = {}, onda = 1, sol = 0;
  // as medidas da cena, em metros: a altura do olho, a do eixo, meia mesa, o vão entre fileiras, o comprimento da mesa e o corredor
  var OLHO = 5.2, EIXO = 1.75, MEIA = 1.35, FILEIRA = 4.1, MESA = 7.2, VAO = 0.8, DEITADA = 0.92;

  function cor(n) { return getComputedStyle(document.documentElement).getPropertyValue(n).trim(); }
  function rgb(n) { var t = cor(n).replace("#", ""); return [0, 2, 4].map(function (i) { return parseInt(t.substr(i, 2), 16); }); }
  function mistura(a, b, t) { return "rgb(" + a.map(function (x, i) { return Math.round(x + (b[i] - x) * t); }).join(",") + ")"; }
  function entre01(t) { return Math.max(0, Math.min(1, t)); }
  function suave(t) { t = entre01(t); return t * t * (3 - 2 * t); }
  function medir() {
    var d = Math.min(2, window.devicePixelRatio || 1);
    L = c.clientWidth || innerWidth; A = c.clientHeight || innerHeight; c.width = L * d; c.height = A * d; g.setTransform(d, 0, 0, d, 0, 0);
    cores = {fundo: rgb("--fundo"), chao: rgb("--np-chao"), sombra: rgb("--np-painel"), luz: rgb("--np-painel-luz"), costas: rgb("--np-painel-costas"), ceu: rgb("--np-ceu"),
      linha: cor("--np-painel-linha"), poste: cor("--np-poste")};
  }
  /* quanto a mesa a `z` metros já girou: a luz chega primeiro no horizonte e corre até o olho */
  function girou(z) { var longe = 1 - entre01((Math.log(z) - Math.log(5)) / (Math.log(70) - Math.log(5))); return suave((onda * 1.5 - longe) / 0.5); }

  function desenhar() {
    if (!L) medir();
    var yh = Math.round(A * 0.235), f = Math.min(L, 560) * 0.92, desvio = L * 0.5 + Math.min(L, 560) * 0.12, ar = suave(onda * 2);
    function px(x, z) { return desvio + f * x / z; }
    function py(y, z) { return yh + f * (OLHO - y) / z; }
    g.clearRect(0, 0, L, A);
    var ceu = g.createLinearGradient(0, 0, 0, yh), nevoa = cores.ceu.join(",");
    ceu.addColorStop(0, "rgba(" + nevoa + ",0)"); ceu.addColorStop(1, "rgba(" + nevoa + "," + 0.9 * ar + ")");
    g.fillStyle = ceu; g.fillRect(0, 0, L, yh);
    // a neblina: o chão nasce na cor do céu e escurece ao chegar perto, sem risco no horizonte
    var terra = cores.fundo.map(function (x, i) { return x + (cores.chao[i] - x) * ar; }), chao = g.createLinearGradient(0, yh, 0, yh + A * 0.2);
    chao.addColorStop(0, mistura(terra, cores.ceu, 0.9 * ar)); chao.addColorStop(0.35, mistura(terra, cores.ceu, 0.42 * ar)); chao.addColorStop(1, mistura(terra, terra, 0));
    g.fillStyle = chao; g.fillRect(0, yh, L, A - yh);
    var lados = Math.ceil(L / Math.min(L, 560) * 9);
    for (var z = 78; z > 3.6; z -= MESA + VAO) {                     // do fundo para a frente: a de perto cobre a de longe
      var z2 = z + MESA, t = girou(z), ang = DEITADA + (sol - DEITADA) * t, cs = MEIA * Math.cos(ang), sn = MEIA * Math.sin(ang), neblina = entre01((z - 14) / 60);
      for (var k = -lados; k <= lados; k++) {
        var x = k * FILEIRA + 1.2;
        if (Math.max(px(x + 3, z2), px(x + 3, z)) < -40 || Math.min(px(x - 3, z2), px(x - 3, z)) > L + 40) continue;
        // o tracker olha para o leste (a direita): o lado direito desce
        var a = [px(x - cs, z), py(EIXO + sn, z)], b = [px(x + cs, z), py(EIXO - sn, z)], d = [px(x + cs, z2), py(EIXO - sn, z2)], e = [px(x - cs, z2), py(EIXO + sn, z2)];
        var frente = (b[0] - a[0]) * (d[1] - a[1]) - (b[1] - a[1]) * (d[0] - a[0]) < 0;
        if (z < 30 && t > 0) {
          g.globalAlpha = t; g.strokeStyle = cores.poste; g.lineWidth = Math.max(1, f * 0.09 / z);
          [z + 1.2, z2 - 1.2].forEach(function (zp) { g.beginPath(); g.moveTo(px(x, zp), py(EIXO, zp)); g.lineTo(px(x, zp), py(0, zp)); g.stroke(); });
        }
        g.fillStyle = frente ? mistura(cores.sombra, cores.luz, t * (0.42 + 0.58 * (1 - neblina * 0.7))) : mistura(cores.costas, cores.sombra, 0.25 * t);
        g.globalAlpha = Math.min(1, t * 1.6) * (1 - neblina * 0.55);
        g.beginPath(); g.moveTo(a[0], a[1]); g.lineTo(b[0], b[1]); g.lineTo(d[0], d[1]); g.lineTo(e[0], e[1]); g.closePath(); g.fill();
        if (frente && z < 40) {                                      // os módulos da mesa
          g.strokeStyle = cores.linha; g.lineWidth = 0.7;
          for (var m = 1; m < 6; m++) { var zm = z + MESA * m / 6; g.beginPath(); g.moveTo(px(x - cs, zm), py(EIXO + sn, zm)); g.lineTo(px(x + cs, zm), py(EIXO - sn, zm)); g.stroke(); }
          g.beginPath(); g.moveTo(px(x, z), py(EIXO, z)); g.lineTo(px(x, z2), py(EIXO, z2)); g.stroke();
        }
        g.globalAlpha = 1;
      }
    }
  }
  /* 6h olha para o leste, 12h deitado, 18h para o oeste; à noite, deitado */
  function hora(min) { var x = min / 60; sol = x < 5.5 || x > 18.5 ? 0 : Math.max(-0.96, Math.min(0.96, (12 - x) / 6 * 1.35)); }
  NP.campo = {
    apagar: function () { cancelAnimationFrame(giro); onda = 0; medir(); desenhar(); },
    acender: function (ms, atraso) {
      var de = performance.now() + (atraso || 0); cancelAnimationFrame(giro); hora(NP.minutoDeHoje());
      (function volta() { onda = entre01((performance.now() - de) / ms); desenhar(); if (onda < 1) giro = requestAnimationFrame(volta); })();
    },
    parado: function () { cancelAnimationFrame(giro); hora(NP.minutoDeHoje()); onda = 1; medir(); desenhar(); }
  };
  function devolta() { if (document.documentElement.classList.contains("np-casa") && onda === 1) NP.campo.parado(); }
  addEventListener("resize", devolta);
  new MutationObserver(devolta).observe(document.documentElement, {attributes: true, attributeFilter: ["data-tema", "data-paleta"]});      // o tema troca pelo menu da conta
})(window.NP);
