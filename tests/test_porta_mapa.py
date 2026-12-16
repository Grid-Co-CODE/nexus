"""Porta única (09/10/2026): o mapa das telas da Plataforma de Performance e o passe (nexus/performance/porta.py).

Levi: "a partir de segunda quero o Nexus como link principal; o Nexus será o centro de tudo". O mapa é a fonte única
(spec 2026-10-09, seção 5.6): o Nexus é o dono e a plataforma tem a cópia (`plataforma/porta_nexus.py`). Os dois lados
comparam o MESMO texto canônico (abaixo, copiado do teste da plataforma); com `PLATAFORMA_REPO` apontando para o clone do
PerformancePainel, este teste também abre o módulo de lá e confere, de verdade, que os dois mapas são iguais, que a regra
do destino é a mesma e que o passe montado aqui é aceito pela plataforma (e o repetido, o vencido e o adulterado não).
"""
import base64
import hashlib
import hmac
import importlib.util
import json
import os
import time
from pathlib import Path

import pytest

from nexus.performance import porta

CHAVE = "c" * 40

# O texto canônico do mapa, igual ao da plataforma (`porta_nexus.texto_canonico_do_mapa()`). Mudou o mapa: muda aqui, lá
# e no teste de lá. A assinatura é o sha256 deste texto (16 primeiros), a mesma que a plataforma confere.
TEXTO_DA_PLATAFORMA = """performance|sala-de-controle|/painel/sala-de-controle||
performance|analise-das-usinas|/painel/analise-das-usinas||
performance|analise-de-inversores|/painel/analise-de-inversores||
performance|gerencial|/gerencial||
relatorios|relatorio|/relatorio||
relatorios|relatorio-semanal|/relatorio/semanal||
relatorios|potencia-ativa|/relatorio/potencia-ativa||
performance|monitor-ronda|/ronda/monitor||
performance|comentarios|/painel/comentarios||
cos|acompanhamento|/cos||
base|chaves-fontes|/tokens||admin
base|fontes-tempo-real|/admin/tempo-real||admin
base|de-para-equipamentos|/admin/de-para||admin"""
ASSINATURA_DA_PLATAFORMA = "47413fefea0b3c63"


def _decodificar(passe: str) -> tuple[dict, bytes, bytes]:
    corpo_b64, assin_b64 = passe.split(".")
    corpo = base64.urlsafe_b64decode(corpo_b64 + "=" * (-len(corpo_b64) % 4))
    assin = base64.urlsafe_b64decode(assin_b64 + "=" * (-len(assin_b64) % 4))
    return json.loads(corpo), corpo, assin


# ── o mapa ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_mapa_e_o_mesmo_da_plataforma():
    assert porta.texto_canonico_do_mapa() == TEXTO_DA_PLATAFORMA
    assert porta.assinatura_do_mapa() == ASSINATURA_DA_PLATAFORMA
    assert len(porta.MAPA) == 13 and len({(t.torre, t.tela) for t in porta.MAPA}) == 13


@pytest.mark.parametrize("caminho, tela", [
    ("/painel/sala-de-controle", "sala-de-controle"),
    ("/painel/sala-de-controle?usina=Usina%20X&aba=strings", "sala-de-controle"),
    ("/painel/analise-das-usinas", "analise-das-usinas"), ("/gerencial", "gerencial"), ("/relatorio", "relatorio"),
    ("/relatorio/semanal", "relatorio-semanal"), ("/relatorio/potencia-ativa", "potencia-ativa"),
    ("/ronda/monitor", "monitor-ronda"), ("/painel/comentarios", "comentarios"), ("/cos", "acompanhamento"),
    ("/tokens", "chaves-fontes"), ("/admin/tempo-real", "fontes-tempo-real"),
    ("/admin/de-para", "de-para-equipamentos"),
])
def test_cada_caminho_cai_na_tela_certa(caminho, tela):
    assert porta.tela_do_caminho(caminho).tela == tela
    assert porta.destino_permitido(caminho) == caminho


@pytest.mark.parametrize("ruim", [
    None, "", "gerencial", "//evil.example/x", "/\\evil.example", "https://evil.example/gerencial", "/login",
    "/os/", "/painel/nexus/entrar", "/gerencial#x", "/gerencial x", "/gerencial/../tokens", "/painel/comentarios'",
    '/painel/comentarios"', "/cos<b>", "/cos\n", "/" + "a" * 2048, "/api/macro", "/",
    "/historico-plataforma",                       # saiu do mapa em 11/10/2026 (Levi: "Pode matar a seção")
    # saíram do mapa em 03/12/2026, para a Sala de controle e a Análise das usinas
    "/tempo-real", "/tempo-real/pv", "/monitor", "/painel", "/painel/usina/297410", "/painel/falhas",
    "/gerencial/disponibilidade", "/gemeo/", "/gemeo/usina/12",
])
def test_destino_fora_do_mapa_e_recusado(ruim):
    assert porta.destino_permitido(ruim) is None


@pytest.mark.parametrize("bom", ["/painel/sala-de-controle?usina=S%C3%A3o%20Bento&aba=strings&inv=1,2",
                                 "/painel/analise-das-usinas?cliente=S%C3%A3o", "/gerencial?d=..",
                                 "/admin/de-para?usina=a.b"])
def test_destino_com_porcento_de_nome_de_usina_segue_valendo(bom):
    assert porta.destino_permitido(bom) == bom


@pytest.fixture
def mapa_com_resto(monkeypatch):
    """Uma tela de mentira com `<x>` e `<path:x>` (desde 03/12/2026 nenhuma do mapa tem): a regra do ponto codificado
    vale para o padrão, e a tela que voltar a ter um não pode reabrir o buraco."""
    t = porta.TelaDaPlataforma("performance", "de-mentira", "De mentira", "/gemeo/", ("/gemeo/<path:resto>",
                                                                                    "/painel/usina/<id>"), False)
    monkeypatch.setattr(porta, "_PADROES", porta._PADROES + tuple(
        (t, porta.re.compile(porta._fonte_do_padrao(p))) for p in (t.caminho,) + t.tambem))
    return t


@pytest.mark.parametrize("ruim", [
    # revisão de 10/10/2026: o ponto CODIFICADO. '/gemeo/%2e%2e/tokens' casava com /gemeo/<path:resto> e o navegador
    # resolve o %2e%2e como '..' (vai a /tokens); barra codificada vira outro segmento numa camada que decodifica
    "/gemeo/%2e%2e/tokens", "/gemeo/%2E%2E/%2e%2e/nexus/sair", "/gemeo/.%2e/tokens", "/gemeo/%2e/x", "/gemeo/./x",
    "/gemeo/%2e%2e%2ftokens", "/gemeo/x%5c..%5ctokens", "/painel/usina/%2e%2e", "/painel/usina/", "/painel/usina/1/2",
    "/gemeo", "/painel/usina/a'b",
])
def test_padrao_com_parametro_recusa_o_ponto_codificado(mapa_com_resto, ruim):
    assert porta.destino_permitido(ruim) is None


@pytest.mark.parametrize("bom", ["/gemeo/usina/12", "/painel/usina/S%C3%A3o%20Bento?hist=1&nome=S%C3%A3o",
                                 "/painel/usina/a.b", "/gemeo/usina/12?d=.."])
def test_padrao_com_parametro_aceita_o_porcento_do_nome(mapa_com_resto, bom):
    assert porta.destino_permitido(bom) == bom


def test_padroes_do_navegador_valem_igual_no_python():
    """As expressões que o porta.js usa para acender o item são as mesmas do Python (sem o "\\-" do re.escape)."""
    import re
    for t in porta.MAPA:
        for fonte in porta.padroes_do_navegador(t):
            assert "\\-" not in fonte and fonte.startswith("^") and fonte.endswith("$")
            assert re.compile(fonte)
    assert porta.padroes_do_navegador(porta.tela_do_caminho("/painel/sala-de-controle")) == ["^/painel/sala-de-controle$"]


def test_padroes_do_navegador_com_parametro(mapa_com_resto):
    assert porta.padroes_do_navegador(mapa_com_resto) == ["^/gemeo/$", "^/gemeo/[^?#]+$", "^/painel/usina/[^/?#]+$"]


# ── o passe ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_passe_assina_com_a_chave_e_vence_em_60_s():
    agora = time.time()
    passe = porta.montar_passe(CHAVE, "pessoa@exemplo.test", "Pessoa Teste", False, "/gerencial")
    dados, corpo, assin = _decodificar(passe)
    assert hmac.compare_digest(assin, hmac.new(CHAVE.encode(), corpo, hashlib.sha256).digest())
    assert dados["v"] == 1 and dados["email"] == "pessoa@exemplo.test" and dados["nome"] == "Pessoa Teste"
    assert dados["admin"] is False and dados["destino"] == "/gerencial"
    assert agora + 59 <= dados["vence"] <= agora + 60
    assert 16 <= len(dados["numero"]) <= 128 and all(c.isalnum() or c in "-_" for c in dados["numero"])
    assert "=" not in passe and "/" not in passe and "+" not in passe     # base64url sem preenchimento


def test_o_passe_muda_a_cada_abertura():
    passes = {porta.montar_passe(CHAVE, "p@exemplo.test", "P", True, "/painel/sala-de-controle") for _ in range(20)}
    numeros = {_decodificar(p)[0]["numero"] for p in passes}
    assert len(passes) == 20 and len(numeros) == 20


def test_outra_chave_nao_confere():
    _, corpo, assin = _decodificar(porta.montar_passe(CHAVE, "p@exemplo.test", "P", False, "/cos"))
    assert not hmac.compare_digest(assin, hmac.new(("d" * 40).encode(), corpo, hashlib.sha256).digest())


@pytest.mark.parametrize("chave", ["", None, "curta", "c" * 31])
def test_sem_chave_ou_chave_curta_nao_monta_passe(chave):
    assert porta.motivo_da_chave(chave)
    with pytest.raises(ValueError):
        porta.montar_passe(chave, "p@exemplo.test", "P", False, "/gerencial")


def test_o_motivo_da_chave_nunca_mostra_o_valor():
    assert "curta-secreta" not in (porta.motivo_da_chave("curta-secreta") or "")
    assert porta.motivo_da_chave(CHAVE) is None and porta.motivo_da_chave("  " + CHAVE + "  ") is None


def test_passe_para_fora_do_mapa_nao_sai():
    for ruim in ("//evil.example/", "/login", "https://evil.example/gerencial", "/tempo-real"):
        with pytest.raises(ValueError):
            porta.montar_passe(CHAVE, "p@exemplo.test", "P", False, ruim)


# ── a base da plataforma para o navegador ────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("valor, base", [
    ("", ""), (None, ""), ("  ", ""), ("https://app.exemplo.test", "https://app.exemplo.test"),
    ("https://app.exemplo.test/", "https://app.exemplo.test"), ("http://127.0.0.1:5150", "http://127.0.0.1:5150"),
    ("http://localhost:5150/", "http://localhost:5150"), ("https://app.exemplo.test/plataforma", "https://app.exemplo.test/plataforma"),
])
def test_base_da_plataforma(valor, base):
    assert porta.base_da_plataforma(valor) == base


@pytest.mark.parametrize("ruim", ["http://app.exemplo.test", "ftp://x.test", "https://x.test/a?b=1", "https://x.test/#a",
                                  "https://u:s@x.test", "https://x.test\\@127.0.0.1", "https://x .test", "javascript:x",
                                  "//x.test"])
def test_base_da_plataforma_recusa(ruim):
    with pytest.raises(ValueError):
        porta.base_da_plataforma(ruim)


@pytest.mark.parametrize("base, host, serve", [
    ("", "app.exemplo.test", True), ("https://app.exemplo.test", "app.exemplo.test", True),
    ("https://app.exemplo.test", "outro.exemplo.test", True),        # outra origem: quem recusa é o porta.js
    ("http://127.0.0.1:5050", "localhost", True), ("http://127.0.0.1:5050", "127.0.0.1:5070", True),
    ("http://127.0.0.1:5050", "prova.localhost:5192", True), ("http://localhost:5050", "[::1]:5070", True),
    ("http://127.0.0.1:5050", "app.exemplo.test", False), ("http://localhost:5050", "app.exemplo.test:443", False),
])
def test_base_em_loopback_so_serve_a_quem_abre_o_nexus_na_mesma_maquina(base, host, serve):
    """Revisão de 10/10/2026: com a NEXUS_PLATAFORMA_URL interna do servidor (http://127.0.0.1:...), o navegador de quem
    abre o Nexus por fora mandaria o passe, com o e-mail, à porta local da própria máquina."""
    motivo = porta.motivo_da_origem(base, host)
    assert (motivo is None) is serve
    if motivo:
        assert "127.0.0.1" not in motivo and "5050" not in motivo


# ── os dois lados de verdade (com o clone do PerformancePainel à mão) ────────────────────────────────────────────────
def _modulo_da_plataforma():
    raiz = os.environ.get("PLATAFORMA_REPO", "")
    arquivo = Path(raiz) / "plataforma" / "porta_nexus.py" if raiz else None
    if not arquivo or not arquivo.is_file():
        pytest.skip("PLATAFORMA_REPO não aponta para um clone do PerformancePainel com plataforma/porta_nexus.py")
    spec = importlib.util.spec_from_file_location("porta_nexus_da_plataforma", arquivo)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_com_o_clone_da_plataforma_o_mapa_e_a_regra_do_destino_sao_os_mesmos():
    pn = _modulo_da_plataforma()
    assert pn.texto_canonico_do_mapa() == porta.texto_canonico_do_mapa()
    assert pn.assinatura_do_mapa() == porta.assinatura_do_mapa()
    assert [t.nome for t in pn.MAPA] == [t.nome for t in porta.MAPA]
    casos = [t.caminho.replace("<id>", "297410") for t in porta.MAPA] + [
        "/painel/sala-de-controle?usina=a%20b&nome=X%27Y", "//evil.example", "/login", "/os/", "/gerencial#x",
        "/painel/comentarios'", "/gerencial/../tokens", "/painel/nexus/entrar", "/", "", "/gerencial?x=<b>",
        "/api/macro", "/gerencial/%2e%2e/tokens", "/gerencial%2fx", "/painel/analise-das-usinas?cliente=S%C3%A3o",
        "/gerencial?d=..", "/tempo-real", "/painel", "/painel/usina/1", "/gemeo/usina/1"]
    for c in casos:
        assert pn.destino_permitido(c) == porta.destino_permitido(c), c


def test_com_o_clone_da_plataforma_o_passe_do_nexus_e_aceito_uma_vez():
    pn = _modulo_da_plataforma()
    usados = pn.NumerosUsados()
    passe = porta.montar_passe(CHAVE, "Pessoa@Exemplo.test", "Pessoa Teste", True,
                               "/painel/sala-de-controle?usina=12&aba=strings")
    lido = pn.ler_passe(passe, CHAVE, time.time(), usados)
    assert lido == {"email": "pessoa@exemplo.test", "nome": "Pessoa Teste", "admin": True,
                    "destino": "/painel/sala-de-controle?usina=12&aba=strings"}
    with pytest.raises(pn.PasseRecusado, match="já foi usado"):
        pn.ler_passe(passe, CHAVE, time.time(), usados)
    with pytest.raises(pn.PasseRecusado, match="venceu"):
        pn.ler_passe(porta.montar_passe(CHAVE, "p@exemplo.test", "P", False, "/cos"), CHAVE, time.time() + 61, usados)
    with pytest.raises(pn.PasseRecusado, match="assinatura"):
        pn.ler_passe(porta.montar_passe(CHAVE, "p@exemplo.test", "P", False, "/cos"), "d" * 40, time.time(), usados)
    corpo, assin = porta.montar_passe(CHAVE, "p@exemplo.test", "P", False, "/cos").split(".")
    dados = json.loads(base64.urlsafe_b64decode(corpo + "=" * (-len(corpo) % 4)))
    dados["admin"] = True                                    # alguém tenta virar admin no caminho
    adulterado = base64.urlsafe_b64encode(json.dumps(dados).encode()).decode().rstrip("=") + "." + assin
    with pytest.raises(pn.PasseRecusado, match="assinatura"):
        pn.ler_passe(adulterado, CHAVE, time.time(), usados)
    # o da senha de administrador do Nexus também entra (e-mail da reserva, num domínio que não existe)
    lido = pn.ler_passe(porta.montar_passe(CHAVE, porta.EMAIL_DA_SENHA_DE_ADMIN, porta.NOME_DA_SENHA_DE_ADMIN, True,
                                           "/tokens"), CHAVE, time.time(), usados)
    assert lido["email"] == porta.EMAIL_DA_SENHA_DE_ADMIN and lido["admin"] is True
