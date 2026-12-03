/* Performance > ETMs em casos: o quadro de cartões (03/12/2026). Aqui só o começo; a página ganha o resto nas próximas
   tarefas. Carrega no node sem `document` (o teste chama `EtmCasos.moverPara`). */
(function (raiz) {
  "use strict";

  var AVISO_CONFIRME = "Primeiro confirme o problema: solte o cartão no Aberto.";
  var AVISO_SUGERIDO = "O Sugerido é a entrada do robô e de quem aponta: o caso confirmado não volta para lá.";
  var AVISO_RESOLVIDO = "O caso resolvido volta pelo Aberto: soltar lá reabre, com um ciclo novo.";
  var AVISO_DESCARTADO = "O caso descartado não está no quadro.";

  /* O que soltar o cartão da coluna `de` na coluna `para` faz. É a MESMA regra de `fluxo.mover_para` (Python): a página
     avisa na hora, o servidor refaz a conta ao gravar. Mudou aqui, muda lá; o teste compara as 25 combinações. */
  function moverPara(de, para) {
    if (de === para) return { acao: null, aviso: "" };
    if (de === "des" || para === "des") return { acao: null, aviso: AVISO_DESCARTADO };
    if (de === "sug") {
      if (para === "abe") return { acao: "confirmar", aviso: "" };
      return { acao: null, aviso: AVISO_CONFIRME };
    }
    if (para === "sug") return { acao: null, aviso: AVISO_SUGERIDO };
    if (de === "res") {
      if (para === "abe") return { acao: "reabrir", aviso: "" };
      return { acao: null, aviso: AVISO_RESOLVIDO };
    }
    if (para === "res") return { acao: "resolver", aviso: "" };
    return { acao: "mover", aviso: "" };
  }

  raiz.EtmCasos = { moverPara: moverPara };
})(typeof globalThis !== "undefined" ? globalThis : this);
