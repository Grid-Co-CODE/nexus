"""A visão Por cluster fora do PCM (02/01/2027, Levi: "bota tanto para visão do cliente quanto da visão de programação
semanal e visão do responsável"): a Minha equipe, com só as usinas do responsável, e o Quadro da semana do cliente, com só
as usinas dele e sem nada que seja da Grid."""
import json
from datetime import date, timedelta
from urllib.parse import urlencode

import pytest
from test_campo_minha_equipe_30_11 import CICLANO, URL, pagina  # noqa: F401  (fixture)
from test_campo_responsaveis import banco, manut, tela  # noqa: F401  (fixtures)
from test_campo_visao_cliente_0511 import cliente_tela  # noqa: F401  (fixture)
from test_clientes_versoes_entrega2 import _cliente, _semana, _tarefa, dados  # noqa: F401  (fixture)

from nexus.campo import versao_cliente as VCL
from nexus.pcm import quadro as Q
from nexus.torres.campo.minha_equipe_tela import semanas_da_revisao


def _dados(html: str) -> dict:
    return json.loads(html.split('id="qc-dados">', 1)[1].split("</script>", 1)[0])


# ── a Minha equipe ──────────────────────────────────────────────────
def _pagina(c, caminho=URL, **q) -> str:
    r = c.get(caminho, query_string=dict({"responsavel": CICLANO}, **q))
    assert r.status_code == 200, r.status_code
    return r.get_data(as_text=True)


def test_a_minha_equipe_abre_na_semana_e_troca_para_por_cluster(pagina, logado):
    html = _pagina(logado)
    assert 'data-me-ver="cluster"' in html and 'id="qc-dados"' not in html and "q-quadro" in html
    html = _pagina(logado, ver="cluster")
    d = _dados(html)
    # só as usinas do responsável, com a usina do cadastro em cada uma (o filtro da página é por ela)
    assert {c["nome"] for c in d["clusters"]} == {"SP Norte 01", "SP Norte 02"}
    assert all(u.get("id") for u in d["us"]) and len(d["us"]) == 2
    assert {k[0] for g in d["g"] for k in g["tk"]} == {"19533", "19540", "19541", "19542", "19600"}
    assert "q-quadro" not in html and "pcm-quadro-cluster.js" in html
    # a escolha fica na sessão, e a do Quadro do PCM é outra
    assert 'id="qc-dados"' in _pagina(logado)
    assert 'id="qc-dados"' not in _pagina(logado, "/t/pcm/quadro")
    assert 'id="qc-dados"' not in _pagina(logado, ver="semana")


def test_por_cluster_as_que_nao_couberam_ficam_em_cada_cluster(pagina, logado):
    html = _pagina(logado, ver="cluster")
    assert "ver=cluster" in html.split('data-me-pedaco-url="', 1)[1].split('"', 1)[0]   # o pedaço sabe a visão dela
    fora = [g for g in _dados(html)["g"] if g["b"] == "fora"]
    assert [g["tk"][0][0] for g in fora] == ["19600"]
    for ver, tem in (("semana", True), ("cluster", False)):
        assert ("19600" in _pagina(logado, URL + "/blocos", ver=ver)) is tem, ver


def test_a_janela_da_os_na_minha_equipe_le_pela_rota_dela(pagina, logado):
    d = json.loads(_pagina(logado, ver="cluster").split('id="q-dados">', 1)[1].split("</script>", 1)[0])
    assert d["url_os"].startswith(URL + "/os?")
    r = logado.get(d["url_os"] + "&os=19533")
    assert r.status_code == 200 and [i["os"] for i in r.get_json()["itens"]] == ["19533"]
    assert logado.get(URL + "/os?os=1").status_code == 404


def test_a_rota_da_os_tem_o_portao_da_visao_do_responsavel(pagina, app):
    assert app.test_client().get(URL + "/os?os=19533").status_code in (302, 401)


def test_a_proxima_semana_que_se_revisa_na_sexta():
    chip = lambda w, o, atual=False, **q: {"w": w, "o": o, "atual": atual, "rotulo": f"Semana {w}",  # noqa: E731
                                           "href": "?" + urlencode(dict(q, equipe="Equipe X"))}
    velhas = [chip("2026-W46", 1, True, semana="2026-W46"), chip("2026-W45", 1, semana="2026-W45")]
    rascunho = chip("2026-W47", 0, rodada="20261113-100000-2026-W47")
    sexta = date(2026, 11, 13)
    # a que vale e o rascunho da próxima; a que já passou fica no Quadro, e o filtro do Quadro não entra
    assert [(s["pede"], s["atual"]) for s in semanas_da_revisao([rascunho] + velhas, sexta)] == [
        ("rodada=20261113-100000-2026-W47", False), ("semana=2026-W46", True)]
    assert semanas_da_revisao(velhas, sexta) == [] == semanas_da_revisao([], sexta)     # uma só: sem seletor
    # aberto o rascunho no fim de semana, a publicada mais nova continua ali, para voltar
    nele = [dict(rascunho, atual=True)] + [dict(c, atual=False) for c in velhas]
    assert [s["atual"] for s in semanas_da_revisao(nele, date(2026, 11, 14))] == [True, False]


def test_o_topo_da_minha_equipe_leva_a_outra_semana(pagina, logado, monkeypatch):
    from nexus.torres.campo import minha_equipe_tela as MET
    monkeypatch.setattr(MET, "semanas_da_revisao", lambda chips, hoje: [
        {"rotulo": "Semana 47 · rascunho do Nexus", "atual": False, "pede": "rodada=R1"},
        {"rotulo": "Semana 46", "atual": True, "pede": "semana=2026-W46"}] if chips else [])
    html = _pagina(logado, semana="", q="inversor")
    nav = html.split('aria-label="Semanas">', 1)[1].split("</nav>", 1)[0]
    assert 'data-me-sem="rodada=R1"' in nav and nav.count('aria-current="page"') == 1
    href = nav.split('href="', 1)[1].split('"', 1)[0].replace("&amp;", "&")
    assert href.startswith(URL + "?responsavel=") and "q=inversor" in href and href.endswith("&rodada=R1")
    assert "semana=" not in href


# ── o cliente ───────────────────────────────────────────────────────
HOJE = date(2026, 11, 10)                      # terça
SEG = date(2026, 11, 9)
IDS = {"Altair": 1, "Brodowski 1": 2, "Coração 1": 3}


def _por_cluster(rows, **kw):
    return VCL.por_cluster([_semana(SEG, rows)], IDS.get, {1, 2}, date(2026, 11, 1), HOJE, {1: "Altair", 2: "Brodowski 1"}, **kw)


def test_o_cliente_ve_a_semana_por_cluster_dia_e_turno():
    r = _por_cluster([
        dict(_tarefa("102", "Altair", SEG, status="pausado"), h_ini="13:30"),
        dict(_tarefa("101", "Altair", SEG, tarefa="[Grid Co.] - MPM - Trafo"), h_ini="10:00"),
        dict(_tarefa("100", "Brodowski 1", SEG, status="Não Iniciada", tipo="Corretiva", tarefa="Troca do inversor 3"), h_ini="08:00"),
        dict(_tarefa("103", "Altair", SEG, status="Não Iniciada"), h_ini="19:00"),
        dict(_tarefa("200", "Coração 1", SEG), h_ini="07:30"),
        dict(_tarefa("104", "Brodowski 1", SEG + timedelta(days=1), status="Não Iniciada"), cluster="SP Sul")])
    assert [(c["nome"], c["n"], c["usinas"]) for c in r["clusters"]] == [
        ("SP Norte", 4, ["Altair", "Brodowski 1"]), ("SP Sul", 1, ["Brodowski 1"])]
    seg = r["clusters"][0]["dias"][0]
    # a ordem é a da equipe, contada só entre as OS do cliente (a 200, de outro, não deixa buraco nem aparece)
    assert [[k["os"] for k in t] for t in seg["turnos"]] == [["100", "101"], ["102"], ["103"]] and seg["n"] == 4
    assert [d["id"] for d in r["clusters"][0]["dias"]] == ["seg", "ter", "qua", "qui", "sex"]
    k100, k101 = seg["turnos"][0]
    assert (k100["p"], k100["situacao"], k101["titulo"]) == (0, "não iniciada", "MPM - Trafo")
    assert seg["turnos"][1][0]["situacao"] == "pausada"


def test_o_por_cluster_do_cliente_nao_leva_nada_da_grid():
    linha = dict(_tarefa("101", "Altair", SEG), criticidade="RPN 12", motivo="Sem capacidade da equipe", etiquetas="Interna",
                 duracao="7:45")
    r = str(_por_cluster([linha]))
    for interno in ("Secreto", "interno", "RPN", "capacidade", "Interna", "7:45", "7.75", "[Grid Co.]", "08:00"):
        assert interno not in r, interno


def test_a_semana_do_cliente_por_cluster_e_a_mesma_do_kanban():
    antes = SEG - timedelta(days=7)
    semanas = [_semana(antes, [_tarefa("90", "Altair", antes)]), _semana(SEG, [_tarefa("101", "Altair", SEG)])]
    for pedida, os_n in (("", "101"), (antes.isoformat(), "90"), ("lixo", "101")):
        args = (semanas, IDS.get, {1, 2}, date(2026, 11, 1), HOJE, {1: "Altair"})
        a, b = VCL.por_cluster(*args, pedida=pedida), VCL.kanban(*args, pedida=pedida)
        assert [k["os"] for t in a["clusters"][0]["dias"][0]["turnos"] for k in t] == [os_n]
        assert [k["os"] for k in b["colunas"][0]["cartoes"]] == [os_n]
    assert VCL.por_cluster(semanas, IDS.get, {1, 2}, date(2026, 8, 1), HOJE) is None


@pytest.fixture
def quadro_do_cliente(app, dados, cliente_tela, tmp_path):  # noqa: F811
    hoje = Q.hoje()
    fonte = tmp_path / "banco_dados.json"
    fonte.write_text(json.dumps({"semana_ativa": _semana(hoje, [])["week"], "semanas": [_semana(hoje, [
        _tarefa("7101", "Altair", hoje), dict(_tarefa("7102", "Coração 1", hoje), cluster="Cluster de Outro")])]}), encoding="utf-8")
    app.config["NEXUS_PCM_FONTE"] = str(fonte)
    return _cliente(app, dados, ["campo/cliente", "pcm/quadro"])


def test_a_tela_do_cliente_troca_de_visao(quadro_do_cliente):
    c = quadro_do_cliente
    html = c.get("/t/pcm/quadro").get_data(as_text=True)
    assert 'class="q-quadro"' in html and 'class="qc-grade"' not in html and "ver=cluster" in html
    html = c.get("/t/pcm/quadro?ver=cluster").get_data(as_text=True)
    assert 'class="qc-grade"' in html and 'class="q-quadro"' not in html and "SP Norte" in html
    assert 'href="/t/campo/cliente/os/7101?volta=/t/pcm/quadro"' in html
    for dos_outros in ("7102", "Coração 1", "Cluster de Outro", "Secreto", "interno", "qc-dados", "Reprogramar", "Gravar", "RPN"):
        assert dos_outros not in html, dos_outros
    # fica na visão escolhida ao trocar de semana, e a janela da OS do PCM segue fechada para ele
    assert 'class="qc-grade"' in c.get("/t/pcm/quadro").get_data(as_text=True)
    assert c.get("/t/pcm/quadro/os?os=7101").status_code in (403, 404)
    assert c.get("/t/campo/responsaveis/equipe/os?os=7101").status_code in (302, 403, 404)
