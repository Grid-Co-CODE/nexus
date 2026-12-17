"""O atalho das Usinas no topo (17/12/2026, Levi: "entre a notificação ali do capacete com o nome do usuário, ficasse um
botão escrito usinas [...] abrir uma nova aba [...] porque muitas vezes a pessoa está com a tela travada criando um OS"):
a aba Usinas do Início numa aba NOVA, para quem é da Grid; o cliente (e o Modo cliente) não vê."""
from test_campo_responsaveis import manut, tela  # noqa: F401  (fixtures)
from test_campo_visao import banco  # noqa: F401
from test_campo_visao_cliente_0511 import cliente_tela  # noqa: F401
from test_clientes_chamados_os_16_12 import modo_cliente  # noqa: F401

BOTAO = ('class="gc-btn gc-btn--ui gc-btn--contorno topo-usinas" href="/?aba=usinas" target="_blank" rel="noopener"')


def test_quem_e_da_grid_ve_o_atalho_das_usinas_antes_da_conta(logado):
    html = logado.get("/t/campo/responsaveis").get_data(as_text=True)
    assert BOTAO in html and ">Usinas</span>" in html and "abre numa aba nova" in html
    topo = html.split('<header class="topo">', 1)[1].split("</header>", 1)[0]
    assert topo.index("topo-usinas") < topo.index('class="conta-topo"')
    # o destino abre para quem é da Grid
    assert logado.get("/?aba=usinas").status_code == 200


def test_sem_login_nao_ha_atalho(app):
    assert "topo-usinas" not in app.test_client().get("/entrar").get_data(as_text=True)


def test_o_cliente_nao_ve_o_atalho(cliente_tela, modo_cliente):
    html = modo_cliente.get("/t/campo/cliente").get_data(as_text=True)
    assert "Modo cliente" in html and "topo-usinas" not in html
