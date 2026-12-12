"""As contas de desenho que todo Início de setor usa (12/12/2026). PURO: só números, texto e a geometria dos gráficos; o
template escreve o SVG com as macros de `templates/_inicio_macros.html` e o visual é o de `static/inicio-setor.css`.
Nasceram no Início da Performance (`performance/inicio_vista.py`), que segue usando daqui."""
from __future__ import annotations

MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro",
         "dezembro")


def mil(v) -> str:
    """1607 → '1.607'."""
    return f"{int(round(v or 0)):,}".replace(",", ".")


def virg(v, casas: int = 1) -> str:
    """73.94 → '73,9'."""
    return f"{float(v):.{casas}f}".replace(".", ",")


def pl(n, s: str = "s") -> str:
    """O plural: f"{n} usina{pl(n)}"."""
    return "" if n == 1 else s


def dia_mes(iso) -> str:
    """'2026-12-11...' → '11/12'."""
    t = str(iso or "")
    return f"{t[8:10]}/{t[5:7]}" if len(t) >= 10 else ""


def curto(nome: str, n: int) -> str:
    """O rótulo que cabe embaixo da coluna: 'Greenyellow' em 8 → 'Greenye.'."""
    return nome if len(nome) <= n else nome[:n - 1] + "."


def serie_do_mes(serie, total: str = "pararam", aberto: str = "não voltaram") -> dict | None:
    """Barras por dia para a macro `serie`: [(dia ISO, total, em aberto)] → o total (claro) e o que segue em aberto (a
    cor de ação). `total` e `aberto` são as palavras da dica ('11/12: 90 pararam, 12 não voltaram')."""
    serie = [s for s in serie or [] if len(s) >= 3]
    if not serie:
        return None
    w, h = 520, 84
    mx = max(s[1] for s in serie) or 1
    lw = w / len(serie)
    return {"w": w, "h": h, "barras": [
        {"x": round(i * lw + lw * .18, 1), "l": round(lw * .64, 1), "cx": round(i * lw + lw / 2, 1),
         "ht": round(tot / mx * h, 1), "ha": round(ab / mx * h, 1), "yt": round(h - tot / mx * h, 1),
         "ya": round(h - ab / mx * h, 1), "dia": str(d)[8:10],
         "dica": f"{dia_mes(d)}: {mil(tot)} {total}, {mil(ab)} {aberto}"} for i, (d, tot, ab) in enumerate(serie)]}


def barras_deitadas(itens) -> list[dict]:
    """[(rótulo, valor)] na escala do maior, para a macro `deitadas`."""
    itens = list(itens or [])
    mx = max((v for _, v in itens), default=0) or 1
    return [{"r": r, "v": mil(v), "p": round(v / mx * 100, 1)} for r, v in itens]
