"""Comando › Contratos: o contrato em Markdown e a Nexus IA dos contratos (30/11/2026).

Levi, 30/11/2026: "eu quero que cada contrato vire um markdown. [...] um chat para o gestor de contrato, o CEO, fazer
perguntas para IA. E aí vai ser respondido de acordo com o contrato. E aí já vai dizer, ó, tá aqui no contrato. E aí vai
encaminhar". Das decisões: os valores em reais vão à IA; quem usa é o administrador (o CEO entra como administrador) e o
setor Supervisor de Contrato; a tela é um chat no canto inferior direito da página dos Contratos, "estilo os bancos", com
um robô e a barra lateral.

- `/contratos/<cliente>/contrato.md`: o contrato em Markdown (`nexus/contratos/dossie_contrato.py`), montado na hora do
  estado do Comando › Contratos; com os nomes das pessoas (é a pessoa que baixa, dentro do Nexus). `todos` = a carteira.
- `/contratos/ia?cliente=`: a caixa da Nexus IA (o mesmo `comando/_ia.html` do prontuário e da carteira), como pedaço
  de página para a barra lateral.
- `/contratos/ia/c/<cliente>/perguntar` e `/demanda`: a pergunta (o Markdown SEM os nomes das pessoas, com as instruções
  dos contratos) e a ação de outro setor mandada como demanda (a Nova demanda de sempre, `demandas.abrir`).
A pergunta com "todos" que cita UM cliente pelo nome vai ao contrato dele (`cliente_da_pergunta`): "qual o SLA da
Athon?" precisa das regras, que o resumo da carteira não tem.

**Só o Claude responde** (`_modelos_pagos`): a Nexus IA das usinas cai nas IAs grátis quando o Claude falha ou o teto do
mês estoura, e no plano grátis o provedor pode usar o que recebe para melhorar os produtos dele. Contrato (valores,
cláusulas, multas) é dado de cliente: sem o Claude, a pergunta é recusada com o motivo, e nada vai a uma IA grátis.
"""
from __future__ import annotations

import logging
import time
from urllib.parse import quote

from flask import abort, current_app, jsonify, render_template, request, session

from ...auth.origem import de_outro_site as _de_outro_site
from ...contratos import dossie_contrato as DC
from . import bp
from .contratos_tela import _so_interno

_log = logging.getLogger("nexus.comando.contratos_ia")
TODOS = "todos"
COPIA_S = 60                     # o estado dos contratos muda pela tela; um minuto poupa a releitura a cada pergunta
SETOR_DO_CHAT = "supervisor de contrato"
_COPIA: dict = {}


def pode_o_chat() -> bool:
    """O chat e o Markdown: o administrador e o setor Supervisor de Contrato (Levi, 30/11/2026: "Administradores e
    supervisores de contrato"). A conta do cliente e o Modo cliente nunca (o `_so_interno` barra antes)."""
    from ...auth import setor_telas as ST
    from ...comando.relatorio_kpi import norm
    from ...dados import conexao
    if session.get("admin"):
        return True
    u = session.get("usuario") if isinstance(session.get("usuario"), dict) else {}
    email = str((u or {}).get("email") or "").strip().lower()
    if not email:
        return False
    try:
        st = ST.setor_da_pessoa(current_app.config, email, conexao.base(), conexao.sessao())
    except Exception:            # noqa: BLE001 — sem ler os setores, o chat fica fechado (o resto da tela abre)
        _log.warning("Contratos · IA: não li o setor de quem entrou")
        return False
    return bool(st) and norm(st.get("nome")) == SETOR_DO_CHAT


def _meu_hmac_ou_admin() -> str:
    """Quem fez, para o log: o código da pessoa (HMAC do e-mail) ou "administrador"; nunca o nome nem o e-mail."""
    try:
        from . import _meu_hmac
        return _meu_hmac() or ("administrador" if session.get("admin") else "sem login de pessoa")
    except Exception:            # noqa: BLE001
        return "desconhecido"


def _barrar():
    _so_interno()
    if not pode_o_chat():
        abort(403)


def _visao() -> dict:
    """O `edicao.visao` de agora (a carga + as edições do banco + os pontos do Radar), numa cópia de um minuto. O banco
    fora não vira contrato sem as edições: levanta, e a rota diz."""
    from ...campo import visao
    from ...contratos import edicao as E
    from .contratos_tela import _base, _radar
    agora = time.time()
    if _COPIA.get("vis") is not None and agora - _COPIA.get("t", 0) < COPIA_S:
        return _COPIA["vis"]
    base = _base()
    st = E.aplicar(base, E.abrir(E.ler_banco()))
    vis = E.visao(base, st, visao._agora().date(), [], None, True, radar=_radar())
    _COPIA.update(t=agora, vis=vis)
    return vis


def _clientes(vis: dict) -> list[str]:
    return [c.get("cliente") for c in vis.get("contratos") or [] if c.get("cliente")]


def _prazos(vis: dict) -> list[dict] | None:
    """O prazo de religamento gravado no banco (`dim_prazo_religamento`), com o nome do cliente como está na carteira
    (o banco guarda o nome sem caixa; desde 14/12/2026 a carteira leva o do Registro mestre, e o começo do nome só vale
    de reserva, com o Registro fora). None = não abriu (o Markdown diz "sem leitura")."""
    from ...campo import visao
    from ...comando import relatorio_kpi as RK
    from .paradas_tela import prazos_para_tela
    try:
        regras = RK.regras_do_banco(visao._livro(RK.LIVRO_DEC, RK.ABA_PRAZO))
    except Exception:            # noqa: BLE001
        _log.warning("Contratos · IA: o prazo de religamento não abriu")
        return None
    nomes = {}
    for k in regras:
        cli = k.partition("|")[0]
        nome = next((c for c in _clientes(vis) if RK.norm(c) == cli or RK.norm(c).startswith(cli + " ")), None)
        if nome:
            nomes[cli] = nome
    return prazos_para_tela(regras, nomes)


def _modelos_pagos(cfg) -> list[dict]:
    """Os modelos que a caixa dos contratos oferece: só os da Anthropic (o Claude), nunca uma IA grátis."""
    from ...comando import ia as IA
    return [m for m in IA.disponiveis(cfg) if m.get("provedor") == "anthropic"]


def montar(cliente: str, com_pessoas: bool = False) -> dict:
    """O Markdown do cliente (ou da carteira, com `todos`). Cliente fora da carteira: 404."""
    from ...campo import visao
    vis = _visao()
    hoje = visao._agora().date()
    prazos = _prazos(vis)
    if cliente == TODOS:
        return DC.carteira(vis, hoje, prazos, com_pessoas=com_pessoas)
    if cliente not in _clientes(vis):
        abort(404)
    meus = None if prazos is None else [p for p in prazos if p.get("cliente") == cliente]
    return DC.montar(cliente, vis, hoje, meus, com_pessoas=com_pessoas)


@bp.route("/contratos/<path:cliente>/contrato.md")
def contrato_md(cliente):
    """O contrato em Markdown, para ler ou baixar (`?baixar=1`). Leva os nomes das pessoas: quem baixa é a pessoa, de
    dentro do Nexus. Nunca vai para o repositório: é montado agora."""
    _barrar()
    try:
        d = montar(cliente, com_pessoas=True)
    except Exception as e:       # noqa: BLE001 — a 404 do cliente passa; o banco fora vira 503 com o motivo
        if getattr(e, "code", None) == 404:
            raise
        _log.exception("Contratos · IA: o Markdown não foi montado")
        return current_app.response_class(f"Não montei o contrato agora ({type(e).__name__}).", status=503,
                                          mimetype="text/plain")
    resp = current_app.response_class(d["texto"], mimetype="text/markdown")
    if request.args.get("baixar"):
        from ...campo import visao
        nome = "carteira" if cliente == TODOS else "".join(ch if ch.isalnum() else "-" for ch in cliente).strip("-")
        resp.headers["Content-Disposition"] = (f"attachment; filename=contrato-{nome}-"
                                               f"{visao._agora().date().isoformat()}.md")
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.route("/contratos/ia")
def contratos_ia():
    """A caixa da Nexus IA dos contratos (o pedaço que a barra lateral põe na tela). `?cliente=` escolhe o contrato;
    sem ele, ou fora da carteira, a carteira inteira."""
    from ...comando import ia as IA
    from . import _ia_criar_os, _ia_setores
    _barrar()
    cfg = current_app.config
    try:
        clientes = _clientes(_visao())
    except Exception:            # noqa: BLE001
        _log.exception("Contratos · IA: os contratos não abriram")
        return ('<p class="ia-r-erro" role="status">Não li os contratos agora. Feche e abra de novo em instantes.</p>',
                503)
    cliente = request.args.get("cliente") or TODOS
    if cliente not in clientes:
        cliente = TODOS
    sobre = "sobre todos os contratos (o resumo de cada um)" if cliente == TODOS else f"sobre o contrato da {cliente}"
    pagos = _modelos_pagos(cfg)
    padrao = next((m["id"] for m in pagos if m.get("tem_chave")), "")
    resp = current_app.make_response(render_template(
        "comando/_contratos_ia.html", cliente=cliente, clientes=sorted(clientes, key=str.lower), modelos=pagos, padrao=padrao,
        sugestoes=DC.SUGESTOES_TODOS if cliente == TODOS else DC.SUGESTOES,
        gasto=IA.gasto_do_mes(cfg), teto=IA.teto(cfg), max_pergunta=IA.MAX_PERGUNTA, setores=_ia_setores(),
        criar_os={}, ia_chat=True, ia_base="/t/comando/contratos/ia/c/" + quote(cliente, safe=""), ia_sobre=sobre,
        ia_exemplo="Pergunte sobre o contrato" if cliente != TODOS else "Pergunte sobre a carteira de contratos"))
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.route("/contratos/ia/c/<path:cliente>/perguntar", methods=["POST"])
def contratos_ia_perguntar(cliente):
    """JSON {pergunta, modelos, historico, modo} -> {ok, respostas, dossie_tokens, gasto, teto, cliente}. A resposta vem
    só do Markdown do contrato (sem os nomes das pessoas), com as instruções dos contratos."""
    from ...comando import ia as IA
    from . import _ia_meu_setor, _ia_pensar, _ia_setores, _meu_hmac
    _barrar()
    if _de_outro_site():
        return jsonify(ok=False, erro="Pedido de outro site."), 403
    b = request.get_json(silent=True) or {}
    pergunta = IA.limpar_pergunta(b.get("pergunta"))
    ids = [str(i) for i in (b.get("modelos") or []) if isinstance(i, str)][:10]
    if not pergunta:
        return jsonify(ok=False, erro="Escreva a pergunta."), 400
    if not ids:
        return jsonify(ok=False, erro="Escolha ao menos um modelo."), 400
    try:
        vis = _visao()
        if cliente == TODOS:
            cliente = DC.cliente_da_pergunta(pergunta, _clientes(vis)) or TODOS
        d = montar(cliente)
    except Exception as e:       # noqa: BLE001
        if getattr(e, "code", None) == 404:
            raise
        _log.exception("Contratos · IA: o Markdown não foi montado")
        return jsonify(ok=False, erro=f"Não li os contratos agora ({type(e).__name__}). Tente de novo em instantes."), 503
    cfg = current_app.config
    por_id = {m.id: m for m in IA.modelos(cfg) if m.provedor == "anthropic"}
    escolhidos = [por_id[i] for i in dict.fromkeys(ids) if i in por_id] if IA.chave(cfg, "anthropic") else []
    if not escolhidos:
        return jsonify(ok=False, erro="A Nexus IA dos contratos usa só o Claude, e ele não está ligado neste servidor (Base › "
                                      "Chaves das fontes › IA). Contrato não vai a uma IA grátis."), 503
    if not IA.pago_liberado(cfg):
        return jsonify(ok=False, erro=f"O teto do mês da Nexus IA (US$ {IA.teto(cfg):.2f}) foi atingido. Os contratos não "
                                      "usam as IAs grátis: a pergunta volta no mês que vem ou com o teto maior."), 429
    historico = [h for h in (b.get("historico") or []) if isinstance(h, dict)][-IA.MAX_HISTORICO:]
    setores, meu_setor, pensar = [s["nome"] for s in _ia_setores()], _ia_meu_setor(), _ia_pensar(b)
    respostas = [IA.responder(cfg, m, d["texto"], pergunta, historico, setores, meu_setor, DC.INSTRUCOES, pensar)
                 for m in escolhidos]
    # cada citação vira o botão que abre o contrato à esquerda, na página, com o trecho marcado (01/12/2026)
    indice = DC.indice_de_citacoes(cliente, vis) if cliente != TODOS else []
    for r in respostas:
        if r.get("ok"):
            r["citacoes"] = DC.citacoes(r.get("texto") or "", indice)
            r["cliente"] = cliente
    IA.registrar(cfg, 0, f"[contratos · {cliente}] {pergunta}", respostas, _meu_hmac(), d["tokens_estimados"])
    resp = jsonify(ok=True, respostas=respostas, dossie_tokens=d["tokens_estimados"], gasto=IA.gasto_do_mes(cfg),
                   teto=IA.teto(cfg), relatorios=[], cliente=cliente)
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.route("/contratos/ia/c/<path:cliente>/demanda", methods=["POST"])
def contratos_ia_demanda(cliente):
    """A ação de outro setor da resposta, mandada como demanda: a Nova demanda de sempre (`demandas.abrir`, com todas
    as recusas), sem usina (o contrato não aponta uma usina do cadastro; quem quiser a usina pede pela Caixa)."""
    from ...comando import demandas as DM
    from .demandas_tela import _usuario
    _barrar()
    if _de_outro_site():
        return jsonify(ok=False, erro="Pedido de outro site."), 403
    b = request.get_json(silent=True) or {}
    form = {k: str(b.get(k) or "") for k in ("para_hmac", "para_setor_id", "tema_id", "titulo", "descricao", "novo_id")}
    form.update(os="", usinas=[])
    try:
        d = DM.abrir(form, [], _usuario())
    except DM.Recusada as ex:
        return jsonify(ok=False, erro=f"{ex}. Nada foi enviado."), 400
    except Exception as ex:      # noqa: BLE001 — banco fora: a pessoa sabe que não foi
        _log.exception("Contratos · IA: a demanda não foi gravada")
        return jsonify(ok=False, erro=f"Não consegui gravar agora ({type(ex).__name__}). Nada foi enviado."), 500
    return jsonify(ok=True, demanda_id=d.get("demanda_id"),
                   aviso="Demanda enviada. Ela está em “Que eu pedi”, na Caixa de entrada, e quem recebeu é avisado no sininho.")
