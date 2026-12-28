"""A lista de usinas do Nexus Pocket (27/12/2026): quem entra, os nomes por que cada uma atende e a rota, que serve a quem tem
qualquer das cinco opções. Banco falso, nomes inventados."""
import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_campo_visao import banco  # noqa: F401  (fixture)
from test_setor_telas import ANA, CAIO, DADOS, _como, _salvar, _sem_copias, setores  # noqa: F401  (fixtures)

from nexus.cadastro import setor_ids as SID
from nexus.campo import chamados_do_cliente as CDC
from nexus.campo import visao
from nexus.dados import fatos as D
from nexus.pocket import usinas as U

ROTA = "/t/os/pocket/dados/usinas"


def _base(usinas, de_para=()):
    dp = [{"usina_id": i, "sistema": s, "chave_externa": c} for i, s, c in de_para]
    return SimpleNamespace(por_id={u["usina_id"]: u for u in usinas}, nome_cliente={1: "Cliente A"}, de_para=dp, lig=D.Ligador(list(usinas), dp, [], {}))


def _catalogo(*usinas):
    """`usinas`: (o nome no Fracttal, o código). Cada uma com o item dela e um inversor."""
    return SimpleNamespace(por_cliente_usina={("Cliente A", n): [{"code": c}, {"code": c + "-INV1.1"}] for n, c in usinas})


def _u(uid, nome, status="OPERAÇÃO", **k):
    return {"usina_id": uid, "nome": nome, "status": status, "excluido": "não", "cliente_id": 1, **k}


def test_quem_entra_na_lista():
    b = _base([_u(1, "Serra Alta 10"), _u(2, "Serra Alta 2"), _u(3, "Só no Cadastro", "A MOBILIZAR"),
               _u(4, "Prestes a Entrar", "PRONTA PARA MOBILIZAR"), _u(5, "Já Saiu", "FINALIZADO"), _u(6, "Apagada", excluido="sim")],
              [(3, "Fracttal · Classificação 1", "Cliente A - Só no Cadastro - PA"), (4, "Plataforma · plant_id", "21490"),
               (5, "BD_Performance · aba", "Já Saiu")])
    assert [u["nome"] for u in U.lista(b)] == ["Já Saiu", "Prestes a Entrar", "Serra Alta 2", "Serra Alta 10"]


def test_os_nomes_por_que_a_usina_atende():
    b = _base([_u(1, "Serra  Alta 1", codigo="CLNT-SRA100")],
              [(1, "BD_Thopen · aba", "SERRA ALTA I"), (1, "BD_Performance · Base UFV", "CLNT-SRA100"),
               (1, "BD_Performance · aba", "Serrinha"), (1, "Fracttal · Classificação 1", "Cliente A - Serra Alta da Mata 1 - PA"),
               (1, "BD_Operações", "UFV-001"), (1, "Plataforma · plant_id", "21490")])
    assert U.lista(b) == [{"id": "1", "nome": "Serra Alta 1", "cliente": "Cliente A", "os": [],
                           "outros": ["SRA100", "Serrinha", "Serra Alta da Mata 1"]}]             # o mesmo nome noutra grafia não repete


def test_o_nome_no_os_creator_vai_letra_por_letra():
    """O espaço duplo do Fracttal fica: é a chave de /os/api. A usina sem o nome no de-para liga pelo código dos ativos, e o código
    de duas usinas não liga a nenhuma."""
    b = _base([_u(1, "Serra Alta 1", codigo=""), _u(2, "Campo Novo 1", codigo="CLNT-CPN100"), _u(3, "Sem Fracttal", codigo=""),
               _u(4, "Vale Azul 1", codigo="CLNT-VLA100"), _u(5, "Vale Azul 2", codigo="CLNT-VLA100")],
              [(1, "Fracttal · Classificação 1", "Cliente A - Serra  Alta 1 - PA"), (3, "Fracttal · Classificação 1", "(sem Classificação 1) SMF100")])
    us = {u["id"]: u for u in U.lista(b, _catalogo(("Cliente A - Serra  Alta 1 - PA", "CLNT-SRA100"), ("Cliente A - Campo Novo do Oeste - PA", "CLNT-CPN100"),
                                                   ("Cliente A - Vale Azul - PA", "CLNT-VLA100")))}
    assert us["1"]["os"] == ["Cliente A - Serra  Alta 1 - PA"] and us["2"]["os"] == ["Cliente A - Campo Novo do Oeste - PA"]
    assert us["3"]["os"] == us["4"]["os"] == us["5"]["os"] == []
    assert us["1"]["outros"] == ["SRA100"] and us["3"]["outros"] == []            # a sigla do Fracttal na usina sem código, e nada do nome provisório


def test_a_rota_le_o_registro_mestre(banco, logado, monkeypatch):  # noqa: F811
    monkeypatch.setattr(CDC, "_catalogo", lambda: None)
    r = logado.get(ROTA)
    assert r.status_code == 200 and r.headers["Cache-Control"] == "private, no-store"
    d = r.get_json()
    assert [(u["id"], u["nome"], u["cliente"]) for u in d["usinas"]] == [
        ("1", "Altair", "Thopen"), ("2", "Brodowski 1", "Thopen"), ("3", "Coração 1", "Outro Cliente"), ("5", "Sem Data", "")]
    assert d["sem_os"] is True and d["usinas"][0]["outros"] == ["ALT100", "Altair 1"]


def test_o_banco_fora_vira_503_com_o_motivo(banco, logado, monkeypatch):  # noqa: F811
    visao.limpar()
    monkeypatch.setattr(visao, "_Base", lambda *a, **k: (_ for _ in ()).throw(ConnectionError("x")))
    r = logado.get(ROTA)
    assert (r.status_code, r.get_json()) == (503, {"ok": False, "erro": "Não foi possível ler o banco do Nexus."})


def test_abre_para_quem_tem_qualquer_opcao(app, banco, setores, logado):  # noqa: F811
    for telas, status in ((["campo/rondas"], 200), (["cos/normalizacoes"], 200), (["campo/equipe"], 403)):
        assert _salvar(logado, SID.PERFORMANCE, telas).status_code == 303
        assert _como(app, ANA).get(ROTA, headers=DADOS).status_code == status
    assert _como(app, CAIO).get(ROTA, headers=DADOS).status_code == 403                             # sem setor
    assert app.test_client().get(ROTA, headers=DADOS).status_code in (302, 401)


@pytest.mark.skipif(not shutil.which("node"), reason="sem o Node")
def test_a_fala_acha_pelos_outros_nomes(tmp_path):
    b = _base([_u(1, "Serra Alta 1", codigo="CLNT-SRA100"), _u(2, "Serra Alta 2"), _u(3, "Campo Novo")],
              [(3, "Fracttal · Classificação 1", "Cliente A - Campo Novo do Oeste 1 - PA")])
    (tmp_path / "l.json").write_text(json.dumps(U.lista(b)), encoding="utf-8")
    entender = Path(__file__).resolve().parent.parent / "nexus" / "static" / "pocket" / "entender.js"
    prog = f"""const E = require({json.dumps(str(entender))}), L = JSON.parse(require("fs").readFileSync({json.dumps(str(tmp_path / 'l.json'))}, "utf8"));
      console.log(JSON.stringify(["tempo real serra alta dois", "rondas da sra cem", "campo novo do oeste um", "serra alta"].map(f => E.entender(f, L).usinas.map(u => u.id))));"""
    r = subprocess.run(["node", "-e", prog], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [["2"], ["1"], ["3"], ["1", "2"]]
