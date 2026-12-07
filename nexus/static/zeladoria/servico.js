/* A revisão do serviço de zeladoria (07/12/2026; nexus/torres/zeladoria/servico_os.py): lê o padrão da OS (a última de
   Zeladoria da usina no Fracttal), preenche o formulário e aprova, criando a OS já concluída. E o Copiar link. */
(function () {
  "use strict";
  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-copiar]");
    if (!b) return;
    var campo = b.parentNode.querySelector(".zo-link");
    function feito() { var t = b.textContent; b.textContent = "Copiado"; setTimeout(function () { b.textContent = t; }, 1600); }
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(b.dataset.copiar).then(feito, function () { campo.select(); });
    else { campo.select(); try { document.execCommand("copy"); feito(); } catch (err) {} }
  });

  // as fotos do checklist vão às subtarefas da OS já criada em lotes curtos (servico_os.fotos), até acabar ou parar; o
  // último lote conclui a OS que nasceu Em Verificação
  async function levarFotos(url, aviso, total) {
    var foram = 0;
    for (var volta = 0; volta < 100; volta++) {
      aviso("Levando as fotos do checklist às subtarefas: " + foram + (total ? " de " + total : "") + "…");
      var r = await pedir(url, {});
      if (!r.ok) { aviso(r.j.erro || "As fotos pararam no meio.", true, r.j.login); return false; }
      foram += r.j.levadas || 0;
      if (!r.j.faltam) return true;
      if (!r.j.levadas) { aviso(r.j.faltam + " foto(s) não foram. Tente de novo.", true); return false; }
    }
    return false;
  }
  document.addEventListener("click", async function (e) {
    var b = e.target.closest("[data-fotos]");
    if (!b) return;
    var caixaF = document.getElementById("zs-fotos-estado");
    b.disabled = true;
    function aviso(t, erro) { caixaF.firstChild.textContent = t + " "; caixaF.className = erro ? "aviso zo-aviso--erro" : "aviso"; }
    if (await levarFotos(b.dataset.fotos, aviso)) { aviso("As fotos estão na OS, concluída no Fracttal."); setTimeout(function () { window.location.reload(); }, 1200); }
    else b.disabled = false;
  });

  var caixa = document.getElementById("zs-aprovar");
  if (!caixa) return;
  var form = document.getElementById("zs-form"), estado = document.getElementById("zs-estado");
  var subs = [], classif = {c1: "", c2: ""};
  function dizer(t, erro, login) {
    estado.textContent = t;
    estado.className = erro ? "aviso zo-aviso--erro" : "mudo";
    if (login) {
      var a = document.createElement("a");
      a.href = login; a.className = "gc-btn gc-btn--contorno"; a.textContent = "Entrar pelo Fracttal";
      estado.appendChild(document.createTextNode(" ")); estado.appendChild(a);
    }
  }
  async function pedir(url, corpo) {
    var op = {method: corpo ? "POST" : "GET", credentials: "same-origin", headers: {}};
    if (corpo) { op.headers["Content-Type"] = "application/json"; op.body = JSON.stringify(corpo); }
    try {
      var r = await fetch(url, op), j = {};
      try { j = await r.json(); } catch (e) { j = {erro: "Resposta inesperada (" + r.status + ")."}; }
      return {ok: r.ok, status: r.status, j: j};
    } catch (e) { return {ok: false, status: 0, j: {erro: "Sem conexão agora. Tente de novo."}}; }
  }
  (async function () {
    var r = await pedir(caixa.dataset.padrao);
    if (!r.ok) { dizer(r.j.erro || "Não deu para ler o Fracttal.", true, r.j.login); return; }
    var p = r.j, sel = form.elements.responsavel;
    (p.responsaveis || []).forEach(function (x) {
      var op = document.createElement("option");
      op.value = x.id; op.textContent = x.nome; if (x.id === p.eu) op.selected = true;
      sel.appendChild(op);
    });
    if (p.ativo && p.ativo.code) form.elements.ativo.value = p.ativo.code;
    form.elements.descricao.value = p.descricao || "";
    subs = p.subtarefas || []; classif = {c1: p.classif_1 || "", c2: p.classif_2 || ""};
    document.getElementById("zs-subs").textContent = (p.checklist ? "Subtarefas do checklist " + p.checklist + ", com as respostas do terceiro: " : "Subtarefas: ") + subs.join(" · ");
    dizer(p.base ? "Padrão da OS " + p.base + (p.ativo && p.ativo.nome ? " (" + p.ativo.nome + ")" : "") + ", a última de Zeladoria desta usina."
                 : "Nenhuma OS de Zeladoria desta usina no Radar: digite o código do ativo.");
  })();
  form.addEventListener("submit", async function (e) {
    e.preventDefault();
    var f = form.elements;
    if (!f.inicio.value || !f.fim.value || !f.ativo.value.trim() || !f.descricao.value.trim() || !f.responsavel.value) {
      dizer("Preencha o início, o fim, o ativo, a tarefa e o responsável.", true); return;
    }
    if (!window.confirm("Criar e concluir a OS no Fracttal? Não se desfaz.")) return;
    var bt = form.querySelector("button[type=submit]");
    bt.disabled = true;
    dizer("Criando a OS no Fracttal…");
    var r = await pedir(caixa.dataset.aprovar, {inicio: f.inicio.value, fim: f.fim.value, ativo: f.ativo.value.trim(),
      descricao: f.descricao.value.trim(), responsavel: f.responsavel.value, subtarefas: subs,
      classif_1: classif.c1, classif_2: classif.c2});
    if (!r.ok) { bt.disabled = false; dizer(r.j.erro || "A OS não foi criada.", true, r.j.login); return; }
    var criada = "OS " + r.j.folio + " criada no Fracttal." + (r.j.aviso ? " " + r.j.aviso : "");
    dizer(criada);
    if (r.j.fotos && await levarFotos(caixa.dataset.aprovar.replace(/\/aprovar$/, "/fotos"), function (t, erro, login) { dizer(criada + " " + t, erro, login); }, r.j.fotos))
      dizer(criada + " As fotos estão nas subtarefas, e a OS foi concluída.");
    setTimeout(function () { window.location.reload(); }, 1500);
  });
})();
