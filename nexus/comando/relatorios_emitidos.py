"""Os indicadores dos relatórios emitidos aos clientes em 2026, com os ajustes validados pela gestão (03/12/2026).

Levi, 03/12/2026, sobre os indicadores dos contratos: "Até novembro utiliza o que está nesse pacote aqui". O pacote é o da
Gestão O&M ("Indicadores de Performance do Portfólio O&M", R00, acumulado jan–out/2026): os valores de cada usina e mês
lidos dos relatórios emitidos aos clientes (a fonte oficial de 2026), as decisões da gestão sobre eles (exclusões,
sinalizações de ETM, disponibilidade e Performance fixadas, cada uma com o motivo e quem validou) e a série da carteira da
Thopen, que entra como bloco. Nesses meses o Nexus não refaz a conta: aplica as regras do pacote (o `montar_dados.py`
dele, na mesma ordem) e chega aos números do documento, ±0,1 ponto (a carga confere cliente a cliente antes de gravar).

- **O livro** `nexus_relatorios_emitidos`, gravado pela ferramenta `ferramentas/indicadores_emitidos.py` (o pacote fica
  fora do repositório, que é público):
  - `fato_relatorio_usina_mes`: 1 usina × 1 mês do relatório emitido. Jan/26 de Athon e Axis não tem relatório: vem da
    conta do relatório do Nexus no dia da carga, só com 20 dias ou mais de geração e o PR plausível (o pacote fazia o
    mesmo com o motor do backoffice);
  - `fato_ajuste_validado`: 1 decisão da gestão, na ordem do pacote (a ordem importa); o motivo e quem validou, cifrados;
  - `fato_carteira_mes`: a carteira da Thopen como bloco, 1 mês (o documento usa esta série, não a média das usinas:
    medido na carga de 03/12/2026, a média das usinas pela potência dava 3,6 pontos acima do bloco).
- **As regras** (`aplicar`): a exclusão tira a usina e o mês da conta ("fora do cálculo": a usina não mobilizada, o mês
  antes da operação Grid); a sinalização troca a da usina e mês; a potência, a disponibilidade e a Performance fixadas
  trocam o número; `prx_real` faz a Performance GRID igual à real. Depois: o mês sem Performance GRID no relatório a
  estima como real ÷ disponibilidade da usina (sem a disponibilidade, a real); a Performance acima de 88% é ETM com
  defeito; e uma sinalização só por usina e mês: ausência de dados, depois sem ETM (a usina sem ETM nunca é falha),
  depois falha de sensor. O mês sinalizado fica na conta.
- **A conta do contrato** (`resumo`): a Performance pondera pela potência de cada usina e mês; a prevista usa os mesmos
  usina-meses da GRID; o acumulado é sobre todos os usina-meses, não a média das médias mensais.
- **No livro dos KPIs** (`linhas_kpi`, chamado pelo `kpi_mes`): a usina que o pacote traz tem os meses dele (jan–out/26)
  daqui, no lugar da conta do Nexus; o mês sem relatório e o excluído ficam vazios, marcados (a tela diz "fora"). A usina
  que o pacote não traz segue a conta do Nexus. Novembro em diante, a conta do Nexus.
- **Em material externo** o pacote pede "Performance" e "Performance GRID" e "conforme as regras do contrato", nunca
  "expurgo"; critério novo só entra validado pela gestão do contrato (uma linha nova de ajuste, pela ferramenta).

Puro (menos `ler_livro` e `carteiras`, que leem o banco): os números chegam do livro como texto ou número.
"""
from __future__ import annotations

import time
import unicodedata
from collections import defaultdict

LIVRO = "nexus_relatorios_emitidos"
NOME_LIVRO = "Nexus · os indicadores dos relatórios emitidos aos clientes em 2026, com os ajustes validados pela gestão"
ABA_BASE, ABA_AJUSTE, ABA_CARTEIRA = "fato_relatorio_usina_mes", "fato_ajuste_validado", "fato_carteira_mes"
CAB_BASE = ["emitido_id", "data_id_mes", "usina_id", "usina_ligada_por", "cliente", "modelo", "potencia_kwp",
            "geracao_kwh", "meta_kwh", "disp_ufv_pct", "disp_grid_pct", "pr_ufv_pct", "pr_meta_pct", "pr_grid_pct",
            "ipoa_kwh_m2", "ipoa_meta_kwh_m2", "sinal_relatorio"]
CAB_AJUSTE = ["ajuste_id", "cliente", "usina_ids", "data_id_ini", "data_id_fim", "campo", "valor", "dados_cifrados",
              "data_id_decisao"]
CAB_CARTEIRA = ["carteira_id", "data_id_mes", "cliente", "usinas_qtd", "potencia_kwp", "geracao_kwh", "meta_kwh", "pr_pct",
                "pr_grid_pct", "pr_meta_pct", "disp_pct"]
CAB_ATUALIZACAO = ["gerado_em", "linhas_base", "linhas_ajuste", "linhas_carteira", "conferencia", "como_ler"]
COMO_LER = ("o pacote R00 dos indicadores de 2026 (jan–out): fato_relatorio_usina_mes = o relatório emitido (1 usina × 1 "
            "mês); fato_ajuste_validado = as decisões da gestão, na ordem em que se aplicam; fato_carteira_mes = a Thopen "
            "como bloco. A conta é a de nexus/comando/relatorios_emitidos.py")

FONTE, FORA, SEM_RELATORIO = "relatorio emitido", "fora do calculo", "sem relatorio emitido"
FONTES_DO_PACOTE = (FONTE, FORA, SEM_RELATORIO)   # as linhas do livro dos KPIs que o pacote governa
# a sinalização de ETM, uma por usina e mês (o que a tela mostra)
SINAIS = {"falha_sensor": "falha de sensor", "ausencia_dados": "ausência de dados de geração", "sem_etm": "sem ETM",
          # a da conta do Nexus (14/12/2026): o PR acima de 100% conta, sinalizado
          "anomalia_etm": "dado anômalo de ETM (PR acima de 100%)",
          "falha_coleta": "falha de coleta de dado (dia sem geração com a usina disponível: fora do PR)"}
# o que o relatório ou a gestão escreveram, em código (a carga traduz o texto; texto desconhecido não entra)
OBS = ("etm_defeito", "etm_invalida", "sem_etm", "ausencia_dados", "falha_sensor", "etm_parcial", "sem_pr")
CAMPOS_VALOR = ("disp", "pr", "prx", "prm", "ger", "meta")
APLICA = ("excluir", "flag", "potencia", "prx_real") + CAMPOS_VALOR
PR_ANOMALO = 88.0                # Performance acima disto = ETM com defeito (fica na conta, sinalizada)
COPIA_S = 600
_COPIA: dict = {}


def _f(v):
    if v in (None, "") or isinstance(v, bool):
        return None
    try:
        x = float(str(v).replace(",", ".")) if isinstance(v, str) else float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x else None


def _int(v):
    x = _f(v)
    return int(x) if x is not None else None


def _mes(v) -> str:
    """"AAAA-MM" de AAAAMM01, AAAAMM ou "AAAA-MM"; "" quando não é mês."""
    s = str(v or "").strip().replace("-", "")
    if s.endswith(".0"):
        s = s[:-2]
    return f"{s[:4]}-{s[4:6]}" if len(s) in (6, 8) and s.isdigit() else ""


def _ch(nome) -> str:
    s = "".join(c for c in unicodedata.normalize("NFD", str(nome or "")) if unicodedata.category(c) != "Mn")
    return " ".join(s.lower().split())


def _wavg(pares):
    p = [(v, w) for v, w in pares if v is not None and w]
    return sum(v * w for v, w in p) / sum(w for _, w in p) if p else None


def _meses_entre(ini: str, fim: str) -> list[str]:
    out, a, m = [], int(ini[:4]), int(ini[5:7])
    while f"{a:04d}-{m:02d}" <= fim:
        out.append(f"{a:04d}-{m:02d}")
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    return out


def _alvo(a) -> set | None:
    """As usinas do ajuste: None = todas as do cliente ("*")."""
    ids = str(a.get("usina_ids") or "").strip()
    return None if ids == "*" else {int(x) for x in ids.replace(";", ",").split(",") if x.strip().isdigit()}


def aplicar(base: list[dict], ajustes: list[dict]) -> tuple[dict, set]:
    """({(usina_id, "AAAA-MM"): {cliente, ligada_por, kwp, ger, meta, pr, prx, prm, disp, dufv, ipoa, sinal, est}}, o
    conjunto dos (usina_id, mês) excluídos pela gestão). As regras do pacote, na ordem do `montar_dados.py` dele."""
    reg: dict = {}
    for r in base or []:
        uid, mes = _int(r.get("usina_id")), _mes(r.get("data_id_mes"))
        if uid is None or not mes:
            continue
        s = str(r.get("sinal_relatorio") or "").strip()
        dufv = _f(r.get("disp_ufv_pct"))
        reg[(uid, mes)] = {"cliente": str(r.get("cliente") or ""), "ligada_por": str(r.get("usina_ligada_por") or ""),
                           "kwp": _f(r.get("potencia_kwp")), "ger": _f(r.get("geracao_kwh")), "meta": _f(r.get("meta_kwh")),
                           "pr": _f(r.get("pr_ufv_pct")), "prm": _f(r.get("pr_meta_pct")), "prx": _f(r.get("pr_grid_pct")),
                           # a disponibilidade conforme as regras do contrato; o relatório sem ela traz a da usina
                           "disp": _f(r.get("disp_grid_pct")) or dufv, "dufv": dufv, "ipoa": _f(r.get("ipoa_kwh_m2")),
                           "obs": [s] if s in OBS else [], "interna": str(r.get("modelo") or "") == "base_interna",
                           "est": ""}
    meses = sorted({m for _, m in reg})
    fora: set = set()
    kwp_fixa: dict = {}
    for a in sorted(ajustes or [], key=lambda a: _int(a.get("ajuste_id")) or 0):
        campo = str(a.get("campo") or "").strip()
        ini, fim = _mes(a.get("data_id_ini")), _mes(a.get("data_id_fim"))
        if campo not in APLICA or not ini or not fim:
            continue
        cli, alvo = _ch(a.get("cliente")), _alvo(a)
        if campo == "excluir" and alvo and meses:
            # o mês excluído sem linha no pacote também é "fora" (a Linhares antes de jul/26 não tem relatório)
            fora |= {(u, m) for u in alvo for m in _meses_entre(max(ini, meses[0]), min(fim, meses[-1]))}
        for (uid, mes), r in list(reg.items()):
            if _ch(r["cliente"]) != cli or not ini <= mes <= fim or (alvo is not None and uid not in alvo):
                continue
            if campo == "excluir":
                reg.pop((uid, mes))
                fora.add((uid, mes))
            elif campo == "flag":
                r["obs"] = [str(a.get("valor") or "").strip()]
            elif campo == "potencia":
                kwp_fixa[uid] = _f(a.get("valor"))        # vale para a usina inteira, como no pacote
            elif campo == "prx_real":
                r["prx"], r["est"] = r["pr"], "real"
            else:
                r[campo] = _f(a.get("valor"))
    for (uid, mes), r in reg.items():
        if uid in kwp_fixa and kwp_fixa[uid]:
            r["kwp"] = kwp_fixa[uid]
        # o mês sem Performance GRID no relatório: a real ÷ a disponibilidade da usina (nenhuma parada é da Grid)
        if r["prx"] is None and r["pr"] is not None:
            if r["dufv"] and r["dufv"] > 0:
                r["prx"], r["est"] = 100.0 * r["pr"] / r["dufv"], "disp"
            else:
                r["prx"], r["est"] = r["pr"], "real"
        if (any(v is not None and v > PR_ANOMALO for v in (r["pr"], r["prx"]))
                and not any(s in ("etm_defeito", "pr88") for s in r["obs"])):
            r["obs"].append("pr88")
    # a usina sem ETM: a irradiação do relatório zerada em todos os meses (a base interna não conta)
    ips: dict = defaultdict(list)
    for (uid, _m), r in reg.items():
        if not r["interna"] and r["ipoa"] is not None:
            ips[uid].append(r["ipoa"])
    sem_etm = {u for u, v in ips.items() if v and all(x == 0 for x in v)}
    for (uid, _m), r in reg.items():
        o = r.pop("obs")
        if "ausencia_dados" in o:
            r["sinal"] = "ausencia_dados"
        elif uid in sem_etm or "sem_etm" in o:
            r["sinal"] = "sem_etm"
        elif r["ipoa"] == 0 or any(s in ("etm_invalida", "etm_defeito", "pr88", "falha_sensor") for s in o):
            r["sinal"] = "falha_sensor"
        else:
            r["sinal"] = ""
        r.pop("interna")
    return reg, fora - set(reg)


def carteira(linhas: list[dict], ajustes: list[dict]) -> dict:
    """{chave do cliente: {"AAAA-MM": {pr, prx, prm, disp, dufv, kwp, ger, meta, usinas, sinal}}}: a carteira que entra
    como bloco (a Thopen), com os ajustes do cliente (disp = a disponibilidade conforme as regras do contrato; dufv = a do
    relatório, sem ajuste; a sinalização)."""
    out: dict = defaultdict(dict)
    for r in linhas or []:
        mes = _mes(r.get("data_id_mes"))
        if not mes:
            continue
        out[_ch(r.get("cliente"))][mes] = {
            "pr": _f(r.get("pr_pct")), "prx": _f(r.get("pr_grid_pct")), "prm": _f(r.get("pr_meta_pct")),
            "disp": _f(r.get("disp_pct")), "dufv": _f(r.get("disp_pct")), "kwp": _f(r.get("potencia_kwp")),
            "ger": _f(r.get("geracao_kwh")),
            "meta": _f(r.get("meta_kwh")), "usinas": _int(r.get("usinas_qtd")), "sinal": ""}
    for a in sorted(ajustes or [], key=lambda a: _int(a.get("ajuste_id")) or 0):
        campo, cli = str(a.get("campo") or "").strip(), _ch(a.get("cliente"))
        ini, fim = _mes(a.get("data_id_ini")), _mes(a.get("data_id_fim"))
        if cli not in out or not ini or not fim or campo not in ("flag", "disp", "pr", "prx", "prm"):
            continue
        for mes, r in out[cli].items():
            if ini <= mes <= fim:
                if campo == "flag":
                    r["sinal"] = "falha_sensor"         # no bloco, toda sinalização é falha (como no pacote)
                else:
                    r[campo] = _f(a.get("valor"))
    return dict(out)


def resumo(aplicadas: dict, carteiras: dict) -> dict:
    """{chave do cliente: {grid, prevista, real, disp, ger_meta, usinas, mwp}}: o acumulado de todos os meses, como o
    documento (a conferência da carga contra o §9 da especificação)."""
    por: dict = defaultdict(list)
    for (uid, mes), r in aplicadas.items():
        por[_ch(r["cliente"])].append((uid, mes, r))
    out = {}
    for cli, rows in por.items():
        if cli in carteiras:
            continue
        com = [r for _u, _m, r in rows if r["prx"] is not None]
        gm = [(r["ger"], r["meta"]) for _u, _m, r in rows if r["ger"] is not None and r["meta"]]
        ult = max(m for _u, m, _r in rows)
        out[cli] = {"grid": _wavg([(r["prx"], r["kwp"]) for r in com]), "prevista": _wavg([(r["prm"], r["kwp"]) for r in com]),
                    "real": _wavg([(r["pr"], r["kwp"]) for _u, _m, r in rows]),
                    "disp": _wavg([(r["disp"], r["kwp"]) for _u, _m, r in rows]),
                    "ger_meta": 100 * sum(g for g, _ in gm) / sum(x for _, x in gm) if gm else None,
                    "usinas": len({u for u, m, _r in rows if m == ult}),
                    "mwp": sum((r["kwp"] or 0) for _u, m, r in rows if m == ult) / 1000}
    for cli, meses in carteiras.items():
        rs = list(meses.values())
        gm = [(r["ger"], r["meta"]) for r in rs if r["ger"] is not None and r["meta"]]
        ult = meses[max(meses)] if meses else {}
        out[cli] = {"grid": _wavg([(r["prx"], r["kwp"]) for r in rs]),
                    "prevista": _wavg([(r["prm"], r["kwp"]) for r in rs if r["prx"] is not None]),
                    "real": _wavg([(r["pr"], r["kwp"]) for r in rs]), "disp": _wavg([(r["disp"], r["kwp"]) for r in rs]),
                    "ger_meta": 100 * sum(g for g, _ in gm) / sum(x for _, x in gm) if gm else None,
                    "usinas": ult.get("usinas"), "mwp": (ult.get("kwp") or 0) / 1000}
    return out


def _r(v, casas=2):
    return "" if v is None else round(v, casas)


def linhas_kpi(dados: dict, calculado_em: str) -> list[dict]:
    """As linhas do livro dos KPIs (as colunas do `kpi_mes.CAB`) para as usinas que o pacote traz, em todos os meses
    dele: a do relatório emitido, com os ajustes; a excluída pela gestão (`FORA`) e a sem relatório no mês
    (`SEM_RELATORIO`) vazias. O cliente vem do pacote (o `kpi_mes` troca pelo da Visão gerencial quando tem)."""
    base, ajustes = dados.get("base") or [], dados.get("ajustes") or []
    aplicadas, fora = aplicar(base, ajustes)
    meses = sorted({_mes(r.get("data_id_mes")) for r in base} - {""})
    if not meses:
        return []
    cli_de, lig_de = {}, {}
    for r in base:
        uid = _int(r.get("usina_id"))
        if uid is not None:
            cli_de.setdefault(uid, str(r.get("cliente") or ""))
            lig_de.setdefault(uid, str(r.get("usina_ligada_por") or ""))
    for a in ajustes:                 # a usina que só aparece excluída: o cliente é o do ajuste que a excluiu
        alvo = _alvo(a) if str(a.get("campo") or "").strip() == "excluir" else None
        for u in alvo or ():
            cli_de.setdefault(u, str(a.get("cliente") or ""))
    usinas = set(cli_de) | {u for u, _m in fora}
    out = []
    for uid in sorted(usinas):
        for mes in _meses_entre(meses[0], meses[-1]):
            d = {"kpi_id": f"{uid}-{mes.replace('-', '')}", "data_id_mes": int(mes.replace("-", "") + "01"), "usina_id": uid,
                 "usina_ligada_por": lig_de.get(uid) or "pacote", "cliente": cli_de.get(uid, ""), "mes_fechado": 1,
                 "calculado_em": calculado_em}
            r = aplicadas.get((uid, mes))
            if r is None:
                d["fonte"] = FORA if (uid, mes) in fora else SEM_RELATORIO
                out.append(d)
                continue
            d.update({"cliente": r["cliente"], "potencia_kwp": _r(r["kwp"], 0), "pr_pct": _r(r["pr"]),
                      "pr_exp_pct": _r(r["prx"]), "disp_pct": _r(r["dufv"] if r["dufv"] is not None else r["disp"]),
                      "disp_exp_pct": _r(r["disp"]), "prod_kwh": _r(r["ger"], 0), "meta_kwh": _r(r["meta"], 0),
                      "pr_prev_pct": _r(r["prm"]), "sinal_etm": r["sinal"], "fonte": FONTE})
            out.append(d)
    return out


# ── o banco ────────────────────────────────────────────────────────────────────────────────────────────────────────
# ── a usina da planilha e a do cadastro (o pacote e as metas da BD Thopen, 03/12/2026) ──
DIVIDIDA = "dividida pela potência"      # um nome na planilha, várias usinas no cadastro (o de-para diz que são as duas)
PARTE = "parte da usina do cadastro"     # várias partes na planilha ("X 1" a "X 5", "X I" a "X V"), uma usina "X" no cadastro


def usina_do_nome(nome: str, usinas: dict, de_para: list, nomes) -> tuple:
    """A usina do cadastro para o nome que uma planilha escreve, só entre `usinas` ({uid: linha do cadastro}, as do
    cliente): (uid, como); (tupla de uids, DIVIDIDA), quando o de-para dá o nome exato a várias usinas e o nome não
    escolhe uma (a "Primavera" da Thopen = a Primavera 1 e a 2; a "Nova Londrina" = a 1 e a 2); (uid, PARTE), quando o
    nome é "X n" e o cliente tem uma usina "X" e nenhuma "X n" (Ouro Branco 1 a 5 = a Ouro Branco); (None, None).
    Quem chama confere a potência (`potencia_bate`) antes de dividir ou somar: sem isso o id seria chute (regra 4).
    Ordem: a régua do Nexus (`responsaveis.Nomes`), o nome do cadastro com ou sem o "1" e as chaves do de-para. Caso que
    criou a régua dentro do cliente (03/12/2026): a "Linhares" da Axis caía na Linhares 1 da Thopen."""
    import re

    from ..campo.responsaveis import norm_nome as nm
    from ..dados import fatos as D
    for n in (nome, nome.replace(" ", "")):
        u = nomes.usina(n)
        if u[0] in usinas:
            return u
    vivas = {uid for uid, u in usinas.items() if str(u.get("excluido") or "").strip().lower() != "sim"}
    alvo = {nm(nome), nm(nome.replace(" ", "")), nm(nome + " 1")}
    cand = {uid for uid in vivas if nm(usinas[uid].get("nome")) in alvo}
    cand |= {D._id(d.get("usina_id")) for d in de_para if nm(d.get("chave_externa")) in alvo} & set(usinas)
    if len(cand) == 1:
        return next(iter(cand)), "nome no cliente"
    exato = {D._id(d.get("usina_id")) for d in de_para if nm(d.get("chave_externa")) == nm(nome)} & set(usinas)
    if len(cand) > 1 and len(exato) > 1 and cand <= exato:
        return tuple(sorted(cand)), DIVIDIDA
    raiz = re.sub(r" \d+$", "", nm(nome))
    if raiz != nm(nome):
        parte = {uid for uid in vivas if nm(usinas[uid].get("nome")) == raiz}
        if len(parte) == 1:
            return next(iter(parte)), PARTE
    return None, None


def potencia_cadastro(u: dict) -> list:
    """A potência do cadastro em kWp, a real e a contratual (a que houver)."""
    return [p * 1000 for p in (_f(u.get("potencia_real")), _f(u.get("potencia_contratual"))) if p]


def potencia_bate(kwp, uids, usinas: dict) -> bool:
    """A potência da planilha bate com a do cadastro (a soma das usinas, pela real ou pela contratual) em até 3%?"""
    pots = [potencia_cadastro(usinas.get(u) or {}) for u in uids]
    if not kwp or not all(pots):
        return False
    return any(abs(kwp - s) <= 0.03 * s for s in (sum(p[0] for p in pots), sum(p[-1] for p in pots)))


def ler_livro(base: str, sessao) -> dict:
    """{base, ajustes, carteira} do livro (listas vazias quando o livro não existe)."""
    from ..dados import livros
    return {"base": livros.ler(base, sessao, LIVRO, ABA_BASE), "ajustes": livros.ler(base, sessao, LIVRO, ABA_AJUSTE),
            "carteira": livros.ler(base, sessao, LIVRO, ABA_CARTEIRA)}


def carteiras(config) -> dict:
    """{chave_cliente: {"AAAA-MM": {...}}} da carteira que entra como bloco, na cópia de 10 min; {} sem o livro ou no
    teste (a aba Indicadores fica com a média das usinas)."""
    if config.get("TESTING"):
        return {}
    if _COPIA.get("dados") is not None and time.time() - _COPIA.get("ts", 0) < COPIA_S:
        return _COPIA["dados"]
    import logging

    import requests

    from ..dados.conexao import base_de
    from .gerencial import chave_cliente
    try:
        d = ler_livro(base_de(config), requests.Session())
        dados = {chave_cliente(_nome_de(d["carteira"], cli)): v for cli, v in carteira(d["carteira"], d["ajustes"]).items()}
    except Exception as e:           # noqa: BLE001 — sem o livro, a aba faz a média das usinas
        logging.getLogger("nexus.comando.relatorios_emitidos").warning("o livro dos relatórios emitidos não abriu: %s",
                                                                       type(e).__name__)
        dados = {}
    _COPIA.update(dados=dados, ts=time.time())
    return dados


def _nome_de(linhas, chave) -> str:
    return next((str(r.get("cliente")) for r in linhas if _ch(r.get("cliente")) == chave), chave)
