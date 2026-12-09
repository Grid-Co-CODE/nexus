"""A aba Atualizações junta os commits da plataforma de Performance (09/12/2026).

Levi, na aba: "está mostrando mesmo todos os commits de ontem, que só está aparecendo 6, sendo que eu fiz várias coisas de
performance e não está aparecendo". A aba lia só o git do Nexus; o trabalho da Performance mora no repositório da
plataforma, que agora entrega o git log dela em `/api/atualizacoes` pela ponte de leitura. Nada vai à rede: a ponte é
dublada."""
import pytest

from nexus.casca import versao
from nexus.performance import ponte

from test_casca_versao import git  # noqa: F401 — a fixture do git falso do Nexus (commits de 12 e 13/10/2026)

PLAT = [
    {"sha": "c" * 40, "em": "2026-10-13T09:00:00-03:00", "assunto": "feat(sala): chamados de tracker na aba Trackers",
     "corpo": "Levi, 13/10/2026: \"quero ver os chamados\".\n\nCo-Authored-By: Claude <noreply@anthropic.com>",
     "autor": "Fulano de Tal", "pais": "d" * 40},
    {"sha": "e" * 40, "em": "2026-10-12T15:00:00-03:00", "assunto": "perf(sunop): ETM de 2 em 2 min", "corpo": "",
     "autor": "Fulano-1234", "pais": "f" * 40},
    {"sha": "1" * 40, "em": "2026-10-12T14:00:00-03:00", "assunto": "docs: so a documentacao", "corpo": "",
     "autor": "Fulano-1234", "pais": "2" * 40},
]


class Resp:
    def __init__(self, status=200, corpo=None, ok=True):
        self.status_code = status
        self._corpo = corpo
        self.headers = {"x-nexus-leitura-ok": "1"} if ok else {}

    def json(self):
        if self._corpo is None:
            raise ValueError("sem json")
        return self._corpo


@pytest.fixture
def ponte_ligada(app, monkeypatch):
    chamadas = []
    resposta = {"r": Resp(200, {"sistema": "plataforma", "commits": PLAT, "erro": ""})}

    def enviar(**pedido):
        chamadas.append(pedido)
        r = resposta["r"]
        if isinstance(r, Exception):
            raise r
        return r
    monkeypatch.setitem(app.config, "NEXUS_PLATAFORMA_URL", "https://plataforma.exemplo.test")
    monkeypatch.setitem(app.config, "NEXUS_PLATAFORMA_TOKEN", "chave-de-teste")
    monkeypatch.setattr(ponte, "enviar", enviar)
    versao.limpar_plataforma()
    yield chamadas, resposta
    versao.limpar_plataforma()


def _aba(logado, mes="2026-10"):
    return logado.get(f"/?aba=atualizacoes&mes={mes}").get_data(as_text=True)


def test_os_commits_da_performance_entram_na_lista_com_o_sistema(app, logado, git, ponte_ligada):  # noqa: F811
    chamadas, _ = ponte_ligada
    html = _aba(logado)
    lista = html.split('class="atualizacoes"', 1)[1]
    # a ponte pede a rota da plataforma com a chave de leitura
    assert chamadas[0]["url"] == "https://plataforma.exemplo.test/api/atualizacoes"
    assert chamadas[0]["headers"]["X-Nexus-Leitura"] == "chave-de-teste"
    # os dois sistemas na mesma lista, cada um com a etiqueta, e na ordem da data (13/10 09h da plataforma fica entre o
    # commit do Nexus de 13/10 14:45 e os de 12/10)
    assert "chamados de tracker na aba Trackers" in lista and "ETM de 2 em 2 min" in lista
    assert '<span class="atu-sistema atu-sistema--plataforma">Performance</span>' in lista
    assert '<span class="atu-sistema atu-sistema--nexus">Nexus</span>' in lista
    i_nexus, i_plat, i_foto = (lista.index(t) for t in ("Equipamentos das usinas liga pela aba",
                                                         "chamados de tracker na aba Trackers", "a foto ampliada"))
    assert i_nexus < i_plat < i_foto
    # documentação da plataforma fica fora, como a do Nexus; o aviso de falha não aparece
    assert "so a documentacao" not in lista
    assert "atu-aviso-plataforma" not in html
    assert "do Nexus e da plataforma de Performance em outubro de 2026" in html


def test_a_mesma_pessoa_soma_os_commits_dos_dois_sistemas(app, logado, git, ponte_ligada):  # noqa: F811
    itens, erro = versao.historico_com_a_plataforma(app.config)
    assert erro == ""
    cartoes = {p["chave"]: p for p in versao.pessoas(itens, "2026-10")}
    # "Fulano de Tal" e "Fulano-1234" são a mesma pessoa (pessoa_de); os 3 commits da plataforma contam no cartão dela
    assert cartoes["fulano"]["commits"] == 3 and cartoes["fulano"]["perf"] == 1 and cartoes["fulano"]["feat"] == 1


def test_sem_a_ponte_a_aba_mostra_o_nexus_e_diz_que_a_performance_nao_veio(app, logado, git, monkeypatch):  # noqa: F811
    monkeypatch.setitem(app.config, "NEXUS_PLATAFORMA_URL", "")
    versao.limpar_plataforma()
    try:
        html = _aba(logado)
    finally:
        versao.limpar_plataforma()
    assert "Equipamentos das usinas liga pela aba" in html
    aviso = html.split('class="aviso atu-aviso-plataforma"', 1)[1].split("</p>", 1)[0]
    assert "não vieram agora" in aviso and "a ponte com a plataforma não está ligada neste servidor" in aviso


def test_a_plataforma_sem_a_rota_nova_responde_403_e_a_aba_diz(app, logado, git, ponte_ligada):  # noqa: F811
    _, resposta = ponte_ligada
    resposta["r"] = Resp(403, {"error": "somente leitura (Nexus)"}, ok=False)
    html = _aba(logado)
    assert "a plataforma não confirmou a leitura (403)" in html
    assert "Equipamentos das usinas liga pela aba" in html


def test_a_leitura_fica_em_cache_e_a_falha_depois_mantem_a_lista_de_antes(app, git, ponte_ligada, monkeypatch):  # noqa: F811
    chamadas, resposta = ponte_ligada
    relogio = {"t": 1000.0}
    monkeypatch.setattr(versao.time, "monotonic", lambda: relogio["t"])
    itens, erro = versao.historico_da_plataforma(app.config)
    assert len(itens) == 3 and erro == ""
    relogio["t"] += versao.PLATAFORMA_TTL_S - 1
    versao.historico_da_plataforma(app.config)
    assert len(chamadas) == 1                       # dentro dos 10 min, nada vai à ponte
    relogio["t"] += 2
    resposta["r"] = TimeoutError("lenta")
    itens, erro = versao.historico_da_plataforma(app.config)
    assert len(chamadas) == 2 and len(itens) == 3   # a lista boa fica, e a falha é dita
    assert erro == "a plataforma não respondeu (TimeoutError)"
    relogio["t"] += versao.PLATAFORMA_FALHA_TTL_S - 1
    versao.historico_da_plataforma(app.config)
    assert len(chamadas) == 2                       # depois de uma falha, tenta de novo em 1 min, não antes
    relogio["t"] += 2
    resposta["r"] = Resp(200, {"sistema": "plataforma", "commits": PLAT[:1], "erro": ""})
    itens, erro = versao.historico_da_plataforma(app.config)
    assert len(chamadas) == 3 and len(itens) == 1 and erro == ""


def test_o_historico_do_nexus_em_cache_nao_e_alterado(app, git, ponte_ligada):  # noqa: F811
    versao.historico_com_a_plataforma(app.config)
    assert all("sistema" not in x for x in versao.historico())
