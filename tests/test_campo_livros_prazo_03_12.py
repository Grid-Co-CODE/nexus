"""As cópias dos livros que ninguém pede há 10 min saem da memória (Desempenho, 03/12/2026).

O caso: o Raio-X de 03/12/2026 mostrou `visao._LIVROS` com 219 entradas, e a revisão dos livros (só leitura) achou que
tudo o que foi lido uma vez fica para sempre (a pré-carga abre todas as telas logo depois do deploy), embora a cópia só
seja usada nos primeiros 2 min (`LIVRO_S`): depois, quem pede relê do banco de qualquer jeito. As fontes de dados
(cadastro, PTs, rondas, fechamentos, tarefas das OS, chamados, normalizações, disponibilidade, extintores) são relidas
a cada <= 5 min pelos laços enquanto o Nexus está em uso, e nunca chegam aos 10 min. Nada muda para quem usa: nenhum
número, nenhuma regra, nenhuma tela; só sai da memória a cópia que já não era mostrada a ninguém."""
import time

import pytest

from nexus.campo import visao


@pytest.fixture(autouse=True)
def limpo():
    visao._LIVROS.clear()
    yield
    visao._LIVROS.clear()


def test_sai_so_o_que_passou_do_prazo():
    agora = time.time()
    visao._LIVROS[("velho", "aba")] = (agora - visao.PRAZO_LIVRO_S - 1, [{"a": 1}])
    visao._LIVROS[("_abas", "velho")] = (agora - 3600, {"aba": 1})
    visao._LIVROS[("novo", "aba")] = (agora - 30, [{"b": 2}])
    visao._LIVROS[("vencido_mas_no_prazo", None)] = (agora - visao.LIVRO_S - 60, [])
    assert visao.podar_livros(agora) == 2
    assert set(visao._LIVROS) == {("novo", "aba"), ("vencido_mas_no_prazo", None)}


def test_o_prazo_e_bem_maior_que_a_validade_da_copia():
    """Abaixo da validade (2 min), a tela de E-mails leria as abas logo depois do `carregar` e acharia vazio."""
    assert visao.PRAZO_LIVRO_S >= 5 * visao.LIVRO_S


def test_a_copia_dentro_da_validade_segue_servindo(monkeypatch):
    agora = time.time()
    visao._LIVROS[("livro", "aba")] = (agora - 10, [{"x": 1}])
    visao.podar_livros(agora)
    monkeypatch.setattr(visao.livros, "ler", lambda *a, **k: pytest.fail("releu o que estava valendo"))
    assert visao._livro("livro", "aba") == [{"x": 1}]


def test_o_laco_de_cada_minuto_poda(monkeypatch):
    chamadas = []

    class _Para(BaseException):
        pass
    voltas = {"n": 0}

    def dormir(_s):
        voltas["n"] += 1
        if voltas["n"] > 1:
            raise _Para()
    monkeypatch.setattr(visao, "podar_livros", lambda agora=None: chamadas.append(agora) or 0)
    monkeypatch.setattr(visao.time, "sleep", dormir)
    monkeypatch.setattr(visao, "_CALCULOS", {})
    import threading
    from nexus.casca import subida
    monkeypatch.setattr(subida, "vez", lambda nome: __import__("contextlib").nullcontext())
    monkeypatch.setattr(threading, "Thread", lambda target, **k: type("T", (), {"start": lambda s: target()})())

    class _App:
        def app_context(self):
            return __import__("contextlib").nullcontext()
    for nome in ("rondas", "pts", "zeladoria", "atencao", "usinas_do_fracttal"):
        monkeypatch.setattr(visao, nome, lambda *a, **k: None)
    with pytest.raises(_Para):
        visao.manter_quente(_App())
    assert len(chamadas) == 1


def test_a_poda_que_quebra_nao_derruba_o_laco(monkeypatch):
    class _Para(BaseException):
        pass
    voltas = {"n": 0}
    renovou = []

    def dormir(_s):
        voltas["n"] += 1
        if voltas["n"] > 2:
            raise _Para()

    def quebra(agora=None):
        raise RuntimeError("x")
    import threading
    from nexus.casca import subida
    monkeypatch.setattr(visao, "podar_livros", quebra)
    monkeypatch.setattr(visao.time, "sleep", dormir)
    monkeypatch.setattr(visao, "_CALCULOS", {"conta": 1})
    monkeypatch.setattr(visao, "_USADO", {"conta": time.time()})
    monkeypatch.setattr(visao, "_renovar", lambda chave, app: renovou.append(chave))
    monkeypatch.setattr(subida, "vez", lambda nome: __import__("contextlib").nullcontext())
    monkeypatch.setattr(threading, "Thread", lambda target, **k: type("T", (), {"start": lambda s: target()})())

    class _App:
        def app_context(self):
            return __import__("contextlib").nullcontext()
    for nome in ("rondas", "pts", "zeladoria", "atencao", "usinas_do_fracttal"):
        monkeypatch.setattr(visao, nome, lambda *a, **k: None)
    with pytest.raises(_Para):
        visao.manter_quente(_App())
    assert renovou == ["conta", "conta"]
