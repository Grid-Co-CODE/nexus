/* O Início por setor (12/12/2026; nasceu no da Performance e vale para todos): o painel abre a gaveta dele, a linha do cliente abre o maior impacto, o
   quadrado da usina mostra a dica, e o bloco se busca de novo enquanto falta leitura (a 1ª depois de o Nexus subir, o PR
   com expurgos em cálculo na plataforma, a conta dos furos rodando). Tudo por delegação no documento: o bloco é trocado
   inteiro quando chega a leitura nova, e o que estava aberto volta aberto. Sem movimento. */
(function () {
  "use strict";
  var ESPERA_MS = 8000, TENTATIVAS = 75;            // 10 minutos; depois disso a página fica como está
  var dica = null, feitas = 0, relogio = null;
  function raiz() { return document.getElementById("ip"); }

  // o recado do bloco (lendo, leitura anterior, fonte fora) ao lado do título, e não num parágrafo a mais (12/12/2026,
  // Levi: "poderia ficar como uma notificação ali em paralelo com o nome início"): o bloco o traz em [data-topo]
  // (escondido no lugar pelo CSS) e ele é copiado para #ini-aviso a cada troca do bloco
  function avisar() {
    var lugar = document.getElementById("ini-aviso"), r = raiz();
    if (!lugar) return;
    var ps = r ? r.querySelectorAll("[data-topo]") : [], n = 0;
    lugar.textContent = "";
    for (var i = 0; i < ps.length; i++) {
      if (ps[i].hidden) continue;
      var p = document.createElement("p");
      p.className = "ini-av ini-av--" + ps[i].getAttribute("data-topo");
      p.innerHTML = ps[i].innerHTML;
      lugar.appendChild(p); n++;
    }
    lugar.hidden = !n;
  }
  document.addEventListener("nexus:inicio-aviso", avisar);      // a capa do portfólio (gerencial.js) muda o recado dela

  // a dica do quadrado: 'usina · cliente|linha 2|linha 3' (performance/inicio_vista._dica_da_usina)
  function mostrar(el, x, y) {
    if (!dica) { dica = document.createElement("div"); dica.id = "ip-dica"; dica.hidden = true; document.body.appendChild(dica); }
    var p = String(el.getAttribute("data-d") || "").split("|");
    dica.textContent = "";
    var b = document.createElement("b"); b.textContent = p[0]; dica.appendChild(b);
    for (var i = 1; i < p.length; i++) { var s = document.createElement("span"); if (i === 1) s.className = "ip-l2"; s.textContent = p[i]; dica.appendChild(s); }
    dica.hidden = false;
    var w = dica.offsetWidth, h = dica.offsetHeight;
    dica.style.left = Math.max(8, Math.min(x + 14, window.innerWidth - w - 8)) + "px";
    dica.style.top = (y + 18 + h > window.innerHeight ? y - h - 10 : y + 18) + "px";
  }
  function quadrado(ev) { return ev.target && ev.target.closest ? ev.target.closest(".ip-b") : null; }
  document.addEventListener("mouseover", function (ev) { var q = quadrado(ev); if (q) mostrar(q, ev.clientX, ev.clientY); else if (dica) dica.hidden = true; });
  document.addEventListener("mousemove", function (ev) { var q = quadrado(ev); if (q) mostrar(q, ev.clientX, ev.clientY); });

  // o painel abre a gaveta dele debaixo da fileira; abrir um fecha o outro da mesma fileira
  function painel(pn, forcar) {
    var bloco = pn.closest(".ip-bloco"), gav = document.getElementById("ip-gav-" + pn.getAttribute("data-abre"));
    if (!bloco || !gav) return;
    var abrir = forcar || gav.hidden;
    bloco.querySelectorAll(".ip-gav").forEach(function (g) { g.hidden = true; });
    bloco.querySelectorAll(".ip-pn[data-abre]").forEach(function (p) { p.setAttribute("aria-expanded", "false"); });
    if (abrir) { gav.hidden = false; pn.setAttribute("aria-expanded", "true"); }
  }
  // a linha do cliente abre o maior impacto
  function cliente(tr, forcar) {
    var det = tr.parentNode.querySelector('tr.ip-det[data-det="' + tr.getAttribute("data-cli") + '"]');
    if (!det) return;
    var abrir = forcar || det.hidden;
    det.hidden = !abrir; tr.classList.toggle("ip-aberta", abrir); tr.setAttribute("aria-expanded", abrir ? "true" : "false");
  }
  function alvo(ev) {
    var t = ev.target;
    if (!t || !t.closest || !t.closest("#ip") || t.closest("a")) return null;
    var pn = t.closest(".ip-pn[data-abre]");
    if (pn) return function () { painel(pn); };
    if (t.closest(".ip-b")) return null;
    var tr = t.closest("tr.ip-cl");
    return tr ? function () { cliente(tr); } : null;
  }
  document.addEventListener("click", function (ev) { var f = alvo(ev); if (f) f(); });
  document.addEventListener("keydown", function (ev) {
    if (ev.key !== "Enter" && ev.key !== " ") return;
    var f = alvo(ev); if (f) { ev.preventDefault(); f(); }
  });

  // o filtro digitável do bloco (a semana do PCM, 12/12/2026): escolher na lista já abre; o que se digita vai com Enter.
  // O lista-sugestoes.js avisa a escolha com um "input" feito por ele (sem inputType); a tecla traz o inputType.
  document.addEventListener("input", function (ev) {
    var c = ev.target;
    if (!c || !c.closest || !c.closest("#ip") || !c.hasAttribute("data-envia") || !c.form) return;
    if (!ev.inputType && c.value) c.form.submit();
  });

  // a leitura nova: troca o bloco inteiro e reabre o que estava aberto
  function abertos() {
    var r = raiz(), out = { pn: [], cli: [], fontes: false };
    if (!r) return out;
    r.querySelectorAll('.ip-pn[aria-expanded="true"]').forEach(function (p) { out.pn.push(p.getAttribute("data-abre")); });
    r.querySelectorAll("tr.ip-cl.ip-aberta").forEach(function (t) { out.cli.push(t.getAttribute("data-cli")); });
    var f = r.querySelector(".ip-fontes"); out.fontes = !!(f && f.open);
    return out;
  }
  function reabrir(a) {
    var r = raiz(); if (!r) return;
    a.pn.forEach(function (k) { var p = r.querySelector('.ip-pn[data-abre="' + k + '"]'); if (p) painel(p, true); });
    a.cli.forEach(function (k) { var t = r.querySelector('tr.ip-cl[data-cli="' + k + '"]'); if (t) cliente(t, true); });
    var f = r.querySelector(".ip-fontes"); if (f && a.fontes) f.open = true;
  }
  function buscar() {
    var r = raiz();
    if (!r || r.getAttribute("data-espera") !== "1" || feitas >= TENTATIVAS) { relogio = null; return; }
    if (document.hidden) { relogio = setTimeout(buscar, ESPERA_MS); return; }
    feitas++;
    fetch(r.getAttribute("data-url"), { credentials: "same-origin", headers: { "X-Requested-With": "fetch" } }).then(function (resp) {
      // a sessão que venceu devolve a página de entrada: só o bloco marcado entra na página
      if (!resp.ok || (resp.headers.get("X-Nexus-Parte") || "").indexOf("inicio-") !== 0) return null;
      return resp.text();
    }).then(function (html) {
      var atual = raiz();
      if (html && atual) {
        var a = abertos(), caixa = document.createElement("div");
        caixa.innerHTML = html;
        var novo = caixa.querySelector("#ip");
        if (novo) { if (dica) dica.hidden = true; atual.replaceWith(novo); reabrir(a); avisar(); }
      }
    }).catch(function () {}).then(function () { relogio = setTimeout(buscar, ESPERA_MS); });
  }
  function comecar() { avisar(); if (!relogio && raiz()) relogio = setTimeout(buscar, raiz().querySelector(".ip-lendo") ? 2500 : ESPERA_MS); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", comecar); else comecar();
})();
