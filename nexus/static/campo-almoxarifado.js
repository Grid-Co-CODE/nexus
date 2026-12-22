/* Almoxarifado do Usinas 360° (21/12/2026). A barra, os números que filtram e o "Mostrar mais" são o
   filtro-local.js do Almoxarifado do PCM (22/12/2026, Levi: "padronize"). Aqui, só o que a escolha refaz além da lista: o % do
   mês e o mês a mês, as recontagens, o Por técnico, as usinas das peças, os grupos da Visão geral (somados das usinas de cada
   um que o filtro deixa) e os links que levam o filtro às outras abas. A mesma conta do `andamento.contas`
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

  // ── a Visão geral: cada grupo é a soma das usinas dele (data-fl-parte) que passam no filtro ──
  var grupos = todos("tr[data-amx-grupo]");
  function somar(ps) {
    var mes = pct(ps.map(function (p) { return p.dataset.sit || "fora"; }));
    function soma(k) { return ps.reduce(function (n, p) { return n + Number(p.dataset[k]); }, 0); }
    return {pct: mes.txt, ov: mes.txt.replace(/\D/g, ""), usinas: mes.total, ok: mes.ok, abaixo: soma("ab"), avariadas: soma("av"),
            nunca: ps.filter(function (p) { return p.dataset.sit === "nunca"; }).length};
  }
  function preencher(caixa, s) {
    s.de = caixa.matches("tr") ? (s.usinas ? s.ok + " de " + s.usinas : "fora da conta") : s.ok + " de " + s.usinas + " usinas";
    caixa.querySelectorAll("[data-amx-n]").forEach(function (e) {
      e.textContent = s[e.dataset.amxN];
      if (e.dataset.cor) e.classList.toggle(e.dataset.cor, s[e.dataset.amxN] > 0);
      if (e.dataset.amxN === "pct" && e.closest("td")) e.closest("td").setAttribute("data-ov", s.ov);
    });
  }
  function geral() {
    var todas = [];
    grupos.forEach(function (tr) {
      var ps = Array.prototype.filter.call(tr.querySelectorAll("[data-fl-parte]"), function (p) { return !p.hidden; });
      todas = todas.concat(ps);
      preencher(tr, somar(ps));
    });
    preencher(um("[data-amx-total]"), somar(todas));
  }

  document.addEventListener("filtro-local", function (ev) {
    if (ev.detail.form.id !== "amx-f") return;
    if (grupos.length) geral();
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
    // as outras abas abrem com a mesma escolha; o vazio também vai (quem limpou o próprio nome não o recebe de volta)
    var estado = window.FiltroLocal["amx-f"].estado;
    todos("[data-amx-leva]").forEach(function (a) {
      var u = new URL(a.href), fixo = a.getAttribute("data-amx-leva").split(" ");
      ev.detail.form.querySelectorAll("select[data-fl]").forEach(function (s) {
        if (fixo.indexOf(s.name) < 0) u.searchParams.set(s.name, estado[s.name] || "");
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
