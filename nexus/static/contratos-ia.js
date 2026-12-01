/* A Nexus IA dos contratos na página Comando › Contratos (30/11/2026; a janela, 01/12/2026).

   Levi, 30/11: "estilo os bancos [...] no canto inferior direito um chatzinho [...] a figura de um robô [...] Pergunte
   sobre o contrato". Em 01/12 ele achou feia a barra lateral ("Veja como as empresas estão fazendo [...] Mais enxuta,
   não precisa ficar mostrando essa porrada de pergunta") e aprovou o mockup da janela flutuante: o balão convida uma vez
   por sessão; o robô abre a janela compacta no canto e vira o X; o cabeçalho tem o chip do contrato e o menu "⋯"; a
   conversa corre de cima para baixo, com a caixa de texto presa no pé.

   A janela pede o pedaço (`/t/comando/contratos/ia?cliente=`) com o contrato aberto na página (o `#/c/<cliente>` do
   contratos.js) ou "Todos os contratos". A pergunta, as respostas, as fontes, as ações e a Nova demanda são do
   comando/ia.js no modo chat (o mesmo do prontuário). Trocar o contrato recomeça a conversa (é outro documento); a
   conversa fica guardada ao minimizar. */
(function () {
  'use strict';
  var raiz = document.querySelector('[data-cia]');
  if (!raiz) return;
  var painel = raiz.querySelector('[data-cia-painel]'), corpo = raiz.querySelector('[data-cia-corpo]');
  var chama = raiz.querySelector('[data-cia-abrir]'), url = raiz.getAttribute('data-cia-url');
  var ico = raiz.querySelector('[data-cia-ico]'), balao = raiz.querySelector('[data-cia-balao]');
  var atual = null, pedido = 0;
  var card = raiz.querySelector('[data-cia-doc]'), pdfBase = raiz.getAttribute('data-cia-pdf');
  var listas = {};
  var BALAO = 'nexus-cia-balao';

  function doContratoAberto() {
    var m = (location.hash || '').match(/^#\/c\/([^/?]+)/);
    try { return m ? decodeURIComponent(m[1]) : 'todos'; } catch (e) { return 'todos'; }
  }
  function carregar(cliente) {
    var meu = ++pedido;
    atual = cliente;
    corpo.innerHTML = '<p class="mudo cia-lendo"><span class="ia-digita"><i></i><i></i><i></i></span> Abrindo o assistente…</p>';
    fetch(url + '?cliente=' + encodeURIComponent(cliente), {credentials: 'same-origin', headers: {'Accept': 'text/html'}})
      .then(function (r) { return r.text().then(function (t) { return {ok: r.ok, status: r.status, t: t}; }); })
      .then(function (x) {
        if (meu !== pedido) return;
        if (!x.ok && x.status === 403) {
          corpo.innerHTML = '<p class="ia-r-erro cia-lendo">O assistente de contratos é do administrador e do Supervisor de Contrato.</p>';
          return;
        }
        corpo.innerHTML = x.t;
        var c = corpo.querySelector('[data-ia-pergunta]');
        if (c && !c.disabled) c.focus();
      })
      .catch(function () {
        if (meu === pedido) corpo.innerHTML = '<p class="ia-r-erro cia-lendo">Sem conexão: minimize e abra de novo.</p>';
      });
  }
  function fecharMenu() {
    var m = corpo.querySelector('[data-cia-menu-lista]'), b = corpo.querySelector('[data-cia-menu]');
    if (m) m.hidden = true;
    if (b) b.setAttribute('aria-expanded', 'false');
  }
  function abrir(sim) {
    painel.hidden = !sim;
    chama.setAttribute('aria-expanded', sim ? 'true' : 'false');
    chama.setAttribute('aria-label', sim ? 'Minimizar o assistente de contratos' : 'Abrir o assistente de contratos');
    if (ico) ico.className = 'ph ' + (sim ? 'ph-x' : 'ph-robot');
    raiz.classList.toggle('cia--aberta', sim);
    dispensar();
    if (!sim) { fecharMenu(); fecharDoc(); chama.focus(); return; }
    var c = doContratoAberto();
    // a conversa aberta fica; a janela vazia segue o contrato que a página mostra agora
    if (atual === null || (atual !== c && !corpo.querySelector('[data-ia-turno]'))) carregar(c);
    else {
      var campo = corpo.querySelector('[data-ia-pergunta]');
      if (campo && !campo.disabled) campo.focus();
    }
  }
  // o balão convida uma vez por sessão (o X dispensa; abrir a janela também)
  function dispensar() {
    if (balao) balao.hidden = true;
    try { sessionStorage.setItem(BALAO, '1'); } catch (e) { /* sem o armazenamento, o balão volta na próxima página */ }
  }
  try {
    if (balao && !sessionStorage.getItem(BALAO)) setTimeout(function () { if (painel.hidden) balao.hidden = false; }, 1200);
  } catch (e) { /* idem */ }

  chama.addEventListener('click', function () { abrir(painel.hidden); });
  raiz.addEventListener('click', function (ev) {
    if (ev.target.closest('[data-cia-abrir-balao]')) { abrir(true); return; }
    if (ev.target.closest('[data-cia-dispensar]')) { dispensar(); return; }
    if (ev.target.closest('[data-cia-fechar]')) { abrir(false); return; }
    var mb = ev.target.closest('[data-cia-menu]');
    if (mb) {
      var m = corpo.querySelector('[data-cia-menu-lista]');
      m.hidden = !m.hidden;
      mb.setAttribute('aria-expanded', m.hidden ? 'false' : 'true');
      return;
    }
    if (ev.target.closest('[data-cia-nova]')) {
      var lp = corpo.querySelector('[data-ia-limpar]');
      if (lp) lp.click();                 // o "Limpar" do comando/ia.js: a conversa e o histórico que vai junto
      fecharMenu();
      return;
    }
    if (!ev.target.closest('[data-cia-menu-lista]')) fecharMenu();
  });
  raiz.addEventListener('change', function (ev) {
    var s = ev.target.closest('[data-cia-cliente]');
    if (s) { carregar(s.value); return; }
    var p = ev.target.closest('[data-cia-pensar]');
    if (p) {
      // o "Pensar mais" do menu marca o Pensamento da caixa (o comando/ia.js lê o [data-ia-modo] marcado)
      var alvo = corpo.querySelector('[data-ia-modo][value="' + (p.checked ? 'pensamento' : 'busca') + '"]');
      if (alvo) alvo.checked = true;
    }
  });
  document.addEventListener('keydown', function (ev) {
    if (ev.key !== 'Escape' || painel.hidden || document.querySelector('dialog[open]')) return;
    if (ev.target.closest && ev.target.closest('[data-ia-demanda]')) return;     // o Esc da Nova demanda é dela
    var m = corpo.querySelector('[data-cia-menu-lista]');
    if (m && !m.hidden) { fecharMenu(); return; }                               // o menu fecha primeiro
    if (card && !card.hidden) { fecharDoc(); return; }                           // depois o contrato; por fim a janela
    abrir(false);
  });

  // ── o contrato em PDF à esquerda (01/12/2026): a citação da resposta abre o documento na página, com o trecho marcado
  // (torres/comando/contratos_pdf.py). O PDF que ainda não está no Nexus pede o envio ali mesmo.
  var ESC = {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'};
  function esc(t) { return String(t == null ? '' : t).replace(/[&<>"']/g, function (c) { return ESC[c]; }); }
  function urlDoc(cliente, doc, sufixo) { return pdfBase + '/' + encodeURIComponent(cliente) + '/' + doc + (sufixo || ''); }
  function lista(cliente) {
    if (listas[cliente]) return Promise.resolve(listas[cliente]);
    return fetch(pdfBase + '/' + encodeURIComponent(cliente) + '/lista', {credentials: 'same-origin', headers: {'Accept': 'application/json'}})
      .then(function (r) { return r.json(); }).then(function (j) { if (j.ok) listas[cliente] = j; return j; });
  }
  function fecharDoc() {
    if (!card || card.hidden) return;
    card.hidden = true;
    card.querySelector('[data-cia-doc-corpo]').innerHTML = '';
    raiz.classList.remove('cia--doc');
  }
  function abrirDoc(c) {
    if (!card || !c.cliente) return;
    card.hidden = false;
    raiz.classList.add('cia--doc');
    var corpo = card.querySelector('[data-cia-doc-corpo]'), sub = card.querySelector('[data-cia-doc-s]');
    var tit = card.querySelector('[data-cia-doc-t]'), sel = card.querySelector('[data-cia-doc-sel]');
    var aba = card.querySelector('[data-cia-doc-aba]');
    aba.hidden = true;
    sub.textContent = 'Lendo o contrato…';
    corpo.innerHTML = '';
    lista(c.cliente).then(function (j) {
      var docs = (j && j.documentos) || [];
      if (!docs.length) { tit.textContent = 'O contrato'; sub.textContent = 'O Nexus ainda não tem a leitura do PDF deste contrato.'; return; }
      var d = docs.filter(function (x) { return x.id === c.doc; })[0] || docs[0];
      tit.textContent = d.arquivo;
      sel.innerHTML = docs.map(function (x) {
        return '<option value="' + esc(x.id) + '"' + (x.id === d.id ? ' selected' : '') + '>' + esc(x.contrato_id || x.arquivo) +
          (x.tem_pdf ? '' : ' (sem o PDF)') + '</option>';
      }).join('');
      sel.hidden = docs.length < 2;
      sel.setAttribute('data-cliente', c.cliente);
      if (!d.tem_pdf) { pedirPdf(c, d, corpo, sub); return; }
      var q = '?pagina=' + (c.pagina || 1) + (c.trecho ? '&trecho=' + encodeURIComponent(c.trecho.slice(0, 600)) : '');
      fetch(urlDoc(c.cliente, d.id, '/onde') + q, {credentials: 'same-origin', headers: {'Accept': 'application/json'}})
        .then(function (r) { return r.json(); })
        .then(function (o) {
          if (!o.ok) { sub.textContent = o.erro || 'Não consegui ler o PDF.'; return; }
          var pag = o.pagina || c.pagina || 1, onde = 'Página ' + pag + ' de ' + o.paginas + (c.rotulo ? ' · ' + c.rotulo : '');
          sub.textContent = !c.trecho ? onde : o.achou ? onde + ' · o trecho está marcado em amarelo'
            : onde + ' · não achei o trecho no texto desta página (ela pode ser imagem ou tabela): confira por ela';
          var src = urlDoc(c.cliente, d.id, '.pdf') + q + '#page=' + pag + '&view=FitH';   // a página na largura do card
          corpo.innerHTML = '<iframe class="cia-doc-pdf" title="' + esc(d.arquivo) + '" src="' + esc(src) + '"></iframe>';
          aba.href = src;
          aba.hidden = false;
        })
        .catch(function () { sub.textContent = 'Sem conexão: feche e abra de novo.'; });
    }).catch(function () { sub.textContent = 'Sem conexão: feche e abra de novo.'; });
  }
  function pedirPdf(c, d, corpo, sub) {
    sub.textContent = 'O PDF deste documento ainda não está no Nexus.';
    var j = listas[c.cliente] || {};
    corpo.innerHTML = '<div class="cia-doc-falta"><p>Para a IA mostrar o trecho no contrato, o PDF que foi lido precisa estar no Nexus.</p>' +
      '<p class="mudo">Arquivo da leitura: <b>' + esc(d.arquivo) + '</b>' + (d.paginas ? ', ' + d.paginas + ' páginas' : '') +
      '. O Nexus só aceita o PDF com o mesmo número de páginas, para a página citada ser a mesma.</p>' +
      (j.pode_enviar ? '<form class="cia-doc-envio" data-cia-doc-envio><input type="file" accept="application/pdf,.pdf" name="arquivo" required class="gc-campo">' +
        '<button type="submit" class="gc-btn gc-btn--ui gc-btn--primario"><i class="ph ph-upload-simple" aria-hidden="true"></i> Enviar o PDF</button></form>' +
        '<p class="cia-doc-msg" data-cia-doc-msg role="status" hidden></p>' : '') + '</div>';
    var f = corpo.querySelector('[data-cia-doc-envio]');
    if (!f) return;
    f.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var msg = corpo.querySelector('[data-cia-doc-msg]'), bt = f.querySelector('button');
      bt.disabled = true; msg.hidden = false; msg.className = 'cia-doc-msg mudo'; msg.textContent = 'Enviando e conferindo o PDF…';
      fetch(urlDoc(c.cliente, d.id), {method: 'POST', credentials: 'same-origin', body: new FormData(f), headers: {'Accept': 'application/json'}})
        .then(function (r) { return r.json().catch(function () { return {ok: false, erro: 'Resposta inesperada (' + r.status + ').'}; }); })
        .then(function (r) {
          if (!r.ok) { bt.disabled = false; msg.className = 'cia-doc-msg ia-r-erro'; msg.textContent = r.erro || 'Não foi gravado.'; return; }
          delete listas[c.cliente];
          abrirDoc(c);
        })
        .catch(function () { bt.disabled = false; msg.className = 'cia-doc-msg ia-r-erro'; msg.textContent = 'Sem conexão: nada foi gravado.'; });
    });
  }
  document.addEventListener('nexus:contrato-cita', function (ev) { abrirDoc(ev.detail || {}); });
  if (card) {
    card.addEventListener('click', function (ev) { if (ev.target.closest('[data-cia-doc-fechar]')) fecharDoc(); });
    card.addEventListener('change', function (ev) {
      var s = ev.target.closest('[data-cia-doc-sel]');
      if (s) abrirDoc({cliente: s.getAttribute('data-cliente'), doc: s.value, pagina: 1});
    });
  }
  raiz.addEventListener('click', function (ev) {
    var v = ev.target.closest('[data-cia-ver]');
    if (v) abrirDoc({cliente: v.getAttribute('data-cliente'), doc: null, pagina: 1});
  });
})();
