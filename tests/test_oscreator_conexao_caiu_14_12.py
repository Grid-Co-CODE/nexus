"""A conexão com o Fracttal que cai no meio do pedido (14/12/2026).

O caso: numa tarde, o servidor do Nexus passou a ter a conexão com o Fracttal derrubada de vez em quando ("Connection
aborted", "Connection reset by peer"), em ~1 de cada 7 pedidos. Do PC e do App de Campo, o Fracttal respondia normal. Uma
pessoa do PCM pediu duas solicitações (um ativo cada) na Nova solicitação: na 1ª vez as duas falharam, na 2ª uma foi criada
e a outra voltou "Erro de conexão (RPC requests.requests_insert)". Conferido no Fracttal: as que falharam não tinham sido
criadas (a conexão caiu antes de o Fracttal gravar).

O que estes testes seguram:
- a LEITURA que caiu tenta de novo uma vez, sozinha (ler duas vezes não muda nada no Fracttal);
- a GRAVAÇÃO que caiu não repete sozinha: repetir às cegas pode gravar duas vezes;
- o tempo esgotado não repete (seriam 45 s duas vezes);
- a solicitação que caiu é conferida no Fracttal antes de ser pedida de novo: achada, vale a achada (não duplica);
  não achada, cria de novo; sem como conferir, não cria de novo e diz para conferir.

O Fracttal é de mentira e a rede está proibida. Nomes de mentira."""
import sys
from datetime import datetime, timedelta, timezone

import pytest
import requests

from nexus.torres.oscreator import ponte

if ponte.RAIZ_CLONE not in sys.path:
    sys.path.append(ponte.RAIZ_CLONE)

import api  # noqa: E402 — o api.py do clone

ATIVO = {"id": 4100, "code": "TST-SKID1", "description": "SKID 1", "parent_description": "// Cliente X/ Usina Teste/"}
DESC = "[SKID 1] - [USINA TESTE] - Inspeção dos ventiladores"
CAIU = requests.ConnectionError("('Connection aborted.', ConnectionResetError(104, 'Connection reset by peer'))")


class _Resp:
    status_code, text = 200, ""

    def __init__(self, result):
        self._result = result

    def json(self):
        return [{"result": self._result}]


class Fracttal:
    """O /rpc/proxy de mentira: `roteiro[metodo]` é a lista do que cada chamada daquele método faz, na ordem (uma exceção
    é levantada; o resto é o `result`). A última se repete."""

    def __init__(self, **roteiro):
        self.roteiro = {k.replace("__", "."): list(v) for k, v in roteiro.items()}
        self.chamadas = []

    def post(self, url, headers=None, json=None, timeout=None):
        metodo = json[0]["method"]
        self.chamadas.append(metodo)
        fila = self.roteiro[metodo]
        passo = fila.pop(0) if len(fila) > 1 else fila[0]
        if isinstance(passo, BaseException):
            raise passo
        return _Resp(passo)

    def quantas(self, metodo):
        return self.chamadas.count(metodo)


@pytest.fixture
def fracttal(monkeypatch):
    def montar(**roteiro):
        f = Fracttal(**roteiro)
        monkeypatch.setattr(api.requests, "post", f.post)
        return f
    monkeypatch.setattr(api, "_rpc_headers", lambda: {})
    monkeypatch.setattr(api, "ESPERA_RECONEXAO_S", 0)
    monkeypatch.setattr(api, "_current_user_info", lambda: (7, 99, "Pessoa Teste"))
    monkeypatch.setattr(api, "current_user_name", lambda: "Pessoa Teste")
    return montar


def _agora_fracttal(menos_min=0):
    return (datetime.now(timezone.utc) - timedelta(minutes=menos_min)).strftime("%Y-%m-%dT%H:%M:%S")


def _linha(id_code, menos_min=1, desc=DESC, id_item=ATIVO["id"]):
    return {"id_code": id_code, "id_item": id_item, "description": desc, "date": _agora_fracttal(menos_min)}


# ── o pedido cru ─────────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_leitura_que_caiu_tenta_de_novo_uma_vez(fracttal):
    f = fracttal(requests__requests_list=[CAIU, {"data": [1, 2]}])
    assert api._rpc_call("requests.requests_list", {}) == {"data": [1, 2]}
    assert f.quantas("requests.requests_list") == 2


def test_a_leitura_que_caiu_duas_vezes_diz_que_a_conexao_caiu(fracttal):
    f = fracttal(requests__requests_list=[CAIU])
    with pytest.raises(api.ConexaoCaiu, match="Erro de conexão"):
        api._rpc_call("requests.requests_list", {})
    assert f.quantas("requests.requests_list") == 2
    assert issubclass(api.ConexaoCaiu, api.FracttalError)      # quem já pega o FracttalError segue pegando


def test_a_gravacao_que_caiu_nao_repete_sozinha(fracttal):
    f = fracttal(tasks__tasks_update=[CAIU, {"success": True}])
    with pytest.raises(api.ConexaoCaiu):
        api._rpc_call("tasks.tasks_update", {})
    assert f.quantas("tasks.tasks_update") == 1


def test_o_tempo_esgotado_nao_repete(fracttal):
    f = fracttal(requests__requests_list=[requests.ConnectTimeout("tempo"), {"data": []}])
    with pytest.raises(api.FracttalError) as e:
        api._rpc_call("requests.requests_list", {})
    assert not isinstance(e.value, api.ConexaoCaiu)
    assert f.quantas("requests.requests_list") == 1


# ── a solicitação ────────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_solicitacao_que_caiu_e_nao_foi_criada_e_pedida_de_novo(fracttal):
    f = fracttal(requests__requests_insert=[CAIU, {"success": True, "data": {"id_code": 4942}}],
                 requests__requests_list=[{"data": [_linha(4930, desc="outra coisa")]}])
    assert api.create_solicitacao(ATIVO, DESC, 3)["id_code"] == 4942
    assert f.quantas("requests.requests_insert") == 2
    assert f.quantas("requests.requests_list") == 1


def test_a_solicitacao_que_caiu_mas_foi_criada_nao_duplica(fracttal):
    f = fracttal(requests__requests_insert=[CAIU, {"success": True, "data": {"id_code": 9999}}],
                 requests__requests_list=[{"data": [_linha(4941)]}])
    assert api.create_solicitacao(ATIVO, DESC, 3)["id_code"] == 4941
    assert f.quantas("requests.requests_insert") == 1


def test_a_igual_de_outro_dia_ou_de_outro_ativo_nao_conta(fracttal):
    f = fracttal(requests__requests_insert=[CAIU, {"success": True, "data": {"id_code": 4942}}],
                 requests__requests_list=[{"data": [_linha(4800, menos_min=60 * 48), _linha(4801, id_item=5555)]}])
    assert api.create_solicitacao(ATIVO, DESC, 3)["id_code"] == 4942
    assert f.quantas("requests.requests_insert") == 2


def test_sem_como_conferir_nao_cria_de_novo_e_manda_conferir(fracttal):
    f = fracttal(requests__requests_insert=[CAIU, {"success": True, "data": {"id_code": 4942}}],
                 requests__requests_list=[CAIU])
    with pytest.raises(api.FracttalError, match="confira no Histórico de solicitações"):
        api.create_solicitacao(ATIVO, DESC, 3)
    assert f.quantas("requests.requests_insert") == 1


def test_caiu_duas_vezes_conferida_e_nao_criada_diz_claro(fracttal):
    f = fracttal(requests__requests_insert=[CAIU], requests__requests_list=[{"data": []}])
    with pytest.raises(api.FracttalError) as e:
        api.create_solicitacao(ATIVO, DESC, 3)
    msg = str(e.value)
    assert "não foi criada" in msg and "Connection aborted" not in msg
    assert f.quantas("requests.requests_insert") == 2 and f.quantas("requests.requests_list") == 2


def test_no_lote_a_que_caiu_nao_derruba_a_outra(fracttal):
    outro = dict(ATIVO, id=4101, code="TST-SKID2", description="SKID 2")
    f = fracttal(requests__requests_insert=[{"success": True, "data": {"id_code": 4941}}, CAIU, CAIU],
                 requests__requests_list=[{"data": []}])
    res = api.create_solicitacoes_bulk([outro, ATIVO], DESC, 3)
    assert [r["ok"] for r in res] == [True, False]
    assert res[0]["id_code"] == 4941 and "não foi criada" in res[1]["erro"]
