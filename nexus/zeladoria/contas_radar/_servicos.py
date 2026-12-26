"""Contas do Radar sobre os serviços: cotações, andamento por etapa, rota da Equipe, planejados e o cronograma.

Um serviço nasce de quatro lugares (a cotação que o Head escolheu, a OS de um contrato anual, a parada da rota da
Equipe e o planejado lançado no Planejamento) mais o serviço do App (o terceiro faz pelo link). O clone dá a todos a
mesma forma (`andamento*`) para a lista de Serviços › Em andamento e a mesma barra (`itensLinhaDoTempo`) para o
cronograma. Cada método tem o NOME e a regra da função irmã do clone (ver `__init__.py`).
"""
from __future__ import annotations

import copy
import json

from .js import analiseDiasEntre, fmtDate, ordem_pt, somarDias
from ._usinas import rotuloUsina

ETAPAS_ANDAMENTO = (
    ("documentosSeguranca", "Documentos de segurança"), ("contratoJuridico", "Contrato com o jurídico"),
    ("osVistoriaInterna", "OS de vistoria interna (PCM)"), ("agendamento", "Agendamento com o fornecedor"),
    ("vistoriaExternaPre", "Vistoria externa (pré-serviço)"), ("execucaoInicio", "Início do serviço"),
    ("execucaoFim", "Fim do serviço"), ("vistoriaFinalInterna", "Vistoria final interna (OS)"),
    ("vistoriaFinalExterna", "Vistoria final externa"))
FASES_ANDAMENTO = (
    {"label": "Preparação (documentos, contrato e agendamentos)", "paralelo": True,
     "chaves": ("documentosSeguranca", "contratoJuridico", "osVistoriaInterna", "agendamento")},
    {"label": "Vistoria externa (pré-serviço)", "paralelo": False, "chaves": ("vistoriaExternaPre",)},
    {"label": "Execução do serviço", "paralelo": False, "chaves": ("execucaoInicio", "execucaoFim")},
    {"label": "Vistoria final", "paralelo": True, "chaves": ("vistoriaFinalInterna", "vistoriaFinalExterna")})
# a equipe própria, a OS de contrato e o planejado não têm "Contrato com o jurídico"
FASES_OS_CONTRATO = tuple(
    {"label": "Preparação (documentos e agendamentos)" if "contratoJuridico" in f["chaves"] else f["label"],
     "paralelo": f["paralelo"], "chaves": tuple(k for k in f["chaves"] if k != "contratoJuridico")}
    for f in FASES_ANDAMENTO)
ORIGEM_AUTO = {"apr": "pela APR do link", "apr_site": "pela APR do site antigo", "prazo": "pelo prazo do link",
               "os": "pela OS", "rdo": "pelo RDO do link"}
PLANEJADO_CHAVE = "cronograma_planejado"


def _obj(v) -> dict:
    """O objeto, ou vazio: no clone, ler um campo do que não é objeto (`etapas.standby` é `true`) dá `undefined`."""
    return v if isinstance(v, dict) else {}


def ticket(c):
    area = c.get("area")
    return ((c.get("valor") or 0) / area) if (area and area > 0) else None


def groupKeyOf(c) -> str:
    return ("per:" + str(c["periodoId"])) if c.get("periodoId") else f"av:{c.get('usina')}||{c.get('servico')}"


def etapaFeita(c, chave) -> bool:
    if chave == "execucaoInicio":
        return bool(c.get("dataExecucaoInicio"))
    if chave == "execucaoFim":
        return bool(c.get("dataExecucaoFim"))
    return bool(_obj(_obj(c.get("etapas")).get(chave)).get("feito"))


def etapaPrevisto(c, chave):
    return _obj(_obj(c.get("etapas")).get(chave)).get("previsto") or None


def etapaOrigem(c, chave) -> str:
    e = _obj(_obj(c.get("etapas")).get(chave))
    return (" · " + (ORIGEM_AUTO.get(e["auto"]) or "pelo Nexus")) if (e.get("auto") and not e.get("manual")) else ""


def etapaDataLabel(c, chave):
    if chave == "execucaoInicio" and c.get("dataExecucaoInicio"):
        return fmtDate(c["dataExecucaoInicio"]) + etapaOrigem(c, chave)
    if chave == "execucaoFim" and c.get("dataExecucaoFim"):
        return fmtDate(c["dataExecucaoFim"]) + etapaOrigem(c, chave)
    e = _obj(_obj(c.get("etapas")).get(chave))
    if chave not in ("execucaoInicio", "execucaoFim") and e.get("feito"):
        if chave == "agendamento":
            return ((fmtDate(e["dataInicio"]) if e.get("dataInicio") else "?") + " a "
                    + (fmtDate(e["dataFim"]) if e.get("dataFim") else "?") + etapaOrigem(c, chave))
        if e.get("data"):
            return fmtDate(e["data"]) + etapaOrigem(c, chave)
    prev = etapaPrevisto(c, chave)
    if prev:
        return "Previsto p/ " + fmtDate(prev)
    if chave == "execucaoFim" and e.get("ultimoRdo"):
        return "último RDO " + fmtDate(e["ultimoRdo"])
    return None


def _fases(o, fases_modelo, sem_juridico: bool) -> tuple:
    """(etapas, fases, índice da 1ª fase incompleta ou -1): o miolo comum de `andamentoDoGrupo`, `andamentoDaOS`,
    `andamentoDaRotaServico` e `andamentoDoPlanejado`."""
    etapas = [{"key": k, "label": rot, "feito": etapaFeita(o, k), "data": etapaDataLabel(o, k)}
              for k, rot in ETAPAS_ANDAMENTO if not (sem_juridico and k == "contratoJuridico")]
    porChave = {e["key"]: e for e in etapas}
    fases = []
    for f in fases_modelo:
        itens = [porChave[k] for k in f["chaves"]]
        feitas = sum(1 for e in itens if e["feito"])
        fases.append({"label": f["label"], "paralelo": f["paralelo"], "itens": itens, "concluidas": feitas,
                      "total": len(itens), "completa": feitas == len(itens)})
    idx = next((i for i, f in enumerate(fases) if not f["completa"]), -1)
    return etapas, fases, idx


def andamentoStepGlobal(a) -> int:
    return (2 + a["faseAtualIdx"]) if a.get("cotacao") else (1 if a.get("estagioPre") == "aprovacao" else 0)


def andamentoPrevisto(a, key):
    o = a["cotacao"]
    p = etapaPrevisto(o, key)
    if p:
        return p
    ag = _obj(_obj(o.get("etapas")).get("agendamento"))
    rota, plan, app = _obj(a.get("rota")), _obj(a.get("planejado")), _obj(a.get("servicoApp"))
    if key == "execucaoInicio":
        return ((ag.get("feito") and ag.get("dataInicio")) or rota.get("dataInicio") or plan.get("inicio")
                or o.get("dataPrevista") or None)
    if key == "execucaoFim":
        return ((ag.get("feito") and ag.get("dataFim")) or rota.get("dataFim") or plan.get("fim")
                or plan.get("inicio") or app.get("fim") or None)
    return None


def faseCurta(f) -> str:
    return (f.get("label") or "").split(" (")[0].replace("Execução do serviço", "Execução", 1)


def andamentoSituacao(a) -> str:
    o = a.get("cotacao") or {}
    return "fechar" if o.get("dataExecucaoFim") else ("execucao" if o.get("dataExecucaoInicio") else "comecar")


def andamentoChave(a) -> str:
    if a.get("servicoApp"):
        return "app:" + str(a["servicoApp"].get("codigo"))
    if a.get("planejado"):
        return "plan:" + str(a["planejado"].get("id"))
    if a.get("rota"):
        return "rota:" + str(a["rota"].get("id"))
    if a.get("os"):
        return "os:" + str(a["os"].get("id"))
    return "cot:" + str(a["cotacao"].get("id"))


def distanciaGastoParada(data, r):
    ini, fim = r.get("dataInicio") or r.get("dataFim"), r.get("dataFim") or r.get("dataInicio")
    if not ini or not data:
        return 1e9
    if data < ini:
        return analiseDiasEntre(data, ini)
    if data > fim:
        return analiseDiasEntre(fim, data)
    return 0


def servicosDaRota(r) -> list:
    return r["servicos"] if r.get("servicos") else ["ROÇAGEM"]


def segmentosPlanoReal(PI, PF, RI, RF, T) -> list:
    """Os trechos da barra do cronograma: planejado, em andamento, feito e ATRASO (o que passou do plano)."""
    segs = []

    def add(de, ate, tipo):
        if de and ate and de <= ate:
            segs.append({"de": de, "ate": ate, "tipo": tipo})

    if not PI:
        return segs
    if RF:
        if RI > PI:
            add(PI, somarDias(RI, -1), "atraso")
        if RI <= PF:
            add(RI, min(RF, PF), "feito")
        if RF > PF:
            add(max(somarDias(PF, 1), RI), RF, "atraso")
    elif RI:
        lim = RI if T < RI else T
        if RI > PI:
            add(PI, somarDias(RI, -1), "atraso")
        if RI <= PF:
            add(RI, min(lim, PF), "andamento")
        if lim > PF:
            add(max(somarDias(PF, 1), RI), lim, "atraso")
        if lim < PF:
            add(somarDias(lim, 1), PF, "plan")
    elif T > PI:
        add(PI, somarDias(T, -1), "atraso")
        if T <= PF:
            add(T, PF, "plan")
    else:
        add(PI, PF, "plan")
    return segs


def montarPlanoReal(i: dict, pi, pf, ri, rf, concluido, hoje: str) -> dict:
    """Preenche plano, real, trechos, período total e a situação de um item do cronograma."""
    pi = pi or ri or rf or None
    pf = pf or pi
    if pi and pf and pf < pi:
        pf = pi
    if concluido and not rf:
        ri = ri or pi
        rf = pf or ri
    if rf and not ri:
        ri = pi if (pi and pi <= rf) else rf
    i["planIni"], i["planFim"], i["realIni"], i["realFim"] = pi, pf, ri or None, rf or None
    i["status"] = "feito" if rf else ("execucao" if ri else ("confirmado" if i.get("confirmado") else "proposto"))
    i["segmentos"] = segmentosPlanoReal(pi, pf, ri or None, rf or None, hoje)
    i["atrasado"] = any(s["tipo"] == "atraso" for s in i["segmentos"])
    if not pi:
        i["inicio"] = i["fim"] = None
        return i
    a = b = None
    for s in i["segmentos"]:
        if not a or s["de"] < a:
            a = s["de"]
        if not b or s["ate"] > b:
            b = s["ate"]
    if not a:
        a, b = pi, pf
    i["inicio"], i["fim"] = a, b
    return i


def planoDoObjetoServico(o, fallback=None) -> dict:
    ag = _obj(_obj(o.get("etapas")).get("agendamento"))
    if ag.get("feito"):
        return {"ini": ag.get("dataInicio") or ag.get("dataFim"), "fim": ag.get("dataFim") or ag.get("dataInicio"),
                "conf": True}
    pi = etapaPrevisto(o, "execucaoInicio") or fallback or None
    pf = etapaPrevisto(o, "execucaoFim") or fallback or None
    return {"ini": pi or pf, "fim": pf or pi, "conf": False}


class Servicos:
    state: dict
    _memo: dict

    # ── cotações ──
    def cotacoesComRank(self) -> list:
        lista = [{**c, "ticket": ticket(c)} for c in self.state["cotacoes"] if not c.get("excluido")]
        for c in lista:
            if c["ticket"] is None:
                c["rank"] = None
                continue
            k = groupKeyOf(c)
            c["rank"] = 1 + sum(1 for o in lista if o["ticket"] is not None and o["ticket"] < c["ticket"]
                                and groupKeyOf(o) == k)
        return lista

    def grupos(self, listaBase=None) -> list:
        mapa = {}
        for c in (listaBase if listaBase is not None else self.cotacoesComRank()):
            g = mapa.setdefault(groupKeyOf(c), {"usina": c.get("usina"), "servico": c.get("servico"),
                                                "periodoId": c.get("periodoId") or None, "itens": []})
            g["itens"].append(c)
        out = []
        for g in mapa.values():
            g["itens"].sort(key=lambda c: c["ticket"] or 1e18)
            g["maisBarato"] = g["itens"][0]
            g["periodo"] = self.periodoById(g["periodoId"]) if g["periodoId"] else None
            out.append(g)
        out.sort(key=lambda g: (ordem_pt(g["usina"]), ordem_pt(g["servico"] or "")))
        return out

    def andamentoDoGrupo(self, g) -> dict:
        escolhida = next((c for c in g["itens"] if c.get("statusHead") == "Fornecedor Escolhido"), None)
        if not escolhida:
            algumEnviado = any(c.get("statusAnalista") == "Aprovado p/ Head Zeladoria" for c in g["itens"])
            return {"grupo": g, "cotacao": None, "estagioPre": "aprovacao" if algumEnviado else "cotacao",
                    "etapas": [], "fases": [], "faseAtualIdx": -1, "concluido": False}
        etapas, fases, idx = _fases(escolhida, FASES_ANDAMENTO, False)
        return {"grupo": g, "cotacao": escolhida, "estagioPre": None, "etapas": etapas, "fases": fases,
                "faseAtualIdx": idx, "concluido": idx == -1}

    def andamentosAtivos(self) -> list:
        lista = [a for a in ([self.andamentoDoGrupo(g) for g in self.grupos()]
                             + [self.andamentoDaOS(o) for o in self.contratoOSAtivas()]) if not a["concluido"]]
        lista.sort(key=lambda a: (-andamentoStepGlobal(a), ordem_pt(a["grupo"]["usina"])))
        return lista

    def andamentoFaltas(self, a) -> list:
        hj, ultimaFeita = self.hoje(), -1
        for i, e in enumerate(a["etapas"]):
            if e["feito"]:
                ultimaFeita = i
        out = []
        for i, e in enumerate(a["etapas"]):
            if e["feito"]:
                continue
            prev = andamentoPrevisto(a, e["key"])
            pulada, atrasada = i < ultimaFeita, bool(prev and prev < hj)
            out.append({"key": e["key"], "label": e["label"], "previsto": prev, "pulada": pulada,
                        "atrasada": atrasada, "vermelho": pulada or atrasada})
        return out

    def andamentoEstado(self, a, faltas) -> dict:
        o, n, hj = a["cotacao"], len(faltas), self.hoje()

        def dm(d):
            return fmtDate(d)[:5]

        resto = f" · faltam {n}" if n else ""
        if o.get("dataExecucaoFim"):
            return {"texto": "Executado em " + dm(o["dataExecucaoFim"]) + resto}
        if o.get("dataExecucaoInicio"):
            fim = andamentoPrevisto(a, "execucaoFim")
            return {"texto": "Em execução desde " + dm(o["dataExecucaoInicio"])
                    + (((" · devia terminar em " if fim < hj else " · termina em ") + dm(fim)) if fim else "") + resto,
                    "atraso": bool(fim and fim < hj)}
        ini = andamentoPrevisto(a, "execucaoInicio")
        if ini:
            return {"texto": ("Devia ter começado em " if ini < hj else "Começa em ") + dm(ini) + resto,
                    "atraso": ini < hj}
        f = a["fases"][a["faseAtualIdx"]] if 0 <= a["faseAtualIdx"] < len(a["fases"]) else None
        return {"texto": (f"{faseCurta(f)} · {f['concluidas']} de {f['total']}" if f else "Concluído") + resto}

    # ── a rota da Equipe (primarizados): a parada é o serviço, sem cotação ──
    def gastosEquipeAtivos(self) -> list:
        return [g for g in (self.state.get("gastosEquipe") or []) if not g.get("excluido")]

    def gastosEquipePorEquipe(self, lista=None) -> list:
        mapa = {}
        # a lista VAZIA vale como lista (no JavaScript ela é verdadeira): a parada sem gasto não herda os da frota
        for g in (lista if lista is not None else self.gastosEquipeAtivos()):
            k = self.nomeFornecedor(g["fornecedorId"]) if g.get("fornecedorId") else "(sem equipe)"
            m = mapa.setdefault(k, {"nome": k, "total": 0, "n": 0})
            m["total"] += g.get("valor") or 0
            m["n"] += 1
        return sorted(mapa.values(), key=lambda m: -m["total"])

    def lerListaJsonConfig(self, chave):
        raw = _obj(self.state.get("config")).get(chave)
        if not raw:
            return None
        if not isinstance(raw, str):
            return None
        try:
            arr = json.loads(raw)
        except ValueError:
            return None
        return arr if isinstance(arr, list) else None

    def rotaEquipeAtiva(self) -> list:
        return sorted((x for x in (self.state.get("rotaEquipe") or []) if not x.get("excluido")),
                      key=lambda x: x.get("ordem") or 0)

    def custosRotaEquipe(self) -> dict:
        if "custosRotaEquipe" in self._memo:
            return self._memo["custosRotaEquipe"]
        porUsina, out = {}, {"porParada": {}, "semParada": []}
        for r in self.rotaEquipeAtiva():
            out["porParada"][r["id"]] = {"total": 0, "gastos": []}
            if r.get("usinaId"):
                porUsina.setdefault(r["usinaId"], []).append(r)
        for g in self.gastosEquipeAtivos():
            u = self.usinaPorNome(g["usina"]) if g.get("usina") else None
            cands = porUsina.get(u["id"], []) if u else []
            if not cands:
                out["semParada"].append(g)
                continue
            melhor, dist = cands[0], float("inf")
            for r in cands:
                d = distanciaGastoParada(g.get("data"), r)
                if d < dist:
                    dist, melhor = d, r
            c = out["porParada"][melhor["id"]]
            c["total"] += g.get("valor") or 0
            c["gastos"].append(g)
        self._memo["custosRotaEquipe"] = out
        return out

    def custoDaParada(self, r) -> dict:
        return self.custosRotaEquipe()["porParada"].get(r["id"]) or {"total": 0, "gastos": []}

    def equipeDaParada(self, r):
        if r.get("equipeId"):
            f = self.fornecedorById(r["equipeId"])
            return {"id": r["equipeId"], "nome": f["empresa"] if f else "(equipe removida)", "inferida": False}
        top = next((e for e in self.gastosEquipePorEquipe(self.custoDaParada(r)["gastos"])
                    if e["nome"] != "(sem equipe)"), None)
        if not top:
            return None
        fe = next((f for f in self.fornecedoresAtivos() if f.get("empresa") == top["nome"]), None)
        return {"id": fe["id"] if fe else None, "nome": top["nome"], "inferida": True}

    def paradaQueDuplicaCotacao(self, cot, usinaId, servico):
        if not cot or not usinaId:
            return None
        if self.tipoFornecedor(self.fornecedorById(cot.get("fornecedorId"))) != "Primarizado":
            return None
        d = self.datasDoObjetoServico(cot)
        ref = d["inicio"] or d["fim"] or cot.get("dataPrevista") or None
        for r in self.rotaEquipeAtiva():
            if r.get("usinaId") != usinaId:
                continue
            if r.get("servicos") and servico not in r["servicos"]:
                continue
            if not ref or distanciaGastoParada(ref, r) <= 15:
                return r
        return None

    def objetoEtapaRota(self, r, sv) -> dict:
        if not isinstance(r.get("etapas"), dict):
            r["etapas"] = {}
        o = r["etapas"].get(sv)
        if not o:
            o = r["etapas"][sv] = {"etapas": {}, "dataExecucaoInicio": None, "dataExecucaoFim": None, "numeroOs": None}
        if not o.get("etapas"):
            o["etapas"] = {}
        u, eq = self.usinaById(r.get("usinaId")), self.equipeDaParada(r)
        o.update(id=f"{r['id']}~{sv}", rotaId=r["id"], servico=sv,
                 usina=rotuloUsina(u) if u else "(usina removida)", fornecedorId=eq["id"] if eq else None)
        return o

    def andamentoDaRotaServico(self, r, sv) -> dict:
        o = self.objetoEtapaRota(r, sv)
        etapas, fases, idx = _fases(o, FASES_OS_CONTRATO, True)
        return {"grupo": {"usina": o["usina"], "servico": sv, "itens": []}, "cotacao": o, "rota": r,
                "estagioPre": None, "etapas": etapas, "fases": fases, "faseAtualIdx": idx, "concluido": idx == -1}

    def rotaFinalizada(self, r) -> bool:
        if r.get("concluida"):
            return True
        return all(self.andamentoDaRotaServico(r, sv)["concluido"] for sv in servicosDaRota(r))

    # ── contratos anuais e as OS deles ──
    def contratosAtivos(self) -> list:
        return sorted((c for c in (self.state.get("contratos") or []) if not c.get("excluido")),
                      key=lambda c: ordem_pt(c.get("nome") or ""))

    def contratoById(self, id):
        return next((c for c in (self.state.get("contratos") or []) if c["id"] == id), None)

    def contratoOSAtivas(self) -> list:
        return [o for o in (self.state.get("contratoOS") or []) if not o.get("excluido")]

    def contratoDaOS(self, o):
        return self.contratoById(o.get("contratoId"))

    def contratoFornecedorNome(self, c) -> str:
        f = self.fornecedorById(c["fornecedorId"]) if c.get("fornecedorId") else None
        return f["empresa"] if f else (c.get("fornecedorNome") or "—")

    def fornecedorDaOS(self, o) -> str:
        c = self.contratoDaOS(o)
        return self.contratoFornecedorNome(c) if c else "—"

    def usinaNomeDaOS(self, o) -> str:
        u = self.usinaById(o["usinaId"]) if o.get("usinaId") else None
        return u["usina"] if u else (o.get("usinaNome") or "—")

    def andamentoDoServicoApp(self, s) -> dict:
        """O serviço do App (o terceiro faz pelo link): a 1ª APR é o início e o último RDO, o fim; sem etapas."""
        u = self.usinaById(s["usina_id"]) if s.get("usina_id") else None
        return {"servicoApp": s, "grupo": {"usina": u["usina"] if u else (s.get("usina") or "—"),
                                           "servico": s.get("servico")},
                "cotacao": {"id": "app:" + str(s.get("codigo")), "dataPrevista": s.get("inicio"),
                            "dataExecucaoInicio": s.get("primeira_apr") or None,
                            "dataExecucaoFim": (s.get("ultimo_rdo") or s.get("fim"))
                            if s.get("status") == "finalizado" else None, "etapas": {}},
                "etapas": [], "fases": [], "faseAtualIdx": -1, "concluido": False}

    def andamentoDaOS(self, o) -> dict:
        etapas, fases, idx = _fases(o, FASES_OS_CONTRATO, True)
        return {"grupo": {"usina": self.usinaNomeDaOS(o), "servico": o.get("servico"), "itens": []}, "cotacao": o,
                "os": o, "contrato": self.contratoDaOS(o), "estagioPre": None, "etapas": etapas, "fases": fases,
                "faseAtualIdx": idx, "concluido": idx == -1}

    def datasDoObjetoServico(self, o) -> dict:
        ag = _obj(_obj(o.get("etapas")).get("agendamento"))
        ag = ag if ag.get("feito") else {}
        pi, pf = etapaPrevisto(o, "execucaoInicio"), etapaPrevisto(o, "execucaoFim")
        ini = o.get("dataExecucaoInicio") or ag.get("dataInicio") or pi or ag.get("dataFim") or pf or None
        fim = (o.get("dataExecucaoFim") or ag.get("dataFim") or pf
               or (self.hoje() if o.get("dataExecucaoInicio") else None) or ini)
        status = "feito" if o.get("dataExecucaoFim") else ("execucao" if o.get("dataExecucaoInicio")
                                                           else ("confirmado" if ag else "proposto"))
        if ini and fim and fim < ini:
            fim = ini
        return {"inicio": ini, "fim": fim, "status": status}

    # ── os planejados (diarista, técnico, fornecedor local): moram na configuração, em JSON ──
    def planejadosTodos(self) -> list:
        return self.lerListaJsonConfig(PLANEJADO_CHAVE) or []

    def planejadosAtivos(self) -> list:
        return [p for p in self.planejadosTodos() if isinstance(p, dict) and not p.get("excluido")]

    def objetoEtapaPlanejado(self, p) -> dict:
        u = self.usinaById(p["usinaId"]) if p.get("usinaId") else (self.usinaPorNome(p["usinaNome"])
                                                                   if p.get("usinaNome") else None)
        return {"id": "plan~" + str(p.get("id")), "planId": p.get("id"), "etapas": copy.deepcopy(p.get("etapas") or {}),
                "dataExecucaoInicio": p.get("inicioReal") or None, "dataExecucaoFim": p.get("fimReal") or None,
                "numeroOs": p.get("numeroOs") or None, "usina": rotuloUsina(u) if u else (p.get("usinaNome") or "—"),
                "servico": p.get("servico"), "fornecedorId": None}

    def andamentoDoPlanejado(self, p) -> dict:
        o = self.objetoEtapaPlanejado(p)
        etapas, fases, idx = _fases(o, FASES_OS_CONTRATO, True)
        return {"grupo": {"usina": o["usina"], "servico": p.get("servico"), "itens": []}, "cotacao": o,
                "planejado": p, "estagioPre": None, "etapas": etapas, "fases": fases, "faseAtualIdx": idx,
                "concluido": idx == -1}

    def planejadosEmAndamento(self) -> list:
        out = []
        for p in self.planejadosAtivos():
            a = self.andamentoDoPlanejado(p)
            if a["concluido"] or (p.get("status") == "feito" and not _obj(p.get("etapas"))):
                continue
            out.append(a)
        return out

    # ── o cronograma (Planejamento): uma barra por serviço, com o plano, o real e o atraso ──
    def itensLinhaDoTempo(self) -> list:
        hj, out = self.hoje(), []
        for o in self.contratoOSAtivas():
            c, pl = self.contratoDaOS(o), planoDoObjetoServico(o)
            item = montarPlanoReal({"chave": "os:" + str(o["id"]), "fonte": "contrato",
                                    "fonteChave": "ctr:" + str(o.get("contratoId")),
                                    "fonteLabel": self.contratoFornecedorNome(c) if c else "Contrato",
                                    "usinaId": o.get("usinaId"), "usinaNome": self.usinaNomeDaOS(o),
                                    "servico": o.get("servico"), "osId": o["id"], "origem": o.get("origem"),
                                    "obs": o.get("observacao"), "confirmado": pl["conf"]},
                                   pl["ini"], pl["fim"], o.get("dataExecucaoInicio"), o.get("dataExecucaoFim"), False,
                                   hj)
            # parado não se calcula por data: fica guardado em `etapas` e vale por cima
            if _obj(o.get("etapas")).get("standby"):
                item["status"] = "standby"
            out.append(item)
        for g in self.grupos():
            a = self.andamentoDoGrupo(g)
            cot = a["cotacao"]
            if not cot:
                continue
            u = self.usinaPorNome(g["usina"])
            if self.paradaQueDuplicaCotacao(cot, u["id"] if u else None, g["servico"]):
                continue
            pl = planoDoObjetoServico(cot, cot.get("dataPrevista"))
            out.append(montarPlanoReal({"chave": "cot:" + str(cot["id"]), "fonte": "cotacao", "fonteChave": "cotacao",
                                        "fonteLabel": self.nomeFornecedor(cot.get("fornecedorId")),
                                        "usinaId": u["id"] if u else None, "usinaNome": g["usina"],
                                        "servico": g["servico"], "cotacaoId": cot["id"], "confirmado": pl["conf"]},
                                       pl["ini"], pl["fim"], cot.get("dataExecucaoInicio"),
                                       cot.get("dataExecucaoFim"), a["concluido"], hj))
        for r in self.rotaEquipeAtiva():
            u = self.usinaById(r["usinaId"]) if r.get("usinaId") else None
            for sv in servicosDaRota(r):
                ex = _obj(_obj(r.get("etapas")).get(sv))
                out.append(montarPlanoReal(
                    {"chave": f"rota:{r['id']}:{sv}", "fonte": "rota", "fonteChave": "rota",
                     "fonteLabel": "Rota da Equipe", "usinaId": r.get("usinaId"), "usinaNome": u["usina"] if u else "—",
                     "servico": sv, "rotaId": r["id"], "ordem": r.get("ordem") or 0,
                     "problema": (r.get("problemaObs") or "problema") if r.get("problema") else None,
                     "confirmado": bool(r.get("dataInicio"))},
                    r.get("dataInicio") or None, r.get("dataFim") or r.get("dataInicio") or None,
                    ex.get("dataExecucaoInicio"), ex.get("dataExecucaoFim"),
                    bool(r.get("concluida")) or self.andamentoDaRotaServico(r, sv)["concluido"], hj))
        out.extend(self.itensPlanejadosLinhaDoTempo())
        self.marcarConflitosCronograma(out)
        return out

    def marcarConflitosCronograma(self, itens) -> None:
        porUsina = {}
        for i in itens:
            if i["fonte"] == "rota":   # a mesma equipe faz roçagem e lavagem na mesma visita
                continue
            porUsina.setdefault(i.get("usinaId") or i.get("usinaNome"), []).append(i)
        for lista in porUsina.values():
            for lav in lista:
                if not (lav.get("servico") == "LIMPEZA DE MÓDULOS" and lav.get("inicio") and lav["status"] != "feito"):
                    continue
                r = next((x for x in lista if x.get("servico") == "ROÇAGEM" and x["status"] != "feito"
                          and x.get("inicio") and x.get("fim") and x["fim"] > lav["inicio"]
                          and abs(analiseDiasEntre(x["inicio"], lav["inicio"])) <= 60), None)
                if r:
                    lav["conflito"] = (f"Lavagem começa ({fmtDate(lav['inicio'])}) antes de terminar a roçagem "
                                       f"({fmtDate(r['fim'])})")
                    r["conflito"] = r.get("conflito") or ("Roçagem termina depois do início da lavagem ("
                                                          + fmtDate(lav["inicio"]) + ")")

    def itensPlanejadosLinhaDoTempo(self) -> list:
        hj, out = self.hoje(), []
        for p in self.planejadosAtivos():
            partes = p["partes"] if isinstance(p.get("partes"), list) and p["partes"] else None
            ini = partes[0][0] if partes else p.get("inicio")
            fim = partes[-1][1] if partes else (p.get("fim") or p.get("inicio"))
            item = montarPlanoReal(
                {"chave": "plan:" + str(p.get("id")), "fonte": "planejado", "fonteChave": "planejado",
                 "fonteLabel": p.get("executor") or "A definir", "usinaId": p.get("usinaId") or None,
                 "usinaNome": p.get("usinaNome") or "—", "servico": p.get("servico"), "partes": partes,
                 "emergencial": bool(p.get("emergencial")), "planId": p.get("id"), "obs": p.get("obs") or None,
                 "confirmado": p.get("status") in ("confirmado", "feito")},
                ini or None, fim or None, p.get("inicioReal") or None, p.get("fimReal") or None,
                p.get("status") == "feito", hj)
            if p.get("status") == "standby":
                item["status"] = "standby"
            out.append(item)
        return out
