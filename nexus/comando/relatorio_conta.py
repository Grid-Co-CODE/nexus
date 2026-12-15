"""A conta do relatório mensal de performance, no Nexus, e o SLA de religamento de cada contrato (28/11/2026). PURA.

Levi, 28/11/2026: "a performance do relatório é a mais confiável"; "PR tem que ser calculado de acordo com o relatório
também"; o expurgo é "pelo SLA de religamento [...] Se foi dentro do SLA, tranquilo [...] Se não for, aí você deixa
calculado automático, mas bota assim para em análise"; e, das decisões do mesmo dia: fora do prazo "conta as horas que
passaram do prazo, mas todos esses casos devem ir para análise"; sem prazo no contrato, 6 horas.

**O PR** é o do gerador do relatório mensal da Performance (`perdas_novas.py` do Relatorios_Grid): geração do mês ÷
Σ dias (irradiação efetiva do dia × fator de temperatura × potência da UFV). A irradiação efetiva do dia é a medida quando
ela passa nas conferências do gerador (`ipoa_ok_dia`); senão o GHI do dia (1 < GHI ≤ 12); senão a IPOA prevista do mês ÷
os dias do mês; sem nada disso, o dia sai do denominador (a geração dele fica no numerador, como no gerador). O fator de
temperatura (1 + coef × (T − 25)) só vale com o coeficiente do módulo na Info Geral; a Apolo usa o PR simples. Conferido em
28/11/2026 contra os PDFs de outubro: Crateús 12,8%, Gravatá II 68,2%, Iramaia II 75,3% e Rio do Peixe 70,5%, iguais.
**O dia sem geração** (14/12/2026; aqui o Nexus deixa o gerador, que conta o dia com geração zero e a irradiação prevista):
com a usina parada o dia inteiro (`DIA_PARADO_H`, a rede incluída), conta; senão é falha de coleta, sai do PR e o mês leva
a sinalização `falha_coleta` (`sem_coleta`, a lista dos dias). Medido em 14/12/2026: a MTS100 tinha 06/12 sem nenhum
inversor nem IPOA, e o dia sozinho tirava ~5 pontos do PR de dezembro.

**A disponibilidade** é a do relatório (`analytics.disponibilidade`): as horas de 06 a 18 h de cada parada no período ×
o peso (a potência do equipamento ÷ a da usina), sem a falha de comunicação; a queda da rede não entra na da UFV.
`disp_pct` = 1 − (horas das paradas da UFV) ÷ (dias × 12).

**O expurgo pelo SLA** (`classificar`; a regra da analista de contratos, 14/12/2026, no lugar da de 28/11/2026): **o
padrão é expurgar**. A queda da rede, a concessionária e a restrição da distribuidora saem sempre; a parada da UFV sai
inteira, dentro ou fora do prazo. O que NÃO sai é só o que alguém marcou como culpa da Grid na tela Em análise
(`validacao` "sim": a parada inteira conta; "parcial", a decisão antiga de "só o que passou do prazo", vale como "sim":
ou expurga tudo ou conta tudo). A parada que passou do prazo do contrato (ou ainda sem fim) continua indo para "em
análise": é o ALARME de que precisa de validação, não uma conta contra a Grid. **O contrato sem prazo cadastrado expurga
tudo e não dá alarme** (situação `sem_prazo`; antes, 6 horas). O prazo é o do nível que a parada atinge (o peso contra o
corte do contrato), contado só na janela do contrato (06 a 18 h, 07 a 17 h, só dia útil, ou 24 h corridas).
`disp_exp_pct` = 1 − (as horas que contam contra a Grid) ÷ (dias × 12). O PR expurgado soma de volta a energia das horas
que saíram (o mesmo jeito do gerador: horas ÷ 12 × irradiação efetiva do dia × potência do equipamento) e a da limitação
imposta pela distribuidora.
"""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta

IRRAD_MAX_DIA = 12.0
PR_MAX = 1.05
PR_MIN = 0.55
SOL = (6, 18)
# sem prazo no contrato: a parada expurga inteira e não vai para análise (14/12/2026); o número só marca o nível
PRAZO_PADRAO_H = 6.0
# "parcial" fica na lista para ler as decisões antigas (e a coluna da planilha de Tickets); na conta vale como "sim"
DECISOES = ("sim", "nao", "parcial")
SITUACOES = ("rede", "no_prazo", "fora", "aberta", "sem_prazo")


def _ok(x) -> bool:
    return x is not None and not (isinstance(x, float) and math.isnan(x))


# ── o PR do gerador (as mesmas regras de `_ipoa_valido`, `_ghi_valido`, `_ghi_incompativel_com_geracao`,
#    `_ipoa_ok_dia`, `_ipoa_efetivo_dia` e `_fator_temp_dia`; None no lugar do NaN do pandas) ───────────────────────
def ipoa_valido(ip, ger=None, pkwp=None, gh=None) -> bool:
    if not _ok(ip) or ip <= 0 or ip > IRRAD_MAX_DIA:
        return False
    if ip > 1:
        return True
    if _ok(gh) and gh > 0 and 0.5 * gh <= ip <= 1.5 * gh:
        return True
    if _ok(ger) and _ok(pkwp) and pkwp > 0:
        return ger / (pkwp * ip) <= PR_MAX
    return False


def ghi_valido(gh) -> bool:
    return _ok(gh) and 1 < gh <= IRRAD_MAX_DIA


def ghi_incompativel(ip, gh, ger, pkwp) -> bool:
    if not _ok(ger) or ger <= 0 or not _ok(pkwp) or pkwp <= 0:
        return False
    if not _ok(ip) or ip <= 0 or not _ok(gh) or gh <= 0:
        return False
    return PR_MIN <= ger / (pkwp * ip) <= PR_MAX and PR_MAX < ger / (pkwp * gh)


def ipoa_ok_dia(ip, gh, ipoa_meta=None, ger=None, pkwp=None) -> bool:
    if not ipoa_valido(ip, ger, pkwp, gh=gh):
        return False
    if ghi_valido(gh):
        if ip < 0.5 * gh:
            return False
        if ip > 1.5 * gh and not ghi_incompativel(ip, gh, ger, pkwp):
            return False
    elif ip > 1 and _ok(ipoa_meta) and ipoa_meta > 1 and ip < 0.3 * ipoa_meta:
        if _ok(ger) and _ok(pkwp) and pkwp > 0:
            return ger / (pkwp * ip) <= PR_MAX
        return False
    return True


def fator_temp(temp, coef) -> float:
    if not _ok(temp) or not _ok(coef):
        return 1.0
    return 1.0 + float(coef) * (float(temp) - 25.0)


def ipoa_efetivo(ip, gh, ipoa_meta, ger, pkwp) -> tuple:
    """(valor, origem): "medido", "ghi", "previsto" ou (None, None), e o dia sai do denominador."""
    if ipoa_ok_dia(ip, gh, ipoa_meta, ger, pkwp):
        return ip, "medido"
    if ghi_valido(gh):
        return gh, "ghi"
    if _ok(ipoa_meta):
        return ipoa_meta, "previsto"
    return None, None


def pr_do_mes(dias: list[dict], pot_mwp, ipoa_prev_mes, n_dias_mes: int, coef=None) -> dict:
    """dias: [{"d": date, "ger": MWh, "ipoa", "ghi", "temp"}]. → {ger, den, pr (fração), pr_simples, ipd {date: irradiação
    efetiva}, origem {medido, ghi, previsto, None}}. Sem a potência, PR None."""
    ipm = (ipoa_prev_mes / n_dias_mes) if _ok(ipoa_prev_mes) and n_dias_mes else None
    ger = den = den_s = 0.0
    origem = {"medido": 0, "ghi": 0, "previsto": 0, None: 0}
    ipd = {}
    for d in dias:
        g = d.get("ger") or 0.0
        ger += g
        v, o = ipoa_efetivo(d.get("ipoa"), d.get("ghi"), ipm, g, pot_mwp)
        origem[o] += 1
        if v is None:
            continue
        ipd[d["d"]] = v
        den_s += v
        den += v * fator_temp(d.get("temp"), coef)
    if not pot_mwp:
        return {"ger": ger, "den": None, "pr": None, "pr_simples": None, "ipd": ipd, "origem": origem}
    den *= pot_mwp
    den_s *= pot_mwp
    return {"ger": ger, "den": den or None, "pr": ger / den if den else None, "pr_simples": ger / den_s if den_s else None,
            "ipd": ipd, "origem": origem}


# ── o tempo ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _dia(t: datetime) -> datetime:
    return t.replace(hour=0, minute=0, second=0, microsecond=0)


def horas_na_janela(a: datetime, b: datetime, janela=SOL, uteis: bool = False) -> float:
    """As horas de [a, b) dentro da janela do contrato: (h_ini, h_fim) de cada dia (só os dias úteis, se for o caso) ou
    "24h" (corridas)."""
    if b <= a:
        return 0.0
    if janela == "24h":
        return (b - a).total_seconds() / 3600.0
    h, d = 0.0, _dia(a)
    while d < b:
        if not (uteis and d.weekday() >= 5):
            x, y = max(a, d + timedelta(hours=janela[0])), min(b, d + timedelta(hours=janela[1]))
            if y > x:
                h += (y - x).total_seconds() / 3600.0
        d += timedelta(days=1)
    return h


def fim_do_prazo(a: datetime, horas: float, janela=SOL, uteis: bool = False) -> datetime:
    """O instante em que se gastam `horas` da janela do contrato contadas de `a` (o prazo do religamento vence ali)."""
    if janela == "24h":
        return a + timedelta(hours=horas)
    falta, d = horas, _dia(a)
    for _ in range(4000):                      # teto: ~11 anos de dias; prazo de contrato é de horas a dias
        if not (uteis and d.weekday() >= 5):
            x, y = max(a, d + timedelta(hours=janela[0])), d + timedelta(hours=janela[1])
            if y > x:
                cabe = (y - x).total_seconds() / 3600.0
                if cabe >= falta:
                    return x + timedelta(hours=falta)
                falta -= cabe
        d += timedelta(days=1)
    return d


def horas_sol_por_dia(a: datetime, b: datetime, ini: datetime, fim: datetime, janela=SOL) -> dict:
    """{date: horas de 06 a 18 h (ou da `janela`)} de [a, b) ∩ [ini, fim)."""
    x0, y0 = max(a, ini), min(b, fim)
    out, d = {}, _dia(x0)
    while d < y0:
        x, y = max(x0, d + timedelta(hours=janela[0])), min(y0, d + timedelta(hours=janela[1]))
        if y > x:
            out[d.date()] = out.get(d.date(), 0.0) + (y - x).total_seconds() / 3600.0
        d += timedelta(days=1)
    return out


def horas_que_saem(paradas: list[dict], ano: int, mes: int, ate: date) -> dict:
    """As horas de sol × peso das paradas no mês até `ate`: as que SAEM da conta (dentro do prazo, ou da rede) e as que
    ficam contra a Grid (depois do corte), parada a parada, com os dias do mês. É a conta do PR expurgado de quem não tem
    a irradiação do dia (a Thopen e o histórico das BDs): ver `kpi_mes.sla_pela_media`. → {sai, contra, dias, por: [(parada,
    sai, contra)]}."""
    import calendar
    nd = calendar.monthrange(ano, mes)[1]
    ini = datetime(ano, mes, 1)
    ultimo = min(date(ano, mes, nd), ate)
    if ultimo < ini.date():
        return {"sai": 0.0, "contra": 0.0, "dias": 0, "por": []}
    fim = datetime(ultimo.year, ultimo.month, ultimo.day) + timedelta(days=1)
    sai = contra = 0.0
    por = []
    for p in paradas:
        a, b = p["inicio"], p.get("fim_conta") or p.get("fim") or fim
        if b <= ini or a >= fim:
            continue
        peso = max(0.0, min(1.0, float(p.get("peso") or 0.0)))
        corte = p.get("corte")
        if p.get("rede") or corte is None:
            hs, hc = sum(horas_sol_por_dia(a, b, ini, fim).values()), 0.0
        else:
            hs = sum(horas_sol_por_dia(a, min(b, max(a, corte)), ini, fim).values())
            hc = sum(horas_sol_por_dia(max(a, corte), b, ini, fim).values())
        sai += hs * peso
        contra += hc * peso
        por.append((p, hs * peso, hc * peso))
    return {"sai": sai, "contra": contra, "dias": (ultimo - ini.date()).days + 1, "por": por}


# a janela da disponibilidade da Thopen: 07:30 às 17:30 (a definição do cliente; a analista de contratos, 14/12/2026)
JANELA_THOPEN = (7.5, 17.5)


def disponibilidade_na_janela(paradas: list[dict], ano: int, mes: int, ate: date, janela=JANELA_THOPEN) -> dict:
    """A disponibilidade do mês contada só na `janela` de cada dia: (horas paradas na janela × peso) ÷ (horas da janela ×
    dias), sem a rede (como a do relatório), e a expurgada só com as horas que contam contra a Grid (depois do `corte`).
    → {disp_pct, disp_exp_pct, dias} em 0 a 100, ou {} sem dia no mês."""
    import calendar
    nd = calendar.monthrange(ano, mes)[1]
    ini = datetime(ano, mes, 1)
    ultimo = min(date(ano, mes, nd), ate)
    if ultimo < ini.date():
        return {}
    fim = datetime(ultimo.year, ultimo.month, ultimo.day) + timedelta(days=1)
    dias = (ultimo - ini.date()).days + 1
    base = (janela[1] - janela[0]) * dias
    h_ufv = h_grid = 0.0
    for p in paradas:
        if p.get("rede"):
            continue
        a, b = p["inicio"], p.get("fim_conta") or p.get("fim") or fim
        if b <= ini or a >= fim:
            continue
        peso = max(0.0, min(1.0, float(p.get("peso") or 0.0)))
        h_ufv += sum(horas_sol_por_dia(a, b, ini, fim, janela).values()) * peso
        corte = p.get("corte")
        if corte is not None:
            h_grid += sum(horas_sol_por_dia(max(a, corte), b, ini, fim, janela).values()) * peso
    return {"disp_pct": max(0.0, 1 - h_ufv / base) * 100, "disp_exp_pct": max(0.0, 1 - h_grid / base) * 100,
            "dias": dias}


# ── o SLA de religamento ───────────────────────────────────────────────────────────────────────────────────────────
REGRA_PADRAO = {"niveis": [[0.0, PRAZO_PADRAO_H]], "janela": list(SOL), "uteis": False, "padrao": True}


def regra_do_cliente(regras: dict, cliente: str, usina: str = "") -> dict:
    """A regra do contrato do cliente (a da usina, quando o cliente tem contratos de modelos diferentes: a chave
    "cliente|pedaço do nome da usina"); sem regra, o padrão de 6 horas."""
    c, u = (cliente or "").strip().lower(), (usina or "").strip().lower()
    for k, v in regras.items():
        if "|" in k and k.split("|", 1)[0] == c and k.split("|", 1)[1] and k.split("|", 1)[1] in u:
            return v
    return regras.get(c) or REGRA_PADRAO


def _janela(rg: dict):
    j = rg.get("janela") or list(SOL)
    return "24h" if j == "24h" else (float(j[0]), float(j[1]))


def prazo(rg: dict, peso: float, inicio: datetime) -> float:
    """As horas do prazo do nível que a parada atinge: o 1º nível cujo corte o peso alcança (os níveis vêm do mais grave
    ao mais leve). O 1º nível pode ter outro prazo no fim de semana (`fds`)."""
    niveis = rg.get("niveis") or REGRA_PADRAO["niveis"]
    for i, (corte, horas) in enumerate(niveis):
        if peso >= float(corte):
            if i == 0 and rg.get("fds") and inicio.weekday() >= 5:
                return float(rg["fds"])
            return float(horas)
    return float(niveis[-1][1])


def classificar(inicio: datetime, fim: datetime | None, peso: float, rede: bool, rg: dict, agora: datetime,
                validacao: str | None = None) -> dict:
    """A situação da parada e o instante a partir do qual as horas dela contam contra a Grid (`corte`; None = nada
    conta). Ver o cabeçalho: o padrão é expurgar; só a parada marcada como culpa da Grid ("sim", e o "parcial" antigo)
    conta, inteira. A fora do prazo ou sem fim vai para análise (o alarme), sem contar. A parada sem fim vai até `agora`."""
    if rede:
        return {"situacao": "rede", "prazo_h": None, "prazo_fim": None, "corte": None, "em_analise": False}
    corte = inicio if validacao in ("sim", "parcial") else None
    if rg.get("padrao"):                        # o contrato sem prazo cadastrado: expurga tudo, sem alarme
        return {"situacao": "sem_prazo", "prazo_h": None, "prazo_fim": None, "corte": corte, "em_analise": False}
    h = prazo(rg, peso, inicio)
    janela, uteis = _janela(rg), bool(rg.get("uteis"))
    vence = fim_do_prazo(inicio, h, janela, uteis)
    b = fim or agora
    dentro = horas_na_janela(inicio, b, janela, uteis) <= h + 1e-9
    situacao = "aberta" if fim is None else ("no_prazo" if dentro else "fora")
    return {"situacao": situacao, "prazo_h": h, "prazo_fim": vence, "corte": corte,
            "em_analise": situacao in ("fora", "aberta") and validacao not in DECISOES}


# ── o mês de uma usina ─────────────────────────────────────────────────────────────────────────────────────────────
# a usina parada o dia inteiro: as horas de sol × peso das paradas do dia (a rede incluída) cobrem as 12 h (a folga de
# 6 min é o arredondamento do início e do fim das ocorrências)
DIA_PARADO_H = 11.9


def indisponivel_por_dia(paradas: list[dict], ini: datetime, fim: datetime) -> dict:
    """{date: horas de sol × peso de todas as paradas do dia, a rede incluída}, até 12 h por dia."""
    out: dict = {}
    for p in paradas:
        a, b = p["inicio"], p.get("fim_conta") or p.get("fim") or fim
        if b <= ini or a >= fim:
            continue
        peso = max(0.0, min(1.0, float(p.get("peso") or 0.0)))
        for d, h in horas_sol_por_dia(a, b, ini, fim).items():
            out[d] = min(12.0, out.get(d, 0.0) + h * peso)
    return out


def mes_da_usina(dias: list[dict], paradas: list[dict], limitacoes: list[dict], pot_kwp, ipoa_prev_mes, ano: int,
                 mes: int, ate: date, coef=None) -> dict:
    """O mês de uma usina. `dias` = as linhas de geração do mês até `ate` (ver `pr_do_mes`; ger em MWh);
    `paradas` = [{inicio, fim, peso, pot_kwp (do equipamento, ou None), rede, corte}] já classificadas; `limitacoes` =
    [{inicio, fim, kw, lim (fração que ficou)}] só as impostas pela distribuidora. → os percentuais (0 a 100) e as
    contas."""
    import calendar
    nd = calendar.monthrange(ano, mes)[1]
    ini = datetime(ano, mes, 1)
    ultimo = min(date(ano, mes, nd), ate)
    if ultimo < ini.date():
        return {}
    fim = datetime(ultimo.year, ultimo.month, ultimo.day) + timedelta(days=1)
    dias_mes = [d for d in dias if ini.date() <= d["d"] <= ultimo]
    # o dia sem geração (14/12/2026, a analista de contratos): com a usina parada o dia inteiro (disponibilidade 0%, a
    # rede incluída), conta no PR; senão é falha de coleta: sai do PR (numerador e denominador) e o mês é sinalizado
    indisp = indisponivel_por_dia(paradas, ini, fim)
    sem_coleta = [d["d"] for d in dias_mes if not (d.get("ger") or 0.0) > 0 and indisp.get(d["d"], 0.0) < DIA_PARADO_H]
    dias_pr = [d for d in dias_mes if d["d"] not in set(sem_coleta)]
    pmwp = (pot_kwp or 0) / 1000.0 or None
    pr = pr_do_mes(dias_pr, pmwp, ipoa_prev_mes, nd, coef)
    ipd = pr["ipd"]
    base_h = 12.0 * ((ultimo - ini.date()).days + 1)
    h_ufv = h_grid = h_rede = 0.0
    e_exp = 0.0
    for p in paradas:
        a, b = p["inicio"], p.get("fim_conta") or p.get("fim") or fim
        if b <= ini or a >= fim:
            continue
        por_dia = horas_sol_por_dia(a, b, ini, fim)
        h = sum(por_dia.values())
        peso = max(0.0, min(1.0, float(p.get("peso") or 0.0)))
        if p.get("rede"):
            h_rede += h * peso
        else:
            h_ufv += h * peso
        corte = p.get("corte")
        if corte is not None and not p.get("rede"):
            h_grid += sum(horas_sol_por_dia(max(a, corte), b, ini, fim).values()) * peso
        # a energia das horas que SAEM da conta (antes do corte; a rede, todas): horas ÷ 12 × irradiação × potência; e a
        # das que FICAM contra a Grid (depois do corte). As duas ficam também na parada (a cascata do PR na gaveta)
        pe = p.get("pot_kwp")
        if pe:
            sai = por_dia if (p.get("rede") or corte is None) else horas_sol_por_dia(a, min(b, max(a, corte)), ini, fim)
            fica = {} if (p.get("rede") or corte is None) else horas_sol_por_dia(max(a, corte), b, ini, fim)
            e_sai = sum(hd / 12.0 * ipd[d] * pe / 1000.0 for d, hd in sai.items() if d in ipd)
            e_fica = sum(hd / 12.0 * ipd[d] * pe / 1000.0 for d, hd in fica.items() if d in ipd)
            e_exp += e_sai
            p["e_exp_mwh"] = p.get("e_exp_mwh", 0.0) + e_sai
            p["e_contra_mwh"] = p.get("e_contra_mwh", 0.0) + e_fica
    e_lim = 0.0
    for lm in limitacoes:
        a, b = lm["inicio"], lm.get("fim") or fim
        if b <= ini or a >= fim or not lm.get("kw"):
            continue
        hrs = sum(horas_sol_por_dia(a, b, ini, fim).values())
        e_lim += hrs * float(lm["kw"]) / 1000.0 * (1.0 - max(0.0, min(1.0, float(lm.get("lim") or 0.0))))
    e_exp += e_lim
    out = {"ger_mwh": pr["ger"], "den_mwh": pr["den"], "origem": pr["origem"], "h_ufv": h_ufv, "h_rede": h_rede,
           "h_grid": h_grid, "e_exp_mwh": e_exp, "e_lim_mwh": e_lim, "dias": len(dias_mes), "base_h": base_h,
           "sem_coleta": sem_coleta}
    # sem o coeficiente (a Apolo, e quem não tem na Info Geral) o fator é 1: o PR é o simples, como no gerador
    out["pr_pct"] = pr["pr"] * 100 if pr["pr"] is not None else None
    out["pr_exp_pct"] = (pr["ger"] + e_exp) / pr["den"] * 100 if pr["pr"] is not None and pr["den"] else None
    out["disp_pct"] = max(0.0, 1 - h_ufv / base_h) * 100
    out["disp_exp_pct"] = max(0.0, 1 - h_grid / base_h) * 100
    return out
