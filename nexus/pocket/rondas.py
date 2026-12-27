"""As Rondas no Nexus Pocket (27/12/2026): o JSON do celular, sobre as contas que a tela Rondas já faz.
Nada daqui lê o banco nem o Fracttal: recebe `visao.rondas().dados` e `ronda_checklist.respostas()`, e quem os pede é a rota
(`torres/campo/rondas_pocket_tela.py`). As linhas recebidas são da memória que as outras telas usam: nenhuma muda aqui.
A ronda é achada pelo `ronda_id` do fato, e não pelo número da OS: a ronda sem OS e a avulsa não têm número, e duas rondas
podem ter o mesmo."""
from datetime import timedelta

from ..campo import ronda_avulsa, visao

DIAS_LISTA, DIAS_MAX, DIAS_USINA = 7, 30, 90      # a lista abre curta; a usina mostra os 90 dias que o livro do App guarda
RESPOSTAS = ("sujidade", "vegetacao", "vala", "sensores_sujos")


# ── as cores da tela Rondas ("" = a cor do texto) ────────────────────────────────────────────────────────────
def tom_nota(n) -> str:
    lim = visao._limites()
    return "" if n is None or n >= lim["ronda_exemplar_q"] else "alerta" if n >= lim["ronda_atencao_q"] else "critico"


def tom_dias(d) -> str:
    lim = visao._limites()
    return "critico" if d >= lim["usina_dias_critico"] else "alerta" if d >= lim["usina_dias_atencao"] else ""


def tom_nivel(n) -> str:
    return {5: "critico", 4: "alerta"}.get(n, "")


def tom_vala(v) -> str:
    return {4: "critico", 2: "alerta"}.get(visao.PESO_VALA.get(visao._norm_txt(v)), "")


# ── uma ronda ────────────────────────────────────────────────────────────────────────────────────────────────
def checklist(r, respostas) -> dict | None:
    """As respostas da ronda, ou None. A OS lida com um texto sem as respostas volta do `ler_nota` como um dicionário de
    None, que o `visao.resposta_da_ronda` toma por resposta e com ele esconde a que o App mandou no livro."""
    for x in (visao.resposta_da_ronda(r, respostas), r.get("checklist") or {}):
        if any(x.get(k) for k in RESPOSTAS):
            return {"sujidade": x.get("sujidade"), "tom_sujidade": tom_nivel(x.get("sujidade")),
                    "vegetacao": x.get("vegetacao"), "tom_vegetacao": tom_nivel(x.get("vegetacao")),
                    "vala": x.get("vala") or "", "tom_vala": tom_vala(x.get("vala")),
                    "sensores_sujos": list(x.get("sensores_sujos") or [])}
    return None


def _os(r) -> str:
    """O número da OS que abre o card, ou "" (a "não criada" pode trazer um número no livro, e ele não vale)."""
    return r["os"] if r.get("os") and not r["sem_os"] else ""


def _linha(r) -> dict:
    return {"id": r["ronda_id"], "usina_id": r["usina_id"], "usina": r["usina"], "data": r["data"], "ini": r["ini_hm"],
            "fim": r["fim_hm"], "tecnico": r["tecnico"] or "", "nota": r["nota"], "tom": tom_nota(r["nota"]),
            "avulsa": bool(r.get("avulsa"))}


def _desde(todas, hoje, dias) -> list[dict]:
    """As rondas dos últimos `dias`, hoje incluído, da mais recente para a mais antiga (a ordem que já vem). O corte tira
    também as antigas da carga única e a sem dia ("")."""
    piso = (hoje - timedelta(days=dias - 1)).isoformat()
    return [r for r in todas if r["data"] >= piso]


# ── as telas ─────────────────────────────────────────────────────────────────────────────────────────────────
def lista(dados, hoje, dias=DIAS_LISTA, serve=lambda x: True) -> dict:
    """As últimas rondas e as usinas sem ronda há 7 dias ou mais, das que têm a ronda cobrada. `serve(x)`: o filtro de quem
    entrou, sobre a linha da ronda e a da usina. `dias` None = nunca teve ronda."""
    return {"hoje": hoje.isoformat(), "dias": dias,
            "ultimas": [_linha(r) for r in _desde(dados["todas"], hoje, dias) if serve(r)],
            "sem_ronda": [{"usina_id": c["usina_id"], "usina": c["usina"], "dias": c["dias"] if c["ultima"] else None,
                           "ultima": c["ultima"], "tom": tom_dias(c["dias"])}
                          for c in dados["cobertura"] if c["dias"] >= visao.DIAS_SEM_RONDA_ALERTA and serve(c)]}


def da_usina(dados, respostas, usina_id, hoje) -> dict:
    """A usina e as rondas dela em 90 dias. `usina` None: não está mobilizada no Registro mestre."""
    c = next((x for x in dados["mobilizadas"] if x["usina_id"] == usina_id), None)
    rondas = []
    for r in _desde(dados["todas"], hoje, DIAS_USINA):
        if r["usina_id"] == usina_id:
            ck = checklist(r, respostas) or {}
            rondas.append({**_linha(r), **{k: ck.get(k) for k in ("sujidade", "vegetacao")}})
    os_ = (c or {}).get("ultima_os")
    return {"hoje": hoje.isoformat(), "rondas": rondas, "usina": c and {
        "id": usina_id, "nome": c["usina"], "cobrada": c["cobrada"], "dias": c["dias"] if c["ultima"] else None,
        "ultima": c["ultima"], "tom": tom_dias(c["dias"]) if c["cobrada"] else "",
        # a última OS de qualquer tipo fechada pelo App (90 dias): diz se alguém foi lá, mesmo sem ronda
        "ultima_os": os_ and {"os": os_["os"], "data": os_["data"], "tipo": os_["tipo"], "tecnico": os_["tecnico"]}}}


def uma(dados, ronda_id) -> dict | None:
    return next((r for r in dados["todas"] if r["ronda_id"] == ronda_id), None)


def detalhe(r, respostas, validacoes=()) -> dict:
    """Tudo da ronda, menos as fotos (`tem_fotos` diz se vale pedir). `validacoes`: `dados["validacoes"]`, os níveis que um
    colega revisou pelas fotos; o do dia da ronda vale por cima do que o técnico respondeu."""
    ck, os_, dur = checklist(r, respostas), _os(r), r["dur_min"]
    v = visao._validacao_do_dia(validacoes).get((r["usina_id"], r["data"]))
    return {**_linha(r), "tipo": r["tipo"], "dur_min": dur,
            "tom_dur": "critico" if dur is not None and dur < visao._limites()["ronda_dur_min"] else "",
            "checklist": ck, "checklist_aviso": "" if ck else (
                "Ronda sem OS: o checklist fica só no App." if not os_ else
                f"A OS {os_} não traz as respostas do checklist." if os_ in respostas else
                f"A OS {os_} ainda não foi lida no Fracttal: o checklist aparece quando o Nexus a ler."),
            "revisada": v and {"sujidade": v["sujidade"], "vegetacao": v["vegetacao"]},
            "trackers": {"apontados": r["trk_apontados"], "respondidos": r["trk_respondidos"]} if r["trk_apontados"] else None,
            "pendencias": ([visao.motivo_sem_os(r["situacao_os"])] if r["sem_os"] else [])
            + [f.strip() for f in r["falhas"].split(";") if f.strip()],
            "comentario": r.get("comentario") or "", "os": os_,
            "os_texto": "Ronda avulsa" if r.get("avulsa") else "Sem OS" if r["sem_os"] else
            "Sem OS (regra do cliente)" if r["sem_os_cliente"] else os_,
            "tem_fotos": bool(os_ or r.get("fotos_ref")), "fotos_aviso": "" if os_ or r.get("fotos_ref") else sem_fotos(r)}


# ── as fotos ─────────────────────────────────────────────────────────────────────────────────────────────────
def sem_fotos(r) -> str:
    """Por que a ronda não mostra foto nenhuma."""
    if r.get("avulsa"):
        return ronda_avulsa.EXPLICACAO
    if r.get("fotos_ref"):
        return "Ronda sem OS: as fotos ficam no App (o Nexus está sem a chave para buscá-las)."
    return "Ronda sem OS no Fracttal: as fotos ficam só no App."


def fotos(grupos, endereco, vazio) -> dict:
    """Os grupos do `ronda_fotos.grupos` numa lista só: sujidade, vegetação e as demais por tipo, sem os vazios.
    `endereco(i, **args)` monta o endereço da foto `i`; o link assinado do Fracttal nunca sai do servidor."""
    gs = [{"titulo": g["titulo"].split(":", 1)[0],        # "Sensores: piranômetros e albedômetro" → "Sensores"
           "fotos": [{"mini": endereco(f["i"], mini=1, v=f["v"]), "tela": endereco(f["i"], v=f["v"]), "legenda": f["desc"],
                      "rotulo": f["rotulo"], "resposta": f["resposta"]} for f in g["fotos"]]}
          for g in [*grupos[:2], *grupos[2]["tipos"]] if g["fotos"]]
    n = sum(len(g["fotos"]) for g in gs)
    return {"total": n, "grupos": gs, "aviso": "" if n else vazio}
