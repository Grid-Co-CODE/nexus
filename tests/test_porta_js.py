"""As contas do porta.js (porta única, 09/10/2026), rodadas no node: o item que acende pelo caminho que a moldura avisa
(as expressões vêm do mapa do servidor), o endereço que o Nexus mostra (`?p=` só fora da entrada padrão) e, pela página
falsa, o passe que não sai para outra origem e a renovação da sessão da plataforma. O seletor de usina do Diagnóstico e
o modo TV do Painel NOC saíram com as duas telas (03/12/2026)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from nexus.performance import porta

JS = Path(__file__).resolve().parents[1] / "nexus" / "static" / "porta.js"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")

TELAS = [{"url": f"/nexus/t/{t.torre}/{t.tela}", "nome": t.nome, "caminho": t.caminho if porta.concreto(t) else "",
          "padroes": porta.padroes_do_navegador(t)} for t in porta.MAPA]


def rodar(expressao, **valores):
    script = ("const P = require(process.argv[1]); const V = JSON.parse(process.argv[2]);"
              f"process.stdout.write(JSON.stringify({expressao}));")
    r = subprocess.run(["node", "-e", script, str(JS), json.dumps(valores)], capture_output=True, text=True,
                       encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


@pytest.mark.parametrize("caminho, url", [
    ("/painel/sala-de-controle", "/nexus/t/performance/sala-de-controle"),
    ("/painel/sala-de-controle?usina=12&aba=strings", "/nexus/t/performance/sala-de-controle"),
    ("/painel/analise-das-usinas", "/nexus/t/performance/analise-das-usinas"), ("/gerencial", "/nexus/t/performance/gerencial"),
    ("/cos", "/nexus/t/cos/acompanhamento"), ("/tokens", "/nexus/t/base/chaves-fontes"),
    ("/relatorio/semanal", "/nexus/t/relatorios/relatorio-semanal"),
])
def test_o_item_que_acende_e_o_do_mapa(caminho, url):
    t = rodar("P.telaDoCaminho(V.telas, V.c)", telas=TELAS, c=caminho)
    assert t["url"] == url
    # a mesma resposta do Python
    assert porta.tela_do_caminho(caminho).tela == url.rsplit("/", 1)[1]


@pytest.mark.parametrize("caminho", ["/login", "/", "/os/", "/painel/nexus/entrar", "/api/macro",
                                     "/tempo-real", "/painel", "/painel/usina/12", "/painel/falhas", "/gemeo/usina/3"])
def test_fora_do_mapa_nada_acende(caminho):
    assert rodar("P.telaDoCaminho(V.telas, V.c)", telas=TELAS, c=caminho) is None


def test_o_endereco_no_nexus_so_leva_p_fora_da_entrada_padrao():
    sala = next(t for t in TELAS if t["url"].endswith("/sala-de-controle"))
    assert rodar("P.enderecoNoNexus(V.t, '/painel/sala-de-controle')", t=sala) == "/nexus/t/performance/sala-de-controle"
    assert rodar("P.enderecoNoNexus(V.t, '/painel/sala-de-controle?usina=A%20B')", t=sala) == \
        "/nexus/t/performance/sala-de-controle?p=%2Fpainel%2Fsala-de-controle%3Fusina%3DA%2520B"


def test_so_caminho_local_da_plataforma_e_aceito_no_aviso_da_moldura():
    assert rodar("['/painel', '/x?y=1'].map(P.caminhoAceito)") == [True, True]
    assert rodar("['//evil.example', '/\\\\evil', 'https://evil.example/', '', null, 5].map(P.caminhoAceito)") == \
        [False] * 6


# ── a página: nada sai para outra origem (revisão de 10/10/2026) ─────────────────────────────────────────────────────
FALSA = Path(__file__).resolve().parent / "porta_pagina_falsa.js"
PAGINA = "https://app.exemplo.test/nexus/t/performance/sala-de-controle"


def pagina(**cfg):
    cfg.setdefault("pagina", PAGINA)
    r = subprocess.run(["node", str(FALSA), str(JS), json.dumps(cfg)], capture_output=True, text=True,
                       encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _dados(plataforma, **extra):
    return {"plataforma": plataforma, "url": "/nexus/t/performance/sala-de-controle", "destino": "/painel/sala-de-controle",
            "telas": TELAS, **extra}


@pytest.mark.parametrize("plataforma", ["", "https://app.exemplo.test"])
def test_na_mesma_origem_o_passe_vai(plataforma):
    feito = pagina(dados=_dados(plataforma), moldura=True)
    assert feito["envios"] == 1 and feito["alerta"] is None and feito["pedidos"] == []


@pytest.mark.parametrize("plataforma", ["http://127.0.0.1:5050", "https://outra.exemplo.test", "http://app.exemplo.test"])
def test_em_outra_origem_o_passe_nao_sai(plataforma):
    """O porta.js avisava e enviava o formulário assim mesmo: com a NEXUS_PLATAFORMA_URL interna do servidor
    (http://127.0.0.1:...), cada visitante mandava um passe válido, com o e-mail dele, à porta local da própria máquina."""
    feito = pagina(dados=_dados(plataforma), moldura=True)
    assert feito["envios"] == 0 and feito["pedidos"] == []
    assert "outra origem" in feito["alerta"]


# ── a sessão da plataforma vencida ou vencendo (auditoria A5 da porta única, 10/10/2026) ──────────────────────────────
# O protocolo combinado com a plataforma: a página dela em modo Nexus, ao receber 401 numa chamada de dado, manda
# {tipo: "nexus:sessao-vencida", caminho} à moldura; a moldura pede um passe novo ao Nexus e reabre a mesma tela, no
# máximo 1 vez a cada 60 s. E renova sozinha a cada 11 h (a sessão do passe vale 12 h). O caso: o Painel NOC (que saiu
# em 03/12/2026) desenhava "Energia perdida 0,0 MWh" depois das 12 h.
SALA = "/painel/sala-de-controle"
RENOVAR = "/nexus/t/performance/sala-de-controle/passe"
URL_RENOVAR = "https://app.exemplo.test" + RENOVAR
ENTRAR_PLATAFORMA = "https://app.exemplo.test/painel/nexus/entrar"
PASSE_NOVO = {URL_RENOVAR: {"status": 200, "json": {"ok": True, "passe": "passe-novo", "destino": SALA}}}
VENCIDA = {"tipo": "nexus:sessao-vencida", "caminho": SALA + "?x=1"}


def _renova(passos, respostas=None, **extra):
    return pagina(dados=_dados("", renovar=RENOVAR, **extra), moldura=True, respostas=respostas or PASSE_NOVO,
                  passos=passos)


def _corpos_para(feito, url):
    return [c for p, c in zip(feito["pedidos"], feito["corpos"]) if p["url"] == url]


def test_as_regras_puras_da_reabertura():
    assert rodar("[P.podeReabrir(0, 5), P.podeReabrir(1000, 60999), P.podeReabrir(1000, 61000)]") == [True, False, True]
    assert rodar("P.caminhoParaReabrir(V.telas, '/cos', '/gerencial')", telas=TELAS) == "/cos"
    # fora do mapa (o login da plataforma, uma tela que saiu) ou o que não é caminho local: o último caminho que a
    # moldura avisou
    for ruim in ["/login", "//evil.example/gerencial", "https://evil.example/gerencial", "/painel", None, 5]:
        assert rodar("P.caminhoParaReabrir(V.telas, V.r, '/gerencial')", telas=TELAS, r=ruim) == "/gerencial", ruim
    assert rodar("P.RENOVA_A_CADA_MS") == 11 * 3600 * 1000


def test_a_sessao_vencida_pede_passe_novo_e_reabre_a_mesma_tela():
    feito = _renova([{"mensagem": VENCIDA}])
    # o caminho que a plataforma mandou
    assert _corpos_para(feito, URL_RENOVAR) == ["p=%2Fpainel%2Fsala-de-controle%3Fx%3D1"]
    # a moldura abriu na carga (o passe da página) e reabriu com o passe novo
    assert feito["envios"] == 2 and feito["passes"] == ["passe-da-pagina", "passe-novo"]
    assert feito["alerta"] is None


def test_no_maximo_uma_reabertura_a_cada_60_s():
    feito = _renova([{"mensagem": VENCIDA}, {"avancar": 30 * 1000}, {"mensagem": VENCIDA}])
    assert len(_corpos_para(feito, URL_RENOVAR)) == 1 and feito["envios"] == 2
    assert "venceu de novo" in feito["alerta"]
    # passados os 60 s, reabre de novo
    feito = _renova([{"mensagem": VENCIDA}, {"avancar": 61 * 1000}, {"mensagem": VENCIDA}])
    assert len(_corpos_para(feito, URL_RENOVAR)) == 2 and feito["envios"] == 3


@pytest.mark.parametrize("passo", [{"mensagem": VENCIDA, "origem": "https://outra.exemplo.test"},
                                   {"mensagem": VENCIDA, "de": "outra"},
                                   {"mensagem": {"tipo": "nexus:outra-coisa", "caminho": SALA}}])
def test_aviso_de_outra_origem_ou_de_outra_janela_e_ignorado(passo):
    """A mesma conferência do "nexus:rota": só a moldura, só a origem da plataforma."""
    feito = _renova([passo])
    assert _corpos_para(feito, URL_RENOVAR) == [] and feito["envios"] == 1


def test_caminho_fora_do_mapa_reabre_o_ultimo_que_a_moldura_avisou():
    feito = _renova([{"mensagem": {"tipo": "nexus:rota", "caminho": "/cos"}},
                     {"mensagem": {"tipo": "nexus:sessao-vencida", "caminho": "/login?next=/cos"}}])
    assert _corpos_para(feito, URL_RENOVAR) == ["p=%2Fcos"]


def test_com_a_sessao_do_nexus_encerrada_a_janela_vai_ao_login():
    respostas = {URL_RENOVAR: {"status": 401, "json": {"ok": False, "sessao_encerrada": True,
                                                       "entrar": "/nexus/entrar?motivo=venceu"}}}
    feito = _renova([{"mensagem": VENCIDA}], respostas)
    assert feito["entrarDeNovo"] == "/nexus/entrar?motivo=venceu" and feito["envios"] == 1
    # sem sessão nenhuma o portão responde com o salto ao Entrar (o fetch vê opaqueredirect)
    feito = _renova([{"mensagem": VENCIDA}], {URL_RENOVAR: {"status": 0, "tipo": "opaqueredirect"}})
    assert feito["entrarDeNovo"] == "" and feito["envios"] == 1


def test_o_nexus_sem_passe_avisa_e_nao_mexe_na_moldura():
    feito = _renova([{"mensagem": VENCIDA}], {URL_RENOVAR: {"status": 500}})
    assert feito["envios"] == 1 and "não conseguiu renov" in feito["alerta"]


def test_a_renovacao_sozinha_a_cada_11_h_sem_recarregar_a_tela():
    """A aba aberta (esquecida o dia todo): antes das 12 h, um passe novo abre outra sessão na plataforma, por fetch (o 303 não é
    seguido), sem recarregar a moldura (nada do que a pessoa tinha na tela se perde)."""
    respostas = {**PASSE_NOVO, ENTRAR_PLATAFORMA: {"status": 0, "tipo": "opaqueredirect"}}
    antes = _renova([{"avancar": 10 * 3600 * 1000}, {"intervalo": True}, {"visivel": True}], respostas)
    assert antes["intervalos"] >= 1 and _corpos_para(antes, URL_RENOVAR) == []          # 10 h: ainda não
    feito = _renova([{"avancar": 11 * 3600 * 1000}, {"intervalo": True}, {"intervalo": True}], respostas)
    assert _corpos_para(feito, URL_RENOVAR) == ["p=%2Fpainel%2Fsala-de-controle"]         # uma vez só
    assert _corpos_para(feito, ENTRAR_PLATAFORMA) == ["passe=passe-novo"]
    assert feito["envios"] == 1                                                          # a moldura não recarregou
    # e de novo 11 h depois
    feito = _renova([{"avancar": 11 * 3600 * 1000}, {"intervalo": True}, {"avancar": 11 * 3600 * 1000},
                     {"visivel": True}], respostas)
    assert len(_corpos_para(feito, ENTRAR_PLATAFORMA)) == 2


def test_a_renovacao_sozinha_acompanha_o_caminho_da_moldura():
    respostas = {**PASSE_NOVO, ENTRAR_PLATAFORMA: {"status": 0, "tipo": "opaqueredirect"}}
    feito = _renova([{"mensagem": {"tipo": "nexus:rota", "caminho": "/gerencial"}}, {"avancar": 11 * 3600 * 1000},
                     {"intervalo": True}], respostas)
    assert _corpos_para(feito, URL_RENOVAR) == ["p=%2Fgerencial"]


@pytest.mark.parametrize("plataforma", ["http://127.0.0.1:5050", "https://outra.exemplo.test"])
def test_em_outra_origem_nada_renova(plataforma):
    feito = pagina(dados=_dados(plataforma, renovar=RENOVAR), moldura=True, respostas=PASSE_NOVO,
                   passos=[{"mensagem": VENCIDA, "origem": plataforma}, {"avancar": 12 * 3600 * 1000},
                           {"intervalo": True}])
    assert feito["pedidos"] == [] and feito["envios"] == 0
