/* A janela Emergência (28/12/2026; `_emergencia.html`): escolhida a usina, para onde ligar e o que dizer de onde ela fica.
   As fichas vêm uma vez por página, no primeiro clique; a busca é na memória. Nada aqui atrasa o 192, o 193 e o 190. */
(function () {
  'use strict';
  var jan = document.getElementById('emg');
  if (!jan) return;
  var campo = document.getElementById('emg-q'), achados = document.getElementById('emg-achados'), corpo = document.getElementById('emg-corpo');
  var fichas = null, pedido = null, em = '', editar = false;

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function norm(s) { return String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase(); }
  function fone(t) { return t.indexOf('0800') === 0 ? '0800 ' + t.slice(4, -4) + ' ' + t.slice(-4) : '(' + t.slice(0, 2) + ') ' + t.slice(2, -4) + '-' + t.slice(-4); }
  function km(v) { return v == null ? '' : String(v).replace('.', ',') + ' km em linha reta'; }
  function copiar(v, rotulo) { return '<button type="button" class="emg-copia" data-emg-copia="' + esc(v) + '" title="Copiar" aria-label="Copiar ' + esc(rotulo) + '"><i class="ph ph-copy" aria-hidden="true"></i></button>'; }

  function ler() {
    if (pedido) return pedido;
    pedido = fetch(jan.getAttribute('data-emg-fichas'), {credentials: 'same-origin', headers: {'Accept': 'application/json'}})
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (j) {
        fichas = j.fichas; editar = !!j.editar; em = dia(j.em);
        fichas.forEach(function (f) { f.busca = norm([f.n, f.ci, f.uf, f.c, f.cl].join(' ')); });
      });
    pedido.catch(function () { pedido = null; });
    return pedido;
  }
  // sem telefone local, o número nacional entra no lugar dele: nenhum cartão fica sem para onde ligar
  function fones(lista, nacional) {
    if (!lista.length) return nacional ? '<p class="emg-fones"><span><a href="tel:' + nacional + '">Ligue ' + nacional + '</a></span></p>' : '';
    return '<p class="emg-fones">' + lista.map(function (t) { return '<span><a href="tel:' + (t.indexOf('0800') === 0 ? '' : '+55') + t + '">' + fone(t) + '</a>' + copiar(fone(t), 'o telefone') + '</span>'; }).join('') + '</p>';
  }
  function rota(f, l) {
    if (f.lat == null || !l.nome || !l.end) return '';
    return '<a class="emg-rota" target="_blank" rel="noopener" href="https://www.google.com/maps/dir/?api=1&origin=' + f.lat + ',' + f.lon +
      '&destination=' + encodeURIComponent(l.nome.replace(/\s*\(.*?\)/g, '').split(' / ')[0] + ', ' + l.end) + '"><i class="ph ph-path" aria-hidden="true"></i>Rota desde a usina</a>';
  }
  function cartao(f, icone, titulo, l, opc) {
    var pe = [km(l.km), rota(f, l)].filter(Boolean);
    return '<section class="emg-c' + (opc.classe ? ' ' + opc.classe : '') + '"><h3><i class="ph ph-' + icone + '" aria-hidden="true"></i>' + titulo +
      (l.nao_e ? '<span class="gc-status gc-status--alerta">Não é hospital</span>' : '') + '</h3>' +
      '<p class="emg-nome' + (l.nome ? '' : ' emg-nome--falta') + '">' + esc(l.nome || opc.sem) + '</p>' +
      (l.nome && !l.tel.length && opc.semTel ? '<p class="emg-falta">' + opc.semTel + '</p>' : '') + fones(l.tel, opc.nacional) +
      (l.end && l.nome ? '<p class="emg-end">' + esc(l.end) + '</p>' : '') +
      (l.nota ? '<p class="emg-nota">' + esc(l.nota) + '</p>' : '') +
      (pe.length ? '<p class="emg-pe">' + pe.map(function (x) { return '<span>' + x + '</span>'; }).join('') + '</p>' : '') + '</section>';
  }
  function dia(iso) { return String(iso || '').slice(0, 10).split('-').reverse().join('/'); }
  // só a Segurança e o administrador: a ficha para corrigir ou preencher (Segurança · HSEQ > Emergência)
  function edita(f, texto) { return editar ? ' <a class="emg-edita" href="' + esc(jan.getAttribute('data-emg-editar') + f.id) + '">' + texto + '</a>' : ''; }
  function mostra(f) {
    if (!f.hospital) {
      corpo.innerHTML = '<p class="emg-vazio"><b>' + esc(f.n) + '</b> ainda não tem ficha de emergência. Ligue 192, 193 ou 190.' + edita(f, 'Preencher a ficha') + '</p>';
      return;
    }
    var onde = f.lat != null ? f.lat + ', ' + f.lon : '';
    var dizer = 'Usina solar ' + f.n + ', ' + f.ci + '-' + f.uf + (f.end ? '. ' + f.end : '') + (onde ? '. Coordenadas: ' + onde : '');
    corpo.innerHTML =
      '<div class="emg-usina"><div><h3>' + esc(f.n) + '</h3><p>' + esc([f.cl, f.ci + ', ' + f.uf].filter(Boolean).join(' · ')) + '</p></div>' +
        '<div class="emg-onde"><p>' + (f.end ? esc(f.end) : '<span class="emg-falta">Endereço não informado</span>') + '</p>' + (onde ? '<p class="emg-coord">' + onde + '</p>' : '') + '</div>' +
        '<div class="emg-acoes"><button type="button" class="gc-btn gc-btn--contorno" data-emg-copia="' + esc(dizer) + '" title="Copia o nome, o endereço e as coordenadas da usina, para passar a quem vai socorrer"><i class="ph ph-copy" aria-hidden="true"></i><span>Copiar localização</span></button>' +
        (onde ? '<a class="gc-btn gc-btn--contorno" target="_blank" rel="noopener" href="https://www.google.com/maps/search/?api=1&query=' + f.lat + ',' + f.lon + '" title="Abre a usina no Google Maps"><i class="ph ph-map-pin" aria-hidden="true"></i><span>Mapa</span></a>' : '') + '</div></div>' +
      '<div class="emg-grade">' +
        cartao(f, 'hospital', 'Hospital', f.hospital, {classe: 'emg-c--forte', sem: 'Nenhum hospital identificado', semTel: 'Telefone do hospital não informado', nacional: '192'}) +
        cartao(f, 'first-aid-kit', 'UPA ou pronto atendimento', f.upa, {classe: 'emg-c--forte', sem: 'Nenhuma UPA identificada', semTel: 'Telefone da UPA não informado', nacional: '192'}) +
        cartao(f, 'fire-truck', 'Bombeiros da região', f.bombeiros, {sem: 'Nenhuma unidade local identificada', nacional: '193'}) +
        cartao(f, 'police-car', 'Polícia da região', f.policia, {sem: 'Nenhuma unidade local identificada', nacional: '190'}) +
        '<section class="emg-c"><h3><i class="ph ph-drop" aria-hidden="true"></i>Caminhão-pipa</h3>' + (f.pipa.length ? f.pipa.map(function (p) {
          return (p.nome ? '<p class="emg-nome">' + esc(p.nome) + '</p>' : '') + fones(p.tel); }).join('') : '<p class="emg-nome emg-nome--falta">Nenhum contato informado</p>') + '</section>' +
      '</div><p class="emg-fonte">Endereços e telefones do Google Maps' + (em ? '. Fichas atualizadas em ' + em : '') + '.' + (f.seg ? ' Esta foi revisada pela Segurança em ' + dia(f.seg) + '.' : '') + edita(f, 'Editar ficha') + '</p>';
    corpo.scrollTop = 0;
  }
  // as telas do COS e a aba Usinas se recarregam sozinhas: a janela aberta volta aberta, na mesma usina
  function lembra(v) { try { if (v == null) sessionStorage.removeItem('nexus.emergencia'); else sessionStorage.setItem('nexus.emergencia', location.pathname + '|' + v); } catch (e) { /* sem armazenamento: só não volta */ } }
  function escolhe(f) { campo.value = f.n; achados.hidden = true; mostra(f); lembra(String(f.id)); }
  function busca() {
    var ts = norm(campo.value).split(/\s+/).filter(Boolean);
    if (!ts.length || !fichas) { achados.hidden = true; return; }
    var l = fichas.filter(function (f) { return ts.every(function (t) { return f.busca.indexOf(t) >= 0; }); }).slice(0, 8);
    achados.innerHTML = l.length ? l.map(function (f, i) { return '<button type="button" data-id="' + f.id + '"' + (i ? '' : ' class="emg-1"') + '><b>' + esc(f.n) + '</b><span>' + esc([f.cl, f.ci + ', ' + f.uf].filter(Boolean).join(' · ')) + '</span></button>'; }).join('')
      : '<p>Nenhuma usina com esse nome.</p>';
    achados.hidden = false;
  }
  function abre(id) {
    if (!jan.open) jan.showModal();
    lembra(id || '');
    ler().then(function () {
      var f = id && fichas.filter(function (x) { return String(x.id) === String(id); })[0];
      if (f) { escolhe(f); return; }
      if (id) corpo.innerHTML = '<p class="emg-vazio">Esta usina ainda não tem ficha de emergência. Ligue 192, 193 ou 190.</p>';
      campo.focus(); if (campo.value && !id) busca();
    }, function () { corpo.innerHTML = '<p class="emg-vazio">As fichas não abriram agora. Ligue 192, 193 ou 190, e feche e abra esta janela para tentar de novo.</p>'; });
    if (!id) campo.focus();
  }
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-emergencia]');
    if (b) { e.preventDefault(); e.stopPropagation(); abre(b.getAttribute('data-emergencia') || (document.querySelector('[data-emergencia-usina]') || jan).getAttribute('data-emergencia-usina')); return; }
    var c = e.target.closest && e.target.closest('#emg [data-emg-copia]');
    if (c && navigator.clipboard) navigator.clipboard.writeText(c.getAttribute('data-emg-copia')).then(function () { c.classList.add('emg-copiado'); setTimeout(function () { c.classList.remove('emg-copiado'); }, 1400); }, function () {});
  }, true);
  achados.addEventListener('click', function (e) {
    var b = e.target.closest('[data-id]');
    if (b) escolhe(fichas.filter(function (f) { return String(f.id) === b.getAttribute('data-id'); })[0]);
  });
  campo.addEventListener('input', busca);
  campo.addEventListener('focus', function () { campo.select(); });
  campo.addEventListener('keydown', function (e) {
    var bs = achados.querySelectorAll('[data-id]'), i = Array.prototype.findIndex.call(bs, function (b) { return b.classList.contains('emg-1'); });
    if (achados.hidden || !bs.length) return;
    if (e.key === 'Enter') { e.preventDefault(); bs[Math.max(i, 0)].click(); }
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); bs[i].classList.remove('emg-1'); bs[(i + (e.key === 'ArrowDown' ? 1 : bs.length - 1)) % bs.length].classList.add('emg-1'); }
    if (e.key === 'Escape') { e.preventDefault(); achados.hidden = true; }
  });
  jan.addEventListener('close', function () { lembra(null); });
  var volta = null;
  try { volta = sessionStorage.getItem('nexus.emergencia'); } catch (e) { /* idem */ }
  if (volta && volta.split('|')[0] === location.pathname) abre(volta.split('|')[1]); else lembra(null);
  document.getElementById('emg-fecha').addEventListener('click', function () { jan.close(); });
  jan.addEventListener('click', function (e) { if (e.target === jan) jan.close(); });
})();
