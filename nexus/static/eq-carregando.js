/* static/eq-carregando.js — a barra que diz o que a tela está fazendo e há quanto tempo (07/12/2026).

   Levi, em Base › Metas e equipamentos: "Sinto falta de uma barra de carregamento justificando a demora". Abrir uma usina
   (o painel vem do servidor), salvar a estrutura, gravar um formulário (ligar uma fonte, o Fracttal, a chave) e o "Ler de
   novo" levam de um a vários segundos, e a tela ficava parada sem dizer nada. Agora uma faixa no alto diz O QUE está
   acontecendo e, a partir de 2 s, quantos segundos já foram.

   `window.eqCarregando(texto)` acende e devolve a função que apaga (pode ser chamada mais de uma vez; com duas coisas ao
   mesmo tempo, a faixa fica até a última acabar). Sozinha, ela acende no envio de todo formulário POST da página (o
   texto vem de `data-carregando` do formulário, ou "Gravando…") e no clique de link com `data-carregando`. No Windows
   com "efeitos de animação" desligados (prefers-reduced-motion), a faixa não anda: o texto e os segundos bastam. */
(function () {
  "use strict";
  var faixa = document.getElementById("eq-carregando");
  if (!faixa) return;
  var txt = faixa.querySelector(".eq-carregando-texto"), t0 = 0, rel = null, abertos = 0, texto = "";

  function conta() {
    var s = Math.round((Date.now() - t0) / 1000);
    txt.textContent = texto + (s >= 2 ? " · " + s + " s" : "");
  }
  window.eqCarregando = function (t) {
    abertos++;
    texto = t || "Carregando…";
    t0 = Date.now();
    faixa.hidden = false;
    conta();
    clearInterval(rel);
    rel = setInterval(conta, 1000);
    var feito = false;
    return function () {
      if (feito) return;
      feito = true;
      abertos = Math.max(0, abertos - 1);
      if (!abertos) { faixa.hidden = true; clearInterval(rel); }
    };
  };
  // o formulário que grava recarrega a página: a faixa fica até a página nova chegar (o confirm que cancela não acende)
  document.addEventListener("submit", function (ev) {
    var f = ev.target;
    if (ev.defaultPrevented || !f || String(f.method || "").toLowerCase() !== "post") return;
    window.eqCarregando(f.getAttribute("data-carregando") || "Gravando…");
  });
  document.addEventListener("click", function (ev) {
    var a = ev.target.closest && ev.target.closest("a[data-carregando]");
    if (!a || ev.defaultPrevented || ev.button !== 0 || ev.ctrlKey || ev.metaKey || ev.shiftKey) return;
    window.eqCarregando(a.getAttribute("data-carregando"));
  });
  // voltar pelo navegador (a página vem do cache) não pode trazer a faixa acesa
  window.addEventListener("pageshow", function () { abertos = 0; faixa.hidden = true; clearInterval(rel); });
})();
