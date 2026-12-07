"""ETMs › Casos, rodada 4, parte A (Levi, 06/12/2026): o Raio X da OS ao lado da gaveta, o "Fluxo da OS" no lugar da
lista "OS do caso", os três pontos nas linhas de OS da linha do tempo e o comentário fixo no pé da gaveta.

O que se prova aqui:
- a regra dos itens do menu de três pontos de cada linha de OS (`vista.menu_da_os` / `vista.pendurar_menus`): o "Abrir a
  OS" em toda linha; o Concluir, o Criar OS filha e o Desligar só nas OS pai do ciclo corrente, para quem pode;
- o Criar OS filha também na pai Concluída (nunca na Cancelada) e com a data do incidente da pai (`data=`, o
  `evento_local` da cópia; sem ele, nada vai);
- a linha que falta: a OS pai do ciclo sem nenhuma linha (a ligada à mão ainda aberta) ganha uma, senão as ações dela
  sumiriam com a lista "OS do caso";
- o modo embutido da página da OS (`?embutido=1`): os cabeçalhos `frame-ancestors 'self'` e `SAMEORIGIN`, sem a casca, o
  anti-moldura que fica só na moldura da mesma origem, os links que saem com `target="_top"` e o parâmetro que segue
  nos links e nas voltas que ficam na página da OS;
- o desenho (node, a página não abre navegador nesta máquina): o Fluxo da OS recolhível, os três pontos na linha do
  tempo, o lugar do Concluir abaixo da linha e a caixa do comentário no pé.

Banco de mentira (`pg_falso`), cópias do Fracttal dubladas; nenhuma usina, cliente ou pessoa real."""
import re
from urllib.parse import parse_qs, urlsplit

import pytest

from etm_casos_apoio import ev, os_
from test_engenharia_acompanhamento import ANA, _como
from test_engenharia_etm import URL_OS, banco, pagina_etm  # noqa: F401
from test_performance_etm_casos_acoes import OS_ALFA, OS_ALFA_CONCLUIDA, PESSOA_A
from test_performance_etm_casos_gaveta import (FILHA, JS, URL, _cid, _criar_os, _em_tratamento, _gaveta,  # noqa: F401
                                               _no_node, mesa)
from test_performance_etm_casos_tela import DE_FORA, PESSOA_B
from nexus.performance.etm import livro, vista

CSS = (JS.parent / "etm.css").read_text(encoding="utf-8")
HTML_ETM = (JS.parents[1] / "torres" / "performance" / "templates" / "performance" / "etm.html").read_text(encoding="utf-8")


def _linhas_da_os(g, folio):
    """[(ciclo do bloco, a linha)] das linhas da OS `folio` na linha do tempo da gaveta."""
    return [(b["ciclo"], p) for b in g["linha_do_tempo"] for p in b["passos"] if p["tipo"] == "os" and p["os"] == folio]


# ── a data do incidente na OS filha (Levi, 06/12/2026: "no que está em OS-filha tem que puxar a data do incidente") ───
def test_criar_os_url_manda_a_data_do_incidente_so_quando_ha():
    def destino(u):
        return {k: v[0] for k, v in parse_qs(urlsplit(parse_qs(urlsplit(u).query)["url"][0]).query).items()}
    com = destino(vista.criar_os_url("ALF100-ESTM1", "x", {"wid": 501, "os": "18431", "data": "2026-11-25T08:30"}))
    assert com["data"] == "2026-11-25T08:30" and com["os_pai"] == "501" and com["os_pai_folio"] == "18431"
    # sem a data na cópia (ou torta), nada vai: o Tradicional começa em agora, como hoje (sem dado não se inventa)
    for torta in ("", None, "25/11/2026 08:30", "2026-11-25", "2026-11-25T08:30:00-03:00", "2026-11-25T8:30"):
        assert "data" not in destino(vista.criar_os_url("ALF100-ESTM1", "x", {"wid": 501, "os": "18431", "data": torta}))
    assert "data" not in destino(vista.criar_os_url("ALF100-ESTM1", "x", {"wid": 501, "os": "18431"}))


def test_o_criar_os_filha_da_gaveta_leva_a_data_do_incidente_da_pai(mesa, cliente):
    _em_tratamento(mesa)
    mesa["os"] = [dict(OS_ALFA, evento_local="2026-11-25T08:30")]
    g = _gaveta(cliente, 1).get_json()
    assert _criar_os(g["criar_os"]["filha"]["18431"])["data"] == "2026-11-25T08:30"
    # a da pai do caso (o Abrir a OS pai) não é filha de ninguém: não leva data
    assert "data" not in _criar_os(g["criar_os"]["pai"])


def test_sem_a_data_do_incidente_na_copia_a_filha_vai_sem_data(mesa, cliente):
    _em_tratamento(mesa)
    g = _gaveta(cliente, 1).get_json()
    assert "data" not in _criar_os(g["criar_os"]["filha"]["18431"])


# ── o Criar OS filha também na pai Concluída, nunca na Cancelada ──────────────────────────────────────────────────────
def test_criar_os_filha_na_pai_concluida_e_nunca_na_cancelada(mesa, cliente):
    _em_tratamento(mesa)
    mesa["os"] = [OS_ALFA_CONCLUIDA]
    livro.gravar_com(lambda antes: [ev("os_ligada", "2026-11-26T16:00", usina_id=1, os_folio=18431, os_id=501)])
    livro.limpar()
    g = _gaveta(cliente, 1).get_json()
    assert g["estado"] in ("tra", "con")
    # a pai concluída (e a ligada concluída) ganham o Criar OS filha
    assert set(g["criar_os"]["filha"]) == {"18431", "18500"}
    mesa["os"] = [dict(OS_ALFA_CONCLUIDA, status="Cancelada")]
    mesa["ligadas"] = {}
    g = _gaveta(cliente, 1).get_json()
    assert "18431" not in (g["criar_os"] or {}).get("filha", {})


def test_a_pai_sem_status_na_copia_nao_ganha_filha(mesa, cliente):
    _em_tratamento(mesa)
    mesa["os"] = [dict(OS_ALFA, status="")]
    g = _gaveta(cliente, 1).get_json()
    assert "18431" not in g["criar_os"]["filha"]


# ── a regra dos itens do menu de três pontos ──────────────────────────────────────────────────────────────────────────
def test_menu_da_os_pela_regra():
    g = {"oss": [{"folio": "18431", "concluir": True}, {"folio": "18500", "concluir": False}],
         "criar_os": {"filha": {"18431": "/criar/18431", "18500": "/criar/18500"}},
         "acoes": ["ligar_os", "desligar_os", "comentar"]}
    assert vista.menu_da_os(g, "18431", do_caso=True) == ["abrir", "concluir", "filha", "desligar"]
    assert vista.menu_da_os(g, "18500", do_caso=True) == ["abrir", "filha", "desligar"]
    # a filha (não é pai do ciclo) e a OS de outro ciclo: só o Abrir
    assert vista.menu_da_os(g, "18450", do_caso=True) == ["abrir"]
    assert vista.menu_da_os(g, "18431", do_caso=False) == ["abrir"]
    # quem não pode: a gaveta dele não tem concluir, criar nem desligar
    fora = {"oss": [{"folio": "18431", "concluir": False}], "criar_os": None, "acoes": ["comentar"]}
    assert vista.menu_da_os(fora, "18431", do_caso=True) == ["abrir"]
    # a linha sem o nº (o passo do Fracttal sem folio) não tem menu
    assert vista.menu_da_os(g, "", do_caso=True) == []


def test_as_linhas_de_os_da_linha_do_tempo_levam_o_menu_e_o_endereco(mesa, cliente):
    _em_tratamento(mesa)
    g = _gaveta(cliente, 1).get_json()
    (c1, pai), = _linhas_da_os(g, "18431")
    assert c1 == 1 and pai["menu"] == ["abrir", "concluir", "filha", "desligar"]
    assert pai["url_os"].endswith("/t/performance/etm/os/18431")
    (_c, filha), = _linhas_da_os(g, "18450")
    assert filha["menu"] == ["abrir"] and filha["url_os"].endswith("/t/performance/etm/os/18450")


def test_a_pai_ligada_sem_linha_ganha_uma_no_ciclo(mesa, cliente):
    """A corretiva ligada à mão que concluiu antes do caso não tinha linha nenhuma (a dobra só traz a conclusão dela, e a
    conclusão ficou antes do 1º passo do caso): sem a linha, o Criar OS filha e o Desligar dela sumiriam junto com a lista
    "OS do caso" (rodada 4). A linha entra no ciclo corrente, na hora em que ela foi ligada."""
    _em_tratamento(mesa)
    g = _gaveta(cliente, 1).get_json()
    (c, lig), = _linhas_da_os(g, "18500")
    assert c == 1 and lig["status"] == "Concluída" and lig["titulo"] == "Corretiva · inversor"
    assert lig["menu"] == ["abrir", "filha", "desligar"]
    assert lig["iso"].startswith("2026-11-25T")                      # a hora do `os_ligada`


def test_quem_e_de_fora_so_tem_o_abrir_em_toda_linha(mesa, cliente):
    _em_tratamento(mesa)
    mesa["acesso"] = DE_FORA
    g = _gaveta(cliente, 1, quem=PESSOA_B).get_json()
    menus = [p["menu"] for b in g["linha_do_tempo"] for p in b["passos"] if p["tipo"] == "os"]
    assert menus and all(m == ["abrir"] for m in menus)


def test_a_pai_que_so_esta_no_historico_leva_as_acoes_e_a_de_antes_do_caso_so_o_abrir(mesa, cliente):
    """O caso migrado: a OS pai nasceu antes da virada e a linha dela está no "Histórico no Fracttal" (ciclo 0). Ela é pai
    do ciclo corrente (está em `g.oss`): leva as ações lá. A OS de antes do caso que não é pai do ciclo só abre."""
    velha = os_("18300", criada="2026-11-10T09:00", status="Concluída", fim="2026-11-12", atividade="2026-11-12T10:00",
                wid=480)
    pai = os_("18431", criada="2026-11-15T09:00", wid=501)
    mesa["os"] = [velha, pai]
    mesa["filhas"], mesa["ligadas"] = {}, {}
    livro.gravar_com(lambda antes: [ev("migracao", "2026-11-20T03:00:00Z", usina_id=1, estado_para="tra"),
                                    ev("os_ligada", "2026-11-20T03:00:00Z", usina_id=1, os_folio=18431, os_id=501,
                                       origem="migracao")])
    livro.limpar()
    g = _gaveta(cliente, 1).get_json()
    assert [o["folio"] for o in g["oss"]] == ["18431"]
    (c, linha), = _linhas_da_os(g, "18431")
    assert c == 0 and linha["menu"] == ["abrir", "concluir", "filha", "desligar"]
    (c, antiga), = _linhas_da_os(g, "18300")
    assert c == 0 and antiga["menu"] == ["abrir"]


def test_o_fluxo_da_os_vai_da_pai_mais_antiga_para_a_mais_nova(mesa, cliente):
    _em_tratamento(mesa)
    g = _gaveta(cliente, 1).get_json()
    # a 18500 (criada em 21/11) é mais antiga que a 18431 (25/11), embora tenha entrado depois no caso
    assert [o["folio"] for o in g["oss"]] == ["18431", "18500"]
    assert g["fluxo"] == ["18500", "18431"]


def test_a_tela_leva_a_os_do_cartao_para_o_raio_x(mesa, cliente):
    """O painel do Raio X abre junto com a gaveta, no clique do cartão: a OS é a do cartão ("<usina> · OS N", a pai
    corrente), que a página já tem sem esperar o JSON da gaveta. Caso sem OS: "" (só a gaveta)."""
    import json
    _em_tratamento(mesa)
    html = _como(cliente, PESSOA_A).get(URL).get_data(as_text=True)
    dados = json.loads(html.split('id="etm-dados">', 1)[1].split("</script>", 1)[0])
    assert dados["casos"][_cid(1)]["os"] == "18431"


# ── o modo embutido da página da OS (o Raio X ao lado da gaveta) ──────────────────────────────────────────────────────
def _embutida(cliente, url=URL_OS):
    return _como(cliente, ANA).get(url + ("&" if "?" in url else "?") + "embutido=1")


def test_o_modo_embutido_leva_os_cabecalhos_e_fica_sem_a_casca(pagina_etm, cliente):
    r = _embutida(cliente)
    assert r.status_code == 200
    assert r.headers["Content-Security-Policy"] == "frame-ancestors 'self'"
    assert r.headers["X-Frame-Options"] == "SAMEORIGIN"
    html = r.get_data(as_text=True)
    # sem a casca: sem o menu, sem a barra do topo, sem o "← volta"
    assert 'class="menu"' not in html and '<header class="topo">' not in html and 'class="eg-ac-volta"' not in html
    assert "<html" in html and "data-embutido" in html and 'data-nexus' in html
    # o anti-moldura da casca sai; o do modo embutido fica só na moldura da MESMA origem e foge do resto
    assert "window.top.location.href = location.href" not in html
    cabeca = html.split("</head>", 1)[0]
    assert "window.top.location.origin === location.origin" in cabeca and 'searchParams.delete("embutido")' in cabeca
    # o conteúdo da página está lá (o mesmo Raio X)
    assert "<h2>Caso desta OS</h2>" in html and "<h2>Checklist da OS</h2>" in html


def test_sem_o_parametro_a_pagina_e_a_de_sempre(pagina_etm, cliente):
    r = _como(cliente, ANA).get(URL_OS)
    html = r.get_data(as_text=True)
    assert "Content-Security-Policy" not in r.headers and "X-Frame-Options" not in r.headers
    assert 'class="menu"' in html and 'class="eg-ac-volta"' in html and "data-embutido" not in html
    assert "window.top.location.href = location.href" in html
    # só o "1" liga o modo: qualquer outro valor é a página de sempre
    assert "data-embutido" not in _como(cliente, ANA).get(URL_OS + "?embutido=0").get_data(as_text=True)


def test_no_modo_embutido_o_que_sai_da_pagina_vai_para_a_janela_de_cima(pagina_etm, cliente):
    html = _embutida(cliente).get_data(as_text=True)
    # o Solicitar OS e o Criar OS levam ao OS Creator: a janela de cima
    for rot in ("Solicitar OS", "Criar OS"):
        a = re.search(r'<a [^>]*>' + rot + "</a>", html).group(0)
        assert 'target="_top"' in a, a
    # o "Abrir o caso" leva ao quadro das ETMs, fora da página da OS
    for a in re.findall(r'<a [^>]*>Abrir (?:o caso|as ETMs)</a>', html):
        assert 'target="_top"' in a, a
    # o nº da OS abre o card do OS Creator por cima da própria página (sem JavaScript, a página dele, na janela de cima)
    assert 'target="_top"' in re.search(r'<a class="eg-ac-num"[^>]*>', html).group(0)


def test_no_modo_embutido_os_links_e_formularios_da_os_seguem_embutidos(pagina_etm, cliente):
    html = _embutida(cliente).get_data(as_text=True)
    cadeia = html.split("<h2>A cadeia da OS</h2>", 1)[1].split("</section>", 1)[0]
    # as OS da cadeia abrem no próprio painel (a página da OS, embutida)
    for href in re.findall(r'<a href="([^"]+)"', cadeia):
        assert "embutido=1" in href, href
    # os formulários da cadeia mandam o embutido, e a volta fica embutida
    for form in re.findall(r"<form[^>]*>.*?</form>", cadeia, re.S):
        assert '<input type="hidden" name="embutido" value="1">' in form


def test_a_volta_da_cadeia_e_do_status_fica_embutida(pagina_etm, cliente, monkeypatch):
    from test_engenharia_acompanhamento import SAME
    r = _como(cliente, ANA).post("/t/engenharia/equipe/os/17003/cadeia",
                                 data={"acao": "nada", "rota": "torre_performance.etm_os", "embutido": "1"}, headers=SAME)
    assert r.status_code == 303 and "embutido=1" in r.headers["Location"]
    assert r.headers["Location"].split("?", 1)[0].endswith("/t/performance/etm/os/17003")
    r = _como(cliente, ANA).post("/t/engenharia/equipe/os/17003/cadeia", data={"acao": "nada"}, headers=SAME)
    assert "embutido" not in r.headers["Location"]
    r = _como(cliente, ANA).post("/t/engenharia/equipe/os/17003/classificar", data={"embutido": "1"}, headers=SAME)
    assert r.status_code == 303 and "embutido=1" in r.headers["Location"]


def test_a_os_que_nao_e_de_etm_redireciona_embutida(pagina_etm, cliente):
    r = _embutida(cliente, "/t/performance/etm/os/17009")
    assert r.status_code == 302
    loc = r.headers["Location"]
    assert loc.split("?", 1)[0].endswith("/t/engenharia/equipe/os/17009") and "embutido=1" in loc
    # e a página da Engenharia também abre embutida
    r = _embutida(cliente, "/t/engenharia/equipe/os/17009")
    assert r.headers.get("X-Frame-Options") == "SAMEORIGIN" and 'class="eg-ac-volta"' not in r.get_data(as_text=True)


def test_o_erro_do_fracttal_embutido_tenta_de_novo_embutido(pagina_etm, cliente):
    r = _embutida(cliente, "/t/performance/etm/os/99999")             # o Fracttal não acha
    assert r.status_code == 404 and r.headers["X-Frame-Options"] == "SAMEORIGIN"
    html = r.get_data(as_text=True)
    assert 'class="eg-ac-volta"' not in html and 'class="menu"' not in html


def test_so_a_pagina_da_os_tem_o_modo_embutido(mesa, cliente):
    """O modo embutido é estreito (brief da rodada 4): a tela das ETMs com `?embutido=1` segue com a casca e o anti-moldura
    de sempre."""
    r = _como(cliente, PESSOA_A).get(URL + "?embutido=1")
    html = r.get_data(as_text=True)
    assert "X-Frame-Options" not in r.headers and 'class="menu"' in html
    assert "window.top.location.href = location.href" in html and "data-embutido" not in html


# ── o desenho (node) ──────────────────────────────────────────────────────────────────────────────────────────────────
G_FLUXO = {"caso_id": "c1", "usina": "Usina Alfa", "estado": "tra", "fatos": {"Estado": "Em tratamento"},
           "acoes": ["desligar_os", "comentar"], "fluxo": ["18500", "18431"],
           "oss": [{"folio": "18431", "wid": 501, "status": "Em Processo", "titulo": "Corretiva · ETM com um título longo",
                    "url": "/t/performance/etm/os/18431", "concluir": True, "de": "Pessoa A", "para": "Pessoa B",
                    "filhas": [{"folio": "18450", "wid": 601, "status": "Concluída", "titulo": "Troca do piranômetro",
                                "url": "/t/performance/etm/os/18450", "concluir": False, "de": "", "para": ""}]},
                   {"folio": "18500", "wid": 777, "status": "Concluída", "titulo": "Corretiva · inversor",
                    "url": "/t/performance/etm/os/18500", "concluir": False, "de": "", "para": "", "filhas": []}],
           "criar_os": {"pai": "/criar", "filha": {"18431": "/criar/18431?data=1", "18500": "/criar/18500"}},
           "linha_do_tempo": [
               {"ciclo": 1, "nome": "Ciclo 1", "sub": "aberto em 25/11", "voltou_em": None, "passos": [
                   {"tipo": "os", "os": "18431", "titulo": "Corretiva · ETM", "status": "Em Processo", "iso": "x",
                    "quando": "25/11 09:00", "abriu_em": "25/11 09:00", "fim_em": "", "fim_tipo": "aberta",
                    "duracao": "11 dias", "fio": "Criada", "filha_de": "", "menu": ["abrir", "concluir", "filha", "desligar"],
                    "url_os": "/t/performance/etm/os/18431"}]},
               {"ciclo": 0, "nome": "Histórico no Fracttal", "sub": "antes do caso · 1 OS", "voltou_em": None, "passos": [
                   {"tipo": "os", "os": "18300", "titulo": "Antiga", "status": "Concluída", "iso": "y",
                    "quando": "10/11 09:00", "abriu_em": "10/11 09:00", "fim_em": "12/11", "fim_tipo": "concluida",
                    "duracao": "2 dias", "fio": "Criada", "filha_de": "", "menu": ["abrir"],
                    "url_os": "/t/performance/etm/os/18300"}]}]}


def test_o_fluxo_da_os_no_node():
    import json
    script = """
    require(process.argv[1]);
    const E = globalThis.EtmCasos;
    const g = JSON.parse(process.argv[2]);
    process.stdout.write(JSON.stringify({com: E.htmlGaveta(g, {}), sem: E.htmlGaveta(Object.assign({}, g, {oss: [], fluxo: []}), {}),
      recolhido: E.htmlGaveta(g, {fluxoRecolhido: true})}));
    """
    d = _no_node(script, json.dumps(G_FLUXO))
    h = d["com"]
    # o título é um botão de recolher, aberto por padrão; a contagem conta pais e filhas
    assert re.search(r'<button[^>]*data-fluxo-recolher[^>]*aria-expanded="true"[^>]*aria-controls="e-fluxo-corpo"', h)
    assert "Fluxo da OS · 3" in h and "OS do caso" not in h
    # os cartões na ordem do fluxo (a mais antiga em cima) e a filha embaixo da pai dela
    assert h.index("OS 18500") < h.index("OS 18431") < h.index("OS 18450")
    # o cartão: só o nº, o selo do status e o título numa linha (o `title` com o inteiro); clicável (troca o Raio X ou,
    # em tela estreita, abre a página)
    assert re.search(r'<a class="e-fluxo-os" href="/t/performance/etm/os/18431" data-fluxo-os="18431" '
                     r'title="OS 18431 · Corretiva · ETM com um título longo · Em Processo">', h)
    corpo = h.split('id="e-fluxo-corpo"', 1)[1]
    assert '<span class="q-st q-st--info">Em Processo</span>' in corpo
    # sai do cartão: "OS pai"/"OS filha", o de/para, os botões e o menu
    for fora in ("OS pai", "OS filha", "de Pessoa A", "data-concluir", "Criar OS filha", "data-os-menu", "e-os-arvore"):
        assert fora not in corpo, fora
    # o botão do Raio X no cabeçalho do Fluxo (a página mostra só em tela larga com o painel fechado)
    assert re.search(r'<button[^>]*data-raiox-abrir[^>]*hidden', h)
    # sem OS: a frase de sempre
    assert "Nenhuma OS no ciclo." in d["sem"] and "e-fluxo-os" not in d["sem"]
    # recolhido: o botão diz e o corpo nasce escondido
    assert 'aria-expanded="false"' in d["recolhido"] and 'id="e-fluxo-corpo" hidden' in d["recolhido"]


def test_o_resumo_tem_lugar_logo_abaixo_do_problema_no_node():
    """A parte B (o resumo com IA) vem depois: o lugar dela fica pronto, vazio, entre o problema e o Fluxo da OS."""
    import json
    script = """
    require(process.argv[1]);
    process.stdout.write(JSON.stringify(globalThis.EtmCasos.htmlGaveta(JSON.parse(process.argv[2]), {})));
    """
    h = _no_node(script, json.dumps(G_FLUXO))
    assert h.index("data-problema-txt") < h.index("data-det-resumo") < h.index("Fluxo da OS")
    assert re.search(r"<div [^>]*data-det-resumo[^>]*hidden", h)


def test_os_tres_pontos_na_linha_da_os_no_node():
    import json
    script = """
    require(process.argv[1]);
    process.stdout.write(JSON.stringify(globalThis.EtmCasos.htmlLinha(JSON.parse(process.argv[2]))));
    """
    h = _no_node(script, json.dumps(G_FLUXO))
    ciclo, historico = h.split("Histórico no Fracttal", 1)
    # o menu na linha da pai do ciclo: os quatro itens, na ordem, com o aria-expanded e o aria-controls dele
    bt = re.search(r'<button class="e-os-mais"[^>]*>', ciclo).group(0)
    assert 'aria-expanded="false"' in bt and 'aria-label="Mais ações da OS 18431"' in bt and "data-os-menu" in bt
    lista = re.search(r'<span class="e-os-lista" id="([^"]+)" hidden>(.*?)</span></span>', ciclo)
    assert f'aria-controls="{lista.group(1)}"' in bt
    itens = re.findall(r">([^<>]+)</(?:a|button)>", lista.group(2))
    assert itens == ["Abrir a OS", "Concluir no Fracttal", "Criar OS filha", "Desligar do caso"]
    assert '<a href="/t/performance/etm/os/18431" data-abrir-os="18431">' in lista.group(2)
    assert 'data-concluir="18431"' in lista.group(2) and 'href="/criar/18431?data=1"' in lista.group(2)
    assert 'data-acao="desligar_os" data-os="18431"' in lista.group(2)
    # o lugar do Concluir logo abaixo da linha que o chama
    assert "data-conc-lugar=\"18431\"" in ciclo
    # a linha do Histórico (OS de antes do caso): só o Abrir
    lista_h = re.search(r'<span class="e-os-lista" id="([^"]+)" hidden>(.*?)</span></span>', historico)
    assert re.findall(r">([^<>]+)</(?:a|button)>", lista_h.group(2)) == ["Abrir a OS"]
    # os ids dos menus não se repetem (a mesma OS pode estar em dois blocos)
    ids = re.findall(r'id="(e-tl-menu-[^"]+)"', h)
    assert len(ids) == len(set(ids)) == 2


def test_o_comentario_fica_preso_no_pe_da_gaveta():
    gaveta = HTML_ETM.split('<dialog class="q-det', 1)[1].split("</dialog>", 1)[0]
    # a caixa (só o campo e o botão) fica FORA do corpo que rola, depois dele
    rola = gaveta.split('class="q-det-corpo', 1)[1]
    assert gaveta.index('class="q-det-corpo') < gaveta.index('data-det-comentar')
    assert 'id="e-com-txt"' not in rola.split("<!-- /rola -->", 1)[0]
    assert re.search(r'<div class="e-comentar e-com-pe" data-det-comentar hidden>', gaveta)
    # o painel do Raio X mora dentro da própria gaveta (fora dela, o showModal o deixaria inerte)
    assert re.search(r'<div class="e-raiox" id="e-raiox" data-raiox hidden', gaveta)
    painel = gaveta.split('id="e-raiox"', 1)[1].split("<!-- /raiox -->", 1)[0]
    assert "Raio X da OS" in painel and "Abrir em tela cheia" in painel
    assert re.search(r'<button[^>]*data-raiox-fechar[^>]*aria-label="Fechar o Raio X da OS"', painel)
    # o Concluir não é mais uma janela por cima: é o formulário que abre abaixo da linha
    assert '<dialog class="e-jan e-jan--larga" id="j-concluir"' not in HTML_ETM
    assert re.search(r'<div class="e-conc" id="j-concluir"[^>]*hidden', HTML_ETM)


def test_o_css_da_rodada_4():
    # o campo do comentário cresce até umas 4 linhas e rola por dentro
    assert "#e-com-txt{" in CSS and "max-height:" in CSS.split("#e-com-txt{", 1)[1].split("}", 1)[0]
    # a coluna da gaveta: o corpo rola, o pé fica
    assert ".e-det-coluna{" in CSS and ".e-com-pe{" in CSS
    # o painel à esquerda da gaveta, por cima do quadro, até a borda da gaveta
    raiox = CSS.split(".e-raiox{", 1)[1].split("}", 1)[0]
    assert "position:fixed" in raiox and "left:0" in raiox
    # os três pontos da linha da OS: ao passar o mouse e no foco; no toque, sempre
    assert ".e-tl-os:hover .e-os-mais" in CSS and ".e-tl-os:focus-within .e-os-mais" in CSS
    assert "@media (hover:none){.e-os-mais{opacity:1}}" in CSS
    # o fluxo: a seta entre as pais e a linha das filhas
    assert ".e-fluxo-pai+.e-fluxo-pai::before" in CSS and ".e-fluxo-filhas{" in CSS
    # a última linha fica rente ao pé: sem lugar embaixo, o menu abre para cima (na bancada, a 18401 da Alfa sumia
    # atrás do pé com só o "Abrir a OS" à vista)
    assert ".e-os-lista--cima{top:auto;bottom:" in CSS
    js = JS.read_text(encoding="utf-8")
    assert "function ladoDaListaDaOs(" in js and "ladoDaListaDaOs(bt, lista);" in js
