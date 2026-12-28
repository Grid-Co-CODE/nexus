"""O que o JavaScript do clone do Radar faz e o Python não faz igual sozinho (26/12/2026).

As contas do Radar (o clone, `nexus/torres/zeladoria/clone/radar.html`) foram escritas para o navegador. Para o servidor
chegar ao MESMO número da tela, cada diferença de linguagem que muda resultado mora aqui, com o nome que tem no clone
quando a função é do clone (`analiseDiasEntre`, `somarDias`, `analiseAddMeses`, `semAcentoLower`, `fmtDate`):

- `new Date(texto)`: só a data ("2026-12-26") é meia-noite em UTC; data com hora e sem fuso é a hora LOCAL do navegador
  (aqui, Brasília, UTC-3: é de onde a equipe usa); o vazio (`null`) é 01/01/1970; o que não é data vira NaN;
- NaN: toda comparação com NaN é falsa e `Math.max`/`Math.round` devolvem NaN (o `max` do Python escolheria um lado);
- `Math.round` arredonda o meio para cima (o `round` do Python arredonda para o par).

Tudo puro: nada aqui lê banco, relógio ou Flask.
"""
from __future__ import annotations

import calendar
import math
import re
import unicodedata
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache

NAN = float("nan")
_BRT = timezone(timedelta(hours=-3))
_SO_DATA = re.compile(r"\A([0-9]{4})-([0-9]{2})-([0-9]{2})\Z")
_DATA_HORA = re.compile(r"\A([0-9]{4})-([0-9]{2})-([0-9]{2})[T ]([0-9]{2}):([0-9]{2})(?::([0-9]{2})(?:\.([0-9]{1,9}))?)?"
                        r"(Z|[+-][0-9]{2}:?[0-9]{2})?\Z")


def eh_nan(x) -> bool:
    return isinstance(x, float) and x != x


def numero(v):
    """`Number(v)` para o que as tabelas trazem: número fica, texto numérico vira número, texto vazio vira 0 e o resto
    vira NaN. Quem chama já tratou o `null` (os mapeadores fazem `r.x == null ? null : Number(r.x)`)."""
    if isinstance(v, bool):
        return 1 if v else 0
    if isinstance(v, (int, float)):
        return v
    t = str(v).strip()
    if not t:
        return 0
    try:
        f = float(t)
    except ValueError:
        return NAN
    return int(f) if f == int(f) and "." not in t and "e" not in t.lower() else f


def ms(s) -> float:
    """`new Date(s).getTime()`: milissegundos desde 1970, ou NaN quando o texto não é data."""
    if s is None:
        return 0.0
    if isinstance(s, (int, float)):
        return float(s)
    t = str(s)
    try:
        m = _SO_DATA.match(t)
        if m:
            return datetime(int(m[1]), int(m[2]), int(m[3]), tzinfo=timezone.utc).timestamp() * 1000
        m = _DATA_HORA.match(t)
        if not m:
            return NAN
        fuso = _BRT
        if m[8] == "Z":
            fuso = timezone.utc
        elif m[8]:
            sinal = -1 if m[8][0] == "-" else 1
            hh, mm = int(m[8][1:3]), int(m[8][-2:])
            fuso = timezone(sinal * timedelta(hours=hh, minutes=mm))
        micro = int(((m[7] or "") + "000000")[:6])
        return datetime(int(m[1]), int(m[2]), int(m[3]), int(m[4]), int(m[5]), int(m[6] or 0), micro,
                        tzinfo=fuso).timestamp() * 1000
    except ValueError:
        return NAN


def mathRound(x):
    return NAN if eh_nan(x) else math.floor(x + 0.5)


def mathMax(*v):
    return NAN if any(eh_nan(x) for x in v) else max(v)


def mathMin(*v):
    return NAN if any(eh_nan(x) for x in v) else min(v)


def analiseDiasEntre(a, b):
    """Dias inteiros de `a` até `b` (negativo quando `b` é antes). NaN quando uma das duas não é data."""
    return mathRound((ms(b) - ms(a)) / 86400000)


def somarDias(dataStr, n: int) -> str:
    """A data mais `n` dias. No clone passa pela hora local e volta por UTC; em qualquer fuso do Brasil dá a conta de
    calendário. Texto que não é "AAAA-MM-DD" quebra lá (`toISOString` de data inválida) e quebra aqui."""
    m = _SO_DATA.match(str(dataStr))
    if not m:
        raise ValueError(f"somarDias: {dataStr!r} não é uma data AAAA-MM-DD")
    return (date(int(m[1]), int(m[2]), int(m[3])) + timedelta(days=n)).isoformat()


def analiseAddMeses(dataStr, n: int) -> str:
    """A data mais `n` meses, no mesmo dia; o dia que o mês de destino não tem vira o último dele (31/01 + 1 mês =
    28 ou 29/02). Texto que não é data quebra no clone e quebra aqui."""
    try:
        p = str(dataStr).split("-")
        ano, mes, dia = int(p[0]), int(p[1]), int(p[2])
        ano, mes0 = divmod(ano * 12 + (mes - 1) + n, 12)
        return date(ano, mes0 + 1, min(dia, calendar.monthrange(ano, mes0 + 1)[1])).isoformat()
    except (ValueError, IndexError):
        raise ValueError(f"analiseAddMeses: {dataStr!r} não é uma data AAAA-MM-DD") from None


@lru_cache(maxsize=50000)
def _sem_acento(k: str) -> str:
    r = "".join(ch for ch in unicodedata.normalize("NFD", k) if not "\u0300" <= ch <= "\u036f")
    return re.sub(r"\s+", " ", r.strip().lower())


def semAcentoLower(s) -> str:
    """Sem acento, minúsculo, sem espaço nas pontas e com os espaços do meio colapsados: a comparação "solta" do clone
    (a planilha de rondas e o cadastro de usinas são mantidos por pessoas diferentes e divergem na acentuação)."""
    return _sem_acento("" if s is None else str(s))


def fmtDate(d) -> str:
    if not d:
        return "—"
    p = str(d).split("-")
    return "/".join(p[i] if i < len(p) else "undefined" for i in (2, 1, 0))


def ordem_pt(s):
    """A chave de ordenação no lugar do `localeCompare(..., 'pt-BR')`. Só aproxima (o servidor não tem a tabela de
    ordenação do navegador): nenhuma conta portada depende da ordem alfabética, só a ordem em que a tela lista."""
    t = "" if s is None else str(s)
    return (semAcentoLower(t), t)
