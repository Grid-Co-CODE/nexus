/* static/campo-rondas.js — a tela Rondas (23/12/2026): os filtros, os números e as abas trocam a lista sem recarregar a
   página, e a busca filtra enquanto se digita (Levi: as pessoas de campo "querem uma solução fácil e rápida").
   A conta é a do servidor: o que se clica é um endereço de verdade; aqui ele é buscado e só o miolo ([data-rd-vivo]) é
   trocado. Se a busca falhar, o navegador vai ao endereço, como sempre foi. */
(function () {
  "use strict";
  var pedido = 0, digita;
  function vivo() { return document.querySelector("[data-rd-vivo]"); }
  function sem(t) { return String(t || "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim(); }
  function esc(t) { var d = document.createElement("div"); d.textContent = t; return d.innerHTML.replace(/"/g, "&quot;"); }

  // a busca: cada palavra tem de estar na linha (usina, técnico, equipe, OS ou cliente), sem acento e sem caixa
  function buscar() {
    var v = vivo(), campo = v.querySelector('input[name="q"]'), tab = v.querySelector("table[data-paginas]");
    if (!campo || !tab) return;
    var texto = campo.value.trim(), ps = sem(texto).split(/\s+/).filter(Boolean), n = 0;
    v.querySelectorAll("tr[data-busca]").forEach(function (tr) {
      if (tr._busca === undefined) tr._busca = sem(tr.getAttribute("data-busca"));
      var ok = ps.every(function (p) { return tr._busca.indexOf(p) >= 0; });
      tr.hidden = !ok;
      if (ok) n++;
    });
    var vazio = v.querySelector("[data-rd-vazio]");
    if (vazio) {
      vazio.hidden = n > 0;
      if (!n) vazio.querySelector("span").innerHTML = usinasDe(ps) || "Tire um filtro ou procure por outro nome.";
    }
    var u = new URL(location.href);
    if (texto) u.searchParams.set("q", texto); else u.searchParams.delete("q");
    history.replaceState(history.state, "", u.pathname + u.search);
    var csv = v.querySelector("[data-rd-csv]");
    if (csv) { var c = new URL(csv.href); if (texto) c.searchParams.set("q", texto); else c.searchParams.delete("q"); csv.href = c.href; }
    if (window.PaginasLista) PaginasLista.refazer(tab);
  }
  // sem ronda no período, a usina ainda tem a página dela: a busca leva até lá
  function usinasDe(ps) {
    var o = document.getElementById("rd-lista-usinas");
    if (!o || !ps.length) return "";
    var achadas = JSON.parse(o.textContent).filter(function (x) { var t = sem(x[0]); return ps.every(function (p) { return t.indexOf(p) >= 0; }); }).slice(0, 3);
    return achadas.length ? "Abrir a página da usina: " + achadas.map(function (x) { return '<a class="cn-link" href="' + esc(x[1]) + '">' + esc(x[0]) + "</a>"; }).join(", ") : "";
  }

  function montar() {
    var v = vivo();
    if (window.FiltrosOS) FiltrosOS.montar(v);
    if (window.NexusOrdenar) NexusOrdenar(v);
    if (window.PaginasLista) PaginasLista.montar(v);
    buscar();
  }
  function trocar(url, empurra) {
    var meu = ++pedido, v = vivo(), links = "a[data-troca]", foco = document.activeElement;
    foco = v.contains(foco) && foco.matches(links) ? Array.prototype.indexOf.call(v.querySelectorAll(links), foco) : -1;
    v.setAttribute("aria-busy", "true");
    fetch(url, {credentials: "same-origin", headers: {"X-Requested-With": "fetch"}}).then(function (r) {
      if (!r.ok || r.redirected) throw new Error("fora");
      return r.text();
    }).then(function (html) {
      if (meu !== pedido) return;                        // outro filtro foi aplicado no meio
      var novo = new DOMParser().parseFromString(html, "text/html").querySelector("[data-rd-vivo]");
      if (!novo) throw new Error("fora");
      if (empurra) history.pushState(null, "", url);
      v.replaceWith(document.adoptNode(novo));
      montar();
      // quem veio pelo teclado continua no mesmo número (ou na mesma aba)
      var f = foco >= 0 && vivo().querySelectorAll(links)[foco];
      if (f) f.focus({preventScroll: true});
    }).catch(function () { if (meu === pedido) location.href = url; });
  }
  document.addEventListener("click", function (ev) {
    var a = ev.target.closest && ev.target.closest("[data-rd-vivo] a[data-troca]");
    if (!a || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.button) return;
    ev.preventDefault();
    // a busca digitada segue junto: só o Limpar tudo a apaga
    var u = new URL(a.href), campo = vivo().querySelector('input[name="q"]');
    if (campo && campo.value.trim()) u.searchParams.set("q", campo.value.trim()); else u.searchParams.delete("q");
    trocar(u.href, true);
  });
  document.addEventListener("submit", function (ev) {
    var f = ev.target;
    if (!f.matches("[data-rd-form]")) return;
    ev.preventDefault();
    var u = new URL(f.action, location.href), d = new FormData(f);
    u.search = "";
    d.forEach(function (x, k) { if (x) u.searchParams.set(k, x); });      // o "*" (todos) fica: vence o filtro do login
    trocar(u.href, true);
  });
  document.addEventListener("input", function (ev) {
    if (!ev.target.matches('[data-rd-form] input[name="q"]')) return;
    clearTimeout(digita);
    digita = setTimeout(buscar, 120);
  });
  window.addEventListener("popstate", function () { trocar(location.href, false); });

  // a hora em que a ronda começou e terminou, no mouse e no foco do teclado; fixa na tela, para a tabela não cortar
  var dica = document.getElementById("cn-dica-flut"), dono = null;
  function mostra(el) {
    dono = el; dica.textContent = el.dataset.dica; dica.hidden = false;
    var r = el.getBoundingClientRect(), l = dica.offsetWidth, cima = r.top - dica.offsetHeight - 8;
    dica.style.left = Math.max(8, Math.min(r.left + r.width / 2 - l / 2, window.innerWidth - l - 8)) + "px";
    dica.style.top = (cima < 4 ? r.bottom + 8 : cima) + "px";
  }
  function esconde() { dono = null; dica.hidden = true; }
  ["mouseover", "focusin"].forEach(function (e) {
    document.addEventListener(e, function (ev) { var d = ev.target.closest && ev.target.closest(".cn-dur[data-dica]"); if (d && d !== dono) mostra(d); else if (!d && dono) esconde(); });
  });
  document.addEventListener("focusout", esconde);
  document.addEventListener("keydown", function (ev) { if (ev.key === "Escape") esconde(); });
  window.addEventListener("scroll", esconde, true);
  montar();
})();
