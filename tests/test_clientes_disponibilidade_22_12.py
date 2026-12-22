"""Modo cliente, 22/12/2026 (o segundo pedido do Levi no dia): a disponibilidade saída das ocorrências do COS, no gráfico das
Ocorrências e numa coluna do Comando; mais filtros e o Excel nas Ocorrências; o número da OS em verde, sem sublinhado; e as
tabelas do cliente centralizadas, menos a coluna Usina das Ocorrências.

O banco falso é o do test_campo_visao (Thopen = cliente 1: Altair e Brodowski 1). Tudo de mentira: o repositório é
público."""
import io
import json
import re
import shutil
import subprocess
import time
from datetime import date, datetime
from pathlib import Path

import pytest
from openpyxl import load_workbook
from test_campo_responsaveis import manut, tela  # noqa: F401  (fixtures)
from test_campo_visao import _aba, banco  # noqa: F401
from test_campo_visao_cliente_0511 import cliente_tela  # noqa: F401
from test_clientes_nove_pedidos_22_12 import _html, entrar, ocorrencias  # noqa: F401
from test_cos_normalizacoes import AGORA, _n, _resp, _servir, ligada  # noqa: F401

from nexus.campo import disponibilidade_cliente as DC
from nexus.comando import relatorio_conta as C

HOJE = datetime(2026, 10, 27, 10, 0)
RAIZ = Path(__file__).resolve().parents[1]
D = datetime


def _p(uid, ini, fim, eq="ufv", rede=False):
    return {"usina_id": uid, "equipamento": eq, "inicio": ini, "fim": fim, "rede": rede}


# ── a conta ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_parada_da_usina_tira_as_horas_de_sol_do_dia():
    d = DC.do_mes([_p(1, D(2026, 10, 5, 3), D(2026, 10, 5, 12))], {1, 2}, {}, {1: 1000.0, 2: 3000.0}, date(2026, 10, 1), HOJE)
    assert d["dias"][0] == "2026-10-01" and d["dias"][-1] == "2026-10-26"          # até ontem: hoje ainda não fechou
    um = d["usinas"][1]
    assert um["dias"][4] == 50.0 and um["dias"][3] == 100.0                         # das 6h às 12h, metade do sol
    assert um["mes"] == round(100 - 50 / 26, 2) and d["usinas"][2]["mes"] == 100.0
    dias, mes = DC.media(d)
    assert dias[4] == 87.5 and mes == round(100 - 12.5 / 26, 2)                    # pesada pela potência
    assert DC.media(d, {1})[0][4] == 50.0


def test_o_inversor_pesa_a_potencia_dele_e_sem_potencia_fica_de_fora_e_dito():
    d = DC.do_mes([_p(1, D(2026, 10, 5, 6), D(2026, 10, 5, 18), "inversor 1.1"),
                   _p(1, D(2026, 10, 6, 6), D(2026, 10, 6, 18), "ug 05")], {1}, {(1, "inversor 1.1"): 250.0}, {1: 1000.0},
                  date(2026, 10, 1), HOJE)
    assert d["usinas"][1]["dias"][4] == 75.0 and d["usinas"][1]["dias"][5] == 100.0
    assert d["sem_peso"] == 1


def test_a_aberta_conta_ate_ontem_a_rede_nao_conta_e_o_dia_nao_passa_de_zero():
    d = DC.do_mes([_p(1, D(2026, 9, 20), None, "inversor 1.1"), _p(1, D(2026, 10, 26, 0), None),
                   _p(2, D(2026, 10, 8, 6), D(2026, 10, 8, 18), rede=True)], {1, 2},
                  {(1, "inversor 1.1"): 100.0}, {1: 1000.0, 2: 1000.0}, date(2026, 10, 1), HOJE)
    assert d["usinas"][1]["dias"][0] == 90.0 and d["usinas"][1]["dias"][-1] == 0.0
    assert d["usinas"][2]["mes"] == 100.0


def test_a_janela_do_cliente_e_a_do_relatorio():
    assert DC.janela("THOPEN SOLAR") == C.JANELA_THOPEN and DC.janela("Athon") == C.SOL
    d = DC.do_mes([_p(1, D(2026, 10, 5, 6), D(2026, 10, 5, 12, 30))], {1}, {}, {1: 1.0}, date(2026, 10, 1), HOJE, (7.5, 17.5))
    assert d["usinas"][1]["dias"][4] == 50.0


def test_no_primeiro_dia_do_mes_nao_ha_dia_fechado():
    d = DC.do_mes([], {1}, {}, {1: 1.0}, date(2026, 10, 1), D(2026, 10, 1, 9))
    assert d["dias"] == [] and d["usinas"][1]["mes"] is None and DC.media(d) == ([], None)


def test_o_mes_fechado_vai_ate_o_ultimo_dia():
    d = DC.do_mes([_p(1, D(2026, 10, 31, 6), D(2026, 11, 2, 18))], {1}, {}, {1: 1.0}, date(2026, 10, 1), D(2026, 12, 3, 9))
    assert len(d["dias"]) == 31 and d["usinas"][1]["dias"][-1] == 0.0


def test_as_paradas_saem_das_normalizadas_e_das_abertas():
    """A usina só é "acompanhada" com ocorrência do O&M: sem nenhuma, 100% seria inventado. A aberta sem a resposta da
    geração entra quando o tipo para a geração pela própria definição (a regra da Ronda COS)."""
    from nexus.dados import equipamento as EQ
    idx = EQ.IndiceUsinas([{"usina_id": 1, "codigo": "ZZ-ALF100"}, {"usina_id": 5, "codigo": "THPN-PHS300"}])
    usina_de = {"ZZ-ALF100": 1, "ZZ-BET100": 2, "ZZ-GAM100": 3}.get
    dados = {"itens": [
        _n("r1", usina_codigo="ZZ-ALF100", tipo_falha="DESLIGAMENTO_USINA", geracao_parou=True),
        _n("r2", usina_codigo="ZZ-BET100", geracao_parou=False),                                   # comunicação: não para
        _n("r3", usina_codigo="ZZ-GAM100", tipo_falha="DESLIGAMENTO_USINA", geracao_parou=True, fora_do_escopo_oem=True),
        _n("r4", usina_codigo="THPN-PHS100", tipo_falha="DESLIGAMENTO_CABINE", geracao_parou=True,
           equipamentos=[{"codigo": "THPN-PHS100-CABN3", "nome": "Cabine 3"}])],
        "abertas": [_n("a1", usina_codigo="ZZ-BET100", tipo_falha="DESLIGAMENTO_INVERSOR", geracao_parou=None, volta=None,
                       normalizada=False, aberta=None, equipamentos=[{"codigo": "ZZ-BET100-INVR1.2", "nome": "Inversor 1.2"}])]}
    dados["abertas"][0]["aberta"] = True
    ps, vistas, assistidas = DC.paradas(dados, idx, usina_de, {1, 2, 3, 5})
    assert {(p["usina_id"], p["equipamento"], p["fim"] is None) for p in ps} == {
        (1, "ufv", False), (2, "inversor 1.2", True), (5, "ug 01", False)}
    assert vistas == {1, 2, 5} and assistidas == {3}
    assert {p["usina_id"] for p in DC.paradas(dados, idx, usina_de, {2})[0]} == {2}             # só as do cliente


def test_a_usina_que_junta_duas_da_planilha_soma_a_potencia_das_duas(banco):  # noqa: F811
    """Medido em 22/12/2026: Ipixuna 1 e 2, Santarém 1 e 2 e Guatambu 1 a 4 são uma usina no cadastro e duas ou mais na
    `Equipamentos`. Só com a potência da primeira, um inversor parado pesava o dobro (Ipixuna: 81,7% contra 86,4% do
    Gerencial)."""
    _aba(banco, "bd_performance", "Equipamentos", [
        {"Usina": "Altair", "Equipamento": "UFV", "Potência (kWp)": 1000},
        {"Usina": "THPN-ALT100", "Equipamento": "UFV", "Potência (kWp)": 1500},
        {"Usina": "THPN-ALT100", "Equipamento": "Inversor 2.1", "Potência (kWp)": 250}])
    from nexus.campo import responsaveis as R
    from nexus.campo import visao
    b = visao._Base()
    b.de_para = [*b.de_para, {"sistema": R.SISTEMAS_NOME[0] if isinstance(R.SISTEMAS_NOME, (list, tuple)) else
                              sorted(R.SISTEMAS_NOME)[0], "chave_externa": "THPN-ALT100", "usina_id": 1}]
    pot, ufv = DC._potencias(b, {1})
    assert ufv[1] == 2500.0 and pot[1, "inversor 2.1"] == 250.0


def test_a_cabine_sem_potencia_e_a_soma_dos_inversores_dela(banco):  # noqa: F811
    """Medido em 22/12/2026: 6 usinas têm os inversores na `Equipamentos` e não têm a cabine (Sítio dos Nogueiras: 4 de
    331 kWp por cabine, 34 paradas de cabine fora da conta); e a Aparecida 3 numera "Inversor 2" o que o COS chama 1.2."""
    _aba(banco, "bd_performance", "Equipamentos", [
        {"Usina": "Altair", "Equipamento": "UFV", "Potência (kWp)": 1000},
        *({"Usina": "Altair", "Equipamento": f"Inversor {n}", "Potência (kWp)": 250} for n in ("1.1", "1.2", "2.1", "2.2")),
        {"Usina": "Altair", "Equipamento": "UG 02", "Potência (kWp)": 480},
        {"Usina": "Brodowski 1", "Equipamento": "UFV", "Potência (kWp)": 800},
        {"Usina": "Brodowski 1", "Equipamento": "Inversor 2", "Potência (kWp)": 400}])
    from nexus.campo import visao
    pot, _ufv = DC._potencias(visao._Base(), {1, 2})
    assert pot[1, "ug 01"] == 500.0 and pot[1, "ug 02"] == 480.0             # a da planilha vale mais que a soma
    assert pot[2, "inversor 1.2"] == 400.0 and (1, "inversor 1.3") not in pot


def test_a_usina_em_operacao_assistida_fica_sem_numero_e_nunca_com_100(banco, monkeypatch):  # noqa: F811
    """O caso: a usina ficou 10 dias desligada em dez/2026, com a ocorrência fora do O&M, e saía com 100%, porque o
    Gerencial a acompanha e a conta do relatório não olha a operação assistida."""
    from nexus.campo import visao
    b = visao._Base()
    monkeypatch.setattr(DC, "_do_gerencial", lambda b, mes: {1, 2})
    monkeypatch.setattr(DC, "_potencias", lambda b, us: ({}, {1: 1000.0, 2: 1000.0}))
    dados = {"itens": [_n("a1", usina_codigo="THPN-ALT100", tipo_falha="DESLIGAMENTO_USINA", geracao_parou=True,
                          fora_do_escopo_oem=True, equipamentos=[], inicio="2026-10-02T06:00:00-03:00",
                          volta="2026-10-12T18:00:00-03:00")], "abertas": []}
    d = DC.das_ocorrencias(dados, b, {"THPN-ALT100": 1}.get, {1, 2}, date(2026, 10, 1), datetime(2026, 10, 27, 14), "Thopen")
    assert set(d["usinas"]) == {2} and d["usinas"][2]["mes"] == 100.0 and d["assistidas"] == {1}


# ── o Comando ───────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def potencias(banco):  # noqa: F811
    _aba(banco, "bd_performance", "Equipamentos", [
        {"Usina": "Altair", "Equipamento": "UFV", "Potência (kWp)": 1000},
        {"Usina": "Altair", "Equipamento": "Inversor 1.1", "Potência (kWp)": 250},
        {"Usina": "Brodowski 1", "Equipamento": "UFV", "Potência (kWp)": 3000}])


PARADAS = [
    _n("p1", usina="Altair", usina_codigo="THPN-ALT100", os="17001", tipo_falha="DESLIGAMENTO_USINA", geracao_parou=True,
       tipo_falha_rotulo="Desligamento de usina", inicio="2026-10-05T03:00:00-03:00", volta="2026-10-05T12:30:00-03:00",
       protecoes=["27ABC", "59C"], fora=570),
    _n("p2", usina="Brodowski", usina_codigo="THPN-BWK100", os="17002", geracao_parou=False,
       volta="2026-10-20T09:00:00-03:00", inicio="2026-10-20T08:00:00-03:00"),
    _n("p3", usina="Coração", usina_codigo="THPN-COR100", os="17003", tipo_falha="DESLIGAMENTO_USINA", geracao_parou=True)]


@pytest.fixture
def paradas(ocorrencias, potencias, monkeypatch):  # noqa: F811
    from nexus.cos import normalizacoes as NO
    NO.limpar()                                  # a memória do Andamento é do processo: sem isto valia a do teste anterior
    _servir(monkeypatch, _resp(PARADAS))
    yield ocorrencias
    NO.limpar()


def _celula(html, uid):
    linha = html.split(f'data-vc="{uid}"', 1)[1].split("</tr>", 1)[0]
    return linha.split('class="vc-disp"', 1)[1].split("</td>", 1)[0]


def test_o_comando_tem_a_coluna_da_disponibilidade_com_a_barra(cliente_tela, paradas, entrar):  # noqa: F811
    html = _html(entrar(), "/t/campo/cliente")
    cab = re.findall(r"<th[^>]*>([^<]+)</th>", html.split('aria-labelledby="vc-usinas"', 1)[1].split("</thead>", 1)[0])
    assert cab[:4] == ["Usina", "Status", "Performance do mês", "Disponibilidade"]
    um, dois = _celula(html, 1), _celula(html, 2)
    assert "98,1%" in um and "cn-t-alerta" in um and "vc-barra--alerta" in um       # 5 h de 10 h num dia de 26 (Thopen)
    assert "100,0%" in dois and "vc-barra--ok" in dois


def test_a_usina_que_o_cos_nao_acompanha_fica_sem_leitura(cliente_tela, paradas, entrar, monkeypatch):  # noqa: F811
    _servir(monkeypatch, _resp(PARADAS[:1]))
    from nexus.cos import normalizacoes as NO
    NO.limpar()
    html = _html(entrar(), "/t/campo/cliente")
    assert "sem leitura" in _celula(html, 2) and "98,1%" in _celula(html, 1)


def test_o_mes_com_relatorio_emitido_traz_o_numero_do_relatorio(cliente_tela, paradas, entrar, monkeypatch):  # noqa: F811
    from nexus.comando import kpi_mes as K
    monkeypatch.setattr(K, "ler", lambda cfg: {1: {"2026-10": {"disp": 99.5, "fonte": "relatorio emitido"}},
                                               2: {"2026-10": {"disp": 12.0, "fonte": "visao gerencial"}}})
    html = _html(entrar(), "/t/campo/cliente")
    assert "99,5%" in _celula(html, 1) and "100,0%" in _celula(html, 2)


def test_o_mes_antes_do_cos_vem_do_livro(cliente_tela, paradas, entrar, monkeypatch):  # noqa: F811
    from nexus.comando import kpi_mes as K
    monkeypatch.setattr(K, "ler", lambda cfg: {1: {"2026-09": {"disp": 77.7, "fonte": "planilha"}}})
    c = entrar()
    with c.session_transaction() as s:
        s["cliente_mes"] = "2026-09"
    html = _html(c, "/t/campo/cliente")
    assert "77,7%" in _celula(html, 1) and "sem leitura" in _celula(html, 2)


def test_sem_a_fonte_do_cos_o_comando_abre_e_a_coluna_diz_sem_leitura(cliente_tela, entrar):  # noqa: F811
    html = _html(entrar(), "/t/campo/cliente")
    assert "sem leitura" in _celula(html, 1) and "Não consegui ler a disponibilidade" not in html


# ── o gráfico das Ocorrências ───────────────────────────────────────────────────────────────────────────────────────
def _dados(html):
    return json.loads(re.search(r'id="cli-disp-dados">(.*?)</script>', html, re.S).group(1))


def test_as_ocorrencias_trazem_o_grafico_da_disponibilidade(cliente_tela, paradas, entrar):  # noqa: F811
    html = _html(entrar(), "/t/cos/normalizacoes")
    d = _dados(html)
    assert d["dias"][0] == "2026-10-01" and d["dias"][-1] == "2026-10-26" and d["n"] == 31
    assert [(u["id"], u["n"], u["k"]) for u in d["usinas"]] == [(1, "Altair", 1000.0), (2, "Brodowski 1", 3000.0)]
    assert d["usinas"][0]["d"][4] == 50.0 and set(d["usinas"][1]["d"]) == {100.0}
    assert "Disponibilidade por usina" in html and "cliente-ocorrencias.js" in html
    assert "Falha da distribuidora não conta" in html and "7h30 às 17h30" in html and "Coração" not in html


def test_a_parada_fora_da_conta_e_dita_a_grid_e_nao_ao_cliente(cliente_tela, paradas, entrar, monkeypatch):  # noqa: F811
    """O que falta é a potência no cadastro da Grid: quem conserta é ela, no Modo cliente."""
    cabine = _n("p9", usina_codigo="THPN-ALT100", tipo_falha="DESLIGAMENTO_CABINE", geracao_parou=True,
                inicio="2026-10-06T08:00:00-03:00", volta="2026-10-06T10:00:00-03:00",
                equipamentos=[{"codigo": "THPN-ALT100-CABN7", "nome": "Cabine 7"}])
    _servir(monkeypatch, _resp([*PARADAS, cabine]))
    c = entrar()
    assert "1 parada ficou fora da conta" in _html(c, "/t/cos/normalizacoes")
    from nexus.auth import clientes
    monkeypatch.setattr(clientes, "conta_ativa", lambda *a, **k: True)
    with c.session_transaction() as s:
        s.pop("modo_cliente")
        s["via"], s["cliente_id"], s["admin"] = "cliente", 1, False
        s["logado"], s["cliente_ate"] = True, time.time() + 3600
        s["usuario"] = {"nome": "Thopen", "email": "x@exemplo.test"}
    html = _html(c, "/t/cos/normalizacoes")
    assert "Disponibilidade por usina" in html and "fora da conta" not in html


def test_o_grafico_abre_por_usina_da_pior_para_a_melhor():
    """Levi, 22/12/2026: "AQUI MOSTRE POR USINA, SE A PESSOA CLICA NA USINA AÍ SIM APARECE POR DIA"."""
    us = {1: {"dias": [100.0], "mes": 100.0, "kwp": 1}, 2: {"dias": [80.0], "mes": 80.0, "kwp": 9},
          3: {"dias": [100.0], "mes": 100.0, "kwp": 1}, 4: {"dias": [20.0], "mes": 20.0, "kwp": 1}}
    g = DC.para_o_grafico({"dias": ["2026-10-01"], "usinas": us}, {1: "Zulu", 2: "Beta", 3: "Água", 4: "Gama"}, date(2026, 10, 1))
    assert [u["n"] for u in g["usinas"]] == ["Gama", "Beta", "Água", "Zulu"]


def test_o_filtro_de_usina_tem_a_que_nao_parou(cliente_tela, paradas, entrar, monkeypatch):  # noqa: F811
    """O clique na usina do gráfico é o filtro: a usina com 100% e sem ocorrência no mês precisa estar nele."""
    _servir(monkeypatch, _resp([p for p in PARADAS if p["usina_codigo"] == "THPN-ALT100"]))
    monkeypatch.setattr(DC, "_do_gerencial", lambda b, mes: {1, 2})
    html = _html(entrar(), "/t/cos/normalizacoes")
    assert '<option value="2">Brodowski 1 (0)</option>' in html


# o cliente-ocorrencias.js no node, com uma página de mentira sem a lista (o gráfico sozinho): 2 usinas, 3 dias fechados de 31
NODE = r"""
class E {
  constructor(tag) { this.tagName = tag.toUpperCase(); this.children = []; this.attrs = {}; this.ls = {}; this.hidden = false;
    this.className = ""; this.t = ""; this.style = {setProperty() {}}; this.offsetLeft = 0; this.offsetWidth = 10; this.clientWidth = 500; }
  set textContent(v) { this.t = String(v); this.children = []; }
  get textContent() { return this.t + this.children.map(c => c.textContent).join(""); }
  appendChild(c) { c.parentNode = this; this.children.push(c); return c; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
  addEventListener(t, f) { (this.ls[t] = this.ls[t] || []).push(f); }
  disparar(t) { (this.ls[t] || []).forEach(f => f({preventDefault() {}, target: this})); }
  todos() { return this.children.flatMap(c => [c, ...c.todos()]); }
  querySelectorAll(s) { return this.todos().filter(e => s === "button" ? e.tagName === "BUTTON" : e.className.split(" ").includes(s.slice(1))); }
  querySelector(s) { return this.querySelectorAll(s)[0] || null; }
  contains() { return false; }
  getBoundingClientRect() { return {left: 0, width: 10}; }
  scrollIntoView() {}
  focus() {}
}
const D = {dias: ["2026-10-01", "2026-10-02", "2026-10-03"], n: 31, usinas: JSON.parse(process.argv[2])};
const ids = {"cli-disp": new E("div"), "cli-disp-t": new E("h2"), "cli-disp-dados": Object.assign(new E("script"), {t: JSON.stringify(D)})};
const sels = {"[data-cli-disp-volta]": new E("button"), ".cli-disp": new E("section"), '[data-cli-n="disp"]': new E("b"),
              '[data-cli-nota="usina"]': new E("span"), '[data-cli-nota="dia"]': new E("span")};
globalThis.window = globalThis;
globalThis.document = {activeElement: null, createElement: t => new E(t), getElementById: i => ids[i] || null,
                       querySelector: s => sels[s] || null, querySelectorAll: () => []};
require(process.argv[1]);
const caixa = ids["cli-disp"], volta = sels["[data-cli-disp-volta]"], foto = () => ({titulo: ids["cli-disp-t"].textContent,
  volta: !volta.hidden, numero: sels['[data-cli-n="disp"]'].textContent, usinas: caixa.querySelectorAll(".cli-disp-u").map(u => u.textContent),
  dias: caixa.querySelectorAll(".cli-disp-d").length, valores: caixa.querySelectorAll(".cli-disp-v").map(v => v.textContent)});
const fotos = [foto()];
const u = caixa.querySelectorAll(".cli-disp-u")[0];
if (u) { u.disparar("click"); fotos.push(foto()); volta.disparar("click"); fotos.push(foto()); }
process.stdout.write(JSON.stringify(fotos));
"""


def _no_node(usinas):
    r = subprocess.run(["node", "-e", NODE, str(RAIZ / "nexus" / "static" / "cliente-ocorrencias.js"), json.dumps(usinas)],
                       capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
def test_o_clique_na_usina_abre_os_dias_com_o_valor_em_todos():
    lista, dias, volta = _no_node([{"id": 1, "n": "Altair", "k": 1, "d": [100, 40.5, 0], "m": 46.8},
                                   {"id": 2, "n": "Brodowski 1", "k": 3, "d": [100, 100, 100], "m": 100}])
    assert lista["titulo"] == "Disponibilidade por usina" and not lista["volta"] and lista["dias"] == 0
    assert lista["usinas"] == ["Altair46,8%", "Brodowski 1100%"] and lista["numero"] == "86,7%"
    assert dias["titulo"] == "Disponibilidade por dia em Altair" and dias["volta"] and dias["usinas"] == []
    assert dias["dias"] == 31 and dias["valores"] == ["100%", "40,5%", "0%"] and dias["numero"] == "46,8%"
    assert volta == lista


@pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
def test_o_cliente_de_uma_usina_so_ve_os_dias_direto():
    foto, = _no_node([{"id": 1, "n": "Altair", "k": 1, "d": [100, 40.5, 0], "m": 46.8}])
    assert foto["titulo"] == "Disponibilidade por dia em Altair" and not foto["volta"] and len(foto["valores"]) == 3


def test_o_mes_emitido_aponta_o_numero_oficial(cliente_tela, paradas, entrar, monkeypatch):  # noqa: F811
    assert "relatório emitido" not in _html(entrar(), "/t/cos/normalizacoes")
    from nexus.comando import kpi_mes as K
    monkeypatch.setattr(K, "ler", lambda cfg: {1: {"2026-10": {"disp": 99.5, "fonte": "relatorio emitido"}}})
    assert "relatório emitido" in _html(entrar(), "/t/cos/normalizacoes")


def test_sem_a_conta_a_lista_das_ocorrencias_continua(cliente_tela, paradas, entrar, monkeypatch):  # noqa: F811
    monkeypatch.setattr(DC, "do_mes", lambda *a, **k: 1 / 0)
    html = _html(entrar(), "/t/cos/normalizacoes")
    assert "17001" in html and "cli-disp-dados" not in html and "A disponibilidade não carregou agora" in html


# ── os filtros ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _linhas(html):
    return html.split("<tbody>", 1)[1].split("</tbody>", 1)[0].split("<tr")[1:]


def test_os_filtros_das_ocorrencias(cliente_tela, paradas, entrar):  # noqa: F811
    html = _html(entrar(), "/t/cos/normalizacoes")
    f = html.split('id="cli-oc-filtros"', 1)[1].split("</form>", 1)[0]
    assert 'data-fo="local"' in f and "filtros-os.js" in html                  # o padrão do Nexus, com as listas digitáveis
    assert re.findall(r'<select[^>]* name="([^"]+)"', f) == ["situacao", "usina", "falha", "protecao", "geracao"]
    assert re.findall(r"<option value=\"([^\"]+)\">27ABC", f) == ["27ABC"] and "Desligamento de usina (1)" in f
    assert "Coração" not in f
    um = next(x for x in _linhas(html) if "17001" in x)
    for atributo in ('data-situacao="normalizada"', 'data-usina="1"', 'data-falha="Desligamento de usina"',
                     'data-protecao="27ABC|59C"', 'data-geracao="Sim"', 'data-ini="2026-10-05"', 'data-fim="2026-10-05"'):
        assert atributo in um, atributo


def test_o_endereco_filtrado_volta_com_os_filtros_marcados(cliente_tela, paradas, entrar):  # noqa: F811
    html = _html(entrar(), "/t/cos/normalizacoes?usina=2&falha=Desligamento+de+usina&dia=2026-10-05&q=al")
    f = html.split('id="cli-oc-filtros"', 1)[1].split("</form>", 1)[0]
    assert re.search(r'<option value="2" selected>', f) and re.search(r'<option value="Desligamento de usina" selected>', f)
    assert 'value="al"' in f and 'data-dia="2026-10-05"' in html


def test_a_ocorrencia_do_grupo_das_pharmas_aparece_uma_vez_com_as_usinas_dela():
    """Medido em 22/12/2026: o COS escreve um código só para três usinas (`THPN-PHS100`), que não é de nenhuma no cadastro,
    e as ocorrências dele não apareciam na tela do cliente."""
    usina_de = {"THPN-PHS200": 8, "THPN-PHS300": 9}.get
    nomes = {8: "Pharmas 2", 9: "Pharmas 3"}
    i = {"registro": "x", "usina": "Pharmas", "usina_codigo": "THPN-PHS100", "situacao": "normalizada", "geracao_parou": True,
         "hora_real": True, "fora": 60, "fora_txt": "1 h", "equipamentos": [], "protecoes": []}
    from nexus.campo import versao_cliente as VCL
    r = VCL.ocorrencias([i, dict(i, registro="y", equipamentos_codigos=["THPN-PHS100-CABN3"])], usina_de, {8, 9}, nomes)
    assert [(x["usina"], x["usinas"]) for x in r["linhas"]] == [("Pharmas 2, Pharmas 3", [8, 9]), ("Pharmas 3", [9])]


# ── o Excel ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def _excel(c, query=""):
    r = c.get("/t/cos/normalizacoes?formato=xlsx" + query)
    assert r.status_code == 200 and r.mimetype.endswith("spreadsheetml.sheet"), r.mimetype
    assert re.search(r'filename="ocorrencias-thopen-2026-10-27\.xlsx"', r.headers["Content-Disposition"])
    return load_workbook(io.BytesIO(r.data))


def _tabela(ws):
    cab = [c.value for c in ws[5]]
    return [dict(zip(cab, [c.value for c in l])) for l in ws.iter_rows(min_row=6) if any(c.value is not None for c in l)]


def test_as_ocorrencias_baixam_em_excel_com_a_disponibilidade(cliente_tela, paradas, entrar):  # noqa: F811
    wb = _excel(entrar())
    assert wb.sheetnames == ["Ocorrências", "Disponibilidade"]
    um = next(x for x in _tabela(wb["Ocorrências"]) if str(x["OS"]) == "17001")
    assert um["Usina"] == "Altair" and um["Falha"] == "Desligamento de usina" and um["Situação"] == "Normalizada"
    assert um["Início"] == datetime(2026, 10, 5, 3, 0) and um["Normalização"] == datetime(2026, 10, 5, 12, 30)
    assert um["Indisponível (h)"] == 9.5 and um["Proteções"] == "27ABC, 59C" and um["Geração parou"] == "Sim"
    disp = _tabela(wb["Disponibilidade"])
    assert [x["Usina"] for x in disp] == ["Todas, pela potência", "Altair", "Brodowski 1"]
    assert disp[1]["05/10"] == 0.5 and round(disp[1]["Mês"], 4) == 0.9808
    ws = wb["Ocorrências"]
    centro = {c.value: ws.cell(6, c.column).alignment.horizontal for c in ws[5]}
    assert centro.pop("Usina") == "left" and set(centro.values()) == {"center"}
    texto = " ".join(str(c.value) for w in wb for l in w.iter_rows() for c in l)
    for interno in ("Fulana", "Beltrano", "Coração", "17003"):
        assert interno not in texto, interno


def test_o_excel_leva_os_filtros_da_tela(cliente_tela, paradas, entrar):  # noqa: F811
    c = entrar()

    def os_(q):
        return sorted(str(x["OS"]) for x in _tabela(_excel(c, q)["Ocorrências"]))
    assert os_("") == ["17001", "17002", "17010"]
    assert os_("&situacao=andamento") == ["17010"] and os_("&usina=2") == ["17002"] and os_("&usina=1&usina=2") == os_("")
    assert os_("&falha=Desligamento+de+usina") == ["17001"] and os_("&protecao=59C") == ["17001", "17010"]
    assert os_("&geracao=N%C3%A3o") == ["17002"] and os_("&dia=2026-10-05") == ["17001"] and os_("&q=brodowski") == ["17002"]
    # a usina de outro cliente no endereço não traz nada dela
    assert os_("&usina=3") == []
    assert [x["Usina"] for x in _tabela(_excel(c, "&usina=2")["Disponibilidade"])] == ["Brodowski 1"]


# ── o estilo ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _css(nome="campo.css"):
    from pathlib import Path
    return (Path(__file__).resolve().parents[1] / "nexus/static" / nome).read_text(encoding="utf-8")


def test_o_numero_da_os_e_verde_e_sem_sublinhado():
    css = _css()
    regra = re.search(r"\n\.vc-os\{([^}]*)\}", css).group(1)
    assert "color:var(--verde-texto)" in regra and "text-decoration:none" in regra and "underline" not in regra
    assert "underline" not in re.search(r"\n\.vc-os:hover\{([^}]*)\}", css).group(1)
    assert ".cli-kb-c .q-c-os{color:var(--verde-texto)}" in css                      # o cartão do Quadro da semana


def test_as_tabelas_do_cliente_sao_centralizadas_menos_a_usina_das_ocorrencias():
    css = _css()
    assert not re.search(r"\.(cli-ch-tb|cli-oc-tb) th,[^{]*\{text-align:left\}", css)
    # o resumo de cada usina no Almoxarifado e nos Extintores é uma grade, não uma tabela: segue a mesma regra
    assert re.search(r"\.cli-us > summary > \*,\.cli-us-cab > \*\{text-align:center", css)
    assert not re.search(r"\.cli-ronda-tb th:first-child[^{]*\{text-align:left\}", css) and ".vc-esq" not in css
    assert ".cli-oc-tb th.cli-oc-onde,.cli-oc-tb td.cli-oc-onde{text-align:left}" in css
