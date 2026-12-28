/* A usina em foco no Nexus Pocket (27/12/2026): escolher na lista ou falar o nome (Levi: "a gente pode clicar no microfone e
   falar o nome da usina que a gente quer ver"). A escolhida vale para todas as opções e viaja no endereço (u=<usina_id>).
   A lista é a do Registro mestre, igual para todos, e cada usina traz os outros nomes por que ela atende (a sigla, o nome no
   Fracttal): a fala procura em todos. Quem entende a frase é o entender.js; quem ouve, a mesma voz do OS Creator. */
(function (NP) {
  "use strict";
  var h = NP.h, el = NP.el, folha = el("np-folha"), ouve = el("np-ouve"), CHAVE = "usinas", MEIA_HORA = 1800000;
  var porId = {}, prontas = false, voz = null, Rec = window.PocketVoz.doNavegador(window);

  function ler() {
    return NP.ler(CHAVE, (NP.lido(CHAVE) || {}).sem_os ? 60000 : MEIA_HORA, function () { return NP.pedir(window.nexusRota("/t/os/pocket/dados/usinas")); }).then(function (d) {
      porId = {}; d.usinas.forEach(function (u) { porId[u.id] = u; });
      prontas = true;
      return d.usinas;
    });
  }
  function repintar() {
    var r = NP.R;
    if (!r) return;
    if (prontas && r.u && !porId[r.u]) NP.trocar(Object.assign({}, r, {u: ""}));          // link de uma usina que saiu do cadastro: volta a todas
    else if (r.a === "inicio") NP.casa.repintar(r); else NP.usinaNaBarra(r);
  }

  // ── a folha de escolher ────────────────────────────────────────────────────
  function abrirFolha(titulo, busca, meio) {
    var x = h("button", {type: "button", "class": "pk-ico", "aria-label": "Fechar", onclick: fecharFolha}, NP.ico("x"));
    NP.por(folha, h("div", {"class": "pk-folha-alto"}, h("h2", {id: "np-folha-t", tabindex: "-1"}, titulo), x), busca && h("div", {"class": "pk-folha-busca"}, busca), meio);
    if (!folha.open) { folha.showModal(); NP.comPasso(folha); NP.anima(folha, [{transform: "translateY(40px)", opacity: 0}, {transform: "none", opacity: 1}], 320); }
    el("np-folha-t").focus({preventScroll: true});
  }
  function fecharFolha() { if (folha.open) folha.close(); if (ouve.open) calar(); }
  /* `o`: {so: [usinas], titulo, texto (a busca já escrita), nota, ir: função(id) que diz a rota} */
  function escolher(o) {
    o = o || {};
    var meio = h("div", {"class": "pk-folha-meio"}), campo = o.so ? null : h("input", {"class": "gc-campo", type: "search", placeholder: "Nome da usina", "aria-label": "Nome da usina", autocomplete: "off", enterkeyhint: "search", value: o.texto || ""});
    function ir(u) { return o.ir ? o.ir(u.id) : {a: NP.R.a, u: u.id, aba: NP.R.a === "inicio" ? "" : NP.R.aba, mes: NP.R.mes}; }
    function linha(u) {
      var st = NP.estadoDaUsina && NP.estadoDaUsina(u);
      return h("li", {}, h("button", {type: "button", "class": "pk-linha", onclick: function () { folha.close(); NP.vai(ir(u)); }},
        h("span", {}, h("b", {}, u.nome), u.cliente && h("small", {}, u.cliente)), st && h("span", {"class": "np-dir" + (st.tom ? " t-" + st.tom : "")}, st.texto)));
    }
    function pintar(L) {
      var q = campo ? NP.norm(campo.value) : "", ps = q.split(" ").filter(Boolean);
      var V = ps.length ? L.filter(function (u) { var t = u.busca || (u.busca = NP.norm([u.nome, u.cliente].concat(u.outros || []).join(" "))); return ps.every(function (p) { return t.indexOf(p) >= 0; }); }) : L;
      NP.por(meio, o.nota && NP.aviso(o.nota), V.length ? h("ul", {"class": "pk-linhas"}, V.map(linha)) : NP.vazio("Nenhuma usina com “" + campo.value.trim() + "”."),
        o.so && h("button", {type: "button", "class": "np-mais", onclick: function () { escolher({ir: o.ir}); }}, "Ver todas as usinas"));
    }
    abrirFolha(o.titulo || "Usina", campo, meio);
    if (o.so) { pintar(o.so); return; }
    // a lista que já está no aparelho aparece na hora, mesmo vencida; a nova entra por cima
    var velha = NP.lido(CHAVE), barra = velha ? null : NP.barra(CHAVE, "Lendo as usinas");
    function mostrar(L) { campo.oninput = function () { pintar(L); }; pintar(L); }
    if (barra) meio.appendChild(barra); else mostrar(velha.usinas);
    if (velha && o.foco) campo.focus();
    ler().then(function (L) {
      if (barra) barra.fim();
      if (!velha || L !== velha.usinas) mostrar(L);
      if (!velha && o.foco) campo.focus();
    }).catch(function (e) { if (velha) return; barra.remove(); NP.por(meio, NP.aviso(e.message, true), NP.botao("Tentar de novo", "contorno", function () { escolher(o); })); });
  }

  // ── falar ──────────────────────────────────────────────────────────────────
  var LETRAS = 36, onda = el("np-ouve-onda"), dito = el("np-ouve-dito"), estado = el("np-ouve-estado"), relogio = el("np-ouve-t"), acoes = el("np-ouve-pe"), som = 0, giro = 0, pausa = 0, texto = "", fechou = true;
  NP.por(onda, Array.from({length: LETRAS}, function () { return h("i"); }));
  /* a onda anda enquanto escuta: baixa no silêncio, cheia quando o navegador diz que ouviu voz. O som de verdade não é lido:
     seria abrir o microfone duas vezes */
  function mexer(t0) {
    cancelAnimationFrame(giro);
    (function volta() {
      var t = (performance.now() - t0) / 1000, alto = Math.max(0.08, 1 - (performance.now() - som) / 900);
      relogio.textContent = "0:" + ("0" + Math.floor(t % 60)).slice(-2);
      NP.lista(onda.children).forEach(function (b, i) { b.style.transform = "scaleY(" + Math.max(0.07, Math.abs(Math.sin(t * 5.1 + i * 0.55) * Math.sin(t * 3.3 + i * 0.21)) * Math.sin(Math.PI * (i + 0.5) / LETRAS) * alto).toFixed(3) + ")"; });
      if (!fechou) giro = requestAnimationFrame(volta);
    })();
  }
  var PEDIDO = {ocorrencias: "ocorrências da", rondas: "rondas da", analise: "análise da", tempo: "tempo real da", os: "OS na"};      // o exemplo é de uma opção que a pessoa tem
  function dizer(t, dica) { dito.className = "np-ouve-dito" + (dica ? " dica" : ""); dito.textContent = t; }
  function calar() { fechou = true; clearTimeout(pausa); cancelAnimationFrame(giro); if (voz) voz.cortar(); voz = null; if (ouve.open) ouve.close(); }
  function falar() {
    // sem o reconhecimento de fala (o app instalado na tela inicial do iPhone, o Firefox): a lista, com o microfone do teclado
    if (!Rec) return escolher({nota: "Este navegador não transforma fala em texto. Use o microfone do teclado para dizer o nome.", foco: true});
    var minha;
    texto = ""; som = 0; fechou = false; ler().catch(function () { /* sem a lista, o fim da fala diz */ });
    dizer(NP.R.a === "inicio" ? "Diga o que quer ver e a usina, como “" + PEDIDO[NP.AREAS[0].id] + " " + exemplo() + "”" : "Diga a usina, como “" + exemplo() + "”", true);
    estado.textContent = "Ouvindo"; relogio.hidden = onda.hidden = false;
    NP.por(acoes, h("button", {type: "button", "class": "gc-btn gc-btn--contorno pk-cheio", onclick: function () { if (texto) entendeu(); else calar(); }}, h("i", {"class": "pk-parar", "aria-hidden": "true"}), "Parar"));
    if (!ouve.open) { ouve.showModal(); NP.comPasso(ouve); NP.anima(ouve, [{transform: "translateY(100%)"}, {transform: "none"}], 380); }
    mexer(performance.now());
    minha = voz = window.PocketVoz.criar({Rec: Rec,
      aoSom: function () { som = performance.now(); },
      aoTexto: function (t) {
        if (voz !== minha) return;
        som = performance.now(); texto = t; dizer(t);
        // o nome já foi dito e veio a pausa: a tela segue sozinha, sem a pessoa tocar em nada
        clearTimeout(pausa); pausa = setTimeout(entendeu, 1300);
      },
      aoEstado: function (e, m) {
        if (voz !== minha || fechou) return;
        if (e === "erro") falhou(m === window.PocketVoz.AVISOS["audio-capture"] ? "Nenhum microfone disponível neste aparelho." : m, SEM_VOZ); else if (e === "parado") entendeu();
      }});
    voz.ligar("");
  }
  function exemplo() { var L = NP.lido(CHAVE), u = L && L.usinas.filter(function (x) { return x.nome.length < 16; })[0]; return u ? u.nome : "minha usina"; }
  /* não ouviu ou não reconheceu: o que houve e os dois caminhos */
  var SEM_VOZ = "Não foi possível ouvir";
  function falhou(m, titulo, ir) {
    fechou = true; clearTimeout(pausa); cancelAnimationFrame(giro); voz = null; relogio.hidden = onda.hidden = true; estado.textContent = titulo || "Não reconhecido";
    dizer(m, true);
    NP.por(acoes, h("button", {type: "button", "class": "gc-btn gc-btn--primario pk-cheio", onclick: falar}, NP.onda(5), "Falar de novo"),
      h("button", {type: "button", "class": "gc-btn gc-btn--fantasma pk-cheio", onclick: function () { calar(); escolher({foco: true, ir: ir}); }}, "Escolher na lista"));
    acoes.firstChild.focus({preventScroll: true});
  }
  function entendeu() {
    var frase = texto, r = NP.R;
    clearTimeout(pausa);
    if (fechou) return;
    if (!frase) return falhou(window.PocketVoz.AVISOS["sem-texto"], SEM_VOZ);
    var v = voz; voz = null; if (v) v.cortar();
    som = 0; estado.textContent = "Reconhecido";
    ler().then(function (L) {
      if (fechou) return;
      var ach = window.PocketEntender.entender(frase, L), a = NP.areaDe(ach.area), destino = a ? a.id : r.a, aba = a ? ach.aba : r.a === "inicio" ? "" : r.aba;
      function ir(id) { return {a: destino, u: id, aba: aba, mes: destino === r.a ? r.mes : ""}; }
      if (ach.area && !a) return falhou("“" + NP.nomeDaArea(ach.area) + "” não está no seu acesso.", "Fora do seu acesso");
      if (ach.fora) return falhou("Nenhuma usina parecida com “" + ach.fora + "”.", "", ir);      // e a lista leva à opção que ela disse
      if (ach.usinas.length === 1 && ach.certas || !ach.usinas.length && (a || ach.todas)) {
        var u = ach.usinas[0] || (!ach.todas && r.u && NP.usinas.de(r.u)), id = u ? u.id : ach.todas ? "" : r.u;      // sem usina na frase, segue a que está em foco, e a janela a diz
        dizer([a && a.nome, u ? u.nome : ach.todas ? "Todas as usinas" : ""].filter(Boolean).join(", "));
        NP.anima(dito, [{opacity: 0.3}, {opacity: 1}], 260);
        setTimeout(function () { if (fechou) return; calar(); NP.vai(ir(id)); }, 640);
      } else if (ach.usinas.length) { calar(); escolher({so: ach.usinas, titulo: ach.certas ? "Qual " + comum(ach.usinas) + "?" : "Qual destas usinas?", ir: ir}); }
      else falhou("Nenhuma usina parecida com “" + frase + "”.");
    }).catch(function (e) { if (!fechou) falhou(e.message, "Sem a lista de usinas"); });
  }
  /* "Campo Belo 1", "Campo Belo 2" → "Campo Belo" */
  function comum(us) {
    var p = us[0].nome.split(" "), n = p.length;
    us.forEach(function (u) { var q = u.nome.split(" "), i = 0; while (i < n && q[i] === p[i]) i++; n = i; });
    return p.slice(0, n).join(" ") || "destas usinas";
  }
  ouve.addEventListener("cancel", calar);
  ouve.addEventListener("click", function (ev) { if (ev.target === ouve) calar(); });
  document.addEventListener("visibilitychange", function () { if (document.hidden && !fechou) calar(); });      // o celular saiu da tela: o microfone não fica ligado por trás

  NP.por(el("np-falar"), NP.onda(5), h("span", {}, "Falar"));
  el("np-falar").addEventListener("click", falar);
  el("np-qual").addEventListener("click", function () { escolher(); });

  NP.usinas = {
    /* sem a lista, a usina do endereço não tem nome e os cartões não têm número: quem está sem sinal tenta de novo sozinho. A sessão
       encerrada (0 e 401) espera a pessoa: tentar traria de volta o login que ela fechou */
    carregar: function carregar(ms) {
      ms = ms || 5000;
      ler().then(repintar, function (e) { repintar(); if (e.status === undefined || e.status >= 500) setTimeout(carregar, ms, Math.min(60000, ms * 2)); });
    },
    prontas: function () { return prontas; },
    de: function (id) { return porId[id] || null; },
    ler: ler, escolher: escolher, fecharFolha: fecharFolha
  };
})(window.NP);
