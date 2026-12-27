/* Nexus Pocket (27/12/2026): a troca de tela. Lê o endereço (#tempo?u=12), pinta a área certa e cuida do voltar, da barra de
   baixo e da usina em foco, que acompanha a pessoa de uma opção a outra. A abertura, os cartões e o voo entre eles e a barra
   moram no abertura.js; o OS Creator tem a tela dele (oscreator-pocket.js, em #pk) e só divide a barra. */
(function (NP) {
  "use strict";
  var h = NP.h, el = NP.el, raiz = document.documentElement;
  var palco = el("np-palco"), tela = el("np-tela"), telaOs = el("pk"), corpo = el("np-corpo"), pe = el("np-pe"), titulo = el("np-titulo"), voltar = el("np-voltar"), barra = el("np-barra");
  var lugar = el("np-lugar-tela"), usinaBar = el("np-usina"), marca = document.querySelector(".topo .marca");
  var atual = null, trocando = false, indo = null;
  var pilha = [], rolagens = [], frente = [];                                      // os endereços do histórico até aqui, onde cada um ficou, e os de que a pessoa voltou
  NP.R = null;
  if ("scrollRestoration" in history) history.scrollRestoration = "manual";       // quem devolve a rolagem é a tela, depois de pintada

  // ── andar ──────────────────────────────────────────────────────────────────
  /* a janela aberta por cima (a folha, o Falar, a foto) tem um passo só dela no histórico: a rota que ela escolhe entra no lugar dele.
     `indo`: o endereço para onde a pessoa foi, por um link ou uma escolha. O que muda o endereço sem passar por ele é o voltar */
  function comJanela() { return !!(history.state && history.state.janela); }
  function mesma(x, y) { return NP.endereco(valida(NP.rotaDe(x))) === NP.endereco(valida(NP.rotaDe(y))); }      // sem nada no endereço é o início, ou a única opção que a pessoa tem
  NP.vai = function (r) { var e = NP.endereco(r); if (mesma(e, location.hash)) return; indo = e; if (comJanela()) location.replace(e); else location.hash = e; };
  NP.trocar = function (r) {                                                       // sem empilhar: a aba, o dia e o mês
    if (NP.endereco(r) === location.hash) return;
    trocando = true; location.replace(NP.endereco(r));
  };
  document.addEventListener("click", function (ev) {
    var a = ev.target.closest && ev.target.closest("a"), e = a && a.getAttribute("href");
    if (!e || e[0] !== "#" || ev.defaultPrevented || ev.ctrlKey || ev.metaKey || ev.shiftKey) return;
    // a linha da lista e o X da usina trocam a tela debaixo do dedo; a seta do dia e a aba, não: ali os toques seguidos valem
    if (a.id === "np-tirar" || (corpo.contains(a) && !a.hasAttribute("data-troca"))) NP.surda();
    if (!a.hasAttribute("data-troca")) { indo = e; return; }
    ev.preventDefault();
    // o X que leva à lista de onde a pessoa veio é o voltar: a lista abre no ponto em que estava, sem um passo repetido no histórico
    if (pilha.length > 1 && mesma(pilha[pilha.length - 2], e)) history.back(); else NP.trocar(NP.rotaDe(e));
  });
  function acima(r) { return r.det ? {a: r.a, u: r.u, aba: r.aba, mes: r.mes} : {a: r.a}; }
  voltar.addEventListener("click", function () { if (pilha.length > 1) history.back(); else NP.trocar(acima(NP.R)); });
  /* o nome no topo leva ao início do Pocket; já no início, ao Início do Nexus, como em toda tela */
  marca.addEventListener("click", function (ev) {
    if (NP.R.a === "inicio" || NP.AREAS.length < 2 || ev.ctrlKey || ev.metaKey) return;
    ev.preventDefault(); NP.surda(); NP.vai({a: "inicio", u: NP.R.u});               // o segundo toque, já no início, sairia do Pocket
  });

  // ── a barra das áreas ──────────────────────────────────────────────────────
  NP.AREAS.forEach(function (a) { barra.appendChild(h("a", {"data-area": a.id}, NP.ico(a.ico), h("span", {}, a.curto))); });
  if (NP.AREAS.length < 2) barra.remove();
  NP.semBarra = function (sim) { barra.hidden = !!sim; };                          // a ficha do OS Creator usa o rodapé inteiro
  function acender(r) {
    NP.lista(barra.children).forEach(function (b) {
      b.setAttribute("href", NP.endereco({a: b.dataset.area, u: r.u}));
      // a opção acesa não empilha: leva ao começo da mesma área, e o voltar já sai dela
      if (b.dataset.area === r.a) { b.setAttribute("aria-current", "page"); b.setAttribute("data-troca", ""); } else { b.removeAttribute("aria-current"); b.removeAttribute("data-troca"); }
    });
  }

  // ── a volta ────────────────────────────────────────────────────────────────
  /* a página de quem volta ainda está curta quando a tela pinta: a leitura, a lista e a conferência da OS chegam depois, e cada pedaço que
     entra chama o `devolver`. O primeiro toque encerra, e 1 min também: a leitura nova não tira do lugar quem já está lendo */
  var volta = null;
  function rolarA(y) { volta = y ? {y: y, ate: Date.now() + 60000} : null; window.scrollTo(0, y); }
  NP.devolver = function () { if (volta && Date.now() < volta.ate) window.scrollTo(0, volta.y); };
  ["touchstart", "pointerdown", "wheel", "keydown"].forEach(function (q) { window.addEventListener(q, function () { volta = null; }, {capture: true, passive: true}); });
  /* o leitor de tela sabe da tela nova pelo título; quem veio pela barra segue nela */
  function noTitulo(e) { if (!document.activeElement || !document.activeElement.closest("#np-barra")) e.focus({preventScroll: true}); }

  // ── uma tela ───────────────────────────────────────────────────────────────
  /* o que a área recebe para se pintar. `ler` mostra o que já tem na hora e a leitura nova por cima; sem nada, a barra de 0 a
     100. A tela que saiu não pinta mais: a resposta atrasada de uma usina não cai em cima da outra */
  var vistas = {};
  function novaTela(r) {
    var t = {r: r, corpo: corpo, viva: true, dia: NP.hoje(), leituras: []};         // leituras: o que está na tela, para a volta do segundo plano
    t.titulo = function (texto) { titulo.textContent = texto; document.title = texto + " · Nexus Pocket"; };
    t.explica = function (l) { NP.por(el("np-explica"), l.map(function (x) { return h("p", {}, x[0] && h("b", {}, x[0]), x[0] && " ", x[1]); })); };
    t.rodape = function (texto, aoTocar) { NP.por(pe, h("div", {"class": "pk-pe-b"}, NP.botao(texto, "primario", aoTocar))); pe.hidden = false; NP.devolver(); };
    /* {chave, validade, texto, pedir, onde, pintar(dado, quieto), forcar, falhou(erro): sem nada para mostrar}. quieto: sem movimento, porque
       a pessoa já viu esta tela ou a leitura nova entra por cima da que está nela. As abas da usina são lidas juntas: pela origem do dado, a
       segunda aberta nunca se mexeria */
    t.ler = function (o) {
      var onde = o.onde || corpo, velho = o.forcar ? null : NP.lido(o.chave), linha = null, vista = o.chave + NP.endereco(r), quieto = !!vistas[vista];
      vistas[vista] = true;
      t.leituras = t.leituras.filter(function (x) { return (x.onde || corpo) !== onde; }).concat(o);      // uma por lugar: com duas, a mais lenta ficava com a tela
      NP.lista(onde.querySelectorAll(":scope>.np-carga,:scope>.np-falhou")).forEach(function (x) { x.remove(); });
      if (o.forcar) NP.esquecer(o.chave);
      if (velho) o.pintar(velho, quieto); else onde.appendChild(linha = NP.barra(o.chave, o.texto));
      return NP.ler(o.chave, o.validade, o.pedir).then(function (d) {
        if (linha) linha.fim();                                                    // também a de quem já saiu: escondida, ela seguia andando
        if (t.viva && d !== velho && t.leituras.indexOf(o) >= 0) { o.pintar(d, !!velho); NP.devolver(); }
      }).catch(function (e) {
        if (linha) linha.remove();
        if (!t.viva || t.leituras.indexOf(o) < 0) return;
        if (!velho && o.falhou) o.falhou(e);
        if (window.console && !e.status && !e.demorou && e.name !== "TypeError") console.error(e);
        var texto = e.message || "A leitura não veio.";
        // com os dados de antes na tela, o aviso vai no alto: no fim de uma lista comprida ninguém o vê
        onde.insertBefore(h("div", {"class": "np-falhou"}, NP.aviso(velho ? texto + " Estes são os dados de antes." : texto, !velho),
          !e.semVolta && NP.botao("Tentar de novo", "contorno", function () { t.ler(Object.assign({}, o, {forcar: !velho})); })), velho ? onde.firstChild : null);
      });
    };
    return t;
  }

  NP.usinaNaBarra = function (r) {
    var u = r.u && NP.usinas.de(r.u);
    el("np-nome").textContent = u ? u.nome : r.u && !NP.usinas.prontas() ? "Carregando" : r.a === "inicio" ? "Escolher a usina" : "Todas as usinas";
    el("np-tirar").hidden = !r.u;
    el("np-tirar").setAttribute("href", NP.endereco({a: r.a, aba: r.a === "tempo" ? "" : r.aba, mes: r.mes}));      // no tempo real a aba é da usina: a lista não tem
  };

  /* `modo`: "voo" (os cartões já trazem o movimento), "volta" (veio do voltar: a rolagem de antes), "aqui" (a mesma tela, relida) ou nada */
  NP.pintar = function (r, modo) {
    var antes = NP.R || {}, a = NP.areaDe(r.a), os = r.a === "os", def = NP.areas[r.a], aberto = document.querySelector(".gc-explica[open]");
    // só o dia ou o mês mudou: a seta tem de seguir debaixo do dedo. Jogada ao topo, o segundo toque caía no nome e saía da tela
    var fica = !os && modo !== "volta" && ["a", "u", "aba", "det"].every(function (k) { return r[k] === antes[k]; }), y = window.scrollY, seta = fica && corpo.contains(document.activeElement) && document.activeElement.getAttribute("aria-label");
    if (aberto) aberto.open = false;
    if (atual) atual.viva = false;
    if (antes.a === "os" && !os && NP.areas.os.sair) NP.areas.os.sair();
    NP.R = r; acender(r); palco.hidden = false; telaOs.hidden = !os; tela.hidden = os;
    var de = (modo === "volta" && rolagens[pilha.length - 1]) || 0;
    if (os) {
      document.title = a.titulo + " · Nexus Pocket"; NP.semBarra(false); def.entrar(r);
      if (antes.a !== "os") { rolarA(de); if (modo !== "voo") noTitulo(el("pk-titulo")); }
      if (modo !== "voo") mexer(telaOs, r, antes, modo);
      return;
    }
    atual = novaTela(r);
    var dentro = !!r.det;
    NP.semBarra(dentro); voltar.hidden = !dentro; lugar.hidden = dentro;
    if (!fica) { pe.hidden = true; pe.replaceChildren(); }
    if (!dentro) { lugar.appendChild(usinaBar); NP.usinaNaBarra(r); }
    atual.titulo(a.titulo);
    atual.explica(def.explica || []);
    corpo.style.minHeight = fica ? corpo.offsetHeight + "px" : "";                  // e a página não encolhe enquanto a leitura vem
    corpo.replaceChildren();
    def.pintar(atual);
    rolarA(fica ? y : de);
    if (modo === "voo" || modo === "aqui") return;
    seta = seta && NP.lista(corpo.querySelectorAll("a[data-troca][aria-label]")).filter(function (e) { return e.getAttribute("aria-label") === seta; })[0];
    if (seta) seta.focus({preventScroll: true});
    else noTitulo(titulo);
    mexer(corpo, r, antes, modo);
  };
  /* a tela entra do lado para onde a pessoa andou: para dentro, da direita; de volta, da esquerda; entre áreas, a ordem da barra */
  function mexer(onde, r, antes, modo) {
    var ids = NP.AREAS.map(function (a) { return a.id; }), lado = modo === "volta" ? -1 : antes.a !== r.a ? (ids.indexOf(r.a) > ids.indexOf(antes.a) ? 1 : -1) : r.det && !antes.det ? 1 : 0;
    NP.anima(onde, [{opacity: 0, transform: lado ? "translateX(" + lado * 34 + "px)" : "translateY(12px)"}, {opacity: 1, transform: "none"}], 340);
  }

  /* no iPhone o gesto de voltar é um passo do histórico: sem um a mais, ele fechava a janela e saía da tela junto. O passo sai com ela */
  NP.comPasso = function (d) {
    if (!comJanela()) history.pushState({janela: 1}, "");
    d.addEventListener("close", function () {
      if (!comJanela() || document.querySelector("dialog[open]")) return;
      history.replaceState(null, ""); history.back();                              // sem a marca, duas janelas fechadas juntas voltariam duas telas
    }, {once: true});
  };
  /* o voltar também fecha o Menu: ele cobre a página toda, e a tela trocava por trás sem a pessoa ver */
  function fecharJanelas() { var m = el("abre-menu"); if (m) m.checked = false; NP.usinas.fecharFolha(); NP.fecharFoto(); }
  window.addEventListener("popstate", function () { if (!comJanela()) fecharJanelas(); });
  /* a janela sai no primeiro toque; o segundo, de quem toca duas vezes, caía no que estava atrás dela, e ali podia estar o "Criar OS".
     O card da OS não é um dialog: quem o abre chama a `surda` ao fechar */
  var fechou = 0, surdaAte = 0;
  NP.surda = function () {
    surdaAte = performance.now() + 400; raiz.classList.add("np-fechou"); clearTimeout(fechou);
    fechou = setTimeout(function () { raiz.classList.remove("np-fechou"); }, 400);
  };
  // com o celular ocupado em pintar a tela, o segundo toque só chega depois dos 400 ms: vale a hora em que o dedo tocou
  window.addEventListener("click", function (ev) { if (ev.isTrusted && ev.timeStamp < surdaAte && !ev.target.closest("dialog")) { ev.preventDefault(); ev.stopPropagation(); } }, true);
  window.addEventListener("close", NP.surda, true);
  // e já no clique que fechou a janela: o aviso `close` vem depois, e com o celular ocupado os dois toques no "Pronto" chegavam juntos,
  // antes dele. O segundo caía no "Criar OS" de trás e criava a OS
  document.addEventListener("click", function (ev) { if (ev.composedPath().some(function (x) { return x.tagName === "DIALOG" && !x.open; })) NP.surda(); });

  /* o card da OS por cima de qualquer área (o mesmo do OS Creator, que só vem na página de quem o tem). O card não ouve o
     voltar do celular, que trocaria a tela de baixo: entra um passo a mais no histórico, e ele sai junto com o card */
  NP.abreOs = function () { return !!window.NexusOsCard; };
  NP.abrirOs = function (folio, status, mudou) {
    history.pushState({card: 1}, "");
    window.addEventListener("popstate", function () { window.NexusOsCard.fechar(); }, {once: true});
    window.NexusOsCard.abrirFolio(folio, {status: status || "", aoFechar: function (m) {
      NP.surda();
      if (m && mudou) mudou();
      if (history.state && history.state.card) history.back();
    }});
  };

  // ── o endereço mudou ───────────────────────────────────────────────────────
  function valida(r) {
    if (r.a !== "inicio" && !NP.areaDe(r.a)) r = {a: "inicio", u: r.u};            // opção que o acesso não dá, ou endereço velho
    return r.a === "inicio" && NP.AREAS.length === 1 ? Object.assign(NP.rotaDe(""), {a: NP.AREAS[0].id}) : r;      // uma opção só: direto nela
  }
  /* o celular descarrega a aba em segundo plano. A página que volta sabe o que há atrás dela e onde cada lista ficou; sem isso o X abria
     a lista no alto, e o voltar seguinte não fazia nada. Quem chega por um link começa do zero */
  var PASSOS = "nexus.pocket.passos";
  function guardar() { try { sessionStorage.setItem(PASSOS, JSON.stringify([pilha, rolagens])); } catch (e) { /* sem a memória da aba */ } }
  function deAntes() {
    var n = performance.getEntriesByType("navigation")[0], g = null;
    try { g = JSON.parse(sessionStorage.getItem(PASSOS)); } catch (e) { /* idem */ }
    if (!g || !n || n.type === "navigate" || g[0][g[0].length - 1] !== location.hash) return false;
    pilha = g[0]; rolagens = g[1]; return true;
  }
  function mudou() {
    var novo = location.hash, r = valida(NP.rotaDe(novo)), casa = raiz.classList.contains("np-casa"), modo = "", i = pilha.lastIndexOf(novo);
    if (i >= 0 && i === pilha.length - 1) { trocando = false; return; }            // o segundo aviso do mesmo endereço: a tela já é a dele
    rolagens[pilha.length - 1] = window.scrollY;
    if (trocando) pilha[pilha.length - 1] = novo;
    else if (indo === novo) { rolagens.length = pilha.length; pilha.push(novo); frente = []; }
    else if (i < 0 && frente[0] === novo) pilha.push(frente.shift());              // o avançar do navegador
    else if (i < 0) { modo = "volta"; pilha = [novo]; rolagens = []; frente = []; }      // um passo que esta página não conhece
    else { modo = "volta"; frente = pilha.splice(i + 1).concat(frente); }
    trocando = false; indo = null; guardar();
    fecharJanelas();
    if (r.a === "inicio") { if (casa) NP.casa.repintar(r); else NP.casa.pousar(r); return; }
    if (casa && !r.det) NP.casa.voar(r); else { if (casa) NP.casa.sair(); NP.pintar(r, modo); }
  }
  NP.sairDaTela = function () { if (atual) atual.viva = false; atual = null; if (NP.R && NP.R.a === "os" && NP.areas.os.sair) NP.areas.os.sair(); };
  /* o celular guarda a aba viva por horas: na volta, o que venceu é lido de novo, sem tirar a pessoa do lugar. Sem isso o início
     dizia "3 feitas hoje" das rondas de ontem */
  var saiu = 0;
  function aVolta() {
    if (document.hidden) { saiu = Date.now(); rolagens[pilha.length - 1] = window.scrollY; guardar(); return; }
    if (Date.now() - saiu < 60000 || !NP.R || document.querySelector("dialog[open]")) return;
    if (NP.R.a === "inicio") return NP.casa.repintar(NP.R);
    var t = atual;
    if (!t || !t.viva) return;                                                     // o OS Creator cuida da tela dele
    if (t.dia !== NP.hoje()) return NP.pintar(NP.R, "aqui");                       // virou o dia: "Hoje" é outro
    t.leituras.splice(0).filter(function (o) { return (o.onde || corpo).isConnected; }).forEach(function (o) {
      var antes = NP.lido(o.chave);
      t.leituras.push(o);
      if (antes) NP.ler(o.chave, o.validade, o.pedir).then(function (d) { if (t.viva && d !== antes && t.leituras.indexOf(o) >= 0) o.pintar(d, true); }, function () { /* a de antes segue, com a hora dela */ });
    });
  }
  /* começa depois de todas as áreas se registrarem (o último script da página) */
  NP.comecar = function () {
    if (history.state && (history.state.janela || history.state.card)) history.back();      // recarregou com a janela ou o card aberto: o passo dele sai
    window.addEventListener("hashchange", mudou);
    document.addEventListener("visibilitychange", aVolta);
    var r = valida(NP.rotaDe(location.hash)), recarregou = deAntes();
    if (!recarregou) { pilha.push(location.hash); guardar(); }
    NP.usinas.carregar();
    if (r.a === "inicio") NP.casa.abrir(r); else { NP.casa.sair(); NP.pintar(r, recarregou ? "volta" : ""); }
  };
})(window.NP);
