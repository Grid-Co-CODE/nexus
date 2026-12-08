# -*- coding: utf-8 -*-
"""Base › Metas das usinas, a rodada de 08/12/2026.

1. O PVsyst em português. Levi, com o da Nova Ipixuna 1: "a seção chama Balanços e resultados principais [...] tem que ser
   flexível para esses casos". O PVsyst 7.2 em português traduz os títulos e os rótulos ("Projeto:", "Potência sistema:",
   "Energia produzida (P50)", "Data da simulação:", "Índice de perf. PR"), escreve a energia do resumo em GWh com 2 casas
   (e a simulada sem nenhuma, "7 GWh/ano") e não traduz os nomes das colunas da tabela. O relatório aqui é inventado no
   formato do texto que o pypdf tirou do PDF de verdade (o da Nova Ipixuna 1 foi lido nesta sessão: 12 meses, 3402 kWp,
   P50 6.848,2 MWh pela produção específica, a soma dos meses 6.524 MWh).
2. A volta em Metas das usinas: depois de abrir uma usina, "não consigo voltar à visão inicial com todos os clientes e
   UFVs"."""
import pathlib
import shutil
import subprocess

import pytest

from nexus.performance import metas_pvsyst as M

RAIZ = pathlib.Path(__file__).resolve().parents[1] / "nexus"
MESES_PT = ("Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro", "Outubro", "Novembro",
            "Dezembro")


def relatorio_pt(titulo="Balanços e resultados principais"):
    linhas = ["Versão 7.2.11", "PVsyst - Relatório da simulação", "Sistema acoplado à rede", "Projeto: A0999 - USINA TESTE",
              "Sistema tracker", "Potência sistema: 1000 kWp ", "PVsyst V7.2.11", "VC4, Data da simulação: 30/10/24 19:00",
              "Resumo do projeto", "Localização geográfica", "Cidade Teste", "Brazil",
              "Energia produzida 1 GWh/ano Produção específica 1200 kWh/kWp/ano Índice de perf. PR 79.91 %",
              "Resultados principais", "Produção do sistema"]
    linhas += [f"Energia produzida ({x})" for x in ("Sim.", "P50", "P75", "P90")] + ["1", "1.25", "1.20", "1.16"]
    linhas += ["GWh/ano"] * 4
    linhas += [f"Produção específica ({x})" for x in ("Sim.", "P50", "P75", "P90")] + ["1200", "1250", "1203", "1160"]
    linhas += ["kWh/kWp/ano"] * 4
    linhas += ["Índice de performance (PR)79.91 %", "Produções normalizadas (por kWp instalado)", titulo,
               "GlobHor DiffHor T_Amb GlobInc GlobEff EArray E_Grid PR",
               "kWh/m² kWh/m² °C kWh/m² kWh/m² GWh GWh rácio"]
    for n, m in enumerate(MESES_PT, start=1):
        linhas.append(f"{m} {150 + n}.0 70.00 27.00 {190 + n}.0 180.0 0.106 0.100 0.800")
    linhas += ["Ano 1900.0 840.00 27.00 2370.0 2160.0 1.272 1.200 0.800", "Legendas", "GlobHor"]
    return "\n".join(linhas)


def test_le_o_relatorio_em_portugues():
    l = M.ler_texto(relatorio_pt())
    assert (l["projeto"], l["versao"], l["kwp"], l["simulado_em"], l["local"]) == ("A0999 - USINA TESTE", "7.2.11", 1000.0,
                                                                                    "30/10/24", "Cidade Teste")
    assert l["pr_ano"] == pytest.approx(0.7991)
    assert [m["mes"] for m in l["meses"]] == list(range(1, 13)) and l["meses"][0]["E_Grid"] == pytest.approx(100_000.0)
    # a energia do resumo pela produção específica × kWp, que é mais precisa que os GWh de 2 casas (e que o "1 GWh")
    assert l["energia_ano_kwh"] == {"Sim": 1_200_000.0, "P50": 1_250_000.0, "P75": 1_203_000.0, "P90": 1_160_000.0}
    textos = [(c["ok"], c["texto"]) for c in l["conferencias"]]
    assert textos[0][0] and textos[1] == (True, "A energia do ano bate com a simulada do resumo (1.200,0 MWh).")
    # o P50 acima da simulação é dito, com quanto
    assert textos[2] == (False, "A energia do ano NÃO bate com o P50 do resumo (1.250,0 MWh, 4,2% acima).")


def test_o_titulo_em_outra_lingua_acha_a_tabela_pelo_cabecalho():
    l = M.ler_texto(relatorio_pt(titulo="Bilanci e risultati principali"))
    assert len(l["meses"]) == 12


def test_sem_produzir_a_especifica_vale_a_energia_escrita():
    """Sem o kWp no relatório, a específica não vira energia: fica a energia escrita (a de 2 casas em GWh)."""
    l = M.ler_texto(relatorio_pt().replace("Potência sistema: 1000 kWp", "Potência: ?"))
    assert l["kwp"] is None and l["energia_ano_kwh"]["P50"] == pytest.approx(1_250_000.0)
    assert l["energia_ano_kwh"]["Sim"] == pytest.approx(1_000_000.0)


def test_a_meta_do_relatorio_em_portugues():
    meta = M.meta_do_pvsyst(M.ler_texto(relatorio_pt()))
    m = meta[0]
    assert (m["p50_mwh"], m["pr"], m["ipoa_kwh_m2"], m["ghi_kwh_m2"]) == (100.0, 0.8, 191.0, 151.0)
    assert m["p90_mwh"] == round(100.0 * 1_160_000 / 1_250_000, 2)        # a regra de 25/11: P90 ÷ P50 do resumo


def test_o_projeto_que_cabe_igual_em_duas_usinas_nao_escolhe():
    lido = {"projeto": "A0258 - NOVA IPIXUNA"}
    assert M.sugerir_usina(lido, "PVSYST (1).pdf", ["Nova Ipixuna 1", "Nova Ipixuna 2", "Ipixuna"])[0] == ""
    assert M.sugerir_usina(lido, "PVSYST (1).pdf", ["Nova Ipixuna 1", "Ipixuna", "Iramaia II"])[0] == "Nova Ipixuna 1"


def test_todas_as_usinas_volta_a_visao_inicial():
    html = (RAIZ / "templates" / "metas_usinas.html").read_text(encoding="utf-8")
    assert 'id="mt-voltar" hidden' in html and "Todas as usinas" in html
    js = (RAIZ / "static" / "metas.js").read_text(encoding="utf-8")
    corpo = js.split("function voltar()", 1)[1].split("\n  }\n", 1)[0]
    assert '$("mt-usina").value = ""' in corpo and "filtrar()" in corpo and '$("mt-leitura").hidden = true' in corpo
    assert "history.replaceState" in corpo and '$("mt-voltar").hidden = !U' in js


@pytest.mark.skipif(not shutil.which("node"), reason="sem o node")
def test_a_volta_no_navegador_de_mentira():
    """O metas.js num DOM mínimo: abre a usina (o campo filtra a lista), o Todas as usinas devolve a lista inteira."""
    js = (RAIZ / "static" / "metas.js").read_text(encoding="utf-8")
    roteiro = r"""
const els = {};
function el(id, extra) { return els[id] = Object.assign({ id, hidden: false, value: "", textContent: "", innerHTML: "",
  className: "", disabled: false, dataset: {}, ev: {}, classList: { toggle() {}, contains() { return false; } },
  addEventListener(t, f) { this.ev[t] = f; }, focus() {}, select() {}, querySelector() { return null; },
  getAttribute(k) { return this.attrs && this.attrs[k]; } }, extra || {}); }
["mt-usina", "mt-estado", "mt-leitura", "mt-sub", "mt-confere", "mt-tabela", "mt-editar", "mt-cancelar", "mt-salvar",
 "mt-voltar", "mt-anexar", "mt-arquivo"].forEach(i => el(i));
els["mt-config"] = { textContent: JSON.stringify({ ler: "/l", abrir: "/a", salvar: "/s", ids: ["1", "2"],
  rotulos: ["Nova Ipixuna 1", "Marialva"] }) };
const linhas = [el("li1", { attrs: { "data-filtro-usina": "Nova Ipixuna 1" } }), el("li2", { attrs: { "data-filtro-usina": "Marialva" } })];
global.document = { getElementById: id => els[id], querySelectorAll: s => s === "[data-filtro-usina]" ? linhas : [],
  querySelector: () => null, activeElement: null };
global.window = { confirm: () => true, scrollTo() {}, history: null };
global.location = { search: "?usina=1", pathname: "/t/base/metas" };
let trocado = null;
global.history = { replaceState: (a, b, url) => { trocado = url; } };
window.history = global.history;
global.URLSearchParams = URLSearchParams;
const meta = []; for (let i = 1; i <= 12; i++) meta.push({ mes: i, p50_mwh: 1, p90_mwh: null, p75_mwh: null, pr: null, ipoa_kwh_m2: null, ghi_kwh_m2: null });
global.fetch = () => Promise.resolve({ json: () => Promise.resolve({ ok: true, usina_id: "1", usina: "Nova Ipixuna 1",
  ano: 2026, atual: meta, de_onde: "info_mensal", linha_info: "Nova Ipixuna 1", nome: "Nova Ipixuna 1" }) });
""" + js + r"""
setTimeout(() => {
  const antes = [linhas[0].hidden, linhas[1].hidden, els["mt-voltar"].hidden, els["mt-leitura"].hidden];
  els["mt-voltar"].ev.click();
  const depois = [linhas[0].hidden, linhas[1].hidden, els["mt-voltar"].hidden, els["mt-leitura"].hidden, els["mt-usina"].value, trocado];
  console.log(JSON.stringify({ antes, depois }));
}, 20);
"""
    r = subprocess.run(["node", "-e", roteiro], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    import json
    d = json.loads(r.stdout.strip().splitlines()[-1])
    assert d["antes"] == [False, True, False, False]            # aberta: a lista só com ela, o botão e a tabela à vista
    assert d["depois"] == [False, False, True, True, "", "/t/base/metas"]
