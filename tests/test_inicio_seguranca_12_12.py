"""O Início do setor Segurança (Levi, 12/12/2026: "já começa a montar o de chamados e o de segurança [...] eu quero que
siga esse mesmo padrão visual"; "Faz o esboço. Monta tudo, deixa pronto. E aí, se eu quiser mudar alguma coisa, eu mudo").

O bloco só aparece para o administrador (o registro ainda não o liberou ao setor); cada número é o da tela dona (APR e
PT, Extintores, EPI e EPC e a Mesa da Segurança) e a parte que não veio diz que não veio, sem virar zero. A página nunca
espera ninguém: lê a cópia, e nos testes nada é lido sozinho. Usinas, clientes e pessoas fictícios; nenhum nome de pessoa
entra no bloco."""
import json
import re

import pytest
from test_campo_visao import _aba, _pt, banco  # noqa: F401  (banco é fixture)
from test_hseq_extintores import LIVRO, _texto, com_cadastro, com_livro  # noqa: F401  (fixtures)

from conftest import SENHA_TESTE
from nexus import inicio as INI
from nexus.auth import setor_telas
from nexus.cadastro import setor_ids as SID
from nexus.campo import visao
from nexus.hseq import extintores as EXT
from nexus.hseq import extintores_historico as HIST
from nexus.inicio import seguranca as SEG
from nexus.inicio import seguranca_vista as SV
from nexus.performance import inicio as IP
from nexus.torres.hseq import TORRE


@pytest.fixture(autouse=True)
def _sem_copia():
    SEG.limpar()
    IP.limpar()
    yield
    SEG.limpar()
    IP.limpar()


def _entrar(cliente, admin=True):
    assert cliente.post("/entrar", data={"senha": SENHA_TESTE}).status_code == 302
    with cliente.session_transaction() as s:
        s["admin"] = admin
    return cliente


def _no_setor(monkeypatch, setor_id, nome="x"):
    monkeypatch.setattr(setor_telas, "acesso", lambda: {"tudo": True, "telas": set(), "erro": "",
                                                        "setor": {"id": setor_id, "nome": nome} if setor_id else None})


# ── as partes da cópia, no formato de `seguranca.FONTES` ──────────────────────────────────────────────────────────────
def _pt_espera(usina, uid, cliente, idade_min, dia, nao=False):
    return {"usina": usina, "usina_id": uid, "cliente": cliente, "idade_min": idade_min, "parada": idade_min > 120,
            "nao": nao, "dia": dia}


def _usina(usina, cliente, qtd, atrasado=0, perto=0, sem_validade=0, sem_atualizacao=0, venceu="", vence="", conferencia=""):
    return {"usina": usina, "cliente": cliente, "qtd": qtd, "atrasado": atrasado, "perto": perto,
            "sem_validade": sem_validade, "sem_atualizacao": sem_atualizacao, "venceu": venceu, "vence": vence,
            "conferencia": conferencia}


def _partes(**troca):
    p = {
        "pts": {"ok": True, "lido": "00:38", "hoje": "2026-12-12", "parada_min": 120, "mediana_min": 95,
                "pedidas": {"2026-11-30": 2, "2026-12-10": 5, "2026-12-11": 3},
                "aguardando": [_pt_espera("Água Boa", 1, "Cliente X", 12 * 1440, "2026-11-30", nao=True),
                               _pt_espera("Água Boa", 1, "Cliente X", 2 * 1440, "2026-12-10"),
                               _pt_espera("Sol Nascente 2", 2, "Cliente Y", 30, "2026-12-11"),
                               _pt_espera("Local do App", None, "", 200, "2026-12-11")]},
        "ext": {"ok": True, "lido": "00:25", "publicado_em": "00:25", "hoje": "2026-12-12",
                "contas": {"total": 1300, "usinas": 3, "sem_atualizacao": 40, "atrasado": 12, "perto": 7,
                           "sem_validade": 3, "em_dia": 1278},
                "usinas": [_usina("Água Boa", "Cliente X", 20, 9, 2, 1, 30, "2026-08-31", "2026-12-31", "2026-10-01"),
                           _usina("Sol Nascente 2", "Cliente Y", 10, 3, 5, 2, 10, "2026-11-30", "2026-12-31"),
                           _usina("Em Dia", "Cliente Y", 5, conferencia="2026-12-01")],
                "vencem": {"2026-12": 7, "2027-01": 4, "2027-03": 11},
                "sem_conferencia": {"ate60": 25, "ate90": 5, "mais90": 4, "nunca": 6},
                "serie": [["2026-12-10", 11, "foto"], ["2026-12-11", None, "lacuna"], ["2026-12-12", 12, "real"]],
                "serie_motivo": "", "aviso": ""},
        "luvas": {"ok": True, "lido": "00:30", "contas": {"usinas": 120, "sem_luvas": 2, "sem_verificacao": 30, "com_luvas": 88},
                  "dias_sem": 7, "nunca": 4, "sem_resposta": False,
                  "sem_luvas": [{"usina": "Água Boa", "cliente": "Cliente X", "desde": "2026-11-20", "ha": 22, "ultima": "2026-12-10"},
                                {"usina": "Sol Nascente 2", "cliente": "Cliente Y", "desde": "2026-12-09", "ha": 3, "ultima": "2026-12-11"}]},
        "mesa": {"ok": True, "lido": "00:38", "erros": {}, "nr_usinas": 2, "dias_sem": 7,
                 "n": {"pts": 3, "vencidos": 12, "nr": 4, "sem_luvas": 2, "perto": 7, "sem_atual": 28, "luvas_semv": 30, "ronda": 1},
                 "clientes": [{"nome": "Cliente X", "total": 14, "pts": 2, "vencidos": 9, "nr": 2, "sem_luvas": 1},
                              {"nome": "Cliente Y", "total": 6, "pts": 0, "vencidos": 3, "nr": 2, "sem_luvas": 1},
                              {"nome": "Sem cliente", "total": 1, "pts": 1, "vencidos": 0, "nr": 0, "sem_luvas": 0},
                              {"nome": "Cliente Z", "total": 0, "pts": 0, "vencidos": 0, "nr": 0, "sem_luvas": 0}],
                 "rondas": [{"usina": "Água Boa", "pedida_em": "2026-12-03T10:00:00-03:00", "feitos": 3, "total": 20}]},
    }
    p.update(troca)
    return p


def _fontes(partes):
    return {k: (lambda app, r=r: r) for k, r in partes.items()}


def _vista(**troca):
    return SV.vista({"lido": True, "lido_em": "12/12 00:40", "partes": _partes(**troca)})


def _bloco(html):
    i = html.index('<section class="ip"')
    return html[i:html.index("</section>", i)]


# ── a vista (pura): só agrupa o que a tela dona leu ───────────────────────────────────────────────────────────────────
def test_as_pts_mostram_todas_as_que_esperam_com_a_idade_e_as_paradas_da_mesa_na_gaveta():
    v = _vista()["pts"]
    assert (v["n"], v["usinas"], v["d1"], v["d7"], v["paradas"], v["com_nao"], v["sem_usina"]) == (4, 3, 2, 1, 3, 1, 1)
    assert v["mais_antiga"] == "12 dias" and v["mediana"] == "1 h" and v["regua_h"] == 2
    assert v["linhas"][0] == {"usina": "Água Boa", "cliente": "Cliente X", "n": 2, "p": 100.0, "velha": "12 dias", "nao": 1,
                              "url": "/t/hseq/apr-pt?usina=%C3%81gua+Boa"}
    assert [(b["r"], b["v"]) for b in v["faixas"]] == [("Até 1 dia", "2"), ("De 1 a 3 dias", "1"), ("De 3 a 7 dias", "0"),
                                                      ("Mais de 7 dias", "1")]
    barras = v["graf"]["barras"]
    assert len(barras) == SV.DIAS_SERIE and barras[-1]["dica"] == "12/12: 0 PTs pedidas, 0 ainda esperam"
    assert barras[-2]["dica"] == "11/12: 3 PTs pedidas, 2 ainda esperam" and barras[-2]["ha"] > 0
    assert [b["dica"] for b in barras if b["dica"].startswith("30/11")] == ["30/11: 2 PTs pedidas, 1 ainda espera"]


def test_os_extintores_sao_a_conta_da_tela_e_o_dia_sem_foto_fica_sem_barra():
    v = _vista()
    e = v["ext"]
    assert (e["n"], e["usinas"], e["total"], e["perto"], e["sem_validade"]) == (12, 2, 1300, 7, 3)
    assert e["linhas"][0]["usina"] == "Água Boa" and e["linhas"][0]["venceu"] == "ago/2026"
    assert e["linhas"][0]["url"] == "/t/hseq/extintores?f=atrasado&cliente=Cliente+X&usina=%C3%81gua+Boa#tabela"
    dicas = [b["dica"] for b in e["graf"]["barras"]]
    assert dicas == ["10/12: 11 vencidos na foto das 06:00", "11/12: sem foto neste dia", "12/12: 12 vencidos na conta de agora"]
    assert e["graf"]["barras"][1]["ht"] == 0 and all(b["ha"] == 0 for b in e["graf"]["barras"])     # nenhuma barra âmbar
    # o que vence: o filtro Perto de vencer da tela e, nas colunas, o mês de agora e os cinco seguintes
    ven = v["ven"]
    assert (ven["n"], ven["usinas"]) == (7, 2) and [c["nome"] for c in ven["cols"]["cols"]] == [
        "dez/26", "jan/27", "fev/27", "mar/27", "abr/27", "mai/27"]
    assert [c["sinal"] for c in ven["cols"]["cols"]][:2] == ["alerta", "neutro"] and ven["cols"]["cols"][2]["a"] == 0
    assert ven["seguinte"] == {"nome": "janeiro", "n": 4} and ven["pico"] == {"nome": "março de 2027", "n": 11}
    assert ven["linhas"][0]["usina"] == "Sol Nascente 2" and ven["linhas"][0]["vence"] == "31/12/2026"
    # sem conferência: o número do filtro Sem atualização da tela; o da Mesa (fora vencidos e perto) vai na frase
    conf = v["conf"]
    assert (conf["n"], conf["usinas"], conf["da_mesa"]) == (40, 2, 28)
    assert [(b["r"], b["v"]) for b in conf["hb"]] == [("De 31 a 60 dias", "25"), ("De 61 a 90 dias", "5"),
                                                    ("Mais de 90 dias", "4"), ("Nunca conferidos", "6")]
    assert conf["linhas"][1]["conferencia"] == "" and conf["linhas"][0]["conferencia"] == "01/10/2026"


def test_por_cliente_e_a_conta_da_mesa_e_as_pendencias_levam_a_tela_dona():
    v = _vista()
    c = v["cli"]
    assert (c["total"], c["clientes"], c["pts"], c["vencidos"], c["nr"], c["sem_luvas"]) == (21, 3, 3, 12, 4, 2)
    assert [x["cliente"] for x in c["linhas"]] == ["Cliente X", "Cliente Y", "Sem cliente"]       # o sem pendência não entra
    assert c["linhas"][0]["url"] == "/t/hseq/mesa?ver=cliente&cliente=Cliente+X" and c["faltou"] == []
    assert c["cols"]["cols"][0]["dica"] == ("Cliente X: 2 PTs paradas · 9 extintores vencidos · 2 não reconhecidos · "
                                           "1 usina sem luvas")
    assert [(k["rot"], k["val"], k["pede"]) for k in v["pend"]] == [
        ("Extintores não reconhecidos", 4, True), ("Nova ronda pedida e não refeita", 1, False),
        ("Usinas com luvas sem verificação", 30, False)]
    assert v["pend"][1]["nota"] == "pedida em 03/12"
    assert [k["url"] for k in v["pend"]] == ["/t/hseq/extintores?f=nao_reconhecido#tabela", "/t/hseq/extintores",
                                            "/t/hseq/epi?modo=tabela&f=sem_verificacao"]
    assert _vista()["luv"]["linhas"][0] == {"usina": "Água Boa", "cliente": "Cliente X", "desde": "20/11", "ha": 22,
                                           "ultima": "10/12", "url": "/t/hseq/epi?modo=tabela&f=sem_luvas&q=%C3%81gua+Boa"}


def test_a_parte_que_nao_veio_diz_que_nao_veio_e_nao_vira_zero(app, cliente):
    mesa = dict(_partes()["mesa"], erros={"epi": "TimeoutError"})
    partes = _partes(ext={"ok": False, "motivo": "Os extintores ainda não chegaram ao banco."}, mesa=mesa)
    v = SV.vista({"lido": True, "lido_em": "12/12 00:40", "partes": partes})
    assert not v["ext"]["ok"] and not v["ven"]["ok"] and not v["conf"]["ok"] and v["pts"]["ok"] and v["luv"]["ok"]
    assert v["cli"]["faltou"] == ["as luvas"] and [k["val"] for k in v["pend"]] == [4, 1, None]
    SEG._C.atualizar(app, _fontes(partes))
    html = _bloco(_entrar(cliente).get("/?setor=seguranca").get_data(as_text=True))
    assert html.count("sem leitura agora") == 3 and html.count("Os extintores ainda não chegaram ao banco.") == 3
    assert 'data-abre="ext"' not in html and 'id="ip-gav-ext"' not in html
    assert '<div class="ip-lbl">Extintores vencidos</div><div class="ip-linha"><span class="ip-sem">sem leitura agora</span>' in html
    assert "extintores vencidos em" not in _texto(html)               # o parecer não fala do que não foi lido
    assert "sem as luvas agora" in html and '<span class="ip-sem">sem leitura</span>' in html
    # a Mesa inteira fora: o painel por cliente e as três pendências ficam sem leitura
    v = SV.vista({"lido": True, "lido_em": "", "partes": _partes(mesa={"ok": False, "motivo": "x"})})
    assert not v["cli"]["ok"] and [k["val"] for k in v["pend"]] == [None, None, None] and v["conf"]["da_mesa"] is None


def test_a_leitura_que_falha_segue_com_a_boa_de_antes_e_o_bloco_diz(app):
    SEG._C.atualizar(app, _fontes(_partes()))
    SEG._C.atualizar(app, _fontes(_partes(luvas={"ok": False, "motivo": "O banco não respondeu."})))
    with app.test_request_context("/"):
        v = SEG.bloco(app)
    assert v["luv"]["ok"] and v["luv"]["n"] == 2 and v["atrasos"] == ["das luvas"]


# ── a página ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_administrador_abre_o_inicio_da_seguranca_pelo_seletor(app, cliente):
    c = _entrar(cliente)
    html = c.get("/?setor=seguranca").get_data(as_text=True)
    assert 'href="/?setor=seguranca" class="ip-on" aria-current="page"' in html       # o seletor do administrador
    assert 'href="/static/inicio-seguranca.css' in html                               # o CSS do setor entra na página
    b = _bloco(html)
    assert 'data-espera="1"' in b and 'data-url="/?parte=seguranca"' in b and "Lendo as telas da Segurança" in b
    SEG._C.atualizar(app, _fontes(_partes()))
    b = _bloco(c.get("/").get_data(as_text=True))                                    # a escolha ficou na sessão
    t = _texto(b)
    assert 'data-espera="0"' in b
    assert t.startswith("Esperam o De acordo 4 PTs , 1 há mais de 7 dias . Há 12 extintores vencidos em 2 usinas e "
                        "2 usinas sem luvas isolantes ; outros 7 extintores vencem em até 30 dias.")
    for rot in ("PTs esperando o De acordo", "Extintores vencidos", "Usinas sem luvas isolantes", "Para agir, por cliente",
                "Vencem em até 30 dias", "Sem conferência há mais de 30 dias"):
        assert f'<div class="ip-lbl">{rot}</div>' in b
    for chave in ("pts", "ext", "luv", "cli", "ven", "conf"):                          # cada painel tem a gaveta dele
        assert f'data-abre="{chave}"' in b and f'id="ip-gav-{chave}" hidden' in b
    for abre in ("Abrir APR e PT →", "Abrir Extintores › Atrasados →", "Abrir EPI e EPC →", "Abrir a Mesa da Segurança →",
                 "Abrir Extintores › Perto de vencer →", "Abrir Extintores › Sem atualização →"):
        assert abre in b
    assert "Pela régua da Mesa (mais de 2 h de espera), 3 estão paradas." in t
    assert "são 28 (o número da Mesa)" in t and "Os 3" not in t and "3 clientes com pendência." in t
    assert b.count("ip-val--pede") == 3                # o âmbar só nos vencidos, nas luvas e nos não reconhecidos
    assert "De onde vêm os números" in b and "Ainda não entram neste Início" in b
    r = c.get("/?parte=seguranca")
    assert r.status_code == 200 and r.headers["X-Nexus-Parte"] == "inicio-seguranca" and "<html" not in r.get_data(as_text=True)


def test_o_setor_seguranca_ve_o_inicio_dele_sem_seletor_e_outro_setor_nao(app, cliente, monkeypatch):
    """Liberado ao time em 12/12/2026 (Levi, depois de ver: "Boa, pode montar e subir todos")."""
    assert [d["parte"] for d in INI.disponiveis(True, None)][:3] == ["comando", "performance", "seguranca"]
    assert [d["parte"] for d in INI.disponiveis(False, SID.SEGURANCA)] == ["seguranca"]
    SEG._C.atualizar(app, _fontes(_partes()))
    _no_setor(monkeypatch, SID.SEGURANCA, "Segurança")
    c = _entrar(cliente, admin=False)
    html = c.get("/").get_data(as_text=True)
    assert 'id="ip"' in html and "inicio-seguranca.css" in html and "ip-setores" not in html      # quem é do setor não escolhe
    assert c.get("/?parte=seguranca").status_code == 200
    _no_setor(monkeypatch, SID.ZELADORIA, "Zeladoria")           # setor sem Início: o de antes, e o da Segurança não abre
    html = c.get("/?setor=seguranca").get_data(as_text=True)
    assert 'id="ip"' not in html and "ip-setores" not in html and "Telas prontas" in html
    assert c.get("/?parte=seguranca").status_code == 404


def test_todo_link_do_bloco_existe_no_menu_da_torre(app, cliente):
    SEG._C.atualizar(app, _fontes(_partes()))
    b = _bloco(_entrar(cliente).get("/?setor=seguranca").get_data(as_text=True))
    links = {h.replace("&amp;", "&") for h in re.findall(r'href="([^"]+)"', b)}
    assert len(links) >= 15 and all(h.startswith("/t/hseq/") for h in links)
    telas = {t.id for t in TORRE.telas}
    rotas = app.url_map.bind("localhost")
    for h in links:
        caminho = h.split("#")[0].split("?")[0]
        assert caminho.rsplit("/", 1)[-1] in telas, h                 # a tela está no menu da torre
        assert rotas.match(caminho)[0].startswith("torre_hseq."), h   # e a rota existe
    assert {h.split("#")[0].split("?")[0].rsplit("/", 1)[-1] for h in links} == {"apr-pt", "extintores", "epi", "mesa"}


# ── as fontes de verdade, contra o banco falso do Campo: o número é o da tela dona ────────────────────────────────────
def _com_casos(banco_):
    """Os casos da Mesa (test_hseq_mesa.py), na hora fixa dos extintores (09/10/2026 10:00): a PT-1 (Altair) espera há
    26 h e a PT-2 há 30 min; o EXT01 da Altair e o do Coração vencidos, o EXT02 da Altair não reconhecido."""
    _aba(banco_, "pt_app_campo", "PT", [dict(_pt("PT-1", 0), **{"Criada em": "2026-10-08T11:00:00.000Z"}),
                                       dict(_pt("PT-2", 0), **{"Criada em": "2026-10-09T12:30:00.000Z"})])
    _aba(banco_, EXT.LIVRO, EXT.ABA, [dict(x, **{"Não reconhecido em": "2026-10-05" if x["Código"] == "ALT100-INFC1-PPCI-EXT02"
                                                 else None}) for x in LIVRO])
    visao.limpar()


def test_as_fontes_de_verdade_dao_os_numeros_das_telas_donas(app, com_cadastro, cliente, tmp_path):
    _com_casos(com_cadastro)
    # a foto diária: em 07/10 só o EXT01 da Altair estava vencido; 08/10 ficou sem foto
    foto = tmp_path / "foto.json"
    foto.write_text(json.dumps({
        HIST.ABA: [{"data_id": 20261007, "tipo": "completa", "usina_id": 1, "codigo": "ALT100-INFC1-PPCI-EXT01",
                    "situacao": "atrasado", "venceu": "recarga", "sem_atualizacao": "nao"}],
        HIST.ABA_DIA: [{"data_id": 20261007}]}), encoding="utf-8")
    app.config["NEXUS_HSEQ_EXTINTORES_HISTORICO_ARQUIVO"] = str(foto)
    SEG._C.atualizar(app)                                   # as fontes de verdade (`SEG.FONTES`)
    partes = SEG._C.ler(app)["partes"]
    assert all(partes[k]["ok"] for k in ("pts", "ext", "luvas", "mesa")), partes
    c = _entrar(cliente)
    with app.test_request_context("/"):
        from nexus.torres.hseq import _cartoes, _pendencias
        L = _pendencias({})["listas"]
        mesa = {x["nome"]: x["total"] for x in _cartoes(L, "cliente")}
    v = SV.vista(SEG._C.ler(app))
    # as PTs: as duas que esperam (a APR e PT) e a parada da Mesa
    assert (v["pts"]["n"], v["pts"]["paradas"], v["pts"]["d1"], v["pts"]["mais_antiga"]) == (2, len(L["pts"]), 1, "26 h")
    assert v["pts"]["graf"]["barras"][-1]["dica"] == "09/10: 1 PT pedida, 1 ainda espera"
    # os extintores: a faixa de números da tela, com o não reconhecido fora
    assert partes["ext"]["contas"] == EXT.contar(_todos_da_tela(app))
    assert v["ext"]["n"] == len(L["vencidos"]) == 2 and v["ven"]["n"] == len(L["perto"])
    assert partes["ext"]["serie"] == [["2026-10-07", 1, "foto"], ["2026-10-08", None, "lacuna"], ["2026-10-09", 2, "real"]]
    assert partes["mesa"]["n"] == {k: len(x) for k, x in L.items()} and partes["mesa"]["n"]["nr"] == 1
    # por cliente: os cartões da Mesa (Thopen com a PT, um vencido e o não reconhecido; Outro Cliente com um vencido)
    assert {x["cliente"]: x["total"] for x in v["cli"]["linhas"]} == {k: n for k, n in mesa.items() if n} == {
        "Thopen": 3, "Outro Cliente": 1}
    assert v["luv"]["n"] == len(L["sem_luvas"]) and v["pend"][2]["val"] == len(L["luvas_semv"])
    # a página: nenhum nome de pessoa no bloco, e cada link abre a tela dona
    b = _bloco(c.get("/?setor=seguranca").get_data(as_text=True))
    for nome in ("Supervisora Campo", "Coordenador Campo", "Técnico Alfa", "Eletricista Beta", "Técnico Gama"):
        assert nome not in b
    for h in sorted({h.replace("&amp;", "&") for h in re.findall(r'href="([^"]+)"', b)}):
        assert c.get(h).status_code == 200, h


def _todos_da_tela(app):
    """Os extintores como a tela Extintores os conta (com as decisões da Segurança, os não reconhecidos fora)."""
    from nexus.hseq import decisoes as DEC
    with app.app_context():
        d = EXT.extintores().dados
        return DEC.separar(d["extintores"], d["nao_reconhecidos"], DEC.ler(app.config))[0]


def test_sem_a_foto_diaria_o_painel_dos_vencidos_segue_com_o_numero_e_diz(app, com_cadastro, cliente):
    _com_casos(com_cadastro)
    SEG._C.atualizar(app)
    ext = SEG._C.ler(app)["partes"]["ext"]
    assert ext["ok"] and ext["serie"] is None and ext["serie_motivo"] == "A foto diária dos extintores ainda não tem dias gravados."
    b = _bloco(_entrar(cliente).get("/?setor=seguranca").get_data(as_text=True))
    assert "A foto diária dos extintores ainda não tem dias gravados." in b and 'data-abre="ext"' in b


def test_o_modulo_cumpre_o_contrato_do_registro():
    assert (SEG.NOME, SEG.TEMPLATE, SEG.CSS) == ("Segurança", "_inicio_seguranca.html", "inicio-seguranca.css")
    assert list(SEG.FONTES) == ["pts", "ext", "luvas", "mesa"] and SEG._C.nome == "seguranca"
