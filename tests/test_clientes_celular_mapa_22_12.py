"""Modo cliente, 22/12/2026 (a 5ª leva): os chamados que não somem da conta, a faixa de números enxuta, o mapa com uma
bolinha por usina (como o do COS) e a visão de celular, com o botão "Visualizar como celular" do administrador.

Levi: "E chamados de equipamentos é 0 mesmo? Eu acho difícil. Tá puxando o chamado certinho? [...] Chamados é muito
importante"; "as bolinhas, coloca ali que nem tá no mapa do COS"; "essa parte de concluída, eu não vejo necessidade de
aparecer"; "Quero uma visão de celular também, tem que ser responsivo".

Banco falso do test_campo_responsaveis (Thopen = cliente 1: Altair e Brodowski 1; Outro Cliente: Coração 1). Nomes e
números de mentira: o repositório é público."""
import json
import re
import shutil
import subprocess
from datetime import timedelta
from pathlib import Path

import pytest
from test_campo_responsaveis import _chamado, manut, tela  # noqa: F401  (fixtures)
from test_campo_visao import HOJE, _aba, banco  # noqa: F401
from test_campo_visao_cliente_0511 import cliente_tela  # noqa: F401
from test_clientes_chamados_os_16_12 import _linha, quadro  # noqa: F401
from test_clientes_nove_pedidos_22_12 import _html, entrar  # noqa: F401

from nexus.campo import chamados_do_cliente as CDC
from nexus.campo import mapa_responsaveis as MR

RAIZ = Path(__file__).resolve().parent.parent
ESTATICO = RAIZ / "nexus" / "static"
tem_node = pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")


def _numeros(html):
    return html.split('class="vc-numeros', 1)[1].split('<section class="vc-q"', 1)[0]


def _sem_quadro(quadro):
    with quadro._MEMO_LOCK:
        quadro._MEMO.pop(("acomp", "TODOS"), None)


# ── os chamados ─────────────────────────────────────────────────────────────────────────────────────────────────────
class _Nomes:
    """O cadastro que não conhece o nome curto do cartão ("Usina 100" do Fracttal × "Altair" do cadastro)."""
    def usina(self, nome, fracttal=None):
        return None, None


def test_o_chamado_liga_a_usina_pelo_numero_da_os_antes_do_nome():
    """Medido em 22/12/2026 com os chamados de verdade: sem o catálogo de ativos na memória, só 88 dos 160 da Thopen e
    nenhum dos 76 da Athon ligavam pelo nome, e o Comando contava a menos sem dizer nada."""
    cartoes = [{"folio": "9101", "cliente": "Thopen", "usina": "Altair 100", "code": "X"},
               {"folio": "9102", "cliente": "Outro", "usina": "Coração 100", "code": "Y"},
               {"folio": "9103", "cliente": "Thopen", "usina": "Nova", "code": "Z"}]
    meus, sem_usina = CDC.do_cliente(cartoes, {1}, _Nomes(), None, {"9101": 1, "9102": 3})
    assert [(c["folio"], c["uid"]) for c in meus] == [("9101", 1)] and sem_usina == 1


def test_sem_o_catalogo_de_ativos_o_comando_conta_o_mesmo(cliente_tela, entrar, quadro, tela, monkeypatch):  # noqa: F811
    monkeypatch.setattr(CDC, "_catalogo", lambda: None)
    quadro._MEMO[("acomp", "TODOS")][1]["linhas"][0]["usina"] = "Usina 100"           # o nome curto que o cadastro não tem
    _aba(tela, "nexus_chamados", "fato_chamado", [_chamado(9101, 1, "aberto", 11), _chamado(9102, 3, "aberto", 11)])
    c = entrar()
    assert "<b>1</b> em andamento" in _numeros(_html(c, "/t/campo/cliente"))
    html = _html(c, "/t/campo/chamados")
    assert "OS 9101" in html and "<td>Altair</td>" in html.replace(' data-rot="Usina"', "") and "9102" not in html


def test_sem_a_copia_do_quadro_os_chamados_vem_do_banco(cliente_tela, entrar, quadro):  # noqa: F811
    """O servidor que acabou de subir pode não ter a cópia do quadro das Garantias: o banco tem os mesmos chamados,
    publicados de hora em hora, e a tela conta por ele em vez de ficar sem leitura."""
    _sem_quadro(quadro)
    c = entrar()
    html = _html(c, "/t/campo/cliente")
    assert "<b>1</b> em andamento" in _numeros(html)                      # a 16034, da Altair; a 15000 já fechou
    det = html.split('id="vc-det-1"', 1)[1].split("</section>", 1)[0]
    assert "/t/campo/chamados?os=16034" in det and "Tracker 1" in det
    html = _html(c, "/t/campo/chamados")
    assert "OS 16034" in html and "OS 15000" in html and 'data-aba="fim"' in html
    assert "16050" not in html and "16060" not in html and "Coração" not in html    # de outro cliente, e sem usina
    assert "Abertura do chamado." in html.split('id="cli-ch-16034"', 1)[1].split("</tr>", 1)[0]
    assert "Parte dos comentários antigos não carregou agora." in html


def test_sem_o_quadro_e_sem_o_banco_a_tela_diz_sem_leitura_e_nunca_zero(cliente_tela, entrar, quadro, tela):  # noqa: F811
    _sem_quadro(quadro)
    _aba(tela, "nexus_chamados", "fato_chamado", [])
    c = entrar()
    html = _html(c, "/t/campo/cliente")
    assert "Não consegui ler os chamados de equipamento" in html and "em andamento</p>" not in _numeros(html)
    assert "Os chamados não carregaram agora" in _html(c, "/t/campo/chamados")


def test_o_status_trocado_na_tela_vale_por_cima_do_publicado(cliente_tela, app, quadro, tela, monkeypatch):  # noqa: F811
    import chamados_obs_store as obs_store
    _sem_quadro(quadro)
    monkeypatch.setattr(obs_store, "listar", lambda forcar=False: [
        {"id": "s", "quando": f"{HOJE - timedelta(days=1)}T10:00:00-03:00", "os": "16034", "ativo": "", "tipo": "status",
         "texto": "", "quem": "Pessoa Teste", "email": "", "extra": {"status": "Aguardando retorno do Fabricante"}}])
    with app.test_request_context():
        d = CDC.ler(app)
    c = {x["folio"]: x for x in d["cartoes"]}
    assert (c["16034"]["status_ch"], c["16034"]["geral"], c["16034"]["col"]) == (
        "Aguardando retorno do Fabricante", "Fabricante", "chegou")
    assert (c["15000"]["col"], c["15000"]["status_ch"]) == ("fim", "Concluído") and c["16040"]["col"] == "fim"
    assert CDC.numeros([dict(x) for x in d["cartoes"]])["fabricante"] == 1


# ── a faixa de números do Comando ───────────────────────────────────────────────────────────────────────────────────
def test_a_faixa_do_comando_so_traz_o_que_esta_em_aberto(cliente_tela, entrar, quadro):  # noqa: F811
    n = _numeros(_html(entrar(), "/t/campo/cliente"))
    assert "<b>1</b> por concluir" in n and "conclu" not in n.replace("por concluir", "")
    assert "nenhum em andamento" not in n and "no Gerencial" not in n
    # uma nota só em cada número
    for quadro_ in re.findall(r'<section class="vc-num".*?</section>', n, re.S):
        assert len(re.findall(r'class="vc-num-d"', quadro_)) <= 1, quadro_


# ── o mapa: uma bolinha por usina, como o do COS ────────────────────────────────────────────────────────────────────
NODE_MAPA = """
const m = require(process.argv[1]), e = JSON.parse(process.argv[2]);
m.afastar(e.pts, e.zoom);
const n = m.nomes(e.pts, e.W, e.H, {zoom: e.zoom, sel: e.sel, largura: p => p.n.length * 6.4 + 14, ocupado: e.ocupado || []});
console.log(JSON.stringify({pts: e.pts, nomes: n}));
"""


def _mapa(pts, zoom=1, W=1000, H=500, **k):
    e = {"pts": [dict({"id": i + 1, "n": f"Usina {i + 1}", "tom": "ok"}, **p) for i, p in enumerate(pts)], "zoom": zoom,
         "W": W, "H": H, "sel": None, **k}
    r = subprocess.run(["node", "-e", NODE_MAPA, str(ESTATICO / "cliente-mapa.js"), json.dumps(e)], capture_output=True,
                       text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout)


def _colidem(a, b):
    return a["x"] < b["x"] + b["w"] and a["x"] + a["w"] > b["x"] and a["y"] < b["y"] + b["h"] and a["y"] + a["h"] > b["y"]


@tem_node
def test_as_usinas_do_mesmo_lugar_se_abrem_e_nenhuma_cobre_a_outra():
    """Levi: "as bolinhas, coloca ali que nem tá no mapa do COS [...] avisando onde está cada usina". Vinte no mesmo lugar e
    trinta perto: cinquenta bolinhas, cada uma inteira, e nenhuma longe demais do lugar dela."""
    pts = [{"sx": 500, "sy": 250} for _ in range(20)] + [{"sx": 500 + 7 * (i % 6), "sy": 262 + 6 * (i // 6),
                                                         "tom": "critico" if i % 5 == 0 else "alerta"} for i in range(30)]
    d = _mapa(pts)["pts"]
    for i, a in enumerate(d):
        for b in d[i + 1:]:
            assert ((a["dx"] - b["dx"]) ** 2 + (a["dy"] - b["dy"]) ** 2) ** .5 >= a["rr"] + b["rr"] + 1, (a["n"], b["n"])
        assert ((a["dx"] - a["sx"]) ** 2 + (a["dy"] - a["sy"]) ** 2) ** .5 < 130


@tem_node
def test_a_usina_sozinha_fica_no_lugar_dela():
    a, b = _mapa([{"sx": 200, "sy": 100}, {"sx": 700, "sy": 400}])["pts"]
    assert (a["dx"], a["dy"], b["dx"], b["dy"]) == (200, 100, 700, 400)


@tem_node
def test_o_nome_da_usina_parada_aparece_sempre_e_nao_cobre_ninguem():
    pts = [{"sx": 300 + 23 * (i % 12), "sy": 150 + 26 * (i // 12), "tom": "critico" if i % 6 == 0 else "ok"} for i in range(60)]
    zoom = {"x": 950, "y": 0, "w": 50, "h": 130}
    r = _mapa(pts, ocupado=[zoom])
    nomes = {n["id"]: n for n in r["nomes"]}
    assert {p["id"] for p in r["pts"] if p["tom"] == "critico"} <= set(nomes)
    lst = list(nomes.values())
    for i, a in enumerate(lst):
        assert a["x"] >= 0 and a["y"] >= 0 and a["x"] + a["w"] <= 1000 and a["y"] + a["h"] <= 500 and not _colidem(a, zoom)
        assert not any(_colidem(a, b) for b in lst[i + 1:])
        for p in r["pts"]:
            assert not _colidem(a, {"x": p["dx"] - p["rr"], "y": p["dy"] - p["rr"], "w": 2 * p["rr"], "h": 2 * p["rr"]})


@tem_node
def test_com_poucas_usinas_todos_os_nomes_aparecem_e_com_muitas_os_das_que_geram_esperam_o_zoom():
    poucas = [{"sx": 100 + 150 * i, "sy": 200} for i in range(5)]
    assert len(_mapa(poucas)["nomes"]) == 5
    muitas = [{"sx": 60 + 90 * (i % 10), "sy": 60 + 90 * (i // 10)} for i in range(40)]
    assert _mapa(muitas)["nomes"] == [] and len(_mapa(muitas, zoom=4)["nomes"]) > 20
    assert [n["id"] for n in _mapa(muitas, sel=7)["nomes"]] == [7]         # a escolhida, sempre


def test_a_legenda_usa_as_mesmas_bolinhas_do_mapa(cliente_tela, entrar, monkeypatch):  # noqa: F811
    """Desde 23/12/2026 o mapa mora no Início do cliente, e a legenda é a lista das situações."""
    monkeypatch.setattr(MR, "coordenadas", lambda: ({"1": (-20.4321, -49.8765, "SP")}, ""))
    d = entrar().get("/t/campo/cliente/inicio").get_json()
    assert {p["tom"] for p in d["pontos"]} <= {g["tom"] for g in d["grupos"]} and d["grupos"][0]["tom"] == "critico"
    js, css = (ESTATICO / "cliente-inicio.js").read_text(encoding="utf-8"), (ESTATICO / "cliente-inicio.css").read_text(encoding="utf-8")
    assert '"cli-pt cli-pt--" + g.tom' in js
    assert all(f".cli-pt--{t}{{" in css for t in ("critico", "alerta", "semcom", "ok"))
    # os módulos do desenho anterior ("está meio estranho") saíram de todo lado, com os tokens deles
    for rel in ("cliente-mapa.js", "campo.css", "nexus.css", "cliente-inicio.css"):
        t = (ESTATICO / rel).read_text(encoding="utf-8")
        assert "cli-mod" not in t and "cli-mesa" not in t and "cli-modulo" not in t, rel


# ── o celular ───────────────────────────────────────────────────────────────────────────────────────────────────────
# as Rondas saíram daqui em 29/12/2026: são o Dashboard do Mural, e o cartão no celular é o das Rondas da Grid (.rd-t)
TABELAS = {"/t/campo/cliente": ["cli-cmd-tb"], "/t/campo/chamados": ["cli-ch-tb"]}


def test_as_tabelas_do_cliente_viram_cartoes_no_celular(cliente_tela, entrar, quadro):  # noqa: F811
    """Medido em 22/12/2026 a 390 px: as tabelas tinham de 640 a 1.095 px, e nas Ocorrências a usina ficava fora da vista."""
    c = entrar()
    for url, classes in TABELAS.items():
        html = _html(c, url)
        assert "cliente-celular.js" in html, url
        for k in classes:
            assert re.search(rf'<table class="cli-cartoes[^"]*\b{k}\b', html), (url, k)
    # toda tabela das telas do cliente, também as que só aparecem com dado (extintores, almoxarifado, ocorrências)
    for p in (*(RAIZ / "nexus").rglob("*_cliente.html"), RAIZ / "nexus/torres/campo/templates/campo/cliente.html"):
        t = p.read_text(encoding="utf-8")
        assert t.count("<table") == t.count('<table class="cli-cartoes') + t.count('<table class="rd-t '), p.name


NODE_CELULAR = r"""
globalThis.window = globalThis;
globalThis.document = {querySelectorAll: () => []};
const m = require(process.argv[1]);
class C { constructor(t, cs) { this.textContent = t; this.colSpan = cs || 1; this.a = {}; } setAttribute(k, v) { this.a[k] = v; } }
const linha = cs => ({cells: cs});
const tab = {tHead: {rows: [linha([new C("Usina"), new C(" Status "), new C("OS")])]},
             tBodies: [{rows: [linha([new C("a"), new C(" — "), new C("0")]), linha([new C("histórico", 3)])]}], classList: {add(c) { this.c = c; }}};
m.rotular(tab);
const itens = Array.from({length: 70}, () => ({a: {}, setAttribute(k) { this.a[k] = 1; }, removeAttribute(k) { delete this.a[k]; }}));
const botao = {hidden: true, textContent: "", ls: [], addEventListener(t, f) { this.ls.push(f); }};
const p = m.partes(botao, () => itens), foto = () => [itens.filter(i => !("data-alem" in i.a)).length, botao.hidden, botao.textContent];
const fotos = [foto()]; p.aplicar(); fotos.push(foto()); botao.ls[0](); fotos.push(foto()); botao.ls[0](); fotos.push(foto());
p.aplicar(true); fotos.push(foto()); p.ate(itens[65]); fotos.push(foto());
console.log(JSON.stringify({rotulos: tab.tBodies[0].rows.map(r => r.cells.map(c => c.a["data-rot"] ?? null)), classe: tab.classList.c,
  vazios: tab.tBodies[0].rows.map(r => r.cells.map(c => "data-vazio" in c.a)), fotos}));
"""


@tem_node
def test_cada_campo_do_cartao_leva_o_nome_da_coluna_e_a_lista_longa_abre_em_partes():
    r = subprocess.run(["node", "-e", NODE_CELULAR, str(ESTATICO / "cliente-celular.js")], capture_output=True, text=True,
                       encoding="utf-8", timeout=30)
    assert r.returncode == 0, r.stderr[-800:]
    d = json.loads(r.stdout)
    assert d["rotulos"] == [["Usina", "Status", "OS"], [None]] and d["classe"] == "cli-cartoes--ok"
    assert d["vazios"] == [[False, True, False], [False]]                 # o traço não ocupa lugar no cartão; o zero sim
    assert d["fotos"][1:] == [[30, False, "Mostrar mais 30 de 40"], [60, False, "Mostrar mais 10"], [70, True, "Mostrar mais 10"],
                              [30, False, "Mostrar mais 30 de 40"], [70, True, "Mostrar mais 30 de 40"]]


def test_so_o_administrador_no_modo_cliente_tem_o_visualizar_como_celular(cliente_tela, entrar, logado):  # noqa: F811
    c = entrar()
    html = _html(c, "/t/campo/cliente")
    menu = html.split('<nav class="menu"', 1)[1].split("</nav>", 1)[0]
    assert "Visualizar como celular" in menu and "data-ver-celular" in menu and "ver-celular.js" in html
    with c.session_transaction() as s:                                    # o cliente de verdade
        s.clear()
        s.update({"logado": True, "via": "cliente", "cliente_id": 1, "nome": "Cliente Teste", "email": "c@exemplo.test"})
    html = c.get("/t/campo/cliente", follow_redirects=True).get_data(as_text=True)
    assert "Visualizar como celular" not in html and "ver-celular.js" not in html


def test_a_pagina_so_fica_na_moldura_do_celular_aberta_pelo_proprio_nexus(cliente_tela, entrar):  # noqa: F811
    """O Nexus nunca fica dentro de moldura (toma a janela). A do celular é a exceção: o nome dela e a mesma origem; a de
    outro site com esse nome não abre, porque a leitura da origem de fora dá erro."""
    cabeca = _html(entrar(), "/t/campo/cliente").split("</head>", 1)[0]
    assert "window.top.location.href = location.href" in cabeca
    assert 'window.name === "nexus-celular"' in cabeca and "window.parent.location.origin === location.origin" in cabeca
    assert cabeca.index('window.name === "nexus-celular"') < cabeca.index("window.top.location.href = location.href")


def test_a_os_que_nao_carregou_nao_vira_os_que_nao_existe(cliente_tela, entrar, monkeypatch):  # noqa: F811
    """Sem o Fracttal e sem o retrato no banco (a OS da ronda de outubro), a página dizia "Não achamos esta OS"."""
    from nexus.campo import os_completa as OC
    from nexus.campo import os_do_cliente as OSC
    monkeypatch.setattr(OSC, "os_do_cliente", lambda *a, **k: None)

    def cai(*a, **k):
        raise RuntimeError("sem o Fracttal")
    monkeypatch.setattr(OC, "ler", cai)
    r = entrar().get("/t/campo/cliente/os/15829")
    html = r.get_data(as_text=True)
    assert r.status_code == 404 and "não carregou agora" in html and "Não achamos esta OS" not in html

    def de_outro(*a, **k):
        raise OC.OSDeOutro()
    from nexus.campo import fracttal
    monkeypatch.setattr(fracttal, "configurado", lambda: True)
    monkeypatch.setattr(OC, "ler", de_outro)
    html = entrar().get("/t/campo/cliente/os/15829").get_data(as_text=True)
    assert "Não achamos esta OS" in html and "não carregou agora" not in html
