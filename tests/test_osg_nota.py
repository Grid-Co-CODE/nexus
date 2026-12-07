"""Levar os dias da OS à nota do Fracttal (06/12/2026, o desenho da OS pelo link, seção 7): cada dia fechado (APR e RDO,
ou justificado) vira uma linha na nota da OS, com o login do Fracttal de quem clica no mural, e um evento `nota` por dia
para não repetir. O Fracttal é falso aqui (`_na_nota` trocado); banco falso, Radar falso, relógio parado."""
import pytest
from test_setor_telas import ANA, _como, _sem_copias, setores  # noqa: F401 — o portão por setor

from nexus.engenharia import os_equipe
from nexus.sso import osg
from nexus.sso import tabelas as T
from nexus.torres.oscreator import ponte as P
from nexus.torres.zeladoria import osg_nota as N
from tests.test_sso_api import banco, sso  # noqa: F401 — as fixtures do SSO
from tests.test_zeladoria_seguranca_os import MESMO, mural  # noqa: F401 — o mural com 01/12 verde, 02/12 só APR, 03/12 justificado

URL = "/os/_nexus/osg/nota"


@pytest.fixture
def fracttal(mural, monkeypatch):
    levadas = []
    monkeypatch.setattr(P, "sessao_do_os", lambda app: {"jwt": "jwt-de-teste", "conta": {"email": "conta@exemplo.test"}})
    monkeypatch.setattr(os_equipe, "ler_os", lambda folio: {"wid": 777, "os": folio, "status": "Em processo", "nota": ""})

    def na_nota(app, s, o, linhas):
        levadas.append((o["wid"], list(linhas)))
        return "sim"
    monkeypatch.setattr(N, "_na_nota", na_nota)
    mural.levadas = levadas
    return mural


def _notas(app):
    return [e for e in app.g.estado["abas"].get(T.ABA_OSG) or [] if e.get("evento") == "nota"]


def test_leva_so_os_dias_fechados_em_ordem_e_nao_repete(fracttal, logado):
    r = logado.post(URL, headers=MESMO, json={"numero": "15872"})
    assert r.status_code == 200, r.get_json()
    assert r.get_json() == {"ok": True, "levadas": 2}
    [(wid, linhas)] = fracttal.levadas
    assert wid == 777 and [l[:12] for l in linhas] == ["[01/12/2026]", "[03/12/2026]"]   # o 02/12 (só APR) espera o RDO
    assert linhas[0].startswith("[01/12/2026] APR ok (1 assinatura) · RDO: avanço 30% trecho norte")
    assert linhas[1] == "[03/12/2026] Sem atividade: Chuva (chuva forte)"
    notas = _notas(fracttal)
    assert sorted(e["data"] for e in notas) == ["2026-12-01", "2026-12-03"] and notas[0]["texto"] == linhas[0]
    r = logado.post(URL, headers=MESMO, json={"numero": "15872"})
    assert r.get_json() == {"ok": True, "levadas": 0} and len(fracttal.levadas) == 1        # o 2º clique não repete


def test_fracttal_fora_nao_grava_evento(fracttal, logado, monkeypatch):
    def fora(app, s, o, linhas):
        raise ConnectionError("o Fracttal não respondeu")
    monkeypatch.setattr(N, "_na_nota", fora)
    r = logado.post(URL, headers=MESMO, json={"numero": "15872"})
    assert r.status_code == 502 and "Fracttal" in r.get_json()["erro"] and _notas(fracttal) == []


def test_nota_que_nao_pode_mudar_fica_no_nexus(fracttal, logado, monkeypatch):
    monkeypatch.setattr(N, "_na_nota", lambda app, s, o, linhas: "a OS está concluída: a nota não muda")
    r = logado.post(URL, headers=MESMO, json={"numero": "15872"})
    assert r.status_code == 409 and "concluída" in r.get_json()["erro"] and _notas(fracttal) == []


def test_sem_login_do_fracttal_pede_login(fracttal, logado, monkeypatch):
    monkeypatch.setattr(P, "sessao_do_os", lambda app: {})
    r = logado.post(URL, headers=MESMO, json={"numero": "15872"})
    assert r.status_code == 401 and "/os/login" in r.get_json()["login"] and fracttal.levadas == []


def test_os_que_o_fracttal_nao_acha(fracttal, logado, monkeypatch):
    monkeypatch.setattr(os_equipe, "ler_os", lambda folio: None)
    r = logado.post(URL, headers=MESMO, json={"numero": "15872"})
    assert r.status_code == 404 and fracttal.levadas == []


def test_leitura_da_os_que_falha_vira_frase_e_nao_500(fracttal, logado, monkeypatch):
    """Prova no Fracttal de verdade de 07/12/2026 (OS 21613 do TESTE - PA): a leitura da OS pelo nº (REST) recusada,
    "sem a credencial" na cópia e "Recusado" pela cota da empresa no servidor, saía como erro 500 em HTML."""
    from nexus.campo.fracttal import Recusado

    def recusa(folio):
        raise Recusado("a cota do Fracttal")
    monkeypatch.setattr(os_equipe, "ler_os", recusa)
    r = logado.post(URL, headers=MESMO, json={"numero": "15872"})
    assert r.status_code == 502 and "Tente de novo" in r.get_json()["erro"]
    assert fracttal.levadas == [] and _notas(fracttal) == []


def test_pedido_de_outro_site_e_quem_nao_tem_o_mural(fracttal, logado, setores):
    r = logado.post(URL, headers={"Origin": "https://malicioso.test"}, json={"numero": "15872"})
    assert r.status_code == 403
    r = _como(fracttal, ANA).post(URL, headers=MESMO, json={"numero": "15872"})
    assert r.status_code == 403 and fracttal.levadas == []


def test_o_mural_mostra_quantas_esperam(fracttal, logado):
    html = logado.get("/t/zeladoria/seguranca-os").get_data(as_text=True)
    assert 'data-levar="15872"' in html and "Levar à nota (2)" in html
    logado.post(URL, headers=MESMO, json={"numero": "15872"})
    html = logado.get("/t/zeladoria/seguranca-os").get_data(as_text=True)
    assert 'data-levar="15872"' not in html


def test_dias_para_a_nota_regra_pura():
    from datetime import date
    ds = [{"data": date(2026, 12, 1), "estado": "verde"}, {"data": date(2026, 12, 2), "estado": "amarelo"},
          {"data": date(2026, 12, 3), "estado": "azul"}, {"data": date(2026, 12, 4), "estado": "vermelho"},
          {"data": date(2026, 12, 6), "estado": "cinza"}]
    eventos = [{"evento": "nota", "data": "2026-12-01", "os_link": "1"}]
    assert [d["data"].day for d in osg.dias_para_a_nota(ds, eventos)] == [3]


def test_sessao_cassada_no_fracttal_nao_vira_laco_de_login(fracttal, logado, monkeypatch):
    """Revisão final de 06/12/2026: com o token cassado antes do exp, o /os/login com o JWT morto no cookie voltava
    direto ao mural, e o clique seguinte ia ao login de novo. A mesma saída do comentário da Engenharia (ponte.py):
    quem entrou pela Microsoft perde o cookie do OS Creator; quem entrou pelo Fracttal sai do Nexus junto."""
    import nexus.auth as A

    class SessionExpired(Exception):
        pass

    def cassada(app, s, o, linhas):
        raise SessionExpired()
    monkeypatch.setattr(N, "_na_nota", cassada)
    monkeypatch.setattr(A, "via_fracttal", lambda: False)
    r = logado.post(URL, headers=MESMO, json={"numero": "15872"})
    assert r.status_code == 401 and r.get_json()["login"]
    assert any(c.startswith("os_sessao=;") for c in r.headers.getlist("Set-Cookie"))     # o cookie morto sai
    monkeypatch.setattr(A, "via_fracttal", lambda: True)
    r = logado.post(URL, headers=MESMO, json={"numero": "15872"})
    j = r.get_json()
    assert r.status_code == 401 and j["sessao_encerrada"] and "/entrar" in j["entrar"] and _notas(fracttal) == []
