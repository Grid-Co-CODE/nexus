"""O zoom da foto aberta no card da OS (16/12/2026). Levi: "quando abrir foto em anexo, tanto em subtarefas quanto dentro
da própria OS, eu quero que seja possível dar zoom ... dá um clique zoom, dá outro clique e já tira o zoom". As fotos das
subtarefas (a galeria) e as da aba Anexos da OS abrem no mesmo visor do os_acoes.js; a conta do zoom é pura e roda aqui
no node, com uma página de mentira:
- o clique aproxima 2,5× e o ponto clicado fica embaixo do cursor; o 2º clique volta à foto inteira;
- a foto aproximada nunca deixa buraco escuro de um lado (anda só até a borda encostar);
- o − e o + andam pela escada 100 → 150 → 200 → 250 → 300 → 400 → 600%, entre 100% e 600%;
- a barra do visor tem o − / 100% / + e as teclas - + 0."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "nexus/torres/oscreator/os_creator/os_web/static/os_acoes.js"

PAGINA = r"""
const fs = require('fs');
const nada = () => {};
global.window = {addEventListener: nada};
global.document = {addEventListener: nada, readyState: 'complete', querySelectorAll: () => []};
global.location = {origin: 'http://x'};
new Function(fs.readFileSync(process.argv[1], 'utf8'))();
const Z = window.OsAcoes;
const foto = {w: 800, h: 600}, caixa = {w: 1000, h: 600};
const r = {};
r.clique_centro = Z.cliqueZoom({s: 1, x: 0, y: 0}, 0, 0, foto, caixa);
r.clique_canto = Z.cliqueZoom({s: 1, x: 0, y: 0}, 300, 200, foto, caixa);
r.clique_volta = Z.cliqueZoom(r.clique_canto, 10, 10, foto, caixa);
r.longe_demais = Z.prenderZoom({s: 2, x: 5000, y: -5000}, foto, caixa);
r.pequena = Z.prenderZoom({s: 1.1, x: 40, y: 0}, {w: 300, h: 200}, caixa);
r.sobe = [1, 1.2, 2, 2.5, 4, 6].map((s) => Z.passoZoom(s, 1));
r.desce = [6, 4, 2.6, 2, 1.5, 1].map((s) => Z.passoZoom(s, -1));
r.teto = Z.zoomNoPonto({s: 1, x: 0, y: 0}, 50, 0, 0, foto, caixa).s;
r.piso = Z.zoomNoPonto({s: 3, x: 100, y: 50}, 0.2, 0, 0, foto, caixa);
r.rotulo = [1, 2.5, 1.234].map(Z.rotuloZoom);
console.log(JSON.stringify(r));
"""


@pytest.fixture(scope="module")
def r():
    if not shutil.which("node"):
        pytest.skip("sem node nesta máquina")
    p = subprocess.run(["node", "-e", PAGINA, str(JS)], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def test_o_clique_aproxima_no_ponto_clicado(r):
    assert r["clique_centro"] == {"s": 2.5, "x": 0, "y": 0}
    # o ponto 300 px à direita do centro fica onde estava: 300 - 2,5 × 300 = -450 (e 200 - 2,5 × 200 = -300)
    c = r["clique_canto"]
    assert c["s"] == 2.5 and c["x"] == pytest.approx(-450) and c["y"] == pytest.approx(-300)


def test_o_segundo_clique_volta_a_foto_inteira(r):
    assert r["clique_volta"] == {"s": 1, "x": 0, "y": 0}


def test_a_foto_aproximada_nao_deixa_buraco(r):
    # 800 × 2 = 1600 na caixa de 1000: anda no máximo 300 para cada lado; 600 × 2 = 1200 na de 600: 300
    assert r["longe_demais"] == {"s": 2, "x": 300, "y": -300}
    # a foto pequena que, aproximada, ainda cabe na caixa fica no centro
    assert r["pequena"] == {"s": 1.1, "x": 0, "y": 0}


def test_a_escada_do_menos_e_do_mais(r):
    assert r["sobe"] == [1.5, 1.5, 2.5, 3, 6, 6]
    assert r["desce"] == [4, 3, 2.5, 1.5, 1, 1]
    assert r["teto"] == 6
    assert r["piso"] == {"s": 1, "x": 0, "y": 0}
    assert r["rotulo"] == ["100%", "250%", "123%"]


def test_o_visor_tem_a_barra_do_zoom_e_as_teclas():
    js = JS.read_text(encoding="utf-8")
    for pedaco in ('data-v="menos"', 'data-v="ajustar"', 'data-v="mais"', "visor.zoomTecla(e.key)",
                   "cliqueZoom(z, e.clientX - m.caixa.cx", "'wheel'", "pointerdown"):
        assert pedaco in js, pedaco
    css = (JS.parent / "os_acoes.css").read_text(encoding="utf-8")
    assert "cursor:zoom-in" in css and "cursor:zoom-out" in css and "touch-action:none" in css
