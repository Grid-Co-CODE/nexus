"""Soltar o cartão de um caso de ETM em outra coluna (Levi, 03/12/2026: "conseguir mover de uma para outra [...] A ideia
mesmo é ficar bem direto"). A regra é pura e existe duas vezes, no Python (`fluxo.mover_para`, que o servidor confere ao
gravar) e no JS (`EtmCasos.moverPara`, que a página usa ao soltar): as duas têm de dar a MESMA resposta nas 25 combinações.
A tabela abaixo é escrita à mão, de propósito: se fosse calculada pela mesma lógica, o teste só repetiria a implementação."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from nexus.performance.etm import fluxo

JS = Path(__file__).resolve().parents[1] / "nexus" / "static" / "etm-casos.js"

CONFIRME = "Primeiro confirme o problema: solte o cartão no Aberto."
SUGERIDO = "O Sugerido é a entrada do robô e de quem aponta: o caso confirmado não volta para lá."
RESOLVIDO = "O caso resolvido volta pelo Aberto: soltar lá reabre, com um ciclo novo."
NADA = {"acao": None, "aviso": ""}


def _acao(a):
    return {"acao": a, "aviso": ""}


def _aviso(t):
    return {"acao": None, "aviso": t}


ESPERADO = {
    # de Sugerido: só o Aberto confirma
    ("sug", "sug"): NADA,
    ("sug", "abe"): _acao("confirmar"),
    ("sug", "tra"): _aviso(CONFIRME),
    ("sug", "con"): _aviso(CONFIRME),
    ("sug", "res"): _aviso(CONFIRME),
    # de Aberto: para frente move, resolve direto, e nunca volta ao Sugerido
    ("abe", "sug"): _aviso(SUGERIDO),
    ("abe", "abe"): NADA,
    ("abe", "tra"): _acao("mover"),
    ("abe", "con"): _acao("mover"),
    ("abe", "res"): _acao("resolver"),
    # de Em tratamento
    ("tra", "sug"): _aviso(SUGERIDO),
    ("tra", "abe"): _acao("mover"),
    ("tra", "tra"): NADA,
    ("tra", "con"): _acao("mover"),
    ("tra", "res"): _acao("resolver"),
    # de Em conferência
    ("con", "sug"): _aviso(SUGERIDO),
    ("con", "abe"): _acao("mover"),
    ("con", "tra"): _acao("mover"),
    ("con", "con"): NADA,
    ("con", "res"): _acao("resolver"),
    # de Resolvido: só o Aberto reabre
    ("res", "sug"): _aviso(SUGERIDO),
    ("res", "abe"): _acao("reabrir"),
    ("res", "tra"): _aviso(RESOLVIDO),
    ("res", "con"): _aviso(RESOLVIDO),
    ("res", "res"): NADA,
}


def test_tabela_cobre_as_25_combinacoes():
    assert len(ESPERADO) == 25
    assert set(ESPERADO) == {(a, b) for a in fluxo.COLUNAS for b in fluxo.COLUNAS}


def test_mover_para_no_python():
    for (de, para), esperado in ESPERADO.items():
        assert fluxo.mover_para(de, para) == esperado, (de, para)


def test_descartado_nao_e_coluna():
    """O descartado sai do quadro: nem sai dele nem entra nele pelo arrastar."""
    esperado = {"acao": None, "aviso": "O caso descartado não está no quadro."}
    assert fluxo.mover_para("des", "abe") == esperado
    assert fluxo.mover_para("abe", "des") == esperado
    assert fluxo.mover_para("des", "des") == NADA


def test_nomes_cobrem_todos_os_estados():
    assert set(fluxo.NOME) == set(fluxo.ESTADOS)
    assert set(fluxo.COLUNAS) <= set(fluxo.ESTADOS)
    assert set(fluxo.QUEM_AGE) == set(fluxo.COLUNAS)


@pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
def test_mover_para_no_node():
    """A página responde igual ao servidor, nas 25 e no descartado."""
    pares = [list(p) for p in ESPERADO] + [["des", "abe"], ["abe", "des"], ["des", "des"]]
    script = ("require(process.argv[1]); const E = globalThis.EtmCasos;"
              "const p = JSON.parse(process.argv[2]);"
              "process.stdout.write(JSON.stringify(p.map(x => E.moverPara(x[0], x[1]))));")
    r = subprocess.run(["node", "-e", script, str(JS), json.dumps(pares)],
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    for (de, para), obtido in zip(pares, json.loads(r.stdout)):
        assert obtido == fluxo.mover_para(de, para), (de, para)
