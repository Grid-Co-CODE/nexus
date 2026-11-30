"""O ofensor não mapeado detalhado pela cascata da Análise da usina (Visão do gestor, 30/11/2026), no clique.

Rota `GET /t/campo/gestor/ofensor/<usina_id>`: a ponte da plataforma é dublada (nada de rede), a usina é de mentira.
O que seguram: os números da cascata em MWh pt-BR, o "não explicado" em vermelho, a cópia de 10 minutos, e a regra de
"sem dado não se inventa" (a plataforma fora ou sem URL vira a linha de aviso, status 200, nunca número)."""
from types import SimpleNamespace

import pytest

from nexus.performance import ponte
from nexus.torres.campo import gestor_tela as GT


class _Resp:
    def __init__(self, status=200, corpo=None, texto=None):
        self.status_code, self._c, self.text = status, corpo, texto or ""
        self.headers = {}

    def json(self):
        if self._c is None:
            raise ValueError("sem json")
        return self._c


CASCATA = {"ok": True, "usina": "Usina Alfa", "ano": 2026, "mes": 11, "possivel": 1234.5, "geracao": 1000.0,
           "perda_ipoa": 50.0, "perda_trk": 20.3, "perda_rede": 10.0, "perda_equip": 5.5, "nao_explicado": 148.7,
           "abertos": [{"tipo": "Tracker", "escopo": "TCU-07", "desde": "2026-11-12"},
                       {"tipo": "String", "escopo": "INV-3", "desde": None}],
           "fracttal_ok": True, "fracttal_erro": None}


@pytest.fixture(autouse=True)
def _ambiente(app, monkeypatch):
    from nexus.campo import visao
    monkeypatch.setattr(visao, "_Base", lambda: SimpleNamespace(por_id={1: {"nome": "Usina Alfa"}}))
    app.config["NEXUS_PLATAFORMA_URL"] = "https://plataforma.exemplo.test"
    app.config["NEXUS_PLATAFORMA_TOKEN"] = "token-de-teste"
    GT._COPIA.clear()
    yield
    GT._COPIA.clear()


def _ponte(monkeypatch, resposta):
    pedidos = []

    def falso(**p):
        pedidos.append(p)
        if isinstance(resposta, Exception):
            raise resposta
        return resposta
    monkeypatch.setattr(ponte, "enviar", falso)
    return pedidos


URL = "/t/campo/gestor/ofensor/1?ano=2026&mes=11"


def test_a_cascata_vira_o_detalhe(logado, monkeypatch):
    pedidos = _ponte(monkeypatch, _Resp(200, CASCATA))
    r = logado.get(URL)
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "no-store" in r.headers["Cache-Control"]
    assert pedidos[0]["url"].endswith("/api/cascata") and ("usina", "Usina Alfa") in pedidos[0]["params"]
    assert ("ano", "2026") in pedidos[0]["params"] and ("mes", "11") in pedidos[0]["params"]
    # possivel - geracao = 234,5 MWh abaixo do possível
    assert "234,5 MWh abaixo do possível" in html
    assert "50,0 MWh" in html and "20,3 MWh" in html and "15,5 MWh" in html
    assert "Não explicado (o ofensor não mapeado)" in html and "148,7 MWh" in html
    assert "cn-t-critico" in html
    assert "TCU-07" in html and "INV-3" in html and "12/11/2026" in html
    assert "/t/performance/analise-das-usinas" in html and "abrir a Análise da usina" in html
    # a segunda abertura sai da cópia de 10 minutos: a ponte não é chamada de novo
    logado.get(URL)
    assert len(pedidos) == 1


def test_a_plataforma_fora_diz_e_nao_quebra(logado, monkeypatch):
    for resp in (_Resp(502), _Resp(200, None), RuntimeError("caiu")):
        GT._COPIA.clear()
        pedidos = _ponte(monkeypatch, resp)
        r = logado.get(URL)
        html = r.get_data(as_text=True)
        assert r.status_code == 200
        assert "A Análise da usina não respondeu agora (" in html and "MWh" not in html
        logado.get(URL)
        assert len(pedidos) == 2         # a falha não fica guardada: tenta de novo


def test_sem_url_da_plataforma_diz(app, logado, monkeypatch):
    app.config["NEXUS_PLATAFORMA_URL"] = ""
    pedidos = _ponte(monkeypatch, _Resp(200, CASCATA))
    r = logado.get(URL)
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and not pedidos
    assert "A Análise da usina não respondeu agora (" in html and "não está ligada" in html


def test_quem_nao_ve_o_gestor_leva_403(logado, monkeypatch):
    pedidos = _ponte(monkeypatch, _Resp(200, CASCATA))
    monkeypatch.setattr(GT, "quem_ve_o_gestor", lambda: {"pode": False, "aviso": GT.REGRA, "pessoa_id": None, "nome": ""})
    r = logado.get(URL)
    assert r.status_code == 403 and GT.REGRA in r.get_data(as_text=True) and not pedidos
