"""As versões do cliente das telas do Nexus (08/11/2026, Levi: "a ideia é liberar os campos e conforme for o cliente
aparecerá as usinas só daquele cliente"; o filtro de mês no topo vale para todas).

Cada tela que o setor Clientes vê ganha aqui a conta da versão dele: o mesmo dado da tela da Grid, SÓ das usinas do
cliente da sessão (`setor_telas.usinas_do_cliente`) e no mês escolhido (`setor_telas.mes_do_cliente`), e SEM o que o
mockup da Visão do cliente tira dele: nome e telefone de técnico, supervisor, gestor, custo, horas, comentário interno e
a causa da falha antes da Engenharia. As funções são puras (recebem o dado já lido), para o teste provar o recorte.
"""
import hashlib
from collections import defaultdict
from datetime import date, datetime, timedelta
from statistics import median


def _no_mes(iso: str | None, mes: date) -> bool:
    try:
        d = datetime.fromisoformat(str(iso)[:10]).date()
    except (TypeError, ValueError):
        return False
    return d.year == mes.year and d.month == mes.month


def _nivel(v):
    try:
        n = int(v)
    except (TypeError, ValueError):
        return None
    return n if 1 <= n <= 5 else None


def chave_da_ronda(r: dict) -> str:
    """O endereço de uma ronda na versão do cliente (22/12/2026): um código curto e opaco, estável enquanto a ronda não
    muda. A usina vai à parte na rota, e é ela que o cliente tem de poder ver."""
    return hashlib.sha1("|".join(str(r.get(k) or "") for k in ("usina_id", "data", "os", "inicio", "fim")).encode())\
        .hexdigest()[:12]


def rondas(dados: dict, usinas: set[int], mes: date, respostas: dict | None = None, hoje: date | None = None,
           luvas: dict | None = None) -> dict:
    """As Rondas do cliente POR USINA (16/12/2026, Levi: "agrupa por usina, mostra só a última ronda aí. Se o cliente
    clicar, ele vai ver todas as rondas [...] Não precisa ter essa obrigatoriedade por OS, se foi concluída, se não foi.
    Mostra sempre a última concluída [...] E aí as notas, sujidade, vegetação, se teve alguma observação"): uma linha
    por usina com a última ronda feita e o que o checklist dela achou (sujidade e vegetação de 1 a 5, a vala e os
    sensores sujos, pela OS: `visao.resposta_da_ronda`), e o histórico dos 90 dias do livro no clique. Sem técnico,
    sem a nota de qualidade da ronda (que avalia o técnico), sem duração e sem a situação da OS.
    Os números: as rondas do mês escolhido no topo e as usinas visitadas nele. O atraso e a prioridade são do `mural`
    (29/12/2026). A usina de ronda cobrada que nunca teve uma (`dados["cobertura"]`) entra sem `ultima`.
    `luvas` (22/12/2026, Levi: "EPI e EPC pode entrar na parte de rondas com o sim ou não direto!"): {(usina_id, início da
    ronda): True/False}, a resposta do item das luvas isolantes no checklist de cada ronda (`hseq.epi.luvas`). A linha da
    usina leva a última resposta que há, com o dia dela quando não é o da última ronda."""
    from . import visao
    respostas, luvas = respostas or {}, luvas or {}
    hoje = hoje or date.today()
    por_usina: dict[int, list[dict]] = {}
    nomes: dict[int, str] = {}
    n_mes, no_mes = 0, set()
    for r in dados.get("todas") or []:
        uid = r.get("usina_id")
        if uid not in usinas:
            continue
        nomes[uid] = r.get("usina") or nomes.get(uid, "")
        resp = visao.resposta_da_ronda(r, respostas)
        por_usina.setdefault(uid, []).append({
            "chave": chave_da_ronda(r), "ini_hm": r.get("ini_hm") or "", "luvas": luvas.get((uid, r.get("inicio") or "")),
            "data": str(r.get("data") or "")[:10], "fim": r.get("fim") or "", "tipo": r.get("tipo") or "Ronda",
            "os": r.get("os") if not r.get("sem_os") else None, "lida": bool(resp),
            "sujidade": _nivel(resp.get("sujidade")), "vegetacao": _nivel(resp.get("vegetacao")),
            "vala": resp.get("vala") or "", "sensores_sujos": list(resp.get("sensores_sujos") or [])})
        if _no_mes(r.get("data"), mes):
            n_mes += 1
            no_mes.add(uid)
    cobrada = {c.get("usina_id"): c for c in dados.get("cobertura") or [] if c.get("usina_id") in usinas}
    for uid, c in cobrada.items():
        nomes.setdefault(uid, c.get("usina") or "")
    linhas = []
    for uid, nome in nomes.items():
        hist = sorted(por_usina.get(uid, []), key=lambda x: (x["data"], str(x["fim"])), reverse=True)
        ultima = hist[0] if hist else None
        try:
            dias = (hoje - date.fromisoformat(ultima["data"])).days if ultima else None
        except ValueError:
            dias = None
        linhas.append({"usina_id": uid, "usina": nome, "ultima": ultima, "dias": dias, "hist": hist,
                       "luvas": next((h for h in hist if h["luvas"] is not None), None)})
    # quem está há mais tempo sem ronda primeiro (a que nunca teve, no alto); empate pelo nome
    linhas.sort(key=lambda x: (-(x["dias"] if x["dias"] is not None else 99999), x["usina"]))
    return {"linhas": linhas, "n": n_mes, "visitadas": len(no_mes), "total": len(linhas)}


def _observacoes(ronda: dict | None) -> list[str]:
    """O que o checklist da última ronda achou fora dos níveis: a vala de drenagem e os sensores sujos."""
    if not ronda:
        return []
    vala, sensores = ronda["vala"], ronda["sensores_sujos"]
    return ([f"vala {vala.lower()}"] if vala else []) + ([f"sensor sujo: {', '.join(sensores)}"] if sensores else [])


def mural(r: dict, cobertura: list[dict], leituras: dict | None = None, *, faixa: str = "", sujidade: int = 0,
          vegetacao: int = 0) -> dict:
    """O Dashboard do Mural de rondas para o cliente (29/12/2026, Levi: "Gostei desse mural viu, bota essa visão para o
    cliente, sem o kanban"). A conta é a do Mural da Grid (`mural_rondas.montar`), com a mesma cobertura, a mesma leitura de
    sujidade e vegetação e os mesmos filtros, para o número que o cliente vê ser o que a Grid vê. O que sai daqui é uma lista
    FECHADA de campos: o Mural traz o supervisor, o técnico, a equipe e a última OS de cada usina, e nada disso é do cliente.
    `r` = o que `rondas` devolveu (as usinas dele, com a última ronda, as luvas e o endereço da barra lateral).
    A usina sem ronda cobrada (a E1, 11/12/2026) entra no fim, sem atraso nem índice, e só sem filtro: ela não está em
    número nenhum. Sem nenhuma cobrada, `cobrada` é False e a tela é só a lista das rondas feitas."""
    from . import mural_rondas
    dele = {x["usina_id"]: x for x in r["linhas"]}
    m = mural_rondas.montar([c for c in cobertura if c.get("usina_id") in dele], faixa=faixa, leituras=leituras,
                            sujidade=sujidade, vegetacao=vegetacao)

    def linha(x, da_grid=None):
        u = x["ultima"] or {}
        g = da_grid or {"dias": x["dias"], "faixa": "", "ultima": u.get("data"), "sujidade": u.get("sujidade"),
                        "vegetacao": u.get("vegetacao"), "leitura": u.get("data"), "indice": None}
        return {"usina_id": x["usina_id"], "usina": x["usina"], "chave": u.get("chave"), "os": u.get("os"),
                "lida": bool(u.get("lida")), "obs": _observacoes(x["ultima"]),
                "luvas": x["luvas"] and {k: x["luvas"][k] for k in ("luvas", "data")},
                **{k: g[k] for k in ("dias", "faixa", "ultima", "sujidade", "vegetacao", "leitura", "indice")}}
    linhas = [linha(dele[x["usina_id"]], x) for x in m["prioridade"]]
    cobradas = {c.get("usina_id") for c in cobertura}
    if not (cobradas & set(dele)) or not (m["faixa"] or sujidade or vegetacao):
        linhas += [linha(x) for x in reversed(r["linhas"]) if x["usina_id"] not in cobradas and x["ultima"]]
    return {"cobrada": bool(cobradas & set(dele)), "linhas": linhas,
            "sem_30": [linha(dele[x["usina_id"]], x) for x in m["lista"] if x["faixa"] in ("nunca", "30")],
            **{k: m[k] for k in ("cobradas", "em_dia", "atrasadas", "faixas", "matriz", "faixa", "sujidade", "vegetacao")}}


# ── Quadro da semana (PCM) ────────────────────────────────────────────────────────────────────────────────────────────
# a situação da OS pelas tarefas dela na programação (o `quadro.estado` de cada tarefa): concluída só com TODAS
# finalizadas; a pausada pesa mais que a em execução (é a que espera alguma coisa)
_DIAS_PCM = ("seg", "ter", "qua", "qui", "sex", "sab", "dom")


def _situacao_os(estados: list[str], dia: date | None, hoje: date) -> tuple[str, str]:
    if estados and all(e == "Finalizada" for e in estados):
        return "concluída", "ok"
    if "Pausada" in estados:
        return "pausada", "alerta"
    if "Em progresso" in estados or "Finalizada" in estados:
        return "em execução", "info"
    if dia is not None and dia >= hoje:
        return "programada", "neutro"
    return "não iniciada", "alerta"


def quadro(semanas: list[dict], usina_de, usinas: set[int], mes: date, hoje: date, nomes: dict | None = None) -> dict:
    """A programação do mês nas usinas do cliente, por usina e por OS (09/11/2026, a entrega 2 das versões do cliente).

    `semanas`: as semanas publicadas no App (`banco_dados.json` do PCM: {week, rows}); `usina_de(nome)`: o usina_id do
    cadastro pelo nome da linha (o `campo.responsaveis.Nomes`, a mesma ligação da Visão do cliente); `nomes`: o nome do
    cadastro de cada usina_id. Cada tarefa cai no dia dela (a segunda da semana + o dia da coluna), e só as do mês
    contam. Fica de fora o que é da Grid: equipe, responsável, horário, horas, deslocamento, relatório, motivo,
    etiquetas e as pendentes que não entraram na semana. O arquivo guarda só as últimas semanas: `desde` diz de quando é
    a mais antiga, para a tela não fingir que o mês está inteiro."""
    from ..pcm import historico_banco as HB
    from ..pcm import quadro as Q
    nomes = nomes or {}
    cache: dict[str, int | None] = {}
    por_os: dict[str, dict] = {}
    desde = None
    for s in semanas or []:
        try:
            seg = HB.segunda(str(s.get("week") or ""))
        except ValueError:
            continue
        desde = seg if desde is None or seg < desde else desde
        for r in s.get("rows") or []:
            d = Q.dia_de(r.get("dia"))
            if d not in _DIAS_PCM:
                continue
            dia = seg + timedelta(days=_DIAS_PCM.index(d))
            if (dia.year, dia.month) != (mes.year, mes.month):
                continue
            nome = str(r.get("usina") or "")
            if nome not in cache:
                cache[nome] = usina_de(nome)
            uid = cache[nome]
            if uid not in usinas:
                continue
            os_n = str(r.get("os_id") or "").strip()
            if not os_n:
                continue
            o = por_os.setdefault(os_n, {"os": os_n, "uid": uid, "dias": set(), "tipos": [], "tarefas": {}})
            o["dias"].add(dia)
            o["tipos"].append(str(r.get("tipo") or "").strip())
            # a tarefa que rolou de uma semana para a outra aparece nas duas: conta uma vez, com o estado da mais nova
            chave = (str(r.get("tarefa") or ""), str(r.get("codigo") or ""))
            if chave not in o["tarefas"] or o["tarefas"][chave][0] <= dia:
                o["tarefas"][chave] = (dia, Q.estado(r))
    por_usina: dict[int, dict] = {}
    for o in por_os.values():
        tipos = [t for t in o["tipos"] if t]
        tipo = max(set(tipos), key=tipos.count) if tipos else ""
        dias = sorted(o["dias"])
        estados = [e for _d, e in o["tarefas"].values()]
        sit, cor = _situacao_os(estados, dias[-1] if dias else None, hoje)
        u = por_usina.setdefault(o["uid"], {"uid": o["uid"], "usina": nomes.get(o["uid"]) or "", "oss": []})
        u["oss"].append({"os": o["os"], "dia": dias[0] if dias else None, "ate": dias[-1] if len(dias) > 1 else None,
                         "tipo": tipo, "tarefas": len(estados), "situacao": sit, "cor": cor})
    linhas = []
    for u in por_usina.values():
        u["oss"].sort(key=lambda x: (x["dia"] or date.min, x["os"]))
        u["n"] = len(u["oss"])
        u["feitas"] = sum(1 for x in u["oss"] if x["cor"] == "ok")
        u["abertas"] = u["n"] - u["feitas"]
        prox = [x["dia"] for x in u["oss"] if x["cor"] != "ok" and x["dia"] and x["dia"] >= hoje]
        u["proxima"] = min(prox) if prox else None
        linhas.append(u)
    linhas.sort(key=lambda u: (-u["abertas"], u["usina"]))
    n = sum(u["n"] for u in linhas)
    feitas = sum(u["feitas"] for u in linhas)
    return {"linhas": linhas, "n": n, "feitas": feitas, "abertas": n - feitas, "usinas": len(linhas),
            "desde": desde if _falta_dia_util(mes, desde) else None, "sem_programacao": desde is None}


_NOME_DIA = {"seg": "Segunda", "ter": "Terça", "qua": "Quarta", "qui": "Quinta", "sex": "Sexta", "sab": "Sábado",
             "dom": "Domingo"}
# o cartão do PCM é por OS e por dia, como no Quadro da Grid; a cor da situação é a do selo do Quadro (pcm.css: q-st--)
_SELO_DO_QUADRO = {"concluída": "feita", "em execução": "andamento", "pausada": "pausada"}


def _semana_pedida(semanas: list[dict], mes: date, hoje: date, pedida: str) -> tuple[list[date], date, list[dict]] | None:
    """(as segundas publicadas que tocam o mês, a escolhida, as linhas dela). A escolhida: a `pedida` (a segunda, ISO),
    senão a de hoje, senão a última. None sem semana publicada no mês."""
    from ..pcm import historico_banco as HB
    por_seg: dict[date, list[dict]] = {}
    for s in semanas or []:
        try:
            seg = HB.segunda(str(s.get("week") or ""))
        except ValueError:
            continue
        # a semana que tem algum dia no mês do topo (a de 30/11 a 06/12 entra em novembro e em dezembro)
        if any(((seg + timedelta(days=i)).year, (seg + timedelta(days=i)).month) == (mes.year, mes.month) for i in range(7)):
            por_seg.setdefault(seg, []).extend(r for r in s.get("rows") or [] if isinstance(r, dict))
    if not por_seg:
        return None
    lista = sorted(por_seg)
    seg_hoje = hoje - timedelta(days=hoje.weekday())
    try:
        quer = date.fromisoformat(pedida) if pedida else None
    except ValueError:
        quer = None
    seg = quer if quer in por_seg else (seg_hoje if seg_hoje in por_seg else lista[-1])
    return lista, seg, por_seg[seg]


def por_cluster(semanas: list[dict], usina_de, usinas: set[int], mes: date, hoje: date, nomes: dict | None = None,
                pedida: str = "") -> dict | None:
    """O Quadro da semana do cliente Por cluster (02/01/2027, Levi: "bota tanto para visão do cliente quanto da visão de
    programação semanal e visão do responsável"): um bloco por cluster, os dias nas colunas e Manhã, Tarde e Noite nas
    linhas, um cartão por OS no turno, na ordem em que a equipe faz, só nas usinas do cliente (o número da ordem conta só as
    dele). A semana é a mesma do `kanban`.

    Entra, só nesta visão, o que a pede: o nome do cluster, o turno, a ordem e o nível da atividade (P0 a P3). Segue de
    fora o que é da Grid: responsável e técnico, horas, observação da OS, motivo, RPN, reprogramação e as que não couberam
    na semana."""
    import re
    from ..pcm import quadro as Q
    from ..pcm import quadro_cluster as QC
    s = _semana_pedida(semanas, mes, hoje, pedida)
    if s is None:
        return None
    _lista, seg, linhas = s
    nomes = nomes or {}
    cache: dict[str, int | None] = {}
    cartoes: dict[tuple, dict] = {}
    for r in linhas:
        d, os_n, nome = Q.dia_de(r.get("dia")), str(r.get("os_id") or "").strip(), str(r.get("usina") or "")
        if d not in _DIAS_PCM or not os_n:
            continue
        if nome not in cache:
            cache[nome] = usina_de(nome)
        uid = cache[nome]
        if uid not in usinas:
            continue
        t, ini = QC._turno(r.get("h_ini")), Q._minutos(r.get("h_ini"))
        k = cartoes.setdefault((str(r.get("cluster") or "").strip() or "Sem cluster", d, t, os_n), {
            "os": os_n, "usina": nomes.get(uid) or Q.usina_curta(nome), "titulo": "", "tipos": [], "estados": [], "p": 3,
            "ini": 9999})
        k["ini"] = min(k["ini"], ini if ini is not None else 9999)
        k["p"] = min(k["p"], QC.nivel(r.get("tipo"), r.get("tarefa"), r.get("codigo")))
        k["tipos"].append(str(r.get("tipo") or "").strip())
        k["estados"].append(Q.estado(r))
        k["titulo"] = k["titulo"] or re.sub(r"^\s*\[[^\]]*\]\s*-\s*", "", str(r.get("tarefa") or "")).strip()
    com_cartao = {d for _c, d, _t, _o in cartoes}
    dias = [d for d in _DIAS_PCM if d not in ("sab", "dom") or d in com_cartao]
    clusters = []
    for nome in sorted({c for c, _d, _t, _o in cartoes}):
        meus = {k[1:]: v for k, v in cartoes.items() if k[0] == nome}
        colunas = []
        for d in dias:
            dia = seg + timedelta(days=_DIAS_PCM.index(d))
            turnos = []
            for t in range(3):
                cs = sorted((v for (dd, tt, _o), v in meus.items() if (dd, tt) == (d, t)),
                            key=lambda v: (v["ini"], v["p"], v["usina"], v["os"]))
                saida = []
                for v in cs:
                    sit, _cor = _situacao_os(v["estados"], dia, hoje)
                    tipos = [x for x in v["tipos"] if x]
                    saida.append({"os": v["os"], "usina": v["usina"], "titulo": v["titulo"], "p": v["p"],
                                  "tarefas": len(v["estados"]), "tipo": max(set(tipos), key=tipos.count) if tipos else "",
                                  "situacao": sit, "selo": _SELO_DO_QUADRO.get(sit, "nao")})
                turnos.append(saida)
            colunas.append({"id": d, "nome": _NOME_DIA[d], "data": dia.strftime("%d/%m"), "hoje": dia == hoje,
                            "n": sum(len(x) for x in turnos), "turnos": turnos})
        oss = {o for _d, _t, o in meus}
        clusters.append({"nome": nome, "n": len(oss), "dias": colunas,
                         "usinas": sorted({v["usina"] for v in meus.values() if v["usina"]})})
    return {"clusters": clusters, "turnos": list(QC.TURNOS), "niveis": list(QC.NIVEIS)}


def kanban(semanas: list[dict], usina_de, usinas: set[int], mes: date, hoje: date, nomes: dict | None = None,
           pedida: str = "") -> dict | None:
    """O Quadro da semana do cliente em Kanban (16/12/2026, Levi: "Quadro da semana eu quero conforme tá no PCM, como
    Kanban. E aí a pessoa pode filtrar a usina ali em específico"): uma coluna por dia da semana e um cartão por OS no
    dia, como o Quadro do PCM, só nas usinas do cliente. A semana: a `pedida` (a segunda, ISO), senão a de hoje, senão a
    última publicada que toca o mês do topo. O cartão leva o número da OS, a situação, o tipo, a usina e o título da
    primeira tarefa (sem o "[Cliente] - " da frente); fica de fora o que é da Grid (equipe, técnico, turno, horas,
    reprogramação, motivo). Sábado e domingo só aparecem quando têm cartão. None sem semana publicada no mês."""
    import re
    from ..pcm import quadro as Q
    s = _semana_pedida(semanas, mes, hoje, pedida)
    if s is None:
        return None
    lista, seg, linhas = s
    nomes = nomes or {}
    cache: dict[str, int | None] = {}
    cartoes: dict[tuple, dict] = {}
    for r in linhas:
        d = Q.dia_de(r.get("dia"))
        os_n = str(r.get("os_id") or "").strip()
        if d not in _DIAS_PCM or not os_n:
            continue
        nome = str(r.get("usina") or "")
        if nome not in cache:
            cache[nome] = usina_de(nome)
        uid = cache[nome]
        if uid not in usinas:
            continue
        k = cartoes.setdefault((d, os_n), {"os": os_n, "uid": uid, "usina": nomes.get(uid) or Q.usina_curta(nome),
                                            "tipos": [], "titulo": "", "estados": []})
        k["tipos"].append(str(r.get("tipo") or "").strip())
        k["estados"].append(Q.estado(r))
        if not k["titulo"]:
            k["titulo"] = re.sub(r"^\s*\[[^\]]*\]\s*-\s*", "", str(r.get("tarefa") or "")).strip()
    colunas = []
    for i, d in enumerate(_DIAS_PCM):
        dia = seg + timedelta(days=i)
        cs = []
        for (dd, _os), k in cartoes.items():
            if dd != d:
                continue
            tipos = [x for x in k["tipos"] if x]
            sit, _cor = _situacao_os(k["estados"], dia, hoje)
            cs.append({"os": k["os"], "usina": k["usina"], "titulo": k["titulo"], "tarefas": len(k["estados"]),
                       "tipo": max(set(tipos), key=tipos.count) if tipos else "", "situacao": sit,
                       "selo": _SELO_DO_QUADRO.get(sit, "nao")})
        if d in ("sab", "dom") and not cs:
            continue
        cs.sort(key=lambda c: (c["usina"], c["os"]))
        colunas.append({"id": d, "nome": _NOME_DIA[d], "data": dia.strftime("%d/%m"), "hoje": dia == hoje, "n": len(cs),
                        "cartoes": cs})
    i = lista.index(seg)
    return {"semana": seg, "fim": seg + timedelta(days=6), "colunas": colunas,
            "anterior": lista[i - 1] if i > 0 else None, "proxima": lista[i + 1] if i + 1 < len(lista) else None,
            "n": sum(c["n"] for c in colunas),
            "usinas": sorted({k["usina"] for k in cartoes.values() if k["usina"]})}


def _falta_dia_util(mes: date, desde: date | None) -> bool:
    """O arquivo começa depois de algum dia útil do mês (o PCM programa de segunda a sexta)? Novembro de 2026 começa num
    domingo: o arquivo que vem da segunda, 02/11, cobre o mês inteiro, e o aviso seria falso."""
    if desde is None or desde <= mes:
        return False
    d = mes
    while d < desde and d.month == mes.month:
        if d.weekday() < 5:
            return True
        d += timedelta(days=1)
    return False


# ── Extintores (HSEQ) ────────────────────────────────────────────────────────────────────────────────────────────────
# a ordem da tabela da Segurança: o atrasado primeiro (`extintores.SITUACOES`)
_ORDEM_EXT = {"atrasado": 0, "perto": 1, "sem_validade": 2, "em_dia": 3}


def extintores(lista: list[dict], usinas: set[int], mes: date) -> dict:
    """Os extintores das usinas do cliente, por usina (10/11/2026, entrega 2). `lista`: os extintores da tela da Segurança
    já sem os excluídos (`decisoes.separar`), com a situação de agora (`extintores.linha`). O mês do topo conta as
    conferências feitas nele e as validades que vencem nele; a situação é a de agora (o livro guarda só a última
    conferência de cada extintor). Fica de fora o que é da Grid: quem conferiu, técnicos, responsável, a informação
    adicional do técnico, os não reconhecidos, as edições e os pedidos de ronda da Segurança, as fotos e os relatórios."""
    from ..hseq import extintores as EXT
    meus = [x for x in lista or [] if x.get("usina_id") in usinas]
    por_usina: dict[int, dict] = {}
    for x in meus:
        rot, tom = EXT.SITUACOES.get(x.get("situacao"), ("", "neutro"))
        st, st_tom = EXT.STATUS_TST.get(x.get("status") or "", ("", "neutro"))
        u = por_usina.setdefault(x["usina_id"], {"uid": x["usina_id"], "usina": x.get("usina") or "", "itens": []})
        u["itens"].append({"ext": x.get("ext") or "", "local": x.get("local") or "", "posicao": x.get("posicao") or "",
                           "classe": x.get("classe") or "", "peso": x.get("peso"), "recarga": x.get("val2") or "",
                           "hidrostatico": x.get("val3") or "", "conferencia": x.get("conferencia"),
                           "situacao": rot, "tom": tom, "chave": x.get("situacao") or "", "status": st,
                           "status_tom": st_tom})
    linhas = []
    for u in por_usina.values():
        u["itens"].sort(key=lambda i: (_ORDEM_EXT.get(i["chave"], 9), i["ext"]))
        u["n"] = len(u["itens"])
        u["atrasados"] = sum(1 for i in u["itens"] if i["chave"] == "atrasado")
        u["perto"] = sum(1 for i in u["itens"] if i["chave"] == "perto")
        u["sem_validade"] = sum(1 for i in u["itens"] if i["chave"] == "sem_validade")
        confs = [i["conferencia"] for i in u["itens"] if i["conferencia"]]
        u["ultima"] = max(confs) if confs else None
        linhas.append(u)
    linhas.sort(key=lambda u: (-u["atrasados"], -u["perto"], u["usina"]))
    vencem = sum(1 for x in meus for f in (x.get("fim2"), x.get("fim3"))
                 if isinstance(f, date) and (f.year, f.month) == (mes.year, mes.month))
    return {"linhas": linhas, "n": len(meus), "usinas": len(linhas),
            "atrasados": sum(u["atrasados"] for u in linhas), "perto": sum(u["perto"] for u in linhas),
            "conferidos_mes": sum(1 for x in meus if _no_mes(x.get("conferencia"), mes)), "vencem_mes": vencem}


# ── Almoxarifado (PCM) ───────────────────────────────────────────────────────────────────────────────────────────────
_SIT_PECA = {"abaixo": ("abaixo do mínimo", "critico", 0), "no_limite": ("no limite", "alerta", 1),
             "saldo_unitario": ("saldo unitário", "alerta", 2), "zerada": ("zerada", "neutro", 3),
             "sem_minimo": ("sem mínimo", "neutro", 3), "ok": ("em dia", "ok", 4),
             "nao_informado": ("saldo não informado", "neutro", 5)}


def almoxarifado(d: dict, usinas: set[int], mes: date) -> dict:
    """O almoxarifado de cada usina do cliente (10/11/2026, entrega 2): o saldo de agora (o último ciclo da varredura do
    App) e as peças que saíram nas OS no mês do topo. `d`: a conta da tela do PCM (`pcm.almoxarifado.montar`). O
    almoxarifado mora debaixo da usina no Fracttal (1 almoxarifado = 1 usina): o que não ligou a uma usina fica de fora.
    Sem custo, valor, criticidade, curva, as avariadas, as recusas e o inventário (é a gestão do PCM)."""
    linhas = [x for x in (d or {}).get("linhas") or [] if x.get("usina_id") in usinas and not x.get("avariada")]
    por: dict[str, dict] = {}
    for x in linhas:
        rot, tom, ordem = _SIT_PECA.get(x.get("situacao"), ("", "neutro", 9))
        a = por.setdefault(x["id_almox"], {"id": x["id_almox"], "nome": x.get("almox") or "",
                                           "usina": x.get("usina") or "", "pecas": [], "abaixo": 0, "no_limite": 0,
                                           "saidas": []})
        a["pecas"].append({"codigo": x.get("codigo") or "", "nome": x.get("nome") or "",
                           "unidade": x.get("unidade") or "", "saldo": x.get("saldo"), "minimo": x.get("minimo"),
                           "situacao": rot, "tom": tom, "ordem": ordem})
        a["abaixo"] += x.get("situacao") == "abaixo"
        a["no_limite"] += x.get("situacao") in ("no_limite", "saldo_unitario")
    for c in (d or {}).get("consumo") or []:
        a = por.get(c.get("id_almox"))
        dia = _iso_do_id(c.get("data_id"))
        if a is None or c.get("situacao") != "lançada" or not _no_mes(dia, mes):
            continue
        a["saidas"].append({"dia": dia, "os": c.get("os") or "", "codigo": c.get("codigo") or "",
                            "nome": c.get("nome") or "", "quantidade": c.get("quantidade")})
    out = []
    for a in por.values():
        a["pecas"].sort(key=lambda p: (p["ordem"], p["codigo"]))
        a["saidas"].sort(key=lambda s: (s["dia"], s["os"]), reverse=True)
        out.append(a)
    out.sort(key=lambda a: (-a["abaixo"], -a["no_limite"], a["usina"], a["nome"]))
    return {"almoxarifados": out, "n": len(out), "pecas": len(linhas),
            "abaixo": sum(a["abaixo"] for a in out), "no_limite": sum(a["no_limite"] for a in out),
            "saidas_mes": sum(len(a["saidas"]) for a in out),
            "saldo_de": ((d or {}).get("ciclo") or {}).get("fim") or ""}


def _iso_do_id(v) -> str:
    """20261012 -> "2026-10-12" (vazio se não for uma data)."""
    s = str(v or "").strip()
    return f"{s[:4]}-{s[4:6]}-{s[6:8]}" if len(s) == 8 and s.isdigit() else ""


# ── Ocorrências (COS) ────────────────────────────────────────────────────────────────────────────────────────────────
_GERACAO = {"sim": ("Sim", "critico"), "conferir": ("a confirmar", "alerta")}


def usina_do_cos(b, catalogo) -> tuple:
    """(`usina_de(código do COS)` -> usina_id ou None, {as usinas que o COS consegue ligar}). Primeiro o código do cadastro,
    pela regra da casa (`dados.equipamento.usina_do_codigo`). Sem ele, o item-raiz da usina no catálogo do Fracttal: o COS
    escreve o código dele ("BETA-SRZ100"), e a descrição é o nome inteiro ("Beta - Serra Azul - MT"), que o de-para do
    cadastro já liga. Medido em 22/12/2026: 21 usinas mobilizadas estão sem código no cadastro (as 4 da Apolo e 12 da E1
    entre elas), e com isto 17 ligam; só pelo código, a tela da Apolo diria "nenhuma ocorrência" com 41 no banco. É a
    DESCRIÇÃO do item, e não a `usina` dele, que o catálogo tira do fim do código (o mesmo em dois clientes). Ela traz o
    ENDEREÇO da usina depois da sigla do estado, e o corte é o do catálogo: sem ele nenhuma ligava por aqui (27/12/2026: o
    COS alcançava 140 das 210 usinas da lista do Pocket; com ele, 206, e nenhum código mudou de usina)."""
    from ..dados import equipamento as EQ
    from ..torres.oscreator import ponte
    nome_de = ponte.modulo_do_clone("ativos_foto")._nome_no_caminho
    idx = EQ.IndiceUsinas(b.usinas)
    raiz = {}
    for a in getattr(catalogo, "lista", None) or ():
        if a.get("tipo") == "Usina" and a.get("code"):
            uid = b.lig.usina_do_fracttal(nome_de(a.get("description"), usina=True))
            if uid:
                raiz.setdefault(EQ.canon(a["code"]), set()).add(uid)
    raiz = {c: next(iter(ids)) for c, ids in raiz.items() if len(ids) == 1}

    def usina_de(cod):
        return EQ.usina_do_codigo(cod, idx)[0] or raiz.get(EQ.canon(cod))
    com_codigo = {u.get("usina_id") for u in b.usinas if usina_de(u.get("codigo")) == u.get("usina_id")}
    return usina_de, com_codigo | set(raiz.values())


def ocorrencias(itens: list[dict], usina_de, usinas: set[int], nomes: dict) -> dict:
    """As Ocorrências do cliente (22/12/2026, Levi: "Pode seguir com as ocorrências"), no formato da tela do COS: as em
    andamento no alto e as normalizadas do mês, na ordem em que o painel as dá. `itens`: os do `cos.normalizacoes.painel`;
    `usina_de(código)`: o usina_id do cadastro (`usina_do_cos`: código de duas usinas não liga, e a ocorrência fica de
    fora, em vez de aparecer para o cliente errado); `nomes`: o nome do cadastro. Fica de fora o que é
    da Grid: operador, técnico, o texto livre do turno (ação, descrição, notas e resumo), quem registrou a volta, o estado
    da OS no Fracttal e a conferência."""
    linhas = []
    for i in itens or []:
        delas = [u for u in _usinas_da_ocorrencia(i, usina_de) if u in usinas]
        if not delas:
            continue
        aberta = i.get("situacao") == "andamento"
        if aberta:
            ger = _GERACAO.get(i.get("geracao"))
        else:
            ger = {True: ("Sim", "critico"), False: ("Não", "ok")}.get(i.get("geracao_parou"))
        eq = i.get("equipamentos") or []
        linhas.append({"usina": ", ".join(nomes.get(u) or i.get("usina") or "" for u in delas), "usinas": delas,
                       "os": i.get("os") or "", "andamento": aberta,
                       "tempo": i.get("fora_txt") or "—", "hora_real": aberta or bool(i.get("hora_real")),
                       "inicio": i.get("inicio"), "volta": i.get("volta"),
                       "etapa": (i.get("etapa") or "") if aberta else "", "falha": i.get("falha") or "",
                       "equipamentos": ", ".join(eq[:2]) + (f" e mais {len(eq) - 2}" if len(eq) > 2 else ""),
                       "equip_todos": ", ".join(eq), "protecoes": ", ".join(i.get("protecoes") or []),
                       "lista_protecoes": list(i.get("protecoes") or []), "geracao": ger, "fora": i.get("fora")})
    return resumo_das_ocorrencias(linhas)


def resumo_das_ocorrencias(linhas: list[dict]) -> dict:
    fechadas = [x for x in linhas if not x["andamento"]]
    tempos = [x["fora"] for x in fechadas if x["hora_real"] and x["fora"] is not None]
    from ..cos.normalizacoes import duracao
    return {"linhas": linhas, "andamento": len(linhas) - len(fechadas), "normalizadas": len(fechadas),
            "mediana": duracao(median(tempos)) if tempos else "—",
            "usinas": len({u for x in linhas for u in x["usinas"]})}


def _usinas_da_ocorrencia(i: dict, usina_de) -> list:
    """As usinas da ocorrência: a do código ou, no código que o COS usa para um grupo (`normalizacoes_banco.CONJUNTOS`, as
    Pharmas), as do grupo, pela cabine quando ela veio. Medido em 22/12/2026: o código do grupo não é de nenhuma usina no
    cadastro, e as ocorrências dele não apareciam para o cliente."""
    from ..cos import normalizacoes_banco as NB
    from ..dados import equipamento as EQ
    cod = EQ.canon(i.get("usina_codigo"))
    partes = NB.CONJUNTOS.get(cod)
    if not partes:
        return [usina_de(i.get("usina_codigo"))]
    citadas = {NB._na_usina(cod, e, partes)[0] for e in i.get("equipamentos_codigos") or ()}
    return [usina_de(partes[n]) for n in sorted(partes) if not citadas or None in citadas or n in citadas]


# os filtros da tela (22/12/2026, Levi: "Eu quero mais filtros nas partes de ocorrências"): (o nome no endereço, o rótulo,
# "sem filtro", se marca vários). A conta é a mesma no static/cliente-ocorrencias.js; aqui, para o Excel
FILTROS_OCORRENCIAS = (("situacao", "Situação", "Todas", False), ("usina", "Usina", "Todas", True),
                       ("falha", "Tipo de falha", "Todos", True), ("protecao", "Proteção", "Todas", True),
                       ("geracao", "Geração parou", "Todas", False))
_SITUACAO = {"andamento": "Em andamento", "normalizada": "Normalizada"}


def chaves_da_ocorrencia(x: dict) -> dict:
    """O que cada filtro olha na linha, em texto (a tela leva em `data-<filtro>`, separado por "|")."""
    return {"situacao": ["andamento" if x["andamento"] else "normalizada"], "usina": [str(u) for u in x["usinas"]],
            "falha": [x["falha"]] if x["falha"] else [], "protecao": x["lista_protecoes"],
            "geracao": [x["geracao"][0]] if x["geracao"] else []}


def opcoes_das_ocorrencias(linhas: list[dict], nomes: dict, usinas=()) -> dict:
    """{filtro: [(valor, rótulo, quantas)]} com o que existe na lista, em ordem alfabética. `usinas`: as do gráfico, que
    entram mesmo sem ocorrência, porque o clique nele é o filtro da usina."""
    out = {}
    for chave, *_ in FILTROS_OCORRENCIAS:
        n = defaultdict(int)
        for x in linhas:
            for v in chaves_da_ocorrencia(x)[chave]:
                n[v] += 1
        if chave == "usina":
            for u in usinas:
                n[str(u)] += 0
        rot = {"situacao": lambda v: _SITUACAO[v], "usina": lambda v: nomes.get(int(v)) or v}.get(chave, str)
        out[chave] = sorted(((v, rot(v), q) for v, q in n.items()), key=lambda o: _norm(o[1]))
    return out


def _norm(s) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", str(s or "")) if not unicodedata.combining(c)).lower().strip()


def busca_da_ocorrencia(x: dict) -> str:
    return _norm(" ".join([x["usina"], x["falha"], x["equip_todos"], x["protecoes"], x["os"]]))


def filtrar_ocorrencias(linhas: list[dict], pedido: dict, dia: str = "", busca: str = "") -> list[dict]:
    """As linhas que passam nos filtros `pedido` ({filtro: [valores]}, vazio = todos), no texto e no `dia` (AAAA-MM-DD: a
    ocorrência que estava aberta em algum momento dele)."""
    q, out = _norm(busca), []
    for x in linhas:
        tem = chaves_da_ocorrencia(x)
        if any(v and not set(v) & set(tem[k]) for k, v in pedido.items()) or (q and q not in busca_da_ocorrencia(x)):
            continue
        if dia and not (x["inicio"] and f"{x['inicio']:%Y-%m-%d}" <= dia and (not x["volta"] or dia <= f"{x['volta']:%Y-%m-%d}")):
            continue
        out.append(x)
    return out
