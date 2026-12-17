"""O serviço de zeladoria na tela OS em campo e a OS do Fracttal ao aprovar (07/12/2026; `servicos_tela.py` e
`servico_os.py`). Levi: "Depois da Zeladoria revisar e aprovar tudo ela cria e já finaliza, com a data de início e fim"; "O
padrão preenchido leva em consideração as OSs com o tipo de tarefa 'Zeladoria' no fractal". Fracttal falso (os testes
nunca falam com o Fracttal), Radar falso; empresas e usinas fictícias."""
from datetime import date

import pytest
from test_setor_telas import ANA, _como, _sem_copias, setores  # noqa: F401 — o portão por setor

from nexus.sso import osg
from nexus.sso import osg_rotas as O
from nexus.sso import servicos as S
from nexus.torres.zeladoria import servico_os as SO
from tests.test_sso_api import banco, sso  # noqa: F401 — as fixtures do SSO
from tests.test_zeladoria_seguranca_os import MESMO, mural  # noqa: F401

NOVO = {"usina_id": "u1", "servico": "rocagem", "fornecedor_id": "f-y", "data_inicio": "2026-12-08",
        "data_fim": "2026-12-12"}


@pytest.fixture
def zs(mural):
    O._radar()["usinas"] = [{"id": "u1", "usina": "Usina Teste", "cliente": "Cliente A", "excluido": False}]
    for o in O._radar()["ordens_servico"]:
        o["usina_id"] = "u1" if o["usina_texto"] == "Usina Teste" else "u2"
    return mural


def _finalizado(app):
    S.criar(app.g, O._radar(), {**NOVO, "data_inicio": "2026-12-08"}, "z", hoje=date(2026, 12, 8))
    s = S.linha(app.g.estado["abas"], "S1")
    app.g.aplicar([S._upsert({**s, "status": "finalizado", "final_texto": "tudo roçado"})],
                  {"email": "t", "status": "aprovado"}, app.g.estado["versao"], interno=True)


def test_novo_servico_pela_tela(zs, logado):
    r = logado.post("/t/zeladoria/os-campo/servico/novo", headers=MESMO, data=NOVO)
    assert r.status_code == 303 and "novo=S1" in r.headers["Location"]
    html = logado.get("/t/zeladoria/os-campo?novo=S1").get_data(as_text=True)
    assert 'id="os-S1" data-os="S1"' in html and 'class="zo-destaque"' in html and 'data-abrir="zo-card-S1"' in html and "Serviço 1 criado" in html and "/t/sso/os/S1/" in html


def test_novo_servico_recusado_mantem_o_formulario(zs, logado):
    r = logado.post("/t/zeladoria/os-campo/servico/novo", headers=MESMO, data={**NOVO, "servico": "outro"})
    html = r.get_data(as_text=True)
    assert r.status_code == 400 and "Atividade Outro" in html and '<details class="zo-novo" open>' in html


def test_novo_servico_de_outro_site_e_sem_a_tela(zs, logado, setores):
    assert logado.post("/t/zeladoria/os-campo/servico/novo", headers={"Origin": "https://x.test"},
                       data=NOVO).status_code == 403
    assert _como(zs, ANA).get("/t/zeladoria/os-campo/servico/S1").status_code == 403


def test_revisar_e_devolver(zs, logado):
    _finalizado(zs)
    html = logado.get("/t/zeladoria/os-campo").get_data(as_text=True)
    assert "Aguardando revisão" in html and ">Revisar</a>" in html and "/t/zeladoria/os-campo/servico/S1" in html
    html = logado.get("/t/zeladoria/os-campo/servico/S1").get_data(as_text=True)
    assert "Aprovar e criar a OS" in html and "tudo roçado" in html and "/os/_nexus/servico/S1/padrao" in html
    r = logado.post("/t/zeladoria/os-campo/servico/S1/devolver", headers=MESMO, data={"motivo": "falta foto"})
    assert r.status_code == 303 and S.linha(zs.g.estado["abas"], "S1")["status"] == "em_campo"
    assert logado.get("/t/zeladoria/os-campo/servico/S9").status_code == 404


def test_o_mural_mostra_o_servico(zs, logado):
    S.criar(zs.g, O._radar(), NOVO, "z", hoje=date(2026, 12, 8))
    html = logado.get("/t/zeladoria/seguranca-os").get_data(as_text=True)
    assert 'data-os="S1"' in html and "Serviço 1" in html


# ── o padrão e a OS do Fracttal ─────────────────────────────────────────────────────────────────────────────────────
def test_as_candidatas_sao_da_usina_com_a_mesma_atividade_primeiro(zs):
    S.criar(zs.g, O._radar(), NOVO, "z", hoje=date(2026, 12, 8))
    o = S.do_codigo(zs.g.estado["abas"], "S1")
    assert SO.candidatas(O._radar(), o) == ["15872"]


def test_a_base_e_a_primeira_do_tipo_zeladoria():
    respostas = {"1": [{"id_work_order": 9, "tasks_log_task_type_main": "Preventiva"}],
                 "2": [{"id_work_order": 7, "tasks_log_task_type_main": "Zeladoria", "code": "A-1",
                        "items_log_description": "Usina Teste {x}"}]}
    import nexus.campo.tarefas_os as TO
    orig = TO.ler_os
    TO.ler_os = lambda ler, f: respostas.get(str(f), [])
    try:
        assert SO.base_zeladoria(None, ["1", "2"]) == {"folio": "2", "id_work_order": 7, "code": "A-1",
                                                      "ativo": "Usina Teste"}
        assert SO.base_zeladoria(None, ["1"]) is None
    finally:
        TO.ler_os = orig


class FracttalFalso:
    def __init__(self):
        self.criadas = []

    def _asset_by_code(self, code):
        return {"code": code} if code == "A-1" else None

    def get_responsaveis(self):
        return [{"id_personnel": 5, "name": "Responsável Teste"}]

    def _classif_ids(self, c1, c2):
        return {"id_task_type": 1, "tasks_types_description": c1} if c1 else {}

    def create_work_orders_bulk(self, ativos, desc, task_type, subs, **kw):
        self.criadas.append((ativos, desc, task_type, subs, kw))
        return [{"ok": True, "os": {"wo_folio": 20001, "id_work_order": 999}}]


def test_aprovar_cria_a_os_ja_concluida_uma_vez(zs, logado, monkeypatch):
    _finalizado(zs)
    f = FracttalFalso()
    from nexus.torres.oscreator import ponte as P
    monkeypatch.setattr(P, "sessao_do_os", lambda app: {"jwt": "x", "conta": {"email": "z@exemplo.test"}})
    monkeypatch.setattr(SO, "_no_fracttal", lambda app, s, fazer: fazer(f))
    corpo = {"inicio": "2026-12-08", "fim": "2026-12-08", "ativo": "A-1", "descricao": "Roçagem - Usina Teste",
             "responsavel": "5", "subtarefas": ["Roçar", "Recolher"], "classif_1": "Zeladoria"}
    r = logado.post("/os/_nexus/servico/S1/aprovar", headers=MESMO, json=corpo)
    assert r.status_code == 200 and r.get_json()["folio"] == "20001", r.get_json()
    ativos, desc, tipo, subs, kw = f.criadas[0]
    assert ativos == ["A-1"] and tipo == "Zeladoria" and subs == ["Roçar", "Recolher"]
    fin = kw["finalizar"]
    assert fin["to_in_review"] is False and fin["id_assigned_user"] == 5 and fin["respostas"] == ["Feito", "Feito"]
    assert kw["event_date"].date() == date(2026, 12, 8) and fin["final_date"] >= kw["event_date"]
    assert "Serviço 1 da zeladoria" in kw["note"] and "tudo roçado" in kw["note"]
    o = osg.trabalho(O._radar(), zs.g.estado["abas"], "S1")
    assert o["status"] == "concluido" and o["os_fracttal"] == "20001" and not o["na_tela"]
    assert logado.post("/os/_nexus/servico/S1/aprovar", headers=MESMO, json=corpo).status_code == 409
    assert len(f.criadas) == 1


def test_aprovar_recusa_ativo_fora_do_catalogo_e_deixa_tentar_de_novo(zs, logado, monkeypatch):
    _finalizado(zs)
    f = FracttalFalso()
    from nexus.torres.oscreator import ponte as P
    monkeypatch.setattr(P, "sessao_do_os", lambda app: {"jwt": "x", "conta": {}})
    monkeypatch.setattr(SO, "_no_fracttal", lambda app, s, fazer: fazer(f))
    corpo = {"inicio": "2026-12-08", "fim": "2026-12-08", "ativo": "B-9", "descricao": "x", "responsavel": "5"}
    r = logado.post("/os/_nexus/servico/S1/aprovar", headers=MESMO, json=corpo)
    assert r.status_code == 502 and "catálogo" in r.get_json()["erro"] and not f.criadas
    r = logado.post("/os/_nexus/servico/S1/aprovar", headers=MESMO, json={**corpo, "ativo": "A-1"})
    assert r.status_code == 200


def test_aprovar_sem_sessao_do_fracttal_pede_o_login(zs, logado, monkeypatch):
    _finalizado(zs)
    from nexus.torres.oscreator import ponte as P
    monkeypatch.setattr(P, "sessao_do_os", lambda app: {})
    r = logado.post("/os/_nexus/servico/S1/aprovar", headers=MESMO, json={})
    assert r.status_code == 401 and "/os/login" in r.get_json()["login"]
    assert logado.post("/os/_nexus/servico/S1/aprovar", headers={"Origin": "https://x.test"}, json={}).status_code == 403


# ── o serviço do App em Serviços › Em andamento (16/12/2026, Levi: "pode colocar aí para em andamento. Tá liberado") ──
def test_em_andamento_le_o_servico_do_app(zs, logado):
    """O clone pede os serviços em campo e os que esperam a revisão: a usina pelo id do Radar, a atividade no nome do
    Radar (o filtro de Serviço da tela), o período combinado, a 1ª APR do link e os dias do mural."""
    from tests.test_zeladoria_seguranca_os import _apr_linha, _inserir
    S.criar(zs.g, O._radar(), NOVO, "z", hoje=date(2026, 12, 8))
    _inserir(zs, "apr_submissoes", _apr_linha("2026-12-08", numero_os="S1", os_link="S1"))
    corpo = logado.get("/t/zeladoria/api/servicos-app").get_json()
    assert [s["codigo"] for s in corpo["servicos"]] == ["S1"]
    s = corpo["servicos"][0]
    assert (s["usina_id"], s["servico"], s["status"], s["inicio"], s["fim"]) == \
        ("u1", "ROÇAGEM", "em_campo", "2026-12-08", "2026-12-12")
    assert s["empresa"] and s["primeira_apr"] == "2026-12-08" and s["ultimo_rdo"] is None
    assert set(s["dias"]) == {"completos", "justificados", "vazios"}
    assert s["tela"].endswith("/t/zeladoria/os-campo?q=S1") and s["revisar"].endswith("/t/zeladoria/os-campo/servico/S1")


def test_em_andamento_fica_o_que_espera_revisao_e_sai_o_cancelado(zs, logado):
    _finalizado(zs)
    assert [s["status"] for s in logado.get("/t/zeladoria/api/servicos-app").get_json()["servicos"]] == ["finalizado"]
    S.cancelar(zs.g, "S1", "teste", "z")
    assert logado.get("/t/zeladoria/api/servicos-app").get_json()["servicos"] == []
