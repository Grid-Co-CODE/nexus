"""Contas do Radar sobre o cadastro: fornecedores, documentos e farol, rodadas, fila, pagamentos e danos.

Cada método tem o NOME e a regra da função irmã do clone (ver `__init__.py`); `self.state` é o de `estado.montar`.
"""
from __future__ import annotations

import re

from .js import analiseDiasEntre, fmtDate, mathMax, ms

DOCS_FINANCEIROS = ("Cartão CNPJ", "Contrato Social registrado em Junta",
                    "Balanço Patrimonial e DRE (últimos 2 exercícios)", "Regime tributário declarado",
                    "Faturamento últimos 12 meses (declaração da contabilidade)", "CND Federal", "CND Estadual",
                    "CND Municipal", "Certidão Negativa de Protesto")
FAROL_ORDEM = {"Liberado": 0, "Liberado (exceção)": 1, "Aguardando Conferência": 2, "Liberado com Pendência": 3,
               "Não Liberado": 4}
_PODA_QUIMICA = re.compile(r"poda\s*qu[ií]mica", re.I)


def normTipo(s) -> str:
    return (s or "").strip().upper()


def _virtual(nome) -> dict:
    return {"id": None, "tipo": nome, "dataValidade": None, "naoAplica": False, "naoAplicavel": False,
            "invalido": False, "virtual": True}


class Cadastro:
    state: dict
    _hoje: str

    def hoje(self) -> str:
        return self._hoje

    # ── fornecedores e documentos ──
    def fornecedorById(self, id):
        return next((f for f in self.state["fornecedores"] if f["id"] == id), None)

    def nomeFornecedor(self, id) -> str:
        f = self.fornecedorById(id)
        return f["empresa"] if f else "(fornecedor removido)"

    def fornecedoresAtivos(self) -> list:
        return [f for f in self.state["fornecedores"] if not f["excluido"]]

    def documentosDe(self, f) -> list:
        return [d for d in ((f or {}).get("documentos") or []) if not d.get("excluido")]

    def TIPOS_ATIVOS(self) -> list:
        return [t for t in (self.state.get("tiposDocumento") or []) if not t.get("excluido")]

    def tipoFornecedor(self, f) -> str:
        return (f and f.get("tipo")) or "Terceirizado"

    def tipoAplicavelAoFornecedor(self, t, f) -> bool:
        a = t.get("aplicavelA")
        return (not a) or a == "Todos" or a == self.tipoFornecedor(f)

    def tiposAplicaveisA(self, f) -> list:
        base = [t for t in self.TIPOS_ATIVOS() if self.tipoAplicavelAoFornecedor(t, f)]
        if self.tipoFornecedor(f) != "Terceirizado":
            return base
        nomes = [normTipo(t.get("nome")) for t in base]
        return base + [{"nome": n, "responsavel": "Financeiro", "aplicavelA": "Terceirizado"}
                       for n in DOCS_FINANCEIROS if normTipo(n) not in nomes]

    def documentosEfetivos(self, f) -> list:
        porTipo = {normTipo(d.get("tipo")): d for d in self.documentosDe(f)}
        return [porTipo.get(normTipo(t.get("nome"))) or _virtual(t.get("nome")) for t in self.tiposAplicaveisA(f)]

    def docStatus(self, d) -> str:
        if d.get("invalido"):
            return "Inválido"
        if d.get("naoAplicavel"):
            return "N/A"
        if d.get("naoAplica"):
            return "OK"
        if not d.get("dataValidade"):
            return "Pendente"
        return "Vencido" if d["dataValidade"] < self.hoje() else "OK"

    def _farolDosDocumentos(self, docs) -> str:
        if not docs:
            return "Aguardando Conferência"
        vencidos = pendentes = 0
        for d in docs:
            s = self.docStatus(d)
            if s in ("Vencido", "Inválido"):
                vencidos += 1
            elif s == "Pendente":
                pendentes += 1
        if vencidos > 0:
            return "Não Liberado"
        if pendentes == len(docs):
            return "Aguardando Conferência"
        return "Liberado com Pendência" if pendentes > 0 else "Liberado"

    def farolCalculado(self, f) -> str:
        if not f:
            return "Não cadastrado"
        # o Primarizado é a EQUIPE: o farol dele é o pior entre os colaboradores dela
        if self.tipoFornecedor(f) == "Primarizado":
            return self.farolEquipe(f["id"])
        if f.get("excecaoLiberada"):
            return "Liberado (exceção)"
        return self._farolDosDocumentos(self.documentosEfetivos(f))

    def colaboradoresAtivos(self) -> list:
        return [c for c in (self.state.get("colaboradores") or []) if not c.get("excluido")]

    def equipesDoColaborador(self, col) -> list:
        ids = (col or {}).get("fornecedorIds")
        return ids if isinstance(ids, list) else []

    def colaboradoresDaEquipe(self, fornecedorId) -> list:
        return [c for c in self.colaboradoresAtivos() if fornecedorId in self.equipesDoColaborador(c)]

    def tiposAplicaveisAColaborador(self, col) -> list:
        def com_poda(id):
            equipe = self.fornecedorById(id)
            return bool(equipe and equipe.get("servicos") and _PODA_QUIMICA.search(str(equipe["servicos"])))
        podaQuimica = any(com_poda(id) for id in self.equipesDoColaborador(col))
        return [t for t in self.TIPOS_ATIVOS() if t.get("aplicavelA") == "Colaborador"
                and (podaQuimica or normTipo(t.get("nome")) != normTipo("PT Poda Química"))]

    def documentosEfetivosColaborador(self, col) -> list:
        porTipo = {normTipo(d.get("tipo")): d for d in self.documentosDe(col)}
        return [porTipo.get(normTipo(t.get("nome"))) or _virtual(t.get("nome"))
                for t in self.tiposAplicaveisAColaborador(col)]

    def farolColaborador(self, col) -> str:
        if not col:
            return "Não cadastrado"
        return self._farolDosDocumentos(self.documentosEfetivosColaborador(col))

    def farolEquipe(self, fornecedorId) -> str:
        f = self.fornecedorById(fornecedorId)
        if f and f.get("excecaoLiberada"):
            return "Liberado (exceção)"
        membros = self.colaboradoresDaEquipe(fornecedorId)
        if not membros:
            return "Aguardando Conferência"
        pior = "Liberado"
        for col in membros:
            s = self.farolColaborador(col)
            if FAROL_ORDEM[s] > FAROL_ORDEM[pior]:
                pior = s
        return pior

    # ── rodadas de cotação e fila de prioridades ──
    def periodosAtivos(self) -> list:
        return [p for p in (self.state.get("periodos") or []) if not p.get("excluido")]

    def periodoById(self, id):
        return next((p for p in (self.state.get("periodos") or []) if p["id"] == id), None)

    def periodoStatusEfetivo(self, p) -> str:
        if p.get("status") == "Fechado":
            return "Fechado"
        return "Expirado" if (p.get("dataFim") and p["dataFim"] < self.hoje()) else "Aberto"

    def filaPrioridadeAtiva(self) -> list:
        return sorted((x for x in (self.state.get("filaPrioridade") or [])
                       if not x.get("excluido") and not x.get("concluido")), key=lambda x: x.get("ordem") or 0)

    def statusPipelinePrioridade(self, item) -> list:
        relacionadas = [c for c in self.cotacoesComRank() if not c.get("excluido")
                        and c.get("usina") == item.get("usina") and c.get("servico") == item.get("servico")]
        nCot = len(relacionadas)
        escolhida = next((c for c in relacionadas if c.get("statusHead") == "Fornecedor Escolhido"), None)
        execDetalhe = "—"
        if escolhida:
            if escolhida.get("dataExecucaoFim"):
                execDetalhe = "Concluída em " + fmtDate(escolhida["dataExecucaoFim"])
            elif escolhida.get("dataExecucaoInicio"):
                execDetalhe = "Em execução desde " + fmtDate(escolhida["dataExecucaoInicio"])
            elif escolhida.get("dataPrevista"):
                execDetalhe = "Prevista p/ " + fmtDate(escolhida["dataPrevista"])
            else:
                execDetalhe = "Não programada"
        nota = escolhida.get("avaliacaoNota") if escolhida else None
        return [
            {"label": "Cotações", "done": nCot > 0, "detalhe": f"{nCot} recebida(s)" if nCot > 0 else "Nenhuma ainda"},
            {"label": "Fechamento", "done": bool(escolhida),
             "detalhe": ("Fornecedor: " + self.nomeFornecedor(escolhida.get("fornecedorId"))) if escolhida
             else ("Aguardando decisão" if nCot > 0 else "—")},
            {"label": "Execução", "done": bool(escolhida and escolhida.get("dataExecucaoFim")), "detalhe": execDetalhe},
            {"label": "Avaliação", "done": nota is not None, "detalhe": f"nota {nota}" if nota is not None else "—"},
        ]

    # ── pagamentos e danos em módulos ──
    def financeiroAtivos(self) -> list:
        return [f for f in (self.state.get("financeiro") or []) if not f.get("excluido")]

    def statusPagamento(self, f) -> str:
        if f.get("statusManual"):
            return f["statusManual"]
        if f.get("dataRealizadoPagamento"):
            return "Pago"
        if not f.get("dataPrevistoPagamento"):
            return "Sem data prevista"
        diffDias = (ms(str(f["dataPrevistoPagamento"]) + "T00:00:00") - ms(self.hoje() + "T00:00:00")) / 86400000
        if diffDias < 0:
            return "Atrasado"
        return "Vence em breve" if diffDias <= 7 else "A vencer"

    def danosAtivos(self) -> list:
        return [d for d in (self.state.get("danos") or []) if not d.get("excluido")]

    def danoPendenciasAbertas(self, d) -> list:
        return [p for p in (d.get("pendencias") or []) if not (isinstance(p, dict) and p.get("feito"))]

    def danoFaltaRepor(self, d):
        return mathMax(0, (d.get("quantidade") or 0) - (d.get("qtdSubstituida") or 0))

    def danoReposicaoOk(self, d) -> bool:
        return d.get("reposicaoStatus") == "substituido" or ((d.get("quantidade") or 0) > 0
                                                             and self.danoFaltaRepor(d) == 0)

    def danoRessarcOk(self, d) -> bool:
        return (d.get("ressarcStatus") in ("recuperado", "sem_cobranca")) or d.get("ressarcForma") == "sem_cobranca"

    def danoEncerrado(self, d) -> bool:
        return self.danoReposicaoOk(d) and self.danoRessarcOk(d)

    def danoDiasEmAberto(self, d):
        if self.danoEncerrado(d) or not d.get("dataOcorrencia"):
            return None
        return mathMax(0, analiseDiasEntre(d["dataOcorrencia"], self.hoje()))
