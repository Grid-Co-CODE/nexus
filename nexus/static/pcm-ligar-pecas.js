/* Ligar peças do catálogo a um almoxarifado (01/12/2026). Tudo o que depende do Fracttal mora na ponte do login dele
   (/os/_nexus/inventario/ligar: o cookie só chega em /os); os endereços vêm dos data-* do formulário, postos pela raiz, e passam
   pelo nexusRota. A ordem: a lista dos almoxarifados (lida no Fracttal), o escolhido traz as peças do catálogo que ainda não
   estão ligadas a ele, a busca filtra a lista, e o Ligar manda as marcadas (no máximo data-lg-max). O ok recarrega a página, que
   mostra o aviso e as últimas ligações; o erro aparece no formulário, com o link do login quando falta. */
(function () {
  var form = document.querySelector("[data-lg-form]");
  if (!form) return;
  var almox = form.querySelector("#lg-almox"), busca = form.querySelector("#lg-busca");
  var lista = form.querySelector("[data-lg-lista]"), conta = form.querySelector("[data-lg-conta]");
  var erro = form.querySelector("[data-lg-erro]"), btn = form.querySelector("[data-lg-btn]");
  var max = parseInt(form.getAttribute("data-lg-max"), 10) || 30;
  var pecas = [], marcadas = {};

  function rota(attr) { return window.nexusRota(form.getAttribute(attr)); }
  function chave(t) { return (t || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/\s+/g, " ").trim(); }
  function limpar(el) { while (el.firstChild) el.removeChild(el.firstChild); }
  function json(r) {
    return r.json().then(function (d) { return {r: r, d: d || {}}; }, function () { return {r: r, d: {}}; });
  }
  function pedir(url, corpo) {
    var op = {credentials: "same-origin", headers: {"Accept": "application/json"}};
    if (corpo) { op.method = "POST"; op.headers["Content-Type"] = "application/json"; op.body = JSON.stringify(corpo); }
    return fetch(url, op).then(json);
  }
  function mostrarErro(texto, login) {
    limpar(erro);
    erro.appendChild(document.createTextNode(texto));
    if (typeof login === "string" && login) {
      erro.appendChild(document.createTextNode(" "));
      var a = document.createElement("a");
      a.href = login; a.textContent = "Entrar pelo Fracttal";
      erro.appendChild(a);
    }
    erro.hidden = false;
  }
  function semErro() { erro.hidden = true; limpar(erro); }
  function falhou(x, padrao) {
    mostrarErro(x.d.erro || (padrao + " (HTTP " + x.r.status + ")."), x.d.sessao_encerrada ? x.d.entrar : x.d.login);
  }

  function nMarcadas() { return Object.keys(marcadas).length; }
  function atualizar() {
    var n = nMarcadas();
    btn.disabled = !n;
    btn.textContent = n ? ("Ligar " + n + (n === 1 ? " peça" : " peças")) : "Ligar as peças marcadas";
    conta.textContent = almox.value ? (pecas.length + (pecas.length === 1 ? " peça ainda não ligada" : " peças ainda não ligadas") +
      (n ? " · " + n + " de no máximo " + max + " marcadas" : "")) : "";
  }

  function desenhar() {
    limpar(lista);
    var q = chave(busca.value), mostradas = 0;
    pecas.forEach(function (p) {
      if (q && chave(p.codigo + " " + p.nome).indexOf(q) < 0) return;
      if (mostradas >= 200 && !marcadas[p.id]) return;     // a lista longa só mostra as 200 primeiras: a busca acha o resto
      mostradas++;
      var li = document.createElement("li"), rot = document.createElement("label"), cx = document.createElement("input");
      li.className = "lg-l";
      cx.type = "checkbox"; cx.value = p.id; cx.checked = !!marcadas[p.id];
      cx.addEventListener("change", function () {
        if (cx.checked) {
          if (nMarcadas() >= max) { cx.checked = false; mostrarErro("No máximo " + max + " peças por vez."); return; }
          marcadas[p.id] = true;
        } else { delete marcadas[p.id]; }
        semErro(); atualizar();
      });
      var cod = document.createElement("span");
      cod.className = "alm-cod"; cod.textContent = p.codigo;
      rot.appendChild(cx); rot.appendChild(cod); rot.appendChild(document.createTextNode(" " + (p.nome || "")));
      li.appendChild(rot); lista.appendChild(li);
    });
    if (!mostradas) {
      var v = document.createElement("li");
      v.className = "lg-l mudo";
      v.textContent = almox.value ? (pecas.length ? "Nenhuma peça com essa busca." : "Todas as peças do catálogo já estão ligadas a este almoxarifado.") : "";
      lista.appendChild(v);
    }
    atualizar();
  }

  pedir(rota("data-lg-almox")).then(function (x) {
    limpar(almox);
    if (!x.r.ok || !x.d.ok) { falhou(x, "Não consegui ler os almoxarifados no Fracttal"); return; }
    var o = document.createElement("option");
    o.value = ""; o.textContent = x.d.almoxarifados.length ? "Escolha o almoxarifado" : "Nenhum almoxarifado ativo no Fracttal";
    almox.appendChild(o);
    var grupos = {};
    x.d.almoxarifados.forEach(function (a) {
      var k = chave(a.cliente) || "~";
      if (!grupos[k]) {
        grupos[k] = document.createElement("optgroup");
        grupos[k].label = a.cliente || "Sem cliente no Fracttal";
        almox.appendChild(grupos[k]);
      }
      var op = document.createElement("option");
      op.value = a.id; op.textContent = a.nome + (a.teste ? " (teste)" : "");
      grupos[k].appendChild(op);
    });
    almox.disabled = !x.d.almoxarifados.length;
  });

  almox.addEventListener("change", function () {
    pecas = []; marcadas = {}; busca.value = ""; semErro();
    busca.disabled = true; busca.placeholder = almox.value ? "Lendo as peças no Fracttal…" : "Escolha o almoxarifado antes";
    desenhar();
    if (!almox.value) return;
    pedir(rota("data-lg-pecas") + "?almox=" + encodeURIComponent(almox.value)).then(function (x) {
      if (!x.r.ok || !x.d.ok) { falhou(x, "Não consegui ler as peças no Fracttal"); return; }
      pecas = x.d.pecas || [];
      busca.disabled = false; busca.placeholder = "Código ou nome";
      desenhar();
    });
  });
  busca.addEventListener("input", desenhar);

  form.addEventListener("submit", function (ev) {
    ev.preventDefault();
    var ids = Object.keys(marcadas);
    if (!almox.value || !ids.length) return;
    btn.disabled = true; btn.textContent = "Ligando no Fracttal…"; semErro();
    pedir(rota("data-lg-ligar"), {almox: almox.value, itens: ids}).then(function (x) {
      if (x.r.ok && x.d.ok) { window.location.assign(x.d.volta || window.location.href); return; }
      falhou(x, "O Fracttal não ligou as peças");
      atualizar();
    }, function () { mostrarErro("Não consegui falar com o Nexus. Recarregue a página antes de repetir."); atualizar(); });
  });
})();
