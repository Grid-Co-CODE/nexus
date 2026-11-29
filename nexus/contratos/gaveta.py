"""O que a gaveta da célula da aba Indicadores desenha (28/11/2026). PURO: recebe as linhas do retrato das paradas
(`nexus_paradas · fato_parada_religamento`, como a API devolve) e os números do livro, devolve o que a tela desenha.

Levi, 28/11/2026, com a gaveta do PR da Tucano 2 aberta: "precisamos além de um texto e um valor exemplo bem mais visuais
do que aconteceu". Por isso, na usina e no mês:
- **a linha do tempo das paradas** (`paradas_do_mes`): cada parada numa barra no eixo do mês, o pedaço até o prazo do
  contrato separado do que passou dele, com a situação, a decisão e a OS;
- **o dia a dia** (`dias_do_mes`): a disponibilidade de cada dia, sem e com o expurgo (horas de 06 a 18 h × o peso);
- **a cascata do PR** (`cascata`): do PR original ao expurgado, o quanto cada tipo de parada devolveu (a rede, as
  religadas no prazo, as decididas "não é da Grid", o pedaço até o prazo das que passaram) e o resto (a limitação imposta
  pela distribuidora). Os pontos saem da energia de cada parada: pontos = energia × PR ÷ geração do mês.
"""
from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta

SOL = (6, 18)
MAX_PARADAS = 80


def _dt(v) -> datetime | None:
    t = str(v or "").strip()
    if not t or t in ("None", "nan"):
        return None
    try:
        return datetime.fromisoformat(t[:19])
    except ValueError:
        return None


def _num(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return None if x != x else x


def _janela_do_mes(mes: str, ate: date) -> tuple[datetime, datetime]:
    a, m = int(mes[:4]), int(mes[5:7])
    nd = calendar.monthrange(a, m)[1]
    fim = min(date(a, m, nd), ate)
    return datetime(a, m, 1), datetime(fim.year, fim.month, fim.day) + timedelta(days=1)


def _horas_sol_por_dia(a: datetime, b: datetime, ini: datetime, fim: datetime) -> dict:
    x0, y0 = max(a, ini), min(b, fim)
    out, d = {}, x0.replace(hour=0, minute=0, second=0, microsecond=0)
    while d < y0:
        x, y = max(x0, d + timedelta(hours=SOL[0])), min(y0, d + timedelta(hours=SOL[1]))
        if y > x:
            out[d.date()] = out.get(d.date(), 0.0) + (y - x).total_seconds() / 3600.0
        d += timedelta(days=1)
    return out


def _corte(p: dict) -> datetime | None:
    """O instante a partir do qual as horas contam contra a Grid (a mesma regra de `relatorio_conta.classificar`)."""
    if str(p.get("classe") or "") == "rede" or str(p.get("decisao") or "") == "nao":
        return None
    if str(p.get("decisao") or "") == "sim":
        return _dt(p.get("inicio"))
    if str(p.get("situacao") or "") == "no_prazo":
        return None
    return _dt(p.get("prazo_fim"))


def paradas_do_mes(linhas: list[dict], uids: set, mes: str, agora: datetime) -> list[dict]:
    """As paradas das usinas que tocam o mês, com a posição no eixo do mês (0 a 1): início, prazo e fim."""
    ini, fim = _janela_do_mes(mes, agora.date() + timedelta(days=1))
    tot = (fim - ini).total_seconds()
    out = []
    for p in linhas or []:
        try:
            uid = int(float(p.get("usina_id")))
        except (TypeError, ValueError):
            continue
        a, b = _dt(p.get("inicio")), _dt(p.get("fim")) or agora
        if uid not in uids or not a or b <= ini or a >= fim:
            continue
        pos = lambda t: round(max(0.0, min(1.0, (t - ini).total_seconds() / tot)), 4)   # noqa: E731
        corte = _corte(p)
        # a energia guardada é a da parada inteira; a do mês é o pedaço dela pelas horas de sol que caem no mês (a
        # parada que atravessa meses, como a da Tucano 2 de 12/05 a 24/08, punha os 1.247 h num mês só)
        cedo, tarde = datetime(1900, 1, 1), datetime(2999, 1, 1)
        sai_ate = b if corte is None else max(a, min(b, corte))
        frac_sai = _frac(a, sai_ate, ini, fim, cedo, tarde)
        frac_fica = _frac(max(a, corte), b, ini, fim, cedo, tarde) if corte is not None else 0.0
        e_exp, e_contra = _num(p.get("energia_expurgada_kwh")), _num(p.get("energia_contra_kwh"))
        out.append({"id": str(p.get("parada_id") or ""), "usina_id": uid, "equipamento": str(p.get("equipamento") or ""),
                    "inicio": str(p.get("inicio") or ""), "fim": str(p.get("fim") or ""),
                    "aberta": str(p.get("aberta")) in ("1", "1.0"), "classe": str(p.get("classe") or ""),
                    "situacao": str(p.get("situacao") or ""), "decisao": str(p.get("decisao") or ""),
                    "os": str(p.get("os") or ""), "peso": _num(p.get("peso_pct")),
                    "duracao_min": _num(p.get("duracao_sol_min")), "prazo_min": _num(p.get("prazo_min")),
                    "contra_min": _num(p.get("contra_grid_min")),
                    "e_exp_kwh": round(e_exp * frac_sai, 1) if e_exp is not None else None,
                    "e_contra_kwh": round(e_contra * frac_fica, 1) if e_contra is not None else None,
                    "x0": pos(a), "x1": pos(b), "xc": pos(corte) if corte and a < corte < b else None})
    out.sort(key=lambda x: x["inicio"])
    return out[:MAX_PARADAS]


def _frac(a: datetime, b: datetime, ini: datetime, fim: datetime, cedo: datetime, tarde: datetime) -> float:
    """A fração das horas de sol de [a, b) que cai em [ini, fim)."""
    tot = sum(_horas_sol_por_dia(a, b, cedo, tarde).values()) if b > a else 0.0
    return sum(_horas_sol_por_dia(a, b, ini, fim).values()) / tot if tot else 0.0


def dias_do_mes(linhas: list[dict], uid: int, mes: str, agora: datetime) -> list[dict]:
    """A disponibilidade de cada dia do mês (até ontem) da usina: sem o expurgo (toda parada menos a rede) e com ele
    (só as horas depois do corte), em %."""
    ini, fim = _janela_do_mes(mes, (agora - timedelta(days=1)).date())
    h_tot: dict = {}
    h_grid: dict = {}
    for p in linhas or []:
        try:
            if int(float(p.get("usina_id"))) != uid:
                continue
        except (TypeError, ValueError):
            continue
        a, b = _dt(p.get("inicio")), _dt(p.get("fim")) or agora
        if not a or b <= ini or a >= fim or str(p.get("classe") or "") == "rede":
            continue
        peso = max(0.0, min(1.0, (_num(p.get("peso_pct")) or 0.0) / 100.0))
        for d, h in _horas_sol_por_dia(a, b, ini, fim).items():
            h_tot[d] = h_tot.get(d, 0.0) + h * peso
        c = _corte(p)
        if c is not None:
            for d, h in _horas_sol_por_dia(max(a, c), b, ini, fim).items():
                h_grid[d] = h_grid.get(d, 0.0) + h * peso
    out, d = [], ini.date()
    while d < fim.date():
        out.append({"dia": d.isoformat(), "pct": round(max(0.0, 1 - h_tot.get(d, 0.0) / 12) * 100, 1),
                    "pct_exp": round(max(0.0, 1 - h_grid.get(d, 0.0) / 12) * 100, 1)})
        d += timedelta(days=1)
    return out


ROTULOS_CASCATA = (("rede", "Falta de energia da concessionária"), ("no_prazo", "Religadas no prazo do contrato"),
                   ("decidida", "Decididas: não é da Grid"), ("ate_o_prazo", "As que passaram: até o prazo"))


def cascata(pr: float | None, pr_exp: float | None, prod_kwh: float | None, paradas: list[dict]) -> dict | None:
    """Do PR original ao expurgado: os pontos que cada tipo de parada devolveu e o resto (a limitação imposta). Sem o PR,
    a geração ou a energia das paradas (a Thopen, a usina fora do bd_performance), None."""
    if not pr or pr_exp is None or not prod_kwh:
        return None
    partes = {k: 0.0 for k, _r in ROTULOS_CASCATA}
    com_energia = False
    for p in paradas:
        e = p.get("e_exp_kwh")
        if e is None:
            continue
        com_energia = True
        if p["classe"] == "rede":
            k = "rede"
        elif p["decisao"] == "nao":
            k = "decidida"
        elif p["situacao"] == "no_prazo":
            k = "no_prazo"
        else:
            k = "ate_o_prazo"
        partes[k] += e * pr / prod_kwh
    if not com_energia:
        return None
    soma = sum(partes.values())
    resto = round((pr_exp - pr) - soma, 2)
    itens = [{"rot": r, "pts": round(partes[k], 2)} for k, r in ROTULOS_CASCATA if round(partes[k], 2) > 0]
    if resto > 0.05:
        itens.append({"rot": "Limitação imposta e o que passou de um mês para o outro", "pts": resto})
    contra = sum((p.get("e_contra_kwh") or 0.0) for p in paradas) * pr / prod_kwh
    return {"pr": round(pr, 1), "pr_exp": round(pr_exp, 1), "itens": itens, "contra_pts": round(contra, 2)}
