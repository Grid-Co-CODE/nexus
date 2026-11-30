"""As tarefas por semana da Visão do gestor (30/11/2026), puro: programadas, criadas e executadas por semana ISO,
contando TAREFAS (Levi: "a gente tem que ir por tarefas, não por OS"), e a gaveta usina por usina. Usinas inventadas."""
from datetime import date
from types import SimpleNamespace

import pytest

from nexus.campo import visao_gestor as G
from nexus.torres.campo import gestor_tela as GT

HOJE = date(2026, 12, 2)            # quarta, semana 2026-W49 (30/11 a 06/12)
USINAS = {"Usina Alfa": 1, "Usina Beta": 2, "Usina Gama": 3}


def _de(nome):
    return USINAS.get(nome)


def _t(os_=100, usina="Usina Alfa", prog="2026-12-02", criacao="2026-11-20", final="", estado="Não iniciada",
       tarefa="Limpeza dos módulos", tipo="MPM", os_status="Em processo"):
    return {"os": os_, "tarefa": tarefa, "tipo": tipo, "usina": usina, "cluster": "C", "cliente": "Cliente Fictício",
            "criacao": criacao, "dataProg": prog, "dataFinal": final, "estado": estado, "osStatus": os_status}


def test_conta_tarefas_e_nao_os():
    # uma OS com 3 tarefas programadas na semana vale 3
    ts = [_t(os_=100, tarefa=f"Tarefa {i}") for i in range(3)]
    r = G.semanas(ts, {1}, _de, HOJE)
    assert r["pronto"] is True
    assert r["semanas"][-1]["programadas"] == 3


def test_semana_iso_e_as_8_ultimas():
    r = G.semanas([], {1}, _de, HOJE)
    ws = [s["w"] for s in r["semanas"]]
    assert ws == ["2026-W42", "2026-W43", "2026-W44", "2026-W45", "2026-W46", "2026-W47", "2026-W48", "2026-W49"]
    ult = r["semanas"][-1]
    assert (ult["rot"], ult["de"], ult["ate"]) == ("W49", "30/11", "06/12")
    # domingo e segunda caem em semanas diferentes; a executada conta pela data final, a criada pela criação
    ts = [_t(prog="2026-11-29"), _t(prog="2026-11-30"),
          _t(prog="2026-11-10", criacao="2026-12-01", final="2026-12-03", estado="Finalizada")]
    s = {x["w"]: x for x in G.semanas(ts, {1}, _de, HOJE)["semanas"]}
    assert s["2026-W48"]["programadas"] == 1 and s["2026-W49"]["programadas"] == 1
    assert s["2026-W49"]["criadas"] == 1 and s["2026-W49"]["executadas"] == 1


def test_atrasada_e_no_prazo():
    f = G.situacao_da_tarefa
    assert f(_t(prog="2026-11-30"), HOJE) == "Atrasada"
    assert f(_t(prog="2026-12-04"), HOJE) == "No prazo"
    assert f(_t(prog="2026-11-30", estado="Pausada"), HOJE) == "Pausada"
    assert f(_t(prog="2026-12-04", estado="Em progresso"), HOJE) == "Em progresso"
    assert f(_t(prog="2026-11-30", estado="Finalizada", final="2026-12-01"), HOJE) == "Executada"
    assert f(_t(prog="2026-12-02"), HOJE) == "No prazo"          # o dia de hoje ainda não passou


def test_cancelada_nao_conta():
    ts = [_t(os_status="Cancelados"), _t(estado="Cancelada"), _t()]
    assert G.semanas(ts, {1}, _de, HOJE)["semanas"][-1]["programadas"] == 1


def test_tarefa_sem_usina_fica_fora_e_e_contada():
    ts = [_t(), _t(usina="Usina Fantasma"), _t(usina="Usina Fantasma", prog="2026-12-03")]
    r = G.semanas(ts, {1}, _de, HOJE)
    assert r["semanas"][-1]["programadas"] == 1 and r["sem_usina"] == 2
    # a usina que liga mas está fora do filtro não é "sem usina": só não entra
    r = G.semanas([_t(usina="Usina Beta")], {1}, _de, HOJE)
    assert r["semanas"][-1]["programadas"] == 0 and r["sem_usina"] == 0


def test_sem_a_copia_ainda_nao_esta_pronto():
    r = G.semanas(None, {1}, _de, HOJE)
    assert r["pronto"] is False and r["semanas"] == [] and r["sem_usina"] == 0
    assert G.semana_detalhe(None, {1}, _de, "2026-W49", HOJE)["pronto"] is False


def test_o_detalhe_da_semana_usina_por_usina():
    ts = [_t(os_=1, usina="Usina Alfa", prog="2026-12-01", final="2026-12-01", estado="Finalizada", tarefa="A"),
          _t(os_=2, usina="Usina Alfa", prog="2026-11-30", tarefa="B"),
          _t(os_=3, usina="Usina Alfa", prog="2026-12-04", tarefa="C"),
          _t(os_=4, usina="Usina Beta", prog="2026-12-02", final="2026-12-02", estado="Finalizada", tarefa="D"),
          _t(os_=5, usina="Usina Gama", prog="2026-12-03", tarefa="E")]
    d = G.semana_detalhe(ts, {1, 2}, _de, "2026-W49", HOJE)
    assert (d["rot"], d["de"], d["ate"], d["programadas"], d["executadas"], d["taxa"]) == ("W49", "30/11", "06/12", 4, 2, 50)
    # a que mais ficou para trás primeiro: a Alfa programou 3 e fez 1
    assert [u["usina"] for u in d["usinas"]] == ["Usina Alfa", "Usina Beta"]
    alfa = d["usinas"][0]
    assert (alfa["usina_id"], alfa["programadas"], alfa["executadas"]) == (1, 3, 1)
    assert sorted(x["situacao"] for x in alfa["tarefas"]) == ["Atrasada", "Executada", "No prazo"]
    t = next(x for x in alfa["tarefas"] if x["tarefa"] == "B")
    assert t["programada"] == "30/11" and t["os"] == 2 and t["tecnico"] == "—"
    assert [x["dia"] for x in d["dias"]][:2] == ["30/11", "01/12"] and len(d["dias"]) == 7
    assert d["dias"][1] == {"dia": "01/12", "programadas": 1, "criadas": 0, "executadas": 1}
    assert d["sem_usina"] == 0


def test_semana_invalida_e_levantada():
    with pytest.raises(ValueError):
        G.semana_detalhe([], {1}, _de, "semana-49", HOJE)


def _gaveta(app, **extra):
    d = G.semana_detalhe([_t(os_=1, estado="Finalizada", final="2026-12-01", prog="2026-12-01"), _t(os_=2, prog="2026-11-30")],
                         {1}, _de, "2026-W49", HOJE)
    with app.test_request_context("/t/campo/gestor/semana"):
        from flask import render_template
        return render_template("campo/_gestor_semana.html", d=d, **extra)


def test_a_gaveta_recolhe_as_contas_e_o_dia_a_dia(app):
    html = _gaveta(app)
    corpo = html.split("Usina por usina")[0]
    assert corpo.count("<details") == 2 and "open" not in corpo.split("O que cada cor conta")[0][-80:]
    assert "<details class=\"vg-rec\" open" not in corpo
    assert "O que cada cor conta" in corpo and "Dia a dia" in corpo
    assert "<span>2 programadas · 1 executadas</span>" in html
    # a coluna Programada só com a data e as cores das situações
    assert ">30/11<" in html and "cn-t-critico" in html and "cn-t-ok" in html
    # a 1ª usina vem aberta
    assert html.count('class="vg-u" open') == 1


def test_a_gaveta_sem_a_copia_diz_que_esta_carregando(app):
    with app.test_request_context("/t/campo/gestor/semana"):
        from flask import render_template
        html = render_template("campo/_gestor_semana.html", d=G.semana_detalhe(None, set(), _de, "2026-W49", HOJE))
    assert "carregando" in html.lower()


# ── o filtro da página ─────────────────────────────────────────────────────────────────────────────────────────────
LINHAS = [{"usina_id": 1, "usina": "Usina Alfa", "cliente": "Cli A", "equipe": "Eq 1", "gestor": "Gestora Teste"},
          {"usina_id": 2, "usina": "Usina Beta", "cliente": "Cli B", "equipe": "Eq 2", "gestor": "Gestora Teste"},
          {"usina_id": 3, "usina": "Usina Gama", "cliente": "Cli A", "equipe": "Eq 2", "gestor": "Outro Gestor"}]
GESTORA = {"pode": True, "pessoa_id": 77, "nome": "Gestora Teste", "aviso": ""}
ADMIN = {"pode": True, "pessoa_id": None, "nome": "Admin", "aviso": ""}


def test_o_filtro_abre_no_gestor_do_login_e_estrela_e_todos():
    f = GT.usinas_do_filtro
    assert f({}, GESTORA, LINHAS) == {1, 2}
    assert f({"gestor": "*"}, GESTORA, LINHAS) == {1, 2, 3}
    assert f({}, ADMIN, LINHAS) == {1, 2, 3}                     # o administrador sem usinas abre em todas
    assert f({"gestor": "Outro Gestor"}, ADMIN, LINHAS) == {3}
    assert f({"cliente": "Cli A"}, GESTORA, LINHAS) == {1}
    assert f({"gestor": "*", "equipe": "Eq 2"}, GESTORA, LINHAS) == {2, 3}
    assert f({"gestor": "*", "q": "gama"}, GESTORA, LINHAS) == {3}


def _rota(monkeypatch, leitura_visao, tarefas, por_id=None):
    from nexus.campo import responsaveis as R, visao
    from nexus.pcm import fonte
    monkeypatch.setattr(R, "visao_responsaveis", lambda: leitura_visao)
    monkeypatch.setattr(visao, "_Base", lambda: SimpleNamespace(
        lig=SimpleNamespace(usina_do_fracttal=_de), por_id=por_id or {}))
    lei = None if tarefas is None else SimpleNamespace(dados={"tarefas": tarefas})
    monkeypatch.setattr(fonte, "ler_gestao_sem_esperar", lambda cfg: lei)


def test_a_rota_da_gaveta_sem_a_copia_e_semana_invalida(logado, monkeypatch):
    _rota(monkeypatch, SimpleNamespace(dados={"usinas": LINHAS}, erro=None), None)
    r = logado.get("/t/campo/gestor/semana?w=2026-W49")
    assert r.status_code == 200 and "carregando" in r.get_data(as_text=True).lower()
    assert "no-store" in r.headers["Cache-Control"]
    assert logado.get("/t/campo/gestor/semana?w=lixo").status_code == 400


def test_a_rota_so_mostra_as_usinas_do_filtro(logado, monkeypatch):
    ts = [_t(os_=9, tarefa="Tarefa da Alfa", usina="Usina Alfa"), _t(os_=8, tarefa="Tarefa da Gama", usina="Usina Gama")]
    _rota(monkeypatch, SimpleNamespace(dados={"usinas": LINHAS}, erro=None), ts)
    html = logado.get("/t/campo/gestor/semana?w=2026-W49&gestor=Gestora Teste").get_data(as_text=True)
    assert "Tarefa da Alfa" in html and "Tarefa da Gama" not in html


def test_sem_a_visao_a_gaveta_diz_sem_dado_e_nao_zero(logado, monkeypatch):
    ts = [_t(os_=9, tarefa="Tarefa da Alfa")]
    for lv in (SimpleNamespace(dados=None, erro="falhou"), SimpleNamespace(dados={"usinas": []}, erro=None),
               SimpleNamespace(dados={"usinas": LINHAS}, erro="parcial")):
        _rota(monkeypatch, lv, ts)
        html = logado.get("/t/campo/gestor/semana?w=2026-W49&gestor=*").get_data(as_text=True)
        assert "sem dado" in html and "Nenhuma tarefa" not in html


def test_o_padrao_do_gestor_e_pelo_numero_da_pessoa_nao_pelo_nome():
    # o nome da ficha ("Gestora Teste") difere do texto da linha da Visão: pelo número ainda acha as usinas dela
    linhas = [dict(l, gestor=("Gestora  T. (grafia outra)" if l["usina_id"] in (1, 2) else "Outro Gestor")) for l in LINHAS]
    dono = {1: 77, 2: 77, 3: 55}
    assert GT.usinas_do_filtro({}, GESTORA, linhas, dono.get) == {1, 2}
    assert GT.usinas_do_filtro({}, GESTORA, linhas) == set()          # só pelo nome, a grafia outra esvaziaria
    # o digitado vale pelo nome, sem acento nem maiúscula
    assert GT.usinas_do_filtro({"gestor": "OUTRO géstor"}, GESTORA, linhas, dono.get) == {3}


def test_a_rota_da_gaveta_403_para_quem_nao_e_gestor(logado, monkeypatch):
    monkeypatch.setattr(GT, "quem_ve_o_gestor", lambda: {"pode": False, "aviso": GT.REGRA, "pessoa_id": None, "nome": ""})
    r = logado.get("/t/campo/gestor/semana?w=2026-W49")
    assert r.status_code == 403 and "no-store" in r.headers["Cache-Control"] and GT.REGRA in r.get_data(as_text=True)
