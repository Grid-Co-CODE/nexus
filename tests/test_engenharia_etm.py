"""A tela ETMs da Engenharia (Levi, 26/10/2026: "Quero que inclua essa visão de ETMs no Nexus, engenharia, aba
própria. Deixe o design alá Nexus!"): a leitura das OS das Estações Meteorológicas, o livro das marcações, a tela e a OS
da ETM. Desenho em docs/superpowers/specs/2026-10-26-engenharia-etm-design.md. Fracttal e banco falsos; nomes de mentira
(repositório público)."""
import time
from datetime import date

import pytest

from nexus.performance.etm import leitura as E
from nexus.cadastro import setor_ids as SID

HOJE = date(2026, 10, 26)
U = "Cliente X - Usina Alfa - MG"
ETMS = {"ALF100-ESTM1", "GAM300-ESTM1"}
# os setores de Base → Acessos → Pessoas e setores, pelo id do Fracttal (Levi, 26/10/2026: "Engenharia e Chamados vai
# pelas pessoas dos setores, Campo é o restante!"); os nomes servem ao solicitante, que no Fracttal é texto livre
SET = {"por_id": {"1": "engenharia", "2": "chamados"}, "nomes": {"engenharia": ["ana lima"], "chamados": ["carla dias"]}}


def w(folio, tipo, resp="Técnico Um", solic="", cod="ALF100-ESTM1", status=1, task="NO_STARTED", criado_por="", pid=7,
      titulo="Estação sem comunicação"):
    return {"wo_folio": str(folio), "id_work_order": 50000 + folio, "id_personnel": pid, "personnel_description": resp,
            "requested_by": solic, "created_by": criado_por, "id_status_work_order": status, "task_status": task,
            "tasks_log_task_type_main": tipo, "description": titulo, "code": cod,
            "items_log_description": f"Estação Meteorológica Alfa {{{cod}}}", "groups_1_description": U,
            "creation_date": "2026-10-20T12:00:00+00:00", "labels": []}


# ── a leitura das OS de ETM (Task 1) ─────────────────────────────────────────────────────────────────────────────────
def test_entram_as_corretivas_e_as_administrativas_de_etm():
    oss = E.montar([w(1, "Corretiva"), w(2, "Administrativa"), w(3, "Preventiva")], ETMS, SET, HOJE)
    assert sorted(o["os"] for o in oss) == ["1", "2"]


def test_engenharia_chamados_e_campo_pelo_setor_do_responsavel():
    # Levi, 26/10/2026: "Engenharia e Chamados vai pelas pessoas dos setores, Campo é o restante!"
    oss = {o["os"]: o for o in E.montar([
        w(1, "Preventiva", resp="Ana Lima", pid=1),                  # do setor Engenharia: entra, de qualquer tipo
        w(2, "Administrativa", resp="Carla Dias", pid=2),            # do setor Chamados
        w(3, "Corretiva", resp="Ana Lima", pid=1),                   # o setor de quem está com a OS decide
        w(4, "Corretiva", resp="Técnico Um", pid=7),                 # o resto é Campo
        w(5, "Inspeção", resp="Técnico Um", pid=7, solic="carla  dias"),   # o solicitante dos setores põe a OS na tela
        w(6, "Preventiva", resp="Técnico Um", pid=7),                # preventiva de campo não entra (a regra do app)
    ], ETMS, SET, HOJE)}
    assert {k: o["trabalho"] for k, o in oss.items()} == {"1": "engenharia", "2": "chamados", "3": "engenharia",
                                                         "4": "campo", "5": "campo"}


def test_sem_os_setores_a_engenharia_vem_pelo_nome():
    # o banco dos setores fora: a Engenharia pela lista do Quadro da equipe (os nomes), e Chamados não se separa
    sem = {"por_id": {}, "nomes": {"engenharia": ["ana lima"], "chamados": []}}
    oss = {o["os"]: o["trabalho"] for o in E.montar([w(1, "Preventiva", resp="Ana  Lima", pid=1),
                                                     w(2, "Administrativa", resp="Carla Dias", pid=2)], ETMS, sem, HOJE)}
    assert oss == {"1": "engenharia", "2": "campo"}


def test_codigo_que_nao_e_de_etm_nao_entra_e_e_uma_os_por_numero():
    linhas = [w(1, "Corretiva"), dict(w(1, "Corretiva"), description="Segunda tarefa"),
              w(5, "Corretiva", cod="ALF100-INV1")]
    oss = E.montar(linhas, ETMS, SET, HOJE)
    assert [o["os"] for o in oss] == ["1"] and len(oss[0]["tarefas"]) == 2


def test_a_coluna_do_planner():
    col = {o["os"]: o["coluna_etm"] for o in E.montar([
        w(1, "Corretiva"), w(2, "Corretiva", task="IN_PROGRESS"), w(3, "Corretiva", status=2, task="DONE"),
        w(4, "Corretiva", status=3, task="DONE"), w(5, "Corretiva", status=4)], ETMS, SET, HOJE)}
    assert col == {"1": "nao_iniciada", "2": "em_andamento", "3": "em_andamento", "4": "finalizada", "5": "cancelada"}


def test_o_cartao_traz_cliente_solicitante_e_quem_criou():
    o = E.montar([w(1, "Corretiva", solic="Pessoa Dois", criado_por="Pessoa Três")], ETMS, SET, HOJE)[0]
    assert (o["cliente"], o["usina"], o["codigo"]) == ("Cliente X", U, "ALF100-ESTM1")
    assert (o["solicitante"], o["criado_por"], o["responsavel"]) == ("Pessoa Dois", "Pessoa Três", "Técnico Um")
    assert E.cliente_de("") == "Não identificado" and E.cliente_de("Só um nome") == "Só um nome"


@pytest.fixture
def fracttal(monkeypatch, app):
    pedidos = []

    def ler(path):
        pedidos.append(path)
        if path.startswith("items?field_1="):
            return {"data": [{"code": "ALF100-ESTM1", "description": "Estação Meteorológica  Alfa  Minas Gerais",
                              "groups_1_description": U},
                             {"code": "X-1", "description": "Inversor 1"}]}
        if path.startswith("work_orders?items_log_description="):
            return {"data": [w(1, "Corretiva"), w(3, "Preventiva")]}
        raise AssertionError(f"a tela não lê {path}")
    monkeypatch.setattr(E, "_ler_fracttal", ler)
    monkeypatch.setattr(E, "_setores", lambda app: (SET, ""))
    app.config["NEXUS_ENGENHARIA_RESPONSAVEIS"] = "Ana Lima"
    E.limpar()
    yield pedidos
    E.limpar()


def test_le_as_etms_e_as_os_delas_em_poucos_pedidos(fracttal, app):
    # medido em 26/10/2026: as 1213 OS de ETM vêm por um filtro só, contra uma consulta por ETM no app
    E.pedir_releitura(app, esperar=True)
    d = E.dados()
    assert [o["os"] for o in d["os"]] == ["1"] and not d["erro"] and d["lido"]
    assert len(fracttal) == 2
    assert fracttal[0].startswith("items?field_1=Esta%C3%A7%C3%A3o%20Meteorol%C3%B3gica")
    assert fracttal[1].startswith("work_orders?items_log_description=Esta%C3%A7%C3%A3o%20Meteorol%C3%B3gica")
    assert E.eh_etm("ALF100-ESTM1") is True and E.eh_etm("X-1") is False      # a descrição confere a ETM


def test_sem_leitura_nao_se_sabe_se_e_etm(fracttal):
    assert E.eh_etm("ALF100-ESTM1") is None


def test_sem_o_banco_dos_setores_a_tela_le_e_diz(fracttal, app, monkeypatch):
    # sem os setores (banco fora), a Engenharia vem da lista do Quadro da equipe, Chamados não se separa e a tela diz
    def cai(app_):
        raise RuntimeError("banco fora")
    monkeypatch.setattr(E, "_setores", E._setores_original)
    monkeypatch.setattr(E, "_ler_setores", cai)
    E.pedir_releitura(app, esperar=True)
    d = E.dados()
    assert [o["os"] for o in d["os"]] == ["1"] and "banco fora" in d["erro_setores"]


def test_leitura_que_falha_guarda_a_anterior_e_diz(fracttal, app, monkeypatch):
    E.pedir_releitura(app, esperar=True)

    def cai(path):
        raise RuntimeError("o Fracttal recusou por excesso de pedidos (HTTP 429)")
    monkeypatch.setattr(E, "_ler_fracttal", cai)
    E._EST["ts"] = 0.0
    E.pedir_releitura(app, esperar=True, forcar=True)
    d = E.dados()
    assert [o["os"] for o in d["os"]] == ["1"] and "429" in d["erro"]


def test_leitura_que_passa_do_teto_nao_vira_quadro_pela_metade(fracttal, app, monkeypatch):
    # um filtro que o REST passasse a ignorar viraria o Fracttal inteiro: no teto, a leitura é recusada
    monkeypatch.setattr(E, "TETO_OS", 1)
    monkeypatch.setattr(E, "_ler_fracttal", lambda path: {"data": [w(n, "Corretiva") for n in range(100)]}
                        if path.startswith("work_orders") else
                        {"data": [{"code": "ALF100-ESTM1", "description": "Estação Meteorológica Alfa"}]})
    E.pedir_releitura(app, esperar=True)
    d = E.dados()
    assert d["os"] == [] and "teto" in d["erro"]


def test_releitura_por_tras_so_com_a_tela_em_uso(fracttal, app, monkeypatch):
    agora = time.time()
    assert E._tique(app, agora) is False                     # ninguém abriu a tela
    E.marcar_uso()
    assert E._tique(app, time.time()) is True and len(fracttal) == 2


# ── o livro das marcações (Task 2) ───────────────────────────────────────────────────────────────────────────────────
OSE = {"wid": 50001, "folio": "1", "codigo": "ALF100-ESTM1", "usina_id": 1, "usina_ligada_por": "de-para do Fracttal"}


@pytest.fixture
def banco(app):
    from pg_falso import ApiPGFalsa

    from nexus.cadastro.cifra import gerar_chave
    from nexus.performance.etm import marcas as M
    api = ApiPGFalsa()
    app.config.update(GRIDCO_DB_API="http://pg.falso", NEXUS_CHAVE_CADASTRO=gerar_chave(),
                      NEXUS_PESSOA_HMAC="hmac-teste", GRIDCO_SQL_TOKEN="tk")
    app.extensions["nexus_dados_sessao"] = api
    from nexus.engenharia import os_acompanhamento as O
    M.limpar(), O.limpar(), E.limpar()          # as cópias em memória dos dois livros e da leitura, de outro teste
    with app.app_context():
        yield api
    M.limpar(), O.limpar(), E.limpar()
    app.extensions.pop("nexus_dados_sessao", None)


def _marcas(wid=OSE["wid"]):
    from nexus.performance.etm import marcas as M
    return M.estado(M.ler(forcar=True)["eventos"]).get(str(wid)) or {}


def test_catalogo_registra_o_livro_das_marcacoes():
    from nexus.dados import catalogo, explica
    from nexus.performance.etm import marcas as M
    l = catalogo.LIVRO_POR_NOME[M.LIVRO]
    assert set(l.abas) == {M.ABA, M.ABA_DIAGNOSTICO, M.ABA_STATUS_POS, M.ABA_ETIQUETA}
    assert set(l.so_cresce) == set(l.abas) and all(catalogo.aba_segue_a_regra(x) for x in l.abas)
    f = next(x for x in catalogo.FATOS if x.id == "marcacao_etm")
    assert "1 linha = 1 marcação" in f.grao and {"data", "usina", "equipamento", "pessoa"} <= set(f.dims)
    assert 15 <= len(explica.RESUMO["marcacao_etm"]) <= 70
    assert len(explica.PARA_QUE["marcacao_etm"]) >= 80 and explica.PARA_QUE["marcacao_etm"].endswith(".")


def test_as_listas_sao_as_do_app():
    from nexus.performance.etm import marcas as M
    assert [n for _, n in M.DIAGNOSTICOS] == ["Falha de Equipamento", "Falha de Comunicação", "Sujidade", "Outro"]
    assert [n for _, n in M.STATUS_POS] == ["Chamado de Garantia", "Alinhamento com o Cliente", "Regularizado"]
    assert [n for _, n in M.ETIQUETAS] == ["OS em campo", "Stand By", "Validação Final"]


def test_cada_marcacao_e_um_evento_e_o_estado_le_o_ultimo(banco):
    import json

    from test_engenharia_acompanhamento import ANA, BETO

    from nexus.performance.etm import marcas as M
    M.marcar(OSE, "diagnostico", 2, ANA, True)
    M.marcar(OSE, "status_pos", 1, ANA, True)
    M.marcar(OSE, "etiqueta", (2, True), BETO, True)
    M.marcar(OSE, "etiqueta", (3, True), BETO, True)
    M.marcar(OSE, "etiqueta", (2, False), BETO, True)          # desliga
    M.marcar(OSE, "acompanhamento", True, ANA, True)
    M.marcar(OSE, "finalizado", True, ANA, True)
    e = _marcas()
    assert (e["diagnostico_id"], e["status_pos_id"], e["etiquetas"]) == (2, 1, {3})
    assert e["acompanhamento"] is True and e["finalizado"] is True and e["ultima"]
    assert e["eventos"][0]["evento"] == "finalizado" and e["eventos"][0]["nome"] == "Ana Lima"
    M.marcar(OSE, "diagnostico", 0, ANA, True)                 # 0 limpa
    assert _marcas()["diagnostico_id"] is None
    linhas = banco.linhas(M.LIVRO, M.ABA)
    assert len(linhas) == 8 and {x["evento"] for x in linhas} == set(M.EVENTOS)
    assert all(x["origem"] == "nexus" for x in linhas)
    cru = json.dumps(linhas, ensure_ascii=False, default=str)
    assert "Ana Lima" not in cru and "ana.lima" not in cru
    assert [x["nome"] for x in banco.linhas(M.LIVRO, M.ABA_DIAGNOSTICO)][1] == "Falha de Comunicação"


def test_marcacao_recusada(banco):
    from test_engenharia_acompanhamento import ANA, BETO

    from nexus.performance.etm import marcas as M
    M.marcar(OSE, "diagnostico", 1, ANA, True)
    with pytest.raises(M.Recusada, match="Nada mudou"):
        M.marcar(OSE, "diagnostico", 1, ANA, True)
    with pytest.raises(M.Recusada, match="Performance"):
        M.marcar(OSE, "diagnostico", 2, BETO, False)
    with pytest.raises(M.Recusada, match="lista"):
        M.marcar(OSE, "status_pos", 9, ANA, True)
    with pytest.raises(M.Recusada, match="marcação"):
        M.marcar(OSE, "prioridade", 1, ANA, True)
    with pytest.raises(M.Recusada, match="id do Fracttal"):
        M.marcar(dict(OSE, wid=None), "diagnostico", 2, ANA, True)


def test_livro_existente_sem_a_aba_e_leitura_incompleta(banco):
    # a listagem que omite a aba por um instante não vira "sem marcação" (nem se grava por cima)
    from test_engenharia_acompanhamento import ANA

    from nexus.performance.etm import marcas as M
    M.marcar(OSE, "diagnostico", 1, ANA, True)
    banco.omitir.add(M.LIVRO)
    M.limpar()
    lido = M.ler()
    assert lido["erro"] and lido["lido_em"] is None
    with pytest.raises(Exception, match="não vieram"):
        M.marcar(OSE, "diagnostico", 2, ANA, True)


# ── a tela ETMs, o Planner (Task 3) ──────────────────────────────────────────────────────────────────────────────────
URL_TELA = "/t/performance/etm"


@pytest.fixture
def tela(banco, app, monkeypatch):
    """Quatro OS de ETM: a 1 não iniciada (campo), a 2 em andamento em análise, a 3 finalizada há 5 dias e a 4 cancelada.
    Quem entra é do setor Engenharia."""
    from datetime import datetime, timedelta, timezone

    from nexus.auth import setor_telas as ST
    fim = (datetime.now(timezone.utc) - timedelta(days=5)).isoformat()
    linhas = [w(1, "Corretiva", solic="Pessoa Dois", criado_por="Pessoa Três"),
              w(2, "Preventiva", resp="Ana Lima", pid=1, task="IN_PROGRESS", cod="GAM300-ESTM1"),
              dict(w(3, "Corretiva", status=3, task="DONE"), final_date=fim, wo_final_date=fim),
              w(4, "Administrativa", status=4)]
    oss = E.montar(linhas, ETMS, SET, date.today())
    pedidos = []
    monkeypatch.setattr(E, "dados", lambda: {"os": oss, "lido": time.time(), "lendo": False, "erro": ""})
    monkeypatch.setattr(E, "pedir_releitura", lambda app=None, esperar=False, forcar=False:
                        pedidos.append((esperar, forcar)))
    monkeypatch.setattr(ST, "acesso", lambda: {"tudo": False, "telas": {"performance/etm", "performance/equipe"}, "setor": {"id": SID.PERFORMANCE, "nome": "Performance"},
                                               "erro": ""})
    return pedidos


def _dados_da_tela(html):
    import json
    return json.loads(html.split('<script type="application/json" id="etm-dados">', 1)[1].split("</script>", 1)[0])


def test_a_tela_etms_na_torre_da_engenharia(tela, cliente):
    from test_engenharia_acompanhamento import ANA, _como

    # a tela foi da Engenharia para a Performance em 24/11/2026 (Levi: "a parte de ETM agora vem para performance")
    from nexus.torres import engenharia as eng
    from nexus.torres import performance as torre
    t = torre.TORRE.tela("etm")
    assert t.nome == "ETMs" and t.do_setor == SID.PERFORMANCE and eng.TORRE.tela("etm") is None
    html = _como(cliente, ANA).get(URL_TELA).get_data(as_text=True)
    d = _dados_da_tela(html)
    assert sorted(o["os"] for o in d["oss"]) == ["1", "2", "3", "4"]
    assert [c[1] for c in d["colunas"]] == ["Não iniciadas", "Em andamento", "Finalizadas", "Canceladas"]
    o = {x["os"]: x for x in d["oss"]}
    assert (o["1"]["coluna"], o["2"]["coluna"], o["3"]["coluna"], o["4"]["coluna"]) == \
           ("nao_iniciada", "em_andamento", "finalizada", "cancelada")
    assert o["2"]["trabalho"] == "engenharia" and o["1"]["trabalho"] == "campo" and o["1"]["cliente"] == "Cliente X"
    assert o["1"]["solicitante"] == "Pessoa Dois" and o["1"]["criado_por"] == "Pessoa Três"
    assert "nexusRota('/t/performance/etm/os/')" in html          # o clique abre a OS da ETM


def test_os_filtros_do_planner_no_padrao_do_nexus(tela, cliente):
    # Levi, 26/10/2026: "o estilo de lista dos filtros está todo bugado e torto, deixe no nível do nexus!" — a lista do
    # navegador (datalist) saiu; os filtros são o seletor do Acompanhamento PCM (a busca, as caixas de marcar com a conta
    # de cada opção, Selecionar todos e Limpar), montados no navegador. Depois: "não precisa desse botão "aplicar"
    # clicou já filtrou!" e "tire o filtro do solicitante!"
    from test_engenharia_acompanhamento import ANA, _como
    html = _como(cliente, ANA).get(URL_TELA).get_data(as_text=True)
    assert "<datalist" not in html and 'id="etm-f-canceladas"' not in html
    for campo in ('id="etm-filtros"', 'id="etm-f-busca"', 'id="etm-f-ini"', 'id="etm-f-fim"', 'id="etm-f-limpar"'):
        assert campo in html, campo
    defs = html.split("var FILTROS = [", 1)[1].split("];", 1)[0]
    chaves = [x.split("'")[1] for x in defs.split("k: ")[1:]]
    assert chaves == ["cliente", "usina", "trabalho", "status", "criado_por", "responsavel"]
    # desde 25/11/2026 os filtros ficam numa barra em cima, com o painel suspenso do Histórico de OS do OS Creator (Levi:
    # "padronizar ali com os filtros do histórico de OS do OS Creator [...] o filtro que você expande"), e a coluna saiu
    assert 'class="etm-lado"' not in html and html.index('id="etm-barra"') < html.index('class="kb-quadro"')
    assert 'id="etm-fl-painel"' in html and 'id="etm-fl-ok"' in html and 'id="etm-fl-chips"' in html
    assert "l: 'Status da OS'" in defs and "l: 'Tipo de trabalho'" in defs
    assert "etm-ms-painel" in html and "'Selecionar todos'" in html
    # a caixa marcada filtra na hora; o Aplicar do painel fecha com o que está marcado e o × desfaz
    assert "addEventListener('change'" in html and "fecharFiltros(true)" in html
    # a coluna Em andamento filtra o que está em andamento e o que está em verificação (Levi, 09/11/2026: "ao invés de
    # 'OS em campo', 'Stand By' e 'Validação Final' quero filtros do que está em andamento e o que está em verificação")
    assert 'data-fase="andamento"' in html and 'data-fase="verificacao"' in html and "data-etiqueta=" not in html


def test_o_status_da_os_vai_no_json_e_as_canceladas_so_pelo_filtro(tela, cliente):
    # Levi, 26/10/2026: "Quero um filtro também para status da OS, se está em processo, concluída, em verificação etc"
    from test_engenharia_acompanhamento import ANA, _como
    html = _como(cliente, ANA).get(URL_TELA).get_data(as_text=True)
    o = {x["os"]: x for x in _dados_da_tela(html)["oss"]}
    assert (o["1"]["status"], o["3"]["status"], o["4"]["status"]) == ("Em Processo", "Concluída", "Cancelada")
    assert _dados_da_tela(html)["status"] == ["Em Processo", "Em Verificação", "Concluída", "Cancelada"]
    # sem nada marcado, todas menos as canceladas (o "mostrar canceladas" do app virou marcar Cancelada no filtro)
    assert "padrao: 'Sem as canceladas'" in html


def test_cada_os_leva_as_marcacoes_da_engenharia(tela, cliente):
    from test_engenharia_acompanhamento import ANA, _como

    from nexus.performance.etm import marcas as M
    os2 = {"wid": 50002, "folio": "2", "codigo": "GAM300-ESTM1"}
    M.marcar(os2, "diagnostico", 2, ANA, True)
    M.marcar(os2, "status_pos", 1, ANA, True)
    M.marcar(os2, "etiqueta", (3, True), ANA, True)
    M.marcar(os2, "acompanhamento", True, ANA, True)
    d = _dados_da_tela(_como(cliente, ANA).get(URL_TELA).get_data(as_text=True))
    o = {x["os"]: x for x in d["oss"]}
    assert (o["2"]["diagnostico"], o["2"]["status_pos"], o["2"]["etiquetas_eng"]) == \
           ("Falha de Comunicação", "Chamado de Garantia", ["Validação Final"])
    assert o["2"]["acompanhamento"] is True and o["2"]["finalizado"] is False
    assert o["1"]["diagnostico"] is None and o["1"]["etiquetas_eng"] == []


def test_a_faixa_de_numeros(tela, cliente):
    from test_engenharia_acompanhamento import ANA, _como

    from nexus.performance.etm import marcas as M
    M.marcar({"wid": 50001, "folio": "1", "codigo": "ALF100-ESTM1"}, "acompanhamento", True, ANA, True)
    html = _como(cliente, ANA).get(URL_TELA).get_data(as_text=True)
    kpis = html.split('aria-label="As ETMs agora"', 1)[1].split("</section>", 1)[0]
    import re
    pares = re.findall(r'kb-kpi-rot">([^<]+)</span>\s*<span class="kb-kpi-linha"><b class="kb-kpi-v[^"]*">([^<]+)</b>', kpis)
    assert pares == [("Abertas no Fracttal", "2"), ("Abertas para a Performance", "3"), ("Em acompanhamento", "1"),
                     ("Finalizadas em 30 dias", "1")]


def test_sem_o_livro_a_tela_diz_e_nao_chuta_marcacao(tela, cliente, monkeypatch):
    from test_engenharia_acompanhamento import ANA, _como

    from nexus.performance.etm import marcas as M
    monkeypatch.setattr(M, "ler", lambda forcar=False: {"eventos": [], "lido_em": None, "erro": "Timeout: banco"})
    html = _como(cliente, ANA).get(URL_TELA).get_data(as_text=True)
    assert "Não consegui ler as marcações da Performance (Timeout)" in html
    assert _dados_da_tela(html)["sem_marcas"] is True
    kpis = html.split('aria-label="As ETMs agora"', 1)[1].split("</section>", 1)[0]
    assert kpis.count('">—</b>') == 2                                # as duas contas que dependem das marcações


def test_atualizar_rele_o_fracttal_e_a_leitura_que_falhou_diz(tela, cliente, monkeypatch):
    from test_engenharia_acompanhamento import ANA, _como
    _como(cliente, ANA).get(URL_TELA + "?atualizar=1")
    # com cópia (a da memória ou a do disco, 24/11/2026), a releitura forçada vai por trás: a tela não espera o Fracttal
    assert tela[-1] == (False, True)
    monkeypatch.setattr(E, "dados", lambda: {"os": [], "lido": time.time(), "lendo": False,
                                             "erro": "o Fracttal recusou por excesso de pedidos (HTTP 429)"})
    html = _como(cliente, ANA).get(URL_TELA).get_data(as_text=True)
    # com cópia, a recusa não esconde a tela: fica dita no canto da hora (24/11/2026, a cópia em disco)
    assert "recusada pelo Fracttal; mostrando a cópia guardada" in html and "HTTP 429" in html


def test_leitura_que_o_fracttal_recusou_nao_recarrega_a_tela_de_8_em_8_segundos(tela, cliente, monkeypatch):
    """Auditoria de 08/11/2026: `nunca_lido` vale tambem quando a leitura falhou, e a aba esquecida recarregava a pagina
    inteira a cada 8 s (e cada recarga tentava uma leitura sincrona). So a leitura em curso, sem erro, recarrega."""
    from test_engenharia_acompanhamento import ANA, _como
    monkeypatch.setattr(E, "dados", lambda: {"os": [], "lido": 0, "lendo": False,
                                             "erro": "o Fracttal recusou por excesso de pedidos (HTTP 429)"})
    html = _como(cliente, ANA).get(URL_TELA).get_data(as_text=True)
    assert _dados_da_tela(html)["nunca_lido"] is True and "HTTP 429" in html
    assert "location.reload()" not in html
    monkeypatch.setattr(E, "dados", lambda: {"os": [], "lido": 0, "lendo": True, "erro": ""})
    assert "location.reload()" in _como(cliente, ANA).get(URL_TELA).get_data(as_text=True)


def test_a_subida_liga_a_releitura_por_tras(app, monkeypatch):
    from nexus import engenharia as eng_pkg
    from nexus.engenharia import os_equipe
    ligados = []
    monkeypatch.setattr(os_equipe, "manter_quente", lambda a: ligados.append("equipe"))
    monkeypatch.setattr(E, "manter_quente", lambda a: ligados.append("etm"))
    # a cópia das filhas dos casos de ETM (03/12/2026) liga junto, com a lista do que reler (o retrato)
    from nexus.performance.etm import filhas as F
    monkeypatch.setattr(F, "manter_quente", lambda a, fonte: ligados.append("filhas"))
    app.config["NEXUS_CAMPO_AQUECER"] = "0"
    eng_pkg.instalar(app)
    assert ligados == ["equipe", "etm", "filhas"]


# ── a OS da ETM (Task 4): a página da OS da Engenharia com o painel das marcações ───────────────────────────────────
URL_OS = "/t/performance/etm/os/17003"


@pytest.fixture
def pagina_etm(banco, app, monkeypatch):
    """A OS 17003 de ETM (em verificação) com o checklist respondido; a 17009 é de um inversor. Quem entra é do setor
    Engenharia."""
    from nexus.auth import setor_telas as ST
    from nexus.engenharia import os_equipe
    from nexus.torres import engenharia as torre
    from datetime import datetime, timedelta, timezone
    velha = (datetime.now(timezone.utc) - timedelta(days=20)).isoformat()
    linhas = {"17003": [dict(w(17003, "Corretiva", status=2, task="DONE"), id_work_order=60003)],
              "17009": [dict(w(17009, "Corretiva", cod="ALF100-INV1"), items_log_description="Inversor 1 {ALF100-INV1}")],
              # a OS de duas tarefas com o inversor primeiro e a ETM depois (revisão final de 26/10/2026)
              "17010": [dict(w(17010, "Corretiva", cod="ALF100-INV1"), items_log_description="Inversor 1 {ALF100-INV1}",
                             id_work_order=60010),
                        dict(w(17010, "Corretiva"), id_work_order=60010, description="Segunda tarefa")],
              # aberta há 20 dias, sem mexida nas tarefas
              "17011": [dict(w(17011, "Corretiva"), id_work_order=60011, creation_date=velha)]}
    subs = {"17003": [{"description": "Ficou alguma pendência? Se sim, descreva", "value": "Não", "order_number": 2},
                      {"description": "Descreva a atividade realizada", "value": "Piranômetro trocado",
                       "order_number": 1, "group": "ATIVIDADE"}]}

    def rest(path):
        valor = path.split("=", 1)[1].split("&", 1)[0]
        if path.startswith("work_orders?wo_folio="):
            return {"data": linhas.get(valor, [])}
        if path.startswith("work_orders?id_parent_wo="):
            return {"data": []}
        if path.startswith("work_orders_subtasks/?folio="):
            return {"data": subs.get(valor, [])}
        raise AssertionError(path)
    monkeypatch.setattr(os_equipe, "_ler_fracttal", rest)
    monkeypatch.setattr(torre, "_onde_do_cadastro",
                        lambda: (lambda texto, cod: {"usina_id": 7, "ligada_por": "de-para do Fracttal"}))
    monkeypatch.setattr(ST, "acesso", lambda: {"tudo": False, "telas": {"performance/etm", "performance/equipe"}, "setor": {"id": SID.PERFORMANCE, "nome": "Performance"},
                                               "erro": ""})


def _secao_os(html, titulo):
    return html.split(f"<h2>{titulo}</h2>", 1)[1].split("</section>", 1)[0]


def test_a_os_da_etm_tem_o_painel_das_marcacoes(pagina_etm, cliente):
    import re

    from test_engenharia_acompanhamento import ANA, _como
    html = _como(cliente, ANA).get(URL_OS).get_data(as_text=True)
    p = _secao_os(html, "Marcações da Performance")
    assert '<option value="0">— sem diagnóstico —</option>' in p
    assert all(f">{n}</option>" in p for n in ("Falha de Equipamento", "Falha de Comunicação", "Sujidade", "Outro"))
    assert all(f">{n}</option>" in p for n in ("Chamado de Garantia", "Alinhamento com o Cliente", "Regularizado"))
    assert all(f'aria-pressed="false">{n}</button>' in p for n in ("OS em campo", "Stand By", "Validação Final"))
    assert ">Pôr em acompanhamento</button>" in p and ">Finalizar pela Performance</summary>" in p
    assert 'name="comentario"' in p and "required" in p.split('name="comentario"', 1)[1].split(">", 1)[0]
    assert "<h2>Status e prioridade</h2>" not in html                    # o painel da ETM no lugar dele
    assert re.search(r'class="eg-ac-volta" href="/t/performance/etm">← ETMs</a>', html)
    rot = re.findall(r'<div class="lbl">([^<]+)</div>', html.split('class="eg-ac-kpis"', 1)[1].split("</section>", 1)[0])
    assert rot == ["Diagnóstico", "Status pós-OS", "Em aberto", "Última atualização"]


def test_marcar_grava_e_volta_com_o_aviso(pagina_etm, cliente):
    from test_engenharia_acompanhamento import ANA, SAME, _como

    from nexus.performance.etm import marcas as M
    c = _como(cliente, ANA)
    r = c.post(URL_OS + "/marcar", data={"diagnostico": "2", "status_pos": "1"}, headers=SAME)
    assert r.status_code == 303 and r.headers["Location"].split("?", 1)[0].endswith(URL_OS) and "ok=" in r.headers["Location"]
    c.post(URL_OS + "/marcar", data={"evento": "etiqueta", "valor": "2", "ligado": "sim"}, headers=SAME)
    c.post(URL_OS + "/marcar", data={"evento": "acompanhamento", "ligado": "sim"}, headers=SAME)
    # o Finalizar sem o comentário é recusado e não marca nada (25/11/2026, Levi: "deve ser obrigatório")
    r = c.post(URL_OS + "/marcar", data={"evento": "finalizado", "ligado": "sim"}, headers=SAME)
    assert "erro=O+coment" in r.headers["Location"] and not M.estado(M.ler(forcar=True)["eventos"])["60003"].get("finalizado")
    c.post(URL_OS + "/marcar", data={"evento": "finalizado", "ligado": "sim", "comentario": "Sensor limpo"}, headers=SAME)
    e = M.estado(M.ler(forcar=True)["eventos"])["60003"]
    assert (e["diagnostico_id"], e["status_pos_id"], e["etiquetas"], e["acompanhamento"], e["finalizado"]) == \
           (2, 1, {2}, True, True)
    html = c.get(URL_OS).get_data(as_text=True)
    assert '<option value="2" selected>Falha de Comunicação</option>' in html
    assert 'aria-pressed="true">Stand By</button>' in html and ">Tirar do acompanhamento</button>" in html
    assert "Diagnóstico: Falha de Comunicação" in _secao_os(html, "Comentários")      # a linha do tempo diz
    r = c.post(URL_OS + "/marcar", data={"diagnostico": "2", "status_pos": "1"}, headers=SAME)
    assert "Nada+mudou" in r.headers["Location"] or "Nada%20mudou" in r.headers["Location"]


def test_marcar_de_outro_site_e_recusado(pagina_etm, cliente):
    from test_engenharia_acompanhamento import ANA, _como
    r = _como(cliente, ANA).post(URL_OS + "/marcar", data={"diagnostico": "2"},
                                 headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403


def test_o_checklist_da_os_com_as_respostas(pagina_etm, cliente):
    from test_engenharia_acompanhamento import ANA, _como
    ch = _secao_os(_como(cliente, ANA).get(URL_OS).get_data(as_text=True), "Checklist da OS")
    assert ch.index("Descreva a atividade realizada") < ch.index("Piranômetro trocado") < \
           ch.index("Ficou alguma pendência? Se sim, descreva") < ch.index(">Não<")


def test_quem_nao_e_da_engenharia_le_as_marcacoes_sem_formularios(pagina_etm, cliente, monkeypatch):
    from test_engenharia_acompanhamento import BETO, _como

    from nexus.auth import setor_telas as ST
    # desde 24/11/2026 quem marca é a Performance: a Engenharia lê
    monkeypatch.setattr(ST, "acesso", lambda: {"tudo": False, "telas": {"etm"}, "setor": {"id": SID.ENGENHARIA, "nome": "Engenharia"},
                                               "erro": ""})
    p = _secao_os(_como(cliente, BETO).get(URL_OS).get_data(as_text=True), "Marcações da Performance")
    assert "<form" not in p and "<dt>Diagnóstico</dt><dd>—</dd>" in p


def test_os_que_nao_e_de_etm_abre_a_pagina_comum(pagina_etm, cliente):
    from test_engenharia_acompanhamento import ANA, _como
    r = _como(cliente, ANA).get("/t/performance/etm/os/17009")
    assert r.status_code == 302 and r.headers["Location"].endswith("/t/engenharia/equipe/os/17009")


def test_os_comentarios_sao_os_da_os_da_engenharia(pagina_etm, cliente):
    from test_engenharia_acompanhamento import ANA, _como
    html = _como(cliente, ANA).get(URL_OS).get_data(as_text=True)
    assert 'data-comentar="/os/_nexus/engenharia/os/60003/comentar"' in html
    # a troca de responsável volta para ETMs relendo só esta OS (24/11/2026: um pedido, não as 15 páginas)
    assert 'data-volta="/t/performance/etm?releia=17003"' in html


def test_o_login_do_fracttal_do_comentario_volta_para_a_os_da_etm(pagina_etm, cliente):
    # o comentário da página da ETM sem a sessão do Fracttal: o login dele volta para a página da ETM, não para a do Quadro
    import time

    from test_engenharia_acompanhamento import ANA, SAME
    with cliente.session_transaction() as s:
        s["logado"], s["admin"], s["usuario"] = True, False, ANA
        s["via"], s["ms_ate"] = "microsoft", time.time() + 3600
    html = cliente.get(URL_OS).get_data(as_text=True)
    assert 'data-de="/t/performance/etm/os/17003"' in html
    r = cliente.post("/os/_nexus/engenharia/os/60003/comentar",
                     json={"texto": "x", "folio": "17003", "de": "/t/performance/etm/os/17003"}, headers=SAME)
    assert r.status_code == 401 and "%2Ft%2Fperformance%2Fetm%2Fos%2F17003" in r.get_json()["login"]
    r = cliente.post("/os/_nexus/engenharia/os/60003/comentar",
                     json={"texto": "x", "folio": "17003", "de": "https://outro.site/x"}, headers=SAME)
    assert "%2Ft%2Fengenharia%2Fequipe%2Fos%2F17003" in r.get_json()["login"]      # endereço estranho: a de sempre


# ── a revisão final (26/10/2026) ─────────────────────────────────────────────────────────────────────────────────────
def test_os_de_varios_ativos_com_a_etm_depois_abre_como_etm_e_grava_a_etm(pagina_etm, cliente):
    from test_engenharia_acompanhamento import ANA, SAME, _como

    from nexus.performance.etm import marcas as M
    c = _como(cliente, ANA)
    assert c.get("/t/performance/etm/os/17010").status_code == 200
    c.post("/t/performance/etm/os/17010/marcar", data={"diagnostico": "1"}, headers=SAME)
    (l,) = [x for x in M._reler()["eventos"] if str(x["os_folio"]) == "17010"]
    assert l["codigo_ativo"] == "ALF100-ESTM1"


def test_formulario_com_um_salvo_e_outro_falhando_diz_os_dois(pagina_etm, cliente, monkeypatch):
    from urllib.parse import parse_qs, urlsplit

    from test_engenharia_acompanhamento import ANA, SAME, _como

    from nexus.performance.etm import marcas as M
    real = M.marcar

    def marcar(os_, evento, valor, usuario, pode):
        if evento == "status_pos":
            raise RuntimeError("banco fora")
        return real(os_, evento, valor, usuario, pode)
    monkeypatch.setattr(M, "marcar", marcar)
    r = _como(cliente, ANA).post(URL_OS + "/marcar", data={"diagnostico": "2", "status_pos": "1"}, headers=SAME)
    q = parse_qs(urlsplit(r.headers["Location"]).query)
    assert "Diagnóstico: Falha de Comunicação" in q["ok"][0] and "RuntimeError" in q["erro"][0]
    assert "Nada mudou" not in q["erro"][0]


def test_a_pilula_da_os_de_etm_conta_a_marcacao(pagina_etm, cliente):
    from test_engenharia_acompanhamento import ANA, SAME, _como
    c = _como(cliente, ANA)
    antes = c.get("/t/performance/etm/os/17011").get_data(as_text=True)
    assert "dias sem atualização" in antes.split('class="eg-ac-tag', 1)[1].split("</span>", 1)[0]
    c.post("/t/performance/etm/os/17011/marcar", data={"diagnostico": "3"}, headers=SAME)
    depois = c.get("/t/performance/etm/os/17011").get_data(as_text=True)
    assert "sem atualização" not in depois.split('class="eg-ac-tag', 1)[1].split("</span>", 1)[0]


def test_primeira_leitura_em_andamento_nao_mostra_zeros(tela, cliente, monkeypatch):
    from test_engenharia_acompanhamento import ANA, _como
    monkeypatch.setattr(E, "dados", lambda: {"os": [], "lido": 0.0, "lendo": True, "erro": ""})
    html = _como(cliente, ANA).get(URL_TELA).get_data(as_text=True)
    assert "Lendo as OS de ETM no Fracttal" in html and _dados_da_tela(html)["nunca_lido"] is True
    kpis = html.split('aria-label="As ETMs agora"', 1)[1].split("</section>", 1)[0]
    assert '">0</b>' not in kpis and kpis.count('">—</b>') == 4


def test_a_tela_diz_quando_esta_sem_os_setores(tela, cliente, monkeypatch):
    from test_engenharia_acompanhamento import ANA, _como
    d = E.dados()
    monkeypatch.setattr(E, "dados", lambda: dict(d, erro_setores="RuntimeError: banco fora"))
    html = _como(cliente, ANA).get(URL_TELA).get_data(as_text=True)
    assert "Sem os setores agora" in html


# ── a 4ª rodada (26/10/2026): o nome curto da usina, as abas Histórico e Estações em Aberto ─────────────────────────
def test_o_nome_curto_da_usina_sem_o_cliente_e_o_estado():
    # Levi, 26/10/2026: "o nome da usina está vindo completo, o ideal seria sem a informação do nome do cliente e estado!"
    assert E.usina_curta("Cliente X - Usina Alfa - MG") == "Usina Alfa"
    assert E.usina_curta("Cliente Y - Usina Beta (Fase 2) - CE") == "Usina Beta (Fase 2)"
    assert E.usina_curta("Cliente Z - Usina Gama - Bloco 2 - SP") == "Usina Gama - Bloco 2"
    assert E.usina_curta("Cliente W - Usina Delta") == "Usina Delta"            # sem o estado
    assert E.usina_curta("Usina Sozinha") == "Usina Sozinha"                    # sem o cliente
    assert E.usina_curta("Cliente V - MG") == "Cliente V - MG"                  # não sobraria nada: o nome inteiro
    assert E.usina_curta("") == "Usina não identificada"


def test_a_leitura_guarda_a_usina_de_cada_etm(fracttal, app):
    # o Histórico do app lista as usinas pelas ETMs (a usina sem OS também aparece, com quantas ETMs tem)
    E.pedir_releitura(app, esperar=True)
    assert E.dados()["usinas"] == {U: 1}


def test_a_tela_leva_o_nome_curto_e_as_usinas_das_etms(tela, cliente, monkeypatch):
    from test_engenharia_acompanhamento import ANA, _como
    d = E.dados()
    monkeypatch.setattr(E, "dados", lambda: dict(d, usinas={U: 2, "Cliente Y - Usina Beta - CE": 1}))
    dt = _dados_da_tela(_como(cliente, ANA).get(URL_TELA).get_data(as_text=True))
    o = {x["os"]: x for x in dt["oss"]}
    assert o["1"]["usina"] == U and o["1"]["usina_nome"] == "Usina Alfa"
    assert dt["usinas"] == [{"nome": U, "curta": "Usina Alfa", "cliente": "Cliente X", "etms": 2},
                            {"nome": "Cliente Y - Usina Beta - CE", "curta": "Usina Beta", "cliente": "Cliente Y",
                             "etms": 1}]


def test_as_abas_do_app_planner_historico_estacoes_em_aberto_e_fechamentos(tela, cliente):
    # Levi, 26/10/2026: "sinto falta daquelas outras seções também. A de histórico, e a de ETMs em aberto. Elas são bem
    # interessantes para visualização histórica e atual. o deploy que te mandei tinham abas só disso!" e, depois, "Pode
    # fazer a aba Fechamentos por semana, como no app."
    import re

    from test_engenharia_acompanhamento import ANA, _como
    html = _como(cliente, ANA).get(URL_TELA).get_data(as_text=True)
    nav = html.split('class="cn-abas etm-abas"', 1)[1].split("</nav>", 1)[0]
    # as Estações em Aberto primeiro, e a tela abre nelas (Levi, 24/11/2026: "Eu queria que sempre começasse com estações
    # em aberto")
    assert re.findall(r'data-aba="(\w+)"', nav) == ["abertas", "planner", "historico", "fechamentos"]
    assert re.search(r'data-aba="abertas" aria-current="page"', nav) and "vistaNova() { return {aba: 'abertas'," in html
    assert [t.strip() for t in re.findall(r">([^<>]+)<", nav) if t.strip()][:4] == \
           ["Estações em Aberto", "Planner", "Histórico", "Fechamentos"]
    for painel in ("planner", "historico", "abertas", "fechamentos"):
        assert f'id="etm-p-{painel}"' in html
    # a gaveta da usina (25/11/2026): a linha do tempo, o Finalizar pela Performance, a Nova demanda e o Chat do Histórico
    assert 'id="etm-us"' in html and "Linha do tempo" in html and "Finalizar pela Performance" in html
    assert "Nova demanda" in html and "Chat da usina" in html
    # os Fechamentos do app: por semana, pela data de fechamento no Fracttal ou pela Engenharia
    assert 'data-visao="fracttal"' in html and 'data-visao="engenharia"' in html
    assert "Fechamento no Fracttal" in html and "Fechamento pela Performance" in html


def test_quem_pode_finalizar_vai_no_json(tela, cliente, monkeypatch):
    from test_engenharia_acompanhamento import ANA, BETO, _como

    from nexus.auth import setor_telas as ST
    assert _dados_da_tela(_como(cliente, ANA).get(URL_TELA).get_data(as_text=True))["pode"] is True
    monkeypatch.setattr(ST, "acesso", lambda: {"tudo": False, "telas": {"performance/etm"},
                                               "setor": {"id": SID.ENGENHARIA, "nome": "Engenharia"}, "erro": ""})
    assert _dados_da_tela(_como(cliente, BETO).get(URL_TELA).get_data(as_text=True))["pode"] is False


URL_FIN = "/t/performance/etm/finalizar"


@pytest.fixture
def lote(tela, monkeypatch):
    """O `tela` com mais uma OS finalizada no Fracttal (a 5) e a usina ligada ao cadastro."""
    from nexus.torres import engenharia as torre
    d = E.dados()
    mais = E.montar([w(5, "Corretiva", status=3, task="DONE")], ETMS, SET, date.today())
    monkeypatch.setattr(E, "dados", lambda: dict(d, os=d["os"] + mais))
    monkeypatch.setattr(torre, "_onde_do_cadastro",
                        lambda: (lambda texto, cod: {"usina_id": 7, "ligada_por": "de-para do Fracttal"}))


def test_finalizar_pela_engenharia_em_lote(lote, cliente, monkeypatch):
    # o botão do quadro da usina nas Estações em Aberto: as finalizadas no Fracttal que a pessoa vê, sem diagnóstico nem
    # o finalizado, numa gravação só; a que não está finalizada no Fracttal (a 1) e a que não é da tela (a 99) ficam
    from test_engenharia_acompanhamento import ANA, SAME, _como

    from nexus.performance.etm import marcas as M
    gravacoes = []
    real = M._publicar
    monkeypatch.setattr(M, "_publicar", lambda eventos: (gravacoes.append(len(eventos)), real(eventos)))
    c = _como(cliente, ANA)
    r = c.post(URL_FIN, json={"usina": U, "os": ["3", "5", "1", "99"], "comentario": "Sensores limpos"}, headers=SAME)
    j = r.get_json()
    assert r.status_code == 200 and sorted(j["feitas"]) == ["3", "5"] and sorted(j["fora"]) == ["1", "99"]
    assert len(gravacoes) == 1
    e = M.estado(M.ler(forcar=True)["eventos"])
    assert e["50003"]["finalizado"] is True and e["50005"]["finalizado"] is True and "50001" not in e
    assert {x["usina_id"] for x in M._reler()["eventos"]} == {7}
    # de novo: já estão finalizadas, nada a gravar
    j = c.post(URL_FIN, json={"usina": U, "os": ["3"], "comentario": "ok"}, headers=SAME).get_json()
    assert j["feitas"] == [] and j["ja"] == ["3"] and len(gravacoes) == 1


def test_finalizar_em_lote_pula_a_que_tem_diagnostico(lote, cliente):
    from test_engenharia_acompanhamento import ANA, SAME, _como

    from nexus.performance.etm import marcas as M
    M.marcar({"wid": 50003, "folio": "3", "codigo": "ALF100-ESTM1"}, "diagnostico", 1, ANA, True)
    j = _como(cliente, ANA).post(URL_FIN, json={"usina": U, "os": ["3", "5"], "comentario": "ok"}, headers=SAME).get_json()
    assert j["feitas"] == ["5"] and j["ja"] == ["3"]


def test_finalizar_em_lote_so_quem_e_da_engenharia_e_do_proprio_site(lote, cliente, monkeypatch):
    from test_engenharia_acompanhamento import ANA, BETO, SAME, _como

    from nexus.auth import setor_telas as ST
    from nexus.performance.etm import marcas as M
    r = _como(cliente, ANA).post(URL_FIN, json={"usina": U, "os": ["3"]}, headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403
    # desde 24/11/2026 quem finaliza é a Performance: a Engenharia, com a tela marcada, lê e não grava
    monkeypatch.setattr(ST, "acesso", lambda: {"tudo": False, "telas": {"performance/etm"},
                                               "setor": {"id": SID.ENGENHARIA, "nome": "Engenharia"}, "erro": ""})
    r = _como(cliente, BETO).post(URL_FIN, json={"usina": U, "os": ["3"], "comentario": "ok"}, headers=SAME)
    assert r.status_code == 403 and "Performance" in r.get_json()["erro"]
    assert M._reler()["eventos"] == []


URL_CHAT = "/t/performance/etm/usina/comentarios"


def test_o_chat_da_usina_junta_os_comentarios_das_os_dela(tela, cliente):
    # o "Chat da usina" do Histórico do app: os comentários da Engenharia em todas as OS da usina, o mais novo primeiro
    from datetime import datetime, timezone

    from test_engenharia_acompanhamento import ANA, _como

    from nexus.engenharia import os_acompanhamento as O

    def item(wid, folio, texto, dia, autor="Pessoa Um"):
        return {"os_": {"wid": wid, "folio": folio, "codigo": "ALF100-ESTM1"}, "autor": autor, "texto": texto,
                "quando": datetime(2026, 10, dia, 12, 0, tzinfo=timezone.utc), "origem_id": f"c{wid}{dia}", "nota": "sim"}
    O.importar_comentarios([item(50001, "1", "Sem comunicação desde ontem", 20),
                            item(50003, "3", "Piranômetro trocado", 22, autor="Pessoa Dois"),
                            item(99999, "9", "De outra usina", 23)], "teste")
    O.classificar({"wid": 50001, "folio": "1", "codigo": "ALF100-ESTM1"}, 2, None, ANA, True)   # não é comentário
    c = _como(cliente, ANA)
    j = c.get(URL_CHAT, query_string={"usina": U}).get_json()
    assert [x["os"] for x in j["comentarios"]] == ["3", "1"]
    x = j["comentarios"][0]
    assert (x["texto"], x["nome"], x["titulo"], x["quando"]) == ("Piranômetro trocado", "Pessoa Dois",
                                                                  "Estação sem comunicação", "22/10/2026 09:00")
    assert c.get(URL_CHAT, query_string={"usina": "Cliente Y - Usina Beta - CE"}).get_json()["comentarios"] == []


def test_o_chat_da_usina_sem_o_livro_diz(tela, cliente, monkeypatch):
    from test_engenharia_acompanhamento import ANA, _como

    from nexus.engenharia import os_acompanhamento as O
    monkeypatch.setattr(O, "ler", lambda forcar=False: {"eventos": [], "lido_em": None, "erro": "Timeout: banco"})
    r = _como(cliente, ANA).get(URL_CHAT, query_string={"usina": U})
    assert r.status_code == 503 and "Timeout" in r.get_json()["erro"]


def test_cada_os_leva_quantos_comentarios_tem(tela, cliente):
    # a lista do Histórico diz quantos comentários cada OS tem (a conta sai das linhas, sem abrir a cifra)
    from test_engenharia_acompanhamento import ANA, _como

    from nexus.engenharia import os_acompanhamento as O
    os1 = {"wid": 50001, "folio": "1", "codigo": "ALF100-ESTM1"}
    O.registrar_comentario(os1, "Primeiro", ANA, True, "sim")
    O.registrar_comentario(os1, "Segundo", ANA, True, "sim")
    o = {x["os"]: x for x in _dados_da_tela(_como(cliente, ANA).get(URL_TELA).get_data(as_text=True))["oss"]}
    assert o["1"]["n_coment"] == 2 and o["3"]["n_coment"] == 0


# ── a revisão da 4ª rodada (26/10/2026) ──────────────────────────────────────────────────────────────────────────────
def test_a_usina_da_os_segue_a_da_etm():
    # a OS sem grupo virava a usina "" (o cartão dela não abria) e o espaço dobrado separava uma usina em duas (as ETMs
    # num cartão, as OS noutro): a OS usa o mesmo nome limpo da ETM
    oss = {o["os"]: o for o in E.montar([dict(w(1, "Corretiva"), groups_1_description=""),
                                         dict(w(2, "Corretiva"), groups_1_description="Cliente X -  Usina Alfa - MG ")],
                                        ETMS, SET, HOJE)}
    assert (oss["1"]["usina"], oss["1"]["cliente"]) == (E.SEM_USINA, "Não identificado")
    assert oss["2"]["usina"] == U
    assert E.cliente_de(E.SEM_USINA) == "Não identificado"


def test_sem_leitura_do_fracttal_finalizar_e_chat_dizem_que_estao_lendo(tela, cliente, monkeypatch):
    # depois de subir, a cópia vazia não vira "nenhum comentário" nem "não está mais finalizada": a tela diz que lê
    from test_engenharia_acompanhamento import ANA, SAME, _como

    from nexus.performance.etm import marcas as M
    monkeypatch.setattr(E, "dados", lambda: {"os": [], "usinas": {}, "lido": 0.0, "lendo": True, "erro": ""})
    c = _como(cliente, ANA)
    r = c.post(URL_FIN, json={"usina": U, "os": ["3"], "comentario": "ok"}, headers=SAME)
    assert r.status_code == 503 and "Lendo" in r.get_json()["erro"]
    r = c.get(URL_CHAT, query_string={"usina": U})
    assert r.status_code == 503 and "Lendo" in r.get_json()["erro"]
    assert len(tela) == 2 and M._reler()["eventos"] == []                  # pediu a leitura e não gravou nada


def test_finalizar_em_lote_recusa_o_pedido_torto(lote, cliente):
    from test_engenharia_acompanhamento import ANA, SAME, _como

    from nexus.performance.etm import marcas as M
    c = _como(cliente, ANA)
    for corpo in ([U], {"usina": U, "os": "35"}, {"usina": U, "os": 5}, {"os": ["3"]},
                  {"usina": U, "os": [str(n) for n in range(501)]}):
        assert c.post(URL_FIN, json=corpo, headers=SAME).status_code == 400, corpo
    assert M._reler()["eventos"] == []


def test_o_chat_diz_quantos_comentarios_nao_abriram(tela, cliente, app):
    # com a chave do cofre trocada (ou sem ela), o comentário não abre: o botão contava 1 e a gaveta dizia "nenhum"
    from test_engenharia_acompanhamento import ANA, _como

    from nexus.cadastro.cifra import gerar_chave
    from nexus.engenharia import os_acompanhamento as O
    O.registrar_comentario({"wid": 50001, "folio": "1", "codigo": "ALF100-ESTM1"}, "Antes da troca", ANA, True, "sim")
    app.config["NEXUS_CHAVE_CADASTRO"] = gerar_chave()
    O.limpar()
    j = _como(cliente, ANA).get(URL_CHAT, query_string={"usina": U}).get_json()
    assert j["comentarios"] == [] and j["ilegiveis"] == 1


# ── os Fechamentos por semana (26/10/2026, Levi: "Pode fazer a aba Fechamentos por semana, como no app.") ────────────
def test_a_data_em_que_a_engenharia_encerrou_a_os(banco):
    # a do app de ETM: o diagnóstico ou o finalizado pela Engenharia, o que veio por último; desligado o finalizado, vale
    # o diagnóstico; sem os dois, a OS não está encerrada
    from datetime import datetime, timezone

    from nexus.performance.etm import marcas as M

    def d(dia):
        return datetime(2026, 10, dia, 12, 0, tzinfo=timezone.utc)

    def marca(evento, dia, **k):
        return dict({"os_": OSE, "evento": evento, "quando": d(dia), "origem_id": f"{evento}{dia}"}, **k)
    M.importar_marcas([marca("diagnostico", 20, valor_id=2), marca("finalizado", 22, ligado=True)], "teste")
    e = _marcas()
    assert e["diagnostico_em"] == d(20) and M.encerrada_em(e) == d(22)
    M.importar_marcas([marca("finalizado", 23, ligado=False)], "teste")
    assert M.encerrada_em(_marcas()) == d(20)
    M.importar_marcas([marca("diagnostico", 24, valor_id=0)], "teste")
    e = _marcas()
    assert e["diagnostico_em"] is None and M.encerrada_em(e) is None


def test_a_tela_leva_o_dia_do_fechamento_pela_engenharia(tela, cliente):
    from datetime import datetime, timedelta, timezone

    from test_engenharia_acompanhamento import ANA, _como

    from nexus.performance.etm import marcas as M
    M.marcar({"wid": 50001, "folio": "1", "codigo": "ALF100-ESTM1"}, "diagnostico", 1, ANA, True)
    o = {x["os"]: x for x in _dados_da_tela(_como(cliente, ANA).get(URL_TELA).get_data(as_text=True))["oss"]}
    hoje = datetime.now(timezone(timedelta(hours=-3))).date().isoformat()
    assert o["1"]["eng_fim_dia"] == hoje                          # aberta no Fracttal, encerrada pela Engenharia hoje
    assert o["3"]["eng_fim_dia"] == "" and o["3"]["fim_dia"]       # fechada no Fracttal, a Engenharia ainda não


def test_cada_os_em_andamento_diz_se_esta_em_verificacao(tela, cliente):
    """09/11/2026: o filtro da coluna Em andamento é pela fase da OS: "verificacao" a que espera a verificação (a coluna
    Em verificação do Quadro da equipe), "andamento" a outra; as das outras colunas, sem fase."""
    from test_engenharia_acompanhamento import ANA, _como
    d = _dados_da_tela(_como(cliente, ANA).get(URL_TELA).get_data(as_text=True))
    for o in d["oss"]:
        if o["coluna"] == "em_andamento":
            assert o["fase"] == ("verificacao" if o["status"] == "Em Verificação" else "andamento"), o["os"]
        else:
            assert o["fase"] == "", o["os"]
    assert any(o["fase"] for o in d["oss"])



def test_a_demanda_que_cita_a_os_entra_na_linha_do_tempo_da_os(pagina_etm, cliente, monkeypatch):
    # Levi, 25/11/2026: "Quando eu criar uma nova demanda, vai aparecer também na linha do tempo? [...] Na linha do tempo da OS"
    from test_engenharia_acompanhamento import ANA, _como

    from nexus.torres.performance import etm_tela
    pedidas = []
    monkeypatch.setattr(etm_tela, "demandas_das", lambda folios, uid=None: pedidas.append(set(folios)) or [
        {"titulo": "Conferir o piranômetro", "para": "Caio Reis", "situacao": "Aberta", "ultimo": "Caio Reis respondeu",
         "de": "Ana Lima", "quando": "25/11 07:00", "iso": "2026-11-25T10:00:00+00:00"}])
    html = _como(cliente, ANA).get(URL_OS).get_data(as_text=True)
    assert pedidas == [{"17003"}]
    assert "Demanda para Caio Reis: Conferir o piranômetro (Aberta) · Caio Reis respondeu" in html and "Ana Lima · 25/11 07:00" in html


def test_o_finalizar_em_lote_pede_o_comentario_e_ele_fica_na_linha_do_tempo(lote, cliente):
    # Levi, 25/11/2026: "deve ser obrigatório, eu coloco um comentário [...] na linha do tempo [...] vai ter lá, finalizado
    # por tal pessoa, e aí o comentário [...] Não é para se perder essa linha do tempo"
    from test_engenharia_acompanhamento import ANA, SAME, _como

    from nexus.performance.etm import marcas as M
    from nexus.torres.performance import etm_tela
    c = _como(cliente, ANA)
    r = c.post(URL_FIN, json={"usina": U, "os": ["3"], "comentario": "   "}, headers=SAME)
    assert r.status_code == 400 and "obrigatório" in r.get_json()["erro"] and M._reler()["eventos"] == []
    j = c.post(URL_FIN, json={"usina": U, "os": ["3", "5"], "comentario": "Sensores limpos e cabo trocado"}, headers=SAME).get_json()
    assert sorted(j["feitas"]) == ["3", "5"] and j["sem_comentario"] == []
    chat = c.get(URL_CHAT, query_string={"usina": U}).get_json()
    fins = [x for x in chat["comentarios"] if x["texto"].startswith(etm_tela.COMENTARIO_FIM)]
    assert sorted(x["os"] for x in fins) == ["3", "5"] and all(x["nome"] == "Ana Lima" for x in fins)
    assert fins[0]["texto"] == etm_tela.COMENTARIO_FIM + "Sensores limpos e cabo trocado"
    html = c.get(URL_TELA).get_data(as_text=True)
    assert '"Finalizado pela Performance: "' in html and "'Finalizada pela Performance por '" in html
