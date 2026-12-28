/* O Falar do Nexus Pocket (27/12/2026, Levi: "a gente pode clicar no microfone e falar o nome da usina que a gente quer ver"):
   a frase dita vira a opção e a usina, no próprio celular, sem IA e sem gasto. A fala chega como o navegador a escreveu, e ele
   troca letra ("Boavista" por "Boa Vista", "Campo Bello dois"), então a comparação é pelo SOM da palavra e aceita um tropeço nas
   compridas. O número decide a usina do grupo: sem ele, com "Campo Belo 2" e "Campo Belo 3", a tela pergunta qual.
   Sem página: tests/test_pocket_js_27_12.py roda isto no Node. */
(function (raiz) {
  "use strict";
  var NUM = {zero: 0, um: 1, uma: 1, primeira: 1, dois: 2, duas: 2, segunda: 2, tres: 3, quatro: 4, cinco: 5, seis: 6, sete: 7, oito: 8, nove: 9, dez: 10, onze: 11, doze: 12, treze: 13,
    quatorze: 14, catorze: 14, quinze: 15, dezesseis: 16, dezessete: 17, dezoito: 18, dezenove: 19, vinte: 20, cem: 100, duzentos: 200, trezentos: 300};
  var ROMANO = {i: 1, ii: 2, iii: 3, iv: 4, v: 5, vi: 6, vii: 7, viii: 8, ix: 9, x: 10};
  var VAZIAS = "a o as os e de do da dos das em no na nos nas ufv usina usinas solar fotovoltaica complexo parque".split(" ");
  /* palavra do pedido que também é nome ou sigla de usina: sozinha, não é a usina ("ocorrências em campo", "solicitação pro PCM", que soa como uma sigla) */
  var COMUNS = /^(bom|boa|campo|ponto|cos|pcm|engenharia|performance|seguranca|operacao|manutencao|almoxarifado|creator|nexus|pocket|fracttal|grid|hoje|ontem)$/;

  function limpo(t) { return String(t == null ? "" : t).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/([a-z])(\d)/g, "$1 $2").replace(/(\d)([a-z])/g, "$1 $2").replace(/[^a-z0-9]+/g, " ").trim(); }
  /* o som da palavra: o que a fala troca de grafia sem trocar de som */
  function som(p) {
    return p.replace(/ph/g, "f").replace(/sh|ch/g, "x").replace(/qu(?=[ei])|q/g, "k").replace(/c(?=[eiy])/g, "s").replace(/c/g, "k").replace(/z/g, "s").replace(/g(?=[eiy])/g, "j")
      .replace(/y/g, "i").replace(/w/g, "v").replace(/h/g, "").replace(/n(?=[pb])/g, "m").replace(/m$/, "n").replace(/(.)\1+/g, "$1");
  }
  function distancia(a, b) {
    var linha = [], i, j, antes, cima;
    for (j = 0; j <= b.length; j++) linha[j] = j;
    for (i = 1; i <= a.length; i++) {
      antes = i - 1; linha[0] = i;
      for (j = 1; j <= b.length; j++) { cima = linha[j]; linha[j] = Math.min(cima + 1, linha[j - 1] + 1, antes + (a[i - 1] === b[j - 1] ? 0 : 1)); antes = cima; }
    }
    return linha[b.length];
  }
  function parecida(a, b) { return a === b || (Math.min(a.length, b.length) >= 5 && a[0] === b[0] && distancia(a, b) <= (a.length >= 9 ? 2 : 1)); }

  /* o nome da usina em palavras (pelo som) e o número dela: "Rio do Peixe II" → [rio, peixe], 2 */
  function partes(nome) {
    var ps = limpo(String(nome).replace(/\s+-\s+[A-Z]{2}$/, "")).split(" ").filter(Boolean), palavras = [], numeros = [];      // sem o " - PA" do fim
    ps.forEach(function (p, i) {
      if (/^\d+$/.test(p)) numeros.push(+p);
      else if (i && ROMANO[p] && (i === ps.length - 1 || ps[i + 1] === "e" || ps[i - 1] === "e")) numeros.push(ROMANO[p]);
      else if (VAZIAS.indexOf(p) < 0) palavras.push(som(p));
    });
    return {palavras: palavras, numeros: numeros};
  }
  function peca(p, i) { return {t: p, s: som(p), n: /^\d+$/.test(p) ? +p : NUM[p] != null ? NUM[p] : i && p.length > 1 && ROMANO[p] ? ROMANO[p] : null}; }
  function dito(frase) {
    // a sigla soletrada volta a ser uma palavra: "s r d 100" → "srd 100"
    return limpo(frase).replace(/\b(?:[a-z] ){2,}[a-z]\b/g, function (x) { return x.replace(/ /g, ""); }).split(" ").filter(Boolean).map(peca);
  }
  function nomes(u) { return [u.nome].concat(u.outros || []); }
  /* a fala junta ou parte as palavras do nome ("Boavista do Prado", "Monte Alegre" por Montealegre): a frase volta a ter as do nome, e só
     então se compara. Só vale igual, sem tropeço: com ele, "Santa Rita" abria a Santa Rosa */
  function comoNoNome(F, usinas) {
    var soltas = {}, juntas = {}, sai = [];
    usinas.forEach(function (u) { nomes(u).forEach(function (n) {
      var ps = limpo(n).split(" ").filter(function (p, i) { return /[a-z]/.test(p) && !(i && ROMANO[p]); });
      ps.forEach(function (p, i) { soltas[som(p)] = 1; for (var t = p, j = i + 1; j < ps.length; j++) juntas[som(t += ps[j])] = ps.slice(i, j + 1); });
    }); });
    F.forEach(function (f, i) {
      var antes = F[i - 1], duas = antes && sai[sai.length - 1] === antes && f.n == null && antes.n == null && VAZIAS.indexOf(antes.t) < 0 && VAZIAS.indexOf(f.t) < 0 ? antes.t + f.t : "";
      if (f.n == null && !soltas[f.s] && juntas[f.s]) sai.push.apply(sai, juntas[f.s].map(peca));
      else if (duas && soltas[som(duas)] && !(soltas[f.s] && soltas[antes.s])) { sai.pop(); sai.push(peca(duas)); }
      else sai.push(f);
    });
    return sai;
  }

  /* as usinas que a frase diz: [{id, nome, outros: [apelidos]}] → {usinas: as achadas, certas: false quando só parecem} */
  function acharUsinas(frase, usinas) {
    var F = comoNoNome(dito(frase), usinas), notas = [];
    usinas.forEach(function (u) {
      nomes(u).forEach(function (nome) {
        var p = partes(nome), achou = 0, fim = -1, exata = 0, palavra = false, comum = true;
        if (!p.palavras.length) return;
        p.palavras.forEach(function (w) {
          for (var i = 0; i < F.length; i++) if (F[i].n == null || F[i].t.length > 3) { if (parecida(F[i].s, w)) { achou++; comum = comum && COMUNS.test(F[i].t); if (F[i].s === w) { exata++; palavra = palavra || F[i].n == null; } fim = Math.max(fim, i); return; } }
        });
        if (!achou) return;
        // o número dito logo depois do nome é o da usina; "inversor 1.3 da Campo Belo" não diz o número dela
        var ditos = [], i = fim + 1;
        while (F[i] && (F[i].n != null || F[i].t === "e")) { if (F[i].n != null) ditos.push(F[i].n); i++; }
        if (comum && !ditos.some(function (n) { return p.numeros.indexOf(n) >= 0; })) return;
        notas.push({u: u, todas: achou === p.palavras.length, parte: achou / p.palavras.length, palavras: achou, exata: exata, palavra: palavra,
          ditos: ditos, numero: !ditos.length ? null : ditos.every(function (n) { return p.numeros.indexOf(n) >= 0; }), semNumero: !p.numeros.length});
      });
    });
    function unicas(l) { var v = []; l.forEach(function (x) { if (v.indexOf(x.u) < 0) v.push(x.u); }); return v; }
    var cheias = notas.filter(function (n) { return n.todas; });
    if (!cheias.length) {
      notas = notas.filter(function (n) { return n.palavra; });                                   // parte do nome só vale igual, e não por um número: o "tracker sete" não é a Sete Colinas
      var melhor = Math.max.apply(0, notas.map(function (n) { return n.parte; }).concat(0));
      return {usinas: melhor >= 0.5 ? unicas(notas.filter(function (n) { return n.parte === melhor; })).slice(0, 12) : [], certas: false};
    }
    // "Belo Monte" e "Belo" na mesma frase: vale o nome que casou mais palavras, e com menos tropeço
    var mais = Math.max.apply(0, cheias.map(function (n) { return n.palavras; }));
    cheias = cheias.filter(function (n) { return n.palavras === mais; });
    var exatas = Math.max.apply(0, cheias.map(function (n) { return n.exata; }));
    cheias = cheias.filter(function (n) { return n.exata === exatas; });
    var certas = cheias.filter(function (n) { return n.numero; });                               // disse o número dela
    if (certas.length) return {usinas: unicas(certas), certas: true};
    var sem = cheias.filter(function (n) { return n.semNumero && !n.ditos.length; });            // o nome inteiro é só isso
    if (sem.length) return {usinas: unicas(sem), certas: true};
    var todas = unicas(cheias);
    return {usinas: todas, certas: todas.length > 1 || !cheias[0].ditos.length};                 // disse um número que nenhuma tem: só parece
  }

  /* a opção: a ordem importa ("criar OS do tracker 7" é OS; "as ocorrências" não é). O "os" é a OS depois do pedido ("criar uma OS",
     "minhas OS"), antes de "da", "na", "nova" ou do número dela, e antes do nome da usina; senão é o artigo ("abrir os inversores") */
  var OPCOES = [
    ["os", /\b(criar|as?|uma|novas|minhas?|historico( d[aeo]s?)?) os\b|\bnova os\b(?! \w+s\b)|\babrir os\b(?! ((inversor|track|traq|treq|string)\w*\b(?! \d)|\w+s\b))|\bos( (d[aeo]s?|em|n[ao]s?|novas?|estao|abertas?|\w+[ai]das?|pendentes?|recentes?|urgentes?|preventivas?|corretivas?|que eu|\d{4,})\b|$)|\bo ?s creator\b|\bordem de servico\b|\bordens de servico\b|\bsolicita/],
    ["ocorrencias", /\bocorrencias?\b|\bdesligamentos?\b|\bnormalizadas?\b/],
    ["rondas", /\brondas?\b|\bsujidade\b|\bvegetacao\b/],
    ["tempo", /\btempo real\b|\bao vivo\b|\binversor(es)?\b|\bstrings?\b|\btrackers?\b|\btraqueres?\b|\btreque?res?\b|\be ?t ?m\b|\bestacao\b|\bcurvas?\b|\birradi\w+/],
    ["analise", /\bmetas?\b|\bp ?50\b|\banalis\w*\b|\bperformance\b|\bdesempenho\b|\bp ?r\b|\bdisponibilidade\b|\bgeracao\b/]
  ];
  var ABAS = [["os", "hist", /\bhistorico\b|\bminhas?\b/], ["os", "solic", /\bsolicita/], ["os", "os", /\bcriar\b|\babrir\b|\bnovas?\b/], ["os", "hist", /\bas os\b|\bos (estao|abertas?|pendentes?|recentes?|urgentes?|que eu|\w+[ai]das?|em (abert|esper|atras|andament|execu|process|verific|revis)\w*)\b/], ["ocorrencias", "normalizadas", /\bnormalizadas?\b/],
    ["rondas", "sem", /\bsem ronda\b/], ["tempo", "trackers", /\btrackers?\b|\btraqueres?\b|\btreque?res?\b/], ["tempo", "etm", /\be ?t ?m\b|\bestacao\b|\birradi\w+/], ["tempo", "inversores", /\binversor(es)?\b|\bstrings?\b/]];
  /* a palavra é do nome de uma das usinas? Também a que a fala juntou ("Boavista") ou partiu ("Monte", de Montealegre) */
  function doNome(w, us) {
    var N = [].concat.apply([], us.map(nomes)).map(partes), ps = N.length && w ? comoNoNome(dito(w), us) : [];
    function tem(f) { return (f.n == null || f.t.length > 3) && N.some(function (p) { return p.palavras.some(function (x) { return parecida(x, f.s) || f.s.length > 3 && (x.indexOf(f.s) === 0 || x.slice(-f.s.length) === f.s); }); }); }
    return ps.some(tem) && ps.every(function (f) { return f.n != null || VAZIAS.indexOf(f.t) >= 0 || tem(f); });
  }
  /* os nomes próprios que sobram na frase: a usina que a pessoa disse e a lista não tem ("rondas da Esperantina"). Sem isto a tela abria a que
     estava em foco, e a OS nascia nela. O navegador escreve o nome próprio com maiúscula, e é ela que separa "da Esperantina" de "da equipe";
     a 1ª palavra não conta, porque há navegador que começa a frase com maiúscula, nem a sigla ("no QGBT") */
  function sobra(frase, t, us) {
    OPCOES.forEach(function (o) { t = t.replace(new RegExp(o[1].source, "g"), " "); });
    var resto = t.split(" ");
    var ps = frase.trim().split(/[\s,.;:!?]+/).filter(function (w, i) {
      return i && /^[A-ZÀ-Ý].*[a-zß-ÿ]/.test(w) && !doNome(w, us) && limpo(w).split(" ").some(function (p) { return resto.indexOf(p) >= 0 && VAZIAS.indexOf(p) < 0; });
    });
    return ps.every(function (w) { return COMUNS.test(limpo(w)) || NUM[limpo(w)] != null; }) ? "" : ps.join(" ");
  }
  function entender(frase, usinas) {
    // o "para" do pedido ("OS nova para Ipixuna 2") perderia para o Pará do nome, sem o acento: só o de "do Pará" é nome
    var t = limpo(String(frase == null ? "" : frase).replace(/(\bdo )?\b(para|pra)\b/gi, function (x, doPara) { return doPara ? x : "em"; })), a = OPCOES.filter(function (x) { return x[1].test(t); })[0], area = a ? a[0] : "";
    // o "nova" do pedido ("nova OS", "OS nova na Esperança") não é o do nome da usina
    var pedido = /\bnovas? (?=(os|ordem|ordens|solicita\w*)\b)|\b(os|servico|solicita\w*) novas?(?= (na|no|nas|nos|em|da|do|das|dos|de|para|pra)\b|$)/g;
    var aba, nome = t.replace(pedido, " $2 "), ach = acharUsinas(nome, usinas), sem;
    if (!ach.certas && (sem = acharUsinas(nome.replace(/\b(os|servico|solicita\w*) novas? /, "$1 "), usinas)).usinas.length) ach = sem;      // "OS nova Quixadá": nenhuma se chama Nova Quixadá
    // "OS Campo Belo 2": o que vem depois de "OS" é a usina, e a "Baixada" do nome dela não é um estado de OS
    var ps = t.split(" "), k = ps.indexOf("os") + 1, eram = ps.length;
    while (k && doNome(ps[k], ach.usinas)) ps.splice(k, 1);
    if (ps.length < eram) area = "os";
    aba = ABAS.filter(function (x) { return x[0] === area && x[2].test(x[1] === "hist" ? ps.join(" ") : t); })[0];
    // sobrou nome próprio: com usina achada, ela só se sugere ("Rio Manso do Sul" não abre a Rio Manso 5); sem nenhuma, a tela diz que não a tem
    var sobrou = sobra(String(frase), t, ach.usinas);
    return {area: area, aba: aba ? aba[1] : "", usinas: ach.usinas, certas: ach.certas && !sobrou, todas: /\btodas( as)?( usinas)?\b/.test(t), fora: area && !ach.usinas.length ? sobrou : ""};
  }

  raiz.PocketEntender = {entender: entender, acharUsinas: acharUsinas, partes: partes, som: som};
  if (typeof module !== "undefined" && module.exports) module.exports = raiz.PocketEntender;
})(typeof window !== "undefined" ? window : {});
