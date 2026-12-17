"""O fornecedor das OS da Zeladoria com o nome do cadastro de Fornecedores (16/12/2026). Estado montado à mão, com o
gravador de verdade; nomes fictícios. Levi: "dá para resolver essa merda não?" (a OS com "EMPRESA BRAVA" não aparecia
no link da empresa "Empresa Brava Solar")."""
from datetime import date

from nexus.cadastro.cifra import Cofre, gerar_chave
from nexus.zeladoria import fornecedores_das_os as F
from nexus.zeladoria import gravacao

HOJE = date(2026, 12, 16)
TIPOS = {
    "fornecedores": {"id": "text", "empresa": "text", "tipo": "text", "excluido": "boolean"},
    "ordens_servico": {"id": "text", "numero": "text", "fornecedor_texto": "text", "status": "text",
                       "excluido": "boolean"},
    "log": {"id": "bigint", "em": "date", "quem": "text", "acao": "text", "alvo": "text", "cotacao_id": "text",
            "obs": "text"},
}
FORN = [{"id": "f1", "empresa": "Empresa Brava Solar", "excluido": False},
        {"id": "f2", "empresa": "Novas Soluções", "excluido": False},
        {"id": "f3", "empresa": "Equipe Norte", "excluido": False},
        {"id": "f4", "empresa": "Equipe Norte Dois", "excluido": False},
        {"id": "f9", "empresa": "Velha Roçagem", "excluido": True}]


def _os(i, texto, **mais):
    return {"id": f"o{i}", "numero": str(1000 + i), "fornecedor_texto": texto, "status": "aberta", "excluido": False,
            **mais}


def _gravador(tmp_path, oss):
    g = gravacao.Gravador(base="http://pg.falso", token="t", sessao=None, cofre=Cofre(gerar_chave()),
                          diario=tmp_path / "diario.jsonl")
    g.carregar({"abas": {"fornecedores": [dict(f) for f in FORN], "ordens_servico": oss, "log": []}, "tipos": TIPOS,
                "chaves": {a: "id" for a in TIPOS}, "versao": 0, "versoes": {}})
    return g


def _nomes(g):
    return {l["id"]: l["fornecedor_texto"] for l in g.estado["abas"]["ordens_servico"]}


def test_o_nome_curto_ou_com_apelido_vira_o_do_cadastro(tmp_path):
    g = _gravador(tmp_path, [_os(1, "EMPRESA BRAVA"), _os(2, "XYZ (NOVAS SOLUÇÕES)"), _os(3, "Empresa brava"),
                             _os(4, "Empresa Brava Solar"), _os(5, "EQUIPE NORTE")])
    r = F.sincronizar(g, HOJE)
    assert _nomes(g) == {"o1": "Empresa Brava Solar", "o2": "Novas Soluções", "o3": "Empresa Brava Solar",
                         "o4": "Empresa Brava Solar", "o5": "EQUIPE NORTE"}     # o 5 já casa: fica como está
    assert r["linhas"] == 3 and g.estado["versao"] == 1
    assert g.estado["abas"]["ordens_servico"][0] == {**_os(1, "Empresa Brava Solar")}


def test_o_que_casa_com_dois_o_curto_e_o_sem_par_ficam_e_a_volta_diz(tmp_path):
    g = _gravador(tmp_path, [_os(1, "NORTE"), _os(2, "SUL"), _os(3, "TERCEIRO"), _os(4, "VELHA ROÇAGEM LTDA"),
                             _os(5, "")])
    r = F.sincronizar(g, HOJE)
    assert _nomes(g) == {"o1": "NORTE", "o2": "SUL", "o3": "TERCEIRO", "o4": "VELHA ROÇAGEM LTDA", "o5": ""}
    assert r["linhas"] == 0 and g.estado["versao"] == 0
    assert r["sem_par"] == {"NORTE": 1, "SUL": 1, "TERCEIRO": 1, "VELHA ROÇAGEM LTDA": 1}


def test_a_os_excluida_nao_e_tocada(tmp_path):
    g = _gravador(tmp_path, [_os(1, "EMPRESA BRAVA", excluido=True)])
    assert F.sincronizar(g, HOJE)["linhas"] == 0 and _nomes(g) == {"o1": "EMPRESA BRAVA"}


def test_cada_troca_deixa_rastro_e_a_segunda_volta_nao_grava(tmp_path):
    g = _gravador(tmp_path, [_os(1, "EMPRESA BRAVA"), _os(2, "EMPRESA BRAVA"), _os(3, "XYZ (NOVAS SOLUÇÕES)")])
    F.sincronizar(g, HOJE)
    log = sorted(g.estado["abas"]["log"], key=lambda l: l["obs"])
    assert [l["obs"] for l in log] == ["EMPRESA BRAVA → Empresa Brava Solar (2 OS)",
                                       "XYZ (NOVAS SOLUÇÕES) → Novas Soluções (1 OS)"]
    assert all(l["acao"] == F.ACAO and l["quem"] == F.SISTEMA["email"] and l["alvo"] == "ordens_servico"
               and l["em"] == "2026-12-16" for l in log)
    assert F.sincronizar(g, HOJE)["linhas"] == 0 and g.estado["versao"] == 1


def test_a_volta_do_servidor_acerta_o_fornecedor(tmp_path):
    g = _gravador(tmp_path, [_os(1, "EMPRESA BRAVA")])
    assert gravacao.uma_volta_dos_fornecedores(g)["linhas"] == 1 and _nomes(g) == {"o1": "Empresa Brava Solar"}
