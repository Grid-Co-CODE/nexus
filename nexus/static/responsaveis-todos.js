/* static/responsaveis-todos.js — a tabela de todos os responsáveis (Visão do responsável, 23/12/2026).
   A conta é a do servidor: a busca e o Cliente pedem a página de novo e só os pedaços [data-rs-parte] são trocados, sem
   recarregar e sem perder a ordem escolhida. Se o pedido falhar, o navegador vai ao endereço, como sempre foi. */
(function () {
  "use strict";
  var tela = document.querySelector("[data-rs]"), form = tela && tela.querySelector("form[data-fo]");
  if (!form) return;
  var pedido = 0, espera, ordem = {col: "meta", desc: false}, sem = "*";

  function endereco() {
    var u = new URL(form.action, location.href);
    u.search = "";
    new FormData(form).forEach(function (v, k) { v = String(v).trim(); if (v && v !== sem) u.searchParams.set(k, v); });
    return u;
  }
  function partes(raiz) { return raiz.querySelectorAll("[data-rs-parte]"); }
  function coluna(nome) { return tela.querySelector('th[data-col="' + nome + '"]'); }

  // o número do alto que ordena leva o traço verde enquanto a tabela está na ordem dele
  function marcar() {
    tela.querySelectorAll("[data-acao]").forEach(function (b) {
      if (b.getAttribute("data-acao") === ordem.col) b.setAttribute("aria-current", "true"); else b.removeAttribute("aria-current");
    });
  }
  function trocar() {
    // escolher um responsável é abrir o Painel dele
    if (form.elements.responsavel.value !== sem) { location.href = endereco().href; return; }
    var u = endereco(), meu = ++pedido;
    partes(tela).forEach(function (p) { p.setAttribute("aria-busy", "true"); });
    fetch(u.href, {credentials: "same-origin", headers: {"X-Requested-With": "fetch"}}).then(function (r) {
      if (!r.ok || r.redirected) throw new Error("fora");
      return r.text();
    }).then(function (html) {
      if (meu !== pedido) return;                          // outra letra foi digitada no meio
      var novas = partes(new DOMParser().parseFromString(html, "text/html")), velhas = partes(tela);
      if (!novas.length || novas.length !== velhas.length) throw new Error("fora");
      velhas.forEach(function (v, i) { v.replaceWith(document.adoptNode(novas[i])); });
      history.replaceState(history.state, "", u.pathname + u.search);
      NexusOrdenar(tela);
      var th = coluna(ordem.col);
      if (th && th._ordenar) th._ordenar(ordem.desc);
      marcar();
    }).catch(function () { if (meu === pedido) location.href = u.href; });
  }

  function paradas(quem) {
    var lista = tela.querySelector("template[data-rs-lista]"), dlg = document.getElementById("cr-modal");
    var corpo = dlg.querySelector(".cr-modal-corpo"), h = lista.content.cloneNode(true), n = 0;
    h.querySelectorAll("li").forEach(function (li) { if (quem && li.getAttribute("data-r") !== quem) li.remove(); else n++; });
    h.querySelector("h2").textContent = (quem || "Todos os responsáveis") + ": " + n + (n === 1 ? " parada" : " paradas");
    corpo.innerHTML = "";
    corpo.appendChild(h);
    if (!dlg.open) dlg.showModal();
  }

  tela.addEventListener("click", function (ev) {
    var b = ev.target.closest("[data-rs-paradas],[data-acao]");
    if (!b) return;
    if (b.hasAttribute("data-rs-paradas")) return paradas(b.getAttribute("data-rs-paradas"));
    var acao = b.getAttribute("data-acao"), th = coluna(acao);
    if (acao === "paradas") { if (tela.querySelector("[data-rs-paradas]")) paradas(""); }
    else if (th && th._ordenar) th._ordenar(acao !== "meta");        // a pior meta é a menor; no resto, o maior número
  });
  tela.addEventListener("ordenada", function (ev) {
    var th = ev.target.querySelector("th[aria-sort]");
    ordem = {col: th.getAttribute("data-col"), desc: th.getAttribute("aria-sort") === "descending"};
    marcar();
  });
  form.addEventListener("submit", function (ev) { ev.preventDefault(); clearTimeout(espera); trocar(); });
  form.addEventListener("change", function (ev) { if (ev.target.name !== "q") trocar(); });
  form.addEventListener("input", function (ev) {
    if (ev.target.name !== "q") return;
    clearTimeout(espera);
    espera = setTimeout(trocar, 250);
  });
})();
