"""Torre COS, Monitoramento: a escolha de clientes e usinas de cada pessoa (11/12/2026).

O dono: "queria deixar um filtro em que o operador pudesse marcar quais usinas que ele quer ficar vendo no monitoramento.
Podendo selecionar mais de um cliente." Decisões dele: a escolha fica guardada no navegador (não no banco), e recorta a
tela inteira, a "Atenção agora" também, com o aviso à vista. A regra é a de nexus/cos/monitoramento.py (`Escolha`,
`escolha_do_pedido`, `na_escolha`, `opcoes_de_usina`); a rota grava o cookie. Dados fictícios, nada vai à rede."""
import re

import pytest
from werkzeug.datastructures import MultiDict

from nexus.cos import andamento as AND
from nexus.cos import monitoramento as MO
from tests.test_cos_monitoramento import AGORA, CHAVE, _curvas, _geracao, _leitura, _servir, _u

CAMINHO = "/t/cos/monitoramento"


def _com_sem_cliente():
    """A leitura de sempre e mais uma usina só de monitoramento, sem cliente nem código (como a Nova Iguaçu antes de
    ganhar o grupo da assistida): ela tem de aparecer sem escolha e poder ser marcada."""
    g = _geracao()
    g["usinas"].append(_u("scada-solta", None, "Usina Exemplo Solta", None, kw=50))
    return g


def _painel(escolha, g=None, **kw):
    return MO.painel(_leitura(g or _geracao()), None, AGORA, escolha=escolha, **kw)


def _ids(p):
    return [x["id"] for x in p.itens]


# --- a regra -----------------------------------------------------------------------------------------------------------

def test_sem_escolha_a_tela_mostra_tudo_como_antes():
    p = _painel(MO.Escolha(), _com_sem_cliente())
    assert sorted(_ids(p)) == ["scada-a1", "scada-b1", "scada-c1", "scada-solta", "sunop-mro100"]
    assert p.total == 5 and p.contagem["todas"] == 5 and p.usinas_fora == 0


def test_varios_clientes_marcados_somam():
    assert sorted(_ids(_painel(MO.Escolha(("Cliente A",))))) == ["scada-a1", "scada-b1"]
    p = _painel(MO.Escolha(("Cliente A", "Cliente B")))
    assert sorted(_ids(p)) == ["scada-a1", "scada-b1", "scada-c1", "sunop-mro100"]
    # as opções de cliente contam todas as usinas da leitura, antes do filtro (um contador que encolhe não diz quanto há)
    assert p.clientes == [("Cliente A", 2), ("Cliente B", 2)]


def test_as_usinas_marcadas_e_o_cliente_valem_juntos():
    p = _painel(MO.Escolha(usinas=("scada-a1", "sunop-mro100")))
    assert sorted(_ids(p)) == ["scada-a1", "sunop-mro100"]
    # a usina marcada E de um cliente marcado, como o Cliente e a Usina da PT
    p = _painel(MO.Escolha(("Cliente A",), ("scada-a1", "sunop-mro100")))
    assert _ids(p) == ["scada-a1"]
    assert p.contagem["todas"] == 1 and p.total == 4 and p.resumo["usinas"] == 1


def test_a_usina_sem_cliente_nem_codigo_se_marca_e_nao_some_sem_escolha():
    g = _com_sem_cliente()
    assert _ids(_painel(MO.Escolha(usinas=("scada-solta",)), g)) == ["scada-solta"]
    assert _ids(_painel(MO.Escolha((MO.SEM_CLIENTE,)), g)) == ["scada-solta"]
    assert ("scada-solta", "Usina Exemplo Solta — (sem cliente)") in _painel(MO.Escolha(), g).usinas


def test_a_escolha_recorta_tambem_a_atencao_agora():
    # a Dois está parada: com a escolha só no Cliente B, ela sai da tela e da "Atenção agora" (decisão do dono)
    p = _painel(MO.Escolha(("Cliente B",)))
    assert "scada-b1" not in [x["id"] for x in MO.parede(p)["atencao"]]
    assert "scada-b1" in [x["id"] for x in MO.parede(_painel(MO.Escolha()))["atencao"]]


def test_a_busca_e_a_situacao_seguem_valendo_dentro_da_escolha():
    e = MO.Escolha(("Cliente A", "Cliente B"))
    assert _ids(_painel(e, busca="sunop")) == ["sunop-mro100"]
    assert _ids(_painel(e, grupo="velhas")) == ["scada-c1"]
    assert _ids(_painel(MO.Escolha(("Cliente A",)), grupo="velhas")) == []


def test_a_lista_de_usinas_segue_os_clientes_e_nunca_esconde_uma_marca():
    todas = _painel(MO.Escolha()).usinas
    # por cliente e nome, com o cliente no texto (a caixa "Digite para filtrar" acha pelo cliente)
    assert todas[0] == ("scada-b1", "Usina Exemplo Dois — Cliente A") and len(todas) == 4
    # com o Cliente B marcado, a lista é a dele, e a marcada de outro cliente fica para poder ser desmarcada
    e = MO.Escolha(("Cliente B",), ("scada-a1", "scada-sumiu"))
    p = _painel(e)
    assert [u for u, _ in p.usinas] == ["scada-a1", "sunop-mro100", "scada-c1", "scada-sumiu"]
    assert p.usinas[-1] == ("scada-sumiu", "scada-sumiu (não veio nesta leitura)") and p.usinas_fora == 1
    # o cliente marcado que não veio nesta leitura fica nas opções, com 0
    assert ("Cliente Z", 0) in _painel(MO.Escolha(("Cliente Z",))).clientes


def test_a_parte_da_usina_sai_no_nome_como_no_cartao():
    g = _geracao()
    g["usinas"] = [_u("scada-j2", "EX-J200", "Junco", "Cliente A", sub_usina="2.1")]
    assert _painel(MO.Escolha(), g).usinas == [("scada-j2", "Junco · 2.1 — Cliente A")]


def test_de_onde_vem_a_escolha():
    guardada = MO.cookie_da_escolha(MO.Escolha(("Cliente B",), ("scada-a1",)))
    # 1) a pessoa aplicou agora (f=1): vale o endereço, mesmo vazio ("Mostrar todas")
    e = MO.escolha_do_pedido(MultiDict([("f", "1"), ("cliente", "Cliente A"), ("cliente", "Cliente B")]), guardada)
    assert e == MO.Escolha(("Cliente A", "Cliente B"), (), "pedido")
    e = MO.escolha_do_pedido(MultiDict([("f", "1")]), guardada)
    assert not e and e.origem == "pedido"
    # 2) o link com cliente, sem o f: vale o link, e a guardada não é lida
    assert MO.escolha_do_pedido(MultiDict([("cliente", "Cliente A")]), guardada) == MO.Escolha(("Cliente A",), (),
                                                                                               "endereco")
    # 3) nada no endereço: a guardada neste navegador
    assert MO.escolha_do_pedido(MultiDict([("situacao", "parada")]), guardada) == MO.Escolha(("Cliente B",),
                                                                                             ("scada-a1",), "guardada")
    # o videowall nunca lê a guardada
    assert not MO.escolha_do_pedido(MultiDict([("tv", "1")]), guardada, tv=True)


def test_o_endereco_digitado_a_mao_nao_entra_torto():
    a = MultiDict([("f", "1"), ("cliente", "  Cliente   A "), ("cliente", "Cliente A"), ("cliente", ""),
                   ("usina", "x" * (MO.ESCOLHA_TEXTO_MAX + 1)), ("usina", "scada-a1")])
    assert MO.escolha_do_pedido(a) == MO.Escolha(("Cliente A",), ("scada-a1",), "pedido")
    many = MultiDict([("f", "1")] + [("usina", f"scada-{i}") for i in range(MO.ESCOLHA_MAX_USINAS + 50)])
    assert len(MO.escolha_do_pedido(many).usinas) == MO.ESCOLHA_MAX_USINAS


def test_o_cookie_vai_e_volta_e_o_que_nao_cabe_nao_e_guardado():
    e = MO.Escolha(("Cliente Á & B", "Outro"), ("scada-par01-par02", "solaredge-123"))
    v = MO.cookie_da_escolha(e)
    assert v and MO.escolha_do_cookie(v) == MO.Escolha(e.clientes, e.usinas, "guardada")
    assert MO.cookie_da_escolha(MO.Escolha()) == ""
    # as ~150 usinas da leitura de hoje, marcadas uma a uma, cabem
    cento_e_cinquenta = MO.Escolha(usinas=tuple(f"scada-par{i:02d}-par{i + 1:02d}" for i in range(150)))
    assert MO.cookie_da_escolha(cento_e_cinquenta) is not None
    assert MO.cookie_da_escolha(MO.Escolha(usinas=tuple(f"scada-{i:0110d}" for i in range(60)))) is None
    # cookie estragado é "nenhuma escolha", nunca erro na tela
    assert not MO.escolha_do_cookie("%%%&&&") and not MO.escolha_do_cookie(None)


# --- a tela ------------------------------------------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def _limpa():
    AND.limpar_cache()
    yield
    AND.limpar_cache()


@pytest.fixture
def tela(app, logado, monkeypatch):
    app.config.update(NEXUS_COS_ANDAMENTO_URL="http://andamento.exemplo:3002", NEXUS_COS_ANDAMENTO_CHAVE=CHAVE,
                      NEXUS_COS_ANDAMENTO_CLIENTES="Cliente A,Cliente B")
    _servir(monkeypatch, {"/api/nexus/geracao": _geracao(), "/api/nexus/geracao/curvas": _curvas()})
    return logado


def _aviso(html):
    """O texto do aviso da escolha, com os espaços do template juntados ("" sem aviso)."""
    m = re.search(r'<p class="cos-mon-escolha".*?</p>', html, re.S)
    return " ".join(m.group(0).split()) if m else ""


def _guardada(cliente):
    c = cliente.get_cookie(MO.COOKIE_ESCOLHA, path=CAMINHO)
    return c.value if c else None


def test_aplicar_guarda_e_a_tela_volta_filtrada(tela):
    r = tela.get(f"{CAMINHO}?f=1&cliente=Cliente+B")
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "Usina Exemplo Três" in html and "Usina Exemplo Um" not in html
    assert "Mostrando 2 de 4 usinas" in _aviso(html) and "guardada neste navegador" in _aviso(html)
    assert MO.escolha_do_cookie(_guardada(tela)).clientes == ("Cliente B",)
    # abrindo pelo menu, sem nada no endereço: a escolha guardada vale, e o aviso diz
    html = tela.get(CAMINHO).get_data(as_text=True)
    assert "Usina Exemplo Três" in html and "Usina Exemplo Um" not in html and "Mostrando 2 de 4 usinas" in _aviso(html)
    # o pedaço de 30 s também
    d = tela.get(f"{CAMINHO}?parcial=1").get_json()
    assert "Usina Exemplo Um" not in d["html"] and "Mostrando 2 de 4 usinas" in _aviso(d["html"])
    # o "Mostrar todas" desfaz e apaga
    assert "f=1" in html and 'class="cos-mon-escolha-todas" href="?f=1"' in html
    html = tela.get(f"{CAMINHO}?f=1").get_data(as_text=True)
    assert "Usina Exemplo Um" in html and not _aviso(html) and _guardada(tela) is None
    assert "Usina Exemplo Um" in tela.get(CAMINHO).get_data(as_text=True)


def test_sem_escolha_nao_ha_aviso(tela):
    html = tela.get(CAMINHO).get_data(as_text=True)
    assert 'class="cos-mon-escolha"' not in html and "Usina Exemplo Um" in html and "Usina Exemplo Três" in html


def test_as_duas_listas_de_marcar_e_o_f_no_formulario(tela):
    html = tela.get(f"{CAMINHO}?f=1&cliente=Cliente+A&usina=scada-a1").get_data(as_text=True)
    assert '<select class="gc-campo" name="cliente" multiple' in html and '<select class="gc-campo" name="usina" multiple' in html
    assert '<input type="hidden" name="f" value="1">' in html
    assert '<option value="Cliente A" selected>Cliente A (2)</option>' in html
    assert '<option value="scada-a1" selected>Usina Exemplo Um — Cliente A</option>' in html
    # a lista de usinas segue o cliente marcado: as do Cliente B não estão nela
    assert 'value="scada-c1"' not in html
    assert "Mostrando 1 de 4 usinas</b>, pela sua escolha de clientes e usinas, guardada neste navegador." in _aviso(html)


def test_a_pilula_da_situacao_e_o_videowall_levam_todos_os_clientes(tela):
    html = tela.get(f"{CAMINHO}?f=1&cliente=Cliente+A&cliente=Cliente+B").get_data(as_text=True)
    # o endereço de antes perdia o 2º cliente: a pílula da situação levaria só o 1º
    assert "situacao=parada" in html and "cliente=Cliente+A&amp;cliente=Cliente+B&amp;situacao=parada" in html
    # o videowall leva a escolha no endereço, sem o f (ele não guarda nem lê o que está guardado)
    tela.get(f"{CAMINHO}?f=1&usina=scada-a1")
    html = tela.get(CAMINHO).get_data(as_text=True)
    assert 'href="?tv=1&amp;usina=scada-a1"' in html


def test_o_videowall_nao_le_a_escolha_guardada(tela):
    tela.get(f"{CAMINHO}?f=1&cliente=Cliente+B")
    html = tela.get(f"{CAMINHO}?tv=1").get_data(as_text=True)
    assert "Usina Exemplo Um" in html and "Usina Exemplo Três" in html
    # e com o cliente no endereço, um cliente por tela da parede, como antes
    html = tela.get(f"{CAMINHO}?tv=1&cliente=Cliente+A").get_data(as_text=True)
    assert "Usina Exemplo Um" in html and "Usina Exemplo Três" not in html and "· Cliente A" in html
    assert MO.escolha_do_cookie(_guardada(tela)).clientes == ("Cliente B",)


def test_o_link_de_alguem_nao_troca_a_escolha_guardada(tela):
    tela.get(f"{CAMINHO}?f=1&cliente=Cliente+B")
    html = tela.get(f"{CAMINHO}?cliente=Cliente+A").get_data(as_text=True)
    assert "Usina Exemplo Um" in html and "Mostrando 2 de 4" in _aviso(html)
    assert "guardada neste navegador" not in _aviso(html)
    assert MO.escolha_do_cookie(_guardada(tela)).clientes == ("Cliente B",)


def test_a_escolha_que_nao_cabe_vale_e_diz_que_nao_foi_guardada(tela):
    tela.get(f"{CAMINHO}?f=1&cliente=Cliente+B")
    longas = "&".join(f"usina=scada-{i:0110d}" for i in range(60))
    html = tela.get(f"{CAMINHO}?f=1&usina=scada-a1&{longas}").get_data(as_text=True)
    assert "Usina Exemplo Um" in html and "grande demais para guardar" in _aviso(html)
    # a anterior sai: guardada, ela voltaria no lugar da que a pessoa acabou de escolher
    assert _guardada(tela) is None
