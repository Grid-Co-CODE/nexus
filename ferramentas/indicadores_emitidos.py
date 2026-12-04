"""Carrega no banco os indicadores dos relatórios emitidos aos clientes em 2026 (o pacote R00 da Gestão O&M) e confere a
conta contra o §9 do documento antes (`nexus/comando/relatorios_emitidos.py`).

    python ferramentas/indicadores_emitidos.py --pacote <pasta do pacote descompactado>            # ensaio: confere, não grava
    python ferramentas/indicadores_emitidos.py --pacote <pasta do pacote descompactado> --gravar   # grava, se tudo bater

O pacote fica FORA do repositório (é público): os valores vão só para o banco; o motivo de cada ajuste e quem validou,
cifrados. Nada de nome de usina em claro no livro: a usina vai pelo `usina_id` do cadastro (o de-para, como as outras
fontes; a do pacote escrita de outro jeito, "PE II", liga pelo nome da aba da BD, "PEII"). A usina que não liga e não foi
excluída pela gestão segura a gravação (regra 4: ligação errada é pior que faltando). As da Thopen fora do cadastro (não
mobilizadas) ficam só no bloco da carteira.

Jan/26 das usinas de `--jan-base-interna` (padrão Athon e Axis, as que o pacote diz) sem relatório: a conta do relatório
do Nexus de agora, como o pacote fazia com o motor do backoffice: só com 20 dias ou mais de geração; o PR fora de 20 a
105% sai (o motor do pacote não deu PR nesses casos); a meta é a P50 da Info Mensal da BD Performance pelos dias contados,
e a Performance prevista, o "PR Previsto 1° Ano" dela.

Na carga de 03/12/2026 a conta bateu os 12 clientes do §9 (Performance GRID, prevista, real, disponibilidade e
geração/meta) em ±0,1 ponto.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
BRT = timezone(timedelta(hours=-3))
TOL = 0.1 + 1e-9

# o texto do relatório e da gestão, em código (`relatorios_emitidos.OBS`); texto novo precisa entrar aqui
SINAL = {"etm com defeito - valor anomalo": "etm_defeito", "sem etm valida - pr com ipoa previsto": "etm_invalida",
         "usina sem etm - irradiacao por satelite": "sem_etm", "ausencia de dados de geracao": "ausencia_dados",
         "falha de sensor": "falha_sensor", "sem etm (<50% dias com ipoa)": "etm_parcial"}
MODELO = {"novo": "novo", "powerbi": "powerbi", "powerbi (leitura visual)": "powerbi_visual",
          "sem texto/antigo": "antigo", "html thopen": "thopen_html"}


def _f(x):
    try:
        return float(str(x).replace(",", ".")) if x not in (None, "") else None
    except ValueError:
        return None


def _sem_acento(t) -> str:
    import unicodedata
    return " ".join("".join(c for c in unicodedata.normalize("NFD", str(t or "")) if unicodedata.category(c) != "Mn")
                    .lower().split())


def _sinal_do_texto(t) -> str | None:
    """O código do texto de sinalização (None = texto que a carga não conhece)."""
    s = _sem_acento(t)
    if not s:
        return ""
    if s in SINAL:
        return SINAL[s]
    if s.startswith("relatorio sem pr (usina sem etm)"):
        return "sem_pr"
    return None


def _csv(caminho) -> list[dict]:
    with open(caminho, encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh, delimiter=";"))


def _secao(md: str, n: int) -> str:
    m = re.search(rf"^## {n}\..*?(?=^## {n + 1}\.|\Z)", md, flags=re.S | re.M)
    return m.group(0) if m else ""


def potencias(md: str) -> dict:
    """{usina: MWp} da tabela do §2 da especificação ("CPP100 4,91 · JCD100 7,05")."""
    out = {}
    for linha in _secao(md, 2).splitlines():
        cel = [c.strip() for c in linha.strip().strip("|").split("|")]
        if len(cel) != 2 or "·" not in cel[1] and not re.search(r"\d,\d", cel[1]):
            continue
        for item in cel[1].split("·"):
            m = re.match(r"\s*(.+?)\s+(\d+(?:,\d+)?)\s*$", item)
            if m:
                out[m.group(1).strip()] = float(m.group(2).replace(",", "."))
    return out


def referencia(md: str) -> dict:
    """{cliente (como na base): {usinas, mwp, grid, prevista, real, disp, ger_meta}} da 1ª tabela do §9."""
    out = {}
    for linha in _secao(md, 9).split("**Atendimento")[0].splitlines():
        cel = [c.strip() for c in linha.strip().strip("|").split("|")]
        if len(cel) != 8 or not re.match(r"\d", cel[1] or ""):
            continue
        v = [_f(c) for c in cel[1:]]
        out[cel[0].split(" (")[0]] = dict(zip(("usinas", "mwp", "grid", "prevista", "real", "disp", "ger_meta"), v))
    return out


DIVIDIDA = "dividida pela potência"      # um nome no pacote, várias usinas no cadastro (o de-para diz que são as duas)
PARTE = "parte da usina do cadastro"     # várias partes no pacote ("X 1" a "X 5"), uma usina "X" no cadastro


def _dividir(linha, uid, mes, fracao) -> list:
    """A linha do pacote para uma das usinas em que ela se divide: a potência, a geração e a meta pela fração da
    potência; os percentuais e a irradiação iguais (o relatório não separa as usinas)."""
    out = list(linha)
    out[0], out[2] = f"{uid}-{mes}", uid
    for i in (6, 7, 8):
        v = _f(out[i])
        out[i] = "" if v is None else round(v * fracao)
    return out


def _juntar(a, b) -> list:
    """Duas linhas da mesma usina e mês (as colunas do `CAB_BASE`): soma a potência, a geração e a meta; os percentuais
    pela potência; a irradiação some (cada metade tem a sua); a sinalização, a primeira que houver."""
    out = list(a)
    ka, kb = _f(a[6]) or 0, _f(b[6]) or 0
    for i in (6, 7, 8):
        va, vb = _f(a[i]), _f(b[i])
        out[i] = "" if va is None and vb is None else round((va or 0) + (vb or 0))
    for i in range(9, 14):
        va, vb = _f(a[i]), _f(b[i])
        par = [(v, k) for v, k in ((va, ka), (vb, kb)) if v is not None and k]
        out[i] = round(sum(v * k for v, k in par) / sum(k for _, k in par), 2) if par else ""
    out[14], out[15], out[16] = "", "", a[16] or b[16]
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pacote", required=True, help="a pasta do pacote descompactado (com dados/ e a especificação)")
    ap.add_argument("--jan-base-interna", default="Athon,Axis")
    ap.add_argument("--detalhe", default="", help="um cliente: mostra cada usina e mês depois dos ajustes")
    ap.add_argument("--gravar", action="store_true")
    a = ap.parse_args()
    from dotenv import load_dotenv
    load_dotenv(os.path.join(RAIZ, ".env"))
    import requests
    from flask import Flask

    from nexus.cadastro.cifra import Cofre
    from nexus.cadastro.ligacoes import BASE_API
    from nexus.comando import relatorio_kpi as RK
    from nexus.comando import relatorios_emitidos as RE
    from nexus.dados import livros
    base_api = (os.environ.get("GRIDCO_DB_API") or BASE_API).rstrip("/")
    app = Flask("indicadores_emitidos")
    app.config["GRIDCO_DB_API"] = base_api
    app.app_context().push()
    from nexus.campo import responsaveis as R
    from nexus.campo import visao
    P = a.pacote
    espec = next((os.path.join(P, n) for n in os.listdir(P) if n.startswith("Especificacao") and n.endswith(".md")), None)
    if not espec:
        print("a especificação (.md) não está na pasta do pacote")
        return 1
    md = open(espec, encoding="utf-8").read()
    POT, REF = potencias(md), referencia(md)
    base_csv = _csv(os.path.join(P, "dados", "Base_Indicadores_Performance_2026.csv"))
    aj_csv = _csv(os.path.join(P, "dados", "ajustes_validados.csv"))
    hist = {(r["usina"], r["mes"]): _f(r["pot_mwp"]) for r in _csv(os.path.join(P, "dados", "hist_thopen.csv"))}
    pf = json.load(open(os.path.join(P, "dados", "thopen_portfolio.json"), encoding="utf-8"))
    cad = visao._Base()
    N = R.Nomes(cad)
    erros, avisos = [], []

    cli_cad = {str(c.get("cliente_id")).split(".")[0]: str(c.get("nome") or "") for c in visao._livro("cadastro_nexus", "clientes")}

    def cliente_cad(uid) -> str:
        return cli_cad.get(str((cad.por_id.get(uid) or {}).get("cliente_id")).split(".")[0], "")

    def mesmo_cliente(a_, b_) -> bool:
        x, y = _sem_acento(a_), _sem_acento(b_)
        return bool(x and y) and (x == y or x.split()[0] == y.split()[0])

    def uid_de(nome, cliente):
        """A usina do cadastro DO MESMO CLIENTE: o de-para e o nome (`Nomes`, a régua do Nexus), e, quando o nome serve a
        duas usinas ou cai na de outro cliente, só entre as usinas do cliente (o nome do cadastro, com ou sem o "1", e as
        chaves do de-para). Caso que criou a regra (03/12/2026): a "Linhares" da Axis caía na Linhares 1 da Thopen."""
        for n in (nome, nome.replace(" ", "")):
            u, como = N.usina(n)
            if u and mesmo_cliente(cliente_cad(u), cliente):
                return u, como
        alvo = {R.norm_nome(nome), R.norm_nome(nome.replace(" ", "")), R.norm_nome(nome + " 1")}
        cand = {uid for uid, u in cad.por_id.items() if mesmo_cliente(cliente_cad(uid), cliente)
                and str(u.get("excluido") or "").strip().lower() != "sim" and R.norm_nome(u.get("nome")) in alvo}
        cand |= {visao.D._id(d.get("usina_id")) for d in cad.de_para if R.norm_nome(d.get("chave_externa")) in alvo
                 and mesmo_cliente(cliente_cad(visao.D._id(d.get("usina_id"))), cliente)}
        cand.discard(None)
        if len(cand) == 1:
            return next(iter(cand)), "nome no cliente"
        # um nome no pacote, duas usinas no cadastro, e o de-para já diz que o nome é das duas (a "Primavera" da Thopen é a
        # Primavera 1 e a 2, 03/12/2026): a linha se divide pela potência; a potência confere abaixo
        do_de_para = {visao.D._id(d.get("usina_id")) for d in cad.de_para if R.norm_nome(d.get("chave_externa")) == R.norm_nome(nome)
                      and mesmo_cliente(cliente_cad(visao.D._id(d.get("usina_id"))), cliente)} - {None}
        if len(cand) > 1 and len(do_de_para) > 1 and cand <= do_de_para:
            return tuple(sorted(cand)), DIVIDIDA
        # o pacote escreve em partes a usina que o cadastro tem como uma (Ouro Branco 1 a 5 da Thopen = a Ouro Branco,
        # 03/12/2026): as partes somam como as outras juntas; a soma da potência confere abaixo
        raiz = re.sub(r" \d+$", "", R.norm_nome(nome))
        if raiz != R.norm_nome(nome):
            parte = {uid for uid, u in cad.por_id.items() if mesmo_cliente(cliente_cad(uid), cliente)
                     and str(u.get("excluido") or "").strip().lower() != "sim" and R.norm_nome(u.get("nome")) == raiz}
            if len(parte) == 1:
                return next(iter(parte)), PARTE
        return None, None

    def pot_cad(uid) -> list:
        """A potência do cadastro em kWp, a real e a contratual (a que houver): a conferência aceita qualquer das duas."""
        u = cad.por_id.get(uid) or {}
        return [p * 1000 for p in (_f(u.get("potencia_real")), _f(u.get("potencia_contratual"))) if p]

    def confere_pot(kwp, uids) -> bool:
        """A potência do pacote bate com a do cadastro (a soma das usinas) em até 3%? Sem isso o id seria chute."""
        pots = [pot_cad(u) for u in uids]
        if not kwp or not all(pots):
            return False
        somas = (sum(p[0] for p in pots), sum(p[-1] for p in pots))     # a real (ou a contratual) e a contratual (ou a real)
        return any(abs(kwp - s) <= 0.03 * s for s in somas)
    # o que a gestão tirou da conta, pelo nome (a usina não mobilizada nem está no cadastro)
    excluidas = {(x["cliente"], u.strip()) for x in aj_csv if x["campo"] == "excluir" for u in x["usinas"].split(",")}
    renomeia = [x for x in aj_csv if x["campo"] == "renomear"]

    # ── a base: 1 usina × 1 mês do relatório emitido ──
    # a usina que não liga ao cadastro entra na CONFERÊNCIA com um id provisório (acima de PROVISORIO) e não vai ao banco
    PROVISORIO = 900000
    linhas_base, nome_de_uid, uid_do_nome, sem_cadastro = {}, {}, {}, {}
    juntas: dict = {}
    divididas: dict = {}
    for r in base_csv:
        if "consolidado" in r["usina"]:
            continue
        nome = r["usina"]
        for x in renomeia:
            if x["cliente"] == r["cliente"] and nome in x["usinas"].split(",") and x["mes_ini"] <= r["mes"] <= x["mes_fim"]:
                nome = x["valor"]
        excluida = (r["cliente"], nome) in excluidas
        uid, como = uid_do_nome.get((r["cliente"], nome)) or uid_de(nome, r["cliente"])
        if not uid:
            uid, como = sem_cadastro.setdefault((r["cliente"], nome), (PROVISORIO + len(sem_cadastro) + 1, "sem cadastro"))
        uid_do_nome[(r["cliente"], nome)] = (uid, como)
        mwp = hist.get((nome, r["mes"])) if r["cliente"] == "Thopen" else POT.get(nome)
        if not mwp and not excluida:
            erros.append(f"sem a potência de {r['cliente']} · {nome} ({r['mes']}) no §2 nem na Thopen por usina")
        s = _sinal_do_texto(r["obs"] if ("ETM" in r["obs"] or "anômal" in r["obs"]) else "")
        if s is None:
            erros.append(f"sinalização que a carga não conhece: {r['obs']!r}")
            s = ""
        kwh = (lambda v: round(v * 1000) if v is not None else "")
        linha = [f"{uid}-{r['mes']}", int(r["mes"] + "01"), uid, como, r["cliente"], MODELO.get(_sem_acento(r["modelo"]), "relatorio"),
                 round(mwp * 1000) if mwp else "", kwh(_f(r["geracao_mwh"])), kwh(_f(r["geracao_meta_mwh"])),
                 *[_f(r[c]) if _f(r[c]) is not None else "" for c in ("disp_ufv", "disp_grid", "pr_ufv", "pr_meta", "pr_grid",
                                                                       "ipoa", "ipoa_meta")], s]
        if isinstance(uid, tuple):
            if not confere_pot(round(mwp * 1000) if mwp else None, uid):
                erros.append(f"{r['cliente']} · {nome} ({r['mes']}): a potência do pacote não bate com a soma das usinas {uid} do cadastro")
                continue
            pots = [pot_cad(u)[-1] for u in uid]
            for u, p in zip(uid, pots):
                linhas_base[(u, r["mes"])] = _dividir(linha, u, r["mes"], p / sum(pots))
                nome_de_uid.setdefault(u, nome)
            divididas[uid] = nome
            continue
        if nome_de_uid.get(uid, nome) != nome:
            if r["cliente"] != "Thopen":
                erros.append(f"duas usinas do pacote no mesmo usina_id {uid}: {nome_de_uid[uid]} e {nome}")
                continue
            # a Thopen escreve em duas linhas a usina que o cadastro tem como uma ("Coração 1" e "Coração 2"): somam a
            # potência, a geração e a meta; os percentuais pela potência (a regra do contrato)
            juntas.setdefault(uid, {nome_de_uid[uid]}).add(nome)
            velha = linhas_base.get((uid, r["mes"]))
            if velha:
                linha = _juntar(velha, linha)
        nome_de_uid.setdefault(uid, nome)
        linhas_base[(uid, r["mes"])] = linha
    for uid, ns in juntas.items():
        avisos.append(f"Thopen: {' e '.join(sorted(ns))} são uma usina no cadastro ({uid}): entram somadas")
    for uid in sorted({u for u, c in uid_do_nome.values() if c == PARTE}):
        for (u, m), l in sorted(linhas_base.items()):
            if u == uid and not confere_pot(_f(l[6]), (uid,)):
                erros.append(f"{l[4]} · {' + '.join(sorted(juntas.get(uid, {nome_de_uid[uid]})))} ({m}): as partes somam {l[6]} kWp "
                             f"e a usina {uid} do cadastro tem outra potência")
    for uids, nome in divididas.items():
        avisos.append(f"Thopen: {nome} são as usinas {', '.join(map(str, uids))} no cadastro: entra dividida pela potência "
                      "(os percentuais iguais nas duas)")
    for (cli, nome), (uid, _c) in sem_cadastro.items():
        if (cli, nome) not in excluidas:
            avisos.append(f"{cli} · {nome} não está no cadastro do Nexus: entra na conferência e não vai ao banco")
    # ── jan/26 da base interna (a conta do relatório do Nexus de agora) ──
    jan_clientes = {_sem_acento(c) for c in a.jan_base_interna.split(",") if c.strip()}
    precisa = {uid: nome for uid, nome in nome_de_uid.items()
               if uid < PROVISORIO and (uid, "202601") not in linhas_base
               and any(_sem_acento(l[4]) in jan_clientes for (u, _m), l in linhas_base.items() if u == uid)}
    if precisa:
        conta = RK.ler_e_montar(base_api, requests.Session(), datetime.now(BRT))
        if conta.get("recusou"):
            erros.append(f"a conta do relatório do Nexus recusou: {conta['recusou']}")
            conta = {}
        im = {}
        for x in visao._livro("bd_performance", "Info Mensal"):
            if str(x.get("Mês") or "").startswith("2026-01"):
                u = N.usina(x.get("Usina"))[0]
                if u:
                    im[u] = x
        # os dias COM GERAÇÃO de jan/26 (o pacote: 20 ou mais), do fato da geração de cada dia das BDs
        dias_ger: dict = {}
        for g in livros.ler(base_api, requests.Session(), "nexus_geracao", "fato_geracao_usina_dia"):
            try:
                uid, d = int(g.get("usina_id")), int(g.get("data_id"))
            except (TypeError, ValueError):
                continue
            e = _f(g.get("energia_medidor_kwh"))
            e = e if e is not None else _f(g.get("energia_inversores_kwh"))
            if uid in precisa and 20260101 <= d <= 20260131 and e and e > 0:
                dias_ger.setdefault(uid, set()).add(d)
        for l in conta.get("linhas") or []:
            uid = l.get("usina_id")
            if l.get("data_id_mes") != 20260101 or uid not in precisa:
                continue
            c = l.get("_conta") or {}
            nome, cli = precisa[uid], next(ll[4] for (u, _m), ll in linhas_base.items() if u == uid)
            dg = len(dias_ger.get(uid, ()))
            if dg < 20:
                avisos.append(f"jan/26 {cli} · {nome}: {dg} dias com geração (menos de 20): fica fora, como no pacote")
                continue
            pr = l.get("pr_pct")
            pr = pr if isinstance(pr, (int, float)) and 20 <= pr <= 105 else ""
            x = im.get(uid) or {}
            p50, prm = _f(x.get("P50 (MWh)")), _f(x.get("PR Previsto 1° Ano (%)"))
            linhas_base[(uid, "202601")] = [
                f"{uid}-202601", 20260101, uid, linhas_base[next(k for k in linhas_base if k[0] == uid)][3], cli, "base_interna",
                round(POT[nome] * 1000) if POT.get(nome) else "", round((c.get("ger_mwh") or 0) * 1000),
                round(p50 * c["dias"] / 31 * 1000) if p50 else "", "", "", pr, round(prm * 100, 2) if prm else "", "",
                "", "", ""]
        faltou = sorted(set(precisa) - {u for (u, m) in linhas_base if m == "202601"})
        if faltou:
            avisos.append("jan/26 sem a base interna: " + ", ".join(precisa[u] for u in faltou))
    # ── os ajustes, na ordem do pacote ──
    cofre = Cofre(os.environ.get("NEXUS_CHAVE_CADASTRO", ""))
    linhas_aj, n = [], 0
    meses = sorted({m for (_u, m) in linhas_base})

    def ajuste(cli, ids, ini, fim, campo, valor, motivo, quem, data):
        nonlocal n
        n += 1
        ctx = f"{RE.LIVRO}:{RE.ABA_AJUSTE}:{n}"
        d = re.match(r"(\d{2})/(\d{2})/(\d{4})", data or "")
        linhas_aj.append([n, cli, ids, int(ini + "01") if ini else "", int(fim + "01") if fim else "", campo, valor,
                          cofre.cifrar(json.dumps({"motivo": motivo or "", "validado_por": quem or ""},
                                                  ensure_ascii=False), ctx),
                          int(d.group(3) + d.group(2) + d.group(1)) if d else ""])
    for x in aj_csv:
        campo, valor, cli = x["campo"].strip(), x["valor"].strip(), x["cliente"].strip()
        nomes = [u.strip() for u in x["usinas"].split(",") if u.strip()]
        ids_l = []
        for nome in nomes if x["usinas"].strip() != "*" else []:
            u = (uid_do_nome.get((cli, nome)) or uid_de(nome, cli))[0]
            if isinstance(u, tuple):        # a usina dividida: o ajuste vale para as duas; energia absoluta não se divide aqui
                ids_l.extend(map(str, u))
                if campo in ("ger", "meta", "potencia"):
                    erros.append(f"o ajuste {campo} de {cli} cita {nome}, que se divide em {u}: valor absoluto não se divide")
            elif u:
                ids_l.append(str(u))
            elif campo in RE.APLICA and campo != "excluir":
                erros.append(f"o ajuste {campo} de {cli} cita a usina {nome}, que não liga ao cadastro")
        ids = "*" if x["usinas"].strip() == "*" else ",".join(ids_l)
        if campo == "flag":
            valor = _sinal_do_texto(valor)
            if valor is None:
                erros.append(f"sinalização de ajuste que a carga não conhece: {x['valor']!r}")
                valor = ""
        elif campo == "potencia":
            v = _f(valor)
            valor = round(v * 1000 if v and v <= 100 else (v or 0))
        elif campo in ("ger", "meta") and _f(valor) is not None:
            valor = round(_f(valor) * 1000)                 # MWh no pacote, kWh no livro
        elif campo == "renomear":
            valor = ids
        ajuste(cli, ids, x["mes_ini"].strip(), x["mes_fim"].strip(), campo, valor, x["motivo"], x["validado_por"], x["data"])
        if campo == "meta" and valor == "anexo_vi":
            # a Performance prevista do contrato por usina, escrita no motivo ("<usina> 80,0%"): vira um prm por usina
            for uid, nome in nome_de_uid.items():
                m = re.search(re.escape(nome) + r"\s+(\d{2}(?:,\d)?)\s*%", x["motivo"])
                if m and any(l[4] == cli for (u, _m), l in linhas_base.items() if u == uid):
                    ajuste(cli, str(uid), meses[0], "202612", "prm", float(m.group(1).replace(",", ".")), x["motivo"],
                           x["validado_por"], x["data"])
    # ── a carteira que entra como bloco (a Thopen) ──
    linhas_cart = [[f"thopen-{r['m'].replace('-', '')}", int(r["m"].replace("-", "") + "01"), "Thopen", r["n"],
                    round(r["pot"] * 1000), round(r["ger"] * 1000), round(r["metaG"] * 1000), round(r["pr"] * 100, 2),
                    round(r["prx"] * 100, 2), round(r["prm"] * 100, 2), round(r["disp"] * 100, 2)] for r in pf]
    # ── a conferência contra o §9 ──
    dic = lambda cab, ls: [dict(zip(cab, l)) for l in ls]
    aplicadas, fora = RE.aplicar(dic(RE.CAB_BASE, linhas_base.values()), dic(RE.CAB_AJUSTE, linhas_aj))
    cart = RE.carteira(dic(RE.CAB_CARTEIRA, linhas_cart), dic(RE.CAB_AJUSTE, linhas_aj))
    res = RE.resumo(aplicadas, cart)
    print(f"base: {len(linhas_base)} linhas ({sum(1 for l in linhas_base.values() if l[5] == 'base_interna')} de jan/26 da "
          f"base interna) · ajustes: {len(linhas_aj)} · carteira: {len(linhas_cart)} meses · fora do cálculo: {len(fora)} "
          f"usina-meses · sem cadastro no Nexus (só na conferência): {len(sem_cadastro)}")
    print(f"\n{'cliente':14s} {'UFVs':>9s} {'MWp':>12s} {'GRID':>12s} {'prevista':>12s} {'real':>12s} {'disp':>12s} {'ger/meta':>12s}")
    ruins = []
    for cli, ref in REF.items():
        r = res.get(RE._ch(cli))
        if not r:
            ruins.append(cli)
            print(f"{cli:14s} sem conta")
            continue
        cel = []
        for k in ("usinas", "mwp", "grid", "prevista", "real", "disp", "ger_meta"):
            v, w = r.get(k), ref.get(k)
            ok = v is not None and w is not None and abs(round(v, 1) - w) <= TOL
            if k in ("grid", "prevista", "real", "disp", "ger_meta") and not ok:
                ruins.append(f"{cli} {k}")
            cel.append(f"{'-' if v is None else round(v, 1)!s:>6}{'' if ok else '≠' + str(w):>6}")
        print(f"{cli:14s}", " ".join(cel))
    if a.detalhe:
        for (uid, mes), r in sorted(aplicadas.items(), key=lambda x: (x[0][1], x[0][0])):
            if RE._ch(r["cliente"]) == RE._ch(a.detalhe):
                print(" ", mes, uid, nome_de_uid.get(uid), {k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()
                                                          if k not in ("cliente", "ligada_por")})
        print("  fora:", sorted((u, m) for u, m in fora if any(RE._ch(l[4]) == RE._ch(a.detalhe) for (uu, _m), l in linhas_base.items() if uu == u)))
    for t in avisos:
        print("aviso:", t)
    for t in erros:
        print("ERRO:", t)
    print("\nconferência: " + ("os 12 clientes batem com o §9 (±0,1)" if not ruins else "NÃO bate: " + ", ".join(ruins)))
    if not a.gravar:
        print("ensaio: nada gravado")
        return 0 if not (erros or ruins) else 1
    if erros or ruins:
        print("não grava: há erro ou diferença acima")
        return 1
    token = os.environ.get("GRIDCO_SQL_TOKEN")
    if not token or not os.environ.get("NEXUS_CHAVE_CADASTRO"):
        print("sem GRIDCO_SQL_TOKEN ou NEXUS_CHAVE_CADASTRO no .env: não grava")
        return 1
    # ao banco só vai a usina do cadastro: a provisória sai da base e dos ajustes
    base_ok = [l for l in linhas_base.values() if l[2] < PROVISORIO]
    for l in linhas_aj:
        if l[2] != "*":
            l[2] = ",".join(x for x in str(l[2]).split(",") if x and int(x) < PROVISORIO)
        if l[5] == "renomear":
            l[6] = l[2]
    agora = datetime.now(BRT).isoformat(timespec="seconds")
    atu = [[agora, len(base_ok), len(linhas_aj), len(linhas_cart), "os 12 clientes batem com o §9 (±0,1)", RE.COMO_LER]]
    print(livros.publicar(RE.LIVRO, RE.NOME_LIVRO, {
        RE.ABA_BASE: (RE.CAB_BASE, sorted(base_ok, key=lambda l: (l[1], l[2]))),
        RE.ABA_AJUSTE: (RE.CAB_AJUSTE, linhas_aj), RE.ABA_CARTEIRA: (RE.CAB_CARTEIRA, linhas_cart),
        "atualizacao": (RE.CAB_ATUALIZACAO, atu)}, base=base_api, token=token, sessao=requests.Session()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
