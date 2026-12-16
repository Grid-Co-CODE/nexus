"""O Início do setor Performance: do que foi lido (`inicio.copia`) para o que o template desenha (12/12/2026).

PURO (nada de Flask, banco ou rede): só arruma os números, a geometria dos gráficos e os endereços das telas donas. O
desenho é o esboço 3 que o Levi aprovou (docs/mockups/inicio-performance na Plataforma): seis painéis de KPI + gráfico em
duas fileiras ("Agora" e o mês), cada um abre a gaveta com a tabela e o link da tela dona, e a faixa das pendências.
Regras do desenho que valem aqui (Levi): o parecer e os números na frente, o detalhe no clique; número neutro, a cor só
no que pede ação; KPI no tamanho dos Chamados; sem emoji e sem movimento.
"""
from __future__ import annotations

from urllib.parse import quote, urlencode

from ..inicio.kit import MESES, barras_deitadas, dia_mes, mil, pl, serie_do_mes, virg
from ..inicio.kit import curto as _curto

ORDEM = {"critico": 0, "alerta": 1, "ok": 2, "neutro": 3}
T_ANALISE, T_SALA = "analise-das-usinas", "sala-de-controle"
U_FUROS, U_ETM, U_VALIDACAO = "/t/performance/coletas/furos-de-coleta", "/t/performance/etm", "/t/performance/validacao"
U_DEMANDAS = "/t/comando/caixa-de-entrada?dem=setor"
CURTO_DO_FURO = {"ger": "Geração (inversor)", "ipoa": "IPOA", "ghi": "GHI"}


def na_moldura(tela: str, caminho: str = "", **q) -> str:
    """O endereço de uma tela da plataforma na moldura do Nexus; com `caminho`, já na usina (o `?p=` da moldura só aceita
    caminho do mapa e sem espaço: o nome da usina vai codificado por dentro)."""
    base = f"/t/performance/{tela}"
    if not caminho:
        return base
    dentro = caminho + ("?" + urlencode({k: v for k, v in q.items() if v}, quote_via=quote) if q else "")
    return base + "?" + urlencode({"p": dentro})


def u_analise(usina: str, mes: str) -> str:
    return na_moldura(T_ANALISE, "/painel/analise-das-usinas", usina=usina, mes=mes)


def u_sala(usina: str, aba: str = "") -> str:
    return na_moldura(T_SALA, "/painel/sala-de-controle", usina=usina, aba=aba)


# ── os gráficos (só a geometria; o template escreve o SVG): as barras por dia e as deitadas vêm do kit ──
def colunas_do_pr(clientes) -> dict | None:
    """Uma coluna por cliente com PR: o PR com expurgos contra a meta (a linha tracejada, a 100% da meta), na cor da
    régua da Análise das usinas."""
    com = [c for c in clientes or [] if c.get("prx") is not None and c.get("meta")]
    if not com:
        return None
    w, h, topo = 560, 92, 16
    lw = w / len(com)
    cols = []
    for i, c in enumerate(com):
        r = c["prx"] / c["meta"]
        alt = max(min(r, 1.2) / 1.2 * h, 2)
        cols.append({"x": round(i * lw + lw * .22, 1), "l": round(lw * .56, 1), "cx": round(i * lw + lw / 2, 1),
                     "y": round(topo + h - alt, 1), "a": round(alt, 1), "sinal": c.get("sinal") or "neutro",
                     "v": virg(c["prx"], 0) + "%", "nome": _curto(c["cliente"], 11),
                     "dica": f"{c['cliente']}: PR com expurgos {virg(c['prx'])}% · meta {virg(c['meta'])}% · "
                             f"{c.get('abaixo', 0)} de {c.get('com_pr', 0)} usinas abaixo da meta"})
    return {"w": w, "h": h, "topo": topo, "ymeta": round(topo + h - h / 1.2, 1), "cols": cols,
            "sem_pr": len(clientes or []) - len(com)}


def colunas_dos_furos(clientes) -> dict | None:
    """O peso do furo por cliente (dias com furo ÷ dias verificados), só os que têm furo, na escala do maior."""
    com = [c for c in clientes or [] if c.get("dias")]
    if not com:
        return None
    w, h = 560, 120
    mx = max(c["peso"] for c in com) or 1
    lw = w / len(com)
    cols = []
    for i, c in enumerate(com):
        alt = max(c["peso"] / mx * h, 1.5)
        cols.append({"x": round(i * lw + lw * .2, 1), "l": round(lw * .6, 1), "cx": round(i * lw + lw / 2, 1),
                     "y": round(h - alt + 14, 1), "a": round(alt, 1), "v": virg(c["peso"] * 100, 0) + "%",
                     "nome": _curto(c["cliente"], 8),
                     "dica": f"{c['cliente']}: {mil(c['dias'])} dia{pl(c['dias'])} de usina com furo em {c['com']} de "
                             f"{c['usinas']} usina{pl(c['usinas'])}"})
    return {"w": w, "h": h, "cols": cols}


# ── cada painel ────────────────────────────────────────────────────────────────────────
def _trackers(t, mes) -> dict:
    if not t or not t.get("ok"):
        return {"ok": False, "motivo": (t or {}).get("motivo") or ""}
    linhas = t.get("linhas") or []
    mx = max((x["n"] for x in linhas), default=1) or 1
    return dict(t, graf=serie_do_mes(t.get("serie")), outros=max(t["total"] - t["sem"], 0),
                linhas=[dict(x, p=round(x["n"] / mx * 100, 1), url=u_sala(x["usina"], "trk")) for x in linhas])


def _strings(s, mes) -> dict:
    if not s or not s.get("ok"):
        return {"ok": False, "motivo": (s or {}).get("motivo") or ""}
    linhas = s.get("linhas") or []
    mx = max((x["n"] for x in linhas), default=1) or 1
    return dict(s, graf=serie_do_mes(s.get("serie")),
                linhas=[dict(x, p=round(x["n"] / mx * 100, 1), url=u_sala(x["usina"], "str")) for x in linhas])


def _comunicacao(c) -> dict:
    if not c or not c.get("ok"):
        return {"ok": False, "motivo": (c or {}).get("motivo") or ""}
    def ultima(t):
        t = str(t or "")
        return f"{dia_mes(t)} às {t[11:16]}" if len(t) >= 16 else ""
    return dict(c, hb=barras_deitadas((x["cliente"], x["n"]) for x in c.get("por_cliente") or []),
                linhas=[dict(x, ultima=ultima(x.get("ultima")), url=u_sala(x["usina"])) for x in c.get("linhas") or []])


def _pct_calc(v) -> str:
    """O PR calculado que não vale, com o milhar e o sinal de menos: -5677.2 → '−5.677,2%'."""
    t = f"{abs(v):,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return ("−" if v < 0 else "") + t + "%"


def _dica_da_usina(q, cliente) -> str:
    """A dica do quadrado: 'usina|linha 2|linha 3' (o inicio-setor.js separa pelo '|')."""
    nome = str(q.get("u") or "").replace("|", "/")
    if q.get("anom"):   # o PR que não vale (plataforma, 15/12/2026): a causa no lugar do "sem PR no mês"
        return f"{nome} · {cliente}|PR anômalo: {q['anom']}|fora do PR do cliente; a causa e o PR calculado na Análise"
    if q.get("pend"):
        return f"{nome} · {cliente}|PR com expurgos em cálculo"
    if q.get("prx") is None or not q.get("meta"):
        return f"{nome} · {cliente}|sem PR no mês"
    l2 = f"PR com expurgos {virg(q['prx'])}% · meta {virg(q['meta'])}%"
    if q.get("quedas"):
        return (f"{nome} · {cliente}|{l2}|PR medido {virg(q['pr'])}% · o expurgo de {q['quedas']} queda"
                f"{pl(q['quedas'])} da rede devolveu {virg(q.get('exp') or 0)} MWh")
    return f"{nome} · {cliente}|{l2}|sem queda da rede no COS: o PR com expurgos é o PR medido"


def _resultado(r, mes) -> dict:
    if not r or not r.get("ok"):
        return {"ok": False, "motivo": (r or {}).get("motivo") or ""}
    clientes = []
    for i, c in enumerate(r.get("clientes") or []):
        tem = c.get("prx") is not None and c.get("meta")
        quad = sorted(c.get("usinas") or [], key=lambda q: (ORDEM.get(q.get("sx"), 3), str(q.get("u"))))
        clientes.append({
            "i": i, "cliente": c["cliente"], "n": c.get("n", 0), "sinal": c.get("sinal") or "neutro",
            "prx": (virg(c["prx"]) + "%") if tem else "", "meta": (virg(c["meta"]) + "%") if c.get("meta") else "",
            "enche": round(min(c["prx"] / c["meta"], 1.2) / 1.2 * 100, 1) if tem else 0,
            "abaixo": c.get("abaixo", 0), "com_pr": c.get("com_pr", 0), "pend": c.get("pend", 0),
            "exp": mil(c["exp"]) if (c.get("exp") or 0) >= 1 else "",
            "at": (virg(c["at"], 0) + "%") if c.get("at") is not None else "",
            "quad": [{"sx": q.get("sx") or "neutro", "dica": _dica_da_usina(q, c["cliente"])} for q in quad],
            "impacto": [{
                "u": x["u"], "url": u_analise(x["u"], mes), "falta": virg(x["falta"]) + " MWh",
                "at": (virg(x["at"], 0) + "%") if x.get("at") is not None else "",
                "prx": (virg(x["prx"]) + "%") if x.get("prx") is not None else "",
                "meta": (virg(x["meta"]) + "%") if x.get("meta") else "", "pend": bool(x.get("pend")),
                "of": ({"t": x["of"].get("t") or "", "mwh": virg(x["of"].get("mwh") or 0), "txt": x["of"].get("txt") or ""}
                       if x.get("of") else None)} for x in c.get("impacto") or []]})
    return {"ok": True, "n": r["n"], "com_pr": r["com_pr"], "abaixo": r["abaixo"], "pend": r.get("pend", 0),
            "abaixo_sem_expurgo": r.get("abaixo_sem_expurgo"), "com_expurgo": r.get("com_expurgo", 0),
            "exp": mil(r.get("exp") or 0), "at": (virg(r["at"], 0) + "%") if r.get("at") is not None else "",
            "cols": colunas_do_pr(r.get("clientes")), "clientes": clientes}


def _suspeitos(s, mes) -> dict:
    """A régua do dado suspeito é da plataforma, e vem ESCRITA por ela (`barras`, `regua_txt` e o `rel` de cada linha):
    o PR medido sobre a meta de PR (Levi, 12/12/2026: "Esse PR é calculado com geração e IPOA real. Se tiver alguma
    divergência pode ser falha nos dados"). A plataforma de antes dessa correção mandava a geração sobre o P50, sem os
    rótulos: enquanto for ela no ar, o painel diz o que ELA contou (a régua antiga), e não o que o Nexus espera."""
    if not s or not s.get("ok"):
        return {"ok": False, "motivo": (s or {}).get("motivo") or ""}
    g = s.get("regua") or {}
    pela_meta = bool(s.get("barras"))
    if pela_meta:
        barras = [(str(r), n) for r, n in s["barras"]]
        frase, coluna = str(s.get("regua_txt") or ""), "PR sobre a meta"
        nota = "Dado suspeito: o PR medido (geração e irradiância reais, sem expurgo) é comparado com a meta de PR da usina."
    else:
        pr, alto, baixo = (virg(g.get(k) or 0, 0) for k in ("pr", "at_alto", "at_baixo"))
        barras = [(f"PR acima de {pr}%", s.get("pr_alto", 0)), (f"Geração acima de {alto}%", s.get("at_alto", 0)),
                  (f"Geração abaixo de {baixo}%", s.get("at_baixo", 0))]
        frase = (f"PR acima de {pr}%, geração acima de {alto}% da meta ou geração abaixo de {baixo}% da meta "
                 "(a meta de geração é o P50 do mês)")
        coluna, nota = "Geração × P50", "Dado suspeito: a geração é comparada com o P50 do mês."
    linhas = []
    for x in s.get("linhas") or []:
        rel = x.get("rel") if pela_meta else x.get("at")
        linhas.append({
            "u": x["u"], "c": x.get("c") or "", "url": u_analise(x["u"], mes), "motivos": " · ".join(x.get("motivos") or []),
            "pr": (virg(x["pr"]) + "%") if x.get("pr") is not None else "",
            # o PR que não vale (plataforma, 15/12/2026): o traço, o número calculado ao lado e a causa inteira no título
            "calc": _pct_calc(x["pr_calc"]) if x.get("pr") is None and x.get("pr_calc") is not None else "",
            "causa": str(x.get("causa_txt") or ""),
            "meta": (virg(x["meta"]) + "%") if x.get("meta") else "",
            "rel": (virg(rel, 0) + "%") if rel is not None else "", "pend": bool(x.get("pend")),
            "sabe": (f"{x['quedas']} queda{pl(x['quedas'])} da rede · {virg(x.get('exp') or 0)} MWh" if x.get("quedas") else "")})
    return dict(s, linhas=linhas, frase=frase, coluna=coluna, nota=nota, hb=barras_deitadas(barras))



def _furos(f) -> dict:
    if not f or not f.get("ok"):
        return {"ok": False, "motivo": (f or {}).get("motivo") or ""}
    mes = str(f.get("mes") or "")
    nome_mes = MESES[int(mes[5:7]) - 1] if len(mes) == 7 and mes[5:7].isdigit() and 1 <= int(mes[5:7]) <= 12 else ""
    return dict(f, peso_txt=virg((f.get("peso") or 0) * 100, 0) + "%", nome_mes=nome_mes,
                ate=f"{int(f.get('ate_dia') or 0):02d}/{mes[5:7]}", dias_txt=mil(f.get("dias") or 0),
                toda_txt=mil(f.get("toda") or 0),
                # no painel o nome curto (o inteiro não cabe na barra); a tabela da gaveta traz o nome inteiro
                hb=barras_deitadas((CURTO_DO_FURO.get(t["id"], t["nome"]), t["dias"]) for t in f.get("tipos") or []),
                cols=colunas_dos_furos(f.get("clientes")),
                tipos=[dict(t, dias_txt=mil(t["dias"])) for t in f.get("tipos") or []])


def _pendencias(p, nx) -> list[dict]:
    """A faixa de baixo: o que espera alguém. Cada bloco leva à tela dona; o que não veio diz que não veio (não vira 0).
    A cor fica só na demanda vencida (Levi: número neutro, a cor só no que pede ação): três números coloridos em fila
    não dizem qual olhar primeiro."""
    out = []
    ch = (p or {}).get("chamados_trk") or {}
    if ch.get("ok"):
        out.append({"rot": f"Chamados de tracker há mais de {ch.get('dias_regua', 30)} dias", "val": mil(ch["velhos"]),
                    "nota": f"de {mil(ch['abertos'])} abertos" + (f" · o mais antigo, {ch['mais_antigo']} dias"
                                                                 if ch.get("mais_antigo") else ""),
                    "url": na_moldura(T_SALA), "pede": False})
    else:
        out.append({"rot": "Chamados de tracker em aberto", "val": None, "nota": ch.get("motivo") or "sem leitura agora",
                    "url": na_moldura(T_SALA), "pede": False})
    e = (nx or {}).get("etm") or {}
    if e.get("ok"):
        partes = [f"{e[k]} {r}" for k, r in (("sug", "sugerido" + pl(e.get("sug"))), ("abe", "aberto" + pl(e.get("abe"))),
                                             ("con", "a conferir")) if e.get(k)]
        out.append({"rot": "Casos de ETM esperando o analista", "val": mil(e["n"]),
                    "nota": " · ".join(partes) or "nenhum na vez do analista", "url": U_ETM, "pede": False})
    else:
        out.append({"rot": "Casos de ETM esperando o analista", "val": None, "nota": e.get("motivo") or "sem leitura agora",
                    "url": U_ETM, "pede": False})
    d = (nx or {}).get("demandas") or {}
    if d.get("ok"):
        nota = " · ".join(x for x in ((f"{d['vencidas']} vencida{pl(d['vencidas'])}" if d.get("vencidas") else ""),
                                      (f"{d['vencem']} vence{pl(d['vencem'], 'm')} até amanhã" if d.get("vencem") else ""))
                          if x)
        out.append({"rot": "Demandas para a Performance", "val": mil(d["abertas"]),
                    "nota": nota or ("abertas, vindas de outros setores" if d["abertas"] else "nenhuma aberta"),
                    "url": U_DEMANDAS, "pede": bool(d.get("vencidas"))})
    else:
        out.append({"rot": "Demandas para a Performance", "val": None, "nota": d.get("motivo") or "sem leitura agora",
                    "url": U_DEMANDAS, "pede": False})
    return out


def vista(c: dict) -> dict:
    """Tudo o que o `_inicio_performance.html` desenha, a partir da cópia (`inicio.copia`)."""
    p, nx = c.get("plataforma") or {}, c.get("nexus") or {}
    mes = str(p.get("mes") or "")
    exp, fr = p.get("expurgo") or {}, p.get("frescor") or {}
    v = {
        "lido": bool(c.get("lido")), "motivo": c.get("motivo") or "", "lido_em": c.get("lido_em") or "",
        "tem_plataforma": bool(p), "mes": mes,
        "nome_mes": MESES[int(mes[5:7]) - 1].capitalize() if len(mes) == 7 and mes[5:7].isdigit() else "",
        "ate": dia_mes((fr.get("periodo") or ["", ""])[-1]),
        "trk": _trackers(p.get("trackers"), mes), "str": _strings(p.get("strings"), mes),
        "com": _comunicacao(p.get("comunicacao")), "res": _resultado(p.get("resultado"), mes),
        "sus": _suspeitos(p.get("suspeitos"), mes), "fur": _furos(nx.get("furos")),
        "pend": _pendencias(p, nx), "expurgo": exp, "frescor": fr,
        "urls": {"sala": na_moldura(T_SALA), "analise": na_moldura(T_ANALISE), "validacao": U_VALIDACAO, "furos": U_FUROS},
    }
    # a página busca o bloco de novo enquanto falta algo que ainda vai chegar: a 1ª leitura, o PR com expurgos em
    # cálculo na plataforma, a conta dos furos rodando, a cópia vencida que se relê por trás (`renovando`, 13/12/2026)
    v["espera"] = (not v["lido"] or bool(c.get("renovando")) or bool(exp.get("montando")) or bool(v["res"].get("pend"))
                   or bool((nx.get("furos") or {}).get("calculando")) or (v["lido"] and not nx))
    return v
