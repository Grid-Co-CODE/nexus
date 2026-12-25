"""A frase do alto do prontuário e os principais ofensores, calculados pelo Nexus (25/12/2026).

Levi, sobre a frase do Nexus IA Insights: "ele fala muito de dado, só que ele não dá o direcionamento resumido, sabe?
Porque isso, porque aquilo, entendeu? Poderia ser assim, a usina está com a meta mês 42%, em PR 80%, por causa disso,
principais ofensores. Aí diz o que está parado em ocorrências, quais são as tarefas atrasadas, o que está fora, o que de
string está fora, o que de tracker está parado".

Quem escreve é a conta, e não a IA: no texto da IA do dia do pedido, uma string fora virou "1 inversor desligado" e o
número ia "até ontem" com o último dado de cinco dias antes. A IA escreve só as três listas (o que fazer); a frase dela
fica para o dia sem a performance do mês (`diagnostico.situacao_do_nexus`).

- `calcular` devolve a frase (o que pesa entre `**`), a versão curta dela, que é a da tela, e as células. Aqui não se lê
  fonte nenhuma: entram a linha da Visão
  do responsável (`u`), a da lista de usinas (`x`), os medidores do painel, as strings e os trackers
  (`prontuario.strings_trackers`) e o dia a dia do mês (`responsaveis.serie_diaria`).
- Baixo e bom são os da Visão (a cor de cada medidor). A única régua daqui é a do sol (`SOL_OK`).
- O PR só conta o dia com irradiação medida: com a estação sem leitura, a frase diz até que dia o sol foi medido e o que
  a geração fez depois dele, sem dar causa ao trecho cego.
"""
from __future__ import annotations

import re
from datetime import date

from .prontuario import _float, _int, num

SOL_OK = 95.0             # % da irradiação prevista: abaixo disso, faltou sol
CAUDA_MIN = 2             # dias gerando sem irradiação medida para a frase falar deles (1 dia é o atraso normal da coleta)
MUDOU = 5.0               # pontos da meta entre antes e depois para dizer que a geração caiu ou subiu
PERDA_MIN = 1.0           # % da meta do período: perda menor que isto não explica a meta
IGUAL, PERTO = 1.0, 3.0   # pontos de PR abaixo do previsto: menos de 1 é o previsto (72,9% contra 73,0%); até 3, "um pouco menos"
NOTA_MAX = 45             # letras do detalhe da célula: mais que isto passa de duas linhas na coluna dela
NOMES = 3                 # quantos trackers ou inversores a célula diz pelo nome
_BAIXO = ("critico", "alerta")
SEM_LEITURA = "Sem leitura"
MARCA = "- Situação do mês, calculada pelo Nexus: "


# ── a escrita ────────────────────────────────────────────────────────────────────────────────────────────────────────
def plana(frase: str) -> str:
    return (frase or "").replace("**", "")


def html(frase: str):
    """A frase para o template: o que está entre `**` abre o cartão da Performance (a medição de cada número) e o resto
    sai escapado."""
    from markupsafe import Markup, escape
    return Markup("").join(Markup('<a href="#pu-perf" data-pu-abre="perf">{}</a>').format(t) if i % 2 else escape(t)
                           for i, t in enumerate((frase or "").split("**")))


def _pct(v: float) -> str:
    return f"{num(v, 0)}%"


def _dm(dia: int, hoje: date) -> str:
    return f"{dia:02d}/{hoje.month:02d}"


def _mwh(kwh) -> str:
    """ "50,7 MWh perdidos no mês"; vazio quando a perda não chega a 0,1 MWh. """
    v = round((_float(kwh) or 0.0) / 1000, 1)
    return "" if v < 0.1 else f"{num(v)} MWh {'perdido' if v < 2 else 'perdidos'} no mês"


def _e_mais(nomes: list[str]) -> str:
    resto = len(nomes) - NOMES
    return ", ".join(nomes[:NOMES]) + (f" e mais {resto}" if resto > 0 else "")


def nota(c: dict, ult: str = ""):
    """O que vai embaixo do número da célula, com a OS já clicável. Curto, e o texto inteiro fica no passar do mouse: do
    tracker, e do inversor quando a linha não cabe (`NOTA_MAX`), só a perda; do sol, nada quando a leitura vai até o dia
    que a frase já diz, e sem a conta dos dias com leitura."""
    from markupsafe import Markup, escape
    sub = re.sub(r"^em \d+ dias com leitura, ", "", c["sub"]) if c["chave"] == "sol" else c["sub"]
    t = "; ".join(p for p in (sub, c["perda"]) if p and p != f"até {ult}")
    if c["perda"] and (c["chave"] == "trackers" or len(t) > NOTA_MAX):
        t = c["perda"]
    return Markup("").join(Markup('OS <button type="button" class="pu-diag-oslink" data-pu-os="{0}" title="Abrir o card da OS {0}">{0}</button>')
                           .format(p) if i % 2 else escape(p) for i, p in enumerate(re.split(r"OS (\d{4,6})", t)))


# ── o sol e a geração do mês ─────────────────────────────────────────────────────────────────────────────────────────
def _razao(dias: list[dict], real: str, alvo: str) -> float | None:
    soma = sum(d[alvo] for d in dias)
    return 100 * sum(d[real] for d in dias) / soma if soma else None


def sol(serie: list[dict] | None) -> dict:
    """{"ult": o último dia com geração, "pct": a irradiação medida sobre a prevista dos mesmos dias, "ate": o último dia
    com ela, "n": dias com leitura, "furos": dias gerando sem leitura antes de `ate`, "cauda": dias gerando depois de
    `ate`, "antes" e "depois": a geração sobre a meta até `ate` e depois dele}. Zero de irradiação num dia que gerou é a
    estação parada, não falta de sol."""
    ger = [d for d in serie or [] if (_float(d.get("geracao_kwh")) or 0) > 0]
    com_meta = [d for d in ger if (_float(d.get("meta_kwh")) or 0) > 0]
    poa = [d for d in ger if (_float(d.get("ipoa")) or 0) > 0 and (_float(d.get("ipoa_meta")) or 0) > 0]
    ate = max((d["dia"] for d in poa), default=None)
    depois = [d for d in ger if ate and d["dia"] > ate]
    return {"ult": max((d["dia"] for d in ger), default=None), "pct": _razao(poa, "ipoa", "ipoa_meta"), "ate": ate,
            "n": len(poa), "furos": sum(1 for d in ger if ate and d["dia"] < ate) - (len(poa) - 1 if poa else 0),
            "cauda": len(depois), "desde": min((d["dia"] for d in depois), default=None),
            "antes": _razao([d for d in com_meta if ate and d["dia"] <= ate], "geracao_kwh", "meta_kwh"),
            "depois": _razao([d for d in com_meta if ate and d["dia"] > ate], "geracao_kwh", "meta_kwh"),
            "meta_kwh": sum(d["meta_kwh"] for d in com_meta)}


def _quanto_sol(s: dict, hoje: date) -> str:
    """ "até 10/12 veio 47% da irradiação prevista": com a data só quando a leitura parou antes da geração."""
    q = f"veio {_pct(s['pct'])} da irradiação prevista"
    if s["furos"]:
        return f"nos {s['n']} dias com leitura {q}"
    return f"até {_dm(s['ate'], hoje)} {q}" if s["cauda"] >= CAUDA_MIN else q


def _maior_perda(st: dict | None, meta_kwh: float) -> str:
    mes = (st or {}).get("mes") or {}
    perdas = [((_float(mes.get(k)) or 0.0), rot) for k, rot in (("perda_trackers", "dos trackers parados"),
                                                              ("perda_strings", "das strings fora"))]
    kwh, rot = max(perdas)
    if not meta_kwh or 100 * kwh / meta_kwh < PERDA_MIN:
        return ""
    return f" A maior perda medida é a {rot}, com {num(kwh / 1000)} MWh no mês."


def _faltou(s: dict) -> bool:
    return s["pct"] is not None and round(s["pct"]) < SOL_OK


def _numero(t) -> float | None:
    """ "77,4%" ou "previsto 77,4%" -> 77.4 """
    return _float(re.sub(r"[^\d,.-]", "", str(t or "")).replace(".", "").replace(",", ".") or None)


def _abaixo_do_previsto(pr: dict) -> float | None:
    """Quantos pontos o PR está abaixo do previsto; None sem um dos dois."""
    v = [_numero(pr.get(k)) for k in ("txt", "sub")]
    return v[1] - v[0] if None not in v else None


def _segura(meta: dict, disp: dict) -> bool:
    """A disponibilidade só leva a culpa quando explica pelo menos metade do que falta na meta (25/12/2026: uma usina com
    94% da meta e 99,0% de disponibilidade lia "o que segura a meta é a disponibilidade")."""
    m, d = _numero(meta.get("txt")), _numero(disp.get("txt"))
    return disp.get("cls") in _BAIXO and None not in (m, d) and 100 - d >= (100 - m) / 2


def _maiuscula(t: str) -> str:
    return t[:1].upper() + t[1:]


def _leitura(med: dict) -> tuple:
    """(meta, pr, disp, tem_meta, tem_pr, meta_baixa, pr_baixo, menos): o que a frase inteira e a curta perguntam."""
    meta, pr, disp = med.get("meta") or {}, med.get("pr") or {}, med.get("disp") or {}
    tem_meta, tem_pr = (str(m.get("txt") or "—") != "—" for m in (meta, pr))
    dif = _abaixo_do_previsto(pr) if tem_pr else None
    return (meta, pr, disp, tem_meta, tem_pr, meta.get("cls") in _BAIXO, pr.get("cls") in _BAIXO and (dif is None or dif >= IGUAL),
            "um pouco menos" if dif is not None and dif < PERTO else "menos")


def _resumo(med: dict, s: dict, conferencia: str, hoje: date) -> str:
    """A frase da tela, numa linha (25/12/2026, o visual que o Levi escolheu, a "usina ao lado"): a meta, o PR e a causa.
    O quanto de sol veio e a maior perda são das células logo embaixo dela; a frase inteira (`_frase`) vai para a IA."""
    meta, pr, disp, tem_meta, tem_pr, meta_baixa, pr_baixo, menos = _leitura(med)
    if not s["ult"] or not (tem_meta or tem_pr):
        return ""
    cab = (f"Meta do mês em **{meta['txt']}**" if tem_meta else "Meta do mês sem dado") + " e " + \
        (f"PR em **{pr['txt']}**" if tem_pr else "PR sem dado") + f", até {_dm(s['ult'], hoje)}"
    if conferencia:
        return f"{cab}. O número está em conferência pela Performance: {conferencia}."
    rendeu = f"**a usina rendeu {menos}** que o previsto"
    if s["pct"] is None and meta_baixa:
        causa = (f"{rendeu}, e " if pr_baixo else "") + "o mês está sem leitura de irradiação, então não dá para dizer se faltou sol"
    elif meta_baixa and _faltou(s):
        causa = f"**faltou sol** e {rendeu}" if pr_baixo else ("o PR está bom, e a meta está baixa porque " if tem_pr else "") + "**faltou sol**"
    elif meta_baixa and pr_baixo:
        causa = f"não foi falta de sol, {rendeu}"
    elif meta_baixa:
        causa = ("o PR está bom e " if tem_pr else "") + "não foi falta de sol"
        if _segura(meta, disp):
            causa += f"; o que segura a meta é a **disponibilidade em {disp['txt']}**" + (f" ({disp['sub']})" if disp.get("sub") else "")
    elif pr_baixo:
        causa = ("a meta está em dia, mas " if tem_meta else "") + rendeu
    else:
        causa = "os dois dentro do esperado" if tem_meta and tem_pr else ""
    out = f"{cab}: {causa}." if causa else f"{cab}."
    # o trecho sem leitura de irradiação só entra quando a geração caiu com a meta baixa: é o que pede atenção
    a, d = s["antes"], s["depois"]
    if meta_baixa and s["cauda"] >= CAUDA_MIN and None not in (a, d) and a - d >= MUDOU:
        out += f" Desde {_dm(s['desde'], hoje)}, sem leitura de irradiação, a geração caiu de {_pct(a)} para {_pct(d)} da meta."
    return out


def _frase(med: dict, s: dict, st: dict | None, conferencia: str, hoje: date) -> str:
    meta, pr, disp, tem_meta, tem_pr, meta_baixa, pr_baixo, menos = _leitura(med)
    if not s["ult"] or not (tem_meta or tem_pr):
        return ""
    partes = [f"**meta do mês em {meta['txt']}**" if tem_meta else "meta do mês sem dado",
              f"**PR em {pr['txt']}**" if tem_pr else "PR sem dado"]
    out = f"A usina está com {' e '.join(partes)}, até {_dm(s['ult'], hoje)}. "
    if conferencia:
        return out + f"O número está em conferência pela Performance: {conferencia}."
    faltou = _faltou(s)
    previsto = str(pr.get("sub") or "").replace("previsto ", "")
    era = f"o PR previsto era {previsto}" if previsto else ""
    if s["pct"] is None:
        if meta_baixa:
            out += (f"O PR está baixo: a usina rendeu {menos} que o previsto. " if pr_baixo else "") + \
                "O mês está sem leitura de irradiação, então não dá para dizer se faltou sol."
        elif pr_baixo:
            out += f"A meta está em dia, mas a usina rendeu {menos} que o previsto" + (f": {era}." if era else ".")
        else:
            out += "Os dois estão dentro do esperado." if tem_meta and tem_pr else ""
        return out.strip()
    if meta_baixa and pr_baixo and faltou:
        out += (f"Os dois estão baixos: **faltou sol** e **a usina rendeu {menos}** que o previsto. "
                f"{_maiuscula(_quanto_sol(s, hoje))}" + (f", e {era}." if era else ".") + _maior_perda(st, s["meta_kwh"]))
    elif meta_baixa and pr_baixo:
        out += (f"Os dois estão baixos porque **a usina rendeu {menos}** que o previsto: {_quanto_sol(s, hoje)}"
                + (f", e {era}." if era else ".") + _maior_perda(st, s["meta_kwh"]))
    elif meta_baixa and faltou:
        out += (("O PR está bom e a meta está baixa" if tem_pr else "A meta está baixa")
                + f" porque **faltou sol**: {_quanto_sol(s, hoje)}.")
    elif meta_baixa:
        out += f"O PR está bom e não foi falta de sol: {_quanto_sol(s, hoje)}." if tem_pr else \
            f"Não foi falta de sol: {_quanto_sol(s, hoje)}."
        if _segura(meta, disp):
            out += f" O que segura a meta é a **disponibilidade em {disp['txt']}**" + \
                   (f" ({disp['sub']})." if disp.get("sub") else ".")
        else:
            out += _maior_perda(st, s["meta_kwh"])
    elif pr_baixo:
        out += (("A meta está em dia, mas " if tem_meta else "") + f"**a usina rendeu {menos}** que o previsto: "
                + _quanto_sol(s, hoje) + (f", e {era}." if era else ".") + _maior_perda(st, s["meta_kwh"]))
        out = out.replace(". **a usina", ". **A usina")
    elif tem_meta and tem_pr:
        out += "Os dois estão dentro do esperado."
    if s["cauda"] >= CAUDA_MIN:
        out += f" Desde {_dm(s['desde'], hoje)} a irradiação está sem leitura"
        if s["antes"] is not None and s["depois"] is not None:
            a, d = s["antes"], s["depois"]
            out += (f", e a geração {'caiu' if d < a else 'subiu'} de {_pct(a)} para {_pct(d)} da meta" if abs(a - d) >= MUDOU
                    else f", e a geração seguiu em {_pct(d)} da meta")
        out += "."
    return out.strip()


# ── as células ───────────────────────────────────────────────────────────────────────────────────────────────────────
def _cel(chave: str, rot: str, valor: str, sub: str = "", perda: str = "", abre: str = "") -> dict:
    return {"chave": chave, "rot": rot, "valor": valor, "sub": sub, "perda": perda, "abre": abre or chave}


def _c_sol(s: dict, meta_baixa: bool, conferencia: str, hoje: date) -> dict:
    if conferencia:
        return _cel("sol", "Sol", "Em conferência", "com a Performance", abre="perf")
    if s["pct"] is None:
        return _cel("sol", "Sol", SEM_LEITURA, "irradiação do mês sem dado", abre="perf")
    sub = f"até {_dm(s['ate'], hoje)}, depois sem leitura" if s["cauda"] >= CAUDA_MIN else f"até {_dm(s['ate'], hoje)}"
    if s["furos"]:
        sub = f"em {s['n']} dias com leitura, " + sub
    return _cel("sol", "Falta de sol" if meta_baixa and _faltou(s) else "Sol", f"{_pct(s['pct'])} do previsto", sub, abre="perf")


def _c_trackers(x: dict, st: dict | None) -> dict | None:
    tem = "tracker" in str(x.get("tipologia") or "").lower()
    if st is None:
        return _cel("trackers", "Trackers parados", SEM_LEITURA, abre="strings") if tem else None
    mes, trk = st.get("mes") or {}, st.get("trackers") or []
    if not tem and not trk and not mes.get("trackers"):
        return None                      # a usina de estrutura fixa não tem o que parar
    por = mes.get("por_tracker") or {}
    nomes = [t["tracker"] for t in sorted(trk, key=lambda t: (-(por.get(t["tracker"]) or 0), t["tracker"]))]
    return _cel("trackers", "Trackers parados", f"{len(nomes)} agora" if nomes else "Nenhum", _e_mais(nomes),
                _mwh(mes.get("perda_trackers")), "strings")


def _c_strings(st: dict | None) -> dict:
    if st is None:
        return _cel("strings", "Strings fora", SEM_LEITURA)
    inv = st.get("inversores") or []
    n = sum(i.get("n") or 0 for i in inv)
    return _cel("strings", "Strings fora", f"{n} agora" if n else "Nenhuma", _e_mais([i["inversor"] for i in inv]),
                _mwh((st.get("mes") or {}).get("perda_strings")))


def _c_cos(x: dict) -> dict:
    if x.get("estado") == "sem_leitura":
        return _cel("cos", "Ocorrências", SEM_LEITURA, "o COS não respondeu")
    ocs = x.get("os_cos") or []
    par = [o for o in ocs if o.get("grupo") != "sem_com"]
    sem = len(ocs) - len(par)
    if not par:
        return _cel("cos", "Ocorrências", "Nada parado", f"{sem} sem comunicação" if sem else "nenhuma aberta no COS")
    o = par[0]                           # a lista vem da mais grave para a menos
    sub = " ".join(p for p in (str(o.get("motivo") or o.get("rotulo") or "Ocorrência"), str(o.get("ha") or "")) if p)
    if str(o.get("os") or "").isdigit():
        sub += f", OS {o['os']}"
    if len(par) > 1:
        sub += f", e mais {len(par) - 1}"
    return _cel("cos", "Ocorrências", f"{len(par)} {'parada' if len(par) == 1 else 'paradas'} agora", sub)


def _c_os(u: dict, x: dict) -> dict:
    if x.get("os_abertas") is None:
        return _cel("os", "Tarefas atrasadas", SEM_LEITURA)
    m = u.get("manutencao") or {}
    n, em, maior = _int(m.get("atrasadas")) or 0, _int(m.get("atrasadas_os")) or 0, _int(m.get("maior_atraso"))
    if not n:
        return _cel("os", "Tarefas atrasadas", "Nenhuma", "há mais de 10 dias")
    return _cel("os", "Tarefas atrasadas", f"{n} em {em} OS" if em and em != n else str(n),
                ("há" if n == 1 else "a mais antiga há") + f" {maior} dias" if maior else "")


def calcular(u: dict | None, x: dict | None, medidores: list[dict] | None, st: dict | None, serie: list[dict] | None,
             hoje: date) -> dict:
    """{"frase": com `**` no que pesa ("" = sem a performance do mês), "resumo": a mesma numa linha, para a tela,
    "celulas": [{chave, rot, valor, sub, perda, abre}]}, `abre` = o cartão do prontuário que a célula abre."""
    from . import qualidade_dado as QD
    u, x = u or {}, x or {}
    s = sol(serie)
    kwp = x["mwp"] * 1000 if isinstance(x.get("mwp"), (int, float)) else None
    falhas = QD.pistas(u.get("meta"), kwp)
    conferencia = re.sub(r"\s*\(.*?\)", "", falhas[0]["titulo"]) if falhas else ""
    med = {m.get("chave"): m for m in medidores or []}
    celulas = [_c_sol(s, (med.get("meta") or {}).get("cls") in _BAIXO, conferencia, hoje), _c_trackers(x, st), _c_strings(st), _c_cos(x), _c_os(u, x)]
    return {"frase": _frase(med, s, st, conferencia, hoje), "resumo": _resumo(med, s, conferencia, hoje),
            "celulas": [c for c in celulas if c], "ult": _dm(s["ult"], hoje) if s["ult"] else ""}


# ── o dossiê ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def linhas_do_dossie(r: dict | None) -> list[str]:
    """A frase pronta (com a `MARCA`, por onde o diagnóstico a acha) e os ofensores, para a IA saber o que a tela já diz."""
    if not r:
        return []
    out = [MARCA + plana(r["frase"])] if r.get("frase") else []
    if r.get("celulas"):
        out.append("- Principais ofensores (parado, fora e atrasado: agora; o sol e a perda: no mês):")
        out += [f"  - {c['rot']}: " + "; ".join(p for p in (c["valor"], c["sub"], c["perda"]) if p) for c in r["celulas"]]
    return out


def da_marca(dossie: str) -> str:
    """A frase pronta de um dossiê já escrito; "" quando ele não traz."""
    m = re.search("^" + re.escape(MARCA) + r"(.+)$", dossie or "", re.M)
    return m.group(1).strip() if m else ""
