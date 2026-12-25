"""A Personalização e os números do menu (23/12/2026, casca/personaliza.py).

Levi: "Coloca isso como opção [...] Embaixo do paleta Nexus pode ter assim, personalização. A pessoa consegue personalizar a
barra lateral, talvez mudar a paleta de cores também"; e, para todos, "se tiver algo na caixa de entrada nas contestações, já
aparecer vermelhinho contando [...] em comando já vai aparecer o número. Aí quando a pessoa expande o comando, aí o número
vai ficar ali do lado da caixa de entrada".

O que estes testes seguram: quem não escolheu nada vê o Nexus de sempre; a escolha chega pelo cookie, já na página; o cliente
não tem; a barra de ícones traz as MESMAS telas; o número é o do sino; e nenhuma paleta mexe no semáforo nem apaga texto."""
import re
from pathlib import Path

import pytest

from nexus.casca import paleta_tokens as PT
from nexus.casca import personaliza as P
from nexus.torres import descobrir_torres, montar_menu

ESTATICO = Path(__file__).resolve().parents[1] / "nexus" / "static"
PAGINA = "/t/base/personalizacao"


def _menu(html: str) -> str:
    return html.split('<nav class="menu"', 1)[1].split("</nav>", 1)[0]


def _html(html: str) -> str:
    return re.search(r"<html[^>]*>", html).group(0)


# ── a escolha ──
def test_sem_escolher_nada_e_o_nexus_de_sempre(logado):
    html = logado.get("/").get_data(as_text=True)
    assert "data-barra" not in _html(html) and "data-paleta" not in _html(html)
    assert "paletas.css" not in html and "barra-icones.css" not in html and "duotone" not in html
    assert "data-grupo" not in html.split("<script", 1)[0] and "data-grupo" not in _menu(html)
    # o caminho, no menu da conta
    conta = html[html.index('class="conta-caixa"'):html.index("</header>")]
    assert conta.index('id="troca-tema"') < conta.index(f'href="{PAGINA}"') < conta.index('class="gc-btn gc-btn--ui gc-btn--fantasma sair"')


@pytest.mark.parametrize("campo,valor,cookie", [("barra", "icones", "nexus_barra"), ("paleta", "fria", "nexus_paleta")])
def test_o_clique_grava_o_cookie_e_volta_a_pagina(logado, campo, valor, cookie):
    r = logado.post(PAGINA, data={campo: valor})
    assert r.status_code == 302 and r.headers["Location"].endswith(PAGINA)
    c = r.headers["Set-Cookie"]
    assert f"{cookie}={valor}" in c and "Max-Age=31536000" in c and "SameSite=Lax" in c and "HttpOnly" in c
    html = logado.get(PAGINA).get_data(as_text=True)
    assert f'data-{campo}="{valor}"' in _html(html)
    assert re.search(rf'name="{campo}" value="{valor}" aria-pressed="true"', html)
    corpo = html[html.index('<form method="post" action="' + PAGINA):]
    assert corpo.count('aria-pressed="true"') == 2 and corpo.count("Em uso") == 2       # uma barra e uma paleta


def test_a_barra_lateral_mostra_as_duas_amostras_com_as_areas_da_pessoa(logado):
    """25/12/2026, Levi: "não vi a personalização de barra lateral com o visual alternativo, tem que ter!"."""
    pag = logado.get(PAGINA).get_data(as_text=True)
    form = pag[pag.index('<form method="post" action="' + PAGINA):pag.index("</form>", pag.index('id="ps-paleta"'))]
    sempre, alternativo = form[:form.index('value="icones"')], form[form.index('value="icones"'):form.index('id="ps-paleta"')]
    assert "Visual padrão" in sempre and "Visual alternativo" in alternativo
    for amostra, simbolo in ((sempre, "ph ph-"), (alternativo, "ph-duotone ph-")):
        assert amostra.count(simbolo) == 6 and "Comando" in amostra and "COS" in amostra
    assert 'class="ps-vg">' in alternativo and 'class="ps-vg">' not in sempre            # só a alternativa mostra os grupos


def test_a_amostra_de_quem_tem_poucas_areas():
    uma = [{"id": "relatorios", "nome": "Relatórios", "icone": "file", "telas": [{"id": "x", "nome": "Central"}]}]
    a = P.amostra(uma)
    assert (a["aberta"], a["telas"], a["grupos"]) == ("relatorios", ["Central"], [])
    assert P.amostra([]) is None


def test_escolha_desconhecida(logado):
    assert logado.post(PAGINA, data={"paleta": "xadrez"}).status_code == 400
    assert logado.post(PAGINA).status_code == 400
    logado.set_cookie("nexus_paleta", '"><script>')
    logado.set_cookie("nexus_barra", "xadrez")
    assert "data-paleta" not in _html(logado.get("/").get_data(as_text=True))


def test_sem_login_e_o_cliente_nao_tem(app, cliente):
    assert cliente.get(PAGINA).status_code in (302, 401)
    with app.test_request_context("/", headers={"Cookie": "nexus_barra=icones; nexus_paleta=fria"}):
        from flask import session
        assert (P.tem(), P.barra(), P.paleta()) == (False, "lista", "grid")
        session["logado"] = True
        assert (P.tem(), P.barra(), P.paleta()) == (True, "icones", "fria")
        session["via"] = "cliente"
        assert (P.tem(), P.barra(), P.paleta()) == (False, "lista", "grid")


# ── a barra de ícones ──
def _itens(menu_html):
    return {t: re.findall(r'<li[^>]*><a href="([^"]+)"', corpo)
            for t, corpo in re.findall(r'data-torre="(\w+)".*?<ul[^>]*>(.*?)</ul>', menu_html, flags=re.S)}


def test_a_barra_de_icones_traz_as_mesmas_telas(logado):
    lista = _menu(logado.get("/").get_data(as_text=True))
    logado.set_cookie("nexus_barra", "icones")
    html = logado.get("/").get_data(as_text=True)
    icones = _menu(html)
    a, b = _itens(lista), _itens(icones)
    assert list(a) == list(b) and len(a) > 5
    for t in a:
        assert sorted(a[t]) == sorted(b[t]), t
    # o clique no símbolo leva à mesma tela nas duas
    primeira = re.compile(r'data-primeira="([^"]+)"')
    assert primeira.findall(lista) == primeira.findall(icones)
    assert "barra-icones.css" in html and 'data-grupo="Semana"' in icones


def test_todo_grupo_existe_e_nenhuma_tela_fica_de_fora():
    """O id errado num grupo sumiria em silêncio; a tela nova sem grupo cai em "Outras", e aqui se vê qual falta pôr."""
    torres = {t.id: t for t in descobrir_torres()}
    for tid, grupos in P.GRUPOS.items():
        ids = [i for _n, l in grupos for i in l]
        assert len(ids) == len(set(ids)), tid
        assert set(ids) <= {s.id for s in torres[tid].telas}, tid
    menu = montar_menu(list(torres.values()), None)
    P.agrupar(menu)
    assert [(t["id"], s["nome"]) for t in menu for s in t["telas"] if s.get("grupo") == "Outras"] == []


def test_a_tela_sem_grupo_nao_some():
    menu = [{"id": "pcm", "telas": [{"id": "nova"}, {"id": "gerar"}, {"id": "quadro"}]}]
    P.agrupar(menu)
    assert [(s["id"], s.get("grupo")) for s in menu[0]["telas"]] == [("quadro", "Semana"), ("gerar", None), ("nova", "Outras")]


# ── os números ──
def _com_numeros(monkeypatch, sino, dem):
    monkeypatch.setattr("nexus.casca._sino", lambda: sino)
    monkeypatch.setattr("nexus.casca._sino_demandas", lambda: dem)


DEM = {"n": 5, "criticos": 0, "itens": [], "n_demandas": 2, "com_demandas": True, "contestacoes": [], "n_contestacoes": 3}


def test_o_numero_na_area_e_na_tela_e_o_do_sino(logado, monkeypatch):
    _com_numeros(monkeypatch, None, DEM)
    m = _menu(logado.get("/t/engenharia/fmea").get_data(as_text=True))
    comando = m[m.index('data-torre="comando"'):]
    comando = comando[:comando.index("</details>")]
    resumo, lista = comando.split("</summary>")
    assert re.search(r'class="menu-conta"[^>]*>5<', resumo)                                  # a soma, na área
    assert re.search(r'>Caixa de entrada</a><b class="menu-conta"[^>]*>2<', lista)
    assert re.search(r'>Contestações</a><b class="menu-conta"[^>]*>3<', lista)
    assert m.count('class="menu-conta"') == 3                                                # e em mais nenhum lugar


def test_sem_nada_esperando_nao_ha_numero(logado, monkeypatch):
    _com_numeros(monkeypatch, None, None)
    assert "menu-conta" not in _menu(logado.get("/t/engenharia/fmea").get_data(as_text=True))


def test_a_caixa_soma_demandas_pedidos_e_mencoes():
    menu = [{"id": "comando", "telas": [{"id": "caixa-de-entrada"}, {"id": "insights"}]}, {"id": "pcm", "telas": [{"id": "quadro"}]}]
    P.contar(menu, {"n_pedidos": 1, "n_mencoes": 4, "n_avisos": 9, "n_perf": 7, "n_pts": 2}, DEM)
    # quem não vê as Contestações não as soma na área
    assert [s["conta"] for s in menu[0]["telas"]] == [7, 0] and (menu[0]["conta"], menu[1]["conta"]) == (7, 0)


# ── as paletas ──
def _blocos() -> dict:
    css = re.sub(r"/\*.*?\*/", "", (ESTATICO / "paletas.css").read_text(encoding="utf-8"), flags=re.S)
    out = {}
    for sel, corpo in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        primeiro = sel.strip().split(",")[0]
        out[(re.search(r'data-paleta="(\w+)"', primeiro).group(1), "claro" if "claro" in primeiro else "escuro")] = \
            {k: v.strip() for k, v in re.findall(r"--([\w-]+)\s*:\s*([^;]+);", corpo)}
    return out


def _bases():
    css = re.sub(r"/\*.*?\*/", "", (ESTATICO / "nexus.css").read_text(encoding="utf-8"), flags=re.S)
    esc = {k: v.strip() for k, v in PT._bloco(css, PT.SELETOR_ESCURO).items()}
    return {"escuro": esc, "claro": {**esc, **{k: v.strip() for k, v in PT._bloco(css, PT.SELETOR_CLARO).items()}}}


def test_toda_paleta_tem_os_dois_temas_e_os_mesmos_tokens():
    b = _blocos()
    assert set(b) == {(p[0], t) for p in P.PALETAS for t in ("escuro", "claro")}
    assert len({frozenset(v) for v in b.values()}) == 1


def test_nenhuma_paleta_mexe_no_semaforo_nem_nas_series():
    proibido = ("ok", "alerta", "severo", "critico", "erro", "info", "semcom", "serie", "calor", "laranja", "fogo", "lima", "papel", "foto")
    assert [k for k in next(iter(_blocos().values())) if k.startswith(proibido)] == []


def test_a_paleta_grid_e_a_do_nexus_css():
    b, bases = _blocos(), _bases()
    for tema in ("escuro", "claro"):
        assert b[("grid", tema)] == {k: bases[tema][k] for k in b[("grid", tema)]}, tema


@pytest.mark.parametrize("tema", ["escuro", "claro"])
@pytest.mark.parametrize("paleta", [p[0] for p in P.PALETAS if p[0] != "grid"])
def test_contraste_de_cada_paleta(paleta, tema):
    t = {**_bases()[tema], **_blocos()[(paleta, tema)]}
    pares = [(x, f) for x in ("tinta", "tinta-2", "mudo", "verde-texto") for f in ("fundo", "superficie", "superficie-2", "barra")]
    pares += [(x, f) for x in ("ok", "alerta", "severo", "critico", "info", "semcom") for f in ("fundo", "superficie", "superficie-2")]
    pares += [("sobre-verde", "verde"), ("sobre-verde", "verde-hover")]
    ruins = [(x, f, PT.contraste(t[x], t[f])) for x, f in pares if PT.contraste(t[x], t[f]) < 4.5]
    assert ruins == []


def test_nenhum_fundo_lilas():
    """Lilás é o vermelho e o azul acima do verde (`DESIGN.md`: "Nunca lilás")."""
    for (paleta, tema), t in _blocos().items():
        for nome in ("fundo", "superficie", "superficie-2", "superficie-3", "barra"):
            (r, g, b), _a = PT._rgb(t[nome])
            assert not (r > g + 4 and b > g + 4), (paleta, tema, nome)


def test_a_legenda_da_barra_aparece_em_toda_altura_de_tela():
    """25/12/2026: abaixo de 720 px de altura a folha escondia o nome da área, e o notebook do Levi a 100% caía nela: "só
    aparece os símbolos [...] tem que aparecer mesmo com a tela menor"."""
    import re
    from pathlib import Path
    css = (Path(__file__).resolve().parents[1] / "nexus/static/barra-icones.css").read_text(encoding="utf-8")
    baixas = re.split(r"@media \(min-width:821px\) and \(max-height:\d+px\)", re.sub(r"/\*.*?\*/", "", css, flags=re.S))[1:]
    assert len(baixas) >= 2
    for bloco in baixas:
        assert ">span" not in bloco and "clip-path" not in bloco and "display:none" not in bloco
