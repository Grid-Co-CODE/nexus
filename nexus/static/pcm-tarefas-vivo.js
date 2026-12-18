// nexus/static/pcm-tarefas-vivo.js — Tarefas e OS filtra sem recarregar a página (18/12/2026, Levi: "quando eu clico no
// KPI ou no filtro, ele atualiza a página. Eu quero que ele só filtre as informações").
// O servidor continua dono do filtro (ele conta os KPIs, a cascata e a página): o clique num KPI, numa etiqueta de filtro,
// na página ou numa semana, e o Aplicar e o Enter do painel (o evento "qf:enviar" do pcm-quadro-filtros.js), buscam a
// mesma página por trás e trocam só o topo (#tt-topo) e o miolo (#tt-corpo). O endereço muda (o Voltar do navegador
// funciona e o link copiado abre a mesma lista); a rolagem fica onde estava. Falhou a busca: segue para o endereço, como
// antes. O Voltar à programação das retiradas é um POST e continua indo ao servidor.
(function () {
  "use strict";
  var topo = document.getElementById("tt-topo"), corpo = document.getElementById("tt-corpo");
  if (!topo || !corpo || typeof fetch !== "function" || typeof DOMParser !== "function" || !window.history) return;
  var caminho = location.pathname, pedido = 0;

  function daPagina(href) {
    try { var u = new URL(href, location.href); return u.origin === location.origin && u.pathname === caminho ? u : null; }
    catch (e) { return null; }
  }
  function ir(url, empurrar) {
    var n = ++pedido;
    corpo.setAttribute("aria-busy", "true"); topo.setAttribute("aria-busy", "true");
    var aberta = document.getElementById("retiradas");
    var retAberta = !!(aberta && aberta.open);
    fetch(url, {credentials: "same-origin", headers: {"X-Requested-With": "fetch"}})
      .then(function (r) {
        if (!r.ok || r.redirected && !daPagina(r.url)) throw new Error("status " + r.status);
        return r.text();
      })
      .then(function (html) {
        if (n !== pedido) return;                                  // um clique mais novo já saiu: este perde
        var doc = new DOMParser().parseFromString(html, "text/html");
        var t = doc.getElementById("tt-topo"), c = doc.getElementById("tt-corpo");
        if (!t || !c) throw new Error("sem miolo");
        topo.innerHTML = t.innerHTML; corpo.innerHTML = c.innerHTML;
        var r = document.getElementById("retiradas");
        if (r && retAberta) r.open = true;
        if (empurrar) history.pushState({tt: 1}, "", url);
        if (doc.title) document.title = doc.title;
        if (window.qfIniciar) window.qfIniciar();
        corpo.removeAttribute("aria-busy"); topo.removeAttribute("aria-busy");
      })
      .catch(function () { if (n === pedido) location.href = url; });
  }

  document.addEventListener("click", function (e) {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var a = e.target.closest && e.target.closest("a[href]");
    if (!a || a.target || !(topo.contains(a) || corpo.contains(a))) return;
    if (!a.closest(".tt-kpis, .qf-etiquetas, .pcm-paginas, .pcm-semanas")) return;
    var u = daPagina(a.getAttribute("href"));
    if (!u) return;
    e.preventDefault();
    ir(u.pathname + u.search, true);
  });
  document.addEventListener("qf:enviar", function (e) {
    var u = e.detail && daPagina(e.detail.url);
    if (u) ir(u.pathname + u.search, true);
  });
  window.addEventListener("popstate", function () { ir(location.pathname + location.search, false); });
})();
