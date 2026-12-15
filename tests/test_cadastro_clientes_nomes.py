"""O cliente pelo Registro mestre (14/12/2026): o nome que outra base escreve vira o cliente do cadastro, ou não liga.
Nomes fictícios."""
from nexus.cadastro.clientes_nomes import Clientes

MESTRE = [
    {"cliente_id": 1, "nome": "Sol Norte", "excluido": "não"},
    {"cliente_id": 2, "nome": "VentoSul", "excluido": "não"},
    {"cliente_id": 3, "nome": "Rio Claro Energia", "excluido": "não"},
    {"cliente_id": 4, "nome": "K2", "excluido": "não"},
    {"cliente_id": 5, "nome": "Mar Alto Energy", "excluido": "não"},
    {"cliente_id": 6, "nome": "Serra Antiga", "excluido": "sim"},
]


def test_o_nome_igual_sem_acento_nem_caixa_e_o_do_cadastro():
    c = Clientes(MESTRE)
    assert c.oficial("VENTOSUL") == "VentoSul"
    assert c.oficial("  ventosul ") == "VentoSul"
    assert c.oficial("Río Claro Energía") == "Rio Claro Energia"
    assert c.id("Ventosul") == "2"


def test_o_nome_do_cadastro_com_palavras_a_mais_no_fim_liga():
    """O caso que criou a regra: a base própria da zeladoria escrevia o cliente com "Energia", com a razão social depois
    de uma barra ou com a associação entre parênteses."""
    c = Clientes(MESTRE)
    assert c.oficial("Sol Norte Energia") == "Sol Norte"
    assert c.oficial("K2 Energias / GDS") == "K2"
    assert c.oficial("Sol Norte (Associação XYZ)") == "Sol Norte"


def test_o_nome_curto_liga_ao_unico_cliente_que_comeca_com_ele():
    c = Clientes(MESTRE)
    assert c.oficial("Mar Alto") == "Mar Alto Energy"
    assert c.oficial("Rio Claro") == "Rio Claro Energia"


def test_nome_que_serve_a_dois_clientes_nao_liga():
    c = Clientes(MESTRE + [{"cliente_id": 7, "nome": "Sol Norte Participações", "excluido": "não"}])
    assert c.oficial("Sol Norte") == "Sol Norte"            # o igual vence
    assert c.oficial("Sol") is None                         # começa dois
    assert c.oficial("VentoSul / K2") is None               # cita dois clientes do cadastro
    assert c.oficial("K2 e VentoSul") is None


def test_o_que_nao_e_cliente_do_cadastro_fica_sem_ligar():
    c = Clientes(MESTRE)
    for nome in ("Vários", "", None, "*", "Energia", "Norte", "Grupo Sol Norte"):
        assert c.oficial(nome) is None, nome
    assert c.id("Vários") is None


def test_cliente_excluido_do_cadastro_nao_recebe_nome():
    assert Clientes(MESTRE).oficial("Serra Antiga") is None


def test_dois_clientes_com_o_mesmo_nome_no_cadastro_nao_ligam():
    c = Clientes(MESTRE + [{"cliente_id": 8, "nome": "ventosul", "excluido": "não"}])
    assert c.oficial("VentoSul") is None
    assert c.oficial("VentoSul Energia") is None            # nem pelo começo do nome
    assert c.oficial("Vento") is None
    assert c.oficial("Sol Norte Energia") == "Sol Norte"    # os outros clientes seguem ligando


def test_cadastro_vazio_nao_liga_ninguem():
    assert Clientes([]).oficial("Sol Norte") is None
    assert Clientes(None).oficial("Sol Norte") is None
