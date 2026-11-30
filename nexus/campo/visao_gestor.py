"""A Visão do gestor (Usinas 360°, 30/11/2026): contas puras sobre as linhas da Visão do responsável, sem banco nem
rede. O raio-x por usina: PR contra o previsto, OS, zeladoria pela nota e os dois alertas do Levi."""
from __future__ import annotations

import unicodedata
from datetime import date, timedelta
from typing import Callable

# os tipos de OS que "mapeiam" um PR baixo: há alguém indo olhar (Levi, 30/11/2026). `tipos_abertos` não traz o tipo da
# OS em verificação (trabalho feito, esperando a aprovação): ela não mapeia a perda, de propósito
TIPOS_QUE_MAPEIAM = ("corretiva", "corretiva_emergencial", "religamento", "religamento_remoto")
# campo não executando: tantas OS atrasadas numa usina com PR baixo (Levi, 30/11/2026: 5)
OS_ATRASADAS_CAMPO = 5


def cor_da_nota(n: int | None) -> str:
    """Sujidade e vegetação, nota de 1 a 5. Levi, 30/11/2026: "no 2 já fica amarelo, a partir do 3 para frente já fica
    vermelho". Não é a régua das Rondas (`visao.criticidade`, 4/5), que segue no Painel. Sem nota, neutro."""
    if n is None:
        return "neutro"
    return "ok" if n <= 1 else ("alerta" if n == 2 else "critico")


def _linha(u: dict) -> dict:
    m = u.get("meta") or {}
    man, lim = u.get("manutencao") or {}, u.get("limpeza") or {}
    pr, prev = m.get("pr"), m.get("pr_meta")
    sem_dado = pr is None or not prev
    pr_baixo = None if sem_dado else pr < prev
    tipos, atras = man.get("tipos_abertos") or (), man.get("atrasadas_os") or 0
    # dois alertas INDEPENDENTES (Levi, 30/11/2026): a usina pode ter os dois juntos
    alertas = []
    if pr_baixo and not any(t in TIPOS_QUE_MAPEIAM for t in tipos):
        alertas.append("ofensor")     # PR baixo e nenhuma OS que o mapeie: ninguém foi olhar
    if pr_baixo and atras >= OS_ATRASADAS_CAMPO:
        alertas.append("campo")       # PR baixo e o campo não executa as OS atrasadas
    suj, veg = lim.get("sujidade"), lim.get("vegetacao")
    return {"usina_id": u.get("usina_id"), "usina": u.get("usina"), "cliente": u.get("cliente") or "",
            "equipe": u.get("equipe") or "", "pr": pr, "pr_meta": prev, "pr_baixo": pr_baixo,
            "os_abertas": man.get("os_abertas") or 0, "atrasadas": atras,
            "sujidade": suj, "sujidade_cor": cor_da_nota(suj), "vegetacao": veg, "vegetacao_cor": cor_da_nota(veg),
            "alertas": alertas, "alerta": alertas[0] if alertas else "", "sem_dado": sem_dado}


def raio_x(usinas: list[dict]) -> dict:
    """Uma linha por usina. Ordem: PR baixo primeiro (a pior razão PR/previsto em cima), depois as outras, sem dado no
    fim (nome como desempate)."""
    linhas = [_linha(u) for u in usinas]

    def chave(l):
        if l["sem_dado"]:
            return (2, 0, l["usina"] or "")
        return (0 if l["pr_baixo"] else 1, l["pr"] / l["pr_meta"], l["usina"] or "")
    linhas.sort(key=chave)
    return {"linhas": linhas, "n_pr_baixo": sum(1 for l in linhas if l["pr_baixo"]),
            "n_ofensor": sum(1 for l in linhas if "ofensor" in l["alertas"]),
            "n_campo": sum(1 for l in linhas if "campo" in l["alertas"]),
            "os_abertas": sum(l["os_abertas"] for l in linhas), "atrasadas": sum(l["atrasadas"] for l in linhas)}


# ── As tarefas por semana (Levi, 30/11/2026: "a gente tem que ir por tarefas, não por OS") ────────────────────────────
# A fonte é a Gestão PCM (`pcm.fonte.ler_gestao_sem_esperar`), uma linha por TAREFA: o que o quadro conta são tarefas,
# nunca OS (uma OS com três tarefas na semana vale 3). Programadas pela data programada, criadas pela criação, executadas
# pela data em que a tarefa foi finalizada (estado Finalizada + dataFinal). Semana ISO, de segunda a domingo.
# Cancelada: a Gestão marca pelo `osStatus` ("Cancelados"/"Cancelada", ver `gestao.STATUS_DO_CARD`) e, por garantia,
# pelo `estado`; a tarefa cancelada não conta em nenhuma das três colunas.
# Técnico: o `gestao_pcm.json` NÃO traz o técnico da tarefa (o `responsavel` dele é o Responsável O&M, o gestor, não
# quem executa). Se um dia vier um campo `tecnico`, a gaveta o mostra; sem ele, "—" (nunca se inventa).
SITUACOES = ("Executada", "Em progresso", "Pausada", "Atrasada", "No prazo")
_DIAS_DA_SEMANA = 7


def _sem_acento(s) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(s or "")) if not unicodedata.combining(c)).lower().strip()


def _dia(v) -> date | None:
    """O dia (AAAA-MM-DD, com ou sem hora depois) de um campo de data da tarefa; vazio ou torto, None."""
    s = str(v or "")[:10]
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def _cancelada(t: dict) -> bool:
    return any(_sem_acento(t.get(c)).startswith("cancel") for c in ("osStatus", "estado"))


def _finalizada(t: dict) -> bool:
    return str(t.get("estado") or "") == "Finalizada"


def situacao_da_tarefa(t: dict, hoje: date) -> str:
    """Executada (finalizada); Pausada; Atrasada (Levi, 30/11/2026: "se tiver passado do dia e não tiver feito, então a
    situação vai ficar como atrasada": o dia programado já passou e a tarefa não está finalizada nem pausada, mesmo em
    progresso); Em progresso; senão, No prazo (o dia ainda não chegou, ou não há data)."""
    if _finalizada(t):
        return "Executada"
    est = _sem_acento(t.get("estado"))
    if est.startswith("pausad"):
        return "Pausada"
    prog = _dia(t.get("dataProg"))
    if prog is not None and prog < hoje:
        return "Atrasada"
    return "Em progresso" if est == "em progresso" else "No prazo"


def segunda(w: str) -> date:
    """A segunda-feira da semana "AAAA-Wnn" (ValueError se não for uma semana ISO)."""
    try:
        ano, resto = w.split("-W")
        return date.fromisocalendar(int(ano), int(resto), 1)
    except (ValueError, AttributeError) as ex:
        raise ValueError(f"semana inválida: {w!r}") from ex


def _rotulo(segunda: date) -> dict:
    ano, sem, _ = segunda.isocalendar()
    dom = segunda + timedelta(days=6)
    return {"w": f"{ano}-W{sem:02d}", "rot": f"W{sem:02d}", "de": segunda.strftime("%d/%m"), "ate": dom.strftime("%d/%m")}


def _conta(tarefas, uids, usina_de, ini: date, fim: date):
    """Por tarefa não cancelada com alguma das três datas entre `ini` e `fim`: (usina_id, as três datas, a tarefa).
    `usina_id` None = a usina não liga ao cadastro; a ligada que não está em `uids` não sai."""
    memo: dict = {}
    for t in tarefas:
        if _cancelada(t):
            continue
        prog, cri = _dia(t.get("dataProg")), _dia(t.get("criacao"))
        exe = _dia(t.get("dataFinal")) if _finalizada(t) else None
        dias = {"programadas": prog, "criadas": cri, "executadas": exe}
        if not any(d is not None and ini <= d <= fim for d in dias.values()):
            continue
        nome = t.get("usina") or ""
        if nome not in memo:
            memo[nome] = usina_de(nome)
        if memo[nome] is None:
            yield None, dias, t
        elif memo[nome] in uids:
            yield memo[nome], dias, t


def semanas(tarefas: list[dict] | None, uids: set[int], usina_de: Callable, hoje: date, n: int = 8) -> dict:
    """As últimas `n` semanas ISO (a corrente por último) com as tarefas programadas, criadas e executadas das usinas
    `uids`. `tarefas=None` = a cópia da Gestão PCM ainda não está na memória: `pronto` False (a página diz "carregando",
    nunca espera). A tarefa cuja usina não liga ao cadastro fica fora e é contada em `sem_usina`."""
    if tarefas is None:
        return {"pronto": False, "semanas": [], "sem_usina": 0}
    atual = hoje - timedelta(days=hoje.weekday())
    segundas = [atual - timedelta(weeks=k) for k in range(n - 1, -1, -1)]
    saida = [{**_rotulo(s), "programadas": 0, "criadas": 0, "executadas": 0} for s in segundas]
    por_segunda = dict(zip(segundas, saida))
    sem_usina = 0
    for uid, dias, _t in _conta(tarefas, uids, usina_de, segundas[0], segundas[-1] + timedelta(days=6)):
        if uid is None:
            sem_usina += 1
            continue
        for campo, d in dias.items():
            x = por_segunda.get(d - timedelta(days=d.weekday())) if d is not None else None
            if x is not None:
                x[campo] += 1
    return {"pronto": True, "semanas": saida, "sem_usina": sem_usina}


def semana_detalhe(tarefas: list[dict] | None, uids: set[int], usina_de: Callable, w: str, hoje: date) -> dict:
    """A gaveta de uma semana: as três contas, a taxa (executadas ÷ programadas), o dia a dia e, usina por usina, as
    tarefas programadas ou executadas na semana (Levi, 30/11/2026: "coração tem 12 programados, 3 executados. Quais
    são?"). As usinas vêm da que mais ficou para trás (programadas menos executadas) para a que menos."""
    seg = segunda(w)
    dom = seg + timedelta(days=6)
    dias_sem = [seg + timedelta(days=i) for i in range(_DIAS_DA_SEMANA)]
    r = {**_rotulo(seg), "pronto": tarefas is not None, "programadas": 0, "criadas": 0, "executadas": 0, "taxa": None,
         "dias": [{"dia": d.strftime("%d/%m"), "programadas": 0, "criadas": 0, "executadas": 0} for d in dias_sem],
         "usinas": [], "sem_usina": 0}
    if tarefas is None:
        return r
    por_dia = dict(zip(dias_sem, r["dias"]))
    por_usina: dict = {}
    for uid, dias, t in _conta(tarefas, uids, usina_de, seg, dom):
        na = {c: d is not None and seg <= d <= dom for c, d in dias.items()}
        if uid is None:
            r["sem_usina"] += 1
            continue
        for c, dentro in na.items():
            if dentro:
                r[c] += 1
                por_dia[dias[c]][c] += 1
        if not (na["programadas"] or na["executadas"]):
            continue                       # só criada na semana: entra na conta, não na lista da usina
        u = por_usina.setdefault(uid, {"usina_id": uid, "usina": t.get("usina") or "", "programadas": 0, "executadas": 0,
                                       "tarefas": []})
        u["programadas"] += na["programadas"]
        u["executadas"] += na["executadas"]
        prog = dias["programadas"]
        u["tarefas"].append({"os": t.get("os"), "tarefa": str(t.get("tarefa") or ""), "tipo": str(t.get("tipo") or "—"),
                             "tecnico": str(t.get("tecnico") or "").strip() or "—",
                             "programada": prog.strftime("%d/%m") if prog else "—", "_ord": prog or date.max,
                             "situacao": situacao_da_tarefa(t, hoje)})
    for u in por_usina.values():
        u["tarefas"].sort(key=lambda x: (x["_ord"], str(x["os"])))
        for x in u["tarefas"]:
            del x["_ord"]
    r["usinas"] = sorted(por_usina.values(), key=lambda u: (u["executadas"] - u["programadas"], u["usina"]))
    if r["programadas"]:
        r["taxa"] = round(100 * r["executadas"] / r["programadas"])
    return r


# chamado parado há tanto tempo sem atualização fica vermelho (Levi, 30/11/2026)
DIAS_SEM_ATUALIZAR_CRITICO = 10


def chamados(usinas: list[dict], ultimas: dict, hoje: date) -> dict:
    """Os chamados em aberto por usina, o mais antigo primeiro (Levi, 30/11/2026: "a parte de chamados [...] mostrando
    usina, chamado [...] quanto tempo ele está em aberto e qual foi a última atualização"; "em vez de botar atualizado há
    tantos dias, bota uma coluna do lado"). Mesma seleção do quadro do Painel (`painel_responsavel.chamados`): só
    `situacao == "aberto"` (concluído não entra; em verificação o Painel só conta) e o equipamento pelo `ativo`, sem a
    marca. "Aberto há" é o `dias` do fato (a abertura até hoje); "Atualizado" é a última observação do OS Creator
    (`ultimas`, {OS: "quando" ISO}) e, sem ela, a abertura. Chamado sem a data de abertura fica sem os dois números (não
    se inventa) e vai para o fim."""
    grupos = []
    for u in usinas:
        itens = []
        for x in (u.get("chamados") or {}).get("lista") or ():
            if x.get("situacao") != "aberto":
                continue
            aberto = x.get("dias")
            obs = _dia((ultimas or {}).get(str(x.get("os"))))
            atual = max((hoje - obs).days, 0) if obs else aberto
            itens.append({"os": x.get("os"), "equipamento": x.get("ativo") or x.get("equip") or "equipamento",
                          "status": x.get("status") or "", "aberto_ha": aberto, "atualizado_ha": atual,
                          "atualizado_cor": "critico" if atual is not None and atual >= DIAS_SEM_ATUALIZAR_CRITICO else ""})
        if not itens:
            continue
        itens.sort(key=lambda i: (i["aberto_ha"] is None, -(i["aberto_ha"] or 0), str(i["os"])))
        grupos.append({"usina_id": u.get("usina_id"), "usina": u.get("usina"), "cliente": u.get("cliente") or "",
                       "equipe": u.get("equipe") or "", "itens": itens})
    grupos.sort(key=lambda g: (g["itens"][0]["aberto_ha"] is None, -(g["itens"][0]["aberto_ha"] or 0), str(g["usina"])))
    todos = [i for g in grupos for i in g["itens"]]
    return {"n": len(todos), "n_usinas": len(grupos),
            "sem_atualizacao_10": sum(1 for i in todos if i["atualizado_cor"] == "critico"), "grupos": grupos}
