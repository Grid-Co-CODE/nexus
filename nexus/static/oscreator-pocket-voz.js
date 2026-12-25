/* A voz do OS Creator Pocket (23/12/2026): o reconhecimento de fala do próprio navegador, o Chrome do Android e o Safari do
   iPhone (Levi: "vai ser usado mais no Chrome e Safari mesmo", "sem transcrição paga nem nada"). Só transforma fala em
   texto na caixa: quem envia é a pessoa. O que cada navegador faz de diferente, e por que o código é assim:
   - o Chrome do Android ignora o `continuous` e para sozinho a cada pausa: a escuta liga de novo até a pessoa parar, ou até
     duas pausas seguidas sem fala;
   - no Android um resultado repete o começo do anterior ("inversor", "inversor 2.1"): somar todos escrevia a frase duas
     vezes. O que continua o anterior o substitui; o que não continua se soma (o Safari parte a frase em pedaços);
   - no Safari a escuta às vezes liga e nunca devolve texto, sem dizer erro nenhum: depois de 8 s sem texto, a tela diz e
     manda usar o microfone do teclado.
   Sem DOM: `PocketVoz.criar({Rec, aoTexto, aoEstado, aoSom})`, com o reconhecedor de fora (o de mentira, nos testes). */
(function (raiz) {
  "use strict";
  var ESPERA_MS = 8000, MAXIMO_MS = 120000, SILENCIOS = 2, FIM_MS = 1500;
  var AVISOS = {
    "not-allowed": "O navegador não liberou o microfone. Libere nas permissões do site ou use o microfone do teclado.",
    "audio-capture": "Nenhum microfone disponível. Escreva o pedido.",
    "network": "O serviço de voz não respondeu. Use o microfone do teclado.",
    "sem-texto": "Não ouvi nada. Tente de novo ou use o microfone do teclado.",
    "outro": "A voz não funcionou agora. Use o microfone do teclado."
  };
  AVISOS["service-not-allowed"] = AVISOS["not-allowed"];

  function limpo(t) { return String(t == null ? "" : t).replace(/\s+/g, " ").trim(); }
  function juntar(a, b) { a = limpo(a); b = limpo(b); return a && b ? a + " " + b : a || b; }
  function igual(t) { return limpo(t).toLowerCase(); }
  function continua(novo, velho) { return igual(novo).indexOf(igual(velho)) === 0; }

  function textoDosResultados(rs) {
    var fim = "";
    for (var i = 0; i < (rs || []).length; i++) {
      var t = limpo(rs[i] && rs[i][0] && rs[i][0].transcript);
      if (!t || continua(fim, t)) continue;
      fim = continua(t, fim) ? t : juntar(fim, t);
    }
    return fim;
  }

  function criar(op) {
    var rec = null, ligado = false, base = "", sessao = "", silencios = 0, inicio = 0, vigia = null, falou = false;
    var depois = op.depois || function (f, ms) { return setTimeout(f, ms); }, solta = op.solta || function (t) { clearTimeout(t); };
    var agora = op.agora || function () { return Date.now(); };

    function esperar(ms, f) { solta(vigia); vigia = depois(f, ms); }
    function encerrar(estado, motivo) {
      var r = rec;
      ligado = false; rec = null; solta(vigia);
      if (r) { try { r.abort(); } catch (e) { /* já parou */ } }
      base = juntar(base, sessao); sessao = "";
      op.aoEstado(estado, estado === "erro" ? AVISOS[motivo] || AVISOS.outro : "");
    }
    function escutar() {
      var r = rec = new op.Rec();
      r.lang = "pt-BR"; r.interimResults = true; r.continuous = false; r.maxAlternatives = 1;
      r.onresult = function (e) {
        if (r !== rec) return;
        sessao = textoDosResultados(e.results);
        if (!sessao) return;
        falou = true; silencios = 0;
        if (ligado) esperar(ESPERA_MS, semTexto);
        op.aoTexto(juntar(base, sessao));
      };
      r.onspeechstart = function () { if (r === rec && op.aoSom) op.aoSom(); };
      r.onerror = function (e) {
        if (r !== rec || e.error === "no-speech" || e.error === "aborted") return;     // a pausa: o onend decide
        encerrar("erro", e.error);
      };
      r.onend = function () {
        if (r !== rec) return;
        if (!sessao) silencios++;
        base = juntar(base, sessao); sessao = "";
        if (!ligado) return encerrar("parado");
        if (silencios >= SILENCIOS || agora() - inicio > MAXIMO_MS) return encerrar(falou ? "parado" : "erro", "sem-texto");
        escutar();
      };
      esperar(ESPERA_MS, semTexto);
      try { r.start(); } catch (e) { encerrar("erro", "outro"); }
    }
    function semTexto() { encerrar(falou ? "parado" : "erro", "sem-texto"); }

    return {
      /* `texto`: o que já está na caixa; a fala entra depois dele. Só dentro do toque da pessoa: o Safari exige. */
      ligar: function (texto) {
        if (ligado) return;
        ligado = true; base = limpo(texto); sessao = ""; silencios = 0; falou = false; inicio = agora();
        op.aoEstado("ouvindo", "");
        escutar();
      },
      /* a pessoa parou: o navegador ainda manda o texto final da última frase, e a tela espera por ele um instante */
      parar: function () {
        if (!ligado) return;
        ligado = false;
        esperar(FIM_MS, function () { encerrar("parado"); });
        try { rec.stop(); } catch (e) { encerrar("parado"); }
      },
      /* já, sem esperar o texto final: a caixa vai sair da tela, e o microfone não fica ligado por trás */
      cortar: function () { if (rec) encerrar("parado"); },
      ouvindo: function () { return ligado; },
      ativa: function () { return !!rec; }                        // também enquanto espera o texto final
    };
  }

  /* O reconhecedor do navegador, ou null. O app instalado na tela inicial do iPhone tem a função e ela não funciona. */
  function doNavegador(w) {
    if (w.navigator && w.navigator.standalone) return null;
    return w.SpeechRecognition || w.webkitSpeechRecognition || null;
  }

  raiz.PocketVoz = {criar: criar, doNavegador: doNavegador, textoDosResultados: textoDosResultados, AVISOS: AVISOS};
  if (typeof module !== "undefined" && module.exports) module.exports = raiz.PocketVoz;
})(typeof window !== "undefined" ? window : {});
