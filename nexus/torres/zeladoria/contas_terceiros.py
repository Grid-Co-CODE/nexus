"""Contas das empresas (07/12/2026; a conta em `nexus/sso/contas.py`; desenho em
`docs/superpowers/specs/2026-12-07-conta-empresa-terceira-design.md`).

Onde a zeladoria gera o link de senha de cada empresa terceira do Radar (a 1ª senha ou a senha esquecida: "Quando esquece
a senha a zeladoria pode criar um link novo") e o manda pelo WhatsApp, com o telefone do fornecedor no Radar; e onde
desativa e reativa a conta. As empresas com OS aberta vêm primeiro. O link aparece uma vez, na resposta do clique: não
vai para o endereço da página nem fica guardado (quem o tiver cria a senha da empresa). Sub-tela de OS em campo, do setor
Zeladoria; o administrador vê tudo.
"""
from __future__ import annotations

import logging

from flask import abort, current_app, redirect, render_template, request, url_for

from ...auth.origem import de_outro_site
from ...sso import contas as SC
from ...sso import gravacao as SG
from ...sso import osg
from ...sso.esquema import Recusa
from ...zeladoria import leitura
from . import TORRE, bp
from .os_campo import _ler, _quem, _sem_acento, tente_de_novo, whatsapp

log = logging.getLogger(__name__)

SITUACAO = {"ativa": ("Ativa", "ok"), "link": ("Link enviado", "info"), "sem_conta": ("Sem conta", "alerta"),
            "desativada": ("Desativada", "neutro")}


def linhas(radar: dict, sso: dict | None) -> list[dict]:
    """Uma linha por fornecedor do Radar, com as OS abertas dele, a conta e a situação. Sem o SSO legível, a conta fica
    de fora (`situacao` None)."""
    abertas = [o for o in osg.oss_do_radar(radar) if o["aberta"]]
    out = []
    for f in SC.fornecedores(radar):
        k = osg.chave_empresa(f.get("empresa"))
        oss = sorted(o["numero"] for o in abertas if k and osg.chave_empresa(o["empresa"]) == k)
        c = SC.conta_do_fornecedor(sso, f["id"]) if sso is not None else None
        sit = SC.situacao(c) if sso is not None else None
        out.append({"id": str(f["id"]), "empresa": str(f.get("empresa") or "").strip() or "(sem nome)",
                    "contato": str(f.get("contato") or "").strip(), "tem_telefone": bool(whatsapp(f.get("telefone"), "")),
                    "oss": oss, "conta": c, "situacao": sit, "usuario": (c or {}).get("usuario"),
                    "link_em": osg._instante(c.get("link_em")) if c and c.get("link_em") else None,
                    "busca": " ".join(_sem_acento(x) for x in (f.get("empresa"), f.get("contato"),
                                                                (c or {}).get("usuario")) if x)})
    return sorted(out, key=lambda x: (not x["oss"], _sem_acento(x["empresa"])))


def _mensagem(empresa: str, link: str) -> str:
    return (f"Grid Co. · Zeladoria. Este é o link para {empresa} criar o usuário e a senha de acesso às OS da zeladoria "
            f"(APR, EPI e RDO pelo celular). Vale 7 dias e uma vez só: {link}")


def _pagina(erro: str | None = None, status: int = 200, gerado: dict | None = None):
    radar, sso, erro_radar, aviso_sso = _ler()
    itens = linhas(radar, sso) if radar is not None else []
    return render_template("zeladoria/os_campo_contas.html", torre=TORRE, tela=TORRE.tela("os-campo"), itens=itens,
                           erro=erro, erro_radar=erro_radar, aviso_sso=tente_de_novo(aviso_sso) if aviso_sso else None,
                           ok=request.args.get("ok"), gerado=gerado, situacao=SITUACAO), status


@bp.route("/os-campo/contas")
def os_campo_contas():
    return _pagina()


def _gravador():
    try:
        return SG.do_app(current_app.config), None
    except SG.ForaDoAr as e:
        return None, (tente_de_novo(f"Não foi gravado: {e}"), 503)


@bp.route("/os-campo/contas/link", methods=["POST"])
def os_campo_contas_link():
    """Gera o link de senha da empresa e mostra uma vez, com o Copiar e o WhatsApp."""
    if de_outro_site():
        abort(403)
    fid = str(request.form.get("fornecedor") or "").strip()
    try:
        radar = leitura.estado(current_app.config)["abas"]
    except leitura.CopiaAusente as e:
        return _pagina(f"O Radar não abriu agora ({e}). Tente de novo.", 503)
    g, erro = _gravador()
    if erro:
        return _pagina(*erro)
    try:
        link = SC.gerar_link(g, fid, _quem(), radar)
    except SC.Invalido as e:
        return _pagina(e.frase, 400 if e.status == 404 else e.status)
    except (Recusa, OSError):
        log.exception("Zeladoria: o link de senha da empresa não foi gravado")
        return _pagina("O Nexus não conseguiu guardar agora. Tente de novo em instantes.", 503)
    f = SC.fornecedor(radar, fid)
    empresa = str(f.get("empresa") or "").strip()
    return _pagina(gerado={"empresa": empresa, "link": link,
                           "whatsapp": whatsapp(f.get("telefone"), _mensagem(empresa, link)),
                           "nova": not (SC.conta_do_fornecedor(g.estado["abas"], fid) or {}).get("senha_hash")})


@bp.route("/os-campo/contas/ativa", methods=["POST"])
def os_campo_contas_ativa():
    """Desativa (sai de todos os celulares na hora) ou reativa a conta da empresa."""
    if de_outro_site():
        abort(403)
    cid, ativa = request.form.get("conta"), request.form.get("ativa") == "1"
    g, erro = _gravador()
    if erro:
        return _pagina(*erro)
    try:
        (SC.reativar if ativa else SC.desativar)(g, cid, _quem())
    except SC.Invalido as e:
        return _pagina(e.frase, 400 if e.status == 404 else e.status)
    except (Recusa, OSError):
        log.exception("Zeladoria: a conta da empresa não mudou")
        return _pagina("O Nexus não conseguiu guardar agora. Tente de novo em instantes.", 503)
    # só a palavra no endereço: o nome da empresa (o MEI é pessoa) não vai para a URL
    return redirect(url_for(".os_campo_contas", ok="reativada" if ativa else "desativada"), 303)
