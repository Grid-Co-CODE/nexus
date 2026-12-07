"""O serviço de zeladoria na tela OS em campo (07/12/2026; o serviço em `nexus/sso/servicos.py`, a OS do Fracttal em
`servico_os.py`).

A zeladoria cria o serviço (usina, atividade, empresa e o período combinado com o terceiro: "A zeladoria vai setar isso,
juntamente com o terceiro"), manda o link e acompanha; quando o terceiro finaliza, revisa nesta página: os dias, o que o
terceiro escreveu, o ativo e a tarefa do Fracttal, e aprova (cria a OS já finalizada), devolve com o motivo ou cancela.
"""
from __future__ import annotations

import logging

from flask import abort, current_app, redirect, render_template, request, url_for

from ...auth.origem import de_outro_site
from ...sso import api as SAPI
from ...sso import arquivos as SA
from ...sso import checklist as K
from ...sso import gravacao as SG
from ...sso import osg, osg_rotas
from ...sso import servicos as S
from ...sso import tabelas as ST
from ...sso.esquema import Recusa
from ...zeladoria import leitura
from . import TORRE, bp
from . import checklist_temas as CT
from . import os_campo as OC

log = logging.getLogger(__name__)


def _gravador():
    try:
        return SG.do_app(current_app.config), None
    except SG.ForaDoAr as e:
        return None, (OC.tente_de_novo(f"Não foi gravado: {e}"), 503)


@bp.route("/os-campo/servico/novo", methods=["POST"])
def os_campo_servico_novo():
    if de_outro_site():
        abort(403)
    f = request.form
    form = {k: f.get(k) or "" for k in ("usina_id", "servico", "descricao", "fornecedor_id", "data_inicio", "data_fim",
                                         "checklist")}
    try:
        radar = leitura.estado(current_app.config)["abas"]
    except leitura.CopiaAusente as e:
        return OC._pagina(f"O Radar não abriu agora ({e}). Tente de novo.", 503, novo=form)
    g, erro = _gravador()
    if erro:
        return OC._pagina(*erro, novo=form)
    try:
        # o checklist da atividade (07/12/2026): o tema da Nova solicitação, no automático pela atividade
        ck = CT.escolher(current_app, form["checklist"], form["servico"]) if form["servico"] != "outro" else None
        s = S.criar(g, radar, form, OC._quem(), hoje=osg_rotas._agora().date(), checklist=ck)
    except S.Invalido as e:
        return OC._pagina(e.frase, e.status, novo=form)
    except (Recusa, OSError):
        log.exception("Zeladoria: o serviço não foi gravado")
        return OC._pagina("O Nexus não conseguiu guardar agora. Tente de novo em instantes.", 503, novo=form)
    return redirect(url_for(".os_campo", novo=s["os_link"]) + f"#os-{s['os_link']}", 303)


def _checklist_da_revisao(ck: dict | None) -> list:
    """O checklist para a revisão: por momento, cada item com a resposta pelo rótulo (Sim, Falhou) e as fotos pelo link
    assinado do SSO (o mesmo da gaveta do dia no mural)."""
    if not ck:
        return []
    ck = SA.assinadas(current_app._get_current_object(), ck, SAPI._base_absoluta())
    blocos = []
    for momento, nome, quando in (("inicial", "Inspeção inicial", ck.get("inicial_em")),
                                  ("final", "Fechamento", ck.get("final_em"))):
        itens = []
        for it in K.itens(ck, momento):
            r = (ck.get("respostas") or {}).get(str(it["i"])) or {}
            itens.append({"desc": it["desc"], "valor": K.rotulo(it, r.get("valor")), "fotos": r.get("fotos") or [],
                          "alerta": K.foto_obrigatoria(it, r.get("valor")) and momento == "inicial"})
        if itens:
            q = osg._instante(quando) if quando else None
            blocos.append({"nome": nome, "itens": itens, "quando": q.astimezone(osg.BRT) if q else None})
    return blocos


def _revisao(codigo: str, erro: str | None = None, status: int = 200):
    radar, sso, erro_radar, aviso_sso = OC._ler()
    o = S.do_codigo(sso, codigo) if sso is not None and osg.eh_servico(codigo) else None
    if sso is not None and not o:
        abort(404)
    dias_, c, inicio_real, fim_real = [], {}, None, None
    if o:
        reg = osg.registros(sso, o["numero"])
        dias_ = osg.dias(o, reg["apr"], reg["rdo"], reg["epi"], reg["eventos"], osg_rotas._agora().date())
        c = osg.contagens(dias_, reg["eventos"])
        inicio_real, fim_real = S.periodo_real(dias_)
    return render_template("zeladoria/servico_revisao.html", torre=TORRE, tela=TORRE.tela("os-campo"), o=o,
                           dias=dias_, c=c, inicio_real=o["inicio_real"] or inicio_real if o else None,
                           fim_real=o["fim_real"] or fim_real if o else None, erro=erro, erro_radar=erro_radar,
                           aviso_sso=OC.tente_de_novo(aviso_sso) if aviso_sso else None, ok=request.args.get("ok"),
                           pendencias=S.pendencias(dias_) if o and o["status"] == "finalizado" else [],
                           link=osg_rotas.link_de(codigo) if o else None, motivos=ST.MOTIVOS,
                           checklist=_checklist_da_revisao(o.get("checklist")) if o else [],
                           ck_nome=(o.get("checklist") or {}).get("nome") if o else None,
                           fotos_faltam=len(K.fotos_pendentes(o.get("checklist"))) if o else 0,
                           em_verificacao=bool(o and (o.get("checklist") or {}).get("os_fracttal") == "verificacao")), status


@bp.route("/os-campo/servico/<codigo>")
def os_campo_servico(codigo):
    return _revisao(osg.chave_os(codigo))


@bp.route("/os-campo/servico/<codigo>/<acao>", methods=["POST"])
def os_campo_servico_acao(codigo, acao):
    """Devolver ao terceiro (falta algo) ou cancelar o serviço; o motivo é obrigatório nos dois."""
    if de_outro_site():
        abort(403)
    if acao not in ("devolver", "cancelar"):
        abort(404)
    codigo = osg.chave_os(codigo)
    g, erro = _gravador()
    if erro:
        return _revisao(codigo, *erro)
    try:
        (S.devolver if acao == "devolver" else S.cancelar)(g, codigo, request.form.get("motivo"), OC._quem())
    except S.Invalido as e:
        return _revisao(codigo, e.frase, 400 if e.status == 404 else e.status)
    except (Recusa, OSError):
        log.exception("Zeladoria: o serviço %s não mudou", codigo)
        return _revisao(codigo, "O Nexus não conseguiu guardar agora. Tente de novo em instantes.", 503)
    return redirect(url_for(".os_campo_servico", codigo=codigo, ok="devolvido" if acao == "devolver" else "cancelado"),
                    303)
