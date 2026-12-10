/* A tabela que se copia e se baixa em Excel (09/12/2026, Levi, nas ETMs: "quero que essas tabelas sejam exportáveis para
   Excel [...] Ou que dê para selecionar e já copiar para colar logo, que nem é na parte de coletas da performance").
   Dois jeitos, o mesmo do Conversor da Coletas (coletas_app.html):
   - table[data-copiavel="celulas"]: segurar o botão e arrastar marca o retângulo; ao soltar, ele vai para a área de
     transferência (o clique numa célula copia a célula; Ctrl+C copia de novo; Esc tira a marca). TAB entre colunas e o
     número como a tela mostra, com vírgula: o Excel em pt-BR cola número, não texto. "—" vai vazio.
   - os botões [data-tc-copiar="<id da tabela>"] (a tabela inteira, com o cabeçalho) e [data-tc-excel="<id>"] com
     data-tc-url (o .xlsx montado no servidor, nexus/performance/tabela_xlsx.py: o número vai como número, a data como
     data). table[data-copiavel="barra"]: só os botões (a linha que abre o caso no clique, a Lista dos Casos de ETM).
   A coluna com th/td [data-tc-fora] (as ações, Mudar e Tirar) não entra; a célula pode trazer o valor em data-tc; o nome
   do arquivo vem do data-tc-nome da tabela. A tabela que a página reescreve (a consulta, a Análise) segue valendo: tudo
   é lido na hora do clique. */
(function () {
  "use strict";
  var aviso = null, avisoT = null, sel = null;

  function avisar(t) {
    if (!aviso) {
      aviso = document.createElement("div");
      aviso.className = "tc-aviso";
      aviso.setAttribute("role", "status");
      document.body.appendChild(aviso);
    }
    aviso.textContent = t;
    aviso.hidden = false;
    clearTimeout(avisoT);
    avisoT = setTimeout(function () { aviso.hidden = true; }, 2600);
  }
  function texto(c) {
    var v = c.hasAttribute("data-tc") ? c.getAttribute("data-tc") : c.textContent;
    v = (v || "").replace(/\s+/g, " ").trim();
    return v === "—" || v === "–" ? "" : v;
  }
  function vale(c) { return !c.hasAttribute("data-tc-fora"); }
  function cabecalho(t) {
    var h = t.tHead && t.tHead.rows.length ? t.tHead.rows[t.tHead.rows.length - 1] : null;
    return h ? Array.prototype.filter.call(h.cells, vale).map(texto) : [];
  }
  // as linhas do corpo que estão à vista, cada uma com as células que entram
  function corpo(t) {
    var out = [];
    Array.prototype.forEach.call(t.tBodies, function (tb) {
      Array.prototype.forEach.call(tb.rows, function (tr) {
        if (!tr.hidden) out.push(Array.prototype.filter.call(tr.cells, vale));
      });
    });
    return out;
  }
  function plural(n, um, varios) { return n + " " + (n === 1 ? um : varios); }

  function reserva(t) {
    var a = document.createElement("textarea");
    a.value = t;
    a.setAttribute("readonly", "");
    a.style.position = "fixed";
    a.style.opacity = "0";
    document.body.appendChild(a);
    a.select();
    var ok = false;
    try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
    a.remove();
    return ok;
  }
  function copiar(linhas, rotulo) {
    var t = linhas.map(function (l) { return l.join("\t"); }).join("\r\n");
    function ok() { avisar(rotulo); }
    function falhou() { if (reserva(t)) ok(); else avisar("Não consegui copiar: o navegador recusou a área de transferência."); }
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(t).then(ok, falhou);
    else falhou();
  }

  // as funções puras ficam à mão do teste no node (tests/test_validacao_de_dados_09_12.py), que não tem página
  if (typeof globalThis !== "undefined") globalThis.TabelaCopiavel = {valor: valor, texto: texto, arquivo: arquivo};
  if (typeof document === "undefined") return;

  // ── a seleção com o mouse ──────────────────────────────────────────────────────────────────────────────────────────
  function faixa() {
    return [Math.min(sel.a[0], sel.z[0]), Math.max(sel.a[0], sel.z[0]), Math.min(sel.a[1], sel.z[1]), Math.max(sel.a[1], sel.z[1])];
  }
  function marcar() {
    document.querySelectorAll("table[data-copiavel] .tc-marc").forEach(function (c) { c.classList.remove("tc-marc"); });
    if (!sel) return;
    var f = faixa();
    for (var r = f[0]; r <= f[1]; r++) for (var c = f[2]; c <= f[3]; c++) if (sel.g[r][c]) sel.g[r][c].classList.add("tc-marc");
  }
  function acha(cel) {
    for (var r = 0; r < sel.g.length; r++) { var c = sel.g[r].indexOf(cel); if (c >= 0) return [r, c]; }
    return null;
  }
  function celulaDe(alvo) {
    var c = alvo && alvo.closest && alvo.closest("td, th");
    if (!c || !vale(c) || !c.parentNode || !c.parentNode.parentNode || c.parentNode.parentNode.tagName !== "TBODY") return null;
    var t = c.closest("table");
    return t && t.getAttribute("data-copiavel") === "celulas" ? c : null;
  }
  function copiarSelecao() {
    var f = faixa(), linhas = [];
    for (var r = f[0]; r <= f[1]; r++) {
      var l = [];
      for (var c = f[2]; c <= f[3]; c++) l.push(sel.g[r][c] ? texto(sel.g[r][c]) : "");
      linhas.push(l);
    }
    var n = f[1] - f[0] + 1, m = f[3] - f[2] + 1;
    copiar(linhas, n * m === 1 ? "Copiado: " + (linhas[0][0] || "(vazio)")
      : "Copiado: " + plural(n, "linha", "linhas") + " × " + plural(m, "coluna", "colunas") + ". Cole no Excel com Ctrl+V.");
  }
  document.addEventListener("mousedown", function (e) {
    var c = e.button === 0 ? celulaDe(e.target) : null;
    if (!c || e.target.closest("a, button, input, select, textarea, label, summary")) {
      if (sel && !sel.arrastando) { sel = null; marcar(); }
      return;
    }
    e.preventDefault();
    var t = c.closest("table");
    sel = {t: t, g: corpo(t), arrastando: true};
    var p = acha(c);
    if (!p) { sel = null; return; }
    sel.a = sel.z = p;
    marcar();
  });
  document.addEventListener("mouseover", function (e) {
    if (!sel || !sel.arrastando) return;
    var c = celulaDe(e.target);
    if (!c || c.closest("table") !== sel.t) return;
    var p = acha(c);
    if (p && (p[0] !== sel.z[0] || p[1] !== sel.z[1])) { sel.z = p; marcar(); }
  });
  document.addEventListener("mouseup", function () {
    if (!sel || !sel.arrastando) return;
    sel.arrastando = false;
    copiarSelecao();
  });
  document.addEventListener("keydown", function (e) {
    if (!sel || sel.arrastando || !document.contains(sel.t)) return;
    if (e.key === "Escape") { sel = null; marcar(); }
    else if ((e.ctrlKey || e.metaKey) && (e.key === "c" || e.key === "C") && !String(window.getSelection() || "")) {
      e.preventDefault();
      copiarSelecao();
    }
  });

  // ── o valor da célula para o Excel: o texto pt-BR que a tela mostra, lido de volta ─────────────────────────────────
  function valor(c) { return valorDoTexto(texto(c)); }
  function valorDoTexto(v) {
    if (typeof v === "number") return isFinite(v) ? {n: v, f: v % 1 ? "#,##0.00" : "#,##0"} : null;
    v = v == null ? "" : String(v).trim();
    if (!v) return null;
    var m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(v);
    if (m) return {d: m[3] + "-" + m[2] + "-" + m[1]};
    m = /^([+\-−]?)\s*(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d+))?\s*(%?)$/.exec(v);
    if (m && !/^0\d/.test(m[2])) {                 // "0123" é código, não número: fica texto
      var n = parseFloat(m[2].replace(/\./g, "") + (m[3] ? "." + m[3] : ""));
      if (m[1] && m[1] !== "+") n = -n;
      var d = m[3] ? m[3].length : 0, casas = d ? "." + new Array(d + 1).join("0") : "";
      return m[4] ? {n: +(n / 100).toFixed(d + 2), f: "0" + casas + "%"} : {n: n, f: "#,##0" + casas};
    }
    return v;
  }
  function arquivo(nome) { return (nome || "Tabela").replace(/[\\/:*?"<>|]+/g, " ").replace(/\s+/g, " ").trim() + ".xlsx"; }
  function baixar(b, t, cab, g) {
    baixarLinhas(b, b.getAttribute("data-tc-url"), t.getAttribute("data-tc-nome") || "Tabela", cab, g.map(function (l) { return l.map(valor); }));
  }
  function baixarLinhas(b, url, nome, cab, linhas) {
    b.disabled = true;
    // o endereço pelo nexusRota (o prefixo /nexus do servidor; idempotente: o url_for já vem com ele). Não é o nexusPedir
    // porque a resposta é o arquivo, não JSON
    var rota = typeof window.nexusRota === "function" ? window.nexusRota : function (c) { return c; };
    fetch(rota(url), {
      method: "POST", credentials: "same-origin", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({nome: nome, colunas: cab, linhas: linhas})
    })
      .then(function (r) {
        if (r.ok) return r.blob();
        return r.json().then(function (j) { throw new Error(j.texto || ""); }, function () { throw new Error(""); });
      })
      .then(function (blob) {
        var a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = arquivo(nome);
        document.body.appendChild(a);
        a.click();
        setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1500);
        avisar("Baixado: " + a.download);
      })
      .catch(function (e) { avisar(e.message || "Não consegui gerar o Excel agora: tente de novo em instantes."); })
      .then(function () { b.disabled = false; });
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-tc-copiar], [data-tc-excel]");
    if (!b) return;
    var t = document.getElementById(b.getAttribute("data-tc-copiar") || b.getAttribute("data-tc-excel"));
    if (!t) return;
    var g = corpo(t), cab = cabecalho(t);
    if (!g.length) { avisar("A tabela está vazia."); return; }
    if (b.hasAttribute("data-tc-copiar")) {
      copiar([cab].concat(g.map(function (l) { return l.map(texto); })),
        "Copiado: a tabela inteira, " + plural(g.length, "linha", "linhas") + " e o cabeçalho. Cole no Excel com Ctrl+V.");
    } else baixar(b, t, cab, g);
  });

  // a tabela que não está desenhada como <table> na tela (os Furos de coleta, que abrem no Kanban; 10/12/2026): quem chama
  // manda as linhas prontas, o cabeçalho na 1ª; o número vai como número e o texto pt-BR é lido como na tabela da tela
  globalThis.TabelaCopiavel.copiarLinhas = function (linhas) {
    if (!linhas || linhas.length < 2) { avisar("A tabela está vazia."); return; }
    copiar(linhas.map(function (l) { return l.map(function (v) { return v == null ? "" : typeof v === "number" ? String(v).replace(".", ",") : String(v); }); }),
      "Copiado: a tabela inteira, " + plural(linhas.length - 1, "linha", "linhas") + " e o cabeçalho. Cole no Excel com Ctrl+V.");
  };
  globalThis.TabelaCopiavel.baixarLinhas = function (b, url, nome, linhas) {
    if (!linhas || linhas.length < 2) { avisar("A tabela está vazia."); return; }
    baixarLinhas(b, url, nome, linhas[0], linhas.slice(1).map(function (l) { return l.map(valorDoTexto); }));
  };

})();
