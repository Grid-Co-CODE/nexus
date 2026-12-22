"""A ordem do menu da Performance (nexus/torres/performance, `_ORDEM_DO_MENU`).

Levi, 22/12/2026: "Refaz a ordem no nexus", com as nove telas numeradas.
"""
from nexus.torres import montar_menu
from nexus.torres import performance as P

ORDEM = ["Sala de controle", "Análise das usinas", "Análise de inversores", "Visão gerencial", "Validação de dados",
         "Limitações de potência", "Rondas de Trackers", "Comentários", "Quadro da equipe"]


def _menu(app, liberadas=None):
    m = montar_menu(app.extensions["nexus_torres"], "performance", frozenset(), liberadas)
    return [t["nome"] for t in next(x for x in m if x["id"] == "performance")["telas"]]


def test_o_menu_da_performance_sai_na_ordem_do_levi(app):
    assert _menu(app) == ORDEM


def test_quem_ve_so_uma_parte_ve_na_mesma_ordem(app):
    """O setor sem todas as telas, e quem só tem as ETMs (o item é a Validação de dados), seguem a mesma ordem."""
    vistas = {"performance/equipe", "performance/etm", "performance/sala-de-controle", "performance/analise-das-usinas"}
    assert _menu(app, vistas) == ["Sala de controle", "Análise das usinas", "Validação de dados", "Quadro da equipe"]


def test_toda_tela_da_torre_tem_lugar_na_ordem():
    """Tela nova sem lugar cairia no fim calada: aqui ela quebra o teste e quem cria escolhe o lugar."""
    assert [t.id for t in P.TORRE.telas] == list(P._ORDEM_DO_MENU)
