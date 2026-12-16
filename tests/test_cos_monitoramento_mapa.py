"""O mapa da aba Monitoramento do COS (16/12/2026): a etapa 2 do desenho do protótipo v4, aprovado pelo dono. A posição de
cada usina sai do cadastro do Nexus já no plano do mapa: o NÚMERO da coordenada nunca chega à página (a regra de
`nexus/performance/CLAUDE.md`). Coordenadas inventadas, com casas incomuns: se alguma aparecer no texto, o teste acha."""
import json
import re
import shutil
import subprocess

import pytest
from test_cos_monitoramento_v4 import STATIC, TEMPLATES, _limpa, ligada, tela  # noqa: F401  (fixtures)

from nexus.cos import mapa as MAPA
from nexus.performance.clima import usinas as CU

COORD = {"1": (-21.123457, -47.987653), "2": (-25.432187, -49.276541), "3": (-21.123457, -47.987653)}
CASAS = ("123457", "987653", "432187", "276541")


@pytest.fixture(autouse=True)
def _limpa_mapa():
    MAPA.limpar()
    yield
    MAPA.limpar()


def _usinas(*ids):
    return [CU.Usina(i, f"Usina {i}", "Cliente A", "SP", lat=COORD[i][0], lon=COORD[i][1]) for i in ids]


def test_o_plano_tem_uma_casa_e_o_brasil_cabe_nele():
    x, y = MAPA.plano(-21.123457, -47.987653)
    assert (x, y) == (round(x, 1), round(y, 1))
    assert all(len(str(abs(v)).split(".")[1]) <= 1 for v in (x, y))
    # os cantos do Brasil caem num quadro de ~ 40 x 42 graus em volta do meio (o enquadramento do JavaScript)
    for lat, lon in ((5.27, -60.2), (-33.75, -53.4), (-7.15, -34.8), (-9.4, -73.9)):
        px, py = MAPA.plano(lat, lon)
        assert abs(px) <= 21 * MAPA.ESCALA and abs(py) <= 22 * MAPA.ESCALA


def test_o_codigo_curto_casa_o_cartao_com_o_cadastro():
    assert MAPA.curto("THPN-ALT100") == "ALT100" and MAPA.curto("alt100 ") == "ALT100" and MAPA.curto(None) == ""


def test_as_posicoes_pelo_codigo_curto_e_o_repetido_fica_com_a_primeira():
    pos = MAPA.posicoes_das_usinas(_usinas("1", "2", "3"), {"1": "THPN-UM100", "2": "DOIS100", "3": "UM100"})
    assert set(pos) == {"UM100", "DOIS100"} and pos["UM100"] == MAPA.plano(*COORD["1"])
    # sem código no cadastro, a usina não tem como ser achada pelo cartão: fica de fora
    assert MAPA.posicoes_das_usinas(_usinas("1"), {"1": ""}) == {}
    texto = repr(pos)
    for n in CASAS:
        assert n not in texto


@pytest.fixture
def com_cadastro(monkeypatch):
    cad = CU.Cadastro(usinas=_usinas("1", "2"), sem_coordenada=[CU.Usina("9", "Sem lugar", "Cliente B")],
                      fora_do_brasil=[], em_operacao=3)
    monkeypatch.setattr(CU, "do_app", lambda: cad)
    monkeypatch.setattr(MAPA, "codigos_do_cadastro", lambda: {"1": "THPN-UM100", "2": "EX-TRES100", "9": "EX-DOIS100"})


def _cartao(html: str, codigo: str) -> str:
    """A abertura do cartão da usina (o <article>), não o item da lista "Atenção agora", que tem o mesmo código."""
    achados = re.findall(r'<article class="cos-mon-u[^>]*data-codigo="%s"[^>]*>' % re.escape(codigo), html)
    assert len(achados) == 1, achados
    return achados[0]


def test_o_mapa_entra_na_aba_com_a_posicao_de_cada_cartao_e_nenhuma_coordenada(tela, com_cadastro):
    html = tela.get("/t/cos/monitoramento").get_data(as_text=True)
    assert 'class="cn-seg mv-modo"' in html and 'data-modo="mapa"' in html and 'id="mv-mapa"' in html
    assert "cos/monitoramento-v4-mapa.js" in html and "cos/mapa-brasil.json" in html
    x, y = MAPA.plano(*COORD["2"])
    # o cartão da Usina Exemplo Três (EX-TRES100) leva a posição; o da Dois (sem coordenada no cadastro), não; e a
    # lista "Atenção agora" não leva nenhuma (o mapa só lê o cartão)
    assert f'data-px="{x}" data-py="{y}"' in _cartao(html, "EX-TRES100")
    assert "data-px" not in _cartao(html, "EX-DOIS100")
    assert all("data-px" not in li for li in re.findall(r'<li class="cos-mon-at-i[^>]*>', html))
    for n in CASAS:
        assert n not in html                                                # a coordenada nunca vira texto
    # a troca de 30 s leva a posição junto (o mapa acompanha o corpo novo)
    parcial = json.loads(tela.get("/t/cos/monitoramento?parcial=1").get_data(as_text=True))["html"]
    assert f'data-px="{x}" data-py="{y}"' in parcial


def test_sem_o_cadastro_o_mapa_nao_entra_e_a_grade_fica_igual(tela, monkeypatch):
    def sem():
        raise CU.SemCadastro("teste sem cadastro")
    monkeypatch.setattr(CU, "do_app", sem)
    html = tela.get("/t/cos/monitoramento").get_data(as_text=True)
    assert 'data-modo="mapa"' not in html and 'id="mv-mapa"' not in html and "monitoramento-v4-mapa.js" not in html
    assert "data-px" not in html and 'class="cos-mon-faixa"' in html
    assert "teste sem cadastro" not in html                                 # o motivo fica no servidor, não na página


def test_o_videowall_nao_tem_mapa(tela, com_cadastro):
    tv = tela.get("/t/cos/monitoramento?tv=1").get_data(as_text=True)
    assert "mv-mapa" not in tv and "data-px" not in tv


def test_o_contorno_e_so_geografia_publica():
    g = json.loads((STATIC / "cos" / "mapa-brasil.json").read_text(encoding="utf-8"))
    assert set(g) == {"fonte", "ufs", "viz"}
    assert len(g["ufs"]) == 27 and {u["s"] for u in g["ufs"]} >= {"CE", "SP", "PR", "AM", "DF"}
    # só contorno: cada estado é sigla e anéis, cada vizinho é um anel de pontos; nenhuma usina
    assert all(set(u) == {"s", "r"} for u in g["ufs"])
    assert all(isinstance(r, list) and all(len(p) == 2 for p in r) for r in g["viz"])


def test_o_javascript_do_mapa_le_a_posicao_do_cartao_e_nao_mexe_fora_da_aba():
    js = (STATIC / "cos" / "monitoramento-v4-mapa.js").read_text(encoding="utf-8")
    assert 'getAttribute("data-px")' in js and 'getAttribute("data-py")' in js
    assert "D.coords" not in js and "lat: co" not in js                    # nada de coordenada de usina no navegador
    assert "document.body.appendChild" not in js and "RAIZ.classList" not in js
    assert 'ESCOPO.classList.toggle("mv-modo-mapa"' in js
    # o único pedido é o contorno, do static
    assert js.count("fetch(") == 1 and 'wrap.getAttribute("data-contorno")' in js
    # o plano é o do servidor (nexus/cos/mapa.py): as três constantes batem
    assert f"var ESCALA = {MAPA.ESCALA:g};" in js and f"LNG0 = {MAPA.LNG0:g}," in js
    assert "M0 = (merc(5.3) + merc(-33.8)) / 2" in js
    # o painel ordena pelos selos da troca, que o monitoramento-v4.js expõe
    v4 = (STATIC / "cos" / "monitoramento-v4.js").read_text(encoding="utf-8")
    assert "window.NexusCosSelos = selos;" in v4 and "window.NexusCosMapa" in v4


def test_o_mapa_so_carrega_na_aba_monitoramento():
    quem = [p.name for p in TEMPLATES.rglob("*.html") if "monitoramento-v4-mapa" in p.read_text(encoding="utf-8")]
    assert quem == ["monitoramento.html"]
    css = (STATIC / "cos" / "monitoramento-v4.css").read_text(encoding="utf-8")
    assert not re.search(r"(^|[}\s,])(html|body)\b[^{]*\{", css)


@pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
def test_o_script_do_mapa_abre_no_node():
    r = subprocess.run(["node", "--check", str(STATIC / "cos" / "monitoramento-v4-mapa.js")],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
