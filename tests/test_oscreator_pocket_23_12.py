"""O OS Creator Pocket, a versão de celular (Levi, 23/12/2026: "uma nova seção separada, focada no OS Creator, versão
Pocket, versão de celular [...] só os elementos mais essenciais"; e as três partes: "solicitação, criar OS, histórico").

Aqui: o que a tela lê ao abrir, o Histórico em páginas, a IA de criar OS e quem vê o item do menu. As gravações são as
rotas de sempre do OS Creator, com os testes delas. O Fracttal e a Anthropic são de mentira; nomes e usinas inventados."""
import datetime as dt
import json

import pytest
from test_oscreator_solic_engenharia import JWT, USINA, api, cli  # noqa: F401  (fixture)

from os_web import historico_recorte, lista_central, pocket_web as P, rotas, rotas_acomp, solic_ia as IA, solic_web as sw

USINA_2 = "Cliente Y - Usina Teste 2 - UF"
ASSETS = [
    {"id": 1, "code": "CPP100-INVR2.1", "label": "Inversor 2.1", "description": "Inversor 2.1 Marca", "tipo": "Inversor", "usina": USINA, "cliente": "Cliente X"},
    {"id": 2, "code": "CPP100-INVR2.3", "label": "Inversor 2.3", "description": "Inversor 2.3 Marca", "tipo": "Inversor", "usina": USINA, "cliente": "Cliente X"},
    {"id": 3, "code": "CPP100-ETRK1", "label": "CPP100-ETRK1 — Tracker 15.100", "description": "Tracker 15.100", "tipo": "Estrutura Trackers", "usina": USINA, "cliente": "Cliente X"},
    {"id": 4, "code": "CPP100-ESTM1", "label": "Estação Meteorológica 1", "description": "Estação Meteorológica 1", "tipo": "Estação Meteorológica", "usina": USINA, "cliente": "Cliente X"},
    {"id": 5, "code": "CPP100", "label": USINA, "description": USINA, "tipo": "Usina", "usina": USINA, "cliente": "Cliente X"},
    {"id": 6, "code": "CPP100-CABN1", "label": "Cabine 1", "description": "Cabine 1", "tipo": "Cabine", "usina": USINA, "cliente": "Cliente X"},
    {"id": 7, "code": "SMP200-INVR1.1", "label": "Inversor 1.1", "description": "Inversor 1.1", "tipo": "Inversor", "usina": USINA_2, "cliente": "Cliente Y"},
]
RESPOSTA = {"atividade": "string", "usina": "Usina Teste 1", "ativos": ["inversor 2.1", "inversor 2.3"], "titulo": "",
            "observacao": "Strings 3 e 5 sem corrente.", "responsavel": "Bruno Souza", "evento": "", "faltou": ""}


@pytest.fixture
def pk(cli, monkeypatch):
    import catalogos
    monkeypatch.setattr(api, "load_assets_cached", lambda *a, **k: [dict(x) for x in ASSETS])
    monkeypatch.setattr(sw, "temas_para_tela", lambda: [{"chave": "inversor_inspecao", "nome": "Inspeção de inversor",
                        "classif1": "Corretiva", "tipo": "Corretiva", "n_subs": 2, "motivo": "", "tipos": ["Inversor"]}])
    monkeypatch.setattr(catalogos, "tipos_solicitacao", lambda: {"classif1": [{"id": 7, "description": "Para o Ativo"}]})
    pedidos, resposta = [], {"j": dict(RESPOSTA)}

    def chamar(chave, sistema, usuario, cliente=None):
        pedidos.append({"sistema": sistema, "usuario": usuario})
        return {"texto": json.dumps(resposta["j"], ensure_ascii=False), "custo_usd": 0.01}
    monkeypatch.setattr(IA, "CHAVE", lambda: "chave-de-teste")
    monkeypatch.setattr(IA, "chamar", chamar)
    monkeypatch.setattr(IA, "LIBERADO", None)
    monkeypatch.setattr(IA, "REGISTRAR", None)
    cli.pedidos, cli.resposta = pedidos, resposta
    return cli


# ── ao abrir ──────────────────────────────────────────────────────────────────
def test_o_inicio_traz_o_que_a_tela_precisa_numa_leitura(pk):
    j = pk.get("/os/api/pocket/inicio").get_json()
    assert [(u["curta"], u["cliente"], u["codigo"]) for u in j["usinas"]] == [("Usina Teste 1", "Cliente X", "CPP100"),
                                                                            ("Usina Teste 2", "Cliente Y", "SMP200")]
    assert [a["chave"] for a in j["atividades"]] == ["geracao", "usina", "etm", "inspecao", "string", "tracker", "zero"]
    assert [a["chave"] for a in j["atividades"] if a["ocorrencia"]] == ["string", "tracker"]
    assert j["classif1"] == [{"id": 7, "txt": "Para o Ativo"}] and j["temas"][0]["chave"] == "inversor_inspecao"
    assert j["ia"] is True and j["limites"]["os_mb"] == 4 and j["agora"].count("T") == 1


def test_o_ambiente_de_teste_nao_aparece_na_lista():
    teste = [dict(a, usina="TESTE - PA - Cabine 1", cliente="TESTE - PA") for a in ASSETS]
    assert P.usinas(teste) == [] and len(P.usinas(ASSETS + teste)) == 2


def test_sem_a_chave_a_tela_abre_sem_a_ia(pk, monkeypatch):
    monkeypatch.setattr(IA, "CHAVE", None)
    assert pk.get("/os/api/pocket/inicio").get_json()["ia"] is False


def test_o_clone_aberto_pelo_current_app_ve_as_chaves_do_nexus(monkeypatch):
    """25/12/2026: a tela da Zeladoria abriu o clone com o `current_app`, e o Pedir com IA e o Falar sumiram de todos."""
    from flask import current_app

    from nexus import create_app
    from nexus.torres.oscreator import ponte
    app = create_app({"NEXUS_SECRET_KEY": "k", "NEXUS_SENHA_ADMIN": "s", "ANTHROPIC_API_KEY": "sk-ant-teste"})
    for gancho in ("CHAVE", "LIBERADO", "REGISTRAR"):
        monkeypatch.setattr(IA, gancho, None)
    # abrir o clone aponta a pasta de dados deste PC; sem devolver, o quadro de Garantias dos testes seguintes lia a cópia de verdade
    monkeypatch.setitem(rotas_acomp._DISCO, "pasta", rotas_acomp._DISCO["pasta"])
    with app.app_context():
        clone = ponte.clone(current_app)
    with clone.test_request_context("/"):
        assert IA.CHAVE() == "sk-ant-teste"


def test_sem_o_login_do_fracttal_a_resposta_diz(pk):
    with pk.session_transaction() as s:
        s.clear()
    for rota in ("inicio", "historico"):
        r = pk.get("/os/api/pocket/" + rota)
        assert r.status_code == 401 and r.get_json()["login"] is True


# ── o Histórico ───────────────────────────────────────────────────────────────
class _Lista:
    central = True
    criada_em = 0

    def __init__(self, linhas):
        self.linhas, self.info = linhas, {"total": len(linhas)}


def _os(i, **muda):
    d = {"id": i, "folio": str(20000 + i), "cliente": "Cliente X", "usina": USINA, "tipo": "Inversor", "ativo": "Inversor 2.1",
         "descricao": "[Inversor 2.1] - Troca de fusível %d" % i, "status_id": 1, "status": "Em Processo",
         "data": "2026-12-%02dT09:30:00" % (i % 20 + 1), "etiquetas": [], "codigos": ["CPP100-INVR2.1"]}
    return dict(d, **muda)


@pytest.fixture
def hist(pk, monkeypatch):
    lidos = []
    lista = _Lista([_os(i) for i in range(70, 0, -1)] + [_os(99, status="Concluída", status_id=3, codigos=["a", "b"])])

    def ler(modo, id_account, id_label, de, ate, status_ids, **kw):
        lidos.append((modo, id_account, de, ate, kw))
        return lista, lista.linhas, lista.info, None
    monkeypatch.setattr(rotas, "ler_lista", ler)
    monkeypatch.setattr(lista_central, "periodo_valido", lambda de, ate: True)
    pk.lidos, pk.lista = lidos, lista
    return pk


def test_o_historico_vem_resumido_e_em_paginas(hist):
    j = hist.get("/os/api/pocket/historico").get_json()
    # Levi: "O número da OS, ativo e descrição. Tá? E talvez a data da criação"
    assert j["linhas"][0] == {"id": 70, "folio": "20070", "ativo": "Inversor 2.1", "usina": "Usina Teste 1",
                              "descricao": "Troca de fusível 70", "status": "Em Processo", "tom": "alerta", "data": "11/12/2026"}
    assert len(j["linhas"]) == P.POR_PAGINA and j["total"] == 71 and j["paginas"] == 8
    fim = hist.get("/os/api/pocket/historico?pagina=8").get_json()
    assert [(o["ativo"], o["tom"]) for o in fim["linhas"]] == [("Vários", "ok")]           # a OS de vários ativos, a 71ª


@pytest.mark.parametrize("desc, curta", [
    ("Coleta de Dados de Geração, Coleta de Dados de Geração", "Coleta de Dados de Geração"),
    ("[Inversor 1.1] - Teste, desconsiderar, [Inversor 1.2] - Teste, descons", "Teste, desconsiderar"),
    ("Limpeza, reaperto e troca", "Limpeza, reaperto e troca"), ("[Inversor 1.1]", "[Inversor 1.1]"), ("", "")])
def test_a_os_de_varias_tarefas_diz_o_titulo_uma_vez(desc, curta):
    """Visto nas OS 23330 e 23331 de verdade (TESTE - PA, 25/12/2026): o Fracttal junta o título de cada tarefa."""
    assert P.titulo_unico(desc) == curta


# ── o Histórico das solicitações (Levi, 25/12/2026: "vai ser o que a pessoa solicitou, e aí ele vai dizer se virou OS ou não") ──
def _sol(n, **k):
    return dict({"id_code": n, "usina": USINA, "cliente": "Cliente X", "ativo": "Inversor 2.1 Marca", "status": "Aberta", "data": "2026-12-20T15:00:00",
                 "descricao_full": "[Inversor 2.1] - Troca de fusível", "criado_por": "Ana Teste",
                 "observacao": "Desligou ontem.\n\n[PCM]\nData sugerida: 31/12/2026 08:00", "os_folio": None, "id_work_order": None}, **k)


@pytest.fixture
def sols(pk, monkeypatch):
    from os_web import rotas_solic
    pk.lidos = []
    linhas = [_sol(12), _sol(11, status="Em Processo", os_folio="20011", id_work_order=5), _sol(10, status="Cancelada"),
              _sol(9, status="Reaberta (refazer)")] + [_sol(n, ativo="Tracker 15.100") for n in range(8, 0, -1)]

    def ler(conta=None, limite=120):
        pk.lidos.append((conta, limite))
        return [dict(x) for x in linhas]
    monkeypatch.setattr(api, "list_minhas_solicitacoes", ler)
    rotas_solic._esquecer_lista()
    yield pk
    rotas_solic._esquecer_lista()


def test_a_solicitacao_diz_se_virou_os(sols):
    j = sols.get("/os/api/pocket/solicitacoes").get_json()
    assert [(s["id"], s["situacao"], s["tom"], s["folio"]) for s in j["linhas"][:4]] == [
        ("12", "Ainda sem OS", "info", ""), ("11", "Virou a OS 20011", "ok", "20011"), ("10", "Não virou OS", "neutro", ""),
        ("9", "Devolvida para refazer", "alerta", "")]
    um = j["linhas"][0]
    assert (um["ativo"], um["usina"], um["descricao"], um["detalhes"]) == ("Inversor 2.1", "Usina Teste 1", "Troca de fusível", "Desligou ontem.")
    assert um["data_sugerida"] == "31/12/2026 08:00" and (j["total"], j["paginas"], len(j["linhas"])) == (12, 2, P.POR_PAGINA)


def test_so_as_da_pessoa_e_quem_grava_esquece_a_lista(sols):
    from os_web import rotas_solic
    for _ in range(2):
        sols.get("/os/api/pocket/solicitacoes")
    assert sols.lidos == [(None, P.MAX_SOLICITACOES)]           # None: a conta de quem está logado, separada pelo Fracttal
    rotas_solic._esquecer_lista()
    sols.get("/os/api/pocket/solicitacoes")
    sols.get("/os/api/pocket/solicitacoes?atualizar=1")
    assert len(sols.lidos) == 3


@pytest.mark.parametrize("busca, ids", [("tracker", 8), ("20011", 1), ("nao virou", 1), ("usina teste FUSIVEL", 12), ("nada disso", 0)])
def test_a_busca_das_solicitacoes(sols, busca, ids):
    assert sols.get("/os/api/pocket/solicitacoes", query_string={"busca": busca}).get_json()["total"] == ids
    assert sols.get("/os/api/pocket/solicitacoes", query_string={"busca": busca, "usina": "Usina Teste 1"}).get_json()["total"] == ids
    assert sols.get("/os/api/pocket/solicitacoes", query_string={"busca": busca, "usina": "Usina Teste 2"}).get_json()["total"] == 0


def test_duas_usinas_com_o_mesmo_nome_nao_misturam_as_solicitacoes(sols, monkeypatch):
    """O nome curto se repete em dois clientes; a solicitação sem cliente gravado não some do filtro."""
    linhas = [_sol(3), _sol(2, cliente="Cliente Y"), _sol(1, cliente="—")]
    monkeypatch.setattr(api, "list_minhas_solicitacoes", lambda conta=None, limite=120: [dict(x) for x in linhas])
    j = sols.get("/os/api/pocket/solicitacoes", query_string={"usina": "Usina Teste 1", "cliente": "Cliente X", "atualizar": "1"}).get_json()
    assert [s["id"] for s in j["linhas"]] == ["3", "1"]


def test_as_visoes_sao_as_do_os_creator(hist):
    for visao, esperado in (("criadas", ("criadas", None)), ("atribuidas", ("atribuidas", None)),
                            ("todas", ("criadas", "TODOS")), ("qualquer", ("criadas", None))):
        hist.get("/os/api/pocket/historico?visao=" + visao)
        assert hist.lidos[-1][:2] == esperado
    de, ate = (dt.date.fromisoformat(x) for x in hist.lidos[-1][2:4])
    assert (ate - de).days == 30


def test_a_busca_ignora_acento_e_olha_a_lista_inteira(hist):
    j = hist.get("/os/api/pocket/historico?busca=fusivel 7").get_json()
    assert j["total"] == 8 and {x["folio"] for x in j["linhas"]} >= {"20007", "20070"}
    assert hist.get("/os/api/pocket/historico?busca=nada disso").get_json()["linhas"] == []


def test_a_busca_vale_antes_do_teto_de_2000(hist):
    """Levi, 23/12/2026, no Histórico: "dentro desses 3.000 aí, tinha só tipo 200 daquela usina". O período que passa do teto
    é recortado pela busca antes do corte, como no computador."""
    hist.get("/os/api/pocket/historico?busca=FUSÍVEL usina")
    r = hist.lidos[-1][4]["recorte"]
    assert r and r.sem_tarefa() is r and r.serve(_os(1)) and not r.serve(_os(1, descricao="Limpeza", ativo="Tracker"))
    assert r.chave != historico_recorte.Recorte(busca=r.busca).chave
    hist.get("/os/api/pocket/historico?busca=fu")
    assert not hist.lidos[-1][4]["recorte"]                # pouca letra: não gasta uma leitura do Fracttal


def test_a_usina_em_foco_filtra_pelo_nome_exato(hist):
    """27/12/2026: pelo texto, "Usina Teste 1" trazia a OS da Usina Teste 2 que tivesse um 1 no ativo ou no número."""
    outra = _os(500, usina="Cliente X - Usina Teste 2 - UF", ativo="Inversor 1.1")
    irma = _os(501, cliente="Cliente Y", usina="Usina Teste 1")                                  # o mesmo nome noutro cliente
    hist.lista.linhas += [outra, irma]
    j = hist.get("/os/api/pocket/historico", query_string={"usina": "Usina Teste 1", "cliente": "Cliente X"}).get_json()
    r = hist.lidos[-1][4]["recorte"]
    assert j["total"] == 71 and r and r.serve(_os(1)) and r.serve(_os(1, usina="Usina Teste 1")) and not r.serve(outra) and not r.serve(irma)
    assert r.chave != P.Busca("", "Usina Teste 2", "Cliente X").chave                            # a lista guardada de uma não serve à outra
    assert hist.get("/os/api/pocket/historico", query_string={"usina": "Usina Teste 2", "cliente": "Cliente X", "busca": "inversor"}).get_json()["total"] == 1


def test_a_lista_que_nao_veio_diz_o_erro(hist, monkeypatch):
    monkeypatch.setattr(rotas, "ler_lista", lambda *a, **k: (None, [], {}, "o Fracttal não respondeu"))
    j = hist.get("/os/api/pocket/historico").get_json()
    assert j["linhas"] == [] and j["erro"] == "o Fracttal não respondeu"


# ── a IA de criar OS ──────────────────────────────────────────────────────────
def _pedir(c, texto="recompor string nos inversores 2.1 e 2.3 de CPP 100", **mais):
    return c.post("/os/api/solic/ia/os", json=dict({"texto": texto}, **mais))


def test_a_ia_de_criar_os_marca_os_ativos_e_a_atividade(pk):
    f = _pedir(pk).get_json()
    assert (f["atividade"], f["usina"], f["usina_curta"]) == ("string", USINA, "Usina Teste 1")
    assert [a["id"] for a in f["ativos"]] == [1, 2] and f["observacao"] == "Strings 3 e 5 sem corrente."
    assert f["responsavel"] == {"id_personnel": 502, "name": "Bruno Souza"} and f["pronta"] and not f["perguntas"]
    assert f["anterior"]["ativos"] == ["Inversor 2.1", "Inversor 2.3"]      # o que volta na próxima fala
    p = pk.pedidos[-1]
    assert "Bruno Souza" not in p["sistema"] and "Usina Teste 1 - UF (CPP100)" in p["sistema"]       # nome da equipe não vai


def test_o_codigo_falado_com_espaco_e_o_da_usina(pk):
    """O reconhecimento de fala escreve "CPP 100", e o campo chama a usina de CPP100."""
    codigos = IA.codigos_das_usinas(ASSETS)
    for t in ("inversor de CPP 100", "inversor de cpp100", "inversor de C P P 100", "CPP-100"):
        assert IA.usina_pelo_codigo(t, codigos) == USINA, t
    assert IA.usina_pelo_codigo("inversor de CPP 1000", codigos) == "" and IA.usina_pelo_codigo("XCPP100", codigos) == ""
    assert IA.usina_pelo_codigo("CPP 100 e SMP200", codigos) == ""
    # desde 24/12/2026 o código começa pelo cliente
    assert IA.codigos_das_usinas([{"usina": USINA, "code": c} for c in ("CLNT-CPP100-INVR2.1", "CLNT-CPP100", "SMP200-TRK1")]) == {USINA: "CPP100"}
    pk.resposta["j"] = dict(RESPOSTA, usina="")
    assert _pedir(pk).get_json()["usina"] == USINA


def test_o_ativo_que_a_usina_nao_tem_vira_aviso(pk):
    pk.resposta["j"] = dict(RESPOSTA, ativos=["inversor 2.1", "inversor 2.9"])
    f = _pedir(pk).get_json()
    assert [a["id"] for a in f["ativos"]] == [1] and f["avisos"] == ['Ativo "inversor 2.9" não encontrado na Usina Teste 1.']
    pk.resposta["j"] = dict(RESPOSTA, ativos=["inversor 2.9"])
    f = _pedir(pk).get_json()
    assert not f["pronta"] and f["perguntas"][0] == "Quais ativos da Usina Teste 1?"


def test_todos_os_do_tipo(pk):
    pk.resposta["j"] = dict(RESPOSTA, ativos=["todos os inversores"])
    assert [a["id"] for a in _pedir(pk).get_json()["ativos"]] == [1, 2]


def test_a_atividade_manda_no_tipo_do_ativo(pk):
    pk.resposta["j"] = dict(RESPOSTA, atividade="etm", ativos=[])            # a estação é uma só: já vem marcada
    assert [a["id"] for a in _pedir(pk).get_json()["ativos"]] == [4]
    pk.resposta["j"] = dict(RESPOSTA, atividade="usina", ativos=[])
    assert [a["id"] for a in _pedir(pk).get_json()["ativos"]] == [5]
    pk.resposta["j"] = dict(RESPOSTA, atividade="tracker", ativos=["tracker 15"])
    assert [a["id"] for a in _pedir(pk).get_json()["ativos"]] == [3]
    pk.resposta["j"] = dict(RESPOSTA, atividade="tracker", ativos=["inversor 2.1"])      # inversor não tem plano de tracker
    assert _pedir(pk).get_json()["ativos"] == []


def test_do_zero_aceita_qualquer_ativo_e_pede_o_titulo(pk):
    pk.resposta["j"] = dict(RESPOSTA, atividade="zero", ativos=["cabine 1"], titulo="Limpeza da cabine")
    f = _pedir(pk).get_json()
    assert f["pronta"] and f["titulo"] == "Limpeza da cabine" and [a["id"] for a in f["ativos"]] == [6]
    pk.resposta["j"] = dict(RESPOSTA, atividade="zero", ativos=["cabine 1"], titulo="")
    f = _pedir(pk).get_json()
    assert not f["pronta"] and "Qual é o nome da OS?" in f["perguntas"]


def test_para_mim_e_quem_esta_na_sessao(pk):
    with pk.session_transaction() as s:
        s["jwt"], s["conta"] = JWT, {"nome": "Carla Dias", "email": "teste@exemplo.invalid"}
    pk.resposta["j"] = dict(RESPOSTA, responsavel="mim")
    assert _pedir(pk).get_json()["responsavel"]["id_personnel"] == 504


def test_sem_atividade_ou_responsavel_a_ficha_pergunta(pk):
    pk.resposta["j"] = dict(RESPOSTA, atividade="inventada", responsavel="")
    f = _pedir(pk).get_json()
    assert f["atividade"] == "" and not f["pronta"]
    assert f["perguntas"][0] == "Qual é a atividade?" and "Quem é o responsável?" in f["perguntas"]


def test_a_fala_seguinte_leva_a_ficha_anterior(pk):
    f = _pedir(pk).get_json()
    pk.resposta["j"] = dict(RESPOSTA, responsavel="Carla Dias")
    g = _pedir(pk, "troca o responsável para a Carla", anterior=f["anterior"]).get_json()
    assert g["responsavel"]["id_personnel"] == 504
    assert '"Inversor 2.3"' in pk.pedidos[-1]["usuario"] and "troca o responsável" in pk.pedidos[-1]["usuario"]


def test_as_travas_sao_as_do_pedir_com_ia(pk, monkeypatch):
    assert _pedir(pk, " ").status_code == 400
    monkeypatch.setattr(IA, "LIBERADO", lambda: False)                         # o teto do mês da Nexus IA
    assert _pedir(pk).status_code == 503 and not pk.pedidos
    monkeypatch.setattr(IA, "LIBERADO", None)
    gastos = []
    monkeypatch.setattr(IA, "REGISTRAR", lambda res, setor, quem: gastos.append((setor, res["custo_usd"])))
    _pedir(pk)
    assert gastos == [("criar_os", 0.01)]
    monkeypatch.setattr(IA, "CHAVE", None)
    assert _pedir(pk).status_code == 503


def test_todos_os_trackers_sem_a_estrutura_da_usina_e_o_corte_avisado():
    ativos = [{"id": 900, "code": "CPP100-ETKR1", "label": "Estrutura de Trackers", "curto": "Estrutura de Trackers", "tipo": "Estrutura Trackers",
               "tipo_nome": "Estrutura Trackers"}] + \
             [{"id": i, "code": "CPP100-ETRK%d" % i, "label": "Tracker 15.%d" % i, "curto": "Tracker 15.%d" % i, "tipo": "Estrutura Trackers",
               "tipo_nome": "Estrutura Trackers"} for i in range(100, 160)]
    achados, faltam, _ = P.achar_ativos(["todos os trackers"], ativos)
    assert [a["id"] for a in achados] == list(range(100, 160)) and not faltam
    usinas = P.usinas(ASSETS)
    f = P.ficha({"atividade": "tracker", "usina": "Usina Teste 1", "ativos": ["todos os trackers"]}, usinas, lambda u: ativos,
                dt.datetime(2026, 12, 23, 10), [])
    assert len(f["ativos"]) == P.MAX_ATIVOS and "Marquei 40 dos 60 ativos. Confira a lista." in f["avisos"]


def test_a_os_do_zero_com_parte_de_fora_pede_atencao():
    certa = {"ok": True, "code": "A", "os": {"wo_folio": "101"}}
    assert P.trad.mensagem_bulk([certa])["alerta"] is False
    assert P.trad.mensagem_bulk([certa, {"ok": False, "code": "B", "erro": "x"}])["alerta"] is True
    assert P.trad.mensagem_agrupada({"ok": True, "os": {"wo_folio": "101"}, "n_criadas": 2})["alerta"] is False
    assert P.trad.mensagem_agrupada({"ok": True, "os": {}, "n_criadas": 2})["alerta"] is True


# ── o item do menu e a página ─────────────────────────────────────────────────
def test_o_pocket_abre_sem_moldura_e_o_computador_segue_no_inicio(logado):
    from nexus.torres import descobrir_torres
    torre = next(t for t in descobrir_torres() if t.id == "os")
    # o clique no ícone do menu recolhido abre a 1ª tela: no computador, continua o Início do OS Creator
    assert torre.telas[-1].id == "pocket" and torre.telas[-1].nome == "Nexus Pocket"
    r = logado.get("/t/os/pocket")
    h = r.get_data(as_text=True)
    assert r.status_code == 200 and "os-moldura" not in h and "oscreator-pocket.js" in h
    for txt in ("Solicitação", "Criar OS", "Histórico"):
        assert txt in h
