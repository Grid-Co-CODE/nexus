/* Comando → Caixa de entrada: as demandas entre setores (12/11/2026; comando/_demandas.html). Troca a aba, o filtro e a
   demanda aberta sem recarregar; abre a Nova demanda, filtra a pessoa e o tema pelo setor, traz as OS das usinas
   escolhidas e abre o card da OS. Sem este arquivo a lista aparece inteira e os formulários gravam do mesmo jeito. */
/* A Nova demanda (12/11/2026), de qualquer caixa desde 13/11/2026: o diálogo da Caixa de entrada e a aba "Pedir a um
   setor" da janela da conversa da usina, no prontuário (comando/_demanda_nova.html). `dlg` = a caixa em volta dos campos,
   com o `data-pessoas-url` e o `data-os-url`. Devolve {carregarPessoas}: a lista de quem recebe vem quando a caixa abre. */
window.NexusDemandaNova = function (dlg) {
  'use strict';
  // ── a Nova demanda ────────────────────────────────────────────────────────────────────────────────────────────────
  var fSetor = dlg.querySelector('[data-dm-f-setor]'), fPessoa = dlg.querySelector('[data-dm-f-pessoa]');
  var fTema = dlg.querySelector('[data-dm-f-tema]'), fPrazo = dlg.querySelector('[data-dm-f-prazo]');
  var prazoTexto = fPrazo.textContent, erroPessoas = dlg.querySelector('[data-dm-f-pessoas-erro]');
  // as opções guardadas: a lista se refaz pelo setor (esconder <option> não vale em todo navegador)
  function guardar(sel) {
    return Array.prototype.slice.call(sel.options).filter(function (o) { return o.value; }).map(function (o) { return o.cloneNode(true); });
  }
  var pessoas = [], temas = guardar(fTema), carregou = false;

  // quem recebe vem ao abrir (os nomes são do pessoal do Fracttal: a Caixa não o lê ao abrir)
  function carregarPessoas() {
    if (carregou) return;
    fetch(dlg.getAttribute('data-pessoas-url'), {credentials: 'same-origin'})
      .then(function (r) { return r.json(); })
      .then(function (j) {
        var lista = j.pessoas || [], setores = {};
        if (!j.ok || !(lista.length || (j.tecnicos || []).length)) {
          erroPessoas.textContent = !j.ok ? 'Não li a lista de pessoas agora: feche e abra de novo em instantes.'
            : 'Ainda não há pessoas com setor no Nexus para receber demandas (Base → Acessos → Pessoas e setores).';
          erroPessoas.hidden = false;
          fSetor.innerHTML = '<option value="">Sem setores</option>';
          return;
        }
        carregou = true; erroPessoas.hidden = true;
        // os técnicos de campo (25/12/2026): mais um setor na lista, com os temas do setor de quem pede (o servidor diz quais)
        var tecs = j.tecnicos || [], dosTec = j.temas_do_tecnico || [];
        if (tecs.length) {
          lista = lista.concat(tecs);
          temas = temas.concat(temas.filter(function (o) { return dosTec.indexOf(o.value) >= 0; }).map(function (o) {
            var c = o.cloneNode(true);
            c.setAttribute('data-setor', String(tecs[0].setor_id)); c.setAttribute('data-area', ''); c.setAttribute('data-repete', '1');
            return c;
          }));
        }
        pessoas = lista.map(function (p) {
          setores[p.setor_id] = p.setor_nome;
          var o = document.createElement('option');
          o.value = p.hmac; o.setAttribute('data-setor', String(p.setor_id)); o.textContent = p.nome + ' · ' + p.setor_nome;
          // as áreas da pessoa (15/11/2026: na área Chamados, só quem o setor marcou)
          o.setAttribute('data-areas', (p.areas || []).join('|'));
          return o;
        });
        fSetor.innerHTML = '';
        var v = document.createElement('option'); v.value = ''; v.textContent = 'Escolha o setor'; fSetor.appendChild(v);
        // a área do setor vira mais uma escolha ("Chamados", dentro da Performance; 14/11/2026): o valor leva o setor e a
        // área ("2:Chamados"), as pessoas são as do setor e os temas, os da área
        temas.forEach(function (o) {
          var a = o.getAttribute('data-area'), s = o.getAttribute('data-setor');
          if (a && setores[s]) setores[s + ':' + a] = a;
        });
        Object.keys(setores).sort(function (a, b) { return setores[a].localeCompare(setores[b], 'pt-BR'); }).forEach(function (sid) {
          var o = document.createElement('option'); o.value = sid; o.textContent = setores[sid]; fSetor.appendChild(o);
        });
        // sem setor escolhido, a pessoa se escolhe da lista inteira (escolher a pessoa acerta o setor)
        refazer(fPessoa, pessoas, '', 'Escolha a pessoa');
        fPessoa.options[0].textContent = 'Escolha a pessoa';
        // o setor que veio preenchido (o "Fazer" do diagnóstico do dia, 14/11/2026): escolhido, com as pessoas e os temas dele
        var preSetor = dlg.getAttribute('data-pre-setor');
        if (preSetor && setores[preSetor]) { fSetor.value = preSetor; fSetor.dispatchEvent(new Event('change')); }
        dlg.removeAttribute('data-pre-setor');
        // o tema que veio escolhido (15/11/2026, o "Fazer" do diagnóstico: "não preenche o tema"), se é do setor escolhido
        var preTema = dlg.getAttribute('data-pre-tema');
        if (preTema && Array.prototype.some.call(fTema.options, function (o) { return o.value === preTema; })) {
          fTema.value = preTema; fTema.dispatchEvent(new Event('change'));
        }
        dlg.removeAttribute('data-pre-tema');
      })
      .catch(function () {
        erroPessoas.textContent = 'Não li a lista de pessoas agora: feche e abra de novo em instantes.';
        erroPessoas.hidden = false;
      });
  }
  function refazer(sel, todas, setor, vazio) {
    var antes = sel.value;
    sel.innerHTML = '';
    var base = String(setor || '').split(':')[0], area = String(setor || '').split(':').slice(1).join(':');
    var naArea = function (o) { return (o.getAttribute('data-areas') || '').split('|').indexOf(area) >= 0; };
    // a área com gente marcada mostra só ela; sem ninguém marcado, o setor inteiro
    var soDaArea = area && todas.some(function (o) { return o.hasAttribute('data-areas') && o.getAttribute('data-setor') === base && naArea(o); });
    var lista = todas.filter(function (o) {
      if (setor ? o.getAttribute('data-setor') !== base : o.hasAttribute('data-repete')) return false;
      if (o.hasAttribute('data-areas')) return !soDaArea || naArea(o);
      // o tema da área só na área; o do setor, só no setor
      return !o.hasAttribute('data-area') || !setor || (o.getAttribute('data-area') || '') === area;
    });
    var v = document.createElement('option'); v.value = '';
    v.textContent = !setor ? 'Escolha o setor primeiro' : (lista.length ? vazio : 'Este setor ainda não tem ' + (sel === fTema ? 'tema' : 'pessoa'));
    sel.appendChild(v);
    lista.forEach(function (o) { sel.appendChild(o.cloneNode(true)); });
    sel.value = lista.some(function (o) { return o.value === antes; }) ? antes : '';
  }
  // o desligamento programado (05/12/2026): a data e a hora desejadas aparecem, obrigatórias, só nesse tema; e a descrição
  // pede o motivo
  var fDeslig = dlg.querySelector('[data-dm-f-deslig]'), fDesligIn = fDeslig && fDeslig.querySelector('input');
  var fDesc = dlg.querySelector('textarea[name="descricao"]'), descPh = fDesc ? fDesc.placeholder : '';
  function desligamento() {
    if (!fDeslig) return;
    var o = fTema.selectedOptions && fTema.selectedOptions[0];
    var sim = !!(o && o.getAttribute('data-desligamento'));
    fDeslig.hidden = !sim;
    fDesligIn.required = sim;
    if (fDesc) fDesc.placeholder = sim ? 'O motivo do desligamento e o que será feito na usina' : descPh;
  }
  function prazo() {
    desligamento();
    var o = fTema.selectedOptions && fTema.selectedOptions[0];
    var ate = o && o.getAttribute('data-ate');
    if (ate) { fPrazo.innerHTML = ''; fPrazo.appendChild(document.createTextNode('Resposta até ')); var b = document.createElement('b'); b.textContent = ate; fPrazo.appendChild(b); }
    else fPrazo.textContent = prazoTexto;
  }
  fSetor.addEventListener('change', function () {
    refazer(fPessoa, pessoas, fSetor.value, 'Escolha a pessoa');
    refazer(fTema, temas, fSetor.value, 'Escolha o tema');
    prazo();
  });
  // escolher a pessoa primeiro acerta o setor
  fPessoa.addEventListener('change', function () {
    var o = fPessoa.selectedOptions && fPessoa.selectedOptions[0];
    var s = o && o.getAttribute('data-setor');
    if (s && fSetor.value.split(':')[0] !== s) { fSetor.value = s; var p = fPessoa.value; fSetor.dispatchEvent(new Event('change')); fPessoa.value = p; }
  });
  fTema.addEventListener('change', prazo);
  refazer(fTema, temas, fSetor.value, 'Escolha o tema');
  desligamento();

  // as usinas: a busca filtra a lista; marcar traz as OS delas
  var busca = dlg.querySelector('[data-dm-f-busca]'), caixa = dlg.querySelector('[data-dm-f-usinas]');
  var fixa = dlg.querySelector('[data-dm-f-usina-fixa]');
  var fOs = dlg.querySelector('[data-dm-f-os]'), osDica = dlg.querySelector('[data-dm-f-os-dica]'), dicaOs = osDica.textContent;
  // a lista recolhida: abre quando a pessoa digita e mostra só o que bate; as marcadas viram etiquetas embaixo da busca
  // (o clique na etiqueta desmarca). Esc limpa a busca e recolhe (14/11/2026, Levi: "eu quero que fique recolhido")
  var marcadasEl = dlg.querySelector('[data-dm-f-marcadas]');
  function etiquetas() {
    if (!marcadasEl) return;
    marcadasEl.innerHTML = '';
    caixa.querySelectorAll('input:checked').forEach(function (i) {
      var b = document.createElement('button');
      b.type = 'button'; b.className = 'dm-chip'; b.setAttribute('data-dm-f-tira', i.value);
      b.title = 'Tirar esta usina';
      b.appendChild(document.createTextNode(i.parentNode.textContent.trim() + ' '));
      var x = document.createElement('span'); x.setAttribute('aria-hidden', 'true'); x.textContent = '×'; b.appendChild(x);
      marcadasEl.appendChild(b);
    });
  }
  function recolher(sim) {
    caixa.hidden = sim;
    busca.setAttribute('aria-expanded', sim ? 'false' : 'true');
  }
  if (busca && marcadasEl) {
    recolher(true);
    busca.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape' && busca.value) { ev.preventDefault(); ev.stopPropagation(); busca.value = ''; recolher(true); }
    });
    marcadasEl.addEventListener('click', function (ev) {
      var b = ev.target.closest('[data-dm-f-tira]');
      if (!b) return;
      var i = caixa.querySelector('input[value="' + b.getAttribute('data-dm-f-tira') + '"]');
      if (i) { i.checked = false; caixa.dispatchEvent(new Event('change')); }
    });
  }
  if (busca) busca.addEventListener('input', function () {
    var q = busca.value.trim().toLowerCase();
    if (marcadasEl) recolher(!q);
    caixa.querySelectorAll('.dm-usina').forEach(function (u) {
      u.hidden = marcadasEl ? (q && u.textContent.toLowerCase().indexOf(q) < 0)
        : (q && u.textContent.toLowerCase().indexOf(q) < 0 && !u.querySelector('input').checked);
    });
  });
  var pedido = 0;
  function trazerOs(ids) {
    var antes = fOs.value || dlg.getAttribute('data-pre-os') || '', n = ++pedido;
    dlg.removeAttribute('data-pre-os');
    fOs.innerHTML = '<option value="">Sem OS</option>';
    if (!ids.length) { osDica.textContent = dicaOs; return; }
    osDica.textContent = 'Buscando as OS…';
    fetch(dlg.getAttribute('data-os-url') + '?usinas=' + encodeURIComponent(ids.join(',')), {credentials: 'same-origin'})
      .then(function (r) { return r.json(); })
      .then(function (j) {
        if (n !== pedido) return;
        (j.os || []).forEach(function (o) {
          var op = document.createElement('option'); op.value = o.os; op.textContent = o.rotulo; fOs.appendChild(op);
        });
        if ((j.os || []).some(function (o) { return String(o.os) === antes; })) fOs.value = antes;
        osDica.textContent = !j.ok ? 'Não li as OS agora: dá para enviar sem OS.'
          : (j.os.length ? 'Só as OS das usinas marcadas (as abertas e em verificação).' : 'Nenhuma OS aberta nessas usinas.');
      })
      .catch(function () { if (n === pedido) osDica.textContent = 'Não li as OS agora: dá para enviar sem OS.'; });
  }
  if (caixa) caixa.addEventListener('change', function () {
    etiquetas();
    trazerOs(Array.prototype.slice.call(caixa.querySelectorAll('input:checked')).map(function (i) { return i.value; }));
  });
  if (fixa) trazerOs([fixa.value]);

  // os anexos: o limite conferido antes de enviar (o servidor confere de novo)
  var fAnx = dlg.querySelector('[data-dm-f-anexos]'), erro = dlg.querySelector('[data-dm-f-anexos-erro]');
  fAnx.addEventListener('change', function () {
    var mb = 1024 * 1024, fs = Array.prototype.slice.call(fAnx.files || []), total = 0, msg = '';
    var maxMb = +fAnx.getAttribute('data-max-mb'), maxN = +fAnx.getAttribute('data-max-arquivos'), maxT = +fAnx.getAttribute('data-max-total');
    fs.forEach(function (f) { total += f.size; if (!msg && f.size > maxMb * mb) msg = f.name + ' passa de ' + maxMb + ' MB.'; });
    if (!msg && fs.length > maxN) msg = 'São até ' + maxN + ' arquivos.';
    if (!msg && total > maxT * mb) msg = 'Os anexos passam de ' + maxT + ' MB juntos.';
    erro.textContent = msg; erro.hidden = !msg;
    fAnx.setCustomValidity(msg);
  });
  return {carregarPessoas: carregarPessoas};
};

(function () {
  'use strict';
  var raiz = document.querySelector('[data-dm]');
  if (!raiz) return;
  var abaAtual = raiz.getAttribute('data-aba') || 'para';
  var filtroDe = {};          // o filtro escolhido em cada aba

  function painel(aba) { return raiz.querySelector('[data-dm-painel="' + aba + '"]'); }
  function linhas(aba) { return Array.prototype.slice.call(painel(aba).querySelectorAll('[data-dm-linha]')); }

  function passa(l, aba) {
    var f = filtroDe[aba] || 'abertas';
    if ((' ' + (l.getAttribute('data-f') || '') + ' ').indexOf(' ' + f + ' ') < 0) return false;
    if (aba !== 'setor') return true;
    var p = painel(aba), sp = p.querySelector('[data-dm-pessoa]'), st = p.querySelector('[data-dm-tema]');
    if (sp && sp.value && l.getAttribute('data-para') !== sp.value) return false;
    if (st && st.value && l.getAttribute('data-tema') !== st.value) return false;
    return true;
  }

  function aplicar(aba) {
    var vistas = 0;
    linhas(aba).forEach(function (l) { var v = passa(l, aba); l.hidden = !v; if (v) vistas++; });
    var vazio = painel(aba).querySelector('[data-dm-vazio]');
    if (vazio) vazio.hidden = vistas > 0;
    painel(aba).querySelectorAll('[data-dm-filtro]').forEach(function (c) {
      c.setAttribute('aria-pressed', c.getAttribute('data-dm-filtro') === (filtroDe[aba] || 'abertas') ? 'true' : 'false');
    });
  }

  // a demanda abre na própria linha (13/11/2026, Levi: "Gostei mais dessa versão abrindo o drill up"): o detalhe sai da
  // guarda e vai para um <li> logo abaixo da linha; uma aberta por vez; id vazio fecha
  var guarda = raiz.querySelector('[data-dm-guarda]');
  function fechar() {
    raiz.querySelectorAll('.dm-exp').forEach(function (li) {
      var a = li.querySelector('[data-dm-det]');
      if (a && guarda) { a.hidden = true; guarda.appendChild(a); }
      li.parentNode.removeChild(li);
    });
    raiz.querySelectorAll('[data-dm-linha][aria-expanded="true"]').forEach(function (l) { l.setAttribute('aria-expanded', 'false'); });
  }

  // o campo "Atrelar OS" (13/11/2026): as OS das usinas da demanda (as abertas e em verificação), sem as já atreladas;
  // vêm na 1ª vez que a demanda abre (a Caixa não lê o retrato das OS ao abrir)
  function trazerOsDaDemanda(sel) {
    if (sel.getAttribute('data-carregado')) return;
    sel.setAttribute('data-carregado', '1');
    var ja = (sel.getAttribute('data-ja') || '').split(',');
    fetch(raiz.getAttribute('data-os-url') + '?usinas=' + encodeURIComponent(sel.getAttribute('data-usinas') || ''),
          {credentials: 'same-origin'})
      .then(function (r) { return r.json(); })
      .then(function (j) {
        var novas = (j.os || []).filter(function (o) { return ja.indexOf(String(o.os)) < 0; });
        novas.forEach(function (o) {
          var op = document.createElement('option'); op.value = o.os; op.textContent = o.rotulo; sel.appendChild(op);
        });
        if (!j.ok) sel.options[0].textContent = 'Não li as OS agora';
        else if (!novas.length) sel.options[0].textContent = 'Nenhuma outra OS aberta nas usinas';
      })
      .catch(function () { sel.options[0].textContent = 'Não li as OS agora'; });
  }

  function abrir(id) {
    fechar();
    var l = id && painel(abaAtual) && painel(abaAtual).querySelector('[data-dm-linha="' + id + '"]');
    var a = id && raiz.querySelector('[data-dm-det="' + id + '"]');
    if (l && a && !l.hidden) {
      var li = document.createElement('li');
      li.className = 'dm-exp'; li.id = 'dm-exp-' + id;
      li.appendChild(a); a.hidden = false;
      l.parentNode.insertBefore(li, l.nextSibling);
      l.setAttribute('aria-expanded', 'true'); l.setAttribute('aria-controls', li.id);
      a.querySelectorAll('[data-dm-os-sel]').forEach(trazerOsDaDemanda);
      // o que abriu cabe na tela: se passar do fim, rola até ele (o que é maior que a tela começa pela linha)
      var r = li.getBoundingClientRect();
      if (r.bottom > window.innerHeight && li.scrollIntoView) {
        if (r.height + 90 > window.innerHeight) l.scrollIntoView({block: 'start'}); else li.scrollIntoView({block: 'nearest'});
      }
    } else id = '';
    // os formulários do detalhe voltam para a aba que está aberta
    if (a) a.querySelectorAll('input[name="aba"]').forEach(function (i) { i.value = abaAtual; });
    if (window.history && history.replaceState) {
      var u = new URL(window.location.href);
      u.searchParams.set('dem', abaAtual);
      if (id) u.searchParams.set('d', id); else u.searchParams.delete('d');
      // o #demandas só com uma demanda aberta ou se já veio no endereço: posto na carga, a página abria rolada (25/12/2026)
      history.replaceState(null, '', u.pathname + u.search + (id || location.hash ? '#demandas' : ''));
    }
  }

  function trocarAba(aba, id) {
    abaAtual = aba;
    raiz.setAttribute('data-aba', aba);
    raiz.querySelectorAll('[data-dm-aba]').forEach(function (b) {
      b.setAttribute('aria-selected', b.getAttribute('data-dm-aba') === aba ? 'true' : 'false');
    });
    raiz.querySelectorAll('[data-dm-painel]').forEach(function (p) { p.hidden = p.getAttribute('data-dm-painel') !== aba; });
    // a aba dos Temas do setor (13/11/2026): sem lista nem detalhe; a tabela ocupa a largura
    raiz.classList.toggle('dm--temas', aba === 'temas');
    // na aba dos temas, só os temas: os números, os avisos e o bloco dos insights saem (13/11/2026, Levi)
    document.querySelectorAll('[data-cx-fora-temas]').forEach(function (e) { e.hidden = aba === 'temas'; });
    if (aba === 'temas') {
      if (window.history && history.replaceState) {
        var u = new URL(window.location.href);
        u.searchParams.set('dem', 'temas'); u.searchParams.delete('d');
        history.replaceState(null, '', u.pathname + u.search + '#demandas');
      }
      return;
    }
    // a demanda pedida (?d=) pode estar fora do filtro "Abertas" (a que acabou de ser concluída): vai para o filtro dela
    var alvo = id && painel(aba).querySelector('[data-dm-linha="' + id + '"]');
    if (alvo) {
      var fs = (alvo.getAttribute('data-f') || '').split(' ').filter(Boolean);
      if (fs.length && fs.indexOf(filtroDe[aba] || 'abertas') < 0) filtroDe[aba] = fs[0];
    }
    aplicar(aba);
    abrir(alvo ? id : '');
  }

  raiz.addEventListener('click', function (ev) {
    var b = ev.target.closest('[data-dm-aba]');
    if (b) { trocarAba(b.getAttribute('data-dm-aba')); return; }
    var c = ev.target.closest('[data-dm-filtro]');
    if (c) { filtroDe[abaAtual] = c.getAttribute('data-dm-filtro'); aplicar(abaAtual); abrir(''); return; }
    // o "+" do último tema abre a linha do tema novo; o "x" dela desiste (13/11/2026)
    var novo = raiz.querySelector('[data-dm-t-novo]'), mais = raiz.querySelector('[data-dm-t-mais]');
    if (ev.target.closest('[data-dm-t-mais]') && novo) {
      novo.hidden = false; if (mais) mais.hidden = true;
      var campo = novo.querySelector('input[name="tema"]'); if (campo) campo.focus();
      return;
    }
    if (ev.target.closest('[data-dm-t-cancelar]') && novo) {
      novo.hidden = true;
      novo.querySelectorAll('input[name="tema"]').forEach(function (i) { i.value = ''; });
      if (mais) { mais.hidden = false; mais.focus(); }
      return;
    }
    var o = ev.target.closest('[data-os-folio]');
    if (o && window.NexusOsCard) { ev.preventDefault(); NexusOsCard.abrirFolio(o.getAttribute('data-os-folio'), {status: ''}); return; }
    var l = ev.target.closest('[data-dm-linha]');
    if (l) alternar(l);
  });
  // clicar de novo na linha aberta fecha
  function alternar(l) {
    abrir(l.getAttribute('aria-expanded') === 'true' ? '' : l.getAttribute('data-dm-linha'));
  }
  raiz.addEventListener('keydown', function (ev) {
    var l = ev.target.closest && ev.target.closest('[data-dm-linha]');
    if (l && (ev.key === 'Enter' || ev.key === ' ')) { ev.preventDefault(); alternar(l); return; }
    // o Esc fecha a aberta e volta para a linha dela (de dentro do campo de resposta também)
    if (ev.key === 'Escape') {
      var aberta = raiz.querySelector('[data-dm-linha][aria-expanded="true"]');
      if (aberta && (ev.target === aberta || ev.target.closest('.dm-exp'))) { abrir(''); aberta.focus(); }
    }
  });
  raiz.addEventListener('change', function (ev) {
    if (ev.target.matches('[data-dm-pessoa], [data-dm-tema]')) { aplicar('setor'); abrir(''); }
  });
  // o duplo clique não manda duas vezes (o novo_id já protege o banco; isto evita a espera dobrada)
  document.addEventListener('submit', function (ev) {
    var f = ev.target;
    if (!f.matches('[data-dm-form], [data-dm-form-nova]')) return;
    if (f.getAttribute('data-enviando')) { ev.preventDefault(); return; }
    f.setAttribute('data-enviando', '1');
  });

  // o ?d= do endereço só entra no seletor se tiver a forma de um id (um link mexido não para o script)
  var sel = raiz.getAttribute('data-sel') || '';
  trocarAba(abaAtual, /^d[0-9a-f]{11}$/.test(sel) ? sel : '');

  // ── a Nova demanda (os campos: NexusDemandaNova, no alto deste arquivo) ──
  var dlg = document.getElementById('dm-nova'), botao = raiz.querySelector('[data-dm-nova]');
  if (!dlg || !botao) return;
  var nova = window.NexusDemandaNova(dlg);
  botao.addEventListener('click', function () {
    nova.carregarPessoas();
    if (dlg.showModal) dlg.showModal(); else dlg.setAttribute('open', '');
  });
  dlg.querySelectorAll('[data-dm-fechar]').forEach(function (b) { b.addEventListener('click', function () { dlg.close(); }); });
})();
