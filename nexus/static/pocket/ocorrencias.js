/* Ocorrências do COS no Nexus Pocket (27/12/2026): a lista, com as abas Em andamento e Normalizadas do mês, e a ficha de uma. O
   texto, o tempo e a cor vêm prontos de /t/cos/normalizacoes/pocket (nexus/pocket/ocorrencias.py): aqui não se conta nada.
   - A chave é o `registro` da Ronda COS, e não a OS: há ocorrência sem OS.
   - "Sem leitura" nunca vira zero: a usina que o COS não trouxe mostra um traço.
   - Os nomes e as notas do turno só vêm na ficha, uma por vez, e não ficam guardados no aparelho. */
(function (NP) {
  "use strict";
  var h = NP.h, MINUTO = 60000, ROTA = window.nexusRota("/t/cos/normalizacoes/pocket");
  function chave(u) { return "ocorrencias:" + (u || "todas"); }
  /* as páginas das normalizadas que a pessoa abriu. O servidor manda da 1ª até essa, e a leitura nova traz todas: quem entra numa da 2ª
     e volta cai nela */
  var ate = {};
  function pedir(u, pagina) {
    var q = new URLSearchParams();
    if (u) q.set("usina", u);
    if (pagina > 1) q.set("pagina", pagina);
    return NP.pedir(ROTA + (String(q) ? "?" + q : ""));
  }
  function daVez(u) {
    var k = chave(u), p = ate[k];
    return pedir(u, p).then(function (d) { return (ate[k] || 1) > (p || 1) ? daVez(u) : d; });      // a pessoa abriu mais uma página com esta a caminho
  }
  function lerLista(u) { return NP.ler(chave(u), MINUTO, function () { return daVez(u); }); }

  // ── a lista ────────────────────────────────────────────────────────────────
  function linha(r, x) {
    var oque = r.u ? x.equipamentos : x.falha + (x.equipamentos ? ", " + x.equipamentos : "");
    return NP.linha({ir: {a: "ocorrencias", u: r.u, aba: r.aba, det: x.registro}, nome: NP.junto(r.u ? x.falha : x.usina),
      det: [oque ? [NP.junto(oque), NP.quebra()] : null, x.quando], dir: NP.medida(x.tempo, x.tempo_det, x.tom)});
  }
  function mais(t, d, pintar) {
    var N = d.normalizadas, havia = N.linhas.length, bt = h("button", {type: "button", "class": "np-mais", onclick: function () {
      bt.disabled = true; bt.textContent = "Lendo as ocorrências";
      pedir(t.r.u, N.pagina + 1).then(function (n) {
        if (!t.viva) return;                                                       // a pessoa já está noutra tela: a página dela não mudou
        ate[chave(t.r.u)] = n.normalizadas.pagina;
        pintar(Object.assign(NP.lido(chave(t.r.u)) || d, n), true);
        var nova = t.corpo.querySelectorAll(".pk-linhas a")[havia];
        if (nova) nova.focus({preventScroll: true});
      }).catch(function (e) { bt.disabled = false; bt.textContent = e.message + " Tentar de novo"; });
    }}, "Mostrar mais");
    return bt;
  }
  function lista(t) {
    var r = t.r, aba = r.aba === "normalizadas" ? "normalizadas" : "andamento", releituras = 0;
    function ler() { return daVez(r.u); }
    function conta(x) { return x.lida ? NP.num(x.total, 0) : "—"; }
    function pintar(d, quieto) {
      if (!d.ligada) { NP.por(t.corpo, d.avisos.map(function (a) { return NP.aviso(a); })); return; }
      var A = d.andamento, N = d.normalizadas, L = aba === "andamento" ? A : N, em = d.usina_nome ? " em " + d.usina_nome : "";
      NP.por(t.corpo,
        NP.abas(r, [{id: "andamento", nome: "Em andamento", det: conta(A)}, {id: "normalizadas", nome: "Normalizadas", det: conta(N) + " em " + d.mes_nome.toLowerCase()}], aba),
        NP.leituraDas(d.lido, function () { delete ate[chave(r.u)]; NP.reler(this, chave(r.u), ler, pintar); }),
        d.avisos.map(function (a) { return NP.aviso(a); }),
        L.linhas.length ? NP.linhas(L.linhas.map(function (x) { return linha(r, x); }))
          : NP.vazio(!L.lida ? (d.usina ? "O COS está sem leitura desta usina." : "Sem leitura agora.")
            : aba === "andamento" ? "Nenhuma ocorrência em andamento" + em + "." : "Nenhuma ocorrência normalizada em " + d.mes_nome.toLowerCase() + em + "."),
        aba === "normalizadas" && N.pagina < N.paginas && mais(t, d, pintar));
      if (!quieto) NP.surgem(t.corpo);
      // o servidor responde com a cópia (de até 15 min) e busca a nova por trás: velha, a tela pede de novo, calada, até 3 vezes
      if ((d.carregando || d.idade_s > 120) && releituras++ < 3) {
        NP.espera(5000).then(function () { return t.viva ? NP.ler(chave(r.u), 0, ler) : null; })
          .then(function (n) { if (n && t.viva) pintar(n, true); }).catch(function () { /* fica a de antes, com a hora dela */ });
      }
    }
    t.ler({chave: chave(r.u), validade: MINUTO, texto: "Lendo as ocorrências", pedir: ler, pintar: pintar});
  }

  // ── a ficha ────────────────────────────────────────────────────────────────
  function ficha(t) {
    t.ler({chave: "ocorrencia:" + t.r.det, validade: MINUTO, texto: "Lendo a ocorrência",
      pedir: function () { return NP.pedir(ROTA + "/" + encodeURIComponent(t.r.det)); },
      pintar: function (d, quieto) {
        var f = d.ficha, os = f.os_status || {}, ger = f.geracao || {};
        t.titulo(f.falha);
        NP.por(t.corpo, h("p", {"class": "np-sub"}, NP.junto([f.usina].concat(f.equipamentos).join(", "))), NP.vao(14),
          NP.ficha([[f.tempo_rotulo, f.tempo, f.tom], ["Início", f.inicio], ["Volta", f.volta && f.volta + (f.volta_como ? ", " + f.volta_como : "")],
            ["Etapa", f.etapa], ["Aguarda", f.aguardando], ["Geração", ger.texto, ger.tom], ["Proteções", f.protecoes], ["Aberta por", f.operador], ["Técnico", f.tecnico],
            ["OS", f.os ? f.os + (os.texto ? ", " + os.texto : "") : "Sem OS", os.tom], ["OS relacionadas", f.os_relacionadas.join(", ")], ["Ação", f.acao]]),
          f.descricao ? [NP.sec("O que aconteceu"), h("ul", {"class": "np-notas"}, h("li", {}, f.descricao))] : null,
          f.notas.length ? [NP.sec("Notas do COS", f.notas.length), h("ul", {"class": "np-notas"}, f.notas.map(function (n) { return h("li", {}, n.hora ? h("time", {}, n.hora) : null, n.texto); }))] : null);
        if (!quieto) NP.surgem(t.corpo);
        if (f.os && NP.abreOs()) t.rodape("Abrir a OS " + f.os, function () { NP.abrirOs(f.os, f.status_card, function () { NP.esquecer("ocorrencia"); }); });
      }});
  }

  NP.area("ocorrencias", {
    explica: [["Em andamento.", "As que o COS tem abertas agora, com o tempo desde o início."],
      ["Normalizadas.", "As do mês, com a hora em que a usina ou o equipamento voltou."],
      ["Sem gerar.", "Sai do tipo da falha: o desligamento e a atuação de proteção param o equipamento. Não é a leitura do inversor."],
      ["A conferir.", "A falha de comunicação ou o inversor offline que o operador abriu com a geração interrompida: pela regra do COS, é desligamento."]],
    cartao: function (u) {
      return lerLista(u && u.id).then(function (d) {
        return d.ligada && d.andamento.lida ? {v: d.andamento.total, d: "em andamento" + (d.andamento.parcial ? ", leitura parcial" : "")} : {v: "—", d: "sem leitura agora"};
      });
    },
    pintar: function (t) { if (t.r.det) ficha(t); else lista(t); }
  });
  /* as ocorrências abertas da usina, para o Tempo real: [linha]. Quem não tem a opção fica sem elas; null = a leitura falhou, ou o COS não
     trouxe a usina: "não sei" não é "nenhuma" */
  NP.abertasDaUsina = function (id) {
    if (!id || !NP.areaDe("ocorrencias")) return Promise.resolve([]);
    return lerLista(id).then(function (d) { return d.ligada && (d.andamento.lida || d.andamento.linhas.length) ? d.andamento.linhas : null; }, function () { return null; });
  };
})(window.NP);
