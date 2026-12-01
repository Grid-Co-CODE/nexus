"""As contas da página "Minha equipe" (Usinas 360° > Visão do responsável), todas puras: sem Flask, sem banco, sem rede.
O `hoje` e os ligadores (usina, pessoa, usina do Fracttal) entram de fora, para a rota ligar e o teste dublar.

Por que existe (Levi, 30/11/2026): o supervisor (Responsável O&M) quer ver o kanban da semana do PCM só das usinas DELE,
mais as OS pausadas, as últimas rondas, o backlog e as pendências. O recorte é pela USINA do cadastro, nunca pelo
`responsavel` da linha do PCM (desde 09/10/2026 é o gestor de contrato) nem pelo `cluster` (pode vir vazio)."""
from __future__ import annotations

import unicodedata
from datetime import date
from typing import Callable

from ..pcm import quadro as Q
from . import visao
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
                          "dias": l.get("dias"), "desde": l.get("desde") or ""})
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


def horas(rows: list[dict]) -> dict:
    """Horas por estado do Quadro (Levi, 30/11/2026: "quais são as horas que estão pausadas, abertas"). Abertas = não
    iniciada + em progresso; o estado e o número vêm do próprio Quadro."""
    soma = {"Não iniciada": 0.0, "Em progresso": 0.0, "Pausada": 0.0, "Finalizada": 0.0}
    n = dict.fromkeys(soma, 0)
    for r in rows:
        e = Q.estado(r)
        # a régua do Quadro (`quadro.montar`, as horas da coluna): o Quadro já grava a `duracao` como número
        # (`quadro.py`, a leitura da planilha), então um número só vale nas duas telas
        soma[e] += Q._num(r.get("duracao"))
        n[e] += 1
    abertas = soma["Não iniciada"] + soma["Em progresso"]
    return {"programadas": round(sum(soma.values()), 1), "abertas": round(abertas, 1),
            "pausadas": round(soma["Pausada"], 1), "finalizadas": round(soma["Finalizada"], 1),
            "n_programadas": len(rows), "n_abertas": n["Não iniciada"] + n["Em progresso"],
            "n_pausadas": n["Pausada"], "n_finalizadas": n["Finalizada"],
            "n_nao_iniciadas": n["Não iniciada"], "n_em_progresso": n["Em progresso"]}


def _por_dias(itens: list[dict], desempate: str) -> list[dict]:
    """O mais antigo em cima; sem número de dias por último."""
    return sorted(itens, key=lambda x: (x["dias"] is None, -(x["dias"] or 0), x.get(desempate) or ""))


def pausadas(rows: list[dict], usinas: list[dict], hoje: date) -> list[dict]:
    """Uma linha por OS pausada: as do Quadro em "Pausada" e as `manutencao.todas_paradas` da Visão. A OS nas duas fica
    uma vez, com o motivo e os dias da parada (a do Quadro só diz "pausada no Fracttal", e a data dela não é confiável:
    não se inventa dias). A mais antiga em cima."""
    nome = {u["usina_id"]: u["usina"] for u in usinas}
    saida: dict[tuple, dict] = {}
    for r in rows:
        if Q.estado(r) != "Pausada" or r.get("_uid") is None:
            continue
        chave = (r["_uid"], str(r.get("os_id")))
        saida.setdefault(chave, {"os": str(r.get("os_id")), "usina_id": r["_uid"],
                                 "usina": nome.get(r["_uid"]) or r.get("usina") or "", "tarefa": r.get("tarefa") or "",
                                 "tecnico": r.get("resp_os") or "", "motivo": "pausada no Fracttal", "dias": None,
                                 "origem": "quadro"})
    for u in usinas:
        for x in (u.get("manutencao") or {}).get("todas_paradas") or ():
            desde = x.get("desde")
            motivo = str(x.get("motivo") or "").strip() or "pausada sem motivo escrito"
            motivo += f" · por {x['quem']}" if x.get("quem") else ""
            item = saida.setdefault((u["usina_id"], str(x["os"])), {
                "os": str(x["os"]), "usina_id": u["usina_id"], "usina": u["usina"], "tarefa": "", "tecnico": "",
                "motivo": motivo, "dias": None, "origem": "parada"})
            item.update(motivo=motivo, dias=(hoje - desde).days if desde else None, origem="parada")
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


def backlog(itens: list[dict], uids: set[int], usina_do_fracttal: Callable[[str], int | None]) -> list[dict]:
    """Os itens do Radar de Backlog das usinas dele, o mais velho em cima (cada um ganha `usina_id`)."""
    saida = []
    for it in itens:
        uid = usina_do_fracttal(it.get("usina") or "")
        if uid in uids:
            saida.append({**it, "usina_id": uid})
    return sorted(saida, key=lambda x: -(Q._num(x.get("dias"))))


def pendencias(usinas: list[dict], em_verificacao: list[dict]) -> list[dict]:
    """Atrasadas (`manutencao.todas_atrasadas`, o texto do Painel) e OS em verificação das usinas dele (casadas pelo
    nome do cadastro), a mais antiga em cima."""
    por_nome = {u["usina"]: u for u in usinas}
    saida = []
    for u in usinas:
        for x in (u.get("manutencao") or {}).get("todas_atrasadas") or ():
            saida.append({"os": str(x["os"]), "usina_id": u["usina_id"], "usina": u["usina"], "situacao": "Atrasada",
                          "dias": x.get("dias"), "texto": f"programada há {x.get('dias')} dias e não feita"})
    for v in em_verificacao:
        u = por_nome.get(v.get("usina"))
        if u is None:
            continue
        saida.append({"os": str(v["os"]), "usina_id": u["usina_id"], "usina": u["usina"], "situacao": "Em verificação",
                      "dias": v.get("espera_d"), "texto": "em verificação: esperando concluir"})
    return _por_dias(saida, "os")


def equipes(rows: list[dict], usinas: list[dict]) -> list[str]:
    """Os nomes de equipe para o filtro: os `cluster` do Quadro e as `equipe` do cadastro (sem "Sem equipe"), sem
    repetir, em ordem sem acento."""
    nomes = {r.get("cluster") for r in rows if r.get("cluster")}
    nomes |= {u.get("equipe") for u in usinas if u.get("equipe") and u["equipe"] != visao.SEM_EQUIPE}
    return sorted(nomes, key=_sem_acento)
