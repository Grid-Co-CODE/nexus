"""O JavaScript da página do relatório de Garantias (16/12/2026) rodado no Node com um DOM de mentira: a ordem pela
última atualização e o Excel montado na própria página, aberto de volta no openpyxl. Fracttal e banco de mentira; nomes e
textos inventados (o repositório é público). Sem o Node, pula."""
import io
import json
import shutil
import subprocess

import pytest
from openpyxl import load_workbook

from test_oscreator_garantias_28_10 import tela  # noqa: F401 — a fixture é usada pelo nome

NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(not NODE, reason="sem o Node nesta máquina")

RODAR = r"""
const fs=require('fs');const html=fs.readFileSync(process.argv[2],'utf8');
const js=html.split('<script>')[1].split('</script>')[0];
const el=()=>({classList:{toggle(){}},style:{},addEventListener(){},innerHTML:'',textContent:'',value:'',dataset:{},hidden:true,focus(){}});
const els={};global.document={getElementById:id=>els[id]||(els[id]=el()),querySelectorAll:()=>[],querySelector:()=>null,activeElement:null,createElement:el,body:{appendChild(){}}};
global.getSelection=()=>'';global.window={print(){}};
const f=new Function(js+';return {planilha,linhas,SORT,$}')();
const cmd=JSON.parse(process.argv[3]);
if(cmd.sort)f.SORT.and=cmd.sort;
const rows=f.linhas();
if(cmd.xlsx)fs.writeFileSync(cmd.xlsx,Buffer.from(f.planilha(rows)));
console.log(JSON.stringify(cmd.html?f.$(cmd.html).innerHTML:rows.map(r=>r.os)));
"""


def _obs(i, os_, quando, texto):
    return {"id": i, "quando": quando, "os": os_, "tipo": "obs", "texto": texto, "quem": "", "email": "", "ativo": "",
            "extra": {}}


def _pagina(tela, tmp_path, extra):
    c, banco, _ = tela
    banco.extend(extra)
    html = c.post("/os/chamados/acompanhamento/relatorio", json={"clientes": ["Cliente A"]}).data
    (tmp_path / "p.html").write_bytes(html)
    (tmp_path / "rodar.js").write_text(RODAR, encoding="utf-8")
    return tmp_path


def _node(pasta, cmd):
    r = subprocess.run([NODE, str(pasta / "rodar.js"), str(pasta / "p.html"), json.dumps(cmd)], capture_output=True,
                       text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_ordenar_pela_ultima_atualizacao_segue_a_data(tela, tmp_path):
    p = _pagina(tela, tmp_path, [_obs("a", "9101", "2026-12-02T09:00:00-03:00", "Mais nova."),
                                 _obs("b", "9102", "2026-11-15T09:00:00-03:00", "Mais velha.")])
    assert _node(p, {"sort": ["cd", 1]}) == ["9102", "9101"]
    assert _node(p, {"sort": ["cd", -1]}) == ["9101", "9102"]


def test_o_excel_abre_com_o_historico_longo_cortado_e_o_emoji_inteiro(tela, tmp_path):
    longas = [_obs("l%d" % i, "9101", "2026-11-%02dT09:00:00-03:00" % (i + 1), "x" * 2000) for i in range(20)]
    p = _pagina(tela, tmp_path, longas + [_obs("e", "9101", "2026-12-10T09:00:00-03:00", "Peça trocada \U0001F44D ok")])
    _node(p, {"xlsx": str(p / "a.xlsx")})
    ws = load_workbook(io.BytesIO((p / "a.xlsx").read_bytes())).active
    cab = [x.value for x in ws[1]]
    linha = {cab[i]: x.value for i, x in enumerate(ws[2])}
    assert linha["OS"] == 9101 and linha["Último comentário"] == "Peça trocada \U0001F44D ok"
    assert 30000 < len(linha["Histórico"]) <= 32767


def test_o_total_do_fornecedor_vai_entre_parenteses_ao_lado_do_nome(tela, tmp_path):
    """Levi, 16/12/2026: "Esse total aí no final das barras, eu colocaria ele entre parênteses ao lado do nome da marca
    [...] teria mais espaço para as barras"."""
    html = _node(_pagina(tela, tmp_path, []), {"html": "cfb"})
    assert '<span class="fn">Huawei (1)</span>' in html and '<span class="fn">STI (1)</span>' in html
    assert 'class="fv"' not in html
