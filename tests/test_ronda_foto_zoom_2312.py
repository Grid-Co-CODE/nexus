"""A foto da ronda com zoom, e a barra lateral que fecha no clique fora (23/12/2026). Levi: "ao abrir a foto, eu quero
conseguir dar zoom, que nem eu dou quando eu abro o anexo lá do OS Creator Web" e "se eu clicar fora ela não some, seria
interessante se eu clicasse fora ela sumisse".
- a conta do `foto-zoom.js` é a MESMA do visor do OS Creator (`os_acoes.js`): as duas rodam aqui, no node, lado a lado;
- a caixa tem a barra do − / 100% / + e fica acima da barra lateral;
- clicar fora fecha a barra; dentro dela, na foto ampliada ou na OS aberta por cima, não; em outra ronda, troca."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1] / "nexus"
ZOOM = RAIZ / "static/foto-zoom.js"
VISOR = RAIZ / "torres/oscreator/os_creator/os_web/static/os_acoes.js"
PEDACOS = RAIZ / "torres/campo/templates/campo"
precisa_node = pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")


def _node(js, *args):
    r = subprocess.run(["node", "-e", js, *map(str, args)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


@precisa_node
def test_a_conta_do_zoom_e_a_mesma_do_anexo_do_os_creator():
    pares = _node(r"""
      const fs = require('fs'), nada = () => {};
      global.window = {addEventListener: nada}; global.location = {origin: 'http://x'};
      global.document = {addEventListener: nada, readyState: 'complete', querySelectorAll: () => []};
      for (const a of process.argv.slice(1)) new Function(fs.readFileSync(a, 'utf8'))();
      const A = window.FotoZoom, B = window.OsAcoes, foto = {w: 800, h: 600}, caixa = {w: 1000, h: 600}, out = [];
      for (const s of [1, 1.2, 1.5, 2, 2.5, 2.6, 4, 6]) {
        out.push([A.passo(s, 1), B.passoZoom(s, 1)], [A.passo(s, -1), B.passoZoom(s, -1)]);
        for (const [px, py] of [[0, 0], [300, 200], [-390, 290], [900, -900]])
          for (const z of [{s: 1, x: 0, y: 0}, {s: 2.5, x: -450, y: -300}, {s: 3, x: 100, y: 50}])
            out.push([A.noPonto(z, s, px, py, foto, caixa), B.zoomNoPonto(z, s, px, py, foto, caixa)],
                     [A.clique(z, px, py, foto, caixa), B.cliqueZoom(z, px, py, foto, caixa)]);
      }
      console.log(JSON.stringify(out));""", ZOOM, VISOR)
    assert len(pares) > 150
    for meu, dele in pares:
        assert meu == (pytest.approx(dele) if isinstance(dele, dict) else dele)


def test_a_caixa_da_foto_tem_a_barra_do_zoom_e_fica_acima_da_barra_lateral():
    html = (PEDACOS / "_ronda_fotos_caixa.html").read_text(encoding="utf-8")
    for pedaco in ('data-z="menos"', 'data-z="ajustar"', 'data-z="mais"', "foto-zoom.js", "zoom.tecla(ev.key)", "zoom.voltar();"):
        assert pedaco in html, pedaco
    assert html.index("foto-zoom.js") < html.index("FotoZoom.ligar(")
    css = (RAIZ / "static/campo.css").read_text(encoding="utf-8")
    z = {c: int(re.search(re.escape(c) + r"\{position:fixed;[^}]*?z-index:(\d+)", css).group(1)) for c in (".cn-caixa-foto", ".rd-gaveta")}
    assert z[".cn-caixa-foto"] > z[".rd-gaveta"]
    assert "cursor:zoom-in" in css and "touch-action:none" in css


@precisa_node
def test_clicar_fora_fecha_a_barra_e_clicar_dentro_nao():
    script = re.search(r"<script>(.*?)</script>", (PEDACOS / "_ronda_gaveta.html").read_text(encoding="utf-8"), re.S).group(1)
    r = _node(r"""
      const ouve = {}, liga = (t, f) => (ouve[t] = ouve[t] || []).push(f), nada = () => {};
      const classes = {add: nada, remove: nada};
      const corpo = {addEventListener: nada, querySelector: () => null, scrollTop: 0}, x = {};
      const gaveta = {hidden: true, querySelector: (s) => s === '.rd-gaveta-corpo' ? corpo : {addEventListener: (t, f) => { x.clica = f; }}};
      global.document = {getElementById: () => gaveta, addEventListener: liga, body: {classList: classes, contains: () => true},
        contains: (a) => !a.solto, querySelector: () => null};
      global.fetch = () => new Promise(nada); global.clearInterval = nada;
      new Function(process.argv[1])();
      // um alvo de mentira: `em` são os seletores dentro dos quais ele está
      const alvo = (em, mais) => Object.assign({closest: (s) => s.split(',').some((p) => em.includes(p.trim())) ? {} : null}, mais);
      let foco = 0;
      const linha = () => { const tr = {classList: classes, dataset: {detalhe: '/x'}, focus: () => { foco++; }};
        return {closest: (s) => s.split(',').some((p) => p.trim() === 'tr[data-detalhe]') ? tr : null}; };
      const clica = (a, desce) => { ouve.pointerdown[0]({target: desce || a}); ouve.click[0]({target: a}); return !gaveta.hidden; };
      const abre = () => clica(linha()), fora = alvo([]), dentro = alvo(['.rd-gaveta']), out = {};
      out.abriu = abre();
      out.dentro = clica(dentro);
      out.foto = clica(alvo(['.cn-caixa-foto']));
      out.os = clica(alvo(['.os-modal']));
      out.sumiu_no_clique = clica(alvo([], {solto: true}));
      out.selecionou_texto = clica(fora, dentro);
      out.outra_ronda = clica(linha());
      out.fora = clica(fora);
      out.foco_ficou_no_clique = foco === 0;
      abre(); x.clica({}); out.no_x = !gaveta.hidden; out.foco_volta_no_x = foco === 1;
      out.fechada_e_fora = clica(fora);
      console.log(JSON.stringify(out));""", script)
    assert r == {"abriu": True, "dentro": True, "foto": True, "os": True, "sumiu_no_clique": True, "selecionou_texto": True,
                 "outra_ronda": True, "fora": False, "foco_ficou_no_clique": True, "no_x": False, "foco_volta_no_x": True,
                 "fechada_e_fora": False}


@precisa_node
def test_o_detalhe_que_ja_esta_na_pagina_abre_sem_pedir_nada_ao_servidor():
    """29/12/2026, os Chamados do cliente: o `data-detalhe` que começa com # é um <template> da página, e a linha do `?os=` já
    chega aberta."""
    script = re.search(r"<script>(.*?)</script>", (PEDACOS / "_ronda_gaveta.html").read_text(encoding="utf-8"), re.S).group(1)
    r = _node(r"""
      const nada = () => {}, classes = {add: nada, remove: nada}, ouve = {}, pedidos = [];
      const corpo = {addEventListener: nada, querySelector: () => null, scrollTop: 9, innerHTML: ''};
      const gaveta = {hidden: true, querySelector: (s) => s === '.rd-gaveta-corpo' ? corpo : {addEventListener: nada}};
      const linha = (d) => ({classList: classes, dataset: {detalhe: d}, focus: nada});
      let chegada = linha('#cli-ch-1');
      global.document = {getElementById: (i) => i === 'rd-gaveta' ? gaveta : i === 'cli-ch-1' ? {innerHTML: 'UM'} : i === 'cli-ch-2' ? {innerHTML: 'DOIS'} : null,
        addEventListener: (t, f) => (ouve[t] = ouve[t] || []).push(f), body: {classList: classes, contains: () => true}, contains: () => true,
        querySelector: (s) => s === 'tr[data-rg-abrir]' ? chegada : null};
      global.fetch = (u) => { pedidos.push(u); return new Promise(nada); }; global.clearInterval = nada;
      new Function(process.argv[1])();
      const out = {chegou: [!gaveta.hidden, corpo.innerHTML]};
      const clica = (seletor, d) => { const a = {closest: (s) => s.split(',').some((p) => p.trim() === seletor) ? linha(d) : null};
        ouve.pointerdown[0]({target: a}); ouve.click[0]({target: a}); };
      clica('li[data-detalhe]', '#cli-ch-2'); out.item = [!gaveta.hidden, corpo.innerHTML, corpo.scrollTop, pedidos.length];
      clica('tr[data-detalhe]', '/t/x'); out.servidor = pedidos;
      console.log(JSON.stringify(out));""", script)
    assert r == {"chegou": [True, "UM"], "item": [True, "DOIS", 0, 0], "servidor": ["/t/x"]}
