/* Fechamento do mês (29/12/2026): a linha abre a ficha da ocorrência na gaveta. A ficha vem pronta do servidor
   (/t/cos/fechamento/ficha), para a página não carregar o texto de todas. */
(function () {
  "use strict";
  var gaveta = document.getElementById("fm-gaveta");
  if (!gaveta || !gaveta.showModal) return;
  var corpo = gaveta.querySelector("[data-fm-corpo]"), pedido = 0;

  function aviso(texto) {
    var p = document.createElement("p");
    p.id = "fm-titulo";
    p.setAttribute("role", "status");
    p.textContent = texto;
    var b = document.createElement("button");              // no celular a gaveta cobre a tela: sem ele não há como sair
    b.type = "button"; b.className = "gc-btn gc-btn--contorno"; b.textContent = "Fechar";
    b.setAttribute("data-fm-fechar", "");
    corpo.replaceChildren(p, b);
  }
  function abrir(tr) {
    var meu = ++pedido;
    aviso("Abrindo a ocorrência…");
    if (!gaveta.open) gaveta.showModal();
    window.nexusPedir(gaveta.getAttribute("data-url") + "?registro=" + encodeURIComponent(tr.getAttribute("data-registro"))).then(function (d) {
      if (meu !== pedido) return;                          // já abriram outra
      corpo.innerHTML = d.html;                            // montado pelo servidor, com o texto escapado pelo Jinja
      corpo.querySelector("[data-fm-fechar]").focus();
    }).catch(function (e) { if (meu === pedido) aviso(e.message || "Não consegui abrir a ocorrência."); });
  }
  document.querySelectorAll(".fm-t tr[data-registro]").forEach(function (tr) {
    tr.addEventListener("click", function (e) { if (!e.target.closest("a")) abrir(tr); });
    tr.addEventListener("keydown", function (e) { if (e.key === "Enter" && e.target === tr) abrir(tr); });
  });
  // o clique que cai no próprio <dialog> foi no véu: o conteúdo mora no corpo
  gaveta.addEventListener("click", function (e) { if (e.target === gaveta || e.target.closest("[data-fm-fechar]")) gaveta.close(); });
  gaveta.addEventListener("close", function () { pedido++; });
})();
