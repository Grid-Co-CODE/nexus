/* static/campo-aprovacao.js — o que a Aprovação de OS ganhou da Verificação de OS (22/12/2026, o esboço que o Levi aprovou:
   "pode construir"): as quatro abas e, na barra lateral, o Devolver ao técnico, o Aguardar cliente ou setor, o Voltar para
   decidir, a leitura na hora da OS sem nota, as sugestões de preenchimento e a análise com IA.

   O quadro, a barra lateral e o Aprovar moram no script da própria tela, que deixa aqui o `window.ApqTela`. A nota, as
   colunas e a mensagem vêm prontas do servidor; as regras do navegador (`campo-verificacao-os-regras.js`) ficam para as
   sugestões e o texto da IA. Nada daqui grava no Fracttal. */
(function () {
  "use strict";
  var T = window.ApqTela, R = window.VerificacaoOS;
  if (!T) return;
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var BASE = nexusRota("/t/campo/aprovacao/");
  var atual = null, velhas = false;          // o cartão ou a linha aberta; as abas ficaram para trás do que se fez aqui

  function el(tag, classe, texto) {
    var e = document.createElement(tag);
    if (classe) e.className = classe;
    if (texto != null) e.textContent = texto;
    return e;
  }
  // a resposta de erro vira a frase da tela; a sessão que acabou chega como a página de entrar (200 em HTML)
  function postar(rota, corpo) {
    return T.pedir(BASE + rota, corpo).then(function (r) {
      if (r.redirected) throw new Error(T.sessao);
      if (!r.json) throw new Error("O Nexus não respondeu agora. Tente de novo em instantes.");
      if (!r.ok || !r.j.ok) throw new Error(r.j.erro || "Não consegui gravar agora. Tente de novo.");
      return r.j;
    }, function () { throw new Error("Não consegui falar com o Nexus. Confira a internet e tente de novo."); });
  }
  function copiar(texto) {
    if (!navigator.clipboard || !window.isSecureContext) return Promise.resolve(false);
    return navigator.clipboard.writeText(texto).then(function () { return true; }, function () { return false; });
  }
  var tempo = null;
  function recado(txt) {
    var r = $("[data-vq-recado]");
    r.textContent = txt; r.hidden = false;
    clearTimeout(tempo);
    tempo = setTimeout(function () { r.hidden = true; }, 6000);
  }

  /* ── as abas ──────────────────────────────────────────────────────────────────────────────────────────────── */
  function irPara(aba, noEndereco) {
    if (!$('[data-vq-parte="' + aba + '"]')) aba = "decidir";
    $$("[data-vq-parte]").forEach(function (p) { p.hidden = p.getAttribute("data-vq-parte") !== aba; });
    $$("[data-vq-abas] a").forEach(function (a) {
      if (a.getAttribute("data-aba") === aba) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
    $("[data-vq-filtros]").hidden = aba === "criterios";      // as regras não dependem do filtro
    var campo = $("[data-vq-aba]");
    campo.value = aba; campo.disabled = aba === "decidir";
    if (noEndereco) {
      var u = new URL(location.href);
      if (aba === "decidir") u.searchParams.delete("aba"); else u.searchParams.set("aba", aba);
      history.replaceState(null, "", u.href);
    }
    // aprovar tira a OS da tela na hora, e a conta do Painel é do servidor: ela se refaz quando a pessoa olha
    if (velhas && (aba === "painel" || aba === "esperando")) { velhas = false; T.abas().catch(function () { velhas = true; }); }
  }
  $("[data-vq-abas]").addEventListener("click", function (ev) {
    var a = ev.target.closest("a[data-aba]");
    if (!a || ev.ctrlKey || ev.metaKey || ev.shiftKey) return;
    ev.preventDefault();
    T.fechar();
    irPara(a.getAttribute("data-aba"), true);
  });
  document.addEventListener("click", function (ev) {
    if (ev.target.closest("[data-apq-aprovar], [data-apq-aprovar-de], [data-apq-lote]")) velhas = true;
  });

  /* ── a barra lateral ──────────────────────────────────────────────────────────────────────────────────────── */
  function rosto(nome) {
    $$("[data-vq-rosto]", T.pe).forEach(function (f) { f.hidden = f.getAttribute("data-vq-rosto") !== nome; });
    dizer("");
    var campo = nome !== "botoes" && $('[data-vq-rosto="' + nome + '"] textarea, [data-vq-rosto="' + nome + '"] input', T.pe);
    if (campo) campo.focus();
  }
  function dizer(txt) {
    var m = $("[data-vq-msg]", T.pe);
    if (!m) return;
    m.hidden = !txt; m.className = "apq-msg cn-t-critico"; m.textContent = txt || "";
  }
  function dadosDaTela() {
    var s = $("[data-vq-dados]", T.corpo);
    try { return s ? JSON.parse(s.textContent) : null; } catch (e) { return null; }
  }
  // a OS como as regras a montam: das tarefas da fila, da leitura dela e do pedaço do índice de falhas das parecidas
  function montar(d) {
    if (!R || !d || !d.linhas.length) return null;
    var o = R.montarOS(d.linhas, function (g) { return d.usinas[g] || null; })[0];
    if (!o) return null;
    R.comDetalhe(o, d.detalhe);
    R.usarFalhaIndex(d.falhas);
    return R.avaliar(o, d.pendencias);
  }
  // a sugestão traz HTML das regras e texto da OS: lida como documento à parte, só o texto dela entra na página
  function soTexto(html) { return new DOMParser().parseFromString(String(html || ""), "text/html").body.textContent.trim(); }
  function sugestoes(o) {
    $$(".vq-crit li[data-k]", T.corpo).forEach(function (li) {
      var k = li.getAttribute("data-k"), c = o.crit[k], st = li.getAttribute("data-st");
      if (k === "pend" || !c || !c.sug || (st !== "no" && st !== "pa")) return;
      var d = el("details", "vq-sug");
      d.appendChild(el("summary", "", "Sugestão"));
      d.appendChild(el("p", "vq-texto", soTexto(c.sug)));
      $("[data-vq-msg]", li).appendChild(d);
    });
  }
  function lerAgora(folio) {
    var p = $("[data-vq-lendo]", T.corpo), cartao = atual;
    if (!p) return;
    p.textContent = "Lendo as respostas e as fotos desta OS no Fracttal…";
    postar("ler/" + encodeURIComponent(folio), {}).then(function () {
      if (atual === cartao && !T.gaveta.hidden && p.isConnected) T.abrir(cartao);       // agora com a nota
    }).catch(function (e) {
      if (!p.isConnected) return;
      p.textContent = e.message + " ";
      var b = el("button", "gc-btn gc-btn--contorno", "Tentar de novo");
      b.type = "button";
      b.addEventListener("click", function () { lerAgora(folio); });
      p.appendChild(b);
    });
  }
  T.gaveta.addEventListener("apq:aberta", function (ev) {
    atual = ev.detail.cartao;
    if (window.listaSugestoesLigar) listaSugestoesLigar(T.pe);
    if ($('[data-vq-lida="0"]', T.corpo)) { lerAgora(ev.detail.folio); return; }
    // o cartão que estava sem nota ganha a dela
    var nova = $(".apq-g-cab .vq-nota", T.corpo), velha = atual.querySelector(".vq-nota--sem");
    if (nova && velha && !nova.classList.contains("vq-nota--sem")) {
      var n = nova.cloneNode(true);
      n.classList.remove("vq-nota-g");
      velha.replaceWith(n);
    }
    try { var o = montar(dadosDaTela()); if (o) sugestoes(o); } catch (e) { /* sem a sugestão, a nota e o motivo seguem */ }
  });

  /* ── devolver, aguardar e voltar ──────────────────────────────────────────────────────────────────────────── */
  function decidir(form, corpo, depois) {
    var bts = $$("button", T.pe), cartao = atual, folio = $("[data-vq-pe]", T.pe).getAttribute("data-folio");
    corpo.os = folio;
    bts.forEach(function (b) { b.disabled = true; });
    dizer("");
    return postar("decidir", corpo).then(function () {
      T.fechar(true);
      return depois(folio, cartao);
    }).catch(function (e) {
      bts.forEach(function (b) { b.disabled = false; });
      dizer(e.message);
    });
  }
  function paraEsperando(folio, cartao, fim) {
    if (cartao && cartao.isConnected) T.tirar(cartao);
    recado("OS " + folio + " foi para Esperando resposta" + fim);
    return T.abas().catch(function () { velhas = true; });
  }
  T.pe.addEventListener("submit", function (ev) {
    ev.preventDefault();
    var f = ev.target, qual = f.getAttribute("data-vq-rosto");
    if (qual === "devolver") {
      var txt = f.elements.mensagem.value.trim();
      if (!txt) { dizer("Escreva a mensagem ao técnico."); return; }
      var copiou = copiar(txt);                 // no clique: depois da resposta o navegador não deixa mais copiar
      decidir(f, {situacao: "devolvida", comentario: txt}, function (folio, cartao) {
        return copiou.then(function (ok) {
          return paraEsperando(folio, cartao, ok ? ", com a mensagem copiada" : ". A mensagem não foi copiada: abra a OS lá e copie");
        });
      });
    } else if (qual === "aguardar") {
      decidir(f, {situacao: "cliente", pendencia: {destino: f.elements.destino.value.trim(), previsao: f.elements.previsao.value,
                                                   descricao: f.elements.descricao.value.trim()}},
        function (folio, cartao) { return paraEsperando(folio, cartao, ""); });
    }
  });
  T.pe.addEventListener("click", function (ev) {
    var b = ev.target.closest("[data-vq]");
    if (!b || b.disabled) return;
    var v = b.getAttribute("data-vq");
    if (v === "devolver" || v === "aguardar") rosto(v);
    else if (v === "cancelar") { b.closest("form").reset(); rosto("botoes"); }
    else if (v === "copiar") {
      copiar($("section .vq-texto", T.corpo).textContent).then(function (ok) {
        recado(ok ? "Mensagem copiada" : "O navegador não deixou copiar: selecione o texto e copie");
      });
    } else if (v === "voltar") {
      decidir(null, {situacao: ""}, function (folio, linha) {
        if (linha && linha.isConnected) T.tirar(linha);
        recado("OS " + folio + " voltou para decidir");
        return T.rebuscar();
      });
    }
  });
  // o Esc com o Devolver ou o Aguardar aberto volta aos botões; com a lista de setores aberta, fecha só a lista
  document.addEventListener("keydown", function (ev) {
    if (ev.key !== "Escape" || T.gaveta.hidden) return;
    var f = $("form:not([hidden])", T.pe);
    if (!f || !f.contains(document.activeElement)) return;
    if ($('[aria-expanded="true"]', f)) return;
    ev.stopPropagation();
    rosto("botoes");
  }, true);

  /* ── a análise com IA ─────────────────────────────────────────────────────────────────────────────────────── */
  function lista(titulo, itens) {
    var d = document.createDocumentFragment();
    if (!itens || !itens.length) return d;
    d.appendChild(el("h4", "", titulo));
    var ul = el("ul");
    itens.forEach(function (t) { ul.appendChild(el("li", "", t)); });
    d.appendChild(ul);
    return d;
  }
  function comCopiar(titulo, texto) {
    var d = document.createDocumentFragment();
    if (!texto) return d;
    d.appendChild(el("h4", "", titulo));
    d.appendChild(el("p", "vq-texto", texto));
    var b = el("button", "gc-btn gc-btn--fantasma", "Copiar");
    b.type = "button";
    b.addEventListener("click", function () { copiar(texto).then(function (ok) { b.textContent = ok ? "Copiado" : "Selecione o texto e copie"; }); });
    d.appendChild(b);
    return d;
  }
  T.corpo.addEventListener("click", function (ev) {
    var b = ev.target.closest('[data-vq="ia"]');
    if (!b || b.disabled) return;
    var saida = $("[data-vq-ia-saida]", T.corpo), o = null;
    try { o = montar(dadosDaTela()); } catch (e) { o = null; }
    if (!o) { saida.textContent = "Não consegui montar os dados desta OS para a IA."; return; }
    b.disabled = true;
    saida.replaceChildren(el("p", "apq-g-nota", "Analisando… (até uns 2 minutos)"));
    postar("ia", {dados: R.dadosIA(o), usina_id: o.usina_id}).then(function (j) {
      var r = j.analise || {}, c = el("div", "vq-ia"), p = el("p");
      p.appendChild(el("b", "", "Nota " + r.nota_conteudo + "/10, classe " + r.classificacao + ". "));
      p.appendChild(document.createTextNode(r.parecer || ""));
      c.appendChild(p);
      c.appendChild(lista("Pontos fortes", r.pontos_fortes));
      c.appendChild(lista("Lacunas", r.lacunas));
      c.appendChild(comCopiar("Relato pronto para colar", r.relato_sugerido));
      c.appendChild(lista("Sugestões de campo", (r.sugestoes_campos || []).map(function (x) {
        return x.campo + ": " + x.valor_sugerido + (x.justificativa ? " (" + x.justificativa + ")" : "");
      })));
      c.appendChild(lista("Perguntar ao técnico", r.informacoes_faltantes));
      c.appendChild(comCopiar("Mensagem ao técnico", r.mensagem_tecnico));
      c.appendChild(lista("Pendências", (r.pendencias_cliente || []).map(function (x) {
        return x.descricao + " (" + [x.tipo, x.responsavel, x.item, x.quantidade].filter(Boolean).join(", ") + ")";
      })));
      saida.replaceChildren(c);
      b.disabled = false; b.textContent = "Analisar de novo";
    }).catch(function (e) {
      saida.replaceChildren(el("p", "apq-g-nota cn-t-critico", e.message));
      b.disabled = false;
    });
  });
})();
