"""A montagem do mês pela conta do relatório, com as paradas e o SLA (28/11/2026; `nexus/comando/relatorio_kpi.py`).
Usinas, clientes e números de mentira."""
from datetime import date, datetime

import pytest

from nexus.comando import kpi_mes as KM
from nexus.comando import relatorio_kpi as RK

AGORA = datetime(2026, 3, 31, 12, 0)
UID = {"Usina Alfa": 1, "Alfa velha": 1, "Usina Beta": 2}
CLI = {1: ("athon", "Athon", "Usina Alfa"), 2: ("thopen", "Thopen", "Usina Beta")}


def _uid(nome):
    return UID.get(str(nome or ""))


def _cli(uid):
    return CLI.get(uid, ("", "", ""))


def _aba(n=30, ger_kwh=1000.0, ipoa=5.0, mes=3):
    return [{"Data": {"$dt": f"2026-{mes:02d}-{d:02d}"}, "Inversor 1": ger_kwh, "IPOA (kWh/m²)": ipoa, "GHI (kWh/m²)": ipoa * 0.9}
            for d in range(1, n + 1)]


def _tk(usina, eq, ini, fim, cls="Queda de energia", resp=None, os_="100"):
    return {"Usina": usina, "Equipamento": eq, "Classificação": cls, "Responsabilidade da Grid Co.?": resp,
            "Início da ocorrência": ini, "Fim da ocorrência": fim, "OS": os_}


# os dois clientes de mentira com prazo de 6 h (sem prazo cadastrado, desde 14/12/2026, tudo expurga sem alarme)
PRAZOS_6H = [dict(zip(RK.CAB_PRAZO, l)) for l in RK.linhas_prazo(
    {"athon": {"niveis": [[0, 6]], "janela": [6, 18]}, "thopen": {"niveis": [[0, 6]], "janela": [6, 18]}}, 1, 20261128)]


def _fontes(**kw):
    F = {"abas": {"Usina Alfa": _aba()}, "equipamentos": [{"Usina": "Usina Alfa", "Equipamento": "UFV", "Potência (kWp)": 250},
                                                       {"Usina": "Usina Alfa", "Equipamento": "Inversor 1.1", "Potência (kWp)": 50}],
         "info_mensal": [], "info_geral": [], "tickets": [], "tickets_lim": [], "cos": [], "prazos": PRAZOS_6H,
         "validacoes": []}
    F.update(kw)
    return F


def test_parada_no_prazo_e_fora_do_prazo_saem_e_a_que_passou_vai_para_analise():
    F = _fontes(tickets=[_tk("Usina Alfa", "UFV", "2026-03-02 08:00", "2026-03-02 12:00"),          # 4 h: no prazo (6 h)
                         _tk("Usina Alfa", "UFV", "2026-03-03 08:00", "2026-03-03 17:00")])         # 9 h: fora, alarme
    out = RK.montar(F, AGORA, _uid, _cli)
    l = next(x for x in out["linhas"] if x["data_id_mes"] == 20260301)
    base = 30 * 12                                    # até ontem (30/03)
    assert l["disp_pct"] == pytest.approx(round((1 - 13 / base) * 100, 2))
    assert l["disp_exp_pct"] == 100.0                 # o padrão é expurgar: nada marcado como culpa da Grid
    assert l["fonte"] == RK.FONTE_KPI and l["pr_pct"] == pytest.approx(80.0)
    assert [p["situacao"] for p in out["paradas"]] == ["no_prazo", "fora"]
    assert out["rel"]["em_analise"] == 1


def test_a_concessionaria_sai_sempre_e_a_comunicacao_nao_e_parada():
    F = _fontes(tickets=[_tk("Usina Alfa", "UFV", "2026-03-02 06:00", "2026-03-04 18:00", cls="Falta de energia"),
                         _tk("Usina Alfa", "UFV", "2026-03-05 06:00", "2026-03-05 18:00", cls="Falha de Comunicação")])
    out = RK.montar(F, AGORA, _uid, _cli)
    assert [p["situacao"] for p in out["paradas"]] == ["rede"]
    l = next(x for x in out["linhas"] if x["data_id_mes"] == 20260301)
    assert l["disp_pct"] == 100.0 and l["disp_exp_pct"] == 100.0
    assert l["pr_exp_pct"] > l["pr_pct"]              # a energia da rede volta no PR expurgado


def test_a_decisao_da_planilha_vale_e_a_da_tela_vence():
    t = _tk("Usina Alfa", "UFV", "2026-03-03 08:00", "2026-03-03 17:00", resp="Não")
    out = RK.montar(_fontes(tickets=[t]), AGORA, _uid, _cli)
    p = out["paradas"][0]
    assert p["decisao"] == "nao" and p["decisao_origem"] == "planilha de tickets" and not p["em_analise"]
    val = [{"parada_id": p["parada_id"], "decisao": "sim", "causa": "grid", "origem": "tela", "decidido_em": "2026-03-31T10:00"}]
    out2 = RK.montar(_fontes(tickets=[t], validacoes=val), AGORA, _uid, _cli)
    l = next(x for x in out2["linhas"] if x["data_id_mes"] == 20260301)
    assert out2["paradas"][0]["decisao"] == "sim"
    assert l["disp_exp_pct"] == pytest.approx(round((1 - 9 / 360) * 100, 2))


def test_o_prazo_do_contrato_vem_do_banco_e_sem_ele_tudo_expurga_sem_alarme():
    t = _tk("Usina Alfa", "UFV", "2026-03-03 08:00", "2026-03-03 12:00")               # 4 h
    p0 = RK.montar(_fontes(tickets=[t], prazos=[]), AGORA, _uid, _cli)["paradas"][0]
    assert p0["situacao"] == "sem_prazo" and not p0["em_analise"] and p0["regra_padrao"]
    prazos = [dict(zip(RK.CAB_PRAZO, l)) for l in RK.linhas_prazo({"athon": {"niveis": [[0, 2]], "janela": [6, 18]}}, 1, 20261128)]
    p = RK.montar(_fontes(tickets=[t], prazos=prazos), AGORA, _uid, _cli)["paradas"][0]
    assert p["situacao"] == "fora" and p["prazo_h"] == 2 and not p["regra_padrao"]


def test_o_peso_e_o_do_equipamento_e_sem_potencia_a_parada_fica_fora_da_conta():
    F = _fontes(tickets=[_tk("Usina Alfa", "Inversor 1.1", "2026-03-03 06:00", "2026-03-03 18:00"),
                         _tk("Usina Alfa", "Inversor 9.9", "2026-03-04 06:00", "2026-03-04 18:00")])
    out = RK.montar(F, AGORA, _uid, _cli)
    assert out["paradas"][0]["peso"] == pytest.approx(0.2) and out["paradas"][1]["peso"] is None
    assert out["rel"]["paradas_sem_potencia"] == 1
    l = next(x for x in out["linhas"] if x["data_id_mes"] == 20260301)
    assert l["disp_pct"] == pytest.approx(round((1 - 12 * 0.2 / 360) * 100, 2))


def test_a_parada_aberta_da_planilha_para_de_contar_quando_o_cos_assume():
    F = _fontes(abas={"Usina Alfa": _aba(30, mes=10)}, tickets=[_tk("Usina Alfa", "UFV", "2026-09-29 06:00", None)])
    out = RK.montar(F, datetime(2026, 10, 31, 12), _uid, _cli)
    out_l = {x["data_id_mes"]: x for x in out["linhas"]}
    assert out["paradas"][0]["situacao"] == "aberta"
    assert out_l[20261001]["disp_pct"] == 100.0       # outubro é do COS


def test_duas_abas_da_mesma_usina_contam_o_dia_uma_vez():
    vazia = [{"Data": {"$dt": f"2026-03-{d:02d}"}, "Inversor 1": 0, "IPOA (kWh/m²)": None, "GHI (kWh/m²)": None}
             for d in range(1, 31)]
    out = RK.montar(_fontes(abas={"Usina Alfa": _aba(), "Alfa velha": vazia}), AGORA, _uid, _cli)
    l = next(x for x in out["linhas"] if x["data_id_mes"] == 20260301)
    assert l["pr_pct"] == pytest.approx(80.0) and l["_conta"]["dias"] == 30


def test_a_thopen_fica_fora_das_linhas_mas_as_paradas_dela_contam():
    F = _fontes(abas={"Usina Alfa": _aba(30, mes=10), "Usina Beta": _aba(30, mes=10)},
                equipamentos=_fontes()["equipamentos"] + [{"Usina": "Usina Beta", "Equipamento": "UFV", "Potência (kWp)": 100}],
                cos=[{"registro": "r1", "geracao_parou": 1, "tipo_falha": "DESLIGAMENTO_USINA", "usina_id": 2, "normalizada": 1,
                      "inicio": "2026-10-10T08:00:00-03:00", "normalizado_em": "2026-10-10T12:00:00-03:00", "os": "9"}])
    out = RK.montar(F, datetime(2026, 10, 31, 12), _uid, _cli)
    assert {l["usina_id"] for l in out["linhas"]} == {1}        # a Thopen tem método próprio no PR: a linha é a de antes
    assert [(p["usina_id"], p["situacao"]) for p in out["paradas"]] == [(2, "no_prazo")]


@pytest.mark.parametrize("codigo,eq", [("SMP100-CABN6", "ug 06"), ("APOL-RDP100-SKID2", "ug 02"),
                                       ("MCB100-INVR2.4", "inversor 2.4"), ("", "ufv"), ("GY-DML100", "ufv")])
def test_o_equipamento_do_cos_pelo_codigo(codigo, eq):
    assert RK.equipamento_do_cos(codigo) == eq


def test_o_cos_da_uma_parada_por_equipamento_e_deixa_a_comunicacao_de_fora():
    cos = [{"registro": "r1", "geracao_parou": 1, "tipo_falha": "DESLIGAMENTO_CABINE", "usina_id": 1, "normalizada": 1,
            "equipamentos_codigos": "A-CABN3;A-CABN5", "inicio": "2026-10-02T08:00:00-03:00",
            "normalizado_em": "2026-10-02T09:00:00-03:00"},
           {"registro": "r2", "geracao_parou": 1, "tipo_falha": "FALHA_COMUNICACAO", "usina_id": 1,
            "inicio": "2026-10-03T08:00:00-03:00"},
           {"registro": "r3", "geracao_parou": 0, "tipo_falha": "DESLIGAMENTO_USINA", "usina_id": 1,
            "inicio": "2026-10-04T08:00:00-03:00"}]
    ps, _rel = RK.paradas_do_cos(cos)
    assert [p["equipamento"] for p in ps] == ["ug 03", "ug 05"]
    assert ps[0]["inicio"] == datetime(2026, 10, 2, 8)


def test_as_linhas_do_relatorio_trocam_as_do_livro_mesmo_no_mes_fechado():
    banco = [{"kpi_id": "1-202603", "data_id_mes": 20260301, "usina_id": 1, "pr_pct": 50, "fonte": "historico bd"}]
    conta = {"linhas": [{"kpi_id": "1-202603", "data_id_mes": 20260301, "usina_id": 1, "usina_ligada_por": RK.LIGADA_POR,
                         "cliente": "Athon", "potencia_kwp": 250, "pr_pct": 80.0, "pr_exp_pct": 81.0, "disp_pct": 99.0,
                         "disp_exp_pct": 100.0, "prod_kwh": 30000, "meta_kwh": "", "mes_fechado": 1,
                         "calculado_em": "x", "fonte": RK.FONTE_KPI}], "rel": {}, "paradas_linhas": []}
    novas, sempre, rel, _c = KM._com_o_relatorio([], "base", None, AGORA, conta)
    todas, congeladas = KM.mesclar(banco, novas, date(2026, 11, 28), (), sempre)
    assert congeladas == 0 and todas[0][KM.CAB.index("pr_pct")] == 80.0 and rel["linhas"] == 1


def test_a_conta_que_recusa_nao_troca_nada():
    novas = [["1-202611", 20261101] + [""] * (len(KM.CAB) - 2)]
    assert KM._com_o_relatorio(novas, "b", None, AGORA, {"recusou": "a fonte não abriu"})[0] == novas


def test_a_linha_da_parada_nao_leva_texto_e_mede_o_que_conta():
    t = _tk("Usina Alfa", "UFV", "2026-03-03 08:00", "2026-03-03 17:00")
    out = RK.montar(_fontes(tickets=[t]), AGORA, _uid, _cli)
    l = dict(zip(RK.CAB_PARADA, RK.linhas_paradas(out["paradas"], _cli, AGORA)[0]))
    assert l["duracao_sol_min"] == 540 and l["prazo_min"] == 360 and l["contra_grid_min"] == 0
    assert l["em_analise"] == 1 and l["situacao"] == "fora" and l["cliente"] == "Athon"


def test_a_decisao_so_com_a_lista_fechada():
    p = {"parada_id": "tk-1", "usina_id": 1, "usina_ligada_por": "x", "data_id_inicio": 20260303}
    l = RK.linha_validacao(p, "nao", "rede", "hmac1", AGORA)
    assert dict(zip(RK.CAB_VALID, l))["decisao"] == "nao"
    with pytest.raises(ValueError):
        RK.linha_validacao(p, "talvez", "rede", "hmac1", AGORA)
    with pytest.raises(ValueError):
        RK.linha_validacao(p, "nao", "texto livre", "hmac1", AGORA)


def test_a_hora_com_fuso_do_servidor_vira_a_de_brasilia_sem_fuso():
    from datetime import timezone
    t = _tk("Usina Alfa", "UFV", "2026-03-03 08:00", None)                              # aberta: conta até agora
    out = RK.montar(_fontes(tickets=[t]), datetime(2026, 3, 31, 15, 0, tzinfo=timezone.utc), _uid, _cli)
    assert out["paradas"][0]["situacao"] == "aberta"
    assert out["paradas"][0]["fim_conta"] == datetime(2026, 3, 31, 12, 0)             # 15:00 UTC = 12:00 em Brasília


def test_a_sinalizacao_do_mes_junta_a_anomalia_e_a_falha_de_coleta():
    from datetime import date as _d
    from nexus.comando import relatorio_kpi as _RK
    from nexus.contratos import indicadores as _I
    assert _RK.sinais(101.0, []) == "anomalia_etm"
    assert _RK.sinais(80.0, [_d(2026, 12, 6)]) == "falha_coleta"
    assert _RK.sinais(101.0, [_d(2026, 12, 6)]) == "anomalia_etm+falha_coleta"
    assert _RK.sinais("", None) == ""
    t = _I.texto_sinal("anomalia_etm+falha_coleta")
    assert "PR acima de 100%" in t and "falha de coleta de dado" in t and t.startswith("sinalizado: ")


# ── a parada digitada duas vezes na planilha (23/12/2026: 49 pares no banco, de 03/2025 a 08/2026) ─────────────────
def test_a_parada_digitada_duas_vezes_conta_uma_e_fica_o_fim_mais_tarde():
    curta = _tk("Usina Alfa", "UFV", "2026-03-02 08:00", "2026-03-02 10:00")
    longa = _tk("Usina Alfa", "UFV", "2026-03-02 08:00", "2026-03-02 12:00")
    base = 30 * 12
    for tickets in ([curta, longa], [longa, curta], [longa, dict(longa)]):
        out = RK.montar(_fontes(tickets=tickets), AGORA, _uid, _cli)
        assert len(out["paradas"]) == 1 and out["paradas"][0]["fim"].hour == 12
        l = next(x for x in out["linhas"] if x["data_id_mes"] == 20260301)
        assert l["disp_pct"] == pytest.approx(round((1 - 4 / base) * 100, 2))      # 4 h, não 6 nem 8
        assert out["rel"]["tickets"]["repetidas"] == 1 and out["rel"]["tickets"]["paradas"] == 1


def test_a_repetida_nao_perde_a_decisao_da_planilha():
    com = _tk("Usina Alfa", "UFV", "2026-03-02 08:00", "2026-03-02 10:00", resp="Não")
    sem = _tk("Usina Alfa", "UFV", "2026-03-02 08:00", "2026-03-02 12:00")
    for tickets in ([com, sem], [sem, com]):
        p, = RK.montar(_fontes(tickets=tickets), AGORA, _uid, _cli)["paradas"]
        assert p["fim"].hour == 12 and p["decisao"] == "nao"


def test_a_repetida_esquecida_sem_fim_cede_para_a_que_tem_fim():
    aberta = _tk("Usina Alfa", "UFV", "2026-03-02 08:00", None)
    fechada = _tk("Usina Alfa", "UFV", "2026-03-02 08:00", "2026-03-02 12:00")
    for tickets in ([aberta, fechada], [fechada, aberta]):
        p, = RK.montar(_fontes(tickets=tickets), AGORA, _uid, _cli)["paradas"]
        assert p["fim"] is not None and p["fim"].hour == 12


def test_outro_equipamento_outra_os_ou_outro_inicio_nao_e_repetida():
    t = [_tk("Usina Alfa", "UFV", "2026-03-02 08:00", "2026-03-02 10:00"),
         _tk("Usina Alfa", "Inversor 1.1", "2026-03-02 08:00", "2026-03-02 10:00"),
         _tk("Usina Alfa", "UFV", "2026-03-02 08:00", "2026-03-02 10:00", os_="101"),
         _tk("Usina Alfa", "UFV", "2026-03-02 14:00", "2026-03-02 15:00")]
    out = RK.montar(_fontes(tickets=t), AGORA, _uid, _cli)
    assert len(out["paradas"]) == 4 and not out["rel"]["tickets"].get("repetidas")
