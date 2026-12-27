/* Análise das usinas no Nexus Pocket (27/12/2026): a mesma leitura da tela de computador (/api/analise, na Performance), em duas
   telas. A lista traz o mês de todas as usinas; a usina, os três medidores, a geração por dia e o que mais tirou geração.
   - O total é a soma da geração sobre a soma do P50, e não a média das usinas: uma pequena pesaria igual a uma grande.
   - O que falta vira traço, com o motivo ao lado, e nunca zero (pedido do Levi na tela de computador).
   - Mês passado ainda não lido no servidor demora minutos e prende uma das 16 linhas da plataforma: o pedido só sai quando a
     pessoa para de tocar na seta, e um mês de cada vez. Com três ao mesmo tempo, o que ela queria ver esperava os outros dois.
   A primeira parte não toca na página: tests/test_pocket_js_27_12.py a roda no Node. */
(function () {
  "use strict";
  function soma(v, f) { return v.reduce(function (a, u) { return a + f(u); }, 0); }
  /* o número de um grupo de usinas, igual ao da tela de computador: cada razão soma só quem tem os dois lados dela */
  function carteira(usinas) {
    var l = usinas.filter(function (u) { return !u.oculta; });
    var g = l.filter(function (u) { return u.prod != null && u.p50; });
    var p = l.filter(function (u) { return u.ipoa && u.mwp && u.prod_pr != null && !u.pr_anom; }), m = p.filter(function (u) { return u.meta; });
    var d = l.filter(function (u) { return u.disp != null && u.mwp; });
    var s50 = soma(g, function (u) { return u.p50; }), sp = soma(p, function (u) { return u.ipoa * u.mwp; }), sm = soma(m, function (u) { return u.ipoa * u.mwp; }), sd = soma(d, function (u) { return u.mwp; });
    return {at: s50 ? 100 * soma(g, function (u) { return u.prod; }) / s50 : null, pr: sp ? 100 * soma(p, function (u) { return u.prod_pr; }) / sp : null,
      meta: sm ? soma(m, function (u) { return u.meta * u.ipoa * u.mwp; }) / sm : null, disp: sd ? soma(d, function (u) { return u.disp * u.mwp; }) / sd : null};
  }
  /* as cores da tela de computador; sem o número, nenhuma cor */
  function tomRazao(r) { return r == null || !isFinite(r) ? "" : r >= 0.95 ? "ok" : r >= 0.85 ? "alerta" : "critico"; }
  function tomDisp(v) { return v == null ? "" : v >= 98 ? "ok" : v >= 95 ? "alerta" : "critico"; }
  function tons(u) { return {ger: tomRazao(u.at == null ? null : u.at / 100), pr: tomRazao(u.pr != null && u.meta ? u.pr / u.meta : null), disp: tomDisp(u.disp)}; }
  /* a resposta do servidor pronta para a tela: sem as ocultas; no dia 1 a disponibilidade ainda não tem um dia fechado (viria 100%) */
  function preparar(d) {
    var p = d.periodo_disp, semDia = !!p && p[0] === p[1];
    return {lido: String(d.lido || "").slice(0, 5), disp: semDia ? "dia1" : p ? "" : "mes", virou: !!d.mes_pedido && d.mes !== d.mes_pedido.slice(5, 7) + "/" + d.mes_pedido.slice(0, 4),
      todas: d.usinas.map(function (u) { return semDia ? Object.assign({}, u, {disp: null}) : u; })};
  }
  function linhasDa(todas, id) { return todas.filter(function (x) { return x.uid != null && String(x.uid) === String(id); }); }
  /* a usina escondida na tela de computador só aparece quando é a única: a pessoa a escolheu pelo nome */
  function visiveis(l) { var v = l.filter(function (u) { return !u.oculta; }); return v.length ? v : l.map(function (u) { return Object.assign({}, u, {oculta: null}); }); }
  /* a menor geração primeiro; quem não tem dado, no fim */
  function ordem(l) { return l.filter(function (u) { return !u.oculta; }).sort(function (a, b) { return (a.at == null) - (b.at == null) || (a.at || 0) - (b.at || 0) || a.u.localeCompare(b.u, "pt-BR", {numeric: true}); }); }
  /* por que há um traço na linha: a geração manda, depois o PR */
  function motivo(u) { return u.at == null ? u.prod != null ? "sem P50 no cadastro" : u.motivo || "sem dado no mês" : u.pr_anom ? "PR: " + u.pr_anom.rotulo : u.pr == null ? u.motivo || "sem PR no mês" : ""; }
  function nomes(l) { var v = l.slice(0, 3), mais = l.length - v.length; return mais ? v.join(", ") + " e mais " + mais : v.length > 1 ? v.slice(0, -1).join(", ") + " e " + v[v.length - 1] : v[0] || ""; }
  /* a linha pequena do que tirou geração: os equipamentos ou, sem eles, o resumo do servidor sem a energia, que já vai ao lado */
  function oQue(o) {
    var eq = (o.eq || []).filter(function (x, i, l) { return l.indexOf(x) === i; }), inv = eq.length && eq.every(function (x) { return /^inversor /i.test(x); });
    if (inv) return (eq.length > 1 ? "Inversores " : "Inversor ") + nomes(eq.map(function (x) { return x.replace(/^inversor /i, ""); }));
    return o.t === "Tracker parado" && eq.length ? nomes(eq) : String(o.s || "").replace(/ · \d+,\d+ MWh( no mês)?$/, "");
  }
  /* o ?p= da mesma usina na tela de computador. O apóstrofo vai trocado: o Nexus recusa aspas no caminho */
  function completa(nome, mes) { return "?p=" + encodeURIComponent("/painel/analise-das-usinas?usina=" + encodeURIComponent(nome).replace(/'/g, "%27") + "&mes=" + mes); }

  var contas = {carteira: carteira, tons: tons, preparar: preparar, linhasDa: linhasDa, visiveis: visiveis, ordem: ordem, motivo: motivo, oQue: oQue, completa: completa};
  if (typeof window === "undefined") { module.exports = contas; return; }

  var NP = window.NP, h = NP.h, num = NP.num;
  function agora() { return NP.hoje().slice(0, 7); }
  function mesDe(r) { return r.mes || agora(); }
  function nomeDoMes(m) { return NP.mesPorExtenso(m).split(" ")[0]; }
  function pct(v, casas) { return v == null ? "—" : num(v, casas) + "%"; }
  function cor(tom) { return tom && tom !== "ok" ? "t-" + tom : null; }                                      // na lista, o que vai bem não chama atenção

  var montando = null;                                                       // o mês passado que o servidor lê agora para este aparelho
  function umPorVez(mes) {
    if (NP.R.a !== "analise" || mesDe(NP.R) !== mes) throw new Error("A leitura foi interrompida.");      // a pessoa já foi a outro mês
    if (montando) return montando.then(function () { return umPorVez(mes); });
    var p = NP.perf("/api/analise/usinas?mes=" + mes, {prazo: 240000});
    function solta() { montando = null; }
    montando = p.then(solta, solta);
    return p;
  }
  /* a leitura do mês, a mesma para o cartão do início, a lista e os medidores */
  function doMes(mes) {
    var quente = mes === agora();
    return {chave: (quente ? "analise:" : "analise-mes:") + mes, validade: quente ? 300000 : 1800000,
      texto: quente ? "Lendo as usinas" : "Lendo " + NP.mesPorExtenso(mes) + ". A primeira leitura de um mês pode levar 3 minutos.",
      pedir: function () {
        return (quente ? NP.perf("/api/analise/usinas?mes=" + mes, {prazo: 240000}) : NP.espera(700).then(function () { return umPorVez(mes); })).then(preparar);
      }};
  }
  function navegar(r, mes) {
    var fim = agora(), ini = NP.mesMais(fim, -11);
    function ir(n) { var m = NP.mesMais(mes, n); return m >= ini && m <= fim ? {a: r.a, u: r.u, det: r.det, mes: m === fim ? "" : m} : null; }
    return NP.passo(NP.mesPorExtenso(mes), ir(-1), ir(1), "Mês");
  }
  function virada(mes) { return NP.vazio("O mês acabou de virar: os números de " + nomeDoMes(mes) + " ainda não saíram."); }

  // ── a lista ────────────────────────────────────────────────────────────────
  function lista(onde, r, d, quieto, partes) {
    if (d.virou) { NP.por(onde, virada(mesDe(r))); return; }
    var us = ordem(d.todas), total = carteira(us), vezes = {}, semDisp = !!d.disp;
    us.forEach(function (u) { if (u.uid != null) vezes[u.uid] = (vezes[u.uid] || 0) + 1; });
    /* a usina do Registro mestre fica em foco para as outras opções; a parte de uma usina e a que não ligou abrem pelo nome */
    function rota(u) {
      var id = u.uid != null && (NP.usinas.de(u.uid) || !NP.usinas.prontas()) ? u.uid : "";
      return {a: r.a, mes: r.mes, u: id, det: id && vezes[id] === 1 ? "" : u.u};
    }
    function celulas(u, c) {
      return [h("b", {"class": cor(c.ger)}, pct(u.at, 0)), h("b", {"class": cor(c.pr)}, pct(u.pr)), semDisp ? null : h("b", {"class": cor(c.disp)}, pct(u.disp))];
    }
    function linha(u) {
      var m = maiuscula(motivo(u));
      function dito(nome, v) { return nome + (v == null ? " sem dado" : " " + v); }
      return h("a", {"class": "np-tab", href: NP.endereco(rota(u)), "aria-label": u.u + ". " + [dito("Geração", u.at == null ? null : pct(u.at, 0) + " do P50"), dito("PR", u.pr == null ? null : pct(u.pr)), !semDisp && dito("disponibilidade", u.disp == null ? null : pct(u.disp))].filter(Boolean).join(", ") + (m ? ". " + m : "")},
        h("span", {}, NP.junto(u.u), m && h("small", {}, m)), celulas(u, tons(u)));
    }
    NP.por(onde, h("div", {"class": semDisp && "np-tab-3"},
      h("div", {"class": "np-tab np-tab-c"}, h("span", {}, "Usina"), h("span", {}, "Geração"), h("span", {}, "PR"), semDisp ? null : h("span", {}, "Disp.")),
      h("div", {"class": "np-tab np-tab-t"}, h("span", {}, partes ? "Total" : "Todas as usinas"), celulas(total, {})),
      NP.comMais(us.map(linha), 40, "Mostrar as outras " + (us.length - 40))),
      h("p", {"class": "np-lido"}, [d.lido && "Lido às " + d.lido + ".", semDisp && (d.disp === "mes" ? "A disponibilidade existe só no mês atual e no anterior." : "Ainda não há dia fechado para a disponibilidade.")].filter(Boolean).join(" ")));
    if (!quieto) NP.surgem(onde, ".pk-linhas>li");
  }

  // ── a usina ────────────────────────────────────────────────────────────────
  function medidor(nome, valor, det, v, marca, tom) {
    return h("div", {"class": "np-med" + (v == null || marca == null ? " np-med--sem" : ""), style: "--v:" + Math.max(0, Math.min(100, v || 0)) + "%;--m:" + Math.min(99.4, marca || 0) + "%;--cor:var(--" + (tom ? tom + "-cheio" : "np-neutra") + ")"},      // sem a meta, nem marca nem cor
      h("span", {}, nome), h("b", {}, valor), h("i"), h("small", {}, det));
  }
  function medidores(u, d) {
    var c = tons(u), a = u.pr_anom;
    return [
      medidor("Geração", u.prod == null ? "—" : num(u.prod, 0) + " MWh", u.at != null ? pct(u.at) + " do P50" + (u.dias ? " em " + NP.plural(u.dias, "dia", "dias") : "") : maiuscula(motivo(u)), u.at == null ? null : u.at / 1.2, 100 / 1.2, c.ger),
      medidor("PR", pct(u.pr), a ? "PR anômalo: " + a.curto + (u.pr_calc != null ? ". Calculado: " + pct(u.pr_calc) : "") : u.pr == null ? u.at == null ? "Sem a geração não há PR" : maiuscula(u.motivo || "sem PR no mês") : u.meta ? "Meta de " + pct(u.meta) : "Sem meta no cadastro", u.pr, u.meta, c.pr),
      medidor("Disponibilidade", pct(u.disp), u.disp != null ? "Referência de 98%" : d.disp === "mes" ? "Existe só no mês atual e no anterior" : d.disp ? "Ainda não há dia fechado neste mês" : "O COS não mede a disponibilidade desta usina", u.disp, 98, c.disp),
      u.pr != null && u.motivo && NP.aviso(maiuscula(u.motivo) + ".")];
  }
  function maiuscula(t) { return t.charAt(0).toUpperCase() + t.slice(1); }
  function usina(t, onde, u, d, quieto) {
    var mes = mesDe(t.r), meds = medidores(u, d), resto = h("div");
    NP.por(onde, meds, resto);
    if (!quieto) NP.lista(onde.querySelectorAll(".np-med i")).forEach(function (i, k) { NP.anima(i, [{clipPath: "inset(-4px 100% -4px 0)"}, {clipPath: "inset(-4px 0 -4px 0)"}], 700, {delay: 120 + k * 90}); });
    t.ler({chave: "analise-usina:" + mes + ":" + u.u, validade: 600000, onde: resto, texto: "Lendo o dia a dia",
      pedir: function () { return NP.perf("/api/analise/usina?usina=" + encodeURIComponent(u.u) + "&mes=" + mes, {prazo: 180000}); },
      pintar: function (q, quieto) { detalhe(resto, u, q, mes, quieto); }});
  }
  function detalhe(onde, u, q, mes, quieto) {
    var n = new Date(+mes.slice(0, 4), +mes.slice(5, 7), 0).getDate(), v = Array(n).fill(null), le = h("div", {"class": "np-le"}), graf = h("div", {"class": "np-graf"});
    q.dias.forEach(function (x) { if (x.d >= 1 && x.d <= n) v[x.d - 1] = x.ger; });                          // pelo dia, e não pela ordem: a lista pode ter buraco
    var tem = v.some(function (x) { return x != null; }), of = q.ofensores || [];
    NP.por(onde, NP.sec("Geração por dia", null, null, tem && "MWh"), tem ? [le, graf] : NP.vazio("Sem o dia a dia desta usina neste mês."),
      NP.sec("O que mais tirou geração", null, null, of.length > 0 && "MWh no mês"),
      of.length ? NP.linhas(of.map(function (o) { return NP.linha({nome: o.t, det: oQue(o), dir: NP.medida(o.kwh ? num(o.kwh / 1000) : "—")}); }))
        : NP.vazio(q.disp && q.disp.cobre ? "Nenhuma perda registrada neste mês." : "Sem as ocorrências do COS neste mês."),
      h("a", {"class": "np-mais np-mais--ir", href: window.nexusRota("/t/performance/analise-das-usinas") + completa(u.u, mes)}, "Abrir a análise completa", NP.ico("caret-right")));
    if (tem) NP.barras(graf, {n: n, v: v, ref: q.p50_dia ? Array(n).fill(q.p50_dia) : [], nome: "Geração por dia de " + u.u, mexe: !quieto, ler: function (i) {
      NP.por(le, h("time", {}, NP.diaPorExtenso(mes + "-" + ("0" + (i + 1)).slice(-2))), NP.leitura(num(v[i]), "gerado", "var(--serie-vegetacao)"), q.p50_dia ? NP.leitura(num(q.p50_dia), "P50 do dia", "var(--tinta-2)", true) : null);
    }});
  }

  // ── a área ─────────────────────────────────────────────────────────────────
  NP.area("analise", {
    explica: [["", "Toque numa usina para ver as contas dela no mês."], ["Geração", "é o que a usina gerou contra o P50 dos mesmos dias."], ["PR", "é contra a meta de PR do mês no cadastro."],
      ["Disponibilidade", "segue a régua do COS, até ontem. Existe só no mês atual e no anterior."], ["Traço", "quer dizer sem dado. O motivo aparece na linha da usina."],
      ["Cor", "é amarela na geração e no PR abaixo de 95% do P50 ou da meta, e vermelha abaixo de 85%. Na disponibilidade, amarela abaixo de 98% e vermelha abaixo de 95%."]],
    cartao: function (u) {
      var mes = agora(), o = doMes(mes), nome = nomeDoMes(mes);
      return NP.ler(o.chave, o.validade, o.pedir).then(function (d) {
        if (d.virou) return {v: "—", d: nome + " ainda não saiu"};
        var x = carteira(u ? visiveis(linhasDa(d.todas, u.id)) : d.todas);
        if (u && x.pr != null) return {v: pct(x.pr), d: "de PR" + (x.meta ? ", meta " + pct(x.meta) : "")};
        return x.at != null ? {v: pct(x.at, 0), d: "do P50 no mês"} : {v: "—", d: "sem dado no mês"};
      });
    },
    pintar: function (t) {
      var r = t.r, mes = mesDe(r), onde = h("div");
      if (r.det) t.titulo(r.det);
      NP.por(t.corpo, navegar(r, mes), onde);
      t.ler(Object.assign(doMes(mes), {onde: onde, pintar: function (d, quieto) {
        if (!r.u && !r.det) return lista(onde, r, d, quieto);
        if (d.virou) return NP.por(onde, virada(mes));
        var minhas = r.det ? d.todas.filter(function (x) { return x.u === r.det; }) : linhasDa(d.todas, r.u), foco = NP.usinas.de(r.u);
        minhas = visiveis(minhas);
        if (minhas.length === 1) return usina(t, onde, minhas[0], d, quieto);
        if (minhas.length) return lista(onde, r, Object.assign({}, d, {todas: minhas}), quieto, true);
        NP.por(onde, NP.vazio("Sem dado de " + nomeDoMes(mes) + " para " + (r.det || (foco ? foco.nome : "esta usina")) + "."));
      }}));
    }
  });
})();
