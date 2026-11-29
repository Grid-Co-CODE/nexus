"""A conta do relatório mensal de performance e o SLA de religamento (28/11/2026; `nexus/comando/relatorio_conta.py`).
Números de mentira, feitos para a conta fechar de cabeça."""
from datetime import date, datetime

import pytest

from nexus.comando import relatorio_conta as C


def _dias(n, ger=1.0, ipoa=5.0, ghi=4.5, temp=None, ano=2026, mes=3):
    return [{"d": date(ano, mes, i + 1), "ger": ger, "ipoa": ipoa, "ghi": ghi, "temp": temp} for i in range(n)]


# ── o PR do gerador ────────────────────────────────────────────────────────────────────────────────────────────────
def test_pr_com_a_irradiacao_medida():
    # 1 MWh por dia, 5 kWh/m² medidos, 0,25 MWp: PR = 1 / (5 × 0,25) = 80%
    r = C.pr_do_mes(_dias(10), 0.25, None, 31)
    assert r["pr"] == pytest.approx(0.8)
    assert r["origem"]["medido"] == 10


def test_dia_sem_ipoa_valida_usa_o_ghi_e_depois_o_previsto():
    dias = _dias(2, ipoa=None, ghi=4.0) + [{"d": date(2026, 3, 3), "ger": 1.0, "ipoa": None, "ghi": None, "temp": None}]
    r = C.pr_do_mes(dias, 0.25, 155.0, 31)          # previsto de 155 no mês = 5 por dia
    assert r["origem"] == {"medido": 0, "ghi": 2, "previsto": 1, None: 0}
    assert r["pr"] == pytest.approx(3.0 / ((4.0 + 4.0 + 5.0) * 0.25))


def test_dia_sem_irradiacao_nenhuma_sai_do_denominador_mas_a_geracao_fica():
    dias = _dias(2) + [{"d": date(2026, 3, 3), "ger": 1.0, "ipoa": None, "ghi": None, "temp": None}]
    r = C.pr_do_mes(dias, 0.25, None, 31)
    assert r["origem"][None] == 1
    assert r["pr"] == pytest.approx(3.0 / (10.0 * 0.25))


def test_ipoa_muito_abaixo_do_ghi_nao_vale():
    assert not C.ipoa_ok_dia(2.0, 5.0)              # menos da metade do GHI
    assert C.ipoa_ok_dia(5.5, 5.0)


def test_o_fator_de_temperatura_so_com_o_coeficiente():
    com = C.pr_do_mes(_dias(5, temp=45.0), 0.25, None, 31, coef=-0.004)
    sem = C.pr_do_mes(_dias(5, temp=45.0), 0.25, None, 31)
    assert com["pr"] == pytest.approx(0.8 / (1 - 0.004 * 20))
    assert sem["pr"] == pytest.approx(0.8)


# ── o tempo do prazo ───────────────────────────────────────────────────────────────────────────────────────────────
def test_o_prazo_conta_so_na_janela_do_contrato():
    # quinta 17:00, 6 h na janela 06-18: 1 h na quinta e 5 h na sexta, vence sexta 11:00
    assert C.fim_do_prazo(datetime(2026, 3, 5, 17), 6, (6, 18)) == datetime(2026, 3, 6, 11)
    # só dia útil, 07-17: sexta 16:00 + 6 h = 1 h na sexta e 5 h na segunda, vence segunda 12:00
    assert C.fim_do_prazo(datetime(2026, 3, 6, 16), 6, (7, 17), uteis=True) == datetime(2026, 3, 9, 12)
    assert C.fim_do_prazo(datetime(2026, 3, 6, 16), 12, "24h") == datetime(2026, 3, 7, 4)


def test_horas_na_janela_e_por_dia():
    a, b = datetime(2026, 3, 5, 17), datetime(2026, 3, 6, 8)
    assert C.horas_na_janela(a, b) == pytest.approx(3.0)
    assert C.horas_sol_por_dia(a, b, datetime(2026, 3, 1), datetime(2026, 4, 1)) == {date(2026, 3, 5): 1.0,
                                                                                      date(2026, 3, 6): 2.0}


def test_o_nivel_pelo_peso_e_o_fim_de_semana():
    rg = {"niveis": [[0.2, 2], [0, 6]], "fds": 4}
    assert C.prazo(rg, 1.0, datetime(2026, 3, 4, 9)) == 2           # quarta, usina inteira
    assert C.prazo(rg, 1.0, datetime(2026, 3, 7, 9)) == 4           # sábado
    assert C.prazo(rg, 0.1, datetime(2026, 3, 7, 9)) == 6           # um inversor


def test_sem_regra_vale_o_padrao_de_6_horas_e_a_regra_da_usina_vence():
    regras = {"2c": {"niveis": [[0.3, 6], [0, 24]]}, "2c|araputanga": {"niveis": [[0.25, 4], [0, 24]]}}
    assert C.regra_do_cliente(regras, "Renogrid")["niveis"] == [[0.0, 6.0]]
    assert C.regra_do_cliente(regras, "2C", "Araputanga")["niveis"][0] == [0.25, 4]
    assert C.regra_do_cliente(regras, "2C", "Ipixuna do Pará")["niveis"][0] == [0.3, 6]


# ── a classificação ────────────────────────────────────────────────────────────────────────────────────────────────
RG6 = {"niveis": [[0, 6]], "janela": [6, 18]}
AGORA = datetime(2026, 3, 31, 23)


def test_rede_sai_sempre():
    c = C.classificar(datetime(2026, 3, 2, 8), datetime(2026, 3, 4, 8), 1.0, True, RG6, AGORA)
    assert c["situacao"] == "rede" and c["corte"] is None and not c["em_analise"]


def test_dentro_do_prazo_sai_inteira():
    c = C.classificar(datetime(2026, 3, 2, 8), datetime(2026, 3, 2, 13), 1.0, False, RG6, AGORA)
    assert c["situacao"] == "no_prazo" and c["corte"] is None and not c["em_analise"]


def test_fora_do_prazo_conta_so_o_que_passou_e_vai_para_analise():
    c = C.classificar(datetime(2026, 3, 2, 8), datetime(2026, 3, 2, 17), 1.0, False, RG6, AGORA)
    assert c["situacao"] == "fora" and c["em_analise"]
    assert c["corte"] == datetime(2026, 3, 2, 14)


def test_sem_fim_e_aberta_e_vai_para_analise():
    c = C.classificar(datetime(2026, 3, 2, 8), None, 1.0, False, RG6, AGORA)
    assert c["situacao"] == "aberta" and c["em_analise"]


@pytest.mark.parametrize("decisao,corte", [("nao", None), ("sim", datetime(2026, 3, 2, 8)),
                                            ("parcial", datetime(2026, 3, 2, 14))])
def test_a_validacao_decide_e_sai_da_analise(decisao, corte):
    c = C.classificar(datetime(2026, 3, 2, 8), datetime(2026, 3, 2, 17), 1.0, False, RG6, AGORA, decisao)
    assert c["corte"] == corte and not c["em_analise"]


# ── o mês ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def _parada(a, b, peso=1.0, pot=250.0, rede=False, decisao=None):
    p = {"inicio": a, "fim": b, "peso": peso, "pot_kwp": pot, "rede": rede}
    p.update(corte=C.classificar(a, b, peso, rede, RG6, AGORA, decisao)["corte"])
    return p


def test_o_mes_disponibilidade_e_pr_com_e_sem_o_expurgo():
    dias = _dias(31)                                # 1 MWh e 5 kWh/m² por dia, 250 kWp: PR 80%
    paradas = [
        _parada(datetime(2026, 3, 2, 8), datetime(2026, 3, 2, 17)),            # 9 h, fora: 3 h contam (14 às 17)
        _parada(datetime(2026, 3, 3, 8), datetime(2026, 3, 3, 10)),            # 2 h, no prazo: sai
        _parada(datetime(2026, 3, 4, 6), datetime(2026, 3, 4, 18), rede=True),  # 12 h de rede: nem na da UFV
    ]
    m = C.mes_da_usina(dias, paradas, [], 250.0, None, 2026, 3, date(2026, 3, 31))
    base = 31 * 12
    assert m["disp_pct"] == pytest.approx((1 - 11 / base) * 100)
    assert m["disp_exp_pct"] == pytest.approx((1 - 3 / base) * 100)
    assert m["pr_pct"] == pytest.approx(80.0)
    # a energia que sai: (6 + 2 + 12) h ÷ 12 × 5 × 0,25 MWp
    e = (6 + 2 + 12) / 12 * 5 * 0.25
    assert m["pr_exp_pct"] == pytest.approx((31 + e) / (31 * 5 * 0.25) * 100)
    # a energia de cada parada fica nela (a cascata da gaveta): a que saiu e a que ficou contra a Grid
    assert paradas[0]["e_exp_mwh"] == pytest.approx(6 / 12 * 5 * 0.25)
    assert paradas[0]["e_contra_mwh"] == pytest.approx(3 / 12 * 5 * 0.25)
    assert paradas[2]["e_contra_mwh"] == 0.0


def test_o_mes_em_curso_usa_os_dias_ate_ontem():
    m = C.mes_da_usina(_dias(10), [_parada(datetime(2026, 3, 2, 6), datetime(2026, 3, 2, 18), decisao="sim")], [],
                       250.0, None, 2026, 3, date(2026, 3, 10))
    assert m["base_h"] == 120
    assert m["disp_exp_pct"] == pytest.approx(90.0)


def test_a_limitacao_da_distribuidora_volta_no_pr_expurgado():
    lim = [{"inicio": datetime(2026, 3, 2, 6), "fim": datetime(2026, 3, 2, 18), "kw": 100.0, "lim": 0.4}]
    m = C.mes_da_usina(_dias(31), [], lim, 250.0, None, 2026, 3, date(2026, 3, 31))
    e = 12 * 100 / 1000 * 0.6
    assert m["pr_exp_pct"] - m["pr_pct"] == pytest.approx(e / (31 * 5 * 0.25) * 100)
