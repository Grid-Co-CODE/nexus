/* Nexus IA na janela do prontuário (13/11/2026; as regras: nexus/comando/ia.py, a janela: comando/_ia.html).
   A janela chega como pedaço de página (prontuario.js põe o HTML no corpo dela), então tudo aqui é por delegação no
   documento. Cada pergunta vai em JSON para data-ia-url com os modelos marcados e as últimas perguntas e respostas (a
   pergunta de seguimento: "e no mês passado?"); a resposta de cada modelo vira um cartão, lado a lado quando há mais de
   um (o modo de comparar). O texto da IA é escapado antes de virar parágrafo, lista e negrito: nada dele vira HTML.

   14/11/2026, os pedidos do Levi com o chat na mão:
   - "quando ele citar OSs quero que elas sejam clicáveis": a OS que o dossiê tem (o servidor manda o mapa em `r.os`)
     vira link. A de chamado, Engenharia ou Performance abre o Raio X da OS numa aba nova; as outras, o card da OS por
     cima (a janela do chat fecha guardando a conversa e volta quando o card fecha);
   - "ao citar coisas que podem ser feitas por outros setores, tem que dar a opção de caixa de entrada": cada ação de
     outro setor (`r.acoes`) ganha o "Mandar para a caixa de entrada", que abre a Nova demanda ali mesmo, preenchida;
   - "se eu pedisse um relatório já baixa um automático": o pedido de relatório volta com o endereço do PDF (sem a IA),
     e o PDF baixa sozinho;
   - as citações saem como "§2 · §8", sem código de regra (o servidor já limpa; aqui só o desenho).

   16/11/2026: a caixa fica na própria tela, sem janela (retorno do time: "Tem que ser a caixa de texto para a IA sem
   abrir uma janela"), embaixo do Nexus IA Insights no prontuário e no alto do Comando › Usinas (a da carteira). A pergunta
   mais nova vem em cima, logo abaixo da caixa; "Limpar" recolhe a conversa. A resposta da carteira traz tabela (o
   Markdown "| a | b |"), cada usina citada vira link do prontuário dela (`r.usinas`, que o servidor confere no dossiê) e a
   tabela baixa para o Excel.

   18/11/2026: o texto aparece enquanto a IA escreve (Levi, com a resposta do Haiku em 17,1 s numa pergunta simples:
   "demorou muito"). Com UM modelo marcado e a caixa com `data-ia-fluxo-url` (a da usina), a pergunta vai à rota em
   fluxo e o corpo é lido em pedaços: "texto" entra no cartão ao vivo (pelo mesmo `texto()`, que escapa tudo antes), e
   o "fim" traz o JSON de sempre, que troca o cartão ao vivo pelo definitivo (as citações limpas, as OS clicáveis, as
   ações, o custo). A resposta que não vem em fluxo (a recusa, o relatório, o navegador sem leitura em pedaços) segue
   o caminho de sempre.

   18/11/2026: Busca ou Pensamento (Levi: "O botão fica no busca mas se a pessoa quiser que pense ela ativa o
   pensamento"). O modo marcado vai no JSON da pergunta (`modo`); em Busca o Claude responde direto, em Pensamento ele
   raciocina antes (demora mais). O pé do cartão diz quando a resposta foi com pensamento. */
(function () {
  'use strict';
  // [{pergunta, resposta}] de cada caixa (a da usina e a da carteira podem estar em telas diferentes; cada uma a dela)
  function hist(raiz) { return raiz._iaHist || (raiz._iaHist = []); }

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c];
    });
  }
  function num(v, casas) {
    return Number(v || 0).toLocaleString('pt-BR', {minimumFractionDigits: casas || 0, maximumFractionDigits: casas || 0});
  }
  // a tabela do Markdown ("| a | b |", a linha "|---|" e as linhas): a da carteira lista as usinas (16/11/2026)
  function celulas(l) { return l.replace(/^\|/, '').replace(/\|$/, '').split('|').map(function (c) { return c.trim(); }); }
  function tabela(cab, corpo) {
    // a coluna de número inteira à direita, com o cabeçalho: número (com %, h, d...), o "—" de sem dado e o "*" de nota
    var num = /^[-−]?[\d.,]+\s*(%|h|d|dias|MWp|kWh|MWh)?\*?$/, vazio = /^(—|-|)$/;
    var colNum = cab.map(function (_c, i) {
      var vs = corpo.map(function (l) { return l[i] == null ? '' : l[i]; });
      return vs.some(function (v) { return num.test(v); }) && vs.every(function (v) { return num.test(v) || vazio.test(v); });
    });
    var cl = function (i) { return colNum[i] ? ' class="ia-tab-num"' : ''; };
    return '<div class="ia-tab-rola"><table class="ia-tab"><thead><tr>' + cab.map(function (c, i) { return '<th' + cl(i) + '>' + c + '</th>'; }).join('') +
      '</tr></thead><tbody>' + corpo.map(function (l) {
        return '<tr>' + cab.map(function (_c, i) { return '<td' + cl(i) + '>' + (l[i] == null ? '' : l[i]) + '</td>'; }).join('') + '</tr>';
      }).join('') + '</tbody></table></div>';
  }
  // o mínimo de Markdown que as IAs escrevem: parágrafo, lista com "-" ou "*" ou "1.", tabela, **negrito** e *itálico*
  function texto(md, mapaOs, raiz, usinas, citas, cliente, numero) {
    var linhas = esc(md).split(/\r?\n/), out = [], lista = null;
    function fecha() { if (lista) { out.push('</' + lista + '>'); lista = null; } }
    for (var i = 0; i < linhas.length; i++) {
      var l = linhas[i], t = l.trim();
      if (t.charAt(0) === '|' && i + 1 < linhas.length && /^\|?\s*:?-{2,}/.test(linhas[i + 1].trim())) {
        fecha();
        var cab = celulas(t), corpo = [];
        for (i += 2; i < linhas.length && linhas[i].trim().charAt(0) === '|'; i++) corpo.push(celulas(linhas[i].trim()));
        i--;
        out.push(tabela(cab, corpo));
        continue;
      }
      var m = t.match(/^([-*•]|\d+[.)])\s+(.*)$/);
      if (m) {
        var tipo = /\d/.test(m[1]) ? 'ol' : 'ul';
        if (lista !== tipo) { fecha(); out.push('<' + tipo + '>'); lista = tipo; }
        out.push('<li>' + m[2] + '</li>');
      } else if (!t) { fecha(); }
      else { fecha(); out.push('<p>' + t.replace(/^#+\s*/, '') + '</p>'); }
    }
    fecha();
    var h = out.join('').replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/(^|[^*\w])\*([^*\s][^*]*?)\*(?!\*)/g, '$1<em>$2</em>');
    // as citações: "(§2, §8)" vira a etiqueta "§2 · §8"
    h = h.replace(/\((§\d+(?:,\s*§\d+)*)\)/g, function (_t, g) {
      return '<span class="ia-cita" title="Seção do dossiê">' + g.split(/,\s*/).join(' · ') + '</span>';
    });
    // as citações do contrato (30/11/2026, a Nexus IA dos contratos): "(cl. 5.4, p. 19)", "(CLIENTE-USINA1, cl. 7.3, p. 12)" e
    // "(Anexo III, item 3.2, p. 41)" viram a mesma etiqueta, com a cláusula e a página
    // e, com o PDF ligado pelo servidor (r.citacoes, 01/12/2026), a etiqueta vira o botão que abre o contrato à esquerda,
    // na página, com o trecho marcado (contratos-ia.js ouve o evento "nexus:contrato-cita")
    // as citações vêm na ordem do texto: o mesmo rótulo duas vezes (duas linhas da mesma tabela) leva cada uma o seu trecho
    var porRotulo = {};
    (citas || []).forEach(function (c) { (porRotulo[esc(c.rotulo)] = porRotulo[esc(c.rotulo)] || []).push(c); });
    h = h.replace(/\(((?:[A-Z0-9][\w-]*, )?(?:cl\.|Cl\.|Anexo|Considerando)[^()<>]{0,90}?p\. ?\d+[^()<>]{0,40})\)/g, function (_t, g) {
      var fila = porRotulo[g], c = fila && (fila.length > 1 ? fila.shift() : fila[0]);
      if (!c) return '<span class="ia-cita" title="Cláusula e página do contrato">' + g + '</span>';
      var dados = ' data-ia-cita data-cliente="' + esc(cliente || '') + '" data-doc="' + esc(c.doc) + '" data-pagina="' + c.pagina +
        '" data-trecho="' + esc(c.trecho || '') + '" data-rotulo="' + g + '"';
      if (numero) {
        // o chat dos contratos (01/12/2026, o mockup aprovado): o número pequeno no texto; a fonte por extenso vai no pé
        return '<button type="button" class="ia-cita-n" title="' + g + ': ver no contrato, com o trecho marcado"' + dados + '>' +
          numero(c) + '</button>';
      }
      return '<button type="button" class="ia-cita ia-cita--abre" title="Ver no contrato: página ' + c.pagina + ', com o trecho marcado"' +
        ' data-ia-cita data-cliente="' + esc(cliente || '') + '" data-doc="' + esc(c.doc) + '" data-pagina="' + c.pagina +
        '" data-trecho="' + esc(c.trecho || '') + '"><i class="ph ph-file-pdf" aria-hidden="true"></i> ' + g + '</button>';
    });
    // as OS do dossiê viram link (o número sozinho, de 4 a 6 dígitos, que o mapa conhece)
    if (mapaOs) {
      h = h.replace(/(^|[^\d.,#])(\d{4,6})(?![\d]|[.,]\d)/g, function (t, antes, n) {
        var tipo = mapaOs[n];
        if (!tipo) return t;
        if (tipo === 'os' || tipo === 'religamento') {
          return antes + '<button type="button" class="ia-os" data-ia-os="' + n + '" title="Abrir o card da OS ' + n + '">' + n + '</button>';
        }
        var de = tipo === 'chamado' ? '?de=garantias' : (tipo === 'performance' ? '?de=performance' : '');
        return antes + '<a class="ia-os ia-os--raiox" href="' + esc(nexusRota('/t/engenharia/equipe/os/')) + n + de +
          '" target="_blank" rel="noopener" title="Raio X da OS ' + n + ' (abre em outra aba)">' + n + '</a>';
      });
    }
    return linkUsinas(h, usinas);
  }
  // as usinas da resposta da carteira viram link do prontuário (noutra aba: a conversa fica): só fora de outro link e
  // de botão, pelo nome inteiro ("Colíder 1" não pega "Colíder 10")
  function linkUsinas(h, usinas) {
    var nomes = Object.keys(usinas || {});
    if (!nomes.length) return h;
    var url = {};
    nomes.forEach(function (n) { url[esc(n).toLowerCase()] = usinas[n]; });
    var alt = nomes.map(function (n) { return esc(n).replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); })
      .sort(function (a, b) { return b.length - a.length; }).join('|');
    var rx = new RegExp('(^|[^\\wÀ-ÿ])(' + alt + ')(?![\\wÀ-ÿ])', 'gi'), dentro = 0;
    return h.split(/(<[^>]+>)/).map(function (p) {
      if (p.charAt(0) === '<') {
        if (/^<(a|button)\b/i.test(p)) dentro++;
        else if (/^<\/(a|button)>/i.test(p)) dentro = Math.max(0, dentro - 1);
        return p;
      }
      if (dentro) return p;
      return p.replace(rx, function (tudo, antes, nome) {
        var u = url[nome.toLowerCase()];
        return u ? antes + '<a class="ia-usina" href="' + esc(u) + '" target="_blank" rel="noopener" title="Abrir o prontuário (noutra aba)">' + nome + '</a>' : tudo;
      });
    }).join('');
  }
  // o "Criar OS" da ação, à esquerda da caixa de entrada, para o setor que recebe OS (Engenharia, Performance): o
  // mesmo Criar OS do prontuário (a janela do OS Creator por cima; fora do prontuário, o OS Creator noutra aba)
  var criarOsMapa = null;
  function semAcento(s) { return String(s || '').normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim(); }
  function criarOs(setor) {
    if (criarOsMapa === null) {
      var el = document.querySelector('[data-ia-criar-os]');
      try { criarOsMapa = el ? JSON.parse(el.textContent) : {}; } catch (e) { criarOsMapa = {}; }
    }
    var c = criarOsMapa[semAcento(setor)];
    if (!c) return '';
    return '<a class="gc-btn gc-btn--ui gc-btn--contorno" data-pu-criar="' + esc(c.url) + '" href="' + esc(nexusRota(c.url)) +
      '" target="_blank" rel="noopener"><i class="ph ph-plus" aria-hidden="true"></i> Criar ' + esc(c.rot) + '</a>';
  }
  function acoes(r, ri) {
    if (!r.acoes || !r.acoes.length) return '';
    return '<div class="ia-acoes"><p class="ia-acoes-t">Pedir a outro setor</p>' + r.acoes.map(function (a, i) {
      return '<div class="ia-acao" data-ia-acao="' + ri + '-' + i + '"><span class="ia-acao-setor">' + esc(a.setor) + '</span>' +
        '<span class="ia-acao-txt">' + esc(a.acao) + (a.os ? ' <span class="mudo">· OS ' + a.os + '</span>' : '') + '</span>' +
        '<span class="ia-acao-botoes">' + criarOs(a.setor) +
        '<button type="button" class="gc-btn gc-btn--ui gc-btn--contorno" data-ia-pedir><i class="ph ph-tray-arrow-down" aria-hidden="true"></i> Mandar para a caixa de entrada</button></span></div>';
    }).join('') + '</div>';
  }
  function cartao(r, ri, raiz) {
    var cab = '<div class="ia-r-cab"><b>' + esc(r.rotulo) + '</b><span class="mudo">' + esc(r.provedor) + '</span></div>';
    if (!r.ok) {
      return '<article class="ia-r ia-r--erro">' + cab + '<p class="ia-r-erro" role="alert">' + esc(r.erro || 'Sem resposta.') + '</p>' +
        (r.ms ? '<p class="ia-r-pe mudo">' + num(r.ms / 1000, 1) + ' s</p>' : '') + '</article>';
    }
    var n = r.numeros || {n: 0, no_dossie: 0, fora: []};
    var conf = n.n ? '<span class="ia-num ia-num--' + (n.fora.length ? 'alerta' : 'ok') + '" title="' +
      (n.fora.length ? 'Fora do dossiê (cálculo da IA ou invenção): ' + esc(n.fora.join(', ')) : 'Todos os números da resposta estão no dossiê') +
      '">' + n.no_dossie + ' de ' + n.n + ' números no dossiê</span>' : '';
    var custo = 'US$ ' + num(r.custo_usd, 4) + (r.preco_oficial ? '' : ' (ref.)');
    var chat = !!(raiz && raiz.hasAttribute && raiz.hasAttribute('data-ia-chat')), fontes = [], porFonte = {};
    function numero(c) {
      var k = c.doc + '|' + c.pagina + '|' + (c.trecho || '');
      if (!porFonte[k]) { fontes.push(c); porFonte[k] = fontes.length; }
      return porFonte[k];
    }
    var corpo = texto(r.texto, r.os, raiz, r.usinas, r.citacoes, r.cliente, chat && (r.citacoes || []).length ? numero : null);
    var pe = fontes.length ? '<div class="ia-fontes"><span class="ia-fontes-t">Fontes</span>' + fontes.map(function (c, i) {
      var onde = String(c.rotulo || '').replace(/,?\s*p\.\s*\d+.*$/, '');
      return '<button type="button" class="ia-fonte" data-ia-cita data-cliente="' + esc(r.cliente || '') + '" data-doc="' + esc(c.doc) +
        '" data-pagina="' + c.pagina + '" data-trecho="' + esc(c.trecho || '') + '" data-rotulo="' + esc(c.rotulo || '') +
        '" title="Ver no contrato, com o trecho marcado">' +
        '<i class="ph ph-file-pdf" aria-hidden="true"></i> ' + (i + 1) + ' · p. ' + c.pagina + (onde ? ', ' + esc(onde) : '') + '</button>';
    }).join('') + '</div>' : '';
    // a tabela da resposta baixa para o Excel (o CSV com ";" e BOM, que o Excel em português abre em colunas)
    var csv = corpo.indexOf('<table') >= 0 ? '<button type="button" class="gc-btn gc-btn--ui gc-btn--contorno ia-csv" data-ia-csv>' +
      '<i class="ph ph-microsoft-excel-logo" aria-hidden="true"></i> Baixar a tabela (Excel)</button>' : '';
    return '<article class="ia-r">' + cab + (r.troca ? '<p class="ia-r-troca">' + esc(r.troca) + '</p>' : '') +
      '<div class="ia-r-texto">' + corpo + '</div>' + pe + acoes(r, ri) +
      (r.parou ? '<p class="ia-r-aviso">A resposta foi cortada (' + esc(r.parou) + ').</p>' : '') +
      '<p class="ia-r-pe">' + conf + '<span class="mudo">' + (r.sem_ia
        // a pergunta sugerida da carteira, contada pelo Nexus (16/11/2026: na hora e certa, sem IA)
        ? 'Contado pelo Nexus com o dado de agora, sem IA · ' + num(r.ms / 1000, 1) + ' s'
        // o tempo inteiro, do Perguntar até a resposta, com o da IA entre parênteses (29/11/2026, Levi: "Tá dizendo aí
        // que a IA demorou 4 segundos para responder, só que na verdade demorou uns 40"): a diferença é o Nexus montando
        // o dossiê da usina
        : ((r.total_ms && r.total_ms - r.ms > 1500) ? num(r.total_ms / 1000, 0) + ' s no total (' + num(r.ms / 1000, 1) + ' s da IA)'
                                                     : num(r.ms / 1000, 1) + ' s') +
          ' · ' + num(r.entrada + (r.cache_lido || 0)) + ' → ' + num(r.saida) + ' tokens · ' + custo +
          (r.modo === 'pensamento' ? ' · com pensamento' : '')) +
      '</span>' + csv + '</p></article>';
  }

  // o relatório: o PDF do prontuário, baixado sozinho (sem a IA)
  function relatorio(caixa, rel) {
    caixa.innerHTML = '<article class="ia-r"><div class="ia-r-cab"><b>Relatório da usina</b><span class="mudo">o PDF do prontuário</span></div>' +
      '<p class="ia-rel-txt">' + esc(rel.mes) + ' · ' + esc(rel.temas.join(', ')) + '</p>' +
      (rel.aviso ? '<p class="ia-r-aviso">' + esc(rel.aviso) + '</p>' : '') +
      '<p class="ia-rel-estado mudo" data-ia-rel-estado>Gerando o PDF…</p></article>';
    var estado = caixa.querySelector('[data-ia-rel-estado]');
    fetch(rel.url, {credentials: 'same-origin'}).then(function (r) {
      if (!r.ok) throw new Error(r.status === 404 ? 'o relatório em PDF só existe para usina mobilizada' : 'HTTP ' + r.status);
      var nome = 'Relatório.pdf', cd = r.headers.get('Content-Disposition') || '', m = cd.match(/filename\*=UTF-8''([^;]+)/);
      if (m) { try { nome = decodeURIComponent(m[1]); } catch (e) { /* fica o nome padrão */ } }
      return r.blob().then(function (b) { return {b: b, nome: nome}; });
    }).then(function (x) {
      var url = URL.createObjectURL(x.b), a = document.createElement('a');
      a.href = url; a.download = x.nome; document.body.appendChild(a); a.click(); a.remove();
      estado.innerHTML = 'Baixado: ' + esc(x.nome) + ' · <a href="' + esc(rel.url) + '">baixar de novo</a>';
      setTimeout(function () { URL.revokeObjectURL(url); }, 60000);
    }).catch(function (e) {
      estado.className = 'ia-r-erro';
      estado.textContent = 'Não baixou: ' + e.message + '.';
    });
  }

  // o corpo em fluxo: "data: {json}" e uma linha em branco por evento. Cada evento vai ao `aoEvento`; a promessa
  // resolve com o "fim" (o JSON de sempre), ou com o erro quando o corpo acaba sem ele (a conexão caiu no meio)
  function lerFluxo(r, aoEvento) {
    var leitor = r.body.getReader(), dec = new TextDecoder('utf-8'), resto = '', fim = null;
    function passo() {
      return leitor.read().then(function (x) {
        resto += dec.decode(x.value || new Uint8Array(0), {stream: !x.done});
        var partes = resto.split('\n\n');
        resto = partes.pop();
        partes.forEach(function (p) {
          if (p.indexOf('data: ') !== 0) return;
          var e;
          try { e = JSON.parse(p.slice(6)); } catch (err) { return; }
          if (e.t === 'fim') fim = e; else aoEvento(e);
        });
        if (x.done) return fim || {ok: false, erro: 'A resposta parou no meio: pergunte de novo.'};
        return passo();
      });
    }
    return passo();
  }

  function rolar(raiz) {
    var sc = raiz.closest && raiz.closest('[data-ia-rolo]');
    if (sc) sc.scrollTop = sc.scrollHeight;
  }
  var respostas = {};          // as respostas de cada pergunta, para a demanda achar a ação e o texto
  var seq = 0;
  function enviar(raiz, pergunta) {
    var marcados = Array.prototype.map.call(raiz.querySelectorAll('[data-ia-modelo]:checked'), function (c) { return c.value; });
    var conversa = raiz.querySelector('[data-ia-conversa]'), campo = raiz.querySelector('[data-ia-pergunta]');
    var botao = raiz.querySelector('[data-ia-enviar]');
    pergunta = String(pergunta || '').trim();
    if (!pergunta) { campo.focus(); return; }
    var vazio = raiz.querySelector('[data-ia-vazio]');
    if (vazio) vazio.remove();
    var id = ++seq;
    var turno = document.createElement('section');
    turno.className = 'ia-turno';
    turno.setAttribute('data-ia-turno', id);
    turno.innerHTML = '<p class="ia-pergunta">' + esc(pergunta) + '</p>' +
      (marcados.length ? '<div class="ia-respostas ia-respostas--' + Math.min(marcados.length, 3) + '"><p class="ia-lendo mudo">Lendo o dossiê e perguntando a ' +
        marcados.length + (marcados.length === 1 ? ' modelo' : ' modelos') + '…</p></div>'
        : '<p class="ia-r-erro" role="alert">Marque ao menos um modelo.</p>');
    // a mais nova em cima, logo abaixo da caixa (a caixa fica na tela, sem janela: 16/11/2026); no chat dos contratos
    // (data-ia-chat, 01/12/2026), embaixo, como toda conversa, com a caixa de texto presa no pé
    if (raiz.hasAttribute('data-ia-chat')) {
      conversa.appendChild(turno);
      var lendo0 = turno.querySelector('.ia-lendo');
      if (lendo0) lendo0.innerHTML = '<span class="ia-digita"><i></i><i></i><i></i></span> ' + esc(raiz.getAttribute('data-ia-lendo') || 'Lendo');
      rolar(raiz);
    } else {
      conversa.insertBefore(turno, conversa.firstChild);
    }
    var limpar = raiz.querySelector('[data-ia-limpar]');
    if (limpar) limpar.hidden = false;
    if (!marcados.length) return;
    campo.value = '';
    botao.disabled = true;
    // o relógio da espera (16/11/2026, Levi: "e a demora pai"): a IA grátis leva de 15 s a mais de 1 min; os segundos
    // correndo dizem que está trabalhando
    var lendo = turno.querySelector('.ia-lendo'), t0 = Date.now();
    var base = lendo ? lendo.textContent.replace(/…$/, '') : '';
    if (raiz.hasAttribute('data-ia-chat')) lendo = null;
    // o texto ao vivo: um modelo só, a caixa com a rota em fluxo e o navegador que lê o corpo em pedaços
    var marcadoModo = raiz.querySelector('[data-ia-modo]:checked'), modo = marcadoModo ? marcadoModo.value : 'busca';
    var fluxoUrl = raiz.getAttribute('data-ia-fluxo-url');
    var aoVivo = !!(fluxoUrl && marcados.length === 1 && window.ReadableStream && window.TextDecoder);
    var relogio = lendo ? setInterval(function () {
      var s = Math.round((Date.now() - t0) / 1000);
      if (s >= 2) lendo.textContent = base + '… ' + s + ' s' + (s >= 20 && !aoVivo ? ' (a IA grátis pode levar até 1 minuto)' : '');
    }, 1000) : null;
    // o cartão ao vivo: nasce no primeiro trecho, com o cabeçalho do modelo marcado (o mesmo do cartão definitivo,
    // para a troca no fim não empurrar o texto). O redesenho é por tempo (a cada 60 ms), e não por quadro: com a aba
    // em segundo plano o navegador para os quadros, e o texto só apareceria no fim
    var vivo = null, escrito = '', pintar = 0;
    function aviso(t) { base = t; if (lendo && lendo.isConnected) lendo.textContent = t + '…'; }
    function evento(e) {
      if (e.t === 'inicio') { aviso('Dossiê lido, perguntando à IA'); return; }
      if (e.t === 'pensando') { aviso('A IA está pensando'); return; }
      if (e.t !== 'texto') return;
      escrito += e.d || '';
      if (!vivo) {
        if (relogio) { clearInterval(relogio); relogio = null; }
        var caixa = turno.querySelector('.ia-respostas'), marcado = raiz.querySelector('[data-ia-modelo]:checked');
        var rotulo = marcado && marcado.closest('label'), nome = rotulo && rotulo.querySelector('.ia-modelo-nome');
        var prov = rotulo && rotulo.querySelector('.ia-modelo-prov');
        caixa.innerHTML = '<article class="ia-r ia-r--vivo"><div class="ia-r-cab"><b>' + esc(nome ? nome.textContent : 'Nexus IA') +
          '</b><span class="mudo">' + esc(prov ? prov.textContent : '') + '</span></div><div class="ia-r-texto" data-ia-vivo></div>' +
          '<p class="ia-r-pe"><span class="mudo">Escrevendo…</span></p></article>';
        vivo = caixa.querySelector('[data-ia-vivo]');
      }
      if (pintar) return;
      pintar = setTimeout(function () {
        pintar = 0;
        // o marcador de lista que acabou de chegar sozinho ("- ") espera o texto dele para aparecer
        if (vivo && vivo.isConnected) vivo.innerHTML = texto(escrito.replace(/\n\s*[-*•]\s*$/, ''), null, '', null);
      }, 60);
    }
    fetch(aoVivo ? fluxoUrl : raiz.getAttribute('data-ia-url'), {
      method: 'POST', credentials: 'same-origin',
      headers: {'Content-Type': 'application/json', 'Accept': aoVivo ? 'text/event-stream, application/json' : 'application/json'},
      body: JSON.stringify({pergunta: pergunta, modelos: marcados, historico: hist(raiz), modo: modo})
    }).then(function (r) {
      if (aoVivo && r.body && (r.headers.get('Content-Type') || '').indexOf('text/event-stream') === 0) return lerFluxo(r, evento);
      return r.json().catch(function () { return {ok: false, erro: 'Resposta inesperada (' + r.status + ').'}; });
    }).then(function (j) {
      vivo = null;
      if (pintar) { clearTimeout(pintar); pintar = 0; }
      var caixa = turno.querySelector('.ia-respostas');
      if (!j.ok) { caixa.innerHTML = '<p class="ia-r-erro" role="alert">' + esc(j.erro || 'Não respondeu.') + '</p>'; return; }
      if (j.relatorio) { caixa.className = 'ia-respostas'; relatorio(caixa, j.relatorio); return; }
      var total = Date.now() - t0;
      j.respostas.forEach(function (r) { r.total_ms = total; });
      respostas[id] = {pergunta: pergunta, lista: j.respostas};
      caixa.innerHTML = j.respostas.map(function (r, ri) { return cartao(r, id + '-' + ri, raiz); }).join('');
      rolar(raiz);
      // o relatório do tema da conversa, para baixar (o PDF do prontuário só com aquele tema)
      if ((j.relatorios || []).length) {
        caixa.insertAdjacentHTML('afterend', '<div class="ia-rel-ofertas">' + j.relatorios.map(function (r) {
          return '<a class="gc-btn gc-btn--ui gc-btn--contorno ia-rel-oferta" href="' + esc(r.url) + '" download>' +
            '<i class="ph ph-file-pdf" aria-hidden="true"></i> Baixar relatório de ' + esc((r.temas[0] || '').toLowerCase()) +
            ' <span class="mudo">(' + esc(String(r.mes || '').toLowerCase()) + ')</span></a>';
        }).join('') + '</div>');
      }
      var primeira = j.respostas.filter(function (r) { return r.ok; })[0];
      if (primeira) raiz._iaHist = hist(raiz).concat([{pergunta: pergunta, resposta: primeira.texto}]).slice(-3);
      var g = raiz.querySelector('[data-ia-gasto]');
      if (g && j.gasto != null) g.textContent = 'US$ ' + num(j.gasto, 2);
    }).catch(function () {
      turno.querySelector('.ia-respostas').innerHTML = '<p class="ia-r-erro" role="alert">Sem conexão com o Nexus.</p>';
    }).then(function () { if (relogio) clearInterval(relogio); botao.disabled = false; campo.focus(); });
  }

  // a Nova demanda da ação, ali mesmo: a pessoa, o tema, o título e o texto já preenchidos (quem envia é a pessoa)
  function setores(raiz) {
    var el = raiz.querySelector('[data-ia-setores]');
    try { return el ? JSON.parse(el.textContent) : []; } catch (e) { return []; }
  }
  function formDemanda(raiz, linha) {
    var chave = linha.getAttribute('data-ia-acao').split('-');
    var turnoId = chave[0], ri = +chave[1], ai = +chave[2];
    var ctx = respostas[turnoId], r = ctx && ctx.lista[ri], a = r && r.acoes[ai];
    if (!a) return;
    var s = setores(raiz).filter(function (x) { return x.nome === a.setor; })[0];
    var caixa = linha.querySelector('.ia-demanda');
    if (caixa) { caixa.remove(); return; }
    caixa = document.createElement('form');
    caixa.className = 'ia-demanda';
    caixa.setAttribute('data-ia-demanda', '');
    if (!s || !s.pessoas.length || !s.temas.length) {
      // o que falta para a demanda sair (a regra da Nova demanda: uma pessoa do setor e um tema dele)
      var falta = !s ? 'O setor ' + esc(a.setor) + ' não está no cadastro agora.'
        : !s.temas.length ? esc(a.setor) + ' ainda não tem tema de demanda: o setor cria em Caixa de entrada › Temas do setor, e aí o pedido sai daqui.'
        : 'Não li as pessoas de ' + esc(a.setor) + ' agora (os nomes vêm do Fracttal).';
      caixa.innerHTML = '<p class="ia-demanda-falta">' + falta + '</p>';
      linha.appendChild(caixa);
      return;
    }
    var desc = a.acao + '\n\nSugerido pelo Nexus IA, a partir da pergunta: “' + ctx.pergunta + '”.';
    caixa.innerHTML =
      '<input type="hidden" name="para_setor_id" value="' + s.setor_id + '"><input type="hidden" name="os" value="' + (a.os || '') + '">' +
      // as usinas da ação da carteira (o servidor confere na lista); na da usina, a rota põe a usina do prontuário
      '<input type="hidden" name="usinas" value="' + esc((a.usinas_ids || []).join(',')) + '">' +
      '<input type="hidden" name="novo_id" value="d' + Date.now().toString(36) + Math.random().toString(36).slice(2, 8) + '">' +
      '<label>Para<select class="gc-campo" name="para_hmac" required>' + s.pessoas.map(function (p) { return '<option value="' + esc(p.hmac) + '">' + esc(p.nome) + '</option>'; }).join('') + '</select></label>' +
      '<label>Tema<select class="gc-campo" name="tema_id" required>' + s.temas.map(function (t) { return '<option value="' + esc(t.tema_id) + '">' + esc(t.nome) + ' · ' + t.prazo + ' dias úteis</option>'; }).join('') + '</select></label>' +
      '<label class="ia-demanda-larga">Título<input class="gc-campo" name="titulo" maxlength="120" required value="' + esc(a.acao) + '"></label>' +
      '<label class="ia-demanda-larga">Descrição<textarea class="gc-campo" name="descricao" rows="3" maxlength="4000" required>' + esc(desc) + '</textarea></label>' +
      (a.os ? '<p class="ia-demanda-larga mudo">Vai com a OS ' + a.os + ' atrelada.</p>' : '') +
      '<p class="ia-demanda-pe"><button type="button" class="gc-btn gc-btn--ui gc-btn--fantasma" data-ia-pedir>Cancelar</button>' +
      '<button type="submit" class="gc-btn gc-btn--ui gc-btn--primario"><i class="ph ph-paper-plane-tilt" aria-hidden="true"></i> Enviar para ' + esc(a.setor) + '</button></p>' +
      '<p class="ia-demanda-msg" data-ia-demanda-msg role="status" hidden></p>';
    linha.appendChild(caixa);
    caixa.querySelector('select').focus();
  }
  function enviarDemanda(raiz, form) {
    var dados = {};
    new FormData(form).forEach(function (v, k) { dados[k] = v; });
    var msg = form.querySelector('[data-ia-demanda-msg]'), bt = form.querySelector('button[type="submit"]');
    bt.disabled = true;
    fetch(raiz.getAttribute('data-ia-demanda-url'), {
      method: 'POST', credentials: 'same-origin', body: JSON.stringify(dados),
      headers: {'Content-Type': 'application/json', 'Accept': 'application/json'}
    }).then(function (r) { return r.json().catch(function () { return {ok: false, erro: 'Resposta inesperada (' + r.status + ').'}; }); })
      .then(function (j) {
        if (j.ok) {
          var linha = form.closest('.ia-acao');
          form.remove();
          var b = linha.querySelector('[data-ia-pedir]');
          if (b) b.outerHTML = '<span class="ia-acao-feita"><i class="ph ph-check" aria-hidden="true"></i> Enviada</span>';
          linha.insertAdjacentHTML('beforeend', '<p class="ia-demanda-ok">' + esc(j.aviso) + '</p>');
          return;
        }
        bt.disabled = false; msg.hidden = false; msg.className = 'ia-r-erro'; msg.textContent = j.erro || 'Não foi enviada.';
      })
      .catch(function () { bt.disabled = false; msg.hidden = false; msg.className = 'ia-r-erro'; msg.textContent = 'Sem conexão: nada foi enviado.'; });
  }

  // o card da OS por cima: a janela do chat fecha guardando a conversa e volta quando o card fecha
  function abrirOs(n) {
    if (!window.NexusOsCard) return;
    var jan = document.getElementById('pu-jan');
    var volta = function () { if (jan) { delete jan.dataset.manter; if (!jan.open) jan.showModal(); } };
    if (jan && jan.open) { jan.dataset.manter = '1'; jan.close(); }
    window.NexusOsCard.abrirFolio(String(n), {status: '', aoFechar: volta});
  }

  document.addEventListener('submit', function (ev) {
    var f = ev.target.closest && ev.target.closest('[data-ia-form]');
    var d = ev.target.closest && ev.target.closest('[data-ia-demanda]');
    if (!f && !d) return;
    ev.preventDefault();
    var raiz = (f || d).closest('[data-ia]');
    if (d) { enviarDemanda(raiz, d); return; }
    enviar(raiz, raiz.querySelector('[data-ia-pergunta]').value);
  });
  // o dossiê da usina montado enquanto a pessoa escreve (29/11/2026, Levi: "Por que o Next está demorando tanto para
  // montar o dossiê? Sendo que já era para ele vir montado"): ao entrar na caixa de texto, o Nexus deixa prontas as
  // fontes que o dossiê lê (`dossie.md?aquecer=1`, sem o texto), e a pergunta monta o dela sem esperar o banco. De novo
  // enquanto ela digita, no máximo uma vez por minuto por caixa (as leituras de 1 min das outras telas, como as decisões
  // da Segurança, vencem numa pergunta longa); a da carteira não tem o endereço (não há uma usina)
  var AQUECER_DE_NOVO_MS = 60000;
  function aquecerDossie(ev) {
    var c = ev.target;
    if (!c.matches || !c.matches('[data-ia-pergunta]')) return;
    var raiz = c.closest('[data-ia]'), url = raiz && raiz.getAttribute('data-ia-dossie-url');
    if (!url || Date.now() - (raiz._aquecidoEm || 0) < AQUECER_DE_NOVO_MS) return;
    raiz._aquecidoEm = Date.now();
    fetch(url, {credentials: 'same-origin'}).catch(function () { /* só aquece */ });
  }
  document.addEventListener('focusin', aquecerDossie);
  document.addEventListener('input', aquecerDossie);
  document.addEventListener('keydown', function (ev) {
    var c = ev.target;
    if (!c.matches || !c.matches('[data-ia-pergunta]') || ev.key !== 'Enter' || ev.shiftKey || ev.isComposing) return;
    ev.preventDefault();
    var raiz = c.closest('[data-ia]');
    if (!raiz.querySelector('[data-ia-enviar]').disabled) enviar(raiz, c.value);
  });
  // a tabela da resposta para o Excel: o CSV com ";" e o BOM (o Excel em português abre em colunas, com os acentos)
  function baixarTabela(bt) {
    var t = bt.closest('.ia-r').querySelector('.ia-tab');
    if (!t) return;
    var linhas = Array.prototype.map.call(t.rows, function (tr) {
      return Array.prototype.map.call(tr.cells, function (c) {
        var v = c.textContent.replace(/\s+/g, ' ').trim();
        return /[;"\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v;
      }).join(';');
    });
    var url = URL.createObjectURL(new Blob(['\ufeff' + linhas.join('\r\n')], {type: 'text/csv;charset=utf-8'}));
    var a = document.createElement('a'), d = new Date();
    a.href = url;
    a.download = 'nexus-ia-' + d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0') + '.csv';
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 60000);
  }
  document.addEventListener('click', function (ev) {
    var cita = ev.target.closest('[data-ia-cita]');
    if (cita) {
      document.dispatchEvent(new CustomEvent('nexus:contrato-cita', {detail: {cliente: cita.getAttribute('data-cliente'),
        doc: cita.getAttribute('data-doc'), pagina: +cita.getAttribute('data-pagina'), trecho: cita.getAttribute('data-trecho'),
        rotulo: cita.getAttribute('data-rotulo') || cita.textContent.trim()}}));
      return;
    }
    var os = ev.target.closest('[data-ia-os]');
    if (os) { abrirOs(os.getAttribute('data-ia-os')); return; }
    var csv = ev.target.closest('[data-ia-csv]');
    if (csv) { baixarTabela(csv); return; }
    var lp = ev.target.closest('[data-ia-limpar]');
    if (lp) {
      var r = lp.closest('[data-ia]');
      r.querySelector('[data-ia-conversa]').innerHTML = '';
      r._iaHist = [];
      lp.hidden = true;
      r.querySelector('[data-ia-pergunta]').focus();
      return;
    }
    var p = ev.target.closest('[data-ia-pedir]');
    if (p) { formDemanda(p.closest('[data-ia]'), p.closest('[data-ia-acao]')); return; }
    var s = ev.target.closest('[data-ia-sugestao]');
    if (!s) return;
    var raiz = s.closest('[data-ia]');
    if (raiz.querySelector('[data-ia-enviar]').disabled) return;
    enviar(raiz, s.textContent);
  });
})();
