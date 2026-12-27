"""As cores de cada paleta (a Paleta Nexus de 04/11/2026): o escuro ao lado do claro, lidos do CSS que está no ar. Desde
25/12/2026 moram na Personalização, para todos (Levi: "inclua as paletas dentro da personalização, a pessoa clica em três
pontos de cada tema e vê a paleta"); o item saiu do menu da conta."""
import pytest

from nexus.casca import paleta_tokens as PA
from nexus.casca import personaliza as P


def _pessoa(app):
    c = app.test_client()
    with c.session_transaction() as s:
        s.update(logado=True, admin=False, usuario={"email": "pessoa@exemplo.test", "nome": "Pessoa de Teste"})
    return c


def test_os_tres_pontos_de_cada_paleta(app, logado):
    conta = logado.get("/").get_data(as_text=True).split('class="conta-caixa"', 1)[1].split("</details>", 1)[0]
    assert "/t/base/paleta" not in conta and "Paleta Nexus" not in conta and "/t/base/personalizacao" in conta
    for c in (logado, _pessoa(app)):                                          # todos, e não só o administrador
        pag = c.get("/t/base/personalizacao").get_data(as_text=True)
        for pid, nome, _ in P.PALETAS:
            assert f'data-ver-paleta href="/t/base/paleta?p={pid}"' in pag
            assert f'aria-label="Ver as cores do estilo {nome}"' in pag


@pytest.mark.parametrize("pid,nome", [(o[0], o[1]) for o in P.PALETAS])
def test_cada_paleta_mostra_as_cores_dela(app, pid, nome):
    c = _pessoa(app)
    r = c.get(f"/t/base/paleta?p={pid}")
    pag = r.get_data(as_text=True)
    assert r.status_code == 200 and f'id="pal-titulo">{nome}</h1>' in pag
    with app.app_context():
        esc, cla = PA.tokens(pid)
        grid = PA.tokens("grid")
    for t in (esc, cla):                                                      # a cor da paleta, e não a da Grid
        assert f'<code style="color:{t["tinta-2"]}">{t["superficie"]}</code>' in pag
    assert (esc["superficie"] == grid[0]["superficie"]) is (pid == "grid")
    assert (esc["critico"], cla["critico"]) == (grid[0]["critico"], grid[1]["critico"])      # o semáforo é o mesmo
    # em uso, só a etiqueta; as outras, o botão que troca
    assert ("Usar este estilo" in pag) is (pid != "grid") and ('name="paleta" value="%s"' % pid in pag) is (pid != "grid")


def test_a_da_grid_e_lida_do_css(app, logado):
    assert logado.get("/t/base/paleta?p=xadrez").status_code == 404
    r = logado.get("/t/base/paleta")
    pag = r.get_data(as_text=True)
    assert r.status_code == 200 and "Início · escuro" in pag and "Início · claro" in pag
    with app.app_context():
        esc, cla = PA.tokens()
    assert esc["fundo"] == "#090d18" and cla["fundo"] == "#ffffff"           # o escuro de sempre e o claro de agora
    assert f'<code style="color:{esc["tinta-2"]}">{esc["superficie"]}</code>' in pag
    # todo token, nenhum a mais; fora os --tema-* (o desenho do fundo, a sombra), que não são uma cor só; a segunda cor é, e entra
    amostras = [k for k in esc if not k.startswith("tema-") or k == "tema-2"]
    assert pag.count("<code>--") == len(amostras) and "tema-2" in amostras


def test_sem_login_nao_ve(app):
    assert app.test_client().get("/t/base/paleta").status_code in (302, 401)


def test_o_contraste_do_texto():
    assert PA.contraste("#ffffff", "#000000") == 21.0
    assert PA.contraste("rgba(0,0,0,.5)", "#ffffff") < PA.contraste("#000000", "#ffffff")
    assert PA.contraste("var(--x)", "#ffffff") is None
