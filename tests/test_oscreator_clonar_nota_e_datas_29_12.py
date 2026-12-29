"""A Clonagem de OS: a observação apagada e as duas datas (Levi, 29/12/2026).

- "Clonagem de OS do PCM está vindo a nota da tarefa clonada mesmo apagando a nota": a tela mandava a observação vazia, e o
  `clonar_os` tratava o vazio como "não informado" e voltava à nota da tarefa de origem. Agora a tela sempre manda: o que está
  na caixa é o que vai, inclusive nada. Só quem NÃO manda a nota (várias SS numa OS) usa a de cada tarefa.
- "Quero que mostre a data de evento e a data de programação": a coluna única se chamava "Data/hora programada" e gravava a
  data do evento (a programada saía igual). Agora são duas colunas, cada uma gravada no seu campo.

O Fracttal é de mentira; nada vai à rede. Nomes e números inventados (o repositório é público)."""
import datetime as dt
import sys

import pytest

from test_oscreator_garantias_28_10 import tela  # noqa: F401 — a fixture é usada pelo nome

from nexus.torres.oscreator import ponte

if ponte.RAIZ_CLONE not in sys.path:
    sys.path.append(ponte.RAIZ_CLONE)

import api  # noqa: E402 — o api.py do clone
from os_web import clonar_web  # noqa: E402

WEB = ponte.RAIZ_CLONE + "/os_web"
ASSET = {"id": 5, "code": "TST-INV1", "label": "Inversor 1.1", "description": "Inversor 1.1", "id_type_item": 1}
NOTA = "nota da OS original"


class _Resposta:
    status_code, text = 200, ""

    def json(self):
        return [{"result": {"success": True, "data": {"id_task": 101}}}]


@pytest.fixture
def pedidos(monkeypatch):
    """O que sai para o Fracttal em cada tarefa criada."""
    saiu = []

    def post(url, headers=None, json=None, timeout=None):
        saiu.append(json[0]["params"])
        return _Resposta()
    monkeypatch.setattr(api.requests, "post", post)
    monkeypatch.setattr(api, "_rpc_headers", lambda: {})
    monkeypatch.setattr(api, "_classif_ids", lambda *a: {})
    monkeypatch.setattr(api, "load_assets_cached", lambda *a, **k: [dict(ASSET)])
    monkeypatch.setattr(api, "_kanban_records", lambda ids: {i: {"id_task": i} for i in ids})
    monkeypatch.setattr(api, "_work_order_insert", lambda *a, **k: {"id_work_order": 9, "wo_folio": 1234})
    monkeypatch.setattr(api, "apply_labels", lambda *a: None)
    return saiu


def _corpo(**mais):
    t = {"asset": {"id": 5}, "descricao": "Limpeza", "notas": NOTA, "event_date": "2026-12-01T09:30",
         "prog_date": "2026-12-30T07:00"}
    return dict({"tarefas": [t], "id_responsible": 11, "responsible_name": "Pessoa Teste"}, **mais)


def test_a_observacao_apagada_nao_leva_a_nota_da_original(tela, pedidos, monkeypatch):
    c, _, _ = tela
    from os_web import lista_central
    monkeypatch.setattr(lista_central, "criadas", lambda r: 0)
    for nota, vai in (("", None), ("   ", None), ("outra", "outra"), (NOTA, NOTA)):
        pedidos.clear()
        assert c.post("/os/api/clonar/criar", json=_corpo(note=nota)).get_json()["ok"]
        assert [(p["note"], p["task_note"]) for p in pedidos] == [(vai, vai)]


def test_quem_nao_manda_a_nota_usa_a_de_cada_tarefa(pedidos):
    api.clonar_os([{"asset": dict(ASSET), "descricao": "A", "notas": "a da SS"}], 1, "Ana")
    api.clonar_os([{"asset": dict(ASSET), "descricao": "A", "notas": "a da SS"}], 1, "Ana", note="")
    assert [p["note"] for p in pedidos] == ["a da SS", None]


def test_cada_data_vai_no_seu_campo(tela, pedidos, monkeypatch):
    c, _, _ = tela
    from os_web import lista_central
    monkeypatch.setattr(lista_central, "criadas", lambda r: 0)
    assert c.post("/os/api/clonar/criar", json=_corpo(note="")).get_json()["ok"]
    p = pedidos[0]
    assert p["event_date"].startswith("2026-12-01T12:30")                  # 09:30 de Brasília
    for campo in ("initial_date", "date_maintenance", "cal_date_maintenance"):
        assert p[campo].startswith("2026-12-30T10:00")                     # 07:00 de Brasília


def test_as_datas_da_tela():
    t = {"asset": {"id": 5}, "event_date": "2026-12-01T09:30", "prog_date": "2026-12-30T07:00"}
    prontas, erro = clonar_web.preparar_tarefas([t], {})
    assert not erro and prontas[0]["prog_date"] == dt.datetime(2026, 12, 30, 7, tzinfo=clonar_web.BRT)
    # sem a programada (a página aberta de antes): a programação é o próprio evento, como sempre
    prontas, erro = clonar_web.preparar_tarefas([dict(t, prog_date="")], {})
    assert not erro and prontas[0].get("prog_date") is None
    assert clonar_web.preparar_tarefas([dict(t, prog_date="ontem")], {}) == ([], "Data inválida.")


def test_a_os_de_origem_traz_as_duas_datas(tela, monkeypatch):
    c, _, _ = tela

    def rpc(metodo, params, timeout=45):
        if metodo == api.RPC_WO_TASKS:
            return {"data": [{"id": 1, "wo_folio": 900, "code_item": "TST-INV1", "items_description": "Inversor 1.1",
                              "event_date": "2026-12-01T12:30:00Z", "date_maintenance": "2026-12-05T10:00:00Z"},
                             {"id": 2, "wo_folio": 900, "code_item": "TST-INV1", "items_description": "Inversor 1.1",
                              "event_date": "2026-12-01T12:30:00Z"}]}
        return {"data": []}
    monkeypatch.setattr(api, "_rpc_call", rpc)
    monkeypatch.setattr(api, "_asset_by_code", lambda cod: dict(ASSET))
    monkeypatch.setattr(api, "_wo_id_por_folio", lambda f: 77)
    monkeypatch.setattr(api, "load_assets_cached", lambda *a, **k: [dict(ASSET)])
    d = c.get("/os/api/clonar/os?folio=900").get_json()
    # a tarefa sem a data de programação no Fracttal nasce com a do evento, e não com a de hoje
    assert [(t["event_date"], t["prog_date"]) for t in d["tarefas"]] == [("2026-12-01T09:30", "2026-12-05T07:00"),
                                                                       ("2026-12-01T09:30", "2026-12-01T09:30")]


def test_a_tela_mostra_as_duas_datas():
    js = open(WEB + "/static/clonar.js", encoding="utf-8").read()
    html = open(WEB + "/templates/clonar.html", encoding="utf-8").read()
    assert ">Data do evento<" in html and ">Data programada<" in html and "Data/hora programada" not in html
    assert "celData(t, 'event_date'" in js and "celData(t, 'prog_date'" in js
    assert 'id="bulk_campo"' in html and 'colspan="6"' in html and 'colspan="6"' in js
