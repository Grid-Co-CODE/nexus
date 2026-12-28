"""A peça contada por UNIDADE no inventário (o App v428, 17/12/2026).

O pedido: "inversor, NCU, RSU e TCU: campo obrigatório para serial number com foto, uma foto por ativo"; "se marcou 10 TCUs,
tem que colocar 10 serial numbers e 10 anexos". O App manda uma linha `item` (ou `avariado`) por unidade, com Contado 1, o
"Número de série", a foto da plaqueta em "Fotos dos dados" (serie) e a do equipamento, opcional, na "Foto". O contrato do livro
não muda: as contas somam as linhas da mesma peça, a lista conta a peça uma vez, e a tela das fotos diz a série de cada
unidade e o que é cada foto. Dado de mentira: códigos, IDs e séries inventados, sem nome de gente.
"""
from test_campo_visao import banco  # noqa: F401  (banco é fixture, o `cur` precisa)
from test_pcm_inventario_curadoria import cur  # noqa: F401  (cur é fixture)

from nexus.dados import almoxarifado as A
from nexus.pcm.inventario import avariados as AV
from nexus.pcm.inventario import contas
from nexus.pcm.inventario import curadoria as CU
from nexus.pcm.inventario import leitura as L


def _l(id_linha, id_item="21", contado="1", tipo="item", serie="", foto="", plaqueta="", **mais):
    l = dict.fromkeys(A.COLUNAS_CONTAGENS, "")
    l.update({"ID da contagem": "C-9", "ID do almoxarifado": "10", "Tipo": tipo, "ID do item": id_item,
              "Código": {"21": "SP-CTR-1", "22": "SP-PEL-2", "3": "SP-3"}.get(id_item, ""), "Contado": contado,
              "ID da linha": id_linha, "Número de série": serie, "Foto": foto,
              "Fotos dos dados": f"serie:{plaqueta}" if plaqueta else ""})
    l.update(mais)
    return l


def _tres_tcus():
    return [_l("u1", serie="TCU-1", plaqueta="p1", foto="e1"), _l("u2", serie="TCU-2", plaqueta="p2"),
            _l("u3", serie="TCU-3", plaqueta="p3"), _l("i22", id_item="22", contado="5")]


def test_as_unidades_da_mesma_peca_somam():
    assert contas.contado_efetivo(_tres_tcus(), {}) == {"21": 3.0, "22": 5.0}


def test_a_unidade_reenviada_conta_uma_vez():
    """A fila do App reenvia a contagem: a mesma linha (u1) duas vezes é a mesma unidade."""
    assert contas.contado_efetivo(_tres_tcus() + [_l("u1", serie="TCU-1", plaqueta="p1")], {})["21"] == 3.0


def test_as_avariadas_por_unidade_vao_ao_av_e_somam():
    cat = {"3": {"codigo": "SP-3", "nome": "TCU", "unidade": "unidade"},
           "33": {"codigo": "SP-3-AV", "nome": "[AVARIADO] TCU", "unidade": "unidade"}}
    linhas = AV.resolver([_l("u1", id_item="3", tipo="avariado", serie="A-1", plaqueta="p1"),
                          _l("u2", id_item="3", tipo="avariado", serie="A-2", plaqueta="p2")], cat)
    assert all(x["Tipo"] == "item" and x["ID do item"] == "33" for x in linhas)
    assert contas.contado_efetivo(linhas, {}) == {"33": 2.0}


def test_a_lista_conta_a_peca_uma_vez():
    """10 TCUs são UMA peça contada na lista (antes da regra, as 3 unidades + a peça comum davam 4 contadas)."""
    assert L._conta_as_linhas(_tres_tcus(), {}) == (2, 0, 0)
    assert L._conta_as_linhas([_l("i22", id_item="22", contado="5"), _l("i21", contado="")], {}) == (1, 1, 0)


def test_as_fotos_dizem_a_serie_e_o_que_e_cada_uma(cur):  # noqa: F811
    fotos = CU.fotos_da_contagem(cur.config, _tres_tcus())
    assert [f["titulo"] for f in fotos] == ["Peça: SP-CTR-1 · série TCU-1", "Peça: SP-CTR-1 · série TCU-2",
                                            "Peça: SP-CTR-1 · série TCU-3"]
    assert [x["rotulo"] for x in fotos[0]["fotos"]] == ["Equipamento", "Plaqueta"]
    assert [x["rotulo"] for x in fotos[1]["fotos"]] == ["Plaqueta"]


def test_a_unidade_sem_numero_legivel(cur):  # noqa: F811
    """O App v432 (25/12/2026): a plaqueta ilegível vem com "n/a" e a foto. Conta 1, é unidade, e a tela diz por que não há número."""
    linhas = [_l("u1", serie="TCU-1", plaqueta="p1"), _l("u2", serie="n/a", plaqueta="p2")]
    assert contas.contado_efetivo(linhas, {}) == {"21": 2.0} and L._conta_as_linhas(linhas, {}) == (1, 0, 0)
    f = CU.fotos_da_contagem(cur.config, linhas)[1]
    assert f["titulo"] == "Peça: SP-CTR-1 · sem número legível" and [x["rotulo"] for x in f["fotos"]] == ["Plaqueta"]


def test_a_avariada_resolvida_diz_avariada(cur):  # noqa: F811
    cat = {"3": {"codigo": "SP-3", "nome": "TCU", "unidade": "unidade"},
           "33": {"codigo": "SP-3-AV", "nome": "[AVARIADO] TCU", "unidade": "unidade"}}
    linhas = AV.resolver([_l("u1", id_item="3", tipo="avariado", serie="A-1", plaqueta="p1")], cat)
    (f,) = CU.fotos_da_contagem(cur.config, linhas)
    assert f["titulo"].startswith("Avariada: ") and f["titulo"].endswith("· série A-1")
    assert [x["rotulo"] for x in f["fotos"]] == ["Plaqueta"]


def test_a_fora_do_catalogo_segue_como_era(cur):  # noqa: F811
    """A fora do catálogo também traz série (os dados da peça), mas não é unidade: o título e os rótulos de sempre."""
    l = _l("f1", id_item="", tipo="fora_do_catalogo", contado="2", serie="X-9", plaqueta="ps", foto="pf",
           **{"Descrição": "Placa da TCU"})
    (f,) = CU.fotos_da_contagem(cur.config, [l])
    assert f["titulo"] == "Fora do catálogo: Placa da TCU"
    assert [x["rotulo"] for x in f["fotos"]] == ["Peça", "Número de série"]
    assert not CU.e_unidade(l)
