"""Performance › ETMs › Satélite (02/12/2026): a lista das usinas que recebem irradiação de satélite no BD.

Levi, 02/12/2026: "na parte de performance ETM, quero conseguir ter o controle das usinas que vão receber esses dados de
estação"; e, perguntado: o kWp do PR é o do cadastro do Nexus, os limiares 60-100% são fixos, tirar a usina deixa o que já
foi gravado, e quem mexe é a Performance e o administrador. O livro aqui é um arquivo do teste (nunca o banco)."""
import json

import pytest

from nexus.dados import catalogo
from nexus.performance import satelite_controle as SC

URL = "/t/performance/etm/satelite"
SAME = {"Sec-Fetch-Site": "same-origin"}
USINA_NOVA = {"id": 9001, "nome": "Usina Teste Sul", "cliente": "Cliente Teste", "kwp": 1234.5}


@pytest.fixture
def livro(app, tmp_path):
    p = tmp_path / "satelite.json"
    app.config["NEXUS_ETM_SATELITE_ARQUIVO"] = str(p)
    SC.limpar()
    yield p
    SC.limpar()


def _ler(p):
    return json.loads(p.read_text(encoding="utf-8"))


# ── o catálogo ───────────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_livro_esta_no_catalogo_antes_da_1a_gravacao_e_o_historico_so_cresce():
    l = catalogo.LIVRO_POR_NOME[SC.LIVRO]
    assert l.abas == (SC.ABA, SC.VISAO) and l.so_cresce == (SC.ABA,) and l.no_banco is False
    assert catalogo.aba_segue_a_regra(SC.ABA) and catalogo.aba_segue_a_regra(SC.VISAO)
    assert any(f.livro == f"{SC.LIVRO} · {SC.ABA}" for f in catalogo.FATOS)


# ── a lista inicial (a semente de 02/12) ─────────────────────────────────────────────────────────────────────────────
def test_sem_livro_valem_as_10_usinas_do_pedido_do_levi(app, livro):
    with app.app_context():
        est = SC.ler(app.config)
    assert est["existe"] is False and not est["erro"]
    v = SC.vigentes(est["decisoes"])
    assert len(v) == 10
    assert sorted(x["aba"] for x in v if x["modo"] == "colunas") == ["Castelo do Piauí", "Demerval Lobão", "Marialva"]
    assert {x["desde"] for x in v if x["modo"] == "colunas"} == {"2026-08-01"}
    assert {x["desde"] for x in v if x["modo"] == "ipoa"} == {"2026-11-06"}
    assert {x["aba"]: x["kwp"] for x in v}["Castelo do Piauí"] == 6801          # o kWp do cadastro do Nexus, não o da Info Geral


# ── gravar ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_1a_decisao_grava_a_semente_junto_e_a_visao_que_o_coletor_le(app, livro):
    with app.app_context():
        r = SC.decidir(app.config, bd="bd_performance", aba="Usina Teste Sul", ativo=True, usuario=None, modo="ipoa",
                       desde="2026-12-03", usina_id=9001, usina="Usina Teste Sul", kwp=1234.5)
    assert r["gravou"] and "passa a receber" in r["texto"]
    d = _ler(livro)
    assert len(d[SC.ABA]) == 11 and sum(1 for x in d[SC.ABA] if x["origem"] == "semente") == 10
    nova = d[SC.ABA][-1]
    assert (nova["bd"], nova["aba"], nova["modo"], nova["ativo"], nova["desde"], nova["kwp"], nova["origem"]) == \
        ("bd_performance", "Usina Teste Sul", "ipoa", "sim", "2026-12-03", 1234.5, "tela")
    assert len(d[SC.VISAO]) == 11 and set(d[SC.VISAO][0]) == set(SC.CAB_VISAO)


def test_tirar_nao_apaga_e_o_historico_so_cresce(app, livro):
    with app.app_context():
        r = SC.decidir(app.config, bd="bd_performance", aba="Nobres", ativo=False, usuario=None, usina="Nobres 1")
        assert "a partir de amanhã" in r["texto"] and "fica" in r["texto"]
        d = _ler(livro)
        assert len(d[SC.ABA]) == 11 and d[SC.ABA][-1]["ativo"] == "nao"
        assert "Nobres" not in {x["aba"] for x in d[SC.VISAO]} and len(d[SC.VISAO]) == 9
        h = SC.historico(SC.ler(app.config, forcar=True)["decisoes"])
        assert h[0]["acao"] == "tirou" and h[0]["aba"] == "Nobres"
        with pytest.raises(SC.Recusada, match="já não recebe"):
            SC.decidir(app.config, bd="bd_performance", aba="Nobres", ativo=False, usuario=None)


def test_a_mesma_decisao_nao_grava_de_novo_e_mudar_o_modo_grava(app, livro):
    with app.app_context():
        r = SC.decidir(app.config, bd="bd_performance", aba="Marialva", ativo=True, usuario=None, modo="colunas",
                       desde="2026-08-01", usina_id=83, usina="Marialva 1", kwp=2600)
        assert r == {"gravou": False, "texto": "Nada mudou."} and not livro.exists()
        r = SC.decidir(app.config, bd="bd_performance", aba="Marialva", ativo=True, usuario=None, modo="ipoa",
                       desde="2026-08-01", usina_id=83, usina="Marialva 1", kwp=2600)
        assert r["gravou"] and "segue recebendo" in r["texto"]
        h = SC.historico(SC.ler(app.config, forcar=True)["decisoes"])
        assert h[0]["acao"] == "mudou" and h[0]["modo"] == "ipoa"


@pytest.mark.parametrize("kw, motivo", [
    (dict(bd="bd_outro"), "BD que o Nexus não conhece"),
    (dict(aba=""), "Diga a aba"),
    (dict(modo="tudo"), "Modo que o Nexus não conhece"),
    (dict(usina_id=None), "Escolha a usina"),
    (dict(kwp=None), "sem potência|não tem potência"),
    (dict(desde="03/12/2026"), "fora do formato"),
])
def test_o_pedido_que_nao_vale_e_recusado_sem_gravar(app, livro, kw, motivo):
    p = dict(bd="bd_performance", aba="Usina Teste Sul", ativo=True, usuario=None, modo="ipoa", desde="2026-12-03",
             usina_id=9001, usina="Usina Teste Sul", kwp=1234.5)
    p.update(kw)
    with app.app_context():
        with pytest.raises(SC.Recusada, match=motivo):
            SC.decidir(app.config, **p)
    assert not livro.exists()


def test_sem_a_chave_do_banco_nada_e_gravado(app, monkeypatch):
    monkeypatch.setitem(app.config, "TESTING", False)
    monkeypatch.setattr(SC, "_ler_cru", lambda cfg: None)
    app.config.pop("GRIDCO_SQL_TOKEN", None)
    with app.app_context():
        with pytest.raises(SC.Recusada, match="GRIDCO_SQL_TOKEN"):
            SC.decidir(app.config, bd="bd_performance", aba="Usina Teste Sul", ativo=True, usuario=None, modo="ipoa",
                       desde="2026-12-03", usina_id=9001, usina="Usina Teste Sul", kwp=1234.5)


# ── a tela ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_tela_mostra_a_lista_a_regra_e_o_por_para_quem_pode(app, livro, logado):
    html = logado.get(URL).get_data(as_text=True)
    assert "Usinas que recebem satélite" in html and "Marialva 1" in html and "Elias Fausto 1" in html
    assert "Lista inicial de 02/12/2026" in html and "abaixo de 60%" in html and "Pôr uma usina" in html
    assert 'aria-current="page">Satélite' in html
    j = logado.get(URL + "/estado.json").get_json()
    assert len(j["usinas"]) == 10 and j["usinas"]["bd_performance|Marialva"]["dia"] is None


def test_a_aba_satelite_aparece_na_tela_das_etms():
    # desde 09/12/2026 a barra é a da Validação de dados (validacao_tela.ABAS), a mesma nas cinco abas
    from pathlib import Path
    from nexus.torres.performance import validacao_tela as V
    t = Path(__file__).resolve().parents[1] / "nexus/torres/performance/templates/performance/etm.html"
    assert '{% include "performance/_validacao_abas.html" %}' in t.read_text(encoding="utf-8")
    assert ("etm", "Satélite", "torre_performance.etm_satelite") in V.ABAS


def test_por_pela_tela_usa_o_kwp_do_cadastro_e_nao_o_da_pagina(app, livro, logado, monkeypatch):
    from nexus.torres.performance import etm_satelite_tela as T
    monkeypatch.setattr(T, "_usinas_do_cadastro", lambda: ([USINA_NOVA], ""))
    r = logado.post(URL + "/decidir", json={"ativo": "sim", "usina_id": "9001", "bd": "bd_performance",
                                             "aba": "Usina Teste Sul", "modo": "colunas", "desde": "2026-12-03",
                                             "kwp": "99999"}, headers=SAME)
    assert r.status_code == 200 and r.get_json()["ok"]
    x = _ler(livro)[SC.ABA][-1]
    assert x["kwp"] == 1234.5 and x["usina_id"] == 9001 and x["usina"] == "Usina Teste Sul"


def test_usina_fora_do_cadastro_e_recusada(app, livro, logado, monkeypatch):
    from nexus.torres.performance import etm_satelite_tela as T
    monkeypatch.setattr(T, "_usinas_do_cadastro", lambda: ([USINA_NOVA], ""))
    r = logado.post(URL + "/decidir", json={"ativo": "sim", "usina_id": "777", "bd": "bd_performance", "aba": "X",
                                             "modo": "ipoa", "desde": "2026-12-03"}, headers=SAME)
    assert r.status_code == 400 and "cadastro" in r.get_json()["texto"] and not livro.exists()


def test_quem_nao_e_da_performance_ve_e_nao_mexe(app, livro, cliente):
    import time
    with cliente.session_transaction() as s:
        s["logado"], s["admin"] = True, False
        s["usuario"] = {"email": "fulano.teste@exemplo.test", "nome": "Fulano Teste"}
        s["via"], s["ms_ate"] = "microsoft", time.time() + 3600
    r = cliente.get(URL)
    if r.status_code == 200:                         # a tela pode estar aberta a outros setores: só não deixa mexer
        html = r.get_data(as_text=True)
        assert 'id="sat-abrir"' not in html and "data-tirar" not in html and "sat-dialogo" not in html
    r = cliente.post(URL + "/decidir", json={"ativo": "nao", "bd": "bd_performance", "aba": "Nobres"}, headers=SAME)
    assert r.status_code in (302, 401, 403) and not livro.exists()
