/* ===== O movimento do Monitoramento do COS, no desenho do protótipo v4 (aprovado pelo dono em 16/12/2026) =====
   A tela e o que ela faz são os do Nexus. Daqui vêm só o movimento e o acabamento do protótipo:
   - a entrada coreografada, a curva que se desenha e os números que contam;
   - a mola e a inclinação do cartão, os botões com ímã, os cartões e a faixa que andam com a rolagem;
   - a camada de cor que respira e muda com o caso, a rolagem suave, a barra de leitura e o voltar ao topo;
   - a troca de 30 s com movimento: o cartão que mudou de grupo viaja ao lugar novo, o contorno acende na cor do caso, o
     aviso do topo diz o que aconteceu e a cor de fundo acompanha;
   - a janela dos inversores abrindo como a ficha, com o esqueleto, as partículas, o conteúdo em cascata e o desenho da
     ficha (o cabeçalho, a faixa de números, a tabela dos inversores).
   SÓ a aba Monitoramento (o dono: "no nexus é pra alterar so a aba de monitoramento do COS, nada além disso"): o que é
   fixo na tela fica na coluna da aba (`--mv-esq`), e o menu e o topo do Nexus não são tocados. Nada aqui pede dado nem
   muda o que a tela mostra: os números da janela saem da curva e da leitura ao vivo que o inversores.js já tem
   (`window.NexusCosJanela`). Sem o GSAP (a rede que não deixou o arquivo chegar), a tela fica como o Nexus a desenha. */
(function () {
  "use strict";
  var ESCOPO = document.querySelector(".cos-mon-v4"), HTML = document.documentElement, SVGNS = "http://www.w3.org/2000/svg";
  var corpo = document.getElementById("cos-mon-corpo");
  if (!ESCOPO || !corpo || !window.gsap || !window.Flip || !window.ScrollTrigger) { return; }
  gsap.registerPlugin(Flip, ScrollTrigger);
  var cor = function (n) { return getComputedStyle(ESCOPO).getPropertyValue(n).trim(); };
  /* a coluna da aba: a borda esquerda do conteúdo (à direita do menu do Nexus) e a altura do topo, para o que é fixo na
     tela (a camada de cor, a barra de leitura, as partículas) não passar por cima do menu nem do topo */
  var conteudo = ESCOPO.closest("main") || ESCOPO;
  function coluna() { ESCOPO.style.setProperty("--mv-esq", Math.max(0, Math.round(conteudo.getBoundingClientRect().left)) + "px"); }
  coluna(); addEventListener("resize", coluna);
  if (window.ResizeObserver) { new ResizeObserver(coluna).observe(conteudo); }
  function esq() { return parseFloat(ESCOPO.style.getPropertyValue("--mv-esq")) || 0; }
  function topo() { var t = parseFloat(getComputedStyle(HTML).getPropertyValue("--topo")); return isNaN(t) ? 0 : t; }
  var rgbDe = function (n) { var c = cor(n); if (c.charAt(0) === "#") { var h = c.slice(1); if (h.length === 3) { h = h.replace(/./g, "$&$&"); }
      return [0, 2, 4].map(function (i) { return parseInt(h.substr(i, 2), 16); }).join(","); }
    var m = /rgba?\(([^)]+)\)/.exec(c); return m ? m[1].split(",").slice(0, 3).join(",") : "158,203,59"; };

  /* ── o degradê da curva do cartão: um só, para todas ── */
  var defs = document.createElementNS(SVGNS, "svg");
  defs.setAttribute("width", "0"); defs.setAttribute("height", "0"); defs.setAttribute("aria-hidden", "true");
  defs.style.cssText = "position:absolute;width:0;height:0";
  defs.innerHTML = '<defs><linearGradient id="mv-grad-curva" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style="stop-color:var(--verde);stop-opacity:var(--mv-graf-a)"/><stop offset="1" style="stop-color:var(--verde);stop-opacity:0"/></linearGradient></defs>';
  ESCOPO.appendChild(defs);

  /* ── o kW com a unidade menor, como no protótipo. O Nexus escreve "954 kW" num texto só, e a leitura ao vivo o
     reescreve de 3 em 3 s: a unidade volta sozinha, e o rodapé do cartão acende de leve a cada leitura ── */
  var RX_KW = /^([\d.,]+|—)\s*(kW|MW|GW)$/;
  function comUnidade(el) {
    if (el.querySelector("small")) { return; }
    var m = RX_KW.exec(el.textContent.trim()); if (!m) { return; }
    el.textContent = "";
    var v = document.createElement("span"); v.className = "v"; v.textContent = m[1];
    var s = document.createElement("small"); s.textContent = m[2];
    el.appendChild(v); el.appendChild(document.createTextNode(" ")); el.appendChild(s);
  }
  function unidades(raiz) { [].forEach.call(raiz.querySelectorAll(".cos-mon-kw, .cos-mon-at-i .kw"), comUnidade); }
  new MutationObserver(function (ms) {
    ms.forEach(function (m) {
      var el = m.target.nodeType === 3 ? m.target.parentNode : m.target;
      var kw = el && el.closest && el.closest(".cos-mon-kw, .cos-mon-at-i .kw");
      if (!kw || kw.querySelector("small")) { return; }
      comUnidade(kw);
      var card = kw.closest(".cos-mon-u"), d = card && card.querySelector(".cos-mon-u-pe .det");
      if (d) { d.classList.remove("mv-vivo"); void d.offsetWidth; d.classList.add("mv-vivo"); }
    });
  }).observe(corpo, { subtree: true, childList: true, characterData: true });

  /* ── a curva se desenha da esquerda para a direita ── */
  function desenhar(lista, atraso) {
    lista.forEach(function (sv, i) {
      gsap.fromTo(sv, { clipPath: "inset(0% 100% 0% 0%)" }, { clipPath: "inset(0% 0% 0% 0%)", duration: .85,
        delay: (atraso || 0) + Math.min(i, 40) * .012, ease: "power2.out", clearProps: "clipPath" });
    });
  }
  /* ── os números contam de zero até o valor ── */
  function contar(els, atraso) {
    [].forEach.call(els, function (el) {
      var alvoEl = el.querySelector(".v") || el, t = alvoEl.textContent.trim(), m = /^(\d[\d.]*(?:,\d+)?)(.*)$/.exec(t);
      if (!m) { return; }
      var alvo = parseFloat(m[1].replace(/\./g, "").replace(",", ".")), dec = (m[1].split(",")[1] || "").length, resto = m[2], o = { v: 0 };
      if (el._conta) { el._conta.kill(); }
      el._conta = gsap.to(o, { v: alvo, duration: 1.2, delay: atraso || 0, ease: "expo.out",
        onUpdate: function () {
          var n = o.v.toLocaleString("pt-BR", { minimumFractionDigits: dec, maximumFractionDigits: dec });
          alvoEl.textContent = n + resto; } });
    });
  }

  /* ── a entrada coreografada ── */
  function entrada() {
    gsap.from(".cn-cab", { y: 14, opacity: 0, duration: .65, ease: "power3.out", delay: .05, clearProps: "transform,opacity" });
    /* a faixa de números do v2: os cartões sobem em cascata e o número conta */
    gsap.from(corpo.querySelectorAll(".cos-mon-faixa .cos-mon-sum"), { opacity: 0, y: 18, duration: .7, ease: "expo.out", stagger: .07, delay: .15, clearProps: "transform,opacity" });
    contar(corpo.querySelectorAll(".cos-mon-faixa .n:not([data-inv])"), .3);
    gsap.from(corpo.querySelectorAll(".cn-filtros, .cn-chips"), { y: 12, opacity: 0, duration: .6, ease: "power3.out", stagger: .08, delay: .2, clearProps: "transform,opacity" });
    var cards = corpo.querySelectorAll(".cos-mon-at-i, .cos-mon-u");
    gsap.from(cards, { opacity: 0, y: 26, scale: .96, duration: .85, ease: "expo.out", stagger: { each: .004, from: "start" }, delay: .22, clearProps: "opacity,scale" });
    desenhar([].slice.call(corpo.querySelectorAll(".cos-mon-u .cos-curva")), .35);
  }

  /* ── a mola e a inclinação do cartão (por delegação: o corpo troca a cada 30 s) ── */
  var sobre = null;
  corpo.addEventListener("pointerover", function (e) {
    var c = e.target.closest && e.target.closest(".cos-mon-u, .cos-mon-at-i");
    if (!c || c === sobre) { return; }
    if (sobre) { solta(sobre); }
    sobre = c; gsap.to(c, { scale: 1.018, duration: .45, ease: "elastic.out(1,0.6)", overwrite: "auto" });
  });
  corpo.addEventListener("pointermove", function (e) {
    if (!sobre || !sobre.classList.contains("cos-mon-u")) { return; }
    var r = sobre.getBoundingClientRect();
    gsap.to(sobre, { rotationY: ((e.clientX - r.left) / r.width - .5) * 7, rotationX: (.5 - (e.clientY - r.top) / r.height) * 7,
      transformPerspective: 800, duration: .5, ease: "power3.out", overwrite: "auto" });
  });
  function solta(c) { gsap.to(c, { scale: 1, rotationX: 0, rotationY: 0, duration: .6, ease: "elastic.out(1,0.5)", overwrite: "auto" }); }
  corpo.addEventListener("pointerout", function (e) {
    if (!sobre || (e.relatedTarget && sobre.contains(e.relatedTarget))) { return; }
    solta(sobre); sobre = null;
  });

  /* ── os botões com ímã ── */
  var IMA = ".cn-chips a, .cn-frescor .gc-btn, .cos-mon-vista button, .cn-filtros .gc-btn";
  var ima = null;
  document.addEventListener("pointermove", function (e) {
    var b = e.target.closest && e.target.closest(IMA);
    if (ima && ima !== b) { gsap.to(ima, { x: 0, y: 0, duration: .6, ease: "elastic.out(1,0.45)" }); ima = null; }
    if (!b) { return; }
    ima = b; var r = b.getBoundingClientRect();
    gsap.to(b, { x: (e.clientX - r.left - r.width / 2) * .14, y: (e.clientY - r.top - r.height / 2) * .22, duration: .35, ease: "power3.out" });
  });

  /* ── a pílula que desliza nos seletores (Grade | Mapa, Curva | Barras) ── */
  function pilula(grp) {
    if (!grp || grp._pilula) { return; }
    var p = document.createElement("i"); p.className = "mv-pilula"; p.setAttribute("aria-hidden", "true");
    grp.insertBefore(p, grp.firstChild); grp._pilula = p; grp.classList.add("mv-com-pilula");
    var mover = function (anim) {
      var b = grp.querySelector('button[aria-pressed="true"]'); if (!b || !b.offsetWidth) { return; }
      gsap.to(p, { x: b.offsetLeft, width: b.offsetWidth, duration: anim ? .32 : 0, ease: "power3.out" });
    };
    [].forEach.call(grp.querySelectorAll("button"), function (b) {
      new MutationObserver(function () { mover(true); }).observe(b, { attributes: true, attributeFilter: ["aria-pressed"] });
    });
    new MutationObserver(function () { mover(false); }).observe(grp, { attributes: true, attributeFilter: ["hidden"] });
    mover(false); setTimeout(function () { mover(false); }, 400);
  }
  pilula(document.querySelector(".cos-mon-vista"));

  /* ── a aurora respira e acompanha o mouse e a rolagem ── */
  var aurora = document.getElementById("mv-aurora");
  [].forEach.call(document.querySelectorAll("#mv-aurora i"), function (el, i) {
    gsap.to(el, { x: gsap.utils.random(-90, 90), y: gsap.utils.random(-70, 70), scale: gsap.utils.random(.85, 1.2), duration: 9 + i * 3, yoyo: true, repeat: -1, ease: "sine.inOut" });
  });
  addEventListener("mousemove", function (e) {
    gsap.to(aurora, { x: (e.clientX / innerWidth - .5) * -34, y: (e.clientY / innerHeight - .5) * -24, duration: 1.1, ease: "power3.out", overwrite: "auto" });
  });

  /* ── a rolagem suave, a barra de leitura e o voltar ao topo ── */
  var lenis = null;
  if (window.Lenis) {
    lenis = new Lenis({ duration: 1.15, easing: function (t) { return Math.min(1, 1.001 - Math.pow(2, -10 * t)); }, smoothWheel: true,
      prevent: function (n) { return !!(n.closest && n.closest("dialog, .menu, select, .fo-painel, .menu-voo")); } });
    lenis.on("scroll", ScrollTrigger.update);
    gsap.ticker.add(function (t) { lenis.raf(t * 1000); });
  }
  var barra = document.createElement("div"); barra.id = "mv-progresso"; ESCOPO.appendChild(barra);
  var topoBt = document.createElement("button"); topoBt.id = "mv-topo"; topoBt.type = "button"; topoBt.setAttribute("aria-label", "Voltar ao topo"); topoBt.textContent = "↑";
  ESCOPO.appendChild(topoBt);
  gsap.to(barra, { scaleX: 1, ease: "none", scrollTrigger: { start: 0, end: "max", scrub: .3 } });
  var topoVisivel = false;
  addEventListener("scroll", function () {
    var v = scrollY > 520; if (v === topoVisivel) { return; } topoVisivel = v;
    gsap.to(topoBt, { opacity: v ? 1 : 0, y: v ? 0 : 14, pointerEvents: v ? "auto" : "none", duration: .45, ease: "expo.out", overwrite: "auto" });
  }, { passive: true });
  topoBt.onclick = function () { if (lenis) { lenis.scrollTo(0, { duration: 1.3, easing: function (t) { return 1 - Math.pow(1 - t, 4); } }); } else { scrollTo({ top: 0, behavior: "smooth" }); } };
  topoBt.addEventListener("mouseenter", function () { gsap.to(topoBt, { scale: 1.12, duration: .4, ease: "elastic.out(1,0.5)" }); });
  topoBt.addEventListener("mouseleave", function () { gsap.to(topoBt, { scale: 1, duration: .5, ease: "elastic.out(1,0.5)" }); });
  gsap.to(aurora, { yPercent: 14, ease: "none", scrollTrigger: { start: 0, end: "max", scrub: 1.2 } });
  gsap.to(".cn-titulo", { scale: .9, transformOrigin: "0 50%", ease: "none", scrollTrigger: { start: 0, end: 220, scrub: .4 } });

  /* ── os cartões andam com a rolagem: cada coluna numa velocidade (o "parallax de grade" do protótipo) ── */
  var rolagemDosCartoes = [];
  function cartoesNaRolagem() {
    rolagemDosCartoes.forEach(function (t) { t.scrollTrigger && t.scrollTrigger.kill(); t.kill(); });
    rolagemDosCartoes = [];
    if (ESCOPO.classList.contains("mv-modo-mapa")) { return; }
    /* a faixa de números anda com a rolagem, cada cartão no seu ritmo, como no v2 */
    [].forEach.call(corpo.querySelectorAll(".cos-mon-faixa .cos-mon-sum"), function (el, i) {
      rolagemDosCartoes.push(gsap.fromTo(el, { y: 26 }, { y: -8 - i * 4, ease: "none", immediateRender: false,
        scrollTrigger: { trigger: el, start: "top bottom", end: "bottom top", scrub: 1 } }));
    });
    [].forEach.call(corpo.querySelectorAll(".cos-mon-grade, .cos-mon-at"), function (grade) {
      var itens = [].filter.call(grade.children, function (el) { return !el.hidden; });
      var cols = Math.max(1, Math.round(grade.offsetWidth / (grade.classList.contains("cos-mon-at") ? 290 : 260)));
      /* a "Atenção agora" tem itens baixos: com o balanço dos cartões eles se encostavam e se cobriam */
      var baixo = grade.classList.contains("cos-mon-at");
      itens.forEach(function (el, k) {
        var depth = (k % cols) - (cols - 1) / 2, amp = baixo ? 5 + Math.abs(depth) * 3 : 26 + Math.abs(depth) * 18, giro = baixo ? 0 : .6;
        rolagemDosCartoes.push(gsap.fromTo(el, { y: amp, rotate: depth * giro }, { y: -amp, rotate: depth * -giro, ease: "none", immediateRender: false,
          scrollTrigger: { trigger: el, start: "top bottom", end: "bottom top", scrub: .55 } }));
        var cv = el.querySelector(".cos-curva");
        if (cv) { rolagemDosCartoes.push(gsap.fromTo(cv, { y: 6 }, { y: -6, ease: "none", immediateRender: false,
          scrollTrigger: { trigger: el, start: "top bottom", end: "bottom top", scrub: .8 } })); }
      });
    });
    ScrollTrigger.refresh();
  }
  var rT; addEventListener("resize", function () { clearTimeout(rT); rT = setTimeout(cartoesNaRolagem, 220); });
  corpo.addEventListener("input", function () { clearTimeout(rT); rT = setTimeout(cartoesNaRolagem, 300); });

  /* ── as partículas: a explosão ao abrir a janela e a poeira de fundo ── */
  var pc = document.createElement("canvas"); pc.id = "mv-particulas"; pc.setAttribute("aria-hidden", "true"); ESCOPO.appendChild(pc);
  var px = pc.getContext("2d"), PW, PH, faiscas = [];
  function tamanho() { coluna(); PW = pc.width = Math.max(1, innerWidth - esq()); PH = pc.height = Math.max(1, innerHeight - topo()); }
  tamanho(); addEventListener("resize", tamanho);
  function explosao() {
    var cx = innerWidth / 2 - esq(), cy = innerHeight / 2 - topo(), g = rgbDe("--verde"), a = rgbDe("--alerta");
    for (var i = 0; i < 90; i++) { var ang = Math.random() * Math.PI * 2, v = 2 + Math.random() * 7;
      faiscas.push({ x: cx + (Math.random() - .5) * 320, y: cy + (Math.random() - .5) * 220, vx: Math.cos(ang) * v, vy: Math.sin(ang) * v - 1.4,
        r: Math.random() * 2.2 + .6, life: 1, decay: .008 + Math.random() * .014, c: Math.random() < .75 ? g : a }); }
  }
  for (var i = 0; i < 55; i++) { faiscas.push({ x: Math.random() * PW, y: Math.random() * PH, vx: (Math.random() - .5) * .25, vy: -.12 - Math.random() * .3,
    r: Math.random() * 1.5 + .4, life: 1, decay: 0, c: rgbDe("--verde"), ambiente: true }); }
  new MutationObserver(function () { var g = rgbDe("--verde"); faiscas.forEach(function (s) { if (s.ambiente) { s.c = g; } }); })
    .observe(HTML, { attributes: true, attributeFilter: ["data-tema"] });
  (function quadro() {
    px.clearRect(0, 0, PW, PH);
    faiscas = faiscas.filter(function (p) { return p.life > 0; });
    faiscas.forEach(function (p) {
      p.x += p.vx; p.y += p.vy;
      if (p.ambiente) { p.x += Math.sin(p.y * .012) * .3; if (p.y < -5) { p.y = PH + 5; p.x = Math.random() * PW; } }
      else { p.vx *= .965; p.vy = p.vy * .965 + .045; p.life -= p.decay; }
      px.beginPath(); px.arc(p.x, p.y, p.r, 0, 7);
      px.fillStyle = "rgba(" + p.c + "," + (p.ambiente ? .28 : p.life * .9) + ")";
      px.shadowColor = "rgba(" + p.c + ",.9)"; px.shadowBlur = p.ambiente ? 5 : 11; px.fill();
    });
    px.shadowBlur = 0; requestAnimationFrame(quadro);
  })();

  /* ── a janela dos inversores abre como a ficha do protótipo ── */
  var dlg = document.getElementById("cos-inv-dlg");
  if (dlg) {
    var ic = dlg.querySelector(".cos-inv-corpo"), det = dlg.querySelector(".cos-inv-det"), estavaAberta = false, esperando = false, curvaDesenhada = false;
    new MutationObserver(function () {
      if (dlg.open && !estavaAberta) {
        estavaAberta = true; esperando = true; curvaDesenhada = false;
        if (lenis) { lenis.stop(); }
        /* a janela abre por CSS, e não pelo GSAP: para medir um elemento fixo sem transformação, o GSAP o tira do lugar
           por um instante, e a janela tirada do lugar deixa de ser modal (vai para o fim da página, sem o véu) */
        dlg.classList.remove("mv-fecha", "mv-abre"); void dlg.offsetWidth; dlg.classList.add("mv-abre");
        explosao(); esqueleto();
      } else if (!dlg.open && estavaAberta) { estavaAberta = false; if (lenis) { lenis.start(); } }
    }).observe(dlg, { attributes: true, attributeFilter: ["open"] });
    /* fechar também anima: o fechar do Nexus continua o mesmo, só espera a janela sair */
    var fechaDoNexus = dlg.close.bind(dlg), fechando = false;
    dlg.close = function () {
      if (fechando || !dlg.open) { return fechaDoNexus.apply(null, arguments); }
      fechando = true; var args = arguments, feito = false;
      var fim = function () { if (feito) { return; } feito = true; dlg.removeEventListener("animationend", fim);
        fechaDoNexus.apply(null, args); dlg.classList.remove("mv-fecha"); fechando = false; };
      dlg.classList.remove("mv-abre"); dlg.classList.add("mv-fecha");
      dlg.addEventListener("animationend", fim); setTimeout(fim, 340);
    };
    dlg.addEventListener("animationend", function (e) { if (e.target === dlg && e.animationName === "mv-abre") { dlg.classList.remove("mv-abre"); } });
    function soLendo() { return ic.children.length === 1 && ic.firstElementChild.matches("p.mudo"); }
    function esqueleto() { ic.classList.toggle("mv-esqueleto", soLendo()); }
    function revelar() {
      gsap.from(ic.children, { opacity: 0, y: 10, duration: .45, ease: "power2.out", stagger: .055, clearProps: "transform,opacity" });
      var kw = ic.querySelector(".cos-inv-resumo .kw"); if (kw) { contar([kw], .05); }
      var invs = ic.querySelectorAll(".cos-inv-i");
      gsap.from(invs, { y: 14, opacity: 0, scale: .96, duration: .55, ease: "back.out(1.6)", stagger: .025, delay: .2, clearProps: "transform,opacity" });
    }
    function desenharGraficos(raiz) {
      var svgs = [].slice.call(raiz.querySelectorAll(".cos-inv-graf svg")).filter(function (s) { return s.querySelector(".pg-linha"); });
      if (svgs.length) { curvaDesenhada = true; desenhar(svgs, .05); }
    }
    new MutationObserver(function () {
      esqueleto();
      if (esperando && !soLendo() && ic.children.length) { esperando = false; revelar(); }
      if (!curvaDesenhada && ic.querySelector(".pg-linha")) { desenharGraficos(ic); }
    }).observe(ic, { childList: true, subtree: true });
    /* trocar o dia redesenha as curvas; abrir um inversor faz o detalhe entrar como a ficha */
    dlg.addEventListener("click", function (e) { if (e.target.closest && e.target.closest(".cos-inv-dias button")) { curvaDesenhada = false; } });
    dlg.addEventListener("change", function (e) { if (e.target.matches && e.target.matches(".cos-inv-dia-data")) { curvaDesenhada = false; } });
    if (det) {
      var detVisto = false;
      new MutationObserver(function () {
        if (!det.hidden && !detVisto) { detVisto = true;
          gsap.from(det.querySelectorAll(".cos-inv-det-cab, .cos-inv-det-corpo > *"), { opacity: 0, x: 16, duration: .45, ease: "power3.out", stagger: .05, clearProps: "transform,opacity" });
          setTimeout(function () { desenharGraficos(det); }, 60);
        } else if (det.hidden) { detVisto = false; }
      }).observe(det, { attributes: true, attributeFilter: ["hidden"] });
    }
  }

  /* ── a janela dos inversores no desenho da FICHA do protótipo ──
     Só a forma muda. As peças são as da janela real (o título, o dia, o zoom, os botões, com os mesmos ouvintes): elas
     mudam de lugar, nunca são refeitas. A faixa de números (a máxima e a energia do dia) sai da mesma curva que a janela lê,
     e a carga e a temperatura de cada inversor, da mesma leitura ao vivo. */
  (function ficha() {
    var dlg = document.getElementById("cos-inv-dlg"); if (!dlg) { return; }
    var topo = dlg.querySelector(".cos-inv-topo"), esq = topo && topo.firstElementChild;
    var titulo = dlg.querySelector(".cos-inv-titulo"), sub = dlg.querySelector(".cos-inv-sub"), lido = dlg.querySelector(".cos-inv-lido");
    var fechar = dlg.querySelector(".cos-inv-fechar"), dias = dlg.querySelector(".cos-inv-dias"), zoom = dlg.querySelector(".cos-inv-zoom");
    var cj = dlg.querySelector(".cos-inv-corpo"), det = dlg.querySelector(".cos-inv-det"), detCorpo = det && det.querySelector(".cos-inv-det-corpo");
    if (!topo || !esq || !titulo || !cj) { return; }
    function el(tag, cls) { var e = document.createElement(tag); if (cls) { e.className = cls; } return e; }
    function txt(e, s) { if (e && e.textContent !== s) { e.textContent = s; } }
    var nf0 = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 0 }), nf1 = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
    var nf2 = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

    /* o cabeçalho da ficha: o caminho, o nome, "N de M inversores online · fonte · lido às" e o X */
    var crumb = el("div", "mv-crumb"); esq.insertBefore(crumb, titulo);
    var meta = el("div", "mv-meta"), online = el("span", "mv-online"), fonte = el("span", "mv-fonte");
    meta.appendChild(online); meta.appendChild(fonte); if (lido) { meta.appendChild(lido); }
    esq.insertBefore(meta, titulo.nextSibling);
    if (fechar) { fechar.textContent = "✕"; }                       // o rótulo de leitor de tela continua "Fechar"
    function caminho() {
      var t = ((sub && sub.textContent) || "").split(" · "), cli = t[0] || "", fon = t.slice(1).join(" · ");
      crumb.textContent = "Monitoramento / ";
      if (cli) { var b = el("b"); b.textContent = cli; crumb.appendChild(b); }
      if (fon) { crumb.appendChild(document.createTextNode(" · " + fon)); }
      txt(fonte, fon);
    }
    if (sub) { new MutationObserver(caminho).observe(sub, { childList: true, characterData: true, subtree: true }); caminho(); }

    /* o dia (Hoje, Ontem, Outro dia) ao lado do título da curva, e o zoom logo abaixo dela; no detalhe do inversor, na
       curva dele. Se o botão com o foco mudou de lugar, o foco volta a ele */
    var focoGuardado = null;
    [dias, zoom].forEach(function (g) { if (g) { g.addEventListener("focusin", function (e) { focoGuardado = e.target; }); } });
    function curvaAtual() {
      if (det && !det.hidden && detCorpo) { return detCorpo.querySelector(".cos-inv-bloco"); }
      return cj.hidden ? null : cj.querySelector(".cos-inv-bloco");
    }
    function posicionar() {
      var b = curvaAtual(), cab = b && b.querySelector(":scope > .cos-inv-bloco-cab"), g = b && b.querySelector(":scope > .cos-inv-graf"), moveu = false;
      if (dias) { var alvo = cab || esq; if (dias.parentNode !== alvo) { alvo.appendChild(dias); moveu = true; } }
      if (zoom) {
        if (g) { if (zoom.previousElementSibling !== g) { g.parentNode.insertBefore(zoom, g.nextSibling); moveu = true; } }
        else if (zoom.parentNode !== esq) { esq.appendChild(zoom); moveu = true; }
      }
      var ativo = document.activeElement;
      if (moveu && focoGuardado && focoGuardado.isConnected && (!ativo || ativo === document.body || !dlg.contains(ativo))) { focoGuardado.focus({ preventScroll: true }); }
    }

    /* a faixa de números: Potência agora (o kW da janela), Máxima do dia, Energia hoje, Inversores online */
    function rot(t) { var s = el("span", "mv-kpi-r"); s.textContent = t; return s; }
    function montarKpis() {
      var res = cj.querySelector(".cos-inv-resumo");
      if (!res || res.classList.contains("mv-kpis")) { return; }
      res.classList.add("mv-kpis");
      var kw = res.querySelector(".kw"), est = res.querySelector(".cos-inv-estados");
      var c1 = el("div", "mv-kpi"); if (kw) { c1.appendChild(kw); } c1.appendChild(rot("Potência agora")); c1.appendChild(el("span", "mv-delta"));
      var c2 = el("div", "mv-kpi"); c2.appendChild(el("b", "mv-max")); c2.appendChild(rot("Máxima do dia"));
      var c3 = el("div", "mv-kpi"); c3.appendChild(el("b", "mv-energia")); c3.appendChild(rot("Energia hoje"));
      var c4 = el("div", "mv-kpi"); c4.appendChild(el("b", "mv-on")); c4.appendChild(rot("Inversores online")); if (est) { c4.appendChild(est); }
      [c1, c2, c3, c4].forEach(function (c) { res.appendChild(c); });
    }
    function unidadeDoKw() {
      var kw = cj.querySelector(".mv-kpis .kw");
      if (!kw || kw.querySelector("small")) { return; }
      var m = /^(.*\d)\s*([A-Za-z]+)$/.exec(kw.textContent.trim());
      if (m) { kw.textContent = m[1]; var s = el("small"); s.textContent = m[2]; kw.appendChild(s); }
    }
    function escreverNum(b, par) {
      var chave = par ? par.join(" ") : "—";
      if (!b || b._pt === chave) { return; } b._pt = chave;
      if (!par) { b.textContent = "—"; return; }
      b.textContent = par[0]; var s = el("small"); s.textContent = par[1]; b.appendChild(s);
    }
    function potencia(kw) { return kw >= 999.5 ? [nf2.format(kw / 1000), "MW"] : [nf0.format(kw), "kW"]; }
    function energia(kwh) { return kwh >= 999.5 ? [nf2.format(kwh / 1000), "MWh"] : [nf0.format(kwh), "kWh"]; }
    function horaSP(iso) { return new Date(iso).toLocaleTimeString("pt-BR", { timeZone: "America/Sao_Paulo", hour: "2-digit", minute: "2-digit" }); }
    function minutoSP(iso) { var p = horaSP(iso).split(":"); return +p[0] * 60 + +p[1]; }
    function integrar(pts, ateMin) {
      var e = 0;
      for (var k = 1; k < pts.length; k++) {
        var a = pts[k - 1], b = pts[k]; if (a.pac_kw == null || b.pac_kw == null) { continue; }
        if (ateMin != null && minutoSP(b.em) > ateMin) { break; }
        var h = (new Date(b.em) - new Date(a.em)) / 3600000; if (h > 0 && h <= .5) { e += (a.pac_kw + b.pac_kw) / 2 * h; }
      }
      return e;
    }
    var gidAberto = null;
    function lembrar(e) { var a = e.target.closest && e.target.closest("[data-gid]"); if (a && !dlg.contains(a)) { gidAberto = a.getAttribute("data-gid"); } }
    document.addEventListener("click", lembrar, true); document.addEventListener("keydown", lembrar, true);
    /* a curva e o cartão ao vivo saem do inversores.js (`window.NexusCosJanela`): a mesma leitura que a janela desenha,
       guardada lá (a curva de ontem, para a comparação, é lida uma vez e fica guardada também) */
    var J = function () { return window.NexusCosJanela || null; };
    function cartao() { var j = J(); return j && gidAberto ? j.cartao(gidAberto) : null; }
    var pedido = 0;
    function atualizarKpis() {
      var res = cj.querySelector(".cos-inv-resumo.mv-kpis"), j = J(); if (!res) { return; }
      var gid = gidAberto, dia = j ? j.dia() : "", este = ++pedido;
      if (!j || !gid) { escreverKpis(res, null, [], dia, null); return; }
      j.curva(gid, dia).then(function (cv) {
        if (este !== pedido) { return; }
        var pts = (cv && cv.usina) || [];
        if (dia) { escreverKpis(res, cartao(), pts, dia, null); return; }
        j.curva(gid, j.ontem()).then(function (o) { if (este === pedido) { escreverKpis(res, cartao(), pts, dia, (o && o.usina) || []); } },
          function () { if (este === pedido) { escreverKpis(res, cartao(), pts, dia, null); } });
      }, function () { if (este === pedido) { escreverKpis(res, cartao(), [], dia, null); } });
    }
    function escreverKpis(res, c, pts, dia, ontem) {
      var hoje = !dia;
      var bMax = res.querySelector(".mv-max"), bEn = res.querySelector(".mv-energia"), bOn = res.querySelector(".mv-on"), dl = res.querySelector(".mv-delta");
      var noDia = hoje ? "" : " em " + dia.slice(8, 10) + "/" + dia.slice(5, 7);
      var mx = null; pts.forEach(function (p) { if (p.pac_kw != null && (!mx || p.pac_kw > mx.pac_kw)) { mx = p; } });
      escreverNum(bMax, mx ? potencia(mx.pac_kw) : null);
      txt(bMax.nextSibling, (hoje ? "Máxima do dia" : "Máxima" + noDia) + (mx ? " · " + horaSP(mx.em) : ""));
      var en = hoje && c && c.geracao_dia_kwh != null ? c.geracao_dia_kwh : (pts.length ? integrar(pts) : null);
      escreverNum(bEn, en != null ? energia(en) : null);
      txt(bEn.nextSibling, hoje ? "Energia hoje" : "Energia" + noDia);
      var m = /(\d+)\s+de\s+(\d+)\s+inversores/.exec((res.querySelector(".d") || {}).textContent || "");
      if (bOn._pt !== (m ? m[0] : "—")) { bOn._pt = m ? m[0] : "—"; bOn.textContent = m ? m[1] : "—"; if (m) { var s = el("small"); s.textContent = "/" + m[2]; bOn.appendChild(s); } }
      txt(online, m ? m[1] + " de " + m[2] + " inversores online" : "");
      var t = "", cls = "";
      if (hoje && pts.length && ontem && ontem.length) {
        var ult = null; for (var k = pts.length - 1; k >= 0 && !ult; k--) { if (pts[k].pac_kw != null) { ult = pts[k]; } }
        if (ult) {
          var ate = minutoSP(ult.em), eh = integrar(pts, ate), eo = integrar(ontem, ate);
          if (eo > 1) { var pc = (eh / eo - 1) * 100; t = (pc >= 0 ? "▲ " : "▼ ") + nf1.format(Math.abs(pc)) + "% vs. ontem até esta hora"; cls = pc >= 0 ? " up" : " dn"; }
        }
      }
      txt(dl, t); if (dl.className !== "mv-delta" + cls) { dl.className = "mv-delta" + cls; }
    }

    /* os inversores em tabela: o cabeçalho de colunas, a carga (o kW de agora sobre a nominal) e a temperatura */
    var COLUNAS = ["Inversor", "Potência", "Carga", "Curva do dia", "Temp.", "Status"];
    function montarTabela() {
      [].forEach.call(cj.querySelectorAll(".cos-inv-grade"), function (g) {
        var h = g.querySelector(":scope > .mv-thead");
        if (!h) { h = el("div", "mv-thead"); h.setAttribute("aria-hidden", "true"); COLUNAS.forEach(function (t) { var s = el("span"); s.textContent = t; h.appendChild(s); }); }
        if (g.firstElementChild !== h) { g.insertBefore(h, g.firstChild); }
      });
      [].forEach.call(cj.querySelectorAll(".cos-inv-grade > .cos-inv-i"), function (a) {
        if (a.querySelector(":scope > .mv-carga")) { return; }
        var c = el("div", "mv-carga"); c.appendChild(el("i")); a.appendChild(c); a.appendChild(el("span", "mv-temp"));
      });
      [].forEach.call(cj.querySelectorAll(".cos-inv-bloco > .cos-inv-vista"), function (v) {
        var cab = v.parentNode.querySelector(":scope > .cos-inv-bloco-cab"); if (cab) { cab.appendChild(v); }
      });
    }
    function atualizarLinhas() {
      var c = cartao(), invs = (c && c.inversores) || [];
      [].forEach.call(cj.querySelectorAll(".cos-inv-grade > .cos-inv-i"), function (a) {
        var sn = (a.querySelector(".cos-inv-sn") || {}).textContent || "", nb = a.querySelector(".cos-inv-i-abrir b, .cos-inv-i-nome b"), nome = nb ? nb.textContent.trim() : "", i = null;
        invs.forEach(function (x) { if (!i && x.numero_serie && sn.indexOf(x.numero_serie) >= 0) { i = x; } });
        invs.forEach(function (x) { if (!i && x.nome && x.nome === nome) { i = x; } });
        var bar = a.querySelector(".mv-carga i"), tp = a.querySelector(".mv-temp");
        var pc = i && i.capacidade > 0 && i.pac != null ? Math.max(0, Math.min(100, i.pac / i.capacidade * 100)) : 0;
        if (bar && bar.style.width !== pc + "%") { bar.style.width = pc + "%"; bar.parentNode.title = i && i.capacidade ? nf0.format(pc) + "% da potência nominal (" + nf0.format(i.capacidade) + " kW)" : ""; }
        txt(tp, i && i.online !== false && i.temperatura != null ? nf0.format(i.temperatura) + " °C" : "—");
      });
    }
    function curvasDasLinhas() {
      [].forEach.call(dlg.querySelectorAll(".cos-inv-grade .cos-inv-graf svg:not([preserveAspectRatio])"), function (s) { s.setAttribute("preserveAspectRatio", "none"); });
    }

    /* tudo depois de cada mudança da janela: a forma na hora (antes de pintar), os números um instante depois */
    var depois = null;
    function arrumar() {
      curvasDasLinhas(); montarKpis(); montarTabela(); posicionar(); unidadeDoKw();
      if (!depois) { depois = setTimeout(function () { depois = null; atualizarKpis(); atualizarLinhas(); }, 120); }
    }
    var obs = new MutationObserver(arrumar);
    obs.observe(cj, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ["hidden"] });
    if (det) { obs.observe(det, { attributes: true, attributeFilter: ["hidden"] }); }
    if (detCorpo) { obs.observe(detCorpo, { childList: true }); }
    if (dias) { obs.observe(dias, { attributes: true, subtree: true, attributeFilter: ["aria-pressed"] }); }
  })();

  /* ── a troca de 30 s com movimento (o monitoramento.js avisa antes e depois de trocar o corpo) ──
     Antes, guarda onde cada cartão estava e em que grupo; depois, o cartão que mudou de grupo viaja até o lugar novo, o
     contorno acende na cor do caso (vermelho a parada e o inversor desligado, âmbar a sem comunicação e a sem leitura
     nova, verde a volta), um selo "agora"/"voltou" fica 1 min, o aviso do topo diz o que aconteceu e a cor de fundo
     acompanha. A primeira leitura da página não anuncia nada: só o que MUDOU entre duas trocas. */
  var SEL = "#cos-mon-corpo .cos-mon-u[data-gid], #cos-mon-corpo .cos-mon-at-i[data-gid]";
  var hhmmss = function (t) { return new Date(t).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit", second: "2-digit" }); };
  function ha(ms) { var s2 = Math.max(1, Math.round(ms / 1000)); if (s2 < 60) { return s2 + (s2 === 1 ? " segundo" : " segundos"); }
    var m = Math.round(s2 / 60); return m < 60 ? m + (m === 1 ? " minuto" : " minutos") : Math.round(m / 60) + " h"; }
  function anormal(el) { var m = /\bcos-mon-u--(parada|inversor|semcom|velha)\b/.exec(el.className); return m ? m[1] : ""; }   // nunca o cos-inv--*, que a leitura ao vivo põe
  function corDe(a) { return a === "parada" || a === "inversor" ? "red" : a === "semcom" || a === "velha" ? "amb" : ""; }
  function chave(el) { return (el.classList.contains("cos-mon-at-i") ? "at:" : "u:") + el.getAttribute("data-gid"); }
  function cartaoDe(gid) { return corpo.querySelector('.cos-mon-u[data-gid="' + gid + '"]'); }
  var antes = null, classesAntes = {}, alarmeDesde = {}, selos = {};
  window.NexusCosSelos = selos;                      // o painel do mapa ordena pela mudança mais nova (monitoramento-v4-mapa.js)
  document.addEventListener("cos-mon:antes-da-troca", function () {
    document.querySelectorAll(SEL).forEach(function (el) { el.setAttribute("data-flip-id", chave(el)); });
    antes = Flip.getState(SEL);
    classesAntes = {};
    corpo.querySelectorAll(".cos-mon-u[data-gid]").forEach(function (el) { classesAntes[el.getAttribute("data-gid")] = anormal(el); });
  });
  function aplicarSelos() {
    var agora = Date.now();
    Object.keys(selos).forEach(function (g) {
      var s2 = selos[g]; if (agora > s2.ate) { delete selos[g]; return; }
      corpo.querySelectorAll('[data-gid="' + g + '"] .st').forEach(function (st) {
        if (st.querySelector(".mv-selo")) { return; }
        var b = document.createElement("span"); b.className = "mv-selo mv-" + s2.cor; b.textContent = s2.txt; st.appendChild(b);
      });
    });
  }
  setInterval(function () {
    var agora = Date.now();
    Object.keys(selos).forEach(function (g) { if (agora > selos[g].ate) { delete selos[g];
      corpo.querySelectorAll('[data-gid="' + g + '"] .mv-selo').forEach(function (b) { gsap.to(b, { opacity: 0, duration: .25, onComplete: function () { b.remove(); } }); }); } });
  }, 1000);
  document.addEventListener("cos-mon:depois-da-troca", function () {
    unidades(corpo); cartoesNaRolagem();
    var els = Array.prototype.slice.call(document.querySelectorAll(SEL));
    els.forEach(function (el) { el.setAttribute("data-flip-id", chave(el)); });
    var mud = [];
    corpo.querySelectorAll(".cos-mon-u[data-gid]").forEach(function (el) {
      var g = el.getAttribute("data-gid"), a = classesAntes[g], b = anormal(el);
      if (a !== undefined && a !== b) { mud.push({ el: el, gid: g, de: a, para: b }); }
    });
    mud.forEach(function (m) {
      var c = corDe(m.para) || "grn";
      if (m.para && !m.de) { alarmeDesde[m.gid] = Date.now(); }
      selos[m.gid] = { txt: c === "grn" ? "voltou" : "agora", cor: c, ate: Date.now() + 60000 };
    });
    aplicarSelos();
    var st = antes; antes = null;
    if (st && mud.length) {
      mud.forEach(function (m) { m.el.classList.add("mv-subindo"); });
      Flip.from(st, { targets: els, duration: .62, ease: "power3.inOut", stagger: .002,
        onEnter: function (novos) { return gsap.fromTo(novos, { opacity: 0, x: -14 }, { opacity: 1, x: 0, duration: .38, ease: "power3.out" }); },
        onComplete: function () { mud.forEach(function (m) { m.el.classList.remove("mv-subindo"); realcar(m); }); } });
    } else { mud.forEach(realcar); }
    mud.forEach(anunciar);
    if (temVermelho()) { pintarFundo("red"); } else if (!mud.length) { pintarFundo(""); }
  });
  function realcar(m) {
    var c = corDe(m.para) || "grn";
    corpo.querySelectorAll('[data-gid="' + m.gid + '"]').forEach(function (el) {
      el.classList.remove("mv-anel-red", "mv-anel-amb", "mv-anel-grn"); void el.offsetWidth; el.classList.add("mv-anel-" + c);
      setTimeout(function () { el.classList.remove("mv-anel-" + c); }, 2600);
    });
    if (c !== "grn") { gsap.fromTo(m.el, { scale: 1.025 }, { scale: 1, duration: .38, ease: "power2.out", clearProps: "transform" }); }
  }

  /* ── o aviso do topo e a cor de fundo ── */
  var aviso = document.getElementById("mv-aviso"), avisoTimer = null, avisoVisivel = false;
  function anunciar(m) {
    if (!aviso) { return; }
    var n = m.el.querySelector(".n"), nome = n ? n.textContent.trim() : m.gid, st = (m.el.querySelector(".st") || {}).textContent || "";
    st = st.replace(/agora$|voltou$/, "").trim();
    var cli = m.el.getAttribute("data-cliente") || "";
    if (m.para === "parada" || m.para === "inversor") {
      window.NexusCosUltimaParada = { gid: m.gid, at: Date.now(), tipo: m.para };   // o mapa marca a parada mais nova
      mostrarAviso("red", nome + (m.para === "parada" ? " parou" : ": inversor desligado"), st + (cli ? " · " + cli : ""), m.gid);
      corDoFundo("red");
    } else if (m.para === "semcom" || m.para === "velha") {
      mostrarAviso("amb", nome + ": " + (m.para === "semcom" ? "sem comunicação" : "sem leitura nova"), st + (cli ? " · " + cli : ""), m.gid);
      corDoFundo("amb");
    } else if (m.de) {
      var dur = alarmeDesde[m.gid] ? Date.now() - alarmeDesde[m.gid] : 0; delete alarmeDesde[m.gid];
      if (window.NexusCosUltimaParada && window.NexusCosUltimaParada.gid === m.gid) { window.NexusCosUltimaParada = null; }
      mostrarAviso("grn", nome + " voltou a gerar", (dur ? "depois de " + ha(dur) + " · " : "") + st + (cli ? " · " + cli : ""), m.gid);
      corDoFundo("grn");
    }
  }
  function mostrarAviso(c, titulo, sub, gid) {
    clearTimeout(avisoTimer); gsap.killTweensOf(aviso);
    aviso.classList.remove("mv-red", "mv-amb", "mv-grn"); aviso.classList.add("mv-" + c);
    aviso.querySelector(".mv-ic").innerHTML = c === "grn" ? '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m5 12.5 4.5 4.5L19 7.5"/></svg>' : "!";
    aviso.querySelector("b").textContent = titulo;
    aviso.querySelector(".mv-sub").textContent = sub;
    aviso.querySelector(".mv-tempo").textContent = (c === "grn" ? "às " : "detectado às ") + hhmmss(Date.now());
    var ab = aviso.querySelector(".mv-ab");
    if (ab) { ab.hidden = !cartaoDe(gid) || !cartaoDe(gid).hasAttribute("tabindex"); ab.onclick = function () { esconderAviso(); var el = cartaoDe(gid); if (el) { el.click(); } }; }
    aviso.querySelector(".mv-ok").onclick = esconderAviso;
    var vm = aviso.querySelector(".mv-vm"), mapa = window.NexusCosMapa;
    if (vm) { vm.hidden = !(mapa && mapa.temPosicao(gid)); vm.onclick = function () { if (window.NexusCosMapa) { window.NexusCosMapa.verNoMapa(gid); } }; }
    if (!avisoVisivel) { aviso.style.display = "flex"; avisoVisivel = true;
      gsap.fromTo(aviso, { y: -22, opacity: 0 }, { y: 0, opacity: 1, duration: .42, ease: "power3.out" }); }
    else { gsap.set(aviso, { y: 0, opacity: 1 }); gsap.fromTo(aviso.querySelector(".mv-txt"), { opacity: 0, y: 5 }, { opacity: 1, y: 0, duration: .26 }); }
    var prazo = aviso.querySelector(".mv-prazo"); gsap.killTweensOf(prazo);
    if (c === "grn") { prazo.style.display = "block"; gsap.fromTo(prazo, { scaleX: 1 }, { scaleX: 0, duration: 8, ease: "none" }); avisoTimer = setTimeout(esconderAviso, 8000); }
    else { prazo.style.display = "none"; }
  }
  function esconderAviso() { clearTimeout(avisoTimer); if (!avisoVisivel) { return; } avisoVisivel = false;
    gsap.to(aviso, { y: -16, opacity: 0, duration: .24, ease: "power2.in", onComplete: function () { if (!avisoVisivel) { aviso.style.display = "none"; } } }); }
  /* a cor de fundo acompanha o último caso; o vermelho manda: o verde da volta e o âmbar da comunicação ficam 4 s e, com
     usina parada ou inversor desligado em aberto, o fundo volta ao vermelho */
  var fundoTimer = null;
  function temVermelho() { return !!corpo.querySelector(".cos-mon-u--parada, .cos-mon-u--inversor"); }
  function pintarFundo(c) { ESCOPO.classList.remove("fundo-red", "fundo-amb", "fundo-grn"); if (c) { ESCOPO.classList.add("fundo-" + c); } }
  function corDoFundo(c) {
    clearTimeout(fundoTimer); pintarFundo(c);
    var op = parseFloat(cor("--aur-op")) || .55;
    if (aurora) { gsap.fromTo(aurora, { opacity: Math.min(1, op + .3) }, { opacity: op, duration: 2.8, ease: "power2.out", clearProps: "opacity" }); }
    if (c !== "red") { fundoTimer = setTimeout(function () { pintarFundo(temVermelho() ? "red" : ""); }, 4000); }
  }
  if (temVermelho()) { pintarFundo("red"); }
  /* com a janela dos inversores aberta, o aviso desce para o pé da tela */
  var dlgAviso = document.getElementById("cos-inv-dlg");
  if (dlgAviso) { new MutationObserver(function () { ESCOPO.classList.toggle("mv-janela", dlgAviso.open); }).observe(dlgAviso, { attributes: true, attributeFilter: ["open"] }); }

  unidades(document);
  entrada();
  setTimeout(cartoesNaRolagem, 1300);
})();
