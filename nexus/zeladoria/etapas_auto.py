"""As etapas de Serviços › Em andamento que o Nexus marca sozinho, pelo link do terceiro e pela OS do Radar.

Levi, 11/12/2026, sobre "Documentos de segurança" e as outras pendências do cartão: "Pega da própria OS ou a pessoa tem
que preencher manual?". Era tudo à mão; desde 07/12/2026 o terceiro faz a APR e o RDO e recebe o prazo pelo link da OS
(`nexus/sso/osg.py`). Ele escolheu "Gravar pelo servidor": a volta grava pelo gravador da Zeladoria, como as rondas do
Fracttal, e todas as telas (Histórico, Kanban, Execução terminada, Financeiro) veem o mesmo. Desenho:
`docs/superpowers/specs/2026-12-11-etapas-automaticas-zeladoria-design.md`.

Nunca passa por cima: a etapa feita, a data real já preenchida e a etapa mexida à mão (`manual`, que o clone grava em
toda marcação pela tela) ficam. Só conta o que veio pelo link (`os_link`) e não está no futuro.

Uma exceção, do Levi (14/12/2026, "As duas marcam"): os Documentos de segurança também valem pela APR do site antigo,
a que o terceiro faz com o número da OS digitado (`apr_site`). O Início do serviço, que é data real do serviço, segue
só pela APR do link: número digitado errado não muda a data de ninguém.
"""
from __future__ import annotations

import copy
import re
import threading
from datetime import date, datetime, timedelta, timezone

from ..sso import osg

SISTEMA = {"status": "aprovado", "papel": "HEAD", "email": "nexus:etapas-automaticas"}
ESCOLHIDO = "Fornecedor Escolhido"
# o Radar escreve o tipo de vistoria no começo da observação da OS (o OS_VISTORIA_OBS_RE do clone)
VISTORIA = re.compile(r"^\s*vistoria\s+(inicial|final)\b", re.I)
NOMES = {"documentosSeguranca": "Documentos de segurança", "agendamento": "Agendamento com o fornecedor",
         "osVistoriaInterna": "OS de vistoria interna (PCM)", "execucaoInicio": "Início do serviço",
         "execucaoFim": "Fim do serviço", "vistoriaFinalInterna": "Vistoria final interna (OS)"}
ORIGEM = {"apr": "pela 1ª APR do link", "apr_site": "pela 1ª APR do site antigo", "prazo": "pelo prazo do link",
          "os": "pela OS do Radar", "rdo": "pelo último RDO do link, com a OS fechada"}
_BRT = timezone(timedelta(hours=-3))
_UMA_VEZ = threading.Lock()


def _servicos(abas: dict):
    """(view, vínculo, linha): as cotações com fornecedor escolhido e as OS do contrato anual, não excluídas. A Rota da
    Equipe e o Planejamento ficam de fora (equipe própria, sem link de terceiro)."""
    for l in abas.get("cotacoes") or []:
        if not l.get("excluido") and l.get("status_head") == ESCOLHIDO:
            yield "rf_cotacoes", f"cot:{l.get('id')}", l
    for l in abas.get("contrato_os") or []:
        if not l.get("excluido"):
            yield "rf_contrato_os", f"os:{l.get('id')}", l


def _fechou_em(o: dict) -> date | None:
    """A data em que a OS do Radar fechou: concluída no Radar ou no Fracttal (status 3). Cancelada não fecha."""
    if o.get("excluido") or str(o.get("status") or "") == "cancelada":
        return None
    f = o.get("fracttal") if isinstance(o.get("fracttal"), dict) else {}
    if str(o.get("status") or "") == "concluida":
        return osg._data(o.get("concluida_em")) or osg._data(f.get("concluida_em"))
    if str(f.get("status")) == "3":
        return osg._data(f.get("concluida_em"))
    return None


def marcas(linha: dict, vinculo: str, abas_radar: dict, abas_sso: dict, hoje: date) -> dict:
    """O que as fontes dizem deste serviço, sem olhar o que já está marcado: {chave: {"data"|"inicio","fim", "auto"}} e
    `ultimoRdo` (date). A OS do Radar é a ligada ao serviço (`vinculo`) ou, sem vínculo escrito, a do mesmo número: o
    vínculo "nenhum" ou o de outro serviço vale, como no `vinculoEfetivoOS` do clone."""
    n = osg.so_digitos(linha.get("numero_os"))
    oss = [o for o in abas_radar.get("ordens_servico") or []
           if not o.get("excluido") and str(o.get("status") or "") != "cancelada"
           and (str(o.get("vinculo") or "") == vinculo
                or (n and not o.get("vinculo") and osg.so_digitos(o.get("numero")) == n))]
    out = {}
    if n:
        reg = osg.registros(abas_sso, n)

        def do_link(linhas, campo):
            return sorted(d for d in (osg._data(l.get(campo)) for l in linhas if osg.chave_os(l.get("os_link")))
                          if d and d <= hoje)
        aprs, rdos = do_link(reg["apr"], "data_liberacao"), do_link(reg["rdo"], "data")
        if aprs:
            out["documentosSeguranca"] = out["execucaoInicio"] = {"data": aprs[0], "auto": "apr"}
        # a APR do site antigo, casada pelo número digitado (`osg._da_os`): só os Documentos de segurança, e só quando
        # ela é anterior à 1ª do link (no mesmo dia vale a do link)
        do_site = sorted(d for d in (osg._data(l.get("data_liberacao")) for l in reg["apr"]
                                     if not osg.chave_os(l.get("os_link"))) if d and d <= hoje)
        if do_site and (not aprs or do_site[0] < aprs[0]):
            out["documentosSeguranca"] = {"data": do_site[0], "auto": "apr_site"}
        prazos = sorted((e for e in reg["eventos"] if e.get("evento") == "prazo"
                         and osg._data(e.get("data")) and osg._data(e.get("prazo_fim"))),
                        key=lambda e: str(e.get("criado_em") or ""))
        if prazos:
            out["agendamento"] = {"inicio": osg._data(prazos[0]["data"]), "fim": osg._data(prazos[0]["prazo_fim"]),
                                  "auto": "prazo"}
        if rdos:
            out["ultimoRdo"] = rdos[-1]
            if any(_fechou_em(o) for o in oss if osg.so_digitos(o.get("numero")) == n):
                out["execucaoFim"] = {"data": rdos[-1], "auto": "rdo"}
    for o in oss:
        m = VISTORIA.match(str(o.get("observacao") or ""))
        if not m:
            continue
        if m.group(1).lower() == "inicial":
            d = osg._data(o.get("data"))
            if d and d <= hoje and ("osVistoriaInterna" not in out or d < out["osVistoriaInterna"]["data"]):
                out["osVistoriaInterna"] = {"data": d, "auto": "os"}
        else:
            d = _fechou_em(o)
            if d and d <= hoje:
                out["vistoriaFinalInterna"] = {"data": d, "auto": "os"}
    return out


def mudanca(linha: dict, m: dict) -> tuple[dict | None, list[str]]:
    """A linha parcial a gravar ({id, etapas, data_execucao_*}) e as etapas marcadas agora (o `ultimoRdo` só informa e
    não conta). None = nada muda."""
    antes = linha.get("etapas") if isinstance(linha.get("etapas"), dict) else {}
    et = copy.deepcopy(antes)
    nova, marcadas = {"id": linha.get("id")}, []

    def ja(k):
        e = et.get(k)
        return isinstance(e, dict) and bool(e.get("feito") or e.get("manual"))

    for k in ("documentosSeguranca", "osVistoriaInterna", "vistoriaFinalInterna"):
        if m.get(k) and not ja(k):
            et[k] = {**(et.get(k) or {}), "feito": True, "data": m[k]["data"].isoformat(), "auto": m[k]["auto"]}
            marcadas.append(k)
    a = m.get("agendamento")
    if a and not ja("agendamento"):
        et["agendamento"] = {**(et.get("agendamento") or {}), "feito": True, "dataInicio": a["inicio"].isoformat(),
                             "dataFim": a["fim"].isoformat(), "auto": a["auto"]}
        marcadas.append("agendamento")
    inicio = osg._data(linha.get("data_execucao_inicio"))
    for k, col in (("execucaoInicio", "data_execucao_inicio"), ("execucaoFim", "data_execucao_fim")):
        e = et.get(k) if isinstance(et.get(k), dict) else {}
        if not m.get(k) or linha.get(col) or e.get("manual"):
            continue
        d = m[k]["data"]
        if k == "execucaoFim" and (not inicio or d < inicio):
            continue                                   # o fim pede o início, e nunca antes dele (a regra da tela)
        nova[col] = d.isoformat()
        et[k] = {**e, "previsto": None, "auto": m[k]["auto"]}
        marcadas.append(k)
        if k == "execucaoInicio":
            inicio = d
    ur = m.get("ultimoRdo")
    if ur and not linha.get("data_execucao_fim") and "data_execucao_fim" not in nova:
        e = et.get("execucaoFim") if isinstance(et.get("execucaoFim"), dict) else {}
        if e.get("ultimoRdo") != ur.isoformat():
            et["execucaoFim"] = {**e, "ultimoRdo": ur.isoformat()}
    if et != antes:
        nova["etapas"] = et
    return (nova if len(nova) > 1 else None), marcadas


def _frase(marcadas: list, m: dict) -> str:
    return "; ".join(f"{NOMES[k]} {ORIGEM[m[k]['auto']]}" for k in marcadas)


def sincronizar(g, abas_sso: dict, hoje: date | None = None) -> dict:
    """Uma volta: confere todos os serviços em andamento e grava, num salvamento só, o que as fontes marcam. A trava do
    gravador fica presa entre ler e gravar (a etapa que alguém marcou no meio não é apagada pela linha velha).
    {"servicos", "etapas", "ocupado"?}."""
    if not _UMA_VEZ.acquire(blocking=False):
        return {"ocupado": True, "servicos": 0, "etapas": 0}
    try:
        hoje = hoje or datetime.now(_BRT).date()
        with g._trava:
            abas = g.estado["abas"]
            por_view, logs, total = {}, [], 0
            for view, vinculo, linha in _servicos(abas):
                m = marcas(linha, vinculo, abas, abas_sso or {}, hoje)
                nova, marcadas = mudanca(linha, m)
                if nova:
                    por_view.setdefault(view, []).append(nova)
                if marcadas:
                    total += len(marcadas)
                    n = osg.so_digitos(linha.get("numero_os"))
                    logs.append({"em": hoje.isoformat(), "quem": SISTEMA["email"], "acao": "etapa-automatica",
                                 "alvo": vinculo + (f" OS {n}" if n else ""), "obs": _frase(marcadas, m)})
            ops = [{"op": "upsert", "view": v, "linhas": ls} for v, ls in por_view.items()]
            if logs:
                ops.append({"op": "insert", "view": "rf_log", "linhas": logs})
            if ops:
                g.aplicar(ops, SISTEMA, g.estado["versao"], interno=True)
            return {"servicos": sum(len(ls) for ls in por_view.values()), "etapas": total}
    finally:
        _UMA_VEZ.release()
