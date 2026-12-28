/* O Início do cliente (23/12/2026). Levi: "quando estiver carregando, aparece o logo da grid. E aí vai carregar esse mapa [...]
   Ele vai aparecer como cartões suspensos [...] assim que a pessoa clica [...] a barra lateral, ela se forma".
   A página nasce com o nome do cliente e os cartões; os números e o mapa vêm do servidor (`data-dados`) ou já na página
   (`#ini-dados`). Na 1ª vez de cada acesso, o símbolo da Grid se desenha enquanto a leitura vem e só então o mapa acende.
   Todo movimento sai do `element.animate`: o Windows com as animações desligadas (o do Levi) zera as do CSS, e aqui ele é o que
   explica a troca de tela. O cartão voa até o lugar do item dele no menu lateral de verdade (medido no base.html), e a próxima
   página o desenha no mesmo ponto; `cliente-casca.js` põe o símbolo no lugar do conteúdo até ela pintar. */
(function () {
"use strict";
var ini = document.getElementById("ini"); if (!ini) return;
var raiz = document.documentElement, q = function (s) { return document.querySelector(s); }, lista = function (x) { return [].slice.call(x); };
var SAI = "cubic-bezier(.16,1,.3,1)", VAI = "cubic-bezier(.65,0,.2,1)";
var cena = q(".ini-cena"), painel = q(".ini-painel"), nav = q(".ini-cartoes"), itens = lista(nav.querySelectorAll(".ini-it")), menu = q(".menu"),
  marca = q(".topo .marca"), elMapa = document.getElementById("cli-mapa"), leg = q(".ini-leg"), fatos = q(".ini-fatos"), abre = q(".ini-abre svg");
var mapa = null, dados = null, grupo = null, saindo = false, lidoEm = 0;
var estreita = function () { return innerWidth <= 820; };
var espera = function (ms) { return new Promise(function (r) { setTimeout(r, ms); }); };
var letra = Promise.race([document.fonts ? document.fonts.ready : espera(0), espera(1500)]);
function no(t, cls, txt, pai) { var n = document.createElement(t); if (cls) n.className = cls; if (txt != null) n.textContent = txt; if (pai) pai.appendChild(n); return n; }

// ── o que a tela mostra ──
function aplicar(d) {
  dados = d; lidoEm = Date.now();
  fatos.textContent = ""; fatos.classList.toggle("ini-quatro", d.fatos.length === 4);
  d.fatos.forEach(function (f) { var g = no("div", "", null, fatos); no("dt", "", f[1], g); no("dd", "", f[0], g); });
  var agora = q(".ini-agora"); agora.hidden = !d.grupos.length; agora.querySelector("small").textContent = d.ts ? "atualizado às " + d.ts : "";
  // quantas em cada situação, e quais: o número é um botão que acende só aquelas no mapa, com o nome de cada uma
  leg.textContent = "";
  d.grupos.forEach(function (g) {
    var li = no("li", "", null, leg), b = no("button", "", null, li); b.type = "button"; b.dataset.g = g.id; b.setAttribute("aria-pressed", "false"); b.title = "Mostrar só estas no mapa";
    no("i", "cli-pt cli-pt--" + g.tom, null, b).setAttribute("aria-hidden", "true"); no("b", "", g.n, b); no("span", "", g.rot, b);
    var quem = no("div", "ini-quem", null, li); g.us.forEach(function (u) { var n = no("button", "", u[1], quem); n.type = "button"; n.dataset.id = u[0]; });
  });
  var f = d.fora, resto = f.length - 3;
  q(".ini-nota--fora").textContent = !f.length ? "" : "Ainda sem posição no mapa: " + (resto > 1 ? f.slice(0, 3).join(", ") + " e mais " + resto : f.join(", ")) + ".";
  q(".ini-nota--fora").title = resto > 1 ? f.join(", ") : ""; q(".ini-nota--aviso").textContent = d.aviso;
  itens.forEach(function (e) {
    var k = d.cartoes[e.getAttribute("href").slice(ini.dataset.raiz.length)]; if (!k) return;
    e.querySelector(".ini-v").textContent = k[0] == null ? "—" : k[0]; e.querySelector(".ini-d").textContent = k[1];
  });
  caber(); if (grupo) escolherGrupo(d.grupos.some(function (g) { return g.id === grupo; }) ? grupo : null);
}

// com até 10 usinas, os nomes embaixo de cada situação ficam sempre à vista; na tela baixa em que o painel encostaria nos
// cartões, eles abrem no clique (no mapa continuam todos) e, se ainda não couber, o painel aperta
function caber() {
  function passa() { return !estreita() && painel.getBoundingClientRect().bottom > nav.getBoundingClientRect().top - 10; }
  leg.classList.toggle("ini-poucas", dados.grupos.reduce(function (s, g) { return s + g.n; }, 0) <= 10); painel.classList.remove("ini-justo");
  if (passa()) leg.classList.remove("ini-poucas");
  if (passa()) painel.classList.add("ini-justo");
}

// ── o mapa: o vão entre o painel e os cartões, e o que os nomes não podem cobrir ──
function vao() { return estreita() ? {l: 14, r: 14, t: 62, b: 44} : {l: 356, r: 84, t: 70, b: innerHeight - nav.getBoundingClientRect().top + 14}; }
function ocupados() {
  var o = elMapa.getBoundingClientRect(), n = nav.getBoundingClientRect();
  function caixa(r) { return {x: r.left - o.left - 6, y: r.top - o.top - 6, w: r.width + 12, h: r.height + 12}; }
  return [q(".cli-mapa-zoom"), painel].map(function (e) { return caixa(e.getBoundingClientRect()); })
    // o lugar do cartão, e não onde ele está enquanto se move
    .concat(estreita() ? [] : itens.map(function (e) { return caixa({left: n.left + e.offsetLeft, top: n.top + e.offsetTop, width: e.offsetWidth, height: e.offsetHeight}); }));
}
function desenharMapa(geo) {
  if (!geo || mapa) return;
  if (!estreita()) elMapa.dataset.roda = "1";                      // na janela toda não há página para rolar: a roda aproxima
  mapa = window.NexusMapaCliente(elMapa, dados.pontos, geo, function (id) { ir(itens.filter(function (e) { return e.getAttribute("href") === ini.dataset.comando; })[0], "?usina=" + id); }, vao, ocupados);
  if (grupo) mapa.grupo(grupo);
}
function escolherGrupo(g) {
  grupo = g; lista(leg.querySelectorAll("li>button")).forEach(function (b) { var s = b.dataset.g === g; b.setAttribute("aria-pressed", s); b.parentNode.classList.toggle("ini-aberto", s); });
  // a lista dos nomes abre no espaço que sobra até os cartões; sem espaço, os nomes ficam só no mapa
  if (g && !leg.classList.contains("ini-poucas") && !estreita()) {
    var quem = q(".ini-aberto .ini-quem"); quem.hidden = false; quem.style.maxHeight = "0px";
    var sobra = nav.getBoundingClientRect().top - painel.getBoundingClientRect().bottom - 18; quem.hidden = sobra < 40; quem.style.maxHeight = sobra + "px";
  }
  if (mapa) mapa.grupo(g);
}
leg.addEventListener("click", function (ev) {
  var b = ev.target.closest("button"); if (!b) return;
  if (b.dataset.id) ir(itens.filter(function (e) { return e.getAttribute("href") === ini.dataset.comando; })[0], "?usina=" + b.dataset.id);
  else escolherGrupo(b.dataset.g === grupo ? null : b.dataset.g);
});
["pointerover", "focusin"].forEach(function (t) { leg.addEventListener(t, function (ev) { var b = ev.target.closest(".ini-quem button"); if (mapa) mapa.acender(b ? +b.dataset.id : null); }); });
leg.addEventListener("pointerleave", function () { if (mapa) mapa.acender(null); });
addEventListener("keydown", function (ev) { if (ev.key === "Escape" && grupo) escolherGrupo(null); });
addEventListener("resize", function () { if (dados && mapa && !raiz.classList.contains("ini-tela")) { caber(); mapa.refazer(); if (grupo) escolherGrupo(grupo); } });

// ── o movimento ──
var vivas = [];
function anima(el, quadros, ms, o) { var a = el.animate(quadros, Object.assign({duration: ms, easing: SAI, fill: "backwards"}, o)); a.finished.catch(function () {}); vivas.push(a); return a; }
// a animação cancelada fica como está: finish() a traria de volta
function terminar() { vivas.splice(0).forEach(function (a) { if (a.playState !== "idle") try { a.finish(); } catch (e) {} }); }
function largar() { vivas.splice(0).forEach(function (a) { a.cancel(); }); }
function surgir(el, atraso) { anima(el, [{opacity: 0}, {opacity: 1}], 420, {delay: atraso || 0}); }

// ── a abertura: `pronto` resolve quando os números e o contorno chegaram (ou não vieram) ──
var rodada = 0, abrindo = raiz.classList.contains("ini-abrindo");
async function abertura(pronto) {
  var minha = ++rodada, tr = lista(document.querySelectorAll(".ini-abre .ini-traco")), vivo = null;
  // 1. o símbolo se desenha num traço só: o arco do sol, a onda, a volta por baixo
  [[0, 430], [340, 260], [540, 560]].forEach(function (t, i) { var L = tr[i].getTotalLength() + 2; tr[i].style.strokeDasharray = L + " " + (L + 200); anima(tr[i], [{strokeDashoffset: L}, {strokeDashoffset: 0}], t[1], {delay: t[0], easing: i === 1 ? "linear" : i ? "cubic-bezier(.2,.6,.2,1)" : "cubic-bezier(.6,0,.8,.6)"}); });
  await Promise.all([espera(1180), letra]);
  // a leitura que demora: o símbolo respira até ela chegar
  if (minha === rodada && !dados) vivo = anima(abre, [{opacity: 1}, {opacity: .45}, {opacity: 1}], 1500, {easing: "ease-in-out", iterations: Infinity});
  await pronto; if (vivo) vivo.cancel(); if (minha !== rodada) return;
  // 2. ele vai para o lugar do logo, e o mapa acende a partir de onde ele estava
  raiz.classList.replace("ini-abrindo", "ini-acende");
  var logo = marca.querySelector("img"), lr = logo.getBoundingClientRect(), gr = abre.getBoundingClientRect(), o = elMapa.getBoundingClientRect(), cx = gr.left + gr.width / 2 - o.left, cy = gr.top + gr.height / 2 - o.top;
  function longe(x, y) { return Math.hypot(x - cx, y - cy); }
  anima(abre, [{transform: "none"}, {transform: "translate(" + (lr.left - gr.left) + "px," + (lr.top - gr.top) + "px) scale(" + lr.height / gr.height + ")"}], 900, {easing: VAI, fill: "both"}).finished.then(function () {
    if (minha !== rodada) return; raiz.classList.remove("ini-acende");
    anima(logo, [{clipPath: "inset(0 82% 0 0)"}, {clipPath: "inset(0 0 0 0)"}], 420);
    lista(q(".topo").children).concat(marca.querySelector(".marca-nexus")).forEach(function (e) { if (e !== marca) surgir(e, 120); });
  }, function () {});
  if (mapa) {
    anima(elMapa.querySelector(".viz"), [{opacity: 0}, {opacity: .38}], 900);
    lista(elMapa.querySelectorAll(".uf,.cel")).forEach(function (p) { var r = p.getBoundingClientRect(); anima(p, [{opacity: 0}, {opacity: 1}], 620, {delay: 90 + longe(r.left + r.width / 2 - o.left, r.top + r.height / 2 - o.top) * .75}); });
    // as usinas saem do símbolo e cada uma vai para o seu lugar
    mapa.usinas.forEach(function (u) { anima(u.b, [{transform: "translate(" + cx + "px," + cy + "px) scale(.2)", opacity: 0}, {opacity: 1, offset: .18}, {transform: "translate(" + u.dx + "px," + u.dy + "px)", opacity: 1}], 980, {delay: 120 + longe(u.dx, u.dy) * .55, easing: "cubic-bezier(.22,.9,.24,1)"}); });
    [mapa.fios, mapa.lugares, mapa.rotulos, elMapa.querySelector(".cli-mapa-zoom")].concat(lista(elMapa.querySelectorAll(".cli-mapa-uf"))).forEach(function (e) { anima(e, [{opacity: 0}, {}], 420, {delay: 1330}); });
  }
  anima(q(".ini-veu"), [{opacity: 0}, {opacity: 1}], 700, {delay: 300});
  // 3. quem é o cliente, e os cartões por último
  [q(".ini-oi"), q("#ini-nome")].concat(lista(fatos.children), q(".ini-agora"), lista(leg.children), lista(painel.querySelectorAll(".ini-nota"))).forEach(function (e, i) { anima(e, [{opacity: 0, transform: "translateY(10px)"}, {opacity: 1, transform: "none"}], 520, {delay: 620 + i * 42}); });
  itens.forEach(function (e, i) { anima(e, [{opacity: 0, transform: "translateY(72px)"}, {opacity: 1, offset: .5}, {opacity: 1, transform: "none"}], 820, {delay: 980 + i * 65}); });
  await espera(2350); if (minha === rodada) abrindo = false;
}
function pular() { if (!abrindo) return; abrindo = false; rodada++; terminar(); raiz.classList.remove("ini-abrindo", "ini-acende"); }
["pointerdown", "keydown"].forEach(function (t) { addEventListener(t, pular, true); });

// ── o cartão vira o item do menu lateral, e volta ──
function alvoDe(e) {
  var a = lista(menu.querySelectorAll("a[href]")).filter(function (x) { return x.getAttribute("href") === e.getAttribute("href"); })[0];
  var grupoFechado = a && !a.getClientRects().length && a.closest("details"); return grupoFechado ? grupoFechado.querySelector("summary") : a;
}
function medir(x) { return {r: x.getBoundingClientRect(), t: parseFloat(getComputedStyle(x).fontSize), cor: getComputedStyle(x).color}; }
function marcar(alvo) { lista(menu.querySelectorAll("[aria-current]")).forEach(function (a) { a.removeAttribute("aria-current"); }); if (alvo) alvo.setAttribute("aria-current", "page"); }
/* cada cartão entre o lugar dele e o do item do menu: a caixa anda e encolhe, o ícone e o nome vão até os do menu, e o número
   some. Só transform, opacidade e a cor do texto: a página que carrega ao lado não a trava */
function voar(foco, ida, MS) {
  itens.forEach(function (e, i) {
    var alvo = alvoDe(e); if (!alvo) return;
    var o = {delay: Math.abs(i - foco) * 22, easing: VAI, fill: "both"}, a = e.getBoundingClientRect(), b = alvo.getBoundingClientRect(); e.style.zIndex = i === foco ? 2 : 1;
    function vai(x, la, ca) { anima(x, ida ? [ca, la] : [la, ca], MS, o); }
    vai(e.querySelector(".ini-f"), {transform: "translate(" + (b.left - a.left) + "px," + (b.top - a.top) + "px) scale(" + b.width / a.width + "," + b.height / a.height + ")", opacity: i === foco ? 1 : 0}, {transform: "none", opacity: 1});
    [["i", "i"], [".ini-n", "span"]].forEach(function (par) {
      var x = e.querySelector(par[0]), y = alvo.querySelector(par[1]), u = medir(x), w = y && medir(y);
      // o menu recolhido só tem o ícone, e o cartão da tela baixa não tem: o que falta de um lado some ou aparece no caminho
      if (!u.r.width) return; if (!w || !w.r.width) { anima(x, ida ? [{opacity: 1}, {opacity: 0}] : [{opacity: 0}, {opacity: 1}], MS * .5, {delay: ida ? 0 : MS * .5, fill: "both"}); return; }
      vai(x, {transform: "translate(" + (w.r.left - u.r.left) + "px," + (w.r.top - u.r.top) + "px) scale(" + w.t / u.t + ")", color: w.cor}, {transform: "none", color: u.cor});
    });
    lista(e.querySelectorAll(".ini-v,.ini-d")).forEach(function (x) { if (ida) anima(x, [{opacity: 1}, {opacity: 0}], 150, {easing: "linear", fill: "both"}); else anima(x, [{opacity: 0}, {opacity: 1}], 300, {delay: MS - 160}); });
  });
}
async function ir(e, extra) {
  if (saindo || !e) return; saindo = true; pular(); terminar(); itens.forEach(function (x) { x.getAnimations().forEach(function (a) { a.cancel(); }); });
  var url = e.getAttribute("href") + (extra || ""), foco = itens.indexOf(e), MS = 640, m = marca.getBoundingClientRect().left;
  // a página é pedida com os cartões ainda no ar: a resposta mais rápida (uns 100 ms) chega quando eles estão pousando, e a
  // barra lateral termina de se formar. O speculationrules
  // (medido em 23/12/2026) espera só 1 s pela página adiantada e depois pede outra vez: a tela lenta ficaria mais lenta
  setTimeout(function () { location.assign(url); }, 540);
  if (estreita()) {                                       // no celular os cartões entram no botão Menu, onde o menu mora
    var botao = q(".botao-menu"); raiz.classList.add("ini-tela"); var b = botao.getBoundingClientRect(); raiz.classList.remove("ini-tela");
    itens.forEach(function (x) { var r = x.getBoundingClientRect(); anima(x, [{transform: "none", opacity: 1}, {transform: "translate(" + (b.left + b.width / 2 - r.left - r.width / 2) + "px," + (b.top + b.height / 2 - r.top - r.height / 2) + "px) scale(.12)", opacity: 0}], 340, {easing: VAI, fill: "both"}); });
    await espera(300); largar(); raiz.classList.add("ini-tela"); scrollTo(0, 0);
    var c = window.NexusCarrega && window.NexusCarrega.mostrar(0, voltar); anima(botao, [{transform: "scale(.7)"}, {transform: "none"}], 380);
    if (c) anima(c, [{transform: "translateY(40px)", opacity: 0}, {transform: "none", opacity: 1}], 420);
    return;
  }
  marcar(alvoDe(e)); raiz.classList.add("ini-tela", "ini-indo"); voar(foco, true, MS);
  anima(marca, [{transform: "translateX(" + (m - marca.getBoundingClientRect().left) + "px)"}, {transform: "none"}], 420, {easing: VAI}); surgir(document.getElementById("recolhe-menu"), 200);
  anima(menu, [{transform: "translateX(-100%)"}, {transform: "none"}], 560, {delay: 60, easing: VAI}); surgir(menu.querySelector(".cli-menu-cab"), 380);
  anima(cena, [{transform: "none"}, {transform: "scale(.97)"}], 520, {easing: VAI, fill: "both"}); anima(painel, [{opacity: 1}, {opacity: 0}], 200, {fill: "both"});
  var caixa = window.NexusCarrega && window.NexusCarrega.mostrar(0, voltar);
  if (caixa) { anima(caixa, [{opacity: 0}, {opacity: 1}], 520, {easing: "ease-in-out"}); lista(caixa.children).forEach(function (x) { surgir(x, 420); }); }
  await espera(MS + 22 * Math.max(foco, itens.length - 1 - foco) + 30); if (!saindo) return;
  raiz.classList.remove("ini-indo"); largar();
}
// de volta de uma tela: o menu que está na tela vira cartões, a partir do item dela
function voltar(de) {
  saindo = false; largar(); if (window.NexusCarrega) window.NexusCarrega.esconder();
  var casa = menu.querySelector('.cli-menu-item[title="Início"]'), foco = Math.max(0, itens.findIndex(function (e) { return e.getAttribute("href") === de || (alvoDe(e) || casa).hasAttribute("aria-current"); }));
  marcar(casa); raiz.classList.remove("ini-indo");
  if (estreita()) { raiz.classList.remove("ini-tela"); surgir(cena); itens.forEach(function (e, i) { anima(e, [{opacity: 0, transform: "translateY(26px)"}, {opacity: 1, transform: "none"}], 460, {delay: 60 + i * 35}); }); return; }
  var m = marca.getBoundingClientRect().left; raiz.classList.remove("ini-tela"); voar(foco, false, 640);
  anima(marca, [{transform: "translateX(" + (m - marca.getBoundingClientRect().left) + "px)"}, {transform: "none"}], 420, {easing: VAI});
  if (mapa) mapa.refazer(); anima(cena, [{opacity: 0, transform: "scale(1.03)"}, {opacity: 1, transform: "none"}], 620, {delay: 40}); anima(painel, [{opacity: 0}, {opacity: 1}], 380, {delay: 430});
  espera(840).then(function () { if (!saindo) largar(); });
}
nav.addEventListener("click", function (ev) { var a = ev.target.closest(".ini-it"); if (!a || ev.button || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey) return; ev.preventDefault(); ir(a); });
marca.addEventListener("click", function (ev) { if (!ev.ctrlKey && !ev.metaKey && !ev.shiftKey) ev.preventDefault(); });           // já é o Início
itens.forEach(function (e) {
  e.addEventListener("pointerenter", function (ev) { if (ev.pointerType === "mouse" && !abrindo && !saindo) e.animate([{transform: "translateY(-5px)"}], {duration: 200, easing: SAI, fill: "forwards", id: "sobe"}); });
  e.addEventListener("pointerleave", function () { e.getAnimations().forEach(function (a) { if (a.id === "sobe") { a.cancel(); if (!saindo) e.animate([{transform: "translateY(-5px)"}, {transform: "none"}], {duration: 200, easing: SAI}); } }); });
});
// o Voltar do navegador devolve a página como ela saiu, já em forma de tela
addEventListener("pageshow", function (ev) { if (ev.persisted) { voltar(); renovar(); } });

// ── a leitura: a da página, se veio com uma, e a de agora; depois, de 3 em 3 minutos com a aba aberta ──
var pedindo = null, faltas = 0, relogio = 0;
function buscar() {
  if (!pedindo) pedindo = Promise.race([window.nexusPedir(ini.dataset.dados), espera(40000).then(function () { throw new Error("demorou"); })]).finally(function () { pedindo = null; });
  return pedindo;
}
function agendar(ms) { clearTimeout(relogio); relogio = setTimeout(renovar, ms); }
// a cópia do cadastro que ainda não tinha sido lida (logo depois de o Nexus subir) chega em segundos
function proxima(d) { agendar(d.espera && faltas++ < 8 ? 4000 : 180000); }
function renovar() {
  if (document.hidden || saindo) { agendar(30000); return; }
  buscar().then(function (d) {
    if (saindo) return; aplicar(d); proxima(d);
    if (mapa && !mapa.trocar(d.pontos)) location.reload(); else if (!mapa) contorno.then(function (g) { if (g && !mapa) { desenharMapa(g); surgir(elMapa); } });
  }).catch(function () { agendar(30000); });
}
document.addEventListener("visibilitychange", function () { if (!document.hidden && lidoEm && Date.now() - lidoEm > 180000) renovar(); });

var contorno = fetch(elMapa.dataset.geo).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; }), guardado = document.getElementById("ini-dados");
if (guardado) guardado = JSON.parse(guardado.textContent);
var pronto = Promise.all([guardado || buscar(), contorno]).then(function (r) {
  aplicar(r[0]); desenharMapa(r[1]);
  if (!abrindo && !guardado) [elMapa, fatos, leg, q(".ini-agora")].concat(lista(nav.querySelectorAll(".ini-v,.ini-d"))).forEach(function (e) { surgir(e); });
  if (guardado) agendar(2600); else proxima(r[0]);
}, function () { q(".ini-nota--aviso").textContent = "Os números não carregaram agora. Tentando de novo..."; agendar(15000); });
if (abrindo) abertura(pronto);
else if (raiz.classList.contains("ini-tela") || raiz.hasAttribute("data-ini-de")) voltar(raiz.getAttribute("data-ini-de"));
window.NexusInicioCliente = {ir: ir, voltar: voltar, terminar: terminar, mapa: function () { return mapa; }, abrindo: function () { return abrindo; }};
})();
