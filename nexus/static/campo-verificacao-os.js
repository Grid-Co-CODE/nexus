/* A tela da Verificação de OS (Usinas 360°, 11/12/2026). As regras são as da página entregue ao Levi, copiadas sem
   reescrever em campo-verificacao-os-regras.js (window.VerificacaoOS); aqui fica só a tela: pedir os dados ao Nexus,
   montar a fila, o painel, as pendências e o card da OS no desenho do card do OS Creator Web, decidir, registrar
   pendência e analisar com IA. Nada daqui grava no Fracttal. Sem animação (o Windows com movimento reduzido). */
(function () {
  "use strict";
  var raiz = document.querySelector("[data-vos]");
  var R = window.VerificacaoOS;
  if (!raiz || !R) return;

  var POD = !!raiz.getAttribute("data-pode"), IA = !!raiz.getAttribute("data-ia");
  var BASE = raiz.getAttribute("data-base"), APROV = raiz.getAttribute("data-aprovacao");
  var ASSINATURA = raiz.getAttribute("data-assinatura") || "";
  var TIPOS = ["Material", "Autorização", "Acesso", "Chamado", "Segurança (HSEQ)", "Documentação", "Outro"];
  var DESTINOS = ["Cliente"].concat(R.SETORES_GRID);
  var PRIORIDADES = ["Alta", "Média", "Baixa"];
  var SITUACAO = {aprovada: "Aprovada", devolvida: "Devolvida", cliente: "Aguardando cliente"};
  var ST_NOME = {ok: "OK", pa: "Parcial", no: "Não atende", na: "Não se aplica"};
  var S = {os: [], por: {}, dec: {}, pend: [], usinas: {}, leitura: {}, ordem: {k: "score", d: 1}, vista: [], sel: null,
           ia: {}, carregado: false};
  var esc = R.esc;

  function $(s, r) { return (r || document).querySelector(s); }
  function $$(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }
  function sem(s) { return R.norm(s).replace(/\s+/g, " ").trim(); }
  function pedir(c, o) {
    if (typeof window.nexusPedir === "function") return window.nexusPedir(c, o);
    return fetch(c, Object.assign({credentials: "same-origin"}, o || {})).then(function (r) {
      return r.json().then(function (d) { if (!r.ok) throw new Error((d && d.erro) || ("O Nexus respondeu " + r.status)); return d; });
    });
  }
  function postar(c, corpo) {
    return pedir(c, {method: "POST", headers: {"Content-Type": "application/json", "Accept": "application/json"},
                     body: JSON.stringify(corpo)});
  }
  function lista(id, valores) {
    var el = document.getElementById(id);
    if (!el) { el = document.createElement("script"); el.type = "application/json"; el.id = id; document.body.appendChild(el); }
    el.textContent = JSON.stringify(valores);
  }
  function unicos(a) { return a.filter(Boolean).filter(function (v, i, x) { return x.indexOf(v) === i; }).sort(function (p, q) { return String(p).localeCompare(String(q), "pt-BR"); }); }
  // copia; quando o navegador não deixa (ou `sempre`: o e-mail, que se lê antes de mandar), mostra o texto numa janela
  function copiar(texto, titulo, sempre) {
    var mostrar = function () {
      $("[data-vos-ttitulo]").textContent = titulo || "Texto pronto";
      $("[data-vos-ttexto]").value = texto;
      $("[data-vos-tcamada]").hidden = false;
      $("[data-vos-ttexto]").select();
    };
    if (sempre) mostrar();
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(texto).then(function () { return true; }, function () { if (!sempre) mostrar(); return false; });
    if (sempre) return Promise.resolve(false);
    mostrar();
    return Promise.resolve(false);
  }

  /* ── os dados ─────────────────────────────────────────────────────────────────────────────────────────────── */
  function qs() {
    var u = new URL(location.href), p = new URLSearchParams();
    ["responsavel", "gestor"].forEach(function (k) { if (u.searchParams.has(k)) p.set(k, u.searchParams.get(k)); });
    var s = p.toString();
    return s ? "?" + s : "";
  }
  function aviso(html, tipo) {
    var a = $("[data-vos-avisos] [data-vos-aviso]");
    if (!html) { if (a) a.remove(); return; }
    if (!a) { a = document.createElement("div"); a.setAttribute("data-vos-aviso", ""); $("[data-vos-avisos]").appendChild(a); }
    a.className = "cn-erro" + (tipo === "erro" ? "" : " cn-aviso");
    a.setAttribute("role", tipo === "erro" ? "alert" : "status");
    a.innerHTML = html;
  }
  var proxima = null;
  function carregar(calado) {
    clearTimeout(proxima);
    return pedir(raiz.getAttribute("data-dados") + qs()).then(function (d) {
      if (!d || !d.pronta) {
        var f = (d && d.fila) || {};
        aviso(f.lendo || !f.erro ? "<b>Lendo a fila de verificação do Fracttal</b> (leva uns 20 segundos). A página se atualiza sozinha."
                                 : "<b>O Fracttal não entregou a fila (" + esc(f.erro) + ").</b> O Nexus tenta de novo em 5 minutos.");
        proxima = setTimeout(carregar, 15000);
        return;
      }
      var avisos = [];
      if (d.fila && d.fila.erro) avisos.push("<b>A última releitura da fila falhou (" + esc(d.fila.erro) + ").</b> Mostrando a fila lida em " + esc(d.fila.lida_em) + ".");
      if (d.erro_reg) avisos.push("<b>O registro de decisões e pendências não foi lido agora (" + esc(d.erro_reg) + ").</b> A fila abre sem ele.");
      aviso(avisos.join("<br>"));
      montar(d, calado);
      var l = d.leitura || {};
      // a leitura de fundo ainda andando: a página traz o que ficou pronto a cada 2 minutos, sem mexer no card aberto
      if (l.total && l.lidas < l.total) proxima = setTimeout(function () { carregar(true); }, 120000);
    }).catch(function (e) {
      aviso("<b>Não consegui trazer a fila agora.</b> " + esc(e.message || ""), "erro");
    });
  }
  function situacaoDe(o) { var d = S.dec[o.folio]; return d && SITUACAO[d.status] || "Em aberto"; }
  function avaliarUma(o) {
    R.avaliar(o, S.pend);
    o.dias = R.days(o.revisao || o.fim);
    o.situacao = situacaoDe(o);
    o.lida = o.detalhe === "ok";
    return o;
  }
  function montar(d, calado) {
    S.usinas = d.usinas || {};
    S.dec = d.decisoes || {};
    S.pend = d.pendencias || [];
    S.leitura = d.leitura || {};
    var os = R.montarOS(d.linhas || [], function (g) { return S.usinas[g] || null; });
    var det = d.detalhes || {};
    os.forEach(function (o) {
      var antigo = S.por[o.folio];
      var x = det[o.folio] || (antigo && antigo.lida && antigo._det) || null;   // a lida na hora pelo card segue valendo
      R.comDetalhe(o, x);
      o._det = x;
    });
    R.buildFalhaIndex(os);
    os.forEach(avaliarUma);
    S.os = os;
    S.por = {};
    os.forEach(function (o) { S.por[o.folio] = o; });
    lista("vos-l-usina", unicos(os.map(function (o) { return o.usina; })));
    lista("vos-l-tipo", unicos(os.map(function (o) { return o.tipo; })));
    lista("vos-l-tec", unicos(os.map(function (o) { return o.tec; })));
    S.carregado = true;
    desenharTudo();
    if (S.sel && S.por[S.sel] && !calado) desenharCard(S.por[S.sel]);
  }

  /* ── a fila ───────────────────────────────────────────────────────────────────────────────────────────────── */
  function filtroLocal() {
    var f = {};
    $$("[data-vos-local]").forEach(function (c) { f[c.getAttribute("data-vos-local")] = sem(c.value); });
    return f;
  }
  function passa(o, f) {
    if (f.busca) {
      var alvo = sem([o.folio, o.usina, o.cluster, o.tec, o.desc, o.text, o.tasks.map(function (t) { return t.ativo + " " + t.code; }).join(" ")].join(" "));
      if (alvo.indexOf(f.busca) < 0) return false;
    }
    if (f.usina && sem(o.usina).indexOf(f.usina) < 0) return false;
    if (f.tipo && sem(o.tipo).indexOf(f.tipo) < 0) return false;
    if (f.tec && sem(o.tec).indexOf(f.tec) < 0) return false;
    if (f.classe) {
      if ("em leitura".indexOf(f.classe) === 0 && f.classe.length > 1) { if (o.lida) return false; }
      else if (!o.lida || sem(o.classe) !== f.classe) return false;
    }
    if (f.situacao && sem(o.situacao).indexOf(f.situacao) < 0) return false;
    return true;
  }
  function chave(o, k) {
    if (k === "folio") return +o.folio || 0;
    if (k === "dias") return o.dias == null ? -1 : o.dias;
    if (k === "score") return o.lida ? o.score : 1000;           // a não lida fica no fim, nos dois sentidos da nota
    if (k === "alertas") return o.lida ? o.alertas.length : -1;
    return sem(o[k]);
  }
  function ordenar(a) {
    var k = S.ordem.k, d = S.ordem.d;
    return a.slice().sort(function (p, q) {
      var x = chave(p, k), y = chave(q, k);
      if (k === "score" && (x === 1000 || y === 1000)) return x === y ? 0 : (x === 1000 ? 1 : -1);
      return (x < y ? -1 : x > y ? 1 : 0) * d || (+p.folio - +q.folio);
    });
  }
  function celulaNota(o) {
    if (!o.lida) return '<span class="vos-lendo">Em leitura</span>';
    return '<span class="vos-nota">' + o.score + '</span><span class="vos-classe ' + o.classe + '">' + o.classe + "</span>";
  }
  function linhaFila(o) {
    var dec = S.dec[o.folio];
    var t0 = o.tasks[0] || {};
    return '<tr class="vos-l" tabindex="0" data-os="' + esc(o.folio) + '">' +
      '<td class="m">' + esc(o.folio) + "</td>" +
      '<td class="vos-esq">' + esc(o.usina) + "<small>" + esc(o.cluster) + "</small></td>" +
      "<td>" + esc(o.tipo) + "</td>" +
      '<td class="vos-ativ">' + esc(o.desc) + "<small>" + esc(R.ativoNome(t0)) + "</small></td>" +
      '<td class="vos-esq">' + esc(o.tec || "—") + "</td>" +
      "<td>" + (o.dias == null ? "—" : o.dias) + "</td>" +
      "<td>" + celulaNota(o) + "</td>" +
      '<td class="vos-alertas">' + (!o.lida ? "—" : o.alertas.length ? esc(o.alertas.join(", ")) : '<span class="mudo">nenhum</span>') + "</td>" +
      '<td class="vos-sit">' + esc(o.situacao) + (dec && dec.quem ? "<small>" + esc(dec.quem.split(" ")[0]) + (dec.gravando ? " · gravando" : "") + "</small>" : "") + "</td></tr>";
  }
  function numeros() {
    var lidas = S.os.filter(function (o) { return o.lida; });
    var cont = {A: 0, B: 0, C: 0};
    lidas.forEach(function (o) { cont[o.classe]++; });
    var semReg = lidas.filter(function (o) { return o.crit.pend.st === "no"; }).length;
    var dec = S.os.filter(function (o) { return S.dec[o.folio]; }).length;
    var n = function (v, d, extra) { return "<span" + (extra || "") + '><span class="d">' + d + '</span><span class="v">' + v + "</span></span>"; };
    $("[data-vos-numeros]").innerHTML =
      n(S.os.length, "OS em revisão") + n(lidas.length + " de " + S.os.length, "Lidas no Fracttal") +
      n(cont.A, "Nota A") + n(cont.B, "Nota B") + n(cont.C, "Nota C") +
      n(semReg, "Pendência sem registro") + n(dec, "Já decididas no Nexus");
  }
  function desenharFila() {
    var f = filtroLocal();
    S.vista = ordenar(S.os.filter(function (o) { return passa(o, f); }));
    var MAX = 400;
    var corpo = S.vista.slice(0, MAX).map(linhaFila).join("");
    $("[data-vos-linhas]").innerHTML = corpo || '<tr><td colspan="9" class="mudo">' + (S.os.length ? "Nenhuma OS neste filtro." : "Nenhuma OS em revisão neste filtro.") + "</td></tr>";
    var l = S.leitura || {};
    $("[data-vos-pe]").textContent = (S.vista.length > MAX ? "Mostrando as primeiras " + MAX + " de " + S.vista.length + " OS; a busca e os filtros valem para todas. " : "") +
      (l.total ? "Lidas no Fracttal: " + l.lidas + " de " + l.total + " OS da fila" + (l.lendo ? " (lendo agora" + (l.horario_de_campo ? ", devagar no horário de campo" : "") + ")" : "") + "." : "");
    $$("th[data-ordem]").forEach(function (th) {
      var k = th.getAttribute("data-ordem");
      if (k === S.ordem.k) th.setAttribute("aria-sort", S.ordem.d > 0 ? "ascending" : "descending"); else th.removeAttribute("aria-sort");
    });
    var nFila = $('[data-n="fila"]');
    if (nFila) nFila.textContent = S.os.length;
  }

  /* ── o painel ─────────────────────────────────────────────────────────────────────────────────────────────── */
  function media(a) { return a.length ? Math.round(a.reduce(function (s, x) { return s + x; }, 0) / a.length) : null; }
  function tabela(cab, linhas) {
    return '<div class="cn-tab"><table><thead><tr>' + cab.map(function (c) { return "<th>" + c + "</th>"; }).join("") +
      "</tr></thead><tbody>" + (linhas.join("") || '<tr><td colspan="' + cab.length + '" class="mudo">Sem OS lidas neste filtro.</td></tr>') + "</tbody></table></div>";
  }
  function agrupar(lidas, campo) {
    var g = {};
    lidas.forEach(function (o) { var k = o[campo] || "—"; (g[k] = g[k] || []).push(o); });
    return Object.keys(g).map(function (k) {
      var os = g[k];
      return {k: k, n: os.length, media: media(os.map(function (o) { return o.score; })),
              c: os.filter(function (o) { return o.classe === "C"; }).length};
    }).sort(function (a, b) { return a.media - b.media || b.n - a.n; });
  }
  function desenharPainel() {
    var lidas = S.os.filter(function (o) { return o.lida; });
    var cont = {A: 0, B: 0, C: 0};
    lidas.forEach(function (o) { cont[o.classe]++; });
    var porCrit = R.CRITERIOS.map(function (c) {
      var x = {no: 0, pa: 0, ok: 0, na: 0};
      lidas.forEach(function (o) { x[o.crit[c.k].st]++; });
      return {c: c, x: x};
    });
    var pior = porCrit.slice().sort(function (a, b) { return (b.x.no + b.x.pa) - (a.x.no + a.x.pa); })[0];
    var semReg = lidas.filter(function (o) { return o.crit.pend.st === "no"; }).length;
    var parecer = !lidas.length ? "Nenhuma OS deste filtro foi lida no Fracttal ainda: a nota aparece assim que a leitura de cada uma termina." :
      "Das <b>" + S.os.length + " OS em revisão</b> deste filtro, " + lidas.length + " já foram lidas: <b>" + cont.A + "</b> podem ser finalizadas (nota A), <b>" + cont.B +
      "</b> pedem ressalva (B) e <b>" + cont.C + "</b> devem voltar ao técnico (C). " +
      (pior && (pior.x.no + pior.x.pa) ? "O critério que mais falha é <b>" + esc(pior.c.nome) + "</b> (" + (pior.x.no + pior.x.pa) + " OS). " : "") +
      (semReg ? "<b>" + semReg + "</b> OS têm indício de pendência com o cliente ou com a Grid sem registro." : "Nenhuma OS lida tem pendência sem registro.");
    var linhasCrit = porCrit.map(function (p) {
      return '<tr><td class="vos-esq">' + esc(p.c.nome) + "</td><td>" + p.c.peso + "</td><td>" + p.x.no + "</td><td>" + p.x.pa + "</td><td>" + p.x.ok + "</td><td>" + p.x.na + "</td></tr>";
    });
    var linhaGrupo = function (g) { return '<tr><td class="vos-esq">' + esc(g.k) + "</td><td>" + g.n + "</td><td>" + (g.media == null ? "—" : g.media) + "</td><td>" + g.c + "</td></tr>"; };
    $("[data-vos-painel]").innerHTML = '<div class="vos-parecer">' + parecer + "</div>" +
      '<div class="vos-duas"><div><h2>Por critério</h2>' + tabela(["Critério", "Peso", "Não atende", "Parcial", "OK", "Não se aplica"], linhasCrit) + "</div>" +
      "<div><h2>Por tipo de OS</h2>" + tabela(["Tipo", "OS lidas", "Nota média", "Nota C"], agrupar(lidas, "tipo").map(linhaGrupo)) + "</div></div>" +
      '<div class="vos-duas"><div><h2>Por técnico</h2>' + tabela(["Técnico", "OS lidas", "Nota média", "Nota C"], agrupar(lidas, "tec").map(linhaGrupo)) + "</div>" +
      "<div><h2>Por usina</h2>" + tabela(["Usina", "OS lidas", "Nota média", "Nota C"], agrupar(lidas, "usina").map(linhaGrupo)) + "</div></div>";
  }

  /* ── os critérios ─────────────────────────────────────────────────────────────────────────────────────────── */
  function desenharCriterios() {
    var linhas = R.CRITERIOS.map(function (c) { return "<tr><td><b>" + esc(c.nome) + "</b></td><td>" + c.peso + "</td><td>" + esc(c.desc) + "</td></tr>"; });
    var fotos = Object.keys(R.MIN_FOTOS).map(function (k) { return "<tr><td>" + esc(k) + "</td><td>" + R.MIN_FOTOS[k] + "</td></tr>"; });
    fotos.push("<tr><td>Demais tipos</td><td>1</td></tr>");
    $("[data-vos-criterios]").innerHTML = '<div class="vos-crit"><h2>Os seis critérios e o peso de cada um</h2>' + tabela(["Critério", "Peso", "Como se confere"], linhas) +
      '<p class="vos-pe mudo">O critério que não se aplica à OS sai da conta. Nota de 0 a 100: A de 85 ou mais (pode finalizar), B de 65 a 84 (finalizar com ressalva), C abaixo de 65 (devolver ao técnico).</p></div>' +
      '<div class="vos-crit"><h2>Anexos mínimos por tipo de OS</h2>' + tabela(["Tipo", "Mínimo de anexos"], fotos) + "</div>";
  }

  /* ── as pendências ────────────────────────────────────────────────────────────────────────────────────────── */
  function pendDaVista() {
    var f = {};
    $$("[data-vos-pf]").forEach(function (c) { f[c.getAttribute("data-vos-pf")] = sem(c.value); });
    return S.pend.filter(function (p) {
      if (f.destino && sem(R.destinoDe(p)).indexOf(f.destino) < 0) return false;
      if (f.status && sem(p.status).indexOf(f.status) < 0) return false;
      if (f.usina && sem(p.usina).indexOf(f.usina) < 0) return false;
      return true;
    }).sort(function (a, b) { return (R.abertas(b) - R.abertas(a)) || String(a.criadoEm).localeCompare(String(b.criadoEm)); });
  }
  function desenharPend() {
    var l = pendDaVista();
    var abertas = S.pend.filter(R.abertas).length;
    var n = $('[data-n="pend"]');
    if (n) n.textContent = abertas;
    lista("vos-l-destino", unicos(S.pend.map(R.destinoDe)));
    lista("vos-l-pusina", unicos(S.pend.map(function (p) { return p.usina; })));
    $("[data-vos-pend]").innerHTML = l.map(function (p) {
      return "<tr><td>" + esc(p.tipo) + '</td><td class="vos-esq">' + esc(R.respLabel(p)) + '</td><td class="vos-esq">' + esc(p.usina || "—") + '</td><td class="m">' +
        (p.os ? '<a href="#" data-abrir-os="' + esc(p.os) + '">' + esc(p.os) + "</a>" : "—") + '</td><td class="vos-esq">' + esc(p.descricao) +
        (p.item ? "<small>" + esc(p.item) + (p.qtd ? " · " + esc(p.qtd) : "") + "</small>" : "") + "</td><td" + (p.prioridade === "Alta" && R.abertas(p) ? ' class="vos-alta"' : "") + ">" + esc(p.prioridade) +
        "</td><td>" + esc(p.status) + (p.gravando ? "<small>gravando</small>" : "") + "</td><td>" + (R.days(p.criadoEm) == null ? "—" : R.days(p.criadoEm) + " d") + "</td><td>" + (p.previsao ? R.fmtD(p.previsao + "T12:00:00") : "—") +
        "</td><td>" + (POD ? '<button type="button" class="gc-btn gc-btn--fantasma" data-editar-pend="' + esc(p.id) + '">Editar</button>' : "") + "</td></tr>";
    }).join("") || '<tr><td colspan="10" class="mudo">Nenhuma pendência registrada neste filtro.</td></tr>';
  }

  function desenharTudo() {
    numeros();
    desenharFila();
    desenharPainel();
    desenharPend();
  }

  /* ── o card da OS (o desenho do card do OS Creator Web) ───────────────────────────────────────────────────── */
  function respondida(x) { return !!x.val; }
  function problema(x) { return (x.req || x.tipo === 1) && !x.val || (x.anexReq && !x.anex); }
  function linhaSub(x) {
    var kinds = "";
    if (x.anex) kinds += '<span class="det-kind">' + x.anex + (x.anex === 1 ? " foto" : " fotos") + "</span>";
    if (problema(x)) kinds += '<span class="det-kind aviso">' + (!x.val ? "sem resposta" : "sem foto obrigatória") + "</span>";
    else if (x.req) kinds += '<span class="det-kind">obrigatória</span>';
    return '<details class="det-sub' + (respondida(x) ? " feito" : "") + (problema(x) ? " problema" : "") + '"><summary><span class="det-chk">' + (respondida(x) ? "✓" : "") +
      '</span><span class="det-sub-t">' + esc(x.desc) + "</span>" + kinds + '<span class="det-chev">›</span></summary>' +
      '<div class="det-ans' + (x.val ? "" : " vazia") + '">' + esc(x.val || "Sem resposta registrada.") + "</div></details>";
  }
  function blocoTarefas(o) {
    var subs = o.subs || [];
    var feitas = subs.filter(respondida).length;
    var pct = subs.length ? Math.round(100 * feitas / subs.length) : 0;
    var h = '<div class="det-sec-line"><span class="det-sec">Tarefas (' + o.tasks.length + ')</span><span class="det-ajuda">clique na tarefa para ver as subtarefas e as respostas</span><span class="os-cresce"></span>' +
      '<span class="det-pill-ok">' + (o.lida ? feitas + " de " + subs.length + " subtarefas respondidas" : "subtarefas em leitura") + "</span></div>" +
      '<div class="det-prog"><div class="det-prog-f' + (subs.length && feitas < subs.length ? " parcial" : "") + '" style="width:' + pct + '%"></div></div>';
    o.tasks.forEach(function (t, i) {
      var ss = subs.filter(function (x) { return String(x.task) === String(t.id); });
      var f = ss.filter(respondida).length;
      var falha = t.failure || /corretiva|religamento/i.test(o.tipo) ? '<span class="det-dot">·</span>Falha <b>' + esc([t.fTipo, t.fCausa, t.fMet].filter(Boolean).join(" · ") || "não classificada") + "</b>" : "";
      h += '<details class="det-tarefa"' + (o.tasks.length <= 2 ? " open" : "") + '><summary><span class="det-tarefa-n">' + (i + 1) + '</span><span class="det-tarefa-t"><b>' + esc(t.desc || "Tarefa") + "</b><small>" +
        esc(R.ativoNome(t)) + (t.code ? " · " + esc(t.code) : "") + '</small></span><span class="det-tarefa-c">' + (ss.length ? f + " de " + ss.length + " respondidas" : (o.lida ? "sem subtarefas" : "em leitura")) +
        '</span><span class="det-chev">›</span></summary><div class="det-tarefa-corpo"><p class="det-tarefa-info">Tipo <b>' + esc([t.tipoMain, t.tipo].filter(Boolean).join(" > ") || "—") +
        '</b><span class="det-dot">·</span>Execução <b>' + esc(R.fmtDT(t.ini)) + " → " + esc(R.fmtDT(t.fim)) + '</b><span class="det-dot">·</span>Real <b>' + esc(R.fmtDur(t.real)) +
        "</b>" + (t.dur ? '<span class="det-dot">·</span>Previsto <b>' + esc(R.fmtDur(t.dur)) + "</b>" : "") + falha + "</p>" +
        (t.tnote ? '<div class="det-box">' + esc(t.tnote) + "</div>" : "") +
        (ss.length ? ss.map(linhaSub).join("") : '<div class="det-ajuda">' + (o.lida ? "Sem subtarefas nesta tarefa." : "Lendo as subtarefas no Fracttal…") + "</div>") + "</div></details>";
    });
    return h;
  }
  function blocoCriterios(o) {
    if (!o.lida) return '<div class="det-msg">A nota sai quando as subtarefas e os anexos desta OS forem lidos no Fracttal.</div>';
    return '<div class="det-card det-crit">' + R.CRITERIOS.map(function (c) {
      var r = o.crit[c.k];
      return '<div class="det-crit-l"><div class="det-crit-n">' + esc(c.nome) + "<small>peso " + c.peso + '</small></div><span class="det-st ' + r.st + '">' + ST_NOME[r.st] + "</span>" +
        '<div class="det-crit-m">' + esc(r.msg) + (r.sug ? '<div class="det-crit-s">' + r.sug + "</div>" : "") + "</div></div>";
    }).join("") + "</div>";
  }
  function blocoPend(o) {
    var det = (o.pendDet || []).map(function (p, i) {
      return '<div class="det-pend-l"><p>' + esc(p.descricao) + "<small>" + esc(p.tipo) + " · " + esc(p.destino === "Cliente" ? "Cliente" : "Grid · " + p.destino) + " · " + esc(p.fonte) + "</small></p>" +
        (POD ? '<button type="button" class="gc-btn gc-btn--contorno" data-registrar="' + i + '">Registrar</button>' : "") + "</div>";
    }).join("");
    var reg = (o.pendReg || []).map(function (p) {
      return '<div class="det-pend-l"><p>' + esc(p.descricao) + "<small>" + esc(p.tipo) + " · " + esc(R.respLabel(p)) + " · " + esc(p.status) + (p.previsao ? " · previsão " + esc(R.fmtD(p.previsao + "T12:00:00")) : "") +
        (p.gravando ? " · gravando" : "") + "</small></p>" + (POD ? '<button type="button" class="gc-btn gc-btn--fantasma" data-editar-pend="' + esc(p.id) + '">Editar</button>' : "") + "</div>";
    }).join("");
    return '<div class="det-sec-line"><span class="det-sec">Pendências</span><span class="det-ajuda">o que depende do cliente ou de um setor da Grid</span><span class="os-cresce"></span>' +
      (POD ? '<button type="button" class="gc-btn gc-btn--fantasma" data-registrar="nova">Nova pendência desta OS</button>' : "") + "</div>" +
      (reg ? '<div class="det-card det-pend">' + reg + "</div>" : "") +
      (det ? '<div class="det-ajuda">Indícios no texto e nas subtarefas da OS:</div><div class="det-card det-pend">' + det + "</div>" : (reg ? "" : '<div class="det-ajuda">Nenhum indício de pendência nesta OS.</div>'));
  }
  function blocoIA(o) {
    if (!IA) return "";
    var a = S.ia[o.folio];
    var h = '<div class="det-sec-line"><span class="det-sec">Análise com IA</span><span class="det-ajuda">os dados vão sem nome de pessoa; gasta do teto do mês da Nexus IA</span><span class="os-cresce"></span>' +
      '<button type="button" class="gc-btn gc-btn--contorno" data-ia-analisar' + (a && a.lendo ? " disabled" : "") + ">" + (a && a.r ? "Analisar de novo" : "Analisar com IA") + "</button></div>";
    if (!a) return h;
    if (a.lendo) return h + '<div class="det-msg">Analisando… (até uns 2 minutos)</div>';
    if (a.erro) return h + '<div class="det-msg erro">' + esc(a.erro) + "</div>";
    var r = a.r || {}, li = function (x) { return (x || []).map(function (v) { return "<li>" + esc(v) + "</li>"; }).join(""); };
    var campos = (r.sugestoes_campos || []).map(function (c) {
      return '<div class="det-campo-sug"><b>' + esc(c.campo) + "</b>: " + esc(c.valor_sugerido) + (c.justificativa ? "<small>" + esc(c.justificativa) + "</small>" : "") + "</div>";
    }).join("");
    var pend = (r.pendencias_cliente || []).map(function (p, i) {
      return '<div class="det-pend-l"><p>' + esc(p.descricao) + "<small>" + esc(p.tipo) + " · " + esc(p.responsavel) + (p.item ? " · " + esc(p.item) : "") + (p.quantidade ? " · " + esc(p.quantidade) : "") + " · " + esc(p.prioridade) + "</small></p>" +
        (POD ? '<button type="button" class="gc-btn gc-btn--contorno" data-registrar-ia="' + i + '">Registrar</button>' : "") + "</div>";
    }).join("");
    return h + '<div class="det-card det-ia"><p><b>Nota ' + esc(r.nota_conteudo) + "/10 · classe " + esc(r.classificacao) + "</b> · " + esc(r.parecer) + '</p><p class="det-ajuda">' + esc(a.modelo || "") + (a.custo != null ? " · US$ " + Number(a.custo).toFixed(3) : "") + "</p>" +
      (r.pontos_fortes && r.pontos_fortes.length ? "<h3>Pontos fortes</h3><ul>" + li(r.pontos_fortes) + "</ul>" : "") +
      (r.lacunas && r.lacunas.length ? "<h3>Lacunas</h3><ul>" + li(r.lacunas) + "</ul>" : "") +
      (r.relato_sugerido ? '<h3>Relato pronto para colar</h3><div class="det-box">' + esc(r.relato_sugerido) + '</div><div><button type="button" class="gc-btn gc-btn--fantasma" data-copiar-ia="relato_sugerido">Copiar o relato</button></div>' : "") +
      (campos ? "<h3>Sugestões de campo</h3>" + campos : "") +
      (r.informacoes_faltantes && r.informacoes_faltantes.length ? "<h3>Perguntar ao técnico</h3><ul>" + li(r.informacoes_faltantes) + "</ul>" : "") +
      (r.mensagem_tecnico ? '<h3>Mensagem ao técnico</h3><div class="det-box">' + esc(r.mensagem_tecnico) + '</div><div><button type="button" class="gc-btn gc-btn--fantasma" data-copiar-ia="mensagem_tecnico">Copiar a mensagem</button></div>' : "") +
      (pend ? '<h3>Pendências</h3><div class="det-card det-pend">' + pend + "</div>" : "") + "</div>";
  }
  function desenharCard(o, msg) {
    var dec = S.dec[o.folio];
    var t0 = o.tasks[0] || {};
    var real = o.tasks.reduce(function (s, t) { return s + t.real; }, 0);
    var subs = o.subs || [];
    var i = S.vista.indexOf(o);
    var comentario = ($("[data-comentario]") || {}).value;
    if (comentario == null || S._cardDe !== o.folio) comentario = dec && dec.comentario || "";
    S._cardDe = o.folio;
    var minF = R.MIN_FOTOS[o.tipo] != null ? R.MIN_FOTOS[o.tipo] : 1;
    var h = '<header class="det-top"><div class="det-num"><div class="det-os">OS ' + esc(o.folio) + '</div><div class="det-num-sub">Ordem de serviço em revisão</div></div>' +
      '<span class="det-badge">' + esc(o.tipo) + "</span>" +
      (o.lida ? '<span class="det-nota ' + o.classe + '">Nota ' + o.score + " · " + o.classe + "</span>" : '<span class="det-nota">Em leitura</span>') +
      '<span class="det-situ-top">' + esc(o.situacao) + (dec && dec.quem ? " · " + esc(dec.quem) : "") + "</span>" +
      '<span class="os-cresce"></span><span class="det-nav"><button type="button" class="gc-btn gc-btn--fantasma" data-passo="-1"' + (i <= 0 ? " disabled" : "") + '>Anterior</button>' +
      '<button type="button" class="gc-btn gc-btn--fantasma" data-passo="1"' + (i < 0 || i >= S.vista.length - 1 ? " disabled" : "") + '>Próxima</button>' +
      '<button type="button" class="gc-btn gc-btn--contorno" data-fechar>Fechar</button></span></header><div class="det-corpo">' +
      (msg ? '<div class="det-msg ' + (msg.tipo || "") + '" role="status">' + esc(msg.texto) + "</div>" : "") +
      (!o.lida ? '<div class="det-msg" role="status">' + (S.lendo === o.folio ? "Lendo as subtarefas, os anexos e os recursos desta OS no Fracttal…" : "Esta OS ainda não foi lida no Fracttal.") + "</div>" : "") +
      '<div class="det-card det-banner"><div class="det-banner-campo"><span class="det-sec">Usina</span><b class="det-banner-t">' + esc(o.usina) + "</b></div>" +
      '<div class="det-banner-campo"><span class="det-sec">Cluster</span><span class="det-banner-v">' + esc(o.cluster) + "</span></div>" +
      (o.cliente ? '<div class="det-banner-campo"><span class="det-sec">Cliente</span><span class="det-banner-v">' + esc(o.cliente) + "</span></div>" : "") +
      '<div class="det-banner-campo"><span class="det-sec">Técnico</span><span class="det-banner-v">' + esc(o.tec || "—") + "</span></div>" +
      (o.responsavel ? '<div class="det-banner-campo"><span class="det-sec">Responsável UFV</span><span class="det-banner-v">' + esc(o.responsavel) + "</span></div>" : "") + "</div>" +
      '<div class="det-cols"><div class="det-card det-rows">' +
      '<div class="det-row"><span class="det-k">Fim da execução</span><span class="det-v">' + esc(R.fmtDT(o.fim)) + "</span></div>" +
      '<div class="det-row"><span class="det-k">Em revisão</span><span class="det-v">' + (o.dias == null ? "—" : o.dias + (o.dias === 1 ? " dia" : " dias")) + "</span></div>" +
      '<div class="det-row"><span class="det-k">Duração real</span><span class="det-v">' + esc(R.fmtDur(real)) + "</span></div>" +
      '<div class="det-row"><span class="det-k">Aberta por</span><span class="det-v">' + esc(o.criadoPor || "—") + "</span></div></div>" +
      '<div class="det-card det-rows">' +
      '<div class="det-row"><span class="det-k">Anexos</span><span class="det-v">' + (o.lida ? o.anexos + " (mínimo " + minF + ")" : "em leitura") + "</span></div>" +
      '<div class="det-row"><span class="det-k">Subtarefas respondidas</span><span class="det-v">' + (o.lida ? subs.filter(respondida).length + " de " + subs.length : "em leitura") + "</span></div>" +
      '<div class="det-row"><span class="det-k">Recursos lançados</span><span class="det-v">' + (o.lida ? (o.recursos || []).length : "em leitura") + "</span></div>" +
      '<div class="det-row"><span class="det-k">Ativo</span><span class="det-v">' + esc(R.ativoNome(t0) || "—") + "</span></div></div></div>" +
      '<div class="det-sec">Critérios</div>' + blocoCriterios(o) +
      '<div class="det-sec">Título</div><div class="det-box det-box-t">' + esc(o.desc || "—") + "</div>" +
      '<div class="det-sec">Notas da OS</div><div class="det-box">' + esc(o.note || "—") + "</div>" +
      blocoTarefas(o) +
      ((o.recursos || []).length ? '<div class="det-sec">Recursos (' + o.recursos.length + ')</div><div class="det-card det-pend">' + o.recursos.map(function (r) {
        return '<div class="det-pend-l"><p>' + esc(r.desc) + "<small>" + esc(r.tipo) + (r.qtd ? " · " + esc(r.qtd) : "") + "</small></p></div>"; }).join("") + "</div>" : "") +
      blocoPend(o) +
      '<div class="det-sec-line"><span class="det-sec">Mensagem ao técnico</span><span class="os-cresce"></span><button type="button" class="gc-btn gc-btn--fantasma" data-copiar-msg>Copiar</button></div>' +
      '<textarea class="gc-campo det-texto" data-msg-tec' + (o.lida ? "" : " disabled") + ">" + esc(o.lida ? R.msgTecnico(o, comentario) : "") + "</textarea>" +
      blocoIA(o) + "</div>" +
      '<footer class="det-foot">' + (POD ?
        '<input class="gc-campo" data-comentario placeholder="Comentário da verificação (vai no registro e na mensagem ao técnico)" value="' + esc(comentario) + '">' +
        '<button type="button" class="gc-btn gc-btn--primario" data-decidir="aprovada">Aprovar</button>' +
        '<button type="button" class="gc-btn gc-btn--contorno det-b-devolver" data-decidir="devolvida">Devolver ao técnico</button>' +
        '<button type="button" class="gc-btn gc-btn--contorno det-b-cliente" data-decidir="cliente">Aguardando cliente</button>' +
        (dec ? '<button type="button" class="gc-btn gc-btn--fantasma" data-decidir="">Desfazer</button>' : "")
        : '<span class="det-ajuda">Decidir é do PCM, da Supervisão de Campo, do Responsável UFV e do administrador.</span><span class="os-cresce"></span>') +
      '<a class="gc-btn gc-btn--fantasma" href="' + esc(APROV + (o.usina_id ? "?usina=" + o.usina_id : "")) + '" title="Aprovar no Fracttal é na Aprovação de OS (o Concluir do OS Creator)">Aprovar no Fracttal</a></footer>';
    // só o miolo do card rola (o cabeçalho e o rodapé ficam parados): redesenhar guarda a posição dele
    var card = $("[data-vos-card]"), antes = card.querySelector(".det-corpo");
    var rolagem = antes ? antes.scrollTop : 0;
    card.innerHTML = h;
    var corpo = card.querySelector(".det-corpo");
    if (corpo) corpo.scrollTop = rolagem;
  }
  function abrir(folio) {
    var o = S.por[folio];
    if (!o) return;
    S.sel = folio;
    S._cardDe = null;
    $("[data-vos-camada]").hidden = false;
    document.body.style.overflow = "hidden";
    var velho = $("[data-vos-card]").querySelector(".det-corpo");
    if (velho) velho.scrollTop = 0;         // outra OS abre do começo (Anterior/Próxima incluídos)
    desenharCard(o);
    $("[data-vos-card]").focus();
    if (!o.lida) lerAgora(o);
  }
  function fechar() {
    S.sel = null;
    $("[data-vos-camada]").hidden = true;
    document.body.style.overflow = "";
    var l = document.querySelector('tr[data-os="' + (S._cardDe || "") + '"]');
    if (l) l.focus();
  }
  function lerAgora(o) {
    S.lendo = o.folio;
    desenharCard(o);
    postar(BASE + "/ler/" + encodeURIComponent(o.folio), {}).then(function (d) {
      S.lendo = null;
      R.comDetalhe(o, d.detalhe);
      o._det = d.detalhe;
      avaliarUma(o);
      desenharTudo();
      if (S.sel === o.folio) desenharCard(o);
    }).catch(function (e) {
      S.lendo = null;
      if (S.sel === o.folio) desenharCard(o, {tipo: "erro", texto: e.message || "O Fracttal não entregou a OS agora."});
    });
  }
  function atualizarOS(o, msg) {
    avaliarUma(o);
    desenharTudo();
    if (S.sel === o.folio) desenharCard(o, msg);
  }

  function decidir(o, situacao) {
    var comentario = ($("[data-comentario]") || {}).value || "";
    postar(BASE + "/decidir", {os: o.folio, situacao: situacao, nota: o.lida ? o.score : null, classe: o.lida ? o.classe : "",
                                comentario: comentario, usina_id: o.usina_id}).then(function (r) {
      if (situacao) S.dec[o.folio] = {status: situacao, nota: o.score, classe: o.classe, comentario: comentario, quem: r.quem, em: r.em, gravando: true};
      else delete S.dec[o.folio];
      var texto = situacao ? "Registrado no Nexus: " + SITUACAO[situacao] + ". O Fracttal não muda (aprovar lá é na Aprovação de OS)." : "Decisão desfeita.";
      if (situacao === "devolvida" && o.lida) {
        copiar(R.msgTecnico(o, comentario), "Mensagem ao técnico").then(function (ok) {
          atualizarOS(o, {tipo: "ok", texto: texto + (ok ? " A mensagem ao técnico foi copiada." : "")});
        });
        return;
      }
      atualizarOS(o, {tipo: "ok", texto: texto});
    }).catch(function (e) { desenharCard(o, {tipo: "erro", texto: e.message}); });
  }

  /* ── a pendência (nova ou editada) ───────────────────────────────────────────────────────────────────────── */
  var EDITANDO = null;
  function campo(nome, rotulo, valor, extra, cheia) {
    return '<label' + (cheia ? ' class="cheia"' : "") + ">" + rotulo + '<input class="gc-campo" name="' + nome + '" value="' + esc(valor || "") + '"' + (extra || "") + "></label>";
  }
  function abrirPend(p, o) {
    EDITANDO = p && p.id ? p : null;
    p = p || {};
    lista("vos-l-ptipo", TIPOS);
    lista("vos-l-pdestino", DESTINOS);
    lista("vos-l-pprio", PRIORIDADES);
    lista("vos-l-pstatus", R.PST);
    lista("vos-l-pos", S.os.map(function (x) { return x.folio + " · " + x.usina; }));
    var osTxt = o ? o.folio + " · " + o.usina : (p.os ? p.os + (S.por[p.os] ? " · " + S.por[p.os].usina : "") : "");
    var f = $("[data-vos-pform]");
    f.innerHTML = '<div class="det-sec-line"><span class="det-sec">' + (EDITANDO ? "Editar pendência" : "Nova pendência") + '</span><span class="os-cresce"></span></div>' +
      '<div class="vos-grade">' +
      campo("os", "OS", osTxt, ' data-lista="vos-l-pos" autocomplete="off" placeholder="número da OS"') +
      campo("tipo", "Tipo", p.tipo || "Material", ' data-lista="vos-l-ptipo" autocomplete="off" required') +
      campo("destino", "Responsável (Cliente ou setor da Grid)", p.destino || "Cliente", ' data-lista="vos-l-pdestino" autocomplete="off" required') +
      campo("prioridade", "Prioridade", p.prioridade || "Média", ' data-lista="vos-l-pprio" autocomplete="off" required') +
      '<label class="cheia">Descrição<textarea class="gc-campo" name="descricao" required maxlength="600">' + esc(p.descricao || "") + "</textarea></label>" +
      campo("item", "Material ou item", p.item, ' maxlength="200"') + campo("qtd", "Quantidade", p.qtd, ' maxlength="40"') +
      campo("status", "Status", p.status || "Aberta", ' data-lista="vos-l-pstatus" autocomplete="off" required') +
      campo("contato", "Contato", p.contato, ' maxlength="200"') +
      campo("solicitado", "Solicitado em", p.solicitado, ' type="date"') + campo("previsao", "Previsão", p.previsao, ' type="date"') +
      '<label class="cheia">Observação<textarea class="gc-campo" name="obs" maxlength="1000">' + esc(p.obs || "") + "</textarea></label></div>" +
      '<div class="det-msg erro" data-pmsg hidden></div><div class="vos-acoes">' +
      (EDITANDO ? '<button type="button" class="gc-btn gc-btn--fantasma" data-pexcluir>Excluir</button><span class="os-cresce"></span>' : "") +
      '<button type="button" class="gc-btn gc-btn--fantasma" data-pfechar>Cancelar</button><button type="submit" class="gc-btn gc-btn--primario">Salvar</button></div>';
    $("[data-vos-pcamada]").hidden = false;
    var d = f.querySelector('[name="descricao"]');
    if (d) d.focus();
  }
  function fecharPend() { $("[data-vos-pcamada]").hidden = true; EDITANDO = null; }
  function valorDe(v, opcoes) {
    var t = sem(v);
    for (var i = 0; i < opcoes.length; i++) if (sem(opcoes[i]) === t) return opcoes[i];
    return v;
  }
  function salvarPend(ev) {
    ev.preventDefault();
    var f = $("[data-vos-pform]"), g = function (n) { var c = f.querySelector('[name="' + n + '"]'); return c ? c.value.trim() : ""; };
    var folio = (g("os").match(/^\d+/) || [""])[0];
    var o = S.por[folio];
    var base = EDITANDO || {};
    var p = {id: base.id || "", os: folio, usina_id: o ? o.usina_id : base.usina_id, usina: o ? o.usina : base.usina || "", cluster: o ? o.cluster : base.cluster || "",
             cliente: o ? o.cliente : base.cliente || "", tipo: valorDe(g("tipo"), TIPOS), destino: valorDe(g("destino"), DESTINOS),
             prioridade: valorDe(g("prioridade"), PRIORIDADES), status: valorDe(g("status"), R.PST), descricao: g("descricao"), item: g("item"),
             qtd: g("qtd"), contato: g("contato"), solicitado: g("solicitado"), previsao: g("previsao"), obs: g("obs")};
    enviarPend(EDITANDO ? "editou" : "criou", p);
  }
  function enviarPend(evento, p) {
    var msg = $("[data-pmsg]");
    postar(BASE + "/pendencia", {evento: evento, pendencia: p}).then(function (r) {
      var agora = r.em;
      if (evento === "criou") S.pend.push(Object.assign({}, p, {id: r.id, criadoEm: agora, atualizadoEm: agora, quem: r.quem, gravando: true}));
      else {
        var i = S.pend.findIndex(function (x) { return x.id === p.id; });
        if (evento === "excluiu") { if (i >= 0) S.pend.splice(i, 1); }
        else if (i >= 0) S.pend[i] = Object.assign({}, S.pend[i], p, {atualizadoEm: agora, quem: r.quem, gravando: true});
      }
      fecharPend();
      var o = S.por[p.os];
      if (o) atualizarOS(o, {tipo: "ok", texto: evento === "excluiu" ? "Pendência excluída." : "Pendência salva."});
      else desenharTudo();
    }).catch(function (e) { if (msg) { msg.hidden = false; msg.textContent = e.message; } });
  }

  /* ── a IA ─────────────────────────────────────────────────────────────────────────────────────────────────── */
  function analisar(o) {
    S.ia[o.folio] = {lendo: true};
    desenharCard(o);
    postar(BASE + "/ia", {dados: R.dadosIA(o), usina_id: o.usina_id}).then(function (r) {
      S.ia[o.folio] = {r: r.analise, modelo: r.modelo, custo: r.custo_usd};
      if (S.sel === o.folio) desenharCard(o);
    }).catch(function (e) {
      S.ia[o.folio] = {erro: e.message};
      if (S.sel === o.folio) desenharCard(o);
    });
  }

  /* ── os eventos ───────────────────────────────────────────────────────────────────────────────────────────── */
  function irAba(aba) {
    if (["fila", "painel", "pendencias", "criterios"].indexOf(aba) < 0) aba = "fila";
    $$("[data-parte]").forEach(function (s) { s.hidden = s.getAttribute("data-parte") !== aba; });
    $$("[data-vos-abas] a").forEach(function (a) { if (a.getAttribute("data-aba") === aba) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
    if (aba === "criterios") desenharCriterios();
  }
  window.addEventListener("hashchange", function () { irAba(location.hash.slice(1)); });
  irAba(location.hash.slice(1));

  // o filtro do servidor: escolher na lista (o `input` sem `inputType` do lista-sugestoes.js) ou o Enter recarrega
  function aplicarServidor(campoEl) {
    var u = new URL(location.href), nome = campoEl.getAttribute("data-vos-servidor"), v = campoEl.value.trim();
    var opcoes = JSON.parse((document.getElementById(campoEl.getAttribute("data-lista")) || {}).textContent || "[]");
    u.searchParams.set(nome, v ? valorDe(v, opcoes) : "*");
    if (u.href !== location.href) location.assign(u.href);
  }
  $$("[data-vos-servidor]").forEach(function (c) {
    c.addEventListener("input", function (ev) { if (!ev.inputType) aplicarServidor(c); });
    c.addEventListener("keydown", function (ev) { if (ev.key === "Enter" && !ev.defaultPrevented) { ev.preventDefault(); aplicarServidor(c); } });
  });
  var tempo = null;
  $$("[data-vos-local]").forEach(function (c) {
    c.addEventListener("input", function () { clearTimeout(tempo); tempo = setTimeout(desenharFila, 150); });
  });
  $$("[data-vos-pf]").forEach(function (c) { c.addEventListener("input", desenharPend); });
  $("[data-vos-limpar]").addEventListener("click", function () { $$("[data-vos-local]").forEach(function (c) { c.value = ""; }); desenharFila(); });
  $$("th[data-ordem]").forEach(function (th) {
    th.addEventListener("click", function () {
      var k = th.getAttribute("data-ordem");
      S.ordem = S.ordem.k === k ? {k: k, d: -S.ordem.d} : {k: k, d: (k === "dias" || k === "alertas") ? -1 : 1};
      desenharFila();
    });
  });
  var corpoFila = $("[data-vos-linhas]");
  corpoFila.addEventListener("click", function (ev) { var tr = ev.target.closest("tr[data-os]"); if (tr) abrir(tr.getAttribute("data-os")); });
  corpoFila.addEventListener("keydown", function (ev) { var tr = ev.target.closest("tr[data-os]"); if (tr && (ev.key === "Enter" || ev.key === " ")) { ev.preventDefault(); abrir(tr.getAttribute("data-os")); } });

  $("[data-vos-veu]").addEventListener("click", fechar);
  $("[data-vos-card]").addEventListener("click", function (ev) {
    var o = S.por[S.sel];
    if (!o) return;
    var b = ev.target.closest("button,a");
    if (!b) return;
    if (b.hasAttribute("data-fechar")) return fechar();
    if (b.hasAttribute("data-passo")) {
      var i = S.vista.indexOf(o) + (+b.getAttribute("data-passo"));
      if (S.vista[i]) abrir(S.vista[i].folio);
      return;
    }
    if (b.hasAttribute("data-decidir")) return decidir(o, b.getAttribute("data-decidir"));
    if (b.hasAttribute("data-copiar-msg")) {
      var t = ($("[data-msg-tec]") || {}).value || "";
      return copiar(t, "Mensagem ao técnico").then(function (ok) { if (ok) desenharCard(o, {tipo: "ok", texto: "Mensagem copiada."}); });
    }
    if (b.hasAttribute("data-registrar")) {
      var k = b.getAttribute("data-registrar");
      var d = k === "nova" ? {} : (o.pendDet || [])[+k] || {};
      return abrirPend({tipo: d.tipo, destino: d.destino, descricao: d.descricao, prioridade: "Média", status: "Aberta"}, o);
    }
    if (b.hasAttribute("data-registrar-ia")) {
      var x = ((S.ia[o.folio] || {}).r || {}).pendencias_cliente[+b.getAttribute("data-registrar-ia")] || {};
      return abrirPend({tipo: valorDe(x.tipo || "Outro", TIPOS), destino: valorDe(x.responsavel || "Cliente", DESTINOS), descricao: x.descricao, item: x.item,
                        qtd: x.quantidade, prioridade: valorDe(x.prioridade || "Média", PRIORIDADES), status: "Aberta"}, o);
    }
    if (b.hasAttribute("data-editar-pend")) {
      var p = S.pend.find(function (z) { return z.id === b.getAttribute("data-editar-pend"); });
      return p && abrirPend(p, null);
    }
    if (b.hasAttribute("data-ia-analisar")) return analisar(o);
    if (b.hasAttribute("data-copiar-ia")) {
      var v = ((S.ia[o.folio] || {}).r || {})[b.getAttribute("data-copiar-ia")] || "";
      return copiar(R.semLacunas(v), "Texto da IA").then(function (ok) { if (ok) desenharCard(o, {tipo: "ok", texto: "Copiado."}); });
    }
  });
  // o comentário entra na mensagem ao técnico enquanto se digita
  $("[data-vos-card]").addEventListener("input", function (ev) {
    if (!ev.target.matches("[data-comentario]")) return;
    var o = S.por[S.sel], m = $("[data-msg-tec]");
    if (o && o.lida && m) m.value = R.msgTecnico(o, ev.target.value);
  });
  document.addEventListener("keydown", function (ev) {
    if (ev.key !== "Escape") return;
    if (!$("[data-vos-tcamada]").hidden) { $("[data-vos-tcamada]").hidden = true; return; }
    if (!$("[data-vos-pcamada]").hidden) return fecharPend();
    if (!$("[data-vos-camada]").hidden) fechar();
  });
  $("[data-vos-pveu]").addEventListener("click", fecharPend);
  $("[data-vos-pform]").addEventListener("submit", salvarPend);
  $("[data-vos-pform]").addEventListener("click", function (ev) {
    if (ev.target.closest("[data-pfechar]")) return fecharPend();
    if (ev.target.closest("[data-pexcluir]") && EDITANDO) enviarPend("excluiu", {id: EDITANDO.id, os: EDITANDO.os});
  });
  $("[data-vos-tveu]").addEventListener("click", function () { $("[data-vos-tcamada]").hidden = true; });
  $("[data-vos-tfechar]").addEventListener("click", function () { $("[data-vos-tcamada]").hidden = true; });
  $("[data-vos-pend]").addEventListener("click", function (ev) {
    var a = ev.target.closest("[data-abrir-os]");
    if (a) { ev.preventDefault(); return abrir(a.getAttribute("data-abrir-os")); }
    var b = ev.target.closest("[data-editar-pend]");
    if (b) { var p = S.pend.find(function (z) { return z.id === b.getAttribute("data-editar-pend"); }); if (p) abrirPend(p, null); }
  });
  var nova = $("[data-vos-nova-pend]");
  if (nova) nova.addEventListener("click", function () { abrirPend(null, null); });
  $("[data-vos-copiar-pend]").addEventListener("click", function () {
    copiar(R.copyPend(pendDaVista()), "Pendências para a planilha");
  });
  $("[data-vos-email-pend]").addEventListener("click", function () {
    var t = R.mailPend(pendDaVista(), ASSINATURA);
    copiar(t || "Nenhuma pendência em aberto neste filtro.", "E-mails das pendências (já copiados)", true);
  });

  carregar();
})();
