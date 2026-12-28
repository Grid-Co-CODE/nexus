/* A abertura do OS Creator (25/12/2026, Levi: "Não está aparecendo a barra de carregamento desse início. E ele só expande as
   outras abas disponíveis clicáveis só depois que carrega o início [...] Ele já é para expandir e aí já vai carregando o início
   ali por fora"). Medido no servidor: 0,3 a 1,2 s até a página da torre responder, 1,6 s até ela pintar, e mais ~1 s com a
   moldura em branco. A tela velha ficava parada nesse tempo, com os itens da torre fechados.

   São duas páginas e uma barra só:
   - na que a pessoa DEIXA (`sair`, qualquer tela do Nexus): o clique num link do OS Creator abre os itens dele no menu na
     hora, já clicáveis, e a barra toma o lugar do conteúdo;
   - na que CHEGA (`chegar`, chamada pelo oscreator/abrir.html): a barra segue do mesmo ponto até a casca do OS Creator subir na
     moldura. No Início ela vai a 100% e sai; nas outras telas a aba que abre pega esta mesma barra (`entregar`, chamada pelo
     abas.js do OS Creator) e termina com ela.
   O clique num item do menu com a casca ainda subindo espera por ela (`depois`), em vez de recarregar a página.

   A conta é a da OsCarga.barra (os_web/static/carga.js): o tempo das últimas vezes neste navegador, 90% nesse tempo, cada vez
   mais devagar daí em diante, 100% só com a tela pronta, e nunca para trás. */
(function () {
  "use strict";
  // ── as contas, sem a página (tests/test_oscreator_abertura_25_12.py) ──
  var PRIMEIRA_MS = 3000, ESPERA_S = 15, LIMITE_S = 45, VALE_MS = 60000;
  function quanto(ms, esperado) { var x = Math.max(0, ms) / esperado; return x < 1 ? 90 * x : 90 + 9 * (1 - Math.exp(1 - x)); }
  function media(antes, ms) { return Math.round(antes ? antes * 0.6 + ms * 0.4 : ms); }
  // a tela do OS Creator que um endereço abre ("historico"), ou "" (outro lugar, e o Pocket, que é uma página à parte);
  // `torre` é o começo do endereço das telas dela, com o prefixo do Nexus quando houver
  function telaDo(caminho, torre) {
    var m = String(caminho || "").indexOf(torre) === 0 && /^([a-z]+)\/?$/.exec(caminho.slice(torre.length));
    return m && m[1] !== "pocket" ? m[1] : "";
  }
  if (typeof window === "undefined") { module.exports = {quanto: quanto, media: media, telaDo: telaDo}; return; }
  if (window.NexusAbertura) return;

  var GUARDA = "nexus.os.abrindo", TEMPO = "nexus.os.casca";
  var TORRE = nexusRota("/t/os/"), CASCA = nexusRota("/os/");
  var viva = null, fila = null, desfazer = null, saindo = null;
  function ler(onde, k) { try { return JSON.parse(onde.getItem(k)); } catch (e) { return null; } }
  function guardar(onde, k, v) { try { if (v === null) onde.removeItem(k); else onde.setItem(k, JSON.stringify(v)); } catch (e) { /* sem a memória do navegador: vale o tempo da 1ª vez */ } }
  function armazem(nome) { try { return window[nome]; } catch (e) { return null; } }
  var sessao = armazem("sessionStorage"), local = armazem("localStorage");

  // quanto costuma levar: a casca e, fora do Início, a tela que abre dentro dela (o tempo que o carga.js já guarda)
  function esperado(url) {
    var casca = ler(local, TEMPO) || PRIMEIRA_MS;
    if (url === CASCA) return casca;
    return casca + ((ler(local, "osCargaTempos") || {})["GET " + url.split("?")[0].replace(/\d+/g, "#")] || PRIMEIRA_MS);
  }

  // ── a barra no lugar do conteúdo ──
  // `de` = a barra que já andava: {desde (o 1º clique), clique (o último), visto}
  function barra(casa, nome, de, quantoLeva, repetir) {
    var el = document.createElement("div");
    el.className = "os-abrindo"; el.setAttribute("role", "status");
    el.innerHTML = '<div class="os-abrindo-caixa"><div class="os-abrindo-linha"><span></span><b aria-hidden="true"></b></div>'
      + '<div class="os-abrindo-trilho" role="progressbar" aria-label="Carregando" aria-valuemin="0" aria-valuemax="100"><i></i></div>'
      + '<p hidden></p></div>';
    var txt = el.querySelector("span"), pct = el.querySelector("b"), trilho = el.querySelector(".os-abrindo-trilho"),
      cheio = el.querySelector("i"), sub = el.querySelector("p"), passo = 0;
    var b = {el: el, desde: de.desde, clique: de.clique, visto: de.visto, esperado: quantoLeva, nome: nome};
    function pinta(p) {
      b.visto = Math.max(b.visto, Math.min(100, p));
      var n = Math.floor(b.visto);
      cheio.style.width = n + "%"; pct.textContent = n + "%"; trilho.setAttribute("aria-valuenow", n);
    }
    b.texto = function (t) { b.nome = t; txt.textContent = "Abrindo " + t + "…"; };
    b.anda = function () {
      pinta(quanto(Date.now() - b.desde, b.esperado));
      var s = Math.round((Date.now() - b.desde) / 1000);
      if (s < ESPERA_S || sub.querySelector("button")) return;
      sub.hidden = false;
      sub.textContent = "Esperando o servidor há " + s + " s";
      if (s < LIMITE_S) return;
      sub.textContent = "Está demorando mais que o normal. ";
      var bt = document.createElement("button");
      bt.type = "button"; bt.className = "gc-btn gc-btn--contorno"; bt.textContent = "Tentar de novo";
      bt.addEventListener("click", repetir);
      sub.appendChild(bt);
    };
    b.parar = function () { clearInterval(passo); el.remove(); casa.classList.remove("os-abrindo-casa"); };
    b.fim = function () {
      clearInterval(passo); pinta(100); el.classList.add("saindo");     // os 100% à vista por um instante, sem segurar o clique
      setTimeout(b.parar, 180);
    };
    b.texto(nome); b.anda();
    casa.classList.add("os-abrindo-casa");
    casa.appendChild(el);
    passo = setInterval(function () { b.anda(); if (b.passo) b.passo(); }, 100);
    return b;
  }

  // os itens da torre à vista: o OS Creator é a última do menu, e na altura de um notebook 6 dos 9 abriam abaixo da dobra
  function mostrarItens(menu, torre, rolagem) {
    if (window.innerWidth <= 820) return;                              // no celular o menu se fecha no clique
    if (rolagem != null) { menu.scrollTop = rolagem; return; }
    var m = menu.getBoundingClientRect(), t = torre.getBoundingClientRect();
    menu.scrollTop += Math.max(0, Math.min(t.bottom + 12 - m.bottom, t.top - m.top - 8));
  }

  // ── a página que a pessoa deixa ──
  function sair(caminho, href) {
    var de = {desde: Date.now(), clique: Date.now(), visto: 0};
    if (desfazer) { de.desde = saindo.desde; de.visto = saindo.visto; desfazer(); }   // outro item antes de a página chegar: a barra segue
    var casa = document.querySelector("main.conteudo"), menu = document.querySelector(".menu");
    var torre = menu && menu.querySelector('.torre[data-torre="os"]');
    if (!casa || !torre) return;
    var item = [].filter.call(torre.querySelectorAll("a[href]"), function (a) { return a.pathname === caminho; })[0];
    var capa = !item || item.classList.contains("torre-capa");
    var abertas = [].map.call(menu.querySelectorAll(".torre"), function (t) { return [t, t.open]; });
    var acesos = [].slice.call(document.querySelectorAll('.menu a[aria-current="page"],.menu-voo a[aria-current="page"]'));
    var rolagem = window.scrollY, rolagemMenu = menu.scrollTop, celular = document.getElementById("abre-menu");
    // o menu como ele vai chegar na página nova: só o OS Creator aberto (na busca, as áreas são as achadas), e o item aceso
    if (!menu.classList.contains("menu-buscando")) abertas.forEach(function (t) { t[0].open = t[0] === torre; });
    acesos.forEach(function (a) { a.removeAttribute("aria-current"); });
    if (item) item.setAttribute("aria-current", "page");
    if (celular) celular.checked = false;
    mostrarItens(menu, torre);
    var nome = capa ? "o OS Creator" : item.textContent.trim();
    var b = saindo = barra(casa, nome, de, esperado(CASCA + telaDo(caminho, TORRE).replace("inicio", "")),
                  function () { location.href = href; });
    casa.classList.add("os-saindo");
    window.scrollTo(0, 0);
    b.passo = function () { guardar(sessao, GUARDA, {desde: b.desde, clique: b.clique, visto: b.visto, caminho: caminho, menu: menu.scrollTop}); };
    b.passo();
    desfazer = function () {
      desfazer = null;
      b.parar(); casa.classList.remove("os-saindo"); guardar(sessao, GUARDA, null);
      abertas.forEach(function (t) { t[0].open = t[1]; });
      if (item) item.removeAttribute("aria-current");
      acesos.forEach(function (a) { a.setAttribute("aria-current", "page"); });
      window.scrollTo(0, rolagem); menu.scrollTop = rolagemMenu;
    };
  }
  // na janela, o último a ouvir: o clique que outra tela já tratou (a aba nova na casca de pé) não é daqui
  window.addEventListener("click", function (ev) {
    if (ev.button || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey || !ev.target.closest) return;
    var simbolo = ev.target.closest("summary[data-capa]"), a = simbolo ? null : ev.target.closest("a[href]");   // a barra de ícones leva pelo JavaScript
    if (!simbolo && (!a || ev.defaultPrevented || a.hasAttribute("download") || (a.target && a.target !== "_self"))) return;
    var u;
    try { u = new URL(simbolo ? simbolo.dataset.primeira : a.getAttribute("href"), location.href); } catch (e) { return; }
    if (u.origin === location.origin && telaDo(u.pathname, TORRE)) sair(u.pathname, u.href);
  });
  // a pessoa ficou: o Esc que para a página, o "sair sem salvar?" recusado e a volta pela história
  document.addEventListener("keydown", function (ev) { if (ev.key === "Escape" && desfazer) desfazer(); });
  window.addEventListener("beforeunload", function (ev) { setTimeout(function () { if (desfazer && (ev.defaultPrevented || ev.returnValue)) desfazer(); }, 0); });
  window.addEventListener("pageshow", function (ev) { if (ev.persisted && desfazer) desfazer(); });

  // ── a página que chega ──
  function cascaDe(moldura) {
    try { var w = moldura.contentWindow; return !!(w && w.OsAbas && w.OsAbas.casca); } catch (e) { return false; }
  }
  function terminar(b) { if (viva !== b) return; viva = null; b.fim(); }
  function chegar(moldura, nome, url) {
    var veio = ler(sessao, GUARDA), de = window.performance && performance.timeOrigin || Date.now();
    guardar(sessao, GUARDA, null);
    de = veio && veio.caminho === location.pathname && Date.now() - veio.clique < VALE_MS ? veio : {desde: de, clique: de, visto: 0};
    var menu = document.querySelector(".menu"), aberta = menu && menu.querySelector(".torre[open]");
    if (aberta) mostrarItens(menu, aberta, de.menu);
    var b = viva = barra(moldura.parentNode, nome, de, esperado(url), function () { location.reload(); });
    b.passo = function () {
      if (viva !== b || !cascaDe(moldura)) return;
      b.passo = null;
      guardar(local, TEMPO, media(ler(local, TEMPO), Date.now() - b.clique));
      if (!fila) { terminar(b); return; }
      var abrir = fila; fila = null;
      abrir();                                                        // a aba que nasce pega a barra; a que já existia só acende
      setTimeout(function () { terminar(b); }, 600);
    };
    // a moldura carregou sem a casca: o login do Fracttal ou um aviso. O item clicado enquanto isso abre a página dele
    moldura.addEventListener("load", function () {
      if (b.passo) b.passo();
      if (viva !== b || cascaDe(moldura)) return;
      if (fila) { location.reload(); return; }
      terminar(b);
    });
  }

  window.NexusAbertura = {
    chegar: chegar,
    // o clique no menu com a casca ainda subindo: `abrir` roda quando ela subir. false = não há o que esperar
    depois: function (nome, url, abrir) {
      if (!viva || !viva.passo) return false;
      fila = abrir; viva.texto(nome); viva.esperado = Math.max(viva.esperado, esperado(url));
      return true;
    },
    // a aba do OS Creator que começa a carregar leva a barra desta página, do ponto em que está
    entregar: function () {
      var b = viva;
      if (!b) return null;
      viva = null; b.anda(); b.parar();
      if (b.passo) guardar(local, TEMPO, media(ler(local, TEMPO), Date.now() - b.clique));
      return {desde: b.desde, esperado: b.esperado, visto: b.visto, real: null, nome: b.nome};
    }
  };
})();
