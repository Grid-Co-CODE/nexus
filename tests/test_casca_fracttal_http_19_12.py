"""O Fracttal fora do alcance do servidor (19/12/2026).

O caso: em 17 e 18/12/2026 o Status do chamado e o Ticket no fornecedor da página do chamado não gravaram, com "Erro de
conexão (RPC tasks.work_orders_tasks_new_list): ... Failed to establish a new connection: [Errno 101] Network is
unreachable". O servidor do Nexus não abria a conexão com o Fracttal; o PC e o App de Campo abriam. Três consertos:
- a conexão reaproveitada (`nexus/casca/fracttal_http.py`): uma sessão só, 5 s para conectar, 2 tentativas a mais, sem
  cookie;
- o Status (e o Local da falha), que grava só no banco da Gridco, confere a OS pela lista central guardada;
- o Ticket fica pendente nas observações e vai à subtarefa na próxima abertura do chamado.

Rede, Fracttal e banco FALSOS; nomes e números de mentira (o repositório é público)."""
import http.server
import sys
import threading
import time
from types import SimpleNamespace

import pytest
import requests
from urllib3.exceptions import NewConnectionError

from nexus.casca import fracttal_http
from nexus.torres.oscreator import ponte

if ponte.RAIZ_CLONE not in sys.path:
    sys.path.append(ponte.RAIZ_CLONE)

import api  # noqa: E402 — o api.py do clone
import chamados_obs_store as obs_store  # noqa: E402
import os_central  # noqa: E402
from os_web import acomp_raiox, criar_app, rotas, rotas_acomp  # noqa: E402

JWT = "aaa.eyJlbWFpbCI6InRlc3RlQGV4ZW1wbG8uaW52YWxpZCIsImV4cCI6OTk5OTk5OTk5OX0.sig"   # de mentira
URL = "/os/chamados/acompanhamento"
PESSOA = ("Pessoa Teste", "teste@exemplo.invalid")
SUB_TICKET = {"descricao": "Nº do ticket no fornecedor", "resposta": "VELHO-1", "id_form_item": 11, "id_tarefa": 21,
              "tipo_id": 1}
SEM_ROTA = "[Errno 101] Network is unreachable"


# ---------------------------------------------------------------- a conexão reaproveitada, com a sessão de verdade

@pytest.fixture
def sessao_de_verdade(monkeypatch):
    s = fracttal_http._nova()
    monkeypatch.setattr(fracttal_http, "sessao", lambda: s)
    yield s
    s.close()


class _Servidor(http.server.BaseHTTPRequestHandler):
    """Um servidor HTTP/1.1 local (keep-alive): responde {} a todo pedido e, no caminho com "cookie", põe um cookie."""
    protocol_version = "HTTP/1.1"

    def _responder(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n:
            self.rfile.read(n)
        self.server.cabecalhos.append(dict(self.headers))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        if "cookie" in self.path:
            self.send_header("Set-Cookie", "sessao=de-uma-pessoa; Path=/")
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"{}")

    do_GET = do_POST = _responder

    def log_message(self, *a):
        pass


@pytest.fixture
def servidor():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Servidor)
    srv.cabecalhos = []
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


def _conexoes(monkeypatch, servidor, falhas):
    """A conexão que o urllib3 abre: as `falhas` primeiras tentativas dão ENETUNREACH; as seguintes vão ao servidor local
    (qualquer que seja o host do endereço)."""
    tentativas = {"n": 0, "prazos": []}
    import urllib3.util.connection as uc
    original = uc.create_connection

    def abrir(endereco, timeout=None, source_address=None, socket_options=None):
        tentativas["n"] += 1
        tentativas["prazos"].append(timeout)
        if tentativas["n"] <= falhas:
            raise OSError(101, "Network is unreachable")
        return original(servidor.server_address, timeout, source_address, socket_options)
    monkeypatch.setattr(uc, "create_connection", abrir)
    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", _SEND_DE_VERDADE)      # sem o bloqueio do conftest
    return tentativas


_SEND_DE_VERDADE = requests.adapters.HTTPAdapter.send


def test_a_conexao_que_nao_abre_tenta_de_novo_e_o_pedido_sai(sessao_de_verdade, servidor, monkeypatch):
    monkeypatch.setattr(time, "sleep", lambda s: None)                  # a pausa entre as tentativas
    t = _conexoes(monkeypatch, servidor, falhas=2)
    r = fracttal_http.post("http://teste.invalid/rpc/proxy", json=[{"method": "x"}], timeout=45)
    assert r.status_code == 200 and t["n"] == 3                         # 2 sem rota + a que abriu
    assert set(t["prazos"]) == {fracttal_http.CONECTAR_S}               # 5 s para conectar, não os 45 da resposta


def test_depois_das_tentativas_o_erro_diz_que_nem_conectou(sessao_de_verdade, servidor, monkeypatch):
    monkeypatch.setattr(time, "sleep", lambda s: None)
    t = _conexoes(monkeypatch, servidor, falhas=99)
    with pytest.raises(requests.ConnectionError) as e:
        fracttal_http.post("http://teste.invalid/rpc/proxy", json=[], timeout=45)
    assert t["n"] == 1 + fracttal_http.TENTATIVAS_DE_CONEXAO
    assert fracttal_http.nao_conectou(e.value)


def test_a_resposta_que_nao_vem_nao_e_nao_conectou():
    assert not fracttal_http.nao_conectou(requests.ReadTimeout("lento"))
    assert not fracttal_http.nao_conectou(requests.ConnectionError("Connection aborted"))
    assert fracttal_http.nao_conectou(requests.ConnectTimeout("sem volta"))
    causa = NewConnectionError(None, SEM_ROTA)
    from urllib3.exceptions import MaxRetryError
    assert fracttal_http.nao_conectou(requests.ConnectionError(MaxRetryError(None, "/rpc/proxy", causa)))


def test_a_conexao_e_uma_so_e_reaproveitada(sessao_de_verdade, servidor, monkeypatch):
    t = _conexoes(monkeypatch, servidor, falhas=0)
    for _ in range(3):
        assert fracttal_http.get("http://teste.invalid/api/x", timeout=10).status_code == 200
    assert t["n"] == 1                                                  # um aperto de mão para os três pedidos


def test_a_sessao_nao_guarda_cookie(sessao_de_verdade, servidor, monkeypatch):
    _conexoes(monkeypatch, servidor, falhas=0)
    r = fracttal_http.get("http://teste.invalid/api/cookie", timeout=10)
    assert r.headers.get("Set-Cookie") and len(sessao_de_verdade.cookies) == 0      # o de uma pessoa não fica
    fracttal_http.get("http://teste.invalid/api/y", timeout=10)
    assert "Cookie" not in servidor.cabecalhos[-1]


def test_o_prazo_vira_conectar_e_responder():
    assert fracttal_http._prazo(45) == (5, 45)
    assert fracttal_http._prazo(None) == (5, 30)
    assert fracttal_http._prazo((2, 9)) == (2, 9)


def test_o_rpc_que_nem_conectou_diz_que_nada_foi_gravado(monkeypatch):
    from urllib3.exceptions import MaxRetryError
    erro = requests.ConnectionError(MaxRetryError(None, "/rpc/proxy", NewConnectionError(None, SEM_ROTA)))
    chamadas = []

    def post(url, **k):
        chamadas.append(k)
        raise erro
    monkeypatch.setattr(fracttal_http, "post", post)
    monkeypatch.setattr(api, "_rpc_headers", lambda: {})
    with pytest.raises(api.SemConexao) as e:
        api._rpc_chamar("tasks.work_orders_tasks_new_list", {})
    assert len(chamadas) == 1                                           # o laço de releitura não repete: já tentou
    assert str(e.value).startswith("Erro de conexão (RPC tasks.work_orders_tasks_new_list)")
    assert "nada foi gravado" in str(e.value) and "Errno" not in str(e.value)


# ---------------------------------------------------------------- o status e o ticket com o Fracttal fora

@pytest.fixture
def banco(monkeypatch):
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


def _linha(i, folio):
    return {"id": i, "folio": str(folio), "cliente": "Cliente Teste", "usina": "Usina Teste", "ativo": "Inversor 1.1",
            "tipo": "Inversor", "tipo_tarefa": "Administrativa", "note": "",
            "descricao": "[Inversor 1.1] - Acompanhamento de chamado Marca", "status_id": 1,
            "status": api.WO_STATUS.get(1), "data": "2026-12-01T12:00:00", "data_fim": "",
            "atribuido_a": "Técnico Teste", "id_atribuido": 900002}


@pytest.fixture
def fracttal(monkeypatch):
    """A OS 9201 (id 7) com a subtarefa do ticket. `fora` = o Fracttal fora do alcance do servidor."""
    f = {"fora": False, "gravados": [], "resposta": "VELHO-1"}

    def fora_ou(fn):
        def chamar(*a, **k):
            if f["fora"]:
                raise api.SemConexao("Erro de conexão (RPC x): " + api.SEM_CONEXAO)
            return fn(*a, **k)
        return chamar

    def gravar(wid, tarefa, itens):
        f["gravados"].append((wid, itens))
        f["resposta"] = itens[0]["valor"]
    monkeypatch.setattr(api, "list_chamados", fora_ou(lambda **k: [_linha(7, 9201)]))
    monkeypatch.setattr(api, "tickets_os3_em_massa", fora_ou(lambda ids: {i: f["resposta"] for i in ids}))
    monkeypatch.setattr(api, "total_chamados", lambda de=None: 1)
    monkeypatch.setattr(api, "_wo_id_por_folio", fora_ou(lambda folio: 7 if str(folio) == "9201" else None))
    monkeypatch.setattr(api, "get_os_detalhes", fora_ou(lambda wid: {
        "folio": 9201, "notas": "", "code": "TESTE-INVR1.1", "status_id": 1,
        "subtarefas": [dict(SUB_TICKET, resposta=f["resposta"])]}))
    monkeypatch.setattr(api, "salvar_subtarefas", fora_ou(gravar))
    monkeypatch.setattr(rotas_acomp, "_em_segundo_plano", lambda fn: None)
    registro = SimpleNamespace(id=7, folio="9201", status_id=1, code="TESTE-INVR1.1", note="")
    monkeypatch.setattr(os_central, "atual", lambda: SimpleNamespace(por_folio={"9201": registro}))
    return f


def _cliente():
    c = criar_app(segredo="teste", testing=True).test_client()
    with c.session_transaction() as s:
        s["jwt"] = JWT
        s["conta"] = {"nome": PESSOA[0], "email": PESSOA[1], "perfil": ""}
    return c


def test_o_status_grava_com_o_fracttal_fora_pela_lista_guardada(banco, fracttal):
    fracttal["fora"] = True
    r = _cliente().post("/os/api/acomp/9201/status", json={"status": "Standby", "wid": 7})
    j = r.get_json()
    assert r.status_code == 200 and j["ok"], j
    assert "lista guardada" in j["mensagem"]
    assert [(x["os"], x["tipo"], x["extra"]) for x in banco] == [("9201", "status", {"status": "Standby"})]


def test_o_status_com_o_fracttal_fora_e_a_os_fora_da_lista_da_o_erro(banco, fracttal, monkeypatch):
    fracttal["fora"] = True
    monkeypatch.setattr(os_central, "atual", lambda: SimpleNamespace(por_folio={}))
    r = _cliente().post("/os/api/acomp/9201/status", json={"status": "Standby", "wid": 7})
    assert r.status_code >= 500 and banco == []
    assert "nada foi gravado" in r.get_json()["erro"]


def test_o_status_com_o_id_de_outra_os_na_lista_nao_grava(banco, fracttal):
    fracttal["fora"] = True
    r = _cliente().post("/os/api/acomp/9201/status", json={"status": "Standby", "wid": 8})
    assert r.status_code >= 400 and banco == []


def test_o_status_com_o_fracttal_no_ar_nao_usa_a_lista(banco, fracttal, monkeypatch):
    monkeypatch.setattr(os_central, "atual", lambda: pytest.fail("leu a lista com o Fracttal no ar"))
    j = _cliente().post("/os/api/acomp/9201/status", json={"status": "Standby", "wid": 7}).get_json()
    assert j["ok"] and j["mensagem"] == "Status gravado."


def test_o_ticket_com_o_fracttal_fora_fica_pendente_e_vai_depois(banco, fracttal):
    cli = _cliente()
    fracttal["fora"] = True
    j = cli.post("/os/api/acomp/9201/ticket", json={"ticket": "NOVO-2", "wid": 7}).get_json()
    assert j["ok"] and j["pendente"] and "sozinho" in j["mensagem"], j
    assert fracttal["gravados"] == []
    assert banco[-1]["extra"] == {"ticket": "NOVO-2", "pendente_fracttal": True}
    assert banco[-1]["texto"] == "Ticket registrado: NOVO-2"
    assert obs_store.ticket_pendente_por_os() == {"9201": "NOVO-2"}

    # o quadro, ainda com o Fracttal fora, mostra o novo por cima do da subtarefa
    fracttal["fora"] = False
    h = cli.get(URL).get_data(as_text=True)
    assert "NOVO-2" in h and "VELHO-1" not in h

    # a abertura do chamado leva ao Fracttal, uma vez
    h = cli.get(URL + "/9201").get_data(as_text=True)
    assert fracttal["gravados"] == [(7, [{"id_form_item": 11, "valor": "NOVO-2", "tipo": 1}])]
    assert 'value="NOVO-2"' in h
    assert banco[-1]["extra"] == {"ticket": "NOVO-2", "levado_ao_fracttal": True}
    assert obs_store.ticket_pendente_por_os() == {}
    cli.get(URL + "/9201")
    assert len(fracttal["gravados"]) == 1


def test_o_ticket_que_cai_na_gravacao_fica_pendente(banco, fracttal, monkeypatch):
    def caiu(wid, tarefa, itens):
        raise api.ConexaoCaiu("Erro de conexão (RPC tasks.save): Connection aborted")
    monkeypatch.setattr(api, "salvar_subtarefas", caiu)
    j = _cliente().post("/os/api/acomp/9201/ticket", json={"ticket": "NOVO-3", "wid": 7}).get_json()
    assert j["ok"] and j["pendente"]
    assert banco[-1]["extra"] == {"ticket": "NOVO-3", "pendente_fracttal": True}
    assert banco[-1]["texto"] == "Ticket alterado: VELHO-1 → NOVO-3" or banco[-1]["texto"] == "Ticket registrado: NOVO-3"


def test_a_volta_que_falha_deixa_pendente_e_a_pagina_abre(banco, fracttal, monkeypatch):
    banco.append({"id": "p", "quando": "2026-12-19T10:00:00-03:00", "os": "9201", "tipo": "ticket",
                  "texto": "Ticket registrado: NOVO-4", "quem": PESSOA[0], "email": "",
                  "extra": {"ticket": "NOVO-4", "pendente_fracttal": True}})
    monkeypatch.setattr(api, "salvar_subtarefas", lambda *a: (_ for _ in ()).throw(api.FracttalError("recusou")))
    r = _cliente().get(URL + "/9201")
    assert r.status_code == 200 and 'value="NOVO-4"' in r.get_data(as_text=True)
    assert obs_store.ticket_pendente_por_os() == {"9201": "NOVO-4"}


def test_o_ticket_gravado_depois_fecha_a_pendencia():
    pend = {"id": "a", "quando": "2026-12-19T10:00:00-03:00", "os": "9201", "tipo": "ticket", "texto": "",
            "extra": {"ticket": "A", "pendente_fracttal": True}}
    depois = {"id": "b", "quando": "2026-12-19T11:00:00-03:00", "os": "9201", "tipo": "ticket",
              "texto": "Ticket alterado: A → B", "extra": {}}
    assert obs_store.ticket_pendente([pend]) == "A"
    assert obs_store.ticket_pendente([pend, depois]) == ""
    assert obs_store.ticket_pendente([depois, pend]) == ""                        # pela hora, não pela ordem da lista
    assert obs_store.ticket_pendente([]) == ""


def test_o_raio_x_mostra_o_ticket_pendente(banco, fracttal, monkeypatch):
    monkeypatch.setattr(acomp_raiox, "_do_cache", lambda folio: (None, []))
    o = {"wid": 7, "titulo": "[Inversor 1.1] - Acompanhamento de chamado Marca", "ativo": "Inversor 1.1",
         "codigo": "TESTE-INVR1.1", "criada": "01/12/2026 12:00", "coluna": "processo", "status": "Em Processo",
         "nota": ""}
    obs = [{"id": "p", "quando": "2026-12-19T10:00:00-03:00", "os": "9201", "tipo": "ticket", "texto": "",
            "extra": {"ticket": "NOVO-5", "pendente_fracttal": True}}]
    assert acomp_raiox.blocos(9201, o, ticket="VELHO-1", obs=obs)["ticket"] == "NOVO-5"
