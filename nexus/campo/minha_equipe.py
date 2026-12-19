"""As contas da página "Minha equipe" (Usinas 360° > Visão do responsável), todas puras: sem Flask, sem banco, sem rede.
O `hoje` e os ligadores (usina, pessoa, usina do Fracttal) entram de fora, para a rota ligar e o teste dublar.

Por que existe (Levi, 30/11/2026): o supervisor (Responsável O&M) quer ver o kanban da semana do PCM só das usinas DELE,
mais as OS pausadas, as rondas, o backlog e o que está atrasado. O recorte é pela USINA do cadastro, nunca pelo
`responsavel` da linha do PCM (desde 09/10/2026 é o gestor de contrato) nem pelo `cluster` (pode vir vazio).

Rodada 3 (Levi, 01/12/2026: "Essa visão de equipe é voltada para campo, voltada para tempo real"): as horas por estado e
as pendências (com as em verificação) saíram; entraram as Tarefas atrasadas (a régua da Visão do gestor, tarefa a
tarefa) e as rondas de cada técnico (a régua das Últimas rondas, que saiu como bloco)."""
from __future__ import annotations

import json
import unicodedata
from datetime import date
from typing import Callable

from ..pcm import quadro as Q
from . import visao
# a régua de "Atrasada" da Visão do gestor (Levi, 01/12/2026: "trocar por tarefas atrasadas"): a MESMA função, sem cópia
from .visao_gestor import _cancelada, _dia, situacao_da_tarefa
# a mesma régua do Painel: nunca, sem_ronda, longa_pendente, em_dia, sem_dado; e a usina sem cobrança de ronda (a E1,
# 11/12/2026) fora dela
from .painel_responsavel import _situacao_da_ronda, ronda_cobrada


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



def retiradas_dele(retiradas: dict, uids: set[int], usina_de: Callable[[str, str], int | None]) -> dict:
    """As OS retiradas na criação da semana (`pcm.retiradas.da_semana`) só das usinas `uids` (19/12/2026): pela usina da
    OS no Fracttal ligada ao cadastro, como o `recortar_semana`. A sem usina (a Gestão PCM fora do ar, a OS que o Fracttal
    não tem) não é de ninguém e fica só no Quadro do PCM; as linhas que o robô não leu também (não têm usina)."""
    itens = [i for i in (retiradas or {}).get("itens") or () if i.get("usina") and usina_de(i["usina"], "") in uids]
    return {"itens": itens, "nao_lidas": []}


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
        k = (r["_uid"], str(r.get("os_id")))
        item = saida.setdefault(k, {"os": str(r.get("os_id")), "usina_id": r["_uid"],
                                    "usina": nome.get(r["_uid"]) or r.get("usina") or "", "tarefa": r.get("tarefa") or "",
                                    "tecnico": r.get("resp_os") or "", "motivo": "pausada no Fracttal", "dias": None,
                                    "origem": "quadro", "itens": [], "eq_quadro": []})
        # as equipes das linhas do Quadro desta OS: o filtro de equipe no navegador (11/12/2026, `el_pausada`)
        if chave(r.get("cluster")) and chave(r.get("cluster")) not in item["eq_quadro"]:
            item["eq_quadro"].append(chave(r.get("cluster")))
    # a OS que o técnico pausou no Fracttal, com o motivo e o desde do App (10/12/2026, um supervisor: "to com
    # essa OS pausada pelo operador, mas na visão do supervisor consta como em execução"): a pausada que não está no Quadro
    # (a 15919, parada desde 09/10, saiu da programação) não aparecia aqui. A do Quadro ganha o motivo; a marca do PCM,
    # logo abaixo, vence as duas
    for u in usinas:
        for x in (u.get("manutencao") or {}).get("os_pausadas") or ():
            desde = x.get("desde")
            item = saida.setdefault((u["usina_id"], str(x["os"])), {
                "os": str(x["os"]), "usina_id": u["usina_id"], "usina": u["usina"], "tarefa": "", "tecnico": "",
                "motivo": "", "dias": None, "origem": "pausa_app", "itens": [], "eq_quadro": []})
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
                "motivo": motivo, "dias": None, "origem": "parada", "itens": [], "eq_quadro": []})
            item.update(motivo=motivo, dias=(hoje - desde).days if desde else None, origem="parada")
            if x.get("item") and x["item"] not in item["itens"]:
                item["itens"].append(x["item"])
    return _por_dias(list(saida.values()), "os")


def rondas_pela_falta(usinas: list[dict]) -> list[dict]:
    """Levi, 30/11/2026: "Primeiro aparecer as que não tem rondas [...] E depois aparecer as que mais dia sem rondas".
    Primeiro as que nunca tiveram; depois as de `dias` conhecido, do maior para o menor (qualquer tipo); sem dado por
    último; empate pelo nome. A usina sem cobrança de ronda (a E1, Levi, 11/12/2026) não entra: não é ronda que falta."""
    linhas = []
    for u in usinas:
        if not ronda_cobrada(u):
            continue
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
        # o texto da busca vai na linha (11/12/2026): o navegador filtra por ele, com a mesma régua
        busca = Q._norm(" ".join((x["os"], x["usina_fr"], nome[uid], x["tarefa"], x["cluster"])))
        if termo and termo not in busca:
            continue
        saida.append({"os": x["os"], "usina_id": uid, "usina": nome[uid], "tarefa": x["tarefa"],
                      "programada": x["prog"].strftime("%d/%m"), "dias": x["dias"], "busca": busca})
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
    # só usina sem cobrança de ronda (a E1, 11/12/2026): diz isso, e não "nenhuma usina"
    texto = " · ".join(p for p in partes if p) or ("rondas em dia" if n["em_dia"] else
                                                   "sem dado de ronda" if lista else
                                                   "sem cobrança de ronda" if usinas else "nenhuma usina")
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


# ── o filtro no navegador (11/12/2026) ──────────────────────────────────────────────────────────────────────────────
# Levi, 11/12/2026: "Em visão do responsável > Equipe: Os filtros recarregam a página ao invés de só mostrar os dados
# filtrados, corrija!". A página passa a levar TODOS os dados do responsável (as usinas dele) e cada parte filtrável leva
# o que o filtro precisa: as equipes (`eq`, a chave), a usina do cadastro (`us`) e o texto de busca (`busca`; None = a
# busca não vale nela). Quem passa é decidido por `passa`, a MESMA regra que o `static/minha-equipe-filtro.js` repete no
# navegador (um teste roda os dois com os mesmos casos). O servidor a usa para esconder (`hidden`) o que não passa no
# filtro do endereço: sem JavaScript a página é a de antes, e com ele o navegador estreita ou alarga sem pedir nada.
# A régua é a de antes de cada parte, só que escrita uma vez:
# - a equipe pela grafia do cadastro, sem acento e sem caixa (era a grafia exata da lista, depois de o servidor trocar a
#   pedida pela da lista: o mesmo, menos o caso da equipe escrita de dois jeitos no PCM, que agora casa com os dois);
# - a usina pela usina do cadastro (o id);
# - a busca como a do Quadro (`pcm.quadro.filtrar`: OS, usina, tarefa, equipe e código do ativo; nas pendentes, sem o
#   código; nas Tarefas atrasadas, OS, as duas grafias da usina, tarefa e equipe), e só onde ela valia: as OS pausadas, o
#   Backlog, o Fora da programação e as anotações não a seguem.

def chave(s) -> str:
    """A régua da equipe e da busca: a do Quadro (`pcm.semana._norm`: NFKD, só o que é ASCII, sem caixa, os espaços
    juntados). O JS repete (`MinhaEquipeFiltro.chave`)."""
    return Q._norm(s)


def filtro(equipes_: list[str] | tuple | set, usina_id: int | None, q: str) -> dict:
    """O filtro da página: as equipes escolhidas (as chaves, sem repetir, em ordem), a usina escolhida (o id do cadastro,
    ou None) e a busca como o servidor a lê (sem os espaços das pontas, até 160 caracteres, como o `_ctx_quadro`, e a
    chave)."""
    return {"eq": sorted({chave(e) for e in equipes_ or ()} - {""}), "us": usina_id,
            "q": chave(str(q or "").strip()[:160])}


def passa(el: dict, f: dict) -> bool:
    """O elemento `el` ({eq: [chaves], us: id ou None, busca: texto ou None}) passa no filtro `f` (`filtro`)? A usina
    escolhida tem de ser a dele; com equipes escolhidas, uma delas tem de ser dele; a busca tem de estar no texto dele
    (no elemento em que a busca não vale, `busca` None, ela não esconde nada)."""
    if f.get("us") is not None and el.get("us") != f["us"]:
        return False
    if f.get("eq") and not set(el.get("eq") or ()) & set(f["eq"]):
        return False
    if f.get("q") and el.get("busca") is not None and f["q"] not in el["busca"]:
        return False
    return True


def _busca(*campos) -> str:
    return chave(" ".join(str(c or "") for c in campos))


def el_tarefa(r: dict) -> dict:
    """O cartão do kanban: a equipe da linha do PCM (`cluster`), a usina do cadastro (`_uid`) e a busca do Quadro."""
    return {"eq": [chave(r.get("cluster"))] if chave(r.get("cluster")) else [], "us": r.get("_uid"),
            "busca": _busca(*(r.get(c) for c in ("os_id", "usina", "tarefa", "cluster", "codigo")))}


def el_pendente(p: dict) -> dict:
    """O cartão cinza do "Não couberam": como o do kanban, com a busca das pendentes (sem o código do ativo)."""
    return dict(el_tarefa(p), busca=_busca(*(p.get(c) for c in ("os_id", "usina", "tarefa", "cluster"))))


def equipes_por_usina(rows: list[dict], usinas: list[dict]) -> dict:
    """{usina_id: [chaves]}: as equipes de cada usina para os blocos (a equipe escolhida vale neles pela usina): a do
    cadastro e as que a usina tem na semana do PCM (a equipe da linha pode não ser a da ficha da usina), a mesma conta do
    `da_equipe` que o servidor fazia."""
    out: dict = {}
    for u in usinas:
        if u.get("equipe") and u["equipe"] != visao.SEM_EQUIPE and chave(u["equipe"]):
            out.setdefault(u["usina_id"], set()).add(chave(u["equipe"]))
    for r in rows:
        if r.get("_uid") is not None and chave(r.get("cluster")):
            out.setdefault(r["_uid"], set()).add(chave(r.get("cluster")))
    return {k: sorted(v) for k, v in out.items()}


def el_bloco(x: dict, por_usina: dict, busca: str | None = None) -> dict:
    """A linha de um bloco (Tarefas atrasadas, Backlog, Fora da programação): a usina e as equipes dela."""
    return {"eq": list(por_usina.get(x.get("usina_id")) or ()), "us": x.get("usina_id"), "busca": busca}


def el_pausada(x: dict, por_usina: dict) -> dict:
    """A OS pausada: as equipes das linhas do Quadro em "Pausada" dela (o servidor as filtrava pela equipe da linha) e, se
    a Visão também a tem (a parada, a pausa do App), as equipes da usina (o servidor filtrava a Visão pela usina). Assim
    ela passa quando passava uma das duas metades."""
    eq = set(x.get("eq_quadro") or ())
    if x.get("origem") != "quadro":
        eq |= set(por_usina.get(x.get("usina_id")) or ())
    return {"eq": sorted(eq), "us": x.get("usina_id"), "busca": None}


def el_nota(n: dict) -> dict:
    """A anotação do responsável segue a usina e a equipe DELA (a escrita na nota); sem usina, a usina escolhida a
    esconde; sem equipe, a equipe escolhida também. A busca não vale nela (não tem OS)."""
    return {"eq": [chave(n.get("equipe"))] if chave(n.get("equipe")) else [], "us": n.get("usina_id"), "busca": None}


def marca(el: dict, f: dict) -> dict:
    """O que o template escreve no elemento: `data-equipe` ("|" entre as chaves; o "|" não aparece em nome de equipe, é
    o `Q.SEP`), `data-usina-id`, `data-busca` (ou nada) e se ele passa no filtro do endereço (`ver`)."""
    return {"eq": "|".join(el["eq"]), "us": "" if el.get("us") is None else el["us"], "busca": el.get("busca"),
            "ver": passa(el, f)}


def kanban_filtrado(q: dict, f: dict, teto: int, todos: bool = False) -> None:
    """O kanban da semana inteira dele (`q`, o `pcm.quadro.montar` sem a equipe e sem a busca, com todos os cartões),
    com o filtro `f`: cada cartão ganha `me` (a marca, as horas e se foi criada após o plano) e os números de cada dia
    saem do que passa, como o `montar` os fazia do conjunto filtrado: o "N tarefas", as horas, as criadas após o plano, a
    barra de carga, e o teto de cartões por dia (`teto`, o `Q.TETO_CARTOES`) sobre o que passa, com o "+N não exibidas"
    (`todos` = o "mostrar todas"). Os cartões além do teto ficam escondidos (`me.ver` falso), e não fora da página: o
    navegador refaz o teto a cada filtro. Muda `q` no lugar."""
    janela = q.get("janela")
    for c in q.get("colunas") or ():
        n, horas, novas = 0, [], 0
        for k in c.get("cartoes") or ():
            r = k.get("_r") or {}
            m = marca(el_tarefa(r), f)
            m.update(h=Q._num(r.get("duracao")), nova=bool(janela and Q.criada_apos_o_plano(r, janela)))
            passou = m["ver"]
            if passou:
                n += 1
                horas.append(m["h"])
                novas += m["nova"]
                m["ver"] = todos or n <= teto
            k["me"] = m
        c.update(n=n, horas=Q._horas(sum(horas)), ocultos=0 if todos else max(0, n - teto),
                 novas=novas if c.get("novas") is not None else None)
    mx = max([c["n"] for c in q.get("colunas") or ()] or [0]) or 1
    for c in q.get("colunas") or ():
        c.update(carga=round(100.0 * c["n"] / mx, 1), pico=c["n"] == mx and c["n"] > 0)


def pendentes_filtradas(grupos: list[dict], f: dict, teto: int, pedidas: bool = False) -> dict:
    """O "Não couberam na semana" com o filtro `f`: cada cartão cinza ganha `me`, e o resumo sai do que passa (quantas,
    de quantas usinas, as horas, como o servidor fazia). Acima do `teto` (o `Q.TETO_PENDENTES`) os cartões não ficam à
    vista ("veja no Quadro da semana"), salvo `pedidas` (o `pend=1`). `total` = todas as dele (a faixa existe na página)."""
    n, usinas, horas, total = 0, set(), [], 0
    for g in grupos or ():
        for p in g.get("itens") or ():
            r = p.get("_r") or {}
            m = marca(el_pendente(r), f)
            m["h"] = Q._num(r.get("duracao"))
            p["me"] = m
            total += 1
            if m["ver"]:
                n += 1
                usinas.add(r.get("_uid"))
                horas.append(m["h"])
    return {"n": n, "usinas": len(usinas), "horas": round(sum(horas), 1), "total": total,
            "mostradas": pedidas or n <= teto}


# ── a página leve (11/12/2026) ──────────────────────────────────────────────────────────────────────────────────────
# Os filtros no navegador (c8dce299) passaram a trazer a semana inteira do responsável: a página do de mais usinas (33
# usinas, 472 cartões) foi de ~660 KB / 0,7 s para 1,8 MB / 1,2 a 11 s no ar (Levi, 11/12/2026). Os blocos de baixo
# passaram a vir num pedaço pedido depois (`minha_equipe_tela`), e o que a página leve leva deixou de se repetir: o cartão
# do kanban sem o que o navegador refaz (a busca, os `title` iguais ao texto, o `aria-label`) e os itens da janela do
# Quadro (o `q-dados`, 377 KB) em colunas. As contas abaixo são puras; o navegador repete a decodificação
# (`pcm-quadro.js`, `QuadroLinha.itensDe`) e a busca (`minha-equipe-filtro.js`, `buscaDe`): um teste roda os dois no node.

# os campos do item da janela (`pcm.quadro._item`) que nenhuma janela lê (nem a do Quadro do PCM): o status da OS pai,
# o termo, o paralelo, as etiquetas e a OS nova. Na Minha equipe leve não vão; no Quadro do PCM nada muda
CAMPOS_SEM_USO = ("sp", "termo", "par", "etq", "nova")


def itens_compactos(itens: list) -> dict:
    """Os itens da janela em colunas: `campos` (o nome de cada campo, uma vez só, o mais presente primeiro), `linhas` (uma
    por item, o valor de cada campo na ordem de `campos`, null no que o item não tem, sem os null do fim) e `dic` (os
    textos que se repetem, uma vez só; nos campos de `dic_campos`, que só têm texto, o número é a posição no `dic`). O
    item None (o que a página não leva, o do "Não couberam") vira null, que volta como {}. Sem os `CAMPOS_SEM_USO`.
    Medido na página do responsável de mais usinas (11/12/2026): os itens de 322 KB (377 com o resto do q-dados) para
    ~140 KB, sem mudar nada do que a janela mostra."""
    presentes: dict = {}
    for x in itens:
        for k in x or ():
            if k not in CAMPOS_SEM_USO:
                presentes[k] = presentes.get(k, 0) + 1
    campos = sorted(presentes, key=lambda k: (-presentes[k], k))
    so_texto = [k for k in campos if all(isinstance(x[k], str) for x in itens if x and k in x)]
    conta: dict = {}
    for x in itens:
        for k in so_texto:
            if x and k in x:
                conta[x[k]] = conta.get(x[k], 0) + 1
    # o texto que aparece mais de uma vez e é maior que o número que o troca (o mais repetido com o número menor)
    dic = sorted((s for s, n in conta.items() if n > 1 and len(s) > 2), key=lambda s: (-conta[s], s))
    pos = {s: i for i, s in enumerate(dic)}
    com_dic = set(so_texto)
    linhas = []
    for x in itens:
        if not x:
            linhas.append(None)
            continue
        lin = [(pos.get(x[k], x[k]) if k in com_dic else x[k]) if k in x else None for k in campos]
        while lin and lin[-1] is None:
            lin.pop()
        linhas.append(lin)
    while linhas and linhas[-1] is None:
        linhas.pop()
    return {"campos": campos, "dic": dic, "dic_campos": [k for k in campos if k in com_dic], "linhas": linhas}


def itens_de(compacto: dict) -> list[dict]:
    """O contrário de `itens_compactos` (o `QuadroLinha.itensDe` do pcm-quadro.js repete): a lista de itens; o null, {}."""
    if "campos" not in compacto:
        return list(compacto.get("itens") or [])
    campos, dic, com_dic = compacto["campos"], compacto.get("dic") or [], set(compacto.get("dic_campos") or ())
    out = []
    for lin in compacto.get("linhas") or []:
        x: dict = {}
        for k, v in zip(campos, lin or ()):
            if v is None:
                continue
            x[k] = dic[v] if k in com_dic and isinstance(v, int) and not isinstance(v, bool) else v
        out.append(x)
    return out


def json_na_pagina(obj) -> str:
    """O JSON para um `<script type="application/json">`: sem os espaços do `tojson` (35 KB no q-dados do responsável de
    mais usinas), o acento como ele é (o `\\u00e7` do `tojson` pesa três vezes) e os caracteres que fecham o script ou
    viram HTML (`<`, `>`, `&`, `'`) escapados, como o `tojson` faz."""
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return s.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026").replace("'", "\\u0027")


def busca_do_item(item: dict, usina: str) -> str:
    """A busca do cartão do kanban (`el_tarefa`: OS, usina, tarefa, equipe e código do ativo) refeita do item da janela,
    que o navegador já tem, e do texto da usina (`usinas_da_busca`). O navegador repete (`MinhaEquipeFiltro.buscaDe`)."""
    return _busca(item.get("os"), usina, item.get("t"), item.get("cl"), item.get("cod"))


def usinas_da_busca(cartoes: list[dict]) -> dict:
    """{usina do cadastro (texto): a chave do texto da usina no PCM}: o mais comum entre os cartões dela. O cartão cuja
    usina no PCM é outra (o de-para que liga dois nomes à mesma usina) leva a busca inteira no HTML."""
    contas: dict = {}
    for k in cartoes:
        r = k.get("_r") or {}
        if r.get("_uid") is not None:
            c = contas.setdefault(str(r["_uid"]), {})
            t = chave(r.get("usina"))
            c[t] = c.get(t, 0) + 1
    return {u: max(c, key=lambda t: (c[t], t)) for u, c in contas.items()}
