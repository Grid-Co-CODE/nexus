/* static/cadastro-equipamentos-filtro.js — o filtro da lista de Base › Metas e equipamentos, na própria página (28/11/2026).

   Levi: "Por qual motivo toda vez que filtro atualiza a página novamente? é literalmente só filtrar". A lista vem inteira
   (cada <li> com `data-busca`, `data-cliente` e `data-sit`, as situações em que a usina entra), o formulário leva
   `data-fo="local"` (o filtros-os.js grava as <select> no Aplicar e dispara o `change`, sem enviar) e aqui se esconde o que
   não passa: a busca no que se digita, o cliente e a situação no Aplicar. Dentro de uma lista, qualquer um dos marcados;
   entre as listas, todas (a regra do servidor, `telas_equipamentos.contexto`). O endereço e os links que abrem cada usina
   levam o filtro de agora, para a usina abrir com a mesma lista. */
(function () {
  "use strict";
  var form = document.getElementById("eq-filtros"), itens = document.getElementById("eq-itens");
  if (!form || !itens) return;
  var conta = document.getElementById("eq-conta"), vazio = document.getElementById("eq-vazio");

  function sem(s) { return String(s || "").normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/\s+/g, " ").trim(); }
  function marcados(nome) {
    var s = form.querySelector('select[name="' + nome + '"]');
    return s ? Array.prototype.filter.call(s.options, function (o) { return o.selected && o.value; }).map(function (o) { return o.value; }) : [];
  }
  function estado() {
    var q = form.querySelector('[name="q"]');
    return { q: q ? q.value.trim() : "", cliente: marcados("cliente"), filtro: marcados("filtro") };
  }
  // os parâmetros do filtro num endereço (os outros, como a usina aberta, ficam)
  function comFiltro(href, e) {
    var u = new URL(href, location.href);
    ["q", "cliente", "filtro"].forEach(function (k) { u.searchParams.delete(k); });
    if (e.q) u.searchParams.set("q", e.q);
    e.cliente.forEach(function (v) { u.searchParams.append("cliente", v); });
    e.filtro.forEach(function (v) { u.searchParams.append("filtro", v); });
    return u.pathname + u.search + u.hash;
  }
  function aplicar() {
    var e = estado(), q = sem(e.q), n = 0;
    Array.prototype.forEach.call(itens.querySelectorAll("li[data-busca]"), function (li) {
      var sit = (li.getAttribute("data-sit") || "").split(" ");
      var passa = (!e.cliente.length || e.cliente.indexOf(li.getAttribute("data-cliente")) >= 0)
        && (!q || sem(li.getAttribute("data-busca")).indexOf(q) >= 0)
        && (!e.filtro.length || e.filtro.some(function (f) { return sit.indexOf(f) >= 0; }));
      li.hidden = !passa;
      if (passa) n++;
    });
    if (conta) conta.textContent = n;
    if (vazio) vazio.hidden = n > 0;
    try { history.replaceState(history.state, "", comFiltro(location.href, e)); } catch (x) { /* endereço fora: a lista já filtrou */ }
    // abrir uma usina (a lista e o "o que falta") mantém o filtro; os formulários que voltam para cá também
    Array.prototype.forEach.call(document.querySelectorAll("a.eq-item, .eq-temas a"), function (a) { a.setAttribute("href", comFiltro(a.getAttribute("href"), e)); });
    Array.prototype.forEach.call(document.querySelectorAll("form"), function (f) {
      if (f === form || (f.method || "").toLowerCase() !== "post") return;
      Array.prototype.forEach.call(f.querySelectorAll('input[type="hidden"][name="q"], input[type="hidden"][name="cliente"], input[type="hidden"][name="filtro"]'), function (i) { i.remove(); });
      var poe = function (k, v) { var i = document.createElement("input"); i.type = "hidden"; i.name = k; i.value = v; f.appendChild(i); };
      if (e.q) poe("q", e.q);
      e.cliente.forEach(function (v) { poe("cliente", v); });
      e.filtro.forEach(function (v) { poe("filtro", v); });
    });
  }
  form.addEventListener("submit", function (ev) { ev.preventDefault(); aplicar(); });    // o Enter na busca não recarrega
  form.addEventListener("input", function (ev) { if (ev.target && ev.target.name === "q") aplicar(); });
  form.addEventListener("change", function (ev) { if (ev.target && /^(cliente|filtro)$/.test(ev.target.name || "")) aplicar(); });
})();
