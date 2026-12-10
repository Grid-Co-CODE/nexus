"""A conta do bloco Manutenção da Visão do responsável (18/10/2026), pura: nada de rede, banco nem Flask.

Levi, 18/10/2026, ao trazer para a Visão o que um supervisor tinha no painel próprio: OS abertas e atrasadas, tarefas
paradas e o motivo, o programado × feito e a zeladoria, "pegando tudo do Fracttal ou Nexus". As fontes, todas no banco:
as tarefas das OS (`nexus_os · fato_tarefa_os`, lidas do Fracttal pelo Nexus), os motivos do PCM (`nexus_pcm_motivos`,
os do painel Fora da programação), as OS de chamado (`nexus_chamados`) e a programação (`nexus_programacao`, a cópia do
arquivo do PCM).

As réguas são as das telas donas, como no resto da Visão (nenhum indicador refeito com régua nova):
- atrasada é a do PCM (`DIAS_ALERTA` do robô da Gestão PCM): tarefa aberta com a Data Programada há MAIS de 10 dias,
  contada por tarefa como o PCM conta. Decisão do Levi: "Régua do PCM: +10 dias";
- a semana é a conta do Fechamento da semana do PCM (linhas do plano finalizadas ÷ linhas do plano, meta de 85%), na
  semana passada, FECHADA: na semana corrente a rolagem da noite tira da agenda o que não foi feito (vai às pendentes,
  fora do fato) e o "até hoje" saía inflado. O dia de hoje até agora só informa;
- nada conta duas vezes: a tarefa parada por motivo conta em Paradas e não nas atrasadas; a zeladoria tem a coluna dela;
  a OS de chamado já está em Chamados; Teste o PCM também tira; e o backoffice fica fora (decisão do Levi: o supervisor
  não age sobre elas, e elas já ficam fora da programação).
"""
from collections import Counter
from datetime import date, timedelta

from ..dados import equipamento as E
from ..dados import fatos as D
from ..dados.calendario import data_id
from . import pausas_app as PA

DIAS_ATRASO = 10
META_SEMANA = 85.0
LIMITE_PADRAO, LIMITE_MIN, LIMITE_MAX = 30, 10, 365
_VIVA = ("em_processo", "em_verificacao")
# a tarefa que mostra que a OS começou (Levi, 18/10/2026: separar nas OS abertas "o que não foi iniciado"): em progresso,
# pausada no App ou feita. Sem nenhuma, a OS em processo não foi iniciada (estado vazio não prova começo)
_COMECOU = ("em_progresso", "pausada", "finalizada")
# a OS não iniciada que pesa (16/11/2026, Levi, na Marabá 200: "tarefa não iniciada e que não está atrasada também não entra
# nesse meio do que está parado ou atrasado [...] Claro que tem urgências, corretivo emergencial, religamento remoto. Mas o
# que não é urgência? O supervisor realmente precisa estar sendo cobrado por isso?"): a urgência pelo tipo da tarefa; o
# atraso pela régua do PCM (`DIAS_ATRASO`); o resto está no prazo e não se cobra
URGENTES = ("religamento", "religamento_remoto", "corretiva_emergencial")


def _dia(v) -> date | None:
    n = D._id(v)
    try:
        return date(n // 10000, n // 100 % 100, n % 100) if n else None
    except ValueError:
        return None


def marcas_paradas(vigentes: dict, usina_de) -> list[dict]:
    """As marcas do recorte do painel Fora da programação (o motivo que tira da programação, ou a justificativa que
    veio do App), prontas para casar com as tarefas: a OS, o código canônico ("" = todos os ativos da OS) e a
    `tarefa_chave` (a mesma conta do fato). `usina_de(marca)` dá o `usina_id` da marca (o fato, quando casa, vence)."""
    out = []
    for iid, m in (vigentes or {}).items():
        if not isinstance(m, dict) or not (m.get("tira") or m.get("origem_motivo") == "app"):
            continue
        os_, chave = D._id(m.get("os")), D.tarefa_chave(m.get("tarefa"))
        if not os_ or not chave:
            continue
        # o porquê da pausa (16/11/2026, Levi: "tem que entender o motivo por que foi pausada [...] O supervisor
        # realmente tem esse poder de liberar? Ou está dependendo de quem?"): quem pausou (o técnico no App ou o PCM), a
        # observação dele e se o motivo tira da programação
        out.append({"usina_id": usina_de(m), "os": os_, "codigo": E.canon(m.get("codigo")), "chave": chave,
                    "motivo": D._txt(m.get("motivo")) or None, "desde": _dia(D.data_do_registro(m.get("desde"))),
                    "quem": D._txt(m.get("quem_motivo") or m.get("quem")) or None,
                    "origem": "app" if m.get("origem_motivo") == "app" else "pcm", "tira": bool(m.get("tira")),
                    "obs": D._txt(m.get("obs"))[:300] or None, "tarefa": D._txt(m.get("tarefa"))[:120] or None,
                    # o item da marca no livro dos motivos (rodada 4 da Minha equipe, 01/12/2026: o "Voltar para a
                    # programação" do menu da OS pausada tira o motivo por ele, como a tabela do Fora da programação)
                    "item": iid})
    return out


def _vazio() -> dict:
    return {"os_abertas": 0, "em_verificacao": 0, "nao_iniciadas": 0, "em_execucao": 0, "atrasadas": 0,
            "atrasadas_os": 0, "maior_atraso": None,
            "lista_atrasadas": [], "todas_atrasadas": [], "vencem": 0, "paradas": 0, "motivo_comum": None,
            "lista_paradas": [], "todas_paradas": [], "os_verificacao": [], "os_nao_iniciadas": [], "os_em_execucao": [],
            "pausadas_os": 0, "os_pausadas": [],
            "zeladoria_proxima": None, "zeladoria_vencida": None, "zeladoria_ultima": None,
            "tipos_abertos": []}


def _min(a, b):
    return b if a is None or (b is not None and b < a) else a


def tarefas_por_usina(tarefas, marcas: list[dict], os_de_chamado: set, hoje: date,
                      pausas: dict | None = None) -> dict[int, dict]:
    """Por `usina_id`, o que o bloco mostra (ver `_vazio`). `tarefas` = as linhas do fato (o banco pode dar tudo como
    texto); None = o fato ainda não está no banco: só as paradas, por marca, como o painel faz sem a Gestão PCM.
    `pausas` = {nº da OS: as tarefas pausadas com o motivo do App} (`pausas_app.por_os`); None = sem o livro do App: a OS
    pausada continua pausada, só sem o motivo."""
    idx = {(m["os"], m["codigo"], m["chave"]): m for m in marcas}
    out, abertas, verif, atr, tipo_atr, wids, paradas = {}, {}, {}, {}, {}, {}, {}
    comecou = set()
    # a OS em processo PAUSADA (10/12/2026, um supervisor: "to com essa OS pausada pelo operador, mas na visão
    # do supervisor consta como em execução"): a que tem tarefa viva pausada e nenhuma em progresso. Até aqui ela caía em
    # "em execução" (a pausada está no `_COMECOU`): a 15919, parada desde 09/10 esperando a peça, e a 18307, esperando
    # equipe, apareciam como trabalho andando. A tarefa pausada COM motivo do PCM continua nas Paradas (a marca vence)
    rodando, pausada = set(), set()
    info: dict = {}             # por OS: os tipos, os ativos e a data programada mais cedo das tarefas vivas

    def r_(uid):
        return out.setdefault(uid, _vazio())
    for t in tarefas or ():
        uid, os_ = D._id(t.get("usina_id")), D._id(t.get("os"))
        if not uid or not os_:
            continue
        r = r_(uid)
        wids[os_] = D._id(t.get("fracttal_os_id"))
        if D._txt(t.get("estado_tarefa")) in _COMECOU:
            comecou.add(os_)
        tipo, prog = D._txt(t.get("tipo_tarefa")), _dia(t.get("data_id_programada"))
        viva = D._txt(t.get("estado_tarefa")) != "finalizada" and D._txt(t.get("status_os")) in _VIVA
        if tipo == "zeladoria":
            if viva and prog:
                k = "zeladoria_proxima" if prog >= hoje else "zeladoria_vencida"
                r[k] = _min(r[k], prog)
            elif not viva:
                fim = _dia(t.get("data_id_fim"))
                if fim and (r["zeladoria_ultima"] is None or fim > r["zeladoria_ultima"]):
                    r["zeladoria_ultima"] = fim
            continue
        fora = D._int(t.get("do_backoffice")) == 1 or tipo == "teste" or os_ in os_de_chamado
        # a OS em verificação tem as tarefas feitas e espera o supervisor (a fila da Aprovação): conta como aberta e
        # esperando a aprovação qualquer que seja o estado da tarefa (revisão de 18/10/2026: só contava a tarefa viva)
        if D._txt(t.get("status_os")) == "em_verificacao" and not fora:
            abertas.setdefault(uid, set()).add(os_)
            verif.setdefault(uid, set()).add(os_)
        if not viva:
            continue
        ch = D._txt(t.get("tarefa_chave"))
        m = idx.get((os_, E.canon(t.get("codigo_ativo")), ch)) or idx.get((os_, "", ch))
        if m:
            paradas.setdefault(uid, []).append(m)
            continue
        if fora:
            continue
        est = D._txt(t.get("estado_tarefa"))
        if est == "em_progresso":
            rodando.add(os_)
        elif est == "pausada":
            pausada.add(os_)
        abertas.setdefault(uid, set()).add(os_)
        i = info.setdefault(os_, {"tipos": set(), "codigos": set(), "equipamentos": set(), "prog": None})
        if tipo:
            i["tipos"].add(tipo)
        if D._txt(t.get("codigo_ativo")):
            i["codigos"].add(D._txt(t.get("codigo_ativo")))
        if D._id(t.get("equipamento_id")):
            i["equipamentos"].add(D._id(t.get("equipamento_id")))
        i["prog"] = _min(i["prog"], prog)
        if prog:
            dias = (hoje - prog).days
            if dias > DIAS_ATRASO:
                r["atrasadas"] += 1
                a = atr.setdefault(uid, {})
                if dias > a.get(os_, -1):
                    a[os_], tipo_atr[os_] = dias, tipo or None
            if 0 <= (prog - hoje).days <= 1:
                r["vencem"] += 1
    if tarefas is None:
        for m in marcas:
            if m["usina_id"]:
                r_(m["usina_id"])
                paradas.setdefault(m["usina_id"], []).append(m)
    for uid, r in out.items():
        r["os_abertas"], r["em_verificacao"] = len(abertas.get(uid, ())), len(verif.get(uid, ()))
        # os tipos das OS abertas (Visão do gestor, 30/11/2026: o raio-x vê se há OS que mapeie o PR baixo)
        r["tipos_abertos"] = sorted({t for o in abertas.get(uid, ()) for t in (info.get(o) or {}).get("tipos", ())})
        em_processo = abertas.get(uid, set()) - verif.get(uid, set())
        paus = ((em_processo & comecou) & pausada) - rodando
        r["nao_iniciadas"] = len(em_processo - comecou)
        r["pausadas_os"] = len(paus)
        r["em_execucao"] = len(em_processo) - r["nao_iniciadas"] - r["pausadas_os"]
        # as OS de cada estado, com o id do Fracttal (o card da OS): o prontuário da usina as lista (12/11/2026, Levi:
        # "mesmo dando drill down, a informação direta ali na lata"). Cada contagem de cima é o tamanho da lista dela
        r["os_verificacao"] = [{"os": o, "wid": wids.get(o)} for o in sorted(verif.get(uid, ()))]
        r["os_nao_iniciadas"] = [_nao_iniciada(o, wids.get(o), info.get(o), hoje) for o in sorted(em_processo - comecou)]
        r["os_em_execucao"] = [{"os": o, "wid": wids.get(o)} for o in sorted((em_processo & comecou) - paus)]
        # a pausada com o porquê e o desde, da mais antiga para a mais nova (o motivo é o do App: `pausas_app.resumo`)
        r["os_pausadas"] = sorted(({"os": o, "wid": wids.get(o), **PA.resumo((pausas or {}).get(o))} for o in paus),
                                  key=lambda x: (x["desde"] is None, x["desde"] or 0, x["os"]))
        a = atr.get(uid, {})
        r["atrasadas_os"], r["maior_atraso"] = len(a), (max(a.values()) if a else None)
        # a linha da Visão geral mostra as 5 piores; a janela da equipe, todas (Levi, 28/10/2026, sobre o "e mais" do Em
        # quê cobrar: "tem que dar para expandir esses 'e mais' o supervisor deve saber o que é")
        r["todas_atrasadas"] = [{"os": o, "wid": wids.get(o), "dias": d, "tipo": tipo_atr.get(o)}
                                for o, d in sorted(a.items(), key=lambda kv: (-kv[1], kv[0]))]
        r["lista_atrasadas"] = r["todas_atrasadas"][:5]
        ps = paradas.get(uid, [])
        r["paradas"] = len(ps)
        cont = Counter(m["motivo"] for m in ps if m["motivo"])
        r["motivo_comum"] = sorted(cont.items(), key=lambda kv: (-kv[1], kv[0]))[0][0] if cont else None
        unicas = {(m["os"], m["codigo"], m["chave"]): m for m in ps}
        r["todas_paradas"] = [{"os": m["os"], "wid": wids.get(m["os"]), "motivo": m["motivo"], "desde": m["desde"],
                               "quem": m["quem"], "origem": m.get("origem"), "tira": m.get("tira"), "obs": m.get("obs"),
                               "tarefa": m.get("tarefa"), "item": m.get("item")}
                              for m in sorted(unicas.values(), key=lambda m: (m["desde"] or date.max, m["os"]))]
        r["lista_paradas"] = r["todas_paradas"][:5]
    return out


def _nao_iniciada(os_, wid, i: dict | None, hoje: date) -> dict:
    """A OS não iniciada com o que pesa: os tipos e os ativos das tarefas, a data programada mais cedo, os dias desde ela
    (negativo = ainda vem), `urgente` (religamento, religamento remoto, corretiva emergencial) e `atrasada` (a régua do
    PCM: programada há mais de `DIAS_ATRASO` dias). O resto está no prazo."""
    i = i or {}
    tipos = sorted(i.get("tipos") or ())
    prog = i.get("prog")
    dias = (hoje - prog).days if prog else None
    return {"os": os_, "wid": wid, "tipos": tipos, "codigos": sorted(i.get("codigos") or ()),
            "equipamentos": sorted(i.get("equipamentos") or ()), "programada": prog, "dias": dias,
            "urgente": any(t in URGENTES for t in tipos), "atrasada": dias is not None and dias > DIAS_ATRASO}


def semana_por_usina(prog: list[dict], hoje: date, agora_hhmm: str) -> dict[int, dict]:
    """Por `usina_id`: a semana passada pela conta do Fechamento (linhas do plano e as finalizadas; sem linha da usina,
    `passada_pct` None, nunca 0%) e o dia de hoje até agora (as linhas cujo horário de início já passou)."""
    segunda = hoje - timedelta(days=hoje.weekday())
    passada = segunda - timedelta(days=7)
    pid, hid = data_id(passada), data_id(hoje)
    ano, sem, _ = passada.isocalendar()
    out = {}

    def r_(uid):
        return out.setdefault(uid, {"passada": f"{ano}-W{sem:02d}", "passada_prog": 0, "passada_feitas": 0,
                                    "passada_pct": None, "hoje_devidas": 0, "hoje_feitas": 0})
    for l in prog or ():
        uid = D._id(l.get("usina_id"))
        if not uid:
            continue
        feita = D._txt(l.get("status_execucao")) == "finalizada"
        if D._int(l.get("data_id_semana")) == pid:
            r = r_(uid)
            r["passada_prog"] += 1
            r["passada_feitas"] += feita
        elif D._int(l.get("data_id_programada")) == hid:
            hora = D._txt(l.get("hora_inicio"))
            if hora and hora <= agora_hhmm:
                r = r_(uid)
                r["hoje_devidas"] += 1
                r["hoje_feitas"] += feita
    for r in out.values():
        p = r["passada_prog"]
        r["passada_pct"] = round(100.0 * r["passada_feitas"] / p, 1) if p else None
    return out
