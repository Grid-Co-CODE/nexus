"""A Caixa de entrada do técnico (25/12/2026): as demandas que o supervisor mandou a ele. A regra, o prazo e a gravação são
os de `nexus/comando/demandas.py`; aqui só se escolhe o que é da pessoa e se escreve na voz dela."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from flask import abort

from ...comando import demandas as D

_log = logging.getLogger("nexus.tecnico.caixa")
PASSO_MAX = D.PASSO_MAX
ACOES = ("em_analise", "pediu_informacao", "respondeu")
FECHADAS = ("finalizada", "concluida")          # para quem recebeu, a devolvida volta a estar aberta
SELO = {"nova": ("Nova", "info"), "em_analise": ("Em análise", "alerta"), "devolvida": ("Devolvida", "alerta"),
        "aguardando": ("Aguardando o supervisor", "neutro"), "finalizada": ("Respondida", "ok"),
        "concluida": ("Concluída", "ok")}
FEITO = {"em_analise": "Demanda em análise.", "pediu_informacao": "Pedido enviado ao supervisor.", "respondeu": "Resposta enviada."}
_DIAS = ("seg", "ter", "qua", "qui", "sex", "sáb", "dom")
_BRT = timezone(timedelta(hours=-3))


def novo_evento() -> str:
    return D.novo_id("e")


def minhas(cod: str) -> list[dict]:
    """As demandas em que a pessoa é quem recebe, as abertas primeiro, pelo prazo."""
    if D.faltam_chaves():
        raise RuntimeError("a Caixa de entrada não está ligada neste servidor")
    if not cod:
        return []
    lst = D.lista(datetime.now(_BRT).date())
    erro = D.ler()["erro"]
    if erro and not lst:
        raise RuntimeError(erro)
    return [_uma(d) for d in D.da_aba(lst, "para", cod.lower(), None)]


def _uma(d: dict) -> dict:
    e = d["estado"]
    rot, cor = SELO.get(e["situacao"], (e["situacao"], "neutro"))
    p, falta = e.get("prazo"), e.get("dias_restantes")
    prazo = "" if not p or e["situacao"] not in D.R.ABERTAS else (
        f"venceu em {p:%d/%m}" if e.get("vencida") else "responder hoje" if falta == 0
        else f"responder até {_DIAS[p.weekday()]}, {p:%d/%m}")
    return {**d, "rotulo": rot, "cor": cor, "fechada": e["situacao"] in FECHADAS, "prazo_txt": prazo,
            "urgente": bool(e.get("vencida")) or (falta is not None and falta <= 0 and bool(prazo)),
            "pode": [a for a in ACOES if e["situacao"] in D.PASSOS[a][1]]}


def abertas(cod: str) -> dict:
    """{"n", "vencendo"}: as que esperam a pessoa (a que espera o supervisor não conta)."""
    minhas_ = [d for d in minhas(cod) if d["pode"]]
    return {"n": len(minhas_), "vencendo": sum(1 for d in minhas_ if d["urgente"])}


def uma_ou_404(cod: str, demanda_id: str) -> dict:
    d = next((x for x in minhas(cod) if x["demanda_id"] == demanda_id), None)
    return d or abort(404)


def passo(demanda_id: str, form, usuario) -> tuple[str, str]:
    acao = form.get("acao") or ""
    if acao not in ACOES:
        return "erro", "Escolha o que fazer com a demanda. Nada foi gravado."
    try:
        D.registrar(demanda_id, acao, form.get("texto") or "", usuario, form.get("novo_id"))
        return "ok", FEITO[acao]
    except D.Recusada as e:
        return "erro", f"{e}. Nada foi gravado."
    except Exception as e:      # noqa: BLE001
        _log.exception("passo da demanda do técnico não gravado")
        return "erro", f"Não consegui gravar agora ({type(e).__name__}). Nada foi gravado."
