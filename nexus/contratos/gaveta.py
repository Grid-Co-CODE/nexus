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


def _corte(p: dict, decisao: str | None = None) -> datetime | None:
    """O instante a partir do qual as horas contam contra a Grid (a mesma regra de `relatorio_conta.classificar`, de
    14/12/2026): só a parada marcada como culpa da Grid ("sim", e o "parcial" antigo) conta, inteira; o resto expurga.
    `decisao` = a decisão mais nova (a da tela), por cima da que o retrato gravou."""
    dec = str(decisao if decisao is not None else (p.get("decisao") or ""))
    if str(p.get("classe") or "") == "rede" or dec not in ("sim", "parcial"):
        return None
    return _dt(p.get("inicio"))


def paradas_do_mes(linhas: list[dict], uids: set, mes: str, agora: datetime, decisoes: dict | None = None) -> list[dict]:
    """As paradas das usinas que tocam o mês, com a posição no eixo do mês (0 a 1): início, corte e fim. `decisoes` =
    {parada_id: {decisao, causa, origem}}, as da tela (valem na hora; o retrato muda na volta seguinte do livro)."""
    decisoes = decisoes or {}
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
        pid = str(p.get("parada_id") or "")
        d_tela = decisoes.get(pid) or {}
        dec = str(d_tela.get("decisao") or p.get("decisao") or "")
        corte = _corte(p, dec)
        # a energia da parada inteira (a que saiu mais a que ficou contra a Grid, como o retrato gravou); a do mês é o
        # pedaço dela pelas horas de sol que caem no mês (a parada que atravessa meses, como a da Tucano 2 de 12/05 a
        # 24/08, punha os 1.247 h num mês só). A decisão da tela redistribui a energia na hora: "sim" = tudo contra
        cedo, tarde = datetime(1900, 1, 1), datetime(2999, 1, 1)
        e_exp, e_contra = _num(p.get("energia_expurgada_kwh")), _num(p.get("energia_contra_kwh"))
        e_tot = None if e_exp is None and e_contra is None else (e_exp or 0.0) + (e_contra or 0.0)
        frac_mes = _frac(a, b, ini, fim, cedo, tarde)
        e_mes = e_tot * frac_mes if e_tot is not None else None
        contra = corte is not None
        out.append({"id": pid, "usina_id": uid, "equipamento": str(p.get("equipamento") or ""),
                    "inicio": str(p.get("inicio") or ""), "fim": str(p.get("fim") or ""),
                    "aberta": str(p.get("aberta")) in ("1", "1.0"), "classe": str(p.get("classe") or ""),
                    "situacao": str(p.get("situacao") or ""), "decisao": dec,
                    "decisao_origem": str(d_tela.get("origem") or p.get("decisao_origem") or ""),
                    "os": str(p.get("os") or ""), "peso": _num(p.get("peso_pct")),
                    "duracao_min": _num(p.get("duracao_sol_min")), "prazo_min": _num(p.get("prazo_min")),
                    "passou_min": max(0.0, (_num(p.get("duracao_sol_min")) or 0.0) - (_num(p.get("prazo_min")) or 0.0))
                    if _num(p.get("prazo_min")) is not None else None,
                    "contra_min": (_num(p.get("duracao_sol_min")) or 0.0) if contra else 0.0,
                    "e_kwh": round(e_mes, 1) if e_mes is not None else None,
                    "e_exp_kwh": round(e_mes, 1) if e_mes is not None and not contra else (0.0 if e_mes is not None else None),
                    "e_contra_kwh": round(e_mes, 1) if e_mes is not None and contra else (0.0 if e_mes is not None else None),
                    # a energia que o retrato tirou da conta no mês (a do livro): a base do resto da cascata
                    "e_exp_retrato_kwh": round((e_exp or 0.0) * _frac(a, b, ini, fim, cedo, tarde), 1)
                    if e_exp is not None else None,
                    "pode_decidir": str(p.get("classe") or "") != "rede",
                    "x0": pos(a), "x1": pos(b), "xc": None})
    out.sort(key=lambda x: x["inicio"])
    return out[:MAX_PARADAS]


def _frac(a: datetime, b: datetime, ini: datetime, fim: datetime, cedo: datetime, tarde: datetime) -> float:
    """A fração das horas de sol de [a, b) que cai em [ini, fim)."""
    tot = sum(_horas_sol_por_dia(a, b, cedo, tarde).values()) if b > a else 0.0
    return sum(_horas_sol_por_dia(a, b, ini, fim).values()) / tot if tot else 0.0


def dias_do_mes(linhas: list[dict], uid: int, mes: str, agora: datetime, decisoes: dict | None = None) -> list[dict]:
    """A disponibilidade de cada dia do mês (até ontem) da usina: sem o expurgo (toda parada menos a rede) e com ele
    (só as paradas marcadas como culpa da Grid), em %."""
    decisoes = decisoes or {}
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
        c = _corte(p, (decisoes.get(str(p.get("parada_id") or "")) or {}).get("decisao"))
        if c is not None:
            for d, h in _horas_sol_por_dia(max(a, c), b, ini, fim).items():
                h_grid[d] = h_grid.get(d, 0.0) + h * peso
    out, d = [], ini.date()
    while d < fim.date():
        out.append({"dia": d.isoformat(), "pct": round(max(0.0, 1 - h_tot.get(d, 0.0) / 12) * 100, 1),
                    "pct_exp": round(max(0.0, 1 - h_grid.get(d, 0.0) / 12) * 100, 1)})
        d += timedelta(days=1)
    return out


# a cascata em dois degraus (14/12/2026, a analista de contratos: "deve haver a cascata de PR, como no relatório"):
# 1) das perdas (o "PR sem perdas → perdas → PR real" do relatório): a energia de cada parada, a da rede à parte. As
#    perdas de string e de tracker do relatório ainda não estão no Nexus (vêm das abas da planilha de Tickets pela conta
#    do gerador; a estimativa da plataforma, `falhas_performance`, não bate com ela): o degrau diz isso.
# 2) do expurgo do contrato (PR real → PR expurgado): o que saiu, por motivo, e o que ficou contra a Grid
ROTULOS_PERDA = (("rede", "Queda de energia (concessionária)"), ("ufv", "Desligamentos (UFV, cabines, inversores)"))
ROTULOS_CASCATA = (("rede", "Falta de energia da concessionária"), ("no_prazo", "Religadas no prazo do contrato"),
                   ("analise", "Passaram do prazo: expurgadas até a validação"),
                   ("sem_prazo", "Contrato sem prazo: expurgadas"), ("decidida", "Decididas: não é da Grid"))


def _chave_exp(p: dict) -> str:
    if p["classe"] == "rede":
        return "rede"
    if p["decisao"] == "nao":
        return "decidida"
    if p["situacao"] == "no_prazo":
        return "no_prazo"
    if p["situacao"] == "sem_prazo":
        return "sem_prazo"
    return "analise"


def cascata(pr: float | None, pr_exp: float | None, prod_kwh: float | None, paradas: list[dict]) -> dict | None:
    """Os dois degraus (ver acima), com a decisão mais nova de cada parada já aplicada (`paradas_do_mes`). O resto do
    expurgo (a limitação imposta pela distribuidora, que não é parada) sai da diferença do livro. Sem o PR, a geração ou
    a energia das paradas (a Thopen, a usina fora do bd_performance), None. Pontos = energia × PR ÷ geração do mês."""
    if not pr or pr_exp is None or not prod_kwh:
        return None
    com = [p for p in paradas if p.get("e_kwh") is not None]
    if not com:
        return None
    k = pr / prod_kwh
    perdas = {c: 0.0 for c, _r in ROTULOS_PERDA}
    exp = {c: 0.0 for c, _r in ROTULOS_CASCATA}
    retrato = contra = 0.0
    for p in com:
        perdas["rede" if p["classe"] == "rede" else "ufv"] += p["e_kwh"] * k
        exp[_chave_exp(p)] += (p.get("e_exp_kwh") or 0.0) * k
        contra += (p.get("e_contra_kwh") or 0.0) * k
        retrato += (p.get("e_exp_retrato_kwh") or 0.0) * k
    resto = round((pr_exp - pr) - retrato, 2)
    itens = [{"rot": r, "pts": round(exp[c], 2)} for c, r in ROTULOS_CASCATA if round(exp[c], 2) > 0]
    if resto > 0.05:
        itens.append({"rot": "Limitação imposta pela distribuidora", "pts": resto})
    pr_exp_agora = pr + sum(exp.values()) + max(0.0, resto)
    lista_perdas = [{"rot": r, "pts": round(perdas[c], 2)} for c, r in ROTULOS_PERDA if round(perdas[c], 2) > 0]
    return {"pr_sp": round(pr + sum(perdas.values()), 1), "perdas": lista_perdas,
            "perdas_nota": "String e tracker ainda não entram: a conta do relatório para eles não está no Nexus.",
            "pr": round(pr, 1), "pr_exp": round(pr_exp_agora, 1), "pr_exp_livro": round(pr_exp, 1),
            "itens": itens, "contra_pts": round(contra, 2)}
