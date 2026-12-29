"""Modo cliente, 23/12/2026: o Início do cliente, com o mapa na janela toda, quem é o cliente e as telas em cartões suspensos.

Levi: "eu quero que abra com a visão do mapa que tem comando [...] quando estiver carregando, aparece o logo da grid. E aí
vai carregar esse mapa. E sabe esses botões laterais? [...] Ele vai aparecer como cartões suspensos [...] assim que a pessoa
clica [...] a barra lateral, ela se forma"; "tudo assim que tá contando ali tem que aparecer no mapa. E aí só tem que
aparecer as que estão em operação [...] De acordo com o registro mestre".

Banco falso do test_campo_visao (Thopen = cliente 1: Altair e Brodowski 1; Outro Cliente = 2: Coração 1). Nomes e números
de mentira: o repositório é público."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from test_campo_responsaveis import manut, tela  # noqa: F401  (fixtures)
from test_campo_visao import banco  # noqa: F401
from test_campo_visao_cliente_0511 import _tr, cliente_tela  # noqa: F401
from test_clientes_chamados_os_16_12 import quadro  # noqa: F401
from test_clientes_nove_pedidos_22_12 import TODAS, _html, _menu, entrar  # noqa: F401
from test_cos_normalizacoes import AGORA, _n, _resp, _servir, ligada  # noqa: F401
from test_hseq_extintores import com_cadastro, com_livro  # noqa: F401
from test_pcm_almoxarifado import almox  # noqa: F401

from nexus.campo import inicio_cliente as IC
from nexus.campo import mapa_responsaveis as MR
from nexus.campo import visao_cliente as VC

RAIZ = Path(__file__).resolve().parent.parent
ESTATICO = RAIZ / "nexus" / "static"
DADOS = "/t/campo/cliente/inicio"
tem_node = pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")


@pytest.fixture
def cadastro(app):
    """A cópia do Início › Usinas (MWp, inversores, trackers), com números de mentira; a 3 é de outro cliente."""
    from nexus.inicio import usinas as IU
    us = [{"id": 1, "n": "Altair", "cl": "Thopen", "uf": "SP", "mw": 6.9, "inv": 40, "trc": 70, "mod": 1000},
          {"id": 2, "n": "Brodowski 1", "cl": "Thopen", "uf": "SP", "mw": 3.1, "inv": 10, "trc": None, "mod": None},
          {"id": 3, "n": "Coração 1", "cl": "Outro Cliente", "uf": "SC", "mw": 99.0, "inv": 999, "trc": 999, "mod": 999}]
    IU.limpar()
    IU._C.atualizar(app, {"cadastro": lambda a: {"ok": True, "usinas": us},
                          "fracttal": lambda a: {"ok": True, "por_usina": {1: {"trf": 72, "est": []}}},
                          "acessos": lambda a: {"ok": False, "motivo": "sem"}})
    yield us
    IU.limpar()


@pytest.fixture
def no_mapa(monkeypatch):
    monkeypatch.setattr(MR, "coordenadas", lambda: ({"1": (-20.4321, -49.8765, "SP"), "2": (-20.98765, -47.6543, "SP"),
                                                     "3": (-26.1, -52.3, "SC")}, ""))


def _dados(c):
    r = c.get(DADOS)
    assert r.status_code == 200, r.status_code
    assert r.headers["Cache-Control"] == "private, no-store"
    return r.get_json()


# ── a página: abre no Início, sem esperar fonte nenhuma ─────────────────────────────────────────────────────────────
def test_o_cliente_abre_no_inicio_com_um_cartao_por_tela(cliente_tela, entrar, monkeypatch):  # noqa: F811
    monkeypatch.setattr(IC, "montar", lambda *a, **k: pytest.fail("a página não espera as fontes: o logo cobre a espera"))
    html = _html(entrar(), "/")
    menu = re.findall(r'cli-menu-item" href="([^"]+)".*?<span>([^<]+)</span>', _menu(html), re.S)
    assert menu[0] == ("/", "Início") and menu[1] == ("/t/campo/cliente", "Minhas usinas") and len(menu) == 8
    assert re.search(r'href="/" aria-current="page" title="Início"', _menu(html))
    cartoes = re.findall(r'<a class="ini-it" href="([^"]+)".*?<b class="ini-n">([^<]+)</b>', html, re.S)
    assert cartoes == menu[1:]                                           # os mesmos, na mesma ordem da barra lateral
    assert re.search(r'<p class="ini-oi">(Bom dia|Boa tarde|Boa noite),</p>\s*<h1[^>]*>Thopen</h1>', html)
    assert f'data-dados="{DADOS}"' in html and "cliente-inicio.js" in html and "Coração" not in html


def test_o_inicio_vale_para_o_proprio_cliente_e_a_grid_segue_no_dela(cliente_tela, entrar, logado):  # noqa: F811
    c = entrar()
    with c.session_transaction() as s:
        s.pop("modo_cliente")
    assert "ini-it" not in _html(c, "/") and c.get(DADOS).status_code == 403
    with c.session_transaction() as s:
        s.clear()
        s.update({"logado": True, "via": "cliente", "cliente_id": 1, "usuario": {"nome": "Thopen", "email": "c@exemplo.test"}})
    r = c.get("/")
    if r.status_code == 200:                                             # a conta do cliente existe só no teste de acesso
        assert "ini-it" in r.get_data(as_text=True)


def test_sem_o_comando_liberado_o_inicio_segue_levando_a_1a_tela(cliente_tela, entrar):  # noqa: F811
    """O mapa é o status das usinas, que é do Comando: sem ele, nada do Início."""
    c = entrar(["campo/rondas", "pcm/quadro"])
    r = c.get("/")
    assert r.status_code == 302 and r.headers["Location"].endswith("/t/campo/rondas")
    assert c.get(DADOS).status_code == 403
    assert ">Início</span>" not in _menu(_html(c, "/t/campo/rondas"))


def test_so_le_e_so_no_endereco_dela(cliente_tela, entrar):  # noqa: F811
    c = entrar()
    assert c.post(DADOS).status_code in (403, 405) and c.post("/").status_code in (403, 405)
    assert c.get(DADOS + "/x").status_code in (403, 404)


# ── os números ──────────────────────────────────────────────────────────────────────────────────────────────────────
def test_toda_usina_contada_esta_no_mapa_e_diz_a_situacao(cliente_tela, entrar, cadastro, no_mapa):  # noqa: F811
    """Levi, com a foto da Apolo: "Disse que tem 2 gerando, uma parada, uma com perda [...] está mostrando a localização de
    2 [...] Tudo assim que tá contando ali tem que aparecer no mapa"."""
    r = entrar().get(DADOS)
    d, cru = r.get_json(), r.get_data(as_text=True)
    assert d["fatos"][0] == ["2", "usinas em operação"]
    assert [(g["id"], g["n"], g["rot"], g["us"]) for g in d["grupos"]] == [
        ("parada", 1, "parada", [[1, "Altair"]]), ("gerando", 1, "gerando", [[2, "Brodowski 1"]])]
    assert sorted(p["id"] for p in d["pontos"]) == [1, 2] and d["fora"] == []
    assert {p["id"]: (p["g"], p["tom"], p["st"]) for p in d["pontos"]} == {
        1: ("parada", "critico", "Parada"), 2: ("gerando", "ok", "Gerando")}
    assert "Coração" not in cru and "49.8" not in cru and "20.9" not in cru and "47.6" not in cru      # nunca a coordenada


def test_cada_situacao_tem_o_seu_desenho_e_a_sem_leitura_nunca_e_parada(cliente_tela, entrar, cadastro, no_mapa,  # noqa: F811
                                                                       monkeypatch):
    """Levi, da Ibipeba: "essa parada é parada mesmo? [...] essa usina ainda não foi nem iniciada": sem leitura é "sem
    leitura". E "sem comunicação" não se confunde com quem gera com perda, que também é amarelo."""
    monkeypatch.setattr(VC, "ler_tempo_real", lambda cfg: {
        "usinas": [_tr("Altair", "sem_comm")], "cache_ts": "14:20:00", "idade_s": 30, "erro": ""})
    d = _dados(entrar())
    assert [(g["id"], g["tom"], g["rot"]) for g in d["grupos"]] == [
        ("sem_com", "semcom", "sem comunicação"), ("sem_leitura", "neutro", "sem leitura")]
    assert d["ts"] == "14:20" and "parada" not in json.dumps(d["pontos"], ensure_ascii=False).lower()
    # a perda forte do tempo real é vermelha lá; aqui o losango vermelho é só da parada
    assert IC.SITUACOES["perda"][0] == "alerta" and IC.SITUACOES["parada"][0] == "critico"


def test_sem_o_tempo_real_a_tela_avisa_e_ninguem_vira_parada(cliente_tela, entrar, cadastro, no_mapa, monkeypatch):  # noqa: F811
    monkeypatch.setattr(VC, "ler_tempo_real", lambda cfg: {"usinas": [], "cache_ts": "", "idade_s": None, "erro": "fora: http://x"})
    d = _dados(entrar())
    assert [(g["id"], g["n"]) for g in d["grupos"]] == [("sem_leitura", 2)] and d["ts"] == ""
    assert d["aviso"] == "O status das usinas não carregou agora." and "http" not in json.dumps(d)


def test_os_fatos_somam_so_as_usinas_dele_e_dizem_quando_falta(cliente_tela, entrar, cadastro, no_mapa):  # noqa: F811
    d = _dados(entrar())
    assert d["fatos"] == [["2", "usinas em operação"], ["10,0", "MWp instalados"], ["50", "inversores"], ["72", "trackers"],
                          ["1.000", "módulos, em 1 usina"], ["1", "estado"]]
    assert {p["id"]: p["det"] for p in d["pontos"]} == {1: "6,9 MWp · 40 inversores", 2: "3,1 MWp · 10 inversores"}


def test_sem_a_copia_do_cadastro_os_fatos_esperam_e_nada_vira_zero(cliente_tela, entrar, no_mapa):  # noqa: F811
    from nexus.inicio import usinas as IU
    IU.limpar()
    d = _dados(entrar())
    assert d["fatos"] == [["2", "usinas em operação"]] and d["espera"] is True


def test_a_usina_sem_posicao_conta_e_e_dita_pelo_nome(cliente_tela, entrar, cadastro, monkeypatch):  # noqa: F811
    monkeypatch.setattr(MR, "coordenadas", lambda: ({"1": (-20.4321, -49.8765, "SP"), "2": (-4.9, -39.1, "SP")}, ""))
    d = _dados(entrar())
    assert [p["id"] for p in d["pontos"]] == [1] and d["fora"] == ["Brodowski 1"] and sum(g["n"] for g in d["grupos"]) == 2


# ── os cartões: o mesmo número da tela que eles abrem ───────────────────────────────────────────────────────────────
def _numero(html, titulo):
    faixa = re.search(rf'kb-kpi-rot">{titulo}</span>\s*<span class="kb-kpi-linha"><b[^>]*>([^<]+)</b>', html)
    if faixa:                                                             # a faixa de números de _kpis.html (os Chamados)
        return faixa.group(1)
    q = next(x for x in re.findall(r'<section class="vc-num".*?</section>', html, re.S) if titulo in x)
    return re.search(r"<b[^>]*>([^<]+)</b>", q).group(1)


def test_o_numero_do_cartao_e_o_da_tela(cliente_tela, entrar, cadastro, quadro, almox, com_livro, com_cadastro,  # noqa: F811
                                        ligada, monkeypatch):  # noqa: F811
    _servir(monkeypatch, _resp([_n("a", usina="Altair", fato=AGORA)]))
    c = entrar()
    k = _dados(c)["cartoes"]
    assert set(k) == {"/t/campo/cliente", "/t/cos/normalizacoes", "/t/campo/chamados", "/t/campo/rondas", "/t/pcm/quadro",
                      "/t/pcm/pecas", "/t/hseq/extintores"}
    html = _html(c, "/t/campo/cliente")
    if k["/t/campo/cliente"][0]:
        assert k["/t/campo/cliente"][0] == _numero(html, "Performance") and k["/t/campo/cliente"][1] == "do esperado no mês"
    assert k["/t/campo/chamados"] == [_numero(_html(c, "/t/campo/chamados"), "Em andamento"), "em andamento"]
    assert k["/t/campo/rondas"][0] == re.search(r'class="cli-rd-mes"><b>(\d+)</b> ronda', _html(c, "/t/campo/rondas")).group(1)
    assert re.match(r"feitas? em (janeiro|fevereiro|março|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)$",
                    k["/t/campo/rondas"][1])
    assert k["/t/pcm/pecas"][0] == _numero(_html(c, "/t/pcm/pecas"), "Abaixo do mínimo")
    ext = _html(c, "/t/hseq/extintores")
    n = _numero(ext, "Extintores")
    assert k["/t/hseq/extintores"][0] == _numero(ext, "Validade vencida") and k["/t/hseq/extintores"][1].endswith(f", de {n}")
    assert k["/t/cos/normalizacoes"][0] == _numero(_html(c, "/t/cos/normalizacoes"), "Em andamento")


def test_a_fonte_que_falha_deixa_so_o_cartao_dela_sem_leitura(cliente_tela, entrar, cadastro, quadro, monkeypatch):  # noqa: F811
    def cai(*a, **k):
        raise RuntimeError("banco fora: segredo")
    monkeypatch.setitem(IC.CARTOES, "/t/campo/rondas", cai)
    d = _dados(entrar())
    assert d["cartoes"]["/t/campo/rondas"] == [None, "sem leitura agora"] and "segredo" not in json.dumps(d)
    assert d["cartoes"]["/t/campo/chamados"][0] == "1" and d["fatos"][0][0] == "2"


def test_a_tela_que_o_cliente_nao_tem_nao_vira_cartao_nem_conta(cliente_tela, entrar, cadastro, quadro, monkeypatch):  # noqa: F811
    monkeypatch.setitem(IC.CARTOES, "/t/campo/rondas", lambda *a: pytest.fail("não é dele"))
    c = entrar(["campo/cliente", "campo/chamados"])
    d = _dados(c)
    assert "/t/campo/rondas" not in d["cartoes"] and 'href="/t/campo/rondas"' not in _html(c, "/")


def test_o_mes_do_topo_vale_nos_cartoes_do_mes(cliente_tela, entrar, cadastro):  # noqa: F811
    from nexus.auth import setor_telas as ST
    c = entrar()
    with c.application.test_request_context():
        antes, nome = ST.meses_do_cliente()[1]
    with c.session_transaction() as s:
        s["cliente_mes"] = antes
    k = _dados(c)["cartoes"]
    assert k["/t/campo/rondas"][1].endswith(nome.split(" de ")[0]) and k["/t/campo/cliente"][1] == "do esperado em " + nome.split(" de ")[0]


# ── a cópia guardada: por cliente, e nunca a de outro ───────────────────────────────────────────────────────────────
def test_a_copia_guardada_e_do_cliente_e_volta_na_pagina(app, cliente_tela, entrar, cadastro, no_mapa, monkeypatch):  # noqa: F811
    app.config["NEXUS_INICIO_CLIENTE_S"] = 60
    IC.limpar()
    try:
        c = entrar()
        assert "id=\"ini-dados\"" not in _html(c, "/")                   # a 1ª vez: o logo cobre a leitura
        d, vezes = _dados(c), []
        monkeypatch.setattr(IC, "montar", lambda *a, **k: vezes.append(1) or {"nome": "de novo"})
        assert _dados(c) == d and not vezes
        guardado = json.loads(re.search(r'id="ini-dados">(.*?)</script>', _html(c, "/"), re.S).group(1))
        assert guardado["fatos"] == d["fatos"]
        with c.session_transaction() as s:
            s["modo_cliente"] = {"id": 2, "nome": "Outro Cliente"}
        assert "id=\"ini-dados\"" not in _html(c, "/") and _dados(c) == {"nome": "de novo"} and vezes == [1]
    finally:
        app.config.pop("NEXUS_INICIO_CLIENTE_S")
        IC.limpar()


# ── o mapa saiu do Comando, e o do Início sabe o que não pode cobrir ────────────────────────────────────────────────
def test_o_mapa_mora_so_no_inicio(cliente_tela, entrar, no_mapa):  # noqa: F811
    c = entrar()
    html = _html(c, "/t/campo/cliente")
    assert "cliente-mapa.js" not in html and "Onde estão as usinas" not in html and "cli-cmd-tb" in html
    assert "cliente-mapa.js" in _html(c, "/")


def test_as_telas_do_cliente_voltam_ao_inicio_pela_barra(cliente_tela, entrar):  # noqa: F811
    html = _html(entrar(), "/t/campo/rondas")
    assert "cliente-casca.js" in html and re.search(r'cli-menu-item" href="/"\s+title="Início"', _menu(html))


NODE = """
const m = require(process.argv[1]), e = JSON.parse(process.argv[2]);
m.afastar(e.pts, 1);
console.log(JSON.stringify(m.nomes(e.pts, 1400, 700, {zoom: 1, sel: null, grupo: e.grupo, largura: p => p.n.length * 6.4 + 14, ocupado: []}).map(n => n.id)));
"""


@tem_node
def test_o_grupo_escolhido_mostra_o_nome_de_cada_usina_dele_e_de_mais_nenhuma():
    pts = [{"id": i, "n": f"Usina {i}", "sx": 80 + 120 * (i % 10), "sy": 80 + 90 * (i // 10), "tom": "ok" if i % 4 else "semcom",
            "g": "gerando" if i % 4 else "sem_com"} for i in range(40)]
    def nomes(grupo):
        r = subprocess.run(["node", "-e", NODE, str(ESTATICO / "cliente-mapa.js"), json.dumps({"pts": pts, "grupo": grupo})],
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
        assert r.returncode == 0, r.stderr[-800:]
        return sorted(json.loads(r.stdout))
    assert nomes("sem_com") == [i for i in range(40) if not i % 4]
    assert nomes(None) == []


def test_o_movimento_nao_depende_da_animacao_do_windows():
    """O Windows do Levi está com as animações desligadas e o `nexus.css` zera transição e animação nesse modo: o que ele
    aprovou anda pelo `element.animate`, e nenhum passo da tela depende de `transitionend`."""
    js = (ESTATICO / "cliente-inicio.js").read_text(encoding="utf-8")
    assert ".animate(" in js and "transitionend" not in js and "animationend" not in js


def test_a_tela_do_cartao_e_pedida_uma_vez_so():
    """O `speculationrules` espera 1 s pela página adiantada e depois a pede outra vez (medido em 23/12/2026): a tela que leva
    mais que isso era montada duas vezes no servidor e chegava depois."""
    js = (ESTATICO / "cliente-inicio.js").read_text(encoding="utf-8")
    assert js.count("location.assign(url)") == 1 and 'type = "speculationrules"' not in js


def test_o_painel_aperta_quando_encostaria_nos_cartoes():
    """O caso: a Athon, 10 usinas com os nomes à vista, a 1366 por 650: o painel passava por baixo dos cartões. A medida é
    refeita quando os números chegam e quando a janela muda de tamanho."""
    js = (ESTATICO / "cliente-inicio.js").read_text(encoding="utf-8")
    assert js.count("caber();") == 2 and ".ini-justo{" in (ESTATICO / "cliente-inicio.css").read_text(encoding="utf-8")
