/* Os Insights das usinas do supervisor (11/12/2026): o check, o bloco "Nas suas usinas hoje" do Início e da Visão geral,
   e o lembrete ao entrar. Levi: "bora testar uns pop-ups de lembrete para os supervisores. Assim que eles entram, já
   aparece na tela coisas que eles poderiam fazer. E outra, poderia ter um check para os supervisores".

   - O dado vem do servidor (campo/insights_supervisor.py): o diagnóstico do dia JÁ GUARDADO de cada usina. Nada aqui
     chama a IA.
   - O check mora NESTE navegador (localStorage), por pessoa e por dia: `nexus.isv.<pessoa>.<dia>` guarda os ids
     marcados (a pessoa é uma marca do servidor, nunca o e-mail). O marcado some do lembrete e fica riscado no bloco.
     O check de outro dia sai ao gravar (não acumula). Sem localStorage, o check vale só enquanto a página está aberta.
   - O lembrete: a 1ª página do dia (`nexus.isv.lembrete.<pessoa>` guarda o dia em que ele abriu) pede os "Tem que fazer"
     mais urgentes não marcados (`?vistos=`) e abre a janela. Fechar não marca nada, e no mesmo dia ela não reabre. Sem
     item, ela não abre. O Início que vai levar ao Painel (`NEXUS_VAI_AO_PAINEL`, inicio.html) não abre: o Painel abre.
   - Os botões do Insights ("Ver OS", "Visualizar", "Fazer") são os do prontuário, `NexusDiag.botoesDoItem`
     (comando/diag-ia.js); a janela carrega o diag-ia.js só quando vai abrir. */
(function () {
  'use strict';
  if (window.NexusIsv) return;           // o bloco e o base.html trazem o mesmo arquivo: liga uma vez só
  var eu = document.currentScript;
  var DIAG_JS = eu ? eu.getAttribute('data-diag-js') : '';

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c];
    });
  }
  function rota(c) { return typeof nexusRota === 'function' ? nexusRota(c) : c; }

  // ── o check: neste navegador, por pessoa e por dia ─────────────────────────────────────────────────────────────────
  function chave(pessoa, dia) { return 'nexus.isv.' + pessoa + '.' + dia; }
  var naMemoria = {};                    // sem localStorage (janela privada, dado bloqueado): vale enquanto a página vive
  function lerVistos(pessoa, dia) {
    try {
      var v = JSON.parse(localStorage.getItem(chave(pessoa, dia)) || '[]');
      return Array.isArray(v) ? v : [];
    } catch (e) { return (naMemoria[chave(pessoa, dia)] || []).slice(); }
  }
  function gravarVistos(pessoa, dia, ids) {
    naMemoria[chave(pessoa, dia)] = ids.slice();
    try {
      for (var i = localStorage.length - 1; i >= 0; i--) {
        var k = localStorage.key(i);
        if (k && k.indexOf('nexus.isv.' + pessoa + '.') === 0 && k !== chave(pessoa, dia)) localStorage.removeItem(k);
      }
      localStorage.setItem(chave(pessoa, dia), JSON.stringify(ids));
    } catch (e) { /* segue na memória */ }
  }
  // marca ou desmarca um item, e todas as cópias dele na página acompanham (o bloco do Início e a janela)
  function marcar(pessoa, dia, id, sim) {
    var v = lerVistos(pessoa, dia).filter(function (x) { return x !== id; });
    if (sim) v.push(id);
    gravarVistos(pessoa, dia, v);
    document.querySelectorAll('[data-isv-check="' + id + '"]').forEach(function (c) {
      c.checked = sim;
      var li = c.closest('.isv-item');
      if (li) li.classList.toggle('isv-item--visto', sim);
    });
    document.querySelectorAll('[data-isv]').forEach(contar);
  }
  // quantos já foram marcados em cada coluna, ao lado do número dela (o número segue o de itens do Insights): pelos ids da
  // coluna inteira (`data-isv-ids`), inclusive os que o "Ver mais" ainda não trouxe
  function contar(bloco) {
    var vistos = lerVistos(bloco.getAttribute('data-isv-pessoa') || '', bloco.getAttribute('data-isv-dia') || '');
    bloco.querySelectorAll('[data-isv-lista]').forEach(function (col) {
      var ids = (col.getAttribute('data-isv-ids') || '').split(',');
      var n = ids.filter(function (id) { return id && vistos.indexOf(id) >= 0; }).length;
      var alvo = col.querySelector('[data-isv-vistos]');
      if (alvo) alvo.textContent = n ? ' · ' + n + (n === 1 ? ' visto' : ' vistos') : '';
    });
  }

  // ── o desenho dos botões do Insights (o do prontuário), carregado só quando precisa ───────────────────────────────
  var fila = null;
  function precisaDiag(cb) {
    if ((window.NexusDiag && window.NexusDiag.botoesDoItem) || !DIAG_JS || fila === 'falhou') { cb(); return; }
    if (fila) { fila.push(cb); return; }
    fila = [cb];
    var s = document.createElement('script');
    s.src = DIAG_JS;
    s.onload = function () { var f = fila; fila = null; f.forEach(function (g) { g(); }); };
    s.onerror = function () { var f = fila; fila = 'falhou'; f.forEach(function (g) { g(); }); };   // sem os botões
    document.head.appendChild(s);
  }
  function botoes(x) {
    return window.NexusDiag && window.NexusDiag.botoesDoItem ? window.NexusDiag.botoesDoItem(x) : '';
  }
  function checkHtml(id) {
    return '<label class="isv-check" title="Marcar como visto ou feito hoje (fica neste navegador)">' +
      '<input type="checkbox" data-isv-check="' + esc(id) + '"> Visto/feito</label>';
  }
  // o mesmo item do `_insights_supervisor.html`, para a janela
  function itemHtml(x) {
    return '<li class="isv-item" data-isv-id="' + esc(x.id) + '">' +
      '<a class="isv-usina" href="' + esc(rota('/t/campo/usinas/' + x.usina_id) + '#pu-par-t') + '" title="O Insights de ' +
      esc(x.usina) + ' no prontuário">' + esc(x.usina) + '</a>' +
      (x.de_hoje ? '' : ' <span class="isv-data">de ' + esc(x.data) + '</span>') +
      '<p class="isv-texto">' + esc(x.texto) + '</p>' +
      '<div class="isv-bts" data-isv-bts>' + botoes(x) + checkHtml(x.id) + '</div></li>';
  }

  // ── o bloco do Início e da Visão geral ────────────────────────────────────────────────────────────────────────────
  // os itens que o servidor desenhou (na página ou no "Ver mais"): os botões do Insights, pelo JSON de cada um, e o
  // check que a pessoa já marcou hoje
  function prepararItens(lis, pessoa, dia) {
    precisaDiag(function () {
      lis.forEach(function (li) {
        var x, bts = li.querySelector('[data-isv-bts]');
        if (!bts || li._isvBotoes) return;
        try { x = JSON.parse(li.getAttribute('data-isv-item')); } catch (e) { return; }
        li._isvBotoes = true;
        bts.insertAdjacentHTML('afterbegin', botoes(x));
      });
    });
    var vistos = lerVistos(pessoa, dia);
    lis.forEach(function (li) {
      var c = li.querySelector('[data-isv-check]');
      if (!c || vistos.indexOf(c.getAttribute('data-isv-check')) < 0) return;
      c.checked = true;
      li.classList.add('isv-item--visto');
    });
  }
  // o "Ver mais" de uma coluna: o resto dela, do servidor, no mesmo desenho; o item que já está na página não repete
  function verMais(el, bt, pessoa, dia) {
    var col = bt.closest('[data-isv-lista]'), ul = col.querySelector('.isv-lista');
    bt.disabled = true;
    var url = el.getAttribute('data-isv-mais-url') + '?lista=' + encodeURIComponent(bt.getAttribute('data-isv-mais')) +
      '&usinas=' + encodeURIComponent(el.getAttribute('data-isv-usinas') || '');
    fetch(url, {credentials: 'same-origin', headers: {'Accept': 'text/html'}})
      .then(function (r) { if (!r.ok) throw new Error(String(r.status)); return r.text(); })
      .then(function (h) {
        var tmp = document.createElement('ul'), novos = [];
        tmp.innerHTML = h;
        Array.prototype.slice.call(tmp.children).forEach(function (li) {
          if (ul.querySelector('[data-isv-id="' + li.getAttribute('data-isv-id') + '"]')) return;
          ul.appendChild(li);
          novos.push(li);
        });
        prepararItens(novos, pessoa, dia);
        contar(el);                      // o marcado noutra aba enquanto esta estava aberta entra na conta
        bt.remove();
      })
      .catch(function () { bt.disabled = false; bt.textContent = 'Não veio agora. Tentar de novo'; });
  }
  function ligarBloco(el) {
    var pessoa = el.getAttribute('data-isv-pessoa') || '', dia = el.getAttribute('data-isv-dia') || '';
    prepararItens(Array.prototype.slice.call(el.querySelectorAll('.isv-item')), pessoa, dia);
    el.addEventListener('change', function (ev) {
      var c = ev.target.closest('[data-isv-check]');
      if (c) marcar(pessoa, dia, c.getAttribute('data-isv-check'), c.checked);
    });
    el.addEventListener('click', function (ev) {
      var bt = ev.target.closest('[data-isv-mais]');
      if (bt && !bt.disabled) verMais(el, bt, pessoa, dia);
    });
    contar(el);
  }

  // ── o lembrete ao entrar ──────────────────────────────────────────────────────────────────────────────────────────
  function marcaDoDia(cfg) { return 'nexus.isv.lembrete.' + cfg.pessoa; }
  function jaAbriuHoje(cfg) {
    try { return localStorage.getItem(marcaDoDia(cfg)) === cfg.dia; } catch (e) { return true; }   // sem a marca, a
  }                                                                    // janela abriria a cada página: melhor não abrir
  function abriuHoje(cfg) {
    try { localStorage.setItem(marcaDoDia(cfg), cfg.dia); } catch (e) { /* idem */ }
  }
  function abrir(j, cfg) {
    var d = document.createElement('dialog');
    d.className = 'isv-jan';
    d.id = 'isv-jan';
    d.setAttribute('aria-labelledby', 'isv-jan-t');
    d.innerHTML = '<header class="isv-jan-cab"><h2 id="isv-jan-t">Para hoje nas suas usinas</h2>' +
      '<p class="isv-jan-sub">O que o Nexus IA Insights de hoje diz que você tem que fazer, o mais urgente primeiro.</p></header>' +
      '<ul class="isv-lista">' + j.itens.map(itemHtml).join('') + '</ul>' +
      '<p class="isv-jan-vazio" hidden>Tudo marcado por hoje.</p>' +
      (j.restam ? '<p class="isv-jan-resto">E mais ' + j.restam + ' em Ver tudo.</p>' : '') +
      '<footer class="isv-jan-pe"><span class="isv-fonte">O check fica neste navegador, só hoje.</span>' +
      '<a class="gc-btn gc-btn--contorno" href="' + esc(j.ver_tudo || cfg.inicio) + '">Ver tudo</a>' +
      '<button type="button" class="gc-btn gc-btn--primario" data-isv-fechar>Fechar</button></footer>';
    document.body.appendChild(d);
    // o marcado SOME da janela (no bloco, fica riscado)
    d.addEventListener('change', function (ev) {
      var c = ev.target.closest('[data-isv-check]');
      if (!c) return;
      marcar(cfg.pessoa, cfg.dia, c.getAttribute('data-isv-check'), c.checked);
      var li = c.closest('.isv-item');
      if (c.checked && li) li.remove();
      if (!d.querySelector('.isv-lista .isv-item')) d.querySelector('.isv-jan-vazio').hidden = false;
    });
    d.querySelector('[data-isv-fechar]').addEventListener('click', function () { d.close(); });
    d.addEventListener('close', function () { d.remove(); });
    d.showModal();
  }
  function lembrete() {
    var cfg = window.NEXUS_LEMBRETE;
    if (!cfg || !cfg.url || !cfg.pessoa || window.NEXUS_VAI_AO_PAINEL || !window.fetch) return;
    if (typeof HTMLDialogElement !== 'function' || jaAbriuHoje(cfg)) return;
    var vistos = lerVistos(cfg.pessoa, cfg.dia);
    fetch(cfg.url + (vistos.length ? '?vistos=' + encodeURIComponent(vistos.join(',')) : ''),
          {credentials: 'same-origin', headers: {'Accept': 'application/json'}})
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) {
        if (!j || !j.ok) return;                         // falhou: a próxima página tenta de novo
        if (!j.supervisor) { abriuHoje(cfg); return; }
        if (!j.itens || !j.itens.length) {
          // nada a lembrar: com o diagnóstico de hoje de todas as usinas, nada novo chega hoje; senão, a próxima
          // página confere de novo (o de uma usina pode sair quando alguém abrir o prontuário dela)
          if (j.completo) abriuHoje(cfg);
          return;
        }
        if (document.getElementById('isv-jan')) return;
        precisaDiag(function () { abriuHoje(cfg); abrir(j, cfg); });
      })
      .catch(function () { /* sem o lembrete agora */ });
  }

  function iniciar() {
    document.querySelectorAll('[data-isv]').forEach(ligarBloco);
    lembrete();
  }
  window.NexusIsv = {marcar: marcar};
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', iniciar);
  else iniciar();
})();
