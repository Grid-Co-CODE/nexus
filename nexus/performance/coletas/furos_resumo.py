"""O resumo dos furos de coleta do mês para o Início da Performance (12/12/2026).

Levi, 12/12/2026: "tem a parte de furo de coletas, e faz um mega resumo desse furo de coletas". A tela dona é a Validação de
dados › Furos de coleta, e a regra do que é furo PENDENTE mora nela, no navegador (`static/coletas-furos.js`, função
`calc`): este arquivo é a CÓPIA em Python do miolo dessa regra, só para contar (dias de usina com furo, por cliente e por
dado que falta). Mudou a regra na tela, muda aqui no mesmo trabalho; o teste
`tests/test_inicio_performance_furos_12_12.py` prende os casos da regra.

O que a tela faz, na ordem, e aqui se repete com as opções padrão dela (zero conta, paradas explicam, validados contam):
1. o estado de cada dia de cada equipamento vem da conta do servidor (`furos_r01`): o = coletado, v = vazio, x = linha do
   dia ausente, z = zerado com os outros gerando, p = usina sem geração no dia, a = anômalo, d = IPOA só no estimado,
   w = pendente de carga, e = ausência esperada;
2. a parada do COS que cobre o dia (`cv` do equipamento) troca "vxzpd" por "e"; o caso de ETM com o canal apontado (o
   `furos_etm.cruzar`, à parte da conta) troca também o anômalo ("vxzpda");
3. é furo "vxza" (e "d" só no IPOA); os dias em que TODOS os equipamentos de geração estão em furo viram um item só, a
   "UFV toda" (com 2 ou mais equipamentos de geração);
4. a validação da equipe (`furos_conf`: por item e mês, o item inteiro ou dia a dia) tira o dia do pendente; o dia da
   UFV toda também sai quando todos os inversores estão validados nele;
5. o dia da usina é furo quando sobra algum item pendente nele.
Pura: nada de Flask, banco ou disco.
"""
UFV_TODA = "Furo de coleta da UFV toda"          # o nome do item na tela (a chave da validação dele)
EXPLICA_COS, EXPLICA_ETM = "vxzpd", "vxzpda"
THOPEN = "Thopen"                                # o BD_Thopen é um cliente só; a tela dele agrupa por carteira
TIPOS = (("ger", "Geração (inversor)"), ("ipoa", "Irradiação no plano (IPOA)"), ("ghi", "Irradiação global (GHI)"))


def _furo_de(nome: str) -> str:
    return "vxdza" if nome == "IPOA" else "vxza"


def _gera(nome: str) -> bool:
    return nome not in ("IPOA", "GHI")


def _tipo(nome: str) -> str:
    return "ipoa" if nome == "IPOA" else "ghi" if nome == "GHI" else "ger"


def _entrada(conf: dict, p: dict, nome: str, mes: str):
    """A validação que vale para o item no mês (o `entryRef` da tela): a da chave com "@mês", senão a da chave simples
    quando a vigência é todos os meses ("*") ou cita o mês."""
    k = f"{p.get('src')}|{p.get('usina')}|{nome}"
    c = conf.get(f"{k}@{mes}")
    if isinstance(c, dict):
        return c
    c = conf.get(k)
    if isinstance(c, dict) and (c.get("v") == "*" or mes in str(c.get("v") or "").split(",")):
        return c
    return None


def _motivo_do_dia(c, mes: str, dia) -> str:
    """O `reasonDay` da tela: com o mês dia a dia (`dm`), o motivo daquele dia; senão o do item inteiro."""
    if not c:
        return ""
    m = (c.get("dm") or {}).get(mes)
    if m:
        return str(m.get(str(dia)) or m.get(dia) or "")
    return str(c.get("r") or "")


def _estados(e: dict, etm_eq) -> str:
    st = list(str(e.get("st") or ""))
    for fonte, letras in ((e.get("cv"), EXPLICA_COS), (etm_eq, EXPLICA_ETM)):
        for k in (fonte or {}):
            try:
                i = int(k)
            except (TypeError, ValueError):
                continue
            if 0 <= i < len(st) and st[i] in letras:
                st[i] = "e"
    return "".join(st)


def da_usina(p: dict, conf: dict, etm_p, mes: str) -> dict:
    """Os dias com furo pendente de uma usina no mês: {"cap": dias verificados, "dias": [índices], "toda": quantos com a
    usina inteira sem dado de geração, "tipos": {"ger"|"ipoa"|"ghi": quantos dias}}."""
    dias = list(p.get("days") or [])
    etm_eqs = (etm_p or {}).get("eqs") or {}
    itens = []                                                   # (nome do item, tipo, índices em furo)
    ger = []
    for e in p.get("eqs") or []:
        nome = str(e.get("nome") or "")
        st = _estados(e, etm_eqs.get(nome))
        idx = [k for k, ch in enumerate(st) if ch in _furo_de(nome) and k < len(dias)]
        (ger if _gera(nome) else itens).append([nome, _tipo(nome), idx])
    n_ger = len(ger)
    if n_ger >= 2:
        juntos = [k for k in ger[0][2] if all(k in g[2] for g in ger)]
        if juntos:
            tira = set(juntos)
            for g in ger:
                g[2] = [k for k in g[2] if k not in tira]
            itens.append([UFV_TODA, "ufv", juntos])
    itens.extend(ger)
    pend: dict[int, set] = {}
    por_dia_ger: dict[int, int] = {}
    for nome, tipo, idx in itens:
        if not idx:
            continue
        c = _entrada(conf or {}, p, nome, mes)
        # o dia da UFV toda também vale como validado quando TODOS os inversores têm validação nele (a regra da tela)
        dos_ger = [_entrada(conf or {}, p, g[0], mes) for g in ger] if tipo == "ufv" else []
        for k in idx:
            if _motivo_do_dia(c, mes, dias[k]) or (dos_ger and all(_motivo_do_dia(x, mes, dias[k]) for x in dos_ger)):
                continue                                         # validado pela equipe: não é pendente
            pend.setdefault(k, set()).add(tipo)
            if tipo == "ger":
                por_dia_ger[k] = por_dia_ger.get(k, 0) + 1
    toda = sum(1 for k, t in pend.items() if "ufv" in t or (n_ger > 0 and por_dia_ger.get(k, 0) >= n_ger))
    tipos = {"ger": sum(1 for t in pend.values() if "ger" in t or "ufv" in t),
             "ipoa": sum(1 for t in pend.values() if "ipoa" in t), "ghi": sum(1 for t in pend.values() if "ghi" in t)}
    return {"cap": len(dias), "dias": sorted(pend), "toda": toda, "tipos": tipos}


def mes_da_conta(res: dict, hoje_mes: str = "") -> str:
    """O mês que a tela abre: o corrente quando a conta o tem, senão o último dela."""
    meses = sorted((res or {}).get("months") or {})
    if not meses:
        return ""
    return hoje_mes if hoje_mes in meses else meses[-1]


def resumo(res: dict, conf: dict | None = None, etm: dict | None = None, mes: str = "") -> dict | None:
    """O resumo do mês: quantas usinas têm dia com furo pendente, quantos dias de usina, o peso (dias com furo ÷ dias
    verificados), por cliente e por dado que falta. None quando a conta ainda não existe."""
    mes = mes or mes_da_conta(res)
    mv = ((res or {}).get("months") or {}).get(mes)
    if not mv:
        return None
    etm_mes = (etm or {}).get(mes) or {}
    cli: dict[str, dict] = {}
    tipos = {t: {"usinas": 0, "dias": 0} for t, _ in TIPOS}
    n = com = dias = cap = toda = todos_os_dias = 0
    ultimo = 0
    for p in mv.get("plants") or []:
        u = da_usina(p, conf or {}, etm_mes.get(f"{p.get('src')}|{p.get('usina')}"), mes)
        nome_cli = THOPEN if p.get("src") == "BD_Thopen" else (str(p.get("cliente") or "").strip() or "Sem cliente")
        c = cli.setdefault(nome_cli, {"cliente": nome_cli, "usinas": 0, "com": 0, "dias": 0, "cap": 0})
        dd = len(u["dias"])
        n += 1
        cap += u["cap"]
        dias += dd
        toda += u["toda"]
        c["usinas"] += 1
        c["cap"] += u["cap"]
        c["dias"] += dd
        if dd:
            com += 1
            c["com"] += 1
            if u["cap"] and dd == u["cap"]:
                todos_os_dias += 1
        for t, q in u["tipos"].items():
            if q:
                tipos[t]["usinas"] += 1
                tipos[t]["dias"] += q
        ultimo = max(ultimo, max(p.get("days") or [0]))
    for c in cli.values():
        c["peso"] = round(c["dias"] / c["cap"], 4) if c["cap"] else 0.0
    return {"mes": mes, "ate_dia": ultimo, "usinas": n, "com_furo": com, "dias": dias, "cap": cap,
            "peso": round(dias / cap, 4) if cap else 0.0, "toda": toda, "todos_os_dias": todos_os_dias,
            "tipos": [{"id": t, "nome": nome, **tipos[t]} for t, nome in TIPOS],
            "clientes": sorted(cli.values(), key=lambda c: (-c["peso"], -c["dias"], c["cliente"]))}
