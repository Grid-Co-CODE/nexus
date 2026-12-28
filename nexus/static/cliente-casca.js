/* A casca do cliente entre uma tela e outra (23/12/2026, Levi: "quando estiver carregando, aparece o logo da grid"): no clique
   do menu, o símbolo da Grid ocupa o lugar do conteúdo até a próxima página pintar, com o menu parado onde está. Quem volta ao
   Início deixa dito de que tela veio, para o menu de lá virar cartões a partir dela (static/cliente-inicio.js). */
(function () {
  "use strict";
  var caixa = document.getElementById("cli-carrega"), menu = document.querySelector(".menu"), topo = document.querySelector(".topo"), espera = 0, limite = 0;
  function esconder() { clearTimeout(espera); clearTimeout(limite); if (caixa) caixa.hidden = true; }
  // `ms`: a página que chega antes disso troca direto, sem piscar o símbolo; `desistir`: a página que não veio em 20 s (ou o
  // Esc) devolve a tela
  function mostrar(ms, desistir) {
    esconder(); if (!caixa) return null;
    function agora() {
      caixa.style.left = (innerWidth > 820 ? menu.offsetWidth : 0) + "px"; caixa.style.top = topo.offsetHeight + "px"; caixa.hidden = false;
      limite = setTimeout(function () { esconder(); if (desistir) desistir(); }, 20000);
    }
    if (ms) espera = setTimeout(agora, ms); else agora();
    return caixa;
  }
  window.NexusCarrega = {mostrar: mostrar, esconder: esconder};
  function guardar(k, v) { try { sessionStorage.setItem(k, v); } catch (e) {} }

  var inicio = document.querySelector('.cli-menu-item[title="Início"]'), noInicio = !!document.getElementById("ini");
  document.addEventListener("click", function (ev) {
    var a = ev.target.closest("a[href]");
    if (!a || noInicio || ev.defaultPrevented || ev.button || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey || a.target) return;
    var marca = a.classList.contains("marca"), item = a.closest(".cli-itens"); if (!marca && !item) return;
    if (inicio && (marca || a === inicio)) guardar("nexus.cli.de", location.pathname);
    mostrar(120);
  });
  addEventListener("pageshow", function (ev) { if (ev.persisted) esconder(); });
  // quem sai (do modo cliente ou da conta) vê a abertura na próxima entrada
  function esquecer() { try { Object.keys(sessionStorage).forEach(function (k) { if (k.indexOf("nexus.cli.") === 0) sessionStorage.removeItem(k); }); } catch (e) {} }
  document.querySelectorAll('form[action$="' + nexusRota("/t/base/modo-cliente/sair") + '"]').forEach(function (f) { f.addEventListener("submit", esquecer); });
  document.querySelectorAll(".conta-topo a.sair").forEach(function (a) { a.addEventListener("click", esquecer); });
})();
