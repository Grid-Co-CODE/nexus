/* A aba Usinas do Início (14/12/2026): a tabela das usinas, os cards de cliente, o filtro no padrão do Nexus
   (filtros-os.js, modo local) e a ficha no clique. A página traz os dados SEM senha: o "Mostrar" pede a senha de um
   acesso ao servidor (que registra quem viu) e a tira da tela no "Ocultar" ou em qualquer novo desenho da tabela. */
(function () {
  var raiz = document.getElementById('us'), bruto = document.getElementById('us-dados');
  if (!raiz || !bruto) return;
  var D = JSON.parse(bruto.textContent), U = D.usinas, DO_CLIENTE = D.do_cliente || {}, SOLTOS = D.soltos || [];
  var corpo = document.getElementById('us-linhas'), campo = document.getElementById('us-q');
  var selCli = document.getElementById('us-cliente'), selUs = document.getElementById('us-usina');
  var conta = document.getElementById('us-conta'), vazio = document.getElementById('us-vazio');
  // os filtros de quem cuida (17/12/2026): Supervisor de campo (u.r), Gestor de contrato (u.g) e Equipe (u.eq); a usina
  // sem o nome casa com a opção "Sem ..." (data-sem)
  var selPessoas = Array.prototype.slice.call(document.querySelectorAll('select[data-us-pessoa]'));
  var temLivro = raiz.getAttribute('data-livro') === 'ok';
  var aberta = null;
  function norm(s) { return String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase(); }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function milhar(n) { return n == null ? '' : String(n).replace(/\B(?=(\d{3})+(?!\d))/g, '.'); }
  function n(v) { return v ? '<span class="us-n">' + milhar(v) + '</span>' : '<span class="us-zero">—</span>'; }
  function nada(t) { return '<span class="us-zero">' + t + '</span>'; }
  function falta(t) { return '<span class="us-falta">' + t + '</span>'; }
  function marcados(s) { return Array.prototype.filter.call(s.options, function (o) { return o.selected && !o.hidden; }).map(function (o) { return o.value; }); }
  U.forEach(function (u) {
    u.busca = norm([u.n, u.c, u.cl, u.ci, u.uf, u.k, u.eq, u.g, u.r, u.tn.map(function (t) { return t.n; }).join(' '), (u.ap || []).join(' ')].join(' '));
  });
  function junta(a) { return a.filter(Boolean).join(' · '); }
  function cp(rotulo, valor, nota, pede, larga) {
    if (!valor) return '';
    return '<div class="us-cp' + (larga ? ' us-cp--larga' : '') + '"><div class="us-cp-r">' + rotulo + '</div><div class="us-cp-v">' + valor + '</div>' +
      (nota ? '<div class="us-cp-n' + (pede ? ' us-pede' : '') + '">' + nota + '</div>' : '') + '</div>';
  }
  function secao(icone, titulo, extra, miolo) {
    return '<section class="us-sec"><h3 class="us-sec-t"><i class="ph ph-' + icone + '" aria-hidden="true"></i>' + titulo +
      (extra ? '<small>' + extra + '</small>' : '') + '</h3>' + miolo + '</section>';
  }
  function senha(a) {
    return a.p ? '<span class="us-senha">••••••••</span><button type="button" class="us-ver" data-r="' + esc(a.r) + '">Mostrar</button>' : '<span class="us-zero">—</span>';
  }
  // o endereço que é um site abre noutra aba (só http/https: o texto vem de uma planilha); à vista fica o servidor
  function endereco(e) {
    if (!e) return '<span class="us-zero">—</span>';
    var m = /^https?:\/\/([^\/?#\s]+)/i.exec(e);
    return m ? '<a class="us-site" href="' + esc(e) + '" target="_blank" rel="noopener noreferrer" title="' + esc(e) + '">' + esc(m[1]) + '</a>'
      : '<span title="' + esc(e) + '">' + esc(e) + '</span>';
  }
  // `origem`: o acesso do cliente e o solto dizem de onde vieram na planilha (o rótulo; no solto, também a aba)
  function acessos(lista, origem) {
    return '<table class="us-ac"><thead><tr><th>Acesso</th><th>ID ou endereço</th><th>Usuário</th><th>Senha</th></tr></thead><tbody>' +
      lista.map(function (a) {
        var de = origem ? junta([esc(a.a), esc(a.o)]) : '';
        return '<tr><td><span class="us-an">' + esc(a.s) + '</span>' + (de ? '<small>' + de + '</small>' : '') + '</td><td class="us-mono">' + endereco(a.e) +
          '</td><td class="us-mono"' + (a.u ? ' title="' + esc(a.u) + '">' + esc(a.u) : '><span class="us-zero">—</span>') + '</td><td class="us-s">' + senha(a) + '</td></tr>';
      }).join('') + '</tbody></table>';
  }
  function ficha(u) {
    var doCli = DO_CLIENTE[u.cl] || [];
    var daUsina = u.ac.length ? '<div><p class="us-sub">Desta usina</p>' + acessos(u.ac, false) + '</div>' : '';
    var doCliente = doCli.length ? '<div><p class="us-sub">Do cliente ' + esc(u.cl) + '<span>valem para todas as usinas dele</span></p>' + acessos(doCli, true) + '</div>' : '';
    var ac = !temLivro ? '<p class="us-nada">O livro de acessos não foi lido agora.</p>'
      : daUsina || doCliente
        ? '<div class="us-ac2' + (daUsina && doCliente ? '' : ' us-ac2--uma') + '">' + daUsina + doCliente + '</div>' +
          (daUsina ? '' : '<p class="us-nada us-nada--abaixo">A planilha não tem acesso próprio desta usina, só os do cliente.</p>')
        : '<p class="us-nada">A planilha de senhas do COS não tem nenhum acesso desta usina nem do cliente ' + esc(u.cl) + '.</p>';
    var tecs = u.tn.map(function (t) { return esc(t.n) + (t.c ? '<span class="us-cargo">' + esc(t.c) + '</span>' : ''); }).join('<br>');
    var quem = '<div class="us-cps us-cps--2">' +
      cp('Gestor de contrato', esc(u.g)) + cp('Supervisor de campo', esc(u.r)) +
      cp('Equipe', u.eq ? esc(u.eq) : falta('sem equipe'), u.k ? 'Cluster ' + esc(u.k) : '') +
      cp('Técnicos', tecs || falta('sem técnico'), '', false, true) + '</div>';
    var trNota = '', trPede = false;
    if (u.trf && u.trc && u.trf !== u.trc) { trNota = 'O cadastro diz ' + milhar(u.trc) + '; o Fracttal tem ' + milhar(u.trf); trPede = true; }
    else if (u.tr) { trNota = junta([esc(u.ft), esc(u.mt)]); }
    var equip = '<div class="us-cps">' +
      cp('Inversores', u.inv ? milhar(u.inv) : '', junta([esc(u.fi), esc(u.mi)])) +
      cp('Strings', u.st ? milhar(u.st) : '') +
      cp('Trackers', u.tr ? milhar(u.tr) : (u.tip === 'SOLO FIXA' ? 'Estrutura fixa' : ''), trNota, trPede) +
      cp('Módulos', u.mod ? milhar(u.mod) : '') +
      cp('Cabines', u.cab ? milhar(u.cab) : '', junta([u.sk ? u.sk + ' skids' : '', u.qg ? u.qg + ' QGBT' : ''])) +
      cp('Transformadores', u.tf ? milhar(u.tf) : '', junta([/[a-z]/i.test(u.tt) ? esc(u.tt) : '', u.ten ? 'linha de ' + esc(u.ten) : ''])) +
      cp('Estação', u.est && u.est.length ? u.est.length + ' itens' : '', u.est ? esc(u.est.slice(0, 4).join(', ')) + (u.est.length > 4 ? ' e mais ' + (u.est.length - 4) : '') : '') +
      cp('Internet', esc(u.net)) + '</div>';
    if (equip === '<div class="us-cps"></div>') equip = '<p class="us-nada">Sem equipamento no cadastro desta usina.</p>';
    var proj = '<div class="us-cps us-cps--2">' + cp('Databook', esc(u.db) || nada('sem registro')) + cp('Pasta de projetos', nada('nenhuma ligada'), 'O Nexus ainda não guarda o link.') + '</div>';
    return '<div class="us-f">' +
      '<div class="us-tres">' + secao('users-three', 'Quem cuida', '', quem) + secao('cpu', 'Equipamentos', '', equip) + secao('folder-open', 'Projetos e documentos', '', proj) + '</div>' +
      secao('key', 'Acessos e senhas', 'da planilha de senhas do COS', ac) +
      '<p class="us-pe"><span>' + junta([esc(u.ci) + (u.uf ? ', ' + esc(u.uf) : ''), u.ap.length ? 'Também conhecida como ' + esc(u.ap.slice(0, 5).join(', ')) : '']) + '</span>' +
      '<a href="' + esc(raiz.getAttribute('data-prontuario')) + u.id + '">Abrir no Usinas 360°</a></p></div>';
  }
  function desenha() {
    var termos = norm(campo.value).split(/\s+/).filter(Boolean), cs = marcados(selCli), us = marcados(selUs);
    var lista = U.filter(function (u) {
      if (cs.length && cs.indexOf(u.cl || 'Sem cliente') < 0) return false;
      if (us.length && us.indexOf(String(u.id)) < 0) return false;
      for (var i = 0; i < selPessoas.length; i++) {
        var s = selPessoas[i], ms = marcados(s);
        var v = String(u[s.getAttribute('data-us-pessoa')] || '');
        if (/^sem /i.test(v)) v = '';                      // "Sem responsável O&M" do cadastro = sem o nome (usinas.nome_de)
        if (ms.length && ms.indexOf(v || s.getAttribute('data-sem')) < 0) return false;
      }
      return termos.every(function (t) { return u.busca.indexOf(t) >= 0; });
    });
    if (lista.length === 1) aberta = lista[0].id;
    conta.innerHTML = lista.length === U.length ? '<b>' + U.length + '</b> usinas' : '<b>' + lista.length + '</b> de ' + U.length + ' usinas';
    vazio.hidden = lista.length > 0;
    vazio.textContent = lista.length ? '' : 'Nenhuma usina com esse filtro. Tire um filtro ou mude a busca.';
    corpo.innerHTML = lista.map(function (u) {
      var ab = u.id === aberta;
      return '<tr class="us-l' + (ab ? ' us-aberta' : '') + '" data-id="' + u.id + '" tabindex="0" aria-expanded="' + ab + '">' +
        '<td class="us-u"><i class="us-seta ph ph-caret-' + (ab ? 'down' : 'right') + '" aria-hidden="true"></i><span class="us-nome">' + esc(u.n) + '</span></td>' +
        '<td class="us-some2">' + (u.c ? '<span class="us-cod">' + esc(u.c) + '</span>' : nada('—')) + '</td>' +
        '<td class="us-some">' + esc(u.cl) + '</td>' +
        '<td class="us-forte">' + (u.mw ? '<span class="us-n">' + String(u.mw.toFixed(2)).replace('.', ',') + '</span>' : '<span class="us-zero">—</span>') + '</td>' +
        '<td class="us-forte">' + n(u.inv) + '</td>' +
        '<td class="us-eq">' + (u.eq ? esc(u.eq) : falta('sem equipe')) + '</td>' +
        '<td>' + (u.tn.length ? esc(u.tn.map(function (t) { return t.n; }).join(', ')) : falta('sem técnico')) + '</td>' +
        '<td>' + esc(u.r) + '</td><td>' + esc(u.g) + '</td></tr>' +
        (ab ? '<tr class="us-ficha"><td colspan="9">' + ficha(u) + '</td></tr>' : '');
    }).join('');
  }
  // o "Mostrar": pede a senha de UM acesso; o "Ocultar" a tira da tela. `usina` = a ficha aberta (vai ao registro)
  function recado(td, texto) {
    var e = td.querySelector('.us-erro');
    if (!texto) { if (e) e.remove(); return; }
    if (!e) { e = document.createElement('span'); e.className = 'us-erro'; e.setAttribute('role', 'alert'); td.appendChild(e); }
    e.textContent = texto;
  }
  function ocultar(btn) {
    var td = btn.parentNode, s = td.querySelector('.us-senha'), nota = td.querySelector('.us-nota');
    s.textContent = '••••••••'; s.classList.remove('us-senha--vista');
    if (nota) nota.remove();
    btn.textContent = 'Mostrar'; btn.removeAttribute('data-vista');
  }
  function mostrar(btn, usina) {
    var td = btn.parentNode;
    if (btn.getAttribute('data-vista')) { ocultar(btn); return; }
    btn.disabled = true; recado(td, '');
    var pedido = 'codigo=' + encodeURIComponent(raiz.getAttribute('data-codigo')) + '&ref=' + encodeURIComponent(btn.getAttribute('data-r')) + '&usina=' + (usina || '');
    fetch(raiz.getAttribute('data-mostrar'), {method: 'POST', credentials: 'same-origin',
      headers: {'Content-Type': 'application/x-www-form-urlencoded', 'Accept': 'application/json'}, body: pedido})
      .then(function (r) { return r.json().catch(function () { return {ok: false, erro: 'A sessão venceu: recarregue a página.'}; }); })
      .then(function (j) {
        btn.disabled = false;
        if (!j.ok) { recado(td, j.erro || 'A senha não veio. Tente de novo.'); return; }
        var s = td.querySelector('.us-senha');
        s.textContent = j.senha || 'sem senha: veja a observação'; s.classList.toggle('us-senha--vista', Boolean(j.senha));
        if (j.nota) { var nota = document.createElement('div'); nota.className = 'us-nota'; nota.textContent = j.nota; td.appendChild(nota); }
        btn.textContent = 'Ocultar'; btn.setAttribute('data-vista', '1');
      })
      .catch(function () { btn.disabled = false; recado(td, 'Sem resposta do servidor. Tente de novo.'); });
  }
  corpo.addEventListener('click', function (e) {
    var ver = e.target.closest('.us-ver');
    if (ver) { mostrar(ver, aberta); return; }
    if (e.target.closest('.us-ficha')) return;
    var tr = e.target.closest('.us-l');
    if (!tr) return;
    var id = Number(tr.dataset.id);
    aberta = aberta === id ? null : id;
    desenha();
  });
  corpo.addEventListener('keydown', function (e) {
    if ((e.key === 'Enter' || e.key === ' ') && e.target.classList.contains('us-l')) { e.preventDefault(); e.target.click(); }
  });
  campo.addEventListener('input', function () { aberta = null; desenha(); });
  // a cascata: escolhido o cliente, a lista de Usina só oferece as dele (o filtros-os.js refaz a lista a cada abertura)
  selCli.addEventListener('change', function () {
    var cs = marcados(selCli);
    Array.prototype.forEach.call(selUs.options, function (o) {
      o.hidden = cs.length > 0 && cs.indexOf(o.getAttribute('data-cli')) < 0;
      if (o.hidden) o.selected = false;
    });
    aberta = null; desenha(); pintaCards();
  });
  selUs.addEventListener('change', function () { aberta = null; desenha(); });
  selPessoas.forEach(function (s) { s.addEventListener('change', function () { aberta = null; desenha(); }); });
  // os cards de cliente: o clique troca o cliente (o mesmo filtro Cliente do painel; os dois andam juntos); o clique no
  // que já está marcado, ou no Todos, tira o filtro
  var cards = document.getElementById('us-clientes');
  function pintaCards() {
    var cs = marcados(selCli);
    Array.prototype.forEach.call(cards.querySelectorAll('.us-cli'), function (b) {
      var c = b.getAttribute('data-cli');
      b.setAttribute('aria-pressed', String(c ? cs.indexOf(c) >= 0 : !cs.length));
    });
  }
  // a etiqueta "Cliente: ..." do padrão repete o card marcado: nesta tela ela não aparece (a de Usina segue)
  function semEtiquetaDeCliente() {
    var et = raiz.querySelector('.fo-etiquetas');
    if (!et) return;
    var outras = 0;
    Array.prototype.forEach.call(et.querySelectorAll('.fo-chip'), function (c) {
      var deCliente = (c.querySelector('i') || {}).textContent === 'Cliente:';
      c.style.display = deCliente ? 'none' : '';
      if (!deCliente) outras++;
    });
    et.style.display = outras ? '' : 'none';
  }
  if (window.MutationObserver) new MutationObserver(semEtiquetaDeCliente).observe(raiz, {childList: true, subtree: true});
  cards.addEventListener('click', function (e) {
    var b = e.target.closest('.us-cli');
    if (!b) return;
    var c = b.getAttribute('data-cli'), cs = marcados(selCli), tira = !c || (cs.length === 1 && cs[0] === c);
    Array.prototype.forEach.call(selCli.options, function (o) { o.selected = !tira && o.value === c; });
    selCli.dispatchEvent(new Event('change', {bubbles: true}));
  });
  // o pé: os acessos que a planilha traz e não ligaram a usina nenhuma, com o mesmo "Mostrar"
  var soltos = document.getElementById('us-soltos');
  if (soltos) {
    soltos.innerHTML = acessos(SOLTOS, true);
    soltos.addEventListener('click', function (e) { var ver = e.target.closest('.us-ver'); if (ver) mostrar(ver, ''); });
  }
  // o endereço pode trazer a busca e a usina aberta: /?aba=usinas#q=texto&cliente=Nome&abre=id
  var p = new URLSearchParams(location.hash.slice(1));
  if (p.get('q')) campo.value = p.get('q');
  if (p.get('cliente')) {
    Array.prototype.forEach.call(selCli.options, function (o) { o.selected = o.value === p.get('cliente'); });
    selCli.dispatchEvent(new Event('change', {bubbles: true}));
  }
  if (p.get('abre')) aberta = Number(p.get('abre'));
  desenha();
})();
