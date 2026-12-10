"""Validação de dados, os ajustes de 10/12/2026 pedidos pelo Levi depois de usar as abas Satélite e Análise de ETM.

1. Satélite: "quando eu trocar de aba e voltar para satélite, fique no último carregamento que eu fiz [...] Pode ficar no
   cache do meu computador" (a última pesquisa na aba do navegador, o sessionStorage);
2. Satélite: "o satélite do SARAH-3 e do INPE estão com a mesma cor e tracejado diferente. Bota um amarelo meio pastel no
   INPE" (o token --serie-inpe; o teste da cor está em test_performance_etm_satelite_rodada_09_12.py);
3. Análise: "Na parte de curva do dia só está aparecendo o último dia. Eu quero conseguir selecionar [...] qualquer dia do
   período" (a lista digitável abre inteira: test_lista_sugestoes_js.py; e as setas do dia, aqui);
4. Análise: "seria interessante ao clicar nas barras já direcionar para a curva do dia";
5. Análise: "essa tabela de baixo [...] deixa ela mais estilizada pro estilo Nexus" (a moldura da .cn-tab);
6. "pôr sempre na frente do GHI [...] tanto nos gráficos quanto na tabela" (o POA antes do GHI; o CSV e a ordem do JS
   estão em test_performance_etm_analise.py)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
JS = RAIZ / "nexus/static/etm-analise.js"
TPL = RAIZ / "nexus/torres/performance/templates/performance"


@pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
def test_as_setas_andam_pelos_dias_do_filtro():
    dias = ["2026-10-11", "2026-10-12", "2026-11-09", "2026-11-10"]
    casos = [[dias, "2026-11-10", -1], [dias, "2026-11-10", 1], [dias, "2026-10-11", -1], [dias, "2026-10-11", 1],
             [dias, "2026-12-01", 1], [[], None, 1]]
    script = ("require(process.argv[1]); const E = globalThis.EtmAnalise;"
              "process.stdout.write(JSON.stringify(JSON.parse(process.argv[2]).map(c => E.diaVizinho(c[0], c[1], c[2]))));")
    r = subprocess.run(["node", "-e", script, str(JS), json.dumps(casos)], capture_output=True, text=True,
                       encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == ["2026-11-09", None, None, "2026-10-12", None, None]


def test_a_curva_tem_as_setas_e_a_barra_abre_a_curva():
    html = (TPL / "etm_analise.html").read_text(encoding="utf-8")
    js = JS.read_text(encoding="utf-8")
    for i in ("ea-dia-ant", "ea-dia-prox", "ea-dia-n"):
        assert f'id="{i}"' in html
    assert 'aria-label="Dia anterior"' in html and 'aria-label="Dia seguinte"' in html
    # as setas ficam apagadas na ponta da lista
    assert '$("ea-dia-ant").disabled = i <= 0;' in js
    # o grupo da barra de um dia (o fundo que acende e as barras) abre a curva daquele dia
    assert 'gd.addEventListener("click", function () { irParaCurva(d.dia); });' in js
    corpo = js[js.index("function irParaCurva(iso)"):]
    corpo = corpo[:corpo.index("\n  }\n")]
    assert 'mostrarAba("curva")' in corpo and "recalcular()" in corpo
    assert "clique numa barra para ver a curva do dia" in html


def test_satelite_guarda_a_ultima_pesquisa_na_aba_do_navegador():
    html = (TPL / "etm_satelite.html").read_text(encoding="utf-8")
    guarda = html[html.index("var GUARDA = "):html.rindex("{% endblock %}")]
    # guarda a resposta boa (depois do mostrar) e a mostra de novo sem pedir nada ao servidor
    assert "mostrar(j);\n        guardar(j);" in html
    assert "sessionStorage.setItem(GUARDA" in guarda and "sessionStorage.getItem(GUARDA)" in guarda
    assert "fetch(" not in guarda.split("})();")[0]
    # diz de que hora é o que está na tela, e o armazenamento que falha não quebra a tela
    assert "Última pesquisa, das " in guarda and "o Pesquisar busca de novo" in guarda
    assert guarda.count("try {") >= 2


def test_satelite_o_ipoa_vem_antes_do_ghi():
    html = (TPL / "etm_satelite.html").read_text(encoding="utf-8")
    cab = re.search(r'<table class="sat-tabela sat-tabela--dias" id="sat-c-tabela".*?</thead>', html, re.S).group(0)
    nomes = re.findall(r'<th scope="col"[^>]*>([^<]+)', cab)
    assert nomes[:5] == ["Dia", "ETM IPOA", "ETM GHI", "SARAH-3", "INPE"]
    linha = html[html.index("L.forEach(function (x) {"):html.index("tb.appendChild(tr);")]
    ordem = [linha.index(k) for k in ("x.etm_ipoa", "x.etm_ghi", "x.sarah", "x.inpe", "x.dif_sarah_ghi")]
    assert ordem == sorted(ordem)
    series = re.findall(r"\{k: '(\w+)'", html[html.index("var SERIES = ["):])[:4]
    assert series == ["etm_ipoa", "etm_ghi", "sarah", "inpe"]


def test_as_tabelas_ganham_a_moldura_do_nexus():
    css = (RAIZ / "nexus/static/etm_satelite.css").read_text(encoding="utf-8")
    moldura = re.search(r"\.sat-tabela-rola:has\(>\.sat-tabela\)\{([^}]*)\}", css).group(1)
    assert "border:1px solid var(--linha)" in moldura and "var(--raio-md)" in moldura and "var(--superficie)" in moldura
    assert "background:var(--superficie-2)" in re.search(r"\.sat-tabela thead th\{([^}]*)\}", css).group(1)
    # o hover não apaga a marca da seleção que se copia (tabela-copiavel.js)
    assert ".sat-tabela tbody tr:hover>*:not(.tc-marc)" in css


# ── a 2ª leva de 10/12/2026: a Curva do dia nas 24 h e a barra de carregamento ─────────────────────────────────────────
def test_o_buraco_que_vem_da_noite_tambem_aparece_no_comeco_do_dia():
    """Levi, com o print do 23/11: "eu quero ele com um espaço para 24 horas [...] para entender onde é que tá esses furos
    de dados". O dia 15 termina às 15:02 e o 16 começa às 04:00: no dia 16, de 00:00 às 04:00 também é buraco (contado no
    dia 15, como na planilha; aqui é o desenho). No dia 15, o buraco vai até a meia-noite."""
    from nexus.performance.etm import analise as A
    ls = ["Data;Hora;GHI"]
    ls += [f"15/11/2026;15:{k:02d};{500 + k}" for k in range(3)]
    ls += [f"16/11/2026;04:{k:02d};{10 + k}" for k in range(3)]
    texto = "\n".join(ls) + "\n"
    d16 = A.analisar(texto, dia="16/11/2026")["curva"]
    assert d16["buracos"][0] == [0, 4 * 3600]
    d15 = A.analisar(texto, dia="15/11/2026")["curva"]
    assert d15["buracos"] == [[15 * 3600 + 120, 86400]]
    # o dia que começa colado na meia-noite (a leitura de antes a um passo) não ganha buraco no começo
    seguido = "\n".join(["Data;Hora;GHI", "15/11/2026;23:58;1", "15/11/2026;23:59;1", "16/11/2026;00:00;1",
                         "16/11/2026;00:01;1"]) + "\n"
    assert A.analisar(seguido, dia="16/11/2026")["curva"]["buracos"] == []


def test_a_curva_vai_de_00h_a_24h_e_tem_a_barra_de_carregamento():
    js = JS.read_text(encoding="utf-8")
    html = (TPL / "etm_analise.html").read_text(encoding="utf-8")
    curva = js[js.index("function curvaGraf(j)"):]
    assert "var x0 = 0, x1 = 86400;" in curva and "Math.floor(P[0][0] / 3600)" not in curva
    assert '"sem leitura"' in curva                                  # o passar do mouse longe de toda leitura
    assert 'id="ea-curva-carga"' in html and 'class="sat-carga ea-curva-carga"' in html
    enviar = js[js.index("function enviar(o, novo)"):js.index("// ── a entrada, e ela recolhida")]
    assert enviar.count('carregando("")') == 2                       # desliga na resposta e na falha
    assert '"Carregando a curva de " + o.dia' in enviar
