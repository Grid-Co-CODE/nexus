"""Arrastar o cartao do Quadro para outro dia (Levi, 30/11/2026: "a pessoa arrasta, ja vai preencher o dia e a
pessoa so preenche o turno"). A regra do dia solto e pura (`QuadroLinha.diaDoArrasto`) e roda aqui no node."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "nexus" / "static" / "pcm-quadro.js"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")

UTEIS = ["seg", "ter", "qua", "qui", "sex"]
AVISO = "Reprogramar só para dia útil: o motor e o robô do PCM entendem de segunda a sexta."


def arrasto(origem, destino):
    script = ("require(process.argv[1]); const L = globalThis.QuadroLinha;"
              "const a = JSON.parse(process.argv[2]);"
              "process.stdout.write(JSON.stringify(L.diaDoArrasto(a[0], a[1], a[2])));")
    r = subprocess.run(["node", "-e", script, str(JS), json.dumps([origem, destino, UTEIS])],
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_solta_em_outro_dia_util_devolve_o_dia():
    assert arrasto("seg", "qua") == {"dia": "qua", "aviso": ""}


def test_solta_no_mesmo_dia_nao_faz_nada():
    assert arrasto("seg", "seg") == {"dia": None, "aviso": ""}


def test_solta_no_fim_de_semana_avisa():
    assert arrasto("seg", "sab") == {"dia": None, "aviso": AVISO}
    assert arrasto("seg", "dom") == {"dia": None, "aviso": AVISO}


def test_sem_dia_de_origem_vale_o_destino():
    assert arrasto("", "qua") == {"dia": "qua", "aviso": ""}
