/* Quadro da semana, a visão Por cluster (01/01/2027, nexus/pcm/quadro_cluster.py, templates/pcm/_quadro_cluster.html).

   O servidor manda a semana em atividades (`#qc-dados`); aqui ela vira um cartão por cluster, com os dias nas colunas e os
   turnos nas linhas. Mover de dia ou de turno é a MESMA fila do Quadro (pcm-quadro.js, `QuadroPagina`): nada é gravado por
   outro caminho. A ordem dentro do turno a fila não tem: fica à parte, no navegador, e vai com o Gravar (campo `ordem`).

   Cada tarefa é [OS, nome, código, equipamento, estado, horas, à noite, tipo, gravado]; nome e tipo são posições em `tx` e
   `tps`. `gravado` (só quando há) é o lugar que a reprogramação já gravada dá a ela na próxima geração. */
(function (raiz) {
  "use strict";
  var TUR = ["manhã", "tarde", "noite"];

  // ── as contas, puras (tests/test_pcm_quadro_cluster_js.py) ──────────────────────────────────────────────────
  function indice(fila) {
    var m = {};
    fila.forEach(function (r) { (m[r.os] = m[r.os] || []).push(r); });
    return m;
  }
  // quanto a linha da fila fala desta tarefa: 0 = nada, 1 = a OS inteira, 2 = a tarefa em todos os ativos, 3 = este ativo
  function casa(r, nome, cod) { return !r.tarefa ? 1 : r.tarefa !== nome ? 0 : !r.codigo ? 2 : r.codigo === cod ? 3 : 0; }
  function daFila(D, k, ix) {
    var melhor = null, n = 0;
    (ix[k[0]] || []).forEach(function (r) { var c = casa(r, D.tx[k[1]], k[2]); if (c && c >= n) { melhor = r; n = c; } });
    return melhor;
  }
  // onde a tarefa está agora: a fila vale mais que o gravado, e o gravado mais que a programação
  function lugar(D, g, k, ix) {
    var base = g.b === "plano" ? { b: "plano", d: g.d, t: g.t } : { b: g.b }, v = k[8];
    if (v === "x") base = { b: "tirada", mud: "gravada" };
    else if (v) base = { b: "plano", d: v[0], t: v[1] >= 0 ? v[1] : (g.t || 0), mud: "gravada" };
    var r = daFila(D, k, ix);
    if (!r) return base;
    if (r.dia === "não" || r.dia === "sem") return { b: "tirada", mud: "fila" };
    var t = TUR.indexOf(r.turno);
    t = t >= 0 ? t : (base.t || 0);
    if (base.b === "plano" && base.d === r.dia && base.t === t) return base;
    return { b: "plano", d: r.dia, t: t, mud: "fila" };
  }
  // As linhas que levam estas tarefas, e só elas: a OS inteira quando são todas as da OS; a tarefa em todos os ativos
  // quando são todos os dela e nenhum outro nome da OS a contém (o motor acha pelo nome); senão, ativo por ativo.
  function alvos(D, tks) {
    var por = {}, L = raiz.QuadroLinha, out = [];
    tks.forEach(function (k) { (por[k[0]] = por[k[0]] || []).push(k); });
    Object.keys(por).forEach(function (os) {
      var sel = por[os], tot = D.oss[os], porT = {};
      if (!tot || sel.length >= tot.reduce(function (s, x) { return s + x[1]; }, 0)) {
        out.push({ os: os, tarefa: "", codigo: "", tipo: "" }); return;
      }
      sel.forEach(function (k) { (porT[k[1]] = porT[k[1]] || []).push(k); });
      Object.keys(porT).forEach(function (i) {
        var nome = D.tx[i], ks = porT[i], tipo = D.tps[ks[0][7]] || "", vistos = {};
        var chave = (L.sigla(tipo) ? L.chaveDaTarefa(nome) : L.nomeDaTarefa(nome)).toLowerCase();
        var todos = tot.some(function (x) { return String(x[0]) === i && x[1] <= ks.length; });
        var parecida = tot.some(function (x) { return String(x[0]) !== i && D.tx[x[0]].toLowerCase().indexOf(chave) >= 0; });
        if (todos && !parecida) { out.push({ os: os, tarefa: nome, codigo: "", tipo: tipo }); return; }
        ks.forEach(function (k) {
          if (!vistos[k[2]]) out.push({ os: os, tarefa: nome, codigo: k[2], tipo: tipo });
          vistos[k[2]] = true;
        });
      });
    });
    return out;
  }
  // Tirar da fila o que fala destas tarefas. A linha da OS inteira também fala das outras: elas voltam à fila uma a uma,
  // no lugar novo delas. {tirar: [linhas], por: [linhas com dia e turno]}
  function desfazer(D, fila, tks) {
    var ix = indice(fila), sel = {}, tirar = [], por = [];
    function id(k) { return k[0] + "|" + k[1] + "|" + k[2]; }
    tks.forEach(function (k) {
      sel[id(k)] = true;
      (ix[k[0]] || []).forEach(function (r) { if (casa(r, D.tx[k[1]], k[2]) && tirar.indexOf(r) < 0) tirar.push(r); });
    });
    tirar.forEach(function (r) {
      var outras = [];
      D.g.forEach(function (g) {
        g.tk.forEach(function (k) { if (k[0] === r.os && !sel[id(k)] && daFila(D, k, ix) === r) outras.push(k); });
      });
      alvos(D, outras).forEach(function (a) { a.dia = r.dia; a.turno = r.turno; por.push(a); });
    });
    return { tirar: tirar, por: por };
  }
  // As horas que cabem no dia (as do motor): o dia de MPA à noite acaba às 15:30; quem trabalhou à noite começa às 14h
  function limite(L, fechado, mpa, noiteAntes) {
    if (fechado) return 0;
    var v = mpa ? L.mpa : L.dia;
    return noiteAntes ? Math.min(v, L.pos_noite) : v;
  }
  // Um cluster com a fila e a ordem por cima: {dias: {seg: {t: [[cartões] x3], h, n, lim, limn, mpa, descanso}}, fora, dia}
  function visao(D, ci, fila, ordem) {
    var c = D.clusters[ci], ix = indice(fila), mapa = {}, v = { dias: {}, fora: [], dia: [] };
    D.dias.forEach(function (d, i) {
      v.dias[d.id] = { t: [[], [], []], h: c.outros[i] || 0, n: c.outros_noite[i] || 0, mpa: c.outros_mpa.indexOf(d.id) >= 0 };
    });
    D.g.forEach(function (g) {
      if (g.c !== ci) return;
      if (g.b === "dia") { v.dia.push(g); return; }
      var ts = g.b === "fama" ? [null] : g.tk;
      ts.forEach(function (k) {
        var l = k ? lugar(D, g, k, ix) : { b: g.d ? "plano" : "fora", d: g.d, t: g.t };
        var id = [ci, l.b, l.d || "", l.b === "plano" ? l.t : "", g.b === "fama" ? "fama" + g.id : g.k,
                  l.b === "fora" ? (g.m || "") : ""].join("|");
        var x = mapa[id];
        if (!x) {
          x = mapa[id] = { id: id, c: ci, b: l.b, d: l.d, t: l.t, k: g.k, u: g.u, nome: g.nome, p: g.p, g: g.id, f: g.f || null,
            m: g.m || "", mt: g.mt || "", at: 0, sem: 1, rpn: null, pr: "", obs: null, etq: [], ts: [], h: 0, noite: 0,
            mud: {}, de: {}, novo: true };
          if (l.b === "plano" && v.dias[l.d]) v.dias[l.d].t[l.t].push(x);
          else v.fora.push(x);
        }
        x.p = Math.min(x.p, g.p); x.at = Math.max(x.at, g.at || 0); x.sem = Math.max(x.sem, g.sem || 1);
        if (g.rpn && (!x.rpn || g.rpn < x.rpn)) x.rpn = g.rpn;
        x.pr = x.pr || g.pr || ""; x.obs = x.obs || g.obs || null;
        (g.etq || []).forEach(function (e) { if (x.etq.indexOf(e) < 0) x.etq.push(e); });
        if (!k) { x.novo = false; return; }
        x.ts.push({ g: g, k: k }); x.h += k[5];
        if (l.mud) {
          x.mud[l.mud] = (x.mud[l.mud] || 0) + 1;
          x.de[g.b === "fora" ? "fora" : g.d === l.d ? "turno" : g.d] = true;
        } else x.novo = false;
        if (l.b !== "plano" || !v.dias[l.d]) return;
        var noite = l.mud ? l.t === 2 : !!k[6];
        v.dias[l.d][noite ? "n" : "h"] += k[5];
        if (noite) x.noite = 1;
        if (noite && /^mpa/i.test(D.tps[k[7]] || "")) v.dias[l.d].mpa = true;
      });
    });
    var antes = 0;
    D.dias.forEach(function (d) {
      var x = v.dias[d.id];
      x.descanso = antes > 0;
      x.lim = limite(D.lim, !!c.fecha[d.id], x.mpa, x.descanso);
      x.limn = x.mpa ? D.lim.noite_mpa : D.lim.noite;
      antes = x.n;
      x.t.forEach(function (l, t) { ordenar(l, ordem[c.nome + "|" + d.id + "|" + t]); });
    });
    v.fora.sort(function (a, b) { return (a.b === "tirada") - (b.b === "tirada") || a.p - b.p || (a.rpn || 41) - (b.rpn || 41) || b.at - a.at; });
    return v;
  }
  // a ordem pedida; quem ela não cita vai depois, na hora do motor, e o que acabou de chegar ao turno, no fim
  function ordenar(l, pedida) {
    function pos(x) { var i = (pedida || []).indexOf(x.k); return i < 0 ? 1e6 : i; }
    return l.sort(function (a, b) { return pos(a) - pos(b) || a.novo - b.novo || a.g - b.g; });
  }
  raiz.QuadroCluster = { indice: indice, lugar: lugar, alvos: alvos, desfazer: desfazer, limite: limite, visao: visao, ordenar: ordenar };
  if (typeof document === "undefined") return;          // no node (o teste), só as contas

  // ── a página ────────────────────────────────────────────────────────────────────────────────────────────────
  var no = document.getElementById("qc-dados"), casaEl = document.getElementById("qc"), P = raiz.QuadroPagina;
  if (!no || !casaEl || !P) return;
  var D = JSON.parse(no.textContent), Q = P.dados;
  var UTEIS = (Q.dias || []).map(function (d) { return d[0]; });
  var PODE = !!Q.destino, ORDENA = Q.destino === "nexus";
  var NP = D.niveis;
  var ESTADO = [["nao", "Não iniciada"], ["andamento", "Em progresso"], ["pausada", "Pausada"], ["feita", "Finalizada"]];
  var SUF = Q.semana + (Q.rodada ? "." + Q.rodada : "");
  function ler(ch) { try { return JSON.parse(localStorage.getItem(ch) || "{}") || {}; } catch (e) { return {}; } }
  function guardar(ch, v) { try { localStorage.setItem(ch, JSON.stringify(v)); } catch (e) { /* sem armazenamento */ } }
  var CH_ORDEM = "nexus.pcm.ordem." + SUF, CH_REVISAO = "nexus.pcm.revisao." + SUF;
  var ORDEM = ORDENA ? ler(CH_ORDEM) : {}, REVISAO = ler(CH_REVISAO);      // {cluster: {ok, obs}}
  if (Q.feito) { ORDEM = {}; guardar(CH_ORDEM, ORDEM); }
  var filtroU = {}, cartoes = {}, arrastando = null, aberta = null;
  // o filtro no navegador (a Minha equipe, minha-equipe.js): passa({eq, us, busca}) de cada atividade; null = todas
  var PASSA = null, passou = {}, PINTOU = null;
  function passaG(g) {
    if (!PASSA) return true;
    if (passou[g.id] === undefined) passou[g.id] = !!PASSA({ eq: D.clusters[g.c].nome, us: D.us[g.u].id,
      busca: D.us[g.u].u + " " + g.nome + " " + (g.f ? g.f[0] : "") + g.tk.map(function (k) { return " " + k[0] + " " + D.tx[k[1]] + " " + k[2] + " " + k[3]; }).join("") });
    return passou[g.id];
  }
  function aVista(ci, x) {
    return (filtroU[ci] === undefined || filtroU[ci] === x.u) &&
      (!PASSA || (x.ts && x.ts.length ? x.ts.some(function (z) { return passaG(z.g); }) : passaG(D.g[x.g === undefined ? x.id : x.g])));
  }
  function temAlgo(ci) { return !PASSA || D.g.some(function (g) { return g.c === ci && passaG(g); }); }

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; });
  }
  function num(v, c) { return v.toFixed(c === undefined ? 1 : c).replace(".", ",").replace(/,0+$/, ""); }
  function horas(v) { return num(v) + " h"; }
  function pl(n, um, varios) { return n + " " + (n === 1 ? um : varios); }
  function nomeDia(d) { var x = D.dias.filter(function (y) { return y.id === d; })[0]; return x ? x.nome : ""; }
  function quando(x) { return nomeDia(x.d) + ", " + TUR[x.t]; }
  function ordemAtual() { var o = {}; [D.ordem, ORDEM].forEach(function (m) { Object.keys(m).forEach(function (k) { o[k] = m[k]; }); }); return o; }
  function vis(ci) { return visao(D, ci, P.fila(), ordemAtual()); }
  function nivel(p) { return "<b class=\"qc-p qc-p" + p + "\" title=\"" + NP[p] + "\">P" + p + "</b>"; }
  function urg(x) { return x.rpn ? "RPN " + x.rpn : x.pr ? "Prioridade " + String(x.pr).toLowerCase() : ""; }
  function ativos(ts) {
    var v = [];
    ts.forEach(function (z) { var e = z.k[3] || z.k[2]; if (e && v.indexOf(e) < 0) v.push(e); });
    if (!v.length) return "";
    if (v.length > 3) return v.length + " ativos";
    var pre = v[0].replace(/\s*[\d.]+$/, "");           // "Inversor 1.2, 1.3, 1.4"
    return pre && v.every(function (e) { return e.indexOf(pre + " ") === 0; })
      ? pre + " " + v.map(function (e) { return e.slice(pre.length + 1); }).join(", ") : v.join(", ");
  }
  function ossDe(ts) { var v = []; ts.forEach(function (z) { if (v.indexOf(z.k[0]) < 0) v.push(z.k[0]); }); return v; }
  function marcas(x) {
    var m = [], feitas = x.ts.filter(function (z) { return z.k[4] === 3; }).length, n = x.ts.length;
    var andando = x.ts.some(function (z) { return z.k[4] === 1; }), parada = x.ts.some(function (z) { return z.k[4] === 2; });
    if (x.f) m.push("<span class=\"q-fama-marca\">FAMA</span>");
    if (x.mud.fila) m.push("<span class=\"qc-tag qc-tag--fila\" title=\"Está na fila: vale depois de gravar\">" +
      (x.b === "tirada" ? "sai da semana" : x.de.fora ? "incluída" : "mudou de " + (Object.keys(x.de).some(function (d) { return d !== "turno"; }) ? "dia" : "turno")) + "</span>");
    if (x.mud.gravada) m.push("<span class=\"qc-tag qc-tag--grav\" title=\"Já gravada: vale na próxima geração da semana\">" +
      (x.b === "tirada" ? "sai da semana, gravada" : "mudança gravada") + "</span>");
    if (n && feitas === n) m.push("<span class=\"q-st q-st--feita\">Finalizada</span>");
    else if (feitas) m.push("<span class=\"q-st q-st--andamento\">" + feitas + " de " + n + " feitas</span>");
    else if (andando) m.push("<span class=\"q-st q-st--andamento\">Em progresso</span>");
    else if (parada) m.push("<span class=\"q-st q-st--pausada\">Pausada</span>");
    if (x.at) m.push("<span class=\"qc-at\" title=\"Depois da data programada no Fracttal\">" + pl(x.at, "dia", "dias") + " de atraso</span>");
    else if (x.sem > 1) m.push("<span class=\"qc-at\">" + x.sem + "ª semana na fila</span>");
    return m.join("");
  }
  function movel(x) { return PODE && !x.f && x.ts.some(function (z) { return z.k[4] !== 3; }); }

  function tecs(oss) {
    var v = [];
    oss.forEach(function (o) { var t = (D.tec || {})[o]; if (t && v.indexOf(t) < 0) v.push(t); });
    return v.join(" ");
  }
  function atributos(x, us, oss, n) {
    return " data-id=\"" + esc(x.id) + "\"" + (us.id ? " data-usina-id=\"" + us.id + "\" data-tec-id=\"" + tecs(oss) + "\"" : "") +
      (movel(x) ? " draggable=\"true\"" : "") + " role=\"button\" tabindex=\"0\" aria-label=\"" + esc((n ? n + "ª atividade, " : "") + us.u + ": " + x.nome) + "\"";
  }
  function oQue(x) { return esc(x.nome) + (x.ts.length > 1 ? " <b class=\"gc-num\">×" + x.ts.length + "</b>" : ""); }
  function textoOs(x, os) { return x.f ? "OS " + x.f[0] : "OS " + os[0] + (os.length > 1 ? " +" + (os.length - 1) : ""); }
  function obs(x) { return x.obs ? "<div class=\"qc-obs\" title=\"" + esc(x.obs[1]) + "\"><b>" + esc(x.obs[0]) + "</b> " + esc(x.obs[1]) + "</div>" : ""; }
  // o cartão do dia; n = a posição no turno
  function cartao(x, n) {
    cartoes[x.id] = x;
    var us = D.us[x.u], os = ossDe(x.ts);
    return "<article class=\"qc-c qc-c" + x.p + (x.f ? " qc-c--fama" : "") + (x.mud.fila ? " q-na-fila" : "") + "\"" + atributos(x, us, os, n) + ">" +
      "<div class=\"qc-c-topo\"><span class=\"qc-n gc-num\" title=\"Ordem no turno\">" + n + "</span>" + nivel(x.p) +
      "<span class=\"qc-u\" title=\"" + esc(us.cli + " · " + us.u) + "\">" + esc(us.u) + "</span>" +
      (x.h ? "<span class=\"qc-h gc-num\">" + horas(x.h) + "</span>" : "") + "</div><div class=\"qc-nome\">" + oQue(x) + "</div>" +
      "<div class=\"qc-pe\">" + esc([ativos(x.ts), textoOs(x, os), x.p < 2 ? urg(x) : ""].filter(Boolean).join(" · ")) + "</div>" +
      "<div class=\"qc-marcas\">" + marcas(x) + "</div>" + obs(x) + "</article>";
  }
  // a que ficou de fora: uma linha, com o motivo e o Incluir
  function linhaFora(x) {
    cartoes[x.id] = x;
    var us = D.us[x.u], os = ossDe(x.ts);
    return "<div class=\"qc-c qc-li" + (x.b === "tirada" ? " qc-c--tirada" : "") + (x.mud.fila ? " q-na-fila" : "") + "\"" + atributos(x, us, os, 0) + ">" + nivel(x.p) +
      "<div class=\"qc-li-t\"><b>" + esc(us.u) + "</b> <span class=\"qc-nome\">" + oQue(x) + "</span> <span class=\"qc-pe\">" +
      esc([ativos(x.ts), textoOs(x, os)].filter(Boolean).join(" · ")) + "</span>" + obs(x) + "</div>" +
      "<div class=\"qc-li-m\">" + esc(x.m || "") + "<span class=\"qc-marcas\">" + marcas(x) + "</span></div><div class=\"qc-li-r gc-num\">" + esc(urg(x) || "—") +
      "</div><div class=\"qc-li-r gc-num\">" + horas(x.h) + "</div><span class=\"qc-li-b\" aria-hidden=\"true\">" + (movel(x) ? "Incluir" : "Detalhes") + "</span></div>";
  }
  function barra(h, lim, rot, dica) {
    var passa = h - lim > 0.05;
    return "<div class=\"qc-carga" + (passa ? " qc-passa" : "") + "\" title=\"" + esc(dica) + "\"><i style=\"width:" +
      Math.min(100, lim ? h / lim * 100 : h ? 100 : 0).toFixed(0) + "%\"></i></div><p class=\"qc-horas\"><span>" + rot +
      " <b class=\"gc-num\">" + num(h) + "</b> de " + horas(lim) + "</span>" + (passa ? "<em>passa " + horas(h - lim) + "</em>" : "") + "</p>";
  }
  function coluna(ci, v, d, i) {
    var c = D.clusters[ci], x = v.dias[d.id], fecha = c.fecha[d.id];
    var h = "<div class=\"qc-dia\" style=\"--c:" + (i + 2) + "\" data-dia=\"" + d.id + "\"><header class=\"qc-dia-cab\"><h3>" + d.nome + " <span>" +
      d.data + "</span></h3>" + (fecha ? "<p class=\"qc-fecha\"><i class=\"ph ph-prohibit\" aria-hidden=\"true\"></i> " + esc(fecha) + "</p>"
        : barra(x.h, x.lim, "Dia", x.descanso ? "A equipe trabalha na noite anterior: o dia começa às 14h" : x.mpa
          ? "Com a preventiva anual à noite, o dia acaba às 15h30" : "O limite do programador: 70% do expediente")) +
      (x.n ? barra(x.n, x.limn, "Noite", x.mpa ? "A janela da preventiva anual, das 15h30 à 1h30" : "Das 18h às 3h") : "") + "</header>";
    x.t.forEach(function (l, t) {
      var vistos = l.filter(function (k) { return aVista(ci, k); });
      h += "<div class=\"qc-turno\" data-t=\"" + t + "\" style=\"--l:" + (t + 2) + "\"><span class=\"qc-turno-rot\">" + D.turnos[t] + "</span>" +
        (t === 0 && x.descanso && !fecha ? "<p class=\"qc-descanso\">Descanso da noite anterior até as 14h</p>" : "") +
        vistos.map(function (k) { return cartao(k, l.indexOf(k) + 1); }).join("") + "</div>";
    });
    return h + "</div>";
  }
  function corpo(ci) {
    var c = D.clusters[ci], v = vis(ci), us = [], rev = REVISAO[c.nome] || {};
    D.g.forEach(function (g) { if (g.c === ci && g.b !== "dia" && passaG(g) && us.indexOf(g.u) < 0) us.push(g.u); });
    us.sort(function (a, b) { return D.us[b].p0 - D.us[a].p0 || D.us[b].p1 - D.us[a].p1; });
    var h = "<div class=\"qc-usinas\" role=\"group\" aria-label=\"Usinas do cluster\">" + us.map(function (u) {
      var x = D.us[u];
      return "<button type=\"button\" class=\"qc-usina\" data-usina=\"" + u + "\" aria-pressed=\"" + (filtroU[ci] === u) + "\" title=\"Mostrar só esta usina\">" +
        esc(x.u) + " <small>" + (x.mw ? num(x.mw, 1) + " MWp · " : "") + x.p0 + " P0 · " + x.p1 + " P1</small></button>";
    }).join("") + "</div><div class=\"qc-grade\" style=\"--dias:" + D.dias.length + "\">" + D.turnos.map(function (t, i) {
      return "<div class=\"qc-rot\" style=\"--l:" + (i + 2) + "\"><i class=\"ph ph-" + ["sun-horizon", "sun", "moon"][i] + "\" aria-hidden=\"true\"></i>" + t + "</div>";
    }).join("") + D.dias.map(function (d, i) { return coluna(ci, v, d, i); }).join("") + "</div>";
    var fora = v.fora.filter(function (x) { return aVista(ci, x); });
    v.dia = v.dia.filter(function (g) { return aVista(ci, g); });
    if (fora.length) h += "<section class=\"qc-fora\"><h3>Fora da semana neste cluster <span class=\"gc-num\">" + fora.length + "</span></h3>" +
      "<div class=\"qc-fora-l\">" + fora.map(linhaFora).join("") + "</div></section>";
    if (v.dia.length) {
      var nd = v.dia.reduce(function (s, g) { return s + g.tk.length; }, 0);
      h += "<details class=\"qc-doDia\"><summary><i class=\"ph ph-caret-right q-seta\" aria-hidden=\"true\"></i>Atendimentos do dia <span class=\"gc-num\">" + nd +
        "</span></summary><ul>" + v.dia.map(function (g) {
          return "<li><b>" + esc(D.us[g.u].u) + "</b> " + esc(g.nome) + (g.tk.length > 1 ? " ×" + g.tk.length : "") + " <button type=\"button\" class=\"qc-os\" data-os-abrir=\"" +
            esc(g.tk[0][0]) + "\" data-tx=\"" + g.tk[0][1] + "\" data-cod=\"" + esc(g.tk[0][2]) + "\">OS " + esc(g.tk[0][0]) + "</button></li>";
        }).join("") + "</ul></details>";
    }
    if (PODE) h += "<label class=\"qc-revisao\"><span>Observação deste cluster</span><input class=\"gc-campo\" data-obs maxlength=\"300\" placeholder=\"Vai no resumo do combinado\" value=\"" +
      esc(rev.obs) + "\"></label>";
    return h;
  }
  // a linha do cluster, à vista também fechada: a carga de cada dia em cinco barras
  function resumoDoCluster(ci) {
    var c = D.clusters[ci], v = vis(ci), p = [0, 0], n = 0, fora = 0, mud = 0;
    D.dias.forEach(function (d) { v.dias[d.id].t.forEach(function (l) { l.forEach(function (x) {
      n += x.ts.length; if (x.p < 2) p[x.p] += x.ts.length; mud += x.mud.fila || 0; }); }); });
    v.fora.forEach(function (x) { fora += x.ts.length || 1; mud += x.mud.fila || 0; });
    var us = {}, ok = !!(REVISAO[c.nome] || {}).ok;
    D.g.forEach(function (g) { if (g.c === ci && g.b !== "dia") us[g.u] = true; });
    return "<i class=\"ph ph-caret-right q-seta\" aria-hidden=\"true\"></i><b class=\"qc-cl\">" + esc(c.nome) + "</b><span class=\"qc-meta\">" +
      esc([c.resp, pl(Object.keys(us).length, "usina", "usinas"), n + " na semana", fora + " de fora"].filter(Boolean).join(" · ")) + "</span>" +
      "<span class=\"qc-conta\">" + (p[0] ? nivel(0) + "<span class=\"gc-num\">" + p[0] + "</span>" : "") + (p[1] ? nivel(1) + "<span class=\"gc-num\">" + p[1] + "</span>" : "") +
      (mud ? "<span class=\"qc-tag qc-tag--fila\">" + pl(mud, "mudança", "mudanças") + "</span>" : "") + "</span>" +
      "<span class=\"qc-semana\" aria-hidden=\"true\">" + D.dias.map(function (d) {
        var x = v.dias[d.id], pc = x.lim ? Math.min(100, x.h / x.lim * 100) : 0;
        return "<i class=\"" + (x.h - x.lim > 0.05 ? "qc-passa" : x.lim ? "" : "qc-fechado") + "\" title=\"" + d.nome + ": " + horas(x.h) + " de " + horas(x.lim) + "\"><u style=\"height:" +
          pc.toFixed(0) + "%\"></u></i>"; }).join("") + "</span>" +
      (PODE ? "<button type=\"button\" class=\"qc-ok\" data-acordo aria-pressed=\"" + ok + "\">" + (ok ? "<i class=\"ph ph-check\" aria-hidden=\"true\"></i> De acordo" : "Estamos de acordo") + "</button>" : "");
  }
  function el(ci) { return document.getElementById("qc-k" + ci); }
  function pintar(ci) {
    var e = el(ci);
    if (!e) return;
    e.querySelector("summary").innerHTML = resumoDoCluster(ci);
    if (e.open) e.querySelector("[data-corpo]").innerHTML = corpo(ci);
  }

  // ── quais clusters, e a tabela das críticas ──
  var lista = document.getElementById("qc-lista"), criticos = {};
  D.criticas.forEach(function (x) { criticos[D.clusters.map(function (c) { return c.nome; }).indexOf(x.c)] = true; });
  var soCriticos = !!casaEl.querySelector("[data-quais]");      // o template só põe o seletor quando há o que escolher
  function pintarLista() {
    var abertos = {}, feitos = false;
    lista.querySelectorAll("details[open]").forEach(function (e) { abertos[e.id] = true; feitos = true; });
    // com filtro, todo cluster que tem o que ele pede; sem filtro, o que o seletor diz
    var vistos = D.clusters.map(function (c, i) { return i; }).filter(function (i) { return PASSA ? temAlgo(i) : !soCriticos || criticos[i]; });
    lista.innerHTML = vistos.map(function (i, n) {
      return "<details class=\"qc-k\" id=\"qc-k" + i + "\" data-c=\"" + i + "\"" + ((abertos["qc-k" + i] || ((PASSA || !feitos) && n < 2)) ? " open" : "") +
        "><summary></summary><div data-corpo></div></details>";
    }).join("") || "<p class=\"q-vazio\">Nenhuma tarefa com esses filtros.</p>";
    casaEl.querySelectorAll(".qc-seg").forEach(function (e) { e.hidden = !!PASSA; });
    vistos.forEach(pintar);
    lista.querySelectorAll("details.qc-k").forEach(function (e) {
      e.addEventListener("toggle", function () {
        if (e.open && !e.querySelector("[data-corpo]").innerHTML) { pintar(+e.dataset.c); if (PINTOU) PINTOU(); }
        rotuloAbrir();
      });
    });
    casaEl.querySelectorAll("[data-quais]").forEach(function (b) { b.setAttribute("aria-pressed", String((b.dataset.quais === "criticos") === soCriticos)); });
  }
  function rotuloAbrir() {
    var b = casaEl.querySelector("[data-abrir-todos] span");
    if (b) b.textContent = lista.querySelector("details.qc-k:not([open]):not([hidden])") ? "Abrir todos" : "Fechar todos";
  }
  function acordos() {
    var n = D.clusters.filter(function (c) { return (REVISAO[c.nome] || {}).ok; }).length, e = casaEl.querySelector("[data-acordos]");
    if (e) e.textContent = n ? pl(n, "cluster de acordo", "clusters de acordo") : "";
  }
  function irPara(ci, u) {
    if (soCriticos && !criticos[ci]) soCriticos = false;
    if (!el(ci)) pintarLista();
    filtroU[ci] = u;
    el(ci).open = true; pintar(ci);
    el(ci).scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
  }
  function pintarCriticas() {
    var t = casaEl.querySelector("[data-criticas]");
    if (!t) return;
    t.innerHTML = D.criticas.map(function (x, i) {
      var g = D.g[x.g], ix = indice(P.fila()), l = lugar(D, g, g.tk[0], ix);
      if (!passaG(g)) return "";
      return "<tr><td class=\"gc-num\">" + (i + 1) + "</td><td class=\"qc-esq\"><button type=\"button\" class=\"qc-ir\" data-ir=\"" + g.c + "\" data-u=\"" + g.u + "\" title=\"Ver no plano do cluster\">" + esc(x.u) +
        "</button></td><td>" + esc(x.c) + "</td><td class=\"gc-num qc-so-largo\">" + (x.mw ? num(x.mw, 1) : "—") + "</td><td class=\"gc-num\">" + x.p0 +
        "</td><td><span class=\"qc-entram\"><i><u style=\"width:" + (x.p0 ? x.p0_dentro / x.p0 * 100 : 0).toFixed(0) + "%\"></u></i><b class=\"gc-num\">" + x.p0_dentro + "</b></span></td>" +
        "<td class=\"qc-esq qc-so-largo\">" + nivel(g.p) + " " + esc(g.nome) + "</td><td class=\"qc-so-largo\">" + (l.b === "plano" ? quando(l) : l.b === "tirada" ? "Sai da semana" : "Fora da semana") + "</td></tr>";
    }).join("");
    casaEl.querySelector(".qc-crit").hidden = !t.innerHTML;
  }

  // ── mover ──
  function dizer(msg) { var n = P.fila().length; P.aviso(msg + (n ? " · " + pl(n, "reprogramação", "reprogramações") + " na fila" : "")); }
  function igualABase(tks, d, t) {
    return tks.every(function (z) { var b = lugar(D, z.g, z.k, {}); return b.b === "plano" && b.d === d && b.t === t; });
  }
  function fechado(ci, d) {
    if (UTEIS.indexOf(d) < 0) return "O programador só aceita de segunda a sexta.";
    return D.clusters[ci].fecha[d] ? D.clusters[ci].fecha[d] + ": a equipe não recebe tarefa nesse dia." : "";
  }
  function repor(linhas) { linhas.forEach(function (a) { P.inserir(a.os, a.tarefa, a.dia, a.turno, a.codigo, a.tipo); }); }
  function desmanchar(ks) {
    var r = desfazer(D, P.fila(), ks);
    if (r.tirar.length) P.remover(r.tirar);
    repor(r.por);
  }
  // tks = [{g, k}] do cartão (ou a parte marcada na ficha); a finalizada não muda de lugar
  function mover(tks, d, t) {
    tks = tks.filter(function (z) { return z.k[4] !== 3; });
    var ks = tks.map(function (z) { return z.k; });
    if (!ks.length) return false;
    if (igualABase(tks, d, t)) { desmanchar(ks); return true; }
    return alvos(D, ks).map(function (a) { return P.inserir(a.os, a.tarefa, d, TUR[t], a.codigo, a.tipo); }).every(Boolean);
  }
  function lugarDaOrdem(ci, d, t) { return D.clusters[ci].nome + "|" + d + "|" + t; }
  // põe a atividade `k` antes de `antes` (ou no fim) no turno
  function porNaOrdem(ci, d, t, k, antes) {
    if (!ORDENA) return false;
    var l = vis(ci).dias[d].t[t].map(function (x) { return x.k; }), onde = lugarDaOrdem(ci, d, t), era = l.join("\n");
    l = l.filter(function (x) { return x !== k; });
    var i = antes ? l.indexOf(antes) : -1;
    l.splice(i < 0 ? l.length : i, 0, k);
    if (l.join("\n") === era) return false;
    ORDEM[onde] = l;
    // voltou à ordem de antes: não há o que gravar
    var s = ORDEM; ORDEM = {}; Object.keys(s).forEach(function (x) { if (x !== onde) ORDEM[x] = s[x]; });
    if (vis(ci).dias[d].t[t].map(function (x) { return x.k; }).join("\n") !== l.join("\n")) ORDEM[onde] = l;
    guardar(CH_ORDEM, ORDEM);
    return true;
  }
  // a ordem que vale: o turno que ficou com uma atividade só (a outra mudou de lugar) não tem ordem a pedir
  function ordemQueVale() {
    var o = {};
    Object.keys(ORDEM).forEach(function (k) {
      var p = k.split("|"), ci = D.clusters.map(function (c) { return c.nome; }).indexOf(p[0]), x = ci < 0 ? null : vis(ci).dias[p[1]];
      if (x && x.t[+p[2]].length > 1) o[k] = ORDEM[k];
    });
    return o;
  }
  var SEM_ORDEM = { atual: "Na semana em curso o robô do PCM só muda o dia e o turno: a ordem dentro do turno não vale.",
                    copiar: "Esta semana foi gerada no PC do PCM: só o dia e o turno entram na fila." };
  function soltar(x, ci, d, t, antes) {
    if (ci !== x.c) { P.aviso("A atividade é da equipe " + D.clusters[x.c].nome + ": só muda dentro do cluster dela."); return; }
    var mesmo = x.b === "plano" && x.d === d && x.t === t;
    if (mesmo && !ORDENA) { P.aviso(SEM_ORDEM[Q.destino] || "Esta semana é só para consulta."); return; }
    if (!mesmo) {
      var nao = fechado(ci, d);
      if (nao) { P.aviso(nao); return; }
      if (!mover(x.ts, d, t)) return;
    }
    var ordenou = antes || mesmo ? porNaOrdem(ci, d, t, x.k, antes) : false;
    if (ordenou) P.ligar(LIGA);
    if (!mesmo) avisarLugar(ci, d, t);
    focar(ci, d, t, x.k);
  }
  function avisarLugar(ci, d, t) {
    var dia = vis(ci).dias[d];
    dizer(nomeDia(d) + ", " + TUR[t] + (t === 0 && dia.descanso ? ": a equipe trabalha na noite anterior e só começa às 14h" :
      t < 2 && dia.h - dia.lim > 0.05 ? ": o dia passa do limite em " + horas(dia.h - dia.lim) : ""));
  }
  function focar(ci, d, t, k) {
    var id = [ci, "plano", d, t, k, ""].join("|"), e = el(ci) && el(ci).querySelector("[data-id=\"" + CSS.escape(id) + "\"]");
    if (e) e.focus({ preventScroll: true });
  }

  // ── a ficha da atividade ──
  var dlg = document.getElementById("qc-ficha");
  function ficha(x, origem) {
    if (x.f) return;
    aberta = { x: x, d: x.b === "plano" ? x.d : "", t: x.b === "plano" ? x.t : 0, sel: x.ts.map(function (z) { return z.k[4] !== 3; }), de: origem || (aberta && aberta.de) };
    pintarFicha();
    if (!dlg.open) dlg.showModal();
  }
  function pintarFicha() {
    var x = aberta.x, u = D.us[x.u], v = vis(x.c), c = D.clusters[x.c], m = movel(x);
    var lst = x.b === "plano" ? v.dias[x.d].t[x.t] : [], i = lst.map(function (y) { return y.id; }).indexOf(x.id);
    var h = "<p class=\"gc-eyebrow\">" + esc(u.u) + " · " + esc(c.nome) + "</p><h2 class=\"q-det-titulo\" id=\"qc-ficha-titulo\">" + nivel(x.p) + " " + esc(x.nome) + "</h2>" +
      "<p class=\"qc-f-sub\">" + esc([x.b === "plano" ? quando(x) : x.b === "tirada" ? "Sai da semana" : "Fora da semana", horas(x.h), pl(x.ts.length, "tarefa", "tarefas"), urg(x)].filter(Boolean).join(" · ")) + "</p>" +
      "<div class=\"qc-marcas\">" + marcas(x) + "</div>" + (x.mt ? "<p class=\"q-nota\">" + esc(x.mt) + "</p>" : "") +
      (x.obs ? "<p class=\"q-nota\"><b>" + esc(x.obs[0]) + "</b> " + esc(x.obs[1]) + "</p>" : "");
    if (m) {
      h += "<h3>" + (x.b === "plano" ? "Mudar o dia e o turno" : "Incluir na semana") + "</h3><div class=\"qc-f-dias\" role=\"group\" aria-label=\"Dia\">" +
        D.dias.filter(function (d) { return UTEIS.indexOf(d.id) >= 0; }).map(function (d) {
          var y = v.dias[d.id], f = c.fecha[d.id], livre = y.lim - y.h;
          return "<button type=\"button\" data-f-dia=\"" + d.id + "\" aria-pressed=\"" + (aberta.d === d.id) + "\"" + (f ? " disabled title=\"" + esc(f) + "\"" : "") + "><b>" + d.nome + "</b><small>" +
            (f ? "fechado" : livre > 0.05 ? horas(livre) + " livres" : "cheio") + "</small></button>"; }).join("") +
        "</div><div class=\"qc-f-turnos\" role=\"group\" aria-label=\"Turno\">" + D.turnos.map(function (t, j) {
          return "<button type=\"button\" data-f-turno=\"" + j + "\" aria-pressed=\"" + (aberta.t === j) + "\">" + t + "</button>"; }).join("") + "</div>";
      if (ORDENA && lst.length > 1) h += "<div class=\"qc-f-ordem\"><span>" + (i + 1) + "ª de " + lst.length + " no turno</span>" +
        "<button type=\"button\" class=\"gc-btn gc-btn--ui gc-btn--contorno\" data-f-sobe" + (i ? "" : " disabled") + "><i class=\"ph ph-arrow-up\" aria-hidden=\"true\"></i> Fazer antes</button>" +
        "<button type=\"button\" class=\"gc-btn gc-btn--ui gc-btn--contorno\" data-f-desce" + (i < lst.length - 1 ? "" : " disabled") + "><i class=\"ph ph-arrow-down\" aria-hidden=\"true\"></i> Fazer depois</button></div>";
    }
    h += "<h3>Tarefas" + (m && x.ts.length > 1 ? " <button type=\"button\" class=\"qc-link\" data-f-todas>" + (aberta.sel.every(Boolean) ? "Desmarcar todas" : "Marcar todas") + "</button>" : "") + "</h3><ul class=\"qc-f-tks\">" +
      x.ts.map(function (z, j) {
        var k = z.k, nome = D.tx[k[1]], e = ESTADO[k[4]], caixa = m && x.ts.length > 1;
        return "<li>" + (caixa ? "<label><input type=\"checkbox\" data-f-tk=\"" + j + "\"" + (aberta.sel[j] ? " checked" : "") + (k[4] === 3 ? " disabled" : "") + ">" : "<span>") +
          "<span><b>" + esc(k[3] || k[2] || "Usina") + "</b><small>" + esc(nome) + "</small></span>" + (caixa ? "</label>" : "</span>") +
          (k[4] ? "<span class=\"q-st q-st--" + e[0] + "\">" + e[1] + "</span>" : "") + "<span class=\"gc-num qc-f-h\">" + horas(k[5]) + "</span>" +
          "<button type=\"button\" class=\"qc-os\" data-os-abrir=\"" + esc(k[0]) + "\" data-tx=\"" + k[1] + "\" data-cod=\"" + esc(k[2]) + "\">OS " + esc(k[0]) + "</button></li>";
      }).join("") + "</ul>";
    if (m) h += "<div class=\"qc-f-acoes\"><button type=\"button\" class=\"gc-btn gc-btn--primario\" data-f-mover></button>" +
      (x.b !== "tirada" ? "<button type=\"button\" class=\"gc-btn gc-btn--contorno q-rp-tirar\" data-f-tirar>" + (x.b === "fora" ? "Não fazer nesta semana" : "Tirar da semana") + "</button>" : "") +
      (x.mud.fila ? "<button type=\"button\" class=\"gc-btn gc-btn--fantasma\" data-f-desfazer>Desfazer</button>" : "") + "</div>";
    dlg.querySelector("[data-ficha]").innerHTML = h;
    botaoMover();
  }
  function botaoMover() {
    var b = dlg.querySelector("[data-f-mover]"), x = aberta.x;
    if (!b) return;
    var n = aberta.sel.filter(Boolean).length, mesmo = x.b === "plano" && x.d === aberta.d && x.t === aberta.t;
    b.disabled = !n || !aberta.d || mesmo;
    b.textContent = !aberta.d ? "Escolha o dia" : mesmo ? "Já está em " + quando(x) : (x.b === "plano" ? "Mover " : "Incluir ") +
      (n < x.ts.length ? pl(n, "tarefa", "tarefas") + " " : "") + (x.b === "plano" ? "para " : "em ") + quando(aberta);
    var t = dlg.querySelector("[data-f-tirar]");
    if (t) t.disabled = !n;
  }
  dlg.addEventListener("click", function (e) {
    if (e.target === dlg || e.target.closest("[data-ficha-fechar]")) { dlg.close(); return; }
    var b = e.target.closest("button"), x = aberta && aberta.x;
    if (!b || !x) return;
    var ds = b.dataset, tks = x.ts.filter(function (z, j) { return aberta.sel[j]; }), ks = tks.map(function (z) { return z.k; });
    if (ds.fDia) { aberta.d = ds.fDia; pintarFicha(); dlg.querySelector("[data-f-dia=" + ds.fDia + "]").focus(); }
    else if (ds.fTurno) { aberta.t = +ds.fTurno; pintarFicha(); dlg.querySelector("[data-f-turno=\"" + ds.fTurno + "\"]").focus(); }
    else if ("fTodas" in ds) { var tudo = !aberta.sel.every(Boolean); aberta.sel = x.ts.map(function (z) { return tudo && z.k[4] !== 3; }); pintarFicha(); }
    else if ("fMover" in ds) { var d = aberta.d, t = aberta.t; if (mover(tks, d, t)) { dlg.close(); avisarLugar(x.c, d, t); focar(x.c, d, t, x.k); } }
    else if ("fTirar" in ds) {
      if (alvos(D, ks).map(function (a) { return P.inserir(a.os, a.tarefa, a.tarefa ? "sem" : "não", "", a.codigo, a.tipo); }).every(Boolean)) {
        dlg.close(); dizer(pl(ks.length, "tarefa sai", "tarefas saem") + " da semana"); }
    } else if ("fDesfazer" in ds) { desmanchar(x.ts.map(function (z) { return z.k; })); dlg.close(); dizer("Desfeito"); }
    else if ("fSobe" in ds || "fDesce" in ds) {
      var l = vis(x.c).dias[x.d].t[x.t].map(function (y) { return y.k; }), i = l.indexOf(x.k);
      if (porNaOrdem(x.c, x.d, x.t, x.k, "fSobe" in ds ? l[i - 1] : l[i + 2])) P.ligar(LIGA);
      pintarFicha();
      var bt = dlg.querySelector("fSobe" in ds ? "[data-f-sobe]" : "[data-f-desce]");
      (bt && !bt.disabled ? bt : dlg.querySelector("[data-ficha-fechar]")).focus();
    } else if (ds.osAbrir) abrirOs(b);
  });
  dlg.addEventListener("change", function (e) {
    if (e.target.dataset.fTk !== undefined) { aberta.sel[+e.target.dataset.fTk] = e.target.checked; botaoMover(); }
  });
  dlg.addEventListener("close", function () { if (aberta && aberta.de && document.contains(aberta.de)) aberta.de.focus(); });
  function abrirOs(b) { P.abrirOs(b.dataset.osAbrir, D.tx[+b.dataset.tx], b.dataset.cod, b); }

  // ── cliques, teclado e arrastar ──
  casaEl.addEventListener("click", function (e) {
    var b = e.target.closest("button"), k = e.target.closest("details.qc-k"), ci = k ? +k.dataset.c : -1;
    if (b) {
      if (b.dataset.usina) { var u = +b.dataset.usina; filtroU[ci] = filtroU[ci] === u ? undefined : u; pintar(ci); var f = el(ci).querySelector("[data-usina=\"" + u + "\"]"); if (f) f.focus(); }
      else if ("acordo" in b.dataset) { e.preventDefault(); rever(ci, "ok", !(REVISAO[D.clusters[ci].nome] || {}).ok); pintar(ci); acordos(); el(ci).querySelector("[data-acordo]").focus(); }
      else if (b.dataset.osAbrir) abrirOs(b);
      else if (b.dataset.ir) irPara(+b.dataset.ir, +b.dataset.u);
      else if (b.dataset.quais) { soCriticos = b.dataset.quais === "criticos"; pintarLista(); rotuloAbrir(); if (PINTOU) PINTOU(); }
      else if ("abrirTodos" in b.dataset) {
        var abrir = !!lista.querySelector("details.qc-k:not([open])");
        lista.querySelectorAll("details.qc-k").forEach(function (x) { x.open = abrir; });
      } else if ("resumo" in b.dataset) resumo();
      return;
    }
    var c = e.target.closest("[data-id]");
    if (c && cartoes[c.dataset.id]) ficha(cartoes[c.dataset.id], c);
  });
  casaEl.addEventListener("keydown", function (e) {
    var c = e.target.closest("[data-id]");
    if (c && e.target === c && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); ficha(cartoes[c.dataset.id], c); }
  });
  function rever(ci, campo, v) {
    var n = D.clusters[ci].nome; REVISAO[n] = REVISAO[n] || {}; REVISAO[n][campo] = v; guardar(CH_REVISAO, REVISAO);
  }
  casaEl.addEventListener("input", function (e) {
    if ("obs" in e.target.dataset) rever(+e.target.closest("details.qc-k").dataset.c, "obs", e.target.value);
  });
  function limparAlvo() { casaEl.querySelectorAll(".qc-alvo,.qc-antes").forEach(function (x) { x.classList.remove("qc-alvo", "qc-antes"); }); }
  // o cartão antes do qual ele cai: o primeiro cujo meio está abaixo do ponteiro
  function antesDe(turno, y) {
    return Array.prototype.filter.call(turno.querySelectorAll(".qc-c"), function (c) {
      var r = c.getBoundingClientRect(); return c.dataset.id !== arrastando.id && y < r.top + r.height / 2; })[0] || null;
  }
  casaEl.addEventListener("dragstart", function (e) {
    var c = e.target.closest && e.target.closest("[data-id]");
    if (!c) return;
    arrastando = cartoes[c.dataset.id]; c.classList.add("qc-indo");
    e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", arrastando.nome);
  });
  casaEl.addEventListener("dragend", function (e) { arrastando = null; limparAlvo(); if (e.target.classList) e.target.classList.remove("qc-indo"); });
  casaEl.addEventListener("dragover", function (e) {
    var t = arrastando && e.target.closest(".qc-turno");
    if (!t) return;
    e.preventDefault(); limparAlvo(); t.classList.add("qc-alvo");
    var a = ORDENA && antesDe(t, e.clientY);
    if (a) a.classList.add("qc-antes");
  });
  casaEl.addEventListener("drop", function (e) {
    var t = arrastando && e.target.closest(".qc-turno");
    if (!t) return;
    e.preventDefault();
    var a = ORDENA && antesDe(t, e.clientY), x = arrastando;
    arrastando = null; limparAlvo();
    soltar(x, +t.closest("details.qc-k").dataset.c, t.closest(".qc-dia").dataset.dia, +t.dataset.t, a ? cartoes[a.dataset.id].k : null);
  });

  // ── o resumo da revisão, para mandar ao PCM ──
  function textoResumo() {
    var out = ["Resumo do combinado, programação " + Q.semana], fila = P.fila(), ix = indice(fila), pedidas = ordemQueVale();
    D.clusters.forEach(function (c, ci) {
      var rev = REVISAO[c.nome] || {}, ls = [], v = vis(ci);
      var todos = v.fora.slice();
      D.dias.forEach(function (d) { v.dias[d.id].t.forEach(function (l) { todos = todos.concat(l); }); });
      todos.forEach(function (x) {
        var m = x.ts.filter(function (z) { return lugar(D, z.g, z.k, ix).mud === "fila"; });
        if (!m.length) return;
        var b = lugar(D, m[0].g, m[0].k, {});
        ls.push("- " + D.us[x.u].u + ": " + x.nome + (m.length > 1 ? " ×" + m.length : "") + " (OS " + ossDe(m).join(", ") + "): " +
          (b.b === "plano" ? quando(b).toLowerCase() : "fora da semana") + " para " + (x.b === "plano" ? quando(x).toLowerCase() : "fora da semana"));
      });
      Object.keys(pedidas).filter(function (k) { return k.indexOf(c.nome + "|") === 0; }).forEach(function (k) {
        var p = k.split("|"), l = v.dias[p[1]].t[+p[2]];
        ls.push("- Ordem de " + quando({ d: p[1], t: +p[2] }).toLowerCase() + ": " + l.map(function (x, i) { return (i + 1) + ") " + D.us[x.u].u + ", " + x.nome; }).join("; "));
      });
      if (!ls.length && !rev.ok && !(rev.obs || "").trim()) return;
      out.push("", c.nome + (c.resp ? " (" + c.resp + ")" : "") + ": " + (rev.ok ? "de acordo" : "em revisão") + (ls.length ? "" : ", sem mudança"));
      out = out.concat(ls);
      if ((rev.obs || "").trim()) out.push("Observação: " + rev.obs.trim());
    });
    return out.length > 1 ? out.join("\n") : "";
  }
  var dr = document.getElementById("qc-resumo");
  function resumo() {
    var t = textoResumo();
    dr.querySelector("pre").textContent = t || "Nenhuma mudança e nenhum cluster de acordo ainda.";
    dr.querySelector("[data-copiar]").disabled = !t;
    dr.showModal();
  }
  dr.addEventListener("click", function (e) {
    if (e.target === dr || e.target.closest("[data-resumo-fechar]")) { dr.close(); return; }
    if (!e.target.closest("[data-copiar]")) return;
    var t = dr.querySelector("pre").textContent;
    (navigator.clipboard ? navigator.clipboard.writeText(t) : Promise.reject()).then(function () { dr.close(); P.aviso("Resumo copiado."); },
      function () { getSelection().selectAllChildren(dr.querySelector("pre")); P.aviso("Use Ctrl+C para copiar o texto marcado."); });
  });

  var LIGA = { n: function () { return Object.keys(ordemQueVale()).length; }, valor: function () { return JSON.stringify(ordemQueVale()); },
               limpar: function () { ORDEM = {}; guardar(CH_ORDEM, ORDEM); },
               mudou: function () {
                 var y = scrollY;
                 lista.querySelectorAll("details.qc-k").forEach(function (e) { pintar(+e.dataset.c); });
                 pintarCriticas(); rotuloAbrir();
                 if (PINTOU) PINTOU();
                 if (scrollY !== y) scrollTo(scrollX, y);
               } };
  // o que a Minha equipe usa: o filtro dela, abrir os clusters da usina ou do técnico marcado e saber que redesenhou
  raiz.QuadroCluster.pagina = {
    filtrar: function (passa) { if (!passa && !PASSA) return; PASSA = passa; passou = {}; filtroU = {}; pintarLista(); LIGA.mudou(); },
    abrirDe: function (usina, tec) {
      var cs = {};
      D.g.forEach(function (g) {
        if (g.b !== "dia" && passaG(g) && (usina ? String(D.us[g.u].id) === usina : g.tk.some(function (k) { return String((D.tec || {})[k[0]]) === tec; }))) cs[g.c] = true;
      });
      // o cluster dele pode não estar entre os das críticas
      if (Object.keys(cs).some(function (ci) { return !el(ci); })) { soCriticos = false; pintarLista(); rotuloAbrir(); }
      Object.keys(cs).forEach(function (ci) { var e = el(ci); if (e && !e.open) { e.open = true; pintar(+ci); } });
    },
    aoPintar: function (f) { PINTOU = f; }
  };
  // no celular o plano vem antes: a tabela das críticas abre no toque
  var crit = casaEl.querySelector(".qc-crit");
  if (crit && matchMedia("(max-width: 640px)").matches) crit.open = false;
  pintarLista();
  acordos();
  P.ligar(LIGA);
})(typeof window !== "undefined" ? window : globalThis);
