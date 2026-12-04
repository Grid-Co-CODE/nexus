// os_creator/os_web/static/tradicional.js — o wizard "Tradicional" do app, no navegador. Mesma lógica: Step1 (cascata
// Cliente → Usina → Tipo → Ativos, seleção múltipla que persiste entre filtros, imagens por ativo, duas datas), Step2
// (descrição, observação, etiquetas, tipo/classificações/criticidade), Step3 (subtarefas, mínimo 1) e o Step 4
// ResponsavelDialog (responsável, "já realizada", agrupar, OS pai, Gerar N OS). Confirmação antes de criar.
(function () {
  const root = document.getElementById('trad');
  if (!root) return;
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const enc = encodeURIComponent;
  const apiErro = (j, r) => (j && j.erro) ? (j.login ? j.erro + ' Entre de novo em /os/login.' : j.erro) : ('HTTP ' + r.status);
  const PASSOS = ['Ativo + Data', 'Detalhes da Tarefa', 'Sub tarefas', 'Responsável'];   // app.py::STEP_LABELS
  const CRIT_DEFAULT = root.dataset.critDefault;
  // as subtarefas com que a tela abre (Levi, 25/10/2026: "quero que essas subtarefas já fiquem como padrão na parte de
  // criação de OS do zero!"), as de `tradicional_web.SUBS_PADRAO`
  const SUBS_PADRAO = (() => { try { return JSON.parse(root.dataset.subsPadrao || '[]'); } catch (e) { return []; } })();
  const LIMITE = 4 * 1024 * 1024;                                                          // MAX_CONTENT_LENGTH do app

  async function getJson(url) {
    const r = await OsCarga.buscar(url, {credentials: 'same-origin'}, 'Carregando…');
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(apiErro(j, r));
    return j;
  }

  // ── "Passo N de 4 · rótulo" + barra (MainWindow._go) ──
  const steplbl = $('steplbl'), prog = $('prog');
  function irPara(i, rolar) {
    steplbl.textContent = 'Passo ' + (i + 1) + ' de 4  ·  ' + PASSOS[i];
    prog.style.width = ((i + 1) * 25) + '%';
    const card = $('card' + (i + 1));
    if (card && rolar !== false) card.scrollIntoView({behavior: 'smooth', block: 'start'});
  }
  // sem os "Próximo" (Levi, 26/10/2026), o "Passo N de 4" segue o passo em que a pessoa está mexendo
  [1, 2, 3].forEach((n) => { const c = $('card' + n); if (c) c.addEventListener('focusin', () => irPara(n - 1, false)); });

  // ── barra "Clonar OS nº" → a tela de clonagem ──
  const cloneIn = $('clone_in');
  function clonar() { const n = (cloneIn.value || '').replace(/\D/g, ''); if (n) location.href = '/os/clonar?folio=' + enc(n); }
  $('b_clone').onclick = (e) => { e.preventDefault(); clonar(); };
  cloneIn.onkeydown = (e) => { if (e.key === 'Enter') clonar(); };

  // ═══ Passo 1 — Step1 ═══
  const cbCli = $('cb_cliente'), cbUsi = $('cb_usina'), cbTipo = $('cb_tipo'), busca = $('busca'), tbody = $('tbody'), hint = $('hint');
  const dtProg = $('dt_prog'), dtExec = $('dt_exec');
  // o Tempo estimado (02/12/2026): o HH:mm da Fila do PCM; começa no de sempre e só vai se a pessoa mexer
  const tempoEst = $('tempo_est'), tempoSetas = tempoEst.parentNode.querySelectorAll('.tp-b');
  const TEMPO_PADRAO = Math.floor((Number(root.dataset.tempoPadrao) || 600) / 60);
  let tempoMin = TEMPO_PADRAO;
  let assets = [];                    // ativos da usina atual (Step1._assets, já filtrado por cliente/usina)
  const marcados = new Map();         // id -> ativo: persiste entre filtros E entre usinas (Step1._checked)
  // 10 em 10 (Levi, 22/09): so a EXIBICAO; o marcado continua valendo fora da tela
  const PAGINA = 10;
  let limite = PAGINA;
  // O RODAPE da tabela, o mesmo da Performance: quantos de quantos, quantos MARCADOS estao fora
  // da tela (cada um vira uma OS/solicitacao, e nao ve-los nao pode significar nao saber), e os
  // dois botoes. O flex vai num DIV dentro do <td>: no proprio <td> ele anularia o colspan.
  function rodapeMais(rows, vis, estaMarcado, colunas) {
    if (rows.length <= vis.length) return '';
    const fora = rows.slice(vis.length).filter(estaMarcado).length, faltam = rows.length - vis.length;
    return '<tr class="mais"><td colspan="' + colunas + '"><div class="mais-in">'
      + '<span class="os-ajuda">Mostrando ' + vis.length + ' de ' + rows.length + ' ativos'
      + (fora ? ' · <b>' + fora + ' marcado(s) fora da tela</b>' : '') + '</span>'
      + '<button type="button" class="os-btn secondary mini" data-mais="' + PAGINA + '">Mostrar mais ' + Math.min(PAGINA, faltam) + '</button>'
      + '<button type="button" class="os-btn secondary mini" data-mais="tudo">Mostrar todos (' + rows.length + ')</button>'
      + '</div></td></tr>';
  }

  const imgs = new Map();             // id -> [{file, nome, url}] (Step1._imgs — anexo por ativo)
  let progTocada = false;             // a data programada já foi editada à mão? (Step1._prog_tocada)

  function toLocal(d) { const p = (x) => (x < 10 ? '0' : '') + x; return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()) + 'T' + p(d.getHours()) + ':' + p(d.getMinutes()); }
  function agoraLocal() { const d = new Date(); d.setSeconds(0, 0); return toLocal(d); }
  function amanhaLocal() { const d = new Date(); d.setDate(d.getDate() + 1); d.setSeconds(0, 0); return toLocal(d); }

  // os ativos do cliente vêm UMA vez, com as usinas, e a usina filtra na tela (Levi, 28/10/2026: "Aplique o mesmo
  // carregamento único dos ativos no Criar OS", o mesmo da Nova solicitação). O cliente que já veio nesta página não é
  // pedido de novo; o ↻ esquece tudo (relê o catálogo do Fracttal)
  const porCliente = new Map();
  async function doCliente(cli) {
    if (!porCliente.has(cli)) porCliente.set(cli, await getJson('/os/api/tradicional/catalogo?cliente=' + enc(cli) + '&ativos=1'));
    return porCliente.get(cli);
  }
  async function onCliente() {
    const cli = cbCli.value;
    cbUsi.innerHTML = '<option value="">— Selecione a usina —</option>'; cbUsi.disabled = true;
    if (cli) {
      try {
        const j = await doCliente(cli);
        if (cbCli.value !== cli) return;                          // trocou de cliente enquanto lia
        cbUsi.innerHTML += (j.usinas || []).map((u) => '<option value="' + esc(u) + '">' + esc(u) + '</option>').join('');
        cbUsi.disabled = !(j.usinas || []).length;
      } catch (e) { hint.textContent = '⚠ ' + e.message; }
    }
    await onUsina();
  }

  async function onUsina() {
    const cli = cbCli.value, usi = cbUsi.value;
    cbTipo.innerHTML = '<option value="">Todos os tipos</option>'; cbTipo.disabled = true; assets = [];
    if (usi) {
      try {
        const j = await doCliente(cli);
        if (cbUsi.value !== usi) return;
        assets = (j.ativos || []).filter((a) => a.usina === usi); limite = PAGINA;
        const tipos = [...new Set(assets.map((a) => a.tipo).filter(Boolean))].sort((x, y) => (x < y ? -1 : x > y ? 1 : 0));
        cbTipo.innerHTML += tipos.map((t) => '<option value="' + esc(t) + '">' + esc(t) + '</option>').join('');
        cbTipo.disabled = !tipos.length;
      } catch (e) { hint.textContent = '⚠ ' + e.message; return; }
    }
    refreshAtivos();
  }

  function refreshAtivos() {                                   // Step1._refresh_ativos
    const usi = cbUsi.value, tipo = cbTipo.value, txt = (busca.value || '').trim().toLowerCase();
    if (!usi) {
      tbody.innerHTML = '<tr class="vazio"><td colspan="2">Selecione cliente e usina para ver os ativos.</td></tr>';
      atualizaHint('Selecione cliente e usina para ver os ativos.'); return;
    }
    const rows = assets.filter((a) => a.tipo && (!tipo || a.tipo === tipo) && (!txt || String(a.label || '').toLowerCase().includes(txt)));
    const vis = rows.slice(0, limite);
    tbody.innerHTML = vis.map((a) => {
      const n = (imgs.get(a.id) || []).length;
      return '<tr data-id="' + a.id + '"><td><label class="trad-chk"><input type="checkbox" class="chk"' + (marcados.has(a.id) ? ' checked' : '') +
        '> <span>' + esc(a.label) + '</span></label></td><td class="c-anx"><button type="button" class="os-btn secondary mini anx' + (n ? ' tem' : '') +
        '">' + (n ? n + ' imagem(ns)' : 'Anexar') + '</button></td></tr>';
    }).join('') + rodapeMais(rows, vis, (a) => marcados.has(a.id), 2);
    atualizaHint(rows.length + ' ativo(s) nesta seleção');
  }

  // ── as usinas dos marcados (Levi, 26/10/2026). O marcado continua marcado ao trocar de usina (Step1._checked), e
  //    ninguém via: a OS 16996 nasceu num tracker de outra usina, junto com a 16995 (um inversor), com o título do
  //    inversor. Cada marcado guarda a usina em que foi marcado; mais de uma usina, a tela diz em cada passo. ──
  const comUsina = (a) => Object.assign({usina: cbUsi.value}, a);
  function usinasMarcadas() {                                  // usina → [ativos marcados nela], na ordem em que entraram
    const m = new Map();
    marcados.forEach((a) => { const u = a.usina || '?'; m.set(u, (m.get(u) || []).concat([a])); });
    return m;
  }
  function textoUsinas(sep) {
    return [...usinasMarcadas()].map(([u, l]) => u + ': ' + l.map((a) => a.curto || a.label || a.code).join(', ')).join(sep);
  }

  function atualizaHint(base) {                                // Step1._atualiza_hint
    const n = marcados.size, nu = usinasMarcadas().size;
    hint.textContent = n ? base + '  ·  ' + n + ' marcado(s)' + (nu > 1 ? ' em ' + nu + ' usinas diferentes' : '') : base;
    if (typeof previaDesc === 'function') previaDesc();       // a prévia do título acompanha o 1º marcado
  }

  tbody.addEventListener('change', (ev) => {
    if (!ev.target.classList.contains('chk')) return;
    const id = Number(ev.target.closest('tr').dataset.id), a = assets.find((x) => x.id === id);
    if (ev.target.checked && a) marcados.set(id, comUsina(a)); else marcados.delete(id);
    atualizaHint(hint.textContent.split('  ·')[0]);
  });
  tbody.addEventListener('click', (ev) => {
    const mais = ev.target.dataset && ev.target.dataset.mais;
    if (mais) { limite = mais === 'tudo' ? Infinity : limite + PAGINA; refreshAtivos(); return; }
    if (!ev.target.classList.contains('anx')) return;
    const id = Number(ev.target.closest('tr').dataset.id), a = assets.find((x) => x.id === id);
    if (a) abrirImagens(a);
  });
  cbCli.onchange = onCliente;
  cbUsi.onchange = onUsina;
  cbTipo.onchange = () => { limite = PAGINA; refreshAtivos(); };
  busca.oninput = () => { limite = PAGINA; refreshAtivos(); };

  // as duas datas: incidente travado no passado (teto renovado por minuto) e programada = amanhã EM RELAÇÃO A AGORA
  // enquanto ninguém a editar à mão (Step1._sincronizar_prog — somar um dia ao incidente agendaria no passado)
  function sincronizarProg() { if (!progTocada) dtExec.value = amanhaLocal(); }
  $('b_agora').onclick = () => { dtProg.value = agoraLocal(); sincronizarProg(); };
  dtProg.addEventListener('input', sincronizarProg);
  dtExec.addEventListener('input', () => { progTocada = true; });
  setInterval(() => { dtProg.max = agoraLocal(); }, 60000);

  $('b_reload').onclick = async () => {                       // ↻ → load_assets_cached(force=True)
    hint.textContent = 'Recarregando ativos do Fracttal…';
    try {
      let j = await getJson('/os/api/tradicional/catalogo?recarregar=1');
      const recusa = j.recusa, falha = j.falha;               // a leitura que o catálogo não aceitou; o download que falhou
      // com o leitor do servidor (31/10/2026) o ↻ pediu os ativos NOVOS e voltou na hora: a lista pedida com ?novos=1
      // espera essa leitura (segundos) e já vem com eles; sem ele (o PC), o ↻ já trouxe o catálogo inteiro pelo RPC
      if (j.novos) j = await getJson('/os/api/tradicional/catalogo?novos=1');
      porCliente.clear();                                     // o catálogo foi relido: os ativos de cada cliente também
      const cur = cbCli.value;
      cbCli.innerHTML = '<option value="">— Selecione o cliente —</option>' + (j.clientes || []).map((c) => '<option value="' + esc(c) + '"' + (c === cur ? ' selected' : '') + '>' + esc(c) + '</option>').join('');
      // o desfecho da busca dos novos (revisão 1 da 2.2): não terminou, falhou, ficou para a noite, nenhum ou quantos
      const dn = j.novos_desfecho;
      $('ativos_de').textContent = [j.ativos_de, dn && dn.texto, recusa, falha].filter(Boolean).join('  ·  ');
      $('ativos_de').title = j.ativos_de_titulo || '';        // as duas horas: a lista completa e os novos (Ruling AL)
      await onCliente();
    } catch (e) { hint.textContent = 'Não consegui recarregar os ativos: ' + e.message; }
  };

  // ═══ Passo 2 — Step2 + TipoTarefaBox ═══
  const desc = $('desc'), obs = $('obs'), etiqBusca = $('etiq_busca'), etiqLista = $('etiq_lista');
  const cbTipoTarefa = $('cb_tipo_tarefa'), cbCrit = $('cb_crit'), cbC1 = $('cb_c1'), cbC2 = $('cb_c2');
  let labels = [];                    // catálogo [{id, description, color}]
  const etiqMarcadas = new Set();     // ids marcados (persistem ao filtrar)

  async function carregarEtiquetas() {
    try { labels = (await getJson('/os/api/tradicional/etiquetas')).etiquetas || []; } catch (e) { labels = []; }
    etiqBusca.placeholder = labels.length ? 'Filtrar etiquetas…' : '⚠ etiquetas não carregaram';
    filtrarEtiq();
  }
  // a lista das etiquetas só aparece ao pesquisar (Levi, 26/10/2026: "não precisa ficar mostrando as opções, o ideal é
  // quando a pessoa for pesquisar aparece a lista"); as marcadas ficam embaixo, cada uma um botão que a tira
  function filtrarEtiq() {
    const txt = (etiqBusca.value || '').trim();
    const vis = txt ? labels.filter((l) => casaNome(l.description, txt)) : [];
    etiqLista.hidden = !txt;
    etiqLista.innerHTML = vis.map((l) => '<label class="trad-item"><input type="checkbox" value="' + esc(l.id) + '"' + (etiqMarcadas.has(l.id) ? ' checked' : '') + '> ' + esc(l.description) + '</label>').join('')
      || (txt ? '<div class="trad-vazio">Nenhuma etiqueta com “' + esc(txt) + '”.</div>' : '');
    pintarEtiqMarcadas();
  }
  function pintarEtiqMarcadas() {
    $('etiq_marcadas').innerHTML = labels.filter((l) => etiqMarcadas.has(l.id))
      .map((l) => '<button type="button" class="os-btn secondary mini" data-tira="' + esc(l.id) + '" title="Tirar a etiqueta">' + esc(l.description) + ' ✕</button>').join('');
  }
  etiqBusca.oninput = filtrarEtiq;
  etiqBusca.addEventListener('keydown', (ev) => { if (ev.key === 'Escape') { etiqBusca.value = ''; filtrarEtiq(); } });
  etiqLista.addEventListener('change', (ev) => {
    if (ev.target.type !== 'checkbox') return;
    const id = Number(ev.target.value);
    if (ev.target.checked) etiqMarcadas.add(id); else etiqMarcadas.delete(id);
    pintarEtiqMarcadas();
  });
  $('etiq_marcadas').addEventListener('click', (ev) => {
    const b = ev.target.closest('[data-tira]'); if (!b) return;
    etiqMarcadas.delete(Number(b.dataset.tira)); filtrarEtiq();
  });

  function fill(cb, itens, comNenhuma) {
    cb.innerHTML = (comNenhuma ? '<option value="">— nenhuma —</option>' : '') + (itens || []).map((it) => '<option value="' + esc(it.id) + '">' + esc(it.description || '?') + '</option>').join('');
  }
  async function carregarTipos() {                            // TipoTarefaBox._carregar → api.get_tipos_classif
    try {
      const j = await getJson('/os/api/tradicional/tipos');
      fill(cbTipoTarefa, j.tipos, false); fill(cbC1, j.c1, true); fill(cbC2, j.c2, true);
    } catch (e) { cbTipoTarefa.innerHTML = '<option value="">⚠ falha ao carregar — relogue</option>'; }
  }
  const tipoPronto = () => !!cbTipoTarefa.value;              // TipoTarefaBox.is_ready
  // o título de cada OS é "[Ativo] - Título", com o nome curto do SEU ativo (26/10/2026; o servidor monta com
  // `tradicional_web.titulo_da_os`): o ativo da usina vira "Usina", a marca [Ativo] vale, e o que já começa pelo ativo não
  // repete. `nome_titulo` vem do catálogo da cascata, o mesmo nome que o servidor usa
  function tituloCom(v, curto) {
    if (v.indexOf('[Ativo]') >= 0) return v.replace('[Ativo]', '[' + curto + ']');
    return v.toLowerCase().indexOf(('[' + curto + ']').toLowerCase()) === 0 ? v : '[' + curto + '] - ' + v;
  }
  function previaDesc() {
    const v = desc.value.trim(), m = [...marcados.values()], el = $('hint_desc');
    if (!v || !m.length) { el.textContent = 'Escreva só o título: o nome de cada ativo entra sozinho na frente.'; return; }
    el.textContent = 'Vai sair “' + tituloCom(v, nomeTitulo(m[0])) + '”'
      + (m.length > 1 ? ' — e assim com o nome de cada um dos ' + m.length + ' ativos marcados.' : '.');
  }
  const nomeTitulo = (a) => a.nome_titulo || a.curto || 'Ativo';
  desc.oninput = previaDesc;
  $('b_back2').onclick = () => irPara(0);

  // ═══ Passo 3 — Step3 ═══
  const subsEl = $('subs'), bDone = $('b_done'), res = $('resultado');
  function addSub(text) {
    const row = document.createElement('div'); row.className = 'trad-sub';
    row.innerHTML = '<input type="text" class="sub" value="' + esc(text || '') + '"><button type="button" class="os-btn secondary trad-x" title="Remover">✕</button>';
    subsEl.appendChild(row); renum(); updSubs();
  }
  function renum() { subsEl.querySelectorAll('input.sub').forEach((i, k) => { i.placeholder = 'Descrição da sub tarefa ' + (k + 1); }); }
  function subtarefas() { return [...subsEl.querySelectorAll('input.sub')].map((i) => i.value.trim()).filter(Boolean); }
  function updSubs() { bDone.disabled = !subtarefas().length; }
  subsEl.addEventListener('click', (ev) => {
    if (!ev.target.classList.contains('trad-x')) return;
    if (subsEl.children.length <= 1) return;                   // mantém o mínimo de 1
    ev.target.closest('.trad-sub').remove(); renum(); updSubs();
  });
  subsEl.addEventListener('input', updSubs);
  $('b_add_sub').onclick = () => addSub('');
  function subtarefasPadrao() { subsEl.innerHTML = ''; (SUBS_PADRAO.length ? SUBS_PADRAO : ['']).forEach((s) => addSub(s)); }
  $('b_back3').onclick = () => irPara(1);

  function mostrarResultado(msg, ruim) {
    res.hidden = false; res.classList.toggle('ruim', !!ruim); res.textContent = msg;
    res.scrollIntoView({behavior: 'smooth', block: 'nearest'});
  }

  bDone.onclick = () => {                                     // MainWindow._gerar_os
    if (!marcados.size) { mostrarResultado('Marque ao menos um ativo no Passo 1.', true); irPara(0); return; }
    if (!tipoPronto()) { mostrarResultado('O tipo de tarefa ainda não carregou (ou a sessão expirou). Aguarde um instante ou relogue antes de gerar.', true); irPara(1); return; }
    if (!desc.value.trim()) { mostrarResultado('Preencha o Título da tarefa no Passo 2.', true); irPara(1); return; }
    if (!pessoaSel) { mostrarResultado('Escolha o técnico responsável no Passo 2.', true); irPara(1); respBusca.focus(); return; }
    if (ospaiIn.value.trim() && !ospaiSel) {
      mostrarResultado('Escolha a OS pai na lista que aparece ao digitar o número (Passo 1) — ou apague o campo.', true);
      irPara(0); ospaiIn.focus(); return;
    }
    if (!subtarefas().length) return;
    abrirResponsavel();
  };

  // ═══ Passo 4 — ResponsavelDialog ═══
  const modal = $('modal_resp'), respBusca = $('resp_busca'), respLista = $('resp_lista'), bGerar = $('b_gerar'), bCancel = $('b_cancel');
  const ckFin = $('ck_fin'), finpanel = $('finpanel'), finIni = $('fin_ini'), finFim = $('fin_fim'), finResp = $('fin_resp');
  const ckAgrupar = $('ck_agrupar'), wAgrupar = $('w_agrupar'), ospaiIn = $('ospai_in'), ospaiLista = $('ospai_lista'), respErro = $('resp_erro');
  let pessoas = null, pessoaSel = null, ospaiSel = null, ospaiTimer = null;

  function erroModal(m) { respErro.hidden = !m; respErro.textContent = m ? '⚠ ' + m : ''; }

  async function abrirResponsavel() {
    const n = marcados.size, nu = usinasMarcadas().size;
    $('resp_titulo').innerHTML = '<b>' + n + ' OS</b> a gerar — confira antes de gerar:';
    const m0 = [...marcados.values()][0];
    $('resp_quem').innerHTML = 'Responsável: <b>' + esc(pessoaSel.name) + '</b>' + (ospaiSel ? ' · OS pai: <b>' + esc(ospaiSel.folio) + '</b>' : '')
      + '<br>Título: “' + esc(tituloCom(desc.value.trim(), nomeTitulo(m0))) + '”' + (n > 1 ? ' (e assim com cada ativo)' : '');
    $('resp_usinas').hidden = nu < 2;
    $('resp_usinas').textContent = nu < 2 ? '' : 'Atenção: os ativos marcados são de ' + nu + ' usinas diferentes — confira: '
      + textoUsinas(' · ') + '.';
    bGerar.textContent = n > 1 ? 'Gerar ' + n + ' OS' : 'Gerar OS'; bGerar.disabled = false;
    wAgrupar.hidden = !(n > 1); ckAgrupar.checked = false; $('fin').hidden = false;     // agrupar só com mais de um ativo
    ckFin.checked = false; finpanel.hidden = true;
    document.querySelector('input[name=fin_dest][value=final]').checked = true;          // default Finalizados
    finIni.value = dtProg.value; finFim.value = dtProg.value;                            // data inicial = incidente do Passo 1
    finResp.innerHTML = subtarefas().map(() => '').length
      ? subtarefas().map((s) => '<div class="trad-sub-lbl">' + esc(s) + '</div><input type="text" class="resp" placeholder="Resposta…">').join('') : '';
    ospaiLista.hidden = true; erroModal('');
    modal.hidden = false; document.body.classList.add('os-modal-aberto');
    irPara(3, false);
    bGerar.focus();
  }
  function fecharModal() {
    modal.hidden = true; document.body.classList.remove('os-modal-aberto');
    irPara(2, false);
  }
  async function carregarPessoas() {                          // ResponsavelDialog._carregar → api.get_responsaveis
    respBusca.placeholder = 'carregando responsáveis…';
    try {
      pessoas = (await getJson('/os/api/responsaveis')).pessoas || [];
      respBusca.placeholder = 'Filtrar responsável…';
    } catch (e) { pessoas = null; respBusca.placeholder = '⚠ ' + e.message; }
    filtrarPessoas();
  }
  // Levi, 08/10/2026 ("conseguir digitar no responsável na criação de OS"): a busca daqui casa como a comum do
  // os_busca.js — sem acento, sem caixa, palavra por palavra ("joao" acha "João"; antes só achava "joão") — e as setas e
  // o Enter escolhem sem largar o teclado. O Enter só ESCOLHE: quem gera as OS continua sendo o botão.
  const casaNome = (nome, txt) => (window.OsBusca ? window.OsBusca.casa(nome, txt)
    : String(nome || '').toLowerCase().includes(String(txt || '').trim().toLowerCase()));
  const pessoasVisiveis = () => (pessoas || []).filter((p) => casaNome(p.name, respBusca.value));
  function filtrarPessoas() {
    const txt = (respBusca.value || '').trim();
    respLista.innerHTML = pessoasVisiveis()
      .map((p) => '<div class="trad-pessoa' + (pessoaSel && pessoaSel.id_personnel === p.id_personnel ? ' on' : '') + '" data-id="' + esc(p.id_personnel) + '">' + esc(p.name) + '</div>').join('')
      || (pessoas && txt ? '<div class="trad-vazio">Ninguém com “' + esc(txt) + '”.</div>' : '');
    const on = respLista.querySelector('.trad-pessoa.on');            // a escolhida fica à vista quando as setas a movem
    if (on) {
      const r = on.getBoundingClientRect(), c = respLista.getBoundingClientRect();
      if (r.top < c.top) respLista.scrollTop -= c.top - r.top;
      else if (r.bottom > c.bottom) respLista.scrollTop += r.bottom - c.bottom;
    }
  }
  respBusca.oninput = filtrarPessoas;
  respBusca.addEventListener('keydown', (e) => {
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp' && e.key !== 'Enter') return;
    e.preventDefault();
    const vis = pessoasVisiveis();
    if (!vis.length) return;
    let k = vis.findIndex((p) => pessoaSel && p.id_personnel === pessoaSel.id_personnel);
    if (e.key !== 'Enter') k = k < 0 ? 0 : Math.max(0, Math.min(vis.length - 1, k + (e.key === 'ArrowDown' ? 1 : -1)));
    else if (k < 0) k = 0;
    pessoaSel = vis[k];
    filtrarPessoas(); pintarEscolhido();
  });
  respLista.addEventListener('click', (ev) => {
    const el = ev.target.closest('.trad-pessoa'); if (!el) return;
    pessoaSel = (pessoas || []).find((p) => String(p.id_personnel) === el.dataset.id) || null;
    filtrarPessoas(); pintarEscolhido();
  });
  // o técnico mora no Passo 2 desde 26/10/2026: a escolha aparece embaixo da lista (o duplo clique que gerava saiu: aqui
  // ele geraria sem a conferência do Passo 4)
  function pintarEscolhido() {
    $('resp_sel').textContent = pessoaSel ? 'Escolhido: ' + pessoaSel.name : 'Nenhum técnico escolhido.';
  }
  ckFin.onchange = () => { finpanel.hidden = !ckFin.checked; };
  ckAgrupar.onchange = () => {                                // _on_agrupar: agrupar e "já realizada" não combinam
    $('fin').hidden = ckAgrupar.checked;
    if (ckAgrupar.checked) { ckFin.checked = false; finpanel.hidden = true; }
  };

  // OS pai (OsPaiPicker): digitou → 300 ms → buscar_os_pai; escolher guarda o id; digitar de novo cancela a escolha
  ospaiIn.addEventListener('input', () => { ospaiSel = null; clearTimeout(ospaiTimer); ospaiTimer = setTimeout(buscarOsPai, 300); });
  async function buscarOsPai() {
    const termo = ospaiIn.value.trim();
    if (!termo) { ospaiLista.hidden = true; return; }
    let lista = [];
    try { lista = (await getJson('/os/api/tradicional/os-pai?q=' + enc(termo))).resultados || []; } catch (e) { lista = []; }
    ospaiLista.innerHTML = lista.map((r) => '<div class="trad-ospai-item" data-id="' + esc(r.id) + '" data-folio="' + esc(r.folio) + '">' + esc(r.folio) + (r.descricao ? ' — ' + esc(r.descricao) : '') + '</div>').join('');
    ospaiLista.hidden = !lista.length;
  }
  ospaiLista.addEventListener('mousedown', (ev) => {         // mousedown: o blur do campo fecha a lista logo depois
    const it = ev.target.closest('.trad-ospai-item'); if (!it) return;
    ev.preventDefault();
    ospaiSel = {id: Number(it.dataset.id), folio: it.dataset.folio};
    ospaiIn.value = it.textContent; ospaiLista.hidden = true;
  });
  ospaiIn.addEventListener('blur', () => { setTimeout(() => { ospaiLista.hidden = true; }, 150); });

  async function gerar() {                                    // ResponsavelDialog._gerar
    if (!pessoaSel) return;
    const ativos = [...marcados.values()];
    const agrupar = ativos.length > 1 && ckAgrupar.checked;
    let finalizar = null;
    if (ckFin.checked && !agrupar) {
      if (finIni.value && finFim.value && finFim.value < finIni.value) { erroModal('A Data final não pode ser anterior à Data inicial.'); return; }
      finalizar = {to_in_review: document.querySelector('input[name=fin_dest]:checked').value === 'verif', ini: finIni.value, fim: finFim.value,
                   respostas: [...finResp.querySelectorAll('input.resp')].map((i) => i.value.trim())};
    }
    const opt = (cb) => (cb.selectedOptions[0] && cb.value) ? cb.selectedOptions[0].textContent : '';
    const payload = {
      ativos: ativos.map((a) => a.id), desc: desc.value.trim(), obs: obs.value.trim(),
      tipo: {id_main: cbTipoTarefa.value || null, desc_main: opt(cbTipoTarefa), id_priorities: cbCrit.value,
             id_c1: cbC1.value || null, desc_c1: opt(cbC1), id_c2: cbC2.value || null, desc_c2: opt(cbC2)},
      etiquetas: labels.filter((l) => etiqMarcadas.has(l.id)).map((l) => ({id: l.id, description: l.description})),
      subs: subtarefas(), event: dtProg.value, prog: dtExec.value,
      duracao: tempoMin !== TEMPO_PADRAO ? tempoMin * 60 : null,       // sem mexer: o de sempre do servidor (10 min)
      responsavel: {id_personnel: pessoaSel.id_personnel, name: pessoaSel.name, code: pessoaSel.code},
      os_pai: ospaiSel, agrupar: agrupar, finalizar: finalizar,
    };
    let total = 0; ativos.forEach((a) => (imgs.get(a.id) || []).forEach((im) => { total += im.file.size; }));
    if (total > LIMITE) { erroModal('As imagens somam ' + (total / 1048576).toFixed(1) + ' MB; o limite por envio é 4 MB. Remova algumas imagens.'); return; }
    const frase = agrupar ? 'Vou criar 1 OS com ' + ativos.length + ' tarefas (uma por ativo marcado), responsável ' + pessoaSel.name + '.'
                          : 'Vou criar ' + ativos.length + ' OS — uma por ativo marcado —, responsável ' + pessoaSel.name + '.';
    const extra = finalizar ? '\nA OS nasce já realizada (' + (finalizar.to_in_review ? 'Verificação' : 'Finalizados') + ').' : '';
    const usinas = usinasMarcadas().size > 1
      ? '\n\nATENÇÃO: os ativos são de ' + usinasMarcadas().size + ' usinas diferentes:\n- ' + textoUsinas('\n- ') : '';
    const tempoTxt = '\nTempo estimado: ' + hhmm(tempoMin) + (agrupar ? ' por tarefa.' : ' por OS.');
    if (!confirm(frase + extra + tempoTxt + (ospaiSel ? '\nOS pai: ' + ospaiSel.folio + '.' : '') + usinas + '\n\nContinuar?')) return;
    bGerar.disabled = true; bCancel.disabled = true; erroModal('');
    const rotulo = bGerar.textContent; bGerar.textContent = 'Gerando…';
    try {
      let r;
      if (total > 0) {                                        // imagens → multipart: bytes, como Step1.selected_images()
        const fd = new FormData(); fd.append('payload', JSON.stringify(payload));
        ativos.forEach((a) => (imgs.get(a.id) || []).forEach((im) => fd.append('imagens:' + a.code, im.file, im.nome)));
        r = await OsCarga.buscar('/os/api/tradicional/criar', {method: 'POST', body: fd, credentials: 'same-origin'}, 'Criando a OS no Fracttal…');
      } else {
        r = await OsCarga.buscar('/os/api/tradicional/criar', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload), credentials: 'same-origin'}, 'Criando a OS no Fracttal…');
      }
      const j = await r.json().catch(() => ({}));
      if (!r.ok) { erroModal(apiErro(j, r)); return; }        // erro fica no diálogo, como o QMessageBox.critical do app
      fecharModal();
      mostrarResultado(j.mensagem || '', !j.ok);
      if (j.ok) novaOs();                                     // _final → nova_os(): volta pronto para outra OS
    } catch (e) { erroModal(String(e)); }
    finally { bGerar.disabled = false; bGerar.textContent = rotulo; bCancel.disabled = false; }
  }
  bGerar.onclick = gerar;

  // ── o tempo estimado: o HH:mm da Fila do PCM (solic_fila.js: lerTempo, hhmm, passoTempo) ──
  const p2t = (n) => (n < 10 ? '0' : '') + n;
  function hhmm(min) { const t = Math.max(0, Math.min(min, 23 * 60 + 59)); return p2t(Math.floor(t / 60)) + ':' + p2t(t % 60); }
  function lerTempo(txt) {                                   // "01:30" (ou "1:30", "0130") → minutos; null se não é tempo
    const m = /^\s*(\d{1,2}):?(\d{2})\s*$/.exec(txt || '');
    if (!m) return null;
    const h = Number(m[1]), mi = Number(m[2]), t = h * 60 + mi;
    return (h <= 23 && mi <= 59 && t > 0) ? t : null;
  }
  // vai para o múltiplo de 30 seguinte NA DIREÇÃO do passo (01:10 sobe para 01:30 e desce para 01:00); piso de 15 min (ou
  // o atual, se for menor); para em 23:30; no limite não anda
  function passoTempo(m, passos) {
    const PASSO = 30, TETO = 23 * 60 + 30;
    let novo = passos > 0 ? (Math.floor(m / PASSO) + 1) * PASSO : (Math.floor((m + PASSO - 1) / PASSO) - 1) * PASSO;
    novo = Math.max(Math.min(15, m) || 15, Math.min(TETO, novo));
    if ((passos > 0 && novo < m) || (passos < 0 && novo > m)) novo = m;
    return novo;
  }
  function andarTempo(passos) { tempoMin = passoTempo(tempoMin, passos); tempoEst.value = hhmm(tempoMin); }
  tempoEst.value = hhmm(tempoMin);
  tempoEst.addEventListener('input', () => { const m = lerTempo(tempoEst.value); if (m != null) tempoMin = m; });
  tempoEst.addEventListener('change', () => { tempoEst.value = hhmm(tempoMin); });   // o que não é tempo volta ao que era
  tempoEst.addEventListener('keydown', (e) => {
    const passos = {ArrowUp: 1, PageUp: 1, ArrowDown: -1, PageDown: -1}[e.key];
    if (passos) { e.preventDefault(); andarTempo(passos); }
  });
  tempoSetas.forEach((b) => b.addEventListener('click', () => andarTempo(Number(b.dataset.passo))));
  modal.addEventListener('click', (ev) => { if (ev.target.hasAttribute('data-fechar') && !bCancel.disabled) fecharModal(); });

  function novaOs() {                                         // MainWindow.nova_os: reset dos três passos
    marcados.clear();
    imgs.forEach((lista) => lista.forEach((im) => { if (im.url) URL.revokeObjectURL(im.url); })); imgs.clear();
    dtProg.value = agoraLocal(); progTocada = false; dtExec.value = amanhaLocal();
    tempoMin = TEMPO_PADRAO; tempoEst.value = hhmm(tempoMin);   // a OS seguinte volta ao tempo de sempre
    busca.value = ''; cbCli.value = ''; onCliente();
    desc.value = ''; obs.value = ''; previaDesc();
    etiqMarcadas.clear(); etiqBusca.value = ''; filtrarEtiq();
    cbCrit.value = CRIT_DEFAULT; if (cbC1.options.length) cbC1.selectedIndex = 0; if (cbC2.options.length) cbC2.selectedIndex = 0;
    if (cbTipoTarefa.options.length) cbTipoTarefa.selectedIndex = 0;
    subtarefasPadrao();
    ospaiSel = null; ospaiIn.value = ''; ospaiLista.hidden = true;   // a OS seguinte não herda a OS pai (como na Solicitação)
    pessoaSel = null; respBusca.value = ''; filtrarPessoas(); pintarEscolhido();
    irPara(0);
  }

  // ═══ Imagens de um ativo (PerfAnexoDialog) ═══
  const modalImg = $('modal_img'), imgGrid = $('img_grid'), imgFile = $('img_file'), imgErro = $('img_erro');
  let imgAtivo = null;
  function abrirImagens(a) {
    imgAtivo = a; imgErro.hidden = true;
    $('img_titulo').innerHTML = 'Anexar imagens à OS de <b>' + esc(a.label || a.code || 'ativo') + '</b>';
    renderImgs(); modalImg.hidden = false; document.body.classList.add('os-modal-aberto');
  }
  function fecharImagens() {
    modalImg.hidden = true; imgAtivo = null;
    if (modal.hidden) document.body.classList.remove('os-modal-aberto');
    refreshAtivos();                                          // atualiza o rótulo do botão (N imagem(ns))
  }
  function renderImgs() {
    const lista = imgs.get(imgAtivo.id) || [];
    $('img_vazio').hidden = !!lista.length;
    imgGrid.innerHTML = lista.map((im, k) => '<div class="trad-img-cell"><img src="' + im.url + '" alt="">' +
      '<input type="text" class="trad-img-nome" value="' + esc(im.nome) + '" data-k="' + k + '" title="Clique para editar o nome do arquivo">' +
      '<button type="button" class="os-btn secondary mini" data-rm="' + k + '">Remover</button></div>').join('');
  }
  function addImg(file, nome) {
    const lista = imgs.get(imgAtivo.id) || [];
    lista.push({file: file, nome: nome, url: URL.createObjectURL(file)}); imgs.set(imgAtivo.id, lista); renderImgs();
  }
  $('b_img_add').onclick = () => imgFile.click();
  imgFile.onchange = () => { [...imgFile.files].forEach((f) => addImg(f, f.name)); imgFile.value = ''; };
  async function colar(files) {
    let arquivos = files ? [...files].filter((f) => f.type.startsWith('image/')) : [];
    if (!arquivos.length && navigator.clipboard && navigator.clipboard.read) {
      try {
        for (const it of await navigator.clipboard.read()) {
          const t = it.types.find((x) => x.startsWith('image/'));
          if (t) arquivos.push(await it.getType(t));
        }
      } catch (e) { /* sem permissão de leitura: cai no aviso abaixo */ }
    }
    if (!arquivos.length) { imgErro.hidden = false; imgErro.textContent = 'Não há imagem na área de transferência (copie uma captura de tela primeiro).'; return; }
    imgErro.hidden = true;
    const n = (imgs.get(imgAtivo.id) || []).filter((x) => String(x.nome || '').startsWith('captura')).length;
    arquivos.forEach((b, i) => addImg(b, 'captura_' + (n + i + 1) + '.png'));
  }
  $('b_img_paste').onclick = () => colar(null);
  document.addEventListener('paste', (ev) => {
    if (modalImg.hidden || !imgAtivo) return;
    const files = ev.clipboardData && ev.clipboardData.files;
    if (files && files.length) { ev.preventDefault(); colar(files); }
  });
  imgGrid.addEventListener('click', (ev) => {
    const k = ev.target.dataset.rm; if (k === undefined) return;
    const lista = imgs.get(imgAtivo.id) || [], tirada = lista.splice(Number(k), 1)[0];
    if (tirada && tirada.url) URL.revokeObjectURL(tirada.url);
    renderImgs();
  });
  imgGrid.addEventListener('change', (ev) => {
    if (!ev.target.classList.contains('trad-img-nome')) return;
    const lista = imgs.get(imgAtivo.id) || [], k = Number(ev.target.dataset.k), novo = ev.target.value.trim();
    if (lista[k] && novo) lista[k].nome = novo;
  });
  modalImg.addEventListener('click', (ev) => { if (ev.target.hasAttribute('data-fechar-img')) fecharImagens(); });
  document.addEventListener('keydown', (ev) => {
    if (ev.key !== 'Escape') return;
    if (!modalImg.hidden) fecharImagens(); else if (!modal.hidden && !bCancel.disabled) fecharModal();
  });

  // ── a sugestão pelo endereço (25/10/2026): o "Criar OS" da OS do Quadro da equipe da Engenharia abre esta tela com o
  //    ativo dela marcado, a data do incidente dela (já no campo) e ela como OS pai no Passo 4 ──
  async function sugerir() {
    const s = $('sug') ? $('sug').dataset : {};
    // a OS do Quadro da equipe já vem escolhida como OS pai no Passo 1 (a pessoa troca ou apaga)
    if (s.sugOsPai && s.sugOsPaiFolio) { ospaiSel = {id: Number(s.sugOsPai), folio: s.sugOsPaiFolio}; ospaiIn.value = s.sugOsPaiFolio; }
    // o caso de ETM chega com o problema escrito (03/12/2026); só entra no campo vazio, a pessoa pode já ter digitado
    if (s.sugObservacao && !$('obs').value.trim()) $('obs').value = s.sugObservacao;
    if (!s.sugCliente || !s.sugUsina) return;
    cbCli.value = s.sugCliente;
    if (cbCli.value !== s.sugCliente) return;
    await onCliente();
    cbUsi.value = s.sugUsina;
    if (cbUsi.value !== s.sugUsina) return;
    await onUsina();
    const a = assets.find((x) => x.code === s.sugAtivo);
    if (!a) return;
    marcados.set(a.id, comUsina(a));
    // a busca mostra o ativo marcado na primeira página (o nome da tabela traz o código)
    if (String(a.label || '').toLowerCase().includes(String(a.code).toLowerCase())) busca.value = a.code;
    limite = PAGINA; refreshAtivos();
  }

  // arranque
  subtarefasPadrao();
  irPara(0, false);
  atualizaHint('Selecione cliente e usina para ver os ativos.');
  carregarEtiquetas();
  carregarTipos();
  carregarPessoas();                                          // o técnico é escolhido no Passo 2 (26/10/2026)
  sugerir();
})();
