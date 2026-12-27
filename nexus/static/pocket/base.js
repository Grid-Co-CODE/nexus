/* Nexus Pocket (27/12/2026, templates/oscreator/pocket.html): o que as cinco áreas usam em comum.
   - O endereço da tela mora no hash (#tempo?u=12&aba=trackers&det=TRK-07): o voltar do celular volta uma tela, e o link
     salvo abre no ponto.
   - O texto que vem do servidor entra por textContent (a função `h`), nunca como HTML.
   - Todo movimento sai do `element.animate`, como no Início do cliente: o Windows com as animações desligadas (o do Levi)
     zera as do CSS, e aqui é ele que diz de onde a tela veio e para onde foi.
   - A data é a de Brasília, e não a do celular: em MS e MT o relógio está uma hora atrás.
   A primeira parte não toca na página: tests/test_pocket_js_27_12.py a roda no Node. */
(function () {
  "use strict";
  var CAMPOS = ["u", "aba", "det", "dia", "mes"];
  // os endereços do OS Creator Pocket (23/12/2026) seguem valendo: o atalho salvo e o link da divulgação
  var ANTIGOS = {solicitacao: "solic", criar: "os", historico: "hist"};

  // ── o endereço ─────────────────────────────────────────────────────────────
  function rotaDe(hash) {
    var p = String(hash || "").replace(/^#/, "").split("?"), q = new URLSearchParams(p[1] || ""), r = {a: p[0] || "inicio"};
    CAMPOS.forEach(function (k) { r[k] = q.get(k) || ""; });
    if (ANTIGOS[r.a]) { r.aba = ANTIGOS[r.a]; r.a = "os"; }
    return r;
  }
  function endereco(r) {
    var q = new URLSearchParams();
    CAMPOS.forEach(function (k) { if (r[k]) q.set(k, r[k]); });
    return "#" + (r.a || "inicio") + (String(q) ? "?" + q : "");
  }

  // ── números, datas e texto ─────────────────────────────────────────────────
  function num(v, casas) {
    if (v == null || !isFinite(v)) return "—";
    var c = casas == null ? 1 : casas, t = Number(v).toLocaleString("pt-BR", {minimumFractionDigits: c, maximumFractionDigits: c});
    return /^-0(,0+)?$/.test(t) ? t.slice(1) : t.replace("-", "−");
  }
  function plural(n, um, varios) { return n + " " + (n === 1 ? um : varios); }
  function norm(t) { return String(t == null ? "" : t).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9.]+/g, " ").trim(); }
  function junto(t) { return String(t == null ? "" : t).replace(/([A-Za-zÀ-ú]) (\d)/g, "$1\u00a0$2"); }      // "Inversor 1.3" não se parte no fim da linha
  // "AAAA-MM-DD" de Brasília, com `dias` para trás
  function hoje(dias, agora) { return new Date((agora == null ? Date.now() : agora) - 3 * 3600000 - (dias || 0) * 86400000).toISOString().slice(0, 10); }
  function minutoDeHoje(agora) { var t = new Date((agora == null ? Date.now() : agora) - 3 * 3600000); return t.getUTCHours() * 60 + t.getUTCMinutes(); }
  function dm(iso) { var t = String(iso || ""); return /^\d{4}-\d\d-\d\d/.test(t) ? t.slice(8, 10) + "/" + t.slice(5, 7) : ""; }
  function hm(min) { var m = Math.round(min); return ("0" + Math.floor(m / 60)).slice(-2) + ":" + ("0" + m % 60).slice(-2); }
  function diaPorExtenso(iso, agora) { return iso === hoje(0, agora) ? "Hoje, " + dm(iso) : iso === hoje(1, agora) ? "Ontem, " + dm(iso) : dm(iso); }
  var MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
  function mesPorExtenso(m) { return MESES[+m.slice(5, 7) - 1] + " de " + m.slice(0, 4); }
  function mesMais(m, n) { var t = +m.slice(0, 4) * 12 + +m.slice(5, 7) - 1 + n; return Math.floor(t / 12) + "-" + ("0" + (t % 12 + 1)).slice(-2); }

  // ── a barra de 0 a 100: a conta da abertura do OS Creator (os-abertura.js), com o tempo das últimas vezes neste aparelho ──
  function quanto(ms, esperado) { var x = Math.max(0, ms) / esperado; return x < 1 ? 90 * x : 90 + 9 * (1 - Math.exp(1 - x)); }
  function media(antes, ms) { return Math.round(antes ? antes * 0.6 + ms * 0.4 : ms); }

  var contas = {rotaDe: rotaDe, endereco: endereco, num: num, plural: plural, norm: norm, junto: junto, hoje: hoje, minutoDeHoje: minutoDeHoje, dm: dm, hm: hm,
    diaPorExtenso: diaPorExtenso, mesPorExtenso: mesPorExtenso, mesMais: mesMais, quanto: quanto, media: media};
  if (typeof window === "undefined") { module.exports = contas; return; }

  // ── a página ───────────────────────────────────────────────────────────────
  var NP = window.NP = Object.assign({areas: {}}, contas), SAI = "cubic-bezier(.16,1,.3,1)";
  NP.D = JSON.parse(document.getElementById("np-dados").textContent);
  NP.el = function (id) { return document.getElementById(id); };
  NP.lista = function (x) { return [].slice.call(x); };
  /* as opções, na ordem em que o Levi falou (27/12/2026). Cada pessoa vê as que o acesso dela já dá (np-dados, "areas") */
  var TODAS = [
    {id: "ocorrencias", ico: "warning-circle", nome: "Ocorrências", curto: "Ocorrências", titulo: "Ocorrências do COS"},
    {id: "rondas", ico: "footprints", nome: "Rondas", curto: "Rondas", titulo: "Rondas"},
    {id: "analise", ico: "chart-line-up", nome: "Analisar usinas", curto: "Análise", titulo: "Análise das usinas"},
    {id: "tempo", ico: "pulse", nome: "Tempo real", curto: "Tempo real", titulo: "Usinas em tempo real"},
    {id: "os", ico: "clipboard-text", nome: "OS Creator", curto: "OS", titulo: "OS Creator"}
  ];
  NP.AREAS = TODAS.filter(function (a) { return NP.D.areas.indexOf(a.id) >= 0; });
  NP.nomeDaArea = function (id) { return TODAS.filter(function (a) { return a.id === id; })[0].nome; };                // também a que o acesso não dá
  NP.areaDe = function (id) { return NP.AREAS.filter(function (a) { return a.id === id; })[0]; };
  /* cada área se registra: {explica: [[forte, texto]], cartao(usina) → Promise {v, d, tom}, pintar(tela)} */
  NP.area = function (id, o) { NP.areas[id] = o; };

  // ── montar a tela ──────────────────────────────────────────────────────────
  function h(tag, at) {
    var e = document.createElement(tag), i;
    Object.keys(at || {}).forEach(function (k) {
      var v = at[k];
      if (v == null || v === false) return;
      if (k.indexOf("on") === 0) e.addEventListener(k.slice(2), v);
      else if (k === "value") e.value = v;
      else e.setAttribute(k, v === true ? "" : v);
    });
    for (i = 2; i < arguments.length; i++) por1(e, arguments[i]);
    return e;
  }
  function por1(e, f) {
    if (Array.isArray(f)) f.forEach(function (x) { por1(e, x); });
    else if (f != null && f !== false) e.appendChild(typeof f === "object" ? f : document.createTextNode(f));
  }
  function ico(n) { return h("i", {"class": "ph ph-" + n, "aria-hidden": "true"}); }
  NP.h = h; NP.ico = ico;
  /* troca o que está em `onde`. A lista se refaz sozinha quando a leitura nova chega: o foco segue na linha em que a pessoa estava */
  NP.por = function (onde) {
    var foco = document.activeElement, ir = foco && foco !== onde && onde.contains(foco) && foco.getAttribute("href"), volta;
    onde.replaceChildren(); por1(onde, [].slice.call(arguments, 1));
    if (ir && document.activeElement !== foco) volta = NP.lista(onde.querySelectorAll("a")).filter(function (e) { return e.getAttribute("href") === ir; })[0];
    if (volta) volta.focus({preventScroll: true});
    return onde;
  };
  NP.junta = function (onde) { por1(onde, [].slice.call(arguments, 1)); return onde; };                       // sem tirar o que já está
  /* a onda sonora do Falar (Levi, 25/12/2026, no lugar do microfone: "um visual de onda sonoras, uma coisa mais quadradinha") */
  NP.onda = function (n) {
    var alturas = [30, 62, 100, 52, 78, 40, 88, 58, 34, 70], e = h("span", {"class": "pk-onda", "aria-hidden": "true"});
    for (var i = 0; i < n; i++) e.appendChild(h("i", {style: "--a:" + alturas[i % 10] + "%"}));
    return e;
  };
  /* uma linha que leva a outra tela: {ir: rota, nome, det, dir, antes, seta}. `det` e `dir` aceitam texto, nó ou lista */
  NP.linha = function (o) {
    return h(o.ir ? "a" : "div", {"class": "pk-linha" + (o.ir ? "" : " np-parada"), href: o.ir && endereco(o.ir)}, o.antes,
      h("span", {}, h("b", {}, o.nome), o.det && h("small", {}, o.det)), o.dir != null && h("span", {"class": "np-dir"}, o.dir), o.ir && ico("caret-right"));
  };
  NP.linhas = function (itens, rotulo) { return h("ul", {"class": "pk-linhas", "aria-label": rotulo}, itens.map(function (x) { return h("li", {}, x); })); };
  /* o número grande e o que ele é, à direita da linha */
  NP.medida = function (valor, nome, tom) { return [h("b", {"class": tom && "t-" + tom}, valor), nome && h("small", {}, nome)]; };
  NP.tom = function (texto, tom) { return h("span", {"class": tom && "t-" + tom}, texto); };
  NP.quebra = function () { return h("br"); };
  NP.sec = function (texto, n, tom, dir) {
    return h("h2", {"class": "np-sec np-sec--" + (tom || "liso")}, texto, n != null && h("span", {"class": "gc-num"}, n), dir && h("small", {}, dir));
  };
  /* as abas da tela: [{id, nome, det, tom}]. Trocar de aba não empilha: o voltar sai da tela, não da aba */
  NP.abas = function (r, itens, atual) {
    return h("div", {"class": "np-abas", role: "tablist"}, itens.map(function (x) {
      return h("a", {role: "tab", "aria-selected": String(x.id === atual), href: endereco({a: r.a, u: r.u, mes: r.mes, aba: x.id}), "data-troca": "", "data-aba": x.id}, x.nome,
        x.det && h("small", {"class": x.tom && "t-" + x.tom}, x.det));
    }));
  };
  /* o texto de uma aba que chegou depois; as outras não se mexem */
  NP.naAba = function (nav, id, o) {
    var s = nav.querySelector('[data-aba="' + id + '"] small');
    if (s.textContent === o.texto) return;
    s.textContent = o.texto; s.className = o.tom ? "t-" + o.tom : "";
    NP.anima(s, [{opacity: 0}, {opacity: 1}], 260);
  };
  /* a ficha: [[campo, valor, tom, aoTocar]]; o campo sem valor não aparece */
  NP.ficha = function (itens) {
    return h("ul", {"class": "pk-linhas pk-ficha"}, itens.filter(function (x) { return x && x[1] != null && x[1] !== ""; }).map(function (x) {
      var dentro = h("span", {}, h("small", {}, x[0]), h("b", {"class": x[2] && "t-" + x[2]}, x[1]));
      return h("li", {}, x[3] ? h("button", {type: "button", "class": "pk-linha", onclick: x[3]}, dentro, ico("caret-right")) : h("div", {"class": "pk-linha np-parada"}, dentro));
    }));
  };
  NP.vazio = function (texto) { return h("p", {"class": "pk-recado np-vazio"}, texto); };
  NP.aviso = function (texto, erro) { return h("p", {"class": "pk-aviso" + (erro ? " pk-aviso--erro" : ""), role: erro ? "alert" : null}, texto); };
  /* a hora da leitura e o Atualizar, no alto da tela que muda sozinha */
  NP.leituraDas = function (hora, aoTocar) { return h("p", {"class": "np-lido"}, h("span", {}, hora ? "Leitura das " + hora : ""), h("button", {type: "button", onclick: aoTocar}, "Atualizar")); };
  NP.vao = function (px) { return h("div", {style: "height:" + px + "px"}); };
  NP.botao = function (texto, tipo, aoTocar) { return h("button", {type: "button", "class": "gc-btn gc-btn--" + tipo + " pk-cheio", onclick: aoTocar}, texto); };
  /* a lista comprida mostra `n` e o resto no toque. A que a pessoa abriu volta aberta: quem entra na 60ª usina e volta cai nela, e não no
     fim de uma lista curta. `qual`: obrigatório onde a tela tem mais de uma lista, para uma não abrir a outra */
  var abertas = {};
  NP.comMais = function (itens, n, rotulo, qual) {
    var esta = location.hash + "|" + (qual || n);
    if (itens.length <= n + 2 || abertas[esta]) return NP.linhas(itens);
    var ul = NP.linhas(itens.slice(0, n)), bt = h("button", {type: "button", "class": "np-mais", onclick: function () {
      abertas[esta] = true;
      itens.slice(n).forEach(function (x) { ul.appendChild(h("li", {}, x)); });
      var foco = ul.children[n].querySelector("a,button"); bt.remove(); if (foco) foco.focus({preventScroll: true});
    }}, rotulo || "Mostrar os outros " + (itens.length - n));
    return [ul, bt];
  };

  // ── o movimento ────────────────────────────────────────────────────────────
  NP.anima = function (e, quadros, ms, o) {
    var a = e.animate(quadros, Object.assign({duration: ms, easing: SAI, fill: "backwards"}, o));
    a.finished.catch(function () { /* cancelada: fica como está */ });
    return a;
  };
  NP.espera = function (ms) { return new Promise(function (r) { setTimeout(r, ms); }); };
  NP.surgem = function (onde, seletor) {
    NP.lista(onde.querySelectorAll(seletor || ".pk-linhas>li,.np-sec")).slice(0, 9).forEach(function (e, i) {
      NP.anima(e, [{opacity: 0, transform: "translateY(14px)"}, {opacity: 1, transform: "none"}], 380, {delay: i * 32});
    });
  };

  // ── ler: uma vez só por `validade`, e a tela que volta abre com o que já leu ─────────────────────────────────────
  var guardados = {}, TEMPOS = "nexus.pocket.tempos", tempos = {}, ritmos = {}, pausas = 0;
  document.addEventListener("visibilitychange", function () { pausas++; });       // o celular dormindo e a espera do login não são tempo de leitura
  var PRIMEIRA = {"analise-mes": 100000, "analise-usina": 6000};                // quanto a 1ª leitura costuma levar, até o aparelho aprender o tempo dele
  try { tempos = JSON.parse(localStorage.getItem(TEMPOS)) || {}; } catch (e) { /* sem a memória do navegador: vale o tempo da 1ª vez */ }
  NP.lido = function (chave, ate) { var g = guardados[chave]; return g && g.tem && (!ate || Date.now() - g.em < ate) ? g.dado : null; };      // ate: a idade máxima, em ms
  NP.esquecer = function (comeco) { Object.keys(guardados).forEach(function (k) { if (k.indexOf(comeco) === 0) delete guardados[k]; }); };
  /* `pedir()` devolve a Promise do dado. `validade` em ms: dentro dela o pedido não se repete. `sinal`: quem pediu saiu */
  NP.ler = function (chave, validade, pedir) {
    var g = guardados[chave], t0 = Date.now(), semPausa = pausas;
    if (g && (g.indo || Date.now() - g.em < validade)) return g.indo || Promise.resolve(g.dado);
    g = guardados[chave] = Object.assign(g || {tem: false}, {indo: null});
    g.indo = Promise.resolve().then(pedir).then(function (d) {
      var tipo = chave.split(":")[0];
      g.dado = d; g.tem = true; g.em = Date.now(); g.indo = null;
      if (!ritmos[chave] && semPausa === pausas) tempos[tipo] = media(tempos[tipo], Date.now() - t0);       // a que foi à fonte não entra na média da que já estava pronta
      delete ritmos[chave];
      try { localStorage.setItem(TEMPOS, JSON.stringify(tempos)); } catch (e) { /* idem */ }
      return d;
    }, function (e) { g.indo = null; delete ritmos[chave]; if (!g.tem) delete guardados[chave]; throw e; });
    return g.indo;
  };
  /* a leitura em curso mudou de passo: não havia dado pronto, e ela foi à fonte. Sem isto a barra corria até 99% e parava ali */
  NP.ritmo = function (chave, ms) { ritmos[chave] = {ms: ms, t: performance.now()}; };
  /* a barra de 0 a 100 enquanto a leitura não vem (Levi, 25/12/2026: "para todo tipo de carregamento que for demorar, tem que
     ter uma barra ali contando de 0 a 100%"). Some no 100%, com a tela já pronta por baixo */
  NP.barra = function (chave, texto) {
    var pct = h("span", {"class": "gc-num"}, "0%"), trilho = h("i", {role: "progressbar", "aria-label": texto, "aria-valuemin": 0, "aria-valuemax": 100}), t0 = performance.now(), visto = 0, de = 0, ritmo = null;
    var tipo = chave.split(":")[0], e = h("div", {"class": "np-carga"}, h("span", {role: "status"}, texto), pct, trilho), esperado = Math.max(300, tempos[tipo] || PRIMEIRA[tipo] || 1800);
    function pinta(p) {
      visto = Math.max(visto, p); trilho.style.setProperty("--p", visto / 100);
      pct.textContent = Math.floor(visto) + "%"; trilho.setAttribute("aria-valuenow", Math.floor(visto));
    }
    (function volta() {
      if (!e.isConnected && visto) return;
      if (ritmos[chave] && ritmos[chave] !== ritmo) { ritmo = ritmos[chave]; de = visto; t0 = ritmo.t; esperado = ritmo.ms; }
      pinta(de + (100 - de) * quanto(performance.now() - t0, esperado) / 100); requestAnimationFrame(volta);
    })();
    e.fim = function () { pinta(100); e.remove(); };
    return e;
  };

  /* o Atualizar da linha "Leitura das": o que está na tela fica até a leitura nova chegar, com a barra embaixo do botão. A falha
     avisa ali mesmo e devolve o botão */
  NP.reler = function (bt, chave, pedir, pintar) {
    var linha = bt.closest(".np-lido"), caixa = linha.nextElementSibling, barra = NP.barra(chave, "Lendo de novo");
    if (!caixa || !caixa.classList.contains("np-releu")) linha.after(caixa = h("div", {"class": "np-releu"}));
    bt.disabled = true; NP.por(caixa, barra);
    NP.ler(chave, 0, pedir).then(function (d) {
      var novo, onde = linha.parentNode;
      barra.fim();
      if (!linha.isConnected) return;
      pintar(d, false); novo = onde.querySelector(".np-lido button");
      if (novo && document.activeElement === document.body) novo.focus({preventScroll: true});
    }, function (e) {
      bt.disabled = false; NP.por(caixa, NP.aviso((e.message || "A leitura não veio.") + " Estes são os dados de antes.", true));
      if (document.activeElement === document.body) bt.focus({preventScroll: true});
    });
  };

  /* o pedido às rotas do Nexus: o erro volta com a frase que a tela mostra. A sessão que acabou abre o pop-up de login da
     casca, e a leitura segue sozinha depois dele. O salto (302) do portão não se segue: com a sessão já encerrada ele leva à
     página do Entrar, e a tela recebia "A resposta chegou vazia." no lugar do pop-up */
  NP.pedir = function (caminho, op) {
    return window.nexusPedir(caminho, Object.assign({redirect: "manual"}, op)).then(function (d) {
      if (d) return d;
      throw new Error("A resposta chegou vazia.");
    }).catch(function (e) {
      if (e.status === undefined && e.name === "TypeError") e.message = "Sem internet agora.";
      if (e.status === 0) e.message = "A sua sessão terminou. Entre de novo para continuar.";         // 0 = o salto do portão
      if ((e.status !== 401 && e.status !== 0) || !window.nexusReentrar) throw e;
      pausas++;
      return window.nexusReentrar({tipo: "nexus"}).then(function (ok) { if (ok) return NP.pedir(caminho, op); throw e; });
    });
  };
})();
