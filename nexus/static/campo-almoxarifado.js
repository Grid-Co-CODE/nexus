/* Almoxarifado das minhas usinas (Usinas 360°, 21/12/2026): a troca das abas sem recarregar (o ?aba= no endereço, para o
   link guardado abrir na mesma), o filtro pelos números do alto, o filtro das peças (usina e busca) e o Copiar cobrança.
   Tudo na página: nada vai ao servidor. As listas mostram 60 linhas por vez, com o "Mostrar mais" (22/12/2026: as peças de
   todas as usinas davam 951 linhas de uma vez, 190 mil px no celular). */
(function () {
  "use strict";
  var raiz = document.querySelector("[data-amx]");
  if (!raiz) return;

  function sem(s) {
    return String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
  }

  // ── a lista longa: as que passam no filtro, de 60 em 60. Devolve quantas passam ──
  var PASSO = 60;
  function mostrar(linhas, passa) {
    var tabela = linhas.length && linhas[0].closest("table"), ate = PASSO, mais = tabela && tabela._mais;
    if (!tabela) return 0;
    if (!mais) {
      mais = tabela._mais = document.createElement("div");
      mais.className = "fl-mais";
      mais.innerHTML = '<button type="button" class="gc-btn gc-btn--contorno"></button>';
      tabela.parentNode.parentNode.insertBefore(mais, tabela.parentNode.nextSibling);
    }
    function pintar() {
      var n = 0;
      linhas.forEach(function (tr) {
        var ve = passa(tr);
        if (ve) n += 1;
        tr.hidden = !ve || n > ate;
      });
      mais.hidden = n <= ate;
      mais.firstChild.textContent = "Mostrar mais " + Math.min(PASSO, n - ate) + " (" + ate + " de " + n + ")";
      return n;
    }
    mais.firstChild.onclick = function () { ate += PASSO; pintar(); };
    return pintar();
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
  // liga e desliga o número clicado (um só por vez) e devolve o escolhido, ou "" (todas)
  function escolher(b, atributo) {
    var ligar = b.getAttribute("aria-pressed") !== "true";
    raiz.querySelectorAll("[" + atributo + "]").forEach(function (o) { o.setAttribute("aria-pressed", "false"); });
    if (ligar) b.setAttribute("aria-pressed", "true");
    return ligar ? b.getAttribute(atributo) : "";
  }
  mostrar(linhas, function () { return true; });
  raiz.querySelectorAll("[data-amx-filtro]").forEach(function (b) {
    b.addEventListener("click", function () {
      var sit = escolher(b, "data-amx-filtro");
      var n = mostrar(linhas, function (tr) { return !sit || tr.getAttribute("data-sit") === sit; });
      if (nenhuma) nenhuma.hidden = n > 0;
      if (conta) conta.textContent = n + (n === 1 ? " usina" : " usinas");
    });
  });

  // ── o filtro das peças: o número do alto, a usina (digitável) e a busca pelo código ou nome ──
  var so = "";
  var campoUsina = raiz.querySelector("[data-amx-usina]");
  var campoBusca = raiz.querySelector("[data-amx-busca]");
  var pecas = raiz.querySelectorAll("tr[data-amx-peca]");
  var nenhumaPeca = raiz.querySelector("[data-amx-nenhuma-peca]");
  var contaPecas = raiz.querySelector("[data-amx-conta-pecas]");
  function filtrarPecas() {
    var u = sem(campoUsina && campoUsina.value), q = sem(campoBusca && campoBusca.value);
    var n = mostrar(pecas, function (tr) {
      return (!so || tr.getAttribute("data-so").split(" ").indexOf(so) >= 0) &&
             (!u || sem(tr.getAttribute("data-usina")).indexOf(u) >= 0) &&
             (!q || sem(tr.getAttribute("data-busca")).indexOf(q) >= 0);
    });
    if (nenhumaPeca) nenhumaPeca.hidden = n > 0 || !pecas.length;
    if (contaPecas) contaPecas.textContent = n + (n === 1 ? " linha" : " linhas");
  }
  if (pecas.length) filtrarPecas();
  [campoUsina, campoBusca].forEach(function (c) { if (c) c.addEventListener("input", filtrarPecas); });
  raiz.querySelectorAll("[data-amx-so]").forEach(function (b) {
    b.addEventListener("click", function () { so = escolher(b, "data-amx-so"); filtrarPecas(); });
  });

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
