"""A ordem do menu da Usinas 360° (22/12/2026, a lista do Levi): Usinas primeiro (é a que abre ao clicar na torre), as visões,
a fila das OS, o almoxarifado e o campo; o Guia do App por último. O 11º da lista dele repetia o Mapa de equipe e o Clima
e risco não aparecia: o Clima ficou nesse lugar. No mesmo dia a Verificação de OS entrou
na Aprovação e a Central de atenção na Visão do responsável: as duas saíram do menu (Levi: "pode construir")."""
from nexus.torres import descobrir_torres, montar_menu
from nexus.torres.campo import TORRE

ORDEM = ["Usinas", "Visão do responsável", "Visão do gestor", "Aprovação de OS", "Almoxarifado", "Mapa de equipe",
         "Rondas", "Ranking de pontos", "Clima e risco", "Guia do App de Campo"]


def test_a_ordem_do_menu_de_quem_e_da_grid():
    menu = {m["id"]: [t["nome"] for t in m["telas"]] for m in montar_menu(descobrir_torres(), None)}
    assert menu["campo"] == ORDEM


def test_o_cliente_segue_com_o_comando_os_chamados_e_as_rondas_nesta_ordem():
    assert [t.id for t in TORRE.telas if t.do_cliente] == ["cliente", "chamados", "rondas"]
