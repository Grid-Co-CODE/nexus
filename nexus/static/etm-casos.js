/* Performance > ETMs em casos: o quadro de cartões (03/12/2026). Aqui a regra de soltar o cartão e a limpeza do endereço;
   a gaveta, o arrastar e o Apontar entram na próxima tarefa. Carrega no node sem `document` (os testes chamam
   `EtmCasos.moverPara`, `EtmCasos.hashVelho` e `EtmCasos.limparBusca`). */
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

  /* Os endereços das abas antigas (Planner, Histórico, Estações em Aberto e Fechamentos saíram em 03/12/2026, spec 8): o
     favorito antigo abre em Casos, e o hash sai do endereço. */
  var HASH_VELHO = ["#planner", "#historico", "#abertas", "#fechamentos"];
  function hashVelho(h) {
    return HASH_VELHO.indexOf(String(h || "")) >= 0;
  }

  /* O que vale uma vez só: a volta da OS (`releia`), o histórico do app trazido (`atualizar`) e o aviso da Nova demanda
     (`ok`, `erro`). Saem do endereço para o F5 não reler o Fracttal de novo nem repetir o aviso; os filtros, a visão e o
     caso ficam. */
  var SO_UMA_VEZ = ["releia", "atualizar", "ok", "erro"];
  function limparBusca(busca) {
    var s = String(busca || "").replace(/^\?/, "");
    if (!s) return "";
    var fica = s.split("&").filter(function (par) {
      if (!par) return false;
      var chave = par.split("=")[0].replace(/\+/g, " ");
      try { chave = decodeURIComponent(chave); } catch (e) { /* chave torta: fica como veio */ }
      return SO_UMA_VEZ.indexOf(chave) < 0;
    });
    return fica.length ? "?" + fica.join("&") : "";
  }

  raiz.EtmCasos = { moverPara: moverPara, hashVelho: hashVelho, limparBusca: limparBusca };

  // na página: o endereço limpo, sem recarregar
  if (typeof document === "undefined" || typeof location === "undefined" || typeof history === "undefined") return;
  var busca = limparBusca(location.search), hash = hashVelho(location.hash) ? "" : location.hash;
  if (busca !== location.search || hash !== location.hash) {
    try { history.replaceState(null, "", location.pathname + busca + hash); } catch (e) { /* sem history */ }
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
