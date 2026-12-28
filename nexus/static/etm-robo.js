/* A aba OS automáticas (Performance › Validação de dados; 28/12/2026): a barra da conferência, a janela "Ver a OS" e o
   Abrir, uma usina por pedido, com a barra de 0 a 100% e o número de cada OS na linha dela. */
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var raiz = $("rb"), barra = $("rb-barra"), msg = $("rb-msg"), botao = $("rb-abrir"), conferir = $("rb-conferir");
  if (!raiz || !barra) return;

  function andar(pct, texto) {
    barra.hidden = false;
    barra.setAttribute("aria-valuenow", pct);
    barra.querySelector("i>b").style.width = pct + "%";
    $("rb-barra-t").textContent = texto;
  }
  function dizer(texto, ruim) {
    msg.textContent = texto;
    msg.className = "cn-erro " + (ruim ? "cn-aviso" : "cn-ok");
    msg.hidden = false;
  }
  function pedir(url, corpo) {
    var op = { credentials: "same-origin", headers: { Accept: "application/json" } };
    if (corpo) { op.method = "POST"; op.headers["Content-Type"] = "application/json"; op.body = JSON.stringify(corpo); }
    return fetch(url, op).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) { return { ok: r.ok, status: r.status, j: j }; });
    });
  }

  // ── a conferência por trás ──
  var abrindo = false;
  function vigiar() {
    pedir(raiz.dataset.estado).then(function (r) {
      if (abrindo) return;
      if (r.ok && !r.j.rodando) { location.reload(); return; }
      if (r.ok) andar(r.j.pct, "Conferindo as estações: " + r.j.pct + "%");
      setTimeout(vigiar, 1500);
    }, function () { setTimeout(vigiar, 5000); });
  }
  if (raiz.dataset.rodando === "sim") vigiar();
  conferir.addEventListener("click", function () {
    conferir.disabled = true;
    andar(0, "Conferindo as estações: 0%");
    pedir(raiz.dataset.conferir, {}).then(function (r) {
      if (r.ok) { vigiar(); return; }
      conferir.disabled = false; barra.hidden = true; dizer(r.j.erro || "Não foi possível conferir agora.", true);
    }, function () { conferir.disabled = false; barra.hidden = true; dizer("Sem conexão com o Nexus. Tente de novo.", true); });
  });

  // ── a janela "Ver a OS" ──
  raiz.addEventListener("click", function (e) {
    var ver = e.target.closest("[data-ver]"), dlg = e.target.closest("dialog");
    if (ver) $(ver.dataset.ver).showModal();
    else if (dlg && (e.target === dlg || e.target.closest("[data-fechar]"))) dlg.close();
  });
  if (!botao) return;

  // ── as marcadas e o Abrir ──
  var todas = $("rb-todas");
  function marcas() { return [].slice.call(raiz.querySelectorAll(".rb-m")); }
  function marcadas() { return marcas().filter(function (m) { return m.checked && !m.disabled; }); }
  function rotulo() {
    var n = marcadas().length, vivas = marcas().filter(function (m) { return !m.disabled; }).length;
    botao.textContent = abrindo ? "Abrindo" : n === 1 ? "Abrir a OS" : n ? "Abrir as " + n + " OS" : "Abrir as OS";
    botao.disabled = !n || abrindo;
    todas.checked = !!n && n === vivas;
    todas.indeterminate = !!n && n < vivas;
    todas.disabled = !vivas || abrindo;
    if (!abrindo) $("rb-t").textContent = !vivas ? "Nenhuma OS para abrir" : vivas === 1 ? "1 OS pronta para abrir" : vivas + " OS prontas para abrir";
  }
  raiz.addEventListener("change", function (e) {
    if (e.target === todas) marcas().forEach(function (m) { if (!m.disabled) m.checked = todas.checked; });
    rotulo();
  });
  function naLinha(tr, r) {
    var td = tr.querySelector(".rb-os"), erro = td.querySelector("small");
    if (erro) erro.remove();
    if (r.ok) {
      var a = document.createElement("a");
      a.href = raiz.dataset.os + r.j.folio;
      a.textContent = "OS " + r.j.folio;
      td.replaceChildren(a);
    }
    var texto = r.ok ? r.j.aviso : r.j.erro || "O Nexus não respondeu.";
    if (texto) td.appendChild(document.createElement("small")).textContent = texto;
  }
  botao.addEventListener("click", function () {
    var fila = marcadas(), feitas = 0, falhas = 0, i = 0;
    if (!fila.length || abrindo) return;
    abrindo = true; msg.hidden = true; conferir.disabled = true;
    marcas().forEach(function (m) { m.dataset.solta = m.disabled ? "" : "1"; m.disabled = true; });
    rotulo();
    function fim(texto, ruim) {
      abrindo = false; barra.hidden = true; conferir.disabled = false;
      marcas().forEach(function (m) { if (m.dataset.solta === "1") m.disabled = false; });
      rotulo(); dizer(texto, ruim);
    }
    function proxima() {
      if (i >= fila.length) {
        var f = feitas === 1 ? "1 OS aberta." : feitas + " OS abertas.";
        fim(falhas ? f + " " + (falhas === 1 ? "1 não abriu" : falhas + " não abriram") + ": o motivo está na linha." : f, !!falhas);
        return;
      }
      var m = fila[i], tr = m.closest("tr"), n = fila.length, pct = Math.round(i / n * 100);
      andar(pct, "Abrindo a OS " + (i + 1) + " de " + n + ": " + pct + "%");
      pedir(raiz.dataset.abrir, { usina_id: +tr.dataset.usina }).then(function (r) {
        if (r.status === 401 && r.j.login) { location.href = r.j.login; return; }
        naLinha(tr, r);
        if (r.ok) { feitas++; m.checked = false; m.dataset.solta = ""; } else falhas++;
        i++; proxima();
      }, function () { fim("A conexão caiu. Confira de novo antes de abrir as que faltam.", true); });
    }
    proxima();
  });
  rotulo();
})();
