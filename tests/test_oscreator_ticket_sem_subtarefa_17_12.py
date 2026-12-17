"""O nº do ticket da OS de acompanhamento sem a subtarefa do ticket (17/12/2026).

A analista de chamados escreveu o ticket da OS 20960 no Raio X e levou "A OS 20960 não tem a subtarefa do nº do ticket —
ela não é uma OS de acompanhamento": a OS foi criada à mão no Fracttal, sem a subtarefa do modelo. Levi, no mesmo dia: "A
gente tem que dar um jeito de colocar o número [do ticket]. Se não tiver subtarefa, vai entrar como observação, mas tem
que entrar de alguma forma." Sem a subtarefa, o nº fica numa observação do tipo ticket no banco da Gridco (com o nº em
`extra.ticket`), e o quadro, a página do chamado e o Raio X o mostram como o ticket da OS; o da subtarefa, quando há,
vence. Fracttal e banco FALSOS; nomes e números de mentira (o repositório é público)."""
import sys
import time

import pytest

from nexus.torres.oscreator import ponte

if ponte.RAIZ_CLONE not in sys.path:
    sys.path.append(ponte.RAIZ_CLONE)

import api  # noqa: E402 — o api.py do clone
import chamados_obs_store as obs_store  # noqa: E402
from os_web import acomp_raiox, criar_app, rotas, rotas_acomp  # noqa: E402

JWT = "aaa.eyJlbWFpbCI6InRlc3RlQGV4ZW1wbG8uaW52YWxpZCIsImV4cCI6OTk5OTk5OTk5OX0.sig"   # de mentira
URL = "/os/chamados/acompanhamento"
PESSOA = ("Pessoa Teste", "teste@exemplo.invalid")
SUB_TICKET = {"descricao": "Nº do ticket no fornecedor", "resposta": "", "id_form_item": 11, "id_tarefa": 21,
              "tipo_id": 1}


def _cliente():
    c = criar_app(segredo="teste", testing=True).test_client()
    with c.session_transaction() as s:
        s["jwt"] = JWT
        s["conta"] = {"nome": PESSOA[0], "email": PESSOA[1], "perfil": ""}
    return c


def _linha(i, folio):
    return {"id": i, "folio": str(folio), "cliente": "Cliente Teste", "usina": "Usina Teste", "ativo": "Inversor 1.1",
            "tipo": "Inversor", "tipo_tarefa": "Administrativa", "note": "",
            "descricao": "[Inversor 1.1] - Acompanhamento de chamado Marca", "status_id": 1,
            "status": api.WO_STATUS.get(1), "data": "2026-12-01T12:00:00", "data_fim": "",
            "atribuido_a": "Técnico Teste", "id_atribuido": 900002}


def _obs_ticket(folio, ticket, quando="2026-12-10T10:00:00-03:00", i="t1"):
    return {"id": i, "quando": quando, "os": str(folio), "ativo": "", "tipo": "ticket",
            "texto": "Ticket registrado: %s" % ticket, "quem": PESSOA[0], "email": "", "extra": {"ticket": ticket}}


@pytest.fixture
def banco(monkeypatch):
    """O banco da Gridco das observações, na memória: o que a tela grava entra na lista que ela lê."""
    lista = []
    monkeypatch.setattr(obs_store, "_linhas", lambda: [])
    monkeypatch.setattr(obs_store.ABA, "inserir", lambda reg: None)
    obs_store._estado.update(lista=lista, lido=time.time(), renovando=False)
    with rotas._MEMO_LOCK:
        rotas._MEMO.clear()
    rotas_acomp._RENOVANDO.clear()
    del getattr(rotas_acomp, "_AJUSTES", [])[:]
    yield lista
    obs_store._estado.update(lista=None, lido=0.0, renovando=False)
    with rotas._MEMO_LOCK:
        rotas._MEMO.clear()
    rotas_acomp._RENOVANDO.clear()
    del getattr(rotas_acomp, "_AJUSTES", [])[:]


@pytest.fixture
def fracttal(monkeypatch):
    """9103 sem a subtarefa do ticket (a OS criada à mão); 9104 com ela."""
    f = {"gravados": [], "tickets": {1: "", 2: ""}}

    def listar(**k):
        if isinstance(k.get("info"), dict):
            k["info"]["total"] = 2
        return [_linha(1, 9103), _linha(2, 9104)]

    def detalhe(wid):
        return {"folio": {1: 9103, 2: 9104}[wid], "notas": "", "code": "TESTE-INVR1.1",
                "subtarefas": [] if wid == 1 else [dict(SUB_TICKET, resposta=f["tickets"][2])]}
    monkeypatch.setattr(api, "list_chamados", listar)
    monkeypatch.setattr(api, "tickets_os3_em_massa", lambda ids: {i: f["tickets"].get(i, "") for i in ids})
    monkeypatch.setattr(api, "total_chamados", lambda de=None: 2)
    monkeypatch.setattr(api, "get_os_detalhes", detalhe)
    monkeypatch.setattr(api, "salvar_subtarefas", lambda wid, tarefa, itens: f["gravados"].append((wid, itens)))
    monkeypatch.setattr(rotas_acomp, "_em_segundo_plano", lambda fn: None)
    return f


def _coluna(h, titulo):
    return h.split("<h2>%s</h2>" % titulo, 1)[1].split('<section class="col', 1)[0]


def test_o_ticket_da_os_sem_subtarefa_vai_para_as_observacoes(banco, fracttal):
    r = _cliente().post("/os/api/acomp/9103/ticket", json={"ticket": " 7501435 ", "wid": 1})
    j = r.get_json()
    assert r.status_code == 200 and j["ok"] and j["ticket"] == "7501435"
    assert "observações" in j["mensagem"] and fracttal["gravados"] == []           # nada vai ao Fracttal
    assert [(x["os"], x["tipo"], x["texto"], x["extra"]) for x in banco] == \
        [("9103", "ticket", "Ticket registrado: 7501435", {"ticket": "7501435", "sem_subtarefa": True})]


def test_trocar_o_ticket_das_observacoes_diz_o_antigo(banco, fracttal):
    banco.append(_obs_ticket(9103, "7501435"))
    cli = _cliente()
    assert cli.post("/os/api/acomp/9103/ticket", json={"ticket": "7501435", "wid": 1}).get_json()["mensagem"] == \
        "O ticket já era este."
    cli.post("/os/api/acomp/9103/ticket", json={"ticket": "X-2", "wid": 1})
    assert banco[-1]["texto"] == "Ticket alterado: 7501435 → X-2" and banco[-1]["extra"]["ticket"] == "X-2"


def test_a_os_com_a_subtarefa_segue_gravando_no_fracttal(banco, fracttal):
    r = _cliente().post("/os/api/acomp/9104/ticket", json={"ticket": "A-1", "wid": 2})
    assert r.status_code == 200 and len(fracttal["gravados"]) == 1
    assert banco[-1]["extra"] == {}


def test_o_quadro_mostra_o_ticket_das_observacoes(banco, fracttal):
    banco.append(_obs_ticket(9103, "7501435"))
    h = _cliente().get(URL).get_data(as_text=True)
    assert "7501435" in _coluna(h, "Ticket aberto") and "9103" in _coluna(h, "Ticket aberto")
    assert "9103" not in _coluna(h, "Chegaram")


def test_o_ticket_da_subtarefa_vence_o_das_observacoes(banco, fracttal):
    fracttal["tickets"][2] = "DA-SUBTAREFA"
    banco.append(_obs_ticket(9104, "DAS-OBS"))
    h = _cliente().get(URL).get_data(as_text=True)
    assert "DA-SUBTAREFA" in h and "DAS-OBS" not in _coluna(h, "Ticket aberto")


def test_o_ultimo_ticket_das_observacoes_vale():
    obs = [_obs_ticket(9103, "VELHO", "2026-12-01T10:00:00-03:00", "a"),
           {"id": "b", "quando": "2026-12-02T10:00:00-03:00", "os": "9103", "tipo": "ticket",
            "texto": "Ticket registrado: SEM-EXTRA", "extra": {}},                     # o da subtarefa: o Fracttal diz
           _obs_ticket(9103, "NOVO", "2026-12-03T10:00:00-03:00", "c")]                   # as de UMA OS (`do_os`)
    assert obs_store.ticket_das_obs(obs) == "NOVO"
    assert obs_store.ticket_das_obs([]) == ""


def test_a_pagina_do_chamado_sem_subtarefa_tem_o_campo_e_o_ticket(banco, fracttal):
    banco.append(_obs_ticket(9103, "7501435"))
    h = _cliente().get(URL + "/9103").get_data(as_text=True)
    assert 'id="ticket"' in h and 'value="7501435"' in h
    assert "fica nas observações" in h


def test_o_raio_x_mostra_o_ticket_das_observacoes(banco, fracttal, monkeypatch):
    monkeypatch.setattr(acomp_raiox, "_do_cache", lambda folio: (None, []))
    o = {"wid": 1, "titulo": "[Inversor 1.1] - Acompanhamento de chamado Marca", "ativo": "Inversor 1.1",
         "codigo": "TESTE-INVR1.1", "criada": "01/12/2026 12:00", "coluna": "processo", "status": "Em Processo",
         "nota": ""}
    ch = acomp_raiox.blocos(9103, o, ticket="", obs=[_obs_ticket(9103, "7501435")])
    assert ch["ticket"] == "7501435" and ch["c"]["col"] == "ticket"
