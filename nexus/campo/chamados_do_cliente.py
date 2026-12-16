"""Os chamados de equipamento para o cliente (16/12/2026): o número do Comando e a tela Chamados do Modo cliente.

Levi, 16/12/2026, olhando o Modo cliente da Athon: "Troca os chamados na distribuidora por chamados mesmo, chamados em
equipamentos. E eu quero também uma parte só de chamados para o cliente, para ele acompanhar [...] Na parte de chamados
a gente colocou um relatório novo, onde ao clicar na usina já aparece todo o histórico de status, comentários. Tenta
trazer um pouco dessa visão para o cliente."

A tela dona é Chamados › Garantias (o quadro Acompanhamento de chamados do OS Creator). Nada é contado de novo:
- **o quadro** é a cópia que o OS Creator guarda para todos (a cópia "TODOS" do `rotas_acomp`, a mesma do Início do setor
  Chamados, `nexus/inicio/chamados.py`), remontado pela função da tela (`acomp_web.montar_quadro`), com as observações
  da equipe do banco (`chamados_obs_store`). NADA vai ao Fracttal: o cliente não tem sessão lá, e quem relê o quadro é a
  tela da Grid. Sem cópia (ninguém abriu Garantias neste servidor desde que ele subiu), a tela diz "sem leitura", nunca
  zero;
- **a página** traz a visão do relatório que a analista manda ao cliente (`relatorio_chamados.dados`, 16/12/2026): Em
  andamento e Concluídos, com quem está e o histórico de status e comentários de cada chamado, o MESMO conteúdo do
  e-mail, no desenho das telas do cliente (`campo/chamados_cliente.html`);
- **a usina** de cada cartão liga ao cadastro pelo nome do Fracttal ("Cliente - Usina - UF", o de-para da
  `campo.responsaveis.Nomes`) e, sem ele, pelo nome curto. O cliente só vê os cartões das usinas DELE; o cartão do
  cliente que não ligou a nenhuma usina fica de fora e é contado (`sem_usina`), para a conferência.
"""
from __future__ import annotations

from ..dados import fatos as D

ABERTAS = ("chegou", "ticket")          # as colunas em andamento do quadro; "fim" = os concluídos (90 dias)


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
    if not isinstance(d, dict) or idade is None:
        return {"ok": False, "motivo": "O quadro de chamados ainda não foi lido neste servidor."}
    lista, ultimas, fins, status, erro_obs = IC._observacoes(app, obs_store)
    q = aw.montar_quadro(d.get("linhas") or [], d.get("tickets") or {}, ultimas, aw.agora_brt(), fins,
                         obs_lidas=not erro_obs, status=status)
    cartoes = [c for col in ("chegou", "ticket", "fim") for c in q["colunas"][col]]
    notas = {str(l.get("folio") or ""): l.get("note") or "" for l in d.get("linhas") or []}
    return {"ok": True, "cartoes": cartoes, "obs": lista, "notas": notas, "quando": str(d.get("quando") or ""),
            "erro_obs": erro_obs, "motivo": ""}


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


def do_cliente(cartoes: list[dict], usinas: set[int], nomes, catalogo=None) -> tuple[list[dict], int]:
    """(os cartões das usinas do cliente, cada um com o `uid`; quantos cartões não ligaram a usina nenhuma)."""
    out, sem_usina = [], 0
    for c in cartoes:
        uid = usina_do_cartao(c, nomes, catalogo)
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
    """O número do Comando: em andamento, quantos com o fabricante e os concluídos (90 dias, a coluna Finalizados)."""
    abertos = [c for c in cartoes if c.get("col") in ABERTAS]
    return {"n": len(abertos), "fabricante": sum(1 for c in abertos if c.get("geral") == "Fabricante"),
            "concluidos": sum(1 for c in cartoes if c.get("col") == "fim")}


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
    return d
