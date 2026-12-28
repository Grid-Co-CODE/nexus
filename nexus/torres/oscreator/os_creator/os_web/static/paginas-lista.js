/* static/paginas-lista.js — a lista em páginas, o padrão do Nexus (23/12/2026).

   Levi, nas Rondas: "Você tem que dar um scroll gigante para ir para a próxima página. E tem escrito assim, próximas
   1, 2, 3. Não dá para entender [...] O certo seria uma seta"; e, vendo o esboço: "Faz por página, página 1, 2, 3. E aí
   tem o contador ali do lado inferior direito. Quantas linhas tem cada página". As linhas vêm todas na página; aqui só
   se escolhe quais aparecem: trocar de página não vai ao servidor.

   Como entra: <table data-paginas> (ou data-paginas="25"). Sem número, a página tem as linhas que CABEM na tela: a
   lista enche a janela e os botões ficam sempre à vista, sem rolar (no celular, 10 por página e os botões presos
   embaixo). O pé é montado logo depois da caixa da tabela (`data-paginas-caixa`, ou o pai dela).
   - a linha com `hidden` foi tirada por um filtro (o filtro-local.js faz assim) e não conta; a que está em outra página
     leva a classe `pl-fora`. Os dois não se misturam;
   - ordenar (o evento "ordenada" do _ordenar.html) e filtrar (o "filtro-local") voltam à página 1;
   - quem muda as linhas por conta própria chama `PaginasLista.refazer(tabela)`; quem troca o HTML, `montar(raiz)`.
   O estilo é o `pl-*` do nexus.css. */
(function () {
  "use strict";
  if (window.PaginasLista) return;
  var MINIMO = 6, CELULAR = 10;
  function celular() { return window.innerWidth <= 900; }

  // 1 2 3 4 5 … 33: sempre a mesma quantidade de casas, para a seta não andar debaixo do dedo
  function casas(p, n, max) {
    var l = [], i, meio = max - 4;                       // a 1ª, a última e as duas reticências
    if (n <= max) { for (i = 1; i <= n; i++) l.push(i); return l; }
    if (p <= max - 3) { for (i = 1; i <= max - 2; i++) l.push(i); return l.concat(0, n); }
    if (p >= n - max + 4) { l = [1, 0]; for (i = n - max + 3; i <= n; i++) l.push(i); return l; }
    l = [1, 0];
    for (i = p - (meio - 1) / 2; i <= p + (meio - 1) / 2; i++) l.push(i);
    return l.concat(0, n);
  }

  function Lista(tab) {
    var caixa = tab.closest("[data-paginas-caixa]") || tab.parentNode, pag = 1, por = 0, fixo = parseInt(tab.getAttribute("data-paginas"), 10) || 0;
    var pe = document.createElement("nav");
    pe.className = "pl-pe";
    pe.setAttribute("aria-label", "Páginas");
    caixa.appendChild(pe);

    function linhas() { return Array.prototype.filter.call(tab.tBodies[0].rows, function (tr) { return !tr.hidden && !tr.hasAttribute("data-sem-pagina"); }); }
    function cabem(ls) {
      if (fixo) return fixo;
      if (celular() || !ls.length) return CELULAR;
      var alta = 0, topo = tab.tBodies[0].getBoundingClientRect().top + window.scrollY;
      ls.slice(0, 5).forEach(function (tr) { alta = Math.max(alta, tr.getBoundingClientRect().height); });
      if (!alta) return por || CELULAR;                  // a aba escondida não tem medida: fica a de antes
      return Math.max(MINIMO, Math.floor((window.innerHeight - topo - 54 - 18) / alta));
    }
    function botao(rotulo, alvo, desligado, icone) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = icone ? "pl-seta" : "pl-n";
      b.setAttribute("aria-label", rotulo);
      if (icone) { b.title = rotulo; b.innerHTML = '<i class="ph ph-' + icone + '" aria-hidden="true"></i>'; } else b.textContent = alvo;
      b.disabled = !!desligado;
      if (!icone && alvo === pag) b.setAttribute("aria-current", "page");
      b.addEventListener("click", function () { ir(alvo, icone || String(alvo)); });
      return b;
    }
    function ir(p, foco) {
      pag = p;
      desenhar();
      // o foco fica no botão clicado (ele acabou de ser refeito); no fim da lista a seta apaga e ele vai ao número
      var b = pe.querySelector(/^\d+$/.test(foco) ? '[aria-current="page"]' : ".ph-" + foco);
      b = b && b.closest("button");
      if (!b || b.disabled) b = pe.querySelector('[aria-current="page"]');
      if (b) b.focus({preventScroll: true});
      if (celular()) caixa.scrollIntoView({block: "start"});
    }
    // `primeira` é a linha que tem de continuar à vista (a janela mudou de tamanho). Para medir, só as 5 primeiras linhas
    // aparecem: com as 2.000 do Histórico do OS Creator à mostra, cada clique na seta custava meio segundo (23/12/2026)
    function desenhar(primeira) {
      var ls = linhas(), n;
      Array.prototype.forEach.call(tab.tBodies[0].rows, function (tr) { if (tr.hidden || tr.hasAttribute("data-sem-pagina")) tr.classList.remove("pl-fora"); });
      ls.forEach(function (tr, i) { tr.classList[i < 5 ? "remove" : "add"]("pl-fora"); });
      por = cabem(ls);
      if (primeira >= 0) pag = Math.floor(primeira / por) + 1;
      n = Math.max(1, Math.ceil(ls.length / por));
      pag = Math.max(1, Math.min(pag, n));
      ls.forEach(function (tr, i) { tr.classList[i < (pag - 1) * por || i >= pag * por ? "add" : "remove"]("pl-fora"); });
      pe.textContent = "";
      pe.hidden = !ls.length;
      var nums = document.createElement("div"), conta = document.createElement("span");
      nums.className = "pl-nums";
      if (n > 1) {
        nums.appendChild(botao("Página anterior", pag - 1, pag === 1, "caret-left"));
        casas(pag, n, celular() ? 5 : 7).forEach(function (c) {
          if (c) { nums.appendChild(botao("Página " + c, c)); return; }
          var r = document.createElement("span");
          r.className = "pl-r"; r.textContent = "…"; r.setAttribute("aria-hidden", "true");
          nums.appendChild(r);
        });
        nums.appendChild(botao("Próxima página", pag + 1, pag === n, "caret-right"));
      }
      conta.className = "pl-conta";
      conta.setAttribute("role", "status");
      conta.textContent = n > 1 ? por + " linhas por página" : ls.length + (ls.length === 1 ? " linha" : " linhas");
      conta.title = ls.length + (ls.length === 1 ? " linha" : " linhas") + " no total";
      pe.appendChild(nums);
      pe.appendChild(conta);
      // a última página tem menos linhas: a altura fica, e os botões não sobem
      var corpo = tab.parentNode, l1 = ls[(pag - 1) * por];
      corpo.style.minHeight = n > 1 && !celular() && l1 ? Math.round(tab.tHead.offsetHeight + por * l1.getBoundingClientRect().height) + "px" : "";
    }
    this.refazer = function (volta) { if (volta) pag = 1; desenhar(); };
    // a janela mudou: a 1ª linha à vista continua à vista (medida no desenhar: na página 2 as 5 primeiras estão escondidas)
    this.medir = function () { if (!fixo) desenhar((pag - 1) * por); };
    desenhar();
  }

  function vivas() { return Array.prototype.filter.call(document.querySelectorAll("table[data-paginas]"), function (t) { return t._paginas; }); }
  function montar(raiz) {
    (raiz || document).querySelectorAll("table[data-paginas]").forEach(function (t) { if (!t._paginas && t.tBodies[0] && t.tHead) t._paginas = new Lista(t); });
  }
  window.PaginasLista = {
    montar: montar,
    casas: casas,                                        // a lista em páginas do servidor usa as mesmas casas (OS Creator Pocket)
    refazer: function (tab, fica) { if (tab && tab._paginas) tab._paginas.refazer(!fica); }
  };
  document.addEventListener("ordenada", function (ev) { window.PaginasLista.refazer(ev.target); });
  document.addEventListener("filtro-local", function () { vivas().forEach(function (t) { t._paginas.refazer(true); }); });
  var espera;
  function medirTodas() { clearTimeout(espera); espera = setTimeout(function () { vivas().forEach(function (t) { t._paginas.medir(); }); }, 120); }
  window.addEventListener("resize", medirTodas);
  window.addEventListener("load", medirTodas);          // a letra e o ícone chegaram: a altura muda
  montar(document);
})();
