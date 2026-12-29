/* static/tecnico.js — as telas do técnico (25/12/2026): o filtro da lista na própria página, a linha que abre a usina, o
   Justificar, a resposta da demanda e o assistente de Meus pontos. */
(function () {
  'use strict';
  function sem(s) { return String(s || '').normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase(); }

  // a busca e as listas do filtro (filtros-os.js, data-fo="local") escondem a linha da lista ou o cartão da semana com
  // `hidden`: a página não vai ao servidor. No quadro, os números do dia seguem o que ficou à vista
  var form = document.querySelector('[data-vt-filtro],[data-vt-quadro]'), tab = document.querySelector('[data-vt-lista]');
  var quadro = document.querySelector('.vt-kanban');
  function contarDias() {
    var dias = Array.prototype.map.call(quadro.querySelectorAll('.q-col'), function (col) {
      var ks = col.querySelectorAll('.q-cartao:not([hidden])'), h = 0;
      Array.prototype.forEach.call(ks, function (k) { h += parseFloat(k.getAttribute('data-h')) || 0; });
      return { col: col, n: ks.length, h: h };
    });
    var maior = Math.max.apply(null, dias.map(function (d) { return d.n; }).concat(1));
    dias.forEach(function (d) {
      d.col.querySelector('.q-col-n b').textContent = d.n;
      d.col.querySelector('.q-col-un').textContent = d.n === 1 ? 'tarefa' : 'tarefas';
      d.col.querySelector('.q-col-h').textContent = (Math.round(d.h * 10) / 10).toLocaleString('pt-BR') + ' h programadas';
      d.col.querySelector('.q-carga i').style.width = 100 * d.n / maior + '%';
      d.col.querySelector('[data-vt-dia-vazio]').hidden = d.n > 0;
    });
  }
  var filtrar = function () {};
  if (form && (tab || quadro)) {
    var vazio = document.querySelector('[data-vt-vazio]');
    filtrar = function () {
      var itens = tab ? tab.tBodies[0].rows : quadro.querySelectorAll('.q-cartao');
      var busca = form.querySelector('input[name="q"]'), q = sem(busca && busca.value).split(/\s+/).filter(Boolean), n = 0;
      var listas = Array.prototype.map.call(form.querySelectorAll('select'), function (s) {
        return [s.name, Array.prototype.filter.call(s.options, function (o) { return o.selected; }).map(function (o) { return o.value; })];
      });
      Array.prototype.forEach.call(itens, function (tr) {
        var texto = sem(tr.getAttribute('data-busca'));
        var fica = q.every(function (p) { return texto.indexOf(p) >= 0; }) && listas.every(function (l) {
          return !l[1].length || l[1].indexOf(tr.getAttribute('data-' + l[0])) >= 0;
        });
        tr.hidden = !fica;
        if (fica) n += 1;
      });
      if (!tab) return contarDias();
      if (vazio && itens.length) vazio.hidden = n > 0;
      if (window.PaginasLista) window.PaginasLista.refazer(tab);
    };
    form.addEventListener('input', filtrar);
    form.addEventListener('change', filtrar);
    if (quadro) filtrar();              // o clique na pessoa, no Início, chega com o técnico já escolhido
  }
  // na tela estreita o quadro rola de lado: abre no dia de hoje
  var hoje = quadro && quadro.querySelector('.q-col--hoje');
  if (hoje) quadro.querySelector('.q-rolo').scrollLeft = hoje.offsetLeft - hoje.parentNode.offsetLeft;

  // a linha inteira leva à usina; o link do nome segue sendo o do teclado e o da outra aba
  document.addEventListener('click', function (ev) {
    var tr = ev.target.closest && ev.target.closest('tr[data-vt-ir]');
    if (tr && !ev.target.closest('a, button') && !String(window.getSelection())) window.location.href = tr.getAttribute('data-vt-ir');
  });

  // o Justificar abre por cima da tela; o clique fora, o × e o Esc fecham. Salvo, só a lista ou o quadro é trocado: o filtro
  // e a rolagem ficam. Sem conseguir a janela, vale a página do link
  var jan = null;
  function janela(a) {
    if (!jan) {
      jan = document.createElement('dialog');
      jan.className = 'vt-jan';
      jan.setAttribute('aria-labelledby', 'vt-just-t');
      document.body.appendChild(jan);
      jan.addEventListener('click', function (ev) { if (ev.target === jan) jan.close(); });
      jan.addEventListener('submit', salvar);
    }
    fetch(a.href + (a.search ? '&' : '?') + 'parcial=1', { credentials: 'same-origin' }).then(function (r) {
      if (r.redirected || (!r.ok && r.status !== 404)) throw new Error('sem a janela');
      return r.text();
    }).then(function (html) {
      jan.innerHTML = html;
      if (!jan.open) jan.showModal();
    }).catch(function () { window.location.href = a.href; });
  }
  function salvar(ev) {
    var f = ev.target, b = ev.submitter, dados = new FormData(f), marcadas = dados.getAll('tarefa').length;
    ev.preventDefault();
    if (f.dataset.enviando) return;
    var caixa = f.querySelector('input[type="checkbox"]');
    if (!marcadas && caixa) {
      caixa.setCustomValidity('Escolha a tarefa.');
      caixa.reportValidity();
      f.addEventListener('change', function () { caixa.setCustomValidity(''); }, { once: true });
      return;
    }
    if (b && b.name) dados.append(b.name, b.value);
    f.dataset.enviando = '1';
    if (b) b.textContent = 'Salvando…';
    fetch(f.action, { method: 'POST', credentials: 'same-origin', body: new URLSearchParams(dados) }).then(function (r) {
      if (!r.ok) throw new Error('não gravou');
      return r.text();
    }).then(function (html) {
      var nova = new DOMParser().parseFromString(html, 'text/html'), aviso = nova.querySelector('[data-vt-aviso]');
      var de = nova.querySelector(quadro ? '.vt-kanban' : '[data-vt-lista] tbody'), para = quadro || (tab && tab.tBodies[0]);
      if (!aviso || !de || !para) throw new Error('outra página');
      var rolo = quadro && quadro.querySelector('.q-rolo').scrollLeft;
      para.innerHTML = de.innerHTML;
      if (quadro) quadro.querySelector('.q-rolo').scrollLeft = rolo;
      filtrar(true);
      jan.close();
      Array.prototype.forEach.call(document.querySelectorAll('[data-vt-aviso]'), function (x) { x.remove(); });
      aviso.classList.add('vt-aviso--solto');
      document.querySelector('.vt').appendChild(aviso);
      setTimeout(function () { aviso.remove(); }, 6000);
    }).catch(function () { window.location.reload(); });
  }
  document.addEventListener('click', function (ev) {
    var a = ev.target.closest && ev.target.closest('a[data-vt-just]');
    if (!a || !window.HTMLDialogElement || ev.ctrlKey || ev.metaKey || ev.shiftKey) return;
    ev.preventDefault();
    janela(a);
  });

  // responder e pedir informação pedem o texto; colocar em análise, não. O 2º clique não envia de novo
  var resp = document.querySelector('[data-vt-resp]');
  if (resp) resp.addEventListener('submit', function (ev) {
    var campo = resp.querySelector('textarea'), acao = ev.submitter && ev.submitter.value;
    if (acao !== 'em_analise' && !campo.value.trim()) {
      ev.preventDefault();
      campo.setCustomValidity('Escreva o texto antes de enviar.');
      campo.reportValidity();
      campo.addEventListener('input', function () { campo.setCustomValidity(''); }, { once: true });
      return;
    }
    if (resp.dataset.enviando) { ev.preventDefault(); return; }
    resp.dataset.enviando = '1';
  });

  // o assistente: a conversa vive só na página; o que vai ao servidor é a pergunta e as últimas trocas
  var ia = document.getElementById('vt-ia'), bt = document.querySelector('.vt-ia-bt');
  if (!ia || !bt) return;
  var rolo = ia.querySelector('.vt-ia-rolo'), f = ia.querySelector('.vt-ia-f'), campo = f.querySelector('input');
  var enviar = f.querySelector('button'), sug = ia.querySelector('.vt-ia-sug'), conversa = [], ocupado = false;
  function abrir(sim) {
    ia.hidden = !sim;
    bt.setAttribute('aria-expanded', sim ? 'true' : 'false');
    bt.setAttribute('aria-label', sim ? 'Fechar o assistente' : 'Dúvida sobre os pontos');
    bt.querySelector('i').className = 'ph ' + (sim ? 'ph-x' : 'ph-robot');
    (sim ? campo : bt).focus();
  }
  function fala(classe, texto) {
    var p = document.createElement('p');
    p.className = classe;
    p.textContent = texto;
    rolo.appendChild(p);
    rolo.scrollTop = rolo.scrollHeight;
    return p;
  }
  function pedir(url, corpo) {
    return fetch(url, { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' }, body: JSON.stringify(corpo) })
      .then(function (r) {
        if (r.redirected) throw new Error('A sua sessão acabou. Recarregue a página e entre de novo.');
        return r.json().catch(function () { throw new Error('O servidor não respondeu agora. Tente de novo em instantes.'); });
      })
      .then(function (j) { if (!j.ok) throw new Error(j.erro || 'Não foi possível agora.'); return j; });
  }
  // a dúvida que ficou sem resposta vai às Sugestões, em nome da própria pessoa
  function oferecer(pergunta, resposta) {
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'vt-ia-manda';
    b.textContent = 'Enviar às Sugestões';
    b.addEventListener('click', function () {
      b.disabled = true;
      b.textContent = 'Enviando…';
      pedir(ia.dataset.sugerir, { pergunta: pergunta, resposta: resposta })
        .then(function () { b.textContent = 'Enviada às Sugestões'; })
        .catch(function (e) { b.disabled = false; b.textContent = e.message + ' Tentar de novo'; });
    });
    rolo.appendChild(b);
    rolo.scrollTop = rolo.scrollHeight;
  }
  function perguntar(q) {
    q = String(q || '').trim();
    if (!q || ocupado) return;
    ocupado = enviar.disabled = true;
    if (sug) { sug.remove(); sug = null; }
    campo.value = '';
    fala('vt-ia-p', q);
    var espera = fala('vt-ia-r', 'Consultando o seu extrato…');
    pedir(ia.dataset.perguntar, { pergunta: q, mes: ia.dataset.mes, historico: conversa.slice(-3) }).then(function (j) {
      espera.textContent = j.texto;
      conversa.push({ pergunta: q, resposta: j.texto });
      oferecer(q, j.texto);
    }).catch(function (e) {
      espera.textContent = e.message;
      oferecer(q, '');
    }).then(function () { ocupado = enviar.disabled = false; campo.focus(); });
  }
  bt.addEventListener('click', function () { abrir(ia.hidden); });
  ia.querySelector('[data-ia-fechar]').addEventListener('click', function () { abrir(false); });
  document.addEventListener('keydown', function (ev) { if (ev.key === 'Escape' && !ia.hidden) abrir(false); });
  f.addEventListener('submit', function (ev) { ev.preventDefault(); perguntar(campo.value); });
  if (sug) sug.addEventListener('click', function (ev) { if (ev.target.tagName === 'BUTTON') perguntar(ev.target.textContent); });
})();
