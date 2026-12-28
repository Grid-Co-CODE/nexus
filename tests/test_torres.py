import re

from nexus.torres import descobrir_torres, montar_menu, telas_com_conteudo


def test_catorze_torres_descobertas():
    ids = [t.id for t in descobrir_torres()]
    # eram 14 até 12/11/2026: a torre Contratos e clientes saiu do menu (Levi: "Essa parte de contrato e clientes aqui
    # vai sumir, vai ser absorvido por outras seções"). Voltaram a 14 em 25/12/2026, com a do técnico de campo
    assert len(ids) == 14 and "contratos" not in ids and "tecnico" in ids
    assert ids[0] == "comando"
    assert len(set(ids)) == 14
    # OS Creator entra logo abaixo da Base (pedido do Levi, 29/09).
    assert ids[-2:] == ["base", "os"]
    # Início é um botão da casca, não uma torre com sub-telas (pedido do Levi, 29/09).
    assert "inicio" not in ids


def test_toda_tela_responde_logado(logado):
    for torre in descobrir_torres():
        assert torre.telas, torre.id
        for tela in torre.telas:
            resp = logado.get(f"/t/{torre.id}/{tela.id}")
            if tela.do_tecnico:
                # a visão do técnico (25/12/2026): o administrador só a abre no Modo técnico; fora dele, o Início
                assert resp.status_code == 302 and resp.headers["Location"].endswith("/"), tela.id
                continue
            if tela.so_do_cliente:
                # a tela só do cliente (a Visão do cliente, 09/11/2026) leva quem é da Grid à Visão do responsável; os
                # Chamados do cliente (16/12/2026), à tela dona deles, as Garantias do OS Creator
                dona = "/os/chamados/acompanhamento" if tela.id == "chamados" else "/t/campo/responsaveis"
                assert resp.status_code == 302 and resp.headers["Location"].endswith(dona), tela.id
                continue
            if tela.dentro_de and resp.status_code == 302:
                # a tela que é só a permissão de uma parte de outra (a Recoleta pelas fontes, 17/11/2026, mora dentro da
                # Coletas): o endereço dela leva à tela de que ela faz parte
                # (a aba de outra tela leva a ela com o ?aba=: o Mapa base nas Chaves das fontes, 28/11/2026)
                assert resp.headers["Location"].split("?")[0].endswith(f"/t/{torre.id}/{tela.dentro_de}"), (torre.id, tela.id)
                continue
            if resp.status_code == 302 and any(f.dentro_de == tela.id for f in torre.telas):
                # o item que é só a porta das abas (a Validação de dados, 09/12/2026): leva a uma tela de dentro dele, e
                # ela responde
                destino = resp.headers["Location"].split("?")[0]
                assert any(destino.endswith(f"/t/{torre.id}/{f.id}") for f in torre.telas if f.dentro_de == tela.id), tela.id
                assert logado.get(destino).status_code == 200, (torre.id, tela.id)
                continue
            assert resp.status_code == 200, (torre.id, tela.id)
            assert tela.nome in resp.get_data(as_text=True)


def test_tela_inexistente_404(logado):
    assert logado.get("/t/cos/nao-existe").status_code == 404


def test_menu_segue_o_catalogo():
    torres = descobrir_torres()
    menu = montar_menu(torres, None)
    assert [m["id"] for m in menu] == [t.id for t in torres if t.id != "tecnico"]     # a do técnico, só no menu dele
    assert not any(m["aberta"] for m in menu)
    assert not any("sua" in m for m in menu)          # a cadeira saiu em 12/10/2026: os setores a substituíram


def test_menu_abre_a_torre_atual():
    menu = montar_menu(descobrir_torres(), "pcm")
    assert [m["id"] for m in menu if m["aberta"]] == ["pcm"]


def test_menu_so_com_as_telas_do_setor():
    """Base → Acessos (12/10/2026): só as telas liberadas; torre sem nenhuma some; None = tudo (o administrador)."""
    torres = descobrir_torres()
    menu = montar_menu(torres, None, liberadas={"pcm/quadro", "cos/mesa", "performance/etm"})
    assert [m["id"] for m in menu] == ["cos", "pcm", "performance"]
    # as ETMs são aba da Validação de dados desde 09/12/2026: quem tem só elas vê o item da Validação
    assert [[s["id"] for s in m["telas"]] for m in menu] == [["mesa"], ["quadro"], ["validacao"]]
    assert montar_menu(torres, None, liberadas=set()) == []
    assert len(montar_menu(torres, None, liberadas=None)) == len(torres) - 1         # menos a do técnico de campo


def test_tela_com_view_propria_conta_como_conteudo(app):
    """O verde do menu sai do mapa de rotas: view própria conta, placeholder não (Levi, 04/10/2026)."""
    prontas = telas_com_conteudo(app)
    assert "/t/base/governanca" in prontas        # view própria
    assert "/t/pcm/quadro" in prontas
    assert "/t/cos/mesa" in prontas               # 05/11/2026: a Mesa do operador deixou de ser placeholder
    # 03/11/2026: o Comando ganhou a Caixa de entrada e os Insights (os setores conversando); a Sala de comando segue placeholder
    assert "/t/comando/caixa-de-entrada" in prontas and "/t/comando/insights" in prontas
    assert "/t/comando/sala-de-comando" not in prontas


def test_menu_pinta_de_verde_so_o_que_tem_conteudo(logado):
    html = logado.get("/").get_data(as_text=True)
    classe = {torre: extra for extra, torre in re.findall(r'<details class="torre( com-conteudo)?" data-torre="([^"]+)"', html)}
    assert len(classe) == 13
    assert classe["base"] and classe["os"]
    assert classe["comando"]          # 03/11/2026: Caixa de entrada e Insights
    assert '<a href="/t/base/governanca" class="com-conteudo"' in html
    assert 'href="/t/cos/mesa" class="com-conteudo"' in html
    assert 'href="/t/comando/sala-de-comando" class="com-conteudo"' not in html   # ainda placeholder


def test_aviso_aponta_a_pasta_certa(app):
    """A torre "os" mora em oscreator/; o aviso da tela tem de mandar o dev para a pasta que existe.

    Desde 30/09 as telas da torre "os" abrem o clone do OS Creator em vez do aviso, então o aviso é conferido
    no próprio template — é ele que a vitrine estática e toda tela sem view usam."""
    from flask import render_template

    torre = next(t for t in descobrir_torres() if t.id == "os")
    with app.test_request_context("/t/os/inicio"):
        html = render_template("tela.html", torre=torre, tela=torre.telas[0])
    assert "nexus/torres/oscreator/" in html
