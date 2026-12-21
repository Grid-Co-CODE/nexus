# -*- coding: utf-8 -*-
"""Os furos de coleta da analista (R01) calculados pelo Nexus (16/11/2026): o motor (`furos_r01.py`), as validações de todos
(`furos_conf.py`) e as rotas da aba "Furos de coleta". Nada vai à rede: o banco e o COS são dublados.

A prova contra o relatório de verdade (HTML R01 de 16/11 11:13: outubro igual nas 74.927 células, 1.189 coberturas e 186
paradas; novembro igual em coberturas e paradas) está contada no CLAUDE.md da pasta; aqui ficam os casos de referência do
documento da analista (§11) em miniatura, para a regra não escorregar.
"""
import datetime as dt
import io
import json
import os
import re

import pytest

from nexus.performance.coletas import furos_conf as FC
from nexus.performance.coletas import furos_r01 as R

CAB = ["Usina", "Data", "IPOA (kWh/m²)", "IPOA DEF", "GHI (kWh/m²)", "Inversor 1.1", "Inversor 1.2", "Inversor 2.1", "Obs"]
HOJE = dt.date(2026, 11, 9)                     # d-1 = 08/11 (era d-2 até 30/11/2026)
AGORA = dt.datetime(2026, 11, 9, 23, 59)


def linha(dia, ipoa, idef, ghi, a, b, c, usina="U", mes=11):
    return [usina, dt.datetime(2026, mes, dia), ipoa, idef, ghi, a, b, c, "ok"]


def linhas_u():
    return [
        linha(1, 5.0, None, 4.0, 10, 11, 12),
        linha(1, 0, None, 0, 0, 0, 0),                  # a data repetida: vale a 1ª
        linha(2, None, 3.0, None, 0, 11, 12),           # IPOA só no DEF; GHI vazio; 1.1 zerado com os outros gerando
        linha(3, 0, None, 0, 0, 0, 0),                  # usina sem geração no dia: não é furo
        # o dia 4 não tem linha
        linha(5, 5.0, None, 4.0, None, "-", 12),        # vazio e texto contam como vazio
        [None, dt.datetime(2026, 11, 6), 0, 0, 0, 0, 0, 0, "acumulado"],   # linha solta sem Usina: ignorada
        linha(6, 5.0, None, 4.0, 10, 11, 12),
        linha(7, 5.0, None, 4.0, 10, 11, 12),
        linha(8, None, None, 4.0, 10, 11, 12),
        linha(9, 5.0, None, 4.0, 10, 11, 12),           # depois de d-1: não é avaliado
    ]


def info(nome, cod, cliente, desc=None, carteira=None):
    r = [None] * 25
    r[1], r[2], r[3], r[4], r[24] = nome, desc, cod, cliente, carteira
    return r


def gerar(abas, cos=None, congelado=None, infos=None, base=None, hoje=HOJE, agora=AGORA):
    return R.gerar([("BD_Performance", abas)], infos or [info("U", "CLI-U100", "Cliente X")],
                   base or [["U", "CLI-U100", "Cliente X", "SP", "Supervisora", "OPERAÇÃO"]], cos, congelado, hoje, agora)


def cos(**k):
    d = {"OS": "", "Início": "", "Normalização": "", "Cliente": "Cliente X", "Código da usina": "", "Usina": "U", "Falha": "",
         "Equipamentos": "", "Geração parou": "sim"}
    d.update({{"os": "OS", "ini": "Início", "fim": "Normalização", "cliente": "Cliente", "usina": "Usina", "falha": "Falha",
               "eq": "Equipamentos", "parou": "Geração parou", "cod": "Código da usina"}[a]: b for a, b in k.items()})
    return d


def st(res, mes="2026-11", usina="U"):
    p = next(p for p in res["months"][mes]["plants"] if p["usina"] == usina)
    return p, {e["nome"]: e for e in p["eqs"]}


# ── os estados (§3 e §4) ─────────────────────────────────────────────────────────────────────────────────────────
def test_estados_d1_linhas_soltas_e_data_repetida():
    res = gerar([("U", CAB, linhas_u())])
    assert res["months"]["2026-11"]["end"] == 8 and res["stats"]["d1"] == "2026-11-08"
    p, e = st(res)
    assert [x["nome"] for x in p["eqs"]] == ["IPOA", "GHI", "Inversor 1.1", "Inversor 1.2", "Inversor 2.1"]
    assert e["IPOA"]["st"] == "odpxooov"
    assert e["GHI"]["st"] == "ovpxoooo"
    assert e["Inversor 1.1"]["st"] == "ozpxvooo"
    assert e["Inversor 1.2"]["st"] == "oopxvooo"
    assert e["Inversor 2.1"]["st"] == "oopxoooo"
    assert (p["cliente"], p["status"], p["supervisor"], p["days"]) == ("Cliente X", "OPERAÇÃO", "Supervisora", list(range(1, 9)))
    assert res["stats"]["linhas_ignoradas"] == 2             # a data repetida e a linha sem Usina


def test_o_cliente_tirado_dos_furos_nao_entra_na_lista():
    # Levi, 17/12/2026: "remova da parte de furos de coleta [...] o cliente Sal Energia"
    abas = [("U", CAB, linhas_u()), ("Quixadá 1", CAB, [linha(d, None, None, None, 10, 11, 12, usina="Quixadá 1") for d in range(1, 9)])]
    infos = [info("U", "CLI-U100", "Cliente X"), info("Quixadá 1", "SAL-QX100", "Sal Energia")]
    res = gerar(abas, infos=infos)
    assert [p["usina"] for p in res["months"]["2026-11"]["plants"]] == ["U"]
    assert R.CLIENTES_FORA == {"salenergia"} and R.norm("SAL  Energia") in R.CLIENTES_FORA


def test_a_verificacao_vai_ate_ontem_d1():
    """30/11/2026 (Levi, "troca para d-1"): a tela parava no dia 28 com o banco já até o 29 ("por que a parte dos furos
    [...] está até o dia 28, se a gente tem dados até o dia 29?"). A regra era a d-2 da analista (12/11); agora é ontem."""
    assert R.d1_de(dt.date(2026, 11, 30)) == dt.date(2026, 11, 29)
    ls = [linha(d, 5.0, None, 4.0, 10, 11, 12) for d in range(1, 30)]
    res = gerar([("U", CAB, ls)], hoje=dt.date(2026, 11, 30), agora=dt.datetime(2026, 11, 30, 18, 0))
    assert res["months"]["2026-11"]["end"] == 29 and res["stats"]["d1"] == "2026-11-29"
    assert st(res)[1]["Inversor 1.1"]["st"] == "o" * 29


def test_subida_atrasada_e_a_que_nao_cobre_ontem():
    """O fechamento das 23:30 coleta até o PRÓPRIO dia (depois das 22h, `fechamento_noturno.py`): a subida da noite de
    ontem já cobre ontem. Antes disso (a subida do meio-dia de ontem) o dia d-1 pode estar no Excel e não no banco."""
    from nexus.performance.coletas import furos_fonte as FF
    d1 = dt.date(2026, 11, 29)
    assert not FF.subida_atrasada(dt.datetime(2026, 11, 29, 23, 47), d1)     # a da noite de ontem
    assert not FF.subida_atrasada(dt.datetime(2026, 11, 30, 17, 34), d1)     # uma de hoje
    assert FF.subida_atrasada(dt.datetime(2026, 11, 29, 17, 34), d1)         # a de ontem antes da coleta da noite
    assert FF.subida_atrasada(dt.datetime(2026, 11, 28, 23, 47), d1) and FF.subida_atrasada(None, d1)


def test_o_ultimo_dia_do_mes_fechado_e_o_ultimo_com_geracao_de_qualquer_usina():
    out = [linha(d, 5.0, None, 4.0, 10, 11, 12, mes=10) for d in range(1, 21)] + \
          [linha(d, None, None, None, None, None, None, mes=10) for d in range(21, 32)]
    res = gerar([("U", CAB, out + linhas_u())])
    assert res["months"]["2026-10"]["end"] == 20 and res["months"]["2026-11"]["end"] == 8


def test_aba_sem_data_na_coluna_b_backup_e_sem_equipamento_ficam_fora():
    abas = [("U", CAB, linhas_u()), ("U - Backup", CAB, linhas_u()), ("Solta", ["Usina", "Dia", "Inversor 1.1"], [["x", dt.datetime(2026, 11, 1), 1]]),
            ("Só GHI", ["Usina", "Data", "GHI"], [["x", dt.datetime(2026, 11, 1), 1]])]
    assert [p["usina"] for p in gerar(abas)["months"]["2026-11"]["plants"]] == ["U"]


def test_ultragaz_valor_acima_de_5x_a_mediana_e_coleta_equivocada():
    cab = ["Usina", "Data", "Multimedidor 1", "Inversor 1.1"]
    ls = [["U", dt.datetime(2026, 10, d), 100.0, 50.0] for d in range(1, 13)]
    ls += [["U", dt.datetime(2026, 11, 1), 100.0, 50.0], ["U", dt.datetime(2026, 11, 2), 100.0, 400.0], ["U", dt.datetime(2026, 11, 3), 100.0, 50.0]]
    ult = gerar([("U", cab, ls)], infos=[info("U", "ULT-U100", "Ultragaz Matriz")], hoje=dt.date(2026, 11, 5))
    assert st(ult)[1]["Inversor 1.1"]["st"] == "oao"          # 400 > 5 × 50
    outro = gerar([("U", cab, ls)], hoje=dt.date(2026, 11, 5))
    assert st(outro)[1]["Inversor 1.1"]["st"] == "ooo"        # a régua é só da Ultragaz (decisão da analista)


def test_aba_velha_do_banco_e_a_que_para_antes_do_mes_da_maioria():
    f = {"A": dt.datetime(2026, 11, 30), "B": dt.datetime(2026, 11, 30), "Iramaia": dt.datetime(2026, 10, 31), "Vitesse": dt.datetime(2026, 9, 30),
         "Futura": dt.datetime(2027, 3, 31)}
    assert sorted(R.velhas(f)) == ["Iramaia", "Vitesse"]
    assert R.velhas({}) == {}


# ── o COS e o cruzamento (§6) ─────────────────────────────────────────────────────────────────────────────────────
def test_cabine_cobre_os_inversores_dela_com_6h_na_janela_solar():
    res = gerar([("U", CAB, linhas_u())], [
        cos(os="100", ini="05/11/2026 06:00", fim="05/11/2026 13:00", falha="Desligamento de cabine", eq="Cabine 1"),
        cos(os="101", ini="05/11/2026 13:00", fim="05/11/2026 18:00", falha="Desligamento de inversor", eq="Inversor 2.1"),   # 5 h: não cobre
        cos(os="102", ini="02/11/2026 00:00", fim="02/11/2026 23:00", falha="Falha de comunicação", eq="", parou="não"),
        cos(os="103", ini="02/11/2026 00:00", fim="02/11/2026 23:00", falha="Falha de comunicação", eq="", parou=""),
        cos(os="16493", ini="04/11/2026 00:00", fim="04/11/2026 23:00", falha="Desligamento de usina"),
        cos(os="104", ini="04/11/2026 00:00", fim="04/11/2026 23:00", falha="Desligamento de usina", cliente="E1 Energia"),
    ])
    p, e = st(res)
    assert e["Inversor 1.1"]["cv"] == {"4": [0]} and e["Inversor 1.2"]["cv"] == {"4": [0]}     # o dia 5 (índice 4), vazio nos dois
    assert "cv" not in e["Inversor 2.1"] and "cv" not in e["IPOA"]                             # a cabine nunca cobre a estação
    assert p["os"] == [["C", "100", "UG 1", "Desligamento de cabine", "05/11 06:00", "05/11 13:00", ""]]
    rej = res["stats"]["cos_rejeitados"]
    assert rej["COS: geração não parou / não informado (não)"] == 1 and rej["COS: geração não parou / não informado (vazio)"] == 1
    assert rej["16493"] == 1 and rej["E1 fora do escopo"] == 1 and res["stats"]["cos_registros"] == 2


def test_parada_aberta_vale_ate_agora_sem_os_e_ponto_de_atencao_e_a_fechada_vence_a_aberta():
    res = gerar([("U", CAB, linhas_u())], [
        cos(os="", ini="08/11/2026 06:00", fim="", falha="Desligamento de usina"),
        cos(os="200", ini="04/11/2026 05:00", fim="", falha="Desligamento de usina"),                       # a versão aberta da mesma OS sai
        cos(os="200", ini="04/11/2026 05:00", fim="04/11/2026 19:00", falha="Desligamento de usina"),
    ])
    p, e = st(res)
    assert p["os"] == [["C", "s/ nº", "UFV", "Desligamento de usina", "08/11 06:00", "09/11 23:59 (aberta)", "A"],
                       ["C", "200", "UFV", "Desligamento de usina", "04/11 05:00", "04/11 19:00", ""]]
    assert e["IPOA"]["cv"] == {"7": [0], "3": [1]}             # a usina toda cobre a estação: o vazio do dia 8 e a linha ausente do 4
    assert e["Inversor 1.1"]["cv"] == {"3": [1]}               # o dia 8 foi coletado: "o" nunca vira esperado
    assert res["stats"]["cos_rejeitados"]["_linhas_descartadas_duplicidade"] == 1


def test_usina_agrupada_so_aplica_o_equipamento_que_existe_numa_so():
    cab1 = ["Usina", "Data", "IPOA", "Inversor 1.1", "Inversor 1.2"]
    cab2 = ["Usina", "Data", "IPOA", "Inversor 2.1", "Inversor 2.2"]
    def ls(u):
        return [[u, dt.datetime(2026, 11, d), None, None, None] for d in range(1, 9)] + [[u, dt.datetime(2026, 11, 9), 1, 1, 1]]
    res = gerar([("Coração 1", cab1, ls("Coração 1")), ("Coração 2", cab2, ls("Coração 2"))], [
        cos(os="1", ini="02/11/2026 06:00", fim="02/11/2026 18:00", usina="Coração 1 e 2", falha="Desligamento de inversor", eq="Inversor 2.1"),
        cos(os="2", ini="03/11/2026 06:00", fim="03/11/2026 18:00", usina="Coração 1 e 2", falha="Desligamento de inversor", eq="Inversor 9.9"),
        cos(os="3", ini="04/11/2026 06:00", fim="04/11/2026 18:00", usina="Coração 1 e 2", falha="Desligamento de usina"),
    ], infos=[info("Coração 1", "C1", "Thopen"), info("Coração 2", "C2", "Thopen")], base=[])
    p1, e1 = st(res, usina="Coração 1")
    p2, e2 = st(res, usina="Coração 2")
    assert [o[1] for o in p1["os"]] == ["3"] and [o[1] for o in p2["os"]] == ["1", "3"]
    assert e2["Inversor 2.1"]["cv"] == {"1": [0], "3": [1]} and e1["IPOA"]["cv"] == {"3": [0]}
    assert res["stats"]["cos_rejeitados"]["usina agrupada: equipamento ambíguo"] == 1


def _nova_londrina():
    cab = ["Usina", "Data", "IPOA", "Inversor 1.1", "Inversor 1.2", "Inversor 2.1", "Inversor 2.2"]
    ls = [["Nova Londrina", dt.datetime(2026, 11, d), None, None, None, None, None] for d in range(1, 9)]
    ls.append(["Nova Londrina", dt.datetime(2026, 11, 9), 1, 1, 1, 1, 1])
    planilhas, _ = R.ler_abas("BD_Thopen", [("Nova Londrina 1", cab, ls)])
    cad = R.cadastro([info("Nova Londrina 1", "NVL100", "Thopen")], [])
    linhas = [
        cos(os="1", ini="02/11/2026 06:00", fim="02/11/2026 18:00", usina="Nova Londrina 2", cod="THPN-NVL200",
            falha="Desligamento de inversor", eq="Inversor 1.1"),
        cos(os="2", ini="03/11/2026 06:00", fim="03/11/2026 18:00", usina="Nova Londrina 2", cod="THPN-NVL200",
            falha="Desligamento de usina"),
        cos(os="3", ini="04/11/2026 06:00", fim="04/11/2026 18:00", usina="Nova Londrina 1", cod="THPN-NVL100",
            falha="Desligamento de usina"),
    ]
    return planilhas, cad, linhas


def test_a_usina_do_cos_dentro_da_aba_de_outra_usa_a_numeracao_do_bd():
    # Levi, 21/12/2026: "o Nova Londrina 2 está escrito inversor 1.1. Porém, na verdade, é o 2.1 ali da BD Thopen"
    nl1 = {"grupos": [["Nova Londrina 1", 1]], "abas": ["Nova Londrina 1"], "propria": False, "so_sem_aba": False}
    nl2 = {"grupos": [["Nova Londrina 1", 2]], "abas": ["Nova Londrina 1"], "propria": False, "so_sem_aba": False}
    sub = {R.norm("THPN-NVL100"): nl1, R.norm("Nova Londrina 1"): nl1, R.norm("THPN-NVL200"): nl2,
           R.norm("Nova Londrina 2"): nl2}
    planilhas, cad, linhas = _nova_londrina()
    res = R.gerar_de(planilhas, cad, linhas, None, HOJE, AGORA, sub=sub)
    p, e = st(res, usina="Nova Londrina 1")
    assert set(e["Inversor 2.1"]["cv"]) == {"1", "2"} and set(e["Inversor 2.2"]["cv"]) == {"2"}
    assert set(e["Inversor 1.1"]["cv"]) == {"3"} and set(e["Inversor 1.2"]["cv"]) == {"3"}   # a NL1 toda é só a UG 1
    assert "cv" not in e["IPOA"]                       # a usina de dentro da aba nunca cobre a estação da aba
    assert [o[2] for o in p["os"]] == ["Inversor 2.1", "UG 2", "UG 1"] and res["stats"]["cos_sem_aba"] == []
    assert [o[3] for o in p["oc"]] == ["Inversor 2.1 (no COS: Inversor 1.1)", "Nova Londrina 2 (UG 2)",
                                       "Nova Londrina 1 (UG 1)"]
    # sem o de-para (como era): a NL2 caía inteira em "sem aba" e a NL1 toda cobria os inversores da NL2
    res = R.gerar_de(*_nova_londrina(), None, HOJE, AGORA)
    p, e = st(res, usina="Nova Londrina 1")
    assert res["stats"]["cos_sem_aba"] == [["Cliente X", "Nova Londrina 2", 2]] and set(e["Inversor 2.1"]["cv"]) == {"3"}


def test_tucano_2_tem_aba_propria_com_2x_e_o_cos_chama_de_1x():
    cab = ["Usina", "Data", "IPOA", "Inversor 2.1", "Inversor 2.2"]
    ls = [["Tucano 2", dt.datetime(2026, 11, d), None, None, None] for d in range(1, 9)] + \
        [["Tucano 2", dt.datetime(2026, 11, 9), 1, 1, 1]]
    planilhas, _ = R.ler_abas("BD_Performance", [("Tucano 2", cab, ls)])
    t2 = {"grupos": [["Tucano 2", 2]], "abas": ["Tucano 2"], "propria": True, "so_sem_aba": False}
    res = R.gerar_de(planilhas, R.cadastro([info("Tucano 2", "TCN200", "SEMP")], []), [
        cos(os="1", ini="02/11/2026 06:00", fim="02/11/2026 18:00", usina="Tucano 2", cod="SEMP-TCN200",
            falha="Desligamento de inversor", eq="Inversor 1.2"),
        cos(os="2", ini="03/11/2026 06:00", fim="03/11/2026 18:00", usina="Tucano 2", cod="SEMP-TCN200",
            falha="Desligamento de usina"),
    ], None, HOJE, AGORA, sub={R.norm("SEMP-TCN200"): t2, R.norm("Tucano 2"): t2})
    p, e = st(res, usina="Tucano 2")
    assert set(e["Inversor 2.2"]["cv"]) == {"1", "2"} and set(e["Inversor 2.1"]["cv"]) == {"2"}
    assert set(e["IPOA"]["cv"]) == {"2"}               # a aba é só dela: a usina toda cobre a estação, como sempre


def test_a_usina_que_foi_para_a_cgc_sai_da_thopen_e_vale_pela_aba_do_bd_performance():
    # Levi, 21/12/2026: "as usinas que foram para a CGC Energia tem que ser cobrado no nome do cliente CGC, que os dados
    # estão todos lá no BD Performance"
    cab = ["Usina", "Data", "IPOA", "Inversor 1.1"]
    nov = [["Segredo", dt.datetime(2026, 11, d), 5, 10] for d in range(1, 31)]
    dez_t = [["Segredo", dt.datetime(2026, 12, d), 5, None] for d in range(1, 10)]
    dez_p = [["Segredo", dt.datetime(2026, 12, d), 5, 10] for d in range(1, 10)]
    pt, _ = R.ler_abas("BD_Thopen", [("Segredo", cab, nov + dez_t)])
    pp, _ = R.ler_abas("BD_Performance", [("Segredo", cab, dez_p)])
    res = R.gerar_de(pt + pp, R.cadastro([info("Segredo", "SGD100", "Thopen")], []), None, None, dt.date(2026, 12, 10),
                     dt.datetime(2026, 12, 10, 8))
    assert [(p["src"], p["cliente"]) for p in res["months"]["2026-11"]["plants"]] == [("BD_Thopen", "Thopen")]
    assert [(p["src"], p["cliente"]) for p in res["months"]["2026-12"]["plants"]] == [("BD_Performance", "CGC Energia")]
    assert R.CLIENTE_NOVO["desde"] == (2026, 12) and len(R.CLIENTE_NOVO["abas"]) == 9
    # quando o cadastro disser o cliente novo, vale o cadastro
    res = R.gerar_de(pt + pp, R.cadastro([info("Segredo", "SGD100", "CGC Energia SPE")], []), None, None,
                     dt.date(2026, 12, 10), dt.datetime(2026, 12, 10, 8))
    assert [p["cliente"] for p in res["months"]["2026-12"]["plants"]] == ["CGC Energia SPE"]


def test_a_usina_repartida_em_abas_no_bd_e_o_nome_que_so_o_de_para_liga():
    # Ouro Branco: uma usina no COS (Inversor 1.1 a 5.4), uma aba por grupo no BD, cada uma com 1.x; "São Bento do Una"
    # do COS é a aba "Bento da Una" (só o de-para do cadastro sabe)
    cab = ["Usina", "Data", "IPOA", "Inversor 1.1", "Inversor 1.2"]
    def ls(u):
        return [[u, dt.datetime(2026, 11, d), None, None, None] for d in range(1, 9)] + [[u, dt.datetime(2026, 11, 9), 1, 1, 1]]
    abas = [("Ouro Branco %d" % k, cab, ls("Ouro Branco %d" % k)) for k in (1, 2, 3)] + [("Bento da Una", cab, ls("Bento da Una"))]
    planilhas, _ = R.ler_abas("BD_Thopen", abas)
    ob = {"grupos": [["Ouro Branco %d" % k, k] for k in (1, 2, 3)], "abas": ["Ouro Branco %d" % k for k in (1, 2, 3)],
          "propria": True, "so_sem_aba": False}
    sbu = {"grupos": [["Bento da Una", 1]], "abas": ["Bento da Una"], "propria": True, "so_sem_aba": True}
    sub = {R.norm("THPN-ORB100"): ob, R.norm("Ouro Branco"): ob, R.norm("THPN-SBU100"): sbu, R.norm("SBU100"): sbu}
    linhas = [
        cos(os="1", ini="02/11/2026 06:00", fim="02/11/2026 18:00", usina="Ouro Branco", cod="THPN-ORB100",
            falha="Desligamento de inversor", eq="Inversor 3.2"),
        cos(os="2", ini="03/11/2026 06:00", fim="03/11/2026 18:00", usina="Ouro Branco", cod="THPN-ORB100",
            falha="Desligamento de cabine", eq="Cabine 2"),
        cos(os="3", ini="04/11/2026 06:00", fim="04/11/2026 18:00", usina="Ouro Branco", cod="THPN-ORB100",
            falha="Desligamento de usina"),
        cos(os="4", ini="05/11/2026 06:00", fim="05/11/2026 18:00", usina="São Bento do Una", cod="CGC-SBU100",
            falha="Desligamento de inversor", eq="Inversor 1.2"),
    ]
    res = R.gerar_de(planilhas, R.cadastro([], []), linhas, None, HOJE, AGORA, sub=sub)
    _, e3 = st(res, usina="Ouro Branco 3")
    _, e2 = st(res, usina="Ouro Branco 2")
    p1, e1 = st(res, usina="Ouro Branco 1")
    assert set(e3["Inversor 1.2"]["cv"]) == {"1", "3"} and set(e3["Inversor 1.1"]["cv"]) == {"3"}
    assert set(e2["Inversor 1.1"]["cv"]) == set(e2["Inversor 1.2"]["cv"]) == {"2", "3"}
    assert set(e1["Inversor 1.1"]["cv"]) == {"3"} and set(e1["IPOA"]["cv"]) == {"3"}   # a usina toda: as três abas
    pb, eb = st(res, usina="Bento da Una")
    assert set(eb["Inversor 1.2"]["cv"]) == {"4"} and res["stats"]["cos_sem_aba"] == []
    p3, _ = st(res, usina="Ouro Branco 3")
    assert [o[3] for o in p3["oc"]] == ["Inversor 1.2 (no COS: Inversor 3.2)", ""]
    assert [o[3] for o in st(res, usina="Ouro Branco 2")[0]["oc"]] == ["UG 1 (no COS: Cabine 2)", ""]
    # sem o de-para (como era): o inversor e a cabine da Ouro Branco não casam com aba nenhuma (com as 5 abas de verdade,
    # o prefixo nem acha a usina: 50 paradas sem aba em dezembro) e a São Bento do Una fica sem aba
    res = R.gerar_de(planilhas, R.cadastro([], []), linhas, None, HOJE, AGORA)
    assert res["stats"]["cos_rejeitados"]["usina agrupada: equipamento ambíguo"] == 2
    assert [x[1] for x in res["stats"]["cos_sem_aba"]] == ["São Bento do Una"]


class _BancoSub:
    def __init__(self, tabelas, bd=()):
        self.t, self.bd = tabelas, bd

    def abas(self):
        return {"cadastro_nexus": {"usinas": {"id": 1}, "de_para": {"id": 2}},
                "nexus_estrutura_usina": {"dim_inversor": {"id": 3}, "dim_supervisorio": {"id": 4}},
                "bd_thopen": {n: {"id": 100 + i} for i, n in enumerate(self.bd)}}

    def linhas(self, sid):
        cab, rows = self.t[sid]
        return [{"headers": cab, "values": v} for v in rows]


def test_o_de_para_das_usinas_sai_do_cadastro_e_da_estrutura():
    from nexus.performance.coletas import furos_fonte as F
    b = _BancoSub({
        1: (["usina_id", "nome", "codigo"], [[101, "Nova Londrina 1", "THPN-NVL100"], [103, "Nova Londrina 2", "THPN-NVL200"],
                                            [9, "Tucano 2", "SEMP-TCN200"], [5, "Outra", "X-OUT100"],
                                            [105, "Ouro Branco", "THPN-ORB100"], [7, "Sem estrutura", "X-SEM100"]]),
        2: (["usina_id", "sistema", "chave_externa"], [
            [101, "BD_Thopen · aba", "Nova Londrina 1"], [101, "BD_Thopen · Dados Gerais Usinas", "Nova Londrina"],
            [103, "BD_Thopen · Dados Gerais Usinas", "Nova Londrina"], [9, "BD_Performance · aba", "Tucano 2"],
            [5, "BD_Thopen · aba", "Outra"], [7, "BD_Thopen · aba", "Sem Estrutura"]]),
        3: (["usina_id", "supervisorio_id", "nome", "excluido"], [
            [101, 1, "Inversor 1.1", None], [103, 2, "Inversor 2.1", None], [103, 2, "Inversor 3.1", "sim"],
            [9, 3, "Inversor 2.1", None], [5, 4, "Inversor 1.1", None],
            [105, 11, "Inversor 1.1", None], [105, 12, "Inversor 2.1", None], [105, 12, "Inversor 2.2", None]]),
        4: (["supervisorio_id", "usina_supervisorio", "excluido"], [[11, "Ouro Branco 1 (579)", None], [12, "Ouro Branco 2 (640)", None]]),
    }, bd=["Ouro Branco 1", "Ouro Branco 2"])
    sub = F.ler_subusinas(b)
    assert sub[R.norm("THPN-NVL200")] is sub[R.norm("Nova Londrina 2")]
    assert sub[R.norm("NVL200")] == {"grupos": [["Nova Londrina 1", 2]], "abas": ["Nova Londrina 1"], "propria": False,
                                     "so_sem_aba": False}
    assert sub[R.norm("Nova Londrina 1")]["grupos"] == [["Nova Londrina 1", 1]] and not sub[R.norm("Nova Londrina 1")]["propria"]
    assert sub[R.norm("Tucano 2")] == {"grupos": [["Tucano 2", 2]], "abas": ["Tucano 2"], "propria": True, "so_sem_aba": False}
    assert sub[R.norm("Ouro Branco")]["grupos"] == [["Ouro Branco 1", 1], ["Ouro Branco 2", 2]]
    assert sub[R.norm("Outra")]["so_sem_aba"] and sub[R.norm("X-SEM100")]["abas"] == ["Sem Estrutura"]


def test_o_cos_inteiro_do_mes_vai_para_a_tela_com_as_horas_sem_mexer_na_conta(monkeypatch):
    """Levi, 19/11/2026: "linka com as ocorrências [...] do COS para responder [...] se naquele dia teve desligamento, foi
    de que horas até que horas". Toda ocorrência do mês vai para `oc` (a de menos de 6 h, a de geração que seguiu, a em
    aberto, até agora); só a que a regra do R01 usou leva o 1 de "explica o dia"; a OS 16493, o E1 e a que fica fora do
    mês verificado não entram; e a conta é a mesma com e sem elas."""
    linhas = [
        cos(os="100", ini="05/11/2026 06:00", fim="05/11/2026 13:00", falha="Desligamento de cabine", eq="Cabine 1"),
        cos(os="101", ini="05/11/2026 13:00", fim="05/11/2026 18:00", falha="Desligamento de inversor", eq="Inversor 2.1"),   # 5 h
        cos(os="102", ini="02/11/2026 00:00", fim="02/11/2026 23:00", falha="Falha de comunicação", eq="", parou="não"),
        cos(os="", ini="08/11/2026 06:00", fim="", falha="Desligamento de usina"),
        cos(os="16493", ini="04/11/2026 00:00", fim="04/11/2026 23:00", falha="Desligamento de usina"),
        cos(os="104", ini="04/11/2026 00:00", fim="04/11/2026 23:00", falha="Desligamento de usina", cliente="E1 Energia"),
        cos(os="105", ini="09/11/2026 08:00", fim="09/11/2026 09:00", falha="Falha de comunicação", parou=""),   # depois de d-1
    ]
    res = gerar([("U", CAB, linhas_u())], linhas)
    p, _ = st(res)
    assert p["oc"] == [
        ["2026-11-02T00:00", "2026-11-02T23:00", "Falha de comunicação", "", "102", "n", 0, 0],
        ["2026-11-05T06:00", "2026-11-05T13:00", "Desligamento de cabine", "Cabine 1", "100", "s", 0, 1],
        ["2026-11-05T13:00", "2026-11-05T18:00", "Desligamento de inversor", "Inversor 2.1", "101", "s", 0, 0],
        ["2026-11-08T06:00", "2026-11-09T23:59", "Desligamento de usina", "", "", "s", 1, 1],
    ]
    assert res["stats"]["cos_ocorrencias"] == 4
    monkeypatch.setattr(R, "ocorrencias_cos", lambda *a: 0)
    sem = gerar([("U", CAB, linhas_u())], linhas)
    p.pop("oc")
    res["stats"].pop("cos_ocorrencias")
    sem["stats"].pop("cos_ocorrencias")
    assert json.dumps(res, sort_keys=True, default=str) == json.dumps(sem, sort_keys=True, default=str)


def test_o_nome_do_cos_acha_a_aba_por_alias_combo_e_prefixo():
    def plantas(*nomes):
        return [{"usina": n, "eqs": []} for n in nomes]
    cad = R.cadastro([info("Pharma II", "PHS200", "Thopen", desc="Pharmas 2")], [])
    r = R.Resolvedor(plantas("Pharma II", "Junco 1", "Junco 2", "Ipixuna do Pará", "Mandaguaçu 1", "Mandaguaçu 2"), cad)
    assert r("Pharmas 2") == ["Pharma II"]                                   # a descrição do Info Geral
    assert r("Ipixuna do Pará 1") == ["Ipixuna do Pará"]                     # o alias manual da analista
    assert r("Junco 1, 2.1 e 2.2") == ["Junco 1", "Junco 2"]                 # o combo: "2.1" e "2.2" caem na aba "Junco 2"
    assert r("Mandaguaçu") == ["Mandaguaçu 1", "Mandaguaçu 2"]               # o prefixo
    assert r("Usina que não existe") == []
    muitas = R.Resolvedor(plantas(*["Santa %d" % i for i in range(1, 6)]), cad)
    assert muitas("Santa") == []                                             # prefixo com mais de 4 abas não vale


def test_outubro_congelado_e_o_ticket_que_entra_em_novembro():
    db = {"gen": "16/11/2026 11:13", "months": {
        "2026-10": {"plants": [{"src": "BD_Performance", "usina": "U", "os": [["F+T", "900", "UFV", "Queda de energia", "30/10 06:00", "31/10 18:00", ""]]}]},
        "2026-11": {"plants": [{"src": "BD_Performance", "usina": "U", "os": [
            ["T", "15538", "UFV", "Queda de energia", "06/10 10:34", "04/11 11:30", ""],
            ["C", "777", "UFV", "Desligamento de usina", "01/11 00:00", "02/11 00:00", ""]]}]}}}
    cong = R.congelar(db)
    assert cong == {"2026-10": {"BD_Performance|U": [["F+T", "900", "UFV", "Queda de energia", "30/10 06:00", "31/10 18:00", ""]]},
                    "2026-11": {"BD_Performance|U": [["T", "15538", "UFV", "Queda de energia", "06/10 10:34", "04/11 11:30", ""]]}}   # a do COS não se congela
    out = [linha(d, None, None, None, None, None, None, mes=10) for d in range(1, 30)] + [linha(30, 1, None, 1, 1, 1, 1, mes=10), linha(31, 1, None, 1, None, None, 5, mes=10)]
    res = gerar([("U", CAB, out + linhas_u())], [], cong)
    p10, e10 = st(res, "2026-10")
    assert e10["Inversor 1.1"]["cv"] == {"30": [0]} and p10["os"][0][:2] == ["F+T", "900"]      # 31/10 vazio, coberto pela parada congelada
    p11, e11 = st(res)
    assert p11["os"] == [["T", "15538", "UFV", "Queda de energia", "06/10 10:34", "04/11 11:30", ""]]
    assert e11["Inversor 1.1"]["cv"] == {"1": [0], "2": [0]}                                    # o zerado do dia 2 e o sem geração do dia 3
    # o registro do COS com a mesma OS substitui o ticket (§6.7.8)
    res = gerar([("U", CAB, linhas_u())], [cos(os="15538", ini="04/11/2026 06:00", fim="04/11/2026 18:00", falha="Desligamento de usina")], cong)
    assert [o[0] for o in st(res)[0]["os"]] == ["C"]


def test_le_o_html_da_ana_com_as_marcacoes():
    html = ('<script>\nconst DB={"gen":"16/11/2026 11:13","months":{"2026-10":{"end":31,"plants":[]}}};\n'
            'DB.conf=/*CONF0*/{"BD_Performance|U|IPOA":{"r":"sem_ipoa","v":"*","o":"a<\\/b *\\/","t":"2026-10-09T12:15:14.355Z"}}/*END0*/;\n</script>')
    db, conf = R.ler_html_r01(html)
    assert db["gen"] == "16/11/2026 11:13" and conf["BD_Performance|U|IPOA"]["o"] == "a</b */"
    with pytest.raises(ValueError):
        R.ler_html_r01("<html></html>")


# ── as validações (§8.4 e a regra permanente da analista) ─────────────────────────────────────────────────────────────────
K = "BD_Performance|U|IPOA"


def test_importar_so_acrescenta_vence_o_mais_recente_e_guarda_copia(tmp_path):
    c = FC.Confirmacoes(str(tmp_path))
    r = c.importar({K: {"r": "sem_ipoa", "v": "*", "o": "", "t": "2026-10-09T12:00:00.000Z"},
                    "BD_Performance|U|GHI": {"r": "sem_ghi", "v": "2026-10,2026-11", "o": "x", "t": "2026-10-09T12:00:00.000Z"},
                    "lixo": {"r": "sem_ipoa", "v": "*"}, K + "@2026-11": {"r": "motivo que não existe", "v": "2026-11"}}, "analista", "confirmacoes_furos.json")
    assert (r["novas"], r["invalidas"], r["total"]) == (2, 2, 2)
    # mais velha não cobre; mais nova cobre; a que não veio no arquivo continua (nunca perde)
    r = c.importar({K: {"r": "outro", "v": "*", "o": "velha", "t": "2026-10-01T00:00:00.000Z"}}, "analista", "velho.json")
    assert (r["mais_novas_no_nexus"], r["atualizadas"], r["total"]) == (1, 0, 2)
    r = c.importar({K: {"r": "coleta_alt", "v": "*", "o": "nova", "t": "2026-11-16T14:14:04.730Z"}}, "analista", "novo.json")
    conf, rev = c.ler()
    assert (r["atualizadas"], r["total"], conf[K]["r"], len(conf)) == (1, 2, "coleta_alt", 2) and rev == 2
    assert len(os.listdir(tmp_path / "confirmacoes_backup")) == 1          # a cópia de antes da 2ª gravação
    hist = [json.loads(x) for x in open(tmp_path / FC.ARQ_HIST, encoding="utf-8")]
    assert [h["acao"] for h in hist] == ["importar", "importar"] and hist[-1]["origem"] == "novo.json"


def test_validar_grava_quem_e_quando_e_o_conflito_nao_grava_nada(tmp_path):
    c = FC.Confirmacoes(str(tmp_path))
    conf, rev = c.aplicar([{"k": K, "v": {"r": "sem_ipoa", "v": "2026-11", "o": ""}, "base": ""}], "Fulana")
    t1 = conf[K]["t"]
    assert conf[K]["q"] == "Fulana" and t1.endswith("Z") and rev == 1
    # outra pessoa, com a tela velha (não viu a 1ª gravação): nada do pedido entra, nem a chave que não conflita
    with pytest.raises(FC.Conflito) as e:
        c.aplicar([{"k": K, "v": {"r": "outro", "v": "2026-11", "o": ""}, "base": ""},
                   {"k": "BD_Performance|U|GHI", "v": {"r": "sem_ghi", "v": "*", "o": ""}, "base": ""}], "Beltrano")
    assert e.value.chaves == [K] and list(c.ler()[0]) == [K]
    # com o `t` certo: a validação por dia, e depois apagar
    conf, _ = c.aplicar([{"k": K, "v": {"r": "", "v": "2026-11", "o": "", "dm": {"2026-11": {"06": "os", "7": "sem_ipoa"}}}, "base": t1}], "Beltrano")
    assert conf[K]["dm"] == {"2026-11": {"6": "os", "7": "sem_ipoa"}} and conf[K]["q"] == "Beltrano"
    conf, rev = c.aplicar([{"k": K, "v": None, "base": conf[K]["t"]}], "Beltrano")
    assert conf == {} and rev == 3
    hist = [json.loads(x) for x in open(tmp_path / FC.ARQ_HIST, encoding="utf-8")]
    assert len(hist) == 3 and hist[-1]["depois"] is None and hist[-1]["antes"]["dm"]        # o que foi apagado fica no histórico


@pytest.mark.parametrize("op", [
    {"k": "sem|barras", "v": {"r": "os", "v": "*"}}, {"k": "Outra|U|IPOA", "v": {"r": "os", "v": "*"}},
    {"k": K, "v": {"r": "inventado", "v": "*"}}, {"k": K, "v": {"r": "os", "v": "novembro"}},
    {"k": K, "v": {"r": "os", "v": "2026-11", "dm": {"2026-11": {"32": "os"}}}}, {"k": K + "@11", "v": {"r": "os", "v": "*"}}])
def test_validacao_torta_nao_entra(tmp_path, op):
    with pytest.raises(ValueError):
        FC.Confirmacoes(str(tmp_path)).aplicar([dict(op, base="")], "x")
    assert not os.path.exists(tmp_path / FC.ARQ_CONF)


def test_arquivo_ilegivel_nunca_e_sobrescrito(tmp_path):
    (tmp_path / FC.ARQ_CONF).write_text("{ quebrado", encoding="utf-8")
    c = FC.Confirmacoes(str(tmp_path))
    with pytest.raises(FC.Ilegivel):
        c.aplicar([{"k": K, "v": {"r": "os", "v": "*", "o": ""}, "base": ""}], "x")
    with pytest.raises(FC.Ilegivel):
        c.importar({K: {"r": "os", "v": "*"}}, "x", "a.json")
    assert (tmp_path / FC.ARQ_CONF).read_text(encoding="utf-8") == "{ quebrado"


def test_a_tela_3_recebe_so_o_que_ela_entende():
    conf = {K: {"r": "os", "v": "2026-10,2026-11", "o": "a", "t": "1"},
            "BD_Performance|U|GHI": {"r": "sem_ghi", "v": "*", "o": "", "t": "1"},
            "BD_Performance|U|Inversor 1.1": {"r": "os", "v": "2026-11", "o": "", "t": "1", "dm": {"2026-11": {"6": "os"}}},
            "BD_Performance|U|Inversor 1.2@2026-11": {"r": "fora_op", "v": "2026-11", "o": "", "t": "1"},
            "BD_Performance|U|Inversor 2.1": {"r": "", "v": "2026-11", "o": "só comentário", "t": "1"}}
    out = FC.para_tela3(conf, "2026-11")
    assert out == {K: {"r": "os", "v": "2026-11", "o": "a", "t": "1"},
                   "BD_Performance|U|GHI": {"r": "sem_ghi", "v": "*", "o": "", "t": "1"},
                   "BD_Performance|U|Inversor 1.2": {"r": "fora_op", "v": "2026-11", "o": "", "t": "1"}}


def test_as_paradas_congeladas_so_trocam_por_relatorio_mais_novo(tmp_path):
    c = FC.Congeladas(str(tmp_path))
    assert c.meses() == {}
    assert c.importar({"2026-10": {"BD_Performance|U": [["F", "1"]]}}, "16/11/2026 11:13", "R01.html", "x")["congelados"] == ["2026-10"]
    r = c.importar({"2026-10": {"BD_Performance|U": []}, "2026-11": {"BD_Performance|U": [["T", "2"]]}}, "11/11/2026 11:07", "velho.html", "x")
    assert r == {"congelados": ["2026-11"], "mantidos": ["2026-10"]}
    assert c.meses()["2026-10"] == {"BD_Performance|U": [["F", "1"]]}


# ── as rotas ────────────────────────────────────────────────────────────────────────────────────────────────────
class BancoDeMentira:
    """O db_performace como a API devolve (row_number, headers, values; a data em texto ISO)."""

    def __init__(self):
        def aba(cab, linhas, primeira=2):
            return [{"row_number": primeira + i, "headers": cab, "values": [v.strftime("%Y-%m-%dT00:00:00") if isinstance(v, dt.datetime) else v for v in r]}
                    for i, r in enumerate(linhas)]
        self.dados = {
            "p:U": aba(CAB, linhas_u()),
            "p:Velha": aba(CAB, [linha(d, 1, None, 1, 1, 1, 1, usina="Velha", mes=10) for d in range(1, 31)]),
            "p:Info Geral": aba(["x"] * 25, [info("U", "CLI-U100", "Cliente X")], primeira=3),
            "p:Base UFV": aba(["Usina", "Código", "Cliente", "Estado", "Supervisor", "Status"], [["U", "CLI-U100", "Cliente X", "SP", "Supervisora", "OPERAÇÃO"]]),
            "t:T": aba(CAB, [linha(d, 5.0, None, 4.0, 10, 11, 12, usina="T") for d in range(1, 10)]),
        }

    def livros(self):
        return {"bd_performance": {"updated_at": "2026-11-09T23:47:01-03:00"}, "bd_thopen": {"updated_at": "2026-11-09T23:58:05-03:00"}}

    def abas(self):
        out = {"bd_performance": {}, "bd_thopen": {}}
        for k in self.dados:
            out["bd_performance" if k[0] == "p" else "bd_thopen"][k[2:]] = {"id": k, "sheet_name": k[2:], "header_row": 1}
        return out

    def linhas(self, sid):
        return self.dados[sid]


@pytest.fixture
def furos(app, logado, tmp_path):
    csv = tmp_path / "ocorrencias.csv"
    csv.write_text("OS;Início;Normalização;Cliente;Código da usina;Usina;Falha;Equipamentos;Geração parou\n"
                   "100;05/11/2026 06:00;05/11/2026 13:00;Cliente X;CLI-U100;U;Desligamento de cabine;Cabine 1;sim\n", encoding="utf-8-sig")
    app.config.update(NEXUS_COLETAS_BANCO=BancoDeMentira, NEXUS_COLETAS_TMP=str(tmp_path), NEXUS_FUROS_COS_CSV=str(csv),
                      NEXUS_FUROS_RELOGIO=lambda: AGORA)
    return logado


def _dados(c):
    for _ in range(50):
        d = c.get("/t/performance/coletas/furos/r01").get_json()
        if d["pronto"] and not d["calculando"]:
            return d
        import time
        time.sleep(0.1)
    raise AssertionError("a conta não saiu")


def test_a_aba_abre_no_padrao_do_nexus(furos):
    r = furos.get("/t/performance/coletas/furos-de-coleta")
    html = r.get_data(as_text=True)
    # desde 09/12/2026 as abas são as da Validação de dados (a Coletas e as ETMs numa barra só, com o mesmo título)
    assert r.status_code == 200 and 'class="titulo-pagina">Validação de dados</h1>' in html
    assert "gc-explica" in html and 'class="gc-subabas val-abas"' in html and 'aria-current="page">Furos de coleta</a>' in html
    assert "/static/coletas-furos.js" in html and "/static/filtros-os.js" in html and "/static/coletas-furos.css" in html
    casca = furos.get("/t/performance/coletas").get_data(as_text=True)
    assert "/t/performance/coletas/furos-de-coleta" in casca and 'aria-current="page">Conversor</a>' in casca


def test_ler_o_banco_de_8_em_8_da_o_mesmo_que_uma_aba_por_vez():
    """16/11/2026 ("demora para ler hein"): as abas do banco lidas ao mesmo tempo, na ordem do banco."""
    from nexus.performance.coletas import furos_fonte as FF
    um, oito = FF.ler_banco(BancoDeMentira(), juntas=1), FF.ler_banco(BancoDeMentira(), juntas=8)
    assert oito == um and oito["planilhas"] and oito["velhas"]["BD_Performance"] == [["Velha", "2026-10-30"]]


def test_abrir_a_coletas_ja_comeca_a_conta_e_o_cos_vem_junto_com_o_banco(furos, app):
    """A aba Furos de coleta não espera a 1ª conta quando a pessoa clica nela: abrir a Coletas já a começou. E o COS é
    lido enquanto o banco é lido (antes, só depois)."""
    import threading
    from nexus.torres.performance import furos_tela as FT
    cos_comecou, banco_viu_cos = threading.Event(), []

    class BancoQueOlha(BancoDeMentira):
        def linhas(self, sid):
            if not banco_viu_cos:                            # com o COS só depois do banco, isto esperaria à toa
                banco_viu_cos.append(cos_comecou.wait(3))
            return super().linhas(sid)
    ler_cos = FT.servico(app)._ler_cos

    def cos_que_avisa(agora):
        cos_comecou.set()
        return ler_cos(agora)
    app.config.update(NEXUS_COLETAS_BANCO=BancoQueOlha, NEXUS_FUROS_AQUECER=True)
    FT.servico(app)._ler_cos = cos_que_avisa
    assert furos.get("/t/performance/coletas").status_code == 200
    _res, rodando = FT.servico(app).resultado()
    assert rodando or _res                                   # a casca já pôs a conta para rodar
    d = _dados(furos)
    assert d["pronto"] and banco_viu_cos == [True] and d["fontes"]["cos"]["ligado"]


def test_a_conta_vem_do_banco_e_do_cos(furos):
    d = _dados(furos)
    assert sorted(p["usina"] for p in d["months"]["2026-11"]["plants"]) == ["T", "U"]        # a "Velha" (parou em outubro) saiu
    assert d["fontes"]["velhas"]["BD_Performance"] == [["Velha", "2026-10-30"]]
    assert d["fontes"]["bd"] == {"BD_Performance": "09/11/2026 23:47", "BD_Thopen": "09/11/2026 23:58"} and d["fontes"]["bd_atrasado"] == []
    assert d["fontes"]["cos"]["ligado"] and d["stats"]["cos_registros"] == 1
    p = next(p for p in d["months"]["2026-11"]["plants"] if p["usina"] == "U")
    e = {x["nome"]: x for x in p["eqs"]}
    assert e["Inversor 1.1"]["st"] == "ozpxvooo" and e["Inversor 1.1"]["cv"] == {"4": [0]}     # igual ao Excel, com a data em texto
    assert d["conf"] == {} and d["gen"] == "09/11/2026 23:59" and not any(k.startswith("_") for k in d)
    # a tela 3 do Conversor lê a mesma conta
    t3 = furos.get("/t/performance/coletas/furos").get_json()
    assert t3["nome"].startswith("Calculado pelo Nexus") and list(t3["db"]["months"]) == ["2026-11"] and t3["conf_arquivo"] == {}


def test_validar_pela_rota_o_conflito_e_a_importacao(furos):
    _dados(furos)
    u = "/t/performance/coletas/furos/r01/conf"
    r = furos.post(u, json={"ops": [{"k": K, "v": {"r": "sem_ipoa", "v": "*", "o": ""}, "base": ""}]})
    conf = r.get_json()["conf"]
    assert r.status_code == 200 and conf[K]["q"] and r.get_json()["conf_rev"] == 1
    assert furos.get(u + "?rev=1").get_json() == {"igual": True, "conf_rev": 1}
    velho = furos.post(u, json={"ops": [{"k": K, "v": None, "base": ""}]})
    assert velho.status_code == 409 and "Outra pessoa" in velho.get_json()["erro"] and velho.get_json()["conflito"] == [K]
    assert furos.post(u, json={"ops": [{"k": "x", "v": None}]}).status_code == 400
    assert furos.get("/t/performance/coletas/furos").get_json()["conf_arquivo"][K]["r"] == "sem_ipoa"
    # o JSON da analista: a validação mais nova do Nexus fica; a que só ela tem entra
    arq = {"versao": 1, "conf": {K: {"r": "outro", "v": "*", "o": "", "t": "2026-10-09T12:15:14.355Z"},
                                 "BD_Performance|U|GHI": {"r": "sem_ghi", "v": "*", "o": "", "t": "2026-10-09T12:15:14.355Z"}}}
    r = furos.post("/t/performance/coletas/furos/r01/importar", data={"arquivo": (io.BytesIO(json.dumps(arq).encode()), "confirmacoes_furos.json")})
    j = r.get_json()
    assert r.status_code == 200 and j["resumo"]["validacoes"]["novas"] == 1 and j["resumo"]["validacoes"]["mais_novas_no_nexus"] == 1
    assert j["conf"][K]["r"] == "sem_ipoa" and len(j["conf"]) == 2
    # o HTML R01: as marcações dele e as paradas de outubro
    html = ('<script>\nconst DB={"gen":"16/11/2026 11:13","months":{"2026-10":{"end":31,"plants":[{"src":"BD_Performance","usina":"U","os":'
            '[["F","900","UFV","Queda de energia","30/10 06:00","31/10 18:00",""]]}]}}};\nDB.conf=/*CONF0*/{}/*END0*/;\n</script>')
    r = furos.post("/t/performance/coletas/furos/r01/importar", data={"arquivo": (io.BytesIO(html.encode()), "Furos_R01.html")})
    assert r.get_json()["resumo"]["paradas"] == {"congelados": ["2026-10"], "mantidos": []} and len(r.get_json()["conf"]) == 2
    assert furos.post("/t/performance/coletas/furos/r01/importar", data={"arquivo": (io.BytesIO(b"nada"), "x.txt")}).status_code == 400
    assert _dados(furos)["fontes"]["congelado"]["2026-10"]["origem"] == "Furos_R01.html"


def test_a_tela_3_esconde_o_resumo_e_o_detalhe_e_aponta_para_a_aba(furos):
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    peca = open(os.path.join(raiz, "nexus", "static", "coletas", "filtros.js"), encoding="utf-8").read()
    assert '.fz-tab[data-t="res"], .fz-tab[data-t="det"]' in peca and '"/furos-de-coleta"' in peca and 'target="_top"' in peca
    js = open(os.path.join(raiz, "nexus", "static", "coletas-furos.js"), encoding="utf-8").read()
    # a validação é do servidor, não do navegador: o navegador só lembra se o bloco por cliente está recolhido (19/11/2026)
    assert "nexusPedir(CFG.conf" in js
    assert 'k = "nexus.furos.clientes.aberto"' in js and set(re.findall(r"localStorage\.\w+\(([^,)]*)", js)) == {"k"}
    assert "base: (base[k] || {}).t" in js                                    # cada mudança leva o `t` que a tela viu


def test_as_paradas_saem_das_mesmas_linhas_do_csv_do_cos(monkeypatch):
    """No servidor não há arquivo: as linhas são as do "Exportar CSV" da tela Ocorrências, montadas pela mesma função."""
    from nexus.cos import andamento as AND
    from nexus.cos import normalizacoes as NO
    from nexus.performance.coletas import furos_fonte as FF
    import nexus.torres.cos as TC
    agora = dt.datetime(2026, 11, 10, 12, 0, tzinfo=dt.timezone(dt.timedelta(hours=-3)))
    brutas = [
        {"registro": 1, "os": "100", "cliente": "Cliente X", "usina": "U", "usina_codigo": "CLI-U100", "normalizada": True,
         "equipamentos": [{"nome": "Cabine 1"}], "tipo_falha_rotulo": "Desligamento de cabine", "geracao_parou": True,
         "inicio": "2026-11-05T06:00:00-03:00", "normalizado_em": "2026-11-05T13:00:00-03:00"},
        {"registro": 2, "os": "101", "cliente": "Cliente X", "usina": "U", "usina_codigo": "CLI-U100", "normalizada": False,   # desfeita: fora
         "equipamentos": [], "tipo_falha_rotulo": "Desligamento de usina", "geracao_parou": True,
         "inicio": "2026-11-06T06:00:00-03:00", "normalizado_em": "2026-11-06T18:00:00-03:00"},
        {"registro": 3, "os": "102", "cliente": "Cliente X", "usina": "U", "usina_codigo": "CLI-U100", "normalizada": True,
         "equipamentos": [], "tipo_falha_rotulo": "Falha de comunicação", "geracao_parou": False,
         "inicio": "2026-11-02T00:00:00-03:00", "normalizado_em": "2026-11-02T23:00:00-03:00"}]
    aberta = {"registro": "9", "situacao": "andamento", "os": "", "fora": 100, "inicio": agora.replace(day=8, hour=6), "cliente": "Cliente X",
              "usina_codigo": "CLI-U100", "usina": "U", "falha": "Desligamento de usina", "equipamentos": [], "severidade": "ALTA", "operador": "",
              "tecnico": "", "fracttal": {"status": "", "pct": 0, "aberta": False}, "etapa": "aberta", "aguardando": "", "protecoes": [],
              "geracao": "sim", "acao": "", "descricao": "", "notas": []}
    monkeypatch.setattr(NO, "ler", lambda cfg, ag=None: AND.Leitura("", {"itens": brutas, "carregando": False}))
    monkeypatch.setattr(TC, "_andamento_cos", lambda cfg, ag: ([aberta, dict(aberta, registro="1")], [], []))     # a já normalizada não repete
    ls, aviso = FF.linhas_cos({}, agora)
    assert aviso == "" and [(x["OS"], x["Início"], x["Normalização"], x["Geração parou"]) for x in ls] == [
        ("", "08/11/2026 06:00", "", "sim (pelo tipo)"), ("100", "05/11/2026 06:00", "05/11/2026 13:00", "sim"),
        ("102", "02/11/2026 00:00", "02/11/2026 23:00", "não")]
    res = gerar([("U", CAB, linhas_u())], ls)
    assert [o[:3] + o[5:] for o in st(res)[0]["os"]] == [["C", "s/ nº", "UFV", "09/11 23:59 (aberta)", "A"], ["C", "100", "UG 1", "05/11 13:00", ""]]
    # sem o COS (o PC): a conta sai sem as paradas e diz por quê
    monkeypatch.setattr(NO, "ler", lambda cfg, ag=None: AND.Leitura("", None, erro="a fonte do Andamento não está ligada neste servidor"))
    assert FF.linhas_cos({}, agora) == (None, "a fonte do Andamento não está ligada neste servidor")


def test_a_tela_separa_o_bd_pesa_o_cliente_e_da_o_alcance_da_comunicacao(furos):
    """24/11/2026, Levi, na Nova Xavantina 1: a falha de comunicação do Inversor 2.4 (em aberto desde 22/06) pintava de roxo
    todo dia com furo, até o do IPOA ("é só o inversor com falha de comunicação, o resto está verde [...] tem que ter uma cor
    só para inversor"); o "Desligamento de usina" de 01 a 05/11, com 10 dos 25 inversores gerando, saía azul ("a queda foi
    parcial"; escolha dele: verde, a queda no detalhe); a barra por cliente somava dias ("tem que mostrar esse peso"; escolha
    dele: a % dos dias das usinas); e "separar BD performance e BD operações" (escolha dele: a troca no alto, a tela toda)."""
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    js = open(os.path.join(raiz, "nexus", "static", "coletas-furos.js"), encoding="utf-8").read()
    css = open(os.path.join(raiz, "nexus", "static", "coletas-furos.css"), encoding="utf-8").read()
    # o alcance: a ocorrência que cita inversores vale só para eles; o dia é "k" quando TODO inversor pendente foi citado
    assert "function alvoCom(p, j)" in js and "return (c[j] = n ? s : null);" in js
    assert 'var ki = !cm && !pu && pg > 0 && pgN.every(function (n) { return ci[n]; });' in js
    assert "if (ki && total) { cm = true; ki = false; }" in js               # o inversor único é a usina
    assert 'x.s = cm ? "m" : ki ? "k" : (total || !pg) ? "s" : "p";' in js
    assert '(bs.indexOf(c) >= 0 && (m.com[i] || m.comI[i][e.nome]) ? "m" : c)' in js   # no mapa, só o equipamento citado
    assert ".fr-q--k{background:var(--anomalo)}" in css and ".fr-cli-comi{background:var(--anomalo)}" in css
    # a queda parcial: com algum equipamento de geração com dado no dia, é completo; o azul é a usina toda
    assert 'if (p.eqs.some(function (e) { return isGen(e) && "oa".indexOf(e.st[k]) >= 0; })) {' in js
    # desde a revisão da rodada 5 dos casos de ETM (07/12/2026) a regra do dia explicado mora no `diaExplicado`: a usina
    # toda pela queda do COS é "e" e conta no `dJ`; a célula que só o caso de ETM explica não é queda (o teste do node em
    # test_coletas_furos_etm.py)
    assert 'x.s = "e";\n    return "e";' in js and 'if (qual === "jp") dJp++; else if (qual === "e") dJ++;' in js
    # o peso: dias com furo ÷ (usinas × dias verificados); no BD_Thopen, por carteira
    assert "var peso = function (c) { return c.cap ? c.dd / c.cap : 0; }" in js
    assert 'var campoCli = function () { return BD === "BD_Thopen" ? "carteira" : "cliente"; };' in js
    # o BD da tela: as usinas do mês só do BD escolhido, e a Fonte saiu do painel
    assert 'var BDS = ["BD_Performance", "BD_Thopen"], BD = BDS[0];' in js
    assert "PC.v = ps.filter(function (p) { return p.src === BD; });" in js and 'lista("fonte"' not in js
    html = furos.get("/t/performance/coletas/furos-de-coleta").get_data(as_text=True)
    assert 'id="fr-bds"' in html and 'id="fr-cli-titulo"' in html


def test_a_etm_aceita_equipamento_inoperante():
    """24/11/2026, Levi, na Ipixuna 1: "tento justificar ETM POA e GHI e algo trava!" — marcou o IPOA e o GHI e escolheu
    "Equipamento inoperante, fora de operação"; a tela recusou ("2 itens não aceitam esse motivo e ficaram marcados"),
    porque o motivo valia só para inversor (regra trazida da ferramenta da analista em 16/11; o servidor aceita qualquer
    motivo para qualquer item). A estação quebrada é equipamento inoperante: vale para o IPOA e o GHI também, entra no
    filtro "Com equipamento inoperante", e a recusa que sobrar diz QUAIS itens ficaram marcados."""
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    js = open(os.path.join(raiz, "nexus", "static", "coletas-furos.js"), encoding="utf-8").read()
    assert '{ k: "fora_op", l: "Equipamento inoperante, fora de operação (fica sinalizado)", ap: "both" }' in js
    assert 'var inop = p.eqs.filter(function (e) { return /[vxzp]/.test(e.st) && hasReason(getEntry(p, e.nome), "fora_op"); })' in js
    assert "recusadosN.push(t.nome)" in js and 'recusadosN.join(", ")' in js


def test_etm_com_problema_valida_a_estacao_do_mes_num_clique(tmp_path):
    """30/11/2026, Levi: "Tá dizendo aí para clicar no dia do furo [...] A gente pode ser melhor que isso [...] um botão
    para ETM com problema. E aí todos os dias que tiver furo na ETM vão ser desconsiderados, porque a gente já está de
    olho nisso". O servidor aceita o motivo novo no item inteiro do mês e por dia; a tela põe o motivo no IPOA e no GHI do
    MÊS (a entrada "@mês", sem mexer na que vale para todos os meses) e o "Desfazer" tira."""
    c = FC.Confirmacoes(str(tmp_path))
    conf, _ = c.aplicar([{"k": K + "@2026-11", "v": {"r": "etm_problema", "v": "2026-11", "o": ""}, "base": ""},
                         {"k": "BD_Performance|U|GHI", "v": {"r": "", "v": "2026-11", "o": "", "dm": {"2026-11": {"3": "etm_problema"}}}, "base": ""}], "x")
    assert conf[K + "@2026-11"]["r"] == "etm_problema" and conf["BD_Performance|U|GHI"]["dm"]["2026-11"] == {"3": "etm_problema"}
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    js = open(os.path.join(raiz, "nexus", "static", "coletas-furos.js"), encoding="utf-8").read()
    assert '{ k: "etm_problema", l: "ETM com problema, em acompanhamento (o furo da estação no mês não conta)", ap: "etm" }' in js
    assert 'mo.ap === "etm" && kindLbl(t.tipo) === "ETM"' in js                     # só o IPOA e o GHI aceitam
    assert 'CONF[k + "@" + MONTH] = { r: "", v: MONTH, o: c.o || "", t: "" };' in js     # só o mês: a de todos os meses fica
    assert 'data-a="etm"' in js and 'data-a="etm-tirar"' in js


# ── as OS de coleta da usina e o Criar OS (30/11/2026) ───────────────────────────────────────────────────────────────
class _Reg:
    """Uma OS da lista central de mentira, com os campos que o `furos_os` lê."""

    def __init__(self, folio, descricao, codigos, status_id, data, data_fim="", ativo="", atribuido_a=""):
        self.id, self.folio, self.descricao, self.codigos = int(folio) * 10, str(folio), descricao, tuple(codigos)
        self.status_id, self.data, self.data_fim, self.ativo, self.atribuido_a = status_id, data, data_fim, ativo, atribuido_a

    @property
    def status(self):
        return {1: "Em Processo", 2: "Em Verificação", 3: "Concluída", 4: "Cancelada"}.get(self.status_id, "")


class _Lista:
    def __init__(self, regs):
        self.por_folio = {r.folio: r for r in regs}
        self.por_codigo_ativo = {}
        for r in regs:
            for c in r.codigos:
                self.por_codigo_ativo.setdefault(c, []).append(r)


def _lista_de_mentira():
    return _Lista([
        _Reg(900, "[ETM] - Coleta e análise de dados", ["CLI-U100-ESTM1"], 1, "2026-09-02T12:00:00", ativo="Estação Meteorológica"),
        _Reg(901, "[Usina] - Coleta e análise de dados de geração", ["CLI-U100"], 3, "2026-10-30T12:00:00", "2026-11-03T15:00:00"),
        _Reg(902, "[Inversor 1.1] - Coleta de dados de geração", ["CLI-U100-INV1.1"], 3, "2026-10-01T12:00:00", "2026-10-05T12:00:00"),
        _Reg(903, "[Usina] - Coleta e análise de dados de geração", ["CLI-U100"], 4, "2026-11-04T12:00:00"),
        _Reg(904, "Religamento da usina", ["CLI-U100"], 1, "2026-11-04T12:00:00"),
        _Reg(905, "[Usina] - Coleta e análise de dados de geração", ["CLI-U1000"], 1, "2026-11-04T12:00:00"),
        # criada em 01/11 00:30 em Brasília = 31/10 no UTC errado; a lista grava em UTC: 01/11 03:30
        _Reg(906, "[ETM] - Coleta e análise de dados", ["CLI-U100-ESTM1"], 3, "2026-11-01T03:30:00", "2026-11-01T05:00:00"),
    ])


def test_as_os_de_coleta_da_usina_no_mes():
    """30/11/2026, Levi: "ver se tem algum OS de coleta em aberto ou que foi feito esse mês [...] criada ou finalizada
    naquele mês que a gente está observando". Aberta de qualquer data; criada ou concluída no mês; a cancelada e a OS que
    não é de coleta ficam fora; a usina é a do começo do código do ativo (CLI-U1000 não é CLI-U100)."""
    from nexus.performance.coletas import furos_os
    out = furos_os.os_de_coleta(_lista_de_mentira(), {"BD_Performance|U": "CLI-U100", "BD_Thopen|T": ""}, "2026-11")
    lst = out["BD_Performance|U"]
    assert [x["folio"] for x in lst] == ["900", "906", "901"]                  # a aberta primeiro; depois a mais nova
    assert [x["tipo"] for x in lst] == ["ETM", "ETM", "Usina"]
    assert lst[0]["aberta"] and lst[0]["criada"] == "02/09/2026" and not lst[0]["criada_no_mes"]
    assert lst[2]["concluida_no_mes"] and lst[2]["fim"] == "03/11/2026" and not lst[2]["criada_no_mes"]
    assert lst[1]["criada_no_mes"] and lst[1]["criada"] == "01/11/2026"      # a data em Brasília, não em UTC
    assert "BD_Thopen|T" not in out
    out10 = furos_os.os_de_coleta(_lista_de_mentira(), {"BD_Performance|U": "CLI-U100"}, "2026-10")
    assert [x["folio"] for x in out10["BD_Performance|U"]] == ["900", "901", "902"]


def test_o_cadastro_liga_a_aba_a_usina_e_ao_fracttal():
    from nexus.performance.coletas import furos_fonte as FF

    class Banco:
        def abas(self):
            return {"cadastro_nexus": {"de_para": {"id": "dp"}, "usinas": {"id": "us"}}}

        def linhas(self, sid):
            def r(cab, vals):
                return [{"headers": cab, "values": v} for v in vals]
            if sid == "dp":
                return r(["usina_id", "sistema", "chave_externa", "casou_por"], [
                    [14, "BD_Performance · aba", "U", "código"], [14, "Fracttal · Classificação 1", "Cliente X - Usina U - SP", ""],
                    [15, "BD_Thopen · aba", "Dupla", ""], [16, "BD_Thopen · aba", "Dupla", ""]])
            return r(["usina_id", "nome", "codigo"], [[14, "Usina U", "CLI-U100"], [15, "A", "A1"], [16, "B", "B1"]])
    liga = FF.ler_cadastro(Banco())
    assert liga == {"BD_Performance|U": {"uid": 14, "codigo": "CLI-U100", "fracttal": "Cliente X - Usina U - SP", "usina_fr": "Usina U",
                                         "nome": "Usina U"}}
    assert FF.usina_do_grupo("Thopen - Ipixuna 1 e 2 - PA") == "Ipixuna 1 e 2" and FF.usina_do_grupo("Solta") == "Solta"
    assert FF.ler_cadastro(type("Vazio", (), {"abas": lambda self: {}})()) == {}


def test_a_rota_das_os_de_coleta(furos, app):
    class ComCadastro(BancoDeMentira):
        def __init__(self):
            super().__init__()
            self.dados["c:de_para"] = [{"headers": ["usina_id", "sistema", "chave_externa"], "values": [14, "BD_Performance · aba", "U"]}]
            self.dados["c:usinas"] = [{"headers": ["usina_id", "nome", "codigo"], "values": [14, "Usina U", "CLI-U100"]}]

        def abas(self):
            out = super().abas()
            out["bd_thopen"] = {k: v for k, v in out["bd_thopen"].items() if not v["id"].startswith("c:")}
            out["cadastro_nexus"] = {"de_para": {"id": "c:de_para"}, "usinas": {"id": "c:usinas"}}
            return out
    app.config["NEXUS_COLETAS_BANCO"] = ComCadastro
    d = _dados(furos)
    u = next(p for p in d["months"]["2026-11"]["plants"] if p["usina"] == "U")
    assert u["cad"]["codigo"] == "CLI-U100"
    sem = furos.get("/t/performance/coletas/furos/r01/os?mes=2026-11").get_json()
    assert sem["ok"] is False and "servidor" in sem["aviso"]                    # no PC (e no teste) não há a lista central
    app.config["NEXUS_FUROS_OS_LISTA"] = _lista_de_mentira
    r = furos.get("/t/performance/coletas/furos/r01/os?mes=2026-11").get_json()
    assert r["ok"] and [x["folio"] for x in r["por_usina"]["BD_Performance|U"]] == ["900", "906", "901"]
    assert r["sem_codigo"] == ["BD_Thopen|T"]
    assert furos.get("/t/performance/coletas/furos/r01/os?mes=1999-01").get_json()["ok"] is False


def test_o_card_criar_os_abre_o_os_creator_preenchido():
    """30/11/2026, Levi: "um botão que a gente consiga criar uma OS de ETM ou uma OS de recoleta, de acordo com o OS
    Creator Web ali na parte da performance". As duas OS do card "Geração e ETM" do OS Creator, abertas lá com a usina do
    Fracttal, o ativo e a observação; no modo Usina (um ativo só) a observação vale sem o nome do ativo."""
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    js = open(os.path.join(raiz, "nexus", "static", "coletas-furos.js"), encoding="utf-8").read()
    assert 'nexusRota("/os/performance/criar?" + new URLSearchParams(q).toString())' in js
    assert 'frase: "coleta de dados de geracao"' in js and 'origem: "furos-de-coleta"' in js
    assert 'titulo: "[ETM] - Coleta e análise de dados"' in js and 'titulo: "[Usina] - Coleta e análise de dados de geração"' in js
    from nexus.torres.oscreator.os_creator.os_web import perf_web
    assert perf_web.ETM_TITULO == "[ETM] - Coleta e análise de dados" and perf_web.USINA_TITULO == "[Usina] - Coleta e análise de dados de geração"
    assert perf_web.FRASE_COLETA == "coleta de dados de geracao"
    perf = open(os.path.join(raiz, "nexus", "torres", "oscreator", "os_creator", "os_web", "static", "perf.js"), encoding="utf-8").read()
    assert "else if (!sugLista.length && sug.obs && (sug.modo === 'etm' || sug.modo === 'usina')) sugLista = [{ativo: '', obs: sug.obs}];" in perf
    assert "let al = !alvo ? (unicos.length === 1 ? unicos[0] : null)" in perf


def test_a_queda_que_justifica_e_branca():
    """30/11/2026, Levi: o azul da queda "tem um tom muito parecido com falha de comunicação por usina [...] bota um
    branco, que dá esse sentido de vazio". O branco é o --papel (branco nos dois temas), com contorno para o claro."""
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    css = open(os.path.join(raiz, "nexus", "static", "coletas-furos.css"), encoding="utf-8").read()
    assert ".fr-q--e{background:var(--papel);box-shadow:inset 0 0 0 1px var(--mudo)}" in css
    assert ".fr-c-e{background:var(--papel);box-shadow:inset 0 0 0 1px var(--mudo)}" in css
    assert "info-cheio" not in css


def test_a_visao_de_30_11_colunas_busca_presa_kanban_e_gaveta(furos):
    """30/11/2026, Levi: "eu quero as colunas em pé [...] os nomes vão para o eixo X [...] já vem com os valores"; "ao
    descer, eu gostaria que a barra de pesquisa ficasse no topo [...] na mesma linha daquele botão Tabela e Kanban";
    "sempre aparecesse em formato de Kanban"; e "ao clicar na usina em Kanban, ele transforma a visão em tabela, naquela
    visão feia: faça um rebranding dessa parte"."""
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    js = open(os.path.join(raiz, "nexus", "static", "coletas-furos.js"), encoding="utf-8").read()
    css = open(os.path.join(raiz, "nexus", "static", "coletas-furos.css"), encoding="utf-8").read()
    html = furos.get("/t/performance/coletas/furos-de-coleta").get_data(as_text=True)
    # as colunas: altura = o peso na escala de 0 a 100%, o valor em cima, o nome embaixo; a barra deitada saiu
    assert """<span class="fr-cg-pilha" style="height:' + (100 * peso(c)).toFixed(2) + '%"><b class="fr-cg-val gc-num">' + pct(peso(c))""" in js
    assert 'class="fr-cg-val gc-num"' in js and 'class="fr-cg-nome"' in js and "fr-cli-barra" not in js
    assert ".fr-cg-area{" in css and ".fr-cli-barra" not in css
    # a busca: fora do formulário dos filtros, na linha fixa da lista, entre o título e a troca de visão
    cab = html[html.index('class="fr-cab-linha"'):html.index('id="fr-legenda"')]
    assert cab.index('id="fr-titulo-lista"') < cab.index('id="fr-q"') < cab.index('data-visao="kanban"')
    assert 'name="q"' not in js and 'o.q = $("fr-q") ? $("fr-q").value : "";' in js
    # o Kanban abre sempre, com as causas numa linha, na ordem pedida
    assert 'var VISAO = "kanban"' in js and 'data-visao="kanban" aria-pressed="true"' in html
    assert re.search(r'<div class="fr-caixa" id="fr-caixa" hidden>', html) and '<div class="fr-kanban" id="fr-kanban"></div>' in html
    kan = js[js.index("var KAN = ["):js.index("function colunaDe(m)")]
    ordem = [kan.index(k) for k in ('"Comunicação da usina"', '"Comunicação no inversor"', '"Usina toda sem dado"', '"Parcial"', '"Só IPOA ou GHI"')]
    assert ordem == sorted(ordem) and "repeat(var(--fr-kan-n,5),minmax(0,1fr))" in css
    # o detalhe: gaveta (não <dialog> modal, por causa da moldura do card da OS), aberta do Kanban e da tabela
    assert 'id="fr-gaveta" hidden' in html and 'role="dialog" aria-modal="true"' in html and "<dialog class=\"fr-gaveta\"" not in html
    assert "abrirGaveta(b.getAttribute(\"data-abrir\"));" in js and "if (tr) abrirGaveta(tr.getAttribute(\"data-id\"));" in js
    assert 'VISAO = "tabela"; ABERTAS.add(id)' not in js and "function painel(" not in js and "fr-detalhe" not in js
    assert 'document.querySelector("dialog[open], .nexus-card-os")' in js          # o Esc fecha primeiro o que está por cima
    assert "acaoEtm(p, m, id) + mapa(p, m, id)" in js and "ocorrencias(p, m, id)" in js and "osColeta(p, m, id)" in js


# ── a leitura do COS pela metade não troca a conta inteira (16/12/2026) ──────────────────────────────────────────────
# O caso: a CPP100 com o Inversor 1.2 desligado de 15/12 05:42 a 16/12 07:25 (OS 22432, "Geração parou" = sim) saía com o
# dia 15 "pendente", e a linha do COS do mapa só com as 3 ocorrências em aberto, sem nenhuma normalizada de dezembro. O
# Nexus tinha reiniciado 7 vezes entre 08:42 e 09:28: a memória das normalizações recomeça vazia, a 1ª carga vem de 4 em 4
# páginas desde agosto, e a conta dos furos pegava a 1ª parte (sem dezembro) e ficava com ela por 10 minutos.
PARADA = dict(os="100", ini="05/11/2026 06:00", fim="05/11/2026 13:00", falha="Desligamento de cabine", eq="Cabine 1", cod="CLI-U100")
MEIA = "a 1ª leitura do COS depois do reinício do Nexus ainda está pela metade"


def _servico_dos_furos(tmp_path, *leituras):
    """A conta com o banco de mentira e o COS que devolve uma leitura por pedido (a última se repete)."""
    from nexus.performance.coletas import furos_fonte as FF
    fila, pedidos = list(leituras), []

    def ler_cos(agora):
        pedidos.append(agora)
        return fila.pop(0) if len(fila) > 1 else fila[0]
    s = FF.Servico(str(tmp_path), BancoDeMentira, ler_cos, lambda: AGORA)
    return s, pedidos


def _coberto(s):
    """O que a parada do COS explica na conta de agora: {equipamento: dias}."""
    return {n: sorted(e["cv"]) for n, e in st(s._res)[1].items() if e.get("cv")}


def test_a_leitura_do_cos_pela_metade_nao_troca_a_conta_inteira_do_dia(tmp_path):
    from nexus.performance.coletas import furos_fonte as FF
    import time
    s, _pedidos = _servico_dos_furos(tmp_path, ([cos(**PARADA)], ""), ([], MEIA, "falhou"), ([cos(**PARADA)], ""))
    s._rodar()
    inteira = _coberto(s)
    assert inteira == {"Inversor 1.1": ["4"], "Inversor 1.2": ["4"]} and s._res["fontes"]["cos"]["aviso"] == ""
    # conta inteira: só de 10 em 10 min
    s._res["_feito"] = time.time() - FF.TENTAR_DE_NOVO_S - 1
    assert not s._precisa(AGORA)
    # o Nexus reiniciou e a leitura de agora veio sem a parada: a conta do dia fica, e a tela diz por quê
    s._rodar()
    assert _coberto(s) == inteira and s.erro == ""
    aviso = s._res["fontes"]["cos"]["aviso"]
    assert MEIA in aviso and "segue com as paradas da conta de 09/11/2026 23:59" in aviso and "1 minuto" in aviso
    # e tenta de novo em 1 min, não em 10
    assert not s._precisa(AGORA)
    s._res["_feito"] = time.time() - FF.TENTAR_DE_NOVO_S - 1
    assert s._precisa(AGORA)
    # a leitura inteira voltou: a conta nova entra e o aviso some
    s._rodar()
    assert _coberto(s) == inteira and s._res["fontes"]["cos"]["aviso"] == "" and not s._res.get("_cos_falta")
    # o que ficou no disco é a conta inteira (o reinício seguinte parte dela)
    assert _coberto(FF.Servico(str(tmp_path), BancoDeMentira, lambda a: (None, "x"), lambda: AGORA)) == inteira


def test_sem_conta_inteira_do_dia_a_leitura_pela_metade_entra_avisando_e_se_refaz_em_1_minuto(tmp_path):
    from nexus.performance.coletas import furos_fonte as FF
    import time
    s, _pedidos = _servico_dos_furos(tmp_path, ([], MEIA, "falhou"), ([cos(**PARADA)], ""))
    s._rodar()                                              # nenhuma conta ainda: a tela não fica vazia
    aviso = s._res["fontes"]["cos"]["aviso"]
    assert _coberto(s) == {} and MEIA in aviso and "aparece como furo" in aviso and "1 minuto" in aviso
    s._res["_feito"] = time.time() - FF.TENTAR_DE_NOVO_S - 1
    assert s._precisa(AGORA)
    # a conta pela metade nunca segura o lugar: outra leitura pela metade refaz a conta, não a guarda
    s2, _ = _servico_dos_furos(tmp_path, ([cos(**PARADA)], MEIA, "falhou"))
    s2._rodar()
    assert _coberto(s2) == {"Inversor 1.1": ["4"], "Inversor 1.2": ["4"]}
    assert "aparece como furo" in s2._res["fontes"]["cos"]["aviso"] and s2._res["_cos_incompleta"]
    s._rodar()
    assert _coberto(s) == {"Inversor 1.1": ["4"], "Inversor 1.2": ["4"]} and s._res["fontes"]["cos"]["aviso"] == ""
    # a conta inteira de OUTRO dia também não segura: o d-1 mudou, e a coluna nova tem de entrar
    s._res["_dia"] = "2026-11-08"
    s3, _ = _servico_dos_furos(tmp_path, ([], MEIA, "falhou"))
    s3._res = s._res
    s3._rodar()
    assert _coberto(s3) == {} and s3._res["_dia"] == "2026-11-09"


def test_a_conta_espera_a_1a_carga_do_cos_terminar_quando_ja_tem_o_que_mostrar(tmp_path):
    """A 1ª carga vem em partes, e cada leitura traz a parte seguinte: com uma conta na tela, a nova espera a carga inteira
    em vez de sair com a 1ª parte. Sem conta nenhuma (a 1ª abertura) não espera: a tela não pode ficar vazia."""
    s, pedidos = _servico_dos_furos(tmp_path, ([cos(**PARADA)], ""), ([], MEIA, "carregando"), ([], MEIA, "carregando"),
                                    ([cos(**PARADA)], ""))
    s._rodar()
    s._rodar()
    assert len(pedidos) == 4 and _coberto(s) == {"Inversor 1.1": ["4"], "Inversor 1.2": ["4"]}
    assert s._res["fontes"]["cos"]["aviso"] == "" and not s._res.get("_cos_falta")
    # sem conta nenhuma: um pedido só, e a conta sai avisando
    s, pedidos = _servico_dos_furos(tmp_path / "vazia", ([], MEIA, "carregando"), ([cos(**PARADA)], ""))
    os.makedirs(tmp_path / "vazia")
    s._rodar()
    assert len(pedidos) == 1 and _coberto(s) == {} and MEIA in s._res["fontes"]["cos"]["aviso"]


def test_a_espera_da_1a_carga_tem_teto(tmp_path, monkeypatch):
    from nexus.performance.coletas import furos_fonte as FF
    s, pedidos = _servico_dos_furos(tmp_path, ([cos(**PARADA)], ""), ([], MEIA, "carregando"))
    s._rodar()
    monkeypatch.setattr(FF, "ESPERA_COS_S", 0)             # a carga que não anda não prende a conta
    s._rodar()
    assert len(pedidos) == 2 and _coberto(s) == {"Inversor 1.1": ["4"], "Inversor 1.2": ["4"]}
    assert MEIA in s._res["fontes"]["cos"]["aviso"]


def test_o_cos_que_quebra_na_leitura_tambem_nao_troca_a_conta_inteira(tmp_path):
    from nexus.performance.coletas import furos_fonte as FF
    respostas = [([cos(**PARADA)], "")]

    def ler_cos(_agora):
        if not respostas:
            raise OSError("caiu")
        return respostas.pop(0)
    s = FF.Servico(str(tmp_path), BancoDeMentira, ler_cos, lambda: AGORA)
    s._rodar()
    s._rodar()
    assert _coberto(s) == {"Inversor 1.1": ["4"], "Inversor 1.2": ["4"]} and s._res["fontes"]["cos"]["ligado"]
    assert "não consegui ler o COS (OSError)" in s._res["fontes"]["cos"]["aviso"]


def _normalizacao(registro, os_, inicio, volta):
    return {"registro": registro, "os": os_, "cliente": "Cliente X", "usina": "U", "usina_codigo": "CLI-U100", "normalizada": True,
            "equipamentos": [{"nome": "Cabine 1"}], "tipo_falha_rotulo": "Desligamento de cabine", "geracao_parou": True,
            "inicio": inicio, "normalizado_em": volta}


def test_a_leitura_do_cos_diz_se_a_1a_carga_veio_inteira(app, monkeypatch):
    """Com a memória vazia (o reinício), a 1ª leitura traz 4 páginas e para: a parada de dezembro está na 6ª. A leitura diz
    que está "carregando" (vale pedir de novo), e a seguinte traz o resto."""
    import urllib.parse
    from nexus.cos import andamento as AND
    from nexus.cos import normalizacoes as NO
    from nexus.performance.coletas import furos_fonte as FF
    import nexus.torres.cos as TC
    AND.limpar_cache()
    NO.limpar()
    app.config.update(NEXUS_COS_ANDAMENTO_URL="http://andamento.exemplo:3002", NEXUS_COS_ANDAMENTO_CHAVE="chave-de-teste",
                      NEXUS_COS_ANDAMENTO_CLIENTES="Cliente X")
    agora = dt.datetime(2026, 12, 16, 9, 0, tzinfo=dt.timezone(dt.timedelta(hours=-3)))
    itens = [_normalizacao(f"r{k}", str(100 + k), f"2026-{m:02d}-05T06:00:00-03:00", f"2026-{m:02d}-05T13:00:00-03:00")
             for k, m in enumerate((10, 10, 11, 11, 11, 12), 1)]
    cai = []

    def pedir(f, caminho, timeout=AND.TIMEOUT_S):
        desde = urllib.parse.parse_qs(urllib.parse.urlsplit(caminho).query)["desde"][0]
        k = int(desde[1:]) if desde.startswith("c") else 0
        if cai and k == 4:
            raise AND.FonteErro("o Andamento não respondeu")
        return {"versao": NO.VERSAO, "cursor": f"c{k + 1}", "mais": k + 1 < len(itens), "normalizacoes": [itens[k]]}
    monkeypatch.setattr(AND, "_pedir", pedir)
    monkeypatch.setattr(TC, "_andamento_cos", lambda cfg, ag: ([], [], []))
    try:
        ls, aviso, falta = FF.leitura_cos(app.config, agora)
        assert sorted(x["OS"] for x in ls) == ["101", "102", "103", "104"] and falta == "carregando" and aviso == MEIA
        assert FF.linhas_cos(app.config, agora)[0] and len(FF.linhas_cos(app.config, agora)) == 2      # o par de antes segue
        ls, aviso, falta = FF.leitura_cos(app.config, agora)
        assert sorted(x["OS"] for x in ls) == ["101", "102", "103", "104", "105", "106"] and (aviso, falta) == ("", "")
        # a carga que cai no meio: não adianta pedir de novo agora (a fonte espera 1 minuto), e a leitura diz o motivo
        NO.limpar()
        cai.append(1)
        assert FF.leitura_cos(app.config, agora)[2] == "carregando"      # as 4 primeiras páginas vieram
        ls, aviso, falta = FF.leitura_cos(app.config, agora)             # a 5ª caiu
        assert len(ls) == 4 and falta == "falhou" and aviso.startswith("a 1ª leitura do COS depois do reinício do Nexus parou")
        assert "o Andamento não respondeu" in aviso
        # ligada e sem cópia nenhuma: o COS faltou (não é o PC, onde ele nunca vem)
        NO.limpar()
        monkeypatch.setattr(AND, "_pedir", lambda *a, **k: (_ for _ in ()).throw(AND.FonteErro("fora do ar")))
        assert FF.leitura_cos(app.config, agora) == (None, "fora do ar", "falhou")
    finally:
        NO.limpar()
        AND.limpar_cache()
    # o PC, sem a fonte ligada: não falta nada, a conta sai sem o COS como sempre
    assert FF.leitura_cos({}, agora) == (None, "a fonte do Andamento não está ligada neste servidor", "")


def test_no_servidor_a_conta_le_o_cos_dizendo_se_veio_inteiro_e_a_tela_pergunta_de_novo_sozinha(app, logado, tmp_path, monkeypatch):
    from nexus.performance.coletas import furos_fonte as FF
    from nexus.torres.performance import furos_tela as FT
    app.config.update(NEXUS_COLETAS_BANCO=BancoDeMentira, NEXUS_COLETAS_TMP=str(tmp_path), NEXUS_FUROS_RELOGIO=lambda: AGORA)
    leituras = [([cos(**PARADA)], "", ""), ([], MEIA, "falhou")]
    monkeypatch.setattr(FF, "leitura_cos", lambda cfg, agora: leituras[0])
    assert FT.servico(app)._ler_cos(AGORA) == leituras[0]
    d = _dados(logado)
    assert d["de_novo_em"] == 0 and d["fontes"]["cos"]["aviso"] == ""
    # a leitura seguinte vem pela metade: a conta do dia fica, e a resposta diz à tela para perguntar de novo em 1 minuto
    leituras.pop(0)
    FT.servico(app).refazer()
    d = _dados(logado)
    assert d["de_novo_em"] == FF.TENTAR_DE_NOVO_S and "segue com as paradas da conta de" in d["fontes"]["cos"]["aviso"]
    assert "cv" in next(e for e in d["months"]["2026-11"]["plants"][0]["eqs"] if e["nome"] == "Inversor 1.1")
    assert not any(k.startswith("_") for k in d)
    js = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nexus", "static", "coletas-furos.js"),
              encoding="utf-8").read()
    assert "else if (d.de_novo_em) setTimeout(carregar, (d.de_novo_em + 5) * 1000);" in js


# ── o período dentro do mês (17/12/2026) ────────────────────────────────────────────────
def _trecho_js(js, nome):
    """O corpo de uma `function nome(...) {...}` do coletas-furos.js, pelas chaves."""
    i = js.index("function " + nome + "(")
    k = js.index("{", i)
    n = 0
    for j in range(k, len(js)):
        n += {"{": 1, "}": -1}.get(js[j], 0)
        if n == 0:
            return js[i:j + 1]
    raise AssertionError(nome)


def test_o_periodo_abre_no_mes_inteiro_e_o_dia_fora_dele_nao_conta():
    """Levi, 17/12/2026: "selecionar o período que a pessoa vai analisar os furos de coleta [...] Sempre selecionado todos os
    dias do mês, porém se a pessoa quiser ver o dia 15, ela consegue"."""
    import json, os, shutil, subprocess
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    js = open(os.path.join(raiz, "nexus", "static", "coletas-furos.js"), encoding="utf-8").read()
    # os dois campos de data ao lado do mês, digitáveis, presos ao mês; nada guardado (abre sempre no mês inteiro)
    assert 'type="date" name="de"' in js and 'name="ate"' in js and "var PER = { de: 0, ate: 0 };" in js
    assert 'MONTH = e.target.value; PER = { de: 0, ate: 0 }; applyOS();' in js          # trocar o mês volta ao mês inteiro
    assert "localStorage" not in _trecho_js(js, "periodoDe") and "fr-q--fora" in js
    css = open(os.path.join(raiz, "nexus", "static", "coletas-furos.css"), encoding="utf-8").read()
    assert ".fr-per-dia{height:36px" in css and ".fr-q--fora{" in css
    if not shutil.which("node"):
        pytest.skip("sem node nesta máquina")
    script = "\n".join(_trecho_js(js, n) for n in ("ultimoDia", "periodoDe", "foraDoPeriodo")) + """
    const dias = [1, 2, 3, 4, 5];
    process.stdout.write(JSON.stringify([
      ultimoDia("2026-12"), ultimoDia("2026-11"), ultimoDia("2028-02"),
      periodoDe({de: 0, ate: 0}, 31), periodoDe({de: 15, ate: 15}, 31), periodoDe({de: 10, ate: 5}, 31), periodoDe({de: 0, ate: 40}, 30),
      foraDoPeriodo("vxoza", dias, [1, 31]), foraDoPeriodo("vxoza", dias, [3, 3]), foraDoPeriodo("vxoza", dias, [2, 4]),
    ]));
    """
    r = subprocess.run(["node", "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [31, 30, 29, [1, 31], [15, 15], [5, 10], [1, 30], "vxoza", "wwoww", "wxozw"]
