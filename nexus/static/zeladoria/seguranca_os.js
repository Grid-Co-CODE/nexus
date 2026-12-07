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

/* Levar à nota (osg_nota.py): escreve os dias fechados na nota da OS no Fracttal, com o login do Fracttal de quem clica.
   Sem a sessão do Fracttal, vai ao login dele e volta ao mural. */
(function () {
  "use strict";
  var aviso = document.getElementById("zm-aviso");
  function dizer(msg, erro) {
    if (!aviso) { window.alert(msg); return; }
    aviso.textContent = msg;
    aviso.classList.toggle("zo-aviso--erro", !!erro);
    aviso.hidden = false;
    aviso.scrollIntoView({block: "nearest"});
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-levar]");
    if (!b) return;
    b.disabled = true;
    var antes = b.textContent;
    b.textContent = "Levando…";
    fetch(window.nexusRota("/os/_nexus/osg/nota"), {method: "POST", credentials: "same-origin",
      headers: {"Content-Type": "application/json"}, body: JSON.stringify({numero: b.dataset.levar})})
      .then(function (r) { return r.json().then(function (j) { return {status: r.status, j: j}; }); })
      .then(function (x) {
        // o login do Fracttal ("login": endereço) ou, com a sessão encerrada junto, o Entrar do Nexus ("entrar")
        var destino = typeof x.j.login === "string" ? x.j.login : x.j.entrar;
        if (x.status === 401 && destino) { window.location.href = destino; return; }
        if (x.j.ok) {
          dizer(x.j.aviso || (x.j.levadas ? x.j.levadas + " dia(s) levado(s) à nota da OS " + b.dataset.levar + "." :
                                             "Nada esperava a nota."), !!x.j.aviso);
          b.remove();
          return;
        }
        dizer(x.j.erro || "Não deu para levar à nota agora.", true);
        b.disabled = false; b.textContent = antes;
      })
      .catch(function () { dizer("Sem resposta do Nexus agora. Nada foi marcado; tente de novo.", true);
                           b.disabled = false; b.textContent = antes; });
  });
})();
