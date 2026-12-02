/* Minha equipe: as Anotações do responsável, a barra de filtros compacta (01/12/2026) e os avisos da página (02/12/2026)
   (campo/_minha_equipe_notas.html, campo/_minha_equipe_notas_cartao.html, campo/_minha_equipe_notas_lembrete.html; o
   livro e as rotas em campo/anotacoes_responsavel.py e torres/campo/minha_equipe_notas.py). Arquivo próprio: o
   minha-equipe.js muda em paralelo.

   - a barra de filtros (Levi: "a gente deixa pequenininho, para ficar no mesmo estilo do histórico de OS Creator"): o
     painel Filtros é um <details>; aqui ele fecha com Esc e com o clique fora (o modelo do Histórico de OS);
   - o botão "Anotações do responsável" abre o formulário (Levi: "ele seleciona [...] a usina primeiro, e a equipe ele pode
     mudar [...] ele bota um tema e uma anotação, e o dia e o turno"): escolher a usina PREENCHE a equipe com a do cadastro
     (o mapa `mn-usina-equipe`), que segue editável;
   - a anotação clicada (o cartão no topo da coluna do dia, no kanban, ou o lembrete) abre no bloco de notas, com o
     Editar e o Excluir para quem pode (Levi, 02/12/2026: "o cara pode ir lá e ver e excluir se quiser");
   - o histórico vem da rota ao abrir a janela;
   - o lembrete (Levi: "quando [...] ele estiver nesse turno [...] vai aparecer [...] um lembrete para ele [...] E aí depois
     se perde"): a cada minuto o navegador confere o turno de agora no horário de Brasília (UTC-3: o Brasil não tem horário
     de verão desde 2019) pela régua que o servidor manda (a do Quadro do PCM), e acende ou apaga o espaço do cabeçalho
     sem pedir nada ao servidor; o cartão da nota do turno de agora fica destacado no kanban;
   - os avisos de sucesso somem sozinhos e o de erro fecha no × (abaixo, "os avisos da página").
   Só textContent: o texto da anotação nunca vira HTML. */
(function () {
  'use strict';
  var raiz = document.querySelector('[data-me]');
  if (!raiz) return;

  // ── a barra de filtros: o painel fecha com Esc e com o clique fora ─────────────────────────────────────────────
  var fs = raiz.querySelector('[data-me-fs]');
  function listaAberta() { return !!document.querySelector('.ls-menu:not([hidden])'); }
  if (fs) {
    document.addEventListener('click', function (ev) {
      var menu = document.getElementById('ls-menu');
      if (fs.open && !fs.contains(ev.target) && !(menu && menu.contains(ev.target))) fs.open = false;
    });
    document.addEventListener('keydown', function (ev) {
      if (ev.key !== 'Escape' || !fs.open || listaAberta()) return;
      fs.open = false;
      var s = fs.querySelector('summary');
      if (s) s.focus();
    });
  }

  // ── os avisos da página (Levi, 02/12/2026: "depois de excluir a anotação, apareceu a anotação excluída, e aí ficou lá,
  //    não sumiu essa notificação. Bora tomar cuidado para não deixar muita coisa ocupando espaço à toa") ─────────────
  // Um lugar só para todos os avisos de SUCESSO da Minha equipe (o `data-me-some`: o da anotação, o Gravar da fila, a
  // Nova demanda e o "Voltar para a programação"): saem sozinhos em ~4 s e o espaço volta. Sem animação (o Windows dele
  // tem o movimento reduzido): o aviso só sai. Com o mouse em cima ou o foco dentro (o link "Ver nas observações da
  // semana" do Gravar), ele espera a pessoa sair. O de ERRO fica, porque precisa ser lido, e fecha no × (`data-me-aviso-x`).
  // O parâmetro do endereço que trouxe o aviso (`data-me-url`: o `?ok=` da Nova demanda, o `feito`/`n`/`commit` do Gravar)
  // sai com o replaceState, para recarregar não trazer o aviso de volta; o do erro, quando o × o fecha.
  var SOME_MS = 4000;
  function daUrl(av) { return (av.getAttribute('data-me-url') || '').split(/\s+/).filter(Boolean); }
  function tirarDaUrl(nomes) {
    if (!nomes.length || !window.history || !history.replaceState || !window.URL) return;
    var u = new URL(location.href), mudou = false;
    nomes.forEach(function (k) { if (u.searchParams.has(k)) { u.searchParams.delete(k); mudou = true; } });
    if (mudou) history.replaceState(history.state, '', u.pathname + u.search + u.hash);
  }
  function tirarAviso(av) { if (av.parentNode) av.parentNode.removeChild(av); }
  var tirarDoEndereco = [];
  raiz.querySelectorAll('[data-me-some]').forEach(function (av) {
    tirarDoEndereco = tirarDoEndereco.concat(daUrl(av));
    var venceu = false;
    function emUso() { return av.matches(':hover') || av.contains(document.activeElement); }
    setTimeout(function () { venceu = true; if (!emUso()) tirarAviso(av); }, SOME_MS);
    av.addEventListener('mouseleave', function () { if (venceu && !av.contains(document.activeElement)) tirarAviso(av); });
    av.addEventListener('focusout', function (ev) {
      if (venceu && !av.contains(ev.relatedTarget) && !av.matches(':hover')) tirarAviso(av);
    });
  });
  tirarDaUrl(tirarDoEndereco);
  raiz.addEventListener('click', function (ev) {
    var x = ev.target.closest('[data-me-aviso-x]'), av = x && x.closest('.pcm-aviso');
    if (!av) return;
    tirarDaUrl(daUrl(av));
    tirarAviso(av);
  });

  // ── o dado das anotações ──────────────────────────────────────────────────────────────────────────────────────
  function json(id, padrao) {
    var no = document.getElementById(id);
    try { return no ? JSON.parse(no.textContent || 'null') || padrao : padrao; } catch (e) { return padrao; }
  }
  var dados = json('mn-dados', {notas: [], regua: []});
  var porId = {};
  (dados.notas || []).forEach(function (n) { porId[n.id] = n; });
  var mapaEquipe = json('mn-usina-equipe', {});

  function semAcento(s) {
    return window.ListaSugestoes ? window.ListaSugestoes.sem(s) : String(s || '').toLowerCase().replace(/\s+/g, ' ').trim();
  }

  // a lista de sugestões mora no body; com a janela modal aberta, o resto da página fica inerte e a lista ficaria atrás
  // dela. Enquanto a janela está aberta, a lista vai para dentro dela (e volta ao fechar)
  function levarLista(jan) {
    var menu = document.getElementById('ls-menu');
    if (menu && menu.parentNode !== jan) jan.appendChild(menu);
  }
  function devolverLista() {
    var menu = document.getElementById('ls-menu');
    if (menu && menu.parentNode !== document.body) document.body.appendChild(menu);
  }
  function abrirJanela(jan) {
    if (!jan) return;
    if (!jan.open) jan.showModal();
  }
  // o clique no véu fecha a janela: só o que COMEÇA e termina fora da caixa dela. Prova headless de 01/12/2026: escolher a
  // usina na lista (o mousedown na opção, que some na hora) e soltar sobre o campo de baixo dava um `click` com o alvo na
  // própria <dialog> (o ancestral comum), e o `ev.target === jan` sozinho fechava o formulário no meio
  function foraDaCaixa(jan, ev) {
    var r = jan.getBoundingClientRect();
    return ev.clientX < r.left || ev.clientX > r.right || ev.clientY < r.top || ev.clientY > r.bottom;
  }
  ['mn-bloco', 'mn-form', 'mn-hist'].forEach(function (id) {
    var jan = document.getElementById(id), noVeu = false;
    if (!jan) return;
    jan.addEventListener('mousedown', function (ev) { noVeu = ev.target === jan && foraDaCaixa(jan, ev); });
    jan.addEventListener('click', function (ev) {
      if (noVeu && ev.target === jan && foraDaCaixa(jan, ev)) jan.close();
      noVeu = false;
    });
    jan.addEventListener('close', devolverLista);
  });

  // ── o bloco de notas ──────────────────────────────────────────────────────────────────────────────────────────
  var bloco = document.getElementById('mn-bloco'), atual = null;
  function campoB(nome) { return bloco ? bloco.querySelector('[data-mn-b="' + nome + '"]') : null; }
  function abrirNota(id) {
    var n = porId[id];
    if (!n || !bloco) return;
    atual = n;
    campoB('titulo').textContent = n.titulo;
    campoB('meta').textContent = [n.usina, n.equipe, n.dia_txt + ' · ' + n.turno_rot].filter(Boolean).join(' · ');
    campoB('anotacao').textContent = n.anotacao || '';
    campoB('quem').textContent = 'Escrita por ' + n.autor + (n.criada_txt ? ' em ' + n.criada_txt : '');
    campoB('editada').textContent = n.editada_txt || '';
    var acoes = bloco.querySelector('[data-mn-b-acoes]');
    if (acoes) acoes.hidden = !n.pode;
    var x = bloco.querySelector('[data-mn-x-id]');
    if (x) x.value = n.id;
    abrirJanela(bloco);
  }

  // ── o formulário ──────────────────────────────────────────────────────────────────────────────────────────────
  var jan = document.getElementById('mn-form');
  var form = jan && jan.querySelector('[data-mn-form]');
  function f(nome) { return form ? form.querySelector('[data-mn-f-' + nome + ']') : null; }
  function marcarTurno(cod) {
    if (!form) return;
    form.querySelectorAll('input[name="turno"]').forEach(function (r) { r.checked = r.value === cod; });
  }
  function abrirForm(n) {
    if (!jan || !form) return;
    var titulo = jan.querySelector('[data-mn-jan-titulo]');
    if (titulo) titulo.textContent = n ? 'Editar anotação' : 'Nova anotação do responsável';
    f('id').value = n ? n.id : '';
    f('usina').value = n ? n.usina : '';
    f('equipe').value = n ? n.equipe : '';
    f('titulo').value = n ? n.titulo : '';
    f('anotacao').value = n ? n.anotacao : '';
    var dia = f('dia');
    dia.value = n ? n.dia : (dia.getAttribute('data-mn-hoje') || '');
    var turnos = form.querySelector('[data-mn-turno-agora]');
    marcarTurno(n ? n.turno : (turnos ? turnos.getAttribute('data-mn-turno-agora') : ''));
    levarLista(jan);
    abrirJanela(jan);
    var alvo = n ? f('titulo') : f('usina');
    if (alvo && !alvo.disabled) alvo.focus();
  }
  // escolher a usina preenche a equipe com a da usina no cadastro (Levi: "a equipe ele pode mudar"): a escolha na lista
  // chega como `input` sem `inputType` (o lista-sugestoes.js manda o evento); o digitado que bate com uma usina, ao sair
  // do campo (`change`)
  function equipeDaUsina(texto) {
    var t = semAcento(texto);
    for (var u in mapaEquipe) if (Object.prototype.hasOwnProperty.call(mapaEquipe, u) && semAcento(u) === t) return {usina: u, equipe: mapaEquipe[u]};
    return null;
  }
  var campoUsina = f('usina');
  if (campoUsina) {
    var preencher = function () {
      var achada = equipeDaUsina(campoUsina.value);
      if (!achada) return;
      campoUsina.value = achada.usina;
      f('equipe').value = achada.equipe || '';
    };
    campoUsina.addEventListener('input', function (ev) { if (!ev.inputType) preencher(); });
    campoUsina.addEventListener('change', preencher);
  }

  // ── o histórico ───────────────────────────────────────────────────────────────────────────────────────────────
  var hist = document.getElementById('mn-hist');
  function abrirHistorico() {
    if (!hist) return;
    var corpo = hist.querySelector('[data-mn-hist-corpo]'), url = hist.getAttribute('data-mn-hist-url');
    corpo.textContent = '';
    var carregando = document.createElement('p');
    carregando.className = 'me-vazio';
    carregando.textContent = 'Carregando…';
    corpo.appendChild(carregando);
    [bloco, jan].forEach(function (j) { if (j && j.open) j.close(); });
    abrirJanela(hist);
    fetch(url, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) {
      if (r.redirected && /\/entrar/.test(r.url)) { location.reload(); return null; }   // a sessão do Nexus caiu
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.text();
    }).then(function (html) {
      if (html !== null) corpo.innerHTML = html;          // o pedaço do servidor (o Jinja escapa o texto da anotação)
    }).catch(function (e) {
      corpo.textContent = '';
      var p = document.createElement('p');
      p.className = 'me-falha';
      p.setAttribute('role', 'alert');
      p.textContent = 'Não consegui abrir o histórico agora (' + e.message + '). Feche e tente de novo.';
      corpo.appendChild(p);
    });
  }

  // ── os cliques ────────────────────────────────────────────────────────────────────────────────────────────────
  raiz.addEventListener('click', function (ev) {
    var b = ev.target.closest('[data-mn-abrir], [data-mn-novo], [data-mn-editar], [data-mn-historico], [data-mn-fechar]');
    if (!b) return;
    if (b.hasAttribute('data-mn-abrir')) { ev.preventDefault(); abrirNota(b.getAttribute('data-mn-abrir')); return; }
    if (b.hasAttribute('data-mn-novo')) { ev.preventDefault(); abrirForm(null); return; }
    if (b.hasAttribute('data-mn-editar')) { ev.preventDefault(); if (bloco) bloco.close(); abrirForm(atual); return; }
    if (b.hasAttribute('data-mn-historico')) { ev.preventDefault(); abrirHistorico(); return; }
    var j = b.closest('dialog');
    if (j) j.close();
  });

  // ── o lembrete do turno ───────────────────────────────────────────────────────────────────────────────────────
  var lembrete = raiz.querySelector('[data-mn-lembrete]');
  function doisDig(v) { return ('0' + v).slice(-2); }
  function turnoAgora() {
    var b = new Date(Date.now() - 3 * 3600 * 1000);        // o relógio de Brasília lido pelos campos UTC
    var m = b.getUTCHours() * 60 + b.getUTCMinutes();
    var dia = new Date(Date.UTC(b.getUTCFullYear(), b.getUTCMonth(), b.getUTCDate()));
    var regua = dados.regua || [];
    for (var i = 0; i < regua.length; i++) {
      var cod = regua[i][0], ini = regua[i][1], fim = regua[i][2];
      var dentro = ini < fim ? (m >= ini && m < fim) : (m >= ini || m < fim);
      if (!dentro) continue;
      // a noite passa da meia-noite: depois dela, ainda é a noite do dia anterior
      if (ini > fim && m < fim) dia = new Date(dia.getTime() - 86400000);
      return {dia: dia.getUTCFullYear() + '-' + doisDig(dia.getUTCMonth() + 1) + '-' + doisDig(dia.getUTCDate()), turno: cod};
    }
    return null;
  }
  function el(tag, classe, texto) {
    var e = document.createElement(tag);
    if (classe) e.className = classe;
    if (texto) e.textContent = texto;
    return e;
  }
  function desenharLembrete() {
    var t = turnoAgora();
    var agora = t ? (dados.notas || []).filter(function (n) { return n.dia === t.dia && n.turno === t.turno; }) : [];
    var ids = {};
    agora.forEach(function (n) { ids[n.id] = true; });
    raiz.querySelectorAll('.mn-cartao[data-mn-abrir]').forEach(function (c) {
      c.classList.toggle('mn-cartao--agora', !!ids[c.getAttribute('data-mn-abrir')]);
    });
    if (!lembrete) return;
    lembrete.textContent = '';
    lembrete.hidden = !agora.length;
    if (!agora.length) return;
    var n = agora[0], b = el('button', 'mn-lem');
    b.type = 'button';
    b.setAttribute('data-mn-abrir', n.id);
    b.title = 'Abrir a anotação';
    var ico = el('i', 'ph ph-bell-ringing');
    ico.setAttribute('aria-hidden', 'true');
    b.appendChild(ico);
    var txt = el('span', 'mn-lem-txt');
    txt.appendChild(el('span', 'mn-lem-rot', 'Lembrete · ' + n.turno_rot));
    txt.appendChild(el('b', 'mn-lem-t', n.titulo));
    txt.appendChild(el('span', 'mn-lem-us', [n.usina, n.equipe].filter(Boolean).join(' · ')));
    b.appendChild(txt);
    if (agora.length > 1) {
      var mais = el('span', 'mn-lem-mais', '+' + (agora.length - 1));
      mais.title = 'Mais ' + (agora.length - 1) + ' neste turno';
      b.appendChild(mais);
    }
    lembrete.appendChild(b);
  }
  desenharLembrete();
  setInterval(desenharLembrete, 60000);
  document.addEventListener('visibilitychange', function () { if (document.visibilityState === 'visible') desenharLembrete(); });
})();
