/* A casa do Nexus Pocket (27/12/2026). Levi: "algo bem animado, então vai carregar uma animação ali central do nexus, nome
   nexus, com um símbolo da grid em cima. Depois vai vir os cards suspensos [...] e a pessoa clica e vai ser levado para lá".
   1. O símbolo da Grid se desenha num traço só, o nome sobe embaixo dele, e os dois vão para o topo enquanto a luz acende o
      campo de trackers (campo.js) e os cartões giram até ficar de frente, como a mesa de um tracker. Um toque pula.
   2. O cartão tocado vira a tela e os outros descem para a barra de baixo; no caminho de volta, a barra se abre em cartões.
   A abertura inteira é só na 1ª vez de cada acesso, a regra dele para a do Nexus (30/11/2026: "só na primeira abertura, não
   precisa ser a cada atualização"); depois os cartões só sobem. O número de cada cartão entra quando a leitura dele chega. */
(function (NP) {
  "use strict";
  var h = NP.h, el = NP.el, lista = NP.lista, anima = NP.anima, espera = NP.espera, raiz = document.documentElement, VAI = "cubic-bezier(.65,0,.2,1)";
  var inicio = el("np-inicio"), cartoes = el("np-cartoes"), pergunta = el("np-pergunta"), lugarInicio = el("np-lugar-inicio"), usinaBar = el("np-usina"), abre = el("np-abre"), nome = el("np-abre-nome");
  var barra = el("np-barra"), palco = el("np-palco"), tela = el("np-tela"), telaOs = el("pk"), tinta = el("np-campo");
  var topo = document.querySelector(".topo"), marca = topo.querySelector(".marca"), JA = "nexus.pocket.aberto";
  var flutua = [], abrindo = false, voando = false, vez = 0, pedido = 0;

  // ── os cartões ─────────────────────────────────────────────────────────────
  function montarCartoes() {
    var n = NP.AREAS.length;
    NP.por(cartoes, NP.AREAS.map(function (a, i) {
      return h("a", {"class": "np-it" + (n % 2 && i === n - 1 ? " np-it--larga" : ""), "data-area": a.id}, h("span", {"class": "np-f"}, h("span", {"class": "np-brilho"})), NP.ico(a.ico),
        h("span", {"class": "np-n"}, a.nome), h("span", {"class": "np-v"}), h("span", {"class": "np-d"}));
    }));
  }
  /* o número de cada cartão: o da operação ou, com a usina escolhida, o dela. Chega cada um a seu tempo */
  function numeros(r) {
    var minha = ++pedido, u = r.u ? NP.usinas.de(r.u) : null;
    lista(cartoes.children).forEach(function (e) {
      var id = e.dataset.area, v = e.querySelector(".np-v"), d = e.querySelector(".np-d");
      e.setAttribute("href", NP.endereco({a: id, u: r.u, aba: id === "os" && r.u ? "os" : ""}));      // com a usina escolhida, o cartão diz "Criar OS nesta usina"
      function por(x) {
        if (minha !== pedido) return;
        var novo = (x.v == null ? "" : String(x.v)) + "|" + x.d, mudou = e.dataset.visto !== novo;
        e.dataset.visto = novo;
        v.className = "np-v" + (x.texto ? " np-v--texto" : "") + (x.tom ? " t-" + x.tom : "");
        v.textContent = x.v == null ? "" : x.v; d.textContent = x.d || "";
        if (mudou && !voando) [v, d].forEach(function (q, i) { anima(q, [{opacity: 0, transform: "translateY(8px)"}, {opacity: 1, transform: "none"}], 380, {delay: i * 40}); });
      }
      if (e.dataset.usina !== r.u) { e.dataset.usina = r.u; e.dataset.visto = v.textContent = d.textContent = ""; }      // o número é da usina de antes: melhor o traço da espera
      if (r.u && !u && !NP.usinas.prontas()) return;                 // a lista de usinas ainda vem: quem chama de novo é ela
      e.setAttribute("aria-busy", "true");
      if (!e.dataset.visto) v.className = "np-v np-v--espera";
      Promise.resolve().then(function () { return NP.areas[id].cartao(u); }).then(por, function () { por({v: "—", d: "sem leitura agora"}); })
        .then(function () { if (minha === pedido) e.removeAttribute("aria-busy"); });
    });
  }
  function flutuar() {
    parar();
    lista(cartoes.children).forEach(function (e, i) {
      flutua.push(e.animate([{transform: "translateY(0) rotateX(0deg)"}, {transform: "translateY(-6px) rotateX(2.2deg)"}], {duration: 2300 + i * 310, delay: i * 180, direction: "alternate", iterations: Infinity, easing: "ease-in-out"}));
    });
  }
  function parar() { flutua.splice(0).forEach(function (a) { a.cancel(); }); }
  function subirCartoes(atraso, ms) {
    lista(cartoes.children).forEach(function (e, i) {
      // o cartão sobe de trás e gira até ficar de frente; o brilho corre o vidro no fim
      anima(e.querySelector(".np-brilho"), [{transform: "translateX(-60%)"}, {transform: "translateX(60%)"}], 700, {delay: atraso + i * 75 + ms * .45, easing: "ease-in-out", fill: "both"});
      anima(e, [{opacity: 0, transform: "translateY(110px) rotateX(-78deg) scale(.86)"}, {opacity: 1, offset: .35}, {opacity: 1, transform: "none"}], ms, {delay: atraso + i * 75, easing: "cubic-bezier(.2,1.05,.3,1)"});
    });
    lista(pergunta.children).forEach(function (s, i) { anima(s, [{opacity: 0, transform: "translateY(18px)"}, {opacity: 1, transform: "none"}], 520, {delay: Math.max(0, atraso - 40) + i * 90}); });
    anima(usinaBar, [{opacity: 0, transform: "translateY(90px)"}, {opacity: 1, transform: "none"}], 700, {delay: atraso + 480});
  }

  // ── a abertura ─────────────────────────────────────────────────────────────
  function jaAbriu() { try { return sessionStorage.getItem(JA) === "1"; } catch (e) { return false; } }
  async function abertura() {
    var minha = ++vez, svg = abre.querySelector("svg"), sai = lista(topo.children).filter(function (x) { return x !== marca; });
    abrindo = true; NP.campo.apagar();
    // o nome se desenha com a letra dele: sem ela, a palavra pularia de tamanho no meio do voo
    await Promise.race([document.fonts ? Promise.all([document.fonts.load("800 46px Raleway"), document.fonts.ready]).catch(function () { /* o arquivo da letra caiu: segue com a do aparelho */ }) : 0, espera(1500)]);
    if (minha !== vez) return;
    raiz.classList.add("np-desenha");
    lista(abre.querySelectorAll(".np-traco")).forEach(function (t, i) {
      var L = t.getTotalLength() + 2, k = [[0, 430], [340, 260], [540, 560]][i];
      t.style.strokeDasharray = L + " " + (L + 200); t.style.strokeDashoffset = 0;
      anima(t, [{strokeDashoffset: L}, {strokeDashoffset: 0}], k[1], {delay: k[0], easing: ["ease-in", "linear", "cubic-bezier(.16,1,.3,1)"][i]});
    });
    lista(nome.children).forEach(function (s, i) { anima(s, [{opacity: 0, transform: "translateY(26px)"}, {opacity: 1, transform: "none"}], 520, {delay: 520 + i * 55, fill: "both"}); });
    await espera(1420); if (minha !== vez) return;
    subir(svg, marca.querySelector("img").getBoundingClientRect(), marca.querySelector(".marca-nexus").getBoundingClientRect(), 780);
    NP.campo.acender(1500, 60);
    await espera(420); if (minha !== vez) return;
    raiz.classList.add("np-montando"); raiz.classList.remove("np-abrindo"); marca.style.opacity = 0;
    subirCartoes(160, 820);
    sai.forEach(function (x) { anima(x, [{opacity: 0}, {opacity: 1}], 400, {delay: 420}); });
    await espera(345); if (minha !== vez) return;
    raiz.classList.remove("np-desenha"); marca.style.opacity = "";
    anima(marca.querySelector(".np-sufixo"), [{opacity: 0, transform: "translateX(-6px)"}, {opacity: .62, transform: "none"}], 420);
    await espera(1250); if (minha !== vez) return;
    raiz.classList.remove("np-montando"); abrindo = false; flutuar();
  }
  /* o símbolo sobe para o canto e o nome dá a volta nele: sai de baixo, passa à direita e encosta, sem um cruzar o outro */
  function subir(svg, b, d, ms) {
    function e(p) { p = Math.max(0, Math.min(1, p)); return p < .5 ? 4 * p * p * p : 1 - Math.pow(2 - 2 * p, 3) / 2; }
    function l(x, y, t) { return x + (y - x) * t; }
    // a imagem do topo é cortada no símbolo (nexus.css, object-fit): quem dá a medida é a altura dela
    var a = svg.getBoundingClientRect(), c = nome.getBoundingClientRect(), k = b.height / a.height, letra = parseFloat(getComputedStyle(marca.querySelector(".marca-nexus")).fontSize) / 46;
    var ax = a.left + a.width / 2, ay = a.top + a.height / 2, bx = b.left + a.width * k / 2, by = b.top + b.height / 2, meio = c.left + c.width / 2, S = [], N = [];
    var r0 = c.top + c.height / 2 - ay, r1x = (d.left + c.width * letra / 2 - bx) / k, r1y = (d.top + d.height / 2 - by) / k;
    for (var i = 0; i <= 30; i++) {
      var p = i / 30, t = e(p), K = l(1, k, t), n = l(1, letra, t), sx = l(ax, bx, t), sy = l(ay, by, t);
      var nx = Math.min(sx + K * r1x * e(p / .68), innerWidth - 14 - c.width * n / 2), ny = sy + K * l(r0, r1y, e((p - .24) / .76));
      S.push({transform: "translate(" + (sx - a.width * K / 2 - a.left) + "px," + (sy - a.height * K / 2 - a.top) + "px) scale(" + K + ")"});
      N.push({transform: "translate(" + (nx - c.width * n / 2 - meio) + "px," + (ny - c.height * n / 2 - c.top) + "px) scale(" + n + ")"});
    }
    anima(svg, S, ms, {easing: "linear", fill: "both"}); anima(nome, N, ms, {easing: "linear", fill: "both"});
  }
  /* um toque durante a abertura já mostra os cartões */
  function pular() {
    if (!abrindo) return;
    abrindo = false; vez++;
    lista(abre.querySelectorAll("svg,.np-traco,span")).concat(nome).forEach(function (x) { x.getAnimations().forEach(function (a) { a.cancel(); }); });
    lista(cartoes.querySelectorAll("*")).concat(lista(cartoes.children), lista(pergunta.children), usinaBar, lista(topo.children)).forEach(function (x) { x.getAnimations().forEach(function (a) { a.cancel(); }); });
    marca.style.opacity = ""; raiz.classList.remove("np-abrindo", "np-montando", "np-desenha");
    NP.campo.parado(); flutuar();
  }
  // o toque às cegas só pula: o clique dele chega depois, e cairia no cartão ou no Falar que acabou de aparecer debaixo do dedo. No cartão que já
  // se vê, subindo, ele abre
  function engolir(ev) { ev.preventDefault(); ev.stopPropagation(); }
  function aVista(q) { for (; q && q !== raiz; q = q.parentElement) if (+getComputedStyle(q).opacity < 0.5) return false; return true; }
  addEventListener("pointerdown", function (ev) {
    if (!abrindo) return;
    var alvo = ev.target.closest("a,button"), cego = raiz.classList.contains("np-abrindo") || !alvo || !aVista(alvo);
    pular();
    if (!cego) return;
    addEventListener("click", engolir, {capture: true, once: true});
    setTimeout(function () { removeEventListener("click", engolir, true); }, 700);
  }, true);
  addEventListener("keydown", pular, true);

  // ── o cartão vira a tela, e os cartões viram a barra ───────────────────────
  function caixa(q) { var b = q.getBoundingClientRect(); return {l: b.left, t: b.top, w: b.width, h: b.height, r: b.right, b: b.bottom}; }
  async function voar(r) {
    // a tela de chegada já nasce no lugar dela, por baixo; quem anda são os cartões, a usina e o fundo
    pular();                                                         // a rota pode mudar no meio da abertura (o voltar, um link): ela não fica por cima da área
    var minha = ++vez, MS = 560, its = lista(cartoes.children), foco = NP.AREAS.indexOf(NP.areaDe(r.a));
    voando = true; parar();
    var de = its.map(function (e) { return {f: caixa(e), i: caixa(e.querySelector("i.ph")), n: caixa(e.querySelector(".np-n"))}; });
    // a usina não atravessa os cartões: a de baixo sai por onde está (uma cópia) e a do alto chega com o título
    var copia = usinaBar.cloneNode(true); lista(copia.querySelectorAll("[id]")).concat(copia).forEach(function (x) { x.removeAttribute("id"); });
    lugarInicio.replaceChildren(copia);
    raiz.classList.add("np-voando"); raiz.classList.remove("np-casa");
    NP.pintar(r, "voo");
    var itens = lista(barra.children), alvo = itens.map(function (b) { var ic = b.querySelector("i"); return {b: caixa(b), i: caixa(ic), n: caixa(b.querySelector("span")), cor: getComputedStyle(ic).color}; });
    var alto = topo.getBoundingClientRect().bottom, larg = document.documentElement.clientWidth;
    its.forEach(function (e, i) {
      var o = {duration: MS, delay: Math.abs(i - foco) * 26, easing: VAI, fill: "both"}, d = de[i], a = alvo[i], f = e.querySelector(".np-f"), ic = e.querySelector("i.ph"), n = e.querySelector(".np-n"), fim = MS + o.delay;
      e.style.zIndex = i === foco ? 1 : 3;
      if (i === foco) f.animate([{inset: "0px", borderRadius: "14px", opacity: 1}, {opacity: 1, offset: .55}, {inset: (alto - d.f.t) + "px " + (d.f.r - larg) + "px " + (d.f.b - innerHeight) + "px " + -d.f.l + "px", borderRadius: "0px", opacity: 0}], o);
      else f.animate([{transform: "none", opacity: 1}, {opacity: 1, offset: .45}, {transform: "translate(" + (a.b.l - d.f.l) + "px," + (a.b.t - d.f.t) + "px) scale(" + a.b.w / d.f.w + "," + a.b.h / d.f.h + ")", opacity: 0}], o);
      ic.animate([{transform: "none"}, {transform: "translate(" + (a.i.l - d.i.l) + "px," + (a.i.t - d.i.t) + "px) scale(" + a.i.w / d.i.w + ")", color: a.cor}], o);
      n.animate([{transform: "none", opacity: 1}, {opacity: 1, offset: .3}, {transform: "translate(" + (a.n.l - d.n.l) + "px," + (a.n.t - d.n.t) + "px) scale(" + Math.min(1, a.n.w / d.n.w) + ")", opacity: 0}], o);
      lista(e.querySelectorAll(".np-v,.np-d")).forEach(function (x) { x.animate([{opacity: 1}, {opacity: 0}], {duration: 130, fill: "both"}); });
      // o ícone da barra só aparece quando o que veio do cartão chega em cima dele
      anima(itens[i].querySelector("i"), [{opacity: 0}, {opacity: 0, offset: .985}, {opacity: 1}], fim, {easing: "linear"});
      anima(itens[i].querySelector("span"), [{opacity: 0}, {opacity: 0, offset: .6}, {opacity: 1}], fim, {easing: "linear"});
    });
    var chega = r.a === "os" ? telaOs : tela;
    anima(pergunta, [{opacity: 1, transform: "none"}, {opacity: 0, transform: "translateY(-14px)"}], 200, {fill: "both"});
    anima(barra, [{transform: "translateY(100%)", opacity: 0}, {transform: "none", opacity: 1}], MS, {easing: VAI});
    anima(copia, [{opacity: 1, transform: "none"}, {opacity: 0, transform: "translateY(46px)"}], 240, {fill: "both", easing: "ease-in"});
    anima(tinta, [{opacity: 1}, {opacity: 0}], MS * .75, {fill: "both", easing: "ease-in"});
    lista(chega.children).forEach(function (x, i) { anima(x, [{opacity: 0, transform: "translateY(" + (12 + i * 4) + "px)"}, {opacity: 1, transform: "none"}], 440, {delay: 300 + i * 40}); });
    await espera(MS + 26 * Math.max(foco, NP.AREAS.length - 1 - foco) + 30);
    if (minha !== vez) return;
    assentar();
    if (document.activeElement === document.body) el(r.a === "os" ? "pk-titulo" : "np-titulo").focus({preventScroll: true});
  }
  function assentar() {
    raiz.classList.remove("np-voando"); lugarInicio.replaceChildren(); voando = false;
    [tinta, pergunta].forEach(function (x) { x.getAnimations().forEach(function (a) { a.cancel(); }); });
    montarCartoes();                                                 // os que voaram ficaram na barra: os do próximo pouso são outros
  }
  /* de volta ao início: a barra se abre em cartões, cada um saindo do seu item */
  async function pousar(r) {
    var minha = ++vez, de = barra.isConnected && !barra.hidden && lista(barra.children).map(caixa), veio = NP.R && NP.R.a;
    if (raiz.classList.contains("np-voando")) assentar();
    NP.sairDaTela(); NP.R = r; voando = true; palco.hidden = true;
    raiz.classList.add("np-casa"); window.scrollTo(0, 0); document.title = "Nexus Pocket";
    lugarInicio.replaceChildren(usinaBar); NP.usinaNaBarra(r); montarCartoes(); numeros(r); NP.campo.parado();
    lista(cartoes.children).forEach(function (e, i) {
      var p = caixa(e), b = de && de[i], dx = b ? b.l + b.w / 2 - p.l - p.w / 2 : 0, dy = b ? b.t + b.h / 2 - p.t - p.h / 2 : 90;
      anima(e, [{opacity: 0, transform: "translate(" + dx + "px," + dy + "px) scale(.3)"}, {opacity: 1, offset: .35}, {opacity: 1, transform: "none"}], 640, {delay: i * 38});
    });
    lista(cartoes.children).forEach(function (e) { if (e.dataset.area === veio) e.focus({preventScroll: true}); });      // o teclado segue de onde a pessoa veio
    anima(usinaBar, [{opacity: 0, transform: "translateY(60px)"}, {opacity: 1, transform: "none"}], 520, {delay: 170});
    anima(tinta, [{opacity: 0}, {opacity: 1}], 600);
    anima(pergunta, [{opacity: 0, transform: "translateY(10px)"}, {opacity: 1, transform: "none"}], 420, {delay: 160});
    await espera(840);
    if (minha === vez) { voando = false; flutuar(); }
  }

  cartoes.addEventListener("click", function (ev) { if (voando || abrindo) ev.preventDefault(); });
  cartoes.addEventListener("pointerdown", function (ev) {
    var b = ev.target.closest(".np-it");
    if (b && !abrindo && !voando) anima(b.querySelector(".np-f"), [{transform: "none"}, {transform: "translate(2%,2%) scale(.96)"}, {transform: "none"}], 260);
  });

  NP.casa = {
    abrir: function (r) {
      var inteira = !jaAbriu();
      try { sessionStorage.setItem(JA, "1"); } catch (e) { /* sem a memória da aba: abre inteira da próxima vez */ }
      raiz.classList.add("np-casa"); if (inteira) raiz.classList.add("np-abrindo");       // o endereço podia ser o de uma opção que o acesso não dá
      NP.R = r; document.title = "Nexus Pocket"; montarCartoes(); numeros(r); NP.usinaNaBarra(r);
      if (inteira) return abertura();
      raiz.classList.remove("np-abrindo"); NP.campo.parado(); subirCartoes(0, 620);
      vez++; var minha = vez; espera(1100).then(function () { if (minha === vez) flutuar(); });
    },
    /* a usina mudou, ou a lista de usinas chegou */
    repintar: function (r) { NP.R = r; NP.usinaNaBarra(r); numeros(r); },
    sair: function () { vez++; abrindo = voando = false; parar(); raiz.classList.remove("np-casa", "np-abrindo", "np-montando", "np-desenha"); marca.style.opacity = ""; },
    voar: voar, pousar: pousar
  };
})(window.NP);
