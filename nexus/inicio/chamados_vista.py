"""O Início do setor Chamados: do quadro de Garantias ao que o bloco desenha (12/12/2026). PURO: sem rede, sem banco, sem
o clone do OS Creator. Quem lê o quadro é `nexus/inicio/chamados.py`.

Levi, 12/12/2026: "já começa a montar o de chamados [...] eu quero que siga esse mesmo padrão visual"; e, antes de
descansar: "Monta tudo, deixa pronto. E aí, se eu quiser mudar alguma coisa, eu mudo".

Aqui NÃO há conta nova: cada número é uma contagem dos cartões do quadro Acompanhamento de chamados (Chamados ›
Garantias) pelos campos que o próprio cartão já traz (`acomp_web.cartao`): a coluna (Chegaram, Ticket aberto,
Finalizados), o status e o status geral, os dias desde a chegada, os dias sem atualização e o aviso laranja de 5 dias
(`parada`). O Início e a tela não podem divergir: o que muda a regra lá muda aqui sozinho.

O cartão guardado é ENXUTO (`enxuto`): só o que o bloco usa. O responsável, quem criou, o supervisor da usina, o
ticket e a nota ficam de fora de propósito: nome de pessoa não mora na cópia do Início nem aparece no bloco.
"""
from __future__ import annotations

from datetime import date, timedelta

from .kit import barras_deitadas, curto, mil, pl

U_GARANTIAS = "/t/chamados/garantias"
# a tela de um chamado dentro da moldura de Garantias (`ponte._endereco_do_os` só aceita `/os/...`)
U_CHAMADO = "/t/chamados/garantias?abrir=/os/chamados/acompanhamento/"
U_DEMANDAS = "/t/comando/caixa-de-entrada?dem=setor"

# o status geral do quadro (`acomp_web.STATUS_GERAL`) na ordem do bloco e como o bloco o chama; "" = sem status (ou o
# status antigo da planilha, fora da lista da analista, que o quadro também deixa sem status geral)
ORDEM_GERAL = ("Fabricante", "Grid", "Cliente", "Standby", "")
ROT_GERAL = {"Fabricante": "Com o fabricante", "Grid": "Com a Grid", "Cliente": "Com o cliente", "Standby": "Em standby",
             "": "Sem status"}
# a classe de cor de cada um na barra por fabricante (as cores no `inicio-chamados.css`, pelos tokens)
CLS_GERAL = {"Fabricante": "fab", "Grid": "grid", "Cliente": "cli", "Standby": "sb", "": "sem"}
ESPERA_SUPERVISOR = "Aguardando retorno do Supervisor"
# as faixas são só o desenho dos dias que o cartão já traz. A idade que pede ação é a de mais de 90 dias (a decisão mais
# conservadora do esboço); a de sem atualização começa na régua do quadro (5 dias, `acomp_web.DIAS_PARADA`)
FAIXAS_IDADE = (("até 30 dias", 0, 30), ("31 a 60", 31, 60), ("61 a 90", 61, 90), ("91 a 180", 91, 180),
                ("mais de 180", 181, None))
IDADE_QUE_PEDE = 90
FAIXAS_PARADA = (("5 a 7 dias", 0, 7), ("8 a 15 dias", 8, 15), ("16 a 30 dias", 16, 30), ("mais de 30 dias", 31, None))
SEMANAS = 12
PRIMEIRAS = 8
ROT_GRUPO = {"tracker": "tracker", "inversor": "inversor", "outro": "outros"}
CAMPOS = ("folio", "col", "status_id", "usina", "cliente", "marca", "tipo", "dias", "dias_sem", "dias_fim", "parada",
          "status_ch", "geral")


def enxuto(c: dict, grupo: str = "outro", tem_local: bool = False) -> dict:
    """O cartão do quadro só com o que o bloco usa, mais o grupo do equipamento (`acomp_local.grupo`) e se o local da
    falha já foi escolhido na tela. Sem pessoa, sem ticket e sem nota."""
    x = {k: c.get(k) for k in CAMPOS}
    x.update(folio=str(c.get("folio") or ""), grupo=grupo if grupo in ROT_GRUPO else "outro", tem_local=bool(tem_local))
    return x


def _n(v) -> int:
    return int(v) if isinstance(v, (int, float)) else 0


def _na_faixa(v: int, de: int, ate) -> bool:
    return v >= de and (ate is None or v <= ate)


def _dias_txt(n) -> str:
    return "" if n is None else ("hoje" if n == 0 else f"{n} dia{pl(n)}")


def _linha(c: dict) -> dict:
    """A linha de um chamado nas tabelas: a OS abre o chamado na tela de Garantias."""
    return {"os": c["folio"], "url": U_CHAMADO + c["folio"], "usina": c.get("usina") or "", "cliente": c.get("cliente") or "",
            "fab": c.get("marca") or "", "tipo": curto(str(c.get("tipo") or ""), 22), "status": c.get("status_ch") or "",
            "dias": _dias_txt(c.get("dias")), "dias_sem": _dias_txt(c.get("dias_sem"))}


def _colunas(itens, w: int = 560, h: int = 88) -> dict | None:
    """Uma coluna por item, com o valor em cima: [(rótulo, valor, sinal, dica)] na escala do maior."""
    itens = list(itens)
    if not itens:
        return None
    topo = 16
    mx = max(v for _, v, _, _ in itens) or 1
    lw = w / len(itens)
    cols = []
    for i, (rot, v, sinal, dica) in enumerate(itens):
        a = max(v / mx * h, 1.5)
        cols.append({"x": round(i * lw + lw * .22, 1), "l": round(lw * .56, 1), "cx": round(i * lw + lw / 2, 1),
                     "y": round(topo + h - a, 1), "a": round(a, 1), "v": mil(v), "nome": rot, "sinal": sinal, "dica": dica})
    return {"w": w, "h": h, "topo": topo, "cols": cols}


def _fluxo(abertos: list, finalizados: list, hoje: date) -> dict:
    """Abriram × finalizaram por semana (a segunda-feira), nas últimas `SEMANAS`: o dia sai dos dias do cartão (a chegada
    e o fim). Doze semanas cabem nos 90 dias dos Finalizados do quadro: nenhum chamado da janela fica de fora."""
    seg = hoje - timedelta(days=hoje.weekday())
    inicio = [seg - timedelta(weeks=SEMANAS - 1 - i) for i in range(SEMANAS)]
    abr, fin = [0] * SEMANAS, [0] * SEMANAS

    def semana(dias) -> int | None:
        if dias is None:
            return None
        d = hoje - timedelta(days=_n(dias))
        i = (d - inicio[0]).days // 7
        return i if d >= inicio[0] and 0 <= i < SEMANAS else None
    for c in abertos + finalizados:
        i = semana(c.get("dias"))
        if i is not None:
            abr[i] += 1
    for c in finalizados:
        i = semana(c.get("dias_fim"))
        if i is not None:
            fin[i] += 1
    w, h, folga = 520, 84, 14
    mx = max(abr + fin) or 1
    lw = w / SEMANAS
    barras = []
    for i in range(SEMANAS):
        x, l = i * lw + lw * .16, lw * .31
        ha, hf = max(abr[i] / mx * h, .8), max(fin[i] / mx * h, .8)
        dia = inicio[i].strftime("%d/%m")
        barras.append({"x": round(x, 1), "x2": round(x + l + 2, 1), "l": round(l, 1), "cx": round(x + l + 1, 1),
                       "ya": round(folga + h - ha, 1), "ha": round(ha, 1), "yf": round(folga + h - hf, 1),
                       "hf": round(hf, 1), "dia": dia,
                       "dica": f"Semana de {dia}: {abr[i]} abriram, {fin[i]} finalizado{pl(fin[i])}"})
    return {"w": w, "h": h, "folga": folga, "barras": barras, "abr": abr, "fin": fin}


def do_quadro(p: dict, hoje: date) -> dict:
    """As contas do bloco sobre a leitura guardada do quadro (`chamados._quadro`): `p["cartoes"]` (os enxutos das três
    colunas), `p["n"]` e `p["mais_7"]` (os números do alto do quadro, como a tela os mostra) e `p["obs_lidas"]`."""
    cart = p.get("cartoes") or []
    ab = [c for c in cart if c.get("col") in ("chegou", "ticket")]
    fim = [c for c in cart if c.get("col") == "fim"]
    n = p.get("n") or {}
    abertos = _n(n.get("chegou")) + _n(n.get("ticket"))
    usinas = {(c.get("usina") or "", c.get("cliente") or "") for c in ab if c.get("usina")}
    obs = bool(p.get("obs_lidas"))
    velho = lambda c: _n(c.get("dias")) > IDADE_QUE_PEDE          # noqa: E731

    # com quem está: o status geral do quadro
    por_geral = {g: sum(1 for c in ab if (c.get("geral") or "") == g) for g in ORDEM_GERAL}
    por_status: dict[str, list] = {}
    for c in ab:
        por_status.setdefault(c.get("status_ch") or "", []).append(c)
    status = sorted(({"status": s or "Sem status", "geral": ROT_GERAL.get(l[0].get("geral") or "", "Sem status"),
                      "n": len(l), "paradas": sum(1 for c in l if c.get("parada")),
                      "mais_antigo": _dias_txt(max((_n(c.get("dias")) for c in l), default=None))}
                     for s, l in por_status.items()), key=lambda x: (-x["n"], x["status"]))
    mx = max((s["n"] for s in status), default=0) or 1
    for s in status:
        s["p"] = round(s["n"] / mx * 100, 1)

    # sem atualização: o aviso laranja do quadro (`parada`), nunca refeito aqui
    paradas = sorted((c for c in ab if c.get("parada")), key=lambda c: (-_n(c.get("dias_sem")), c["folio"]))
    sem = {"ok": obs, "n": len(paradas), "mais8": sum(1 for c in paradas if _n(c.get("dias_sem")) >= 8),
           "linhas": [_linha(c) for c in paradas[:PRIMEIRAS]],
           "hb": [{"r": "menos de 5 dias", "v": mil(max(abertos - len(paradas), 0)), "n": max(abertos - len(paradas), 0),
                   "pede": False}]
                 + [{"r": r, "n": sum(1 for c in paradas if _na_faixa(_n(c.get("dias_sem")), de, ate)), "pede": True}
                    for r, de, ate in FAIXAS_PARADA]}
    mxh = max((b["n"] for b in sem["hb"]), default=0) or 1
    for b in sem["hb"]:
        b.update(v=mil(b["n"]), p=round(b["n"] / mxh * 100, 1))

    # a idade: os dias desde a chegada (a abertura da nota, na OS retroativa)
    velhos = sorted((c for c in ab if velho(c)), key=lambda c: (-_n(c.get("dias")), c["folio"]))
    idade = {"mais_90": len(velhos), "mais_180": sum(1 for c in velhos if _n(c.get("dias")) > 180),
             "max": max((_n(c.get("dias")) for c in ab), default=0), "linhas": [_linha(c) for c in velhos[:PRIMEIRAS]],
             "cols": _colunas([(r, sum(1 for c in ab if _na_faixa(_n(c.get("dias")), de, ate)),
                                "alerta" if de > IDADE_QUE_PEDE else "neutro",
                                f"{sum(1 for c in ab if _na_faixa(_n(c.get('dias')), de, ate))} chamados abertos há {r}")
                               for r, de, ate in FAIXAS_IDADE], w=400) if ab else None}

    # por fabricante: a marca da nota (sem ela, o quadro também mostra o cartão sem fabricante)
    por_fab: dict[str, list] = {}
    for c in ab:
        por_fab.setdefault(c.get("marca") or "", []).append(c)
    fabs = []
    for f, l in por_fab.items():
        if not f:
            continue
        grupos = {g: sum(1 for c in l if c.get("grupo") == g) for g in ROT_GRUPO}
        fabs.append({"fab": f, "n": len(l), "usinas": len({c.get("usina") for c in l if c.get("usina")}),
                     "com_fab": sum(1 for c in l if c.get("geral") == "Fabricante"), "mais_90": sum(1 for c in l if velho(c)),
                     "mais_antigo": _dias_txt(max(_n(c.get("dias")) for c in l)),
                     "fin": sum(1 for c in fim if (c.get("marca") or "") == f),
                     "grupo": ROT_GRUPO[max(grupos, key=lambda g: (grupos[g], g == "tracker"))],
                     # a barra dividida por com quem está (16/12/2026, a barra da página do relatório de Garantias): a
                     # fatia de cada um dentro da barra do fabricante
                     "partes": [{"g": g, "rot": ROT_GERAL[g], "cls": CLS_GERAL[g], "n": n,
                                 "p": round(n / len(l) * 100, 1)}
                                for g in ORDEM_GERAL
                                for n in [sum(1 for c in l if (c.get("geral") or "") == g)] if n]})
    fabs.sort(key=lambda x: (-x["n"], x["fab"]))
    mx = fabs[0]["n"] if fabs else 1
    for f in fabs:
        f["p"] = round(f["n"] / mx * 100, 1)
    fab = {"n": len(fabs), "sem_marca": len(por_fab.get("", [])), "linhas": fabs[:PRIMEIRAS],
           "resto": {"n": max(len(fabs) - PRIMEIRAS, 0), "chamados": sum(f["n"] for f in fabs[PRIMEIRAS:])},
           "com_fab": por_geral["Fabricante"],
           "leg": [{"g": g, "rot": ROT_GERAL[g], "cls": CLS_GERAL[g]} for g in ORDEM_GERAL
                   if any(s["g"] == g for f in fabs[:PRIMEIRAS] for s in f["partes"])]}

    # por cliente
    por_cli: dict[str, list] = {}
    for c in ab:
        por_cli.setdefault(c.get("cliente") or "Sem cliente", []).append(c)
    clis = sorted(({"cliente": k, "n": len(l), "usinas": len({c.get("usina") for c in l if c.get("usina")}),
                    "com_cli": sum(1 for c in l if c.get("geral") == "Cliente"), "mais_90": sum(1 for c in l if velho(c)),
                    "paradas": sum(1 for c in l if c.get("parada"))} for k, l in por_cli.items()),
                  key=lambda x: (-x["n"], x["cliente"]))
    mx = clis[0]["n"] if clis else 1
    for c in clis:
        c["p"] = round(c["n"] / mx * 100, 1)
    cli = {"n": len(clis), "linhas": clis, "com_cli": por_geral["Cliente"],
           "hb": barras_deitadas([(c["cliente"], c["n"]) for c in clis[:5]])}

    # por usina (a gaveta do painel dos abertos)
    por_us: dict[tuple, list] = {}
    for c in ab:
        if c.get("usina"):
            por_us.setdefault((c["usina"], c.get("cliente") or ""), []).append(c)
    uss = sorted(({"usina": k[0], "cliente": k[1], "n": len(l), "trk": sum(1 for c in l if c.get("grupo") == "tracker"),
                   "inv": sum(1 for c in l if c.get("grupo") == "inversor"),
                   "mais_antigo": _dias_txt(max(_n(c.get("dias")) for c in l)),
                   "paradas": sum(1 for c in l if c.get("parada"))} for k, l in por_us.items()),
                 key=lambda x: (-x["n"], x["usina"]))
    mx = uss[0]["n"] if uss else 1
    for u in uss:
        u["p"] = round(u["n"] / mx * 100, 1)
    grupos = {g: sum(1 for c in ab if c.get("grupo") == g) for g in ROT_GRUPO}
    trk_sem_local = sum(1 for c in ab if c.get("grupo") == "tracker" and not c.get("tem_local"))
    fluxo = _fluxo(ab, fim, hoje)
    return {"abertos": abertos, "usinas": len(usinas), "clientes": len(por_cli), "chegaram": _n(n.get("chegou")),
            "mais_7": _n(p.get("mais_7")), "finalizados": _n(n.get("fim")),
            "verificacao": sum(1 for c in fim if _n(c.get("status_id")) == 2),
            "abr30": sum(1 for c in ab + fim if c.get("dias") is not None and _n(c.get("dias")) < 30),
            "fin30": sum(1 for c in fim if c.get("dias_fim") is not None and _n(c.get("dias_fim")) < 30),
            "fluxo": fluxo, "geral": por_geral,
            "supervisor": sum(1 for c in ab if c.get("status_ch") == ESPERA_SUPERVISOR), "status": status,
            "sem_status": sum(1 for c in ab if not c.get("status_ch")), "sem": sem, "idade": idade, "fab": fab, "cli": cli,
            "us": {"linhas": uss[:PRIMEIRAS], "n": len(uss)}, "grupos": grupos, "trk_sem_local": trk_sem_local,
            "locais_lidos": bool(p.get("locais_lidos"))}


def pendencias(q: dict | None, dem: dict) -> list[dict]:
    """A faixa de pendências: quem espera quem, cada uma com o link da tela dona. `val` None = a parte não foi lida."""
    out = []
    if q:
        mais7 = q["mais_7"]
        out += [
            {"rot": "Esperam o ticket", "val": q["chegaram"], "pede": bool(mais7), "url": U_GARANTIAS,
             "nota": f"{mais7} há mais de 7 dias" if mais7 else ("na coluna Chegaram" if q["chegaram"] else "nenhum chegou")},
            {"rot": "Sem status", "val": q["sem_status"], "pede": False, "url": U_GARANTIAS,
             "nota": "a escolher na tela" if q["sem_status"] else "todos têm status"},
            {"rot": "Sem local da falha", "val": q["trk_sem_local"] if q["locais_lidos"] else None, "pede": False,
             "url": U_GARANTIAS, "nota": f"de {q['grupos']['tracker']} de tracker"},
            {"rot": "Em verificação", "val": q["verificacao"], "pede": False, "url": U_GARANTIAS,
             "nota": "finalizados na tela" if q["verificacao"] else "nenhum"}]
    if dem.get("ok"):
        ab, ven = _n(dem.get("abertas")), _n(dem.get("vencidas"))
        nota = f"{ven} vencida{pl(ven)}" if ven else ("na Caixa de entrada" if ab else "nenhuma aberta")
        out.append({"rot": "Demandas do setor", "val": ab, "pede": bool(ven), "url": U_DEMANDAS, "nota": nota})
    else:
        out.append({"rot": "Demandas do setor", "val": None, "pede": False, "url": U_DEMANDAS,
                    "nota": dem.get("motivo") or "sem leitura agora"})
    return out


def vista(lido: dict, hoje: date) -> dict:
    """O que `_inicio_chamados.html` desenha, da cópia do Início (`Copia.ler`). `lido` False = o Nexus acabou de subir."""
    partes = lido.get("partes") or {}
    qd, dem = partes.get("quadro") or {}, partes.get("demandas") or {}
    q = do_quadro(qd, hoje) if qd.get("ok") else None
    return {"lido": bool(lido.get("lido")), "lido_em": lido.get("lido_em") or "",
            # a página só pergunta de novo enquanto NADA foi lido (o Nexus acabou de subir) ou enquanto a cópia vencida
            # se relê por trás (`renovando`, 13/12/2026). Sem a cópia do quadro ela não fica perguntando para sempre: o
            # aviso diz o que falta (alguém abrir a tela de Garantias)
            "espera": not lido.get("lido") or bool(lido.get("renovando")),
            "quadro": {"ok": bool(qd.get("ok")), "motivo": qd.get("motivo") or "", "quando": qd.get("quando") or "",
                       "idade_min": qd.get("idade_min"), "velho": bool(qd.get("velho")),
                       "atrasado": qd.get("atrasado") or "", "erro_obs": qd.get("erro_obs") or ""},
            "q": q, "pend": pendencias(q, dem), "urls": {"garantias": U_GARANTIAS, "demandas": U_DEMANDAS}}
