"""As regras do Levi sobre o que vai em cada lista do Nexus IA Insights, aplicadas pelo Nexus depois da IA (25/12/2026).

O pedido à IA (`diagnostico.PEDIDO`) já diz as mesmas regras; aqui elas valem mesmo quando o modelo não as segue. Tudo sai
do texto do dossiê, o mesmo que a IA leu:

- a frase do alto é a calculada (`ofensores`), e não a da IA: naquele dia a IA chamou uma string fora de "inversor
  desligado";
- string fora é da Performance ("essa parte de verificar string fora do inversor é um trabalho da performance [...] não é
  trabalho do supervisor de campo"): sem OS de recomposição, pedido a ela em "pendente"; com a OS aberta, "direcionar a
  equipe" em "tem que fazer"; com a OS pausada, "pendente" com o motivo;
- ativo com falhas ("se a engenharia já estiver acompanhando, show de bola [...] ele só iria dar um check. Se não, aí ele
  poderia [...] solicitar à engenharia"): acompanhado, só Visualizar; não acompanhado, pedido à Engenharia. Só mexe no que a
  IA citou: a usina sem o assunto na lista não ganha um item por ativo;
- o chamado de garantia que espera o supervisor é tarefa dele, e não do fabricante (69 dos 320 chamados de 25/12);
- a parada que já normalizou, com a OS já fechada, não está pendente; e a mesma OS não aparece em duas listas.
"""
from __future__ import annotations

import re

from . import ofensores as OF

VERSAO = 1                   # vai no guardado: o de outra versão é arrumado na abertura (`diagnostico.com_as_regras`)
LISTAS = ("tem_que_fazer", "pode_fazer", "pendente")
MAX_LISTA = 5                # a IA manda até 4; as regras somam sem deixar a lista crescer (saem os últimos da IA)
NOMES = 3
ESPERA_SUPERVISOR = "aguardando retorno do supervisor"     # `chamados_vista.ESPERA_SUPERVISOR`, sem maiúscula
TEMAS = {"performance": "verificacao de ativo", "engenharia": "analise de recorrencia de falha"}
_RX_OS = re.compile(r"(?<![\d.,/])(\d{4,6})(?![\d.,]\d)")
_RX_NUM = re.compile(r"\d{1,3}(?:\.\d{1,3})*")


def _plano(t) -> str:
    from .diagnostico import _sem_acento
    return _sem_acento(t)


def _secao(dossie: str, nome: str) -> str:
    """O corpo da seção que começa por `nome` (o número dela muda com a versão do dossiê)."""
    m = re.search(rf"^## \d+\. {re.escape(nome)}[^\n]*\n(.*?)(?=^## |\Z)", dossie or "", re.S | re.M)
    return m.group(1) if m else ""


def _tabela(texto: str, primeira: str) -> list[dict]:
    """As linhas da tabela cujo cabeçalho começa pela coluna `primeira`, cada uma {coluna: célula}."""
    out, cab = [], None
    for linha in texto.splitlines():
        if not linha.startswith("|"):
            cab = None
            continue
        cel = [c.strip() for c in linha.strip().strip("|").split("|")]
        if cel[0] == primeira:
            cab = cel
        elif cab and len(cel) == len(cab) and not set(cel[0]) <= set("-: "):
            out.append(dict(zip(cab, cel)))
    return out


def _e(nomes: list[str]) -> str:
    return nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1] if nomes else ""


def _varios(nomes: list[str]) -> str:
    return _e(nomes) if len(nomes) <= NOMES else ", ".join(nomes[:NOMES]) + f" e mais {len(nomes) - NOMES}"


def _usina(dossie: str) -> str:
    nome, cod = (re.search(rf"^- {c}: (.+)$", dossie or "", re.M) for c in ("Usina", "Código"))
    return (nome.group(1).strip() if nome else "Usina") + (f" ({cod.group(1).strip()})" if cod else "")


def _pedir(setores: list[dict] | None, nome: str) -> dict | None:
    s = next((s for s in setores or [] if _plano(s.get("nome")) == _plano(nome)), None)
    if not s:
        return None
    temas = s.get("temas") or []
    t = next((t for t in temas if TEMAS.get(_plano(nome), "-") in _plano(t.get("nome"))), None) or {}
    return {"tipo": "pedir", "setor_id": s["setor_id"], "setor": s["nome"], "tema_id": t.get("tema_id", ""), "tema": t.get("nome", "")}


def _item(texto: str, os_: str = "", tipo: str = "os", destino=None, ver: str = "", pedido: str = "") -> dict:
    return {"texto": texto, "os": os_, "os_tipo": tipo if os_ else "", "destino": destino,
            "ver": ver, "pedido": pedido if destino and destino.get("tipo") == "pedir" else "", "regra": True}


def _os_do_item(x: dict) -> set[str]:
    return ({str(x["os"])} if x.get("os") else set()) | set(_RX_OS.findall(x.get("texto") or ""))


def _citadas(diag: dict) -> set[str]:
    return {o for l in LISTAS for x in diag[l] for o in _os_do_item(x)}


def _tirar(diag: dict, sai) -> list[tuple[str, dict]]:
    """Tira das três listas os itens em que `sai(lista, item)` é verdade; devolve os que saíram."""
    fora = []
    for l in LISTAS:
        ficam = []
        for x in diag[l]:
            (fora.append((l, x)) if sai(l, x) else ficam.append(x))
        diag[l] = ficam
    return fora


# ── a string fora ────────────────────────────────────────────────────────────────────────────────────────────────────
_RX_INV_FORA = re.compile(r"^  - ([^:\n]+): (\d+) strings? \(([^)]*)\), fora desde (\d{2}/\d{2})[^,]*, perda até agora ([^;\n]+)"
                          r"(?:; OS vinculada: ([^\n]+))?$", re.M)
_RX_LINHA_OS = re.compile(r"^- OS (\d{4,6});[^\n]*recomposi[cç][aã]o de strings?[^\n]*$", re.M | re.I)


def _mesmo_inversor(a: str, b: str) -> bool:
    """ "Inversor 5" da fonte é o "Inversor 1.5" do Fracttal (o bloco e o número), quando a fonte não diz o bloco. """
    na, nb = (_RX_NUM.search(t) for t in (a, b))
    if not na or not nb:
        return False
    na, nb = na.group(0), nb.group(0)
    return na == nb or ("." not in na and nb == f"1.{na}")


def _os_de_recomposicao(dossie: str) -> list[dict]:
    """As OS ABERTAS de recomposição de string da seção das OS: {os, inversores (vazio = a OS não diz qual), quando, pausa}."""
    out = {}
    for m in _RX_LINHA_OS.finditer(_secao(dossie, "OS e manutenção")):
        l = m.group(0)
        quando = re.search(r"atrasada há \d+ d(?:ias?)?|programada para \d{2}/\d{2}", l.split("no prazo")[0])
        atraso = re.search(r"atrasada há (\d+) d", l)
        pausa = re.search(r"; motivo: ([^;]+)", l)
        out[m.group(1)] = {"os": m.group(1), "inversores": re.findall(r"Inversor \d{1,3}(?:\.\d{1,3})*", l),
                           "quando": f"atrasada há {atraso.group(1)} dias" if atraso else quando.group(0) if quando else "",
                           "pausa": pausa.group(1).strip() if pausa else ""}
    return list(out.values())


def _strings(diag: dict, dossie: str, setores) -> None:
    invs = [{"nome": n.strip()[:1].upper() + n.strip()[1:], "n": int(q), "strings": s.strip(), "desde": d, "perda": p.strip(), "vinc": v}
            for n, q, s, d, p, v in _RX_INV_FORA.findall(_secao(dossie, "Strings e trackers"))]
    # o "verificar a string" sem OS não é do supervisor, com ou sem string fora agora
    _tirar(diag, lambda l, x: re.search(r"\bstrings?\b", _plano(x["texto"])) and not _os_do_item(x))
    if not invs:
        return
    recs, com, sem = _os_de_recomposicao(dossie), {}, []
    for i in invs:
        abertas = re.findall(r"(\d{4,6}) \(aberta\)", i["vinc"])
        abertas += [r["os"] for r in recs if r["os"] not in abertas and any(_mesmo_inversor(i["nome"], n) for n in r["inversores"])]
        for o in abertas:
            com.setdefault(o, []).append(i["nome"])
        if not abertas:
            sem.append(i)
    por_os, ditas = {r["os"]: r for r in recs}, _citadas(diag)
    andando = {o: ns for o, ns in com.items() if not (por_os.get(o) or {}).get("pausa")}
    if andando and not (set(andando) & ditas):
        o1 = next(iter(andando))
        quando = (por_os.get(o1) or {}).get("quando")
        quais = f"{_varios(andando[o1])}" + (f" ({quando})" if quando else "") if len(andando) == 1 else \
            f"em {len({n for ns in andando.values() for n in ns})} inversores"
        diag["tem_que_fazer"].append(_item(
            f"Direcionar a equipe para a recomposição de string: OS {_varios(list(andando))}, {quais}", o1, ver="os"))
    for o, ns in com.items():
        if o not in andando and o not in ditas:
            diag["pendente"].append(_item(f"Recomposição de string pausada: OS {o}, {_varios(ns)}, motivo {por_os[o]['pausa'].lower()}", o, ver="os"))
    if not sem:
        return
    n, nomes = sum(i["n"] for i in sem), [i["nome"] for i in sem]
    fechadas = sorted({o for i in sem for o in re.findall(r"(\d{4,6}) \(já fechada\)", i["vinc"])})
    if len(sem) == 1:
        i = sem[0]
        nomes_s = ("string " if re.match(r"[\d.]+(,|$)", i["strings"]) else "") + i["strings"]
        quais = (f"{nomes_s} fora " if n <= NOMES else "") + f"desde {i['desde']}"
        alvo = ("String fora no " if n == 1 else f"{n} strings fora no ") + i["nome"]
        if fechadas:
            txt = f"{alvo}: a OS {_e(fechadas)} já fechou e a string segue fora ({quais})"
        else:
            txt = alvo + (", ainda sem OS de recomposição" if i["vinc"] else "") + f": {quais}"
    else:
        # sem a leitura dos vínculos de algum deles não se afirma que não há OS
        txt = f"{n} strings fora em {len(sem)} inversores" + (", ainda sem OS de recomposição" if all(i["vinc"] for i in sem) and not fechadas else "") \
            + f": {_varios(nomes)}"
    pedido = f"{_usina(dossie)}: verificar e abrir a OS de recomposição de string. " + "; ".join(
        f"{i['nome']}: {i['strings']} fora desde {i['desde']}, perda até agora {i['perda']}" for i in sem[:8]) \
        + (f"; e mais {len(sem) - 8} inversores" if len(sem) > 8 else "") + "." \
        + (f" OS já fechada com a string ainda fora: {_e(fechadas)}." if fechadas else "")
    destino = _pedir(setores, "Performance")
    diag["pendente"].insert(0, _item(txt, destino=destino, ver="" if destino else "performance", pedido=pedido))


# ── o ativo com falhas e a Engenharia ────────────────────────────────────────────────────────────────────────────────
_RX_ATIVO = re.compile(r"^  - (.+?) \(([^()]+)\), [^\[\n]*\[(crítico|atenção)\]: ([^\n]*)$", re.M)
# o que afirma que ela já olha ("em acompanhamento pela Engenharia", "sob análise da Engenharia") e o que só espera por ela
# ("depende da análise da Engenharia"): sem ninguém em acompanhamento, o primeiro sai e o segundo ganha o pedido
_RX_ACOMPANHA = re.compile(r"(em acompanhamento|(em|sob) (analise|avaliacao)) (pela|da|na|com a) engenharia|"
                           r"engenharia (ja )?(esta )?(acompanha|analisa|avalia)")
_RX_ESPERA_ENG = re.compile(r"\b(aguarda\w*|depende\w*|espera\w*)\b.*\bengenharia")
# quem de fora da equipe a pendência espera: ela não sai por repetir a OS do "tem que fazer" nem por a parada ter voltado
_RX_TERCEIRO = re.compile(r"fabricante|garantia|concessionaria|protocolo|fornecedor|cliente|\bpecas?\b|material|de acordo|\bpt\b")


def _engenharia(diag: dict, dossie: str, setores) -> None:
    sec = _secao(dossie, "Engenharia")
    m = re.search(r"^- Ativos em acompanhamento pela Engenharia: ([^\n]*)\n?((?:  [^\n]*\n?)*)", sec, re.M)
    if not m or "sem leitura" in m.group(1):
        return
    seguidos = {c for c in re.findall(r"^  - ([^;\n]+); em análise", m.group(2), re.M)}
    ativos = [{"nome": n.strip(), "cod": c.strip(), "num": (_RX_NUM.search(n) or [""])[0], "det": d} for n, c, _, d in _RX_ATIVO.findall(sec)]
    pedir, passam, destino = [], [], _pedir(setores, "Engenharia")

    def trata(l, x):
        t = _plano(x["texto"])
        d = x.get("destino") or {}
        pede = d.get("tipo") == "pedir" and _plano(d.get("setor")) == "engenharia"
        diz = not pede and bool(_RX_ACOMPANHA.search(t))
        espera = not pede and not diz and d.get("tipo") != "pedir" and bool(_RX_ESPERA_ENG.search(t))
        if not (pede or diz or espera):
            return False
        nums = set(re.findall(r"(?<![\d.,])\d{1,3}\.\d{1,3}(?![\d,]|\.\d)", x["texto"]))
        citados = [a for a in ativos if a["num"] in nums and _plano(a["nome"]).split()[0] in t]
        if citados and all(a["cod"] in seguidos for a in citados):
            x.update(destino={"tipo": "ver", "onde": "engenharia"}, ver="engenharia", pedido="")
            return False
        if citados and pede:
            if l != "pendente":              # solicitar à Engenharia é pendência com outro setor, com o texto da IA
                passam.append(x)
            ditos.update(a["cod"] for a in citados)
            return l != "pendente"
        if citados:
            pedir.extend(a for a in citados if a["cod"] not in seguidos and a not in pedir)
            return True
        if espera and destino and not seguidos:
            x.update(destino=destino, pedido=f"{_usina(dossie)}: {x['texto']}")
            return False
        return diz and not seguidos          # ninguém está em acompanhamento: a afirmação não chega à tela

    ditos: set[str] = set()
    _tirar(diag, trata)
    diag["pendente"] += passam
    pedir = [a for a in pedir if a["cod"] not in ditos]
    if pedir:
        nomes = [a["nome"] for a in pedir]
        texto = f"{_varios(nomes)} com falhas repetidas: a Engenharia ainda não acompanha"
        det = "; ".join(f"{a['nome']} ({a['cod']}): " + ", ".join(p.strip() for p in a["det"].split(";")
                        if re.match(r"\s*(falhas em 30 dias|em 7 dias|MTBF|MTTR)", p)).replace("falhas em 30 dias: ", "falhas em 30 dias ")
                        .replace("em 7 dias: ", "em 7 dias ") for a in pedir[:6])
        det = re.sub(r"falhas em 30 dias (\d+)", r"\1 falhas em 30 dias", re.sub(r"(?<!\d )em 7 dias (\d+)", r"\1 em 7 dias", det))
        diag["pendente"].append(_item(texto, destino=destino, ver="engenharia",
                                      pedido=f"{_usina(dossie)}: analisar a recorrência de falha. {det}."))


# ── o chamado que espera o supervisor ────────────────────────────────────────────────────────────────────────────────
def _chamados(diag: dict, dossie: str) -> None:
    todos = _tabela(_secao(dossie, "Chamados de garantia"), "OS")
    meus = [c for c in todos if ESPERA_SUPERVISOR in _plano(c.get("Status no fabricante"))]
    if not meus:
        return
    dele = {c["OS"] for c in meus}
    # o item da IA só desses chamados sai (dizia "aguardando o fabricante"); o que junta outra OS fica
    _tirar(diag, lambda l, x: _os_do_item(x) and _os_do_item(x) <= dele and re.search(r"chamado|garantia|fabricante", _plano(x["texto"])))

    def dias(c):
        m = re.match(r"(\d+)", c.get("Aberto há") or "")
        return int(m.group(1)) if m else 0
    meus.sort(key=dias, reverse=True)
    if len(meus) == 1:
        c = meus[0]
        eq, fab = ("" if c.get(k) in (None, "—") else c[k] for k in ("Equipamento", "Fabricante"))
        quem = ", ".join(v for v in (eq, "" if _plano(fab) in _plano(eq) else fab) if v)
        txt = f"Responder ao chamado da OS {c['OS']}" + (f" ({quem})" if quem else "") + ": " \
            + (f"aberto há {c['Aberto há']}, " if dias(c) else "") + "espera o retorno do supervisor"
    else:
        txt = f"Responder aos {len(meus)} chamados que esperam o supervisor: OS {_varios([c['OS'] for c in meus])}" \
            + (f", o mais antigo há {dias(meus[0])} dias" if dias(meus[0]) else "")
    diag["tem_que_fazer"].append(_item(txt, meus[0]["OS"], "chamado", ver="chamados"))


# ── a parada já normalizada e a OS repetida ──────────────────────────────────────────────────────────────────────────
def _normalizadas(diag: dict, dossie: str) -> None:
    cos = _secao(dossie, "COS")
    voltou = {o for r in _tabela(cos, "Início") if re.match(r"\d{2}/\d{2}", r.get("Voltou em") or "") for o in _RX_OS.findall(r.get("OS") or "")}
    # a OS citada noutra seção (as OS abertas, os chamados, a pausa, a PT) ainda está viva; a do COS agora também
    agora = "\n".join(l for l in cos.split("\n\n")[0].splitlines())
    vivas = set(_RX_OS.findall(agora)) | {o for s in ("OS e manutenção", "Equipamentos com OS", "Chamados de garantia", "Segurança",
                                                      "Demandas entre setores", "Programação do PCM") for o in _RX_OS.findall(_secao(dossie, s))}
    mortas = voltou - vivas
    # olhar a recorrência de uma parada que já voltou continua valendo, e o chamado com a concessionária também; o que sai é
    # a própria parada dada como pendente
    _tirar(diag, lambda l, x: l == "pendente" and _os_do_item(x) and _os_do_item(x) <= mortas and _da_equipe(x))


def _da_equipe(x: dict) -> bool:
    """A pendência não espera setor (sem o botão do pedido) nem terceiro."""
    return (x.get("destino") or {}).get("tipo") != "pedir" and not _RX_TERCEIRO.search(_plano(x["texto"]))


def _sem_repetir(diag: dict) -> None:
    """A OS que o supervisor já tem que cobrar da equipe não aparece de novo como "pendente"."""
    dele = {x["os"] for x in diag["tem_que_fazer"] if x.get("os")}
    diag["pendente"] = [x for x in diag["pendente"] if x.get("os") not in dele or not _da_equipe(x)]


def _cortar(diag: dict) -> None:
    """A lista não passa de `MAX_LISTA`: quem sai é o último item da IA, nunca o das regras."""
    for l in LISTAS:
        while len(diag[l]) > MAX_LISTA:
            i = next((i for i in range(len(diag[l]) - 1, -1, -1) if not diag[l][i].get("regra")), len(diag[l]) - 1)
            diag[l].pop(i)


def aplicar(diag: dict | None, dossie: str, setores: list[dict] | None = None) -> None:
    """Põe as regras no diagnóstico lido da resposta da IA, no lugar. Antes de `diagnostico.conferir`."""
    if not diag:
        return
    for l in LISTAS:
        diag[l] = list(diag.get(l) or [])
    frase = OF.da_marca(dossie)
    if frase:
        diag.update(situacao=frase, situacao_os={}, situacao_nexus=True)
    _strings(diag, dossie, setores)
    _engenharia(diag, dossie, setores)
    _chamados(diag, dossie)
    _normalizadas(diag, dossie)
    _sem_repetir(diag)
    _cortar(diag)
