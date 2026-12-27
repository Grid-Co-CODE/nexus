/* O caminho da pessoa pelo Nexus Pocket, na página de mentira (pocket_pagina_node.js), com usinas, pessoas e números inventados:
   o Criar OS que nasce no tempo real e na ronda, a OS que já existe, a leitura que falha, a troca de dia, a abertura, o voltar
   do celular e a volta do segundo plano.
   node pocket_cenas_node.js [começo do nome da cena] */
"use strict";
var assert = require("assert"), P = require("./pocket_pagina_node.js");
/* pelo texto: o deepEqual do Node 24 dá por iguais um objeto e um null dentro de uma lista, e o deepStrictEqual recusa a lista que nasceu na página */
function eq(a, b) { function t(x) { return JSON.stringify(x, function (k, v) { return v === undefined ? "(indefinido)" : v; }); } assert.strictEqual(t(a), t(b)); }
var CURTAS = {1: "Serra Um", 2: "Vale Dois", 3: "Monte Três"}, HOJE, OBS = "String 4 com corrente nula, verificar e normalizar";
function longa(n) { return "Alfa - " + CURTAS[n] + " - SP"; }
function erro(status, texto) { return Object.assign(new Error(texto || "fora"), {status: status}); }

// ── o que as rotas respondem ───────────────────────────────────────────────────────────────────
var INICIO = {usinas: [1, 2].map(function (n) { return {usina: longa(n), curta: CURTAS[n], cliente: "Alfa", codigo: "XYZ" + n + "00"}; }), temas: [], classif1: [{id: 1, txt: "Não"}], subs_zero: [],
  setores: {pcm: {nome: "PCM"}, performance: {nome: "Performance"}, engenharia: {nome: "Engenharia"}}, ia: true, agora: "2026-12-27T10:00", quem: "Pessoa de Teste", limites: {os_mb: 4, solic_mb: 20, arquivos: 5, texto: 4000},
  atividades: [["string", "Recomposição de string", "recomposicao de string", "geracao", true], ["inspecao", "Inspeção do inversor", "inspecao geral do inversor", "geracao", false], ["etm", "Estação meteorológica", "coleta de dados", "etm", false],
    ["tracker", "Tracker parado", "verificacao de tracker parado", "geracao", true]].map(function (a) { return {chave: a[0], nome: a[1], frase: a[2], modo: a[3], ocorrencia: a[4]}; })};
function alvos(usina, frase) {
  function um(id, nome, code, tipo) { return {id: usina.length * 1000 + id, label: nome, code: code, tipo: tipo, plano_id_task: 1, plano_id_item: 1, linkar: false}; }
  return {base: "Base", cliente: "Alfa", ativos: /coleta/.test(frase) ? [um(1, "Estação Meteorológica", "ALFA-XYZ-ESTM1", "Estação Meteorológica")]
    : /tracker/.test(frase) ? [um(1, "Tracker 1.200", "ALFA-XYZ-ETKR1.200", "Estrutura Trackers"), um(2, "Tracker 15.200", "ALFA-XYZ-ETKR15.200", "Estrutura Trackers"), um(3, "Tracker 15.100", "ALFA-XYZ-ETKR15.100", "Estrutura Trackers")]
      : [1, 2, 3].map(function (n) { return um(n, "Inversor 1." + n, "ALFA-XYZ-INVR1." + n, "Inversor"); })};
}
function inversor(n, amperes) {
  return {id: "INV_" + n, nome: "Inversor 1." + n, active_power: 90, ultima_leitura: HOJE + " 10:40", strings_ativas: 3, str_esp: 4, diferenca: -1, str_ruins: ["4"],
    strings: [8, 8, 8, amperes].map(function (a, i) { return {id: "I_PV" + (i + 1), corrente: a, status: a ? "ativa" : "inativa"}; })};
}
/* `m`: o que esta cena muda: {trecho do caminho: resposta, ou função (op) → resposta; um Error recusa} */
function mundo(m) {
  var feitos = [];
  m = m || {};
  function resposta(rota, op, padrao) {
    var k = Object.keys(m).filter(function (x) { return rota.indexOf(x) >= 0; })[0], v = k ? m[k] : padrao[Object.keys(padrao).filter(function (x) { return rota.indexOf(x) >= 0; })[0]];
    feitos.push({rota: rota, corpo: op && op.body});
    if (typeof v === "function") v = v(op, new URLSearchParams(rota.split("?")[1] || ""));
    return Promise.resolve(v === undefined ? erro(404, "rota fora da cena: " + rota) : v).then(function (r) { if (r instanceof Error || (r && r.recusa)) throw r.recusa || r; return JSON.parse(JSON.stringify(r)); });
  }
  return {feitos: feitos, pedir: function (rota, op) {
    return resposta(rota, op, {
      "/dados/usinas": {ok: true, sem_os: false, usinas: [1, 2, 3].map(function (n) { return {id: String(n), nome: CURTAS[n], cliente: "Alfa", outros: [], os: n < 3 ? [longa(n)] : []}; })},
      "pocket/inicio": INICIO, "performance/alvos": function (o, q) { return alvos(q.get("usina"), q.get("frase")); }, "performance/qtd": {qtd: 1},
      "responsaveis": {pessoas: [{id_personnel: 9, name: "Técnico Exemplo", code: "T9"}]}, "/os/api/pocket/": {linhas: [], total: 0, paginas: 0, por_pagina: 20, dias: 30, erro: ""},
      "/api/performance/criar": {ok: true, mensagem: "OS 23100 criada.", folios: ["23100"]},
      "sala-de-controle/pocket": {lido: "10:40", montagem: "10:30", aviso: "", contagens: {alerta: 1, sem_sol: 0, ok: 1}, sem_ligacao: [], usinas: [1, 2].map(function (n) { return {id: String(n), nome: CURTAS[n], st: "ok", texto: "", plantas: [{f: "athon", pid: "PL" + n, u: CURTAS[n], st: "ok"}]}; })},
      "normalizacoes/pocket": ocorrencias(true, []), "/t/campo/rondas/pocket/ronda/": {id: "r2", usina_id: 2, usina: "Vale Dois", data: HOJE, ini: "08:00", fim: "09:00", tecnico: "Técnico Exemplo", nota: 90, tom: "ok", pendencias: [], checklist_aviso: "Sem checklist", os_texto: "Sem OS", tem_fotos: false, fotos_aviso: "Sem fotos."},
      "/t/campo/rondas/pocket?": {dias: 7, filtro: "", ultimas: [{id: "r1", usina: "Serra Um", data: HOJE, ini: "08:00", fim: "09:00", tecnico: "Técnico Exemplo", nota: 90, tom: "ok"}], sem_ronda: [], lido: "10:40"}});
  }, perf: function (rota, op) {
    return resposta(rota, op, {"/api/sunop/plant/": {fonte_strings: "SunOp", cache_ts: hora(1) + ":00", inversores: [inversor(1, 8), inversor(3, 0)]}, "/api/sunop/trackers/PL1/chart": {trackers: [], alvo: null},
      "/api/sunop/trackers/": {tem_trackers: true, total: 1, ultima_leitura: HOJE + " 10:40", trackers: [{id: "TRK15", atual: 5, alvo: 30, disparidade: 25, amplitude: 0, status: "parado", sem_comunicacao: false}]}, "/api/sunop/curva/": {inversores: []},
      "/api/trackers/parado-desde": {desde: {}}, "/api/sala/os/preparo": function (o) { return {varrido_em: HOJE + " " + hora(5), itens: [{codes: ["XYZ-INVR" + JSON.parse(o.body).itens[0].equipamento.split(" ").pop()], os: []}]}; }, "/api/os-performance": {codigo: "XYZ", os: []}, "/api/etm/os": {ok: true, por_usina: {}},
      "/api/sunop/etm/analise": {rows: []}, "/api/sala/scada": {trackers: null, estacoes: []}});
  }};
}
function ocorrencias(lida, linhas) {
  return {ligada: true, mes: "2026-12", mes_nome: "Dezembro", lido: "10:40", idade_s: 10, carregando: false, avisos: [], usina: null, usina_nome: "", andamento: {lida: lida, total: linhas.length, linhas: linhas}, normalizadas: {lida: lida, total: 0, pagina: 1, paginas: 1, linhas: []}};
}
/* as normalizadas como o servidor as manda: da 1ª página até a pedida, de 2 em 2. `ns`: os números, da mais nova para a mais antiga */
function paginas(ns) {
  return function (op, q) {
    var L = ns(), t = Math.max(1, Math.ceil(L.length / 2)), p = Math.min(+(q.get("pagina") || 1), t), d = ocorrencias(true, []);
    d.normalizadas = {lida: true, total: L.length, pagina: p, paginas: t, linhas: L.slice(0, p * 2).map(function (n) { return {registro: "n" + n, usina: "Serra Um", falha: "Falha " + n, quando: "Hoje, 08:00", tempo: "2 h"}; })};
    return d;
  };
}
/* os endereços das linhas da tela que têm `trecho`, e os números das normalizadas nela */
function idas(T, trecho) { return T.no("np-corpo").querySelectorAll("a").map(function (e) { return e.getAttribute("href") || ""; }).filter(function (x) { return x.indexOf(trecho) >= 0; }); }
function quais(T) { return idas(T, "det=n").map(function (x) { return x.split("det=n")[1]; }).join(""); }
/* a hora de `min` minutos atrás em Brasília: "HH:MM" */
function hora(min) { return new Date(Date.now() - 10800000 - min * 60000).toISOString().slice(11, 16); }
HOJE = new Date(Date.now() - 10800000).toISOString().slice(0, 10);
async function abre(hash, m, o) {
  var w = mundo(m), T = P.abrir(Object.assign({hash: hash, pedir: w.pedir, perf: w.perf, minuto: 642}, o));
  T.feitos = w.feitos; T.pedidos = function (trecho) { return w.feitos.filter(function (x) { return x.rota.indexOf(trecho) >= 0; }); };
  await T.espera(140); return T;
}
function doInversor(n, u) { return {u: String(u || 1), ativo: "Inversor 1." + n, atividade: "string", obs: OBS, codes: []}; }
async function preencher(T) { await T.tocar("Responsável", "pk-corpo"); await T.tocar("Técnico Exemplo", "pk-folha"); }
async function escrever(T, texto) { await T.tocar("Observação", "pk-corpo"); T.no("pk-folha").querySelector("textarea").value = texto; await T.tocar("Pronto", "pk-folha"); }

var CENAS = {
  async "a OS do tempo real chega pronta, e o voltar com o segundo toque não a apaga"() {
    var T = await abre("#tempo?u=1"), f;
    T.NP.criarOs(doInversor(3)); await T.espera(200); f = T.ficha();
    eq([T.hash(), f.Usina, f.Ativo, f["Observação"], f["Responsável"]], ["#os?u=1&aba=os", "Serra Um", "Inversor 1.3", OBS, "Escolha"]);
    await preencher(T); await escrever(T, "MC4 derretido na caixa 2.");
    await T.voltar(); await T.espera(); eq(T.hash(), "#tempo?u=1");
    T.NP.criarOs(doInversor(3)); await T.espera(200);
    assert.ok(/Há uma OS pela metade em Serra Um: Inversor 1\.3\. Começar outra apaga a ficha e as fotos dela\./.test(T.texto("pk-folha")), T.texto("pk-folha"));
    await T.tocar("Continuar a que estava", "pk-folha"); f = T.ficha();
    eq([f["Observação"], f["Responsável"]], ["MC4 derretido na caixa 2.", "Técnico Exemplo"]);
    await T.voltar(); await T.espera(); eq(T.hash(), "#tempo?u=1"); T.NP.criarOs(doInversor(2)); await T.espera(200); await T.tocar("Começar a do Inversor 1.2", "pk-folha"); await T.espera(120); f = T.ficha();
    eq([f.Ativo, f["Observação"], f["Responsável"]], ["Inversor 1.2", OBS, "Escolha"]); await T.tocar("Observação", "pk-corpo"); await T.voltar(); eq([T.no("pk-folha").open, T.ficha().Ativo], [false, "Inversor 1.2"]);      // com a folha aberta, o voltar é dela
    // pela barra, a pessoa chega ao início do OS Creator, e daí o voltar da ficha é para ele
    await T.voltar(); await T.espera(); eq(T.hash(), "#tempo?u=1"); T.NP.vai({a: "os", u: "1", aba: "os"}); await T.espera(150); await T.tocar("Voltar à ficha", "pk-corpo"); eq(T.ficha().Ativo, "Inversor 1.2"); await T.voltar(); await T.espera(); eq([T.hash(), T.ficha().Ativo], ["#os?u=1&aba=os", undefined]);
  },
  async "a ficha pronta em que ninguém mexeu dá lugar à outra, sem pergunta"() {
    var T = await abre("#tempo?u=1");
    T.NP.criarOs(doInversor(3)); await T.espera(200); await T.voltar(); await T.espera();
    T.NP.criarOs(doInversor(2)); await T.espera(200); eq([T.texto("pk-folha"), T.ficha().Ativo], ["", "Inversor 1.2"]);
  },
  async "mudar só a data, a ocorrência ou a quantidade também conta como mexer na ficha"() {
    async function pergunta(mexe) {
      var T = await abre("#tempo?u=1"); T.NP.criarOs(doInversor(3)); await T.espera(200); await mexe(T); await T.voltar(); await T.espera(); eq(T.hash(), "#tempo?u=1");
      T.NP.criarOs(doInversor(3)); await T.espera(200); return /Há uma OS pela metade/.test(T.texto("pk-folha"));
    }
    eq(await pergunta(async function () {}), false);
    eq(await pergunta(async function (T) { await T.tocar("Aconteceu em", "pk-corpo"); T.no("pk-folha").querySelector("input").value = HOJE + "T00:01"; await T.tocar("Pronto", "pk-folha"); }), true);
    eq(await pergunta(async function (T) { T.no("pk-corpo").querySelector("[role=switch]").click(); await T.espera(); }), true);
  },
  async "quem saiu antes de a área abrir não encontra depois a ficha de outra usina"() {
    var solta, espera = new Promise(function (r) { solta = r; }), T = await abre("#tempo?u=1", {"pocket/inicio": function () { return espera.then(function () { return INICIO; }); }});
    T.NP.criarOs(doInversor(3)); await T.espera(); await T.voltar(); solta(); await T.espera(80);
    T.NP.vai({a: "os", u: "2"}); await T.espera(150); eq([T.NP.osPedida, T.ficha().Ativo], [null, undefined]);
  },
  async "Criar OS nesta usina, na ronda, começa uma OS nela"() {
    var T = await abre("#tempo?u=1");
    T.NP.criarOs(doInversor(3)); await T.espera(200); await preencher(T); T.NP.vai({a: "rondas", u: "2", det: "r2"}); await T.espera(150);
    await T.tocar("Criar OS nesta usina", "np-pe"); await T.espera(150);
    assert.ok(/Há uma OS pela metade em Serra Um: Inversor 1\.3\. Começar outra apaga a ficha e as fotos dela\./.test(T.texto("pk-folha")), T.texto("pk-folha"));
    await T.tocar("Começar outra em Vale Dois", "pk-folha"); assert.ok(/ativos de Vale Dois/.test(T.no("pk-corpo").querySelector("textarea").getAttribute("placeholder")));
    // e a que ficou pela metade, se a pessoa preferir, volta com a usina dela em foco
    T = await abre("#tempo?u=1"); T.NP.criarOs(doInversor(3)); await T.espera(200); await preencher(T); T.NP.vai({a: "rondas", u: "2", det: "r2"}); await T.espera(150);
    await T.tocar("Criar OS nesta usina", "np-pe"); await T.espera(150); await T.tocar("Continuar a que estava", "pk-folha"); await T.espera(150);
    eq([T.hash(), T.ficha().Usina, T.ficha()["Responsável"]], ["#os?u=1&aba=os", "Serra Um", "Técnico Exemplo"]);
  },
  async "a ficha aberta no início do OS Creator volta para ele, também com a pessoa vindo da ronda"() {
    var T = await abre("#rondas?u=2&det=r2"); await T.tocar("Criar OS nesta usina", "np-pe"); await T.espera(150); await T.tocar("Preencher à mão", "pk-corpo"); eq(T.ficha().Usina, "Vale Dois");
    await T.voltar(); await T.espera(); eq([T.hash(), T.ficha().Usina, T.no("pk").hidden], ["#os?u=2&aba=os", undefined, false]); await T.voltar(); await T.espera(); eq(T.hash(), "#rondas?u=2&det=r2");
  },
  async "o tracker acha o ativo pelo código; sem código, quem escolhe é a pessoa"() {
    var T = await abre("#tempo?u=1"), o = {u: "1", ativo: "TRK15", atividade: "tracker", obs: "Parado, verificar", evento: "2026-12-27T08:10"};
    T.NP.criarOs(Object.assign({codes: ["XYZ-ETKR15.200"]}, o)); await T.espera(200); eq(T.ficha().Ativo, "Tracker 15.200");
    T = await abre("#tempo?u=1"); T.NP.criarOs(Object.assign({codes: []}, o)); await T.espera(200); eq(T.ficha().Ativo, "Escolha");
    assert.ok(/O ativo TRK15 não foi encontrado nesta usina\. Escolha na lista\./.test(T.texto("pk-corpo")));
  },
  async "a OS criada aqui aparece no equipamento antes da varredura do Fracttal"() {
    var T = await abre("#tempo?u=1&det=PL1~INV_3"); await T.espera(200);
    assert.ok(/Nenhuma OS em aberto no Fracttal até \d\d:\d\d\./.test(T.texto("np-corpo")), T.texto("np-corpo"));
    await T.tocar("Criar OS do", "np-pe"); await T.espera(200); eq(T.ficha().Ativo, "Inversor 1.3"); await preencher(T); await T.tocar("Criar OS", "pk-pe"); await T.espera(150);
    assert.ok(/OS 23100/.test(T.texto("pk-corpo")), T.texto("pk-corpo"));
    await T.voltar(); await T.espera(400); eq([T.hash(), T.botoes("np-pe")], ["#tempo?u=1&det=PL1~INV_3", ["Abrir a OS 23100"]]); assert.ok(/OS 23100, criada às/.test(T.texto("np-corpo")), T.texto("np-corpo"));
    T.NP.vai({a: "tempo", u: "1", det: "PL1~INV_1"}); await T.espera(400); eq(T.botoes("np-pe").filter(function (b) { return /23100/.test(b); }), []);      // o vizinho segue sem OS
    // "Criar outra OS" leva ao início do OS Creator, e o voltar dele, ao inversor, num toque
    await T.tocar("Criar OS do", "np-pe"); await T.espera(200); await preencher(T); await T.tocar("Criar OS", "pk-pe"); await T.espera(150); await T.tocar("Criar outra OS", "pk-corpo"); await T.espera(100);
    eq([T.hash(), T.botoes("pk-corpo").pop()], ["#os?u=1&aba=os", "Preencher à mão"]); await T.voltar(); await T.espera(100); eq(decodeURIComponent(T.hash()), "#tempo?u=1&det=PL1~INV_1");
  },
  async "não deu para conferir a OS: a tela diz, e não afirma que não há"() {
    var T = await abre("#tempo?u=1&det=PL1~INV_3", {"/api/os-performance": erro(503)}); await T.espera(200);
    assert.ok(/Não foi possível conferir se já existe OS deste equipamento\./.test(T.texto("np-corpo")), T.texto("np-corpo")); eq(T.botoes("np-pe").length, 1);
    T = await abre("#tempo?u=1&det=PL1~INV_3", {"normalizacoes/pocket": ocorrencias(false, [])}); await T.espera(200);      // o COS não leu a usina
    assert.ok(/Não foi possível conferir se já existe OS deste equipamento\./.test(T.texto("np-corpo")), T.texto("np-corpo"));
  },
  async "a estação procura a OS dela antes de oferecer outra"() {
    var x = [], v = [], i, ruim, de = {por_usina: {"Serra Um": {cadastrada: true, os: []}}, ok: true};
    for (i = 330; i <= 640; i += 10) { x.push(("0" + Math.floor(i / 60)).slice(-2) + ":" + ("0" + i % 60).slice(-2)); v.push(500); }
    ruim = {rows: [{usina: "Serra Um", plant_id: "PL1", etm_est: "ESTM", sem_dados: false, severidade: 1, sensores: {}, ultima_leitura: HOJE + " 10:40", spark: {labels: x, poa: v, ghi: v, poari: []}, flags: [{t: "GHI > POA", tipo: "warn", sensor: "POA", info: "72% do tempo"}]}]};
    async function botao(resposta) { var T = await abre("#tempo?u=1&aba=etm", {"/api/sunop/etm/analise": ruim, "/api/etm/os": resposta}); await T.espera(250); return [T.botoes("np-corpo").filter(function (b) { return /OS/.test(b); }).join(), /Não foi possível conferir/.test(T.texto("np-corpo"))]; }
    eq(await botao(de), ["Criar OS da estação", false]);
    eq(await botao({ok: true, por_usina: {"Serra Um": {cadastrada: true, os: [{folio: 21001, criada: "2026-12-01"}, {folio: 23055, criada: "2026-12-26", status: "Em andamento"}]}}}), ["Abrir a OS 23055", false]);
    eq(await botao(erro(503)), ["Criar OS da estação", true]); eq(await botao({ok: true, por_usina: {"Serra Um": {cadastrada: false, os: []}}}), ["Criar OS da estação", true]);
    // a volta da ficha cai no botão, que só entra na tela depois da conferência
    var T = await abre("#tempo?u=1&aba=etm", {"/api/sunop/etm/analise": ruim, "/api/etm/os": de}); await T.espera(250);
    T.W.scrollTo = function (a, y) { T.W.scrollY = Math.min(y, T.botoes("np-corpo").indexOf("Criar OS da estação") < 0 ? 228 : 312); };
    T.W.scrollTo(0, 312); await T.tocar("Criar OS da estação", "np-corpo"); await T.espera(200); await T.voltar(); await T.espera(250); eq([T.hash(), T.W.scrollY], ["#tempo?u=1&aba=etm", 312]);
  },
  async "o supervisório fora do ar não vira usina sem trackers"() {
    var vazia = {tem_trackers: false, total: 0, trackers: []}, T = await abre("#tempo?u=1&aba=trackers", {"/api/sunop/trackers/PL1": vazia, "/api/sala/scada": erro(502)}); await T.espera(200);
    assert.ok(!/Não tem|Sem trackers/.test(T.texto("np-corpo")), T.texto("np-corpo")); assert.ok(T.botoes("np-corpo").indexOf("Tentar de novo") >= 0, T.botoes("np-corpo").join());
    T = await abre("#tempo?u=1&aba=trackers", {"/api/sunop/trackers/PL1": vazia}); await T.espera(200); assert.ok(/Sem trackers no tempo real desta usina\./.test(T.texto("np-corpo")), T.texto("np-corpo"));
    eq(T.pedidos("/api/sala/scada").length, 1);                                                                       // os trackers e a estação saem do mesmo pedido
  },
  async "cada aba diz o que não veio, e o Atualizar pede também o pedido repartido"() {
    var vazia = {tem_trackers: false, total: 0, trackers: []}, T = await abre("#tempo?u=1&aba=trackers", {"/api/sunop/trackers/PL1": vazia, "/api/sala/scada": erro(502)}); await T.espera(200);
    assert.ok(/A leitura dos trackers não veio/.test(T.texto("np-corpo")) && !/da estação/.test(T.texto("np-corpo")), T.texto("np-corpo"));
    T.NP.vai({a: "tempo", u: "1", aba: "etm"}); await T.espera(200); assert.ok(/A leitura da estação não veio/.test(T.texto("np-corpo")) && !/dos trackers/.test(T.texto("np-corpo")), T.texto("np-corpo"));
    T = await abre("#tempo?u=1&aba=etm", {"/api/sala/scada": {trackers: null, quando: "10:42", estacoes: [{nome: "1", poa: 800, ghi: 700}]}}); await T.espera(200);
    eq(T.pedidos("/api/sala/scada").length, 1); await T.tocar("Atualizar", "np-corpo"); await T.espera(100); eq(T.pedidos("/api/sala/scada").length, 2);
  },
  async "a usina aberta antes do sol é julgada de novo no primeiro Atualizar da manhã"() {
    var dia = false, n = 0, velha = hora(0) + ":00", T = await abre("#tempo?u=1", {
      "sala-de-controle/pocket": function () { return {lido: "10:40", montagem: "10:30", aviso: "", contagens: {alerta: 0, sem_sol: 1, ok: 0}, sem_ligacao: [], usinas: [{id: "1", nome: "Serra Um", st: dia ? "critico" : "sem_sol", texto: "", plantas: [{f: "athon", pid: "PL1", u: "Serra Um"}]}]}; },
      // de manhã a SunOp ainda entrega a cópia da madrugada, e só o pedido seguinte traz a nova
      "/api/sunop/plant/": function () { var nova = dia && ++n > 1; return {fonte_strings: "SunOp", cache_ts: nova ? hora(-90) + ":00" : velha, inversores: [1, 3].map(function (k) { return Object.assign(inversor(k, 0), nova ? {} : {active_power: 0, strings: []}); })}; }}, {minuto: 400, pressa: 10});
    await T.espera(200); assert.ok(/Sem sol/.test(T.texto("np-corpo")), T.texto("np-corpo"));
    dia = true; T.NP.minutoDeHoje = function () { return 490; }; T.adiantar(5400000); await T.tocar("Atualizar", "np-corpo"); await T.espera(700);
    eq(n, 2); assert.ok(/Com alerta/.test(T.texto("np-corpo")) && !/Sem sol/.test(T.texto("np-corpo")), T.texto("np-corpo"));
  },
  async "quem usa o teclado não perde o lugar ao pedir mais nem ao voltar ao início"() {
    var T = await abre("#ocorrencias?aba=normalizadas", {"normalizacoes/pocket": paginas(function () { return [1, 2, 3, 4]; })});
    await T.tocar("Mostrar mais", "np-corpo"); await T.espera(100); eq(T.doc.activeElement.getAttribute("href"), "#ocorrencias?aba=normalizadas&det=n3");
    await T.voltar(); T.NP.vai({a: "inicio"}); await T.espera(100); eq(T.doc.activeElement.getAttribute("data-area"), "ocorrencias");
    function ronda(n) { return {id: "r" + n, usina: "Serra Um", data: HOJE, ini: "0" + n + ":00", fim: "09:00", tecnico: "Técnico Exemplo", nota: 90, tom: "ok"}; }
    T = await abre("#rondas", {"/t/campo/rondas/pocket?": function (op, q) { var d = +(q.get("dias") || 7); return {dias: d, filtro: "", ultimas: [1, 2, 3].slice(0, d > 7 ? 3 : 1).map(ronda), sem_ronda: [], lido: "10:40"}; }});
    await T.tocar("Ver os últimos 30 dias", "np-corpo"); await T.espera(100); eq(T.doc.activeElement.getAttribute("href"), "#rondas?det=r2");
  },
  async "a cópia velha da SunOp espera a nova chegar"() {
    var n = 0, T = await abre("#tempo?u=1&aba=inversores", {"/api/sunop/plant/": function () { n++; return {fonte_strings: "SunOp", cache_ts: hora(n > 1 ? 0 : 95) + ":00", inversores: [Object.assign(inversor(1, 8), {active_power: n > 1 ? 90 : 12})]}; }});
    assert.ok(!/kW/.test(T.texto("np-corpo")), T.texto("np-corpo")); await T.espera(3200); eq(n, 2); assert.ok(/90/.test(T.texto("np-corpo")), T.texto("np-corpo"));
  },
  async "a usina da SunOp pausada diz a pausa e não acusa inversor nenhum"() {
    var frase = "SunOp pausada (domingo), última leitura 26/12 23:38", T = await abre("#tempo?u=1", {
      "sala-de-controle/pocket": {lido: "10:40", montagem: "10:30", aviso: "", contagens: {alerta: 0, sem_sol: 0, ok: 0}, sem_ligacao: [], usinas: [{id: "1", nome: "Serra Um", st: "sem_comm", pausada: true, texto: frase, plantas: [{f: "athon", pid: "PL1", u: "Serra Um"}]}]},
      "/api/sunop/plant/": {fonte_strings: "SunOp", cache_ts: "19:30:00", idade_s: 54600, retido: true, erro_releitura: "SunOp pausada (domingo)", inversores: [1, 3].map(function (k) { return Object.assign(inversor(k, 0), {active_power: 0, strings_ativas: 0, diferenca: -4, ultima_leitura: "2026-12-26 19:28"}); })}}), v;
    await T.espera(200); v = T.texto("np-corpo"); assert.ok(v.indexOf(frase) >= 0 && /Sem leitura/.test(v) && !/Com alerta|sem corrente|Sem geração/.test(v), v); eq(T.pedidos("/api/sunop/plant/").length, 1);
  },
  async "o cartão da entrada não mostra o número de outra usina"() {
    var T = await abre("#inicio?u=1", {"normalizacoes/pocket": function (op, q) { return new Promise(function (r) { setTimeout(r, q.get("usina") === "2" ? 300 : 1, ocorrencias(true, [{}, {}].slice(0, q.get("usina") === "2" ? 1 : 2))); }); }}, {sessao: {"nexus.pocket.aberto": "1"}});
    function v() { return T.no("np-cartoes").querySelector('[data-area="ocorrencias"]').querySelector(".np-v").textContent; }
    await T.espera(200); eq(v(), "2"); T.NP.vai({a: "inicio", u: "2"}); await T.espera(100); eq(v(), ""); await T.espera(350); eq(v(), "1");
  },
  async "trocar o dia não joga a tela ao topo nem perde a seta"() {
    var T = await abre("#tempo?u=1&det=PL1~INV_3"); await T.espera(200); T.W.scrollTo(0, 130); await T.tocar("Dia anterior", "np-corpo"); await T.espera(100);
    eq([/dia=/.test(T.hash()), T.W.scrollY, T.doc.activeElement.getAttribute("aria-label")], [true, 130, "Dia anterior"]);
    T.NP.vai({a: "tempo", u: "1"}); await T.espera(); eq(T.W.scrollY, 0);
  },
  async "sem internet, a lista que estava na tela fica"() {
    var caiu = false, rede = function (d) { return function () { return caiu ? Promise.reject(new TypeError("Failed to fetch")) : d; }; };
    var T = await abre("#ocorrencias", {"normalizacoes/pocket": rede(ocorrencias(true, [{registro: "1", usina: "Serra Um", falha: "Usina parada", quando: "Hoje, 08:00", tempo: "2 h"}]))});
    assert.ok(/Usina parada/.test(T.texto("np-corpo"))); caiu = true; await T.tocar("Atualizar", "np-corpo"); await T.espera(100);
    assert.ok(/Usina parada/.test(T.texto("np-corpo")) && /Sem internet agora\. Estes são os dados de antes\./.test(T.texto("np-corpo")), T.texto("np-corpo")); eq(T.doc.activeElement.textContent, "Atualizar");
    caiu = false; T = await abre("#rondas", {"/t/campo/rondas/pocket?": rede({dias: 7, filtro: "", ultimas: [{id: "r1", usina: "Serra Um", data: HOJE, ini: "08:00", fim: "09:00", tecnico: "Técnico Exemplo", nota: 90, tom: "ok"}], sem_ronda: [], lido: "10:40"})});
    caiu = true; await T.tocar("Ver os últimos 30 dias", "np-corpo"); await T.espera(100); assert.ok(/Serra Um/.test(T.texto("np-corpo")), T.texto("np-corpo")); eq(T.botoes("np-corpo"), ["Sem internet agora. Ver os últimos 30 dias"]);
    caiu = false; await T.tocar("Ver os últimos 30 dias", "np-corpo"); await T.espera(100); eq(T.pedidos("dias=30").length, 2); eq(T.botoes("np-corpo"), []);
  },
  async "o Histórico da usina sem ligação com o Fracttal diz que é de todas"() {
    var T = await abre("#os?u=3&aba=hist"); await T.espera(150); assert.ok(/De todas as usinas: Monte Três não está na lista do Fracttal\./.test(T.texto("pk-corpo")), T.texto("pk-corpo"));
  },
  async "a OS que fica pronta com a pessoa em outra tela espera por ela com o número"() {
    var solta, T = await abre("#tempo?u=1", {"/api/performance/criar": function () { return new Promise(function (r) { solta = function () { r({ok: true, mensagem: "OS 23100 criada.", folios: ["23100"]}); }; }); }});
    T.NP.criarOs(doInversor(3)); await T.espera(200); await preencher(T); await T.tocar("Criar OS", "pk-pe"); await T.espera();
    T.NP.vai({a: "tempo", u: "1"}); await T.espera(100); T.NP.criarOs(doInversor(2)); await T.espera(200);                    // pede outra com a primeira ainda saindo
    assert.ok(/Criando no Fracttal/.test(T.texto("pk-corpo")), T.texto("pk-corpo")); eq(T.texto("pk-folha"), ""); T.NP.vai({a: "tempo", u: "1"}); await T.espera(); solta(); await T.espera(100);
    T.NP.vai({a: "os", u: "2"}); await T.espera(200); assert.ok(/OS 23100/.test(T.texto("pk-corpo")), T.texto("pk-corpo")); eq(T.pedidos("/api/performance/criar").length, 1);
    T.NP.vai({a: "tempo", u: "1"}); await T.espera(100); T.NP.vai({a: "os", u: "2"}); await T.espera(200); assert.ok(!/23100/.test(T.texto("pk-corpo")), T.texto("pk-corpo"));      // vista uma vez, dá lugar a outra
  },
  async "o voltar não sobra depois da pergunta nem da IA que terminou longe"() {
    var solta, T = await abre("#tempo?u=1", {"solic/ia/preencher": function () { return new Promise(function (r) { solta = function () { r({ok: true, avisos: [], perguntas: [], usina: longa(1), titulo: "Trocar o conector", descricao: "", tema: "", pop: null, subtarefas: [], responsavel_escolhido: null}); }; }); }}), n;
    T.NP.criarOs(doInversor(3)); await T.espera(200); await preencher(T); T.NP.vai({a: "rondas", u: "2", det: "r2"}); await T.espera(150); await T.tocar("Criar OS nesta usina", "np-pe"); await T.espera(150);
    await T.tocar("Continuar a que estava", "pk-folha"); await T.espera(150); eq(T.ficha().Ativo, "Inversor 1.3");
    await T.voltar(); await T.espera(); eq(T.hash(), "#rondas?u=2&det=r2");
    T.NP.vai({a: "os", u: "1", aba: "solic"}); await T.espera(150); n = T.no("pk-corpo").querySelector("textarea"); n.value = "trocar o conector"; await T.toque(n); n.dispatchEvent({type: "input", bubbles: true}); await T.tocar("Preencher com IA", "pk-corpo");
    T.NP.vai({a: "ocorrencias", u: "1"}); await T.espera(100); n = T.W.history.length; solta(); await T.espera(100); eq([T.W.history.length, T.hash()], [n, "#ocorrencias?u=1"]);
  },
  async "o link de uma opção que o acesso não dá abre o início"() {
    var T = await abre("#tempo?u=1", null, {areas: ["rondas", "os"], sessao: {"nexus.pocket.aberto": "1"}});
    eq([T.doc.documentElement.classList.contains("np-casa"), T.no("np-cartoes").children.map(function (x) { return x.getAttribute("data-area"); })], [true, ["rondas", "os"]]);
  },
  async "o toque que pula a abertura não aciona o que está debaixo do dedo"() {
    var T = await abre("#inicio"), c = T.no("np-cartoes").querySelector('[data-area="rondas"]'); await T.toque(c); eq(T.hash(), "#inicio"); await T.toque(c); eq(T.hash(), "#rondas");
    // os cartões subindo: o que ainda não apareceu não abre, e o que já se vê abre no primeiro toque
    async function subindo() { T = await abre("#inicio", null, {pressa: 10}); for (var i = 0; i < 60 && !T.doc.documentElement.classList.contains("np-montando"); i++) await T.espera(10); eq(T.doc.documentElement.classList.contains("np-montando"), true); return T.no("np-cartoes").querySelector('[data-area="rondas"]'); }
    c = await subindo(); c.opaco = "0"; await T.toque(c); eq(T.hash(), "#inicio"); c = await subindo(); await T.toque(c); eq(T.hash(), "#rondas");
    // o dedo no vão: o clique dele cai no cartão que acabou de chegar ali
    function evento(tipo) { return {type: tipo, bubbles: true, preventDefault: function () { this.defaultPrevented = true; }, stopPropagation: function () { this.parou = true; }}; }
    c = await subindo(); T.no("np-cartoes").dispatchEvent(evento("pointerdown")); eq(c.dispatchEvent(evento("click")), false);
  },
  async "sem o arquivo da letra a abertura segue"() {
    var T = await abre("#inicio", null, {fontes: {load: function () { return Promise.reject(new Error("a rede caiu")); }, ready: Promise.resolve()}, pressa: 10}); await T.espera(400);
    eq(["np-abrindo", "np-montando"].filter(function (k) { return T.doc.documentElement.classList.contains(k); }), []);
  },
  async "o pop-up de login não fica atrás da folha nem da foto"() {
    var T = await abre("#ocorrencias", null, {reentrar: function () { return Promise.resolve(true); }});
    await T.toque(T.no("np-qual")); eq(!!T.no("np-folha").open, true); eq(await T.W.nexusReentrar({tipo: "nexus"}), true); eq([!!T.no("np-folha").open, T.W.esqueceu], [false, true]);
    T.NP.ampliar([{tela: "/a.jpg", legenda: "Foto"}], 0); await T.W.nexusReentrar({tipo: "nexus"}); eq(T.doc.querySelectorAll("dialog[open]").length, 0);
    // a do OS Creator, em que a pessoa escrevia, sai da frente e volta com o texto, entre ela ou não
    var durante = null; T = await abre("#tempo?u=1", null, {reentrar: function () { durante = T.doc.querySelectorAll("dialog[open]").length; return Promise.resolve(false); }});
    T.NP.criarOs(doInversor(3)); await T.espera(200); await T.tocar("Observação", "pk-corpo"); T.no("pk-folha").querySelector("textarea").value = "conferir o cabo"; await T.W.nexusReentrar({tipo: "nexus"});
    eq([durante, !!T.no("pk-folha").open, T.no("pk-folha").querySelector("textarea").value], [0, true, "conferir o cabo"]);
  },
  async "o login aberto por cima não perde o foco para a linha de trás"() {
    var campo, T = await abre("#tempo?u=1", null, {reentrar: function () { var f = T.doc.createElement("div"); f.className = "nx-reentrar"; f.appendChild(campo = T.doc.createElement("input")); T.doc.body.appendChild(f); campo.focus(); return new Promise(function () {}); }});
    T.NP.criarOs(doInversor(3)); await T.espera(200); T.no("pk-corpo").querySelectorAll("[data-campo]").filter(function (x) { return /Observa/.test(x.textContent); })[0].dispatchEvent({type: "focusin", bubbles: true});
    await T.tocar("Observação", "pk-corpo"); T.W.nexusReentrar({tipo: "nexus"}); await T.espera(100); eq(T.doc.activeElement === campo, true);
  },
  async "no OS Creator, a sessão encerrada pede o login e não vira falta de internet"() {
    var dentro = false, tipos = [], fora = function (d) { return function () { return dentro ? d : erro(0); }; }, entrar = function (o) { tipos.push(o.tipo); return Promise.resolve(dentro = true); };
    var T = await abre("#os?aba=os", {"pocket/inicio": fora(INICIO)}, {reentrar: entrar}); await T.espera(200); eq([tipos, T.botoes("pk-corpo").pop()], [["nexus"], "Preencher à mão"]);
    // quem fecha o login fica com o botão dele, e com a barra para ir a outra opção
    var quer = false; tipos = []; dentro = false; T = await abre("#os?aba=os", {"pocket/inicio": fora(INICIO)}, {reentrar: function (o) { tipos.push(o.tipo); return Promise.resolve(dentro = quer); }}); await T.espera(200);
    assert.ok(/Entrar no Fracttal/.test(T.texto("pk-corpo")), T.texto("pk-corpo")); quer = true; await T.tocar("Entrar no Fracttal", "pk-corpo"); await T.espera(200); eq([tipos, T.botoes("pk-corpo").pop()], [["nexus", "nexus"], "Preencher à mão"]);
    T = await abre("#tempo?u=1", {"/api/performance/criar": function () { return erro(0); }}, {reentrar: function () { return Promise.resolve(false); }}); T.NP.criarOs(doInversor(3)); await T.espera(200); await preencher(T); eq(T.no("np-barra").hidden, true);
    await T.tocar("Criar OS", "pk-pe"); await T.espera(150); eq([/Entrar no Fracttal/.test(T.texto("pk-corpo")), T.no("np-barra").hidden], [true, false]);
    // no meio do uso, a leitura segue sozinha depois do login
    tipos = []; dentro = false; T = await abre("#os?aba=hist", {"/os/api/pocket/solicitacoes": fora({linhas: [], total: 0, paginas: 0, por_pagina: 20, dias: 30, erro: ""})}, {reentrar: entrar}); await T.espera(200);
    eq(tipos, ["nexus"]); assert.ok(!/internet/.test(T.texto("pk-corpo")), T.texto("pk-corpo"));
  },
  async "quem fechou o login e entra depois recebe a lista de usinas"() {
    var dentro = false, T = await abre("#ocorrencias?u=1", {"/dados/usinas": function () { return dentro ? {ok: true, sem_os: false, usinas: [{id: "1", nome: "Serra Um", cliente: "Alfa", outros: [], os: [longa(1)]}]} : erro(0); }}, {pressa: 20, reentrar: function () { return Promise.resolve(dentro); }});
    await T.espera(200); eq(T.no("np-nome").textContent, "Carregando"); await T.W.nexusReentrar({tipo: "nexus"}); await T.espera(100); eq(T.no("np-nome").textContent, "Carregando");
    dentro = true; await T.W.nexusReentrar({tipo: "nexus"}); await T.espera(100); eq(T.no("np-nome").textContent, "Serra Um");
  },
  async "de volta do segundo plano, o que venceu é lido de novo sem tirar a pessoa do lugar"() {
    var n = 0, T = await abre("#ocorrencias", {"normalizacoes/pocket": function () { n++; return ocorrencias(true, [{registro: "1", usina: "Serra Um", falha: n > 1 ? "Inversor parado" : "Usina parada", quando: "Hoje, 08:00", tempo: "2 h"}]); }});
    T.W.scrollTo(0, 90); await T.outroApp(20000); eq(n, 1); await T.outroApp(300000); eq([n, T.W.scrollY], [2, 90]); assert.ok(/Inversor parado/.test(T.texto("np-corpo")), T.texto("np-corpo"));
    T = await abre("#inicio", null, {sessao: {"nexus.pocket.aberto": "1"}}); n = T.pedidos("/t/campo/rondas/pocket?").length; await T.outroApp(600000); eq(T.pedidos("/t/campo/rondas/pocket?").length, n + 1);
    // virou o dia: o "Hoje" da curva é outro
    T = await abre("#tempo?u=1&aba=trackers"); T.NP.vai({a: "tempo", u: "1", aba: "trackers", det: "PL1~TRK15"}); await T.espera(200); n = T.pedidos("/chart?ini=").length; assert.ok(n > 0); await T.outroApp(86400000); await T.espera(100);
    n = T.pedidos("/chart?ini=").slice(n); eq(n.length, 1); assert.ok(n[0].rota.indexOf(T.NP.hoje()) > 0 && T.NP.hoje() !== HOJE, n[0].rota);
    assert.ok(T.texto("np-corpo").indexOf(T.NP.diaPorExtenso(T.NP.hoje())) >= 0, T.texto("np-corpo"));
  },
  async "a lista de usinas que falhou é pedida de novo, e a vencida segue na folha"() {
    var n = 0, fora = null, lista = {ok: true, sem_os: false, usinas: [{id: "1", nome: "Serra Um", cliente: "Alfa", outros: [], os: [longa(1)]}]};
    var T = await abre("#inicio?u=1", {"/dados/usinas": function () { n++; return n < 2 ? erro(503) : fora || lista; }}, {sessao: {"nexus.pocket.aberto": "1"}, pressa: 20}); await T.espera(300); eq([n, T.no("np-nome").textContent], [2, "Serra Um"]);
    fora = new TypeError("Failed to fetch"); T.adiantar(3600000); await T.toque(T.no("np-qual")); await T.espera(100); eq(n, 3); eq(T.no("np-folha").querySelectorAll("li b").map(function (x) { return x.textContent; }), ["Serra Um"]);
    T = await abre("#inicio", {"/dados/usinas": function () { n++; return erro(403); }}, {sessao: {"nexus.pocket.aberto": "1"}, pressa: 20}); n = 0; await T.espera(400); eq(n, 0);      // recusada: insistir não muda nada
    T = await abre("#inicio", {"/dados/usinas": function () { n++; return erro(0); }}, {sessao: {"nexus.pocket.aberto": "1"}, pressa: 20, reentrar: function () { return Promise.resolve(false); }}); n = 0; await T.espera(400); eq(n, 0);      // a sessão encerrada: o login que a pessoa fechou não volta sozinho
  },
  async "a foto nova não vem com a legenda dela por cima da anterior"() {
    var T = await abre("#rondas"), img, tirou = 0; T.NP.ampliar([{tela: "/1.jpg", legenda: "Cabine"}, {tela: "/2.jpg", legenda: "Portão"}], 0); img = T.doc.querySelector(".np-foto").querySelector("img");
    img.removeAttribute = function (k) { if (k === "src") tirou++; }; await T.tocar("Próxima foto"); eq([tirou, img.getAttribute("src"), img.alt], [1, "/2.jpg", "Portão"]);
  },
  async "o voltar com a folha, a foto ou o Falar aberto fecha só a janela"() {
    var T = await abre("#tempo?u=1", null, {fala: class { start() {} stop() {} abort() {} }}), passos; T.NP.vai({a: "ocorrencias", u: "1"}); await T.espera(100);
    async function some(abrir) { abrir(); await T.espera(); eq(T.doc.querySelectorAll("dialog[open]").length, 1); await T.voltar(); eq([T.hash(), T.doc.querySelectorAll("dialog[open]").length], ["#ocorrencias?u=1", 0]); }
    await some(function () { T.no("np-qual").click(); }); await some(function () { T.no("np-falar").click(); eq(!!T.no("np-ouve").open, true); }); await some(function () { T.NP.ampliar([{tela: "/1.jpg", legenda: "Cabine"}], 0); });
    // fechada pelo X não sobra passo, e a usina escolhida entra no lugar dele
    await T.toque(T.no("np-qual")); await T.tocar("Fechar", "np-folha"); eq(T.W.history.state, null); passos = T.W.history.length;
    await T.toque(T.no("np-qual")); await T.tocar("Vale Dois", "np-folha"); await T.espera(100); eq([T.hash(), T.W.history.length], ["#ocorrencias?u=2", passos]); await T.voltar(); eq(T.hash(), "#ocorrencias?u=1"); await T.voltar(); eq(T.hash(), "#tempo?u=1");
  },
  async "tirar a usina é voltar à lista de onde ela veio, no mesmo ponto e sem passo repetido"() {
    async function tira(T) { await T.toque(T.no("np-tirar")); await T.espera(); }
    var T = await abre("#ocorrencias"), n; T.W.scrollTo(0, 900);
    for (n = 1; n < 4; n++) { T.NP.vai({a: "ocorrencias", u: String(n)}); await T.espera(100); eq([T.W.scrollY, T.passos().length], [0, 2]); await tira(T); eq([T.hash(), T.W.scrollY, T.passos().length], ["#ocorrencias", 900, 1]); }
    // no tempo real a aba é da usina, e a lista não tem aba: o X da aba Trackers também é o voltar
    T = await abre("#tempo"); T.W.scrollTo(0, 700); T.NP.vai({a: "tempo", u: "1"}); await T.espera(100); await T.tocar("Trackers", "np-corpo"); eq(T.hash(), "#tempo?u=1&aba=trackers"); await tira(T); eq([T.hash(), T.W.scrollY, T.passos().length], ["#tempo", 700, 1]);
    // com o mês trocado lá dentro, a lista do X é outra: ela entra no lugar, e o voltar acha a do mês atual onde ela ficou
    T = await abre("#analise"); T.W.scrollTo(0, 900); T.NP.vai({a: "analise", u: "1"}); await T.espera(100); T.NP.trocar({a: "analise", u: "1", mes: "2026-11"}); await T.espera(100); await tira(T); eq([T.hash(), T.passos().length], ["#analise?mes=2026-11", 2]);
    T.W.scrollTo(0, 200); await T.voltar(); eq([T.hash(), T.W.scrollY], ["#analise", 900]);
    // no início, aberto sem nada no endereço, idem
    T = await abre("", null, {sessao: {"nexus.pocket.aberto": "1"}}); T.NP.vai({a: "inicio", u: "2"}); await T.espera(100); eq(T.no("np-nome").textContent, "Vale Dois"); await tira(T); eq([T.hash(), T.no("np-nome").textContent, T.passos().length], ["", "Escolher a usina", 1]);
    // quem chegou direto na usina não tem lista atrás: ela entra no lugar
    T = await abre("#ocorrencias?u=1&aba=normalizadas"); await tira(T); eq([T.hash(), T.passos().length], ["#ocorrencias?aba=normalizadas", 1]);
    // nem a que ela já viu e de que voltou: o passo não existe mais, e o X sairia do Pocket
    T = await abre("#tempo?u=1"); T.NP.vai({a: "tempo"}); await T.espera(100); await T.voltar(); eq(T.hash(), "#tempo?u=1"); await tira(T); eq([T.hash(), T.passos().length], ["#tempo", 1]);
  },
  async "tocar na opção acesa da barra volta ao começo dela sem empilhar"() {
    function opcao(T, id) { return T.doc.querySelector("[data-area=" + id + "]"); }
    var T = await abre("#os?u=1&aba=hist"); await T.toque(opcao(T, "os")); eq([T.hash(), T.passos().length], ["#os?u=1", 1]);
    // e a opção apagada empilha: a tela nova abre no alto, e o voltar acha a de antes onde estava
    T = await abre("#tempo"); T.W.scrollTo(0, 500); await T.toque(opcao(T, "rondas")); T.W.scrollTo(0, 700); await T.toque(opcao(T, "tempo")); eq([T.hash(), T.W.scrollY, T.passos().length], ["#tempo", 0, 3]);
    await T.voltar(); eq([T.hash(), T.W.scrollY], ["#rondas", 700]); await T.toque(opcao(T, "tempo")); eq([T.hash(), T.W.scrollY, T.passos().length], ["#tempo", 0, 3]);
    await T.voltar(); await T.voltar(); eq([T.hash(), T.W.scrollY], ["#tempo", 500]);      // cada passo guarda o seu lugar, também quando o endereço se repete
  },
  async "o voltar fecha o Menu, que cobria a tela de trás"() {
    var T = await abre("#tempo"); T.NP.vai({a: "rondas"}); await T.espera(100); T.no("abre-menu").checked = true; await T.voltar(); eq([T.hash(), T.no("abre-menu").checked], ["#tempo", false]);
  },
  async "recarregar com a janela aberta não deixa um passo morto no histórico"() {
    var T = await abre("#tempo"), n; T.NP.vai({a: "ocorrencias"}); await T.espera(100); n = T.passos().length; await T.toque(T.no("np-qual")); eq(T.passos().length, n + 1);
    T = await abre("", null, {passos: T.passos()}); eq([T.hash(), T.passos().length, T.W.history.state], ["#ocorrencias", n, null]); await T.voltar(); eq(T.hash(), "#tempo");
  },
  async "a página que o celular descarregou volta sabendo o que há atrás dela"() {
    var guarda = {}, T; function x() { return T.toque(T.no("np-tirar")); } function onde() { return [T.hash(), T.W.scrollY, T.passos().length]; }
    async function recarrega(semAviso) { if (!semAviso) { T.doc.hidden = true; T.doc.dispatchEvent(new P.Evento("visibilitychange")); } T = await abre(T.hash(), null, {sessao: guarda, passos: T.passos()}); }
    T = await abre("#rondas", null, {sessao: guarda}); T.NP.vai({a: "tempo"}); await T.espera(100); T.W.scrollTo(0, 900); T.NP.vai({a: "tempo", u: "1"}); await T.espera(100); T.W.scrollTo(0, 300);
    await recarrega(); eq(onde(), ["#tempo?u=1", 300, 3]);                         // no ponto em que a pessoa estava
    await x(); eq(onde(), ["#tempo", 900, 2]); await T.voltar(); eq(T.hash(), "#rondas");
    // a seta do inversor, idem: um passo só
    T.NP.vai({a: "tempo", u: "1"}); await T.espera(100); T.NP.vai({a: "tempo", u: "1", det: "PL1~INV_3"}); await T.espera(100); await recarrega(true); await T.toque(T.no("np-voltar")); eq([T.hash(), T.passos().length], ["#tempo?u=1", 2]);
    await T.voltar(); eq(T.hash(), "#rondas");                                     // (true: a que caiu sem avisar)
    // quem abre o Pocket de novo por um link, na mesma aba, não herda o caminho da vez anterior: o X sairia do Pocket
    T.NP.vai({a: "tempo"}); await T.espera(100); T.NP.vai({a: "tempo", u: "1"}); await T.espera(100); T = await abre("#tempo?u=1", null, {sessao: guarda}); await x(); eq([T.hash(), T.passos().length], ["#tempo", 1]);
  },
  async "o avançar do navegador é ida, e a lista de trás segue no ponto dela"() {
    var T = await abre("#tempo"); T.W.scrollTo(0, 900); T.NP.vai({a: "tempo", u: "1"}); await T.espera(100); T.NP.vai({a: "tempo", u: "1", det: "PL1~INV_3"}); await T.espera(100);
    await T.voltar(); await T.voltar(); eq([T.hash(), T.W.scrollY], ["#tempo", 900]); await T.avancar(); await T.avancar(); eq(T.NP.R.det, "PL1~INV_3");
    await T.toque(T.no("np-voltar")); eq([T.hash(), T.passos().length], ["#tempo?u=1", 2]); await T.toque(T.no("np-tirar")); eq([T.hash(), T.W.scrollY, T.passos().length], ["#tempo", 900, 1]);
  },
  async "quem tem uma opção só abre direto nela, e o X da usina é o voltar"() {
    var T = await abre("", null, {areas: ["tempo"]}); T.W.scrollTo(0, 600); T.NP.vai({a: "tempo", u: "1"}); await T.espera(100); await T.toque(T.no("np-tirar")); eq([T.hash(), T.W.scrollY, T.passos().length], ["", 600, 1]);
    // e dizer "todas as usinas" no início aberto pelo menu não empilha o início sobre ele
    T = await abre("", null, {sessao: {"nexus.pocket.aberto": "1"}}); T.NP.vai({a: "inicio"}); await T.espera(100); eq(T.passos().length, 1);
  },
  async "o segundo toque de quem fecha uma janela não cai no que estava atrás dela"() {
    var T = await abre("#ocorrencias"), raiz = T.doc.documentElement; function surda() { return raiz.classList.contains("np-fechou"); }
    await T.toque(T.no("np-qual")); eq(surda(), false); await T.tocar("Vale Dois", "np-folha"); eq([T.hash(), surda()], ["#ocorrencias?u=2", true]); await T.espera(420); eq(surda(), false);
    // vale também para a folha do OS Creator, que é onde estava o Criar OS
    T.NP.vai({a: "os", u: "1", aba: "os"}); await T.espera(150); await T.tocar("Preencher à mão", "pk-corpo"); await T.tocar("Responsável", "pk-corpo"); raiz = T.doc.documentElement; await T.tocar("Técnico Exemplo", "pk-folha"); eq(surda(), true);
    // e já no clique que fecha, sem esperar o aviso da janela: com o celular ocupado, os dois toques no Pronto chegam juntos
    await T.espera(420); await T.tocar("Observação", "pk-corpo"); eq(surda(), false);
    T.no("pk-folha").querySelectorAll("button").filter(function (b) { return /Pronto/.test(b.textContent); })[0].click(); eq(surda(), true); await T.espera(420);
    // e para o cartão da OS, que não é um dialog: no Histórico, o segundo toque no X abria a OS da linha de trás
    var fecha; T = await abre("#os?aba=hist", {"pocket/historico": {linhas: [{id: 5, folio: "23100", status: "Em Processo", tom: "info", data: "27/12/2026 08:00", ativo: "Inversor 1.3", usina: "Serra Um", descricao: "x"}], total: 1, paginas: 1, por_pagina: 20, dias: 30, erro: ""}});
    raiz = T.doc.documentElement; T.W.NexusOsCard.abrir = function (id, o) { fecha = o.aoFechar; }; T.W.NexusOsCard.abrirFolio = function (folio, o) { fecha = o.aoFechar; };
    await T.tocar("OS", "pk-corpo"); await T.espera(100); await T.tocar("OS 23100", "pk-corpo"); eq(surda(), false); fecha(false); eq(surda(), true); await T.espera(420); eq(surda(), false);
    T.NP.abrirOs("23100"); eq(surda(), false); fecha(false); eq(surda(), true);
    // e para o nome do topo: o segundo toque, já no início do Pocket, saía para o Início do Nexus
    T = await abre("#tempo?u=1"); raiz = T.doc.documentElement; eq(surda(), false); await T.toque(T.doc.querySelector(".marca")); eq([T.hash(), surda()], ["#inicio?u=1", true]);
    // e para a linha da lista e o X da usina: dois toques na usina abriam o inversor. A aba e as setas do dia ouvem toques seguidos
    T = await abre("#tempo"); raiz = T.doc.documentElement; await T.espera(100); await T.tocar("Serra Um", "np-corpo"); eq([T.hash(), surda()], ["#tempo?u=1", true]);
    await T.espera(420); await T.tocar("Trackers", "np-corpo"); eq([T.hash(), surda()], ["#tempo?u=1&aba=trackers", false]); await T.toque(T.no("np-tirar")); eq(surda(), true);
    // no celular lento o segundo toque chega depois dos 400 ms, com a hora do dedo: não vale. O de quem tocou depois vale
    T = await abre("#tempo"); await T.espera(100); await T.tocar("Serra Um", "np-corpo"); var hora = T.W.performance.now(); await T.espera(500);
    function chega(quando) { var a = T.no("np-corpo").querySelectorAll("a").filter(function (x) { return /det=/.test(x.getAttribute("href")); })[0]; a.dispatchEvent(new P.Evento("click", {isTrusted: true, timeStamp: quando})) && (T.W.location.hash = a.getAttribute("href")); return T.espera(100); }
    await chega(hora + 200); eq(T.hash(), "#tempo?u=1"); await chega(hora + 500); assert.ok(/det=/.test(T.hash()), T.hash());
  },
  async "o Histórico abre na página em que a pessoa estava, e a busca nova na primeira"() {
    function lista(op, q) { var p = +q.get("pagina"); return {linhas: [{id: p, folio: "2300" + p, situacao: "Em análise", status: "Em processo", tom: "ok", ativo: "Inversor 1.1", usina: "Serra Um", descricao: "Verificar", data: "27/12/2026 10:00"}], total: 60, paginas: 3, por_pagina: 20, dias: 30, erro: ""}; }
    var T = await abre("#os?u=1&aba=hist", {"pocket/historico": lista, "pocket/solicitacoes": lista}, {pressa: 10}), campo;
    function pagina() { return T.feitos.filter(function (x) { return /pocket\/(historico|solicitacoes)/.test(x.rota); }).slice(-1)[0].rota.match(/\/(\w+)\?.*pagina=(\d)/).slice(1).join(" "); }
    async function saiEVolta(r) { T.NP.vai({a: "rondas", u: "1"}); await T.espera(100); if (r) { T.NP.vai(r); await T.espera(100); } else await T.voltar(); }
    eq(pagina(), "solicitacoes 1"); await T.tocar("Próxima página", "pk-corpo"); await T.tocar("Próxima página", "pk-corpo"); eq(pagina(), "solicitacoes 3"); await saiEVolta(); eq(pagina(), "solicitacoes 3");
    campo = T.no("pk-corpo").querySelector("input"); campo.value = "inversor"; campo.oninput ? campo.oninput() : campo.dispatchEvent({type: "input"}); await T.espera(150); eq(pagina(), "solicitacoes 1");
    await T.tocar("Próxima página", "pk-corpo"); await T.tocar("OS", "pk-corpo"); eq(pagina(), "historico 1"); await T.tocar("Próxima página", "pk-corpo"); await saiEVolta({a: "os", u: "2", aba: "hist"}); eq(pagina(), "historico 1");      // outra usina, outra lista
  },
  async "trocar de lista logo depois de digitar a busca não a deixa presa em Buscando"() {
    function lista(op, q) { return {linhas: [{id: 1, folio: "23001", situacao: "Em análise", status: "Em processo", tom: "ok", ativo: "Inversor 1.1", usina: "Serra Um", descricao: "Achou " + q.get("busca"), data: "27/12/2026"}], total: 1, pagina: 1, paginas: 1}; }
    var T = await abre("#os?u=1&aba=hist", {"pocket/historico": lista, "pocket/solicitacoes": lista}, {pressa: 10}), campo = T.no("pk-corpo").querySelector("input"), antes = T.feitos.length;
    campo.value = "inversor"; campo.oninput ? campo.oninput() : campo.dispatchEvent({type: "input"}); await T.tocar("OS", "pk-corpo"); await T.espera(200);
    assert.ok(/Achou inversor/.test(T.texto("pk-corpo")) && !/Buscando/.test(T.texto("pk-corpo")), T.texto("pk-corpo")); eq(T.feitos.length - antes, 1);
  },
  async "os meses passados da Análise são lidos um de cada vez, e só o que está na tela"() {
    var agora = HOJE.slice(0, 7), pedidos = [], solta = {}, T;
    function resposta(m) { return {lido: "10:40", mes: m.slice(5) + "/" + m.slice(0, 4), mes_pedido: m, periodo_disp: null, usinas: [{u: "Usina-" + m, uid: 1, prod: 90, p50: 100, at: 90, pr: 80, meta: 80, disp: null, mwp: 1}]}; }
    T = await abre("#analise", {"/api/analise/usinas": function (op, q) { var m = q.get("mes"); if (m === agora) return resposta(m); pedidos.push(m); return new Promise(function (certo, erra) { solta[m] = function (e) { if (e) erra(e); else certo(resposta(m)); }; }); }}, {pressa: 10});
    var m = [1, 2, 3, 4].map(function (n) { return T.NP.mesMais(agora, -n); }); async function mes(k) { T.NP.trocar({a: "analise", mes: m[k]}); await T.espera(150); }
    await mes(0); eq(pedidos, [m[0]]); await mes(1); await mes(2); eq(pedidos, [m[0]]);
    solta[m[0]](); await T.espera(100); eq(pedidos, [m[0], m[2]]); await mes(3); solta[m[2]](erro(504, "A leitura demorou demais.")); await T.espera(100); eq(pedidos, [m[0], m[2], m[3]]);      // a que falha também dá a vez
    solta[m[3]](); await T.espera(100); assert.ok(T.texto("np-corpo").indexOf("Usina-" + m[3]) >= 0, T.texto("np-corpo")); await mes(0); eq(pedidos.length, 3); assert.ok(T.texto("np-corpo").indexOf("Usina-" + m[0]) >= 0, T.texto("np-corpo"));      // o que já veio não se pede de novo
  },
  async "o número da OS que ninguém viu sobrevive ao recarregar"() {
    var solta, guarda = {}, T = await abre("#tempo?u=1", {"/api/performance/criar": function () { return new Promise(function (r) { solta = function () { r({ok: true, mensagem: "OS 23100 criada.", folios: ["23100"]}); }; }); }}, {sessao: guarda});
    T.NP.criarOs(doInversor(3)); await T.espera(200); await preencher(T); await T.tocar("Criar OS", "pk-pe"); await T.espera(); T.NP.vai({a: "tempo", u: "1"}); await T.espera(100); solta(); await T.espera(100);
    T = await abre("#os?u=1&aba=os", null, {sessao: guarda}); await T.espera(150); assert.ok(/OS 23100/.test(T.texto("pk-corpo")), T.texto("pk-corpo"));
    T = await abre("#os?u=1&aba=os", null, {sessao: guarda}); await T.espera(150); assert.ok(!/23100/.test(T.texto("pk-corpo")), T.texto("pk-corpo"));      // visto, não volta
    // chegou com o celular em outro app, que descarregou a página: ainda não foi visto
    guarda = {}; T = await abre("#tempo?u=1", {"/api/performance/criar": function () { return new Promise(function (r) { solta = function () { r({ok: true, mensagem: "OS 23100 criada.", folios: ["23100"]}); }; }); }}, {sessao: guarda});
    T.NP.criarOs(doInversor(3)); await T.espera(200); await preencher(T); await T.tocar("Criar OS", "pk-pe"); await T.espera(); T.doc.hidden = true; T.doc.dispatchEvent({type: "visibilitychange"}); solta(); await T.espera(100);
    var copia = Object.assign({}, guarda); T.doc.hidden = false; T.doc.dispatchEvent({type: "visibilitychange"});
    T = await abre("#os?u=1&aba=os", null, {sessao: copia}); await T.espera(150); assert.ok(/OS 23100/.test(T.texto("pk-corpo")), T.texto("pk-corpo"));
    T = await abre("#os?u=1&aba=os", null, {sessao: guarda}); await T.espera(150); assert.ok(!/23100/.test(T.texto("pk-corpo")), T.texto("pk-corpo"));      // voltou à tela: visto
  },
  async "a lista que a pessoa abriu inteira continua aberta quando ela volta da ficha"() {
    function usinas() { return {lido: "10:40", montagem: "10:30", aviso: "", contagens: {alerta: 0, sem_sol: 0, ok: 8}, sem_ligacao: [], usinas: [1, 2, 3, 4, 5, 6, 7, 8].map(function (n) { return {id: String(n), nome: "Usina " + n, st: "ok", texto: "", plantas: [{f: "athon", pid: "PL" + n, u: "Usina " + n, st: "ok"}]}; })}; }
    var T = await abre("#tempo", {"sala-de-controle/pocket": usinas}); function quantas() { return idas(T, "#tempo?u=").length; }
    var antes = quantas(); await T.tocar("Mostrar as outras", "np-corpo"); var depois = quantas(); assert.ok(antes < 8 && depois === 8, antes + " " + depois);
    T.NP.vai({a: "tempo", u: "7"}); await T.espera(100); await T.voltar(); eq([T.hash(), quantas()], ["#tempo", 8]);
    // as páginas do COS: a 2ª fica, e a leitura nova traz as duas, sem buraco e sem a que o COS desfez
    var L = [1, 2, 3, 4]; T = await abre("#ocorrencias?aba=normalizadas", {"normalizacoes/pocket": paginas(function () { return L; })});
    await T.tocar("Mostrar mais", "np-corpo"); await T.espera(100); eq(quais(T), "1234"); T.NP.vai({a: "ocorrencias", aba: "normalizadas", det: "n4"}); await T.espera(100); await T.voltar(); eq(quais(T), "1234");
    L = [9, 8, 7, 1, 3, 4]; await T.outroApp(300000); eq(quais(T), "9871"); await T.tocar("Atualizar", "np-corpo"); await T.espera(100); eq(quais(T), "98");
  },
  async "a página que chega com a pessoa em outra aba não deixa buraco na lista"() {
    var demora = 0, manda = paginas(function () { return [1, 2, 3, 4, 5, 6]; }), T = await abre("#ocorrencias?aba=normalizadas", {"normalizacoes/pocket": function (op, q) { var d = manda(op, q); return demora ? new Promise(function (r) { setTimeout(r, demora, d); }) : d; }});
    demora = 250; T.no("np-corpo").querySelector(".np-mais").click(); await T.espera(20); await T.tocar("Em andamento", "np-corpo"); await T.tocar("Normalizadas", "np-corpo"); await T.espera(300); demora = 0;
    eq(quais(T), "12"); await T.tocar("Mostrar mais", "np-corpo"); await T.espera(100); eq(quais(T), "1234");
  },
  async "a leitura calada não encolhe a lista que a pessoa acabou de abrir nem a perde sem internet"() {
    var vez = 0, cai = false, manda = paginas(function () { return [1, 2, 3, 4]; });
    var T = await abre("#ocorrencias?aba=normalizadas", {"normalizacoes/pocket": function (op, q) { if (cai) return new TypeError("Failed to fetch"); var d = Object.assign(manda(op, q), {idade_s: 600}); return new Promise(function (r) { setTimeout(r, ++vez === 2 ? 150 : 1, d); }); }}, {pressa: 10});
    for (var i = 0; i < 80 && vez < 2; i++) await T.espera(10); eq(vez, 2); await T.tocar("Mostrar mais", "np-corpo"); await T.espera(60); eq(quais(T), "1234"); await T.espera(250); eq(quais(T), "1234");
    cai = true; await T.espera(900); eq([quais(T), !!T.NP.lido("ocorrencias:todas")], ["1234", true]);
  },
  async "abrir um grupo de inversores não abre o outro"() {
    var L = []; for (var i = 1; i <= 40; i++) L.push(i <= 18 ? inversor(i, 0) : Object.assign(inversor(i, 8), {strings_ativas: 4, diferenca: 0, str_ruins: []}));
    var T = await abre("#tempo?u=1", {"/api/sunop/plant/": {fonte_strings: "SunOp", cache_ts: hora(1) + ":00", inversores: L}}); await T.espera(150);
    function conta() { return T.no("np-corpo").querySelectorAll(".pk-linhas").map(function (u) { return u.children.length; }); }
    eq(conta(), [12, 12]); await T.toque(T.no("np-corpo").querySelectorAll(".np-mais")[1]); eq(conta(), [12, 22]);
    T.NP.vai({a: "tempo", u: "1", det: "PL1~INV_35"}); await T.espera(150); await T.voltar(); await T.espera(100); eq(conta(), [12, 22]);
  },
  async "a barra de quem já saiu da tela para de andar"() {
    var solta, n = 0, T = await abre("#tempo?u=1", {"/api/sunop/plant/": function () { return new Promise(function (r) { solta = r; }); }}), anda = T.W.requestAnimationFrame;
    await T.espera(60); T.NP.vai({a: "os", u: "1", aba: "hist"}); await T.espera(100); solta({fonte_strings: "SunOp", cache_ts: hora(1) + ":00", inversores: [inversor(1, 8)]}); await T.espera(100);
    T.W.requestAnimationFrame = function (f) { n++; return anda(f); }; await T.espera(150); eq(n, 0);
  },
  async "o celular dormindo não ensina o tempo da leitura"() {
    var solta, T = await abre("#ocorrencias", {"normalizacoes/pocket": function () { return new Promise(function (r) { solta = function () { r(ocorrencias(true, [])); }; }); }}); function tempos() { return JSON.parse(T.W.localStorage.getItem("nexus.pocket.tempos") || "{}"); }
    await T.outroApp(600000); solta(); await T.espera(100); eq(Object.values(tempos()).filter(function (ms) { return ms > 60000; }), []); assert.ok(!("ocorrencias" in tempos()), JSON.stringify(tempos()));
    T.NP.esquecer("ocorrencias"); T.NP.vai({a: "ocorrencias", u: "1"}); await T.espera(100); solta(); await T.espera(100); assert.ok(Object.keys(tempos()).length > 0, JSON.stringify(tempos()));      // a de quem ficou na tela ensina
  },
  async "a usina que a lista não tem não abre a que estava em foco"() {
    var ouvido, T = await abre("#tempo?u=1", null, {pressa: 10, fala: class { constructor() { ouvido = this; } start() {} stop() {} abort() {} }});
    async function diz(frase) { T.no("np-falar").click(); await T.espera(); ouvido.onresult({results: [[{transcript: frase}]]}); await T.espera(170); }
    await diz("rondas da Esperantina"); eq([T.hash(), T.texto("np-ouve-dito")], ["#tempo?u=1", "Nenhuma usina parecida com “Esperantina”."]);
    await T.tocar("Escolher na lista", "np-ouve"); await T.tocar("Vale Dois", "np-folha"); await T.espera(100); eq(T.hash(), "#rondas?u=2");      // e a lista leva à opção que ela disse
    // sem usina na frase segue a que está em foco, e a janela a diz
    await diz("tempo real"); eq(T.texto("np-ouve-dito"), "Tempo real, Vale Dois"); await T.espera(200); eq(T.hash(), "#tempo?u=2");
  },
  async "a OS abre no alto da tela, e a volta cai onde a pessoa estava, com o botão que entra depois"() {
    var T = await abre("#tempo?u=1&det=PL1~INV_3"); await T.espera(200);
    T.W.scrollTo = function (x, y) { T.W.scrollY = Math.min(y, T.no("np-pe").hidden ? 87 : 174); };      // sem o rodapé a página é mais curta, e o navegador para antes
    T.W.scrollTo(0, 174); T.NP.criarOs(doInversor(3)); await T.espera(200); eq([T.ficha().Ativo, T.W.scrollY], ["Inversor 1.3", 0]);
    T.W.scrollY = 60; await T.voltar(); await T.espera(100); eq([T.hash(), T.W.scrollY], ["#tempo?u=1&det=PL1~INV_3", 174]);
  },
  async "a conferência refeita na volta não desloca a tela, e o toque ou 1 min encerram a volta"() {
    var lenta = 0, voltou = async function (T, faz) {
      lenta = 0; T.W.scrollTo(0, 278); T.NP.criarOs(doInversor(3)); await T.espera(200); T.adiantar(180000); lenta = 250; await T.voltar();
      T.W.scrollY = 178; await faz(); await T.espera(450); eq(T.botoes("np-pe").length, 1); return T.W.scrollY;      // a barra da conferência entra acima do que a pessoa via, e o navegador desconta a altura dela
    }, T = await abre("#tempo?u=1&det=PL1~INV_3", {"/api/sala/os/preparo": function () { return new Promise(function (r) { setTimeout(r, lenta, {varrido_em: HOJE + " " + hora(5), itens: [{codes: ["XYZ-INVR1.3"], os: []}]}); }); }}); await T.espera(200);
    eq(await voltou(T, async function () {}), 278); eq(await voltou(T, async function () { await T.toque(T.no("np-corpo")); T.W.scrollY = 40; }), 40); eq(await voltou(T, async function () { T.adiantar(61000); }), 178);
  },
  async "o Histórico volta onde a pessoa estava, e o cartão da OS fechado nele não deixa um voltar que não faz nada"() {
    var card = null, T = await abre("#rondas", {"pocket/historico": {linhas: [{id: 5, folio: "23100", status: "Em Processo", tom: "info", data: "27/12/2026 08:00", ativo: "Inversor 1.3", usina: "Serra Um", descricao: "x"}], total: 1, paginas: 1, por_pagina: 20, dias: 30, erro: ""}});
    T.W.NexusOsCard.abrir = function (id, o) {
      card = T.doc.createElement("div"); card.className = "nexus-card-os"; T.doc.body.appendChild(card); T.W.NexusOsCard.fechar = function () { if (card) { card.remove(); card = null; o.aoFechar(false); } };
    };
    T.NP.vai({a: "os", aba: "hist"}); await T.espera(200); await T.tocar("OS", "pk-corpo"); await T.espera(100); await T.tocar("OS 23100", "pk-corpo"); assert.ok(card); T.W.NexusOsCard.fechar(); await T.espera(100); eq([T.hash(), T.W.history.state], ["#os?aba=hist", null]);      // no X
    await T.tocar("OS 23100", "pk-corpo"); await T.voltar(); eq([card, T.hash()], [null, "#os?aba=hist"]);      // e pelo voltar do celular
    T.W.scrollTo = function (a, y) { T.W.scrollY = Math.min(y, T.no("pk-corpo").querySelector(".pk-hist") ? 200 : 0); };
    T.W.scrollTo(0, 200); T.NP.vai({a: "tempo"}); await T.espera(100); await T.voltar(); await T.espera(150); eq([T.hash(), T.W.scrollY], ["#os?aba=hist", 200]);
    await T.voltar(); await T.espera(100); eq(T.hash(), "#rondas");
  },
  async "o envio que caiu no meio leva ao Histórico, e não ao início"() {
    var T = await abre("#tempo?u=1&det=PL1~INV_3", {"/api/performance/criar": erro(502, "o servidor caiu")}); await T.espera(100);
    T.NP.criarOs(doInversor(3)); await T.espera(200); await preencher(T); await T.tocar("Criar OS", "pk-pe"); await T.espera(150);
    assert.ok(/O envio caiu no meio/.test(T.texto("pk-corpo")), T.texto("pk-corpo")); await T.tocar("Ver no Histórico", "pk-corpo"); await T.espera(150);
    eq(T.hash(), "#os?u=1&aba=hist"); assert.ok(/Só Serra Um/.test(T.texto("pk-corpo")), T.texto("pk-corpo"));
    // dali, um voltar oferece a ficha, e o seguinte é o inversor
    await T.voltar(); await T.espera(100); assert.ok(T.botoes("pk-corpo").indexOf("Voltar à ficha") >= 0, T.texto("pk-corpo")); await T.voltar(); await T.espera(100); eq(decodeURIComponent(T.hash()), "#tempo?u=1&det=PL1~INV_3");
  },
  async "a ficha volta num passo à tela de onde veio, também depois do início e de recarregar"() {
    var guarda = {}, T = await abre("#tempo?u=1&det=PL1~INV_3", null, {sessao: guarda}), daOnde = function () { return decodeURIComponent(T.hash()); }; await T.espera(100);
    T.NP.criarOs(doInversor(3)); await T.espera(200); await preencher(T); T.NP.vai({a: "inicio", u: "1"}); await T.espera(150);
    await T.voltar(); await T.espera(100); eq(T.ficha()["Responsável"], "Técnico Exemplo"); await T.voltar(); await T.espera(100); eq(daOnde(), "#tempo?u=1&det=PL1~INV_3");
    T.NP.criarOs(doInversor(3)); await T.espera(200); await T.tocar("Continuar a que estava", "pk-folha"); await T.espera(150);
    T = await abre(T.hash(), null, {sessao: guarda, passos: T.passos()}); await T.espera(150); eq(T.ficha()["Responsável"], "Técnico Exemplo"); await T.voltar(); await T.espera(100); eq(daOnde(), "#tempo?u=1&det=PL1~INV_3");
    // quem abriu a ficha pelo início do OS Creator volta para ele, mesmo onde antes houve uma que veio do inversor
    T.NP.criarOs(doInversor(3)); await T.espera(200); await T.tocar("Continuar a que estava", "pk-folha"); await T.espera(150); await T.tocar("Criar OS", "pk-pe"); await T.espera(150); await T.tocar("Criar outra OS", "pk-corpo"); await T.espera(100);
    await T.tocar("Preencher à mão", "pk-corpo"); await T.voltar(); await T.espera(100); eq([T.hash(), T.botoes("pk-corpo").pop()], ["#os?u=1&aba=os", "Preencher à mão"]);
  },
  async "a OS pronta deixada pela barra não deixa um voltar que não faz nada"() {
    var T = await abre("#tempo?u=1&det=PL1~INV_3"); await T.espera(100); T.NP.criarOs(doInversor(3)); await T.espera(200); await preencher(T); await T.tocar("Criar OS", "pk-pe"); await T.espera(150);
    await T.tocar("Rondas", "np-barra"); await T.espera(150); await T.voltar(); await T.espera(150); eq([T.hash(), T.botoes("pk-corpo").pop()], ["#os?u=1&aba=os", "Preencher à mão"]);
    await T.voltar(); await T.espera(100); eq(decodeURIComponent(T.hash()), "#tempo?u=1&det=PL1~INV_3");
  },
  async "o OS Creator abre com o foco no título, e quem veio pela barra segue nela"() {
    var T = await abre("#rondas?u=2&det=r2"); await T.tocar("Criar OS nesta usina", "np-pe"); await T.espera(150); eq(T.doc.activeElement.id, "pk-titulo");
    T = await abre("#rondas"); await T.tocar("OS", "np-barra"); await T.espera(150); eq([T.hash(), T.doc.activeElement.getAttribute("data-area")], ["#os", "os"]);
  },
  async "a string do inversor sem comunicação não é a de agora"() {
    function cv(id) { var x = [], y = []; for (var q = 360; q <= 480; q += 5) { x.push(("0" + Math.floor(q / 60)).slice(-2) + ":" + ("0" + q % 60).slice(-2)); y.push(5); } return {id: id, nome: "Inversor 1." + id.slice(4), strings: ["1", "2", "3", "4"].map(function (n) { return {nome: n, ativa: true}; }), curva: {"1": {x: x, y: y}, "2": {x: x, y: y}, "3": {x: x, y: y}, "4": {x: x, y: y}}}; }
    var T = await abre("#tempo?u=1&det=PL1~INV_1", {"/api/sunop/plant/": {fonte_strings: "SunOp", cache_ts: hora(1) + ":00", inversores: [Object.assign(inversor(1, 8), {falha_comunicacao: true, ultima_leitura: HOJE + " 08:00"}), inversor(3, 0)]}, "/api/sunop/curva/": {inversores: [cv("INV_1"), cv("INV_3")]}}); await T.espera(200);
    assert.ok(/Sem comunicação/.test(T.texto("np-corpo")), T.texto("np-corpo")); assert.ok(/Strings.*corrente na última leitura/.test(T.texto("np-corpo")), T.texto("np-corpo"));
    T.NP.vai({a: "tempo", u: "1", det: "PL1~INV_3"}); await T.espera(250); assert.ok(/Strings.*corrente agora/.test(T.texto("np-corpo")), T.texto("np-corpo"));
  },
  async "a opção que o acesso não dá é dita, e não vira usina"() {
    var ouvido, T = await abre("#rondas", null, {areas: ["rondas", "tempo"], pressa: 10, fala: class { constructor() { ouvido = this; } start() {} stop() {} abort() {} }});
    T.no("np-falar").click(); await T.espera(); ouvido.onresult({results: [[{transcript: "ocorrências da Serra Um"}]]}); await T.espera(300);
    assert.ok(/“Ocorrências” não está no seu acesso\./.test(T.texto("np-ouve")), T.texto("np-ouve")); eq([T.hash(), T.texto("np-ouve-estado")], ["#rondas", "Fora do seu acesso"]);
    // o exemplo do início é de uma opção dela, e sem ouvir nada a tela não diz que não reconheceu
    T = await abre("#inicio", null, {areas: ["analise", "tempo"], pressa: 10, sessao: {"nexus.pocket.aberto": "1"}, fala: class { constructor() { ouvido = this; } start() {} stop() {} abort() {} }});
    T.no("np-falar").click(); await T.espera(); eq(T.texto("np-ouve-dito"), "Diga o que quer ver e a usina, como “análise da Serra Um”"); ouvido.onerror({error: "audio-capture"}); await T.espera(100);
    eq([T.texto("np-ouve-estado"), T.texto("np-ouve-dito")], ["Não foi possível ouvir", "Nenhum microfone disponível neste aparelho."]);
  },
  async "quem abriu todas as rondas volta para as suas"() {
    var T = await abre("#rondas", {"/t/campo/rondas/pocket?": function (op, q) { return {dias: 7, filtro: q.get("todas") ? "" : "supervisor", ultimas: [{id: "r1", usina: q.get("todas") ? "Vale Dois" : "Serra Um", data: HOJE, ini: "08:00", fim: "09:00", tecnico: "Técnico Exemplo", nota: 90, tom: "ok"}], sem_ronda: [], lido: "10:40"}; }});
    await T.tocar("Ver todas", "np-corpo"); await T.espera(100); assert.ok(/Todas as usinas.*Vale/.test(T.texto("np-corpo")), T.texto("np-corpo"));
    await T.tocar("Só as suas", "np-corpo"); await T.espera(100); assert.ok(/Só as suas usinas.*Serra/.test(T.texto("np-corpo")), T.texto("np-corpo")); eq(T.doc.activeElement.textContent, "Ver todas");
  },
  async "a lista trocada no mesmo lugar não volta por cima da nova"() {
    var lenta = false, cai = false, T = await abre("#rondas", {"/t/campo/rondas/pocket?": function (op, q) {
      var todas = !!q.get("todas"), d = {dias: 7, filtro: todas ? "" : "supervisor", ultimas: [{id: "r1", usina: todas ? "Vale Dois" : "Serra Um", data: HOJE, ini: "08:00", fim: "09:00", tecnico: "Técnico Exemplo", nota: 90, tom: "ok"}], sem_ronda: [], lido: "10:40"};
      return cai ? new TypeError("Failed to fetch") : lenta && todas ? new Promise(function (r) { setTimeout(r, 60, d); }) : d;
    }});
    await T.tocar("Ver todas", "np-corpo"); await T.espera(100); await T.tocar("Só as suas", "np-corpo"); await T.espera(100); lenta = true; await T.outroApp(300000); await T.espera(150);
    assert.ok(/Só as suas usinas.*Serra/.test(T.texto("np-corpo")), T.texto("np-corpo")); lenta = false;
    // sem internet, a que está na tela fica
    await T.tocar("Ver todas", "np-corpo"); await T.espera(100); T.NP.esquecer("rondas-lista"); cai = true;
    for (var i = 0; i < 2; i++) { await T.tocar("Só as suas", "np-corpo"); await T.espera(100); assert.ok(/Todas as usinasSem internet agora\. Só as suas\s*Hoje.*Vale/.test(T.texto("np-corpo")), T.texto("np-corpo")); }
  },
  async "a potência que a fonte não deu não mostra o erro do Python"() {
    var n = 0, T = await abre("#tempo?u=1&det=PL1~INV_3", {"/api/relatorio/potencia-ativa": function () { n++; return {dias: [n < 2 ? {situacao: "falhou", motivo: "a SunOp não respondeu (ReadTimeout: HTTPSConnectionPool(host='api.exemplo.test', port=443): Read timed out.)", inversores: []}
      : {situacao: "ok", motivo: null, inversores: [{id: "INV_3", nome: "Inversor 1.3", pontos: [["08:00", 10], ["08:05", 20], ["08:10", 30]]}]}]}; }});
    await T.espera(150); await T.tocar("Ver a potência do inversor", "np-corpo"); await T.espera(100); assert.ok(/neste dia: a SunOp não respondeu\./.test(T.texto("np-corpo")) && !/Timeout|HTTPS/.test(T.texto("np-corpo")), T.texto("np-corpo"));
    await T.tocar("Tentar de novo", "np-corpo"); await T.espera(100); eq(n, 2); assert.ok(/potência do inversor/.test(T.texto("np-corpo")), T.texto("np-corpo"));
  },
  async "a usina que nunca teve ronda diz isso no cartão"() {
    var T = await abre("#inicio?u=1", {"/t/campo/rondas/pocket/usina/": {usina: {nome: "Serra Um", ultima: "", dias: null, cobrada: true, tom: "critico"}, rondas: [], lido: "10:40"}}, {sessao: {"nexus.pocket.aberto": "1"}}); await T.espera(100);
    var c = T.no("np-cartoes").querySelector('[data-area="rondas"]'); eq([c.querySelector(".np-v").textContent, c.querySelector(".np-d").textContent], ["Nunca", "teve ronda"]);
  }
};

(async function () {
  var so = process.argv[2], n = 0, ruins = 0, nomes = Object.keys(CENAS).filter(function (k) { return !so || k.indexOf(so) === 0; });
  for (var i = 0; i < nomes.length; i++) {
    try { await CENAS[nomes[i]](); n++; } catch (e) { ruins++; console.log("ERRO " + nomes[i] + "\n  " + String(e.stack || e).split("\n").slice(0, 14).join("\n  ")); }
    P.fecharTudo();
  }
  console.log(n + " cenas certas, " + ruins + " com erro"); process.exit(ruins ? 1 : 0);
})();
