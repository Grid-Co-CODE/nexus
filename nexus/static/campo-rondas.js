/* static/campo-rondas.js — a tela Rondas (23/12/2026): os filtros, os números e as abas trocam a lista sem recarregar a
   página, e a busca filtra enquanto se digita (Levi: as pessoas de campo "querem uma solução fácil e rápida").
   A conta é a do servidor: o que se clica é um endereço de verdade; aqui ele é buscado e só o miolo ([data-rd-vivo]) é
   trocado. Se a busca falhar, o navegador vai ao endereço, como sempre foi.
   O Mural (28/12/2026) é a aba que abre e mora no mesmo miolo: aqui ficam a busca nos cartões, o Copiar cobrança (só copia, nada
   é enviado), as setas do quadro e as pessoas que abrem no celular. Os ouvintes são do documento: o miolo é refeito. */
(function () {
  "use strict";
  var pedido = 0, digita;
  function vivo() { return document.querySelector("[data-rd-vivo]"); }
  function sem(t) { return String(t || "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim(); }
  function esc(t) { var d = document.createElement("div"); d.textContent = t; return d.innerHTML.replace(/"/g, "&quot;"); }

  // a busca: cada palavra tem de estar na linha (usina, técnico, equipe, OS ou cliente), sem acento e sem caixa. No quadro
  // do Mural, o que se procura é o cartão
  function buscar() {
    var v = vivo(), campo = v.querySelector('input[name="q"]'), tab = v.querySelector("table[data-paginas]"), quadro = v.querySelector(".rm-quadro");
    if (!campo) return;
    var texto = campo.value.trim(), ps = sem(texto).split(/\s+/).filter(Boolean), n = 0;
    v.querySelectorAll("tr[data-busca], li[data-busca]").forEach(function (tr) {
      if (tr._busca === undefined) tr._busca = sem(tr.getAttribute("data-busca"));
      var ok = ps.every(function (p) { return tr._busca.indexOf(p) >= 0; });
      tr.hidden = !ok;
      if (ok) n++;
    });
    if (quadro) colunas(quadro, ps.length > 0, n);
    // as sem ronda no mês: com uma busca, o grupo e o título contam só as encontradas
    v.querySelectorAll(".rm-grupo, .rm-sem30").forEach(function (g) {
      var achadas = g.querySelectorAll("li:not([hidden])").length, conta = g.querySelector("[data-rm-conta]");
      if (!conta.dataset.rmConta) conta.dataset.rmConta = conta.textContent;
      conta.textContent = ps.length ? achadas : conta.dataset.rmConta;
      if (g.classList.contains("rm-grupo")) g.hidden = !achadas;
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

  // ── o quadro do Mural: uma coluna por supervisor ──
  // com a busca, a coluna conta só o que se achou (sobre as sem ronda dela), e a que ficou sem cartão some
  function colunas(quadro, buscando, achou) {
    var aVista = 0;
    quadro.classList.toggle("rm-buscando", buscando);
    quadro.querySelectorAll(".rm-col").forEach(function (col) {
      var n = col.querySelectorAll(".rm-corpo > li:not([hidden])").length, total = col.getAttribute("data-n"), conta = col.querySelector("[data-rm-conta]");
      col.hidden = !n;
      if (n) aVista++;
      if (!conta._inteira) conta._inteira = {html: conta.innerHTML, dica: conta.title};
      conta.innerHTML = buscando ? "<b>" + n + "</b> de " + Number(total) + '<span class="sr-only"> usinas sem ronda desta coluna, com a busca</span>' : conta._inteira.html;
      conta.title = buscando ? "Na busca: " + n + " de " + total + (total === "1" ? " usina" : " usinas") + " sem ronda desta coluna" : conta._inteira.dica;
      // no celular a pessoa vem fechada: a busca abre as que têm resultado, e fecha de volta só as que ela abriu
      if (buscando && n && !col.classList.contains("rm-aberta")) { abrir(col, true); col._pelaBusca = true; }
      else if (!buscando && col._pelaBusca) { abrir(col, false); col._pelaBusca = false; }
    });
    quadro.hidden = !achou;
    quadro.style.setProperty("--n", Math.max(1, aVista));
    setas();
  }
  function abrir(col, sim) {
    col.classList.toggle("rm-aberta", sim);
    col.querySelector(".rm-abre").setAttribute("aria-expanded", sim ? "true" : "false");
  }
  function setas() {
    var q = vivo().querySelector(".rm-quadro");
    if (!q) return;
    var volta = q.parentNode.querySelector(".rm-seta--volta"), vai = q.parentNode.querySelector(".rm-seta--vai"), foco = document.activeElement;
    volta.hidden = q.hidden || q.scrollLeft < 8;
    vai.hidden = q.hidden || q.scrollWidth - q.clientWidth - q.scrollLeft < 8;
    // chegou à ponta pelo teclado: a seta some, e o foco passa para a outra em vez de se perder
    if (foco === vai && vai.hidden && !volta.hidden) volta.focus({preventScroll: true});
    else if (foco === volta && volta.hidden && !vai.hidden) vai.focus({preventScroll: true});
  }
  function andar(seta) {
    var q = seta.parentNode.querySelector(".rm-quadro"), col = q.querySelector(".rm-col:not([hidden])");
    if (!col) return;
    var vao = parseFloat(getComputedStyle(q).columnGap) || 0, larga = col.getBoundingClientRect().width + vao;
    var passo = Math.max(1, Math.floor((q.clientWidth + vao) / larga)) * larga;            // as colunas inteiras à vista
    q.scrollBy({left: seta.matches(".rm-seta--volta") ? -passo : passo,
                behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth"});
  }
  // o texto vem pronto do servidor, com uma linha "- ..." por cartão e na mesma ordem. Com a busca ligada vão só as usinas à
  // vista, e a mensagem diz isso: copiar as 18 de quem mostra 2 cobraria o que a pessoa não viu
  function cobranca(col, texto) {
    var lis = col.querySelectorAll(".rm-corpo > li"), i = 0, n = 0;
    var linhas = texto.split("\n").filter(function (l) {
      if (l.slice(0, 2) !== "- ") return true;
      var li = lis[i++], ok = !li || !li.hidden;
      if (ok) n++;
      return ok;
    });
    if (n < lis.length) {
      var busca = vivo().querySelector('input[name="q"]').value.trim();
      linhas = linhas.map(function (l) {
        return l.replace(/^(Usinas .*: )\d+ \(de \d+ com ronda cobrada\)$/, function (_, inicio) { return inicio + n + " de " + lis.length + ' (só as da busca "' + busca + '")'; });
      });
    }
    return {texto: linhas.join("\n"), n: n};
  }
  function copiar(b) {
    var c = cobranca(b.closest(".rm-col"), b.getAttribute("data-rm-copiar")), texto = c.texto, n = c.n, nome = b.getAttribute("data-nome");
    function pronto(ok) {
      var i = b.querySelector("i"), s = b.querySelector("span"), aviso = vivo().querySelector("[data-rm-aviso]");
      function por(feito, icone, rotulo, frase) {
        if (feito) b.setAttribute("data-feito", feito); else b.removeAttribute("data-feito");
        i.className = "ph ph-" + icone; s.textContent = rotulo;
        if (aviso) aviso.textContent = frase;
      }
      b.style.minWidth = b.offsetWidth + "px";           // "18 copiadas" é mais curto: sem isto o botão encolhia debaixo do mouse
      if (ok) por("sim", "check", n + (n === 1 ? " copiada" : " copiadas"), "Cobrança de " + nome + " copiada, com " + n + (n === 1 ? " usina." : " usinas."));
      else por("nao", "x", "Não copiou", "A cobrança de " + nome + " não foi copiada.");
      clearTimeout(b._volta);
      b._volta = setTimeout(function () { por("", "copy", "Copiar cobrança", ""); b.style.minWidth = ""; }, 2000);
    }
    function reserva() {                                  // sem a permissão da área de transferência (ou fora do https)
      var t = document.createElement("textarea"), ok = false;
      t.value = texto;
      t.className = "sr-only";
      document.body.appendChild(t);
      t.focus({preventScroll: true});
      t.select();
      try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
      document.body.removeChild(t);
      b.focus({preventScroll: true});
      pronto(ok);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(texto).then(function () { pronto(true); }, reserva);
    else reserva();
  }
  document.addEventListener("click", function (ev) {
    var b = ev.target.closest && ev.target.closest(".rm-copiar, .rm-seta, .rm-abre");
    if (!b) return;
    if (b.matches(".rm-copiar")) copiar(b);
    else if (b.matches(".rm-seta")) andar(b);
    else { var col = b.closest(".rm-col"); abrir(col, !col.classList.contains("rm-aberta")); col._pelaBusca = false; }
  });
  // pelo teclado, o foco numa coluna cortada traz a coluna inteira; com o mouse não, porque o quadro andaria debaixo do clique
  document.addEventListener("focusin", function (ev) {
    var col = ev.target.closest && ev.target.closest(".rm-quadro .rm-col"), q = col && col.parentNode;
    if (!col || q.scrollWidth <= q.clientWidth || !ev.target.matches(":focus-visible")) return;
    // para no começo de uma coluna: no meio dela o encaixe do quadro (scroll-snap) devolvia tudo ao lugar
    var falta = col.offsetLeft + col.offsetWidth - q.clientWidth;
    if (col.offsetLeft < q.scrollLeft) q.scrollLeft = col.offsetLeft;
    else if (falta > q.scrollLeft) q.scrollLeft = [].find.call(q.children, function (c) { return !c.hidden && c.offsetLeft >= falta; }).offsetLeft;
  });
  document.addEventListener("scroll", function (ev) { if (ev.target.classList && ev.target.classList.contains("rm-quadro")) setas(); }, true);
  window.addEventListener("resize", setas);
  window.addEventListener("load", setas);                // a letra chegou: a largura muda

  // os números abrem e fecham no botão KPIs. A escolha fica na moldura, que a troca de filtro ou de aba não refaz
  function kpis(abre) {
    var tela = document.querySelector(".rd-tela"), b = vivo().querySelector("[data-rd-kpis]");
    if (abre !== undefined) tela.classList.toggle("rd-com-kpis", abre);
    if (b) b.setAttribute("aria-expanded", tela.classList.contains("rd-com-kpis") ? "true" : "false");
  }
  document.addEventListener("click", function (ev) {
    var b = ev.target.closest && ev.target.closest("[data-rd-kpis]");
    if (!b) return;
    kpis(b.getAttribute("aria-expanded") !== "true");
    window.dispatchEvent(new Event("resize"));           // a lista e o quadro refazem a conta da altura
  });

  function montar() {
    kpis();
    var v = vivo(), caixa = v.querySelector(".rm-caixa"), pessoas = v.querySelectorAll(".rm-col");
    if (window.FiltrosOS) FiltrosOS.montar(v);
    if (window.NexusOrdenar) NexusOrdenar(v);
    if (window.PaginasLista) PaginasLista.montar(v);
    if (caixa) caixa.classList.add("rm-dobra");           // sem script, no celular, todas ficam abertas
    if (pessoas.length === 1) abrir(pessoas[0], true);
    buscar();
  }
  // de onde veio o foco: a faixa (pelo nome dela) e o lugar do link nela. O índice na tela inteira levava quem ia das Rondas
  // ao Mural pelo teclado para outro link, porque o Mural tem links a mais no meio
  function lugar(foco, links) {
    var nav = foco.closest("nav");
    return {nav: nav ? nav.getAttribute("aria-label") : "", i: nav ? Array.prototype.indexOf.call(nav.querySelectorAll(links), foco) : 0};
  }
  function noLugar(l, links) {
    var nav = Array.prototype.filter.call(vivo().querySelectorAll("nav"), function (x) { return x.getAttribute("aria-label") === l.nav; })[0];
    return (nav && nav.querySelectorAll(links)[l.i]) || vivo().querySelector(links);
  }
  function trocar(url, empurra) {
    var meu = ++pedido, v = vivo(), links = "a[data-troca]", foco = document.activeElement;
    foco = v.contains(foco) && foco.matches(links) ? lugar(foco, links) : null;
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
      var f = foco && noLugar(foco, links);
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
