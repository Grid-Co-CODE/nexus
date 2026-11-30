"""O espelho em Python do calendário das recorrências do Comando › Contratos (`nexus/contratos/calendario.py`) contra o
original, o `static/contratos.js` rodado no node (30/11/2026).

A Visão do gestor (Usinas 360°) lista os entregáveis do mês de cada contrato, e as recorrências ("5º dia útil", "dia 10",
"às segundas") só eram desdobradas no navegador. O Python copia `pascoa`, `feriados`, `diasUteis` e `ocorrencias` linha a
linha; este teste pega as funções DE VERDADE do contratos.js (o trecho entre `function pascoa` e `function quandoRec`) e
confere: as datas de cada recorrência em cada mês de 2025 a 2030, e os feriados de cada ano. Mudou um lado sem o outro, o
teste quebra. Sem node na máquina, pula."""
import json
import shutil
import subprocess
from datetime import date
from pathlib import Path

import pytest

from nexus.contratos import calendario as CAL

JS = Path(__file__).resolve().parents[1] / "nexus" / "static" / "contratos.js"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
ANOS = range(2025, 2031)

# as formas que a tela grava (`edicao.CAMPOS["recorrencia"]`) e as bordas: dia útil que não existe no mês (23º), dia 31 em
# mês curto, semanal sem dia, mensal sem dia, trimestral sem o mês de partida, início e fim, frequência vazia
RECORRENCIAS = [
    {"frequencia": "mensal", "dia_util": 1}, {"frequencia": "mensal", "dia_util": 5},
    {"frequencia": "mensal", "dia_util": 10}, {"frequencia": "mensal", "dia_util": 22},
    {"frequencia": "mensal", "dia_util": 23}, {"frequencia": "mensal", "dia_mes": 10},
    {"frequencia": "mensal", "dia_mes": 31}, {"frequencia": "semanal", "dia_semana": "segunda"},
    {"frequencia": "semanal", "dia_semana": "sábado"}, {"frequencia": "semanal", "dia_semana": "terça"},
    {"frequencia": "semanal"}, {"frequencia": "mensal"},
    {"frequencia": "trimestral", "mes_inicio": 2, "dia_mes": 15}, {"frequencia": "trimestral", "dia_mes": 15},
    {"frequencia": "semestral", "mes_inicio": 12, "dia_util": 3}, {"frequencia": "anual", "mes_inicio": 3, "dia_util": 2},
    {"frequencia": "mensal", "dia_util": 5, "inicio": "2026-03-01", "fim": "2027-06-30"},
    {"frequencia": "", "dia_mes": 5},
]

NODE = r"""
const fs = require("fs");
const linhas = fs.readFileSync(process.argv[1], "utf8").split(/\r?\n/);
const ini = linhas.findIndex(l => l.includes("function pascoa(a)"));
const fim = linhas.findIndex(l => l.includes("function quandoRec(rec)"));
if (ini < 0 || fim < ini) throw new Error("o trecho do calendário não está mais no contratos.js");
const f = new Function(linhas.slice(ini, fim).join("\n") + "; return {ocorrencias, feriados};")();
const C = JSON.parse(process.argv[2]);
const datas = [];
C.recs.forEach((r, i) => C.anos.forEach(a => { for (let m = 0; m < 12; m++) datas.push([i, a, m + 1, f.ocorrencias(r, a, m)]); }));
const fer = C.anos.map(a => [a, Object.keys(f.feriados(a)).sort()]);
process.stdout.write(JSON.stringify({datas, fer}));
"""


def _do_js() -> dict:
    cena = {"recs": RECORRENCIAS, "anos": list(ANOS)}
    r = subprocess.run(["node", "-e", NODE, str(JS), json.dumps(cena)], capture_output=True, text=True,
                       encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_as_ocorrencias_e_os_feriados_batem_com_o_contratos_js():
    js = _do_js()
    py = [[i, a, m, [d.isoformat() for d in CAL.ocorrencias(rec, a, m)]]
          for i, rec in enumerate(RECORRENCIAS) for a in ANOS for m in range(1, 13)]
    assert len(js["datas"]) == len(py) == len(RECORRENCIAS) * len(ANOS) * 12
    diferentes = [(a, b) for a, b in zip(js["datas"], py) if a != b]
    assert diferentes == [], diferentes[:5]
    assert sum(len(x[3]) for x in py) > 1000                     # não é igual por estar vazio
    assert js["fer"] == [[a, sorted(d.isoformat() for d in CAL.feriados(a))] for a in ANOS]


def test_o_quinto_dia_util_pula_o_feriado():
    # novembro de 2026: Finados numa segunda (02/11) empurra o 5º dia útil para 09/11; fevereiro de 2027: a segunda e a
    # terça de Carnaval (08 e 09/02) não são dia útil
    assert CAL.ocorrencias({"frequencia": "mensal", "dia_util": 5}, 2026, 11) == [date(2026, 11, 9)]
    assert {date(2027, 2, 8), date(2027, 2, 9)} <= CAL.feriados(2027)
    assert CAL.ocorrencias({"frequencia": "mensal", "dia_util": 6}, 2027, 2) == [date(2027, 2, 10)]
