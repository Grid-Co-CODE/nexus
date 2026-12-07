"""Levar os dias da OS à nota do Fracttal (06/12/2026; reunião "Zeladoria - Nexus" de 25/11/2026: "o histórico vai para a
nota da OS"; desenho em `docs/superpowers/specs/2026-12-06-osg-zeladoria-design.md`, seção 7).

Cada dia fechado (APR e RDO, ou justificado) vira uma linha (`osg.linha_da_nota`, sem nome de pessoa), e o botão
"Levar à nota" do mural escreve todas as que esperam no fim da nota da OS, com o login do Fracttal de quem clica: o
mesmo caminho do comentário da Engenharia (`ponte._acrescentar_na_nota`, que não repete a linha que já está na nota).
Cada dia levado ganha um evento `nota` no livro da OS pelo link, e o 2º clique não leva de novo. Automático, sem
clique, só com uma conta de serviço do Fracttal, que o Nexus não tem.

Mora debaixo de `/os/_nexus/osg` porque o cookie do login do Fracttal só chega em `/os` (o mesmo motivo da ponte do
inventário do PCM). Fora de `/t/`, o portão por setor deixa passar: a rota confere sozinha quem tem o mural.
"""
from __future__ import annotations

import logging
import uuid
from urllib.parse import quote, urlencode

from flask import Blueprint, current_app, jsonify, request, session

from ...auth import setor_telas as ST
from ...auth.origem import de_outro_site
from ...prefixo import na_raiz
from ...sso import gravacao as SG
from ...sso import osg, osg_rotas
from ...sso import tabelas as STAB
from ...sso.esquema import Recusa
from ...zeladoria import leitura
from .os_campo import tente_de_novo

bp = Blueprint("zeladoria_osg_nota", __name__, url_prefix="/os/_nexus/osg")
log = logging.getLogger(__name__)
TELA = "/t/zeladoria/seguranca-os"


def registrar(bp_torre) -> None:
    """A rota na raiz do app (o cookie do Fracttal só vai para /os). Idempotente."""
    def _no_app(estado):
        if bp.name not in estado.app.blueprints:
            estado.app.register_blueprint(bp)
    bp_torre.record_once(_no_app)


def _login() -> str:
    return na_raiz("/os/login") + "?next=" + quote("/os/_nexus/card/voltar?" + urlencode({"de": TELA}, safe="/"), safe="")


def _quem() -> str:
    return str((session.get("usuario") or {}).get("email") or "administrador")


def _na_nota(app, s: dict, o: dict, linhas: list[str]) -> str:
    """Escreve as linhas no fim da nota da OS, na sessão do Fracttal de quem clicou. "sim" ou o motivo de não ir."""
    from ..oscreator import ponte as P
    P.clone(app)                                  # põe o `api` do clone no sys.path
    import api as os_api                          # noqa: E402
    from os_web import os_acoes_web as regra      # noqa: E402
    from os_web import sessao as os_sessao        # noqa: E402
    with P._trava_da_os(str(o["os"])), os_sessao.contexto(str(s.get("jwt") or ""),
                                                         str((s.get("conta") or {}).get("email") or "")):
        return P._acrescentar_na_nota(os_api, regra, o, linhas)


@bp.route("/nota", methods=["POST"])
def nota():
    if de_outro_site():
        return jsonify({"erro": "Pedido de outro site: nada foi gravado."}), 403
    a = ST.acesso()
    if not a["tudo"] and not ST.pode(TELA, a["telas"]):
        return jsonify({"erro": "O mural Segurança das OS não está liberado para o seu setor."}), 403
    numero = osg.so_digitos((request.get_json(silent=True) or {}).get("numero"))
    app = current_app._get_current_object()
    try:
        radar = leitura.estado(app.config)["abas"]
    except leitura.CopiaAusente as e:
        return jsonify({"erro": f"O Radar não abriu agora ({e}). Tente de novo."}), 503
    o = osg.os_do_radar(radar, numero)
    if not o:
        return jsonify({"erro": f"A OS {numero or '?'} não está no Radar."}), 404
    try:
        g = SG.do_app(app.config)
    except SG.ForaDoAr as e:
        return jsonify({"erro": tente_de_novo(e)}), 503
    hoje = osg_rotas._agora().date()
    with g._trava:
        reg = osg.registros(g.estado["abas"], numero)
        pendentes = osg.dias_para_a_nota(osg.dias(o, reg["apr"], reg["rdo"], reg["epi"], reg["eventos"], hoje),
                                         reg["eventos"])
    if not pendentes:
        return jsonify({"ok": True, "levadas": 0})
    from ...engenharia import os_equipe
    from ..oscreator import ponte as P
    s = P.sessao_do_os(app)
    if not str(s.get("jwt") or ""):
        return jsonify({"erro": "Para escrever na nota da OS, entre pelo Fracttal.", "login": _login()}), 401
    try:
        fo = os_equipe.ler_os(numero)
    except Exception as e:                        # noqa: BLE001 — a leitura REST recusada (a cota da empresa) ou fora
        # a prova de 07/12/2026 (OS 21613): a recusa saía como erro 500 em HTML, e o mural não tinha o que mostrar
        log.warning("osg nota: a OS %s não leu no Fracttal (%s)", numero, e)
        return jsonify({"erro": f"O Fracttal não respondeu agora ({type(e).__name__}). Nada foi gravado. "
                                "Tente de novo."}), 502
    if not fo:
        return jsonify({"erro": f"O Fracttal não achou a OS {numero}: confira o número no Radar."}), 404
    linhas = [osg.linha_da_nota(d) for d in pendentes]
    try:
        r = _na_nota(app, s, fo, linhas)
    except Exception as e:                        # noqa: BLE001 — Fracttal fora, sessão vencida, nota que não gravou
        nome = type(e).__name__
        if nome == "SessionExpired":
            # o token cassado antes do exp: a mesma saída do comentário da Engenharia (ponte.py, revisão de 24/10/2026).
            # Só devolver o login fazia um laço: o /os/login, com o JWT morto no cookie, voltava direto ao mural
            from ...auth import encerrar, os_cookie_path, via_fracttal
            if via_fracttal():
                return encerrar("caiu", json=True)
            resp = jsonify({"erro": "A sessão do Fracttal venceu: entre de novo.", "login": _login()})
            resp.status_code = 401
            resp.delete_cookie("os_sessao", path=os_cookie_path())
            return resp
        if nome == "_NotaIncompleta":
            return jsonify({"erro": "O Fracttal não devolveu a OS inteira agora. Nada foi gravado; tente de novo."}), 502
        log.warning("nota da OS %s pelo mural: o Fracttal falhou (%s: %s)", numero, nome, str(e)[:160])
        return jsonify({"erro": f"O Fracttal não gravou a nota ({nome}). Nada foi gravado; tente de novo."}), 502
    if r != "sim":
        return jsonify({"erro": f"A nota da OS não foi escrita: {r}."}), 409
    try:
        g.aplicar([{"op": "insert", "aba": STAB.ABA_OSG, "filtros": [], "linhas": [
            {"id": str(uuid.uuid4()), "os_link": numero, "data": d["data"].isoformat(), "evento": "nota", "texto": linha,
             "por": _quem()} for d, linha in zip(pendentes, linhas)]}],
            {"email": _quem(), "status": "aprovado"}, g.estado["versao"])
    except (Recusa, OSError, SG.ForaDoAr):
        # a nota já foi: o próximo clique tenta de novo, e o `_acrescentar_na_nota` não repete a linha que já está lá
        log.exception("nota da OS %s: foi ao Fracttal, mas o evento não gravou no Nexus", numero)
        return jsonify({"ok": True, "levadas": len(linhas),
                        "aviso": "Foi para a nota, mas o Nexus não marcou os dias como levados. Não repita agora."})
    return jsonify({"ok": True, "levadas": len(linhas)})
