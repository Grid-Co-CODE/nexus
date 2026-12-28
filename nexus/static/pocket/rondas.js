/* Rondas no Nexus Pocket (27/12/2026): as últimas, as usinas sem ronda, as de uma usina e uma ronda com as fotos. O dado e a cor
   vêm de /t/campo/rondas/pocket (torres/campo/rondas_pocket_tela.py), sobre as contas da tela Rondas do computador.
   - A chave é o `id` da ronda, e não a OS: há ronda sem OS.
   - Quem é responsável, supervisor de campo ou gestor abre nas usinas dele, como no computador: a tela diz, e o "Ver todas" tira.
   - A lista de fotos custa um pedido ao Fracttal: só sai com a ronda aberta. */
(function (NP) {
  "use strict";
  var h = NP.h, MIN = 60000, ROTA = window.nexusRota("/t/campo/rondas/pocket"), todas = false, dias = 7, tenho = false;             // valem enquanto a página está aberta
  function pedir(c) { return NP.pedir(ROTA + c); }
  function leituraDaLista() {
    var q = "?dias=" + dias + (todas ? "&todas=1" : "");
    return {chave: "rondas-lista:" + q, validade: 2 * MIN, texto: "Lendo as rondas", pedir: function () { return pedir(q); }};
  }
  function leituraDaUsina(id) { return {chave: "rondas-usina:" + id, validade: 2 * MIN, texto: "Lendo as rondas da usina", pedir: function () { return pedir("/usina/" + encodeURIComponent(id)); }}; }
  function lida(d) { return h("p", {"class": "np-lido"}, "Lido às " + d.lido + "."); }
  function maiuscula(s) { return s && s.charAt(0).toUpperCase() + s.slice(1); }
  function horas(x) { return [x.ini, x.fim].filter(Boolean).join(" às "); }
  function nota(x) { return x.avulsa ? NP.medida("Avulsa", "sem nota") : x.nota == null ? NP.medida("—", "sem nota") : NP.medida(x.nota + "%", "qualidade", x.tom); }

  // ── as duas listas ─────────────────────────────────────────────────────────
  function lista(t) {
    var r = t.r, aba = r.aba === "sem" ? "sem" : "ultimas";
    t.ler(Object.assign(leituraDaLista(), {pintar: function (d, quieto) {
      tenho = tenho || !!d.filtro;
      NP.por(t.corpo, NP.abas(r, [{id: "ultimas", nome: "Últimas", det: NP.plural(d.ultimas.length, "ronda", "rondas") + " em " + d.dias + " dias"},
        {id: "sem", nome: "Sem ronda", det: NP.plural(d.sem_ronda.length, "usina", "usinas"), tom: d.sem_ronda.some(function (x) { return x.tom === "critico"; }) ? "critico" : d.sem_ronda.length ? "alerta" : ""}], aba),
        d.filtro ? h("p", {"class": "np-lido"}, h("span", {}, "Só as suas usinas (" + d.filtro + ")"), h("button", {type: "button", onclick: function () { ampliar(t, this, function (sim) { todas = sim; }); }}, "Ver todas"))
          : todas && tenho ? h("p", {"class": "np-lido"}, h("span", {}, "Todas as usinas"), h("button", {type: "button", onclick: function () { ampliar(t, this, function (sim) { todas = !sim; }); }}, "Só as suas")) : null,
        aba === "sem" ? semRonda(d) : ultimas(t, d), lida(d));
      if (!quieto) NP.surgem(t.corpo);
    }}));
  }
  function links(t) { return NP.lista(t.corpo.querySelectorAll(".pk-linhas a")); }
  /* a outra lista só entra quando chega: sem internet, a que está na tela fica, e o botão diz o que houve */
  function ampliar(t, bt, mudar) {
    var o, nome = bt.dataset.nome = bt.dataset.nome || bt.textContent, havia = links(t).map(function (a) { return a.getAttribute("href"); });      // o nome dele, sem o recado da vez anterior
    mudar(true); o = leituraDaLista(); mudar(false);
    bt.disabled = true; bt.textContent = "Lendo as rondas";
    NP.ler(o.chave, o.validade, o.pedir).then(function () {
      mudar(true);
      if (!t.viva) return;
      lista(t);                                                                    // o botão saiu da tela: o foco vai à primeira linha nova
      (links(t).filter(function (a) { return havia.indexOf(a.getAttribute("href")) < 0; })[0] || t.corpo.querySelector(".np-lido button") || NP.el("np-titulo")).focus({preventScroll: true});
    },
      function (e) { bt.disabled = false; bt.textContent = (e.message || "A leitura não veio.") + " " + nome; });
  }
  function ultimas(t, d) {
    var porDia = [], r = t.r;
    d.ultimas.forEach(function (x) { var u = porDia[porDia.length - 1]; if (u && u[0].data === x.data) u.push(x); else porDia.push([x]); });
    return [porDia.length ? porDia.map(function (L) {
      return [NP.sec(NP.diaPorExtenso(L[0].data), L.length), NP.linhas(L.map(function (x) {
        return NP.linha({ir: {a: "rondas", aba: r.aba, det: x.id}, nome: NP.junto(x.usina), det: [x.tecnico, x.tecnico && horas(x) ? NP.quebra() : null, horas(x)], dir: nota(x)});
      }))];
    }) : NP.vazio("Nenhuma ronda nos últimos " + d.dias + " dias."),
      dias < 30 && h("button", {type: "button", "class": "np-mais", onclick: function () { ampliar(t, this, function (sim) { dias = sim ? 30 : 7; }); }}, "Ver os últimos 30 dias")];
  }
  function semRonda(d) {
    function parte(titulo, L) {
      return L.length ? [NP.sec(titulo, L.length), NP.linhas(L.map(function (x) {
        return NP.linha({ir: {a: "rondas", u: x.usina_id}, nome: NP.junto(x.usina), det: x.ultima && "Última em " + NP.dm(x.ultima), dir: x.dias == null ? null : NP.medida(NP.plural(x.dias, "dia", "dias"), "sem ronda", x.tom)});
      }))] : null;
    }
    return d.sem_ronda.length ? [parte("Há 7 dias ou mais", d.sem_ronda.filter(function (x) { return x.dias != null; })), parte("Nunca tiveram ronda", d.sem_ronda.filter(function (x) { return x.dias == null; }))]
      : NP.vazio("Nenhuma usina sem ronda há 7 dias ou mais.");
  }

  // ── as rondas de uma usina ─────────────────────────────────────────────────
  function daUsina(t) {
    var r = t.r;
    t.ler(Object.assign(leituraDaUsina(r.u), {pintar: function (d, quieto) {
      var u = d.usina, o = u && u.ultima_os;
      NP.por(t.corpo,
        !u ? NP.vazio("Esta usina não está mobilizada no Registro mestre.") : !d.rondas.length ? NP.vazio(u.ultima ? "A última ronda desta usina foi em " + NP.dm(u.ultima) + ", há " + NP.plural(u.dias, "dia", "dias") + "." : u.cobrada ? "Esta usina ainda não teve ronda." : "A ronda desta usina não é cobrada.")
          : [NP.sec("Rondas", d.rondas.length, null, "últimos 90 dias"), NP.comMais(d.rondas.map(function (x) {
            var niveis = [x.sujidade != null && "sujidade " + x.sujidade, x.vegetacao != null && "vegetação " + x.vegetacao].filter(Boolean).join(", ");
            return NP.linha({ir: {a: "rondas", u: r.u, det: x.id}, nome: NP.diaPorExtenso(x.data), det: [x.tecnico, x.tecnico && niveis ? NP.quebra() : null, maiuscula(niveis)], dir: nota(x)});
          }), 20)],
        // sem ronda recente, a última OS fechada pelo App diz se alguém esteve lá
        o && (u.dias == null || u.dias >= 7) && [NP.sec("Última OS na usina"), NP.linhas([os(o)])], lida(d));
      if (!quieto) NP.surgem(t.corpo);
    }}));
  }
  function os(o) {
    var dentro = [h("span", {}, h("b", {}, o.tipo || "OS " + o.os), h("small", {}, [NP.dm(o.data), o.tecnico].filter(Boolean).join(", "))), h("span", {"class": "np-dir"}, "OS " + o.os)];
    return NP.abreOs() ? h("button", {type: "button", "class": "pk-linha", onclick: function () { NP.abrirOs(o.os); }}, dentro, NP.ico("caret-right")) : h("div", {"class": "pk-linha np-parada"}, dentro);
  }

  // ── uma ronda ──────────────────────────────────────────────────────────────
  function ronda(t) {
    t.ler({chave: "rondas-uma:" + t.r.det, validade: 10 * MIN, texto: "Lendo a ronda", pedir: function () { return pedir("/ronda/" + encodeURIComponent(t.r.det)); }, pintar: function (d, quieto) {
      var c = d.checklist, v = d.revisada, trk = d.trackers, dia = NP.diaPorExtenso(d.data).split(",")[0].toLowerCase(), fotos = h("div");
      function nivel(n) { return n == null ? "" : n + " de 5"; }
      t.titulo(d.usina);
      NP.por(t.corpo, h("p", {"class": "np-sub"}, "Ronda de " + dia + (horas(d) ? ", " + horas(d) : "")), NP.vao(14),
        NP.ficha([["Qualidade", d.nota == null ? "Sem nota" : d.nota + "%", d.tom], ["Técnico", d.tecnico], ["Duração", d.dur_min == null ? "" : d.dur_min < 60 ? d.dur_min + " min" : Math.floor(d.dur_min / 60) + " h " + ("0" + d.dur_min % 60).slice(-2), d.tom_dur],
          c && ["Sujidade", nivel(c.sujidade), c.tom_sujidade], c && ["Vegetação", nivel(c.vegetacao), c.tom_vegetacao], c && ["Vala", c.vala, c.tom_vala], c && ["Sensores sujos", c.sensores_sujos.join(", "), "alerta"],
          !c && ["Checklist", d.checklist_aviso], v && ["Revisada por foto", maiuscula([v.sujidade != null && "sujidade " + v.sujidade, v.vegetacao != null && "vegetação " + v.vegetacao].filter(Boolean).join(", "))],
          trk && ["Trackers", trk.respondidos + " de " + trk.apontados + " respondidos", trk.respondidos < trk.apontados ? "alerta" : ""],
          !d.avulsa && ["Pendências", d.pendencias.join("; ") || "Nenhuma", d.pendencias.length ? "alerta" : ""], ["Comentário", d.comentario],
          ["OS", d.os_texto, d.os_texto === "Sem OS" ? "alerta" : "", d.os && NP.abreOs() ? function () { NP.abrirOs(d.os); } : null]]),
        fotos);
      if (!quieto) NP.surgem(t.corpo);
      if (NP.areaDe("os") && d.usina_id != null) t.rodape("Criar OS nesta usina", function () { NP.criarOs({u: String(d.usina_id)}); });
      if (!d.tem_fotos) NP.por(fotos, NP.sec("Fotos"), h("p", {"class": "np-nota"}, d.fotos_aviso));
      else t.ler({chave: "rondas-fotos:" + d.id, validade: 20 * MIN, texto: "Lendo as fotos", onde: fotos, pedir: function () { return pedir("/ronda/" + encodeURIComponent(d.id) + "/fotos"); }, pintar: function (f) { asFotos(fotos, f); }});
    }});
  }
  function asFotos(onde, f) {
    var fila = [];
    NP.por(onde, f.total ? f.grupos.map(function (g) {
      return [NP.sec(g.titulo, g.fotos.length), h("ul", {"class": "np-fotos"}, g.fotos.map(function (x) {
        var i = fila.push({tela: x.tela, legenda: x.legenda.replace(" — ", ": ")}) - 1;
        return h("li", {}, h("button", {type: "button", "aria-label": "Ampliar: " + fila[i].legenda, onclick: function () { NP.ampliar(fila, i); }}, h("img", {src: x.mini, alt: "", loading: "lazy", decoding: "async"})));
      }))];
    }) : [NP.sec("Fotos"), h("p", {"class": "np-nota"}, f.aviso)]);
  }

  // ── a área ─────────────────────────────────────────────────────────────────
  NP.area("rondas", {
    explica: [["Últimas.", "As rondas feitas pelas equipes no App de Campo."], ["Sem ronda.", "As usinas há 7 dias ou mais sem uma ronda, e as que nunca tiveram."],
      ["Qualidade.", "A nota que o App calcula: abaixo de 95% em amarelo, abaixo de 85% em vermelho."], ["Sujidade e vegetação", "vão de 1 a 5; 4 e 5 pedem ação."],
      ["De onde vem.", "O App grava as rondas uma vez por hora: a que acabou agora pode demorar a aparecer."]],
    cartao: function (u) {
      var o = u ? leituraDaUsina(u.id) : leituraDaLista();
      return NP.ler(o.chave, o.validade, o.pedir).then(function (d) {
        if (!u) { var n = d.ultimas.filter(function (x) { return x.data === d.hoje; }).length; return {v: n, d: (n === 1 ? "feita hoje" : "feitas hoje") + (d.filtro ? " nas suas" : "")}; }
        if (!d.usina) return {v: "—", d: "não mobilizada"};
        return d.usina.ultima ? {v: NP.dm(d.usina.ultima), d: "última ronda", tom: d.usina.tom} : {v: "Nunca", d: "teve ronda", texto: true, tom: d.usina.tom};
      });
    },
    pintar: function (t) { if (t.r.det) ronda(t); else if (t.r.u) daUsina(t); else lista(t); }
  });
})(window.NP);
