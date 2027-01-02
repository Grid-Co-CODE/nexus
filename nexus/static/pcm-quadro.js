/* Quadro da semana (nexus/pcm/quadro.py, templates/pcm/quadro.html): a janela da OS e a fila de reprogramação.

   A fila mora no navegador (localStorage, por semana), como no painel do PCM; ao gravar, a página manda só
   {os, tarefa, codigo, dia, turno} e o servidor refaz cada linha com a tarefa e o tipo da SEMANA (quadro.linhas_da_fila).
   A SUBTAREFA (19/10/2026) é a tarefa num ativo: com o código, a linha leva "nome @ CÓDIGO" e o robô e o motor do PCM
   tiram ou movem só ela (pelo nome, os 15 inversores da OS 16739 saíam juntos).
   `linha` abaixo é a mesma de quadro.linha (e do rpLinha do painel do PCM): o teste roda as duas com os mesmos casos. */
(function (raiz) {
  "use strict";

  var SIGLAS = ["MPA", "MPS", "MPT", "MPM", "MPQ", "HANDOVER"];

  function sigla(tipo) {
    var t = String(tipo || "").toUpperCase().replace(/-.*$/, "").trim();
    return SIGLAS.indexOf(t) >= 0 ? (t === "HANDOVER" ? "Handover" : t) : null;
  }
  // "[Grid Co.] - MPA - Caixa d'água" -> "Caixa d'água"
  function chaveDaTarefa(tarefa) {
    var s = String(tarefa || "").split(/\s[-–]\s/).pop().trim();
    return s.split(",")[0].split(";")[0].trim();
  }
  function nomeDaTarefa(tarefa) {
    return String(tarefa || "").split(",")[0].split(";")[0].trim();
  }
  function linha(os, dia, turno, tarefa, tipo, codigo) {
    os = String(os).trim(); turno = turno || "";
    var cod = String(codigo || "").trim();
    function noAtivo(nome) { return cod ? (nome + " @ " + cod) : nome; }
    if (dia === "não") return os + "; não";
    // tirar só ESTA tarefa da semana (15/10/2026): o "sem:" do motor e do robô, com o nome até a 1ª vírgula
    if (dia === "sem") { var n = nomeDaTarefa(tarefa); return n ? (os + "; sem: " + noAtivo(n)) : null; }
    if (!tarefa) return turno ? (os + "; " + dia + "; ; " + turno) : (os + "; " + dia);
    var sig = sigla(tipo), partes;
    if (sig) {
      var ch = chaveDaTarefa(tarefa);
      partes = [os, dia, sig, turno, ch ? ("só: " + noAtivo(ch)) : ""];
    } else {
      var nome = nomeDaTarefa(tarefa);
      if (!nome) return null;
      partes = [os, dia, noAtivo(nome), turno];
    }
    return partes.filter(function (v, i) { return i < 3 || v; }).join("; ");
  }

  // ── a subtarefa no "O que" da janela (19/10/2026) ──
  // irmas = oss[os]: [{t, pend, n, cods: [[código, linhas], ...]}]. Cada opção é [tarefa, código]: código "" = a tarefa
  // em todos os ativos; ["", ""] = a OS inteira. O padrão é a subtarefa do cartão aberto.
  function cods(x) { return (x.cods && x.cods.length) ? x.cods : [["", x.n || 1]]; }
  function contarSub(irmas) { return irmas.reduce(function (s, x) { return s + cods(x).length; }, 0); }
  function curto(t) { return t.length > 60 ? t.slice(0, 60) + "…" : t; }
  function opcoesAlvo(irmas, t) {
    var ops = [];
    irmas.forEach(function (x) {
      var cs = cods(x);
      // o ativo na frente: no celular o fim do rótulo some, e é o código que separa uma subtarefa da outra
      if (cs.length > 1) ops.push({v: [x.t, ""], rotulo: "Em todos os " + cs.length + " ativos · " + curto(x.t)});
      cs.forEach(function (c) {
        ops.push({v: [x.t, c[0]], rotulo: (c[0] ? c[0] + " · " : "") + curto(x.t) + (x.pend ? " (pendente)" : "")});
      });
    });
    var sel = -1;
    ops.forEach(function (o, i) { if (sel < 0 && o.v[0] === t.t && o.v[1] === (t.cod || "")) sel = i; });
    ops.forEach(function (o, i) { if (sel < 0 && o.v[0] === t.t) sel = i; });
    if (sel < 0) sel = 0;
    var n = contarSub(irmas);
    ops.unshift({v: ["", ""], rotulo: "a OS inteira (" + n + (n === 1 ? " tarefa" : " tarefas") + ")"});
    ops[sel + 1].sel = true;
    return ops;
  }
  // a confirmação do "Tirar da semana" de uma tarefa: o que sai e o que fica
  function textoTirar(irmas, os, alvo, cod) {
    var x = irmas.filter(function (i) { return i.t === alvo; })[0] || {t: alvo, cods: [[cod || "", 1]]};
    var cs = cods(x), sai, msg;
    if (cod) {
      var c = cs.filter(function (k) { return k[0] === cod; })[0] || [cod, 1];
      sai = 1;
      msg = "Tirar da programação desta semana só a tarefa\n“" + alvo + "”\nno ativo " + cod + " (OS " + os + ")?" +
        (c[1] > 1 ? "\n\nEla está em " + c[1] + " blocos da semana: saem todos." : "");
    } else {
      // a tarefa em todos os ativos: o robô e o motor acham pelo NOME (contém a palavra), e as de nome parecido vão junto
      var chave = nomeDaTarefa(alvo).toLowerCase();
      var junto = irmas.filter(function (i) { return i.t !== alvo && i.t.toLowerCase().indexOf(chave) >= 0; });
      sai = cs.length + contarSub(junto);
      msg = "Tirar da programação desta semana a tarefa\n“" + alvo + "”\n" +
        (cs.length > 1 ? "em todos os " + cs.length + " ativos " : "") + "da OS " + os + "?" +
        (junto.length ? "\n\nSaem junto as de nome parecido: " + junto.map(function (i) { return "“" + i.t + "”"; }).join(", ") + "." : "");
    }
    var fica = contarSub(irmas) - sai;
    return msg + "\n\n" + (fica <= 0 ? "Com isso, nenhuma tarefa da OS fica na semana." : fica === 1
      ? "A outra tarefa da OS continua na semana." : "As outras " + fica + " tarefas da OS continuam na semana.");
  }

  // Arrastar o cartão para outro dia (Levi, 30/11/2026: "a pessoa arrasta, já vai preencher o dia e a pessoa só
  // preenche o turno"). Pura para o node provar; o motor e o robô só entendem segunda a sexta, então fim de semana avisa.
  // `soConsulta` (revisão final de 30/11/2026): a semana sem destino de reprogramação (`D.destino` vazio, a que já
  // acabou) não tem o bloco Reprogramar na janela; soltar abria a janela calada, sem o dia. Agora avisa e não abre.
  function diaDoArrasto(diaOrigem, diaDestino, diasValidos, soConsulta) {
    if (diaDestino === diaOrigem) return { dia: null, aviso: "" };
    if (soConsulta) return { dia: null, aviso: "Esta semana é só para consulta: reprogramar não vale aqui." };
    if (diasValidos.indexOf(diaDestino) < 0)
      return { dia: null, aviso: "Reprogramar só para dia útil: o motor e o robô do PCM entendem de segunda a sexta." };
    return { dia: diaDestino, aviso: "" };
  }

  // Os itens da janela: a lista de sempre (o Quadro do PCM, `D.itens`) ou em colunas (a página leve da Minha equipe,
  // 11/12/2026; Levi: a página do responsável de mais usinas tinha ido a 1,8 MB, 377 KB só deste JSON): `campos` (o nome
  // de cada campo uma vez só), `linhas` (o valor de cada campo na ordem deles; null = o item não tem) e `dic` (os textos
  // que se repetem; nos campos de `dic_campos`, o número é a posição no `dic`). A linha null vira {}. É o
  // `minha_equipe.itens_de` do servidor: o teste roda os dois. Pura, para o node.
  function itensDe(D) {
    if (!D || !D.campos) return (D && D.itens) || [];
    var dic = D.dic || [], comDic = {};
    (D.dic_campos || []).forEach(function (c) { comDic[c] = true; });
    return (D.linhas || []).map(function (l) {
      var x = {};
      (l || []).forEach(function (v, j) {
        if (v === null || v === undefined) return;
        var c = D.campos[j];
        x[c] = comDic[c] && typeof v === "number" ? dic[v] : v;
      });
      return x;
    });
  }

  raiz.QuadroLinha = { linha: linha, diaDoArrasto: diaDoArrasto, sigla: sigla, chaveDaTarefa: chaveDaTarefa, nomeDaTarefa: nomeDaTarefa,
                       opcoesAlvo: opcoesAlvo, textoTirar: textoTirar, itensDe: itensDe };
  if (typeof document === "undefined") return;          // no node (o teste), só a linha

  var no = document.getElementById("q-dados");
  if (!no) return;
  var D = JSON.parse(no.textContent);
  var ITENS = itensDe(D);
  var OSS = D.oss || {};          // as tarefas de cada OS com mais de uma (agenda e pendentes), uma vez por OS
  var CHAVE = "nexus.pcm.reprog." + D.semana + (D.rodada ? ("." + D.rodada) : "");
  var FILA = [];
  try { FILA = JSON.parse(localStorage.getItem(CHAVE) || "[]") || []; } catch (e) { FILA = []; }
  if (D.feito) { FILA = []; salvar(); }               // gravou: a fila desta semana já foi

  function salvar() { try { localStorage.setItem(CHAVE, JSON.stringify(FILA)); } catch (e) { /* sem armazenamento */ } }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }
  function idx(os, tarefa, codigo) {
    for (var i = 0; i < FILA.length; i++) {
      var x = FILA[i];
      if (x.os === String(os) && x.tarefa === (tarefa || "") && (x.codigo || "") === (codigo || "")) return i;
    }
    return -1;
  }
  function tipoDe(os, tarefa) {
    var irmas = OSS[String(os)] || [];
    for (var j = 0; j < irmas.length; j++) if (irmas[j].t === tarefa) return irmas[j].tp;
    for (var i = 0; i < ITENS.length; i++) if (ITENS[i].os === String(os) && ITENS[i].t === tarefa) return ITENS[i].tp;
    return "";
  }
  function linhaDoItem(r) { return linha(r.os, r.dia, r.turno, r.tarefa, r.tipo, r.codigo); }
  function aviso(msg) {
    var a = document.getElementById("q-aviso");
    if (!a) return;
    // com uma janela aberta, o aviso vai dentro dela: atrás do <dialog> modal ninguém o lê
    var js = document.querySelectorAll("dialog[open]");
    (js.length ? js[js.length - 1] : document.body).appendChild(a);
    a.textContent = msg; a.hidden = false;
    clearTimeout(aviso._t); aviso._t = setTimeout(function () { a.hidden = true; }, 4000);
  }

  // A mesma tarefa (no mesmo ativo) duas vezes na fila: vale a última. "OS; não" é a OS inteira (a gramática não filtra
  // tarefa no "não"); dia "sem" tira só a tarefa. `codigo` = o ativo da subtarefa ("" = a tarefa em todos os ativos).
  function inserir(os, tarefa, dia, turno, codigo, tipo) {
    if (!dia) { aviso("Escolha o dia primeiro."); return null; }
    var r = { os: String(os), tarefa: dia === "não" ? "" : (tarefa || ""), tipo: "", dia: dia,
              turno: (dia === "não" || dia === "sem") ? "" : (turno || "") };
    r.codigo = r.tarefa ? String(codigo || "") : "";
    r.tipo = r.tarefa ? (tipo || tipoDe(os, r.tarefa)) : "";
    if (linhaDoItem(r) === null) { aviso("Esta tarefa não tem nome que o motor reconheça: reprograme a OS inteira."); return null; }
    var i = idx(r.os, r.tarefa, r.codigo);
    if (i >= 0) FILA.splice(i, 1);
    // a OS inteira (fora ou num dia) apaga o que a fila tinha por tarefa dela, como a mescla do servidor (quadro.mesclar);
    // a tarefa em todos os ativos apaga as subtarefas dela
    if (!r.tarefa) FILA = FILA.filter(function (x) { return !(x.os === r.os && x.tarefa); });
    else if (!r.codigo) FILA = FILA.filter(function (x) { return !(x.os === r.os && x.tarefa === r.tarefa && x.codigo); });
    FILA.push(r); salvar(); pintarFila(); marcar();
    return r;
  }

  // ── a fila (barra no pé da página) ──────────────────────────────────────────────────────────────────────
  var dock = document.getElementById("q-fila");
  // a visão Por cluster (01/01/2027, pcm-quadro-cluster.js) se pendura aqui: redesenha quando a fila muda e traz a ordem
  // do dia, que vai no mesmo Gravar ({n, valor, limpar}). Na visão Semana e na Minha equipe é null e nada muda
  var LIGADA = null;
  function pintarFila() {
    if (!dock) return;
    var n = FILA.length, o = LIGADA ? LIGADA.n() : 0;
    dock.hidden = !n && !o;
    var daOrdem = o ? "a ordem de " + o + (o === 1 ? " turno" : " turnos") : "";
    dock.querySelector("[data-fila-n]").textContent = !n && o ? "A" + daOrdem.slice(1) + " na fila"
      : n + (n === 1 ? " reprogramação" : " reprogramações") + (o ? " e " + daOrdem : "") + " na fila";
    var campoO = dock.querySelector("input[name=ordem]");
    if (campoO && LIGADA) campoO.value = LIGADA.valor();
    dock.querySelector("[data-fila-linhas]").textContent = FILA.map(linhaDoItem).join("\n");
    var campo = dock.querySelector("input[name=itens]");
    if (campo) campo.value = JSON.stringify(FILA.map(function (r) {
      return { os: r.os, tarefa: r.tarefa, codigo: r.codigo || "", dia: r.dia, turno: r.turno };
    }));
    var st = document.getElementById("q-det-fila");
    if (st) st.innerHTML = n ? ("<b>" + n + "</b> na fila") : "A fila está vazia.";
    if (LIGADA) LIGADA.mudou();
  }
  function marcar() {
    var na = {};
    FILA.forEach(function (r) { na[r.os] = true; });
    document.querySelectorAll("[data-os]").forEach(function (el) {
      el.classList.toggle("q-na-fila", !!na[el.getAttribute("data-os")]);
    });
  }
  if (dock) {
    dock.querySelector("[data-fila-ver]").addEventListener("click", function () {
      var aberta = dock.classList.toggle("q-fila--aberta");
      this.textContent = aberta ? "Ocultar linhas" : "Ver linhas";
      this.setAttribute("aria-expanded", aberta ? "true" : "false");
    });
    dock.querySelector("[data-fila-copiar]").addEventListener("click", function () {
      var txt = FILA.map(linhaDoItem).join("\n");
      if (!txt) return;
      var ok = function () { aviso(FILA.length + (FILA.length === 1 ? " linha copiada." : " linhas copiadas.")); };
      var reserva = function () {
        var ta = document.createElement("textarea");
        ta.value = txt; ta.style.cssText = "position:fixed;opacity:0";
        document.body.appendChild(ta); ta.select();
        try { document.execCommand("copy"); ok(); } catch (e) { aviso("Selecione e copie as linhas da fila."); }
        document.body.removeChild(ta);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(txt).then(ok, reserva);
      else reserva();
    });
    dock.querySelector("[data-fila-limpar]").addEventListener("click", function () {
      var o = LIGADA ? LIGADA.n() : 0;
      if (!FILA.length && !o || !confirm(o ? "Limpar tudo o que está na fila?" : "Limpar as " + FILA.length + " reprogramações da fila?")) return;
      if (LIGADA) LIGADA.limpar();
      FILA = []; salvar(); pintarFila(); marcar();
    });
  }

  // ── a janela da OS ──────────────────────────────────────────────────────────────────────────────────────
  var dlg = document.getElementById("q-det");
  var abriu = null;
  function dl(rot, val) {
    return (val === null || val === undefined || val === "" || val === 0) ? "" :
      "<div class=\"q-dl\"><dt>" + esc(rot) + "</dt><dd>" + esc(val) + "</dd></div>";
  }
  function chipEstado(st) {
    var c = { "Finalizada": "feita", "Em progresso": "andamento", "Pausada": "pausada" }[st] || "nao";
    return "<span class=\"q-st q-st--" + c + "\">" + esc(st) + "</span>";
  }
  function trajetoria(t) {
    if (!t.tl || t.tl.length < 2)
      return "<p class=\"q-vazio\">Primeira semana desta tarefa no período guardado" +
        (t.rol > 1 ? " — mas o campo de vezes diz " + t.rol + "ª semana na fila." : ".") + "</p>";
    var ult = t.tl[t.tl.length - 1], antes = (ult.v || 0) - t.tl.length;
    return "<ol class=\"q-tl\">" + t.tl.map(function (e) {
      return "<li class=\"" + (e.ativa ? "q-tl--ativa" : "") + "\"><span class=\"q-tl-w\">" + esc(e.w) + "</span>" +
        "<span>" + esc(e.d || "—") + "</span>" + (e.ini ? "<span class=\"gc-dado\">" + esc(e.ini) +
        (e.fim ? "–" + esc(e.fim) : "") + "</span>" : "") + chipEstado(e.st) +
        (e.ativa ? "<span class=\"q-tl-meta\">esta semana</span>" : "") + "</li>";
    }).join("") + "</ol>" + (antes > 0 ? "<p class=\"q-nota\">Antes disso rolou mais <b>" + antes + "</b> " +
      (antes === 1 ? "semana" : "semanas") + ": o campo de vezes marca " + ult.v + "ª, e o arquivo guarda " +
      t.tl.length + ".</p>" : "");
  }
  function opcoesDia(vazio) {
    return "<option value=\"\">" + vazio + "</option>" + D.dias.map(function (d) {
      return "<option value=\"" + d[0] + "\">" + esc(d[1]) + "</option>";
    }).join("");
  }
  function opcoesTurno() {
    return "<option value=\"\">turno do motor</option>" + D.turnos.map(function (t) {
      return "<option value=\"" + t + "\">" + esc(t) + "</option>";
    }).join("");
  }
  function blocoReprogramar(t) {
    if (!D.destino) return "";
    var irmas = OSS[t.os] || [];
    // o "O que" (19/10/2026): a subtarefa do cartão por padrão, a tarefa em todos os ativos ou a OS inteira
    var alvo = contarSub(irmas) > 1
      ? "<label class=\"q-campo\"><span>O que</span><select class=\"gc-campo\" data-rp-alvo>" +
        opcoesAlvo(irmas, t).map(function (o) {
          return "<option value=\"" + esc(JSON.stringify(o.v)) + "\"" + (o.sel ? " selected" : "") + ">" +
            esc(o.rotulo) + "</option>";
        }).join("") + "</select></label>"
      : "<input type=\"hidden\" data-rp-alvo value=\"" + esc(JSON.stringify([t.t, t.cod || ""])) + "\"><p class=\"q-rp-alvo\">" +
        esc(t.t) + (t.cod ? " · " + esc(t.cod) : "") + "</p>";
    return "<h3>Reprogramar</h3><div class=\"q-rp\">" + alvo +
      "<div class=\"q-rp-linha\"><label class=\"q-campo\"><span>Dia</span><select class=\"gc-campo\" data-rp-dia>" +
      opcoesDia("escolha…") + "</select></label><label class=\"q-campo\"><span>Turno</span><select class=\"gc-campo\" " +
      "data-rp-turno>" + opcoesTurno() + "</select></label></div>" +
      "<div class=\"q-rp-acoes\"><button type=\"button\" class=\"gc-btn gc-btn--ui gc-btn--primario\" data-rp-inserir>" +
      "<i class=\"ph ph-plus\"></i> Inserir na fila</button><button type=\"button\" class=\"gc-btn gc-btn--ui " +
      "gc-btn--contorno q-rp-tirar\" data-rp-tirar><i class=\"ph ph-x\"></i> Tirar da semana</button></div>" +
      "<p class=\"q-rp-st\" id=\"q-det-fila\"></p><p class=\"q-rp-linha-txt\" data-rp-txt hidden></p></div>";
  }
  // ── o motivo da tarefa (16/10/2026, nexus/pcm/motivos.py): um por tarefa; o que "tira da programação" é âmbar ──
  var MOTIVOS = D.motivos || [];          // [[id, nome, tira]] do cadastro
  function selo(nome, tira) {
    return "<span class=\"q-mp" + (tira ? " q-mp--tira" : "") + "\"><i class=\"ph ph-" + (tira ? "prohibit" : "tag") +
      "\"></i>" + esc(nome) + "</span>";
  }
  function blocoMotivo(t) {
    var mp = t.mp, pode = D.pode_marcar && MOTIVOS.length;
    if (!mp && !pode) return "";
    // Levi, 18/10/2026: o título é a pergunta que o motivo responde, e a tarefa sem motivo não diz "Sem motivo."
    var h = "<h3>Técnico não consegue fazer?</h3>";
    if (mp) {
      h += "<p class=\"q-mp-atual\">" + selo(mp.n, mp.tira) + "<span>desde " + esc(mp.desde) +
        (mp.quem ? " · " + esc(mp.quem) : "") + (mp.app ? " (App)" : "") + "</span></p>" +
        (mp.obs ? "<p class=\"q-rel\">" + esc(mp.obs) + "</p>" : "") +
        "<p class=\"q-nota\">" + (mp.tira ? "Este motivo tira a tarefa da programação." : "A tarefa continua na programação.") +
        (mp.geral ? " Marcado pelo número da OS: vale para esta tarefa em todos os ativos da OS." : "") + "</p>";
    }
    if (!pode) return mp ? h : "";
    return h + "<div class=\"q-rp q-mp-form\"><label class=\"q-campo\"><span>Motivo</span><select class=\"gc-campo\" " +
      "data-mp-sel><option value=\"\">escolha…</option>" + MOTIVOS.map(function (m) {
        // só o nome, como no Fora da programação (18/10/2026): a cor do campo e a linha de baixo dizem se tira
        return "<option value=\"" + m[0] + "\" data-tira=\"" + (m[2] ? 1 : 0) + "\"" +
          (mp && mp.id === m[0] ? " selected" : "") + ">" + esc(m[1]) + "</option>";
      }).join("") + "</select></label><p class=\"q-mp-dica\" data-mp-tira hidden>Tira a tarefa da programação.</p>" +
      "<label class=\"q-campo\"><span>Observação (opcional)</span><textarea class=\"gc-campo\" " +
      "data-mp-obs rows=\"2\" maxlength=\"500\">" + esc(mp ? mp.obs : "") + "</textarea></label><div class=\"q-rp-acoes\">" +
      "<button type=\"button\" class=\"gc-btn gc-btn--ui gc-btn--primario\" data-mp-salvar><i class=\"ph ph-tag\"></i> " +
      "Salvar motivo</button>" + (mp ? "<button type=\"button\" class=\"gc-btn gc-btn--ui " +
      "gc-btn--contorno\" data-mp-tirar><i class=\"ph ph-x\"></i> Tirar o motivo</button>" : "") + "</div>" +
      "<p class=\"q-nota\" data-mp-msg role=\"status\"" + (t._mpMsg ? "" : " hidden") + ">" + esc(t._mpMsg || "") + "</p></div>";
  }
  // a marca nova vale para as linhas da mesma tarefa: a da OS (sem código), em todos os ativos que não têm marca
  // própria; a do ativo, só nas linhas daquele ativo (a resposta traz a que passou a valer para ele)
  function aplicarMarca(t, j) {
    ITENS.forEach(function (x) {
      if (x.os !== t.os || x.t !== t.t) return;
      if (j.geral) {
        if (x.mp && !x.mp.geral) return;
        if (j.marca) x.mp = j.marca; else delete x.mp;
      } else if ((x.cod || "") === (t.cod || "")) {
        if (j.efetiva) x.mp = j.efetiva; else delete x.mp;
      }
    });
    pintarMotivos();
  }
  function pintarMotivos() {
    document.querySelectorAll("[data-cartao],[data-pend]").forEach(function (el) {
      var i = +(el.getAttribute("data-cartao") || el.getAttribute("data-pend"));
      var slot = el.querySelector("[data-mp-slot]"), mp = ITENS[i] && ITENS[i].mp;
      // o cartão da página leve da Minha equipe (11/12/2026) não leva o selo vazio no HTML: nasce aqui, no mesmo lugar (o
      // fim da linha do tipo), quando a janela marca o motivo. No Quadro do PCM todo cartão já tem o dele
      if (!slot && mp && el.hasAttribute("data-cartao")) {
        var tipo = el.querySelector(".q-c-tipo");
        if (tipo) {
          slot = document.createElement("span");
          slot.className = "q-c-mp"; slot.setAttribute("data-mp-slot", ""); slot.hidden = true;
          tipo.appendChild(slot);
        }
      }
      if (!slot) return;
      slot.hidden = !mp;
      slot.innerHTML = mp ? ((el.hasAttribute("data-pend") ? " · " : "") + selo(mp.n, mp.tira)) : "";
    });
  }
  // A nota da OS no Fracttal (20/10/2026), depois da marca gravada: pela ponte /os/_nexus/pcm/nota, porque o cookie do
  // Fracttal só vai para /os (até 26/10/2026 a marca a escrevia em /t/pcm, sem o login, e nenhuma nota saía). A frase
  // vai para a janela se ela ainda é a da marca; senão, para o aviso do topo.
  function escreverNota(pedido, base, msg) {
    function dizer(txt, login) {
      if (msg && msg.isConnected) {
        msg.innerHTML = esc(base + (txt ? " " + txt : "")) +
          (login ? " <a href=\"" + esc(login) + "\">Entrar pelo Fracttal</a>" : "");
      } else if (txt) aviso(txt);
    }
    fetch(D.url_nota, {method: "POST", credentials: "same-origin", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({pedido: pedido, tela: "quadro"})})
      .then(function (r) {
        return r.json().then(function (j) { return j; },
                             function () { return {nota_txt: "A nota da OS não foi escrita: o Nexus não respondeu (" + r.status + ")."}; });
      })
      .then(function (j) { dizer(j.nota_txt || "A nota da OS não foi escrita.", j.login); })
      .catch(function () { dizer("A nota da OS não foi escrita: o Nexus não respondeu."); });
  }
  function enviarMotivo(i, t, c, tirar) {
    var sel = c.querySelector("[data-mp-sel]"), obs = c.querySelector("[data-mp-obs]");
    var msg = c.querySelector("[data-mp-msg]");
    var escolhido = null;
    MOTIVOS.forEach(function (m) { if (String(m[0]) === sel.value) escolhido = m; });
    if (!tirar && !escolhido) { aviso("Escolha o motivo."); return; }
    if (tirar && !confirm("Tirar o motivo “" + t.mp.n + "” desta tarefa?" + (t.mp.geral ? "\n\nEle foi marcado pelo " +
        "número da OS: sai da tarefa em todos os ativos da OS." : "") + (t.mp.tira ? "\n\nA tarefa volta a ser programada " +
        "na próxima geração da semana." : ""))) return;
    if (!tirar && escolhido[2] && !(t.mp && t.mp.id === escolhido[0]) && !confirm("“" + escolhido[1] + "” tira a tarefa " +
        "da programação.\n\n" + (D.destino === "atual" ? "Na semana em curso, o robô do PCM a tira na próxima rodada (até " +
        "30 minutos)." : "A geração da semana não a programa enquanto o motivo valer.") + " Marcar?")) return;
    c.querySelectorAll("[data-mp-salvar],[data-mp-tirar]").forEach(function (b) { b.disabled = true; });
    msg.hidden = false; msg.textContent = "Gravando…";
    fetch(D.url_motivo, {method: "POST", credentials: "same-origin", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({semana: D.semana, rodada: D.rodada, os: t.os, tarefa: t.t, codigo: t.cod || "",
                            motivo_id: tirar ? "" : sel.value, obs: tirar ? "" : obs.value, tirar: !!tirar})})
      .then(function (r) {
        return r.json().then(function (j) { return {ok: r.ok, j: j}; },
                             function () { return {ok: false, j: {erro: "O Nexus não respondeu (" + r.status + ")."}}; });
      })
      .then(function (x) {
        if (!x.ok || !x.j.ok) {
          msg.textContent = x.j.erro || "Não gravou.";
          c.querySelectorAll("[data-mp-salvar],[data-mp-tirar]").forEach(function (b) { b.disabled = false; });
          return;
        }
        aplicarMarca(t, x.j);
        var base = (x.j.gravou ? x.j.efeito : "Nada mudou.") + (x.j.arquivo && x.j.arquivo.texto ? " " + x.j.arquivo.texto : "");
        t._mpMsg = base + (x.j.nota_pedido ? " Escrevendo a nota da OS no Fracttal…" : "");
        abrir(i, abriu);
        delete t._mpMsg;
        if (x.j.nota_pedido) escreverNota(x.j.nota_pedido, base, dlg.querySelector("[data-mp-msg]"));
      })
      .catch(function () {
        msg.textContent = "O Nexus não respondeu: abra a janela de novo para conferir se gravou.";
        c.querySelectorAll("[data-mp-salvar],[data-mp-tirar]").forEach(function (b) { b.disabled = false; });
      });
  }

  function abrir(i, origem, opcoes) {
    var t = ITENS[i];
    if (!t || !dlg) return;
    abriu = origem || null;
    var c = dlg.querySelector("[data-det-corpo]");
    c.innerHTML =
      "<p class=\"gc-eyebrow\">OS " + esc(t.os) + (t.ss ? " · SS " + esc(t.ss) : "") + "</p>" +
      "<h2 class=\"q-det-titulo\" id=\"q-det-titulo\">" + esc(t.t) + "</h2>" +
      "<div class=\"q-fatos\">" +
      "<div><span>Tipo</span><b><i class=\"q-ponto q-t--" + esc(t.tc) + "\"></i>" + esc(t.tp || "—") + "</b></div>" +
      "<div><span>Situação</span><b>" + (t.pend ? "<span class=\"q-st q-st--nao\">Pendente</span>" : chipEstado(t.st)) + "</b></div>" +
      "<div><span>Criticidade</span><b>" + esc(t.cri || "—") + "</b></div>" +
      "<div><span>Semanas na fila</span><b class=\"" + (t.rol >= 3 ? "q-mal" : "") + "\">" + (t.rol || 1) + "ª semana</b></div>" +
      "<div><span>Reprogramada</span><b class=\"" + (t.rep ? "q-mal" : "") + "\">" + (t.rep ? "Sim" : "Não") + "</b></div></div>" +
      (t.pend && t.mot ? "<p class=\"q-nota\">Não coube na semana: " + esc(t.mot) + "</p>" : "") +
      // a possível repetição com a FAMA (11/11/2026, nexus/pcm/fama_quadro.py): só informação, para o PCM conferir
      (t.frep ? "<p class=\"q-nota q-frep-nota\"><i class=\"ph ph-copy\" aria-hidden=\"true\"></i> A FAMA também tem " +
        "preventiva desta usina nesta semana: confira se não é a mesma manutenção.</p>" : "") +
      "<div class=\"q-lado\"><section><h3>Onde</h3><dl>" + dl("Usina", t.uc) + dl("Cliente", t.cli) +
      dl("Equipe cluster", t.cl) + dl("Código do ativo", t.cod) + "</dl></section>" +
      "<section><h3>Quem</h3><dl>" + dl("Responsável O&M", t.resp) + dl("Responsável da OS", t.ros) + "</dl></section></div>" +
      "<h3>Quando</h3><dl>" + dl("Criada em", t.dcri) + dl("Dia nesta semana", t.d ? (t.d + (t.data ? " (" + t.data + ")" : "")) : "") +
      dl("Data no Fracttal", t.dprog) + dl("Janela", t.ini && t.fim ? t.ini + " – " + t.fim : t.ini) +
      dl("Duração prevista", t.h) + dl("Deslocamento", t.desl ? String(t.desl).replace(".", ",") + " h" : "") +
      dl("Finalizada em", t.dfim) + dl("Rolagem", t.rol_txt) + "</dl>" +
      blocoMotivo(t) +
      blocoReprogramar(t) +
      (t.pend ? "" : "<h3>Trajetória</h3>" + trajetoria(t)) +
      "<h3>Relatório de execução</h3>" + (t.rel ? "<p class=\"q-rel\">" + esc(t.rel) + "</p>"
        : "<p class=\"q-vazio\">Sem relatório registrado.</p>");
    var mpSalvar = c.querySelector("[data-mp-salvar]"), mpTirar = c.querySelector("[data-mp-tirar]");
    var mpSel = c.querySelector("[data-mp-sel]"), mpDica = c.querySelector("[data-mp-tira]");
    if (mpSel) {
      // a cor do motivo escolhido, a mesma do selo: vermelho tira da programação, laranja não tira
      var pintar = function () {
        var op = mpSel.options[mpSel.selectedIndex], tira = op && op.getAttribute("data-tira");
        mpSel.classList.toggle("q-mp-sel--tira", tira === "1");
        mpSel.classList.toggle("q-mp-sel--nao", tira === "0");
        if (mpDica) mpDica.hidden = tira !== "1";
      };
      pintar();
      mpSel.addEventListener("change", pintar);
    }
    if (mpSalvar) mpSalvar.addEventListener("click", function () { enviarMotivo(i, t, c, false); });
    if (mpTirar) mpTirar.addEventListener("click", function () { enviarMotivo(i, t, c, true); });
    // o valor do "O que" é [tarefa, código]; ["", ""] = a OS inteira
    var alvoEscolhido = function () {
      var el = c.querySelector("[data-rp-alvo]");
      try { return JSON.parse(el ? el.value : "") || ["", ""]; } catch (e) { return ["", ""]; }
    };
    var ins = c.querySelector("[data-rp-inserir]");
    if (ins) ins.addEventListener("click", function () {
      var v = alvoEscolhido();
      var r = inserir(t.os, v[0], c.querySelector("[data-rp-dia]").value, c.querySelector("[data-rp-turno]").value, v[1]);
      if (!r) return;
      var txt = c.querySelector("[data-rp-txt]");
      txt.hidden = false;
      txt.innerHTML = "Linha: <code>" + esc(linhaDoItem(r)) + "</code>";
    });
    // "Tirar da semana" vale para o que está no "O que": a tarefa (o padrão é a do cartão) ou a OS inteira. Levi,
    // 15/10/2026: "quando o PCM tenta tirar da semana uma tarefa aparece uma notificação de tirar todas as tarefas da
    // OS, isso não pode acontecer". A OS que só tem esta tarefa na semana sai pelo "não".
    var tir = c.querySelector("[data-rp-tirar]");
    if (tir) tir.addEventListener("click", function () {
      var irmas = OSS[t.os] || [];
      var n = contarSub(irmas);
      var v = n > 1 ? alvoEscolhido() : ["", ""];
      var r;
      if (!v[0]) {
        if (!confirm(n > 1
            ? "Tirar a OS " + t.os + " INTEIRA da programação desta semana?\n\nSaem as " + n + " tarefas dela."
            : "Tirar da programação desta semana a OS " + t.os + "?\n\nEla só tem esta tarefa na semana.")) return;
        r = inserir(t.os, "", "não", "");
        if (r) { aviso("A OS " + t.os + " sai da semana · " + FILA.length + " na fila"); fechar(); }
        return;
      }
      // a subtarefa sai sozinha (19/10/2026); a tarefa em todos os ativos sai pelo nome, e o aviso diz o que vai junto
      if (!confirm(textoTirar(irmas, t.os, v[0], v[1]))) return;
      r = inserir(t.os, v[0], "sem", "", v[1]);
      if (r) { aviso("A tarefa sai da semana (OS " + t.os + ") · " + FILA.length + " na fila"); fechar(); }
    });
    pintarFila();
    if (!dlg.open) dlg.showModal();
    // veio de um arrasto: o dia já está escolhido e só falta o turno (Levi, 30/11/2026)
    var selDia = opcoes && opcoes.dia ? dlg.querySelector("[data-rp-dia]") : null;
    var selTurno = selDia ? dlg.querySelector("[data-rp-turno]") : null;
    if (selDia && selTurno) { selDia.value = opcoes.dia; selTurno.focus(); }
    else dlg.querySelector("[data-det-fechar]").focus();
  }
  function fechar() {
    if (dlg && dlg.open) dlg.close();
  }
  if (dlg) {
    dlg.addEventListener("close", function () { if (abriu && document.contains(abriu)) abriu.focus(); abriu = null; });
    dlg.querySelector("[data-det-fechar]").addEventListener("click", fechar);
    // o <dialog> não tem margem interna: o clique que cai nele mesmo (e não no corpo) foi no véu
    dlg.addEventListener("click", function (e) { if (e.target === dlg) fechar(); });
  }
  document.querySelectorAll("[data-cartao]").forEach(function (el) {
    var i = +el.getAttribute("data-cartao");
    el.addEventListener("click", function () { abrir(i, el); });
    el.addEventListener("keydown", function (e) {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); abrir(i, el); }
    });
    // arrastar para outra coluna abre o Reprogramar com o dia (os cartões FAMA não têm draggable nem data-cartao)
    el.addEventListener("dragstart", function (e) {
      var col = el.closest ? el.closest("[data-dia]") : null;
      arrastando = { i: i, dia: col ? col.getAttribute("data-dia") : "" };
      if (e.dataTransfer) { e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", String(i)); }
    });
    el.addEventListener("dragend", fimDoArrasto);
  });
  var arrastando = null;
  function fimDoArrasto() {
    arrastando = null;
    document.querySelectorAll(".q-col--alvo").forEach(function (c) { c.classList.remove("q-col--alvo"); });
  }
  var DIAS_UTEIS = (D.dias || []).map(function (d) { return d[0]; });
  document.querySelectorAll(".q-col[data-dia]").forEach(function (col) {
    col.addEventListener("dragover", function (e) {
      if (!arrastando) return;
      e.preventDefault();
      col.classList.add("q-col--alvo");
    });
    col.addEventListener("dragleave", function (e) {
      if (e.relatedTarget && col.contains(e.relatedTarget)) return;   // ainda dentro da coluna (filhos disparam o leave)
      col.classList.remove("q-col--alvo");
    });
    col.addEventListener("drop", function (e) {
      col.classList.remove("q-col--alvo");
      if (!arrastando) return;
      e.preventDefault();
      var a = arrastando, r = diaDoArrasto(a.dia, col.getAttribute("data-dia"), DIAS_UTEIS, !D.destino);
      arrastando = null;
      if (r.aviso) aviso(r.aviso);
      else if (r.dia && a.pend) inserirPend(ITENS[a.i], r.dia, "", a.el);
      else if (r.dia) abrir(a.i, document.querySelector("[data-cartao=\"" + a.i + "\"]"), { dia: r.dia });
    });
  });

  // ── as pendentes: dia e turno na própria linha, e "todas" por usina ────────────────────────────────────────
  // Os controles vêm dos <template> da página, clonados aqui (repetidos no HTML pesavam 1,8 MB na W41).
  var tplPend = document.getElementById("q-tpl-pend"), tplLote = document.getElementById("q-tpl-lote");
  // a pendente na fila com o dia e o turno ("" = o turno do motor), o mesmo aviso do Inserir e do soltar num dia
  function inserirPend(t, dia, turno, el) {
    if (!t) return null;
    var r = inserir(t.os, t.t, dia, turno, t.cod);
    if (!r) return null;
    aviso("OS " + t.os + " → " + r.dia + (r.turno ? " (" + r.turno + ")" : "") + " · " + FILA.length + " na fila");
    // o dia solto fica no controle do cartão: quem abrir o "Incluir na semana" vê o dia e escolhe o turno
    var sd = el && el.querySelector("[data-pend-dia]");
    if (sd) sd.value = r.dia;
    return r;
  }
  function ligarPend(el) {
    var t = ITENS[+el.getAttribute("data-pend")];
    // O cartão cinza do "Não couberam na semana" da Minha equipe (Levi, 01/12/2026: "se o supervisor quiser, ele
    // consegue incluir na semana") se arrasta para um dia como o cartão do kanban; ao soltar entra na fila com o dia e o
    // turno do motor (o `inserir` aceita sem turno: é o "turno do motor" do controle). Só ele tem draggable: a linha da
    // pendente do Quadro do PCM não tem, e lá nada muda.
    if (t && el.getAttribute("draggable") === "true") {
      el.addEventListener("dragstart", function (e) {
        arrastando = { i: +el.getAttribute("data-pend"), dia: "", pend: true, el: el };
        if (e.dataTransfer) { e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", t.os); }
      });
      el.addEventListener("dragend", fimDoArrasto);
    }
    // o nome da pendente abre a janela da OS (o motivo também se marca na pendente; 16/10/2026)
    var nome = el.querySelector("[data-abrir]");
    if (nome && t) {
      var abreP = function () { abrir(+el.getAttribute("data-pend"), nome); };
      nome.addEventListener("click", abreP);
      nome.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); abreP(); } });
    }
    var ctr = el.querySelector(".q-pend-ctr");
    if (!t || !ctr || !tplPend) return;
    ctr.appendChild(tplPend.content.cloneNode(true));
    var bt = ctr.querySelector("[data-pend-inserir]");
    bt.addEventListener("click", function () {
      inserirPend(t, el.querySelector("[data-pend-dia]").value, el.querySelector("[data-pend-turno]").value);
    });
  }
  document.querySelectorAll("[data-pend]").forEach(ligarPend);
  document.querySelectorAll("[data-lote]").forEach(function (el) {
    if (!tplLote) return;
    el.appendChild(tplLote.content.cloneNode(true));
    var bt = el.querySelector("[data-lote-inserir]");
    bt.textContent = "Inserir todas (" + el.getAttribute("data-lote") + ")";
    bt.addEventListener("click", function () {
      var dia = el.querySelector("[data-lote-dia]").value, tur = el.querySelector("[data-lote-turno]").value;
      if (!dia) { aviso("Escolha o dia primeiro."); return; }
      var n = 0;
      el.closest("[data-usina]").querySelectorAll("[data-pend]").forEach(function (p) {
        var t = ITENS[+p.getAttribute("data-pend")];
        if (t && inserir(t.os, t.t, dia, tur, t.cod)) n++;
      });
      aviso(n + (n === 1 ? " tarefa inserida" : " tarefas inseridas") + " · " + FILA.length + " na fila");
    });
  });

  // A página leve da Minha equipe (11/12/2026): os cartões do "Não couberam" chegam depois, no pedaço, com os itens da
  // janela deles (`pacote`: `idx`, os números que o servidor deu a eles; `itens`, em colunas; `oss`, as tarefas das OS
  // deles). Os itens entram no fim da lista (o número do pedaço pode ser o de um cartão da página, se a semana mudou entre
  // os dois pedidos: o cartão passa a apontar o número novo) e os cartões se ligam como os da página. No Quadro do PCM
  // ninguém chama.
  raiz.QuadroPagina = {
    item: function (i) { return ITENS[i]; },
    dados: D,
    aviso: aviso,
    inserir: inserir,
    fila: function () { return FILA.slice(); },
    remover: function (linhas) {
      FILA = FILA.filter(function (x) { return linhas.indexOf(x) < 0; });
      salvar(); pintarFila(); marcar();
    },
    ligar: function (o) { LIGADA = o; pintarFila(); },
    // a janela da OS na visão Por cluster: os itens dela não vão na página, vêm no primeiro clique (`telas.quadro_os`)
    abrirOs: function (os, tarefa, codigo, origem) {
      function achar() {
        var k = -1;
        ITENS.forEach(function (x, i) {
          if (x.os !== String(os)) return;
          if (k < 0 || (x.t === tarefa && (x.cod || "") === (codigo || ""))) k = i;
        });
        return k;
      }
      var i = achar();
      if (i >= 0) { abrir(i, origem); return; }
      fetch(D.url_os + "&os=" + encodeURIComponent(os), { credentials: "same-origin" })
        .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
        .then(function (j) {
          j.itens.forEach(function (x) { ITENS.push(x); });
          Object.keys(j.oss).forEach(function (o) { OSS[o] = j.oss[o]; });
          abrir(achar(), origem);
        })
        .catch(function () { aviso("A OS " + os + " não abriu agora: tente de novo."); });
    },
    ligarPendentes: function (de, pacote) {
      if (!de || !pacote) return;
      var novos = itensDe(pacote.itens), mapa = {};
      (pacote.idx || []).forEach(function (i, k) { mapa[i] = ITENS.length; ITENS.push(novos[k] || {}); });
      Object.keys(pacote.oss || {}).forEach(function (o) { OSS[o] = pacote.oss[o]; });
      de.querySelectorAll("[data-pend]").forEach(function (el) {
        var g = mapa[el.getAttribute("data-pend")];
        if (g === undefined) return;            // sem o item, o cartão fica só à vista (não abre a janela de outro)
        el.setAttribute("data-pend", String(g));
        ligarPend(el);
      });
      marcar();
    }
  };

  pintarFila();
  marcar();
})(typeof window !== "undefined" ? window : globalThis);
