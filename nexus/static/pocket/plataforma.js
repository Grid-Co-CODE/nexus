/* A Performance no Nexus Pocket (27/12/2026): o Tempo real e a Análise leem as mesmas rotas da Sala de controle e da Análise das
   usinas, direto do navegador, sem moldura. Quem abre a sessão da plataforma é o passe do Nexus (60 s, um uso), como na moldura
   (static/porta.js); ela vale 12 h.
   - Abre no primeiro uso, e não no primeiro 401: a sessão que já está no navegador pode ser a de outra pessoa ou a da senha, que
     dura 30 dias, e a leitura sairia com o acesso dela.
   - Uma abertura por vez: quem pede no meio espera por ela. O 401 no meio do uso abre outra sessão e repete o pedido, uma vez.
   - O endereço da plataforma vai inteiro (new URL) e nunca pelo nexusRota: ela mora na raiz deste endereço, fora do prefixo do Nexus.
   O erro traz `message` (a frase da tela), `tipo` (a causa), `status` (o da própria leitura; 401 = sem sessão; 0 = a porta, a rede ou
   o prazo), `demorou` (o prazo venceu, e o servidor segue montando), `motivo` (o que o servidor disse, para o console) e `semVolta`
   (tentar de novo não muda nada).
   Sem página: tests/test_pocket_porta_27_12.py roda isto no Node, com um servidor de mentira. */
(function () {
  "use strict";
  var PRAZO_MS = 90000, PRAZO_PORTA_MS = 20000;                      // a usina grande fria leva até um minuto na fonte
  var FRASES = {
    rede: "Sem internet agora.",
    fora: "A Performance não respondeu agora.",
    sessao: "A sessão da Performance não abriu. Tente de novo.",
    recusa: "A Performance não aceitou a entrada pelo Nexus. Tente de novo.",
    acesso: "O seu acesso não abre a Performance. Fale com o administrador.",
    leitura: "O seu perfil na Performance não abre esta leitura. Fale com o administrador.",
    admin: "Esta parte é só dos administradores do Nexus.",
    desligada: "A Performance ainda não está ligada neste servidor."
  };
  // o porquê de cada 403 da plataforma, no `error` da resposta (plataforma/app.py, _portao_da_sessao_do_passe)
  var RECUSAS = {"sem acesso à Performance": "acesso", "só administradores do Nexus": "admin", "pedido de outro site": "recusa"};
  // tentar de novo não muda nada. O 403 do Nexus ("setor") fica fora: ele também é a leitura do setor que falhou agora
  var SEM_VOLTA = ["acesso", "leitura", "admin", "desligada"];
  function falha(tipo, texto, status, motivo) {
    return Object.assign(new Error(texto || FRASES[tipo]), {tipo: tipo, status: status || 0, motivo: motivo || "",
      demorou: tipo === "prazo", semVolta: SEM_VOLTA.indexOf(tipo) >= 0});
  }
  function json(texto) { try { return JSON.parse(texto); } catch (e) { return null; } }
  /* o texto do servidor vem em minúscula e sem ponto: "mês inválido" */
  function frase(t) { return t.charAt(0).toUpperCase() + t.slice(1) + (/[.!?]$/.test(t) ? "" : "."); }
  function formulario(dados) { return {method: "POST", body: new URLSearchParams(dados), cache: "no-store"}; }

  /* `o`: {nexus: o NP.pedir, rota: o nexusRota, buscar: o fetch, origem: a deste endereço, tela: a tela do Nexus que dá o passe} */
  function criar(o) {
    var aberta = false, abrindo = null;

    /* um pedido à plataforma. O salto (3xx) não se segue, e o prazo vale até o fim do corpo */
    function ir(caminho, op, ms) {
      var corte = new AbortController(), venceu = false, relogio = setTimeout(function () { venceu = true; corte.abort(); }, ms);
      return o.buscar(new URL(caminho, o.origem).href, Object.assign({credentials: "same-origin", cache: "no-store", redirect: "manual",
        headers: {Accept: "application/json"}, signal: corte.signal}, op)).then(function (r) {
        return r.type === "opaqueredirect" ? {salto: true, status: 0, texto: ""} : r.text().then(function (t) { return {status: r.status, texto: t}; });
      }).then(function (r) { clearTimeout(relogio); return r; }, function () {
        clearTimeout(relogio);
        throw venceu ? falha("prazo", "A leitura passou de " + ms / 1000 + " segundos.") : falha("rede");
      });
    }

    /* a sessão do Nexus que acabou é assunto do NP.pedir: ele abre o pop-up de login e repete. Quem disse "Agora não" recebe o 401,
       que as telas não repetem sozinhas. O 403 e o 404 da porta não seguem adiante: a tela os leria como os da leitura que pediu */
    function passe() {
      return o.nexus(o.rota("/t/performance/" + o.tela + "/passe"), formulario({p: "/painel/" + o.tela})).then(function (d) { return d.passe; }, function (e) {
        var tipo = {0: "nexus", 401: "nexus", 403: "setor", 404: "desligada"}[e.status] || "fora";
        throw falha(tipo, e.message, tipo === "nexus" ? 401 : 0);
      });
    }
    function entrar(p) {
      return ir("/painel/nexus/entrar", formulario({passe: p}), PRAZO_PORTA_MS).then(function (r) {
        if (r.salto) return;                                                       // aceito: o salto levaria à página da tela
        if (r.status === 404) throw falha("desligada");
        if (r.status !== 403) throw falha("fora");
        // o 403 daqui é uma página: "Sem acesso à Performance" (fora das listas) ou "Abra de novo pelo Nexus" (o passe não valeu)
        if (/<h1>\s*Sem acesso/.test(r.texto)) throw falha("acesso");
        throw falha("recusa", "", 0, (/Motivo:<\/b>\s*([^<]*)/.exec(r.texto) || [])[1]);
      }, function (e) { throw e.tipo === "prazo" ? falha("fora") : e; });
    }
    function abrir() {
      if (!abrindo) abrindo = passe().then(entrar).then(function () { abrindo = null; aberta = true; }, function (e) { abrindo = null; aberta = false; throw e; });
      return abrindo;
    }

    function ler(caminho, op) {
      return ir(caminho, op, op && op.prazo || PRAZO_MS).then(function (r) {
        var d = json(r.texto), dito = d && (d.motivo || d.erro || d.error) || "";    // às vezes o `error` é um código, e a frase vem no `motivo`
        if (r.status >= 200 && r.status < 300 && d != null) return d;
        if (r.status === 401) throw falha("sessao", "", 401, dito);
        if (r.status === 403) throw falha(RECUSAS[dito] || "leitura", "", 403, dito);
        if (r.status >= 400 && r.status < 500 && dito) throw falha("dado", frase(dito), r.status, dito);
        throw falha("fora", "", r.status, dito);
      });
    }
    function pedir(caminho, op) {
      return (aberta && !abrindo ? Promise.resolve() : abrir()).then(function () { return ler(caminho, op); }).catch(function (e) {
        if (e.tipo !== "sessao") throw e;
        return abrir().then(function () { return ler(caminho, op); });
      });
    }
    pedir.esquecer = function () { aberta = false; };                              // a próxima leitura abre outra sessão
    return pedir;
  }
  if (typeof window === "undefined") { module.exports = {criar: criar, FRASES: FRASES}; return; }
  var NP = window.NP;
  /* NP.perf("/api/...", {prazo: ms}) → Promise do JSON */
  NP.perf = criar({nexus: NP.pedir, rota: window.nexusRota, buscar: window.fetch.bind(window), origem: location.origin,
    tela: NP.areaDe("tempo") ? "sala-de-controle" : "analise-das-usinas"});
  /* quem entrou pelo pop-up de login pode ser outra pessoa, e o pop-up não encerra a sessão da plataforma. A casca também o abre
     sozinha (a conferência de 5 em 5 min e a volta à aba, _confere_sessao_js.html): por isso aqui, e não no NP.pedir */
  var reentrar = window.nexusReentrar;
  if (reentrar) window.nexusReentrar = function (o) {
    var pk = NP.el("pk-folha"), aberta = !!pk && pk.open;
    NP.usinas.fecharFolha(); NP.fecharFoto(); if (aberta) pk.close();              // a janela aberta por cima deixaria o login inerte, atrás dela
    return reentrar(o).then(function (ok) {
      if (aberta && !pk.open && NP.R.a === "os") pk.showModal();                    // a do OS Creator volta como estava: a pessoa escrevia nela
      if (ok) { NP.perf.esquecer(); if (!NP.usinas.prontas()) NP.usinas.carregar(); }      // a lista não insiste com a sessão encerrada: é daqui que ela volta
      return ok;
    });
  };
})();
