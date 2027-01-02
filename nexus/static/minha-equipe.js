/* Minha equipe (Usinas 360° › Visão do responsável, 30/11/2026; campo/minha_equipe.html). O kanban, a janela da tarefa,
   a fila e o arrastar são os do Quadro (pcm-quadro.js); aqui fica só o que é desta página:

   - os filtros de equipe (Levi, 30/11/2026: "a pessoa pode filtrar por equipe") e de usina (Levi, 01/12/2026: "eu quero
     um filtro para a usina, com a lista no estilo grid"): a lista digitável do Nexus (lista-sugestoes.js,
     data-lista="me-equipes" e "me-usinas"), "Todas as ..." primeiro. O que se digita e confirma com Enter vale pela
     lista: a igual (sem acento e sem caixa) ou a 1ª que começa com o texto; nenhuma, o aviso ao lado do campo. Desde
     11/12/2026 (Levi: "Os filtros recarregam a página ao invés de só mostrar os dados filtrados, corrija!") escolher, a
     busca a cada letra e o Aplicar filtram AQUI, sem recarregar: a página leva todos os dados do responsável, a regra é
     a do servidor (minha-equipe-filtro.js), os números saem do que ficou à vista e a URL acompanha (replaceState);
   - a marca do técnico (Levi: "clicando ali no onde a equipe está agora [...] vai marcar as OS desse lugar na programação
     semanal"): na usina, as OS daquela usina (data-usina-id); fora de usina (em deslocamento, parado, sem sinal), as OS
     dele (data-tec-id). Clicar de novo desmarca; Enter e espaço também;
   - a coluna da posição relida a cada 2 minutos SÓ com a aba à vista: cada leitura grava uma linha de LGPD (abriu_mapa),
     e a aba esquecida aberta não pode encher o registro. Ao voltar para a aba depois de mais de 2 min, relê na hora. A
     leitura que falha mantém a lista e diz "não consegui atualizar agora" (o 404 da rota é o nome que sumiu da Visão, não
     a equipe que deixou de existir). A marca sobrevive à troca da lista e acompanha o técnico que mudou de lugar;
   - o "Pedir a um setor": a janela da usina (a aba Pedir da conversa da usina, a do prontuário) ou a Nova demanda do alto;
     os campos são os do comando/demandas.js (NexusDemandaNova). Na janela da usina o formulário vai por trás e a resposta
     (depois do 303) é a janela de novo, com o aviso; o do alto vai do jeito de sempre e volta para esta página;
   - o "Incluir na semana" do cartão cinza do "Não couberam na semana" (Levi, 01/12/2026: "se o supervisor quiser, ele
     consegue incluir na semana"): mostra e esconde o dia, o turno e o Inserir do Quadro no próprio cartão (o pcm-quadro.js
     os põe ali, do `q-tpl-pend`, e o Inserir põe na fila); o arrastar para um dia é do pcm-quadro.js;
   - a OS das listas abre o card dela por cima (o mesmo do Painel, `.cr-os`);
   - as rondas de cada técnico (rodada 3, Levi, 01/12/2026: "últimas rondas vai ficar ali junto dos técnicos"): um
     <details> na linha do técnico, que abre sozinho (clique e teclado); o clique nele não marca as OS do técnico.
   O Em verificação saiu na rodada 3 (Levi: "E essas em verificação aí, tem que sair"): esta página não pede mais a
   fila da Aprovação.
   Rodada 4 (Levi, 01/12/2026):
   - o filtro de tipo do Backlog ("E ficar mostrando sem essas administrativas e zeladoria [...] se ele quiser ver, ele
     vai lá e filtra"): ao abrir vale "Sem administrativa e zeladoria" (o `data-padrao` do campo); a escolha na lista ou
     o Enter esconde e mostra as OS do bloco ali mesmo, sem recarregar, e o número do cabeçalho acompanha. Sem este
     arquivo, o bloco mostra todas;
   - o menu das OS pausadas ("ao passar o mouse poderia aparecer os 3 pontos aqui, que ele clica e manda voltar para a
     programação"): o botão abre e fecha o menu da linha (um aberto por vez), Esc fecha e devolve o foco ao botão;
   - o "Pedir a um setor" mais rápido ("poderia abrir mais rápido, já que é um processo interno do Nexus"): a janela da
     usina é pedida ao passar o mouse (ou focar) na seta, e o clique usa o que já chegou. A cópia vale `PRE_VALIDADE` e
     serve UMA vez: o formulário leva o `novo_id` dele, e dois envios do mesmo formulário viram uma demanda só.
   A página leve (11/12/2026; a do responsável de mais usinas tinha ido a 1,8 MB e 1,2 a 11 s no ar):
   - o pedaço de baixo (o "Não couberam", os blocos e o Fora) chega depois (`data-me-pedaco-url`, pedido no começo da
     página): cada parte vai no lugar do "Carregando…" dela e o filtro de AGORA vale nela (o escolhido antes também); se
     falhar, o bloco diz, nunca "nenhuma";
   - o cartão do kanban chega sem o que repetia no HTML, e volta aqui ao abrir: o `title` igual ao texto, o
     `aria-label`, o `draggable`/`role`/`tabindex` e a busca (refeita do item da janela, `MinhaEquipeFiltro.buscaDe`). */
(function () {
  'use strict';
  var raiz = document.querySelector('[data-me]');
  if (!raiz) return;
  var PASSO = 120000;                 // 2 min entre as leituras da posição

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c];
    });
  }
  var avisoT = null;
  function aviso(msg) {
    var a = document.getElementById('q-aviso');
    if (!a) return;
    a.textContent = msg; a.hidden = false;
    clearTimeout(avisoT); avisoT = setTimeout(function () { a.hidden = true; }, 4000);
  }

  // ── os filtros de equipe, de usina e a busca: no navegador, sem recarregar (11/12/2026) ──────────────────────────
  // Levi, 11/12/2026: "Em visão do responsável > Equipe: Os filtros recarregam a página ao invés de só mostrar os dados
  // filtrados, corrija!". A página leva TODOS os dados do responsável e cada parte filtrável diz o que o filtro precisa
  // (`data-me-f` com data-equipe, data-usina-id, data-busca, data-h). Escolher a equipe ou a usina, digitar na busca ou
  // dar o Aplicar esconde e mostra ali mesmo, em todas as partes (o kanban com as anotações, o "Não couberam", os blocos
  // e a tabela do Fora; a coluna dos técnicos não filtra, como sempre), refaz os números do que ficou à vista, troca a
  // URL (`history.replaceState`: recarregar ou mandar o link abre com o mesmo filtro, o servidor segue lendo o endereço)
  // e os links e formulários que levam o filtro. A regra é a do servidor (minha-equipe-filtro.js). Sem este arquivo, o
  // formulário vai ao servidor como antes (GET).
  var F = window.MinhaEquipeFiltro, QP = window.QuadroPagina, QC = (window.QuadroCluster || {}).pagina;
  function lerJson(id) {
    try { return JSON.parse((document.getElementById(id) || {}).textContent || 'null'); } catch (e) { return null; }
  }
  function semAcento(s) {
    return window.ListaSugestoes ? window.ListaSugestoes.sem(s)
      : String(s || '').toLowerCase().replace(/\s+/g, ' ').trim();
  }
  // a régua do servidor para o nome da equipe e da usina pedidas (`_sem_acento` e `_chave_usina`: NFD, só o ASCII, sem
  // caixa, espaços juntados)
  function chaveNome(s) {
    return String(s == null ? '' : s).normalize('NFD').replace(/[^\x00-\x7f]/g, '').toLowerCase()
      .replace(/[\t\n\v\f\r \x1c-\x1f]+/g, ' ').trim();
  }
  function pl(n, um, varios) { return n + ' ' + (n === 1 ? um : varios); }
  // só escreve o que mudou: o mesmo texto escrito de novo já obriga o navegador a refazer o leiaute
  function mostrar(no, sim) { if (no && no.hidden === !!sim) no.hidden = !sim; }
  function texto(no, s) { if (no && no.textContent !== s) no.textContent = s; }
  function attr(no, nome, v) { if (no && no.getAttribute(nome) !== v) no.setAttribute(nome, v); }

  var TODAS_EQ = 'Todas as equipes', TODAS_US = 'Todas as usinas';
  var cfg = lerJson('me-filtro') || {};
  var EQUIPES = (lerJson('me-equipes') || []).filter(function (e) { return e !== TODAS_EQ; });
  var USINAS = cfg.usinas || [];                       // [[nome, id]], na ordem do cadastro dele
  var TETO = cfg.teto || 40, TETO_PEND = cfg.teto_pend || 150;
  var estado = {equipes: (cfg.equipes || []).slice(), usina: cfg.usina || '',
                usinaId: cfg.usina_id == null ? null : cfg.usina_id, q: cfg.q || '', todos: !!cfg.todos, pend: !!cfg.pend};

  var kanban = raiz.querySelector('.me-kanban');
  // ── o cartão leve (11/12/2026) ──────────────────────────────────────────────────────────────────────────────────
  // A página leve não repete no HTML o que o cartão já diz: o `title` da usina, da equipe e da tarefa é o texto delas, o
  // `aria-label` é "Abrir a OS N: tarefa", o `draggable`/`role`/`tabindex` só servem com este arquivo, e a busca sai do
  // item da janela (o pcm-quadro.js já o tem) e do texto da usina no PCM (`usinas_busca`, um por usina do cadastro; o
  // cartão de usina com outro texto traz a dele no HTML). Aqui volta tudo, uma vez, ao abrir. O cartão da página inteira
  // (a sem JavaScript, `inteira=1`) já vem com tudo e passa direto
  var BUSCA_US = cfg.usinas_busca || {};
  function completarCartao(n) {
    if (n.hasAttribute('role')) return;
    var t = n.querySelector('.q-c-tarefa');
    n.setAttribute('draggable', 'true');
    n.setAttribute('role', 'button');
    n.setAttribute('tabindex', '0');
    n.setAttribute('aria-label', 'Abrir a OS ' + (n.getAttribute('data-os') || '') + ': ' + (t ? t.textContent : '')
      + (n.querySelector('.q-c-frep') ? '. A FAMA também tem preventiva desta usina nesta semana' : ''));
    n.querySelectorAll('.q-c-usina, .q-c-eq, .q-c-tarefa').forEach(function (e) {
      if (!e.hasAttribute('title')) e.setAttribute('title', e.textContent);
    });
  }
  function buscaDoCartao(n) {
    if (n.hasAttribute('data-busca')) return n.getAttribute('data-busca');
    var it = (QP && QP.item(+n.getAttribute('data-cartao'))) || {};
    return F ? F.buscaDe([it.os, BUSCA_US[n.getAttribute('data-usina-id')], it.t, it.cl, it.cod]) : '';
  }
  if (kanban) kanban.querySelectorAll('.q-cartao[data-cartao]').forEach(completarCartao);

  // as partes filtráveis, lidas uma vez (o atributo não muda; só o `hidden`): as do kanban (os cartões e as anotações)
  // ao abrir; as de baixo (o "Não couberam", os blocos e o Fora) de novo quando o pedaço chega (`lerPartes`)
  function marcados(nos) {
    return nos.map(function (n) {
      var eq = n.getAttribute('data-equipe'), tipo = n.getAttribute('data-me-f');
      return {n: n, tipo: tipo, eq: eq ? eq.split('|') : [], us: n.getAttribute('data-usina-id'),
              busca: tipo === 'cartao' ? buscaDoCartao(n) : n.hasAttribute('data-busca') ? n.getAttribute('data-busca') : null,
              h: +n.getAttribute('data-h') || 0, nova: n.hasAttribute('data-nova'), ok: true};
    });
  }
  function doKanban(sim) {
    return [].filter.call(raiz.querySelectorAll('[data-me-f]'), function (n) { return !!kanban && kanban.contains(n) === sim; });
  }
  var KANBAN = marcados(doKanban(true)), PARTES = [];
  function doTipo(t, lista) { return (lista || KANBAN.concat(PARTES)).filter(function (r) { return r.tipo === t; }); }
  var colunas = [].map.call(raiz.querySelectorAll('.me-kanban .q-col[data-dia]'), function (col) {
    var novas = col.querySelector('.q-col-novas');
    return {col: col, cartoes: KANBAN.filter(function (r) { return r.tipo === 'cartao' && r.n.closest('.q-col') === col; }),
            num: col.querySelector('.q-col-n b'), un: col.querySelector('.q-col-un'), h: col.querySelector('.q-col-h'),
            novas: novas, novasN: novas && novas.querySelector('b'), carga: col.querySelector('.q-carga'),
            barra: col.querySelector('.q-carga i'), vazio: col.querySelector('[data-me-col-vazio]'),
            mais: col.querySelector('[data-me-mais]')};
  });
  var NOTAS = doTipo('nota', KANBAN), CARTOES = doTipo('cartao', KANBAN), PENDS = [], BLOCOS = [], BK = null;
  var SEM_DIA = (cfg.sem_dia || []).map(function (x) { return {eq: x[0] || [], us: x[1], busca: x[2]}; });
  function bloco(sel, tipo, um, varios, lista) {
    var sec = raiz.querySelector(sel);
    if (!sec) return null;
    var num = sec.querySelector('header .me-n b.gc-num');
    return {sec: sec, itens: doTipo(tipo, PARTES), num: num, un: num && num.parentNode.querySelector('.me-n-un'), um: um,
            varios: varios, lista: sec.querySelector(lista), vazio: sec.querySelector('[data-me-vazio]')};
  }

  // o filtro de tipo do Backlog (rodada 4; Levi, 01/12/2026: "E ficar mostrando sem essas administrativas e zeladoria
  // [...] se ele quiser ver, ele vai lá e filtra"): ao abrir vale "Sem administrativa e zeladoria" (o `data-padrao` do
  // campo); a escolha na lista ou o Enter esconde e mostra ali mesmo. Soma com o filtro da página: a OS fica à vista se
  // passa nos dois, e o número do cabeçalho conta essas. Sem este arquivo, o bloco mostra todas
  function iniciarBacklog() {
    var sec = raiz.querySelector('[data-me-backlog]'), campo = document.getElementById('me-tipo');
    if (!sec) return null;
    var num = sec.querySelector('[data-me-bk-n]');
    var bk = {sec: sec, campo: campo, itens: doTipo('backlog', PARTES), num: num,
              un: num && num.parentNode.querySelector('.me-n-un'),
              lista: sec.querySelector('ul.me-lista'), tipoCampo: sec.querySelector('.me-bk-tipo'),
              msg: sec.querySelector('[data-me-tipo-msg]'), vazioTipo: sec.querySelector('[data-me-bk-vazio]'),
              vazio: sec.querySelector('[data-me-vazio]'),
              PADRAO: (campo && campo.getAttribute('data-padrao')) || 'Sem administrativa e zeladoria',
              TODOS: 'Todos os tipos', escolha: ''};
    if (campo) ligarTipo(bk);
    return bk;
  }
  function backlogPintar() {
    if (!BK || !BK.itens.length) return;
    var esc = BK.escolha, alvo = semAcento(esc), daPagina = 0, n = 0;
    BK.itens.forEach(function (r) {
      var li = r.n, doTipo_ = esc === BK.TODOS ? true : esc === BK.PADRAO ? !li.hasAttribute('data-me-adm')
        : semAcento(li.getAttribute('data-tipo')) === alvo;
      if (r.ok) daPagina++;
      var ver = r.ok && doTipo_;
      mostrar(li, ver);
      if (ver) n++;
    });
    texto(BK.num, String(n));
    texto(BK.un, 'OS');
    mostrar(BK.tipoCampo, daPagina > 0);
    mostrar(BK.lista, n > 0);
    mostrar(BK.vazio, daPagina === 0);                 // nenhuma das usinas e da equipe escolhidas: a frase do servidor
    if (BK.vazioTipo) {
      mostrar(BK.vazioTipo, daPagina > 0 && n === 0);
      texto(BK.vazioTipo, esc === BK.PADRAO ? 'Só administrativa e zeladoria no Backlog: escolha "Todos os tipos"'
        + ' para ver as ' + daPagina + ' OS.' : 'Nenhuma OS desse tipo no Backlog.');
    }
  }
  function ligarTipo(BK) {
    var opcoes = lerJson('me-tipos') || [];
    function resolver(texto) {
      var t = semAcento(texto);
      if (!t) return BK.TODOS;
      for (var i = 0; i < opcoes.length; i++) if (semAcento(opcoes[i]) === t) return opcoes[i];
      var achadas = window.ListaSugestoes ? window.ListaSugestoes.filtrar(opcoes, texto) : [];
      return achadas.length ? achadas[0] : null;
    }
    function escolher(v) { BK.campo.value = v; BK.escolha = v; backlogPintar(); }
    // a escolha na lista chega como `input` sem `inputType` (o lista-sugestoes.js manda o evento); o que se digita só
    // filtra a lista, e o Enter vale pela lista (a igual sem acento e sem caixa, ou a 1ª que começa com o texto)
    BK.campo.addEventListener('input', function (ev) {
      if (BK.msg) BK.msg.textContent = '';
      if (ev.inputType) return;
      var v = resolver(BK.campo.value);
      if (v) escolher(v);
    });
    BK.campo.addEventListener('keydown', function (ev) {
      if (ev.key !== 'Enter' || ev.defaultPrevented) return;
      ev.preventDefault();
      var v = resolver(BK.campo.value);
      if (v) escolher(v);
      else if (BK.msg) BK.msg.textContent = 'Nenhum tipo com esse nome no Backlog.';
    });
    BK.campo.value = BK.escolha = BK.PADRAO;
  }
  // as partes de baixo: as que já estão na página (a inteira) ou as que chegaram no pedaço
  function lerPartes() {
    PARTES = marcados(doKanban(false));
    PENDS = doTipo('pend', PARTES);
    BLOCOS = [bloco('[aria-labelledby="me-b-pausadas"]', 'pausada', 'OS', 'OS', 'ul.me-lista'),
              bloco('[aria-labelledby="me-b-atrasadas"]', 'atrasada', 'tarefa', 'tarefas', 'ul.me-lista'),
              bloco('.me-fora', 'fora', 'tarefa', 'tarefas', 'table.me-fora-tab')].filter(Boolean);
    BK = iniciarBacklog();
  }
  lerPartes();

  var form = raiz.querySelector('[data-me-filtros]'), campoEq = document.getElementById('me-eq'),
      campoUs = document.getElementById('me-us'), busca = raiz.querySelector('.me-busca'),
      msgEq = raiz.querySelector('[data-me-eq-msg]'), msgUs = raiz.querySelector('[data-me-us-msg]'),
      painel = raiz.querySelector('[data-me-fs]'), kanban = raiz.querySelector('.me-kanban'),
      topo = raiz.querySelector('.me-topo'), etq = raiz.querySelector('[data-me-etiquetas]');
  function usinaIdDe(nome) {
    var t = chaveNome(nome);
    for (var i = 0; i < USINAS.length; i++) if (chaveNome(USINAS[i][0]) === t) return USINAS[i][1];
    return null;
  }
  // o endereço desta página com o filtro de agora (`sem`: o filtro que o × da etiqueta tira; `todos`: o "mostrar todas",
  // que por padrão é o de agora; o × e o Limpar o tiram, como o `me_barra` do servidor)
  function urlDaPagina(op) {
    op = op || {};
    // o `inteira` sai: a página que o filtro escreve é a leve (a inteira é a do formulário sem JavaScript)
    var u = new URL(location.href), eqs = op.sem === 'equipe' || op.sem === 'ambos' ? [] : estado.equipes;
    var us = op.sem === 'usina' || op.sem === 'ambos' ? '' : estado.usina, q = String(estado.q || '').trim();
    var todos = op.todos === undefined ? estado.todos : op.todos;
    ['equipe', 'usina', 'q', 'todos', 'pend', 'feito', 'n', 'o', 'commit', 'ok', 'erro', 'inteira'].forEach(function (k) { u.searchParams.delete(k); });
    if (eqs.length) u.searchParams.set('equipe', eqs.slice().sort().join('|'));
    if (us) u.searchParams.set('usina', us);
    if (q) u.searchParams.set('q', q);
    if (todos) u.searchParams.set('todos', '1');
    return u.pathname + u.search + u.hash;
  }
  // o endereço do Quadro vem do servidor (`cfg.quadro`, já com a raiz do Nexus); sem ele, o link fica como veio
  function urlQuadro() {
    var eqs = estado.equipes.length ? estado.equipes.slice().sort() : EQUIPES, sp = new URLSearchParams();
    eqs.forEach(function (e) { sp.append('equipe', e); });
    var base = cfg.quadro;
    return base + (eqs.length ? (/[?&]$/.test(base) ? '' : base.indexOf('?') >= 0 ? '&' : '?') + sp.toString() : '');
  }
  // o campo escondido de um formulário: escreve, cria ou tira (vazio)
  function oculto(f, nome, valor) {
    var c = f.querySelector('input[type="hidden"][name="' + nome + '"]');
    if (!valor) { if (c) c.remove(); return; }
    if (!c) { c = document.createElement('input'); c.type = 'hidden'; c.name = nome; f.appendChild(c); }
    c.value = valor;
  }
  function linksEVoltas() {
    var eq = estado.equipes.slice().sort().join('|'), q = String(estado.q || '').trim();
    document.querySelectorAll('form[data-me-volta]').forEach(function (f) {
      oculto(f, 'v_equipe', eq); oculto(f, 'v_usina', estado.usina); oculto(f, 'v_q', q);
    });
    var fila = document.querySelector('#q-fila form.q-fila-form');      // o Gravar volta com a equipe e a busca
    if (fila) { oculto(fila, 'f_equipe', eq); oculto(fila, 'f_q', q); }
    if (cfg.quadro) raiz.querySelectorAll('[data-me-quadro]').forEach(function (a) {
      attr(a, 'href', urlQuadro());
      attr(a, 'title', 'O Quadro da semana do PCM com as equipes ' + (estado.equipes.length ? 'escolhidas' : 'dele'));
    });
    if (cfg.quadro) raiz.querySelectorAll('[data-me-quadro-pend]').forEach(function (a) { attr(a, 'href', urlQuadro() + '&pend=1#pendentes'); });
    raiz.querySelectorAll('[data-me-mais]').forEach(function (a) { attr(a, 'href', urlDaPagina({todos: true})); });
    attr(raiz.querySelector('[data-me-limpar]'), 'href', urlDaPagina({sem: 'ambos', todos: false}));
    // as duas visões da semana (02/01/2027) abrem com o filtro de agora
    raiz.querySelectorAll('[data-me-ver]').forEach(function (a) {
      var u = new URL(urlDaPagina({todos: false}), location.href);
      u.searchParams.set('ver', a.getAttribute('data-me-ver'));
      attr(a, 'href', u.pathname + u.search);
    });
    raiz.querySelectorAll('[data-me-sem]').forEach(function (a) {      // a outra semana, com o filtro de agora
      var u = new URL(urlDaPagina({todos: false}), location.href);
      u.searchParams.delete('semana'); u.searchParams.delete('rodada');
      new URLSearchParams(a.getAttribute('data-me-sem')).forEach(function (v, k) { u.searchParams.set(k, v); });
      attr(a, 'href', u.pathname + u.search);
    });
  }
  function etiquetas() {
    var nf = (estado.equipes.length ? 1 : 0) + (estado.usina ? 1 : 0);
    if (etq) {
      mostrar(etq, nf > 0);
      [['equipe', estado.equipes.slice().sort().join(', ')], ['usina', estado.usina]].forEach(function (x) {
        var chip = etq.querySelector('[data-me-chip="' + x[0] + '"]');
        if (!chip) return;
        mostrar(chip, !!x[1]);
        texto(chip.querySelector('.fo-chip-v'), x[1]);
        attr(chip.querySelector('.fo-chip-x'), 'href', urlDaPagina({sem: x[0], todos: false}));
      });
    }
    var sum = painel && painel.querySelector('summary');
    if (sum) {
      var badge = sum.querySelector('.fo-badge');
      if (nf && !badge) { badge = document.createElement('span'); badge.className = 'fo-badge'; sum.appendChild(badge); }
      if (badge) { if (nf) texto(badge, String(nf)); else badge.remove(); }
      attr(sum, 'aria-label', 'Filtros: equipe e usina' + (nf ? ' (' + nf + ' aplicado' + (nf > 1 ? 's' : '') + ')' : ''));
    }
    attr(kanban, 'aria-label', 'A semana das usinas ' + (estado.equipes.length
      ? 'da equipe ' + estado.equipes.slice().sort().join('|') : 'do responsável'));
  }
  // a linha acima da semana: "N de M tarefas" só quando a busca ou a usina estreitam a semana (M: com a equipe, sem a
  // busca e sem a usina), como o servidor a escreve
  function linhaDeQuantas(f) {
    if (!topo || !colunas.length) return;
    var fEq = {eq: f.eq, us: null, q: ''}, n = 0, de = 0;
    CARTOES.forEach(function (r) { if (r.ok) n++; if (F.passa(r, fEq)) de++; });
    SEM_DIA.forEach(function (r) { if (F.passa(r, f)) n++; if (F.passa(r, fEq)) de++; });
    var p = topo.querySelector('.me-conta'), vale = !!(f.q || f.us !== null) && n !== de;
    if (!vale) { mostrar(p, false); return; }
    if (!p) { p = document.createElement('p'); p.className = 'pcm-conta q-conta me-conta'; topo.appendChild(p); }
    var b = document.createElement('b');
    b.className = 'gc-num'; b.textContent = String(n);
    p.textContent = '';
    p.appendChild(b);
    p.appendChild(document.createTextNode(' de ' + pl(de, 'tarefa', 'tarefas') + (estado.usina ? ' na ' + estado.usina : '')
      + (String(estado.q || '').trim() ? ' com a busca "' + String(estado.q).trim() + '"' : '')));
    mostrar(p, true);
  }

  function aplicar(trocarUrl) {
    if (!F) return;
    var f = cfg.so_usina ? F.filtro([], estado.usinaId, '') : F.filtro(estado.equipes, estado.usinaId, estado.q);
    KANBAN.forEach(function (r) { r.ok = F.passa(r, f); });
    PARTES.forEach(function (r) { r.ok = F.passa(r, f); });
    // o kanban: o teto de cartões por dia vale sobre o que passa ("+N não exibidas"), e os números saem do que passa.
    // Os cartões que voltam à vista entram em duas vezes: os primeiros de cada dia (os que a coluna mostra sem rolar)
    // já, e o resto logo depois do quadro seguinte (`aos_poucos`). Medido no Edge sem janela com 304 cartões: mostrar de
    // volta 200 de uma vez custava ~75 ms de estilo, leiaute e pintura antes de a tela mudar; a coluna só mostra 4
    var mx = 0, depois = [];
    colunas.forEach(function (c) {
      var n = 0, hs = [], novas = 0, vistos = 0;
      c.cartoes.forEach(function (r) {
        if (r.ok) { n++; hs.push(r.h); if (r.nova) novas++; }
        var quer = r.ok && (estado.todos || n <= TETO);
        if (quer) vistos++;
        aos_poucos(r.n, quer, vistos, depois);
      });
      c.n = n; c.hs = hs; c.nNovas = novas;
      if (n > mx) mx = n;
    });
    mx = mx || 1;
    colunas.forEach(function (c) {
      var n = c.n, pico = n === mx && n > 0, ocultos = estado.todos ? 0 : Math.max(0, n - TETO);
      texto(c.num, String(n));
      texto(c.un, n === 1 ? 'tarefa' : 'tarefas');
      texto(c.h, F.horasDoDia(c.hs) + ' programadas');
      if (c.novas && c.novasN) {
        texto(c.novasN, String(c.nNovas));
        var t = c.novasN.nextSibling, frase = ' ' + (c.nNovas === 1 ? 'tarefa criada' : 'tarefas criadas') + ' após o plano';
        if (t && t.nodeType === 3 && t.nodeValue.replace(/\s+/g, ' ') !== frase) t.nodeValue = frase;
        if (c.novas.classList.contains('q-zero') !== !c.nNovas) c.novas.classList.toggle('q-zero', !c.nNovas);
      }
      attr(c.carga, 'title', pl(n, 'tarefa', 'tarefas') + (pico ? ': o dia mais cheio' : ''));
      if (c.barra) {
        if (c.barra.classList.contains('q-pico') !== pico) c.barra.className = pico ? 'q-pico' : '';
        var larg = F.arred1(100 * n / mx) + '%';
        if (c.barra.style.width !== larg) c.barra.style.width = larg;
      }
      mostrar(c.vazio, n === 0);
      if (c.mais) {
        mostrar(c.mais, ocultos > 0);
        if (ocultos) texto(c.mais, '+' + ocultos + (ocultos === 1 ? ' tarefa não exibida' : ' tarefas não exibidas') + ' · mostrar todas');
      }
    });
    // as anotações seguem a usina e a equipe delas
    NOTAS.forEach(function (r) { mostrar(r.n, r.ok); });
    linhaDeQuantas(f);
    // o "Não couberam na semana": o resumo do que passa; nenhuma, a faixa some; acima do teto, o "veja no Quadro"
    var nc = raiz.querySelector('[data-me-nc]');
    if (nc) {
      var n = 0, us = {}, nus = 0, hs = [];
      PENDS.forEach(function (r) {
        if (r.ok) { n++; hs.push(r.h); if (!us[r.us]) { us[r.us] = true; nus++; } }
        aos_poucos(r.n, r.ok, n, depois);
      });
      var mostradas = estado.pend || n <= TETO_PEND;
      mostrar(nc, n > 0);
      mostrar(nc.querySelector('.me-nc-rolo'), mostradas);
      mostrar(nc.querySelector('[data-me-nc-muitas]'), !mostradas);
      texto(nc.querySelector('[data-me-nc-resumo]'), pl(n, 'tarefa', 'tarefas') + ' de ' + pl(nus, 'usina', 'usinas') + ' · ' + F.horasDaFaixa(hs));
    }
    // os blocos e o Fora: a mesma frase de vazio de antes
    BLOCOS.forEach(function (b) {
      if (!b.itens.length) return;
      var n = 0;
      b.itens.forEach(function (r) { if (r.ok) n++; aos_poucos(r.n, r.ok, n, depois); });
      texto(b.num, String(n));
      texto(b.un, n === 1 ? b.um : b.varios);
      mostrar(b.lista, n > 0);
      mostrar(b.vazio, n === 0);
    });
    backlogPintar();
    // a visão Por cluster (pcm-quadro-cluster.js) esconde as atividades pela mesma regra
    if (QC) QC.filtrar(f.us === null && !f.eq.length && !f.q ? null : function (el) {
      return F.passa({eq: [F.chave(el.eq)], us: el.us, busca: F.chave(el.busca)}, f);
    });
    etiquetas();
    linksEVoltas();
    if (trocarUrl && window.history && history.replaceState) history.replaceState(history.state, '', urlDaPagina());
    if (ativo) pintar(false);                 // a marca do técnico conta só os cartões à vista
    revelar(depois);
  }
  // o que volta à vista nas listas que rolam por dentro (os dias do kanban, a faixa do "Não couberam", as OS pausadas,
  // as Tarefas atrasadas, o Fora): os `JA` primeiros já, o resto depois do quadro seguinte. Esconder é sempre já
  function aos_poucos(no, sim, ordem, depois) {
    if (!sim) mostrar(no, false);
    else if (ordem <= JA || !no.hidden) mostrar(no, true);
    else depois.push(no);
  }
  // o resto, depois do quadro seguinte; um filtro novo antes disso refaz a conta (a vez velha não vale).
  // `data-me-revelando` diz que ainda falta (a prova no navegador espera por ele)
  var JA = 8, vez = 0;
  function revelar(nos) {
    var minha = ++vez;
    if (!nos.length) { raiz.removeAttribute('data-me-revelando'); return; }
    raiz.setAttribute('data-me-revelando', '');
    requestAnimationFrame(function () {
      setTimeout(function () {
        if (minha !== vez) return;
        nos.forEach(function (n) { mostrar(n, true); });
        raiz.removeAttribute('data-me-revelando');
        if (ativo) pintar(false);
      }, 0);
    });
  }

  // a equipe e a usina pela lista digitável: escolher aplica; o que se digita e confirma com Enter vale pela lista (a
  // igual sem acento e sem caixa, ou a 1ª que começa com o texto); nenhuma, o aviso ao lado do campo
  function filtroDigitavel(campo, msg, lista, todas, nenhuma, poe) {
    if (!campo) return;
    var opcoes = lerJson(lista) || [];
    function resolver(texto) {
      var t = semAcento(texto);
      if (!t) return todas;
      for (var i = 0; i < opcoes.length; i++) if (semAcento(opcoes[i]) === t) return opcoes[i];
      var achadas = window.ListaSugestoes ? window.ListaSugestoes.filtrar(opcoes, texto) : [];
      return achadas.length ? achadas[0] : null;
    }
    function escolher(v) {
      poe(v === todas ? '' : v);
      campo.value = v === todas ? '' : v;
      estado.todos = false; estado.pend = false;      // o "mostrar todas" era do filtro de antes, como no servidor
      aplicar(true);
    }
    // a escolha na lista chega como `input` sem `inputType` (o lista-sugestoes.js manda o evento); o que se digita, com
    // `inputType`, só filtra a lista
    campo.addEventListener('input', function (ev) {
      if (msg) msg.textContent = '';
      if (ev.inputType) return;
      var v = resolver(campo.value);
      if (v) escolher(v);
    });
    campo.addEventListener('keydown', function (ev) {
      if (ev.key !== 'Enter' || ev.defaultPrevented) return;    // o Enter na opção marcada já é da lista
      ev.preventDefault();
      var v = resolver(campo.value);
      if (v) escolher(v);
      else if (msg) msg.textContent = nenhuma;
    });
  }
  // o Aplicar do painel e o Enter na busca: o que está nos campos, pela régua do servidor (a equipe e a usina iguais às
  // dele, sem acento e sem caixa; a que não é dele sai do filtro com o mesmo aviso que o servidor dá)
  function doFormulario() {
    var pedidas = String(campoEq ? campoEq.value : '').split('|').map(function (e) { return e.trim(); }).filter(Boolean)
      .filter(function (e) { return chaveNome(e) !== chaveNome(TODAS_EQ); });
    var boas = {}, fora = {};
    pedidas.forEach(function (e) {
      var achada = null;
      for (var i = 0; i < EQUIPES.length && !achada; i++) if (chaveNome(EQUIPES[i]) === chaveNome(e)) achada = EQUIPES[i];
      if (achada) boas[achada] = true; else fora[e.slice(0, 80)] = true;
    });
    estado.equipes = Object.keys(boas).sort();
    var foraL = Object.keys(fora).sort(), avisoEq = '';
    if (foraL.length) {
      var quais = foraL.length === 1 ? 'A equipe ' + foraL[0] + ' não é'
        : 'As equipes ' + foraL.slice(0, -1).join(', ') + ' e ' + foraL[foraL.length - 1] + ' não são';
      var k = estado.equipes.length;
      avisoEq = quais + ' das usinas deste responsável: ' + (!k ? 'a página mostra todas as equipes dele.'
        : k === 1 ? 'vale só a outra escolhida.' : 'valem só as outras escolhidas.');
    }
    var txtUs = String(campoUs ? campoUs.value : ''), tUs = chaveNome(txtUs), avisoUs = '';
    estado.usina = ''; estado.usinaId = null;
    if (tUs && tUs !== chaveNome(TODAS_US)) {
      var id = usinaIdDe(txtUs);
      if (id !== null) {
        for (var j = 0; j < USINAS.length; j++) if (USINAS[j][1] === id) { estado.usina = USINAS[j][0]; break; }
        estado.usinaId = id;
      } else {
        avisoUs = 'A usina ' + txtUs.split(/\s+/).filter(Boolean).join(' ').slice(0, 80) + ' não é deste responsável: a página mostra todas.';
      }
    }
    estado.q = busca ? busca.value : '';
    if (campoEq) campoEq.value = estado.equipes.join('|');
    if (campoUs) campoUs.value = estado.usina;
    if (msgEq) msgEq.textContent = avisoEq;
    if (msgUs) msgUs.textContent = avisoUs;
    estado.todos = false; estado.pend = false;
    aplicar(true);
    if (painel && !avisoEq && !avisoUs) painel.open = false;    // como a página nova: o painel fecha, salvo o aviso
  }

  if (F) {
    filtroDigitavel(campoEq, msgEq, 'me-equipes', TODAS_EQ, 'Nenhuma equipe com esse nome nas usinas dele.',
                    function (v) { estado.equipes = v ? [v] : []; });
    filtroDigitavel(campoUs, msgUs, 'me-usinas', TODAS_US, 'Nenhuma usina dele com esse nome.',
                    function (v) { estado.usina = v; estado.usinaId = v ? usinaIdDe(v) : null; });
    // a busca filtra a cada letra (o filtro leva poucos milissegundos: nada de esperar a pessoa parar de digitar)
    if (busca) busca.addEventListener('input', function () {
      estado.q = busca.value;
      estado.todos = false; estado.pend = false;
      aplicar(true);
    });
    if (form) form.addEventListener('submit', function (ev) { ev.preventDefault(); doFormulario(); });
    // o × de cada etiqueta e o Limpar do painel tiram o filtro ali mesmo (o Limpar tira a equipe e a usina; a busca fica)
    raiz.addEventListener('click', function (ev) {
      var a = ev.target.closest('[data-me-chip] .fo-chip-x, [data-me-limpar], [data-me-mais]');
      if (!a || ev.button !== 0 || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey) return;
      ev.preventDefault();
      if (a.hasAttribute('data-me-mais')) { estado.todos = true; aplicar(true); return; }
      var qual = a.hasAttribute('data-me-limpar') ? 'ambos' : a.closest('[data-me-chip]').getAttribute('data-me-chip');
      if (qual !== 'usina') { estado.equipes = []; if (campoEq) campoEq.value = ''; if (msgEq) msgEq.textContent = ''; }
      if (qual !== 'equipe') { estado.usina = ''; estado.usinaId = null; if (campoUs) campoUs.value = ''; if (msgUs) msgUs.textContent = ''; }
      estado.todos = false; estado.pend = false;
      aplicar(true);
    });
  }
  // ao abrir: o servidor já mandou a página com o filtro do endereço (a mesma regra); aqui vale o tipo padrão do Backlog
  if (F) aplicar(false); else backlogPintar();

  // ── o pedaço de baixo (11/12/2026) ──────────────────────────────────────────────────────────────────────────────
  // A página leve (a do responsável de mais usinas tinha ido a 1,8 MB e 1,2 a 11 s no ar) traz o "Não couberam", os
  // blocos e o Fora num pedaço pedido no começo da página (`window.nexusMePedaco`, o `fetch` de lá; sem ele, aqui). Cada
  // parte do pedaço vai no lugar da que diz "Carregando…" (o mesmo `data-me-parte`); os cartões do "Não couberam" se
  // ligam na janela e na fila do Quadro (`QuadroPagina.ligarPendentes`) e o campo do tipo do Backlog na lista digitável,
  // sem fechar a que estiver aberta (a pessoa pode estar escolhendo a equipe). Depois vale o filtro de AGORA: o escolhido
  // antes de o pedaço chegar também. Se falhar, cada parte diz que não leu (nunca "nenhuma"). `data-me-pedaco` diz em
  // que pé está (carregando, pronto, falhou): a prova no navegador espera por ele
  var NOMES_PARTE = {nc: 'as tarefas que não couberam na semana', pausadas: 'as OS pausadas',
                     atrasadas: 'as tarefas atrasadas', backlog: 'o Backlog', fora: 'o Fora da programação'};
  function pedacoChegou(html) {
    var tpl = document.createElement('template');
    tpl.innerHTML = html;
    var c = tpl.content, tipos = c.querySelector('#me-tipos'), pac = c.querySelector('script[data-me-q-itens]'), pacote = null;
    if (tipos) { var velho = document.getElementById('me-tipos'); if (velho) velho.remove(); raiz.appendChild(tipos); }
    if (pac) { try { pacote = JSON.parse(pac.textContent); } catch (e) { pacote = null; } pac.remove(); }
    var novas = [];
    ['nc', 'pausadas', 'atrasadas', 'backlog', 'fora'].forEach(function (nome) {
      var lugar = raiz.querySelector('[data-me-parte="' + nome + '"]'), parte = c.querySelector('[data-me-parte="' + nome + '"]');
      if (parte && lugar) lugar.replaceWith(parte);
      else if (parte && nome === 'nc' && kanban) kanban.after(parte);     // a semana ganhou pendentes entre os dois pedidos
      else if (lugar) lugar.remove();                                     // o pedaço não tem a parte (o "Não couberam" vazio)
      if (parte) novas.push(parte);
    });
    var nc = raiz.querySelector('[data-me-parte="nc"]');
    if (nc && pacote && QP) QP.ligarPendentes(nc, pacote);
    if (window.listaSugestoesLigar) novas.forEach(function (n) { window.listaSugestoesLigar(n); });
    lerPartes();
    if (F) aplicar(false); else backlogPintar();
    raiz.setAttribute('data-me-pedaco', 'pronto');
  }
  function pedacoFalhou(e) {
    raiz.querySelectorAll('[data-me-carregando]').forEach(function (p) {
      var parte = p.closest('[data-me-parte]'), nome = parte && NOMES_PARTE[parte.getAttribute('data-me-parte')];
      p.removeAttribute('data-me-carregando');
      p.className = 'me-falha';
      p.textContent = 'Não consegui ler ' + (nome || 'esta parte') + ' agora (' + ((e && e.message) || 'erro')
        + '): recarregue a página para tentar de novo.';
    });
    raiz.setAttribute('data-me-pedaco', 'falhou');
  }
  var URL_PEDACO = raiz.getAttribute('data-me-pedaco-url');
  if (URL_PEDACO) {
    raiz.setAttribute('data-me-pedaco', 'carregando');
    (window.nexusMePedaco || fetch(URL_PEDACO, {credentials: 'same-origin', cache: 'no-store'})).then(function (r) {
      if (r.redirected && /\/entrar/.test(r.url)) throw new Error('a sessão do Nexus caiu');
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.text();
    }).then(pedacoChegou).catch(pedacoFalhou);
  }

  // ── o menu das OS pausadas (rodada 4) ────────────────────────────────────────────────────────────────────────────
  var menuAberto = null;
  function fecharMenu(devolver) {
    if (!menuAberto) return;
    var b = menuAberto, m = document.getElementById(b.getAttribute('aria-controls'));
    if (m) m.hidden = true;
    b.setAttribute('aria-expanded', 'false');
    menuAberto = null;
    if (devolver) b.focus();
  }
  raiz.addEventListener('click', function (ev) {
    var b = ev.target.closest('.me-mais-b');
    if (!b) {
      if (menuAberto && !ev.target.closest('.me-mais')) fecharMenu(false);
      return;
    }
    if (menuAberto === b) { fecharMenu(false); return; }
    fecharMenu(false);
    var m = document.getElementById(b.getAttribute('aria-controls'));
    if (!m) return;
    m.hidden = false;
    b.setAttribute('aria-expanded', 'true');
    menuAberto = b;
    var item = m.querySelector('button, a');
    if (item) item.focus();
  });
  document.addEventListener('keydown', function (ev) { if (ev.key === 'Escape') fecharMenu(true); });

  // ── a marca do técnico na semana ────────────────────────────────────────────────────────────────────────────
  var lado = raiz.querySelector('[data-me-onde]'), falha = raiz.querySelector('[data-me-onde-falha]');
  var ativo = null;                   // {tec, usina, nome}: o técnico marcado (usina '' = fora de usina)
  function preparar() {
    if (!lado) return;
    lado.querySelectorAll('li.me-tec').forEach(function (li) {
      var nome = (li.querySelector('.me-tec-nome') || {}).textContent || 'o técnico';
      li.setAttribute('tabindex', '0');
      li.setAttribute('role', 'button');
      li.setAttribute('title', li.getAttribute('data-usina-id') ? 'Marcar na semana as OS da usina onde ' + nome + ' está'
        : 'Marcar na semana as OS de ' + nome);
    });
  }
  function pintar(rolar) {
    if (ativo && lado) {
      // a lista nova (a cada 2 min): o técnico pode ter mudado de lugar; a marca vai com ele
      var li = lado.querySelector('li.me-tec[data-tec-id="' + ativo.tec + '"]');
      if (li) ativo.usina = li.getAttribute('data-usina-id') || '';
    }
    var n = 0, primeiro = null;
    // por cluster, só o cluster aberto tem cartões: a marca abre os que têm OS dela
    if (QC && rolar && ativo) QC.abrirDe(ativo.usina, ativo.tec);
    document.querySelectorAll('.q-cartao[data-cartao], .qc-c[data-usina-id]').forEach(function (c) {
      // o cartão escondido pelo filtro (11/12/2026) não conta nem se marca: "nenhuma OS" é da semana à vista
      var sim = !!ativo && !c.hidden && (ativo.usina ? c.getAttribute('data-usina-id') === ativo.usina
        : (c.getAttribute('data-tec-id') || '').split(' ').indexOf(ativo.tec) >= 0);
      c.classList.toggle('q-cartao--marca', sim);
      if (sim) { n++; if (!primeiro) primeiro = c; }
    });
    raiz.classList.toggle('me-marcando', !!ativo && n > 0);
    if (lado) lado.querySelectorAll('li.me-tec').forEach(function (li) {
      var sim = !!ativo && li.getAttribute('data-tec-id') === ativo.tec;
      li.classList.toggle('me-tec--ativo', sim);
      li.setAttribute('aria-pressed', sim ? 'true' : 'false');
    });
    if (rolar && ativo) {
      if (primeiro) primeiro.scrollIntoView({block: 'nearest', inline: 'nearest'});
      else aviso(ativo.usina ? 'Nenhuma OS desta usina na semana mostrada.' : 'Nenhuma OS de ' + ativo.nome + ' na semana mostrada.');
    }
  }
  function alternar(li) {
    var tec = li.getAttribute('data-tec-id');
    if (ativo && ativo.tec === tec) ativo = null;
    else ativo = {tec: tec, usina: li.getAttribute('data-usina-id') || '',
                  nome: ((li.querySelector('.me-tec-nome') || {}).textContent || 'o técnico').trim()};
    pintar(true);
  }
  if (lado) {
    lado.addEventListener('click', function (ev) {
      if (ev.target.closest('a')) return;             // o "percurso" e o "abrir no Mapa" seguem o link
      if (ev.target.closest('.me-tec-rondas')) return;   // abrir as rondas do técnico não é marcar as OS dele
      var li = ev.target.closest('li.me-tec');
      if (li) alternar(li);
    });
    lado.addEventListener('keydown', function (ev) {
      if (ev.key !== 'Enter' && ev.key !== ' ') return;
      var li = ev.target.closest && ev.target.closest('li.me-tec');
      if (!li || ev.target !== li) return;
      ev.preventDefault();
      alternar(li);
    });
  }
  preparar();
  if (QC) QC.aoPintar(function () { if (ativo) pintar(false); });

  // ── a coluna relida a cada 2 min, só com a aba à vista ──────────────────────────────────────────────────────
  var URL_ONDE = raiz.getAttribute('data-me-onde-url'), ultima = Date.now(), lendo = false;
  function hora() {
    var d = new Date();
    return ('0' + d.getHours()).slice(-2) + ':' + ('0' + d.getMinutes()).slice(-2);
  }
  function atualizar() {
    if (!lado || !URL_ONDE || lendo || document.visibilityState !== 'visible') return;
    lendo = true;
    fetch(URL_ONDE, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) {
      if (r.redirected && /\/entrar/.test(r.url)) throw new Error('sessão');     // o login venceu: a lista fica
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.text();
    }).then(function (html) {
      lado.innerHTML = html;
      // a hora da leitura mora no canto do cabeçalho da coluna (Levi, 01/12/2026: "muito texto pequeno solto")
      var h = lado.querySelector('[data-me-onde-hora]'), cabH = raiz.querySelector('[data-me-onde-hora-cab]');
      if (h && cabH && h.getAttribute('data-me-onde-hora')) {
        cabH.textContent = h.getAttribute('data-me-onde-hora');     // a hora pequena, numa linha (rodada 3)
        cabH.title = 'Atualizado às ' + h.getAttribute('data-me-onde-hora');
      }
      preparar();
      pintar(false);
      if (falha) { falha.hidden = true; falha.textContent = ''; }
    }).catch(function () {
      if (falha) { falha.textContent = 'não consegui atualizar agora (' + hora() + '): a lista é a de antes'; falha.hidden = false; }
    }).then(function () { ultima = Date.now(); lendo = false; });
  }
  setInterval(function () { if (Date.now() - ultima >= PASSO - 1000) atualizar(); }, PASSO);
  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState === 'visible' && Date.now() - ultima > PASSO) atualizar();
  });

  // ── o "Incluir na semana" do cartão cinza (Levi, 01/12/2026) ────────────────────────────────────────────────
  // um <button>: Enter e espaço valem sem código. Abrir leva o foco ao dia (ou ao turno, se o dia já veio de um arrasto)
  raiz.addEventListener('click', function (ev) {
    var b = ev.target.closest('[data-me-incluir]');
    if (!b) return;
    var c = b.closest('[data-pend]'), ctr = c && c.querySelector('.me-nc-ctr');
    if (!ctr) return;
    ctr.hidden = !ctr.hidden;
    b.setAttribute('aria-expanded', ctr.hidden ? 'false' : 'true');
    if (ctr.hidden) return;
    var dia = ctr.querySelector('[data-pend-dia]'), tur = ctr.querySelector('[data-pend-turno]');
    var alvo = dia && dia.value && tur ? tur : dia;
    if (alvo) alvo.focus();
  });

  // ── a OS das listas abre o card dela por cima (o mesmo do Painel) ──────────────────────────────────────────
  document.addEventListener('click', function (ev) {
    var b = ev.target.closest('.me-pagina .cr-os');
    if (!b || !window.NexusOsCard) return;
    ev.preventDefault();
    NexusOsCard.abrirFolio(b.getAttribute('data-folio'), {folio: b.getAttribute('data-folio'), status: ''});
  });

  // ── o "Pedir a um setor" ────────────────────────────────────────────────────────────────────────────────────
  var jan = document.getElementById('me-jan');
  if (!jan) return;
  var corpo = jan.querySelector('[data-me-jan-corpo]'), titulo = document.getElementById('me-jan-t'), novas = [];
  function montar() {
    if (window.nexusConversa) window.nexusConversa(corpo);
    novas = [];
    corpo.querySelectorAll('[data-pu-dm-nova], [data-me-dm-nova]').forEach(function (f) {
      if (window.NexusDemandaNova) novas.push({f: f, n: window.NexusDemandaNova(f)});
    });
    // quem recebe vem com a aba à vista (a do alto não tem abas; a da usina abre na Pedir)
    novas.forEach(function (x) { if (!x.f.closest('[hidden]')) x.n.carregarPessoas(); });
  }
  // a janela pré-carregada (rodada 4): pedida ao passar o mouse (depois de um instante, para o mouse que só cruza a
  // lista não pedir todas) ou ao focar a seta; vale `PRE_VALIDADE` e serve UMA vez (o `novo_id` do formulário)
  var PRE_VALIDADE = 60000, PRE_ESPERA = 120, pre = {}, preT = null;
  function buscar(url, opcoes) {
    return fetch(url, Object.assign({credentials: 'same-origin'}, opcoes || {})).then(function (r) {
      if (r.redirected && /\/entrar/.test(r.url)) return {sessao: true};     // a sessão do Nexus caiu
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.text().then(function (html) { return {html: html}; });
    });
  }
  function preCarregar(url) {
    var x = pre[url];
    if (x && Date.now() - x.t < PRE_VALIDADE) return;
    var p = buscar(url);
    p.catch(function () { if (pre[url] && pre[url].p === p) delete pre[url]; });     // a que falhou não fica guardada
    pre[url] = {t: Date.now(), p: p};
  }
  function usarPre(url) {
    var x = pre[url];
    delete pre[url];                    // uma vez só: a próxima abertura pede outra (outro `novo_id`)
    return x && Date.now() - x.t < PRE_VALIDADE ? x.p : null;
  }
  // o mouseenter/mouseleave não sobem: a página os ouve na captura, e só os da própria seta valem (o do ícone dentro
  // dela, ao passar do ícone para a borda do botão, cancelaria o pedido com o mouse ainda na seta)
  raiz.addEventListener('mouseenter', function (ev) {
    var b = ev.target;
    if (!b.matches || !b.matches('[data-me-jan]') || b.disabled) return;
    clearTimeout(preT);
    preT = setTimeout(function () { preCarregar(b.getAttribute('data-me-jan')); }, PRE_ESPERA);
  }, true);
  raiz.addEventListener('mouseleave', function (ev) {
    if (ev.target.matches && ev.target.matches('[data-me-jan]')) clearTimeout(preT);
  }, true);
  raiz.addEventListener('focusin', function (ev) {
    var b = ev.target.closest && ev.target.closest('[data-me-jan]');
    if (b && !b.disabled) preCarregar(b.getAttribute('data-me-jan'));
  });
  function carregar(url, opcoes, pronta) {
    corpo.setAttribute('aria-busy', 'true');
    return (pronta || buscar(url, opcoes)).then(function (r) {
      if (r.sessao) { location.reload(); return null; }
      return r.html;
    }).then(function (html) {
      if (html === null) return;
      corpo.innerHTML = html;
      montar();
    }).catch(function (e) {
      corpo.innerHTML = '<div class="cn-erro" role="alert"><b>Não consegui abrir agora (' + esc(e.message) + ').</b> Feche e tente de novo.</div>';
    }).then(function () { corpo.removeAttribute('aria-busy'); });
  }
  function abrir(url, rotulo) {
    titulo.textContent = rotulo || 'Pedir a um setor';
    corpo.innerHTML = '<p class="mudo pu-jan-carregando">Carregando…</p>';
    if (!jan.open) jan.showModal();
    carregar(url, null, usarPre(url));
  }
  raiz.addEventListener('click', function (ev) {
    var b = ev.target.closest('[data-me-jan], [data-me-pedir]');
    if (!b || b.disabled) return;
    ev.preventDefault();
    if (b.hasAttribute('data-me-jan')) abrir(b.getAttribute('data-me-jan'), b.getAttribute('data-me-jan-t'));
    else abrir(b.getAttribute('data-me-pedir'), 'Pedir a um setor · Nova demanda');
  });
  jan.addEventListener('submit', function (ev) {
    var f = ev.target;
    // só os formulários da janela da usina vão por trás (a resposta é a janela de novo); a Nova demanda do alto vai do
    // jeito de sempre e volta para esta página com o aviso
    if (!f || !f.closest('[data-pu-cv]') || String(f.getAttribute('method') || '').toLowerCase() !== 'post'
        || ev.defaultPrevented) return;
    ev.preventDefault();
    var dados = new FormData(f);
    if (ev.submitter && ev.submitter.name) dados.append(ev.submitter.name, ev.submitter.value);
    f.querySelectorAll('button[type="submit"]').forEach(function (b) { b.disabled = true; });
    carregar(f.action, {method: 'POST', body: dados});
  });
  // o clique no véu fecha a janela, e SÓ o clique que começa E termina fora da caixa dela (01/12/2026). O `ev.target ===
  // jan` sozinho também é o clique no respiro da própria caixa e o soltar de um arrasto que começou dentro dela (escolher
  // a opção de uma lista digitável, selecionar um texto e soltar fora): a janela fechava no meio do formulário. O começo
  // é ouvido na captura do documento, para todo clique trocar o valor (o que começa fora da janela também)
  var comecouFora = false;
  function foraDaCaixa(ev) {
    var r = jan.getBoundingClientRect();
    return ev.clientX < r.left || ev.clientX > r.right || ev.clientY < r.top || ev.clientY > r.bottom;
  }
  document.addEventListener('pointerdown', function (ev) {
    comecouFora = jan.open && ev.target === jan && foraDaCaixa(ev);
  }, true);
  jan.addEventListener('click', function (ev) {
    if (ev.target === jan) {
      var fecha = comecouFora && foraDaCaixa(ev);
      comecouFora = false;
      if (fecha) jan.close();
      return;
    }
    if (ev.target.closest('[data-me-jan-fechar]')) { jan.close(); return; }
    var s = ev.target.closest('[data-pu-seg]');                  // as abas da janela da usina trocam sem pedido
    if (!s) return;
    var k = s.getAttribute('data-pu-seg');
    corpo.querySelectorAll('[data-pu-seg]').forEach(function (b) { b.setAttribute('aria-selected', b === s ? 'true' : 'false'); });
    corpo.querySelectorAll('[data-pu-seg-painel]').forEach(function (p) { p.hidden = p.getAttribute('data-pu-seg-painel') !== k; });
    if (k === 'pedir') novas.forEach(function (x) { x.n.carregarPessoas(); });
  });
  jan.addEventListener('close', function () { corpo.innerHTML = ''; novas = []; });
})();
