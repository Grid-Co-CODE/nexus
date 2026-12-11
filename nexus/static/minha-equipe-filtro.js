/* A regra do filtro da Minha equipe no navegador (11/12/2026; campo/minha_equipe.html). Levi, 11/12/2026: "Em visão do
   responsável > Equipe: Os filtros recarregam a página ao invés de só mostrar os dados filtrados, corrija!".

   A página leva todos os dados do responsável e cada parte filtrável diz o que o filtro precisa (data-equipe,
   data-usina-id, data-busca, data-h). Quem passa é a MESMA regra do servidor (`nexus/campo/minha_equipe.py`: `chave`,
   `filtro`, `passa`), repetida aqui; o teste tests/test_campo_minha_equipe_filtro_local_11_12.py roda as duas no node com
   os mesmos casos. As horas também: a soma do Python (a compensada, a do `sum` desde o Python 3.12) e o arredondamento do
   `round` (o empate vai para o par, pelo valor exato do número), para o "N h programadas" e o resumo do "Não couberam"
   saírem iguais aos do servidor.

   Só funções puras, sem a página: o minha-equipe.js as usa, e o node as carrega pelo `module.exports`. */
(function (raiz) {
  'use strict';
  // os espaços que o `str.split()` do Python separa depois de ficar só o ASCII (o `\s` do JS não tem os \x1c-\x1f)
  var ESPACOS = /[\t\n\v\f\r \x1c-\x1f]+/g;
  // os das pontas que o `str.strip()` do Python tira
  var PONTAS = /^[\s\x1c-\x1f\x85]+|[\s\x1c-\x1f\x85]+$/g;

  // a régua da equipe e da busca: a do Quadro (`pcm.semana._norm`): NFKD, só o que é ASCII, sem caixa, espaços juntados
  function chave(s) {
    return String(s == null ? '' : s).normalize('NFKD').replace(/[^\x00-\x7f]/g, '').toLowerCase()
      .replace(ESPACOS, ' ').trim();
  }
  // a busca como o servidor a lê (`_ctx_quadro`): sem os espaços das pontas, até 160 caracteres, e a chave
  function termo(q) {
    var s = String(q == null ? '' : q).replace(PONTAS, '');
    return chave(Array.from(s).slice(0, 160).join(''));
  }
  // o filtro: as equipes (as chaves, sem repetir, em ordem), a usina (o id do cadastro; null = todas) e a busca
  function filtro(equipes, usinaId, q) {
    var vistas = {}, eq = [];
    (equipes || []).forEach(function (e) {
      var k = chave(e);
      if (k && !vistas[k]) { vistas[k] = true; eq.push(k); }
    });
    eq.sort();
    return {eq: eq, us: usinaId == null || usinaId === '' ? null : Number(usinaId), q: termo(q)};
  }
  // o elemento {eq: [chaves], us: id ou null, busca: texto ou null} passa no filtro? (a busca null não esconde nada)
  function passa(el, f) {
    if (f.us !== null && f.us !== undefined) {
      var us = el.us == null || el.us === '' ? null : Number(el.us);
      if (us !== f.us) return false;
    }
    if (f.eq && f.eq.length) {
      var tem = false, eqs = el.eq || [];
      for (var i = 0; i < eqs.length && !tem; i++) tem = f.eq.indexOf(eqs[i]) >= 0;
      if (!tem) return false;
    }
    if (f.q && el.busca != null && el.busca.indexOf(f.q) < 0) return false;
    return true;
  }

  // a busca do cartão do kanban refeita das partes (11/12/2026, a página leve; Levi: a página tinha ido a 1,8 MB e o
  // `data-busca` repetia o texto do cartão): a chave de cada parte, as vazias fora, juntas por um espaço. É o mesmo que a
  // chave do texto todo (`minha_equipe._busca`: a chave só troca letra por letra e junta os espaços); o teste confere
  function buscaDe(partes) {
    var out = [];
    (partes || []).forEach(function (p) { var k = chave(p); if (k) out.push(k); });
    return out.join(' ');
  }

  // a soma do `sum` do Python (3.12+): a compensada de Neumaier, na mesma ordem
  function soma(lista) {
    var s = 0, c = 0;
    for (var i = 0; i < lista.length; i++) {
      var x = +lista[i] || 0, t = s + x;
      c += Math.abs(s) >= Math.abs(x) ? (s - t) + x : (x - t) + s;
      s = t;
    }
    return c && isFinite(c) ? s + c : s;
  }
  // o `round(v, 1)` do Python: pelo valor exato do número (o 0,15 é 0,1499... e vai a 0,1), o empate exato para o par
  function arred1(v) {
    v = +v || 0;
    var neg = v < 0, txt = Math.abs(v).toFixed(20), p = txt.indexOf('.');
    var inteiro = Number(txt.slice(0, p)), dec = txt.slice(p + 1), d1 = +dec[0], resto = dec.slice(1);
    var meio = '5' + new Array(resto.length).join('0');
    var sobe = resto > meio || (resto === meio && d1 % 2 === 1);
    var decimos = inteiro * 10 + d1 + (sobe ? 1 : 0);
    var r = decimos / 10;
    return neg ? -r : r;
  }
  // o "N h programadas" do dia (`pcm.quadro._horas`): inteiro sem casa, senão uma casa com vírgula
  function horasDoDia(lista) {
    var r = arred1(soma(lista));
    return (r === Math.trunc(r) ? String(Math.trunc(r)) : r.toFixed(1).replace('.', ',')) + ' h';
  }
  // as horas do resumo do "Não couberam" (o `hh` do template: sempre uma casa, com vírgula)
  function horasDaFaixa(lista) {
    return arred1(soma(lista)).toFixed(1).replace('.', ',') + ' h';
  }

  var api = {chave: chave, termo: termo, filtro: filtro, passa: passa, buscaDe: buscaDe, soma: soma, arred1: arred1,
             horasDoDia: horasDoDia, horasDaFaixa: horasDaFaixa};
  raiz.MinhaEquipeFiltro = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
