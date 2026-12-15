"""Comando › Contratos › Em análise: as paradas que passaram do prazo de religamento do contrato (28/11/2026).

Levi, 28/11/2026: "conta as horas que passaram do prazo, mas todos esses casos devem ir para análise [...] uma tela para
isso, né? Que é alguém vendo o que aconteceu, a ocorrência ali, a OS em si, e dizendo se aquilo é ou não culpa da grid";
e quem decide: "performance e gestor de contratos, [...] e o supervisor de campo também, os 3 podem fazer".

- **A lista** vem do retrato das paradas (`nexus_paradas · fato_parada_religamento`, gravado de hora em hora pela volta
  do livro dos KPIs, `relatorio_kpi`), com a decisão mais nova de cada uma por cima (`nexus_paradas_decisoes`): a
  decisão vale na hora para a lista, e o número do mês muda na volta seguinte do livro.
- **O que aconteceu**: do COS, a falha, as proteções e o relato da Ronda COS (montado por regra, sem texto livre); da
  planilha de Tickets, a classificação e os comentários gerais que a Performance escreveu. A OS abre o card do Fracttal.
- **A decisão** (`relatorio_conta.DECISOES`; a regra de 14/12/2026): "nao" = não é culpa da Grid (nada conta, como sem
  decisão: o padrão é expurgar), "sim" = é (a parada inteira conta). O "parcial" antigo ainda é aceito e vale como "sim";
  a tela só oferece os dois. A lista é o ALARME: a parada que passou do prazo sai da conta até alguém marcar "sim". A causa é de uma lista fechada
  (`relatorio_kpi.CAUSAS`): a API do banco tem leitura aberta, e o texto livre não vai para ela.
- **Quem decide**: o administrador e quem é dos setores Performance, Supervisor de Contrato e Supervisão Campo
  (`SETORES_QUE_DECIDEM`, pelo nome sem acento). Os outros veem a lista sem os botões; o servidor confere de novo.
"""
from __future__ import annotations

import logging
import time

from flask import abort, jsonify, request, session

from ...auth.origem import de_outro_site as _de_outro_site
from . import bp

_log = logging.getLogger("nexus.comando.paradas")
SETORES_QUE_DECIDEM = ("performance", "supervisor de contrato", "supervisao campo", "supervisao de campo")
COPIA_S = 120
MAX_LISTA = 600
_COPIA: dict = {}


def _norm(x) -> str:
    from ...comando.relatorio_kpi import norm
    return norm(x)


def _pode_decidir() -> bool:
    from flask import current_app

    from ...auth import setor_telas as ST
    from ...dados import conexao
    if session.get("admin"):
        return True
    email = str(((session.get("usuario") or {}) if isinstance(session.get("usuario"), dict) else {}).get("email") or "")
    if not email:
        return False
    try:
        st = ST.setor_da_pessoa(current_app.config, email.strip().lower(), conexao.base(), conexao.sessao())
    except Exception:            # noqa: BLE001 — sem ler os setores, ninguém decide (a lista ainda abre)
        _log.exception("Em análise: os setores não abriram")
        return False
    return bool(st) and _norm(st.get("nome")) in SETORES_QUE_DECIDEM


def _so_interno():
    from ...auth import setor_telas as ST
    if session.get("via") == "cliente" or ST.em_modo_cliente():
        abort(403)


def _fontes() -> dict:
    """O retrato das paradas, as decisões, o cadastro e os textos das fontes, numa cópia de 2 min."""
    from ...campo import visao
    from ...comando import relatorio_kpi as RK
    if _COPIA.get("t") and time.time() - _COPIA["t"] < COPIA_S:
        return _COPIA["d"]
    paradas = visao._livro(RK.LIVRO_PARADAS, RK.ABA_PARADAS)
    base = visao._Base()
    relatos = {}
    for r in visao._livro("nexus_cos_normalizacoes", "fato_normalizacao"):
        relatos[str(r.get("registro") or "")] = {
            "falha": str(r.get("tipo_falha") or "").replace("_", " ").capitalize(),
            "protecoes": str(r.get("protecoes") or ""),
            "relato": " ".join(x for x in (str(r.get("relato_cliente") or ""), str(r.get("relato_continuacao") or "")) if x and x != "None")}
    tickets = {}
    linhas_tk = visao._livro("tickets_performance", "Desligamentos")
    if linhas_tk:
        K = {RK.norm(k): k for k in linhas_tk[0]}
        for r in linhas_tk:
            a = RK.quando(r.get(K.get("inicio da ocorrencia")))
            if not a:
                continue
            os_ = str(r.get(K.get("os")) or "").split(".")[0].strip()
            eq = RK.equipamento_dos_tickets(r.get(K.get("equipamento"))) or "ufv"
            tickets["tk-" + RK._pid(r.get("Usina"), eq, a.isoformat(), os_)] = {
                "falha": str(r.get(K.get("classificacao")) or ""),
                "relato": str(r.get(K.get("comentarios gerais")) or "").strip()}
    d = {"paradas": paradas, "nomes": {uid: str(u.get("nome") or "") for uid, u in base.por_id.items()},
         "relatos": relatos, "tickets": tickets,
         "prazos": prazos_para_tela(RK.regras_do_banco(visao._livro(RK.LIVRO_DEC, RK.ABA_PRAZO)),
                                    {RK.norm(n): n for n in base.nome_cliente.values() if n})}
    _COPIA.update(t=time.time(), d=d)
    return d


def prazos_para_tela(regras: dict, nomes: dict) -> list[dict]:
    """O prazo de cada contrato em texto curto ("acima de 30% da usina: 6 h; o resto: 24 h"), a janela, a cláusula e a
    decisão da gestão, na ordem do cliente."""
    def h(x):
        x = float(x)
        return f"{int(x)} h" if x == int(x) else f"{x:.1f} h".replace(".", ",")
    out = []
    for k, r in sorted(regras.items()):
        cli, _, usina = k.partition("|")
        nv = r.get("niveis") or []
        partes = []
        for i, (corte, horas) in enumerate(nv):
            if len(nv) == 1:
                partes.append(h(horas))
            elif i < len(nv) - 1:
                partes.append(f"acima de {round(corte * 100):g}% da usina: {h(horas)}")
            else:
                partes.append(f"o resto: {h(horas)}")
        if r.get("fds"):
            partes.append(f"no fim de semana, {h(r['fds'])}")
        j = r.get("janela") or [6, 18]
        janela = "24 h corridas" if [float(j[0]), float(j[1])] == [0.0, 24.0] else f"{int(float(j[0])):02d} às {int(float(j[1])):02d} h"
        out.append({"cliente": nomes.get(cli, cli.title()), "usina": usina.title() if usina else "", "prazo": "; ".join(partes),
                    "tipo": r.get("tipo") or "", "janela": janela + (", só dia útil" if r.get("uteis") else ""),
                    "fonte": r.get("fonte") or "", "decisao": r.get("decisao") or ""})
    return out


def _decisoes_de_agora() -> dict:
    from ...comando import relatorio_kpi as RK
    from ...dados import conexao, livros
    return RK.decisoes_do_banco(livros.ler(conexao.base(), conexao.sessao(), RK.LIVRO_DEC, RK.ABA_VALID))


def _num(v):
    from ...comando.relatorio_kpi import num
    return num(v)


def _passou(duracao_min, prazo_min):
    d, p = _num(duracao_min), _num(prazo_min)
    return max(0.0, d - p) if d is not None and p is not None else None


def _h(minutos) -> str:
    try:
        m = int(float(minutos))
    except (TypeError, ValueError):
        return "—"
    return f"{m // 60} h {m % 60:02d}" if m >= 60 else f"{m} min"


@bp.route("/contratos/paradas.json")
def contratos_paradas():
    """`?cliente=&mes=AAAA-MM&todas=1`: as paradas em análise (com `todas`, também as já decididas que passaram do prazo)."""
    from ...comando import relatorio_kpi as RK
    _so_interno()
    cliente, mes, todas = request.args.get("cliente", ""), request.args.get("mes", ""), request.args.get("todas") == "1"
    try:
        f = _fontes()
        decs = _decisoes_de_agora()
    except Exception as e:       # noqa: BLE001 — o banco fora: a tela diz
        _log.exception("Em análise: o banco não abriu")
        return jsonify(ok=False, erro=f"O banco não abriu ({type(e).__name__})"), 503
    itens, clientes, meses = [], set(), set()
    for p in f["paradas"]:
        if str(p.get("situacao") or "") not in ("fora", "aberta"):
            continue
        pid = str(p.get("parada_id") or "")
        d = decs.get(pid)
        decidida = bool(d) or str(p.get("decisao") or "") in ("sim", "nao", "parcial")
        mid = str(p.get("data_id_inicio") or "")[:6]
        mid = f"{mid[:4]}-{mid[4:6]}" if len(mid) == 6 else ""
        clientes.add(str(p.get("cliente") or ""))
        meses.add(mid)
        if (not todas and decidida) or (cliente and str(p.get("cliente") or "") != cliente) or (mes and mid != mes):
            continue
        uid = int(RK.num(p.get("usina_id")) or 0)
        info = (f["relatos"].get(str(p.get("registro_cos") or "")) if p.get("fonte") == "cos" else f["tickets"].get(pid)) or {}
        itens.append({"id": pid, "fonte": "COS" if p.get("fonte") == "cos" else "Planilha de Tickets",
                      "cliente": str(p.get("cliente") or ""), "usina": f["nomes"].get(uid) or str(uid),
                      "equipamento": str(p.get("equipamento") or "").upper() if str(p.get("equipamento") or "") == "ufv"
                      else str(p.get("equipamento") or "").capitalize(),
                      "inicio": str(p.get("inicio") or ""), "fim": str(p.get("fim") or ""), "aberta": str(p.get("aberta")) in ("1", "1.0"),
                      "duracao": _h(p.get("duracao_sol_min")), "prazo": _h(p.get("prazo_min")),
                      "prazo_padrao": str(p.get("regra_padrao")) in ("1", "1.0"), "prazo_fim": str(p.get("prazo_fim") or ""),
                      # o que passou do prazo (o alarme), sem o peso: a duração de sol menos o prazo. Desde 14/12/2026
                      # nada conta contra a Grid sem decisão, então o `contra_grid_min` do fato é zero até alguém marcar
                      "contra": _h(_passou(p.get("duracao_sol_min"), p.get("prazo_min"))), "peso": RK.num(p.get("peso_pct")),
                      "os": str(p.get("os") or ""), "classe": str(p.get("classe") or ""),
                      "falha": info.get("falha") or "", "protecoes": info.get("protecoes") or "", "relato": info.get("relato") or "",
                      "decisao": (d or {}).get("decisao") or str(p.get("decisao") or ""),
                      "causa": (d or {}).get("causa") or "",
                      "decisao_origem": (d or {}).get("origem") or str(p.get("decisao_origem") or "")})
    itens.sort(key=lambda x: x["inicio"], reverse=True)
    resp = jsonify(ok=True, itens=itens[:MAX_LISTA], total=len(itens), cortou=len(itens) > MAX_LISTA,
                   clientes=sorted(c for c in clientes if c), meses=sorted((m for m in meses if m), reverse=True),
                   causas=RK.CAUSAS, pode_decidir=_pode_decidir(), prazos=f.get("prazos") or [])
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.route("/contratos/paradas/decidir", methods=["POST"])
def contratos_paradas_decidir():
    """{ids: [...], decisao, causa}: grava uma decisão por parada (o livro só cresce). Só da própria página."""
    from flask import current_app

    from ...comando import relatorio_kpi as RK
    from ...dados import conexao
    from .contratos_tela import _meu_hmac
    if _de_outro_site():
        abort(403)
    _so_interno()
    if not _pode_decidir():
        return jsonify(ok=False, erro="Só a Performance, o gestor de contratos, a supervisão de campo e o administrador decidem"), 403
    corpo = request.get_json(silent=True) or {}
    ids = [str(i) for i in (corpo.get("ids") or []) if str(i)][:200]
    decisao, causa = str(corpo.get("decisao") or ""), str(corpo.get("causa") or "")
    if not ids or decisao not in ("sim", "nao", "parcial") or causa not in RK.CAUSAS:
        return jsonify(ok=False, erro="Escolha as paradas, a decisão e a causa"), 400
    token = current_app.config.get("GRIDCO_SQL_TOKEN")
    if not token:
        return jsonify(ok=False, erro="Este Nexus não tem a chave de gravação do banco"), 503
    from ...campo import visao
    por_id = {str(p.get("parada_id")): p for p in _fontes()["paradas"]}
    falta = [i for i in ids if i not in por_id]
    if falta:
        return jsonify(ok=False, erro=f"{len(falta)} parada(s) não estão no retrato de agora; recarregue a página"), 400
    agora = visao._agora().replace(tzinfo=None)
    linhas = [RK.linha_validacao(por_id[i], decisao, causa, _meu_hmac() or "admin", agora) for i in ids]
    try:
        RK.gravar_decisoes(conexao.base(), token, conexao.sessao(), validacoes_novas=linhas)
    except Exception as e:       # noqa: BLE001 — nada gravou: a tela diz
        _log.exception("Em análise: a decisão não gravou")
        return jsonify(ok=False, erro=f"Não gravou ({type(e).__name__}): tente de novo"), 503
    return jsonify(ok=True, gravadas=len(linhas))
