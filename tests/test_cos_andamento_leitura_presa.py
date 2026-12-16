"""Torre COS: a leitura do Andamento que não volta não trava a tela (16/12/2026; nexus/cos/andamento.py).

O caso: o Monitoramento parado em "o Andamento não respondeu (URLError)" e "a última leitura boa, das 10:20" por mais de
20 min, com o Andamento respondendo em 0,1 s e as outras leituras do COS chegando a ele. Só a geração (`/api/nexus/geracao`)
e os inversores ao vivo (`/api/nexus/geracao/scada`) não eram mais pedidos: uma leitura no ar segurava a chave e nenhuma
nova saía até o Nexus reiniciar. Três portas fechadas aqui: o erro que não é FonteErro solta a leitura ao vivo, o que vem
cortado no meio vira FonteErro, e a leitura no ar há mais de NO_AR_MAX_S é dada como perdida. Nada vai à rede."""
import gzip
import http.client
import threading
import time

import pytest

from nexus.cos import andamento as AND

CFG = {"NEXUS_COS_ANDAMENTO_URL": "http://andamento:3002", "NEXUS_COS_ANDAMENTO_CHAVE": "chave-de-teste"}
URL = "http://andamento:3002"
AO_VIVO = "/api/nexus/geracao/scada"


def _limpar():
    AND.limpar_cache()
    with AND._trava:
        AND._voando.clear()
        getattr(AND, "_voando_desde", {}).clear()


@pytest.fixture(autouse=True)
def limpo():
    _limpar()
    yield
    _limpar()


def _esperar_por_tras():
    for _ in range(150):
        if not [t for t in threading.enumerate() if t.name.startswith("cos-")]:
            return
        time.sleep(0.02)


# ── a leitura ao vivo (a janela dos inversores, de 3 em 3 s) ──────────────────────────────────────────────────────────

def test_o_erro_que_nao_e_fonteerro_solta_a_leitura_ao_vivo(monkeypatch):
    pedidos = []

    def _pedir(f, caminho, timeout=None):
        pedidos.append(caminho)
        if len(pedidos) == 1:
            raise http.client.IncompleteRead(b"", 10)
        return {"ok": 1}
    monkeypatch.setattr(AND, "_pedir", _pedir)
    dados, erro = AND.ler_ao_vivo(CFG, AO_VIVO, 0.0)
    assert dados is None and "IncompleteRead" in erro
    assert not AND._ao_vivo_no_ar                                  # a chave ficou livre
    dados, erro = AND.ler_ao_vivo(CFG, AO_VIVO, 0.0)
    assert dados == {"ok": 1} and erro == "" and len(pedidos) == 2  # e a leitura seguinte saiu


def test_a_leitura_ao_vivo_perdida_nao_segura_o_caminho(monkeypatch):
    monkeypatch.setattr(AND, "_pedir", lambda f, caminho, timeout=None: {"ok": 2})
    presa = threading.Event()
    with AND._ao_vivo_trava:
        AND._ao_vivo_no_ar[(URL, AO_VIVO)] = presa
        AND._ao_vivo_desde[(URL, AO_VIVO)] = time.monotonic() - AND.NO_AR_MAX_S - 1
    a = time.perf_counter()
    dados, erro = AND.ler_ao_vivo(CFG, AO_VIVO, 0.0)
    assert dados == {"ok": 2} and erro == ""
    assert time.perf_counter() - a < 1                             # não esperou a perdida
    assert presa.is_set()                                          # e quem a esperava foi solto


def test_a_leitura_ao_vivo_no_ar_dentro_do_prazo_ainda_e_esperada(monkeypatch):
    monkeypatch.setattr(AND, "_pedir", lambda f, caminho, timeout=None: pytest.fail("não devia pedir de novo"))
    monkeypatch.setattr(AND, "TIMEOUT_GERACAO_S", 0)
    no_ar = threading.Event()
    with AND._ao_vivo_trava:
        AND._ao_vivo_no_ar[(URL, AO_VIVO)] = no_ar
        AND._ao_vivo_desde[(URL, AO_VIVO)] = time.monotonic()
    dados, erro = AND.ler_ao_vivo(CFG, AO_VIVO, 0.0)
    assert dados is None and erro == "a leitura ao vivo não respondeu"
    assert AND._ao_vivo_no_ar.get((URL, AO_VIVO)) is no_ar         # a leitura de verdade segue dona da chave


# ── a geração com cópia (o kW de agora do Monitoramento) ──────────────────────────────────────────────────────────────

def _geracao():
    return {"versao": 1, "usinas": [], "fontes": {}}


def test_a_geracao_com_leitura_perdida_pede_de_novo(monkeypatch):
    pedidos = []

    def _pedir(f, caminho, timeout=None):
        pedidos.append(caminho)
        return _geracao()
    monkeypatch.setattr(AND, "_pedir", _pedir)
    assert AND.ler_geracao(CFG).dados                              # a primeira, sem cópia, sai na hora
    chave = (URL, "|geracao")
    with AND._trava:
        t, d, lido = AND._cache[chave]
        AND._cache[chave] = (t - AND.TTL_GERACAO_S - 5, d, lido)   # a cópia vencida
        AND._voando[chave] = threading.Event()                     # e uma leitura no ar que nunca voltou
        AND._voando_desde[chave] = time.monotonic() - AND.NO_AR_MAX_S - 1
    r = AND.ler_geracao(CFG)
    assert r.dados                                                 # a tela segue com a cópia
    _esperar_por_tras()
    assert pedidos == ["/api/nexus/geracao", "/api/nexus/geracao"]  # e uma leitura nova saiu


def test_a_perdida_que_volta_tarde_nao_solta_a_leitura_nova():
    chave = (URL, "|qualquer")
    solta, dentro = threading.Event(), threading.Event()

    def buscar():
        dentro.set()
        solta.wait(5)
        raise AND.FonteErro("tarde")
    t = threading.Thread(target=AND._ler_agora, args=(chave, buscar, "", None), name="cos-teste")
    t.start()
    assert dentro.wait(5)
    nova = threading.Event()
    with AND._trava:
        AND._voando_desde[chave] = time.monotonic() - AND.NO_AR_MAX_S - 1
        assert AND._no_ar(chave) is None                           # a perdida sai da chave
        AND._voando[chave] = nova                                  # e uma leitura nova entra
        AND._voando_desde[chave] = time.monotonic()
    solta.set()                                                    # a perdida termina agora
    t.join(5)
    assert AND._voando.get(chave) is nova                          # e o `finally` dela não tirou a nova


# ── a resposta cortada no meio vira FonteErro ─────────────────────────────────────────────────────────────────────────

class _Resp:
    def __init__(self, corpo=b"", cabecalhos=None, erro=None):
        self._corpo, self.headers, self._erro = corpo, cabecalhos or {}, erro

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        if self._erro:
            raise self._erro
        return self._corpo


@pytest.mark.parametrize("resp, nome", [
    (_Resp(erro=http.client.IncompleteRead(b"", 5)), "IncompleteRead"),
    (_Resp(gzip.compress(b'{"versao": 1}')[:12], {"Content-Encoding": "gzip"}), "EOFError"),
])
def test_a_resposta_cortada_vira_fonteerro(monkeypatch, resp, nome):
    monkeypatch.setattr(AND.urllib.request, "urlopen", lambda req, timeout=None: resp)
    with pytest.raises(AND.FonteErro, match=nome):
        AND._pedir(AND.Fonte(url=URL, chave="k"), "/api/nexus/geracao")
