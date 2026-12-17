"""O alarme de TEMPERATURA da Sala no sino e no pop-up do canto (17/12/2026).

Levi: "quero que fique mostrando o sensor de temperatura em tempo real. Caso chegue a 50 graus, manda um alarme, certo?
Manda notificação avisando", do inversor e do módulo. A plataforma solta UM aviso por usina por dia
(`sala_controle.Avisos.da_temperatura`, tipo "temperatura"); o Nexus descartava todo tipo que não conhecia. Aqui: a cópia
guarda o tipo novo, a frase diz o inversor e a temperatura em vermelho, vai ao sino e ao pop-up, e o link abre a Sala no
inversor citado (só o módulo: a aba ETM). Nenhum teste vai à rede; usinas são de mentira.
"""
import re
from urllib.parse import parse_qs, urlsplit

import pytest

from nexus.performance import porta, sala_avisos

CFG = {"NEXUS_PLATAFORMA_URL": "http://plataforma.falsa:5050", "NEXUS_PLATAFORMA_TOKEN": "chave-de-teste"}


@pytest.fixture(autouse=True)
def _limpo():
    sala_avisos.limpar()
    yield
    sala_avisos.limpar()


def _temp(i, usina="Usina Teste 1", **t):
    return {"id": i, "tipo": "temperatura", "usina": usina, "em": "2026-12-17 12:30", "inicio": "2026-12-17 12:30",
            "temp": t, "trackers": [], "strings": [], "inv": [t["inv"]] if t.get("inv") else [], "trk": []}


def _parou(i):
    return {"id": i, "tipo": "parou", "usina": "Usina Teste 9", "em": "2026-12-17 11:00", "inicio": "2026-12-17 10:40",
            "trackers": ["Tracker 3"], "strings": [], "inv": [], "trk": ["Tracker 3"]}


def _q(link):
    return parse_qs(urlsplit(parse_qs(urlsplit(link).query)["p"][0]).query)


def test_a_copia_guarda_a_temperatura_so_com_numero():
    a = sala_avisos._limpo(_temp(1, inv="Inversor 1.2", c=57.44, n=3, mod="61"))
    assert a["tipo"] == "temperatura" and a["temp"] == {"inv": "Inversor 1.2", "c": 57.4, "n": 3, "mod": None}
    assert a["inv"] == ["Inversor 1.2"]
    assert "temp" not in sala_avisos._limpo(_parou(2))                           # o aviso de sempre sai igual a antes


def test_a_frase_diz_o_inversor_e_o_modulo_em_vermelho_e_abre_a_sala_nele():
    i = sala_avisos.item(sala_avisos._limpo(_temp(1, inv="Inversor 1.2", c=57.4, n=3, mod=61.2)), hoje="2026-12-17")
    assert i["usina"] == "Usina Teste 1" and i["hora"] == "12:30" and i["quais"] == ""
    assert i["partes"] == [("Inversor 1.2 a 57 °C · 3 inversores em 50 °C ou mais", "critico"), ("Módulo a 61 °C", "critico")]
    q = _q(i["link"])
    assert q["usina"] == ["Usina Teste 1"] and q["aba"] == ["str"] and q["inv"] == ["Inversor 1.2"]

    um = sala_avisos.item(sala_avisos._limpo(_temp(2, inv="1.1", c=50.0, n=1)), hoje="2026-12-17")
    assert um["partes"] == [("1.1 a 50 °C", "critico")]

    so_mod = sala_avisos.item(sala_avisos._limpo(_temp(3, mod=63.0)), hoje="2026-12-17")
    assert so_mod["partes"] == [("Módulo a 63 °C", "critico")]
    q = _q(so_mod["link"])
    assert q["aba"] == ["etm"] and "inv" not in q                                # só o módulo: a estação
    d = "/painel/sala-de-controle?usina=Usina+Teste+1&aba=etm"
    assert porta.destino_permitido(d) == d                                       # a porta deixa a aba nova passar


def test_vai_ao_sino_e_ao_popup(monkeypatch, tmp_path):
    cfg = dict(CFG, NEXUS_DADOS=str(tmp_path))

    def pronto(avisos):
        monkeypatch.setattr(sala_avisos, "ler", lambda c, desde=None: {"seq": max(a["id"] for a in avisos),
                                                                        "avisos": [sala_avisos._limpo(a) for a in avisos]})
        sala_avisos.copia(CFG, em_fundo=False)
    pronto([_parou(1)])
    sala_avisos.do_sino(cfg, "pessoa@exemplo.test", em_fundo=False)              # a pessoa começa do 1
    sala_avisos.limpar()
    pronto([_parou(1), _temp(2, inv="Inversor 1.2", c=55.0, n=1), _parou(3)])
    d = sala_avisos.do_sino(cfg, "pessoa@exemplo.test", em_fundo=False)
    assert d["n"] == 2 and [i["tipo"] for i in d["itens"]] == ["parou", "temperatura"]
    p = sala_avisos.do_popup(cfg, "pessoa@exemplo.test", 0, em_fundo=False)
    assert [a["id"] for a in p["avisos"]] == [2, 3] and p["avisos"][0]["partes"][0][1] == "critico"


def test_o_sino_desenha_o_aviso_com_o_termometro(app, monkeypatch):
    dado = {"n": 1, "seq": 4, "itens": [sala_avisos.item(sala_avisos._limpo(
        _temp(4, inv="Inversor 1.2", c=55.0, n=1)), hoje="2026-12-17")]}
    monkeypatch.setattr(sala_avisos, "do_sino", lambda cfg, email, **k: dado)
    monkeypatch.setattr(sala_avisos, "recebe", lambda acesso: True)    # do setor Performance (só ele recebe, 17/12/2026)
    c = app.test_client()
    with c.session_transaction() as s:
        s.update(logado=True, admin=True, usuario={"email": "pessoa@exemplo.test", "nome": "Pessoa"}, casca_codigo="x")
    html = c.get("/").get_data(as_text=True)
    assert "Inversor 1.2 a 55 °C" in html
    assert re.search(r'ph-thermometer"></i></span>(?:(?!</li>).)*Usina Teste 1', html, re.S)
