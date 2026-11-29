"""Comando › Contratos › Em análise (28/11/2026; `nexus/torres/comando/paradas_tela.py`): a lista das paradas que
passaram do prazo e a decisão. Nada de banco: as fontes e a gravação são trocadas."""
import pytest

from test_contratos_editavel_18_11 import _como

PARADAS = [
    {"parada_id": "cos-r1-ufv", "fonte": "cos", "registro_cos": "r1", "usina_id": 7, "usina_ligada_por": "COS", "cliente": "Athon",
     "equipamento": "ufv", "os": "17503", "classe": "queda", "data_id_inicio": 20261026, "inicio": "2026-10-26T08:40",
     "fim": "2026-10-26T17:06", "aberta": 0, "peso_pct": 100, "duracao_sol_min": 506, "prazo_min": 360,
     "prazo_fim": "2026-10-26T14:40", "situacao": "fora", "contra_grid_min": 146, "em_analise": 1, "decisao": "",
     "decisao_origem": "", "regra_padrao": 0},
    {"parada_id": "tk-1", "fonte": "tickets", "registro_cos": "", "usina_id": 8, "usina_ligada_por": "Tickets", "cliente": "Axis",
     "equipamento": "inversor 2.1", "os": "", "classe": "equipamento", "data_id_inicio": 20260305, "inicio": "2026-03-05T09:00",
     "fim": "", "aberta": 1, "peso_pct": 10, "duracao_sol_min": 900, "prazo_min": 360, "prazo_fim": "", "situacao": "aberta",
     "contra_grid_min": 54, "em_analise": 1, "decisao": "", "decisao_origem": "", "regra_padrao": 1},
    {"parada_id": "tk-2", "fonte": "tickets", "usina_id": 8, "cliente": "Axis", "situacao": "no_prazo", "data_id_inicio": 20260306},
]


@pytest.fixture
def fontes(monkeypatch):
    from nexus.torres.comando import paradas_tela as PT
    monkeypatch.setattr(PT, "_fontes", lambda: {"paradas": PARADAS, "nomes": {7: "Usina Sete", 8: "Usina Oito"},
                                               "relatos": {"r1": {"falha": "Desligamento usina", "protecoes": "27",
                                                                  "relato": "Voltou com a equipe no local."}},
                                               "tickets": {"tk-1": {"falha": "Equipamento", "relato": "INVERSOR EM FALHA"}}})
    monkeypatch.setattr(PT, "_decisoes_de_agora", lambda: {})
    return PT


def test_a_lista_traz_so_o_que_passou_do_prazo_com_o_que_aconteceu(cliente, fontes, monkeypatch):
    monkeypatch.setattr(fontes, "_pode_decidir", lambda: False)
    d = _como(cliente, "alguem@gridco.com.br").get("/t/comando/contratos/paradas.json").get_json()
    assert d["ok"] and [x["id"] for x in d["itens"]] == ["cos-r1-ufv", "tk-1"]
    x = d["itens"][0]
    assert x["usina"] == "Usina Sete" and x["equipamento"] == "UFV" and x["contra"] == "2 h 26" and x["prazo"] == "6 h 00"
    assert x["falha"] == "Desligamento usina" and x["protecoes"] == "27" and "equipe" in x["relato"]
    assert d["itens"][1]["prazo_padrao"] and d["itens"][1]["relato"] == "INVERSOR EM FALHA"
    assert d["itens"][1]["contra"] == "9 h 00"          # 54 min a 10% da usina: o que passou, sem o peso
    assert d["pode_decidir"] is False and "rede" in d["causas"]
    so_axis = cliente.get("/t/comando/contratos/paradas.json", query_string={"cliente": "Axis"}).get_json()
    assert [x["id"] for x in so_axis["itens"]] == ["tk-1"]


def test_a_decidida_sai_da_lista_e_volta_com_todas(cliente, fontes, monkeypatch):
    monkeypatch.setattr(fontes, "_pode_decidir", lambda: True)
    monkeypatch.setattr(fontes, "_decisoes_de_agora", lambda: {"tk-1": {"decisao": "nao", "causa": "rede", "origem": "tela"}})
    c = _como(cliente, "perf@gridco.com.br")
    assert [x["id"] for x in c.get("/t/comando/contratos/paradas.json").get_json()["itens"]] == ["cos-r1-ufv"]
    todas = c.get("/t/comando/contratos/paradas.json", query_string={"todas": "1"}).get_json()["itens"]
    assert next(x for x in todas if x["id"] == "tk-1")["decisao"] == "nao"


def test_so_quem_pode_decide(cliente, fontes, monkeypatch):
    monkeypatch.setattr(fontes, "_pode_decidir", lambda: False)
    r = _como(cliente, "alguem@gridco.com.br").post("/t/comando/contratos/paradas/decidir",
                                                     json={"ids": ["tk-1"], "decisao": "nao", "causa": "rede"})
    assert r.status_code == 403


def test_a_decisao_grava_uma_linha_por_parada(cliente, fontes, monkeypatch):
    from nexus.comando import relatorio_kpi as RK
    from nexus.dados import conexao
    monkeypatch.setattr(fontes, "_pode_decidir", lambda: True)
    monkeypatch.setattr(conexao, "base", lambda: "banco")
    monkeypatch.setattr(conexao, "sessao", lambda: None)
    gravadas = []
    monkeypatch.setattr(RK, "gravar_decisoes", lambda base, token, sessao, validacoes_novas=(), prazos_novos=(): gravadas.extend(validacoes_novas))
    cliente.application.config["GRIDCO_SQL_TOKEN"] = "x"
    c = _como(cliente, "perf@gridco.com.br")
    r = c.post("/t/comando/contratos/paradas/decidir", json={"ids": ["cos-r1-ufv", "tk-1"], "decisao": "nao", "causa": "rede"})
    assert r.get_json() == {"ok": True, "gravadas": 2}
    linhas = [dict(zip(RK.CAB_VALID, l)) for l in gravadas]
    assert [l["parada_id"] for l in linhas] == ["cos-r1-ufv", "tk-1"] and {l["decisao"] for l in linhas} == {"nao"}
    assert all(l["causa"] == "rede" and l["origem"] == "tela" for l in linhas)
    # a causa fora da lista e a parada que não está no retrato não gravam
    assert c.post("/t/comando/contratos/paradas/decidir", json={"ids": ["tk-1"], "decisao": "nao", "causa": "porque sim"}).status_code == 400
    assert c.post("/t/comando/contratos/paradas/decidir", json={"ids": ["x"], "decisao": "nao", "causa": "rede"}).status_code == 400
    assert len(gravadas) == 2


def test_o_cliente_nao_abre(cliente, fontes):
    with cliente.session_transaction() as s:
        s["logado"], s["via"], s["usuario"] = True, "cliente", {"email": "c@cliente.com"}
    assert cliente.get("/t/comando/contratos/paradas.json").status_code in (302, 403)   # o portão do cliente barra antes


def test_os_prazos_do_banco_em_texto_curto():
    from nexus.torres.comando import paradas_tela as PT
    regras = {"cli a": {"niveis": [[0.3, 6], [0, 24]], "janela": [6, 18], "uteis": False, "tipo": "resposta", "fonte": "p.4",
                        "decisao": ""},
              "cli b": {"niveis": [[0, 12]], "janela": [0, 24], "uteis": False, "fds": None, "tipo": "solução", "fonte": "",
                        "decisao": "decisão da gestão"},
              "cli a|norte": {"niveis": [[0.2, 2], [0, 6]], "janela": [7, 17], "uteis": True, "fds": 4, "tipo": "", "fonte": "",
                              "decisao": ""}}
    out = PT.prazos_para_tela(regras, {"cli a": "Cli A"})
    assert out[0] == {"cliente": "Cli A", "usina": "", "prazo": "acima de 30% da usina: 6 h; o resto: 24 h", "tipo": "resposta",
                      "janela": "06 às 18 h", "fonte": "p.4", "decisao": ""}
    assert out[1]["prazo"] == "acima de 20% da usina: 2 h; o resto: 6 h; no fim de semana, 4 h"
    assert out[1]["usina"] == "Norte" and out[1]["janela"] == "07 às 17 h, só dia útil"
    assert out[2]["janela"] == "24 h corridas" and out[2]["cliente"] == "Cli B" and out[2]["decisao"] == "decisão da gestão"
