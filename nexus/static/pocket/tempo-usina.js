/* A usina aberta no Tempo real do Nexus Pocket (27/12/2026): as três abas (Inversores, Trackers e ETM), a curva do dia do inversor e
   a do tracker, a estação, e a OS do equipamento: abre a que já existe ou cria a nova com a usina e o ativo prontos.
   As contas moram no tempo-contas.js; aqui, só a tela. A leitura é a da Sala de controle, pelo NP.perf.
   Uma usina pode ter mais de uma planta na fonte (`plantas` da lista): cada parte lê, falha e se atualiza sozinha.
   `u`, uma parte: {f, pid, sk: a fonte nas rotas, nome: o nome físico, que as rotas pedem, mostra: o que a tela escreve, st}. */
(function (NP) {
  "use strict";
  var h = NP.h, C = NP.contas, MIN = 60000, leitor = C.criarLeitor(NP.perf, NP.espera), querendo = "", ultima = "";      // um leitor por página: a fila é uma só

  function grau(v) { return v == null ? "—" : NP.num(v, 0) + "°"; }
  function kw(v) { return v == null ? "—" : NP.num(v, v && Math.abs(v) < 1000 ? 1 : 0) + " kW"; }
  function deAgora(i) { return i.semCom ? null : i.kw; }                 // sem comunicação, a potência é a da última leitura, e não a de agora
  function dia(t) { return t.r.dia || NP.hoje(); }
  function parte(x, p) { return {id: x.id, f: p.f, pid: p.pid, sk: C.SK[p.f], nome: p.u, mostra: p.nome || x.nome, st: p.st || x.st}; }
  function maiorEm(y) { return y.indexOf(C.maior(y)); }                 // no dia que já passou, o gráfico em repouso lê o pico
  function noite(u) { return C.ehNoite(u.st, NP.minutoDeHoje()); }
  /* a curva de hoje antes do sol: o gráfico começa às 5h30, e a API PV só manda o inversor que já teve corrente. "" = já é dia, ou outro dia */
  function cedo(d0) { var m = NP.minutoDeHoje(); return d0 !== NP.hoje() || m >= 420 ? "" : m < 330 ? "A curva de hoje começa às 5h30." : "Ainda não há leitura com sol hoje."; }
  function horaDe(ts) { var m = C.minuto(ts), d = String(ts || "").slice(0, 10); return m == null ? "" : NP.hm(m) + (/^\d{4}-/.test(d) && d !== NP.hoje() ? " de " + NP.dm(d) : ""); }

  /* o `st` é o da lista de quando a usina foi aberta. Já é dia no relógio e ela segue "sem sol": a lista é lida de novo antes de
     julgar, senão o primeiro Atualizar da manhã ainda dizia "Sem sol agora" */
  function amanheceu(u) {
    if (u.st !== "sem_sol" || C.ehNoite("", NP.minutoDeHoje())) return Promise.resolve();
    return NP.tempoDeNovo(u.id).then(function (x) {
      var p = x && x.plantas.filter(function (q) { return String(q.pid) === String(u.pid); })[0];
      if (p) u.st = p.st || x.st;
    }, function () { /* a lista não veio: vale a de antes */ });
  }

  // ── as leituras ───────────────────────────────────────────────────────────────────────────────────────────────────────────
  /* cada uma: {chave, validade, texto, pedir(agora)}. `agora` é o Atualizar com a leitura de mais de 15 min: na API PV, a leitura nova na fonte */
  function lerInversores(u) {
    var chave = "usina-" + u.sk + ":" + u.pid;
    // a SolarEdge conta os pedidos por dia: 5 min, a validade da cópia do servidor
    return {chave: chave, validade: (u.sk === "solaredge" ? 5 : 2) * MIN, texto: "Lendo os inversores", pedir: function (agora) {
      return amanheceu(u).then(function () {
        return leitor.detalhe(u, agora, noite(u) || u.st === "sem_comm", function () { NP.ritmo(chave, 30000); });      // ao vivo na API PV: de 10 a 60 s
      }).then(function (d) {
        if (noite(u) || !(C.idadeDaCopia(d, Date.now()) > 600)) return d;
        NP.ritmo(chave, 6000); return renovada(u, d, 6);
      });
    }};
  }
  /* a SunOp entrega a cópia que tem, às vezes de horas atrás, e o pedido faz o servidor renová-la por trás: pergunta de novo, de 3 em 3 s,
     até a nova chegar. Não chegou (a SunOp pausada, a borda fechada), fica a que há, com a hora e o aviso */
  function renovada(u, d, vezes) {
    if (!vezes || d.retido) return Promise.resolve(d);
    return NP.espera(3000).then(function () { return leitor.detalhe(u); }).then(function (n) { return n.cache_ts !== d.cache_ts ? n : renovada(u, n, vezes - 1); }, function () { return d; });
  }
  /* a lista da fonte; onde ela não traz tracker, a leitura da hora do supervisório. {d, pausa} ou {scada} ou {} */
  function lerTrackers(u) {
    function scada() { return C.comFrase(lerScada(u), "scada", "A leitura dos trackers").then(function (d) { return {scada: d}; }); }
    return {chave: "trackers-" + u.sk + ":" + u.pid, validade: 2 * MIN, texto: "Lendo os trackers", pedir: function () {
      var rota = C.rotaTrackers(u.sk, u.pid);
      if (!rota) return scada();
      return C.comFrase(NP.perf(rota), u.sk, "A lista dos trackers").then(function (d) {
        if (!(d.trackers || []).length) return scada();                 // a falha dele sobe: "não veio" não é "não tem"
        return d.sem_comunicacao ? lerPausa(u).then(function (p) { return {d: d, pausa: p}; }) : {d: d};      // a usina inteira muda: é defeito, ou é a SunOp pausada?
      });
    }};
  }
  function trackersDe(q, desde) { return q.scada ? C.trackersDoScada(q.scada) : q.d ? C.trackersDaUsina(q.d, desde, NP.hoje(), NP.hoje(1)) : null; }
  /* a análise da estação vem da fonte inteira, uma leitura para todas as usinas dela; sem ela, o supervisório */
  function lerEtm(u) {
    var rota = C.rotaEtm(u.sk);
    return rota ? {chave: "etm-" + u.sk, validade: 5 * MIN, texto: "Lendo a estação", pedir: function () { return C.comFrase(NP.perf(rota), u.sk, "A leitura da estação"); }} : lerEstacao(u);
  }
  function lerEstacao(u) { return {chave: "estacao-" + u.sk + ":" + u.pid, validade: 2 * MIN, texto: "Lendo a estação", pedir: function () { return C.comFrase(lerScada(u), "scada", "A leitura da estação"); }}; }
  /* a leitura da hora do supervisório traz os trackers e a estação: um pedido só para as duas abas */
  function lerScada(u) { return NP.ler("scada-" + u.sk + ":" + u.pid, 2 * MIN, function () { return NP.perf(C.rotaScada(u.sk, u.pid, u.nome)); }); }
  function atualizar(bt, u, o, chegou) { NP.esquecer("scada-" + u.sk + ":" + u.pid); NP.reler(bt, o.chave, o.pedir, chegou); }      // o Atualizar pede de novo também o pedido repartido
  function lerJa(o) { return NP.ler(o.chave, o.validade, o.pedir); }
  /* por que a SunOp não leu: "domingo", "teto" ou "". As rotas de uma usina não dizem; a análise da estação diz, da memória do servidor,
     e o NP.ler junta este pedido com o da aba ETM */
  function lerPausa(u) { return u.sk !== "sunop" ? Promise.resolve("") : lerJa(lerEtm(u)).then(function (d) { return d.sunop_pausa || ""; }, function () { return ""; }); }

  // ── a usina: as três abas já dizem onde está o problema ───────────────────────────────────────────────────────────────────
  var ABAS = [["inversores", "Inversores"], ["trackers", "Trackers"], ["etm", "ETM"]];
  NP.tempoUsina = function (t, x) {
    if (ultima !== t.r.u) { NP.esquecer("curva"); querendo = ""; ultima = t.r.u; }      // outra usina: a curva da usina inteira pesa de 1 a 3 MB cada
    var P = x.plantas.map(function (p) { return parte(x, p); });
    if (t.r.det) { equipamento(t, x, P); return; }
    var atual = ABAS.some(function (q) { return q[0] === t.r.aba; }) ? t.r.aba : "inversores", nav, nota = h("div"), onde = h("div");
    NP.por(t.corpo, nav = NP.abas(t.r, ABAS.map(function (q) { return {id: q[0], nome: q[1], det: "Lendo"}; }), atual),
      /^(sem_comm|sem_producao|desligada)$/.test(x.st) && (x.det || x.texto) && NP.aviso(x.det || x.texto), nota, onde);
    var LADO = {inversores: abaInversores, trackers: abaTrackers, etm: abaEtm}, TELA = {inversores: telaInversores, trackers: telaTrackers, etm: telaEtm};
    ABAS.forEach(function (q) {
      var lidas = P.map(function () { return null; }), pausa = "";
      /* o que cada parte leu, para o texto da aba: `q` lida, ou false quando não veio (e: o erro) */
      function conta(k, lida, e) {
        lidas[k] = lida; pausa = pausa || C.pausaDoErro(e);
        if (!t.viva || lidas.indexOf(null) >= 0) return;
        var vieram = P.filter(function (_, i) { return lidas[i] !== false; });
        var A = vieram.length ? LADO[q[0]](vieram, lidas.filter(function (l) { return l !== false; })) : {texto: pausa ? "SunOp pausada" : "Não veio", tom: ""};
        NP.naAba(nav, q[0], A);
        if (q[0] === "inversores") NP.por(nota, vieram.length === P.length && C.difereDaLista(A, x) && NP.aviso("Na lista das usinas: " + x.texto + "."));
      }
      P.forEach(function (u, k) {
        if (q[0] !== atual) { lerAba(q[0], u).then(function (l) { conta(k, l); }, function (e) { conta(k, false, e); }); return; }
        var bloco = h("div"); NP.junta(onde, P.length > 1 && NP.sec(u.mostra), bloco);
        TELA[q[0]](t, x, u, bloco, function (l, e) { conta(k, l, e); });
      });
    });
  };
  /* a leitura de uma aba que não está aberta, só para o texto dela */
  function lerAba(id, u) {
    return id === "inversores" ? lerJa(lerInversores(u)) : id === "trackers" ? lerJa(lerTrackers(u))
      : lerJa(lerEtm(u)).then(function (d) { return !d.rows || C.linhasDaEtm(d, u.pid, u.nome).length ? d : lerJa(lerEstacao(u)); });
  }
  /* o texto e o tom de cada aba, com as partes que vieram */
  function abaInversores(P, L) { return C.abaInversores(L.map(function (d, i) { return avaliar(P[i], d).R; })); }
  function abaTrackers(P, L) {
    var Ts = L.map(function (q) { return trackersDe(q, {}); }).filter(Boolean);
    if (L.some(function (q) { return q.pausa; }) && Ts.every(function (T) { return T.muda; })) return {texto: "SunOp pausada", tom: ""};
    return C.abaDosTrackers(Ts.length ? {tem: true, muda: Ts.every(function (T) { return T.muda; }), cedo: Ts.every(function (T) { return T.cedo; }), lista: [].concat.apply([], Ts.map(function (T) { return T.lista; })), alerta: [].concat.apply([], Ts.map(function (T) { return T.alerta; }))} : null);
  }
  /* a curva guardada de outro dia não diz nada da estação agora */
  function sinais(r) { return C.outroDia(r, NP.hoje()) ? {aba: "Sem leitura hoje", tom: "", sinais: []} : C.sinaisDaEtm(r); }
  function abaEtm(P, L) {
    var S = [].concat.apply([], L.map(function (d, i) { return d.rows ? C.linhasDaEtm(d, P[i].pid, P[i].nome).map(sinais) : C.estacoesDoScada(d) ? [{aba: "Leitura da hora", tom: ""}] : []; }));
    S.sort(function (a, b) { return C.PESO_ABA.indexOf(a.tom) - C.PESO_ABA.indexOf(b.tom); });
    return S.length ? {texto: S[0].aba, tom: S[0].tom} : {texto: "Não tem", tom: ""};
  }

  // ── os inversores ─────────────────────────────────────────────────────────────────────────────────────────────────────────
  function avaliar(u, d) { return C.lerUsina(d, u.st, NP.minutoDeHoje(), Date.now()); }
  function telaInversores(t, x, u, onde, conta) {
    var o = lerInversores(u);
    function pinta(d, quieto) {
      var a = avaliar(u, d), R = a.R, U = a.U, A = C.abaInversores([R]);
      function grupo(nome, L, tom) {
        return L.length ? [NP.sec(nome, L.length, tom), NP.comMais(L.map(function (i) {
          return umInversor(i, R.cheia, {a: "tempo", u: t.r.u, det: u.pid + "~" + i.id}, i.sit.nota.indexOf(nome) ? i.sit.nota : "");      // "Sem geração agora" já está no título do grupo
        }), 12, "Mostrar os outros " + (L.length - 12), u.pid + nome)] : null;
      }
      conta(d);
      NP.por(onde, NP.leituraDas(C.horaDaLeitura(U), function () { NP.reler(this, o.chave, function () { return o.pedir(U.min > 15 || !!d.sem_tabela); }, pinta); }), U.aviso && NP.aviso(U.aviso),
        U.inv.length ? [grupo(x.pausada && A.texto === "Sem leitura" ? A.texto : "Com alerta", R.alerta, A.tom || "semcom"), grupo("Gerando", R.gerando, "ok"), grupo(a.noite ? "Sem sol" : "Sem geração", R.parado)]
          : NP.vazio(!d.sem_tabela ? "A fonte não trouxe os inversores desta usina." : R.noite ? "Sem sol agora. A leitura dos inversores volta ao amanhecer."
            : "Sem leitura dos inversores agora. O botão Atualizar consulta a fonte e pode levar até um minuto."));
      if (quieto) return;
      NP.surgem(onde);
      NP.lista(onde.querySelectorAll(".np-barras")).slice(0, 8).forEach(function (e, i) {
        NP.lista(e.children).forEach(function (b, k) { NP.anima(b, [{transform: "scaleY(0)", transformOrigin: "50% 100%"}, {transform: "none", transformOrigin: "50% 100%"}], 420, {delay: 60 + i * 45 + k * 14}); });
      });
    }
    t.ler(Object.assign({}, o, {onde: onde, pintar: pinta, falhou: function (e) { conta(false, e); }}));
  }
  /* o inversor na lista: o nome, a potência, o que ele tem e uma barra por string */
  function umInversor(i, cheia, ir, nota) {
    var s = i.s.filter(function (q) { return q.e !== "trancada"; });
    return h("a", {"class": "np-inv", href: NP.endereco(ir)}, h("span", {"class": "np-inv-1"}, h("b", {}, NP.junto(i.nome)), h("span", {}, kw(deAgora(i))), NP.ico("caret-right")),
      nota && h("span", {"class": "np-inv-2" + (i.sit.tom ? " t-" + i.sit.tom : "")}, nota),
      s.length > 0 && h("span", {"class": "np-barras", role: "img", "aria-label": (i.un === "A" ? "Corrente" : "Potência") + " das " + s.length + " strings"}, s.map(function (q) {
        return h("i", {"class": C.classeDaString(q, i.sit), style: "--a:" + Math.round(Math.max(0, Math.min(1, (q.a || 0) / cheia)) * 100) + "%"});
      })));
  }

  // ── os trackers ───────────────────────────────────────────────────────────────────────────────────────────────────────────
  /* pinta(T, quieto) com a lista e, de novo, com o "desde" dos parados, que chega depois; sem ele, fica só "Parado" */
  function comDesde(t, u, q, pinta) {
    var T = trackersDe(q, {});
    if (!T || !T.parados.length) return;
    NP.ler("parou-" + u.sk + ":" + u.pid + ":" + T.parados.join(), 10 * MIN, function () { return NP.perf(C.rotaParou(u.sk, u.pid, T.parados)); })
      .then(function (p) { if (t.viva) pinta(trackersDe(q, p.desde), true); }, function () { /* fica só "Parado" */ });
  }
  function telaTrackers(t, x, u, onde, conta) {
    var o = lerTrackers(u), giro = Promise.resolve();                    // o "desde" dos parados troca a lista: espera os ângulos acabarem de girar
    function linha(k) {
      return NP.linha({ir: {a: "tempo", u: t.r.u, aba: "trackers", det: u.pid + "~" + k.id}, antes: NP.mesa(k.at, k.alvo, k.mesa), nome: NP.junto(C.nomeTrk(k.id)), det: k.nota && NP.tom(k.nota, k.tom),
        dir: NP.medida(grau(k.at), k.alvo == null ? "" : "alvo " + grau(k.alvo))});
    }
    function lista(T, quieto) {
      if (!T) { NP.por(onde, NP.vazio("Sem trackers no tempo real desta usina.")); return; }
      NP.por(onde, NP.leituraDas(horaDe(T.lida) + (T.doScada ? ", do supervisório" : ""), function () { atualizar(this, u, o, chegou); }),
        T.duas && NP.aviso("O supervisório junta duas usinas nesta lista."),
        T.alerta.length > 0 && [NP.sec("Com alerta", T.alerta.length, C.abaDosTrackers(T).tom), NP.comMais(T.alerta.map(linha), 20, "Mostrar os outros " + (T.alerta.length - 20), u.pid + "alerta")],
        T.bons.length > 0 && [NP.sec(T.cedo ? "Sem sol" : "No alvo", T.bons.length, T.cedo ? "" : "ok"), NP.comMais(T.bons.map(linha), 8, "Mostrar os outros " + (T.bons.length - 8), u.pid + "bons")]);
      if (quieto) return;
      NP.surgem(onde);
      NP.lista(onde.querySelectorAll(".np-mesa .at")).slice(0, 11).forEach(function (e, i) { NP.anima(e, [{transform: "rotate(0deg)"}, {transform: e.style.transform}], 700, {delay: 120 + i * 40}); });
      giro = NP.espera(1300);
    }
    function chegou(q, quieto) {
      conta(q);
      if (q.pausa) { NP.por(onde, NP.vazio(C.comPausa("Sem leitura dos trackers agora", q.pausa))); return; }
      lista(trackersDe(q, {}), quieto); comDesde(t, u, q, function (T) { giro.then(function () { if (t.viva) lista(T, true); }); });
    }
    t.ler(Object.assign({}, o, {onde: onde, pintar: chegou, falhou: function (e) { conta(false, e); }}));
  }

  // ── a estação ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
  function telaEtm(t, x, u, onde, conta) {
    var o = lerEtm(u), d0 = dia(t), eHoje = d0 === NP.hoje();
    function supervisorio() {                                          // a fonte não traz a análise: a leitura da hora do supervisório
      var s = lerEstacao(u);
      function pinta(d) {
        var l = C.estacoesDoScada(d);
        conta(d);
        NP.por(onde, l ? [NP.leituraDas(d.quando && d.quando + ", do supervisório", function () { atualizar(this, u, s, pinta); }), l.map(function (e) { return [l.length > 1 && NP.sec("Estação " + e.nome), NP.ficha(e.itens)]; })]
          : NP.vazio("Sem estação meteorológica no tempo real desta usina."));
      }
      t.ler(Object.assign({}, s, {onde: onde, pintar: pinta, falhou: function (e) { conta(false, e); }}));
    }
    function pinta(d, quieto) {
      var L = d.rows ? C.linhasDaEtm(d, u.pid, u.nome) : [], caixas;
      if (!L.length) { supervisorio(); return; }
      conta(d);
      caixas = L.map(function () { return h("div"); });
      NP.por(onde, NP.leituraDas(horaDe(L[0].ultima_leitura), function () { NP.reler(this, o.chave, o.pedir, pinta); }), C.rotaEtmDia(u.sk, u.pid, d0, "") && NP.dias(t.r, 6),
        L.map(function (r, i) { return [L.length > 1 && NP.sec(String(r.usina).split(" · ").pop()), caixas[i]]; }));
      L.forEach(function (r, i) { estacao(r, caixas[i], !quieto, d.sunop_pausa); });                   // depois de entrar na página: o gráfico mede a largura
    }
    function estacao(r, onde, mexe, pausa) {
      var velha = eHoje ? C.outroDia(r, NP.hoje()) : "", agora = eHoje && !velha;
      var caixa = h("div"), ficha = h("div"), rota = C.rotaEtmDia(u.sk, u.pid, d0, r.etm_est), avisos = sinais(r).sinais.filter(function (q) { return q.tipo === "crit" || q.tipo === "warn"; }), chave;
      function desenha(s, mexe) {
        var osEst = null, c = C.irradiancia(s), le = h("div", {"class": "np-le"}), g = h("div", {"class": "np-graf"}), alto = Math.max(c.pico.poa || 0, c.pico.ghi || 0);
        function estado(k) { return agora && ((r.sensores || {})[k] || {}).status; }
        if (!c.x.length) NP.por(caixa, NP.vazio(C.comPausa(eHoje ? "A estação ainda não tem leitura hoje" : "Sem leitura da estação neste dia", pausa)));
        else {
          NP.por(caixa, velha && NP.aviso(C.comPausa("Ainda sem leitura hoje", pausa) + " Esta curva é de " + NP.dm(velha) + "."), le, g);
          NP.grafico(g, {x: c.x, un: "W/m²", nome: "Irradiância do dia", repouso: agora ? -1 : maiorEm(c.pico.poa == null ? c.ghi : c.poa), ticks: alto <= 1200 ? [0, 400, 800, 1200] : NP.degraus(alto, 0), mexe: mexe,
            series: [{y: c.ghi, cor: "var(--serie-ghi)", larg: 2.25, frente: 0, ponto: true}, {y: c.poa, cor: "var(--serie-poa)", larg: 2.25, frente: 1, ponto: true}],
            ler: function (i) {
              NP.por(le, h("time", {}, i < 0 ? "Sem leitura" : NP.hm(c.x[i]) + ", em W/m²"), NP.leitura(NP.num(i < 0 ? null : c.poa[i], 0), "POA", "var(--serie-poa)"), NP.leitura(NP.num(i < 0 ? null : c.ghi[i], 0), "GHI", "var(--serie-ghi)"));
            }});
        }
        NP.por(ficha, NP.ficha([C.sensor("POA", c.pico.poa, estado("poa")), C.sensor("GHI", c.pico.ghi, estado("ghi")), c.pico.poari != null && C.sensor("POA-RI", c.pico.poari, estado("poari")), agora && C.modulo(r), agora && C.ambiente((NP.lido("trackers-" + u.sk + ":" + u.pid) || {}).scada)]),
          agora && avisos.length > 0 && [NP.sec("Sinais", avisos.length), NP.linhas(avisos.map(function (q) { return NP.linha({nome: NP.tom(q.curto, q.tom), det: q.info}); })),
            osEst = h("div")]);
        if (osEst) aDaEstacao(t, x, u, osEst, C.osDaEstacao(avisos, x.id));
      }
      NP.por(onde, caixa, NP.vao(18), ficha);
      if (eHoje) { desenha(r.spark, mexe); return; }
      if (!rota) { NP.por(caixa, NP.vazio("Esta fonte só entrega a estação do dia de hoje.")); return; }
      chave = "etmdia-" + u.sk + ":" + u.pid + ":" + (r.etm_est || "") + ":" + d0; querendo = "etm:" + d0;
      t.ler({chave: chave, validade: 1440 * MIN, texto: "Lendo a estação", onde: caixa,
        pedir: function () { return NP.espera(400).then(function () { return C.comFrase(leitor.estacao(u.sk, u.pid, d0, r.etm_est, function () { return querendo === "etm:" + d0; }), u.sk, "A leitura da estação de " + NP.dm(d0)); }); },
        pintar: function (d, quieto) { if (!(d.labels || []).length) NP.esquecer(chave); desenha(d, !quieto); }});
    }
    if (C.rotaEtm(u.sk)) t.ler(Object.assign({}, o, {onde: onde, pintar: pinta, falhou: function (e) { conta(false, e); }})); else supervisorio();
  }

  // ── um equipamento: `det` = a planta na fonte, "~", o id do inversor ou do tracker ────────────────────────────────────────
  function equipamento(t, x, P) {
    var k = t.r.det.indexOf("~"), pid = t.r.det.slice(0, k), id = t.r.det.slice(k + 1), u = P.filter(function (q) { return String(q.pid) === pid; })[0], trk = t.r.aba === "trackers";
    if (k < 0 || !u) { NP.por(t.corpo, NP.vazio("Este equipamento não está no tempo real de " + x.nome + ".")); return; }
    if (trk) umTracker(t, x, u, id); else { t.titulo("Inversor"); umInversorAberto(t, x, u, id); }      // o nome vem com a leitura
  }
  /* o que já se leu há até 10 min serve; senão lê, e pinta uma vez só: a curva não recomeça no meio */
  function comLeitura(t, o, onde, pinta) {
    var d = NP.lido(o.chave, 10 * MIN);
    if (d) pinta(d); else t.ler(Object.assign({}, o, {onde: onde, forcar: true, pintar: pinta}));
  }
  function denovo(chave, f) { return NP.botao("Tentar de novo", "contorno", function () { NP.esquecer(chave); f(); }); }

  // ── o inversor ────────────────────────────────────────────────────────────────────────────────────────────────────────────
  function umInversorAberto(t, x, u, id) {
    t.explica([["", "A corrente de cada string ao longo do dia; na SolarEdge, a potência."], ["", "Toque numa string da lista para acender a linha dela; arraste o dedo no gráfico para ler a hora."]]);
    comLeitura(t, lerInversores(u), t.corpo, function (d) {
      var a = avaliar(u, d), i = a.U.inv.filter(function (q) { return q.id === id; })[0], curva = h("div"), os = h("div");
      if (!i) { NP.por(t.corpo, NP.vazio("A fonte não trouxe este inversor na leitura de agora.")); return; }
      t.titulo(i.nome);
      NP.por(t.corpo, h("p", {"class": "np-sub"}, u.mostra + ". ", i.sit.nota ? [NP.tom(i.sit.nota, i.sit.tom), deAgora(i) > 0 && ", " + kw(i.kw) + " agora"] : i.kw == null ? "Sem potência na fonte" : kw(i.kw) + " agora"), os, NP.dias(t.r, 6), curva);
      curvaDoInversor(t, u, i, C.agoraDasStrings(i, a.noite), curva);
      daOs(t, x, u, os, {tipo: "strings", equipamento: i.nome, nome: i.nome, novo: C.osDoInversor(i, x.id), nomes: a.U.inv.reduce(function (o, q) { o[q.nome] = 1; return o; }, {})});
    });
  }
  function curvaDoInversor(t, u, i, det, onde) {
    var d0 = dia(t), eHoje = d0 === NP.hoje(), chave = C.chaveCurva(u.sk, u.pid, i.id, d0);
    querendo = chave;
    if (!C.rotaCurva(u.sk, u.pid, i.id, d0)) { NP.por(onde, NP.vazio("A fonte desta usina não traz a curva por string.")); return; }
    if (eHoje && NP.minutoDeHoje() < 330) { NP.por(onde, NP.vazio(cedo(d0))); return; }
    t.ler({chave: chave, validade: C.validadeDoDia(d0, NP.hoje(), NP.minutoDeHoje()), texto: "Lendo a curva", onde: onde,
      pedir: function () {
        return NP.espera(eHoje ? 0 : 400).then(function () {                             // o dedo nas setas: só o dia em que ele parou vira pedido
          return C.comFrase(leitor.curva(u.sk, u.pid, i.id, d0, function () { return querendo === chave; }), u.sk, "A curva de " + NP.dm(d0));
        });
      },
      pintar: function (d, quieto) {
        var c = C.curvaDoInversor(d, i, det.trancadas), falhou = C.falhouNaFonte(d, i), porque;
        if (c && c.strings.length) { desenhar(onde, c, C.stringsDoDia(c, det, eHoje), eHoje, det, !quieto); return; }
        if (falhou || !(d.inversores || []).length) NP.esquecer(chave);                  // o vazio não fica guardado
        lerPausa(u).then(function (p) {                                                  // a pausa também não lê o dia que passou
          if (!t.viva || querendo !== chave) return;
          porque = (!falhou && cedo(d0)) || C.porqueVazia(d, i, p);
          NP.por(onde, falhou ? NP.aviso(porque, true) : NP.vazio(porque), denovo(chave, function () { NP.por(onde); curvaDoInversor(t, u, i, det, onde); }),
            u.sk !== "solaredge" && C.rotaPotencia(u.sk, u.pid, d0) && [NP.vao(10), NP.botao("Ver a potência do inversor", "contorno", function () { potencia(t, u, i, onde); })]);
        });
      }});
  }
  /* a reserva, só no toque: a potência do inversor, uma linha. O pedido lê a usina inteira */
  function potencia(t, u, i, onde) {
    var d0 = dia(t), chave = "potencia-" + u.sk + ":" + u.pid + ":" + d0;
    NP.por(onde);
    t.ler({chave: chave, validade: 5 * MIN, texto: "Lendo a potência", onde: onde, pedir: function () { return C.comFrase(NP.perf(C.rotaPotencia(u.sk, u.pid, d0), {prazo: 150000}), u.sk, "A potência de " + NP.dm(d0)); },
      pintar: function (d, quieto) {
        var c = C.potenciaDoInversor(d, i), q = (d.dias || [])[0] || {}, p = C.porqueSemPotencia(d), le = h("div", {"class": "np-le"}), g = h("div", {"class": "np-graf"});
        if (!c) {
          if (q.situacao !== "ok") NP.esquecer(chave);
          NP.por(onde, p.falhou ? [NP.aviso(p.texto, true), denovo(chave, function () { potencia(t, u, i, onde); })] : NP.vazio(p.texto));
          return;
        }
        NP.por(onde, le, g);
        NP.grafico(g, {x: c.x, un: "kW", nome: "Potência do inversor no dia", ticks: NP.degraus(C.maior(c.y), 0), repouso: d0 === NP.hoje() ? -1 : maiorEm(c.y), mexe: !quieto, series: [{y: c.y, cor: "var(--tinta)", larg: 2.5, ponto: true}],
          ler: function (k) { NP.por(le, h("time", {}, k < 0 ? "Sem leitura" : NP.hm(c.x[k])), NP.leitura(kw(k < 0 ? null : c.y[k]), "potência do inversor", "var(--tinta)")); }});
      }});
  }
  /* a curva, uma linha por string, e a lista delas, que acende a linha. A com problema já vem acesa */
  function desenhar(onde, c, lista, eHoje, det, mexe) {
    var pico = C.picoDe(c), repouso = eHoje ? -1 : maiorEm(c.x.map(function (_, i) { return C.mediaEm(c, i, ""); })), acesa = eHoje && !det.parado ? (lista.filter(C.ruim)[0] || {n: ""}).n : "", marca = C.marcaDaParada(c, eHoje, det.caiu);
    var le = h("div", {"class": "np-le"}), g = h("div", {"class": "np-graf"}), lst = h("div", {"class": "np-strings" + (lista.some(function (s) { return (s.n + val(s.valor)).length > 8; }) ? " np-strings--largas" : "")}, lista.map(function (s) {
      return h("button", {type: "button", "data-s": s.n, "aria-label": "String " + s.n + ", " + val(s.valor), onclick: function () { acesa = s.n === acesa ? "" : s.n; pinta(false); g.scrollIntoView({block: "nearest", behavior: "smooth"}); }},
        h("span", {}, s.n), h("b", {"class": C.ruim(s) && "t-" + (s.estado === "sem_corrente" ? "critico" : "severo")}, val(s.valor)));
    }));
    function val(v) { return v == null ? "—" : NP.num(v, c.un === "A" ? 1 : 2) + " " + c.un; }
    function pinta(mexe) {
      var S = C.seriesDoInversor(c, lista, acesa), k = c.strings.map(function (s) { return s.n; }).indexOf(acesa);
      NP.lista(lst.children).forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.s === acesa)); });
      NP.grafico(g, {x: c.x, un: c.un, nome: "Curva por string do dia", repouso: repouso, series: S, ticks: c.un === "A" && pico <= 10 ? [0, 5, 10] : NP.degraus(pico, 0), marca: marca, mexe: mexe,
        ler: function (i) {
          NP.por(le, h("time", {}, i < 0 ? "Sem leitura" : NP.hm(c.x[i])), acesa && NP.leitura(val(k < 0 || i < 0 ? null : c.strings[k].y[i]), "String " + acesa, k < 0 ? "var(--tinta)" : S[k].cor),
            NP.leitura(val(i < 0 ? null : C.mediaEm(c, i, acesa)), acesa ? "média" : "média das strings", "var(--np-neutra)"));
        }});
    }
    NP.por(onde, le, g, NP.sec("Strings", lista.length, "", (c.un === "A" ? "corrente " : "potência ") + (!eHoje ? "no pico" : det.semCom ? "na última leitura" : "agora")), lst);      // na página antes do gráfico
    pinta(mexe);
    if (mexe) NP.anima(lst, [{opacity: 0}, {opacity: 1}], 400, {delay: 200});
  }

  // ── o tracker ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
  function umTracker(t, x, u, id) {
    var d0 = dia(t), eHoje = d0 === NP.hoje(), rota = C.rotaCurvaTrk(u.sk, u.pid, d0), chave = "curvatrk-" + u.sk + ":" + u.pid + ":" + d0;
    var sub = h("p", {"class": "np-sub"}, u.mostra), os = h("div"), caixa = h("div"), ficha = h("div"), o = lerTrackers(u);
    t.explica([["", "O ângulo do tracker ao longo do dia contra o ângulo em que ele devia estar."], ["", "Onde a fonte não traz o ângulo previsto, a linha tracejada é a mediana dos demais trackers da usina."]]);
    t.titulo(NP.junto(C.nomeTrk(id))); querendo = chave;
    NP.por(t.corpo, sub, os, rota && NP.dias(t.r, 6), caixa, NP.vao(18), ficha);
    function agora(T) {
      var k = T && T.lista.filter(function (q) { return q.id === id; })[0];
      if (!k) { NP.por(ficha, NP.vazio("Este tracker não está na leitura de agora.")); return null; }
      NP.por(sub, u.mostra + ". ", k.nota ? NP.tom(k.nota, k.tom) : T.cedo ? "Sem sol agora" : "No alvo");
      NP.por(ficha, NP.ficha([["Agora", k.at == null ? "Sem comunicação" : grau(k.at), k.at == null ? "semcom" : ""], ["Alvo", k.alvo == null ? "" : grau(k.alvo)], ["Diferença", k.dif == null ? "" : grau(k.dif), k.alerta ? k.tom : ""]]));
      return k;
    }
    comLeitura(t, o, ficha, function (q) {
      if (q.pausa) { NP.por(ficha, NP.vazio(C.comPausa("Sem leitura dos trackers agora", q.pausa))); return; }
      var k = agora(trackersDe(q, {})), fechado = false;
      function doPe(k) { if (fechado || !k) return; fechado = true; daOs(t, x, u, os, {tipo: "trackers", equipamento: k.id, nome: C.nomeTrk(k.id), novo: C.osDoTracker(k, x.id)}); }
      if (k && k.estado === "parado") { comDesde(t, u, q, function (T) { doPe(agora(T)); }); NP.espera(4000).then(function () { doPe(k); }); } else doPe(k);      // a OS nasce dizendo desde quando
    });
    if (!rota) { NP.por(caixa, NP.vazio("A fonte desta usina não traz a curva do dia dos trackers.")); return; }
    if (eHoje && NP.minutoDeHoje() < 330) { NP.por(caixa, NP.vazio(cedo(d0))); return; }
    (function curva() {
      t.ler({chave: chave, validade: C.validadeDoDia(d0, NP.hoje(), NP.minutoDeHoje()), texto: "Lendo a curva", onde: caixa,
        pedir: function () {
          return NP.espera(eHoje ? 0 : 400).then(function () { return C.comFrase(leitor.curvaTrk(u.sk, u.pid, d0, function () { return querendo === chave; }), u.sk, "A curva de " + NP.dm(d0)); });
        },
        pintar: function (d, quieto) {
          var c = C.curvaDoTracker(d, id), le = h("div", {"class": "np-le"}), g = h("div", {"class": "np-graf"}), alto;
          if (!c || !c.x.length) {
            if (!(d.trackers || []).length) NP.esquecer(chave);
            lerPausa(u).then(function (p) {
              if (t.viva && querendo === chave) NP.por(caixa, NP.vazio(cedo(d0) || C.comPausa("Sem leitura deste tracker neste dia", p)), denovo(chave, function () { NP.por(caixa); curva(); }));
            });
            return;
          }
          alto = c.y.concat(c.alvo).some(function (v) { return Math.abs(v) > 60; });
          NP.por(caixa, le, g);
          NP.grafico(g, {x: c.x, un: "°", nome: "Ângulo do tracker no dia", ticks: alto ? [-90, -45, 0, 45, 90] : [-60, -30, 0, 30, 60], mexe: !quieto,
            series: [{y: c.alvo, cor: "var(--tinta-2)", larg: 1.75, traco: "6 4", frente: 0, ponto: true}, {y: c.y, cor: "var(--serie-ghi)", larg: 2.5, frente: 1, ponto: true}],
            ler: function (i) {
              NP.por(le, h("time", {}, i < 0 ? "Sem leitura" : NP.hm(c.x[i])), NP.leitura(grau(i < 0 ? null : c.y[i]), "ângulo", "var(--serie-ghi)"), c.temAlvo && NP.leitura(grau(i < 0 ? null : c.alvo[i]), c.nomeAlvo, "var(--tinta-2)", true));
            }});
        }});
    })();
  }

  // ── a OS do equipamento ───────────────────────────────────────────────────────────────────────────────────────────────────
  /* Antes de oferecer a OS nova, procura a que já existe: a que acabou de nascer aqui, a da ocorrência aberta do COS e as em aberto do ativo,
     da varredura do Fracttal que a plataforma já tem (nada aqui pergunta ao Fracttal). O botão só aparece depois das respostas, para não
     mudar debaixo do dedo. q: {tipo, equipamento, nome, novo: o que o Criar OS recebe, nomes: os inversores da parte, só no inversor}.
     A varredura só guarda, do inversor, a OS de recomposição de string: a de inspeção do inversor parado vem do /api/os-performance */
  function daOs(t, x, u, onde, q) {
    var igual = NP.norm(q.nome), corpo = {usina: u.nome, nome: x.nome, itens: [{tipo: q.tipo, fonte: u.sk, plant_id: String(u.pid), usina: u.nome, equipamento: q.equipamento}]};
    if (!NP.areaDe("os") && !NP.areaDe("ocorrencias")) return;
    conferindo(onde, q.nomes ? "conferir-inversor" : "conferir-tracker", x.id + ":" + q.nome, function () {
      return Promise.all([
        NP.abertasDaUsina ? NP.abertasDaUsina(x.id) : [],
        NP.areaDe("os") ? mandar("/api/sala/os/preparo", corpo).catch(function () { return null; }) : null,
        q.nomes && NP.areaDe("os") ? dePerformance(u) : null
      ]);
    }).then(function (v) {
      if (!t.viva) return;
      var fr = C.varredura(v[1], Date.now()), codigos = (((v[1] && v[1].itens) || [])[0] || {}).codes || [], nova = NP.osCriada && NP.osCriada(x.id, q.nome, codigos);
      var oc = (v[0] || []).filter(function (o) { return (o.equip_todos || []).some(function (e) { return NP.norm(e) === igual; }); })[0], aberta = C.osAberta(v[1], v[2], q, fr.velha);
      var os = oc && oc.os ? {os: oc.os, status: oc.os_status} : aberta || nova;
      q.novo.codes = codigos;                                             // é por ele que a ficha acha o ativo: o tracker tem outro nome no Fracttal
      NP.por(onde, oc ? [NP.vao(10), NP.linhas([NP.linha({ir: {a: "ocorrencias", u: x.id, det: oc.registro}, nome: oc.quando || "Ocorrência aberta", det: oc.os ? "OS " + oc.os + (oc.os_status ? ", " + oc.os_status : "") : "Ocorrência do COS, sem OS"})])] : linhaDaOs(os));
      if (os) { if (NP.abreOs()) t.rodape("Abrir a OS " + os.os, function () { NP.abrirOs(os.os, os.status); }); return; }
      if (oc || !NP.areaDe("os")) return;
      NP.por(onde, semOs(aberta === undefined || !v[0], fr.hora, "deste equipamento"));
      t.rodape("Criar OS do " + NP.junto(q.nome), function () { NP.criarOs(q.novo); });
    });
  }
  /* a mesma procura para a estação, com o botão dentro da ficha: ela é uma aba, e o rodapé é da barra */
  function aDaEstacao(t, x, u, onde, novo) {
    if (!NP.areaDe("os")) return;
    conferindo(onde, "conferir-estacao", u.nome, function () { return mandar("/api/etm/os", {usinas: [u.nome]}).catch(function () { return null; }); }).then(function (d) {
      if (!t.viva) return;
      var aberta = C.osDaEstacaoAberta(d, u.nome), os = aberta || (NP.osCriada && NP.osCriada(x.id, novo.ativo, []));
      NP.por(onde, os ? linhaDaOs(os) : semOs(aberta === undefined, "", "da estação"), NP.vao(16),
        os ? NP.abreOs() && NP.botao("Abrir a OS " + os.os, "contorno", function () { NP.abrirOs(os.os, os.status); }) : NP.botao("Criar OS da estação", "contorno", function () { NP.criarOs(novo); }), NP.vao(16));
      NP.devolver();
    });
  }
  /* a procura com a barra: a lista das OS de performance já levou 29 s no servidor. A resposta vale 1 min */
  function conferindo(onde, tipo, qual, pedir) {
    var chave = tipo + ":" + qual, barra = NP.lido(chave, MIN) ? null : NP.barra(chave, "Conferindo se já existe OS");
    if (barra) NP.por(onde, NP.vao(10), barra);
    return NP.ler(chave, MIN, pedir).then(function (v) { if (barra) barra.fim(); return v; });
  }
  function mandar(rota, corpo) { return NP.perf(rota, {method: "POST", prazo: 20000, headers: {Accept: "application/json", "Content-Type": "application/json"}, body: JSON.stringify(corpo)}); }
  /* as OS em andamento da usina com a etiqueta de performance; null = não veio, e isso vale 2 min: senão cada inversor esperaria de novo */
  function dePerformance(u) {
    var chave = "osperf:" + u.nome, antes = NP.lido(chave);
    if (antes && antes.falhou && Date.now() - antes.falhou > 2 * MIN) NP.esquecer(chave);
    return NP.ler(chave, 5 * MIN, function () { return NP.perf("/api/os-performance?usina=" + encodeURIComponent(u.nome), {prazo: 45000}).catch(function () { return {falhou: Date.now()}; }); })
      .then(function (p) { return p.falhou ? null : p; });
  }
  function linhaDaOs(os) { return os && [NP.vao(10), NP.linhas([NP.linha({nome: "OS " + os.os + (os.status ? ", " + os.status : ""), det: os.descricao})])]; }
  function semOs(naoSei, hora, de) {
    return naoSei ? [NP.vao(10), NP.aviso("Não foi possível conferir se já existe OS " + de + ".")] : hora && h("p", {"class": "np-lido"}, "Nenhuma OS em aberto no Fracttal até " + hora + ".");
  }
})(window.NP);
