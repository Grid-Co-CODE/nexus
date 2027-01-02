"""A visão Por cluster do Quadro da semana (01/01/2027).

O gerente do PCM desenhou a tela para revisar a semana de um cliente e pediu a mesma visão no Quadro, ao lado dos
Filtros, para os supervisores mexerem na próxima semana na sexta (versão 1) e o PCM gerar a versão final (versão 2), com
manhã, tarde e noite dentro de cada dia. É a MESMA semana do Quadro (as linhas do `quadro.montar`), em outro arranjo:

- um cartão por cluster (equipe), do mais urgente para o menos: dias nas colunas, turnos nas linhas;
- tarefas iguais na mesma usina e no mesmo turno são UMA atividade ("×12"), na ordem em que a equipe faz;
- as horas de cada dia contra o limite do motor (70% do dia; 5,1 h quando a equipe tem MPA à noite);
- o que ficou fora da semana, por cluster, com o motivo em palavras.

Mudar de dia ou de turno é a fila do Quadro de sempre (`quadro.linhas_da_fila`). A ORDEM dentro do turno a gramática do
motor não tem: ela fica nos insumos da semana (`insumos.salvar_ordem`) e vale na geração, depois do motor
(`aplicar_ordem`, como o `geracao.aplicar_sem`): as horas da planilha seguem a ordem pedida, e o App lê as horas.
"""
import re
from collections import Counter
from copy import copy
from datetime import date, timedelta
from pathlib import Path

import openpyxl

from . import comparar, observacoes as O, quadro as Q
from .geracao import casa_tarefa
from .semana import _norm

# ── os limites de horas, os do motor (programacao_v7, `test_limites_sao_os_do_motor`) ─────────────────────────
# o dia (70% do expediente); o dia de MPA à noite, que acaba às 15:30; o dia seguinte a uma noite, que começa às 14h; a
# noite das 18h às 3h (80%); e a janela da MPA, das 15:30 à 1:30
LIMITES = {"dia": comparar.DIA_DO_MOTOR_MIN / 60, "mpa": int((510 - 72) * comparar.CARGA_MAX_DIA) / 60, "pos_noite": 3.0,
           "noite": 432 / 60, "noite_mpa": 10.0}
INICIO_MPA, FIM_DO_DIA, INICIO_DO_DIA = 15 * 60 + 30, 17 * 60, 7 * 60
ALMOCO, FIM_ALMOCO, INTERVALO = 12 * 60, 13 * 60 + 12, 15
TERMO_DE, TERMO_ATE = 11 * 60, 15 * 60
TURNOS = ("Manhã", "Tarde", "Noite")
# o que cada nível quer dizer, na legenda das três telas (os textos do plano que o PCM já manda aos clientes)
NIVEIS = ("Afeta a geração ou a proteção da usina", "Corretiva sem efeito direto na geração", "Preventiva",
          "Handover, coleta de dados e apoio")

# ── o nível P0 a P3: o que a atividade é, não o RPN ──────────────────────────────────────────────────────────
_PLANO = {"mpa": "Preventiva anual (MPA)", "mps": "Preventiva semestral (MPS)", "mpt": "Preventiva trimestral (MPT)",
          "mpm": "Preventiva mensal (MPM)", "mpq": "Preventiva quinzenal (MPQ)", "mpw": "Preventiva semanal (MPW)",
          "mpb": "Preventiva bianual (MPB)"}
_RE_PLANO = re.compile(r"\b(mpa|mps|mpt|mpm|mpq|mpw|mpb)\b")
# afeta a geração ou a proteção
_RE_GERACAO = re.compile(r"\b(inversor(es)?|trackers?|strings?|rele|reles|cabines?|trafos?|transformador(es)?|qgbts?|skids?|"
                         r"modulos?|tcus?|disjuntor(es)?|religamentos?|megagem)\b")
_COD_GERACAO = ("INVR", "ETKR", "CABN", "TRFR", "TRAX", "QGBT", "SKID", "MDFV", "RELE")
_FAMILIA = {"INVR": "Inversor", "ETKR": "Tracker", "CABN": "Cabine", "TRFR": "Transformador", "QGBT": "QGBT", "SKID": "SKID",
            "RELE": "Relé", "ESTM": "Estação meteorológica", "NCU": "NCU", "RSU": "RSU", "NBRK": "Nobreak"}
_RE_COD = re.compile(r"-([A-Z]{3,5})(\d+(?:\.\d+)?)$")
_CODIGO = r"[A-Z]{2,6}\d*(?:-[A-Z]{2,5}\d+)*-[A-Z]{3,5}\d+(?:\.\d+)?"           # "BWK100-INVR1.11" no meio do nome
_RE_COLCHETES = re.compile(r"^\s*\[([^\]]*)\]\s*[-–]?\s*")
_RE_EQUIP = re.compile(r"^(\D{3,30}?)\s*(\d+(?:\.\d+)?)\b")


def _sigla(tipo, tarefa) -> str:
    """A sigla do plano da preventiva ("mpm"), pelo tipo ou, na "Preventiva" do Fracttal, pelo nome; "" fora de plano."""
    m = _RE_PLANO.search(_norm(tipo)) or (_RE_PLANO.search(_norm(tarefa)) if _norm(tipo).startswith("prevent") else None)
    return m.group(1) if m else ""


def eh_ronda(tarefa) -> bool:
    return _norm(tarefa).startswith("ronda ")


def nivel(tipo, tarefa, codigo) -> int:
    """0 = afeta a geração ou a proteção; 1 = corretiva sem efeito direto; 2 = preventiva; 3 = handover, administrativa e
    o resto. A comunicação não para a usina: é 1 mesmo no inversor."""
    t, n = _norm(tipo), _norm(tarefa)
    if "emergenc" in t:
        return 0
    if eh_ronda(tarefa):
        return 3
    if t.startswith(("corretiva", "inspecao", "religamento")):
        if "comunicacao" in n:
            return 1
        if t.startswith("religamento"):
            return 0
        m = _RE_COD.search(str(codigo or "").upper())
        return 0 if _RE_GERACAO.search(n) or (m and m.group(1) in _COD_GERACAO) else 1
    if _sigla(tipo, tarefa) or t.startswith(("prevent", "predit")):
        return 2
    return 3


def equipamento(tarefa, codigo) -> str:
    """O equipamento em palavras: "[Inversor 1.12] - ..." ou o código "THPN-X-INVR1.12" -> "Inversor 1.12"; "" quando a
    tarefa é da usina."""
    s = str(tarefa or "")
    while True:
        m = _RE_COLCHETES.match(s)
        if not m:
            break
        e = _RE_EQUIP.match(m.group(1).strip())
        if e and _norm(e.group(1)).split()[0] in {_norm(v).split()[0] for v in _FAMILIA.values()}:
            return f"{e.group(1).strip()} {e.group(2)}"
        s = s[m.end():]
    m = _RE_COD.search(str(codigo or "").upper())
    return f"{_FAMILIA[m.group(1)]} {m.group(2)}" if m and m.group(1) in _FAMILIA else ""


def nome_grupo(tipo, tarefa, codigo="") -> str:
    """O nome da atividade sem o equipamento: as preventivas de um plano são uma atividade só ("Preventiva mensal (MPM)"),
    e a corretiva perde os colchetes e o código do ativo."""
    s = _sigla(tipo, tarefa)
    if s:
        return _PLANO[s]
    if _norm(tipo).startswith("handover") or _norm(tarefa).startswith("handover"):
        return "Handover (recebimento da usina)"
    n = str(tarefa or "").strip()
    while True:
        m = _RE_COLCHETES.match(n)
        if not m or not n[m.end():].strip():
            break
        n = n[m.end():].strip()
    for e in (re.escape(str(codigo or "").strip()), re.escape(equipamento(tarefa, codigo)), _CODIGO):
        if e:
            n = re.sub(r"(\s+(d[oae]s?|n[oa]s?))?(^|\s+)" + e + r"(?![\w.])", "", n, flags=re.I)
    return " ".join(n.split()).strip(" -–") or "Sem nome"


def chave(usina, nome) -> str:
    """A atividade na ordem do dia: a usina e o nome. Não leva OS nem dia: depois de gerar de novo, a mesma atividade
    continua no lugar dela."""
    return f"{_norm(usina)}|{_norm(nome)}"


# ── a urgência ──────────────────────────────────────────────────────────────────────────────
_PESO_PALAVRA = {"muito alto": 36, "alto": 31, "medio": 21, "baixo": 11}


def rpn(v) -> int | None:
    """O RPN de 1 a 40 (menor = mais urgente); None quando a semana traz a prioridade em palavra ou nada."""
    try:
        n = int(float(str(v).replace(",", ".")))
    except (TypeError, ValueError):
        return None
    return n if 1 <= n <= 40 else None


def peso(v) -> int:
    """Quanto a atividade pesa na lista das usinas críticas: 41 menos o RPN; sem RPN, o do meio da faixa da prioridade do
    Fracttal; sem nada, o meio da escala."""
    n = rpn(v)
    return 41 - n if n else _PESO_PALAVRA.get(_norm(v), 21)


def motivo_curto(motivo) -> str:
    """Por que ficou fora, em palavras (o motivo do motor fica na janela)."""
    m = _norm(motivo)
    if "nao recebeu dia" in m:
        return "Usina sem dia de visita na semana"
    if "feriado" in m and ("pin" in m or "dia fixo" in m):
        return "O dia pedido é feriado"
    if "pin:" in m or "dia fixo" in m:
        return "Não coube no dia pedido"
    if "noturna" in m or "noite" in m:
        return "Não cabe nas horas da noite"
    return "Não coube nas horas da equipe"


_RE_NOTA = re.compile(r"\[(\d{2}/\d{2})/\d{4}[^\]\n]*\]\s*[^:\n]{2,60}:\s*(.*?)(?=\n\s*\[\d{2}/\d{2}/\d{4}|\Z)", re.S)


def ultima_obs(texto) -> list[str] | None:
    """["21/12", "o texto"] da última anotação da OS ("[21/12/2026 12:24] Fulano: texto"); None sem anotação."""
    achadas = _RE_NOTA.findall(str(texto or ""))
    t = " ".join(achadas[-1][1].split()) if achadas else ""
    return [achadas[-1][0], t[:237] + "…" if len(t) > 240 else t] if t else None


# ── a semana em cartões ─────────────────────────────────────────────────────────────────────────
def _turno(h) -> int:
    t = Q.turno(h)
    return TURNOS.index(t) if t in TURNOS else 0


def na_noite(r) -> bool:
    """A tarefa gasta as horas da noite, e não as do dia? É a janela da MPA (15:30 em diante) e o que começa às 17h."""
    m = Q._minutos(r.get("h_ini"))
    if m is None:
        return False
    return m >= FIM_DO_DIA or m < INICIO_DO_DIA or (_sigla(r.get("tipo"), "") == "mpa" and m >= INICIO_MPA)


def _usina(u) -> str:
    """ "Cliente - Usina Um 1 - SP" -> "Usina Um 1"."""
    p = [x.strip() for x in str(u or "").split(" - ")]
    p = p[1:] if len(p) > 1 else p
    return " - ".join(p[:-1] if len(p) > 1 and re.fullmatch(r"[A-Z]{2}", p[-1]) else p)


def _data(v) -> date | None:
    try:
        return date.fromisoformat(str(v or "")[:10])
    except ValueError:
        return None


def _atraso(r, hoje) -> int:
    d = _data(r.get("dataProgramada"))
    return max(0, (hoje - d).days) if d and hoje else 0


def _equipe(r) -> str:
    return str(r.get("cluster") or "").strip() or "Sem equipe"


def lugar_gravado(linhas):
    """A função que diz onde a reprogramação JÁ GRAVADA (as linhas de observação feitas depois da geração) põe a tarefa:
    [dia, turno] (turno -1 = o do motor), "x" (sai da semana) ou None. Vale a linha mais específica (a da tarefa antes da
    da OS inteira) e, entre iguais, a última, como no motor."""
    por: dict[int, list[dict]] = {}
    for r in O.ler("\n".join(linhas or [])):
        if r.get("os") is not None:
            por.setdefault(r["os"], []).append(r)
    turno = {"manha": 0, "tarde": 1, "noite": 2}

    def _lugar(t):
        nome, cod = str(t.get("tarefa") or ""), str(t.get("codigo") or "")

        def casa(palavras):
            return any(casa_tarefa(p, nome, cod) for p in palavras)
        geral = propria = None
        for r in por.get(int(t["os_id"]) if str(t.get("os_id") or "").isdigit() else -1, []):
            if r["tipo"] == "fora":
                geral, propria = "x", None
                continue
            if casa(r["sem"]):
                propria = "x"
            if not r["dias"]:
                continue
            onde = [r["dias"][0], turno.get(_norm(r["turno"]), -1)]
            nomes = r["so"] or [x for x in r["tarefas"] if x.upper() not in Q.SIGLAS]
            if not nomes:
                geral = onde
            elif casa(nomes):
                propria = onde
        return propria or geral
    return _lugar


def montar(sem: dict, filtros: dict | None = None, sem_prog: dict | None = None, folgas: dict | None = None,
           feriados: dict | None = None, potencia: dict | None = None, ordem: dict | None = None,
           hoje: date | None = None, linhas: list[str] | None = None, fama: list[dict] | None = None) -> dict:
    """A semana por cluster, pronta para o `pcm-quadro-cluster.js`. Os filtros são os do Quadro: o que não passa some da
    tela, mas as horas do dia continuam contando a equipe inteira (`outros`), senão a barra diria que sobra tempo.
    `potencia`: {nome da usina na semana: MWp}. `ordem`: a gravada, {"equipe|dia|turno": [chave, ...]}. `linhas`: as
    reprogramações gravadas depois da geração (`lugar_gravado`): sem elas, quem gravou veria tudo voltar ao lugar de antes
    até a semana ser gerada de novo. `fama`: as linhas da FAMA já filtradas, só para ver, fora das contas."""
    rows, pend = sem.get("rows") or [], sem.get("pendentes") or []
    sel, sel_p = Q.filtrar(rows, filtros or {}), Q.filtrar_pendentes(pend, filtros or {})
    sem_prog, folgas, feriados, potencia = sem_prog or {}, folgas or {}, feriados or {}, potencia or {}
    no_plano = {Q.dia_de(r.get("dia")) for r in rows if not r.get("foraDoPlano")}
    dias = [d for i, d in enumerate(Q.DIAS) if i < 5 or d in no_plano]
    gravado = lugar_gravado(linhas)
    tps: list[str] = []
    tx: list[str] = []
    ix: dict[str, int] = {}

    def _t(s) -> int:
        s = str(s or "")
        if s not in ix:
            ix[s] = len(tx)
            tx.append(s)
        return ix[s]

    def _tp(s) -> int:
        s = str(s or "")
        if s not in tps:
            tps.append(s)
        return tps.index(s)

    grupos: dict[tuple, dict] = {}
    for r, b in [(r, "dia" if r.get("foraDoPlano") else "plano") for r in sel] + [(p, "fora") for p in sel_p]:
        d = Q.dia_de(r.get("dia")) if b != "fora" else ""
        if b == "plano" and not d:
            b = "fora"
        t = _turno(r.get("h_ini")) if b == "plano" else None
        nome = nome_grupo(r.get("tipo"), r.get("tarefa"), r.get("codigo"))
        p = nivel(r.get("tipo"), r.get("tarefa"), r.get("codigo"))
        mot = motivo_curto(r.get("motivo")) if b == "fora" else ""
        k = (_equipe(r), str(r.get("usina") or ""), b, d, t, nome, p, mot)
        g = grupos.get(k)
        if g is None:
            g = grupos[k] = {"c": k[0], "u": k[1], "b": b, "d": d if b == "plano" else None, "t": t, "nome": nome, "p": p,
                             "m": mot, "mt": "", "h": 0.0, "hi": "", "rpn": None, "pr": "", "at": 0, "sem": 1, "obs": None,
                             "etq": [], "tk": [], "_peso": 0}
        h = Q._num(r.get("duracao"))
        g["h"] = round(g["h"] + h, 4)
        hi = str(r.get("h_ini") or "")
        g["hi"] = min(x for x in (g["hi"], hi) if x) if (g["hi"] or hi) else ""
        n = rpn(r.get("criticidade"))
        if n and (g["rpn"] is None or n < g["rpn"]):
            g["rpn"] = n
        elif not n and not g["pr"]:
            g["pr"] = str(r.get("criticidade") or "")
        g["_peso"] = max(g["_peso"], peso(r.get("criticidade")))
        g["at"] = max(g["at"], _atraso(r, hoje))
        g["sem"] = max(g["sem"], int(Q._num(r.get("vezes")) or 1))
        g["mt"] = g["mt"] or str(r.get("motivo") or "")
        o = ultima_obs(r.get("relatorio"))
        if o and (g["obs"] is None or (o[0][3:], o[0][:2]) > (g["obs"][0][3:], g["obs"][0][:2])):
            g["obs"] = o
        for e in Q._etiquetas(r.get("etiquetas")).split(" | "):
            if e and e not in g["etq"]:
                g["etq"].append(e)
        g["tk"].append([str(r.get("os_id") or ""), _t(r.get("tarefa")), str(r.get("codigo") or ""),
                        equipamento(r.get("tarefa"), r.get("codigo")), Q.ESTADOS.index(Q.estado(r)) if b != "fora" else 0,
                        round(h, 2), 1 if na_noite(r) else 0, _tp(r.get("tipo"))])
        novo = gravado(r) if b != "dia" else None
        if novo and (b != "fora" if novo == "x" else [d, t if novo[1] >= 0 else -1] != novo):
            g["tk"][-1].append(novo)

    # as horas de cada equipe e dia, da semana INTEIRA (sem filtro); o atendimento do dia não é do plano
    equipes: dict[str, dict] = {}

    def _eq(nome) -> dict:
        return equipes.setdefault(nome, {"horas": Counter(), "noite": Counter(), "mpa": set(), "resp": Counter()})
    a_vista = {id(r) for r in sel}
    for r in rows + pend:
        e = _eq(_equipe(r))
        if r.get("responsavel"):
            e["resp"][str(r["responsavel"]).strip()] += 1
        d = Q.dia_de(r.get("dia"))
        if d and not r.get("foraDoPlano") and id(r) not in a_vista:             # o que o filtro escondeu
            e["noite" if na_noite(r) else "horas"][d] += Q._num(r.get("duracao"))
            if na_noite(r) and _sigla(r.get("tipo"), "") == "mpa":
                e["mpa"].add(d)

    for f in fama or []:
        c = f["fama"]
        fora = bool(c.get("atrasada"))
        grupos[("fama", len(grupos))] = {
            "c": _equipe(f), "u": str(f.get("usina") or ""), "b": "fama", "d": None if fora else f["dia"],
            "t": None if fora else _turno(f.get("h_ini")), "nome": str(f.get("tarefa") or "") or "Sem título", "p": 3,
            "m": c.get("marca") or "", "mt": "", "h": 0, "hi": f.get("h_ini") or "", "rpn": None, "pr": "", "at": 0, "sem": 1,
            "obs": None, "etq": [], "tk": [], "_peso": 0, "f": [c.get("os"), c.get("st"), c.get("prev"), str(f.get("tipo") or "")]}
    # só no recorte da Minha equipe (`campo.minha_equipe.recortar_semana`): a usina e a pessoa do cadastro em cada linha
    uid = {str(r.get("usina") or ""): r["_uid"] for r in rows + pend if r.get("_uid")}
    tec = {str(r.get("os_id") or ""): r["_tid"] for r in rows + pend if r.get("_tid")}
    us: dict[str, dict] = {}
    for g in grupos.values():
        u = us.setdefault(g["u"], {"u": _usina(g["u"]), "c": g["c"], "mw": potencia.get(g["u"]), "p0": 0, "p0_dentro": 0,
                                   "p1": 0, "pts": 0.0, "cli": Q._cliente(g["u"]), "pior": None})
        if g["b"] in ("dia", "fama") or g["p"] > 1:
            continue
        u["p0" if g["p"] == 0 else "p1"] += len(g["tk"])
        u["pts"] += g["_peso"] if g["p"] == 0 else g["_peso"] / 2
        if g["p"] == 0 and g["b"] == "plano":
            u["p0_dentro"] += len(g["tk"])
        if u["pior"] is None or (g["p"], -g["_peso"], -g["at"]) < u["pior"][0]:
            u["pior"] = ((g["p"], -g["_peso"], -g["at"]), g)

    pos = {d: i for i, d in enumerate(dias)}
    saida = sorted(grupos.values(), key=lambda g: (("plano", "fama", "fora", "dia").index(g["b"]), pos.get(g["d"], 9), g["t"] or 0,
                                                   Q._minutos(g["hi"]) if Q._minutos(g["hi"]) is not None else 9999,
                                                   g["p"], -g["_peso"], -g["at"], _norm(g["u"])))
    pts: Counter = Counter()
    for u in us.values():
        pts[u["c"]] += u["pts"]
    clusters, indice = [], {}
    for nome in sorted({g["c"] for g in saida}, key=lambda c: (-pts[c], _norm(c))):
        e = _eq(nome)
        resp = e["resp"].most_common(1)[0][0] if e["resp"] else ""
        meus = [g for g in saida if g["c"] == nome]
        fecha = {}
        for d in dias:
            folga = any(O.norm_resp(f.get("nome")) == O.norm_resp(resp) for f in folgas.get(d, [])) if resp else False
            if d in feriados:
                fecha[d] = f"Feriado: {feriados[d]}"
            elif d in sem_prog:
                fecha[d] = "Sem programação" + (f": {sem_prog[d]}" if sem_prog[d] else "")
            elif folga:
                fecha[d] = "Folga do responsável"
        indice[nome] = len(clusters)
        clusters.append({"nome": nome, "resp": resp, "fecha": fecha,
                         "outros": [round(e["horas"][d], 2) for d in dias],
                         "outros_noite": [round(e["noite"][d], 2) for d in dias],
                         "outros_mpa": [d for d in dias if d in e["mpa"]],
                         "na_semana": sum(len(g["tk"]) for g in meus if g["b"] == "plano"),
                         "fora": sum(len(g["tk"]) for g in meus if g["b"] == "fora"),
                         "do_dia": sum(len(g["tk"]) for g in meus if g["b"] == "dia")})
    nomes_u = sorted(us, key=_norm)
    iu = {u: i for i, u in enumerate(nomes_u)}
    for i, g in enumerate(saida):
        g.update(id=i, k=chave(g["u"], g["nome"]))

    criticas = []
    for u in sorted((u for u in us.values() if u["pts"] > 0), key=lambda u: (-u["pts"], _norm(u["u"])))[:10]:
        criticas.append({k: u[k] for k in ("u", "c", "mw", "p0", "p0_dentro")} | {"g": u["pior"][1]["id"]})
    for g in saida:
        g["c"], g["u"] = indice[g["c"]], iu[g["u"]]
        g.pop("_peso")

    # as tarefas de cada OS na semana inteira: a fila usa para dizer "a OS inteira" ou "a tarefa em todos os ativos"
    conta: dict[str, Counter] = {}
    for r in rows + pend:
        conta.setdefault(str(r.get("os_id") or ""), Counter())[str(r.get("tarefa") or "")] += 1
    vistas = {k[0] for g in saida for k in g["tk"]}
    oss = {o: [[_t(t), n] for t, n in c.items()] for o, c in conta.items() if o in vistas and sum(c.values()) > 1}
    seg = Q.HB.segunda(sem["week"])
    return {"dias": [{"id": d, "nome": Q.NOMES_DIA[d], "data": (sem.get("dates") or {}).get(d) or
                      (seg + timedelta(days=Q.DIAS.index(d))).strftime("%d/%m")} for d in dias],
            "turnos": list(TURNOS), "niveis": list(NIVEIS), "lim": LIMITES, "clusters": clusters, "tx": tx, "tps": tps, "oss": oss, "g": saida, "criticas": criticas,
            "us": [{k: us[u][k] for k in ("u", "cli", "mw", "p0", "p1")} | ({"id": uid[u]} if u in uid else {}) for u in nomes_u],
            **({"tec": {o: t for o, t in tec.items() if o in vistas}} if tec else {}),
            "na_semana": sum(c["na_semana"] for c in clusters), "fora": sum(c["fora"] for c in clusters),
            "do_dia": sum(c["do_dia"] for c in clusters), "ordem": ordem or {},
            "p0": sum(u["p0"] for u in us.values()), "p0_dentro": sum(u["p0_dentro"] for u in us.values())}


# ── a ordem do dia ─────────────────────────────────────────────────────────────────────────
ITENS_MAX = 120


def ordem_valida(sem: dict, ordem) -> tuple[dict, int]:
    """(a ordem conferida com a semana, quantos pedaços não valem). Nada da página entra cru: a equipe, o dia, o turno e
    cada atividade têm de existir na semana."""
    tem: dict[str, set] = {}
    for r in (sem.get("rows") or []) + (sem.get("pendentes") or []):
        tem.setdefault(_equipe(r), set()).add(chave(r.get("usina"), nome_grupo(r.get("tipo"), r.get("tarefa"), r.get("codigo"))))
    out, ruins = {}, 0
    for k, lista in (ordem.items() if isinstance(ordem, dict) else []):
        p = str(k).rsplit("|", 2)
        if (len(p) != 3 or p[0] not in tem or p[1] not in Q.DIAS_REPROGRAMAR or p[2] not in ("0", "1", "2")
                or not isinstance(lista, list)):
            ruins += 1
            continue
        boas = [c for i, c in enumerate(lista[:ITENS_MAX]) if c in tem[p[0]] and c not in lista[:i]]
        ruins += len(lista) - len(boas)
        if boas:
            out[str(k)] = boas
    return out, ruins


def _hora_txt(m: int) -> str:
    """A hora como o motor escreve: "01:30 (D+1)" depois da meia-noite."""
    return f"{m // 60 % 24:02d}:{m % 60:02d}" + (f" (D+{m // 1440})" if m >= 1440 else "")


def _min_planilha(h) -> int | None:
    m = Q._minutos(Q._hora(h))
    if m is None:
        return None
    d = re.search(r"\(D\+(\d)\)", str(h or ""))
    return m + 1440 * int(d.group(1)) if d else (m + 1440 if m < INICIO_DO_DIA else m)


def _trabalho(ini: int, fim: int) -> int:
    """Os minutos de trabalho entre as duas horas, sem o almoço quando a tarefa o atravessa."""
    return fim - ini - (FIM_ALMOCO - ALMOCO if ini < ALMOCO and fim > FIM_ALMOCO else 0)


def _deitar(blocos: list[dict], inicio: int, fim: int) -> list[tuple[int, int]] | None:
    """As horas de cada tarefa na ordem pedida, uma atrás da outra, com o intervalo e o almoço do motor; None se alguma
    passa do fim que o turno já tinha (encavalaria no seguinte) ou tira a termografia da janela dela."""
    cursor, out = inicio, []
    for b in blocos:
        s = max(cursor, TERMO_DE) if b["termo"] else cursor
        if b["termo"] and s < ALMOCO < s + b["min"]:
            s = FIM_ALMOCO
        if ALMOCO <= s < FIM_ALMOCO:
            s = FIM_ALMOCO
        e = s + b["min"] + (FIM_ALMOCO - ALMOCO if s < ALMOCO < s + b["min"] else 0)
        if e > fim or (b["termo"] and e > TERMO_ATE):
            return None
        out.append((s, e))
        cursor = e + INTERVALO
    return out


def aplicar_ordem(ordem: dict, planilha: Path) -> dict:
    """A ordem do dia pedida na visão Por cluster, nas horas da planilha que o motor gerou. Troca de lugar só as tarefas
    da mesma equipe, dia e turno; a da janela da noite não se mistura com a do dia, a paralela (terceirizada) não entra e a
    atividade que a ordem não cita vai para o fim do turno. Quando a ordem não cabe, as horas do motor ficam e o turno vai
    em `nao_deu`. Devolve {mudou: turnos mudados, nao_deu}; sem mudança, a planilha nem é regravada."""
    out = {"mudou": 0, "nao_deu": []}
    if not ordem:
        return out
    wb = openpyxl.load_workbook(planilha)
    for ws in wb.worksheets:
        cab = {c.value: i for i, c in enumerate(ws[1])} if ws.max_row > 1 else {}
        if not {"Equipe", "Dia", "Ativo (Usina)", "Tarefa", "Hora Início", "Hora Fim"} <= set(cab):
            continue
        turnos: dict[tuple, list[dict]] = {}
        for lin in range(2, ws.max_row + 1):
            def v(nome, lin=lin):
                return ws.cell(row=lin, column=cab[nome] + 1).value if nome in cab else None
            ini, fim = _min_planilha(v("Hora Início")), _min_planilha(v("Hora Fim"))
            dia = Q.dia_de(str(v("Dia") or "").split("(")[0])
            if ini is None or fim is None or not dia or _norm(v("Paralelo (terceirizada)")) == "sim":
                continue
            fim += 1440 if fim < ini else 0
            noite = na_noite({"h_ini": _hora_txt(ini), "tipo": v("Tipo")})
            turnos.setdefault((str(v("Equipe") or "").strip(), dia, _turno(_hora_txt(ini)), noite), []).append(
                {"lin": lin, "ini": ini, "fim": fim, "min": _trabalho(ini, fim), "termo": _norm(v("Termografia")) == "sim",
                 "k": chave(v("Ativo (Usina)"), nome_grupo(v("Tipo"), v("Tarefa"), v("Código Equipamento")))})
        for (eq, dia, t, _noite), blocos in turnos.items():
            pedida = ordem.get(f"{eq}|{dia}|{t}")
            if not pedida or len(blocos) < 2:
                continue
            blocos.sort(key=lambda b: (b["ini"], b["lin"]))
            lugar = {k: i for i, k in enumerate(pedida)}
            novos = sorted(blocos, key=lambda b: lugar.get(b["k"], len(lugar)))
            if novos == blocos:
                continue
            horas = _deitar(novos, blocos[0]["ini"], max(b["fim"] for b in blocos))
            if horas is None:
                porque = ("a termografia só pode ficar entre 11h e 15h" if any(b["termo"] for b in blocos)
                          else "não cabe nas horas do turno")
                out["nao_deu"].append(f"{eq}, {Q.NOMES_DIA[dia].lower()}, {TURNOS[t].lower()}: {porque}")
                continue
            # a linha inteira muda de lugar (valor e formato), para a planilha continuar na ordem do relógio
            guardadas = {b["lin"]: [(c.value, copy(c._style)) for c in ws[b["lin"]]] for b in blocos}
            for lin, b, (ini, fim) in zip(sorted(b["lin"] for b in blocos), novos, horas):
                for c, (valor, estilo) in zip(ws[lin], guardadas[b["lin"]]):
                    c.value, c._style = valor, estilo
                ws.cell(row=lin, column=cab["Hora Início"] + 1).value = _hora_txt(ini)
                ws.cell(row=lin, column=cab["Hora Fim"] + 1).value = _hora_txt(fim)
            out["mudou"] += 1
    if out["mudou"]:
        wb.save(planilha)
    wb.close()
    return out
