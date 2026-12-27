"""Quem vê o Nexus Pocket (27/12/2026, `Tela.acompanha`): cada opção segue a tela do computador, sem marca nova em Base →
Acessos, e ver o Pocket não abre mais nada. O banco é o falso do test_campo_visao."""
import json
import re

import pytest
from test_campo_visao import banco  # noqa: F401  (fixture)
from test_setor_telas import ANA, CAIO, DADOS, URL, _como, _salvar, _sem_copias, setores  # noqa: F401  (fixtures)

from nexus import pocket as P
from nexus.auth import setor_telas as ST
from nexus.cadastro import setor_ids as SID

POCKET = "/t/os/pocket"


def test_cada_opcao_segue_a_tela_dela():
    assert P.areas_de(None) == ["ocorrencias", "rondas", "analise", "tempo", "os"]
    assert P.areas_de({"campo/rondas", "performance/sala-de-controle"}) == ["rondas", "tempo"]
    assert P.areas_de({"os/historico"}) == ["os"]
    assert P.areas_de({"campo/equipe", "performance/gerencial"}) == []


def test_ver_o_pocket_nao_abre_o_os_creator(app):
    with app.test_request_context("/"):
        rondas = ST.com_as_de_fora({"campo/rondas"})
        assert ST.pode(POCKET, rondas) and ST.pode(POCKET + "/dados/rondas", rondas)
        assert not ST.pode("/os/historico", rondas) and not ST.pode("/t/os/inicio", rondas) and not ST.pode("/t/os/outra", rondas)
        assert ST.pode(POCKET, ST.com_as_de_fora({"os/clonagem"}))
        # a marca gravada quando ele ainda se marcava não vale sozinha
        assert not ST.pode(POCKET, ST.com_as_de_fora({"os/pocket"})) and not ST.pode("/os/", ST.com_as_de_fora({"os/pocket"}))
        assert not ST.pode(POCKET, {"campo/equipe"})


def _areas(html: str) -> list[str]:
    return json.loads(re.search(r'id="np-dados"[^>]*>(.*?)</script>', html, re.S).group(1))["areas"]


@pytest.mark.parametrize("telas, areas", [
    (["campo/rondas"], ["rondas"]), (["cos/normalizacoes", "performance/analise-das-usinas"], ["ocorrencias", "analise"])])
def test_o_setor_ve_o_pocket_com_as_opcoes_dele(app, setores, logado, telas, areas):
    assert _salvar(logado, SID.PERFORMANCE, telas).status_code == 303
    ana = _como(app, ANA)
    r = ana.get(POCKET)
    h = r.get_data(as_text=True)
    assert r.status_code == 200 and _areas(h) == areas
    menu = h.split('<nav class="menu"', 1)[1].split("</nav>", 1)[0]
    assert menu.count(POCKET) == 1 and 'data-torre="os"' not in menu       # o item à parte, sem a área do OS Creator
    assert 'data-torre="os"' not in ana.get("/").get_data(as_text=True)
    assert ana.get("/t/os/historico", headers=DADOS).status_code == 403


def test_sem_nenhuma_opcao_nao_ha_pocket(app, setores, logado):
    assert _salvar(logado, SID.PERFORMANCE, ["campo/equipe"]).status_code == 303
    ana = _como(app, ANA)
    assert ana.get(POCKET).status_code == 403 and POCKET not in ana.get("/t/campo/equipe").get_data(as_text=True)
    assert _como(app, CAIO).get(POCKET).status_code == 403                 # sem setor


def test_o_pocket_nao_e_item_da_matriz(setores, logado):
    h = logado.get(URL).get_data(as_text=True)
    assert 'value="os/historico"' in h and 'value="os/pocket"' not in h


def test_o_cliente_e_o_tecnico_ficam_de_fora(app):
    from nexus.torres import descobrir_torres
    for t in descobrir_torres():
        for s in t.telas:
            assert not (s.acompanha and (s.do_cliente or s.do_tecnico))
    with app.test_request_context("/"):
        assert "os/pocket" not in ST.telas_do_cliente_possiveis() | ST.telas_do_tecnico_possiveis()


def test_as_opcoes_do_cliente_e_do_tecnico_sao_nenhuma(app, monkeypatch):
    """O cliente pode ter as Rondas e as Ocorrências marcadas, na versão recortada dele: o Pocket não recorta."""
    monkeypatch.setattr(ST, "acesso", lambda: {"tudo": False, "telas": {"campo/rondas", "cos/normalizacoes"}, "setor": None, "erro": ""})
    with app.test_request_context("/"):
        assert P.areas() == ["ocorrencias", "rondas"]
        for visao in ("visao_de_cliente", "visao_de_tecnico"):
            with monkeypatch.context() as m:
                m.setattr(ST, visao, lambda: True)
                assert P.areas() == []


def test_o_pocket_nao_gasta_as_vagas_do_os_creator():
    from nexus.casca import teto_os
    assert teto_os.do_os_creator({"PATH_INFO": "/t/os/historico"})
    assert not teto_os.do_os_creator({"PATH_INFO": POCKET + "/dados/usinas"})


@pytest.mark.parametrize("motivo, frase", [
    ("o Andamento não respondeu (URLError)", "O COS não respondeu."),
    ("o Andamento respondeu 502", "O COS não respondeu."),
    ("o Andamento respondeu algo que não é JSON", "O COS não respondeu."),
    ("Não consegui ler o banco do Nexus (TimeoutError)", "Não foi possível ler o banco do Nexus."),
    ("Faltam as de parte dos clientes: Alfa: o Andamento não respondeu (URLError); Beta (SP): fora do ar.",
     "Faltam as de parte dos clientes: Alfa: o COS não respondeu; Beta (SP): fora do ar.")])
def test_o_motivo_da_falha_nao_traz_o_nome_do_erro(motivo, frase):
    assert P.frase(motivo) == frase
