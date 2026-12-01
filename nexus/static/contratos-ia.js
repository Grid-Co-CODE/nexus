/* A Nexus IA dos contratos na página Comando › Contratos (30/11/2026).

   Levi: "a gente pode fazer estilo os bancos, né? Eles botam no canto inferior direito um chatzinho. Aí a gente pode
   colocar a figura de um robô e vai ter como se esse robô estivesse mandando mensagem. Pergunte sobre o contrato. [...]
   clica, vai abrir uma caixa de texto [...] Uma barra lateral. E já pode ter perguntas prontas".

   O botão do canto abre a barra lateral; a barra pede o pedaço da caixa (`/t/comando/contratos/ia?cliente=`) com o
   contrato aberto na página (o `#/c/<cliente>` do contratos.js) ou, fora de um contrato, "Todos os contratos". A
   pergunta, as respostas, as ações e a Nova demanda são do comando/ia.js (o mesmo do prontuário). Trocar o contrato na
   barra recomeça a conversa (é outro documento). A conversa fica guardada ao fechar a barra. */
(function () {
  'use strict';
  var raiz = document.querySelector('[data-cia]');
  if (!raiz) return;
  var painel = raiz.querySelector('[data-cia-painel]'), corpo = raiz.querySelector('[data-cia-corpo]');
  var chama = raiz.querySelector('[data-cia-abrir]'), url = raiz.getAttribute('data-cia-url');
  var atual = null, pedido = 0;
  var card = raiz.querySelector('[data-cia-doc]'), pdfBase = raiz.getAttribute('data-cia-pdf');
  var listas = {};

  function doContratoAberto() {
    var m = (location.hash || '').match(/^#\/c\/([^/?]+)/);
    try { return m ? decodeURIComponent(m[1]) : 'todos'; } catch (e) { return 'todos'; }
  }
  function carregar(cliente) {
    var meu = ++pedido;
    atual = cliente;
    corpo.innerHTML = '<p class="mudo cia-lendo"><i class="ph ph-circle-notch" aria-hidden="true"></i> Lendo o contrato…</p>';
    fetch(url + '?cliente=' + encodeURIComponent(cliente), {credentials: 'same-origin', headers: {'Accept': 'text/html'}})
      .then(function (r) { return r.text().then(function (t) { return {ok: r.ok, status: r.status, t: t}; }); })
      .then(function (x) {
        if (meu !== pedido) return;
        if (!x.ok && x.status === 403) {
          corpo.innerHTML = '<p class="ia-r-erro">A Nexus IA dos contratos é do administrador e do Supervisor de Contrato.</p>';
          return;
        }
        corpo.innerHTML = x.t;
        var c = corpo.querySelector('[data-ia-pergunta]');
        if (c && !c.disabled) c.focus();
      })
      .catch(function () {
        if (meu === pedido) corpo.innerHTML = '<p class="ia-r-erro">Sem conexão: feche e abra de novo.</p>';
      });
  }
  function abrir(sim) {
    painel.hidden = !sim;
    chama.setAttribute('aria-expanded', sim ? 'true' : 'false');
    raiz.classList.toggle('cia--aberta', sim);
    if (!sim) { fecharDoc(); chama.focus(); return; }
    var c = doContratoAberto();
    // a conversa aberta fica; a barra vazia segue o contrato que a página mostra agora
    if (atual === null || (atual !== c && !corpo.querySelector('[data-ia-turno]'))) carregar(c);
    else {
      var campo = corpo.querySelector('[data-ia-pergunta]');
      if (campo && !campo.disabled) campo.focus();
    }
  }
  // o robô "digitando" e depois a mensagem (o balão chega aos 0,6 s; a frase troca os pontinhos aos 2,2 s)
  setTimeout(function () { raiz.classList.add('cia--falou'); }, 2200);
  chama.addEventListener('click', function () { abrir(painel.hidden); });
  raiz.addEventListener('click', function (ev) {
    if (ev.target.closest('[data-cia-fechar]')) abrir(false);
  });
  raiz.addEventListener('change', function (ev) {
    var s = ev.target.closest('[data-cia-cliente]');
    if (s) carregar(s.value);
  });
  document.addEventListener('keydown', function (ev) {
    if (ev.key !== 'Escape' || painel.hidden || document.querySelector('dialog[open]')) return;
    if (ev.target.closest && ev.target.closest('[data-ia-demanda]')) return;     // o Esc da Nova demanda é dela
    if (card && !card.hidden) { fecharDoc(); return; }                           // o 1º Esc fecha o contrato; o 2º, a barra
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
