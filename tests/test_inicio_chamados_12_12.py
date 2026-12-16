"""O Início do setor Chamados (Levi, 12/12/2026: "já começa a montar o de chamados [...] eu quero que siga esse mesmo
padrão visual"; "Monta tudo, deixa pronto. E aí, se eu quiser mudar alguma coisa, eu mudo").

Cada número é uma contagem dos cartões do quadro de Garantias, pela função da tela (`acomp_web.montar_quadro`): "sem
atualização" é o aviso de 5 dias do cartão, nunca uma conta refeita. Nada vai ao Fracttal; a parte que não veio diz que
não veio, sem virar zero; o setor Chamados e o administrador veem (liberado em 12/12/2026); nenhum nome de pessoa na cópia nem
no bloco. Nomes, usinas e números de mentira: o repositório é público."""
import datetime as dt
import re
import sys
import time
from datetime import date

import pytest

from conftest import SENHA_TESTE
from nexus import inicio as INI
from nexus.auth import setor_telas
from nexus.cadastro import setor_ids as SID
from nexus.inicio import chamados as CH
from nexus.inicio import chamados_vista as V
from nexus.torres.oscreator import ponte

HOJE = date(2026, 12, 12)                    # um sábado: a semana do fluxo começa em 07/12


@pytest.fixture(autouse=True)
def _sem_copia():
    CH.limpar()
    yield
    CH.limpar()


def _c(folio, col="ticket", dias=10, dias_sem=1, parada=False, status="Aguardando retorno do Fabricante",
       geral="Fabricante", marca="Marca A", tipo="Inversor", usina="Usina Um", cliente="Cliente X", grupo="inversor",
       tem_local=False, status_id=1, dias_fim=None):
    return {"folio": str(folio), "col": col, "status_id": status_id, "usina": usina, "cliente": cliente, "marca": marca,
            "tipo": tipo, "dias": dias, "dias_sem": dias_sem, "dias_fim": dias_fim, "parada": parada, "status_ch": status,
            "geral": geral, "grupo": grupo, "tem_local": tem_local}


def _cartoes():
    return [
        _c(101, dias=200, dias_sem=12, parada=True),
        _c(102, dias=95, dias_sem=6, parada=True, status="Aguardando retorno do Supervisor", geral="Grid",
           marca="Marca B", tipo="Estrutura Trackers", grupo="tracker", usina="Usina Dois", cliente="Cliente Y"),
        # 9 dias pela data, mas o quadro não acendeu o aviso: a conta daqui não refaz a régua
        _c(103, dias=40, dias_sem=9, parada=False, status="Aguardando retorno do Cliente", geral="Cliente",
           marca="Marca B", tipo="Estrutura Trackers", grupo="tracker", tem_local=True, usina="Usina Dois",
           cliente="Cliente Y"),
        _c(104, col="chegou", dias=3, dias_sem=3, status="", geral="", marca="", tipo=""),
        _c(105, dias=5, dias_sem=0, status="Standby", geral="Standby"),
        _c(201, col="fim", status_id=3, dias=50, dias_fim=4, status="Concluído", geral="Concluído"),
        _c(202, col="fim", status_id=2, dias=20, dias_fim=11, marca="Marca B", grupo="tracker"),
    ]


def _quadro(**troca):
    d = {"ok": True, "cartoes": _cartoes(), "n": {"chegou": 1, "ticket": 4, "fim": 2}, "mais_7": 0, "obs_lidas": True,
         "locais_lidos": True, "erro_obs": "", "quando": "12/12/2026 01:35", "idade_min": 12, "velho": False}
    d.update(troca)
    return d


_DEM = {"ok": True, "abertas": 2, "vencem": 0, "vencidas": 1}


def _alimentar(app, quadro=None, demandas=None):
    CH.atualizar(app, {"quadro": lambda a: _quadro() if quadro is None else quadro,
                       "demandas": lambda a: _DEM if demandas is None else demandas})


def _entrar(cliente, admin=True):
    assert cliente.post("/entrar", data={"senha": SENHA_TESTE}).status_code == 302
    with cliente.session_transaction() as s:
        s["admin"] = admin
    return cliente


def _vista(quadro=None, demandas=None):
    return V.vista({"lido": True, "lido_em": "12/12 01:47",
                    "partes": {"quadro": _quadro() if quadro is None else quadro,
                               "demandas": _DEM if demandas is None else demandas}}, HOJE)


# ── as contas: os cartões do quadro, contados ────────────────────────────────────────────
def test_os_numeros_sao_os_do_alto_do_quadro_e_a_contagem_dos_cartoes():
    q = _vista()["q"]
    assert (q["abertos"], q["chegaram"], q["finalizados"], q["verificacao"]) == (5, 1, 2, 1)
    assert (q["usinas"], q["clientes"]) == (2, 2)
    assert q["geral"] == {"Fabricante": 1, "Grid": 1, "Cliente": 1, "Standby": 1, "": 1}
    assert (q["supervisor"], q["sem_status"]) == (1, 1)
    assert [(s["status"], s["geral"], s["n"]) for s in q["status"]][-1] == ("Standby", "Em standby", 1)
    assert {s["status"]: s["geral"] for s in q["status"]}["Sem status"] == "Sem status"


def test_sem_atualizacao_e_o_aviso_do_cartao_e_nao_uma_conta_refeita():
    """O 103 tem 9 dias pela data e o quadro não acendeu o aviso dele (a régua é em horas e olha o histórico da nota):
    o Início conta 2, os que o quadro marcou."""
    sem = _vista()["q"]["sem"]
    assert sem["ok"] and (sem["n"], sem["mais8"]) == (2, 1)
    assert [x["os"] for x in sem["linhas"]] == ["101", "102"]
    assert [(b["r"], b["n"], b["pede"]) for b in sem["hb"]] == [
        ("menos de 5 dias", 3, False), ("5 a 7 dias", 1, True), ("8 a 15 dias", 1, True), ("16 a 30 dias", 0, True),
        ("mais de 30 dias", 0, True)]
    assert sem["linhas"][0]["url"] == "/t/chamados/garantias?abrir=/os/chamados/acompanhamento/101"


def test_sem_as_observacoes_o_painel_diz_que_nao_leu_em_vez_de_zero(app, cliente):
    v = _vista(_quadro(obs_lidas=False, locais_lidos=False, erro_obs="As observações não vieram do banco agora."))
    assert v["q"]["sem"]["ok"] is False
    assert [k["val"] for k in v["pend"] if k["rot"] == "Sem local da falha"] == [None]
    _alimentar(app, _quadro(obs_lidas=False, locais_lidos=False, erro_obs="As observações não vieram do banco agora."))
    html = _entrar(cliente).get("/?setor=chamados").get_data(as_text=True)
    assert "sem leitura agora" in html and "As observações não vieram do banco agora." in html
    assert 'data-abre="sem"' not in html and 'id="ip-gav-sem"' not in html
    assert "Chamados de garantia abertos" in html                      # o resto do quadro segue


def test_a_idade_o_fabricante_o_cliente_e_a_usina():
    q = _vista()["q"]
    assert (q["idade"]["mais_90"], q["idade"]["mais_180"], q["idade"]["max"]) == (2, 1, 200)
    assert [c["v"] for c in q["idade"]["cols"]["cols"]] == ["2", "1", "0", "1", "1"]
    assert [c["sinal"] for c in q["idade"]["cols"]["cols"]] == ["neutro", "neutro", "neutro", "alerta", "alerta"]
    # o chamado sem o fabricante na nota conta nos abertos e é dito à parte: não vira um "fabricante"
    assert (q["fab"]["n"], q["fab"]["sem_marca"]) == (2, 1)
    assert [(f["fab"], f["n"], f["grupo"], f["com_fab"], f["fin"]) for f in q["fab"]["linhas"]] == [
        ("Marca A", 2, "inversor", 1, 1), ("Marca B", 2, "tracker", 0, 1)]
    assert [(c["cliente"], c["n"], c["usinas"], c["com_cli"], c["paradas"]) for c in q["cli"]["linhas"]] == [
        ("Cliente X", 3, 1, 0, 1), ("Cliente Y", 2, 1, 1, 1)]
    assert [(u["usina"], u["n"], u["trk"], u["inv"], u["mais_antigo"]) for u in q["us"]["linhas"]] == [
        ("Usina Um", 3, 0, 3, "200 dias"), ("Usina Dois", 2, 2, 0, "95 dias")]
    assert q["grupos"] == {"tracker": 2, "inversor": 3, "outro": 0} and q["trk_sem_local"] == 1


def test_o_fabricante_vem_dividido_por_com_quem_esta():
    """16/12/2026: a barra por fornecedor da página do relatório de Garantias (a da analista de chamados) no Início."""
    fab = _vista()["q"]["fab"]
    a, b = fab["linhas"]
    assert [(s["g"], s["n"], s["p"]) for s in a["partes"]] == [("Fabricante", 1, 50.0), ("Standby", 1, 50.0)]
    assert [(s["g"], s["n"]) for s in b["partes"]] == [("Grid", 1), ("Cliente", 1)]
    assert all(sum(s["n"] for s in f["partes"]) == f["n"] for f in fab["linhas"])
    assert [l["g"] for l in fab["leg"]] == ["Fabricante", "Grid", "Cliente", "Standby"]   # só o que aparece
    assert {l["cls"] for l in fab["leg"]} == {"fab", "grid", "cli", "sb"}


def test_o_painel_desenha_a_barra_empilhada_e_os_tres_numeros(app, cliente):
    _alimentar(app)
    html = _entrar(cliente).get("/?setor=chamados").get_data(as_text=True)
    pn = html[html.index('data-abre="fab"'):html.index('data-abre="idade"')]
    assert pn.count('class="ip-pilha"') == 2 and "ip-g--fab" in pn and "ip-g--sb" in pn and "<svg" not in pn
    quem = html[html.index('data-abre="quem"'):html.index('id="ip-gav-ab"')]
    assert quem.count('class="ip-tres-i') == 3 and "com o fabricante" in quem and "com o cliente" in quem
    assert 'class="ip-hbs"' not in quem


def test_o_fluxo_por_semana_sai_dos_dias_do_cartao():
    f = _vista()["q"]["fluxo"]
    assert len(f["barras"]) == 12 and f["barras"][-1]["dia"] == "07/12" and f["barras"][0]["dia"] == "21/09"
    # 104 (3 dias) e 105 (5 dias) abriram na semana de 07/12; 103 (40 dias) em 02/11; 202 (20 dias) em 16/11; 201 em 19/10
    assert f["abr"][-1] == 2 and sum(f["abr"]) == 5 and f["fin"][-1] == 1 and f["fin"][-2] == 1
    assert f["barras"][-1]["dica"] == "Semana de 07/12: 2 abriram, 1 finalizado"
    q = _vista()["q"]
    assert (q["abr30"], q["fin30"]) == (3, 2)


def test_as_pendencias_dizem_quem_espera_e_o_que_nao_foi_lido():
    v = _vista()
    assert [(k["rot"], k["val"], k["pede"]) for k in v["pend"]] == [
        ("Esperam o ticket", 1, False), ("Sem status", 1, False), ("Sem local da falha", 1, False),
        ("Em verificação", 1, False), ("Demandas do setor", 2, True)]
    assert v["pend"][-1]["nota"] == "1 vencida" and v["pend"][2]["nota"] == "de 2 de tracker"
    assert _vista(_quadro(mais_7=1))["pend"][0]["pede"] is True
    sem = _vista(demandas={"ok": False, "motivo": "As demandas ainda estão sendo lidas."})["pend"][-1]
    assert sem["val"] is None and sem["nota"] == "As demandas ainda estão sendo lidas."
    # sem o quadro, só as demandas: nada vira zero
    v = _vista({"ok": False, "motivo": "O quadro de Garantias ainda não foi lido neste servidor."})
    assert v["q"] is None and v["espera"] is False and [k["rot"] for k in v["pend"]] == ["Demandas do setor"]


def test_o_cartao_guardado_nao_leva_pessoa_nem_ticket_nem_nota():
    cheio = dict(_c(1), responsavel="Pessoa Teste", criado_por="Pessoa Teste", resp_ufv="Pessoa Teste", ticket="SR 1",
                 busca="pessoa teste", note="texto livre", tempo="x")
    x = V.enxuto(cheio, "tracker", True)
    assert set(x) == set(V.CAMPOS) | {"grupo", "tem_local"} and "Pessoa Teste" not in str(x)
    assert V.enxuto(cheio, "qualquer")["grupo"] == "outro"


# ── a página ─────────────────────────────────────────────────────────────────────────────
def test_o_administrador_ve_pelo_seletor_e_o_setor_chamados_ve_o_dele(app, cliente, monkeypatch):
    _alimentar(app)
    html = _entrar(cliente).get("/?setor=chamados").get_data(as_text=True)
    assert 'id="ip"' in html and 'data-espera="0"' in html and "inicio-chamados.css" in html
    assert 'href="/?setor=chamados" class="ip-on" aria-current="page"' in html
    assert "Estão abertos <b>5 chamados de garantia</b> em 2 usinas" in html
    assert "<b>1</b> com o supervisor" in html and "Pessoa Teste" not in html
    for chave in ("ab", "sem", "quem", "fab", "idade", "cli"):
        assert f'data-abre="{chave}"' in html and f'id="ip-gav-{chave}"' in html
    r = cliente.get("/?parte=chamados")
    assert r.status_code == 200 and r.headers["X-Nexus-Parte"] == "inicio-chamados" and "<html" not in r.get_data(as_text=True)
    # quem é do setor Chamados abre no Início dele, sem seletor (liberado em 12/12/2026: Levi, depois de ver, "Boa, pode
    # montar e subir todos"); quem é de setor sem Início segue no de antes e não alcança o bloco
    monkeypatch.setattr(setor_telas, "acesso", lambda: {"tudo": True, "telas": set(), "erro": "",
                                                        "setor": {"id": SID.CHAMADOS, "nome": "Chamados"}})
    with cliente.session_transaction() as s:
        s["admin"] = False
    html = cliente.get("/").get_data(as_text=True)
    assert 'id="ip"' in html and "ip-setores" not in html and "Estão abertos <b>5 chamados de garantia</b>" in html
    assert cliente.get("/?parte=chamados").status_code == 200
    assert [lib for p, _s, _m, lib in INI.INICIOS if p == "chamados"] == [True]
    monkeypatch.setattr(setor_telas, "acesso", lambda: {"tudo": True, "telas": set(), "erro": "",
                                                        "setor": {"id": SID.ZELADORIA, "nome": "Zeladoria"}})
    html = cliente.get("/?setor=chamados").get_data(as_text=True)
    assert 'id="ip"' not in html and "Telas prontas" in html and cliente.get("/?parte=chamados").status_code == 404


def test_sem_leitura_nenhuma_a_pagina_abre_dizendo_que_esta_lendo(cliente):
    html = _entrar(cliente).get("/?setor=chamados").get_data(as_text=True)
    assert "Lendo o quadro de Garantias" in html and 'data-espera="1"' in html
    assert 'data-url="/?parte=chamados"' in html and "ip-val" not in html


def test_sem_a_copia_do_quadro_o_bloco_diz_o_motivo_e_nao_fica_perguntando_para_sempre(app, cliente):
    _alimentar(app, {"ok": False, "motivo": "O quadro de Garantias ainda não foi lido neste servidor."})
    html = _entrar(cliente).get("/?setor=chamados").get_data(as_text=True)
    assert "O quadro de Garantias ainda não foi lido neste servidor." in html and 'data-espera="0"' in html
    assert "Chamados de garantia abertos" not in html and "Demandas do setor" in html


def test_a_leitura_que_falha_depois_nao_apaga_a_boa_e_a_copia_velha_e_dita(app, cliente):
    _alimentar(app)
    _alimentar(app, {"ok": False, "motivo": "Não respondeu agora (RuntimeError)."})
    html = _entrar(cliente).get("/?setor=chamados").get_data(as_text=True)
    assert "Não respondeu agora (RuntimeError)." in html and "Os números são da leitura anterior do quadro." in html
    assert "Estão abertos <b>5 chamados de garantia</b>" in html
    CH.limpar()
    _alimentar(app, _quadro(velho=True, idade_min=900))
    html = cliente.get("/?setor=chamados").get_data(as_text=True)
    assert "O quadro de Garantias foi lido do Fracttal em 12/12/2026 01:35" in html


def test_cada_link_do_bloco_leva_a_uma_tela_que_existe_no_menu(app, cliente):
    _alimentar(app)
    html = _entrar(cliente).get("/?parte=chamados").get_data(as_text=True)
    links = set(re.findall(r'href="(/t/[^"?#]+)', html))
    assert links == {"/t/chamados/garantias", "/t/comando/caixa-de-entrada"}
    rotas = app.url_map.bind("localhost")
    for caminho in links:
        assert rotas.match(caminho, method="GET")
    assert 'href="/t/chamados/garantias?abrir=/os/chamados/acompanhamento/101"' in html
    assert ponte._endereco_do_os("/os/chamados/acompanhamento/101") == "/os/chamados/acompanhamento/101"
    assert 'href="/t/comando/caixa-de-entrada?dem=setor"' in html


def test_o_css_do_setor_so_usa_tokens_e_o_bloco_nao_tem_emoji(app, cliente):
    from pathlib import Path
    css = (Path(app.static_folder) / "inicio-chamados.css").read_text(encoding="utf-8")
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", css) and "animation" not in css and "transition" not in css
    assert set(re.findall(r"max-width:(\d+)px", css)) <= {"480", "640", "820", "900", "1100", "1180"}
    _alimentar(app)
    html = _entrar(cliente).get("/?parte=chamados").get_data(as_text=True)
    assert not re.search("[\U0001F300-\U0001FAFF☀-➿]", html)


# ── a fonte de verdade: o quadro guardado pela tela, sem Fracttal ────────────────────────
def _linha(i, folio, status=1, criada="2026-12-01T15:00:00", marca="Marca A · Inversor", tipo="Inversor",
           ativo="Inversor 1.1", usina="Usina Um", cliente="Cliente X"):
    return {"id": i, "folio": str(folio), "cliente": cliente, "usina": usina, "ativo": ativo, "tipo": tipo,
            "tipo_tarefa": "Administrativa", "note": f"[CHAMADO] Acompanhamento — {marca}\nAtivo: {ativo}",
            "descricao": f"[{ativo}] - Acompanhamento de chamado", "status_id": status, "data": criada, "data_fim": "",
            "atribuido_a": "Pessoa Teste", "criado_por": "Pessoa Teste", "id_atribuido": None}


@pytest.fixture()
def _clone(app, monkeypatch):
    """Os módulos do clone, com o relógio parado em 12/12/2026 12:00 e as observações de mentira (nada vai à rede)."""
    if ponte.RAIZ_CLONE not in sys.path:
        sys.path.append(ponte.RAIZ_CLONE)
    import chamados_obs_store as obs_store
    from os_web import acomp_web as aw
    from os_web import rotas, rotas_acomp
    monkeypatch.setattr(aw, "agora_brt", lambda: dt.datetime(2026, 12, 12, 12, 0))
    obs = [{"id": "a", "quando": "2026-12-11T10:00:00-03:00", "os": "9001", "ativo": "", "tipo": "obs", "texto": "x",
            "quem": "Pessoa Teste", "email": "", "extra": {}},
           {"id": "b", "quando": "2026-12-02T10:00:00-03:00", "os": "9002", "ativo": "", "tipo": "status", "texto": "x",
            "quem": "Pessoa Teste", "email": "", "extra": {"status": "Aguardando retorno do Supervisor"}},
           {"id": "c", "quando": "2026-12-02T11:00:00-03:00", "os": "9002", "ativo": "", "tipo": "local", "texto": "x",
            "quem": "Pessoa Teste", "email": "", "extra": {"locais": ["NCU"], "por": "tela"}}]
    monkeypatch.setattr(obs_store, "listar", lambda forcar=False: list(obs))
    app.extensions["nexus_dados_sessao"] = object()          # a régua do `conexao.sessao`: o banco "ligado" no teste
    linhas = [_linha(1, 9001), _linha(2, 9002, marca="Marca B · Estrutura Trackers", tipo="Estrutura Trackers",
                                      ativo="Tracker 12", usina="Usina Dois", cliente="Cliente Y"),
              _linha(3, 9003, criada="2026-12-10T15:00:00"), _linha(4, 9004, status=3, criada="2026-11-20T15:00:00")]
    chave = ("acomp", "TODOS")
    with rotas._MEMO_LOCK:
        antes = rotas._MEMO.get(chave)
        rotas._MEMO[chave] = (time.monotonic() - 600, {"linhas": linhas, "tickets": {1: "SR 1", 2: "SR 2", 3: "", 4: "SR 4"},
                                                       "quando": "12/12/2026 11:50", "total": 4})
    yield {"aw": aw, "rotas": rotas, "ra": rotas_acomp, "linhas": linhas, "obs_store": obs_store}
    with rotas._MEMO_LOCK:
        rotas._MEMO.pop(chave, None)
        if antes is not None:
            rotas._MEMO[chave] = antes


def test_a_fonte_remonta_o_quadro_da_tela_pela_funcao_dela_e_nao_guarda_pessoa(app, _clone):
    with app.app_context():
        p = CH._quadro(app)
    aw, os_ = _clone["aw"], _clone["obs_store"]
    q = aw.montar_quadro(_clone["linhas"], {1: "SR 1", 2: "SR 2", 3: "", 4: "SR 4"}, os_.ultima_por_os(),
                         aw.agora_brt(), os_.finalizado_por_os(), obs_lidas=True, status=os_.status_por_os())
    assert p["ok"] and p["n"] == q["n"] == {"chegou": 1, "ticket": 2, "fim": 1} and p["mais_7"] == q["mais_7"]
    assert (p["quando"], p["idade_min"], p["velho"], p["obs_lidas"]) == ("12/12/2026 11:50", 10, False, True)
    por = {c["folio"]: c for c in p["cartoes"]}
    da_tela = {c["folio"]: c for col in q["colunas"].values() for c in col}
    for folio, c in por.items():                       # cada campo guardado é o do cartão da tela
        assert {k: c[k] for k in V.CAMPOS} == {k: da_tela[folio][k] for k in V.CAMPOS}
    # 9001 comentada ontem não acende; 9002 parada desde 02/12 acende, com o status trocado na tela e o local escolhido
    assert (por["9001"]["parada"], por["9002"]["parada"]) == (False, True)
    assert (por["9002"]["status_ch"], por["9002"]["geral"], por["9002"]["grupo"], por["9002"]["tem_local"]) == (
        "Aguardando retorno do Supervisor", "Grid", "tracker", True)
    assert (por["9001"]["marca"], por["9001"]["grupo"], por["9001"]["tem_local"]) == ("Marca A", "inversor", False)
    assert "Pessoa Teste" not in str(p)
    v = V.vista({"lido": True, "lido_em": "", "partes": {"quadro": p, "demandas": _DEM}}, date(2026, 12, 12))
    assert (v["q"]["abertos"], v["q"]["sem"]["n"], v["q"]["supervisor"], v["q"]["trk_sem_local"]) == (3, 1, 1, 0)


def test_sem_copia_guardada_a_fonte_diz_que_nao_leu_e_nao_vai_ao_fracttal(app, _clone):
    with _clone["rotas"]._MEMO_LOCK:
        _clone["rotas"]._MEMO.pop(("acomp", "TODOS"), None)
    with app.app_context():
        p = CH._quadro(app)
    assert p["ok"] is False and "ainda não foi lido neste servidor" in p["motivo"]


def test_as_observacoes_fora_nao_acendem_ninguem_e_a_fonte_diz(app, _clone, monkeypatch):
    def fora(forcar=False):
        raise TimeoutError("banco")
    monkeypatch.setattr(_clone["obs_store"], "listar", fora)
    with app.app_context():
        p = CH._quadro(app)
    assert p["ok"] and p["obs_lidas"] is False and "TimeoutError" in p["erro_obs"]
    assert not any(c["parada"] for c in p["cartoes"]) and p["n"] == {"chegou": 1, "ticket": 2, "fim": 1}


def test_a_copia_velha_do_quadro_e_marcada(app, _clone):
    chave = ("acomp", "TODOS")
    with _clone["rotas"]._MEMO_LOCK:
        t, v = _clone["rotas"]._MEMO[chave]
        _clone["rotas"]._MEMO[chave] = (time.monotonic() - CH.QUADRO_VELHO_S - 60, v)
    with app.app_context():
        assert CH._quadro(app)["velho"] is True


def test_as_demandas_do_setor_chamados(app, monkeypatch):
    from nexus.comando import demandas as DM
    visto = []
    monkeypatch.setattr(DM, "contas_do_setor", lambda sid, hoje=None: visto.append(sid) or {"abertas": 3, "vencem": 1, "vencidas": 0})
    assert CH._demandas(app) == {"abertas": 3, "vencem": 1, "vencidas": 0, "ok": True} and visto == [SID.CHAMADOS]
    monkeypatch.setattr(DM, "contas_do_setor", lambda sid, hoje=None: None)
    assert CH._demandas(app) == {"ok": False, "motivo": "As demandas ainda estão sendo lidas."}


def test_nos_testes_a_copia_nao_le_nada_sozinha(app):
    assert CH.bloco(app)["lido"] is False and CH._C.validade_s == 300
