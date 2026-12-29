"""A visão de Usina da Sala de controle na tela da usina do técnico (29/12/2026).

Levi: "Em minha usinas seria interessante eles conseguirem ver a visão de Usina da Sala de Controle". A potência contra a
irradiância, inversor por inversor e as quedas do mês, pela ponte só de leitura. As contas são as da Sala (`usina_hoje.py`):
em 29/12/2026 as duas deram o mesmo em 192 curvas e 1.991 inversores de verdade."""
import copy

import pytest
from test_campo_visao import banco  # noqa: F401
from test_tecnico_visao_25_12 import _tempo_real, campo, eu  # noqa: F401

from nexus.campo import perf_campo
from nexus.performance import ponte
from nexus.torres.tecnico import usina_hoje as UH

HOJE_URL = "/t/tecnico/usinas/1/hoje"


def _kw(*trechos):
    """[(de, até, kW)] em blocos de 5 min desde as 05:00."""
    s = [None] * UH.BLOCOS
    for de, ate, v in trechos:
        s[de:ate] = [v] * (ate - de)
    return s


def _inv(nome, *trechos):
    return {"nome": nome, "kw": _kw(*trechos)}


# ── as contas ──
def test_o_inversor_atrasado_nao_derruba_a_curva():
    a, b = _inv("Inversor 1", (12, 100, 50.0)), _inv("Inversor 2", (12, 98, 50.0))
    s = UH.soma([a, b])
    assert s["b"][-1] == 97 and set(s["y"]) == {100.0} and not s["fora"]          # espera quem ainda não leu


def test_quem_fica_mudo_sai_da_soma_e_a_tela_diz_quem():
    s = UH.soma([_inv("Inversor 1", (12, 100, 50.0)), _inv("Inversor 2", (12, 60, 50.0))])
    assert s["fora"] == [{"nome": "Inversor 2", "de": 60, "ate": 99}]
    c = UH.montar({"curvas": [{"inv": [_inv("Inversor 1", (12, 100, 50.0)), _inv("Inversor 2", (12, 60, 50.0))], "lido": "13:20"}]})
    assert c["curva"]["nota"] == "Inversor 2 sem leitura desde 10:00: a curva soma os outros."
    assert [(i["nome"], i["mudo"]) for i in c["inversores"]] == [("Inversor 1", False), ("Inversor 2", True)]


def test_vermelho_e_so_o_zero_com_sol():
    vivos = [_inv(f"Inversor {n}", (0, 12, 0.0), (12, 100, 50.0)) for n in (1, 2, 3)]
    parado = _inv("Inversor 4", (0, 12, 0.0), (12, 60, 50.0), (60, 100, 0.0))
    f = UH.faixas(vivos + [parado])
    assert f["Inversor 4"]["desde"] == 60 and f["Inversor 1"]["desde"] is None
    assert not [x for x in f["Inversor 1"]["t"] if x[2] == "z"]                   # antes do sol ninguém fica vermelho
    c = UH.montar({"curvas": [{"inv": vivos + [parado], "lido": "13:20"}]})
    assert c["em_zero"] == 1 and c["inversores"][3]["zero"] == "10:00"


def test_o_sensor_com_defeito_nao_entra_no_grafico():
    bom = [None] * 12 + [600.0 + k for k in range(80)]
    assert UH.irradiancia({"poa": bom, "ghi": []}) == (bom, "POA")
    assert UH.irradiancia({"poa": [0.0] * 100, "ghi": bom}) == (bom, "GHI")       # POA zerado: vale o GHI
    assert UH.irradiancia({"poa": [1018.3] * 100}) == (None, "")                  # parado no mesmo valor
    assert UH.irradiancia({"poa": [469.0] + bom}) == (None, "")                   # sol antes do amanhecer
    assert UH.irradiancia(None) == (None, "")


def test_a_estacao_zerada_com_a_usina_gerando_vira_aviso():
    """29/12/2026: uma estação foi a zero às 10:25 com a usina a plena carga; quem está no campo é quem confere o sensor."""
    sol = [None] * 12 + [600.0 + k for k in range(50)] + [0.0] * 20
    d = {"curvas": [{"inv": [_inv("Inversor 1", (12, 82, 50.0))], "lido": "11:50"}], "etm": {"c5": {"poa": sol}}}
    assert UH.montar(d)["curva"]["nota"] == "A estação marcou 0 W/m² com a usina gerando, das 10:10 às 11:45."
    d["etm"]["c5"]["poa"] = sol[:62] + [0.0] * 5 + [650.0 + k for k in range(15)]
    assert UH.montar(d)["curva"]["nota"] == ""                                    # meia hora ou menos não é notícia


def test_a_energia_so_sai_da_curva_inteira():
    assert UH.kwh(_kw((12, 37, 60.0))) == pytest.approx(120)                      # 2 h a 60 kW
    assert UH.kwh(_kw((60, 90, 60.0))) is None                                    # começou a ser guardada no meio do dia
    assert UH.kwh(_kw((12, 30, 60.0), (60, 90, 60.0))) is None                    # 2 h e meia sem leitura


def test_o_nome_repetido_entre_as_plantas_leva_a_planta():
    c = [{"inv": [_inv("Inversor 1", (12, 90, 50.0))], "parte": "Usina Norte 1"}, {"inv": [_inv("Inversor 1", (12, 90, 0.0))], "parte": "Usina Norte 2"}]
    assert [i["nome"] for i in UH.montar({"curvas": c})["inversores"]] == ["Inversor 1 · Usina Norte 1", "Inversor 1 · Usina Norte 2"]


# ── a leitura e a tela ──
class _Resp:
    def __init__(self, codigo, corpo):
        self.status_code, self._c, self.headers = codigo, corpo, {"X-Nexus-Leitura-Ok": "1"}

    def json(self):
        return copy.deepcopy(self._c)


@pytest.fixture
def plataforma(app, monkeypatch):          # noqa: F811
    """A plataforma de mentira: `r[caminho]` = (código, corpo); `pedidos` = o que o Nexus pediu."""
    UH.limpar()
    app.config.update(NEXUS_PLATAFORMA_URL="http://plataforma.test", NEXUS_PLATAFORMA_TOKEN="x")
    est = _tempo_real()
    est["tr"][1] = {**est["tr"][1], "usina": "Altair", "fonte_id": "thopen-pv", "plant_id": 10, "partes": [{"plant_id": 10, "nome": "Altair 1"}, {"plant_id": 11, "nome": "Altair 2"}]}
    monkeypatch.setattr(perf_campo, "estado", lambda cfg, forcar=False: est)
    sol = [None] * 12 + [600.0 + k for k in range(80)]
    r = {"/api/sala/curva-dia": (200, {"ok": True, "lido": "12:40", "inv": [_inv("Inversor 1.1", (12, 92, 50.0)), _inv("Inversor 1.2", (12, 60, 50.0), (60, 92, 0.0))]}),
         "/api/etm/analise": (200, {"rows": [{"c5": {"poa": sol, "ghi": []}}]}),
         "/api/painel/falhas/mural": (200, {"pronto": True, "ate": "2026-12-28", "desligamentos": [
             {"ini": "2026-12-20 10:00", "fim": "2026-12-20 11:30", "eq": "Cabine 1", "oque": "Desligamento de cabine", "kwh": 1234.4, "os": 901, "aberta": False},
             {"ini": "2026-12-18 09:00", "fim": "", "eq": "Inversor 1.2", "oque": "Desligamento de inversor", "kwh": 10, "os": None, "aberta": True}]})}
    pedidos = []

    def enviar(**p):
        cam = p["url"].replace("http://plataforma.test", "")
        pedidos.append((p["method"], cam, dict(p["params"])))
        c, corpo = r[cam]
        if c is None:
            raise ponte.ForaDoAr("sem resposta")
        return _Resp(c, corpo)
    monkeypatch.setattr(ponte, "enviar", enviar)
    yield type("P", (), {"r": r, "pedidos": pedidos, "est": est})
    UH.limpar()


def test_a_tela_da_usina_pede_os_blocos_depois_de_abrir(eu, plataforma):          # noqa: F811
    html = eu.get("/t/tecnico/usinas/1").get_data(as_text=True)
    assert f'data-uh-de="{HOJE_URL}"' in html and 'data-hoje="curva"' in html and 'data-hoje="quedas"' in html
    assert not plataforma.pedidos                                                 # a tela não espera a plataforma


def test_os_tres_blocos(eu, plataforma):          # noqa: F811
    r = eu.get(HOJE_URL)
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "<html" not in html
    assert "Potência da usina hoje" in html and "Lida às 12:40" in html and "Irradiância, POA" in html
    assert "2 em 0 kW agora" in html and html.count('class="uh-fx"') == 4         # as duas plantas da usina, dois inversores em cada
    assert html.index("Em aberto") < html.index("1 h 30")                         # a que segue aberta vem em cima
    assert "1.244 kWh perdidos" in html
    assert {m for m, _, _ in plataforma.pedidos} == {"GET"}
    assert [q["id"] for _, c, q in plataforma.pedidos if c.endswith("curva-dia")] == [10, 11]
    n = len(plataforma.pedidos)
    eu.get(HOJE_URL)
    assert len(plataforma.pedidos) == n                                           # guardado por 2 min


def test_a_usina_de_outro_e_404(eu, plataforma):          # noqa: F811
    assert eu.get("/t/tecnico/usinas/999/hoje").status_code == 404 and not plataforma.pedidos


def test_sem_a_leitura_liberada_os_blocos_nao_aparecem(eu, plataforma):          # noqa: F811
    plataforma.r["/api/sala/curva-dia"] = (403, {})
    r = eu.get(HOJE_URL)
    assert r.status_code == 204 and not r.data


@pytest.mark.parametrize("caminho,fica,some", [("/api/etm/analise", "Potência (kW)", "Irradiância"),
                                               ("/api/painel/falhas/mural", "Inversor por inversor", "Quedas do mês")])
def test_uma_leitura_fora_nao_derruba_as_outras(eu, plataforma, caminho, fica, some):          # noqa: F811
    plataforma.r[caminho] = (None, None)
    html = eu.get(HOJE_URL).get_data(as_text=True)
    assert fica in html and some not in html


def test_a_plataforma_fora_diz_que_nao_carregou(eu, plataforma):          # noqa: F811
    plataforma.r["/api/sala/curva-dia"] = (None, None)
    r = eu.get(HOJE_URL)
    assert r.status_code == 200 and "não carregou agora" in r.get_data(as_text=True)


def test_a_fonte_paga_nao_e_consultada_pela_estacao(app, plataforma):          # noqa: F811
    """A análise da estação da Athon e da Axis sai da SunOp, que é paga: abrir a tela não pode gastar a cota."""
    for fonte in ("athon", "axis"):
        UH._ler(app.config, {"fonte_id": fonte, "plant_id": "X", "usina": "X"})
    assert not [c for _, c, _ in plataforma.pedidos if "etm" in c]
