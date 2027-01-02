"""As contas da visão Por cluster que rodam na página (static/pcm-quadro-cluster.js, 01/01/2027): o que vai para a fila
quando se move uma atividade (a OS inteira, a tarefa em todos os ativos ou só um ativo), onde cada tarefa está com a fila
por cima, o limite do dia e a ordem do turno. No node, com o mesmo script da página."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ST = Path(__file__).resolve().parents[1] / "nexus" / "static"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")

# tarefa: [OS, nome, código, equipamento, estado, horas, à noite, tipo, gravado]
D = {"tx": ["Recomposição de String", "Limpeza", "Limpeza do QGBT", "[Grid Co.] - MPM - Inversor"], "tps": ["Corretiva", "MPM", "MPA"],
     "dias": [{"id": x} for x in ("seg", "ter", "qua", "qui", "sex")], "turnos": ["Manhã", "Tarde", "Noite"], "ordem": {},
     "lim": {"dia": 6.15, "mpa": 5.1, "pos_noite": 3, "noite": 7.2, "noite_mpa": 10},
     "oss": {"1": [[0, 3]], "2": [[1, 2], [2, 1]], "3": [[0, 2], [1, 1]]},
     "clusters": [{"nome": "SP Teste 01", "fecha": {}, "outros": [1, 0, 0, 0, 0], "outros_noite": [0] * 5, "outros_mpa": []}],
     "g": [
         {"id": 0, "c": 0, "u": 0, "b": "plano", "d": "seg", "t": 0, "k": "um|recomposicao", "nome": "Recomposição", "p": 0,
          "tk": [["1", 0, "A-INVR1", "", 0, 1, 0, 0], ["1", 0, "A-INVR2", "", 0, 1, 0, 0], ["1", 0, "A-INVR3", "", 0, 1, 0, 0]]},
         {"id": 1, "c": 0, "u": 0, "b": "plano", "d": "seg", "t": 0, "k": "um|limpeza", "nome": "Limpeza", "p": 1,
          "tk": [["2", 1, "A-CAB1", "", 0, .5, 0, 0], ["2", 1, "A-CAB2", "", 0, .5, 0, 0]]},
         {"id": 2, "c": 0, "u": 0, "b": "plano", "d": "ter", "t": 2, "k": "um|mpa", "nome": "MPA", "p": 2,
          "tk": [["4", 3, "A-INVR1", "", 0, 2, 1, 2]]},
         {"id": 3, "c": 0, "u": 0, "b": "fora", "d": None, "t": None, "k": "um|fora", "nome": "Fora", "p": 0, "m": "Não coube",
          "tk": [["5", 1, "", "", 0, 1.5, 0, 0]]}]}


def _node(corpo, *dados):
    script = (f"require({json.dumps(str(ST / 'pcm-quadro.js'))}); require({json.dumps(str(ST / 'pcm-quadro-cluster.js'))});"
              f"const C = globalThis.QuadroCluster; const a = {json.dumps([D, *dados])}; const D = a[0];"
              f"process.stdout.write(JSON.stringify((function () {{ {corpo} }})()));")
    r = subprocess.run(["node", "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _alvos(tks):
    return [[x["os"], x["tarefa"], x["codigo"]] for x in _node("return C.alvos(D, a[1]);", tks)]


def test_alvos_a_os_inteira_a_tarefa_ou_o_ativo():
    g = D["g"]
    assert _alvos(g[0]["tk"]) == [["1", "", ""]]                                # todas as da OS: a OS inteira
    assert _alvos(g[0]["tk"][:2]) == [["1", D["tx"][0], "A-INVR1"], ["1", D["tx"][0], "A-INVR2"]]
    assert _alvos([["3", 0, "X1"], ["3", 0, "X2"]]) == [["3", D["tx"][0], ""]]    # a tarefa em todos os ativos dela
    # "Limpeza" também está dentro de "Limpeza do QGBT": pelo nome iria junto, então vai por ativo
    assert _alvos(g[1]["tk"]) == [["2", "Limpeza", "A-CAB1"], ["2", "Limpeza", "A-CAB2"]]
    assert _alvos(g[3]["tk"]) == [["5", "", ""]]                                # a OS de uma tarefa só


def _lugares(fila):
    return _node("const ix = C.indice(a[1]); return D.g.map(g => g.tk.map(k => { const l = C.lugar(D, g, k, ix);"
                 "return l.b === 'plano' ? l.d + l.t + (l.mud || '') : l.b; }));", fila)


def test_lugar_com_a_fila_por_cima():
    assert _lugares([]) == [["seg0"] * 3, ["seg0"] * 2, ["ter2"], ["fora"]]
    fila = [{"os": "1", "tarefa": "", "codigo": "", "dia": "qua", "turno": "tarde"},
            {"os": "1", "tarefa": D["tx"][0], "codigo": "A-INVR2", "dia": "sem", "turno": ""},
            {"os": "5", "tarefa": "", "codigo": "", "dia": "sex", "turno": ""}]
    assert _lugares(fila) == [["qua1fila", "tirada", "qua1fila"], ["seg0"] * 2, ["ter2"], ["sex0fila"]]


def test_cartoes_horas_e_ordem():
    corpo = ("const v = C.visao(D, 0, a[1], a[2]); return {seg: v.dias.seg.t.map(l => l.map(c => c.nome + c.ts.length)),"
             "qua: v.dias.qua.t.map(l => l.map(c => c.nome + c.ts.length)), h: ['seg','ter','qua'].map(d => [v.dias[d].h, v.dias[d].n,"
             "v.dias[d].lim]), fora: v.fora.map(c => c.nome + c.b)};")
    r = _node(corpo, [], {})
    assert r["seg"] == [["Recomposição3", "Limpeza2"], [], []] and r["fora"] == ["Forafora"]
    assert r["h"] == [[5, 0, 6.15], [0, 2, 5.1], [0, 0, 3]]         # a hora escondida conta; a MPA encurta o dia e o seguinte
    fila = [{"os": "1", "tarefa": D["tx"][0], "codigo": "A-INVR1", "dia": "qua", "turno": "noite"}]
    r = _node(corpo, fila, {"SP Teste 01|seg|0": ["um|limpeza", "um|recomposicao"]})
    assert r["seg"] == [["Limpeza2", "Recomposição2"], [], []] and r["qua"] == [[], [], ["Recomposição1"]]
    assert r["h"][0][0] == 4 and r["h"][2][:2] == [0, 1]


def test_desfazer_so_uma_parte_mantem_o_resto_no_lugar_novo():
    fila = [{"os": "1", "tarefa": "", "codigo": "", "dia": "qua", "turno": "tarde", "tipo": ""}]
    r = _node("return C.desfazer(D, a[1], [D.g[0].tk[0]]);", fila)
    assert [[x["os"], x["tarefa"], x["codigo"]] for x in r["tirar"]] == [["1", "", ""]]
    assert [[x["codigo"], x["dia"], x["turno"]] for x in r["por"]] == [["A-INVR2", "qua", "tarde"], ["A-INVR3", "qua", "tarde"]]
    assert _node("return C.desfazer(D, a[1], D.g[0].tk).por;", fila) == []


def test_limite_do_dia():
    corpo = "return a[1].map(x => C.limite(D.lim, x[0], x[1], x[2]));"
    assert _node(corpo, [[False, False, False], [False, True, False], [False, False, True], [True, True, True]]) == [6.15, 5.1, 3, 0]
