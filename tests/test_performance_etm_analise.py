"""Performance › ETMs › Análise (04/12/2026): a planilha de análise de ETM da Engenharia dentro do Nexus.

Sugestão de um engenheiro da Engenharia (16/11/2026, "Planilha de Análise de ETMs"), e Levi, 04/12/2026: "Inclua essa
sugestão [...] identifica o objetivo [...], desenha, sobe". A pessoa cola (ou sobe) a série de uma ETM e a tela diz se a
estação mede direito: buracos, valores congelados, negativos, POA abaixo do GHI, e quanto ela somou por dia. Nada é
gravado. Todas as séries aqui são INVENTADAS, no formato dos arquivos reais (o cabeçalho e a forma de cada linha), com
valores de exemplo."""
import csv
import gzip
import io
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from nexus.performance.etm import analise as A

URL = "/t/performance/etm/analise"
SAME = {"Sec-Fetch-Site": "same-origin"}
RAIZ = Path(__file__).resolve().parents[1]
TEMPLATES = RAIZ / "nexus/torres/performance/templates/performance"
JS = RAIZ / "nexus/static/etm-analise.js"


def _linhas(*ls):
    return "\n".join(ls) + "\n"


# ── os formatos reais (sintéticos) ───────────────────────────────────────────────────────────────────────────────────
# 1º: dia/mês, decimal com vírgula, aspas, e o -654059,3 que o datalogger grava quando o sensor cai
F1 = _linhas(
    '"DATE";"TIME";"Chuva Acumulada";"PIR_GHI_W/m2";"PIR_POA_W/m2";"Temp. Ar"',
    '"31/10/2026";"17:44:21";"690,8";"-654059,3";"-654059,3";"25,7"',
    '"31/10/2026";"17:45:21";"690,8";"-654059,3";"-654059,3";"25,6"',
    '"31/10/2026";"17:46:21";"690,8";"12,5";"14,0";"25,6"',
    '"31/10/2026";"17:47:21";"690,8";"10,0";"11,0";"25,5"',
)
# 2º: mês/dia, AM/PM, decimal com ponto; só o GHI instantâneo ("Rad. GHI."), o POA só acumulado
F2 = _linhas(
    '"DATE";"TIME";"Chuva Acumulada";"Dir. Vento";"Irr..Albe. Acum.";"Irr..POA-RI Acum";"Irrad. GHI.Acum.";'
    '"Irrad..POA Acum.";"Rad. Albedo.";"Rad. GHI."',
    '"10/31/2026";"4:07:08 AM";"3701.4";"73.1";"242.7";"262.7";"1379.6";"1705.3";"1.2";"-2.1"',
    '"10/31/2026";"4:08:08 AM";"3701.4";"73.1";"242.7";"262.7";"1379.6";"1705.3";"1.2";"-2.1"',
    '"10/31/2026";"12:09:08 PM";"3701.4";"73.1";"242.7";"262.7";"1379.6";"1705.3";"1.2";"850.5"',
    '"10/31/2026";"1:10:08 PM";"3701.4";"73.1";"242.7";"262.7";"1379.6";"1705.3";"1.2";"840.0"',
)
# 3º: o logger com RECORD, ano primeiro, milissegundos com vírgula e MED/MAX/MIN de cada sensor
F3 = _linhas(
    "RECORD;DATE;TIME;GHI_TORRE_IRRAD_MED;GHI_TORRE_IRRAD_MAX;GHI_TORRE_IRRAD_MIN;POA_IRRADIANCIA_MED;"
    "POA_IRRADIANCIA_MAX;POA_IRRADIANCIA_MIN;POA_REAR_IRRADIANCIA_MED;POA_REAR_IRRADIANCIA_MAX;"
    "POA_REAR_IRRADIANCIA_MIN;TEMP_AR_MED",
    "1;2026/10/06;13:34:59,549;855,8206;882,98;681,93;943,0413;967,17;809,83;98,2715;101,24;76,07;0,0",
    "2;2026/10/06;13:35:59,551;850,0;870,0;700,0;940,0;960,0;800,0;97,0;99,0;75,0;0,0",
    "3;2026/10/06;13:36:59,548;845,0;860,0;690,0;930,0;950,0;790,0;96,0;98,0;74,0;0,0",
)
# 4º: os dois dias da data valem como dia e como mês (09/11 e 10/11): ambígua
F4 = _linhas(
    '"DATE";"TIME";"Chuva Acumulada";"Irrad. GHI Acum.";"Irrad. POA Acum.";"Irrad. POARI Acu";"Rad. GHI_REG1";'
    '"Rad. POA_REG1";"Rad. POARI_REG1";"Temp. Ar"',
    '"09/11/2026";"14:41:05";"0,0";"902,7";"1393,1";"294,2";"41,5";"25,5";"-1,0";"72,6"',
    '"09/11/2026";"14:42:05";"0,0";"902,9";"1393,4";"294,3";"40,0";"26,0";"-1,0";"72,5"',
    '"10/11/2026";"14:41:05";"0,0";"10,0";"12,0";"2,0";"600,0";"700,0";"80,0";"30,0"',
)
# 5º: o SCADA no formato longo (um sensor por linha), em latin-1
F5 = _linhas(
    "Nome do data point,Tempo,Valor,Processado,Comentário",
    "USN01_Solarimetrica_1 - Irradiação_Horizontal,2026/11/01 00:00:40,-0.6902811644931635,-0.7 W/m²,",
    "USN01_Solarimetrica_1 - Irradiação_Inclinada,2026/11/01 00:00:40,-0.5,-0.5 W/m²,",
    "USN01_Solarimetrica_1 - Temperatura_Modulo,2026/11/01 00:00:40,21.0,21 °C,",
    "USN01_Solarimetrica_1 - Irradiação_Horizontal,2026/11/01 00:05:40,100.0,100 W/m²,",
    "USN01_Solarimetrica_1 - Irradiação_Inclinada,2026/11/01 00:05:40,120.0,120 W/m²,",
).encode("latin-1")
# 6º: colado do Excel (tabulação), a ordem da planilha "Filtro Dados": as quatro classes do Maior, o zero e o congelado
F6 = _linhas(
    "Data\tHora\tGHI\tPOA\tPOARI",
    "15/11/2026\t10:00\t500\t600\t50",        # razão 1,2 → POA
    "15/11/2026\t10:01\t500\t400\t50",        # 0,8 → GHI
    "15/11/2026\t10:02\t500\t500\t50",        # 1 → IGUAL
    "15/11/2026\t10:03\t-5\t300\t0",          # −60 → NEGATIVO; o POARI zero é vazio
    "15/11/2026\t10:04\t0\t300\t40",          # o GHI zero é vazio: sem diferença, sem razão
)


def _serie(passo_min, horas, valores, dia="15/11/2026"):
    """Uma série colada: Data, Hora e GHI, POA e POARI iguais ao valor (só para as contas de tempo)."""
    ls = ["Data;Hora;GHI;POA;POARI"]
    for h, v in zip(horas, valores):
        ls.append(f"{dia};{h};{v};{v};{v}")
    return _linhas(*ls)


# ── a leitura de cada formato ────────────────────────────────────────────────────────────────────────────────────────
def test_f1_dia_mes_decimal_virgula_aspas_e_a_faixa_fisica():
    r = A.analisar(F1)
    L = r["leitura"]
    assert L["separador"] == "ponto e vírgula" and L["decimal"] == "vírgula" and L["formato"] == "largo"
    assert L["data"]["ordem"] == "dm" and L["data"]["ambigua"] is False
    assert r["proposta"] == {"ghi": "PIR_GHI_W/m2", "poa": "PIR_POA_W/m2", "poari": None}
    assert "Chuva Acumulada" in r["colunas"] and "DATE" not in r["colunas"]
    assert r["passo"]["segundos"] == 60 and r["passo"]["texto"] == "1 min"
    # o -654059,3 sai das contas e vai para a conta própria, com o primeiro e o último horário
    ff = r["fora_faixa"]["ghi"]
    assert ff == {"n": 2, "primeiro": "2026-10-31T17:44:21", "ultimo": "2026-10-31T17:45:21", "n_arquivo": 2}
    g = r["resumo"]["ghi"]
    assert g["leituras"] == 2 and g["media"] == pytest.approx(11.25) and g["maximo"] == 12.5 and g["minimo"] == 10.0
    assert g["congelamentos"] == 0          # o -654059,3 repetido não é congelado: está fora das contas
    assert any(p["nivel"] == "critico" and "fora da faixa física" in p["texto"] for p in r["parecer"])


def test_f2_mes_dia_am_pm_ponto_e_sem_poa_instantaneo():
    r = A.analisar(F2)
    L = r["leitura"]
    assert L["data"]["ordem"] == "md" and L["data"]["ambigua"] is False and L["decimal"] == "ponto"
    assert r["proposta"] == {"ghi": "Rad. GHI.", "poa": None, "poari": None}
    assert any("POA instantâneo" in a and "Irrad..POA Acum." in a for a in r["avisos_colunas"])
    assert L["primeira"] == "2026-10-31T04:07:08" and L["ultima"] == "2026-10-31T13:10:08"
    # sem POA, as contas dele, da Diferença, da Razão e do Maior não aparecem
    assert set(r["resumo"]) == {"ghi", "gaps"} and r["frequencia"] is None
    assert r["resumo"]["ghi"]["congelamentos"] == 1 and r["negativos"]["ghi"] == 2
    assert any(p["nivel"] == "alerta" and p["texto"].startswith("Sem POA") for p in r["parecer"])


def test_f3_ano_primeiro_milissegundos_e_med_max_min():
    r = A.analisar(F3)
    assert r["proposta"] == {"ghi": "GHI_TORRE_IRRAD_MED", "poa": "POA_IRRADIANCIA_MED",
                             "poari": "POA_REAR_IRRADIANCIA_MED"}
    assert r["leitura"]["data"]["ordem"] == "ymd"
    # 13:34:59,549 → 13:35:59,551: o passo é 1 min mesmo com os milésimos, e não há buraco
    assert r["passo"]["segundos"] == 60 and r["resumo"]["gaps"] == 0
    assert r["resumo"]["ghi"]["maximo"] == pytest.approx(855.8206)


def test_f4_data_ambigua_assume_dia_mes_e_deixa_trocar():
    r = A.analisar(F4)
    assert r["leitura"]["data"] == {"ordem": "dm", "ambigua": True, "colunas": ["DATE", "TIME"]}
    assert r["leitura"]["primeira"] == "2026-11-09T14:41:05"
    assert r["proposta"] == {"ghi": "Rad. GHI_REG1", "poa": "Rad. POA_REG1", "poari": "Rad. POARI_REG1"}
    r2 = A.analisar(F4, ordem="md")
    assert r2["leitura"]["data"]["ordem"] == "md" and r2["leitura"]["primeira"] == "2026-09-11T14:41:05"
    # a data que não é ambígua não troca
    assert A.analisar(F1, ordem="md")["leitura"]["data"]["ordem"] == "dm"


def test_f5_scada_longo_em_latin1_vira_largo_pelo_nome_do_ponto():
    r = A.analisar(F5)
    L = r["leitura"]
    assert L["formato"] == "longo" and L["codificacao"] == "latin-1" and L["separador"] == "vírgula"
    assert r["colunas"] == ["USN01_Solarimetrica_1 - Irradiação_Horizontal",
                            "USN01_Solarimetrica_1 - Irradiação_Inclinada",
                            "USN01_Solarimetrica_1 - Temperatura_Modulo"]
    assert r["proposta"] == {"ghi": "USN01_Solarimetrica_1 - Irradiação_Horizontal",
                             "poa": "USN01_Solarimetrica_1 - Irradiação_Inclinada", "poari": None}
    assert r["filtro"]["total"] == 2 and r["passo"]["segundos"] == 300
    assert r["resumo"]["poa"]["maximo"] == 120.0


def test_f6_colado_do_excel_com_tabulacao():
    r = A.analisar(F6)
    assert r["leitura"]["separador"] == "tabulação"
    assert r["proposta"] == {"ghi": "GHI", "poa": "POA", "poari": "POARI"}


def test_utf8_com_bom_e_lido():
    r = A.analisar(("﻿" + F6).encode("utf-8"))
    assert r["leitura"]["codificacao"] == "utf-8" and r["proposta"]["ghi"] == "GHI"


# ── a proposta das colunas (as regras da planilha) ───────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("colunas, esperado", [
    (["GHI_MED", "GHI_MAX", "GHI_MIN", "GHI_ACUM"], {"ghi": "GHI_MED"}),
    (["Irrad. GHI Acum.", "Rad. GHI_REG1"], {"ghi": "Rad. GHI_REG1"}),
    (["POA", "POA-RI", "POA_RI", "POARI_MAX"], {"poa": "POA", "poari": "POA-RI"}),
    (["POA_REAR_MED", "POA_REAR_MAX", "POA_MED"], {"poa": "POA_MED", "poari": "POA_REAR_MED"}),
    (["Irrad. POARI Acu", "Rad. POARI_REG1"], {"poari": "Rad. POARI_REG1"}),
    (["Irrad..POA Acum.", "Irr..POA-RI Acum"], {"poa": None, "poari": None}),
    (["X - Irradiação_Horizontal", "X - Irradiação_Inclinada"], {"ghi": "X - Irradiação_Horizontal",
                                                                 "poa": "X - Irradiação_Inclinada"}),
])
def test_proposta_das_colunas(colunas, esperado):
    p = A.propor(colunas)
    for k, v in esperado.items():
        assert p[k] == v, (k, p)


# ── as contas de cada leitura ────────────────────────────────────────────────────────────────────────────────────────
def test_zero_conta_como_vazio_e_o_maior_tem_as_quatro_classes():
    r = A.analisar(F6)
    R = r["resumo"]
    # GHI: 500, 500, 500, −5 e o zero vazio
    assert R["ghi"]["leituras"] == 4 and R["ghi"]["media"] == pytest.approx(373.75)
    assert (R["ghi"]["moda"], R["ghi"]["contagem_moda"], R["ghi"]["maximo"], R["ghi"]["minimo"]) == (500, 3, 500, -5)
    assert R["poa"]["leituras"] == 5 and R["poa"]["media"] == pytest.approx(420)
    assert (R["poa"]["moda"], R["poa"]["contagem_moda"]) == (300, 2)
    assert R["poari"]["leituras"] == 4 and R["poari"]["media"] == pytest.approx(47.5)
    # Diferença = POA − GHI e Razão = POA / GHI, só com os dois
    assert R["diferenca"]["leituras"] == 4 and R["diferenca"]["media"] == pytest.approx(76.25)
    assert (R["diferenca"]["maximo"], R["diferenca"]["minimo"]) == (305, -100)
    assert R["diferenca"]["moda"] is None and R["diferenca"]["contagem_moda"] is None      # nenhum valor se repete
    assert R["razao"]["media"] == pytest.approx(-14.25) and R["razao"]["minimo"] == pytest.approx(-60)
    F = r["frequencia"]
    assert {k: F[k]["n"] for k in ("POA", "GHI", "IGUAL", "NEGATIVO")} == {"POA": 1, "GHI": 1, "IGUAL": 1,
                                                                           "NEGATIVO": 1}
    assert F["total"] == 4 and F["POA"]["pct"] == pytest.approx(0.25)
    assert r["negativos"]["ghi"] == 1
    # o parecer escreve a porcentagem como o quadro e o CSV (uma casa): "28%" no parecer e "28,4%" no quadro, lado a
    # lado na mesma tela, parecia número diferente (visto na bancada, 04/12/2026)
    # o item leva "kpi" desde 10/12/2026: o número POA abaixo do GHI ganha a cor dele
    assert {"nivel": "critico", "kpi": "poa", "texto": "POA abaixo do GHI em 25,0% das leituras com os dois."} in r["parecer"]


def test_congelado_e_igual_a_leitura_seguinte_e_as_contas_da_diferenca_e_da_razao():
    R = A.analisar(F6)["resumo"]
    # GHI 500 = 500 = 500: duas leituras iguais à seguinte; POA 300 = 300: uma; POARI 50 = 50 = 50: duas (o zero é vazio)
    assert (R["ghi"]["congelamentos"], R["poa"]["congelamentos"], R["poari"]["congelamentos"]) == (2, 1, 2)
    assert R["diferenca"]["congelamentos"] == -1          # congelados do POA − congelados do GHI
    assert R["razao"]["congelamentos"] == pytest.approx(0.5)   # POA / GHI


def test_a_moda_empatada_e_a_que_aparece_primeiro():
    assert A._moda([7.0, 8.0, 8.0, 7.0]) == (7.0, 2)
    assert A._moda([1.0, 2.0]) == (None, None)
    assert A._moda([]) == (None, None)


def test_gap_contra_o_passo_de_1_min():
    r = A.analisar(_serie(1, ["10:00", "10:01", "10:03", "10:04"], [100, 110, 120, 130]))
    assert r["passo"]["segundos"] == 60 and r["resumo"]["gaps"] == 1
    assert r["gaps"] == [{"de": "2026-11-15T10:01:00", "ate": "2026-11-15T10:03:00", "segundos": 120,
                          "texto": "2 min"}]


def test_gap_contra_o_passo_de_5_min():
    r = A.analisar(_serie(5, ["10:00", "10:05", "10:10", "10:25", "10:30"], [100, 110, 120, 130, 140]))
    assert r["passo"] == {"segundos": 300, "texto": "5 min"}
    assert [(g["de"][11:16], g["ate"][11:16], g["texto"]) for g in r["gaps"]] == [("10:10", "10:25", "15 min")]


def test_o_parecer_diz_quantos_buracos_e_o_maior():
    r = A.analisar(_serie(1, ["10:00", "10:01", "10:02", "12:17", "12:18", "12:20"], [1, 2, 3, 4, 5, 6]))
    assert r["resumo"]["gaps"] == 2
    p = next(p for p in r["parecer"] if "buraco" in p["texto"])
    assert p["nivel"] == "critico" and p["texto"].startswith("2 buracos, o maior de 2 h 15 min")


def test_duracao_em_texto():
    assert [A.duracao(s) for s in (45, 60, 90, 300, 3600, 8100, 90000)] == \
        ["45 s", "1 min", "1 min 30 s", "5 min", "1 h", "2 h 15 min", "1 dia 1 h"]


def test_acumulado_por_dia_a_mao():
    # 1 min: GHI 1495 W/m² somados (500 + 500 + 500 − 5) → 1495 × 1 / 60000 kWh/m²
    d = A.analisar(F6)["dias"]
    assert len(d) == 1 and d[0]["dia"] == "2026-11-15" and d[0]["leituras"] == 5
    assert d[0]["ghi"] == pytest.approx(1495 / 60000) and d[0]["poa"] == pytest.approx(2100 / 60000)
    assert d[0]["poari"] == pytest.approx(190 / 60000)
    # 5 min: 600 + 600 → 1200 × 5 / 60000 = 0,1
    d = A.analisar(_serie(5, ["10:00", "10:05"], [600, 600]))["dias"]
    assert d[0]["ghi"] == pytest.approx(0.1)


def test_dia_sem_valor_do_sensor_fica_vazio_e_nao_zero():
    t = _linhas("Data;Hora;GHI;POA", "15/11/2026;10:00;500;0", "15/11/2026;10:01;510;0")
    d = A.analisar(t)["dias"][0]
    assert d["ghi"] == pytest.approx(1010 / 60000) and d["poa"] is None


# ── o filtro dos dados ───────────────────────────────────────────────────────────────────────────────────────────────
DOIS_DIAS = _linhas(
    "Data;Hora;GHI;POA",
    "15/11/2026;05:00;10;12", "15/11/2026;12:00;900;950", "15/11/2026;19:00;5;6",
    "16/11/2026;05:00;11;13", "16/11/2026;12:00;880;930", "16/11/2026;19:00;4;5",
)


def test_filtro_de_periodo_e_de_horas():
    r = A.analisar(DOIS_DIAS, de="2026-11-16")
    assert r["filtro"]["visiveis"] == 3 and r["filtro"]["total"] == 6
    assert [d["dia"] for d in r["dias"]] == ["2026-11-16"]
    r = A.analisar(DOIS_DIAS, hora_de="06:00", hora_ate="18:00")
    assert r["filtro"]["visiveis"] == 2 and r["resumo"]["ghi"]["media"] == pytest.approx(890)
    r = A.analisar(DOIS_DIAS, de="2026-11-15", ate="2026-11-15", hora_de="12:00", hora_ate="12:00")
    assert r["filtro"]["visiveis"] == 1 and r["resumo"]["ghi"]["maximo"] == 900
    # a janela que atravessa a meia-noite (19:00 até 05:00): as leituras da noite
    r = A.analisar(DOIS_DIAS, hora_de="19:00", hora_ate="05:00")
    assert r["filtro"]["visiveis"] == 4


def test_o_congelado_e_o_gap_olham_a_leitura_seguinte_mesmo_escondida():
    """Como a planilha: as fórmulas são por linha, e o filtro só esconde (a última leitura das 10:00 congelada com a das
    10:01 conta, mesmo com a das 10:01 fora da janela)."""
    t = _linhas("Data;Hora;GHI;POA", "15/11/2026;10:00;500;600", "15/11/2026;10:01;500;610",
                "15/11/2026;10:02;400;620")
    r = A.analisar(t, hora_ate="10:00")
    assert r["filtro"]["visiveis"] == 1 and r["resumo"]["ghi"]["congelamentos"] == 1


def test_filtro_que_nao_vale_e_recusado():
    with pytest.raises(A.Recusada, match="depois do fim"):
        A.analisar(DOIS_DIAS, de="2026-11-16", ate="2026-11-15")
    with pytest.raises(A.Recusada):
        A.analisar(DOIS_DIAS, hora_de="25:00")


def test_filtro_sem_leitura_diz_e_nao_inventa():
    r = A.analisar(DOIS_DIAS, de="2026-12-01")
    assert r["filtro"]["visiveis"] == 0 and r["dias"] == [] and r["resumo"]["ghi"]["media"] is None
    assert any("Nenhuma leitura" in p["texto"] for p in r["parecer"])


# ── as colunas escolhidas ────────────────────────────────────────────────────────────────────────────────────────────
def test_coluna_sem_fica_fora_das_contas():
    r = A.analisar(F6, poari="sem")
    assert r["escolha"]["poari"] is None and "poari" not in r["resumo"] and "poari" not in r["dias"][0]


def test_trocar_a_coluna():
    r = A.analisar(F6, ghi="POARI", poari="sem")
    assert r["escolha"]["ghi"] == "POARI" and r["resumo"]["ghi"]["media"] == pytest.approx(47.5)


def test_coluna_que_nao_existe_e_recusada():
    with pytest.raises(A.Recusada, match="Não achei a coluna"):
        A.analisar(F6, poa="POA DE OUTRO ARQUIVO")
    with pytest.raises(A.Recusada, match="mesma coluna"):
        A.analisar(F6, ghi="POA")


# ── o que não deu para ler ───────────────────────────────────────────────────────────────────────────────────────────
def test_linha_com_data_que_nao_existe_e_ignorada_com_o_numero_e_o_motivo():
    t = _linhas("Data;Hora;GHI;POA", "15/11/2026;10:00;500;600", "32/11/2026;10:01;500;600",
                "15/11/2026;10:02;500;600")
    r = A.analisar(t)
    assert r["filtro"]["total"] == 2 and r["leitura"]["ignoradas_total"] == 1
    ig = r["leitura"]["ignoradas"][0]
    assert ig["linha"] == 3 and "32/11/2026" in ig["motivo"]


def test_arquivo_ilegivel_diz_a_linha_e_o_motivo():
    with pytest.raises(A.Ilegivel, match="vazio"):
        A.analisar("")
    with pytest.raises(A.Ilegivel) as e:
        A.analisar(_linhas("Data;Hora;GHI", "abc;10:00;5", "def;10:01;6"))
    assert e.value.linha == 2 and "Linha 2" in str(e.value)
    with pytest.raises(A.Ilegivel) as e:
        A.analisar(_linhas("Data;Hora;GHI", "15/11/2026;99:00;5"))
    assert e.value.linha == 2 and "99:00" in str(e.value)
    with pytest.raises(A.Ilegivel, match="cabeçalho"):
        A.analisar(_linhas("Data;Hora;GHI"))


def test_valor_que_nao_e_numero_fica_vazio_e_nunca_zero():
    t = _linhas("Data;Hora;GHI;POA", "15/11/2026;10:00;NAN;600", "15/11/2026;10:01;500;600")
    r = A.analisar(t)
    assert r["resumo"]["ghi"]["leituras"] == 1 and r["resumo"]["ghi"]["minimo"] == 500
    assert r["nao_numericos"]["ghi"] == 1


def test_horario_repetido_e_fora_de_ordem():
    t = _linhas("Data;Hora;GHI", "15/11/2026;10:01;510", "15/11/2026;10:00;500", "15/11/2026;10:00;500",
                "15/11/2026;10:02;520")
    r = A.analisar(t)
    L = r["leitura"]
    assert L["fora_de_ordem"] is True and L["repetidas"] == 1 and r["filtro"]["total"] == 3
    assert L["primeira"] == "2026-11-15T10:00:00" and r["resumo"]["gaps"] == 0


# ── a curva de um dia e o arquivo para baixar ────────────────────────────────────────────────────────────────────────
def test_curva_do_dia_escolhido_e_o_ultimo_por_padrao():
    # sem dia pedido: o 1º dia com problema (10/12/2026); aqui o buraco da noite entre um dia e o outro, no dia 15
    r = A.analisar(DOIS_DIAS)
    assert r["curva"]["dia"] == "2026-11-15" and r["curva"]["por_problema"] is True and r["curva"]["buracos"]
    # sem problema nenhum, o último dia
    sem = A.analisar(_linhas("Data;Hora;GHI", "15/11/2026;00:00;1", "15/11/2026;12:00;800", "16/11/2026;00:00;1",
                             "16/11/2026;12:00;810"))
    assert sem["curva"]["dia"] == "2026-11-16" and sem["curva"]["por_problema"] is False and sem["curva"]["buracos"] == []
    r = A.analisar(DOIS_DIAS, dia="16/11/2026")
    assert r["curva"]["dia"] == "2026-11-16" and r["curva"]["dias"] == ["2026-11-15", "2026-11-16"]
    assert r["curva"]["pontos"][1] == [12 * 3600, 880.0, 930.0, None]
    r = A.analisar(DOIS_DIAS, dia="15/11/2026")
    assert r["curva"]["dia"] == "2026-11-15" and r["curva"]["pontos"][0] == [5 * 3600, 10.0, 12.0, None]


def test_o_csv_traz_o_resumo_e_os_dias():
    r = A.analisar(F6, usina="Usina Teste")
    c = r["csv"]
    assert c.startswith("Análise de ETM;Usina Teste")
    # o POA na frente do GHI (10/12/2026, Levi: "pôr sempre na frente do GHI [...] tanto nos gráficos quanto na tabela")
    assert "Resumo;POA;GHI;POARI;Diferença;Razão" in c and "Dia;POA (kWh/m²);GHI (kWh/m²);POARI (kWh/m²);Leituras" in c
    assert "Média;420;373,75;47,5;76,25;-14,25" in c
    assert "Congelamentos;1;2;2;-1;0,5" in c
    assert "15/11/2026;0,035;0,024917;0,003167;5" in c
    assert "NEGATIVO;1;25,0%" in c


@pytest.mark.parametrize("nome", ["=HIPERLINK(\"x\")", "+1", "-1+2", "@SOMA(A1)"])
def test_o_texto_digitado_no_csv_nao_vira_formula_no_excel(nome):
    linhas = list(csv.reader(io.StringIO(A.analisar(F6, usina=nome, arquivo=nome)["csv"]), delimiter=";"))
    assert linhas[0] == ["Análise de ETM", "'" + nome] and linhas[1] == ["Arquivo", "'" + nome]


# ── a revisão de 04/12/2026 (rodada 1) ───────────────────────────────────────────────────────────────────────────────
def test_o_arquivo_comprimido_da_o_mesmo_resultado_do_puro():
    """O navegador comprime o arquivo uma vez (gzip) e reenvia o comprimido a cada troca: um logger de 12 MB não sobe 12 MB
    por clique. O servidor reconhece o gzip pelos dois bytes do começo (1f 8b)."""
    puro = F6.encode("utf-8")
    assert A.analisar(gzip.compress(puro), usina="Usina Teste") == A.analisar(puro, usina="Usina Teste")
    assert A.analisar(gzip.compress(F5))["leitura"]["codificacao"] == "latin-1"


def test_o_comprimido_que_abre_grande_demais_e_recusado_sem_abrir_tudo():
    """Sem bomba de compressão: abre no máximo o teto (o mesmo do pedido sem compressão) e recusa o que passa."""
    bomba = gzip.compress(b"0" * (A.ABERTO_MAX + 1))
    assert len(bomba) < 100_000
    with pytest.raises(A.Ilegivel, match=r"passa de 25 MB aberto"):
        A.analisar(bomba)
    with pytest.raises(A.Ilegivel, match="comprimido veio quebrado"):
        A.analisar(gzip.compress(F6.encode("utf-8"))[:-12])


def test_processar_o_comprimido_o_colado_comprimido_e_o_grande_demais(logado, monkeypatch):
    from io import BytesIO
    gz = gzip.compress(F6.encode("utf-8"))
    r = logado.post(URL + "/processar", data={"arquivo": (BytesIO(gz), "dados.csv")}, headers=SAME,
                    content_type="multipart/form-data")
    j = r.get_json()
    assert r.status_code == 200 and j["arquivo"] == "dados.csv" and j["resumo"]["ghi"]["media"] == pytest.approx(373.75)
    # o texto colado também vai comprimido, e volta igual ao colado puro (sem nome de arquivo, sem codificação)
    r = logado.post(URL + "/processar", data={"arquivo": (BytesIO(gz), "texto-colado.txt"), "colado": "1"},
                    headers=SAME, content_type="multipart/form-data")
    puro = logado.post(URL + "/processar", data={"texto": F6}, headers=SAME).get_json()
    assert r.status_code == 200 and r.get_json() == puro and puro["arquivo"] == ""
    monkeypatch.setattr(A, "ABERTO_MAX", 100)
    r = logado.post(URL + "/processar", data={"arquivo": (BytesIO(gz), "dados.csv")}, headers=SAME,
                    content_type="multipart/form-data")
    assert r.status_code == 400 and "aberto" in r.get_json()["erro"]


def test_scada_com_os_pontos_em_segundos_diferentes_junta_no_mesmo_horario():
    """O horizontal às :40 e o inclinado às :43 do mesmo minuto: juntar pelo horário exato deixava cada linha com um
    sensor só (a Diferença, a Razão e o Maior vazios). Vai para o horário do ponto com mais leituras."""
    t = ["Nome do data point,Tempo,Valor,Processado,Comentário"]
    for m, (g, p) in enumerate([(500, 600), (510, 500), (520, 640)]):
        t.append(f"X - Irradiação_Horizontal,2026/11/01 10:0{m}:40,{g},,")
        t.append(f"X - Irradiação_Inclinada,2026/11/01 10:0{m}:43,{p},,")
    t.append("X - Irradiação_Inclinada,2026/11/01 10:02:44,999,,")       # o mesmo ponto de novo no horário: fica o 1º
    r = A.analisar(_linhas(*t))
    assert r["filtro"]["total"] == 3 and r["leitura"]["primeira"] == "2026-11-01T10:00:40"
    assert r["leitura"]["repetidas"] == 1 and r["resumo"]["poa"]["maximo"] == 640
    assert r["resumo"]["diferenca"]["leituras"] == 3 and r["frequencia"]["total"] == 3
    assert r["passo"]["segundos"] == 60 and r["resumo"]["gaps"] == 0
    assert not any("um sensor só" in p["texto"] for p in r["parecer"])


def test_scada_com_um_sensor_so_na_maioria_dos_horarios_avisa():
    t = ["Nome do data point,Tempo,Valor,Processado,Comentário"]
    for m in range(6):
        t.append(f"X - Irradiação_Horizontal,2026/11/01 10:0{m}:40,{500 + m},,")
    for m in (0, 5):                                                       # o inclinado só de 5 em 5 min
        t.append(f"X - Irradiação_Inclinada,2026/11/01 10:0{m}:43,600,,")
    r = A.analisar(_linhas(*t))
    assert r["filtro"]["total"] == 6 and r["resumo"]["diferenca"]["leituras"] == 2
    assert {"nivel": "alerta", "texto": "No formato do SCADA, 4 de 6 horários ficaram com um sensor só (os pontos não "
            "caem no mesmo horário): a Diferença, a Razão e o Maior só contam os horários com os dois."} in r["parecer"]


def test_a_coluna_que_so_comeca_depois_das_primeiras_leituras_e_oferecida():
    ls = ["Data;Hora;GHI;POA;POARI"]
    for k in range(700):
        ls.append(f"15/11/2026;{k // 60:02d}:{k % 60:02d};500;600;{'' if k < 600 else '50'}")
    r = A.analisar(_linhas(*ls))
    assert "POARI" in r["colunas"] and r["proposta"]["poari"] == "POARI" and r["resumo"]["poari"]["leituras"] == 100


def test_o_quadro_dos_numeros_vem_pronto_do_servidor():
    """O navegador não faz conta: as porcentagens e o somado dos dias saem daqui, com o mesmo arredondamento do parecer."""
    r = A.analisar(F6)
    q = r["quadro"]
    # empate de congelados (GHI 2, POARI 2): fica o primeiro na ordem GHI, POA, POARI; 2 das 4 leituras do GHI
    assert q["congeladas"] == {"sensor": "ghi", "nome": "GHI", "n": 2, "texto": "50,0%"}
    assert q["fora_faixa"] == {"n": 0, "n_arquivo": 0}
    assert q["poa_abaixo"] == {"texto": "25,0%", "total": 4}
    assert q["somado"]["ghi"]["dias"] == 1 and q["somado"]["ghi"]["kwh"] == pytest.approx(1495 / 60000)
    assert q["somado"]["poa"]["kwh"] == pytest.approx(2100 / 60000) and "poari" not in q["somado"]
    assert r["frequencia"]["NEGATIVO"]["texto"] == "25,0%"
    assert A.analisar(F6, poa="sem")["quadro"]["poa_abaixo"] is None


def test_o_quadro_traz_a_media_por_dia_pronta():
    """Levi, 05/12/2026 (a tela organizada): o número da frente é o kWh/m² médio por dia, não o total do período; a média
    sai daqui (soma dos dias com valor ÷ os dias com valor), e o dia sem valor do sensor não entra nela nem vira zero."""
    t = _linhas("Data;Hora;GHI;POA", "15/11/2026;12:00;600;0", "15/11/2026;12:01;600;0",
                "16/11/2026;12:00;300;700", "16/11/2026;12:01;300;700")
    s = A.analisar(t)["quadro"]["somado"]
    assert s["ghi"]["dias"] == 2 and s["ghi"]["media"] == pytest.approx((1200 + 600) / 60000 / 2)
    # o POA só tem valor no dia 16 (o zero é vazio): a média é a desse dia, não metade dela
    assert s["poa"]["dias"] == 1 and s["poa"]["media"] == pytest.approx(1400 / 60000)
    vazio = A.analisar(t, de="2026-11-17", ate="2026-11-17")["quadro"]["somado"]
    assert vazio["ghi"] == {"kwh": None, "dias": 0, "media": None}


def test_fora_da_faixa_no_filtro_e_no_arquivo_inteiro():
    r = A.analisar(F1, hora_de="17:46")
    assert r["fora_faixa"]["ghi"]["n"] == 0 and r["fora_faixa"]["ghi"]["n_arquivo"] == 2
    assert r["quadro"]["fora_faixa"] == {"n": 0, "n_arquivo": 4}
    assert "GHI;0;;;2" in r["csv"]


@pytest.mark.parametrize("codec", ["utf-16", "utf-16-be"])
def test_texto_unicode_do_excel_em_utf16_com_bom(codec):
    dados = F6.encode(codec) if codec == "utf-16" else ("﻿" + F6).encode(codec)
    r = A.analisar(dados)
    assert r["leitura"]["codificacao"] == "utf-16" and r["proposta"]["ghi"] == "GHI"
    assert r["resumo"]["ghi"]["media"] == pytest.approx(373.75)


def test_iso_com_z_ou_fuso_vale_como_escrito():
    t = _linhas("Tempo;GHI;POA", "2026-11-15T10:00:00Z;500;600", "2026-11-15T10:01:00-03:00;510;610",
                "2026-11-15 10:02:00+0000;520;620", "2026-11-15T10:03:00.250+00:00;530;630")
    r = A.analisar(t)
    assert r["leitura"]["primeira"] == "2026-11-15T10:00:00" and r["leitura"]["ultima"] == "2026-11-15T10:03:00"
    assert r["filtro"]["total"] == 4 and r["passo"]["segundos"] == 60 and r["resumo"]["gaps"] == 0


# ── a tela ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_tela_abre_para_quem_tem_a_tela_das_etms(logado):
    r = logado.get(URL)
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    # desde 09/12/2026 as abas são as da Validação de dados (a Coletas e as ETMs numa barra só, com o mesmo título)
    assert 'aria-current="page">Análise de ETM</a>' in html and '/t/performance/etm">Casos de ETM</a>' in html
    assert '/t/performance/etm/satelite">Satélite</a>' in html
    assert "lista-sugestoes.js" in html and "etm-analise.js" in html
    assert 'id="ea-arquivo"' in html and 'id="ea-texto"' in html and 'data-lista="ea-usinas"' in html
    # filtro sempre digitável (Levi, 25/11/2026): nenhum <select> na página (o do topo é da casca, no modo cliente)
    assert "<select" not in (TEMPLATES / "etm_analise.html").read_text(encoding="utf-8")


def test_a_tela_organizada_ajustes_parecer_numeros_e_abas(logado):
    """Levi, 05/12/2026: "eu quero tão organizado quanto no mockup [...] com tudo no mesmo canto [...] só cuspiu um monte
    de informação e a pessoa que se vire para entender". A entrada (que se recolhe numa linha), UMA faixa de ajustes
    (colunas, passo, filtro e o Baixar), os avisos curtos junto dela, o parecer e os números na frente, e o detalhe em
    quatro abas (uma aberta por vez, a 1ª é Por dia)."""
    html = logado.get(URL).get_data(as_text=True)
    ordem = ['id="ea-form"', 'id="ea-arq"', 'id="ea-barra"', 'id="ea-data"', 'id="ea-avisos"', 'id="ea-parecer"',
             'id="ea-kpis"', 'role="tablist"']
    pos = [html.index(x) for x in ordem]
    assert pos == sorted(pos), ordem
    # a faixa junta tudo o que ajusta a análise: nenhum desses campos fica numa seção solta
    ini = html.index('id="ea-barra"')
    barra = html[ini:html.index("</form>", ini)]
    for i in ("ea-c-ghi", "ea-c-poa", "ea-c-poari", "ea-passo", "ea-de", "ea-ate", "ea-hora-de", "ea-hora-ate",
              "ea-baixar"):
        assert f'id="{i}"' in barra, i
    # a entrada recolhida diz o arquivo e oferece a troca
    arq = html[html.index('id="ea-arq"'):html.index('id="ea-barra"')]
    assert 'id="ea-trocar"' in arq and "Trocar o arquivo" in arq
    # as quatro abas, nesta ordem, no padrão acessível (tablist, tab, tabpanel); só a 1ª aberta
    abas = re.findall(r'<button[^>]*role="tab"[^>]*>', html)
    assert [re.search(r'id="ea-aba-(\w+)"', a).group(1) for a in abas] == ["dias", "curva", "gaps", "resumo"]
    assert [t.strip() for t in re.findall(r'role="tab"[^>]*>([^<]+)', html)] == ["Por dia", "Curva do dia", "Buracos",
                                                                                 "Resumo"]
    assert 'aria-selected="true"' in abas[0]
    assert all('aria-selected="false"' in a and 'tabindex="-1"' in a for a in abas[1:])

    def painel(k):
        m = re.search(rf'<section[^>]*id="ea-p-{k}"[^>]*>', html)
        assert m and 'role="tabpanel"' in m.group(0) and f'aria-labelledby="ea-aba-{k}"' in m.group(0), k
        assert (" hidden" in m.group(0)) == (k != "dias"), k
        return html[m.start():html.index("</section>", m.start())]
    assert 'id="ea-dias-graf"' in painel("dias") and 'id="ea-dias"' in painel("dias")
    assert 'id="ea-curva-graf"' in painel("curva") and 'id="ea-dia"' in painel("curva")
    assert 'id="ea-gaps"' in painel("gaps")
    resumo = painel("resumo")
    assert 'id="ea-resumo"' in resumo and 'id="ea-freq"' in resumo and 'id="ea-fora"' in resumo
    # filtro sempre digitável (Levi, 25/11/2026)
    assert "<select" not in (TEMPLATES / "etm_analise.html").read_text(encoding="utf-8")


def test_a_aba_analise_nas_tres_paginas(app, logado, tmp_path):
    from nexus.performance import satelite_controle as SC
    # desde 09/12/2026 as abas são as da Validação de dados (a Coletas e as ETMs numa barra só, com o mesmo título)
    s = (TEMPLATES / "etm.html").read_text(encoding="utf-8")
    assert '{% include "performance/_validacao_abas.html" %}' in s
    app.config["NEXUS_ETM_SATELITE_ARQUIVO"] = str(tmp_path / "satelite.json")
    SC.limpar()
    try:
        html = logado.get("/t/performance/etm/satelite").get_data(as_text=True)
    finally:
        SC.limpar()
    assert '/t/performance/etm/analise">Análise de ETM</a>' in html
    assert re.search(r'/t/performance/etm/analise" aria-current="page">Análise de ETM</a>',
                     logado.get(URL).get_data(as_text=True))


def test_processar_o_texto_colado(logado):
    r = logado.post(URL + "/processar", data={"texto": F6, "usina": "Usina Teste"}, headers=SAME)
    assert r.status_code == 200
    j = r.get_json()
    assert j["ok"] and j["proposta"]["poa"] == "POA" and j["resumo"]["ghi"]["media"] == pytest.approx(373.75)
    assert j["usina"] == "Usina Teste"


def test_processar_o_arquivo_subido_com_as_opcoes(logado):
    from io import BytesIO
    r = logado.post(URL + "/processar", data={"arquivo": (BytesIO(F5), "scada.csv"), "poa": "sem"},
                    headers=SAME, content_type="multipart/form-data")
    assert r.status_code == 200
    j = r.get_json()
    assert j["leitura"]["formato"] == "longo" and j["escolha"]["poa"] is None and j["arquivo"] == "scada.csv"


def test_processar_o_ilegivel_diz_a_linha(logado):
    r = logado.post(URL + "/processar", data={"texto": _linhas("Data;Hora;GHI", "abc;10:00;5")}, headers=SAME)
    assert r.status_code == 400
    j = r.get_json()
    assert not j["ok"] and j["linha"] == 2 and "Linha 2" in j["erro"]


def test_processar_sem_nada_e_de_outro_site(logado):
    r = logado.post(URL + "/processar", data={}, headers=SAME)
    assert r.status_code == 400 and "Cole" in r.get_json()["erro"]
    r = logado.post(URL + "/processar", data={"texto": F6}, headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403


def test_nada_e_gravado_nem_vai_a_rede():
    """A análise é só leitura e conta: o módulo não importa o banco, o Fracttal nem o requests."""
    fonte = (RAIZ / "nexus/performance/etm/analise.py").read_text(encoding="utf-8")
    assert not re.search(r"(?m)^\s*(from|import)\s+.*\b(requests|livros|fracttal|flask)\b", fonte)


def test_os_ids_que_o_js_le_estao_na_pagina():
    """Todo id que o etm-analise.js pede existe no template (a reorganização de 05/12/2026 trocou e mudou muitos de
    lugar; o JS que pede um id que sumiu quebra a tela inteira no 1º `$(...)` nulo). Vale o id escrito inteiro, com
    qualquer prefixo, e o montado por prefixo: `$("ea-c-" + s.k)` (as colunas), `$("ea-aba-" + k)` e `$("ea-p-" + k)`
    (as abas e os painéis). Prefixo novo montado no JS tem de entrar aqui, com a lista dele."""
    js = JS.read_text(encoding="utf-8")
    html = (TEMPLATES / "etm_analise.html").read_text(encoding="utf-8")
    ids = set(re.findall(r'\$\("([\w-]+)"\)', js)) | set(re.findall(r'getElementById\("([\w-]+)"\)', js))
    assert len(ids) > 40 and [i for i in sorted(ids) if f'id="{i}"' not in html] == []
    abas = re.findall(r'"(\w+)"', re.search(r"var ABAS = \[([^\]]*)\]", js).group(1))
    sens = re.findall(r'k: "(\w+)"', re.search(r"var SENS = \[(.*?)\];", js).group(1))
    # o POA na frente do GHI (10/12/2026); o `j` de cada um é a posição no ponto da curva, que não muda
    assert abas == ["dias", "curva", "gaps", "resumo"] and sens == ["poa", "ghi", "poari"]
    assert re.findall(r'k: "(\w+)", nome: "\w+", j: (\d)', js) == [("poa", "2"), ("ghi", "1"), ("poari", "3")]
    listas = {"ea-c-": sens, "ea-aba-": abas, "ea-p-": abas}
    assert set(re.findall(r'\$\("([\w-]+)" \+', js)) == set(listas)
    montados = [p + k for p, ks in listas.items() for k in ks]
    assert [i for i in montados if f'id="{i}"' not in html] == []


def test_o_foco_vai_ao_parecer_quando_a_entrada_se_recolhe():
    """O Analisar some com a entrada recolhida e o foco cairia no <body>: o título do parecer o recebe (revisão de
    05/12/2026), e por isso aceita foco sem entrar na ordem do Tab."""
    html = (TEMPLATES / "etm_analise.html").read_text(encoding="utf-8")
    js = JS.read_text(encoding="utf-8")
    assert re.search(r'<h2[^>]*id="ea-h-parecer"[^>]*tabindex="-1"', html)
    # o bloco do arquivo novo, depois do desenho: recolhe a entrada e, só então, põe o foco no parecer
    bloco = js[js.index("desenhar(j, soDia);"):]
    bloco = bloco[bloco.index("if (novo) {"):]
    assert bloco.index("entradaRecolhida(true)") < bloco.index('$("ea-h-parecer").focus()') < bloco.index("\n      }")


@pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
def test_a_curva_quebra_no_vazio_e_no_buraco_no_node():
    """O navegador só desenha: a linha da curva quebra no vazio (o zero) e no buraco, com os pontos que o servidor manda."""
    r = A.analisar(F6)
    pts = r["curva"]["pontos"] + [[36000 + 600, 480.0, 500.0, 40.0]]      # 10:10, depois de um buraco de 6 min
    script = ("require(process.argv[1]); const E = globalThis.EtmAnalise;"
              "const p = JSON.parse(process.argv[2]);"
              "process.stdout.write(JSON.stringify([E.trechos(p, 1, 90), E.trechos(p, 3, 90), E.eixo(1122, 0), "
              "E.eixo(7.6, -0.4)]));")
    out = subprocess.run(["node", "-e", script, str(JS), json.dumps(pts)],
                         capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert out.returncode == 0, out.stderr
    ghi, poari, eixo, eixo_neg = json.loads(out.stdout)
    assert ghi == [[[36000, 500], [36060, 500], [36120, 500], [36180, -5]], [[36600, 480]]]
    assert poari == [[[36000, 50], [36060, 50], [36120, 50]], [[36240, 40]], [[36600, 40]]]
    # o eixo de passo redondo: 1.122 W/m² vai a 1.500 de 500 em 500; o negativo desce um passo
    assert eixo == {"topo": 1500, "fundo": 0, "passo": 500} and eixo_neg == {"topo": 8, "fundo": -2, "passo": 2}


@pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
def test_o_arquivo_que_mudou_no_disco_e_dito_no_node():
    """O navegador lê o arquivo uma vez (para comprimir); se ele mudou no disco depois de escolhido, a leitura falha com
    NotReadableError (ou NotFoundError, se sumiu): a tela diz para escolher de novo, sem o texto técnico."""
    script = ("require(process.argv[1]); const E = globalThis.EtmAnalise;"
              "process.stdout.write(JSON.stringify([E.motivoDoArquivo({name: 'NotReadableError'}), "
              "E.motivoDoArquivo({name: 'NotFoundError'}), E.motivoDoArquivo(new TypeError('x'))]));")
    out = subprocess.run(["node", "-e", script, str(JS)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert out.returncode == 0, out.stderr
    mudou, sumiu, outro = json.loads(out.stdout)
    assert mudou == sumiu == "O arquivo mudou no disco: escolha de novo."
    assert outro == "Não deu para ler o arquivo: escolha de novo."


def _no_node(chamadas: str, dados) -> list:
    """Roda as funções puras do etm-analise.js no node com `dados` (o JSON do servidor) em `D`; devolve o que `chamadas`
    (uma lista em JS) dá. O JSON vai pela entrada padrão: no Windows a linha de comando tem teto."""
    script = ("require(process.argv[1]); const E = globalThis.EtmAnalise; let t = '';"
              "process.stdin.on('data', c => t += c).on('end', () => { const D = JSON.parse(t);"
              f"process.stdout.write(JSON.stringify({chamadas})); }});")
    out = subprocess.run(["node", "-e", script, str(JS)], input=json.dumps(dados), capture_output=True, text=True,
                         encoding="utf-8", timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
def test_as_abas_andam_pelo_teclado_no_node():
    """O padrão das abas acessíveis: setas andam em volta, Home e End vão às pontas, outra tecla não muda nada."""
    r = _no_node("[[0,'ArrowRight'],[3,'ArrowRight'],[0,'ArrowLeft'],[2,'Home'],[1,'End'],[1,'Enter'],[1,'a']]"
                 ".map(x => E.proximaAba(x[0], x[1], 4))", None)
    assert r == [1, 0, 3, 0, 3, None, None]


@pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
def test_a_entrada_recolhida_numa_linha_no_node():
    """Depois de analisar, a entrada vira uma linha: o arquivo, a usina, quantas leituras e de que dia a que dia, e como
    o arquivo foi lido (sem o nome técnico da codificação)."""
    dois = A.analisar(DOIS_DIAS, usina="Usina Teste", arquivo="medicao.csv")
    colado = A.analisar(F6)
    um = A.analisar(_linhas("Data;Hora;GHI", "15/11/2026;10:00;500"))
    anos = A.analisar(_linhas("Data;Hora;GHI", "31/12/2026;23:59;5", "01/01/2027;00:00;6"))
    scada = A.analisar(F5, arquivo="scada.csv")
    r = _no_node("D.map(E.linhaDaEntrada)", [dois, colado, um, anos, scada])
    assert r[0] == {"nome": "medicao.csv", "usina": "Usina Teste", "texto": "6 leituras de 15/11 a 16/11",
                    "como": "Colunas separadas por ponto e vírgula."}
    assert r[1]["nome"] == "Texto colado" and r[1]["usina"] == "" and r[1]["texto"] == "5 leituras em 15/11"
    assert r[1]["como"] == "Colunas separadas por tabulação."          # números inteiros: sem decimal a dizer
    assert r[2]["texto"] == "1 leitura em 15/11"
    assert r[3]["texto"] == "2 leituras de 31/12/2026 a 01/01/2027"
    assert r[4]["como"].startswith("Formato do SCADA (um sensor por linha); colunas separadas por vírgula")
    assert not any("UTF" in x["como"] or "latin" in x["como"] for x in r)


@pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
def test_os_avisos_curtos_da_leitura_no_node():
    """Os avisos das colunas e da leitura ficam juntos, perto da faixa dos ajustes, curtos: o que pede atenção primeiro
    (a coluna que falta, a linha que não deu para ler, com a lista) e depois o que é só para saber."""
    sem_poa = A.analisar(F2)
    ordem = A.analisar(_linhas("Data;Hora;GHI;POA;POARI", "15/11/2026;10:01;510;5;5", "15/11/2026;10:00;500;5;5",
                               "15/11/2026;10:00;500;5;5", "15/11/2026;10:02;520;5;5", "32/11/2026;10:03;1;5;5"))
    limpo = A.analisar(F6)
    r = _no_node("D.map(E.avisosDaLeitura)", [sem_poa, ordem, limpo])
    assert r[0][0]["nivel"] == "alerta" and r[0][0]["texto"].startswith("O arquivo não tem POA instantâneo")
    assert [a["nivel"] for a in r[1]] == ["alerta", "info", "info"]
    ign, fora, rep = r[1]
    assert ign["texto"] == "1 linha não deu para ler e ficou fora." and ign["linhas"][0]["linha"] == 6
    assert "32/11/2026" in ign["linhas"][0]["motivo"] and ign["mais"] == 0
    assert fora["texto"] == "O arquivo não estava em ordem de horário: as leituras foram postas em ordem."
    assert rep["texto"] == "1 leitura com horário repetido saiu (fica a primeira)."
    assert r[2] == []


@pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
def test_os_numeros_da_frente_no_node():
    """A faixa dos números na ordem pedida (leituras, passo, buracos, congeladas, POA abaixo do GHI, fora da faixa e o
    kWh/m² médio por dia), escritos em pt-BR com os valores que o servidor mandou."""
    ls = ["Data;Hora;GHI;POA"]
    for dia, g, p in (("15/11/2026", 500, 560), ("16/11/2026", 700, 800)):
        ls += [f"{dia};{10 + k // 60:02d}:{k % 60:02d};{g + k % 2};{p + k % 2}" for k in range(60)]
    j = A.analisar(_linhas(*ls))
    vazio = A.analisar(_linhas(*ls), hora_de="20:00")
    r, v = _no_node("D.map(E.kpisDe)", [j, vazio])
    assert [k["rot"] for k in r] == ["Leituras no filtro", "Passo", "Buracos", "Congeladas", "POA abaixo do GHI",
                                     "Fora da faixa", "POA por dia", "GHI por dia"]
    k = {x["rot"]: x for x in r}
    assert k["Leituras no filtro"] == {"rot": "Leituras no filtro", "v": "120", "nota": "de 120 no arquivo", "tom": ""}
    assert k["Passo"]["v"] == j["passo"]["texto"]
    # o salto da noite entre os dois dias é o buraco (a regra fiel da planilha)
    assert k["Buracos"]["v"] == "1" and k["Buracos"]["nota"] == "o maior de " + j["maior_gap"]["texto"]
    assert k["POA abaixo do GHI"]["v"] == j["quadro"]["poa_abaixo"]["texto"]
    assert k["GHI por dia"] == {"rot": "GHI por dia", "v": "0,60", "nota": "kWh/m², média de 2 dias", "tom": ""}
    assert k["POA por dia"]["v"] == "0,68"
    kv = {x["rot"]: x for x in v}
    assert kv["Leituras no filtro"]["v"] == "0" and kv["GHI por dia"]["v"] == "—"
    assert kv["GHI por dia"]["nota"] == "sem valor no filtro" and kv["Buracos"]["nota"] == "nenhum no filtro"


def test_o_js_dos_quadros_nao_faz_conta():
    """As porcentagens e o somado vêm do servidor (`quadro`): no navegador, a conta e o arredondamento podiam sair
    diferentes do parecer."""
    js = JS.read_text(encoding="utf-8")
    corpo = js[js.index("function kpisDe(j)"):js.index("function proximaAba(")]
    sem_textos = re.sub(r'"[^"]*"', '""', corpo)              # "kWh/m²" é texto, não divisão
    assert "j.quadro" in corpo and not re.search(r"\+=|/|\*", sem_textos)
    freq = js[js.index("function frequencia(j)"):js.index("function legenda(")]
    assert "* 100" not in freq and ".texto" in freq


def test_a_troca_de_dia_nao_faz_a_pagina_pular():
    """Rodada 3 do QA visual (10/12/2026): trocar o dia da Curva redesenhava tudo e zerava a reserva de altura do
    resultado; a página encolhia 175 a 376 px e a rolagem caía. Só o dia mudou = a altura fica; o resto (arquivo novo,
    coluna, filtro) zera. A comparação é com as escolhas lidas da tela DEPOIS do desenho (o 1º pedido só manda a usina)."""
    js = JS.read_text(encoding="utf-8")
    env = js[js.index("function enviar(o, novo)"):js.index("function recalcular(")]
    assert "var soDia = !novo && !!res && semDia(o) === ultimoSemDia;" in env
    assert env.index("desenhar(j, soDia);") < env.index("ultimoSemDia = semDia(escolhas());")
    des = js[js.index("function desenhar(j, manterAltura)"):]
    des = des[:des.index("var L = j.leitura")]
    assert "if (manterAltura) R0.style.minHeight" in des and 'else R0.style.minHeight = "";' in des
    assert 'function semDia(o) { return JSON.stringify(Object.assign({}, o, {dia: ""})); }' in js
