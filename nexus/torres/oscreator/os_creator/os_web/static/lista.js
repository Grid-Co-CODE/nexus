/* os_creator/os_web/static/lista.js — o que a lista em páginas do OS Creator tem além do paginas-lista.js (23/12/2026).
   Cada registro é uma linha só, e o texto que não cabe termina em "…": ao passar o mouse, a célula cortada ganha o texto inteiro
   no `title`. Na hora, e não no HTML: com 2.000 OS, escrever tudo duas vezes engordava a página. */
(function () {
  "use strict";
  document.addEventListener("mouseover", function (e) {
    var td = e.target.closest && e.target.closest(".lp-t td, .lp-t th");
    if (td && !td.title && td.scrollWidth > td.clientWidth) td.title = td.textContent.replace(/\s+/g, " ").trim();
  });
})();
