"""O "Ler tudo" do pop-up do tempo real (22/12/2026), com o sala-avisos.js rodado no node numa página de mentira.

Levi: "quero um botão discreto de 'ler tudo' para tirar todas as notificações da tela quando for mais que uma". Fecha os da
tela E os da fila: se a fila ficasse, os próximos três entrariam no lugar e a pessoa clicaria de novo. Não marca visto no
sino: é o X em cada aviso."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "nexus" / "static" / "sala-avisos.js"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")

PAGINA = r"""
const CENA = JSON.parse(process.argv[2]);
function el(tag) {
  const ls = {}, cls = new Set();
  return {tag, filhos: [], pai: null, attrs: {}, hidden: false, textContent: "",
    get className() { return [...cls].join(" "); },
    set className(v) { cls.clear(); String(v).split(/\s+/).filter(Boolean).forEach(c => cls.add(c)); },
    classList: {add: c => cls.add(c), remove: c => cls.delete(c), contains: c => cls.has(c)},
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    setAttribute(k, v) { this.attrs[k] = String(v); },
    addEventListener(t, f) { (ls[t] = ls[t] || []).push(f); },
    click() { (ls.click || []).forEach(f => f({})); },
    get firstChild() { return this.filhos[0] || null; },
    appendChild(f) { return this.insertBefore(f, null); },
    insertBefore(f, ref) {
      f.remove && f.pai && f.remove();
      f.pai = this; const i = ref ? this.filhos.indexOf(ref) : -1;
      if (i < 0) this.filhos.push(f); else this.filhos.splice(i, 0, f);
      return f;
    },
    remove() { if (this.pai) { this.pai.filhos = this.pai.filhos.filter(x => x !== this); this.pai = null; } },
    todos() { return this.filhos.flatMap(f => [f, ...f.todos()]); },
    querySelectorAll(sel) {
      const semSai = sel.endsWith(":not(.sai)"), c = sel.replace(":not(.sai)", "").slice(1);
      return this.todos().filter(e => e.classList.contains(c) && !(semSai && e.classList.contains("sai")));
    },
    querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }};
}
const pilha = el("div"); pilha.hidden = true;
pilha.attrs = {"data-url": "/avisos", "data-visto": "/visto", "data-seq": "1", "data-raiz": ""};
const guarda = {"nexus.sala.avisos.abertos": JSON.stringify(CENA.abertos)}, pedidos = [], tempos = [], outros = {};
globalThis.window = globalThis;
globalThis.localStorage = {getItem: k => k in guarda ? guarda[k] : null, setItem(k, v) { guarda[k] = String(v); }};
globalThis.FormData = class { append() {} };
globalThis.fetch = u => { pedidos.push(u); return new Promise(() => {}); };
globalThis.requestAnimationFrame = f => f();
globalThis.setTimeout = (f, ms) => { if (ms < 1000) tempos.push(f); };
globalThis.setInterval = () => {};
globalThis.addEventListener = (t, f) => { (outros[t] = outros[t] || []).push(f); };
globalThis.document = {visibilityState: "visible", getElementById: id => id === "tr-pilha" ? pilha : null,
  querySelector: () => null, addEventListener() {}, createElement: el};
const passar = () => { while (tempos.length) tempos.shift()(); };
const foto = () => ({cartoes: pilha.querySelectorAll(".tr-pop").length, botao: pilha.querySelectorAll(".tr-ler").length,
  fila: (pilha.querySelector(".tr-mais") || {}).textContent || "", oculta: pilha.hidden,
  guardados: JSON.parse(guarda["nexus.sala.avisos.abertos"]).length,
  ultimo: pilha.filhos.length ? pilha.filhos[pilha.filhos.length - 1].className : ""});
require(process.argv[1]);
const fotos = [foto()];
for (const p of CENA.passos) {
  if (p === "ler") pilha.querySelector(".tr-ler").click();
  if (p === "x") pilha.querySelector(".tr-pop-x").click();
  if (p === "outra-aba-leu") {
    guarda["nexus.sala.avisos.abertos"] = "[]";
    outros.storage.forEach(f => f({key: "nexus.sala.avisos.abertos", newValue: "[]"}));
  }
  passar(); fotos.push(foto());
}
console.log(JSON.stringify({fotos, pedidos}));
"""


def _rodar(n, *passos):
    abertos = [{"id": 10 + i, "usina": f"Usina Teste {i}", "hora": "08:40", "partes": [["1 tracker parou", "alerta"]],
                "quais": "Tracker 1", "link": ""} for i in range(1, n + 1)]
    r = subprocess.run(["node", "-e", PAGINA, str(JS), json.dumps({"abertos": abertos, "passos": passos})],
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_com_um_aviso_so_nao_ha_ler_tudo():
    f = _rodar(1)["fotos"][0]
    assert f["cartoes"] == 1 and f["botao"] == 0


def test_com_dois_o_botao_aparece_embaixo_da_pilha_e_sai_quando_sobra_um():
    antes, depois = _rodar(2, "x")["fotos"]
    assert antes["cartoes"] == 2 and antes["botao"] == 1 and antes["fila"] == "" and antes["ultimo"] == "tr-pe"
    assert depois["cartoes"] == 1 and depois["botao"] == 0


def test_ler_tudo_fecha_os_da_tela_e_os_da_fila_sem_marcar_visto():
    r = _rodar(5, "ler")
    antes, depois = r["fotos"]
    assert antes["cartoes"] == 3 and antes["botao"] == 1 and antes["fila"] == "+2 avisos na fila"
    assert depois == {"cartoes": 0, "botao": 0, "fila": "", "oculta": True, "guardados": 0, "ultimo": ""}
    assert "/visto" not in r["pedidos"], "o sino segue com o que a pessoa ainda não abriu"


def test_a_fila_anda_no_x_e_o_ler_tudo_de_outra_aba_limpa_esta():
    antes, x, outra = _rodar(5, "x", "outra-aba-leu")["fotos"]
    assert x["cartoes"] == 3 and x["fila"] == "+1 aviso na fila" and x["ultimo"] == "tr-pe"
    assert outra["cartoes"] == 0 and outra["botao"] == 0 and outra["oculta"] is True
