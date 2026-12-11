"""A Performance no App de Campo (11/12/2026): as três rotas que a página do App chama de dentro do Nexus Field ou do
navegador (o cálculo mora em `nexus/campo/perf_campo.py`; aqui só o HTTP).

As três são PÚBLICAS (`auth.ROTAS_PUBLICAS`), conscientemente: quem chama é o celular, sem a sessão do Nexus. Vale o ID
token da Microsoft que a página já usa (`getTokenMW`), conferido pela assinatura como no registro do aparelho do Mapa de
equipe (`servico.conferir_token`); o e-mail vira o `pessoa_id` pela ficha do cadastro, nunca pelo nome. Assim a tela não
depende do servidor do App nem da regra de IP do banco (403 desde 04/12/2026).

- GET  /t/campo/perf/usinas?modo=minhas|equipe -> a lista (~3 KB), com ETag: igual = 304, o celular não baixa de novo;
- GET  /t/campo/perf/usina/<id>                -> a usina (só a que a pessoa vê);
- POST /t/campo/perf/usina/<id>/conferir       -> a usina com a leitura relida agora (uma releitura por minuto serve a
  todos, e nenhuma fonte paga é chamada: a ponte só lê o que a plataforma já montou).
Nunca 500: o que quebrar vira 503 com o motivo (o celular mostra a última resposta guardada e a hora dela).
"""
from __future__ import annotations

import logging
import re

from flask import Response, current_app, jsonify, request

from . import bp
from ...auth import acessos, chaves, microsoft
from ...campo import perf_campo as P
from ...campo.equipe import ORIGEM_APP
from ...campo.equipe import servico as S
from ...campo.equipe import token_ms as T

_log = logging.getLogger("nexus.campo.perf")
_ID = re.compile(r"[0-9]{1,12}")
CORS = {"Access-Control-Allow-Origin": ORIGEM_APP,
        "Access-Control-Allow-Headers": "Authorization, Content-Type, If-None-Match",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS", "Access-Control-Expose-Headers": "ETag",
        "Access-Control-Max-Age": "600"}


class _Recusa(Exception):
    def __init__(self, status: int, texto: str):
        super().__init__(texto)
        self.status, self.texto = status, texto


def _resposta(status: int, corpo: dict | None, cors: bool, marca: str = "") -> Response:
    r = Response(status=status) if corpo is None else jsonify(corpo)
    r.status_code = status
    r.headers["Cache-Control"] = "private, no-cache"     # o celular guarda e pergunta de novo com o If-None-Match
    if marca:
        r.headers["ETag"] = f'"{marca}"'
    if cors:
        r.headers.update(CORS)
    r.vary.add("Origin")
    r.vary.add("Authorization")
    return r


def _portador() -> str:
    tipo, _, valor = request.headers.get("Authorization", "").partition(" ")
    return valor.strip() if tipo.lower() == "bearer" else ""


def _quem(cfg) -> tuple[int | None, bool]:
    """(pessoa_id ou None, é administrador do Nexus) pelo ID token. Sem token ou token recusado: 401."""
    token = _portador()
    if not token:
        raise _Recusa(401, "falta o token da Microsoft (Authorization: Bearer)")
    srv = S.do_app(current_app._get_current_object())
    agora = S._agora()
    try:
        email = srv.conferir_token(token, cliente=chaves.valor("NEXUS_EQUIPE_MS_CLIENT_ID", cfg),
                                   diretorio=chaves.valor("NEXUS_EQUIPE_MS_TENANT_ID", cfg),
                                   dominios=microsoft.dominios(cfg), agora=agora)
    except T.TokenRecusado as e:
        raise _Recusa(401, f"token recusado: {e}") from None
    except T.MicrosoftForaDoAr:
        raise _Recusa(503, "as chaves da Microsoft não responderam; tente de novo") from None
    except ValueError as e:
        raise _Recusa(503, f"o servidor está com a configuração errada: {e}") from None
    try:
        pid = srv.pessoa_do_email(email)
    except (S.AindaLendo, S.BancoFora):
        raise _Recusa(503, "o cadastro está sendo lido; tente de novo em instantes") from None
    admin = acessos.email_normal(email) in (acessos.admins_da_tela(cfg) or set())
    return pid, admin


def _responder(fazer) -> Response:
    cors = request.headers.get("Origin") == ORIGEM_APP
    if request.method == "OPTIONS":
        return _resposta(204, None, cors)
    try:
        corpo = fazer(current_app.config)
    except _Recusa as e:
        return _resposta(e.status, {"erro": e.texto}, cors)
    except Exception as e:      # noqa: BLE001 — nunca 500 para o celular: 503 é "mostre a guardada e tente de novo"
        _log.error("perf: %s inesperado em %s", type(e).__name__, request.endpoint)
        return _resposta(503, {"erro": "falha no servidor do Nexus; tente de novo"}, cors)
    marca = P.etag(corpo)
    if request.method == "GET" and marca in request.headers.get("If-None-Match", ""):
        return _resposta(304, None, cors, marca)
    return _resposta(200, corpo, cors, marca)


def _uid(texto) -> int:
    if not _ID.fullmatch(str(texto or "")):
        raise _Recusa(404, "usina desconhecida")
    return int(texto)


def _pode_ver(est: dict, pid, admin: bool, uid: int) -> None:
    vistas = (P.usinas_de(pid, "minhas", est["atribs"], est["responsavel"], est["todas"], admin)
              | P.usinas_de(pid, "equipe", est["atribs"], est["responsavel"], est["todas"], admin))
    if uid not in vistas:
        raise _Recusa(404, "esta usina não está entre as suas")      # 404, não 403: não diz se a usina existe


@bp.route("/perf/usinas", methods=["GET", "OPTIONS"], endpoint="perf_usinas")
def perf_usinas():
    def fazer(cfg):
        pid, admin = _quem(cfg)
        modo = "equipe" if request.args.get("modo") == "equipe" else "minhas"
        return P.lista(P.estado(cfg), pid, modo, admin)
    return _responder(fazer)


@bp.route("/perf/usina/<uid>", methods=["GET", "OPTIONS"], endpoint="perf_usina")
def perf_usina(uid):
    def fazer(cfg):
        pid, admin = _quem(cfg)
        u = _uid(uid)
        est = P.estado(cfg)
        _pode_ver(est, pid, admin, u)
        return P.detalhe(est, u)
    return _responder(fazer)


@bp.route("/perf/usina/<uid>/conferir", methods=["POST", "OPTIONS"], endpoint="perf_conferir")
def perf_conferir(uid):
    def fazer(cfg):
        pid, admin = _quem(cfg)
        u = _uid(uid)
        _pode_ver(P.estado(cfg), pid, admin, u)
        return P.detalhe(P.conferir(cfg), u)
    return _responder(fazer)
