"""Performance › ETMs › Análise lê os formatos de estação do Conversor (Performance › Coletas), 09/12/2026.

Levi: "Na parte de análise pega todos os formatos de UFV? até os que estão na parte de coletas de performance? Creio que
a parte de coletas tenha mais formatos, inclua no portifólio". Cada arquivo aqui é montado como nos testes do Conversor
(coleta API PV/tests/test_conversor_*.py), com um dia de sol de 900 W/m² no pico: 6,875 kWh/m² no POA e 5,5 no GHI."""
import datetime as dt
import io
import math
import tarfile
import zipfile

import openpyxl
import pytest

from nexus.performance.etm import analise as A

D = dt.date(2026, 11, 20)


def sol(m):
    return round(900 * math.sin(math.pi * (m - 360) / 720), 1) if 360 <= m <= 1080 else 0.0


def _dia(r):
    return {k: round(v, 3) for k, v in r["dias"][0].items() if k in ("ghi", "poa", "poari")}


def _8057():
    L = ["TIMESTAMP,RECORD,Batt_Min,T_Internal_Max,RU_air_Avg,GHI_1.Horizontal,GHI_2.Inclinado,GHI_1.Horizontal.Total,"
         "GHI_2.Inclinado.Total,T_Air_Avg,T_Module_Avg,WindSpeed_Avg"]
    tg = tp = 0.0
    for m in range(1440):
        tg += sol(m) * .8 / 60000
        tp += sol(m) / 60000
        L.append("%s %02d:%02d:00,%d,13.1,37.9,71.2,%.4f,%.4f,%.6f,%.6f,25.0,45.0,2.1"
                 % (D.isoformat(), m // 60, m % 60, 1671666 + m, sol(m) * .8, sol(m), tg, tp))
    return "\n".join(L).encode()


def _emi():
    cab = ("#Time,DST,WSP(m/s),WD,PV Temp.(degC),Amp Temp.(degC),Status,Total irradi.(W/m^2),Total irradi. 2(W/m^2),"
           "Daily irradiat(kWh/m^2),Daily irradiat 2(kWh/m^2),custom1,custom2")
    L = ["#SmartLogger SN:000000000001", "#Sensor SN:EM0300000000001", cab]
    for m in range(1435, -1, -5):                                   # da mais nova para a mais velha, como o SmartLogger
        acc = sum(sol(x) for x in range(m + 1)) / 60000
        L.append("%s %02d:%02d:00,0,1.2,180,30.0,25.0,1,%.1f,%.1f,%.3f,%.3f,--,--"
                 % (D.isoformat(), m // 60, m % 60, sol(m), sol(m) * .8, acc, acc * .8))
    return "\n".join(L).encode()


def _supervisorio_acumulado(fator=1.0, unidade="Wh/m²"):
    """O export do supervisório da Apolo: só a "Irradiação Acumulada", em J/m² apesar do nome (fator 1)."""
    L = ["Nome do data point,Tempo,Valor,Processado,Comentário"]
    for ponto, k in (("POA", 1.0), ("GHI", .8)):
        acc = 0.0
        for m in range(0, 1440, 5):
            acc += sum(sol(x) for x in range(m, m + 5)) * 60 * k / fator
            L.append('TST_ETM_A - TST_MED_Irradiação Acumulada - %s (%s),%s %02d:%02d:00,"%.4f",Não,'
                     % (ponto, unidade, D.strftime("%d/%m/%Y"), m // 60, m % 60, acc))
    return "\n".join(L).encode("latin-1")


def _datalogger_parte(minutos):
    cab = '"DATE";"TIME";"PiranometroGHI";"PiranometroIPOA";"PirGHI_Acumulado";"PirPOA_Acumulado"'
    f = lambda x: '"%s"' % ("%.1f" % x).replace(".", ",")          # noqa: E731
    linhas = [";".join(['"%s"' % D.strftime("%d/%m/%Y"), '"%02d:%02d:57"' % (m // 60, m % 60), f(sol(m) * .8), f(sol(m)),
                        f(0), f(0)]) for m in minutos]
    return "\r\n".join([cab] + linhas).encode("ascii")


def _xlsx(titulo=False, diario=False):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Dados"
    if titulo:
        ws.append(["Relatório da estação_USINA TESTE"])
    if diario:
        ws.append(["Tempo estatístico", "Irradiação global (kWh/m²)", "Rendimento PV (kWh)"])
        for d in range(1, 21):
            ws.append([dt.datetime(2026, 11, d), 5.5, 30000])
    else:
        ws.append(["Data e hora", "GHI (W/m²)", "POA (W/m²)"])
        for m in range(1440):
            ws.append([dt.datetime(D.year, D.month, D.day, m // 60, m % 60), sol(m) * .8, sol(m)])
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def test_o_8057_da_pe2_o_inclinado_e_o_poa_e_o_total_nao_entra():
    r = A.analisar(_8057())
    assert r["escolha"] == {"ghi": "GHI_1.Horizontal", "poa": "GHI_2.Inclinado", "poari": None}
    assert _dia(r) == {"ghi": 5.5, "poa": 6.875}
    assert A.propor(["GHI_1.Horizontal.Total", "GHI_2.Inclinado.Total"]) == {"ghi": None, "poa": None, "poari": None}


@pytest.mark.parametrize("empacota", ["csv", "tar.gz", "zip"])
def test_o_emi_da_huawei_com_cabecalho_de_cerquilha_e_pacote(empacota):
    dados = _emi()
    if empacota == "tar.gz":
        b = io.BytesIO()
        with tarfile.open(fileobj=b, mode="w:gz") as t:
            ti = tarfile.TarInfo("EMI_20261120.csv")
            ti.size = len(dados)
            t.addfile(ti, io.BytesIO(dados))
        dados = b.getvalue()
    elif empacota == "zip":
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("EMI_20261120.csv", dados)
        dados = b.getvalue()
    r = A.analisar(dados)
    assert r["escolha"]["poa"] == "Total irradi.(W/m^2)" and r["escolha"]["ghi"] is None
    assert _dia(r) == {"poa": 6.875} and r["passo"]["segundos"] == 300
    assert r["leitura"]["fora_de_ordem"]                              # veio da mais nova para a mais velha
    if empacota != "csv":
        assert r["leitura"]["origem"].startswith("pacote .")


@pytest.mark.parametrize("fator,unidade", [(1.0, "Wh/m²"), (3600.0, "Wh/m²"), (3.6e6, "kWh/m²")])
def test_o_supervisorio_so_com_o_acumulado_ganha_a_irradiancia_calculada(fator, unidade):
    r = A.analisar(_supervisorio_acumulado(fator, unidade))
    assert r["escolha"] == {"ghi": "GHI calculado", "poa": "POA calculado", "poari": None}
    assert _dia(r) == {"ghi": 5.5, "poa": 6.875}
    notas = r["leitura"]["notas"]
    assert len(notas) == 2 and all("só acumulado" in n for n in notas)
    assert ("J/m²" if fator == 1.0 else "Wh/m²" if fator == 3600.0 else "kWh/m²") in notas[0]


def test_o_arquivo_com_irradiancia_nao_ganha_coluna_calculada():
    r = A.analisar(_datalogger_parte(range(1440)))
    assert r["escolha"]["poa"] == "PiranometroIPOA" and not r["leitura"]["notas"]
    assert "POA calculado" not in r["colunas"]


def test_a_planilha_do_excel_com_titulo_em_cima():
    r = A.analisar(_xlsx(titulo=True))
    assert r["escolha"] == {"ghi": "GHI (W/m²)", "poa": "POA (W/m²)", "poari": None}
    assert _dia(r) == {"ghi": 5.5, "poa": 6.875}
    assert r["leitura"]["origem"] == "planilha do Excel .xlsx (aba “Dados”)" and r["leitura"]["codificacao"] is None
    assert not r["leitura"]["data"]["ambigua"]                       # a data vai com o ano primeiro


def test_o_pacote_com_as_partes_do_datalogger_vira_um_arquivo():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("ETM UFV TESTE_2.csv", _datalogger_parte(range(720, 1440)))
        z.writestr("ETM UFV TESTE_1.csv", _datalogger_parte(range(720)))
    r = A.analisar(b.getvalue())
    assert r["leitura"]["linhas"] == 1440 and r["gaps"] == [] and _dia(r) == {"ghi": 5.5, "poa": 6.875}
    assert r["leitura"]["origem"] == "pacote .zip (2 arquivos juntos)"


def test_o_pacote_com_arquivos_de_colunas_diferentes_pede_um_por_vez():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("a.csv", _datalogger_parte(range(60)))
        z.writestr("b.csv", _8057())
    with pytest.raises(A.Ilegivel, match="um de cada vez"):
        A.ler(b.getvalue())


def test_o_pacote_sem_texto_diz_o_que_falta():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("foto.jpg", b"\xff\xd8")
    with pytest.raises(A.Ilegivel, match="não tem arquivo .csv nem .txt"):
        A.ler(b.getvalue())


@pytest.mark.parametrize("arquivo", [
    "Nome da usina;Horário;Irradiação diária da usina(Wh/㎡)\n" + "\n".join(
        f"Usina Teste;2026-11-{d:02d};{5000 + d}" for d in range(1, 21)),
    "planilha",
])
def test_o_relatorio_de_um_valor_por_dia_diz_que_nao_e_serie(arquivo):
    dados = _xlsx(titulo=True, diario=True) if arquivo == "planilha" else arquivo.encode()
    with pytest.raises(A.Ilegivel, match="um valor por dia"):
        A.ler(dados)


def test_o_csv_comum_nao_muda_com_o_cabecalho_de_cerquilha():
    # a linha de cabeçalho sem "#" e a 1ª linha já sendo leitura (sem cabeçalho) passam como antes
    txt = "Data;Hora;GHI;POA\n20/11/2026;10:00;800;900\n20/11/2026;10:01;801;901\n"
    assert A.ler(txt).colunas == ["GHI", "POA"]
    sem_cab = "20/11/2026;10:00;800;900\n20/11/2026;10:01;801;901\n"
    assert A.ler(sem_cab).colunas == ["Coluna 3", "Coluna 4"]


def test_o_contador_que_nao_zera_no_dia_nao_vira_coluna_calculada():
    # o "Irrad..POA Acum." do 2º formato real (1705,3 às 4h da manhã): não zera à meia-noite, a unidade não sai do total
    # do dia; a tela segue dizendo que o arquivo não tem o POA instantâneo
    txt = "Data;Hora;Irrad. POA Acum.;GHI\n" + "\n".join(
        f"20/11/2026;{h:02d}:00;{1700 + h * 0.5:.1f};{sol(h * 60):.1f}" for h in range(24))
    r = A.analisar(txt)
    assert "POA calculado" not in r["colunas"] and not r["leitura"]["notas"]
    assert any("POA instantâneo" in a for a in r["avisos_colunas"])


@pytest.mark.skipif(not __import__("shutil").which("node"), reason="sem node nesta máquina")
def test_a_tela_diz_de_onde_veio_e_a_coluna_calculada_no_node():
    from tests.test_performance_etm_analise import _no_node
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("ETM UFV TESTE_2.csv", _datalogger_parte(range(720, 1440)))
        z.writestr("ETM UFV TESTE_1.csv", _datalogger_parte(range(720)))
    pacote, acumulado = A.analisar(b.getvalue()), A.analisar(_supervisorio_acumulado())
    linha, avisos = _no_node("[E.linhaDaEntrada(D[0]), E.avisosDaLeitura(D[1])]", [pacote, acumulado])
    assert linha["como"].startswith("Pacote .zip (2 arquivos juntos);")
    notas = [a for a in avisos if a["nivel"] == "info" and "só acumulado" in a["texto"]]
    assert len(notas) == 2
