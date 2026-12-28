/* As telas do Tempo real do Pocket no Node, com um documento de mentira e respostas inventadas: node pocket_telas_node.js <caminho do tempo-contas.js>.
   O caso é o da leitura que não existe: a SunOp pausada (todo domingo), a usina de trackers muda, a madrugada e a curva guardada de ontem. Nenhum
   deles é defeito do equipamento, e nenhum pode virar "Com alerta" com o botão de criar OS */
"use strict";
var assert = require("assert"), fs = require("fs"), path = require("path"), PASTA = path.dirname(process.argv[2]);

// ── o documento de mentira ──────────────────────────────────────────────────────────────────────────────────────────
function No(tag) {
  this.tagName = tag; this.children = this.childNodes = []; this.at = {}; this.dataset = {}; this.hidden = false; this.pai = null; this.clientWidth = 375;
  this.classList = {contains: function () { return false; }, toggle: function () {}, add: function () {}, remove: function () {}}; this.style = {setProperty: function () {}};
}
No.prototype = {
  setAttribute: function (k, v) { this.at[k] = String(v); if (k.indexOf("data-") === 0) this.dataset[k.slice(5)] = String(v); },
  getAttribute: function (k) { return this.at[k]; }, removeAttribute: function (k) { delete this.at[k]; }, addEventListener: function () {},
  remove: function () { var i = this.pai ? this.pai.children.indexOf(this) : -1; if (i >= 0) this.pai.children.splice(i, 1); this.pai = null; },
  appendChild: function (e) { if (e.pai) e.remove(); e.pai = this; this.children.push(e); return e; },
  insertBefore: function (e, r) { var i = this.children.indexOf(r); e.pai = this; this.children.splice(i < 0 ? this.children.length : i, 0, e); return e; },
  replaceChildren: function () { this.children.forEach(function (e) { e.pai = null; }); this.children.length = 0; for (var i = 0; i < arguments.length; i++) this.appendChild(arguments[i]); },
  querySelectorAll: function (q) {                                   // cada seletor pelo último pedaço, classe ou marca; `:scope>` são os filhos
    var so = q.indexOf(":scope>") >= 0, L = q.split(",").map(function (s) { return /(\.?)([\w-]+)$/.exec(s); }), o = [];
    (function anda(e) {
      e.children.forEach(function (c) {
        if (L.some(function (m) { return m[1] ? (" " + (c.at["class"] || "") + " ").indexOf(" " + m[2] + " ") >= 0 : c.tagName === m[2]; })) o.push(c);
        if (!so) anda(c);
      });
    })(this);
    return o;
  },
  querySelector: function (q) {                                      // só o das abas: [data-aba="x"] small
    var m = /\[data-aba="([^"]+)"\] small/.exec(q), a = m && this.children.filter(function (e) { return e.dataset && e.dataset.aba === m[1]; })[0];
    return a ? a.children.filter(function (e) { return e.tagName === "small"; })[0] : null;
  },
  closest: function () { return null; }, focus: function () {}, scrollIntoView: function () {}, getBoundingClientRect: function () { return {left: 0, width: 375}; },
  animate: function (q) { if (/14px|rotate/.test(JSON.stringify(q))) mexidas++; return {finished: Promise.resolve()}; },      // as linhas que sobem e os trackers que giram get isConnected() { return true; }, get firstChild() { return this.children[0] || null; },
  get textContent() { return this.txt != null ? this.txt : this.children.map(function (e) { return e.textContent; }).join(""); }, set textContent(v) { this.children.length = 0; this.txt = v; }
};
var mexidas = 0, ids = {marca: new No("a")}, W = global.window = {addEventListener: function () {}, scrollTo: function () {}, fetch: function () { throw new Error("sem rede"); }};
global.innerWidth = 375; global.addEventListener = function () {}; global.history = {}; global.location = {origin: "https://exemplo.test", hash: "#tempo"};
global.localStorage = {getItem: function () { return null; }, setItem: function () {}}; global.requestAnimationFrame = function (f) { setTimeout(f, 20); };
W.document = global.document = {createElement: function (t) { return new No(t); }, createElementNS: function (n, t) { return new No(t); }, documentElement: new No("html"), addEventListener: function () {},
  createTextNode: function (v) { var e = new No("#texto"); e.txt = String(v); return e; }, querySelector: function (q) { return /marca/.test(q) ? ids.marca : null; },
  getElementById: function (i) { if (!ids[i]) { ids[i] = new No("div"); if (i === "np-dados") ids[i].txt = JSON.stringify({areas: ["tempo", "os"]}); } return ids[i]; }};
function roda(f) { (0, eval)(fs.readFileSync(path.join(PASTA, f + ".js"), "utf8")); }
["base", "grafico", "plataforma", "casa"].forEach(roda);

// ── a usina inventada e o que a Performance responde ────────────────────────────────────────────────────────────────
var NP = W.NP, respostas = {}, agora = 642, T, H = NP.hoje(), O = NP.hoje(1), X = [], V = [], i;
NP.usinas = {de: function () { return null; }, prontas: function () { return true; }}; NP.minutoDeHoje = function () { return agora; };
NP.perf = function (r) {
  var k = Object.keys(respostas).filter(function (q) { return r.indexOf(q) === 0; }).sort(function (a, b) { return b.length - a.length; })[0], v = respostas[k];
  return new Promise(function (ok, nao) { setTimeout(function () { if (!v || v.falha) nao(Object.assign(new Error("x"), {status: 503}, v && v.falha)); else ok(v.valor || v); }, (v && v.demora) || 1); });
};
["tempo-contas", "tempo-usina"].forEach(roda);
var x = {id: "12", nome: "Usina Exemplo", st: "ok", texto: "", plantas: [{f: "athon", pid: "AAA100", u: "Usina Exemplo", st: "ok"}]};
NP.area("tempo", {pintar: function (t) { T = t; NP.tempoUsina(t, x); }});
for (i = 330; i <= 1090; i += 10) { X.push(NP.hm(i)); V.push(Math.round(900 * Math.sin((i - 330) / 760 * Math.PI))); }
var linha = {usina: "Usina Exemplo", plant_id: "AAA100", etm_est: "ESTM", sem_dados: false, severidade: 1, sensores: {}, spark: {labels: X, poa: V, ghi: V, poari: []},
  flags: [{t: "GHI > POA", tipo: "warn", sensor: "POA", info: "72% do tempo"}]};
function trk(t) { return function (k) { return Object.assign({id: "Tracker " + k, atual: null, alvo: null, disparidade: null, amplitude: null, status: "normal", sem_comunicacao: false}, t); }; }
function monta(pausa) {
  linha.ultima_leitura = O + " 18:10";
  respostas = {"/api/sunop/plant/AAA100": {inversores: [{id: "INV_1", nome: "Inversor 1.1", active_power: 0, ultima_leitura: O + " 18:00", strings: [{id: "I_PV1", corrente: 0, status: "inativa"}]}]},
    "/api/sunop/trackers/AAA100": {plant_id: "AAA100", total: 3, tem_trackers: true, sem_comunicacao: true, ultima_leitura: null, trackers: [1, 2, 3].map(trk())},
    "/api/sunop/trackers/AAA100/chart": {trackers: [{id: "Tracker 1", x: [], y: [], status: "normal"}], alvo: null},
    "/api/sunop/etm/analise": {demora: 30, valor: {rows: [linha], sunop_pausa: pausa}},            // chega depois da lista dos trackers
    "/api/sunop/curva/AAA100": {plant_id: "AAA100", inversores: []}};
}
async function abre(r, ms, lido) {
  if (!lido) ["usina-", "trackers-", "etm-", "etmdia-", "curva"].forEach(NP.esquecer);
  mexidas = 0; NP.pintar(Object.assign({a: "tempo", u: "12", aba: "", det: "", dia: "", mes: ""}, r));
  await new Promise(function (f) { setTimeout(f, ms || 120); });
  return T.corpo.textContent;
}
function tem(tx, certos, errado) { certos.forEach(function (c) { assert.ok(tx.indexOf(c) >= 0, "faltou \"" + c + "\" em: " + tx.slice(0, 400)); }); assert.ok(!errado || !errado.test(tx), "não era para ter " + errado + " em: " + tx.slice(0, 400)); }

(async function () {
  monta("domingo");
  tem(await abre({aba: "trackers"}), ["SunOp pausada", "Sem leitura dos trackers agora: a SunOp está pausada (domingo)."], /Com alerta|No alvo/);
  tem(await abre({aba: "etm"}), ["ETMSem leitura hoje", "Ainda sem leitura hoje: a SunOp está pausada (domingo). Esta curva é de " + NP.dm(O) + "."], /Sinais|Criar OS/);
  tem(await abre({aba: "trackers", det: "AAA100~Tracker 1"}), ["Sem leitura deste tracker neste dia: a SunOp está pausada (domingo).", "Sem leitura dos trackers agora"], /Criar OS/);
  tem(await abre({aba: "inversores", det: "AAA100~INV_1", dia: O}, 650), ["neste dia: a SunOp está pausada (domingo)."]);        // a pausa também não lê o dia que passou
  respostas["/api/sunop/plant/AAA100"] = {falha: {status: 502, semVolta: true, motivo: "SunOp pausada (domingo, só a ronda busca)"}};
  tem(await abre({aba: "inversores"}), ["InversoresSunOp pausada", "A leitura dos inversores não veio: a SunOp está pausada (domingo)."], /não respondeu agora/);

  monta(null);                                                       // sem pausa, a usina muda é defeito
  tem(await abre({aba: "trackers"}), ["TrackersSem comunicação", "Com alerta3"], /No alvo|pausada/);
  linha.ultima_leitura = H + " 10:40"; tem(await abre({aba: "etm"}), ["ETMGHI > POA", "Sinais1", "Criar OS da estação"], /Esta curva é de/);

  agora = 153; respostas["/api/sunop/trackers/AAA100"] = {tem_trackers: true, ultima_leitura: H + " 02:33", trackers: [1, 2, 3].map(trk({atual: -11, status: "parado"}))};      // 02h33: ninguém girou ainda
  tem(await abre({aba: "trackers"}), ["TrackersSem sol agora", "Sem sol3"], /Com alerta|No alvo/);
  // o movimento: as três abas são lidas juntas, e a tela se mexe na 1ª vez que a pessoa a vê. Voltar a ela não repete
  x.id = "13"; await abre({u: "13", aba: "inversores"});
  await abre({u: "13", aba: "trackers"}, 60, true); assert.ok(mexidas > 0, "a aba vista pela 1ª vez, com o dado já lido, se mexe");
  await abre({u: "13", aba: "inversores"}, 60, true); await abre({u: "13", aba: "trackers"}, 60, true); assert.equal(mexidas, 0, "voltar à aba não repete o movimento");
  console.log("tudo certo"); process.exit(0);
})().catch(function (e) { console.error(e); process.exit(1); });
