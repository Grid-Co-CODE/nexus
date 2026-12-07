/* Performance > ETMs em casos (03/12/2026): a gaveta do caso, as janelas, o arrastar e o Apontar, no desenho aprovado em
   docs/mockups/etm-casos.html (Levi: "conseguir mover de uma para outra [...] A ideia mesmo é ficar bem direto").

   Duas partes. As funções PURAS (a regra de soltar, os avisos, o desenho da gaveta e da linha do tempo em texto HTML)
   carregam no node sem `document`, e os testes as chamam com o JSON de verdade da rota. A parte da PÁGINA só liga com a
   página presente. Todo texto que vem do servidor entra pelo `esc()` (ou pelo `textContent`): o texto de quem apontou e o
   dos comentários são de qualquer pessoa. */
(function (raiz) {
  "use strict";

  var AVISO_CONFIRME = "Primeiro confirme o problema: solte o cartão no Aberto.";
  var AVISO_SUGERIDO = "O Sugerido é a entrada do robô e de quem aponta: o caso confirmado não volta para lá.";
  var AVISO_RESOLVIDO = "O caso resolvido volta pelo Aberto: soltar lá reabre, com um ciclo novo.";
  var AVISO_DESCARTADO = "O caso descartado não está no quadro.";

  /* O que soltar o cartão da coluna `de` na coluna `para` faz. É a MESMA regra de `fluxo.mover_para` (Python): a página
     avisa na hora, o servidor refaz a conta ao gravar. Mudou aqui, muda lá; o teste compara as 25 combinações. */
  function moverPara(de, para) {
    if (de === para) return { acao: null, aviso: "" };
    if (de === "des" || para === "des") return { acao: null, aviso: AVISO_DESCARTADO };
    if (de === "sug") {
      if (para === "abe") return { acao: "confirmar", aviso: "" };
      return { acao: null, aviso: AVISO_CONFIRME };
    }
    if (para === "sug") return { acao: null, aviso: AVISO_SUGERIDO };
    if (de === "res") {
      if (para === "abe") return { acao: "reabrir", aviso: "" };
      return { acao: null, aviso: AVISO_RESOLVIDO };
    }
    if (para === "res") return { acao: "resolver", aviso: "" };
    return { acao: "mover", aviso: "" };
  }

  /* Os endereços das abas antigas (Planner, Histórico, Estações em Aberto e Fechamentos saíram em 03/12/2026, spec 8): o
     favorito antigo abre em Casos, e o hash sai do endereço. */
  var HASH_VELHO = ["#planner", "#historico", "#abertas", "#fechamentos"];
  function hashVelho(h) {
    return HASH_VELHO.indexOf(String(h || "")) >= 0;
  }

  function chaveDoPar(par) {
    var chave = par.split("=")[0].replace(/\+/g, " ");
    try { chave = decodeURIComponent(chave); } catch (e) { /* chave torta: fica como veio */ }
    return chave;
  }

  /* O que vale uma vez só: a volta da OS (`releia`), o histórico do app trazido (`atualizar`) e o aviso da Nova demanda
     (`ok`, `erro`). Saem do endereço para o F5 não reler o Fracttal de novo nem repetir o aviso; os filtros, a visão e o
     caso ficam. */
  var SO_UMA_VEZ = ["releia", "atualizar", "ok", "erro"];
  function limparBusca(busca) {
    var s = String(busca || "").replace(/^\?/, "");
    if (!s) return "";
    var fica = s.split("&").filter(function (par) { return par && SO_UMA_VEZ.indexOf(chaveDoPar(par)) < 0; });
    return fica.length ? "?" + fica.join("&") : "";
  }

  /* O endereço com (ou sem) o caso aberto: depois de uma ação a página recarrega com os filtros e a visão como estavam e,
     se a ação foi na gaveta, com ela aberta de novo (`?caso=`). */
  function buscaComCaso(busca, caso) {
    var s = String(busca || "").replace(/^\?/, "");
    var fica = s ? s.split("&").filter(function (par) { return par && chaveDoPar(par) !== "caso"; }) : [];
    if (caso) fica.push("caso=" + encodeURIComponent(caso));
    return fica.length ? "?" + fica.join("&") : "";
  }

  var NOME = { sug: "Sugerido", abe: "Aberto", tra: "Em tratamento", con: "Em conferência", res: "Resolvido",
    des: "Descartado" };
  var COLUNAS = ["sug", "abe", "tra", "con", "res"];
  // quem age em cada coluna (o `fluxo.QUEM_AGE`): o subtítulo do Mover para
  var QUEM_AGE = { sug: "o analista confirma ou descarta", abe: "o analista de ETM assume", tra: "OS filhas e diagnóstico",
    con: "OS concluídas, a conferir", res: "nos últimos 30 dias" };

  var ESC = { "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&#39;" };
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return ESC[c]; });
  }

  function avisoMovido(usina, de, para) {
    return usina + ": " + (NOME[de] || de) + " → " + (NOME[para] || para);
  }

  /* O que a página faz ao soltar o cartão: o aviso (destino que não vale), a janela (o Confirmar e o Resolver pedem o que
     falta) ou o POST "mover" (o servidor também reabre, com o ciclo novo, o resolvido solto no Aberto). */
  function soltar(de, para) {
    var m = moverPara(de, para);
    if (m.acao === "confirmar" || m.acao === "resolver") return { tipo: "janela", janela: m.acao };
    if (m.acao === "mover" || m.acao === "reabrir") return { tipo: "post", dados: { acao: "mover", de: de, para: para } };
    if (m.aviso) return { tipo: "aviso", aviso: m.aviso };
    return { tipo: "nada" };
  }

  // as colunas que o Mover para da gaveta oferece: as que movem direto (entre Aberto, Em tratamento e Em conferência)
  function destinos(estado) {
    return COLUNAS.filter(function (c) { return moverPara(estado, c).acao === "mover"; });
  }

  // ── o desenho da gaveta (texto HTML, puro) ─────────────────────────────────────────────────────────────────────────
  var ORDEM_FATOS = ["Estado", "ETM", "OS", "Responsável", "Aberto há", "Resolvido em"];
  var TOM_DO_SINAL = { crit: 1, sev: 1, ale: 1, info: 1, ok: 1, des: 1 };
  /* O tom do selo do status da OS: Concluída verde, Cancelada (ou sem leitura) cinza, o resto (Em Processo, Em
     Verificação...) azul. Um só para o Fluxo da OS e a linha da OS na linha do tempo (estilo A, Levi, 06/12/2026: o mesmo
     selo e a mesma cor nos dois lugares). */
  function tomDaOs(status) {
    return status === "Concluída" ? "ok" : (status === "Cancelada" || !status) ? "des" : "info";
  }

  function tem(g, acao) { return (g.acoes || []).indexOf(acao) >= 0; }

  function botao(rotulo, attrs, classe, icone) {
    return "<button class=\"gc-btn " + (classe || "gc-btn--contorno") + "\" type=\"button\" " + attrs + ">" +
      (icone ? "<i class=\"ph " + icone + "\" aria-hidden=\"true\"></i>" : "") + esc(rotulo) + "</button>";
  }

  function link(rotulo, url, classe, icone) {
    return "<a class=\"" + classe + "\" href=\"" + esc(url) + "\">" +
      (icone ? "<i class=\"ph " + icone + "\" aria-hidden=\"true\"></i>" : "") + esc(rotulo) + "</a>";
  }

  function htmlAcoes(g, ctx) {
    var b = [], criar = g.criar_os || null;
    if (tem(g, "confirmar")) b.push(botao("Confirmar o problema", "data-acao=\"confirmar\"", "gc-btn--primario", "ph-check"));
    // o caso confirmado sem OS (ou com as OS desligadas) abre a OS pai daqui
    if (criar && criar.pai && !(g.oss || []).length) b.push(link("Abrir a OS pai", criar.pai, "gc-btn gc-btn--primario", "ph-plus"));
    if (tem(g, "ligar_os")) b.push(botao("Ligar outra OS", "data-acao=\"ligar_os\"", "", "ph-link"));
    if (tem(g, "etm")) b.push(botao("Escolher a ETM", "data-acao=\"etm\"", "", "ph-thermometer"));
    if (tem(g, "diagnostico")) b.push(botao("Diagnóstico", "data-acao=\"diagnostico\"", "", "ph-stethoscope"));
    if (tem(g, "resolver")) b.push(botao("Resolver", "data-acao=\"resolver\"", "", "ph-check-circle"));
    if (tem(g, "reabrir")) b.push(botao("Reabrir", "data-acao=\"reabrir\"", "", "ph-arrow-counter-clockwise"));
    if (tem(g, "mover")) {
      var alvos = destinos(g.estado);
      if (alvos.length) {
        b.push("<details class=\"e-mover\"><summary class=\"gc-btn gc-btn--contorno\"><i class=\"ph ph-arrows-left-right\" " +
          "aria-hidden=\"true\"></i>Mover para</summary><div class=\"e-mover-menu\">" + alvos.map(function (s) {
            return "<button type=\"button\" data-mover=\"" + s + "\"><b>" + esc(NOME[s]) + "</b><small>" + esc(QUEM_AGE[s]) +
              "</small></button>";
          }).join("") + "</div></details>");
      }
    }
    // a Nova demanda da Caixa de entrada: quem tem a pessoa do login pede (a rota da janela confere de novo)
    if (ctx && ctx.pessoa && g.demanda_usina) b.push(botao("Nova demanda", "data-demanda", "", "ph-paper-plane-tilt"));
    return b.length ? "<div class=\"e-g-acoes\">" + b.join("") + "</div>" : "";
  }

  /* ── o Fluxo da OS (rodada 4, Levi, 06/12/2026: "quero que seja recolhível, e que se chame de fluxo da OS. Todas essas
     informações aí que está mostrando são informações que já tem na parte de histórico do Fractal. Então seria mais um
     fluxo mesmo, estilo de card, seta, linha") ───────────────────────────────────────────────────────────────────────
     Cada OS pai do ciclo é um cartão, na ordem do servidor (`g.fluxo`: da mais antiga para a mais nova, a seta desce
     nessa ordem); as filhas saem da pai por uma linha. O cartão mostra só o nº, o selo do status (o da linha do tempo) e o
     título numa linha (o `title` com o inteiro): o "OS pai"/"OS filha", o de/para, os botões e o menu saíram (as ações
     foram para os três pontos das linhas de OS da linha do tempo). O cartão é um link para a página da OS: em tela larga,
     a página troca o Raio X ao lado para ela; na estreita, o link abre a página. Recolhível: o botão do título, com
     `aria-expanded` (a escolha fica no navegador; `ctx.fluxoRecolhido`). */
  function cartaoDoFluxo(o) {
    var st = o.status || "sem leitura", titulo = o.titulo || "Sem o título na cópia do Fracttal";
    return "<a class=\"e-fluxo-os\" href=\"" + esc(o.url) + "\" data-fluxo-os=\"" + esc(o.folio) + "\" title=\"" +
      esc("OS " + o.folio + " · " + titulo + " · " + st) + "\"><span class=\"e-fluxo-num\">OS " + esc(o.folio) +
      "</span><span class=\"q-st q-st--" + tomDaOs(o.status) + "\">" + esc(st) + "</span><span class=\"e-fluxo-t\">" +
      esc(titulo) + "</span></a>";
  }
  function htmlFluxo(g, ctx) {
    var oss = g.oss || [], porFolio = {};
    oss.forEach(function (o) { porFolio[o.folio] = o; });
    var ordem = (g.fluxo || []).filter(function (f) { return porFolio[f]; });
    oss.forEach(function (o) { if (ordem.indexOf(o.folio) < 0) ordem.push(o.folio); });
    var n = oss.reduce(function (s, o) { return s + 1 + (o.filhas || []).length; }, 0);
    var recolhido = !!(ctx && ctx.fluxoRecolhido);
    var corpo = n ? "<ol class=\"e-fluxo-lista\">" + ordem.map(function (f) {
      var o = porFolio[f], fs = o.filhas || [];
      return "<li class=\"e-fluxo-pai\">" + cartaoDoFluxo(o) + (fs.length ? "<ul class=\"e-fluxo-filhas\">" +
        fs.map(function (x) { return "<li>" + cartaoDoFluxo(x) + "</li>"; }).join("") + "</ul>" : "") + "</li>";
    }).join("") + "</ol>" : "<p class=\"q-nota\">Nenhuma OS no ciclo." +
      (tem(g, "confirmar") ? " Quem confirma o problema abre a OS pai ou liga uma que já existe." : "") + "</p>";
    // o botão que reabre o Raio X (quem o fechou não o vê abrir sozinho): a página mostra só em tela larga, com o painel
    // fechado e o caso com OS
    var reabrir = n ? "<button class=\"gc-btn gc-btn--contorno e-mini\" type=\"button\" data-raiox-abrir hidden>" +
      "<i class=\"ph ph-sidebar-simple\" aria-hidden=\"true\"></i>Raio X da OS</button>" : "";
    return "<section class=\"e-fluxo\"><div class=\"e-fluxo-h\"><h3><button class=\"e-fluxo-bt\" type=\"button\" " +
      "data-fluxo-recolher aria-expanded=\"" + (recolhido ? "false" : "true") + "\" aria-controls=\"e-fluxo-corpo\">" +
      "<i class=\"ph ph-caret-down\" aria-hidden=\"true\"></i>Fluxo da OS · " + n + "</button></h3>" + reabrir +
      "</div><div class=\"e-fluxo-corpo\" id=\"e-fluxo-corpo\"" + (recolhido ? " hidden" : "") + ">" + corpo +
      "</div></section>";
  }

  /* O problema (Levi, 05/12/2026: mostrava o título da OS, "Teste dos sensores...", que não é o problema). Quem age no
     caso edita no lugar: o lápis abre o campo de uma linha (até 120 caracteres, `acoes.PROBLEMA_MAX`) com Salvar e
     Cancelar; o escrito vale no lugar do derivado. O campo começa no problema que uma pessoa escreveu (`g.problema`: o
     escrito ou o de quem apontou), nunca no título da OS. */
  var PROBLEMA_MAX = 120;
  function htmlProblema(g) {
    var pode = tem(g, "problema");
    // "O que foi apontado" só quando o que aparece é o texto de quem apontou (o reaberto sem apontado mostrava o título
    // da OS com esse nome); o escrito e o derivado são "O problema"
    var titulo = g.problema && !g.problema_escrito ? "O que foi apontado" : "O problema";
    var lapis = pode ? "<button class=\"e-lapis\" type=\"button\" data-problema-editar aria-label=\"Editar o problema\" " +
      "title=\"Editar o problema\" aria-expanded=\"false\" aria-controls=\"e-problema-ed\"><i class=\"ph ph-pencil-simple\" " +
      "aria-hidden=\"true\"></i></button>" : "";
    // o título "O problema" já está em cima: o campo leva o nome no aria-label e a regra (uma linha, até 120) embaixo
    var ed = pode ? "<div class=\"e-problema-ed\" id=\"e-problema-ed\" data-problema-ed hidden><input class=\"gc-campo\" " +
      "id=\"e-problema-txt\" aria-label=\"O problema do caso\" aria-describedby=\"e-problema-ajuda\" " +
      "placeholder=\"O que está errado com a ETM\" maxlength=\"" +
      PROBLEMA_MAX + "\" autocomplete=\"off\" value=\"" + esc(g.problema || "") + "\">" +
      "<p class=\"e-msg\" role=\"status\" data-problema-msg hidden></p><div class=\"e-problema-bt\"><span class=\"e-ajuda\" " +
      "id=\"e-problema-ajuda\">Uma linha, até " + PROBLEMA_MAX + " caracteres. Vale no cartão, na lista e aqui.</span>" +
      // os dois botões num grupo que não se parte (o Salvar caía sozinho para a linha de baixo, 05/12/2026)
      "<span class=\"e-problema-acoes\">" + botao("Cancelar", "data-problema-cancelar", "gc-btn--fantasma e-mini") +
      botao("Salvar", "data-problema-salvar", "gc-btn--primario e-mini") + "</span></div></div>" : "";
    return "<div class=\"e-g-problema\"><h3>" + titulo + "</h3>" + lapis + "</div><p class=\"e-g-sinal\" data-problema-txt>" +
      esc(g.frase) + "</p>" + ed + htmlOnde(g);
  }

  /* Onde está o problema (Levi, 07/12/2026, rodada 5: "na parte de problema, vai ter o título do problema e onde está o
     problema [...] Justamente para linkar com a parte de coleta de dados"), logo embaixo do título. Quatro botões-chip
     na ordem do `dominios.CANAIS_ETM` (IPOA, GHI, Temperatura, Chuva), com `aria-pressed` e nada de <select>: mais de um
     pode (a estação toda fora marca os quatro). O clique só troca o botão; o Cancelar e o Salvar aparecem quando a
     escolha fica diferente da salva: cada Salvar é um evento no livro, que só cresce, e marcar dois canais não pode
     virar dois passos na linha do tempo. O marcado leva o visto (além da cor), para quem não distingue o verde. Quem
     edita o problema edita o onde (`g.acoes` com "onde"); os demais leem o texto. Sem nada: "não apontado", em tom
     baixo. O texto sai sempre na ordem dos botões ("IPOA · GHI"), a mesma do servidor (`onde.curto`). */
  var CANAIS = [["ipoa", "IPOA"], ["ghi", "GHI"], ["temperatura", "Temperatura"], ["chuva", "Chuva"]];
  function ordemDosCanais(lista) {
    var marcado = {};
    (lista || []).forEach(function (c) { marcado[c] = 1; });
    return CANAIS.map(function (c) { return c[0]; }).filter(function (c) { return marcado[c]; });
  }
  function textoOnde(lista) {
    var nome = {};
    CANAIS.forEach(function (c) { nome[c[0]] = c[1]; });
    return ordemDosCanais(lista).map(function (c) { return nome[c]; }).join(" · ");
  }
  function htmlOnde(g) {
    var marcados = ordemDosCanais(g.onde);
    if (!tem(g, "onde")) {
      return "<p class=\"e-onde e-onde--ler" + (marcados.length ? "" : " e-onde-nada") + "\"><span class=\"e-onde-r\">" +
        "Onde está:</span> " + (marcados.length ? "<b>" + esc(textoOnde(marcados)) + "</b>" : "não apontado") + "</p>";
    }
    var chips = CANAIS.map(function (c) {
      return "<button class=\"gc-chip e-chip\" type=\"button\" data-onde=\"" + c[0] + "\" aria-pressed=\"" +
        (marcados.indexOf(c[0]) >= 0 ? "true" : "false") + "\"><i class=\"ph ph-check e-chip-ok\" aria-hidden=\"true\">" +
        "</i>" + esc(c[1]) + "</button>";
    }).join("");
    return "<div class=\"e-onde\" data-onde-bloco><span class=\"e-onde-r\" id=\"e-onde-r\">Onde está</span>" +
      "<span class=\"e-onde-chips\" role=\"group\" aria-labelledby=\"e-onde-r\">" + chips + "</span>" +
      "<span class=\"e-onde-nada\" data-onde-nada" + (marcados.length ? " hidden" : "") + ">não apontado</span>" +
      "<span class=\"e-onde-acoes\" data-onde-acoes hidden>" + botao("Cancelar", "data-onde-cancelar", "gc-btn--fantasma e-mini") +
      botao("Salvar", "data-onde-salvar", "gc-btn--primario e-mini") + "</span>" +
      "<p class=\"e-msg\" role=\"status\" data-onde-msg hidden></p></div>";
  }
  // o corpo do POST do onde, ou o texto da recusa (a frase do servidor, que confere de novo); nenhum = limpar
  function dadosDoOnde(marcados, salvos) {
    var m = ordemDosCanais(marcados);
    if (m.join() === ordemDosCanais(salvos).join()) return "O apontado do caso já é esse.";
    return { acao: "onde", canais: m };
  }
  // o corpo do POST do problema, ou o texto da recusa (as frases do servidor, que confere de novo)
  function dadosDoProblema(texto, atual) {
    var t = umaLinha(texto);
    if (!t) return "Escreva o problema antes de salvar.";
    if (t.length > PROBLEMA_MAX) return "Até " + PROBLEMA_MAX + " caracteres no problema: o texto tem " + t.length + ".";
    if (t === umaLinha(atual)) return "O problema do caso já é esse.";
    return { acao: "problema", texto: t };
  }

  /* O corpo da gaveta: o eyebrow, o título, as etiquetas, os fatos, as ações (só as que a pessoa pode, `g.acoes`), o
     problema, o lugar do resumo do caso e o Fluxo da OS. A linha do tempo e o comentário ficam fora (`htmlLinha`). O
     resumo do caso com IA é a parte B da rodada 4 (um pedido à parte): o lugar dele fica pronto, vazio e escondido, logo
     abaixo do problema. */
  function htmlGaveta(g, ctx) {
    var tags = (g.etiquetas || []).map(function (t) {
      if (TOM_DO_SINAL[t.tom]) return "<span class=\"q-st q-st--" + t.tom + "\">" + esc(t.texto) + "</span>";
      var volta = t.tom === "volta";
      return "<span class=\"e-tag" + (volta ? " e-tag--volta" : "") + "\">" +
        (volta ? "<i class=\"ph ph-arrow-counter-clockwise\" aria-hidden=\"true\"></i>" : "") + esc(t.texto) + "</span>";
    }).join("");
    var fatos = ORDEM_FATOS.filter(function (k) { return g.fatos && Object.prototype.hasOwnProperty.call(g.fatos, k); })
      .map(function (k) {
        return "<div><span>" + esc(k) + "</span><b" + ((g.mal || []).indexOf(k) >= 0 ? " class=\"q-mal\"" : "") + ">" +
          esc(g.fatos[k]) + "</b></div>";
      }).join("");
    return "<p class=\"gc-eyebrow\">Caso de ETM" + (g.cliente ? " · " + esc(g.cliente) : "") + "</p>" +
      "<h2 class=\"q-det-titulo\" id=\"q-det-titulo\">" + esc(g.usina) + "</h2>" +
      "<div class=\"e-g-linha\">" + tags + "</div><div class=\"q-fatos e-fatos\">" + fatos + "</div>" + htmlAcoes(g, ctx) +
      htmlProblema(g) + (g.resumo ? htmlResumo(g.resumo) : "<div class=\"e-g-resumo\" data-det-resumo hidden></div>") +
      htmlFluxo(g, ctx);
  }

  /* O bloco "Resumo" logo abaixo do problema (rodada 4, parte B; Levi, 06/12/2026: "eu quero também que tenha como rodar
     um resumo [...] usar o Nometron [Nemotron], de forma gratuita"). A página só desenha o que o servidor diz
     (`resumo.para_tela`): sem resumo, o botão "Resumir o caso" para quem pode pedir; resumindo, a frase de espera (a
     página pergunta de novo a cada poucos segundos); com resumo, o texto e, em tom baixo, a data e quem respondeu; o caso
     que mudou ganha a linha e o "Refazer o resumo"; o erro recente diz por quê e segura o botão. Abrir a gaveta nunca
     chama a IA: só o clique (a cota grátis é de 50 pedidos por dia na conta inteira). `extra.demorou`: o prazo da
     página para perguntar acabou; vem ANTES do `andamento` (o servidor ainda diz que está resumindo: era isso que
     prendia a tela para sempre em "Resumindo...", revisão da parte B da rodada 4, 07/12/2026), diz que está demorando
     e oferece o "Ver de novo", que pergunta UMA vez. `s.incompleto`: uma fonte da linha do tempo não abriu; a frase do
     servidor fica no lugar do botão, e o guardado continua. Um nível de superfície, no tom dos passos da linha do
     tempo. */
  function htmlResumo(s, extra) {
    if (!s) return "";
    var r = s.resumo && s.resumo.frase ? s.resumo : null;
    var h = "";
    if (r) {
      h += "<p class=\"e-resumo-frase\">" + esc(r.frase) + "</p>";
      if ((r.topicos || []).length) {
        h += "<ul class=\"e-resumo-lista\">" + r.topicos.map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") +
          "</ul>";
      }
      h += "<p class=\"e-resumo-pe\">Resumo de " + esc(s.em || "") + (s.rotulo ? " · " + esc(s.rotulo) : "") + "</p>";
      if (s.mudou) {
        h += "<p class=\"e-resumo-mudou\"><i class=\"ph ph-info\" aria-hidden=\"true\"></i>O caso mudou depois deste " +
          "resumo.</p>";
      }
    }
    var rotulo = r ? "Refazer o resumo" : "Resumir o caso";
    if (!s.disponivel) {
      h += "<p class=\"e-resumo-nota\">O resumo por IA não está disponível neste servidor.</p>";
    } else if (extra && extra.demorou) {
      h += "<div class=\"e-resumo-pedir\"><p class=\"e-resumo-nota\" role=\"status\">O resumo está demorando " +
        "mais que o normal.</p>" + botao("Ver de novo", "data-resumo-ver", "gc-btn--contorno e-mini",
        "ph-arrow-clockwise") + "</div>";
    } else if (s.andamento) {
      h += "<p class=\"e-resumo-nota\" role=\"status\">Resumindo o caso (leva até 1 minuto)…</p>";
    } else if (s.erro) {
      // o botão parado diz quando volta (o servidor manda a hora: a cota do dia volta às 21h, o resto em minutos)
      h += "<p class=\"e-resumo-erro\" role=\"status\">" + esc(s.erro) + "</p>" +
        (s.pode ? botao(rotulo, "data-resumo-pedir disabled title=\"" + esc(s.volta_as ? "Dá para pedir de novo às " +
          s.volta_as : "Espere alguns minutos para pedir de novo") + "\"", "gc-btn--contorno e-mini",
          "ph-sparkle") : "");
    } else if (s.incompleto) {
      h += "<p class=\"e-resumo-nota\" role=\"status\">" + esc(s.aviso || "Parte do caso não abriu agora; o resumo " +
        "espera tudo abrir.") + "</p>";
    } else if (!r) {
      h += s.pode ? "<div class=\"e-resumo-pedir\">" + botao(rotulo, "data-resumo-pedir", "gc-btn--contorno e-mini",
        "ph-sparkle") + "<span class=\"e-ajuda\">A IA lê o caso (o problema, as OS e a linha do tempo) e escreve um " +
        "resumo curto.</span></div>" : "<p class=\"e-resumo-nota\">Ainda não há resumo deste caso.</p>";
    } else if (s.mudou && s.pode) {
      h += botao(rotulo, "data-resumo-pedir", "gc-btn--contorno e-mini", "ph-sparkle");
    }
    return "<section class=\"e-g-resumo\" data-det-resumo aria-labelledby=\"e-resumo-t\"><h3 id=\"e-resumo-t\">Resumo</h3>" +
      h + "</section>";
  }

  /* A linha do tempo no estilo A, "Uma linha por OS" (Levi, 06/12/2026: "faz do jeito A"; na Timon 100 eram 10 linhas
     para 5 OS, com bolinhas coloridas que não diziam nada). Sem trilho e sem bolinhas: cada bloco é uma lista simples. O
     cabeçalho é "Ciclo N" com a data em tom baixo (o ciclo 0 é o "Histórico no Fracttal", "antes do caso · N OS"); o
     ciclo que voltou diz "Voltou em DD/MM". O passo de uma pessoa tem a data na frente, numa coluna mono, e "<quem> <o
     que fez>" com o texto embaixo; a OS do Fracttal é UMA linha (o servidor junta a criada, a concluída, a cancelada e
     a filha criada dela no bloco): o nº na coluna da data, o título, o selo do status atual (as cores do Fluxo da OS),
     os três pontos e, embaixo, o fio da abertura ao fim com a duração no meio. A página só desenha: a conta é do servidor
     (`linha_do_tempo._linha_da_os`), e os itens do menu também (`vista.menu_da_os`). */
  function realce(texto, destaques) {
    // os trechos do servidor em negrito (o texto já escapado), procurados do FIM para o começo, cada um antes do
    // seguinte: o nome vem no fim da frase, e um diagnóstico criado com o nome "diagnóstico" ficava em negrito no 1º
    // "diagnóstico" de "definiu o diagnóstico" (revisão da rodada 3). Inserir depois de `ate` não mexe no que vem antes
    var h = esc(texto), ate = h.length;
    (destaques || []).slice().reverse().forEach(function (d) {
      var e = esc(d), i = d && ate >= e.length ? h.lastIndexOf(e, ate - e.length) : -1;
      if (i < 0) return;
      h = h.slice(0, i) + "<b>" + e + "</b>" + h.slice(i + e.length);
      ate = i;
    });
    return h;
  }
  function htmlFio(p, tom) {
    var titulo = p.fio ? " title=\"" + esc(p.fio) + "\"" : "", aberta = p.fim_tipo === "aberta";
    var traco = "<i aria-hidden=\"true\"></i>";
    if (p.abriu_em && (p.fim_em || aberta)) {
      return "<p class=\"e-fio e-fio--" + tom + (aberta ? " e-fio--aberta" : "") + "\"" + titulo + "><span>" +
        esc(p.abriu_em) + "</span>" + traco + (p.duracao ? "<b>" + esc(p.duracao) + "</b>" + traco : "") +
        (aberta ? "<span class=\"e-fio-hoje\">hoje</span>" : "<span>" + esc(p.fim_em) + "</span>") + "</p>";
    }
    // só uma ponta (a outra sem hora na cópia): a frase, sem fio; sem nenhuma, nada (sem dado não se inventa)
    var so = p.abriu_em ? "criada em " + p.abriu_em : p.fim_em ?
      (p.fim_tipo === "cancelada" ? "cancelada em " : "concluída em ") + p.fim_em : "";
    return so ? "<p class=\"e-fio e-fio--so\"" + titulo + ">" + esc(so) + "</p>" : "";
  }
  /* Os três pontos da linha de OS (rodada 4, Levi, 06/12/2026: "no histórico do Fractal, ao passar o mouse em cima da
     OS, mostrasse os 3 pontos [...] E aí a parte de concluir, e criar o S-filha"). Os itens vêm do servidor (`p.menu`,
     a regra do `vista.menu_da_os`): o "Abrir a OS" em toda linha; o Concluir no Fracttal, o Criar OS filha e o Desligar
     do caso só nas pais do ciclo, para quem pode. O "Abrir a OS" é um link para a página: em tela larga, a página troca o
     Raio X ao lado para a OS; na estreita, o link abre a página. O id leva o nº do bloco: a mesma OS pode ter uma linha
     no ciclo e outra no Histórico no Fracttal. */
  function htmlMenuDaOs(p, g, bloco) {
    var criar = (g.criar_os && g.criar_os.filha) || {};
    var itens = (p.menu || []).map(function (k) {
      if (k === "abrir") {
        return "<a href=\"" + esc(p.url_os) + "\" data-abrir-os=\"" + esc(p.os) + "\"><i class=\"ph ph-arrow-square-out\" " +
          "aria-hidden=\"true\"></i>Abrir a OS</a>";
      }
      if (k === "concluir") {
        return "<button type=\"button\" data-concluir=\"" + esc(p.os) + "\"><i class=\"ph ph-check-square\" " +
          "aria-hidden=\"true\"></i>Concluir no Fracttal</button>";
      }
      if (k === "filha") {
        return criar[p.os] ? "<a href=\"" + esc(criar[p.os]) + "\"><i class=\"ph ph-git-branch\" aria-hidden=\"true\"></i>" +
          "Criar OS filha</a>" : "";
      }
      if (k === "desligar") {
        return "<button type=\"button\" data-acao=\"desligar_os\" data-os=\"" + esc(p.os) + "\"><i class=\"ph " +
          "ph-link-break\" aria-hidden=\"true\"></i>Desligar do caso</button>";
      }
      return "";
    }).filter(Boolean);
    if (!itens.length) return "";
    var id = "e-tl-menu-" + bloco + "-" + esc(p.os);
    return "<span class=\"e-os-menu\"><button class=\"e-os-mais\" type=\"button\" data-os-menu aria-label=\"Mais ações " +
      "da OS " + esc(p.os) + "\" aria-expanded=\"false\" aria-controls=\"" + id + "\"><i class=\"ph " +
      "ph-dots-three-vertical\" aria-hidden=\"true\"></i></button><span class=\"e-os-lista\" id=\"" + id + "\" hidden>" +
      itens.join("") + "</span></span>";
  }
  function htmlLinha(g) {
    var blocos = g.linha_do_tempo || [];
    if (!blocos.length) return "<p class=\"q-nota\">Nada na linha do tempo ainda.</p>";
    var atual = blocos[0].ciclo;
    return blocos.map(function (b, bi) {
      var itens = (b.passos || []).map(function (p) {
        if (p.tipo === "os") {
          var tom = tomDaOs(p.status), menu = htmlMenuDaOs(p, g, bi);
          // o Concluir no Fracttal abre aqui, logo abaixo da linha que o chamou
          var lugar = (p.menu || []).indexOf("concluir") >= 0 ?
            "<div class=\"e-conc-lugar\" data-conc-lugar=\"" + esc(p.os) + "\"></div>" : "";
          return "<li class=\"e-tl-os" + (menu ? " e-tl-os--menu" : "") + "\"><span class=\"e-tl-num\">OS " + esc(p.os) +
            "</span><p class=\"e-tl-t\">" + esc(p.titulo) + "</p><span class=\"q-st q-st--" + tom + "\">" +
            esc(p.status || "sem leitura") + "</span>" + menu +
            (p.filha_de ? "<p class=\"e-tl-sub\">OS filha da " + esc(p.filha_de) + "</p>" : "") + htmlFio(p, tom) + lugar +
            "</li>";
        }
        var titulo = p.url ? link(p.titulo, p.url, "pcm-link") : realce(p.titulo, p.destaques);
        return "<li><time class=\"e-tl-q\" datetime=\"" + esc(p.iso) + "\">" + esc(p.quando) + "</time><p class=\"e-tl-o\">" +
          (p.quem ? "<b>" + esc(p.quem) + "</b> " : "") + titulo + "</p>" +
          (p.texto ? "<p class=\"e-tl-x\">" + esc(p.texto) + "</p>" : "") + "</li>";
      }).join("");
      return "<div class=\"e-ciclo" + (b.ciclo !== atual ? " e-ciclo--antigo" : "") + "\"><b>" + esc(b.nome) + "</b>" +
        (b.sub ? "<span>" + esc(b.sub) + "</span>" : "") + "</div>" +
        (b.voltou_em ? "<p class=\"e-voltou\"><i class=\"ph ph-arrow-counter-clockwise\" aria-hidden=\"true\"></i>Voltou em " +
          esc(b.voltou_em) + "</p>" : "") +
        (itens ? "<ol class=\"e-tl\">" + itens + "</ol>" : "<p class=\"q-nota\">Nada neste ciclo.</p>");
    }).join("");
  }

  /* ── o diagnóstico (Levi, 05/12/2026, rodada 2 da gaveta) ──────────────────────────────────────────────────────────
     O campo é digitável (lista-sugestoes.js) e, com o `data-novo`, oferece "Adicionar «nome» como diagnóstico" para o
     nome que não está na lista. O da lista vai pelo id; o novo só vai quando a pessoa escolheu o Adicionar (o campo
     guarda o `data-novo-escolhido`): o erro de digitação não vira diagnóstico para sempre. A comparação é sem acento,
     sem caixa e sem espaço, a mesma do servidor (`diagnosticos.chave`), que confere tudo de novo. O Resolver pede um
     diagnóstico e um comentário, com as frases do servidor (`acoes.DIAG_RESOLVER`). */
  var NOVO_DIAG = "Adicionar «{}» como diagnóstico";
  var DIAG_RESOLVER = "Escolha o diagnóstico: o Resolver pede um diagnóstico e um comentário.";
  var SEM_TEXTO_RESOLVER = "Escreva o que resolveu o caso: o Resolver pede um diagnóstico e um comentário.";
  function umaLinha(s) { return String(s == null ? "" : s).replace(/\s+/g, " ").trim(); }
  // a régua do servidor (`diagnosticos.chave`, revisão da rodada 2, 05/12/2026): NFKD, sem as marcas de acento (Mn), sem
  // caixa, sem espaço. Com o NFD daqui e o ASCII de lá, o "Sensor 1º" era outro aqui e o "Falha ±" era a "Falha" lá
  function chave(s) {
    return String(s == null ? "" : s).normalize("NFKD").replace(/\p{Mn}/gu, "").toLowerCase().replace(/\s+/g, "");
  }
  // {diagnostico_id} | {nome, novo} | o texto da recusa | null (nada digitado, ou só marcas de acento: chave vazia).
  // `lista` = os [id, nome] da gaveta
  function pedidoDoDiagnostico(lista, digitado, escolhido) {
    var v = umaLinha(digitado);
    if (!chave(v)) return null;
    var d = (lista || []).filter(function (x) { return chave(x[1]) === chave(v); })[0];
    if (d) return { diagnostico_id: d[0] };
    if (umaLinha(escolhido) === v) return { nome: v, novo: true };
    return "O diagnóstico «" + v + "» não está na lista: escolha um dela ou use \"" + NOVO_DIAG.replace("{}", v) + "\".";
  }
  // o nome com que a janela do Resolver vem preenchida: o do caso, só se o catálogo da gaveta o conhece (pelo id). O id
  // desconhecido vem vazio: preenchido com "sem nome", a janela oferecia "Adicionar «sem nome»" (revisão, 05/12/2026)
  function diagnosticoDaJanela(g) {
    var d = g && g.diagnostico;
    if (!d) return "";
    var x = ((g && g.diagnosticos) || []).filter(function (p) { return p[0] === d.id; })[0];
    return x ? String(x[1] || "") : "";
  }
  // o corpo do POST do Resolver, ou o texto da recusa (o diagnóstico primeiro: é o 1º campo da janela)
  function dadosDoResolver(lista, digitado, escolhido, texto) {
    var d = pedidoDoDiagnostico(lista, digitado, escolhido);
    if (d === null) return DIAG_RESOLVER;
    if (typeof d === "string") return d;
    var t = String(texto == null ? "" : texto).trim();
    if (!t) return SEM_TEXTO_RESOLVER;
    var out = { acao: "resolver", texto: t };
    Object.keys(d).forEach(function (k) { out[k] = d[k]; });
    return out;
  }

  /* ── o Mover para cabe na gaveta (Levi, 05/12/2026: passava da largura e fazia rolagem para os lados) ───────────────
     O menu abre para a direita do botão (`esq`: preso à esquerda dele) quando cabe; senão para a esquerda (`dir`: preso
     à direita do botão) quando cabe; sem lugar dos dois lados (a 375 px), preso à esquerda com a largura que sobra
     (`max`, em px; 0 = sem limite). As medidas são as da tela: o botão (`esq`, `dir`), a largura do menu e as bordas da
     gaveta. */
  function ladoDoMenu(botaoEsq, botaoDir, largura, limiteEsq, limiteDir) {
    if (botaoEsq + largura <= limiteDir) return { lado: "esq", max: 0 };
    if (botaoDir - largura >= limiteEsq) return { lado: "dir", max: 0 };
    return { lado: "esq", max: Math.max(0, Math.floor(limiteDir - botaoEsq)) };
  }

  // browser check, 04/12/2026: a sessão encerrada desenhava a gaveta vazia. Com a sessão do Nexus acabada, o portão responde
  // 302 para /entrar, o navegador segue e devolve 200 com o HTML do login: o corpo não é JSON, mas o `r.ok` ficava
  // verdadeiro e a gaveta mostrava "Nenhuma OS no ciclo" (dado inventado) e uma ação parecia "Salva" sem ter gravado.
  // Aqui isso vira o que é: sessão encerrada (401, com o link do login), para todo chamador de uma vez.
  var SESSAO_ACABOU = "Sua sessão no Nexus acabou. Entre de novo; nada foi salvo nesta tentativa.";
  function lerResposta(r, texto) {
    var j = null, noLogin = false;
    try { j = JSON.parse(texto); } catch (e) { j = null; }
    try { noLogin = !!r.redirected && /\/entrar\/?$/.test(new URL(r.url).pathname); } catch (e) { noLogin = false; }
    if (noLogin || (r.ok && (j === null || typeof j !== "object"))) {
      return { r: { ok: false, status: 401 }, j: { erro: SESSAO_ACABOU, login: r.url || "" } };
    }
    return { r: r, j: j || {} };
  }

  // o nº da OS no caminho da página da OS (a das ETMs ou a da Engenharia, com o prefixo em que o Nexus roda); "" se o
  // caminho não é de uma OS (a moldura ainda em about:blank, a página do login). Revisão da rodada 4, 07/12/2026
  function osDoCaminho(caminho) {
    var m = /\/os\/(\d{1,7})\/?$/.exec(String(caminho || ""));
    return m ? m[1] : "";
  }

  raiz.EtmCasos = { moverPara: moverPara, hashVelho: hashVelho, limparBusca: limparBusca, buscaComCaso: buscaComCaso,
    soltar: soltar, destinos: destinos, avisoMovido: avisoMovido, esc: esc, htmlGaveta: htmlGaveta, htmlLinha: htmlLinha,
    htmlFluxo: htmlFluxo, htmlResumo: htmlResumo, osDoCaminho: osDoCaminho,
    NOME: NOME, lerResposta: lerResposta, pedidoDoDiagnostico: pedidoDoDiagnostico, dadosDoResolver: dadosDoResolver,
    chaveDoDiagnostico: chave, diagnosticoDaJanela: diagnosticoDaJanela,
    dadosDoProblema: dadosDoProblema, tomDaOs: tomDaOs, ladoDoMenu: ladoDoMenu, realce: realce,
    dadosDoOnde: dadosDoOnde, textoOnde: textoOnde };

  // ── na página ──────────────────────────────────────────────────────────────────────────────────────────────────────
  if (typeof document === "undefined" || typeof location === "undefined" || typeof history === "undefined") return;
  // o endereço limpo, sem recarregar
  var busca = limparBusca(location.search), hash = hashVelho(location.hash) ? "" : location.hash;
  if (busca !== location.search || hash !== location.hash) {
    try { history.replaceState(null, "", location.pathname + busca + hash); } catch (e) { /* sem history */ }
  }
  var noDados = document.getElementById("etm-dados");
  if (!noDados) return;
  var D;
  try { D = JSON.parse(noDados.textContent) || {}; } catch (e) { D = {}; }
  D.casos = D.casos || {};
  // o caminho pelo nexusRota (o prefixo em que o Nexus roda), como todo caminho do Nexus no JavaScript
  var rota = typeof nexusRota === "function" ? nexusRota : function (c) { return c; };
  var BASE = rota("/t/performance/etm");
  var CHAVE_AVISO = "etm-casos-aviso";
  var FALHOU_REDE = "Não consegui falar com o Nexus. Tente de novo.";
  // a janela (no teste do node, a página falsa não tem: o painel do Raio X e as medidas da tela ficam desligados)
  var W = typeof window !== "undefined" ? window : null;
  // as escolhas que o navegador lembra (rodada 4, Levi, 06/12/2026): o Raio X fechado por quem o fechou, o Fluxo da OS
  // recolhido. Sem o localStorage (janela privada, dado bloqueado), vale o padrão: o Raio X abre e o Fluxo fica aberto
  var PREF_RAIOX = "etm-casos-raiox", PREF_FLUXO = "etm-casos-fluxo", VOLTA_RAIOX = "etm-casos-raiox-volta";
  function lerPref(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function gravarPref(k, v) {
    try { if (v) localStorage.setItem(k, v); else localStorage.removeItem(k); } catch (e) { /* sem localStorage */ }
  }

  function $(id) { return document.getElementById(id); }
  function semAcento(s) {
    return String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/\s+/g, " ").trim();
  }
  function el(tag, classe, texto) {
    var e = document.createElement(tag);
    if (classe) e.className = classe;
    if (texto != null) e.textContent = texto;
    return e;
  }

  // o aviso de baixo, no popover (fica por cima da gaveta e das janelas)
  var avisoEl = $("etm-aviso"), avisoT = null;
  function avisar(texto) {
    if (!avisoEl || !texto) return;
    avisoEl.textContent = texto;
    try {
      if (avisoEl.matches(":popover-open")) avisoEl.hidePopover();
      avisoEl.showPopover();
    } catch (e) { avisoEl.hidden = false; }
    clearTimeout(avisoT);
    avisoT = setTimeout(function () {
      try { avisoEl.hidePopover(); } catch (e) { avisoEl.hidden = true; }
    }, 4500);
  }
  // a mensagem dentro da janela (o link do login do Fracttal quando a rota pede)
  function dizer(no, texto, login, neutro) {
    if (!no) return;
    no.replaceChildren(document.createTextNode(texto || ""));
    if (login) {
      var a = el("a", "pcm-link", "Entrar pelo Fracttal");
      a.href = login;
      no.appendChild(a);
    }
    no.classList.toggle("e-msg--ruim", !neutro);
    no.hidden = !texto;
  }
  function msgDe(dlg) { return dlg ? dlg.querySelector("[data-j-msg]") : null; }

  // depois da ação, a página recarrega (o quadro e a gaveta com o estado novo) e o aviso vem na página nova; sem o hash,
  // senão o mesmo endereço com "#" não recarregaria
  function recarregar(aviso, caso) {
    try { if (aviso) sessionStorage.setItem(CHAVE_AVISO, aviso); } catch (e) { /* sem sessionStorage */ }
    // o Raio X aberto volta aberto, na mesma OS, com a gaveta (a ação na gaveta recarrega a página). Vai com o caso: a
    // volta só vale se a página reabrir ESTE caso (revisão da rodada 4, 07/12/2026: a OS guardada podia abrir no caso
    // errado, porque só era lida e apagada quando a página voltava com um caso)
    // O endereço vai junto (2ª revisão da rodada 4, 07/12/2026): a OS fora da ETM abre direto na página da Engenharia,
    // e a volta sem ele caía na página das ETMs (a 2ª leitura do redirecionamento)
    try {
      if (caso && rxOs) {
        sessionStorage.setItem(VOLTA_RAIOX, JSON.stringify({ caso: String(caso), os: rxOs,
          url: rxUltima === rxOs ? rxUltimaUrl : "" }));
      }
    } catch (e) { /* sem sessionStorage */ }
    location.replace(location.pathname + buscaComCaso(location.search, caso || ""));
  }
  try {
    var guardado = sessionStorage.getItem(CHAVE_AVISO);
    if (guardado) { sessionStorage.removeItem(CHAVE_AVISO); avisar(guardado); }
  } catch (e) { /* sem sessionStorage */ }

  function pedir(url, corpo) {
    var op = { credentials: "same-origin", headers: { "Accept": "application/json" } };
    if (corpo !== undefined) {
      op.method = "POST";
      op.headers["Content-Type"] = "application/json";
      op.body = JSON.stringify(corpo);
    }
    return fetch(url, op).then(function (r) {
      return r.text().then(function (t) { return lerResposta(r, t); }, function () { return { r: r, j: {} }; });
    }).then(function (x) {
      // o login que a resposta trouxe volta ao endereço do PEDIDO (o JSON do caso): o link recarrega esta página, e o
      // portão manda ao Entrar com a volta para ela
      if (x.j.erro === SESSAO_ACABOU) x.j.login = location.href;
      if (x.r.status === 401 && x.j.sessao_encerrada) location.href = x.j.entrar || location.href;
      return x;
    });
  }
  function erroDe(x) { return x.j.erro || ("O Nexus respondeu " + x.r.status + ": tente de novo."); }

  // as listas digitáveis que mudam por caso: um <script> novo a cada vez (o lista-sugestoes.js guarda a lista pelo id)
  var nLista = 0;
  function usarLista(input, itens) {
    var s = document.createElement("script");
    s.type = "application/json";
    s.id = "etm-l-" + (++nLista);
    s.textContent = JSON.stringify(itens || []);
    document.body.appendChild(s);
    input.setAttribute("data-lista", s.id);
  }

  // ── as janelas (a gaveta inclusive): a de cima leva a lista digitável junto, senão ela ficaria atrás do modal ─────────
  var pilha = [];
  function levarLista() {
    var menu = $("ls-menu");
    var alvo = pilha.length ? pilha[pilha.length - 1] : document.body;
    if (menu && menu.parentNode !== alvo) alvo.appendChild(menu);
  }
  function abrirJanela(dlg) {
    if (!dlg) return;
    if (!dlg.open) dlg.showModal();
    pilha = pilha.filter(function (d) { return d !== dlg; });
    pilha.push(dlg);
    levarLista();
  }
  // o clique no véu fecha: só o que começa e termina fora da caixa (o de minha-equipe-notas.js: escolher na lista e soltar
  // sobre outro campo dava um `click` na própria <dialog>)
  function foraDaCaixa(dlg, ev) {
    var r = dlg.getBoundingClientRect();
    return ev.clientX < r.left || ev.clientX > r.right || ev.clientY < r.top || ev.clientY > r.bottom;
  }
  ["q-det", "j-confirmar", "j-resolver", "j-apontar", "j-campo", "j-demanda"].forEach(function (id) {
    var dlg = $(id), noVeu = false;
    if (!dlg) return;
    dlg.addEventListener("mousedown", function (ev) { noVeu = ev.target === dlg && foraDaCaixa(dlg, ev); });
    dlg.addEventListener("click", function (ev) {
      if (noVeu && ev.target === dlg && foraDaCaixa(dlg, ev)) dlg.close();
      noVeu = false;
    });
    dlg.addEventListener("close", function () {
      pilha = pilha.filter(function (d) { return d !== dlg; });
      levarLista();
    });
    dlg.querySelectorAll("[data-j-fechar]").forEach(function (b) { b.addEventListener("click", function () { dlg.close(); }); });
  });

  // ── a gaveta ───────────────────────────────────────────────────────────────────────────────────────────────────────
  var det = $("q-det");
  if (!det) return;
  var corpoDet = det.querySelector("[data-det-corpo]"), linhaDet = det.querySelector("[data-det-linha]");
  var tlDet = det.querySelector("[data-det-tl]"), errosDet = det.querySelector("[data-det-erros]");
  var boxCom = det.querySelector("[data-det-comentar]");
  var G = null, vez = 0, voltaFoco = null;
  var rxOs = "", rxUltima = "", rxUltimaUrl = "";   // a OS que o Raio X mostra agora; a última (e o endereço dela)

  function urlCaso(id, extra) { return BASE + "/caso/" + encodeURIComponent(id) + (extra || ""); }
  function marcarEndereco(caso) {
    try { history.replaceState(null, "", location.pathname + buscaComCaso(location.search, caso) + location.hash); } catch (e) { /* sem history */ }
  }

  function desenhar(g) {
    G = g;
    // o Concluir aberto numa linha sai antes de a linha ser redesenhada (o comentário relê a gaveta) e volta para a
    // linha nova da mesma OS, com o que já estava preenchido
    var concAberto = tirarConcluir();
    corpoDet.innerHTML = htmlGaveta(g, { pessoa: !!D.pessoa, fluxoRecolhido: lerPref(PREF_FLUXO) === "recolhido" });
    var erros = Object.keys(g.erros || {}).map(function (k) { return g.erros[k]; });
    if (g.ilegiveis) {
      erros.push(g.ilegiveis + (g.ilegiveis === 1 ? " comentário não abriu" : " comentários não abriram") +
        " (a cifra é de outra chave).");
    }
    errosDet.textContent = erros.join(" ");
    errosDet.hidden = !erros.length;
    tlDet.innerHTML = htmlLinha(g);
    voltarConcluir(concAberto);
    boxCom.hidden = !tem(g, "comentar");
    dizer($("e-com-msg"), "");
    linhaDet.hidden = false;
    marcarRaiox();
    acompanharResumo();
  }

  /* O resumo do caso (rodada 4, parte B). O clique pede (POST) e o servidor responde na hora; enquanto ele diz
     `andamento`, a página pergunta de novo a cada RESUMO_PASSO_MS, até RESUMO_PRAZO_MS (a troca entre as IAs grátis
     pode passar por mais de um modelo, cada um com até 60 s). A pergunta só lê: nunca chama a IA. A gaveta fechada ou
     outro caso param a pergunta; reabrir o caso volta a perguntar (o servidor ainda diz `andamento`). */
  var RESUMO_PASSO_MS = 4000, RESUMO_PRAZO_MS = 150000, vezResumo = 0;
  function pintarResumo(extra) {
    var bloco = corpoDet.querySelector("[data-det-resumo]");
    if (!bloco || !G || !G.resumo) return;
    var focado = bloco.contains(document.activeElement);
    bloco.outerHTML = htmlResumo(G.resumo, extra);
    if (!focado) return;
    // o botão que sumiu não leva o foco ao fim da página: vai ao botão novo ou ao próprio bloco
    var novo = corpoDet.querySelector("[data-det-resumo]");
    var bt = novo && novo.querySelector("[data-resumo-pedir]:not([disabled]), [data-resumo-ver]");
    if (bt) bt.focus();
    else if (novo) { novo.tabIndex = -1; novo.focus(); }
  }
  function acompanharResumo() {
    var minha = ++vezResumo;
    if (!G || !G.resumo || !G.resumo.andamento) return;
    var caso = G.caso_id, ate = Date.now() + RESUMO_PRAZO_MS;
    function vale() { return minha === vezResumo && !!G && G.caso_id === caso; }
    (function perguntar() {
      setTimeout(function () {
        if (!vale()) return;
        pedir(urlCaso(caso, "/resumo?sha=" + encodeURIComponent(G.resumo.sha || ""))).then(function (x) {
          if (!vale()) return;
          if (!x.r.ok) {
            G.resumo = Object.assign({}, G.resumo, { andamento: false, erro: erroDe(x) });
            pintarResumo();
            return;
          }
          G.resumo = guardarIncompleto(x.j);
          if (x.j.andamento && Date.now() < ate) { pintarResumo(); perguntar(); return; }
          pintarResumo(x.j.andamento ? { demorou: true } : null);
        }, function () {
          if (!vale()) return;
          if (Date.now() < ate) perguntar();
          else pintarResumo({ demorou: true });      // a rede caiu no fim do prazo: a tela não fica em "Resumindo..."
        });
      }, RESUMO_PASSO_MS);
    })();
  }
  /* A pergunta só lê o guardado: o `incompleto` que a gaveta trouxe (uma fonte que não abriu) continua valendo. */
  function guardarIncompleto(j) {
    return G && G.resumo && G.resumo.incompleto && !j.incompleto ? Object.assign({}, j, { incompleto: true,
      aviso: G.resumo.aviso }) : j;
  }
  /* "Ver de novo" (depois do prazo): pergunta UMA vez. Pronto ou com erro, a tela mostra; ainda resumindo, volta a
     dizer que está demorando (e o botão continua). */
  function verResumoDeNovo(bt) {
    var caso = G.caso_id, minha = ++vezResumo;
    bt.disabled = true;
    pedir(urlCaso(caso, "/resumo?sha=" + encodeURIComponent(G.resumo.sha || ""))).then(function (x) {
      if (minha !== vezResumo || !G || G.caso_id !== caso) return;
      if (!x.r.ok) G.resumo = Object.assign({}, G.resumo, { andamento: false, erro: erroDe(x) });
      else G.resumo = guardarIncompleto(x.j);
      pintarResumo(x.r.ok && x.j.andamento ? { demorou: true } : null);
    }, function () {
      if (minha !== vezResumo || !G || G.caso_id !== caso) return;
      pintarResumo({ demorou: true });
    });
  }
  function pedirResumo(bt) {
    var caso = G.caso_id;
    bt.disabled = true;
    pedir(urlCaso(caso, "/resumo"), {}).then(function (x) {
      if (!G || G.caso_id !== caso) return;
      G.resumo = x.r.ok ? x.j : Object.assign({}, G.resumo, { erro: erroDe(x) });
      pintarResumo();
      acompanharResumo();
    }, function () {
      if (!G || G.caso_id !== caso) return;
      G.resumo = Object.assign({}, G.resumo, { erro: FALHOU_REDE });
      pintarResumo();
    });
  }

  function lerCaso(id, inteiro) {
    var minha = ++vez;
    if (inteiro) {
      G = null;
      guardarConcluir();
      corpoDet.replaceChildren(el("p", "q-nota", "Lendo o caso…"));
      linhaDet.hidden = true;
      boxCom.hidden = true;
    }
    pedir(urlCaso(id)).then(function (x) {
      if (minha !== vez) return;
      if (!x.r.ok) {
        var pErro = el("p", "q-nota e-msg--ruim", erroDe(x));
        if (x.j.login) { var aL = el("a", "pcm-link", " Entrar de novo"); aL.href = x.j.login; pErro.appendChild(aL); }
        corpoDet.replaceChildren(pErro); linhaDet.hidden = true; return;
      }
      desenhar(x.j);
    }, function () {
      if (minha === vez) corpoDet.replaceChildren(el("p", "q-nota e-msg--ruim", FALHOU_REDE));
    });
  }

  /* O Raio X da OS à esquerda da gaveta (rodada 4, Levi, 06/12/2026: "Além de abrir essa barra lateral, abrisse no
     lado esquerdo o raio-x da OS. E aí eu posso fechar ou não"). A página da OS (`/t/performance/etm/os/<nº>`, a do
     "Abrir a OS") numa moldura, no modo embutido (`?embutido=1`: sem a casca; base_embutido.html). Regras:
     - abre com a gaveta, no clique do cartão com OS (a OS do cartão, a pai corrente), menos para quem o fechou: o
       navegador lembra (PREF_RAIOX) e o botão "Raio X da OS" do Fluxo reabre e volta a abrir sozinho;
     - clicar numa OS do Fluxo ou no "Abrir a OS" dos três pontos troca o painel para ela (abrindo, se fechado);
     - fechar o painel deixa a gaveta; fechar a gaveta (o x, o Esc, o clique fora) fecha os dois;
     - só em tela larga (RAIOX_MIN): a gaveta tem 580 px e, a 1024 px, o painel fica com 444 px e a página da OS dentro
       dele com 433 px (a borda da moldura e a barra de rolagem), já no desenho de uma coluna dela, sem rolagem lateral
       (medido na bancada da revisão da rodada 4, 07/12/2026); abaixo disso não há painel e o link abre a página;
     - a moldura nasce no clique e é TROCADA a cada OS: cada abertura lê a OS no Fracttal (200 pedidos por minuto para a
       empresa inteira), nada é lido antes, e a OS de antes não fica carregando por trás (a moldura velha sai da página). */
  var RAIOX_MIN = 1024;
  var raioxEl = $("e-raiox"), rxCorpo = raioxEl ? raioxEl.querySelector("[data-raiox-corpo]") : null, rxMoldura = null;
  function telaLarga() { return !!W && W.innerWidth >= RAIOX_MIN; }
  function urlDaOs(folio) { return rota("/t/performance/etm/os/") + encodeURIComponent(folio); }
  function semEmbutido(busca) {
    var q = String(busca || "").replace(/^\?/, "").split("&").filter(function (x) {
      return x && x.split("=")[0] !== "embutido";
    });
    return q.length ? "?" + q.join("&") : "";
  }
  function comEmbutido(url) { return url + (String(url).indexOf("?") >= 0 ? "&" : "?") + "embutido=1"; }
  // a página que a moldura mostra DE VERDADE (revisão da rodada 4, 07/12/2026): a pessoa navega dentro do painel (a
  // cadeia, as filhas, o Incluir OS) e a página troca lá dentro; a barra, o "Abrir em tela cheia" e a marca do Fluxo
  // ficavam na OS antiga, e o clique de volta nela não fazia nada. A mesma origem deixa ler o caminho; null se não dá
  function naMoldura(m) {
    try {
      var l = m && m.contentWindow && m.contentWindow.location;
      var os = l ? osDoCaminho(l.pathname) : "";
      return os ? { os: os, url: l.pathname + semEmbutido(l.search) } : null;
    } catch (e) { return null; }
  }
  function nomearRaiox(folio, url) {
    rxOs = rxUltima = String(folio);
    rxUltimaUrl = url || "";
    raioxEl.querySelector("[data-raiox-titulo]").textContent = "Raio X da OS · OS " + rxOs;
    raioxEl.querySelector("[data-raiox-cheio]").href = rxUltimaUrl || urlDaOs(rxOs);
    if (rxMoldura) rxMoldura.title = "Raio X da OS " + rxOs;
  }
  // `url`: o endereço que o servidor deu à OS (o href do cartão do Fluxo ou do "Abrir a OS": o da Engenharia para a OS
  // que a cópia diz não ser de ETM, sem a 2ª leitura do redirecionamento); sem ele, a página das ETMs
  function abrirRaiox(folio, url) {
    if (!folio || !raioxEl || !rxCorpo || !telaLarga()) return false;
    folio = String(folio);
    // a OS que o painel mostra agora: a da moldura (se a pessoa navegou lá dentro), senão a que foi pedida
    var aqui = rxMoldura ? ((naMoldura(rxMoldura) || {}).os || rxOs) : "";
    if (aqui === folio) { marcarRaiox(); return true; }
    var ende = url || urlDaOs(folio);
    var m = document.createElement("iframe");
    m.src = comEmbutido(ende);
    if (rxMoldura) rxMoldura.remove();
    rxCorpo.appendChild(m);
    rxMoldura = m;
    nomearRaiox(folio, ende);
    m.addEventListener("load", function () {
      if (m !== rxMoldura) return;
      var v = naMoldura(m);
      if (!v) return;
      if (v.os !== rxOs) { nomearRaiox(v.os, v.url); marcarRaiox(); }
      else raioxEl.querySelector("[data-raiox-cheio]").href = rxUltimaUrl = v.url;   // o redirecionamento à Engenharia
    });
    raioxEl.hidden = false;
    marcarRaiox();
    return true;
  }
  // o foco que estava num elemento que some (revisão da rodada 4, 07/12/2026): o X do painel some com ele, e o foco vai
  // ao botão "Raio X da OS" que reaparece no Fluxo; o "Abrir a OS" some com o menu, e o foco vai à barra do painel
  function focarReabrir() {
    var bt = corpoDet.querySelector("[data-raiox-abrir]");
    var alvo = bt && !bt.hidden ? bt : det.querySelector("[data-det-fechar]");
    if (alvo) alvo.focus();
  }
  function focarRaiox() {
    var t = raioxEl && raioxEl.querySelector("[data-raiox-titulo]");
    if (t) t.focus();
  }
  function fecharRaiox(lembrar) {
    if (rxMoldura) { rxMoldura.remove(); rxMoldura = null; }
    rxOs = "";
    if (raioxEl) raioxEl.hidden = true;
    if (lembrar) gravarPref(PREF_RAIOX, "fechado");
    marcarRaiox();
  }
  // o endereço da OS para o painel: o da última que ele mostrou, senão o do cartão dela no Fluxo; "" sem nenhum
  function urlDoRaiox(folio) {
    if (folio && folio === rxUltima && rxUltimaUrl) return rxUltimaUrl;
    var a = folio ? corpoDet.querySelector("[data-fluxo-os=\"" + folio + "\"]") : null;
    return a ? a.getAttribute("href") || "" : "";
  }
  // a OS do botão "Raio X da OS": a última que o painel mostrou nesta gaveta; senão a do cartão; senão a pai mais nova
  function osDoRaiox() {
    var fluxo = (G && G.fluxo) || [];
    return rxUltima || (G && (D.casos[G.caso_id] || {}).os) || (fluxo.length ? fluxo[fluxo.length - 1] : "");
  }
  // o botão de reabrir só com o painel fechado, em tela larga; o cartão do Fluxo que o painel mostra fica marcado
  function marcarRaiox() {
    var bt = corpoDet.querySelector("[data-raiox-abrir]");
    if (bt) bt.hidden = !(telaLarga() && !rxOs && osDoRaiox());
    corpoDet.querySelectorAll("[data-fluxo-os]").forEach(function (a) {
      var aqui = !!rxOs && a.getAttribute("data-fluxo-os") === rxOs;
      a.classList.toggle("e-fluxo-os--aqui", aqui);
      if (aqui) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current");
    });
  }

  // `osDaVolta`/`urlDaVolta`: o Raio X que estava aberto antes da ação que recarregou a página, com o endereço dele
  function abrirCaso(id, de, osDaVolta, urlDaVolta) {
    if (!id) return;
    voltaFoco = de || null;
    rxUltima = rxUltimaUrl = "";
    abrirJanela(det);
    marcarEndereco(id);
    var os = osDaVolta || (lerPref(PREF_RAIOX) === "fechado" ? "" : (D.casos[id] || {}).os);
    if (!os || !abrirRaiox(os, osDaVolta ? urlDaVolta : "")) fecharRaiox(false);
    lerCaso(id, true);
  }
  // as portas da página para o teste no node (a página falsa dele chama o que o clique chamaria)
  raiz.EtmCasos.abrirCaso = abrirCaso;
  raiz.EtmCasos.abrirRaiox = abrirRaiox;
  raiz.EtmCasos.pedir = pedir;
  raiz.EtmCasos.postar = postar;
  det.addEventListener("close", function () {
    G = null;
    vez++;
    vezResumo++;                        // a pergunta do resumo para (reabrir o caso volta a perguntar)
    fecharRaiox(false);                 // fechar a gaveta fecha os dois (sem mudar a escolha de quem fechou o painel)
    guardarConcluir();
    ajustarAoTeclado();
    marcarEndereco("");
    if (voltaFoco && document.contains(voltaFoco)) voltaFoco.focus();
  });

  // o clique (ou Enter/Espaço) no cartão do Quadro e na linha da Lista abre a gaveta
  function alvoDoCaso(ev) {
    var a = ev.target && ev.target.closest ? ev.target.closest(".q-cartao[data-caso], tr[data-caso]") : null;
    return a && !det.contains(a) ? a : null;
  }
  document.addEventListener("click", function (ev) {
    var a = alvoDoCaso(ev);
    if (a) { abrirCaso(a.getAttribute("data-caso"), a); return; }
    // o selo "Mais antigo" ao lado do título abre o caso dele, como o clique no cartão (Levi, 06/12/2026); é um
    // <button>, e o teclado já chega aqui pelo clique
    var s = ev.target && ev.target.closest ? ev.target.closest("[data-abrir-caso]") : null;
    if (s) abrirCaso(s.getAttribute("data-abrir-caso"), s);
  });
  document.addEventListener("keydown", function (ev) {
    if (ev.key !== "Enter" && ev.key !== " ") return;
    var a = alvoDoCaso(ev);
    if (!a || ev.target !== a) return;
    ev.preventDefault();
    abrirCaso(a.getAttribute("data-caso"), a);
  });

  /* O POST de uma ação. Com o ok, a página recarrega com o aviso (a gaveta volta aberta, menos no arrastar); o 409 avisa e
     recarrega, ou abre a janela que o arrastar pede; a recusa fica na janela (ou no aviso de baixo). */
  function postar(dados, op) {
    op = op || {};
    var caso = op.caso || (G && G.caso_id), usina = op.usina || (G && G.usina) || (D.casos[caso] || {}).usina || "";
    if (op.botao) op.botao.disabled = true;
    function falha(texto, login) {
      if (op.botao) op.botao.disabled = false;
      if (op.msg) dizer(op.msg, texto, login); else avisar(texto);
    }
    return pedir(urlCaso(caso), dados).then(function (x) {
      if (x.r.ok) {
        if (x.j.ir) { location.href = x.j.ir; return; }       // o Confirmar que abre a OS pai: o Criar OS já preenchido
        var aviso = dados.acao === "mover" && dados.de !== "res" ? avisoMovido(usina, dados.de, dados.para)
          : x.j.mensagem || "Salvo.";
        recarregar(aviso, op.semCaso ? "" : caso);
        return;
      }
      if (x.r.status === 409 && x.j.janela) { if (op.botao) op.botao.disabled = false; abrirJanelaDoArrasto(x.j.janela, caso); return; }
      if (x.r.status === 409) { recarregar(erroDe(x), op.semCaso ? "" : caso); return; }
      falha(erroDe(x), x.j.login);
    }, function () { falha(FALHOU_REDE); });
  }

  // os botões da gaveta
  det.addEventListener("click", function (ev) {
    // a OS do Fluxo, o "Abrir a OS" dos três pontos e o do Concluir: em tela larga, o Raio X ao lado troca para ela; na
    // estreita, o link segue para a página
    var a = ev.target && ev.target.closest ? ev.target.closest("a[data-fluxo-os], a[data-abrir-os]") : null;
    if (a && det.contains(a)) {
      var doMenu = !!(a.closest && a.closest(".e-os-lista"));
      fecharMenusDaOs(false);
      if (abrirRaiox(a.getAttribute("data-fluxo-os") || a.getAttribute("data-abrir-os"), a.getAttribute("href"))) {
        ev.preventDefault();
        if (doMenu) focarRaiox();
      }
      return;
    }
    var t = ev.target && ev.target.closest ? ev.target.closest("button") : null;
    if (!t || !det.contains(t)) return;
    if (t.hasAttribute("data-det-fechar")) { det.close(); return; }
    if (t.hasAttribute("data-raiox-fechar")) { fecharRaiox(true); focarReabrir(); return; }
    if (t.hasAttribute("data-raiox-abrir")) {
      gravarPref(PREF_RAIOX, "");
      var f = osDoRaiox();
      abrirRaiox(f, urlDoRaiox(f));
      return;
    }
    if (t.hasAttribute("data-fluxo-recolher")) { recolherFluxo(t); return; }
    if (t.hasAttribute("data-conc-cancelar")) { guardarConcluir(true); return; }
    if (!G) return;
    if (t.hasAttribute("data-resumo-pedir")) { if (!t.disabled) pedirResumo(t); return; }
    if (t.hasAttribute("data-resumo-ver")) { if (!t.disabled) verResumoDeNovo(t); return; }
    if (t.hasAttribute("data-os-menu")) { menuDaOs(t, t.getAttribute("aria-expanded") !== "true"); return; }
    if (t.getAttribute("data-acao")) {
      fecharMenusDaOs(false);
      acaoDaGaveta(t.getAttribute("data-acao"), t.getAttribute("data-os"), t);
      return;
    }
    if (t.getAttribute("data-mover")) {
      var d = t.closest("details");
      if (d) d.open = false;
      postar({ acao: "mover", de: G.estado, para: t.getAttribute("data-mover") }, { botao: t });
      return;
    }
    if (t.getAttribute("data-concluir")) { fecharMenusDaOs(false); abrirConcluir(t.getAttribute("data-concluir"), t); return; }
    if (t.hasAttribute("data-problema-editar")) { editarProblema(true); return; }
    if (t.hasAttribute("data-problema-cancelar")) { editarProblema(false); return; }
    if (t.hasAttribute("data-problema-salvar")) { salvarProblema(t); return; }
    if (t.hasAttribute("data-onde")) { marcarOnde(t); return; }
    if (t.hasAttribute("data-onde-cancelar")) { voltarOnde(); return; }
    if (t.hasAttribute("data-onde-salvar")) { salvarOnde(t); return; }
    if (t.hasAttribute("data-demanda")) abrirDemanda();
  });

  // o Fluxo da OS recolhe e abre no título; o navegador lembra (rodada 4)
  function recolherFluxo(bt) {
    var abrir = bt.getAttribute("aria-expanded") !== "true", corpo = $(bt.getAttribute("aria-controls"));
    bt.setAttribute("aria-expanded", abrir ? "true" : "false");
    if (corpo) corpo.hidden = !abrir;
    gravarPref(PREF_FLUXO, abrir ? "" : "recolhido");
  }

  // ── o menu de três pontos das linhas de OS da linha do tempo (o Desligar do caso, 05/12/2026; o Abrir a OS,
  //    06/12/2026; na linha do tempo desde a rodada 4): o padrão disclosure. Abre e fecha no botão; fecha com Esc (o foco
  //    volta ao botão, e a gaveta fica aberta) e com o clique fora; um aberto por vez ─────────────────────────────────
  function menuDaOs(bt, abrir) {
    fecharMenusDaOs(false);
    var lista = $(bt.getAttribute("aria-controls"));
    if (!lista || !abrir) return;
    lista.hidden = false;
    bt.setAttribute("aria-expanded", "true");
    ladoDaListaDaOs(bt, lista);
    var primeiro = lista.querySelector("a, button");
    if (primeiro) primeiro.focus();
  }
  /* Os três pontos moram na linha do tempo (rodada 4): a última linha fica rente ao pé do comentário, e o menu aberto
     para baixo saía da parte que rola (na bancada, a OS 18401 da Alfa, no fim do Histórico no Fracttal: só o "Abrir a
     OS" aparecia, o resto atrás do pé). Sem lugar embaixo e com lugar em cima, abre para cima; sem lugar nos dois, a
     gaveta rola até ele. */
  function ladoDaListaDaOs(bt, lista) {
    lista.classList.remove("e-os-lista--cima");
    var rola = bt.closest ? bt.closest(".q-det-corpo") : null;
    if (!rola || typeof lista.getBoundingClientRect !== "function") return;
    var r = rola.getBoundingClientRect(), l = lista.getBoundingClientRect(), b = bt.getBoundingClientRect();
    if (l.bottom <= r.bottom) return;
    if (b.top - r.top >= l.height + 8) lista.classList.add("e-os-lista--cima");
    else if (lista.scrollIntoView) lista.scrollIntoView({ block: "nearest" });
  }
  function fecharMenusDaOs(voltarFoco) {
    var aberto = null;
    det.querySelectorAll("[data-os-menu][aria-expanded=\"true\"]").forEach(function (b) {
      b.setAttribute("aria-expanded", "false");
      var l = $(b.getAttribute("aria-controls"));
      if (l) l.hidden = true;
      aberto = b;
    });
    if (aberto && voltarFoco) aberto.focus();
    return !!aberto;
  }
  // o Esc que fechou o menu (ou o campo do problema) não fecha a gaveta: a <dialog> pede o "cancel" logo depois do
  // keydown (no mesmo passo; o navegador que já não pede com o keydown cancelado não deixa a trava presa: ela solta já)
  var escSegura = false;
  function segurarEsc() {
    escSegura = true;
    setTimeout(function () { escSegura = false; }, 0);
  }
  det.addEventListener("keydown", function (ev) {
    if (ev.key !== "Escape") return;
    if (fecharMenusDaOs(true)) { ev.preventDefault(); ev.stopPropagation(); segurarEsc(); return; }
    // o Esc dentro do Concluir aberto numa linha fecha só o Concluir
    if (concNaLinha && jConc.contains(ev.target)) {
      ev.preventDefault(); ev.stopPropagation(); segurarEsc(); guardarConcluir(true);
    }
  }, true);
  det.addEventListener("cancel", function (ev) { if (escSegura) ev.preventDefault(); });
  document.addEventListener("click", function (ev) {
    if (!ev.target || !ev.target.closest || !ev.target.closest(".e-os-menu")) fecharMenusDaOs(false);
  });

  // o Mover para abre para o lado em que cabe (`ladoDoMenu`): sem rolagem para os lados, no desktop e a 375 px
  det.addEventListener("toggle", function (ev) {
    var d = ev.target;
    if (!d || !d.classList || !d.classList.contains("e-mover") || !d.open) return;
    var menu = d.querySelector(".e-mover-menu"), caixa = corpoDet.getBoundingClientRect();
    if (!menu) return;
    menu.classList.remove("e-mover-menu--dir");
    menu.style.maxWidth = "";
    var b = d.querySelector("summary").getBoundingClientRect();
    var l = ladoDoMenu(b.left, b.right, menu.getBoundingClientRect().width, caixa.left, caixa.right);
    menu.classList.toggle("e-mover-menu--dir", l.lado === "dir");
    if (l.max) menu.style.maxWidth = l.max + "px";
  }, true);

  // ── o problema editável (Levi, 05/12/2026): o lápis troca o texto pelo campo; Enter salva, Esc cancela (sem fechar a
  //    gaveta: a <dialog> fecha no Esc, e o Esc aqui é do campo) ─────────────────────────────────────────────────────
  function editarProblema(abrir) {
    var ed = corpoDet.querySelector("[data-problema-ed]"), txt = corpoDet.querySelector("[data-problema-txt]");
    var lapis = corpoDet.querySelector("[data-problema-editar]");
    if (!ed || !txt || !G) return;
    ed.hidden = !abrir;
    txt.hidden = abrir;
    if (lapis) lapis.setAttribute("aria-expanded", abrir ? "true" : "false");
    var inp = $("e-problema-txt");
    if (abrir) {
      inp.value = G.problema || "";
      dizer(ed.querySelector("[data-problema-msg]"), "");
      inp.focus();
      inp.select();
    } else if (lapis) lapis.focus();
  }
  function salvarProblema(botaoEl) {
    var ed = corpoDet.querySelector("[data-problema-ed]");
    if (!ed || !G) return;
    var msg = ed.querySelector("[data-problema-msg]"), inp = $("e-problema-txt");
    var dados = dadosDoProblema(inp.value, G.problema);
    if (typeof dados === "string") { dizer(msg, dados); inp.focus(); return; }
    postar(dados, { msg: msg, botao: botaoEl || ed.querySelector("[data-problema-salvar]") });
  }
  corpoDet.addEventListener("keydown", function (ev) {
    if (!ev.target || ev.target.id !== "e-problema-txt") return;
    if (ev.key === "Enter") { ev.preventDefault(); salvarProblema(); }
    else if (ev.key === "Escape") { ev.preventDefault(); ev.stopPropagation(); segurarEsc(); editarProblema(false); }
  });

  // ── onde está o problema (rodada 5): o chip troca na hora; o Salvar e o Cancelar só com a escolha diferente da salva ──
  function blocoOnde() { return corpoDet.querySelector("[data-onde-bloco]"); }
  function ondeMarcados() {
    var b = blocoOnde();
    return b ? [].slice.call(b.querySelectorAll("[data-onde][aria-pressed=\"true\"]")).map(function (x) {
      return x.getAttribute("data-onde");
    }) : [];
  }
  function ondeMudou() {
    var b = blocoOnde();
    if (!b || !G) return;
    var m = ondeMarcados(), acoesEl = b.querySelector("[data-onde-acoes]"), nada = b.querySelector("[data-onde-nada]");
    if (acoesEl) acoesEl.hidden = ordemDosCanais(m).join() === ordemDosCanais(G.onde).join();
    if (nada) nada.hidden = m.length > 0;
    dizer(b.querySelector("[data-onde-msg]"), "");
  }
  function marcarOnde(bt) {
    bt.setAttribute("aria-pressed", bt.getAttribute("aria-pressed") === "true" ? "false" : "true");
    ondeMudou();
  }
  function voltarOnde() {
    var b = blocoOnde(), salvos = ordemDosCanais(G && G.onde);
    if (!b) return;
    [].forEach.call(b.querySelectorAll("[data-onde]"), function (x) {
      x.setAttribute("aria-pressed", salvos.indexOf(x.getAttribute("data-onde")) >= 0 ? "true" : "false");
    });
    ondeMudou();
  }
  function salvarOnde(bt) {
    var b = blocoOnde();
    if (!b || !G) return;
    var msg = b.querySelector("[data-onde-msg]"), dados = dadosDoOnde(ondeMarcados(), G.onde);
    if (typeof dados === "string") { dizer(msg, dados); return; }
    postar(dados, { msg: msg, botao: bt });
  }

  function acaoDaGaveta(acao, folio, botaoEl) {
    var g = G;
    if (acao === "confirmar") abrirConfirmar(g);
    else if (acao === "resolver") abrirResolver(g);
    else if (acao === "desligar_os") {
      if (confirm("Desligar a OS " + folio + " do caso? Ela continua no Fracttal; só sai deste caso.")) {
        postar({ acao: "desligar_os", os_folio: folio }, { botao: botaoEl });
      }
    } else if (acao === "ligar_os") {
      abrirCampo(g, { titulo: "Ligar outra OS", rotulo: "Nº da OS no Fracttal", placeholder: "Ex.: 18431", numerico: true,
        desc: g.usina + ": a OS que já existe no Fracttal entra no caso como OS pai (a de outro ativo também).",
        ok: "Ligar", obrigatorio: "Digite o número da OS (só os algarismos, como 18431).",
        enviar: function (v) { return { acao: "ligar_os", os_folio: v }; } });
    } else if (acao === "etm") {
      abrirCampo(g, { titulo: "A ETM do caso", rotulo: "ETM", lista: g.etms, ok: "Salvar", obrigatorio: "Escolha a ETM.",
        desc: g.usina + " tem " + (g.etms || []).length + " ETMs no Fracttal: qual está com o problema?",
        enviar: function (v) { return { acao: "etm", etm: v }; } });
    } else if (acao === "diagnostico") {
      abrirCampo(g, { titulo: "Diagnóstico", rotulo: "Diagnóstico", ok: "Salvar", obrigatorio: "Escolha o diagnóstico.",
        lista: (g.diagnosticos || []).map(function (d) { return d[1]; }), novo: NOVO_DIAG,
        desc: g.usina + (g.estado === "abe" ? ": com o diagnóstico, o caso vai para Em tratamento." : ".") +
          " Não está na lista? Digite o nome e escolha \"Adicionar\".",
        enviar: function (v, inp) {
          var d = pedidoDoDiagnostico(g.diagnosticos, v, inp.getAttribute("data-novo-escolhido"));
          if (d === null || typeof d === "string") return d || "Escolha o diagnóstico.";
          d.acao = "diagnostico";
          return d;
        } });
    } else if (acao === "reabrir") {
      abrirCampo(g, { titulo: "Reabrir o caso", rotulo: "Por que reabre (opcional)", ok: "Reabrir",
        desc: g.usina + ": o caso volta para Aberto, com um ciclo novo; os ciclos de antes ficam na linha do tempo.",
        enviar: function (v) { return { acao: "reabrir", texto: v }; } });
    }
  }

  // ── a janela de um campo ───────────────────────────────────────────────────────────────────────────────────────────
  var jCampo = $("j-campo"), cfgCampo = null;
  function campoDaVez() { return cfgCampo && cfgCampo.lista ? $("j-campo-lista") : $("j-campo-texto"); }
  function abrirCampo(g, cfg) {
    cfgCampo = cfg;
    cfgCampo.g = g;
    $("j-campo-t").textContent = cfg.titulo;
    jCampo.querySelector("[data-j-desc]").textContent = cfg.desc || "";
    jCampo.querySelectorAll("[data-j-rotulo]").forEach(function (s) { s.textContent = cfg.rotulo; });
    jCampo.querySelector("[data-j-com-lista]").hidden = !cfg.lista;
    jCampo.querySelector("[data-j-sem-lista]").hidden = !!cfg.lista;
    var inp = campoDaVez();
    inp.value = "";
    // o "Adicionar «nome»" só no campo que cria (o diagnóstico); a ETM escolhe só entre as do Fracttal
    if (cfg.lista && cfg.novo) inp.setAttribute("data-novo", cfg.novo); else inp.removeAttribute("data-novo");
    inp.removeAttribute("data-novo-escolhido");
    if (cfg.lista) usarLista(inp, cfg.lista);
    else {
      inp.placeholder = cfg.placeholder || "";
      inp.setAttribute("inputmode", cfg.numerico ? "numeric" : "text");
    }
    $("j-campo-ok").textContent = cfg.ok || "Salvar";
    dizer(msgDe(jCampo), "");
    abrirJanela(jCampo);
    inp.focus();
  }
  function enviarCampo() {
    if (!cfgCampo) return;
    var inp = campoDaVez(), v = inp.value.trim(), msg = msgDe(jCampo);
    if (!v && cfgCampo.obrigatorio) { dizer(msg, cfgCampo.obrigatorio); inp.focus(); return; }
    var dados = cfgCampo.enviar(v, inp);
    if (typeof dados === "string") { dizer(msg, dados); inp.focus(); return; }
    postar(dados, { caso: cfgCampo.g.caso_id, usina: cfgCampo.g.usina, msg: msg, botao: $("j-campo-ok") });
  }
  $("j-campo-ok").addEventListener("click", enviarCampo);
  $("j-campo-texto").addEventListener("keydown", function (ev) {
    if (ev.key === "Enter") { ev.preventDefault(); enviarCampo(); }
  });

  // ── o Confirmar (abrir a OS pai, ligar uma que existe ou sem OS agora; a ETM digitável quando há 2+) ─────────────────
  var jConf = $("j-confirmar"), confG = null;
  function abrirConfirmar(g) {
    confG = g;
    var etms = g.etms || [], varias = etms.length >= 2;
    jConf.querySelector("[data-j-desc]").textContent = g.usina + (g.cliente ? " · " + g.cliente : "") +
      ": abra a OS pai no Criar OS, ligue uma OS que já existe no Fracttal ou confirme sem OS agora.";
    jConf.querySelector("[data-j-etm]").hidden = !varias;
    var etm = $("j-confirmar-etm");
    etm.value = "";
    if (varias) usarLista(etm, etms);
    var obs = jConf.querySelector("[data-j-obs]");
    // o problema escrito (ou o texto de quem apontou), o mesmo que o servidor põe na observação do Criar OS
    obs.textContent = etms.length ? "Vai para a OS: Caso de ETM · " + g.usina + (g.problema ? ": " + g.problema : "")
      : "ETM sem cadastro no Fracttal: não há ETM para abrir ou ligar a OS; confirme sem OS.";
    obs.hidden = false;
    jConf.querySelector("[data-j-os]").hidden = true;
    $("j-confirmar-os").value = "";
    jConf.querySelectorAll("[data-confirma=\"abrir\"], [data-confirma=\"ligar\"]").forEach(function (b) { b.disabled = !etms.length; });
    dizer(msgDe(jConf), "");
    abrirJanela(jConf);
    (varias ? etm : jConf.querySelector("[data-confirma=\"abrir\"]")).focus();
  }
  jConf.addEventListener("click", function (ev) {
    var b = ev.target && ev.target.closest ? ev.target.closest("[data-confirma]") : null;
    if (!b || !confG) return;
    var modo = b.getAttribute("data-confirma"), msg = msgDe(jConf), etms = confG.etms || [];
    var dados = { acao: "confirmar", modo: modo }, etm = $("j-confirmar-etm").value.trim();
    if (etms.length >= 2) {
      if (!etm) { dizer(msg, "A usina tem " + etms.length + " ETMs no Fracttal: escolha qual."); $("j-confirmar-etm").focus(); return; }
      dados.etm = etm;
    }
    if (modo === "ligar") {
      var campoOs = jConf.querySelector("[data-j-os]"), folio = $("j-confirmar-os").value.trim();
      if (campoOs.hidden) { campoOs.hidden = false; dizer(msg, ""); $("j-confirmar-os").focus(); return; }
      if (!folio) { dizer(msg, "Digite o número da OS (só os algarismos, como 18431)."); $("j-confirmar-os").focus(); return; }
      dados.os_folio = folio;
    }
    postar(dados, { caso: confG.caso_id, usina: confG.usina, msg: msg, botao: b, semCaso: confG.doArrasto });
  });

  // ── o Resolver: o diagnóstico (preenchido com o do caso) e o comentário, os dois obrigatórios (Levi, 05/12/2026); o
  //    botão fica desligado até ter o texto, e o diagnóstico que falta é dito ao clicar, com a frase do servidor ────────
  var jRes = $("j-resolver"), resG = null, resTxt = $("j-resolver-txt"), resOk = $("j-resolver-ok");
  var resDiag = $("j-resolver-diag");
  function abrirResolver(g) {
    resG = g;
    jRes.querySelector("[data-j-desc]").textContent = g.usina + (g.cliente ? " · " + g.cliente : "") + " · " + g.estado_nome;
    usarLista(resDiag, (g.diagnosticos || []).map(function (d) { return d[1]; }));
    resDiag.removeAttribute("data-novo-escolhido");
    resDiag.value = diagnosticoDaJanela(g);
    resTxt.value = "";
    resOk.disabled = true;
    dizer(msgDe(jRes), "");
    abrirJanela(jRes);
    (resDiag.value ? resTxt : resDiag).focus();
  }
  resTxt.addEventListener("input", function () { resOk.disabled = !resTxt.value.trim(); });
  resOk.addEventListener("click", function () {
    if (!resG) return;
    var dados = dadosDoResolver(resG.diagnosticos, resDiag.value, resDiag.getAttribute("data-novo-escolhido"), resTxt.value);
    if (typeof dados === "string") {
      dizer(msgDe(jRes), dados);
      (dados === SEM_TEXTO_RESOLVER ? resTxt : resDiag).focus();
      return;
    }
    postar(dados, { caso: resG.caso_id, usina: resG.usina, msg: msgDe(jRes), botao: resOk, semCaso: resG.doArrasto });
  });

  // a janela que o arrastar pede (o sugerido solto no Aberto, o caso solto no Resolvido): o caso lido sem a linha do tempo
  function abrirJanelaDoArrasto(janela, caso) {
    pedir(urlCaso(caso, "?linha=0")).then(function (x) {
      if (!x.r.ok) { avisar(erroDe(x)); return; }
      var g = x.j;
      g.doArrasto = !det.open;
      if (janela === "confirmar") abrirConfirmar(g);
      else if (janela === "resolver") abrirResolver(g);
    }, function () { avisar(FALHOU_REDE); });
  }

  // ── o arrastar (o do Quadro da semana do PCM): só o cartão de quem age é arrastável ─────────────────────────────────
  var arrastando = null;
  function limparArrasto() {
    arrastando = null;
    document.querySelectorAll(".e-arrastando").forEach(function (x) { x.classList.remove("e-arrastando"); });
    document.querySelectorAll(".q-col--alvo").forEach(function (x) { x.classList.remove("q-col--alvo"); });
  }
  function colunaDe(ev) { return ev.target && ev.target.closest ? ev.target.closest(".q-col[data-estado]") : null; }
  document.addEventListener("dragstart", function (ev) {
    var c = ev.target && ev.target.closest ? ev.target.closest(".q-cartao[draggable=\"true\"]") : null;
    if (!c) return;
    var col = c.closest(".q-col[data-estado]");
    arrastando = { id: c.getAttribute("data-caso"), de: col ? col.getAttribute("data-estado") : "" };
    c.classList.add("e-arrastando");
    try { ev.dataTransfer.effectAllowed = "move"; ev.dataTransfer.setData("text/plain", arrastando.id); } catch (e) { /* sem dataTransfer */ }
  });
  document.addEventListener("dragend", limparArrasto);
  document.addEventListener("dragover", function (ev) {
    if (!arrastando) return;
    var col = colunaDe(ev);
    if (!col) return;
    ev.preventDefault();
    try { ev.dataTransfer.dropEffect = "move"; } catch (e) { /* sem dataTransfer */ }
    document.querySelectorAll(".q-col--alvo").forEach(function (x) { if (x !== col) x.classList.remove("q-col--alvo"); });
    col.classList.add("q-col--alvo");
  });
  document.addEventListener("dragleave", function (ev) {
    var col = colunaDe(ev);
    if (col && !(ev.relatedTarget && col.contains(ev.relatedTarget))) col.classList.remove("q-col--alvo");
  });
  document.addEventListener("drop", function (ev) {
    if (!arrastando) return;
    var col = colunaDe(ev), c = arrastando;
    limparArrasto();
    if (!col) return;
    ev.preventDefault();
    var s = soltar(c.de, col.getAttribute("data-estado"));
    if (s.tipo === "aviso") avisar(s.aviso);
    else if (s.tipo === "janela") abrirJanelaDoArrasto(s.janela, c.id);
    else if (s.tipo === "post") postar(s.dados, { caso: c.id, usina: (D.casos[c.id] || {}).usina || "", semCaso: true });
  });

  // ── o comentário: sempre no caso, o livro dos casos (Levi, 06/12/2026: "o 'Comentar em' não importa [...] Deixe só
  //    comentário mesmo"). A rota que comenta numa OS segue no servidor para quem já a usa; a gaveta não a oferece ──────
  var comOk = $("e-com-ok"), comTxt = $("e-com-txt");
  // o campo cresce com o texto até umas 4 linhas (o max-height do etm.css) e depois rola por dentro (rodada 4)
  function crescerComentario() {
    if (!comTxt || !comTxt.style) return;
    comTxt.style.height = "auto";
    if (comTxt.scrollHeight) comTxt.style.height = (comTxt.scrollHeight + 2) + "px";
  }
  comTxt.addEventListener("input", crescerComentario);
  comOk.addEventListener("click", function () {
    if (!G) return;
    var g = G, txt = $("e-com-txt").value.trim(), msg = $("e-com-msg");
    if (!txt) { dizer(msg, "Escreva o comentário antes de salvar."); $("e-com-txt").focus(); return; }
    comOk.disabled = true;
    dizer(msg, "Salvando…", null, true);
    pedir(urlCaso(g.caso_id), { acao: "comentar", texto: txt }).then(function (x) {
      comOk.disabled = false;
      if (!x.r.ok) { dizer(msg, erroDe(x), x.j.login); return; }
      $("e-com-txt").value = "";
      crescerComentario();
      dizer(msg, "");
      avisar(x.j.mensagem || "Comentário salvo.");
      if (G && G.caso_id === g.caso_id) lerCaso(g.caso_id, false);     // a linha do tempo com o comentário novo
    }, function () { comOk.disabled = false; dizer(msg, FALHOU_REDE); });
  });

  // ── o Concluir no Fracttal da OS pai aberta: as tarefas lidas na sessão da pessoa, a data fim de cada uma. Desde a
  //    rodada 4 (Levi, 06/12/2026) abre logo abaixo da linha de OS que o chamou, e não numa janela por cima ─────────────
  var jConc = $("j-concluir"), tarefasEl = jConc.querySelector("[data-j-tarefas]"), concOk = $("j-concluir-ok"), conc = null;
  var casaConc = jConc.parentNode, concNaLinha = false;
  // o Concluir volta para a casa dele (escondido): antes de a linha do tempo ser redesenhada, no Cancelar e no Esc
  function guardarConcluir(focar) {
    if (!concNaLinha) return;
    concNaLinha = false;
    var linha = jConc.closest ? jConc.closest(".e-tl-os") : null;
    jConc.hidden = true;
    conc = null;
    if (casaConc && jConc.parentNode !== casaConc) casaConc.appendChild(jConc);
    var bt = focar && linha ? linha.querySelector("[data-os-menu]") : null;
    if (bt) bt.focus();
  }
  function tirarConcluir() {
    if (!concNaLinha || !conc) return "";
    if (casaConc && jConc.parentNode !== casaConc) casaConc.appendChild(jConc);
    return conc.os.folio;
  }
  function voltarConcluir(folio) {
    if (!folio) return;
    var lugar = tlDet.querySelector("[data-conc-lugar=\"" + folio + "\"]");
    if (lugar) lugar.appendChild(jConc); else guardarConcluir();
  }
  function urlConcluir(o) { return rota("/os/_nexus/etm/os/") + encodeURIComponent(o.wid) + "/concluir"; }
  function agoraCampo() {
    var d = new Date();
    d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
    return d.toISOString().slice(0, 16);
  }
  function campoData(rotulo, valor, chave) {
    var l = el("label", "e-campo"), i = el("input", "gc-campo");
    l.appendChild(el("span", null, rotulo));
    i.type = "datetime-local";
    i.value = valor || "";
    i.setAttribute("data-k", chave);
    l.appendChild(i);
    return { rotulo: l, input: i };
  }
  function desenharTarefas(j) {
    var itens = [el("p", "e-jan-d", "A data fim de cada tarefa é obrigatória. Sem início no Fracttal, o sugerido vem de " +
      (j.origem_inicio || "a criação da OS") + " (pode mudar).")];
    var trava = false;
    (j.tarefas || []).forEach(function (t) {
      var row = el("div", "e-conc-t");
      row.setAttribute("data-id", t.id);
      row.appendChild(el("span", "e-conc-nome", t.rotulo));
      if (t.feita) { row.appendChild(el("span", "e-conc-ok", "já tem fim no Fracttal (" + t.fim + ")")); itens.push(row); return; }
      var ini = campoData("Início", t.inicio || t.sugerido, "inicio"), fim = campoData("Fim (obrigatório)", "", "fim");
      if (t.inicio) { ini.input.readOnly = true; ini.input.title = "O início que a tarefa já tem no Fracttal"; }
      fim.input.required = true;
      fim.input.max = agoraCampo();
      row.appendChild(ini.rotulo);
      row.appendChild(fim.rotulo);
      if (t.faltam && t.faltam.length) {
        trava = true;
        row.appendChild(el("span", "e-conc-falta", "Checklist obrigatório sem resposta: " + t.faltam.slice(0, 3).join(", ") +
          ". Responda na página da OS antes."));
      }
      itens.push(row);
    });
    tarefasEl.replaceChildren.apply(tarefasEl, itens);
    concOk.disabled = trava;
  }
  function abrirConcluir(folio, origem) {
    var g = G, o = ((g && g.oss) || []).filter(function (x) { return x.folio === folio; })[0];
    if (!o || !o.wid) return;
    guardarConcluir();
    var linha = origem && origem.closest ? origem.closest(".e-tl-os") : null;
    var lugar = linha ? linha.querySelector("[data-conc-lugar]") : null;
    var minha = conc = { os: o, caso: g.caso_id, usina: g.usina };
    jConc.querySelector("[data-j-desc]").textContent = "OS " + o.folio + (o.titulo ? " · " + o.titulo : "") +
      ": cada tarefa fecha com a data fim que você puser, e a OS fica concluída no Fracttal.";
    var abrirOs = jConc.querySelector("[data-j-abrir-os]");
    abrirOs.href = o.url;
    abrirOs.setAttribute("data-abrir-os", o.folio);
    tarefasEl.replaceChildren(el("p", "e-jan-d", "Lendo as tarefas no Fracttal…"));
    concOk.disabled = true;
    $("j-concluir-txt").value = "";
    dizer(msgDe(jConc), "");
    if (lugar) lugar.appendChild(jConc);
    jConc.hidden = false;
    concNaLinha = true;
    try { jConc.scrollIntoView({ block: "nearest" }); } catch (e) { /* sem rolagem */ }
    var titulo = $("j-concluir-t");
    if (titulo) { titulo.setAttribute("tabindex", "-1"); titulo.focus(); }
    pedir(urlConcluir(o) + "?folio=" + encodeURIComponent(o.folio)).then(function (x) {
      if (conc !== minha) return;
      if (!x.r.ok) { tarefasEl.replaceChildren(); dizer(msgDe(jConc), erroDe(x), x.j.login); return; }
      desenharTarefas(x.j);
    }, function () { if (conc === minha) dizer(msgDe(jConc), FALHOU_REDE); });
  }
  concOk.addEventListener("click", function () {
    var c = conc, msg = msgDe(jConc);
    if (!c) return;
    var tarefas = [], falta = "";
    tarefasEl.querySelectorAll(".e-conc-t").forEach(function (row) {
      var i = row.querySelector("[data-k=\"inicio\"]"), f = row.querySelector("[data-k=\"fim\"]");
      if (!f) return;
      if (!f.value && !falta) falta = row.querySelector(".e-conc-nome").textContent;
      tarefas.push({ id: row.getAttribute("data-id"), inicio: i ? i.value : "", fim: f.value });
    });
    if (falta) { dizer(msg, "Falta a data fim da tarefa \"" + falta + "\"."); return; }
    if (!confirm("Concluir a OS " + c.os.folio + " no Fracttal? Cada tarefa fecha com a data fim que você pôs e a OS fica " +
      "concluída lá. Não dá para desfazer pelo Nexus.")) return;
    concOk.disabled = true;
    dizer(msg, "Concluindo no Fracttal…", null, true);
    pedir(urlConcluir(c.os), { folio: String(c.os.folio), comentario: $("j-concluir-txt").value.trim(), tarefas: tarefas })
      .then(function (x) {
        if (!x.r.ok) { concOk.disabled = false; dizer(msg, erroDe(x), x.j.login); return; }
        recarregar(c.usina + ": " + (x.j.mensagem || "OS " + c.os.folio + " concluída no Fracttal."), c.caso);
      }, function () {
        concOk.disabled = false;
        dizer(msg, "Não consegui falar com o Nexus: confira a OS no Fracttal antes de tentar de novo.");
      });
  });

  // ── a Nova demanda da usina (a da Caixa de entrada; o formulário vai pelo navegador e a Caixa volta para cá) ──────────
  var jDm = $("j-demanda"), dmF = $("j-demanda-form"), DM = null;
  function campoDm(k) { return dmF.querySelector("[data-dm=\"" + k + "\"]"); }
  function rotOs(x) { return "OS " + x.os + " · " + (x.titulo || "(sem título)"); }
  function abrirDemanda() {
    var g = G;
    if (!g || !g.demanda_usina) return;
    dmF.reset();
    DM = null;
    $("j-demanda-t").textContent = "Nova demanda · " + g.usina;
    jDm.querySelector("[data-dm-usina]").textContent = "";
    dizer(msgDe(jDm), "Lendo…", null, true);
    abrirJanela(jDm);
    pedir(BASE + "/usina/demanda?usina=" + encodeURIComponent(g.demanda_usina)).then(function (x) {
      if (!jDm.open || G !== g) return;
      if (!x.r.ok) { dizer(msgDe(jDm), erroDe(x)); return; }
      DM = x.j;
      dizer(msgDe(jDm), "");
      dmF.action = DM.acao;
      dmF.elements.codigo.value = DM.codigo;
      dmF.elements.novo_id.value = DM.novo_id;
      dmF.elements.para_setor_id.value = DM.setor_id;
      dmF.elements.usinas.disabled = !DM.usina;
      dmF.elements.usinas.value = DM.usina ? DM.usina[0] : "";
      jDm.querySelector("[data-dm-usina]").textContent = DM.usina ? DM.usina[1]
        : "sem usina (nenhuma OS aberta dela no retrato do Fracttal)";
      usarLista(campoDm("pessoa"), DM.pessoas.map(function (p) { return p.nome; }));
      usarLista(campoDm("tema"), DM.temas.map(function (t) { return t.nome; }));
      usarLista(campoDm("os"), DM.oss.map(rotOs));
      var tp = DM.temas.filter(function (t) { return t.tema_id === DM.tema_padrao; })[0];
      campoDm("tema").value = tp ? tp.nome : "";
      campoDm("os").value = DM.oss.length === 1 ? rotOs(DM.oss[0]) : "";
      campoDm("os").placeholder = DM.oss.length ? "Sem OS" : "Nenhuma OS aberta dela no retrato";
      dmF.elements.titulo.maxLength = DM.limites.titulo;
      dmF.elements.descricao.maxLength = DM.limites.texto;
      dmF.elements.titulo.value = "ETM " + g.usina;
      campoDm("pessoa").focus();
    }, function () { dizer(msgDe(jDm), FALHOU_REDE); });
  }
  dmF.addEventListener("submit", function (ev) {
    var msg = msgDe(jDm);
    if (!DM) { ev.preventDefault(); dizer(msg, "Espere a janela terminar de ler."); return; }
    var igual = function (a, b) { return semAcento(a) === semAcento(b); };
    var p = DM.pessoas.filter(function (x) { return igual(x.nome, campoDm("pessoa").value); })[0];
    var tm = DM.temas.filter(function (x) { return igual(x.nome, campoDm("tema").value); })[0];
    var osTxt = campoDm("os").value.trim();
    var oo = osTxt ? DM.oss.filter(function (x) { return igual(rotOs(x), osTxt) || x.os === osTxt.replace(/\D/g, ""); })[0] : null;
    if (!p) { ev.preventDefault(); dizer(msg, "Escolha a pessoa da lista (só quem é da Performance)."); campoDm("pessoa").focus(); return; }
    if (!tm) { ev.preventDefault(); dizer(msg, "Escolha um tema da lista."); campoDm("tema").focus(); return; }
    if (osTxt && !oo) { ev.preventDefault(); dizer(msg, "Escolha a OS da lista, ou deixe em branco."); campoDm("os").focus(); return; }
    dmF.elements.para_hmac.value = p.hmac;
    dmF.elements.tema_id.value = tm.tema_id;
    dmF.elements.os.value = oo ? oo.os : "";
  });

  // ── o Apontar problema (todos com a tela; pede a pessoa do login) ──────────────────────────────────────────────────
  var USINAS = [];
  try { USINAS = JSON.parse(($("etm-usinas") || {}).textContent || "[]") || []; } catch (e) { USINAS = []; }
  var listaUs = $("etm-l-usinas");
  if (listaUs) listaUs.textContent = JSON.stringify(USINAS.map(function (u) { return u.rotulo; }));
  // a usina digitada: o rótulo inteiro; senão a única que começa com o que foi digitado ("Usina Beta" acha "Usina Beta ·
  // Cliente X")
  function acharUsina(texto) {
    var t = semAcento(texto);
    if (!t) return null;
    var igual = USINAS.filter(function (u) { return semAcento(u.rotulo) === t; });
    if (igual.length) return igual[0];
    var comeca = USINAS.filter(function (u) { return semAcento(u.rotulo).indexOf(t) === 0; });
    return comeca.length === 1 ? comeca[0] : null;
  }
  var jAp = $("j-apontar"), btAp = $("bt-apontar"), apOk = $("j-apontar-ok");
  if (btAp) {
    btAp.addEventListener("click", function () {
      if (!D.pessoa) {
        avisar("Entre com o seu login (Microsoft ou Fracttal) para apontar: a senha de administrador não diz quem é a pessoa.");
        return;
      }
      $("j-apontar-usina").value = "";
      $("j-apontar-txt").value = "";
      dizer(msgDe(jAp), "");
      abrirJanela(jAp);
      $("j-apontar-usina").focus();
    });
  }
  apOk.addEventListener("click", function () {
    var msg = msgDe(jAp), u = acharUsina($("j-apontar-usina").value), txt = $("j-apontar-txt").value.trim();
    if (!u) { dizer(msg, "Escolha a usina na lista."); $("j-apontar-usina").focus(); return; }
    if (!txt) { dizer(msg, "Escreva o que você viu na ETM."); $("j-apontar-txt").focus(); return; }
    apOk.disabled = true;
    pedir(BASE + "/apontar", { usina_id: u.id, texto: txt }).then(function (x) {
      apOk.disabled = false;
      if (!x.r.ok) { dizer(msg, erroDe(x)); return; }
      recarregar(x.j.mensagem, x.j.caso_id);
    }, function () { apOk.disabled = false; dizer(msg, FALHOU_REDE); });
  });

  /* O Esc dentro do painel (o teclado na moldura não chega aqui): a página da OS embutida avisa por mensagem
     (base_embutido.html), e o Esc fecha a gaveta e o painel, como o Esc na gaveta. Só a mensagem da moldura do painel, da
     mesma origem. */
  if (W) {
    W.addEventListener("message", function (ev) {
      if (ev.origin !== location.origin || !rxMoldura || ev.source !== rxMoldura.contentWindow) return;
      if (ev.data && ev.data.nexus === "embutido-esc" && det.open) det.close();
    });
    // a tela que fica estreita (a janela encolhida) tira o painel; a que alarga não o reabre sozinha (seria outra
    // leitura no Fracttal): o botão "Raio X da OS" aparece
    W.addEventListener("resize", function () {
      if (rxOs && !telaLarga()) fecharRaiox(false);
      else marcarRaiox();
    });
  }
  /* O teclado do celular (rodada 4: "Também a 375 px [...] com o teclado do celular aberto, o campo não pode sumir"): o
     teclado encolhe só a área visível (visualViewport), e a gaveta, presa à janela inteira, deixaria o pé com o comentário
     atrás dele. Com a área visível menor, a gaveta fica do tamanho dela. */
  function ajustarAoTeclado() {
    var vv = W && W.visualViewport;
    if (!det.style) return;
    var menor = !!vv && det.open && vv.height < W.innerHeight - 1;
    det.style.height = menor ? vv.height + "px" : "";
    det.style.top = menor ? vv.offsetTop + "px" : "";
  }
  if (W && W.visualViewport) {
    W.visualViewport.addEventListener("resize", ajustarAoTeclado);
    W.visualViewport.addEventListener("scroll", ajustarAoTeclado);
  }

  // o caso pedido no endereço (`?caso=`, a volta de uma ação) abre ao carregar; o Raio X que estava aberto volta junto,
  // só se a volta for deste caso. A guardada sai SEMPRE ao carregar: a de uma volta que não reabriu caso nenhum não fica
  // esperando para abrir noutro (revisão da rodada 4, 07/12/2026)
  var volta = null;
  try { volta = JSON.parse(sessionStorage.getItem(VOLTA_RAIOX) || "null"); } catch (e) { volta = null; }
  try { sessionStorage.removeItem(VOLTA_RAIOX); } catch (e) { /* sem sessionStorage */ }
  // o endereço guardado da volta só vale se for um caminho DESTE site; senão a volta abre o caminho padrão da OS.
  // Re-revisão da rodada 4 (07/12/2026): o teste "começa com uma barra só" deixava passar "/\outro.site/x" (o navegador
  // lê "/\" como "//") e "/<tab>/outro.site" (o leitor de endereço tira o tab e a quebra de linha). Agora: sem barra
  // invertida, sem espaço nem caractere de controle, e a origem do endereço resolvido tem de ser a desta página
  function caminhoDaqui(u) {
    u = String(u || "");
    if (u.charAt(0) !== "/" || /[\\\s\u0000-\u001f\u007f]/.test(u)) return "";
    try {
      var x = new URL(u, location.origin);
      return x.origin === location.origin && x.pathname.charAt(0) === "/" ? u : "";
    } catch (e) { return ""; }
  }
  if (D.caso) {
    var daqui = volta && typeof volta === "object" && String(volta.caso || "") === String(D.caso);
    abrirCaso(D.caso, null, daqui ? String(volta.os || "") : "", daqui ? caminhoDaqui(volta.url) : "");
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
