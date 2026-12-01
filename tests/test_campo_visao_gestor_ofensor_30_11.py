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
           "perda_ipoa": 50.0, "perda_trk": 20.3, "perda_rede": 10.0, "perda_equip": 5.5, "nao_explicado": 198.7,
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
    assert "Não explicado (o ofensor não mapeado)" in html and "198,7 MWh" in html
    assert "cn-t-critico" in html
    assert "TCU-07" in html and "INV-3" in html and "12/11/2026" in html
    assert "/t/performance/analise-das-usinas" in html and "abrir a Análise da usina" in html
    # a conta fecha: trackers + desligamentos + não explicado = o "abaixo do possível" do cabeçalho
    assert round(20.3 + 15.5 + 198.7, 1) == round(1234.5 - 1000.0, 1) == 234.5
    # a irradiação fica à parte, antes do cabeçalho, porque está acima do possível
    assert "Antes disso, a irradiação (externo) tirou 50,0 MWh do P50" in html
    assert html.index("Antes disso") < html.index("abaixo do possível")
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


def _linha(html, rotulo):
    return next(l for l in html.splitlines() if rotulo in l)


def test_sem_fracttal_nao_mostra_zero_nem_nao_explicado(logado, monkeypatch):
    # o Fracttal fora: a plataforma devolve 0 nas quedas e joga tudo no não explicado; isso não é leitura
    c = dict(CASCATA, perda_rede=0.0, perda_equip=0.0, nao_explicado=219.0, fracttal_ok=False,
             fracttal_erro="o Fracttal não respondeu (Timeout)")
    _ponte(monkeypatch, _Resp(200, c))
    html = logado.get(URL).get_data(as_text=True)
    des = _linha(html, "Desligamentos")
    assert "sem leitura" in des and "0,0 MWh" not in des and "MWh" not in des
    nex = _linha(html, "Não explicado")
    assert "MWh" not in nex and "219" not in html
    assert "Sem os desligamentos do Fracttal não dá para separar o não explicado" in html
    assert "o Fracttal não respondeu (Timeout)" in html


def test_sem_trackers_nao_mostra_zero_nem_nao_explicado(logado, monkeypatch):
    c = dict(CASCATA, perda_trk=0.0, nao_explicado=218.9, trk_ok=False,
             trk_erro="o livro de paradas de tracker não respondeu (OSError)")
    _ponte(monkeypatch, _Resp(200, c))
    html = logado.get(URL).get_data(as_text=True)
    trk = _linha(html, "Trackers parados")
    assert "sem leitura" in trk and "MWh" not in trk
    assert "MWh" not in _linha(html, "Não explicado") and "218" not in html
    assert "Sem os trackers não dá para separar o não explicado" in html
    assert "o livro de paradas de tracker não respondeu (OSError)" in html


# revisão final, 01/12/2026: o cadastro ou a Visão fora não derrubam a gaveta nem o ofensor (antes, 500)
def test_o_cadastro_fora_a_gaveta_e_o_ofensor_dizem_o_motivo(logado, monkeypatch):
    from nexus.torres.campo import gestor_tela as GT

    def fora():
        raise RuntimeError("cadastro fora")
    from nexus.campo import responsaveis as R
    monkeypatch.setattr(R, "visao_responsaveis", lambda: SimpleNamespace(dados={"usinas": [{"usina_id": 1}]}, erro=None))
    monkeypatch.setattr(GT, "_base_guardada", fora)
    r = logado.get("/t/campo/gestor/semana?w=2026-W49")
    assert r.status_code == 200 and "cadastro" in r.get_data(as_text=True) and "RuntimeError" in r.get_data(as_text=True)
    r = logado.get("/t/campo/gestor/ofensor/1")
    assert r.status_code == 200 and "cadastro" in r.get_data(as_text=True) and "RuntimeError" in r.get_data(as_text=True)


def test_a_visao_fora_a_gaveta_diz_o_motivo(logado, monkeypatch):
    from nexus.campo import responsaveis as R

    def fora():
        raise RuntimeError("visao fora")
    monkeypatch.setattr(R, "visao_responsaveis", fora)
    r = logado.get("/t/campo/gestor/semana?w=2026-W49")
    assert r.status_code == 200 and "RuntimeError" in r.get_data(as_text=True)
