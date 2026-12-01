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
   - as OS em verificação chegam depois da página, pela rota do Painel (o pedido da página não lê o Fracttal). */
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
        cabH.textContent = 'atualizado às ' + h.getAttribute('data-me-onde-hora');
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

  // ── as OS em verificação, DEPOIS da página (revisão de 30/11/2026) ──────────────────────────────────────────
  // a lista é o pedaço da rota do Painel (`responsaveis_verificacao`) na forma desta página (`forma=lista`, com a usina
  // escolhida: `_minha_equipe_verif.html`, um item por OS; Levi, 01/12/2026: a tabela de 9 colunas "claramente não cabe"):
  // saber quem é do COS lê o pessoal do Fracttal quando a cópia de 1 h dele está fria, e o pedido da página não pode
  // esperar o Fracttal. Aqui a lista só se vê (a OS abre o card); concluir e baixar o PDF ficam no Painel
  var verif = raiz.querySelector('[data-me-verif]');
  if (verif) {
    var vCorpo = verif.querySelector('[data-me-verif-corpo]'), vN = verif.querySelector('[data-me-verif-n]');
    var pendN = raiz.querySelector('[data-me-pend-n]'), tentativas = 0;
    // a 1ª leitura vai logo (como o número do Painel; a página aberta numa aba por trás também), a nova tentativa da fila
    // ainda não lida espera a aba à vista
    var depois = function () {
      if (document.visibilityState === 'visible') { lerVerif(); return; }
      var aoVoltar = function () {
        if (document.visibilityState !== 'visible') return;
        document.removeEventListener('visibilitychange', aoVoltar);
        lerVerif();
      };
      document.addEventListener('visibilitychange', aoVoltar);
    };
    var lerVerif = function () {
      fetch(verif.getAttribute('data-me-verif-url'), {credentials: 'same-origin'}).then(function (r) {
        if (r.redirected && /\/entrar/.test(r.url)) throw new Error('sessão');
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.text();
      }).then(function (html) {
        vCorpo.innerHTML = html;
        // o cabeçalho do pedaço (o nome do responsável) já está na página: fica a frase dele ("N esperando concluir ·
        // fila do Fracttal lida às ...")
        var cab = vCorpo.querySelector('.cr-jan-cab'), frase = cab && cab.querySelector('.mudo');
        var n = vCorpo.querySelectorAll('[data-pv-wo]').length, lendo = !!vCorpo.querySelector('.cn-erro');
        if (cab) cab.remove();
        vN.textContent = lendo ? '· a fila ainda está sendo lida neste servidor'
          : '· ' + (frase ? frase.textContent : n + ' esperando concluir');
        if (pendN) pendN.textContent = String((+pendN.getAttribute('data-me-pend-n') || 0) + n);
        if (lendo && ++tentativas < 10) setTimeout(depois, 30000);        // como no Painel: a fila chega em minutos
      }).catch(function () { vN.textContent = '· não consegui ler a fila agora'; });
    };
    lerVerif();
    vCorpo.addEventListener('click', function (ev) {
      var b = ev.target.closest('[data-pv-os]'), item = b && b.closest('[data-pv-wo]');
      if (!item || !window.NexusOsCard) return;
      ev.preventDefault();
      NexusOsCard.abrir(item.getAttribute('data-pv-wo'), {status: 'Em Verificação', folio: item.getAttribute('data-pv-folio')});
    });
  }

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
  function carregar(url, opcoes) {
    corpo.setAttribute('aria-busy', 'true');
    return fetch(url, Object.assign({credentials: 'same-origin'}, opcoes || {})).then(function (r) {
      if (r.redirected && /\/entrar/.test(r.url)) { location.reload(); return null; }     // a sessão do Nexus caiu
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.text();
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
    carregar(url);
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
  jan.addEventListener('click', function (ev) {
    if (ev.target === jan) { jan.close(); return; }              // o clique no véu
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
