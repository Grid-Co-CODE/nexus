/* Almoxarifado das minhas usinas (Usinas 360°, 21/12/2026). A barra, os números que filtram e o "Mostrar mais" são o
   filtro-local.js do Almoxarifado do PCM (22/12/2026, Levi: "padronize"). Aqui, só o que a escolha refaz além da lista: o % do
   mês e o mês a mês, as recontagens, o Por técnico, as usinas das peças e o link da outra aba. A mesma conta do `andamento.contas`
   e do `por_tecnico`: a usina fora da conta não entra. E o Copiar cobrança. Nada vai ao servidor. */
(function () {
  "use strict";
  var raiz = document.querySelector("[data-amx]");
  if (!raiz) return;

  function um(sel) { return raiz.querySelector(sel); }
  function todos(sel) { return Array.prototype.slice.call(raiz.querySelectorAll(sel)); }
  function escrever(sel, txt) { var e = um(sel); if (e) e.textContent = txt; }
  var linhas = todos("tr[data-fl-linha]");

  function pct(sits) {
    var contam = sits.filter(function (s) { return s !== "fora"; });
    var ok = contam.filter(function (s) { return s === "auditada"; }).length;
    return {ok: ok, total: contam.length, txt: contam.length ? Math.round(100 * ok / contam.length) + "%" : "–"};
  }

  // a pior proporção primeiro, a usina sem técnico no fim
  function porTecnico(ficam) {
    var caixa = um("[data-amx-tecnicos]"), g = {};
    if (!caixa) return;
    ficam.forEach(function (tr) {
      if (tr.dataset.fSituacao === "fora") return;
      var id = tr.dataset.tec, o = g[id] = g[id] || {sem: !id, nome: tr.dataset.tecNome, ok: 0, n: 0};
      o.n += 1;
      if (tr.dataset.fSituacao === "auditada") o.ok += 1;
    });
    var ls = Object.keys(g).map(function (k) { return g[k]; }).sort(function (a, b) {
      return a.sem - b.sem || a.ok / a.n - b.ok / b.n || a.nome.localeCompare(b.nome, "pt-BR");
    });
    var ul = caixa.querySelector("ul");
    ul.textContent = "";
    ls.forEach(function (o) {
      var li = document.createElement("li"), nome = document.createElement("span"), n = document.createElement("b");
      nome.textContent = o.nome;
      if (o.sem) nome.className = "mudo";
      n.textContent = o.ok + " / " + o.n;
      n.className = o.ok === o.n ? "alm-ok" : o.ok ? "alm-aviso" : "alm-falta";
      li.appendChild(nome);
      li.appendChild(n);
      ul.appendChild(li);
    });
    caixa.hidden = !ls.length;
  }

  document.addEventListener("filtro-local", function (ev) {
    if (ev.detail.form.id !== "amx-f") return;
    var passa = window.FiltroLocal["amx-f"].passa;
    // sem o número clicado: escolher "A refazer" não muda o % do mês
    var ficam = linhas.filter(function (tr) { return passa(tr, "situacao"); }), ids = {};
    ficam.forEach(function (tr) { if (tr.dataset.id) ids[tr.dataset.id] = true; });
    escrever("[data-amx-usinas]", Object.keys(ids).length);
    if (um("[data-amx-pct]")) {
      var mes = pct(ficam.map(function (tr) { return tr.dataset.fSituacao; }));
      escrever("[data-amx-pct]", mes.txt);
      escrever("[data-amx-de]", mes.ok + " de " + mes.total + " usinas");
      escrever("[data-amx-fora]", ficam.length - mes.total);
      todos("[data-amx-mes]").forEach(function (b, i) {
        b.textContent = pct(ficam.map(function (tr) { return tr.dataset.meses.split("|")[i]; })).txt;
      });
      porTecnico(ficam);
    }
    var rec = um("[data-amx-recontagens]");
    if (rec) {
      var ha = false;
      rec.querySelectorAll("tr[data-usina]").forEach(function (tr) {
        tr.hidden = !ids[tr.dataset.usina];
        ha = ha || !tr.hidden;
      });
      rec.hidden = !ha;
    }
    // a outra aba abre com o mesmo cliente, a mesma usina e o mesmo supervisor
    var agora = new URL(location.href).searchParams;
    todos(".amx-abas a").forEach(function (a) {
      var u = new URL(a.href);
      ["cliente", "usina", "supervisor"].forEach(function (k) {
        if (agora.get(k)) u.searchParams.set(k, agora.get(k)); else u.searchParams.delete(k);
      });
      a.href = u.pathname + u.search;
    });
  });

  // ── o Copiar cobrança: a mensagem pronta vai para a área de transferência ──
  raiz.querySelectorAll("[data-amx-copiar]").forEach(function (b) {
    b.addEventListener("click", function () {
      var texto = b.getAttribute("data-amx-copiar"), antes = b.textContent;
      function pronto(ok) {
        b.textContent = ok ? "Copiada" : "Não copiou";
        setTimeout(function () { b.textContent = antes; }, 1800);
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(texto).then(function () { pronto(true); }, function () { pronto(false); });
      } else {
        var t = document.createElement("textarea");
        t.value = texto;
        document.body.appendChild(t);
        t.select();
        var ok = false;
        try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
        document.body.removeChild(t);
        pronto(ok);
      }
    });
  });
})();
