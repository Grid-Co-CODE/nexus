"""Os chamados de equipamento para o cliente (16/12/2026): o número do Comando e a tela Chamados do Modo cliente.

Levi, 16/12/2026, olhando o Modo cliente da Athon: "Troca os chamados na distribuidora por chamados mesmo, chamados em
equipamentos. E eu quero também uma parte só de chamados para o cliente, para ele acompanhar [...] Na parte de chamados
a gente colocou um relatório novo, onde ao clicar na usina já aparece todo o histórico de status, comentários. Tenta
trazer um pouco dessa visão para o cliente."

A tela dona é Chamados › Garantias (o quadro Acompanhamento de chamados do OS Creator). Nada é contado de novo:
- **o quadro** é a cópia que o OS Creator guarda para todos (a cópia "TODOS" do `rotas_acomp`, a mesma do Início do setor
  Chamados, `nexus/inicio/chamados.py`), remontado pela função da tela (`acomp_web.montar_quadro`), com as observações
  da equipe do banco (`chamados_obs_store`). NADA vai ao Fracttal: o cliente não tem sessão lá, e quem relê o quadro é a
  tela da Grid. Sem cópia (ninguém abriu Garantias neste servidor desde que ele subiu), valem os mesmos chamados do
  banco (`nexus_chamados · fato_chamado`, de hora em hora; `_do_banco`), sem os comentários da nota da retroativa; sem os
  dois, a tela diz "sem leitura", nunca zero;
- **a página** traz a visão do relatório que a analista manda ao cliente (`relatorio_chamados.dados`, 16/12/2026): Em
  andamento e Concluídos, com quem está e o histórico de status e comentários de cada chamado, o MESMO conteúdo do
  e-mail, no desenho das telas do cliente (`campo/chamados_cliente.html`);
- **a usina** de cada cartão é a que o banco já ligou àquela OS (`usinas_por_os`, 22/12/2026) e, na OS que o banco ainda
  não tem, a do nome do Fracttal ("Cliente - Usina - UF", o de-para da `campo.responsaveis.Nomes`) ou do nome curto. O
  caso que criou a regra (Levi: "chamados de equipamentos é 0 mesmo? [...] Chamados é muito importante"): o nome inteiro
  vem do catálogo de ativos, que fica na memória; sem ele, 72 dos 160 chamados da Thopen e os 76 da Athon não ligavam a
  usina nenhuma, e a conta saía menor sem avisar. O cliente só vê os cartões das usinas DELE; o cartão do
  cliente que não ligou a nenhuma usina fica de fora e é contado (`sem_usina`), para a conferência.
"""
from __future__ import annotations

from ..dados import fatos as D

ABERTAS = ("chegou", "ticket")          # as colunas em andamento do quadro; "fim" = os concluídos (90 dias)
# com quem está o chamado, na ordem da tela: (o valor no endereço, o do quadro, o nome do número, o da linha)
QUEM = (("fabricante", "Fabricante", "Com o fabricante", "Fabricante"), ("grid", "Grid", "Com a Grid", "Grid"),
        ("voce", "Cliente", "Com você", "Você"), ("espera", "Standby", "Em espera", "Em espera"),
        ("recebido", "Sem status", "Recebidos", "Recebido"))
# o tempo em aberto. Medido em 29/12/2026 nos chamados de verdade: a metade tem até uns 60 dias e um em cada quatro passa de 90
FAIXAS = (("30", "até 30", 30), ("60", "31 a 60", 60), ("90", "61 a 90", 90), ("mais", "mais de 90", None))


def _clone(app):
    """(rotas_acomp, acomp_web, chamados_obs_store, relatorio_chamados): os MESMOS módulos das telas do OS Creator."""
    from ..inicio import chamados as IC
    from ..torres.oscreator import ponte
    ra, aw, _al, obs_store = IC._clone(app)
    return ra, aw, obs_store, ponte.modulo_do_clone("os_web.relatorio_chamados")


def ler(app) -> dict:
    """O quadro de Garantias agora, sem pedir nada ao Fracttal: {"ok", "cartoes", "obs", "notas", "quando", "erro_obs",
    "motivo"}. `cartoes` = os cartões das colunas Chegaram, Ticket aberto e Finalizados (`acomp_web.cartao`)."""
    from ..inicio import chamados as IC
    ra, aw, obs_store, _rc = _clone(app)
    idade, d = ra._guardado_com_idade(("acomp", "TODOS"))
    lista, ultimas, fins, status, erro_obs = IC._observacoes(app, obs_store)
    if not isinstance(d, dict) or idade is None:
        cartoes = _do_banco(aw, status, {} if erro_obs else obs_store.ticket_registrado_por_os())
        if cartoes is None:
            return {"ok": False, "motivo": "O quadro de chamados ainda não foi lido neste servidor."}
        return {"ok": True, "cartoes": cartoes, "obs": lista, "notas": {}, "quando": "", "erro_obs": erro_obs, "motivo": "",
                "do_banco": True}
    q = aw.montar_quadro(d.get("linhas") or [], d.get("tickets") or {}, ultimas, aw.agora_brt(), fins,
                         obs_lidas=not erro_obs, status=status)
    cartoes = [c for col in ("chegou", "ticket", "fim") for c in q["colunas"][col]]
    notas = {str(l.get("folio") or ""): l.get("note") or "" for l in d.get("linhas") or []}
    return {"ok": True, "cartoes": cartoes, "obs": lista, "notas": notas, "quando": str(d.get("quando") or ""),
            "erro_obs": erro_obs, "motivo": ""}


def _do_banco(aw, status: dict, tickets: dict) -> list[dict] | None:
    """Os cartões pelo fato do banco (`campo.responsaveis.LIVRO_CHAMADOS`), na forma do `acomp_web.cartao`, para quando a
    cópia do quadro não está neste servidor; None sem o livro publicado. A coluna é a do quadro: em processo, em
    andamento; em verificação ou concluído, nos finalizados. `status` = as trocas feitas na tela, que valem por cima do
    publicado; `tickets` = os que o Nexus registrou."""
    from . import responsaveis as R
    from . import visao
    linhas = visao._livro(R.LIVRO_CHAMADOS, R.ABA_CHAMADOS)
    if not linhas:
        return None
    nome_equip = {D._id(r.get("equipamento_id")): str(r.get("descricao") or "")
                  for r in visao._livro(R.LIVRO_EQUIP, R.ABA_EQUIP) if D._id(r.get("equipamento_id"))}
    hoje, out = aw.agora_brt().date(), []
    for r in linhas:
        sit, os_ = str(r.get("situacao") or ""), D._id(r.get("os"))
        if not os_ or sit not in ("aberto", "verificacao", "concluido"):
            continue
        k = str(os_)
        ini, fim = R._dia_do_id(r.get("data_id_abertura")), R._dia_do_id(r.get("data_id_fim"))
        st = aw.STATUS_CONCLUIDO if sit == "concluido" else str(status.get(k, r.get("status")) or "").strip()
        codigo = str(r.get("codigo_ativo") or "")
        out.append({"folio": k, "col": "chegou" if sit == "aberto" else "fim", "cliente": "", "usina": "", "code": codigo,
                    "ativo_nome": R.nome_do_ativo(nome_equip.get(D._id(r.get("equipamento_id"))), codigo),
                    "marca": str(r.get("fabricante") or ""), "tipo": str(r.get("componente") or ""),
                    "ticket": str(tickets.get(k) or ""), "status_ch": st, "geral": aw.status_geral(st),
                    "dias": max(0, (hoje - ini).days) if ini else None, "chegou": f"{ini:%d/%m/%Y}" if ini else "",
                    "fim_iso": fim.isoformat() if fim else "", "retroativa": False})
    return out


def usinas_por_os() -> dict[str, int]:
    """{nº da OS: o usina_id que o banco já ligou} (`nexus_chamados · fato_chamado`); {} sem o banco (valem os nomes)."""
    from . import responsaveis as R
    from . import visao
    try:
        return {str(D._id(r.get("os"))): D._id(r.get("usina_id"))
                for r in visao._livro(R.LIVRO_CHAMADOS, R.ABA_CHAMADOS) if D._id(r.get("os")) and D._id(r.get("usina_id"))}
    except Exception:       # noqa: BLE001 — sem o livro, liga pelo nome do cartão, como antes
        return {}


def _catalogo():
    """O catálogo de ativos do OS Creator (`ativos_central.atual()`, o da memória, sem rede), ou None."""
    try:
        from ..torres.oscreator import ponte
        return ponte.modulo_do_clone("ativos_central").atual()
    except Exception:       # noqa: BLE001 — sem o catálogo, liga pelo nome do cartão
        return None


def usina_do_cartao(c: dict, nomes, catalogo=None) -> int | None:
    """O usina_id do cadastro do cartão. O cartão traz a usina CURTA ("Timon 1"), que não é o nome do cadastro ("Timon
    100"); quem liga é o nome inteiro do Fracttal ("Athon - Timon 1 - MA", o de-para "Fracttal · Classificação 1"), que
    vem do catálogo de ativos pelo código do ativo do cartão. Sem catálogo ou sem o código nele, tenta o "Cliente -
    Usina" e o nome curto. `nomes` = `campo.responsaveis.Nomes`."""
    cli, usi = str(c.get("cliente") or "").strip(), str(c.get("usina") or "").strip()
    tentativas = []
    a = (catalogo.por_codigo.get(str(c.get("code") or "").strip()) if catalogo is not None else None) or {}
    if str(a.get("usina") or "").strip():
        tentativas.append(str(a["usina"]).strip())
    if usi and usi != "—":
        tentativas += ([f"{cli} - {usi}"] if cli and cli != "—" else []) + [usi]
    for nome in tentativas:
        uid, _como = nomes.usina(nome, fracttal=nome)
        if uid:
            return D._id(uid)
    return None


def do_cliente(cartoes: list[dict], usinas: set[int], nomes, catalogo=None, da_os=None) -> tuple[list[dict], int]:
    """(os cartões das usinas do cliente, cada um com o `uid`; quantos cartões não ligaram a usina nenhuma). `da_os` =
    `usinas_por_os()`: a usina que o banco já ligou à OS vale antes do nome."""
    out, sem_usina = [], 0
    for c in cartoes:
        uid = (da_os or {}).get(str(c.get("folio") or "")) or usina_do_cartao(c, nomes, catalogo)
        if uid is None:
            sem_usina += 1
        elif uid in usinas:
            out.append(dict(c, uid=uid))
    return out, sem_usina


def por_usina(cartoes: list[dict]) -> dict[int, list[dict]]:
    """{usina_id: os chamados EM ANDAMENTO da usina}, o mais antigo primeiro (o Comando: a coluna e o detalhe)."""
    out: dict[int, list[dict]] = {}
    for c in cartoes:
        if c.get("col") in ABERTAS:
            out.setdefault(c["uid"], []).append({
                "os": c.get("folio") or "", "ativo": c.get("ativo_nome") or c.get("code") or "",
                "marca": c.get("marca") or "", "status": c.get("status_ch") or "Sem status",
                "com": c.get("geral") or "", "dias": c.get("dias")})
    for lst in out.values():
        lst.sort(key=lambda x: -(x["dias"] if isinstance(x["dias"], int) else -1))
    return out


def numeros(cartoes: list[dict]) -> dict:
    """O número do Comando: em andamento e quantos com o fabricante. Os concluídos ficam na tela Chamados (22/12/2026,
    Levi: "essa parte de concluída, eu não vejo necessidade de aparecer")."""
    abertos = [c for c in cartoes if c.get("col") in ABERTAS]
    return {"n": len(abertos), "fabricante": sum(1 for c in abertos if c.get("geral") == "Fabricante")}


def _faixa(dias) -> str:
    """A faixa do tempo em aberto; "" sem a data de abertura (o chamado fica na lista e fora do quadro das faixas)."""
    if not isinstance(dias, int):
        return ""
    return next(f for f, _nome, ate in FAIXAS if ate is None or dias <= ate)


def mural(d: dict, *, ver: str = "", com: str = "", faixa: str = "", aberta: str = "") -> dict:
    """O dashboard dos Chamados do cliente (29/12/2026, Levi: "Quero uma visão de chamados parecido com o de rondas"), sobre
    o que o `relatorio` devolveu. Nada é contado de novo: os números, a lista e o quadro saem dos mesmos chamados.
    - os números do alto olham todos os chamados, e nunca o filtro: são eles que filtram. Os "com quem" somam o em andamento;
      os que não têm chamado somem, menos os três de sempre (fabricante, Grid e você);
    - `linhas`: o em andamento do filtro, o mais antigo primeiro, ou os concluídos (`ver` = "fim"), o mais novo primeiro;
    - `matriz`: com quem × há quanto tempo está em aberto; também não olha o filtro, porque a casa é o filtro;
    - `ultimas`: a última atualização de cada chamado do filtro, a mais nova primeiro;
    - `aberta`: o chamado que o endereço pede (`?os=`, do Comando). Ele vence os filtros: a lista mostra a situação dele.
    Valor fora da lista cai no padrão."""
    abertos, fim = d["abertos"], d["concluidos"]
    slug = {quadro: s for s, quadro, _n, _l in QUEM}
    com = com if com in slug.values() else ""
    faixa = faixa if faixa in {f for f, _n, _a in FAIXAS} else ""
    if aberta and any(x["os"] == aberta for x in abertos + fim):
        com, faixa, ver = "", "", "fim" if any(x["os"] == aberta for x in fim) else ""
    ver = "fim" if ver == "fim" else ""
    if ver:
        com = faixa = ""
    na_linha = {quadro: nome for _s, quadro, _n, nome in QUEM}

    def linha(x):
        return dict(x, quem=slug.get(x["com"], "recebido"), com_nome=na_linha.get(x["com"], "Recebido"), faixa=_faixa(x["dias"]))
    todos = [linha(x) for x in abertos]
    do_filtro = [x for x in todos if (not com or x["quem"] == com) and (not faixa or x["faixa"] == faixa)]
    do_filtro.sort(key=lambda x: (-(x["dias"] if isinstance(x["dias"], int) else -1), x["usina"], x["os"]))
    conta = {s: sum(1 for x in todos if x["quem"] == s) for s in slug.values()}
    casas = [{"quem": s, "nome": nome, "casas": [(f, sum(1 for x in todos if x["quem"] == s and x["faixa"] == f)) for f, _n, _a in FAIXAS]}
             for s, _q, _n, nome in QUEM if conta[s]]
    return {"ver": ver, "com": com, "faixa": faixa, "n": len(todos), "concluidos": len(fim),
            "usinas": len({x.get("uid") or x["usina"] for x in todos}),
            "quem": [{"quem": s, "nome": nome, "n": conta[s]} for s, _q, nome, _l in QUEM if conta[s] or s in ("fabricante", "grid", "voce")],
            "linhas": sorted((linha(x) for x in fim), key=lambda x: x.get("fechado") or "", reverse=True) if ver else do_filtro,
            "maior": max((x["dias"] for x in todos if isinstance(x["dias"], int)), default=0) or 1,
            "matriz": {"linhas": casas, "maior": max((n for c in casas for _f, n in c["casas"]), default=0) or 1},
            "ultimas": sorted((x for x in do_filtro if x["cm"]), key=lambda x: x.get("cdi") or "", reverse=True)}


def relatorio(app, cartoes: list[dict], leitura: dict, nome_de=None) -> dict:
    """Os dados da página do relatório das Garantias (`relatorio_chamados.dados`: em andamento, concluídos, o histórico
    de status e comentários de cada chamado) só com os cartões do cliente. `nome_de` = {usina_id: o nome do cadastro}:
    a usina sai com o nome que o cliente conhece (o mesmo das outras telas dele), não o curto do Fracttal."""
    _ra, aw, _obs, rc = _clone(app)
    uid_de = {str(c.get("folio") or ""): c.get("uid") for c in cartoes}
    d = rc.dados(cartoes, None, aw.agora_brt(), leitura.get("obs") or [], leitura.get("notas") or {},
                 leitura.get("quando") or "")
    for x in d["abertos"] + d["concluidos"]:
        uid = uid_de.get(x["os"])
        x["uid"] = uid
        if nome_de and nome_de.get(uid):
            x["usina"] = nome_de[uid]
    com = {}
    for x in d["abertos"]:
        com[x["com"]] = com.get(x["com"], 0) + 1
    d["com_quem"] = com
    d["resumido"] = bool(leitura.get("do_banco"))       # sem a nota das OS: faltam os comentários antigos, e a tela diz
    return d
