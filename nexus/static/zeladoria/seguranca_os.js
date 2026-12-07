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

/* Os três pontos da linha (Levi, 06/12/2026: "pôr prazo, liberar o CPF... em uns 3 pontos quando a pessoa passa o mouse em
   cima da linha"; o modelo dos Extintores da Segurança, hs-tres). O menu é fixo na janela: a tabela rola de lado e
   cortaria um menu preso a ela. O Liberar CPF abre um diálogo só, fora da tabela. */
(function () {
  "use strict";
  var aberto = null;
  function fechar() {
    if (!aberto) return;
    aberto.menu.hidden = true;
    aberto.botao.setAttribute("aria-expanded", "false");
    aberto = null;
  }
  function abrir(botao) {
    var menu = botao.parentNode.querySelector(".zm-menu");
    if (!menu) return;
    fechar();
    menu.hidden = false;
    botao.setAttribute("aria-expanded", "true");
    var r = botao.getBoundingClientRect(), m = menu.getBoundingClientRect();
    var alto = window.innerHeight, largo = document.documentElement.clientWidth;
    var topo = r.bottom + 4 + m.height > alto - 8 ? Math.max(8, r.top - 4 - m.height) : r.bottom + 4;
    menu.style.top = topo + "px";
    menu.style.left = Math.max(8, Math.min(r.right - m.width, largo - m.width - 8)) + "px";
    aberto = {menu: menu, botao: botao};
    var primeiro = menu.querySelector("[role=menuitem]");
    if (primeiro) primeiro.focus({preventScroll: true});
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest(".zm-tres");
    if (b) { if (aberto && aberto.botao === b) fechar(); else abrir(b); return; }
    if (aberto && e.target.closest(".zm-menu [role=menuitem]")) { fechar(); return; }
    if (aberto && !e.target.closest(".zm-menu")) fechar();
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && aberto) { var b = aberto.botao; fechar(); b.focus(); }
  });
  window.addEventListener("resize", fechar);
  window.addEventListener("scroll", fechar, true);

  var dlg = document.getElementById("zm-liberar");
  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-liberar]");
    if (!b || !dlg || typeof dlg.showModal !== "function") return;
    dlg.querySelector('input[name="numero"]').value = b.dataset.liberar;
    dlg.querySelector("[data-liberar-os]").textContent = b.dataset.liberar;
    dlg.showModal();
    dlg.querySelector('input[name="cpf"]').focus();
  });
  if (dlg) dlg.addEventListener("click", function (e) {
    if (e.target.closest("[data-fechar]") || e.target === dlg) dlg.close();
  });
})();

/* Os filtros: o painel do Histórico (filtros.js) escreve nos campos do formulário e dispara o change, campo a campo; aqui
   o formulário vai uma vez só, com todos. A busca filtra as linhas enquanto se digita, sem ir ao servidor. */
(function () {
  "use strict";
  var form = document.querySelector(".zm-filtros"), q = document.getElementById("flt-busca");
  if (!form) return;
  var vai = null, mudou = {};
  var per = document.getElementById("flt-periodo"), de = document.getElementById("flt-de"),
      ate = document.getElementById("flt-ate");
  // o Período e as datas andam juntos: escolher um período pronto limpa as datas; pôr uma data é escolher as datas; tirar
  // as duas volta ao padrão. O painel escreve campo a campo no mesmo instante: decide-se com tudo o que mudou junto.
  function acertarPeriodo() {
    if (!per || !de || !ate) return;
    var comData = !!(de.value || ate.value);
    if (mudou[per.id] && per.value !== "datas") { de.value = ""; ate.value = ""; }
    else if ((mudou[de.id] || mudou[ate.id]) && comData) per.value = "datas";
    else if (per.value === "datas" && !comData) per.value = per.getAttribute("data-zf-padrao") || "14";
  }
  form.addEventListener("change", function (e) {
    if (e.target === q) return;
    mudou[e.target.id] = true;
    clearTimeout(vai);
    vai = setTimeout(function () { acertarPeriodo(); mudou = {}; form.submit(); }, 0);
  });
  var limpar = document.getElementById("zm-limpar");
  if (limpar) limpar.addEventListener("click", function () { window.location.href = limpar.dataset.ir; });
  function sem(s) { return String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/\s+/g, " ").trim(); }
  function buscar() {
    var t = sem(q.value), n = 0;
    var linhas = document.querySelectorAll(".zm-t tbody tr[data-os]");
    [].forEach.call(linhas, function (tr) {
      var ve = !t || tr.dataset.busca.indexOf(t) >= 0;
      tr.hidden = !ve;
      if (ve) n++;
    });
    var nada = document.getElementById("zm-nada-busca");
    if (nada) nada.hidden = !(linhas.length && !n);
  }
  if (q) {
    q.addEventListener("input", buscar);
    q.addEventListener("keydown", function (e) { if (e.key === "Enter") e.preventDefault(); });
    if (q.value) buscar();
  }
})();
