"""A decisão da PT entregue ao App pelo Nexus (08/12/2026). Desde 04/12 o App não lia o banco (403 por IP) e a PT assinada
no Nexus ficava "aguardando" lá: um Responsável UFV mandou o print em 07/12 ("as PT estão assinadas e não saem da
lista"). O que estes testes seguram: a decisão vai ao App logo depois de gravada no banco, com as linhas da janela no
formato do livro e a assinatura HMAC; o Não autorizo também vai; o App fora do ar não desfaz a decisão; o 0 desliga; a
volta de 10 min só entrega quando alguma decisão tem a PT ainda esperando, e a recusada pelo App não volta. App falso,
banco falso e nomes de mentira."""
import io
import json
import urllib.error
from datetime import datetime, timedelta, timezone

import pytest

from nexus.casca import relatos_app as R
from nexus.campo import decisao_pt as DP
from nexus.campo import pt_entrega as PE
from test_campo_pt_desenho import FORM, _cliente, _decisoes, pasta  # noqa: F401 (fixture)
from test_campo_pt_assinar import com_responsavel  # noqa: F401 (fixture)
from test_campo_visao import ASSINATURA_PNG, CHAVE, banco  # noqa: F401 (fixture)


class _App:
    """O App falso: a rota da assinatura responde ok; a das decisões responde `status` e guarda o que o banco tinha na
    hora em que a entrega chegou."""
    def __init__(self, banco, status=200):
        self.banco, self.status, self.decisoes, self.assinaturas = banco, status, [], []

    def __call__(self, req, timeout=None):
        corpo = json.loads(req.data.decode("utf-8"))
        if req.full_url.endswith("/assinatura-aprovador"):
            self.assinaturas.append(corpo)
            return io.BytesIO(b'{"ok": true}')
        self.decisoes.append({"url": req.full_url, "chave": req.get_header("X-nexus-chave"), "corpo": corpo,
                              "no_banco": _decisoes(self.banco), "timeout": timeout})
        if self.status != 200:
            raise urllib.error.HTTPError(req.full_url, self.status, "erro", {}, io.BytesIO(b'{"erro": "sem a rota"}'))
        return io.BytesIO(json.dumps({"ok": True, "resumo": {"aplicadas": 1}}).encode("utf-8"))


@pytest.fixture
def app_campo(app, com_responsavel, monkeypatch):
    app.config["NEXUS_APP_RELATOS_CHAVE"] = "k" * 40
    falso = _App(com_responsavel)
    monkeypatch.setattr(R, "_abrir", falso)
    PE.ULTIMA.clear()
    return falso


def test_a_decisao_vai_ao_app_logo_depois_de_gravada(app, com_responsavel, pasta, app_campo):
    _cliente(app).post("/os/_nexus/pt/PT-1/decidir", data=dict(FORM, decisao="de_acordo", assinatura_png=ASSINATURA_PNG))
    assert _decisoes(com_responsavel) == [("PT-1", "de_acordo")]
    [e] = app_campo.decisoes
    assert e["url"].endswith("/app/nexus/pt/decisoes") and e["chave"] == "k" * 40
    assert e["no_banco"] == [("PT-1", "de_acordo")]                 # o banco primeiro: a entrega não é a fonte
    assert e["corpo"]["versao"] == 1
    [linha] = e["corpo"]["linhas"]
    assert set(linha) == set(DP.CAB)
    assert (linha["pt"], linha["codigo_ativo"], linha["decisao"]) == ("PT-1", "THPN-ALT100-INVR1", "de_acordo")
    assert linha["assinatura"] == DP.assinatura(linha, CHAVE)        # o App confere a mesma conta (regra 0)
    assert PE.ULTIMA["ok"] is True and PE.ULTIMA["resumo"] == {"aplicadas": 1}
    assert e["timeout"] == PE.ENTREGA_TIMEOUT_S >= 30                 # por trás: espera o App lento, não manda de novo


def test_o_nao_autorizo_tambem_vai_ao_app(app, com_responsavel, pasta, app_campo):
    _cliente(app).post("/os/_nexus/pt/PT-1/decidir", data=dict(FORM, decisao="negada", motivo="Falta o bloqueio"))
    [e] = app_campo.decisoes
    assert [(x["pt"], x["decisao"]) for x in e["corpo"]["linhas"]] == [("PT-1", "negada")]
    assert app_campo.assinaturas == []


def test_o_app_fora_nao_desfaz_a_decisao(app, com_responsavel, pasta, app_campo):
    app_campo.status = 404
    c = _cliente(app)
    r = c.post("/os/_nexus/pt/PT-1/decidir", data=dict(FORM, decisao="negada", motivo="Falta o bloqueio"))
    assert r.status_code == 302 and _decisoes(com_responsavel) == [("PT-1", "negada")]
    assert PE.ULTIMA["ok"] is False and "sem a rota" in PE.ULTIMA["erro"]


def test_o_zero_desliga_a_entrega(app, com_responsavel, pasta, app_campo):
    app.config["NEXUS_PT_DECISAO_APP"] = "0"
    _cliente(app).post("/os/_nexus/pt/PT-1/decidir", data=dict(FORM, decisao="negada", motivo="Falta o bloqueio"))
    assert _decisoes(com_responsavel) == [("PT-1", "negada")] and app_campo.decisoes == []


AGORA = datetime(2026, 12, 8, 15, 0, tzinfo=timezone.utc)


def _linha(pt, dias, cod="A1", decisao="de_acordo"):
    return {"decidida_em": (AGORA - timedelta(days=dias)).strftime("%Y-%m-%dT%H:%M:%SZ"), "data_id": 20261201,
            "pt": pt, "os": "100", "usina_id": 7, "decisao": decisao, "motivo": "", "decidida_por_hmac": "a" * 24,
            "login": "Nexus", "origem": "Nexus", "codigo_ativo": cod, "assinatura": "x", "extra": "fora do contrato"}


def test_so_vai_a_janela_de_8_dias_com_as_colunas_do_contrato():
    linhas = [_linha("PT-9", 9), _linha("PT-1", 1), dict(_linha("PT-2", 1), decidida_em="ontem")]
    rec = PE.recentes(linhas, AGORA)
    assert [x["pt"] for x in rec] == ["PT-1"] and set(rec[0]) == set(DP.CAB)


def test_pendente_e_a_decisao_com_a_pt_ainda_esperando_e_nao_recusada():
    linhas = [_linha("PT-1", 1), _linha("PT-2", 1), _linha("PT-3", 1), _linha("PT-4", 2)]
    decidida_em_pt3 = linhas[2]["decidida_em"]
    aguardando = [
        {"numero": "PT-1", "codigo": "A1", "situacao": "aguardando"},                       # o técnico espera
        {"numero": "PT-2", "codigo": "B9", "situacao": "aguardando"},                       # outra linha da PT
        {"numero": "PT-3", "codigo": "A1", "situacao": "aguardando", "nexus_app": "recusada",
         "nexus_app_em": decidida_em_pt3},                                                   # o App já disse não
        {"numero": "PT-5", "codigo": "A1", "situacao": "aguardando"},                       # sem decisão do Nexus
    ]
    assert [d["pt"] for d in PE.pendentes(linhas, aguardando)] == ["PT-1"]


def test_a_volta_de_10_min_so_entrega_com_pt_esperando(app, com_responsavel, pasta, app_campo, monkeypatch):
    _cliente(app).post("/os/_nexus/pt/PT-1/decidir", data=dict(FORM, decisao="negada", motivo="Falta o bloqueio"))
    assert len(app_campo.decisoes) == 1
    with app.app_context():
        # o App ainda não aplicou: a PT segue "aguardando" no livro dele, e a volta entrega de novo
        r = PE.uma_volta(app.config)
        assert r["pendentes"] == 1 and r["ok"] is True and len(app_campo.decisoes) == 2
        # aplicada (a PT saiu do aguardando), a volta não manda nada
        monkeypatch.setattr(PE, "pendentes", lambda linhas, aguardando: [])
        assert PE.uma_volta(app.config) == {"ok": True, "pendentes": 0} and len(app_campo.decisoes) == 2


def test_a_chave_esta_nas_chaves_do_nexus_e_no_env():
    from nexus import config
    from nexus.auth import chaves
    assert "NEXUS_PT_DECISAO_APP" in config.OPCIONAIS
    item = chaves.CHAVES["NEXUS_PT_DECISAO_APP"]
    assert [v for v, _r in item["escolha"]] == ["1", "0"]
    assert item["conferir"]("1").startswith("1:") and item["conferir"]("0").startswith("0:")
    with pytest.raises(chaves.Recusada):
        item["conferir"]("sim")


def test_sem_a_chave_do_app_nada_sai(app, com_responsavel, pasta, monkeypatch):
    chamadas = []
    monkeypatch.setattr(R, "_abrir", lambda req, timeout=None: chamadas.append(req))
    app.config.pop("NEXUS_APP_RELATOS_CHAVE", None)
    _cliente(app).post("/os/_nexus/pt/PT-1/decidir", data=dict(FORM, decisao="negada", motivo="Falta o bloqueio"))
    assert _decisoes(com_responsavel) == [("PT-1", "negada")] and chamadas == []
    with app.app_context():
        assert PE.uma_volta(app.config) == {"desligado": True}


def test_o_contrato_volta_ao_app_como_json(app):
    """A célula que o banco devolve tipada (data, número) vai como valor do JSON, nunca quebra a entrega."""
    assert PE._celula(datetime(2026, 12, 8)) == "2026-12-08 00:00:00" and PE._celula(21607) == 21607
    assert PE._celula(None) is None
