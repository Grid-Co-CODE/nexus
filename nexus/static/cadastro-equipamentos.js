/* Base > Equipamentos das usinas: o editor (o painel vem do <script id="eq-dados"> da página).
   Morava dentro de nexus/templates/cadastro/equipamentos.html até 08/11/2026 (o mapa do desembaraço: 6 mil linhas de JS dentro do HTML).
   Roda no mesmo ponto da página, como antes. */
/* Base > Equipamentos das usinas. A lista filtra enquanto se digita. O editor da estrutura trabalha num rascunho: cada
   campo muda só o rascunho, e o Salvar manda tudo de uma vez (JSON) e recebe de volta o estado gravado, com os IDs novos.
   Sair da página, ou usar um botão do passo 1, com mudança não salva pede confirmação. */
(function () {
  /* a usina abre embaixo sem recarregar (30/11/2026, cadastro-equipamentos-abrir.js): o painel troca e este script roda de
     novo; os ouvintes do document e da window da rodada anterior se calam (`viva`), e o rascunho não salvo é desta */
  var VEZ = window.__eqVez = window.__eqVez || {}, minha = VEZ.editor = (VEZ.editor || 0) + 1;
  function viva() { return VEZ.editor === minha; }
  var toast = document.getElementById('eq-toast'), relogio = null;
  function avisar(texto, ok) {
    /* ok = 'alerta': o aviso fica até a pessoa fechar. O "Salvo" verde de 5 s passou batido na Petrolina 2 (23/11/2026):
       a chave seguia com a aba, a Sala não mudou e ninguém viu por quê. */
    var tom = ok === 'alerta' ? 'alerta' : (ok ? 'ok' : 'erro');
    toast.textContent = texto;
    if (tom === 'alerta') {
      var fecha = document.createElement('span');
      fecha.className = 'fr-toast-fecha';
      fecha.textContent = ' Clique para fechar.';
      toast.appendChild(fecha);
    }
    toast.className = 'fr-toast fr-toast--' + tom;
    toast.hidden = false;
    clearTimeout(relogio);
    if (tom !== 'alerta') relogio = setTimeout(function () { toast.hidden = true; }, ok ? 5000 : 10000);
  }
  toast.addEventListener('click', function () { if (viva() && toast.classList.contains('fr-toast--alerta')) toast.hidden = true; });
  function semAcento(s) { return String(s == null ? '' : s).normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/\s+/g, ' ').trim(); }

  /* a lista filtra na página, a busca junto com o cliente e a situação: cadastro-equipamentos-filtro.js (28/11/2026) */
  // só a LISTA rola até a usina aberta (13/11/2026): o scrollIntoView rolava a página também, e a usina do fim da lista
  // abria com o alto escondido (as abas Equipamentos e De-para e os números)
  var sel = document.querySelector('.eq-item--sel'), itens = document.getElementById('eq-itens');
  if (sel && itens) {
    var y = sel.getBoundingClientRect().top - itens.getBoundingClientRect().top + itens.scrollTop;
    itens.scrollTop = Math.max(0, y - itens.clientHeight / 3);
  }

  var raiz = document.getElementById('eq-editor');
  var dados = document.getElementById('eq-dados');
  var sujo = function () { return false; };
  window.__eqSujo = function () { return viva() && sujo(); };
  /* passo 1: confirmação quando há rascunho não salvo, ou quando o formulário pede (desligar chave com inversores) */
  document.querySelectorAll('form.eq-guarda').forEach(function (f) {
    f.addEventListener('submit', function (e) {
      if (sujo() && !window.confirm('A estrutura tem mudanças não salvas, que se perdem. Continuar mesmo assim?')) { e.preventDefault(); return; }
      var pergunta = f.getAttribute('data-confirmar');
      if (pergunta && !window.confirm(pergunta)) { e.preventDefault(); }
    });
  });
  // a fonte digitável de Fontes de dados (07/12/2026): o texto "fonte · chave" escolhido na lista vira a chave que o Ligar
  // manda; texto que não é da lista não grava (uma chave digitada errada viraria uma chave nova da usina)
  var fonteCampo = document.getElementById('eq-fonte'), fontesEl = document.getElementById('eq-fontes-livres');
  if (fonteCampo && fontesEl && !fonteCampo.hasAttribute('data-ligado')) {
    fonteCampo.setAttribute('data-ligado', '1');
    var fontes = JSON.parse(fontesEl.textContent || '[]'), mapa = {};
    fontes.forEach(function (f) { mapa[f.fonte + ' · ' + f.chave] = f.chave; });
    fontesEl.textContent = JSON.stringify(Object.keys(mapa));
    var formF = fonteCampo.form, oculto = formF.querySelector('input[name="chave_nova"]');
    formF.addEventListener('submit', function (e) {
      var ch = mapa[fonteCampo.value.trim()];
      if (!ch) { e.preventDefault(); e.stopImmediatePropagation(); avisar('Escolha a fonte na lista (digite para filtrar): nada foi gravado.', false); return; }
      oculto.value = ch;
    }, true);
  }
  // o Trocar do Fracttal (07/12/2026): o campo para ligar outro nome fica escondido até a pessoa pedir
  var frTrocar = document.querySelector('[data-fr-trocar]');
  if (frTrocar && !frTrocar.hasAttribute('data-ligado')) {
    frTrocar.setAttribute('data-ligado', '1');
    frTrocar.addEventListener('click', function () {
      var f = document.getElementById(frTrocar.getAttribute('aria-controls'));
      if (!f) return;
      var abre = f.hidden;
      f.hidden = !abre;
      frTrocar.setAttribute('aria-expanded', String(abre));
      if (abre) { var c = f.querySelector('input[type="text"]'); if (c) c.focus(); }
    });
  }
  // a chave digitável de Chaves do supervisório (08/12/2026, Levi: "falei que tudo o que tivesse lista fosse digitável"):
  // o texto escolhido na lista vira a chave no oculto; digitar a chave exata também vale; a nova só pela opção "Ligar a
  // chave nova" (um erro de digitação não vira chave da usina); a ligada a outra usina, recusa aqui (o <select> a desabilitava)
  var chaveCampo = document.getElementById('eq-chave'), chavesEl = document.getElementById('eq-chaves-aba');
  if (chaveCampo && chavesEl && !chaveCampo.hasAttribute('data-ligado')) {
    chaveCampo.setAttribute('data-ligado', '1');
    var semC = function (t) { return String(t || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/\s+/g, ' ').trim(); };
    var opsC = JSON.parse(chavesEl.textContent || '[]'), porRot = {}, porChave = {};
    opsC.forEach(function (o) { porRot[o.rotulo] = o; porChave[semC(o.chave)] = o; });
    chavesEl.textContent = JSON.stringify(opsC.map(function (o) { return o.rotulo; }));
    var formC = chaveCampo.form, ocultoC = formC.querySelector('input[name="chave"]');
    formC.addEventListener('submit', function (e) {
      var v = chaveCampo.value.replace(/\s+/g, ' ').trim(), o = porRot[v] || porChave[semC(v)] || null;
      var nova = !o && !!v && chaveCampo.getAttribute('data-novo-escolhido') === v;
      var msg = !v ? 'Digite a chave do supervisório.'
        : (o && o.dono) ? 'A chave “' + o.chave + '” já está ligada a ' + o.dono + ': desligue lá antes. Nada foi gravado.'
        : (!o && !nova) ? 'Escolha uma chave da lista, ou a opção “Ligar a chave nova” para uma que não está na aba. Nada foi gravado.' : '';
      if (msg) { e.preventDefault(); e.stopImmediatePropagation(); avisar(msg, false); return; }
      ocultoC.value = o ? o.chave : v;
    }, true);
  }
  // o que falta (08/12/2026): o item do alto abre a seção recolhida (as Chaves, o Conferir no Nexus) antes de rolar até ela
  document.addEventListener('click', function (e) {
    if (!viva()) return;
    var a = e.target.closest && e.target.closest('[data-eq-falta]');
    var alvo = a && document.getElementById(a.getAttribute('data-eq-falta'));
    for (var n = alvo; n; n = n.parentElement) { if (n.tagName === 'DETAILS') n.open = true; }
  });
  if (!raiz || !dados) return;

  var D = JSON.parse(dados.textContent);
  var podeGravar = raiz.getAttribute('data-pode-gravar') === '1';
  var st = null, base = '', seq = 0, cmpAberta = null, chavesAbertas = false, FORA = [];
  /* O Equipamento Supervisório pela fonte (17/11/2026). Levi, na Rio do Peixe I e II: "esse ligar aí só aparece que não
     está ligado no tempo real e não deixa a pessoa fazer uma ligação real"; "esse na fonte é a mesma coisa que
     equipamento supervisório. A diferença é que um é digitado, o outro não. O na fonte eu acho que seria a leitura da
     fonte em si". A coluna "Na fonte" (que só punha o nome escolhido no Equipamento Supervisório do Nexus, sem efeito no
     tempo real) virou o próprio Equipamento Supervisório: na chave com uma fonte que a plataforma liga inversor a
     inversor, ele é o inversor da fonte ligado a este, lido dos cartões (cadastro-depara.js manda no evento
     `eq-fontes`), e escolher grava a LIGAÇÃO no livro da plataforma com o Salvar (eq-ligacao.js, `gravarLigacoes`). Sem
     essa fonte (a Athon liga pelo nome; sem leitura), continua digitado. FONTES[id da chave] = as fontes dela
     (`EqLigacao.fontesPorChave`); LIGA[fonte|id da usina na fonte] = {nome do cadastro: id da fonte ou ""}, o rascunho
     das ligações. */
  var L = window.EqLigacao;
  var FONTES = null, NOMES = {}, LIGA = {}, COMO = {}, SUG = [], SUGERIDO = {}, SALVO = {};  // SALVO[id]: o nome no supervisório gravado   // SUG: os inversores com a ligação sugerida pelo número        // COMO[id da chave]: lido, sem_leitura, nome (liga pelo nome), erro

  function clonar(x) { return JSON.parse(JSON.stringify(x)); }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function fmt(v, casas) { return v == null || isNaN(v) ? '—' : Number(v).toLocaleString('pt-BR', {minimumFractionDigits: 0, maximumFractionDigits: casas == null ? 1 : casas}); }
  function paraCampo(v) { return v == null ? '' : String(v).replace('.', ','); }
  function lerNumero(s) {
    s = String(s == null ? '' : s).trim();
    if (!s) return null;
    if (s.indexOf(',') >= 0) s = s.replace(/\./g, '').replace(',', '.');
    var n = Number(s);
    return isFinite(n) && n >= 0 ? Math.round(n * 1000) / 1000 : NaN;
  }
  function carregar(ed) {
    D.selo = ed.selo;
    st = {chaves: clonar(ed.chaves), cabines: clonar(ed.cabines), inversores: clonar(ed.inversores)};
    base = JSON.stringify(st);
    SUG = [];
    SALVO = {};
    st.inversores.forEach(function (x) { if (x.id != null) SALVO[x.id] = x.equipamento_supervisorio || ''; });
    /* a Usina Supervisório que se preenche sozinha (17/11/2026, Levi: "a usina supervisório primeiro, que se é ligado à
       fonte lá em cima na base, esse usina supervisório já deve preencher automaticamente"). Na Rio do Peixe I e II os 20
       inversores nasceram antes de a chave ser ligada pelas Fontes de dados, e ficaram sem chave: era escolher a chave
       linha a linha. Com UMA chave na usina, o inversor sem chave entra nela no rascunho (o Salvar grava); com duas ou
       mais, a escolha é da pessoa (a Altair tem seis). */
    chaveSozinha();
    desenhar();
  }
  function chaveSozinha() {
    var sozinha = st.chaves.length === 1 ? st.chaves[0] : null, entraram = 0;
    if (sozinha) st.inversores.forEach(function (x) { if (x.chave == null) { x.chave = sozinha.supervisorio_id; entraram++; } });
    if (entraram) avisar(entraram + (entraram === 1 ? ' inversor sem chave entrou' : ' inversores sem chave entraram') + ' na “' +
                         sozinha.chave + '”, a única chave desta usina. Salve para gravar.', true);
  }
  function ligaPendente() {
    return Object.keys(LIGA).some(function (fk) { var f = fontePorChave(fk); return f && (Object.keys(L.decisoes(f, LIGA[fk])).length || L.desconsiderar(f, LIGA[fk]).length); });
  }
  sujo = function () { return st !== null && (JSON.stringify(st) !== base || ligaPendente()); };
  function cabPorK(k) { for (var i = 0; i < st.cabines.length; i++) if (st.cabines[i].k === k) return st.cabines[i]; return null; }
  function cabPorNome(n) { var t = semAcento(n); for (var i = 0; i < st.cabines.length; i++) if (semAcento(st.cabines[i].nome) === t) return st.cabines[i]; return null; }
  function invPorNome(n) { var t = semAcento(n); for (var i = 0; i < st.inversores.length; i++) if (semAcento(st.inversores[i].nome) === t) return st.inversores[i]; return null; }
  function chavePorId(id) { for (var i = 0; i < st.chaves.length; i++) if (st.chaves[i].supervisorio_id === id) return st.chaves[i]; return null; }
  function novaCab(nome, kwp) {
    var c = {id: null, k: 'n' + (++seq), nome: nome, potencia_kwp: kwp == null ? null : kwp, equipamento_id: null, codigo_fracttal: ''};
    st.cabines.push(c); return c;
  }
  function invsDaCab(k) { return st.inversores.filter(function (i) { return i.cabine === k; }); }

  /* potência: a do inversor, ou a da cabine dividida pelos inversores dela (calculado) */
  function kwpCalculado(i) {
    if (i.potencia_kwp != null) return null;
    var c = i.cabine ? cabPorK(i.cabine) : null;
    if (!c || c.potencia_kwp == null) return null;
    return c.potencia_kwp / invsDaCab(c.k).length;
  }
  function somas() {
    var cab = 0, temCab = false, inv = 0, calc = 0, strings = 0, semStr = 0, semChave = 0, semCab = 0;
    st.cabines.forEach(function (c) { if (c.potencia_kwp != null) { cab += c.potencia_kwp; temCab = true; } });
    st.inversores.forEach(function (i) {
      if (i.potencia_kwp != null) inv += i.potencia_kwp; else { var x = kwpCalculado(i); if (x != null) calc += x; }
      if (i.strings_esperadas_qtd != null) strings += i.strings_esperadas_qtd; else semStr++;
      if (!i.chave) semChave++;
      if (!i.cabine) semCab++;
    });
    return {cab: temCab ? cab : null, inv: st.inversores.length && (inv || calc) ? inv + calc : null, calc: calc,
            strings: strings, semStr: semStr, semChave: semChave, semCab: semCab};
  }
  function confere(v) {
    var u = D.kwp_usina;
    if (!u || v == null) return '';
    var d = Math.abs(v - u) / u;
    return d <= 0.005 ? 'fecha' : (d <= 0.05 ? 'perto' : 'nao_fecha');
  }
  var ROTULO = {fecha: 'fecha com o Registro mestre', perto: 'perto do Registro mestre (até 5%)', nao_fecha: 'não fecha com o Registro mestre'};
  function caixaPot(rotulo, v, detalhe, ehBase) {
    var c = ehBase ? '' : confere(v), dif = (!ehBase && D.kwp_usina && v != null) ? ((v - D.kwp_usina) / D.kwp_usina * 100) : null;
    return '<div><div class="r">' + esc(rotulo) + '</div><div class="v' + (c ? ' eq-v--' + c : '') + '">' + fmt(v) + ' <small>kWp</small></div>' +
      '<div class="d">' + (c ? esc(ROTULO[c]) + (dif != null ? ' (' + (dif > 0 ? '+' : '') + fmt(dif, 1) + '%)' : '') : esc(detalhe || '')) + '</div></div>';
  }
  function abaUfv() {
    var t = 0, tem = false;
    st.chaves.forEach(function (ch) { var g = (D.aba || {})[ch.chave]; if (g && g.ufv_kwp != null) { t += g.ufv_kwp; tem = true; } });
    return tem ? t : null;
  }
  function htmlPot() {
    var s = somas();
    return caixaPot('Registro mestre' + (D.kwp_de ? ' (' + D.kwp_de + ')' : ''), D.kwp_usina, D.kwp_usina ? 'potência ' + D.kwp_de + ' da ficha × 1.000' : 'sem potência na ficha', true) +
      caixaPot('Aba Equipamentos (UFV)', abaUfv(), 'só referência') +
      caixaPot('Soma das cabines', s.cab, st.cabines.length ? 'cabine sem kWp não soma' : 'nenhuma cabine') +
      caixaPot('Soma dos inversores', s.inv, s.calc ? 'com ' + fmt(s.calc) + ' kWp calculados' : (st.inversores.length ? 'inversor sem kWp não soma' : 'nenhum inversor'));
  }

  /* o desenho do editor inteiro (as mudanças de valor só redesenham o que depende delas: `derivados`) */
  function campo(tipo, idx, nome, valor, extra) {
    return '<input class="gc-campo" data-tipo="' + tipo + '" data-i="' + idx + '" data-campo="' + nome + '" value="' + esc(valor) + '"' + (extra || '') + (podeGravar ? '' : ' disabled') + '>';
  }
  function desenhar() {
    var s = somas(), h = '', ro = podeGravar ? '' : ' disabled';
    /* chaves */
    // a coluna "Vale na Sala" é só leitura desde 24/11/2026: quem passa a usina a valer pelo Nexus é a conferência do
    // servidor (a usina inteira, pela regra do de-para), no abrir da tela e a cada Salvar
    var noLugar = st.chaves.filter(function (ch) { return ch.substitui_aba; }).length;
    h += '<div class="eq-ed-sec"><button type="button" class="eq-ed-cab eq-ed-recolhe" data-acao="ver-chaves" aria-expanded="' + chavesAbertas + '"><h3>Usina Supervisório <span class="eq-n">' + st.chaves.length +
      (st.chaves.length ? ' · valem pelo Nexus: ' + noLugar : '') + '</span></h3><i class="ph ph-caret-' + (chavesAbertas ? 'up' : 'down') + '" aria-hidden="true"></i></button>';
    if (!st.chaves.length) h += '<p class="eq-vazio">Nenhuma chave ligada: ligue uma fonte ou uma chave acima antes de montar os inversores.</p>';
    else if (chavesAbertas) {
      h += '<div class="cad-rolagem"><table class="cad-tabela eq-tab eq-tab-chaves"><thead><tr><th>Usina Supervisório</th><th>Usina (exibição)</th>' +
        '<th title="A linha da usina (UFV) e as das cabines saem nesta chave">Chave da usina</th><th class="num">Inversores</th>' +
        '<th>Full O&amp;M</th><th>String Box</th><th title="Sim: a Sala de controle, o tempo real, o gêmeo e as Ligações leem esta chave do Nexus. Não: ainda da aba Equipamentos (o aviso do Salvar diz por quê)">Vale na Sala</th><th>Diferença com a aba</th></tr></thead><tbody>';
      st.chaves.forEach(function (ch, i) {
        var n = st.inversores.filter(function (x) { return x.chave === ch.supervisorio_id; }).length;
        var ab = (D.aba || {})[ch.chave], ph = (ab && ab.usina) || D.nome_registro || '';
        var cmp = (D.comparacao || {})[ch.supervisorio_id];
        // a chave que o último Salvar disse seguir com a aba (FORA), enquanto não for marcada
        var fora = !ch.substitui_aba && FORA.indexOf(ch.chave) >= 0;
        h += '<tr' + (fora ? ' class="eq-chave-fora" title="A Sala de controle segue lendo esta chave da aba Equipamentos: o aviso do Salvar diz o que falta para a usina valer pelo Nexus"' : '') +
          '><td><span class="gc-dado">' + esc(ch.chave) + '</span></td>' +
          '<td class="eq-w-exib">' + campo('chave', i, 'usina_exibicao', ch.usina_exibicao, ' maxlength="120" placeholder="' + esc(ph) + '" aria-label="Nome de exibição da chave ' + esc(ch.chave) + '"') + '</td>' +
          '<td class="eq-centro"><input type="radio" name="eq-principal" data-tipo="chave" data-i="' + i + '" data-campo="principal"' + (ch.principal ? ' checked' : '') + ro + ' aria-label="Chave da usina: ' + esc(ch.chave) + '"></td>' +
          '<td class="num">' + n + '</td>' +
          '<td><label class="eq-marca"><input type="checkbox" data-tipo="chave" data-i="' + i + '" data-campo="full_om"' + (ch.full_om ? ' checked' : '') + ro + '> Sim</label></td>' +
          '<td><label class="eq-marca"><input type="checkbox" data-tipo="chave" data-i="' + i + '" data-campo="string_box"' + (ch.string_box ? ' checked' : '') + ro + '> Sim</label></td>' +
          '<td>' + (ch.substitui_aba ? '<span class="gc-status gc-status--ok">Sim</span>' : '<span class="gc-status gc-status--neutro">Não</span>') + '</td>' +
          '<td>' + htmlCmp(ch, cmp) + '</td></tr>';
        if (cmpAberta === ch.supervisorio_id && cmp && cmp.dif && cmp.dif.length) {
          h += '<tr class="eq-cmp-linha"><td colspan="8"><ul class="eq-cmp-lista">' + cmp.dif.map(function (t) { return '<li>' + esc(t) + '</li>'; }).join('') + '</ul></td></tr>';
        }
      });
      h += '</tbody></table></div>';
    }
    h += '</div>';
    /* potência */
    h += '<div class="cad-numeros eq-pot" id="eq-pot">' + htmlPot() + '</div>';
    /* cabines */
    h += '<div class="eq-ed-sec"><div class="eq-ed-cab"><h3>Cabines (UG) <span class="eq-n">' + st.cabines.length + '</span></h3>' +
      '<button type="button" class="gc-btn gc-btn--ui gc-btn--contorno" data-acao="nova-cabine"' + ro + '><i class="ph ph-plus"></i> Adicionar cabine</button></div>';
    if (!st.cabines.length) h += '<p class="eq-vazio">Nenhuma cabine. Adicione, ou traga da aba.</p>';
    else {
      h += '<div class="cad-rolagem"><table class="cad-tabela eq-tab"><thead><tr><th>#</th><th>Equipamento</th><th class="num">Potência (kWp)</th><th class="num" title="Digite quantos: os inversores nascem com o nome da cabine (Inversor 1.1, 1.2…)">N de Inversores</th><th></th></tr></thead><tbody>';
      st.cabines.forEach(function (c, i) {
        h += '<tr><td class="id">' + (i + 1) + '</td><td>' + campo('cab', i, 'nome', c.nome, ' maxlength="120" aria-label="Nome da cabine ' + (i + 1) + '"') + '</td>' +
          '<td class="eq-w-num">' + campo('cab', i, 'potencia_kwp', paraCampo(c.potencia_kwp), ' inputmode="decimal" aria-label="kWp da cabine ' + esc(c.nome) + '"') + '</td>' +
          '<td class="eq-w-num"><input class="gc-campo" data-acao-n="' + i + '" data-cont="' + esc(c.k) + '" inputmode="numeric" value="' + invsDaCab(c.k).length + '" aria-label="Quantos inversores na cabine ' + esc(c.nome) + '"' + ro + '></td>' +
          '<td class="eq-acoes-linha"><button type="button" class="gc-btn gc-btn--ui gc-btn--fantasma" data-acao="tirar-cabine" data-i="' + i + '"' + ro + ' aria-label="Remover a cabine ' + esc(c.nome) + '"><i class="ph ph-trash"></i></button></td></tr>';
      });
      h += '</tbody></table></div>';
    }
    h += '</div>';
    /* inversores */
    h += '<div class="eq-ed-sec"><div class="eq-ed-cab"><h3>Inversores <span class="eq-n" id="eq-n-inv">' + st.inversores.length + ' · ' + fmt(s.strings, 0) + ' strings</span></h3>' +
      '<span class="mudo" id="eq-faltas">' + faltas(s) + '</span>' +
      '<button type="button" class="gc-btn gc-btn--ui gc-btn--contorno" data-acao="novo-inversor"' + ro + '><i class="ph ph-plus"></i> Adicionar inversor</button></div>';
    if (!st.inversores.length) h += '<p class="eq-vazio">Nenhum inversor. Gere os de uma cabine, adicione um a um, ou traga da aba.</p>';
    else {
      var opChaves = function (v) { return '<option value="">sem chave</option>' + st.chaves.map(function (ch) { return '<option value="' + ch.supervisorio_id + '"' + (ch.supervisorio_id === v ? ' selected' : '') + '>' + esc(ch.chave) + '</option>'; }).join(''); };
      var opCabs = function (v) { return '<option value="">sem cabine</option>' + st.cabines.map(function (c) { return '<option value="' + esc(c.k) + '"' + (c.k === v ? ' selected' : '') + '>' + esc(c.nome) + '</option>'; }).join(''); };
      h += '<div class="cad-rolagem"><table class="cad-tabela eq-tab eq-tab-inv"><thead><tr><th>#</th><th>Usina Supervisório</th><th>Equipamento</th>' +
        '<th title="O inversor da fonte ligado a este, com o farol: verde ligado, amarelo a conferir ou salvar. Escolher na lista liga; quando os números do nome casam (UG1 INVERSOR01 e Inversor 1.1), a ligação já vem sugerida. Nome repetido na fonte vem com o id de cada um">Na fonte</th>' +
        '<th title="O nome do inversor como o supervisório o escreve: vem do escolhido em Na fonte. Sem a lista da fonte (a Athon e a Axis ligam pelo nome), digite-o">Equipamento Supervisório</th>' +
        '<th>Equipamento Parente</th><th class="num">Potência (kWp)</th><th class="num">Strings Ativas</th><th></th></tr></thead><tbody>';
      st.inversores.forEach(function (x, i) {
        var calc = kwpCalculado(x);
        h += '<tr' + (!x.chave && st.chaves.length ? ' class="eq-linha-falta"' : '') + '><td class="id">' + (i + 1) + '</td>' +
          '<td class="eq-w-chave"><select class="gc-campo" data-tipo="inv" data-i="' + i + '" data-campo="chave" aria-label="Usina Supervisório de ' + esc(x.nome) + '"' + ro + '>' + opChaves(x.chave) + '</select></td>' +
          '<td class="eq-w-nome">' + campo('inv', i, 'nome', x.nome, ' maxlength="120" aria-label="Equipamento ' + (i + 1) + '"') + '</td>' +
          '<td class="eq-w-fonte">' + celFonte(x, i) + '</td>' +
          '<td class="eq-w-sup">' + celSup(x, i) + '</td>' +
          '<td class="eq-w-cab"><select class="gc-campo" data-tipo="inv" data-i="' + i + '" data-campo="cabine" aria-label="Equipamento Parente de ' + esc(x.nome) + '"' + ro + '>' + opCabs(x.cabine) + '</select></td>' +
          '<td class="eq-w-num">' + campo('inv', i, 'potencia_kwp', paraCampo(x.potencia_kwp), ' inputmode="decimal" placeholder="' + (calc != null ? '≈ ' + fmt(calc) + ' calc.' : '') + '" aria-label="kWp de ' + esc(x.nome) + '"') + '</td>' +
          '<td class="eq-w-str">' + campo('inv', i, 'strings_esperadas_qtd', x.strings_esperadas_qtd == null ? '' : x.strings_esperadas_qtd, ' inputmode="numeric" aria-label="Strings Ativas de ' + esc(x.nome) + '"') + '</td>' +
          '<td><button type="button" class="gc-btn gc-btn--ui gc-btn--fantasma" data-acao="tirar-inversor" data-i="' + i + '"' + ro + ' aria-label="Remover o inversor ' + esc(x.nome) + '"><i class="ph ph-trash"></i></button></td></tr>';
      });
      h += '</tbody></table></div>';
    }
    h += '</div>';
    /* a barra */
    var temAba = st.chaves.some(function (ch) { return (D.aba || {})[ch.chave]; });
    h += '<div class="eq-barra">' +
      '<button type="button" class="gc-btn gc-btn--ui gc-btn--contorno" data-acao="trazer"' + (temAba && podeGravar ? '' : ' disabled') + ' title="' + (temAba ? 'Preenche o rascunho com o que a aba tem para as chaves ligadas (só o que está vazio; nada é apagado)' : 'Nenhuma chave ligada está na aba') + '"><i class="ph ph-download-simple"></i> Trazer da aba</button>' +
      '<button type="button" class="gc-btn gc-btn--ui gc-btn--contorno" data-acao="distribuir"' + ro + ' title="Preenche o kWp vazio: a cabine pelo que falta da usina, o inversor pelo que falta da cabine"><i class="ph ph-arrows-split"></i> Distribuir potência</button>' +
      '<span class="eq-estado" id="eq-estado"></span>' +
      '<button type="button" class="gc-btn gc-btn--ui gc-btn--fantasma" data-acao="descartar"' + ro + '>Descartar mudanças</button>' +
      '<button type="button" class="gc-btn gc-btn--ui gc-btn--primario" data-acao="salvar"' + ro + '><i class="ph ph-floppy-disk"></i> Salvar</button></div>';
    raiz.innerHTML = h;
    estado();
    // os cartões das fontes mostram no "Ligar a…" o que o rascunho daqui já escolheu
    document.dispatchEvent(new CustomEvent('eq-rascunho'));
  }
  /* A comparação é do que está SALVO (o servidor monta a visão e compara com a aba): com mudança no rascunho, diz isso. */
  function htmlCmp(ch, cmp) {
    if (!cmp) return '<span class="mudo">—</span>';
    var nota = sujo() ? ' <span class="mudo eq-cmp-nota">(do que está salvo)</span>' : '';
    if (!cmp.na_aba) return '<span class="cad-chip cad-chip--alerta" title="' + esc(cmp.dif[0] || '') + '">fora da aba</span>' + nota;
    if (cmp.iguais) return '<span class="cad-chip cad-chip--operacao">igual à aba</span>' + nota;
    return '<button type="button" class="eq-cmp-botao" data-acao="ver-cmp" data-sid="' + ch.supervisorio_id + '" aria-expanded="' + (cmpAberta === ch.supervisorio_id) + '">' +
      '<span class="cad-chip cad-chip--alerta">' + cmp.n + ' diferença' + (cmp.n > 1 ? 's' : '') + '</span> ' + (cmpAberta === ch.supervisorio_id ? 'esconder' : 'ver') + '</button>' + nota;
  }
  function faltas(s) {
    var p = [];
    if (s.semChave && st.chaves.length) p.push(s.semChave + ' sem chave');
    if (s.semCab && st.cabines.length) p.push(s.semCab + ' sem cabine');
    if (s.semStr) p.push(s.semStr + ' sem strings');
    return p.length ? 'Falta: ' + p.join(' · ') : '';
  }
  function estado() {
    var e = document.getElementById('eq-estado');
    if (e) { var d = sujo(); e.textContent = d ? 'Mudanças não salvas' : 'Tudo salvo'; e.className = 'eq-estado' + (d ? ' eq-estado--sujo' : ''); }
  }
  function derivados() {
    var s = somas();
    var pot = document.getElementById('eq-pot'); if (pot) pot.innerHTML = htmlPot();
    st.cabines.forEach(function (c) {
      var td = raiz.querySelector('[data-cont="' + c.k + '"]'); if (td && td !== document.activeElement) td.value = invsDaCab(c.k).length;
      raiz.querySelectorAll('select[data-campo="cabine"] option[value="' + c.k + '"]').forEach(function (o) { o.textContent = c.nome; });
    });
    raiz.querySelectorAll('input[data-tipo="inv"][data-campo="potencia_kwp"]').forEach(function (inp) {
      var x = st.inversores[+inp.getAttribute('data-i')], calc = x ? kwpCalculado(x) : null;
      inp.placeholder = calc != null ? '≈ ' + fmt(calc) + ' calc.' : '';
    });
    var n = document.getElementById('eq-n-inv'); if (n) n.textContent = st.inversores.length + ' · ' + fmt(s.strings, 0) + ' strings';
    var f = document.getElementById('eq-faltas'); if (f) f.textContent = faltas(s);
    estado();
  }

  /* cada campo muda o rascunho */
  function mudar(t) {
    var tipo = t.getAttribute('data-tipo'), i = +t.getAttribute('data-i'), c = t.getAttribute('data-campo');
    var lista = tipo === 'cab' ? st.cabines : (tipo === 'inv' ? st.inversores : st.chaves), x = lista[i];
    if (!x) return false;
    t.removeAttribute('aria-invalid');
    if (c === 'potencia_kwp' || c === 'strings_esperadas_qtd') {
      var v = lerNumero(t.value);
      if (v !== null && (isNaN(v) || (c === 'strings_esperadas_qtd' && v !== Math.round(v)))) { t.setAttribute('aria-invalid', 'true'); return false; }
      x[c] = v;
    } else if (c === 'principal') {
      st.chaves.forEach(function (o) { o.principal = false; });
      x.principal = true;
    } else if (t.type === 'checkbox') {
      x[c] = t.checked;
    } else if (c === 'chave') {
      x.chave = t.value ? +t.value : null;
    } else if (c === 'cabine') {
      x.cabine = t.value || null;
      // o inversor novo, com o nome que o Nexus deu, troca de nome junto com a cabine (Inversor 2.3 na cabine 2)
      if (x.id == null && AUTO.test(x.nome)) { x.nome = ''; x.nome = nomeNaCabine(x.cabine ? cabPorK(x.cabine) : null); }
    } else {
      x[c] = t.value;
    }
    return true;
  }
  raiz.addEventListener('input', function (e) {
    var t = e.target;
    if (!t.hasAttribute('data-campo') || t.tagName === 'SELECT' || t.type === 'checkbox' || t.type === 'radio') return;
    if (mudar(t)) derivados(); else estado();
  });
  raiz.addEventListener('change', function (e) {
    var t = e.target;
    // o nome no supervisório mexido à mão deixa de ser "sugerido"; digitado, o Na fonte da linha diz se a fonte manda
    // esse nome (só a célula: redesenhar a tabela tiraria o foco de quem segue com o Tab)
    if (t.getAttribute('data-campo') === 'equipamento_supervisorio' && t.getAttribute('data-tipo') === 'inv') {
      var xi = st.inversores[+t.getAttribute('data-i')], si = SUG.indexOf(xi);
      if (si >= 0) SUG.splice(si, 1);
      if (t.tagName !== 'SELECT' && xi) {
        var cel = t.closest('tr') && t.closest('tr').querySelector('.eq-w-fonte');
        if (cel) cel.innerHTML = celFonte(xi, +t.getAttribute('data-i'));
        return;
      }
    }
    if (!t.hasAttribute('data-campo') || (t.tagName !== 'SELECT' && t.type !== 'checkbox' && t.type !== 'radio')) return;
    var r = mudar(t);
    // a escolha pelo nome da fonte redesenha: as outras linhas dizem "já no Inversor 1.2"
    if (t.getAttribute('data-campo') === 'chave' || t.getAttribute('data-campo') === 'cabine' || t.getAttribute('data-tipo') === 'chave' ||
        t.getAttribute('data-campo') === 'equipamento_supervisorio') desenhar(); else if (r) derivados();
  });
  // o inversor da fonte escolhido para este: só o rascunho das ligações (grava no Salvar, na plataforma)
  raiz.addEventListener('change', function (e) {
    var t = e.target;
    if (t.hasAttribute('data-liga')) {
      var fk = t.getAttribute('data-liga'), alvo = t.getAttribute('data-alvo'), f = fontePorChave(fk), v = t.value;
      if (!f) return;
      var r = LIGA[fk] = LIGA[fk] || {};
      // o mesmo inversor da fonte escolhido antes para outro, no rascunho, sai de lá (um da fonte é um do cadastro)
      if (v) Object.keys(r).forEach(function (k) { if (k !== alvo && r[k] === v) delete r[k]; });
      r[alvo] = v;
      // escolher o que já está ligado não muda nada; com DOIS ligados (o INVERSOR04 substituído e o novo, na Segredo 1.3,
      // 10/12/2026), escolher um deles é a escolha: o outro vai ao "Desconsiderar" no Salvar (EqLigacao.desconsiderar)
      var hoje = L.efetiva(f, {}).porAlvo[alvo] || [];
      if ((hoje.length === 1 && hoje[0] === v) || (!v && !hoje.length)) delete r[alvo];
      if (!Object.keys(L.decisoes(f, r)).length && !L.desconsiderar(f, r).length) delete LIGA[fk];
      desenhar();
    } else if (t.hasAttribute('data-acao-n')) {
      var n = lerNumero(t.value), i = +t.getAttribute('data-acao-n');
      if (n == null || isNaN(n) || n !== Math.round(n) || n > 300) { t.setAttribute('aria-invalid', 'true'); avisar('Diga quantos inversores (de 0 a 300).', false); return; }
      t.removeAttribute('aria-invalid');
      ajustarQtd(i, n);
    }
  });

  /* os inversores pela cabine (17/11/2026, Levi: "Quando eu adicionar inversor aparece sequencial: 1,2,3,4,5 porém o
     ideal é conforme eu for adicionando as cabines vai renomeando de acordo com a cabine: inversor 1.1, 1.2 etc. Ou ao
     invés de adicionar inversor de por inversor a pessoa pode digitar lá na tabela das cabines a quantidade de
     inversores, aí já gera automático e eu só preencho as strings"). O nome é "Inversor <nº da cabine>.<nº na cabine>";
     sem cabine, "Inversor <n>". */
  var AUTO = /^Inversor \d+(\.\d+)?$/;
  function nomeNaCabine(c) {
    var i = st.cabines.indexOf(c), k = 0, nome;
    if (i < 0) { k = st.inversores.length; do { nome = 'Inversor ' + (++k); } while (invPorNome(nome)); return nome; }
    do { nome = 'Inversor ' + (i + 1) + '.' + (++k); } while (invPorNome(nome));
    return nome;
  }
  function chavePadrao(c) {
    // a chave dos inversores que a cabine já tem; sem eles, a única chave ligada
    var dela = c ? invsDaCab(c.k).filter(function (x) { return x.chave; }) : [];
    if (dela.length) return dela[dela.length - 1].chave;
    return st.chaves.length === 1 ? st.chaves[0].supervisorio_id : null;
  }
  function novoInversor(c) {
    var x = {id: null, nome: nomeNaCabine(c), chave: chavePadrao(c), cabine: c ? c.k : null, equipamento_supervisorio: '',
             potencia_kwp: null, strings_esperadas_qtd: null, equipamento_id: null, codigo_fracttal: ''};
    st.inversores.push(x);
    return x;
  }
  // o "N de Inversores" da cabine: a mais, nascem com o nome da cabine; a menos, saem os novos e vazios do fim (o que
  // já foi salvo, ou tem dado, não sai daqui: tira-se na tabela dos inversores)
  function ajustarQtd(i, alvo) {
    var c = st.cabines[i], dela = invsDaCab(c.k);
    if (alvo > dela.length) {
      for (var n = dela.length; n < alvo; n++) novoInversor(c);
      desenhar();
      avisar((alvo - dela.length) + ' inversor(es) na cabine ' + c.nome + '. Preencha as strings e salve.', true);
      return;
    }
    var tirar = dela.length - alvo, tirados = 0;
    for (var j = dela.length - 1; j >= 0 && tirados < tirar; j--) {
      var x = dela[j];
      if (x.id == null && !x.equipamento_supervisorio && x.potencia_kwp == null && x.strings_esperadas_qtd == null) {
        st.inversores.splice(st.inversores.indexOf(x), 1); tirados++;
      }
    }
    desenhar();
    if (tirados < tirar) avisar('Saíram ' + tirados + ' de ' + tirar + ': os outros já estão salvos ou têm dado. Tire-os na tabela dos inversores.', false);
  }

  /* a coluna Equipamento Supervisório */
  function fontePorChave(fk) {
    var achada = null;
    Object.keys(FONTES || {}).forEach(function (sid) { (FONTES[sid] || []).forEach(function (f) { if (f.chave === fk) achada = f; }); });
    return achada;
  }
  /* Equipamento Supervisório e Na fonte (10/12/2026). Levi, na União: "tem que ligar duas coisas duas vezes [...] Adiciona
     mais uma coluna de na fonte [...] se fizer sentido, já linka automático. Se não fizer, a pessoa vai lá e faz. E aí
     inclui isso na parte da tabela de inversores". E depois: "a ordem fica equipamento, na fonte e equipamento
     supervisório [...] É melhor deixar travado [...] no caso de duplicado, a separação por ID para a pessoa escolher pelo
     ID na fonte". O Na fonte é o inversor da fonte ligado a este, com o farol na mesma linha (o nome repetido vem com o
     id); o Equipamento Supervisório é o nome como o supervisório o escreve, travado quando a chave tem a lista da fonte.
     Escolher o da fonte preenche o nome quando a ligação é pelo nome (a usina que a plataforma ainda não conhece); com a
     usina conhecida, é a ligação dela (grava no Salvar). */
  function celSup(x, i) {
    // travado quando a chave tem a lista da fonte (Levi, 10/12/2026: "É melhor deixar travado [...] e aí só detecta
    // automaticamente"): vem do escolhido no Na fonte. Sem a lista (a Athon e a Axis ligam pelo nome; a fonte sem
    // leitura; a chave sem fonte) ele é a própria ligação, e se digita
    var lista = x.chave != null && ((FONTES && (FONTES[x.chave] || []).length) || (NOMES[x.chave] || []).length);
    if (lista) {
      return '<span class="eq-sup-lido gc-dado" title="Vem do inversor escolhido em Na fonte">' +
        (x.equipamento_supervisorio ? esc(x.equipamento_supervisorio) : '<span class="mudo">—</span>') + '</span>';
    }
    var dica = x.chave != null && COMO[x.chave] === 'nome' ? ' title="Nesta fonte o inversor liga pelo nome que ela manda: escreva-o como ela escreve"' : '';
    return campo('inv', i, 'equipamento_supervisorio', x.equipamento_supervisorio, ' maxlength="120" placeholder="ex.: INVERSOR01" aria-label="Equipamento Supervisório de ' + esc(x.nome) + '"' + dica);
  }
  // os nomes que uma fonte lida manda (para a escolha pelo nome), sem repetir, na ordem natural
  function nomesDe(f) {
    var vistos = {}, nomes = [];
    f.linhas.forEach(function (l) { var n = String(l.rotulo || '').trim(); if (n && n !== l.id && !vistos[L.norm(n)]) { vistos[L.norm(n)] = true; nomes.push(n); } });
    nomes.sort(function (a, b) { return a.localeCompare(b, 'pt-BR', {numeric: true}); });
    return {fonte_nome: f.fonte_nome, nomes: nomes};
  }
  function celFonte(x, i) {
    if (x.chave == null) return '<span class="mudo">sem chave</span>';
    var fs = FONTES ? (FONTES[x.chave] || []) : [];
    if (fs.length) {
      return fs.map(function (f) {
        // o inversor que a plataforma ainda não tem no cadastro dela (novo, ou de nome trocado): liga pelo nome
        return L.alvoDo(x, f) ? selLiga(x, f, fs.length > 1) : selPeloNome(x, i, nomesDe(f), fs.length > 1);
      }).join('');
    }
    var pn = NOMES[x.chave] || [];
    if (pn.length) return selPeloNome(x, i, pn[0]);
    var como = COMO[x.chave];
    if (como === 'nome') return '<span class="mudo" title="Esta fonte (a Athon, a Axis) liga pelo nome que manda: o Equipamento Supervisório é a ligação">pelo nome</span>';
    if (como === 'sem_leitura') return '<span class="mudo" title="A plataforma não tem agora a lista de inversores desta fonte (a leitura do ciclo dela)">sem a lista da fonte</span>';
    if (como === 'erro') return '<span class="mudo">sem leitura da fonte</span>';
    return FONTES === null ? '<span class="mudo">lendo…</span>' : '<span class="mudo">—</span>';
  }
  // a fonte manda o nome e a plataforma ainda não conhece a usina (10/12/2026, a União 1 e 2): escolhe-se o nome que a
  // fonte manda, e ele vai ao Equipamento Supervisório do Nexus (o Salvar grava; a plataforma liga pelo nome)
  function selPeloNome(x, i, pn, comNome) {
    var outros = st.inversores.filter(function (o) { return o !== x && o.chave === x.chave; });
    var ops = L.opcoesPeloNome(pn.nomes, x.equipamento_supervisorio, outros);
    var op = '<option value=""' + (x.equipamento_supervisorio ? '' : ' selected') + '>escolha o da fonte</option>' + ops.map(function (o) {
      return '<option value="' + esc(o.nome) + '"' + (o.sel ? ' selected' : '') + '>' + esc(o.nome) +
        (o.fora ? ' · não chega desta fonte' : (o.de ? ' · já no ' + o.de : '')) + '</option>';
    }).join('');
    var sug = SUG.indexOf(x) >= 0, novo = !!x.equipamento_supervisorio && (x.id == null || L.norm(SALVO[x.id]) !== L.norm(x.equipamento_supervisorio));
    var fora = ops.some(function (o) { return o.fora; }), dica = sug ? 'Sugerido pelos números do nome (' + x.equipamento_supervisorio + ' ↔ ' + x.nome + '): confira e salve' :
      novo && !fora ? 'Escolhido agora: grava com o Salvar' : fora ?
      'O nome gravado não chega de ' + pn.fonte_nome + ': escolha o inversor que ela manda' :
      (x.equipamento_supervisorio ? 'Nome que ' + pn.fonte_nome + ' manda: a plataforma liga por ele quando a usina valer pelo Nexus' :
        'Escolha o inversor que ' + pn.fonte_nome + ' manda para este');
    var tom = sug || novo || fora || !x.equipamento_supervisorio ? 'alerta' : 'ok';
    return '<span class="eq-liga">' + (comNome ? '<small class="mudo eq-liga-fonte">' + esc(pn.fonte_nome) + '</small>' : '') +
      '<i class="eqx-luz eqx-luz--' + tom + '" role="img" aria-label="' + esc(dica) +
      '" title="' + esc(dica) + '"></i><select class="gc-campo" data-tipo="inv" data-i="' + i + '" data-campo="equipamento_supervisorio" aria-label="O inversor de ' +
      esc(pn.fonte_nome) + ' ligado a ' + esc(x.nome) + ' (pelo nome)"' + (podeGravar ? '' : ' disabled') + '>' + op + '</select></span>';
  }
  function selLiga(x, f, comNome) {
    var a = L.alvoDo(x, f), pre = comNome ? '<small class="mudo eq-liga-fonte">' + esc(f.fonte_nome) + '</small>' : '';
    var ef = L.efetiva(f, LIGA[f.chave]), meus = ef.porAlvo[a.nome] || [];
    var mudou = !!(LIGA[f.chave] && Object.prototype.hasOwnProperty.call(LIGA[f.chave], a.nome));
    // dois da fonte ligados a este (o substituído e o novo): nenhum vem marcado, para que escolher QUALQUER um seja a escolha
    var dois = meus.length > 1 && !mudou, sel = dois ? '' : (meus[0] || '');
    var exib = function (nome) { var b = f.alvos.filter(function (y) { return y.nome === nome; })[0]; return (b && (b.exibicao || b.nome)) || nome; };
    // os dois de mesmo nome (o substituído e o novo) no topo da lista, cada um com o id: a escolha é por ele (Levi,
    // 10/12/2026: "no caso de duplicado, [...] a separação por ID para a pessoa escolher pelo ID na fonte")
    var linhas = dois ? f.linhas.filter(function (l) { return meus.indexOf(l.id) >= 0; }).concat(f.linhas.filter(function (l) { return meus.indexOf(l.id) < 0; })) : f.linhas;
    var op = '<option value="">' + (dois ? 'escolha um dos ' + meus.length + ' pelo id' : meus.length ? 'sem ligação' : 'ligar a…') + '</option>' + linhas.map(function (l) {
      var outro = ef.porId[l.id] && ef.porId[l.id] !== a.nome ? ef.porId[l.id] : null;
      // 07/12/2026, Levi: "Inversor 08. Hoje no 1.8. Não leu hoje. Como assim não leu hoje?". "hoje no 1.8" era "está
      // ligado ao 1.8"; "não leu hoje" era "a fonte não mandou dado deste inversor hoje", e aparecia em TODOS quando a
      // plataforma nem tinha a leitura de hoje (o Nexus não abre a API PV: `fonte_hoje_erro`). Agora diz o que é, e só
      // com a leitura de hoje na mão
      var rot = (l.rotulo && l.rotulo !== l.id ? l.rotulo : 'id ' + l.id + ' (sem nome na fonte)') + (l.repetido ? ' · id ' + l.id : '') + (outro ? ' · ligado ao ' + exib(outro) : '') +
                (l.hoje || !f.leuHoje ? '' : ' · não mandou dado hoje') + (l.substituido ? ' · substituído na fonte' : '');
      return '<option value="' + esc(l.id) + '"' + (l.id === sel ? ' selected' : '') + '>' + esc(rot) + '</option>';
    }).join('');
    var tom = mudou || dois ? 'alerta' : (meus.length ? 'ok' : ''), dica = dois ? 'A fonte manda ' + meus.length + ' inversores com este nome: escolha o deste pelo id (o outro sai do tempo real no Salvar)' :
      mudou ? (SUG.indexOf(x) >= 0 ? 'Sugerido pelos números do nome: confira e salve' : 'Escolhido agora: grava com o Salvar') :
      (meus.length ? 'Ligado na plataforma (' + f.fonte_nome + ')' : 'Sem ligação: o tempo real não sabe as esperadas deste inversor');
    var linhaSel = f.linhas.filter(function (l) { return l.id === sel; })[0];
    if (!mudou && linhaSel && !linhaSel.hoje && f.leuHoje) dica += ': o inversor da fonte não mandou dado hoje';
    return '<span class="eq-liga">' + pre + '<i class="eqx-luz' + (tom ? ' eqx-luz--' + tom : '') + '" role="img" aria-label="' + esc(dica) + '" title="' + esc(dica) + '"></i>' +
      '<select class="gc-campo eq-liga-esc" data-liga="' + esc(f.chave) + '" data-alvo="' + esc(a.nome) + '" aria-label="O inversor de ' + esc(f.fonte_nome) + ' ligado a ' + esc(x.nome) + '"' + (podeGravar ? '' : ' disabled') + '>' + op + '</select>' +
      (meus.length > 1 ? '<span class="gc-status gc-status--alerta" title="A fonte manda ' + meus.length + ' inversores ligados a este: escolha um">' + meus.length + ' da fonte</span>' : '') + '</span>';
  }
  document.addEventListener('eq-fontes', function (e) {
    if (!viva()) return;
    COMO = {};
    (e.detail || []).forEach(function (c) {
      // a plataforma sem a lista da fonte (a leitura do ciclo dela) não diz "sem par": diz que não leu
      if (c.supervisorio_id != null) {
        var k = c.erro ? 'erro' : (!c.edita_inversor ? 'nome' : ((c.sem_leitura || !(c.linhas || []).length) ? 'sem_leitura' : 'lido'));
        if (COMO[c.supervisorio_id] !== 'lido') COMO[c.supervisorio_id] = k;
      }
    });
    FONTES = L.fontesPorChave(e.detail || []);
    NOMES = L.nomesDaFonte(e.detail || []);
    // o rascunho das ligações de uma fonte que sumiu da leitura não vale mais
    Object.keys(LIGA).forEach(function (fk) { if (!fontePorChave(fk)) delete LIGA[fk]; });
    if (st) { sugerir(); desenhar(); }
  });

  /* a ligação que "faz sentido" (10/12/2026, Levi: "se fizer sentido, já linka automático. Se não fizer, a pessoa vai lá
     e faz"): em cada chave, os inversores sem ligação e os da fonte sem ligação casam pelos números do nome
     (EqLigacao.sugerirPeloNumero: "UG1 INVERSOR01" e "Inversor 1.1"). O par entra no rascunho, com o farol amarelo de
     "sugerido": nada grava sem o Salvar. Uma vez por fonte nesta página (Descartar não traz de volta). */
  function sugerir() {
    if (!st || !podeGravar) return;
    var n = 0;
    st.chaves.forEach(function (ch) {
      var sid = ch.supervisorio_id, meus = st.inversores.filter(function (x) { return x.chave === sid; });
      var fs = FONTES ? (FONTES[sid] || []) : [], pn = NOMES[sid] || [];
      var lista = fs.map(function (f) { return {f: f, nomes: nomesDe(f).nomes}; })
        .concat(pn.length ? [{f: null, nomes: pn[0].nomes, fonte_nome: pn[0].fonte_nome}] : []);
      lista.forEach(function (it) {
        var chaveSug = sid + '|' + (it.f ? it.f.chave : 'nome');
        if (SUGERIDO[chaveSug]) return;
        SUGERIDO[chaveSug] = true;
        var f = it.f, ef = f ? L.efetiva(f, LIGA[f.chave]) : null;
        // os do Nexus sem ligação: com o alvo, sem nenhum da fonte nele; sem o alvo, com um nome que a fonte não manda
        var semLiga = meus.filter(function (x) {
          var a = f ? L.alvoDo(x, f) : null;
          if (a) return !(ef.porAlvo[a.nome] || []).length;
          return !it.nomes.some(function (nm) { return L.norm(nm) === L.norm(x.equipamento_supervisorio); });
        });
        // os da fonte sem ligação: pela ligação da plataforma, ou pelo nome que nenhum do Nexus tem
        var livres = f ? f.linhas.filter(function (l) { return !ef.porId[l.id]; }).map(function (l) { return {id: l.id, nome: l.rotulo}; })
          : it.nomes.filter(function (nm) { return !meus.some(function (x) { return L.norm(x.equipamento_supervisorio) === L.norm(nm); }); })
              .map(function (nm) { return {id: nm, nome: nm}; });
        var pares = L.sugerirPeloNumero(semLiga.map(function (x, k) { return {k: String(k), nomes: [x.nome, x.equipamento_supervisorio]}; }), livres);
        pares.forEach(function (p) {
          var x = semLiga[+p.k], a = f ? L.alvoDo(x, f) : null;
          if (a) {
            (LIGA[f.chave] = LIGA[f.chave] || {})[a.nome] = p.id;
          } else {
            x.equipamento_supervisorio = livres.filter(function (l) { return l.id === p.id; })[0].nome;
          }
          if (SUG.indexOf(x) < 0) SUG.push(x);
          n++;
        });
      });
    });
    if (n) avisar(n + (n === 1 ? ' inversor ligado' : ' inversores ligados') + ' pelos números do nome (ex.: UG1 INVERSOR01 com o Inversor 1.1): o farol amarelo na coluna Na fonte. Confira e salve.', 'alerta');
  }

  /* o cartão de cada fonte (cadastro-depara.js) diz, na linha sem par, o inversor que esta tabela já escolheu para ela
     ("→ Inversor 1.1 · falta Salvar"). Desde 10/12/2026 o cartão não liga nada: liga-se aqui, na coluna Na fonte (Levi:
     "inclui isso na parte da tabela de inversores [...] do jeito que tá, ficou meio redundante"). */
  window.__eqTabela = {
    viva: viva,
    quem: function (sid, nome, fk, id) {
      if (!st) return null;
      var r = fk && LIGA[fk], f = r ? fontePorChave(fk) : null, x = null;
      if (f) Object.keys(r).forEach(function (k) {
        if (r[k] === id) x = st.inversores.filter(function (o) { var a = L.alvoDo(o, f); return a && a.nome === k; })[0] || x;
      });
      if (x) return {nome: x.nome, salvo: false};
      x = st.inversores.filter(function (o) { return o.chave === sid && L.norm(o.equipamento_supervisorio) === L.norm(nome); })[0];
      if (!x) return null;
      var antes = x.id == null ? null : JSON.parse(base).inversores.filter(function (o) { return o.id === x.id; })[0];
      return {nome: x.nome, salvo: !!(antes && antes.chave === sid && L.norm(antes.equipamento_supervisorio) === L.norm(nome))};
    }
  };

  /* a ligação gravada na plataforma: o passe da porta única abre a sessão dela neste navegador (como a janela "Ligar
     a…"), e cada fonte vai num POST ao `/api/admin/de-para/decidir`, o mesmo do editor De-para de lá */
  function pedidosLiga() {
    return Object.keys(LIGA).map(function (fk) {
      var f = fontePorChave(fk), inv = f ? L.decisoes(f, LIGA[fk]) : {}, fora = f ? L.desconsiderar(f, LIGA[fk]) : [];
      if (!f || (!Object.keys(inv).length && !fora.length)) return null;
      var rot = {};
      f.linhas.forEach(function (l) { rot[l.id] = l.rotulo; });
      return {fonte: f.fonte, id: String(f.plant_id), inversores: inv,
              // o "Desconsiderar" da plataforma, um por id (o nome e a usina vão para quem ler o estado de lá)
              desconsiderar: fora.map(function (id) { return {fonte: f.fonte, plant_id: String(f.plant_id), inv_id: id,
                                                             nome_api: rot[id] || '', usina: f.usina, desconsiderar: true}; })};
    }).filter(Boolean);
  }
  function json(r) { return r.json().catch(function () { return {ok: false, motivo: 'resposta inesperada (' + r.status + ')'}; }); }
  // abre a sessão da plataforma neste navegador pelo passe e devolve os endereços de gravação dela
  function sessaoPlataforma() {
    return fetch(D.passe_url, {method: 'POST', credentials: 'same-origin', headers: {'Accept': 'application/json'}})
      .then(json)
      .then(function (p) {
        if (!p.ok) throw new Error(p.motivo || 'sem o passe da plataforma');
        var corpo = new URLSearchParams();
        corpo.set('passe', p.passe);
        return fetch(p.entrar, {method: 'POST', credentials: 'same-origin', body: corpo, redirect: 'manual'}).then(function (r) {
          if (r.type !== 'opaqueredirect' && !(r.status >= 200 && r.status < 400)) throw new Error('a plataforma recusou o passe (' + r.status + ')');
          return p;
        });
      });
  }
  function postar(url, corpo) {
    return fetch(url, {method: 'POST', credentials: 'same-origin', body: JSON.stringify(corpo),
                       headers: {'Content-Type': 'application/json', 'Accept': 'application/json'}})
      .then(function (r) { return json(r).then(function (j) { return {r: r, j: j}; }); });
  }
  // {ligadas, desconsiderados}: as ligações ao `/api/admin/de-para/decidir` e, depois, o "Desconsiderar" de cada id que
  // perdeu a ligação pelo nome para outro (10/12/2026)
  function gravarLigacoes(pedidos) {
    var feitas = 0, fora = 0;
    function jaFeito() {
      var p = [];
      if (feitas) p.push(feitas + ' ligação(ões)');
      if (fora) p.push(fora + ' desconsiderado(s)');
      return p.length ? ' (' + p.join(' e ') + ' de antes já gravado(s))' : '';
    }
    return sessaoPlataforma()
      .then(function (p) {
        var precisaDesc = pedidos.some(function (ped) { return (ped.desconsiderar || []).length; });
        if (precisaDesc && !p.desconsiderar) throw new Error('este Nexus não sabe o endereço do Desconsiderar da plataforma');
        return pedidos.reduce(function (cadeia, ped) {
          return cadeia.then(function () {
            if (!Object.keys(ped.inversores).length) return null;
            return postar(p.decidir, {fonte: ped.fonte, id: ped.id, inversores: ped.inversores}).then(function (x) {
              if (!x.r.ok || !x.j.ok) throw new Error((x.j.error || x.j.motivo || 'a plataforma respondeu ' + x.r.status) + jaFeito());
              feitas += x.j.gravadas || Object.keys(ped.inversores).length;
            });
          }).then(function () {
            return (ped.desconsiderar || []).reduce(function (c2, d) {
              return c2.then(function () {
                return postar(p.desconsiderar, d).then(function (x) {
                  if (!x.r.ok || !x.j.ok) throw new Error('o Desconsiderar do id ' + d.inv_id + ' não foi gravado: ' +
                                                          (x.j.error || x.j.motivo || 'a plataforma respondeu ' + x.r.status) + jaFeito());
                  fora += 1;
                });
              });
            }, Promise.resolve());
          });
        }, Promise.resolve());
      })
      .then(function () { return {ligadas: feitas, desconsiderados: fora}; });
  }
  /* o "Desconsiderar" e o "Desfazer" do cartão do De-para (cadastro-depara.js manda o evento): grava na hora, pela
     mesma sessão do passe, e os cartões e a coluna se releem. Detalhe: {fonte, plant_id, inv_id, nome_api, usina,
     desconsiderar, botao?} */
  document.addEventListener('eq-desconsiderar', function (e) {
    if (!viva()) return;
    var d = e.detail || {}, b = d.botao;
    if (!podeGravar) { avisar('Este Nexus não grava agora: nada foi desconsiderado.', false); return; }
    if (b) b.disabled = true;
    var corpo = {fonte: d.fonte, plant_id: String(d.plant_id), inv_id: String(d.inv_id), nome_api: d.nome_api || '',
                 usina: d.usina || '', desconsiderar: !!d.desconsiderar};
    sessaoPlataforma()
      .then(function (p) {
        if (!p.desconsiderar) throw new Error('este Nexus não sabe o endereço do Desconsiderar da plataforma');
        return postar(p.desconsiderar, corpo);
      })
      .then(function (x) {
        if (!x.r.ok || !x.j.ok) throw new Error(x.j.error || x.j.motivo || 'a plataforma respondeu ' + x.r.status);
        avisar(corpo.desconsiderar
          ? (corpo.nome_api || 'id ' + corpo.inv_id) + ' desconsiderado: o tempo real deixa a leitura dele de fora a partir da próxima leitura da fonte.'
          : (corpo.nome_api || 'id ' + corpo.inv_id) + ' voltou a contar nesta usina.', true);
        document.dispatchEvent(new CustomEvent('eq-fontes-reler'));
      })
      .catch(function (ex) {
        if (b) b.disabled = false;
        avisar('Não gravou na plataforma: ' + (ex && ex.message ? ex.message : 'sem conexão') + '.', false);
      });
  });

  /* os botões */
  function trazer() {
    var aba = D.aba || {}, cabNovas = 0, invNovos = 0, preench = 0, renomeados = 0;
    /* a chave da usina é a que tem a linha UFV na aba, se for uma só entre as ligadas */
    var comUfv = st.chaves.filter(function (ch) { var g = aba[ch.chave]; return g && g.ufv_kwp != null; });
    var principalAntes = st.chaves.filter(function (ch) { return ch.principal; })[0];
    if (comUfv.length === 1 && comUfv[0] !== principalAntes) {
      st.chaves.forEach(function (ch) { ch.principal = false; });
      comUfv[0].principal = true; preench++;
    }
    st.chaves.forEach(function (ch) {
      var g = aba[ch.chave]; if (!g) return;
      if (!ch.usina_exibicao && g.usina) { ch.usina_exibicao = g.usina; preench++; }
      if (g.full_om && !ch.full_om) { ch.full_om = true; preench++; }
      if (g.string_box && !ch.string_box) { ch.string_box = true; preench++; }
      g.cabines.forEach(function (a) {
        var c = cabPorNome(a.nome);
        if (!c) { novaCab(a.nome, a.kwp); cabNovas++; }
        else if (c.potencia_kwp == null && a.kwp != null) { c.potencia_kwp = a.kwp; preench++; }
      });
      g.inversores.forEach(function (a) {
        var x = null;
        st.inversores.forEach(function (i) {
          if (x || i.chave !== ch.supervisorio_id) return;
          if ((a.equipamento_supervisorio && semAcento(i.equipamento_supervisorio) === semAcento(a.equipamento_supervisorio)) || semAcento(i.nome) === semAcento(a.nome)) x = i;
        });
        var cab = null;
        if (a.cabine) { cab = cabPorNome(a.cabine); if (!cab) { cab = novaCab(a.cabine, null); cabNovas++; } }
        if (x) {
          if (!x.equipamento_supervisorio && a.equipamento_supervisorio) { x.equipamento_supervisorio = a.equipamento_supervisorio; preench++; }
          if (!x.cabine && cab) { x.cabine = cab.k; preench++; }
          if (x.potencia_kwp == null && a.kwp != null) { x.potencia_kwp = a.kwp; preench++; }
          if (x.strings_esperadas_qtd == null && a.strings != null) { x.strings_esperadas_qtd = a.strings; preench++; }
          return;
        }
        var nome = a.nome;
        if (invPorNome(nome)) { nome = a.nome + ' · ' + ch.chave; renomeados++; }
        st.inversores.push({id: null, nome: nome, chave: ch.supervisorio_id, cabine: cab ? cab.k : null,
                            equipamento_supervisorio: a.equipamento_supervisorio || '', potencia_kwp: a.kwp,
                            strings_esperadas_qtd: a.strings, equipamento_id: null, codigo_fracttal: ''});
        invNovos++;
      });
    });
    desenhar();
    var p = [];
    if (cabNovas) p.push(cabNovas + ' cabine' + (cabNovas > 1 ? 's' : '') + ' nova' + (cabNovas > 1 ? 's' : ''));
    if (invNovos) p.push(invNovos + ' inversor' + (invNovos > 1 ? 'es' : '') + ' novo' + (invNovos > 1 ? 's' : ''));
    if (preench) p.push(preench + ' campo' + (preench > 1 ? 's' : '') + ' vazio' + (preench > 1 ? 's' : '') + ' preenchido' + (preench > 1 ? 's' : ''));
    if (renomeados) p.push(renomeados + ' com o nome repetido ganharam a chave no nome');
    avisar(p.length ? 'Da aba: ' + p.join(', ') + '. Confira e salve.' : 'A aba não tem nada que falte aqui.', true);
  }
  function distribuir() {
    var nc = 0, ni = 0;
    if (D.kwp_usina) {
      var vazias = st.cabines.filter(function (c) { return c.potencia_kwp == null; });
      var resto = D.kwp_usina - st.cabines.reduce(function (t, c) { return t + (c.potencia_kwp || 0); }, 0);
      if (vazias.length && resto > 0) vazias.forEach(function (c) { c.potencia_kwp = Math.round(resto / vazias.length * 1000) / 1000; nc++; });
    }
    st.cabines.forEach(function (c) {
      if (c.potencia_kwp == null) return;
      var dela = invsDaCab(c.k), vaz = dela.filter(function (i) { return i.potencia_kwp == null; });
      var resto = c.potencia_kwp - dela.reduce(function (t, i) { return t + (i.potencia_kwp || 0); }, 0);
      if (vaz.length && resto > 0) vaz.forEach(function (i) { i.potencia_kwp = Math.round(resto / vaz.length * 1000) / 1000; ni++; });
    });
    if (nc || ni) {
      desenhar();
      avisar('kWp preenchido em ' + nc + ' cabine(s) e ' + ni + ' inversor(es). Confira e salve.', true);
      return;
    }
    // sem kWp vazio, redistribui pelas STRINGS (07/12/2026, Levi, na Boa Esperança do Sul: "mudei as strings botei para
    // redistribuir e não desitriubuiu poha nenhuma"): em cada cabine (e nos inversores sem cabine), o total de hoje dos
    // inversores dela fica o mesmo e se reparte na proporção das strings de cada um. Só o grupo em que todo inversor tem
    // strings; o que não muda não conta. É rascunho: o Salvar grava
    var grupos = {}, rd = 0;
    st.inversores.forEach(function (x) { (grupos[x.cabine || '_'] = grupos[x.cabine || '_'] || []).push(x); });
    Object.keys(grupos).forEach(function (k) {
      var g = grupos[k];
      if (g.some(function (x) { return !(x.strings_esperadas_qtd > 0) || x.potencia_kwp == null; })) return;
      var tot = g.reduce(function (t, x) { return t + (+x.potencia_kwp || 0); }, 0);
      var ns = g.reduce(function (t, x) { return t + (+x.strings_esperadas_qtd); }, 0);
      if (!(tot > 0) || !ns) return;
      g.forEach(function (x) {
        var v = Math.round(tot * x.strings_esperadas_qtd / ns * 1000) / 1000;
        if (Math.abs((+x.potencia_kwp || 0) - v) >= 0.001) { x.potencia_kwp = v; rd++; }
      });
    });
    desenhar();
    avisar(rd ? 'kWp redistribuído pelas strings em ' + rd + ' inversor(es), com o mesmo total em cada cabine. Confira e salve.'
              : 'Nada para redistribuir: o kWp de cada inversor já está na proporção das strings (e não há kWp vazio).', !!rd);
  }
  function salvar(botao) {
    var alerta = false, fim = window.eqCarregando ? window.eqCarregando('Salvando a estrutura no banco…') : function () {};
    var corpo = {usina_id: D.usina_id, selo: D.selo, chaves: st.chaves, cabines: st.cabines, inversores: st.inversores};
    var estrutura = JSON.stringify(st) !== base, ligacoes = pedidosLiga();
    botao.disabled = true;
    // a estrutura primeiro (o Nexus); as ligações depois (a plataforma), só com a estrutura gravada
    (estrutura || !ligacoes.length
      ? fetch(D.salvar_url, {method: 'POST', credentials: 'same-origin', body: JSON.stringify(corpo),
                             headers: {'Content-Type': 'application/json', 'Accept': 'application/json'}})
          .then(function (r) { return r.json().catch(function () { return {ok: false, erro: 'Resposta inesperada (' + r.status + '): nada foi gravado.'}; }); })
          .then(function (j) {
            if (!j.ok) { avisar(j.erro || 'Não gravou.', false); return null; }
            if (j.comparacao) D.comparacao = j.comparacao;
            // a chave que segue com a aba: a seção das chaves abre (desde 17/11 ela abre fechada) e a linha fica marcada
            FORA = j.fora_da_aba || [];
            alerta = FORA.length > 0;
            if (alerta) chavesAbertas = true;
            carregar(j.editor);
            return j.aviso || 'Salvo.';
          })
      : Promise.resolve(''))
      .then(function (aviso) {
        if (aviso === null) { botao.disabled = false; return; }
        if (!ligacoes.length) { botao.disabled = false; avisar(aviso, alerta ? 'alerta' : true); return; }
        return gravarLigacoes(ligacoes).then(function (g) {
          LIGA = {};
          botao.disabled = false;
          desenhar();
          var partes = [];
          if (g.ligadas) partes.push(g.ligadas + (g.ligadas === 1 ? ' ligação gravada' : ' ligações gravadas'));
          if (g.desconsiderados) partes.push(g.desconsiderados + (g.desconsiderados === 1 ? ' inversor da fonte desconsiderado' : ' inversores da fonte desconsiderados'));
          avisar((aviso ? aviso + ' ' : '') + partes.join(' e ') + ' na plataforma: o tempo real usa a partir da próxima leitura da fonte.', alerta ? 'alerta' : true);
          document.dispatchEvent(new CustomEvent('eq-fontes-reler'));
        }, function (ex) {
          botao.disabled = false;
          estado();
          avisar((aviso ? aviso + ' ' : '') + 'A ligação não foi gravada na plataforma: ' + ex.message + '. O que você escolheu continua aqui: tente o Salvar de novo.', false);
        });
      })
      .catch(function () { botao.disabled = false; avisar('Sem conexão: nada foi gravado.', false); })
      .then(fim);
  }
  raiz.addEventListener('click', function (e) {
    var b = e.target.closest('[data-acao]'); if (!b || b.disabled) return;
    var a = b.getAttribute('data-acao'), i = +b.getAttribute('data-i');
    if (a === 'nova-cabine') {
      var m = st.cabines.length, nc;
      do { nc = 'UG ' + String(++m).padStart(2, '0'); } while (cabPorNome(nc));
      novaCab(nc, null); desenhar();
    }
    else if (a === 'novo-inversor') {
      // na última cabine, com o nome dela (Inversor 3.4); sem cabine, Inversor <n>
      novoInversor(st.cabines.length ? st.cabines[st.cabines.length - 1] : null);
      desenhar();
    }
    else if (a === 'ver-chaves') { chavesAbertas = !chavesAbertas; desenhar(); }
    else if (a === 'tirar-cabine') {
      var c = st.cabines[i], dela = invsDaCab(c.k);
      if (dela.length && !window.confirm('A cabine ' + c.nome + ' tem ' + dela.length + ' inversor(es): eles ficam sem cabine (não somem). Remover a cabine?')) return;
      dela.forEach(function (x) { x.cabine = null; });
      st.cabines.splice(i, 1); desenhar();
    }
    else if (a === 'tirar-inversor') { st.inversores.splice(i, 1); desenhar(); }
    else if (a === 'trazer') { trazer(); }
    else if (a === 'distribuir') { distribuir(); }
    else if (a === 'ver-cmp') { var sid = +b.getAttribute('data-sid'); cmpAberta = cmpAberta === sid ? null : sid; desenhar(); }
    else if (a === 'descartar') { if (!sujo() || window.confirm('Descartar as mudanças não salvas?')) { st = JSON.parse(base); LIGA = {}; chaveSozinha(); desenhar(); } }
    else if (a === 'salvar') { salvar(b); }
  });
  window.addEventListener('beforeunload', function (e) { if (viva() && sujo()) { e.preventDefault(); e.returnValue = ''; } });
  document.addEventListener('keydown', function (e) {
    if (!viva()) return;
    if (e.key === 'Escape' && document.activeElement && document.activeElement.classList.contains('fr-dica-botao')) document.activeElement.blur();
  });

  carregar(D);
})();
