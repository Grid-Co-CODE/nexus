/* static/cadastro-equipamentos-resolver.js — o Resolver do kWp no "O que falta no cadastro" (30/11/2026; o "confirmar"
   das diferenças com a aba antiga saiu em 11/12/2026).

   Levi: "eu devo poder conseguir consertar esse problema pela visão de equipamentos da base. E aí ter um check de que se
   eu estou escrevendo certo, ou tipo assim, corrigir problema, aí aparece já o cardzinho ali só para eu salvar [...] algo
   intuitivo que explique o motivo e mostre exatamente o que eu tô alterando"; "só admin grava o kWp".
   O botão Resolver abre, embaixo da usina, o motivo, o check e o card (o HTML vem pronto do servidor:
   telas_equipamentos._resolver). No kWp, o check confere AO DIGITAR o valor contra a soma dos inversores (até 5%) e o
   card mostra a Potência real de antes e a que vai ficar, em MWp (o campo da ficha); fora dos 5% o card some e o check
   diz o que fazer. O Salvar manda à rota /equipamentos/resolver, que refaz a conta no servidor antes de gravar. */
(function () {
  "use strict";
  var bloco = document.getElementById("eq-virada");
  if (!bloco) return;
  // nasce recolhido (07/12/2026, Levi: "Eu quero que essa planilha aí de o que falta, ela seja recolhível"); quem o deixou
  // aberto o reencontra aberto, neste navegador (o formulário que grava recarrega a página)
  var CHAVE = "nexus.eq.conferir.aberto";
  try { if (localStorage.getItem(CHAVE) === "1") bloco.open = true; } catch (e) { /* sem o armazenamento, nasce recolhido */ }
  bloco.addEventListener("toggle", function () {
    try { localStorage.setItem(CHAVE, bloco.open ? "1" : "0"); } catch (e) { /* idem */ }
  });
  var URL_ = bloco.getAttribute("data-resolver-url");

  // "6.629,56" / "6629,56" / "6629.56" → 6629.56; "1.200" → 1200 (o ponto de milhar do pt-BR), como o servidor lê
  // "a soma dos 2 inversores", "a soma do inversor" (11/12/2026: "os 1 inversores" na Matões 100 da bancada)
  function dosInv(n) { return n == 1 ? "a soma do inversor" : "a soma dos " + n + " inversores"; }
  function num(s) {
    s = String(s || "").replace(/\s/g, "");
    if (!s) return null;
    if (s.indexOf(",") >= 0 || /^\d{1,3}(\.\d{3})+$/.test(s)) s = s.replace(/\./g, "").replace(",", ".");
    var x = Number(s);
    return isFinite(x) && x > 0 ? x : null;
  }
  function br(x, casas) {
    return x.toLocaleString("pt-BR", {minimumFractionDigits: 0, maximumFractionDigits: casas});
  }
  function conferirKwp(painel) {
    var campo = painel.querySelector("input[data-soma]");
    if (!campo) return;
    var soma = Number(campo.getAttribute("data-soma")), n = campo.getAttribute("data-n");
    var v = num(campo.value), ck = painel.querySelector(".eq-res-check"), card = painel.querySelector(".eq-res-card");
    var ok = false;
    if (v === null) {
      ck.setAttribute("data-estado", "erro");
      ck.textContent = "Escreva o kWp da usina (um número maior que zero).";
    } else {
      var d = Math.abs(v - soma) / soma * 100;
      ok = d <= 5;
      ck.setAttribute("data-estado", ok ? "ok" : "erro");
      ck.textContent = ok
        ? "Bate com " + dosInv(n) + (d >= 0.05 ? " (" + br(d, 1) + "% de diferença)" : "") + "."
        : "Fica " + br(d, 0) + "% longe " + dosInv(n).replace("a soma", "da soma") + " (" + br(soma, 2) + " kWp). Se este é o kWp certo, os "
          + "inversores estão errados: abra a usina embaixo e corrija o kWp deles primeiro.";
      var dep = painel.querySelector(".eq-res-depois");
      if (dep) dep.textContent = br(v / 1000, 6) + " MWp";
    }
    if (card) card.hidden = !ok;
  }
  function abrirOuFechar(botao, abrir) {
    var painel = document.getElementById(botao.getAttribute("aria-controls"));
    if (!painel) return;
    painel.hidden = !abrir;
    botao.setAttribute("aria-expanded", abrir ? "true" : "false");
    if (abrir) {
      conferirKwp(painel);
      var foco = painel.querySelector("input[data-soma]") || painel.querySelector("[data-res-acao]");
      if (foco) foco.focus();
    }
  }
  function avisar(painel, texto, estado) {
    var p = painel.querySelector(".eq-res-volta");
    p.textContent = texto;
    p.setAttribute("data-estado", estado);
    p.hidden = false;
  }
  function gravar(botao) {
    var painel = botao.closest(".eq-res"), acao = botao.getAttribute("data-res-acao");
    var corpo = {usina: painel.getAttribute("data-usina"), tema: painel.getAttribute("data-tema"),
                 chave: painel.getAttribute("data-chave"), acao: acao};
    if (acao === "kwp") {
      var campo = painel.querySelector("input[data-soma]");
      corpo.kwp = campo ? campo.value : "";
    }
    botao.disabled = true;
    var texto = botao.textContent, fim = window.eqCarregando ? window.eqCarregando(acao === "kwp" ? "Salvando o kWp no Registro mestre…" : "Confirmando…") : function () {};
    botao.textContent = acao === "kwp" ? "Salvando…" : "Confirmando…";
    fetch(URL_, {method: "POST", credentials: "same-origin",
                 headers: {"Content-Type": "application/json", "Accept": "application/json"},
                 body: JSON.stringify(corpo)})
      .then(function (r) { return r.json().catch(function () { return {ok: false, erro: "Resposta inesperada (" + r.status + ")."}; }); })
      .then(function (j) {
        if (!j.ok) throw new Error(j.erro || "Não gravou.");
        // resolvida: o card sai, a usina fica marcada até a tela ser recarregada (e some da lista na próxima)
        var card = painel.querySelector(".eq-res-card");
        if (card) card.hidden = true;
        Array.prototype.forEach.call(painel.querySelectorAll("input"), function (i) { i.disabled = true; });
        avisar(painel, j.aviso, "ok");
        var li = painel.closest("li");
        if (li) li.classList.add("eq-tema-resolvida");
        var abre = li && li.querySelector(".eq-res-abrir");
        if (abre) abre.hidden = true;
      })
      .catch(function (e) {
        avisar(painel, e.message, "erro");
        botao.disabled = false;
        botao.textContent = texto;
      })
      .then(fim);
  }

  bloco.addEventListener("click", function (ev) {
    var b = ev.target.closest("button");
    if (!b || !bloco.contains(b)) return;
    if (b.classList.contains("eq-res-abrir")) { abrirOuFechar(b, b.getAttribute("aria-expanded") !== "true"); return; }
    if (b.hasAttribute("data-res-cancelar")) {
      var painel = b.closest(".eq-res"), abre = painel && bloco.querySelector('[aria-controls="' + painel.id + '"]');
      if (abre) { abrirOuFechar(abre, false); abre.focus(); }
      return;
    }
    if (b.hasAttribute("data-res-acao") && !b.disabled) gravar(b);
  });
  bloco.addEventListener("input", function (ev) {
    var painel = ev.target.closest && ev.target.closest(".eq-res");
    if (painel && ev.target.hasAttribute("data-soma")) conferirKwp(painel);
  });
  bloco.addEventListener("keydown", function (ev) {        // o Enter no campo do kWp salva, se o check está verde
    if (ev.key !== "Enter" || !ev.target.hasAttribute || !ev.target.hasAttribute("data-soma")) return;
    ev.preventDefault();
    var painel = ev.target.closest(".eq-res"), card = painel && painel.querySelector(".eq-res-card");
    var b = card && !card.hidden && card.querySelector("[data-res-acao]");
    if (b && !b.disabled) gravar(b);
  });
})();
