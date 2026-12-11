/* O Nexus IA Insights: o diagnóstico do dia da IA de uma usina (14/11/2026), num arquivo só desde 29/11/2026.
   O prontuário da usina (comando/_prontuario.html, prontuario.js) e o Painel da Visão do responsável
   (campo/responsaveis.html) usam este mesmo desenho e a mesma rota, `/t/campo/usinas/<id>/ia/diagnostico` (Levi: "uma
   não anula a outra, elas vão coexistir trazendo o mesmo resultado, vai servir para guiar o supervisor e ele não ter
   que ficar abrindo a mesma aba"). Um por usina por dia: a primeira abertura manda fazer (a rota responde "preparando" e
   a página segue), e quem abre depois lê o guardado; de madrugada o lote já faz o de todas.
   `NexusDiag.ligar(el, ctx)`: `el` é a seção `[data-pu-diag]`; `ctx.chave` guarda no navegador o recolhido (o
   prontuário); `ctx.fora` = o Painel: o cartão, o card da OS e a janela do Fazer abrem o prontuário da usina noutra aba,
   já no lugar (#pu-<cartão>, ?os=, ?jan=), e a seção abre aberta só com `data-pu-diag-aberto`; `ctx.cardOs` = a página
   tem o card da OS (oscreator/card_os_abrir.html), e o "Ver OS" o abre ali mesmo. */
(function () {
  'use strict';

  function escD(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c];
    });
  }
  function usinaDe(el) { return el.getAttribute('data-pu-diag-usina'); }
  function prontuarioDe(el) { return nexusRota('/t/campo/usinas/' + usinaDe(el)); }

  // ── o que muda de uma tela para a outra: onde o cartão, o card da OS e a janela abrem ─────────────────────────────
  function temCartao(el, sec) { return el._nxCtx.fora ? true : !!document.getElementById('pu-' + sec); }
  function linkCartao(el, sec, html, classe) {
    if (el._nxCtx.fora) {
      return '<a class="' + classe + '" href="' + escD(prontuarioDe(el) + '#pu-' + sec) + '" target="_blank" rel="noopener">' + html + '</a>';
    }
    return '<a class="' + classe + '" href="#pu-' + sec + '" data-pu-abre="' + sec + '">' + html + '</a>';
  }
  // o card da OS: na própria página quando ela o tem (o prontuário; o Painel, `cardOs`), senão no prontuário da usina
  function botaoOs(el, n, classe, html) {
    if (el._nxCtx.fora && !el._nxCtx.cardOs) {
      return '<a class="' + classe + '" href="' + escD(prontuarioDe(el) + '?os=' + encodeURIComponent(n)) +
        '" target="_blank" rel="noopener" title="Abrir o card da OS ' + escD(n) + ' no prontuário da usina">' + html + '</a>';
    }
    return '<button type="button" class="' + classe + '" data-pu-os="' + escD(n) + '" title="Abrir o card da OS ' + escD(n) + '">' + html + '</button>';
  }
  function janela(el, url, titulo, classe, rotulo, dica) {
    var t = dica ? ' title="' + escD(dica) + '"' : '';
    if (el._nxCtx.fora) {
      return '<a class="' + classe + '" href="' + escD(prontuarioDe(el) + '?jan=' + encodeURIComponent(url) + '&jant=' +
        encodeURIComponent(titulo)) + '" target="_blank" rel="noopener"' + t + '>' + escD(rotulo) + '</a>';
    }
    return '<a class="' + classe + '" href="' + escD(url) + '" data-pu-jan="' + escD(url) + '" data-pu-jan-t="' + escD(titulo) + '"' + t + '>' + escD(rotulo) + '</a>';
  }

  // a frase clicável (15/11/2026, Levi: "pelo tema, tá clicando e aparecendo no setor"): a frase em pedaços (vírgula,
  // ponto e vírgula, dois-pontos, " e "); o pedaço com um assunto leva ao cartão dele; a OS citada vira link da OS (o
  // card no religamento, o Raio X no chamado, na Engenharia e na Performance)
  var ASSUNTOS = [[/desligad|desligament|religament|oscila|prote[cç]|parad[ao]|queda|caiu|comunica|offline|sem dados/i, 'cos'],
                  [/\bPR\b|performance|meta|gera[cç][aã]o|disponibilidade|irradia/i, 'perf'],
                  [/inversor|tracker|pe[cç]as?\b|fabricante|garantia|chamad/i, 'chamados'],
                  [/ronda|limpeza|zeladoria|sujidade|vegeta|ro[cç]ada|vala/i, 'rondas'],
                  [/extintor|\bEPI\b|luva|\bPT\b|seguran/i, 'seg'],
                  [/\bOS\b.*(atrasad|verifica|abert)|tarefa|corretiva|preventiva/i, 'os']];
  function raioX(n, tipo, classe, html, dica) {
    var de = tipo === 'chamado' ? '?de=garantias' : (tipo === 'performance' ? '?de=performance' : '');
    return '<a class="' + classe + '" href="' + escD(nexusRota('/t/engenharia/equipe/os/')) + escD(n) + de +
      '" target="_blank" rel="noopener" title="' + dica + '">' + html + '</a>';
  }
  function osFrase(el, n, tipo) {
    if (tipo === 'os' || tipo === 'religamento' || !tipo) return botaoOs(el, n, 'pu-diag-oslink', 'OS ' + escD(n));
    return raioX(n, tipo, 'pu-diag-oslink', 'OS ' + escD(n), 'Raio X da OS ' + escD(n));
  }
  function fraseClicavel(d, el) {
    // o tipo de cada OS: o da frase (o servidor confere no dossiê) e, no diagnóstico guardado de antes, o dos itens
    var tipos = {};
    ['tem_que_fazer', 'pode_fazer', 'pendente'].forEach(function (k) {
      (d[k] || []).forEach(function (x) { if (x.os) tipos[x.os] = x.os_tipo || 'os'; });
    });
    Object.keys(d.situacao_os || {}).forEach(function (n) { tipos[n] = d.situacao_os[n]; });
    var partes = String(d.situacao || '').split(/([,;:]\s+|\.\s+|\s+e\s+)/);
    return partes.map(function (p, i) {
      if (i % 2) return escD(p);                                   // o separador fica como veio
      var sec = '';
      for (var a = 0; a < ASSUNTOS.length; a++) {
        if (ASSUNTOS[a][0].test(p) && temCartao(el, ASSUNTOS[a][1])) { sec = ASSUNTOS[a][1]; break; }
      }
      // as OS saem do pedaço (link próprio); o resto do pedaço leva ao cartão do assunto
      return p.split(/(OS\s*\d{4,6})/).map(function (q, j) {
        if (j % 2) { var n = q.replace(/\D/g, ''); return osFrase(el, n, tipos[n]); }
        if (!sec || !/[A-Za-zÀ-ú]{3}/.test(q)) return escD(q);
        var m = q.match(/^(\s*\(?\s*)(.*?)(\s*[()]?\s*)$/);
        return escD(m[1]) + linkCartao(el, sec, escD(m[2]), 'pu-diag-link') + escD(m[3]);
      }).join('');
    }).join('');
  }
  function osDiag(el, n, tipo) {
    if (!n) return '';
    if (tipo === 'os' || tipo === 'religamento' || !tipo) return ' ' + botaoOs(el, n, 'pu-diag-os', 'Ver OS ' + escD(n));
    return ' ' + raioX(n, tipo, 'pu-diag-os', 'Ver OS ' + escD(n), 'Raio X da OS ' + escD(n) + ' (abre em outra aba)');
  }
  // o destino do item (14/11/2026, Levi: "todos esses tem que ter um botão para dar o destino [...] fazer [...] E aí já
  // vai preenchido automático [...] visualizar [...] solicitar ao COS"): o "Fazer" abre o Pedir a um setor da usina já
  // preenchido (o setor, o título, o texto e a OS), na janela por cima; o "Visualizar" leva à tela ou ao cartão
  // a Aprovação de OS já filtrada pela usina (15/11/2026, Levi: "Tem que estar filtrado"; o filtro da usina é do chat da
  // Usinas 360°, avisado do ?usina=<id>)
  var VER_TELA = {aprovacao: function (uid) { return nexusRota('/t/campo/aprovacao') + '?usina=' + encodeURIComponent(uid); },
                  engenharia: function () { return nexusRota('/t/engenharia/mesa'); }};
  var VER_CARTAO = {performance: 'perf', os: 'os', rondas: 'rondas', seguranca: 'seg', cos: 'cos', chamados: 'chamados',
                    insights: 'insights', demandas: 'demandas'};
  function artigo(setor) {
    var s = String(setor || '').trim();
    if (/s$/i.test(s) && !/^[A-Z]+$/.test(s)) return 'a ';          // "Chamados": "Solicitar a Chamados"
    return /(a|ção|dade|ance)$/i.test(s) ? 'à ' : 'ao ';
  }
  // o Visualizar: a tela (noutra aba), a lista dos extintores (na janela por cima) ou o cartão do prontuário
  function verDiag(el, onde) {
    var uid = usinaDe(el), nome = el.getAttribute('data-pu-diag-nome') || '';
    if (!onde) return '';
    if (VER_TELA[onde]) {
      return ' <a class="pu-diag-bt" href="' + escD(VER_TELA[onde](uid)) + '" target="_blank" rel="noopener">Visualizar</a>';
    }
    if (onde === 'extintores') {
      return ' ' + janela(el, nexusRota('/t/campo/responsaveis/usina/' + uid + '/extintores'), 'Extintores · ' + nome, 'pu-diag-bt', 'Visualizar');
    }
    var sec = VER_CARTAO[onde];
    if (!sec || !temCartao(el, sec)) return '';
    return ' ' + linkCartao(el, sec, 'Visualizar', 'pu-diag-bt');
  }
  function botaoDiag(el, j, lista, x) {
    var d = x.destino;
    // o "ver" junto do "pedir" (15/11/2026: "além da pessoa clicar em fazer, também poder clicar em ver"); o diagnóstico
    // guardado de antes só tem o destino
    var ver = verDiag(el, x.ver || (d && d.tipo === 'ver' ? d.onde : ''));
    if (!d || d.tipo !== 'pedir' || !d.setor_id) return ver;
    var uid = usinaDe(el), nome = el.getAttribute('data-pu-diag-nome') || '';
    // o pedido pronto da IA (16/11/2026, Levi: "Tudo isso já pronto"); o diagnóstico guardado de antes só tem o item
    var desc = (x.pedido || x.texto) + '\n\nDo Nexus IA Insights de ' + (j.data || 'hoje') + ' da ' + nome + ': ' + ((j.diag || {}).situacao || '');
    var url = nexusRota('/t/comando/conversa/usina/' + uid + '/janela') + '?aba=pedir&setor=' + encodeURIComponent(d.setor_id) +
      '&titulo=' + encodeURIComponent(x.texto) + '&descricao=' + encodeURIComponent(desc) + (x.os ? '&os=' + encodeURIComponent(x.os) : '') +
      (d.tema_id ? '&tema=' + encodeURIComponent(d.tema_id) : '');
    var rot = lista === 'pendente' ? 'Solicitar ' + artigo(d.setor) + d.setor : 'Fazer';
    return ver + ' ' + janela(el, url, 'Pedir a um setor · ' + nome, 'pu-diag-bt pu-diag-bt--fazer', rot,
                              'Pedir ' + artigo(d.setor) + d.setor + ', já preenchido');
  }

  var LISTAS_DIAG = [['tem_que_fazer', 'Tem que fazer', 'critico'], ['pode_fazer', 'Pode fazer', 'ok'],
                     ['pendente', 'Pendente com outros', 'alerta']];
  function recolher(el, sim) {
    var corpo = el.querySelector('[data-pu-diag-corpo]'), bt = el.querySelector('[data-pu-diag-alterna]');
    corpo.hidden = sim;
    bt.setAttribute('aria-expanded', sim ? 'false' : 'true');
    bt.querySelector('span').textContent = sim ? 'Ver o que fazer' : 'Recolher';
    bt.querySelector('i').className = 'ph ' + (sim ? 'ph-caret-down' : 'ph-caret-up');
  }
  function recolhidoDe(el) {
    var ctx = el._nxCtx;
    if (ctx.chave) {
      try { return localStorage.getItem(ctx.chave) === '1'; } catch (e) { return false; }   // sem armazenamento: aberto
    }
    return !el.hasAttribute('data-pu-diag-aberto');
  }
  function desenharDiag(el, j) {
    var frase = el.querySelector('[data-pu-diag-frase]'), corpo = el.querySelector('[data-pu-diag-corpo]');
    var fonte = el.querySelector('[data-pu-diag-fonte]'), bt = el.querySelector('[data-pu-diag-alterna]');
    var d = j.diag;
    if (d) {
      frase.innerHTML = fraseClicavel(d, el);
      frase.classList.add('pu-par-t--ia');
      // o selo diz de quem é a leitura, na cor do nível do parecer (14/11/2026, Levi: "mude o nome de 'Pede ação agora'
      // para Nexus IA Insights"); sem a IA, fica o título do parecer
      el.querySelector('[data-pu-diag-selo]').textContent = 'Nexus IA Insights';
      corpo.innerHTML = LISTAS_DIAG.map(function (l) {
        var itens = d[l[0]] || [];
        if (!itens.length) return '';
        return '<div class="pu-diag-col pu-diag-col--' + l[2] + '"><h3>' + l[1] + '</h3><ul>' + itens.map(function (x) {
          return '<li>' + escD(x.texto) + osDiag(el, x.os, x.os_tipo) + botaoDiag(el, j, l[0], x) + '</li>';
        }).join('') + '</ul></div>';
      }).join('');
    } else {
      corpo.innerHTML = '<p class="pu-diag-texto">' + escD(j.texto) + '</p>';
    }
    fonte.textContent = 'Diagnóstico da IA de ' + (j.data || 'hoje') + (j.hora ? ', feito às ' + j.hora : '') +
      (j.rotulo ? ' pelo ' + j.rotulo : '') + ', com a performance até ontem e as pendências daquela hora. ' +
      'É um por dia: quem abrir hoje vê este mesmo.' + (j.troca ? ' ' + j.troca : '') +
      // o insight reaproveitado de madrugada (19/11/2026): o dossiê da usina está idêntico ao daquele dia
      (j.sem_mudanca_desde ? ' O dossiê da usina não mudou desde ' + j.sem_mudanca_desde + ': o diagnóstico é o daquele dia.' : '') +
      // o que a conferência do Nexus não achou no dossiê (18/11/2026: o número de desligamentos)
      (j.conferir && j.conferir.length ? ' A conferir: ' + j.conferir.join('; ') + '.' : '');
    fonte.hidden = false;
    if (corpo.innerHTML) {
      bt.hidden = false;
      recolher(el, recolhidoDe(el));
    }
  }
  // sem a IA no Painel não há parecer por baixo: a frase diz o que houve (no prontuário, o parecer da página fica)
  function semDiag(el, texto) {
    if (el._nxCtx.fora) el.querySelector('[data-pu-diag-frase]').textContent = texto;
  }
  function carregarDiag(el, vez) {
    var fonte = el.querySelector('[data-pu-diag-fonte]'), fora = el._nxCtx.fora;
    fetch(el.getAttribute('data-pu-diag'), {credentials: 'same-origin', headers: {'Accept': 'application/json'}})
      .then(function (r) { return r.ok ? r.json() : {estado: 'fora'}; })
      .then(function (j) {
        if (j.estado === 'pronto' || j.estado === 'texto') { desenharDiag(el, j); return; }
        if (j.estado === 'preparando') {
          // o último diagnóstico entra na hora, com a data dele, e fica até o de hoje chegar (18/11/2026, Levi: "demora
          // 40 segundos para uma resposta após eu abrir a usina"); sem ele, o parecer de sempre e o aviso
          if (j.anterior && (j.anterior.estado === 'pronto' || j.anterior.estado === 'texto')) {
            if (!el._puAnterior) { el._puAnterior = true; desenharDiag(el, j.anterior); }
            if (j.anterior.diag) el.querySelector('[data-pu-diag-selo]').textContent = 'Nexus IA Insights · de ' + (j.anterior.data || 'antes');
            fonte.textContent = 'Este é o diagnóstico de ' + (j.anterior.data || 'antes') + (j.anterior.hora ? ', das ' + j.anterior.hora : '') +
              '. O de hoje está sendo feito e entra aqui sozinho.';
          } else {
            semDiag(el, 'A IA está fazendo o diagnóstico do dia desta usina.');
            fonte.textContent = 'A IA está fazendo o diagnóstico do dia desta usina. Quem abrir depois já vê pronto.';
          }
          fonte.hidden = false;
          // no Painel (só ler, nunca manda fazer) confere de 30 em 30 s, por 10 min, o que outra tela pôs para fazer
          var passo = fora ? 30000 : 3000, vezes = fora ? 20 : 60;
          if (vez < vezes) { setTimeout(function () { carregarDiag(el, vez + 1); }, passo); }
          return;
        }
        // o só ler do Painel (`?ler=1`, 29/11/2026): sem o de hoje, o último que deu certo, com a data, e sem esperar
        if (j.estado === 'sem_hoje') {
          if (j.anterior && (j.anterior.estado === 'pronto' || j.anterior.estado === 'texto')) {
            desenharDiag(el, j.anterior);
            if (j.anterior.diag) el.querySelector('[data-pu-diag-selo]').textContent = 'Nexus IA Insights · de ' + (j.anterior.data || 'antes');
            fonte.textContent = 'Este é o diagnóstico de ' + (j.anterior.data || 'antes') + (j.anterior.hora ? ', das ' + j.anterior.hora : '') +
              '. O de hoje sai no lote da madrugada ou quando alguém abre o prontuário da usina.';
            fonte.hidden = false;
          } else {
            semDiag(el, 'Ainda sem diagnóstico da IA para esta usina: ele sai ao abrir o prontuário dela.');
          }
          return;
        }
        if (j.estado === 'erro' || j.estado === 'teto') {
          semDiag(el, 'Sem o diagnóstico da IA agora.');
          fonte.textContent = j.estado === 'teto'
            ? 'O diagnóstico da IA não saiu: o teto do mês do Nexus IA foi atingido.' + (fora ? '' : ' Vale o parecer acima.')
            : 'O diagnóstico da IA não saiu agora (' + (j.erro || 'sem resposta') + ').' + (fora ? '' : ' Vale o parecer acima;') +
              (fora ? ' A IA tenta de novo em 20 minutos.' : ' a IA tenta de novo em 20 minutos.');
          fonte.hidden = false;
          return;
        }
        if (j.estado === 'sem_ia' || j.estado === 'fora') semDiag(el, 'O Nexus IA não respondeu agora.');
      })
      .catch(function () { semDiag(el, 'O Nexus IA não respondeu agora.'); });
  }

  // os botões de UM item fora do prontuário (11/12/2026, os Insights das usinas do supervisor no Início, na Visão geral e
  // no lembrete ao entrar, `insights-supervisor.js`): o "Ver OS", o "Visualizar" e o "Fazer"/"Solicitar" como no Painel
  // (`fora`: abrem o prontuário da usina noutra aba, já no lugar), do MESMO código. `x` é o item de
  // `campo/insights_supervisor.juntar`: usina_id, usina, lista, os, os_tipo, destino, ver, pedido, texto, data, situacao
  function botoesDoItem(x) {
    var el = {_nxCtx: {fora: true}, getAttribute: function (k) {
      if (k === 'data-pu-diag-usina') return String(x.usina_id);
      return k === 'data-pu-diag-nome' ? (x.usina || '') : null;
    }};
    return osDiag(el, x.os, x.os_tipo) + botaoDiag(el, {data: x.data, diag: {situacao: x.situacao}}, x.lista, x);
  }

  function ligar(el, ctx) {
    if (!el || el._nxCtx) return;
    el._nxCtx = ctx || {};
    var bt = el.querySelector('[data-pu-diag-alterna]');
    bt.addEventListener('click', function () {
      var sim = !el.querySelector('[data-pu-diag-corpo]').hidden;
      recolher(el, sim);
      if (el._nxCtx.chave) {
        try { localStorage.setItem(el._nxCtx.chave, sim ? '1' : '0'); } catch (e) { /* segue sem lembrar */ }
      }
    });
    carregarDiag(el, 0);
  }
  window.NexusDiag = {ligar: ligar, botoesDoItem: botoesDoItem};
})();
