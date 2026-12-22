/* As colunas que ordenam, nas tabelas do Almoxarifado (22/12/2026; o mockup do PCM: "colunas ordenáveis"). O clique no nome da
   coluna ordena; de novo, inverte. Só muda a ordem das linhas na página: o filtro (filtro-local.js), que mostra e esconde,
   segue valendo.

   A tabela:   <table data-ordenar>; a coluna, <th data-ord> (ou data-ord="desc": a primeira ordem é do maior para o menor).
   O valor:    o data-ov da célula, quando o texto não serve (o número com barra, a data dd/mm/aaaa, o selo); sem ele, o texto.
               Vazio vai sempre para o fim, nas duas ordens.
   As linhas:  cada <tbody class="alm-linha"> inteiro (a linha e a das peças, que abre embaixo dela), ou cada <tr data-fl-linha>.
   Sem JavaScript a tabela fica na ordem em que veio. */
(function () {
  "use strict";
  function valor(unidade, i) {
    var tr = unidade.tagName === "TBODY" ? unidade.rows[0] : unidade, c = tr.cells[i];
    if (!c || c.colSpan > 1) return "";              // o almoxarifado sem saldo ainda traz uma frase no lugar dos números
    var v = c.hasAttribute("data-ov") ? c.getAttribute("data-ov") : c.textContent.replace(/\s+/g, " ").trim();
    if (v === "" || v === "–" || v === "—") return "";
    return /^-?\d+([.,]\d+)?$/.test(v) ? parseFloat(v.replace(",", ".")) : v;
  }
  function comparar(a, b) {
    if (typeof a === "number" && typeof b === "number") return a - b;
    return String(a).localeCompare(String(b), "pt-BR", {numeric: true, sensitivity: "base"});
  }
  function ordenar(tabela, i, sentido) {
    var grupos = Array.prototype.slice.call(tabela.querySelectorAll(":scope > tbody.alm-linha"));
    var linhas = grupos.length ? grupos : Array.prototype.slice.call(tabela.querySelectorAll(":scope > tbody > tr[data-fl-linha]"));
    if (!linhas.length) return;
    var pai = linhas[0].parentNode, resto = linhas[linhas.length - 1].nextSibling;       // o "nenhuma peça" segue no fim
    linhas.map(function (l, n) { return {l: l, n: n, v: valor(l, i)}; }).sort(function (x, y) {
      if (x.v === "" || y.v === "") return x.v === y.v ? x.n - y.n : (x.v === "" ? 1 : -1);
      return sentido * comparar(x.v, y.v) || x.n - y.n;
    }).forEach(function (x) { pai.insertBefore(x.l, resto); });
    // a lista longa mostra só as primeiras: na ordem nova, as primeiras são outras
    var f = window.FiltroLocal && window.FiltroLocal[tabela.getAttribute("data-fl-grupo")];
    if (f) f.aplicar();
  }
  document.querySelectorAll("table[data-ordenar]").forEach(function (tabela) {
    var ths = Array.prototype.slice.call(tabela.tHead.rows[0].cells);
    ths.forEach(function (th, i) {
      if (!th.hasAttribute("data-ord")) return;
      var b = document.createElement("button");
      b.type = "button";
      b.className = "alm-ord";
      while (th.firstChild) b.appendChild(th.firstChild);
      th.appendChild(b);
      b.addEventListener("click", function () {
        var agora = th.getAttribute("aria-sort");
        var desce = agora ? agora === "ascending" : th.getAttribute("data-ord") === "desc";
        ths.forEach(function (o) { o.removeAttribute("aria-sort"); });
        th.setAttribute("aria-sort", desce ? "descending" : "ascending");
        ordenar(tabela, i, desce ? -1 : 1);
      });
    });
  });
})();
