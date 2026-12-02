"""A listagem das abas do banco, uma para todos por 60 s (Desempenho, 02/12/2026).

O caso: a conta dos pedidos ao banco no Raio-X, no ar às 16:40 de 02/12/2026, mostrou 4.997 pedidos do Nexus ao banco na
última hora, 2.751 repetidos em menos de 1 min e 1,46 GB recebido. O que mais se repetia era o `GET /api/sheets`, a
listagem de TODAS as abas do banco (157 KB; medida de fora no mesmo dia em 20,8 s): toda leitura de livro a pedia de novo
só para achar o id da aba (a renovação do Campo 254 vezes na hora, o sino das PT 128, as conversas 93, o KPI do mês 85).

O que estes testes seguram: com a cópia ligada (só o servidor liga, no `servir.py`), quem lê usa a mesma listagem por 60 s
e quem chega junto espera a leitura em curso; a gravação do Nexus a esquece; a aba que sumiu (404, o livro trocado por
outro sistema) a esquece e a leitura tenta de novo com a nova; e o que confere antes de gravar segue lendo a listagem de
agora. Desligada, tudo como antes. O banco é de mentira."""
import threading

import pytest
import requests

from nexus.dados import livros

BASE = "http://banco.teste"


class _Resp:
    def __init__(self, dados, status=200):
        self._dados, self.status_code = dados, status

    def json(self):
        return self._dados

    def raise_for_status(self):
        if self.status_code >= 400:
            e = requests.HTTPError(f"{self.status_code}")
            e.response = self
            raise e


class _Banco:
    """As abas por id e as linhas de cada uma; conta os pedidos por caminho."""

    def __init__(self):
        self.abas = {10: ("livro_a", "fato", [{"x": 1}, {"x": 2}]), 20: ("livro_b", "fato", [{"y": 1}])}
        self.pedidos = []
        self.trava = None                      # um Event: a listagem espera por ele (os pedidos juntos)

    def get(self, url, params=None, timeout=None, headers=None):
        caminho = url[len(BASE):]
        self.pedidos.append(caminho)
        if caminho == "/api/sheets":
            if self.trava is not None:
                self.trava.wait(5)
            return _Resp([{"id": i, "workbook_key": w, "sheet_name": a, "row_count": len(l)}
                          for i, (w, a, l) in self.abas.items()])
        if caminho == "/api/workbooks":
            return _Resp([{"key": w, "sheet_count": 1} for w, _a, _l in self.abas.values()])
        if caminho.startswith("/api/sheets/") and caminho.endswith("/rows"):
            sid = int(caminho.split("/")[3])
            if sid not in self.abas:
                return _Resp({"detail": "Aba não encontrada"}, 404)
            linhas = self.abas[sid][2][(params or {}).get("offset", 0):][:(params or {}).get("limit", 1000)]
            return _Resp([{"headers": list(l), "values": list(l.values())} for l in linhas])
        raise AssertionError(caminho)

    def listagens(self):
        return self.pedidos.count("/api/sheets")


@pytest.fixture
def ligada(monkeypatch):
    agora = {"t": 1000.0}
    monkeypatch.setattr(livros, "_relogio", lambda: agora["t"])
    livros.esquecer_listagem()
    livros.ligar_copia_da_listagem()
    yield agora
    livros.desligar_copia_da_listagem()
    livros.esquecer_listagem()


def test_desligada_cada_leitura_lista_de_novo():
    b = _Banco()
    livros.ler(BASE, b, "livro_a")
    livros.ler(BASE, b, "livro_b")
    assert b.listagens() == 2


def test_ligada_uma_listagem_para_todos_por_60_s(ligada):
    b = _Banco()
    assert livros.ler(BASE, b, "livro_a") == [{"x": 1}, {"x": 2}]
    assert livros.ler(BASE, b, "livro_b") == [{"y": 1}]
    assert livros.abas(BASE, b, "livro_a") == {"fato": 10}
    assert b.listagens() == 1
    ligada["t"] += 61
    livros.ler(BASE, b, "livro_a")
    assert b.listagens() == 2


def test_as_linhas_sao_sempre_as_de_agora(ligada):
    b = _Banco()
    livros.ler(BASE, b, "livro_a")
    b.abas[10][2].append({"x": 3})
    assert livros.ler(BASE, b, "livro_a") == [{"x": 1}, {"x": 2}, {"x": 3}]


def test_a_aba_que_sumiu_esquece_a_listagem_e_le_de_novo(ligada):
    """O livro trocado por outro sistema (o `sync-xlsx` com `replace` cria abas com id novo): o id da cópia dá 404."""
    b = _Banco()
    livros.ler(BASE, b, "livro_a")
    b.abas[11] = b.abas.pop(10)
    assert livros.ler(BASE, b, "livro_a") == [{"x": 1}, {"x": 2}]
    assert b.listagens() == 2


def test_a_pagina_404_esquece_a_listagem(ligada):
    b = _Banco()
    livros.abas(BASE, b, "livro_a")
    with pytest.raises(requests.HTTPError):
        livros.pagina(BASE, b, 999, 0)
    livros.abas(BASE, b, "livro_a")
    assert b.listagens() == 2


def test_quem_chega_junto_espera_a_mesma_leitura(ligada):
    b = _Banco()
    b.trava = threading.Event()
    saidas = []
    ts = [threading.Thread(target=lambda: saidas.append(livros.abas(BASE, b, "livro_a"))) for _ in range(5)]
    for t in ts:
        t.start()
    b.trava.set()
    for t in ts:
        t.join(5)
    assert saidas == [{"fato": 10}] * 5 and b.listagens() == 1


def test_a_falha_nao_fica_guardada(ligada):
    class _Fora(_Banco):
        falhar = True

        def get(self, url, **k):
            if url.endswith("/api/sheets") and self.falhar:
                self.falhar = False
                raise requests.ConnectionError("fora")
            return super().get(url, **k)
    b = _Fora()
    with pytest.raises(requests.ConnectionError):
        livros.abas(BASE, b, "livro_a")
    assert livros.abas(BASE, b, "livro_a") == {"fato": 10}


def test_a_leitura_que_comecou_antes_do_esquecer_nao_vale(ligada):
    """Uma gravação no meio da listagem: a listagem pode ser a de antes dela, e não é guardada."""
    b = _Banco()
    original = b.get

    def get(url, **k):
        r = original(url, **k)
        if url.endswith("/api/sheets"):
            livros.esquecer_listagem()
        return r
    b.get = get
    livros.abas(BASE, b, "livro_a")
    livros.abas(BASE, b, "livro_a")
    assert b.listagens() == 2


def test_o_que_confere_antes_de_gravar_le_a_listagem_de_agora(ligada):
    b = _Banco()
    livros.abas(BASE, b, "livro_a")
    livros.ler_conferido(BASE, b, "livro_a", ("fato",))
    livros.abas_conferidas(BASE, b, "livro_a", ("fato",))
    assert b.listagens() == 3
    livros.abas(BASE, b, "livro_b")                 # a de agora serve aos outros
    assert b.listagens() == 3


def test_a_gravacao_do_nexus_esquece_a_listagem(ligada, monkeypatch):
    b = _Banco()
    livros.abas(BASE, b, "livro_a")
    novo = {"livro_a": 30}

    def post(url, **k):
        if url.endswith("/sync-xlsx"):
            b.abas[novo["livro_a"]] = b.abas.pop(10)
        return _Resp({})
    b.post = post
    livros.publicar("livro_a", "A", {"fato": (["x"], [[1], [2]])}, base=BASE, token="t", sessao=b)
    assert livros.abas(BASE, b, "livro_a") == {"fato": 30}
