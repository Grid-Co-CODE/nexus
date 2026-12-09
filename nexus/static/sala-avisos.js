// Os avisos do TEMPO REAL da Sala de controle (08/12/2026, `performance/sala_avisos.py`). Levi: "conforme fosse vendo [...]
// só ia aparecendo as novas. E eu queria que aparecesse no canto inferior direito um pop-up dizendo qual foi a ocorrência de
// tempo real que deu, tal tracker parou [...] para a gente poder tratar o mais rápido possível". Duas coisas:
// (1) abrir o sino marca como visto até o aviso mais novo que ele mostra, e o número desce na hora;
// (2) o pop-up: a cada minuto, só na aba que está à vista, pergunta ao Nexus os avisos de "parou" depois do último que este
//     navegador já mostrou. Some em 10 s (escolha do Levi; o mouse ou o foco em cima seguram); a volta fica só no sino.
//     O último mostrado fica no localStorage: a outra aba do mesmo navegador não repete o aviso.
(function () {
  'use strict';
  var pilha = document.getElementById('tr-pilha');
  if (!pilha || !window.fetch || !window.FormData) return;
  var URL_ = pilha.getAttribute('data-url'), VISTO = pilha.getAttribute('data-visto'), RAIZ = pilha.getAttribute('data-raiz') || '';
  var CHAVE = 'nexus.sala.avisos.ultimo', PASSO = 60000, DURA = 10000, MAX = 3;
  var seqPagina = parseInt(pilha.getAttribute('data-seq'), 10) || 0;

  function lerUlt() {
    try { var v = parseInt(localStorage.getItem(CHAVE), 10); return isNaN(v) ? null : v; } catch (e) { return null; }
  }
  function gravarUlt(n) {
    try { if ((lerUlt() || 0) < n) localStorage.setItem(CHAVE, String(n)); } catch (e) { /* sem armazenamento: só esta aba */ }
  }
  var ultimo = lerUlt();
  if (ultimo === null) { ultimo = seqPagina; gravarUlt(seqPagina); }      // 1ª vez neste navegador: começa do mais novo
  window.addEventListener('storage', function (ev) {
    if (ev.key !== CHAVE) return;
    var v = parseInt(ev.newValue, 10);
    if (!isNaN(v) && v > ultimo) ultimo = v;
  });

  // (1) o sino abriu: visto até o mais novo que ele mostra. Os que chegaram pelo pop-up depois da página aberta seguem no
  // número (`extra`) e aparecem no sino na próxima página.
  var det = document.querySelector('.sino-topo.sino-dem[data-tr-seq]');
  var extra = 0;
  function numero(k) {
    if (!det) return;
    var bt = det.querySelector('.sino-bt'), b = det.querySelector('.sino-n');
    var n = Math.max(0, (b ? parseInt(b.textContent, 10) || 0 : 0) + k);
    if (n && !b && bt) {
      b = document.createElement('b'); b.className = 'sino-n sino-n--dem';
      var dica = bt.querySelector('.sino-dica');
      bt.insertBefore(b, dica);
    }
    if (b) { if (n) b.textContent = n; else b.remove(); }
    if (bt) bt.setAttribute('aria-label', (bt.getAttribute('data-rotulo') || 'Notificações') + ': ' + n);
  }
  // O que chegou pelo pop-up depois da página aberta não está na lista do sino: em vez de deixar o número sem nada que o
  // explique (achado na bancada de 09/12: o sino aberto seguia com 5), a 1ª linha diz quantos são e leva a página de novo.
  function linhaNovos() {
    var velha = det.querySelector('.tr-novos'), caixa = det.querySelector('.sino-caixa');
    if (!extra || !caixa) { if (velha) velha.remove(); return; }
    var lista = caixa.querySelector('.nt-lista');
    if (!lista) {
      lista = document.createElement('ul'); lista.className = 'nt-lista';
      var vazio = caixa.querySelector('.nt-vazio');
      if (vazio) caixa.replaceChild(lista, vazio); else caixa.insertBefore(lista, caixa.querySelector('.nt-pe'));
    }
    var li = velha || document.createElement('li'); li.className = 'nt-mais tr-novos'; li.textContent = '';
    var a = document.createElement('a'); a.href = location.href;
    a.textContent = extra + (extra === 1 ? ' aviso novo' : ' avisos novos') + ' do tempo real depois que a página abriu: atualize para ver';
    li.appendChild(a); lista.insertBefore(li, lista.firstChild);
  }
  if (det) det.addEventListener('toggle', function () {
    if (!det.open) return;
    linhaNovos();
    var n = parseInt(det.getAttribute('data-tr-n'), 10) || 0, seq = det.getAttribute('data-tr-seq');
    if (!n || !seq) return;
    det.setAttribute('data-tr-n', '0');
    var f = new FormData(); f.append('ate', seq);
    fetch(VISTO, {method: 'POST', body: f, credentials: 'same-origin', keepalive: true, headers: {'Accept': 'application/json'}})
      .catch(function () { /* sem rede: o sino volta com eles na próxima página */ });
    numero(-n);
  });

  // (2) o pop-up
  function fechar(el) {
    if (!el || el.classList.contains('sai')) return;
    el.classList.add('sai');
    setTimeout(function () { el.remove(); if (!pilha.querySelector('.tr-pop')) { var m = pilha.querySelector('.tr-mais'); if (m) m.remove(); mais = 0; pilha.hidden = true; } }, 220);
  }
  function relogio(el) {
    var t = setTimeout(function () { fechar(el); }, DURA);
    function segura() { clearTimeout(t); }
    function solta() { clearTimeout(t); t = setTimeout(function () { fechar(el); }, DURA); }
    el.addEventListener('mouseenter', segura); el.addEventListener('focusin', segura);
    el.addEventListener('mouseleave', solta); el.addEventListener('focusout', solta);
  }
  function txt(tag, cls, s) { var e = document.createElement(tag); e.className = cls; e.textContent = s; return e; }
  function cartao(a) {
    var p = a.partes || [], tom = (p[0] && p[0][1]) || 'alerta';
    var el = document.createElement('div');
    el.className = 'tr-pop tr-pop--' + (tom === 'critico' ? 'critico' : 'alerta') + ' entra';
    el.setAttribute('role', 'status');
    var corpo = document.createElement('div'); corpo.className = 'tr-pop-txt';
    corpo.appendChild(txt('b', 'tr-pop-t', a.usina + (p[0] ? ' · ' + p[0][0] : '')));
    var meta = [a.hora].concat(p.slice(1).map(function (x) { return x[0]; }));
    corpo.appendChild(txt('span', 'tr-pop-m', meta.filter(Boolean).join(' · ')));
    // quais numa linha só dela: junto da 2ª parte, "String 7 sem corrente · Tracker 2.23, ..." parecia uma coisa só (bancada 09/12)
    if (a.quais) corpo.appendChild(txt('span', 'tr-pop-m tr-pop-q', a.quais));
    if (a.link) {                                 // o link vem pronto do Nexus (sala_novas.link), sem caminho escrito aqui
      var acoes = document.createElement('span'); acoes.className = 'tr-pop-acoes';
      var ln = document.createElement('a'); ln.href = RAIZ + a.link; ln.textContent = 'Abrir na Sala';
      acoes.appendChild(ln); corpo.appendChild(acoes);
    }
    var x = document.createElement('button'); x.type = 'button'; x.className = 'tr-pop-x'; x.setAttribute('aria-label', 'Fechar'); x.textContent = '×';
    x.addEventListener('click', function () { fechar(el); });
    el.appendChild(corpo); el.appendChild(x);
    return el;
  }
  var mais = 0;                                   // os que chegaram junto e não couberam: ficam contados no "+N no sino"
  function mostrar(l) {
    var vis = l.slice(-MAX);
    mais += l.length - vis.length;
    pilha.hidden = false;
    vis.forEach(function (a) {
      var el = cartao(a);
      pilha.insertBefore(el, pilha.querySelector('.tr-mais'));
      requestAnimationFrame(function () { requestAnimationFrame(function () { el.classList.remove('entra'); }); });
      relogio(el);
    });
    var cartoes = pilha.querySelectorAll('.tr-pop:not(.sai)');
    for (var i = 0; i < cartoes.length - MAX; i++) fechar(cartoes[i]);          // no máximo MAX na tela: sai o mais antigo
    var m = pilha.querySelector('.tr-mais');
    if (mais > 0) {
      if (!m) { m = txt('span', 'tr-mais', ''); pilha.appendChild(m); }
      m.textContent = '+' + mais + ' no sino';
    }
  }
  var indo = false;
  function perguntar() {
    if (indo || document.visibilityState !== 'visible') return;
    indo = true;
    var u = lerUlt(); if (u !== null && u > ultimo) ultimo = u;
    fetch(URL_ + '?desde=' + ultimo, {credentials: 'same-origin', headers: {'Accept': 'application/json'}})
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) {
        if (!j || j.seq == null) return;
        var u2 = lerUlt(); if (u2 !== null && u2 > ultimo) ultimo = u2;          // outra aba mostrou enquanto esta perguntava
        var l = (j.avisos || []).filter(function (a) { return a.id > ultimo; });
        if (l.length) mostrar(l);
        if (j.seq > ultimo) { ultimo = j.seq; gravarUlt(ultimo); }
        if (det) {
          var n0 = parseInt(det.getAttribute('data-tr-n'), 10) || 0, novo = Math.max(0, (j.n_sino || 0) - n0);
          if (novo !== extra) { numero(novo - extra); extra = novo; }
        }
      })
      .catch(function () { /* sem rede ou login vencido: tenta no próximo minuto */ })
      .then(function () { indo = false; });
  }
  setTimeout(perguntar, 5000);
  setInterval(perguntar, PASSO);
  document.addEventListener('visibilitychange', function () { if (document.visibilityState === 'visible') perguntar(); });
})();
