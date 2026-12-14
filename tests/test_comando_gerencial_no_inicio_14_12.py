"""A Visão gerencial (teste) sai do menu do Comando de quem a tem no Início, e o card "Fim do contrato" (14/12/2026).

Levi, 14/12/2026, com o Início do administrador (o portfólio da Visão gerencial) no ar: "Tire o visão gerencial do
comando já que já temos na página inicial" e "Na visão gerencial da página inicial a data de fim de contrato tá passando
o card".

O que estes testes seguram: o item some do menu (e da busca do menu) de quem vê tudo, o administrador, que tem o
portfólio no Início dele; o setor que tem a tela marcada em Base › Acessos não tem esse Início e segue com o item; a
tela, o endereço e a marca seguem (o clique num cliente, no Início, abre a tela); com ela aberta, quem acende no menu é o
Início, e o Comando não abre sozinho; e o cartão da capa nunca fica mais estreito que o valor dele."""
import re
from pathlib import Path

from nexus.auth import setor_telas
from nexus.torres import descobrir_torres, montar_menu, tela_no_inicio

from conftest import SENHA_TESTE
from test_campo_responsaveis import tela  # noqa: F401  (tela é fixture)
from test_campo_visao import banco  # noqa: F401  (banco é fixture)

RAIZ = Path(__file__).resolve().parent.parent
TELA = "/t/comando/visao-gerencial"
NOME = "Visão gerencial (teste)"


def _menu(liberadas):
    return {m["id"]: [t["nome"] for t in m["telas"]] for m in montar_menu(descobrir_torres(), None, liberadas=liberadas)}


def test_a_visao_gerencial_sai_do_menu_de_quem_ve_tudo():
    assert _menu(None)["comando"] == ["Caixa de entrada", "Nexus Insights", "Contratos", "Contestações"]


def test_o_setor_com_a_tela_marcada_segue_com_o_item():
    """O setor marcado em Base › Acessos não tem o Início do administrador: sem o item ele ficava com a tela e sem caminho."""
    assert _menu({"comando/visao-gerencial"})["comando"] == [NOME]
    assert NOME in _menu({"comando/caixa-de-entrada", "comando/visao-gerencial"})["comando"]


def test_a_tela_segue_declarada_marcavel_e_so_ela_e_do_inicio():
    torres = descobrir_torres()
    do_inicio = [f"{t.id}/{s.id}" for t in torres for s in t.telas if s.no_inicio]
    assert do_inicio == ["comando/visao-gerencial"]
    assert tela_no_inicio(torres, TELA) and tela_no_inicio(torres, TELA + "/dados.json")
    assert not tela_no_inicio(torres, "/t/comando/contratos") and not tela_no_inicio(torres, "/")
    assert not tela_no_inicio(torres, "/t/comando/visao-gerencial-x")


def test_a_tela_abre_e_quem_acende_no_menu_e_o_inicio(tela, logado):
    html = logado.get(TELA).get_data(as_text=True)
    assert 'id="vg"' in html and NOME in html                                    # a tela e o título dela seguem
    menu = html[html.index('<nav'):html.index('</nav>')]
    assert TELA not in menu                                                      # sem item no menu do administrador
    assert re.search(r'<a class="item-inicio" href="[^"]*/"\s+aria-current="page"', menu)
    assert not re.search(r'<details class="torre[^"]*" data-torre="comando"\s+open', menu)   # o Comando não abre sozinho
    # nas outras telas do Comando nada muda: o Comando abre e o Início não acende
    outra = logado.get("/t/comando/contratos").get_data(as_text=True)
    outra = outra[outra.index('<nav'):outra.index('</nav>')]
    assert re.search(r'data-torre="comando"\s+open', outra)
    assert not re.search(r'<a class="item-inicio" href="[^"]*/"\s+aria-current="page"', outra)


def test_o_inicio_do_administrador_segue_levando_a_tela(tela, cliente):
    assert cliente.post("/entrar", data={"senha": SENHA_TESTE}).status_code == 302
    with cliente.session_transaction() as s:
        s["admin"] = True
    html = cliente.get("/?setor=comando").get_data(as_text=True)
    assert f'data-base="{TELA}"' in html and "Abrir a Visão gerencial (teste)" in html


def test_o_setor_marcado_ve_o_item_na_pagina(tela, logado, monkeypatch):
    monkeypatch.setattr(setor_telas, "acesso", lambda: {"tudo": False, "telas": {"comando/visao-gerencial"}, "erro": "",
                                                        "setor": {"id": 999, "nome": "x"}})
    html = logado.get(TELA).get_data(as_text=True)
    menu = html[html.index('<nav'):html.index('</nav>')]
    assert f'{TELA}"' in menu and re.search(r'data-torre="comando"\s+open', menu)
    assert not re.search(r'<a class="item-inicio" href="[^"]*/"\s+aria-current="page"', menu)


def test_o_cartao_da_capa_nunca_fica_mais_estreito_que_o_valor():
    """A data inteira ("dd/mm/aaaa") saía pela borda: o valor não quebra e os três cartões do cliente dividiam os 430 px por igual."""
    css = (RAIZ / "nexus" / "static" / "gerencial.css").read_text(encoding="utf-8")
    cartao = re.search(r"\.vg-card\{([^}]*)\}", css).group(1)
    assert "min-width:min-content" in cartao and "flex:1 1 0" in cartao and "min-width:118px" not in cartao
    assert "min-width:90px" in re.search(r"\.vg-card-rot\{([^}]*)\}", css).group(1)      # o piso de 118 px segue
    assert "white-space:nowrap" in re.search(r"\.vg-card b\{([^}]*)\}", css).group(1)
