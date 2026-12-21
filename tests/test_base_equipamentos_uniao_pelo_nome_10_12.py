# -*- coding: utf-8 -*-
"""A União 1 e 2 (Levi, 10/12/2026): desligar a fonte desfaz o nome do inversor, e a tela escolhe o nome da fonte nova.

"Apaguei a fonte de dados UNI, NÃO DESFEZ AS CONEXÕES DE INVERSORES. Quando abro na plataforma não consigo nem alterar
pq só tem a opção da UNI [...] o certo seria eu conseguir fazer tudo pela tela de Equipamentos das usinas e de-para."

- Desligar a chave tira, junto, o Equipamento Supervisório dos inversores dela: o "UNI_Inv_1.1" é o nome que a fonte
  desligada dava, e ficava gravado como se ligasse.
- A fonte que manda o NOME do inversor numa usina que a plataforma ainda não conhece (a 2C manda "UG1 INVERSOR01", e o
  cadastro da plataforma não tem a "União 1 e 2") vira uma lista desses nomes na coluna Equipamento Supervisório; antes a
  coluna dizia "fora do cadastro da plataforma" e não deixava escolher nada."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from nexus.cadastro import depara_fontes as DF
from nexus.cadastro import estrutura_usina as E
from test_base_equipamentos import BASE, _editor, _estado, banco, cfg  # noqa: F401 — as fixtures

RAIZ = Path(__file__).resolve().parent.parent / "nexus" / "static"
JS = RAIZ / "eq-ligacao.js"
pede_node = pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")


def test_desligar_a_chave_tira_o_nome_da_fonte_dos_inversores(cfg, banco):
    sid = E.ligar_supervisorio(1, "UNI", cfg, BASE, banco)["supervisorio_id"]
    outra = E.ligar_supervisorio(1, "União 1 e 2", cfg, BASE, banco)["supervisorio_id"]
    E.salvar_usina(1, {"inversores": [
        {"nome": "Inversor 1.1", "chave": sid, "equipamento_supervisorio": "UNI_Inv_1.1"},
        {"nome": "Inversor 2.1", "chave": outra, "equipamento_supervisorio": "UG2 INVERSOR01"}]},
        E.selo(_editor(cfg, banco, 1)), cfg, BASE, banco)
    r = E.desligar_supervisorio(sid, 1, cfg, BASE, banco)
    # a "União 1 e 2" é a única chave que fica: o inversor passa para ela (21/12/2026), sem o nome da fonte desligada
    assert r["inversores_sem_chave"] == 0 and r["passaram"] == 1 and "sem o nome no supervisório" in r["log"]
    inv = {i["nome"]: i for i in _estado(banco)["inv"]}
    assert inv["Inversor 1.1"]["supervisorio_id"] == outra and inv["Inversor 1.1"]["equipamento_supervisorio"] in ("", None)
    # o inversor da outra chave não muda
    assert inv["Inversor 2.1"]["supervisorio_id"] == outra and inv["Inversor 2.1"]["equipamento_supervisorio"] == "UG2 INVERSOR01"


def _uniao(alvos=()):
    """A União como o `/api/admin/de-para/usina` da plataforma respondeu em 10/12/2026 às 18:12 (depois do 6c019fd):
    os 12 com o nome da API e nenhum alvo, porque o cadastro dela não tem a "União 1 e 2"."""
    invs = [{"id": str(401313 + n), "nome": f"UG2 INVERSOR0{n + 1}", "nome_api": f"UG2 INVERSOR0{n + 1}", "origem": "sem",
             "codigo": f"UNI_Inv_2.{n + 1}", "na_fonte_hoje": True} for n in range(6)]
    invs += [{"id": str(401322 + n), "nome": f"UG1 INVERSOR0{n + 1}", "nome_api": f"UG1 INVERSOR0{n + 1}", "origem": "sem",
              "codigo": f"UNI_Inv_1.{n + 1}", "na_fonte_hoje": True} for n in range(6)]
    return {"edita_inversor": True, "inversores": invs, "alvos": list(alvos)}


def _cartao(det, sid=113, **extra):
    return {"fonte": "2capi", "fonte_nome": "2C", "plant_id": 18772125, "usina": "União ", "supervisorio_id": sid,
            "edita_inversor": True, "erro": "", **DF.pares(det, []), **extra}


def _node(prog, *args):
    r = subprocess.run(["node", "-e", "const L = require(process.argv[1]);\n" + prog, str(JS), *map(json.dumps, args)],
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


@pede_node
def test_a_fonte_com_nome_sem_usina_na_plataforma_vira_lista_de_nomes():
    prog = "const c = JSON.parse(process.argv[2]); process.stdout.write(JSON.stringify({n: L.nomesDaFonte(c), f: L.fontesPorChave(c)}));"
    r = _node(prog, [_cartao(_uniao())])
    assert r["f"] == {}                                                  # sem alvo: a ligação da plataforma não serve
    assert r["n"]["113"][0]["fonte_nome"] == "2C"
    assert r["n"]["113"][0]["nomes"] == [f"UG1 INVERSOR0{n}" for n in range(1, 7)] + [f"UG2 INVERSOR0{n}" for n in range(1, 7)]
    # a usina que a plataforma já conhece (com alvo) segue pela ligação de sempre, e a fonte com erro fica fora
    com = _cartao(_uniao(alvos=[{"nome": "UG1 INVERSOR01", "exibicao": "Inversor 1.1", "esp": 18}]))
    r = _node(prog, [com, _cartao(_uniao(), sid=7, erro="a plataforma não respondeu")])
    assert r["n"] == {} and list(r["f"]) == ["113"]


@pede_node
def test_as_opcoes_mostram_o_nome_antigo_e_quem_ja_tem_cada_um():
    prog = ("const a = JSON.parse(process.argv[2]);"
            "process.stdout.write(JSON.stringify(L.opcoesPeloNome(a.nomes, a.atual, a.outros)));")
    nomes = ["UG1 INVERSOR01", "UG1 INVERSOR02"]
    r = _node(prog, {"nomes": nomes, "atual": "UNI_Inv_1.1", "outros": [{"nome": "Inversor 1.2", "equipamento_supervisorio": "UG1 INVERSOR02"}]})
    assert r[0] == {"nome": "UNI_Inv_1.1", "sel": True, "de": "", "fora": True}           # o gravado, que não chega da fonte
    assert r[1] == {"nome": "UG1 INVERSOR01", "sel": False, "de": "", "fora": False}
    assert r[2] == {"nome": "UG1 INVERSOR02", "sel": False, "de": "Inversor 1.2", "fora": False}
    r = _node(prog, {"nomes": nomes, "atual": "ug1  inversor01", "outros": []})            # a grafia não atrapalha
    assert [o["sel"] for o in r] == [True, False] and not any(o["fora"] for o in r)
    assert [o["sel"] for o in _node(prog, {"nomes": nomes, "atual": "", "outros": []})] == [False, False]


def test_a_tabela_grava_o_nome_escolhido_no_equipamento_supervisorio():
    eq = (RAIZ / "cadastro-equipamentos.js").read_text(encoding="utf-8")
    assert "NOMES = L.nomesDaFonte(e.detail || []);" in eq and "if (pn.length) return selPeloNome(x, i, pn[0]);" in eq
    sel = eq[eq.index("function selPeloNome("):eq.index("function selLiga(")]
    # o mesmo campo do digitado: o Salvar leva ao livro, e a escolha redesenha (o "já no Inversor 1.2" das outras linhas)
    assert 'data-tipo="inv" data-i="\' + i + \'" data-campo="equipamento_supervisorio"' in sel and "data-liga" not in sel
    assert "t.getAttribute('data-campo') === 'equipamento_supervisorio') desenhar();" in eq
    assert "não chega desta fonte" in sel and "já no " in sel
