"""As listas do OS Creator em páginas e a barra de carga de 0 a 100% (Levi, 23/12/2026: "uma visão de uma lista que cabia na tela
e dava para passar. Ficou bem melhor do que ser um scroll gigante"; "para todo tipo de carregamento que for demorar, tem que
ter uma barra ali contando de 0 a 100%").

A conta das linhas, das setas e dos números é do `paginas-lista.js` do Nexus (tests/test_paginas_lista_js.py); aqui: a cópia que o
OS Creator serve é a mesma, as três telas a usam, a cor fica só no que pede ação, e a barra (no node, com o relógio na mão)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from test_oscreator_historico_central import TODA, _cliente, _encher, _hist, fr  # noqa: F401  (fixture)

AQUI = Path(__file__).resolve().parents[1]
WEB = AQUI / "nexus/torres/oscreator/os_creator/os_web"
CSS = (WEB / "static/os.css").read_text(encoding="utf-8")


# ── a lista ──
def test_a_copia_das_paginas_e_a_do_nexus():
    """O OS Creator roda numa moldura sem os arquivos do Nexus: ele serve a cópia. Mudou um, muda o outro."""
    original = (AQUI / "nexus/static/paginas-lista.js").read_bytes().replace(b"\r\n", b"\n")
    assert (WEB / "static/paginas-lista.js").read_bytes().replace(b"\r\n", b"\n") == original


def test_o_historico_sai_na_lista_em_paginas(fr):                                   # noqa: F811
    _encher()
    for modo, classe in (("criadas", "lp-t--geral"), ("cos", "lp-t--cos")):
        h = _hist(_cliente(TODA), "modo=%s&pessoa=TODOS" % modo)
        caixa = h.split('<div class="lp-caixa" data-paginas-caixa>', 1)[1].split("</section>", 1)[0]
        assert re.search(r'<table class="os-tbl os-hist lp-t %s" id="tab_hist" data-paginas>' % classe, caixa)
        assert 'id="hist_vazio" hidden' in caixa                                     # a busca sem resultado diz isso na tabela
        assert h.index("function aplica()") < h.index("/os/static/paginas-lista.js?v=")   # o filtro roda antes de contar as linhas
        # cor só no que pede ação: o status que espera a aprovação
        for classe_td, st in re.findall(r'<td class="k-status([^"]*)">([^<]*)</td>', h):
            assert ("lp-pede" in classe_td) is (st == "Em Verificação"), st
        assert "os-status" not in caixa


def test_as_solicitacoes_e_o_historico_do_ativo_tambem():
    for tela, tabela in (("solic_hist.html", 'class="os-tbl lp-t lp-t--solic" id="hs_tab" data-paginas'),
                         ("historico_ativo.html", 'class="os-tbl os-hist lp-t lp-t--ativo" id="iv_tab" data-paginas')):
        h = (WEB / "templates" / tela).read_text(encoding="utf-8")
        assert tabela in h and '<div class="lp-caixa" data-paginas-caixa>' in h and "estatico('paginas-lista.js')" in h, tela
    # quem muda as linhas avisa as páginas, e a linha do "nenhuma" não conta como linha
    js = (WEB / "static/solic_hist.js").read_text(encoding="utf-8")
    assert "PaginasLista.refazer($('hs_tab'))" in js and 'class="vazio" data-sem-pagina' in js
    h = (WEB / "templates/historico_ativo.html").read_text(encoding="utf-8")
    assert 'PaginasLista.refazer(document.getElementById("iv_tab"))' in h and 'class="vazio" data-sem-pagina id="iv_vazio"' in h


def test_as_colunas_somam_a_largura_da_tabela():
    """Largura em % com `table-layout: fixed`: passou de 100, a tabela aperta as datas; faltou, sobra coluna torta."""
    folhas = {"geral": CSS, "cos": CSS, "solic": (WEB / "static/solic_pcm.css").read_text(encoding="utf-8"),
              "ativo": (WEB / "static/investigar.css").read_text(encoding="utf-8")}
    for nome, css in folhas.items():
        soma = 0.0
        for alvo, w in re.findall(r"\.lp-t--%s (:is\([^)]*\)|\.k-\w+)\{width:([\d.]+)%%\}" % nome, css):
            soma += float(w) * len(re.findall(r"\.k-", alvo))
        assert 99.5 <= soma <= 101.5, (nome, soma)


def test_as_cores_da_lista_tem_o_par_claro():
    escuro = CSS.split(":root{", 1)[1].split("}", 1)[0]
    claro = CSS.split('html[data-tema="claro"]{', 1)[1].split("}", 1)[0]
    nomes = set(re.findall(r"(--lp-[\w-]+):", escuro)) - {"--lp-seta"}                # a seta é a forma, não a cor
    assert nomes and nomes == set(re.findall(r"(--lp-[\w-]+):", claro))
    bloco = CSS.split("/* ── a lista em páginas", 1)[1].split("/* a barra de carga de 0 a 100%", 1)[0]
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", bloco)                       # cor só por token


# ── a barra ──
def test_o_circulo_saiu():
    for arq in list((WEB / "static").glob("*.*")) + list((WEB / "templates").glob("*.html")):
        assert "carga-anel" not in arq.read_text(encoding="utf-8", errors="ignore"), arq.name
    base = (WEB / "templates/base.html").read_text(encoding="utf-8")
    # o carga.js e o os.css mudaram juntos: com a versão no endereço, o navegador não junta um velho com o outro novo
    for arq in ("os.css", "abas.css", "carga.js", "abas.js"):
        assert "estatico('%s')" % arq in base


PAGINA = r"""
let agora = 1000000, timers = [], prox = 1;
Date.now = () => agora;
globalThis.setInterval = (f, ms) => { timers.push({id: prox, f, ms, em: agora + ms, volta: true}); return prox++; };
globalThis.setTimeout = (f, ms) => { timers.push({id: prox, f, ms: ms || 0, em: agora + (ms || 0)}); return prox++; };
globalThis.clearInterval = globalThis.clearTimeout = (id) => { timers = timers.filter(t => t.id !== id); };
async function passa(ms) {
  const fim = agora + ms;
  for (;;) {
    await null; await null; await null; await null; await null; await null;
    const t = timers.filter(x => x.em <= fim).sort((a, b) => a.em - b.em)[0];
    if (!t) break;
    agora = Math.max(agora, t.em);
    if (t.volta) t.em += t.ms; else timers = timers.filter(x => x !== t);
    t.f();
  }
  agora = fim;
}
function elem() {
  const partes = {}, cl = new Set();
  return {hidden: false, textContent: "", style: {}, attrs: {}, isConnected: true, partes, cl,
    set innerHTML(v) { this.html = v; }, get innerHTML() { return this.html || ""; },
    set className(v) { cl.clear(); v.split(" ").forEach(c => cl.add(c)); }, get className() { return [...cl].join(" "); },
    classList: {add: c => cl.add(c), remove: c => cl.delete(c), contains: c => cl.has(c)},
    setAttribute(k, v) { this.attrs[k] = v; }, getAttribute(k) { return this.attrs[k] || null; }, hasAttribute() { return false; },
    appendChild(f) { this.ultimo = f; return f; }, remove() {}, addEventListener() {},
    querySelector(s) { return partes[s] || (partes[s] = elem()); }};
}
const guarda = () => { const m = {}; return {getItem: k => k in m ? m[k] : null, setItem: (k, v) => { m[k] = String(v); }, removeItem: k => { delete m[k]; }}; };
globalThis.localStorage = guarda(); globalThis.sessionStorage = guarda();
globalThis.document = {addEventListener() {}, createElement: elem, body: elem(), referrer: ""};
globalThis.addEventListener = () => {};
globalThis.window = globalThis;
globalThis.location = {href: "http://x/os/historico?modo=cos", origin: "http://x", pathname: "/os/historico", search: "?modo=cos"};
const PROG = {feito: 0, total: 0};
globalThis.fetch = (u) => Promise.resolve({ok: true, status: 200, headers: {get: () => "application/json"}, json: () => Promise.resolve({...PROG})});
"""
CASOS = r"""
const pct = () => { const b = document.body.ultimo.querySelector(".carga-barra"); return parseInt(b.querySelector(".carga-pct").textContent); };
const caixa = () => document.body.ultimo;
(async () => {
  const s = {};
  // 1. a 1ª vez de uma tela: 3 s de referência; anda sem parar e não chega aos 100 antes da resposta
  let solta; const p1 = new Promise(r => { solta = r; });
  OsCarga.durante(p1, "Abrindo a OS…", OsCarga.chave("/os/os/23129?parcial=1"));
  await passa(200); s.escondida = caixa().hidden;                   // a que vem rápido não pisca
  await passa(100); s.aparece = !caixa().hidden;
  s.anda = []; for (let i = 0; i < 8; i++) { await passa(500); s.anda.push(pct()); }
  await passa(60000); s.preso = pct();
  solta(1); await passa(20); s.cheia = pct(); s.aindaAVista = !caixa().hidden;
  await passa(400); s.sumiu = caixa().hidden;
  s.aprendeu = JSON.parse(localStorage.getItem("osCargaTempos"));
  // 2. outra OS é a mesma tela: a barra segue o tempo aprendido
  localStorage.setItem("osCargaTempos", JSON.stringify({"GET /os/os/#": 10000}));
  let solta2; OsCarga.durante(new Promise(r => { solta2 = r; }), "Abrindo a OS…", OsCarga.chave("/os/os/99"));
  await passa(5000); s.metade = pct(); s.dica = caixa().querySelector(".carga-barra").querySelector(".carga-sub").textContent;
  // 3. outro carregamento emenda: a barra não volta
  let solta3; OsCarga.durante(new Promise(r => { solta3 = r; }), "Carregando…", "x");
  await passa(100); s.naoVolta = pct() >= s.metade;
  solta2(1); solta3(1); await passa(600); s.sumiuDeNovo = caixa().hidden;
  // 4. o Histórico conta os pedidos de verdade
  OsCarga.mostrar("tok"); PROG.feito = 2; PROG.total = 8; await passa(800);
  s.real = pct(); s.conta = caixa().querySelector(".carga-barra").querySelector(".carga-sub").textContent;
  PROG.feito = 8; await passa(800); s.montando = [pct(), caixa().querySelector(".carga-barra").querySelector(".carga-txt").textContent];
  // 5. a 1ª pintura do card: a janela sai e a mesma barra segue dentro dele
  const casa = elem(); casa.attrs["data-barra"] = "Carregando as tarefas…";
  OsCarga.esconder(casa); s.saiuDaFrente = caixa().hidden; s.dentro = parseInt(casa.querySelector(".carga-pct").textContent);
  casa.isConnected = false; await passa(300); s.relogios = timers.length;
  // 6. o que falhou não ensina o tempo
  localStorage.setItem("osCargaTempos", "{}");
  OsCarga.durante(Promise.reject(new Error("caiu")), "x", "GET /os/x").catch(() => {}); await passa(600);
  s.falha = localStorage.getItem("osCargaTempos");
  s.chaves = [OsCarga.chave("/os/historico?modo=cos&p=abc"), OsCarga.chave("/os/api/os/123/previa", "post")];
  console.log(JSON.stringify(s));
})();
"""


@pytest.fixture(scope="module")
def barra():
    if not shutil.which("node"):
        pytest.skip("sem node nesta máquina")
    js = PAGINA + (WEB / "static/carga.js").read_text(encoding="utf-8") + CASOS
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_a_barra_conta_de_0_a_100(barra):
    assert barra["escondida"] and barra["aparece"]
    assert barra["anda"] == sorted(barra["anda"]) and barra["anda"][0] < 30 and barra["anda"][-1] >= 90
    assert 95 <= barra["preso"] < 100                                      # 100 só com a resposta
    assert barra["cheia"] == 100 and barra["aindaAVista"] and barra["sumiu"]


def test_a_barra_aprende_o_tempo_de_cada_tela(barra):
    assert barra["aprendeu"]["GET /os/os/#"] > 60000
    assert barra["metade"] == 45 and barra["dica"] == "Costuma levar 10 s"
    assert barra["naoVolta"] and barra["sumiuDeNovo"] and barra["falha"] == "{}"
    assert barra["chaves"] == ["GET /os/historico cos", "POST /os/api/os/#/previa"]


def test_no_historico_a_barra_e_a_conta_dos_pedidos(barra):
    assert barra["real"] == 23 and barra["conta"] == "2 de 8 pedidos ao Fracttal"
    assert barra["montando"] == [95, "Montando a tabela…"]


def test_na_primeira_pintura_do_card_a_barra_segue_dentro_dele(barra):
    assert barra["saiuDaFrente"] and barra["dentro"] == 95 and barra["relogios"] == 0
    assert 'class="carga-barra" data-barra=' in (WEB / "templates/_os_previa.html").read_text(encoding="utf-8")
