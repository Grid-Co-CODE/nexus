/* A Nexus IA dos contratos na página Comando › Contratos (30/11/2026).

   Levi: "a gente pode fazer estilo os bancos, né? Eles botam no canto inferior direito um chatzinho. Aí a gente pode
   colocar a figura de um robô e vai ter como se esse robô estivesse mandando mensagem. Pergunte sobre o contrato. [...]
   clica, vai abrir uma caixa de texto [...] Uma barra lateral. E já pode ter perguntas prontas".

   O botão do canto abre a barra lateral; a barra pede o pedaço da caixa (`/t/comando/contratos/ia?cliente=`) com o
   contrato aberto na página (o `#/c/<cliente>` do contratos.js) ou, fora de um contrato, "Todos os contratos". A
   pergunta, as respostas, as ações e a Nova demanda são do comando/ia.js (o mesmo do prontuário). Trocar o contrato na
   barra recomeça a conversa (é outro documento). A conversa fica guardada ao fechar a barra. */
(function () {
  'use strict';
  var raiz = document.querySelector('[data-cia]');
  if (!raiz) return;
  var painel = raiz.querySelector('[data-cia-painel]'), corpo = raiz.querySelector('[data-cia-corpo]');
  var chama = raiz.querySelector('[data-cia-abrir]'), url = raiz.getAttribute('data-cia-url');
  var atual = null, pedido = 0;

  function doContratoAberto() {
    var m = (location.hash || '').match(/^#\/c\/([^/?]+)/);
    try { return m ? decodeURIComponent(m[1]) : 'todos'; } catch (e) { return 'todos'; }
  }
  function carregar(cliente) {
    var meu = ++pedido;
    atual = cliente;
    corpo.innerHTML = '<p class="mudo cia-lendo"><i class="ph ph-circle-notch" aria-hidden="true"></i> Lendo o contrato…</p>';
    fetch(url + '?cliente=' + encodeURIComponent(cliente), {credentials: 'same-origin', headers: {'Accept': 'text/html'}})
      .then(function (r) { return r.text().then(function (t) { return {ok: r.ok, status: r.status, t: t}; }); })
      .then(function (x) {
        if (meu !== pedido) return;
        if (!x.ok && x.status === 403) {
          corpo.innerHTML = '<p class="ia-r-erro">A Nexus IA dos contratos é do administrador e do Supervisor de Contrato.</p>';
          return;
        }
        corpo.innerHTML = x.t;
        var c = corpo.querySelector('[data-ia-pergunta]');
        if (c && !c.disabled) c.focus();
      })
      .catch(function () {
        if (meu === pedido) corpo.innerHTML = '<p class="ia-r-erro">Sem conexão: feche e abra de novo.</p>';
      });
  }
  function abrir(sim) {
    painel.hidden = !sim;
    chama.setAttribute('aria-expanded', sim ? 'true' : 'false');
    raiz.classList.toggle('cia--aberta', sim);
    if (!sim) { chama.focus(); return; }
    var c = doContratoAberto();
    // a conversa aberta fica; a barra vazia segue o contrato que a página mostra agora
    if (atual === null || (atual !== c && !corpo.querySelector('[data-ia-turno]'))) carregar(c);
    else {
      var campo = corpo.querySelector('[data-ia-pergunta]');
      if (campo && !campo.disabled) campo.focus();
    }
  }
  // o robô "digitando" e depois a mensagem (o balão chega aos 0,6 s; a frase troca os pontinhos aos 2,2 s)
  setTimeout(function () { raiz.classList.add('cia--falou'); }, 2200);
  chama.addEventListener('click', function () { abrir(painel.hidden); });
  raiz.addEventListener('click', function (ev) {
    if (ev.target.closest('[data-cia-fechar]')) abrir(false);
  });
  raiz.addEventListener('change', function (ev) {
    var s = ev.target.closest('[data-cia-cliente]');
    if (s) carregar(s.value);
  });
  document.addEventListener('keydown', function (ev) {
    if (ev.key !== 'Escape' || painel.hidden || document.querySelector('dialog[open]')) return;
    if (ev.target.closest && ev.target.closest('[data-ia-demanda]')) return;     // o Esc da Nova demanda é dela
    abrir(false);
  });
})();
