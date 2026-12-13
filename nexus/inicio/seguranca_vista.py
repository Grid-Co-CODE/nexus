"""O Início do setor Segurança: da cópia ao que o bloco desenha (12/12/2026). PURO: sem Flask, sem banco, sem rede.

Levi, 12/12/2026: "já começa a montar o de chamados e o de segurança [...] eu quero que siga esse mesmo padrão visual";
e, antes de descansar: "Faz o esboço. Monta tudo, deixa pronto. E aí, se eu quiser mudar alguma coisa, eu mudo."

Cada painel sai de UMA parte da cópia (`seguranca.FONTES`), e cada parte é a leitura da tela dona: aqui só se agrupa e
se escreve. A parte que não veio vira `{"ok": False, "motivo": ...}` e o bloco diz "sem leitura agora"; nada vira zero.
Os endereços são os do menu da torre Segurança · HSEQ (o teste confere um a um); o template passa cada um pelo
`|na_raiz`.
"""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta
from urllib.parse import urlencode

from .kit import MESES, barras_deitadas, curto, dia_mes, mil, pl, serie_do_mes

T = "/t/hseq"
U_APR_PT, U_EXT, U_EPI, U_MESA = f"{T}/apr-pt", f"{T}/extintores", f"{T}/epi", f"{T}/mesa"
PRIMEIRAS = 8                   # as linhas da tabela da gaveta ("As 8 primeiras de N")
DIAS_SERIE = 30                 # as barras por dia: os últimos 30 dias (31 barras ainda se leem, como no mês da Performance)
MESES_A_FRENTE = 6              # as colunas do que vence: o mês de agora e os cinco seguintes
# há quanto tempo a PT espera o De acordo (o esboço: até 1 dia, 2 a 3, 4 a 7, mais de 7), pela idade que a APR e PT mostra
FAIXAS_PT = ("Até 1 dia", "De 1 a 3 dias", "De 3 a 7 dias", "Mais de 7 dias")
FAIXAS_CONF = (("ate60", "De 31 a 60 dias"), ("ate90", "De 61 a 90 dias"), ("mais90", "Mais de 90 dias"),
               ("nunca", "Nunca conferidos"))
# o nome de cada fonte da Mesa na frase "a soma saiu sem ..." (as chaves de `torres.hseq._pendencias()["erros"]`)
PARTES_DA_MESA = {"pts": "as PTs", "ext": "os extintores", "epi": "as luvas"}


def _u(caminho: str, ancora: str = "", **q) -> str:
    """O endereço da tela dona com o filtro dela (o vazio não vai)."""
    q = {k: v for k, v in q.items() if v}
    return caminho + ("?" + urlencode(q) if q else "") + ancora


def espera(minutos) -> str:
    """Quanto tempo a PT espera, nas palavras da Mesa da Segurança (`torres.hseq._espera`): minutos, horas e, de 2
    dias em diante, dias."""
    m = int(minutos or 0)
    return f"{m} min" if m < 60 else (f"{m // 60} h" if m < 48 * 60 else f"{m // 1440} dias")


def _data(iso) -> str:
    """'2026-12-11' → '11/12/2026'."""
    t = str(iso or "")
    return f"{t[8:10]}/{t[5:7]}/{t[:4]}" if len(t) >= 10 else ""


def _mes_ano(iso) -> str:
    """'2026-08-31' → 'ago/2026' (a validade do extintor é do mês)."""
    t = str(iso or "")
    return f"{MESES[int(t[5:7]) - 1][:3]}/{t[:4]}" if len(t) >= 7 and t[5:7].isdigit() else ""


def _nao(parte) -> dict:
    return {"ok": False, "motivo": (parte or {}).get("motivo") or ""}


def colunas(itens, w: int = 560, h: int = 92, topo: int = 16) -> dict | None:
    """Colunas por categoria, na escala da maior: [(rótulo, valor, sinal, dica)] → a geometria que a macro `colunas` do
    bloco desenha. O kit comum ainda não tem esta (a Performance desenha as dela contra a meta); se outro setor
    precisar, ela sobe para `nexus/inicio/kit.py`."""
    itens = list(itens or [])
    if not itens:
        return None
    mx = max(v for _r, v, _s, _d in itens) or 1
    lw = w / len(itens)
    cols = []
    for i, (rot, v, sinal, dica) in enumerate(itens):
        alt = max(v / mx * h, 2) if v else 0
        cols.append({"x": round(i * lw + lw * .22, 1), "l": round(lw * .56, 1), "cx": round(i * lw + lw / 2, 1),
                     "y": round(topo + h - alt, 1), "a": round(alt, 1), "sinal": sinal, "v": mil(v), "nome": rot,
                     "dica": dica})
    return {"w": w, "h": h, "topo": topo, "cols": cols}


# ── cada painel ────────────────────────────────────────────────────────────────────────────────────────────────────
def _pts(p) -> dict:
    """PTs esperando o De acordo (a tela APR e PT). O número é o de TODAS as que esperam, com a idade; as "paradas" (há
    mais de 2 h, a régua da Mesa) vão na frase da gaveta: de madrugada toda PT que espera já passou de 2 h, e o painel
    diria o mesmo número duas vezes (a dúvida 1 do esboço)."""
    if not p or not p.get("ok"):
        return _nao(p)
    ag = p.get("aguardando") or []
    hoje = date.fromisoformat(p["hoje"])
    grupos: dict = {}
    faixas = [0, 0, 0, 0]
    for x in ag:
        idade = x.get("idade_min") or 0
        g = grupos.setdefault(x.get("usina_id") or ("nome", x.get("usina") or ""),
                              {"usina": x.get("usina") or "", "cliente": x.get("cliente") or "", "n": 0, "velha": 0, "nao": 0})
        g["n"] += 1
        g["velha"] = max(g["velha"], idade)
        g["nao"] += bool(x.get("nao"))
        dias = idade / 1440
        faixas[0 if dias <= 1 else 1 if dias <= 3 else 2 if dias <= 7 else 3] += 1
    us = sorted(grupos.values(), key=lambda g: (-g["n"], -g["velha"], g["usina"]))
    mx = us[0]["n"] if us else 1
    ainda = Counter(x["dia"] for x in ag if x.get("dia"))
    pedidas = p.get("pedidas") or {}
    dias = [(hoje - timedelta(days=i)).isoformat() for i in range(DIAS_SERIE - 1, -1, -1)]
    serie = [(d, max(pedidas.get(d, 0), ainda.get(d, 0)), ainda.get(d, 0)) for d in dias]
    med = p.get("mediana_min")
    graf = serie_do_mes(serie) if any(t for _d, t, _a in serie) else None
    for b, (d, tot, ab) in zip((graf or {}).get("barras") or [], serie):       # a dica no singular e no plural
        b["dica"] = f"{dia_mes(d)}: {tot} PT{pl(tot)} pedida{pl(tot)}, {ab} ainda espera{pl(ab, 'm')}"
    return {"ok": True, "n": len(ag), "usinas": len(us), "d1": sum(faixas[1:]), "d7": faixas[3],
            "paradas": sum(1 for x in ag if x.get("parada")), "regua_h": int(p.get("parada_min") or 120) // 60,
            "com_nao": sum(1 for x in ag if x.get("nao")), "sem_usina": sum(1 for x in ag if not x.get("usina_id")),
            "mais_antiga": espera(max((x.get("idade_min") or 0 for x in ag), default=0)) if ag else "",
            "graf": graf,
            "linhas": [{"usina": g["usina"] or "Sem usina", "cliente": g["cliente"], "n": g["n"],
                        "p": round(g["n"] / mx * 100, 1), "velha": espera(g["velha"]), "nao": g["nao"],
                        "url": _u(U_APR_PT, usina=g["usina"])} for g in us[:PRIMEIRAS]],
            "faixas": barras_deitadas(zip(FAIXAS_PT, faixas)) if ag else [],
            "mediana": espera(med) if med is not None else "", "lido": p.get("lido") or ""}


def _serie_vencidos(serie) -> dict | None:
    """As barras dos vencidos por dia: a foto diária das 06:00 e, hoje, a conta de agora. Dia sem foto fica SEM barra e a
    dica diz (a foto que faltou não vira zero)."""
    serie = [s for s in serie or [] if len(s) >= 3]
    if not any(s[1] for s in serie):
        return None
    g = serie_do_mes([(d, n or 0, 0) for d, n, _c in serie])
    como = {"real": " na conta de agora", "foto": " na foto das 06:00", "estimado": " (estimado pela validade de hoje)"}
    for b, (d, n, c) in zip(g["barras"], serie):
        b["dica"] = (f"{dia_mes(d)}: sem foto neste dia" if n is None
                     else f"{dia_mes(d)}: {mil(n)} vencido{pl(n)}{como.get(c, '')}")
    return g


def _ext(e) -> dict:
    """Extintores vencidos (a tela Extintores, filtro Atrasado): a conta da faixa de números dela, depois das exclusões
    e das edições da Segurança."""
    if not e or not e.get("ok"):
        return _nao(e)
    c = e.get("contas") or {}
    us = sorted((u for u in e.get("usinas") or [] if u.get("atrasado")),
                key=lambda u: (-u["atrasado"], u.get("venceu") or "9", u["usina"]))
    mx = us[0]["atrasado"] if us else 1
    return {"ok": True, "n": c.get("atrasado", 0), "usinas": len(us), "total": c.get("total", 0),
            "perto": c.get("perto", 0), "sem_validade": c.get("sem_validade", 0),
            "graf": _serie_vencidos(e.get("serie")), "sem_serie": e.get("serie_motivo") or "",
            "linhas": [{"usina": u["usina"], "cliente": u["cliente"], "n": u["atrasado"],
                        "p": round(u["atrasado"] / mx * 100, 1), "venceu": _mes_ano(u.get("venceu")),
                        "perto": u.get("perto") or 0, "sem_validade": u.get("sem_validade") or 0, "qtd": u.get("qtd") or 0,
                        "url": _u(U_EXT, "#tabela", f="atrasado", cliente=u["cliente"], usina=u["usina"])}
                       for u in us[:PRIMEIRAS]],
            "lido": e.get("lido") or "", "publicado_em": e.get("publicado_em") or "", "aviso": e.get("aviso") or ""}


def _vencem(e) -> dict:
    """Vencem em até 30 dias (a tela Extintores, filtro Perto de vencer) e, nas colunas, o mês de vencimento dos que
    ainda não venceram (a mesma data da coluna "Vence" da tela)."""
    if not e or not e.get("ok"):
        return _nao(e)
    c = e.get("contas") or {}
    hoje = date.fromisoformat(e["hoje"])
    vencem = e.get("vencem") or {}
    meses, a, m = [], hoje.year, hoje.month
    for _i in range(MESES_A_FRENTE):
        meses.append(f"{a}-{m:02d}")
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)

    def nome(k, longo=False):
        return f"{MESES[int(k[5:]) - 1]} de {k[:4]}" if longo else f"{MESES[int(k[5:]) - 1][:3]}/{k[2:4]}"
    pico = max(meses[1:], key=lambda k: vencem.get(k, 0))
    us = sorted((u for u in e.get("usinas") or [] if u.get("perto")),
                key=lambda u: (-u["perto"], u.get("vence") or "9", u["usina"]))
    mx = us[0]["perto"] if us else 1
    return {"ok": True, "n": c.get("perto", 0), "usinas": len(us),
            "cols": colunas([(nome(k), vencem.get(k, 0), "alerta" if i == 0 else "neutro",
                              f"{mil(vencem.get(k, 0))} extintor{pl(vencem.get(k, 0), 'es')} com a recarga ou o teste "
                              f"hidrostático vencendo em {nome(k, True)}") for i, k in enumerate(meses)], w=400)
            if any(vencem.get(k) for k in meses) else None,
            "seguinte": {"nome": MESES[int(meses[1][5:]) - 1], "n": vencem.get(meses[1], 0)},
            "pico": {"nome": nome(pico, True), "n": vencem.get(pico, 0)},
            "linhas": [{"usina": u["usina"], "cliente": u["cliente"], "n": u["perto"],
                        "p": round(u["perto"] / mx * 100, 1), "vence": _data(u.get("vence")), "qtd": u.get("qtd") or 0,
                        "url": _u(U_EXT, "#tabela", f="perto", cliente=u["cliente"], usina=u["usina"])}
                       for u in us[:PRIMEIRAS]]}


def _sem_conferencia(e, mesa) -> dict:
    """Sem conferência há mais de 30 dias (a tela Extintores, filtro Sem atualização). O número é o do filtro da tela do
    link; a Mesa conta só os que não estão vencidos nem perto de vencer, e esse vai na frase da gaveta (a dúvida do
    esboço: os dois números existem, e o painel leva à tela que mostra o primeiro)."""
    if not e or not e.get("ok"):
        return _nao(e)
    c = e.get("contas") or {}
    f = e.get("sem_conferencia") or {}
    us = sorted((u for u in e.get("usinas") or [] if u.get("sem_atualizacao")),
                key=lambda u: (-u["sem_atualizacao"], u.get("conferencia") or "", u["usina"]))
    mx = us[0]["sem_atualizacao"] if us else 1
    da_mesa = None
    if mesa and mesa.get("ok") and "ext" not in (mesa.get("erros") or {}):
        da_mesa = (mesa.get("n") or {}).get("sem_atual")
    return {"ok": True, "n": c.get("sem_atualizacao", 0), "usinas": len(us), "da_mesa": da_mesa,
            "hb": barras_deitadas([(rot, f.get(k, 0)) for k, rot in FAIXAS_CONF]) if c.get("sem_atualizacao") else [],
            "linhas": [{"usina": u["usina"], "cliente": u["cliente"], "n": u["sem_atualizacao"],
                        "p": round(u["sem_atualizacao"] / mx * 100, 1), "qtd": u.get("qtd") or 0,
                        "conferencia": _data(u.get("conferencia")),
                        "url": _u(U_EXT, "#tabela", f="sem_atualizacao", cliente=u["cliente"], usina=u["usina"])}
                       for u in us[:PRIMEIRAS]]}


def _luvas(lv) -> dict:
    """Usinas sem luvas isolantes (a tela EPI e EPC): a última ronda diária respondeu Não."""
    if not lv or not lv.get("ok"):
        return _nao(lv)
    c = lv.get("contas") or {}
    sem = lv.get("sem_luvas") or []
    return {"ok": True, "n": c.get("sem_luvas", 0), "usinas": c.get("usinas", 0),
            "sem_verificacao": c.get("sem_verificacao", 0), "nunca": lv.get("nunca") or 0,
            "dias_sem": lv.get("dias_sem") or 7, "sem_resposta": bool(lv.get("sem_resposta")),
            "hb": barras_deitadas([("Sem luvas", c.get("sem_luvas", 0)), ("Sem verificação", c.get("sem_verificacao", 0)),
                                   ("Com luvas", c.get("com_luvas", 0))]),
            # a tela EPI e EPC não tem o filtro de usina: a usina vai na busca dela, como nos links da Mesa
            "linhas": [{"usina": u["usina"], "cliente": u.get("cliente") or "", "desde": dia_mes(u.get("desde")),
                        "ha": u.get("ha"), "ultima": dia_mes(u.get("ultima")),
                        "url": _u(U_EPI, modo="tabela", f="sem_luvas", q=u["usina"])} for u in sem[:PRIMEIRAS]],
            "lido": lv.get("lido") or ""}


def _por_cliente(m) -> dict:
    """Para agir, por cliente (a Mesa da Segurança, visão Por cliente): os quatro de agora da Mesa, com a conta DELA.
    As PTs aqui são as paradas há mais de 2 h (a régua da Mesa), não todas as que esperam: o clique leva à Mesa, e o
    número tem de ser o que ela mostra."""
    if not m or not m.get("ok"):
        return _nao(m)
    cl = [c for c in m.get("clientes") or [] if c.get("total")]
    n = m.get("n") or {}
    mx = cl[0]["total"] if cl else 1
    resto = cl[PRIMEIRAS:]
    return {"ok": True, "total": sum(c["total"] for c in cl), "clientes": len(cl), "maior": cl[0] if cl else None,
            "pts": n.get("pts", 0), "vencidos": n.get("vencidos", 0), "nr": n.get("nr", 0),
            "sem_luvas": n.get("sem_luvas", 0),
            "faltou": [PARTES_DA_MESA.get(k, k) for k in (m.get("erros") or {})],
            "cols": colunas([(curto(c["nome"], 9), c["total"], "neutro",
                              f"{c['nome']}: {c['pts']} PT{pl(c['pts'])} parada{pl(c['pts'])} · {c['vencidos']} "
                              f"extintor{pl(c['vencidos'], 'es')} vencido{pl(c['vencidos'])} · {c['nr']} não "
                              f"reconhecido{pl(c['nr'])} · {c['sem_luvas']} usina{pl(c['sem_luvas'])} sem luvas")
                             for c in cl[:PRIMEIRAS]]),
            "linhas": [{"cliente": c["nome"], "total": c["total"], "p": round(c["total"] / mx * 100, 1), "pts": c["pts"],
                        "vencidos": c["vencidos"], "nr": c["nr"], "sem_luvas": c["sem_luvas"],
                        "url": _u(U_MESA, ver="cliente", cliente=c["nome"])} for c in cl[:PRIMEIRAS]],
            "resto": {"n": len(resto), "soma": sum(c["total"] for c in resto)}, "lido": m.get("lido") or ""}


def _pendencias(m) -> list[dict]:
    """A faixa de baixo: o que espera uma decisão da Segurança ou a equipe de campo (os números da Mesa). A fonte que a
    Mesa não leu deixa o bloco dela "sem leitura", nunca zero."""
    ok = bool(m and m.get("ok"))
    erros = (m or {}).get("erros") or {}
    n = (m or {}).get("n") or {}
    rondas = (m or {}).get("rondas") or []
    tem_ext, tem_epi = ok and "ext" not in erros, ok and "epi" not in erros
    desde = min((r.get("pedida_em") or "" for r in rondas if r.get("pedida_em")), default="")
    return [
        {"rot": "Extintores não reconhecidos", "val": n.get("nr", 0) if tem_ext else None,
         "pede": bool(tem_ext and n.get("nr")), "url": _u(U_EXT, "#tabela", f="nao_reconhecido"),
         "nota": (f"em {m.get('nr_usinas', 0)} usina{pl(m.get('nr_usinas', 0))} · esperam o Aceitar ou a exclusão"
                  if tem_ext and n.get("nr") else "a equipe não achou em campo")},
        {"rot": "Nova ronda pedida e não refeita", "val": len(rondas) if tem_ext else None, "pede": False, "url": U_EXT,
         "nota": ((f"pedida em {dia_mes(desde)}" if len(rondas) == 1 else f"a mais antiga, pedida em {dia_mes(desde)}")
                  if tem_ext and rondas and desde else "ronda de extintores do zero")},
        {"rot": "Usinas com luvas sem verificação", "val": n.get("luvas_semv", 0) if tem_epi else None, "pede": False,
         "url": _u(U_EPI, modo="tabela", f="sem_verificacao"),
         "nota": f"sem resposta há {(m or {}).get('dias_sem') or 7} dias ou mais na ronda diária"}]


def vista(c: dict) -> dict:
    """Tudo o que o `_inicio_seguranca.html` desenha, a partir da cópia (`seguranca._C.ler`)."""
    if not c.get("lido"):
        return {"lido": False, "espera": True}
    p = c.get("partes") or {}
    ext, mesa = p.get("ext"), p.get("mesa")
    nomes = {"pts": "das PTs", "ext": "dos extintores", "luvas": "das luvas", "mesa": "da Mesa da Segurança"}
    # `renovando`: a cópia entregue venceu e a nova se lê por trás; a página busca o bloco de novo e troca os números
    return {"lido": True, "espera": bool(c.get("renovando")), "lido_em": c.get("lido_em") or "",
            "pts": _pts(p.get("pts")), "ext": _ext(ext), "luv": _luvas(p.get("luvas")), "cli": _por_cliente(mesa),
            "ven": _vencem(ext), "conf": _sem_conferencia(ext, mesa), "pend": _pendencias(mesa),
            # a parte que falhou AGORA e segue com a leitura boa de antes (`copia.Copia`): o bloco diz qual
            "atrasos": [nomes.get(k, k) for k, v in p.items() if v.get("ok") and v.get("atrasado")],
            "dias_serie": DIAS_SERIE,
            "urls": {"apr_pt": U_APR_PT, "atrasados": _u(U_EXT, "#tabela", f="atrasado"),
                     "perto": _u(U_EXT, "#tabela", f="perto"), "sem_atualizacao": _u(U_EXT, "#tabela", f="sem_atualizacao"),
                     "epi": _u(U_EPI, modo="tabela", f="sem_luvas"), "mesa": _u(U_MESA, ver="cliente"), "mesa_resp": U_MESA}}
