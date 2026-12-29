/* As Sugestões recebidas gravam sem sair da página (29/12/2026).

   Levi: "Sempre que vou colocar algum comentário atualiza a página e perco o filtro [...] Quero poder comentar, concluir e
   mesmo assim não perder o filtro". O filtro mora só na página aberta (filtros-os.js, data-fo="local"), e o Responder e o
   Salvar do status enviavam o formulário: a página voltava inteira, sem o filtro, com tudo recolhido e no alto.

   O mesmo pedido de sempre vai por trás (o servidor não mudou: grava e devolve a página), e daqui sai só a sugestão mexida,
   trocada no lugar: o filtro, a rolagem, as outras abertas e o que está digitado nelas ficam. O aviso aparece embaixo do
   botão clicado. O que não gravou fica escrito no campo, com o mesmo código da resposta: mandar de novo não grava outra.
   A concluída fica onde está; vai para o fim da lista na próxima vez que a página abrir. Sem este script, o formulário
   segue como era. */
(function () {
  "use strict";
  var lista = document.querySelector(".sug-lista");
  if (!lista || !window.fetch || !window.DOMParser) return;
  var fila = Promise.resolve();                 // um envio por vez: o aviso do servidor é um só por sessão

  function texto(form) { return form && form.querySelector("textarea[name=resposta]"); }
  function status(form) { return form && form.querySelector("select[name=status]"); }
  function tipo(form) { return form.classList.contains("sug-status") ? ".sug-status" : ".sug-responder"; }
  function padrao(sel) {
    for (var i = 0; i < sel.options.length; i++) if (sel.options[i].defaultSelected) return sel.options[i].value;
    return sel.options.length ? sel.options[0].value : "";
  }

  function avisar(form, ok, frase, focar) {
    var li = form.closest(".sug-item"), velho = li.querySelector("[data-sug-aviso-aqui]");
    if (velho) velho.remove();
    var p = document.createElement("p"), i = document.createElement("i");
    p.className = "sug-aviso sug-aviso--" + (ok ? "ok" : "erro");
    p.setAttribute("data-sug-aviso-aqui", "");
    p.setAttribute("role", ok ? "status" : "alert");
    i.className = "ph " + (ok ? "ph-check-circle" : "ph-warning");
    i.setAttribute("aria-hidden", "true");
    p.appendChild(i);
    p.appendChild(document.createTextNode(" " + frase));
    form.insertAdjacentElement("afterend", p);
    p.scrollIntoView({ block: "nearest" });
    if (focar) { p.tabIndex = -1; p.focus({ preventScroll: true }); }        // quem usa o teclado segue daqui
  }

  // o que a pessoa digitou e ainda não foi gravado passa para a sugestão nova
  function levarRascunho(de, para, enviado, ok, mandado) {
    var a = de.querySelector(".sug-responder"), b = para.querySelector(".sug-responder");
    if (a && b) {
      var foi = ok && tipo(enviado) === ".sug-responder";
      if (!foi || texto(a).value !== mandado) texto(b).value = texto(a).value;
      if (!foi) b.querySelector("[name=novo_id]").value = a.querySelector("[name=novo_id]").value;
    }
    var c = status(de.querySelector(".sug-status")), d = status(para.querySelector(".sug-status"));
    if (c && d && !(ok && tipo(enviado) === ".sug-status") && c.value !== padrao(c)) d.value = c.value;
  }

  function trocar(li, form, doc, mandado) {
    var novo = doc.getElementById(li.id), aviso = doc.querySelector("[data-sug-aviso-status]");
    if (!novo || !aviso) return false;
    var ok = aviso.classList.contains("sug-aviso--ok");
    // a pessoa do filtro é uma chave da página ("q1"), que muda quando chega sugestão de gente nova: fica a desta página
    ["data-sug-quem", "data-sug-origem", "data-sug-area"].forEach(function (n) { novo.setAttribute(n, li.getAttribute(n)); });
    var focar = li.contains(document.activeElement) || document.activeElement === document.body;
    novo.hidden = li.hidden;
    novo.querySelector("details").open = li.querySelector("details").open;
    levarRascunho(li, novo, form, ok, mandado);
    li.replaceWith(novo);
    // o código do formulário é da sessão: os outros formulários da página acompanham quem entrou de novo
    var codigo = novo.querySelector("[name=codigo]");
    if (codigo) document.querySelectorAll("input[name=codigo]").forEach(function (c) { c.value = codigo.value; });
    var aba = ".ini-abas a[aria-current=page]", de = doc.querySelector(aba), para = document.querySelector(aba);
    if (de && para) para.innerHTML = de.innerHTML;                          // o número ao lado de Sugestões
    var id = '[data-sug-minha="' + li.id.slice(4) + '"]', minha = document.querySelector(id), nova = doc.querySelector(id);
    if (minha && nova) {
      nova.querySelector("details").open = minha.querySelector("details").open;
      minha.replaceWith(nova);
    }
    avisar(novo.querySelector(tipo(form)) || novo.querySelector(".sug-app-dono"), ok, aviso.textContent.trim(), focar);
    return true;
  }

  function enviar(form, corpo, mandado, repetido) {
    return fetch(form.getAttribute("action"), { method: "POST", body: corpo, credentials: "same-origin" }).then(function (r) {
      if (r.status === 401 || (r.redirected && /\/entrar/.test(r.url))) {
        avisar(form, false, "A sua sessão terminou: nada foi gravado. Entre de novo e mande outra vez; o que você escreveu " +
          "continua no campo.");
        // o pop-up de login da casa (reentrar.js), por cima da tela; quem entrou por ele tem o envio repetido sozinho
        var entrou = !repetido && window.nexusReentrar ? window.nexusReentrar({ tipo: "nexus" }) : null;
        if (entrou) entrou.then(function (ok) { if (ok && form.isConnected) form.requestSubmit(); });
        return;
      }
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.text().then(function (html) {
        var doc = new DOMParser().parseFromString(html, "text/html"), atual = doc.querySelector(".sug-lista [name=codigo]");
        // o código do formulário é da sessão, e a pessoa entrou de novo desde que a página abriu: manda com o de agora
        if (!repetido && doc.querySelector("[data-sug-aviso-status].sug-aviso--erro") && atual && atual.value !== corpo.get("codigo")) {
          corpo.set("codigo", atual.value);
          return enviar(form, corpo, mandado, true);
        }
        if (!trocar(form.closest(".sug-item"), form, doc, mandado)) {
          throw new Error("sem a sugestão na resposta");
        }
      });
    }).catch(function () {
      if (!form.isConnected) return;
      avisar(form, false, "Não consegui confirmar se gravou. O que você escreveu continua no campo: mande de novo, que não " +
        "grava duas vezes.");
    });
  }

  lista.addEventListener("submit", function (e) {
    var form = e.target, botao = form.querySelector("button[type=submit]");
    e.preventDefault();
    if (form.hasAttribute("data-enviando")) return;
    // o corpo sai antes de travar o botão, e o texto mandado fica guardado: o que for digitado depois não se perde
    var corpo = new URLSearchParams(new FormData(form)), campo = texto(form), mandado = campo ? campo.value : null;
    form.setAttribute("data-enviando", "");
    botao.disabled = true;
    fila = fila.then(function () { return enviar(form, corpo, mandado); }).then(function () {
      form.removeAttribute("data-enviando");
      botao.disabled = false;
    });
  });
})();
