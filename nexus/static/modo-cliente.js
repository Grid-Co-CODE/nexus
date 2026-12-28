// O card do Modo cliente (07/11/2026, Levi: "aparecer um card na frente dando um blur de fundo pedindo para escolher o
// cliente") e o do Modo técnico (25/12/2026), só para administradores: os <dialog> vazios moram no base.html com o endereço
// da lista, o da escolha e o código do formulário; o formulário nasce aqui ao abrir, para o texto das páginas não levar
// formulário nenhum (as telas que conferem os formulários delas, como o "abrir e salvar sem mexer" do Cadastro). A lista
// vem do cadastro ao abrir.
(function () {
  var MODOS = {
    cliente: {titulo: "Modo cliente", rotulo: "Cliente", campo: "cliente_id", lista: "clientes", vazio: "Escolha o cliente",
      ver: "Ver como este cliente", falha: "Não consegui carregar os clientes. Tente de novo.",
      texto: "Veja o Nexus como o cliente escolhido vê: só as telas liberadas para Clientes, com as usinas dele."},
    tecnico: {titulo: "Modo técnico", rotulo: "Técnico", campo: "escolha", lista: "itens", vazio: "Escolha o técnico",
      ver: "Ver como este técnico", falha: "Não consegui carregar os técnicos. Tente de novo.",
      texto: "Veja o Nexus como o técnico escolhido vê, com as usinas dele. As telas abrem para os técnicos quando marcadas em Base › Acessos."}
  };
  Object.keys(MODOS).forEach(function (modo) {
    var m = MODOS[modo], id = "modo-" + modo, card = document.getElementById(id + "-card");
    if (!card || !card.showModal) return;
    var escolha, erro, lido = false;
    function montar() {
      if (escolha) return;
      // o formulário nasce pelo DOM: o texto da página não leva formulário nem campo (as telas que conferem os delas)
      var f = document.createElement("form");
      f.method = "post";
      f.action = card.getAttribute("data-acao");
      f.innerHTML = '<p class="gc-eyebrow">Administradores</p><h2 id="' + id + '-titulo">' + m.titulo + '</h2>'
        + '<p class="mudo">' + m.texto + '</p>'
        + '<label class="gc-rotulo" for="' + id + '-escolha">' + m.rotulo + '</label>'
        + '<select id="' + id + '-escolha" class="gc-campo" required><option value="">Carregando…</option></select>'
        + '<p class="gc-ajuda gc-ajuda--erro" data-erro hidden></p>'
        + '<div class="modo-cliente-botoes"><button type="button" class="gc-btn gc-btn--ui gc-btn--contorno" data-fecha>Cancelar</button>'
        + '<button type="submit" class="gc-btn gc-btn--ui gc-btn--primario"><i class="ph ph-eye" aria-hidden="true"></i> ' + m.ver + '</button></div>';
      var cod = document.createElement("input");
      cod.type = "hidden"; cod.name = "codigo"; cod.value = card.getAttribute("data-codigo");
      f.insertBefore(cod, f.firstChild);
      card.appendChild(f);
      escolha = card.querySelector("select"); escolha.name = m.campo;
      erro = card.querySelector("[data-erro]");
      card.querySelector("[data-fecha]").addEventListener("click", function () { card.close(); });
    }
    function carregar() {
      if (lido) return;
      fetch(card.getAttribute("data-lista"), {credentials: "same-origin", headers: {Accept: "application/json"}})
        .then(function (r) { return r.json(); })
        .then(function (d) {
          lido = d.ok;
          escolha.innerHTML = '<option value="">' + m.vazio + '</option>';
          (d[m.lista] || []).forEach(function (c) {
            var o = document.createElement("option");
            o.value = c.id;
            o.textContent = c.nome + " (" + c.usinas + (c.usinas === 1 ? " usina)" : " usinas)");
            escolha.appendChild(o);
          });
          erro.hidden = !d.erro; erro.textContent = d.erro || "";
        })
        .catch(function () { erro.hidden = false; erro.textContent = m.falha; });
    }
    document.querySelectorAll("[data-abre-" + id + "]").forEach(function (b) {
      b.addEventListener("click", function () {
        var conta = b.closest("details"); if (conta) conta.open = false;
        montar(); card.showModal(); carregar(); escolha.focus();
      });
    });
    card.addEventListener("click", function (ev) { if (ev.target === card) card.close(); });
  });
})();
