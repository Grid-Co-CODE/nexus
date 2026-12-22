"""Almoxarifado (Usinas 360°, 21/12/2026): o inventário e as peças das usinas de um supervisor, só leitura.

Pedido do PCM (21/12/2026, com o mockup de 18/12): o Supervisor de Contrato e o Supervisor de Campo querem ver, das usinas
DELES, se o inventário do mês foi feito e o que tem guardado, sem abrir o Almoxarifado do PCM (que é do PCM e edita). Aqui
nada se edita: mínimo, máximo, cadastro e saldo quem muda é o PCM, no Almoxarifado dele.

De onde vem cada número (nenhuma conta nova; a tela só recorta):
- a auditoria: `pcm/inventario/andamento.py`, a conta ÚNICA do PCM (se cada tela contasse do seu jeito, o número do
  supervisor não bateria com o do PCM). Leitura recusada (`fato_inventario.Recusada`) vira a frase do erro, nunca número
  pela metade;
- as peças: `pcm/almoxarifado.montar()`, a mesma conta guardada da tela do PCM (com os mesmos rótulos de situação);
- de quem é a usina: o cadastro (`gestor_contrato_id` = Supervisor de Contrato, `responsavel_om_id` = Supervisor de Campo
  / Responsável O&M, `tecnico_om_id` = o técnico). "Minhas usinas" = as usinas em que a pessoa logada é uma das duas
  primeiras. A pessoa logada sai como no resto do Campo (`_responsavel_do_login`): o papel do login do Fracttal e, sem ele,
  `visao.pessoa_do_login`.

As três abas são um funil (22/12/2026, Levi: "uma visão macro ali no início, uma visão geral, e aí depois vai afunilando"):
Visão geral (por cliente ou por supervisor) → Auditorias (as usinas) → Peças. Clicar no nome desce um degrau já filtrado.

O filtro (22/12/2026, Levi: "tem um filtro em cima e mais dois filtros dentro da tabela? padronize"): a barra do Almoxarifado do
PCM (`pcm/_almox_filtro.html`), a mesma nas três abas. Filtra na página, e os números seguem o filtro (`filtrar` aqui, para a
página já chegar certa, e o `campo-almoxarifado.js` a cada escolha).

Quem vê o quê: o administrador e o setor PCM, todas as usinas, com os filtros "Supervisor de contrato" e "Supervisor de campo"
(quem deles também é supervisor já abre no próprio nome, e pode limpar); a Supervisão de Campo, o Responsável UFV e o Supervisor
de Contrato, só as deles (sem nenhuma: o estado vazio). Outro setor, 403 com a regra, a não ser que a pessoa seja dona de alguma
usina no cadastro. O cliente, nunca.

As contas puras ficam aqui em cima, sem Flask (os testes as chamam direto); a rota está no fim."""
from __future__ import annotations

from datetime import datetime, timezone

from flask import current_app, render_template, request, session

from ...auth import setor_telas
from ...cadastro import setor_ids as SID
from ...campo import visao
from ...dados.dominios import norm
from . import TORRE, bp
from .papel import papel_da_sessao

TELA = "almoxarifado"
TODAS_AS_USINAS = (SID.PCM,)                                   # o setor que vê a carteira de todos
SETORES_DA_TELA = (SID.PCM, SID.SUPERVISAO_CAMPO, SID.RESPONSAVEL_UFV, SID.SUPERVISOR_CONTRATO)
REGRA = "O Almoxarifado é dos supervisores (de Campo, de Contrato e Responsável UFV), do PCM e dos administradores."
VAZIO = "Nenhuma usina no seu nome no Registro mestre."
CHAVE = ("campo_almox_supervisor",)
ABAS = ("geral", "auditorias", "pecas")
# os dois papéis de quem abre a tela: a chave do filtro, a coluna do dono no cadastro e o nome na tela
PAPEIS = {"contrato": ("gestor", "Supervisor de contrato"), "campo": ("responsavel", "Supervisor de campo")}
SEM_USINA = "Sem usina no cadastro"

# a mesma ordem do andamento (da pior para a melhor), e a de fora da conta por último
_ORDEM_SIT = {"nunca": 0, "refazer": 1, "andamento": 2, "auditada": 3, "fora": 9}
# as situações da peça com o mesmo rótulo da tela do PCM (`templates/pcm/_almox_pecas.html`)
ROTULO_PECA = {"abaixo": "abaixo do mínimo", "no_limite": "no limite", "saldo_unitario": "saldo unitário",
               "sem_minimo": "sem mínimo", "zerada": "sem mínimo", "nao_informado": "saldo não informado", "ok": "em dia"}
_ORDEM_PECA = {"abaixo": 0, "no_limite": 1, "saldo_unitario": 2, "sem_minimo": 3, "zerada": 3, "ok": 4, "nao_informado": 5}


def _agora() -> datetime:
    return datetime.now(timezone.utc)


# ── as contas puras ──────────────────────────────────────────────────────────────────────────────────────────────────

def carteira(donos: dict, pid) -> set:
    """As usinas em que `pid` é o Supervisor de Contrato ou o Supervisor de Campo. `donos`: {usina_id: {"gestor",
    "responsavel", "tecnico"}} (os IDs do cadastro)."""
    if not pid:
        return set()
    return {uid for uid, d in donos.items() if pid in (d.get("gestor"), d.get("responsavel"))}


def papeis_de(donos: dict, pid) -> dict:
    """{"contrato": n, "campo": n}: em quantas usinas `pid` tem cada papel (só os que tem)."""
    n = {k: sum(1 for d in donos.values() if pid and d.get(col) == pid) for k, (col, _nome) in PAPEIS.items()}
    return {k: v for k, v in n.items() if v}


def nome_do(donos: dict, nomes: dict, uid, papel: str) -> str:
    pid = (donos.get(uid) or {}).get(PAPEIS[papel][0])
    return (nomes.get(pid) or f"Pessoa {pid}") if pid else ""


def supervisores(donos: dict, nomes: dict, papel: str, ids: set | None = None) -> list[str]:
    """Os nomes do filtro de um papel, nas usinas de `ids` (None = todas). O nome que serve a duas pessoas junta as duas."""
    return sorted({nome_do(donos, nomes, u, papel) for u in donos if ids is None or u in ids} - {""}, key=norm)


def pecas_por_usina(linhas: list[dict]) -> dict:
    """{usina_id: {"pecas", "abaixo", "avariadas"}} das linhas peça × almoxarifado do PCM: as peças com saldo, as abaixo
    do mínimo e as avariadas guardadas (com saldo), a mesma definição da aba Avariadas do PCM."""
    out: dict = {}
    for x in linhas:
        uid = x.get("usina_id")
        if not uid:
            continue
        o = out.setdefault(uid, {"pecas": 0, "abaixo": 0, "avariadas": 0})
        com_saldo = (x.get("saldo") or 0) > 0
        o["pecas"] += com_saldo
        o["abaixo"] += x.get("situacao") == "abaixo"
        o["avariadas"] += bool(x.get("avariada")) and com_saldo
    return out


def contas_das_pecas(linhas: list[dict]) -> dict:
    """Os números da aba Peças: as linhas peça × almoxarifado com saldo, as abaixo do mínimo, as avariadas guardadas e as
    usinas que aparecem."""
    return {"com_saldo": sum(1 for x in linhas if (x.get("saldo") or 0) > 0),
            "abaixo": sum(1 for x in linhas if x.get("situacao") == "abaixo"),
            "avariadas": sum(1 for x in linhas if x.get("avariada") and (x.get("saldo") or 0) > 0),
            "usinas": len({x.get("usina_id") for x in linhas if x.get("usina_id")})}


def linhas_de_pecas(linhas: list[dict], ids: set | None) -> list[dict]:
    """As linhas da tabela das Peças: as das usinas de `ids` (None = todas, as sem usina também) com saldo ou abaixo do
    mínimo (a zerada sem mínimo é ruído para o supervisor: o PCM a vê na tela dele), da usina, pela gravidade e pelo
    código."""
    out = [dict(x, rotulo=ROTULO_PECA.get(x.get("situacao"), "em dia"))
           for x in linhas if (ids is None or x.get("usina_id") in ids)
           and ((x.get("saldo") or 0) > 0 or x.get("situacao") == "abaixo")]
    return sorted(out, key=lambda x: (str(x.get("usina") or "~").lower(), _ORDEM_PECA.get(x.get("situacao"), 9),
                                      str(x.get("codigo") or "")))


def recontagens_das_usinas(pedidos: list[dict], linhas: list[dict], agora: datetime) -> list[dict]:
    """Os pedidos de recontagem que esperam o técnico nas usinas de `linhas` (o almoxarifado do pedido leva à usina):
    `[{"usina", "usina_id", "o_que", "pedida", "dias"}]`, o mais velho primeiro (a ordem da `pedidos_de_recontagem`)."""
    from ...pcm.inventario.andamento import BRT
    from ...pcm.inventario.estoque import instante
    usina_do_almox = {str(a["id"]): l for l in linhas for a in l.get("almoxarifados") or ()}
    out = []
    for p in pedidos:
        l = usina_do_almox.get(str(p.get("id_almox")))
        if not l:
            continue
        try:
            q = instante(p.get("quando"))
        except (ValueError, TypeError):
            continue
        o_que = f"a peça {p['codigo']}" if p.get("tipo") == "peca" and p.get("codigo") else \
            "uma peça" if p.get("tipo") == "peca" else "o inventário inteiro"
        out.append({"usina": l["nome"], "usina_id": l["id"], "o_que": o_que,
                    "pedida": q.astimezone(BRT).strftime("%d/%m/%Y"), "dias": max((agora - q).days, 0)})
    return out


def cobranca(linha: dict, mes: str, recontagens: list[dict]) -> str:
    """A mensagem pronta do "Copiar cobrança" (sem telefone nem WhatsApp: a pessoa cola onde quiser). Vazia na usina que
    não pede cobrança (auditada sem recontagem, em andamento, fora da conta)."""
    nome, sit = linha["nome"], linha["situacao"]
    fim = " Fazer pelo App de Campo, em Inventário."
    if linha.get("recontagem") or any(r["usina_id"] == linha["id"] for r in recontagens):
        quais = [r["o_que"] for r in recontagens if r["usina_id"] == linha["id"]]
        return f"{nome}: o PCM pediu para recontar {' e '.join(quais) if quais else 'o inventário'}." + fim
    if sit == "nunca":
        return f"{nome}: o inventário do almoxarifado nunca foi feito." + fim
    if sit == "refazer":
        ultima = f" (a última contagem é de {linha['ultima']})" if linha.get("ultima") else ""
        return f"{nome}: o inventário de {mes} ainda não foi feito{ultima}." + fim
    return ""


def por_tecnico(linhas: list[dict]) -> list[dict]:
    """O cartão "Por técnico": `[{"nome", "auditadas", "usinas"}]` das usinas que contam (a de fora não entra), a pior
    proporção primeiro; a usina sem técnico no cadastro vai num grupo dela, no fim."""
    g: dict = {}
    for l in linhas:
        if l["situacao"] == "fora":
            continue
        o = g.setdefault(l["tec_id"], {"nome": l["tec_nome"], "auditadas": 0, "usinas": 0, "sem": l["tec_id"] is None})
        o["usinas"] += 1
        o["auditadas"] += l["situacao"] == "auditada"
    return sorted(g.values(), key=lambda o: (o["sem"], o["auditadas"] / o["usinas"], norm(o["nome"])))


def filtrar(args, linhas: list[dict], tabela: list[dict], sups: dict[str, list[str]]) -> dict:
    """A barra da tela (a do PCM, mais os supervisores de `sups`: {papel: nomes}) e o que ela esconde: marca em cada linha das
    Auditorias e das Peças `fora_do_filtro` (o cliente, a usina e os supervisores) e `oculta` (e o número clicado). A busca só o
    navegador aplica."""
    from ...pcm import almox_filtro as FL
    f = FL.barra(args, linhas, tabela)
    f["sups"] = []
    for papel, nomes in sups.items():
        v = " ".join(str(args.get(papel) or "").split())[:FL.MAX]
        f["sups"].append({"chave": papel, "rotulo": PAPEIS[papel][1], "valor": v,
                          "opcoes": nomes + [v] * (bool(v) and v not in nomes)})
    f["situacao"], f["busca"] = (str(args.get(k) or "").strip()[:FL.MAX] for k in ("situacao", "busca"))
    f["leva"] = {"cliente": f["cliente"], "usina": f["usina"], **{s["chave"]: s["valor"] for s in f["sups"]}}
    for x in (*linhas, *tabela):
        x["fora_do_filtro"] = not FL.passa(x, f) or any(s["valor"] and x["f_" + s["chave"]] != s["valor"] for s in f["sups"])
        x["oculta"] = x["fora_do_filtro"] or (bool(f["situacao"]) and f["situacao"] not in x["f_sit"])
    return f


def _somar(partes: list[dict]) -> dict:
    """Os números de um grupo da Visão geral: a mesma conta das outras abas (a usina de fora não entra no % do mês)."""
    contam = [p["sit"] for p in partes if p["sit"] not in ("", "fora")]
    ok = contam.count("auditada")
    return {"usinas": len(contam), "auditada": ok, "nunca": contam.count("nunca"),
            "pct": round(100 * ok / len(contam)) if contam else None,
            "abaixo": sum(p["abaixo"] for p in partes), "avariadas": sum(p["avariadas"] for p in partes)}


def visao_geral(linhas: list[dict], tabela: list[dict], por: str) -> dict:
    """A Visão geral: `{"total", "grupos"}`, com um grupo por cliente (ou por supervisor de `por`), o de mais usinas por auditar
    primeiro. Cada grupo traz as usinas dele (`partes`), que o navegador soma de novo a cada filtro. As linhas já vêm marcadas
    pelo `filtrar`. A peça num almoxarifado sem usina no cadastro tem o grupo dela: sem ele, a soma dos grupos não fecharia com
    o número da aba Peças."""
    chave = "f_" + por
    partes: dict = {}
    for l in linhas:
        partes[l["id"]] = dict({k: l[k] for k in ("f_cliente", "f_usina", "f_contrato", "f_campo", "fora_do_filtro")},
                               sit=l["situacao"], abaixo=0, avariadas=0, grupo=l[chave] or "Sem nome no cadastro")
    for x in tabela:
        uid = x.get("usina_id")
        p = partes.setdefault(uid or ("almox", x.get("id_almox")), dict(
            {k: x[k] for k in ("f_cliente", "f_usina", "f_contrato", "f_campo", "fora_do_filtro")}, sit="", abaixo=0,
            avariadas=0, grupo=(x[chave] or "Sem nome no cadastro") if uid else SEM_USINA))
        p["abaixo"] += "abaixo" in x["f_sit"]
        p["avariadas"] += "avariada" in x["f_sit"]
    grupos: dict = {}
    for p in partes.values():
        grupos.setdefault((p["grupo"], p[chave]), []).append(p)
    out = [dict(_somar([p for p in ps if not p["fora_do_filtro"]]), nome=nome, valor=valor, partes=ps, tudo=_somar(ps),
                oculta=all(p["fora_do_filtro"] for p in ps)) for (nome, valor), ps in grupos.items()]
    out.sort(key=lambda g: (not g["valor"], g["tudo"]["auditada"] - g["tudo"]["usinas"], -g["tudo"]["abaixo"], norm(g["nome"])))
    return {"grupos": out, "total": _somar([p for p in partes.values() if not p["fora_do_filtro"]]), "por": por}


def montar_pagina(and_: dict, pecas: dict | None, donos: dict, nomes: dict, ids: set | None, agora: datetime,
                  args=None, sups: dict[str, list[str]] | None = None, por: str = "cliente") -> dict:
    """Tudo o que a página mostra, das leituras prontas. `and_`: o `andamento.montar` (ou `{"erro"}`); `pecas`: o
    `almoxarifado.montar().dados` (None ou sem `estado == "ok"` = não lido); `ids`: as usinas da pessoa (None = todas);
    `args`: o filtro do endereço; `sups`: os filtros de supervisor da barra (`{papel: nomes}`); `por`: por quem a Visão geral
    agrupa. As linhas vêm todas, com as que o filtro esconde marcadas; os números são só das que passam."""
    from ...pcm.inventario import andamento
    args = args or {}

    def donos_da(uid) -> dict:
        return {"f_" + papel: nome_do(donos, nomes, uid, papel) for papel in PAPEIS}
    pecas_ok = bool(pecas) and pecas.get("estado") == "ok"
    linhas_p = ((pecas or {}).get("linhas") or []) if pecas_ok else []
    # o saldo é o do último ciclo do App: a tela diz de quando é, e repassa o aviso do PCM (a varredura parada, a reserva)
    out: dict = {"saldo_de": ((pecas or {}).get("ciclo") or {}).get("fim", "") if pecas_ok else "",
                 "saldo_aviso": (pecas or {}).get("aviso") or "" if pecas_ok else "",
                 "pecas_ok": pecas_ok, "pecas_aviso": "" if pecas_ok else
                 ((pecas or {}).get("aviso") or "O saldo das peças não foi lido agora: tente de novo em instantes.")}
    p_usina = pecas_por_usina(linhas_p)
    tabela = []
    for x in linhas_de_pecas(linhas_p, ids):
        com_saldo = (x.get("saldo") or 0) > 0
        tabela.append(dict(x, f_cliente=x.get("cliente") or "", f_usina=x.get("usina") or "",
                           **donos_da(x.get("usina_id")), busca=norm(f"{x.get('codigo')} {x.get('nome')}"),
                           f_sit=[k for k, sim in (("saldo", com_saldo), ("abaixo", x.get("situacao") == "abaixo"),
                                                   ("avariada", x.get("avariada") and com_saldo)) if sim]))
    if and_.get("erro"):
        f = filtrar(args, [], tabela, sups or {})
        out.update(and_erro=and_["erro"], linhas=[], contas=None, meses=[], recontagens=[], tecnicos=[], mes="", geral=None)
    else:
        todas = and_.get("linhas") or []
        linhas = [l for l in todas if ids is None or l["id"] in ids]
        rec = recontagens_das_usinas(and_.get("recontagens") or [], linhas, agora)
        mes = and_.get("mes") or ""
        out_linhas = []
        for l in sorted(linhas, key=lambda x: (_ORDEM_SIT.get(x["situacao"], 5), str(x["nome"]).lower())):
            tec = (donos.get(l["id"]) or {}).get("tecnico")
            pu = p_usina.get(l["id"]) if pecas_ok else None
            tec_nome = (nomes.get(tec) or f"Pessoa {tec}") if tec else ""
            out_linhas.append(dict(l, tecnico=tec_nome, tec_id=tec, tec_nome=tec_nome or "Sem técnico no cadastro",
                                   f_cliente=l["cliente"], f_usina=l["nome"], **donos_da(l["id"]),
                                   f_sit=[l["situacao"]], busca=norm(f"{l['nome']} {l['cliente']} {tec_nome}"),
                                   meses="|".join(m["ids"].get(l["id"], andamento.FORA) for m in and_.get("meses") or []),
                                   rotulo=("Auditada (recontagem pedida)" if l.get("recontagem") and
                                           l["situacao"] == "auditada" else l["rotulo"]),
                                   pecas=pu or ({"pecas": 0, "abaixo": 0, "avariadas": 0} if pecas_ok else None),
                                   cobranca=cobranca(l, mes, rec)))
        f = filtrar(args, out_linhas, tabela, sups or {})
        ficam = [l for l in out_linhas if not l["fora_do_filtro"]]
        so = {l["id"] for l in ficam}
        out.update(and_erro="", linhas=out_linhas, contas=andamento.contas(ficam), mes=mes,
                   geral=visao_geral(out_linhas, tabela, por),
                   recontagens=[dict(r, oculta=r["usina_id"] not in so) for r in rec],
                   meses=[{"rotulo": m["rotulo"], "pct": andamento.pct_do_mes(m["ids"], so=so)}
                          for m in and_.get("meses") or []],
                   tecnicos=por_tecnico(ficam))
    out.update(f=f, pecas=tabela, pecas_contas=contas_das_pecas([x for x in tabela if not x["fora_do_filtro"]]))
    return out


# ── as leituras (cada uma guardada 5 min pela `visao._ler`, como as outras telas do Campo) ──────────────────────────────

def ler_andamento(cfg) -> dict:
    """O andamento do inventário do PCM, ou `{"erro": frase}`: a MESMA cópia do Andamento do PCM (`andamento.lido`). Até
    22/12/2026 esta tela fazia a conta dela, com outra cópia: uma gravação entre as duas leituras fazia os números divergirem, e
    a falha de um instante ficava guardada como leitura boa por cima da cópia que prestava."""
    from ...pcm.inventario import andamento
    d, erro = andamento.lido(cfg)
    return {"erro": erro} if d is None else d


def ler_pecas() -> dict | None:
    from ...pcm import almoxarifado
    try:
        g = almoxarifado.montar()
    except Exception:           # noqa: BLE001 — sem as peças, a aba diz; a auditoria segue
        return None
    return None if g.erro else g.dados


def ler_cadastro() -> dict:
    """{"donos": {usina_id: {"gestor", "responsavel", "tecnico"}}, "nomes": {pessoa_id: nome curto}}: os nomes decifrados
    na memória (nunca em arquivo), uma vez por cópia."""
    def calcular():
        from ...dados import fatos as D
        b = visao._Base()
        donos = {}
        for uid, u in b.por_id.items():
            if str(u.get("excluido") or "").strip().lower() == "sim":
                continue                # a usina que saiu do cadastro não é de ninguém
            d = {"gestor": D._id(u.get("gestor_contrato_id")), "responsavel": D._id(u.get("responsavel_om_id")),
                 "tecnico": D._id(u.get("tecnico_om_id"))}
            if any(d.values()):
                donos[uid] = d
        pessoas = {p for d in donos.values() for p in d.values() if p}
        nomes = dict(b.nomes(pessoas)) if pessoas else {}
        return {"donos": donos, "nomes": {p: nomes[p] for p in pessoas if nomes.get(p)}}
    g = visao._ler(CHAVE + ("cadastro",), calcular)
    return {"donos": {}, "nomes": {}, "erro": g.erro} if g.erro else g.dados


def pessoa_logada() -> int | None:
    """O `pessoa_id` de quem entrou, como no resto do Campo (`_responsavel_do_login`): o papel do login do Fracttal e, sem
    ele, `visao.pessoa_do_login` (o e-mail da ficha; sem ele, o nome de UMA pessoa). Guardado na sessão depois do 1º."""
    if "amx_pessoa_id" in session:
        return session["amx_pessoa_id"] or None
    pid = papel_da_sessao().get("pessoa_id")
    if not pid:
        u = session.get("usuario") or {}
        try:
            pid = visao.pessoa_do_login(u.get("email", ""), u.get("nome", "")) if u.get("email") else None
        except Exception:       # noqa: BLE001 — sem o cadastro agora: ninguém, sem guardar (a próxima abertura tenta de novo)
            return None
    session["amx_pessoa_id"] = pid or 0
    return pid or None


def _e_cliente() -> bool:
    return session.get("via") == "cliente" or setor_telas.em_modo_cliente()


def quem_ve(setor_id, admin: bool, pid, donos: dict) -> dict:
    """{"pode", "todas", "ids"}: o administrador e o PCM veem todas; os setores da tela e quem é dono de usina, as dele; o
    resto, nada. `setor_id` None = o setor não se sabe (o portão por setor desligado): vale a carteira."""
    minhas = carteira(donos, pid)
    if admin or setor_id in TODAS_AS_USINAS:
        return {"pode": True, "todas": True, "ids": None, "minhas": minhas}
    if setor_id is None or setor_id in SETORES_DA_TELA or minhas:
        return {"pode": True, "todas": False, "ids": minhas, "minhas": minhas}
    return {"pode": False, "todas": False, "ids": set(), "minhas": minhas}


def filtros_de(q: dict, papeis: dict) -> tuple[str, ...]:
    """Os filtros de supervisor de quem abriu: quem vê todas tem os dois; o supervisor de contrato escolhe entre os de campo das
    usinas dele; o de campo não precisa de nenhum (a tela já é só dele)."""
    return tuple(PAPEIS) if q["todas"] else ("campo",) if "contrato" in papeis else ()


def ja_filtrado(args, q: dict, papeis: dict, nome: str) -> dict:
    """O endereço com o filtro de quem abriu (22/12/2026, Levi: "se algum deles for abrir essa página, já vai ficar filtrado para
    eles"): quem vê todas e também é supervisor começa no próprio nome, no papel em que tem mais usinas. Só quando o endereço não
    diz nada dos supervisores: o link de outra aba leva a escolha dele, mesmo vazia (a pessoa limpou)."""
    args = {k: v for k, v in args.items()}
    if q["todas"] and papeis and nome and not any(k in args for k in (*PAPEIS, "cliente", "usina")):
        args[max(papeis, key=papeis.get)] = nome
    return args


# ── a rota ────────────────────────────────────────────────────────────────────────────────────────────────────────────

@bp.route("/almoxarifado")
def almoxarifado():
    cfg = current_app.config
    tela = TORRE.tela(TELA)
    if _e_cliente():
        return render_template("campo/almox_supervisor.html", tela=tela, pode=False, regra=REGRA), 403
    cad = ler_cadastro()
    setor = (setor_telas.acesso() or {}).get("setor") or {}
    pid = pessoa_logada()
    q = quem_ve(setor.get("id"), bool(session.get("admin")), pid, cad["donos"])
    if not q["pode"]:
        return render_template("campo/almox_supervisor.html", tela=tela, pode=False, regra=REGRA), 403
    ids, papeis = q["ids"], papeis_de(cad["donos"], pid)
    sups = {p: supervisores(cad["donos"], cad["nomes"], p, ids) for p in filtros_de(q, papeis)}
    aba = request.args.get("aba") if request.args.get("aba") in ABAS else ABAS[0]
    por = request.args.get("por") if request.args.get("por") in sups else "cliente"
    if ids is not None and not ids:
        d = {"vazio": True}
    else:
        d = dict(montar_pagina(ler_andamento(cfg), ler_pecas(), cad["donos"], cad["nomes"], ids, _agora(),
                               ja_filtrado(request.args, q, papeis, cad["nomes"].get(pid, "")), sups, por), vazio=False)
    r = current_app.make_response(render_template(
        "campo/almox_supervisor.html", tela=tela, pode=True, regra=REGRA, d=d, aba=aba, papeis_nome=PAPEIS,
        minhas=None if q["todas"] else papeis,
        cadastro_erro=cad.get("erro", ""), vazio_frase=VAZIO))
    r.headers["Cache-Control"] = "no-store"
    return r
