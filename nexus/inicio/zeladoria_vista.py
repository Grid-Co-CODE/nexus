"""O Início do setor Zeladoria: a vista (26/12/2026). PURO: recebe a cópia (`zeladoria._C.ler`) e devolve o que o
`_inicio_zeladoria.html` desenha. Aqui só se arruma o que as contas do Radar já contaram (escolher a semana, ordenar,
cortar nas primeiras, agrupar para o gráfico); número novo não nasce aqui. A parte que não veio sai com `ok` falso e o
motivo, e o template diz "sem leitura agora" no lugar dela (nunca zero).

A semana da programação: a de agora, de segunda a domingo; no sábado e no domingo, a que começa na segunda (a regra do
Início do PCM, Levi, 12/12/2026: "depois de sexta pode mostrar a que começa")."""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta

from .kit import barras_deitadas, curto, dia_mes, mil, pl, virg
from .pcm_vista import pilhas

LISTA = 8                                   # "As 8 primeiras de N", como nos outros Inícios
LISTA_PROG = 10                             # a programação das duas semanas mostra um pouco mais
SEMANAS = 8                                 # as colunas do gráfico da programação
URLS = {"planejamento": "/t/zeladoria/planejamento", "andamento": "/t/zeladoria/servicos?sub=andamento",
        "cotacoes": "/t/zeladoria/cotacoes", "criticidade": "/t/zeladoria/criticidade",
        "farol": "/t/zeladoria/farol-contratual", "financeiro": "/t/zeladoria/financeiro",
        "fornecedores": "/t/zeladoria/fornecedores", "documentacao": "/t/zeladoria/documentacao",
        "danos": "/t/zeladoria/danos", "prioridades": "/t/zeladoria/prioridades",
        "contratos": "/t/zeladoria/contratos", "seguranca": "/t/zeladoria/seguranca-os"}
SITUACAO = {"execucao": "Em execução", "confirmado": "Confirmado", "proposto": "Proposto", "standby": "Parado"}
ORIGEM = {"contrato": "Contrato anual", "rota": "Rota da equipe", "cotacao": "Cotação", "planejado": "Planejado"}
FAROL = {"feito_periodo": "Completa", "faltou_antes": "Faltou no ano anterior", "nao_feita_vencido": "Vencida, não feita",
         "pendente_prazo": "Pendente", "regra_indefinida": "Sem regra", "sem_mobilizacao": "Sem mobilização"}
ESPERA = ((7, "até 7 dias"), (15, "8 a 15 dias"), (30, "16 a 30 dias"), (None, "mais de 30 dias"))
RONDAS = (("f15", "16 a 30 dias"), ("f30", "31 a 60 dias"), ("f60", "61 a 90 dias"), ("f90", "mais de 90 dias"),
          ("nunca", "nunca teve ronda"), ("fora", "em operação, sem linha"))
SEM_RONDA = 999                             # o Radar escreve 999 dias na usina que nunca teve ronda
NOTA_ALTA = 4                               # vegetação ou sujidade de 4 para cima é o que mais pesa nos pontos
_MINUSCULAS = {"e", "de", "do", "da", "dos", "das"}


def _fora_de(p, padrao: str) -> dict:
    return {"ok": False, "motivo": (p or {}).get("motivo") or padrao}


def _deitadas(itens, pede=()) -> list[dict]:
    """As barras deitadas do kit, com a marca das que pedem ação (`al`)."""
    return [dict(b, al=b["r"] in pede) for b in barras_deitadas(itens)]


def _p(n, mx) -> float:
    return round(max(0, n or 0) / (mx or 1) * 100, 1)


def usina(nome, cliente: str = "") -> str:
    """O nome da usina sem o cliente e sem a UF que o Radar escreve junto ("Cliente - Usina - UF") e sem gritar: a
    coluna ao lado já diz o cliente."""
    partes = [p.strip() for p in str(nome or "").split(" - ") if p.strip()]
    partes = [p for p in partes if p.lower() != str(cliente or "").strip().lower()
              and not (len(p) == 2 and p.isupper())] or partes
    t = " - ".join(partes)
    if t.isupper():
        t = " ".join(w.lower() if w.lower() in _MINUSCULAS
                     else (w if any(c.isdigit() for c in w) or len(w) <= 2 else w.capitalize()) for w in t.split())
    return t


def servico(s) -> str:
    """'LIMPEZA DE MÓDULOS' → 'Limpeza de módulos'."""
    return str(s or "").capitalize()


def reais(v) -> str:
    return "R$ " + mil(v)


def reais_mil(v) -> str:
    return "R$ " + virg((v or 0) / 1000, 1) + " mil"


def semana_de(hoje: date) -> tuple[date, date]:
    """(segunda, domingo) da semana do painel: a de agora; no sábado e no domingo, a que começa na segunda."""
    seg = hoje - timedelta(days=hoje.weekday()) + (timedelta(days=7) if hoje.weekday() >= 5 else timedelta())
    return seg, seg + timedelta(days=6)


def _na_janela(i, a: date, b: date) -> bool:
    return bool(i["inicio"]) and i["inicio"] <= b.isoformat() and (i["fim"] or i["inicio"]) >= a.isoformat()


# ── a programação (Planejamento) ─────────────────────────────────────────────────────────�
def _programacao(p) -> dict:
    if not (p or {}).get("ok"):
        return _fora_de(p, "O cronograma da Zeladoria não foi lido agora.")
    try:
        seg, dom = semana_de(date.fromisoformat(p["hoje"]))
    except (KeyError, TypeError, ValueError):
        return _fora_de(None, "O cronograma veio sem a data de hoje.")
    itens = p["itens"]
    sem0 = [i for i in itens if _na_janela(i, seg, dom)]
    sem1 = [i for i in itens if _na_janela(i, seg + timedelta(days=7), dom + timedelta(days=7)) and i not in sem0]
    atras = sorted((i for i in itens if i["atrasado"]), key=lambda i: i["plan_ini"])
    cols = []
    for w in range(SEMANAS):
        a, b = seg + timedelta(days=7 * w), dom + timedelta(days=7 * w)
        da = [i for i in itens if _na_janela(i, a, b)]
        par = sum(1 for i in da if i["status"] == "standby")
        cols.append({"rot": f"{a:%d/%m}", "valor": len(da), "partes": [("ip-g-forte", len(da) - par), ("ip-g-leve", par)],
                     "dica": f"Semana de {a:%d/%m} a {b:%d/%m}: {len(da)} serviço{pl(len(da))}, {par} parado{pl(par)}"})
    c0 = Counter(i["status"] for i in sem0)
    duas = sorted(sem0 + sem1, key=lambda i: (i["inicio"], i["usina"]))

    def linha(i):
        return {"usina": usina(i["usina"], i["cliente"]), "cliente": i["cliente"], "servico": servico(i["servico"]),
                "inicio": dia_mes(i["inicio"]), "fim": dia_mes(i["fim"]), "plan": " a ".join(
                    x for x in (dia_mes(i["plan_ini"]), dia_mes(i["plan_fim"])) if x),
                "sit": SITUACAO.get(i["status"], i["status"]), "atrasado": i["atrasado"],
                "origem": ORIGEM.get(i["fonte"], i["fonte"])}

    return {"ok": True, "de": f"{seg:%d/%m}", "ate": f"{dom:%d/%m}", "ate2": f"{dom + timedelta(days=7):%d/%m}",
            "n": len(sem0), "exec": c0["execucao"], "par": c0["standby"], "seguinte": len(sem1),
            "total": len(itens), "par_total": sum(1 for i in itens if i["status"] == "standby"),
            "atras": len(atras), "graf": pilhas(cols, w=520, h=84), "n_duas": len(duas),
            "linhas": [linha(i) for i in duas[:LISTA_PROG]], "atrasados": [linha(i) for i in atras[:LISTA]]}


# ── os serviços em andamento (Serviços › Em andamento) ──────────────────────────────────────────�
def _andamento(p) -> dict:
    if not (p or {}).get("ok"):
        return _fora_de(p, "Os serviços em andamento não foram lidos agora.")
    itens = p["itens"]
    ca, tipos = Counter(x["situacao"] for x in itens), Counter(x["tipo"] for x in itens)
    atr = sorted((x for x in itens if x["atrasado"]), key=lambda x: (x["situacao"] != "execucao", x["texto"]))
    return {"ok": True, "n": len(itens), "atras": len(atr), "fechar": ca["fechar"],
            "hb": _deitadas([("A começar", ca["comecar"]), ("Em execução", ca["execucao"]),
                             ("Executado, a fechar", ca["fechar"])]),
            "de_cotacao": tipos["cot"] + tipos["os"], "de_rota": tipos["rota"], "planejados": tipos["plan"],
            "do_app": tipos["app"], "aviso_app": p.get("aviso_app") or "",
            "por_servico": _deitadas(Counter(servico(x["servico"]) for x in itens).most_common()),
            "linhas": [{"usina": usina(x["usina"], x["cliente"]), "cliente": x["cliente"],
                        "servico": servico(x["servico"]), "sit": x["texto"].split(" · faltam")[0], "faltas": x["faltas"],
                        "vencidas": x["vencidas"]} for x in atr[:LISTA]]}


# ── as cotações esperando decisão (Cotações) ───────────────────────────────────────────────�
def _cotacoes(p) -> dict:
    if not (p or {}).get("ok"):
        return _fora_de(p, "As cotações não foram lidas agora.")
    itens = p["itens"]
    an, hd = sum(1 for c in itens if c["quem"] == "analista"), sum(1 for c in itens if c["quem"] == "head")
    grupos: dict = {}
    for c in itens:
        g = grupos.setdefault((c["usina"], c["servico"]), {"n": 0, "quem": set(), "dias": 0, "cliente": c["cliente"]})
        g["n"] += 1
        g["quem"].add("Analista" if c["quem"] == "analista" else "Head")
        g["dias"] = max(g["dias"], c["dias"])
    pares = sorted(grupos.items(), key=lambda kv: (-kv[1]["dias"], -kv[1]["n"], kv[0]))
    faixas, antes = [], -1
    for teto, rot in ESPERA:
        faixas.append((rot, sum(1 for c in itens if c["dias"] > antes and (teto is None or c["dias"] <= teto))))
        antes = teto if teto is not None else antes
    mx = max((g["n"] for _k, g in pares), default=0) or 1
    rod = p.get("rodadas") or {}
    return {"ok": True, "n": len(itens), "an": an, "hd": hd, "hd_usinas": p.get("head_usinas") or 0,
            "max": max((c["dias"] for c in itens), default=0), "hb": _deitadas(faixas, pede=(ESPERA[-1][1],)),
            "n_pares": len(pares), "abertas": rod.get("Aberto", 0), "vencidas": rod.get("Expirado", 0),
            "fechadas": rod.get("Fechado", 0),
            "linhas": [{"usina": usina(k[0], g["cliente"]), "cliente": g["cliente"], "servico": servico(k[1]),
                        "n": g["n"], "p": _p(g["n"], mx), "quem": " e ".join(sorted(g["quem"])), "dias": g["dias"],
                        "pede": g["dias"] > 30} for k, g in pares[:LISTA]]}


# ── a criticidade (Criticidade) ────────────────────────────────────────────────────────�
def _criticidade(p) -> dict:
    if not (p or {}).get("ok"):
        return _fora_de(p, "As rondas da Zeladoria não foram lidas agora.")
    ls = p["linhas"]
    crit = [x for x in ls if x["classe"] == "tint-critical" and not x["recente"]]
    sem_ronda = [x for x in crit if (x["dias"] or 0) >= SEM_RONDA]
    com_nota = sorted((x for x in crit if (x["dias"] or 0) < SEM_RONDA), key=lambda x: -(x["pont"] or 0))
    # a usina marcada "com serviço recente" fica fora do ranking, como na tela Criticidade: tem a barra dela, e a
    # barra "Crítico" diz o mesmo número do painel
    rec = sum(1 for x in ls if x["recente"])
    cc, ra = Counter(x["classe"] for x in ls if not x["recente"]), p.get("ra") or {}
    mx = max((x["pont"] or 0 for x in com_nota), default=0) or 1
    return {"ok": True, "n": len(crit), "total": len(ls), "nota": len(com_nota), "sem_ronda": len(sem_ronda),
            "hb": _deitadas([("Crítico", cc["tint-critical"]), ("Atenção", cc["tint-warn"]), ("OK", cc["tint-good"])]
                            + ([("Com serviço recente", rec)] if rec else []), pede=("Crítico",)),
            "ra": {"atrasadas": ra.get("atrasadas") or 0, "ok": ra.get("ok") or 0, "total": ra.get("total") or 0,
                   "hb": _deitadas([(rot, ra.get(k) or 0) for k, rot in RONDAS])},
            "linhas": [{"usina": usina(x["usina"], x["cliente"]), "cliente": x["cliente"], "pont": x["pont"] or 0,
                        "p": _p(x["pont"], mx), "veg": x["veg"], "veg_pede": (x["veg"] or 0) >= NOTA_ALTA,
                        "suj": x["suj"], "suj_pede": (x["suj"] or 0) >= NOTA_ALTA, "dias": x["dias"] or 0,
                        "ultima": dia_mes(x["ultima"])} for x in com_nota[:LISTA]]}


# ── o farol contratual (Farol Contratual) ──────────────────────────────────────────────────
def _farol(p) -> dict:
    if not (p or {}).get("ok"):
        return _fora_de(p, "O Farol Contratual não foi lido agora.")
    venc = sorted(p["vencidas"], key=lambda x: (-(x["venceu_ha"] or 0), x["usina"]))
    por_cli = Counter(x["cliente"] or "Sem cliente" for x in venc).most_common()
    cols = [{"rot": curto(c, 11), "valor": n, "partes": [("ip-g-forte", n)],
             "dica": f"{c}: {n} usina{pl(n)} com a lavagem vencida"} for c, n in por_cli[:6]]
    mx = max((x["dias_lm"] or 0 for x in venc), default=0) or 1
    return {"ok": True, "n": len(venc), "total": p["n"], "cont": p["cont"], "graf": pilhas(cols, w=380, h=84),
            "linhas": [{"usina": usina(x["usina"], x["cliente"]), "cliente": x["cliente"], "dias_lm": x["dias_lm"],
                        "p": _p(x["dias_lm"], mx), "venceu_ha": x["venceu_ha"], "sv": FAROL.get(x["sv"], x["sv"])}
                       for x in venc[:LISTA]]}


# ── os pagamentos (Financeiro › Pagamentos) ────────────────────────────────────────────────
def _pagamentos(p) -> dict:
    if not (p or {}).get("ok"):
        return _fora_de(p, "As parcelas do Financeiro não foram lidas agora.")
    c = p["cont"]
    atr = sorted(p["atrasadas"], key=lambda x: (-x["dias"], -x["valor"]))
    breve = sorted(p["breve"], key=lambda x: (x["dias"], -x["valor"]))
    mx = max((x["valor"] for x in atr), default=0) or 1
    return {"ok": True, "n": len(atr), "valor": reais(sum(x["valor"] for x in atr)),
            "valor_mil": reais_mil(sum(x["valor"] for x in atr)), "breve": len(breve),
            "valor_breve": reais(sum(x["valor"] for x in breve)),
            "hb": _deitadas([("Atrasadas", c.get("Atrasado", 0)), ("Vencem em 7 dias", c.get("Vence em breve", 0)),
                             ("A vencer", c.get("A vencer", 0)), ("Sem data prevista", c.get("Sem data prevista", 0))],
                            pede=("Atrasadas",)),
            "linhas": [{"cliente": x["cliente"], "prev": dia_mes(x["prev"]), "dias": x["dias"], "valor": reais(x["valor"]),
                        "p": _p(x["valor"], mx)} for x in atr[:LISTA]],
            "linhas_breve": [{"cliente": x["cliente"], "prev": dia_mes(x["prev"]), "valor": reais(x["valor"]),
                              "em": "hoje" if x["dias"] <= 0 else f"em {x['dias']} dia{pl(x['dias'])}"}
                             for x in breve[:LISTA]]}


# ── as pendências ────────────────────────────────────────────────────────────────────�
def _pendencias(p) -> list[dict]:
    rotulos = (("Fornecedores não liberados", "fornecedores"), ("Documentos vencidos", "documentacao"),
               ("Danos em aberto", "danos"), ("Fila de prioridades", "prioridades"),
               ("Contratos anuais com alerta", "contratos"))
    # a Segurança das OS fica dita, sem número: enquanto os terceiros não usam o link, o mural marca quase toda OS com
    # dia vermelho, e um número desses na capa seria alarme falso (26/12/2026: 131 OS no mural)
    seg = {"rot": "Segurança das OS", "val": None, "sem": "a ligar", "url": URLS["seguranca"], "pede": False,
           "nota": "o mural ainda marca quase tudo"}
    if not (p or {}).get("ok"):
        nota = (p or {}).get("motivo") or "sem leitura agora"
        return [{"rot": rot, "val": None, "sem": "sem leitura", "nota": nota, "url": URLS[u], "pede": False}
                for rot, u in rotulos] + [seg]
    nl, dv, dc = p["nao_liberados"], p["docs_vencidos"], p["docs_vencidos_colab"]
    return [
        {"rot": rotulos[0][0], "val": mil(nl), "url": URLS["fornecedores"], "pede": bool(nl),
         "nota": f"{p['nao_liberados_em_servico']} com serviço em andamento" if nl else "todos liberados"},
        {"rot": rotulos[1][0], "val": mil(dv), "url": URLS["documentacao"], "pede": bool(dv),
         "nota": "de fornecedores" + (f" · {mil(dc)} de colaboradores" if dc else "")},
        {"rot": rotulos[2][0], "val": mil(p["danos"]), "url": URLS["danos"], "pede": False,
         "nota": f"{mil(p['danos_modulos'])} módulo{pl(p['danos_modulos'])} a repor · {p['danos_mais30']} há mais de 30 dias"
         if p["danos"] else "nenhum dano em aberto"},
        {"rot": rotulos[3][0], "val": mil(p["fila"]), "url": URLS["prioridades"], "pede": False,
         "nota": f"{p['fila_sem_cotacao']} ainda sem cotação" if p["fila"] else "fila vazia"},
        {"rot": rotulos[4][0], "val": mil(p["contratos_com_alerta"]), "url": URLS["contratos"], "pede": False,
         "nota": f"de {p['contratos']} · {mil(p['contratos_usinas'])} usina{pl(p['contratos_usinas'])} com alerta"},
        seg]


def vista(c: dict) -> dict:
    """Tudo o que o `_inicio_zeladoria.html` desenha, a partir da cópia."""
    if not c.get("lido"):
        return {"lido": False, "espera": True}
    partes = c.get("partes") or {}
    # `renovando`: a cópia entregue venceu e a nova se lê por trás; a página busca o bloco de novo e troca os números
    return {"lido": True, "espera": bool(c.get("renovando")), "lido_em": c.get("lido_em") or "", "urls": URLS,
            "prog": _programacao(partes.get("programacao")), "serv": _andamento(partes.get("andamento")),
            "cot": _cotacoes(partes.get("cotacoes")), "crit": _criticidade(partes.get("criticidade")),
            "farol": _farol(partes.get("farol")), "pag": _pagamentos(partes.get("pagamentos")),
            "pend": _pendencias(partes.get("pendencias")),
            "atrasos": sorted(k for k, p in partes.items() if p.get("atrasado"))}
