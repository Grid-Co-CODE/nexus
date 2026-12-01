"""O contrato em Markdown e a Nexus IA dos contratos (30/11/2026; `nexus/contratos/dossie_contrato.py`,
`nexus/torres/comando/contratos_ia.py`). Contratos, pessoas e regras de mentira; nenhuma chamada a uma IA."""
from datetime import date

import pytest

from nexus.contratos import dossie_contrato as DC

HOJE = date(2026, 11, 30)


def _regra(nome, vigente, cl, pg, cat="SLA", trecho="", contratual=None, alterado=None, prazo=None):
    return {"categoria": cat, "nome": nome, "contratual": contratual or vigente, "vigente": vigente, "alterado_por": alterado,
            "periodicidade": None, "prazo": prazo, "setor": "Supervisão de Campo",
            "ref": {"arquivo": "x.pdf", "pagina": pg, "clausula": cl}, "trecho": trecho}


def _contrato(cid, regras, lacunas=()):
    return {"id": cid, "arquivo": f"{cid}.pdf", "contratante": "SOLAR ALFA SPE LTDA", "cnpj_contratante": "00.000.000/0001-00",
            "objeto": "O&M da usina.", "objeto_ref": {"pagina": 2, "clausula": "2.1"}, "usinas": [],
            "vigencia": {"prazo_texto": "36 meses", "inicio": "2026-01-01", "fim": "2028-12-31", "ref": {"pagina": 9, "clausula": "8.1"},
                         "trecho": "vigerá por 36 meses"},
            "renovacao": {"automatica": False, "aviso_previo_dias": 90, "texto": "Por aditivo.", "ref": {"pagina": 9, "clausula": "8.2"}},
            "valor": {"mensal": 12345.67, "texto": "Valor fixo.", "ref": {"pagina": 10, "clausula": "9.1"},
                      "por_usina": [{"usina": "UFV Alfa", "mensal": 12345.67, "pacotes": {"A_COR": 1000.0}, "ref": {"pagina": 30, "clausula": "Anexo VII"}}]},
            "reajuste": {"indice": "IPCA", "periodicidade": "anual", "texto": "Anual.", "ref": {"pagina": 10, "clausula": "9.3"}},
            "faturamento": {}, "lacunas": list(lacunas), "regras": regras}


def _vis(com_ficha=True):
    sla = _regra("Corretiva emergencial", "Atender em até 4 h, das 08 às 17 h.", "Anexo III, item 3.2", 41,
                 trecho="O atendimento da ocorrência será em até 4 horas", prazo="4 h")
    disp_a = _regra("Disponibilidade garantida", "Mínimo de 98% ao mês.", "11.2", 40, cat="Disponibilidade e desempenho")
    disp_b = _regra("Disponibilidade garantida", "Mínimo de 99% ao mês.", "11.2", 41, cat="Disponibilidade e desempenho")
    mudada = _regra("Relatório mensal", "Até o dia 10.", "7.5", 20, cat="Entregáveis", contratual="Até o dia 5.",
                    alterado="aditivo 1")
    fichas = {"Solar Alfa": {"cliente": "Solar Alfa", "documentos": [{"arquivo": "SA-1.pdf", "tipo": "contrato", "assinado": True,
                                                                      "data_assinatura": "2026-01-01", "paginas": 50}],
                             "observacoes": [],
                             "contratos": [_contrato("SA-1", [sla, disp_a, mudada], lacunas=["O contrato não define a multa rescisória."]),
                                           _contrato("SA-2", [sla, disp_b])]}} if com_ficha else {}
    return {"contratos": [{"cliente": "Solar Alfa", "gestor": "Gestora Fictícia", "recortes": [{"recorte": "Pará", "supervisor": "Supervisor Teste", "usinas": 2}],
                           "inicio": "2026-01-01", "fim": "2028-12-31", "dias_fim": 762, "aviso_dias": 90, "avisar_ate": "2028-10-02",
                           "valor_mensal": 24691.34, "valor_info": {"com_valor": 2, "contratos": 2}, "indice": "IPCA",
                           "data_base": "2026-01-01", "proximo_reajuste": "2027-01-01",
                           "ano_contratual": {"n": 1, "ini": "2026-01-01", "fim": "2026-12-31"},
                           "observacoes": "A Gestora Fictícia pediu o aditivo.",
                           "usinas": [{"usina": "Alfa 1", "codigo": "SALF-ALF100", "uf": "PA", "recorte": "Pará"}]},
                          {"cliente": "Beta Energia", "gestor": "", "recortes": [], "fim": "2026-12-15", "dias_fim": 15,
                           "valor_mensal": None, "usinas": []}],
            "fichas": fichas,
            "obrigacoes": [{"cliente": "Solar Alfa", "descricao": "Enviar o relatório anual", "tipo": "Entregável", "vencimento": "2026-11-20",
                            "dias": -10, "tom": "critico", "status": "A fazer", "supervisor": "Supervisor Teste", "recorte": "Pará"}],
            "adicionais": [{"cliente": "Solar Alfa", "servico": "Troca de inversor", "valor_estimado": 5000.0, "situacao": "Memória atrasada"}],
            "pontos": {"Solar Alfa": [{"nivel": "divergencia", "tema": "Fim da vigência", "texto": "A carteira diz 2028; o PDF diz 2029.",
                                       "onde": "Cl. 8.1, p. 9", "resolvido": None}]}}


def test_o_markdown_traz_a_referencia_o_trecho_e_o_valor_em_reais():
    t = DC.montar("Solar Alfa", _vis(), HOJE, prazos=[])["texto"]
    assert "# Contrato: Solar Alfa" in t
    assert "R$ 12.345,67 por mês" in t and "R$ 24.691,34" in t and "Pacote A (COR) R$ 1.000,00" in t
    assert "(SA-1, cl. 8.1, p. 9)" in t                                    # dois contratos: o código na referência
    assert 'Trecho: "O atendimento da ocorrência será em até 4 horas"' in t
    assert "Ano contratual em curso: 1º ano, de 01/01/2026 a 31/12/2026" in t
    assert "Vigência: 01/01/2026 a 31/12/2028 (faltam 762 dias)" in t


def test_a_regra_igual_sai_uma_vez_e_a_diferente_sai_com_os_contratos_dela():
    t = DC.montar("Solar Alfa", _vis(), HOJE, prazos=[])["texto"]
    assert t.count("**Corretiva emergencial**") == 1
    assert "Anexo III, item 3.2, p. 41, em todos os 2 contratos" in t
    assert "Mínimo de 98% ao mês. (setor que cuida: Supervisão de Campo) [cl. 11.2, p. 40, só no contrato SA-1]" in t
    assert "Mínimo de 99% ao mês. (setor que cuida: Supervisão de Campo) [cl. 11.2, p. 41, só no contrato SA-2]" in t
    assert "Texto original do contrato: Até o dia 5. (mudou por: aditivo 1)" in t
    assert "O contrato não define a multa rescisória. (SA-1)" in t


def test_o_que_vai_a_ia_tira_os_nomes_e_o_baixado_mantem():
    ia = DC.montar("Solar Alfa", _vis(), HOJE, prazos=[])["texto"]
    assert "Gestora Fictícia" not in ia and "Supervisor Teste" not in ia
    assert "Gestor do contrato na Grid: definido" in ia and "A [gestor do contrato] pediu o aditivo" in ia
    baixado = DC.montar("Solar Alfa", _vis(), HOJE, prazos=[], com_pessoas=True)["texto"]
    assert "Gestor do contrato na Grid: Gestora Fictícia" in baixado and "Supervisor Teste" in baixado


def test_sem_ficha_e_sem_prazo_estao_escritos_e_nada_fica_em_branco():
    t = DC.montar("Solar Alfa", _vis(com_ficha=False), HOJE, prazos=None)["texto"]
    assert "Sem ficha: os PDFs deste contrato ainda não foram lidos no Nexus" in t
    assert "Sem ficha: as regras dos PDFs ainda não foram lidas no Nexus." in t
    assert "Sem leitura: o prazo gravado no banco não abriu agora." in t
    t2 = DC.montar("Solar Alfa", _vis(), HOJE, prazos=[{"cliente": "Solar Alfa", "prazo": "4 h", "janela": "08 às 17 h",
                                                       "fonte": "Anexo III 3.2"}])["texto"]
    assert "- Solar Alfa: prazo: 4 h; janela: 08 às 17 h; de onde: Anexo III 3.2" in t2
    with pytest.raises(KeyError):
        DC.montar("Ninguém", _vis(), HOJE)


def test_a_carteira_resume_cada_cliente_sem_as_regras_inteiras():
    t = DC.carteira(_vis(), HOJE, prazos=[])["texto"]
    assert "## 1. Beta Energia" in t and "## 2. Solar Alfa" in t
    assert "Contratos lidos dos PDFs: 2 (SA-1, SA-2)" in t and "Contratos lidos dos PDFs: 0 (sem ficha)" in t
    assert "Garantia de disponibilidade no contrato: Mínimo de 98% ao mês. (cl. 11.2)" in t
    assert "Obrigações atrasadas (1): Enviar o relatório anual" in t
    assert "Soma dos valores mensais da carteira: R$ 24.691,34" in t
    assert 'Trecho: "' not in t and "Gestora Fictícia" not in t


def test_o_cliente_citado_na_pergunta():
    cs = ["Athon", "GreenYellow", "Sal Energia", "2C", "E1 Energia"]
    assert DC.cliente_da_pergunta("Qual o SLA da Green Yellow?", cs) == "GreenYellow"
    assert DC.cliente_da_pergunta("quando vence o contrato da athon", cs) == "Athon"
    assert DC.cliente_da_pergunta("e o da 2C?", cs) == "2C"
    assert DC.cliente_da_pergunta("compare Athon e 2C", cs) is None
    assert DC.cliente_da_pergunta("quais contratos vencem?", cs) is None


# ── as rotas ─────────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def rotas(monkeypatch):
    from nexus.campo import visao
    from nexus.torres.comando import contratos_ia as CI
    monkeypatch.setattr(CI, "_visao", lambda: _vis())
    monkeypatch.setattr(CI, "_prazos", lambda vis: [])
    monkeypatch.setattr(visao, "_agora", lambda: __import__("datetime").datetime(2026, 11, 30, 10, 0))
    return CI


def test_so_o_administrador_e_o_supervisor_de_contrato_abrem(cliente, logado, rotas, monkeypatch):
    r = logado.get("/t/comando/contratos/Solar%20Alfa/contrato.md?baixar=1")
    assert r.status_code == 200 and r.mimetype == "text/markdown"
    assert "attachment; filename=contrato-Solar-Alfa-2026-11-30.md" in r.headers["Content-Disposition"]
    assert "Gestora Fictícia" in r.get_data(as_text=True)                  # o baixado leva os nomes
    assert logado.get("/t/comando/contratos/Ninguem/contrato.md").status_code == 404
    assert "Carteira de contratos" in logado.get("/t/comando/contratos/todos/contrato.md").get_data(as_text=True)
    monkeypatch.setattr(rotas, "pode_o_chat", lambda: False)
    assert logado.get("/t/comando/contratos/Solar%20Alfa/contrato.md").status_code == 403
    assert logado.get("/t/comando/contratos/ia?cliente=Solar%20Alfa").status_code == 403


def test_o_setor_de_quem_entrou_decide(app, monkeypatch):
    from nexus.auth import setor_telas as ST
    from nexus.dados import conexao
    from nexus.torres.comando import contratos_ia as CI
    monkeypatch.setattr(conexao, "base", lambda: "b")
    monkeypatch.setattr(conexao, "sessao", lambda: "s")
    for nome, pode in (("Supervisor de Contrato", True), ("Performance", False)):
        monkeypatch.setattr(ST, "setor_da_pessoa", lambda *a, nome=nome: {"nome": nome})
        with app.test_request_context():
            from flask import session
            session["usuario"] = {"email": "alguem@gridco.com.br"}
            assert CI.pode_o_chat() is pode


def test_a_caixa_vem_com_o_contrato_escolhido_e_a_troca(logado, rotas):
    h = logado.get("/t/comando/contratos/ia?cliente=Solar%20Alfa").get_data(as_text=True)
    assert 'data-ia-url="/t/comando/contratos/ia/c/Solar%20Alfa/perguntar"' in h
    assert '<option value="Solar Alfa" selected>' in h and "sobre o contrato da Solar Alfa" in h
    assert "/t/comando/contratos/Solar%20Alfa/contrato.md?baixar=1" in h
    assert "Qual o prazo de atendimento da corretiva emergencial?" in h
    t = logado.get("/t/comando/contratos/ia?cliente=nada").get_data(as_text=True)
    assert '<option value="todos" selected>' in t and "Quais contratos estão vencidos" in t


def test_a_pergunta_vai_com_o_markdown_sem_nomes_e_as_instrucoes_dos_contratos(logado, rotas, monkeypatch):
    from nexus.comando import ia as IA
    from nexus.torres import comando as TC
    visto = {}

    def falso(cfg, m, dossie, pergunta, historico=None, setores=None, meu_setor="", instrucoes="", pensar=True):
        visto.update(dossie=dossie, instrucoes=instrucoes, pensar=pensar, pergunta=pergunta, modelo=m.id)
        return {"id": m.id, "ok": True, "texto": "Em até 4 h (Anexo III, item 3.2, p. 41).", "acoes": []}
    monkeypatch.setattr(IA, "responder", falso)
    monkeypatch.setattr(IA, "chave", lambda cfg, prov: "k" if prov == "anthropic" else "")
    monkeypatch.setattr(IA, "pago_liberado", lambda cfg: True)
    monkeypatch.setattr(IA, "registrar", lambda *a, **k: None)
    monkeypatch.setattr(TC, "_ia_setores", lambda: [])
    j = logado.post("/t/comando/contratos/ia/c/todos/perguntar",
                    json={"pergunta": "Qual o SLA da Solar Alfa?", "modelos": ["haiku", "nemotron"], "modo": "busca"}).get_json()
    assert j["ok"] and j["cliente"] == "Solar Alfa"                        # a pergunta que cita um cliente vai ao contrato dele
    assert visto["dossie"].startswith("# Contrato: Solar Alfa") and "Gestora Fictícia" not in visto["dossie"]
    assert visto["instrucoes"] is DC.INSTRUCOES and visto["pensar"] is False
    assert len(j["respostas"]) == 1 and visto["modelo"] == "haiku"          # a IA grátis pedida não é chamada
    j = logado.post("/t/comando/contratos/ia/c/todos/perguntar",
                    json={"pergunta": "Quais contratos vencem em 2026?", "modelos": ["haiku"]}).get_json()
    assert j["cliente"] == "todos" and visto["dossie"].startswith("# Carteira de contratos")
    assert logado.post("/t/comando/contratos/ia/c/Solar%20Alfa/perguntar", json={"modelos": ["haiku"]}).status_code == 400


def test_a_acao_vira_demanda_sem_usina_nem_os(logado, rotas, monkeypatch):
    from nexus.comando import demandas as DM
    pedido = {}
    monkeypatch.setattr(DM, "abrir", lambda form, arq, usuario: pedido.update(form) or {"demanda_id": "d9"})
    j = logado.post("/t/comando/contratos/ia/c/Solar%20Alfa/demanda",
                    json={"para_hmac": "h1", "para_setor_id": "6", "tema_id": "t1", "titulo": "Enviar o relatório",
                          "descricao": "cl. 7.5", "os": "123", "usinas": "7", "novo_id": "d00000000041"}).get_json()
    assert j["ok"] and j["demanda_id"] == "d9"
    assert pedido["os"] == "" and pedido["usinas"] == []


def test_a_pagina_mostra_o_robo_so_para_quem_pode(logado, rotas, monkeypatch):
    from nexus.torres.comando import contratos_tela as CT
    monkeypatch.setattr(CT, "_pasta_contratos", lambda: __import__("pathlib").Path(__file__).parent)
    from nexus.contratos import controle as K
    monkeypatch.setattr(K, "ARQUIVO", __import__("pathlib").Path(__file__).name)
    h = logado.get("/t/comando/contratos").get_data(as_text=True)
    assert "data-cia-abrir" in h and "Pergunte sobre o contrato" in h and "contratos-ia.js" in h
    monkeypatch.setattr(rotas, "pode_o_chat", lambda: False)
    assert "data-cia-abrir" not in logado.get("/t/comando/contratos").get_data(as_text=True)


def test_contrato_nunca_vai_a_uma_ia_gratis(logado, rotas, monkeypatch):
    """Sem o Claude, ou com o teto do mês atingido, a pergunta é recusada com o motivo: nada cai no Nemotron."""
    from nexus.comando import ia as IA
    chamou = []
    monkeypatch.setattr(IA, "responder", lambda *a, **k: chamou.append(a) or {"ok": True, "texto": "x"})
    monkeypatch.setattr(IA, "chave", lambda cfg, prov: "k" if prov == "openrouter" else "")
    r = logado.post("/t/comando/contratos/ia/c/Solar%20Alfa/perguntar", json={"pergunta": "Qual o SLA?", "modelos": ["nemotron"]})
    assert r.status_code == 503 and "só o Claude" in r.get_json()["erro"] and not chamou
    monkeypatch.setattr(IA, "chave", lambda cfg, prov: "k")
    monkeypatch.setattr(IA, "pago_liberado", lambda cfg: False)
    r = logado.post("/t/comando/contratos/ia/c/Solar%20Alfa/perguntar", json={"pergunta": "Qual o SLA?", "modelos": ["haiku"]})
    assert r.status_code == 429 and "teto do mês" in r.get_json()["erro"] and not chamou
    h = logado.get("/t/comando/contratos/ia?cliente=Solar%20Alfa").get_data(as_text=True)
    assert 'value="haiku"' in h and 'value="nemotron"' not in h            # a caixa só oferece o Claude
