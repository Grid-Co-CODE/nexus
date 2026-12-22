"""A disponibilidade que o cliente vê, saída das ocorrências do COS (22/12/2026, Levi: "traz um gráfico de
disponibilidade. Uma coluna de disponibilidade. Em ocorrências, aí traz o gráfico da disponibilidade, baseado nas
ocorrências"). Uma conta só para as duas telas: a coluna do Comando e o gráfico por dia das Ocorrências.

É a conta do relatório de performance (`comando/relatorio_kpi` e `relatorio_conta`), dia a dia: 1 − Σ (horas de sol paradas
× a fatia da potência que parou) ÷ as horas de sol do dia, das 6h às 18h (na Thopen, das 7h30 às 17h30). Conta só a
ocorrência com a geração parada; comunicação, string, ventilador, tracker e a falha da distribuidora ficam de fora. O mês é
a média dos dias fechados, até ontem. Dois furos do número do relatório não existem aqui:

- a ocorrência AINDA ABERTA conta até ontem (lá só a normalizada conta: um inversor parado desde novembro dava 100%);
- a usina sem código no cadastro liga pela raiz dela no Fracttal (`versao_cliente.usina_do_cos`; lá a Gravatá II dava 100%
  em 12/2026 com a usina parada de 08 a 15/12: aqui 63,13%, o mesmo do Gerencial).

Medido em 22/12/2026 contra o livro dos KPIs: em novembro, 127 de 134 usinas iguais (0,1 ponto).

**Sem dado não se inventa:** a usina sem nenhuma ocorrência no COS e fora do Gerencial não é 100%, é "sem leitura"; o
equipamento sem potência na `Equipamentos` fica fora da conta e é contado em `sem_peso`.

**O mês com relatório emitido** (até 10/2026) mostra no Comando o número do relatório, que é o que o cliente recebeu.
"""
import calendar
import logging
import re
from collections import defaultdict
from datetime import date, datetime, timedelta

from ..comando import relatorio_conta as C
from ..comando import relatorio_kpi as RK
from ..cos import normalizacoes as NO
from ..cos import normalizacoes_banco as NB
from ..dados import equipamento as EQ

_log = logging.getLogger("nexus.campo")
EMITIDO = "relatorio emitido"
INTEIRA = ("ufv", "usina")
_INVERSOR = re.compile(r"inversor (\d+)(?:\.(\d+))?")
_DESDE_SEMPRE = date(2000, 1, 1)          # a aberta desde julho pesa em todo mês; o corte é o do mês pedido


def janela(cliente: str) -> tuple:
    """As horas de sol da conta: as do contrato da Thopen, ou das 6h às 18h."""
    return C.JANELA_THOPEN if RK.norm(cliente).startswith("thopen") else C.SOL


def janela_txt(j: tuple) -> str:
    def h(x):
        return f"{int(x)}h{round((x % 1) * 60):02d}" if x % 1 else f"{int(x)}h"
    return f"das {h(j[0])} às {h(j[1])}"


def tom(p) -> str:
    """A cor da Disponibilidade no Gerencial: 99% ou mais verde, abaixo de 80% vermelho, entre os dois âmbar."""
    from .responsaveis import DISP_CRITICO, DISP_OK
    return "neutro" if p is None else "ok" if p >= DISP_OK else "alerta" if p >= DISP_CRITICO else "critico"


# ── as paradas ──────────────────────────────────────────────────────────────────────────────────────────────────────
def paradas(dados: dict, idx, usina_de, usinas: set) -> tuple[list[dict], set, set]:
    """(as paradas das `usinas`, {as que o COS acompanha}, {as da operação assistida}) da leitura do Andamento (`cos.normalizacoes.ler().dados`: as
    normalizadas e as abertas). A linha é a do banco (`normalizacoes_banco.linha` e `repartir`, o grupo das Pharmas
    incluído) e o filtro é o do relatório (`relatorio_kpi.paradas_do_cos`). Acompanhada = com alguma ocorrência do O&M,
    de qualquer tipo; a que só tem ocorrência fora dele está em operação assistida."""
    cab, linhas, memo = NB.CAB, [], {}

    def uid_de(cod):
        if cod not in memo:
            memo[cod] = usina_de(cod)
        return memo[cod]
    for n in [*(dados.get("itens") or ()), *(dados.get("abertas") or ())]:
        cod = n.get("usina_codigo")
        if EQ.canon(cod) not in NB.CONJUNTOS and uid_de(cod) not in usinas:
            continue
        aberta = NO.eh_aberta(n)
        if aberta and n.get("geracao_parou") is None and str(n.get("tipo_falha") or "").upper() in NO.PARAM_PELO_TIPO:
            n = dict(n, geracao_parou=True)
        l = NB.linha(n, idx)
        if aberta:
            l[cab.index("normalizada")] = 0
        linhas.append(l)
    out = []
    for l in NB.repartir(linhas, cab, idx):
        r = dict(zip(cab, l))
        r["usina_id"] = r["usina_id"] or uid_de(r["usina_codigo"]) or ""
        if r["usina_id"] in usinas:
            out.append(r)
    vistas = {r["usina_id"] for r in out if not r["fora_do_escopo_oem"]}
    return RK.paradas_do_cos(out, _DESDE_SEMPRE)[0], vistas, {r["usina_id"] for r in out} - vistas


# ── a conta ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def do_mes(paradas_: list[dict], usinas: set, pot: dict, ufv: dict, mes: date, agora: datetime, j: tuple = C.SOL) -> dict:
    """{"dias": ["2026-12-01", …], "usinas": {uid: {"dias": [%], "mes": % ou None, "kwp"}}, "sem_peso": paradas fora da
    conta por falta da potência do equipamento}. `agora` sem fuso, em Brasília."""
    ini = datetime(mes.year, mes.month, 1)
    fim = min(ini + timedelta(days=calendar.monthrange(mes.year, mes.month)[1]), datetime(agora.year, agora.month, agora.day))
    n = max(0, (fim - ini).days)
    dias = [(ini + timedelta(days=i)).date() for i in range(n)]
    horas, sem_peso = defaultdict(float), 0
    for p in paradas_:
        uid, eq, ate = p["usina_id"], p["equipamento"], p["fim"] or agora
        if uid not in usinas or p["rede"] or ate <= ini or p["inicio"] >= fim:
            continue
        peso = 1.0
        if eq not in INTEIRA:
            do_eq, da_usina = pot.get((uid, eq)), ufv.get(uid)
            if not do_eq or not da_usina:
                sem_peso += 1
                continue
            peso = min(1.0, do_eq / da_usina)
        for d, h in C.horas_sol_por_dia(p["inicio"], ate, ini, fim, j).items():
            horas[uid, d] += h * peso
    base = j[1] - j[0]
    out = {}
    for uid in usinas:
        cru = [max(0.0, 100 * (1 - horas.get((uid, d), 0.0) / base)) for d in dias]
        out[uid] = {"dias": [round(x, 2) for x in cru], "mes": round(sum(cru) / n, 2) if n else None, "kwp": ufv.get(uid)}
    return {"dias": [d.isoformat() for d in dias], "usinas": out, "sem_peso": sem_peso}


def media(d: dict, usinas: set | None = None) -> tuple[list, float | None]:
    """(a média de cada dia, a do mês) das usinas pedidas, pesada pela potência, como o Gerencial."""
    us = [u for uid, u in d["usinas"].items() if usinas is None or uid in usinas]
    if not us or not d["dias"]:
        return [], None
    pesos = [u["kwp"] or 1.0 for u in us]
    tot = sum(pesos)
    dias = [sum(p * u["dias"][i] for p, u in zip(pesos, us)) / tot for i in range(len(d["dias"]))]
    return [round(x, 2) for x in dias], round(sum(p * u["mes"] for p, u in zip(pesos, us)) / tot, 2)


def para_o_grafico(d: dict, nomes: dict, mes: date) -> dict:
    """O que o static/cliente-ocorrencias.js desenha: os dias fechados, quantos dias o mês tem e cada usina com o mês e
    os dias dela, da pior para a melhor (a média de quem está no filtro é feita na página)."""
    return {"dias": d["dias"], "n": calendar.monthrange(mes.year, mes.month)[1],
            "usinas": sorted(({"id": uid, "n": nomes.get(uid) or "", "k": u["kwp"], "d": u["dias"], "m": u["mes"]}
                              for uid, u in d["usinas"].items()), key=lambda u: (u["m"] if u["m"] is not None else 101, RK.norm(u["n"])))}


# ── as fontes ───────────────────────────────────────────────────────────────────────────────────────────────────────
def _potencias(b, usinas: set) -> tuple[dict, dict]:
    """A potência de cada equipamento e da usina (kWp), da `Equipamentos`; sem a linha UFV, a do Registro mestre."""
    from . import responsaveis as R
    from . import visao
    nomes, memo = R.Nomes(b), {}

    def uid_de(nome):
        if nome not in memo:
            memo[nome] = nomes.usina(nome)[0]
        return memo[nome]
    linhas = visao._livro("bd_performance", "Equipamentos")
    pot = RK.potencias(linhas, uid_de)[0]
    # a cabine que a planilha não traz é a soma dos inversores dela, e o "Inversor 2" de quem não numera por cabine é o 1.2
    # do COS (medido em 22/12/2026: com isto, 23 paradas desde outubro ficam sem potência; eram 87)
    soma = defaultdict(float)
    for (uid, eq), kwp in list(pot.items()):
        m = _INVERSOR.fullmatch(eq)
        if m and m[2]:
            soma[uid, f"ug {int(m[1]):02d}"] += kwp
        elif m:
            pot.setdefault((uid, f"inversor 1.{m[1]}"), kwp)
    for chave, kwp in soma.items():
        pot.setdefault(chave, kwp)
    # a usina do cadastro que é duas ou mais na planilha (Ipixuna 1 e 2, Santarém 1 e 2) tem a soma delas; a conta do
    # relatório fica com a primeira, e o inversor pesava o dobro (medido em 22/12/2026: 81,7% contra 86,4% do Gerencial)
    por_nome = {}
    for r in linhas or []:
        kwp = RK.num(r.get("Potência (kWp)"))
        if kwp and RK.norm(r.get("Equipamento")) in INTEIRA:
            por_nome.setdefault(str(r.get("Usina")).strip(), kwp)
    ufv = defaultdict(float)
    for nome, kwp in por_nome.items():
        ufv[uid_de(nome)] += kwp
    for uid in usinas:
        u = b.por_id.get(uid) or {}
        mwp = RK.num(u.get("potencia_real")) or RK.num(u.get("potencia_contratual"))
        if not ufv.get(uid) and mwp:
            ufv[uid] = mwp * 1000
    return pot, dict(ufv)


def _do_gerencial(b, mes: date) -> set:
    """As usinas que o Gerencial acompanha no mês: a que nunca parou não tem ocorrência, e é 100% de verdade."""
    from . import responsaveis as R
    try:
        return set(R.disponibilidade(R.Nomes(b), f"{mes:%Y-%m}")[0])
    except Exception as e:      # noqa: BLE001 — sem o Gerencial, vale só a ocorrência
        _log.warning("disponibilidade do cliente: sem o Gerencial (%s)", type(e).__name__)
        return set()


def das_ocorrencias(dados: dict, b, usina_de, usinas: set, mes: date, agora: datetime, cliente: str) -> dict:
    """O `do_mes` das usinas do cliente que o COS acompanha, com a janela dele. A da operação assistida fica sem número e
    vai em "assistidas": o relatório também não dá um, e o Gerencial a acompanha, o que fazia a Nova Iguaçu sair com 100%
    num mês com 10 dias desligada (medido em 22/12/2026; eram sete)."""
    ps, vistas, assistidas = paradas(dados, EQ.IndiceUsinas(b.usinas), usina_de, usinas)
    pot, ufv = _potencias(b, usinas)
    j = janela(cliente)
    d = do_mes(ps, vistas | (_do_gerencial(b, mes) & usinas - assistidas), pot, ufv, mes, agora.replace(tzinfo=None), j)
    return dict(d, janela=j, assistidas=assistidas)


def emitidas(config, usinas: set, mes: date) -> dict:
    """{uid: o número do relatório emitido ao cliente} do mês, se houve relatório."""
    return {u: k["disp"] for u, k in _kpi(config, usinas, mes).items() if k.get("fonte") == EMITIDO}


def _kpi(config, usinas: set, mes: date) -> dict:
    from ..comando import kpi_mes as K
    livro, chave = K.ler(config), f"{mes:%Y-%m}"
    achados = {u: (livro.get(u) or {}).get(chave) or {} for u in usinas}
    return {u: k for u, k in achados.items() if k.get("disp") is not None}


def para_o_comando(config, b, usinas: set, mes: date, agora: datetime, cliente: str) -> tuple[dict | None, str]:
    """({usina_id: % do mês}, o erro) da coluna do Comando: o relatório emitido, quando houve; senão, as ocorrências; antes
    de o COS registrar (10/2026), o livro dos KPIs. None = sem leitura, e o erro só quando a fonte falhou."""
    from ..cos import andamento as AND
    from . import chamados_do_cliente as CDC
    from . import versao_cliente as VCL
    if (mes.year, mes.month) < NO.PRIMEIRO_MES:
        return {u: k["disp"] for u, k in _kpi(config, usinas, mes).items()}, ""
    oficiais = emitidas(config, usinas, mes)
    if not AND.fonte(config).ligada:
        return oficiais or None, ""
    leitura = NO.ler(config, agora)
    if not leitura.dados:
        return oficiais or None, leitura.erro or "as ocorrências não carregaram"
    d = das_ocorrencias(leitura.dados, b, VCL.usina_do_cos(b, CDC._catalogo())[0], usinas, mes, agora, cliente)
    return {**{u: x["mes"] for u, x in d["usinas"].items() if x["mes"] is not None}, **oficiais}, ""
