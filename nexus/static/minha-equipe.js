/* Minha equipe (Usinas 360° › Visão do responsável, 30/11/2026; campo/minha_equipe.html). O kanban, a janela da tarefa,
   a fila e o arrastar são os do Quadro (pcm-quadro.js); aqui fica só o que é desta página:

   - os filtros de equipe (Levi, 30/11/2026: "a pessoa pode filtrar por equipe") e de usina (Levi, 01/12/2026: "eu quero
     um filtro para a usina, com a lista no estilo grid"): a lista digitável do Nexus (lista-sugestoes.js,
     data-lista="me-equipes" e "me-usinas"), "Todas as ..." primeiro; escolher aplica na hora (a página volta com o
     filtro, as horas e os blocos refeitos). O que se digita e confirma com Enter vale pela lista: a igual (sem acento e
     sem caixa) ou a 1ª que começa com o texto; nenhuma, o aviso ao lado do campo;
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
     serve UMA vez: o formulário leva o `novo_id` dele, e dois envios do mesmo formulário viram uma demanda só. */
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

  // ── os filtros de equipe e de usina (o mesmo comportamento nos dois) ─────────────────────────────────────────
  function semAcento(s) {
    return window.ListaSugestoes ? window.ListaSugestoes.sem(s)
      : String(s || '').toLowerCase().replace(/\s+/g, ' ').trim();
  }
  function filtroDigitavel(f) {
    var campo = document.getElementById(f.campo), msg = raiz.querySelector(f.msg), opcoes = [];
    if (!campo) return;
    try { opcoes = JSON.parse((document.getElementById(f.lista) || {}).textContent || '[]') || []; } catch (e) { opcoes = []; }
    function resolver(texto) {
      var t = semAcento(texto);
      if (!t) return f.todas;
      for (var i = 0; i < opcoes.length; i++) if (semAcento(opcoes[i]) === t) return opcoes[i];
      var achadas = window.ListaSugestoes ? window.ListaSugestoes.filtrar(opcoes, texto) : [];
      return achadas.length ? achadas[0] : null;
    }
    function aplicar(valor) {
      var u = new URL(location.href);
      // o filtro novo e a mesma semana; o aviso do Gravar e o "mostrar todas" eram da página de antes
      [f.param, 'feito', 'n', 'commit', 'ok', 'erro', 'todos', 'pend'].forEach(function (k) { u.searchParams.delete(k); });
      if (valor && valor !== f.todas) u.searchParams.set(f.param, valor);
      if (u.href !== location.href) location.assign(u.href);
    }
    // a escolha na lista chega como `input` sem `inputType` (o lista-sugestoes.js manda o evento); o que se digita, com
    // `inputType`, só filtra a lista
    campo.addEventListener('input', function (ev) {
      if (msg) msg.textContent = '';
      if (ev.inputType) return;
      var v = resolver(campo.value);
      if (v) aplicar(v);
    });
    campo.addEventListener('keydown', function (ev) {
      if (ev.key !== 'Enter' || ev.defaultPrevented) return;    // o Enter na opção marcada já é da lista
      ev.preventDefault();
      var v = resolver(campo.value);
      if (v) aplicar(v);
      else if (msg) msg.textContent = f.nenhuma;
    });
  }
  filtroDigitavel({campo: 'me-eq', lista: 'me-equipes', msg: '[data-me-eq-msg]', param: 'equipe',
                   todas: 'Todas as equipes', nenhuma: 'Nenhuma equipe com esse nome nas usinas dele.'});
  filtroDigitavel({campo: 'me-us', lista: 'me-usinas', msg: '[data-me-us-msg]', param: 'usina',
                   todas: 'Todas as usinas', nenhuma: 'Nenhuma usina dele com esse nome.'});

  // ── o filtro de tipo do Backlog (rodada 4) ─────────────────────────────────────────────────────────────────────
  (function () {
    var bloco = raiz.querySelector('[data-me-backlog]'), campo = document.getElementById('me-tipo');
    if (!bloco || !campo) return;
    var itens = [].slice.call(bloco.querySelectorAll('li[data-tipo]')), numero = bloco.querySelector('[data-me-bk-n]');
    var unidade = numero && numero.parentNode.querySelector('.me-n-un'), msg = bloco.querySelector('[data-me-tipo-msg]');
    var vazio = bloco.querySelector('[data-me-bk-vazio]'), opcoes = [];
    var PADRAO = campo.getAttribute('data-padrao') || 'Sem administrativa e zeladoria', TODOS = 'Todos os tipos';
    try { opcoes = JSON.parse((document.getElementById('me-tipos') || {}).textContent || '[]') || []; } catch (e) { opcoes = []; }
    function resolver(texto) {
      var t = semAcento(texto);
      if (!t) return TODOS;
      for (var i = 0; i < opcoes.length; i++) if (semAcento(opcoes[i]) === t) return opcoes[i];
      var achadas = window.ListaSugestoes ? window.ListaSugestoes.filtrar(opcoes, texto) : [];
      return achadas.length ? achadas[0] : null;
    }
    function aplicar(escolha) {
      campo.value = escolha;
      var n = 0, alvo = semAcento(escolha);
      itens.forEach(function (li) {
        var ver = escolha === TODOS ? true : escolha === PADRAO ? !li.hasAttribute('data-me-adm')
          : semAcento(li.getAttribute('data-tipo')) === alvo;
        li.hidden = !ver;
        if (ver) n++;
      });
      if (numero) numero.textContent = String(n);
      if (unidade) unidade.textContent = 'OS';
      if (vazio) {
        vazio.hidden = n > 0;
        vazio.textContent = escolha === PADRAO ? 'Só administrativa e zeladoria no Backlog: escolha "Todos os tipos" para ver as '
          + itens.length + ' OS.' : 'Nenhuma OS desse tipo no Backlog.';
      }
    }
    // a escolha na lista chega como `input` sem `inputType` (o lista-sugestoes.js manda o evento); o que se digita só
    // filtra a lista, e o Enter vale pela lista (a igual sem acento e sem caixa, ou a 1ª que começa com o texto)
    campo.addEventListener('input', function (ev) {
      if (msg) msg.textContent = '';
      if (ev.inputType) return;
      var v = resolver(campo.value);
      if (v) aplicar(v);
    });
    campo.addEventListener('keydown', function (ev) {
      if (ev.key !== 'Enter' || ev.defaultPrevented) return;
      ev.preventDefault();
      var v = resolver(campo.value);
      if (v) aplicar(v);
      else if (msg) msg.textContent = 'Nenhum tipo com esse nome no Backlog.';
    });
    aplicar(PADRAO);
  })();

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
    document.querySelectorAll('.q-cartao[data-cartao]').forEach(function (c) {
      var sim = !!ativo && (ativo.usina ? c.getAttribute('data-usina-id') === ativo.usina
        : c.getAttribute('data-tec-id') === ativo.tec);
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
