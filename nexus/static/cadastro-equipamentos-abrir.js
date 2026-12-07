/* static/cadastro-equipamentos-abrir.js — abrir a usina embaixo SEM recarregar a página (30/11/2026).

   Levi, em Base › Metas e equipamentos: "quando eu clico na usina, carrega um link para a parte ali do de para, as
   pendências somem e recarrega a página inteira. Porque ao invés de fazer isso, só não filtra os equipamentos aqui do de
   para abaixo". O clique numa usina (na tabela do "Conferir no Nexus" e na lista da esquerda) pede a mesma página com a
   usina, troca só o painel dela (#usina-aberta) e os botões do alto que levam a usina (#eq-acoes), marca a usina na lista
   e na tabela, e roda de novo os scripts do painel: o editor (cadastro-equipamentos.js) e o de-para (cadastro-depara.js),
   cujos ouvintes da rodada anterior se calam (`window.__eqVez`). O bloco do alto, a lista e o filtro ficam como estão.
   Rascunho não salvo no editor pede confirmação, como sair da página. Ctrl/Cmd/meio-clique abre noutra aba, como um link;
   leitura que falha segue o link (a página recarrega, como antes). */
(function () {
  "use strict";
  var painel = document.getElementById("usina-aberta");
  if (!painel || !window.fetch || !window.DOMParser || !window.history || !history.pushState) return;
  var pedido = 0;
  var SCRIPTS = ["cadastro-equipamentos.js", "cadastro-depara.js"];   // na ordem da página: o de-para avisa o editor

  function idDe(href) {
    try { return new URL(href, location.href).searchParams.get("usina") || ""; } catch (e) { return ""; }
  }
  function marcar(id) {
    Array.prototype.forEach.call(document.querySelectorAll("a.eq-item[data-eq-abrir]"), function (a) {
      var sel = a.getAttribute("data-eq-abrir") === String(id);
      a.classList.toggle("eq-item--sel", sel);
      if (sel) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
    Array.prototype.forEach.call(document.querySelectorAll(".eq-temas a[data-eq-abrir]"), function (a) {
      if (a.getAttribute("data-eq-abrir") === String(id)) a.setAttribute("aria-current", "true");
      else a.removeAttribute("aria-current");
    });
  }
  function rodarScripts(doc) {
    // cala as rodadas de agora ANTES (a usina nova pode não ter fonte, e o de-para velho não pode falar com o editor novo)
    var vez = window.__eqVez = window.__eqVez || {};
    vez.editor = (vez.editor || 0) + 1;
    vez.depara = (vez.depara || 0) + 1;
    SCRIPTS.forEach(function (nome) {
      var novo = doc.querySelector('script[src*="' + nome + '"]');
      Array.prototype.forEach.call(document.querySelectorAll('script[data-eq-rodada="' + nome + '"]'), function (s) { s.remove(); });
      if (!novo) return;
      var s = document.createElement("script");
      s.src = novo.getAttribute("src");
      s.async = false;                                   // na ordem: o editor antes do de-para
      s.setAttribute("data-eq-rodada", nome);
      document.body.appendChild(s);
    });
  }
  function trocar(doc, href, empurrar, rolar) {
    var novo = doc.getElementById("usina-aberta");
    if (!novo) return false;
    painel.innerHTML = novo.innerHTML;
    var acoes = document.getElementById("eq-acoes"), acoesNovas = doc.getElementById("eq-acoes");
    if (acoes && acoesNovas) acoes.replaceWith(document.importNode(acoesNovas, true));
    var id = idDe(href);
    var oculto = document.querySelector('#eq-filtros input[name="usina"]');
    if (id && !oculto) {
      oculto = document.createElement("input");
      oculto.type = "hidden"; oculto.name = "usina";
      document.getElementById("eq-filtros").appendChild(oculto);
    }
    if (oculto) { if (id) oculto.value = id; else oculto.remove(); }
    marcar(id);
    if (empurrar) history.pushState({eqUsina: id}, "", href);
    rodarScripts(doc);
    // os campos digitáveis do painel novo (a fonte e o Fracttal, lista-sugestoes.js): depois que o editor rodar, que é
    // quem troca a lista das fontes pelos textos
    setTimeout(function () { if (window.listaSugestoesReligar) window.listaSugestoesReligar(painel); }, 0);
    // o filtro da lista põe a busca e os filtros de agora nos formulários novos do painel
    var q = document.getElementById("eq-q");
    if (q) q.dispatchEvent(new Event("input", {bubbles: true}));
    if (rolar) {
      var grade = document.querySelector(".eq-grade") || painel;
      grade.scrollIntoView({block: "start"});
    }
    painel.setAttribute("tabindex", "-1");
    painel.focus({preventScroll: true});
    return true;
  }
  function abrir(href, empurrar, rolar) {
    var meu = ++pedido, fim = window.eqCarregando ? window.eqCarregando("Abrindo a usina…") : function () {};
    painel.setAttribute("aria-busy", "true");
    painel.classList.add("eq-painel--abrindo");
    return fetch(href, {credentials: "same-origin", headers: {"X-Requested-With": "fetch"}})
      .then(function (r) {
        // a sessão caiu (o login) ou o servidor errou: segue o link, como antes
        if (!r.ok || /\/entrar$/.test(new URL(r.url, location.href).pathname)) throw new Error("http " + r.status);
        return r.text();
      })
      .then(function (html) {
        if (meu !== pedido) return;                      // outro clique chegou depois: vale o dele
        var doc = new DOMParser().parseFromString(html, "text/html");
        if (!trocar(doc, href, empurrar, rolar)) throw new Error("sem painel");
      })
      .catch(function () { if (meu === pedido) location.href = href; })
      .then(function () {
        fim();
        if (meu !== pedido) return;
        painel.removeAttribute("aria-busy");
        painel.classList.remove("eq-painel--abrindo");
      });
  }

  document.addEventListener("click", function (ev) {
    var a = ev.target.closest && ev.target.closest("a[data-eq-abrir]");
    if (!a || ev.defaultPrevented || ev.button !== 0 || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey) return;
    ev.preventDefault();
    var href = a.getAttribute("href");
    if (idDe(href) === idDe(location.href) && painel.querySelector("#eq-editor, .eq-usina-cab")) {
      // a mesma usina: só leva até ela
      if (a.closest(".eq-temas")) (document.querySelector(".eq-grade") || painel).scrollIntoView({block: "start"});
      return;
    }
    if (window.__eqSujo && window.__eqSujo() &&
        !window.confirm("A estrutura tem mudanças não salvas, que se perdem. Abrir a outra usina mesmo assim?")) return;
    abrir(href, true, !!a.closest(".eq-temas"));
  });
  // o Voltar e o Avançar do navegador trocam o painel pelo da usina do endereço
  try { history.replaceState({eqUsina: idDe(location.href)}, "", location.href); } catch (e) { /* segue sem o Voltar */ }
  window.addEventListener("popstate", function (ev) {
    if (!ev.state || !("eqUsina" in ev.state)) return;
    abrir(location.href, false, false);
  });
})();
