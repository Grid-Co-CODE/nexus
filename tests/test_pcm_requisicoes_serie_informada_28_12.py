"""A série que o técnico informou na OS, no Aceitar das requisições (28/12/2026, o App v438). O PCM pediu: a peça que pede a série no
inventário pede também na OS, a instalada (da lista do almoxarifado, ou digitada com a foto) e a retirada (o número e a foto). O
Nexus mostra o que veio, com as fotos, e já marca a série que sai; quem dá o aceite é o PCM. Dado de mentira."""
import json
import re

import pytest
from test_campo_visao import _aba, banco  # noqa: F401  (banco é fixture)
from test_pcm_inventario_curadoria import _guardar_foto, cur  # noqa: F401  (cur é fixture)
from test_pcm_inventario_requisicoes import LISTA, TELA, _ctx, _det, _falso, _pcm, _req, rq  # noqa: F401  (rq é fixture)

from nexus.campo import visao
from nexus.dados import almoxarifado as A
from nexus.pcm.inventario import requisicoes as RQ

RID = 301
FOTO = "inv" + "a" * 32
FOTO_2 = "inv" + "b" * 32


def _lanc(uns, os_="4600", item=4, almox=10, situacao="lançada", i="X"):
    l = dict.fromkeys(A.COLUNAS_PECAS)
    l.update({"ID do lançamento": i, "Recebido em": "2026-12-28T12:00:00+00:00", "OS": os_, "ID do item": item, "Código": "SP-4",
              "ID do almoxarifado": almox, "Quantidade": len(uns or [1]), "Situação": situacao,
              "Séries informadas": json.dumps(uns, ensure_ascii=False) if uns is not None else None})
    return l


def _fr(qty=1, series=("S-1", "S-2", "S-3"), serial=True, **kw):
    det = {**_det(4, "SP-4", qty), "is_serial_control": serial, "is_lot_control": False, "serial_numbers": None}
    return _falso(reqs=[_req(RID, "4600")], detalhes={RID: [det]}, series={"4": {"10": list(series)}} if serial else None, **kw)


def _peca(app_, api, lancamentos, falso):
    _aba(api, A.LIVRO_PECAS, A.ABA_PECAS, lancamentos)
    visao.limpar()
    RQ.limpar()
    d = RQ.montar(app_.config, falso, _ctx(app_, falso))
    (x,) = d["para_pcm"] + d["sozinhas"]
    return x["pecas"][0]


# ── o livro ──────────────────────────────────────────────────────────────────────────

def test_a_coluna_nova_no_fim():
    assert A.COLUNAS_PECAS[-1] == "Séries informadas" and len(A.COLUNAS_PECAS) == 16
    assert A.COLUNAS_PECAS[14] == "ID do almoxarifado da usina da OS"


def test_a_leitura_da_coluna():
    (u, v) = A.series_informadas(json.dumps([{"e": {"n": " S-1 "}, "s": {"n": "V-1", "f": FOTO}},
                                             {"e": {"f": FOTO_2, "sem": 1}, "s": {"nao": 1}}]))
    assert u == {"instalada": {"numero": "S-1", "foto": "", "fora": False, "sem": False},
                 "retirada": {"numero": "V-1", "foto": FOTO, "sem": False, "nao": False}}
    assert v["instalada"]["sem"] and v["instalada"]["foto"] == FOTO_2 and v["retirada"]["nao"]
    assert A.series_informadas('[{"e":{"n":"F-9","fora":1}}]')[0]["instalada"]["fora"] is True
    for nada in (None, "", "None", "não é json", "{}", "[]", "[1]", '["x"]', '[{"e":5,"s":"x"}]'):
        assert A.series_informadas(nada) == [], nada


# ── a ligação com a requisição ──────────────────────────────────────────────────────────────────

def test_a_serie_informada_vem_marcada(rq, banco):  # noqa: F811
    """Pela OS, pelo almoxarifado e pela peça; sem olhar maiúscula nem espaço, e com o número como o Fracttal o tem."""
    p = _peca(rq, banco, [_lanc([{"e": {"n": "s-2 "}, "s": {"n": "V-1", "f": FOTO}}])], _fr())
    assert p["marcadas"] == ["S-2"] and p["fora_do_almox"] == [] and len(p["informadas"]) == 1
    assert p["informadas"][0]["retirada"]["numero"] == "V-1"


@pytest.mark.parametrize("outro", [{"os_": "4601"}, {"item": 2}, {"almox": 20}, {"situacao": "recusada"}])
def test_o_lancamento_de_outra_peca_nao_entra(rq, banco, outro):  # noqa: F811
    p = _peca(rq, banco, [_lanc([{"e": {"n": "S-2"}, "s": {"nao": 1}}], **outro)], _fr())
    assert p["informadas"] == [] and p["marcadas"] == []


def test_o_numero_que_nao_esta_no_almoxarifado_nao_marca_nada(rq, banco):  # noqa: F811
    """Nem quando o almoxarifado tem só a série pedida: o técnico viu outro número na peça, e quem escolhe é o PCM."""
    for series in (("S-1", "S-2"), ("S-1",)):
        p = _peca(rq, banco, [_lanc([{"e": {"n": "F-9", "f": FOTO, "fora": 1}, "s": {"nao": 1}}])], _fr(series=series))
        assert p["marcadas"] == [] and p["fora_do_almox"] == ["F-9"], series


def test_sem_numero_vale_a_regra_de_antes(rq, banco):  # noqa: F811
    """A plaqueta ilegível não diz o número: com exatamente as séries pedidas, vêm marcadas; com mais, o PCM escolhe."""
    ilegivel = [_lanc([{"e": {"f": FOTO, "sem": 1}, "s": {"nao": 1}}])]
    assert _peca(rq, banco, ilegivel, _fr(series=("S-1",)))["marcadas"] == ["S-1"]
    p = _peca(rq, banco, ilegivel, _fr())
    assert p["marcadas"] == [] and p["fora_do_almox"] == [] and p["informadas"][0]["instalada"]["sem"]
    assert _peca(rq, banco, [_lanc(None)], _fr(series=("S-1",)))["marcadas"] == ["S-1"]


def test_duas_unidades_uma_achada(rq, banco):  # noqa: F811
    uns = [{"e": {"n": "S-3"}, "s": {"nao": 1}}, {"e": {"n": "F-9", "f": FOTO, "fora": 1}, "s": {"nao": 1}}]
    p = _peca(rq, banco, [_lanc(uns)], _fr(qty=2))
    assert p["marcadas"] == ["S-3"] and p["fora_do_almox"] == ["F-9"]


def test_dois_lancamentos_da_mesma_peca_na_os(rq, banco):  # noqa: F811
    """O de ontem já saiu do almoxarifado: sobra o de agora. Com os dois ainda lá, o Nexus não escolhe no chute."""
    um, dois = (_lanc([{"e": {"n": n}, "s": {"nao": 1}}], i=n) for n in ("S-1", "S-2"))
    p = _peca(rq, banco, [um, dois], _fr(series=("S-2", "S-3")))
    assert p["marcadas"] == ["S-2"] and p["fora_do_almox"] == []
    assert [u["instalada"]["numero"] for u in p["informadas"]] == ["S-2"]
    p = _peca(rq, banco, [um, dois], _fr())
    assert p["marcadas"] == [] and len(p["informadas"]) == 2 and p["informadas_a_mais"]


def test_a_peca_sem_controle_so_mostra_o_registro(rq, banco):  # noqa: F811
    p = _peca(rq, banco, [_lanc([{"e": {"n": "S-9", "f": FOTO}, "s": {"n": "V-1", "f": FOTO_2}}])], _fr(serial=False))
    assert p["controle"] == "" and p["informadas"][0]["instalada"]["numero"] == "S-9" and p["fora_do_almox"] == []


def test_o_livro_de_antes_e_o_que_nao_se_le(rq, banco, monkeypatch):  # noqa: F811
    antes = _lanc([])
    antes.pop("Séries informadas")
    assert _peca(rq, banco, [antes], _fr())["informadas"] == []

    def fora(nome, aba=None):
        if nome == A.LIVRO_PECAS:
            raise ConnectionError("fora")
        return de_verdade(nome, aba)
    de_verdade = visao._livro
    monkeypatch.setattr(visao, "_livro", fora)
    ctx = dict(_ctx(rq, _fr()))
    assert ctx["informado"] is None
    RQ.limpar()
    falso = _fr()
    d = RQ.montar(rq.config, falso, ctx)
    assert d["informado_lido"] is False and d["para_pcm"][0]["pecas"][0]["informadas"] == []


# ── a tela ───────────────────────────────────────────────────────────────────────────

def _html(app_, api, monkeypatch, lancamentos, falso):
    _aba(api, A.LIVRO_PECAS, A.ABA_PECAS, lancamentos)
    visao.limpar()
    RQ.limpar()
    return _pcm(app_, monkeypatch, falso).get(LISTA).get_data(as_text=True)


def test_a_tela_mostra_o_informado_e_a_foto(rq, banco, monkeypatch):  # noqa: F811
    foto_id = _guardar_foto(rq.config, FOTO)
    uns = [{"e": {"n": "S-2"}, "s": {"n": "V-<1>", "f": FOTO}}, {"e": {"f": FOTO_2, "sem": 1}, "s": {"nao": 1}}]
    html = _html(rq, banco, monkeypatch, [_lanc(uns)], _fr(qty=2))
    assert "Informado pelo técnico" in html and "V-&lt;1&gt;" in html and "V-<1>" not in html
    assert "Não houve retirada" in html and "Plaqueta ilegível ou sem número" in html
    assert f"/t/pcm/pecas/inventario/curadoria/foto/{foto_id}.jpg?mini=1" in html and html.count("data-cu-foto=") == 1
    assert "a foto ainda não chegou" in html
    assert "Séries que saem do almoxarifado (2)" in html
    assert re.findall(r'value="(S-\d)" checked', html) == ["S-2"]


def test_a_tela_avisa_do_numero_fora_do_almoxarifado(rq, banco, monkeypatch):  # noqa: F811
    html = _html(rq, banco, monkeypatch, [_lanc([{"e": {"n": "F-9", "f": FOTO, "fora": 1}, "s": {"nao": 1}}])], _fr())
    assert ("O número F-9 não está neste almoxarifado no Fracttal. Confira a foto e escolha a série que sai do almoxarifado."
            in html) and " checked" not in html and "Série que sai do almoxarifado" in html


def test_sem_nada_informado_a_tela_e_a_de_antes(rq, banco, monkeypatch):  # noqa: F811
    html = _html(rq, banco, monkeypatch, [_lanc(None)], _fr())
    assert "Informado pelo técnico" not in html and "não está neste almoxarifado" not in html


def test_a_pagina_tem_a_caixa_da_foto_e_explica(rq, monkeypatch):  # noqa: F811
    html = _pcm(rq, monkeypatch, _fr()).get(TELA).get_data(as_text=True)
    assert 'id="cu-caixa"' in html and "pcm-fotos.js" in html
    explica = html.split("gc-explica-caixa")[1].split("</section>")[0]
    assert "Informado pelo técnico" in explica and "peça retirada" in explica
