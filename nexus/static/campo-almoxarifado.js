/* Almoxarifado das minhas usinas (Usinas 360°, 21/12/2026): a troca das abas sem recarregar (o ?aba= no endereço, para o
   link guardado abrir na mesma), o filtro pelos números do alto, o filtro das peças (usina e busca) e o Copiar cobrança.
   Tudo na página: nada vai ao servidor. */
(function () {
  "use strict";
  var raiz = document.querySelector("[data-amx]");
  if (!raiz) return;

  function sem(s) {
    return String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
  }

  // ── as abas ──
  var campoAba = raiz.querySelector("[data-amx-aba-campo]");
  raiz.querySelectorAll("[data-amx-aba]").forEach(function (a) {
    a.addEventListener("click", function (ev) {
      ev.preventDefault();
      var aba = a.getAttribute("data-amx-aba");
      raiz.querySelectorAll("[data-amx-aba]").forEach(function (b) {
        if (b === a) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current");
      });
      raiz.querySelectorAll("[data-amx-painel]").forEach(function (p) {
        p.hidden = p.getAttribute("data-amx-painel") !== aba;
      });
      if (campoAba) campoAba.value = aba;
      var u = new URL(window.location.href);
      u.searchParams.set("aba", aba);
      window.history.replaceState(null, "", u);
    });
  });

  // ── os números do alto filtram a tabela; o mesmo número de novo mostra todas ──
  var linhas = raiz.querySelectorAll("tr[data-sit]");
  var nenhuma = raiz.querySelector("[data-amx-nenhuma]");
  var conta = raiz.querySelector("[data-amx-conta]");
  raiz.querySelectorAll("[data-amx-filtro]").forEach(function (b) {
    b.addEventListener("click", function () {
      var ligar = b.getAttribute("aria-pressed") !== "true";
      raiz.querySelectorAll("[data-amx-filtro]").forEach(function (o) { o.setAttribute("aria-pressed", "false"); });
      if (ligar) b.setAttribute("aria-pressed", "true");
      var sit = ligar ? b.getAttribute("data-amx-filtro") : "";
      var n = 0;
      linhas.forEach(function (tr) {
        var ve = !sit || tr.getAttribute("data-sit") === sit;
        tr.hidden = !ve;
        if (ve) n += 1;
      });
      if (nenhuma) nenhuma.hidden = n > 0;
      if (conta) conta.textContent = n + (n === 1 ? " usina" : " usinas");
    });
  });

  // ── o filtro das peças: a usina (digitável) e a busca pelo código ou nome ──
  var campoUsina = raiz.querySelector("[data-amx-usina]");
  var campoBusca = raiz.querySelector("[data-amx-busca]");
  var pecas = raiz.querySelectorAll("tr[data-amx-peca]");
  var nenhumaPeca = raiz.querySelector("[data-amx-nenhuma-peca]");
  var contaPecas = raiz.querySelector("[data-amx-conta-pecas]");
  function filtrarPecas() {
    var u = sem(campoUsina && campoUsina.value), q = sem(campoBusca && campoBusca.value), n = 0;
    pecas.forEach(function (tr) {
      var ve = (!u || sem(tr.getAttribute("data-usina")).indexOf(u) >= 0) &&
               (!q || sem(tr.getAttribute("data-busca")).indexOf(q) >= 0);
      tr.hidden = !ve;
      if (ve) n += 1;
    });
    if (nenhumaPeca) nenhumaPeca.hidden = n > 0 || !pecas.length;
    if (contaPecas) contaPecas.textContent = n + (n === 1 ? " linha" : " linhas");
  }
  [campoUsina, campoBusca].forEach(function (c) { if (c) c.addEventListener("input", filtrarPecas); });

  // ── o filtro "Supervisor": escolher um nome da lista envia ──
  var form = raiz.querySelector("[data-amx-form]");
  var sup = form && form.querySelector("#amx-sup");
  var nomes = [];
  try { nomes = JSON.parse((document.getElementById("amx-sups") || {}).textContent || "[]"); } catch (e) { nomes = []; }
  if (sup) {
    sup.addEventListener("input", function () {
      if (nomes.indexOf(sup.value) >= 0) form.submit();
    });
  }

  // ── o Copiar cobrança: a mensagem pronta vai para a área de transferência ──
  raiz.querySelectorAll("[data-amx-copiar]").forEach(function (b) {
    b.addEventListener("click", function () {
      var texto = b.getAttribute("data-amx-copiar"), antes = b.textContent;
      function pronto(ok) {
        b.textContent = ok ? "Copiada" : "Não copiou";
        setTimeout(function () { b.textContent = antes; }, 1800);
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(texto).then(function () { pronto(true); }, function () { pronto(false); });
      } else {
        var t = document.createElement("textarea");
        t.value = texto;
        document.body.appendChild(t);
        t.select();
        var ok = false;
        try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
        document.body.removeChild(t);
        pronto(ok);
      }
    });
  });
})();
