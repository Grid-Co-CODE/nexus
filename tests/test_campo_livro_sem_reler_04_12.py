"""O livro que não mudou no banco não é relido (Desempenho, 04/12/2026).

O caso: a conta dos pedidos ao banco no Raio-X de 03/12/2026 mostrou o Nexus pedindo ao banco 1,86 GB por hora: os
equipamentos (`nexus_equipamentos`, 31 mil linhas, 32 páginas) relidos ~14 vezes por hora, as tarefas das OS
(`nexus_os`) ~10 vezes, os fechamentos do App... A cópia de um livro vale 2 min (`LIVRO_S`); vencida, era relida inteira
mesmo sem nada ter mudado. Agora, vencida, ela é conferida pela marca do livro (o `updated_at` do `/api/workbooks`, um
pedido só para todos os livros, guardado 2 min): marca igual, a cópia segue valendo sem ler as páginas; marca diferente,
relê como antes. A marca é lida ANTES das linhas (a gravação no meio da leitura deixa a marca guardada velha, e a
próxima conferência relê). Só nos livros cuja marca anda a cada gravação, provado: os do Nexus (o `livros.publicar`
troca o livro inteiro), o cadastro, os do App de ronda, PT e fechamento (o `_defasado` já vive dela) e os BDs. O que a
pessoa vê é o mesmo: no máximo 2 min atrás do banco, como antes."""
import time

import pytest

from nexus.campo import visao


@pytest.fixture(autouse=True)
def limpo(monkeypatch):
    visao._LIVROS.clear()
    visao._MARCAS.clear()
    marca = {"nexus_equipamentos": "2026-12-04T00:10:00", "falhas_performance": "2026-12-04T00:10:00"}
    lidos = []
    monkeypatch.setattr(visao, "_atualizados", lambda: dict(marca))
    monkeypatch.setattr(visao, "_base", lambda: "http://banco.teste")
    monkeypatch.setattr(visao, "_sessao", lambda: object())

    def ler(base, sessao, nome, aba=None):
        lidos.append((nome, aba))
        return [{"n": len(lidos)}]
    monkeypatch.setattr(visao.livros, "ler", ler)
    yield marca, lidos
    visao._LIVROS.clear()
    visao._MARCAS.clear()


def _vencer(chave):
    ts, v = visao._LIVROS[chave]
    visao._LIVROS[chave] = (ts - visao.LIVRO_S - 1, v)


def test_vencida_e_sem_mudanca_nao_rele(limpo):
    marca, lidos = limpo
    a = visao._livro("nexus_equipamentos", "dim_equipamento")
    _vencer(("nexus_equipamentos", "dim_equipamento"))
    b = visao._livro("nexus_equipamentos", "dim_equipamento")
    assert a == b and len(lidos) == 1
    assert time.time() - visao._LIVROS[("nexus_equipamentos", "dim_equipamento")][0] < 5     # a hora renovou


def test_vencida_com_marca_nova_rele(limpo):
    marca, lidos = limpo
    visao._livro("nexus_equipamentos", "dim_equipamento")
    _vencer(("nexus_equipamentos", "dim_equipamento"))
    marca["nexus_equipamentos"] = "2026-12-04T00:20:00"
    assert visao._livro("nexus_equipamentos", "dim_equipamento") == [{"n": 2}] and len(lidos) == 2


def test_livro_sem_a_marca_provada_rele_como_antes(limpo):
    marca, lidos = limpo
    visao._livro("falhas_performance", "disponibilidade_dia")
    _vencer(("falhas_performance", "disponibilidade_dia"))
    visao._livro("falhas_performance", "disponibilidade_dia")
    assert len(lidos) == 2


def test_sem_a_marca_do_banco_rele_como_antes(limpo, monkeypatch):
    marca, lidos = limpo
    visao._livro("nexus_equipamentos", "dim_equipamento")
    _vencer(("nexus_equipamentos", "dim_equipamento"))

    def fora():
        raise RuntimeError("banco fora")
    monkeypatch.setattr(visao, "_atualizados", fora)
    visao._livro("nexus_equipamentos", "dim_equipamento")
    assert len(lidos) == 2


def test_a_marca_e_lida_antes_das_linhas(limpo, monkeypatch):
    """A gravação no meio da leitura: a marca guardada é a de antes, e a próxima conferência relê."""
    marca, lidos = limpo
    original = visao.livros.ler

    def ler_e_gravar(*a, **k):
        r = original(*a, **k)
        marca["nexus_equipamentos"] = "2026-12-04T00:30:00"      # alguém gravou enquanto lia
        return r
    monkeypatch.setattr(visao.livros, "ler", ler_e_gravar)
    visao._livro("nexus_equipamentos", "dim_equipamento")
    monkeypatch.setattr(visao.livros, "ler", original)
    _vencer(("nexus_equipamentos", "dim_equipamento"))
    visao._livro("nexus_equipamentos", "dim_equipamento")
    assert len(lidos) == 2


def test_dentro_dos_2_min_nem_confere_a_marca(limpo, monkeypatch):
    visao._livro("nexus_equipamentos", "dim_equipamento")
    monkeypatch.setattr(visao, "_atualizados", lambda: pytest.fail("conferiu a marca dentro da validade"))
    visao._livro("nexus_equipamentos", "dim_equipamento")


def test_o_carregar_nao_rele_o_que_nao_mudou(limpo, monkeypatch):
    marca, lidos = limpo
    visao._LIVROS[("nexus_equipamentos", "dim_equipamento")] = (time.time() - visao.LIVRO_S - 1, [{"x": 1}])
    visao._MARCAS[("nexus_equipamentos", "dim_equipamento")] = marca["nexus_equipamentos"]
    monkeypatch.setattr(visao.livros, "listagem", lambda *a, **k: pytest.fail("listou sem precisar"))
    assert visao.carregar([("nexus_equipamentos", "dim_equipamento")]) == {}
    assert time.time() - visao._LIVROS[("nexus_equipamentos", "dim_equipamento")][0] < 5


def test_o_carregar_rele_o_que_mudou_e_guarda_a_marca(limpo, monkeypatch):
    marca, lidos = limpo
    visao._LIVROS[("nexus_equipamentos", "dim_equipamento")] = (time.time() - visao.LIVRO_S - 1, [{"x": 1}])
    visao._MARCAS[("nexus_equipamentos", "dim_equipamento")] = "velha"
    monkeypatch.setattr(visao.livros, "listagem", lambda *a, **k: [
        {"id": 7, "workbook_key": "nexus_equipamentos", "sheet_name": "dim_equipamento", "row_count": 1}])
    monkeypatch.setattr(visao, "_pagina", lambda base, s, sid, off: [{"x": 2}] if off == 0 else [])
    visao.carregar([("nexus_equipamentos", "dim_equipamento")])
    assert visao._LIVROS[("nexus_equipamentos", "dim_equipamento")][1] == [{"x": 2}]
    assert visao._MARCAS[("nexus_equipamentos", "dim_equipamento")] == marca["nexus_equipamentos"]


@pytest.mark.parametrize("livro, vale", [("nexus_os", True), ("nexus_equipamentos", True), ("cadastro_nexus", True),
                                         ("fechamentos_app_campo", True), ("pt_app_campo", True),
                                         ("rondas_app_campo", True), ("bd_thopen", True), ("bd_performance", True),
                                         ("falhas_performance", False), ("tickets_performance", False),
                                         ("extintores_app_campo", False), ("os_creator", False)])
def test_so_os_livros_de_marca_provada(livro, vale):
    assert visao._marca_provada(livro) is vale


def test_sem_a_marca_na_leitura_nem_depois_rele_sempre(limpo, monkeypatch):
    """Com o /api/workbooks fora desde a 1ª leitura, não há marca para conferir: a cópia vencida é relida, como antes."""
    marca, lidos = limpo

    def fora():
        raise RuntimeError("banco fora")
    monkeypatch.setattr(visao, "_atualizados", fora)
    visao._livro("nexus_equipamentos", "dim_equipamento")
    _vencer(("nexus_equipamentos", "dim_equipamento"))
    visao._livro("nexus_equipamentos", "dim_equipamento")
    assert len(lidos) == 2
