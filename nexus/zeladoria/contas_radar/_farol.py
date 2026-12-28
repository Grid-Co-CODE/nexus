"""Contas do Radar que cruzam tudo: o Farol Contratual, os contratos anuais, as rondas atrasadas e os números da capa.

O Farol responde "o contrato pede N roçagens e N lavagens no período, a usina recebeu?": junta os serviços feitos de
todas as origens numa linha do tempo por usina e compara com a meta do cliente. Cada método tem o NOME e a regra da
função irmã do clone (ver `__init__.py`).
"""
from __future__ import annotations

import re

from .js import (analiseAddMeses, analiseDiasEntre, fmtDate, mathMax, mathMin, mathRound, semAcentoLower, somarDias)
from ._usinas import rotuloUsina
from ._servicos import _obj

TIPOS_DO_FAROL = ("ROÇAGEM", "LIMPEZA DE MÓDULOS", "PODA QUÍMICA")
CTR_TIPO = {"rocagem": "ROÇAGEM", "lavagem": "LIMPEZA DE MÓDULOS"}
PRIORIDADE = {"app": 3, "manual": 2, "planilha_historica": 1}
ZC_SUFIXOS_CLIENTE = (" energia", " energias", " energy", " group", " ltda", " s.a.", " sa")
ZC_ROMANOS = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6", "vii": "7", "viii": "8", "ix": "9",
              "x": "10"}
_SEM_UFV = re.compile(r"\A\s*[-—]?\s*\Z")
_NAO_ALFANUM = re.compile(r"[^a-z0-9]+")
_NAO_ALFANUM_1 = re.compile(r"[^a-z0-9]")
_SO_ALGARISMOS = re.compile(r"\A[0-9]+\Z")
_HIFEN_SOLTO = re.compile(r"\s+-\s*|\s*-\s+")
_UF = re.compile(r"\A[A-Za-z]{2}\Z")

_MOBILIZACAO = re.compile(r"\A(?:19|20)[0-9]{2}-[0-9]{2}-[0-9]{2}\Z")


def _completa(i) -> bool:
    return all(i[k] in ("feito_periodo", "regra_indefinida") for k in ("situacaoSv", "situacaoLm"))


# os indicadores do Farol (os dois filtros da tela, a situação e o tempo sem fazer): chave -> (rótulo, teste)
ANALISE_IND = {
    "vencida": ("Vencida, não feita", lambda i: "nao_feita_vencido" in (i["situacaoSv"], i["situacaoLm"])),
    "falta": ("Falta serviço neste ano", lambda i: bool(i["mob"]) and i["temMeta"] and not _completa(i)),
    "completa": ("Tudo feito neste ano", lambda i: bool(i["mob"]) and i["temMeta"] and _completa(i)),
    "sem_meta": ("Sem meta no contrato", lambda i: not i["temMeta"]),
    "sv_win": ("Roçagem completa neste ano", lambda i: i["situacaoSv"] == "feito_periodo"),
    "sv_pend": ("Roçagem pendente, no prazo", lambda i: i["situacaoSv"] == "pendente_prazo"),
    "sv_antes": ("Roçagem incompleta no ano anterior", lambda i: i["situacaoSv"] == "faltou_antes"),
    "sv_venc": ("Roçagem vencida, não feita", lambda i: i["situacaoSv"] == "nao_feita_vencido"),
    "lm_win": ("Lavagem completa neste ano", lambda i: i["situacaoLm"] == "feito_periodo"),
    "lm_pend": ("Lavagem pendente, no prazo", lambda i: i["situacaoLm"] == "pendente_prazo"),
    "lm_antes": ("Lavagem incompleta no ano anterior", lambda i: i["situacaoLm"] == "faltou_antes"),
    "lm_venc": ("Lavagem vencida, não feita", lambda i: i["situacaoLm"] == "nao_feita_vencido"),
    "sv_any": ("Com roçagem (qualquer data)", lambda i: i["svTotal"] > 0),
    "lm_any": ("Com lavagem (qualquer data)", lambda i: i["lmTotal"] > 0),
    "none_exp": ("Nada feito, com o 1º ano fechado", lambda i: i["nadaFeito"] and i["exp"]),
    "none_mob": ("Nada feito, já mobilizada", lambda i: i["nadaFeito"] and i["mobilizada"]),
    "na": ("Sem data de mobilização", lambda i: not i["mob"]),
    "sv_30": ("Sem roçagem há 30 dias ou mais", lambda i: i["diasSemSv"] is not None and i["diasSemSv"] >= 30),
    "sv_60": ("Sem roçagem há 60 dias ou mais", lambda i: i["diasSemSv"] is not None and i["diasSemSv"] >= 60),
    "sv_90": ("Sem roçagem há 90 dias ou mais", lambda i: i["diasSemSv"] is not None and i["diasSemSv"] >= 90),
    "lm_30": ("Sem lavagem há 30 dias ou mais", lambda i: i["diasSemLm"] is not None and i["diasSemLm"] >= 30),
    "lm_60": ("Sem lavagem há 60 dias ou mais", lambda i: i["diasSemLm"] is not None and i["diasSemLm"] >= 60),
    "lm_90": ("Sem lavagem há 90 dias ou mais", lambda i: i["diasSemLm"] is not None and i["diasSemLm"] >= 90),
    "cli": ("Responsabilidade do cliente", lambda i: i["responsabilidadeCliente"]),
}


def analiseAnoContrato(mob, ref, meses):
    """O ano de contrato que contém o dia `ref`, contado da mobilização; `prox` é o 1º dia do ano seguinte."""
    if not _MOBILIZACAO.match(str(mob or "")):
        return None
    k = 0
    while analiseAddMeses(mob, meses * (k + 1)) <= ref:
        k += 1
    return {"ano": k + 1, "ini": analiseAddMeses(mob, meses * k), "prox": analiseAddMeses(mob, meses * (k + 1))}


def zcEhUfv(r) -> bool:
    return not _SEM_UFV.match(str(r.get("ufv")))


def zcClienteBase(nome) -> str:
    s = semAcentoLower(nome)
    for suf in ZC_SUFIXOS_CLIENTE:
        if len(s) > len(suf) and s.endswith(suf):
            return s[:-len(suf)].strip()
    return s


def zcClienteCompativel(a, b) -> bool:
    if semAcentoLower(a) == semAcentoLower(b):
        return True
    ba, bb = zcClienteBase(a), zcClienteBase(b)
    return bool(ba) and bool(bb) and ba == bb


def zcNomeNorm(s) -> str:
    return " ".join(ZC_ROMANOS.get(t) or t for t in _NAO_ALFANUM.sub(" ", semAcentoLower(s)).strip().split(" ") if t)


def zcSemNumeroFinal(nomeNorm: str) -> str:
    partes = nomeNorm.split(" ")
    return " ".join(partes[:-1]) if (len(partes) > 1 and _SO_ALGARISMOS.match(partes[-1])) else nomeNorm


def chaveNomeLivre(s) -> str:
    return _NAO_ALFANUM_1.sub("", semAcentoLower(s))


def contratoFimPadrao(inicio):
    return somarDias(analiseAddMeses(inicio, 12), -1) if inicio else None


def contratoFim(c):
    return c.get("dataFim") or contratoFimPadrao(c.get("dataInicio"))


def ultimaDataLista(lista):
    d = sorted(s["data"] for s in lista if s.get("data"))
    return d[-1] if d else None


def raFaixa(d, nunca, fora) -> str:
    if fora:
        return "fora"
    if nunca or d is None:
        return "nunca"
    if d <= 15:
        return "ok"
    if d <= 30:
        return "f15"
    if d <= 60:
        return "f30"
    return "f60" if d <= 90 else "f90"


def raContagem(lista) -> dict:
    k = {"total": len(lista), "ok": 0, "f15": 0, "f30": 0, "f60": 0, "f90": 0, "nunca": 0, "fora": 0, "mais15": 0,
         "mais30": 0, "mais60": 0, "mais90": 0, "somaDias": 0, "nDias": 0}
    for x in lista:
        k[x["faixa"]] += 1
        d = x["dias"]
        if d is not None:
            k["somaDias"] += d
            k["nDias"] += 1
            for corte in (15, 30, 60, 90):
                if d > corte:
                    k[f"mais{corte}"] += 1
    k["atrasadas"] = k["mais15"] + k["nunca"] + k["fora"]
    k["media"] = mathRound(k["somaDias"] / k["nDias"]) if k["nDias"] else None
    return k


class Farol:
    state: dict
    _memo: dict

    def regraCliente(self, cliente):
        return next((r for r in (self.state.get("regrasCliente") or []) if r.get("cliente") == cliente), None)

    def zcMetaUsina(self, usina):
        """A meta de roçagem e lavagem da usina pela tabela "Zeladoria contratual por cliente": a linha da própria
        usina, ou a de portfólio do cliente quando só existe uma. Nunca escolhe entre duas."""
        doCliente = [r for r in (self.state.get("zelContratual") or [])
                     if zcClienteCompativel(r.get("cliente"), usina.get("cliente"))]
        if not doCliente:
            return None
        alvo = zcNomeNorm(usina.get("usina"))
        alvoSemNum = zcSemNumeroFinal(alvo)
        especificas = [r for r in doCliente if zcEhUfv(r)]
        cand = [x for x in especificas if zcNomeNorm(x.get("ufv")) == alvo]
        r = cand[0] if len(cand) == 1 else None
        if not r:
            cand = [x for x in especificas if zcSemNumeroFinal(zcNomeNorm(x.get("ufv"))) == alvoSemNum]
            r = cand[0] if len(cand) == 1 else None
        if not r:
            cand = [x for x in doCliente if not zcEhUfv(x)]
            r = cand[0] if len(cand) == 1 else None
        if not r:
            return None
        return {"rocagens": r.get("rocagens") if r.get("rocagensTipo") == "fixo" else None,
                "rocagensTipo": r.get("rocagensTipo"),
                "lavagens": r.get("lavagens") if r.get("lavagensTipo") == "fixo" else None,
                "lavagensTipo": r.get("lavagensTipo")}

    def analiseTimelinePorUsina(self) -> dict:
        """{id da usina: [serviço feito]}: o lançado à mão, a cotação executada, a parada da rota, o planejado com fim
        real e a OS de contrato. O mesmo serviço no mesmo dia entra uma vez (vale a origem de maior prioridade)."""
        if "analiseTimelinePorUsina" in self._memo:
            return self._memo["analiseTimelinePorUsina"]
        hj, mapa = self.hoje(), {}

        def push(usinaId, item):
            if usinaId:
                mapa.setdefault(usinaId, []).append(item)

        for s in self.state.get("servicosZeladoria") or []:
            if not s.get("excluido"):
                push(s.get("usinaId"), {"id": s.get("id"), "tipo": s.get("tipo"), "data": s.get("dataTermino"),
                                         "empresa": s.get("empresa"), "observacao": s.get("observacao"),
                                         "origem": s.get("origem")})
        for g in self.grupos():
            a = self.andamentoDoGrupo(g)
            cot = a["cotacao"]
            if not (cot and (a["concluido"] or (cot.get("dataExecucaoFim") and cot["dataExecucaoFim"] <= hj))):
                continue
            tipo = g["servico"]
            if tipo not in TIPOS_DO_FAROL:
                continue
            u = self.usinaPorNome(g["usina"])
            if u:
                push(u["id"], {"id": None, "tipo": tipo, "data": cot.get("dataExecucaoFim"),
                               "empresa": self.nomeFornecedor(cot.get("fornecedorId")), "observacao": None,
                               "origem": "app", "cotacaoId": cot["id"]})
        for r in self.rotaEquipeAtiva():
            if not r.get("usinaId"):
                continue
            eq, fin = self.equipeDaParada(r), self.rotaFinalizada(r)
            for sv in r.get("servicos") or []:
                if sv not in TIPOS_DO_FAROL:
                    continue
                ex = _obj(_obj(r.get("etapas")).get(sv))
                data = ex["dataExecucaoFim"] if (ex.get("dataExecucaoFim") and ex["dataExecucaoFim"] <= hj) \
                    else ((r.get("dataFim") or r.get("dataInicio") or None) if fin else None)
                if data:
                    push(r["usinaId"], {"id": None, "tipo": sv, "data": data,
                                        "empresa": eq["nome"] if eq else "Rota da Equipe",
                                        "observacao": "Rota da Equipe", "origem": "app", "rotaId": r["id"]})
        for p in self.planejadosAtivos():
            if not p.get("fimReal") or p["fimReal"] > hj:
                continue
            u = self.usinaById(p["usinaId"]) if p.get("usinaId") else (self.usinaPorNome(p["usinaNome"])
                                                                       if p.get("usinaNome") else None)
            if u:
                push(u["id"], {"id": None, "tipo": p.get("servico"), "data": p["fimReal"],
                               "empresa": p.get("executor") or "Planejado", "observacao": None, "origem": "app",
                               "planId": p.get("id")})
        for o in self.contratoOSAtivas():
            if o.get("dataExecucaoFim") and o.get("usinaId"):
                push(o["usinaId"], {"id": None, "tipo": o.get("servico"), "data": o["dataExecucaoFim"],
                                    "empresa": self.fornecedorDaOS(o), "observacao": None, "origem": "app",
                                    "osId": o["id"]})
        for usinaId, itens in mapa.items():
            porChave, semData = {}, []
            for item in itens:
                if not item.get("data"):
                    semData.append(item)
                    continue
                k = f"{item.get('tipo')}|{item['data']}"
                velho = porChave.get(k)
                pn, pv = PRIORIDADE.get(item.get("origem")), PRIORIDADE.get((velho or {}).get("origem"))
                if velho is None or (pn is not None and pv is not None and pn > pv):
                    porChave[k] = item
            mapa[usinaId] = sorted(list(porChave.values()) + semData, key=lambda s: s.get("data") or "9999-99-99")
        self._memo["analiseTimelinePorUsina"] = mapa
        return mapa

    def analiseUsinaInfo(self, usina, timeline, periodoMeses=None) -> dict:
        hj = self.hoje()
        regra = self.regraCliente(usina.get("cliente"))
        # sem regra do cliente, a meta por usina da tabela contratual; nunca as duas na mesma usina
        zc = None if regra else self.zcMetaUsina(usina)
        # a usina que mudou de dono segue com a meta do cliente de antes enquanto o novo não tiver a dele
        if not regra and not zc and usina.get("clienteAnterior"):
            regra = self.regraCliente(usina["clienteAnterior"])
        minRocagens = (regra.get("minRocagens") or 1) if regra else (zc["rocagens"] if zc else None)
        minLavagens = (regra.get("minLavagens") or 1) if regra else (zc["lavagens"] if zc else None)
        temRegraSv, temRegraLm = (minRocagens or 0) > 0, (minLavagens or 0) > 0
        # o ano de contrato em curso: as bolinhas recomeçam no aniversário da mobilização, com meta ou sem
        meses = periodoMeses or (regra and regra.get("periodoMeses")) or 12
        ciclo = analiseAnoContrato(usina.get("dataMobilizacao"), hj, meses)
        mob, ini, lim, iniAnt = None, None, None, None
        if ciclo:
            mob, ini, lim = usina["dataMobilizacao"], ciclo["ini"], somarDias(ciclo["prox"], -1)
            if ciclo["ano"] > 1:
                iniAnt = analiseAddMeses(mob, meses * (ciclo["ano"] - 2))
        svLista = [s for s in timeline if s.get("tipo") == "ROÇAGEM"]
        lmLista = [s for s in timeline if s.get("tipo") == "LIMPEZA DE MÓDULOS"]
        pqLista = [s for s in timeline if s.get("tipo") == "PODA QUÍMICA"]

        def noAno(lista):
            return sum(1 for s in lista if s.get("data") and ini <= s["data"] < ciclo["prox"]) if ciclo else 0

        def noAnterior(lista):
            return sum(1 for s in lista if s.get("data") and iniAnt <= s["data"] < ini) if iniAnt else None

        sv1, lm1, pq1, svAnt, lmAnt = (noAno(svLista), noAno(lmLista), noAno(pqLista), noAnterior(svLista),
                                       noAnterior(lmLista))
        left = analiseDiasEntre(hj, lim) if lim else None
        exp = bool(iniAnt) and (temRegraSv or temRegraLm)

        # feita = a QUANTIDADE do contrato no ano em curso; o ano anterior que fechou devendo decide a cor do que falta
        def statusServico(temRegraServico, minimo, neste, anterior):
            if not temRegraServico:
                return "regra_indefinida"
            if not ciclo:
                return "sem_mobilizacao"
            if neste >= minimo:
                return "feito_periodo"
            if anterior is not None and anterior < minimo:
                return "faltou_antes" if anterior + neste else "nao_feita_vencido"
            return "pendente_prazo"

        svTotal, lmTotal = len(svLista), len(lmLista)
        ultimaSv, ultimaLm = ultimaDataLista(svLista), ultimaDataLista(lmLista)
        # dias sem o serviço: desde o último FEITO de verdade; nunca feito, desde a mobilização
        diasSemSv = analiseDiasEntre(ultimaSv, hj) if svTotal > 0 else (analiseDiasEntre(mob, hj) if mob else None)
        diasSemLm = analiseDiasEntre(ultimaLm, hj) if lmTotal > 0 else (analiseDiasEntre(mob, hj) if mob else None)
        return {"usina": usina, "regra": regra, "zcMeta": zc, "minRocagens": minRocagens, "minLavagens": minLavagens,
                "temMeta": temRegraSv or temRegraLm, "mob": mob, "ini": ini, "lim": lim,
                "ano": ciclo["ano"] if ciclo else None, "meses": meses, "left": left, "exp": exp,
                "venceuHa": analiseDiasEntre(ini, hj) if iniAnt else None,
                "mobilizada": bool(mob) and mob <= hj, "sv1": sv1, "lm1": lm1, "pq1": pq1, "svAnt": svAnt,
                "lmAnt": lmAnt, "svTotal": svTotal,
                "lmTotal": lmTotal, "pqTotal": len(pqLista), "ultimaSv": ultimaSv, "ultimaLm": ultimaLm,
                "diasSemSv": diasSemSv, "diasSemLm": diasSemLm,
                "situacaoSv": statusServico(temRegraSv, minRocagens, sv1, svAnt),
                "situacaoLm": statusServico(temRegraLm, minLavagens, lm1, lmAnt),
                "nadaFeito": svTotal == 0 and lmTotal == 0,
                "responsabilidadeCliente": bool(usina.get("responsabilidadeCliente")), "timeline": timeline}

    def analiseServicosDados(self) -> list:
        tl = self.analiseTimelinePorUsina()
        return [self.analiseUsinaInfo(u, tl.get(u["id"]) or []) for u in self.usinasEmOperacao()]

    def analiseFiltrados(self) -> dict:
        """O Farol como a tela abre: todos os clientes, sem busca. `semCliente` é a lista da tela (o que é
        responsabilidade do cliente fica à parte)."""
        todas = self.analiseServicosDados()
        return {"todasInfo": todas, "semCliente": [i for i in todas if not i["responsabilidadeCliente"]],
                "comCliente": [i for i in todas if i["responsabilidadeCliente"]]}

    # ── contratos anuais ──
    def empresaEhDoContrato(self, empresa, c) -> bool:
        ke, kc = chaveNomeLivre(empresa), chaveNomeLivre(self.contratoFornecedorNome(c))
        return bool(ke and kc and (kc in ke or ke in kc))

    def extrasDoContrato(self, c) -> list:
        return [x for x in (self.state.get("cotacoes") or []) if not x.get("excluido")
                and x.get("extraContratoId") == c["id"]]

    def situacaoExtra(self, x) -> dict:
        if x.get("statusAnalista") == "Reprovado" or x.get("statusHead") == "Não Escolhido":
            return {"key": "reprovada", "label": "Reprovada", "pill": "pill-critical"}
        if x.get("statusHead") == "Fornecedor Escolhido":
            if x.get("dataExecucaoFim"):
                return {"key": "feita", "label": "Feita " + fmtDate(x["dataExecucaoFim"]), "pill": "pill-good"}
            return {"key": "aprovada", "label": "Aprovada", "pill": "pill-good"}
        if x.get("statusAnalista") == "Aprovado p/ Head Zeladoria":
            return {"key": "head", "label": "Aguardando Head", "pill": "pill-warn"}
        return {"key": "analista", "label": "Aguardando Analista", "pill": "pill-warn"}

    def cotacaoEhExtra(self, id) -> bool:
        x = next((k for k in (self.state.get("cotacoes") or []) if k["id"] == id), None)
        return bool(x and x.get("extraContratoId"))

    def servicosDoContrato(self, c, item, timeline) -> list:
        """Os serviços que ESTE contrato fez na usina: do fornecedor dele, dentro da vigência, fora as lavagens extras."""
        ini, fim = c.get("dataInicio"), contratoFim(c)
        return [s for s in (item.get("usinaId") and timeline.get(item["usinaId"])) or []
                if s.get("data") and (not ini or s["data"] >= ini) and (not fim or s["data"] <= fim)
                and self.empresaEhDoContrato(s.get("empresa"), c)
                and not (s.get("cotacaoId") and self.cotacaoEhExtra(s["cotacaoId"]))]

    def situacaoEscopo(self, c, item, timeline, critPorUsina) -> dict:
        """A situação de UM item do escopo do contrato: o feito no período, a última vez na usina (qualquer empresa),
        os dias sem, a nota da ronda e os alertas."""
        hj = self.hoje()
        tl = (item.get("usinaId") and timeline.get(item["usinaId"])) or []
        feitos = self.servicosDoContrato(c, item, timeline)

        def doContrato(tipo):
            return [s for s in feitos if s.get("tipo") == tipo]

        def naUsina(tipo):
            return [s for s in tl if s.get("tipo") == tipo and s.get("data")]

        extras = 0
        if item.get("usinaId"):
            for x in self.extrasDoContrato(c):
                ux = self.usinaPorNome(x.get("usina"))
                if ux and ux["id"] == item["usinaId"] and self.situacaoExtra(x)["key"] != "reprovada":
                    extras += 1
        rc, lc = doContrato(CTR_TIPO["rocagem"]), doContrato(CTR_TIPO["lavagem"])
        ultR, ultL = ultimaDataLista(naUsina(CTR_TIPO["rocagem"])), ultimaDataLista(naUsina(CTR_TIPO["lavagem"]))
        diasR = analiseDiasEntre(ultR, hj) if ultR else None
        diasL = analiseDiasEntre(ultL, hj) if ultL else None
        crit = critPorUsina.get(item["usinaId"]) if item.get("usinaId") else None
        veg, suj = (crit.get("vegetacao") if crit else None), (crit.get("sujidade") if crit else None)
        lavPrev = item.get("lavagens") or 0
        alertaR = bool(item.get("rocagem")) and (diasR is None or diasR >= 90)
        avisoR = bool(item.get("rocagem")) and not alertaR and diasR is not None and diasR >= 60
        critAlerta = (bool(item.get("rocagem")) and veg is not None and veg >= 4) \
            or (lavPrev > 0 and suj is not None and suj >= 4)
        return {"rocagensFeitas": len(rc), "lavagensFeitas": len(lc), "lavagensPrevistas": lavPrev,
                "ultRocagem": ultR, "ultLavagem": ultL, "diasSemRocagem": diasR, "diasSemLavagem": diasL,
                "veg": veg, "suj": suj, "alertaRocagem": alertaR, "avisoRocagem": avisoR, "critAlerta": critAlerta,
                "lavagensEsgotadas": lavPrev > 0 and len(lc) >= lavPrev,
                "lavagensAMais": max(0, len(lc) - lavPrev), "extras": extras}

    def parcelasFinanceiroDoContrato(self, c) -> list:
        if not c.get("grupoOrcamentoId"):
            return []
        return sorted((f for f in self.financeiroAtivos() if f.get("grupoOrcamentoId") == c["grupoOrcamentoId"]),
                      key=lambda f: f.get("parcela") or 0)

    def contratoResumo(self, c, timeline, critPorUsina) -> dict:
        hj, fim, itens = self.hoje(), contratoFim(c), c.get("escopo") or []
        ini = c.get("dataInicio")
        totalDias = mathMax(1, analiseDiasEntre(ini, fim)) if (ini and fim) else None
        decorridos = analiseDiasEntre(ini, hj) if ini else None
        fin = self.parcelasFinanceiroDoContrato(c)
        alertas = 0
        for i in itens:
            s = self.situacaoEscopo(c, i, timeline, critPorUsina)
            if s["alertaRocagem"] or s["critAlerta"]:
                alertas += 1
        return {"fim": fim, "decorridos": decorridos, "restantes": analiseDiasEntre(hj, fim) if fim else None,
                "pct": mathMax(0, mathMin(100, mathRound(decorridos / totalDias * 100)))
                if totalDias is not None else None,
                "nR": sum(1 for i in itens if i.get("rocagem")),
                "nL": sum(1 for i in itens if (i.get("lavagens") or 0) > 0), "alertas": alertas, "parcelas": fin,
                "pagas": [f for f in fin if f.get("dataRealizadoPagamento")]}

    # ── rondas atrasadas (Criticidade): uma linha por ronda e por usina em operação que a planilha não tem ──
    def raLinhas(self) -> list:
        """Como no clone, menos os dois campos de cobertura (`cobertura`, `coberturaTxt`): eles pedem o cruzamento de
        contratos, rota e cotações por usina, que nenhuma conta do servidor usa."""
        hj, usadas, out = self.hoje(), set(), []
        for c in self.criticidadeAtivos():
            u = self.usinaDaCriticidade(c)
            partes = [p.strip() for p in _HIFEN_SOLTO.split(str(c.get("usina") or "")) if p.strip()]
            if u:
                usadas.add(u["id"])
            dsr = c.get("diasSemRonda")
            nunca = c.get("rondas") == 0 or (dsr is not None and dsr >= 999)
            dias = None if nunca else (mathMax(0, analiseDiasEntre(c["ultimaRondaData"], hj))
                                       if c.get("ultimaRondaData") else dsr)
            ufTxt = partes[-1].upper() if (len(partes) >= 3 and _UF.match(partes[-1])) else ""
            out.append({"id": c.get("id"), "critId": c.get("id"),
                        "nome": rotuloUsina(u) if u else (c.get("usina") or c.get("id")), "ronda": c.get("usina") or "",
                        "usina": u, "cliente": (u.get("cliente") or "—") if u else (partes[0] if len(partes) >= 2
                                                                                    else "—"),
                        "uf": (u.get("uf") or ufTxt or "—") if u else (ufTxt or "—"), "dias": dias,
                        "ultima": None if nunca else c.get("ultimaRondaData"), "rondas": c.get("rondas"),
                        "veg": c.get("vegetacao"), "suj": c.get("sujidade"), "faixa": raFaixa(dias, nunca, False)})
        for u in self.usinasEmOperacao():
            if u["id"] in usadas:
                continue
            out.append({"id": "U:" + str(u["id"]), "critId": None, "nome": rotuloUsina(u), "ronda": "", "usina": u,
                        "cliente": u.get("cliente") or "—", "uf": u.get("uf") or "—", "dias": None, "ultima": None,
                        "rondas": None, "veg": None, "suj": None, "faixa": "fora"})
        return out

    # ── os números da capa (Visão Geral) e do menu ──
    def familiaPendencias(self) -> dict:
        todas = self.cotacoesComRank()
        return {"analista": sum(1 for c in todas if c.get("statusAnalista") == "Aguardando Análise"),
                "head": len({c.get("usina") for c in todas if c.get("statusAnalista") == "Aprovado p/ Head Zeladoria"
                             and c.get("statusHead") == "Aguardando Decisão"})}

    def kpis(self) -> dict:
        """Como no clone, menos `lixeiraCount` (a Lixeira junta tabelas que este estado não carrega)."""
        forn, cot = self.fornecedoresAtivos(), self.cotacoesComRank()
        farois = [self.farolCalculado(f) for f in forn]
        economia = gruposComEconomia = 0
        for g in self.grupos():
            if g["servico"] == "LIMPEZA DE MÓDULOS":   # R$/ha e R$/módulo não se somam
                continue
            vals = [c["ticket"] for c in g["itens"] if c["ticket"] is not None]
            if len(vals) >= 2:
                economia += max(vals) - min(vals)
                gruposComEconomia += 1
        return {"totalForn": len(forn),
                "liberados": sum(1 for f in farois if f in ("Liberado", "Liberado (exceção)")),
                "naoLiberados": sum(1 for f in farois if f == "Não Liberado"),
                "aguardandoAnalista": sum(1 for c in cot if c.get("statusAnalista") == "Aguardando Análise"),
                "aguardandoHead": sum(1 for c in cot if c.get("statusAnalista") == "Aprovado p/ Head Zeladoria"
                                      and c.get("statusHead") == "Aguardando Decisão"),
                "fechadas": sum(1 for c in cot if c.get("statusHead") == "Fornecedor Escolhido"),
                "usinasFechadas": len({c.get("usina") for c in cot if c.get("statusHead") == "Fornecedor Escolhido"}),
                "totalCot": len(cot), "economia": economia, "gruposComEconomia": gruposComEconomia,
                "rodadasAbertas": sum(1 for p in self.periodosAtivos() if self.periodoStatusEfetivo(p) == "Aberto")}
