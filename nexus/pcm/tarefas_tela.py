"""As regras da tela Tarefas e OS (17/12/2026, Levi): o atraso em três níveis, a data de cada tarefa e os filtros no
modelo A do Histórico de OS (o painel do Quadro, `static/pcm-quadro-filtros.js`).

- **O atraso** ("de 1 a 3 -> atrasado, 4 e 6 -> atrasado alarmante, de 7 em diante -> crítico"): a tarefa que não foi
  finalizada e cujo dia já passou, em dias corridos até hoje (Brasília, `quadro.hoje`). A tarefa de hoje ainda não está
  atrasada; a em andamento ou pausada de um dia que passou está. O nível do atraso vale como a Situação da tarefa.
- **A data** sai da semana (a segunda da semana ISO + o dia da linha), não do texto do dia: o `dia` do arquivo é
  "Terça-feira (29/09)" e às vezes vem só "Terça-feira". A tela mostra "29/09" e o dia da semana no passar do mouse.
- **Os filtros**: equipe, responsável, dia, situação, tipo e etiquetas, cada um com vários valores ("A|B", como o
  `quadro.varios`), em cascata (cada campo conta com os OUTROS aplicados). A etiqueta é a única lista por linha (uma
  tarefa pode ter várias no Fracttal): no painel ela vai como lista de índices, e o script conta a tarefa em cada uma.
"""
import re
from collections import Counter
from urllib.parse import urlencode
from datetime import date, timedelta

from nexus.pcm import quadro as Q
from nexus.pcm import semana as S

SITUACOES = ("Não iniciada", "Em andamento", "Finalizada", "Atrasada", "Atrasada alarmante", "Crítica")
# a classe da Situação na tabela (cor por token no pcm.css)
CLASSE = {"Não iniciada": "nao_iniciada", "Em andamento": "andamento", "Finalizada": "feita", "Atrasada": "atrasada",
          "Atrasada alarmante": "alarmante", "Crítica": "critica"}
NOMES_DIA_LONGO = {"seg": "Segunda-feira", "ter": "Terça-feira", "qua": "Quarta-feira", "qui": "Quinta-feira",
                   "sex": "Sexta-feira"}

# (campo, rótulo, o "todos" e o plural do "N selecionad..."), na ordem do painel
CAMPOS = (("equipe", "Equipe", "Todas", "selecionadas"), ("resp", "Responsável", "Todos", "selecionados"),
          ("dia", "Dia", "Todos", "selecionados"), ("situacao", "Situação", "Todas", "selecionadas"),
          ("rol", "Rolagem", "Todas", "selecionadas"),
          ("tipo", "Tipo", "Todos", "selecionados"), ("etiqueta", "Etiquetas", "Todas", "selecionadas"))
FILTROS = tuple(c[0] for c in CAMPOS) + ("q",)


def nivel(dias: int) -> str:
    """O nível do atraso em dias corridos: "" (no prazo), Atrasada (1 a 3), Atrasada alarmante (4 a 6), Crítica (7+)."""
    if dias <= 0:
        return ""
    return "Atrasada" if dias <= 3 else ("Atrasada alarmante" if dias <= 6 else "Crítica")


def usina_nome(u) -> str:
    """ "Axis - Petrolina 3 - PE" -> "Petrolina 3": sem o cliente na frente e sem o estado no fim (18/12/2026, Levi: "bota
    só o nome da usina limpo e seco"; o nome inteiro vai no passar do mouse e a busca continua achando pelo cliente)."""
    p = [x.strip() for x in str(u or "").split(" - ")]
    if len(p) > 1:
        p = p[1:]
    if len(p) > 1 and re.fullmatch(r"[A-Z]{2}", p[-1]):
        p = p[:-1]
    return " - ".join(p)


def _rolagem(r) -> int:
    """Em quantas semanas a tarefa já entrou na programação (o `Nº vezes programada` do robô, o "3ª sem" do Quadro)."""
    try:
        return max(1, int(float(r.get("vezes") or 1)))
    except (ValueError, TypeError):
        return 1


def segunda_da_semana(week: str) -> date | None:
    """ "2026-W40" -> a segunda-feira dela."""
    try:
        ano, num = str(week or "").split("-W")
        return date.fromisocalendar(int(ano), int(num), 1)
    except (ValueError, TypeError):
        return None


def etiquetas(r) -> list[str]:
    """As descrições das etiquetas do Fracttal da tarefa, sem repetir, na ordem em que vieram."""
    vistas = []
    for e in Q._etiquetas(r.get("etiquetas")).split(" | "):
        e = e.strip()
        if e and e not in vistas:
            vistas.append(e)
    return vistas


def linhas(sem: dict, hoje: date) -> list[dict]:
    """As tarefas da semana na ordem da tela (equipe, dia, hora), cada uma com o que a tela e os filtros usam:
    `_data`, `_dm`, `_dia_semana`, `_atraso` (dias corridos), `_sit` (a Situação, já com o atraso), `_etq`."""
    seg = segunda_da_semana(sem.get("week"))
    out = []
    for r in S.tarefas(sem):
        d = S.dia_curto(r.get("dia"))
        data = seg + timedelta(days=S.DIAS.index(d)) if seg and d else None
        base = S.situacao(r)
        atraso = (hoje - data).days if data and base != "feita" and data < hoje else 0
        sit = nivel(atraso) or {"feita": "Finalizada", "andamento": "Em andamento",
                                "nao_iniciada": "Não iniciada"}.get(base, str(r.get("status") or "").strip() or "Outra")
        out.append(dict(r, _d=d, _data=data, _dm=data.strftime("%d/%m") if data else "",
                        _dia_semana=NOMES_DIA_LONGO.get(d, str(r.get("dia") or "")), _atraso=atraso, _sit=sit,
                        _sit_cls=CLASSE.get(sit, "outra"), _etq=etiquetas(r),
                        _usina=usina_nome(r.get("usina")), _rol=_rolagem(r)))
    return out


_VALOR = {"equipe": lambda r: str(r.get("cluster") or "").strip(),
          "resp": lambda r: str(r.get("responsavel") or "").strip(),
          "dia": lambda r: r["_d"],
          "situacao": lambda r: r["_sit"],
          "rol": lambda r: str(r["_rol"]),
          "tipo": lambda r: str(r.get("tipo") or "").strip(),
          "etiqueta": lambda r: r["_etq"]}


def _valores_da_linha(r, campo) -> list[str]:
    v = _VALOR[campo](r)
    return [x for x in v if x] if isinstance(v, list) else ([v] if v else [])


def _passa(r, campo, quer: set) -> bool:
    return not quer or bool(quer & set(_valores_da_linha(r, campo)))


def _busca(linhas_: list[dict], q) -> list[dict]:
    termo = S._norm(q)
    if not termo:
        return linhas_
    campos = ("usina", "os_id", "tarefa", "cluster", "responsavel", "codigo")
    return [r for r in linhas_ if all(p in S._norm(" ".join(str(r.get(c) or "") for c in campos)) for p in termo.split())]


def filtrar(linhas_: list[dict], f: dict) -> list[dict]:
    quer = {c: Q.varios(f.get(c)) for c, *_ in CAMPOS}
    return [r for r in _busca(linhas_, f.get("q")) if all(_passa(r, c, quer[c]) for c in quer)]


def contas(linhas_: list[dict], f: dict) -> dict[str, Counter]:
    """{campo: Counter(valor -> tarefas)} com a busca e os OUTROS campos aplicados (o campo não filtra a si mesmo, para
    dar para trocar de equipe sem limpar o resto)."""
    base = _busca(linhas_, f.get("q"))
    quer = {c: Q.varios(f.get(c)) for c, *_ in CAMPOS}
    out = {}
    for campo, *_ in CAMPOS:
        conta = Counter()
        for r in base:
            if all(_passa(r, c, quer[c]) for c in quer if c != campo):
                conta.update(_valores_da_linha(r, campo))
        out[campo] = conta
    return out


def _ordem(campo, tem: set) -> list[str]:
    if campo == "dia":
        return [d for d in S.DIAS if d in tem]
    if campo == "situacao":
        return [s for s in SITUACOES if s in tem] + sorted(tem - set(SITUACOES), key=S._norm)
    if campo == "rol":
        return sorted(tem, key=lambda v: int(v) if v.isdigit() else 0)
    return sorted(tem, key=S._norm)


def painel(linhas_: list[dict], f: dict) -> dict:
    """O `#qf_dados` do painel (o contrato do `pcm-quadro-filtros.js`): as linhas com a busca aplicada, cada campo como o
    índice do valor em `valores` (-1 = sem valor); a etiqueta como a lista dos índices dela. Os escolhidos que a busca
    não tem entram no fim (a tela não esconde o filtro que vale)."""
    base = _busca(linhas_, f.get("q"))
    valores = {}
    for campo, *_ in CAMPOS:
        lista = _ordem(campo, {v for r in base for v in _valores_da_linha(r, campo)})
        for escolhido in sorted(Q.varios(f.get(campo)), key=S._norm):
            if escolhido not in lista:
                lista.append(escolhido)
        valores[campo] = lista
    indice = {c: {v: i for i, v in enumerate(lst)} for c, lst in valores.items()}

    def _numeros(r):
        out = []
        for campo, *_ in CAMPOS:
            vs = _valores_da_linha(r, campo)
            if campo == "etiqueta":
                out.append([indice[campo][v] for v in vs])
            else:
                out.append(indice[campo].get(vs[0], -1) if vs else -1)
        return out
    return {"campos": [c[0] for c in CAMPOS], "valores": valores, "linhas": [_numeros(r) for r in base]}


def rotulo(campo: str, valor: str) -> str:
    """O texto de um valor no painel e na etiqueta do filtro aplicado: o dia por extenso, o resto como vem."""
    if campo == "rol":
        return f"{valor}ª semana"
    return S.NOMES_DIA.get(valor, valor) if campo == "dia" else valor


ROLAGEM_ALTA = 3      # a partir da 3ª semana na programação, em vermelho, como no cartão do Quadro (`q-mal`)


def kpis(base: list[dict], f: dict, semana: str, horario: str | None = None) -> list[dict]:
    """A faixa de números acima das semanas (18/12/2026, Levi: "uns KPIs mostrando quais são severos, críticos"): conta
    as tarefas com os filtros de agora, menos a Situação e a Rolagem (o próprio KPI é o filtro); o número leva à lista
    filtrada por ele, guardando os outros filtros. Cor só no número que pede ação e não é zero."""
    sem_os_dois = {k: v for k, v in f.items() if k not in ("situacao", "rol")}
    linhas_ = filtrar(base, sem_os_dois)
    conta = Counter(r["_sit"] for r in linhas_)
    altas = sorted({r["_rol"] for r in linhas_ if r["_rol"] >= ROLAGEM_ALTA})
    rolando = sum(1 for r in linhas_ if r["_rol"] >= ROLAGEM_ALTA)
    fixos = [("semana", semana)] + ([("horario", horario)] if horario else []) + [(k, v) for k in FILTROS if k not in ("situacao", "rol")
                                    for v in (Q.varios(f.get(k)) if k != "q" else [f.get(k)]) if v]
    def href(extra):
        return "?" + urlencode(fixos + extra)
    total = len(linhas_)
    fin = conta.get("Finalizada", 0)
    return [
        {"rot": "Finalizadas", "n": fin, "nota": f"{round(100 * fin / total) if total else 0}% de {total}", "cor": "",
         "href": href([("situacao", "Finalizada")])},
        {"rot": "Atrasadas", "n": conta.get("Atrasada", 0), "nota": "1 a 3 dias", "cor": "alerta",
         "href": href([("situacao", "Atrasada")])},
        {"rot": "Alarmantes", "n": conta.get("Atrasada alarmante", 0), "nota": "4 a 6 dias", "cor": "severo",
         "href": href([("situacao", "Atrasada alarmante")])},
        {"rot": "Críticas", "n": conta.get("Crítica", 0), "nota": "7 dias ou mais", "cor": "critico",
         "href": href([("situacao", "Crítica")])},
        {"rot": "Rolando 3+ semanas", "n": rolando, "nota": "3ª semana ou mais", "cor": "critico",
         "href": href([("rol", str(v)) for v in altas]) if altas else ""},
    ]
