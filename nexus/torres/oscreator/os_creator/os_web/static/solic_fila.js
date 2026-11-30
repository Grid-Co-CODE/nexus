/* os_creator/os_web/static/solic_fila.js — a Fila do PCM do app na web (`steps/solic_pcm.py::_Fila`; Levi, 13/10/2026:
   "Fila do PCM não está levando para a fila do PCM, referência é a fila do app desktop").

   A lista das que aguardam aprovação à esquerda; à direita a ficha da escolhida, com as regras do app:
   - o TÍTULO sai no padrão do tema ("[Usina][Ativo] - Motivo") e o que o supervisor escreveu aparece riscado; clicar
     edita, e o título escrito à mão não é trocado quando o tema muda (`_titulo_manual`);
   - a OBSERVAÇÃO mostra só o relato; o bloco [PCM] volta intacto ao gravar, o que acontece ao sair do campo e só se
     mudou (`_gravar_obs`);
   - o TÉCNICO sugerido vem pré-escolhido pelo nome; a DATA sugerida pelo supervisor é a data PROGRAMADA da OS (15/10/2026,
     Levi: "No OS Creator em fila a OS programada do PCM tem que ser a data sugerida da solicitação!"; o servidor a lê da
     própria solicitação; sem ela, a OS nasce programada agora, como antes);
   - o TEMPO ESTIMADO começa no de sempre (10 min) e o PCM troca (21/10/2026, Levi: "Gostaria que o PCM conseguisse mudar
     o tempo estimado para cada atividade na fila de PCM"); HH:mm, a seta anda de 30 em 30 min, como na tela PCM;
   - as ETIQUETAS do tema entram marcadas "(tema)" e saem só nesta solicitação; tema sem a lista cai na regra antiga da
     PERFORMANCE — tracker, ETM e garantia (`_CardEtiquetas.aplicar_regra`);
   - CLASSIFICAÇÃO 1 = "Programada" e 2 = a disciplina do tema, só em campo vazio (`_sugerir_classif`);
   - as SUBTAREFAS são as do bloco (o supervisor pode tê-las editado) ou as do tema, editáveis; trocar o tema traz as
     dele (a lista editada só sai com a pessoa dizendo que sim);
   - APROVAR cria a OS e passa para a próxima; MUDAR STATUS e DEVOLVER pedem o motivo; a que já saiu da fila (aberta pelo
     Painel) fica só para ler. */
(function () {
  'use strict';
  var SP = window.SolicPcm, esc = SP.esc;
  function $(id) { return document.getElementById(id); }
  var D = JSON.parse($('fl_dados').textContent || '{}');
  var itens = D.fichas || [], leitura = String(D.leitura || ''), TEMAS = D.temas || [], ETQ = D.etiquetas || [];
  var PERF = String(D.etiqueta_perf || 'PERFORMANCE').toUpperCase();
  var atual = null, tituloManual = false, subsDoBloco = false, obsOriginal = '', expandida = false;
  var etq = [], doTema = new Set(), tirados = new Set(), paiSel = null, paiRelogio = null, paiSeq = 0;
  var marcadas = new Set(), JUNTAR_MAX = Number(D.juntar_max) || 20;

  var lista = $('fl_lista'), cont = $('fl_cont'), nada = $('fl_nada'), ficha = $('fl_ficha'), titulo = $('fl_titulo'),
      tituloEd = $('fl_titulo_ed'), orig = $('fl_orig'), obs = $('fl_obs'), ver = $('fl_ver'), resp = $('fl_resp'),
      chips = $('fl_chips'), etqAdd = $('fl_etq_add'), tipo = $('fl_tipo'), c1 = $('fl_c1'), c2 = $('fl_c2'),
      classif = $('fl_classif'), tema = $('fl_tema'), pai = $('fl_pai'), paiLista = $('fl_pai_lista'),
      aprovar = $('fl_aprovar'), devolver = $('fl_devolver'), bStatus = $('fl_status'), hint = $('fl_hint'),
      data = $('fl_data'), tempo = $('fl_tempo'), tempoSetas = tempo.parentNode.querySelectorAll('.tp-b'),
      modal = $('fl_modal'), mT = $('fl_m_t'), mSt = $('fl_m_st'), mMot = $('fl_m_mot'), mOk = $('fl_m_ok');

  function up(t) { return String(t == null ? '' : t).trim().toUpperCase(); }
  function opcoes(lista_, vazio) {
    return (vazio !== undefined ? '<option value="">' + esc(vazio) + '</option>' : '')
      + lista_.map(function (o) { return '<option value="' + esc(o.v) + '">' + esc(o.r) + '</option>'; }).join('');
  }
  function temOpcao(sel, v) { return Array.prototype.some.call(sel.options, function (o) { return o.value === v; }); }
  function temaDe(chave) { return TEMAS.filter(function (t) { return t.chave === chave; })[0] || null; }
  function soLeitura() { return !atual || String(atual.id) === leitura; }
  function pill(st, cor) {
    return '<span class="spc-pill"' + (cor ? ' style="color:' + esc(cor) + '"' : '') + '>' + esc(st) + '</span>';
  }

  // ── os combos que não mudam de uma solicitação para outra ──
  resp.innerHTML = opcoes((D.pessoas || []).map(function (p) { return {v: p.id, r: p.nome}; }), '— selecione —');
  var tipos = (D.tipos || []).length ? D.tipos : [D.tipo_padrao];
  tipo.innerHTML = opcoes(tipos.map(function (n) { return {v: n, r: n}; }));
  c1.innerHTML = opcoes((D.cl1 || []).map(function (n) { return {v: n, r: n}; }), D.nenhuma);
  c2.innerHTML = opcoes((D.cl2 || []).map(function (n) { return {v: n, r: n}; }), D.nenhuma);
  tema.innerHTML = opcoes(TEMAS.map(function (t) { return {v: t.chave, r: t.nome}; }), '— sem tema —');
  mSt.innerHTML = opcoes((D.status || []).map(function (s) { return {v: s.cod, r: s.rot}; }));
  devolver.hidden = !temOpcao(mSt, 'AGAIN_REQUEST_TODO');
  var editor = SP.editorSubs($('fl_subs'), {tipos: D.tipos_sub,
    vazio: 'Sem tema: a OS nasce com as 3 subtarefas da base. Dá para aprovar assim, e dá para acrescentar o que faltar.'});

  // ── a lista da esquerda ──
  function contador() {
    var vivas = itens.filter(function (f) { return String(f.id) !== leitura; });
    var hoje = vivas.filter(function (f) { return f.hoje; }).length;
    cont.innerHTML = '<b class="spc-verde">' + vivas.length + '</b> aguardando' + (hoje ? ' · <b>' + hoje + '</b> chegaram hoje' : '');
  }
  function pintarLista() {
    lista.innerHTML = itens.map(function (f, i) {
      var t = temaDe(f.tema), chip = f.tema ? (t ? t.nome : f.tema) : 'sem tema';
      var so = String(f.id) === leitura, marcada = !so && marcadas.has(String(f.id));
      // a marca para juntar várias numa OS (30/11/2026); a que está só para ler não junta
      var marca = so ? '<b class="spc-num">Nº ' + esc(f.id) + '</b>'
        : '<label class="spc-marca"><input type="checkbox" data-marca="' + esc(f.id) + '"' + (marcada ? ' checked' : '')
          + ' aria-label="Marcar a solicitação Nº ' + esc(f.id) + ' para juntar numa OS"><b class="spc-num">Nº ' + esc(f.id) + '</b></label>';
      return '<div class="spc-cel' + (f === atual ? ' on' : '') + (so ? ' leitura' : '') + (marcada ? ' marcada' : '')
        + '" role="option" tabindex="0" aria-selected="' + (f === atual) + '" data-i="' + i + '" title="Aberta em ' + esc(f.aberta) + '">'
        + '<span class="spc-cel-topo">' + marca + pill(f.status, f.cor) + '</span>'
        + '<span class="spc-cel-usina">' + esc(f.usina) + '</span>'
        + '<span class="spc-cel-ativo">' + esc(f.ativo) + '</span>'
        + '<span class="spc-cel-quem">' + esc(f.solicitante) + ' · ' + esc(f.quando) + '</span>'
        + '<span class="spc-chip' + (f.tema ? ' sim' : '') + '" title="' + esc(chip) + '">' + esc(chip) + '</span></div>';
    }).join('') || '<p class="spc-vazio">Nenhuma solicitação aguardando o PCM.</p>';
    contador();
    pintarJuntar();
  }
  lista.addEventListener('click', function (e) {
    if (e.target.closest('.spc-marca')) return;            // marcar não abre a ficha
    var c = e.target.closest('.spc-cel'); if (c) selecionar(itens[Number(c.dataset.i)]);
  });
  lista.addEventListener('change', function (e) {
    var id = e.target.getAttribute && e.target.getAttribute('data-marca');
    if (!id) return;
    if (e.target.checked) {
      if (marcadas.size >= JUNTAR_MAX) {
        e.target.checked = false;
        SP.aviso('Uma OS junta até ' + JUNTAR_MAX + ' solicitações.', true);
        return;
      }
      marcadas.add(id);
    } else marcadas.delete(id);
    var cel = e.target.closest('.spc-cel'); if (cel) cel.classList.toggle('marcada', e.target.checked);
    pintarJuntar();
  });
  lista.addEventListener('keydown', function (e) {
    if (e.target.closest && e.target.closest('.spc-marca')) return;     // o espaço marca a caixa, não abre a ficha
    var i = itens.indexOf(atual);
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      var j = Math.max(0, Math.min(itens.length - 1, i + (e.key === 'ArrowDown' ? 1 : -1)));
      if (itens[j] && j !== i) { selecionar(itens[j]); var c = lista.querySelector('.spc-cel.on'); if (c) c.focus(); }
    } else if (e.key === 'Enter' || e.key === ' ') {
      var cel = e.target.closest('.spc-cel'); if (cel) { e.preventDefault(); selecionar(itens[Number(cel.dataset.i)]); }
    }
  });

  // ── a ficha ──
  // a data sugerida já lida pelo servidor, no jeito do app ("21/10/2026 08:00"); sem leitura, o texto cru
  function dataSug(f) {
    var m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}:\d{2})$/.exec(f.data_sug_iso || '');
    return m ? m[3] + '/' + m[2] + '/' + m[1] + ' ' + m[4] : (f.data_sug || '');
  }
  function tituloDoTema() {
    var t = temaDe(tema.value);
    if (!t || !atual) return atual ? (atual.titulo_orig || '') : '';
    var partes = [String(atual.usina || '').trim(), atual.ativo_limpo].filter(Boolean)
      .map(function (p) { return '[' + p + ']'; }).join('');
    return partes ? (partes + ' - ' + t.motivo).replace(/^[\s-]+|[\s-]+$/g, '') : t.motivo;
  }
  function pintarOrig() {
    var f = atual, novo = (titulo.textContent || '').trim(), h = '';
    if (tema.value && !tituloManual && novo && novo !== f.titulo_orig) {
      h = 'o supervisor escreveu: <s>' + esc(f.titulo_orig) + '</s> · título reescrito no padrão';
    }
    if (soLeitura() && f.os_folio) h += (h ? ' · ' : '') + 'virou a OS ' + esc(f.os_folio);
    orig.innerHTML = h;
  }
  function preSelecionar(nome) {
    // o técnico que o SUPERVISOR sugeriu vira o responsável da OS; o nome que não está no cadastro aparece, não some
    var alvo = String(nome || '').trim().toLowerCase(), achou = '';
    for (var i = 0; alvo && i < resp.options.length; i++) {
      if (resp.options[i].value && resp.options[i].text.trim().toLowerCase() === alvo) { achou = resp.options[i].value; break; }
    }
    resp.value = achou;
    var s = $('fl_sug_tec');
    s.hidden = !(alvo && !achou);
    s.textContent = alvo && !achou ? 'o supervisor sugeriu ' + nome + ' (não está na lista de técnicos)' : '';
  }
  function revisarVer() {
    ver.hidden = !(expandida || obs.scrollHeight > obs.clientHeight + 2);
    ver.textContent = expandida ? 'ver menos' : 'ver inteira';
  }
  // ── o tempo estimado: o HH:mm da tela PCM (pcm.js: lerTempo, hhmm, passoTempo) ──
  var TEMPO_PADRAO = Math.floor((Number(D.tempo_padrao) || 600) / 60), tempoMin = TEMPO_PADRAO;
  function p2(n) { return (n < 10 ? '0' : '') + n; }
  function hhmm(min) { var t = Math.max(0, Math.min(min, 23 * 60 + 59)); return p2(Math.floor(t / 60)) + ':' + p2(t % 60); }
  function lerTempo(txt) {                                   // "01:30" (ou "1:30", "0130") → minutos; null se não é tempo
    var m = /^\s*(\d{1,2}):?(\d{2})\s*$/.exec(txt || '');
    if (!m) return null;
    var h = Number(m[1]), mi = Number(m[2]), t = h * 60 + mi;
    return (h <= 23 && mi <= 59 && t > 0) ? t : null;
  }
  // vai para o múltiplo de 30 seguinte NA DIREÇÃO do passo (01:10 sobe para 01:30 e desce para 01:00); piso de 15 min (ou o
  // atual, se for menor); para em 23:30; no limite não anda
  function passoTempo(m, passos) {
    var PASSO = 30, TETO = 23 * 60 + 30;
    var novo = passos > 0 ? (Math.floor(m / PASSO) + 1) * PASSO : (Math.floor((m + PASSO - 1) / PASSO) - 1) * PASSO;
    novo = Math.max(Math.min(15, m) || 15, Math.min(TETO, novo));
    if ((passos > 0 && novo < m) || (passos < 0 && novo > m)) novo = m;
    return novo;
  }
  function andarTempo(passos) { tempoMin = passoTempo(tempoMin, passos); tempo.value = hhmm(tempoMin); }
  tempo.addEventListener('input', function () { var m = lerTempo(tempo.value); if (m != null) tempoMin = m; });
  tempo.addEventListener('change', function () { tempo.value = hhmm(tempoMin); });   // o que não é tempo volta ao que era
  tempo.addEventListener('keydown', function (e) {
    var passos = {ArrowUp: 1, PageUp: 1, ArrowDown: -1, PageDown: -1}[e.key];
    if (passos) { e.preventDefault(); andarTempo(passos); }
  });
  Array.prototype.forEach.call(tempoSetas, function (b) {
    b.addEventListener('click', function () { andarTempo(Number(b.getAttribute('data-passo'))); });
  });

  function habilitar(on) {
    [tema, resp, tipo, c1, c2, etqAdd, pai, data, tempo, aprovar, devolver, bStatus].forEach(function (el) { el.disabled = !on; });
    Array.prototype.forEach.call(tempoSetas, function (b) { b.disabled = !on; });
    editor.editavel(on);
    titulo.classList.toggle('travado', !on);
  }
  // o título, o tema e as subtarefas que o PCM mexeu ficam com a solicitação: ao voltar a ela, e no Juntar (30/11/2026)
  function guardarFicha() {
    var f = atual;
    if (!f || soLeitura()) return;
    var t = (titulo.textContent || '').trim();
    if (t && t !== '—') f.titulo = t;
    if (tema.value !== (temaDe(f.tema) ? f.tema : '')) f.tema = tema.value;      // o tema fora da lista não vira 'sem tema'
    if (editor.mexeu()) { f.subs = editor.itens(); f.subs_do_bloco = true; }
  }
  function selecionar(f) {
    if (!tituloEd.hidden) fecharTitulo();
    if (!obs.readOnly) obs.blur();
    if (f !== atual) guardarFicha();
    atual = f || null;
    pintarLista();
    nada.hidden = !!atual; ficha.hidden = !atual;
    if (!atual) { habilitar(false); return; }
    var so = soLeitura();
    tituloManual = false; subsDoBloco = !!f.subs_do_bloco;
    tema.value = temaDe(f.tema) ? f.tema : '';
    $('fl_sug').hidden = !f.tema;
    titulo.textContent = f.titulo || f.titulo_orig || '—';
    $('fl_usina').textContent = f.usina; $('fl_solic').textContent = f.solicitante; $('fl_ativo').textContent = f.ativo;
    $('fl_ativo_aviso').hidden = f.ativo_ok || so;
    $('fl_recarregar').href = '/os/solicitacao/atualizar?sel=' + encodeURIComponent(f.id);
    obs.value = f.relato || ''; obsOriginal = f.relato || ''; obs.readOnly = true;
    expandida = false; obs.classList.remove('aberta'); obs.style.height = '';
    // os anexos da Nova solicitação, guardados no Nexus (29/10/2026): o Aprovar os sobe na tarefa da OS
    const anx = f.anexos_nexus || [];
    $('fl_anexos').hidden = !anx.length;
    $('fl_anexos_lista').innerHTML = anx.map(function (a) {
      return '<a href="' + esc(a.url) + '" target="_blank" rel="noopener">' + esc(a.nome) + '</a> (' + esc(a.tam) + ')';
    }).join(' · ');
    preSelecionar(f.tecnico);
    // a Data é campo (20/10/2026, como no app): começa na sugerida pelo supervisor e o PCM troca no calendário
    data.value = f.data_sug_iso || '';
    tempoMin = TEMPO_PADRAO; tempo.value = hhmm(tempoMin);
    tipo.value = temOpcao(tipo, D.tipo_padrao) ? D.tipo_padrao : (tipo.options[0] ? tipo.options[0].value : '');
    c1.value = ''; c2.value = '';
    // a OS pai escolhida na Nova solicitação (24/10/2026, Levi: "quando preenchido e o PCM for criar a OS na fila do PCM
    // já vai vincular aquela OS como OS pai!") já vem escolhida; o PCM troca ou apaga. Só com o nº (escrito à mão no
    // Fracttal web) o campo fica com ele e o Aprovar pede a escolha na lista
    pai.value = f.os_pai || ''; paiSel = f.os_pai_id || null; paiLista.hidden = true;
    etq = []; doTema = new Set(); tirados = new Set();
    aplicarRegra();
    sugerirClassif();
    editor.set(f.subs || []);
    habilitar(!so);
    hint.textContent = so ? 'Esta solicitação já saiu da fila — aqui é só consulta.' : 'Aprovar avança para a próxima';
    pintarOrig();
    $('fl_atualizar').href = '/os/solicitacao/fila?atualizar=1&sel=' + encodeURIComponent(f.id);
    try { history.replaceState(null, '', location.pathname + '?sel=' + encodeURIComponent(f.id)); } catch (e) { /* sem history */ }
    setTimeout(revisarVer, 0);
  }

  // o título: clique edita; Enter grava, Esc desiste
  function abrirTitulo() {
    if (soLeitura()) return;
    tituloEd.value = titulo.textContent; titulo.hidden = true; tituloEd.hidden = false; tituloEd.focus(); tituloEd.select();
  }
  function fecharTitulo() {
    var t = tituloEd.value.trim();
    if (t) { tituloManual = t !== tituloDoTema(); titulo.textContent = t; }
    tituloEd.hidden = true; titulo.hidden = false;
    pintarOrig();
  }
  titulo.addEventListener('click', abrirTitulo);
  titulo.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); abrirTitulo(); } });
  tituloEd.addEventListener('blur', fecharTitulo);
  tituloEd.addEventListener('keydown', function (e) {
    if (e.key === 'Enter') { e.preventDefault(); tituloEd.blur(); }
    if (e.key === 'Escape') { tituloEd.value = titulo.textContent; tituloEd.blur(); }
  });

  // a observação: lê-se sempre, edita-se ao clicar, grava ao sair (só se mudou), com o bloco [PCM] de volta (no servidor)
  obs.addEventListener('click', function () { if (!soLeitura() && obs.readOnly) { obs.readOnly = false; obs.focus(); } });
  obs.addEventListener('blur', function () {
    if (obs.readOnly) return;
    obs.readOnly = true;
    var f = atual, novo = obs.value.trim();
    if (!f || soLeitura() || novo === String(obsOriginal || '').trim()) return;
    SP.pedir('/os/api/solic/' + encodeURIComponent(f.id) + '/observacao', {relato: novo}, 'Gravando a observação no Fracttal…')
      .then(function (x) {
        if (x.ok) { f.relato = novo; if (atual === f) obsOriginal = novo; SP.aviso(x.j.mensagem || 'Observação gravada.'); return; }
        // volta o texto anterior: deixar na tela o que não está no Fracttal faria a pessoa ir embora achando que gravou
        if (atual === f) { obs.value = obsOriginal; revisarVer(); }
        SP.aviso('Não consegui gravar a observação no Fracttal. ' + (x.j.erro || ''), true);
      });
  });
  obs.addEventListener('input', revisarVer);
  ver.addEventListener('click', function () {
    expandida = !expandida;
    obs.classList.toggle('aberta', expandida);
    obs.style.height = expandida ? (obs.scrollHeight + 4) + 'px' : '';
    revisarVer();
  });

  // ── etiquetas (_CardEtiquetas) ──
  function etqDoTema() {
    var t = temaDe(tema.value);
    if (t && t.etiquetas) return new Set(t.etiquetas.map(up));
    var garantia = etq.some(function (e) { return SP.norm(e.nome).indexOf('garantia') >= 0; });
    return ((t && t.perf_tema) || (atual && atual.perf_ativo) || garantia) ? new Set([PERF]) : new Set();
  }
  function aplicarRegra() {
    // põe as do tema e tira as que ELE tinha posto quando o tema muda; a que o PCM pôs à mão fica
    var querem = new Set(Array.from(etqDoTema()).filter(function (n) { return !tirados.has(n); }));
    etq = etq.filter(function (e) { return !(doTema.has(up(e.nome)) && !querem.has(up(e.nome))); });
    var tem = new Set(etq.map(function (e) { return up(e.nome); })), postas = [];
    Array.from(querem).sort().forEach(function (nome) {
      if (tem.has(nome)) return;
      var alvo = ETQ.filter(function (e) { return up(e.nome) === nome; })[0];
      if (alvo) { etq.push({id: alvo.id, nome: alvo.nome}); postas.push(nome); }
    });
    doTema = new Set(Array.from(doTema).filter(function (n) { return querem.has(n); })
      .concat(postas).concat(Array.from(querem).filter(function (n) { return tem.has(n); })));
    pintarEtq();
  }
  function pintarEtq() {
    var so = soLeitura();
    chips.innerHTML = etq.map(function (e) {
      var t = doTema.has(up(e.nome));
      return '<button type="button" class="spc-etq' + (t ? ' tema' : '') + '" data-id="' + esc(e.id) + '" title="'
        + (t ? 'Vem do tema desta solicitação. Clique para tirar só aqui — o tema continua igual para as próximas.' : 'Clique para tirar')
        + '"' + (so ? ' disabled' : '') + '>' + esc(e.nome) + '&nbsp;&nbsp;&times;' + (t ? '&nbsp;&nbsp;(tema)' : '') + '</button>';
    }).join('');
    var ids = new Set(etq.map(function (e) { return String(e.id); }));
    etqAdd.innerHTML = opcoes(ETQ.filter(function (e) { return !ids.has(String(e.id)); })
      .map(function (e) { return {v: e.id, r: e.nome}; }), '+ adicionar etiqueta');
    $('fl_etq_aviso').textContent = etq.length ? '' : 'Nenhuma etiqueta — a OS nasce sem marcação.';
  }
  chips.addEventListener('click', function (e) {
    var b = e.target.closest('.spc-etq'); if (!b || soLeitura()) return;
    var fora = etq.filter(function (x) { return String(x.id) === b.dataset.id; })[0];
    if (fora) tirados.add(up(fora.nome));          // quem tirou, tirou: a regra não põe de volta nesta solicitação
    etq = etq.filter(function (x) { return String(x.id) !== b.dataset.id; });
    pintarEtq();
  });
  etqAdd.addEventListener('change', function () {
    var e = ETQ.filter(function (x) { return String(x.id) === etqAdd.value; })[0];
    if (e) { etq.push({id: e.id, nome: e.nome}); tirados.delete(up(e.nome)); }
    aplicarRegra();                                  // a GARANTIA posta à mão traz a PERFORMANCE, como manda a regra
  });

  // ── classificações (_sugerir_classif) ──
  function sugerirClassif() {
    var disc = (temaDe(tema.value) || {}).disciplina || '', posto = false;
    [[c1, D.classif1_padrao], [c2, disc]].forEach(function (par) {
      if (!par[1] || par[0].value) return;
      if (temOpcao(par[0], par[1])) { par[0].value = par[1]; posto = true; }
    });
    textoClassif(posto);
  }
  function textoClassif(posto) {
    var disc = (temaDe(tema.value) || {}).disciplina || '';
    var noPadrao = c1.value === D.classif1_padrao && (!disc || c2.value === disc);
    classif.textContent = (posto || (noPadrao && c1.value)) ? 'padrão das OS do PCM — troque se este caso for diferente' : '';
  }
  c1.addEventListener('change', function () { textoClassif(false); });
  c2.addEventListener('change', function () { textoClassif(false); });

  // ── o tema: título (se não for do PCM), etiquetas, classificação e as subtarefas dele ──
  tema.addEventListener('change', function () {
    if (!atual) return;
    if (!tituloManual) titulo.textContent = tituloDoTema();
    pintarOrig();
    aplicarRegra();
    sugerirClassif();
    if ((editor.mexeu() || subsDoBloco)
        && !window.confirm('Trocar as subtarefas pelas do tema escolhido? A lista de agora sai (as edições também).')) return;
    var f = atual;
    SP.pedir('/os/api/solic/subtarefas?tema=' + encodeURIComponent(tema.value) + '&tipo=' + encodeURIComponent(f.tipo_ativo || ''),
             undefined, 'Buscando as subtarefas do tema…')
      .then(function (x) {
        if (atual !== f) return;
        if (!x.ok) { SP.aviso('Não consegui buscar as subtarefas do tema. ' + (x.j.erro || ''), true); return; }
        editor.set(x.j.subtarefas || []); subsDoBloco = false;
      });
  });

  // ── OS pai (OsPaiPicker): digitou → 300 ms → busca; escolher guarda o ID (não é o nº); digitar de novo desfaz ──
  pai.addEventListener('input', function () { paiSel = null; clearTimeout(paiRelogio); paiRelogio = setTimeout(buscarPai, 300); });
  function buscarPai() {
    var termo = pai.value.trim(), meu = ++paiSeq;
    if (!termo) { paiLista.hidden = true; return; }
    SP.pedir('/os/api/pcm/os-pai?termo=' + encodeURIComponent(termo), undefined, 'Buscando a OS pai…').then(function (x) {
      if (meu !== paiSeq) return;
      var l = (x.j && x.j.resultados) || [];
      paiLista.innerHTML = l.map(function (r, i) {
        return '<div class="spc-pai-op' + (i === 0 ? ' on' : '') + '" role="option" data-id="' + esc(r.id) + '">' + esc(r.folio)
          + (r.descricao ? ' — ' + esc(r.descricao) : '') + (r.responsavel ? ' · ' + esc(r.responsavel) : '') + '</div>';
      }).join('') || '<div class="spc-pai-vazio">Nenhuma OS com esse número.</div>';
      paiLista.hidden = document.activeElement !== pai;
    });
  }
  function escolherPai(op) { paiSel = Number(op.dataset.id); pai.value = op.textContent; paiLista.hidden = true; }
  paiLista.addEventListener('mousedown', function (e) {
    var op = e.target.closest('.spc-pai-op'); if (op) { e.preventDefault(); escolherPai(op); }
  });
  pai.addEventListener('keydown', function (e) {
    if (paiLista.hidden) return;
    var ops = Array.prototype.slice.call(paiLista.querySelectorAll('.spc-pai-op'));
    var k = ops.findIndex(function (o) { return o.classList.contains('on'); });
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      if (!ops.length) return;
      if (k >= 0) ops[k].classList.remove('on');
      k = Math.max(0, Math.min(ops.length - 1, k + (e.key === 'ArrowDown' ? 1 : -1)));
      ops[k].classList.add('on');
    } else if (e.key === 'Enter') {
      e.preventDefault(); if (ops[k]) escolherPai(ops[k]);
    } else if (e.key === 'Escape') { paiLista.hidden = true; }
  });
  pai.addEventListener('blur', function () { setTimeout(function () { paiLista.hidden = true; }, 150); });

  // ── as ações ──
  function ocupado(on, txt) {
    [aprovar, devolver, bStatus].forEach(function (b) { b.disabled = on || soLeitura(); });
    hint.textContent = txt || (soLeitura() ? 'Esta solicitação já saiu da fila — aqui é só consulta.' : 'Aprovar avança para a próxima');
  }
  // a solicitação saiu da fila (aprovada, recusada, devolvida): some da lista e a ficha vai para a próxima
  function tirar(f) {
    var i = itens.indexOf(f);
    if (i < 0) return;
    itens.splice(i, 1);
    marcadas.delete(String(f.id));
    if (String(f.id) === leitura) leitura = '';
    selecionar(itens[i] || itens[i - 1] || null);
  }
  aprovar.addEventListener('click', function () {
    var f = atual;
    if (!f || soLeitura()) return;
    if (!f.ativo_ok) { SP.aviso('Não achei o ativo desta solicitação no catálogo. Recarregue os ativos e tente de novo.', true); return; }
    if (!resp.value) {
      SP.aviso('Escolha o responsável pela OS. Sem responsável a tarefa é criada mas NÃO vira OS numerada — ela fica '
               + 'pendente no kanban do Fracttal e ninguém a vê.', true);
      return;
    }
    if (pai.value.trim() && !paiSel) { SP.aviso('Escolha a OS pai na lista que aparece ao digitar o número — ou apague o campo.', true); return; }
    var subs = editor.itens(), t = (titulo.textContent || '').trim() || tituloDoTema(), n = subs.length || 3;
    // só promete a data que o servidor vai usar: a do campo Data (a sugerida, ou a que o PCM trocou); a SS 3944 dizia
    // "programada para 2026-10-21 08:00" e a OS nasceu programada agora (19/10/2026)
    var quando = data.value ? ', programada para ' + dataSug({data_sug_iso: data.value})
        + (data.value !== (f.data_sug_iso || '') ? ' (data trocada na decisão)' : '')
      : (f.data_sug ? ' (a data sugerida "' + f.data_sug + '" não foi entendida e o campo Data está vazio: programada para agora)'
                    : ' (sem data: programada para agora)');
    var filha = paiSel ? ', filha da OS ' + pai.value.trim().split(/\s/)[0] : '';
    var nAnx = (f.anexos_nexus || []).length, comAnx = nAnx ? ', levando ' + nAnx + ' anexo(s) da solicitação' : '';
    if (!window.confirm('Criar a OS “' + t + '” com ' + n + ' subtarefa(s)' + quando + ', tempo estimado ' + hhmm(tempoMin)
                        + filha + comAnx + '?\n\nA API do Fracttal NÃO edita OS já criada — confira as subtarefas antes.')) return;
    ocupado(true, 'criando a OS…');
    SP.pedir('/os/api/solic/' + encodeURIComponent(f.id) + '/aprovar', {
      id_responsible: resp.value, responsavel: resp.options[resp.selectedIndex].text, titulo: t, subtarefas: subs,
      tipo: tipo.value, classif1: c1.value, classif2: c2.value, etiquetas: etq.map(function (e) { return e.id; }),
      id_parent: paiSel, data_programada: data.value,
      duracao: tempoMin !== TEMPO_PADRAO ? tempoMin * 60 : null      // sem mexer: o de sempre do servidor
    }, 'Criando a OS no Fracttal…').then(function (x) {
      ocupado(false, '');
      if (!x.ok) { SP.aviso(x.j.erro || 'Não consegui criar a OS.', true); return; }
      SP.aviso('OS ' + x.j.folio + ' criada a partir da solicitação Nº ' + f.id
               + (x.j.programada ? ', programada para ' + x.j.programada : '')
               + (x.j.tempo ? ', tempo estimado ' + x.j.tempo : '') + '.');
      tirar(f);          // "Aprovar avança para a próxima": são várias na fila
    });
  });

  // mudar o status / devolver ao supervisor: a mesma janela, o motivo é obrigatório
  function abrirStatus(codigo, rotulo) {
    if (!atual || soLeitura()) return;
    mT.textContent = (rotulo || 'Mudar status') + ' — solicitação ' + atual.id;
    mSt.value = codigo && temOpcao(mSt, codigo) ? codigo : (mSt.options[0] ? mSt.options[0].value : '');
    mMot.value = ''; mOk.disabled = true; mOk.textContent = rotulo || 'Mudar status';
    modal.hidden = false; mMot.focus();
  }
  function fecharModal() { modal.hidden = true; }
  bStatus.addEventListener('click', function () { abrirStatus('', 'Mudar status'); });
  devolver.addEventListener('click', function () { abrirStatus('AGAIN_REQUEST_TODO', 'Devolver ao supervisor'); });
  mMot.addEventListener('input', function () { mOk.disabled = !mMot.value.trim(); });
  modal.addEventListener('click', function (e) { if (e.target.hasAttribute('data-fechar')) fecharModal(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !modal.hidden) fecharModal(); });
  function colunaDe(f) {           // solic_web.coluna_de: o que separa é ter ou não OS, não o id_status
    var st = String(f.status || '').toLowerCase();
    if (st.indexOf('cancelada') >= 0 || st.indexOf('rejeitada') >= 0) return 'finalizada';
    if (st.indexOf('reaberta') >= 0 && !f.id_work_order) return 'fora';
    if (!f.id_work_order) return 'pendente';
    return (st.indexOf('conclu') >= 0 || st.indexOf('resolvid') >= 0) ? 'finalizada' : 'andamento';
  }
  mOk.addEventListener('click', function () {
    var f = atual, motivo = mMot.value.trim();
    if (!f || !motivo) return;
    mOk.disabled = true;
    SP.pedir('/os/api/solic/' + encodeURIComponent(f.id) + '/status', {codigo: mSt.value, motivo: motivo}, 'Mudando o status no Fracttal…')
      .then(function (x) {
        if (!x.ok) { mOk.disabled = false; SP.aviso('Não consegui mudar o status. ' + (x.j.erro || ''), true); return; }
        fecharModal();
        SP.aviso(x.j.mensagem || 'Status alterado.');
        f.status = x.j.status || f.status; f.cor = '';
        if (colunaDe(f) !== 'pendente') tirar(f); else pintarLista();
      });
  });

  // ── juntar várias solicitações numa OS (30/11/2026, o PCM: "Algumas pessoas solicitam várias SSs pra uma mesma OS, aí eu
  // preciso fazer esse processo na mão pelo Fracttal"). No Fracttal: uma tarefa por SS, marcar nas Tarefas Pendentes, "Criar
  // OS" e o técnico. Aqui: marcar na lista e criar pela janela; cada SS vira uma tarefa com o título e as subtarefas da ficha
  // dela, e o que é da OS (técnico, data, tipo, classificações, etiquetas) vem da janela. ──
  var jBarra = $('fl_juntar'), jN = $('fl_juntar_n'), jBtn = $('fl_juntar_btn'), jModal = $('fl_j_modal'),
      jT = $('fl_j_t'), jAviso = $('fl_j_aviso'), jDica = $('fl_j_dica'), jLista = $('fl_j_lista'), jResp = $('fl_j_resp'),
      jData = $('fl_j_data'), jTipo = $('fl_j_tipo'), jC1 = $('fl_j_c1'), jC2 = $('fl_j_c2'), jEtq = $('fl_j_etq'),
      jOk = $('fl_j_ok'), jSel = [], jEtqIds = [];
  jResp.innerHTML = resp.innerHTML; jTipo.innerHTML = tipo.innerHTML; jC1.innerHTML = c1.innerHTML; jC2.innerHTML = c2.innerHTML;
  function marcadasNaLista() {
    return itens.filter(function (f) { return marcadas.has(String(f.id)) && String(f.id) !== leitura; });
  }
  function pintarJuntar() {
    var n = marcadasNaLista().length;
    jBarra.hidden = !n;
    jN.textContent = n === 1 ? '1 marcada · marque mais uma' : n + ' marcadas';
    jBtn.disabled = n < 2;
  }
  $('fl_juntar_limpar').addEventListener('click', function () { marcadas.clear(); pintarLista(); });
  function distintos(l, chave) {
    var v = []; l.forEach(function (f) { var x = String(f[chave] || '').trim(); if (x && v.indexOf(x) < 0) v.push(x); });
    return v;
  }
  function etiquetasDe(f) {          // as do tema dela (a regra da ficha: `etqDoTema`), pelo nome
    var t = temaDe(f.tema);
    if (t && t.etiquetas) return t.etiquetas.map(up);
    return ((t && t.perf_tema) || f.perf_ativo) ? [PERF] : [];
  }
  function abrirJuntar() {
    guardarFicha();
    jSel = marcadasNaLista();
    if (jSel.length < 2) return;
    jT.textContent = 'Criar uma OS com ' + jSel.length + ' solicitações';
    var usinas = distintos(jSel, 'usina'), ativos = distintos(jSel, 'ativo');
    jAviso.hidden = usinas.length < 2;
    jAviso.textContent = usinas.length < 2 ? '' : 'Atenção: são de ' + usinas.length + ' usinas diferentes ('
      + usinas.join(', ') + '). A OS vai levar uma tarefa em cada uma — confira se é isso mesmo.';
    jDica.textContent = (ativos.length > 1 ? 'Ativos diferentes: cada solicitação vira uma tarefa no ativo dela. '
      : 'Todas no mesmo ativo: cada solicitação vira uma tarefa nele. ')
      + 'O título e as subtarefas são os da ficha de cada uma.';
    var sem = jSel.filter(function (f) { return !f.ativo_ok; });
    jLista.innerHTML = jSel.map(function (f) {
      return '<div class="spc-j-item"><span class="spc-j-item-t">Nº ' + esc(f.id) + ' · ' + esc(f.titulo || f.titulo_orig || '—') + '</span>'
        + '<span class="spc-j-item-sub">' + esc(f.usina) + ' · ' + esc(f.ativo) + (f.ativo_ok ? '' : ' · ativo fora do catálogo') + '</span>'
        + '<span class="spc-tempo" title="Tempo estimado desta tarefa (HH:mm)"><input type="text" inputmode="numeric" maxlength="5" autocomplete="off"'
        + ' data-tempo="' + esc(f.id) + '" value="' + hhmm(TEMPO_PADRAO) + '" aria-label="Tempo estimado da solicitação Nº ' + esc(f.id) + ' (HH:mm)"></span></div>';
    }).join('');
    if (sem.length) {
      jAviso.hidden = false;
      jAviso.textContent = (jAviso.textContent ? jAviso.textContent + ' ' : '') + 'Sem o ativo no catálogo: Nº '
        + sem.map(function (f) { return f.id; }).join(', ') + '. Recarregue os ativos antes; com elas, nada é criado.';
    }
    // o técnico: o sugerido, se todas sugerem o mesmo e ele está na lista
    var tecs = distintos(jSel, 'tecnico'), achou = '';
    if (tecs.length === 1) {
      for (var i = 0; i < jResp.options.length; i++) {
        if (jResp.options[i].value && jResp.options[i].text.trim().toLowerCase() === tecs[0].toLowerCase()) { achou = jResp.options[i].value; break; }
      }
    }
    jResp.value = achou;
    var datas = jSel.map(function (f) { return f.data_sug_iso || ''; }).filter(Boolean).sort();
    jData.value = datas[0] || '';
    jTipo.value = temOpcao(jTipo, D.tipo_padrao) ? D.tipo_padrao : (jTipo.options[0] ? jTipo.options[0].value : '');
    jC1.value = temOpcao(jC1, D.classif1_padrao) ? D.classif1_padrao : '';
    var discs = distintos(jSel.map(function (f) { return {d: (temaDe(f.tema) || {}).disciplina || ''}; }), 'd');
    jC2.value = discs.length === 1 && temOpcao(jC2, discs[0]) ? discs[0] : '';
    var nomes = [];
    jSel.forEach(function (f) { etiquetasDe(f).forEach(function (n) { if (nomes.indexOf(n) < 0) nomes.push(n); }); });
    var achadas = nomes.map(function (n) { return ETQ.filter(function (e) { return up(e.nome) === n; })[0]; }).filter(Boolean);
    jEtqIds = achadas.map(function (e) { return e.id; });
    jEtq.textContent = achadas.length ? achadas.map(function (e) { return e.nome; }).join(', ') + ' (dos temas)' : 'nenhuma (os temas não pedem)';
    jOk.disabled = false;
    jModal.hidden = false;
    // o foco na janela, e não no Técnico: a busca dele abre a lista ao ganhar o foco e cobria a janela (30/11/2026)
    jModal.querySelector('[role=dialog]').focus();
  }
  function fecharJuntar() { jModal.hidden = true; }
  jBtn.addEventListener('click', abrirJuntar);
  jModal.addEventListener('click', function (e) { if (e.target.hasAttribute('data-fechar')) fecharJuntar(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !jModal.hidden) fecharJuntar(); });
  jLista.addEventListener('change', function (e) {             // o que não é tempo volta ao padrão
    if (!e.target.hasAttribute('data-tempo')) return;
    var m = lerTempo(e.target.value);
    e.target.value = hhmm(m == null ? TEMPO_PADRAO : m);
  });
  jOk.addEventListener('click', function () {
    if (!jResp.value) {
      SP.aviso('Escolha o técnico da OS. Sem ele as tarefas nascem e NÃO viram OS numerada — ficam pendentes no kanban do '
               + 'Fracttal e ninguém as vê.', true);
      return;
    }
    if (jSel.some(function (f) { return !f.ativo_ok; })) {
      SP.aviso('Há solicitação sem o ativo no catálogo. Recarregue os ativos e tente de novo.', true);
      return;
    }
    var itensJ = {}, total = 0;
    jSel.forEach(function (f) {
      var campo = jLista.querySelector('[data-tempo="' + String(f.id).replace(/"/g, '') + '"]');
      var m = campo ? lerTempo(campo.value) : null;
      m = m == null ? TEMPO_PADRAO : m;
      total += m;
      itensJ[String(f.id)] = {titulo: (f.titulo || f.titulo_orig || '').trim(), subtarefas: f.subs || [],
                              duracao: m !== TEMPO_PADRAO ? m * 60 : null};
    });
    var quando = jData.value ? ', programada para ' + dataSug({data_sug_iso: jData.value}) : ' (sem data: programada para agora)';
    var usinas = distintos(jSel, 'usina');
    if (!window.confirm('Criar UMA OS com as ' + jSel.length + ' solicitações (Nº ' + jSel.map(function (f) { return f.id; }).join(', ')
                        + ')' + quando + ', técnico ' + jResp.options[jResp.selectedIndex].text + ', tempo total ' + hhmm(total)
                        + (usinas.length > 1 ? ', em ' + usinas.length + ' usinas diferentes' : '')
                        + '?\n\nA API do Fracttal NÃO edita OS já criada — confira antes.')) return;
    jOk.disabled = true;
    SP.pedir('/os/api/solic/juntar', {
      ids: jSel.map(function (f) { return f.id; }), itens: itensJ, id_responsible: jResp.value,
      responsavel: jResp.options[jResp.selectedIndex].text, data_programada: jData.value, tipo: jTipo.value,
      classif1: jC1.value, classif2: jC2.value, etiquetas: jEtqIds
    }, 'Criando a OS no Fracttal…').then(function (x) {
      jOk.disabled = false;
      if (!x.ok) { SP.aviso(x.j.erro || 'Não consegui criar a OS.', true); return; }
      fecharJuntar();
      SP.aviso(x.j.mensagem || ('OS ' + x.j.folio + ' criada.'), !!(x.j.fora && x.j.fora.length) || !!x.j.anexos_falhas);
      var foram = (x.j.entraram || []).map(String);
      jSel.forEach(function (f) { marcadas.delete(String(f.id)); });
      var ficou = atual && foram.indexOf(String(atual.id)) < 0 ? atual : null;
      itens = itens.filter(function (f) { return foram.indexOf(String(f.id)) < 0; });
      if (atual && !ficou) { atual = null; selecionar(itens[0] || null); } else pintarLista();
    });
  });

  pintarLista();
  selecionar(itens.filter(function (f) { return String(f.id) === String(D.sel || ''); })[0] || itens[0] || null);
  window.addEventListener('resize', revisarVer);
})();
