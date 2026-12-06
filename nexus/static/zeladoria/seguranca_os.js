/* O mural Segurança das OS (06/12/2026, nexus/torres/zeladoria/seguranca_os.py): o toque no dia abre o que foi enviado
   numa gaveta, sem sair do mural. Sem JavaScript (ou se a gaveta falhar), o link abre a página do dia. */
(function () {
  "use strict";
  var gaveta = document.getElementById("zm-gaveta"), corpo = document.getElementById("zm-gaveta-corpo");
  if (!gaveta || typeof gaveta.showModal !== "function") return;
  document.addEventListener("click", function (e) {
    var a = e.target.closest("a.zm-dia[href]");
    if (!a || e.ctrlKey || e.metaKey || e.shiftKey) return;
    e.preventDefault();
    corpo.innerHTML = '<p class="mudo">Abrindo o dia…</p>';
    gaveta.showModal();
    var url = a.href + (a.href.indexOf("?") >= 0 ? "&" : "?") + "parcial=1";
    fetch(url, {credentials: "same-origin"}).then(function (r) {
      if (!r.ok && r.status !== 503) throw new Error(String(r.status));
      return r.text();
    }).then(function (html) { corpo.innerHTML = html; })
      .catch(function () { window.location.href = a.href; });
  });
  gaveta.addEventListener("click", function (e) {
    if (e.target.closest("[data-fechar]") || e.target === gaveta) gaveta.close();
  });
})();
