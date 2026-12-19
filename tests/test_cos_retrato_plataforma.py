"""O retrato do COS para a plataforma (18/12/2026, `nexus/performance/cos_retrato.py`).

Levi: "Por que tantas usinas estão como sem comunicação, sendo que a gente tem elas na porra do COS também?". A plataforma
decidia só pela API PV; o Nexus passa a mandar a ela, de 120 em 120 s, o retrato das usinas do COS, pela MESMA cópia da
geração que o Monitoramento lê. Aqui: o formato da linha, a chave (o vetor do contrato), cada condição que deixa o laço
inerte, a falha que não derruba, no máximo uma leitura do Andamento por volta e, com `PLATAFORMA_REPO`, a conversa com o
lado de lá. Nada vai à rede: o Andamento e a plataforma são dublês, e os dados são fictícios."""
import ast
import io
import json
import os
import threading
from datetime import datetime, timedelta
from pathlib import Path

import pytest
import requests
from requests.adapters import BaseAdapter
from requests.structures import CaseInsensitiveDict

from nexus.config import OPCIONAIS
from nexus.cos import andamento as AND
from nexus.cos import monitoramento as MON
from nexus.performance import cos_retrato as CR

SSO = "c" * 40
VETOR = "7a3c9d5c1317515f2e3b3082ff81b727f349a4e40505373233124a7d5446d30a"
PLATAFORMA = "https://plataforma.exemplo.test"
AGORA = AND.instante("2026-12-18T14:05:00-03:00")


@pytest.fixture(autouse=True)
def _limpo(monkeypatch):
    """Cada teste começa sem cópia do Andamento, com o estado e o laço do retrato zerados."""
    AND.limpar_cache()
    monkeypatch.setattr(CR, "_LACO", {"thread": None, "parar": threading.Event()})
    monkeypatch.setattr(CR, "_ESTADO", dict({k: None for k in CR._ESTADO}, ligado=False, status="", voltas=0))
    monkeypatch.setattr(CR, "_LOGADO", {"ultimo": None})
    yield
    AND.limpar_cache()


@pytest.fixture
def pronta(app):
    """Tudo o que o servidor tem: a chave do Andamento, a NEXUS_SSO_CHAVE e o endereço da plataforma."""
    app.config.update(NEXUS_COS_ANDAMENTO_URL="http://andamento.exemplo:3002",
                      NEXUS_COS_ANDAMENTO_CHAVE="chave-de-teste-do-andamento",
                      NEXUS_SSO_CHAVE=SSO, NEXUS_PLATAFORMA_URL=PLATAFORMA)
    return app


def _u(id_, codigo, nome, cliente, kw=812.4, chave="GERANDO", texto="Gerando", fonte="SCADA", **mudar):
    u = {"id": id_, "fonte": fonte, "usina_codigo": codigo, "nome": nome, "sub_usina": None, "cliente": cliente,
         "kw": kw, "inversores_online": 9, "inversores_total": 10, "situacao": {"chave": chave, "texto": texto},
         "lido_em": "2026-12-18T17:04:20.000Z", "minutos_atras": 0, "fresca": True, "tem_curva": True}
    u.update(mudar)
    return u


ALARME = {"motivo": "PAROU", "texto": "1 de 10 inversores sem gerar (INV03)", "desde_min": 42, "inversores_fora": 1,
          "total_inversores": 10, "extra": "fica de fora"}


def _geracao(usinas=None):
    return {"versao": 1, "gerado_em": "2026-12-18T14:04:51-03:00",
            "fontes": {"scada": {"configurado": True, "ok": True}},
            "usinas": usinas if usinas is not None else [
                _u("scada-a1", "EX-UM100", "Usina Exemplo Um", "Cliente A", alarme=ALARME),
                _u("scada-b1", "EX-DOIS100", "Usina Exemplo Dois", "Cliente A", kw=None, chave="SEM_COMUNICACAO",
                   texto="Sem comunicação", fresca=False, minutos_atras=95, lido_em="2026-12-18T12:30:00-03:00"),
                _u("sunop-mro100", "EX-MRO100", "Usina Exemplo SunOP", "Cliente B", kw=300, fonte="SUNOP", sub_usina=2),
                _u("solaredge-x1", "EX-SE100", "Usina Exemplo SolarEdge", "Cliente C", fonte="SOLAREDGE", lido_em=None),
                # a assistida sem cliente na Ronda COS: o cliente vem do Monitoramento (`CLIENTE_SEM_CADASTRO`)
                _u("scada-noig", None, "Nova Iguaçu 2.1", None, chave="STANDBY", texto="Standby"),
            ]}


def _leitura(dados, lido_em=1797613491.0, erro="", velha=False):
    return AND.Leitura("", dados, lido_em=lido_em, erro=erro, velha=velha)


def _andamento(monkeypatch, resposta):
    """Troca o pedido ao Andamento (o `_pedir` de toda leitura); devolve a lista dos caminhos pedidos."""
    pedidos = []

    def pedir(f, caminho, timeout=AND.TIMEOUT_S):
        pedidos.append(caminho)
        if isinstance(resposta, Exception):
            raise resposta
        return resposta
    monkeypatch.setattr(AND, "_pedir", pedir)
    return pedidos


class _Resposta:
    def __init__(self, status, corpo=None):
        self.status_code, self._corpo = status, corpo

    def json(self):
        if self._corpo is None:
            raise ValueError("sem JSON")
        return self._corpo


class _Sessao:
    """A plataforma de mentira: guarda cada POST e responde o que mandarem (uma resposta ou uma exceção)."""

    def __init__(self, *respostas):
        self.respostas, self.posts = list(respostas), []

    def post(self, url, **kw):
        self.posts.append(dict(kw, url=url))
        r = self.respostas.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def _ok(n=5):
    return _Resposta(200, {"ok": True, "usinas": n})


# ── a chave ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_contrato_e_o_vetor_da_chave():
    assert CR.ROTULO == b"nexus/cos/retrato/v1" and CR.VERSAO == 1 and CR.CAMINHO == "/api/cos/retrato"
    assert CR.chave({"NEXUS_SSO_CHAVE": SSO}) == VETOR
    assert CR.chave({"NEXUS_SSO_CHAVE": "  " + SSO + " "}) == VETOR          # o espaço em volta não conta (o passe também)


def test_sem_a_sso_ou_com_ela_curta_nao_ha_chave():
    assert CR.chave({}) == "" and CR.chave({"NEXUS_SSO_CHAVE": ""}) == ""
    assert CR.chave({"NEXUS_SSO_CHAVE": "c" * 31}) == ""                     # menos de 32: vale como ausente, nos dois lados
    assert CR.chave({"NEXUS_SSO_CHAVE": "c" * 32}) != ""


def test_a_chave_e_outra_que_a_da_recoleta_com_a_mesma_sso():
    from nexus.performance.coletas import servico
    assert CR.chave({"NEXUS_SSO_CHAVE": SSO}) != servico.chave_recoleta({"NEXUS_SSO_CHAVE": SSO})


# ── o corpo ───────────────────────────────────────────────────────────────────────────────────────────────────────────
CAMPOS = {"id", "fonte", "codigo", "nome", "sub_usina", "cliente", "kw", "inversores_online", "inversores_total",
          "situacao", "situacao_chave", "grupo", "tom", "fresca", "lido_em", "minutos_atras", "alarme"}


def test_o_corpo_e_a_linha_no_formato_do_contrato():
    c = CR.montar(_leitura(_geracao()), AGORA)
    assert c["versao"] == 1 and c["gerado_em"] == "2026-12-18T14:05:00"
    assert c["copia_lida_em"] == datetime.fromtimestamp(1797613491.0, AND._BRT).strftime("%Y-%m-%dT%H:%M:%S")
    assert c["velha"] is False and c["erro"] is None
    assert [x["id"] for x in c["usinas"]] == ["scada-a1", "scada-b1", "sunop-mro100", "solaredge-x1", "scada-noig"]
    for x in c["usinas"]:
        assert set(x) == CAMPOS, x["id"]
    um, dois, sunop, se, noig = c["usinas"]
    # o inversor desligado com a usina gerando: o grupo do Monitoramento, e o alarme reduzido (o campo a mais sai)
    assert um["situacao_chave"] == "GERANDO" and um["grupo"] == "inversor" and um["tom"] == "critico"
    assert um["alarme"] == {"motivo": "PAROU", "texto": "1 de 10 inversores sem gerar (INV03)", "desde_min": 42,
                            "inversores_fora": 1, "total_inversores": 10}
    # o lido_em do Andamento em UTC vira Brasília, sem fuso
    assert um["lido_em"] == "2026-12-18T14:04:20" and um["fonte"] == "SCADA Grid" and um["codigo"] == "EX-UM100"
    assert dois["situacao_chave"] == "SEM_COMUNICACAO" and dois["grupo"] == "sem_comunicacao" and dois["alarme"] is None
    assert dois["kw"] is None and dois["fresca"] is False and dois["minutos_atras"] == 95
    assert dois["lido_em"] == "2026-12-18T12:30:00" and dois["situacao"] == "Sem comunicação"
    assert sunop["fonte"] == "SunOP" and sunop["sub_usina"] == 2 and se["fonte"] == "SolarEdge" and se["lido_em"] is None
    assert noig["cliente"] == MON.CLIENTE_DA_ASSISTIDA and noig["codigo"] == "" and noig["situacao_chave"] == "STANDBY"
    json.dumps(c)                                                              # tudo serializa


def test_a_linha_e_a_do_monitoramento_sem_o_que_e_so_da_tela():
    for u in _geracao()["usinas"]:
        tela = MON._linha(u, None, AGORA)
        x = CR.linha(u, AGORA)
        assert {k: v for k, v in tela.items() if k not in CR.FORA_DO_RETRATO} == \
            {k: v for k, v in x.items() if k not in ("situacao_chave", "lido_em")}


def test_a_situacao_nova_da_ronda_cos_vai_vazia_e_o_cartao_sem_id_fica_de_fora():
    # a chave que o Nexus não conhece: "outras" no Monitoramento, e vazia no retrato (a plataforma descartaria a usina
    # por uma chave fora da lista do contrato; até 19/12/2026, recusava o retrato inteiro)
    usinas = [_u("scada-a1", "EX-UM100", "Um", "A", chave="MANUTENCAO", texto="Em manutenção"),
              _u("", "EX-SEMID", "Sem id", "A"), _u(None, "EX-NULO", "Id nulo", "A"), _u("  ", "EX-BRANCO", "Branco", "A")]
    c = CR.montar(_leitura(_geracao(usinas)), AGORA)
    assert [x["id"] for x in c["usinas"]] == ["scada-a1"]
    x = c["usinas"][0]
    assert x["situacao_chave"] == "" and x["grupo"] == "outras" and x["situacao"] == "Em manutenção"
    assert {CR.linha(_u("s", "C", "N", "A", chave=k), AGORA)["situacao_chave"] for k in MON.SITUACOES} == set(MON.SITUACOES)


def test_a_copia_velha_vai_dita_velha_com_o_erro():
    c = CR.montar(_leitura(_geracao(), erro="o Andamento não respondeu (URLError)", velha=True), AGORA)
    assert c["velha"] is True and c["erro"] == "o Andamento não respondeu (URLError)"
    assert CR.montar(_leitura(_geracao(), lido_em=None), AGORA)["copia_lida_em"] is None


def test_o_agora_sem_fuso_ja_e_brasilia():
    assert CR.montar(_leitura(_geracao()), datetime(2026, 12, 18, 14, 5))["gerado_em"] == "2026-12-18T14:05:00"
    assert CR.montar(_leitura(_geracao()), AND.instante("2026-12-18T17:05:00+00:00"))["gerado_em"] == "2026-12-18T14:05:00"


def test_sem_dado_nao_ha_corpo():
    assert CR.montar(_leitura(None), AGORA) is None and CR.montar(None, AGORA) is None


# ── o endereço ────────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("url, esperado", [
    ("https://plataforma.exemplo.test", "https://plataforma.exemplo.test/api/cos/retrato"),
    ("https://plataforma.exemplo.test/", "https://plataforma.exemplo.test/api/cos/retrato"),
    ("http://127.0.0.1:5050", "http://127.0.0.1:5050/api/cos/retrato"),
    ("http://localhost:5050", "http://localhost:5050/api/cos/retrato"),
])
def test_o_endereco_do_post(url, esperado):
    assert CR.url_do_retrato({"NEXUS_PLATAFORMA_URL": url}) == (esperado, "")


@pytest.mark.parametrize("url", [
    "", "http://plataforma.exemplo.test",                                      # http fora da máquina: a chave em claro
    "https://evil.exemplo\\@plataforma.exemplo.test", "https://plataforma.exemplo.test?x=1",
    "https://u:s@plataforma.exemplo.test", "ftp://plataforma.exemplo.test", "plataforma.exemplo.test",
])
def test_o_endereco_que_nao_serve_nao_vai_a_rede(url):
    destino, motivo = CR.url_do_retrato({"NEXUS_PLATAFORMA_URL": url})
    assert destino == "" and motivo
    sessao = _Sessao()
    r = CR.enviar({"NEXUS_SSO_CHAVE": SSO, "NEXUS_PLATAFORMA_URL": url}, CR.montar(_leitura(_geracao()), AGORA), sessao)
    assert r["status"] == "pulou" and not sessao.posts
    assert "evil" not in motivo and "u:s" not in motivo                       # o motivo não traz o valor


# ── o envio ───────────────────────────────────────────────────────────────────────────────────────────────────────────
CFG = {"NEXUS_SSO_CHAVE": SSO, "NEXUS_PLATAFORMA_URL": PLATAFORMA}


def test_o_post_leva_a_chave_o_json_e_nao_segue_salto():
    sessao = _Sessao(_ok())
    corpo = CR.montar(_leitura(_geracao()), AGORA)
    r = CR.enviar(CFG, corpo, sessao, agora=AGORA)
    assert r == {"status": "ok", "http": 200, "usinas": 5, "erro": None}
    p = sessao.posts[0]
    assert p["url"] == PLATAFORMA + "/api/cos/retrato" and p["allow_redirects"] is False
    assert p["headers"]["X-Cos-Chave"] == VETOR and p["headers"]["Content-Type"] == "application/json"
    assert not any(k.lower() == "x-nexus-leitura" for k in p["headers"])     # não é a ponte de leitura
    assert sum(p["timeout"]) <= 20
    assert json.loads(p["data"].decode("utf-8")) == corpo
    assert CR.estado()["ultimo_envio"] == "2026-12-18T14:05:00"


# as respostas de erro no formato da rota de lá (`{"ok": false, "motivo": ...}`, plataforma/app.py `api_cos_retrato`)
@pytest.mark.parametrize("resposta, status, http, motivo", [
    (_Resposta(404, {"ok": False, "motivo": "não encontrado"}), "inerte_na_plataforma", 404, None),
    (_Resposta(401, {"ok": False, "motivo": "a chave do retrato do COS não confere"}), "recusado", 401,
     "a chave do retrato do COS não confere"),
    (_Resposta(400, {"ok": False, "motivo": "gerado_em: AAAA-MM-DDTHH:MM:SS (Brasília)"}), "recusado", 400,
     "gerado_em: AAAA-MM-DDTHH:MM:SS (Brasília)"),
    (_Resposta(413, {"ok": False, "motivo": "o corpo passa de 1000000 bytes"}), "recusado", 413,
     "o corpo passa de 1000000 bytes"),
    # `erro` e `error` de reserva (outro servidor no caminho); sem corpo, só o código
    (_Resposta(400, {"erro": "fora do contrato"}), "recusado", 400, "fora do contrato"),
    (_Resposta(502, {"error": "bad gateway"}), "recusado", 502, "bad gateway"),
    (_Resposta(413, None), "recusado", 413, None),
    (_Resposta(500, None), "recusado", 500, None),
    (_Resposta(302, None), "recusado", 302, None),                             # o salto (o login dela) não é seguido
    (_Resposta(200, {"ok": False}), "recusado", 200, None),
    (_Resposta(200, None), "recusado", 200, None),                             # 200 sem o JSON do contrato
])
def test_a_resposta_que_nao_e_ok_fica_anotada_com_o_motivo_de_la(pronta, monkeypatch, resposta, status, http, motivo):
    r = CR.enviar(CFG, CR.montar(_leitura(_geracao()), AGORA), _Sessao(resposta))
    assert r["status"] == status and r["http"] == http and r["erro"]
    assert r.get("motivo") == motivo and (motivo is None or motivo in r["erro"])
    assert SSO not in r["erro"] and VETOR not in r["erro"]
    # e pela volta, no estado
    _andamento(monkeypatch, _geracao())
    CR.volta(pronta.config, sessao=_Sessao(resposta), agora=AGORA)
    e = CR.estado()
    assert e["status"] == status and e["http"] == http and e["motivo"] == motivo and e["erro"] == r["erro"]


def test_o_200_com_linhas_descartadas_fica_no_estado(pronta, monkeypatch, caplog):
    """Desde 19/12/2026 a plataforma descarta a LINHA ruim e guarda as outras: o 200 diz quantas e o motivo da 1ª."""
    _andamento(monkeypatch, _geracao())
    de_la = {"ok": True, "usinas": 4, "descartadas": 1, "descartada_motivo": "usinas[2].kw: número ou null",
             "sem_hora": 1}
    sessao = _Sessao(_Resposta(200, de_la), _Resposta(200, de_la), _ok())
    with caplog.at_level("INFO", logger="nexus.performance"):
        r = CR.volta(pronta.config, sessao=sessao, agora=AGORA)
        assert r["status"] == "ok" and r["usinas"] == 4 and r["descartadas"] == 1 and r["sem_hora"] == 1
        e = CR.estado()
        assert (e["status"], e["usinas"], e["descartadas"], e["sem_hora"]) == ("ok", 4, 1, 1)
        assert e["motivo"] == "usinas[2].kw: número ou null" and e["ultimo_ok"] == "2026-12-18T14:05:00"
        CR.volta(pronta.config, sessao=sessao, agora=AGORA)              # o mesmo descarte: o log não repete
        CR.volta(pronta.config, sessao=sessao, agora=AGORA)              # limpo de novo: volta ao ok, uma linha
    assert CR.estado()["descartadas"] is None and CR.estado()["motivo"] is None
    linhas = [x for x in caplog.records if "retrato do COS" in x.getMessage()]
    assert [x.levelname for x in linhas] == ["WARNING", "INFO"]
    assert "1 descartada(s)" in linhas[0].getMessage() and "usinas[2].kw" in linhas[0].getMessage()
    # o 200 sem `descartadas` (a plataforma de antes) é o ok de sempre
    assert CR.enviar(CFG, CR.montar(_leitura(_geracao()), AGORA), _Sessao(_ok())) == {
        "status": "ok", "http": 200, "usinas": 5, "erro": None}
    zero = _Resposta(200, {"ok": True, "usinas": 5, "descartadas": 0, "sem_hora": 0})
    r = CR.enviar(CFG, CR.montar(_leitura(_geracao()), AGORA), _Sessao(zero))
    assert r["descartadas"] == 0 and "tipo" not in r and "motivo" not in r


@pytest.mark.parametrize("erro", [requests.ConnectionError("rede fora"), requests.Timeout("lenta"),
                                  ValueError("Location ilegível")])
def test_a_rede_que_falha_nao_levanta(erro):
    r = CR.enviar(CFG, CR.montar(_leitura(_geracao()), AGORA), _Sessao(erro))
    assert r["status"] == "falhou" and r["http"] is None and type(erro).__name__ in r["erro"]


def test_o_retrato_grande_demais_nem_sai(monkeypatch):
    sessao = _Sessao()
    muitas = [_u(f"scada-{i}", f"EX-{i}", f"Usina {i}", "Cliente A") for i in range(CR.LIMITE_USINAS + 1)]
    r = CR.enviar(CFG, CR.montar(_leitura(_geracao(muitas)), AGORA), sessao)
    assert r["status"] == "grande_demais" and r["usinas"] == CR.LIMITE_USINAS + 1 and not sessao.posts
    monkeypatch.setattr(CR, "LIMITE_BYTES", 1000)
    r = CR.enviar(CFG, CR.montar(_leitura(_geracao()), AGORA), sessao)
    assert r["status"] == "grande_demais" and not sessao.posts


class _Adaptador(BaseAdapter):
    """O `requests` de verdade até o socket: guarda o pedido preparado e responde o status e o corpo dados."""

    def __init__(self, status, corpo, location=None):
        super().__init__()
        self.status, self.corpo, self.location, self.pedidos = status, corpo, location, []

    def send(self, request, **kw):
        self.pedidos.append((request, kw))
        r = requests.Response()
        r.status_code, r.url, r.request = self.status, request.url, request
        r.headers = CaseInsensitiveDict({"Content-Type": "application/json"})
        if self.location:
            r.headers["Location"] = self.location
        r._content = self.corpo
        r.raw = io.BytesIO(self.corpo)
        return r

    def close(self):
        pass


def _sessao_real(adaptador):
    s = requests.Session()
    s.trust_env = False
    s.mount("https://", adaptador)
    s.mount("http://", adaptador)
    return s


def test_pela_sessao_real_do_requests():
    ad = _Adaptador(200, b'{"ok": true, "usinas": 5}')
    assert CR.enviar(CFG, CR.montar(_leitura(_geracao()), AGORA), _sessao_real(ad))["status"] == "ok"
    pedido, kw = ad.pedidos[0]
    assert pedido.method == "POST" and pedido.headers["X-Cos-Chave"] == VETOR and kw["timeout"] == CR.TIMEOUT_S
    # o salto para outro servidor não é seguido: a chave não sai daqui
    ad = _Adaptador(302, b"", location="https://outro.exemplo.test/pega")
    r = CR.enviar(CFG, CR.montar(_leitura(_geracao()), AGORA), _sessao_real(ad))
    assert r["status"] == "recusado" and r["http"] == 302 and len(ad.pedidos) == 1
    # a Location que o requests não sabe ler levanta dentro dele (o caso da ponte, 04/10/2026): vira falha, não exceção
    ad = _Adaptador(302, b"", location="https://[x@plataforma.exemplo.test/x")
    assert CR.enviar(CFG, CR.montar(_leitura(_geracao()), AGORA), _sessao_real(ad))["status"] in ("falhou", "recusado")


# ── a volta ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_volta_le_o_andamento_uma_vez_e_manda(pronta, monkeypatch):
    pedidos = _andamento(monkeypatch, _geracao())
    sessao = _Sessao(_ok(), _ok())
    r = CR.volta(pronta.config, sessao=sessao, agora=AGORA)
    assert r["status"] == "ok" and pedidos == ["/api/nexus/geracao"] and len(sessao.posts) == 1
    enviado = json.loads(sessao.posts[0]["data"])
    assert enviado["gerado_em"] == "2026-12-18T14:05:00" and len(enviado["usinas"]) == 5
    # a volta seguinte, com a cópia ainda fresca (a mesma que o Monitoramento usa), não lê o Andamento de novo
    CR.volta(pronta.config, sessao=sessao, agora=AGORA)
    assert pedidos == ["/api/nexus/geracao"] and len(sessao.posts) == 2
    e = CR.estado()
    assert e["status"] == "ok" and e["ultimo_ok"] == "2026-12-18T14:05:00" and e["voltas"] == 2 and e["usinas"] == 5


@pytest.mark.parametrize("tirar, motivo", [
    ("NEXUS_SSO_CHAVE", "NEXUS_SSO_CHAVE"), ("NEXUS_PLATAFORMA_URL", "NEXUS_PLATAFORMA_URL"),
    ("NEXUS_COS_ANDAMENTO_CHAVE", "Andamento"), ("NEXUS_COS_ANDAMENTO_URL", "Andamento"),
])
def test_a_volta_inerte_nao_le_nem_manda(pronta, monkeypatch, tirar, motivo):
    pronta.config.pop(tirar)
    pedidos = _andamento(monkeypatch, _geracao())
    sessao = _Sessao()
    r = CR.volta(pronta.config, sessao=sessao, agora=AGORA)
    assert r["status"] == "pulou" and motivo in r["erro"] and not pedidos and not sessao.posts


def test_a_sso_curta_tambem_e_inerte(pronta, monkeypatch):
    pronta.config["NEXUS_SSO_CHAVE"] = "c" * 31
    pedidos = _andamento(monkeypatch, _geracao())
    assert CR.volta(pronta.config, sessao=_Sessao(), agora=AGORA)["status"] == "pulou" and not pedidos


def test_sem_leitura_do_andamento_nada_sai(pronta, monkeypatch):
    _andamento(monkeypatch, AND.FonteErro("o Andamento não respondeu (URLError)"))
    sessao = _Sessao()
    r = CR.volta(pronta.config, sessao=sessao, agora=AGORA)
    assert r["status"] == "sem_leitura" and "URLError" in r["erro"] and not sessao.posts


def test_a_leitura_sem_usina_nao_apaga_o_retrato_de_la(pronta, monkeypatch):
    # "0 nunca por cima de dado": a lista vazia não vai à plataforma, que segue com o retrato de antes
    _andamento(monkeypatch, _geracao(usinas=[]))
    sessao = _Sessao()
    assert CR.volta(pronta.config, sessao=sessao, agora=AGORA)["status"] == "sem_usinas" and not sessao.posts


def test_a_falha_nao_derruba_e_a_volta_seguinte_manda(pronta, monkeypatch):
    _andamento(monkeypatch, _geracao())
    sessao = _Sessao(requests.ConnectionError("rede fora"), _Resposta(401, {"ok": False}), _ok())
    assert CR.volta(pronta.config, sessao=sessao, agora=AGORA)["status"] == "falhou"
    assert CR.estado()["status"] == "falhou" and CR.estado()["ultimo_ok"] is None
    assert CR.volta(pronta.config, sessao=sessao, agora=AGORA)["status"] == "recusado"
    assert CR.volta(pronta.config, sessao=sessao, agora=AGORA)["status"] == "ok"
    assert CR.estado()["voltas"] == 3 and CR.estado()["erro"] is None


def test_a_linha_que_nao_se_monta_nao_derruba(pronta, monkeypatch):
    _andamento(monkeypatch, _geracao(usinas=[_u("scada-a1", "EX-UM100", "Um", "A", situacao="texto solto")]))
    sessao = _Sessao()
    r = CR.volta(pronta.config, sessao=sessao, agora=AGORA)
    assert r["status"] == "falhou" and "AttributeError" in r["erro"] and not sessao.posts


def test_o_log_so_quando_o_resultado_muda(pronta, monkeypatch, caplog):
    _andamento(monkeypatch, _geracao())
    sessao = _Sessao(*[_ok() for _ in range(3)])
    with caplog.at_level("INFO", logger="nexus.performance"):
        for _ in range(3):
            CR.volta(pronta.config, sessao=sessao, agora=AGORA)
    assert sum("retrato do COS" in m for m in caplog.messages) == 1
    assert all(SSO not in m and VETOR not in m for m in caplog.messages)


def test_o_log_e_pelo_tipo_da_falha_e_nao_pelo_texto(pronta, monkeypatch, caplog):
    """Com a plataforma fora, o texto do `ConnectionError` muda a cada volta (o endereço do objeto na memória): o log é
    pela classe da exceção e pelo código HTTP, e o texto inteiro fica no estado (revisão de 19/12/2026)."""
    _andamento(monkeypatch, _geracao())
    fora = [requests.ConnectionError(f"HTTPSConnectionPool(host='plataforma.exemplo.test', port=443): Max retries "
                                     f"(<urllib3.connection.HTTPSConnection object at 0x7f{i:010x}>: Failed to "
                                     f"establish a new connection)") for i in range(5)]
    recusas = [_Resposta(400, {"ok": False, "motivo": f"gerado_em no futuro (2026-12-18T14:{i:02d}:00): o relógio"})
               for i in range(3)]
    sessao = _Sessao(*fora, requests.Timeout("lenta"), requests.Timeout("lenta de novo"), *recusas, _ok())
    with caplog.at_level("INFO", logger="nexus.performance"):
        for _ in range(5):
            CR.volta(pronta.config, sessao=sessao, agora=AGORA)
        assert CR.estado()["erro"].endswith("Failed to establish a new connection)") and "0x7f0000000004" in \
            CR.estado()["erro"]                                    # o estado guarda o texto da última, inteiro
        for _ in range(2 + 3 + 1):
            CR.volta(pronta.config, sessao=sessao, agora=AGORA)
    linhas = [x.getMessage() for x in caplog.records if "retrato do COS" in x.getMessage()]
    assert len(linhas) == 4, linhas                   # ConnectionError, Timeout, 400 e a volta ao ok: uma linha cada
    assert "ConnectionError" in linhas[0] and "Timeout" in linhas[1] and "respondeu 400" in linhas[2]
    assert "gerado_em no futuro" in linhas[2] and linhas[3].startswith("retrato do COS para a plataforma: ok")
    assert CR.estado()["voltas"] == 11


# ── a noite ───────────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("hora", ["20:00", "21:37", "23:59", "00:00", "03:10", "04:29"])
def test_de_noite_nao_le_o_andamento_nem_manda(pronta, monkeypatch, caplog, hora):
    pedidos = _andamento(monkeypatch, _geracao())
    sessao = _Sessao()
    agora = AND.instante(f"2026-12-18T{hora}:00-03:00")
    with caplog.at_level("INFO", logger="nexus.performance"):
        r = CR.volta(pronta.config, sessao=sessao, agora=agora)
        CR.volta(pronta.config, sessao=sessao, agora=agora)
    assert r["status"] == "noite" and "20:00" in r["erro"] and "04:30" in r["erro"]
    assert not pedidos and not sessao.posts and CR.estado()["ultimo_envio"] is None
    assert sum("retrato do COS" in m for m in caplog.messages) == 1          # a noite inteira: uma linha
    assert all(x.levelname == "INFO" for x in caplog.records)


@pytest.mark.parametrize("hora", ["04:30", "07:00", "12:00", "18:30", "19:59"])
def test_de_dia_manda(pronta, monkeypatch, hora):
    pedidos = _andamento(monkeypatch, _geracao())
    sessao = _Sessao(_ok())
    assert CR.volta(pronta.config, sessao=sessao, agora=AND.instante(f"2026-12-18T{hora}:00-03:00"))["status"] == "ok"
    assert pedidos == ["/api/nexus/geracao"] and len(sessao.posts) == 1


def test_a_noite_e_a_de_brasilia_qualquer_que_seja_o_fuso_do_relogio():
    assert CR.de_noite(AND.instante("2026-12-18T23:30:00Z"))                 # 20:30 em Brasília
    assert not CR.de_noite(AND.instante("2026-12-18T07:30:00Z"))             # 04:30 em Brasília
    assert CR.de_noite(datetime(2026, 12, 18, 20, 0)) and not CR.de_noite(datetime(2026, 12, 18, 19, 59, 59))
    # a janela fica dentro da noite da plataforma (`_macro_sol_baixo`: fora das 07 às 18 h ninguém é julgado ao vivo)
    assert CR.NOITE_DE >= (18, 0) and CR.NOITE_ATE <= (7, 0)


# ── o laço ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_laco_nao_liga_nos_testes(pronta):
    assert CR.ligar(pronta) is False and CR._LACO["thread"] is None
    assert CR.estado()["status"] == "desligado" and "testes" in CR.estado()["erro"]


@pytest.mark.parametrize("mudar, motivo", [
    ({"NEXUS_COS_RETRATO": "0"}, "NEXUS_COS_RETRATO=0"),
    ({"NEXUS_SSO_CHAVE": ""}, "NEXUS_SSO_CHAVE"),
    ({"NEXUS_SSO_CHAVE": "c" * 31}, "NEXUS_SSO_CHAVE"),
    ({"NEXUS_PLATAFORMA_URL": ""}, "NEXUS_PLATAFORMA_URL"),
    ({"NEXUS_PLATAFORMA_URL": "http://plataforma.exemplo.test"}, "https fora da máquina local"),
])
def test_o_laco_nao_liga_sem_o_que_precisa(pronta, mudar, motivo):
    pronta.config["TESTING"] = False
    pronta.config.update(mudar)
    assert CR.ligar(pronta) is False and CR._LACO["thread"] is None
    assert motivo in CR.estado()["erro"]


def test_o_laco_liga_uma_vez_e_roda_a_volta(pronta, monkeypatch):
    pronta.config["TESTING"] = False
    voltas = []

    def volta(cfg, sessao=None, agora=None):
        voltas.append(sessao)
        CR._LACO["parar"].set()                  # uma volta só, e o laço sai
        raise RuntimeError("quebrou")            # e a volta que levanta não mata o laço antes da hora
    monkeypatch.setattr(CR, "volta", volta)
    monkeypatch.setattr(CR, "PRIMEIRA_S", 0)
    assert CR.ligar(pronta) is True and CR.estado()["ligado"] is True
    t = CR._LACO["thread"]
    assert t.daemon and t.name == "nexus-cos-retrato"
    assert CR.ligar(pronta) is False and CR._LACO["thread"] is t          # o 2º ligar não abre outro laço
    t.join(5)
    assert not t.is_alive() and len(voltas) == 1 and isinstance(voltas[0], requests.Session)


def test_a_chave_de_desligar_chega_ao_app_config():
    from nexus import create_app
    assert "NEXUS_COS_RETRATO" in OPCIONAIS
    app = create_app({"NEXUS_SECRET_KEY": "x", "NEXUS_SENHA_ADMIN": "y", "NEXUS_COS_RETRATO": "0"})
    assert app.config["NEXUS_COS_RETRATO"] == "0"


def test_quem_liga_e_o_servidor_e_o_pc_nunca_o_create_app():
    raiz = Path(__file__).resolve().parents[1]
    for arq in ("servir.py", "app.py"):
        texto = (raiz / arq).read_text(encoding="utf-8")
        assert texto.count("cos_retrato.ligar(app)") == 1, arq
        assert texto.index("normalizacoes_banco.ligar(app)") < texto.index("cos_retrato.ligar(app)"), arq
    assert "cos_retrato" not in (raiz / "nexus" / "__init__.py").read_text(encoding="utf-8")


# ── a conversa com a plataforma (com o clone do PerformancePainel à mão) ─────────────────────────────────────────────
def _constantes_da_plataforma() -> tuple[dict, Path]:
    raiz = os.environ.get("PLATAFORMA_REPO", "")
    arquivo = Path(raiz) / "plataforma" / "cos_retrato.py" if raiz else None
    if not arquivo or not arquivo.is_file():
        pytest.skip("PLATAFORMA_REPO não aponta para um clone do PerformancePainel com plataforma/cos_retrato.py")
    # lido pela árvore do Python, sem importar: o módulo de lá puxa o Flask e o estado da plataforma
    consts = {}
    for no in ast.parse(arquivo.read_text(encoding="utf-8")).body:
        if isinstance(no, ast.Assign) and isinstance(no.value, ast.Constant):
            for alvo in no.targets:
                if isinstance(alvo, ast.Name):
                    consts[alvo.id] = no.value.value
    return consts, arquivo.parent


def test_com_o_clone_da_plataforma_o_contrato_e_o_mesmo():
    consts, pasta = _constantes_da_plataforma()
    assert consts.get("ROTULO") == CR.ROTULO and consts.get("VERSAO") == CR.VERSAO
    usinas = consts.get("LIMITE_USINAS", consts.get("MAX_USINAS"))
    if usinas is not None:
        assert usinas == CR.LIMITE_USINAS
    teto = consts.get("LIMITE_BYTES", consts.get("MAX_BYTES"))
    if teto is not None:
        assert CR.LIMITE_BYTES <= teto                                         # o que sai daqui cabe lá
    fontes = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in pasta.glob("*.py"))
    assert CR.CAMINHO in fontes and "x-cos-chave" in fontes.lower()


def _modulo_da_plataforma():
    """O `plataforma/cos_retrato.py` do clone, importado sozinho (ele não puxa o app.py); pula sem o clone."""
    _consts, pasta = _constantes_da_plataforma()
    import importlib.util
    spec = importlib.util.spec_from_file_location("cos_retrato_da_plataforma", pasta / "cos_retrato.py")
    pr = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(pr)
    except ImportError as e:
        pytest.skip(f"o cos_retrato da plataforma não importa sozinho: {e}")
    return pr


def test_com_o_clone_da_plataforma_o_retrato_daqui_passa_no_validar_de_la():
    """O corpo que este lado monta (com alarme, sem comunicação, SunOP, SolarEdge, a assistida e a situação nova) passa
    no `validar` de verdade da plataforma, e a chave dos dois lados é a mesma. Só se o módulo de lá importar sozinho."""
    pr = _modulo_da_plataforma()
    if hasattr(pr, "chave"):
        assert pr.chave(SSO) == CR.chave({"NEXUS_SSO_CHAVE": SSO}) == VETOR
        assert pr.chave("c" * 31) == "" == CR.chave({"NEXUS_SSO_CHAVE": "c" * 31})
    if not hasattr(pr, "validar"):
        pytest.skip("a plataforma ainda não tem o validar")
    usinas = _geracao()["usinas"] + [_u("scada-z9", "EX-Z", "Nova situação", "A", chave="MANUTENCAO", texto="Outra")]
    corpo = CR.montar(_leitura(_geracao(usinas), erro="velha", velha=True), AGORA)
    limpo = pr.validar(json.loads(json.dumps(corpo)), datetime(2026, 12, 18, 14, 5))
    assert [x["id"] for x in limpo["usinas"]] == [x["id"] for x in corpo["usinas"]]
    assert limpo["gerado_em"] == corpo["gerado_em"] and limpo["copia_lida_em"] == corpo["copia_lida_em"]
    assert [x["situacao_chave"] for x in limpo["usinas"]] == [x["situacao_chave"] for x in corpo["usinas"]]
    assert [x["lido_em"] for x in limpo["usinas"]] == [x["lido_em"] for x in corpo["usinas"]]
    assert limpo["usinas"][0]["alarme"] == corpo["usinas"][0]["alarme"]
    assert not limpo.get("descartadas")                       # nenhuma linha daqui fica de fora lá


def _rota_da_plataforma(app_py: Path):
    """A função da rota `POST /api/cos/retrato` no app.py da plataforma, pela árvore do Python: importar o app.py
    subiria a plataforma inteira (o worker, os caches, as fontes)."""
    for no in ast.walk(ast.parse(app_py.read_text(encoding="utf-8-sig"))):          # o app.py de lá tem BOM
        if isinstance(no, ast.FunctionDef):
            for d in no.decorator_list:
                if isinstance(d, ast.Call) and any(isinstance(a, ast.Constant) and a.value == CR.CAMINHO
                                                   for a in d.args):
                    return no
    return None


def test_com_o_clone_da_plataforma_a_rota_responde_o_erro_em_motivo():
    """Todo erro da rota de lá sai como {"ok": false, "motivo": ...} (é o `motivo` que este lado lê; o QI de 19/12/2026
    achou o Nexus lendo `erro`, que a plataforma nunca manda)."""
    _consts, pasta = _constantes_da_plataforma()
    if not (pasta / "app.py").is_file():
        pytest.skip("o clone não tem plataforma/app.py")
    rota = _rota_da_plataforma(pasta / "app.py")
    assert rota is not None, "a rota POST /api/cos/retrato não está no app.py da plataforma"
    erros = []
    for no in ast.walk(rota):
        if isinstance(no, ast.Dict):
            chaves = {k.value for k in no.keys if isinstance(k, ast.Constant)}
            ok = next((v for k, v in zip(no.keys, no.values) if isinstance(k, ast.Constant) and k.value == "ok"), None)
            if isinstance(ok, ast.Constant) and ok.value is False:
                erros.append(chaves)
    assert erros and all("motivo" in c and not c & {"erro", "error"} for c in erros), erros


class _PlataformaDeVerdade(_Sessao):
    """O que a rota de lá faz com o corpo, na mesma ordem (`api_cos_retrato`): o `validar` de verdade; a `Recusa` vira
    {"ok": false, "motivo"} com o status dela; o 200 leva as aceitas e o que o `validar` disse das descartadas.
    `estragar` muda o corpo recebido antes do `validar` (a linha que a plataforma não aceita)."""

    def __init__(self, pr, agora, estragar=None):
        super().__init__()
        self.pr, self.agora, self.estragar = pr, agora, estragar

    def post(self, url, **kw):
        self.posts.append(dict(kw, url=url))
        corpo = json.loads(kw["data"].decode("utf-8"))
        if self.estragar:
            self.estragar(corpo)
        try:
            limpo = self.pr.validar(corpo, self.agora)
        except self.pr.Recusa as e:
            return _Resposta(e.status, {"ok": False, "motivo": e.motivo})
        out = {"ok": True, "usinas": len(limpo["usinas"])}
        for k in ("descartadas", "descartada_motivo", "sem_hora"):
            if k in limpo and limpo[k] is not None:
                out[k] = limpo[k]
        return _Resposta(200, out)


def test_com_o_clone_da_plataforma_a_recusa_e_o_descarte_de_la_chegam_ao_estado(pronta, monkeypatch):
    pr = _modulo_da_plataforma()
    if not hasattr(pr, "validar") or not hasattr(pr, "Recusa"):
        pytest.skip("a plataforma ainda não tem o validar")
    _andamento(monkeypatch, _geracao())
    la = datetime(2026, 12, 18, 14, 5)
    # o relógio daqui 10 min à frente do de lá: o retrato inteiro é recusado (400) e o motivo de lá chega ao estado
    r = CR.volta(pronta.config, sessao=_PlataformaDeVerdade(pr, la), agora=AGORA + timedelta(minutes=10))
    e = CR.estado()
    assert r["status"] == e["status"] == "recusado" and e["http"] == 400
    assert e["motivo"] and e["motivo"].startswith("gerado_em no futuro") and e["motivo"] in e["erro"]
    # o mesmo corpo, no relógio certo: aceito inteiro
    r = CR.volta(pronta.config, sessao=_PlataformaDeVerdade(pr, la), agora=AGORA)
    assert r["status"] == "ok" and r["usinas"] == 5 and not CR.estado()["descartadas"] and CR.estado()["motivo"] is None
    # uma linha que a plataforma não aceita: com o descarte de lá (19/12/2026), as outras ficam e o estado diz qual saiu

    def estragar(corpo):
        corpo["usinas"][1]["kw"] = "texto"
    r = CR.volta(pronta.config, sessao=_PlataformaDeVerdade(pr, la, estragar), agora=AGORA)
    if r["status"] == "recusado":
        pytest.skip(f"a plataforma do clone ainda recusa o retrato inteiro por uma linha: {r['erro']}")
    e = CR.estado()
    assert r["status"] == e["status"] == "ok" and e["usinas"] == 4 and e["descartadas"] == 1
    assert e["motivo"] and "usinas[1]" in e["motivo"]
