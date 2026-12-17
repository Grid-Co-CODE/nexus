"""A usina que a FONTE deixou de listar, no sino do topo (15/12/2026).

Em 11/12/2026 a API PV deixou de listar 17 plantas da Thopen e elas saíram da Sala sem aviso; quem percebeu foi a Ana
Barros, 4 dias depois ("tem algumas usinas que não tem aparecido para mim na sala de controle [...] Segredo e Pharmas são
casos"). A plataforma passou a manter a usina na tela como sem comunicação e a soltar UM aviso por fonte
(`sala_controle.Avisos.da_fonte`, tipo "fonte"); o Nexus descartava todo tipo que não fosse "parou" ou "voltou". Aqui: o
sino guarda e mostra o tipo novo; o pop-up do canto segue só com tracker e string (escolha do Levi de 08/12). Nenhum teste
vai à rede; usinas e fontes são de mentira.
"""
import re
from urllib.parse import parse_qs, urlsplit

import pytest

from nexus.performance import sala_avisos

CFG = {"NEXUS_PLATAFORMA_URL": "http://plataforma.falsa:5050", "NEXUS_PLATAFORMA_TOKEN": "chave-de-teste"}
FONTE = "Cliente Teste · Fonte Teste"


@pytest.fixture(autouse=True)
def _limpo():
    sala_avisos.limpar()
    yield
    sala_avisos.limpar()


def _fonte(i, usinas, fonte=FONTE, em="2026-12-15 11:00"):
    return {"id": i, "tipo": "fonte", "usina": usinas[0], "fonte": fonte, "usinas": list(usinas), "em": em, "inicio": em,
            "trackers": [], "strings": [], "inv": [], "trk": []}


def _parou(i, usina="Usina Teste 9"):
    return {"id": i, "tipo": "parou", "usina": usina, "em": "2026-12-15 11:00", "inicio": "2026-12-15 10:40",
            "trackers": ["Tracker 3"], "strings": [], "inv": [], "trk": ["Tracker 3"]}


def test_a_copia_guarda_o_aviso_da_fonte_e_segue_recusando_o_que_nao_conhece():
    a = sala_avisos._limpo(_fonte(4, ["Usina Teste 1", "Usina Teste 2", 7, {"x": 1}]))
    assert a["tipo"] == "fonte" and a["fonte"] == FONTE and a["usinas"] == ["Usina Teste 1", "Usina Teste 2", "7"]
    assert a["trackers"] == [] and a["strings"] == []
    assert sala_avisos._limpo({"id": 5, "tipo": "outro", "usina": "X"}) is None
    assert "fonte" not in sala_avisos._limpo(_parou(6))                          # o aviso de sempre sai igual a antes


def test_a_frase_diz_a_fonte_e_quantas_usinas_ela_deixou_de_listar():
    um = sala_avisos.item(sala_avisos._limpo(_fonte(1, ["Usina Teste 1"])), hoje="2026-12-15")
    assert um["usina"] == "Usina Teste 1" and um["hora"] == "11:00"
    assert um["partes"] == [(FONTE + " deixou de listar esta usina", "alerta")] and um["quais"] == ""
    q = parse_qs(urlsplit(parse_qs(urlsplit(um["link"]).query)["p"][0]).query)
    assert q["usina"] == ["Usina Teste 1"]                                       # abre a Sala nela

    nomes = ["Usina Teste %d" % n for n in range(1, 8)]
    v = sala_avisos.item(sala_avisos._limpo(_fonte(2, nomes)), hoje="2026-12-15")
    assert v["usina"] == FONTE                                                   # o título é a fonte, não a 1ª usina
    assert v["partes"] == [("Deixou de listar 7 usinas", "alerta")]
    assert v["quais"] == "Usina Teste 1, Usina Teste 2, Usina Teste 3, Usina Teste 4, Usina Teste 5 e mais 2"
    assert v["link"] == "/t/performance/sala-de-controle"                        # várias usinas: a Sala

    # a plataforma antiga não manda a lista nem a fonte: vale a usina do aviso
    sem = sala_avisos.item(sala_avisos._limpo({"id": 3, "tipo": "fonte", "usina": "Usina Teste 1", "em": "2026-12-15 11:00"}),
                           hoje="2026-12-15")
    assert sem["usina"] == "Usina Teste 1" and sem["partes"] == [("A fonte deixou de listar esta usina", "alerta")]


def test_vai_ao_sino_e_nao_ao_popup(monkeypatch, tmp_path):
    cfg = dict(CFG, NEXUS_DADOS=str(tmp_path))

    def pronto(avisos):
        monkeypatch.setattr(sala_avisos, "ler", lambda c, desde=None: {"seq": max(a["id"] for a in avisos),
                                                                        "avisos": [sala_avisos._limpo(a) for a in avisos]})
        sala_avisos.copia(CFG, em_fundo=False)
    pronto([_parou(1)])
    sala_avisos.do_sino(cfg, "pessoa@exemplo.test", em_fundo=False)              # a pessoa começa do 1
    sala_avisos.limpar()
    pronto([_parou(1), _fonte(2, ["Usina Teste 1", "Usina Teste 2"]), _parou(3)])
    d = sala_avisos.do_sino(cfg, "pessoa@exemplo.test", em_fundo=False)
    assert d["n"] == 2 and [i["tipo"] for i in d["itens"]] == ["parou", "fonte"]
    p = sala_avisos.do_popup(cfg, "pessoa@exemplo.test", 0, em_fundo=False)
    assert p["n_sino"] == 2 and [a["id"] for a in p["avisos"]] == [3]            # o pop-up segue só com tracker e string


def test_o_sino_desenha_o_aviso_da_fonte(app, monkeypatch):
    dado = {"n": 1, "seq": 4, "itens": [sala_avisos.item(sala_avisos._limpo(
        _fonte(4, ["Usina Teste 1", "Usina Teste 2"])), hoje="2026-12-15")]}
    monkeypatch.setattr(sala_avisos, "do_sino", lambda cfg, email, **k: dado)
    monkeypatch.setattr(sala_avisos, "recebe", lambda acesso: True)    # do setor Performance (só ele recebe, 17/12/2026)
    c = app.test_client()
    with c.session_transaction() as s:
        s.update(logado=True, admin=True, usuario={"email": "pessoa@exemplo.test", "nome": "Pessoa"}, casca_codigo="x")
    html = c.get("/").get_data(as_text=True)
    assert FONTE in html and "Deixou de listar 2 usinas" in html and "Usina Teste 1 e Usina Teste 2" in html
    # o ícone próprio na MESMA linha do sino (a página tem outros `ph-plugs`)
    assert re.search(r'ph-plugs"></i></span>(?:(?!</li>).)*' + re.escape(FONTE), html, re.S)
    assert 'data-tr-seq="4" data-tr-n="1"' in html
