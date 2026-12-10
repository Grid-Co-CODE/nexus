"""O local da falha no fato do chamado (10/12/2026, Levi: "tem que ter a opção de escolher onde foi a falha"): o que a
pessoa escolheu na tela de Garantias (`os_creator · chamados_obs`, tipo "local"), um ou mais da lista fechada, com a
linhagem. A sugestão pela nota não entra; o texto do "Outro" e a pessoa ficam na aba. Dado falso: nenhuma pessoa, nenhum
texto de nota real."""
import json
import runpy
from collections import Counter
from pathlib import Path

from test_campo_chamados_acompanhamento import AGORA, _Fracttal, _lig, _w, banco  # noqa: F401  (banco é fixture)

from nexus.campo import chamados_acompanhamento as P
from nexus.dados import dominios as DOM
from nexus.dados import fato_chamado as F

RAIZ = Path(__file__).resolve().parent.parent
CAB_OBS = ["id", "quando", "os", "ativo", "tipo", "texto", "quem", "email", "extra"]


def test_a_lista_e_a_mesma_da_tela_de_garantias():
    """CÓPIA de `acomp_local.LOCAIS` (a camada de dados não importa o clone do OS Creator): o módulo é puro e roda sozinho."""
    arq = RAIZ / "nexus" / "torres" / "oscreator" / "os_creator" / "os_web" / "acomp_local.py"
    assert runpy.run_path(str(arq))["LOCAIS"] == DOM.LOCAL_FALHA


def test_o_dominio_junta_na_ordem_da_lista_e_fora_dela_fica_vazio():
    assert DOM.local_falha(["Motor / atuador", "TCU (controlador do tracker)"]) == \
        ("TCU (controlador do tracker) + Motor / atuador", False)
    assert DOM.local_falha([]) == (None, False)
    assert DOM.local_falha(None) == (None, False)
    assert DOM.local_falha(["TCU (controlador do tracker)", "Inventado"]) == (None, True)


def test_vale_a_ultima_escolha_da_tela():
    obs = [{"quando": "2026-12-10T10:00:00", "os": "16034", "tipo": "local", "extra": json.dumps({"locais": ["NCU"]})},
           {"quando": "2026-12-10T11:00:00", "os": "16034", "tipo": "local",
            "extra": {"locais": ["RSU", "Outro"], "outro": "texto"}},
           {"quando": "2026-12-10T09:00:00", "os": "16040", "tipo": "local", "extra": {"locais": []}},
           {"quando": "2026-12-10T09:00:00", "os": "16050", "tipo": "status", "extra": {"status": "Standby"}}]
    assert F.local_da_tela(obs) == {"16034": (["RSU", "Outro"], "tela"), "16040": ([], "tela")}
    # a carga do levantamento de 10/12/2026 leva a marca; marca desconhecida vale "tela"
    lev = [{"quando": "1", "os": "1", "tipo": "local", "extra": {"locais": ["NCU"], "por": "levantamento"}},
           {"quando": "1", "os": "2", "tipo": "local", "extra": {"locais": ["NCU"], "por": "inventada"}}]
    assert F.local_da_tela(lev) == {"1": (["NCU"], "levantamento"), "2": (["NCU"], "tela")}


def test_as_colunas_no_fim_a_linhagem_e_a_conta_do_fora_da_lista():
    assert F.CAB_CHAMADO[-2:] == ["local_falha", "local_falha_por"]
    rows = [_w(16034, 1, "2026-10-10T13:00:00+00:00"), _w(16040, 1, "2026-10-10T13:00:00+00:00"),
            _w(16050, 1, "2026-10-10T13:00:00+00:00"), _w(16060, 1, "2026-10-10T13:00:00+00:00")]
    conta = Counter()
    out = F.linhas(rows, _lig(), {}, None, {}, conta,
                   locais={"16034": (["Motor / atuador", "TCU (controlador do tracker)"], "tela"),
                           "16040": ([], "tela"), "16050": (["Inventado"], "tela"), "16060": (["NCU"], "levantamento")})
    d = {r[0]: dict(zip(F.CAB_CHAMADO, r)) for r in out}
    assert (d[16034]["local_falha"], d[16034]["local_falha_por"]) == ("TCU (controlador do tracker) + Motor / atuador",
                                                                      "tela")
    assert (d[16040]["local_falha"], d[16040]["local_falha_por"]) == (None, "tela")       # retirado na tela
    assert (d[16050]["local_falha"], d[16050]["local_falha_por"]) == (None, "tela")       # fora da lista: vazio e conta
    assert (d[16060]["local_falha"], d[16060]["local_falha_por"]) == ("NCU", "levantamento")
    rows.append(_w(16070, 1, "2026-10-10T13:00:00+00:00"))
    d = {r[0]: dict(zip(F.CAB_CHAMADO, r)) for r in F.linhas(rows, _lig(), {}, None, {}, Counter(), locais={})}
    assert (d[16070]["local_falha"], d[16070]["local_falha_por"]) == (None, None)         # nunca escolhido
    assert conta["local_fora_da_lista"] == 1


def test_a_publicacao_le_a_escolha_feita_na_tela_sem_o_texto_nem_a_pessoa(app, banco):
    banco.workbooks["os_creator"] = {}
    banco._id("os_creator", "chamados_obs")["linhas"] = [
        {"headers": CAB_OBS,
         "values": ["a1", "2026-12-10T09:00:00", "16034", "X", "local", "Local da falha: Outro: Trilho do carro",
                    "Pessoa Teste", "pessoa@exemplo.invalid", json.dumps({"locais": ["Outro"], "outro": "Trilho do carro"})]}]
    ler = _Fracttal({1: [_w(16034, 1, "2026-10-10T13:00:00+00:00")]})
    with app.app_context():
        rel = P.publicar(app.config, banco, ler=ler, agora=AGORA)
    assert (rel["local_tela"], rel["local_levantamento"], rel["local_fora_da_lista"]) == (1, 0, 0)
    linha = banco.linhas(F.LIVRO, F.ABA)[0]
    assert (linha["local_falha"], linha["local_falha_por"]) == ("Outro", "tela")
    assert "Trilho" not in json.dumps(linha) and "Pessoa" not in json.dumps(linha)
    assert set(linha) == set(F.CAB_CHAMADO)
