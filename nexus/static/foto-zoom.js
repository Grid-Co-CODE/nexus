/* O zoom da foto ampliada (23/12/2026, Levi: "ao abrir a foto, eu quero conseguir dar zoom, que nem eu dou quando eu abro
   o anexo lá do OS Creator Web"). As MESMAS regras do visor do card da OS (os_acoes.js, 16/12/2026): o clique aproxima
   2,5x no ponto clicado e outro clique volta à foto inteira; aproximada, arrasta-se para andar; a roda do mouse, a pinça
   no celular, o - e o + da barra e as teclas + - 0. A conta é cópia da de lá, porque o os_acoes.js inteiro (o card da OS)
   não entra nestas telas; o tests/test_ronda_foto_zoom_2312.py compara as duas. 100% é a foto inteira na tela.
   Uso: var zoom = FotoZoom.ligar({palco, img, barra}); zoom.voltar(), zoom.tecla(k), zoom.perto(), zoom.arrastou(). */
(function () {
  'use strict';
  var CLIQUE = 2.5, MAX = 6, PASSOS = [1, 1.5, 2, 2.5, 3, 4, 6];
  function limite(v, a, b) { return Math.min(b, Math.max(a, v)); }
  // a foto aproximada anda no máximo até a borda dela encostar na da caixa: nunca sobra um buraco escuro de um lado
  function prender(z, foto, caixa) {
    var sx = Math.max(0, (foto.w * z.s - caixa.w) / 2), sy = Math.max(0, (foto.h * z.s - caixa.h) / 2);
    return {s: z.s, x: limite(z.x, -sx, sx) || 0, y: limite(z.y, -sy, sy) || 0};
  }
  // nova escala com o ponto (px, py), medido do centro da caixa, parado embaixo do cursor ou do dedo
  function noPonto(z, s, px, py, foto, caixa) {
    s = limite(s, 1, MAX);
    return prender({s: s, x: px - s * (px - z.x) / z.s, y: py - s * (py - z.y) / z.s}, foto, caixa);
  }
  function clique(z, px, py, foto, caixa) { return z.s > 1.001 ? {s: 1, x: 0, y: 0} : noPonto(z, CLIQUE, px, py, foto, caixa); }
  function passo(s, dir) {
    if (dir > 0) return PASSOS.find(function (p) { return p > s + 0.01; }) || MAX;
    return PASSOS.slice().reverse().find(function (p) { return p < s - 0.01; }) || 1;
  }

  function ligar(o) {
    var palco = o.palco, img = o.img, bt = function (k) { return o.barra.querySelector('[data-z="' + k + '"]'); };
    var menos = bt('menos'), mais = bt('mais'), nivel = bt('ajustar');
    var z = {s: 1, x: 0, y: 0}, engolir = false, dedos = new Map(), arraste = null, pinca = null;
    img.draggable = false;                              // o arrastar anda pela foto, não leva a foto para fora
    function pronta() { return img.complete && img.naturalWidth > 0; }
    function perto() { return z.s > 1.001; }
    function medidas() {
      var r = palco.getBoundingClientRect();
      return {foto: {w: img.offsetWidth, h: img.offsetHeight}, caixa: {w: r.width, h: r.height, cx: r.left + r.width / 2, cy: r.top + r.height / 2}};
    }
    function aplicar(nz) {
      z = nz;
      img.style.transform = perto() ? 'translate(' + z.x + 'px,' + z.y + 'px) scale(' + z.s + ')' : '';
      palco.classList.toggle('perto', perto());
      nivel.textContent = Math.round(z.s * 100) + '%';
      menos.disabled = !perto(); mais.disabled = z.s >= MAX - 0.001;
      img.title = perto() ? 'Arraste para andar pela foto; clique para voltar à foto inteira' : 'Clique para aproximar';
    }
    function voltar() { aplicar({s: 1, x: 0, y: 0}); }
    function ate(s, cx, cy) {                           // cx, cy: o ponto na tela; sem ponto, o centro
      if (!pronta()) return;
      var m = medidas();
      aplicar(noPonto(z, s, cx == null ? 0 : cx - m.caixa.cx, cy == null ? 0 : cy - m.caixa.cy, m.foto, m.caixa));
    }
    function dois() { var v = Array.from(dedos.values()); return {a: v[0], b: v[1], d: Math.hypot(v[0].x - v[1].x, v[0].y - v[1].y) || 1}; }
    function mover(e) {
      if (!dedos.has(e.pointerId)) return;
      dedos.set(e.pointerId, {x: e.clientX, y: e.clientY});
      var m = medidas();
      if (pinca && dedos.size >= 2) {                   // a pinça: a escala segue a distância dos dedos, no meio deles
        var p = dois(), mx = (p.a.x + p.b.x) / 2 - m.caixa.cx, my = (p.a.y + p.b.y) / 2 - m.caixa.cy;
        var nz = noPonto(pinca.z, pinca.z.s * p.d / pinca.d, pinca.mx, pinca.my, m.foto, m.caixa);
        aplicar(prender({s: nz.s, x: nz.x + mx - pinca.mx, y: nz.y + my - pinca.my}, m.foto, m.caixa));
        engolir = true; return;
      }
      if (!arraste) return;
      var dx = e.clientX - arraste.x, dy = e.clientY - arraste.y;
      if (!arraste.moveu && Math.hypot(dx, dy) < 5) return;        // tremida da mão ainda é clique
      arraste.moveu = true; engolir = true;
      if (perto()) { palco.classList.add('arrastando'); aplicar(prender({s: z.s, x: arraste.zx + dx, y: arraste.zy + dy}, m.foto, m.caixa)); }
    }
    function soltar(e) {
      dedos.delete(e.pointerId);
      if (dedos.size < 2) pinca = null;
      if (dedos.size) return;
      palco.classList.remove('arrastando'); arraste = null;
      window.removeEventListener('pointermove', mover); window.removeEventListener('pointerup', soltar); window.removeEventListener('pointercancel', soltar);
    }
    palco.addEventListener('pointerdown', function (e) {
      if (e.button !== 0 || !pronta()) return;
      if (!dedos.size) {
        engolir = false;
        window.addEventListener('pointermove', mover); window.addEventListener('pointerup', soltar); window.addEventListener('pointercancel', soltar);
      }
      dedos.set(e.pointerId, {x: e.clientX, y: e.clientY});
      if (dedos.size === 2) {
        var m = medidas(), p = dois();
        pinca = {z: z, d: p.d, mx: (p.a.x + p.b.x) / 2 - m.caixa.cx, my: (p.a.y + p.b.y) / 2 - m.caixa.cy}; arraste = null;
      } else if (dedos.size === 1) arraste = {x: e.clientX, y: e.clientY, zx: z.x, zy: z.y, moveu: false};
    });
    palco.addEventListener('wheel', function (e) {      // a roda do mouse (e o gesto do touchpad) aproxima no cursor
      if (!pronta()) return;
      e.preventDefault();
      ate(z.s * Math.exp(-e.deltaY * (e.deltaMode === 1 ? 0.05 : 0.0015)), e.clientX, e.clientY);
    }, {passive: false});
    img.addEventListener('click', function (e) {
      if (engolir || !pronta()) return;                 // o fim de um arraste ou de uma pinça não é clique
      var m = medidas(); aplicar(clique(z, e.clientX - m.caixa.cx, e.clientY - m.caixa.cy, m.foto, m.caixa));
    });
    menos.addEventListener('click', function () { ate(passo(z.s, -1)); });
    mais.addEventListener('click', function () { ate(passo(z.s, 1)); });
    nivel.addEventListener('click', voltar);
    window.addEventListener('resize', function () { if (perto() && pronta()) { var m = medidas(); aplicar(prender(z, m.foto, m.caixa)); } });
    voltar();
    return {voltar: voltar, perto: perto,
      // o clique que termina um arraste não pode fechar a foto: quem ouve o clique do fundo pergunta aqui (e limpa)
      arrastou: function () { var a = engolir; engolir = false; return a; },
      tecla: function (k) {
        if (k === '+' || k === '=') ate(passo(z.s, 1)); else if (k === '-' || k === '_') ate(passo(z.s, -1)); else if (k === '0') voltar(); else return false;
        return true;
      }};
  }
  window.FotoZoom = {prender: prender, noPonto: noPonto, clique: clique, passo: passo, ligar: ligar};
})();
