/* Base > Equipamentos das usinas, aba De-para (13/11/2026; a prévia aprovada: docs/mockups/equipamentos-e-depara, no
   repositório da plataforma). Levi: "no de para do equipamento, tem que ser possível editar o equipamento da usina".

   1. Os cartões: um por fonte que chega nas chaves da usina aberta (GET data-cartoes-url, JSON da rota
      equipamentos_fontes): a fonte, de onde a plataforma lê o cadastro, a situação e os alertas. A grade dos pares (a
      fonte, o fio, o cadastro) saiu em 10/12/2026: a ligação é na tabela dos inversores (ver 3).
   2. O lápis: o editor do inversor do CADASTRO (a estrutura do Nexus; o estado vem do <script id="dpx-dados">, o mesmo
      do editor da aba Equipamentos). Grava pelo mesmo Salvar (POST salvar_url, a usina inteira com o selo). Na chave que
      a plataforma ainda lê da aba Equipamentos, o Salvar pergunta (Levi, 13/11/2026: "Pergunta ao salvar"): as
      diferenças Nexus × aba do que está salvo, "Salvar e passar a valer na plataforma" (marca a chave no lugar da aba) ou
      "Salvar só no Nexus".
   3. O cartão não liga nada (10/12/2026). Levi, na União: "tem que ligar duas coisas duas vezes [...] inclui isso na
      parte da tabela de inversores", e depois, com o print dos 12 pares: "não precisa ter aquela ligação zona". A
      ligação é na tabela dos inversores, coluna Na fonte (cadastro-equipamentos.js); o cartão lista só o que sobra da
      fonte (sem inversor desta usina, nem escolhido na tabela: window.__eqTabela.quem) e o desconsiderado, com o
      Desconsiderar e o Desfazer, e a situação conta o escolhido na tabela ("12 escolhidos na tabela: falta Salvar").
      A janela da plataforma e o "Abrir na plataforma" saíram no mesmo dia.
   Nada aqui decide um par sozinho; a ponte com a plataforma é só de leitura. */
(function () {
  'use strict';
  /* o painel troca sem recarregar a página (30/11/2026, cadastro-equipamentos-abrir.js) e este script roda de novo: os
     ouvintes do document e da window da rodada anterior se calam */
  var VEZ = window.__eqVez = window.__eqVez || {}, minha = VEZ.depara = (VEZ.depara || 0) + 1;
  function viva() { return VEZ.depara === minha; }
  var raiz = document.getElementById('dpx');
  var dadosEl = document.getElementById('dpx-dados');
  var E = dadosEl ? JSON.parse(dadosEl.textContent) : null;
  var CARTOES = [];
  var toast = document.getElementById('eq-toast'), relogio = null;

  function $(s, r) { return (r || document).querySelector(s); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c];
    });
  }
  function avisar(texto, ok) {
    if (!toast) return;
    toast.textContent = texto;
    toast.className = 'fr-toast fr-toast--' + (ok ? 'ok' : 'erro');
    toast.hidden = false;
    clearTimeout(relogio);
    relogio = setTimeout(function () { toast.hidden = true; }, ok ? 6000 : 10000);
  }
  function kwp(v) {
    return v == null || v === '' ? '—' : Number(v).toLocaleString('pt-BR', {minimumFractionDigits: 1, maximumFractionDigits: 1});
  }

  /* ── 1. os cartões ─────────────────────────────────────────────────────────────────────────────────────────────── */
  /* o "Desconsiderar" (10/12/2026). Levi, na Segredo: "Quando tiver inversores sem par deve ter a opção de ignorar". O
     mesmo desconsiderar do Modo de-para da plataforma, gravado no estado dela: a leitura do inversor da fonte sai do tempo
     real e a linha fica apagada aqui, com o "Desfazer". Só na fonte que a plataforma diz que aceita (`desconsidera`) e
     com a tabela dos inversores na tela podendo gravar: é ela (cadastro-equipamentos.js) que tem o passe e grava */
  function podeDesconsiderar(c) {
    return !!(c.desconsidera && document.querySelector('#eq-editor[data-pode-gravar="1"]'));
  }
  function ativas(c) { return c.linhas.filter(function (l) { return l.modo !== 'desconsiderado'; }); }

  function situacao(c) {
    if (c.erro) return ['neutro', 'sem leitura'];
    var at = ativas(c);
    // o sem par que a tabela dos inversores já escolheu não conta como sem par: diz se falta Salvar ou só a leitura
    var esc_ = at.filter(function (l) { return l.modo === 'sem'; }).map(function (l) { return escolhido(c, l); });
    var aSalvar = esc_.filter(function (q) { return q && !q.salvo; }).length, salvos = esc_.filter(function (q) { return q && q.salvo; }).length;
    var sem = esc_.filter(function (q) { return !q; }).length;
    if (!sem && aSalvar) return ['alerta', aSalvar + (aSalvar === 1 ? ' escolhido na tabela: falta Salvar' : ' escolhidos na tabela: falta Salvar')];
    if (!sem && salvos) return ['neutro', salvos + (salvos === 1 ? ' salvo: liga na próxima leitura' : ' salvos: ligam na próxima leitura')];
    var ordem = at.filter(function (l) { return l.modo === 'ordem'; }).length;
    var cont = {};
    at.forEach(function (l) { if (l.alvo) cont[l.alvo.nome] = (cont[l.alvo.nome] || 0) + 1; });
    var rep = Object.keys(cont).filter(function (k) { return cont[k] > 1; }).length;
    if (sem) return ['alerta', sem + (sem === 1 ? ' inversor sem par' : ' inversores sem par')];
    if (ordem) return ['alerta', 'pela ordem: conferir'];
    if (rep) return ['alerta', rep === 1 ? '1 do cadastro com dois da fonte' : rep + ' do cadastro com dois da fonte'];
    if (at.length) return [c.luz === 'critico' ? 'critico' : 'ok', at.length + ' de ' + at.length + ' ligados'];
    if (c.sem_leitura && c.edita_inversor) return ['neutro', 'sem a lista da fonte'];
    var a = (c.alertas || []).filter(function (x) { return x.nivel !== 'info'; })[0];
    return [c.luz, a ? (a.nivel === 'critico' ? 'falta' : 'atenção') : 'ok'];
  }

  function cartao(c, ci) {
    var st = situacao(c);
    var h = '<details class="dpx-fonte"' + (st[0] !== 'ok' ? ' open' : '') + '>' +
      '<summary><span class="dpx-ico"><i class="ph ph-broadcast" aria-hidden="true"></i></span>' +
      '<span class="dpx-fonte-nome"><b>' + esc(c.fonte_nome) + '</b><span class="gc-dado">' + esc(c.usina) + '</span></span>' +
      '<span class="dpx-cad" title="De onde a plataforma lê o cadastro desta chave">' + (c.no_lugar_da_aba ? 'cadastro do Nexus' : 'cadastro da aba Excel') + '</span>' +
      '<span class="gc-status gc-status--' + st[0] + '" data-dpx-chip="' + ci + '">' + esc(st[1]) + '</span></summary>';
    var alertas = (c.alertas || []).filter(function (a) { return a.nivel !== 'info' || c.provisorio !== a.texto; });
    if (alertas.length) {
      h += '<ul class="dpx-alertas">' + alertas.map(function (a) {
        var tom = {critico: 'critico', atencao: 'alerta', info: 'info'}[a.nivel] || 'neutro';
        return '<li><span class="dpx-ponto dpx-ponto--' + tom + '" aria-hidden="true"></span>' + esc(a.texto) + '</li>';
      }).join('') + '</ul>';
    }
    if (c.erro) {
      h += '<p class="dpx-nota">Não li esta fonte na plataforma: ' + esc(c.erro) + '.</p>';
    } else {
      h += '<div data-dpx-corpo="' + ci + '">' + sobras(c, ci) + '</div>';
    }
    var pe = c.nota || c.provisorio || (c.sem_leitura && c.edita_inversor
      ? 'A plataforma não tem agora a lista de inversores desta fonte (a leitura do ciclo dela): "Ler de novo" depois do próximo ciclo.'
      : '');
    h += (pe ? '<div class="dpx-pe"><span><i class="ph ph-info" aria-hidden="true"></i> ' + esc(pe) + '</span></div>' : '') + '</details>';
    return h;
  }

  /* a lista do cartão (10/12/2026, Levi, com o print dos 12 pares da União: "se a ligação dos inversores na fonte já tá
     aqui na tabelinha de equipamentos [...] não precisa ter aquela ligação zona"). A ligação é na tabela dos inversores,
     coluna Na fonte; o cartão lista só o que sobra da fonte, o que nenhum inversor desta usina leva (nem na plataforma,
     nem escolhido na tabela), e o desconsiderado, com o botão de cada um (o substituído da Segredo, que a API PV segue
     listando: não é desta usina). Se refaz a cada mudança da tabela (`eq-rascunho`), sem fechar o cartão. */
  function sobras(c, ci) {
    var pode = podeDesconsiderar(c), lin = [];
    c.linhas.forEach(function (l, li) {
      var fora = l.modo === 'desconsiderado';
      if (!fora && (l.modo !== 'sem' || escolhido(c, l))) return;
      var sub = ['id ' + l.id, l.substituido ? 'substituído na fonte' : '', fora ? 'desconsiderado: a leitura não entra no tempo real' : ''].filter(Boolean).join(' · ');
      var bt = pode ? '<button type="button" class="gc-btn gc-btn--ui gc-btn--fantasma dpx-desc" data-dpx-desc="' + ci + '|' + li + '" aria-label="' +
        esc((fora ? 'Desfazer o desconsiderar de ' : 'Desconsiderar ') + l.fonte + ' (id ' + l.id + ')') + '" title="' +
        (fora ? 'Volta a contar esta leitura nesta usina' : 'Este inversor da fonte não é desta usina (o substituído, o que sobrou): a leitura dele sai do tempo real') + '">' +
        '<i class="ph ' + (fora ? 'ph-arrow-counter-clockwise' : 'ph-prohibit') + '" aria-hidden="true"></i><span class="dpx-desc-txt">' + (fora ? 'Desfazer' : 'Desconsiderar') + '</span></button>' : '';
      lin.push('<li class="dpx-sobra' + (fora ? ' dpx-sobra--fora' : '') + '"><span class="dpx-pc-txt"><span class="gc-dado">' + esc(l.fonte) + '</span><small class="gc-dado">' + esc(sub) + '</small></span>' + bt + '</li>');
    });
    if (!lin.length) return '';
    var semPar = c.linhas.filter(function (l) { return l.modo === 'sem' && !escolhido(c, l); }).length;
    return (semPar ? '<p class="dpx-nota">' + semPar + (semPar === 1 ? ' inversor da fonte sem inversor desta usina' : ' inversores da fonte sem inversor desta usina') +
      ': ligue na tabela dos inversores (coluna Na fonte) ou desconsidere o que não é desta usina.</p>' : '') +
      '<ul class="dpx-sobras" aria-label="Inversores de ' + esc(c.fonte_nome) + ' fora desta usina">' + lin.join('') + '</ul>';
  }
  function atualizarCartao(ci) {
    var c = CARTOES[ci];
    if (!c || c.erro) return;
    var corpo = $('[data-dpx-corpo="' + ci + '"]', raiz), chip = $('[data-dpx-chip="' + ci + '"]', raiz), st = situacao(c);
    if (corpo) corpo.innerHTML = sobras(c, ci);
    if (chip) { chip.textContent = st[1]; chip.className = 'gc-status gc-status--' + st[0]; }
  }

  function tabela() { var T = window.__eqTabela; return T && T.viva() ? T : null; }
  function escolhido(c, l) {
    var T = tabela();
    return T && T.quem ? T.quem(c.supervisorio_id, l.fonte, c.fonte + '|' + c.plant_id, l.id) : null;
  }
  function desenhar() {
    var alvo = $('[data-dpx-cartoes]', raiz);
    alvo.innerHTML = CARTOES.length ? CARTOES.map(cartao).join('')
      : '<p class="eq-vazio">Nenhuma fonte do de-para chega nas chaves desta usina.</p>';
  }

  function ler(forcar) {
    if (!raiz) return;
    var url = raiz.getAttribute('data-cartoes-url') + (forcar ? '&forcar=1' : '');
    var lido = $('[data-dpx-lido]', raiz);
    if (forcar) lido.textContent = 'lendo…';
    fetch(url, {credentials: 'same-origin', headers: {'Accept': 'application/json'}})
      .then(function (r) { return r.json().catch(function () { return {ok: false, motivo: 'resposta inesperada (' + r.status + ')'}; }); })
      .then(function (j) {
        if (!j.ok) {
          lido.textContent = '';
          $('[data-dpx-cartoes]', raiz).innerHTML = '<p class="eq-vazio">' + esc(j.motivo || 'Não li o de-para.') + '</p>';
          return;
        }
        CARTOES = j.cartoes || [];
        lido.textContent = j.lido_em ? 'lido ' + j.lido_em : '';
        desenhar();
        // a coluna "Na fonte" da tabela dos inversores (cadastro-equipamentos.js) lê o que os cartões dizem
        document.dispatchEvent(new CustomEvent('eq-fontes', {detail: CARTOES}));
      })
      .catch(function () { lido.textContent = ''; $('[data-dpx-cartoes]', raiz).innerHTML = '<p class="eq-vazio">Sem conexão com o Nexus.</p>'; });
  }

  /* ── 2. o editor do inversor do cadastro ───────────────────────────────────────────────────────────────────────── */
  var dlg = document.getElementById('dpx-editor');
  var editando = null;        // {id: id do inversor ou null (novo), sid: chave sugerida}

  function passo(n) {
    dlg.querySelectorAll('[data-dpx-passo]').forEach(function (x) { x.hidden = x.getAttribute('data-dpx-passo') !== String(n); });
    dlg.querySelectorAll('[data-dpx-pe]').forEach(function (x) { x.hidden = x.getAttribute('data-dpx-pe') !== String(n); });
  }
  function msg(t) { var m = $('[data-dpx-msg]', dlg); m.textContent = t || ''; m.hidden = !t; }
  function campo(k) { return $('[data-ed="' + k + '"]', dlg); }

  function abrirEditor(inv, dica, titulo) {
    if (!E) return;
    editando = inv;
    $('#dpx-ed-t').textContent = titulo || inv.nome || 'Inversor';
    var d = $('[data-dpx-dica]', dlg); d.textContent = dica || ''; d.hidden = !dica;
    campo('cabine').innerHTML = '<option value="">sem cabine</option>' + E.cabines.map(function (c) {
      return '<option value="' + esc(c.k) + '">' + esc(c.nome) + (c.potencia_kwp != null ? ' · ' + kwp(c.potencia_kwp) + ' kWp' : '') + '</option>';
    }).join('');
    campo('chave').innerHTML = E.chaves.map(function (c) {
      return '<option value="' + esc(c.supervisorio_id) + '">' + esc(c.chave) + '</option>';
    }).join('');
    campo('nome').value = inv.nome || '';
    campo('equipamento_supervisorio').value = inv.equipamento_supervisorio || '';
    campo('cabine').value = inv.cabine || '';
    campo('chave').value = inv.chave == null ? '' : String(inv.chave);
    campo('potencia_kwp').value = inv.potencia_kwp == null ? '' : String(inv.potencia_kwp).replace('.', ',');
    campo('strings_esperadas_qtd').value = inv.strings_esperadas_qtd == null ? '' : inv.strings_esperadas_qtd;
    var pode = E.pode_gravar;
    dlg.querySelectorAll('[data-ed]').forEach(function (x) { x.disabled = !pode; });
    $('[data-dpx-salvar]', dlg).disabled = !pode;
    msg(pode ? '' : 'Este Nexus não grava no banco agora (sem a chave do banco, ou sem a leitura da estrutura).');
    passo(1);
    dlg.showModal();
    campo('nome').focus();
  }

  function rascunho() {
    // a usina inteira, como o Salvar da aba Equipamentos manda, com a mudança deste inversor
    var st = JSON.parse(JSON.stringify({chaves: E.chaves, cabines: E.cabines, inversores: E.inversores}));
    var bruto = String(campo('potencia_kwp').value || '').trim();
    // "1.234,5" (o milhar com ponto) e "338.1" (o ponto decimal) valem; com vírgula, o ponto é milhar
    var num = bruto.indexOf(',') >= 0 ? bruto.replace(/\./g, '').replace(',', '.') : bruto;
    var str = String(campo('strings_esperadas_qtd').value || '').trim();
    var novo = {nome: campo('nome').value.trim(), equipamento_supervisorio: campo('equipamento_supervisorio').value.trim(),
                cabine: campo('cabine').value || null, chave: campo('chave').value === '' ? null : Number(campo('chave').value),
                potencia_kwp: num === '' ? null : Number(num), strings_esperadas_qtd: str === '' ? null : Number(str)};
    if (!novo.nome) return {erro: 'Dê o nome do equipamento.'};
    if (novo.potencia_kwp != null && !(novo.potencia_kwp >= 0)) return {erro: 'A potência é um número em kWp (ex.: 338,1).'};
    if (novo.strings_esperadas_qtd != null && !(Number.isInteger(novo.strings_esperadas_qtd) && novo.strings_esperadas_qtd >= 0)) return {erro: 'Strings é um número inteiro.'};
    var inv = editando.id == null ? null : st.inversores.filter(function (i) { return String(i.id) === String(editando.id); })[0];
    if (editando.id != null && !inv) return {erro: 'Este inversor não está mais na estrutura: leia de novo.'};
    if (!inv) {
      inv = {id: null, equipamento_id: null, codigo_fracttal: ''};
      st.inversores.push(inv);
    }
    Object.keys(novo).forEach(function (k) { inv[k] = novo[k]; });
    return {st: st, chave: st.chaves.filter(function (c) { return c.supervisorio_id === novo.chave; })[0]};
  }

  function perguntar(r) {
    var ch = r.chave, cmp = (E.comparacao || {})[ch.supervisorio_id];
    $('[data-dpx-chave]', dlg).textContent = ch.chave;
    var difs = $('[data-dpx-difs]', dlg);
    if (!cmp) {
      difs.innerHTML = '<p class="mudo">Sem a comparação com a aba agora (a aba não foi lida).</p>';
    } else if (cmp.iguais) {
      difs.innerHTML = '<p class="dpx-iguais"><span class="gc-status gc-status--ok">igual à aba</span> Hoje o que está salvo no Nexus nesta chave é igual à aba: além desta mudança, nada muda para a plataforma.</p>';
    } else {
      var lista = (cmp.dif || []).slice(0, 6);
      difs.innerHTML = '<p><span class="gc-status gc-status--alerta">' + cmp.n + (cmp.n === 1 ? ' diferença' : ' diferenças') + '</span> do que está salvo no Nexus para a aba, além desta mudança:</p>' +
        '<ul class="dpx-difs">' + lista.map(function (t) { return '<li>' + esc(t) + '</li>'; }).join('') + '</ul>' +
        (cmp.n > lista.length ? '<p class="mudo">e mais ' + (cmp.n - lista.length) + ' (a lista inteira fica na aba Equipamentos, coluna "Diferença com a aba").</p>' : '');
    }
    passo(2);
  }

  function gravar(st, valer, botao) {
    if (valer) st.chaves.forEach(function (c) { if (c.supervisorio_id === valer) c.substitui_aba = true; });
    var corpo = {usina_id: E.usina_id, selo: E.selo, chaves: st.chaves, cabines: st.cabines, inversores: st.inversores};
    dlg.querySelectorAll('button').forEach(function (b) { b.disabled = true; });
    fetch(E.salvar_url, {method: 'POST', credentials: 'same-origin', body: JSON.stringify(corpo),
                         headers: {'Content-Type': 'application/json', 'Accept': 'application/json'}})
      .then(function (r) { return r.json().catch(function () { return {ok: false, erro: 'Resposta inesperada (' + r.status + '): nada foi gravado.'}; }); })
      .then(function (j) {
        dlg.querySelectorAll('button').forEach(function (b) { b.disabled = false; });
        if (!j.ok) { passo(1); msg(j.erro || 'Não gravou.'); return; }
        ['selo', 'chaves', 'cabines', 'inversores'].forEach(function (k) { if (j.editor && j.editor[k] !== undefined) E[k] = j.editor[k]; });
        if (j.comparacao) E.comparacao = j.comparacao;
        dlg.close();
        avisar((j.aviso || 'Salvo.') + (valer ? ' A chave passou a valer na plataforma: o de-para dela lê o Nexus em até 1 minuto.' : ''), true);
        ler(true);
      })
      .catch(function () { dlg.querySelectorAll('button').forEach(function (b) { b.disabled = false; }); msg('Sem conexão: nada foi gravado.'); });
  }

  var pendente = null;      // o rascunho entre o passo 1 e a pergunta
  if (dlg) {
    dlg.addEventListener('click', function (ev) {
      var b = ev.target.closest('button');
      if (!b || b.disabled) return;
      if (b.hasAttribute('data-dpx-cancelar')) { dlg.close(); return; }
      if (b.hasAttribute('data-dpx-voltar')) { passo(1); return; }
      if (b.hasAttribute('data-dpx-salvar')) {
        var r = rascunho();
        if (r.erro) { msg(r.erro); return; }
        msg('');
        pendente = r;
        // sem a pergunta desde 24/11/2026 (o Nexus como fonte única): o Salvar grava e o servidor passa a usina a valer
        // pelo Nexus quando ela pode; o aviso do Salvar diz se ainda segue com a aba e por quê
        gravar(r.st, null, b);
        return;
      }
      if (b.hasAttribute('data-dpx-so-nexus') && pendente) { gravar(pendente.st, null, b); return; }
      if (b.hasAttribute('data-dpx-valer') && pendente) { gravar(pendente.st, pendente.chave.supervisorio_id, b); return; }
    });
    dlg.addEventListener('close', function () { editando = null; pendente = null; });
  }

  // a tabela dos inversores mudou o rascunho (ou salvou): o "Ligar a…" de cada linha diz o que está escolhido, sem
  // redesenhar os cartões (o aberto e o fechado de cada um ficam como a pessoa deixou)
  document.addEventListener('eq-rascunho', function () {
    if (!viva()) return;
    CARTOES.forEach(function (c, ci) { atualizarCartao(ci); });
  });

  // a tabela dos inversores gravou ligações na plataforma: os cartões (e a coluna Equipamento Supervisório) se releem
  document.addEventListener('eq-fontes-reler', function () { if (viva()) ler(true); });

  document.addEventListener('click', function (ev) {
    if (!viva()) return;
    var b = ev.target.closest('button');
    if (!b || b.disabled) return;
    if (b.hasAttribute('data-dpx-reler')) { ler(true); return; }
    if (b.hasAttribute('data-dpx-desc')) {
      var pos = b.getAttribute('data-dpx-desc').split('|'), c = CARTOES[+pos[0]], l = c && c.linhas[+pos[1]];
      if (!l) return;
      document.dispatchEvent(new CustomEvent('eq-desconsiderar', {detail: {fonte: c.fonte, plant_id: c.plant_id, inv_id: l.id,
        nome_api: l.fonte, usina: c.usina, desconsiderar: l.modo !== 'desconsiderado', botao: b}}));
      return;
    }
    if (!E) return;
    if (b.hasAttribute('data-dpx-editar')) {
      var inv = E.inversores.filter(function (i) { return String(i.id) === b.getAttribute('data-dpx-editar'); })[0];
      if (inv) abrirEditor(inv, b.getAttribute('data-dpx-dica'));
      return;
    }
    if (b.hasAttribute('data-dpx-novo')) {
      var sid = Number(b.getAttribute('data-dpx-sid'));
      var irmao = E.inversores.filter(function (i) { return i.chave === sid && i.cabine; })[0];
      abrirEditor({id: null, nome: '', equipamento_supervisorio: b.getAttribute('data-dpx-novo'), chave: sid,
                   cabine: irmao ? irmao.cabine : (E.cabines.length === 1 ? E.cabines[0].k : null),
                   potencia_kwp: null, strings_esperadas_qtd: null},
                  'Entra no cadastro com o nome que a fonte manda. Dê o nome do equipamento (ex.: Inversor 3.9) e confira a cabine.',
                  'Inversor novo');
    }
  });

  ler(false);
})();
