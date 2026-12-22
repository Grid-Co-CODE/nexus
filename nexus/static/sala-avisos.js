// Os avisos do TEMPO REAL da Sala de controle (08/12/2026, `performance/sala_avisos.py`). Levi: "conforme fosse vendo [...]
// só ia aparecendo as novas. E eu queria que aparecesse no canto inferior direito um pop-up dizendo qual foi a ocorrência de
// tempo real que deu, tal tracker parou [...] para a gente poder tratar o mais rápido possível". Duas coisas:
// (1) abrir o sino marca como visto até o aviso mais novo que ele mostra, e o número desce na hora;
// (2) o pop-up: a cada minuto, só na aba que está à vista, pergunta ao Nexus os avisos de "parou" depois do último que este
//     navegador já mostrou. O último mostrado fica no localStorage: a outra aba do mesmo navegador não repete o aviso.
//     NÃO SOME COM O TEMPO (17/12/2026, Levi: "as notificações que aparecem na tela de tempo real da sala de controle, eu
//     não quero que elas sumam [...] pode dar um X, mas elas não sumam com o tempo, para ter tempo de analisar um a um").
//     Antes sumia em 10 s, e o 4º aviso derrubava o mais antigo. Agora só o X fecha; na tela ficam os MAX mais antigos e
//     os outros esperam na fila (fechou um, entra o próximo). Os abertos ficam no localStorage: trocar de página no Nexus
//     não os perde, e o X numa aba fecha nas outras.
//     "LER TUDO" (22/12/2026, Levi: "um botão discreto de 'ler tudo' para tirar todas as notificações da tela quando for
//     mais que uma"): com 2 ou mais abertos, fecha todos de uma vez, os da tela e os da fila. É o X em cada um: não marca
//     visto no sino, que segue listando o que a pessoa ainda não abriu.
(function () {
  'use strict';
  var pilha = document.getElementById('tr-pilha');
  if (!pilha || !window.fetch || !window.FormData) return;
  var URL_ = pilha.getAttribute('data-url'), VISTO = pilha.getAttribute('data-visto'), RAIZ = pilha.getAttribute('data-raiz') || '';
  var CHAVE = 'nexus.sala.avisos.ultimo', ABERTOS = 'nexus.sala.avisos.abertos', PASSO = 60000, MAX = 3, TETO = 200;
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

  // (2) o pop-up: os avisos abertos (os que ninguém fechou no X), do mais antigo ao mais novo. Acima de TETO, os mais antigos
  // ficam só no sino (um dia de muita parada não enche o armazenamento do navegador).
  function lerAbertos() {
    try {
      var v = JSON.parse(localStorage.getItem(ABERTOS) || '[]');
      return Array.isArray(v) ? v.filter(function (a) { return a && a.id != null && a.usina; }) : [];
    } catch (e) { return []; }
  }
  var abertos = lerAbertos();
  function gravarAbertos() {
    abertos = abertos.slice(-TETO);
    try { localStorage.setItem(ABERTOS, JSON.stringify(abertos)); } catch (e) { /* sem armazenamento: só esta página */ }
  }
  window.addEventListener('storage', function (ev) {          // o X (ou o aviso novo) de outra aba vale aqui também
    if (ev.key !== ABERTOS) return;
    abertos = lerAbertos(); desenhar();
  });
  function fechar(el) {
    if (!el || el.classList.contains('sai')) return;
    var id = el.getAttribute('data-id');
    abertos = abertos.filter(function (a) { return String(a.id) !== id; });
    gravarAbertos();
    el.classList.add('sai');
    setTimeout(function () { el.remove(); desenhar(); }, 220);
  }
  function lerTudo() {
    var els = pilha.querySelectorAll('.tr-pop:not(.sai)');
    abertos = []; gravarAbertos(); rodape(0);
    Array.prototype.forEach.call(els, function (el) { el.classList.add('sai'); });
    setTimeout(function () { Array.prototype.forEach.call(els, function (el) { el.remove(); }); desenhar(); }, 220);
  }
  function txt(tag, cls, s) { var e = document.createElement(tag); e.className = cls; e.textContent = s; return e; }
  function cartao(a) {
    var p = a.partes || [], tom = (p[0] && p[0][1]) || 'alerta';
    var el = document.createElement('div');
    el.className = 'tr-pop tr-pop--' + (tom === 'critico' ? 'critico' : 'alerta') + ' entra';
    el.setAttribute('role', 'status'); el.setAttribute('data-id', String(a.id));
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
  // embaixo da pilha: quantos esperam na fila e o "Ler tudo", só com 2 ou mais abertos (com um, o X já resolve)
  function rodape(resto) {
    var pe = pilha.querySelector('.tr-pe');
    if (abertos.length < 2) { if (pe) pe.remove(); return; }
    if (!pe) {
      pe = document.createElement('div'); pe.className = 'tr-pe';
      var b = txt('button', 'tr-ler', 'Ler tudo'); b.type = 'button'; b.title = 'Fechar todos os avisos da tela';
      b.addEventListener('click', lerTudo);
      pe.appendChild(b); pilha.appendChild(pe);
    }
    var m = pe.querySelector('.tr-mais');
    if (resto > 0) {
      if (!m) { m = txt('span', 'tr-mais', ''); pe.insertBefore(m, pe.firstChild); }
      m.textContent = '+' + resto + (resto === 1 ? ' aviso na fila' : ' avisos na fila');
    } else if (m) m.remove();
  }
  // na tela, os MAX mais antigos dos abertos; o resto espera na fila ("+N avisos na fila") e entra quando um fecha
  function desenhar() {
    var vis = abertos.slice(0, MAX), ids = {};
    vis.forEach(function (a) { ids[String(a.id)] = true; });
    var na = {};
    Array.prototype.forEach.call(pilha.querySelectorAll('.tr-pop:not(.sai)'), function (el) {
      var id = el.getAttribute('data-id');
      if (ids[id]) na[id] = true; else el.remove();
    });
    vis.forEach(function (a) {
      if (na[String(a.id)]) return;
      var el = cartao(a);
      pilha.insertBefore(el, pilha.querySelector('.tr-pe'));
      requestAnimationFrame(function () { requestAnimationFrame(function () { el.classList.remove('entra'); }); });
    });
    rodape(abertos.length - vis.length);
    pilha.hidden = !abertos.length && !pilha.querySelector('.tr-pop');
  }
  function mostrar(l) {
    var ja = {};
    abertos.forEach(function (a) { ja[String(a.id)] = true; });
    l.forEach(function (a) { if (!ja[String(a.id)]) abertos.push(a); });
    gravarAbertos();
    desenhar();
  }
  desenhar();                                     // os que ficaram abertos na página de antes voltam na tela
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
