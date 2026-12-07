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
import json
import re
from urllib.parse import parse_qs, urlsplit

import pytest

from etm_casos_apoio import ev, os_
from test_engenharia_acompanhamento import _como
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
    return _como(cliente, PESSOA_A).get(url + ("&" if "?" in url else "?") + "embutido=1")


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
    r = _como(cliente, PESSOA_A).get(URL_OS)
    html = r.get_data(as_text=True)
    assert "Content-Security-Policy" not in r.headers and "X-Frame-Options" not in r.headers
    assert 'class="menu"' in html and 'class="eg-ac-volta"' in html and "data-embutido" not in html
    assert "window.top.location.href = location.href" in html
    # só o "1" liga o modo: qualquer outro valor é a página de sempre
    assert "data-embutido" not in _como(cliente, PESSOA_A).get(URL_OS + "?embutido=0").get_data(as_text=True)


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
    r = _como(cliente, PESSOA_A).post("/t/engenharia/equipe/os/17003/cadeia",
                                      data={"acao": "nada", "rota": "torre_performance.etm_os", "embutido": "1"},
                                      headers=SAME)
    assert r.status_code == 303 and "embutido=1" in r.headers["Location"]
    assert r.headers["Location"].split("?", 1)[0].endswith("/t/performance/etm/os/17003")
    r = _como(cliente, PESSOA_A).post("/t/engenharia/equipe/os/17003/cadeia", data={"acao": "nada"}, headers=SAME)
    assert "embutido" not in r.headers["Location"]
    r = _como(cliente, PESSOA_A).post("/t/engenharia/equipe/os/17003/classificar", data={"embutido": "1"},
                                      headers=SAME)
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


# ── a revisão da parte A (07/12/2026) ───────────────────────────────────────────────────────────────────────────────────
def test_as_acoes_da_os_vao_numa_linha_so_a_do_ciclo_corrente(cliente):
    """A pai com linha no Histórico e no ciclo corrente ganhava o menu completo nas duas (e dois lugares do Concluir com
    o mesmo nº). Agora as ações vão na 1ª linha do ciclo corrente; as outras da mesma OS só abrem. Sem linha no ciclo (o
    caso migrado), a do Histórico leva as ações."""
    g = {"oss": [{"folio": "18431", "concluir": True}], "criar_os": {"filha": {"18431": "/criar"}},
         "acoes": ["desligar_os"]}
    completo = ["abrir", "concluir", "filha", "desligar"]
    with cliente.application.test_request_context():
        blocos = [{"ciclo": 2, "passos": [{"tipo": "os", "os": "18431"}, {"tipo": "comentario"},
                                           {"tipo": "os", "os": "18431"}]},
                  {"ciclo": 1, "passos": [{"tipo": "os", "os": "18431"}]},
                  {"ciclo": 0, "passos": [{"tipo": "os", "os": "18431"}, {"tipo": "os", "os": "18300"}]}]
        vista.pendurar_menus(g, blocos, 2)
        menus = [p.get("menu") for b in blocos for p in b["passos"] if p["tipo"] == "os"]
        assert menus == [completo, ["abrir"], ["abrir"], ["abrir"], ["abrir"]]
        # o caso migrado: só o Histórico tem a linha da pai
        migrado = [{"ciclo": 1, "passos": [{"tipo": "os", "os": "18300"}]},
                   {"ciclo": 0, "passos": [{"tipo": "os", "os": "18431"}, {"tipo": "os", "os": "18431"}]}]
        vista.pendurar_menus(g, migrado, 1)
        assert [p["menu"] for b in migrado for p in b["passos"]] == [["abrir"], completo, ["abrir"]]


def test_o_endereco_da_os_que_a_copia_diz_nao_ser_de_etm_vai_direto_a_engenharia(cliente):
    """A página das ETMs lia a OS e, se não era de ETM, mandava à da Engenharia, que lia de novo. A OS que a cópia já diz
    não ser de ETM (fora da cópia de ETM, numa das outras, e todo ativo conferido fora da lista) vai direto; a que a cópia
    não sabe fica no caminho de sempre."""
    from types import SimpleNamespace
    r = SimpleNamespace(copia={"oss": [{"os": "18401"}]},
                        oss={"18401": {"os": "18401", "codigo": "ALF100-ESTM1"},
                             "18402": {"os": "18402", "ativos": [{"codigo": "ALF100-DL01"}]},
                             "18403": {"os": "18403", "codigo": "ALF100-ESTM1"},
                             "18404": {"os": "18404", "ativos": [{"codigo": "ALF100-INV1"}, {"codigo": "ALF100-ESTM1"}]},
                             "18405": {"os": "18405", "codigo": ""}})
    eh = lambda c: str(c).endswith("ESTM1")          # noqa: E731
    with cliente.application.test_request_context():
        urls = {f: vista.url_da_os(r, f, eh) for f in ("18401", "18402", "18403", "18404", "18405", "18499")}
        assert urls == {"18401": "/t/performance/etm/os/18401", "18402": "/t/engenharia/equipe/os/18402",
                        "18403": "/t/performance/etm/os/18403", "18404": "/t/performance/etm/os/18404",
                        "18405": "/t/performance/etm/os/18405", "18499": "/t/performance/etm/os/18499"}
        # sem a lista das ETMs (a leitura não veio): não se chuta
        assert vista.url_da_os(r, "18402", lambda c: None) == "/t/performance/etm/os/18402"
        assert vista.url_da_os(r, "18402") == "/t/performance/etm/os/18402"


def test_a_filha_que_nao_e_de_etm_abre_direto_na_engenharia_na_gaveta(mesa, cliente, monkeypatch):
    from nexus.performance.etm import leitura
    _em_tratamento(mesa)
    # a filha 18450 (só na cópia das filhas) com o código fora da lista das ETMs; a pai 18431 está na cópia de ETM
    monkeypatch.setattr(leitura, "eh_etm", lambda codigo: False)
    g = _gaveta(cliente, 1).get_json()
    pai = g["oss"][0]
    assert pai["url"].endswith("/t/performance/etm/os/18431")
    assert pai["filhas"][0]["url"].endswith("/t/engenharia/equipe/os/18450")
    urls = {p["os"]: p["url_os"] for b in g["linha_do_tempo"] for p in b["passos"] if p["tipo"] == "os"}
    assert urls["18431"].endswith("/t/performance/etm/os/18431")
    if "18450" in urls:
        assert urls["18450"].endswith("/t/engenharia/equipe/os/18450")


# a página falsa com janela (o painel do Raio X só existe em tela larga): a moldura criada guarda o "load"; o clique
# do det fica guardado para o teste chamar
def _pagina_com_painel(dados='{"casos": {"x": {"os": "18401"}}}', antes=""):
    from test_performance_etm_casos_gaveta import _PAGINA_FALSA
    s = _PAGINA_FALSA.replace("var nos = {\"etm-dados\": falso({__t: '{\"casos\": {}}'})};",
                              "var nos = {\"etm-dados\": falso({__t: " + repr(dados) + "})};")
    assert repr(dados) in s
    s = s.replace("addEventListener() {}, matches()",
                  "addEventListener(t, f) { if (t === 'click') this.__clique = f; }, matches()")
    s = s.replace("createElement: () => falso()",
                  "createElement: (tag) => { const e = falso({addEventListener(t, f) { this['__on' + t] = f; }});"
                  " criados.push({tag, e}); return e; }")
    s = s.replace("removeItem() {}", "removeItem(k) { delete guardado[k]; }")
    s = s.replace("require(process.argv[1]);", antes + "\nrequire(process.argv[1]);")
    return ("global.window = {innerWidth: 1440, addEventListener() {}, visualViewport: null};\n"
            "const criados = [], focos = [];\n" + s +
            "\nconst molduras = () => criados.filter(c => c.tag === 'iframe').map(c => c.e);"
            "\nconst titulo = () => nos['[data-raiox-titulo]'].textContent;"
            "\nconst cheio = () => nos['[data-raiox-cheio]'].href;\n")


def test_o_painel_acompanha_a_navegacao_dentro_dele_no_node():
    """Alfa, painel na 18401, clique em "18402" na cadeia DENTRO do painel: a barra, o "Abrir em tela cheia" e a OS do
    painel passam a ser a 18402; o clique de volta na 18401 (o cartão do Fluxo, o "Abrir a OS") troca a página, em vez de
    não fazer nada. A OS que já está no painel não recarrega."""
    script = _pagina_com_painel() + """
    E.abrirCaso("x");
    const r = {inicio: [titulo(), molduras().length, molduras()[0].src, cheio()]};
    r.mesma = [E.abrirRaiox("18401", "/t/performance/etm/os/18401"), molduras().length];
    // a pessoa clica na 18402 da cadeia, dentro do painel: a página troca lá dentro (a da Engenharia, que não é de ETM)
    const m = molduras()[0];
    m.contentWindow = {location: {pathname: "/t/engenharia/equipe/os/18402", search: "?embutido=1&de=x"}};
    m.__onload();
    r.navegou = [titulo(), cheio(), m.title];
    r.volta = [E.abrirRaiox("18401", "/t/performance/etm/os/18401"), molduras().length, molduras()[1].src, titulo()];
    // a moldura velha que ainda dispara o load não mexe na barra
    m.__onload();
    r.velha = titulo();
    // o redirecionamento das ETMs à Engenharia: a mesma OS, o "Abrir em tela cheia" fica com o endereço final
    E.abrirRaiox("18402");
    const m3 = molduras()[2];
    m3.contentWindow = {location: {pathname: "/t/engenharia/equipe/os/18402", search: "?embutido=1"}};
    m3.__onload();
    r.redirecionou = [molduras()[2].src, titulo(), cheio()];
    process.stdout.write(JSON.stringify(r));
    """
    d = _no_node(script)
    assert d["inicio"] == ["Raio X da OS · OS 18401", 1, "/t/performance/etm/os/18401?embutido=1",
                           "/t/performance/etm/os/18401"]
    assert d["mesma"] == [True, 1]
    assert d["navegou"] == ["Raio X da OS · OS 18402", "/t/engenharia/equipe/os/18402?de=x", "Raio X da OS 18402"]
    assert d["volta"] == [True, 2, "/t/performance/etm/os/18401?embutido=1", "Raio X da OS · OS 18401"]
    assert d["velha"] == "Raio X da OS · OS 18401"
    assert d["redirecionou"] == ["/t/performance/etm/os/18402?embutido=1", "Raio X da OS · OS 18402",
                                 "/t/engenharia/equipe/os/18402"]


def test_o_painel_abre_no_endereco_que_veio_do_servidor_no_node():
    """O href do cartão do Fluxo e do "Abrir a OS" (o da Engenharia para a OS que não é de ETM) vai à moldura e à barra."""
    script = _pagina_com_painel() + """
    E.abrirCaso("x");
    E.abrirRaiox("18450", "/t/engenharia/equipe/os/18450");
    process.stdout.write(JSON.stringify([molduras()[1].src, cheio(), titulo()]));
    """
    assert _no_node(script) == ["/t/engenharia/equipe/os/18450?embutido=1", "/t/engenharia/equipe/os/18450",
                                "Raio X da OS · OS 18450"]


def test_a_volta_do_raio_x_so_vale_no_mesmo_caso_e_sempre_sai_no_node():
    def roda(dados, volta):
        antes = f"guardado['etm-casos-raiox-volta'] = {volta!r};" if volta is not None else ""
        script = _pagina_com_painel(dados, antes) + """
        process.stdout.write(JSON.stringify({titulo: molduras().length ? titulo() : null,
          guardada: guardado['etm-casos-raiox-volta'] === undefined ? null : guardado['etm-casos-raiox-volta']}));
        """
        return _no_node(script)
    com_caso = '{"casos": {"x": {"os": "18401"}}, "caso": "x"}'
    # a volta de OUTRO caso não abre a OS dela: abre a do cartão; e sai
    assert roda(com_caso, '{"caso": "outro", "os": "18402"}') == {"titulo": "Raio X da OS · OS 18401", "guardada": None}
    # a volta deste caso abre a OS que estava no painel
    assert roda(com_caso, '{"caso": "x", "os": "18402"}') == {"titulo": "Raio X da OS · OS 18402", "guardada": None}
    # o formato antigo (só o nº) não vale
    assert roda(com_caso, "18402") == {"titulo": "Raio X da OS · OS 18401", "guardada": None}
    # a volta guarda o endereço da OS (a de fora da ETM vai direto à página da Engenharia, sem a 2ª leitura); o endereço
    # que não é um caminho deste site não vale (2ª revisão da rodada 4, 07/12/2026)
    def moldura(url):
        volta = json.dumps({"caso": "x", "os": "18450", "url": url})
        antes = f"location.origin = 'http://nexus.teste'; guardado['etm-casos-raiox-volta'] = {volta!r};"
        script = _pagina_com_painel(com_caso, antes) + """
        process.stdout.write(JSON.stringify([molduras()[0].src, cheio()]));
        """
        return _no_node(script)
    padrao = ["/t/performance/etm/os/18450?embutido=1", "/t/performance/etm/os/18450"]
    assert moldura("/t/engenharia/equipe/os/18450") == ["/t/engenharia/equipe/os/18450?embutido=1",
                                                        "/t/engenharia/equipe/os/18450"]
    # o que não é caminho deste site cai no caminho padrão (re-revisão da rodada 4): a barra dupla, a barra invertida
    # que o navegador lê como barra ("/\host"), o tab e a quebra de linha que o leitor de endereço tira, o espaço, o
    # endereço de outro site e o javascript:
    for ruim in ("//outro.site/os/18450", "/\\outro.site/os/18450", "/\t/outro.site/os/18450", "/\n/outro.site/x",
                 "/t/x y", "javascript:alert(1)", "http://outro.site/os/18450", ""):
        assert moldura(ruim) == padrao, repr(ruim)
    # a página que volta sem caso apaga a guardada mesmo assim
    assert roda('{"casos": {"x": {"os": "18401"}}}', '{"caso": "x", "os": "18402"}') == {"titulo": None,
                                                                                         "guardada": None}


def test_a_acao_guarda_a_volta_com_o_caso_no_node():
    script = _pagina_com_painel() + """
    E.abrirCaso("x");
    E.postar({acao: "comentar", texto: "oi"}, {caso: "x", usina: "Usina Alfa"});
    global.fetch = () => Promise.resolve({ok: true, status: 200, redirected: false, url: "http://n/t/x",
      text: () => Promise.resolve(JSON.stringify({ok: true, caso_id: "x", mensagem: "Salvo."}))});
    E.postar({acao: "comentar", texto: "oi"}, {caso: "x", usina: "Usina Alfa"});
    setTimeout(() => process.stdout.write(JSON.stringify(guardado['etm-casos-raiox-volta'] || null)), 50);
    """
    # o endereço vai junto (a OS fora da ETM volta direto na página da Engenharia; 2ª revisão da rodada 4)
    assert _no_node(script) == '{"caso":"x","os":"18401","url":"/t/performance/etm/os/18401"}'


def test_o_foco_nao_some_com_o_elemento_escondido_no_node():
    """Fechar o painel pelo X esconde o X: o foco vai ao botão "Raio X da OS". O "Abrir a OS" dos três pontos some com
    o menu: o foco vai à barra do painel. O cartão do Fluxo, que fica à vista, segura o foco."""
    script = _pagina_com_painel() + """
    E.abrirCaso("x");
    const det = nos["q-det"];
    nos["[data-raiox-abrir]"].focus = () => focos.push("reabrir");
    nos["[data-raiox-titulo]"].focus = () => focos.push("barra");
    const x = {hasAttribute: k => k === "data-raiox-fechar", getAttribute: () => null};
    det.__clique({target: {closest: s => s.indexOf("a[") === 0 ? null : x}});
    const r = {fechou: [nos["e-raiox"].hidden, focos.slice()]};
    const item = {getAttribute: k => ({"data-abrir-os": "18402", href: "/t/engenharia/equipe/os/18402"})[k] || null,
      closest: s => s === ".e-os-lista" ? {} : null};
    det.__clique({target: {closest: s => s.indexOf("a[") === 0 ? item : null}, preventDefault() { r.impediu = true; }});
    r.menu = [titulo(), focos.slice()];
    const cartao = {getAttribute: k => ({"data-fluxo-os": "18401", href: "/t/performance/etm/os/18401"})[k] || null,
      closest: () => null};
    det.__clique({target: {closest: s => s.indexOf("a[") === 0 ? cartao : null}, preventDefault() {}});
    r.fluxo = [titulo(), focos.slice()];
    process.stdout.write(JSON.stringify(r));
    """
    d = _no_node(script)
    assert d["fechou"] == [True, ["reabrir"]]
    assert d["impediu"] is True and d["menu"] == ["Raio X da OS · OS 18402", ["reabrir", "barra"]]
    assert d["fluxo"] == ["Raio X da OS · OS 18401", ["reabrir", "barra"]]
    assert 'data-raiox-titulo tabindex="-1"' in HTML_ETM


def _macro(cliente, nome, *args):
    with cliente.application.test_request_context():
        tpl = cliente.application.jinja_env.get_template("engenharia/_chamado.html")
        return str(getattr(tpl.module, nome)(*args))


def test_o_chamado_embutido_mantem_a_outra_os_no_painel_e_manda_a_caixa_para_cima(cliente):
    """Os outros chamados (outra OS) ficam no painel, com o `embutido`; o "Ver na Caixa de entrada" sai da página da OS e
    abre na janela de cima. Sem o modo embutido, os links de sempre."""
    ch = {"c": {"os_campo": "17010"}, "n": {"campos": []}, "menos7": {"sim": None}, "tl": [],
          "outros": {"ativo": [{"folio": "17020", "marca": "Marca X", "chegou": "01/12"}],
                     "campo": [{"folio": "17021", "ativo_nome": "Inversor 1"}]},
          "demandas": {"demandas": [{"demanda_id": "7", "titulo": "Pedido", "caixa": "/t/comando/caixa-de-entrada?d=7",
                                     "estado": {"situacao": "concluida", "tom": "ok", "rotulo": "Concluída"},
                                     "passos": []}]}}
    dentro = _macro(cliente, "direita", ch, {}, True)
    caixa = re.search(r'<a class="eg-dm-caixa"[^>]*>', dentro).group(0)
    assert 'target="_top"' in caixa
    outros = re.findall(r'<td class="k"><a href="([^"]+)"', dentro)
    assert len(outros) == 2 and all("embutido=1" in h and "de=garantias" in h for h in outros), outros
    fora = _macro(cliente, "direita", ch, {})
    assert 'target="_top"' not in re.search(r'<a class="eg-dm-caixa"[^>]*>', fora).group(0)
    assert all("embutido" not in h for h in re.findall(r'<td class="k"><a href="([^"]+)"', fora))


def test_o_login_na_pagina_embutida_vai_para_a_janela_de_cima(pagina_etm, cliente):
    """O "Entrar pelo Fracttal" e o Entrar do Nexus: login é página inteira, na janela de cima de propósito (a gaveta se
    perde; está no CLAUDE.md da Engenharia)."""
    html = _embutida(cliente).get_data(as_text=True)
    assert html.count("a.textContent = 'Entrar pelo Fracttal';") == html.count("a.target = '_top';") >= 1
    assert "{ location.href = x.j.entrar" not in html and "window.egJanelaDoLogin().location.href = x.j.entrar" in html
    js = (JS.parent / "engenharia-os.js").read_text(encoding="utf-8")
    assert js.count("a.textContent = 'Entrar pelo Fracttal';") == js.count("a.target = '_top';") == 5
    assert "{ location.href = x.j.entrar" not in js and "window.egJanelaDoLogin = function" in js
    # o chamado de garantia, que também roda na página embutida (2ª revisão da rodada 4, 07/12/2026)
    ch = (JS.parent / "engenharia-chamado.js").read_text(encoding="utf-8")
    assert ch.count("a.textContent = 'Entrar pelo Fracttal';") == ch.count("a.target = '_top';") == 1
    script = r"""
    function roda(embutido, mesmaOrigem) {
      const topo = {location: {get origin() { if (!mesmaOrigem) throw new Error('SecurityError'); return 'http://n'; }}};
      global.location = {origin: 'http://n'};
      global.window = {}; window.self = window; window.top = embutido === null ? window : topo;
      global.document = {documentElement: {hasAttribute: k => k === 'data-embutido' && !!embutido},
        addEventListener() {}, querySelector() { return null; }, querySelectorAll() { return []; }};
      delete require.cache[require.resolve(process.argv[1])];
      require(process.argv[1]);
      return window.egJanelaDoLogin() === topo ? 'cima' : 'esta';
    }
    process.stdout.write(JSON.stringify([roda(true, true), roda(false, true), roda(true, false), roda(null, true)]));
    """
    r = subprocess_node(script, JS.parent / "engenharia-os.js")
    assert r == ["cima", "esta", "esta", "esta"]


def subprocess_node(script, arq):
    import json
    import shutil
    import subprocess
    node = shutil.which("node")
    if not node:
        pytest.skip("sem o node nesta máquina")
    r = subprocess.run([node, "-e", script, str(arq)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_o_botao_do_tema_troca_tambem_o_painel_embutido():
    """O comentário do base_embutido.html dizia que o botão do tema da página de cima trocava o do painel, e não trocava
    (o `temaNasMolduras` só olhava as molduras do /os/). Agora a moldura da página embutida também troca."""
    base = (JS.parents[1] / "templates" / "base.html").read_text(encoding="utf-8")
    ini = base.index("function temaNasMolduras(doc, t) {")
    fim = base.index("\n  }\n", ini) + 4
    fn = base[ini:fim]
    script = r"""
    const vm = require('vm');
    function doc(molduras, embutido) { const at = {}; return {documentElement: {setAttribute: (k, v) => { at[k] = v; },
      dataset: embutido ? {embutido: ''} : {}, at}, getElementsByTagName: t => t === 'iframe' ? molduras : []}; }
    function moldura(caminho, d) { return {contentWindow: {location: {pathname: caminho}, document: d}}; }
    const painel = doc([], true), outra = doc([], false), os = doc([], false);
    const topo = doc([moldura('/t/performance/etm/os/18401', painel), moldura('/plataforma/x', outra),
                      moldura('/os/historico', os)]);
    const ctx = {}; vm.createContext(ctx); vm.runInContext(process.argv[1] + '; this.f = temaNasMolduras;', ctx);
    ctx.f(topo, 'claro');
    console.log(JSON.stringify([painel, outra, os].map(d => d.documentElement.at['data-tema'] || null)));
    """
    import shutil
    import subprocess
    if not shutil.which("node"):
        pytest.skip("sem o node nesta máquina")
    r = subprocess.run(["node", "-e", script, fn], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert r.returncode == 0, r.stderr
    import json
    assert json.loads(r.stdout) == ["claro", None, "claro"]
    emb = (JS.parents[1] / "templates" / "base_embutido.html").read_text(encoding="utf-8")
    assert "temaNasMolduras" in emb and "dataset.embutido" in fn
