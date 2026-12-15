"""Os indicadores dos relatórios emitidos aos clientes em 2026, com os ajustes da gestão (03/12/2026; Levi, com o pacote
R00 da Gestão O&M: "Até novembro utiliza o que está nesse pacote aqui").

Tudo com dados inventados (clientes, usinas e números fictícios): o pacote de verdade fica fora do repositório.
- `aplicar`: a ordem do pacote (exclusão, sinalização, disponibilidade e potência fixadas), a Performance GRID estimada
  pela real ÷ a disponibilidade, o PR acima de 88% sinalizado e a usina sem ETM, que nunca é "falha";
- `carteira`: o bloco (a Thopen no pacote), com a disponibilidade da gestão e a do relatório;
- `linhas_kpi` e o `kpi_mes`: as linhas do pacote no livro dos KPIs, a usina do mesmo cliente sem relatório, e o pacote que
  não abre não deixa a conta do Nexus trocar o que já veio dele;
- a aba Indicadores: o peso pela potência de cada usina·mês, o acumulado sobre todos os usina·meses, a meta nos mesmos
  usina·meses da Performance GRID, o "fora" e o bloco.
"""
from datetime import date, datetime, timedelta, timezone

from nexus.comando import kpi_mes as KM
from nexus.comando import relatorios_emitidos as RE
from nexus.contratos import indicadores as I

BRT = timezone(timedelta(hours=-3))
AGORA = datetime(2026, 12, 3, 10, 0, tzinfo=BRT)


def _base(uid, mes, cliente="Solar Alfa", **k):
    d = {c: "" for c in RE.CAB_BASE}
    d.update(emitido_id=f"{uid}-{mes}", data_id_mes=int(f"{mes}01"), usina_id=uid, usina_ligada_por="de-para",
             cliente=cliente, modelo="novo", potencia_kwp=1000, geracao_kwh=100000, meta_kwh=110000, ipoa_kwh_m2=150)
    d.update(k)
    return d


def _aj(n, campo, valor="", usinas="*", ini="202601", fim="202612", cliente="Solar Alfa"):
    return {"ajuste_id": n, "cliente": cliente, "usina_ids": usinas, "data_id_ini": int(ini + "01"),
            "data_id_fim": int(fim + "01"), "campo": campo, "valor": valor, "dados_cifrados": "cf1:x", "data_id_decisao": ""}


BASE = [
    _base(901, "202601", pr_ufv_pct=80, disp_ufv_pct=98),                       # sem Performance GRID no relatório
    _base(901, "202603", pr_ufv_pct=90, pr_grid_pct=91, disp_ufv_pct=100),      # acima de 88%: falha de sensor
    _base(902, "202601", pr_ufv_pct=75, pr_grid_pct=77, disp_ufv_pct=99, ipoa_kwh_m2=0),
    _base(902, "202602", pr_ufv_pct=74, pr_grid_pct=76, disp_ufv_pct=99, ipoa_kwh_m2=0),
    _base(902, "202603", pr_ufv_pct=73, pr_grid_pct=75, disp_ufv_pct=99, ipoa_kwh_m2=0),
    _base(903, "202601", pr_ufv_pct=70, pr_grid_pct=72, disp_ufv_pct=97),
]
AJUSTES = [
    _aj(1, "excluir", usinas="903", ini="202601", fim="202602"),
    _aj(2, "flag", "ausencia_dados", usinas="901", ini="202601", fim="202601"),
    _aj(3, "disp", "100", ini="202601", fim="202603"),
    _aj(4, "potencia", "2000", usinas="902"),
    _aj(5, "nota", "só registra a decisão"),
]


def test_aplicar_segue_as_regras_do_pacote():
    reg, fora = RE.aplicar(BASE, AJUSTES)
    assert set(reg) == {(901, "2026-01"), (901, "2026-03"), (902, "2026-01"), (902, "2026-02"), (902, "2026-03")}
    # a exclusão com a usina dita vale para os meses do período mesmo sem linha no pacote
    assert fora == {(903, "2026-01"), (903, "2026-02")}
    a = reg[(901, "2026-01")]
    assert round(a["prx"], 2) == round(100 * 80 / 98, 2) and a["est"] == "disp"     # a real ÷ a disponibilidade
    assert a["disp"] == 100.0 and a["dufv"] == 98.0                                   # a da gestão; a do relatório fica
    assert a["sinal"] == "ausencia_dados"
    assert reg[(901, "2026-03")]["sinal"] == "falha_sensor"                           # acima de 88%
    # a usina sem ETM (a irradiação zerada em todos os meses) nunca é "falha"
    assert {reg[(902, m)]["sinal"] for m in ("2026-01", "2026-02", "2026-03")} == {"sem_etm"}
    assert {reg[(902, m)]["kwp"] for m in ("2026-01", "2026-02", "2026-03")} == {2000.0}   # a potência da usina inteira


def test_a_ordem_dos_ajustes_vale():
    """O ajuste de número maior vem depois: a Performance GRID fixada e depois igualada à real fica a real."""
    aj = [_aj(2, "prx_real", usinas="902"), _aj(1, "prx", "60", usinas="902")]
    reg, _ = RE.aplicar(BASE, aj)
    assert reg[(902, "2026-01")]["prx"] == 75.0
    reg, _ = RE.aplicar(BASE, [_aj(1, "prx_real", usinas="902"), _aj(2, "prx", "60", usinas="902")])
    assert reg[(902, "2026-01")]["prx"] == 60.0


def test_a_carteira_em_bloco_guarda_as_duas_disponibilidades():
    linhas = [{"carteira_id": "beta-202601", "data_id_mes": 20260101, "cliente": "Solar Beta", "usinas_qtd": 40,
               "potencia_kwp": 90000, "geracao_kwh": 1e7, "meta_kwh": 1.1e7, "pr_pct": 76.5, "pr_grid_pct": 79.0,
               "pr_meta_pct": 80.0, "disp_pct": 97.2},
              {"carteira_id": "beta-202602", "data_id_mes": 20260201, "cliente": "Solar Beta", "usinas_qtd": 40,
               "potencia_kwp": 90000, "geracao_kwh": 1e7, "meta_kwh": 1.1e7, "pr_pct": 77.0, "pr_grid_pct": 79.5,
               "pr_meta_pct": 80.0, "disp_pct": 98.0}]
    c = RE.carteira(linhas, [_aj(1, "disp", "100", cliente="Solar Beta"),
                             _aj(2, "flag", "etm_defeito", cliente="Solar Beta", ini="202602", fim="202602")])
    jan, fev = c["solar beta"]["2026-01"], c["solar beta"]["2026-02"]
    assert (jan["disp"], jan["dufv"], jan["sinal"]) == (100.0, 97.2, "")
    assert (fev["disp"], fev["dufv"], fev["sinal"]) == (100.0, 98.0, "falha_sensor")


def test_as_linhas_do_livro_dos_kpis():
    linhas = {d["kpi_id"]: d for d in RE.linhas_kpi({"base": BASE, "ajustes": AJUSTES}, "x")}
    # todas as usinas do pacote em todos os meses dele (jan a mar)
    assert set(linhas) == {f"{u}-2026{m:02d}" for u in (901, 902, 903) for m in (1, 2, 3)}
    a = linhas["901-202601"]
    assert (a["fonte"], a["pr_pct"], a["pr_exp_pct"], a["disp_pct"], a["disp_exp_pct"]) == (
        RE.FONTE, 80.0, round(100 * 80 / 98, 2), 98.0, 100.0)
    assert a["sinal_etm"] == "ausencia_dados" and a["prod_kwh"] == 100000
    assert linhas["901-202602"]["fonte"] == RE.SEM_RELATORIO and linhas["901-202602"].get("pr_pct") is None
    assert linhas["903-202601"]["fonte"] == RE.FORA and linhas["903-202603"]["fonte"] == RE.SEM_RELATORIO
    # a usina só excluída (sem linha no pacote) leva o cliente do ajuste que a excluiu
    so_fora = {d["kpi_id"]: d for d in RE.linhas_kpi({"base": BASE, "ajustes": AJUSTES + [
        _aj(9, "excluir", usinas="907", ini="202601", fim="202603", cliente="Solar Gama")]}, "x")}
    assert so_fora["907-202601"]["fonte"] == RE.FORA and so_fora["907-202601"]["cliente"] == "Solar Gama"
    assert set(linhas["901-202601"]) <= set(KM.CAB)                                     # as colunas do livro


def _conta(kpi_id, cliente="SOLAR ALFA", fonte="relatorio de performance", pr=81.0):
    l = [""] * len(KM.CAB)
    i = {c: n for n, c in enumerate(KM.CAB)}
    uid, mes = kpi_id.split("-")
    for c, v in (("kpi_id", kpi_id), ("data_id_mes", int(mes + "01")), ("usina_id", int(uid)), ("cliente", cliente),
                 ("pr_pct", pr), ("pr_exp_pct", pr), ("fonte", fonte)):
        l[i[c]] = v
    return l


def test_o_kpi_mes_poe_o_pacote_no_lugar_da_conta():
    i = {c: n for n, c in enumerate(KM.CAB)}
    novas = [_conta("901-202601"), _conta("904-202601"), _conta("905-202611"), _conta("906-202601", cliente="OUTRO")]
    out, chaves, rel = KM._com_os_emitidos(novas, [], "", None, AGORA, {"base": BASE, "ajustes": AJUSTES})
    por = {l[0]: l for l in out}
    a = por["901-202601"]
    assert a[i["fonte"]] == RE.FONTE and a[i["pr_pct"]] == 80.0
    assert a[i["cliente"]] == "SOLAR ALFA"                    # o cliente da conta, não o do pacote
    # a usina do mesmo cliente que o pacote não traz: sem relatório emitido nos meses dele
    assert por["904-202601"][i["fonte"]] == RE.SEM_RELATORIO and por["904-202601"][i["pr_pct"]] == ""
    assert por["905-202611"][i["fonte"]] == "relatorio de performance"            # novembro segue a conta do Nexus
    assert por["906-202601"][i["fonte"]] == "relatorio de performance"            # outro cliente não muda
    assert {"901-202601", "904-202601"} <= chaves and "905-202611" not in chaves
    assert rel[RE.FONTE] == 5 and rel[RE.SEM_RELATORIO] >= 1
    # o mês do pacote congelado no banco é refeito a cada volta (uma revisão do pacote muda o mês)
    banco = [dict(zip(KM.CAB, _conta("901-202601", fonte=RE.FONTE, pr=1.0)))]
    todas, _ = KM.mesclar(banco, out, AGORA.date(), trocar_sempre=chaves)
    assert {l[0]: l for l in todas}["901-202601"][i["pr_pct"]] == 80.0


def test_o_pacote_que_nao_abre_nao_deixa_a_conta_trocar_o_que_veio_dele():
    banco = [dict(zip(KM.CAB, _conta("901-202601", fonte=RE.FONTE, pr=80.0)))]
    novas = [_conta("901-202601", pr=81.0), _conta("905-202611")]
    out, chaves, rel = KM._com_os_emitidos(novas, banco, "", None, AGORA, {"base": [], "ajustes": []})
    assert [l[0] for l in out] == ["905-202611"] and chaves == set() and rel == {"protegidas": 1}

    class Falha:
        def get(self, *a, **k):
            raise ConnectionError("fora")
    out, chaves, rel = KM._com_os_emitidos(novas, banco, "http://x", Falha(), AGORA, None)
    assert [l[0] for l in out] == ["905-202611"] and rel["protegidas"] == 1 and rel["erro"]


def test_o_sla_pela_media_nao_mexe_na_linha_do_pacote():
    i = {c: n for n, c in enumerate(KM.CAB)}
    l = _conta("901-202601", fonte=RE.FONTE, pr=80.0)
    l[i["prod_kwh"]] = 1000
    paradas = [{"usina_id": 901, "inicio": datetime(2026, 1, 5, 8), "peso": 1.0}]
    assert KM.sla_pela_media([l], paradas, date(2026, 2, 1)) == 0 and l[i["pr_exp_pct"]] == 80.0


def test_a_aba_e_a_tela_falam_a_mesma_fonte():
    assert (I.EMITIDO, I.FORA, I.SEM_RELATORIO) == (RE.FONTE, RE.FORA, RE.SEM_RELATORIO)
    assert I.FONTES_DO_PACOTE == RE.FONTES_DO_PACOTE and I.SINAIS == RE.SINAIS


# ── a aba Indicadores ──────────────────────────────────────────────────────────────────────────────────────────────
ANO = {"n": 1, "ini": "2026-01-01", "fim": "2026-12-31"}
HOJE = date(2026, 3, 15)


def _m(pr, disp, kwp, prev, sinal="", fonte=I.EMITIDO):
    return {"pr": pr, "disp": disp, "fonte": fonte, "kwp": kwp, "pr_prev": prev, "sinal": sinal}


def _usinas():
    return [
        {"uid": 1, "usina": "Alfa 1", "mwp": 3.0,
         "meses": {"2026-01": _m(80.0, 98.0, 2000, 78.0), "2026-02": {"fonte": I.FORA}},
         "com_expurgo": {"2026-01": {"pr": 82.0, "disp": 100.0}}},
        {"uid": 2, "usina": "Alfa 2", "mwp": 1.0,
         "meses": {"2026-01": _m(120.0, 99.0, 1000, 80.0, sinal="falha_sensor"), "2026-02": _m(70.0, 97.0, 1000, 80.0)},
         "com_expurgo": {"2026-01": {"pr": 121.0, "disp": 100.0}, "2026-02": {"pr": 73.0, "disp": 100.0}}}]


def _montar(**k):
    return I.montar({"cliente": "Solar Alfa"}, None, ANO, _usinas(), {}, {}, {}, HOJE, {"2026-01", "2026-02"}, **k)


def _linha(out, uid, lid):
    u = next(x for x in out["usinas"] if x["uid"] == uid)
    return next(l for l in u["linhas"] if l["id"] == lid)


def test_a_aba_pondera_pela_potencia_de_cada_usina_mes():
    out = _montar()
    pr = next(l for l in out["total"] if l["id"] == "pr_exp")
    # jan: a potência do mês (2 e 1 MWp), não a do cadastro (3 e 1): (82×2 + 121×1) ÷ 3 = 95,0
    assert pr["cels"]["2026-01"]["txt"] == "95,0" and pr["cels"]["2026-02"]["txt"] == "73,0"
    # o acumulado sobre todos os usina·meses: (82×2 + 121 + 73) ÷ 4 = 89,5 (a média dos meses daria 84,0)
    assert out["resumo"]["pr"] == "89,5"
    # a Performance prevista nos mesmos usina·meses da GRID: (78×2 + 80 + 80) ÷ 4 = 79,0
    assert out["metas"]["pr"]["pct"] == 79.0
    # o PR acima de 100% do relatório emitido fica (a gestão validou), com a sinalização na dica
    c = _linha(out, 2, "pr_exp")["cels"]["2026-01"]
    assert c["txt"] == "121,0" and "falha de sensor" in c["dica"] and "Performance GRID" in c["dica"]
    # a usina·mês que a gestão tirou diz "fora", e não entra na conta
    assert _linha(out, 1, "pr_exp")["cels"]["2026-02"]["txt"] == "fora"


def test_a_carteira_em_bloco_e_o_contrato_nos_meses_dela():
    cart = {"2026-01": {"pr": 70.0, "prx": 75.0, "prm": 77.0, "disp": 100.0, "dufv": 96.0, "kwp": 5000, "sinal": "falha_sensor"}}
    out = _montar(carteira=cart)
    pr = next(l for l in out["total"] if l["id"] == "pr_exp")
    disp = next(l for l in out["total"] if l["id"] == "disp_exp")
    assert pr["cels"]["2026-01"]["txt"] == "75,0" and "carteira" in pr["cels"]["2026-01"]["dica"]
    assert disp["cels"]["2026-01"]["txt"] == "100,0" and "sem o expurgo 96,0" in disp["cels"]["2026-01"]["dica"]
    assert pr["cels"]["2026-02"]["txt"] == "73,0"                              # fev não está no bloco: as usinas
    # o acumulado (14/12/2026): o PR pesa pela geração esperada; o bloco de jan, pela das usinas do mês (2 + 1 MWp na
    # estimativa, sem a geração no teste), e não pela potência da carteira: (75×3 + 73×1) ÷ 4 = 74,5
    assert out["resumo"]["pr"] == "74,5"


def test_a_ferramenta_divide_e_junta_pela_potencia():
    """Uma linha do pacote para duas usinas do cadastro (a "Primavera" = a Primavera 1 e a 2, 03/12/2026): a potência, a
    geração e a meta pela fração; os percentuais iguais. Duas partes de uma usina somam com os percentuais pela potência."""
    from ferramentas import indicadores_emitidos as T
    #        id        data_id   uid  como  cliente  modelo  kWp   kWh    meta   disp_u disp_g pr_u  pr_m  pr_g  ipoa ipoa_m sinal
    linha = ["x-202605", 20260501, "x", "", "Solar Gama", "relatorio", 2632, 352000, 303800, 99.6, 99.6, 90.7, 78.2, 91.1, "", "", ""]
    a = T._dividir(linha, 906, "202605", 0.5)
    assert a[:3] == ["906-202605", 20260501, 906] and a[6:9] == [1316, 176000, 151900] and a[9:14] == linha[9:14]
    p1 = ["905-202606", 20260601, 905, T.PARTE, "Solar Gama", "relatorio", 1307, 142600, 141000, 99.1, 98.9, 83.3, 83.2, 84.2, "", "", ""]
    p3 = ["905-202606", 20260601, 905, T.PARTE, "Solar Gama", "relatorio", 410, 43000, 44200, 99.3, 99.1, 80.0, 75.3, 80.7, "", "", ""]
    j = T._juntar(p1, p3)
    assert j[6:9] == [1717, 185600, 185200] and j[13] == round((84.2 * 1307 + 80.7 * 410) / 1717, 2) and j[3] == T.PARTE
