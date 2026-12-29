"""O técnico diz por que a tarefa não foi feita (29/12/2026). Levi: "Deve ser possível o técnico justificar o motivo de não ter
feito certa tarefa que nem fazem no nexus field".

É a mesma justificativa do Nexus Field (`pcm/motivos_app.py`): o mesmo livro, os mesmos motivos, a origem "app" e o código da
pessoa, e vale na hora (o motivo que tira a tarefa da programação tira). Só da OS da equipe: de uma usina dela ou programada para
alguém dela. A nota da OS no Fracttal não sai daqui: quem a escreve no Field é o App, com o login do técnico."""
from __future__ import annotations

from flask import current_app

from ...campo import tecnicos
from ...pcm import motivos as M
from ...pcm import telas as PT
from . import dados

# como o Nexus Field mostra estes motivos ao técnico (o cadastro diz de quem é a vez, do lado do PCM)
FRASES = {1: "Preciso de apoio do setor engenharia", 3: "Preciso de apoio do setor performance", 9: "Priorizei outras atividades"}


def _da_equipe(b, eq: dict, os_: int, tarefas: list[dict]) -> bool:
    if any(b.lig.usina(t["usina"], t["codigo"])[0] in eq["usinas"] for t in tarefas):
        return True
    return dados._tecnico_da_programacao(b).get(os_, ("", None, ""))[1] in eq["pessoas"]


def abrir(b, pid: int, uids: set[int], os_: int) -> dict | None:
    """{"os", "usina", "tarefas": [{"nome", "motivo", "desde", "obs"}], "motivos": [(id, frase)], "erro"}: as tarefas abertas da
    OS, uma por nome (`telas.tarefas_da_os`), com o motivo que já têm. None = não é da equipe dele, ou não há tarefa aberta."""
    cfg = current_app.config
    ts = PT.tarefas_da_os(cfg, os_)
    if not ts or not _da_equipe(b, dados.equipe(b, pid, uids), os_, ts):
        return None
    est = M.ler(cfg)
    marcas = _marcas(cfg, est, os_)
    tarefas = []
    for t in ts:
        m = (marcas.get(M.norm(t["tarefa"])) or [None])[0]
        tarefas.append({"nome": t["tarefa"], "motivo": m["motivo"] if m else "", "obs": m["obs"] if m else "",
                        "desde": PT._marca_curta(m)["desde"] if m else ""})
    return {"os": os_, "usina": dados.usina_curta(ts[0]["usina"]), "tarefas": tarefas, "erro": est.get("erro") or "",
            "motivos": [(m["id"], FRASES.get(m["id"], m["nome"])) for m in M.ativos(est)], "obs_max": M.OBS_MAX}


def _marcas(cfg, est: dict, os_: int) -> dict[str, list[dict]]:
    """{tarefa normalizada: as marcas que valem nela, a mais nova primeiro} de uma OS."""
    out: dict[str, list] = {}
    for k, m in M.vigentes(cfg, est).items():
        if not k.startswith("_") and m["os"] == str(os_):
            out.setdefault(M.norm(m["tarefa"]), []).append(m)
    for ms in out.values():
        ms.sort(key=lambda m: str(m["desde"]), reverse=True)
    return out


def gravar(b, eu: dict, uids: set[int], os_: int, form) -> tuple[str, str] | None:
    """O aviso da tela, ("ok" ou "erro", frase); None = a OS não é da equipe dele. `acao=tirar` tira o motivo das tarefas
    escolhidas. A marca vai pela OS (vale em todos os ativos); a que já existe num ativo só é trocada junto, porque a do ativo
    vence a da OS e o motivo novo não apareceria."""
    cfg = current_app.config
    ts = PT.tarefas_da_os(cfg, os_)
    if not ts or not _da_equipe(b, dados.equipe(b, eu["pessoa_id"], uids), os_, ts):
        return None
    tirar = form.get("acao") == "tirar"
    motivo = None if tirar else str(form.get("motivo_id") or "").strip()
    if motivo == "":
        return "erro", "Escolha o motivo."
    quais = {M.norm(x) for x in form.getlist("tarefa") if x.strip()}
    ts = [t for t in ts if M.norm(t["tarefa"]) in quais]
    if not ts:
        return "erro", "Escolha a tarefa."
    est = M.ler(cfg)
    if est.get("erro"):
        return "erro", "Não consegui ler os motivos agora. Nada foi gravado: tente de novo em instantes."
    marcas = _marcas(cfg, est, os_)
    quem = {"usuario": {"nome": eu["nome"]}, "origem": "app", "quem_hmac": tecnicos.codigo(current_app, eu["pessoa_id"]) or None}
    pedidos = []
    for t in ts:
        codigos = {m["codigo"] for m in marcas.get(M.norm(t["tarefa"])) or ()} | (set() if tirar else {""})
        base = {k: v for k, v in t.items() if k not in ("semana", "codigo")}
        pedidos += [{"tarefa": {**base, "codigo": c}, "motivo_id": motivo, "obs": "" if tirar else str(form.get("obs") or ""),
                     "semana": t["semana"], **quem} for c in sorted(codigos)]
    rs = M.marcar_lote(cfg, pedidos) if pedidos else []
    gravou = any(not isinstance(r, BaseException) and r["gravou"] for r in rs)
    if gravou:
        PT._publicar_arquivo(cfg)
    erros = list(dict.fromkeys(str(r) if isinstance(r, M.Recusada) else "Não consegui gravar agora: tente de novo em instantes."
                               for r in rs if isinstance(r, BaseException)))
    if erros:
        return "erro", " ".join(erros)
    if not gravou:
        return "ok", "Nada mudou."
    return "ok", f"Motivo {'tirado da' if tirar else 'marcado na'} OS {os_}."
