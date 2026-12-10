"""As contas da página "Minha equipe" (Usinas 360° > Visão do responsável), todas puras: sem Flask, sem banco, sem rede.
O `hoje` e os ligadores (usina, pessoa, usina do Fracttal) entram de fora, para a rota ligar e o teste dublar.

Por que existe (Levi, 30/11/2026): o supervisor (Responsável O&M) quer ver o kanban da semana do PCM só das usinas DELE,
mais as OS pausadas, as rondas, o backlog e o que está atrasado. O recorte é pela USINA do cadastro, nunca pelo
`responsavel` da linha do PCM (desde 09/10/2026 é o gestor de contrato) nem pelo `cluster` (pode vir vazio).

Rodada 3 (Levi, 01/12/2026: "Essa visão de equipe é voltada para campo, voltada para tempo real"): as horas por estado e
as pendências (com as em verificação) saíram; entraram as Tarefas atrasadas (a régua da Visão do gestor, tarefa a
tarefa) e as rondas de cada técnico (a régua das Últimas rondas, que saiu como bloco)."""
from __future__ import annotations

import unicodedata
from datetime import date
from typing import Callable

from ..pcm import quadro as Q
from . import visao
# a régua de "Atrasada" da Visão do gestor (Levi, 01/12/2026: "trocar por tarefas atrasadas"): a MESMA função, sem cópia
from .visao_gestor import _cancelada, _dia, situacao_da_tarefa
# a mesma régua do Painel: nunca, sem_ronda, longa_pendente, em_dia, sem_dado
from .painel_responsavel import _situacao_da_ronda


def _sem_acento(s: str) -> str:
    return unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower()


def _dias_ronda(u: dict):
    d = (u.get("ronda") or {}).get("dias")
    return d if isinstance(d, (int, float)) and d < 999 else None


def usinas_do_responsavel(usinas: list[dict], responsavel: str) -> list[dict]:
    """As linhas da Visão em que ele é o Responsável O&M (a mesma chave que a Visão do responsável usa)."""
    return [u for u in usinas if u.get("responsavel") == responsavel]


TODAS_AS_USINAS = "Todas as usinas"


def _chave_usina(s) -> str:
    return " ".join(_sem_acento(str(s or "")).split())


def usina_pedida(usinas: list[dict], pedida: str) -> tuple[dict | None, str]:
    """(a usina dele escolhida no filtro, o texto pedido que não é dele). Levi, 01/12/2026: "eu quero um filtro para a
    usina, com a lista no estilo grid". Casa pelo nome, sem acento e sem caixa, só com as usinas DELE; "Todas as usinas"
    ou vazio tiram o filtro. O nome que não é de usina dele sai do filtro e volta para o aviso ao lado do campo (como a
    equipe que não é dele): nunca uma página vazia por isso."""
    t = _chave_usina(pedida)
    if not t or t == _chave_usina(TODAS_AS_USINAS):
        return None, ""
    achada = next((u for u in usinas if _chave_usina(u.get("usina")) == t), None)
    return (achada, "") if achada else (None, " ".join(str(pedida).split())[:80])


def nomes_das_usinas(usinas: list[dict]) -> list[str]:
    """As usinas do filtro, pelo nome (sem acento), sem repetir."""
    return sorted({u["usina"] for u in usinas if u.get("usina")}, key=_chave_usina)


def fora_da_programacao(linhas: list[dict], usinas: list[dict],
                        usina_de: Callable[[str, str], int | None]) -> tuple[list[dict], int]:
    """(as linhas do painel Fora da programação do PCM que são das `usinas`, quantas não ligam a usina nenhuma do
    cadastro). Levi, 01/12/2026: "eu também quero que apareça as OS que estão fora da programação". A usina da linha (o
    texto da marca ou da Gestão PCM, o nome do Fracttal) liga pelo MESMO ligador do recorte da semana (`lig.usina`, o
    de-para do Fracttal e depois o código do ativo); a que não liga não é de ninguém: sai e é contada, como o `sem_usina`
    do kanban. A mais antiga em cima (pelo `desde` do motivo)."""
    nome = {u["usina_id"]: u["usina"] for u in usinas}
    saida, sem_usina = [], 0
    for l in linhas:
        uid = usina_de(l.get("usina") or "", l.get("codigo") or "")
        if uid is None:
            sem_usina += 1
            continue
        if uid in nome:
            saida.append({"os": str(l.get("os") or ""), "usina_id": uid, "usina": nome[uid],
                          "tarefa": l.get("tarefa") or "", "motivo": l.get("motivo") or "", "tira": bool(l.get("tira")),
                          "do_app": bool(l.get("do_app")), "quem": l.get("quem_mostra") or "",
                          "dias": l.get("dias"), "desde": l.get("desde") or "",
                          # o item da marca: o "Voltar para a programação" tira o motivo por ele (rodada 3, 01/12/2026)
                          "item_id": l.get("item_id") or "",
                          # o dd/mm do "desde" (o `desde_txt` do painel do PCM já está na hora de Brasília)
                          "desde_dm": str(l.get("desde_txt") or "")[:5]})
    return sorted(saida, key=lambda x: (not x["desde"], x["desde"], x["os"])), sem_usina


def recortar_semana(sem: dict, uids: set[int], usina_de: Callable[[str, str], int | None],
                    pessoa_de: Callable[[str], int | None]) -> tuple[dict, int]:
    """A semana do PCM só com as usinas `uids` (cópia; a original não muda), cada linha com `_uid` e `_tid`. Levi,
    30/11/2026: "só as usinas dele". A linha sem usina do cadastro não tem como ser de ninguém: sai e é contada, para a
    tela dizer quantas ficaram de fora em vez de sumir com elas calada. A de `cluster` vazio NÃO some: o recorte não olha
    a equipe."""
    fora = 0
    novo = dict(sem)
    for chave in ("rows", "pendentes"):
        saida = []
        for r in sem.get(chave) or ():
            uid = usina_de(r.get("usina") or "", r.get("codigo") or "")
            if uid is None:
                fora += 1
                continue
            if uid in uids:
                saida.append({**r, "_uid": uid, "_tid": pessoa_de(r.get("resp_os") or "")})
        novo[chave] = saida
    return novo, fora


def _por_dias(itens: list[dict], desempate: str) -> list[dict]:
    """O mais antigo em cima; sem número de dias por último."""
    return sorted(itens, key=lambda x: (x["dias"] is None, -(x["dias"] or 0), x.get(desempate) or ""))


def pausadas(rows: list[dict], usinas: list[dict], hoje: date, vigentes: set | None = None) -> list[dict]:
    """Uma linha por OS pausada: as do Quadro em "Pausada" e as `manutencao.todas_paradas` da Visão. A OS nas duas fica
    uma vez, com o motivo e os dias da parada (a do Quadro só diz "pausada no Fracttal", e a data dela não é confiável:
    não se inventa dias). A mais antiga em cima.

    `itens` (rodada 4, 01/12/2026): os itens das marcas do motivo da OS (o motivo do PCM ou a justificativa do App), os
    que o "Voltar para a programação" do menu da linha tira (Levi: "ao passar o mouse poderia aparecer os 3 pontos aqui,
    que ele clica e manda voltar para a programação"); vazio = pausada no Fracttal, sem motivo para tirar. `vigentes` =
    os itens que ainda têm motivo no livro de agora (`motivos.ids_vigentes`): a parada da cópia da Visão (até 5 min) cujo
    motivo acabou de sair não volta à lista; sem o livro (None), vale a Visão."""
    nome = {u["usina_id"]: u["usina"] for u in usinas}
    saida: dict[tuple, dict] = {}
    for r in rows:
        if Q.estado(r) != "Pausada" or r.get("_uid") is None:
            continue
        chave = (r["_uid"], str(r.get("os_id")))
        saida.setdefault(chave, {"os": str(r.get("os_id")), "usina_id": r["_uid"],
                                 "usina": nome.get(r["_uid"]) or r.get("usina") or "", "tarefa": r.get("tarefa") or "",
                                 "tecnico": r.get("resp_os") or "", "motivo": "pausada no Fracttal", "dias": None,
                                 "origem": "quadro", "itens": []})
    # a OS que o técnico pausou no Fracttal, com o motivo e o desde do App (10/12/2026, um supervisor: "to com
    # essa OS pausada pelo operador, mas na visão do supervisor consta como em execução"): a pausada que não está no Quadro
    # (a 15919, parada desde 09/10, saiu da programação) não aparecia aqui. A do Quadro ganha o motivo; a marca do PCM,
    # logo abaixo, vence as duas
    for u in usinas:
        for x in (u.get("manutencao") or {}).get("os_pausadas") or ():
            desde = x.get("desde")
            item = saida.setdefault((u["usina_id"], str(x["os"])), {
                "os": str(x["os"]), "usina_id": u["usina_id"], "usina": u["usina"], "tarefa": "", "tecnico": "",
                "motivo": "", "dias": None, "origem": "pausa_app", "itens": []})
            if not item.get("tarefa") and x.get("tarefa"):
                item["tarefa"] = x["tarefa"]
            item.update(motivo=str(x.get("motivo") or "").strip() or "pausada no Fracttal",
                        dias=(hoje - (desde.date() if hasattr(desde, "date") else desde)).days if desde else None)
    for u in usinas:
        for x in (u.get("manutencao") or {}).get("todas_paradas") or ():
            if vigentes is not None and x.get("item") and x["item"] not in vigentes:
                continue                    # o motivo já saiu do livro: a cópia da Visão ainda não sabe
            desde = x.get("desde")
            motivo = str(x.get("motivo") or "").strip() or "pausada sem motivo escrito"
            motivo += f" · por {x['quem']}" if x.get("quem") else ""
            item = saida.setdefault((u["usina_id"], str(x["os"])), {
                "os": str(x["os"]), "usina_id": u["usina_id"], "usina": u["usina"], "tarefa": "", "tecnico": "",
                "motivo": motivo, "dias": None, "origem": "parada", "itens": []})
            item.update(motivo=motivo, dias=(hoje - desde).days if desde else None, origem="parada")
            if x.get("item") and x["item"] not in item["itens"]:
                item["itens"].append(x["item"])
    return _por_dias(list(saida.values()), "os")


def rondas_pela_falta(usinas: list[dict]) -> list[dict]:
    """Levi, 30/11/2026: "Primeiro aparecer as que não tem rondas [...] E depois aparecer as que mais dia sem rondas".
    Primeiro as que nunca tiveram; depois as de `dias` conhecido, do maior para o menor (qualquer tipo); sem dado por
    último; empate pelo nome."""
    linhas = []
    for u in usinas:
        r = u.get("ronda") or {}
        linhas.append({"usina_id": u["usina_id"], "usina": u["usina"], "situacao": _situacao_da_ronda(u),
                       "dias": _dias_ronda(u), "ultima": r.get("ultima") or "", "tecnico": r.get("tecnico") or ""})

    def ordem(x):
        grupo = 0 if x["situacao"] == "nunca" else (1 if x["dias"] is not None else 2)
        return (grupo, -(x["dias"] or 0), _sem_acento(x["usina"]))
    return sorted(linhas, key=ordem)


# o filtro de tipo do Backlog (rodada 4; Levi, 01/12/2026: "Tem muita zeladoria em backlog administrativa [...] E ficar
# mostrando sem essas administrativas e zeladoria [...] se ele quiser ver, ele vai lá e filtra"): as duas primeiras
# opções da lista digitável; a 1ª é o padrão ao abrir (no navegador: sem JavaScript, o bloco mostra todas)
SEM_ADM_ZEL = "Sem administrativa e zeladoria"
TODOS_OS_TIPOS = "Todos os tipos"
# os tipos do Fracttal (`tasks_log_task_type_main`, como o `dados.fato_tarefa_os.TIPOS_TAREFA` os escreve) que o padrão tira
_ADM_ZEL = ("administrativa", "zeladoria")


def adm_ou_zeladoria(tipo) -> bool:
    """O tipo é Administrativa ou Zeladoria (sem acento e sem caixa; pelo começo, como o `pcm.quadro.classe_tipo` lê a
    zeladoria)."""
    return _chave_usina(tipo).startswith(_ADM_ZEL)


def tipos_do_backlog(itens: list[dict]) -> list[str]:
    """A lista do campo "Tipo" do Backlog: as duas opções fixas e um nome por tipo que aparece nele (sem acento e sem
    caixa: "ZELADORIA" é a "Zeladoria"; fica a grafia do 1º item, o mais velho), em ordem sem acento."""
    nomes: dict[str, str] = {}
    for it in itens:
        t = " ".join(str(it.get("tipo") or "").split())
        if t:
            nomes.setdefault(_chave_usina(t), t)
    return [SEM_ADM_ZEL, TODOS_OS_TIPOS] + [nomes[k] for k in sorted(nomes)]


def backlog(itens: list[dict], uids: set[int], usina_do_fracttal: Callable[[str], int | None]) -> list[dict]:
    """Os itens do Radar de Backlog das usinas dele, o mais velho em cima (cada um ganha `usina_id` e `adm`, a marca da
    administrativa e da zeladoria que o filtro de tipo esconde por padrão)."""
    saida = []
    for it in itens:
        uid = usina_do_fracttal(it.get("usina") or "")
        if uid in uids:
            saida.append({**it, "usina_id": uid, "adm": adm_ou_zeladoria(it.get("tipo"))})
    return sorted(saida, key=lambda x: -(Q._num(x.get("dias"))))


def atrasadas_da_gestao(tarefas: list[dict], hoje: date) -> list[dict]:
    """As tarefas atrasadas de TODAS as usinas na Gestão PCM, compactas (a conta sobre as ~14 MB de tarefas fica guardada
    pela tela enquanto a cópia não muda). Levi, 01/12/2026: "Seria interessante trocar por tarefas atrasadas". A régua é
    a da Visão do gestor, `situacao_da_tarefa` == "Atrasada": programada antes de hoje e não finalizada nem pausada (a
    pausada fica no bloco das OS pausadas); a cancelada sai. `usina_fr` é o nome do Fracttal (a ligação é de quem chama)."""
    out = []
    for t in tarefas or ():
        if _cancelada(t) or situacao_da_tarefa(t, hoje) != "Atrasada":
            continue
        prog = _dia(t.get("dataProg"))
        out.append({"os": str(t.get("os") or "").strip(), "usina_fr": str(t.get("usina") or ""),
                    "tarefa": str(t.get("tarefa") or ""), "cluster": str(t.get("cluster") or ""),
                    "prog": prog, "dias": (hoje - prog).days})
    return out


def tarefas_atrasadas(itens: list[dict], usinas: list[dict], usina_de: Callable[[str], int | None],
                      fora_os: set, q: str = "") -> list[dict]:
    """As tarefas atrasadas (`atrasadas_da_gestao`) das `usinas` (as dele, com a equipe e a usina escolhidas), a mais
    atrasada em cima. A OS que já está no Backlog (`fora_os`, o Radar: OS em processo aberta há mais de 25 dias) NÃO
    entra: Levi, 01/12/2026, "Pendências, você compara com o backlog e vê o que realmente é necessário"; aqui fica o que
    venceu e precisa ir a campo agora, lá a OS velha. A busca `q` é a do Quadro (OS, usina, tarefa e equipe, sem acento
    e sem caixa). `usina_de` liga o nome do Fracttal (o de-para, como a Visão do gestor e o Backlog)."""
    nome = {u["usina_id"]: u["usina"] for u in usinas}
    termo = Q._norm(q)
    memo: dict = {}
    saida = []
    for x in itens:
        if x["os"] in fora_os:
            continue
        if x["usina_fr"] not in memo:
            memo[x["usina_fr"]] = usina_de(x["usina_fr"])
        uid = memo[x["usina_fr"]]
        if uid not in nome:
            continue
        if termo and termo not in Q._norm(" ".join((x["os"], x["usina_fr"], nome[uid], x["tarefa"], x["cluster"]))):
            continue
        saida.append({"os": x["os"], "usina_id": uid, "usina": nome[uid], "tarefa": x["tarefa"],
                      "programada": x["prog"].strftime("%d/%m"), "dias": x["dias"]})
    return sorted(saida, key=lambda x: (-x["dias"], x["os"], x["tarefa"]))


# a régua de cores das rondas (a das Últimas rondas, que saiu como bloco em 01/12/2026, e a do Painel)
COR_RONDA = {"nunca": "critico", "sem_ronda": "critico", "longa_pendente": "alerta", "em_dia": "ok"}


def rondas_do_tecnico(usinas: list[dict]) -> dict:
    """O indicador das rondas das usinas de UM técnico (Levi, 01/12/2026: "Conseguir direcionar quais técnicos estão
    piores em relação a rondas"): quantas sem ronda (nunca + sem ronda há 7 dias ou mais), quantas com a longa pendente,
    o texto curto ("2 usinas sem ronda · 1 com a longa pendente" ou "rondas em dia"), o tom (vermelho com alguma sem ronda, âmbar com a longa,
    verde em dia) e a lista das usinas pela falta, como o bloco mostrava."""
    lista = rondas_pela_falta(usinas)
    n = {k: sum(1 for x in lista if x["situacao"] == k) for k in ("nunca", "sem_ronda", "longa_pendente", "em_dia")}
    sem, longa = n["nunca"] + n["sem_ronda"], n["longa_pendente"]
    # o número com a unidade (rodada 4; Levi, 01/12/2026: "A pessoa não deve ficar tentando adivinhar 71 o quê"): era
    # "2 sem ronda · 1 longa"; a unidade é a usina
    def us(k):
        return f"{k} {'usina' if k == 1 else 'usinas'}"
    partes = [f"{us(sem)} sem ronda" if sem else "",
              (f"{longa} com a longa pendente" if sem else f"{us(longa)} com a longa pendente") if longa else ""]
    texto = " · ".join(p for p in partes if p) or ("rondas em dia" if n["em_dia"] else
                                                   "sem dado de ronda" if lista else "nenhuma usina")
    tom = "critico" if sem else "alerta" if longa else "ok" if n["em_dia"] else "neutro"
    return {"sem_ronda": sem, "longa": longa, "texto": texto, "tom": tom, "lista": lista}


def ordenar_tecnicos(linhas: list[dict], ordem: tuple) -> list[dict]:
    """A coluna "Onde a equipe está agora" (rodada 3, 01/12/2026): dentro do mesmo estado de posição (`ordem`, a dos
    grupos do Mapa de equipe, com o "sem Nexus Field" no fim), quem tem mais usina sem ronda primeiro, depois mais longa
    pendente, depois o nome. Sem botão de ordenar: a ordem já aponta quem está pior."""
    pos = {k: i for i, k in enumerate(ordem)}

    def chave(l):
        r = l.get("rondas") or {}
        return (pos.get(l["s"].get("chave"), len(ordem)), -(r.get("sem_ronda") or 0), -(r.get("longa") or 0),
                _sem_acento(l.get("nome") or ""))
    return sorted(linhas, key=chave)


def equipes(rows: list[dict], usinas: list[dict]) -> list[str]:
    """Os nomes de equipe para o filtro: os `cluster` do Quadro e as `equipe` do cadastro (sem "Sem equipe"), sem
    repetir, em ordem sem acento."""
    nomes = {r.get("cluster") for r in rows if r.get("cluster")}
    nomes |= {u.get("equipe") for u in usinas if u.get("equipe") and u["equipe"] != visao.SEM_EQUIPE}
    return sorted(nomes, key=_sem_acento)
