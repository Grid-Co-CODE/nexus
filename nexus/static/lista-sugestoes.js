/* Lista de sugestões do Nexus para um campo de texto (12/11/2026): no lugar do <datalist> do navegador.

   Levi, 12/11/2026, no campo "usina do cadastro" das Ligações: "Esses dados suspensos tá escroto demais, tem que estar
   alinhado com o campo!". É o mesmo comportamento do pcm-etiqueta.js (19/10/2026), em componente genérico: o campo traz
   data-lista="<id>" e a página traz um <script type="application/json" id="<id>"> com as opções (texto). A lista abre
   colada embaixo do campo, com a largura dele (ou mais, até o limite da tela), filtra sem acento e sem caixa, as que
   COMEÇAM com o texto primeiro, anda com as setas, escolhe com Enter ou clique, fecha com Esc ou clicando fora.
   É position:fixed e se reposiciona pelo campo ao abrir, ao rolar (qualquer rolagem, a da tabela .cad-rolagem inclusive:
   o overflow da tabela cortaria uma lista absoluta) e ao redimensionar. Vale qualquer texto digitado.
   `filtrar` é pura, para o teste no node.

   Opcional (05/12/2026, o diagnóstico dos casos de ETM; Levi: digitar um nome que não existe oferece "Adicionar «nome»
   como diagnóstico"): o campo com data-novo="<modelo com {} no lugar do texto>" ganha, no fim da lista, a opção de criar o
   que foi digitado quando nenhuma opção é igual (sem acento, sem caixa e sem espaço, a régua do servidor). Escolhê-la põe o
   texto no campo e marca data-novo-escolhido com ele: a página só cria o novo quando o valor ainda é esse (o erro de
   digitação não vira item novo sem a pessoa escolher). Sem data-novo, nada muda. `novoDe` é pura, para o teste. */
(function (raiz) {
  "use strict";

  function sem(s) {
    return String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/\s+/g, " ").trim();
  }
  function filtrar(lista, q) {
    var alvo = sem(q);
    if (!alvo) return lista.slice();
    var comeca = [], contem = [];
    lista.forEach(function (e) {
      var n = sem(e);
      if (n.indexOf(alvo) === 0) comeca.push(e); else if (n.indexOf(alvo) >= 0) contem.push(e);
    });
    return comeca.concat(contem);
  }
  // a régua do criar é a do servidor (`diagnosticos.chave`, revisão de 05/12/2026): NFKD, sem as marcas de acento (Mn),
  // sem caixa, sem espaço. O `sem` (o filtro de todas as telas) fica como está
  function chaveDoNovo(s) {
    return String(s || "").normalize("NFKD").replace(/\p{Mn}/gu, "").toLowerCase().replace(/\s+/g, "");
  }
  // o rótulo da opção de criar (o modelo com o texto digitado), ou "" quando não há o que criar (igual a um da lista, ou
  // de chave vazia: só marcas de acento, que o servidor recusa)
  function novoDe(lista, q, modelo) {
    var t = String(q || "").replace(/\s+/g, " ").trim();
    var k = chaveDoNovo(t);
    if (!modelo || !k) return "";
    return (lista || []).some(function (e) { return chaveDoNovo(e) === k; }) ? "" : String(modelo).replace("{}", t);
  }
  /* As opções ao ABRIR a lista (10/12/2026, Levi, na Curva do dia da Análise de ETM: "só está aparecendo o último dia. Eu
     quero conseguir selecionar [...] qualquer dia do período"): o campo que já traz uma opção inteira da lista (o dia que a
     tela pôs, a coluna proposta, a usina escolhida) abria filtrado por ela e mostrava só ela. Ao abrir, o valor que é uma
     opção da lista mostra a lista toda, com ela marcada (`atual`); digitar filtra como sempre. Pura, para o teste. */
  function aoAbrir(lista, q) {
    var alvo = sem(q), atual = -1;
    if (alvo) for (var i = 0; i < lista.length; i++) if (sem(lista[i]) === alvo) { atual = i; break; }
    return atual < 0 ? { itens: filtrar(lista, q), atual: -1 } : { itens: lista.slice(), atual: atual };
  }
  raiz.ListaSugestoes = { filtrar: filtrar, sem: sem, novoDe: novoDe, aoAbrir: aoAbrir };
  if (typeof document === "undefined") return;

  var MENU_ID = "ls-menu";
  var menu = document.createElement("div");
  menu.className = "ls-menu";
  menu.id = MENU_ID;
  menu.setAttribute("role", "listbox");
  menu.hidden = true;
  document.body.appendChild(menu);
  // inteira: a lista acabou de abrir (o aoAbrir vale até a pessoa digitar)
  var campo = null, itens = [], ativo = -1, cache = {}, inteira = false;

  function opcoes(id) {
    if (!(id in cache)) {
      var no = document.getElementById(id), l = [];
      try { l = JSON.parse(no ? no.textContent : "[]") || []; } catch (e) { l = []; }
      cache[id] = l;
    }
    return cache[id];
  }
  function fechar() {
    menu.hidden = true;
    if (campo) { campo.setAttribute("aria-expanded", "false"); campo.removeAttribute("aria-activedescendant"); }
    campo = null; itens = []; ativo = -1;
  }
  function posicionar() {
    if (!campo) return;
    var r = campo.getBoundingClientRect(), vw = document.documentElement.clientWidth || window.innerWidth;
    var larg = Math.min(Math.max(r.width, 280), vw - 16);
    menu.style.width = larg + "px";
    menu.style.left = Math.max(8, Math.min(r.left, vw - larg - 8)) + "px";
    var embaixo = window.innerHeight - r.bottom, alto = Math.min(menu.scrollHeight, 280);
    menu.style.top = (embaixo >= alto + 12 || embaixo >= r.top ? r.bottom + 4 : r.top - alto - 4) + "px";
  }
  function marcar(i) {
    ativo = i;
    itens.forEach(function (b, j) { b.setAttribute("aria-selected", j === i ? "true" : "false"); });
    if (campo) {
      if (itens[i]) campo.setAttribute("aria-activedescendant", itens[i].id); else campo.removeAttribute("aria-activedescendant");
    }
    if (itens[i]) itens[i].scrollIntoView({ block: "nearest" });
  }
  function escolher(valor, novo) {
    if (!campo) return;
    var c = campo;
    c.value = valor;
    if (novo) c.setAttribute("data-novo-escolhido", valor); else c.removeAttribute("data-novo-escolhido");
    fechar();
    c.dispatchEvent(new Event("input", { bubbles: true }));
    c.focus();
  }
  function desenhar() {
    var todas = opcoes(campo.getAttribute("data-lista"));
    var vez = inteira ? aoAbrir(todas, campo.value) : { itens: filtrar(todas, campo.value), atual: -1 };
    // filtrando, as 60 primeiras; a lista inteira vai até 500, com a marcada dentro (a janela anda até ela)
    var teto = vez.atual >= 0 ? 500 : 60, ini = vez.atual >= teto ? vez.atual - Math.floor(teto / 2) : 0;
    var achadas = vez.itens.slice(ini, ini + teto), marcada = vez.atual >= 0 ? vez.atual - ini : -1;
    menu.innerHTML = "";
    itens = [];
    achadas.forEach(function (e, i) {
      var b = document.createElement("button");
      b.type = "button";
      b.id = MENU_ID + "-" + i;
      b.className = "ls-op";
      b.setAttribute("role", "option");
      b.textContent = e;
      b.addEventListener("mousedown", function (ev) { ev.preventDefault(); escolher(e); });
      menu.appendChild(b);
      itens.push(b);
    });
    var rotNovo = novoDe(todas, campo.value, campo.getAttribute("data-novo"));
    if (rotNovo) {
      var t = campo.value.replace(/\s+/g, " ").trim(), bn = document.createElement("button");
      bn.type = "button";
      bn.id = MENU_ID + "-" + achadas.length;
      bn.className = "ls-op ls-novo";
      bn.setAttribute("role", "option");
      bn.textContent = rotNovo;
      bn.addEventListener("mousedown", function (ev) { ev.preventDefault(); escolher(t, true); });
      menu.appendChild(bn);
      itens.push(bn);
    }
    if (!achadas.length && !rotNovo) {
      var p = document.createElement("p");
      p.className = "ls-vazio";
      p.textContent = todas.length ? "Nada com esse nome na lista: vale o que você digitou." : "Digite o que procura.";
      menu.appendChild(p);
    }
    menu.hidden = false;
    campo.setAttribute("aria-expanded", "true");
    posicionar();
    marcar(marcada);
    posicionar();
  }
  // o campo dentro de um <dialog> aberto (o Pôr uma usina das ETMs › Satélite, 09/12/2026): a janela fica numa camada por
  // cima da página, e a lista presa ao <body> abria por trás dela. A lista vai para dentro da janela enquanto ela usa
  function abrir(c) {
    campo = c;
    var dono = (c.closest && c.closest("dialog")) || document.body;
    if (menu.parentNode !== dono) dono.appendChild(menu);
    inteira = true;
    desenhar();
  }

  // A lista abre no foco só quando o foco é da pessoa (10/12/2026, a rodada de QA visual da Validação de dados): o Pôr uma
  // usina e o Mudar da Satélite e o Apontar problema dos Casos abrem a janela e põem o foco no campo por código, e a lista
  // (184 px) abria sozinha por cima dos campos de baixo e dos botões. Foco da pessoa = o Tab, ou o toque no próprio campo
  // (ou no rótulo dele) no último segundo. Digitar, clicar no campo e a seta para baixo abrem sempre. "Digitar" é o
  // input da pessoa (isTrusted): o input que o escolher() dispara depois de fechar (e o de uma tela que preenche o campo
  // por código) não reabre a lista; reabria por cima da linha de baixo e só fechava com Esc (rodada 2 do QA, 10/12/2026).
  var gesto = {alvo: null, tecla: "", t: 0};
  if (typeof document !== "undefined" && document.addEventListener) {
    document.addEventListener("pointerdown", function (ev) { gesto = {alvo: ev.target, tecla: "", t: Date.now()}; }, true);
    document.addEventListener("keydown", function (ev) { gesto = {alvo: null, tecla: ev.key, t: Date.now()}; }, true);
  }
  function focoDaPessoa(c) {
    if (Date.now() - gesto.t > 1000) return false;
    if (gesto.tecla === "Tab") return true;
    var a = gesto.alvo;
    if (!a) return false;
    if (a === c || (c.contains && c.contains(a))) return true;
    var rot = a.closest && a.closest("label");
    return !!(rot && rot.control === c);
  }

  function ligar(c) {
    if (c.__listaLigada) return;
    c.__listaLigada = true;
    c.setAttribute("role", "combobox");
    c.setAttribute("aria-autocomplete", "list");
    c.setAttribute("aria-controls", MENU_ID);
    c.setAttribute("aria-expanded", "false");
    c.setAttribute("autocomplete", "off");
    c.addEventListener("focus", function () { if (focoDaPessoa(c)) abrir(c); });
    c.addEventListener("click", function () { if (campo !== c) abrir(c); });
    c.addEventListener("input", function (ev) { if (campo === c) { inteira = false; desenhar(); } else if (ev.isTrusted) abrir(c); });
    c.addEventListener("blur", function () { setTimeout(function () { if (campo === c && document.activeElement !== c) fechar(); }, 120); });
    c.addEventListener("keydown", function (ev) {
      if (campo !== c) { if (ev.key === "ArrowDown") { abrir(c); ev.preventDefault(); } return; }
      if (ev.key === "ArrowDown") { ev.preventDefault(); marcar(Math.min(ativo + 1, itens.length - 1)); }
      else if (ev.key === "ArrowUp") { ev.preventDefault(); marcar(Math.max(ativo - 1, 0)); }
      else if (ev.key === "Enter" && ativo >= 0) { ev.preventDefault(); itens[ativo].dispatchEvent(new MouseEvent("mousedown")); }
      else if (ev.key === "Escape") { ev.preventDefault(); fechar(); }
    });
  }
  document.querySelectorAll("input[data-lista]").forEach(ligar);
  // a parte da página que troca sem recarregar (07/12/2026, o painel da usina em Base › Metas e equipamentos): liga os
  // campos novos e esquece as listas guardadas (a lista de outra usina não vale para esta)
  raiz.listaSugestoesReligar = function (de) {
    cache = {};
    fechar();
    (de || document).querySelectorAll("input[data-lista]").forEach(ligar);
  };
  // liga só os campos novos de uma parte que chegou depois (11/12/2026, o pedaço da Minha equipe: o campo "Tipo" do
  // Backlog), sem fechar a lista aberta e sem esquecer as guardadas: a pessoa pode estar escolhendo a equipe naquela hora
  raiz.listaSugestoesLigar = function (de) {
    (de || document).querySelectorAll("input[data-lista]").forEach(ligar);
  };
  window.addEventListener("resize", posicionar);
  document.addEventListener("scroll", function () { if (campo) posicionar(); }, true);
})(typeof window !== "undefined" ? window : globalThis);
