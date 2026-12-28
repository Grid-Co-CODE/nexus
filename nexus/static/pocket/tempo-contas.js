/* As contas da usina aberta no Tempo real do Nexus Pocket (27/12/2026): a situação de cada inversor e de cada tracker, a curva do dia,
   a estação e os pedidos à plataforma. É a Sala de controle no celular (PerformancePainel, templates/sala_controle.html): a cor, a
   régua e a frase são as de lá, para as duas telas dizerem a mesma coisa. Mudou lá, muda aqui.
   Não toca na página: tests/test_pocket_tempo_27_12.py a roda no Node. `p` é um item de NP.tempoDa(id).plantas ({f, pid, u}); `sk`, a
   fonte dele nas rotas da plataforma (o SK). */
(function () {
  "use strict";
  // ── as fontes e os endereços ──────────────────────────────────────────────────────────────────────────────────────────────
  /* a fonte na lista da Sala (`fonte_id`, o `f` da planta) e a chave dela nas rotas, o `sk` */
  var SK = {"thopen-pv": "pv", "thopen-db": "pg", cgc: "pv", athon: "sunop", axis: "axis", renogrid: "solaredge", "2c": "owen", semp: "semp", alveslima: "alveslima",
    "2capi": "2capi", greenyellow: "greenyellow", salenergia: "salenergia", apolo: "apolo"};
  var DETALHE = {pv: "/api/plant/", semp: "/api/plant/", alveslima: "/api/plant/", "2capi": "/api/plant/", pg: "/api/pg/plant/", sunop: "/api/sunop/plant/", axis: "/api/axis/plant/",
    solaredge: "/api/solaredge/plant/", owen: "/api/owen/strings/plant/", greenyellow: "/api/greenyellow/plant/", salenergia: "/api/salenergia/plant/", apolo: "/api/apolo/plant/"};
  /* pid: o id da usina NA FONTE; dia: "AAAA-MM-DD"; null = a fonte não tem */
  function daApiPv(sk, pid) { return ["pv", "semp", "alveslima", "2capi"].indexOf(sk) >= 0 || (sk === "owen" && /^\d+$/.test(String(pid))); }
  function umPorVez(sk) { return ["sunop", "axis", "greenyellow", "salenergia", "apolo"].indexOf(sk) >= 0; }
  /* sem alveslima, salenergia e solaredge, que não têm rota; e sem axis, que tem mas responde 503 (sem credencial da SunOp) */
  var Q = encodeURIComponent, TRK = {pv: "pv", semp: "pv", "2capi": "2capi", owen: "owen", pg: "pg", sunop: "sunop", greenyellow: "greenyellow", apolo: "apolo"};
  /* os endereços da leitura, na ordem: o 2º só vai se o 1º responder `sem_tabela`. `agora` = o botão Atualizar */
  function pedidosDoDetalhe(p, agora) {
    var sk = SK[p.f], base = DETALHE[sk], id = encodeURIComponent(p.pid);
    if (!base || !p.pid) return [];
    if (!daApiPv(sk, p.pid)) return [base + id];
    return agora ? [base + id + "?force=1"] : ["/api/plant/" + id + "?tabela=1&so_tabela=1", base + id];
  }
  function rotaCurva(sk, pid, inv, dia) {
    if (daApiPv(sk, pid)) return "/api/spv/usina/" + Q(pid) + "?full=1&data=" + Q(dia.slice(8, 10) + "/" + dia.slice(5, 7) + "/" + dia.slice(0, 4));
    if (sk === "pg") return "/api/pg/curva/" + Q(pid) + "?data=" + dia;
    return sk === "owen" ? null : "/api/" + sk + "/curva/" + Q(pid) + "?inv=" + Q(inv) + "&data=" + dia;
  }
  /* a API PV e o banco mandam a usina inteira: uma leitura serve a todos os inversores do dia */
  function chaveCurva(sk, pid, inv, dia) { return "curva-" + sk + ":" + pid + ":" + (daApiPv(sk, pid) || sk === "pg" ? "*" : inv) + ":" + dia; }
  /* quanto vale a curva guardada, em ms. A de ontem só se foi lida hoje: a que se leu ontem parou no meio do dia */
  function validadeDoDia(dia, hoje, minuto) { return (dia === hoje ? 5 : Math.min(1440, minuto)) * 60000; }
  function rotaTrackers(sk, pid) { return TRK[sk] ? "/api/" + TRK[sk] + "/trackers/" + Q(pid) : null; }
  function rotaCurvaTrk(sk, pid, dia) { return TRK[sk] ? rotaTrackers(sk, pid) + "/chart?ini=" + dia + "&fim=" + dia : null; }
  function rotaParou(sk, pid, ids) { return "/api/trackers/parado-desde?fonte=" + Q(sk) + "&plant_id=" + Q(pid) + "&trackers=" + Q(ids.slice(0, 300).join(",")); }
  function rotaEtm(sk) { return sk === "solaredge" || sk === "salenergia" ? null : sk === "pv" ? "/api/etm/analise" : "/api/" + sk + "/etm/analise"; }
  /* outro dia da estação: só estas quatro fontes guardam. Hoje sai do `spark` da análise, sem pedido */
  function rotaEtmDia(sk, pid, dia, est) {
    if (sk === "pg") return "/api/pg/etm/chart?plant_id=" + Q(pid) + "&date=" + dia;
    if (sk === "sunop") return "/api/sunop/etm/chart?plant=" + Q(pid) + "&date=" + dia + (est ? "&estacao=" + Q(est) : "");
    return sk === "greenyellow" || sk === "apolo" ? "/api/" + sk + "/etm/chart?plant=" + Q(pid) + "&date=" + dia : null;
  }
  function rotaPotencia(sk, pid, dia) {
    var f = sk === "owen" ? (daApiPv(sk, pid) ? "2capi" : null) : sk === "axis" || sk === "salenergia" ? null : sk;
    return f && "/api/relatorio/potencia-ativa?fonte=" + f + "&usina=" + Q(pid) + "&ini=" + dia + "&fim=" + dia;
  }
  /* o que a fonte não traz e o supervisório pode ter: trackers e estação de AGORA (sem curva). Em toda fonte */
  function rotaScada(sk, pid, nome) { return "/api/sala/scada?usina=" + Q(nome) + "&fonte=" + Q(sk) + "&id=" + Q(pid); }
  // ── a hora e o eixo da curva: todo x sai em minutos do dia ────────────────────────────────────────────────────────────────
  var DE = 330, ATE = 1125;                                              // 05:30 a 18:45, a janela do NP.grafico
  /* 1. A hora é o primeiro HH:MM do TEXTO, em todas as fontes. Nunca new Date(): o "Z" do banco, da 2C e do scadaGridco é falso */
  function minuto(s) { var m = /(\d{1,2}):(\d{2})/.exec(String(s == null ? "" : s)); return m ? +m[1] * 60 + +m[2] : null; }
  function numero(v) { return v == null || v === "" || !isFinite(v) ? null : +v; }
  function hora(m) { return ("0" + Math.floor(m / 60)).slice(-2) + ":" + ("0" + Math.round(m % 60)).slice(-2); }
  /* 2. {x: [hora], y: [valor ou null]} vira [[minuto, valor ou null]], em ordem e dentro da janela.
     `teto`: na corrente, 32.76 (o canal sem leitura manda 32,77 A, e a curva não vem filtrada) */
  function pontos(c, teto) {
    var x = (c && c.x) || [], y = (c && c.y) || [], o = [];
    x.forEach(function (h, i) {
      var m = typeof h === "number" ? h : minuto(h), v = numero(y[i]);
      if (m != null && m >= DE && m <= ATE) o.push([m, v != null && teto && v >= teto ? null : v]);
    });
    return o.sort(function (a, b) { return a[0] - b[0]; });
  }
  /* 3. O passo da leitura: 5, 10 ou 15 min (a mediana das distâncias, para cima: passo menor que a distância repete valor). teto: 30 na estação */
  function passoDe(listas, teto) {
    var maior = 5;
    listas.forEach(function (p) {
      var d = [], i;
      for (i = 1; i < p.length; i++) if (p[i][0] > p[i - 1][0]) d.push(p[i][0] - p[i - 1][0]);
      if (d.length < 2) return;
      d.sort(function (a, b) { return a - b; });
      maior = Math.max(maior, Math.min(teto || 15, Math.ceil(d[d.length >> 1] / 5) * 5));
    });
    return maior;
  }
  /* 4. O eixo comum: do primeiro ao último ponto com valor, de passo em passo; a última leitura entra na hora dela */
  function eixoDe(listas, passo) {
    var ini = Infinity, fim = -Infinity, x = [], m;
    listas.forEach(function (p) { p.forEach(function (q) { if (q[1] != null) { ini = Math.min(ini, q[0]); fim = Math.max(fim, q[0]); } }); });
    if (fim < ini) return x;
    for (m = Math.ceil(ini / passo) * passo; m < fim; m += passo) x.push(m);
    x.push(fim);
    return x;
  }
  /* 5. A série no eixo comum: o ponto mais perto, a até um passo de distância; sem ponto, ou ponto nulo, null (a linha corta) */
  function noEixo(p, x, passo) {
    var i = 0;
    return x.map(function (m) {
      while (i + 1 < p.length && Math.abs(p[i + 1][0] - m) <= Math.abs(p[i][0] - m)) i++;
      return p.length && Math.abs(p[i][0] - m) <= passo ? p[i][1] : null;
    });
  }
  function maior(y) { return y.reduce(function (a, v) { return v != null && (a == null || v > a) ? v : a; }, null); }
  function vezes(y, k) { return k === 1 ? y : y.map(function (v) { return v == null ? null : v * k; }); }
  // ── os inversores da usina, agora ─────────────────────────────────────────────────────────────────────────────────────────
  var TETO_A = 32.76;                                                // o canal que não mede manda 32,77 A
  function natural(a, b) { return String(a).localeCompare(String(b), "pt-BR", {numeric: true}); }
  /* "ST 01" e "1" viram "1"; "41.1" fica "41.1": é por este rótulo que a string da curva encontra a do detalhe da usina */
  function rotulo(n) { return String(n).replace(/^\D+/, "").replace(/^0+(?=\d)/, "") || String(n); }
  /* a plataforma não julga ninguém fora das 7h às 18h de Brasília; ao entardecer, quem diz é a lista. min = NP.minutoDeHoje() */
  function ehNoite(st, min) { return st === "sem_sol" || min < 420 || min >= 1080; }
  /* um inversor da resposta, na forma que a tela usa: a mesma em todas as fontes, com a potência e o estado da string que faltavam em cada uma */
  function normalizarInversor(i, noite) {
    var emW = false, soma = 0, muda = !!i.falha_comunicacao, kw = numero(i.active_power), t = numero(i.temp), s;
    s = (i.strings || []).map(function (x) {
      var e = x.status || (x.trancada ? "trancada" : x.ativa === false ? "sem_corrente" : "ativa"), a = numero(x.corrente);
      if (x.unidade === "W") { emW = true; a = a == null || muda ? null : a / 1000; soma += a || 0; }        // SolarEdge: a potência vem no campo `corrente`
      else if (a >= TETO_A || !i.ultima_leitura) a = null;                                                   // canal que não mede; na SunOp, o 0 A de quem não foi lido
      // a SolarEdge não manda `status`, e o scadaGridco deixa "inativa" na string do inversor parado: ficam como nas outras
      if (e !== "trancada" && (i.fora_da_conta || (i.desligado && !x.status))) e = "desligado";
      if (noite && e !== "trancada" && e !== "sem_leitura") e = "inativa";
      return {id: String(x.id), n: rotulo(x.id), a: a, e: e};
    }).sort(function (a, b) { return natural(a.n, b.n); });          // a API PV manda Ipv1, Ipv10, Ipv11, Ipv2...
    if (kw == null) kw = numero(i.pot_kw);                           // GreenYellow, Apolo, Sal Energia e a Axis do SCADA
    if (kw == null && emW && !muda) kw = soma;                       // SolarEdge: a mesma soma do servidor
    return {id: String(i.id), nome: String(i.nome), kw: kw, kwh: numero(i.eday), temp: t != null && t > 0 && t <= 100 ? t : null,
      ativas: numero(i.strings_ativas), esperadas: numero(i.str_esp), diferenca: numero(i.diferenca), desligado: !!i.desligado, foraDaConta: !!i.fora_da_conta,
      semCom: muda, semVisao: !!i.sem_visao, poucaLuz: !!i.rampa, lido: i.ultima_leitura ? String(i.ultima_leitura).replace("T", " ") : "", un: emW ? "kW" : "A", s: s};
  }
  function deBrasilia(ms) { return new Date(ms - 10800000).toISOString(); }
  /* a SunOp entrega a cópia que tem e só então a renova por trás; o `cache_ts` é a hora dela, sem o dia: a cópia de ontem, pedida na mesma
     hora, passaria por nova. Quem falava quando ela foi tirada tinha leitura de até 30 min, e a leitura traz o dia. Segundos, ou null = não
     é a rota dela */
  function idadeDaCopia(d, agoraMs) {
    var m = d.fonte_strings ? minuto(d.cache_ts) : null, agora = minuto(deBrasilia(agoraMs)), viva;
    if (m == null) return null;
    viva = (d.inversores || []).reduce(function (x, i) { var t = i.falha_comunicacao ? "" : String(i.ultima_leitura || ""); return t > x ? t : x; }, "");
    return Math.max((m > agora + 1 ? agora + 1440 - m : Math.max(0, agora - m)) * 60,                        // depois de agora, só pode ser a de ontem
      viva ? (agoraMs - Date.parse(viva.slice(0, 16).replace(" ", "T") + ":00-03:00")) / 1000 - 1800 : 0);
  }
  /* a resposta da rota → {inv, hora: "HH:MM" ("" = a fonte não diz), dia: "DD/MM" se não for de hoje, min: idade em minutos (null = não diz), aviso} */
  function normalizarUsina(d, noite, agoraMs) {
    var copia = idadeDaCopia(d, agoraMs), idade = d.da_tabela ? d.idade_s : copia != null ? copia : d.snapshot_idade_s, inv, ult, hora;
    inv = (d.inversores || []).map(function (i) { return normalizarInversor(i, noite); }).sort(function (a, b) { return natural(a.nome, b.nome); });
    // o banco da Thopen manda `falha_comunicacao: false` sempre e guarda leitura de até 30 dias: aqui vale a régua dos 30 min das outras fontes
    if (d.snapshot_idade_s != null) inv.forEach(function (i) { if (i.lido && agoraMs - d.snapshot_idade_s * 1000 - Date.parse(i.lido.slice(0, 16).replace(" ", "T") + ":00-03:00") > 1800000) i.semCom = true; });
    // e a cópia da SunOp com mais de 30 min, que não se renovou, não diz nada de agora: ninguém aparece gerando por ela
    if (copia > 1800) inv.forEach(function (i) { i.semCom = i.velha = true; });
    ult = inv.reduce(function (m, i) { return i.lido > m ? i.lido : m; }, "");
    if (!/^\d{4}-\d\d-\d\d/.test(ult) || ult.slice(0, 10) === deBrasilia(agoraMs).slice(0, 10)) hora = String(d.lido_em || d.cache_ts || "").slice(0, 5);      // a leitura mais nova é de outro dia: vale a hora e o dia dela
    return {inv: inv, hora: hora || ult.slice(11, 16), dia: !hora && ult && ult.slice(0, 10) !== deBrasilia(agoraMs).slice(0, 10) ? ult.slice(8, 10) + "/" + ult.slice(5, 7) : "",
      min: typeof idade === "number" ? Math.round(idade / 60) : null, aviso: d.retido || d.snapshot_velho ? "A fonte não atualizou agora. Esta é a última leitura que chegou." : ""};
  }
  /* o que vai no NP.leituraDas, que já escreve "Leitura das ": "10:42", "10:07, há 35 min", "06:10, há 4 h", "15:00 de 24/12" ou "" */
  function horaDaLeitura(r) {
    return r.hora + (r.dia ? " de " + r.dia : r.hora && r.min > 15 ? ", há " + (r.min < 120 ? r.min + " min" : Math.round(r.min / 60) + " h") : "");
  }
  function quais(L, fim) {
    var n = L.map(function (s) { return s.n; });
    return (n.length === 1 ? "String " + n[0] : n.length > 4 ? n.length + " strings" : "Strings " + n.slice(0, -1).join(", ") + " e " + n[n.length - 1]) + " " + fim;
  }
  /* a situação do inversor. u = {noite, st: o da lista, gera: algum inversor dela gera, com leitura nova}
     → {tom: "critico"|"severo"|"semcom"|"", grupo: "alerta"|"gerando"|"parado", peso: a ordem em Com alerta, nota} */
  function situacao(i, u) {
    function r(tom, grupo, peso, nota) { return {tom: tom, grupo: grupo, peso: peso, nota: nota}; }
    var anda = i.kw > 0 ? "gerando" : "parado", falta = i.diferenca != null && !i.foraDaConta && !i.desligado ? Math.max(0, -i.diferenca) : 0, nota;
    var zero = i.s.filter(function (s) { return s.e === "sem_corrente"; }), baixa = i.s.filter(function (s) { return s.e === "baixa_perf"; });
    // à noite ninguém é julgado, e a usina que calou de dia segue sem comunicação. Às 18h de Brasília há usina com sol: quem gera fica em Gerando
    if (u.noite && u.st === "sem_comm" && (i.semCom || (!i.lido && i.un === "A"))) return r("semcom", "alerta", 4, "Sem comunicação");
    if (u.noite) return i.kw >= 2 && !i.semCom ? r("", "gerando", 9, "") : r("", "parado", 9, "Sem sol agora");
    if (i.desligado && i.foraDaConta) return r("critico", "alerta", 0, "Desligado");
    if (i.desligado && !i.lido && i.un === "A") return u.gera ? r("critico", "alerta", 0, "Desligado, sem leitura hoje") : r("semcom", "alerta", 4, "Sem leitura hoje");
    if (i.semCom) return r("semcom", "alerta", 4, i.velha ? "Sem leitura nova" : "Sem comunicação");
    // antes da falta: com 0 ativas todas estão "inativa", e a diferença (−esperadas) não quer dizer strings fora. Sem a potência na fonte o servidor
    // não prova que ele está desligado (`fora_da_conta` fica false): quem decide é a cor que a lista já deu à usina, com os outros gerando
    if (i.desligado || i.ativas === 0) return u.st === "sem_producao" || (u.gera && (u.st === "critico" || u.st === "atencao")) ?
      r("critico", "alerta", 0, i.desligado && u.gera ? "Desligado" : "Sem geração agora") : r("", "parado", 8, "Sem geração agora");
    if (i.semVisao && !i.s.length) return r("", anda, 7, "Sem corrente por string na fonte");
    if (i.ativas == null && i.s.length) return r("", anda, 7, i.poucaLuz ? "Pouca luz agora" : u.st === "sem_comm" ? "Sem leitura nova da fonte" : "Strings sem contagem agora");
    nota = baixa.length ? quais(baixa, "com corrente baixa") : "";
    if (!falta) return baixa.length ? r("severo", "alerta", 2, nota) : r("", "gerando", 9, "");
    return r("critico", "alerta", 1, (zero.length === falta ? quais(zero, "sem corrente") : falta + (falta > 1 ? " strings fora" : " string fora")) + (nota ? "; " + nota.charAt(0).toLowerCase() + nota.slice(1) : ""));
  }
  /* a usina, ou uma parte dela: cada inversor ganha `sit`, os três grupos saem na ordem da tela, e `cheia` é a altura cheia das barras. u = {noite, st} */
  function avaliar(inv, u) {
    var R = {alerta: [], gerando: [], parado: [], noite: !!u.noite && (inv.length > 0 || u.st !== "sem_comm"), cheia: inv.some(function (i) { return i.un === "kW"; }) ? 0.1 : 1};
    var c = {noite: u.noite, st: u.st, gera: inv.some(function (i) { return !i.semCom && (i.kw >= 2 || i.ativas > 0); })};
    inv.forEach(function (i) { i.sit = situacao(i, c); R[i.sit.grupo].push(i); i.s.forEach(function (s) { if (s.e !== "trancada" && s.a > R.cheia) R.cheia = s.a; }); });
    R.alerta.sort(function (a, b) { return a.sit.peso - b.sit.peso || natural(a.nome, b.nome); });
    return R;
  }
  /* a resposta da rota pronta para a tela. A situação vem da lista das usinas, que pode ter 10 min: ao amanhecer ela ainda diz "sem sol", e o
     inversor que já gera prova que é dia. {U: a leitura, R: os grupos, noite} */
  function lerUsina(d, st, min, agoraMs) {
    var n = ehNoite(st, min), U = normalizarUsina(d, n, agoraMs);
    if (n && min >= 420 && min < 1080 && U.inv.some(function (i) { return !i.semCom && i.kw >= 2; })) { n = false; U = normalizarUsina(d, false, agoraMs); }
    return {U: U, R: avaliar(U.inv, {noite: n, st: st}), noite: n};
  }
  /* o texto e o tom da aba Inversores (o tom serve também à seção Com alerta). Rs = o avaliar de cada parte (uma só, quase sempre) */
  function abaInversores(Rs) {
    function soma(f) { return Rs.reduce(function (t, R) { return t + f(R); }, 0); }
    function com(tom) { return soma(function (R) { return R.alerta.filter(function (i) { return i.sit.tom === tom; }).length; }); }
    var alerta = soma(function (R) { return R.alerta.length; }), gerando = soma(function (R) { return R.gerando.length; }), total = alerta + gerando + soma(function (R) { return R.parado.length; });
    if (com("semcom") === total && (total || !Rs.every(function (R) { return R.noite; }))) return {texto: "Sem leitura", tom: "semcom"};
    if (alerta) return {texto: alerta + " com alerta", tom: com("critico") ? "critico" : com("severo") ? "severo" : "semcom"};
    return {texto: gerando ? gerando + " gerando" : Rs.every(function (R) { return R.noite; }) ? "Sem sol agora" : "Sem geração agora", tom: ""};
  }
  /* a lista tem alerta que os inversores não mostram (o padrão de cada inversor, o logger do COS) ou os dá por normais e eles estão calados: a
     tela repete a frase da lista. A: a saída do abaInversores; x: a linha da lista. Parada, sem comunicação e desligada já têm o aviso delas */
  function difereDaLista(A, x) { return !!x.texto && (A.texto === "Sem leitura" ? !/^(sem_comm|sem_producao|desligada)$/.test(x.st) : !A.tom && /^(critico|atencao)$/.test(x.st)); }
  /* a classe da barra em .np-barras: "" | "baixa" | "zero" | "livre" (sem leitura). O inversor parado tem todas em "zero"; a trancada não vira barra */
  function classeDaString(s, sit) { return sit.peso === 0 || (sit.tom === "critico" && s.e === "sem_corrente") ? "zero" : s.a == null ? "livre" : sit.tom !== "semcom" && s.e === "baixa_perf" ? "baixa" : ""; }
  /* o inversor de uma linha do /api/os-performance (a OS atribuída já traz `inv`). nomes = {"Inversor 1.3": 1} */
  function inversorDaOs(o, nomes) {
    var m = /\[(Inversor \d+\.\d+)/.exec(o.nota || ""), a = /^\s*inversor\s*(\d+\.\d+)(?![\d.])/i.exec(o.sub || ""), n = o.inv || (m ? m[1] : a ? "Inversor " + a[1] : "");
    return nomes[n] ? n : null;                                      // a nota que cita um inversor de fora é de outra usina do mesmo grupo no Fracttal
  }
  /* a OS em aberto do equipamento: {os, status, descricao}; null = nenhuma; undefined = não deu para conferir ("não sei" não é "nenhuma").
     prep: a resposta do /api/sala/os/preparo (a varredura do Fracttal; no inversor, só recomposição de string); perf: a do /api/os-performance
     (as em andamento com a etiqueta de performance, de qualquer tipo), que só o inversor pede: sem `codigo`, o nome da usina não liga ao
     Fracttal, e a lista vazia não é "nenhuma". O pedido que falhou chega como null.
     q: {nome, novo: a saída do osDoInversor, nomes: {"Inversor 1.3": 1}, só no inversor}. varreduraVelha: a do Fracttal parou, e o "nenhuma" dela
     não vale mais; a OS que ela achou, sim */
  function osAberta(prep, perf, q, varreduraVelha) {
    var L = (((prep && prep.itens) || [])[0] || {}).os, a = (L || []).filter(function (o) { return !/^(conclu|cancel)/i.test(o.status || ""); })[0], s;
    if (a) {
      s = (a.strings || []).map(function (n) { return {n: n}; });    // na de string não vem `descricao`, só os números citados nela
      return {os: String(a.os), status: a.status || "", descricao: a.descricao || (q.nomes ? "Recomposição de string" + (s.length ? ", " + quais(s, "").trim().toLowerCase() : "") : "")};
    }
    a = q.nomes && ((perf && perf.os) || []).filter(function (o) { return inversorDaOs(o, q.nomes) === q.nome; })[0];
    if (a) return {os: String(a.os), status: a.status || "", descricao: a.nota || ""};
    return varreduraVelha ? undefined : q.nomes ? (perf && perf.codigo && (L || q.novo.atividade !== "string") ? null : undefined) : L ? null : undefined;
  }
  /* a hora da última varredura do Fracttal ("AAAA-MM-DD HH:MM", na hora de Brasília): {hora, velha}. Ela sai de 30 em 30 min; com mais de 90, parou */
  function varredura(prep, agoraMs) {
    var v = String((prep && prep.varrido_em) || ""), ok = /^\d{4}-\d\d-\d\d \d\d:\d\d/.test(v);
    return {hora: ok ? v.slice(11, 16) : "", velha: ok && agoraMs - Date.parse(v.slice(0, 16).replace(" ", "T") + ":00-03:00") > 5400000};
  }
  /* a OS em aberto da estação: a resposta do /api/etm/os, do mesmo índice pronto. {os, status, descricao}; null = nenhuma; undefined = não deu para conferir */
  function osDaEstacaoAberta(d, usina) {
    var q = d && d.ok && (d.por_usina || {})[usina], o = q && q.cadastrada && q.os.slice().sort(function (a, b) { return String(b.criada || "").localeCompare(String(a.criada || "")); })[0];
    return !q || !q.cadastrada ? undefined : o ? {os: String(o.folio), status: o.status || "", descricao: o.desc || ""} : null;
  }
  /* o que o Criar OS recebe pronto: a frase das strings é a da Sala; a do inversor parado é nova */
  function osDoInversor(i, usinaId) {
    function lista(e) { return i.s.filter(function (s) { return s.e === e; }); }
    function frase(L, fim, valor) {
      var n = L.map(function (s) { return s.n + (valor && s.a != null ? " (" + s.a.toFixed(2).replace(".", ",") + " " + i.un + ")" : ""); });
      return (n.length === 1 ? "String " + n[0] : "Strings " + n.slice(0, -1).join(", ") + " e " + n[n.length - 1]) + " " + fim + ", verificar e normalizar";
    }
    var zero = lista("sem_corrente"), baixa = lista("baixa_perf"), das = i.sit.peso === 1 || i.sit.peso === 2;      // 1: strings fora, 2: corrente baixa
    return {u: usinaId, ativo: i.nome, atividade: das ? "string" : "inspecao",
      obs: das ? (zero.length ? frase(zero, "com corrente nula") : baixa.length ? frase(baixa, "com corrente baixa", true) : "") : i.sit.tom === "critico" ? "Inversor sem gerar, verificar e normalizar" : ""};
  }
  function nomeTrk(id) { return /^(tracker|trk)/i.test(id) ? String(id).replace(/^tracker[-_ ]*/i, "Tracker ") : "Tracker " + id; }
  /* a data do incidente é a hora em que o tracker parou (Levi, 25/09/2026) */
  function osDoTracker(k, usinaId) {
    var d = k.desde || "", parou = d ? "Parado desde " + d.slice(8, 10) + "/" + d.slice(5, 7) + " às " + d.slice(11, 16) : "Tracker parado";
    return {u: usinaId, ativo: nomeTrk(k.id), atividade: "tracker", evento: d, obs: k.estado === "parado" ? parou + ", verificar e normalizar" : k.alerta && k.nota ? k.nota + ", verificar e normalizar" : ""};
  }
  /* L: os sinais da estação (sinaisDaEtm); a frase é a da Sala */
  function osDaEstacao(L, usinaId) {
    var s = L.filter(function (q) { return q.tipo === "crit" || q.tipo === "warn"; }).map(function (q) { return q.curto + (q.info ? " (" + q.info + ")" : ""); });
    return {u: usinaId, ativo: "Estação Meteorológica", atividade: "etm", obs: s.length ? "Estação meteorológica com anomalia (" + s.join("; ") + "), verificar" : ""};
  }
  // ── a curva do inversor ───────────────────────────────────────────────────────────────────────────────────────────────────
  /* o que a curva de hoje precisa do inversor (normalizado): o estado e a corrente de agora de cada string. parado: não gera agora (noite,
     desligado, sem comunicação), e aí nenhuma string é defeito. caiu: parou de dia, com comunicação: é o que ganha a marca "Parou HH:MM" */
  function agoraDasStrings(i, noite) {
    var morto = i.desligado || i.ativas === 0, o = {estados: {}, trancadas: {}, correntes: {}, parado: !!noite || i.semCom || morto, semCom: !!i.semCom, caiu: !noite && !i.semCom && morto};
    i.s.forEach(function (s) {
      if (s.e === "trancada") { o.trancadas[s.n] = true; return; }
      o.estados[s.n] = o.parado || s.e === "desligado" ? "inativa" : s.e; o.correntes[s.n] = s.e === "sem_leitura" ? null : s.a;
    });
    return o;
  }
  /* d: a resposta da rota de curva. inv: {id, nome} do detalhe da usina. trancadas: {"7": true}, do detalhe (fora da curva).
     null = a resposta não traz este inversor. strings vazio = trouxe o inversor, sem leitura no dia */
  function curvaDoInversor(d, inv, trancadas) {
    var l = (d && d.inversores) || [], i, w, info = {}, nomes, listas, passo, x, k;
    function acha(f) { return l.filter(f)[0]; }
    i = acha(function (q) { return String(q.id) === String(inv.id); }) || acha(function (q) { return q.nome === inv.nome; });      // nunca "o único da lista": na API PV pode ser outro
    if (!i) return null;
    w = /^(potencia|W)$/.test(i.unidade || d.unidade || "A");            // "corrente", "misto", "A" e ausente: ampères
    k = w ? 0.001 : 1;
    (i.strings || []).forEach(function (s) { info[s.nome] = s; });
    nomes = Object.keys(i.curva || {}).filter(function (n) { return !(trancadas || {})[rotulo(n)]; }).sort(natural);
    listas = nomes.map(function (n) { return pontos(i.curva[n], w ? 0 : 32.76); });
    passo = passoDe(listas); x = eixoDe(listas, passo);
    return {un: w ? "kW" : "A", x: x, strings: !x.length ? [] : nomes.map(function (n, j) {
      var y = vezes(noEixo(listas[j], x, passo), k), s = info[n] || {};
      return {n: rotulo(n), y: y, pico: maior(y), agora: y[y.length - 1], ativa: s.ativa !== false};
    })};
  }
  function picoDe(c) { return maior(c.strings.map(function (s) { return s.pico; })) || 0; }
  /* a lista "Strings" do dia: [{n, valor, estado}]. Hoje: a corrente e o estado de agora, do detalhe (que traz também a string que a
     curva não trouxe). Dia passado, noite e inversor parado: o que a curva daquele dia mostra, e só "sem_corrente", na string que
     ficou em zero enquanto o inversor gerou. c: a saída do curvaDoInversor, ou null; det: a do agoraDasStrings, ou null */
  function stringsDoDia(c, det, hoje) {
    var por = {}, gerou = !!c && picoDe(c) > (c.un === "A" ? 0.5 : 0.1);
    ((c && c.strings) || []).forEach(function (s) {
      var morta = gerou && (!s.ativa || (c.un === "A" && s.pico != null && s.pico <= 0.1));
      por[s.n] = {n: s.n, valor: hoje ? s.agora : s.pico, estado: morta ? "sem_corrente" : ""};
    });
    if (hoje && det) Object.keys(det.estados).forEach(function (n) {
      var q = por[n] || {}, e = det.estados[n], v = det.correntes[n];
      por[n] = {n: n, valor: v == null && q.n && e !== "sem_leitura" ? q.valor : v, estado: e === "inativa" ? q.estado || "" : e};
    });
    return Object.keys(por).sort(natural).map(function (n) { return por[n]; });
  }
  function ruim(s) { return s.estado === "sem_corrente" || s.estado === "baixa_perf"; }
  /* as linhas do NP.grafico. lista: a do stringsDoDia; acesa: o número da string tocada, ou "" */
  function seriesDoInversor(c, lista, acesa) {
    var por = {};
    lista.forEach(function (s) { por[s.n] = s; });
    return c.strings.map(function (s) {
      var q = por[s.n] || {}, mal = ruim(q), sel = s.n === acesa;
      return {y: s.y, cor: mal ? (q.estado === "sem_corrente" ? "var(--critico-cheio)" : "var(--severo-cheio)") : sel ? "var(--tinta)" : "var(--np-neutra)",
        larg: sel ? 3 : mal ? 2.25 : 1.1, opaco: sel || mal ? 1 : acesa ? 0.42 : 0.7, frente: sel ? 2 : mal ? 1 : 0, ponto: sel};
    });
  }
  /* a média das outras strings naquele ponto (com uma acesa, ela não entra) */
  function mediaEm(c, i, acesa) {
    var v = c.strings.filter(function (s) { return s.n !== acesa && s.y[i] != null; }).map(function (s) { return s.y[i]; });
    return v.length ? v.reduce(function (a, b) { return a + b; }, 0) / v.length : null;
  }
  /* a marca "Parou HH:MM", só hoje e só no inversor que caiu (de dia, com comunicação): a 1ª leitura, dali até o fim, em que as strings
     somadas não passam de 10% da maior soma do dia (o zero exato não serve: há ruído de décimos de A). null = não gerou hoje */
  function marcaDaParada(c, hoje, caiu) {
    var s = c.x.map(function (_, i) { return c.strings.reduce(function (t, q) { return t + Math.max(0, q.y[i] || 0); }, 0); }), teto = maior(s) || 0, i = s.length - 1, m;
    if (!hoje || !caiu || teto <= (c.un === "A" ? 1 : 0.5)) return null;
    while (s[i] < 0.1 * teto) i--;
    m = c.x[Math.min(i + 1, s.length - 1)];
    return {x: m, texto: "Parou " + hora(m)};
  }
  /* a reserva sem corrente por string: a potência do inversor, uma linha só. Do `pac` da resposta da API PV ou do relatório */
  function potenciaDoInversor(d, inv) {
    var l = d && d.inversores, dia = ((d && d.dias) || [])[0] || {}, i, p, passo, x;
    i = (l || dia.inversores || []).filter(function (q) { return (l && String(q.id) === String(inv.id)) || q.nome === inv.nome; })[0] || {};
    p = l ? pontos(i.pac) : pontos({x: (i.pontos || []).map(function (q) { return q[0]; }), y: (i.pontos || []).map(function (q) { return q[1]; })});
    passo = passoDe([p]); x = eixoDe([p], passo);
    return x.length ? {un: "kW", x: x, y: noEixo(p, x, passo)} : null;
  }
  /* a fonte fora do ar chega com HTTP 200, `situacao` "falhou" e a exceção do Python entre parênteses no motivo */
  function porqueSemPotencia(d) {
    var q = ((d && d.dias) || [])[0] || {}, m = String(q.motivo || (d && d.motivo) || "").replace(/ \([A-Z]\w+(:[\s\S]*)?\)\.?$/, "").replace(/\.$/, "");
    return {falhou: q.situacao === "falhou", texto: "Sem a potência deste inversor neste dia" + (m ? ": " + (/^[A-Z]\w+: /.test(m) ? "a fonte não respondeu" : m) : "") + "."};
  }
  /* o porquê da curva vazia, sem código HTTP nem token: o que não está aqui (http_503, erro_rede, resposta_invalida) é a API PV que não
     respondeu */
  var PORQUE = {cota_api: "a API PV chegou à cota de consultas de dias passados, que volta à meia-noite",
    sem_dados_api: "a API PV não tem leitura de inversor desta usina neste dia", sem_strings_api: "a API PV não manda corrente por string desta usina"};
  function faltou(d, inv) { return ((d && d.faltando) || []).filter(function (x) { return x && (String(x.id) === String(inv.id) || x.nome === inv.nome); })[0]; }
  /* a resposta veio (HTTP 200), mas quem falhou foi a fonte: é erro, com "Tentar de novo", e não falta de dado */
  function falhouNaFonte(d, inv) {
    var f = faltou(d, inv), m = /^(erro_fonte|erro_rede|resposta_invalida|http_\d+)$/;
    return m.test((f && f.motivo) || "") || m.test((d && d.motivo_api) || "") || m.test((d && d.motivo) || "") || !!(d && d.lotes_falhos);      // lotes_falhos: a SolarEdge
  }
  /* pausa: o `sunop_pausa` do /etm/analise ou da lista de strings, ou "" (só na SunOp) */
  function porqueVazia(d, inv, pausa) {
    var p = [], m = d && d.motivo_api, f = faltou(d, inv), k = (f && f.motivo) || (d && d.motivo);
    if (m) p.push(PORQUE[m] || "a API PV não respondeu");
    if (k === "token_vencido" || k === "sem_token") p.push("a leitura reserva está sem acesso, avise o administrador");
    else if (k === "fora_do_historico") p.push("o supervisório guarda 45 dias");
    else if (k === "sem_curva_na_fonte") p.push("a fonte respondeu sem curva deste inversor");
    else if ((k && !m) || (d && d.lotes_falhos)) p.push("a fonte não respondeu por este inversor");
    else if (d && d.msg && !m) p.push(PORQUE.sem_dados_api);                                   // o único `msg` que chega com HTTP 200
    else if (d && d.idusina != null && (d.inversores || []).length && !m) p.push("a API PV só manda a curva do inversor que teve corrente no dia");
    if (pausa) p.push("a SunOp está pausada (" + (pausa === "domingo" ? "domingo" : "teto do dia atingido") + ")");
    return "A fonte não trouxe a curva por string deste inversor neste dia" + (p.length ? ": " + p.join("; ") : "") + ".";
  }
  // ── os trackers ───────────────────────────────────────────────────────────────────────────────────────────────────────────
  var ORDEM = ["parado", "severo", "medio", "sem_comunicacao", "leve", "normal"];
  var DESVIO = {severo: "Desvio severo hoje", medio: "Desvio médio hoje", leve: "Desvio leve hoje"};
  /* a falta de comunicação vem num campo à parte, e vale antes do status. Com a usina inteira muda (ou a SunOp pausada) a fonte só marca o
     topo da resposta, e cada tracker chega "normal" e sem ângulo: sem leitura não é "no alvo" */
  function estadoTrk(t) {
    var s = t.status || "normal";
    return t.sem_comunicacao || (t.atual === null && s === "normal") ? "sem_comunicacao" : s === "desvio" ? "severo" : s === "atraso" ? "leve" : s;
  }
  /* "2026-12-26T15:10" vira "15:10 de ontem"; hoje e ontem em AAAA-MM-DD */
  function desdeQuando(iso, hoje, ontem) {
    var d = String(iso).slice(0, 10), h = String(iso).slice(11, 16);
    return d === hoje ? h : d === ontem ? h + " de ontem" : h + " de " + d.slice(8, 10) + "/" + d.slice(5, 7) + (d.slice(0, 4) === hoje.slice(0, 4) ? "" : "/" + d.slice(2, 4));
  }
  /* t: um tracker da lista. desde: o valor dele no /parado-desde, ou null */
  function umTracker(t, desde, hoje, ontem) {
    var e = estadoTrk(t), mudo = e === "sem_comunicacao", dif = mudo ? null : numero(t.disparidade), nota = "";
    if (mudo) nota = "Sem comunicação";
    else if (e === "parado") nota = desde ? "Parado desde " + desdeQuando(desde, hoje, ontem) : "Parado";
    else if (e !== "normal") nota = e !== "leve" && dif != null && dif >= 5 ? Math.round(dif) + "° fora do alvo" : DESVIO[e];
    return {id: String(t.id), estado: e, nota: nota, desde: e === "parado" && desde || "", at: mudo ? null : numero(t.atual), alvo: numero(t.alvo), dif: dif,
      alerta: e !== "normal" && e !== "leve",
      tom: e === "parado" ? "critico" : mudo ? "semcom" : e === "severo" || e === "medio" ? "severo" : "",       // o tom do NP.tom (texto)
      mesa: e === "parado" ? "critico" : mudo ? "semcom" : e === "severo" || e === "medio" ? "alerta" : "ok",    // o tom do NP.mesa
      ticket: t.ticket_status || ""};
  }
  /* os piores primeiro, e as duas partes da tela */
  function separa(l, resto) {
    l.sort(function (a, b) { return ORDEM.indexOf(a.estado) - ORDEM.indexOf(b.estado) || (a.estado === "normal" ? 0 : (b.dif || 0) - (a.dif || 0)) || natural(a.id, b.id); });
    return Object.assign({tem: l.length > 0, lista: l, alerta: l.filter(function (t) { return t.alerta; }), bons: l.filter(function (t) { return !t.alerta; }),
      parados: l.filter(function (t) { return t.estado === "parado"; }).map(function (t) { return t.id; })}, resto);
  }
  /* d: a resposta de /api/<fonte>/trackers/<pid>. desde: o `desde` do /parado-desde (ou {}). muda: a usina inteira sem comunicação.
     cedo: o dia dela ainda não começou. De madrugada a GreenYellow e a Apolo respondem a usina inteira "parada", sem amplitude (128 de
     128 às 2h33 de 27/12/2026): ninguém girou ainda, e ninguém é julgado */
  function trackersDaUsina(d, desde, hoje, ontem) {
    var todos = (d && d.trackers) || [], lida = String((d && d.ultima_leitura) || ""), cedo = todos.length > 0 && lida.slice(0, 10) === hoje && minuto(lida) < 420
      && todos.some(function (t) { return !t.sem_comunicacao; }) && todos.every(function (t) { return t.sem_comunicacao || (t.status === "parado" && t.amplitude == null); });
    return separa(todos.map(function (t) { return umTracker(cedo && !t.sem_comunicacao ? Object.assign({}, t, {status: "normal"}) : t, (desde || {})[t.id], hoje, ontem); }),
      {muda: !!(d && d.sem_comunicacao), cedo: cedo, lida: lida});
  }
  /* a reserva (a Axis e as fontes sem rota de tracker): d = a resposta do /api/sala/scada. Só a leitura da hora: não diz parado,
     nem desde quando, nem tem curva. null = o supervisório não tem trackers desta usina */
  function trackersDoScada(d) {
    var k = d && d.situacao === "tem" && d.trackers;
    if (!k || !k.total) return null;
    return separa(k.lista.map(function (x) {
      var dif = x.desvio == null ? null : Math.abs(x.desvio), fora = !!x.fora, mudo = !!x.sem_com;
      return {id: String(x.eq), estado: mudo ? "sem_comunicacao" : fora ? "severo" : "normal", at: numero(x.atual), alvo: numero(x.alvo), dif: dif, ticket: "",
        nota: mudo ? "Sem comunicação" : !fora ? "" : dif == null ? "Fora do alvo" : Math.round(dif) + "° fora do alvo",
        alerta: mudo || fora, tom: mudo ? "semcom" : fora ? "severo" : "", mesa: mudo ? "semcom" : fora ? "alerta" : "ok"};
    }), {doScada: true, duas: !!d.duas, muda: k.sem_comunicacao === k.total, lida: d.quando || ""});
  }
  /* a frase do vazio, com o motivo quando a SunOp está pausada. p: o `sunop_pausa` da análise da estação dela ("domingo", "teto" ou null) */
  function comPausa(frase, p) { return frase + (p ? ": a SunOp está pausada (" + (p === "domingo" ? "domingo" : "teto do dia atingido") + ")" : "") + "."; }
  /* o texto e o tom da aba Trackers. T: a saída do trackersDaUsina ou do trackersDoScada, ou null */
  function abaDosTrackers(T) {
    if (!T || !T.tem) return {texto: "Não tem", tom: ""};
    if (T.muda) return {texto: "Sem comunicação", tom: "semcom"};
    if (T.cedo) return {texto: "Sem sol agora", tom: ""};
    var tons = T.alerta.map(function (t) { return t.tom; }), pior = ["critico", "severo", "semcom"].filter(function (q) { return tons.indexOf(q) >= 0; })[0];
    return pior ? {texto: tons.length + " com alerta", tom: pior} : {texto: T.lista.length + " no alvo", tom: ""};
  }
  /* d: a resposta do /chart de UM dia. null = o tracker não veio na resposta */
  function curvaDoTracker(d, id) {
    var todos = (d && d.trackers) || [], t = todos.filter(function (q) { return String(q.id) === String(id); })[0], p, alvo, passo, x, boas, xf, frota;
    if (!t) return null;
    p = pontos(t); alvo = pontos(d.alvo); passo = passoDe([p, alvo]); frota = !alvo.length;
    if (frota) {                                                  // API PV: sem alvo. A mediana dos outros que giram, 3 ou mais
      boas = todos.filter(function (q) { return q !== t && ["parado", "sem_comunicacao"].indexOf(estadoTrk(q)) < 0; }).map(function (q) { return pontos(q); }).filter(function (q) { return q.length; });
      if (boas.length >= 3) {
        passo = passoDe(boas.concat([p])); xf = eixoDe(boas, passo);
        boas = boas.map(function (q) { return noEixo(q, xf, passo); });
        alvo = xf.map(function (m, i) {
          var v = boas.map(function (y) { return y[i]; }).filter(function (q) { return q != null; }).sort(function (a, b) { return a - b; });
          return [m, v.length >= 3 ? v[v.length >> 1] : null];
        });
      }
    }
    x = eixoDe([p, alvo], passo);
    return {x: x, y: noEixo(p, x, passo), alvo: noEixo(alvo, x, passo), nomeAlvo: frota ? "mediana dos demais" : "alvo", temAlvo: alvo.length > 0, estado: estadoTrk(t)};
  }
  // ── a estação ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
  /* d: a resposta do /etm/analise da fonte (todas as usinas). Devolve as linhas da usina: na SunOp, uma por estação */
  function linhasDaEtm(d, pid, nome) {
    var l = (d && d.rows) || [], a = l.filter(function (r) { return String(r.plant_id) === String(pid); });
    return a.length ? a : l.filter(function (r) { return r.usina === nome; });
  }
  /* de que dia é a curva da análise: "" = de hoje, ou sem leitura. A SunOp não é lida à noite nem aos domingos, e o servidor segura a última */
  function outroDia(r, hoje) { var d = String((r && r.ultima_leitura) || "").slice(0, 10); return d === hoje ? "" : d; }
  /* serve ao `spark` da análise (hoje) e à resposta do /etm/chart (qualquer dia): {labels, poa, ghi, poari}. As três vêm na mesma hora, e
     o eixo é o das próprias leituras: o spark tem de 48 a 95 pontos no dia, um a cada 11 a 30 min de tarde, e na grade de 15 a linha
     saía em escada. Um buraco de mais de 2,5 passos ganha um ponto vazio no meio, e a linha corta */
  function irradiancia(s) {
    var ps = ["poa", "ghi", "poari"].map(function (k) { return pontos({x: (s && s.labels) || [], y: (s && s[k]) || []}); }), passo = passoDe(ps, 30), x = [], y;
    var lidas = ps[0].filter(function (_, i) { return ps.some(function (p) { return p[i][1] != null; }); }).map(function (q) { return q[0]; }), fim = lidas[lidas.length - 1];
    lidas.forEach(function (m) {
      var antes = x[x.length - 1];
      if (m === antes || (m - antes < 5 && m !== fim)) return;           // de minuto em minuto: um ponto a cada 5, e a última leitura
      if (m - antes > 2.5 * passo) x.push(Math.round((antes + m) / 2));
      x.push(m);
    });
    y = ps.map(function (p) { return noEixo(p, x, passo); });
    return {x: x, poa: y[0], ghi: y[1], poari: y[2], pico: {poa: maior(y[0]), ghi: maior(y[1]), poari: maior(y[2])}, ultima: x.length ? x[x.length - 1] : null};
  }
  var TOM_SINAL = {crit: "critico", warn: "alerta", info: "", nota: ""};
  var PESO_ABA = ["critico", "semcom", "alerta", ""];                 // com mais de uma estação, a pior dá o texto da aba
  /* r: a linha da análise. O texto e o tom da aba, e os sinais para a lista */
  function sinaisDaEtm(r) {
    var f = (r.flags || []).map(function (q) { return {texto: q.t + (q.info ? ": " + q.info : ""), curto: q.t, info: q.info || "", tom: q.sensor === "COM" ? "semcom" : TOM_SINAL[q.tipo] || "", tipo: q.tipo}; });
    var c = f.filter(function (q) { return q.tipo === "crit"; })[0] || f.filter(function (q) { return q.tipo === "warn"; })[0];
    return r.sem_dados ? {aba: "Sem leitura", tom: "semcom", sinais: []} : {aba: c ? c.curto : "Normal", tom: c ? c.tom : "", sinais: f};
  }
  /* a linha da ficha de um sensor: o pico sai da própria curva (o `pico` da análise só conta das 9h às 15h) */
  function sensor(nome, pico, status) {
    return status === "zerado" ? [nome, "Zerado com sol", "critico"] : pico == null ? [nome, "Sem leitura", ""] : [nome, "Pico de " + Math.round(pico).toLocaleString("pt-BR") + " W/m²", ""];
  }
  function modulo(r) { var t = r && r.temp_mod; return t && t.agora > 0 && t.agora <= 100 ? ["Módulo", t.agora.toLocaleString("pt-BR", {minimumFractionDigits: 1, maximumFractionDigits: 1}) + " °C às " + t.em, ""] : null; }
  /* a temperatura ambiente só existe no supervisório: d = a resposta do /api/sala/scada */
  function ambiente(d) {
    var v = null;
    ((d && d.estacoes) || []).forEach(function (e) { if (e.ok && v == null) e.medidas.forEach(function (m) { if (m.nome === "Temperatura ambiente") v = m.valor; }); });
    return v == null ? null : ["Ambiente", v.toLocaleString("pt-BR", {minimumFractionDigits: 1, maximumFractionDigits: 1}) + " °C às " + d.quando, ""];
  }
  /* a leitura da hora das estações, para a fonte que não traz a análise: [{nome, itens}], os itens na forma do NP.ficha; null = não tem */
  function estacoesDoScada(d) {
    var l = ((d && d.estacoes) || []).map(function (e) {
      return {nome: e.eq, itens: !e.ok ? [["Estação", "Sem comunicação", "semcom"]] : e.medidas.map(function (m) {
        var c = m.unidade === "W/m²" ? 0 : 1;
        return [m.nome, m.valor.toLocaleString("pt-BR", {minimumFractionDigits: c, maximumFractionDigits: c}) + " " + m.unidade, ""];
      })};
    });
    return l.length ? l : null;
  }
  // ── os pedidos ────────────────────────────────────────────────────────────────────────────────────────────────────────────
  /* o erro do pedido em frase de tela. oque: "A leitura dos inversores", "A curva de 26/12", "A lista dos trackers" */
  var NOME_FONTE = {pv: "API PV", semp: "API PV", alveslima: "API PV", "2capi": "API PV", owen: "API PV", pg: "Banco de dados", sunop: "SunOp", solaredge: "SolarEdge"};      // as outras vêm do supervisório
  /* a usina da SunOp sem leitura guardada responde 502 e diz o porquê: "SunOp pausada (domingo, só a ronda busca)" */
  function pausaDoErro(e) { var m = /SunOp pausada \((domingo|teto)/.exec((e && e.motivo) || ""); return m ? m[1] : ""; }
  function fraseDoErro(e, sk, oque) {
    if (pausaDoErro(e)) return comPausa(oque + " não veio", pausaDoErro(e));
    var fonte = NOME_FONTE[sk] ? "a fonte desta usina (" + NOME_FONTE[sk] + ")" : "o supervisório";
    var segue = sk === "pg" || NOME_FONTE[sk] === "API PV" ? ": o servidor segue buscando e guarda a leitura quando ela chegar" : "";
    if (e.demorou) return oque + " não chegou a tempo. Isso não quer dizer que a usina ficou sem dado" + segue + ". Tente de novo em alguns minutos.";
    if (e.status === 403) return e.tipo ? e.message : "O seu perfil na Performance não abre esta leitura. Fale com o administrador.";      // a porta já disse qual 403 é
    if (e.status === 409) return "A API PV deixou de listar esta usina, e sem isso não há leitura nova dela.";
    if (e.status === 404) return oque + " não veio: " + fonte + " não reconhece o código dela.";
    return e.status >= 500 ? oque + " não veio: " + fonte + " não respondeu agora." : e.message;                      // sem internet, a sessão
  }
  /* o detalhe da usina, (p, agora, soTabela) → a resposta da rota. A leitura ao vivo na API PV vai uma de cada vez. soTabela: sem o detalhe
     pronto, devolve o `sem_tabela` e não vai à fonte. O ciclo não guarda o detalhe da usina sem leitura no dia (app.py, process_plant): de
     madrugada e na usina muda, os 10 a 60 s ao vivo só repetiriam o que a lista já diz */
  function leitorDoDetalhe(perf, espera) {
    var vez = Promise.resolve();
    function pedir(p, url, denovo) {
      return perf(url).catch(function (e) {                          // fora da API PV, mais uma tentativa 1,5 s depois; na API PV a falha é o teto de espera dela
        if (!denovo || e.semVolta || (e.status && e.status < 500)) throw e;
        return espera(1500).then(function () { return perf(url); });
      }).catch(function (e) { e.message = fraseDoErro(e, SK[p.f], "A leitura dos inversores"); throw e; });
    }
    function aoVivo(p, url, demora) { if (demora) demora(); var r = vez.then(function () { return pedir(p, url); }); vez = r.catch(function () { /* a falha de uma não para a outra */ }); return r; }
    return function (p, agora, soTabela, demora) {
      var u = pedidosDoDetalhe(p, agora);
      if (!u.length) return Promise.reject(new Error("Esta usina ainda não abre por inversor no celular."));
      if (!daApiPv(SK[p.f], p.pid)) return pedir(p, u[0], true);
      return agora ? aoVivo(p, u[0], demora) : pedir(p, u[0]).then(function (d) { return d.sem_tabela && !soTabela ? aoVivo(p, u[1], demora) : d; });
    };
  }
  /* Um leitor só para a área (a fila é uma). perf: o NP.perf; espera: o NP.espera. vale(): a tela que pediu segue aberta?
     As tentativas são as da Sala. O `demorou` do erro vem do NP.perf: o prazo estourou, e o servidor segue montando */
  function criarLeitor(perf, espera) {
    var fila = Promise.resolve();
    function pedir(rota, prazo, vale) {
      if (vale && !vale()) return Promise.reject(Object.assign(new Error("A pessoa saiu da tela."), {saiu: true}));
      return perf(rota, {prazo: prazo});
    }
    /* o prazo estourou e o servidor seguiu montando: o 2º pedido espera essa montagem ou pega a cópia */
    function deNovoSeDemorou(rota, outro, vale) {
      return pedir(rota, 90000, vale).catch(function (e) { if (!e.demorou || !outro) throw e; return pedir(rota, outro, vale); });
    }
    function naFila(f) { var p = fila.then(f); fila = p.catch(function () { /* a falha de um não para os outros */ }); return p; }
    return {
      detalhe: leitorDoDetalhe(perf, espera),
      curva: function (sk, pid, inv, dia, vale) {
        var rota = rotaCurva(sk, pid, inv, dia);
        if (!rota) return Promise.reject(new Error("A fonte desta usina não traz a curva por string."));
        if (!umPorVez(sk)) return deNovoSeDemorou(rota, sk === "pg" ? 120000 : daApiPv(sk, pid) ? 90000 : 0, vale);
        return naFila(function () {                                           // um por vez, e mais uma tentativa 1,5 s depois da falha
          return pedir(rota, 90000, vale).catch(function (e) {
            if (e.saiu || e.semVolta || (e.status && e.status < 500)) throw e;
            return espera(1500).then(function () { return pedir(rota, 90000, vale); });
          });
        });
      },
      curvaTrk: function (sk, pid, dia, vale) { return deNovoSeDemorou(rotaCurvaTrk(sk, pid, dia), daApiPv(sk, pid) ? 90000 : 0, vale); },
      estacao: function (sk, pid, dia, est, vale) {
        function vai() { return pedir(rotaEtmDia(sk, pid, dia, est), 120000, vale); }
        return umPorVez(sk) ? naFila(vai) : vai();
      }
    };
  }
  /* o t.ler mostra e.message: a frase certa vai nele. Numa cópia: os trackers e a estação dividem o pedido, e o erro dele é um só */
  function comFrase(p, sk, oque) { return p.catch(function (e) { throw e.saiu ? e : Object.create(e, {message: {value: fraseDoErro(e, sk, oque)}}); }); }
  var contas = {SK: SK, daApiPv: daApiPv, umPorVez: umPorVez, pedidosDoDetalhe: pedidosDoDetalhe, rotaCurva: rotaCurva, chaveCurva: chaveCurva, validadeDoDia: validadeDoDia, rotaTrackers: rotaTrackers, rotaCurvaTrk: rotaCurvaTrk, rotaParou: rotaParou, rotaEtm: rotaEtm, rotaEtmDia: rotaEtmDia, rotaPotencia: rotaPotencia, rotaScada: rotaScada, minuto: minuto, numero: numero, hora: hora, pontos: pontos, passoDe: passoDe, eixoDe: eixoDe, noEixo: noEixo, maior: maior, vezes: vezes, natural: natural, rotulo: rotulo, ehNoite: ehNoite, normalizarInversor: normalizarInversor, normalizarUsina: normalizarUsina, idadeDaCopia: idadeDaCopia, lerUsina: lerUsina, horaDaLeitura: horaDaLeitura, quais: quais, situacao: situacao, avaliar: avaliar, abaInversores: abaInversores, classeDaString: classeDaString, inversorDaOs: inversorDaOs, osAberta: osAberta, varredura: varredura, osDaEstacaoAberta: osDaEstacaoAberta, difereDaLista: difereDaLista, osDoInversor: osDoInversor, nomeTrk: nomeTrk, osDoTracker: osDoTracker, osDaEstacao: osDaEstacao, agoraDasStrings: agoraDasStrings, curvaDoInversor: curvaDoInversor, picoDe: picoDe, stringsDoDia: stringsDoDia, ruim: ruim, seriesDoInversor: seriesDoInversor, mediaEm: mediaEm, marcaDaParada: marcaDaParada, potenciaDoInversor: potenciaDoInversor, porqueSemPotencia: porqueSemPotencia, faltou: faltou, falhouNaFonte: falhouNaFonte, porqueVazia: porqueVazia, estadoTrk: estadoTrk, desdeQuando: desdeQuando, umTracker: umTracker, trackersDaUsina: trackersDaUsina, trackersDoScada: trackersDoScada, abaDosTrackers: abaDosTrackers, comPausa: comPausa, pausaDoErro: pausaDoErro, outroDia: outroDia, curvaDoTracker: curvaDoTracker, linhasDaEtm: linhasDaEtm, irradiancia: irradiancia, sinaisDaEtm: sinaisDaEtm, PESO_ABA: PESO_ABA, sensor: sensor, modulo: modulo, ambiente: ambiente, estacoesDoScada: estacoesDoScada, fraseDoErro: fraseDoErro, leitorDoDetalhe: leitorDoDetalhe, criarLeitor: criarLeitor, comFrase: comFrase};
  if (typeof window === "undefined") module.exports = contas; else window.NP.contas = contas;
})();
