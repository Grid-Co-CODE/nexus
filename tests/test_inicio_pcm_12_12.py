"""O Início do setor PCM (Levi, 12/12/2026: "já começa a montar o de chamados e o de segurança [...] e o de PCM [...] eu
quero que siga esse mesmo padrão visual"; "Monta tudo, deixa pronto"). O que se prova: cada número é o da tela dona (a
fonte chama a função dela e não refaz a conta); a parte que não veio diz "sem leitura agora" e não vira zero; nos testes
nada é lido sozinho; cada link do bloco abre uma tela que existe; e nada de pessoa sai da fonte para a página."""
import re
import types
from collections import Counter
from datetime import date, timedelta

import pytest

from conftest import SENHA_TESTE
from nexus.inicio import pcm as P
from nexus.inicio import pcm_vista as V

HOJE = date(2026, 12, 12)


@pytest.fixture(autouse=True)
def _sem_copia():
    P.limpar()
    yield
    P.limpar()


def _entrar(cliente, admin=True):
    assert cliente.post("/entrar", data={"senha": SENHA_TESTE}).status_code == 302
    with cliente.session_transaction() as s:
        s["admin"] = admin
    return cliente


# ── as partes de mentira, na forma em que as fontes as entregam ───────────────────────────
def _conta(n, feitas, andamento, nao, pausadas=0, **k):
    return dict({"n": n, "feitas": feitas, "andamento": andamento, "nao": nao, "pausadas": pausadas}, **k)


def _partes():
    semana = dict(_conta(100, 57, 8, 35, pausadas=6), ok=True, week="2026-W50", num=50, pend=12, rascunho=False,
                  velha=False, gerado="2026-12-12T04:30:58Z", filtrada=False, nao_achou="", futura=False, comeca="07/12",
                  rot="Semana 50 · 07/12 a 11/12 · em curso",
                  semanas=[{"week": "2026-W51", "num": 51, "rot": "Semana 51 · 14/12 a 18/12 · próxima"},
                           {"week": "2026-W50", "num": 50, "rot": "Semana 50 · 07/12 a 11/12 · em curso"}],
                  prox={"week": "2026-W51", "num": 51, "pend": 46, "usinas": 7},
                  dias=[_conta(40, 30, 2, 8, dia="seg", data="07/12"), _conta(60, 27, 6, 27, dia="ter", data="08/12")],
                  clientes=[_conta(70, 40, 5, 25, cliente="Cliente A"), _conta(30, 17, 3, 10, cliente="Cliente B")])
    gestao = {"ok": True, "gerado": "2026-12-12T01:26:16", "bd_lido": True,
              "rel": {"abertas": 19, "n": 2, "regua": 7,
                      "linhas": [{"os": "501", "usina": "Usina R", "cliente": "Cliente A", "dias": 15},
                                 {"os": "502", "usina": "Usina S", "cliente": "Cliente B", "dias": 9}]},
              "mpm": {"n": 3, "mes": "dezembro",
                      "linhas": [{"usina": "Usina M", "cliente": "Cliente A", "total": 21, "feitas": 0, "vencidas": 21},
                                 {"usina": "Usina N", "cliente": "Cliente A", "total": 10, "feitas": 4, "vencidas": 6},
                                 {"usina": "Usina O", "cliente": "Cliente B", "total": 8, "feitas": 6, "vencidas": 2}]},
              "ho": {"n": 7, "pior": 117}, "rol": {"n": 57, "min": 5, "pior": 16},
              "bkl": {"n": 4, "idade": 25, "abertas": 40,
                      "linhas": [{"os": "7104", "usina": "Usina P", "cliente": "Cliente A", "tipo": "Preventiva (MPA)", "idade": 200, "pct": 83},
                                 {"os": "8466", "usina": "Usina Q", "cliente": "Cliente A", "tipo": "Corretiva", "idade": 95, "pct": 0},
                                 {"os": "8783", "usina": "Usina R", "cliente": "Cliente B", "tipo": "Corretiva", "idade": 61, "pct": 96},
                                 {"os": "9602", "usina": "Usina S", "cliente": "Cliente B", "tipo": "Zeladoria", "idade": 26, "pct": 10}]}}
    fora = {"ok": True, "gestao_ok": True, "finalizadas": 4, "velha": False,
            "linhas": [{"os": "9058", "usina": "Usina F", "cliente": "Cliente A", "tarefa": "Tarefa 1", "motivo": "Aguardando cliente",
                        "tira": True, "desde": "2026-10-19T12:00:00Z", "desde_txt": "19/10", "dias": 54},
                       {"os": "9059", "usina": "Usina G", "cliente": "Cliente B", "tarefa": "Tarefa 2", "motivo": "Pendente recurso",
                        "tira": True, "desde": "2026-11-30T12:00:00Z", "desde_txt": "30/11", "dias": 12},
                       {"os": "9060", "usina": "Usina G", "cliente": "Cliente B", "tarefa": "Tarefa 3", "motivo": "Chuva",
                        "tira": False, "desde": "2026-12-12T12:00:00Z", "desde_txt": "12/12", "dias": 0}]}
    almox = {"ok": True, "abaixo": 20, "no_limite": 3, "unitario": 177, "almoxarifados": 63, "ciclo": "12/12 00:39", "aviso": "",
             "linhas": [{"id": "11", "nome": "Cliente A - Usina X", "abaixo": 10, "no_limite": 0, "pecas": 42},
                        {"id": "12", "nome": "Cliente B - Usina Y", "abaixo": 0, "no_limite": 1, "pecas": 66}]}
    return {"semana": semana, "gestao": gestao, "fora": fora, "almox": almox, "inventario": {"ok": True, "n": 9},
            "demandas": {"ok": True, "abertas": 0, "vencem": 0, "vencidas": 0}}


def _fontes(partes=None, **troca):
    partes = dict(partes or _partes(), **troca)
    return {k: (lambda _app, p=p: p) for k, p in partes.items()}


def _vista(**troca):
    return V.vista({"lido": True, "lido_em": "12/12 01:50", "partes": dict(_partes(), **troca)})


# ── a vista (pura) ───────────────────────────────────────────────────────────────────────
def test_a_semana_no_painel_e_na_gaveta():
    s = _vista()["sem"]
    assert (s["num"], s["pct"], s["n"], s["nao"], s["andamento"], s["pausadas"], s["pend"]) == (50, 57, 100, 35, 8, 6, 12)
    assert s["periodo"] == "07/12 a 08/12" and s["url"] == "/t/pcm/quadro?semana=2026-W50"
    assert [c["cliente"] for c in s["linhas"]] == ["Cliente A", "Cliente B"] and s["linhas"][0]["pct"] == 57
    cols = s["graf"]["cols"]
    assert [c["valor"] for c in cols] == ["40", "60"] and [r["c"] for r in cols[0]["rs"]] == ["ip-g-forte", "ip-g-leve", "ip-g-aberto"]
    # as partes empilham na escala da maior coluna: a de 60 ocupa a altura toda
    assert round(sum(r["a"] + 1 for r in cols[1]["rs"])) == s["graf"]["h"]


def test_fora_da_programacao_conta_so_a_que_tira_e_diz_a_do_app_a_parte():
    f = _vista()["fora"]
    assert (f["n"], f["so_app"], f["usinas"], f["mais_antiga"], f["finalizadas"]) == (2, 1, 2, 54, 4)
    assert [x["os"] for x in f["linhas"]] == ["9058", "9059"] and f["linhas"][0]["url"] == "/t/comando/conversa/os/9058"
    assert {b["r"]: b["v"] for b in f["hb"]} == {"Aguardando cliente": "1", "Pendente recurso": "1"}


def test_o_religamento_separa_o_que_passou_da_regua_e_so_ele_pede_acao():
    r = _vista()["rel"]
    assert (r["abertas"], r["n"], r["pior"], r["pior_os"]) == (19, 2, 15, "501")
    assert [(b["r"], b["v"], b["al"]) for b in r["hb"]] == [("até 7 dias", "17", False), ("8 a 14 dias", "1", True),
                                                            ("15 dias ou mais", "1", True)]


def test_a_mpm_e_a_conta_dos_insights_agrupada_por_cliente_sem_regua_nova():
    m = _vista()["mpm"]
    assert (m["n"], m["mes"], m["vencidas"], m["clientes_n"]) == (3, "dezembro", 29, 2)
    assert m["clientes"] == [{"cliente": "Cliente A", "usinas": 2, "vencidas": 27}, {"cliente": "Cliente B", "usinas": 1, "vencidas": 2}]
    assert [x["usina"] for x in m["linhas"]] == ["Usina M", "Usina N", "Usina O"]      # a ordem é a dos Insights


def test_o_radar_por_tempo_em_aberto_e_por_tipo():
    b = _vista()["bkl"]
    assert (b["n"], b["abertas"], b["pior"], b["pior_os"]) == (4, 40, 200, "7104")
    assert [(x["r"], x["v"]) for x in b["hb"]] == [("26 a 60 dias", "1"), ("61 a 90 dias", "1"), ("91 a 180 dias", "1"),
                                                  ("mais de 180 dias", "1")]
    assert b["tipos"][0]["r"] == "Corretiva" and b["clientes_txt"] == "Cliente A 2, Cliente B 2"


def test_o_almoxarifado_leva_ao_cartao_do_almoxarifado_na_tela():
    a = _vista()["alm"]
    assert (a["abaixo"], a["no_limite"], a["com_abaixo"], a["n_linhas"]) == (20, 3, 1, 2)
    assert a["linhas"][0]["url"] == "/t/pcm/pecas#almox-11" and [b["r"] for b in a["hb"]] == ["Cliente A - Usina X"]


def test_as_pendencias_e_os_links_delas():
    p = _vista()["pend"]
    assert [(k["rot"], k["val"], k["pede"]) for k in p] == [
        ("Handover vencido", "7", True), ("OS que rolam de semana", "57", False), ("Não coube na semana 51", "46", False),
        ("Inventário a revisar", "9", True), ("Demandas para o PCM", "0", False)]
    assert [k["url"] for k in p] == ["/t/pcm/insights", "/t/pcm/insights", "/t/pcm/quadro?semana=2026-W51&pend=1#pendentes",
                                     "/t/pcm/pecas/inventario", "/t/comando/caixa-de-entrada?dem=setor"]
    assert p[2]["nota"] == "tarefas · 7 usinas" and p[4]["nota"] == "nenhuma aberta"


def test_sem_a_semana_seguinte_publicada_o_que_nao_coube_e_o_da_semana_do_quadro():
    k = _vista(semana=dict(_partes()["semana"], prox=None))["pend"][2]
    assert (k["rot"], k["val"], k["url"]) == ("Não coube na semana 50", "12", "/t/pcm/quadro?semana=2026-W50&pend=1#pendentes")


def test_a_parte_que_nao_veio_diz_o_motivo_e_nao_vira_zero():
    v = _vista(gestao={"ok": False, "motivo": "A Gestão PCM não foi lida agora."}, inventario={"ok": False, "motivo": "x"},
               almox={"ok": False})
    for chave in ("rel", "mpm", "bkl"):
        assert v[chave] == {"ok": False, "motivo": "A Gestão PCM não foi lida agora."}
    assert v["alm"]["ok"] is False and v["alm"]["motivo"]
    assert v["sem"]["ok"] and v["fora"]["ok"]                      # as outras partes seguem
    p = {k["rot"]: k for k in v["pend"]}
    assert p["Handover vencido"]["val"] is None and p["OS que rolam de semana"]["val"] is None
    assert p["Inventário a revisar"]["val"] is None and p["Demandas para o PCM"]["val"] == "0"


def test_a_hora_da_programacao_sai_em_brasilia_e_a_da_gestao_como_veio():
    assert V._hora("2026-12-12T04:30:58Z") == "12/12 às 01:30" and V._hora("2026-12-12T01:26:16") == "12/12 às 01:26"
    assert V._hora("") == "" and V._hora(None) == ""


# ── a página ─────────────────────────────────────────────────────────────────────────────
def test_o_administrador_abre_o_inicio_do_pcm_pelo_seletor(app, cliente):
    P.atualizar(app, _fontes())
    html = _entrar(cliente).get("/?setor=pcm").get_data(as_text=True)
    assert 'id="ip"' in html and 'data-espera="0"' in html and "inicio-pcm.css" in html and "inicio-setor.css" in html
    for texto in ("Programação da semana", "Fora da programação", "Religamentos abertos", "MPM de dezembro vencida",
                  "OS paradas há mais de 25 dias", "Peças abaixo do mínimo", "Handover vencido", "Não coube na semana 51",
                  "Inventário a revisar", "Demandas para o PCM", "De onde vêm os números"):
        assert texto in html, texto
    assert "A semana 50 está com <b>57% das 100 tarefas feitas</b>" in html
    for gaveta in ("sem", "fora", "rel", "mpm", "bkl", "alm"):
        assert f'data-abre="{gaveta}"' in html and f'id="ip-gav-{gaveta}" hidden' in html
    assert "OS fora do App" in html                                # dito no "De onde vêm os números": ficou de fora


def test_o_setor_pcm_ve_o_inicio_dele_e_o_responsavel_ufv_nao(app, cliente, monkeypatch):
    """Liberado ao time em 12/12/2026. Levi, perguntado se os Responsáveis UFV também veriam: "Só o PCM por enquanto"."""
    from nexus import inicio as INI
    from nexus.auth import setor_telas
    from nexus.cadastro import setor_ids as SID
    assert [d["parte"] for d in INI.disponiveis(False, SID.PCM)] == ["pcm"]
    assert INI.disponiveis(False, SID.RESPONSAVEL_UFV) == [] and INI.disponiveis(False, SID.SUPERVISAO_CAMPO) == []
    P.atualizar(app, _fontes())

    def no_setor(sid, nome):
        monkeypatch.setattr(setor_telas, "acesso", lambda: {"tudo": True, "telas": set(), "erro": "", "setor": {"id": sid, "nome": nome}})
    no_setor(SID.PCM, "PCM")
    c = _entrar(cliente, admin=False)
    html = c.get("/").get_data(as_text=True)
    assert 'id="ip"' in html and "inicio-pcm.css" in html and "ip-setores" not in html and "Programação da semana" in html
    assert c.get("/?parte=pcm").status_code == 200
    no_setor(SID.RESPONSAVEL_UFV, "Responsável UFV")
    html = c.get("/?setor=pcm").get_data(as_text=True)
    assert 'id="ip"' not in html and "Telas prontas" in html and c.get("/?parte=pcm").status_code == 404


def test_o_bloco_sozinho_vem_marcado_para_o_script_trocar(app, cliente):
    P.atualizar(app, _fontes())
    r = _entrar(cliente).get("/?parte=pcm")
    assert r.headers.get("X-Nexus-Parte") == "inicio-pcm"
    html = r.get_data(as_text=True)
    assert html.lstrip().startswith("<section") and "<html" not in html and "Programação da semana" in html


def test_sem_leitura_nenhuma_a_pagina_abre_dizendo_que_esta_lendo(cliente):
    html = _entrar(cliente).get("/?setor=pcm").get_data(as_text=True)
    assert 'data-espera="1"' in html and "Lendo a programação da semana" in html and "ip-fileira--pcm-a" not in html


def test_na_pagina_a_parte_que_nao_veio_diz_sem_leitura_agora(app, cliente):
    P.atualizar(app, _fontes(gestao={"ok": False, "motivo": "A Gestão PCM não foi lida agora."}))
    html = _entrar(cliente).get("/?setor=pcm").get_data(as_text=True)
    assert html.count("sem leitura agora") >= 3 and "A Gestão PCM não foi lida agora." in html
    assert "Programação da semana" in html and 'data-abre="rel"' not in html and 'id="ip-gav-mpm"' not in html


def test_a_fonte_que_quebra_nao_derruba_as_outras(app, cliente):
    def quebra(_app):
        raise RuntimeError("fora do ar")
    P.atualizar(app, dict(_fontes(), almox=quebra))
    v = P.bloco(app)
    assert v["alm"]["ok"] is False and v["sem"]["ok"] and v["rel"]["ok"]
    assert _entrar(cliente).get("/?setor=pcm").status_code == 200


def test_a_leitura_que_falha_depois_nao_apaga_a_boa_de_antes(app):
    P.atualizar(app, _fontes())
    P.atualizar(app, _fontes(semana={"ok": False, "motivo": "A programação da semana não foi lida agora."}))
    v = P.bloco(app)
    assert v["sem"]["ok"] and v["sem"]["n"] == 100 and "semana" in v["atrasos"]


def test_nos_testes_a_copia_nao_le_nada_sozinha(app, monkeypatch):
    chamadas = []
    monkeypatch.setattr(P._C, "fontes", {k: (lambda _a, k=k: chamadas.append(k) or {"ok": True}) for k in P.FONTES})
    assert P.bloco(app) == {"lido": False, "espera": True} and chamadas == []


def test_cada_link_do_bloco_abre_uma_tela_que_existe(app, cliente):
    P.atualizar(app, _fontes())
    html = _entrar(cliente).get("/?parte=pcm").get_data(as_text=True)
    links = set(re.findall(r'href="(/t/[^"]+)"', html))
    assert len(links) >= 10
    no_menu = {f"/t/{t.id}/{tela.id}" for t in app.extensions["nexus_torres"] for tela in t.telas}
    mapa = app.url_map.bind("localhost")
    da_os = 0
    for url in sorted(links):
        caminho = url.replace("&amp;", "&").split("#")[0].split("?")[0]
        mapa.match(caminho, method="GET")                          # NotFound se a rota não existir
        if caminho.startswith(V.U_OS):
            da_os += 1                                              # a OS abre na conversa dela, que não é item do menu
            continue
        tela = "/".join(caminho.split("/")[:4])
        assert tela in no_menu, url
    # a OS abre pelo mesmo endereço dos Insights do PCM (a tela dona das OS do bloco), e só ela fica fora do menu
    with open(app.jinja_loader.get_source(app.jinja_env, "pcm/insights.html")[1], encoding="utf-8") as f:
        assert f"'{V.U_OS}' ~ os" in f.read()
    assert da_os >= 5
    # as telas donas, uma a uma (a aba Inventário mora dentro do Almoxarifado: /t/pcm/pecas/inventario)
    for tela in ("/t/pcm/quadro", "/t/pcm/fora-da-programacao", "/t/pcm/insights", "/t/pcm/acompanhamento", "/t/pcm/pecas",
                 "/t/comando/caixa-de-entrada"):
        assert tela in no_menu and any(u.startswith(tela) for u in links), tela
    assert "/t/pcm/pecas/inventario" in links


# ── as fontes: o número é o da tela dona ─────────────────────────────────────────────────
def _linha(os_id, dia, status, cliente="Cliente A", usina="Cliente A - Usina 1 - SP"):
    return {"os_id": os_id, "dia": dia, "status_bd": status, "cliente": cliente, "usina": usina}


def test_a_semana_e_a_que_o_quadro_abre_contada_pelo_estado_do_quadro(app, monkeypatch):
    from nexus.pcm import quadro as Q
    from nexus.pcm import telas as T
    rows = [_linha(1, "Segunda-feira (07/12)", "Finalizados"), _linha(2, "Segunda-feira (07/12)", "pausado"),
            _linha(3, "Terça-feira (08/12)", "Em progresso", cliente="Cliente B"), _linha(4, "Terça-feira (08/12)", ""),
            _linha("FAMA-9", "Terça-feira (08/12)", "")]                           # a OS da FAMA não é tarefa do Quadro
    w50 = {"week": "2026-W50", "num": 50, "rows": rows, "pendentes": [{"os_id": 7, "usina": "U1"}],
           "dates": {"seg": "07/12", "ter": "08/12"}}
    w51 = {"week": "2026-W51", "num": 51, "rows": [], "pendentes": [{"os_id": 8, "usina": "U1"}, {"os_id": 9, "usina": "U2"}]}
    pedidos = []

    def quadro_semana(cfg, semana, rodada):
        pedidos.append((semana, rodada))
        return {"sem": w50, "fonte_sem": "publicada", "publicadas": [w50, w51], "rasc": [], "dia": date(2026, 12, 11),
                "leitura": types.SimpleNamespace(dados={"geradoEm": "2026-12-12T04:30:58Z"}, velha=False)}
    monkeypatch.setattr(T, "_quadro_semana", quadro_semana)
    s = P._semana(app)
    assert pedidos == [(None, None)]                                # numa sexta: a semana que o Quadro abre sem pedir
    assert s["futura"] is False and s["filtrada"] is False and s["rot"] == "Semana 50 · 07/12 a 11/12 · em curso"
    conta = Counter(Q.estado(r) for r in rows[:4])
    assert (s["n"], s["feitas"], s["andamento"], s["pausadas"], s["nao"]) == (
        4, conta["Finalizada"], conta["Em progresso"] + conta["Pausada"], conta["Pausada"], conta["Não iniciada"]) == (4, 1, 2, 1, 1)
    assert [(d["dia"], d["data"], d["n"]) for d in s["dias"]] == [("seg", "07/12", 2), ("ter", "08/12", 2)]
    assert sorted((c["cliente"], c["n"]) for c in s["clientes"]) == [("Cliente A", 3), ("Cliente B", 1)]
    assert s["pend"] == 1 and s["prox"] == {"week": "2026-W51", "num": 51, "pend": 2, "usinas": 2}
    assert s["gerado"] == "2026-12-12T04:30:58Z" and s["rascunho"] is False


def test_sem_semana_nenhuma_a_fonte_diz_que_nao_leu(app, monkeypatch):
    from nexus.pcm import telas as T
    monkeypatch.setattr(T, "_quadro_semana", lambda *a: {"sem": None, "fonte_sem": "", "publicadas": [], "rasc": [],
                                                         "dia": HOJE,
                                                         "leitura": types.SimpleNamespace(dados=None, velha=False)})
    assert P._semana(app) == {"ok": False, "motivo": "A programação da semana não foi lida agora."}


# ── qual semana: a que começa depois de sexta, e o filtro ──────────────────────────────────────────
def _sem(week, n=2, pend=0):
    seg = date.fromisocalendar(int(week[:4]), int(week[-2:]), 1)
    return {"week": week, "num": seg.isocalendar()[1], "pendentes": [{"os_id": i, "usina": "U1"} for i in range(pend)],
            "rows": [_linha(i, f"Segunda-feira ({seg:%d/%m})", "") for i in range(n)]}


def _quadro(monkeypatch, dia, publicadas, ativa, rasc=(), rascunho=None):
    """Um `_quadro_semana` de mentira com a regra do de verdade: a semana pedida (a publicada, ou o rascunho dela) e,
    sem pedir, a ativa do App. Devolve a lista das semanas que foram pedidas a ele."""
    from nexus.pcm import telas as T
    pedidos = []

    def quadro_semana(cfg, semana, rodada):
        pedidos.append(semana)
        out = {"leitura": types.SimpleNamespace(dados={"geradoEm": "2026-12-12T04:30:58Z"}, velha=False),
               "publicadas": list(publicadas), "rasc": list(rasc), "dia": dia, "sem": None, "fonte_sem": "", "rodada": None}
        sem = next((s for s in publicadas if s["week"] == (semana or ativa)), None)
        if sem is not None:
            out.update(sem=sem, fonte_sem="publicada")
        elif semana and rascunho and rascunho["week"] == semana:
            out.update(sem=rascunho, fonte_sem="rascunho", rodada="r1")
        return out
    monkeypatch.setattr(T, "_quadro_semana", quadro_semana)
    return pedidos


SEXTA, SABADO, DOMINGO = date(2026, 12, 11), date(2026, 12, 12), date(2026, 12, 13)


def test_a_que_comeca_so_vale_no_sabado_e_no_domingo():
    """Levi, 12/12/2026 (um sábado): "depois de sexta pode mostrar a que começa"."""
    assert P.a_que_comeca(SEXTA) is None and P.a_que_comeca(SEXTA + timedelta(days=3)) is None      # sexta e segunda
    assert P.a_que_comeca(SABADO) == "2026-W51" and P.a_que_comeca(DOMINGO) == "2026-W51"
    assert P.a_que_comeca(date(2026, 12, 26)) == "2026-W53" and P.a_que_comeca(date(2027, 1, 2)) == "2027-W01"   # a virada do ano


def test_no_fim_de_semana_o_bloco_mostra_a_semana_que_comeca(app, monkeypatch):
    pub = [_sem("2026-W50", 3), _sem("2026-W51", 5, pend=2)]
    pedidos = _quadro(monkeypatch, SABADO, pub, "2026-W50")
    s = P._semana(app)
    assert pedidos == [None, "2026-W51"]
    assert (s["week"], s["num"], s["n"], s["nao"], s["pend"]) == ("2026-W51", 51, 5, 5, 2)
    assert s["futura"] is True and s["comeca"] == "14/12" and s["filtrada"] is False and s["nao_achou"] == ""
    assert s["rot"] == "Semana 51 · 14/12 a 18/12 · próxima"
    # na sexta ainda é a semana em curso, e o Quadro só é perguntado uma vez
    pedidos = _quadro(monkeypatch, SEXTA, pub, "2026-W50")
    s = P._semana(app)
    assert pedidos == [None] and s["week"] == "2026-W50" and s["futura"] is False


def test_no_fim_de_semana_sem_a_semana_seguinte_fica_a_que_o_quadro_abre_e_o_rascunho_do_nexus_vale(app, monkeypatch):
    pub = [_sem("2026-W50", 3)]
    _quadro(monkeypatch, DOMINGO, pub, "2026-W50")
    assert P._semana(app)["week"] == "2026-W50"                     # a W51 ainda não existe: não se inventa semana vazia
    rasc = [{"semana": "2026-W51", "rodada": "r1", "publicada": False}]
    _quadro(monkeypatch, DOMINGO, pub, "2026-W50", rasc=rasc, rascunho=_sem("2026-W51", 4))
    s = P._semana(app)
    assert s["week"] == "2026-W51" and s["rascunho"] is True and s["n"] == 4
    assert [x["rot"] for x in s["semanas"]] == ["Semana 51 · 14/12 a 18/12 · rascunho do Nexus", "Semana 50 · 07/12 a 11/12"]


def test_o_filtro_de_semana_aceita_o_numero_o_dia_a_chave_e_o_rotulo_da_lista(app, monkeypatch):
    """Levi, 12/12/2026: "é sempre bom poder filtrar outras semanas"; e a regra de ouro: o filtro é digitável."""
    pub = [_sem("2026-W49", 7), _sem("2026-W50", 3), _sem("2026-W51", 5)]
    _quadro(monkeypatch, SEXTA, pub, "2026-W50")
    lista = P._semana(app)["semanas"]
    assert [x["rot"] for x in lista] == ["Semana 51 · 14/12 a 18/12 · próxima", "Semana 50 · 07/12 a 11/12 · em curso",
                                         "Semana 49 · 30/11 a 04/12"]
    for texto, week in (("49", "2026-W49"), (" semana 49 ", "2026-W49"), ("2026-W49", "2026-W49"), ("2026w49", "2026-W49"),
                        ("16/12", "2026-W51"), ("03/12/2026", "2026-W49"), ("Semana 51 · 14/12 a 18/12 · próxima", "2026-W51")):
        s = P._semana(app, texto)
        assert (s["week"], s["filtrada"], s["nao_achou"]) == (week, True, ""), texto
    s = P._semana(app, "49")
    assert s["n"] == 7 and s["futura"] is False and s["rot"] == "Semana 49 · 30/11 a 04/12"
    assert P._semana(app, "51")["futura"] is True
    # a semana de agora, pedida pelo número, não é filtro; a que não existe deixa a de agora e diz que não achou
    s = P._semana(app, "50")
    assert (s["week"], s["filtrada"], s["nao_achou"]) == ("2026-W50", False, "")
    for texto in ("30", "abc", "31/02", "2026-W10"):
        s = P._semana(app, texto)
        assert (s["week"], s["filtrada"], s["nao_achou"]) == ("2026-W50", False, texto), texto


def test_na_pagina_o_filtro_troca_so_a_semana_e_o_bloco_buscado_de_novo_leva_a_semana(app, cliente, monkeypatch):
    P.atualizar(app, _fontes())
    _quadro(monkeypatch, SEXTA, [_sem("2026-W49", 7), _sem("2026-W50", 3)], "2026-W50")
    c = _entrar(cliente)
    html = c.get("/?setor=pcm").get_data(as_text=True)              # sem filtro: a semana da cópia, o campo vazio
    assert 'name="semana" type="text" data-lista="ip-semanas" data-envia' in html and "lista-sugestoes.js" in html
    assert '<script type="application/json" id="ip-semanas">["Semana 51' in html
    assert "Voltar à semana de agora" not in html and 'value="Semana' not in html
    html = c.get("/?setor=pcm&semana=49").get_data(as_text=True)
    assert "A semana 49 ficou com <b>0% das 7 tarefas feitas</b>" in html and "Semana 49 · 30/11" in html
    assert 'value="Semana 49 · 30/11 a 04/12"' in html and "Voltar à semana de agora" in html
    assert "/t/pcm/quadro?semana=2026-W49" in html and "semana=49" in html.split('data-url="')[1].split('"')[0]
    assert "Religamentos abertos" in html and "<b>19 religamentos</b>" in html      # os outros painéis são os de agora
    r = c.get("/?parte=pcm&semana=49")                               # o bloco sozinho também vem na semana pedida
    assert r.headers.get("X-Nexus-Parte") == "inicio-pcm" and "A semana 49 ficou com" in r.get_data(as_text=True)
    html = c.get("/?setor=pcm&semana=xyz").get_data(as_text=True)
    assert "Não achei a semana “xyz” na programação: segue a de agora." in html and "Voltar à semana de agora" not in html


def test_a_semana_que_ainda_nao_comecou_nao_cobra_tarefa_nao_iniciada(app, cliente):
    semana = dict(_partes()["semana"], futura=True, comeca="14/12", week="2026-W51", num=51, feitas=0, andamento=0, pausadas=0,
                  nao=100, pend=3)
    P.atualizar(app, _fontes(semana=semana))
    html = _entrar(cliente).get("/?setor=pcm").get_data(as_text=True)
    assert "A semana 51 começa em 14/12 com <b>100 tarefas programadas</b> e 3 que não couberam nela." in html
    assert "ainda não começou" in html and "programadas · começa em 14/12" in html
    painel = html.split('data-abre="sem"')[1].split('data-abre="fora"')[0]
    assert "ip-pede" not in painel and "ip-g-aberto" not in painel   # nada em âmbar numa semana que começa na segunda
    assert "tarefas programadas por dia" in painel and "seg 07/12: 40 tarefas programadas" in painel


def test_a_semana_pedida_que_quebra_nao_derruba_o_bloco(app, cliente, monkeypatch):
    P.atualizar(app, _fontes())

    def quebra(_app, pedido=None):
        raise RuntimeError("a leitura caiu")
    monkeypatch.setattr(P, "_semana", quebra)
    r = _entrar(cliente).get("/?setor=pcm&semana=49")
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "A semana 50 está com <b>57% das 100 tarefas feitas</b>" in html
    assert "Não achei a semana “49” na programação: segue a de agora." in html


def _t(os_, tipo, dias, usina="Cli - Usina A - SP", os_status="Em processo", aberta=True, **k):
    t = {"os": os_, "tipo": tipo, "dias": dias, "usina": usina, "osStatus": os_status, "aberta": aberta,
         "estado": "Não Iniciada" if aberta else "Finalizada", "tarefa": k.pop("tarefa", f"{tipo} {os_}"),
         "dataProg": k.pop("dataProg", "2026-12-05"), "criacao": k.pop("criacao", "2026-09-01"), "cluster": "SP 01",
         "responsavel": "Pessoa Teste", "atrasado": dias > 0}
    t.update(k)
    return t


def _gestao_de_teste():
    return {"geradoEm": "2026-12-12T01:26:16", "tarefas": [
        _t(1, "Religamento", 15, usina="Cli - Usina R - PA"), _t(2, "Religamento", 3),
        _t(20, "Preventiva", 5, tarefa="[Grid] - MPM - Inversor", usina="Cli - Usina M - AL"),
        _t(20, "Preventiva", 0, tarefa="[Grid] - MPM - Cabine", usina="Cli - Usina M - AL", os_status="Verificação"),
        _t(10, "Handover", 100, usina="Outro - Usina H - SC"),
        _t(40, "Corretiva", 60, criacao="2026-09-01"), _t(41, "Corretiva", 2, criacao="2026-12-01")]}


def test_a_gestao_e_a_conta_dos_insights_do_pcm_e_do_radar(app, monkeypatch):
    from nexus.pcm import fonte
    from nexus.pcm import gestao as G
    from nexus.pcm import insights_pcm as I
    g = _gestao_de_teste()
    bd = {"semanas": [{"week": "2026-W50", "rows": [{"os_id": 40, "vezes": 6}, {"os_id": 41, "vezes": 4}]}]}
    monkeypatch.setattr(G, "hoje", lambda: HOJE)
    monkeypatch.setattr(fonte, "ler_gestao", lambda cfg: fonte.Leitura(g, "teste", 1.0))
    monkeypatch.setattr(fonte, "ler", lambda cfg: fonte.Leitura(bd, "teste", 1.0))
    r = P._gestao(app)
    d = I.montar(g, bd, HOJE)                                       # o que a tela dos Insights mostra
    assert r["ok"] and r["gerado"] == "2026-12-12T01:26:16" and r["bd_lido"] is True
    assert (r["rel"]["abertas"], r["rel"]["n"], r["rel"]["regua"]) == (d["religamento"]["abertas"], d["religamento"]["n"], 7) == (2, 1, 7)
    assert r["rel"]["linhas"] == [{"os": "1", "usina": "Usina R", "cliente": "Cli", "dias": 15}]
    assert (r["mpm"]["n"], r["mpm"]["mes"]) == (d["mpm"]["n"], d["mpm"]["mes"]) == (1, "dezembro")
    assert r["mpm"]["linhas"] == [{"usina": "Usina M", "cliente": "Cli", "total": 2, "feitas": 1, "vencidas": 1}]
    assert r["ho"] == {"n": d["handover"]["n"], "pior": 100} and r["rol"] == {"n": d["rolagem"]["n"], "min": 5, "pior": 6}
    assert r["bkl"]["n"] == d["parada"]["n"] == len(r["bkl"]["linhas"]) and r["bkl"]["idade"] == d["parada"]["dias"]
    assert r["bkl"]["linhas"][0]["os"] == d["parada"]["pior"]["os"]
    # nada de pessoa sai da fonte (o responsável da OS fica na tela dona)
    assert "Pessoa Teste" not in repr(r) and all("resp" not in o for o in r["bkl"]["linhas"])


def test_a_conta_da_gestao_nao_se_refaz_enquanto_o_arquivo_e_o_mesmo(app, monkeypatch):
    from nexus.pcm import fonte
    from nexus.pcm import gestao as G
    from nexus.pcm import insights_pcm as I
    g, vezes = _gestao_de_teste(), []
    montar = I.montar
    monkeypatch.setattr(G, "hoje", lambda: HOJE)
    monkeypatch.setattr(fonte, "ler_gestao", lambda cfg: fonte.Leitura(g, "teste", 1.0))
    monkeypatch.setattr(fonte, "ler", lambda cfg: fonte.Leitura({}, "teste", 1.0))
    monkeypatch.setattr(I, "montar", lambda *a: vezes.append(1) or montar(*a))
    a, b = P._gestao(app), P._gestao(app)
    assert a == b and len(vezes) == 1


def test_sem_a_gestao_pcm_a_fonte_diz_que_nao_leu(app, monkeypatch):
    from nexus.pcm import fonte
    monkeypatch.setattr(fonte, "ler_gestao", lambda cfg: fonte.Leitura(None, "teste", erro="fora do ar"))
    monkeypatch.setattr(fonte, "ler", lambda cfg: fonte.Leitura(None, "teste", erro="fora do ar"))
    assert P._gestao(app) == {"ok": False, "motivo": "A Gestão PCM não foi lida agora."}


def test_fora_da_programacao_sao_as_linhas_da_tela_sem_o_nome_de_ninguem(app, monkeypatch):
    from nexus.pcm import motivos as M
    from nexus.pcm import telas as T
    linhas = [{"os": 9058, "tarefa": "Tarefa 1", "usina": "Cli - Usina F - SP", "usina_nome": "Usina F", "cliente": "Cli",
               "motivo": "Aguardando cliente", "tira": True, "desde": "2026-10-19T12:00:00Z", "desde_txt": "19/10/2026 09:00",
               "dias": 54, "quem": "Pessoa Teste", "tecnico": "Pessoa Teste", "quem_mostra": "Pessoa Teste", "obs": "texto livre"}]
    est = {"motivos": [], "erro": "", "lido_em": 1.0}
    pedidos = []
    monkeypatch.setattr(M, "ler", lambda cfg: est)
    monkeypatch.setattr(T, "_gestao_tarefas", lambda cfg: {"por_os": {}})
    monkeypatch.setattr(T, "linhas_fora", lambda cfg, g, e: pedidos.append((g, e)) or (linhas, 3, 0))
    f = P._fora(app)
    assert pedidos == [({"por_os": {}}, est)]                       # a mesma chamada da tela
    assert f["ok"] and f["finalizadas"] == 3 and f["gestao_ok"] is True
    assert f["linhas"] == [{"os": "9058", "usina": "Usina F", "cliente": "Cli", "tarefa": "Tarefa 1", "motivo": "Aguardando cliente",
                            "tira": True, "desde": "2026-10-19T12:00:00Z", "desde_txt": "19/10", "dias": 54}]
    assert "Pessoa Teste" not in repr(f) and "texto livre" not in repr(f)


def test_sem_o_livro_dos_motivos_fora_da_programacao_diz_que_nao_leu(app, monkeypatch):
    from nexus.pcm import motivos as M
    monkeypatch.setattr(M, "ler", lambda cfg: {"motivos": [], "erro": "OperationalError: fora", "lido_em": None})
    assert P._fora(app) == {"ok": False, "motivo": "O livro dos motivos não foi lido agora."}


def test_o_almoxarifado_sao_os_numeros_do_alto_da_tela(app, monkeypatch):
    from nexus.pcm import almoxarifado as AX
    d = {"estado": "ok", "aviso": "", "ciclo": {"fim": "12/12 00:39"},
         "kpis": {"abaixo": 20, "no_limite": 3, "saldo_unitario": 177, "sem_minimo": 124, "almoxarifados": 63},
         "por_almoxarifado": [{"id": 11, "nome": "Cli - Usina X", "abaixo": 10, "no_limite": 0, "pecas": 42},
                              {"id": 12, "nome": "Cli - Usina Y", "abaixo": 0, "no_limite": 0, "pecas": 5}]}
    monkeypatch.setattr(AX, "montar", lambda: types.SimpleNamespace(dados=d, erro="", lido_em=1.0))
    a = P._almox(app)
    assert (a["ok"], a["abaixo"], a["no_limite"], a["unitario"], a["almoxarifados"], a["ciclo"]) == (True, 20, 3, 177, 63, "12/12 00:39")
    assert a["linhas"] == [{"id": "11", "nome": "Cli - Usina X", "abaixo": 10, "no_limite": 0, "pecas": 42}]
    monkeypatch.setattr(AX, "montar", lambda: types.SimpleNamespace(dados={"estado": "sem_fonte", "aviso": "Sem saldo."}, erro="x", lido_em=None))
    assert P._almox(app) == {"ok": False, "motivo": "Sem saldo."}


def test_o_inventario_e_o_numero_da_aba_e_as_demandas_as_do_setor_pcm(app, monkeypatch):
    from nexus.cadastro import setor_ids as SID
    from nexus.comando import demandas as DM
    from nexus.pcm.inventario import revisao as R
    monkeypatch.setattr(R, "resumo", lambda cfg: {"n": 9})
    assert P._inventario(app) == {"ok": True, "n": 9}
    monkeypatch.setattr(R, "resumo", lambda cfg: None)
    assert P._inventario(app)["ok"] is False
    setores = []
    monkeypatch.setattr(DM, "contas_do_setor", lambda sid: setores.append(sid) or {"abertas": 2, "vencem": 1, "vencidas": 0})
    assert P._demandas(app) == {"ok": True, "abertas": 2, "vencem": 1, "vencidas": 0} and setores == [SID.PCM]
    monkeypatch.setattr(DM, "contas_do_setor", lambda sid: None)
    assert P._demandas(app) == {"ok": False, "motivo": "As demandas ainda estão sendo lidas."}


def test_o_modulo_cumpre_o_contrato_do_registro():
    from nexus import inicio as INI
    assert ("pcm", "PCM", "nexus.inicio.pcm", True) in INI.INICIOS          # liberado ao setor PCM em 12/12/2026
    assert (P.NOME, P.TEMPLATE, P.CSS) == ("PCM", "_inicio_pcm.html", "inicio-pcm.css")
    assert set(P.FONTES) == {"semana", "gestao", "fora", "almox", "inventario", "demandas"} and P.VALIDADE_S == 300
