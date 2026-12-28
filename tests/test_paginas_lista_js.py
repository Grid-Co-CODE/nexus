"""O paginas-lista.js (23/12/2026, a lista em páginas de toda tela), rodado no node com uma tabela de mentira.

Levi, nas Rondas: "Faz por página, página 1, 2, 3. E aí tem o contador ali do lado inferior direito. Quantas linhas tem
cada página". Aqui: quantas linhas cabem na tela, os números e as setas, o filtro que esconde linhas, a volta à página 1
ao ordenar e a linha que continua à vista quando a janela muda de tamanho."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "nexus" / "static" / "paginas-lista.js"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")

PAGINA = r"""
const CENA = JSON.parse(process.argv[2]);
const ouvintes = {}, janela = {};
function el(tag) {
  const cl = new Set(), ls = {};
  return {tag, attrs: {}, filhos: [], style: {}, hidden: false, disabled: false, title: "", _t: "", html: "",
    classList: {add: c => cl.add(c), remove: c => cl.delete(c), contains: c => cl.has(c)},
    get className() { return [...cl].join(" "); }, set className(v) { cl.clear(); v.split(" ").forEach(c => cl.add(c)); },
    get textContent() { return this._t; }, set textContent(v) { this._t = String(v); this.filhos = []; },
    set innerHTML(v) { this.html = v; },
    setAttribute(k, v) { this.attrs[k] = String(v); }, getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    hasAttribute(k) { return k in this.attrs; }, appendChild(f) { this.filhos.push(f); return f; },
    addEventListener(t, f) { (ls[t] = ls[t] || []).push(f); }, click() { if (!this.disabled) (ls.click || []).forEach(f => f()); },
    getBoundingClientRect: () => ({height: 38, top: 0}), querySelector: () => null, focus() {}, scrollIntoView() {}, closest: () => null};
}
const linhas = Array.from({length: CENA.linhas}, () => el("tr"));
let maior = 0;                                          // quantas linhas estavam à mostra na hora de medir a altura
linhas.forEach(l => { l.getBoundingClientRect = () => { maior = Math.max(maior, linhas.filter(x => !x.classList.contains("pl-fora")).length); return {height: 38, top: 0}; }; });
const corpo = {rows: linhas, getBoundingClientRect: () => ({top: CENA.topo})};
const caixa = el("section"), tabela = el("table");
Object.assign(tabela, {tBodies: [corpo], tHead: {offsetHeight: 36}, parentNode: el("div"), closest: () => caixa});
tabela.attrs["data-paginas"] = CENA.fixo || "";
globalThis.window = globalThis;
Object.assign(window, {innerWidth: CENA.largura, innerHeight: CENA.altura, scrollY: 0, addEventListener(t, f) { janela[t] = f; }});
globalThis.setTimeout = f => f();
globalThis.clearTimeout = () => {};
globalThis.document = {createElement: el, addEventListener(t, f) { ouvintes[t] = f; },
  querySelectorAll: () => [tabela]};
require(process.argv[1]);
const pe = caixa.filhos[0];
function ver() {
  const [nums, conta] = pe.filhos, vis = linhas.map((l, i) => l.hidden || l.classList.contains("pl-fora") ? -1 : i).filter(i => i >= 0);
  const m = maior; maior = 0;
  return {medindo: m, de: vis[0], ate: vis[vis.length - 1], n: vis.length, conta: conta.textContent, sumiu: pe.hidden,
    casas: nums.filhos.map(b => b.html ? (b.disabled ? "x" : "s") : b.textContent).join(" "),
    pag: (nums.filhos.find(b => b.attrs["aria-current"]) || {textContent: ""}).textContent};
}
const saida = [ver()];
for (const [acao, v] of CENA.passos || []) {
  const nums = pe.filhos[0].filhos;
  if (acao === "proxima") nums[nums.length - 1].click();
  if (acao === "anterior") nums[0].click();
  if (acao === "pagina") nums.find(b => b.textContent === String(v)).click();
  if (acao === "esconde") { linhas.forEach((l, i) => { l.hidden = i >= v; }); PaginasLista.refazer(tabela); }
  if (acao === "ordena") ouvintes.ordenada({target: tabela});
  if (acao === "janela") { window.innerHeight = v; janela.resize(); }
  saida.push(ver());
}
process.stdout.write(JSON.stringify(saida));
"""


def _rodar(linhas=423, altura=900, largura=1440, topo=313, fixo="", passos=()):
    cena = dict(linhas=linhas, altura=altura, largura=largura, topo=topo, fixo=fixo, passos=[list(p) for p in passos])
    r = subprocess.run(["node", "-e", PAGINA, str(JS), json.dumps(cena)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def test_a_pagina_tem_as_linhas_que_cabem_na_tela():
    ini = _rodar()[0]
    assert (ini["n"], ini["conta"], ini["casas"]) == (13, "13 linhas por página", "x 1 2 3 4 5 … 33 s")
    assert _rodar(altura=640)[0]["n"] == 6 and _rodar(altura=300)[0]["n"] == 6       # nunca menos de 6
    assert _rodar(fixo="25")[0]["conta"] == "25 linhas por página"
    cel = _rodar(largura=390, altura=844)[0]
    assert (cel["n"], cel["casas"]) == (10, "x 1 2 3 … 43 s")


def test_as_setas_e_os_numeros():
    p = _rodar(passos=[("proxima", 0), ("pagina", 5), ("proxima", 0), ("pagina", 33), ("anterior", 0)])
    assert [(x["pag"], x["de"], x["n"]) for x in p] == [("1", 0, 13), ("2", 13, 13), ("5", 52, 13), ("6", 65, 13), ("33", 416, 7), ("32", 403, 13)]
    # sempre as mesmas 7 casas: a seta não anda debaixo do dedo
    assert [x["casas"] for x in p[3:5]] == ["s 1 … 5 6 7 … 33 s", "s 1 … 29 30 31 32 33 x"]
    # toda página leva a próxima, sem pular nem repetir linha
    todas = _rodar(linhas=100, passos=[("proxima", 0)] * 7)
    assert [(x["de"], x["ate"]) for x in todas] == [(i * 13, min(i * 13 + 12, 99)) for i in range(8)] and todas[-1]["casas"].endswith("x")


def test_o_filtro_a_ordem_e_a_janela():
    p = _rodar(passos=[("pagina", 3), ("esconde", 4), ("esconde", 0), ("esconde", 423), ("pagina", 3), ("ordena", 0),
                       ("pagina", 4), ("janela", 640)])
    # o filtro volta à página 1; com uma página só, saem os botões e fica a conta; sem linha, sai tudo
    assert (p[2]["n"], p[2]["conta"], p[2]["casas"]) == (4, "4 linhas", "") and p[3]["sumiu"] is True
    assert p[4]["pag"] == "1" and p[6]["pag"] == "1"                                  # ordenar também
    # a janela encolheu na página 4 (da linha 39 em diante): a linha 39 continua à vista
    assert p[7]["de"] == 39 and p[8]["n"] == 6 and p[8]["de"] <= 39 <= p[8]["ate"]


def test_para_medir_a_altura_so_cinco_linhas_aparecem():
    """23/12/2026, o Histórico do OS Creator com 2.000 OS: mostrar todas para medir custava meio segundo por clique na seta."""
    p = _rodar(linhas=2000, passos=[("proxima", 0), ("janela", 640)])
    assert all(x["medindo"] <= 13 for x in p) and [x["n"] for x in p] == [13, 13, 6]
    assert p[2]["de"] <= 13 <= p[2]["ate"]                                              # a linha que estava à vista ficou
