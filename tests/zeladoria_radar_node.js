/* O clone do Radar da Zeladoria (nexus/torres/zeladoria/clone/radar.html) no node, sem tela, sobre linhas dadas.

   Para que serve: as contas do clone foram portadas para o servidor (nexus/zeladoria/contas_radar). Este roteiro roda
   o script INTEIRO do clone com um `supabase` de mentira que serve as linhas de um arquivo, e avalia um bloco DENTRO
   do fecho do app (enxerga `state` e todas as funções dele). O teste compara a saída com a do Python, valor a valor.

   Uso: node tests/zeladoria_radar_node.js <radar.html> <pasta>
   A pasta tem: rf.json {view: [linhas]}, bloco.js (o que avaliar; o valor dele sai em JSON) e opcoes.json
   {"hoje": "AAAA-MM-DD", "apelidos": "'a': 'b'", "servicosApp": [...]}. Só leitura: nada grava, nada sai para a rede. */
"use strict";
const fs = require("fs"), vm = require("vm"), path = require("path");
const pasta = process.argv[3];
const html = fs.readFileSync(process.argv[2], "utf8");
const rf = JSON.parse(fs.readFileSync(path.join(pasta, "rf.json"), "utf8"));
const opcoes = JSON.parse(fs.readFileSync(path.join(pasta, "opcoes.json"), "utf8"));

const abre = html.indexOf('<script id="app-logic">');
if (abre < 0) throw new Error("sem o script app-logic no clone");
let js = html.slice(html.indexOf(">", abre) + 1, html.indexOf("</script>", abre));
if (!js.includes('"use strict";')) throw new Error("sem o use strict do app");
// a porta de entrada: um eval dentro do fecho do app
js = js.replace('"use strict";', '"use strict";\nglobalThis.__R = function(__c){ return eval(__c); };');
// o app termina desenhando a tela: corta ali, a conta não precisa de tela
const fim = js.lastIndexOf("if (document.readyState === 'loading')");
if (fim < 0) throw new Error("sem a linha que inicia a tela");
js = js.slice(0, fim) + "\n}\n";
// os apelidos de cliente são texto reservado (a ficha ZLTRECHO01 no arquivo versionado): entram os do teste
js = js.replace("ZLTRECHO01", opcoes.apelidos || "");

function nada(extra) {
  const f = function () { return p; };
  const p = new Proxy(f, {
    get(t, k) {
      if (extra && k in extra) return extra[k];
      if (k === Symbol.toPrimitive) return () => "";
      if (k === "then" || k === Symbol.iterator || k === Symbol.asyncIterator) return undefined;
      if (k === "length") return 0;
      if (k === "toString" || k === "valueOf") return () => "";
      return p;
    },
    apply() { return p; }, construct() { return p; }, set() { return true; }, has() { return true; },
  });
  return p;
}
function construtor(view) {
  let linhas = (rf[view] || []).map((l) => Object.assign({}, l));
  const b = {
    select() { return b; }, limit() { return b; }, range() { return b; },
    eq(c, v) { linhas = linhas.filter((l) => String(l[c]) === String(v)); return b; },
    neq(c, v) { linhas = linhas.filter((l) => String(l[c]) !== String(v)); return b; },
    in(c, vs) { const s = new Set(vs.map(String)); linhas = linhas.filter((l) => s.has(String(l[c]))); return b; },
    order(c, o) {
      const asc = !o || o.ascending !== false;
      linhas = linhas.slice().sort((x, y) => (x[c] > y[c] ? 1 : x[c] < y[c] ? -1 : 0) * (asc ? 1 : -1));
      return b;
    },
    maybeSingle() { return Promise.resolve({ data: linhas[0] || null, error: null }); },
    single() { return Promise.resolve({ data: linhas[0] || null, error: null }); },
    then(ok, falha) { return Promise.resolve({ data: linhas, error: null }).then(ok, falha); },
  };
  return b;
}
const sb = { from: construtor, auth: nada(), functions: nada(), channel: () => nada(),
             rpc: () => Promise.resolve({ data: null, error: null }) };
const caixa = {
  console, JSON, Math, Date, Promise, Intl, Object, Array, String, Number, Boolean, RegExp, Error, Map, Set, Symbol,
  parseInt, parseFloat, isNaN, isFinite, encodeURIComponent, decodeURIComponent, encodeURI, decodeURI,
  setTimeout() { return 0; }, clearTimeout() {}, setInterval() { return 0; }, clearInterval() {},
  requestAnimationFrame() { return 0; },
  document: nada({ readyState: "complete" }), navigator: nada({ userAgent: "node", onLine: true }),
  location: { href: "http://local/", search: "", hash: "", pathname: "/", origin: "http://local" },
  localStorage: { getItem() { return null; }, setItem() {}, removeItem() {} },
  sessionStorage: { getItem() { return null; }, setItem() {}, removeItem() {} },
  fetch() { return Promise.reject(new Error("sem rede")); },
  URLSearchParams, URL, Blob: function () {}, FileReader: function () {}, alert() {}, confirm() { return false; },
  addEventListener() {}, removeEventListener() {}, matchMedia() { return { matches: false, addEventListener() {} }; },
  supabase: { createClient() { return sb; } },
};
caixa.window = caixa; caixa.globalThis = caixa; caixa.self = caixa;
vm.createContext(caixa);
vm.runInContext(js, caixa, { filename: "radar.js" });
caixa.iniciarRadarApp();
const R = caixa.__R;
(async () => {
  R("currentUserPapel = 'HEAD'; currentUserStatus = 'aprovado'; currentUser = {id: 'teste', email: 'teste'};");
  // a data do teste no lugar do relógio: o `hoje()` do clone é a data de UTC de agora
  R("hoje = function(){ return " + JSON.stringify(opcoes.hoje) + "; };");
  await R("carregarEstado()");
  caixa.__servicosApp = opcoes.servicosApp || [];
  R("_servicosApp = window.__servicosApp;");
  let saida = R(fs.readFileSync(path.join(pasta, "bloco.js"), "utf8"));
  if (saida && typeof saida.then === "function") saida = await saida;
  process.stdout.write(JSON.stringify(saida));
})().catch((e) => { console.error("FALHOU:", (e && e.stack) || e); process.exit(1); });
