/* os_creator/os_web/static/carga.js — a barra de carga de 0 a 100% (Levi, 23/12/2026: "para todo tipo de carregamento que for
   demorar, tem que ter uma barra ali contando de 0 a 100%"). Nasceu como um círculo (27/09/2026: "no período de carregamento
   poderia ter um círculo de carregar mostrando o progresso do carregamento"), que girava sem número onde não havia o que contar.

   DE ONDE VEM O NÚMERO. No Histórico que lê o Fracttal, é a conta de verdade: os pedidos que já terminaram (até 95%; o resto é
   montar a tabela). Nos outros carregamentos o servidor não diz quanto falta, e a barra segue o TEMPO que aquela mesma tela
   levou das últimas vezes neste navegador (`osCargaTempos`; na 1ª vez, 3 s): chega a 90% nesse tempo e, se demorar mais, anda
   cada vez mais devagar até 98%. Os 100% só aparecem quando a resposta chega, e a barra nunca volta para trás.

   A busca do Histórico é do SERVIDOR (ele pagina o Fracttal): a página velha fica na tela até a nova chegar. Quem manda a
   busca gera um token, o põe na URL (`p=`) e chama `OsCarga.mostrar(token)`; a barra pergunta a
   /os/historico/progresso quantos pedidos ao Fracttal já terminaram (as páginas da listagem e os lotes do meta) e enche
   com isso.

   Aparece só depois de 250 ms: a busca que vem da memória (a visão já vista) é instantânea, e uma barra piscando nela
   seria ruído. Links com `data-carga` (a aba Históricos de OS) ganham o token e a barra sozinhos.

   Desde 27/09 vale para TUDO o que demora (Levi: "inserir a visão de loading que temos no histórico de OS para tudo o
   que precisa gastar tempo carregando"):
   - toda página do OS Creator aberta por link ou formulário (o clique que outra tela interceptou, como o card da OS,
     não conta: a decisão espera o fim do clique);
   - as buscas e gravações que a pessoa dispara, por `OsCarga.buscar(url, opções, texto)` no lugar do `fetch`.
   O que a tela busca sozinha, em segundo plano (contagens, miniaturas, recentes), fica de fora de propósito.
   Este arquivo carrega SEM `defer` no base.html: as telas o usam já na carga (o catálogo dos Ativos).

   Sem fim, nunca (13/10/2026, Levi: "As vezes o OS Creator Web fica em um loop infinito, isso é por causa do
   fractal?"): a carga esperava a resposta sem prazo, e no caso do print o Nexus do servidor ficou 3 min sem responder
   nem o /saude, com as 16 threads presas (o casca/presos.py do Nexus diz em quê). Aos ESPERA_S a caixa conta a
   espera; aos LIMITE_S (o prazo de uma chamada ao Fracttal) diz que está demorando e dá a saída: "Tentar de novo" só
   onde repetir é seguro (abrir uma página por link; formulário e gravação nunca, para não criar duas OS) e "Fechar" (o
   pedido segue; se a resposta chegar, a página segue normal). No Histórico, que tem progresso, o prazo conta do último
   pedido ao Fracttal que terminou: busca grande andando não está demorando. */
(function () {
  'use strict';
  if (window.OsCarga) return;
  const TEMPOS = 'osCargaTempos', IDA = 'osCargaIda', PRIMEIRA_MS = 3000, SAIDA_MS = 180;
  const TEXTO_HIST = 'Buscando as OS no Fracttal…';
  const ESPERA_S = 15, LIMITE_S = 45;
  let el = null, relogio = null, atraso = null, pendentes = 0, espera = null, feitoVisto = -1, perguntando = false;
  let barraViva = null, saindo = null;

  // ── a barra ────────────────────────────────────────────────────────────────────────────────────────────────────────
  // de que carregamento se trata: o método e o caminho, com os números trocados por # (a OS 23129 e a 23130 são a mesma tela)
  function chave(url, metodo) {
    try {
      const u = new URL(url, location.href), modo = u.searchParams.get('modo');
      return String(metodo || 'GET').toUpperCase() + ' ' + u.pathname.replace(/\d+/g, '#') + (modo ? ' ' + modo : '');
    } catch (e) { return ''; }
  }
  function tempos() { try { return JSON.parse(localStorage.getItem(TEMPOS)) || {}; } catch (e) { return {}; } }
  function aprender(c, ms) {
    if (!c || !(ms > 0) || ms > 180000) return;
    try {
      const t = tempos(), antes = t[c];
      delete t[c];                                                   // vai para o fim: quem sai do limite é o mais antigo
      t[c] = Math.round(antes ? antes * 0.6 + ms * 0.4 : ms);
      const nomes = Object.keys(t);
      if (nomes.length > 80) delete t[nomes[0]];
      localStorage.setItem(TEMPOS, JSON.stringify(t));
    } catch (e) { /* sem a memória do navegador: a barra usa os 3 s */ }
  }
  // a barra dentro de `casa`; `de` = uma barra que já andava noutro lugar (o card da OS: da janela para dentro do card)
  function barra(casa, c, de) {
    const sabido = tempos()[c], b = de ? {desde: de.desde, esperado: de.esperado, visto: de.visto, real: de.real}
      : {desde: Date.now(), esperado: sabido || PRIMEIRA_MS, visto: 0, real: null};
    let pintado = -1, passo = null;
    casa.innerHTML = '<div class="carga-linha"><span class="carga-txt"></span><span class="carga-pct" aria-hidden="true"></span></div>'
      + '<div class="carga-trilho" role="progressbar" aria-label="Carregando" aria-valuemin="0" aria-valuemax="100"><div class="carga-cheio"></div></div>'
      + '<div class="carga-sub"></div>';
    const txt = casa.querySelector('.carga-txt'), pct = casa.querySelector('.carga-pct'), trilho = casa.querySelector('.carga-trilho'),
      cheio = casa.querySelector('.carga-cheio'), sub = casa.querySelector('.carga-sub');
    function pinta(p) {
      b.visto = Math.max(b.visto, Math.min(100, p));
      const n = Math.floor(b.visto);
      if (n === pintado) return;
      pintado = n;
      cheio.style.width = n + '%'; pct.textContent = n + '%'; trilho.setAttribute('aria-valuenow', String(n));
    }
    function anda() {
      if (casa.isConnected === false) { b.parar(); return; }          // a tela trocou o pedaço em que a barra estava
      const x = (Date.now() - b.desde) / b.esperado;
      pinta(b.real === null ? (x < 1 ? 90 * x : 90 + 9 * (1 - Math.exp(1 - x))) : b.real);
    }
    b.texto = function (t) { txt.textContent = t; return b; };
    // a conta de verdade: `feito` de `total` pedidos ao Fracttal
    b.conta = function (feito, total) {
      if (!total) return;
      const f = Math.max(0, Math.min(1, feito / total));
      b.real = 95 * f;
      sub.textContent = feito + ' de ' + total + ' pedidos ao Fracttal';
      txt.textContent = f >= 1 ? 'Montando a tabela…' : TEXTO_HIST;
      anda();
    };
    // começou outro carregamento com esta barra à vista: ela segue, e o tempo esperado passa a contar o novo
    b.mais = function (outra) { b.esperado = Math.max(b.esperado, Date.now() - b.desde + (tempos()[outra] || PRIMEIRA_MS)); };
    b.parar = function () { clearInterval(passo); };
    b.fim = function () { b.parar(); pinta(100); };
    b.chegou = function () { aprender(c, Date.now() - b.desde); b.fim(); };
    if (!de && sabido >= 2000) sub.textContent = 'Costuma levar ' + Math.round(sabido / 1000) + ' s';
    pinta(0);
    passo = setInterval(anda, 100);
    return b;
  }
  // a página inteira que troca: a tela de agora anota a saída, e a que chega aprende quanto levou
  function sair(c) { try { sessionStorage.setItem(IDA, JSON.stringify({c: c, t: Date.now(), de: location.pathname})); } catch (e) { /* segue sem aprender */ } }
  (function () {
    try {
      const ida = JSON.parse(sessionStorage.getItem(IDA) || 'null');
      if (!ida) return;
      sessionStorage.removeItem(IDA);
      if (new URL(document.referrer).pathname !== ida.de) return;       // outra aba do OS Creator carregou no meio
      window.addEventListener('load', function () { aprender(ida.c, Date.now() - ida.t); });
    } catch (e) { /* segue sem aprender */ }
  })();

  function token() { return Math.random().toString(36).slice(2, 12) + Date.now().toString(36); }

  function montar() {
    if (el) return el;
    el = document.createElement('div');
    el.className = 'carga'; el.hidden = true;
    el.setAttribute('role', 'status'); el.setAttribute('aria-live', 'polite');
    el.innerHTML = '<div class="carga-caixa"><div class="carga-barra"></div></div>';
    document.body.appendChild(el);
    return el;
  }

  // a espera contada na caixa; `repetir` só onde repetir é seguro (abrir uma página por link)
  function contarEspera(caixa, repetir, fechar) {
    let desde = Date.now(), acoes = null;
    const linha = document.createElement('div');
    linha.className = 'carga-sub carga-espera';
    caixa.appendChild(linha);
    const relogioEspera = setInterval(function () {
      const s = Math.round((Date.now() - desde) / 1000);
      if (s < ESPERA_S) { linha.textContent = ''; return; }
      if (s < LIMITE_S) { linha.textContent = 'Esperando o servidor há ' + s + ' s'; return; }
      linha.textContent = 'Está demorando mais que o normal: esperando o servidor há ' + s
        + ' s. O Fracttal pode estar lento ou o Nexus, ocupado.';
      if (acoes) return;
      acoes = document.createElement('div');
      acoes.className = 'carga-acoes';
      if (repetir) {
        const b = document.createElement('button');
        b.type = 'button'; b.className = 'os-btn mini'; b.textContent = 'Tentar de novo';
        b.addEventListener('click', function () { avancou(); repetir(); });   // a espera conta de novo
        acoes.appendChild(b);
      }
      const f = document.createElement('button');
      f.type = 'button'; f.className = 'os-btn secondary mini'; f.textContent = 'Fechar';
      f.addEventListener('click', fechar);
      acoes.appendChild(f);
      caixa.appendChild(acoes);
    }, 1000);
    function avancou() { desde = Date.now(); linha.textContent = ''; if (acoes) { acoes.remove(); acoes = null; } }
    return {parar: function () { clearInterval(relogioEspera); linha.remove(); if (acoes) acoes.remove(); }, avancou: avancou};
  }

  function esperar(repetir) {
    if (!espera) espera = contarEspera(el.querySelector('.carga-caixa'), repetir, function () { pendentes = 0; esconder(); });
  }

  // a barra da caixa: uma nova, ou a que já anda (o carregamento que emenda no outro não volta ao 0)
  function ligar(c, texto, nova) {
    montar();
    if (saindo) { clearTimeout(saindo); saindo = null; el.classList.remove('saindo'); }
    if (barraViva && nova) { barraViva.parar(); barraViva = null; }
    if (barraViva) barraViva.mais(c); else barraViva = barra(el.querySelector('.carga-barra'), c);
    barraViva.texto(texto);
    if (el.hidden) { clearTimeout(atraso); atraso = setTimeout(function () { el.hidden = false; }, 250); }
  }

  // a página ou a busca que não tem o que contar: a barra pelo tempo das últimas vezes (`c`, a chave dela)
  function girar(texto, repetir, c) {
    montar(); clearInterval(relogio); esperar(repetir);
    ligar(c || texto || 'Carregando…', texto || 'Carregando…');
  }

  // a barra enquanto a promessa não volta; várias ao mesmo tempo somem juntas, quando a última voltar
  function durante(p, texto, c) {
    const desde = Date.now();
    pendentes++;
    girar(texto, undefined, c);
    const fim = function (ok) {
      if (ok) aprender(c || texto || 'Carregando…', Date.now() - desde);
      pendentes = Math.max(0, pendentes - 1); if (!pendentes) esconder();
    };
    Promise.resolve(p).then(function () { fim(true); }, function () { fim(false); });
    return p;
  }

  // A GRAVAÇÃO que fica sem resposta (21/10/2026): o deploy das 09:57 reiniciou o servidor no meio de um "Criar OS", o
  // proxy devolveu a resposta vazia e a tela mostrou "SyntaxError: ... Unexpected end of JSON input"; a OS 16932 tinha
  // sido criada no Fracttal (o ticket, que vem depois, não). Quem lê "erro" cria de novo e duplica. Numa gravação, a
  // resposta vazia, o erro sem JSON (o 502 do proxy, a página de erro) e a rede que caiu viram uma resposta em JSON com o
  // aviso: as telas já mostram o `erro` que vem nela. A leitura e a resposta da rota (o erro dela em JSON, o PDF) passam
  // como vieram.
  const SEM_RESPOSTA = 'O servidor não respondeu (pode ter sido reiniciado agora). A gravação pode ter sido feita: '
    + 'confira no Fracttal antes de tentar de novo.';
  // O POST QUE SÓ LÊ (09/11/2026, o PDF da OS 8159: "...A gravação pode ter sido feita" num pedido que não grava nada):
  // montar o PDF e juntar os anexos num .zip vão por POST, mas não mexem no Fracttal. Sem resposta, o aviso é outro
  const SEM_RESPOSTA_LEITURA = 'O servidor não respondeu a tempo (pode ter sido reiniciado agora): tente de novo em '
    + 'instantes. Nada foi gravado no Fracttal.';
  const SO_LEITURA = [/\/api\/os\/pdf$/, /\/anexos-zip$/];
  function gravacao(opcoes) {
    const m = String((opcoes && opcoes.method) || 'GET').toUpperCase();
    return m !== 'GET' && m !== 'HEAD';
  }
  function soLeitura(url) {
    const caminho = String(url || '').split('?')[0];
    return SO_LEITURA.some(function (rx) { return rx.test(caminho); });
  }
  function semResposta(status, leitura) {
    return new Response(JSON.stringify({ok: false, erro: leitura ? SEM_RESPOSTA_LEITURA : SEM_RESPOSTA, sem_resposta: true}),
                        {status: status >= 400 ? status : 502, headers: {'Content-Type': 'application/json'}});
  }
  async function conferida(pedido, opcoes, url) {
    if (!gravacao(opcoes)) return pedido;
    const leitura = soLeitura(url);
    let r;
    try { r = await pedido; } catch (e) { return semResposta(502, leitura); }          // a rede caiu no meio
    const tipo = (r.headers && r.headers.get('Content-Type')) || '';
    if (tipo.indexOf('json') >= 0) return r;                                   // a resposta da rota
    if (!r.ok) return semResposta(r.status, leitura);                          // o erro do proxy ou do servidor
    if (tipo && tipo.indexOf('text/') !== 0) return r;                         // um arquivo (o PDF da OS)
    const corpo = await r.clone().text().catch(function () { return ''; });
    return corpo.trim() ? r : semResposta(502, leitura);                       // 200 sem corpo: não se sabe se gravou
  }

  function buscar(url, opcoes, texto) { return durante(conferida(fetch(url, opcoes), opcoes, url), texto, chave(url, opcoes && opcoes.method)); }

  function mostrar(t, repetir, destino) {
    const c = destino ? chave(destino) : 'busca ' + location.pathname;
    montar(); clearTimeout(atraso); clearInterval(relogio);
    if (espera) { espera.parar(); espera = null; }
    esperar(repetir); feitoVisto = -1; perguntando = false;
    ligar(c, TEXTO_HIST, true); sair(c);
    // a pergunta de 350 em 350 ms é da tela, não da pessoa: o X-Nexus-Auto a deixa fora da conta de cliques (casca/uso_os.py)
    // só pergunta de novo depois de a anterior voltar (16/11/2026): com o servidor lento as perguntas se empilhavam, ~600
    // por aba em 3 min 39 s, cada uma numa thread do Nexus e numa vaga do teto do OS Creator
    relogio = setInterval(function () {
      if (perguntando) return;
      perguntando = true;
      fetch('/os/historico/progresso?p=' + encodeURIComponent(t), {credentials: 'same-origin', headers: {'Accept': 'application/json', 'X-Nexus-Auto': '1'}})
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (j) {
          if (!j || !barraViva) return;
          if ((j.feito || 0) !== feitoVisto) { feitoVisto = j.feito || 0; if (espera) espera.avancou(); }
          barraViva.conta(j.feito || 0, j.total || 0);
        })
        .catch(function () { /* a página nova já está chegando */ })
        .then(function () { perguntando = false; }, function () { perguntando = false; });
    }, 350);
  }

  // acabou: a barra vai a 100% e a caixa some. Com `casa`, a tela já tem o que mostrar enquanto o resto não vem (a 1ª pintura do
  // card da OS): a caixa sai da frente, e a mesma barra segue dentro dela
  function esconder(casa) {
    clearTimeout(atraso); clearInterval(relogio);
    if (espera) { espera.parar(); espera = null; }
    const b = barraViva;
    barraViva = null;
    if (!el || saindo) return;
    if (b && casa) barra(casa, '', b).texto(casa.getAttribute('data-barra') || 'Carregando…');
    if (!b || casa || el.hidden) { if (b) b.parar(); el.hidden = true; return; }
    b.fim();
    el.classList.add('saindo');                                       // os 100% à vista por um instante, sem segurar o clique
    saindo = setTimeout(sumir, SAIDA_MS);
  }
  function sumir() {
    clearTimeout(saindo); saindo = null;
    if (el) { el.classList.remove('saindo'); el.hidden = true; }
  }

  document.addEventListener('click', function (e) {
    const a = e.target.closest && e.target.closest('a[data-carga]');
    if (!a || e.defaultPrevented || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    const t = token(), u = new URL(a.getAttribute('href'), location.href);
    u.searchParams.set('p', t);
    const destino = u.pathname + u.search;
    mostrar(t, function () { location.href = destino; }, a.getAttribute('href'));
    location.href = destino;
  });

  // é uma PÁGINA do OS Creator que vai abrir nesta aba? (não: outra aba, download, âncora, API, arquivo estático)
  function ehPagina(a) {
    if ((a.target && a.target !== '_self') || a.hasAttribute('download') || a.hasAttribute('data-sem-carga')) return false;
    let u;
    try { u = new URL(a.getAttribute('href'), location.href); } catch (err) { return false; }
    if (u.origin !== location.origin || !/^\/os(\/|$)/.test(u.pathname)) return false;
    if (/^\/os\/(api|static|assets)\//.test(u.pathname)) return false;
    return !(u.pathname === location.pathname && u.search === location.search);    // só a âncora mudou
  }
  // a decisão espera o fim do clique: a tela que abriu um card no lugar (preventDefault) não navega
  document.addEventListener('click', function (e) {
    const a = e.target.closest && e.target.closest('a[href]');
    if (!a || a.hasAttribute('data-carga') || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    if (!ehPagina(a)) return;
    const destino = a.href;
    setTimeout(function () {
      if (e.defaultPrevented) return;
      girar(a.getAttribute('data-carga-texto') || 'Carregando…', function () { location.href = destino; }, chave(destino)); sair(chave(destino));
    }, 0);
  });
  document.addEventListener('submit', function (e) {
    const f = e.target;
    if (!f || f.hasAttribute('data-sem-carga') || (f.target && f.target !== '_self')) return;
    setTimeout(function () {
      if (e.defaultPrevented) return;
      const c = chave(f.getAttribute('action') || location.href, f.getAttribute('method'));
      girar(f.getAttribute('data-carga-texto') || 'Carregando…', undefined, c); sair(c);
    }, 0);
  });
  // voltar pelo botão do navegador traz a página da memória dele — com a barra ainda na tela, se não esconder
  window.addEventListener('pageshow', function () { pendentes = 0; esconder(); sumir(); });

  window.OsCarga = {token: token, mostrar: mostrar, esconder: esconder, girar: girar, durante: durante, buscar: buscar, barra: barra, chave: chave};
})();
