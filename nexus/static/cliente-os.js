/* O card da OS numa janela por cima da tela do cliente (16/12/2026), como no Histórico do OS Creator: o clique no número
   da OS não sai da tela; abre o card (campo/_os_card.html pela rota da OS com ?parcial=1) e o X, o fundo escuro, o Esc
   e o Fechar voltam para onde estava. O link continua sendo um link: com Ctrl, com o botão do meio ou sem JS, abre a
   página da OS. Se a janela não consegue o card (o Fracttal fora, a sessão que venceu), vai para a página, que explica.
   O PDF baixa pelo Nexus e o botão diz "Gerando o PDF..." até ele chegar (com as fotos, leva alguns segundos).
   Desde 25/12/2026 serve também às telas do técnico (/t/tecnico/os/<número>), com o mesmo card. */
(function () {
  "use strict";
  var ROTA = /\/t\/(?:campo\/cliente|tecnico)\/os\/(\d+)\/?$/;
  var janela = null, corpo = null, voltaFoco = null;

  function montar() {
    if (janela) return;
    janela = document.createElement("div");
    janela.className = "osx os-modal";
    janela.hidden = true;
    janela.innerHTML = '<div class="os-modal-fundo" data-fechar></div>'
      + '<div class="os-modal-card" role="dialog" aria-modal="true" aria-label="Ordem de serviço">'
      + '<button type="button" class="os-modal-x" data-fechar aria-label="Fechar">&times;</button>'
      + '<div class="os-modal-corpo"></div></div>';
    document.body.appendChild(janela);
    corpo = janela.querySelector(".os-modal-corpo");
    janela.addEventListener("click", function (e) {
      if (e.target.closest("[data-fechar]")) { e.preventDefault(); fechar(); return; }
      var pdf = e.target.closest("[data-pdf]");
      if (pdf) baixarPdf(e, pdf);
    });
  }

  function fechar() {
    if (!janela || janela.hidden) return;
    janela.hidden = true;
    corpo.innerHTML = "";
    document.documentElement.style.overflow = "";
    if (voltaFoco) voltaFoco.focus();
  }

  function abrir(link, numero) {
    montar();
    voltaFoco = link;
    corpo.innerHTML = '<div class="os-carga" role="status"><div class="os-carga-anel"></div><div>Abrindo a OS ' + numero + "…</div></div>";
    janela.hidden = false;
    document.documentElement.style.overflow = "hidden";
    janela.querySelector(".os-modal-x").focus();
    var url = link.pathname + (link.search ? link.search + "&" : "?") + "parcial=1";
    fetch(url, {credentials: "same-origin", headers: {"X-Requested-With": "fetch"}})
      .then(function (r) {
        var tipo = r.headers.get("Content-Type") || "";
        if (!r.ok || r.redirected || tipo.indexOf("text/html") < 0) throw new Error("sem o card");
        return r.text();
      })
      .then(function (html) {
        if (janela.hidden) return;
        corpo.innerHTML = html;
        var t = corpo.querySelector(".det-os");
        if (t) janela.querySelector("[role=dialog]").setAttribute("aria-label", t.textContent);
      })
      .catch(function () { window.location.href = link.href; });
  }

  function baixarPdf(e, a) {
    if (e.ctrlKey || e.metaKey || e.shiftKey || e.button === 1 || !window.fetch) return;
    e.preventDefault();
    if (a.getAttribute("aria-busy") === "true") return;
    var t = a.querySelector("[data-pdf-t]"), msg = a.closest(".det").querySelector("[data-os-msg]");
    a.setAttribute("aria-busy", "true");
    if (t) t.textContent = "Gerando o PDF…";
    if (msg) msg.hidden = true;
    fetch(a.href, {credentials: "same-origin"})
      .then(function (r) {
        if (!r.ok || (r.headers.get("Content-Type") || "").indexOf("application/pdf") < 0) throw new Error("sem o PDF");
        var nome = (r.headers.get("Content-Disposition") || "").match(/filename\*=UTF-8''([^;]+)/);
        return r.blob().then(function (b) { return {b: b, nome: nome ? decodeURIComponent(nome[1]) : "OS.pdf"}; });
      })
      .then(function (x) {
        var u = URL.createObjectURL(x.b), l = document.createElement("a");
        l.href = u; l.download = x.nome; document.body.appendChild(l); l.click(); l.remove();
        setTimeout(function () { URL.revokeObjectURL(u); }, 30000);
      })
      .catch(function () {
        if (msg) { msg.textContent = "Não consegui gerar o PDF agora. Tente de novo em instantes."; msg.hidden = false; }
      })
      .then(function () { a.removeAttribute("aria-busy"); if (t) t.textContent = "PDF"; });
  }

  document.addEventListener("click", function (e) {
    if (e.defaultPrevented || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    var link = e.target.closest("a[href]");
    if (!link || link.target === "_blank" || link.closest(".os-modal")) return;
    if (link.origin !== window.location.origin) return;
    var m = ROTA.exec(link.pathname);
    if (!m) {
      var pdf = e.target.closest(".osx-pagina [data-pdf]");
      if (pdf) baixarPdf(e, pdf);
      return;
    }
    e.preventDefault();
    abrir(link, m[1]);
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && janela && !janela.hidden) fechar();
  });
})();
