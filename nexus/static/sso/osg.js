/* A OS da zeladoria no celular do terceiro (06/12/2026; nexus/sso/osg_rotas.py; reunião "Zeladoria - Nexus" de 25/11).
   APR no dia, antes de tudo; EPI no 1º dia; RDO ao fechar o dia (até 7 dias para trás); o dia sem atividade justificado.
   Nada some calado: cada formulário fica guardado neste celular (localStorage, por OS e por dia) até o servidor dizer
   "ok", e o erro aparece na tela com o motivo. As listas da APR e do EPI são as do site do SSO (shared/apr-opcoes.js e
   shared/epi-opcoes.js do pacote de 12/11/2026), sem dado de ninguém. */
(function () {
  "use strict";
  var raiz = document.getElementById("osg");
  var NUMERO = raiz.dataset.numero, SELO = raiz.dataset.selo;
  var BASE = window.nexusRota("/t/sso/os/" + NUMERO + "/" + SELO);
  var CH = "osg:" + NUMERO + ":";
  // a conta da empresa (07/12/2026): um passe para todas as OS da empresa, guardado fora da chave da OS; a lista das OS
  // (/t/sso/terceiro) e a página do link de senha usam a mesma chave
  var CONTA = "osg-conta:";
  var MOTIVOS = window.OSG_MOTIVOS || {};
  var GUARDADO = "O que foi digitado fica guardado neste celular.";
  var RDO_FOTOS = [5, 10];        // o RDO pede de 5 a 10 fotos, como o Diário de Obra do SSO (osg_rotas.RDO_FOTOS)

  var APR_ATIVIDADES = ["Sistemas Elétricos Energizados", "Sistemas Elétricos Desenergizados",
    "Roçagem e limpeza de vegetação", "Limpeza / Lavagem de Módulos", "Poda Química / Aplicação de Herbicida",
    "Limpeza de canaletas", "Trabalho em altura superior a 2m",
    "Isolamento com correntes plásticas ou corda zebrada e sinalização com cones", "Inspeção visual",
    "Manuseio de Produtos Químicos", "Montagem e Desmontagem de Andaime",
    "Utilização de PEMT - Plataforma Elevatória Móvel de Trabalho"];
  var APR_INSTALACOES = ["Seccionamento", "Impedimento de reenergização (LOTO)", "Constatação da ausência de tensão",
    "Instalação da sinalização de impedimento de reenergização (LOTO)"];
  var APR_EPIS = ["Capacete com jugular", "Balaclava / Capuz", "Óculos de segurança (escuro e/ou incolor)",
    "Uniforme com ATPV em tecido FR (padrão NR 10)", "Luva de proteção multitato e/ou vaqueta (riscos mecânicos)",
    "Luva isolante em conjunto com luva de cobertura (riscos elétricos)", "Luva em nitrílica (riscos químicos)",
    "Bota de segurança em vaqueta ou nobuck", "Bota de segurança em PVC", "Perneiras contra picada de animais peçonhentos",
    "Kit Protetor Facial Contra Arco Elétrico (padrão NR 10)",
    'Cinturão de segurança Tipo paraquedista com talabarte em "Y"', "Vara de manobra isolante",
    "Detector de Tensão (teste de ausência de tensão)", "Cone de sinalização e corrente plástica zebrada",
    "Banqueta isolante até 40Kv", "Tapete isolante até 40Kv", "Escada/cavalete em fibra de vidro",
    "Cadeado / dispositivo de bloqueio / cartão para o LOTO", "Aterramento temporário",
    "Instalação auxiliar de iluminação", "Rádios para comunicação"];
  var APR_RISCOS = ["Atividades em proximidade com sistemas elétricos", "Intervenção em sistemas elétricos",
    "Superfície quente", "Máquinas e Equipamentos - Componentes energizados",
    "Máquinas e Equipamentos - Produtos químicos em geral", "Produtos químicos em geral",
    "Equipamentos - Diferença de nível acima de 2 metros", "Atividades a céu aberto",
    "Piso ou estrutura escorregadia (água, produtos químicos)"];
  var RISCO_OPCOES = [["conforme", "Conforme"], ["nao_conforme", "Não conforme"], ["nao_se_aplica", "Não se aplica"]];
  var EPI_ITENS = {
    poda_quimica: ["Capacete de segurança com jugular", "Óculos de segurança", "Protetor facial", "Respirador",
      "Luva química (Nitrílica)", "Calça e Camisa manga longa", "Vestimenta de proteção química",
      "Perneira de segurança", "Calçado de segurança", "Protetor auricular", "Protetor solar"],
    rocagem: ["Capacete", "Luva vaqueta", "Bota", "Perneira", "Protetor auricular", "Óculos", "Avental",
      "Balaclava/Capuz", "Protetor facial acrílico ou tela", "Calça e camisa manga longa"],
    limpeza_modulos: ["Capacete", "Luva vaqueta", "Bota", "Perneira", "Protetor auricular", "Óculos", "Avental",
      "Balaclava/Capuz", "Protetor facial acrílico ou tela", "Calça e camisa manga longa"]
  };

  var estado = {dia: null};

  // ── utilidades ────────────────────────────────────────────────────────────────────────────────────────────────────
  function $(id) { return document.getElementById(id); }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c];
    });
  }
  function ler(k) { try { return JSON.parse(localStorage.getItem(CH + k) || "null"); } catch (e) { return null; } }
  function gravar(k, v) { try { localStorage.setItem(CH + k, JSON.stringify(v)); return true; } catch (e) { return false; } }
  function apagar(k) { try { localStorage.removeItem(CH + k); } catch (e) {} }
  function lerConta(k) { try { return JSON.parse(localStorage.getItem(CONTA + k) || "null"); } catch (e) { return null; } }
  function gravarConta(k, v) { try { localStorage.setItem(CONTA + k, JSON.stringify(v)); } catch (e) {} }
  function apagarConta(k) { try { localStorage.removeItem(CONTA + k); } catch (e) {} }
  function hojeAparelho() {
    var d = new Date();
    return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
  }
  function ddmm(iso) { return iso.slice(8, 10) + "/" + iso.slice(5, 7); }
  function uuid() {
    if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
    return "10000000-1000-4000-8000-100000000000".replace(/[018]/g, function (c) {
      return (c ^ (crypto.getRandomValues(new Uint8Array(1))[0] & (15 >> (c / 4)))).toString(16);
    });
  }
  function aviso(msg, tipo) {
    var a = $("osg-aviso");
    if (!msg) { a.hidden = true; return; }
    a.className = "osg-aviso" + (tipo ? " " + tipo : "");
    a.textContent = msg;
    a.hidden = false;
    a.scrollIntoView({block: "nearest"});
  }
  // o visual do App de Campo (08/12/2026): na entrada some o topo; no formulário, a seta do topo volta ao dia e o título
  // é o do formulário; no dia, a seta leva a Meus serviços e o título é o da OS
  function mostrar(qual) {
    ["osg-entrar", "osg-dia", "osg-form"].forEach(function (id) { $(id).hidden = id !== qual; });
    document.body.classList.toggle("osg-entrando", qual === "osg-entrar");
    var volta = qual === "osg-form" ? "Voltar ao dia" : "Meus serviços";
    $("osg-voltar").setAttribute("aria-label", volta);
    $("osg-voltar").title = volta;
    if (qual !== "osg-form") $("osg-tit").textContent = raiz.dataset.rotulo;
    window.scrollTo(0, 0);
  }

  // `prazoMs`: desiste depois desse tempo (o sinal fraco da usina segura o pedido por um minuto; a releitura antes de
  // abrir um formulário não pode prender o toque)
  async function pedir(caminho, corpo, prazoMs) {
    var cab = {"X-OSG-Passe": lerConta("passe") || ""};
    var op = {method: corpo ? "POST" : "GET", headers: cab, credentials: "same-origin"};
    if (corpo) { cab["Content-Type"] = "application/json"; op.body = JSON.stringify(corpo); }
    if (prazoMs && window.AbortController) {
      var ctl = new AbortController();
      op.signal = ctl.signal;
      setTimeout(function () { ctl.abort(); }, prazoMs);
    }
    var r;
    try { r = await fetch(BASE + "/" + caminho, op); }
    catch (e) { return {ok: false, status: 0, json: {erro: "Sem internet agora. " + GUARDADO + " Envie de novo quando tiver sinal."}}; }
    var j = null;
    try { j = await r.json(); } catch (e) { j = {erro: "O Nexus respondeu de um jeito inesperado (" + r.status + "). " + GUARDADO}; }
    if (r.status === 401) { apagarConta("passe"); }
    return {ok: r.ok, status: r.status, json: j || {}};
  }

  async function enviarArquivo(bucket, caminho, blob, nome) {
    var fd = new FormData();
    fd.append("bucket", bucket);
    fd.append("caminho", caminho);
    fd.append("arquivo", blob, nome || "arquivo");
    var r = await fetch(window.nexusRota("/t/sso/api/arquivo"), {method: "POST", body: fd, credentials: "same-origin"});
    var j = {};
    try { j = await r.json(); } catch (e) {}
    if (!r.ok) throw new Error(j.error || j.message || ("o envio do arquivo falhou (" + r.status + ")"));
    return {name: nome || "arquivo", url: j.url, path: caminho};
  }

  function slug(n) {
    return String(n || "arquivo").normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^A-Za-z0-9.]+/g, "-")
      .replace(/^-+|-+$/g, "").slice(-60) || "arquivo";
  }

  // ── entrar ────────────────────────────────────────────────────────────────────────────────────────────────────────
  function telaEntrar() {
    $("osg-sub").textContent = "";
    mostrar("osg-entrar");
    $("osg-usuario").focus();
  }
  $("osg-entrar-form").addEventListener("submit", async function (e) {
    e.preventDefault();
    var bt = e.target.querySelector("button");
    bt.disabled = true;
    aviso("");
    var r = await pedir("entrar", {usuario: $("osg-usuario").value, senha: $("osg-senha").value});
    bt.disabled = false;
    if (r.ok) {
      gravarConta("passe", r.json.passe);
      gravarConta("empresa", r.json.empresa || "");
      $("osg-senha").value = "";
      carregarDia();
      return;
    }
    aviso(r.json.erro || "Não deu para entrar agora.");
  });

  // ── o dia ─────────────────────────────────────────────────────────────────────────────────────────────────────────
  var ESTADO_TEXTO = {verde: "APR e RDO ok", amarelo: "Falta completar", azul: "Justificado", vermelho: "Nada enviado",
                      cinza: "Fim de semana ou feriado", antes: "Antes do link da OS"};

  function textoDoDia(d) {
    if (d.estado === "azul") return "Justificado: " + (d.motivo_rotulo || "");
    if (d.estado === "amarelo") return d.apr ? "APR ok · falta o RDO" : "RDO sem APR";
    if (d.estado === "cinza" && d.hoje) return "Hoje não é dia útil";
    return ESTADO_TEXTO[d.estado] || "";
  }

  // true quando leu o dia do servidor; guarda quando leu e o dia do aparelho naquela hora (ver `velha`)
  async function carregarDia(prazoMs) {
    if (!lerConta("passe")) { telaEntrar(); return false; }
    var r = await pedir("dia", null, prazoMs);
    if (!r.ok) {
      // 403: a OS é de outra empresa; o passe segue valendo para as OS da empresa dele
      if (r.status === 401 || r.status === 403) { aviso(r.json.erro); telaEntrar(); return false; }
      aviso(r.json.erro || "Não deu para abrir a OS agora.");
      if (estado.dia) desenharDia(estado.dia);
      return false;
    }
    estado.dia = r.json;
    estado.lido = Date.now();
    estado.diaAparelho = hojeAparelho();
    desenharDia(r.json);
    return true;
  }

  // A página aberta que ficou parada (a revisão final de 06/12/2026): a aba que virou a meia-noite mandava a APR com a
  // data de ontem, e o dia que o colega já fechou noutro celular continuava pedindo. O dia do aparelho se compara com o
  // dele mesmo na leitura, nunca com o do servidor (o celular noutro fuso pediria a releitura a cada toque).
  var VELHA_MS = 10 * 60 * 1000;
  function velha() {
    return Date.now() - (estado.lido || 0) > VELHA_MS || estado.diaAparelho !== hojeAparelho();
  }
  document.addEventListener("visibilitychange", function () {
    // só na tela do dia: no meio de um formulário, a releitura trocaria a tela
    if (document.visibilityState === "visible" && estado.dia && !$("osg-dia").hidden && velha()) carregarDia(8000);
  });

  // O rascunho que o servidor ainda aceita (a revisão final de 06/12/2026: a APR aberta às 23:50 sem sinal ficava
  // guardada sem botão para continuar depois de recarregar a página, e o rascunho de dia já feito ou fora da janela
  // deixava a faixa "formulário guardado" para sempre). As mesmas regras de nexus/sso/osg.py (apr_recusa, rdo_recusa,
  // justificativa_recusa, JANELA_DIAS = 7, TETO_APR = 36 h). Pura, sem localStorage nem DOM: o teste roda no node.
  function rascunhoVivo(tipo, data, r, dia, hojeAp, agora) {
    if (!dia || !dia.os || !dia.os.aberta) return false;
    var hoje = dia.hoje, item = null;
    (dia.dias || []).forEach(function (d) { if (d.data === data) item = d; });
    var atras = Math.round((Date.parse(hoje) - Date.parse(data)) / 86400000);
    // a página ficou no dia de ontem (sem sinal depois da meia-noite): não dá para julgar o rascunho de hoje, ele fica
    if (atras < 0) return true;
    if (tipo === "epi") return data === hojeAp;
    if (tipo === "ck") {                                                  // o checklist: "ck:inicial" e "ck:final"
      var ck = dia.os.checklist;
      if (!ck) return false;
      return data === "inicial" ? !!ck.precisa_inicial : !ck.final_em;
    }
    if (tipo === "rdo") return (dia.rdo_abertos || []).indexOf(data) >= 0;
    if (tipo === "just") {
      if (data === hoje) return !dia.apr_hoje && !dia.justificado_hoje;
      return atras <= 7 && !!item && !item.apr && !item.motivo && !!item.util && item.estado !== "antes";
    }
    if (tipo === "apr") {
      if (data === hoje) return true;                                     // hoje outra APR vale (a troca de equipe)
      if ((dia.liberadas || []).indexOf(data) >= 0) return true;          // o dia liberado pela Grid: sem o teto de horas
      var aberta = Date.parse((r && r.aberta_em) || "");
      return !!item && !item.apr && agora - aberta <= 36 * 3600000;
    }
    return false;
  }

  function rascunhos() {
    var out = [];
    for (var i = 0; i < localStorage.length; i++) {
      var k = localStorage.key(i);
      if (k && k.indexOf(CH + "rascunho:") === 0) out.push(k.slice((CH + "rascunho:").length));
    }
    return out;
  }

  function desenharDia(j) {
    var o = j.os, hoje = j.hoje;
    $("osg-sub").textContent = [o.usina, o.servico, o.empresa].filter(Boolean).join(" · ");
    var h = [], servico = o.tipo === "servico";
    if (servico && o.inicio) $("osg-sub").textContent += " · " + ddmm(o.inicio) + (o.fim ? " a " + ddmm(o.fim) : "");
    if (!o.aberta) {
      h.push('<div class="osg-aviso info">' + (servico
        ? (o.status === "finalizado" ? "Serviço finalizado: a zeladoria da Grid Co. está revisando." : "Este serviço está " + esc((o.status_nome || "").toLowerCase()) + " e não recebe mais envios.")
        : "Esta OS fechou no Radar e não recebe mais envios.") + ' Dúvida? Fale com a Grid Co.</div>');
    }
    if (servico && o.aberta && o.devolvido_motivo) {
      h.push('<div class="osg-aviso">A zeladoria devolveu o serviço: ' + esc(o.devolvido_motivo) + '</div>');
    }
    // o rascunho que não se manda mais sai; o que se manda ganha um Continuar (ver rascunhoVivo)
    var agora = Date.now(), hojeAp = hojeAparelho(), vivos = {};
    rascunhos().forEach(function (k) {
      var p = k.split(":");
      if (rascunhoVivo(p[0], p[1], ler("rascunho:" + k), j, hojeAp, agora)) vivos[k] = true;
      else apagar("rascunho:" + k);
    });
    var nVivos = Object.keys(vivos).length;
    if (nVivos) {
      h.push('<div class="osg-aviso info">Há ' + nVivos + ' formulário(s) guardado(s) neste celular, ainda não enviado(s). Toque em Continuar para terminar e enviar.</div>');
    }
    var aprHoje = j.apr_hoje, rdoHoje = j.rdo_hoje, just = j.justificado_hoje;
    var hojeItem = j.dias.filter(function (d) { return d.data === hoje; })[0] || {};
    // o bloco do dia do App de Campo: a data, a barra dos passos feitos e o "N de M feitos hoje"
    var ck = servico ? o.checklist : null, temInicial = !!ck && ck.itens.some(function (i) { return i.momento === "inicial"; });
    var espera = temInicial && ck.precisa_inicial;
    var feitos = [aprHoje, rdoHoje], semana = new Date(hoje + "T12:00:00").toLocaleDateString("pt-BR", {weekday: "long"});
    if (j.epi_servico) feitos.push(!j.epi_pendente);
    if (temInicial) feitos.push(!espera);
    var nFeitos = feitos.filter(Boolean).length, justDia = just && !aprHoje;
    h.push('<div class="osg-hoje"><div class="osg-ola">Hoje, ' + ddmm(hoje) + '</div><div class="osg-quando">' + esc(semana) +
           (hojeItem.estado === "cinza" ? " · não é dia útil" : "") + '</div>' +
           '<div class="osg-barra" aria-hidden="true"><i style="width:' + (justDia ? 100 : Math.round(100 * nFeitos / feitos.length)) + '%"></i></div>' +
           '<div class="osg-mini">' + (justDia ? "<b>Dia justificado</b>: " + esc(hojeItem.motivo_rotulo || "") :
             "<b>" + nFeitos + " de " + feitos.length + "</b> feitos hoje") + '</div></div>');
    h.push('<h2 class="osg-grupo">Passos de hoje</h2><section class="osg-cartao"><ol class="osg-passos">');
    if (justDia) {
      h.push(passo("", "Dia justificado", ["azul", hojeItem.motivo_rotulo || "justificado"], ""));
      // a chuva parou e a equipe trabalhou: a APR ainda entra (o servidor aceita), e aí o dia segue os passos
      if (o.aberta) {
        h.push(passo("", "Houve trabalho afinal?", ["cinza", "preencha a APR"], '<button class="osg-bt osg-bt-peq" data-acao="apr" data-data="' +
               hoje + '">' + (temRascunho("apr", hoje) ? "Continuar a APR" : "Preencher a APR") + '</button>'));
      }
    } else {
      h.push(passo("1", "APR do dia", aprHoje ? ["verde", "feita"] : ["vermelho", "falta"],
        o.aberta ? '<button class="osg-bt osg-bt-peq ' + (aprHoje ? "" : "osg-bt-pri") + '" data-acao="apr" data-data="' + hoje + '">' +
          (aprHoje ? "Mandar outra APR (troca de equipe)" : (temRascunho("apr", hoje) ? "Continuar a APR" : "Preencher a APR")) + '</button>' : ""));
      if (j.epi_servico) {
        h.push(passo("2", "EPI", j.epi_pendente ? ["amarelo", "falta (1º dia)"] : ["verde", "feito"],
          o.aberta ? '<button class="osg-bt osg-bt-peq ' + (j.epi_pendente ? "osg-bt-pri" : "") + '" data-acao="epi">' +
            (temRascunho("epi", hojeAp) ? "Continuar o checklist" : (j.epi_pendente ? "Fazer o checklist" : "Fazer de novo")) + '</button>' : ""));
      } else {
        h.push(passo("2", "EPI", ["cinza", "serviço sem checklist de EPI"], ""));
      }
      // a inspeção inicial do checklist (07/12/2026): uma vez, antes do 1º RDO, com foto de cada avaria que já estava lá
      if (temInicial) {
        h.push(passo("3", "Inspeção inicial", espera ? (aprHoje ? ["amarelo", "falta (antes do 1º RDO)"] : ["cinza", "depois da APR"]) : ["verde", "feita"],
          o.aberta && espera ? '<button class="osg-bt osg-bt-peq ' + (aprHoje ? "osg-bt-pri" : "") + '" data-acao="checklist">' +
            (temRascunho("ck", "inicial") ? "Continuar a inspeção" : "Fazer a inspeção") + '</button>' : ""));
      }
      var rdoSt = rdoHoje ? ["verde", "feito"] : (espera ? ["cinza", "depois da inspeção"] : (aprHoje ? ["amarelo", "falta"] : ["cinza", "depois da APR"]));
      h.push(passo(temInicial ? "4" : "3", "RDO do dia", rdoSt, o.aberta && aprHoje && !rdoHoje && !espera ?
        '<button class="osg-bt osg-bt-peq osg-bt-pri" data-acao="rdo" data-data="' + hoje + '">' +
        (temRascunho("rdo", hoje) ? "Continuar o RDO" : "Preencher o RDO") + '</button>' : ""));
    }
    h.push('</ol>');
    if (o.aberta && !aprHoje && !just) {
      h.push('<div class="osg-justa"><span>Não houve trabalho hoje?</span>' +
             '<button class="osg-bt osg-bt-peq" data-acao="justificar" data-data="' + hoje + '" title="Chuva, usina fechada ou outro motivo: o dia justificado não pede APR nem RDO">' +
             (temRascunho("just", hoje) ? "Continuar a justificativa" : "Justificar o dia") + '</button></div>');
    }
    h.push('</section>');

    var anteriores = j.dias.filter(function (d) { return d.data < hoje; }).reverse();
    if (anteriores.length) {
      h.push('<h2 class="osg-grupo">Dias anteriores</h2><section class="osg-cartao"><ul class="osg-dias">');
      anteriores.forEach(function (d) {
        var acoes = [];
        var dentro = diasAtras(d.data, hoje) <= 7;
        if (o.aberta && dentro) {
          var segue = temRascunho("apr", d.data);
          if (j.liberadas.indexOf(d.data) >= 0) acoes.push('<button class="osg-bt osg-bt-peq osg-bt-pri" data-acao="apr" data-data="' + d.data + '">' + (segue ? "Continuar a APR liberada" : "APR liberada pela Grid") + '</button>');
          // a APR aberta antes da meia-noite, ainda dentro das 36 h (sem rascunho vivo, o dia passado não abre APR)
          else if (vivos["apr:" + d.data]) acoes.push('<button class="osg-bt osg-bt-peq osg-bt-pri" data-acao="continuar" data-tipo="apr" data-data="' + d.data + '">Continuar a APR de ' + ddmm(d.data) + '</button>');
          if (j.rdo_abertos.indexOf(d.data) >= 0) acoes.push('<button class="osg-bt osg-bt-peq osg-bt-pri" data-acao="rdo" data-data="' + d.data + '">' + (temRascunho("rdo", d.data) ? "Continuar o RDO de " : "RDO de ") + ddmm(d.data) + '</button>');
          if (!d.apr && !d.motivo && d.util && d.estado !== "antes") acoes.push('<button class="osg-bt osg-bt-peq" data-acao="justificar" data-data="' + d.data + '">' + (temRascunho("just", d.data) ? "Continuar a justificativa" : "Justificar") + '</button>');
        }
        h.push('<li class="osg-diaitem"><span class="osg-data">' + ddmm(d.data) + '</span><span class="osg-st osg-st-' + d.estado + '">' +
               esc(textoDoDia(d)) + '</span>' + (acoes.length ? '<span class="osg-acoes">' + acoes.join("") + '</span>' : "") + '</li>');
      });
      h.push('</ul></section>');
    }
    if (servico && o.aberta) {
      // o fim do serviço: só com os dias fechados (a zeladoria revisa e a OS do Fracttal leva o histórico inteiro)
      var falta = o.pendencias || [];
      h.push('<h2 class="osg-grupo">Fim do serviço</h2><section class="osg-cartao osg-cheio"><h3 class="osg-h2">Acabou o serviço?</h3>' + (falta.length
        ? '<p class="osg-texto">Antes de finalizar, feche estes dias:</p><ul class="osg-lista-simples">' +
          falta.map(function (x) { return '<li>' + esc(x) + '</li>'; }).join("") + '</ul>'
        : (o.tem_dia_completo
          ? '<p class="osg-texto">Com o último RDO enviado, finalize. A zeladoria da Grid Co. revisa e fecha a OS.</p>' +
            '<button class="osg-bt osg-bt-pri osg-bt-largo" data-acao="finalizar">Finalizar o serviço</button>'
          : '<p class="osg-texto osg-mudo">Finaliza depois do 1º dia com APR e RDO.</p>')) + '</section>');
    }
    var c = j.contagens || {};
    h.push('<h2 class="osg-grupo">' + (servico ? "O serviço até aqui" : "A OS até aqui") + '</h2><section class="osg-cartao osg-cheio"><div class="osg-nums">' +
      num(c.desde_inicio, "dias desde o início") + num(c.completos, "dias com APR e RDO") +
      num(c.justificados, "dias justificados") + num(c.vazios, "dias sem nada") + '</div>' +
      (c.prazo_atual ? '<p class="osg-texto osg-mudo" style="margin-top:10px">Prazo: ' + ddmm(c.prazo_atual) + '</p>' : "") + '</section>');
    h.push('<div class="osg-rodape"><span>Entrou como ' + esc(lerConta("empresa") || j.os.empresa || "") + '</span><span class="osg-rodape-bts">' +
           '<a class="osg-bt osg-bt-peq" href="' + esc(window.nexusRota("/t/sso/terceiro")) + '">Meus serviços</a>' +
           '<button class="osg-bt osg-bt-peq" data-acao="sair" title="Apaga deste celular a conta e o que não foi enviado">Sair deste celular</button></span></div>');
    $("osg-dia").innerHTML = h.join("");
    mostrar("osg-dia");
  }
  // um passo do dia: o número (o visto quando feito; cheio quando é a vez dele), o nome, a situação e o botão
  var VISTO = '<svg class="osg-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>';
  function passo(ordem, nome, st, bt) {
    var vez = st[0] === "verde" ? "feito" : (st[0] === "vermelho" || st[0] === "amarelo" ? "agora" : "depois");
    return '<li class="osg-passo">' + (ordem ? '<i class="osg-ordem osg-o-' + vez + '" aria-hidden="true">' + (vez === "feito" ? VISTO : esc(ordem)) + '</i>' : "") +
           '<span class="osg-passo-txt"><span class="osg-passo-nome">' + esc(nome) + '</span><span class="osg-st osg-st-' + st[0] + '">' +
           esc(st[1]) + '</span></span>' + (bt || "") + '</li>';
  }
  function num(v, rot) { return '<div class="osg-num"><b>' + (v == null ? "-" : v) + '</b><span>' + esc(rot) + '</span></div>'; }
  function diasAtras(iso, hoje) { return Math.round((Date.parse(hoje) - Date.parse(iso)) / 86400000); }
  function temRascunho(tipo, data) { return !!ler("rascunho:" + tipo + ":" + data); }

  $("osg-dia").addEventListener("click", async function (e) {
    var b = e.target.closest("[data-acao]");
    if (!b) return;
    var a = b.dataset.acao === "continuar" ? b.dataset.tipo : b.dataset.acao, data = b.dataset.data;
    aviso("");
    if (a === "sair") {
      // o celular dividido: o próximo não vê os nomes nem as assinaturas de quem saiu
      if (rascunhos().length && !window.confirm("Sair apaga deste celular o que não foi enviado. Sair mesmo assim?")) return;
      rascunhos().forEach(function (k) { apagar("rascunho:" + k); });
      apagarConta("passe"); apagarConta("empresa");
      telaEntrar();
      return;
    }
    if (velha()) {
      b.disabled = true;
      var leu = await carregarDia(8000);
      b.disabled = false;
      if (leu) { aviso("A página estava parada e foi atualizada. Confira o dia e toque de novo.", "info"); return; }
      // sem sinal: segue com o dia guardado; se o aparelho já virou o dia, a APR de "hoje" é a do dia novo
      if (a === "apr" && data === estado.dia.hoje && estado.diaAparelho !== hojeAparelho()) data = hojeAparelho();
    }
    if (a === "apr") formApr(data);
    else if (a === "epi") formEpi();
    else if (a === "rdo") formRdo(data);
    else if (a === "justificar") formJustificar(data);
    else if (a === "checklist") formChecklist("inicial");
    else if (a === "finalizar") formFinalizar();
  });

  // ── o quadro de assinatura (o molde da PT: 600 x 200, papel branco) ─────────────────────────────────────────────────
  function quadro(canvas, aoMudar, inicial) {
    var ctx = canvas.getContext("2d"), desenhando = false, tem = false;
    function limpar() { ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, canvas.width, canvas.height); tem = false; }
    limpar();
    if (inicial) {
      var img = new Image();
      img.onload = function () { ctx.drawImage(img, 0, 0, canvas.width, canvas.height); tem = true; };
      img.src = inicial;
    }
    function ponto(e) {
      var r = canvas.getBoundingClientRect();
      return [(e.clientX - r.left) * canvas.width / r.width, (e.clientY - r.top) * canvas.height / r.height];
    }
    canvas.addEventListener("pointerdown", function (e) {
      desenhando = true; canvas.setPointerCapture(e.pointerId);
      var p = ponto(e); ctx.beginPath(); ctx.moveTo(p[0], p[1]);
    });
    canvas.addEventListener("pointermove", function (e) {
      if (!desenhando) return;
      var p = ponto(e);
      ctx.lineWidth = 3; ctx.lineCap = "round"; ctx.strokeStyle = "#111"; ctx.lineTo(p[0], p[1]); ctx.stroke();
      tem = true;
    });
    function fim() { if (desenhando) { desenhando = false; aoMudar && aoMudar(); } }
    canvas.addEventListener("pointerup", fim);
    canvas.addEventListener("pointercancel", fim);
    return {limpar: function () { limpar(); aoMudar && aoMudar(); }, tem: function () { return tem; },
            png: function () { return tem ? canvas.toDataURL("image/png") : null; }};
  }

  // o formulário no padrão do App: o título no topo, embaixo dele a OS e a usina; a seta do topo volta ao dia
  function topoForm(titulo, sub) {
    var o = (estado.dia || {}).os || {};
    $("osg-tit").textContent = titulo;
    $("osg-sub").textContent = [raiz.dataset.rotulo, o.usina].filter(Boolean).join(" · ");
    return '<section class="osg-cartao">' + (sub ? '<p class="osg-texto osg-mudo">' + esc(sub) + '</p>' : "");
  }
  $("osg-voltar").addEventListener("click", function (e) {
    if ($("osg-form").hidden) return;                                     // no dia, a seta leva a Meus serviços
    e.preventDefault();
    aviso("");
    carregarDia();
  });
  function checks(nome, lista, marcados) {
    return '<div class="osg-opcoes">' + lista.map(function (t, i) {
      return '<label class="osg-opcao"><input type="checkbox" name="' + nome + '" value="' + i + '"' +
             (marcados.indexOf(t) >= 0 ? " checked" : "") + '><span>' + esc(t) + '</span></label>';
    }).join("") + '</div>';
  }
  function marcados(form, nome, lista) {
    return Array.prototype.map.call(form.querySelectorAll('input[name="' + nome + '"]:checked'), function (i) { return lista[+i.value]; });
  }

  // ── APR ───────────────────────────────────────────────────────────────────────────────────────────────────────────
  function formApr(data) {
    var chave = "rascunho:apr:" + data;
    // o dia da APR é o do aparelho quando ela foi aberta (guardado no rascunho): sem sinal na usina, ela sai depois e
    // conta no dia certo
    var r = ler(chave) || {id: uuid(), data: data, aberta_em: new Date().toISOString(), descricao_tarefa: "",
                            atividades: [], instalacoes: [], epis: [], riscos: {}, observacoes: "", desvios: [],
                            assinaturas: [{nome: "", png: null}]};
    if (data === estado.dia.hoje && r.data !== data) { r.data = data; }
    var h = [topoForm("APR do dia " + ddmm(r.data), "Análise preliminar de riscos, antes de começar o trabalho.")];
    h.push('<form id="osg-f" novalidate>');
    h.push('<label class="osg-rot" for="f-desc">Descrição da tarefa</label><textarea class="osg-campo" id="f-desc" maxlength="2000">' + esc(r.descricao_tarefa) + '</textarea>');
    h.push('<h3 class="osg-h3">Atividades envolvidas</h3>' + checks("ativ", APR_ATIVIDADES, r.atividades));
    h.push('<h3 class="osg-h3">Instalações desenergizadas</h3>' + checks("inst", APR_INSTALACOES, r.instalacoes));
    h.push('<h3 class="osg-h3">EPIs e EPCs</h3>' + checks("epi", APR_EPIS, r.epis));
    h.push('<h3 class="osg-h3">Análise de riscos</h3>');
    APR_RISCOS.forEach(function (t, i) {
      h.push('<div class="osg-risco"><p>' + esc(t) + '</p><div class="osg-tres">' + RISCO_OPCOES.map(function (o) {
        return '<label><input type="radio" name="risco' + i + '" value="' + o[0] + '"' + (r.riscos[t] === o[0] ? " checked" : "") +
               '><span>' + o[1] + '</span></label>';
      }).join("") + '</div></div>');
    });
    h.push('<h3 class="osg-h3">Fotos de desvio (se houver)</h3><input type="file" id="f-desvio" accept="image/*" multiple class="osg-campo"><div class="osg-fotos" id="f-desvios"></div>');
    h.push('<label class="osg-rot" for="f-obs">Observações</label><textarea class="osg-campo" id="f-obs" maxlength="2000">' + esc(r.observacoes) + '</textarea>');
    // só assina quem tem a integração aprovada (o servidor recusa o resto): a lista sugere a equipe da empresa
    var equipe = estado.dia.equipe || [];
    h.push('<h3 class="osg-h3">Assinaturas da equipe</h3>' +
           '<p class="osg-texto osg-mudo">Só assina quem fez a integração de segurança e foi aprovado. O primeiro a assinar é o responsável do dia.</p>' +
           '<datalist id="f-equipe">' + equipe.map(function (n) { return '<option value="' + esc(n) + '">'; }).join("") + '</datalist>' +
           '<div id="f-assinaturas"></div>' +
           '<button class="osg-bt osg-bt-peq" type="button" id="f-mais">Adicionar assinatura</button>');
    h.push('<button class="osg-bt osg-bt-pri osg-bt-largo" type="submit">Enviar a APR</button></form></section>');
    $("osg-form").innerHTML = h.join("");
    mostrar("osg-form");
    var form = $("osg-f"), pads = [];

    // o formulário enviado não guarda mais rascunho: o aviso de "enviado" tira o foco do campo ainda digitado (no
    // iPhone o toque em Enviar não tira) e o "change" atrasado regravava o rascunho do que já foi (prova de 06/12/2026)
    function salvar() {
      if (form.dataset.enviado) return;
      r.descricao_tarefa = $("f-desc").value;
      r.atividades = marcados(form, "ativ", APR_ATIVIDADES);
      r.instalacoes = marcados(form, "inst", APR_INSTALACOES);
      r.epis = marcados(form, "epi", APR_EPIS);
      APR_RISCOS.forEach(function (t, i) {
        var s = form.querySelector('input[name="risco' + i + '"]:checked');
        if (s) r.riscos[t] = s.value;
      });
      r.observacoes = $("f-obs").value;
      r.assinaturas = pads.map(function (p) { return {nome: p.nome.value, png: p.q.png()}; });
      gravar(chave, r);
    }
    function desenharAssinaturas() {
      var wrap = $("f-assinaturas");
      wrap.innerHTML = "";
      pads = [];
      r.assinaturas.forEach(function (a, i) {
        var div = document.createElement("div");
        div.className = "osg-assina";
        div.innerHTML = '<label class="osg-rot">' + (i ? "Nome de quem assina" : "Responsável do dia") + '</label>' +
          '<input class="osg-campo" maxlength="120" list="f-equipe" autocomplete="off" value="' + esc(a.nome) + '">' +
          '<canvas class="osg-quadro" width="600" height="200" aria-label="Quadro para assinar com o dedo"></canvas>' +
          '<div class="osg-linha-bts"><button class="osg-bt osg-bt-peq" type="button" data-limpar>Limpar</button>' +
          (r.assinaturas.length > 1 ? '<button class="osg-bt osg-bt-peq" type="button" data-tirar>Tirar</button>' : "") + '</div>';
        wrap.appendChild(div);
        var p = {nome: div.querySelector("input"), q: quadro(div.querySelector("canvas"), salvar, a.png)};
        p.nome.addEventListener("input", salvar);
        div.querySelector("[data-limpar]").addEventListener("click", function () { p.q.limpar(); });
        var t = div.querySelector("[data-tirar]");
        if (t) t.addEventListener("click", function () { salvar(); r.assinaturas.splice(i, 1); gravar(chave, r); desenharAssinaturas(); });
        pads.push(p);
      });
    }
    function desenharDesvios() {
      $("f-desvios").innerHTML = r.desvios.map(function (f) { return '<div class="osg-foto">' + esc(f.name || "foto") + '</div>'; }).join("");
    }
    desenharAssinaturas();
    desenharDesvios();
    form.addEventListener("input", salvar);
    form.addEventListener("change", salvar);
    $("f-mais").addEventListener("click", function () { salvar(); r.assinaturas.push({nome: "", png: null}); gravar(chave, r); desenharAssinaturas(); });
    $("f-desvio").addEventListener("change", async function (e) {
      var arqs = Array.prototype.slice.call(e.target.files || []);
      for (var i = 0; i < arqs.length; i++) {
        try {
          var f = await enviarArquivo("apr-arquivos", "osg/" + NUMERO + "/" + r.id + "/desvio-" + (r.desvios.length + 1) + "-" + slug(arqs[i].name), arqs[i], arqs[i].name);
          r.desvios.push(f);
          gravar(chave, r);
          desenharDesvios();
        } catch (err) { aviso("A foto " + arqs[i].name + " não subiu: " + err.message + ". Tente de novo."); }
      }
      e.target.value = "";
    });
    form.addEventListener("submit", async function (e) {
      e.preventDefault();
      salvar();
      var erros = [];
      if (!r.descricao_tarefa.trim()) erros.push("Descreva a tarefa.");
      if (!r.atividades.length) erros.push("Marque ao menos uma atividade.");
      if (!r.epis.length) erros.push("Marque ao menos um EPI ou EPC.");
      if (APR_RISCOS.some(function (t) { return !r.riscos[t]; })) erros.push("Responda a análise de riscos em todas as linhas.");
      var ass = r.assinaturas.filter(function (a) { return a.nome.trim() && a.png; });
      if (!ass.length) erros.push("Cada assinatura precisa de nome e do traço. Adicione ao menos uma.");
      if (erros.length) { aviso(erros.join(" ")); return; }
      var bt = form.querySelector('button[type="submit"]');
      bt.disabled = true; bt.textContent = "Enviando…";
      var resp = await pedir("apr", {data: r.data, aberta_em: r.aberta_em, linha: {
        id: r.id, descricao_tarefa: r.descricao_tarefa, atividades: r.atividades, instalacoes_desenergizadas: r.instalacoes,
        epis: r.epis, riscos: r.riscos, observacoes: r.observacoes || null, desvios_urls: r.desvios.map(function (f) { return f.url; }),
        assinaturas: ass.map(function (a) { return {nome: a.nome.trim(), assinatura_base64: a.png}; })}});
      bt.disabled = false; bt.textContent = "Enviar a APR";
      if (resp.ok) { form.dataset.enviado = "1"; apagar(chave); aviso("APR enviada.", "ok"); carregarDia(); return; }
      aviso("A APR não foi enviada: " + (resp.json.erro || "erro " + resp.status));
    });
  }

  // ── EPI ───────────────────────────────────────────────────────────────────────────────────────────────────────────
  function formEpi() {
    var servico = estado.dia.epi_servico, itens = EPI_ITENS[servico] || [];
    var hoje = hojeAparelho(), chave = "rascunho:epi:" + hoje;
    var r = ler(chave) || {data: hoje, aberta_em: new Date().toISOString(), cols: [{id: uuid(), nome: "", itens: {}, png: null}]};
    var h = [topoForm("Checklist de EPI", "Um por colaborador da equipe. Marque Tem ou Não tem em cada item.")];
    h.push('<form id="osg-f" novalidate><div id="f-cols"></div><button class="osg-bt osg-bt-peq" type="button" id="f-mais">Adicionar colaborador</button>' +
           '<button class="osg-bt osg-bt-pri osg-bt-largo" type="submit">Enviar o checklist</button></form></section>');
    $("osg-form").innerHTML = h.join("");
    mostrar("osg-form");
    var form = $("osg-f"), pads = [];
    function salvar() {
      if (form.dataset.enviado) return;
      pads.forEach(function (p, i) {
        var c = r.cols[i];
        c.nome = p.nome.value;
        c.png = p.q.png();
        itens.forEach(function (t, k) {
          var s = p.div.querySelector('input[name="it' + i + "_" + k + '"]:checked');
          var obs = p.div.querySelector('[data-obs="' + k + '"]');
          c.itens[k] = {status: s ? s.value : null, obs: obs ? obs.value : ""};
        });
      });
      gravar(chave, r);
    }
    function desenhar() {
      var wrap = $("f-cols");
      wrap.innerHTML = "";
      pads = [];
      r.cols.forEach(function (c, i) {
        var div = document.createElement("div");
        div.className = "osg-col";
        div.innerHTML = '<label class="osg-rot">Colaborador</label><input class="osg-campo" maxlength="120" value="' + esc(c.nome) + '">' +
          itens.map(function (t, k) {
            var it = c.itens[k] || {};
            return '<div class="osg-item"><span class="osg-item-nome">' + esc(t) + '</span><span class="osg-tres" style="grid-template-columns:repeat(2,1fr);flex:1 1 180px">' +
              '<label><input type="radio" name="it' + i + "_" + k + '" value="ok"' + (it.status === "ok" ? " checked" : "") + '><span>Tem</span></label>' +
              '<label><input type="radio" name="it' + i + "_" + k + '" value="nao_possui"' + (it.status === "nao_possui" ? " checked" : "") + '><span>Não tem</span></label></span>' +
              '<input class="osg-campo" data-obs="' + k + '" placeholder="Motivo, se não tem" maxlength="300" value="' + esc(it.obs || "") + '"' + (it.status === "nao_possui" ? "" : " hidden") + '></div>';
          }).join("") +
          '<label class="osg-rot">Assinatura do colaborador</label><canvas class="osg-quadro" width="600" height="200" aria-label="Quadro para assinar com o dedo"></canvas>' +
          '<div class="osg-linha-bts"><button class="osg-bt osg-bt-peq" type="button" data-limpar>Limpar</button>' +
          (r.cols.length > 1 ? '<button class="osg-bt osg-bt-peq" type="button" data-tirar>Tirar</button>' : "") + '</div>';
        wrap.appendChild(div);
        var p = {div: div, nome: div.querySelector("input"), q: quadro(div.querySelector("canvas"), salvar, c.png)};
        div.querySelector("[data-limpar]").addEventListener("click", function () { p.q.limpar(); });
        var t = div.querySelector("[data-tirar]");
        if (t) t.addEventListener("click", function () { salvar(); r.cols.splice(i, 1); gravar(chave, r); desenhar(); });
        div.addEventListener("change", function (e) {
          if (e.target.type === "radio") {
            var k = e.target.name.split("_")[1];
            div.querySelector('[data-obs="' + k + '"]').hidden = e.target.value !== "nao_possui";
          }
        });
        pads.push(p);
      });
    }
    desenhar();
    form.addEventListener("input", salvar);
    form.addEventListener("change", salvar);
    $("f-mais").addEventListener("click", function () { salvar(); r.cols.push({id: uuid(), nome: "", itens: {}, png: null}); gravar(chave, r); desenhar(); });
    form.addEventListener("submit", async function (e) {
      e.preventDefault();
      salvar();
      var erros = [];
      r.cols.forEach(function (c) {
        var n = c.nome.trim() || "colaborador sem nome";
        if (!c.nome.trim()) erros.push("Informe o nome de cada colaborador.");
        if (itens.some(function (t, k) { return !(c.itens[k] || {}).status; })) erros.push("Marque todos os itens de " + n + ".");
        if (itens.some(function (t, k) { var it = c.itens[k] || {}; return it.status === "nao_possui" && !(it.obs || "").trim(); })) erros.push("Diga o motivo dos itens que " + n + " não tem.");
        if (!c.png) erros.push("Falta a assinatura de " + n + ".");
      });
      if (erros.length) { aviso(erros.join(" ")); return; }
      var bt = form.querySelector('button[type="submit"]');
      bt.disabled = true; bt.textContent = "Enviando…";
      var resp = await pedir("epi", {data: r.data, aberta_em: r.aberta_em, linhas: r.cols.map(function (c) {
        return {id: c.id, colaborador: c.nome.trim(), assinatura: c.png, itens: itens.map(function (t, k) {
          var it = c.itens[k] || {};
          return {item: t, status: it.status, obs: (it.obs || "").trim() || null, foto_url: null};
        })};
      })});
      bt.disabled = false; bt.textContent = "Enviar o checklist";
      if (resp.ok) { form.dataset.enviado = "1"; apagar(chave); aviso("Checklist de EPI enviado.", "ok"); carregarDia(); return; }
      aviso("O checklist não foi enviado: " + (resp.json.erro || "erro " + resp.status));
    });
  }

  // ── RDO ───────────────────────────────────────────────────────────────────────────────────────────────────────────
  function formRdo(data) {
    var chave = "rascunho:rdo:" + data;
    var r = ler(chave) || {id: uuid(), avanco: "", avanco_pct: "", pendencias: "", observacao: "", fotos: [], videos: []};
    var h = [topoForm("RDO de " + ddmm(data), "Diário do dia: o que avançou, o que ficou pendente e de 5 a 10 fotos do andamento. As fotos sobem na hora; se o sinal cair, escolha de novo a que não subiu.")];
    h.push('<form id="osg-f" novalidate>' +
      '<label class="osg-rot" for="f-av">O que avançou</label><input class="osg-campo" id="f-av" maxlength="500" value="' + esc(r.avanco) + '">' +
      '<label class="osg-rot" for="f-pct">Avanço do serviço (%), se souber</label><input class="osg-campo" id="f-pct" inputmode="numeric" maxlength="3" value="' + esc(r.avanco_pct) + '">' +
      '<label class="osg-rot" for="f-pend">Pendências</label><textarea class="osg-campo" id="f-pend" maxlength="2000">' + esc(r.pendencias) + '</textarea>' +
      '<h3 class="osg-h3">Fotos do andamento</h3><input type="file" id="f-fotos" accept="image/*" multiple class="osg-campo"><div class="osg-fotos" id="f-lista-fotos"></div>' +
      '<h3 class="osg-h3">Vídeos (se quiser)</h3><input type="file" id="f-videos" accept="video/*" multiple class="osg-campo"><div class="osg-fotos" id="f-lista-videos"></div>' +
      '<label class="osg-rot" for="f-obs">Observação</label><textarea class="osg-campo" id="f-obs" maxlength="2000">' + esc(r.observacao) + '</textarea>' +
      '<button class="osg-bt osg-bt-pri osg-bt-largo" type="submit">Enviar o RDO</button></form></section>');
    $("osg-form").innerHTML = h.join("");
    mostrar("osg-form");
    var form = $("osg-f"), subindo = 0;
    function salvar() {
      if (form.dataset.enviado) return;
      r.avanco = $("f-av").value; r.avanco_pct = $("f-pct").value.replace(/\D/g, "");
      r.pendencias = $("f-pend").value; r.observacao = $("f-obs").value;
      gravar(chave, r);
    }
    function lista() {
      $("f-lista-fotos").innerHTML = r.fotos.map(function (f) { return '<div class="osg-foto">' + (f.url ? '<img alt="" src="' + esc(f.url) + '">' : esc(f.name)) + '</div>'; }).join("");
      $("f-lista-videos").innerHTML = r.videos.map(function (f) { return '<div class="osg-foto">' + esc(f.name || "vídeo") + '</div>'; }).join("");
    }
    lista();
    form.addEventListener("input", salvar);
    async function subir(e, campo, prefixo) {
      var arqs = Array.prototype.slice.call(e.target.files || []);
      for (var i = 0; i < arqs.length; i++) {
        subindo++;
        try {
          // a foto vai inteira: a data em que foi tirada (EXIF) fica no arquivo e o Nexus a lê para o mural. Quatro partes
          // no caminho, o teto da regra do arquivo (arquivos.CAMINHO): o id do RDO vai no nome, não numa pasta
          var f = await enviarArquivo("diario-midia", "osg/" + NUMERO + "/" + data + "/" + r.id + "-" + prefixo + "-" + Date.now() + "-" + slug(arqs[i].name), arqs[i], arqs[i].name);
          r[campo].push(f);
          gravar(chave, r);
          lista();
        } catch (err) { aviso("O arquivo " + arqs[i].name + " não subiu: " + err.message + ". Escolha de novo."); }
        subindo--;
      }
      e.target.value = "";
    }
    $("f-fotos").addEventListener("change", function (e) { subir(e, "fotos", "foto"); });
    $("f-videos").addEventListener("change", function (e) { subir(e, "videos", "video"); });
    form.addEventListener("submit", async function (e) {
      e.preventDefault();
      salvar();
      if (subindo) { aviso("Espere as fotos terminarem de subir."); return; }
      if (r.fotos.length < RDO_FOTOS[0] || r.fotos.length > RDO_FOTOS[1]) {
        aviso("O RDO pede de " + RDO_FOTOS[0] + " a " + RDO_FOTOS[1] + " fotos do andamento do dia (tem " + r.fotos.length + ")."); return;
      }
      var bt = form.querySelector('button[type="submit"]');
      bt.disabled = true; bt.textContent = "Enviando…";
      var resp = await pedir("rdo", {data: data, linha: {id: r.id, avanco: r.avanco, avanco_pct: r.avanco_pct === "" ? null : +r.avanco_pct,
        pendencias: r.pendencias, observacao: r.observacao, fotos: r.fotos, videos: r.videos}});
      bt.disabled = false; bt.textContent = "Enviar o RDO";
      if (resp.ok) { form.dataset.enviado = "1"; apagar(chave); aviso("RDO enviado.", "ok"); carregarDia(); return; }
      aviso("O RDO não foi enviado: " + (resp.json.erro || "erro " + resp.status));
    });
  }

  // ── justificar o dia ──────────────────────────────────────────────────────────────────────────────────────────────
  function formJustificar(data) {
    var chave = "rascunho:just:" + data;
    var r = ler(chave) || {motivo: "", texto: ""};
    var h = [topoForm("Dia sem atividade: " + ddmm(data), "Diga por que não houve trabalho neste dia. Dia justificado não pede APR nem RDO.")];
    h.push('<form id="osg-f" novalidate><div class="osg-opcoes">' + Object.keys(MOTIVOS).map(function (k) {
      return '<label class="osg-opcao"><input type="radio" name="motivo" value="' + k + '"' + (r.motivo === k ? " checked" : "") + '><span>' + esc(MOTIVOS[k]) + '</span></label>';
    }).join("") + '</div><label class="osg-rot" for="f-txt">Conte o que houve</label><textarea class="osg-campo" id="f-txt" maxlength="500">' + esc(r.texto) + '</textarea>' +
      '<button class="osg-bt osg-bt-pri osg-bt-largo" type="submit">Enviar a justificativa</button></form></section>');
    $("osg-form").innerHTML = h.join("");
    mostrar("osg-form");
    var form = $("osg-f");
    function salvar() {
      if (form.dataset.enviado) return;
      var s = form.querySelector('input[name="motivo"]:checked');
      r.motivo = s ? s.value : ""; r.texto = $("f-txt").value;
      gravar(chave, r);
    }
    form.addEventListener("input", salvar);
    form.addEventListener("change", salvar);
    form.addEventListener("submit", async function (e) {
      e.preventDefault();
      salvar();
      if (!r.motivo) { aviso("Escolha o motivo."); return; }
      if (r.motivo === "outro" && !r.texto.trim()) { aviso("Conte o motivo no texto."); return; }
      var bt = form.querySelector('button[type="submit"]');
      bt.disabled = true;
      var resp = await pedir("justificar", {data: data, motivo: r.motivo, texto: r.texto});
      bt.disabled = false;
      if (resp.ok) { form.dataset.enviado = "1"; apagar(chave); aviso("Justificativa enviada.", "ok"); carregarDia(); return; }
      aviso("A justificativa não foi enviada: " + (resp.json.erro || "erro " + resp.status));
    });
  }

  function formFinalizar() {
    var o = estado.dia.os;
    if (o.checklist && o.checklist.itens.some(function (i) { return i.momento === "final"; })) { formChecklist("final"); return; }
    var h = [topoForm("Finalizar o " + (o.rotulo || "serviço"), "Depois de finalizar, o link não recebe mais APR nem RDO. A zeladoria revisa e, se faltar algo, devolve o serviço com o motivo.")];
    h.push('<form id="osg-f" novalidate><label class="osg-rot" for="f-txt">Como ficou o serviço (opcional)</label>' +
      '<textarea class="osg-campo" id="f-txt" maxlength="600" placeholder="Ex.: roçagem concluída em toda a área, restos recolhidos"></textarea>' +
      '<button class="osg-bt osg-bt-pri osg-bt-largo" type="submit">Finalizar o serviço</button></form></section>');
    $("osg-form").innerHTML = h.join("");
    mostrar("osg-form");
    var form = $("osg-f");
    form.addEventListener("submit", async function (e) {
      e.preventDefault();
      var bt = form.querySelector('button[type="submit"]');
      bt.disabled = true;
      var resp = await pedir("finalizar", {texto: $("f-txt").value});
      bt.disabled = false;
      if (resp.ok) { form.dataset.enviado = "1"; aviso("Serviço finalizado. A zeladoria da Grid Co. vai revisar.", "ok"); carregarDia(); return; }
      aviso("O serviço não foi finalizado: " + (resp.json.erro || "erro " + resp.status));
    });
  }

  // ── o checklist da atividade (07/12/2026) ─────────────────────────────────────────────────────────────────────────
  // o espelho do `checklist.foto_obrigatoria` (o servidor decide; aqui só avisa antes de enviar)
  var SEM_AVARIA = ["0", "nao", "n/a", "na", "nenhum", "nenhuma", "sem", "nada"];
  var SEM_AVARIA_INICIO = ["sem dano", "sem avaria", "sem ocorrencia", "nao ha", "nao houve", "nao foi", "nao foram",
                           "nao possui", "nao tem", "nao apresenta", "nenhum ", "nenhuma "];
  function semAvaria(v) {
    var t = String(v || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/\s+/g, " ").trim().replace(/^[ .!]+|[ .!]+$/g, "");
    return SEM_AVARIA.indexOf(t) >= 0 || SEM_AVARIA_INICIO.some(function (p) { return t.indexOf(p) === 0; });
  }
  function fotoObrigatoria(it, v) {
    v = String(v == null ? "" : v).trim();
    if (!it.foto || !v) return false;
    if (it.momento === "final") return true;
    if (it.tipo === "num") return Number(v.replace(",", ".")) > 0;
    if (it.tipo === "verif") return v === "2" || v === "3";
    if (it.tipo === "texto") return !semAvaria(v);
    return false;
  }
  var CK_OPCOES = {simnao: [["1", "Sim"], ["2", "Não"], ["3", "N/A"]], verif: [["1", "Aprovado"], ["2", "Alerta"], ["3", "Falhou"]]};

  // a dica de cada item diz quando a foto é obrigatória, pela mesma regra da fotoObrigatoria (Sim/Não e lista: opcional)
  function dicaDaFoto(it, final) {
    if (final) return "Foto obrigatória.";
    if (it.tipo === "num") return "Acima de 0, a foto do local é obrigatória.";
    if (it.tipo === "verif") return "Com Alerta ou Falhou, a foto do local é obrigatória.";
    if (it.tipo === "texto") return "Com avaria, a foto do local é obrigatória.";
    return "Foto opcional.";
  }

  function campoDoItem(it, v) {
    var id = "ck-" + it.i;
    if (it.tipo === "simnao" || it.tipo === "verif") {
      return '<div class="osg-tres">' + CK_OPCOES[it.tipo].map(function (o) {
        return '<label><input type="radio" name="' + id + '" value="' + o[0] + '"' + (v === o[0] ? " checked" : "") + '><span>' + o[1] + '</span></label>';
      }).join("") + '</div>';
    }
    if (it.tipo === "lista") {
      return '<select class="osg-campo" id="' + id + '"><option value="">Escolha</option>' + (it.opcoes || []).map(function (o) {
        return '<option' + (v === o ? " selected" : "") + '>' + esc(o) + '</option>';
      }).join("") + '</select>';
    }
    if (it.tipo === "num") return '<input class="osg-campo" id="' + id + '" inputmode="decimal" maxlength="12" value="' + esc(v) + '">';
    return '<textarea class="osg-campo" id="' + id + '" maxlength="600">' + esc(v) + '</textarea>';
  }

  function formChecklist(momento) {
    var o = estado.dia.os, ck = o.checklist, final = momento === "final";
    var itens = ck.itens.filter(function (i) { return i.momento === momento; });
    var chave = "rascunho:ck:" + momento;
    var r = ler(chave) || {respostas: {}};
    var h = [topoForm(final ? "Finalizar o " + (o.rotulo || "serviço") : "Inspeção inicial",
      final ? "Responda o fechamento do serviço. Depois de finalizar, o link não recebe mais APR nem RDO; a zeladoria revisa e, se faltar algo, devolve com o motivo."
            : "Antes do 1º RDO, registre como a usina estava antes do serviço. Onde houver avaria, tire a foto do local da avaria.")];
    h.push('<p class="osg-texto osg-mudo">' + esc(ck.nome) + '</p><form id="osg-f" novalidate>');
    itens.forEach(function (it) {
      var resp = r.respostas[it.i] || {};
      h.push('<div class="osg-col"><p class="osg-rot" style="margin-top:0">' + esc(it.desc) + (it.obrig ? "" : ' <span class="osg-mudo">(opcional)</span>') + '</p>' +
        campoDoItem(it, resp.valor || "") +
        (it.foto ? '<p class="osg-texto osg-mudo" style="margin:8px 0 4px">' + dicaDaFoto(it, final) +
          '</p><input type="file" accept="image/*" multiple class="osg-campo" data-foto="' + it.i + '"><div class="osg-fotos" id="ck-fotos-' + it.i + '"></div>' : "") +
        '</div>');
    });
    h.push('<button class="osg-bt osg-bt-pri osg-bt-largo" type="submit">' + (final ? "Finalizar o serviço" : "Enviar a inspeção inicial") + '</button></form></section>');
    $("osg-form").innerHTML = h.join("");
    mostrar("osg-form");
    var form = $("osg-f"), subindo = 0;
    function valorDe(it) {
      if (it.tipo === "simnao" || it.tipo === "verif") {
        var m = form.querySelector('input[name="ck-' + it.i + '"]:checked');
        return m ? m.value : "";
      }
      return $("ck-" + it.i).value;
    }
    function salvar() {
      if (form.dataset.enviado) return;
      itens.forEach(function (it) {
        var resp = r.respostas[it.i] || (r.respostas[it.i] = {fotos: []});
        resp.valor = valorDe(it);
      });
      gravar(chave, r);
    }
    function lista(i) {
      var el = $("ck-fotos-" + i);
      if (el) el.innerHTML = ((r.respostas[i] || {}).fotos || []).map(function (f) { return '<div class="osg-foto">' + (f.url ? '<img alt="" src="' + esc(f.url) + '">' : esc(f.name)) + '</div>'; }).join("");
    }
    itens.forEach(function (it) { if (it.foto) lista(it.i); });
    form.addEventListener("input", salvar);
    form.addEventListener("change", async function (e) {
      if (!e.target.dataset.foto) { salvar(); return; }
      var ii = +e.target.dataset.foto, prefixo = momento + "-" + ii;
      var resp = r.respostas[ii] || (r.respostas[ii] = {valor: "", fotos: []});
      resp.fotos = resp.fotos || [];
      var arqs = Array.prototype.slice.call(e.target.files || []);
      for (var i = 0; i < arqs.length; i++) {
        if (resp.fotos.length >= (ck.fotos_max || 10)) { aviso("No máximo " + (ck.fotos_max || 10) + " fotos por item."); break; }
        subindo++;
        try {
          // quatro partes no caminho, o teto da regra do arquivo (arquivos.CAMINHO): o item vai no nome, não numa pasta
          var f = await enviarArquivo("diario-midia", "osg/" + NUMERO + "/checklist/" + prefixo + "-" + Date.now() + "-" + slug(arqs[i].name), arqs[i], arqs[i].name);
          resp.fotos.push(f);
          gravar(chave, r);
          lista(ii);
        } catch (err) { aviso("A foto " + arqs[i].name + " não subiu: " + err.message + ". Escolha de novo."); }
        subindo--;
      }
      e.target.value = "";
    });
    form.addEventListener("submit", async function (e) {
      e.preventDefault();
      salvar();
      if (subindo) { aviso("Espere as fotos terminarem de subir."); return; }
      var falta = itens.filter(function (it) {
        var resp = r.respostas[it.i] || {}, n = (resp.fotos || []).length;
        return (it.obrig && !String(resp.valor || "").trim() && !(it.foto && it.tipo === "texto" && n)) || (fotoObrigatoria(it, resp.valor) && !n);
      });
      if (falta.length) { aviso("Falta responder ou anexar a foto: " + falta.map(function (it) { return it.desc; }).join("; ") + "."); return; }
      var bt = form.querySelector('button[type="submit"]');
      bt.disabled = true; bt.textContent = "Enviando…";
      var resp = await pedir(final ? "finalizar" : "checklist", final ? {respostas: r.respostas} : {momento: "inicial", respostas: r.respostas});
      bt.disabled = false; bt.textContent = final ? "Finalizar o serviço" : "Enviar a inspeção inicial";
      if (resp.ok) { form.dataset.enviado = "1"; apagar(chave); aviso(final ? "Serviço finalizado. A zeladoria da Grid Co. vai revisar." : "Inspeção inicial enviada. Agora o RDO do dia.", "ok"); carregarDia(); return; }
      aviso((final ? "O serviço não foi finalizado: " : "A inspeção não foi enviada: ") + (resp.json.erro || "erro " + resp.status));
    });
  }

  carregarDia();
})();
