/* Uma página de mentira para rodar os arquivos do Nexus Pocket no Node sem mudar nada neles: o documento, o foco, a rolagem e o
   histórico de verdade (o voltar do celular, o hash, o location.replace). Só o que o Pocket usa; o desenho se confere no navegador.
   abrir({hash, pedir(caminho, op) → Promise, perf(rota, op) → Promise, areas, sessao, minuto, fontes (document.fonts), reentrar (o pop-up
   de login), fala (o reconhecimento de fala), pressa (quantas vezes mais rápido andam as esperas), passos (o histórico da página que
   recarregou: o T.passos() dela)}) → T */
"use strict";
var fs = require("fs"), path = require("path"), vm = require("vm"), ESTATICO = path.join(__dirname, "..", "nexus", "static");

// ── o relógio ─────────────────────────────────────────────────────────────────
/* Toda cena começa às 10:45 de 27/12/2026, e a hora só anda de um agendamento ao próximo, depois de correr o que já estava pronto.
   No relógio de verdade, duas ou três caíam com o PC cheio, e nove caíam todo dia depois das 11:20: a leitura inventada é das
   10:40, e a tela, certa, já a tratava como velha. */
const volta = setImmediate, COMECO = Date.UTC(2026, 11, 27, 13, 45);
let agora = 0, conta = 0, girando = false, fila = [];
function girar() {
  if (!fila.length) { girando = false; return; }
  const t = fila.reduce((a, b) => (b.quando < a.quando ? b : a));                  // no empate, o que foi marcado antes
  fila.splice(fila.indexOf(t), 1); agora = Math.max(agora, t.quando);
  if (t.cada) { t.quando = agora + t.cada; fila.push(t); }
  volta(girar); t.f(...t.x);
}
function marca(f, ms, cada, x) {
  const espera = Math.max(+ms || 0, 1); fila.push({id: ++conta, quando: agora + espera, cada: cada ? espera : 0, f: f, x: x});
  if (!girando) { girando = true; volta(girar); }
  return conta;
}
global.setTimeout = (f, ms, ...x) => marca(f, ms, false, x);
global.setInterval = (f, ms, ...x) => marca(f, ms, true, x);
global.clearTimeout = global.clearInterval = (id) => { fila = fila.filter((t) => t.id !== id); };
Date.now = () => COMECO + Math.floor(agora);
const cronometro = {now: () => agora};                                             // o do navegador; cada página diz ainda se foi recarregada
exports.fecharTudo = () => { fila = []; };                                           // a cena acabou: as páginas dela param

class Evento {
  constructor(tipo, o) { Object.assign(this, {type: tipo, bubbles: true, defaultPrevented: false}, o); }
  preventDefault() { this.defaultPrevented = true; }
  stopPropagation() { this.parou = true; }
}
exports.Evento = Evento;
class Alvo {
  constructor() { this.ouvintes = {}; }
  addEventListener(t, f, o) { (this.ouvintes[t] = this.ouvintes[t] || []).push({f: f, uma: o && o.once, cedo: o === true || !!(o && o.capture)}); }
  removeEventListener(t, f) { this.ouvintes[t] = (this.ouvintes[t] || []).filter((x) => x.f !== f); }
  dispatchEvent(e) {
    const J = this.doc && this.doc.janela;
    e.target = e.target || this;
    const caminho = []; for (let n = this; n; n = n.parentNode || (n.doc && n === n.doc.documentElement ? n.doc : null)) caminho.push(n);
    e.composedPath = () => caminho;                                                  // como no navegador: o de quando o evento saiu
    // quem ouve na janela com a captura vem antes de todos, e pode parar o evento ali
    if (J) (J.ouvintes[e.type] || []).filter((x) => x.cedo).forEach((x) => { if (x.uma) J.removeEventListener(e.type, x.f); x.f.call(J, e); });
    if (e.parou) return !e.defaultPrevented;
    for (const n of caminho) {
      ((n.ouvintes || {})[e.type] || []).slice().forEach((x) => { if (x.uma) n.removeEventListener(e.type, x.f); x.f.call(n, e); });
      if (typeof n["on" + e.type] === "function") n["on" + e.type](e);
      if (!e.bubbles || e.parou) break;
    }
    return !e.defaultPrevented;
  }
}
const deTraco = (k) => "data-" + String(k).replace(/[A-Z]/g, (c) => "-" + c.toLowerCase());
class No extends Alvo {
  constructor(tag, doc) {
    super();
    const eu = this;
    Object.assign(this, {tagName: tag.toUpperCase(), at: {}, childNodes: [], parentNode: null, doc: doc, scrollHeight: 40, clientWidth: 375, offsetHeight: 600, valor: "", style: {setProperty() {}, removeProperty() {}}});
    this.dataset = new Proxy({}, {get: (_, k) => eu.at[deTraco(k)], set: (_, k, v) => { eu.at[deTraco(k)] = String(v); return true; }});
    const L = () => (eu.at["class"] || "").split(/\s+/).filter(Boolean), por = (l) => { eu.at["class"] = l.join(" "); };
    this.classList = {contains: (c) => L().includes(c), add: (...c) => por([...new Set([...L(), ...c])]), remove: (...c) => por(L().filter((x) => !c.includes(x))),
      toggle(c, sim) { const v = sim === undefined ? !this.contains(c) : sim; if (v) this.add(c); else this.remove(c); return v; }};
  }
  setAttribute(k, v) { this.at[k] = String(v); if (k === "value") this.valor = String(v); }
  getAttribute(k) { return k in this.at ? this.at[k] : null; }
  hasAttribute(k) { return k in this.at; }
  removeAttribute(k) { delete this.at[k]; }
  get id() { return this.at.id || ""; }
  get className() { return this.at["class"] || ""; }
  set className(v) { this.at["class"] = v; }
  get hidden() { return "hidden" in this.at; }
  set hidden(v) { if (v) this.at.hidden = ""; else delete this.at.hidden; }
  get disabled() { return "disabled" in this.at; }
  set disabled(v) { if (v) this.at.disabled = ""; else delete this.at.disabled; }
  get src() { return this.at.src || ""; }
  set src(v) { this.at.src = String(v); }
  get value() { return this.valor; }
  set value(v) { this.valor = String(v); }
  get children() { return this.childNodes.filter((n) => n instanceof No); }
  get firstChild() { return this.childNodes[0] || null; }
  get nextElementSibling() { const c = this.parentNode ? this.parentNode.children : []; return c[c.indexOf(this) + 1] || null; }
  get isConnected() { return this.doc.documentElement.contains(this); }
  contains(n) { for (; n; n = n.parentNode) if (n === this) return true; return false; }
  appendChild(n) { return this.insertBefore(n, null); }
  insertBefore(n, antes) {
    if (n.parentNode) n.remove();
    const i = antes ? this.childNodes.indexOf(antes) : -1;
    n.parentNode = this; this.childNodes.splice(i < 0 ? this.childNodes.length : i, 0, n);
    return n;
  }
  cloneNode(fundo) {
    const n = new No(this.tagName, this.doc); Object.assign(n.at, this.at); n.valor = this.valor;
    if (fundo) this.childNodes.forEach((x) => n.appendChild(x instanceof No ? x.cloneNode(true) : this.doc.createTextNode(x.t)));
    return n;
  }
  after(n) { const c = this.parentNode.childNodes; this.parentNode.insertBefore(n, c[c.indexOf(this) + 1] || null); }
  remove() { if (this.parentNode) { this.parentNode.childNodes = this.parentNode.childNodes.filter((x) => x !== this); this.parentNode = null; } }
  replaceChildren(...ns) { this.childNodes.forEach((x) => { x.parentNode = null; }); this.childNodes = []; ns.forEach((n) => this.appendChild(typeof n === "object" ? n : this.doc.createTextNode(n))); }
  get textContent() { return this.childNodes.map((n) => n.textContent).join(""); }
  set textContent(v) { this.replaceChildren(); if (v !== "" && v != null) this.appendChild(this.doc.createTextNode(v)); }
  matches(s) { return s.split(",").some((p) => casa(this, p.trim())); }
  closest(s) { for (let n = this; n instanceof No; n = n.parentNode) if (n.matches(s)) return n; return null; }
  querySelectorAll(s) {
    const achados = [], raiz = this;
    (function anda(n) { n.children.forEach((c) => { if (s.split(",").some((p) => casa(c, p.trim(), raiz))) achados.push(c); anda(c); }); })(this);
    return achados;
  }
  querySelector(s) { return this.querySelectorAll(s)[0] || null; }
  focus() { this.doc.foco = this; }
  click() { if (!this.disabled) this.dispatchEvent(new Evento("click")); }
  showModal() { this.open = true; }
  close() { if (this.open) { this.open = false; setTimeout(() => this.dispatchEvent(new Evento("close", {bubbles: false})), 0); } }
  scrollIntoView() {}
  getBoundingClientRect() { return {left: 0, top: 0, width: 375, height: 50, right: 375, bottom: 50}; }
  animate() { return {finished: Promise.resolve(), cancel() {}}; }
  getAnimations() { return []; }
  getTotalLength() { return 100; }
  getContext() { return new Proxy({}, {get: () => () => ({}), set: () => true}); }
}
class Texto extends Alvo {
  constructor(t) { super(); this.t = String(t); this.parentNode = null; }
  get textContent() { return this.t; }
  remove() { No.prototype.remove.call(this); }
}
/* os seletores que o Pocket usa: tag, classe, id, atributo, o filho (>) e o descendente (espaço) */
function um(n, s) {
  const m = s.match(/^([a-zA-Z0-9*]+)?((?:[.#][\w-]+|\[[^\]]+\])*)/);
  if (!m || m[0] !== s) throw new Error("seletor que a página de mentira não sabe ler: " + s);
  if (m[1] && m[1] !== "*" && n.tagName !== m[1].toUpperCase()) return false;
  return (m[2].match(/[.#][\w-]+|\[[^\]]+\]/g) || []).every((p) => {
    if (p[0] === ".") return n.classList.contains(p.slice(1));
    if (p[0] === "#") return n.id === p.slice(1);
    const q = p.slice(1, -1).match(/^([\w-]+)(?:="?([^"]*)"?)?$/);
    return q[2] !== undefined ? n.getAttribute(q[1]) === q[2] : q[1] === "open" ? !!n.open : n.hasAttribute(q[1]);
  });
}
function casa(n, s, raiz) {
  const ps = s.replace(/\s*>\s*/g, " > ").trim().split(/\s+/);
  let i = ps.length - 1, x = n;
  if (!um(n, ps[i])) return false;
  for (i--; i >= 0; i--) {
    if (ps[i] === ">") { x = x.parentNode; i--; if (ps[i] === ":scope" ? x !== raiz : !(x instanceof No) || !um(x, ps[i])) return false; }
    else { do { x = x.parentNode; } while (x instanceof No && !um(x, ps[i])); if (!(x instanceof No)) return false; }
  }
  return true;
}

exports.abrir = function (o) {
  const doc = new Alvo(), W = new Alvo(), espera = (ms) => new Promise((r) => setTimeout(r, ms || 60));
  Object.assign(doc, {createElement: (t) => new No(t, doc), createElementNS: (_, t) => new No(t, doc), createTextNode: (t) => new Texto(t), hidden: false, title: "", foco: null, janela: W, fonts: o.fontes});
  doc.documentElement = new No("html", doc);
  if (!o.hash || o.hash.indexOf("#inicio") === 0) doc.documentElement.className = "np-casa";      // quem põe na página de verdade é o script do alto dela
  doc.body = new No("body", doc); doc.documentElement.appendChild(doc.body);
  // o nó que saiu da página perde o foco para o corpo dela, como no navegador
  Object.defineProperty(doc, "activeElement", {get: () => (doc.foco && doc.foco.isConnected ? doc.foco : doc.body)});
  ["querySelector", "querySelectorAll"].forEach((k) => { doc[k] = (s) => doc.documentElement[k](s); });
  doc.getElementById = (i) => doc.querySelector("#" + i);
  function el(tag, at, ...filhos) { const e = new No(tag, doc); Object.keys(at || {}).forEach((k) => e.setAttribute(k, at[k])); filhos.forEach((x) => e.appendChild(typeof x === "string" ? new Texto(x) : x)); return e; }
  const d = (id, tag, ...f) => el(tag || "div", {id: id}, ...f);
  [d("abre-menu", "input"), el("header", {"class": "topo"}, el("a", {"class": "marca", href: "/"}, el("img", {}), el("span", {"class": "marca-nexus"}, "Nexus"), el("span", {"class": "np-sufixo"}, "Pocket"))), d("np-campo", "canvas"),
    d("np-inicio", "section", d("np-pergunta", "h1"), d("np-cartoes", "nav"), d("np-lugar-inicio", "div", d("np-usina", "div", d("np-qual", "button", d("np-nome", "span")), el("a", {id: "np-tirar", "data-troca": ""}), d("np-falar", "button")))),
    d("np-palco", "div", d("np-tela", "div", d("np-voltar", "button"), d("np-titulo", "h1"), d("np-explica"), d("np-lugar-tela"), d("np-corpo"), d("np-pe")),
      d("pk", "div", el("div", {}, d("pk-voltar", "button"), d("pk-titulo", "h1", "OS Creator")), el("div", {id: "pk-partes"}, ...["solic", "os", "hist"].map((p) => el("button", {id: "pk-aba-" + p, "data-parte": p}, p))), d("pk-fala", "p"), d("pk-corpo"), d("pk-pe")),
      d("np-barra", "nav")),
    d("np-abre", "div", el("svg", {}, ...[1, 2, 3].map(() => el("path", {"class": "np-traco"}))), d("np-abre-nome", "b")), d("np-ouve", "dialog", d("np-ouve-estado", "span"), d("np-ouve-t", "span"), d("np-ouve-onda"), d("np-ouve-dito", "p"), d("np-ouve-pe")), d("np-folha", "dialog"), d("pk-folha", "dialog"),
    el("script", {id: "np-dados"}, JSON.stringify({areas: o.areas || ["ocorrencias", "rondas", "analise", "tempo", "os"]}))].forEach((e) => doc.body.appendChild(e));

  // ── o histórico: cada passo com o hash e o estado dele ───────────────────────────────────────────
  const H = o.passos || [{hash: o.hash || "", state: null}];
  let i = H.length - 1;
  function avisa(hash) { W.dispatchEvent(new Evento("popstate", {state: H[i].state, bubbles: false})); if (hash) W.dispatchEvent(new Evento("hashchange", {bubbles: false})); }
  const loc = {origin: "https://exemplo.test", get hash() { return H[i].hash; }, get href() { return "https://exemplo.test/t/os/pocket" + H[i].hash; },
    set hash(v) { v = v[0] === "#" ? v : "#" + v; if (v === H[i].hash) return; H.length = i + 1; H.push({hash: v, state: null}); i++; setTimeout(avisa, 0, true); },
    replace(v) { if (v === H[i].hash) return; H[i] = {hash: v, state: null}; setTimeout(avisa, 0, true); }};
  const hist = {scrollRestoration: "auto", get length() { return H.length; }, get state() { return H[i].state; }, pushState(s) { H.length = i + 1; H.push({hash: H[i].hash, state: s}); i++; }, replaceState(s) { H[i].state = s; },
    back() { setTimeout(() => { if (i < 1) return; const antes = H[i].hash; i--; avisa(H[i].hash !== antes); }, 0); },
    forward() { setTimeout(() => { if (i > H.length - 2) return; const antes = H[i].hash; i++; avisa(H[i].hash !== antes); }, 0); }};
  function loja(g) { return {getItem: (k) => (k in g ? g[k] : null), setItem: (k, v) => { g[k] = String(v); }, removeItem: (k) => { delete g[k]; }}; }

  Object.assign(W, {document: doc, location: loc, history: hist, localStorage: loja({}), sessionStorage: loja(o.sessao || {}), scrollY: 0, scrollTo(x, y) { W.scrollY = y; }, innerWidth: 375, innerHeight: 700, devicePixelRatio: 1,
    performance: {now: cronometro.now, getEntriesByType: () => [{type: o.passos ? "reload" : "navigate"}]}, requestAnimationFrame: (f) => setTimeout(() => f(cronometro.now()), 16), cancelAnimationFrame: clearTimeout, matchMedia: () => ({matches: false, addEventListener() {}}), getComputedStyle: (q) => ({opacity: q.opaco == null ? "1" : q.opaco, getPropertyValue: () => "#000"}),
    nexusRota: (x) => x, nexusPedir: o.pedir, NexusOsCard: {abrirFolio(f) { W.abriu = f; }, fechar() {}}, PaginasLista: {casas: () => [1]}, FotoZoom: {ligar: () => ({voltar() {}, perto: () => false, tecla: () => false})}, nexusReentrar: o.reentrar, SpeechRecognition: o.fala, ResizeObserver: class { observe() {} disconnect() {} }, console: console, setTimeout: (f, ms, ...x) => setTimeout(f, (ms || 0) / (o.pressa || 1), ...x), clearTimeout: clearTimeout,
    setInterval: setInterval, clearInterval: clearInterval, URLSearchParams: URLSearchParams, URL: Object.assign(URL, {revokeObjectURL() {}, createObjectURL: () => "blob:x"}), AbortController: AbortController, FormData: FormData, fetch: () => Promise.reject(new TypeError("sem rede"))});
  W.window = W;
  ["addEventListener", "removeEventListener", "dispatchEvent"].forEach((k) => { W[k] = W[k].bind(W); });
  const ctx = vm.createContext(W);
  W.relogio = Date.now; vm.runInContext("Date = class extends Date { constructor(...a) { super(...(a.length ? a : [Date.now()])); } }; Date.now = relogio;", ctx);
  function roda(f) { doc.currentScript = el("script", {"data-login": "/os/login"}); vm.runInContext(fs.readFileSync(path.join(ESTATICO, f), "utf8"), ctx, {filename: f}); }
  roda("oscreator-pocket-voz.js");
  ["base", "entender", "grafico", "foto", "usinas", "abertura", "casa", "ocorrencias", "rondas", "plataforma", "tempo-contas", "tempo", "tempo-usina", "analise"].forEach((f) => {
    roda("pocket/" + f + ".js");
    if (f === "base") W.NP.campo = new Proxy({}, {get: () => () => {}});           // o desenho do campo de trackers fica de fora
    if (f === "base" && o.minuto != null) W.NP.minutoDeHoje = () => o.minuto;
    if (f === "plataforma") W.NP.perf = Object.assign((...x) => (o.perf ? o.perf(...x) : Promise.reject(Object.assign(new Error("sem a Performance"), {status: 503}))), {esquecer() { W.esqueceu = true; }});
  });
  roda("oscreator-pocket.js");
  W.NP.comecar();

  const no = (id) => doc.getElementById(id);
  function aVista(x) { for (let n = x; n instanceof No; n = n.parentNode) if (n.hidden || (n.tagName === "DIALOG" && !n.open)) return false; return true; }
  const T = {W: W, NP: W.NP, doc: doc, no: no, espera: espera, hash: () => loc.hash, passos: () => H.slice(0, i + 1), voltar: () => { hist.back(); return espera(); }, avancar: () => { hist.forward(); return espera(); }, texto: (id) => { const e = no(id); return e && aVista(e) ? e.textContent : ""; },
    // os botões que a pessoa vê em `id`
    botoes: (id) => no(id).querySelectorAll("button").filter(aVista).map((x) => x.textContent || x.getAttribute("aria-label")),
    async tocar(texto, id) {
      const onde = id ? no(id) : doc.documentElement, x = onde.querySelectorAll("button,a").filter((e) => aVista(e) && (e.textContent || e.getAttribute("aria-label") || "").includes(texto))[0];
      if (!x) throw new Error("não há o botão \"" + texto + "\" em " + (id || "nenhum lugar") + ": " + onde.textContent.slice(0, 300));
      x.focus();
      if (x.tagName === "A") { if (x.dispatchEvent(new Evento("click"))) loc.hash = x.getAttribute("href"); } else x.click();
      await espera();
    },
    // o dedo de verdade: o toque chega antes do clique
    async toque(x) { x.dispatchEvent(new Evento("pointerdown")); if (x.dispatchEvent(new Evento("click")) && x.tagName === "A") loc.hash = x.getAttribute("href"); await espera(); },
    // o relógio da página anda `ms`; e o celular que troca de app por esse tempo
    adiantar: (ms) => vm.runInContext("(function (d) { var n = Date.now; Date.now = function () { return n() + d; }; })(" + ms + ")", ctx),
    async outroApp(ms) { doc.hidden = true; doc.dispatchEvent(new Evento("visibilitychange")); T.adiantar(ms); doc.hidden = false; doc.dispatchEvent(new Evento("visibilitychange")); await espera(120); },
    // a ficha da OS: {campo: valor}
    ficha: () => no("pk-corpo").querySelectorAll("li").reduce((f, x) => { const c = x.querySelector("small"), v = x.querySelector("b"); if (c && v) f[c.textContent] = v.textContent; return f; }, {})};
  return T;
};
