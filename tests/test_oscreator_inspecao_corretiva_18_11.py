"""A Inspeção no OS Creator Web: só a inspeção de inversores da Performance nasce Corretiva (Levi, 30/11/2026: "eu quis
dizer da parte de performance -> inspeção de inversores meu amigo... não geral"). De 18 a 30/11/2026 toda OS avulsa que
pedia Inspeção nascia Corretiva, e a Fila do PCM e o Criar OS do zero não ofereciam a Inspeção ("o tipo de tarefa inspeção
sumiu da parte do PCM"). A Inspeção Geral do Inversor da Performance nasce Corretiva pelo plano desde 29/10/2026
(`os_planos.TIPO_TAREFA_DO_PLANO`); a inspeção de CHAMADO segue Inspeção. O Fracttal é de mentira; nada vai à rede."""
import sys

import pytest
from test_oscreator_garantias_28_10 import tela  # noqa: F401 — a fixture é usada pelo nome

from nexus.torres.oscreator import ponte

if ponte.RAIZ_CLONE not in sys.path:
    sys.path.append(ponte.RAIZ_CLONE)

import api  # noqa: E402 — o api.py do clone

CORRETIVA, INSPECAO = api.TASK_TYPE_MAIN["Corretiva"], api.TASK_TYPE_MAIN["Inspeção"]


class _Pedido(Exception):
    pass


def _enviado(monkeypatch):
    enviado = []

    def post(url, headers=None, json=None, timeout=None):
        enviado.append(json)
        raise _Pedido()
    monkeypatch.setattr(api.requests, "post", post)
    monkeypatch.setattr(api, "_rpc_headers", lambda: {})          # o login de mentira
    return enviado


def test_a_os_avulsa_nasce_com_o_tipo_escolhido_a_inspecao_tambem(monkeypatch):
    enviado = _enviado(monkeypatch)
    ativo = {"id": 5, "code": "TST-INV1", "description": "Inversor 1.1"}
    with pytest.raises(_Pedido):
        api.create_os_rpc(ativo, "Inspeção da ventoinha", "Inspeção", [])                  # pelo nome (Fila, Clonar)
    with pytest.raises(_Pedido):
        api.create_os_rpc(ativo, "T", "Inspeção", [], tipo={"id_main": INSPECAO})          # pelo id (Criar do zero)
    with pytest.raises(_Pedido):
        api.create_os_rpc(ativo, "T", "Corretiva Emergencial", [])
    p = [e[0]["params"] for e in enviado]
    assert [x["id_task_type_main"] for x in p] == [INSPECAO, INSPECAO, api.TASK_TYPE_MAIN["Corretiva Emergencial"]]
    assert [x["tasks_types_main_description"] for x in p] == ["Inspeção", "Inspeção", "Corretiva Emergencial"]
    assert not hasattr(api, "tipo_que_nasce")                  # a troca geral saiu


def test_a_inspecao_de_inversores_da_performance_segue_corretiva():
    import os_planos
    plano = {"description": "[Grid Co.] - Inspeção Geral do Inversor", "id_task_type_main": INSPECAO,
             "tasks_types_main_description": "Inspeção"}
    saiu = os_planos.com_tipo_da_tarefa(plano)
    assert saiu["id_task_type_main"] == CORRETIVA and saiu["tasks_types_main_description"] == "Corretiva"
    outro = {"description": "[Grid Co.] - MPA - Inversor (Diurno)", "id_task_type_main": INSPECAO,
             "tasks_types_main_description": "Inspeção"}
    assert os_planos.com_tipo_da_tarefa(outro) is outro         # só a inspeção de inversores troca


def test_a_inspecao_de_chamado_segue_inspecao(monkeypatch):
    planos = []
    monkeypatch.setattr(api, "create_planned_os", lambda asset, plano, **k: planos.append(plano) or {"id_work_order": 1})
    monkeypatch.setattr(api, "_classif_ids", lambda *a: {})
    monkeypatch.setattr(api, "label_id_por_nome", lambda n: None, raising=False)
    try:
        api.create_inspecao_chamado({"id": 5, "code": "TST-INV1", "tipo": "Inversor", "description": "Inversor 1.1"}, "Huawei")
    except Exception:                                   # noqa: BLE001 — a etiqueta e o resto não importam aqui
        pass
    assert planos and planos[0]["id_task_type_main"] == INSPECAO and planos[0]["tasks_types_main_description"] == "Inspeção"


def test_a_fila_e_o_criar_do_zero_oferecem_a_inspecao(tela, monkeypatch):
    c, _, _ = tela
    import catalogos
    tipos = {"tipos": [{"id": CORRETIVA, "description": "Corretiva"}, {"id": INSPECAO, "description": "Inspeção"},
                       {"id": 77001, "description": "Inspeção e Normalização"}], "c1": [], "c2": []}
    monkeypatch.setattr(catalogos, "tipos_classif", lambda *a, **k: tipos)
    j = c.get("/os/api/tradicional/tipos").get_json()
    assert [t["description"] for t in j["tipos"]] == ["Corretiva", "Inspeção", "Inspeção e Normalização"]
    fonte = open(ponte.RAIZ_CLONE + "/os_web/rotas_solic.py", encoding="utf-8").read()
    assert 'tipos=[t.get("description") for t in (tipos.get("tipos") or []) if t.get("description")]' in fonte
