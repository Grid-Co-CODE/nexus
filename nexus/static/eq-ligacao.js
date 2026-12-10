/* A ligação de cada inversor do cadastro ao inversor da fonte, na tabela dos inversores de Base > Equipamentos das usinas
   (17/11/2026). Só a conta, sem a página: o cadastro-equipamentos.js desenha e grava, e os testes rodam isto no node.

   Levi, na Rio do Peixe I e II: "esse ligar aí só aparece que não está ligado no tempo real e não deixa a pessoa fazer uma
   ligação real"; "o na fonte eu acho que seria a leitura da fonte em si". A ligação de verdade é a do livro da plataforma
   (`nexus_depara`: o id do inversor na fonte → o nome do cadastro), a mesma do editor De-para dela, e vale no tempo real.
   Aqui:
   - `fontesPorChave(cartoes)`: as fontes de cada chave do supervisório que a plataforma liga inversor a inversor (API PV,
     conta oem@, scadaGridco) e que ela leu. Fonte que liga pelo nome (Athon, Axis), sem leitura ou com erro fica fora:
     nela o Equipamento Supervisório segue digitado;
   - `alvoDo(x, fonte)`: o inversor do cadastro da plataforma que é este inversor do Nexus (o nome no supervisório e, sem
     ele, o nome do equipamento), a mesma régua do `depara_fontes._inversor_do_nexus`;
   - `efetiva(fonte, rascunho)`: a ligação de agora com o que a pessoa escolheu por cima. Escolher o inversor da fonte
     que hoje está noutro do cadastro o TIRA de lá (um inversor da fonte é um inversor do cadastro);
   - `decisoes(fonte, rascunho)`: o que mandar ao `/api/admin/de-para/decidir` ({id da fonte: nome do cadastro}). O que
     só perdeu a ligação manda "" (desfaz) quando ela era decidida na tela; a do código ou do nome não se desfaz por lá, e
     a releitura dos cartões depois de gravar mostra como ficou;
   - `desconsiderar(fonte, rascunho)` (10/12/2026): os ids da fonte que perdem a ligação PELO NOME (ou pelo código) porque
     outro id DE MESMO NOME foi escolhido para o mesmo inversor do cadastro. Levi, na Segredo 1.3: "Inversor 3.4 tem dois na fonte porém
     eu não consigo escolher qual eu quero visualizar, acaba ficando ligado em dois" — a API PV lista o INVERSOR04
     substituído ao lado do novo, os dois casam pelo nome, e ligação pelo nome não se desfaz pelo livro. O Salvar manda
     esses ao "Desconsiderar" da plataforma (só na fonte que diz `desconsidera`). Escolher "sem ligação" sem pôr outro no
     lugar não desconsidera nada: tirar a leitura de um inversor da usina é escolha do botão do cartão, não um efeito.
   - `nomesDaFonte(cartoes)` e `opcoesPeloNome(nomes, atual, outros)` (10/12/2026): a fonte que manda o NOME do inversor
     numa usina que a plataforma ainda não conhece (sem alvo no cadastro dela: a chave nova, ainda com a aba). Levi, na
     União 1 e 2: "não consigo nem alterar pq só tem a opção da UNI [...] o certo seria eu conseguir fazer tudo pela tela
     de Equipamentos". A fonte (a conta oem@ da API PV) manda "UG1 INVERSOR01", mas sem a usina no cadastro da plataforma
     não há a quem ligar, e a coluna virava "fora do cadastro da plataforma", sem escolha. Agora ela lista os nomes que a
     fonte manda e o escolhido vai ao Equipamento Supervisório do Nexus: no Salvar a usina passa a valer pelo Nexus e a
     plataforma liga pelo nome.
   - `sugerirPeloNumero(nexus, fonte)` (10/12/2026): a ligação que "faz sentido" pelos números do nome. Levi, na União:
     "Adiciona mais uma coluna de na fonte [...] se fizer sentido, já linka automático. Se não fizer, a pessoa vai lá e
     faz". "UG1 INVERSOR01" tem os números 1.1, como o "Inversor 1.1" (ou o "UNI_Inv_1.1" que ele tinha). Só vale o par
     de mão única: o da fonte com UM inversor do Nexus de mesmos números, e esse inversor com UM da fonte. Nada grava:
     a tela põe no rascunho, marcado como sugerido, e a pessoa confere e salva. */
(function (raiz) {
  'use strict';

  function norm(s) {
    return String(s == null ? '' : s).normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/\s+/g, ' ').trim();
  }

  function fontesPorChave(cartoes) {
    var out = {};
    (cartoes || []).forEach(function (c) {
      if (c == null || c.supervisorio_id == null || !c.edita_inversor || c.erro || c.sem_leitura) return;
      // o desconsiderado não é desta usina: fora da escolha (o "Desfazer" fica no cartão do De-para)
      var linhas = (c.linhas || []).filter(function (l) { return l && l.id !== '' && l.id != null && l.modo !== 'desconsiderado'; });
      if (!linhas.length || !(c.alvos || []).length) return;
      (out[c.supervisorio_id] = out[c.supervisorio_id] || []).push({
        chave: c.fonte + '|' + c.plant_id, fonte: c.fonte, plant_id: c.plant_id, fonte_nome: c.fonte_nome || c.fonte,
        leuHoje: !c.fonte_hoje_erro,                // sem a leitura de hoje (o Nexus não abre a API PV), "não mandou hoje" não se sabe
        desconsidera: !!c.desconsidera, usina: c.usina || '',
        linhas: linhas.map(function (l) {
          return {id: String(l.id), rotulo: l.fonte || '', repetido: !!l.repetido, modo: l.modo,
                  alvo: l.alvo && l.alvo.nome ? String(l.alvo.nome) : null, hoje: l.na_fonte_hoje !== false,
                  substituido: !!l.substituido};
        }),
        alvos: (c.alvos || []).filter(function (a) { return a && a.nome; })
      });
    });
    return out;
  }

  function alvoDo(x, fonte) {
    var sup = norm(x && x.equipamento_supervisorio), nome = norm(x && x.nome), alvos = (fonte && fonte.alvos) || [];
    var i;
    if (sup) for (i = 0; i < alvos.length; i++) if (norm(alvos[i].nome) === sup) return alvos[i];
    if (nome) for (i = 0; i < alvos.length; i++) if (norm(alvos[i].nome) === nome || norm(alvos[i].exibicao) === nome) return alvos[i];
    return null;
  }

  // {porId: {id da fonte: nome do alvo | null}, porAlvo: {nome do alvo: [ids da fonte]}}
  function efetiva(fonte, rascunho) {
    var porId = {}, r = rascunho || {};
    fonte.linhas.forEach(function (l) { porId[l.id] = l.alvo; });
    Object.keys(r).forEach(function (alvo) {
      Object.keys(porId).forEach(function (id) { if (porId[id] === alvo) porId[id] = null; });
      if (r[alvo]) porId[String(r[alvo])] = alvo;
    });
    var porAlvo = {};
    fonte.linhas.forEach(function (l) { var a = porId[l.id]; if (a) (porAlvo[a] = porAlvo[a] || []).push(l.id); });
    return {porId: porId, porAlvo: porAlvo};
  }

  function decisoes(fonte, rascunho) {
    var ef = efetiva(fonte, rascunho).porId, out = {};
    fonte.linhas.forEach(function (l) {
      var novo = ef[l.id];
      if (novo === l.alvo) return;
      if (novo) out[l.id] = novo;
      else if (l.modo === 'decidido') out[l.id] = '';
    });
    return out;
  }

  function desconsiderar(fonte, rascunho) {
    if (!fonte || !fonte.desconsidera) return [];
    var ef = efetiva(fonte, rascunho), out = [], rot = {};
    fonte.linhas.forEach(function (l) { rot[l.id] = norm(l.rotulo); });
    fonte.linhas.forEach(function (l) {
      if (!l.alvo || ef.porId[l.id]) return;
      // a decidida o `decisoes` desfaz (""); mas, com o nome igual ao do alvo, ela voltaria a ligar pelo nome
      if (l.modo === 'decidido' && norm(l.rotulo) !== norm(l.alvo)) return;
      // só o de MESMO NOME do que ficou no alvo (o substituído ao lado do novo): o de outro nome pode ser um inversor de
      // verdade com o nome trocado, e tirar a leitura dele da usina seria perder geração; esse se liga a outro, ou se
      // desconsidera pelo botão do cartão
      var ficou = ef.porAlvo[l.alvo] || [];
      if (ficou.some(function (id) { return rot[id] && rot[id] === rot[l.id]; })) out.push(l.id);
    });
    return out;
  }

  // {id da chave: [{fonte_nome, nomes: [o nome que a fonte dá a cada inversor, sem repetir, na ordem natural]}]}: só a
  // fonte lida, sem erro, que liga por inversor e cuja usina a plataforma ainda não conhece (sem alvo nenhum)
  function nomesDaFonte(cartoes) {
    var out = {};
    (cartoes || []).forEach(function (c) {
      if (c == null || c.supervisorio_id == null || !c.edita_inversor || c.erro || c.sem_leitura || (c.alvos || []).length) return;
      var vistos = {}, nomes = [];
      (c.linhas || []).forEach(function (l) {
        var n = l && l.modo !== 'desconsiderado' ? String(l.fonte || '').trim() : '';
        if (n && n !== String(l.id) && !vistos[norm(n)]) { vistos[norm(n)] = true; nomes.push(n); }
      });
      if (!nomes.length) return;
      nomes.sort(function (a, b) { return a.localeCompare(b, 'pt-BR', {numeric: true}); });
      (out[c.supervisorio_id] = out[c.supervisorio_id] || []).push({fonte_nome: c.fonte_nome || c.fonte, nomes: nomes});
    });
    return out;
  }

  // As opções da escolha pelo nome: [{nome, sel, de}] (`de` = o inversor do Nexus que já tem esse nome, para a tela
  // dizer "no Inversor 1.2"). O nome de agora que a fonte NÃO manda (o "UNI_Inv_1.1" da chave antiga) vem primeiro,
  // marcado `fora`, para ninguém perder de vista o que está gravado. `outros` = [{nome, equipamento_supervisorio}] dos
  // outros inversores da mesma chave.
  function opcoesPeloNome(nomes, atual, outros) {
    var a = norm(atual), de = {}, out = [];
    (outros || []).forEach(function (o) { var k = norm(o && o.equipamento_supervisorio); if (k && !de[k]) de[k] = o.nome || ''; });
    if (a && !(nomes || []).some(function (n) { return norm(n) === a; })) out.push({nome: String(atual), sel: true, de: '', fora: true});
    (nomes || []).forEach(function (n) { out.push({nome: n, sel: !!a && norm(n) === a, de: de[norm(n)] || '', fora: false}); });
    return out;
  }

  // os números do nome, na ordem: "UG1 INVERSOR01" e "Inversor 1.1" dão "1.1"; sem número, ""
  function numeros(s) {
    return (String(s == null ? '' : s).match(/\d+/g) || []).map(function (n) { return String(Number(n)); }).join('.');
  }

  // nexus = [{k, nomes: [o nome do equipamento, o nome no supervisório de hoje...]}] (os sem ligação); fonte = [{id,
  // nome}] (os da fonte sem ligação). Devolve [{k, id}]: só os pares de mão única pelos números do nome
  function sugerirPeloNumero(nexus, fonte) {
    var daFonte = {}, doNexus = {};
    (fonte || []).forEach(function (f) {
      var n = numeros(f && f.nome);
      if (n) (daFonte[n] = daFonte[n] || []).push(f.id);
    });
    (nexus || []).forEach(function (x) {
      var vistos = {};
      (x.nomes || []).forEach(function (nome) {
        var n = numeros(nome);
        if (n && !vistos[n]) { vistos[n] = true; (doNexus[n] = doNexus[n] || []).push(x.k); }
      });
    });
    var porK = {}, out = [];
    Object.keys(daFonte).forEach(function (n) {
      if (daFonte[n].length !== 1 || !doNexus[n] || doNexus[n].length !== 1) return;
      var k = doNexus[n][0];
      (porK[k] = porK[k] || []).push(daFonte[n][0]);
    });
    // o inversor do Nexus que casou com dois da fonte (o "1.1" do nome e o "2.3" do supervisório antigo) fica sem
    Object.keys(porK).forEach(function (k) { if (porK[k].length === 1) out.push({k: k, id: porK[k][0]}); });
    return out;
  }

  var api = {norm: norm, fontesPorChave: fontesPorChave, alvoDo: alvoDo, efetiva: efetiva, decisoes: decisoes,
             desconsiderar: desconsiderar, nomesDaFonte: nomesDaFonte, opcoesPeloNome: opcoesPeloNome,
             numeros: numeros, sugerirPeloNumero: sugerirPeloNumero};
  raiz.EqLigacao = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
