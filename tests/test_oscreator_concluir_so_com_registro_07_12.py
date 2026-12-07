"""A OS só fecha com o registro de execução (07/12/2026, Levi: "Aconteceram vários casos de OSs que foram finalizadas sem
nenhum início e isso fudeu muito o KPI do time de PCM. Gostaria que não fosse possível concluir OSs nesse estado, só deixa
se tiver um início e fim da tarefa"). A trava mora na conclusão (`os_estado.concluir_os_checado`: o card, o Finalizar de
Garantias e o das ETMs passam por ela) e confere no Fracttal; o diálogo do Concluir diz qual tarefa falta e trava o botão.
O Fracttal é de mentira; nada vai à rede."""
import re

import pytest
from test_oscreator_card_tarefas import JWT, WID, Fracttal, _card, _item, _tarefa  # noqa: F401

from os_web import criar_app  # noqa: E402

import api  # noqa: E402 — o api.py do clone (o import acima pôs o clone no caminho)

INI, FIM = "2026-12-01T09:00:00", "2026-12-01T10:30:00"


@pytest.mark.parametrize("tarefas, ok, faltam", [
    ([_tarefa(1, INI, FIM), _tarefa(2, INI, FIM)], True, []),
    ([_tarefa(1, INI, FIM), _tarefa(2)], False, [("Coleta de dados de geração", "início e fim")]),
    ([_tarefa(1, None, FIM)], False, [("Coleta de dados de geração", "início")]),
    ([_tarefa(1, INI, None)], False, [("Coleta de dados de geração", "fim")]),
    ([_tarefa(1, "None", FIM)], False, [("Coleta de dados de geração", "início")]),
])
def test_a_conferencia_le_o_inicio_e_o_fim_de_cada_tarefa(monkeypatch, tarefas, ok, faltam):
    monkeypatch.setattr(api, "_rpc_call", Fracttal(tarefas, []).rpc)
    chk = api.checar_inicio_e_fim(WID)
    assert chk["ok"] is ok and chk["faltam"] == faltam and chk["lido"] is True


def test_sem_o_registro_a_os_nao_fecha_e_o_fracttal_nao_e_chamado(monkeypatch):
    monkeypatch.setattr(api, "_rpc_call", Fracttal([_tarefa(1, INI, FIM), _tarefa(2)], []).rpc)
    fechou = []
    monkeypatch.setattr(api, "concluir_os", lambda wid: fechou.append(wid) or {"ok": True})
    r = api.concluir_os_checado(WID)
    assert r["ok"] is False and r["sem_registro"] and fechou == []
    assert "1 das 2 tarefas está sem o registro de execução" in r["msg"] and "sem início e fim" in r["msg"]
    assert "Nada foi feito" in r["msg"]


def test_sem_conseguir_conferir_tambem_nao_fecha(monkeypatch):
    def fora(*a, **k):
        raise api.FracttalError("Fracttal fora")
    monkeypatch.setattr(api, "_rpc_call", fora)
    fechou = []
    monkeypatch.setattr(api, "concluir_os", lambda wid: fechou.append(wid) or {"ok": True})
    r = api.concluir_os_checado(WID)
    assert r["ok"] is False and fechou == [] and "Não consegui conferir" in r["msg"]


def test_com_inicio_e_fim_em_todas_fecha(monkeypatch):
    monkeypatch.setattr(api, "_rpc_call", Fracttal([_tarefa(1, INI, FIM), _tarefa(2, INI, FIM)], []).rpc)
    fechou = []
    monkeypatch.setattr(api, "concluir_os", lambda wid: fechou.append(wid) or {"ok": True})
    r = api.concluir_os_checado(WID)
    assert r.get("ok") is not False and fechou == [WID]


def test_o_concluir_do_card_recusa_com_o_recado(monkeypatch):
    monkeypatch.setattr(api, "_rpc_call", Fracttal([_tarefa(1)], []).rpc)
    fechou = []
    monkeypatch.setattr(api, "concluir_os", lambda wid: fechou.append(wid) or {"ok": True})
    c = criar_app(segredo="teste", testing=True).test_client()
    with c.session_transaction() as s:
        s["jwt"] = JWT
        s["conta"] = {"nome": "Pessoa Teste", "email": "teste@exemplo.invalid", "perfil": ""}
    r = c.post("/os/api/os/%d/concluir" % WID, json={"folio": 15900})
    assert r.status_code >= 400 and "sem o registro de execução" in r.get_json()["erro"] and fechou == []


def _dialogo(html):
    return html.split('<template data-dlg="concluir">', 1)[1].split("</template>", 1)[0]


def test_o_dialogo_trava_o_botao_e_leva_ao_registro(monkeypatch):
    tarefas = [_tarefa(1, INI, FIM), _tarefa(2, INI)]
    monkeypatch.setattr(api, "_rpc_call", Fracttal(tarefas, [_item(k, n, feito=True) for k in (1, 2) for n in (1, 2)]).rpc)
    dlg = _dialogo(_card())
    assert "Não dá para concluir ainda:" in dlg and "sem fim" in dlg
    assert re.search(r'data-conf="concluir" disabled', dlg)
    assert 'data-fazer="%d"' % (70000 + 2) in dlg and "Registrar execução" in dlg


def test_com_o_registro_completo_o_dialogo_e_o_de_sempre(monkeypatch):
    tarefas = [_tarefa(1, INI, FIM)]
    monkeypatch.setattr(api, "_rpc_call", Fracttal(tarefas, [_item(1, n, feito=True) for n in (1, 2)]).rpc)
    dlg = _dialogo(_card())
    assert "Não dá para concluir ainda" not in dlg and not re.search(r'data-conf="concluir" disabled', dlg)
