/* A aba Usinas do Início (14/12/2026): a tabela das usinas, os cards de cliente, o filtro no padrão do Nexus
   (filtros-os.js, modo local) e a ficha no clique. A página traz os dados SEM senha: o bloco Acessos e senhas abre
   fechado e, aberto, pede ao servidor as senhas da ficha de uma vez (o servidor registra quem viu) e as mostra com o
   botão de copiar (21/12/2026; antes era um "Mostrar" por senha). Qualquer novo desenho da tabela as tira da tela. */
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
  var temLivro = raiz.getAttribute('data-livro') === 'ok', livroVazio = raiz.hasAttribute('data-livro-vazio');
  // a ficha da equipe (Base › Equipes) só abre para o administrador: para os outros o Ver a equipe não aparece
  var verEquipe = raiz.getAttribute('data-equipe');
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
  // cada assunto da ficha é um bloco (21/12/2026, Levi: "separasse em blocos [...] o quem cuida [...] destaca um pouco
  // esse bloco"); `classe` = o bloco que se destaca
  function secao(icone, titulo, extra, miolo, classe) {
    return '<section class="us-sec us-bloco' + (classe ? ' ' + classe : '') + '"><h3 class="us-sec-t"><i class="ph ph-' + icone + '" aria-hidden="true"></i>' + titulo +
      (extra ? '<small>' + extra + '</small>' : '') + '</h3>' + miolo + '</section>';
  }
  // o link de discar: só os dígitos, com o 55 do Brasil quando vem sem ele (como o `numero_para_discar` do COS)
  function discar(tel) {
    var d = String(tel || '').replace(/\D/g, '');
    if (d.length < 10) return '';
    return 'tel:+' + (d.indexOf('55') === 0 && d.length > 11 ? d : '55' + d);
  }
  function fone(rotulo, tel) {
    var h = discar(tel);
    return '<span class="us-fone">' + rotulo + ' ' + (h ? '<a href="' + h + '">' + esc(tel) + '</a>' : esc(tel)) + '</span>';
  }
  // o nome com a marca de desligado (a única cor do bloco: pede correção no cadastro)
  function pessoa(nome, desligado) {
    return nome ? esc(nome) + (desligado ? '<span class="us-desligado"> · Desligado</span>' : '') : '';
  }
  // a equipe como o cartão da intranet (21/12/2026, Levi: "Queria uma visão parecida com essa, mostrando se o cara foi
  // desligado ou não"): o nome e a base, o Ver a equipe, cada pessoa com o cargo e os dois celulares (o desligado por
  // último, marcado) e as outras usinas da mesma equipe, que abrem a ficha delas
  function equipe(u) {
    if (!u.eq) return '<div class="us-eqp"><p class="us-tec-falta">' + falta('sem equipe') + '</p></div>';
    var cab = '<div class="us-eqp-cab"><p class="us-eqp-t"><i class="ph ph-users" aria-hidden="true"></i><b>' + 'Equipe ' + esc(u.eq) + '</b>' +
      (u.eb ? ' <span>' + '· base ' + esc(u.eb) + '</span>' : '') + '</p>' +
      (u.ei && verEquipe ? '<a class="us-eqp-ver" href="' + esc(verEquipe) + u.ei + '">Ver a equipe</a>' : '') + '</div>';
    var gente = u.tn.length ? '<ul class="us-tecs">' + u.tn.map(function (t) {
      // o nome e o cargo encolhem com reticências; o Desligado nunca (era cortado nas telas de notebook)
      return '<li class="us-tec"><p class="us-tec-l"><span class="us-tec-nc"><b>' + esc(t.n) + '</b>' + (t.c ? ' · ' + esc(t.c) : '') + '</span>' +
        (t.d ? '<span class="us-desligado">· Desligado</span>' : '') + '</p>' +
        '<p class="us-tec-f">' + (t.tc ? fone('corporativo', t.tc) : '<span class="us-selo">Sem celular corporativo registrado</span>') +
        (t.tp ? fone('pessoal', t.tp) : '') + '</p></li>';
    }).join('') + '</ul>' : '<p class="us-tec-falta">' + falta('Nenhum técnico na equipe desta usina.') + '</p>';
    var mesma = u.ei ? U.filter(function (o) { return o.ei === u.ei && o.id !== u.id; }) : [];
    var pe = mesma.length ? '<p class="us-mesma"><span>Mesma equipe:</span>' + mesma.map(function (o) {
      return '<button type="button" class="us-mesma-u" data-abre="' + o.id + '">' + esc(o.n) + '</button>';
    }).join('') + '</p>' : '';
    return '<div class="us-eqp">' + cab + gente + pe + '</div>';
  }
  // o botão de copiar (Levi, 21/12/2026: "bota botões de copiar"): no ID ou endereço, no usuário, na senha e na nota
  function copiar(v) {
    return v ? '<button type="button" class="us-copiar" data-copia="' + esc(v) + '" title="Copiar" aria-label="Copiar"><i class="ph ph-copy" aria-hidden="true"></i></button>' : '';
  }
  // a senha chega quando o bloco abre; até lá, os pontos (e o que não tem senha nem nota, o traço)
  function senha(a) {
    return a.p ? '<span class="us-senha" data-r="' + esc(a.r) + '">••••••••</span>' : '<span class="us-zero">—</span>';
  }
  // o endereço que é um site abre noutra aba (só http/https: o texto vem de uma planilha); à vista fica o servidor
  function endereco(e) {
    if (!e) return '<span class="us-zero">—</span>';
    var m = /^https?:\/\/([^\/?#\s]+)/i.exec(e);
    return m ? '<a class="us-site" href="' + esc(e) + '" target="_blank" rel="noopener noreferrer" title="' + esc(e) + '">' + esc(m[1]) + '</a>'
      : '<span title="' + esc(e) + '">' + esc(e) + '</span>';
  }
  // `origem`: o acesso do cliente e o solto dizem de onde vieram na planilha (o rótulo; no solto, também a aba); o da
  // usina diz o nome da planilha quando veio de mais de um ('nome': a Boa Esperança do Sul 1 e 2 recebe o "IA" e o "IB")
  function acessos(lista, origem) {
    return '<table class="us-ac"><thead><tr><th>Acesso</th><th>ID ou endereço</th><th>Usuário</th><th>Senha</th></tr></thead><tbody>' +
      lista.map(function (a) {
        var de = origem === 'nome' ? esc(a.o) : origem ? junta([esc(a.a), esc(a.o)]) : '';
        // o texto que a busca do bloco procura: o acesso, de onde veio, o endereço e o usuário (a senha e a nota, nunca)
        return '<tr data-busca="' + esc(norm([a.s, a.o, a.a, a.e, a.u].join(' '))) + '"><td><span class="us-an">' + esc(a.s) + '</span>' + (de ? '<small>' + de + '</small>' : '') + '</td><td class="us-mono"><span class="us-cel">' + endereco(a.e) + copiar(a.e) +
          '</span></td><td class="us-mono"><span class="us-cel">' + (a.u ? '<span title="' + esc(a.u) + '">' + esc(a.u) + '</span>' + copiar(a.u) : '<span class="us-zero">—</span>') + '</span></td><td class="us-s">' + senha(a) + '</td></tr>';
      }).join('') + '</tbody></table>';
  }
  // o bloco Acessos e senhas abre fechado; aberto, já mostra as senhas (Levi: "deixa recolhido. Se a pessoa quiser,
  // ela expande e já mostra"). A busca (21/12/2026, Levi: "na mesma linha do título [...] uma barra para pesquisar
  // [...] como se estivesse filtrando mesmo a tabela") fica FORA do summary, posta sobre a vaga que ele guarda à direita:
  // dentro dele, digitar abriria e fecharia o bloco
  function contaDeAcessos(n) { return n + (n === 1 ? ' acesso' : ' acessos'); }
  function blocoDeAcessos(id, n, miolo) {
    return '<div class="us-ac-caixa' + (n ? ' us-ac-caixa--busca' : '') + '" data-n="' + n + '"><details class="us-sec us-bloco us-bloco--ac" data-usina="' + id + '"><summary class="us-sec-t"><i class="ph ph-key" aria-hidden="true"></i>Acessos e senhas' +
      '<small>da planilha de senhas do COS' + (n ? ' · <span class="us-ac-n">' + contaDeAcessos(n) + '</span><span class="us-dica"> · abra para ver as senhas</span>' : '') + '</small>' +
      (n ? '<span class="us-ac-vaga" aria-hidden="true"></span>' : '') +
      '<i class="ph ph-caret-down us-abre" aria-hidden="true"></i></summary><div class="us-ac-miolo">' +
      (n ? '<p class="us-nada us-ac-vazio" hidden>Nenhum acesso com esse texto.</p>' : '') + miolo + '</div></details>' +
      (n ? '<input class="us-ac-busca" type="search" placeholder="Buscar acesso, endereço ou usuário" aria-label="Buscar nos acessos desta usina" autocomplete="off" spellcheck="false">' : '') +
      '</div>';
  }
  // filtra as linhas das tabelas do bloco; com o bloco fechado, abre (o toggle pede as senhas, como no clique)
  function filtraAcessos(caixa, texto) {
    var det = caixa.querySelector('details'), termos = norm(texto).split(/\s+/).filter(Boolean), n = Number(caixa.getAttribute('data-n')), vistos = 0;
    if (termos.length && !det.open) det.open = true;
    Array.prototype.forEach.call(det.querySelectorAll('table.us-ac>tbody>tr'), function (tr) {
      var busca = tr.getAttribute('data-busca') || '';
      var ok = termos.every(function (t) { return busca.indexOf(t) >= 0; });
      tr.hidden = !ok;
      if (ok) vistos++;
    });
    // a tabela (desta usina ou do cliente) sem nenhuma linha à vista sai com o título dela. Só as linhas da própria
    // tabela: a ficha mora no <tbody> da tabela das usinas, e um "tbody tr" solto pegava o cabeçalho
    Array.prototype.forEach.call(det.querySelectorAll('.us-ac2>div'), function (d) { d.hidden = !d.querySelector('table.us-ac>tbody>tr:not([hidden])'); });
    var conta = det.querySelector('.us-ac-n');
    if (conta) conta.textContent = termos.length ? vistos + ' de ' + n + (n === 1 ? ' acesso' : ' acessos') : contaDeAcessos(n);
    det.querySelector('.us-ac-vazio').hidden = !(termos.length && !vistos);
  }
  function ficha(u) {
    var doCli = DO_CLIENTE[u.cl] || [];
    var nomesDaPlanilha = u.ac.reduce(function (s, a) { if (s.indexOf(a.o) < 0) s.push(a.o); return s; }, []);
    var daUsina = u.ac.length ? '<div><p class="us-sub">Desta usina</p>' + acessos(u.ac, nomesDaPlanilha.length > 1 ? 'nome' : false) + '</div>' : '';
    var doCliente = doCli.length ? '<div><p class="us-sub">Do cliente ' + esc(u.cl) + '<span>valem para todas as usinas dele</span></p>' + acessos(doCli, true) + '</div>' : '';
    var ac = !temLivro ? '<p class="us-nada">O livro de acessos não foi lido agora.</p>'
      : livroVazio ? '<p class="us-nada">A planilha de senhas do COS ainda não foi enviada ao Nexus: o livro de acessos está vazio. O administrador envia em Livro de acessos, no pé da página.</p>'
      : daUsina || doCliente
        ? '<div class="us-ac2' + (daUsina && doCliente ? '' : ' us-ac2--uma') + '">' + daUsina + doCliente + '</div>' +
          (daUsina ? '' : '<p class="us-nada us-nada--abaixo">A planilha não tem acesso próprio desta usina, só os do cliente.</p>')
        : '<p class="us-nada">A planilha de senhas do COS não tem nenhum acesso desta usina nem do cliente ' + esc(u.cl) + '.</p>';
    var quem = '<div class="us-cps us-cps--2">' +
      cp('Gestor de contrato', pessoa(u.g, u.gd)) + cp('Supervisor de campo', pessoa(u.r, u.rd)) + '</div>' + equipe(u);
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
      '<button type="button" class="gc-btn gc-btn--contorno us-emg" data-emergencia="' + u.id + '" title="Hospital, bombeiros, polícia e a localização desta usina"><i class="emg-estrela" aria-hidden="true"></i><span>Emergência nesta usina</span></button>' +
      '<div class="us-tres">' + secao('users-three', 'Quem cuida', '', quem, 'us-bloco--quem') + secao('cpu', 'Equipamentos', '', equip) + secao('folder-open', 'Projetos e documentos', '', proj) + '</div>' +
      blocoDeAcessos(u.id, u.ac.length + doCli.length, ac) +
      '<p class="us-pe"><span>' + junta([esc(u.ci) + (u.uf ? ', ' + esc(u.uf) : ''), u.ap.length ? 'Também conhecida como ' + esc(u.ap.slice(0, 5).join(', ')) : '']) + '</span>' +
      '<a href="' + esc(raiz.getAttribute('data-prontuario')) + u.id + '">Abrir no Usinas 360°</a></p></div>';
  }
  // a usina passa pelos filtros e pela busca de agora?
  function passa(u) {
    var termos = norm(campo.value).split(/\s+/).filter(Boolean), cs = marcados(selCli), us = marcados(selUs);
    if (cs.length && cs.indexOf(u.cl || 'Sem cliente') < 0) return false;
    if (us.length && us.indexOf(String(u.id)) < 0) return false;
    for (var i = 0; i < selPessoas.length; i++) {
      var s = selPessoas[i], ms = marcados(s);
      var v = String(u[s.getAttribute('data-us-pessoa')] || '');
      if (/^sem /i.test(v)) v = '';                        // "Sem responsável O&M" do cadastro = sem o nome (usinas.nome_de)
      if (ms.length && ms.indexOf(v || s.getAttribute('data-sem')) < 0) return false;
    }
    return termos.every(function (t) { return u.busca.indexOf(t) >= 0; });
  }
  // a Mesma equipe abre a ficha da outra usina; se um filtro a esconde, os filtros e a busca saem
  function abrirUsina(id) {
    var u = U.filter(function (x) { return x.id === id; })[0];
    if (!u) return;
    if (!passa(u)) {
      campo.value = '';
      [selCli, selUs].concat(selPessoas).forEach(function (s) {
        if (!marcados(s).length) return;
        Array.prototype.forEach.call(s.options, function (o) { o.selected = false; });
        s.dispatchEvent(new Event('change', {bubbles: true}));
      });
    }
    aberta = id;
    desenha();
    var tr = corpo.querySelector('tr.us-l[data-id="' + id + '"]');
    if (tr) tr.scrollIntoView({block: 'start'});
  }
  function desenha() {
    var lista = U.filter(passa);
    if (lista.length === 1) aberta = lista[0].id;
    conta.innerHTML = lista.length === U.length ? '<b>' + U.length + '</b> usinas' : '<b>' + lista.length + '</b> de ' + U.length + ' usinas';
    vazio.hidden = lista.length > 0;
    vazio.textContent = lista.length ? '' : 'Nenhuma usina com esse filtro. Tire um filtro ou mude a busca.';
    corpo.innerHTML = lista.map(function (u) {
      var ab = u.id === aberta, ativos = u.tn.filter(function (t) { return !t.d; });
      return '<tr class="us-l' + (ab ? ' us-aberta' : '') + '" data-id="' + u.id + '" tabindex="0" aria-expanded="' + ab + '">' +
        '<td class="us-u"><i class="us-seta ph ph-caret-' + (ab ? 'down' : 'right') + '" aria-hidden="true"></i><span class="us-nome">' + esc(u.n) + '</span></td>' +
        '<td class="us-some2">' + (u.c ? '<span class="us-cod">' + esc(u.c) + '</span>' : nada('—')) + '</td>' +
        '<td class="us-some us-pq">' + esc(u.cl) + '</td>' +
        '<td class="us-forte us-pq">' + (u.mw ? '<span class="us-n">' + String(u.mw.toFixed(2)).replace('.', ',') + '</span>' : '<span class="us-zero">—</span>') + '</td>' +
        '<td class="us-forte us-pq">' + n(u.inv) + '</td>' +
        '<td class="us-eq us-pq">' + (u.eq ? esc(u.eq) : falta('sem equipe')) + '</td>' +
        '<td>' + (ativos.length ? esc(ativos.map(function (t) { return t.n; }).join(', ')) : falta('sem técnico')) + '</td>' +
        '<td>' + esc(u.r) + '</td><td>' + esc(u.g) + '</td></tr>' +
        (ab ? '<tr class="us-ficha"><td colspan="9">' + ficha(u) + '</td></tr>' : '');
    }).join('');
  }
  // o bloco aberto pede as senhas dele de uma vez; `usina` = a ficha aberta (vai ao registro de quem viu)
  function recado(caixa, texto) {
    var e = caixa.querySelector('.us-erro');
    if (!texto) { if (e) e.remove(); return; }
    if (!e) { e = document.createElement('p'); e.className = 'us-erro'; e.setAttribute('role', 'alert'); caixa.insertBefore(e, caixa.children[1] || null); }
    e.textContent = texto;
  }
  function preenche(s, i) {
    var td = s.parentNode;
    s.textContent = i.senha || '—';
    s.classList.add('us-senha--vista');
    s.removeAttribute('data-r');
    if (i.senha) s.insertAdjacentHTML('afterend', copiar(i.senha));
    if (i.nota) td.insertAdjacentHTML('beforeend', '<div class="us-nota"><span>' + esc(i.nota) + '</span>' + copiar(i.nota) + '</div>');
  }
  function revelar(caixa, usina) {
    var pontos = caixa.querySelectorAll('.us-senha[data-r]');
    if (!pontos.length || caixa.getAttribute('data-pedindo')) return;
    caixa.setAttribute('data-pedindo', '1'); recado(caixa, '');
    var pedido = 'codigo=' + encodeURIComponent(raiz.getAttribute('data-codigo')) + '&usina=' + (usina || '') +
      Array.prototype.map.call(pontos, function (s) { return '&ref=' + encodeURIComponent(s.getAttribute('data-r')); }).join('');
    fetch(raiz.getAttribute('data-mostrar'), {method: 'POST', credentials: 'same-origin',
      headers: {'Content-Type': 'application/x-www-form-urlencoded', 'Accept': 'application/json'}, body: pedido})
      .then(function (r) { return r.json().catch(function () { return {ok: false, erro: 'A sessão venceu: recarregue a página.'}; }); })
      .then(function (j) {
        caixa.removeAttribute('data-pedindo');
        if (!j.ok) { recado(caixa, j.erro || 'As senhas não vieram. Feche e abra de novo.'); return; }
        var por = {};
        (j.itens || []).forEach(function (i) { por[i.ref] = i; });
        Array.prototype.forEach.call(pontos, function (s) { var i = por[s.getAttribute('data-r')]; if (i) preenche(s, i); });
      })
      .catch(function () { caixa.removeAttribute('data-pedindo'); recado(caixa, 'Sem resposta do servidor. Feche e abra de novo.'); });
  }
  // copiar: o valor vai à área de transferência e o botão confirma por um instante
  function copia(btn) {
    var v = btn.getAttribute('data-copia') || '', feito = function () {
      btn.classList.add('us-copiado'); btn.title = 'Copiado';
      setTimeout(function () { btn.classList.remove('us-copiado'); btn.title = 'Copiar'; }, 1400);
    };
    if (navigator.clipboard && window.isSecureContext) { navigator.clipboard.writeText(v).then(feito, function () {}); return; }
    var t = document.createElement('textarea'); t.value = v; t.setAttribute('readonly', ''); t.style.position = 'fixed'; t.style.opacity = '0';
    document.body.appendChild(t); t.select();
    try { document.execCommand('copy'); feito(); } catch (e) { /* sem a área de transferência: o texto segue à vista */ }
    t.remove();
  }
  corpo.addEventListener('click', function (e) {
    var cp = e.target.closest('.us-copiar');
    if (cp) { copia(cp); return; }
    var outra = e.target.closest('[data-abre]');
    if (outra) { abrirUsina(Number(outra.getAttribute('data-abre'))); return; }
    if (e.target.closest('.us-ficha')) return;
    var tr = e.target.closest('.us-l');
    if (!tr) return;
    var id = Number(tr.dataset.id);
    aberta = aberta === id ? null : id;
    desenha();
  });
  // o toggle não sobe: escuta na descida. O bloco aberto pede as senhas dele
  corpo.addEventListener('toggle', function (e) {
    var c = e.target;
    if (c.classList && c.classList.contains('us-bloco--ac') && c.open) revelar(c, aberta);
  }, true);
  corpo.addEventListener('keydown', function (e) {
    var b = e.target.closest('.us-ac-busca');
    if (b && e.key === 'Escape') { b.value = ''; filtraAcessos(b.closest('.us-ac-caixa'), ''); return; }
    if ((e.key === 'Enter' || e.key === ' ') && e.target.classList.contains('us-l')) { e.preventDefault(); e.target.click(); }
  });
  corpo.addEventListener('input', function (e) {
    var b = e.target.closest('.us-ac-busca');
    if (b) filtraAcessos(b.closest('.us-ac-caixa'), b.value);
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
  // o pé: os acessos que a planilha traz e não ligaram a usina nenhuma; aberto, mostra as senhas como o bloco da ficha
  var soltos = document.getElementById('us-soltos');
  if (soltos) {
    soltos.innerHTML = acessos(SOLTOS, true);
    var dobra = soltos.closest('details');
    dobra.addEventListener('toggle', function () { if (dobra.open) revelar(dobra, ''); });
    soltos.addEventListener('click', function (e) { var cp = e.target.closest('.us-copiar'); if (cp) copia(cp); });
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
