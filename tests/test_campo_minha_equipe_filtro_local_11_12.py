"""Minha equipe: os filtros (equipe, usina e busca) filtram na hora, no navegador, sem recarregar a página (11/12/2026).

Levi, 11/12/2026: "Em visão do responsável > Equipe: Os filtros recarregam a página ao invés de só mostrar os dados
filtrados, corrija!"

O que estes testes seguram:
- a página leva TODOS os dados do responsável (as usinas dele) e o filtro do endereço esconde, com o atributo `hidden`,
  o que não passa: sem JavaScript ela abre como antes (o formulário GET), e o navegador estreita OU alarga o filtro sem
  pedir nada ao servidor (a página aberta com uma equipe tem também as outras, escondidas);
- cada parte filtrável leva o que o filtro precisa (`data-usina-id`, `data-equipe`, `data-busca`, e `data-h` com as
  horas), em todas as partes: o kanban com as anotações, o "Não couberam", os blocos e a tabela do Fora;
- a regra do JS (`static/minha-equipe-filtro.js`, rodado no node) é a MESMA do servidor (`campo.minha_equipe.passa`):
  os mesmos casos de busca, equipe e usina dão o mesmo resultado, e as horas saem com a mesma soma e o mesmo
  arredondamento;
- os números saem do que ficou à vista, e os links e os formulários de volta levam o filtro (o JS os troca na hora).

Fixtures: as da Minha equipe (`pagina`: Ciclano Chefe é o Responsável O&M da Altair, usina 1, e da Brodowski 1, usina 2;
a Brodowski 1 tem a equipe SP Norte 02 no PCM). Nomes de mentira (repositório público)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from test_campo_minha_equipe_01_12 import motivos  # noqa: F401  (fixture)
from test_campo_minha_equipe_30_11 import CICLANO, URL, _html, _visivel, pagina  # noqa: F401  (fixture)
from test_campo_minha_equipe_notas_01_12 import BELTRANO, _salvar, gravador, relogio  # noqa: F401  (fixtures)
from test_campo_minha_equipe_rodada3_01_12 import gestao_com_atrasadas  # noqa: F401  (fixture)
from test_campo_minha_equipe_rodada4_01_12 import com_criacao  # noqa: F401  (fixture)
from test_campo_responsaveis import _responsavel, banco, tela  # noqa: F401  (fixtures)

from nexus.campo import minha_equipe as ME
from nexus.pcm import quadro as Q
from nexus.torres.campo import minha_equipe_tela as MET

RAIZ = Path(__file__).resolve().parents[1]
JS_REGRA = RAIZ / "nexus" / "static" / "minha-equipe-filtro.js"
JS_PAGINA = RAIZ / "nexus" / "static" / "minha-equipe.js"
TEMPLATE = RAIZ / "nexus" / "torres" / "campo" / "templates" / "campo" / "minha_equipe.html"


@pytest.fixture(autouse=True)
def _copia_limpa(monkeypatch):
    """A cópia curta das tarefas sem usina do cadastro (o aviso do administrador) é uma por processo."""
    monkeypatch.setattr(MET, "_SEM_USINA", {"n": 0, "semana": "", "dia": None, "hora": ""}, raising=False)


def _tags(html, padrao):
    """As tags de abertura que casam com `padrao` (uma expressão sobre a tag inteira)."""
    return re.findall(r"<[a-z]+\b[^>]*" + padrao + r"[^>]*>", html)


def _attr(tag, nome):
    m = re.search(r'\s' + nome + r'="([^"]*)"', tag)
    return m.group(1) if m else None


def _cartoes(html):
    """{OS: a tag de abertura do cartão do kanban}."""
    return {_attr(t, "data-os"): t for t in _tags(html, r'\sdata-cartao="')}


def _linhas(html, kind, tag):
    """{OS: a tag de abertura} das linhas `kind` de um bloco (`li`) ou do Fora (`tr`), pelo "OS N" do conteúdo."""
    achadas = re.findall(r"(<" + tag + r'\b[^>]*data-me-f="' + kind + r'"[^>]*>)(.*?)</' + tag + ">", html, re.S)
    return {re.search(r"OS (\d+)", corpo).group(1): abre for abre, corpo in achadas}


def _coluna(html, dia):
    quadro = html.split('<div class="q-quadro"', 1)[1]
    return dict(re.findall(r'<section class="q-col" data-dia="(\w+)"(.*?)</section>', quadro, re.S))[dia]


# ── 1. a regra do navegador é a do servidor ──────────────────────────────────────────────────────────────────────────
RODAR = r"""
const F = require(process.argv[1]);
const c = JSON.parse(process.argv[2]);
process.stdout.write(JSON.stringify({
  chave: c.textos.map(F.chave),
  termo: c.buscas.map(F.termo),
  filtro: c.filtros.map(function (x) { return F.filtro(x[0], x[1], x[2]); }),
  passa: c.casos.map(function (x) { return F.passa(x[0], F.filtro(x[1][0], x[1][1], x[1][2])); }),
  dia: c.horas.map(F.horasDoDia),
  faixa: c.horas.map(F.horasDaFaixa)
}));
"""

TEXTOS = ["SP Norte 02", "  sp   NORTE 02 ", "Coração 1", "ﬁbra ótica", "Usina nº 3", "São João · 2",
          "TÉCNICO\tde\ncampo", "emoji 🌞 sol", "\x1cseparador\x1f", "", "Thopen - Altair 1 - SP", "ÇÃÕ ü"]
BUSCAS = ["  Fusível ", "19540", "x" * 200 + "fim", "Altair 1", "", "   ", "THPN-ALT", "norte  02"]


def _elementos():
    """Os elementos como a página os marca: as equipes (a chave), a usina e o texto de busca (None = a busca não vale
    nele, como nas OS pausadas, no Backlog, no Fora da programação e nas anotações)."""
    return [
        {"eq": ["sp norte 01"], "us": 1, "busca": ME.chave("19533 Thopen - Altair 1 - SP Tarefa 19533 SP Norte 01 THPN-ALT100")},
        {"eq": ["sp norte 02"], "us": 2, "busca": ME.chave("19541 Thopen - Brodowski 1 - SP Troca do fusível SP Norte 02")},
        {"eq": ["sp norte 01", "sp norte 02"], "us": 2, "busca": None},
        {"eq": [], "us": None, "busca": None},
        {"eq": [], "us": 1, "busca": ME.chave("19600 Altair sem equipe")},
    ]


FILTROS = [([], None, ""), (["SP Norte 02"], None, ""), (["sp norte 02 "], None, ""), ([], 1, ""), ([], 2, ""),
           ([], None, "altair"), ([], None, "  FUSÍVEL"), (["SP Norte 01"], 2, ""), (["SP Norte 01", "SP Norte 02"], None, "tarefa"),
           ([], None, "THPN-ALT"), (["Equipe Fantasma"], None, ""), ([], 9, ""), (["SP Norte 01"], 1, "19533"),
           ([], None, "norte   01")]
HORAS = [[2.5, 1.0], [0.25, 2.0], [0.1, 0.2], [1.05], [2.25], [0.15], [3.0, 1.5, 0.75], [], [0.1, 0.1, 0.1],
         [1 / 3, 1 / 3, 1 / 3], [0.35], [2.45, 0.1], [12.0], [0.05], [7.75, 0.5, 0.25]]


@pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
def test_a_regra_do_js_bate_com_a_do_servidor():
    """Os mesmos casos de equipe (a grafia do cadastro, sem acento e sem caixa), de usina (a do cadastro) e de busca (a do
    Quadro: OS, usina, tarefa, equipe e código do ativo, sem acento e sem caixa, até 160 caracteres) no servidor e no
    navegador; e as horas do dia e da faixa do "Não couberam" com a mesma soma e o mesmo arredondamento."""
    casos = [[el, f] for el in _elementos() for f in FILTROS]
    cena = {"textos": TEXTOS, "buscas": BUSCAS, "filtros": FILTROS, "casos": casos, "horas": HORAS}
    r = subprocess.run(["node", "-e", RODAR, str(JS_REGRA), json.dumps(cena)], capture_output=True, text=True,
                       encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    js = json.loads(r.stdout)
    assert js["chave"] == [ME.chave(t) for t in TEXTOS]
    assert js["termo"] == [ME.filtro([], None, b)["q"] for b in BUSCAS]
    assert js["filtro"] == [ME.filtro(*f) for f in FILTROS]
    py = [ME.passa(el, ME.filtro(*f)) for el, f in casos]
    assert js["passa"] == py
    # os casos dizem alguma coisa: a regra esconde e mostra
    assert any(py) and not all(py)
    assert js["dia"] == [Q._horas(sum(h)) for h in HORAS]
    assert js["faixa"] == [("%.1f" % round(sum(h), 1)).replace(".", ",") + " h" for h in HORAS]


def test_a_regra_do_servidor():
    """A régua: a usina pelo id do cadastro; a equipe por qualquer uma das do elemento, sem acento e sem caixa; a busca
    por pedaço do texto, sem acento e sem caixa, só onde ela vale (`busca` None: pausadas, Backlog, Fora e anotações)."""
    el = _elementos()
    cartao, bloco, nota = el[0], el[2], el[3]
    assert ME.passa(cartao, ME.filtro(["SP NORTE 01"], None, ""))
    assert not ME.passa(cartao, ME.filtro(["SP Norte 02"], None, ""))
    assert ME.passa(bloco, ME.filtro(["SP Norte 01"], None, "")) and ME.passa(bloco, ME.filtro(["SP Norte 02"], None, ""))
    assert ME.passa(cartao, ME.filtro([], 1, "")) and not ME.passa(cartao, ME.filtro([], 2, ""))
    assert ME.passa(cartao, ME.filtro([], None, "altair 1 - sp")) and not ME.passa(cartao, ME.filtro([], None, "coração"))
    assert ME.passa(bloco, ME.filtro([], None, "qualquer coisa"))          # a busca não vale no bloco
    assert not ME.passa(nota, ME.filtro([], 1, "")) and not ME.passa(nota, ME.filtro(["SP Norte 01"], None, ""))
    assert ME.passa(nota, ME.filtro([], None, "")) and ME.passa(nota, ME.filtro([], None, "portão"))
    # a busca como o servidor a lê: sem os espaços das pontas e até 160 caracteres
    assert ME.filtro([], None, "  Fusível  ")["q"] == "fusivel" and len(ME.filtro([], None, "x" * 300)["q"]) == 160


# ── 2. a página leva tudo, com o que não passa escondido ────────────────────────────────────────────────────────────
def test_os_atributos_estao_no_html(motivos, gestao_com_atrasadas, logado):
    html = _html(logado, responsavel=CICLANO)
    # o kanban: cada cartão com a usina do cadastro, a equipe (a chave), o texto de busca e as horas
    c = _cartoes(html)
    assert set(c) == {"19533", "19540", "19541", "19542"}
    t = c["19533"]
    assert _attr(t, "data-usina-id") == "1" and _attr(t, "data-equipe") == "sp norte 01"
    assert _attr(t, "data-busca") == ME.chave("19533 Thopen - Altair 1 - SP Tarefa 19533 SP Norte 01 THPN-ALT100-INVR1")
    assert _attr(t, "data-h") == "3.0" and _attr(c["19541"], "data-equipe") == "sp norte 02"
    assert all(" hidden" not in x for x in c.values())
    # o "Não couberam": a busca do Quadro das pendentes (sem o código do ativo) e as horas
    p = _tags(html, r'\sdata-pend="')
    assert len(p) == 1 and _attr(p[0], "data-usina-id") == "1" and _attr(p[0], "data-equipe") == "sp norte 01"
    assert _attr(p[0], "data-busca") == ME.chave("19600 Thopen - Altair 1 - SP Troca do fusível SP Norte 01")
    assert _attr(p[0], "data-h") == "2.5"
    # os blocos e o Fora: a usina e as equipes da usina (a do cadastro e as que ela tem na semana do PCM); a busca só nas
    # Tarefas atrasadas (as pausadas, o Backlog e o Fora não a seguem, como no servidor)
    for kind in ("pausada", "atrasada", "backlog", "fora"):
        tags = _tags(html, r'\sdata-me-f="' + kind + '"')
        assert tags, kind
        assert all(_attr(x, "data-usina-id") in ("1", "2") and _attr(x, "data-equipe") for x in tags), kind
        assert all((_attr(x, "data-busca") is not None) == (kind == "atrasada") for x in tags), kind
    atr = _linhas(html, "atrasada", "li")
    assert _attr(atr["19010"], "data-busca") == ME.chave("19010 Thopen - Altair 1 - SP Altair Tarefa 19010 SP Norte 01")
    # o Fora da Brodowski 1 (SP Norte 02 no PCM) leva as duas equipes da usina
    fora = _linhas(html, "fora", "tr")
    assert set(_attr(fora["19541"], "data-equipe").split("|")) >= {"sp norte 02"}
    # o estado do filtro e o que o JS precisa para refazer os números e os links
    cfg = json.loads(html.split('id="me-filtro">', 1)[1].split("</script>", 1)[0])
    assert cfg["equipes"] == [] and cfg["usina"] == "" and cfg["usina_id"] is None and cfg["q"] == ""
    assert cfg["teto"] == Q.TETO_CARTOES and cfg["teto_pend"] == Q.TETO_PENDENTES and cfg["todos"] is False
    assert ["Altair", 1] in cfg["usinas"] and ["Brodowski 1", 2] in cfg["usinas"]
    assert cfg["quadro"] == "/t/pcm/quadro?semana=2026-W41"
    # a regra do filtro mora num arquivo próprio, carregado antes da página
    assert html.index("minha-equipe-filtro.js") < html.index("minha-equipe.js")


def test_a_criada_apos_o_plano_vai_no_cartao(com_criacao, logado):
    c = _cartoes(_html(logado, responsavel=CICLANO))
    assert all(re.search(r"\sdata-nova[\s>]", c[o]) for o in ("19533", "19540"))
    assert not any(re.search(r"\sdata-nova[\s>]", c[o]) for o in ("19541", "19542"))


def test_a_pagina_com_a_equipe_leva_as_outras_escondidas(motivos, logado):
    """Aberta com a SP Norte 02 (um link, o recarregar, a volta do Gravar), a página tem também as tarefas das outras
    equipes: o navegador alarga o filtro sem pedir nada. O que a pessoa vê é o de antes."""
    html = _html(logado, responsavel=CICLANO, equipe="SP Norte 02")
    c = _cartoes(html)
    assert set(c) == {"19533", "19540", "19541", "19542"}
    assert {o for o, t in c.items() if " hidden" not in t} == {"19541", "19542"}
    vis = _visivel(html)
    assert vis.count("data-cartao=") == 2
    # os números do dia são os do que está à vista: a segunda com a 19542 (2 h), a terça vazia, a quarta com a 19541
    seg, ter = _visivel(_coluna(html, "seg")), _visivel(_coluna(html, "ter"))
    assert '<b class="gc-num">1</b> <span class="q-col-un">tarefa</span>' in seg and "2 h programadas" in seg
    assert '<b class="gc-num">0</b> <span class="q-col-un">tarefas</span>' in ter and "0 h programadas" in ter
    assert "Nenhuma tarefa com esses filtros." in ter and "Nenhuma tarefa com esses filtros." not in seg
    # o "Não couberam" (a 19600 é da SP Norte 01) fica na página, escondido, e o Fora só com a da Brodowski 1
    assert 'data-pend="' in html and 'class="me-nc"' not in vis and "Não couberam na semana" not in vis
    fora = vis.split('<section class="me-fora"', 1)[1]
    assert "OS 19541" in fora and "OS 19540" not in fora and "OS 19540" in html.split('<section class="me-fora"', 1)[1]
    assert '<b class="gc-num">1</b> <span class="me-n-un">tarefa</span>' in fora.split("</header>", 1)[0]


def test_a_usina_nao_tira_os_dias_do_kanban(pagina, logado):
    """Com a usina escolhida, os dias do kanban seguem os da semana dele (como já era com a equipe): o dia sem tarefa da
    usina diz "Nenhuma tarefa com esses filtros." em vez de sumir. Assim o navegador troca a usina sem redesenhar a
    semana, e com ou sem JavaScript a página é a mesma."""
    html = _html(logado, responsavel=CICLANO, usina="Altair")
    assert re.findall(r'<section class="q-col" data-dia="(\w+)"', html) == ["seg", "ter", "qua"]
    qua = _visivel(_coluna(html, "qua"))
    assert "Nenhuma tarefa com esses filtros." in qua and 'data-cartao="' not in qua
    assert _visivel(html).count("data-cartao=") == 2


def test_a_busca_esconde_e_a_linha_de_quantas_segue(pagina, logado):
    html = _html(logado, responsavel=CICLANO, q="fusível")
    vis = _visivel(html)
    assert vis.count("data-cartao=") == 0 and "OS 19600" in vis           # a pendente com "Troca do fusível" fica
    assert '<b class="gc-num">0</b> de 4 tarefas com a busca "fusível"' in vis
    assert "1 tarefa de 1 usina · 2,5 h" in vis


def test_o_mostrar_todas_conta_so_o_que_passa(pagina, logado, monkeypatch):
    """O teto de cartões por dia (`Q.TETO_CARTOES`) vale sobre o que passa no filtro, como no servidor de antes: com a SP
    Norte 02, a segunda tem só a 19542 e nada fica de fora."""
    monkeypatch.setattr(Q, "TETO_CARTOES", 1)
    html = _html(logado, responsavel=CICLANO)
    seg = _visivel(_coluna(html, "seg"))
    assert seg.count("data-cartao=") == 1 and "+1 tarefa não exibida · mostrar todas" in seg
    seg = _visivel(_coluna(_html(logado, responsavel=CICLANO, equipe="SP Norte 02"), "seg"))
    assert seg.count("data-cartao=") == 1 and "não exibida" not in seg
    # com o "mostrar todas", todas
    seg = _visivel(_coluna(_html(logado, responsavel=CICLANO, todos="1"), "seg"))
    assert seg.count("data-cartao=") == 2 and "não exibida" not in seg


# ── 3. as anotações seguem a usina e a equipe da nota ────────────────────────────────────────────────────────────────
def test_as_anotacoes_seguem_a_usina_e_a_equipe(pagina, cliente, banco, relogio, gravador):
    _responsavel(cliente, *BELTRANO)
    assert _salvar(cliente, usina="Altair", equipe="SP Norte 01", titulo="Nota da Altair").status_code == 303
    assert _salvar(cliente, usina="Brodowski 1", equipe="SP Norte 02", titulo="Nota da Brodowski").status_code == 303
    assert _salvar(cliente, usina="", equipe="", titulo="Nota solta").status_code == 303
    # as do kanban (o lembrete do turno, no cabeçalho, também abre a nota, mas não é filtrado: é o de agora)
    notas = {re.search(r'aria-label="Anotação: ([^,"]+)', t).group(1): t
             for t in _tags(_html(cliente, responsavel=CICLANO), r'\sdata-me-f="nota"')}
    assert set(notas) == {"Nota da Altair", "Nota da Brodowski", "Nota solta"}
    assert _attr(notas["Nota da Altair"], "data-usina-id") == "1"
    assert _attr(notas["Nota da Altair"], "data-equipe") == "sp norte 01"
    assert _attr(notas["Nota solta"], "data-usina-id") == "" and _attr(notas["Nota solta"], "data-equipe") == ""
    assert all(" hidden" not in t for t in notas.values())

    def vistas(**q):
        vis = _visivel(_html(cliente, responsavel=CICLANO, **q))
        return {n for n in notas if f"Anotação: {n}" in vis}
    assert vistas(equipe="SP Norte 02") == {"Nota da Brodowski"}
    assert vistas(usina="Altair") == {"Nota da Altair"}
    # a busca não vale na anotação (ela não tem OS): segue à vista
    assert vistas(q="19540") == {"Nota da Altair", "Nota da Brodowski", "Nota solta"}


# ── 4. o formulário sem JavaScript e os links que levam o filtro ─────────────────────────────────────────────────────
def test_o_formulario_sem_js_segue(pagina, logado):
    html = _html(logado, responsavel=CICLANO, equipe="SP Norte 02", q="1954")
    form = html.split("data-me-filtros", 1)[1].split("</form>", 1)[0]
    assert html.split("data-me-filtros", 1)[0].rsplit("<form", 1)[1].count('method="get"') == 1
    assert 'action="/t/campo/responsaveis/equipe"' in html.split("data-me-filtros", 1)[0].rsplit("<form", 1)[1]
    assert 'name="q" value="1954"' in form and 'name="equipe" data-lista="me-equipes" value="SP Norte 02"' in form
    assert 'name="usina" data-lista="me-usinas" value=""' in form and 'type="submit" class="fo-btn fo-aplicar"' in form
    # sem JavaScript o navegador esconde o que tem `hidden`; a regra do CSS garante (a classe do cartão não o desfaz)
    css = (RAIZ / "nexus" / "static" / "campo.css").read_text(encoding="utf-8")
    assert ".me-pagina [hidden]{display:none !important}" in css
    vis = _visivel(html)
    # as duas da SP Norte 02 têm "1954" no número: a busca não estreita a equipe, e a linha "N de M" não aparece
    assert vis.count("data-cartao=") == 2 and "me-conta" not in vis
    assert _visivel(_html(logado, responsavel=CICLANO, equipe="SP Norte 02", q="19541")).count("data-cartao=") == 1


def test_os_links_e_as_voltas_levam_o_filtro(motivos, logado):
    html = _html(logado, responsavel=CICLANO, equipe=["SP Norte 01", "SP Norte 02"], usina="Altair", q="19")
    # os formulários de volta (o "Voltar para a programação", as anotações) com o filtro inteiro, a equipe junta pelo "|"
    # do Quadro (o `f.get` do servidor lê só o primeiro de dois campos com o mesmo nome)
    voltas = re.findall(r"<form\b[^>]*data-me-volta[^>]*>(.*?)</form>", html, re.S)
    assert voltas
    for f in voltas:
        assert f.count('name="v_equipe"') == 1 and 'name="v_equipe" value="SP Norte 01|SP Norte 02"' in f
        assert 'name="v_usina" value="Altair"' in f and 'name="v_q" value="19"' in f
    # o Gravar da fila volta com a equipe e a busca
    fila = html.split('class="q-fila-form"', 1)[1].split("</form>", 1)[0]
    assert 'name="f_equipe" value="SP Norte 01|SP Norte 02"' in fila and 'name="f_q" value="19"' in fila
    # o "Abrir no Quadro da semana": o JS troca as equipes dele pelas escolhidas
    assert re.search(r'<a [^>]*data-me-quadro[^>]*href="/t/pcm/quadro\?semana=2026-W41&amp;equipe=SP\+Norte\+01&amp;'
                     r'equipe=SP\+Norte\+02"', html) or re.search(
        r'<a [^>]*href="/t/pcm/quadro\?semana=2026-W41&amp;equipe=SP\+Norte\+01&amp;equipe=SP\+Norte\+02"[^>]*data-me-quadro',
        html)


def test_o_js_filtra_sem_recarregar():
    """O que o navegador faz (a prova da tela foi no Edge sem janela): o filtro esconde e mostra ali mesmo, com a URL
    acompanhando pelo `history.replaceState`; nada de `location.assign` nem de enviar o formulário."""
    js = JS_PAGINA.read_text(encoding="utf-8")
    assert "location.assign" not in js and "history.replaceState" in js
    assert "MinhaEquipeFiltro" in js and "data-me-f" in js and "data-me-volta" in js and "data-me-quadro" in js
    regra = JS_REGRA.read_text(encoding="utf-8")
    assert "module.exports" in regra and "NFKD" in regra
    tpl = TEMPLATE.read_text(encoding="utf-8")
    assert tpl.index("minha-equipe-filtro.js") < tpl.index("filename='minha-equipe.js'")
