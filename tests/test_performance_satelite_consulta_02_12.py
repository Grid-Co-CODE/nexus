"""Performance › ETMs › Satélite › Ver o satélite de uma usina (02/12/2026).

Levi, 02/12/2026: "todas as usinas que tiverem latitude, longitude, seja possível ver o dado de ETM desse dia, se tiver
[...] a gente vai colocar lá o período, escolher a usina e já vai puxar automaticamente"; e, perguntado: o servidor busca
na hora (a chave do Open-Meteo em Base › Chaves) e o histórico começa em 01/10/2026.

Nada aqui vai à rede: o Open-Meteo, o INPE e o banco são sessões falsas. O que estes testes seguram: a conta do dia do
SARAH-3 (só o dia publicado inteiro), o pixel do binário do INPE (2 bytes, a 1ª linha ao norte), a ETM crua das abas que o
de-para liga à usina (nunca o IPOA DEF), o dia preenchido pelo satélite que não passa por ETM, o período de 01/10/2026 até
ontem, e a coordenada que nunca chega à página."""
import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import pytest

from nexus.performance import satelite_consulta as SQ

URL = "/t/performance/etm/satelite"
LAT, LON = -10.123456, -45.987654           # coordenada inventada do teste


@pytest.fixture(autouse=True)
def _limpa():
    SQ._SARAH.clear()
    SQ._INPE.clear()
    SQ._INPE_DISCO["carregado"] = False
    yield
    SQ._SARAH.clear()
    SQ._INPE.clear()
    SQ._INPE_DISCO["carregado"] = False


class _Resp:
    def __init__(self, status=200, corpo=None, conteudo=b""):
        self.status_code, self._corpo, self.content = status, corpo, conteudo

    def json(self):
        return self._corpo

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class _Sessao:
    """Responde por função; guarda cada pedido (url, params, headers)."""
    def __init__(self, fn):
        self.fn, self.pedidos = fn, []

    def get(self, url, params=None, headers=None, timeout=None):
        self.pedidos.append((url, dict(params or {}), dict(headers or {})))
        return self.fn(url, params or {}, headers or {})


# ── SARAH-3 ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_dia_do_sarah3_soma_as_horas_e_tapa_so_o_buraco_pequeno():
    # como o Open-Meteo manda: as 24 horas, a noite com 0
    cheio = [(h, 500.0 if 6 <= h <= 18 else 0.0) for h in range(1, 25)]     # 13 horas de 500 W/m² = 6,5 kWh/m²
    assert SQ.dia_de_horas(cheio) == 6.5
    sem_uma = [(h, None if h == 12 else v) for h, v in cheio]     # a hora que falta = a média das vizinhas
    assert SQ.dia_de_horas(sem_uma) == 6.5
    buraco = [(h, None if h in (11, 12, 13) else v) for h, v in cheio]
    assert SQ.dia_de_horas(buraco) is None                        # buraco no meio do dia: o dia não vale
    assert SQ.dia_de_horas([]) is None


def _horas(ini: date, dias: int, ate: str, w: float = 500.0):
    """A resposta horária do Open-Meteo: de ini 00:00 por `dias` dias, com valor até `ate` (o resto None)."""
    tempos, vals = [], []
    t = datetime(ini.year, ini.month, ini.day)
    for _ in range(dias * 24):
        s = t.strftime("%Y-%m-%dT%H:%M")
        tempos.append(s)
        vals.append((w if 6 <= t.hour <= 18 else 0.0) if s <= ate else None)
        t += timedelta(hours=1)
    return {"hourly": {"time": tempos, "shortwave_radiation": vals}, "hourly_units": {"shortwave_radiation": "W/m²"}}


def test_o_sarah3_so_vale_o_dia_publicado_inteiro_e_vai_pelo_endereco_gratis_sem_chave(app):
    ini = date(2026, 11, 28)
    s = _Sessao(lambda u, p, h: _Resp(200, _horas(ini, 4, "2026-11-30T18:00")))
    with app.app_context():
        r = SQ.sarah(app.config, LAT, LON, ini, date(2026, 11, 30), sessao=s)
    assert r["dias"] == {"2026-11-28": 6.5, "2026-11-29": 6.5, "2026-11-30": None}   # 30/11 parou às 18h: não fechou
    assert r["ultimo"] == "2026-11-30T18:00"
    url, p, _ = s.pedidos[0]
    assert url == SQ.OM_GRATIS and "apikey" not in p and p["models"] == "eumetsat_sarah3"
    assert (p["latitude"], p["longitude"]) == (-10.12, -45.99)     # 2 casas (~1 km), nunca a coordenada inteira


def test_com_a_chave_vai_pelo_endereco_comercial(app):
    ini = date(2026, 11, 1)
    s = _Sessao(lambda u, p, h: _Resp(200, _horas(ini, 2, "2026-11-02T23:00")))
    app.config["NEXUS_SATELITE_OPENMETEO_CHAVE"] = "chave-de-teste-123"
    try:
        with app.app_context():
            SQ.sarah(app.config, LAT, LON, ini, ini, sessao=s)
    finally:
        app.config.pop("NEXUS_SATELITE_OPENMETEO_CHAVE", None)
    url, p, _ = s.pedidos[0]
    assert url == SQ.OM_PAGO and p["apikey"] == "chave-de-teste-123"


@pytest.mark.parametrize("resp, motivo", [
    (lambda u, p, h: (_ for _ in ()).throw(ConnectionError("sem saída")), "sem resposta"),
    (lambda u, p, h: _Resp(429, {}), "HTTP 429"),
    (lambda u, p, h: _Resp(200, {"outra": 1}), "formato"),
])
def test_o_sarah3_fora_do_ar_diz_por_que(app, resp, motivo):
    with app.app_context(), pytest.raises(SQ.ForaDoAr, match=motivo):
        SQ.sarah(app.config, LAT, LON, date(2026, 11, 1), date(2026, 11, 2), sessao=_Sessao(resp))


# ── GOES-19 e LSA SAF, pelo mesmo Open-Meteo (17/12/2026) ───────────────────────────────────────
@pytest.mark.parametrize("fonte, modelo, nome", [("goes", "noaa_goes19", "GOES-19"), ("lsa", "eumetsat_lsa_saf_msg", "LSA SAF")])
def test_o_goes19_e_o_lsa_saf_vao_pelo_mesmo_open_meteo_com_a_conta_do_sarah3(app, fonte, modelo, nome):
    ini = date(2026, 11, 28)
    s = _Sessao(lambda u, p, h: _Resp(200, _horas(ini, 4, "2026-11-30T18:00")))
    with app.app_context():
        r = SQ.open_meteo(app.config, LAT, LON, ini, date(2026, 11, 30), fonte, sessao=s)
        # a cópia em memória é por satélite: o SARAH-3 do mesmo ponto e período busca de novo, e cada um repete da cópia
        SQ.sarah(app.config, LAT, LON, ini, date(2026, 11, 30), sessao=s)
        SQ.open_meteo(app.config, LAT, LON, ini, date(2026, 11, 30), fonte, sessao=s)
    assert r["dias"] == {"2026-11-28": 6.5, "2026-11-29": 6.5, "2026-11-30": None} and r["ultimo"] == "2026-11-30T18:00"
    assert [p["models"] for _, p, _ in s.pedidos] == [modelo, "eumetsat_sarah3"]
    url, p, _ = s.pedidos[0]
    assert url == SQ.OM_GRATIS and (p["latitude"], p["longitude"]) == (-10.12, -45.99)     # 2 casas, como o SARAH-3
    with app.app_context(), pytest.raises(SQ.ForaDoAr, match=f"{nome} .Open-Meteo. recusou: HTTP 429"):
        SQ.open_meteo(app.config, LAT, LON, date(2026, 11, 1), date(2026, 11, 2), fonte, sessao=_Sessao(lambda u, p, h: _Resp(429, {})))


def test_os_outros_satelites_entram_como_colunas_e_nao_mexem_no_preenchimento():
    ini = fim = date(2026, 11, 1)
    medida = {"2026-11-01": {"ipoa": 6.1, "ghi": 5.9}}
    base = SQ.montar({"2026-11-01": 6.0}, {}, medida, "2026-11-01", ini, fim)
    com = SQ.montar({"2026-11-01": 6.0}, {}, medida, "2026-11-01", ini, fim, extras={"goes": {"2026-11-01": 6.1}, "lsa": {}})
    # o IPOA igual ao GOES-19 NÃO vira "preenchido pelo satélite": a régua segue só com SARAH-3 e INPE
    assert com[0]["goes"] == 6.1 and com[0]["lsa"] is None and com[0]["etm_ipoa"] == 6.1 and not com[0]["preenchido_por_satelite"]
    assert {k: v for k, v in com[0].items() if k not in ("goes", "lsa")} == base[0] and "goes" not in base[0]


# ── INPE ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_pixel_do_inpe_conta_a_1a_linha_ao_norte():
    assert SQ.pixel(21.96, -100.0) == (0, 0)
    assert SQ.pixel(-50.0, -100.0) == (1799, 0)
    assert SQ.pixel(-10.0, -50.0) == (799, 1250)
    assert SQ.pixel(30.0, -45.0) is None and SQ.pixel(-10.0, -20.0) is None      # a grade vai até lon -28


def test_o_inpe_le_so_os_2_bytes_do_pixel_e_guarda_em_disco(app, tmp_path):
    app.config["NEXUS_DADOS"] = str(tmp_path)
    i, j = SQ.pixel(LAT, LON)
    off = (i * SQ.N + j) * 2

    def responde(url, p, h):
        if url.endswith("S11167031_202610210000.bin"):
            return _Resp(404)
        assert h["Range"] == f"bytes={off}-{off + 1}"
        return _Resp(206, conteudo=(2750).to_bytes(2, "little", signed=True))
    s = _Sessao(responde)
    try:
        r = SQ.inpe(app.config, LAT, LON, date(2026, 10, 20), date(2026, 10, 22), sessao=s)
    finally:
        app.config.pop("NEXUS_DADOS", None)
    assert r["2026-10-20"] == {"v": 6.6, "motivo": ""}                  # 2750 × 0,0024
    assert r["2026-10-21"] == {"v": None, "motivo": "não publicado pelo INPE"}
    assert len(s.pedidos) == 3
    guardado = json.loads((tmp_path / "satelite" / "inpe_pixels.json").read_text(encoding="utf-8"))
    assert len(guardado) == 3 and all(k.endswith(f"|{i}|{j}") for k in guardado)      # o pixel, nunca a coordenada
    # 2ª vez: da memória, sem ir ao INPE
    s2 = _Sessao(lambda u, p, h: pytest.fail("foi ao INPE de novo"))
    assert SQ.inpe(app.config, LAT, LON, date(2026, 10, 20), date(2026, 10, 22), sessao=s2) == r


def test_o_inpe_que_nao_responde_para_no_1o_dia(app):
    s = _Sessao(lambda u, p, h: (_ for _ in ()).throw(ConnectionError("sem saída")))
    with pytest.raises(SQ.ForaDoAr, match="sem resposta"):
        SQ.inpe(app.config, LAT, LON, date(2026, 10, 1), date(2026, 10, 31), sessao=s)
    assert len(s.pedidos) == 1                       # não insistiu nos outros 30 dias


def test_o_inpe_fora_do_formato_nao_vira_numero(app):
    s = _Sessao(lambda u, p, h: _Resp(200, conteudo=b"<html>erro</html>"))
    with pytest.raises(SQ.ForaDoAr, match="fora do formato"):
        SQ.inpe(app.config, LAT, LON, date(2026, 10, 20), date(2026, 10, 20), sessao=s)


# ── ETM ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
DE_PARA = [
    {"sistema": "BD_Performance · aba", "chave_externa": "Usina A", "usina_id": "7"},
    {"sistema": "BD_Thopen · aba", "chave_externa": "Usina A TH", "usina_id": 7},
    {"sistema": "BD_Performance · aba", "chave_externa": "Compartilhada", "usina_id": 7},
    {"sistema": "BD_Performance · aba", "chave_externa": "Compartilhada", "usina_id": 8},
    {"sistema": "BD_Performance · coluna", "chave_externa": "Usina A", "usina_id": 7},
]


def test_as_abas_da_usina_vem_do_de_para_e_a_aba_de_2_usinas_fica_de_fora():
    assert SQ.abas_da_usina(DE_PARA, 7) == [("bd_performance", "Usina A"), ("bd_thopen", "Usina A TH")]
    assert SQ.abas_da_usina(DE_PARA, 8) == []


def test_a_etm_e_o_ipoa_e_o_ghi_crus_nunca_o_ipoa_def():
    cab = ["Data", "IPOA (kWh/m²)", "GHI (kWh/m²)", "IPOA DEF (kWh/m²)"]

    def responde(url, p, h):
        if url.endswith("/api/sheets"):
            return _Resp(200, [{"id": 1, "workbook_key": "bd_performance", "sheet_name": "Usina A"},
                               {"id": 2, "workbook_key": "bd_thopen", "sheet_name": "Usina A TH"}])
        if "/sheets/1/" in url:
            return _Resp(200, {"rows": [
                {"headers": cab, "values": ["2026-10-01", 6.512, None, 6.512]},
                {"headers": cab, "values": ["2026-10-02", None, None, 5.9]},           # o DEF é satélite: não entra
                {"headers": cab, "values": ["2026-09-30", 7.0, 6.0, 7.0]}]})           # fora do período
        return _Resp(200, {"rows": [{"headers": cab, "values": ["2026-10-02", 0, 5.4, 5.4]}]})
    r = SQ.etm("http://banco", _Sessao(responde), DE_PARA, 7, date(2026, 10, 1), date(2026, 10, 2))
    assert r["dias"] == {"2026-10-01": {"ipoa": 6.51, "ghi": None}, "2026-10-02": {"ipoa": None, "ghi": 5.4}}


def test_a_aba_que_guarda_o_poa_medido_como_ipoa_etm_tambem_entra():
    # as abas da Athon no BD_Performance (17/12/2026): "IPOA (kWh/m²) ETM" é o medido; o DEF (que pode ser satélite) não
    cab = ["Data", "IPOA (kWh/m²) ETM", "GHI (kWh/m²)", "IPOA (kWh/m²) DEF"]

    def responde(url, p, h):
        if url.endswith("/api/sheets"):
            return _Resp(200, [{"id": 1, "workbook_key": "bd_performance", "sheet_name": "Usina A"}])
        return _Resp(200, {"rows": [{"headers": cab, "values": ["2026-10-01", 8.862, 7.167, 8.862]},
                                    {"headers": cab, "values": ["2026-10-02", None, 6.178, 6.91]}]})
    r = SQ.etm("http://banco", _Sessao(responde), DE_PARA, 7, date(2026, 10, 1), date(2026, 10, 2))
    assert r["dias"] == {"2026-10-01": {"ipoa": 8.86, "ghi": 7.17}, "2026-10-02": {"ipoa": None, "ghi": 6.18}}


# ── o período e as linhas ────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("ini, fim, motivo", [
    ("2026-09-30", "2026-10-05", "começa em 01/10/2026"),
    ("2026-11-10", "2026-11-01", "depois do fim"),
    ("2026-11-01", "2026-12-02", "até ontem"),
    ("", "2026-11-01", "calendário"),
])
def test_o_periodo_vai_de_01_10_2026_ate_ontem(ini, fim, motivo):
    with pytest.raises(ValueError, match=motivo):
        SQ.periodo(ini, fim, hoje=date(2026, 12, 2))


def test_o_periodo_que_vale():
    assert SQ.periodo("2026-10-01", "2026-12-01", hoje=date(2026, 12, 2)) == (date(2026, 10, 1), date(2026, 12, 1))


def test_o_ipoa_preenchido_pelo_satelite_nao_passa_por_etm():
    sarah = {"2026-11-05": 6.0, "2026-11-06": 6.2, "2026-11-07": None}
    inpe = {"2026-11-05": {"v": 6.1, "motivo": ""}, "2026-11-06": {"v": 6.3, "motivo": ""},
            "2026-11-07": {"v": None, "motivo": "não publicado pelo INPE"}}
    medida = {"2026-11-05": {"ipoa": 6.0, "ghi": 5.0}, "2026-11-06": {"ipoa": 6.2, "ghi": None},
              "2026-11-07": {"ipoa": 7.0, "ghi": None}}
    L = SQ.montar(sarah, inpe, medida, "2026-11-06", date(2026, 11, 5), date(2026, 11, 7))
    assert [x["preenchido_por_satelite"] for x in L] == [False, True, False]   # 05/11 é antes do "desde": é a ETM
    assert L[0]["etm_ipoa"] == 6.0 and L[1]["etm_ipoa"] is None and L[2]["etm_ipoa"] == 7.0
    assert L[0]["dif_sarah_ghi"] == 0.2 and L[2]["inpe_motivo"] == "não publicado pelo INPE"
    R = SQ.resumo(L)
    assert R["preenchidos"] == 1 and R["sarah"] == {"dias": 2, "total": 12.2} and R["sarah_x_etm"] == 0.2


# ── a tela ───────────────────────────────────────────────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class _Usina:
    id: str
    nome: str
    cliente: str
    lat: float = field(default=LAT, repr=False)
    lon: float = field(default=LON, repr=False)


@pytest.fixture
def cadastro(monkeypatch, app, tmp_path):
    from nexus.performance import satelite_controle as SC
    from nexus.torres.performance import etm_satelite_tela as T
    app.config["NEXUS_ETM_SATELITE_ARQUIVO"] = str(tmp_path / "satelite.json")
    SC.limpar()
    u = _Usina("42", "Usina Teste Norte", "Cliente Teste")
    monkeypatch.setattr(T, "_usinas_com_coordenada",
                        lambda: ([{"id": 42, "nome": u.nome, "cliente": u.cliente}], {42: u}, ""))
    yield u
    SC.limpar()


def _sem_coordenada(txt: str):
    for x in (str(LAT), str(LON), "-10.12", "-45.98", "-45.99", "10,12", "45,98"):
        assert x not in txt, f"a coordenada {x} foi para a página"


def test_a_pagina_tem_a_consulta_com_a_lista_digitavel_e_sem_coordenada(app, logado, cadastro):
    html = logado.get(URL).get_data(as_text=True)
    # a lista do Nexus (lista-sugestoes.js), não o datalist do navegador (09/12/2026): o texto na lista e o id ao lado
    assert "Ver o satélite de uma usina" in html and 'data-lista="sat-c-usinas"' in html and "<datalist" not in html
    import json
    ids = json.loads(html.split('id="sat-c-usinas-id">')[1].split("</script>")[0])
    assert ids == {"Usina Teste Norte · Cliente Teste": 42}
    assert 'min="2026-10-01"' in html and 'id="sat-c-ini" type="date" min' in html
    assert "<select" not in html.split('id="sat-h-cons"')[1].split("</section>")[0]      # filtro sempre digitável
    _sem_coordenada(html)


def test_a_consulta_junta_as_fontes_e_cada_uma_que_falha_diz_por_si(app, logado, cadastro, monkeypatch):
    def sarah_fora(cfg, lat, lon, ini, fim):
        raise SQ.ForaDoAr("SARAH-3 (Open-Meteo) sem resposta (ConnectionError)")
    vistos = []

    def inpe_ok(cfg, lat, lon, ini, fim):
        vistos.append((lat, lon))
        return {"2026-11-01": {"v": 6.2, "motivo": ""}, "2026-11-02": {"v": None, "motivo": "não publicado pelo INPE"}}
    monkeypatch.setattr(SQ, "sarah", sarah_fora)
    monkeypatch.setattr(SQ, "inpe", inpe_ok)
    r = logado.get(URL + "/consulta.json?usina_id=42&ini=2026-11-01&fim=2026-11-02")
    j = r.get_json()
    assert r.status_code == 200 and j["ok"] and vistos == [(LAT, LON)]
    assert j["fontes"]["sarah"]["ok"] is False and "sem resposta" in j["fontes"]["sarah"]["erro"]
    assert j["fontes"]["inpe"]["ok"] is True
    assert [x["inpe"] for x in j["linhas"]] == [6.2, None] and j["usina"]["nome"] == "Usina Teste Norte"
    _sem_coordenada(r.get_data(as_text=True))


def test_a_tela_mostra_o_goes19_e_o_lsa_saf_e_a_legenda_liga_e_desliga(app, logado, cadastro):
    # Levi, 17/12/2026: "quero também conseguir ver pelo satélite GOES e o satélite LSA [...] tem que ter como opção também
    # para visualizar"
    html = logado.get(URL).get_data(as_text=True)
    assert '<th scope="col" class="sat-n-col">GOES-19</th><th scope="col" class="sat-n-col">LSA SAF</th>' in html
    assert "{k: 'goes', nome: 'GOES-19', cls: 'sat-s-goes', off: true}" in html and "{k: 'lsa', nome: 'LSA SAF', cls: 'sat-s-lsa', off: true}" in html
    assert "kpi('GOES-19', R.goes)" in html and "num(x.goes, 2)" in html and "b.setAttribute('aria-pressed'" in html
    import os
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    css = open(os.path.join(raiz, "nexus", "static", "etm_satelite.css"), encoding="utf-8").read()
    nx = open(os.path.join(raiz, "nexus", "static", "nexus.css"), encoding="utf-8").read()
    assert ".sat-s-goes{stroke:var(--serie-goes)" in css and ".sat-leg-b[aria-pressed=\"false\"]" in css
    assert nx.count("--serie-goes:") == 2 and nx.count("--serie-lsa:") == 2          # os dois temas
    _sem_coordenada(html)


def test_a_consulta_leva_o_goes19_e_o_lsa_saf_e_o_que_falha_diz_por_si(app, logado, cadastro, monkeypatch):
    pedidos = []

    def om(cfg, lat, lon, ini, fim, fonte="sarah", sessao=None):
        pedidos.append((fonte, lat, lon))
        if fonte == "lsa":
            raise SQ.ForaDoAr("LSA SAF (Open-Meteo) recusou: HTTP 429")
        return {"dias": {"2026-11-01": 6.4, "2026-11-02": None}, "ultimo": "2026-11-01T23:00"}
    monkeypatch.setattr(SQ, "sarah", lambda cfg, lat, lon, ini, fim: {"dias": {"2026-11-01": 6.0}, "ultimo": "2026-11-01T23:00"})
    monkeypatch.setattr(SQ, "inpe", lambda cfg, lat, lon, ini, fim: {})
    monkeypatch.setattr(SQ, "open_meteo", om)
    # sem a chave de teste a consulta não busca os dois (os testes antigos não vão à rede)
    j = logado.get(URL + "/consulta.json?usina_id=42&ini=2026-11-01&fim=2026-11-02").get_json()
    assert pedidos == [] and [x["goes"] for x in j["linhas"]] == [None, None] and j["fontes"]["goes"]["ok"] is True
    app.config["NEXUS_SATELITE_EXTRAS_TESTE"] = True
    try:
        r = logado.get(URL + "/consulta.json?usina_id=42&ini=2026-11-01&fim=2026-11-02")
    finally:
        app.config.pop("NEXUS_SATELITE_EXTRAS_TESTE", None)
    j = r.get_json()
    assert sorted(pedidos) == [("goes", LAT, LON), ("lsa", LAT, LON)]
    assert [x["goes"] for x in j["linhas"]] == [6.4, None] and [x["lsa"] for x in j["linhas"]] == [None, None]
    assert j["fontes"]["goes"] == {"ok": True, "erro": "", "ultimo": "2026-11-01T23:00"}
    assert j["fontes"]["lsa"]["ok"] is False and "HTTP 429" in j["fontes"]["lsa"]["erro"]
    assert j["resumo"]["goes"] == {"dias": 1, "total": 6.4} and j["resumo"]["lsa"] == {"dias": 0, "total": None}
    # o que a tela e o Simular PR da plataforma já liam segue igual
    assert j["linhas"][0]["sarah"] == 6.0 and set(j["linhas"][0]) >= {"dia", "sarah", "inpe", "etm_ghi", "etm_ipoa", "dif_sarah_ghi"}
    _sem_coordenada(r.get_data(as_text=True))


@pytest.mark.parametrize("q, motivo", [
    ("usina_id=42&ini=2026-09-01&fim=2026-09-05", "01/10/2026"),
    ("usina_id=999&ini=2026-11-01&fim=2026-11-02", "latitude e longitude"),
    ("usina_id=abc&ini=2026-11-01&fim=2026-11-02", "latitude e longitude"),
])
def test_a_consulta_que_nao_vale_e_recusada(app, logado, cadastro, monkeypatch, q, motivo):
    monkeypatch.setattr(SQ, "sarah", lambda *a, **k: pytest.fail("buscou sem precisar"))
    monkeypatch.setattr(SQ, "inpe", lambda *a, **k: pytest.fail("buscou sem precisar"))
    r = logado.get(URL + "/consulta.json?" + q)
    assert r.status_code == 400 and motivo in r.get_json()["texto"]


def test_a_chave_do_open_meteo_esta_em_base_chaves():
    from nexus.auth import chaves
    c = chaves.CHAVES["NEXUS_SATELITE_OPENMETEO_CHAVE"]
    assert "SARAH-3" in c["nome"] and "Open-Meteo" in c["nome"]
