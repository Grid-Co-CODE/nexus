// nexus/static/pcm-retiradas.js — o "Voltar à programação" das OS retiradas na criação da semana (Tarefas e OS,
// 17/12/2026). Cada linha é um formulário que vai ao POST do Quadro (/t/pcm/quadro/reprogramar, com de=tarefas): aqui
// só se monta o item da fila, {os, dia, turno, volta: 1}. O servidor refaz a linha pelas observações da semana
// (`retiradas.linhas_de_volta`): nada do que a página manda vira texto no arquivo do robô.
// Pelo document (18/12/2026): o miolo da página é trocado sem recarregar (pcm-tarefas-vivo.js), e o formulário novo vale.
(function () {
  "use strict";
  document.addEventListener("submit", function (e) {
    var f = e.target;
    if (!f || !f.matches || !f.matches("form[data-volta]")) return;
    var dia = f.elements.dia.value, turno = f.elements.turno.value;
    if (!dia) { e.preventDefault(); f.elements.dia.focus(); return; }
    f.elements.itens.value = JSON.stringify([{os: f.getAttribute("data-os"), dia: dia, turno: turno, volta: 1}]);
  });
})();
