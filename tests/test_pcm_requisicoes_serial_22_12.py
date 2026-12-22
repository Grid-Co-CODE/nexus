"""A peça "Controlado por serial" no Aceitar das requisições (22/12/2026). Medido no Fracttal de verdade (TESTE - PA, OS 23161):
a saída sem a série é recusada (`ALERT_IN_BY_SERIAL`) DEPOIS da aprovação, e a requisição ficava pela metade; com a linha da
série no `serial_numbers` da peça, o saldo baixa, a série sai e a requisição vai à Entrega total. Dado de mentira."""
import json

import pytest
from test_campo_visao import banco  # noqa: F401  (banco é fixture)
from test_pcm_inventario_curadoria import cur  # noqa: F401  (cur é fixture)
from test_pcm_inventario_estoque import Fracttal, em_paginas, estoque
from test_pcm_inventario_requisicoes import (  # noqa: F401  (rq é fixture)
    LISTA,
    _aceitar,
    _ctx,
    _det,
    _eventos,
    _falso,
    _pcm,
    _req,
    rq,
)

from nexus.dados import fato_inventario as F
from nexus.pcm.inventario import estoque as E
from nexus.pcm.inventario import requisicoes as RQ
from nexus.pcm.inventario.erros import Conflito

SERIAL = 201


def _det_serial(qty=1, **k):
    return {**_det(4, "SP-4", qty), "is_serial_control": True, "is_lot_control": False, "serial_numbers": None, **k}


def _com_serie(series=("S-1", "S-2", "S-3"), qty=1, **kw):
    return _falso(reqs=[_req(SERIAL, "4600")], detalhes={SERIAL: [_det_serial(qty)]},
                  series={"4": {"10": list(series)}}, **kw)


def test_sem_a_serie_nada_vai(rq):  # noqa: F811
    """O caso medido: antes, o Nexus aprovava e a saída era recusada. Agora para antes de aprovar, sem ir para Falhas."""
    falso = _com_serie()
    for escolha in (None, {}, {"604": []}, {"604": ["S-1", "S-2"]}, {"604": ["S-1", "S-1"]}):
        with pytest.raises(Conflito, match="SP-4 é controlada por serial: escolha 1 número"):
            _aceitar(rq, falso, SERIAL, series=escolha)
    with pytest.raises(Conflito, match="A série S-9 da SP-4 não está mais neste almoxarifado"):
        _aceitar(rq, falso, SERIAL, series={"604": ["S-9"]})
    assert falso.decisoes == [] and falso.saidas == [] and _eventos(rq) == []


def test_a_serie_escolhida_sai_e_fica_no_livro(rq):  # noqa: F811
    falso = _com_serie()
    r = _aceitar(rq, falso, SERIAL, series={"604": ["S-2"]})
    assert r["confirmada"] and falso.ler("10")["4"]["saldo"] == 2.0 and sorted(falso.series("10", "4")) == ["S-1", "S-3"]
    (linha,) = falso.saidas[0]["items"]
    # o corpo provado: a linha da requisição crua, com a linha da série como o Fracttal a devolve e o `selected` da tela dele
    (serie,) = linha.pop("serial_numbers")
    assert (serie["description"], serie["selected"], serie["id_warehouse"], serie["id_item"]) == ("S-2", True, 10, 4)
    assert linha == {k: v for k, v in _det_serial().items() if k != "serial_numbers"}
    (ev,) = _eventos(rq, "requisicao_aceita")
    assert F.decifrar(rq.config, F.ABA_EVENTO, ev)["series"] == ["S-2"] and "S-2" not in json.dumps(ev)


def test_com_as_series_contadas_nao_ha_o_que_escolher(rq):  # noqa: F811
    falso = _com_serie(series=("S-1", "S-2"), qty=2)
    assert _aceitar(rq, falso, SERIAL)["confirmada"] and falso.series("10", "4") == {}


def test_duas_linhas_da_mesma_peca_nao_levam_a_mesma_serie(rq):  # noqa: F811
    dets = [_det_serial(), _det_serial(id=999)]
    falso = _falso(reqs=[_req(SERIAL, "4600")], detalhes={SERIAL: dets}, series={"4": {"10": ["S-1", "S-2", "S-3"]}})
    with pytest.raises(Conflito, match="não está mais"):
        _aceitar(rq, falso, SERIAL, series={"604": ["S-1"], "999": ["S-1"]})
    assert falso.decisoes == []
    assert _aceitar(rq, falso, SERIAL, series={"604": ["S-1"], "999": ["S-3"]})["confirmada"]
    assert list(falso.series("10", "4")) == ["S-2"]


def test_faltam_series_no_fracttal_e_a_quantidade_quebrada(rq):  # noqa: F811
    with pytest.raises(Conflito, match="tem 1 número.s. de série neste almoxarifado e a requisição pede 2"):
        _aceitar(rq, _com_serie(series=("S-1",), qty=2), SERIAL)
    with pytest.raises(Conflito, match="só sai em unidades inteiras"):
        _aceitar(rq, _com_serie(qty=0.5), SERIAL)


def test_a_de_lote_se_aceita_no_fracttal(rq):  # noqa: F811
    falso = _falso(reqs=[_req(SERIAL, "4600")], detalhes={SERIAL: [{**_det(4, "SP-4"), "is_lot_control": True}]}, com_lote=("4",))
    with pytest.raises(Conflito, match="controlada por lote"):
        _aceitar(rq, falso, SERIAL)
    assert falso.decisoes == []
    (x,) = RQ.montar(rq.config, falso, _ctx(rq, falso))["para_pcm"]
    assert x["controle"] == "lote"


def test_a_de_serial_nunca_vai_sozinha(rq):  # noqa: F811
    """A SP-4 é Rank C: sem o controle, iria sozinha. Com ele, alguém precisa dizer qual série sai."""
    falso = _com_serie()
    d = RQ.montar(rq.config, falso, _ctx(rq, falso))
    (x,) = d["para_pcm"]
    assert d["ids_sozinhas"] == [] and x["controle"] == "serial" and x["pecas"][0]["series"] == ["S-1", "S-2", "S-3"]
    with pytest.raises(Conflito, match="controlada por serial ou lote"):
        _aceitar(rq, falso, SERIAL, por="sozinha", series={"604": ["S-1"]})
    # a peça sem controle não muda de grupo (as peças da requisição ficam 10 min na cópia: limpa para trocar de cenário)
    RQ.limpar()
    sem = _falso(reqs=[_req(SERIAL, "4600")], detalhes={SERIAL: [_det(4, "SP-4")]})
    assert RQ.montar(rq.config, sem, _ctx(rq, sem))["ids_sozinhas"] == [str(SERIAL)]


def test_o_que_chega_da_tela():
    assert RQ.series_do_corpo(None) == {} and RQ.series_do_corpo({"604": [" S-1 ", ""]}) == {"604": ["S-1"]}
    for ruim in ([], "S-1", {"604": "S-1"}, {"604": [1]}):
        with pytest.raises(ValueError, match="recarregue a página"):
            RQ.series_do_corpo(ruim)


def test_o_adaptador_devolve_a_linha_inteira_da_serie():
    linhas = [{"id": 601216, "id_company": 1, "id_item": 9, "description": "S-1", "id_warehouse": 10, "waiting_delete": False},
              {"id": 601217, "id_item": 9, "description": "S-2", "id_warehouse": 10, "waiting_delete": True}]
    est = estoque(Fracttal({E.SERIES: em_paginas(linhas)}))
    assert est.linhas_de_serie("10", "9") == {"S-1": linhas[0]} and est.series("10", "9") == {"S-1": "601216"}


def test_a_tela_e_a_ponte(rq, monkeypatch):  # noqa: F811
    falso = _com_serie()
    cli = _pcm(rq, monkeypatch, falso)
    html = cli.get(LISTA).get_data(as_text=True)
    assert "Controlada por serial" in html and 'data-rq-serie="604" data-rq-serie-n="1"' in html
    assert html.count('type="radio"') == 3 and "checked" not in html
    r = cli.post(f"{LISTA}/{SERIAL}/aceitar", json={"series": {"604": "S-1"}})
    assert r.status_code == 400 and falso.decisoes == []
    r = cli.post(f"{LISTA}/{SERIAL}/aceitar", json={})
    assert r.status_code == 409 and "escolha 1 número" in r.get_json()["erro"] and falso.decisoes == []
    r = cli.post(f"{LISTA}/{SERIAL}/aceitar", json={"series": {"604": ["S-3"]}})
    assert r.status_code == 200 and sorted(falso.series("10", "4")) == ["S-1", "S-2"]
