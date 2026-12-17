"""A OS pai e o skid no Pedir com IA (Levi, 17/12/2026): "ele não está marcando a OS pai automaticamente" e "quando alguém
citar skid, se tiver o ativo cabine, prioriza o ativo cabine. Se não tiver cabine, aí seleciona skid". O caso foi um
pedido do PCM com "OS pai 22496" e "transformadores 1 e 2 do SKID 1". A IA e o Fracttal são de mentira; nomes inventados."""

import pytest
from test_oscreator_pedir_com_ia_15_11 import RESPOSTA, ia  # noqa: F401  (fixture)
from test_oscreator_solic_engenharia import CATALOGO, USINA, cli  # noqa: F401  (fixture)

import api
from os_web import solic_ia as IA

SKIDS = [
    {"id": 10, "code": "TST-SKID1", "label": "TST-SKID1 — SKID 1", "description": "SKID 1", "tipo": "Skid",
     "usina": USINA, "cliente": "Cliente X"},
    {"id": 11, "code": "TST-CABN1", "label": "TST-CABN1 — Cabine 1", "description": "Cabine 1", "tipo": "Cabine",
     "usina": USINA, "cliente": "Cliente X"},
    {"id": 12, "code": "TST-SKID2", "label": "TST-SKID2 — SKID 2", "description": "SKID 2", "tipo": "Skid",
     "usina": USINA, "cliente": "Cliente X"},
]


@pytest.fixture
def com_skid(ia, monkeypatch):
    monkeypatch.setattr(api, "load_assets_cached", lambda *a, **k: [dict(x) for x in CATALOGO + SKIDS])
    return ia


@pytest.fixture
def fracttal_pai(monkeypatch):
    """A busca da OS pai de mentira: a mesma do campo, que casa por "like" (o 122496 vem junto do 22496)."""
    buscas = []

    def buscar(termo="", limit=50):
        buscas.append(termo)
        return [x for x in ({"id": 9001, "folio": "122496"}, {"id": 9002, "folio": "22496"}) if termo in x["folio"]]
    monkeypatch.setattr(api, "buscar_os_pai", buscar)
    return buscas


def test_o_numero_da_os_pai_vem_da_ia_ou_do_texto():
    assert IA.os_pai_do_pedido("22496") == "22496"
    assert IA.os_pai_do_pedido("OS 22496") == "22496"                         # só os dígitos
    assert IA.os_pai_do_pedido("", "termografia no skid 1, urgente, OS pai 22496") == "22496"
    assert IA.os_pai_do_pedido("", "vincular na OS-pai nº 22496") == "22496"
    assert IA.os_pai_do_pedido("", "a OS mãe é a 22496") == "22496"
    assert IA.os_pai_do_pedido("", "inspeção no inversor 2.1 de CPP100") == ""
    assert IA.os_pai_do_pedido("22496 e 22497", "") == ""                      # dois números juntos não valem
    assert IA.os_pai_do_pedido("12", "") == ""


def test_so_o_pcm_pede_a_os_pai_e_todos_levam_a_regra_do_skid():
    pcm = IA.instrucoes("pcm", [], {"Cliente X": [USINA]})
    assert '"os_pai": ""' in pcm and "- os_pai: o número da OS pai" in pcm
    assert "transformadores 1 e 2 do skid 1" in pcm
    perf = IA.instrucoes("performance", [], {"Cliente X": [USINA]})
    assert "os_pai" not in perf and "- skid:" in perf


def test_o_skid_vira_a_cabine_de_mesmo_numero():
    todos = CATALOGO + SKIDS
    assert IA.cabine_do_skid(SKIDS[0], todos)["code"] == "TST-CABN1"
    assert IA.cabine_do_skid(SKIDS[2], todos)["code"] == "TST-SKID2"           # sem a Cabine 2, fica o skid
    assert IA.cabine_do_skid(CATALOGO[1], todos)["code"] == "TST-INV11"        # o que não é skid passa
    assert IA.cabine_do_skid(None, todos) is None
    outra = [{"id": 20, "code": "OUT-CABN1", "label": "Cabine 1", "tipo": "Cabine"}]
    assert IA.cabine_do_skid(SKIDS[0], outra)["code"] == "TST-SKID1"           # a cabine de outra usina não vale
    zero = [{"id": 21, "code": "TST-CABN01", "label": "Cabine 01", "tipo": "Cabine"}]
    assert IA.cabine_do_skid(SKIDS[0], zero)["code"] == "TST-CABN01"           # o número com zero à frente


def test_o_pedido_do_skid_marca_a_cabine(com_skid):
    com_skid.resposta["j"] = dict(RESPOSTA, ativo="skid 1", tipo="Skid", tema="", subtarefas=[])
    f = com_skid.post("/os/api/solic/ia/preencher", json={"setor": "pcm", "texto": "termografia nos transformadores 1 e 2 do "
                                                          "SKID 1 da usina teste 1"}).get_json()
    assert f["ativo"]["id"] == 11 and f["tipo"] == "Cabine" and f["pronta"]
    com_skid.resposta["j"] = dict(RESPOSTA, ativo="skid 2", tipo="Skid", tema="", subtarefas=[])
    g = com_skid.post("/os/api/solic/ia/preencher", json={"setor": "pcm", "texto": "limpeza do SKID 2 da usina teste 1"}).get_json()
    assert g["ativo"]["id"] == 12 and g["tipo"] == "Skid"


def test_a_os_pai_citada_vai_para_o_campo_com_o_id_do_fracttal(ia, fracttal_pai):
    ia.resposta["j"] = dict(RESPOSTA, os_pai="22496")
    f = ia.post("/os/api/solic/ia/preencher", json={"setor": "pcm", "texto": "inversor 1.1 da usina teste 1, OS pai 22496"}).get_json()
    assert f["os_pai"] == {"id": 9002, "folio": "22496"} and fracttal_pai == ["22496"] and f["avisos"] == []
    # a mesma que a tela já tem não é buscada de novo
    h = ia.post("/os/api/solic/ia/preencher", json={"setor": "pcm", "texto": "título mais curto",
                                                    "anterior": {"os_pai": "22496"}}).get_json()
    assert "os_pai" not in h and fracttal_pai == ["22496"]


def test_a_os_pai_que_o_fracttal_nao_acha_vira_aviso(ia, fracttal_pai):
    ia.resposta["j"] = dict(RESPOSTA, os_pai="77777")
    f = ia.post("/os/api/solic/ia/preencher", json={"setor": "pcm", "texto": "inversor 1.1 da usina teste 1, OS pai 77777"}).get_json()
    assert "os_pai" not in f
    assert f["avisos"] == ["A OS pai 77777 não foi achada no Fracttal: confira o número no campo OS pai."]


def test_sem_os_pai_no_pedido_o_fracttal_nao_e_lido(ia, fracttal_pai):
    f = ia.post("/os/api/solic/ia/preencher", json={"setor": "pcm", "texto": "inversor 1.1 da usina teste 1"}).get_json()
    assert "os_pai" not in f and f["os_pai_folio"] == "" and fracttal_pai == []
