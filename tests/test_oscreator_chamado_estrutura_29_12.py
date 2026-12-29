"""O chamado em aberto na estrutura INTEIRA de trackers é aviso, e não trava (29/12/2026, aprovado pelo Levi). O caso: a corretiva
da NCU 2 de uma estrutura não abria chamado porque a estrutura já tinha um, de três TCUs de outubro. A estrutura é um código só
para NCU, RSU, TCU e motor da usina toda. No inversor e no tracker individual a trava segue, dizendo do que é o chamado e com
quem está. É a mesma regra do App de Campo (v440). Fracttal, banco e lista central de mentira; ativos e pessoas inventados."""
import json
import re
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_oscreator_chamado_pai_origem_25_11 import _cliente
from test_oscreator_garantias_nova_os_07_12 import _corpo as _corpo_nova
from test_oscreator_garantias_nova_os_07_12 import _os, fr  # noqa: F401 — a fixture é usada pelo nome
from test_oscreator_solic_pcm import api  # noqa: F401

import os_central  # noqa: E402
from os_web import acomp_nova as AN  # noqa: E402
from os_web import acomp_web as aw  # noqa: E402
from os_web import chamado_aberto as CA  # noqa: E402
from os_web import insp_web as iw  # noqa: E402

EST = {"id": 601, "code": "TST-UFV100-ETKR1", "tipo": "Estrutura Trackers", "description": "Estrutura Trackers  Cidade { x }",
       "usina": "Usina Teste", "cliente": "Cliente Teste"}
TRK = {"id": 602, "code": "TST-UFV100-ETKR1.10", "tipo": "Estrutura Trackers", "description": "Tracker 1.10 STI { x }",
       "usina": "Usina Teste", "cliente": "Cliente Teste"}


def _reg(folio, code, tipo="Administrativa", status=1, titulo="TCU 2.10 / 1.6", com="Pessoa Um", note="", data="2026-10-23T15:01:00"):
    insp = tipo == "Inspeção"
    return SimpleNamespace(folio=folio, status_id=status, tipo_tarefa=tipo, codigos=(code,), code=code, atribuido_a=com, data=data,
                           descricao="[%s] - %s" % (titulo, "Inspeção para chamado STI" if insp else "Acompanhamento de chamado STI"),
                           etiquetas=((1, "Aguardando Garantia" if insp else "CHAMADOS"),), note=note)


@pytest.fixture
def cena(monkeypatch):
    c = SimpleNamespace(feitas=[], regs=[_reg("17355", EST["code"]), _reg("17356", EST["code"], titulo="TCU 1.24")],
                        foto={EST["code"]: {"inspecao": "", "adm": "17356", "coluna": "chegaram"},
                              TRK["code"]: {"inspecao": "", "adm": "18000", "coluna": "chegaram"}})
    monkeypatch.setattr(api, "load_assets_cached", lambda *a, **k: [EST, TRK])
    monkeypatch.setattr(api, "create_inspecao_chamado", lambda **kw: c.feitas.append(kw) or {"wo_folio": "30001", "n_subtarefas": 3})
    monkeypatch.setattr(CA, "_ler", lambda: c.foto)

    def lista():
        por = {}
        for r in c.regs:
            for k in r.codigos:
                por.setdefault(k, []).append(r)
        return SimpleNamespace(por_codigo_ativo=por)
    monkeypatch.setattr(os_central, "atual", lista)
    CA.esquecer()
    yield c
    CA.esquecer()


def _criar(ativo, **kw):
    corpo = {"ativo": ativo["id"], "marca": iw.ci.marcas_para("Estrutura Trackers")[0], "resp_id": 9, "resp_nome": "Pessoa Teste",
             "obs": "NCU 2 sem comunicação"}
    return _cliente().post("/os/api/insp/criar", json=dict(corpo, **kw))


@pytest.mark.parametrize("a, sim", [
    (EST, True), ({"code": "abc-xyz100-etkr2 ", "description": " estrutura Fixa"}, True), (TRK, False),
    ({"code": "TST-UFV100-ETKR1.1.101", "description": "Tracker 1.1.101"}, False),
    ({"code": "TST-UFV100-ETKR1", "description": "Tracker 1"}, False),
    ({"code": "TST-UFV100-ETKR1.10", "description": "Estrutura"}, False), ({"code": "TST-UFV100-NCU1", "description": "NCU 1"}, False),
    ({}, False), (None, False)])
def test_quem_e_a_estrutura_inteira(a, sim):
    assert CA.estrutura_inteira(a) is sim


def test_a_estrutura_pergunta_com_todos_os_chamados_e_nao_cria(cena):
    r = _criar(EST)
    j = r.get_json()
    assert r.status_code == 409 and cena.feitas == []
    for t in ("OS 17355", "OS 17356", "TCU 2.10 / 1.6", "TCU 1.24", "com Pessoa Um", "desde 23/10/2026", "outra falha"):
        assert t in j["pergunta"], t
    assert j["pergunta"].index("17356") < j["pergunta"].index("17355")          # do mais novo ao mais velho
    assert "já tem chamado em aberto" in j["erro"]                              # a tela velha no navegador mostra o motivo


def test_confirmada_a_outra_falha_cria_e_a_nota_diz(cena):
    r = _criar(EST, outra_falha=True)
    assert r.status_code == 200 and len(cena.feitas) == 1
    assert cena.feitas[0]["note"] == ("NCU 2 sem comunicação\nOutra falha na mesma estrutura: já havia em aberto a OS 17356 e a "
                                      "OS 17355.")
    assert _criar(EST, outra_falha="false").status_code == 409                  # só o verdadeiro confirma


def test_o_tracker_individual_segue_travado_e_diz_do_que_e(cena):
    cena.regs = [_reg("18000", TRK["code"], titulo="Tracker 1.10", com="Pessoa Dois")]
    for kw in ({}, {"outra_falha": True}):
        r = _criar(TRK, **kw)
        j = r.get_json()
        assert r.status_code == 409 and "pergunta" not in j and cena.feitas == []
        assert "administrativa 18000" in j["erro"] and "com Pessoa Dois" in j["erro"] and "Tracker 1.10" in j["erro"]


def test_sem_chamado_aberto_a_estrutura_cria_como_antes(cena):
    cena.foto = {}
    r = _criar(EST, outra_falha=True)
    assert r.status_code == 200 and cena.feitas[0]["note"] == "NCU 2 sem comunicação"


def test_o_detalhe_junta_a_inspecao_com_a_administrativa_dela(cena):
    cadeia = "[CHAMADO] Acompanhamento — STI · Estrutura Trackers\nOS de campo: 1 · Inspeção: 20602 · Ativo: " + EST["code"]
    cena.regs = [_reg("20602", EST["code"], "Inspeção", 2), _reg("20605", EST["code"], note=cadeia), _reg("20700", EST["code"], "Inspeção"),
                 _reg("20100", EST["code"], status=3), _reg("20101", EST["code"], "Corretiva")]
    assert [d["folio"] for d in CA.detalhes(EST["code"], {"adm": "20605"})] == ["20700", "20605"]


def test_sem_a_lista_central_o_aviso_sai_com_os_numeros_da_foto(cena, monkeypatch):
    def falha():
        raise RuntimeError("sem lista")
    monkeypatch.setattr(os_central, "atual", falha)
    assert CA.detalhes(EST["code"], {"inspecao": "5", "adm": "6"}) == [{"folio": "6", "titulo": "", "com": "", "desde": ""}]
    assert "OS 17356" in _criar(EST).get_json()["pergunta"]


# ── a Nova OS de acompanhamento (Garantias) ──
@pytest.fixture
def nova(fr, monkeypatch):  # noqa: F811
    monkeypatch.setattr(api, "load_assets_cached", lambda *a, **k: [EST, TRK])
    monkeypatch.setattr(os_central, "atual", lambda: SimpleNamespace(por_codigo_ativo={EST["code"]: [_reg("601", EST["code"])]}))
    fr.os["12345"] = _os(tarefas=(EST["code"],), code=EST["code"])
    fr.abertos[EST["code"]] = {"inspecao": "", "adm": "601", "coluna": "ticket"}
    return fr


def test_a_nova_os_de_acompanhamento_pergunta_na_estrutura(nova):
    [a] = AN.conferir("12345")["ativos"]
    assert a["aberto"] == "" and "OS 601" in a["pergunta"]
    corpo = _corpo_nova(ativo=EST["code"], marca="A confirmar")
    r = AN.criar(corpo)
    assert "já tem chamado em aberto" in r["erro"] and "OS 601" in r["pergunta"] and not nova.criadas
    assert AN.criar(dict(corpo, outra_falha=True))["ok"] and len(nova.criadas) == 1
    nota = nova.criadas[0][2]["note"]
    n = aw.ler_nota(nota)
    assert (n["os_campo"], n["inspecao"], n["ativo"]) == ("12345", "", EST["code"])          # o quadro segue lendo a cadeia
    assert {"rotulo": "Outra falha na mesma estrutura", "valor": "já havia em aberto a OS 601."} in n["info"]


def test_a_nova_os_no_tracker_individual_segue_travada(nova):
    nova.os["12345"] = _os(tarefas=(TRK["code"],), code=TRK["code"])
    nova.abertos[TRK["code"]] = {"inspecao": "", "adm": "602"}
    assert "já tem chamado em aberto (administrativa 602)" in AN.conferir("12345")["erro"]


def test_a_estrutura_livre_vem_sem_pergunta(nova):
    nova.abertos.clear()
    assert AN.conferir("12345")["ativos"][0]["pergunta"] == ""


# ── as telas ──
WEB = Path(iw.__file__).parent / "static"


def test_a_tela_da_inspecao_pergunta_e_reenvia_confirmado():
    if not shutil.which("node"):
        pytest.skip("sem node")
    js = (WEB / "insp.js").read_text(encoding="utf-8")
    fn = re.search(r"  async function pedirCriacao\(.*?\n  }\n", js, re.S).group(0)
    prog = """
    const env=[]; let resposta=%s, aceita=true; const perguntas=[];
    const confirm=(t)=>{ perguntas.push(t); return aceita; };
    const postar=async(u,c)=>{ env.push(c); if(!c.outra_falha){ const e=new Error('trava'); e.dados=resposta; throw e; } return {ok:1}; };
    %s
    (async()=>{ const r={};
      r.sim=await pedirCriacao({ativo:1}); r.env=env.slice(); aceita=false; r.nao=await pedirCriacao({ativo:1});
      resposta={erro:'x'}; try{ await pedirCriacao({ativo:1}); r.erro=''; }catch(e){ r.erro=e.message; }
      r.perguntas=perguntas; console.log(JSON.stringify(r)); })();
    """ % (json.dumps({"pergunta": "É outra falha?"}), fn)
    r = json.loads(subprocess.run(["node", "-e", prog], capture_output=True, text=True, encoding="utf-8", check=True, timeout=60).stdout)
    assert r["sim"] == {"ok": 1} and r["env"] == [{"ativo": 1}, {"ativo": 1, "outra_falha": True}]
    assert r["nao"] is None and r["erro"] == "trava" and r["perguntas"] == ["É outra falha?"] * 2
    assert "e.dados = j" in js


def test_a_tela_da_nova_os_confirma_antes_de_criar():
    js = (WEB / "acomp.js").read_text(encoding="utf-8")
    assert "if (escolhido.pergunta && !confirm(escolhido.pergunta)) return;" in js
    assert "outra_falha: !!escolhido.pergunta" in js
