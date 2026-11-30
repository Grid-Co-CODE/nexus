"""Várias solicitações (SS) numa OS só, pela Fila do PCM (30/11/2026).

O pedido, de uma programadora do PCM: "Algumas pessoas solicitam várias SSs pra uma mesma OS, aí eu preciso fazer esse processo
na mão pelo Fracttal, porque não consigo juntar todas as SS em uma OS só no Nexus." No Fracttal ela cria uma tarefa por SS, marca
nas Tarefas Pendentes as que vão juntas, clica em "Criar OS" e escolhe o técnico. No Nexus é o mesmo caminho: cada SS vira a SUA
tarefa (ligada a ela pelo `id_request`) e o `_work_order_insert` junta todas numa OS (`os_juntar`).

O que estes testes seguram:
- a função (`api.aprovar_solicitacoes_juntas`), com o Fracttal de mentira no nível das chamadas: uma tarefa por SS, cada uma com a
  sua SS; UMA OS com todas e o tempo somado; a SS cuja aprovação parou no meio entra com a tarefa que já tinha (sem criar outra);
  a SS que já virou OS recusa tudo antes de criar qualquer coisa; e a releitura diz quais SS o Fracttal mostra ligadas à OS;
- a rota (`/os/api/solic/juntar`): o que vai de cada ficha e o que é da OS, as recusas que não criam nada, o aviso a quem pediu
  e a área do PCM;
- a tela: a marca na lista, a barra e a janela.
A prova no Fracttal de verdade (TESTE - PA) está no `nexus/torres/oscreator/README.md`, seção "Fila do PCM: várias SS numa OS"."""
import datetime as _dt
from pathlib import Path

import pytest

from tests.test_oscreator_solic_pcm import NEGA, cli  # noqa: F401 — a fixture do clone com o Fracttal falso

import api  # noqa: E402 — o api.py do clone (o import acima já pôs o clone no caminho)
import solic_spec as sp  # noqa: E402
from os_web import rotas_solic as rs  # noqa: E402
from os_web import solic_web as sw  # noqa: E402

BRT = _dt.timezone(_dt.timedelta(hours=-3))
WEB = Path(sw.__file__).parent


# ── a função, com o Fracttal de mentira ─────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def fracttal(monkeypatch):
    """O Fracttal de mentira: as SS (linha de cada uma, que ganha a OS quando ela nasce), o kanban e o que foi pedido."""
    estado = {"linhas": {"6001": {}, "6002": {}, "6003": {}}, "kanban": {}, "criadas": [], "inserts": [], "etiquetas": [],
              "proximo": 700}

    def criar(asset, desc, task_type, subs, **k):
        estado["proximo"] += 1
        idt = estado["proximo"]
        estado["criadas"].append(dict(k, asset=asset["code"], desc=desc, tipo=task_type, subs=subs, id_task=idt))
        estado["kanban"][idt] = {"id_task": idt, "id_request": k.get("id_request"), "duration": k.get("duracao") or 600}
        return {"id_task": idt}

    def kanban(ids, tentativas=3):
        return {i: estado["kanban"][i] for i in ids if i in estado["kanban"]}

    def inserir(recs, idr, nome, **kw):
        estado["inserts"].append({"recs": recs, "idr": idr, "nome": nome, **kw})
        for r in recs:                                    # o Fracttal liga cada SS à OS que levou a tarefa dela
            if r.get("id_request"):
                estado["linhas"][str(r["id_request"])] = {"id_work_order": 9100, "wo_folio": 19100}
        return {"id_work_order": 9100, "wo_folio": 19100}

    monkeypatch.setattr(api, "create_os_rpc", criar)
    monkeypatch.setattr(api, "_classif_ids", lambda *a: {})
    monkeypatch.setattr(api, "_kanban_records", kanban)
    monkeypatch.setattr(api, "_work_order_insert", inserir)
    monkeypatch.setattr(api, "apply_labels", lambda idwo, ids: estado["etiquetas"].append((idwo, list(ids))))
    monkeypatch.setattr(api, "_solicitacao_row", lambda idc: dict(estado["linhas"].get(str(idc)) or {}))
    monkeypatch.setattr(api, "_tarefas_das_solicitacoes",
                        lambda ids: {str(t["id_request"]): t for t in estado["kanban"].values()
                                     if str(t.get("id_request")) in {str(i) for i in ids} and not
                                     estado["linhas"].get(str(t["id_request"]), {}).get("id_work_order")})
    return estado


def _item(n, code="TST-INV11", dur=None):
    return {"asset": {"id": 11, "code": code}, "descricao": "Pedido %d" % n, "subtarefas": [{"description": "x"}],
            "id_request": n, "note": "relato %d" % n, "duracao": dur}


def test_uma_tarefa_por_ss_e_uma_os_com_todas(fracttal):
    quando = _dt.datetime(2026, 12, 2, 8, 0, tzinfo=BRT)
    r = api.aprovar_solicitacoes_juntas([_item(6001), _item(6002, "TST-TRK1", dur=3600)], 1, "Técnico Teste",
                                        tipo="Corretiva", etiqueta_ids=[7], classif=("Programada", "Elétrica"),
                                        prog_date=quando)
    assert r["ok"] and r["os"]["wo_folio"] == 19100
    # cada tarefa com a SUA SS, o título, a nota e o tempo dela, e a data da OS
    assert [(c["id_request"], c["asset"], c["desc"], c["note"], c["duracao"]) for c in fracttal["criadas"]] == [
        (6001, "TST-INV11", "Pedido 6001", "relato 6001", None), (6002, "TST-TRK1", "Pedido 6002", "relato 6002", 3600)]
    assert {c["prog_date"] for c in fracttal["criadas"]} == {quando}
    # UMA OS com as duas tarefas, com o técnico e o tempo somado (10 min + 1 h), e a etiqueta
    (ins,) = fracttal["inserts"]
    assert [x["id_task"] for x in ins["recs"]] == [701, 702] and ins["idr"] == 1 and ins["duration"] == 600 + 3600
    assert fracttal["etiquetas"] == [(9100, [7])]
    # relidas: as duas SS ligadas à OS
    assert r["ligadas"] == [6001, 6002] and r["fora"] == []


def test_a_ss_que_parou_no_meio_entra_com_a_tarefa_que_ja_tinha(fracttal):
    """A aprovação de uma SS que criou a tarefa e não a OS deixa a tarefa pendente; o Fracttal não aceita outra tarefa para a
    mesma SS (`unique_violation`, medido em 02/09). Juntando, ela entra com a tarefa que já tem."""
    fracttal["kanban"][555] = {"id_task": 555, "id_request": 6002, "duration": 1800}
    r = api.aprovar_solicitacoes_juntas([_item(6001), _item(6002)], 1, "Técnico Teste")
    assert r["ok"] and [c["id_request"] for c in fracttal["criadas"]] == [6001]           # só a 6001 foi criada
    (ins,) = fracttal["inserts"]
    assert [x["id_task"] for x in ins["recs"]] == [701, 555] and ins["duration"] == 600 + 1800


def test_a_ss_que_ja_virou_os_recusa_tudo_antes_de_criar(fracttal):
    fracttal["linhas"]["6002"] = {"id_work_order": 8000, "wo_folio": 18000}
    r = api.aprovar_solicitacoes_juntas([_item(6001), _item(6002)], 1, "Técnico Teste")
    assert not r["ok"] and "6002 (OS 18000)" in r["erro"] and "Nada foi criado" in r["erro"]
    assert fracttal["criadas"] == [] and fracttal["inserts"] == []


@pytest.mark.parametrize("itens, idr, trecho", [
    ([_item(6001)], 1, "pelo menos duas"),
    ([_item(6001), _item(6002)], None, "técnico"),
    ([_item(6000 + i) for i in range(21)], 1, "até 20"),
])
def test_as_recusas_nao_criam_nada(fracttal, itens, idr, trecho):
    r = api.aprovar_solicitacoes_juntas(itens, idr, "")
    assert not r["ok"] and trecho in r["erro"] and fracttal["criadas"] == []


def test_a_ss_que_o_fracttal_nao_mostra_ligada_e_dita(fracttal, monkeypatch):
    """Conferir depois de gravar: a releitura de cada SS diz quais o Fracttal mostra ligadas à OS. A que não aparece é dita, e
    não some da fila (a tela só tira as `entraram`)."""
    real = api._solicitacao_row
    monkeypatch.setattr(api, "_solicitacao_row", lambda idc: {} if str(idc) == "6002" else real(idc))
    r = api.aprovar_solicitacoes_juntas([_item(6001), _item(6002)], 1, "Técnico Teste")
    assert r["ligadas"] == [6001] and r["fora"] == [6002]
    m = sw.mensagem_juntas(r, ["6001", "6002"])
    assert m["ok"] and m["entraram"] == ["6001"] and m["fora"] == ["6002"] and "ainda não mostra 6002" in m["mensagem"]


def test_a_tarefa_sem_os_continua_na_fila():
    m = sw.mensagem_juntas({"ok": True, "os": {"id_tasks": [1, 2]}, "aviso": "tarefas criadas; não consegui gerar a OS."},
                           ["6001", "6002"])
    assert not m["ok"] and "6001, 6002 continuam na fila" in m["mensagem"]


# ── a rota ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def juntas(cli, monkeypatch):  # noqa: F811
    feitas = []

    def juntar(itens, idr, nome, **k):
        feitas.append((itens, idr, nome, k))
        return {"ok": True, "os": {"wo_folio": 19100, "id_work_order": 9100}, "ligadas": [i["id_request"] for i in itens],
                "fora": []}
    monkeypatch.setattr(api, "aprovar_solicitacoes_juntas", juntar)
    cli.feitas = feitas
    return cli


def test_a_rota_leva_a_ficha_de_cada_ss_e_a_decisao_da_os(juntas, monkeypatch):
    vistos = []
    monkeypatch.setattr(rs, "AO_APROVAR", vistos.append)
    corpo = {"ids": [5001, 5003], "id_responsible": 1, "responsavel": "Ana Teste Silva", "data_programada": "2026-12-02T09:30",
             "tipo": "Corretiva", "classif1": "Programada", "classif2": "Elétrica", "etiquetas": [7],
             "itens": {"5001": {"titulo": "Título da ficha", "duracao": 5400,
                                "subtarefas": [{"desc": "Medir isolação", "tipo": "texto", "anexo": True}]}}}
    r = juntas.post("/os/api/solic/juntar", json=corpo)
    assert r.status_code == 200, r.get_json()
    j = r.get_json()
    assert j["folio"] == 19100 and j["entraram"] == ["5001", "5003"] and j["programada"] == "02/12/2026 09:30"
    (itens, idr, nome, k), = juntas.feitas
    assert (idr, nome) == (1, "Ana Teste Silva")
    a, b = itens
    # a 5001 com o que veio da ficha (o anexo obrigatório vai junto); a 5003 sem a ficha: o título e as subtarefas dela
    assert (a["id_request"], a["asset"]["code"], a["descricao"], a["duracao"]) == (5001, "TST-INV11", "Título da ficha", 5400)
    assert [(s["description"], s["attachments_required"]) for s in a["subtarefas"]] == [("Medir isolação", True)]
    assert a["note"] == "Inversor desligando à tarde."                                     # sem o bloco [PCM]
    assert (b["id_request"], b["descricao"], b["duracao"]) == (5003, "Pedido 5003 inteiro", None)
    assert b["subtarefas"] == sp.subtarefas_base()
    assert k["prog_date"] == _dt.datetime(2026, 12, 2, 9, 30, tzinfo=BRT) and k["etiqueta_ids"] == [7]
    assert k["classif"] == ("Programada", "Elétrica") and k["tipo"] == "Corretiva"
    # o aviso "Sua solicitação gerou uma OS" a quem pediu cada uma
    assert [str(v["solicitacao"]) for v in vistos] == ["5001", "5003"] and {str(v["folio"]) for v in vistos} == {"19100"}


def test_sem_a_data_da_janela_vale_a_mais_cedo_das_sugeridas(juntas):
    r = juntas.post("/os/api/solic/juntar", json={"ids": [5003, 5001], "id_responsible": 1})
    assert r.status_code == 200
    assert juntas.feitas[-1][3]["prog_date"] == _dt.datetime(2026, 10, 15, 8, 0, tzinfo=BRT)       # a sugerida da 5001


@pytest.mark.parametrize("corpo, status, trecho", [
    ({"ids": [5001], "id_responsible": 1}, 400, "pelo menos duas"),
    ({"ids": [5001, 5001], "id_responsible": 1}, 400, "pelo menos duas"),                 # a mesma duas vezes conta uma
    ({"ids": [5001, 5003]}, 400, "técnico"),
    ({"ids": [5001, 5005], "id_responsible": 1}, 400, "5005"),                            # sem o ativo no catálogo
    ({"ids": [5001, 9999], "id_responsible": 1}, 404, "9999"),
    ({"ids": [5001, 5003], "id_responsible": 1, "data_programada": "amanhã"}, 400, "Data"),
    ({"ids": [5001, 5003], "id_responsible": 1, "itens": {"5003": {"duracao": 30}}}, 400, "tempo"),
])
def test_a_rota_recusa_sem_criar_nada(juntas, corpo, status, trecho):
    r = juntas.post("/os/api/solic/juntar", json=corpo)
    assert r.status_code == status and trecho in r.get_json()["erro"]
    assert juntas.feitas == []


def test_fora_da_area_pcm_o_juntar_volta_403(juntas):
    r = juntas.post("/os/api/solic/juntar", json={"ids": [5001, 5003], "id_responsible": 1},
                    environ_overrides={rs.AREA_PCM: NEGA})
    assert r.status_code == 403 and juntas.feitas == []


def test_a_tela_tem_a_marca_a_barra_e_a_janela(cli):  # noqa: F811
    h = cli.get("/os/solicitacao/fila").get_data(as_text=True)
    assert 'id="fl_juntar"' in h and "Criar uma OS com as selecionadas" in h and 'id="fl_j_modal"' in h
    assert 'id="fl_j_resp"' in h and 'id="fl_j_data"' in h and '"juntar_max": 20' in h
    js = (WEB / "static" / "solic_fila.js").read_text(encoding="utf-8")
    assert "data-marca" in js and "'/os/api/solic/juntar'" in js
    # só tira da fila as que o Fracttal mostrou ligadas à OS
    assert "x.j.entraram" in js.split("'/os/api/solic/juntar'", 1)[1]
