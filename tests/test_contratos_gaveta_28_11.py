"""A gaveta da aba Indicadores desenhada e o "Pedir a um setor" (28/11/2026; `nexus/contratos/gaveta.py`,
`nexus/torres/comando/indicadores_demanda.py`). Paradas, usinas e pessoas de mentira."""
from datetime import datetime
from types import SimpleNamespace

import pytest

from nexus.contratos import gaveta as GV

AGORA = datetime(2026, 3, 31, 12, 0)


def _p(pid, ini, fim, situacao="fora", classe="queda", decisao="", prazo_fim="", peso=100, os_="", uid=7, e_exp=None,
       e_contra=None):
    return {"parada_id": pid, "usina_id": uid, "inicio": ini, "fim": fim, "aberta": 0 if fim else 1, "classe": classe,
            "situacao": situacao, "decisao": decisao, "prazo_fim": prazo_fim, "peso_pct": peso, "os": os_,
            "equipamento": "ufv", "energia_expurgada_kwh": e_exp, "energia_contra_kwh": e_contra}


LINHAS = [
    _p("a", "2026-03-02T08:00", "2026-03-02T17:00", prazo_fim="2026-03-02T14:00", os_="101", e_exp=500, e_contra=250),
    _p("b", "2026-03-03T08:00", "2026-03-03T10:00", situacao="no_prazo", e_exp=300),
    _p("c", "2026-03-04T06:00", "2026-03-04T18:00", situacao="rede", classe="rede", e_exp=900),
    _p("d", "2026-02-27T08:00", "2026-02-27T10:00"),                                     # outro mês
    _p("e", "2026-03-05T08:00", "2026-03-05T10:00", uid=8),                              # outra usina
]


def test_as_paradas_do_mes_no_eixo_e_a_fora_do_prazo_expurga_inteira():
    # 14/12/2026: o padrão é expurgar; a que passou do prazo é o alarme (validar), não conta contra a Grid
    ps = GV.paradas_do_mes(LINHAS, {7}, "2026-03", AGORA)
    assert [p["id"] for p in ps] == ["a", "b", "c"]
    a = ps[0]
    assert 0 < a["x0"] < a["x1"] < 1 and all(p["xc"] is None for p in ps)
    assert a["os"] == "101" and a["e_kwh"] == 750 and a["e_exp_kwh"] == 750 and a["e_contra_kwh"] == 0
    assert a["contra_min"] == 0 and a["pode_decidir"] and not ps[2]["pode_decidir"]     # a rede não se decide


def test_a_decisao_da_tela_vale_na_hora_na_gaveta():
    ps = GV.paradas_do_mes(LINHAS, {7}, "2026-03", AGORA, {"a": {"decisao": "sim", "origem": "tela"}})
    a = ps[0]
    assert a["decisao"] == "sim" and a["e_contra_kwh"] == 750 and a["e_exp_kwh"] == 0 and a["decisao_origem"] == "tela"
    dias = {d["dia"]: d for d in GV.dias_do_mes(LINHAS, 7, "2026-03", AGORA, {"a": {"decisao": "sim"}})}
    assert dias["2026-03-02"]["pct_exp"] == pytest.approx(25.0)    # a parada inteira, 9 h de 12


def test_o_dia_a_dia_sem_e_com_o_expurgo():
    dias = {d["dia"]: d for d in GV.dias_do_mes(LINHAS, 7, "2026-03", AGORA)}
    assert len(dias) == 30                                         # até ontem (30/03)
    assert dias["2026-03-02"]["pct"] == pytest.approx(25.0)        # 9 h de 12
    assert dias["2026-03-02"]["pct_exp"] == 100.0                  # passou do prazo, sem decisão: expurga
    assert dias["2026-03-03"]["pct_exp"] == 100.0                  # no prazo: sai
    assert dias["2026-03-04"]["pct"] == 100.0                      # a rede não entra nem na sem expurgo
    assert dias["2026-03-10"]["pct"] == 100.0


def test_a_decisao_nao_tira_a_parada_e_a_sim_conta_inteira():
    nao = [dict(LINHAS[0], decisao="nao")]
    sim = [dict(LINHAS[0], decisao="sim")]
    assert {d["dia"]: d for d in GV.dias_do_mes(nao, 7, "2026-03", AGORA)}["2026-03-02"]["pct_exp"] == 100.0
    assert {d["dia"]: d for d in GV.dias_do_mes(sim, 7, "2026-03", AGORA)}["2026-03-02"]["pct_exp"] == pytest.approx(25.0)


def test_a_cascata_do_pr_em_dois_degraus():
    ps = GV.paradas_do_mes(LINHAS, {7}, "2026-03", AGORA)
    # PR 80% com 40.000 kWh: 1 ponto = 500 kWh. O livro (84%) foi gravado com a regra antiga: o retrato tirou 1.700 kWh
    # (3,4 pontos), e o resto, 0,6, é a limitação imposta
    c = GV.cascata(80.0, 84.0, 40000, ps)
    perdas = {i["rot"]: i["pts"] for i in c["perdas"]}
    assert perdas["Queda de energia (concessionária)"] == pytest.approx(1.8)
    assert perdas["Desligamentos (UFV, cabines, inversores)"] == pytest.approx(2.1)       # 750 + 300 kWh
    assert c["pr_sp"] == pytest.approx(83.9) and "String e tracker" in c["perdas_nota"]
    rot = {i["rot"]: i["pts"] for i in c["itens"]}
    assert rot["Falta de energia da concessionária"] == pytest.approx(1.8)
    assert rot["Religadas no prazo do contrato"] == pytest.approx(0.6)
    assert rot["Passaram do prazo: expurgadas até a validação"] == pytest.approx(1.5)
    assert rot["Limitação imposta pela distribuidora"] == pytest.approx(0.6)
    assert c["contra_pts"] == 0 and c["pr_exp"] == pytest.approx(84.5) and c["pr_exp_livro"] == 84.0


def test_a_cascata_com_a_parada_marcada_como_culpa_da_grid():
    ps = GV.paradas_do_mes(LINHAS, {7}, "2026-03", AGORA, {"a": {"decisao": "sim"}})
    c = GV.cascata(80.0, 84.0, 40000, ps)
    assert c["contra_pts"] == pytest.approx(1.5) and c["pr_exp"] == pytest.approx(83.0)
    assert "Passaram do prazo: expurgadas até a validação" not in {i["rot"] for i in c["itens"]}


def test_sem_a_energia_das_paradas_nao_ha_cascata():
    sem = [dict(p, energia_expurgada_kwh=None, energia_contra_kwh=None) for p in LINHAS]
    assert GV.cascata(80.0, 84.0, 40000, GV.paradas_do_mes(sem, {7}, "2026-03", AGORA)) is None
    assert GV.cascata(None, 84.0, 40000, []) is None


# ── o "Pedir a um setor" ────────────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def pedido(cliente, monkeypatch):
    from nexus.campo import visao
    from nexus.comando import demandas as D
    from nexus.torres import comando as TC
    monkeypatch.setattr(D, "faltam_chaves", lambda: [])
    monkeypatch.setattr(TC, "_meu_hmac", lambda: "eu")
    monkeypatch.setattr(D, "temas", lambda *a, **k: [
        {"tema_id": "m1", "setor_id": 2, "area": "", "nome": "Análise de geração e PR", "prazo_dias_uteis": 3},
        {"tema_id": "m2", "setor_id": 6, "area": "", "nome": "Informação de campo", "prazo_dias_uteis": 1},
        {"tema_id": "m3", "setor_id": 2, "area": "Chamados", "nome": "Cobrança ao fabricante", "prazo_dias_uteis": 2}])
    monkeypatch.setattr(D, "pessoas_com_setor", lambda: [
        {"hmac": "eu", "nome": "Quem Pede", "setor_id": 2, "setor_nome": "Performance"},
        {"hmac": "h1", "nome": "Pessoa Um", "setor_id": 2, "setor_nome": "Performance"},
        {"hmac": "h2", "nome": "Supervisora Teste", "setor_id": 6, "setor_nome": "Supervisão Campo"}])
    monkeypatch.setattr(D, "os_das_usinas", lambda uids: [{"os": 101, "usina_id": 7, "tipo": "Religamento", "status": "Em processo"}])
    base = SimpleNamespace(por_id={7: {"nome": "Usina Sete"}})
    monkeypatch.setattr(visao, "_Base", lambda: base)
    monkeypatch.setattr(visao, "_livro", lambda livro, aba=None: LINHAS)
    monkeypatch.setattr(visao, "_agora", lambda: AGORA)
    from nexus.torres.comando import demandas_tela as DT
    monkeypatch.setattr(DT, "_supervisor_da_usina", lambda b, uid: "Supervisora")
    from test_contratos_editavel_18_11 import _como
    return _como(cliente, "perf@gridco.com.br")


def test_o_pedido_do_pr_sugere_a_performance_e_traz_as_os_da_usina(pedido):
    j = pedido.get("/t/comando/contratos/demanda.json",
                   query_string={"cliente": "Solar Alfa", "uid": "7", "linha": "pr_exp", "mes": "2026-03"}).get_json()
    assert j["sugestao"] == {"setor": "2", "tema_id": "m1", "pessoa": ""}
    assert j["usina"] == [7, "Usina Sete"] and j["oss"][0]["os"] == "101"
    assert j["os_sugerida"] == "101"                               # a parada do mês que passou do prazo, ainda aberta
    assert "?contrato=Solar%20Alfa" in j["acao"] and j["volta"].endswith("#/c/Solar%20Alfa/indicadores")
    assert {s["valor"] for s in j["setores"]} == {"2", "6", "2:Chamados"}
    assert [p["hmac"] for p in j["pessoas"]] == ["h1", "h2"]        # quem pede não recebe


def test_o_pedido_da_disponibilidade_vai_ao_supervisor_e_o_do_contrato_inteiro_sem_usina(pedido):
    j = pedido.get("/t/comando/contratos/demanda.json",
                   query_string={"cliente": "Solar Alfa", "uid": "7", "linha": "disp_exp", "mes": "2026-03"}).get_json()
    assert j["sugestao"] == {"setor": "6", "tema_id": "m2", "pessoa": "Supervisora"}
    t = pedido.get("/t/comando/contratos/demanda.json",
                   query_string={"cliente": "Solar Alfa", "uid": "t", "linha": "pr", "mes": "acum"}).get_json()
    assert t["usina"] is None and t["oss"] == []
    assert pedido.get("/t/comando/contratos/demanda.json",
                      query_string={"cliente": "Solar Alfa", "uid": "7", "linha": "nada", "mes": "2026-03"}).status_code == 404


def test_a_nova_demanda_da_gaveta_volta_a_aba_do_contrato(pedido, monkeypatch):
    from nexus.comando import demandas as D
    from nexus.torres import comando as TC
    monkeypatch.setattr(D, "abrir", lambda form, arquivos, usuario: {"demanda_id": "d1"})
    with pedido.session_transaction() as s:
        s[TC._CODIGO] = "cod"
    r = pedido.post("/t/comando/caixa-de-entrada/demandas/nova?contrato=Solar%20Alfa",
                    data={"codigo": "cod", "para_hmac": "h1", "para_setor_id": "2", "tema_id": "m1", "titulo": "t",
                          "descricao": "d", "novo_id": "d00000000031"}, content_type="multipart/form-data")
    loc = r.headers["Location"]
    assert r.status_code == 303 and "/t/comando/contratos?ok=Demanda+enviada" in loc
    assert loc.endswith("#/c/Solar%20Alfa/indicadores")
    # a recusa do servidor (a OS de outra usina, o tema de outro setor...) volta com o motivo
    monkeypatch.setattr(D, "abrir", lambda *a: (_ for _ in ()).throw(D.Recusada("A OS 5 não é de nenhuma das usinas escolhidas")))
    r = pedido.post("/t/comando/caixa-de-entrada/demandas/nova?contrato=Solar%20Alfa",
                    data={"codigo": "cod", "novo_id": "d00000000032"}, content_type="multipart/form-data")
    assert "erro=A+OS+5" in r.headers["Location"]


def test_a_parada_que_atravessa_meses_leva_so_a_energia_do_mes():
    # de 30/03 a 01/04: 3 dias de sol, 2 em março e 1 em abril
    longa = [_p("l", "2026-03-30T06:00", "2026-04-01T18:00", decisao="sim", e_exp=0, e_contra=3600)]
    mar = GV.paradas_do_mes(longa, {7}, "2026-03", datetime(2026, 4, 30, 12))[0]
    abr = GV.paradas_do_mes(longa, {7}, "2026-04", datetime(2026, 4, 30, 12))[0]
    assert mar["e_contra_kwh"] == pytest.approx(2400) and abr["e_contra_kwh"] == pytest.approx(1200)
