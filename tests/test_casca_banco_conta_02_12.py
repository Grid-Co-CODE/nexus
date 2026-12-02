"""O contador de pedidos do Nexus ao banco (Desempenho, 02/12/2026).

O caso: em 02/12/2026 a T.I. avisou que o tráfego do Nexus para a API do banco estava crescendo, "como se tivesse pedindo
muitas vezes a mesma coisa". O Nexus contava os pedidos ao Fracttal, não os do banco: de dentro dele não dava para dizer
quem pede, o quê, nem quantas vezes o mesmo. Estes testes seguram a conta (só na memória) e a seção do Raio-X. A rede é de
mentira: um adaptador do `requests` que responde sem sair da máquina."""
import contextvars

import pytest
import requests
from requests.adapters import BaseAdapter
from requests.structures import CaseInsensitiveDict

from nexus.casca import banco_conta as B
from nexus.casca import fracttal_conta

BASE = "https://banco.exemplo/db_performace"


class _Adaptador(BaseAdapter):
    """Responde sem rede: o corpo `abc`, ou o `status` pedido, ou levanta."""

    def __init__(self, status=200, levanta=False):
        super().__init__()
        self.status, self.levanta, self.vistos = status, levanta, []

    def send(self, request, **kwargs):
        self.vistos.append(request.url)
        if self.levanta:
            raise requests.ConnectionError("fora")
        r = requests.Response()
        r.status_code, r._content, r.headers, r.request, r.url = self.status, b"abc", CaseInsensitiveDict(), request, request.url
        return r

    def close(self):
        pass


def _sessao(**k):
    s = requests.Session()
    a = _Adaptador(**k)
    s.mount("https://", a)
    s.mount("http://", a)
    return s, a


@pytest.fixture(autouse=True)
def limpo(monkeypatch):
    agora = {"t": 1_796_000_000.0}
    monkeypatch.setattr(B, "_agora", lambda: agora["t"])
    monkeypatch.setattr(requests.sessions.Session, "send", requests.sessions.Session.send)   # o gancho sai no fim
    B.limpar()
    B.configurar(BASE)
    B.ligar()
    yield agora
    B.limpar()


def _num_contexto_novo(fn):
    return contextvars.copy_context().run(fn)


def test_conta_so_o_banco_e_diz_o_caminho_sem_a_consulta():
    s, _ = _sessao()
    _num_contexto_novo(lambda: s.get(BASE + "/api/workbooks/nexus_x/rows?aba=A&token=segredo"))
    _num_contexto_novo(lambda: s.get("https://outro.exemplo/api/coisa"))
    _num_contexto_novo(lambda: s.get("https://banco.exemplo/outra_api/x"))     # mesmo host, fora do caminho da API
    r = B.instantaneo()
    assert r["total"] == 1
    (linha,) = r["linhas"]
    assert linha["caminho"] == "/api/workbooks/nexus_x/rows" and linha["metodo"] == "GET"
    assert "segredo" not in repr(r)                                               # a consulta nunca é guardada
    assert linha["bytes"] == 3 and linha["erros"] == 0


def test_o_mesmo_pedido_em_menos_de_um_minuto_e_repetido(limpo):
    s, _ = _sessao()
    url = BASE + "/api/workbooks/nexus_x/rows?aba=A"
    for _ in range(3):
        _num_contexto_novo(lambda: s.get(url))
    _num_contexto_novo(lambda: s.get(BASE + "/api/workbooks/nexus_x/rows?aba=B"))   # outra consulta: não é o mesmo
    limpo["t"] += 61
    _num_contexto_novo(lambda: s.get(url))                                           # passou do minuto: não conta
    r = B.instantaneo()
    assert r["total"] == 5 and r["repetidos"] == 2
    assert r["linhas"][0]["pedidos"] == 5 and r["linhas"][0]["repetidos"] == 2


def test_post_com_corpo_diferente_nao_e_repetido():
    s, _ = _sessao()
    _num_contexto_novo(lambda: s.post(BASE + "/api/x", json={"a": 1}))
    _num_contexto_novo(lambda: s.post(BASE + "/api/x", json={"a": 2}))
    _num_contexto_novo(lambda: s.post(BASE + "/api/x", json={"a": 2}))
    assert B.instantaneo()["repetidos"] == 1


def test_a_origem_e_a_rota_do_pedido_ou_a_thread_sem_mexer_na_conta_do_fracttal():
    s, _ = _sessao()

    def da_rota():
        with fracttal_conta.origem("/t/campo/rondas"):
            s.get(BASE + "/api/a")

    def de_fundo():
        s.get(BASE + "/api/b")
        return fracttal_conta._marca_atual.get()

    _num_contexto_novo(da_rota)
    assert _num_contexto_novo(de_fundo) is None              # o contador do banco não cria marca do Fracttal
    origens = {l["caminho"]: l["origem"] for l in B.instantaneo()["linhas"]}
    assert origens["/api/a"] == "/t/campo/rondas"
    assert origens["/api/b"].startswith(fracttal_conta.FUNDO)


def test_a_janela_e_de_uma_hora_e_o_pico_por_minuto(limpo):
    s, _ = _sessao()
    for _ in range(4):
        _num_contexto_novo(lambda: s.get(BASE + "/api/velho"))
    limpo["t"] += 30 * 60
    for _ in range(2):
        _num_contexto_novo(lambda: s.get(BASE + "/api/novo"))
    r = B.instantaneo()
    assert r["total"] == 6 and r["pico_minuto"] == 4
    limpo["t"] += 31 * 60                                    # o minuto dos 4 saiu da hora
    r = B.instantaneo()
    assert r["total"] == 2 and {l["caminho"] for l in r["linhas"]} == {"/api/novo"}


def test_teto_de_linhas_por_minuto(monkeypatch):
    monkeypatch.setattr(B, "MAX_LINHAS_POR_MINUTO", 3)
    s, _ = _sessao()
    for i in range(5):
        _num_contexto_novo(lambda: s.get(BASE + "/api/livro%d" % i))
    r = B.instantaneo()
    assert r["total"] == 5
    assert {l["caminho"] for l in r["linhas"]} == {"/api/livro0", "/api/livro1", "/api/livro2", B.OUTROS}


def test_erro_e_excecao_contam_e_a_excecao_segue():
    s, _ = _sessao(status=502)
    _num_contexto_novo(lambda: s.get(BASE + "/api/a"))
    s2, _ = _sessao(levanta=True)
    with pytest.raises(requests.ConnectionError):
        _num_contexto_novo(lambda: s2.get(BASE + "/api/a"))
    assert B.instantaneo()["linhas"][0]["erros"] == 2


def test_ligar_duas_vezes_nao_conta_em_dobro():
    B.ligar()
    s, _ = _sessao()
    _num_contexto_novo(lambda: s.get(BASE + "/api/a"))
    assert B.instantaneo()["total"] == 1


def test_contador_quebrado_nao_derruba_o_pedido(monkeypatch):
    monkeypatch.setattr(B, "_origem", lambda: 1 / 0)
    s, a = _sessao()
    assert _num_contexto_novo(lambda: s.get(BASE + "/api/a")).status_code == 200
    assert a.vistos and B.instantaneo()["total"] == 0


def test_ordem_mais_pedidos_primeiro_e_os_mais_repetidos_a_parte():
    s, _ = _sessao()
    for _ in range(3):
        _num_contexto_novo(lambda: s.get(BASE + "/api/muito?x=1"))
    for i in range(5):
        _num_contexto_novo(lambda: s.get(BASE + "/api/variado?i=%d" % i))
    r = B.instantaneo()
    assert [l["caminho"] for l in r["linhas"]] == ["/api/variado", "/api/muito"]
    assert [l["caminho"] for l in r["repetem"]] == ["/api/muito"]


def test_a_pagina_mostra_os_pedidos_ao_banco(logado):
    s, _ = _sessao()
    for _ in range(2):
        _num_contexto_novo(lambda: s.get(BASE + "/api/workbooks/nexus_x/rows"))
    html = logado.get("/t/base/raio-x?aba=pedidos").get_data(as_text=True)
    trecho = html.split("Pedidos ao banco", 1)[1].split("</section>", 1)[0]
    assert "/api/workbooks/nexus_x/rows" in trecho and "repetidos" in trecho.lower()


def test_sem_pedido_ao_banco_a_secao_diz_que_nao_ha(logado):
    html = logado.get("/t/base/raio-x?aba=pedidos").get_data(as_text=True)
    trecho = html.split("Pedidos ao banco", 1)[1].split("</section>", 1)[0]
    assert "Nenhum pedido ao banco" in trecho
