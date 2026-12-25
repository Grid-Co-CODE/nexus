/* O Nexus IA Insights: o diagnóstico do dia da IA de uma usina (14/11/2026), num arquivo só desde 29/11/2026.
   O prontuário da usina (comando/_prontuario.html, prontuario.js) e o Painel da Visão do responsável
   (campo/responsaveis.html) usam este mesmo desenho e a mesma rota, `/t/campo/usinas/<id>/ia/diagnostico` (Levi: "uma
   não anula a outra, elas vão coexistir trazendo o mesmo resultado, vai servir para guiar o supervisor e ele não ter
   que ficar abrindo a mesma aba"). Um por usina por dia: a primeira abertura manda fazer (a rota responde "preparando" e
   a página segue), e quem abre depois lê o guardado; de madrugada o lote já faz o de todas.
   `NexusDiag.ligar(el, ctx)`: `el` é a seção `[data-pu-diag]`; `ctx.chave` guarda no navegador o recolhido (o
   prontuário); `ctx.fora` = o Painel: o cartão, o card da OS e a janela do Fazer abrem o prontuário da usina noutra aba,
   já no lugar (#pu-<cartão>, ?os=, ?jan=), e a seção abre aberta só com `data-pu-diag-aberto`; `ctx.cardOs` = a página
   tem o card da OS (oscreator/card_os_abrir.html), e o "Ver OS" o abre ali mesmo.
   O desenho é um só nas duas telas desde 25/12/2026 (o mockup aprovado pelo Levi; no Painel, "tem que aparecer no mesmo
   estilo também"; o pedaço é o comando/_topo.html): três colunas, um cartão por item, com a ação em cima, o detalhe
   embaixo e o botão no pé, e o número da OS no texto já é o link. A frase é a calculada pelo Nexus
   (`data-pu-diag-calc`) e o recolher leva junto os ofensores (`data-pu-diag-dobra`). No prontuário os dois já vêm na página; no Painel, os blocos entram na hora
   (o guardado do dia) e a frase com os ofensores logo depois, pelo `NexusDiag.completar(el, html)`. */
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
  function osFrase(el, n, tipo, rotulo) {
    var t = rotulo || 'OS ' + escD(n);
    if (tipo === 'os' || tipo === 'religamento' || !tipo) return botaoOs(el, n, 'pu-diag-oslink', t);
    return raioX(n, tipo, 'pu-diag-oslink', t, 'Raio X da OS ' + escD(n));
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
  // ── os três blocos (25/12/2026) ───────────────────────────────────────────────────────────────────────────
  // a ação e o detalhe saem do próprio item: a 1ª vírgula, dois-pontos ou ponto e vírgula fora dos parênteses, depois de
  // 12 letras (o texto antigo, de antes do pedido "a ação primeiro e, depois de dois-pontos, o detalhe", também parte)
  function partir(t) {
    var fundo = 0;
    t = String(t || '').trim();
    for (var i = 0; i < t.length - 1; i++) {
      if (t[i] === '(') fundo++;
      else if (t[i] === ')') fundo--;
      // a vírgula entre dois números é da lista ("OS 21043, 21045 e 21046"), não do detalhe
      else if (!fundo && i > 12 && /[,:;]/.test(t[i]) && t[i + 1] === ' ' && !(/\d/.test(t[i - 1]) && /\d/.test(t[i + 2] || ''))) {
        var r = t.slice(i + 2).trim().replace(/^que /, '').replace(/\.$/, '');
        return [t.slice(0, i), r.charAt(0).toUpperCase() + r.slice(1)];
      }
    }
    return [t.replace(/\.$/, ''), ''];
  }
  // "OS 20494, 18374 e 20172": cada número é o link da OS dele
  function comOs(el, t, tipo) {
    return escD(t).replace(/OS (\d{4,6}(?:(?:, | e )\d{4,6})*)/g, function (_t, ns) {
      return 'OS ' + ns.replace(/\d{4,6}/g, function (n) { return osFrase(el, n, tipo, n); });
    });
  }
  // `listas` = [[chave, título, tom]]; `botoes(lista, item)` = os botões do cartão (nenhum no mês fechado). As três colunas
  // ficam sempre no lugar, como num Kanban: a vazia diz que está vazia
  function blocos(el, d, listas, botoes) {
    el._nxCtx = el._nxCtx || {};
    if (!listas.some(function (l) { return (d[l[0]] || []).length; })) return '';
    return listas.map(function (l) {
      var itens = d[l[0]] || [], cab = '<section class="pt-bl pt-bl--' + l[2] + '"><h3>' + l[1] + '<b>' + itens.length + '</b></h3>';
      if (!itens.length) return cab + '<p class="pt-bl-vazio">Nada aqui.</p></section>';
      return cab + '<ul>' + itens.map(function (x) {
        var p = partir(x.texto), det = p[1], b = botoes ? botoes(l[0], x) : '';
        if (x.os && String(x.texto).indexOf(x.os) < 0) det += (det ? ' · ' : '') + 'OS ' + x.os;
        return '<li><b>' + comOs(el, p[0], x.os_tipo) + '</b>' + (det ? '<span>' + comOs(el, det, x.os_tipo) + '</span>' : '') +
          (b ? '<div>' + b + '</div>' : '') + '</li>';
      }).join('') + '</ul></section>';
    }).join('');
  }
  function hoje() {
    var h = new Date();
    return String(h.getDate()).padStart(2, '0') + '/' + String(h.getMonth() + 1).padStart(2, '0');
  }

  function recolher(el, sim) {
    var corpo = el.querySelector('[data-pu-diag-dobra]') || el.querySelector('[data-pu-diag-corpo]'), bt = el.querySelector('[data-pu-diag-alterna]');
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
      // a frase calculada já está na página, e com o dado de agora: a guardada de madrugada não a troca
      if (!frase.hasAttribute('data-pu-diag-calc')) frase.innerHTML = fraseClicavel(d, el);
      corpo.innerHTML = blocos(el, d, LISTAS_DIAG, function (lista, x) { return botaoDiag(el, j, lista, x).trim(); });
    } else {
      corpo.innerHTML = '<p class="pu-diag-texto">' + escD(j.texto) + '</p>';
    }
    var origem = 'Diagnóstico da IA de ' + (j.data || 'hoje') + (j.hora ? ', feito às ' + j.hora : '') +
      (j.rotulo ? ' pelo ' + j.rotulo : '') + ', com a performance até o último dia com dado e as pendências daquela hora. ' +
      'É um por dia: quem abrir hoje vê este mesmo.' + (j.troca ? ' ' + j.troca : '') +
      // o insight reaproveitado de madrugada (19/11/2026): o dossiê da usina está idêntico ao daquele dia
      (j.sem_mudanca_desde ? ' O dossiê da usina não mudou desde ' + j.sem_mudanca_desde + ': o diagnóstico é o daquele dia.' : '') +
      // o que a conferência do Nexus não achou no dossiê (18/11/2026: o número de desligamentos)
      (j.conferir && j.conferir.length ? ' A conferir: ' + j.conferir.join('; ') + '.' : '');
    // a legenda diz que é de uma IA, de quando, e de quem são os números (25/12/2026, Levi: "faltou só a legenda dizendo que
    // [...] o que está sendo dito é de uma IA"); o resto fica no passar do mouse (sem recado no pé)
    var hora = el.querySelector('[data-pu-diag-hora]');
    if (hora) {
      hora.textContent = 'Feito por IA ' + (!j.data || j.data === hoje() ? 'hoje' : 'em ' + j.data) + (j.hora ? ' às ' + j.hora : '') +
        ', com os números do Nexus';
      hora.title = origem;
      fonte.hidden = true;
    } else {
      fonte.textContent = origem;
      fonte.hidden = false;
    }
    if (corpo.innerHTML) {
      bt.hidden = false;
      recolher(el, recolhidoDe(el));
    }
  }
  // sem a IA no Painel não há parecer por baixo: a frase diz o que houve (no prontuário, o parecer da página fica)
  // (com a frase calculada na tela, ela fica, e o recado vai para o pé do bloco)
  function semDiag(el, texto) {
    if (!el._nxCtx.fora) return;
    var frase = el.querySelector('[data-pu-diag-frase]'), fonte = el.querySelector('[data-pu-diag-fonte]');
    el._nxAviso = texto;
    if (!frase.hasAttribute('data-pu-diag-calc')) { frase.textContent = texto; return; }
    fonte.textContent = texto;
    fonte.hidden = false;
  }
  // no Painel, o cartão que explica o número está no prontuário da usina: o link abre lá, já no lugar
  function linksFora(el) {
    if (!el._nxCtx.fora) return;
    el.querySelectorAll('a[data-pu-abre]').forEach(function (a) {
      a.href = prontuarioDe(el) + '#pu-' + a.getAttribute('data-pu-abre');
      a.target = '_blank';
      a.rel = 'noopener';
      a.removeAttribute('data-pu-abre');
    });
  }
  // o Painel: `html` é o mesmo alto (`/ia/insights`), que chega depois das colunas: a usina ao lado, a frase e os ofensores
  function completar(el, html) {
    var caixa = document.createElement('div');
    caixa.innerHTML = html;
    var n = caixa.querySelector('[data-pu-diag]');
    if (!n) return;
    var frase = n.querySelector('[data-pu-diag-calc]'), of = n.querySelector('.pt-of'), bt = el.querySelector('[data-pu-diag-alterna]');
    var topo = el.closest('.pt-topo'), id = caixa.querySelector('.pt-id');
    if (topo && id) topo.querySelector('.pt-id').replaceWith(id);
    if (frase) el.querySelector('[data-pu-diag-frase]').replaceWith(frase);
    if (of) {
      var dobra = el.querySelector('[data-pu-diag-dobra]');
      dobra.insertBefore(of, dobra.firstChild);
      if (bt.hidden) { bt.hidden = false; recolher(el, recolhidoDe(el)); }
    }
    linksFora(el);
    if (frase && el._nxAviso) semDiag(el, el._nxAviso);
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
      var sim = bt.getAttribute('aria-expanded') === 'true';
      recolher(el, sim);
      if (el._nxCtx.chave) {
        try { localStorage.setItem(el._nxCtx.chave, sim ? '1' : '0'); } catch (e) { /* segue sem lembrar */ }
      }
    });
    // os ofensores já estão na página: quem deixou recolhido não os vê abrir e fechar
    if (el.querySelector('[data-pu-diag-dobra]') && !bt.hidden) recolher(el, recolhidoDe(el));
    carregarDiag(el, 0);
  }
  window.NexusDiag = {ligar: ligar, completar: completar, botoesDoItem: botoesDoItem, blocos: blocos};
})();
