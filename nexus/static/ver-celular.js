/* "Visualizar como celular" (22/12/2026, Levi: "quero um botão de 'visualizar como celular' para administradores"): só do
   administrador no Modo cliente. Abre a tela em que ele está dentro de um aparelho de 390 por 844, o tamanho dos celulares
   mais comuns; é a tela de verdade, e dá para navegar por ela. A moldura tem o nome que o base.html reconhece (o Nexus não
   fica dentro de moldura nenhuma outra), e lá dentro somem os botões que só o administrador tem. */
(function () {
  "use strict";
  var botoes = document.querySelectorAll("[data-ver-celular]");
  if (!botoes.length || !window.HTMLDialogElement) return;
  var janela;
  function montar() {
    janela = document.createElement("dialog");
    janela.className = "ver-celular";
    janela.setAttribute("aria-labelledby", "ver-celular-t");
    janela.innerHTML = '<div class="ver-celular-topo"><h2 id="ver-celular-t">Como o cliente vê no celular</h2>'
      + '<button type="button" class="gc-btn gc-btn--ui gc-btn--contorno" data-fecha><i class="ph ph-x" aria-hidden="true"></i>Fechar</button></div>'
      + '<div class="ver-celular-aparelho"></div>';
    document.body.appendChild(janela);
    janela.querySelector("[data-fecha]").addEventListener("click", function () { janela.close(); });
    janela.addEventListener("click", function (e) { if (e.target === janela) janela.close(); });
    janela.addEventListener("close", function () { janela.lastChild.textContent = ""; });      // a tela de dentro para de rodar
  }
  Array.prototype.forEach.call(botoes, function (b) {
    b.addEventListener("click", function () {
      if (!janela) montar();
      var tela = document.createElement("iframe");
      tela.name = "nexus-celular";
      tela.title = "A tela do cliente no celular";
      tela.src = location.href;
      janela.lastChild.appendChild(tela);
      janela.showModal();
    });
  });
})();
