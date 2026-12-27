"""Torre COS: a leitura do Andamento que não volta não trava a tela (16/12/2026; nexus/cos/andamento.py).

O caso: o Monitoramento parado em "o Andamento não respondeu (URLError)" e "a última leitura boa, das 10:20" por mais de
20 min, com o Andamento respondendo em 0,1 s e as outras leituras do COS chegando a ele. Só a geração (`/api/nexus/geracao`)
e os inversores ao vivo (`/api/nexus/geracao/scada`) não eram mais pedidos: uma leitura no ar segurava a chave e nenhuma
nova saía até o Nexus reiniciar. Três portas fechadas aqui: o erro que não é FonteErro solta a leitura ao vivo, o que vem
cortado no meio vira FonteErro, e a leitura no ar há mais de NO_AR_MAX_S é dada como perdida. Nada vai à rede."""
import gzip
import http.client
import io
import threading
import time
import urllib.error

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
    monkeypatch.setattr(AND, "_abrir", lambda req, timeout=None: resp)
    with pytest.raises(AND.FonteErro, match=nome):
        AND._pedir(AND.Fonte(url=URL, chave="k"), "/api/nexus/geracao")


# ── o COS que não responde não prende uma tela por leitura (27/12/2026) ───────────────────────────────────────────────
# O caso: com o servidor do COS mudo, um celular que abria o Nexus Pocket prendia uma linha do Nexus por 190 s (uma leitura depois
# da outra, cada uma esperando o prazo inteiro), e 20 aberturas por minuto paravam o Nexus de todos.

@pytest.fixture
def rede(monkeypatch):
    """A rede de mentira: `r[0]` é o que ela responde (um corpo, ou o erro), e `idas`, quantas vezes se foi até ela."""
    class Rede:
        r, idas = [None], []

        def pedir(self, url=URL):
            try:
                return AND._pedir(AND.Fonte(url=url, chave="k"), "/api/nexus/geracao")
            except AND.FonteErro as ex:
                return str(ex)
    rede = Rede()
    rede.r, rede.idas = [None], []

    def abrir(req, timeout=None):
        rede.idas.append(req.full_url)
        if isinstance(rede.r[0], Exception):
            raise rede.r[0]
        return _Resp(rede.r[0])
    monkeypatch.setattr(AND, "_abrir", abrir)
    return rede


def _passam(segundos):
    with AND._trava:
        AND._mudo.update({u: (n, q - segundos) for u, (n, q) in AND._mudo.items()})


@pytest.mark.parametrize("erro", [urllib.error.URLError("sem rota"), TimeoutError("sem resposta"), ConnectionResetError("caiu")])
def test_depois_de_duas_sem_resposta_as_seguintes_falham_na_hora(rede, erro):
    rede.r[0] = erro
    assert all(rede.pedir().startswith("o Andamento não respondeu") for _ in range(6)) and len(rede.idas) == 2
    rede.pedir("http://outro:3002")                                # outro endereço não paga por este
    assert len(rede.idas) == 3
    _passam(AND.MUDO_S + 1)                                        # uma tentativa de tempo em tempo; a falha dela cala de novo
    assert [rede.pedir() for _ in range(4)] and len(rede.idas) == 4
    _passam(AND.MUDO_S + 1)
    rede.r[0] = b'{"ok": 1}'                                       # voltou: a primeira resposta solta tudo
    assert [rede.pedir() for _ in range(3)] == [{"ok": 1}] * 3
    rede.r[0] = erro
    assert rede.pedir() and rede.pedir() and len(rede.idas) == 9   # e a conta recomeça do zero


def test_a_falha_sozinha_e_a_recusa_com_numero_nao_calam_nada(rede):
    for _ in range(4):                                             # 16/12/2026: metade das conexões novas se perdia
        rede.r[0] = urllib.error.URLError("perdida")
        rede.pedir()
        rede.r[0] = b"[]"
        assert rede.pedir() == []
    assert len(rede.idas) == 8
    rede.r[0] = urllib.error.HTTPError(URL, 502, "", {}, io.BytesIO())
    assert [rede.pedir() for _ in range(5)] == ["o Andamento respondeu 502"] * 5 and len(rede.idas) == 13


def test_duas_que_ja_estavam_no_ar_contam_como_uma_falha(rede, monkeypatch):
    """Num pico, duas leituras lentas vencem o prazo no mesmo instante, com o COS respondendo às outras."""
    juntas = threading.Barrier(2)

    def abrir(req, timeout=None):
        rede.idas.append(req.full_url)
        if len(rede.idas) <= 2:
            juntas.wait(5)
        raise TimeoutError("sem resposta")
    monkeypatch.setattr(AND, "_abrir", abrir)
    duas = [threading.Thread(target=rede.pedir) for _ in range(2)]
    [t.start() for t in duas], [t.join(5) for t in duas]
    assert len(rede.idas) == 2 and AND._mudo[URL][0] == 1
    assert [rede.pedir() for _ in range(3)] and len(rede.idas) == 3      # a que saiu depois é a segunda, e aí cala


def test_a_que_ja_estava_no_ar_nao_empurra_a_hora_da_falha(rede):
    """Com leituras saindo o tempo todo, umas por cima das outras, a hora empurrada a cada falha nunca deixaria contar a segunda."""
    antes = time.monotonic()
    AND._anotar(URL, False, antes)
    primeira = AND._mudo[URL]
    AND._anotar(URL, False, antes - 5)
    assert AND._mudo[URL] == primeira
    AND._anotar(URL, False, time.monotonic())
    assert AND._mudo[URL][0] == 2
    _passam(AND.MUDO_S - 1)
    AND._anotar(URL, False, antes - AND.MUDO_S - 5)                  # já calado: a que ainda estava no ar diz que ele segue sem responder
    assert time.monotonic() - AND._mudo[URL][1] < 1


def test_a_falha_de_um_dia_que_passou_nao_vale_uma_hora(monkeypatch):
    respostas = [AND.FonteErro("o Andamento não respondeu"), {"ok": 1}]

    def _pedir(f, caminho, timeout=None):
        r = respostas.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
    monkeypatch.setattr(AND, "_pedir", _pedir)

    def ler(depois=0.0):
        with AND._ao_vivo_trava:
            AND._ao_vivo.update({k: (v[0] - depois, *v[1:]) for k, v in AND._ao_vivo.items()})
        return AND.ler_ao_vivo(CFG, AO_VIVO, AND.TTL_DIA_PASSADO_S)[0]
    assert ler() is None and ler(1) is None and len(respostas) == 1      # logo em seguida, a mesma falha
    assert ler(AND.FALHA_AO_VIVO_S) == {"ok": 1}
    assert ler(AND.TTL_DIA_PASSADO_S - 60) == {"ok": 1}                  # e a leitura boa segue valendo a hora dela


def test_limpar_a_copia_tambem_solta_o_cos_mudo(rede):
    rede.r[0] = urllib.error.URLError("sem rota")
    [rede.pedir() for _ in range(3)]
    AND.limpar_cache()
    rede.r[0] = b"{}"
    assert rede.pedir() == {} and len(rede.idas) == 3
