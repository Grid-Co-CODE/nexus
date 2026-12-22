/* As telas do cliente no celular (22/12/2026, Levi: "Quero uma visão de celular também, tem que ser responsivo"). Medido a
   390 px: as tabelas tinham de 640 a 1.095 px, e nas Ocorrências a coluna da usina ficava fora da vista. Na tela estreita
   cada linha vira um cartão (campo.css, .cli-cartoes); aqui ficam as duas coisas que o CSS não faz:
   - rotular: cada campo do cartão leva o nome da coluna, lido do cabeçalho da própria tabela (o `data-curto` é o nome que
     cabe em um terço da tela);
   - partes: a lista comprida abre de 30 em 30, com o "Mostrar mais". Só no celular: quem esconde é o CSS da tela estreita,
     e no computador a tabela segue inteira. */
(function () {
  "use strict";
  var PARTE = 30, cada = Array.prototype.forEach;

  function rotular(tabela) {
    var alto = tabela.tHead && tabela.tHead.rows[0];
    if (!alto) return;
    var nomes = Array.prototype.map.call(alto.cells, function (c) { return (c.dataset && c.dataset.curto) || c.textContent.trim(); });
    cada.call(tabela.tBodies, function (b) {
      cada.call(b.rows, function (r) {
        if (r.cells.length !== nomes.length) return;           // a linha dos comentários ocupa a largura toda
        cada.call(r.cells, function (c, i) {
          c.setAttribute("data-rot", nomes[i]);
          if (c.textContent.trim() === "—") c.setAttribute("data-vazio", "");     // o traço não ocupa lugar no cartão
        });
      });
    });
    tabela.classList.add("cli-cartoes--ok");
  }

  /* `itens()` = o que está passando pelos filtros agora, na ordem da tela */
  function partes(botao, itens) {
    var teto = PARTE;
    function aplicar(doComeco) {
      if (doComeco === true) teto = PARTE;
      var vis = itens(), resto = vis.length - teto;
      vis.forEach(function (e, i) { if (i >= teto) e.setAttribute("data-alem", ""); else e.removeAttribute("data-alem"); });
      botao.hidden = resto <= 0;
      if (resto > 0) botao.textContent = "Mostrar mais " + (resto > PARTE ? PARTE + " de " + resto : resto);
    }
    botao.addEventListener("click", function () { teto += PARTE; aplicar(); });
    return {
      aplicar: aplicar,
      ate: function (item) {                                    // o que chegou pelo endereço precisa estar à vista
        var i = itens().indexOf(item);
        if (i >= teto) teto = Math.ceil((i + 1) / PARTE) * PARTE;
        aplicar();
      }
    };
  }

  window.CliCelular = {rotular: rotular, partes: partes};
  if (typeof module !== "undefined" && module.exports) module.exports = window.CliCelular;
  cada.call(document.querySelectorAll("table.cli-cartoes"), rotular);
})();
