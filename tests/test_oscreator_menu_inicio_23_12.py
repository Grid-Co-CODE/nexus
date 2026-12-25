"""O menu e o Início do OS Creator (Levi, 23/12/2026): "clicando em cima do creator já abre a tela de início [...] já mata essa
abinha de início aqui lateral [...] A parte de engenharia, pode tirar do início e pode tirar dessas abinhas [...] Em
tradicional, troca para OS do zero"."""
import re

import pytest

from nexus.torres import descobrir_torres, montar_menu


def _os(menu):
    return next((m for m in menu if m["id"] == "os"), None)


def _torre():
    return next(t for t in descobrir_torres() if t.id == "os")


def test_o_nome_da_torre_e_a_capa_e_a_lista_perde_o_inicio_e_a_engenharia():
    t = _os(montar_menu(descobrir_torres(), None))
    assert t["capa"]["url"] == "/t/os/inicio"
    nomes = [x["nome"] for x in t["telas"]]
    assert "Início" not in nomes and "Engenharia" not in nomes and "Tradicional" not in nomes
    assert "OS do zero" in nomes and nomes[0] == "Histórico de OS"
    # as outras torres seguem como eram: o nome abre e fecha a lista
    assert all(m["capa"] is None for m in montar_menu(descobrir_torres(), None) if m["id"] != "os")


@pytest.mark.parametrize("marcadas, capa, telas", [
    ({"os/inicio"}, True, 0),                          # só a capa: a torre aparece, sem item
    ({"os/historico"}, False, 1),                      # sem a capa: a torre como as outras
    ({"os/inicio", "os/historico"}, True, 1)])
def test_a_capa_segue_a_permissao(marcadas, capa, telas):
    t = _os(montar_menu([_torre()], None, liberadas=marcadas))
    assert (t["capa"] is not None) is capa and len(t["telas"]) == telas


def test_sem_nenhuma_tela_a_torre_nao_aparece():
    assert _os(montar_menu([_torre()], None, liberadas={"pcm/quadro"})) is None


def test_a_pagina_leva_o_nome_da_torre_ao_inicio(logado):
    h = logado.get("/t/os/historico").get_data(as_text=True)
    menu = h.split('class="menu"', 1)[1].split("</aside>", 1)[0]
    assert re.search(r'<a class="torre-capa" href="/t/os/inicio" title="OS Creator"', menu)
    assert len(re.findall(r'href="/t/os/inicio"', menu)) == 1                      # sem o item repetido
    assert "/t/os/engenharia" not in menu and ">OS do zero<" in re.sub(r"\s+(?=<)|(?<=>)\s+", "", menu)
    # na própria capa, é o nome da torre que fica marcado
    h = logado.get("/t/os/inicio").get_data(as_text=True)
    assert re.search(r'<a class="torre-capa" href="/t/os/inicio"[^>]*aria-current="page"', h)


def test_o_endereco_salvo_da_engenharia_leva_ao_inicio(logado):
    r = logado.get("/t/os/engenharia")
    assert r.status_code == 302 and r.headers["Location"].endswith("/t/os/inicio")


# a Personalização (casca/personaliza.py) entrou na main no mesmo dia: o que as duas juntas não podem quebrar
def test_quem_so_tem_o_inicio_do_os_creator_abre_as_paginas(logado, monkeypatch):
    """A torre só com a capa vem sem item, e "a 1ª tela da lista" (o atalho do símbolo) caía: toda página dava erro."""
    from nexus.auth import setor_telas
    de_verdade = setor_telas.acesso
    monkeypatch.setattr(setor_telas, "acesso", lambda *a, **k: {**de_verdade(*a, **k), "tudo": False, "telas": {"os/inicio"}})
    for barra in ("lista", "icones"):
        logado.set_cookie("nexus_barra", barra)
        r = logado.get("/t/os/inicio")
        assert r.status_code == 200 and 'data-primeira="/t/os/inicio"' in r.get_data(as_text=True), barra


def test_na_barra_de_icones_o_simbolo_leva_ao_inicio(logado):
    """O desenho dela conta com o ícone direto no `summary`: não há link dentro, e o clique segue o endereço da capa."""
    logado.set_cookie("nexus_barra", "icones")
    h = logado.get("/t/os/historico").get_data(as_text=True)
    assert 'class="torre-capa"' not in h
    assert re.search(r'<summary title="OS Creator" data-primeira="/t/os/inicio" data-capa>\s*<i class="ph-duotone', h)
    assert 's.hasAttribute("data-capa")' in h
