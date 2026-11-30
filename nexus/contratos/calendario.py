"""O calendário das recorrências do Comando › Contratos, no servidor (30/11/2026).

A tela desdobra as recorrências do Calendário ("5º dia útil", "dia 10", "às segundas", trimestral a partir de um mês) só
no navegador: `pascoa`, `feriados`, `diasUteis` e `ocorrencias` do `static/contratos.js`. A Visão do gestor (Usinas 360°,
`campo/visao_gestor.contratos`) precisa das mesmas datas no servidor (Levi, 30/11/2026: "E cadê a parte de contratos aí
também? [...] Pesquise em comando contratos"). Este módulo é o ESPELHO daquelas quatro funções, linha a linha: mudou lá,
muda aqui. O `tests/test_contratos_calendario_js.py` roda o JS no node e confere as duas (as datas e os feriados).

Os feriados são os da tela: os nacionais fixos e os da Páscoa, com a segunda E a terça de Carnaval (o
`dados.calendario.nacionais_calculados` não tem a segunda). É o que faz o "5º dia útil" cair no mesmo dia que a gestora
vê no calendário do contrato. A Páscoa é a conta do `pascoa` do JS, não a do `dados.calendario`: o espelho fica inteiro
aqui. Puro: nada de rede nem Flask.
"""
from __future__ import annotations

import calendar
from datetime import date, timedelta

DIAS_SEMANA = {"segunda": 0, "terça": 1, "quarta": 2, "quinta": 3, "sexta": 4, "sábado": 5, "domingo": 6}   # o DSEM
PASSO = {"trimestral": 3, "semestral": 6, "anual": 12}
_FIXOS = ((1, 1), (4, 21), (5, 1), (9, 7), (10, 12), (11, 2), (11, 15), (11, 20), (12, 25))
_DA_PASCOA = (-48, -47, -2, 60)      # segunda e terça de Carnaval, Paixão de Cristo, Corpus Christi


def pascoa(ano: int) -> date:
    """O domingo de Páscoa, pela mesma conta do `pascoa` do contratos.js."""
    b, c, d = ano % 19, ano // 100, ano % 100
    e, f, g = c // 4, c % 4, (c + 8) // 25
    h = (c - g + 1) // 3
    i = (19 * b + c - e - h + 15) % 30
    k, l = d // 4, d % 4
    m = (32 + 2 * f + 2 * k - i - l) % 7
    n = (b + 11 * i + 22 * m) // 451
    mes, dia = (i + m - 7 * n + 114) // 31, ((i + m - 7 * n + 114) % 31) + 1
    return date(ano, mes, dia)


def feriados(ano: int) -> set[date]:
    """Os feriados do calendário do contrato no ano (o `feriados` do contratos.js): o dia útil não cai neles."""
    p = pascoa(ano)
    return {date(ano, m, d) for m, d in _FIXOS} | {p + timedelta(days=k) for k in _DA_PASCOA}


def dias_uteis(ano: int, mes: int) -> list[date]:
    """Os dias úteis do mês (1 a 12): sem sábado, domingo e os `feriados` (o `diasUteis` do contratos.js)."""
    fer = feriados(ano)
    return [date(ano, mes, d) for d in range(1, calendar.monthrange(ano, mes)[1] + 1)
            if date(ano, mes, d).weekday() < 5 and date(ano, mes, d) not in fer]


def _inteiro(v) -> int | None:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _data(v) -> date | None:
    try:
        return date.fromisoformat(str(v or "")[:10])
    except ValueError:
        return None


def ocorrencias(rec: dict, ano: int, mes: int) -> list[date]:
    """Os dias do mês (1 a 12) em que a recorrência cai (o `ocorrencias` do contratos.js). Sem o dia definido, nenhum (a
    tela diz "defina o dia"); fora do `inicio`/`fim` da recorrência, nenhum."""
    n = calendar.monthrange(ano, mes)[1]
    out: list[date] = []
    if rec.get("frequencia") == "semanal":
        w = DIAS_SEMANA.get(rec.get("dia_semana"))
        if w is None:
            return []
        out = [date(ano, mes, d) for d in range(1, n + 1) if date(ano, mes, d).weekday() == w]
    else:
        passo = PASSO.get(rec.get("frequencia")) or 1
        if passo > 1:
            ini = _inteiro(rec.get("mes_inicio"))
            if not ini or (mes - ini) % passo:
                return []
        du, dm = _inteiro(rec.get("dia_util")), _inteiro(rec.get("dia_mes"))
        if du:
            u = dias_uteis(ano, mes)
            if 1 <= du <= len(u):
                out.append(u[du - 1])
        elif dm:
            out.append(date(ano, mes, min(dm, n)))
    ini, fim = _data(rec.get("inicio")), _data(rec.get("fim"))
    return [d for d in out if (not ini or d >= ini) and (not fim or d <= fim)]
