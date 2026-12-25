"""O PR e a disponibilidade de cada usina e mês pela conta do relatório de performance, com o SLA de religamento
(28/11/2026). Lê as fontes do banco, liga cada coisa à usina do cadastro e chama a conta pura (`relatorio_conta`).

**As fontes** (todas no banco; a regra da casa: nada de planilha nem OneDrive):
- `bd_performance`: as abas de geração (uma por usina: a data, os inversores, o multimedidor, a IPOA medida, o GHI e a
  temperatura do módulo), a `Equipamentos` (a potência da UFV e de cada equipamento), a `Info Mensal` (a IPOA prevista)
  e a `Info Geral` (o coeficiente de temperatura). A Thopen não está aqui (a geração dela é o `bd_thopen`, com método
  próprio): o PR dela fica o da Visão gerencial, e o expurgo pelo SLA entra pela geração média (`kpi_mes.sla_pela_media`).
- as paradas: até 30/09/2026 a planilha de Tickets (`tickets_performance · Desligamentos`, a mesma que o gerador lê; no
  banco ela começa em 14/03/2025 e as paradas, sem a comunicação, vão até 03/09/2026: de 04 a 30/09 não há parada em
  lugar nenhum, medido em 02/12/2026, e o COS de antes de outubro tem só 25), e desde 01/10/2026 o COS
  (`nexus_cos_normalizacoes · fato_normalizacao`: a geração parou, uma parada por equipamento, como a Performance monta
  os desligamentos do mês "base COS"). A limitação imposta pela distribuidora vem da `Inv. com lim. de potência`.
- os prazos e as decisões: `nexus_paradas_decisoes` (`dim_prazo_religamento`, o prazo de cada contrato, e
  `fato_validacao_parada`, o "é ou não culpa da Grid" de cada parada, da tela Em análise).

**A classe da parada** (28/11/2026): a falha de comunicação não é parada. A falta de energia da concessionária sai sempre
(é a rede). A "Queda de energia" da planilha é a usina desligada (a proteção atuou): é ela que se RELIGA, e por isso o
prazo do contrato vale para ela, como para o equipamento e a manutenção. O relatório da Performance tirava toda "Queda de
energia" da disponibilidade da UFV; com o SLA (Levi: "é pelo SLA de religamento"), a que passou do prazo vai para
análise. A coluna "Responsabilidade da Grid Co.?" da planilha (Não, Sim, Parcial) vale como decisão já tomada.
"""
from __future__ import annotations

import hashlib
import logging
import re
import unicodedata
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from . import relatorio_conta as C

log = logging.getLogger(__name__)

FONTE_KPI = "relatorio de performance"
LIGADA_POR = "relatorio de performance"
# desde 2025 (Levi, 02/12/2026: "ele não tá lendo os PRs passados? quando é dentro do SLA não deve entrar no baixo PR"):
# as abas de geração e a planilha de Tickets vêm de 2025; antes, 2025 ficava com o histórico das BDs, sem expurgo
INICIO = date(2025, 1, 1)
TICKETS_ATE = date(2026, 9, 30)
COS_DESDE = date(2026, 10, 1)
OS_IGNORADAS = {"16493"}                  # a OS errada que a Performance tira de toda conta
MULTIMEDIDOR = ("gravata ii", "iramaia ii", "rio do peixe i e ii")
FORA_DO_COS = {"FALHA_COMUNICACAO", "INVERSOR_FALHA_STRING", "ANORMALIDADE_VENTILADOR", "TRACKER_PARADO"}
REDE_COS = {"FALHA_CONCESSIONARIA"}
ABAS_QUE_NAO_SAO_GERACAO = ("info geral", "info mensal", "equipamentos", "pvsyst", "bd_trackers", "base ufv")
LIVRO_DEC, ABA_PRAZO, ABA_VALID = "nexus_paradas_decisoes", "dim_prazo_religamento", "fato_validacao_parada"
_BRT = timezone(timedelta(hours=-3))


def norm(x) -> str:
    return " ".join(unicodedata.normalize("NFKD", str(x or "")).encode("ascii", "ignore").decode().lower().split())


def num(v):
    if v is None or v == "" or isinstance(v, bool):
        return None
    try:
        x = float(str(v).replace(",", "."))
    except ValueError:
        return None
    return None if x != x else x


def quando(v) -> datetime | None:
    """A hora local de Brasília, sem fuso (as fontes vêm com "-03:00", em "$dt" ou como texto)."""
    if isinstance(v, dict):
        v = v.get("$dt")
    t = str(v or "").strip()
    if not t:
        return None
    try:
        d = datetime.fromisoformat(t.replace("Z", "+00:00").replace(" ", "T")[:32])
    except ValueError:
        try:
            d = datetime.strptime(t[:10], "%Y-%m-%d")
        except ValueError:
            return None
    if d.tzinfo:
        d = d.astimezone(_BRT).replace(tzinfo=None)
    return d


def _col(cols, teste):
    return next((c for c in cols if teste(norm(c))), None)


# ── o equipamento e a potência ─────────────────────────────────────────────────────────────────────────────────────
def equipamento_dos_tickets(nome) -> str:
    """O nome da planilha ("UFV", "Inversor 9.2", "UG 05") normalizado, a chave da `Equipamentos`."""
    return norm(nome)


def equipamento_do_cos(codigo) -> str:
    """O código do COS ("SMP100-CABN6", "APOL-RDP100-SKID2", "MCB100-INVR2.4") no nome da planilha, pela regra da
    Performance (o handoff dos desligamentos, item 4.3): cabine, SKID, QGBT, relé e transformador = "ug nn"; inversor =
    "inversor x.y"; só a usina = "ufv"."""
    c = str(codigo or "").upper().strip()
    if not c:
        return "ufv"
    m = re.search(r"(?:INVR|DINV)\s*0*(\d+(?:\.\d+)?)", c)
    if m:
        return f"inversor {m.group(1)}"
    m = re.search(r"(?:CABN|SKID|QGBT|RELE|DTRF)\s*0*(\d+)", c)
    if m:
        return f"ug {int(m.group(1)):02d}"
    return "ufv"


def potencias(equip: list[dict], uid_de) -> tuple[dict, dict]:
    """({(usina_id, equipamento): kWp}, {usina_id: kWp da UFV}) da `Equipamentos`."""
    pot, ufv = {}, {}
    for r in equip or []:
        p = num(r.get("Potência (kWp)"))
        uid = uid_de(r.get("Usina"))
        if p is None or not uid:
            continue
        eq = norm(r.get("Equipamento"))
        pot.setdefault((uid, eq), p)
        if eq == "ufv":
            ufv.setdefault(uid, p)
    return pot, ufv


# ── os prazos e as decisões ────────────────────────────────────────────────────────────────────────────────────────
CAB_PRAZO = ["prazo_id", "cliente", "usina_contem", "versao", "valido_de_id", "nivel", "corte_pct", "prazo_h", "fds_h",
             "janela_ini_h", "janela_fim_h", "so_dias_uteis", "tipo_prazo", "fonte_ref", "decisao"]
CAB_VALID = ["validacao_id", "parada_id", "usina_id", "usina_ligada_por", "data_id_parada", "decisao", "causa", "origem",
             "pessoa_hmac", "data_id_decisao", "decidido_em"]
# a causa é uma lista fechada (regra 8: nada de texto livre na API de leitura aberta)
CAUSAS = {"rede": "Rede ou concessionária", "furto": "Furto ou vandalismo", "cliente": "Pedido ou responsabilidade do cliente",
           "fabricante": "Garantia ou erro do fabricante", "forca_maior": "Força maior", "grid": "Responsabilidade da Grid",
           "prazo": "Fora do prazo do contrato", "outro": "Outro"}


def regras_do_banco(linhas: list[dict]) -> dict:
    """{chave: regra} da versão mais nova de cada (cliente, usina_contem). Chave = "cliente" ou "cliente|usina"."""
    por: dict = defaultdict(list)
    for r in linhas or []:
        k = (norm(r.get("cliente")), norm(r.get("usina_contem")))
        por[k].append(r)
    out = {}
    for (cli, usina), rs in por.items():
        v = max(int(num(r.get("versao")) or 0) for r in rs)
        rs = sorted([r for r in rs if int(num(r.get("versao")) or 0) == v], key=lambda r: int(num(r.get("nivel")) or 0))
        r0 = rs[0]
        ji, jf = num(r0.get("janela_ini_h")), num(r0.get("janela_fim_h"))
        out[f"{cli}|{usina}" if usina else cli] = {
            "niveis": [[(num(r.get("corte_pct")) or 0) / 100.0, num(r.get("prazo_h")) or C.PRAZO_PADRAO_H] for r in rs],
            "fds": num(r0.get("fds_h")), "janela": [ji if ji is not None else 6, jf if jf is not None else 18],
            "uteis": int(num(r0.get("so_dias_uteis")) or 0) == 1, "tipo": str(r0.get("tipo_prazo") or ""),
            "fonte": str(r0.get("fonte_ref") or ""), "decisao": str(r0.get("decisao") or ""), "versao": v}
    return out


def decisoes_do_banco(linhas: list[dict]) -> dict:
    """{parada_id: {decisao, motivo, origem, decidido_em}}: a decisão mais nova de cada parada vale."""
    out: dict = {}
    for r in sorted(linhas or [], key=lambda r: str(r.get("decidido_em") or "")):
        d = norm(r.get("decisao"))
        if d in C.DECISOES and r.get("parada_id"):
            out[str(r["parada_id"])] = {"decisao": d, "causa": str(r.get("causa") or ""), "origem": str(r.get("origem") or ""),
                                        "decidido_em": str(r.get("decidido_em") or "")}
    return out


# ── as paradas ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _pid(*partes) -> str:
    return hashlib.sha1("|".join(str(p) for p in partes).encode()).hexdigest()[:14]


def _juntar_repetidas(paradas: list[dict]) -> list[dict]:
    """Uma parada por `parada_id` (usina, equipamento, início e OS), na ordem da planilha. A linha digitada duas vezes
    somava as horas duas vezes (23/12/2026: 49 pares, de 03/2025 a 08/2026; em 24 o fim difere). As duas começam juntas:
    a de fim mais tarde contém a outra, e é ela que fica, com a decisão da outra se não tiver a dela. A sem fim cede para
    a que tem fim: é a linha esquecida aberta."""
    por_id: dict = {}
    for p in paradas:
        q = por_id.get(p["parada_id"])
        if q is None:
            por_id[p["parada_id"]] = p
            continue
        fica, sai = (p, q) if (p["fim"] or datetime.min) > (q["fim"] or datetime.min) else (q, p)
        por_id[p["parada_id"]] = dict(fica, planilha=fica["planilha"] or sai["planilha"])
    return list(por_id.values())


def paradas_dos_tickets(linhas: list[dict], uid_de, ate: date = TICKETS_ATE) -> tuple[list[dict], dict]:
    """As paradas da planilha de Tickets (sem a falha de comunicação), até `ate`, sem as linhas repetidas. → (paradas,
    contagens)."""
    if not linhas:
        return [], {}
    K = {norm(k): k for k in linhas[0]}
    ci, cf, ccl, cr, ceq, cos = (K.get("inicio da ocorrencia"), K.get("fim da ocorrencia"), K.get("classificacao"),
                                 K.get("responsabilidade da grid co.?"), K.get("equipamento"), K.get("os"))
    out, rel = [], defaultdict(int)
    for r in linhas:
        a = quando(r.get(ci))
        if not a or a.date() < INICIO or a.date() > ate:
            continue
        os_ = str(r.get(cos) or "").split(".")[0].strip()
        if os_ in OS_IGNORADAS:
            continue
        cls = norm(r.get(ccl))
        if "comunic" in cls:
            continue
        b = quando(r.get(cf))
        if b and b < a:
            rel["fim_antes_do_inicio"] += 1
            continue
        uid = uid_de(r.get("Usina"))
        if not uid:
            rel["usina_sem_ligacao"] += 1
            continue
        rede = ("falta" in cls and "energia" in cls) or "concession" in cls
        classe = "rede" if rede else ("queda" if "queda" in cls else ("manutencao" if "manuten" in cls else "equipamento"))
        eq = equipamento_dos_tickets(r.get(ceq)) or "ufv"
        resp = norm(r.get(cr))
        out.append({"parada_id": "tk-" + _pid(r.get("Usina"), eq, a.isoformat(), os_), "fonte": "tickets", "usina_id": uid,
                    "equipamento": eq, "inicio": a, "fim": b, "classe": classe, "rede": rede, "os": os_ or None,
                    "planilha": {"sim": "sim", "nao": "nao", "parcial": "parcial"}.get(resp)})
    unicas = _juntar_repetidas(out)
    if unicas:
        rel["paradas"] = len(unicas)
    if len(unicas) < len(out):
        rel["repetidas"] = len(out) - len(unicas)
    return unicas, dict(rel)


def paradas_do_cos(linhas: list[dict], desde: date = COS_DESDE) -> tuple[list[dict], dict]:
    """As paradas do COS desde `desde`: a ocorrência com a geração parada, uma por equipamento (a cabine 3, 5 e 6 são
    três paradas), sem a comunicação e o que a Performance deixa fora (string, ventilador, tracker)."""
    out, rel = [], defaultdict(int)
    for r in linhas or []:
        if str(r.get("geracao_parou") or "").strip() not in ("1", "1.0", "True", "true"):
            continue
        tipo = str(r.get("tipo_falha") or "").strip().upper()
        if tipo in FORA_DO_COS or str(r.get("fora_do_escopo_oem") or "").strip() in ("1", "1.0"):
            continue
        a = quando(r.get("inicio"))
        if not a or a.date() < desde:
            continue
        uid = int(num(r.get("usina_id")) or 0) or None
        if not uid:
            rel["usina_sem_ligacao"] += 1
            continue
        b = quando(r.get("normalizado_em")) if str(r.get("normalizada") or "").strip() in ("1", "1.0") else None
        if b and b < a:
            a = b - timedelta(minutes=30)          # a regra da Performance: o fim antes do início vira início = fim − 30 min
            rel["fim_antes_do_inicio"] += 1
        rede = tipo in REDE_COS
        classe = ("rede" if rede else "manutencao" if tipo == "MANUTENCAO_PROGRAMADA" else
                  "equipamento" if tipo in ("DESLIGAMENTO_INVERSOR", "INVERSOR_OFFLINE") else "queda")
        codigos = [c for c in re.split(r"[;,]", str(r.get("equipamentos_codigos") or "")) if c.strip()] or [""]
        vistos = set()
        for cod in codigos:
            eq = equipamento_do_cos(cod)
            if eq in vistos:
                continue
            vistos.add(eq)
            out.append({"parada_id": f"cos-{r.get('registro')}-{eq.replace(' ', '')}", "fonte": "cos", "usina_id": uid,
                        "equipamento": eq, "inicio": a, "fim": b, "classe": classe, "rede": rede,
                        "os": str(r.get("os") or "").split(".")[0] or None, "registro": str(r.get("registro") or ""),
                        "planilha": None})
            rel["paradas"] += 1
    return out, dict(rel)


def limitacoes_dos_tickets(linhas: list[dict], uid_de) -> dict:
    """{usina_id: [{inicio, fim, kw, lim}]} da limitação imposta pela distribuidora (a causa diz "restri"), a que o
    gerador conta como perda externa."""
    out: dict = defaultdict(list)
    if not linhas:
        return out
    cols = list(linhas[0].keys())
    ci = _col(cols, lambda c: "inicio da ocorrencia" in c)
    cf = _col(cols, lambda c: "fim da ocorrencia" in c)
    cp = _col(cols, lambda c: "potencia total" in c)
    cl = _col(cols, lambda c: c == "limitacao de potencia")
    cc = _col(cols, lambda c: "causa raiz" in c)
    for r in linhas:
        if "restri" not in norm(r.get(cc)):
            continue
        a, uid = quando(r.get(ci)), uid_de(r.get("Usina"))
        lv, pv = num(r.get(cl)), num(r.get(cp))
        if not a or not uid or lv is None or not pv:
            continue
        out[uid].append({"inicio": a, "fim": quando(r.get(cf)), "kw": pv, "lim": lv / 100.0 if lv > 1 else lv})
    return out


# ── a montagem ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _meses(ate: date) -> list[tuple[int, int]]:
    out, a, m = [], INICIO.year, INICIO.month
    while (a, m) <= (ate.year, ate.month):
        out.append((a, m))
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    return out


def geracao_da_aba(linhas: list[dict], aba: str) -> list[dict]:
    """As linhas do dia de uma aba de geração: a soma dos inversores (o multimedidor nas usinas da Apolo que o usam, se
    ele tem dado e não está zerado com os inversores gerando), a IPOA medida, o GHI e a temperatura do módulo."""
    if not linhas or "Data" not in linhas[0]:
        return []
    cols = list(linhas[0].keys())
    invs = [c for c in cols if str(c).startswith("Inversor")]
    if not invs:
        return []
    ipc = next((c for c in cols if "IPOA" in str(c) and "DEF" not in str(c)), None)
    ghc = next((c for c in cols if "GHI" in str(c)), None)
    tcs = [c for c in cols if "temp" in norm(c) and "mod" in norm(c)]
    tc = next((c for c in tcs if "med" in norm(c)), tcs[0] if tcs else next((c for c in cols if str(c) == "Temperatura"), None))
    mmc = next((c for c in cols if norm(c) == "multimedidor"), None)
    multi = norm(aba) in MULTIMEDIDOR and mmc
    out = []
    for r in linhas:
        d = quando(r.get("Data"))
        if not d:
            continue
        si = sum(num(r.get(c)) or 0.0 for c in invs)
        g = si
        if multi:
            mm = num(r.get(mmc))
            if mm is not None and not (mm <= 0 and si > 0):
                g = mm
        out.append({"d": d.date(), "ger": g / 1000.0, "ipoa": num(r.get(ipc)) if ipc else None,
                    "ghi": num(r.get(ghc)) if ghc else None, "temp": num(r.get(tc)) if tc else None})
    return out


def montar(fontes: dict, agora: datetime, uid_de, cliente_de) -> dict:
    """`fontes` = {abas: {nome da aba: linhas}, equipamentos, info_mensal, info_geral, tickets, tickets_lim, cos,
    prazos, validacoes}; `uid_de(nome)` liga o nome a uma usina do cadastro; `cliente_de(uid)` = (chave do cliente para o
    prazo, nome do cliente, nome da usina). → {linhas (as do mês de cada usina), paradas, rel}."""
    # a hora de Brasília sem fuso: as paradas e a geração vêm assim (o laço do servidor manda a hora com o fuso)
    agora = agora.astimezone(_BRT).replace(tzinfo=None) if agora.tzinfo else agora
    ate = (agora - timedelta(days=1)).date()        # até ontem, como a Visão gerencial e o relatório
    pot, pot_ufv = potencias(fontes.get("equipamentos"), uid_de)
    ipoa_prev = defaultdict(list)
    for r in fontes.get("info_mensal") or []:
        d, uid = quando(r.get("Mês")), uid_de(r.get("Usina"))
        if d and uid and num(r.get("IPOA Previsto")) is not None:
            ipoa_prev[(uid, d.year, d.month)].append(num(r.get("IPOA Previsto")))
    coef = {}
    for r in fontes.get("info_geral") or []:
        u = next((v for k, v in r.items() if norm(k) == "usina"), None)
        c = next((num(v) for k, v in r.items() if "coef" in norm(k) and "temp" in norm(k)), None)
        if u and c is not None and uid_de(u):
            coef[uid_de(u)] = c
    rel: dict = {"abas_sem_ligacao": [], "abas": 0}
    ger: dict = {}
    for aba, linhas in (fontes.get("abas") or {}).items():
        if norm(aba) in ABAS_QUE_NAO_SAO_GERACAO or "backup" in norm(aba):
            continue
        dias = geracao_da_aba(linhas, aba)
        if not dias:
            continue
        uid = uid_de(aba)
        if not uid:
            rel["abas_sem_ligacao"].append(aba)
            continue
        # duas abas da mesma usina (o nome antigo e o novo: "Salvales" e "Aquiraz 1 (Salvales)", "Iramaia" e "Iramaia
        # II") se sobrepõem num mês (setembro/2026): o dia vem uma vez, o da linha com dado (geração, depois a IPOA).
        # Somadas, o dia contava duas vezes no denominador e o PR da Sal Energia caía à metade
        por_dia = ger.setdefault(uid, {"abas": [], "por_dia": {}})
        por_dia["abas"].append(aba)
        for d in dias:
            velho = por_dia["por_dia"].get(d["d"])
            if velho is None or _tem_dado(d) > _tem_dado(velho):
                por_dia["por_dia"][d["d"]] = d
        rel["abas"] += 1
    pt, rel["tickets"] = paradas_dos_tickets(fontes.get("tickets"), uid_de)
    pc, rel["cos"] = paradas_do_cos(fontes.get("cos"))
    regras = regras_do_banco(fontes.get("prazos"))
    decs = decisoes_do_banco(fontes.get("validacoes"))
    lims = limitacoes_dos_tickets(fontes.get("tickets_lim"), uid_de)
    por_usina: dict = defaultdict(list)
    paradas = []
    for p in pt + pc:
        uid = p["usina_id"]
        chave_cli, _nome_cli, nome_usina = cliente_de(uid)
        rg = C.regra_do_cliente(regras, chave_cli, nome_usina)
        pu = pot_ufv.get(uid)
        pe = pu if p["equipamento"] in ("ufv", "usina") else pot.get((uid, p["equipamento"]))
        peso = min(1.0, pe / pu) if (pe and pu) else None
        dec = decs.get(p["parada_id"]) or ({"decisao": p["planilha"], "origem": "planilha de tickets"} if p.get("planilha") else None)
        c = C.classificar(p["inicio"], p["fim"], peso if peso is not None else 1.0, p["rede"], rg, agora,
                          (dec or {}).get("decisao"))
        p.update(c, peso=peso, pot_kwp=pe, regra_padrao=bool(rg.get("padrao")), decisao=(dec or {}).get("decisao"),
                 decisao_origem=(dec or {}).get("origem"),
                 # a parada da planilha que ficou sem fim conta até o COS assumir (01/10/2026): dali em diante as
                 # paradas são as do COS, e a da planilha esquecida aberta (a Ibirapuã I desde 09/01) não pesa duas vezes
                 fim_conta=min(p["fim"] or agora, datetime(COS_DESDE.year, COS_DESDE.month, COS_DESDE.day))
                 if p["fonte"] == "tickets" else (p["fim"] or agora))
        paradas.append(p)
        if peso is not None:
            por_usina[uid].append(p)
        else:
            rel.setdefault("paradas_sem_potencia", 0)
            rel["paradas_sem_potencia"] += 1
    linhas = []
    iso = agora.isoformat(timespec="seconds")
    for uid, g in sorted(ger.items()):
        chave_cli, nome_cli, nome_usina = cliente_de(uid)
        if chave_cli == "thopen":
            continue
        k_coef = None if chave_cli.startswith("apolo") else coef.get(uid)
        for a, m in _meses(ate):
            ip = ipoa_prev.get((uid, a, m))
            r = C.mes_da_usina(sorted(g["por_dia"].values(), key=lambda x: x["d"]), por_usina.get(uid, []), lims.get(uid, []), pot_ufv.get(uid),
                               sum(ip) / len(ip) if ip else None, a, m, ate, k_coef)
            if not r or not r.get("dias"):
                continue
            mid = f"{a}-{m:02d}"
            # o PR acima de 100% conta e é sinalizado como dado anômalo da ETM (14/12/2026; antes ficava fora)
            pr, pr_e = _pct(r.get("pr_pct"), teto=None), _pct(r.get("pr_exp_pct"), teto=None)
            linhas.append({"kpi_id": f"{uid}-{a}{m:02d}", "data_id_mes": int(f"{a}{m:02d}01"), "usina_id": uid,
                           "usina_ligada_por": LIGADA_POR, "cliente": nome_cli, "potencia_kwp": pot_ufv.get(uid) or "",
                           "pr_pct": pr, "pr_exp_pct": pr_e if pr_e != "" else pr, "disp_pct": _pct(r.get("disp_pct")),
                           "disp_exp_pct": _pct(r.get("disp_exp_pct")), "prod_kwh": round(r["ger_mwh"] * 1000, 0),
                           "meta_kwh": "", "mes_fechado": 1 if mid < agora.date().isoformat()[:7] else 0,
                           "calculado_em": iso, "fonte": FONTE_KPI,
                           "sinal_etm": sinais(pr, r.get("sem_coleta")), "_conta": r})
    rel["usinas"] = len({l["usina_id"] for l in linhas})
    rel["em_analise"] = sum(1 for p in paradas if p.get("em_analise"))
    return {"linhas": linhas, "paradas": paradas, "regras": regras, "rel": rel}


def _tem_dado(d: dict) -> tuple:
    return ((d.get("ger") or 0) > 0, d.get("ipoa") is not None, d.get("ghi") is not None)


PR_ANOMALO = 100.0               # o PR acima disto conta, sinalizado como dado anômalo da ETM (14/12/2026)
SINAL_ANOMALIA = "anomalia_etm"
SINAL_COLETA = "falha_coleta"    # dia sem geração com a usina disponível: fora do PR (14/12/2026)


def sinais(pr, sem_coleta) -> str:
    """Os códigos da sinalização do mês, juntos por "+" (a coluna `sinal_etm` do livro é uma só)."""
    s = [SINAL_ANOMALIA] if pr != "" and pr is not None and pr > PR_ANOMALO else []
    if sem_coleta:
        s.append(SINAL_COLETA)
    return "+".join(s)


def _pct(v, teto=100.0):
    if v is None:
        return ""
    try:
        f = round(float(v), 2)
    except (TypeError, ValueError):
        return ""
    return f if 0 <= f and (teto is None or f <= teto) else ""


# ── o banco: a leitura de tudo, as paradas e as decisões ──────────────────────────────────────────────────────────
LIVRO_PARADAS, ABA_PARADAS = "nexus_paradas", "fato_parada_religamento"
NOME_LIVRO_PARADAS = "Nexus · cada parada de usina com o prazo de religamento do contrato e a situação"
NOME_LIVRO_DEC = "Nexus · o prazo de religamento de cada contrato e a decisão sobre cada parada"
TIPO_PARADA = "snapshot_periodico"
GRAO_PARADA = ("1 linha = 1 parada de 1 equipamento de 1 usina (a da planilha de Tickets até 30/09/2026; a do COS desde "
               "01/10/2026)")
TIPO_VALID, GRAO_VALID = "sem_medida", "1 linha = 1 decisão de 1 pessoa sobre 1 parada (é ou não culpa da Grid)"
CAB_PARADA = ["parada_id", "fonte", "registro_cos", "usina_id", "usina_ligada_por", "cliente", "equipamento", "os", "classe",
              "data_id_inicio", "inicio", "fim", "aberta", "peso_pct", "duracao_sol_min", "prazo_min", "prazo_fim",
              "situacao", "contra_grid_min", "em_analise", "decisao", "decisao_origem", "regra_padrao",
              "energia_expurgada_kwh", "energia_contra_kwh", "calculado_em"]
CAB_ATU = ["gerado_em", "linhas", "sha_linhas", "em_analise_qtd"]
LIGADA_POR_COS, LIGADA_POR_NOME = "COS (fato_normalizacao)", "de-para do nome (Tickets)"
MIN_ABAS = 30                     # menos que isso de abas de geração lidas = a fonte não abriu: não grava nada


def _hm(t):
    return t.isoformat(timespec="minutes") if t else ""


def _horas_sol(a: datetime, b: datetime) -> float:
    return sum(C.horas_sol_por_dia(a, b, a - timedelta(days=1), b + timedelta(days=1)).values()) if b > a else 0.0


def linhas_paradas(paradas: list[dict], cliente_de, agora: datetime) -> list[list]:
    """As linhas do `fato_parada_religamento`, ordenadas (o sha não muda de máquina para máquina)."""
    iso = agora.isoformat(timespec="seconds")
    out = []
    for p in paradas:
        b = p.get("fim_conta") or p.get("fim") or agora
        corte = p.get("corte")
        contra = 0.0 if (corte is None or p.get("rede")) else _horas_sol(max(p["inicio"], corte), b)
        peso = p.get("peso")
        out.append([p["parada_id"], p["fonte"], p.get("registro") or "", p["usina_id"],
                    LIGADA_POR_COS if p["fonte"] == "cos" else LIGADA_POR_NOME, cliente_de(p["usina_id"])[1],
                    p["equipamento"], p.get("os") or "", p["classe"], int(p["inicio"].strftime("%Y%m%d")), _hm(p["inicio"]),
                    _hm(p.get("fim")), 1 if p.get("fim") is None else 0,
                    round(peso * 100, 2) if peso is not None else "", round(_horas_sol(p["inicio"], b) * 60),
                    round(p["prazo_h"] * 60) if p.get("prazo_h") is not None else "", _hm(p.get("prazo_fim")),
                    p["situacao"], round(contra * 60 * (peso if peso is not None else 1.0)), 1 if p.get("em_analise") else 0,
                    p.get("decisao") or "", p.get("decisao_origem") or "", 1 if p.get("regra_padrao") else 0,
                    # a energia do mês que a parada tirou da conta e a que ficou contra a Grid (vazia sem a potência
                    # do equipamento ou fora das usinas do bd_performance: a Thopen)
                    round(p["e_exp_mwh"] * 1000) if "e_exp_mwh" in p else "",
                    round(p["e_contra_mwh"] * 1000) if "e_contra_mwh" in p else "", iso])
    return sorted(out, key=lambda l: (l[9], l[0]))


def _cadastro(ler):
    """(uid_de, cliente_de) pelo cadastro e pelo de-para (`campo.responsaveis.Nomes`, a régua de todo o Nexus)."""
    from types import SimpleNamespace

    from ..campo.responsaveis import Nomes
    from ..dados import fatos as D
    usinas, de_para, equipes, clientes = (ler("cadastro_nexus", a) for a in ("usinas", "de_para", "equipes", "clientes"))
    b = SimpleNamespace(de_para=de_para, por_id={D._id(u.get("usina_id")): u for u in usinas if D._id(u.get("usina_id"))},
                        lig=D.Ligador(usinas, de_para, equipes, {}))
    nomes, memo = Nomes(b), {}

    def uid_de(nome):
        k = str(nome or "")
        if k not in memo:
            memo[k] = nomes.usina(k)[0] if k.strip() else None
        return memo[k]
    cli = {D._id(c.get("cliente_id")): str(c.get("nome") or "") for c in clientes}

    def cliente_de(uid):
        u = b.por_id.get(uid) or {}
        n = cli.get(D._id(u.get("cliente_id")), "")
        return norm(n), n, str(u.get("nome") or "")
    return uid_de, cliente_de


def ler_fontes(ler, abas_de) -> dict:
    """Todas as fontes, pelo `ler(livro, aba)` de quem chama e a lista de abas do bd_performance (`abas_de(livro)`)."""
    F = {"abas": {}}
    for nome in abas_de("bd_performance"):
        if norm(nome) in ABAS_QUE_NAO_SAO_GERACAO or "backup" in norm(nome):
            continue
        F["abas"][nome] = ler("bd_performance", nome)
    F["equipamentos"] = ler("bd_performance", "Equipamentos")
    F["info_mensal"] = ler("bd_performance", "Info Mensal")
    F["info_geral"] = ler("bd_performance", "Info Geral")
    F["tickets"] = ler("tickets_performance", "Desligamentos")
    F["tickets_lim"] = ler("tickets_performance", "Inv. com lim. de potência")
    F["cos"] = ler("nexus_cos_normalizacoes", "fato_normalizacao")
    F["prazos"] = ler(LIVRO_DEC, ABA_PRAZO)
    F["validacoes"] = ler(LIVRO_DEC, ABA_VALID)
    return F


def ler_e_montar(base: str, sessao, agora: datetime, fontes: dict | None = None) -> dict:
    """Lê tudo do banco e monta. → o `montar` mais `paradas_linhas`, ou {"recusou": ...} quando a fonte não abriu.
    `fontes` (opcional) troca a leitura das fontes do relatório (o ensaio); o cadastro vem sempre do banco."""
    from ..dados import livros
    lidos: dict = {}

    def ler(livro, aba):
        k = (livro, aba)
        if k not in lidos:
            lidos[k] = livros.ler(base, sessao, livro, aba) or []
        return lidos[k]
    F = fontes if fontes is not None else ler_fontes(ler, lambda livro: list(livros.abas(base, sessao, livro)))
    if len(F["abas"]) < MIN_ABAS or not F["tickets"] or not F["equipamentos"]:
        return {"recusou": f"a fonte não abriu: {len(F['abas'])} abas de geração, {len(F['tickets'])} linhas de Tickets"}
    uid_de, cliente_de = _cadastro(ler)
    agora = agora.astimezone(_BRT).replace(tzinfo=None) if agora.tzinfo else agora
    out = montar(F, agora, uid_de, cliente_de)
    out["paradas_linhas"] = linhas_paradas(out["paradas"], cliente_de, agora)
    # o `kpi_mes` põe a energia das paradas da Thopen e do histórico (pela geração média) e refaz as linhas com ele
    out["cliente_de"], out["agora"] = cliente_de, agora
    return out


def _sha(linhas: list[list], corte: int) -> str:
    import json
    return hashlib.sha1(json.dumps([l[:corte] for l in linhas], default=str).encode()).hexdigest()[:16]


def publicar_paradas(base: str, token: str, sessao, linhas: list[list], agora: datetime) -> dict:
    """Grava o retrato das paradas se mudou (o sha sem a hora do cálculo)."""
    from ..dados import livros
    h = _sha(linhas, CAB_PARADA.index("calculado_em"))
    antes = next((str(r.get("sha_linhas") or "") for r in livros.ler(base, sessao, LIVRO_PARADAS, "atualizacao")), "")
    if h == antes:
        return {"pulou": "as paradas não mudaram", "linhas": len(linhas)}
    # a parada que não mudou guarda o `calculado_em` dela (T.I., 07/12/2026: a hora nova em toda linha fazia o retrato
    # inteiro mudar a cada gravação; só a parada aberta, que anda com o relógio, muda de hora em hora)
    try:
        linhas = livros.manter_hora(linhas, livros.ler(base, sessao, LIVRO_PARADAS, ABA_PARADAS), CAB_PARADA,
                                    "parada_id", "calculado_em")
    except Exception as e:      # noqa: BLE001 — sem a leitura, a hora de agora em todas (como antes): o retrato não para
        log.warning("paradas: o retrato do banco não foi lido para guardar a hora (%s)", type(e).__name__)
    atu = [agora.isoformat(timespec="seconds"), len(linhas), h, sum(1 for l in linhas if l[CAB_PARADA.index("em_analise")])]
    livros.publicar(LIVRO_PARADAS, NOME_LIVRO_PARADAS, {ABA_PARADAS: (CAB_PARADA, linhas), "atualizacao": (CAB_ATU, [atu])},
                    base=base, token=token, sessao=sessao)
    return {"gravado": True, "linhas": len(linhas)}


def gravar_decisoes(base: str, token: str, sessao, prazos_novos=(), validacoes_novas=()) -> dict:
    """Acrescenta versões de prazo e decisões. O livro só cresce (a trava do `livros.publicar` recusa a aba que
    encolheria): lê o que está no banco e grava tudo de volta com o novo no fim."""
    from ..dados import livros
    pz = [[r.get(c, "") for c in CAB_PRAZO] for r in livros.ler(base, sessao, LIVRO_DEC, ABA_PRAZO)]
    vl = [[r.get(c, "") for c in CAB_VALID] for r in livros.ler(base, sessao, LIVRO_DEC, ABA_VALID)]
    pz += [list(l) for l in prazos_novos]
    vl += [list(l) for l in validacoes_novas]
    livros.publicar(LIVRO_DEC, NOME_LIVRO_DEC, {ABA_PRAZO: (CAB_PRAZO, pz), ABA_VALID: (CAB_VALID, vl)},
                    base=base, token=token, sessao=sessao)
    return {"prazos": len(pz), "validacoes": len(vl)}


def linha_validacao(parada: dict, decisao: str, causa: str, pessoa_hmac: str, agora: datetime, origem: str = "tela") -> list:
    """Uma decisão sobre uma parada (`parada` = a linha do `fato_parada_religamento` como a API devolve)."""
    if decisao not in C.DECISOES:
        raise ValueError("decisão fora da lista")
    if causa not in CAUSAS:
        raise ValueError("causa fora da lista")
    vid = _pid(parada.get("parada_id"), decisao, causa, pessoa_hmac, agora.isoformat())
    return [vid, str(parada.get("parada_id")), int(num(parada.get("usina_id")) or 0), str(parada.get("usina_ligada_por") or ""),
            int(num(parada.get("data_id_inicio")) or 0), decisao, causa, origem, pessoa_hmac or "",
            int(agora.strftime("%Y%m%d")), agora.isoformat(timespec="seconds")]


def linhas_prazo(regras: dict, versao: int, valido_de_id: int) -> list[list]:
    """As linhas do `dim_prazo_religamento` a partir de {chave: regra} (o arquivo da leitura dos contratos). A janela
    de 24 h corridas vai como 0 a 24."""
    out = []
    for k, v in sorted(regras.items()):
        cli, _, usina = k.partition("|")
        j = [0, 24] if v.get("janela") == "24h" else list(v.get("janela") or [6, 18])
        for i, (corte, h) in enumerate(v["niveis"]):
            out.append([f"{cli}|{usina}|v{versao}|{i + 1}", cli, usina, versao, valido_de_id, i + 1, round(corte * 100, 2), h,
                        v.get("fds") if i == 0 and v.get("fds") else "", j[0], j[1], 1 if v.get("uteis") else 0,
                        v.get("tipo", ""), v.get("fonte", ""), v.get("decisao", "")])
    return out
