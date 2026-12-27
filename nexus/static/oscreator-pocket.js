/* O OS Creator dentro do Nexus Pocket (23/12/2026, templates/oscreator/pocket.html): a versão de celular dele, em três partes,
   a Solicitação, o Criar OS e o Histórico. Cada pedido tem três passos: dizer (por voz ou escrito), conferir a ficha e enviar.
   - Desde 27/12/2026 é uma das cinco áreas do Nexus Pocket: a casa (static/pocket/casa.js) diz quando entrar e sair, qual parte
     abrir e a usina em foco. O Fracttal só é lido na 1ª entrada aqui: quem veio ver o tempo real não precisa do login dele.
   - Quem cria são as rotas de sempre do OS Creator, com o mesmo corpo das telas de computador (solic.html, solic_eng.js,
     perf.js, tradicional.js): a ocorrência do ticket, as etiquetas e as datas seguem as regras de lá.
   - A IA só preenche a ficha. O que ela não resolveu fica em amarelo, nunca com o valor de antes calado, e nada sai sem o
     toque em enviar.
   - A hora é a do servidor (Brasília), e não a do celular: em MS e MT o relógio está uma hora atrás, e o evento e a
     ocorrência sairiam uma hora antes.
   - O rascunho mora no sessionStorage: o celular descarrega a aba em segundo plano. As fotos não cabem lá: a tela avisa.
   - O texto que vem do servidor entra por textContent (a função `h`), nunca como HTML. */
(function () {
  "use strict";
  var eu = document.currentScript, LOGIN = eu.dataset.login, NP = window.NP, dentro = false;
  function el(id) { return document.getElementById(id); }
  var corpo = el("pk-corpo"), pe = el("pk-pe"), folha = el("pk-folha"), titulo = el("pk-titulo"), voltar = el("pk-voltar"), partes = el("pk-partes"), fala = el("pk-fala");
  var NOME = titulo.textContent, CHAVE = "nexus.oscreator.pocket", MB = 1048576;
  var C = null, desvio = 0;                      // o "pocket/inicio" (usinas, atividades, temas, limites) e o relógio do servidor
  var fotos = {solic: [], os: []}, preparando = {solic: 0, os: 0}, guardados = {}, ocupado = null, escuta = null, foco = "", passoVisto = "";

  // ── ferramentas ────────────────────────────────────────────────────────────
  function h(tag, at) {
    var e = document.createElement(tag), i;
    Object.keys(at || {}).forEach(function (k) {
      var v = at[k];
      if (v == null || v === false) return;
      if (k.indexOf("on") === 0) e.addEventListener(k.slice(2), v);
      else if (k === "value") e.value = v;
      else e.setAttribute(k, v === true ? "" : v);
    });
    for (i = 2; i < arguments.length; i++) [].concat(arguments[i]).forEach(function (f) {
      if (f != null && f !== false) e.appendChild(typeof f === "object" ? f : document.createTextNode(f));
    });
    return e;
  }
  function por(onde, filhos) { onde.replaceChildren.apply(onde, filhos.filter(Boolean)); }
  function ico(n) { return h("i", {"class": "ph ph-" + n, "aria-hidden": "true"}); }
  function botao(texto, icone, tipo, aoTocar, at) {
    return h("button", Object.assign({type: "button", "class": "gc-btn gc-btn--" + tipo + " pk-cheio", onclick: aoTocar}, at || {}), icone && ico(icone), texto);
  }
  function aviso(texto, erro) { return texto && h("p", {"class": "pk-aviso" + (erro ? " pk-aviso--erro" : ""), role: erro ? "alert" : null}, texto); }
  function espera(texto) { return h("p", {"class": "pk-espera"}, h("span", {"class": "pk-gira", "aria-hidden": "true"}), texto); }
  function norm(t) {
    return String(t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9.]+/g, " ").trim();
  }
  function p2(n) { return (n < 10 ? "0" : "") + n; }
  function agora(dias, hora) {                   // "AAAA-MM-DDTHH:MM" de Brasília; `dias` (e a `hora` cheia) à frente
    var d = new Date(Date.now() + desvio + (dias || 0) * 86400000);
    if (hora != null) d.setUTCHours(hora, 0, 0, 0);
    return d.toISOString().slice(0, 16);
  }
  function br(t) { return t ? t.slice(8, 10) + "/" + t.slice(5, 7) + ", " + t.slice(11, 16) : ""; }
  function plural(n, um, varios) { return n + " " + (n === 1 ? um : varios); }
  function q(o) { return new URLSearchParams(o).toString(); }
  function json(dados, sinal) {
    return {method: "POST", headers: {"Accept": "application/json", "Content-Type": "application/json"}, body: JSON.stringify(dados), signal: sinal};
  }

  /* o pedido ao OS Creator ("pocket/inicio" é /os/api/pocket/inicio). Sem o login do Fracttal, o pop-up de login da casca
     abre por cima e nada se perde: a leitura segue sozinha; o envio (`envio`) volta à ficha, e a pessoa toca de novo */
  function pedir(caminho, op, envio) {
    return window.nexusPedir(nexusRota("/os/api/") + caminho, Object.assign({redirect: "manual"}, op)).then(function (r) {
      if (r) return r;
      throw new TypeError("a resposta chegou sem o corpo");
    }).catch(function (e) {
      if (!e.status && e.name === "TypeError") { e.message = "Sem internet agora. O que você escreveu está guardado."; e.semRede = true; }
      if (e.status === 0) e.status = 401;                       // o salto do portão ao login: a sessão do Nexus já tinha acabado
      if (e.status !== 401) throw e;
      // sem `login`, é a sessão do Nexus que acabou junto: o nexusPedir já abriu o pop-up, e aqui se espera o mesmo
      return entrar(e.login ? "os" : "nexus").then(function (entrou) {
        if (entrou && !envio) return pedir(caminho, op);
        if (entrou) throw Object.assign(new Error("A sua sessão do Fracttal caiu no envio."), {status: 401});
        fecharFolha(); telaLogin(); e.tratado = true;
        throw e;
      });
    });
  }
  /* o pop-up mora na página, e a folha (dialog modal) o cobriria: ela se fecha e volta como estava */
  var entrando = false, qualLogin = "os";
  function entrar(tipo) {
    var aberta = folha.open;
    tipo = qualLogin = tipo || qualLogin;
    if (!window.nexusReentrar) return Promise.resolve(false);
    entrando = true;
    if (aberta) folha.close();
    return window.nexusReentrar({tipo: tipo}).then(function (ok) {
      entrando = false;
      if (ok && aberta && !folha.open) folha.showModal();
      return ok;
    });
  }
  /* as leituras que não mudam no meio do pedido (ativos da usina, responsáveis, tipos) vão uma vez só */
  function ler(caminho) {
    if (!guardados[caminho]) guardados[caminho] = pedir(caminho).then(function (d) {
      // a falha passageira volta 200 com a lista vazia e um aviso: guardada, travava o campo até recarregar a página
      if (d.erro || d.aviso || ["pessoas", "ativos", "tipos"].some(function (k) { return d[k] && !d[k].length; })) delete guardados[caminho];
      return d;
    }, function (e) { delete guardados[caminho]; throw e; });
    return guardados[caminho];
  }

  // ── o estado ───────────────────────────────────────────────────────────────
  function novoSolic(setor) {
    return {passo: "dizer", setor: setor || "pcm", texto: "", mudanca: "", outros: {}, ia: false, avisos: [], sug: {}, pop: "", motivo: "",
            f: {usina: "", ativos: [], titulo: "", descricao: "", tema: "", classif1: null, subs: null, extras: [], subsMexidas: false, os_pai: null,
                data: "", responsavel: null, evento: "", urgente: false}};
  }
  function novoOs() {
    return {passo: "dizer", texto: "", mudanca: "", ia: false, avisos: [], sug: {},
            f: {atividade: "", usina: "", ativos: [], titulo: "", tipo: null, observacao: "", responsavel: null, evento: "", ocorrencia: true, qtds: {}, qtdLida: null}};
  }
  var E = {parte: "solic", solic: novoSolic(), os: novoOs(), hist: {tipo: "solic", visao: "criadas", busca: "", pagina: 1}};
  function restaurar() {
    var g = null;
    try { g = JSON.parse(sessionStorage.getItem(CHAVE) || "null"); } catch (e) { /* sem o rascunho: começa do zero */ }
    if (g && g.v === 3 && g.quem === C.quem) {                      // o rascunho é de quem o escreveu
      E.parte = g.parte; E.solic = g.solic; E.os = g.os; E.hist.visao = g.visao || "criadas"; E.hist.tipo = g.tipo || "solic";
      ["solic", "os"].forEach(function (p) {
        var s = E[p], n = (g.fotos || {})[p];
        if (s.passo === "pronto") { if (s.visto) E[p] = p === "os" ? novoOs() : novoSolic(s.setor); return; }      // o número que ninguém viu espera
        if (s.saindo) { s.saindo = false; s.incerto = s.setor || "os"; }       // a página saiu do ar no meio do envio
        if (n) s.avisos = (n === 1 ? ["A foto não voltou. Escolha de novo."] : ["As " + n + " fotos não voltaram. Escolha de novo."]).concat(s.avisos);
      });
    }
  }
  function guardar() {
    try {
      sessionStorage.setItem(CHAVE, JSON.stringify({v: 3, quem: C.quem, parte: E.parte, solic: E.solic, os: E.os, visao: E.hist.visao, tipo: E.hist.tipo,
        fotos: {solic: fotos.solic.length, os: fotos.os.length}}));
    } catch (e) { /* cheio: segue sem */ }
  }
  /* as OS criadas aqui há pouco. A Performance só as vê na varredura seguinte do Fracttal, de 30 em 30 min, e até lá o mesmo inversor
     oferecia criar outra. `nomes`: o do Fracttal e o do tempo real, que no tracker são diferentes */
  var CRIADAS = "nexus.pocket.criadas", criadas = [];
  try { criadas = JSON.parse(sessionStorage.getItem(CRIADAS)) || []; } catch (e) { /* sem a memória da aba: vale a varredura */ }
  function cod(v) { return String(v || "").replace(/\s+/g, "").toUpperCase(); }
  function lembrarCriadas(s, folios, juntas) {
    var l = s.f.ativos, uma = folios.length === 1 && (juntas || l.length === 1);
    if (!uma && folios.length !== l.length) return;                  // parte falhou: não se sabe qual OS é de qual ativo
    l.forEach(function (a, i) {
      criadas.push({usina: s.f.usina, code: cod(a.code), nomes: [norm(a.curto)].concat(s.pronta && s.pronta.id === a.id ? norm(s.pronta.ativo) : []), os: folios[uma ? 0 : i], status: "criada às " + agora().slice(11), em: Date.now()});
    });
    criadas = criadas.slice(-40);
    try { sessionStorage.setItem(CRIADAS, JSON.stringify(criadas)); } catch (e) { /* idem */ }
    NP.esquecer("conferir-"); NP.esquecer("osperf:");
  }
  /* a OS criada aqui para este equipamento da usina `u`, até 2 h depois: {os, status}. `codigos`: os do ativo no Fracttal, que a Performance sabe */
  NP.osCriada = function (u, nome, codigos) {
    var us = (NP.usinas.de(u) || {}).os || [], alvo = norm(nome), cs = codigos.map(cod).filter(Boolean);
    return criadas.filter(function (c) {
      return Date.now() - c.em < 7200000 && us.indexOf(c.usina) >= 0 && (c.nomes.indexOf(alvo) >= 0 || cs.some(function (k) { return c.code.slice(-k.length) === k; }));
    }).pop() || null;
  };
  /* por que a usina em foco não tem nome no OS Creator: a ligação ainda não veio, ou ela não está mesmo lá */
  function semFracttal() { return (NP.lido("usinas") || {sem_os: true}).sem_os ? " não pôde ser ligada ao Fracttal agora" : " não está na lista do Fracttal"; }
  function P() { return E[E.parte]; }
  function usinaDe(nome) { return C.usinas.filter(function (u) { return u.usina === nome; })[0]; }
  function atividade() { return C.atividades.filter(function (a) { return a.chave === E.os.f.atividade; })[0]; }
  function nomes(ativos) { return ativos.map(function (a) { return a.curto; }).join(", "); }
  function ativoDe(a) { return {id: a.id, code: a.code, curto: a.curto || a.label || a.code, tipo: a.tipo || "", tipo_nome: a.tipo_nome || ""}; }
  /* a "Estrutura Trackers" da usina (o ativo-pai) e as controladoras valem por um conjunto: não entram no "Marcar os N", e a
     ocorrência delas pede quantos trackers pararam (perf_alvos._eh_tracker_generalizado) */
  function conjunto(a) { return a.tipo === "Estrutura Trackers" ? /estrutura.*tracker/.test(norm(a.curto)) : E.parte === "os" && E.os.f.atividade === "tracker"; }

  // ── a folha: escolher ou escrever um campo ─────────────────────────────────
  function abrirFolha(nome, meio, rodape, busca) {
    por(folha, [
      h("div", {"class": "pk-folha-alto"}, h("h2", {id: "pk-folha-t", tabindex: "-1"}, nome),
        h("button", {type: "button", "class": "pk-ico", "aria-label": "Fechar", onclick: fecharFolha}, ico("x"))),
      busca && h("div", {"class": "pk-folha-busca"}, busca), h("div", {"class": "pk-folha-meio"}, meio),
      rodape && h("div", {"class": "pk-folha-pe"}, rodape)]);
    if (!folha.open) folha.showModal();
    ajustarAoTeclado();
    el("pk-folha-t").focus({preventScroll: true});
  }
  function fecharFolha() { if (folha.open) folha.close(); }
  folha.addEventListener("click", function (e) { if (e.target === folha) fecharFolha(); });
  folha.addEventListener("close", function () {
    if (escuta) escuta.cortar();
    folha.style.height = folha.style.top = "";
    if (repinta && !folha.open) repintar(E.parte); else focar();
  });
  /* o teclado do celular encolhe só a área visível (visualViewport): sem isto o "Pronto" ficava atrás dele, como na gaveta
     das ETMs (etm-casos.js) */
  function ajustarAoTeclado() {
    var vv = window.visualViewport, menor = !!vv && folha.open && vv.height < window.innerHeight - 1;
    folha.style.height = menor ? vv.height + "px" : "";
    folha.style.top = menor ? vv.offsetTop + "px" : "";
    // dizendo o pedido: a tela encolhe junto, e o "Preencher com IA" fica logo acima do teclado
    var diz = !!vv && !folha.open && vv.height < window.innerHeight - 120 && !!document.activeElement.closest(".pk-texto");
    el("pk").classList.toggle("pk--teclado", diz);
    if (diz) el("pk").style.setProperty("--alto", vv.height + "px"); else el("pk").style.removeProperty("--alto");
  }
  if (window.visualViewport) ["resize", "scroll"].forEach(function (ev) { window.visualViewport.addEventListener(ev, ajustarAoTeclado); });

  /* itens: [{id, nome, sub, busca, fora}]; o: {varios, marcados:[id], sugeridos:[id], aoFim(ids), vazio} */
  function folhaLista(nome, itens, o) {
    var marcados = new Set(o.marcados || []), LIMITE = 60, lista = h("div", {"class": "pk-lista"});
    var rodape = o.varios ? botao("", "", "primario", function () { fecharFolha(); o.aoFim(Array.from(marcados)); }) : null;
    var campo = itens.length > 8 ? h("input", {type: "search", "class": "gc-campo", placeholder: "Buscar", "aria-label": "Buscar em " + nome, autocomplete: "off", enterkeyhint: "search", oninput: function () { pintar(); }}) : null;
    function linha(i) {
      var sim = marcados.has(i.id);
      return h("li", {role: "none"}, h("button", {type: "button", "class": "pk-linha", "data-id": i.id, role: o.varios ? "checkbox" : "radio", "aria-checked": String(sim), onclick: function () {
        if (!o.varios) { fecharFolha(); return o.aoFim([i.id]); }
        if (sim) marcados.delete(i.id); else marcados.add(i.id);
        pintar(i.id);
      }}, h("span", {"class": "pk-marca" + (o.varios ? "" : " pk-marca--uma")}, sim && ico("check")), h("span", {}, h("b", {}, i.nome), i.sub && h("small", {}, i.sub))));
    }
    function grupo(linhas_, rotulo) { return h("ul", {"class": "pk-linhas", role: o.varios ? "group" : "radiogroup", "aria-label": rotulo}, linhas_.map(linha)); }
    function pintar(volta) {
      var ps = norm(campo && campo.value).split(" ").filter(Boolean);
      var acha = itens.filter(function (i) { var t = norm(i.nome + " " + (i.sub || "") + " " + (i.busca || "")); return ps.every(function (p) { return t.indexOf(p) >= 0; }); });
      var sug = ps.length ? [] : itens.filter(function (i) { return (o.sugeridos || []).indexOf(i.id) >= 0; });
      var resto = acha.filter(function (i) { return sug.indexOf(i) < 0; }), marcaveis = acha.filter(function (i) { return !i.fora; });
      var todos = marcaveis.every(function (i) { return marcados.has(i.id); });
      por(lista, [
        sug.length && h("p", {"class": "ui-kicker"}, "Parecidos com o pedido"), sug.length && grupo(sug, "Parecidos com o pedido"),
        o.varios && marcaveis.length > 1 && marcaveis.length <= 60 && h("button", {type: "button", "class": "gc-btn gc-btn--fantasma pk-marcar", onclick: function () {
          marcaveis.forEach(function (i) { if (todos) marcados.delete(i.id); else marcados.add(i.id); });
          pintar();
        }}, todos ? "Desmarcar todos" : "Marcar os " + marcaveis.length),
        resto.length ? grupo(resto.slice(0, LIMITE), nome) : !sug.length && h("p", {"class": "pk-nota"}, ps.length ? "Nada com esse nome." : (o.vazio || "Nada para escolher.")),
        resto.length > LIMITE && h("p", {"class": "pk-nota"}, "Mais " + (resto.length - LIMITE) + ": busque pelo nome ou pelo número.")]);
      if (rodape) rodape.textContent = marcados.size ? "Pronto (" + marcados.size + ")" : "Pronto";
      if (volta != null) { var b = [].filter.call(lista.querySelectorAll("[data-id]"), function (x) { return x.dataset.id === String(volta); })[0]; if (b) b.focus({preventScroll: true}); }
    }
    pintar();
    abrirFolha(nome, lista, rodape, campo);
  }
  function folhaCarregando(nome, promessa, depois) {
    abrirFolha(nome, espera("Carregando"));
    var minha = folha.firstChild;
    promessa.then(function (d) { if (folha.open && folha.firstChild === minha) depois(d); }, function (e) {
      if (!e.tratado && folha.open && folha.firstChild === minha) abrirFolha(nome, aviso(e.message, true));
    });
  }
  function folhaTexto(nome, valor, o) {
    var campo = o.linhas ? h("textarea", {"class": "gc-campo", maxlength: o.max, "aria-label": nome, value: valor || ""})
      : h("input", {type: "text", "class": "gc-campo", maxlength: o.max, "aria-label": nome, value: valor || "", enterkeyhint: "done"});
    function fim() { fecharFolha(); o.aoFim(campo.value.trim()); }
    if (!o.linhas) campo.addEventListener("keydown", function (e) { if (e.key === "Enter") { e.preventDefault(); fim(); } });
    abrirFolha(nome, [campo, o.nota && h("p", {"class": "pk-nota"}, o.nota)], botao("Pronto", "", "primario", fim));
    campo.focus();
  }
  function folhaData(nome, valor, o) {
    var campo = h("input", {type: "datetime-local", "class": "gc-campo", "aria-label": nome, value: valor || agora(), max: o.passado ? agora() : null});
    var erro = h("p", {"class": "pk-aviso", role: "alert", hidden: true}, "Escolha uma data que já passou.");
    abrirFolha(nome, [campo, erro], botao("Pronto", "", "primario", function () {
      if (!campo.value) return campo.focus();
      if (o.passado && campo.value > agora()) { erro.hidden = false; return; }
      fecharFolha(); o.aoFim(campo.value);
    }));
  }

  // ── falar ──────────────────────────────────────────────────────────────────
  var Rec = window.PocketVoz.doNavegador(window);
  document.addEventListener("visibilitychange", function () { if (document.hidden && escuta) escuta.cortar(); });
  /* dizer o pedido: a folha em branco e, embaixo, um botão verde só, que é sempre o próximo passo: Falar enquanto não há texto,
     o `rotulo` ("Preencher com IA") quando há. `aoTexto` guarda o que está escrito. Volta {campo, acoes}: na folha do "O que
     mudar" as ações vão no rodapé */
  function dizerOuEscrever(texto, dica, aoTexto, rotulo, aoPedir) {
    var campo = h("textarea", {"class": "pk-texto", placeholder: dica, "aria-label": dica, maxlength: C.limites.texto, value: texto, oninput: function () { ajustar(); desenhar(); aoTexto(campo.value); }});
    var bt = h("button", {type: "button", onclick: tocar}), vai = botao(rotulo, "", "primario", aoPedir), tempo = h("span", {"class": "gc-num", "aria-hidden": "true"}), tSom = null;
    var linha = h("p", {"class": "pk-falar-l", "aria-live": "polite"}), ouve = false, tique = null, minha = null;
    function ajustar() {
      campo.style.flex = "none"; campo.style.height = "auto";
      campo.style.height = Math.min(campo.scrollHeight, 330) + "px"; campo.style.flex = "";
    }
    function dizer(t, erro) { linha.textContent = t; linha.classList.toggle("pk-falar-l--erro", !!erro); }
    function desenhar() {
      var tem = !!campo.value.trim(), nome = ouve ? "Parar" : tem ? "Falar mais" : "Falar";
      bt.className = "gc-btn pk-falar " + (ouve ? "pk-falar--ouve" : tem ? "gc-btn--contorno pk-falar--mais" : "gc-btn--primario");
      bt.setAttribute("aria-label", nome); bt.title = nome;
      por(bt, ouve ? [h("span", {"class": "pk-parar", "aria-hidden": "true"}), h("span", {}, nome), onda(26), tempo] : [onda(5), h("span", {}, "Falar")]);
      vai.hidden = ouve || !tem;
    }
    function estado(e, motivo) {
      var t0 = Date.now();
      function conta() { var s = Math.round((Date.now() - t0) / 1000); tempo.textContent = Math.floor(s / 60) + ":" + p2(s % 60); }
      ouve = e === "ouvindo";
      clearInterval(tique);
      campo.readOnly = ouve;
      if (ouve) { conta(); tique = setInterval(conta, 1000); }
      dizer(ouve ? "" : motivo || "", !ouve && !!motivo);
      if (ouve) fala.textContent = "Ouvindo";
      desenhar();
      if (!ouve && escuta === minha) escuta = null;
    }
    /* a onda cresce quando o navegador ouve a pessoa, e volta ao sossego na pausa */
    function som() {
      bt.classList.add("pk-falar--som"); clearTimeout(tSom);
      tSom = setTimeout(function () { bt.classList.remove("pk-falar--som"); }, 1200);
    }
    function tocar() {
      if (minha && minha.ativa()) {                                  // ainda à espera do texto final: não liga outra por cima
        clearInterval(tique); bt.classList.add("pk-falar--fim");
        return minha.parar();
      }
      if (!Rec) { campo.focus(); return dizer("Neste navegador, use o microfone do teclado.", true); }
      if (escuta) escuta.cortar();
      minha = escuta = window.PocketVoz.criar({Rec: Rec, aoEstado: estado, aoSom: som, aoTexto: function (t) { som(); campo.value = t.slice(0, C.limites.texto); ajustar(); campo.scrollTop = campo.scrollHeight; aoTexto(campo.value); }});
      minha.ligar(campo.value);
    }
    desenhar();
    requestAnimationFrame(ajustar);
    return {campo: h("div", {"class": "pk-caixa"}, campo, linha), acoes: h("div", {"class": "pk-acoes"}, bt, vai)};
  }

  /* a onda sonora do Falar (Levi, 25/12/2026, no lugar do microfone: "um visual de onda sonoras, uma coisa mais quadradinha") */
  function onda(n) {
    var alturas = [30, 62, 100, 52, 78, 40, 88, 58, 34, 70], e = h("span", {"class": "pk-onda", "aria-hidden": "true"});
    for (var i = 0; i < n; i++) e.appendChild(h("i", {style: "--a:" + alturas[i % 10] + "%;--d:" + (i * 7 % 10) + "00ms"}));
    return e;
  }

  // ── a tela ─────────────────────────────────────────────────────────────────
  function focar() {                                // a linha que a pessoa abriu volta a ter o foco, para teclado e leitor de tela
    if (!foco || folha.open || entrando || document.querySelector(".nx-reentrar") || document.activeElement.closest("#pk-partes")) return;      // o login aberto: a senha caía na linha de trás
    var alvo = [].filter.call(corpo.querySelectorAll("[data-campo]"), function (b) { return b.dataset.campo === foco; })[0];
    if (alvo) alvo.focus({preventScroll: true});
  }
  corpo.addEventListener("focusin", function (e) { var b = e.target.closest("[data-campo]"); foco = b ? b.dataset.campo : ""; });
  /* o que chegou depois (a contagem, a foto pronta) só mexe na ficha; com a folha aberta, espera ela fechar */
  var repinta = false;
  function repintar(parte) {
    repinta = false;
    if (E.parte !== parte || parte === "hist" || P().passo !== "ficha" || ocupado) return guardar();
    if (folha.open) repinta = true; else pintar();
  }
  function pintar() {
    guardar();
    if (escuta) escuta.cortar();                    // a caixa vai sair da tela: o microfone não fica ligado por trás
    var ficha = E.parte !== "hist" && P().passo === "ficha", passo = E.parte + (E.parte === "hist" ? "" : P().passo) + (ocupado ? "*" : "");
    [].forEach.call(partes.children, function (b) {
      var sim = b.dataset.parte === E.parte;
      b.setAttribute("aria-selected", String(sim)); b.setAttribute("aria-disabled", String(!!ocupado)); b.tabIndex = sim ? 0 : -1;
      if (sim) corpo.setAttribute("aria-labelledby", b.id);
    });
    partes.hidden = ficha; voltar.hidden = !ficha || !!ocupado;
    if (dentro) NP.semBarra(ficha);                 // na ficha, o rodapé é do botão de enviar
    titulo.textContent = !ficha ? NOME : E.parte === "os" ? "Criar OS" : "Solicitação " + (E.solic.setor === "pcm" ? "ao PCM" : "à " + C.setores[E.solic.setor].nome);
    pe.hidden = true;
    if (ocupado) { por(corpo, [espera(ocupado.texto), ocupado.parar && h("div", {"class": "pk-fim"}, botao("Cancelar", "", "contorno", ocupado.parar))]); fala.textContent = ocupado.texto; }
    else if (E.parte === "hist") telaHist();
    else ({dizer: telaDizer, ficha: telaFicha, pronto: telaPronto})[P().passo]();
    // o passo mudou: a página volta ao alto, e o foco vai ao título (é por ele que o leitor de tela sabe que mudou)
    if (dentro && passoVisto && passoVisto !== passo && !document.activeElement.closest("#pk-partes")) { foco = ""; window.scrollTo(0, 0); titulo.focus({preventScroll: true}); }
    passoVisto = passo;
    focar();
  }
  function telaLogin() {
    ocupado = null; pe.hidden = true; partes.hidden = true; voltar.hidden = true; titulo.textContent = NOME;
    if (dentro) NP.semBarra(false);                 // a ficha escondia a barra, e quem não quer entrar agora ficava sem saída
    por(corpo, [h("p", {"class": "pk-recado"}, "Entre com a sua conta do Fracttal para pedir, criar e consultar OS."),
      h("div", {"class": "pk-fim"}, h("a", {"class": "gc-btn gc-btn--primario pk-cheio", href: LOGIN, onclick: function (e) {
        if (!window.nexusReentrar) return;
        e.preventDefault();
        entrar().then(function (entrou) { if (entrou) { if (C) pintar(); else comecar(); } });
      }}, "Entrar no Fracttal"))]);
  }
  partes.addEventListener("click", function (e) {
    var b = e.target.closest("[data-parte]"); if (!b || !C || ocupado || b.dataset.parte === E.parte) return;
    if (E.parte !== "hist" && P().passo === "pronto") limpar();
    NP.trocar({a: "os", u: NP.R.u, aba: b.dataset.parte});           // a parte mora no endereço: a volta de outra área abre nela
  });
  partes.addEventListener("keydown", function (e) {
    var d = {ArrowRight: 1, ArrowLeft: -1}[e.key], bs = [].slice.call(partes.children); if (!d) return;
    var b = bs[(bs.indexOf(document.activeElement) + d + bs.length) % bs.length]; b.focus(); b.click();
  });
  /* o voltar do celular: fecha o card, fecha a folha, sai da ficha; só depois sai da tela. A ficha que abriu pelo botão de outra tela
     (`direto`) volta para ela, com a OS guardada: a pessoa não passou pelo início do OS Creator, e a seta parava nele. A marca mora no
     passo de baixo do histórico: vale também depois de recarregar a página ou de passar por outra opção */
  function marcarVolta(direto) {
    if (history.state && history.state.pk) return;
    history.replaceState(direto ? {direto: 1} : null, ""); history.pushState({pk: 1}, "");
  }
  window.addEventListener("popstate", function () {
    if (!C || !dentro || NP.rotaDe(location.hash).a !== "os") return;            // a volta para outra área é da casa
    var card = document.querySelector(".nexus-card-os"), direto = !!(history.state && history.state.direto);
    if (card) { window.NexusOsCard.fechar(); if (E.parte !== "hist") marcarVolta(direto); return; }
    if (folha.open) { fecharFolha(); return marcarVolta(direto); }
    if (ocupado) return marcarVolta(direto);
    if (E.parte === "hist") return;
    if (P().passo === "ficha") P().passo = "dizer"; else if (P().passo === "pronto") limpar(); else return;
    if (direto) history.back(); else pintar();
  });
  voltar.addEventListener("click", function () { if (history.state && history.state.pk) history.back(); else { P().passo = "dizer"; pintar(); } });
  function irAFicha() { P().passo = "ficha"; if (dentro) marcarVolta(); pintar(); }

  function telaDizer() {
    var s = P(), solic = E.parte === "solic", emFoco = s.f.usina && s.f.usina === s.doFoco ? usinaDe(s.f.usina) : null, temFicha = !!((s.f.usina && !emFoco) || s.f.titulo || s.f.ativos.length);
    var dica = emFoco ? (solic ? "Fale ou escreva: o que fazer e em qual ativo de " + emFoco.curta + "?" : "Fale ou escreva: qual atividade, em quais ativos de " + emFoco.curta + " e com quem?")
      : solic ? "Fale ou escreva: o que fazer, em qual ativo e em qual usina?" : "Fale ou escreva: qual atividade, em quais ativos, em qual usina e com quem?";
    var fala_ = dizerOuEscrever(s.texto, dica, function (t) { s.texto = t; guardar(); },
      C.ia ? "Preencher com IA" : "Continuar", C.ia ? function () { preencher(s.texto, false); } : semIa);
    por(corpo, [
      solic && escolha("Para qual setor", ["pcm", "performance", "engenharia"].map(function (k) { return [k, C.setores[k].nome]; }), s.setor, trocarSetor),
      aviso(s.erro, true), !C.ia && aviso("A IA está indisponível. O que você disser vai para o campo " + (solic ? s.setor === "pcm" ? "Detalhes" : "Problema" : "Observação") + "."),
      fala_.campo, h("div", {"class": "pk-fim"}, fala_.acoes,
        botao(temFicha ? "Voltar à ficha" : "Preencher à mão", "", "fantasma", irAFicha),
        temFicha && botao("Começar de novo", "", "fantasma", function () {
          abrirFolha("Começar de novo", h("p", {"class": "pk-recado"}, "A ficha e as fotos deste pedido serão apagadas."), botao("Apagar a ficha", "", "primario", function () { fecharFolha(); limpar(); pintar(); }));
        }))]);
  }
  /* sem a IA, o Falar segue na tela (Levi, 25/12/2026: "Tem que aparecer essa opção") e o texto vai para a ficha como foi dito */
  function semIa() {
    var s = P(), campo = E.parte === "solic" ? "descricao" : "observacao", ja = s.f[campo];
    if (ja.indexOf(s.texto) < 0) s.f[campo] = (ja ? ja + "\n" : "") + s.texto;
    irAFicha();
  }
  /* uma escolha entre poucas, todas à vista: [[chave, nome]] */
  function escolha(nome, opcoes, atual, aoTrocar, leve) {
    return h("div", {"class": "pk-escolha" + (leve ? " pk-escolha--leve" : ""), role: "group", "aria-label": nome}, opcoes.map(function (o) {
      return h("button", {type: "button", "data-campo": o[0], "aria-pressed": String(o[0] === atual), onclick: function () { aoTrocar(o[0]); }}, o[1]);
    }));
  }
  function trocarSetor(k) {                       // o que vale para os três setores vai junto; o resto é de cada um
    var v = E.solic, n, outros = v.outros;
    if (k === v.setor) return;
    foco = k;
    outros[v.setor] = {f: v.f, pop: v.pop, motivo: v.motivo};
    n = E.solic = Object.assign(novoSolic(k), outros[k], {texto: v.texto, ia: v.ia, incerto: v.incerto, doFoco: v.doFoco, outros: outros});
    delete outros[k];
    ["usina", "ativos", "titulo", "descricao", "evento", "urgente"].forEach(function (c) { n.f[c] = v.f[c]; });
    acertarTema(); pintar();
  }
  function limpar() {
    fotos[E.parte].forEach(function (x) { URL.revokeObjectURL(x.url); });
    fotos[E.parte] = [];
    if (E.parte === "solic") E.solic = novoSolic(E.solic.setor); else E.os = novoOs();
    aplicarFoco();
  }

  // ── a IA ───────────────────────────────────────────────────────────────────
  function anteriorSolic(f) {
    return {cliente: (usinaDe(f.usina) || {}).cliente || "", usina: f.usina, tipo: (f.ativos[0] || {}).tipo_nome || "", ativo: nomes(f.ativos), titulo: f.titulo,
            descricao: f.descricao, tema: f.tema, classif1: (f.classif1 || {}).txt || "", pop: E.solic.pop, os_pai: f.os_pai ? String(f.os_pai.folio) : "",
            subtarefas: (f.subs || []).map(function (x) { return {desc: x.desc, tipo: x.tipo}; }), responsavel: (f.responsavel || {}).name || "", evento: f.evento};
  }
  function anteriorOs(f) {
    return {atividade: f.atividade, usina: f.usina, ativos: f.ativos.map(function (a) { return a.curto; }), titulo: f.titulo, observacao: f.observacao,
            responsavel: (f.responsavel || {}).name || "", evento: f.evento.replace("T", " ")};
  }
  /* a pergunta que a linha amarela já faz não se repete em cima da ficha; a do campo que segue preenchido, sim */
  function jaNaLinha(p, f) {
    if (/^Quando foi/.test(p)) return true;                                     // sem resposta vale agora, e a linha diz "Agora"
    if (/^(De qual cliente|Em qual usina|Qual destas usinas)/.test(p)) return !f.usina;
    if (/^(Em qual ativo|Qual destes ativos|Quais ativos)/.test(p)) return f.ativos.length !== 1;       // com vários, `fichaSolic` já avisa
    if (/^(Quem é o respons|Qual respons|Qual destes respons)/.test(p)) return !f.responsavel;
    return /^Qual é (a atividade|o nome)/.test(p);
  }
  function preencher(texto, mudanca) {
    var s = P(), parte = E.parte, f = s.f, tem = mudanca || !!(f.usina || f.titulo || f.ativos.length), corta = new AbortController(), mandado, feito = false;
    mandado = parte === "solic" ? {setor: s.setor, texto: texto, anterior: tem ? anteriorSolic(f) : null} : {texto: texto, anterior: tem ? anteriorOs(f) : null};
    s.erro = "";
    ocupado = {texto: "A IA está preenchendo", parar: function () { corta.abort(); }}; pintar();
    pedir(parte === "solic" ? "solic/ia/preencher" : "solic/ia/os", json(mandado, corta.signal)).then(function (r) {
      s.avisos = (r.avisos || []).slice();
      (parte === "solic" ? fichaSolic : fichaOs)(s, r);
      s.avisos = s.avisos.concat((r.perguntas || []).filter(function (p) { return !jaNaLinha(p, f); }));
      s.ia = true; s.mudanca = ""; feito = true;
    }).catch(function (e) {
      if (e.tratado || e.name === "AbortError") return;
      if (mudanca) s.avisos = [e.message]; else s.erro = e.message;
    }).then(function () {
      if (!ocupado) return;
      ocupado = null;
      if (feito) irAFicha(); else pintar();
      if (feito) { var n = linhas().filter(function (l) { return l.falta; }).length; fala.textContent = "Ficha preenchida" + (n ? ", " + (n === 1 ? "falta 1 campo" : "faltam " + n + " campos") : "") + "."; }
    });
  }
  /* a ficha passa a ser a da IA. O que ela mudou e o catálogo não resolveu fica VAZIO (amarelo): com o valor de antes, "troca
     de técnico" sem dizer qual, havendo dois, criava a OS para o de antes sem avisar */
  function fichaSolic(s, r) {
    var f = s.f, mudou = r.usina && r.usina !== f.usina, pcm = s.setor === "pcm", varios = f.ativos.length > 1;
    if (r.usina) f.usina = r.usina;
    else if ((r.usinas_sugeridas || []).length) { f.usina = ""; mudou = true; }
    if (r.ativo) {
      if (!f.ativos.some(function (a) { return a.id === r.ativo.id; })) f.ativos = [ativoDe(r.ativo)];
    } else if (mudou || (!varios && ((r.ativos_sugeridos || []).length || s.avisos.length))) f.ativos = [];
    else if (varios) s.avisos.push("Confira os ativos: a IA não mexeu na lista.");
    if (r.titulo) { f.titulo = r.titulo; s.motivo = ""; }
    if (r.descricao) f.descricao = r.descricao;
    if (pcm) {
      var pop = (r.pop || {}).chave || "", mesmo = (r.tema || "") === f.tema && pop === s.pop;
      f.tema = r.tema || ""; s.pop = pop;
      if (mesmo && f.subsMexidas && f.subs) {     // a lista que a pessoa editou fica: entram só as que o pedido acrescentou
        f.subs = somar(f.subs, (r.subtarefas || []).filter(function (x) { return x.da_ia; }));
      } else { f.subs = somar(r.subtarefas || [], (f.subs || []).filter(function (x) { return x.minha; })); f.subsMexidas = false; }
      f.extras = [];
      if (r.classif1 && r.classif1.id != null) f.classif1 = r.classif1;
      if (r.os_pai) f.os_pai = r.os_pai;
      if (!f.data) f.data = (r.programada_iso || "").replace(" ", "T");
      acertarTema();
    } else {
      f.responsavel = r.responsavel_escolhido || null;
      if (r.evento) f.evento = r.evento;
    }
    s.sug = {ativos: (r.ativos_sugeridos || []).map(function (a) { return a.id; }), usinas: r.usinas_sugeridas || []};
  }
  function fichaOs(s, r) {
    var f = s.f;
    if (r.atividade !== f.atividade || r.observacao !== f.observacao) f.qtds = {};      // outra atividade ou outro texto: a contagem é outra
    f.atividade = r.atividade; f.usina = r.usina; f.ativos = r.ativos; f.titulo = r.titulo || (r.atividade === "zero" ? f.titulo : "");
    f.observacao = r.observacao; f.responsavel = r.responsavel; if (r.evento) f.evento = r.evento;
    s.sug = {ativos: r.ativos_sugeridos.map(function (a) { return a.id; }), usinas: r.usinas_sugeridas.map(function (u) { return u.usina; }),
             pessoas: r.responsaveis_sugeridos.map(function (p) { return String(p.id_personnel); })};
    contarStrings(); unico();
  }

  // ── os campos ──────────────────────────────────────────────────────────────
  function mudar(fn) { return function (v) { P().erro = ""; fn(v); pintar(); }; }
  function escolherUsina() {
    var s = P(), f = s.f;
    folhaLista("Usina", C.usinas.map(function (u) { return {id: u.usina, nome: u.curta, sub: u.cliente + (u.codigo ? " · " + u.codigo : ""), busca: u.usina}; }),
      {marcados: f.usina ? [f.usina] : [], sugeridos: s.sug.usinas, aoFim: mudar(function (ids) {
        if (ids[0] === f.usina) return;
        f.usina = ids[0]; f.ativos = []; f.qtds = {}; s.sug.ativos = []; s.avisos = [];
        if (E.parte === "os") unico(); else acertarTema();
      })});
  }
  function lerAlvos() {
    var a = atividade(), f = E.os.f;
    if (a.chave === "zero") return lerAtivos(f.usina).then(function (l) { return {ativos: l, base: ""}; });
    return ler("performance/alvos?" + q({usina: f.usina, frase: a.frase})).then(function (d) {
      // a coleta abre em três modos: a estação, a planta ou os outros (a mesma regra do perf.js)
      var l = d.ativos.filter(function (x) { return a.modo === "etm" ? x.tipo === "Estação Meteorológica" : a.modo === "usina" ? x.tipo === "Usina" : a.chave !== "geracao" || (x.tipo !== "Estação Meteorológica" && x.tipo !== "Usina"); });
      return {ativos: l.map(function (x) { return Object.assign(ativoDe(x), {plano_id_task: x.plano_id_task, plano_id_item: x.plano_id_item, linkar: x.linkar, label: x.label}); }), base: d.base, erro: d.erro, cliente: d.cliente};
    });
  }
  function lerAtivos(usina) {
    return ler("solicitacao/engenharia/ativos?" + q({usina: usina})).then(function (d) { return d.ativos.map(ativoDe); });
  }
  /* a planta e a estação costumam ser uma só: já vem marcada. A resposta que chega depois de a pessoa trocar a usina ou a
     atividade não vale mais */
  function unico() {
    var a = atividade(), f = E.os.f, usina = f.usina;
    if (!a || !usina || f.ativos.length || (a.modo !== "usina" && a.modo !== "etm")) return;
    lerAlvos().then(function (d) {
      if (f !== E.os.f || f.usina !== usina || f.atividade !== a.chave || f.ativos.length || d.ativos.length !== 1) return;
      f.ativos = d.ativos; repintar("os");
    }).catch(function () { /* a pessoa escolhe na lista */ });
  }
  function escolherAtivos() {
    var s = P(), f = s.f, os = E.parte === "os";
    if (os && !f.atividade) return escolherAtividade();
    if (!f.usina) return escolherUsina();
    folhaCarregando("Ativos", os ? lerAlvos() : lerAtivos(f.usina), function (d) {
      var lista = os ? d.ativos : d, por_ = {};
      lista.forEach(function (a) { por_[a.id] = a; });
      // na ordem de quem conta: 1.2 antes de 1.10
      lista = lista.slice().sort(function (a, b) { return (a.tipo_nome || "").localeCompare(b.tipo_nome || "") || a.curto.localeCompare(b.curto, "pt-BR", {numeric: true}); });
      folhaLista("Ativos", lista.map(function (a) { return {id: a.id, nome: a.curto, sub: a.tipo_nome && norm(a.curto).indexOf(norm(a.tipo_nome)) < 0 ? a.tipo_nome : "", busca: a.code, fora: conjunto(a)}; }),
        {varios: true, marcados: f.ativos.map(function (a) { return a.id; }).filter(function (i) { return por_[i]; }), sugeridos: s.sug.ativos,
         vazio: (os && d.erro) || "Esta usina não tem ativo para esta atividade.", aoFim: mudar(function (ids) {
           f.ativos = ids.map(function (i) { return por_[i]; }); s.avisos = [];
           if (!os) acertarTema();
         })});
    });
  }
  function escolherAtividade() {
    var f = E.os.f;
    folhaLista("Atividade", C.atividades.map(function (a) { return {id: a.chave, nome: a.nome}; }), {marcados: [f.atividade], aoFim: mudar(function (ids) {
      if (ids[0] === f.atividade) return;
      f.atividade = ids[0]; f.ativos = []; f.qtds = {}; unico(); contarStrings();
    })});
  }
  function escolherResponsavel() {
    var s = P(), f = s.f, solic = E.parte === "solic";
    folhaCarregando("Responsável", ler(solic ? "solicitacao/" + s.setor + "/responsaveis" : "responsaveis"), function (d) {
      var ps = d.pessoas.filter(function (p) { return p.id_personnel != null; });
      folhaLista("Responsável", ps.map(function (p) { return {id: String(p.id_personnel), nome: p.name}; }), {marcados: f.responsavel ? [String(f.responsavel.id_personnel)] : [], sugeridos: s.sug.pessoas,
        vazio: d.aviso, aoFim: mudar(function (ids) { var p = ps.filter(function (x) { return String(x.id_personnel) === ids[0]; })[0]; f.responsavel = {id_personnel: p.id_personnel, name: p.name, code: p.code}; s.avisos = s.avisos.filter(function (t) { return !/respons|equipe/.test(t); }); })});
    });
  }
  /* o tema vale para TODOS os tipos marcados, como no computador: com um inversor e um tracker, a solicitação vai sem tema */
  function temasQueValem() {
    var tipos = E.solic.f.ativos.map(function (a) { return norm(a.tipo); });
    return tipos.length ? C.temas.filter(function (x) { var dele = x.tipos.map(norm); return tipos.every(function (t) { return dele.indexOf(t) >= 0; }); }) : [];
  }
  function acertarTema() {
    var f = E.solic.f;
    if (E.solic.setor !== "pcm" || !f.ativos.length) return;         // sem o ativo, o tema espera: é o tipo dele que decide
    if (f.tema && !temasQueValem().some(function (t) { return t.chave === f.tema; })) trocarTema("");
    else if (!f.tema && !E.solic.pop && !f.subsMexidas && !E.solic.ia) f.subs = null;     // a base muda com o tipo do ativo
  }
  /* o tema manda na Classificação 1, nas subtarefas e no título que ele mesmo pôs; o que a pessoa escreveu ou editou fica */
  function trocarTema(chave) {
    var s = E.solic, f = s.f, t = C.temas.filter(function (x) { return x.chave === chave; })[0];
    var c1 = t && C.classif1.filter(function (x) { return norm(x.txt) === norm(t.classif1); })[0];
    f.tema = chave; s.pop = "";
    if (c1) f.classif1 = c1;
    if (!f.titulo || f.titulo === s.motivo) f.titulo = s.motivo = (t && (t.motivo || t.nome)) || "";
    f.extras = (f.subs || f.extras).filter(function (x) { return x.minha || x.da_ia; });       // as que a pessoa ou a IA pôs seguem
    f.subs = null; f.subsMexidas = false;
  }
  function somar(lista, mais) {
    var tem = lista.map(function (x) { return norm(x.desc); });
    return lista.concat(mais.filter(function (x) { return tem.indexOf(norm(x.desc)) < 0; }));
  }
  function lerSubs() {
    var f = E.solic.f;
    if (f.subs) return Promise.resolve(f.subs);
    var tema = f.tema, tipo = (f.ativos[0] || {}).tipo || "";
    return ler("solic/subtarefas?" + q({tema: tema, tipo: tipo})).then(function (d) {
      var l = somar(d.subtarefas, f.extras);
      if (!f.subs && f.tema === tema) f.subs = l;
      return f.subs || l;
    });
  }
  function editarSubs() {                         // numa cópia: só o "Pronto" grava, e o X desfaz a exclusão errada
    folhaCarregando("Subtarefas", lerSubs(), function (originais) {
      var l = originais.slice(), novo = h("input", {type: "text", "class": "gc-campo", placeholder: "Nova subtarefa", "aria-label": "Nova subtarefa", maxlength: 160, enterkeyhint: "done"});
      var lista = h("ul", {"class": "pk-linhas"});
      function pinta() {
        por(lista, l.map(function (x, i) {
          return h("li", {"class": "pk-com-liga"}, h("span", {"class": "pk-linha"}, h("span", {}, x.desc, x.anexo && h("small", {}, "Foto obrigatória"))),
            h("button", {type: "button", "class": "pk-liga", "aria-label": "Tirar a subtarefa " + x.desc, onclick: function () { l.splice(i, 1); pinta(); }}, ico("trash")));
        }));
        lista.hidden = !l.length;
      }
      function por1() { var t = novo.value.trim(); if (t) l.push({desc: t, tipo: "texto", anexo: false, minha: true}); novo.value = ""; return t; }
      function mais() { if (!por1()) return novo.focus(); pinta(); novo.scrollIntoView({block: "nearest"}); }
      novo.addEventListener("keydown", function (e) { if (e.key === "Enter") { e.preventDefault(); mais(); } });
      pinta();
      abrirFolha("Subtarefas", [lista, novo, botao("Acrescentar", "plus", "contorno", mais)], botao("Pronto", "", "primario", function () {
        por1();                                     // o que está escrito e não foi acrescentado também vale
        var f = E.solic.f; f.subsMexidas = f.subsMexidas || l.length !== originais.length || l.some(function (x, i) { return x !== originais[i]; });
        f.subs = l; fecharFolha(); pintar();
      }));
    });
  }

  // ── a ocorrência do ticket: quantas strings (ou trackers) cada ativo tem paradas ──
  var tContar = null;
  function contarStrings() {                      // a regra é do servidor (tickets_nasce.contar_strings): a tela só pergunta
    var f = E.os.f, a = atividade();
    clearTimeout(tContar); f.qtdLida = null;
    if (!a || a.chave !== "string") return;
    var texto = f.observacao;
    tContar = setTimeout(function () {
      pedir("performance/qtd?" + q({frase: a.frase, texto: texto})).then(function (d) {
        if (f === E.os.f && f.observacao === texto && f.atividade === a.chave) { f.qtdLida = d.qtd; repintar("os"); }
      }).catch(function () { /* o servidor conta de novo ao criar */ });
    }, 0);
  }
  function qtdDe(x) { return E.os.f.qtds[x.id] || (E.os.f.atividade === "tracker" ? 1 : E.os.f.qtdLida || 1); }
  function contando() { var f = E.os.f; return f.atividade === "string" && f.qtdLida == null && !!f.observacao; }
  /* o texto diz "string 3 do 2.1 e string 5 do 2.3": são 2 strings, e não 2 em cada inversor. Com mais de um, a pessoa diz */
  function faltaQtd() {
    var f = E.os.f, a = atividade();
    if (!a || !a.ocorrencia || !f.ocorrencia) return false;
    if (a.chave === "tracker") return f.ativos.some(function (x) { return conjunto(x) && !f.qtds[x.id]; });
    if (f.ativos.length < 2 || (f.qtdLida == null ? !f.observacao : f.qtdLida < 2)) return false;       // null: ainda não contou
    return f.ativos.some(function (x) { return !f.qtds[x.id]; });
  }
  function textoQtd() {
    var f = E.os.f, tr = f.atividade === "tracker", total = f.ativos.reduce(function (t, x) { return t + qtdDe(x); }, 0);
    if (!f.ocorrencia) return "Não";
    if (faltaQtd()) return "Diga quant" + (tr ? "os trackers" : "as em cada inversor");
    if (contando() && !f.ativos.every(function (x) { return f.qtds[x.id]; })) return "As strings da observação";
    return (tr ? plural(total || 1, "tracker", "trackers") : plural(total || 1, "string", "strings")) + (f.ativos.length > 1 ? ", em " + f.ativos.length + " ativos" : "");
  }
  function escolherQtd() {
    var f = E.os.f, tr = f.atividade === "tracker", vazio = faltaQtd();
    if (!f.ativos.length) return escolherAtivos();
    var campos = f.ativos.map(function (x) {
      return h("input", {type: "number", "class": "gc-campo pk-qtd", inputmode: "numeric", min: 1, max: 999, id: "pk-q" + x.id, value: (vazio || contando()) && !f.qtds[x.id] && (!tr || conjunto(x)) ? "" : qtdDe(x)});
    });
    abrirFolha(tr ? "Trackers parados" : "Strings paradas", h("ul", {"class": "pk-linhas"}, f.ativos.map(function (x, i) {
      return h("li", {"class": "pk-com-liga"}, h("label", {"class": "pk-linha", "for": "pk-q" + x.id}, h("span", {}, x.curto)), campos[i]);
    })), botao("Pronto", "", "primario", function () {
      var ruim = campos.filter(function (c) { return !(Number(c.value) >= 1 && Number(c.value) <= 999); })[0];
      if (ruim) return ruim.focus();
      fecharFolha();
      mudar(function () { f.qtds = {}; f.ativos.forEach(function (x, i) { f.qtds[x.id] = Math.round(Number(campos[i].value)); }); f.ocorrencia = true; })();
    }));
  }

  // ── a ficha ────────────────────────────────────────────────────────────────
  function linhas() {
    var s = P(), f = s.f, solic = E.parte === "solic", pcm = solic && s.setor === "pcm", a = solic ? null : atividade(), zero = a && a.chave === "zero";
    var u = usinaDe(f.usina), L = [];
    function campo(nome, valor, abrir, falta, op) { L.push(Object.assign({nome: nome, valor: valor, abrir: abrir, falta: !!falta}, op || {})); }
    if (!solic) campo("Atividade", a && a.nome, escolherAtividade, !a);
    campo("Usina", u ? u.curta : f.usina, escolherUsina, !f.usina);
    campo(f.ativos.length > 1 ? f.ativos.length + " ativos" : "Ativo", nomes(f.ativos), escolherAtivos, !f.ativos.length, {chave: "Ativo"});
    if (solic || zero) campo(solic ? "O que fazer" : "Nome da OS", f.titulo, function () { folhaTexto(solic ? "O que fazer" : "Nome da OS", f.titulo, {max: 80, nota: "Sem o nome do ativo: ele entra sozinho no título.", aoFim: mudar(function (t) { f.titulo = t; })}); }, !f.titulo, {vazio: "Escreva"});
    if (zero) campo("Tipo de tarefa", (f.tipo || {}).txt, function () {
      folhaCarregando("Tipo de tarefa", ler("tradicional/tipos"), function (d) {
        folhaLista("Tipo de tarefa", d.tipos.map(function (t) { return {id: t.id, nome: t.description}; }), {marcados: f.tipo ? [f.tipo.id] : [], aoFim: mudar(function (ids) {
          var t = d.tipos.filter(function (x) { return x.id === ids[0]; })[0]; f.tipo = {id: t.id, txt: t.description, crit: d.crit_default}; })});
      });
    }, !f.tipo);
    if (solic) campo(pcm ? "Detalhes" : "Problema", f.descricao, function () { folhaTexto(pcm ? "Detalhes" : "Problema", f.descricao, {linhas: 1, max: 1500, aoFim: mudar(function (t) { f.descricao = t; })}); }, !pcm && !f.descricao, {vazio: pcm ? "Sem detalhes" : "Escreva"});
    else campo("Observação", f.observacao, function () { folhaTexto("Observação", f.observacao, {linhas: 1, max: 1500, aoFim: mudar(function (t) { if (t === f.observacao) return; f.observacao = t; f.qtds = {}; contarStrings(); })}); }, false, {vazio: "Sem observação"});
    if (pcm) {
      var temas = temasQueValem(), tema = C.temas.filter(function (t) { return t.chave === f.tema; })[0];
      if (temas.length || tema) campo("Tema", tema ? tema.nome : "Sem tema", function () {
        folhaLista("Tema", [{id: "", nome: "Sem tema"}].concat(temas.map(function (t) { return {id: t.chave, nome: t.nome}; })), {marcados: [f.tema], aoFim: mudar(function (ids) { if (ids[0] !== f.tema) trocarTema(ids[0]); })});
      });
      campo("O ativo para?", (f.classif1 || {}).txt, function () {
        folhaLista("O ativo para?", C.classif1.map(function (x) { return {id: x.id, nome: x.txt}; }), {marcados: f.classif1 ? [f.classif1.id] : [], vazio: "O Fracttal não mandou as opções. Recarregue a tela.", aoFim: mudar(function (ids) { f.classif1 = C.classif1.filter(function (x) { return x.id === ids[0]; })[0]; })});
      }, !f.classif1);
      campo("Subtarefas", f.subs ? plural(f.subs.length, "subtarefa", "subtarefas") : (tema ? plural(tema.n_subs, "subtarefa", "subtarefas") + ", do tema" : "As padrão") + (f.extras.length ? ", e mais " + f.extras.length : ""), editarSubs);
      if (f.os_pai) campo("OS pai", String(f.os_pai.folio), null, false, {tirar: mudar(function () { f.os_pai = null; })});
      campo("Data sugerida", br(f.data || agora(6, 8)), function () { folhaData("Data sugerida", f.data || agora(6, 8), {aoFim: mudar(function (t) { f.data = t; })}); }, false, {padrao: !f.data});
    } else {
      campo("Responsável", (f.responsavel || {}).name, escolherResponsavel, !f.responsavel);
      campo("Aconteceu em", f.evento ? br(f.evento) : "Agora", function () { folhaData("Aconteceu em", f.evento, {passado: 1, aoFim: mudar(function (t) { f.evento = t; })}); }, false, {padrao: !f.evento});
    }
    if (a && a.ocorrencia) campo("Gerar ocorrência", textoQtd(), escolherQtd, faltaQtd(), {liga: f.ocorrencia, aoLigar: mudar(function () { f.ocorrencia = !f.ocorrencia; })});
    if (solic) campo("Urgente", f.urgente ? "Sim" : "Não", null, false, {padrao: !f.urgente, liga: f.urgente, aoLigar: mudar(function () { f.urgente = !f.urgente; })});
    return L;
  }
  function desenharLinha(l) {
    var chave = l.chave || l.nome, classe = "pk-linha" + (l.falta ? " pk-linha--falta" : "");
    function abrir(fn, c) { return function () { foco = c || chave; fn(); }; }
    var texto = h("span", {}, h("small", {}, l.nome), h("b", {"class": !l.falta && (!l.valor || l.padrao) ? "pk-leve" : null}, l.valor || l.vazio || "Escolha")), chaveiro = h("span", {"class": "pk-chave", "aria-hidden": "true"});
    if (l.liga != null && !l.abrir) return h("li", {}, h("button", {type: "button", "class": classe, "data-campo": chave, role: "switch", "aria-checked": String(!!l.liga), "aria-label": l.nome, onclick: abrir(l.aoLigar)}, texto, chaveiro));
    var linha = l.abrir ? h("button", {type: "button", "class": classe, "data-campo": chave, onclick: abrir(l.abrir)}, texto, l.liga == null && ico("caret-right")) : h("span", {"class": classe}, texto);
    if (l.liga != null) return h("li", {"class": "pk-com-liga"}, linha, h("button", {type: "button", "class": "pk-liga", "data-campo": chave + "*", role: "switch", "aria-checked": String(!!l.liga), "aria-label": l.nome, onclick: abrir(l.aoLigar, chave + "*")}, chaveiro));
    if (l.tirar) return h("li", {"class": "pk-com-liga"}, linha, h("button", {type: "button", "class": "pk-liga", "aria-label": "Tirar " + l.nome, onclick: l.tirar}, ico("trash")));
    return h("li", {}, linha);
  }
  /* "Tirar" e "Escolher" separados: o Android recente, com um campo só, abre a galeria sem a câmera */
  function linhaFotos() {
    var parte = E.parte, lista = fotos[parte], n = preparando[parte], ativo = parte === "os" && P().f.ativos.length > 1 ? ", no " + P().f.ativos[0].curto : "";
    function entrada(rotulo, icone, at) {
      var i = h("input", Object.assign({type: "file", accept: "image/*", hidden: true, onchange: function () { porFotos(parte, i.files); }}, at));
      return [i, h("button", {type: "button", "class": "pk-liga pk-foto-bt", "aria-label": rotulo, title: rotulo, onclick: function () { i.click(); }}, ico(icone))];
    }
    return h("li", {}, h("div", {"class": "pk-com-liga"},
      h("span", {"class": "pk-linha"}, h("span", {}, h("small", {}, "Fotos"), h("b", {"class": n || lista.length ? null : "pk-leve"}, n ? "Preparando " + plural(n, "foto", "fotos") : lista.length ? plural(lista.length, "foto", "fotos") + ativo : "Sem fotos"))),
      entrada("Tirar foto", "camera", {capture: "environment"}), entrada("Escolher fotos", "images", {multiple: true})),
      lista.length > 0 && h("ul", {"class": "pk-fotos"}, lista.map(function (x, i) {
        return h("li", {}, h("img", {src: x.url, alt: "Foto " + (i + 1)}), h("button", {type: "button", "aria-label": "Tirar da lista a foto " + (i + 1), onclick: function () { URL.revokeObjectURL(x.url); lista.splice(i, 1); pintar(); }}, ico("x")));
      })));
  }
  /* vários ativos: as atividades da Performance em modo geração e o "do zero" saem numa OS só, uma tarefa por ativo; a planta
     e a estação, uma OS por ativo (a mesma regra do perf.js); a solicitação ao PCM, uma por ativo */
  function agrupa() { return E.os.f.ativos.length > 1 && (atividade().modo === "geracao" || atividade().chave === "zero"); }
  function resumo() {
    var s = P(), f = s.f, os = E.parte === "os", n = f.ativos.length, a = os && atividade(), t = "";
    if (n > 1) t = !os && s.setor === "pcm" ? n + " solicitações, uma por ativo. " : os && a && !agrupa() ? n + " OS, uma por ativo. " : "1 OS com " + n + " tarefas, uma por ativo. ";
    if (os) return t + (!a ? "" : a.chave === "zero" ? "Programada para amanhã, neste horário" : "Programada para daqui a 10 minutos");
    return t + (s.setor === "pcm" ? "" : "Programada para " + br(f.urgente ? agora(2) : s.ia ? agora(6, 8) : agora(7)));
  }
  function avisoIncerto(s) {
    if (!s.incerto) return "";
    var pcm = s.incerto === "pcm";
    return h("div", {"class": "pk-aviso", role: "alert"}, h("p", {}, "O envio caiu no meio, e o pedido pode ter saído. Confira antes de enviar de novo."),
      botao("Ver no Histórico", "", "contorno", function () { E.hist.velho = true; verNoHistorico(pcm ? "solic" : "os", s.f.usina); }));
  }
  /* a OS criada noutra usina que não a em foco: o Histórico abre sem usina, senão ela não aparece nele */
  function verNoHistorico(tipo, usina) {
    E.hist.tipo = tipo; E.hist.visao = "criadas"; E.hist.busca = "";
    NP.trocar({a: "os", u: !usina || usina === usinaEmFoco() ? NP.R.u : "", aba: "hist"});
  }
  function telaFicha() {
    var s = P(), L = linhas(), os = E.parte === "os", rolagem = window.scrollY, pcm = !os && s.setor === "pcm";
    var falta = L.filter(function (l) { return l.falta; }), nota = resumo(), prep = preparando[E.parte];
    por(corpo, [avisoIncerto(s), aviso(s.erro, true)].concat((s.avisos || []).map(function (t) { return aviso(t); }), h("ul", {"class": "pk-linhas pk-ficha"}, L.map(desenharLinha), linhaFotos())));
    por(pe, [nota && h("p", {"class": "pk-nota"}, nota), h("div", {"class": "pk-pe-b"},
      C.ia && h("button", {type: "button", "class": "gc-btn gc-btn--contorno pk-falar--mais", "aria-label": "Falar para a IA o que mudar", title: "Falar o que mudar", onclick: pedirMudanca}, onda(5), h("span", {}, "Falar")),
      botao(prep ? "Preparando as fotos" : falta.length === 1 ? "Falta: " + falta[0].nome : falta.length ? "Faltam " + falta.length + " campos" : os ? "Criar OS" : pcm ? "Enviar ao PCM" : "Enviar à " + C.setores[s.setor].nome, "", "primario", function () {
        if (falta.length) { foco = falta[0].chave || falta[0].nome; return falta[0].abrir(); }
        (os ? criarOs : criarSolic)();
      }, {disabled: !!prep}))]);
    pe.hidden = false;
    window.scrollTo(0, rolagem);
  }
  function pedirMudanca() {
    var s = P(), f = dizerOuEscrever(s.mudanca || "", E.parte === "os" ? "Ex.: troca o responsável, inclui o inversor 2.3." : "Ex.: é no inversor 2.3, e inclui a foto da placa.", function (x) { s.mudanca = x; guardar(); },
      "Mudar com IA", function () { fecharFolha(); preencher(s.mudanca, true); });
    abrirFolha("O que mudar", f.campo, f.acoes);
  }

  // ── as fotos: reduzidas aqui, porque a do celular tem 4 a 8 MB e o OS Creator aceita 4 MB por OS ──
  function reduzir(arquivo, lado, qualidade) {
    return new Promise(function (ok, erro) {
      var url = URL.createObjectURL(arquivo), img = new Image();
      img.onload = function () {
        var k = Math.min(1, lado / Math.max(img.naturalWidth, img.naturalHeight)), c = document.createElement("canvas");
        c.width = Math.round(img.naturalWidth * k); c.height = Math.round(img.naturalHeight * k);
        c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
        URL.revokeObjectURL(url);
        c.toBlob(function (b) { if (b) ok(b); else erro(new Error("Não consegui preparar a foto.")); }, "image/jpeg", qualidade);
      };
      img.onerror = function () { URL.revokeObjectURL(url); erro(new Error("Não consegui ler a foto " + arquivo.name + ".")); };
      img.src = url;
    });
  }
  function porFotos(parte, arquivos) {
    var s = E[parte], lista = fotos[parte], cabem = Math.max(0, C.limites.arquivos - lista.length - preparando[parte]), vao = [].slice.call(arquivos, 0, cabem);
    s.avisos = arquivos.length > cabem ? ["São até " + C.limites.arquivos + " fotos por vez."] : [];
    preparando[parte] += vao.length;
    var todas = Promise.all(vao.map(function (a) { return reduzir(a, 1600, 0.8).catch(function (e) { s.avisos.push(e.message); }); }));
    pintar();
    todas.then(function (bs) {
      bs.forEach(function (b) { if (b && lista === fotos[parte]) lista.push({blob: b, url: URL.createObjectURL(b)}); });
      preparando[parte] -= vao.length; repintar(parte);
    });
  }
  /* as fotos dentro do limite do pedido: passou, uma segunda redução em todas */
  function caber(lista, limite) {
    function soma(l) { return l.reduce(function (t, b) { return t + b.size; }, 0); }
    var bs = lista.map(function (x) { return x.blob; });
    if (soma(bs) <= limite) return Promise.resolve(bs);
    return Promise.all(bs.map(function (b) { return reduzir(b, 1100, 0.65); })).then(function (menores) {
      if (soma(menores) > limite) throw new Error("As fotos passam do limite de um envio. Tire uma delas.");
      return menores;
    });
  }
  function nomeFoto(i) { return "foto_" + agora().replace(/[-:T]/g, "") + "_" + (i + 1) + ".jpg"; }
  function b64(blob) {
    return new Promise(function (ok, erro) { var l = new FileReader(); l.onload = function () { ok(String(l.result).split(",")[1]); }; l.onerror = erro; l.readAsDataURL(blob); });
  }
  function comArquivos(dados, campo, blobs) {
    if (!blobs.length) return json(dados);
    var fd = new FormData(); fd.append("payload", JSON.stringify(dados));
    blobs.forEach(function (b, i) { fd.append(campo, b, nomeFoto(i)); });
    return {method: "POST", body: fd};
  }

  // ── criar ──────────────────────────────────────────────────────────────────
  /* `saindo` fica no rascunho enquanto o envio corre: a queda da conexão, o erro do servidor e a página que saiu do ar no meio
     não dizem se a OS saiu, e a tela manda conferir antes de repetir */
  function enviar(preparar, rotulo) {
    var s = P(), parte = E.parte;
    s.erro = ""; s.incerto = false; ocupado = {texto: rotulo}; pintar();
    preparar().then(function (x) { s.saindo = true; guardar(); return pedir(x.url, x.op, true); }).then(function (r) {
      s.saindo = false;
      // `pendentes`: as tarefas nasceram no Fracttal e a OS não foi numerada. Não é "nada criado": repetir duplicaria tudo
      if (!r.ok && !r.pendentes) { s.erro = [r.mensagem || r.erro || "Nada foi criado."].concat(r.detalhes || []).join("\n"); return; }
      var msg = [r.mensagem].concat(r.avisos || []).filter(Boolean).join("\n"), mais = (r.detalhes || []).filter(function (d) { return msg.indexOf(d) < 0; });
      s.resultado = {mensagem: [msg].concat(mais).join("\n"), alerta: !!(r.falhas || r.pendentes || r.anexos_falhas || r.alerta || (r.detalhes || []).length), folios: (r.folios || []).filter(Boolean).map(String), numeros: (r.numeros || []).filter(Boolean).map(String)};
      s.passo = "pronto";
      if (s.resultado.folios.length) lembrarCriadas(s, s.resultado.folios, parte === "solic" || agrupa());
      if (parte === "os" && r.comentario) comentarNaPlataforma(r.comentario, s.f.usina);
      E.hist.velho = true;
    }).catch(function (e) {
      if (s.saindo && (e.semRede || e.status === 401 || e.status >= 500)) s.incerto = s.setor || "os";
      s.saindo = false;
      if (!e.tratado && !(s.incerto && e.semRede)) s.erro = e.message;
    }).then(function () { guardar(); if (!ocupado) return; ocupado = null; pintar(); });
  }
  function criarSolic() {
    var s = E.solic, f = s.f;
    enviar(function () {
      return Promise.all([caber(fotos.solic, (C.limites.solic_mb - 1) * MB), s.setor === "pcm" ? lerSubs() : null]).then(function (x) {
        if (s.setor === "pcm") return {url: "solic/criar", op: comArquivos({
          ativos: f.ativos.map(function (a) { return a.code; }), descricao: f.titulo, observacao: f.descricao, classif1: f.classif1.id, classif1_txt: f.classif1.txt,
          grupo: null, grupo_txt: "", classif2: null, classif2_txt: "", data: "", data_sugerida: (f.data || agora(6, 8)).replace("T", " "), tecnico: "", tema: f.tema,
          urgente: f.urgente, subtarefas: x[1], os_pai: f.os_pai}, "anexos", x[0])};
        var dados = {ativos: f.ativos.map(function (a) { return String(a.id); }), descricao: f.titulo, problema: f.descricao, responsavel: {id_personnel: f.responsavel.id_personnel},
                     evento: f.evento, urgente: f.urgente, agrupar: f.ativos.length > 1};
        if (s.ia) dados.origem = "ia";
        return {url: "solicitacao/" + s.setor + "/criar", op: comArquivos(dados, "anexos", x[0])};
      });
    }, "Enviando ao Fracttal");
  }
  function criarOs() {
    var f = E.os.f, a = atividade(), junta = agrupa();
    enviar(function () {
      if (a.chave === "zero") return caber(fotos.os, 3.6 * MB).then(function (bs) {
        return {url: "tradicional/criar", op: comArquivos({ativos: f.ativos.map(function (x) { return x.id; }), desc: f.titulo, obs: f.observacao,
          tipo: {id_main: f.tipo.id, desc_main: f.tipo.txt, id_priorities: f.tipo.crit, id_c1: null, desc_c1: "", id_c2: null, desc_c2: ""}, etiquetas: [], subs: C.subs_zero,
          event: f.evento || agora(), prog: null, duracao: null, responsavel: f.responsavel, os_pai: null, agrupar: junta, finalizar: null}, "imagens:" + f.ativos[0].code, bs)};
      });
      return Promise.all([lerAlvos(), caber(fotos.os, 2.7 * MB).then(function (bs) { return Promise.all(bs.map(b64)); })]).then(function (x) {
        var por_ = {}; x[0].ativos.forEach(function (y) { por_[y.id] = y; });
        var fora = f.ativos.filter(function (y) { return !por_[y.id]; });
        if (fora.length) throw new Error(nomes(fora) + (fora.length > 1 ? " não têm" : " não tem") + " o plano desta atividade no Fracttal. Escolha outro ativo.");
        return {url: "performance/criar", op: json({frase: a.frase, base: x[0].base || a.nome, modo: a.modo, evento: f.evento || agora(), programada: agora(10 / 1440),
          itens: f.ativos.map(function (y, i) {
            var al = por_[y.id];
            return {asset: {id: al.id, code: al.code, label: al.label || al.curto, tipo: al.tipo, usina: f.usina, cliente: x[0].cliente || ""}, plano_id_task: al.plano_id_task, plano_id_item: al.plano_id_item,
                    linkar: al.linkar, note: f.observacao, os_pai: "", imagens: i ? [] : x[1].map(function (b, k) { return {nome: nomeFoto(k), b64: b}; }), qtd_ticket: a.ocorrencia ? f.qtds[y.id] || null : null};
          }), gerar_ticket: a.ocorrencia && f.ocorrencia, agrupar: junta, os_pai_os: "", obs_os: junta ? f.observacao : "",
          responsavel: {id_personnel: f.responsavel.id_personnel, name: f.responsavel.name}})};
      });
    }, "Criando no Fracttal");
  }
  /* o comentário automático da OS criada na conversa da usina da Performance, como no perf.js (03/11/2026). Endereço completo:
     é da plataforma, na mesma origem, e não leva o prefixo do Nexus. Sem ela, a OS segue criada, só sem o comentário */
  function comentarNaPlataforma(c, usina) {
    if (!c || !Array.isArray(c.criadas) || !c.criadas.length) return;
    try {
      fetch(new URL("/api/state/comment/os", location.href).toString(), {method: "POST", credentials: "same-origin", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({chave: "", usina: usina || "", tipo: c.tipo || "", criadas: c.criadas, quem: C.quem || ""})}).catch(function () { /* sem a plataforma aqui */ });
    } catch (e) { /* idem */ }
  }
  /* o número da OS só conta como visto com o celular na tela: chegando com a pessoa em outro app, ele espera por ela */
  function foiVisto() { if (dentro && !document.hidden && C && E.parte !== "hist" && P().passo === "pronto" && !P().visto) { P().visto = true; guardar(); } }
  document.addEventListener("visibilitychange", foiVisto);
  function telaPronto() {
    var r = P().resultado, usina = P().f.usina, os = E.parte === "os", ns = r.numeros || [];
    foiVisto();
    // o número grande: é ele que a pessoa passa adiante. A OS diz "OS 23000"; a solicitação ao PCM, "Nº 5000"
    var numero = r.folios.length ? "OS " + r.folios.join(", ") : ns.length ? "Nº " + ns.join(", ") : "";
    por(corpo, [h("div", {"class": "pk-pronto"},
      h("p", {"class": "pk-pronto-e" + (r.alerta ? " pk-pronto-e--alerta" : "")}, ico(r.alerta ? "warning-circle" : "check-circle"), r.alerta ? "Confira" : "Pronto"),
      numero && h("p", {"class": "pk-pronto-n gc-num" + (r.folios.length + ns.length > 2 ? " pk-pronto-n--varios" : "")}, numero), h("p", {"class": "pk-recado"}, r.mensagem)),
    h("div", {"class": "pk-fim"},
      r.folios.length > 0 && botao(r.folios.length > 1 ? "Ver no Histórico" : "Ver a OS " + r.folios[0], "", "primario", function () {
        if (r.folios.length < 2) return abrirCard(function (n) { return window.NexusOsCard.abrirFolio(r.folios[0], n); });
        limpar(); verNoHistorico("os", usina);
      }),
      !r.folios.length && ns.length > 0 && botao("Ver no Histórico", "", "primario", function () { limpar(); verNoHistorico("solic", usina); }),
      botao(os ? "Criar outra OS" : "Nova solicitação", "", r.folios.length || ns.length ? "contorno" : "primario", function () {
        limpar(); pintar();
        if (history.state && history.state.pk) history.back();      // o passo da ficha sai junto: com ele ali, o primeiro voltar não fazia nada
      }))]);
    fala.textContent = r.mensagem;
  }

  // ── o Histórico ────────────────────────────────────────────────────────────
  var VISOES = [["criadas", "Criadas por mim"], ["atribuidas", "Para mim"], ["todas", "Todas"]], nPedido = 0, tBusca = null;
  function abrirCard(abrir, mudou) {
    var alterada = false;
    marcarVolta();
    abrir({aoFechar: function (m) {
      NP.surda();
      if ((m || alterada) && mudou) mudou();
      if (E.parte === "hist" && history.state && history.state.pk) history.back();        // fechado no X: o passo era do card
    }});
    // fechado pelo voltar do celular, o card não diz se a OS mudou: aqui se ouve o mesmo aviso que ele ouve
    var c = document.querySelector(".nexus-card-os");
    if (c) c.addEventListener("load", function () { try { c.contentDocument.addEventListener("os:alterada", function () { alterada = true; }); } catch (e) { /* fechou antes de abrir */ } });
  }
  /* a solicitação, na folha: o que foi pedido, no que deu e, se virou OS, o card dela */
  function fichaDaSolicitacao(s) {
    var fotos_ = h("div", {"class": "pk-fotos"});
    foco = "";
    function campo(nome, valor) { return valor && h("li", {}, h("span", {"class": "pk-linha"}, h("span", {}, h("small", {}, nome), h("span", {}, valor)))); }
    abrirFolha("Solicitação " + s.id, [h("ul", {"class": "pk-linhas pk-ficha"}, [campo("Situação", s.situacao), campo("No Fracttal", s.status), campo("Usina", s.usina), campo("Ativo", s.ativo),
      campo("O que fazer", s.descricao), campo("Detalhes", s.detalhes), campo("Tema", s.tema), campo("Data sugerida", s.data_sugerida), campo("Pedida em", s.data)]), fotos_],
      s.folio && botao("Abrir a OS " + s.folio, "", "primario", function () { fecharFolha(); abrirCard(function (o) { window.NexusOsCard.abrirFolio(s.folio, o); }); }));
    function verFotos() { por(fotos_, []); pedir("solic/" + encodeURIComponent(s.id) + "/anexos").then(function (d) {
      por(fotos_, (d.anexos || []).filter(function (a) { return a.imagem && a.url; }).map(function (a, i) {
        return h("a", {href: a.url, target: "_blank", rel: "noopener", "aria-label": "Abrir a foto " + (i + 1)}, h("img", {src: a.url, alt: "Foto " + (i + 1), loading: "lazy"}));
      }));
    }).catch(function (e) {
      if (!e.tratado) por(fotos_, [h("p", {"class": "pk-nota"}, "As fotos não carregaram."), botao("Tentar de novo", "", "contorno", verFotos)]);
    }); }
    verFotos();
  }
  function telaHist() {
    var H = E.hist, solic = H.tipo === "solic", lista = h("div", {"class": "pk-lista"});
    clearTimeout(tBusca);                      // a busca digitada já vai nesta leitura; a que esperava sairia para a lista de antes, e esta ficaria em "Buscando"
    var campo = h("input", {type: "search", "class": "gc-campo", placeholder: "Número, ativo ou usina", "aria-label": solic ? "Buscar solicitação" : "Buscar OS", autocomplete: "off", enterkeyhint: "search", value: H.busca, oninput: function () {
      H.busca = campo.value; clearTimeout(tBusca); tBusca = setTimeout(function () { carregar(1); }, 700);
    }});
    por(corpo, [
      escolha("O que ver", [["solic", "Solicitações"], ["os", "OS"]], H.tipo, function (v) { H.tipo = foco = v; pintar(); }),
      !solic && escolha("Quais OS", VISOES, H.visao, function (v) { H.visao = foco = v; pintar(); }, true),
      h("div", {"class": "pk-busca"}, campo, h("button", {type: "button", "class": "pk-ico", "aria-label": "Atualizar a lista", title: "Atualizar", onclick: function () { carregar(1, "atualizar"); }}, ico("arrows-clockwise"))),
      H.foco ? h("p", {"class": "np-lido"}, h("span", {}, "Só " + H.foco.curta), h("button", {type: "button", onclick: function () { NP.trocar({a: "os", u: "", aba: "hist"}); }}, "Ver todas"))
        : NP.R.u && h("p", {"class": "np-lido"}, "De todas as usinas: " + ((NP.usinas.de(NP.R.u) || {}).nome || "a usina escolhida") + semFracttal() + "."), lista]);
    function dia(d) { return d.slice(6, 10) === agora().slice(0, 4) ? d.slice(0, 5) : d.slice(0, 10); }       // o ano só quando não é este
    function linhaSolic(s) {
      return h("li", {}, h("button", {type: "button", "class": "pk-linha pk-os", onclick: function () { fichaDaSolicitacao(s); }},
        h("span", {"class": "pk-os-1"}, h("strong", {"class": "gc-num"}, "Nº " + s.id), h("span", {"class": "gc-status gc-status--" + s.tom}, s.situacao), h("time", {}, dia(s.data))),
        h("span", {"class": "pk-os-2"}, s.ativo && h("b", {}, s.ativo), " ", s.usina), h("span", {"class": "pk-os-3"}, s.descricao)));
    }
    function linhaOs(o) {
      return h("li", {}, h("button", {type: "button", "class": "pk-linha pk-os", onclick: function () {
        abrirCard(function (n) { window.NexusOsCard.abrir(o.id, Object.assign({status: o.status, folio: o.folio}, n)); }, function () { carregar(H.pagina, "mudou"); });
      }}, h("span", {"class": "pk-os-1"}, h("strong", {"class": "gc-num"}, "OS " + o.folio), h("span", {"class": "gc-status gc-status--" + o.tom}, o.status), h("time", {}, dia(o.data))),
        h("span", {"class": "pk-os-2"}, o.ativo && h("b", {}, o.ativo === "Vários" ? "Vários ativos" : o.ativo), " ", o.usina), h("span", {"class": "pk-os-3"}, o.descricao)));
    }
    function contar(n) { return solic ? plural(n, "solicitação", "solicitações") : n + " OS"; }
    /* em páginas, o padrão das listas do Nexus (paginas-lista.js); aqui a página vem do servidor */
    function pes(p, d) {
      function bt(rotulo, alvo, icone) {
        return h("button", {type: "button", "class": icone ? "pl-seta" : "pl-n", "aria-label": rotulo, "aria-current": !icone && alvo === p ? "page" : null,
          disabled: alvo < 1 || alvo > d.paginas, onclick: function () { carregar(alvo); }}, icone ? ico(icone) : String(alvo));
      }
      return h("nav", {"class": "pl-pe", "aria-label": "Páginas"},
        d.paginas > 1 && h("div", {"class": "pl-nums"}, [bt("Página anterior", p - 1, "caret-left")].concat(window.PaginasLista.casas(p, d.paginas, 5).map(function (c) {
          return c ? bt("Página " + c, c) : h("span", {"class": "pl-r", "aria-hidden": "true"}, "…");
        }), bt("Próxima página", p + 1, "caret-right"))),
        h("span", {"class": "pl-conta"}, d.paginas > 1 ? d.por_pagina + " por página" : contar(d.total)));
    }
    function carregar(pagina, extra) {
      var n = ++nPedido, par = Object.assign({busca: H.busca.trim(), pagina: pagina}, H.foco && {usina: H.foco.curta, cliente: H.foco.cliente}), tem = !!lista.querySelector(".pl-pe"), troca = tem && pagina !== H.pagina;
      function deNovo() { return botao("Tentar de novo", "", "contorno", function () { carregar(pagina, "atualizar"); }); }
      if (!solic) par.visao = H.visao;
      if (extra) par[solic ? "atualizar" : extra] = 1;
      H.pagina = pagina; H.qual = qual();
      if (tem && extra !== "atualizar") lista.setAttribute("aria-busy", "true"); else por(lista, [espera(solic ? "Buscando as solicitações" : "Buscando as OS")]);     // a lista de antes fica até a nova chegar
      pedir((solic ? "pocket/solicitacoes?" : "pocket/historico?") + q(par)).then(function (d) {
        if (n !== nPedido) return;
        if (pagina > d.paginas && d.paginas) return carregar(d.paginas);        // a lista encolheu
        var so = H.busca.trim().replace(/^os\s*/i, ""), direta = !solic && /^\d{4,7}$/.test(so) && !d.linhas.some(function (o) { return o.folio === so; });
        por(lista, [
          aviso(d.erro), d.erro && !d.linhas.length && deNovo(),
          direta && botao("Abrir a OS " + so, "arrow-square-out", "contorno", function () { abrirCard(function (o) { window.NexusOsCard.abrirFolio(so, o); }); }),
          d.linhas.length ? h("ul", {"class": "pk-linhas pk-hist"}, d.linhas.map(solic ? linhaSolic : linhaOs)) : !d.erro && h("p", {"class": "pk-recado"}, (solic ? "Nenhuma solicitação sua ao PCM" : "Nenhuma OS nos últimos " + d.dias + " dias") + (H.foco ? " em " + H.foco.curta : "") + (H.busca.trim() ? " com essa busca." : ".")),
          d.linhas.length > 0 && pes(pagina, d)]);
        NP.devolver();
        fala.textContent = d.erro || contar(d.total) + (d.paginas > 1 ? ", página " + pagina + " de " + d.paginas : "");
        if (troca) { var b = lista.querySelector('.pl-n[aria-current="page"]'); if (b) b.focus({preventScroll: true}); lista.scrollIntoView({block: "start"}); }
      }).catch(function (e) {
        if (n === nPedido && !e.tratado) por(lista, [aviso(e.message, true), deNovo()]);
      }).then(function () { if (n === nPedido) lista.removeAttribute("aria-busy"); });
    }
    /* a mesma lista de antes (a pessoa foi a outra tela e voltou) abre na página em que estava; a outra, e a que ganhou uma OS nova, na primeira */
    function qual() { return JSON.stringify([H.tipo, H.visao, H.busca.trim(), H.foco && H.foco.usina]); }
    var velho = H.velho; H.velho = false;
    carregar(!velho && H.qual === qual() ? H.pagina : 1, velho ? "mudou" : "");
  }

  // ── a área do Nexus Pocket ─────────────────────────────────────────────────
  /* a usina em foco pelo nome dela na lista do OS Creator, que é a chave de tudo aqui */
  function usinaEmFoco() {
    var u = NP.R.u && NP.usinas.de(NP.R.u), achou = u && C.usinas.filter(function (c) { return (u.os || []).indexOf(c.usina) >= 0; })[0];
    return achou ? achou.usina : "";
  }
  /* a usina em foco filtra o Histórico, e entra na ficha enquanto a pessoa não pôs outra */
  function aplicarFoco() {
    var nome = usinaEmFoco();
    E.hist.foco = nome ? usinaDe(nome) : null;
    [E.solic, E.os].forEach(function (s) {
      if (s.passo !== "dizer" || s.f.ativos.length || (s.f.usina && s.f.usina !== s.doFoco)) return;
      s.f.usina = s.doFoco = nome;
    });
  }
  /* o ativo do Fracttal deste equipamento, com a regra da Sala de controle: pelo código que a Performance já sabe (o do catálogo termina com
     ele); sem código, pelo nome ou pelo número do fim ("Inversor 2.18"). O tracker só pelo código: o número dele se repete entre os skids.
     Vale quando é um só: com dois, quem escolhe é a pessoa */
  function ativoDoPedido(lista, o) {
    var alvo = norm(o.ativo), fim = numero(alvo), cs = (o.codes || []).map(cod).filter(Boolean), i, l;
    function numero(t) { return (t.match(/(\d+(?:\.\d+)?)\s*$/) || [])[1]; }
    function so(l) { return l.length === 1 ? l[0] : null; }
    for (i = 0; i < cs.length; i++) {
      l = lista.filter(function (a) { return cod(a.code).slice(-cs[i].length) === cs[i]; });
      if (l.length) return so(l) || so(l.filter(function (a) { return cod(a.code) === cs[i]; }));
    }
    if (cs.length && o.atividade === "tracker") return null;
    l = lista.filter(function (a) { return norm(a.curto) === alvo; });
    if (l.length) return so(l);
    if (o.atividade === "etm") return so(lista);
    return fim ? so(lista.filter(function (a) { return !conjunto(a) && numero(norm(a.curto)) === fim; })) : null;
  }
  /* a OS que nasce de outra área. Do tempo real, a ficha já vem com a usina, a atividade, o ativo e a observação; de uma ronda, só com a usina.
     `s.pronta`: o que veio preenchido, para saber depois se a pessoa mexeu */
  function fichaPronta(o) {
    var s, f;
    fotos.os.forEach(function (x) { URL.revokeObjectURL(x.url); });
    fotos.os = []; E.parte = "os"; s = E.os = novoOs(); f = s.f;
    if (!o.ativo) { aplicarFoco(); return; }
    s.passo = "ficha"; s.pronta = {obs: o.obs || "", ativos: "", ativo: o.ativo, id: null, evento: o.evento || ""};
    f.usina = usinaEmFoco(); f.atividade = o.atividade; f.observacao = o.obs || ""; f.evento = o.evento || "";
    if (!f.usina) { s.avisos = ["Esta usina" + semFracttal() + ". Escolha a usina."]; return; }
    lerAlvos().then(function (d) {
      if (E.os !== s || f.ativos.length) return;
      var a = ativoDoPedido(d.ativos, o);
      if (a) { f.ativos = [a]; s.pronta.id = a.id; s.pronta.ativos = nomes(f.ativos); } else s.avisos = [d.erro || "O ativo " + o.ativo + " não foi encontrado nesta usina. Escolha na lista."];
      contarStrings(); repintar("os");
    }).catch(function () { /* a linha Ativos fica em amarelo, e a pessoa escolhe */ });
  }
  /* a OS que a pessoa começou: o que ela disse, escreveu ou escolheu. A ficha que veio pronta e ninguém mexeu não conta */
  function pelaMetade(s) {
    var f = s.f, p = s.pronta || {obs: "", ativos: "", evento: ""};
    return s.passo !== "pronto" && !!(s.texto.trim() || f.titulo || f.responsavel || fotos.os.length || f.observacao !== p.obs || nomes(f.ativos) !== p.ativos || f.evento !== p.evento || !f.ocorrencia || Object.keys(f.qtds).length);
  }
  /* há uma OS pela metade e a pessoa pediu outra: quem decide é ela */
  function qualDelas(o, direto) {
    var s = E.os, f = s.f, foco_ = usinaDe(usinaEmFoco()), que = f.ativos.length ? nomes(f.ativos) : f.titulo || s.texto.trim();
    abrirFolha("Criar OS", h("p", {"class": "pk-recado"}, "Há uma OS pela metade" + (f.usina ? " em " + (usinaDe(f.usina) || {curta: f.usina}).curta : "") + (que ? ": " + (que.length > 90 ? que.slice(0, 88) + "…" : que) : "") + ". Começar outra apaga a ficha e as fotos dela."),
      [botao(o.ativo ? "Começar a " + (o.atividade === "etm" ? "da estação" : "do " + o.ativo) : "Começar outra" + (foco_ ? " em " + foco_.curta : ""), "", "primario", function () { fecharFolha(); fichaPronta(o); if (E.os.passo === "ficha") marcarVolta(direto); pintar(); }),
        botao("Continuar a que estava", "", "fantasma", function () {
          var u = ((NP.lido("usinas") || {}).usinas || []).filter(function (x) { return (x.os || []).indexOf(f.usina) >= 0; })[0];
          fecharFolha(); E.parte = "os";
          // quem reabre a ficha é o `chegar`: a troca do endereço também dispara o voltar da ficha
          retomar = !(f.titulo || f.responsavel || f.ativos.length || f.observacao || fotos.os.length) ? "" : direto ? "direto" : "aqui";
          if (u && String(u.id) !== String(NP.R.u || "")) NP.trocar({a: "os", u: u.id, aba: "os"}); else chegar(NP.R);      // a usina em foco volta a ser a dela
        })]);
  }
  /* `deFora`: veio de outra área, ou a página abriu aqui; trocar de aba dentro do OS Creator não pergunta nada */
  function chegar(r, deFora) {
    var o = NP.osPedida, nome, outra, sai, pergunta, direto;
    NP.osPedida = null;
    if (o && String(o.u || "") !== String(r.u || "")) o = null;       // o pedido ficou de outra usina: a pessoa saiu antes de a área abrir
    if (r.aba && E[r.aba]) E.parte = r.aba;
    direto = !!o || retomar === "direto";
    if (retomar) { retomar = ""; P().passo = "ficha"; }
    if (deFora && E.parte !== "hist" && P().passo === "pronto" && P().visto) limpar();       // o número já foi visto, e está no Histórico
    // a OS ainda está saindo, ou saiu com a pessoa em outra tela: antes de qualquer outra, o número dela
    sai = E.os.saindo || (E.os.passo === "pronto" && !E.os.visto);
    if (sai && (o || E.parte === "os")) { E.parte = "os"; o = null; }
    aplicarFoco();
    nome = usinaEmFoco(); outra = !sai && deFora && E.parte === "os" && !!nome && !!E.os.f.usina && E.os.f.usina !== nome;
    pergunta = (o || outra) && pelaMetade(E.os);
    if (pergunta) qualDelas(o || {u: r.u}, direto);                   // com ela aberta, o passo do histórico é o da resposta
    else {
      if (o || outra) fichaPronta(o || {u: r.u});
      if (E.parte !== "hist" && P().passo === "ficha") marcarVolta(direto);
      else if ((E.parte === "hist" || P().passo === "dizer") && history.state && history.state.pk) history.back();        // era de uma ficha que já saiu: o primeiro voltar não fazia nada
    }
    pintar();
  }
  var lendo = false, retomar = "";
  function comecar() {
    if (lendo) return;
    lendo = true;
    por(corpo, [espera("Carregando")]);
    Promise.all([window.nexusPedir(nexusRota("/os/api/") + "pocket/inicio", {redirect: "manual"}), NP.R.u ? NP.usinas.ler().catch(function () { /* sem a lista, a usina se escolhe na ficha */ }) : null]).then(function (x) {
      C = x[0]; desvio = Date.parse(C.agora + ":00Z") - Date.now();
      restaurar();
      if (dentro) chegar(NP.R, true);
    }).catch(function (e) {
      // a sessão do Nexus acabou: o pop-up abre por cima, como nas outras opções, e a tela segue sozinha depois dele
      if (!e.login && (e.status === 0 || e.status === 401)) return entrar("nexus").then(function (entrou) { if (!entrou) telaLogin(); return entrou; });
      if (e.login) { qualLogin = "os"; return telaLogin(); }
      por(corpo, [aviso(e.status ? e.message : "Sem internet agora.", true), botao("Tentar de novo", "", "contorno", comecar)]);
    }).then(function (entrou) { lendo = false; if (entrou) comecar(); });
  }
  NP.area("os", {
    cartao: function (u) { return {v: null, d: u ? "Criar OS nesta usina" : "Solicitar, criar e consultar"}; },
    entrar: function (r) { var deFora = !dentro; dentro = true; if (C) chegar(r, deFora); else comecar(); },
    sair: function () { dentro = false; passoVisto = ""; NP.osPedida = null; if (escuta) escuta.cortar(); fecharFolha(); }      // o pedido que não chegou a abrir não fica para a próxima vez
  });
  /* o botão "Criar OS do Inversor 1.3" das outras áreas. `o`: {u, ativo, atividade, obs, evento: "AAAA-MM-DDTHH:MM", codes: [o código do ativo no
     Fracttal]}; só com `u`, uma OS em branco nesta usina */
  NP.criarOs = function (o) { NP.osPedida = o; NP.vai({a: "os", u: o.u, aba: "os"}); };
})();
