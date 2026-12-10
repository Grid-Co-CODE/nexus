"""O "Desconsiderar" do inversor da fonte em Base > Equipamentos das usinas (10/12/2026).

Levi, com os prints de uma usina da API PV: "Quando tiver inversores sem par deve ter a opção de ignorar" e "Inversor 3.4
tem dois na fonte porém eu não consigo escolher qual eu quero visualizar, acaba ficando ligado em dois". A fonte lista o
inversor SUBSTITUÍDO (o nº de série com "@") ao lado do novo, com o mesmo nome; os dois ligam pelo nome ao mesmo inversor
do cadastro, e ligação pelo nome não se desfaz pelo livro do de-para (`decisoes` só desfaz a decidida na tela). Agora:

- a plataforma diz, por linha, `desconsiderado` e `substituido`, e `desconsidera` na usina (a fonte cujo Desconsiderar
  ela grava); `depara_fontes.pares` põe a linha desconsiderada fora da ligação ("desconsiderado", sem alvo, sem contar no
  "repetido" do outro);
- na tabela dos inversores, escolher UM dos dois manda o outro ao Desconsiderar no Salvar (`EqLigacao.desconsiderar`);
- no cartão, o botão Desconsiderar (e o Desfazer) grava na hora pelo passe, que agora diz o endereço.

Nomes de mentira (o repositório é público), com a forma do dado real."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from nexus.cadastro import depara_fontes as DF
from test_base_equipamentos import JSON_, app_eq, banco, cli, cfg  # noqa: F401 — os fixtures

RAIZ = Path(__file__).resolve().parents[1] / "nexus" / "static"
JS = RAIZ / "eq-ligacao.js"
CHAVE_SSO = "c" * 40
pede_node = pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")


def _usina(desc=(), desconsidera=True):
    """A usina como o `/api/admin/de-para/usina` da plataforma responde: 4 inversores no cadastro, a fonte com 5 (o
    INVERSOR04 duas vezes: o 904, substituído, e o 914, o novo) e uma caixa de junção que não é inversor nenhum."""
    invs = [{"id": str(900 + n), "nome": f"INVERSOR0{n}", "nome_api": f"INVERSOR0{n}", "origem": "nome",
             "na_fonte_hoje": True} for n in (1, 2, 3, 4)]
    invs[3]["substituido"] = True
    invs.append({"id": "914", "nome": "INVERSOR04", "nome_api": "INVERSOR04", "origem": "nome", "na_fonte_hoje": True})
    invs.append({"id": "953", "nome": None, "nome_api": None, "origem": "sem", "na_fonte_hoje": False})
    for i in invs:
        i["desconsiderado"] = i["id"] in desc
    alvos = [{"nome": f"INVERSOR0{n}", "exibicao": f"Inversor 3.{n}", "esp": 12} for n in (1, 2, 3, 4)]
    out = {"edita_inversor": True, "inversores": invs, "alvos": alvos}
    if desconsidera:
        out["desconsidera"] = True
    return out


def _cartao(desc=(), desconsidera=True, sid=7):
    p = DF.pares(_usina(desc, desconsidera), [])
    return {"fonte": "pv", "fonte_nome": "API PV", "plant_id": 123, "usina": "Usina Exemplo (1)", "supervisorio_id": sid,
            "edita_inversor": True, "erro": "", "desconsidera": desconsidera, **p}


def rodar(cena: dict):
    prog = r"""
const L = require(process.argv[1]);
const c = JSON.parse(process.argv[2]);
const f = (L.fontesPorChave(c.cartoes)[c.sid] || [])[0];
process.stdout.write(JSON.stringify(f ? {ids: f.linhas.map(l => l.id), substituido: f.linhas.filter(l => l.substituido).map(l => l.id),
  desconsidera: f.desconsidera, usina: f.usina, decisoes: L.decisoes(f, c.rascunho || {}),
  desconsiderar: L.desconsiderar(f, c.rascunho || {}), porAlvo: L.efetiva(f, c.rascunho || {}).porAlvo} : null));
"""
    r = subprocess.run(["node", "-e", prog, str(JS), json.dumps(cena)], capture_output=True, text=True,
                       encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


# ── os pares ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_os_dois_inversor04_ligam_pelo_nome_e_aparecem_como_repetidos():
    p = DF.pares(_usina(), [])
    por = {x["id"]: x for x in p["linhas"]}
    assert por["904"]["repetido"] and por["914"]["repetido"]
    assert por["904"]["alvo"]["nome"] == por["914"]["alvo"]["nome"] == "INVERSOR04"
    assert por["904"]["substituido"] and not por["914"]["substituido"]
    assert por["953"]["modo"] == "sem" and por["953"]["alvo"] is None


def test_o_desconsiderado_sai_da_ligacao_e_o_outro_deixa_de_ser_repetido():
    p = DF.pares(_usina(desc={"904", "953"}), [])
    por = {x["id"]: x for x in p["linhas"]}
    assert por["904"]["modo"] == "desconsiderado" and por["904"]["alvo"] is None and not por["904"]["repetido"]
    assert por["914"]["modo"] == "ok" and not por["914"]["repetido"] and por["914"]["alvo"]["nome"] == "INVERSOR04"
    assert por["953"]["modo"] == "desconsiderado"
    assert p["sobra"] == [] and not p["sem_leitura"]


def test_so_desconsiderados_e_sem_leitura_e_o_cadastro_sobra_como_tal():
    u = _usina(desc={"901", "902", "903", "904", "914", "953"})
    p = DF.pares(u, [])
    assert p["sem_leitura"] and all(s["sem_leitura"] for s in p["sobra"]) and len(p["sobra"]) == 4


def test_o_cartao_diz_se_a_plataforma_desconsidera(monkeypatch):
    for diz in (True, False):
        monkeypatch.setattr(DF, "ler_usina", lambda cfg, f, i, forcar=False, d=diz: _usina(desconsidera=d))
        c = DF.cartoes({}, [{"fonte": "pv", "fonte_nome": "API PV", "plant_id": 123, "usina": "Usina Exemplo (1)",
                             "supervisorio_id": 7, "luz": "ok", "edita_inversor": True}], {"supervisorios": [], "inversores": []})
        assert c[0]["desconsidera"] is diz


# ── a tabela dos inversores (eq-ligacao.js, no node) ────────────────────────────────────────────────────────────────
@pede_node
def test_a_fonte_leva_o_desconsidera_e_o_desconsiderado_sai_da_escolha():
    r = rodar({"cartoes": [_cartao(desc={"953"})], "sid": 7})
    assert r["ids"] == ["901", "902", "903", "904", "914"] and r["substituido"] == ["904"]
    assert r["desconsidera"] is True and r["usina"] == "Usina Exemplo (1)"
    assert r["porAlvo"]["INVERSOR04"] == ["904", "914"] and r["desconsiderar"] == []


@pede_node
def test_escolher_um_dos_dois_desconsidera_o_outro_e_nao_manda_decisao():
    r = rodar({"cartoes": [_cartao()], "sid": 7, "rascunho": {"INVERSOR04": "914"}})
    assert r["porAlvo"]["INVERSOR04"] == ["914"]
    assert r["decisoes"] == {} and r["desconsiderar"] == ["904"]
    # o outro também vale: a escolha é de quem olha
    r = rodar({"cartoes": [_cartao()], "sid": 7, "rascunho": {"INVERSOR04": "904"}})
    assert r["desconsiderar"] == ["914"]


@pede_node
def test_sem_ligacao_sem_outro_no_lugar_nao_desconsidera_nada():
    r = rodar({"cartoes": [_cartao()], "sid": 7, "rascunho": {"INVERSOR04": ""}})
    assert r["porAlvo"].get("INVERSOR04") is None and r["desconsiderar"] == [] and r["decisoes"] == {}


@pede_node
def test_mover_um_da_fonte_para_outro_do_cadastro_nao_desconsidera():
    # o 914 vai para o INVERSOR03: o 903 perde a ligação pelo nome, mas tem OUTRO nome que o 914 (pode ser um inversor
    # de verdade com o nome trocado): tirar a leitura dele seria perder geração. Nada sai; o cartão oferece o botão
    r = rodar({"cartoes": [_cartao()], "sid": 7, "rascunho": {"INVERSOR03": "914"}})
    assert r["porAlvo"]["INVERSOR03"] == ["914"] and r["porAlvo"]["INVERSOR04"] == ["904"]
    assert r["decisoes"] == {"914": "INVERSOR03"} and r["desconsiderar"] == []


@pede_node
def test_plataforma_que_nao_desconsidera_nao_recebe_nada():
    r = rodar({"cartoes": [_cartao(desconsidera=False)], "sid": 7, "rascunho": {"INVERSOR04": "914"}})
    assert r["desconsidera"] is False and r["desconsiderar"] == []


# ── o passe e as telas ──────────────────────────────────────────────────────────────────────────────────────────────
def test_o_passe_diz_o_endereco_do_desconsiderar(app_eq, cli):
    app_eq.config.update(NEXUS_SSO_CHAVE=CHAVE_SSO)
    j = cli.post("/t/base/equipamentos/fontes/passe", headers=JSON_).get_json()
    assert j["ok"] and j["desconsiderar"] == "/api/admin/de-para/desconsiderar"


def test_o_cartao_oferece_desconsiderar_so_com_a_plataforma_e_a_tabela_gravando():
    js = (RAIZ / "cadastro-depara.js").read_text(encoding="utf-8")
    assert "c.desconsidera && document.querySelector('#eq-editor[data-pode-gravar=\"1\"]')" in js
    assert "'eq-desconsiderar'" in js and "data-dpx-desc" in js and "Desfazer" in js
    # a contagem "N de N ligados" não conta o desconsiderado
    assert "function ativas(c)" in js and "at.length + ' de ' + at.length + ' ligados'" in js
    # o inversor do cadastro com dois da fonte se resolve na tabela (Na fonte, pelo id: o Salvar desconsidera o outro);
    # o cartão só conta, e lista o que sobra com o botão (10/12/2026: a grade dos pares saiu do cartão)
    assert "do cadastro com dois da fonte" in js and "function sobras(c, ci)" in js
    eq = (RAIZ / "cadastro-equipamentos.js").read_text(encoding="utf-8")
    assert "document.addEventListener('eq-desconsiderar'" in eq and "postar(p.desconsiderar, d)" in eq
    assert "L.desconsiderar(f, LIGA[fk])" in eq and "substituído na fonte" in eq
    css = (RAIZ / "cadastro.css").read_text(encoding="utf-8")
    assert ".dpx-sobra--fora" in css
