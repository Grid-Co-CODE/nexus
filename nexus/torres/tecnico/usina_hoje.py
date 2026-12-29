"""A usina hoje: a visão de Usina da Sala de controle na tela da usina do técnico (29/12/2026).

Levi: "Em minha usinas seria interessante eles conseguirem ver a visão de Usina da Sala de Controle". São três blocos: a
potência da usina contra a irradiância da estação, inversor por inversor (a faixa do dia, das 05 às 19 h) e as quedas do mês.
Tudo é leitura do que a Sala já guardou, pela ponte só de leitura (`performance/ponte.py`): `/api/sala/curva-dia` (o arquivo do
dia), a análise da estação com `?pid=` e `/api/painel/falhas/mural` com `?usina=`. Nada aqui abre uma fonte.

As contas são as da aba Usina da Sala (`plataforma/templates/_sala_usina.html`, o objeto USINA: `semAtraso`, `somaUsina`, `faixas`,
`defeito`, `solDe`, `solServe`, `kwhDaCurva`), para o técnico e a Sala verem o mesmo. ESPELHADA: mudou lá, muda aqui. Sem a conta da potência por
kWp (a curva não traz o kWp): a régua do tom é a maior potência da usina no dia.
"""
import json
import math
import re
import threading
import time
from collections import Counter
from statistics import median

INI, PASSO, BLOCOS, ATRASO, UMA_HORA, TONS = 300, 5, 168, 3, 12, 8       # das 05 às 19 h, em blocos de 5 min
VALIDADE_S, TEMPO_S = 120, 12
# a chave do grupo no tempo real → (a chave da fonte na Sala, a rota da estação). Sem rota: a fonte não tem estação, a ponte não a
# alcança (Apolo) ou a análise dela sai da SunOp, que é paga (Athon e Axis): abrir a tela não pode gastar a cota
FONTES = {"thopen-pv": ("pv", "/api/etm/analise"), "cgc": ("pv", "/api/etm/analise"), "thopen-db": ("pg", "/api/pg/etm/analise"),
          "2c": ("owen", "/api/owen/etm/analise"), "2capi": ("2capi", "/api/2capi/etm/analise"), "semp": ("semp", "/api/semp/etm/analise"),
          "alveslima": ("alveslima", "/api/alveslima/etm/analise"), "greenyellow": ("greenyellow", "/api/greenyellow/etm/analise"),
          "athon": ("sunop", ""), "axis": ("axis", ""), "renogrid": ("solaredge", ""), "salenergia": ("salenergia", ""), "apolo": ("apolo", "")}
_GUARDA: dict = {}
_TRAVA = threading.Lock()


class SemAcesso(Exception):
    """A plataforma ainda não abre esta leitura para o Nexus (403): os blocos não aparecem."""


# ── a leitura ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _pedir(cfg, caminho: str, query: list) -> dict:
    from ...performance import ponte
    url, chave = cfg.get("NEXUS_PLATAFORMA_URL"), cfg.get("NEXUS_PLATAFORMA_TOKEN")
    if not url or not chave:
        raise SemAcesso("a ponte com a plataforma não está ligada neste servidor")
    r = ponte.enviar(**dict(ponte.montar_pedido(url, chave, "GET", caminho, query, None, None), timeout=TEMPO_S))
    if r.status_code == 403:
        raise SemAcesso(caminho)
    if r.status_code != 200 or {str(k).lower(): v for k, v in r.headers.items()}.get("x-nexus-leitura-ok") != "1":
        raise RuntimeError(f"a plataforma respondeu {r.status_code}")
    return r.json()


def _ler(cfg, tr: dict) -> dict:
    """O que a Sala tem da usina hoje: {"curvas": [uma por planta], "etm": linha ou None, "mural": o mês}. A usina de várias plantas
    (a Altair são cinco) junta todas."""
    fonte, rota = FONTES.get(str(tr.get("fonte_id") or ""), ("", ""))
    partes = [p for p in tr.get("partes") or () if p.get("plant_id") is not None] or [{"plant_id": tr.get("plant_id")}]
    ids = [p["plant_id"] for p in partes]
    out = {"curvas": [], "etm": None, "mural": None}
    if fonte:
        out["curvas"] = [dict(_pedir(cfg, "/api/sala/curva-dia", [("fonte", fonte), ("id", p["plant_id"])]), parte=p.get("nome") or "")
                         for p in partes]
    try:
        out["mural"] = _pedir(cfg, "/api/painel/falhas/mural", [("usina", tr.get("usina") or "")])
    except SemAcesso:
        raise
    except Exception:       # noqa: BLE001 — sem as quedas, a curva segue
        pass
    for i in (ids if rota else ()):
        try:
            linha = next(iter(_pedir(cfg, rota, [("pid", i)]).get("rows") or ()), None)
        except Exception:       # noqa: BLE001 — sem a estação, a curva segue sozinha
            break
        if linha and irradiancia(linha.get("c5"))[0]:
            out["etm"] = linha
            break
    return out


def ler(cfg, uid: int, tr: dict) -> dict:
    """`_ler` guardado por 2 min por usina: a Sala grava um ponto a cada 5."""
    with _TRAVA:
        q = _GUARDA.get(uid)
        if q and time.monotonic() - q[0] < VALIDADE_S:
            return q[1]
    d = _ler(cfg, tr)
    with _TRAVA:
        _GUARDA[uid] = (time.monotonic(), d)
    return d


def limpar() -> None:
    with _TRAVA:
        _GUARDA.clear()


# ── as contas (as da Sala) ───────────────────────────────────────────────────────────────────────────────────────────
def hora(b: int) -> str:
    m = INI + b * PASSO
    return f"{m // 60:02d}:{m % 60:02d}"


def no_fuso(curva: dict) -> list[dict]:
    """Os inversores no horário de Brasília: o registrador em outro fuso manda `relogio_h`, as horas a somar."""
    q = round((curva.get("relogio_h") or 0) * 60 / PASSO)
    inv = [{"nome": i["nome"], "kw": list(i["kw"])} for i in curva.get("inv") or ()]
    if q:
        for i in inv:
            i["kw"] = [i["kw"][k - q] if 0 <= k - q < len(i["kw"]) else None for k in range(len(i["kw"]))]
    return inv


def sem_atraso(kw: list) -> list:
    """Até 15 min entre duas leituras do mesmo inversor, vale a reta entre elas: atraso de leitura não é falta de leitura."""
    s, a = list(kw), -1
    for k, v in enumerate(kw):
        if v is None:
            continue
        if a >= 0 and k - a - 1 <= ATRASO:
            for q in range(a + 1, k):
                s[q] = kw[a] + (v - kw[a]) * (q - a) / (k - a)
        a = k
    return s


def _ultimo(kw: list) -> int:
    return next((k for k in range(len(kw) - 1, -1, -1) if kw[k] is not None), -1)


def soma(inv0: list[dict]) -> dict:
    """A curva da usina: {"b", "y", "fora", "ini", "fim"}. Os últimos blocos esperam quem ainda não leu, e quem fica mudo mais de
    15 min sai da soma e vai para `fora`: a usina não "cai" porque um inversor atrasou."""
    inv = [{"nome": i["nome"], "kw": sem_atraso(i["kw"])} for i in inv0]
    fim = max((_ultimo(i["kw"]) for i in inv), default=-1)
    tem = [any(i["kw"][k] is not None for i in inv) for k in range(fim + 1)]
    ini = tem.index(True) if True in tem else -1
    espera, fora = set(), []
    for i in inv:
        a = -1
        for k in range(max(0, ini), fim + 2):
            if k <= fim and i["kw"][k] is None:
                a = k if a < 0 else a
                continue
            if a < 0:
                continue
            de, ate, a = a, k - 1, -1
            while de <= ate and not tem[de]:
                de += 1
            while ate >= de and not tem[ate]:
                ate -= 1
            if de > ate:
                continue                                    # ninguém leu: é da usina, não deste inversor
            if de > ini and ate - de + 1 <= ATRASO:
                espera.update(range(de, ate + 1))
            elif de > ini or ate - de + 1 >= UMA_HORA:
                fora.append({"nome": i["nome"], "de": de, "ate": ate})
    b, y, ult = [], [], -1
    for k in range(fim + 1):
        if not tem[k] or k in espera:
            continue
        if ult >= 0 and k - ult - 1 > ATRASO:               # a usina toda muda: a linha quebra
            b.append(ult + 1)
            y.append(None)
        ult = k
        b.append(k)
        y.append(sum(i["kw"][k] or 0 for i in inv))
    return {"b": b, "y": y, "fora": fora, "ini": ini, "fim": fim}


def _defeito(y: list) -> bool:
    """O sensor parado no mesmo valor por uma hora, ou lendo sol antes do amanhecer (05:00 às 05:15)."""
    n = 0
    for k, v in enumerate(y):
        n = n + 1 if k and v is not None and v == y[k - 1] else 1
        if n >= UMA_HORA and (v or 0) > 50:
            return True
    return any(v is not None and v > 40 + 4 * k * PASSO for k, v in enumerate(y[:20 // PASSO]))


def irradiancia(c5: dict | None) -> tuple[list | None, str]:
    """(a curva de W/m² que presta, o nome do sensor): o POA; sem ele, o GHI. O sensor zerado ou com defeito não entra."""
    for k, nome in (("poa", "POA"), ("ghi", "GHI")):
        y = (c5 or {}).get(k) or []
        if any((v or 0) > 50 for v in y) and not _defeito(y):
            return y, nome
    return None, ""


def _sol(c5: dict | None):
    """Há sol no bloco? Pelo que ler mais entre o POA e o GHI que prestam; None sem estação, e aí vale o horário."""
    ys = [y for y in ((c5 or {}).get("poa"), (c5 or {}).get("ghi")) if y and any((v or 0) > 50 for v in y) and not _defeito(y)]
    if not ys:
        return None
    w = [max((y[k] for y in ys if k < len(y) and y[k] is not None), default=None) for k in range(BLOCOS)]

    def ha(k):
        v = next((w[q] for q in range(k, max(-1, k - 7), -1) if w[q] is not None), None)
        return _de_dia(k) if v is None else v >= 100
    return ha


def zerada(w: list, b: list, y: list) -> tuple[int, int] | None:
    """O maior trecho (de, até), de mais de meia hora, em que a estação marcou 0 com a usina gerando 10% ou mais do dia."""
    alto, z, n = max((v for v in y if v is not None), default=0), None, 0
    for k, v in zip(b, y):
        n = n + 1 if alto > 0 and v is not None and v >= .1 * alto and k < len(w) and w[k] is not None and w[k] <= 10 else 0
        if n > 6 and (z is None or n > z[1] - z[0] + 1):
            z = (k - n + 1, k)
    return z


def _de_dia(k: int) -> bool:
    return 36 <= k < 132                                    # das 08 às 16 h


def faixas(inv0: list[dict], c5: dict | None = None) -> dict:
    """{nome: {"t": [[bloco, quantos, tom]], "desde": bloco ou None, "ult"}}. Tom de 0 a 8 pela maior potência da usina no dia; "m" =
    sem leitura; "z" = 0 kW com sol, a única que fica vermelha: os outros gerando 10% ou mais, ou a estação lendo sol. Quem ainda
    não gerou hoje só conta como parado uma hora depois do sol dele."""
    sol = _sol(c5)
    ha, estacao = sol or _de_dia, sol is not None
    inv = [{"nome": i["nome"], "kw": sem_atraso(i["kw"])} for i in inv0]
    fim = max((_ultimo(i["kw"]) for i in inv), default=-1)
    ini = next((k for k in range(fim + 1) if any(i["kw"][k] is not None for i in inv)), -1)
    tudo = sorted(v for i in inv for v in i["kw"][:fim + 1] if v is not None and v > 0)
    teto = (tudo[min(len(tudo) - 1, math.ceil((len(tudo) - 1) * .98))] if tudo else 0) or 1
    out = {}
    for i in inv:
        t, lt = [], _ultimo(i["kw"])
        if lt < 0:
            continue
        for k in range(max(0, ini), (lt if fim - lt <= ATRASO else fim) + 1):      # o último bloco dele ainda pode chegar
            v = i["kw"][k]
            if v is None:
                q = "m"
            else:
                q = max(0, min(TONS, math.floor(TONS * v / teto + .5)))
                if v <= .005 * teto:
                    o = [x["kw"][k] for x in inv if x is not i and x["kw"][k] is not None]
                    md = median(o) if o else 0
                    if md >= .1 * teto or (ha(k) and (estacao or md <= .005 * teto)):
                        q = "z"
            if t and t[-1][2] == q:
                t[-1][1] += 1
            else:
                t.append([k, 1, q])
        gerou = lambda x: x[2] not in ("m", "z") and x[2] > 0
        z0 = next((n for n, x in enumerate(t) if x[2] == "z"), None)
        if z0 is not None and not any(gerou(x) for x in t[:z0]):                   # ainda não tinha gerado hoje
            ac = next((n for n, x in enumerate(t) if n > z0 and gerou(x)), None)
            if (lt + 1 if ac is None else t[ac][0]) - t[z0][0] <= UMA_HORA:
                for n, x in enumerate(t):
                    if x[2] == "z" and (ac is None or n < ac):
                        x[2] = 0
        uz = next((x for x in reversed(t) if x[2] == "z"), None)
        out[i["nome"]] = {"t": t, "ult": lt, "desde": uz[0] if uz and uz[0] + uz[1] - 1 == lt else None}
    return out


def kwh(kw: list) -> float | None:
    """A energia do dia pela curva. None quando a curva já começa alta (guardada só a partir do meio do dia) ou tem mais de 1 h de
    buraco: contaria a menos."""
    mx, s, a, buraco = max((v for v in kw if v is not None), default=0), 0.0, -1, 0
    for k, v in enumerate(kw):
        if v is None:
            continue
        if a < 0:
            if k > 18 and v > .05 * mx:
                return None
        elif k - a <= 4:
            s += (kw[a] + v) / 2 * (k - a) * PASSO / 60
        else:
            buraco += k - a
        a = k
    return None if a < 0 or buraco > UMA_HORA else s


# ── o que a tela mostra ──────────────────────────────────────────────────────────────────────────────────────────────
def _alto(v: float) -> float:
    """O alto do eixo, para as quatro divisões saírem inteiras."""
    q = max(v, 1) / 4
    p = 10 ** math.floor(math.log10(q))
    return 4 * p * next(n for n in (1, 1.25, 1.5, 2, 2.5, 3, 4, 5, 6, 7.5, 10) if n * p >= q * .9999 and (n != 1.25 or p > 10))


def _linha(b: list, y: list, hi: float) -> str:
    """O `d` do <path> numa caixa de 168 × 100, com o zero embaixo; None quebra a linha."""
    d, solta = [], True
    for k, v in zip(b, y):
        if v is None:
            solta = True
            continue
        d.append(f"{'M' if solta else 'L'}{k} {100 - 100 * min(1, max(0, v) / hi):.1f}")
        solta = False
    return "".join(d)


def _duracao(ini: str, fim: str) -> str:
    from datetime import datetime
    try:
        m = int((datetime.fromisoformat(fim) - datetime.fromisoformat(ini)).total_seconds() // 60)
    except ValueError:
        return ""
    return "" if m < 0 else f"{m} min" if m < 60 else f"{m // 60} h {m % 60:02d}" if m < 1440 else f"{m // 1440} d {m % 1440 // 60} h"


def quedas(mural: dict | None) -> dict | None:
    if not mural or mural.get("pronto") is False:
        return None
    ls = [{"dia": q["ini"][:10], "hora": q["ini"][11:16], "eq": q.get("eq") or "", "oque": q.get("oque") or "", "aberta": bool(q.get("aberta")),
           "durou": "" if q.get("aberta") else _duracao(q["ini"], q.get("fim") or ""), "kwh": q.get("kwh"), "os": q.get("os")}
          for q in mural.get("desligamentos") or () if q.get("ini")]
    ls.sort(key=lambda q: (q["aberta"], q["dia"], q["hora"]), reverse=True)        # a que segue aberta em cima; depois, a mais nova
    return {"linhas": ls, "ate": str(mural.get("ate") or ""), "kwh": sum(q["kwh"] or 0 for q in ls)}


def _natural(s: str) -> list:
    return [(0, int(x), "") if x.isdigit() else (1, 0, x.lower()) for x in re.split(r"(\d+)", s) if x]


def _inversores(cs: list[dict]) -> list[dict]:
    """Os inversores de todas as plantas da usina. O nome que se repete entre elas leva a planta, para um não virar o outro."""
    ls = [(i, c.get("parte") or "") for c in cs for i in no_fuso(c)]
    vezes = Counter(i["nome"] for i, _ in ls)
    return [{**i, "nome": f"{i['nome']} · {parte}" if vezes[i["nome"]] > 1 and parte else i["nome"]} for i, parte in ls]


def montar(d: dict) -> dict:
    """Os três blocos prontos para a tela."""
    cs = [c for c in d["curvas"] if c.get("inv")]
    inv = _inversores(cs)
    lidos = [i for i in inv if _ultimo(i["kw"]) >= 0]
    out = {"quedas": quedas(d.get("mural")), "curva": None, "inversores": [],
           "motivo": next((c.get("motivo") for c in d["curvas"] if c.get("motivo")), "") or "A leitura de hoje desta usina ainda não começou."}
    if not lidos:
        return out
    c5 = (d.get("etm") or {}).get("c5")
    s, fx, (w, sensor) = soma(lidos), faixas(lidos, c5), irradiancia(c5)
    hi = _alto(max((v for v in s["y"] if v is not None), default=0))
    hw = max((v for v in w or () if v is not None), default=0) or 1
    wb = [k for k, v in enumerate(w or ()) if v is not None]
    fora = [f for f in sorted(s["fora"], key=lambda f: f["de"]) if f["ate"] - f["de"] + 1 >= ATRASO]
    nota, zero = "", zerada(w, s["b"], s["y"]) if w else None
    if len(fora) > 3:
        nota = f"{len(fora)} trechos sem leitura de inversor: nesses horários a curva soma só os outros."
    elif fora:
        nota = "; ".join(f"{f['nome']} sem leitura " + (f"desde {hora(f['de'])}" if f["ate"] >= s["fim"] else f"das {hora(f['de'])} às {hora(f['ate'] + 1)}")
                         for f in fora) + ": a curva soma os outros."
    if zero:
        nota = f"A estação marcou 0 W/m² com a usina gerando, das {hora(zero[0])} às {hora(zero[1])}. " + nota
    pot = dict(zip(s["b"], s["y"]))
    out["curva"] = {"lido": max(str(c.get("lido") or "") for c in cs), "potencia": _linha(s["b"], s["y"], hi), "nota": nota.strip(), "sensor": sensor,
                    # a irradiância vai na altura da potência do dia: compara a forma, e o valor sai na dica
                    "sol": _linha(wb, [w[k] for k in wb], hw * hi / (max((v for v in s["y"] if v is not None), default=0) or hi)) if w else "",
                    "eixo": [hi * n / 4 for n in (4, 3, 2, 1, 0)],
                    "pontos": json.dumps([[None if pot.get(k) is None else round(pot[k]), None if not w or k >= len(w) or w[k] is None else round(w[k])]
                                          for k in range(max(s["fim"], wb[-1] if wb else 0) + 1)], separators=(",", ":"))}
    for i in sorted(lidos, key=lambda i: _natural(i["nome"])):
        x = fx[i["nome"]]
        atual = i["kw"][x["ult"]] if s["fim"] - x["ult"] <= ATRASO else None
        out["inversores"].append({"nome": i["nome"], "faixa": x["t"], "agora": atual, "kwh": kwh(i["kw"]), "mudo": atual is None,
                                  "zero": hora(x["desde"]) if x["desde"] is not None and atual is not None else ""})
    out["em_zero"] = sum(1 for i in out["inversores"] if i["zero"])
    return out
