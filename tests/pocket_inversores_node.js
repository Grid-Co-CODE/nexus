/* As contas dos inversores do Tempo real no Nexus Pocket (static/pocket/tempo-contas.js) contra respostas de mentira, uma por fonte,
   na forma que a plataforma responde. Quem roda é o test_pocket_tempo_27_12.py: node pocket_inversores_node.js <tempo-contas.js> */
"use strict";
var assert = require("assert"), K = require(process.argv[2]);
var n = 0, erros = 0; function ok(t, a, b) { n++; try { assert.deepStrictEqual(a, b); } catch (e) { erros++; console.log("ERRO " + t + "\n  veio     " + JSON.stringify(a) + "\n  esperado " + JSON.stringify(b)); } }
function P(f, pid) { return {f: f, pid: pid == null ? "" : String(pid), u: "Usina"}; }
// rotas
ok("pv", K.pedidosDoDetalhe(P("thopen-pv", 90001)), ["/api/plant/90001?tabela=1&so_tabela=1", "/api/plant/90001"]);
ok("pv agora", K.pedidosDoDetalhe(P("cgc", 5), true), ["/api/plant/5?force=1"]);
ok("2c", K.pedidosDoDetalhe(P("2c", 9001)), ["/api/plant/9001?tabela=1&so_tabela=1", "/api/owen/strings/plant/9001"]);
ok("2c agora", K.pedidosDoDetalhe(P("2c", 9001), true), ["/api/owen/strings/plant/9001?force=1"]);
ok("2c do e-mail", K.pedidosDoDetalhe(P("2c", "ABC")), ["/api/owen/strings/plant/ABC"]);
ok("nada", [K.pedidosDoDetalhe(P("outra", 1)), K.pedidosDoDetalhe(P("cgc", null))], [[], []]);
ok("todas as fontes", ["thopen-pv", "thopen-db", "cgc", "athon", "axis", "renogrid", "2c", "semp", "alveslima", "2capi", "greenyellow", "salenergia", "apolo"].map(function (f) { return K.pedidosDoDetalhe(P(f, 7)).pop(); }),
  ["/api/plant/7", "/api/pg/plant/7", "/api/plant/7", "/api/sunop/plant/7", "/api/axis/plant/7", "/api/solaredge/plant/7", "/api/owen/strings/plant/7", "/api/plant/7", "/api/plant/7", "/api/plant/7", "/api/greenyellow/plant/7", "/api/salenergia/plant/7", "/api/apolo/plant/7"]);
["Ipv1", "I_PV01", "ST 01", "1"].forEach(function (x) { ok("numS " + x, K.rotulo(x), "1"); }); ok("numS se", K.rotulo("25.3"), "25.3"); ok("numS 10", K.rotulo("ST 10"), "10");
ok("noite", [K.ehNoite("sem_sol", 1040), K.ehNoite("ok", 420), K.ehNoite("critico", 1080), K.ehNoite("critico", 419), K.ehNoite("critico", 1079)], [true, false, true, true, false]);
ok("erros", [K.fraseDoErro({status: 403}, "pv", "A leitura dos inversores"), K.fraseDoErro({status: 409}, "pv", "A leitura dos inversores"), K.fraseDoErro({status: 502}, "sunop", "A leitura dos inversores"), K.fraseDoErro({status: 503}, "apolo", "A leitura dos inversores"), K.fraseDoErro({status: 404}, "axis", "A leitura dos inversores"), K.fraseDoErro({status: 0, message: "Sem internet agora."}, "pv", "A leitura dos inversores")],
  ["O seu perfil na Performance não abre esta leitura. Fale com o administrador.", "A API PV deixou de listar esta usina, e sem isso não há leitura nova dela.", "A leitura dos inversores não veio: a fonte desta usina (SunOp) não respondeu agora.", "A leitura dos inversores não veio: o supervisório não respondeu agora.", "A leitura dos inversores não veio: o supervisório não reconhece o código dela.", "Sem internet agora."]);
function st(id, c, s) { return {id: id, corrente: c, status: s, ativa: ["ativa", "baixa_perf", "sem_leitura"].indexOf(s) >= 0, trancada: s === "trancada"}; }
function pv(o) { return Object.assign({id: 378310, nome: "Inversor 1.1", nome_api: "INVERSOR01", ultima_leitura: "2026-12-27 10:40:12", falha_comunicacao: false, desligado: false, active_power: 98.4, strings_ativas: 12, total_strings: 12, str_esp: 12, diferenca: 0, temp: 48.2, eday: 412.7, combiner: false, sem_visao: false, rampa: false, strings: [], os_atribuida: false, fora_da_conta: false}, o); }
var agora = Date.parse("2026-12-27T10:47:00-03:00"), dozes = []; for (var i = 1; i <= 12; i++) dozes.push(st("Ipv" + i, 8.9, "ativa"));
dozes.sort(function (a, b) { return a.id < b.id ? -1 : 1; });          // a ordem de texto da API PV
function todas(c, s) { return dozes.map(function (x) { return st(x.id, c, s); }); }
var U = {noite: false, st: "critico"}, d, r, a;
d = {plant_id: 1, da_tabela: true, idade_s: 245, lido_em: "10:42", inversores: [
  pv({nome: "Inversor 1.10", id: 10, strings: dozes}),
  pv({nome: "Inversor 1.2", id: 2, strings_ativas: 11, diferenca: -1, strings: dozes.map(function (s) { return s.id === "Ipv7" ? st("Ipv7", 0, "sem_corrente") : s.id === "Ipv4" ? st("Ipv4", 4.1, "baixa_perf") : s; })}),
  pv({nome: "Inversor 1.3", id: 3, desligado: true, fora_da_conta: true, active_power: 0, strings_ativas: 0, diferenca: null, strings: todas(0.9, "desligado")}),
  pv({nome: "Inversor 1.4", id: 4, desligado: true, falha_comunicacao: true, active_power: null, strings_ativas: 0, diferenca: null, temp: null, eday: null, ultima_leitura: null, strings: []}),
  pv({nome: "Inversor 1.5", id: 5, strings: dozes.map(function (s) { return s.id === "Ipv9" ? st("Ipv9", 4.4, "baixa_perf") : s; })}),
  pv({nome: "Inversor 1.6", id: 6, falha_comunicacao: true, strings: dozes}),
  pv({nome: "Inversor 1.7", id: 7, sem_visao: true, strings_ativas: null, str_esp: null, diferenca: null, strings: []}),
  pv({nome: "Inversor 1.8", id: 8, rampa: true, strings_ativas: null, str_esp: null, diferenca: null, active_power: 2.6, strings: todas(0.31, "inativa")}),
  pv({nome: "Inversor 1.9", id: 9, strings_ativas: 7, diferenca: -5, strings: dozes.slice(0, 7)}),
  pv({nome: "Inversor 1.11", id: 11, strings: dozes.concat(st("Ipv13", 0, "sem_corrente"), st("Ipv14", 0, "trancada"), st("Ipv15", 32.77, "sem_leitura"))})]};
r = K.normalizarUsina(d, false, agora); a = K.avaliar(r.inv, U);
ok("hora", [r.hora, r.dia, r.min, r.aviso, K.horaDaLeitura(r)], ["10:42", "", 4, "", "10:42"]);
ok("hora da leitura", [K.horaDaLeitura({hora: "10:07", dia: "", min: 35}), K.horaDaLeitura({hora: "15:00", dia: "24/12", min: null}), K.horaDaLeitura({hora: "", dia: "", min: 40}), K.horaDaLeitura({hora: "06:10", dia: "", min: 250}), K.horaDaLeitura({hora: "18:40", dia: "02/12", min: 34732})],
  ["10:07, há 35 min", "15:00 de 24/12", "", "06:10, há 4 h", "18:40 de 02/12"]);
ok("ordem", r.inv.map(function (i) { return i.nome; }).slice(-3), ["Inversor 1.9", "Inversor 1.10", "Inversor 1.11"]);
ok("strings em ordem", r.inv[8].s.map(function (s) { return s.n; }).join(), "1,2,3,4,5,6,7,8,9,10,11,12");
ok("alerta", a.alerta.map(function (i) { return i.nome.slice(9) + " " + i.sit.tom + " " + i.sit.nota; }), ["1.3 critico Desligado", "1.4 critico Desligado, sem leitura hoje", "1.2 critico String 7 sem corrente; string 4 com corrente baixa", "1.9 critico 5 strings fora", "1.5 severo String 9 com corrente baixa", "1.6 semcom Sem comunicação"]);
ok("gerando", a.gerando.map(function (i) { return i.nome.slice(9) + " " + i.sit.nota; }), ["1.7 Sem corrente por string na fonte", "1.8 Pouca luz agora", "1.10 ", "1.11 "]);
ok("aba", K.abaInversores([a]), {texto: "6 com alerta", tom: "critico"}); ok("cheia sem o canal de 32,77 A", a.cheia, 8.9); ok("canal que não mede", r.inv[9].s[14], {id: "Ipv15", n: "15", a: null, e: "sem_leitura"});
ok("aba de duas partes", K.abaInversores([a, a]).texto, "12 com alerta");
ok("criar OS", [K.osDoInversor(a.alerta[2], 41), K.osDoInversor(a.alerta[4], 41).obs, K.osDoInversor(a.alerta[0], 41), K.osDoInversor(a.alerta[5], 41), K.osDoInversor(a.alerta[3], 41).obs, K.osDoInversor(a.gerando[3], 41).atividade],
  [{u: 41, ativo: "Inversor 1.2", atividade: "string", obs: "String 7 com corrente nula, verificar e normalizar"}, "String 9 com corrente baixa (4,40 A), verificar e normalizar".replace("com corrente baixa (4,40 A)", "(4,40 A) com corrente baixa"),
    {u: 41, ativo: "Inversor 1.3", atividade: "inspecao", obs: "Inversor sem gerar, verificar e normalizar"}, {u: 41, ativo: "Inversor 1.6", atividade: "inspecao", obs: ""}, "", "inspecao"]);
function S(e, x) { return {a: x === undefined ? 5 : x, e: e}; }
var DESL = {tom: "critico", peso: 0}, FORA = {tom: "critico", peso: 1}, BX = {tom: "severo", peso: 2}, MUDO = {tom: "semcom", peso: 4}, BOM = {tom: "", peso: 9};
ok("classe", [K.classeDaString(S("sem_corrente", 0), FORA), K.classeDaString(S("baixa_perf"), BX), K.classeDaString(S("desligado"), DESL), K.classeDaString(S("inativa", 0.3), DESL), K.classeDaString(S("desligado"), BOM), K.classeDaString(S("ativa"), BOM), K.classeDaString(S("sem_corrente", 0), BOM), K.classeDaString(S("sem_corrente", 0), MUDO), K.classeDaString(S("baixa_perf"), MUDO), K.classeDaString(S("baixa_perf"), FORA), K.classeDaString(S("sem_leitura", null), BOM)], ["zero", "baixa", "zero", "zero", "", "", "", "", "", "baixa", "livre"]);
// usina inteira parada de dia: crítica quando a lista diz sem_producao; neutra quando não
d = {inversores: [pv({desligado: true, strings_ativas: 0, diferenca: -12, active_power: 0, strings: todas(0, "desligado")})]};
ok("parada", K.avaliar(K.normalizarUsina(d, false, agora).inv, {noite: false, st: "sem_producao"}).alerta.map(function (i) { return i.sit.tom + " " + i.sit.nota; }), ["critico Sem geração agora"]);
ok("desligada", K.abaInversores([K.avaliar(K.normalizarUsina(d, false, agora).inv, {noite: false, st: "desligada"})]), {texto: "Sem geração agora", tom: ""});
r = K.normalizarUsina(d, false, agora); ok("hora pelos inversores", [r.hora, r.dia], ["10:40", ""]); r = K.normalizarUsina(d, false, agora + 86400000); ok("hora de ontem leva a data", [r.hora, r.dia], ["10:40", "27/12"]);
// a SunOp com o sol baixando e a lista ainda "ok": 0 ativas e diferença inteira não viram "strings fora"
ok("entardecer", K.avaliar(K.normalizarUsina({inversores: [pv({strings_ativas: 0, diferenca: -12, active_power: 1.1, strings: todas(0.2, "inativa")})]}, false, agora).inv, {noite: false, st: "ok"}).parado[0].sit.nota, "Sem geração agora");
// sem a potência na fonte, o servidor não põe `fora_da_conta`: quem decide é a cor da lista, com os outros gerando
function semPac(st) { return K.avaliar(K.normalizarUsina({inversores: [pv({active_power: null, strings: dozes}), pv({nome: "Inversor 1.2", active_power: null, desligado: true, strings_ativas: 0, diferenca: -12, strings: todas(0, "desligado")})]}, false, agora).inv, {noite: false, st: st}); }
ok("sem potência, usina crítica", semPac("critico").alerta.map(function (i) { return i.nome.slice(9) + " " + i.sit.tom + " " + i.sit.nota + " " + K.osDoInversor(i, 41).atividade; }), ["1.2 critico Desligado inspecao"]);
ok("sem potência, usina normal", [semPac("ok").alerta.length, semPac("ok").parado[0].sit.nota], [0, "Sem geração agora"]);
// à noite, a usina que calou de dia segue sem comunicação; a que calou com o sol, não
function calada(st) { return K.avaliar(K.normalizarUsina({inversores: [pv({falha_comunicacao: true, strings: dozes})]}, true, agora).inv, {noite: true, st: st}); }
ok("calada de dia, vista à noite", [K.abaInversores([calada("sem_comm")]), calada("sem_comm").alerta[0].sit.nota, K.abaInversores([calada("sem_sol")]).texto], [{texto: "Sem leitura", tom: "semcom"}, "Sem comunicação", "Sem sol agora"]);
// noite na API PV: diferenca = -esperadas em todos, e nada vira alerta
r = K.normalizarUsina({da_tabela: true, idade_s: 60, lido_em: "19:10", inversores: [pv({active_power: 0, strings_ativas: 0, diferenca: -12, falha_comunicacao: true, strings: todas(0, "inativa")})]}, true, agora);
a = K.avaliar(r.inv, {noite: true, st: "ok"}); ok("noite", [a.alerta.length, a.parado.length, K.abaInversores([a]).texto, a.parado[0].sit.nota], [0, 1, "Sem sol agora", "Sem sol agora"]);
r = K.normalizarUsina({da_tabela: true, idade_s: 60, lido_em: "18:10", inversores: [pv({active_power: 80, strings_ativas: 11, diferenca: -1, strings: dozes.concat(st("Ipv13", 0, "sem_corrente"))}), pv({nome: "Inversor 1.2", active_power: 40, falha_comunicacao: true, strings: dozes})]}, true, agora);
a = K.avaliar(r.inv, {noite: true, st: "sem_sol"}); ok("18h10 com sol", [K.abaInversores([a]), a.gerando.length, a.gerando[0].sit.nota, a.parado[0].sit.nota, a.gerando[0].s[12].e], [{texto: "1 gerando", tom: ""}, 1, "", "Sem sol agora", "inativa"]);
ok("vazia", K.abaInversores([K.avaliar(K.normalizarUsina({inversores: []}, false, agora).inv, U)]), {texto: "Sem leitura", tom: "semcom"});
ok("toda calada", K.abaInversores([K.avaliar(K.normalizarUsina({inversores: [pv({falha_comunicacao: true, strings: dozes})]}, false, agora).inv, {noite: false, st: "sem_comm"})]), {texto: "Sem leitura", tom: "semcom"});
// banco: falha sempre false; leitura de horas atrás vira sem comunicação
function pg(o) { return Object.assign({id: 345, nome: "Inversor 2.1", nome_api: "INV_2_1", ultima_leitura: "2026-12-27 10:40", falha_comunicacao: false, desligado: false, active_power: 101.2, strings_ativas: 2, total_strings: 2, str_esp: 2, diferenca: 0, temp: null, eday: 388.1, strings: [st("1", 8.1, "ativa"), st("2", 8.2, "ativa")], produzindo: true, fora_da_conta: false}, o); }
r = K.normalizarUsina({plant_id: 12, inversores: [pg({}), pg({id: 346, nome: "Inversor 2.2", ultima_leitura: "2026-12-27 08:05"})], eday_em: "10:41:02", cache_ts: "10:42:10", snapshot_idade_s: 290, snapshot_velho: false}, false, agora);
a = K.avaliar(r.inv, U); ok("banco", [r.hora, r.min, a.gerando.map(function (i) { return i.nome; }), a.alerta.map(function (i) { return i.sit.nota; })], ["10:42", 5, ["Inversor 2.1"], ["Sem comunicação"]]);
r = K.normalizarUsina({inversores: [pg({})], cache_ts: "09:50:00", snapshot_idade_s: 3400, snapshot_velho: true}, false, agora); ok("banco velho", [r.aviso, K.horaDaLeitura(r), r.inv[0].semCom], ["A fonte não atualizou agora. Esta é a última leitura que chegou.", "09:50, há 57 min", false]);
// SunOp
function so(o) { return Object.assign({id: "INV_1", nome: "Inversor 1.1", nome_api: "INV_1", ultima_leitura: "2026-12-27T10:38:00", falha_comunicacao: false, desligado: false, strings_ativas: 1, total_strings: 2, str_esp: 2, diferenca: -1, temp: 41.7, eday: 300.2, active_power: 77.7, strings: [st("I_PV1", 7.4, "ativa"), st("I_PV2", 0, "sem_corrente")], fora_da_conta: false}, o); }
r = K.normalizarUsina({plant_id: "XYZ100", fonte_strings: "SunOp", cache_ts: "10:39:55", retido: true, erro_releitura: "x", inversores: [so({})]}, false, agora);
a = K.avaliar(r.inv, U); ok("sunop", [r.hora, r.min, r.aviso !== "", a.alerta[0].sit.nota, r.inv[0].lido], ["10:39", 8, true, "String 2 sem corrente", "2026-12-27 10:38:00"]);
var mudo = so({desligado: true, ultima_leitura: null, diferenca: null, strings_ativas: 0, active_power: null, strings: [st("I_PV1", 0, "inativa")]});
a = K.avaliar(K.normalizarUsina({inversores: [mudo]}, false, agora).inv, {noite: false, st: "sem_comm"}); ok("sunop sem leitura", [a.alerta[0].sit.nota, a.alerta[0].sit.tom, a.alerta[0].s[0].a], ["Sem leitura hoje", "semcom", null]);
a = K.avaliar(K.normalizarUsina({inversores: [so({id: "INV_2"}), mudo]}, false, agora).inv, U); ok("sunop calado com os outros gerando", a.alerta[0].sit.nota, "Desligado, sem leitura hoje");
// SolarEdge
function se(o) { return Object.assign({id: "7F0A", nome: "Inversor 1.1", nome_api: "Inverter 1", ultima_leitura: null, falha_comunicacao: false, desligado: false, fora_da_conta: false, strings_ativas: 2, total_strings: 3, str_esp: 3, diferenca: -1, temp: null, eday: 512.3, strings: [{id: "1.10", corrente: 13120.5, unidade: "W", ativa: true, uuid: "u1"}, {id: "1.2", corrente: 0, unidade: "W", ativa: false, uuid: "u2"}, {id: "1.1", corrente: 12900, unidade: "W", ativa: true, uuid: "u3"}]}, o); }
var zero = [{id: "2.1", corrente: 0, unidade: "W", ativa: false}];
r = K.normalizarUsina({plant_id: 77, inversores: [se({}), se({id: "7F0B", nome: "Inversor 1.2", desligado: true, fora_da_conta: true, strings_ativas: 0, diferenca: null, eday: 0, strings: zero}), se({id: "7F0C", nome: "Inversor 1.3", falha_comunicacao: true, strings_ativas: 0, diferenca: -3, strings: zero})]}, false, agora);
a = K.avaliar(r.inv, U); ok("solaredge", [r.inv[0].kw.toFixed(4), r.inv[0].un, r.inv[0].s.map(function (s) { return s.n + s.e; }), r.hora, a.cheia, a.alerta.map(function (i) { return i.sit.nota; }), r.inv[1].s[0].e], ["26.0205", "kW", ["1.1ativa", "1.2sem_corrente", "1.10ativa"], "", 13.1205, ["Desligado", "String 1.2 sem corrente", "Sem comunicação"], "desligado"]);
ok("lote que não voltou não é zero", [r.inv[2].kw, r.inv[2].s[0].a], [null, null]);
// scadaGridco: pot_kw, string trancada só no status, inversor parado com a string "inativa"
r = K.normalizarUsina({plant_id: "gy1", inversores: [{id: "3", nome: "Inversor 1.3", nome_api: "INV 3", ultima_leitura: "2026-12-27 10:41:30", falha_comunicacao: false, desligado: false, fora_da_conta: false, strings_ativas: 2, total_strings: 3, str_esp: 2, diferenca: 0, temp: 45, eday: 200, pot_kw: 55.5, serial: "S", strings: [{id: "1", corrente: 9, unidade: "A", ativa: true, status: "ativa"}, {id: "2", corrente: 0, unidade: "A", ativa: false, status: "trancada"}, {id: "3", corrente: 32.77, unidade: "A", ativa: true, status: "sem_leitura"}]}, {id: "4", nome: "Inversor 1.4", ultima_leitura: "2026-12-24 15:00:00", falha_comunicacao: true, desligado: false, fora_da_conta: false, strings_ativas: null, total_strings: 14, str_esp: 14, diferenca: null, temp: null, eday: null, pot_kw: null, strings: []},
  {id: "5", nome: "Inversor 1.5", ultima_leitura: "2026-12-27 10:41:31", falha_comunicacao: false, desligado: true, fora_da_conta: true, strings_ativas: 0, total_strings: 1, str_esp: 1, diferenca: null, temp: 30, eday: 20, pot_kw: 0, strings: [{id: "1", corrente: 0.02, unidade: "A", ativa: false, status: "inativa"}]}]}, false, agora);
a = K.avaliar(r.inv, U); ok("scada", [r.inv[0].kw, r.inv[0].s.map(function (s) { return s.e; }), r.inv[0].s[2].a, r.hora, a.alerta.map(function (i) { return i.sit.nota; }), a.cheia, r.inv[2].s[0].e], [55.5, ["ativa", "trancada", "sem_leitura"], null, "10:41", ["Desligado", "Sem comunicação"], 9, "desligado"]);
// o scadaGridco marca `desligado` sem `fora_da_conta` quando a potência não veio
a = K.avaliar(K.normalizarUsina({inversores: [{id: "1", nome: "Inversor 1.1", ultima_leitura: "2026-12-27 10:41:30", desligado: false, fora_da_conta: false, strings_ativas: 1, str_esp: 1, diferenca: 0, pot_kw: 40, strings: [{id: "1", corrente: 9, unidade: "A", status: "ativa"}]},
  {id: "2", nome: "Inversor 1.2", ultima_leitura: "2026-12-27 10:41:30", desligado: true, fora_da_conta: false, strings_ativas: 0, str_esp: 1, diferenca: null, pot_kw: null, strings: [{id: "1", corrente: 0, unidade: "A", status: "inativa"}]}]}, false, agora).inv, {noite: false, st: "atencao"});
ok("scada sem potência", [a.alerta[0].sit.nota, K.classeDaString(a.alerta[0].s[0], a.alerta[0].sit)], ["Desligado", "zero"]);
// OS
var N = {"Inversor 1.3": 1, "Inversor 1.1": 1};
ok("os nota", K.inversorDaOs({nota: "[Inversor 1.3] Recomposição", sub: "Inversor 1.1"}, N), "Inversor 1.3"); ok("os ativo", K.inversorDaOs({nota: "Recomposição de String", sub: "Inversor 1.1 - Usina"}, N), "Inversor 1.1"); ok("os atribuída", K.inversorDaOs({inv: "Inversor 1.3", nota: "", sub: ""}, N), "Inversor 1.3"); ok("os fora", K.inversorDaOs({nota: "[Inversor 9.1] x", sub: "Usina"}, N), null); ok("os 1.10", K.inversorDaOs({nota: "", sub: "Inversor 1.10"}, N), null); ok("os de outra usina do grupo", K.inversorDaOs({nota: "[Inversor 9.1] x", sub: "Inversor 1.1"}, N), null); ok("os sem ativo", K.inversorDaOs({nota: "x", sub: null}, N), null);
// a OS em aberto do equipamento: o que não deu para conferir (undefined) nunca vira "nenhuma" (null)
function varr(os) { return {itens: [{os: os}]}; }
function emAnd(os, codigo) { return {codigo: codigo === undefined ? "CAMPO" : codigo, os: os}; }
var QI = {nome: "Inversor 1.3", novo: {atividade: "inspecao"}, nomes: N}, QS = {nome: "Inversor 1.3", novo: {atividade: "string"}, nomes: N}, QT = {nome: "Tracker 7", novo: {}};
ok("os da varredura", K.osAberta(varr([{os: 9, status: "Concluída"}, {os: 10, status: "Pendente", strings: [2, 7]}]), emAnd([]), QS), {os: "10", status: "Pendente", descricao: "Recomposição de string, strings 2 e 7"});
ok("os de inspeção do inversor parado", K.osAberta(varr([]), emAnd([{os: 11, status: "Em andamento", nota: "[Inversor 1.3] Inspeção"}]), QI).os, "11");
ok("os do tracker", K.osAberta(varr([{os: 12, status: "Em andamento", descricao: "Tracker travado"}]), null, QT), {os: "12", status: "Em andamento", descricao: "Tracker travado"});
ok("nenhuma os", [K.osAberta(varr([]), emAnd([]), QI), K.osAberta(varr([]), emAnd([]), QS), K.osAberta(varr([]), null, QT)], [null, null, null]);
[["preparo fora", null, emAnd([]), QS], ["varredura sem publicar", varr(null), emAnd([]), QS], ["em andamento fora", varr([]), null, QI], ["usina sem código", varr([]), emAnd([], null), QI], ["tracker", varr(null), null, QT]]
  .forEach(function (c) { ok("não sei: " + c[0], K.osAberta(c[1], c[2], c[3]) === undefined, true); });
// a cópia da SunOp: a idade sai da hora dela, sem o dia. Com mais de 30 min ninguém aparece gerando por ela
function copia(hora, o) { return Object.assign({fonte_strings: "banco", cache_ts: hora, inversores: [pv({strings: dozes})]}, o); }
ok("idade da cópia", [["10:39:00"], ["10:47:59"], ["10:48:00"], ["23:47:00"], [null]].map(function (c) { return K.idadeDaCopia(copia(c[0]), agora); }).concat(K.idadeDaCopia({cache_ts: "10:39:00"}, agora)),
  [480, 0, 0, 39600, null, null]);
r = K.lerUsina(copia("10:20:00"), "ok", 647, agora); ok("cópia de 27 min", [r.U.min, r.R.gerando.length, r.R.alerta.length, K.horaDaLeitura(r.U)], [27, 1, 0, "10:20, há 27 min"]);
r = K.lerUsina(copia("10:10:00"), "ok", 647, agora); ok("cópia de 37 min", [r.U.min, r.R.gerando.length, r.R.alerta[0].sit.nota, K.abaInversores([r.R])], [37, 0, "Sem leitura nova", {texto: "Sem leitura", tom: "semcom"}]);
r = K.lerUsina(copia("23:40:00", {inversores: [pv({strings: dozes, ultima_leitura: "2026-12-26 17:30:00"})]}), "ok", 647, agora); ok("cópia de ontem", [K.horaDaLeitura(r.U).slice(0, 14), r.R.gerando.length], ["17:30 de 26/12", 0]);
r = K.lerUsina(copia("10:40:00", {inversores: [pv({strings: dozes, ultima_leitura: "2026-12-26 10:35:00"})]}), "ok", 647, agora); ok("cópia de ontem, na mesma hora", [r.U.min > 1000, r.R.gerando.length, K.horaDaLeitura(r.U)], [true, 0, "10:35 de 26/12"]);
ok("cópia da usina toda muda", K.idadeDaCopia(copia("10:40:00", {inversores: [pv({falha_comunicacao: true, ultima_leitura: "2026-12-26 10:35:00"})]}), agora), 420);
// ao amanhecer a lista ainda diz "sem sol": o inversor que gera prova que é dia. De noite, às 5h, não
var falta = {inversores: [pv({strings: dozes}), pv({nome: "Inversor 1.2", strings_ativas: 11, diferenca: -1, strings: dozes.slice(1).concat(st("Ipv1", 0, "sem_corrente"))})]};
r = K.lerUsina(falta, "sem_sol", 430, agora); ok("amanhecer", [r.noite, K.abaInversores([r.R])], [false, {texto: "1 com alerta", tom: "critico"}]);
r = K.lerUsina(falta, "sem_sol", 300, agora); ok("madrugada", [r.noite, r.R.alerta.length], [true, 0]);
r = K.lerUsina({inversores: [pv({active_power: 0.4, strings: todas(0.05, "inativa")})]}, "sem_sol", 430, agora); ok("ainda sem sol", [r.noite, K.abaInversores([r.R]).texto], [true, "Sem sol agora"]);
// a OS em aberto: "não sei" não é "nenhuma"
ok("varredura", ["2026-12-27 10:30", "2026-12-27 08:59", "", null].map(function (v) { return K.varredura({varrido_em: v}, agora); }).concat(K.varredura(null, agora)),
  [{hora: "10:30", velha: false}, {hora: "08:59", velha: true}, {hora: "", velha: false}, {hora: "", velha: false}, {hora: "", velha: false}]);
var Q = {nome: "Inversor 1.2", novo: {atividade: "string"}, nomes: {"Inversor 1.2": 1}}, vazio_ = {itens: [{os: []}]}, sim = {codigo: "X", os: []}, comOs = {itens: [{os: [{os: 5, status: "Concluída"}, {os: 7, status: "Em processo", strings: [3, 4]}]}]};
function qual(x) { return x === undefined ? "não sei" : x === null ? "nenhuma" : x.os + " " + x.descricao; }
ok("os aberta", [K.osAberta(vazio_, sim, Q), K.osAberta(vazio_, sim, Q, true), K.osAberta(comOs, null, Q, true), K.osAberta(null, sim, Q), K.osAberta(null, sim, Object.assign({}, Q, {novo: {atividade: "inspecao"}})), K.osAberta(vazio_, null, Q),
  K.osAberta(vazio_, {codigo: null, os: []}, Q), K.osAberta(vazio_, null, {nome: "TRK 07", novo: {}}), K.osAberta(null, null, {nome: "TRK 07", novo: {}})].map(qual),
  ["nenhuma", "não sei", "7 Recomposição de string, strings 3 e 4", "não sei", "nenhuma", "não sei", "não sei", "nenhuma", "não sei"]);
function etm(q) { return {ok: true, por_usina: {"Serra Um": q}}; }
ok("os da estação", [K.osDaEstacaoAberta(etm({cadastrada: true, os: [{folio: 8, criada: "2026-11-01", status: "Aberta", desc: "a"}, {folio: 9, criada: "2026-12-01", status: "Aberta", desc: "b"}]}), "Serra Um"),
  K.osDaEstacaoAberta(etm({cadastrada: true, os: []}), "Serra Um"), K.osDaEstacaoAberta(etm({cadastrada: false, os: []}), "Serra Um"), K.osDaEstacaoAberta(etm({cadastrada: true, os: []}), "Outra"), K.osDaEstacaoAberta({ok: false}, "Serra Um"), K.osDaEstacaoAberta(null, "Serra Um")].map(qual),
  ["9 b", "nenhuma", "não sei", "não sei", "não sei", "não sei"]);
// a lista e os inversores discordam: a tela diz o que a lista viu
ok("difere da lista", [["atencao", "18 gerando", ""], ["critico", "2 com alerta", "critico"], ["ok", "Sem leitura", "semcom"], ["sem_comm", "Sem leitura", "semcom"], ["ok", "18 gerando", ""]]
  .map(function (c) { return K.difereDaLista({texto: c[1], tom: c[2]}, {st: c[0], texto: "x"}); }), [true, false, true, false, false]);
// a API PV sem inversor nenhum na resposta: de madrugada é a noite; na usina que calou de dia, é falta de leitura
ok("vazia à noite", ["sem_sol", "sem_comm"].map(function (st) { return K.abaInversores([K.avaliar([], {noite: true, st: st})]).texto; }), ["Sem sol agora", "Sem leitura"]);
// os pedidos, com um NP.perf de mentira
function E(status, m) { return Object.assign(new Error(m || "e" + status), {status: status}, /passou de/.test(m || "") ? {demorou: true} : {}); }
function servidor(respostas) { var L = [], k = 0; return {L: L, perf: function (u, o) { L.push(u + (o ? " " + o.prazo : "")); var x = respostas[k++]; return x instanceof Error ? Promise.reject(x) : Promise.resolve(x); }, espera: function (ms) { L.push("espera " + ms); return Promise.resolve(); }}; }
async function cena(t, f, resp, esperado) { var s = servidor(resp), fim; try { await f(s); fim = "ok"; } catch (e) { fim = e.message; } ok(t, s.L.concat(fim), esperado); }
function det(p, agora) { return function (s) { return K.leitorDoDetalhe(s.perf, s.espera)(p, agora); }; }
var PV = P("cgc", 5), SO = P("athon", "X");
(async function () {
  await cena("tabela", det(PV), [{inversores: [1], da_tabela: true}], ["/api/plant/5?tabela=1&so_tabela=1", "ok"]);
  await cena("sem tabela", det(PV), [{inversores: [], sem_tabela: true}, {inversores: [1]}], ["/api/plant/5?tabela=1&so_tabela=1", "/api/plant/5", "ok"]);
  await cena("ao vivo que falha não repete", det(PV), [{sem_tabela: true}, E(504)], ["/api/plant/5?tabela=1&so_tabela=1", "/api/plant/5", "A leitura dos inversores não veio: a fonte desta usina (API PV) não respondeu agora."]);
  await cena("fora da fonte", det(PV), [{sem_tabela: true}, E(409, "fora_da_fonte")], ["/api/plant/5?tabela=1&so_tabela=1", "/api/plant/5", "A API PV deixou de listar esta usina, e sem isso não há leitura nova dela."]);
  await cena("ler agora", det(PV, true), [{inversores: [1]}], ["/api/plant/5?force=1", "ok"]);
  await cena("athon recusa e depois carrega", det(SO), [E(502), {inversores: [1]}], ["/api/sunop/plant/X", "espera 1500", "/api/sunop/plant/X", "ok"]);
  await cena("athon recusa duas vezes", det(SO), [E(502), E(500)], ["/api/sunop/plant/X", "espera 1500", "/api/sunop/plant/X", "A leitura dos inversores não veio: a fonte desta usina (SunOp) não respondeu agora."]);
  // de madrugada e na usina muda não vai ao vivo; quando vai, avisa a barra
  await cena("sem tabela, e fica nela", function (s) { return K.leitorDoDetalhe(s.perf, s.espera)(PV, false, true, function () { s.L.push("demora"); }); }, [{sem_tabela: true}], ["/api/plant/5?tabela=1&so_tabela=1", "ok"]);
  await cena("ao vivo avisa a barra", function (s) { return K.leitorDoDetalhe(s.perf, s.espera)(PV, false, false, function () { s.L.push("demora"); }); }, [{sem_tabela: true}, {inversores: [1]}], ["/api/plant/5?tabela=1&so_tabela=1", "demora", "/api/plant/5", "ok"]);
  await cena("sem acesso não repete", det(SO), [E(403)], ["/api/sunop/plant/X", "O seu perfil na Performance não abre esta leitura. Fale com o administrador."]);
  await cena("fonte nova", det(P("outra", 1)), [], ["Esta usina ainda não abre por inversor no celular."]);
  // duas partes ao vivo: a segunda só parte quando a primeira termina, e a falha da primeira não a derruba
  var L = [], solta = [], leitor = K.leitorDoDetalhe(function (u) { L.push(u); return /tabela/.test(u) ? Promise.resolve({sem_tabela: true}) : new Promise(function (s, n) { solta.push([s, n]); }); }, null);
  var um = leitor(P("cgc", 1)).catch(function (e) { return e.message; }), dois = leitor(P("cgc", 2)); await new Promise(setImmediate); ok("uma de cada vez", L, ["/api/plant/1?tabela=1&so_tabela=1", "/api/plant/2?tabela=1&so_tabela=1", "/api/plant/1"]);
  solta[0][1](E(504)); await um; await new Promise(setImmediate); solta[1][0]({inversores: [7]}); ok("a segunda vai", [L[3], (await dois).inversores], ["/api/plant/2", [7]]);
  console.log((n - erros) + " de " + n + " provas certas"); process.exit(erros ? 1 : 0);
})();
