/* O robô da Nexus IA no canto do prontuário da usina (25/12/2026, Levi: "poderia ser um robozinho que fica ali suspenso ao
   lado inferior direito, que nem é na parte de comando contratos [...] ocuparia menos espaço [...] mais friendly").

   A janela, o balão e a conversa são os mesmos dos contratos (as classes .cia-*, em comando.css); a pergunta, a resposta e
   a Nova demanda são do comando/ia.js no modo chat. O contratos-ia.js segue com o dele: lá a janela troca de contrato e
   abre o PDF ao lado. O pedaço (`data-cia-url`) só vem na 1ª vez que a janela abre: a página não paga por ele. */
(function () {
  'use strict';
  var raiz = document.querySelector('[data-cia]');
  if (!raiz || !window.fetch) return;
  var painel = raiz.querySelector('[data-cia-painel]'), corpo = raiz.querySelector('[data-cia-corpo]');
  var chama = raiz.querySelector('[data-cia-abrir]'), ico = raiz.querySelector('[data-cia-ico]');
  var balao = raiz.querySelector('[data-cia-balao]'), BALAO = 'nexus-robo-usina', pronto = false;

  function focar() {
    var c = corpo.querySelector('[data-ia-pergunta]');
    if (c && !c.disabled) c.focus();
  }
  function carregar() {
    pronto = true;
    corpo.innerHTML = '<p class="mudo cia-lendo"><span class="ia-digita"><i></i><i></i><i></i></span> Abrindo…</p>';
    fetch(raiz.getAttribute('data-cia-url'), {credentials: 'same-origin', headers: {'Accept': 'text/html'}})
      .then(function (r) { if (!r.ok || (r.redirected && /\/entrar/.test(r.url))) throw new Error(r.status); return r.text(); })
      .then(function (h) { corpo.innerHTML = h; if (!painel.hidden) focar(); })
      .catch(function () {
        pronto = false;                       // abrir de novo tenta de novo
        corpo.innerHTML = '<p class="ia-r-erro cia-lendo" role="alert">Não abriu agora: minimize e abra de novo.</p>';
      });
  }
  function menu(aberto) {
    var m = corpo.querySelector('[data-cia-menu-lista]'), b = corpo.querySelector('[data-cia-menu]');
    if (!m || !b) return;
    m.hidden = !aberto;
    b.setAttribute('aria-expanded', aberto ? 'true' : 'false');
  }
  // o balão convida uma vez por sessão (o X dispensa; abrir a janela também)
  function dispensar() {
    if (balao) balao.hidden = true;
    try { sessionStorage.setItem(BALAO, '1'); } catch (e) { /* sem o armazenamento, o balão volta na próxima página */ }
  }
  function abrir(sim) {
    painel.hidden = !sim;
    chama.setAttribute('aria-expanded', sim ? 'true' : 'false');
    chama.setAttribute('aria-label', sim ? 'Minimizar a Nexus IA' : 'Perguntar à Nexus IA');
    if (ico) ico.className = 'ph ' + (sim ? 'ph-x' : 'ph-robot');
    raiz.classList.toggle('cia--aberta', sim);
    dispensar();
    if (!sim) { menu(false); chama.focus(); return; }
    if (pronto) focar(); else carregar();
  }
  try {
    if (balao && !sessionStorage.getItem(BALAO)) setTimeout(function () { if (painel.hidden) balao.hidden = false; }, 1200);
  } catch (e) { /* idem */ }

  chama.addEventListener('click', function () { abrir(painel.hidden); });
  raiz.addEventListener('click', function (ev) {
    if (ev.target.closest('[data-cia-abrir-balao]')) { abrir(true); return; }
    if (ev.target.closest('[data-cia-dispensar]')) { dispensar(); return; }
    if (ev.target.closest('[data-cia-fechar]')) { abrir(false); return; }
    var mb = ev.target.closest('[data-cia-menu]');
    if (mb) { menu(mb.getAttribute('aria-expanded') !== 'true'); return; }
    if (ev.target.closest('[data-cia-nova]')) {
      var lp = corpo.querySelector('[data-ia-limpar]');
      if (lp) lp.click();                     // o "Limpar" do comando/ia.js: a conversa e o histórico que vai junto
      menu(false);
      return;
    }
    if (!ev.target.closest('[data-cia-menu-lista]')) menu(false);
  });
  raiz.addEventListener('change', function (ev) {
    var p = ev.target.closest('[data-cia-pensar]');
    if (!p) return;
    // o "Pensar mais" marca o Pensamento da caixa (o comando/ia.js lê o [data-ia-modo] marcado)
    var alvo = corpo.querySelector('[data-ia-modo][value="' + (p.checked ? 'pensamento' : 'busca') + '"]');
    if (alvo) alvo.checked = true;
  });
  document.addEventListener('keydown', function (ev) {
    if (ev.key !== 'Escape' || painel.hidden || document.querySelector('dialog[open]')) return;
    if (ev.target.closest && ev.target.closest('[data-ia-demanda]')) return;       // o Esc da Nova demanda é dela
    var m = corpo.querySelector('[data-cia-menu-lista]');
    if (m && !m.hidden) { menu(false); return; }                                  // o menu fecha primeiro
    abrir(false);
  });
})();
