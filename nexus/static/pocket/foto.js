/* A foto ampliada no Nexus Pocket (27/12/2026). O zoom é o do anexo do OS Creator (static/foto-zoom.js: o toque aproxima, a pinça
   e o arrastar andam por ela); com a foto inteira, o dedo de lado passa à seguinte. O voltar do celular fecha a foto. */
(function (NP) {
  "use strict";
  var h = NP.h, caixa = null, palco, img, legenda, conta, zoom, fila = [], atual = 0;
  function montar() {
    // o foto-zoom.js escreve o nível nestes três botões: no celular quem aproxima é o dedo, e eles não entram na tela
    var barra = h("div", {}, ["menos", "ajustar", "mais"].map(function (k) { return h("button", {"data-z": k}); })), x0 = null, y0 = 0;
    img = h("img", {alt: ""}); palco = h("div", {"class": "np-foto-palco"}, img); legenda = h("p", {"class": "np-foto-legenda", role: "status"}); conta = h("span", {"class": "gc-num"});
    caixa = h("dialog", {"class": "np-foto", "aria-label": "Foto ampliada"}, h("div", {"class": "np-foto-alto"}, conta, h("button", {type: "button", "aria-label": "Fechar a foto", onclick: fechar}, NP.ico("x"))), palco,
      h("div", {"class": "np-foto-pe"}, seta("left", "Foto anterior", -1), legenda, seta("right", "Próxima foto", 1)));
    document.body.appendChild(caixa);
    zoom = window.FotoZoom.ligar({palco: palco, img: img, barra: barra});
    img.addEventListener("error", function () { if (img.getAttribute("src")) legenda.textContent = "A foto não abriu agora. Tente de novo em instantes."; });
    palco.addEventListener("pointerdown", function (e) { x0 = e.isPrimary && !zoom.perto() ? e.clientX : null; y0 = e.clientY; });
    palco.addEventListener("pointerup", function (e) {
      if (x0 == null || !e.isPrimary || zoom.perto()) return;
      var dx = e.clientX - x0; x0 = null;
      if (Math.abs(dx) > 48 && Math.abs(dx) > 1.5 * Math.abs(e.clientY - y0)) passar(dx < 0 ? 1 : -1);
    });
    caixa.addEventListener("keydown", function (e) { if (e.key === "ArrowLeft") passar(-1); else if (e.key === "ArrowRight") passar(1); else if (zoom.tecla(e.key)) e.preventDefault(); });
    caixa.addEventListener("close", function () { img.removeAttribute("src"); zoom.voltar(); });
  }
  function seta(lado, nome, n) { return h("button", {type: "button", "aria-label": nome, onclick: function () { passar(n); }}, NP.ico("caret-" + lado)); }
  function passar(n) {
    if (fila.length < 2) return;
    mostrar((atual + n + fila.length) % fila.length);
    NP.anima(img, [{opacity: 0, transform: "translateX(" + n * 40 + "px)"}, {opacity: 1, transform: "none"}], 240);
  }
  function mostrar(i) {
    var f = fila[atual = i];
    zoom.voltar(); img.removeAttribute("src"); img.src = f.tela; img.alt = f.legenda; legenda.textContent = f.legenda;
    conta.textContent = fila.length > 1 ? (i + 1) + " de " + fila.length : "";
    caixa.classList.toggle("np-foto--uma", fila.length < 2);
  }
  function fechar() { if (caixa && caixa.open) caixa.close(); }
  /* `fotos`: [{tela, legenda}]; abre na `i` */
  NP.ampliar = function (fotos, i) { if (!caixa) montar(); fila = fotos; mostrar(i); caixa.showModal(); NP.comPasso(caixa); NP.anima(palco, [{opacity: 0, transform: "scale(.96)"}, {opacity: 1, transform: "none"}], 260); };
  NP.fecharFoto = fechar;
})(window.NP);
