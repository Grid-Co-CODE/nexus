/* O Tempo real no Nexus Pocket (27/12/2026): a lista das usinas, com a cor da Sala de controle, o número do cartão do início e a
   situação de cada usina na folha de escolher. Uma leitura só para os três, a do servidor do Nexus (nexus/pocket/tempo.py), já
   ligada ao Registro mestre. Aqui não se julga nada: a cor e o texto vêm prontos.
   A usina aberta (inversores, trackers e ETM) é a NP.tempoUsina, no tempo-usina.js. */
(function (NP) {
  "use strict";
  var h = NP.h, CHAVE = "tempo", DOIS_MIN = 120000, reler = false;
  var ESTADO = {sem_producao: ["Sem produção", "critico"], critico: ["Crítico", "critico"], atencao: ["Atenção", "severo"],
    sem_comm: ["Sem comunicação", "semcom"], pausada: ["Leitura pausada", "semcom"], desligada: ["Desligada", ""], sem_sol: ["Sem sol", ""], ok: ["Normal", "ok"]};
  // as seções, na ordem do desenho; as de `poucas` mostram três e o resto no toque
  var SECOES = [{nome: "Crítico", tom: "critico", st: ["sem_producao", "critico"]}, {nome: "Atenção", tom: "severo", st: ["atencao"]},
    {nome: "Sem comunicação", tom: "semcom", st: ["sem_comm"]}, {nome: "Leitura pausada", tom: "semcom", st: ["pausada"], poucas: true}, {nome: "Desligada", st: ["desligada"]},
    {nome: "Sem sol", st: ["sem_sol"], poucas: true}, {nome: "Normal", tom: "ok", st: ["ok"], poucas: true}];

  /* a da SunOp pausada (domingo, teto do dia) chega "sem_comm" e com `pausada`: ninguém a leu, e ela não é alerta */
  function situacao(x) { return x.pausada ? "pausada" : x.st; }

  /* no Atualizar, e depois de uma falha, o servidor relê a Performance (uma vez por minuto, para todos) */
  function pedir() {
    return NP.pedir(window.nexusRota("/t/performance/sala-de-controle/pocket") + (reler ? "?conferir=1" : ""))
      .then(function (d) { reler = false; return d; }, function (e) { reler = true; throw e; });
  }
  function daUsina(d, id) { return d.usinas.filter(function (x) { return String(x.id) === String(id); })[0] || null; }
  NP.tempoDa = function (id, ate) { var d = NP.lido(CHAVE, ate); return d && daUsina(d, id); };  // a linha da usina já lida, sem pedir nada
  NP.tempoDeNovo = function (id) { return NP.ler(CHAVE, DOIS_MIN, pedir).then(function (d) { return daUsina(d, id); }); };      // a mesma linha, lida de novo se já venceu
  NP.estadoDaUsina = function (u) { var x = NP.tempoDa(u.id), e = x && ESTADO[situacao(x)]; return e ? {texto: e[0], tom: e[1]} : null; };

  function cartao(u) {
    return NP.ler(CHAVE, DOIS_MIN, pedir).then(function (d) {
      var c = d.contagens, x = u && daUsina(d, u.id), e = x && ESTADO[situacao(x)];
      if (e) return {v: e[0], d: x.texto || (x.lido ? "Última leitura " + x.lido : ""), tom: e[1], texto: true};
      if (u) return {v: "—", d: "sem tempo real"};
      if (!c.alerta && c.sem_sol > c.ok) return {v: "Sem sol", d: "a leitura volta ao amanhecer", texto: true};      // de noite, zero não é "tudo certo"
      return {v: c.alerta, d: c.alerta === 1 ? "usina com alerta" : "usinas com alerta"};
    });
  }

  function lista(t, d) {
    var todas = d.usinas.concat(d.sem_ligacao);
    NP.por(t.corpo, NP.leituraDas(d.lido, function () { reler = true; NP.reler(this, CHAVE, pedir, function (novo) { lista(t, novo); }); }), d.aviso && NP.aviso(d.aviso),
      !d.contagens.alerta && NP.vazio("Nenhuma usina com alerta agora."),
      SECOES.map(function (s) {
        var itens = todas.filter(function (x) { return s.st.indexOf(situacao(x)) >= 0; }).map(function (x) {
          return NP.linha({ir: x.id && {a: "tempo", u: x.id}, nome: x.nome, det: NP.junto(x.texto)});                 // sem o id do Registro mestre: sem seta
        });
        return itens.length ? [NP.sec(s.nome, itens.length, s.tom), s.poucas ? NP.comMais(itens, 3, "Mostrar as outras " + (itens.length - 3), s.nome) : NP.linhas(itens, s.nome)] : null;
      }));
  }

  /* a usina aberta precisa da linha dela (as plantas na fonte e a situação, que diz se é noite): a de até 10 min serve. No link salvo,
     a lista vem antes */
  function usina(t) {
    function abre(d) { var x = daUsina(d, t.r.u); if (x) NP.tempoUsina(t, x); else NP.por(t.corpo, NP.vazio("Esta usina não está no tempo real.")); }
    var d = NP.lido(CHAVE, 600000);
    if (d) abre(d); else t.ler({chave: CHAVE, validade: DOIS_MIN, texto: "Lendo a usina", pedir: pedir, pintar: abre, forcar: true});
  }

  NP.area("tempo", {
    explica: [["", "A mesma leitura da Sala de controle, com a cor de lá."],
      ["Crítico", "é a usina parada, com inversor parado, com 5 strings ou mais abaixo do esperado ou com inversor muito abaixo do padrão dele."],
      ["Atenção", "é de 1 a 4 strings abaixo do esperado, ou um inversor abaixo do padrão dele."],
      ["Sem comunicação", "é a fonte sem leitura nova da usina."],
      ["Leitura pausada", "é a SunOp, que a Performance não consulta no domingo nem depois do teto do dia. A última leitura não diz como a usina está agora."],
      ["Sem sol", "é a noite: a usina não é julgada ao vivo."],
      ["", "Trackers e ETM não mudam a cor. Os trackers são contados de 30 em 30 minutos, ou de hora em hora."],
      ["", "A usina sem seta ainda não está ligada ao Registro mestre."],
      ["", "A leitura do supervisório é a da hora, para a fonte sem trackers ou sem estação: não traz a curva do dia nem desde quando o tracker parou."]],
    cartao: cartao,
    pintar: function (t) {
      if (t.r.u) { usina(t); return; }
      t.ler({chave: CHAVE, validade: DOIS_MIN, texto: "Lendo o tempo real", pedir: pedir,
        pintar: function (d, quieto) { lista(t, d); if (!quieto) NP.surgem(t.corpo); }});
    }
  });
})(window.NP);
