/* A Visão do gestor (Usinas 360°, 30/11/2026; campo/gestor.html, a montagem em nexus/torres/campo/gestor_tela.py). O que
   é desta página, sem framework e sem animação (o Windows com movimento reduzido: nada desliza nem esmaece):

   - os filtros digitáveis (a regra de ouro do Levi, 25/11/2026: filtro SEMPRE digitável): a lista do Nexus
     (lista-sugestoes.js, data-lista); escolher na lista aplica na hora (a página volta com o filtro). O que se digita e
     confirma com Enter vale pela lista: a opção igual (sem acento e sem caixa) ou a 1ª que começa com o texto. "Todos"
     no Gestor de contrato é a carteira inteira (gestor=Todos); sem o parâmetro, o padrão (as usinas de quem entrou);
     "Todos os clientes"/"Todas as equipes" tiram o filtro;
   - o "Ofensor não mapeado" do raio-x (Levi, 30/11/2026: "o ofensor não mapeado pode aparecer de uma forma mais
     detalhada"): o 1º clique pede o pedaço da cascata da Análise da usina (a rota do ofensor, lida no clique, nunca no
     pedido da página) e o abre embaixo da linha; o 2º fecha. O pedaço que veio fica guardado na linha;
   - a semana do gráfico ("se o cara for clicar em cima, vai abrir uma barra lateral explicando direitinho"): pede a
     gaveta da semana com os filtros da tela e a abre do lado; fecha no X, no Esc e no clique fora;
   - a Gestão PCM sem cópia neste servidor (logo depois de subir): o quadro diz "carregando" e esta página tenta de novo a
     cada 15 s, trocando só os quadros que estavam carregando.

   Os endereços vêm da página (data-vg-semana, data-vg-ofensor), já com o prefixo do Nexus. Falha de rede ou da rota
   vira uma linha de texto no lugar, nunca um nada calado. */
(function () {
  'use strict';
  var raiz = document.querySelector('[data-vg]');
  if (!raiz) return;
  var ESPERA = 15000;                 // 15 s entre as tentativas do quadro que está carregando
  var TENTATIVAS = 20;                // 5 min tentando; depois, o recarregar da página

  function texto(el, msg, classe) {
    el.textContent = '';
    var p = document.createElement('p');
    p.className = classe || 'vg-aviso';
    p.setAttribute('role', 'status');
    p.textContent = msg;
    el.appendChild(p);
  }
  function pedir(url) {
    return fetch(url, {credentials: 'same-origin', headers: {'Accept': 'text/html'}}).then(function (r) {
      if (!r.ok) throw new Error('a rota respondeu ' + r.status);
      return r.text();
    });
  }
  function motivo(e) {
    return (e && e.message) ? e.message : 'a rede falhou';
  }

  // ── os filtros digitáveis ───────────────────────────────────────────────────────────────────────────────────
  var TODOS = {gestor: 'Todos', cliente: 'Todos os clientes', equipe: 'Todas as equipes'};
  function sem(s) {
    return window.ListaSugestoes ? window.ListaSugestoes.sem(s) : String(s || '').toLowerCase().replace(/\s+/g, ' ').trim();
  }
  function opcoes(campo) {
    try { return JSON.parse((document.getElementById(campo.getAttribute('data-lista')) || {}).textContent || '[]') || []; }
    catch (e) { return []; }
  }
  function resolver(campo) {
    var t = sem(campo.value), lista = opcoes(campo), nome = campo.getAttribute('data-vg-filtro');
    if (!t) return TODOS[nome];
    for (var i = 0; i < lista.length; i++) if (sem(lista[i]) === t) return lista[i];
    var achadas = window.ListaSugestoes ? window.ListaSugestoes.filtrar(lista, campo.value) : [];
    return achadas.length ? achadas[0] : null;
  }
  // o gestor de quem entrou (o padrão, pelo número da pessoa): o campo vem com o nome dele, e esse nome NÃO vai no endereço
  // (gestor=<o nome> trocaria o filtro pelo número pelo filtro pelo nome; o servidor também o tira, por garantia)
  var campoGestor = raiz.querySelector('input[data-vg-filtro="gestor"]');
  function ehPadrao(valor) {
    var p = campoGestor && campoGestor.getAttribute('data-vg-padrao');
    return !!p && sem(valor) === sem(p);
  }
  var form = raiz.querySelector('[data-vg-form]');
  if (form && campoGestor) {
    form.addEventListener('submit', function () {
      if (ehPadrao(campoGestor.value)) campoGestor.removeAttribute('name');
    });
  }
  function aplicar(nome, valor) {
    var u = new URL(location.href);
    u.searchParams.delete('recuo');                     // as setas do gráfico voltam para as últimas semanas
    if (nome === 'gestor' && ehPadrao(valor)) u.searchParams.delete('gestor');
    else if (nome === 'gestor') u.searchParams.set('gestor', valor);
    else if (valor === TODOS[nome]) u.searchParams.delete(nome);
    else u.searchParams.set(nome, valor);
    if (u.href !== location.href) location.assign(u.href);
  }
  raiz.querySelectorAll('input[data-vg-filtro]').forEach(function (campo) {
    var nome = campo.getAttribute('data-vg-filtro');
    // a escolha na lista chega como `input` sem `inputType` (o lista-sugestoes.js manda o evento); o que se digita só
    // filtra a lista
    campo.addEventListener('input', function (ev) {
      if (ev.inputType) return;
      var v = resolver(campo);
      if (v) aplicar(nome, v);
    });
    campo.addEventListener('keydown', function (ev) {
      if (ev.key !== 'Enter' || ev.defaultPrevented) return;     // o Enter numa opção marcada já é da lista
      ev.preventDefault();
      // fora da lista vale o que foi digitado (o que a lista diz: "vale o que você digitou"): a página diz que nenhuma
      // usina tem esse nome, em vez de o Enter não fazer nada
      aplicar(nome, resolver(campo) || campo.value.trim());
    });
  });

  // ── o ofensor não mapeado, embaixo da linha ─────────────────────────────────────────────────────────────────
  function ofensor(botao) {
    var alvo = document.getElementById(botao.getAttribute('aria-controls'));
    if (!alvo) return;
    if (!alvo.hidden) {                               // o 2º clique fecha
      alvo.hidden = true;
      botao.setAttribute('aria-expanded', 'false');
      return;
    }
    alvo.hidden = false;
    botao.setAttribute('aria-expanded', 'true');
    if (alvo.getAttribute('data-vg-lido') === '1') return;
    texto(alvo, 'Lendo a Análise da usina…', 'vg-carregando');
    pedir(botao.getAttribute('data-vg-ofensor')).then(function (html) {
      alvo.innerHTML = html;
      alvo.setAttribute('data-vg-lido', '1');
    }).catch(function (e) {
      // não fica guardado: fechar e abrir de novo pede outra vez
      texto(alvo, 'Não consegui abrir a Análise da usina agora (' + motivo(e) + '). Feche e abra de novo para tentar.');
    });
  }

  // ── a gaveta da semana ──────────────────────────────────────────────────────────────────────────────────────
  var camada = document.querySelector('[data-vg-camada]');
  var lugar = camada && camada.querySelector('[data-vg-gaveta]');
  var grupoAberto = null, pedidoAtual = 0;
  function urlDaSemana(w) {
    var base = raiz.getAttribute('data-vg-semana'), qs = raiz.getAttribute('data-vg-filtros') || '';
    return base + '?w=' + encodeURIComponent(w) + (qs ? '&' + qs : '');
  }
  function casca(w, msg) {
    // a gaveta enquanto a semana chega (ou quando ela não veio): o título e o Fechar de sempre
    lugar.textContent = '';
    var aside = document.createElement('aside');
    aside.className = 'vg-gaveta';
    aside.setAttribute('aria-label', 'Detalhe da ' + w);
    var cab = document.createElement('header'), div = document.createElement('div');
    var olho = document.createElement('p'), h3 = document.createElement('h3'), x = document.createElement('button');
    olho.className = 'gc-eyebrow'; olho.textContent = 'Tarefas da semana';
    h3.textContent = w.replace(/^\d{4}-/, '');
    x.type = 'button'; x.className = 'gc-btn gc-btn--fantasma'; x.setAttribute('data-vg-fechar', '');
    x.setAttribute('aria-label', 'Fechar'); x.textContent = '×';
    div.appendChild(olho); div.appendChild(h3); cab.appendChild(div); cab.appendChild(x); aside.appendChild(cab);
    var p = document.createElement('p');
    p.className = 'mudo vg-carregando'; p.setAttribute('role', 'status'); p.textContent = msg;
    aside.appendChild(p);
    lugar.appendChild(aside);
  }
  function focarFechar() {
    var x = lugar.querySelector('[data-vg-fechar]');
    if (x) x.focus();
  }
  function abrirSemana(grupo) {
    if (!camada || !lugar) return;
    var w = grupo.getAttribute('data-vg-w'), meu = ++pedidoAtual;
    if (grupoAberto) grupoAberto.classList.remove('vg-sel');
    grupoAberto = grupo;
    grupo.classList.add('vg-sel');
    casca(w, 'Lendo as tarefas da semana…');
    camada.hidden = false;
    focarFechar();
    pedir(urlDaSemana(w)).then(function (html) {
      if (meu !== pedidoAtual || camada.hidden) return;   // outra semana foi pedida, ou a gaveta fechou
      lugar.innerHTML = html;
      focarFechar();
    }).catch(function (e) {
      if (meu !== pedidoAtual || camada.hidden) return;
      casca(w, 'Não consegui abrir a semana agora (' + motivo(e) + '). Feche e clique na semana de novo.');
      focarFechar();
    });
  }
  function fecharSemana() {
    if (!camada || camada.hidden) return;
    camada.hidden = true;
    lugar.textContent = '';
    pedidoAtual++;
    if (grupoAberto) {
      grupoAberto.classList.remove('vg-sel');
      if (grupoAberto.focus) grupoAberto.focus();
      grupoAberto = null;
    }
  }

  // ── um ouvinte só para os cliques da página e da gaveta ─────────────────────────────────────────────────────
  document.addEventListener('click', function (ev) {
    var t = ev.target;
    if (!t || !t.closest) return;
    if (camada && !camada.hidden && (t.closest('[data-vg-fechar]') || t.closest('[data-vg-veu]'))) {
      ev.preventDefault();
      fecharSemana();
      return;
    }
    if (!raiz.contains(t)) return;
    var b = t.closest('[data-vg-ofensor]');
    if (b) { ev.preventDefault(); ofensor(b); return; }
    var g = t.closest('[data-vg-w]');
    if (g) { ev.preventDefault(); abrirSemana(g); }
  });
  document.addEventListener('keydown', function (ev) {
    if (ev.key === 'Escape' && camada && !camada.hidden) { ev.preventDefault(); fecharSemana(); return; }
    if (ev.key !== 'Enter' && ev.key !== ' ') return;
    var g = ev.target && ev.target.closest && ev.target.closest('[data-vg-w]');
    if (g && raiz.contains(g)) { ev.preventDefault(); abrirSemana(g); }
  });

  // ── o quadro que está carregando (a Gestão PCM sem cópia neste servidor) ───────────────────────────────────
  function tentarDeNovo(n) {
    if (!raiz.querySelector('[data-vg-carregando]')) return;
    if (n > TENTATIVAS) {
      raiz.querySelectorAll('[data-vg-carregando-txt]').forEach(function (p) {
        p.textContent = 'As tarefas da Gestão PCM ainda não chegaram a este servidor. Recarregue a página em alguns minutos.';
      });
      return;
    }
    setTimeout(function () {
      pedir(location.href).then(function (html) {
        var doc = new DOMParser().parseFromString(html, 'text/html');
        raiz.querySelectorAll('[data-vg-carregando]').forEach(function (velho) {
          var novo = velho.id ? doc.getElementById(velho.id) : null;
          if (novo) velho.replaceWith(document.importNode(novo, true));
        });
        tentarDeNovo(n + 1);
      }).catch(function (e) {
        raiz.querySelectorAll('[data-vg-carregando-txt]').forEach(function (p) {
          p.textContent = 'Não consegui ler a página de novo (' + motivo(e) + '): tento outra vez em 15 s.';
        });
        tentarDeNovo(n + 1);
      });
    }, ESPERA);
  }
  tentarDeNovo(1);
})();
