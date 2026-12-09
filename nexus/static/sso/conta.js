/* A conta da empresa terceira (07/12/2026; nexus/sso/conta_rotas.py): a página do link de senha (#conta) e a lista
   das OS da empresa (#terceiro). O passe fica neste celular na mesma chave que a página da OS lê (osg.js, "osg-conta:"):
   entrou uma vez, abre todas as OS da empresa. */
(function () {
  "use strict";
  var CONTA = "osg-conta:";
  function $(id) { return document.getElementById(id); }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c];
    });
  }
  function ler(k) { try { return JSON.parse(localStorage.getItem(CONTA + k) || "null"); } catch (e) { return null; } }
  function gravar(k, v) { try { localStorage.setItem(CONTA + k, JSON.stringify(v)); } catch (e) {} }
  function apagar(k) { try { localStorage.removeItem(CONTA + k); } catch (e) {} }
  function aviso(msg, tipo) {
    var a = $("osg-aviso");
    if (!msg) { a.hidden = true; return; }
    a.className = "osg-aviso" + (tipo ? " " + tipo : "");
    a.textContent = msg;
    a.hidden = false;
    a.scrollIntoView({block: "nearest"});
  }
  async function pedir(url, corpo) {
    var cab = {"X-OSG-Passe": ler("passe") || ""};
    var op = {method: corpo ? "POST" : "GET", headers: cab, credentials: "same-origin"};
    if (corpo) { cab["Content-Type"] = "application/json"; op.body = JSON.stringify(corpo); }
    var r;
    try { r = await fetch(url, op); }
    catch (e) { return {ok: false, status: 0, json: {erro: "Sem internet agora. Tente de novo quando tiver sinal."}}; }
    var j = null;
    try { j = await r.json(); } catch (e) { j = {erro: "O Nexus respondeu de um jeito inesperado (" + r.status + ")."}; }
    if (r.status === 401) apagar("passe");
    return {ok: r.ok, status: r.status, json: j || {}};
  }
  function ddmm(iso) { return iso ? iso.slice(8, 10) + "/" + iso.slice(5, 7) : ""; }

  // ── o link de senha ───────────────────────────────────────────────────────────────────────────────────────────────
  var conta = $("conta");
  if (conta) {
    var URL_CONTA = window.nexusRota("/t/sso/conta/" + conta.dataset.codigo);
    $("conta-form").addEventListener("submit", async function (e) {
      e.preventDefault();
      var u = $("conta-usuario").value.trim().toLowerCase(), s1 = $("conta-senha").value, s2 = $("conta-senha2").value;
      if (!/^[a-z0-9._-]{3,40}$/.test(u)) { aviso("O usuário tem de 3 a 40 letras sem acento, números, ponto, hífen ou sublinhado, sem espaço."); $("conta-usuario").focus(); return; }
      if (s1.length < (+$("conta-senha").getAttribute("minlength") || 8)) { aviso("A senha está curta."); $("conta-senha").focus(); return; }
      if (s1 !== s2) { aviso("As duas senhas não são iguais."); $("conta-senha2").focus(); return; }
      var bt = e.target.querySelector("button");
      bt.disabled = true;
      aviso("");
      var r = await pedir(URL_CONTA, {usuario: u, senha: s1, senha2: s2});
      bt.disabled = false;
      if (!r.ok) { aviso(r.json.erro || "Não deu para salvar agora."); return; }
      gravar("passe", r.json.passe);
      gravar("empresa", r.json.empresa || "");
      $("conta-senha").value = $("conta-senha2").value = "";
      window.location.replace(r.json.ir);
    });
    return;
  }

  // ── a lista das OS da empresa ─────────────────────────────────────────────────────────────────────────────────────
  var BASE = window.nexusRota("/t/sso/terceiro/");
  // na entrada some o topo (a entrada do App de Campo, 08/12/2026)
  function mostrar(qual) {
    ["t-entrar", "t-lista"].forEach(function (id) { $(id).hidden = id !== qual; });
    document.body.classList.toggle("osg-entrando", qual === "t-entrar");
  }
  function telaEntrar() { mostrar("t-entrar"); $("t-usuario").focus(); }
  var SETA = '<svg class="osg-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 18l6-6-6-6"/></svg>';

  async function carregar() {
    if (!ler("passe")) { telaEntrar(); return; }
    var r = await pedir(BASE + "oss");
    if (!r.ok) {
      aviso(r.json.erro || "Não deu para abrir a lista agora.");
      if (r.status === 401) telaEntrar();
      return;
    }
    var j = r.json;
    gravar("empresa", j.empresa || "");
    // o bloco do dia do App: a empresa e quantos serviços estão em campo; cada serviço é um cartão que toca inteiro
    var abertos = j.oss.filter(function (o) { return o.aberta; }).length;
    var h = ['<div class="osg-hoje"><div class="osg-ola">' + esc(j.empresa || "Sua empresa") + '</div><div class="osg-mini"><b>' +
             abertos + '</b> ' + (abertos === 1 ? "serviço em campo" : "serviços em campo") + '</div></div>'];
    if (!j.oss.length) {
      h.push('<section class="osg-cartao osg-cheio"><h2 class="osg-h2">Nenhum serviço em campo</h2><p class="osg-texto osg-mudo">Quando a ' +
             'zeladoria da Grid Co. criar um serviço para a empresa, ele aparece aqui.</p></section>');
    } else {
      h.push('<h2 class="osg-grupo">Serviços</h2>');
      // os em campo primeiro (o de hoje no polegar); os fechados, aguardando a revisão, embaixo
      j.oss.slice().sort(function (a, b) { return (b.aberta ? 1 : 0) - (a.aberta ? 1 : 0); }).forEach(function (o) {
        var quando = o.data ? (o.fim ? ddmm(o.data) + " a " + ddmm(o.fim) : "desde " + ddmm(o.data)) : "";
        var st = o.aberta ? '<span class="osg-st osg-st-verde">Em campo</span>' : '<span class="osg-st osg-st-amarelo">' + esc(o.status_nome || "Fechado") + '</span>';
        h.push('<a class="osg-tk" href="' + esc(o.link) + '"><span class="osg-lin1"><span class="osg-os">' + esc(o.rotulo || ("OS " + o.numero)) + '</span>' + st + SETA + '</span>' +
               '<span class="osg-tk-tit">' + esc(o.servico || "Serviço") + '</span><span class="osg-tk-sub">' +
               esc([o.usina, quando].filter(Boolean).join(" · ")) + '</span></a>');
      });
    }
    h.push('<div class="osg-rodape"><span>Entrou como ' + esc(j.usuario || "") + '</span>' +
           '<button class="osg-bt osg-bt-peq" type="button" data-acao="sair" title="Apaga a conta deste celular">Sair deste celular</button></div>');
    $("t-lista").innerHTML = h.join("");
    mostrar("t-lista");
  }

  $("t-entrar-form").addEventListener("submit", async function (e) {
    e.preventDefault();
    var bt = e.target.querySelector("button");
    bt.disabled = true;
    aviso("");
    var r = await pedir(BASE + "entrar", {usuario: $("t-usuario").value, senha: $("t-senha").value});
    bt.disabled = false;
    if (!r.ok) { aviso(r.json.erro || "Não deu para entrar agora."); return; }
    gravar("passe", r.json.passe);
    gravar("empresa", r.json.empresa || "");
    $("t-senha").value = "";
    carregar();
  });
  $("t-lista").addEventListener("click", function (e) {
    var b = e.target.closest("[data-acao=sair]");
    if (!b) return;
    apagar("passe"); apagar("empresa");
    aviso("");
    telaEntrar();
  });
  carregar();
})();
