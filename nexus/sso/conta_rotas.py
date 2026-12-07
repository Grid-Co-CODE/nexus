"""As rotas da conta da empresa terceira (07/12/2026; as regras em `contas.py`): o link de senha que a zeladoria manda
(`/t/sso/conta/<código>`) e a lista das OS da empresa (`/t/sso/terceiro`), onde a empresa entra com usuário e senha.

Rotas públicas conscientes (`api.PUBLICAS` e `auth.ROTAS_PUBLICAS`, o teste cobra): a empresa não tem login do Nexus. As
páginas não levam dado nenhum antes do código ou do passe; o resto vem em JSON, com `{"erro": "<frase>"}` na recusa.
"""
from __future__ import annotations

from datetime import date

from flask import abort, jsonify, render_template

from ..prefixo import na_raiz
from . import api, limite, osg
from . import contas as C
from .api import _rota
from .osg_rotas import (CABECALHO, _conta_do_passe, _corpo, _entrar_conta, _erro, _gravador, _ler_radar, _Pare,
                        _respostas, link_de)


def _consulta() -> None:
    if limite.passou(api._ip(), "consulta"):
        raise _Pare(_erro("Muitas consultas agora. Tente de novo mais tarde.", 429))


def _post_do_site() -> None:
    if not api._origem_ok():
        raise _Pare(_erro("pedido de outro site", 403))


# ── o link de senha ─────────────────────────────────────────────────────────────────────────────────────────────────
@_rota("/conta/<codigo>", methods=["GET"])
def conta_pagina(codigo):
    """A página de criar o usuário e a senha. O código mexido é 404; o vencido, usado ou trocado mostra o motivo."""
    if limite.passou(api._ip(), "consulta"):
        return render_template("sso/conta.html", erro="Muitas consultas agora. Tente de novo mais tarde."), 429
    try:
        g = _gravador()
    except _Pare as p:
        return render_template("sso/conta.html", erro=p.resposta[0].get_json()["erro"]), p.resposta[1]
    try:
        c = C.ler_codigo(g.estado["abas"], codigo)
    except C.Invalido as e:
        if e.status == 404:
            abort(404)
        return render_template("sso/conta.html", erro=e.frase), e.status
    try:
        empresa = C.empresa_atual(c, _ler_radar()) or c.get("empresa")
    except _Pare:
        empresa = c.get("empresa")
    return render_template("sso/conta.html", erro=None, empresa=empresa or "", usuario=c.get("usuario") or "",
                           codigo=codigo, nova=not c.get("senha_hash"), senha_min=C.SENHA_MIN)


@_rota("/conta/<codigo>", methods=["POST"])
@_respostas
def conta_criar(codigo):
    _post_do_site()
    _consulta()
    g = _gravador()
    corpo = _corpo()
    try:
        c = C.criar_senha(g, codigo, corpo.get("usuario"), corpo.get("senha"), corpo.get("senha2"))
    except C.Invalido as e:
        if e.status == 404:
            abort(404)
        return _erro(e.frase, e.status)
    return jsonify(ok=True, passe=C.passe_de(c), usuario=c["usuario"], empresa=c.get("empresa"),
                   ir=na_raiz("/t/sso/terceiro"))


# ── a lista das OS da empresa ───────────────────────────────────────────────────────────────────────────────────────
@_rota("/terceiro", methods=["GET"])
def terceiro_pagina():
    """A porta da empresa: entra com usuário e senha e vê as OS dela. O HTML não leva dado: a lista vem pelo passe."""
    return render_template("sso/terceiro.html", integracao=api.origens()[0], cabecalho=CABECALHO)


@_rota("/terceiro/entrar", methods=["POST"])
@_respostas
def terceiro_entrar():
    _post_do_site()
    _consulta()
    g = _gravador()
    c = _entrar_conta(g)
    return jsonify(passe=C.passe_de(c), empresa=C.empresa_atual(c, _ler_radar()) or c.get("empresa"))


@_rota("/terceiro/oss", methods=["GET"])
@_respostas
def terceiro_oss():
    _consulta()
    g = _gravador()
    c = _conta_do_passe(g)
    radar = _ler_radar()
    # os serviços em campo e os finalizados que esperam a zeladoria, e as OS antigas abertas no Radar
    oss = sorted((o for o in osg.trabalhos(radar, g.estado["abas"]) if o["na_tela"] and C.os_da_conta(c, radar, o)),
                 key=lambda o: (o["tipo"] != "servico", o["data"] or date.max, o["numero"]))
    return jsonify(empresa=C.empresa_atual(c, radar) or c.get("empresa"), usuario=c.get("usuario"),
                   oss=[{"numero": o["numero"], "rotulo": o["rotulo"], "usina": o["usina"], "servico": o["servico"],
                         "data": o["data"].isoformat() if o["data"] else None,
                         "fim": o["fim"].isoformat() if o.get("fim") else None, "link": link_de(o["numero"]),
                         "tipo": o["tipo"], "aberta": o["aberta"], "status_nome": o.get("status_nome")}
                        for o in oss])
