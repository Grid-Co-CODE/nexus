"""A cópia das filhas das OS pai dos casos de ETM e das OS ligadas à mão (spec 4.3: a leitura que era ao vivo, uma por OS
pai, passa a ser por trás de 30 em 30 min; a filha concluída não se relê). Fracttal falso; nomes de mentira."""
import gzip
import json
import time

import pytest

from nexus.engenharia import os_equipe
from nexus.performance.etm import filhas as F
from nexus.performance.etm import leitura as L

from test_engenharia_etm import w


def _filha(folio, pai, status=1):
    x = w(folio, "Corretiva", status=status)
    x["id_parent_wo"] = pai
    return x


@pytest.fixture
def fracttal(app, tmp_path, monkeypatch):
    """O Fracttal falso: `filhas` por `id_parent_wo`, a OS ligada por `wo_folio`; `base` é o que ele devolve."""
    app.config["NEXUS_DADOS"] = str(tmp_path)
    est = {"pedidos": [], "filhas": {901: [_filha(11, 901), _filha(12, 901, status=3)]},
           "os": {77: [w(77, "Corretiva")]}, "cai": set()}

    def ler(path):
        est["pedidos"].append(path)
        chave, _, resto = path.partition("?")[2].partition("=")
        n = int(resto.split("&")[0])
        if n in est["cai"]:
            raise RuntimeError("recusou")
        if chave == "id_parent_wo":
            return {"data": est["filhas"].get(n, [])}
        if chave == "wo_folio":
            return {"data": est["os"].get(n, [])}
        raise AssertionError(f"a cópia não lê {path}")
    monkeypatch.setattr(os_equipe, "_ler_fracttal", ler)
    F.limpar()
    yield est
    F.limpar()


def _pai(wid, status="Em Processo"):
    return {"wid": wid, "os": str(wid), "status": status}


def test_rele_as_pai_abertas_e_grava_no_disco(app, fracttal, tmp_path):
    with app.app_context():
        F.reler([_pai(901)], [])
        d = F.dados()
    assert [o["os"] for o in d["filhas"]["901"]] == ["11", "12"] and not d["erro"] and d["lido"]
    assert (tmp_path / "performance" / "etm_filhas.json.gz").exists()


def test_pai_encerrada_nao_se_rele(app, fracttal):
    with app.app_context():
        F.reler([_pai(901)], [])                       # 1ª: a cópia ganha as filhas (a 12 concluída, a 11 aberta)
        fracttal["filhas"][901] = [_filha(11, 901, 3), _filha(12, 901, 3)]
        F.reler([_pai(901)], [])                       # a pai aberta se relê; agora as duas filhas estão concluídas
        fracttal["pedidos"].clear()
        F.reler([_pai(901, "Concluída")], [])
        assert fracttal["pedidos"] == []                # pai e filhas encerradas: zero pedidos
        F.reler([_pai(901, "Concluída"), _pai(None)], [])
        assert fracttal["pedidos"] == []                # a pai sem wid nunca se lê
        assert len(F.dados()["filhas"]["901"]) == 2


def test_pai_concluida_com_filha_aberta_se_rele(app, fracttal):
    with app.app_context():
        F.reler([_pai(901, "Concluída")], [])           # sem cópia das filhas, não dá para dizer que acabou
    assert len(fracttal["pedidos"]) == 1


def test_pai_encerrada_sem_filha_lida_nao_se_rele(app, fracttal):
    # M2 da revisão final (04/12/2026): a lista vazia é dado lido ("essa pai não tem filhas"), não falta de cópia; o
    # teste de verdade (`and antes`) relia toda pai concluída sem filha a cada volta do `manter_quente`
    fracttal["filhas"][903] = []
    with app.app_context():
        F.reler([_pai(903, "Concluída")], [])          # 1ª: sem cópia, lê (e a cópia fica com a lista vazia)
        assert len(fracttal["pedidos"]) == 1 and F.dados()["filhas"]["903"] == []
        F.reler([_pai(903, "Concluída")], [])
    assert len(fracttal["pedidos"]) == 1                # a 2ª não pede nada


def test_falha_de_uma_pai_mantem_a_copia(app, fracttal):
    fracttal["filhas"][902] = [_filha(21, 902)]
    with app.app_context():
        F.reler([_pai(901), _pai(902)], [])
        fracttal["cai"].add(901)
        d = F.reler([_pai(901), _pai(902)], [])
    assert [o["os"] for o in d["filhas"]["901"]] == ["11", "12"] and [o["os"] for o in d["filhas"]["902"]] == ["21"]
    assert d["erro"] and "1" in d["erro"]
    # a releitura diz QUAIS falharam: a virada relê só essas (04/12/2026, o 429 no fim da rajada das 79 pai)
    assert d["falhas"] == ["901"]


def test_ligadas_vem_por_ler_os(app, fracttal):
    with app.app_context():
        d = F.reler([], ["77", "88"])                   # a 88 o Fracttal não tem: não entra
    assert list(d["ligadas"]) == ["77"] and d["ligadas"]["77"]["os"] == "77"


def test_o_que_saiu_da_lista_continua_na_copia(app, fracttal):
    # o caso resolvido tira as pais da lista, mas a dobra refaz a história: as filhas de antes não somem
    with app.app_context():
        F.reler([_pai(901)], ["77"])
        d = F.reler([_pai(902)], [])
    assert [o["os"] for o in d["filhas"]["901"]] == ["11", "12"] and list(d["ligadas"]) == ["77"]


def test_subida_le_o_disco(app, fracttal):
    with app.app_context():
        F.reler([_pai(901)], ["77"])
        lido = F.dados()["lido"]
        F.limpar()                                      # o reinício do deploy
        fracttal["pedidos"].clear()
        d = F.dados()
    assert fracttal["pedidos"] == [] and d["lido"] == lido
    assert [o["os"] for o in d["filhas"]["901"]] == ["11", "12"] and list(d["ligadas"]) == ["77"]


def test_formato_diferente_e_ignorado(app, fracttal, tmp_path):
    arq = tmp_path / "performance" / "etm_filhas.json.gz"
    arq.parent.mkdir(parents=True)
    arq.write_bytes(gzip.compress(json.dumps({"formato": F.FORMATO + 1, "ts": 5.0, "filhas": {"1": []},
                                              "ligadas": {}}).encode()))
    with app.app_context():
        d = F.dados()
    assert d["filhas"] == {} and d["lido"] == 0


def test_pedir_releitura_no_teste_e_sincrona(app, fracttal):
    with app.app_context():
        F.pedir_releitura(app, [_pai(901)], [])
        assert "901" in F.dados()["filhas"]


def test_releitura_parcial_nao_carimba_a_hora_nem_o_erro(app, fracttal):
    # a OS que alguém acabou de ligar ao caso (03/12/2026) é relida só ela: a hora da cópia é da rodada inteira, e
    # carimbada por uma OS adiaria por 30 min a volta das outras pai
    fracttal["filhas"][902] = [_filha(21, 902)]
    fracttal["cai"].add(903)
    with app.app_context():
        F.reler([_pai(901)], [])
        ts = F.dados()["lido"]
        F._EST["erro"] = "2 OS não puderam ser relidas; ficou a cópia anterior"
        F.pedir_releitura(app, [_pai(902), _pai(903)], ["77"], carimbar=False)     # a 903 falha: o erro não muda
        d = F.dados()
    assert d["lido"] == ts and d["erro"] == "2 OS não puderam ser relidas; ficou a cópia anterior"
    assert [o["os"] for o in d["filhas"]["902"]] == ["21"] and list(d["ligadas"]) == ["77"]
    assert [o["os"] for o in d["filhas"]["901"]] == ["11", "12"] and not F._EST["lendo"]


def test_manter_quente_so_com_a_tela_usada_e_a_copia_velha(app, fracttal):
    fonte = lambda: ([_pai(901)], [])                  # noqa: E731
    agora = time.time()
    L.limpar()
    assert F._tique(app, fonte, agora) is False        # a tela não foi usada
    L.marcar_uso()
    assert F._tique(app, fonte, agora) is True         # usada e sem cópia: relê
    assert F._tique(app, fonte, agora + 60) is False   # cópia nova
    assert F._tique(app, fonte, agora + F.VALIDADE_S + 60) is True
    assert F._tique(app, fonte, agora + L.USO_S + F.VALIDADE_S + 120) is False   # a tela ficou sem uso há mais de 2 h
    L.limpar()
