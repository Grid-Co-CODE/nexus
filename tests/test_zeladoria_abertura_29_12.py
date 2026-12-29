"""A abertura da Zeladoria (29/12/2026, Levi: "e o que faz demorar tanto?"): a tela só desenhava depois de 38 pedidos, um por
tabela, e recebia 1,8 MB de página sem compactar; com o Nexus ocupado, cada pedaço esperava a vez no processador (3 s com
ele folgado, 7 a 14 s com ele ocupado). Agora as leituras feitas juntas vão num pedido só (`/api/rf-lote`), e ele e a página
saem compactados. O que não pode mudar é o dado: cada tabela do lote é a mesma do pedido sozinho.
Nomes e e-mails fictícios."""
import gzip
import json
from urllib.parse import quote

import pytest

from nexus.zeladoria import tabelas as T
from tests.test_zeladoria_torre import _entrar_como, _sem_o_setor, banco, copiado  # noqa: F401 (as fixtures)

LOTE = "/t/zeladoria/api/rf-lote?"
SOZINHO = "/t/zeladoria/api/rf/"


def _lote(cliente, caminhos, **k):
    return cliente.get(LOTE + "&".join("q=" + quote(c, safe="") for c in caminhos), **k)


def _caminhos():
    """Todas as tabelas do Radar, mais as duas formas com filtro e ordem que o clone usa."""
    return (["rf_" + aba for aba in T.TABELAS]
            + ['rf_fracttal_rondas?eq=usina_chave%3A%22X%22&order=data%3Adesc', "rf_log?order=id%3Aasc",
               'rf_perfis?eq=user_id%3A%22nexus-admin%22', 'rf_fracttal_rondas?neq=usina_chave%3A%22X%22'])


def test_cada_tabela_do_lote_e_a_mesma_do_pedido_sozinho(logado, copiado):
    caminhos = _caminhos()
    r = _lote(logado, caminhos)
    assert r.status_code == 200
    partes = r.get_json()
    assert len(partes) == len(caminhos) > 30
    com_linha = 0
    for c, p in zip(caminhos, partes):
        so = logado.get(SOZINHO + c)
        assert (p["status"], p["corpo"]) == (so.status_code, so.get_json()), c
        com_linha += bool(p["corpo"])
    assert com_linha >= 5                                    # a comparação não é de lista vazia com lista vazia
    assert [x["folio"] for x in partes[caminhos.index(_caminhos()[-4])]["corpo"]] == [2, 1]      # o filtro e a ordem valem


def test_tabela_que_nao_existe_so_derruba_a_dela(logado, copiado):
    partes = _lote(logado, ["rf_fornecedores", "rf_nao_existe", "rf_perfis"]).get_json()
    assert [p["status"] for p in partes] == [200, 404, 200]
    assert "rf_nao_existe" in partes[1]["corpo"]["erro"] and partes[0]["corpo"]


def test_quem_nao_esta_aprovado_ve_no_lote_so_o_que_ja_via(cliente, copiado, monkeypatch):
    _sem_o_setor(monkeypatch)
    c = _entrar_como(cliente, "beltrano@exemplo.com")
    forn, perfis = _lote(c, ["rf_fornecedores", "rf_perfis"]).get_json()
    assert forn["corpo"] == [] and [p["user_id"] for p in perfis["corpo"]] == ["u-2"]


def test_lote_sem_a_copia_e_503_e_sem_login_vai_ao_entrar(cliente, logado, banco):       # noqa: F811
    r = _lote(logado, ["rf_usinas", "rf_log"])
    assert r.status_code == 503 and "cópia" in r.get_json()["erro"]


def test_o_lote_exige_login(cliente, copiado):
    assert _lote(cliente, ["rf_usinas"]).status_code == 302


@pytest.mark.parametrize("url", ["/t/zeladoria/app?aba=analiseServicos", LOTE + "q=rf_fornecedores&q=rf_perfis&q=rf_log"])
def test_sai_compactado_para_quem_aceita_e_com_o_mesmo_conteudo(logado, copiado, url, monkeypatch):
    import nexus.torres.zeladoria as Z
    monkeypatch.setattr(Z, "GZIP_DE", 10)                    # o lote do teste é pequeno
    puro = logado.get(url)
    gz = logado.get(url, headers={"Accept-Encoding": "gzip, br"})
    assert "Content-Encoding" not in puro.headers and gz.headers["Content-Encoding"] == "gzip"
    assert all("Accept-Encoding" in r.headers["Vary"] for r in (puro, gz))
    assert gzip.decompress(gz.data) == puro.data and int(gz.headers["Content-Length"]) == len(gz.data)
    assert logado.get(url, headers={"Accept-Encoding": "gzip;q=0"}).headers.get("Content-Encoding") is None
    if "/app" in url:
        assert len(gz.data) < len(puro.data) / 3 and gz.headers["Cache-Control"] == "no-store"
    else:
        assert json.loads(gzip.decompress(gz.data))[0]["status"] == 200
