"""Os dados da visão do técnico (25/12/2026): junta o que o Nexus já calcula e recorta pelas usinas e pela pessoa da sessão.

Nenhum número novo: cada um é o da tela dona (as OS da Manutenção da Visão do responsável, a semana do PCM, as Rondas, a PT
e o placar do App). Quem chama já passou por `setor_telas.tecnico_da_sessao()`; o `uids` é sempre o de `usinas_do_tecnico()`."""
from __future__ import annotations

import logging
import re
from datetime import date, timedelta

from flask import current_app

from ...campo import tecnicos, visao

_log = logging.getLogger("nexus.tecnico")
JANELA_DIAS = 90            # a janela dos livros do App (rondas, PT e APR)
DIAS_PT = ("segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo")
SITUACAO_OS = {"devolvida": ("Devolvida", "alerta"), "atrasada": ("Atrasada", "critico"),
               "nao_iniciada": ("A fazer", "neutro"), "pausada": ("Pausada", "alerta"),
               "em_execucao": ("Em execução", "ok")}       # a em verificação já foi feita: fica fora (Levi, 29/12/2026)
ORDEM_OS = {k: i for i, k in enumerate(SITUACAO_OS)}
TIPOS_OS = {"corretiva": "Corretiva", "preventiva": "Preventiva", "preditiva": "Preditiva", "inspecao": "Inspeção",
            "ronda": "Ronda", "melhoria": "Melhoria", "religamento": "Religamento", "handover": "Handover"}
SITUACAO_PROG = {"Finalizada": ("Feita", "ok"), "Em progresso": ("Em execução", "ok"), "Pausada": ("Pausada", "alerta"),
                 "Não iniciada": ("Programada", "neutro")}


class Fontes:
    """Cada fonte isolada: a que falha devolve o vazio e entra em `faltou`, e a tela diz qual não carregou."""

    def __init__(self):
        self.faltou: list[str] = []

    def ler(self, nome, f, vazio):
        try:
            return f()
        except Exception as e:      # noqa: BLE001 — uma fonte fora não derruba a tela do técnico
            _log.warning("visão do técnico: %s não carregou (%s: %s)", nome, type(e).__name__, str(e)[:160])
            if nome not in self.faltou:
                self.faltou.append(nome)
            return vazio


def usina_curta(nome) -> str:
    from ...pcm import quadro
    return quadro.usina_curta(nome)


def _dados(leitura) -> dict:
    """O conteúdo de uma conta do Campo; a leitura que falhou e não tem cópia vira erro (a tela diz que não carregou)."""
    if leitura.erro and not leitura.dados:
        raise RuntimeError(leitura.erro)
    return leitura.dados or {}


def _pessoas(b) -> dict:
    from ..campo.minha_equipe_tela import _pessoa_por_nome
    return _pessoa_por_nome(current_app.config, b)


# ── a semana do PCM ──────────────────────────────────────────────────────────────────────────────────────────────────
def equipe(b, pid: int, uids: set[int]) -> dict:
    """A equipe do técnico é a da ficha (`tecnicos.da_equipe`): {"usinas": {usina_id}, "pessoas": {pessoa_id: nome}, "nome"}. Até
    29/12/2026 eram as usinas do mesmo Responsável UFV, e a "equipe" de um técnico chegava a dezenas de pessoas.
    Sem usina nenhuma (as dele não foram lidas) não há equipe: fecha, nunca abre pela dos colegas."""
    if not uids:
        return {"usinas": set(), "pessoas": {}, "nome": ""}
    e = tecnicos.da_equipe(current_app, pid)
    return {"usinas": set(uids) | e["usinas"], "pessoas": e["pessoas"], "nome": b.nome_equipe.get(e["equipe_id"]) or ""}


def semana(b, pid: int, uids: set[int], qual: int = 0) -> dict | None:
    """A semana corrente (0) ou a próxima (1) da programação do PCM para a equipe: {"week", "num", "de", "ate", "dias": [{"id",
    "data", "hoje"}], "rows": as linhas do arquivo, com `_uid`, `_tid` e `_quem`, "pessoas": uma por pessoa, "hoje": as OS da
    equipe hoje, "n" e "feitas" da equipe, "meu_n" e "minhas_feitas" dele}. Entra a tarefa nas usinas da equipe e a de alguém dela
    em qualquer usina: com a equipe do tamanho certo, o apoio na usina de outra é comum. None = a semana ainda não foi publicada."""
    from ...dados.programacao import _pessoa
    from ...pcm import fonte, historico_banco, quadro
    from ...pcm import semana as S
    dia_hoje = quadro.hoje()
    ano, num, _ = (dia_hoje + timedelta(days=7 * qual)).isocalendar()
    week = f"{ano}-W{num:02d}"
    lei = fonte.ler(current_app.config)
    if lei.erro and not lei.dados:
        raise RuntimeError(lei.erro)
    sem = S.achar(lei.dados, week)
    if not sem:
        return None
    ids, eq = _pessoas(b), equipe(b, pid, uids)
    seg = historico_banco.segunda(week)
    dia_da = {d: seg + timedelta(days=i) for i, d in enumerate(quadro.DIAS)}
    rows = []
    for r in sem.get("rows") or ():
        d, quem = quadro.dia_de(r.get("dia")), str(r.get("resp_os") or "").strip()
        tid = _pessoa(ids, quem)
        uid = b.lig.usina(r.get("usina") or "", r.get("codigo") or "")[0] if d else None
        if d and (uid in eq["usinas"] or tid in eq["pessoas"]):
            rows.append({**r, "_uid": uid, "_tid": tid, "_dia": d,
                         "_quem": "Você" if tid == pid else eq["pessoas"].get(tid) or visao.nome_curto(quem) or "Sem técnico"})
    da_equipe = _por_os([r for r in rows if r["_tid"] in eq["pessoas"]], b, dia_da, dia_hoje)
    minhas = [g for g in da_equipe if "Você" in g["quem"]]
    # o sábado e o domingo só quando há tarefa neles: a semana de cinco dias não ganha duas colunas vazias
    com = {r["_dia"] for r in rows}
    dias = [d for i, d in enumerate(quadro.DIAS) if i < 5 or d in com]
    return {"week": week, "num": num, "de": f"{seg:%d/%m}", "ate": f"{dia_da[dias[-1]]:%d/%m}",
            "dias": [{"id": d, "data": f"{dia_da[d]:%d/%m}", "hoje": dia_da[d] == dia_hoje} for d in dias],
            "rows": rows, "pessoas": _resumo_da_equipe(rows, eq["pessoas"], pid, b, dia_da, dia_hoje),
            "equipe": eq["nome"], "hoje": [g for g in da_equipe if g["hoje"]],
            "n": len(da_equipe), "feitas": sum(1 for g in da_equipe if g["feita"]),
            "meu_n": len(minhas), "minhas_feitas": sum(1 for g in minhas if g["feita"])}


def _por_os(rows: list[dict], b, dia_da: dict, dia_hoje: date) -> list[dict]:
    """Um item por OS e dia (o arquivo traz uma linha por tarefa e ativo), na ordem do dia e da hora."""
    from ...pcm import quadro
    grupos: dict[tuple, dict] = {}
    for r in rows:
        os_ = visao.D._id(r.get("os_id"))
        g = grupos.setdefault((r["_dia"], os_), {"os": os_, "dia": r["_dia"], "tarefas": [], "estados": [], "ini": "", "fim": "",
                                                 "quem": [], "usina_id": r["_uid"],
                                                 "usina": (b.por_id.get(r["_uid"]) or {}).get("nome") or quadro.usina_curta(r.get("usina"))})
        t = quadro.nome_da_tarefa(r.get("tarefa")) or str(r.get("tarefa") or "")
        if t and t not in g["tarefas"]:
            g["tarefas"].append(t)
        if r["_quem"] not in g["quem"]:
            g["quem"].append(r["_quem"])
        g["estados"].append(quadro.estado(r))
        ini, fim = str(r.get("h_ini") or "")[:5], str(r.get("h_fim") or "")[:5]
        g["ini"] = min(x for x in (g["ini"], ini) if x) if g["ini"] or ini else ""
        g["fim"] = max(g["fim"], fim)
    for g in grupos.values():
        est, ts, quando = _estado_da_os(g.pop("estados")), g.pop("tarefas"), dia_da[g["dia"]]
        rot, cor = ("Não feita", "critico") if est == "Não iniciada" and quando < dia_hoje else SITUACAO_PROG[est]
        g.update(titulo=(ts[0] if ts else "Tarefa sem nome") + (f" e mais {len(ts) - 1}" if len(ts) > 1 else ""),
                 situacao=rot, cor=cor, feita=est == "Finalizada", hoje=quando == dia_hoje)
    return sorted(grupos.values(), key=lambda g: (dia_da[g["dia"]], g["ini"] or "99", g["os"] or 0))


def _resumo_da_equipe(rows: list[dict], pessoas: dict[int, str], pid: int, b, dia_da: dict, dia_hoje: date) -> list[dict]:
    """[{"nome", "eu", "hoje": as usinas de hoje, "n": as OS da semana}]: ele primeiro, depois quem tem OS hoje. Só a equipe: quem
    veio de fora ajudar numa usina dela aparece no cartão da tarefa. Nada que compare um com o outro: nem nota, nem ponto, nem
    quantas cada um fez."""
    de: dict[str, list] = {"Você": [], **{n: [] for p, n in pessoas.items() if p != pid}}
    for r in rows:
        if r["_tid"] in pessoas:
            de[r["_quem"]].append(r)
    out = []
    for nome, rs in de.items():
        oss = _por_os(rs, b, dia_da, dia_hoje)
        out.append({"nome": nome, "eu": nome == "Você", "hoje": list(dict.fromkeys(g["usina"] for g in oss if g["hoje"])),
                    "n": len({g["os"] for g in oss})})
    return sorted(out, key=lambda p: (not p["eu"], not p["hoje"], not p["n"], p["nome"].lower()))


def kanban(sem: dict, uids: set[int], so_minhas: bool, os_abre: bool) -> dict:
    """O quadro da semana, pelo motor do Quadro do PCM (`pcm.quadro.montar`), para o mesmo `pcm/_quadro_kanban.html`, só
    leitura. A OS abre (`abre`) só na usina que é dele; a tarefa que não foi feita se justifica (`just`), a da equipe inteira."""
    from ...pcm import quadro
    from ...pcm import telas as PT
    rows = [r for r in sem["rows"] if not so_minhas or r["_quem"] == "Você"]
    q = quadro.montar({"week": sem["week"], "rows": rows, "pendentes": []}, [], {}, todos=True)
    PT._motivos_no_quadro(current_app.config, q)            # o motivo de cada tarefa, como no Quadro do PCM
    por = {c["id"]: c for c in q["colunas"]}
    q["colunas"] = []
    for d in sem["dias"]:
        c = por.get(d["id"]) or {"id": d["id"], "nome": quadro.NOMES_DIA[d["id"]], "n": 0, "horas": "0 h", "carga": 0, "cartoes": []}
        for k in c["cartoes"]:
            k.update(abre=os_abre and k["os"].isdigit() and k["uid"] in uids, eq="", tec=k["_r"]["_quem"], frep=False,
                     just=os_abre and k["os"].isdigit() and k["st"] != "Finalizada")
        c.update(data=d["data"], hoje=d["hoje"], novas=None)            # "criada após o plano" é assunto do PCM
        q["colunas"].append(c)
    q["tecnicos"] = sorted({r["_quem"] for r in rows}, key=lambda n: (n != "Você", n.lower()))
    q["usinas"] = sorted({quadro.usina_curta(r.get("usina")) for r in rows}, key=str.lower)
    return q


def _estado_da_os(estados: list[str]) -> str:
    """A OS do dia pelas linhas dela: feita só com todas feitas; andando com qualquer uma andando ou já feita."""
    s = set(estados)
    if s == {"Finalizada"}:
        return "Finalizada"
    if "Em progresso" in s:
        return "Em progresso"
    if "Pausada" in s:
        return "Pausada"
    return "Em progresso" if "Finalizada" in s else "Não iniciada"


# ── as OS abertas das usinas ─────────────────────────────────────────────────────────────────────────────────────────
def _manutencao() -> dict:
    """{usina_id: as OS abertas}, pela conta do bloco Manutenção da Visão do responsável, pronta na memória."""
    def calcular():
        from ...campo import responsaveis as R
        agora = visao._agora()
        por, info = R.manutencao_fonte(visao._Base(), agora.date(), agora)
        if not info["publicado"]:
            raise visao.SemBanco("as OS do Fracttal ainda não chegaram ao banco")
        return {"por": por, "gerado_em": info["gerado_em"]}
    return _dados(visao._ler(("tecnico_manutencao",), calcular))


def ordens(b, pid: int, uids: set[int], devolvidas: dict[str, str] | None = None, pessoas=()) -> dict:
    """{"linhas", "foto"}: as OS abertas das usinas `uids`, uma por linha, com a situação, o técnico e `minha`; com `pessoas` (a
    equipe), também as que a programação deu a alguém dela noutra usina: o que a Programação mostra aberto está aqui (29/12/2026,
    Levi: "só aparece duas mas quando vou na programação tem várias"). Quem é o técnico: o atribuído no Fracttal (a lista central
    do servidor) e, sem ela, o da programação do PCM. A devolvida é a que o App diz (o extrato dos pontos); a atrasada, a régua do
    PCM (programada há mais de 10 dias). A em verificação já foi feita e espera o supervisor: não aparece (Levi, 29/12/2026)."""
    from ...campo import responsaveis as R
    from ...dados.programacao import _pessoa
    from ..comando.prontuario_dados import da_lista_central
    m = _manutencao()
    devolvidas = devolvidas or {}
    da_prog, motivo = _tecnico_da_programacao(b), motivos_das_os()
    linhas = []
    for uid, r in m["por"].items():
        if uid not in uids and not pessoas:
            continue
        atr = {x["os"]: x["dias"] for x in r.get("todas_atrasadas") or ()}
        for chave, sit in (("os_nao_iniciadas", "nao_iniciada"), ("os_pausadas", "pausada"), ("os_em_execucao", "em_execucao")):
            for x in r.get(chave) or ():
                n, s = x["os"], sit
                if uid not in uids and da_prog.get(n, ("", None, ""))[1] not in pessoas:
                    continue
                if str(n) in devolvidas:
                    s = "devolvida"
                elif sit == "nao_iniciada" and n in atr:
                    s = "atrasada"
                prog = x.get("programada")
                mot = motivo.get(n) or ""           # o do livro do PCM, lido agora: o do retrato do Fracttal chega depois
                nota = (devolvidas[str(n)] if s == "devolvida" else f"há {atr[n]} dias" if s == "atrasada"
                        else mot or str(x.get("motivo") or "Sem motivo registrado") if s == "pausada" else mot)
                if mot and mot != nota:
                    nota = f"{nota} · {mot}"
                linhas.append({"os": n, "usina_id": uid, "usina": (b.por_id.get(uid) or {}).get("nome") or f"Usina {uid}",
                               "tipo": ", ".join(TIPOS_OS.get(t, t.replace("_", " ").capitalize()) for t in x.get("tipos") or ()),
                               "programada": prog, "prog_txt": f"{prog:%d/%m}" if prog else "", "sit": s,
                               "rotulo": SITUACAO_OS[s][0], "cor": SITUACAO_OS[s][1], "nota": nota, "motivo": mot})
    central = da_lista_central([x["os"] for x in linhas])
    pessoas = _pessoas(b)
    for x in linhas:
        c = central.get(str(x["os"])) or {}
        tid = _pessoa(pessoas, c["tecnico"]) if c.get("tecnico") else None
        nome_prog, tid_prog, tarefa = da_prog.get(x["os"], ("", None, ""))
        x["titulo"] = c.get("titulo") or tarefa or x["tipo"] or "Sem descrição"
        x["tecnico"] = visao.nome_curto(c.get("tecnico") or nome_prog) or ""
        x["minha"] = pid in (tid, tid_prog)
    linhas.sort(key=lambda x: (ORDEM_OS[x["sit"]], x["programada"] or date.max, x["os"]))
    return {"linhas": linhas, "foto": R.foto_das_os(m["gerado_em"], visao._agora())}


def motivos_das_os() -> dict[int, str]:
    """{nº da OS: o motivo de não ter sido feita}, do livro do PCM. Sem o livro, vazio: a lista sai sem o motivo."""
    from ...pcm import motivos as M
    try:
        vig = M.vigentes(current_app.config, M.ler(current_app.config))
    except Exception as e:      # noqa: BLE001 — o motivo é um a mais: sem ele, a OS aparece do mesmo jeito
        _log.warning("visão do técnico: os motivos não carregaram (%s)", type(e).__name__)
        return {}
    return {int(m["os"]): m["motivo"] for k, m in vig.items() if not k.startswith("_") and str(m["os"]).isdigit()}


def _tecnico_da_programacao(b) -> dict[int, tuple[str, int | None, str]]:
    """{nº da OS: (nome, pessoa_id, tarefa)} da programação do PCM: da semana passada em diante, a mais nova vence. A
    tarefa é a reserva do título: a lista central só tem a OS que o servidor já leu do Fracttal."""
    from ...dados.programacao import _pessoa
    from ...pcm import fonte, quadro
    try:
        dados = fonte.ler(current_app.config).dados or {}
    except Exception:       # noqa: BLE001 — sem a programação, vale só o Fracttal
        return {}
    ano, num, _ = (visao._agora().date() - timedelta(days=7)).isocalendar()
    desde, pessoas, out = f"{ano}-W{num:02d}", _pessoas(b), {}
    for s in sorted((s for s in dados.get("semanas") or [] if str(s.get("week") or "") >= desde),
                    key=lambda s: str(s["week"])):
        for r in s.get("rows") or ():
            n, nome = visao.D._id(r.get("os_id")), str(r.get("resp_os") or "").strip()
            if n and nome:
                out[n] = (nome, _pessoa(pessoas, nome), quadro.nome_da_tarefa(r.get("tarefa")) or "")
    return out


# ── as usinas ────────────────────────────────────────────────────────────────────────────────────────────────────────
# as cores da Sala de controle: vermelho e laranja pelo `grau`; sem leitura e sem sol não são problema da usina
SITUACAO_USINA = {"parada": ("Parada", "critico"), "critico": ("Crítica", "critico"), "atencao": ("Atenção", "severo"),
                  "sem_leitura": ("Sem leitura", "neutro"), "normal": ("Normal", "ok"), "sem_sol": ("Sem sol", "neutro")}


def _pintar(u: dict) -> None:
    u["rotulo"], u["cor"] = SITUACAO_USINA[u["grau"] or u["sit"]]


def _sem_as_contas(texto: str) -> str:
    """O motivo sem as strings e os chamados, que têm coluna ou número próprio na tela."""
    return " · ".join(t for t in texto.split(" · ") if not re.fullmatch(r"\d+ (chamados? abertos?|strings? abaixo do esperado)", t))


def _aviso_do_tempo_real(est: dict) -> str:
    """Por que nenhuma usina tem leitura; "" quando o tempo real veio. A plataforma monta sozinha das 5h às 19h."""
    if est["tr_erro"]:
        return "O tempo real não respondeu agora."
    if est.get("tr_montando"):
        return "O tempo real das usinas ainda não está pronto. Durante o dia, ele volta sozinho em alguns minutos."
    return ""


def usinas(pid: int, uids: set[int]) -> dict:
    """A lista "Minhas usinas" do App (`perf_campo.lista`), já na ordem de atenção, só com as usinas do portão."""
    from ...campo import perf_campo as P
    est = P.estado(current_app.config)
    linhas = [x for x in P.lista(est, pid, "minhas", False)["usinas"] if x["id"] in uids]
    aviso = _aviso_do_tempo_real(est)
    for x in linhas:
        _pintar(x)
        if aviso:       # o aviso no alto já explica: a mesma frase em cada linha só repete
            x["motivo"] = " · ".join(t for t in x["motivo"].split(" · ") if t != P.NAO_TROUXE)
        x["obs"] = _sem_as_contas(x["motivo"])
    return {"linhas": linhas, "leitura": f"{est['agora']:%H:%M}", "contagens": P.contagens(linhas),
            "aviso": aviso}


def usina(uid: int) -> dict:
    from ...campo import perf_campo as P
    est = P.estado(current_app.config)
    d = {**P.detalhe(est, uid), "aviso": _aviso_do_tempo_real(est), "tem_hoje": bool(est["tr"].get(uid))}
    _pintar(d["usina"])
    d["obs"] = _sem_as_contas(d["causa"])
    return d


def mapa(linhas: list[dict]) -> dict:
    """O mapa das usinas dele (nunca a posição da pessoa), desenhado no servidor: a coordenada não vira texto."""
    from ...campo import mapa_responsaveis as MR
    coords, erro = MR.coordenadas()
    m = MR.desenho([{"usina_id": x["id"], "usina": x["nome"], "nivel": {"severo": "atencao"}.get(x["cor"], x["cor"])} for x in linhas], coords)
    return {**m, "erro": erro}


# ── as rondas ────────────────────────────────────────────────────────────────────────────────────────────────────────
def rondas(pid: int, uids: set[int]) -> dict:
    """{"feitas", "pendentes", "sem_cobranca"} das usinas dele em 90 dias. A qualidade só aparece na ronda que ele fez: a
    nota avalia quem fez."""
    from ...campo.versao_cliente import chave_da_ronda
    d = _dados(visao.rondas())
    feitas = []
    for r in d.get("todas") or ():
        if r.get("usina_id") not in uids:
            continue
        minha = r.get("pessoa_id") == pid
        feitas.append({"usina_id": r["usina_id"], "usina": r.get("usina") or "", "data": r.get("data") or "",
                       "tipo": r.get("tipo") or "", "ini": r.get("ini_hm") or "", "dur": r.get("dur_min"),
                       "tecnico": r.get("tecnico") or "", "minha": minha, "nota": r.get("nota") if minha else None,
                       "os": visao.D._id(r.get("os")) if not r.get("sem_os") else None,
                       "pend": r.get("pend_obs") or "", "chave": chave_da_ronda(r)})
    feitas.sort(key=lambda r: (r["data"], r["ini"]), reverse=True)
    cob = [c for c in d.get("cobertura") or () if c.get("usina_id") in uids]
    pend = sorted((visao._item_pendente(c) for c in cob if visao._pendente(c)), key=lambda c: (-c["dias"], c["usina"]))
    return {"feitas": feitas, "pendentes": pend, "cobradas": len(cob)}


def mural_das_rondas(uids: set[int], faixa: str = "", sujidade: int = 0, vegetacao: int = 0) -> dict:
    """O dashboard das Rondas nas usinas dele (29/12/2026, Levi: "na visão do técnico na parte de rondas quero uma visão
    parecida com as rondas do cliente"): {"leitura", "r", "mural", "sem_limpeza"}, a MESMA conta das Rondas do cliente
    (`versao_cliente.rondas` e `.mural`, que são a do Mural da Grid), só com as usinas dele e o mês de hoje. Ela não traz
    supervisor, técnico, equipe nem nota. A usina a que o App pede a ronda longa diz isso nas Observações: é o que o técnico
    precisa saber antes de ir, e a faixa do atraso não mostra."""
    from ...campo import ronda_checklist
    from ...campo import versao_cliente as VCL
    from ..campo import _limpeza_das_usinas, luvas_por_ronda
    leitura = visao.rondas()
    d, hoje = _dados(leitura), visao._agora().date()
    cob = [c for c in d.get("cobertura") or () if c.get("usina_id") in uids]
    leituras, sem_limpeza = _limpeza_das_usinas()
    r = VCL.rondas({**d, "cobertura": cob}, uids, hoje.replace(day=1), respostas=ronda_checklist.respostas(), hoje=hoje,
                   luvas=luvas_por_ronda())
    m = VCL.mural(r, cob, leituras, faixa=faixa, sujidade=sujidade, vegetacao=vegetacao)
    longas = {c["usina_id"] for c in cob if visao.LONGA_PENDENTE in str(c.get("falhas") or "").lower()}
    for x in m["linhas"]:
        if x["usina_id"] in longas:
            x["obs"] = ["pede a ronda longa", *x["obs"]]
    return {"leitura": leitura, "r": r, "mural": m, "sem_limpeza": sem_limpeza}


def ronda(uid: int, chave: str) -> dict | None:
    """A ronda do livro pela chave opaca do endereço, só na usina pedida."""
    from ...campo.versao_cliente import chave_da_ronda
    d = _dados(visao.rondas())
    return next((r for r in d.get("todas") or () if r.get("usina_id") == uid and chave_da_ronda(r) == chave), None)


def ronda_detalhe(crua: dict, pid: int) -> dict:
    """O que a barra lateral mostra de uma ronda: o checklist da OS (`ronda_checklist`) ou o que o fato já traz."""
    from ...campo import ronda_checklist
    resp = visao.resposta_da_ronda(crua, ronda_checklist.respostas()) or {}
    minha = crua.get("pessoa_id") == pid
    return {"usina": crua.get("usina") or "", "tipo": crua.get("tipo") or "", "data": crua.get("data") or "",
            "ini": crua.get("ini_hm") or "", "fim": crua.get("fim_hm") or "", "dur": crua.get("dur_min"),
            "tecnico": crua.get("tecnico") or "", "minha": minha, "nota": crua.get("nota") if minha else None,
            "os": visao.D._id(crua.get("os")) if not crua.get("sem_os") else None, "lida": bool(resp),
            "sujidade": resp.get("sujidade"), "vegetacao": resp.get("vegetacao"), "vala": resp.get("vala") or "",
            "sensores_sujos": resp.get("sensores_sujos") or [], "pend": (crua.get("pend_obs") or "") if minha else ""}


# ── a APR e a PT ─────────────────────────────────────────────────────────────────────────────────────────────────────
SITUACAO_PT = {"aguardando": ("Aguardando", "alerta"), "de_acordo": ("De acordo", "ok"),
               "negada": ("Não autorizada", "critico"), "vencida": ("Vencida", "neutro")}


def _dele(p: dict, pid: int, cod: str) -> bool:
    return bool((cod and p.get("solicitante_hmac") == cod.lower()) or (pid and p.get("solicitante_pessoa_id") == pid))


def _atividades(itens) -> str:
    """As atividades críticas marcadas. A PT traz cada uma com a contagem do checklist ("Trabalho com escada: 5 sim, 0
    não"); aqui só o nome."""
    return ", ".join(x for x in dict.fromkeys(str(i).split(":")[0].strip() for i in itens or ()) if x)


def seguranca(b, pid: int, cod: str, uids: set[int]) -> dict:
    """{"linhas", "contagens"}: as PT que ele pediu e as APR que ele fez, a mais nova primeiro. Só consulta."""
    from ...hseq import apr as APR
    d = _dados(visao.pts())
    linhas = []
    for p in (d.get("aguardando") or []) + (d.get("historico") or []):
        if not _dele(p, pid, cod):
            continue
        rot, cor = SITUACAO_PT.get(p["situacao"], (p["situacao"], "neutro"))
        linhas.append({"tipo": "PT", "numero": p["numero"], "codigo": p.get("codigo") or "", "os": visao.D._id(p.get("os")),
                       "usina": p.get("usina") or "", "usina_id": p.get("usina_id"), "quando": p.get("criada"),
                       "sit": p["situacao"], "rotulo": rot, "cor": cor, "motivo": p.get("motivo") or "",
                       "decisao": " · ".join(x for x in (p.get("decidida_por") or "", f"{p['decidida']:%d/%m %H:%M}"
                                                         if p.get("decidida") else "") if x),
                       "atividade": _atividades(p.get("atividades")), "pdf": p["situacao"] == "de_acordo"})
    cod_l = cod.lower()
    for x in visao._livro(APR.LIVRO, APR.ABA) if cod_l else ():
        if str(x.get("Técnico (HMAC)") or "").strip().lower() != cod_l:
            continue
        uid = b.lig.usina(str(x.get("Usina") or ""), str(x.get("Código do ativo") or ""))[0]
        pediu = str(x.get("Precisa de PT") or "").strip().lower() == "sim" and not str(x.get("PT") or "").strip()
        linhas.append({"tipo": "APR", "numero": str(x.get("Tipo") or "").strip(), "codigo": str(x.get("APR") or "").strip(),
                       "os": visao.D._id(x.get("OS")), "usina": b.onde(uid, str(x.get("Usina") or ""))["usina"],
                       "usina_id": uid, "quando": visao._dt(x.get("Criada em")), "sit": "sem_pt" if pediu else "registrada",
                       "rotulo": "Sem a PT pedida" if pediu else "Registrada", "cor": "critico" if pediu else "ok",
                       "motivo": "", "decisao": "", "pdf": True,
                       "atividade": _atividades(str(x.get("Atividades críticas") or "").split(";"))})
    linhas.sort(key=lambda x: x["quando"].timestamp() if x["quando"] else 0, reverse=True)
    for x in linhas:
        # a OS de usina que não é mais dele não abre: fica o número, sem o endereço
        x["abre"] = bool(x["os"] and x["usina_id"] in uids)
    n = lambda *sits: sum(1 for x in linhas if x["sit"] in sits)      # noqa: E731
    return {"linhas": linhas, "contagens": {"aguardando": n("aguardando"), "de_acordo": n("de_acordo"), "negada": n("negada"),
                                            "sem_pt": n("sem_pt"), "apr": n("registrada", "sem_pt")}}


def documento(b, pid: int, cod: str, uids: set[int], tipo: str, chave: str, ativo: str = "") -> dict | None:
    """A linha de uma PT (pelo número) ou de uma APR (pelo código dela) que é dele; None quando é de outro ou não existe."""
    return next((x for x in seguranca(b, pid, cod, uids)["linhas"] if x["tipo"] == tipo and x["pdf"]
                 and (x["numero"] == chave and x["codigo"] == ativo if tipo == "PT" else x["codigo"] == chave)), None)


# ── os pontos ────────────────────────────────────────────────────────────────────────────────────────────────────────
def pontos(pid: int, cod: str, mes: str = "") -> dict:
    """O placar do App para esta pessoa: {"meses": [(mês, nome)], "mes", "ciclo", "eu", "regua", "total_classificados",
    "falta": (pontos, posição) | None, "tarefas", "calculado"}. O Nexus não recalcula nada e não mostra o nome nem os
    pontos de mais ninguém: só quanto falta para a posição de cima."""
    from ..campo import _ciclo_corrente, _hoje_brt, _hora_brt, _hora_do_app, _rotulo_do_ciclo
    d = _dados(visao.ranking_pontos())
    meses = d.get("meses") or []
    atual = next((m for m in meses if m["mes"] == mes), None) or _ciclo_corrente(meses, _hoje_brt())
    if not atual:
        return {"meses": [], "mes": "", "ciclo": None, "eu": None, "regua": {}, "falta": None, "tarefas": [], "calculado": ""}
    eu = next((p for p in atual["classificacao"] + atual["fora"] if cod and p["hmac"].lower() == cod.lower()), None)
    falta = None
    if eu and eu.get("posicao") and eu["posicao"] > 1:
        acima = max((p for p in atual["classificacao"] if (p["posicao"] or 0) and p["posicao"] < eu["posicao"]),
                    key=lambda p: p["posicao"], default=None)
        if acima:
            falta = (max(acima["total"] - eu["total"], 0), acima["posicao"])
    tarefas = ((visao.ranking_tarefas().dados or {}).get("por") or {}).get((atual["mes"], cod), []) if cod else []
    return {"meses": [(m["mes"], _rotulo_do_ciclo(m)["nome"]) for m in meses[:2]], "mes": atual["mes"],
            "ciclo": _rotulo_do_ciclo(atual), "eu": eu, "regua": atual["regua"], "falta": falta,
            "tarefas": [{**t, "quando": _hora_do_app(t["registrado_em"])} for t in tarefas],
            "calculado": _hora_brt(atual["calculado_em"]) if atual["calculado_em"] else ""}


def devolvidas(cod: str) -> dict[str, str]:
    """{nº da OS: motivo} das tarefas dele que o App lista como devolvidas no ciclo de agora e no anterior."""
    por = (visao.ranking_tarefas().dados or {}).get("por") or {}
    return {t["os"]: t["motivo"] for (_mes, h), l in por.items() if cod and h == cod for t in l if t["situacao"] == "devolvida"}
