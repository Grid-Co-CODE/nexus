"""O `state` do clone do Radar, montado no servidor a partir das mesmas tabelas `rf_*` (26/12/2026).

Espelha o `carregarEstado` do clone e os mapeadores `linhaPara*`: cada linha da tabela (nomes do banco, com sublinhado)
vira o objeto que as contas do clone usam (nomes do JavaScript). Os nomes das funções e dos campos são os DO CLONE de
propósito: quem mexer numa conta de lá acha a irmã daqui pelo nome (`espelho.py` cobra).

Só entram as tabelas que as contas portadas usam (`VIEWS`). O que fica de fora: o log, o histórico de valor, os
orçamentos e simulações da Equipe, o motor do Financeiro mês a mês, as OS do PCM e as alterações do cronograma.

As linhas são COPIADAS a fundo: `objetoEtapaRota` escreve dentro de `etapas` (como no clone), e a linha que chega aqui
é a do estado vivo do gravador da Zeladoria; sem a cópia, a conta do Início sujaria o dado que vai para o banco.
"""
from __future__ import annotations

import copy

from .js import numero

# as views que `montar` lê; quem chama entrega {view: [linhas]} (as mesmas que `/api/rf/<view>` serve)
VIEWS = ("rf_fornecedores", "rf_documentos", "rf_colaboradores", "rf_cotacoes", "rf_periodos", "rf_tipos_documento",
         "rf_fila_prioridade", "rf_usinas", "rf_financeiro_parcelas", "rf_config", "rf_criticidade_rondas",
         "rf_gastos_equipe", "rf_rota_equipe", "rf_servicos_zeladoria", "rf_regras_cliente_zeladoria",
         "rf_danos_modulos", "rf_contratos_anuais", "rf_contrato_os", "rf_fracttal_ultimas", "rf_zeladoria_contratual")

DEFAULT_TIPOS_DOCUMENTO = [
    {"id": "TD-01", "nome": "NR-12", "responsavel": "Eng. Zeladoria / Jurídico", "excluido": False, "aplicavelA": "Todos"},
    {"id": "TD-02", "nome": "NR-10", "responsavel": "Eng. Zeladoria / Jurídico", "excluido": False, "aplicavelA": "Todos"},
    {"id": "TD-03", "nome": "NR-35", "responsavel": "Eng. Zeladoria / Jurídico", "excluido": False, "aplicavelA": "Todos"},
    {"id": "TD-04", "nome": "NR-06", "responsavel": "Eng. Zeladoria / Jurídico", "excluido": False, "aplicavelA": "Todos"},
    {"id": "TD-05", "nome": "ASO", "responsavel": "Clínica", "excluido": False, "aplicavelA": "Todos"},
    {"id": "TD-06", "nome": "Integração", "responsavel": "Técnica", "excluido": False, "aplicavelA": "Todos"},
    {"id": "TD-07", "nome": "DDS", "responsavel": "Técnica", "excluido": False, "aplicavelA": "Todos"},
    {"id": "TD-08", "nome": "Autorização Formal", "responsavel": "Fornecedor", "excluido": False, "aplicavelA": "Todos"},
    {"id": "TD-09", "nome": "Ficha EPI", "responsavel": "Fornecedor", "excluido": False, "aplicavelA": "Todos"},
    {"id": "TD-10", "nome": "Contrato de Serviço", "responsavel": "Eng. Zeladoria / Jurídico", "excluido": False,
     "aplicavelA": "Todos"},
    {"id": "TD-11", "nome": "FISPQ", "responsavel": "Consultoria", "excluido": False, "aplicavelA": "Todos"},
    {"id": "TD-12", "nome": "Manuseio Químico", "responsavel": "Consultoria", "excluido": False, "aplicavelA": "Todos"},
    {"id": "TD-13", "nome": "RG", "responsavel": "Eng. Zeladoria / Jurídico", "excluido": False,
     "aplicavelA": "Colaborador"},
    {"id": "TD-14", "nome": "CPF", "responsavel": "Eng. Zeladoria / Jurídico", "excluido": False,
     "aplicavelA": "Colaborador"},
    {"id": "TD-15", "nome": "Cartão de Vacinação", "responsavel": "Clínica", "excluido": False,
     "aplicavelA": "Colaborador"},
    {"id": "TD-16", "nome": "Elaboração de Contrato Autônomo", "responsavel": "Eng. Zeladoria / Jurídico",
     "excluido": False, "aplicavelA": "Colaborador"},
    {"id": "TD-17", "nome": "NR-06", "responsavel": "Eng. Zeladoria / Jurídico", "excluido": False,
     "aplicavelA": "Colaborador"},
    {"id": "TD-18", "nome": "NR-10", "responsavel": "Eng. Zeladoria / Jurídico", "excluido": False,
     "aplicavelA": "Colaborador"},
    {"id": "TD-19", "nome": "NR-12", "responsavel": "Eng. Zeladoria / Jurídico", "excluido": False,
     "aplicavelA": "Colaborador"},
    {"id": "TD-20", "nome": "NR-31", "responsavel": "Eng. Zeladoria / Jurídico", "excluido": False,
     "aplicavelA": "Colaborador"},
    {"id": "TD-21", "nome": "NR-35", "responsavel": "Eng. Zeladoria / Jurídico", "excluido": False,
     "aplicavelA": "Colaborador"},
    {"id": "TD-22", "nome": "ASO", "responsavel": "Clínica", "excluido": False,
     "aplicavelA": "Colaborador"},
    {"id": "TD-23", "nome": "Ficha de EPI", "responsavel": "Fornecedor", "excluido": False,
     "aplicavelA": "Colaborador"},
    {"id": "TD-24", "nome": "Integração", "responsavel": "Técnica", "excluido": False,
     "aplicavelA": "Colaborador"},
    {"id": "TD-25", "nome": "DSS", "responsavel": "Técnica", "excluido": False,
     "aplicavelA": "Colaborador"},
    {"id": "TD-26", "nome": "PT Poda Química", "responsavel": "Fornecedor", "excluido": False,
     "aplicavelA": "Colaborador"},
]
ZC_ALERTA = ("ok", "divergencia", "atencao")


def _n(v):
    return None if v is None else numero(v)


def _lista(v) -> list:
    return v if isinstance(v, list) else []


def _dia(v):
    return str(v)[:10] if v else None


def linhaParaFornecedor(r: dict) -> dict:
    return {"id": r.get("id"), "empresa": r.get("empresa"), "contato": r.get("contato"), "telefone": r.get("telefone"),
            "estado": r.get("estado"), "usinas": r.get("usinas"), "servicos": r.get("servicos"), "obs": r.get("obs"),
            "excecaoLiberada": bool(r.get("excecao_liberada")), "excluido": bool(r.get("excluido")),
            "excluidoEm": r.get("excluido_em"), "excluidoPor": r.get("excluido_por"), "documentos": [],
            "tipo": r.get("tipo") or "Terceirizado", "excecaoMotivo": r.get("excecao_motivo") or None,
            "excecaoLiberadaEm": r.get("excecao_liberada_em") or None,
            "excecaoLiberadaPor": r.get("excecao_liberada_por") or None}


def linhaParaDocumento(r: dict) -> dict:
    return {"id": r.get("id"), "fornecedorId": r.get("fornecedor_id"), "tipo": r.get("tipo"),
            "dataValidade": r.get("data_validade"), "naoAplica": bool(r.get("sem_vencimento")),
            "naoAplicavel": bool(r.get("nao_aplicavel")), "invalido": bool(r.get("invalido")), "obs": r.get("obs"),
            "excluido": bool(r.get("excluido")), "excluidoEm": r.get("excluido_em"),
            "excluidoPor": r.get("excluido_por"), "colaboradorId": r.get("colaborador_id") or None}


def linhaParaColaborador(r: dict) -> dict:
    ids = ([x for x in r["fornecedor_ids"] if x] if isinstance(r.get("fornecedor_ids"), list)
           else ([r["fornecedor_id"]] if r.get("fornecedor_id") else []))
    return {"id": r.get("id"), "nome": r.get("nome"), "telefone": r.get("telefone"),
            "papel": r.get("papel") or "Colaborador", "fornecedorIds": ids, "obs": r.get("obs"),
            "excluido": bool(r.get("excluido")), "excluidoEm": r.get("excluido_em"),
            "excluidoPor": r.get("excluido_por"), "documentos": []}


def linhaParaCotacao(r: dict) -> dict:
    return {"id": r.get("id"), "fornecedorId": r.get("fornecedor_id"), "usina": r.get("usina"),
            "estado": r.get("estado"), "servico": r.get("servico"), "area": _n(r.get("area")),
            "valor": _n(r.get("valor")), "data": r.get("data"), "periodoId": r.get("periodo_id"), "obs": r.get("obs"),
            "statusAnalista": r.get("status_analista"), "dataAnalista": r.get("data_analista"),
            "statusHead": r.get("status_head"), "dataHead": r.get("data_head"), "obsHead": r.get("obs_head"),
            "excluido": bool(r.get("excluido")), "excluidoEm": r.get("excluido_em"),
            "excluidoPor": r.get("excluido_por"), "dataPrevista": r.get("data_prevista"),
            "dataExecucaoInicio": r.get("data_execucao_inicio"), "dataExecucaoFim": r.get("data_execucao_fim"),
            "avaliacaoNota": _n(r.get("avaliacao_nota")), "etapas": r.get("etapas") or {},
            "numeroOs": r.get("numero_os"), "equipe": r.get("equipe") or None,
            "extraContratoId": r.get("extra_contrato_id") or None}


def linhaParaPeriodo(r: dict) -> dict:
    return {"id": r.get("id"), "usina": r.get("usina"), "servico": r.get("servico"),
            "dataInicio": r.get("data_inicio"), "dataFim": r.get("data_fim"), "status": r.get("status"),
            "obs": r.get("obs"), "excluido": bool(r.get("excluido")), "excluidoEm": r.get("excluido_em"),
            "excluidoPor": r.get("excluido_por")}


def linhaParaPrioridade(r: dict) -> dict:
    return {"id": r.get("id"), "usina": r.get("usina"), "servico": r.get("servico"),
            "ordem": 0 if r.get("ordem") is None else numero(r["ordem"]), "obs": r.get("obs"),
            "concluido": bool(r.get("concluido")), "concluidoEm": r.get("concluido_em"),
            "excluido": bool(r.get("excluido")), "excluidoEm": r.get("excluido_em"),
            "excluidoPor": r.get("excluido_por")}


def linhaParaUsina(r: dict) -> dict:
    return {"id": r.get("id"), "usina": r.get("usina"), "codigo": r.get("codigo"), "status": r.get("status"),
            "cliente": r.get("cliente"), "clienteAnterior": r.get("cliente_anterior") or None,
            "nomeAnterior": r.get("nome_anterior") or None, "areaHa": _n(r.get("area_ha")),
            "capacidadeMwp": _n(r.get("capacidade_mwp")), "numeroModulos": _n(r.get("numero_modulos")),
            "cidade": r.get("cidade"), "uf": r.get("uf"), "regiao": r.get("regiao"), "cluster": r.get("cluster"),
            "responsavelOM": r.get("responsavel_om"), "tecnicoOM": r.get("tecnico_om"),
            "dataMobilizacao": r.get("data_mobilizacao") or None,
            "responsabilidadeCliente": bool(r.get("responsabilidade_cliente")),
            "excluido": bool(r.get("excluido")), "excluidoEm": r.get("excluido_em"),
            "excluidoPor": r.get("excluido_por")}


def linhaParaTipoDocumento(r: dict) -> dict:
    return {"id": r.get("id"), "nome": r.get("nome"), "responsavel": r.get("responsavel"),
            "excluido": bool(r.get("excluido")), "aplicavelA": r.get("aplicavel_a") or "Todos"}


def linhaParaFinanceiro(r: dict) -> dict:
    return {"id": r.get("id"), "criadoEm": r.get("criado_em") or None, "cliente": r.get("cliente"),
            "ufv": r.get("ufv"), "investimento": r.get("investimento"), "fornecedor": r.get("fornecedor"),
            "valorPrevistoTotal": _n(r.get("valor_previsto_total")), "valorParcela": _n(r.get("valor_parcela")),
            "numeroParcelas": _n(r.get("numero_parcelas")), "parcela": _n(r.get("parcela")),
            "dataPrevistoPagamento": r.get("data_previsto_pagamento"),
            "dataRealizadoPagamento": r.get("data_realizado_pagamento"), "status": r.get("status"),
            "excluido": bool(r.get("excluido")), "excluidoEm": r.get("excluido_em"),
            "excluidoPor": r.get("excluido_por"), "via": r.get("via") or "Grid",
            "statusManual": r.get("status_manual") or None, "grupoOrcamentoId": r.get("grupo_orcamento_id") or None}


def linhaParaCriticidade(r: dict) -> dict:
    return {"id": r.get("id"), "usina": r.get("usina"), "regiao": r.get("regiao"), "sinais": r.get("sinais"),
            "diasSemRonda": _n(r.get("dias_sem_ronda")), "sujidade": _n(r.get("sujidade")),
            "vegetacao": _n(r.get("vegetacao")), "piranometroSujo": _n(r.get("piranometro_sujo")),
            "praga": _n(r.get("praga")), "rondas": _n(r.get("rondas")),
            "servicoRecente": bool(r.get("servico_recente")), "servicoRecenteObs": r.get("servico_recente_obs"),
            "ultimaRondaData": r.get("ultima_ronda_data") or None, "excluido": bool(r.get("excluido")),
            "excluidoEm": r.get("excluido_em"), "excluidoPor": r.get("excluido_por"),
            "usinaId": r.get("usina_id") or None}


def linhaParaRotaEquipe(r: dict) -> dict:
    return {"id": r.get("id"), "usinaId": r.get("usina_id"),
            "ordem": 0 if r.get("ordem") is None else numero(r["ordem"]), "dataInicio": r.get("data_inicio"),
            "dataFim": r.get("data_fim"), "servicos": r.get("servicos") or [], "concluida": bool(r.get("concluida")),
            "problema": bool(r.get("problema")), "problemaObs": r.get("problema_obs"),
            "observacao": r.get("observacao"), "excluido": bool(r.get("excluido")),
            "excluidoEm": r.get("excluido_em"), "excluidoPor": r.get("excluido_por"),
            "equipeId": r.get("equipe_id") or None,
            "etapas": r["etapas"] if isinstance(r.get("etapas"), dict) else {}}


def linhaParaServicoZeladoria(r: dict) -> dict:
    return {"id": r.get("id"), "usinaId": r.get("usina_id"), "tipo": r.get("tipo"),
            "dataTermino": r.get("data_termino"), "empresa": r.get("empresa"), "observacao": r.get("observacao"),
            "origem": r.get("origem"), "excluido": bool(r.get("excluido")), "excluidoEm": r.get("excluido_em"),
            "excluidoPor": r.get("excluido_por")}


def linhaParaRegraCliente(r: dict) -> dict:
    return {"id": r.get("id"), "cliente": r.get("cliente"),
            "periodoMeses": numero(r["periodo_meses"]) if r.get("periodo_meses") is not None else 0,
            "minRocagens": numero(r.get("min_rocagens") or 0), "minLavagens": numero(r.get("min_lavagens") or 0),
            "regra": r.get("regra"), "observacao": r.get("observacao")}


def linhaParaDano(r: dict) -> dict:
    return {"id": r.get("id"), "usinaId": r.get("usina_id"), "usinaNome": r.get("usina_nome"),
            "fornecedorId": r.get("fornecedor_id"), "dataOcorrencia": r.get("data_ocorrencia"),
            "quantidade": _n(r.get("quantidade")), "reposicaoStatus": r.get("reposicao_status") or "pendente",
            "qtdSubstituida": 0 if r.get("qtd_substituida") is None else numero(r["qtd_substituida"]),
            "ressarcForma": r.get("ressarc_forma") or "a_definir",
            "ressarcStatus": r.get("ressarc_status") or "a_apurar", "pendencias": _lista(r.get("pendencias")),
            "excluido": bool(r.get("excluido")), "excluidoEm": r.get("excluido_em"),
            "excluidoPor": r.get("excluido_por")}


def linhaParaContrato(r: dict) -> dict:
    return {"id": r.get("id"), "nome": r.get("nome"), "fornecedorId": r.get("fornecedor_id"),
            "fornecedorNome": r.get("fornecedor_nome"), "dataInicio": r.get("data_inicio"),
            "dataFim": r.get("data_fim"), "escopo": _lista(r.get("escopo")),
            "grupoOrcamentoId": r.get("grupo_orcamento_id"), "excluido": bool(r.get("excluido")),
            "excluidoEm": r.get("excluido_em"), "excluidoPor": r.get("excluido_por")}


def linhaParaContratoOS(r: dict) -> dict:
    return {"id": r.get("id"), "contratoId": r.get("contrato_id"), "usinaId": r.get("usina_id"),
            "usinaNome": r.get("usina_nome"), "servico": r.get("servico"), "origem": r.get("origem") or "programada",
            "numeroOs": r.get("numero_os"), "dataAcionamento": r.get("data_acionamento"),
            "etapas": r.get("etapas") or {}, "dataExecucaoInicio": r.get("data_execucao_inicio"),
            "dataExecucaoFim": r.get("data_execucao_fim"), "observacao": r.get("observacao"),
            "excluido": bool(r.get("excluido")), "excluidoEm": r.get("excluido_em"),
            "excluidoPor": r.get("excluido_por")}


def linhaParaZelContratual(r: dict) -> dict:
    return {"id": r.get("id"), "cliente": r.get("cliente") or "—", "ufv": r.get("ufv") or "—",
            "lavagens": _n(r.get("lavagens_ano")), "lavagensTipo": r.get("lavagens_ano_tipo") or "sem_contrato",
            "rocagens": _n(r.get("rocagens_ano")), "rocagensTipo": r.get("rocagens_ano_tipo") or "sem_contrato",
            "termino": _dia(r.get("termino_previsto")), "status": r.get("status") or "",
            "alerta": r["nivel_alerta"] if r.get("nivel_alerta") in ZC_ALERTA else "ok"}


def linhaParaGastoEquipe(r: dict) -> dict:
    return {"id": r.get("id"), "data": r.get("data"), "tipoGasto": r.get("tipo_gasto"),
            "fornecedorId": r.get("fornecedor_id"), "colaboradorId": r.get("colaborador_id"),
            "valor": _n(r.get("valor")), "excluido": bool(r.get("excluido")), "usina": r.get("usina") or None,
            "servicos": r.get("servicos") or [], "incerto": bool(r.get("incerto")),
            "dataPrevistoPagamento": r.get("data_previsto_pagamento"),
            "dataRealizadoPagamento": r.get("data_realizado_pagamento"),
            "numeroParcelas": _n(r.get("numero_parcelas")), "parcela": _n(r.get("parcela"))}


def montar(rf: dict) -> dict:
    """O `state` do clone a partir de {view: [linhas]}. A view que falta vale como vazia, como no clone."""
    def de(view, mapa):
        return [mapa(r) for r in copy.deepcopy(list(rf.get(view) or []))]

    fornecedores = de("rf_fornecedores", linhaParaFornecedor)
    colaboradores = de("rf_colaboradores", linhaParaColaborador)
    forn_por_id, colab_por_id = {}, {}
    for f in fornecedores:
        forn_por_id[f["id"]] = f
    for c in colaboradores:
        colab_por_id[c["id"]] = c
    # o documento é de um fornecedor OU de um colaborador: com `colaborador_id`, vai para a pessoa
    for d in de("rf_documentos", linhaParaDocumento):
        dono = colab_por_id.get(d["colaboradorId"]) if d["colaboradorId"] else forn_por_id.get(d["fornecedorId"])
        if dono:
            dono["documentos"].append(d)
    tipos = de("rf_tipos_documento", linhaParaTipoDocumento) or copy.deepcopy(DEFAULT_TIPOS_DOCUMENTO)
    config = {"meta_mensal_zeladoria": "130000"}
    for r in rf.get("rf_config") or []:
        config[r.get("chave")] = r.get("valor")
    return {
        "fornecedores": fornecedores, "colaboradores": colaboradores, "tiposDocumento": tipos, "config": config,
        "cotacoes": de("rf_cotacoes", linhaParaCotacao), "periodos": de("rf_periodos", linhaParaPeriodo),
        "filaPrioridade": de("rf_fila_prioridade", linhaParaPrioridade), "usinas": de("rf_usinas", linhaParaUsina),
        "financeiro": de("rf_financeiro_parcelas", linhaParaFinanceiro),
        "criticidade": de("rf_criticidade_rondas", linhaParaCriticidade),
        "gastosEquipe": de("rf_gastos_equipe", linhaParaGastoEquipe),
        "rotaEquipe": de("rf_rota_equipe", linhaParaRotaEquipe),
        "servicosZeladoria": de("rf_servicos_zeladoria", linhaParaServicoZeladoria),
        "regrasCliente": de("rf_regras_cliente_zeladoria", linhaParaRegraCliente),
        "danos": de("rf_danos_modulos", linhaParaDano), "contratos": de("rf_contratos_anuais", linhaParaContrato),
        "contratoOS": de("rf_contrato_os", linhaParaContratoOS),
        "fracttalUltimas": copy.deepcopy(list(rf.get("rf_fracttal_ultimas") or [])),
        "zelContratual": de("rf_zeladoria_contratual", linhaParaZelContratual),
    }
