"""O ticket que o quadro de Garantias já leu não some mais (18/12/2026).

O caso: a analista de chamados viu no quadro (a Tabela, cliente filtrado) quatro OS "Sem ticket · 56 d", e a página de
cada uma mostrava o ticket e observações da semana. A 17480 tinha o ticket gravado pelo Nexus em 27/10. O quadro pedia ao
Fracttal o ticket de cada OS a cada releitura (umas 200, 8 de cada vez, na cota de 200/min da empresa); a OS cuja leitura
o Fracttal recusava ficava sem ticket por 30 min. Levi, na escolha: "Opção 1 completa".
- o ticket lido fica guardado (memória e disco), de toda OS, e a leitura recusada fica com o último lido;
- o ticket já lido só é relido depois de 6 h (as OS sem ticket, a cada releitura): menos pedidos, menos recusa;
- sem leitura nenhuma, vale o ticket que o Nexus registrou nas observações ("Ticket registrado: X");
- abrir a OS (a página do chamado ou o Raio X) põe o ticket lido ali no quadro na hora;
- o Raio X da OS de chamado conta a última observação do chamado na "Última atualização".
Fracttal e banco FALSOS; nomes e números de mentira (o repositório é público)."""
import sys
import time
from datetime import datetime, timedelta, timezone

import pytest

from nexus.torres.oscreator import ponte

if ponte.RAIZ_CLONE not in sys.path:
    sys.path.append(ponte.RAIZ_CLONE)

import api  # noqa: E402 — o api.py do clone
import chamados_obs_store as obs_store  # noqa: E402
from os_web import acomp_raiox, criar_app, rotas, rotas_acomp  # noqa: E402

JWT = "aaa.eyJlbWFpbCI6InRlc3RlQGV4ZW1wbG8uaW52YWxpZCIsImV4cCI6OTk5OTk5OTk5OX0.sig"   # de mentira
URL = "/os/chamados/acompanhamento"
TK = ("acomp_tk", "TODOS")


def _cliente():
    c = criar_app(segredo="teste", testing=True).test_client()
    with c.session_transaction() as s:
        s["jwt"] = JWT
        s["conta"] = {"nome": "Pessoa Teste", "email": "teste@exemplo.invalid", "perfil": ""}
    return c


def _linha(i, folio):
    return {"id": i, "folio": str(folio), "cliente": "Cliente Teste", "usina": "Usina Teste", "ativo": "Inversor 1.1",
            "tipo": "Inversor", "tipo_tarefa": "Administrativa", "note": "",
            "descricao": "[Inversor 1.1] - Acompanhamento de chamado Marca", "status_id": 1,
            "status": api.WO_STATUS.get(1), "data": "2026-10-23T12:00:00", "data_fim": "",
            "atribuido_a": "Analista Teste", "id_atribuido": 900002}


def _limpar():
    with rotas._MEMO_LOCK:
        rotas._MEMO.clear()
    rotas_acomp._RENOVANDO.clear()
    rotas_acomp._ESQUECIDO["em"] = 0.0
    del rotas_acomp._AJUSTES[:]


@pytest.fixture
def banco(monkeypatch):
    lista = []
    monkeypatch.setattr(obs_store, "_linhas", lambda: [])
    monkeypatch.setattr(obs_store.ABA, "inserir", lambda reg: None)
    obs_store._estado.update(lista=lista, lido=time.time(), renovando=False)
    _limpar()
    yield lista
    obs_store._estado.update(lista=None, lido=0.0, renovando=False)
    _limpar()


@pytest.fixture
def fracttal(monkeypatch):
    """9103 (id 1) e 9104 (id 2), abertas. `respostas` é o que o Fracttal dá ao ticket de cada id (None: recusou)."""
    f = {"pedidos": [], "respostas": {1: "TK-1", 2: ""}, "sub": {1: "TK-1", 2: ""}}

    def listar(**k):
        if isinstance(k.get("info"), dict):
            k["info"]["total"] = 2
        return [_linha(1, 9103), _linha(2, 9104)]

    def tickets(ids):
        f["pedidos"].append(sorted(ids))
        return {i: f["respostas"].get(i, "") for i in ids}

    def detalhe(wid):
        return {"folio": {1: 9103, 2: 9104}[wid], "notas": "", "code": "TESTE-INVR1.1",
                "subtarefas": [{"descricao": "Nº do ticket no fornecedor", "resposta": f["sub"][wid],
                                "id_form_item": 11, "id_tarefa": 21, "tipo_id": 1}]}
    monkeypatch.setattr(api, "list_chamados", listar)
    monkeypatch.setattr(api, "tickets_os3_em_massa", tickets)
    monkeypatch.setattr(api, "total_chamados", lambda de=None: 2)
    monkeypatch.setattr(api, "get_os_detalhes", detalhe)
    monkeypatch.setattr(rotas_acomp, "_em_segundo_plano", lambda fn: None)
    return f


def _coluna(h, titulo):
    return h.split("<h2>%s</h2>" % titulo, 1)[1].split('<section class="col', 1)[0]


def _envelhecer_os_tickets(segundos):
    with rotas._MEMO_LOCK:
        q, v = rotas._MEMO[TK]
        rotas._MEMO[TK] = (q - segundos, {i: (t - segundos, x) for i, (t, x) in v.items()})


def test_o_ticket_lido_fica_guardado_e_so_e_relido_depois_de_6_h(banco, fracttal):
    cli = _cliente()
    cli.get(URL)
    assert fracttal["pedidos"] == [[1, 2]]
    assert rotas._MEMO[TK][1][1][1] == "TK-1"                       # a aberta também fica guardada
    cli.get(URL + "?atualizar=1")
    assert fracttal["pedidos"][-1] == [2]                            # só a que está sem ticket vai ao Fracttal
    _envelhecer_os_tickets(6 * 3600 + 1)
    cli.get(URL + "?atualizar=1")
    assert fracttal["pedidos"][-1] == [1, 2]


def test_a_leitura_recusada_fica_com_o_ultimo_ticket(banco, fracttal):
    cli = _cliente()
    cli.get(URL)
    _envelhecer_os_tickets(6 * 3600 + 1)
    fracttal["respostas"] = {1: None, 2: None}                       # o Fracttal recusou as duas
    h = cli.get(URL + "?atualizar=1").get_data(as_text=True)
    assert "TK-1" in _coluna(h, "Ticket aberto") and "9103" not in _coluna(h, "Chegaram")
    assert "9104" in _coluna(h, "Chegaram")                         # a que nunca teve ticket segue sem


def test_sem_leitura_nenhuma_vale_o_ticket_registrado_pelo_nexus(banco, fracttal):
    banco.append({"id": "a", "quando": "2026-10-27T15:54:00-03:00", "os": "9103", "ativo": "", "tipo": "ticket",
                  "texto": "Ticket registrado: 28346", "quem": "", "email": "", "extra": {}})
    banco.append({"id": "b", "quando": "2026-10-28T15:54:00-03:00", "os": "9104", "ativo": "", "tipo": "ticket",
                  "texto": "Ticket alterado: X-1 → X-2", "quem": "", "email": "", "extra": {}})
    fracttal["respostas"] = {1: None, 2: ""}                         # 1 recusada; 2 lida e vazia no Fracttal
    h = _cliente().get(URL).get_data(as_text=True)
    assert "28346" in _coluna(h, "Ticket aberto")
    assert "9104" in _coluna(h, "Chegaram") and "X-2" not in h       # o Fracttal disse vazio: vale o Fracttal


def test_o_ultimo_ticket_registrado_pelo_texto():
    obs = [{"os": "9", "quando": "2026-10-01", "tipo": "ticket", "texto": "Ticket registrado: A", "extra": {}},
           {"os": "9", "quando": "2026-10-03", "tipo": "ticket", "texto": "Ticket alterado: A → B – 2", "extra": {}},
           {"os": "9", "quando": "2026-10-02", "tipo": "obs", "texto": "Ticket registrado: Z", "extra": {}}]
    assert obs_store.ticket_registrado(obs) == "B – 2"
    assert obs_store.ticket_registrado([]) == ""


def test_abrir_a_os_poe_o_ticket_no_quadro(banco, fracttal):
    fracttal["respostas"] = {1: None, 2: ""}
    cli = _cliente()
    h = cli.get(URL).get_data(as_text=True)
    assert "9103" in _coluna(h, "Chegaram")
    cli.get(URL + "/9103")                                           # a página lê a subtarefa: TK-1
    h = cli.get(URL).get_data(as_text=True)
    assert "TK-1" in _coluna(h, "Ticket aberto") and len(fracttal["pedidos"]) == 1


def test_o_raio_x_poe_o_ticket_lido_no_quadro(banco, fracttal, monkeypatch):
    fracttal["respostas"] = {1: None, 2: ""}
    cli = _cliente()
    cli.get(URL)
    o = {"wid": 1, "titulo": "[Inversor 1.1] - Acompanhamento de chamado Marca", "ativo": "Inversor 1.1",
         "codigo": "TESTE-INVR1.1", "criada": "23/10/2026 12:00", "coluna": "processo", "status": "Em Processo",
         "nota": ""}
    with criar_app(segredo="teste", testing=True).test_request_context():
        acomp_raiox.blocos(9103, o, ticket="TK-RX", obs=[])
    h = cli.get(URL).get_data(as_text=True)
    assert "TK-RX" in _coluna(h, "Ticket aberto") and len(fracttal["pedidos"]) == 1


def test_o_raio_x_devolve_a_ultima_observacao_do_chamado(banco, fracttal, monkeypatch):
    monkeypatch.setattr(acomp_raiox, "_do_cache", lambda folio: (None, []))
    o = {"wid": 1, "titulo": "[Inversor 1.1] - Acompanhamento de chamado Marca", "ativo": "Inversor 1.1",
         "codigo": "TESTE-INVR1.1", "criada": "23/10/2026 12:00", "coluna": "processo", "status": "Em Processo",
         "nota": ""}
    obs = [{"id": "a", "quando": "2026-12-03T10:00:00-03:00", "os": "9103", "tipo": "obs", "texto": "x", "extra": {}},
           {"id": "b", "quando": "2026-12-17T11:19:00-03:00", "os": "9103", "tipo": "obs", "texto": "y", "extra": {}},
           {"id": "c", "quando": "2026-12-18T09:00:00-03:00", "os": "9103", "tipo": "local", "texto": "z",
            "extra": {"por": "levantamento"}}]
    ch = acomp_raiox.blocos(9103, o, ticket=None, obs=obs)
    assert ch["ultima_obs"] == "2026-12-17T11:19:00-03:00"


def test_a_ultima_atualizacao_do_raio_x_conta_a_observacao_do_chamado():
    from nexus.torres import engenharia as E
    BRT = timezone(timedelta(hours=-3))
    agora = datetime(2026, 12, 18, 10, 0, tzinfo=BRT)
    o = {"coluna": "processo", "dias": -21, "programada": "27/11/2026", "criada_iso": "2026-11-27T19:00:00+00:00",
         "atividade_iso": "2026-12-04T12:00:00+00:00", "prioridade_fracttal": ""}
    sem = E._faixa_da_os(o, {}, agora)[3]
    assert sem["valor"] == "há 14 dias"
    com = E._faixa_da_os(o, {}, agora, extra=[(datetime(2026, 12, 17, 9, 0, tzinfo=BRT),
                                               "a última observação do chamado")])[3]
    assert com["valor"] == "há 1 dia" and com["nota"] == [("a última observação do chamado", False)]
    # sem ler o livro da Engenharia, a observação do chamado ainda diz a data
    assert E._faixa_da_os(o, {}, agora, sem_livro=True, extra=[(datetime(2026, 12, 17, 9, 0, tzinfo=BRT),
                                                                  "a última observação do chamado")])[3]["valor"] == \
        "há 1 dia"
