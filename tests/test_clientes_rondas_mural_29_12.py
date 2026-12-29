"""O Mural de rondas na versão do cliente (29/12/2026, Levi: "Gostei desse mural viu, bota essa visão para o cliente, sem o
kanban"): os números que fecham, a lista por prioridade, sujidade × vegetação e as sem ronda no mês, com a MESMA conta da
Grid (`mural_rondas.montar`), só das usinas dele e sem o nome de ninguém da Grid."""
import re
from datetime import date, timedelta

import pytest
from test_campo_responsaveis import manut, tela  # noqa: F401  (fixtures)
from test_campo_visao import banco  # noqa: F401
from test_campo_visao_cliente_0511 import cliente_tela  # noqa: F401
from test_clientes_nove_pedidos_22_12 import _html, entrar  # noqa: F401

from nexus.campo import mural_rondas
from nexus.campo import versao_cliente as VCL

HOJE = date(2026, 12, 29)
# (dias sem ronda, sujidade, vegetação) de cada usina; 999 = nunca teve
CASOS = {1: (3, 1, 1), 2: (9, 5, 5), 3: (20, 2, 4), 4: (45, None, None), 5: (999, None, None), 6: (0, 3, 1)}
PESSOAS = ("Fulana do Contrato", "Beltrano do Campo", "Sicrano Técnico", "Equipe Secreta", "Cluster Secreto")


def _dados(cobrada=True):
    todas, cob = [], []
    for uid, (dias, _s, _v) in {**CASOS, 90: (2, 5, 5)}.items():
        dia = None if dias == 999 else (HOJE - timedelta(days=dias)).isoformat()
        if dia:
            todas.append({"usina_id": uid, "usina": f"Usina {uid}", "data": dia, "inicio": dia + "T10:00", "fim": dia + "T11:00",
                          "tipo": "Ronda", "os": 7000 + uid, "tecnico": "Sicrano Técnico", "equipe": "Equipe Secreta"})
        cob.append({"usina_id": uid, "usina": f"Usina {uid}", "cliente": "Thopen", "cidade": "Altair", "uf": "SP", "dias": dias,
                    "nunca": dias == 999, "ultima": dia, "gestor": "Fulana do Contrato", "responsavel": "Beltrano do Campo",
                    "tecnico_da_usina": "Sicrano Técnico", "tecnicos": ["Sicrano Técnico"], "equipe": "Equipe Secreta",
                    "regiao_campo": "Cluster Secreto", "ultima_os": {"os": 1, "data": dia, "tipo": "x", "tecnico": "Sicrano Técnico"}})
    return {"todas": todas, "cobertura": cob if cobrada else [], "mobilizadas": cob}


LEITURAS = {uid: {"sujidade": s, "vegetacao": v, "data": "2026-12-20", "sensores_sujos": [], "tecnico": "Sicrano Técnico"}
            for uid, (_d, s, v) in CASOS.items() if s}


def _mural(dados=None, **filtro):
    d = dados or _dados()
    resp = {str(7000 + uid): {"sujidade": s, "vegetacao": v, "vala": "Obstruída", "sensores_sujos": ["GHI"]}
            for uid, (_d, s, v) in CASOS.items() if s}
    r = VCL.rondas(d, set(CASOS), HOJE.replace(day=1), respostas=resp, hoje=HOJE, luvas={(1, d["todas"][0]["inicio"]): False})
    return VCL.mural(r, d["cobertura"], LEITURAS, **filtro)


def test_os_numeros_fecham_e_sao_os_do_mural_da_grid():
    m = _mural()
    assert (m["em_dia"], m["faixas"]["nunca"], m["atrasadas"]) == (2, 1, 3)
    assert m["em_dia"] + m["faixas"]["nunca"] + m["atrasadas"] == m["cobradas"] == len(m["linhas"]) == len(CASOS)
    assert sum(m["faixas"][f] for f in ("7", "14", "30")) == m["atrasadas"]
    grid = mural_rondas.montar([c for c in _dados()["cobertura"] if c["usina_id"] in CASOS], leituras=LEITURAS)
    for k in ("cobradas", "em_dia", "atrasadas", "faixas", "matriz"):
        assert m[k] == grid[k], k
    assert [(x["usina"], x["indice"]) for x in m["linhas"]] == [(x["usina"], x["indice"]) for x in grid["prioridade"]]
    assert [x["usina"] for x in m["sem_30"]] == ["Usina 5", "Usina 4"]          # a que nunca teve primeiro


@pytest.mark.parametrize("filtro,usinas", [({"faixa": "dia"}, {1, 6}), ({"faixa": "atr"}, {2, 3, 4}), ({"faixa": "14"}, {3}),
                                           ({"faixa": "nunca"}, {5}), ({"sujidade": 5, "vegetacao": 5}, {2}), ({"faixa": "xx"}, set(CASOS))])
def test_o_filtro_vale_na_lista(filtro, usinas):
    assert {x["usina_id"] for x in _mural(**filtro)["linhas"]} == usinas


def test_nome_de_gente_da_grid_nunca_chega_ao_cliente():
    """A conta da Grid traz o supervisor, o técnico e a equipe de cada usina: o que vai ao cliente é uma lista fechada."""
    tudo = str(_mural())
    assert "Usina 90" not in tudo and not [p for p in PESSOAS if p in tudo]


def test_a_linha_junta_a_ultima_ronda_as_luvas_e_as_observacoes():
    um = next(x for x in _mural()["linhas"] if x["usina_id"] == 1)
    assert um["os"] == 7001 and um["luvas"]["luvas"] is False and um["obs"] == ["vala obstruída", "sensor sujo: GHI"]
    assert re.fullmatch(r"[0-9a-f]{12}", um["chave"]) and (um["sujidade"], um["vegetacao"], um["dias"]) == (1, 1, 3)
    nunca = next(x for x in _mural()["linhas"] if x["usina_id"] == 5)
    assert nunca["chave"] is None and nunca["obs"] == [] and nunca["luvas"] is None


def test_o_cliente_sem_cobranca_de_ronda_ve_as_feitas_sem_atraso():
    """A E1 (11/12/2026): a ronda não é cobrada. A feita aparece; atraso, índice e números, não."""
    m = _mural(_dados(cobrada=False), faixa="atr")
    assert m["cobrada"] is False and {x["usina_id"] for x in m["linhas"]} == {1, 2, 3, 4, 6} and m["sem_30"] == []


def test_a_tela_do_cliente_e_o_dashboard_do_mural_sem_o_kanban(cliente_tela, entrar, monkeypatch):  # noqa: F811
    from nexus.auth import setor_telas
    from nexus.campo import leitura as LE
    from nexus.campo import responsaveis, visao
    d, dele = _dados(), set(CASOS)
    monkeypatch.setattr(setor_telas, "usinas_do_cliente", lambda *a, **k: dele)
    monkeypatch.setattr(visao, "rondas", lambda *a, **k: LE.Leitura(d, 0))
    monkeypatch.setattr(responsaveis, "limpeza", lambda: (LEITURAS, {}))
    c = entrar()
    html = _html(c, "/t/campo/rondas?ver=quadro&por=contrato")
    miolo = html.split("data-rd-vivo", 1)[1].split("rd-gaveta", 1)[0]
    assert "Rondas nas suas usinas" in miolo and 'class="rm-painel"' in miolo and "campo-rondas.js" in html
    assert "Usinas por prioridade" in miolo and "Sujidade × vegetação" in miolo and "Sem ronda nos últimos 30 dias" in miolo
    for da_grid in (*PESSOAS, "Kanban", "Copiar cobrança", "Supervisor", "Técnico", "Baixar planilha", "Ronda avulsa",
                    "/t/campo/rondas/usina", "Usina 90"):
        assert da_grid not in miolo, da_grid
    assert re.search(r'data-detalhe="/t/campo/cliente/ronda/2/[0-9a-f]{12}"', miolo)
    # o número filtra a lista no mesmo endereço, que é o único que o portão do cliente abre
    filtrada = _html(c, "/t/campo/rondas?faixa=dia").split("data-rd-vivo", 1)[1]
    assert ">Usina 1<" in filtrada and ">Usina 2<" not in filtrada and "Limpar filtros" in filtrada
    assert re.search(r'href="[^"]*faixa=atr[^"]*" data-troca', miolo) and "Limpar filtros" not in miolo
    # com até três usinas a lista já diz tudo: sem o quadro de zeros ao lado
    dele.clear()
    dele.update({1, 5})
    pouco = _html(c, "/t/campo/rondas").split("data-rd-vivo", 1)[1].split("rd-gaveta", 1)[0]
    assert "Usinas por prioridade" in pouco and "de 2 usinas" in pouco
    assert "rm-lado" not in pouco and "Sujidade × vegetação" not in pouco


def test_sem_a_leitura_a_tela_avisa_e_nao_mostra_zero(cliente_tela, entrar, monkeypatch):  # noqa: F811
    from nexus.campo import leitura as LE
    from nexus.campo import visao
    monkeypatch.setattr(visao, "rondas", lambda *a, **k: LE.Leitura({}, 0, "fora"))
    miolo = _html(entrar(), "/t/campo/rondas").split("data-rd-vivo", 1)[1].split("rd-gaveta", 1)[0]
    assert "não carregou" in miolo and ">0<" not in miolo and "Nenhuma ronda registrada" not in miolo
