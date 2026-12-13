"""O Início do setor PCM: a vista (12/12/2026). PURO: recebe a cópia (`pcm._C.ler`) e devolve o que o
`_inicio_pcm.html` desenha. Aqui só se arruma o que as telas donas já contaram (ordenar, cortar nas 8 primeiras, agrupar
por cliente, motivo ou tempo em aberto para o gráfico); número novo não nasce aqui. A parte que não veio sai com
`ok` falso e o motivo, e o template diz "sem leitura agora" no lugar dela (nunca zero)."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from .kit import barras_deitadas, curto, mil, pl

_BRT = timezone(timedelta(hours=-3))
LISTA = 8                                   # "As 8 primeiras de N", como nos outros Inícios
URLS = {"quadro": "/t/pcm/quadro", "fora": "/t/pcm/fora-da-programacao", "insights": "/t/pcm/insights",
        "radar": "/t/pcm/acompanhamento?aba=bkl", "almox": "/t/pcm/pecas", "inventario": "/t/pcm/pecas/inventario",
        "caixa": "/t/comando/caixa-de-entrada?dem=setor"}
U_OS = "/t/comando/conversa/os/"            # a OS no Nexus, como os Insights do PCM a abrem
# o tempo em aberto das OS do Radar, para o gráfico (o Radar começa em mais de 25 dias; as faixas só arrumam a lista dele)
FAIXAS_RADAR = ((60, "{a} a 60 dias"), (90, "61 a 90 dias"), (180, "91 a 180 dias"), (None, "mais de 180 dias"))


def _fora_de(p, padrao: str) -> dict:
    return {"ok": False, "motivo": (p or {}).get("motivo") or padrao}


def _pct(a, b) -> int:
    return round(100 * a / b) if b else 0


def _dias(n) -> str:
    return f"{n} dia{pl(n)}"


def _deitadas(itens, pede=()) -> list[dict]:
    """As barras deitadas do kit, com a marca das que pedem ação (`al`): [(rótulo, valor)] e os rótulos em `pede`."""
    return [dict(b, al=b["r"] in pede) for b in barras_deitadas(itens)]


def _com_outros(pares, n: int, palavra: str) -> list[tuple]:
    """Os `n` primeiros e o resto somado numa barra só ("Outros 2 motivos")."""
    pares = list(pares)
    if len(pares) <= n + 1:
        return pares
    resto = pares[n:]
    return pares[:n] + [(f"Outros {len(resto)} {palavra}", sum(v for _, v in resto))]


def pilhas(itens, w: int = 440, h: int = 80, topo: int = 16) -> dict | None:
    """A geometria das colunas empilhadas: [{"rot", "dica", "valor" (o texto em cima), "partes": [(classe, valor)]}] →
    uma coluna por item, as partes de baixo para cima, todas na escala da maior coluna."""
    itens = list(itens or [])
    if not itens:
        return None
    mx = max(sum(v for _, v in i["partes"]) for i in itens) or 1
    lw = w / len(itens)
    cols = []
    for k, i in enumerate(itens):
        x, l, y, rs = k * lw + lw * .27, lw * .46, topo + h, []
        for cls, v in i["partes"]:
            a = v / mx * h
            if a > 0:
                rs.append({"y": round(y - a, 1), "a": round(max(a - 1, .8), 1), "c": cls})
            y -= a
        cols.append({"x": round(x, 1), "l": round(l, 1), "cx": round(x + l / 2, 1), "yv": round(y - 5, 1), "rs": rs,
                     "valor": i.get("valor", ""), "rot": i["rot"], "dica": i["dica"]})
    return {"w": w, "h": h, "topo": topo, "base": topo + h, "cols": cols}


# ── a semana (Quadro da semana) ──────────────────────────────────────────────────────────
def _semana(p) -> dict:
    if not (p or {}).get("ok"):
        return _fora_de(p, "A programação da semana não foi lida agora.")
    cs = sorted(p["clientes"], key=lambda c: (-c["nao"], -c["n"], c["cliente"]))
    if p.get("futura"):
        # a semana que começa na segunda: tudo nela é "não iniciada", e pintar a coluna inteira da cor de quem pede ação
        # cobraria o que ainda não tem como estar feito. Uma coluna neutra por dia, com as tarefas programadas
        graf = pilhas({"rot": f"{d['dia']} {d['data']}".strip(), "valor": mil(d["n"]),
                       "dica": f"{d['dia']} {d['data']}: {mil(d['n'])} tarefa{'' if d['n'] == 1 else 's'} "
                               f"programada{'' if d['n'] == 1 else 's'}",
                       "partes": [("ip-g-forte", d["n"])]} for d in p["dias"])
    else:
        graf = pilhas({"rot": f"{d['dia']} {d['data']}".strip(), "valor": mil(d["n"]),
                       "dica": f"{d['dia']} {d['data']}: {mil(d['feitas'])} feitas, {mil(d['andamento'])} em andamento e "
                               f"{mil(d['nao'])} não iniciadas, de {mil(d['n'])}",
                       "partes": [("ip-g-forte", d["feitas"]), ("ip-g-leve", d["andamento"]), ("ip-g-aberto", d["nao"])]}
                      for d in p["dias"])
    resto = cs[LISTA:]
    return {"ok": True, "num": p["num"], "week": p["week"], "n": p["n"], "feitas": p["feitas"], "andamento": p["andamento"],
            "pausadas": p["pausadas"], "nao": p["nao"], "pct": _pct(p["feitas"], p["n"]), "pend": p["pend"],
            "rascunho": bool(p.get("rascunho")), "periodo": (f"{p['dias'][0]['data']} a {p['dias'][-1]['data']}" if p["dias"] else ""),
            "graf": graf, "clientes_n": len(cs), "resto_n": len(resto), "resto_nao": sum(c["nao"] for c in resto),
            "linhas": [dict(c, pct=_pct(c["feitas"], c["n"])) for c in cs[:LISTA]],
            "url": URLS["quadro"] + f"?semana={quote(p['week'])}",
            # o filtro de semana (Levi, 12/12/2026: "é sempre bom poder filtrar outras semanas"): a lista digitável,
            # a semana pedida que não existe, e a semana que ainda não começou (o painel não cobra tarefa de segunda)
            "semanas": [s["rot"] for s in p.get("semanas") or []], "filtrada": bool(p.get("filtrada")),
            "nao_achou": p.get("nao_achou") or "", "futura": bool(p.get("futura")), "comeca": p.get("comeca") or "",
            "rot": p.get("rot") or f"Semana {p['num']}"}


# ── fora da programação ──────────────────────────────────────────────────────────────────
def _fora(p) -> dict:
    if not (p or {}).get("ok"):
        return _fora_de(p, "A tela Fora da programação não foi lida agora.")
    tira = sorted((l for l in p["linhas"] if l["tira"]), key=lambda l: (l["desde"], l["os"]))
    dias = [l["dias"] for l in tira if l.get("dias") is not None]
    motivos = Counter(l["motivo"] or "Sem motivo" for l in tira).most_common()
    return {"ok": True, "n": len(tira), "so_app": len(p["linhas"]) - len(tira), "finalizadas": p.get("finalizadas") or 0,
            "usinas": len({l["usina"] for l in tira if l["usina"]}), "mais_antiga": max(dias) if dias else None,
            "gestao_ok": bool(p.get("gestao_ok")), "hb": _deitadas(_com_outros(motivos, 4, "motivos")),
            "linhas": [dict(l, url=U_OS + quote(l["os"]) if l["os"] else "") for l in tira[:LISTA]]}


# ── os Insights do PCM e o Radar de Backlog ──────────────────────────────────────────────
def _religamento(g) -> dict:
    r = g["rel"]
    regua, ls = r["regua"], r["linhas"]
    ate, meio, longe = f"até {regua} dias", f"{regua + 1} a {2 * regua} dias", f"{2 * regua + 1} dias ou mais"
    n_meio = sum(1 for x in ls if x["dias"] <= 2 * regua)
    mx = max((x["dias"] for x in ls), default=0) or 1
    return {"ok": True, "abertas": r["abertas"], "n": r["n"], "regua": regua, "pior": ls[0]["dias"] if ls else None,
            "pior_os": ls[0]["os"] if ls else "",
            "hb": _deitadas([(ate, r["abertas"] - r["n"]), (meio, n_meio), (longe, len(ls) - n_meio)], pede=(meio, longe)),
            "linhas": [dict(x, p=round(x["dias"] / mx * 100, 1), url=U_OS + quote(x["os"])) for x in ls[:LISTA]]}


def _mpm(g) -> dict:
    m = g["mpm"]
    ls = m["linhas"]
    por: dict[str, dict] = {}
    for x in ls:
        c = por.setdefault(x["cliente"] or "Sem cliente", {"cliente": x["cliente"] or "Sem cliente", "usinas": 0, "vencidas": 0})
        c["usinas"] += 1
        c["vencidas"] += x["vencidas"]
    cs = sorted(por.values(), key=lambda c: (-c["usinas"], -c["vencidas"], c["cliente"]))
    graf = pilhas(({"rot": curto(c["cliente"], 9), "valor": mil(c["usinas"]), "partes": [("ip-g-forte", c["usinas"])],
                    "dica": f"{c['cliente']}: {c['usinas']} usina{pl(c['usinas'])} com MPM vencida, "
                            f"{mil(c['vencidas'])} tarefa{pl(c['vencidas'])}"} for c in cs[:LISTA]), w=420)
    return {"ok": True, "n": m["n"], "mes": m["mes"], "vencidas": sum(x["vencidas"] for x in ls), "clientes_n": len(cs),
            "graf": graf, "clientes": cs[:LISTA], "linhas": ls[:LISTA]}


def _radar(g) -> dict:
    b = g["bkl"]
    ls = b["linhas"]
    faixas, antes = [], b["idade"]
    for teto, rot in FAIXAS_RADAR:
        faixas.append((rot.format(a=b["idade"] + 1), sum(1 for o in ls if o["idade"] > antes and (teto is None or o["idade"] <= teto))))
        antes = teto or antes
    tipos = Counter(o["tipo"] or "Sem tipo" for o in ls).most_common()
    clientes = Counter(o["cliente"] or "Sem cliente" for o in ls).most_common(5)
    return {"ok": True, "n": b["n"], "idade": b["idade"], "abertas": b["abertas"], "pior": ls[0]["idade"] if ls else None,
            "pior_os": ls[0]["os"] if ls else "", "hb": _deitadas(faixas), "tipos": _deitadas(_com_outros(tipos, 5, "tipos")),
            "clientes_txt": ", ".join(f"{c} {mil(n)}" for c, n in clientes),
            "linhas": [dict(o, url=U_OS + quote(o["os"])) for o in ls[:LISTA]]}


# ── o almoxarifado ───────────────────────────────────────────────────────────────────────
def _almox(p) -> dict:
    if not (p or {}).get("ok"):
        return _fora_de(p, "O saldo do almoxarifado não foi lido agora.")
    ls = sorted(p["linhas"], key=lambda c: (-c["abaixo"], -c["no_limite"], c["nome"]))
    com = [c for c in ls if c["abaixo"]]
    mx = max((c["abaixo"] for c in ls), default=0) or 1
    return {"ok": True, "abaixo": p["abaixo"], "no_limite": p["no_limite"], "unitario": p["unitario"],
            "almoxarifados": p["almoxarifados"], "com_abaixo": len(com), "ciclo": p.get("ciclo") or "", "aviso": p.get("aviso") or "",
            "hb": _deitadas(_com_outros([(c["nome"], c["abaixo"]) for c in com], 4, "almoxarifados")), "n_linhas": len(ls),
            "linhas": [dict(c, p=round(c["abaixo"] / mx * 100, 1), url=URLS["almox"] + f"#almox-{quote(c['id'])}")
                       for c in ls[:LISTA]]}


# ── as pendências ────────────────────────────────────────────────────────────────────────
def _pendencias(partes: dict, sem: dict) -> list[dict]:
    g, out = partes.get("gestao") or {}, []
    def falta(rot, p, url):
        out.append({"rot": rot, "val": None, "nota": (p or {}).get("motivo") or "sem leitura agora", "url": url, "pede": False})
    if g.get("ok"):
        ho, rol = g["ho"], g["rol"]
        out.append({"rot": "Handover vencido", "val": mil(ho["n"]), "url": URLS["insights"], "pede": bool(ho["n"]),
                    "nota": f"usina{pl(ho['n'])} · a pior, {_dias(ho['pior'])}" if ho["n"] else "nenhuma usina"})
        out.append({"rot": "OS que rolam de semana", "val": mil(rol["n"]), "url": URLS["insights"], "pede": False,
                    "nota": f"{rol['min']} semanas ou mais" if g.get("bd_lido") else "a programação não foi lida agora"})
    else:
        falta("Handover vencido", g, URLS["insights"])
        falta("OS que rolam de semana", g, URLS["insights"])
    s = partes.get("semana") or {}
    if s.get("ok"):
        de = s.get("prox") or {"week": s["week"], "num": s["num"], "pend": s["pend"], "usinas": None}
        out.append({"rot": f"Não coube na semana {de['num']}", "val": mil(de["pend"]), "pede": False,
                    "url": URLS["quadro"] + f"?semana={quote(de['week'])}&pend=1#pendentes",
                    "nota": (f"tarefa{pl(de['pend'])}" + (f" · {de['usinas']} usina{pl(de['usinas'])}" if de["usinas"] else ""))
                    if de["pend"] else "tudo coube"})
    else:
        falta("Não coube na semana", s, URLS["quadro"])
    i = partes.get("inventario") or {}
    if i.get("ok"):
        out.append({"rot": "Inventário a revisar", "val": mil(i["n"]), "url": URLS["inventario"], "pede": bool(i["n"]),
                    "nota": f"contage{pl(i['n'], 'ns') or 'm'} a aprovar" if i["n"] else "nenhuma contagem esperando"})
    else:
        falta("Inventário a revisar", i, URLS["inventario"])
    d = partes.get("demandas") or {}
    if d.get("ok"):
        nota = " · ".join(x for x in ((f"{d['vencidas']} vencida{pl(d['vencidas'])}" if d.get("vencidas") else ""),
                                      (f"{d['vencem']} vence{pl(d['vencem'], 'm')} até amanhã" if d.get("vencem") else ""))
                          if x)
        out.append({"rot": "Demandas para o PCM", "val": mil(d["abertas"]), "url": URLS["caixa"], "pede": bool(d.get("vencidas")),
                    "nota": nota or ("abertas, vindas de outros setores" if d["abertas"] else "nenhuma aberta")})
    else:
        falta("Demandas para o PCM", d, URLS["caixa"])
    return out


def _hora(iso: str) -> str:
    """'2026-12-12T04:30:58Z' → '12/12 às 01:30' (Brasília); a hora sem fuso (a do arquivo da Gestão PCM) sai como veio."""
    try:
        d = datetime.fromisoformat(str(iso or "").replace("Z", "+00:00"))
    except ValueError:
        return ""
    if d.tzinfo is not None:
        d = d.astimezone(_BRT)
    return d.strftime("%d/%m às %H:%M")


def vista(c: dict) -> dict:
    """Tudo o que o `_inicio_pcm.html` desenha, a partir da cópia."""
    if not c.get("lido"):
        return {"lido": False, "espera": True}
    partes = c.get("partes") or {}
    g = partes.get("gestao") or {}
    sem_gestao = _fora_de(g, "A Gestão PCM não foi lida agora.")
    sem = _semana(partes.get("semana"))
    # `renovando`: a cópia entregue venceu e a nova se lê por trás; a página busca o bloco de novo e troca os números
    v = {"lido": True, "espera": bool(c.get("renovando")), "lido_em": c.get("lido_em") or "", "urls": URLS,
         "sem": sem, "fora": _fora(partes.get("fora")),
         "rel": _religamento(g) if g.get("ok") else sem_gestao, "mpm": _mpm(g) if g.get("ok") else sem_gestao,
         "bkl": _radar(g) if g.get("ok") else sem_gestao, "alm": _almox(partes.get("almox")),
         "pend": _pendencias(partes, sem),
         "gestao_em": _hora(g.get("gerado")) if g.get("ok") else "", "gestao_velha": bool(g.get("velha") or g.get("atrasado")),
         "semana_em": _hora((partes.get("semana") or {}).get("gerado")),
         "atrasos": sorted(k for k, p in partes.items() if p.get("atrasado") or p.get("velha"))}
    return v
