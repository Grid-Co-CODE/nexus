"""Validação de dados (09/12/2026). Levi, depois da rodada das ETMs: "E aí eu quero que essas tabelas sejam exportáveis para
Excel, certo? As tabelas das ETMs, de satélite. Ou que possa dê para selecionar e já copiar para colar logo, que nem é na
parte de coletas da performance. E a gente deixa tudo junto porque eu quero unir ETMs e coletas e montar um chamado
validação de dados."

Provas: um item só no menu da Performance, que acende nas abas das duas telas; as telas Coletas e ETMs seguem com as marcas
de antes (quem tem uma vê o item e só as abas dela); a barra das cinco abas; as tabelas das ETMs com o copiar e o Excel; o
.xlsx do servidor (número como número, data como data, centralizado, texto que parece fórmula fica texto)."""
import io
import json
import re
import shutil
import subprocess
from pathlib import Path

import openpyxl
import pytest

from nexus.auth import setor_telas as ST
from nexus.performance import tabela_xlsx as TX
from test_campo_visao import banco  # noqa: F401  (fixture)
from test_setor_telas import ADMINISTRADOR, BIA, _como, _salvar, setores  # noqa: F401  (fixtures)

RAIZ = Path(__file__).resolve().parents[1]
TPL = RAIZ / "nexus/torres/performance/templates/performance"
SAME = {"Sec-Fetch-Site": "same-origin"}
PLANILHA = "/t/performance/validacao/planilha"


def _so(monkeypatch, *telas):
    """A sessão vê só estas telas (e a de fora de cada uma, como no acesso de verdade)."""
    def acesso():
        return {"tudo": False, "telas": ST.com_as_de_fora(set(telas)), "setor": {"id": 1, "nome": "Teste"}, "erro": ""}
    monkeypatch.setattr(ST, "acesso", acesso)


def _menu(html: str) -> str:
    return html.split('class="menu"', 1)[1].split("</nav>", 1)[0]


# ── o menu e as marcas ──────────────────────────────────────────────────────────────────────────────────────────────
def test_quem_tem_uma_das_telas_ve_a_validacao_e_o_recoleta_tambem(app):
    with app.app_context():
        assert "performance/validacao" in ST.com_as_de_fora({"performance/etm"})
        assert "performance/validacao" in ST.com_as_de_fora({"performance/coletas"})
        assert ST.com_as_de_fora({"performance/coletas/recoleta"}) >= {"performance/coletas", "performance/validacao"}
        assert ST.com_as_de_fora({"cos/mesa"}) == {"cos/mesa"}


def test_o_menu_tem_o_item_e_nao_tem_mais_etms_nem_coletas(logado):
    menu = _menu(logado.get("/").get_data(as_text=True))
    perf = menu.split('data-torre="performance"', 1)[1].split("</details>", 1)[0]
    assert ">Validação de dados</a>" in perf
    assert ">ETMs</a>" not in perf and ">Coletas</a>" not in perf


def test_o_item_leva_a_primeira_aba_que_a_pessoa_abre(logado, monkeypatch):
    assert logado.get("/t/performance/validacao").headers["Location"].endswith("/t/performance/coletas")
    _so(monkeypatch, "performance/etm")
    assert logado.get("/t/performance/validacao").headers["Location"].endswith("/t/performance/etm")


def test_a_marca_de_cada_tela_segue_valendo(app, setores, logado):
    # o setor com só a ETMs marcada (o banco falso do test_setor_telas): vê o item, abre as ETMs e não abre a Coletas
    assert _salvar(logado, ADMINISTRADOR, ["performance/etm"]).status_code == 303
    c = _como(app, BIA)
    perf = _menu(c.get("/").get_data(as_text=True)).split('data-torre="performance"', 1)[1].split("</details>", 1)[0]
    assert ">Validação de dados</a>" in perf
    assert c.get("/t/performance/validacao").headers["Location"].endswith("/t/performance/etm")
    assert c.get("/t/performance/coletas").status_code == 403
    assert c.get("/t/performance/coletas/furos").status_code == 403


def test_a_barra_tem_so_as_abas_da_pessoa_e_marca_a_de_agora(app, monkeypatch):
    from nexus.torres.performance.validacao_tela import abas_validacao
    with app.test_request_context("/t/performance/etm/satelite"):
        nomes = [(a["nome"], a["atual"]) for a in abas_validacao()]
    assert nomes == [("Conversor", False), ("Furos de coleta", False), ("Casos de ETM", False),
                     ("OS automáticas", False), ("Satélite", True), ("Análise de ETM", False)]
    _so(monkeypatch, "performance/etm")
    with app.test_request_context("/t/performance/etm"):
        assert [a["nome"] for a in abas_validacao()] == ["Casos de ETM", "OS automáticas", "Satélite", "Análise de ETM"]


def test_as_seis_paginas_usam_a_mesma_barra_e_o_mesmo_titulo():
    for arq in ("coletas.html", "coletas_furos.html", "etm.html", "etm_robo.html", "etm_satelite.html",
                "etm_analise.html"):
        s = (TPL / arq).read_text(encoding="utf-8")
        assert '{% include "performance/_validacao_abas.html" %}' in s, arq
        assert ">Validação de dados</h1>" in s, arq
        assert "Visões das ETMs" not in s, arq


def test_a_sub_rota_acende_o_item_do_menu(app):
    from nexus.torres import montar_menu
    with app.app_context():
        menu = montar_menu(app.extensions["nexus_torres"], "performance")
    item = next(s for t in menu if t["id"] == "performance" for s in t["telas"] if s["id"] == "validacao")
    assert "/t/performance/etm/satelite".startswith(item["prefixos"])
    assert "/t/performance/coletas/furos".startswith(item["prefixos"])
    assert "/t/performance/etm" in item["filhas"] and "/t/performance/coletas/recoleta" in item["filhas"]


# ── as tabelas: o copiar e o Excel ──────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("arq,ids", [
    ("etm_satelite.html", ["sat-c-tabela", "sat-l-tabela"]),
    ("etm_analise.html", ["ea-dias", "ea-gaps", "ea-resumo", "ea-freq", "ea-fora"]),
    ("etm.html", ["e-lista"]),
])
def test_as_tabelas_das_etms_se_copiam_e_se_baixam(arq, ids):
    s = (TPL / arq).read_text(encoding="utf-8")
    assert "tabela-copiavel.js" in s
    for i in ids:
        assert f"barra('{i}'" in s, i
        tag = re.search(r'<table[^>]*id="%s"[^>]*>' % i, s).group(0)
        assert 'data-copiavel="celulas"' in tag or (i == "e-lista" and 'data-copiavel="barra"' in tag), i


def test_as_acoes_da_lista_do_satelite_nao_entram_na_copia():
    s = (TPL / "etm_satelite.html").read_text(encoding="utf-8")
    assert '<th scope="col" data-tc-fora><span class="sr-only">Ações</span></th>' in s
    assert '<td class="sat-acoes" data-tc-fora>' in s


def test_o_excel_sai_com_numero_data_e_texto_centralizado(logado):
    pedido = {"nome": "Satélite por dia - Usina Teste - 01-11-2026 a 02-11-2026",
              "colunas": ["Dia", "SARAH-3", "Diferença", "Obs"],
              "linhas": [[{"d": "2026-11-01"}, {"n": 6.4, "f": "#,##0.00"}, {"n": 0.013, "f": "0.0%"}, "=1+1"],
                         [{"d": "2026-11-02"}, None, {"n": -0.009, "f": "0.0%"}, "ok"]]}
    r = logado.post(PLANILHA, json=pedido, headers=SAME)
    assert r.status_code == 200 and r.mimetype.endswith("spreadsheetml.sheet")
    assert "Sat%C3%A9lite%20por%20dia" in r.headers["Content-Disposition"]
    ws = openpyxl.load_workbook(io.BytesIO(r.data)).active
    assert [c.value for c in ws[1]] == ["Dia", "SARAH-3", "Diferença", "Obs"] and ws["A1"].font.b
    assert ws["A2"].value.date().isoformat() == "2026-11-01" and ws["A2"].number_format == "dd/mm/yyyy"
    assert ws["B2"].value == 6.4 and ws["B2"].number_format == "#,##0.00" and ws["B3"].value is None
    assert ws["C2"].value == 0.013 and ws["C2"].number_format == "0.0%"
    assert ws["D2"].value == "=1+1" and ws["D2"].data_type == "s"           # não vira fórmula
    assert all(c.alignment.horizontal == "center" for row in ws.iter_rows() for c in row)
    assert ws.freeze_panes == "A2" and ws.auto_filter.ref == "A1:D3"


def test_o_excel_recusa_o_que_nao_e_tabela_e_o_pedido_de_fora(logado):
    assert logado.post(PLANILHA, json={"colunas": ["a"], "linhas": []}, headers=SAME).status_code == 400
    assert logado.post(PLANILHA, json={"colunas": ["a"], "linhas": [[{"n": "1"}]]}, headers=SAME).status_code == 400
    assert logado.post(PLANILHA, json={"colunas": ["a"], "linhas": [[{"n": 1, "f": "0;@"}]]}, headers=SAME).status_code == 400
    r = logado.post(PLANILHA, json={"colunas": ["a"], "linhas": [["x"]]}, headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403


def test_o_nome_do_arquivo_e_da_aba_sem_o_que_o_windows_e_o_excel_recusam():
    corpo, nome = TX.montar({"nome": 'a/b:c*?"<>|d [x]', "colunas": ["a"], "linhas": [["1"]]})
    assert nome == "a b c d [x].xlsx"
    assert openpyxl.load_workbook(io.BytesIO(corpo)).active.title == "a b c d x"


@pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
def test_a_pagina_le_o_numero_pt_br_de_volta_no_node():
    js = RAIZ / "nexus/static/tabela-copiavel.js"
    textos = ["6,40", "1.440", "+1,3%", "−0,9%", "01/11/2026", "—", "0123", "Usina X", "2.600,0", "10:00"]
    script = ("require(process.argv[1]); const T = globalThis.TabelaCopiavel;"
              "const c = t => ({hasAttribute: () => false, textContent: t});"
              f"process.stdout.write(JSON.stringify({json.dumps(textos)}.map(t => T.valor(c(t)))));")
    out = subprocess.run(["node", "-e", script, str(js)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == [
        {"n": 6.4, "f": "#,##0.00"}, {"n": 1440, "f": "#,##0"}, {"n": 0.013, "f": "0.0%"}, {"n": -0.009, "f": "0.0%"},
        {"d": "2026-11-01"}, None, "0123", "Usina X", {"n": 2600, "f": "#,##0.0"}, "10:00"]
