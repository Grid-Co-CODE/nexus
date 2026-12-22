"""A ocorrência da OS de tracker e de string volta a ser gravada (22/12/2026). O caso: "1 ocorrência NÃO foi registrada — a OS
existe, a linha não. RelayIndisponivel: a plataforma não respondeu em https://....trycloudflare.com". O OS Creator grava os
tickets POR MEIO da plataforma de Performance, e lia no banco (`os_creator/plataforma`) o endereço do túnel que a do PC
publicava. A plataforma foi para o servidor, onde não há túnel, e o banco ficou com o último, de 03/12: a última ocorrência
gravada é de 02/12. O endereço agora é o fixo do servidor. Nenhum teste daqui toca a rede."""
import sys

import pytest
import requests

from nexus.torres.oscreator import ponte

if ponte.RAIZ_CLONE not in sys.path:
    sys.path.append(ponte.RAIZ_CLONE)

import api  # noqa: E402
import tickets_escrita as esc  # noqa: E402


class _Resposta:
    def __init__(self, status=200, corpo=None):
        self.status_code, self._corpo, self.content, self.text = status, corpo or {}, b"{}", ""

    def json(self):
        return self._corpo


@pytest.fixture
def rede(monkeypatch):
    """A rede de mentira: guarda cada pedido; ler o banco atrás do endereço é erro."""
    pedidos = []
    monkeypatch.delenv(esc.RELAY_DIRETO_ENV, raising=False)
    monkeypatch.setattr(api, "jwt_sessao", lambda: "aaa.bbb.ccc")
    monkeypatch.setattr(requests, "get", lambda *a, **k: pytest.fail("não procura o endereço no banco: %s" % (a,)))

    def request(metodo, url, headers=None, json=None, timeout=None):
        pedidos.append((metodo, url, headers, json))
        return _Resposta(200, {"row_number": 3324})
    monkeypatch.setattr(requests, "request", request)
    return pedidos


def test_a_ocorrencia_vai_para_a_plataforma_do_servidor_com_o_login_da_pessoa(rede):
    r = esc.criar_linha(123, {"Usina": "Usina Teste 1"}, ["Usina", "Status"])
    assert r["row_number"] == 3324
    (metodo, url, cab, corpo), = rede
    assert (metodo, url) == ("POST", "https://app.gridco.com.br/api/tickets/123/rows")
    assert cab["X-Fracttal-JWT"] == "aaa.bbb.ccc" and corpo["values"] == ["Usina Teste 1", ""]


def test_a_plataforma_fora_avisa_sem_repetir_a_gravacao(rede, monkeypatch):
    """A 2ª tentativa existia para reler o endereço do túnel. Com o endereço fixo ela só podia gravar a linha duas vezes: a
    conexão que cai depois do envio não diz se a 1ª entrou."""
    tentativas = []

    def cai(*a, **k):
        tentativas.append(a)
        raise requests.ConnectionError("caiu")
    monkeypatch.setattr(requests, "request", cai)
    with pytest.raises(esc.RelayIndisponivel, match="não respondeu"):
        esc.criar_linha(123, {"Usina": "Usina Teste 1"}, ["Usina"])
    assert len(tentativas) == 1
