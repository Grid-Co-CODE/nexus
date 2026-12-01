"""A Visão do gestor (Usinas 360°, 30/11/2026): contas puras sobre as linhas da Visão do responsável, sem banco nem
rede. O raio-x por usina: PR contra o previsto, OS, zeladoria pela nota e os dois alertas do Levi; as tarefas por semana;
os chamados em aberto; e o quadro dos contratos (o Comando › Contratos já lido, por cliente do filtro)."""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from datetime import date, timedelta
from functools import lru_cache
from typing import Callable
from urllib.parse import quote

from ..contratos import calendario as CAL
from ..contratos import controle as K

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


@lru_cache(maxsize=1024)
def _sem_acento_do_status(s: str) -> str:
    return _sem_acento(s)


def _cancelada(t: dict) -> bool:
    """Cancelada pelo `osStatus` ou pelo `estado` ("cancel..." sem acento e sem caixa). O tirar acento (NFD letra a letra)
    de cada texto fica guardado (`_sem_acento_do_status`): a Gestão tem poucos estados e status diferentes, e, medido em
    30/11/2026, a página da Visão do gestor sobre as 20 mil tarefas do ano gastava 2/3 do tempo das semanas tirando de
    novo, a cada tarefa, o acento de "Não iniciada". A regra é exatamente a de antes, com qualquer letra."""
    return any(_sem_acento_do_status(str(t.get(c) or "")).startswith("cancel") for c in ("osStatus", "estado"))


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


# ── Os contratos (Levi, 30/11/2026: "E cadê a parte de contratos aí também? [...] Pesquise em comando contratos") ──────
# O quadro lê o Comando › Contratos como a tela dele mostra (o `edicao.visao`, a carga da planilha + as edições), só dos
# clientes das usinas do filtro: um cartão por cliente com a vigência, o aniversário, os entregáveis e as medições do mês
# e os adicionais aprovados sem NF. A cor de cada item é o semáforo da planilha (`contratos/controle.py`, as fórmulas
# dela); o "conta no KPI de entregáveis" também é o de lá; a ligação com o cadastro é a da Visão gerencial; as
# recorrências do calendário são as da tela (`contratos/calendario.py`, o espelho do JS). O que o Contratos não guarda não
# se inventa: não há data de aprovação do BM mensal nem NF da mensalidade lá (só nos adicionais), o check de entregue de
# uma recorrência não tem a data da entrega (só o dia previsto e quando foi marcado), e o cartão mostra o status da
# obrigação como está.
A_VENCER_DIAS = 7              # Levi, 30/11/2026: "a vencer em 7 dias" (o número do alto e a janela do mês que vem)
ANIVERSARIO_DIAS = 60          # Levi, 30/11/2026 (a régua do plano: "aniversário em 60 dias"); a aba Pontos avisa a 30
CONTRATOS_URL = "/t/comando/contratos"
ABA_DO_CARTAO = "calendario"   # o cartão é o calendário do mês: o botão abre a aba em que se marca a entrega
# a pasta do contrato só vira link quando é do SharePoint: a mesma régua do `seguro()` do `static/contratos.js`
_PASTA_SEGURA = re.compile(r"^https://[a-z0-9.-]+\.sharepoint\.com/", re.IGNORECASE)
_ORDEM_TOM = {"critico": 0, "alerta": 1, "neutro": 2, "sem_data": 3, "ok": 4}
# a situação do adicional aprovado e ainda não faturado, como o `controle.situacao_adicional` a escreve
_A_FATURAR = "Aprovado — faturar"


def _inteiro(v) -> int | None:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _regra_da_recorrencia(rec: dict) -> str:
    """O "quando" curto da recorrência (o `quandoRec` da tela, sem a frequência): "5º dia útil", "dia 10", "às segundas"."""
    if rec.get("frequencia") == "semanal":
        return f"às {rec['dia_semana']}s" if rec.get("dia_semana") else ""
    du, dm = _inteiro(rec.get("dia_util")), _inteiro(rec.get("dia_mes"))
    return f"{du}º dia útil" if du else (f"dia {dm}" if dm else "")


def _dia_br(v) -> date | None:
    """O dia de um "dd/mm/aaaa às HH:MM" (o `_quando` que o `edicao.visao` dá a cada item incluído)."""
    m = re.match(r"\s*(\d{2})/(\d{2})/(\d{4})", str(v or ""))
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1))) if m else None
    except ValueError:
        return None


def _ddmm(d: date, hoje: date) -> str:
    return d.strftime("%d/%m" if d.year == hoje.year else "%d/%m/%Y")


def _dias(n: int) -> str:
    return f"{n} dia" if n == 1 else f"{n} dias"


def _situacao(tom: str, dias: int | None) -> tuple[str, str]:
    """(situação, cor) a partir do semáforo da planilha (`controle.tom_obrigacao`)."""
    if tom == "ok":
        return "entregue", "ok"
    if tom == "critico":
        return f"atrasado {_dias(-dias)}", "critico"
    if tom in ("alerta", "neutro"):
        return ("a vencer hoje" if dias == 0 else f"a vencer em {_dias(dias)}"), tom
    return "sem data", "neutro"


def _a_vencer(dias: int | None) -> bool:
    """Vence de hoje até daqui a `A_VENCER_DIAS` (a régua do Levi), seja qual for a cor da linha."""
    return dias is not None and 0 <= dias <= A_VENCER_DIAS


def _da_planilha(obrigacoes: list[dict], hoje: date) -> list[dict]:
    """As obrigações do Calendário que contam no KPI de entregáveis (tipo Entregável ou Medição, não cancelada: o
    `entregavel` do `controle.conta_entregavel`) e são do mês: as que vencem no mês, as atrasadas de antes, as sem data e,
    do mês que vem, as que vencem em até 7 dias (`A_VENCER_DIAS`) e as que a própria linha já pinta de âmbar (a
    antecedência dela)."""
    mes = hoje.isoformat()[:7]
    out = []
    for o in obrigacoes:
        tom, dias = o.get("tom"), o.get("dias")
        do_mes = o.get("mes") == mes or tom in ("critico", "alerta", "sem_data") or (tom != "ok" and _a_vencer(dias))
        if not o.get("entregavel") or not do_mes:
            continue
        venc = _dia(o.get("vencimento"))
        situacao, cor = _situacao(tom, dias)
        if tom == "ok":
            ent = _dia(o.get("entrega"))
            quando = (f"entregue {_ddmm(ent, hoje)}" + (" · com atraso" if o.get("no_prazo") is False else "")
                      if ent else "entregue, sem a data")
        elif tom == "sem_data":
            quando = "sem data na planilha"
        else:
            quando = ("venceu " if tom == "critico" else "até ") + _ddmm(venc, hoje)
        out.append({"o_que": o.get("descricao") or "", "quando": quando, "situacao": situacao, "cor": cor,
                    "tipo": "obrigacao", "_tom": tom, "_dia": venc, "_dias": dias})
    return out


def _do_calendario(recorrencias: list[dict], entregas: list[dict], hoje: date, alerta: int) -> list[dict]:
    """As ocorrências das recorrências de Entregável ou Medição (`contratos.calendario.ocorrencias`), com a cor pelo mesmo
    semáforo da planilha (`alerta` = a antecedência padrão dela):
    - **o mês corrente, todas**, como o calendário do contrato pinta: com o check, entregue; vencida sem ele, atrasada,
      MESMO que o dia seja de antes de a recorrência entrar no calendário (é o que a tela do contrato mostra);
    - **o mês que vem**, só as que vencem em até 7 dias (`A_VENCER_DIAS`);
    - **os meses anteriores**, só as atrasadas (sem o check) e só a partir do dia em que a recorrência entrou no
      calendário (o `_quando` da inclusão). Antes disso não há prova nem de entrega nem de falta (o check não existia), e
      o quadro não acusa atraso sem prova; a entregue de um mês anterior não é do mês.
    O check guarda só o dia previsto e quando foi marcado: o item diz os dois ("previsto 09/11 · marcado em 20/11"), nunca
    a hora do clique como a data da entrega."""
    marcadas = {(str(e.get("recorrencia_id") or ""), str(e.get("data") or "")): e for e in entregas}
    ini_mes, ate = hoje.replace(day=1), hoje + timedelta(days=A_VENCER_DIAS)
    out = []
    for rec in recorrencias:
        if not K.conta_entregavel({"tipo": rec.get("tipo"), "status": ""}):
            continue
        desde = _dia_br(rec.get("_quando"))
        comeco = min(desde, ini_mes) if desde else ini_mes
        a, m = comeco.year, comeco.month
        regra = _regra_da_recorrencia(rec)
        while (a, m) <= (ate.year, ate.month):
            for d in CAL.ocorrencias(rec, a, m):
                ent = marcadas.get((str(rec.get("_id") or ""), d.isoformat()))
                if (d.year, d.month) != (hoje.year, hoje.month):
                    if d > ate or (d < hoje and (ent or not desde or d < desde)):
                        continue
                tom = K.tom_obrigacao({"status": "Entregue" if ent else "", "vencimento": d.isoformat()}, hoje, alerta)
                situacao, cor = _situacao(tom, (d - hoje).days)
                if tom == "ok":
                    marcada = _dia_br(ent.get("_quando"))
                    quando = f"previsto {_ddmm(d, hoje)}" + (f" · marcado em {_ddmm(marcada, hoje)}" if marcada else "")
                else:
                    quando = ("venceu " if tom == "critico" else "até ") + _ddmm(d, hoje) + (f" · {regra}" if regra else "")
                out.append({"o_que": rec.get("nome") or "", "quando": quando, "situacao": situacao, "cor": cor,
                            "tipo": "recorrencia", "_tom": tom, "_dia": d, "_dias": (d - hoje).days})
            a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    return out


def _sem_nf(a: dict) -> bool:
    """O adicional aprovado e ainda sem NF: a situação que o `controle.com_datas` já calculou ("Aprovado — faturar":
    aprovado ou aprovado parcial, a memória enviada, sem a data do faturamento) e sem o número da NF."""
    return a.get("situacao") == _A_FATURAR and not a.get("nf")


def _url_contrato(cliente: str) -> str:
    """O Comando › Contratos daquele cliente: o endereço da própria tela (`#/c/<cliente>/<aba>`, o `rota()` do
    contratos.js), com o prefixo do Nexus quando há pedido (fora dele, o caminho como está)."""
    from ..prefixo import na_raiz
    return na_raiz(CONTRATOS_URL) + "#/c/" + quote(cliente, safe="") + "/" + ABA_DO_CARTAO


def _vazio(cliente: str) -> dict:
    return {"cliente": cliente, "n_usinas": None, "vigencia_ate": None, "aniversario_em": None, "url_contrato": None,
            "url_pasta": None, "itens": [], "sem_contrato_lido": True}


def contratos(dados: dict | None, clientes, hoje: date) -> dict:
    """O quadro Contratos: um cartão por cliente do filtro, os de mais atraso primeiro e os sem contrato lido no fim.

    `dados` = o `edicao.visao` do Comando › Contratos (o que a Visão gerencial lê em `gerencial_tela._contratos`: a carga
    + as edições do livro), ou None quando ele não abriu: `pronto` False, nenhum cartão e os números None (o quadro diz,
    e nada vira zero). As contas de hoje são refeitas aqui pelo `controle.com_datas` (idempotente): valem com o `hoje`
    desta conta, mesmo que a visão tenha sido montada noutra hora.

    `clientes` = os clientes DO CADASTRO das usinas do filtro (o `cliente` das linhas do raio-x). Um dict {cliente:
    quantas usinas no filtro} (um `Counter`) dá o `n_usinas` do cartão (o "N usinas" do mockup); um set deixa o
    `n_usinas` None (não se inventa). A ligação com o cliente do Contratos é UMA, a da Visão gerencial e da aba
    Indicadores (`comando.gerencial.chave_cliente`: sem acento, sem caixa, romano em número, "E1 Energia" = "E1"): duas
    grafias do cadastro do mesmo cliente viram um cartão (as usinas somadas); o cliente do cadastro sem contrato no
    Contratos (ou numa grafia que essa regra não liga) vira o cartão `sem_contrato_lido`, no fim, e nunca some. Grafia que
    deveria ligar e não liga se corrige UMA vez, no `chave_cliente` (vale para a Visão gerencial também), nunca aqui.
    Cliente vazio (usina sem cliente no cadastro) não tem cartão.

    Os itens: as obrigações de Entregável e Medição do mês (`_da_planilha`) e as ocorrências das recorrências do
    calendário (`_do_calendario`: o mês corrente inteiro; dos meses anteriores só as atrasadas desde que a recorrência
    entrou no calendário), atrasadas primeiro; por fim "Adicionais: N aprovados sem NF". No alto: `atrasados`,
    `a_vencer_7` (Levi: "a vencer em 7 dias": o que não foi entregue e vence de hoje até daqui a `A_VENCER_DIAS`),
    `adicionais_sem_nf` e `aniversarios_60` (o aniversário de 0 a 60 dias). A COR de cada item é o semáforo da planilha
    (a antecedência de cada linha) e o NÚMERO do alto é a régua dos 7 dias: os dois podem divergir (a linha com 15 dias
    de antecedência é âmbar a 10 dias e não conta; a com 1 dia é neutra a 3 dias e conta)."""
    if dados is None:
        return {"pronto": False, "atrasados": None, "a_vencer_7": None, "adicionais_sem_nf": None,
                "aniversarios_60": None, "cartoes": []}
    from ..comando.gerencial import chave_cliente
    dd = K.com_datas(dados, hoje)
    alerta = K.alerta_padrao(dd.get("parametros"))
    por_chave = {chave_cliente(c.get("cliente")): c for c in dd.get("contratos") or [] if c.get("cliente")}
    quantas = clientes if isinstance(clientes, Mapping) else dict.fromkeys(clientes or ())
    cartoes: dict = {}
    for nome, n in quantas.items():
        nome = " ".join(str(nome or "").split())
        ch = chave_cliente(nome)
        if not ch:
            continue
        if ch not in cartoes:
            c = por_chave.get(ch)
            cartoes[ch] = _vazio(nome) if c is None else {**_vazio(c["cliente"]), "sem_contrato_lido": False}
        if n is not None:
            cartoes[ch]["n_usinas"] = (cartoes[ch]["n_usinas"] or 0) + int(n)

    def do_cliente(lista, cli):
        return [x for x in dd.get(lista) or [] if x.get("cliente") == cli]

    tot = {"atrasados": 0, "a_vencer_7": 0, "adicionais_sem_nf": 0, "aniversarios_60": 0}
    urgencia: dict = {}
    for ch, cart in cartoes.items():
        if cart["sem_contrato_lido"]:
            continue
        c = por_chave[ch]
        cli, fim, pasta = c["cliente"], _dia(c.get("fim")), str(c.get("pasta") or "").strip()
        itens = (_da_planilha(do_cliente("obrigacoes", cli), hoje)
                 + _do_calendario(do_cliente("recorrencias", cli), do_cliente("entregas", cli), hoje, alerta))
        itens.sort(key=lambda i: (_ORDEM_TOM.get(i["_tom"], 9), i["_dia"] or date.max, i["o_que"]))
        atrasados = sum(1 for i in itens if i["_tom"] == "critico")
        a_vencer = sum(1 for i in itens if i["_tom"] != "ok" and _a_vencer(i["_dias"]))
        tot["atrasados"] += atrasados
        tot["a_vencer_7"] += a_vencer
        urgencia[ch] = (-atrasados, -a_vencer)
        for i in itens:
            del i["_tom"], i["_dia"], i["_dias"]
        sem_nf = sum(1 for a in do_cliente("adicionais", cli) if _sem_nf(a))
        if sem_nf:
            itens.append({"o_que": "Adicionais", "quando": f"{sem_nf} aprovado{'s' if sem_nf != 1 else ''} sem NF",
                          "situacao": "cobrar a NF", "cor": "alerta", "tipo": "adicionais"})
            tot["adicionais_sem_nf"] += sem_nf
        aniv = c.get("dias_aniversario")
        if aniv is not None and 0 <= aniv <= ANIVERSARIO_DIAS:
            tot["aniversarios_60"] += 1
        cart.update(vigencia_ate=fim.strftime("%m/%Y") if fim else None, aniversario_em=aniv,
                    url_contrato=_url_contrato(cli), url_pasta=pasta if _PASTA_SEGURA.match(pasta) else None,
                    itens=itens)

    # os de mais atraso primeiro, depois os de mais a vencer em 7 dias, depois o nome; os sem contrato lido no fim
    ordem = sorted(cartoes, key=lambda ch: (cartoes[ch]["sem_contrato_lido"], urgencia.get(ch, (0, 0)),
                                            _sem_acento(cartoes[ch]["cliente"])))
    return {"pronto": True, **tot, "cartoes": [cartoes[ch] for ch in ordem]}
