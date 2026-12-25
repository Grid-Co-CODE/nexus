"""O ID do Registro mestre na usina das tabelas da Zeladoria (24/12/2026, `nexus/zeladoria/usinas_mestre.py`). Estado
montado à mão, com o gravador de verdade; nomes fictícios."""
import pytest

from nexus.cadastro.cifra import Cofre, gerar_chave
from nexus.dados import conferencia
from nexus.zeladoria import gravacao, usinas_mestre
from nexus.zeladoria import tabelas as T

CLIENTES = [{"cliente_id": 1, "nome": "Sol Norte"}, {"cliente_id": 2, "nome": "VentoSul"}]


def _cad(uid, nome, cliente=1, codigo=None, cidade="Pinhal", uf="SP", mwp=3.0, excluido="não"):
    return {"usina_id": uid, "nome": nome, "cliente_id": cliente, "codigo": codigo, "cidade": cidade, "uf": uf,
            "potencia_contratual": mwp, "excluido": excluido}


CADASTRO = [_cad(10, "Quimera 1", codigo="SOL-QUI100"), _cad(11, "Quimera 2", codigo="SOL-QUI200"),
            _cad(12, "Jatobá 1 e 2", cidade="Jatobá"), _cad(13, "Aroeira", cliente=2, codigo="VEN-ARO100", cidade="Aroeira"),
            _cad(14, "Cedro", cidade="Cedro"), _cad(15, "Cedro", cliente=2, cidade="Cedro")]


def _u(uid, usina, cliente="Sol Norte", codigo=None, cidade="Pinhal", uf="SP", mwp=3.0, **k):
    return {"id": uid, "usina": usina, "cliente": cliente, "codigo": codigo, "cidade": cidade, "uf": uf,
            "capacidade_mwp": mwp, "excluido": False, **k}


BASE = {"id": "text", "usina_id": "text", "usina": "text", "ufv": "text"}
TIPOS = {"usinas": {"id": "text", "usina": "text", "cliente": "text", "codigo": "text", "cidade": "text", "uf": "text",
                    "capacidade_mwp": "numeric", "excluido": "boolean"},
         **{a: dict(BASE) for a in usinas_mestre.LIGACOES},
         "cronograma_alteracoes": {"id": "text", "usina_id": "text"}}
for _a, _cols in T.COLUNAS_NOVAS.items():
    if _a in TIPOS:
        TIPOS[_a].update({c: t for c, t in _cols if c == T.COLUNA_USINA_MESTRE})


def _gravador(tmp_path, **abas):
    g = gravacao.Gravador(base="http://pg.falso", token="t", sessao=None, cofre=Cofre(gerar_chave()),
                          diario=tmp_path / "diario.jsonl")
    g.carregar({"abas": {a: list(abas.get(a) or []) for a in TIPOS}, "tipos": TIPOS, "chaves": {a: "id" for a in TIPOS},
                "versao": 0, "versoes": {}})
    return g


def _ids(g, aba):
    return {l["id"]: l.get("usina_mestre_id") for l in g.estado["abas"][aba]}


def _volta(g, cadastro=CADASTRO):
    return usinas_mestre.sincronizar(g, cadastro, CLIENTES)


@pytest.mark.parametrize("usina, esperado", [
    (_u("A", "Quimera I"), 10),                                          # o motor do cadastro (romano)
    (_u("A", "Jatobá 1 e 2", cidade="Jatobá"), 12),                      # escrito igual, e o motor não casa
    (_u("A", "Aroeira", codigo="ven-aro100", cidade="Aroeira"), 13),     # o código, mesmo com o cliente diferente
    (_u("A", "Aroeira", cidade="Aroeira"), None),                        # nome igual em outro cliente, sem código
    (_u("A", "Quimera 1", codigo="SOL-QUI200"), None),                   # o código diz uma, o nome diz outra
    (_u("A", "Ipê Amarelo", cidade="Outra"), None),
])
def test_como_a_usina_casa(usina, esperado):
    r = usinas_mestre.Cadastro(CADASTRO, CLIENTES).casar(usina)
    assert (r[0] if r else None) == esperado


def test_a_excluida_do_cadastro_nao_recebe_ninguem():
    assert usinas_mestre.Cadastro([_cad(10, "Quimera 1", excluido="sim")], CLIENTES).casar(_u("A", "Quimera 1")) is None


def test_a_volta_grava_o_id_na_usina_e_nas_tabelas_sem_mexer_no_codigo_antigo(tmp_path):
    g = _gravador(tmp_path, usinas=[_u("USN-1", "Quimera 1"), _u("USN-2", "Quimera 2")],
                  ordens_servico=[{"id": "o1", "usina_id": "USN-2"}, {"id": "o2", "usina_id": None}],
                  cotacoes=[{"id": "c1", "usina": "QUIMERA 1 - SOL NORTE"}, {"id": "c2", "usina": "Quimera 2"},
                            {"id": "c3", "usina": "Outra - Sol Norte"}],
                  financeiro_parcelas=[{"id": "p1", "ufv": "Sol Norte - Quimera 1"}, {"id": "p2", "ufv": "Quimera 1 + Quimera 2"},
                                       {"id": "p3", "ufv": None}],
                  criticidade_rondas=[{"id": "k1", "usina_id": None, "usina": "Sol Norte - Quimera 2 - SP"}],
                  cronograma_alteracoes=[{"id": "h1", "usina_id": "USN-1"}])
    r = _volta(g)
    assert _ids(g, "usinas") == {"USN-1": 10, "USN-2": 11}
    assert _ids(g, "ordens_servico") == {"o1": 11, "o2": None}
    assert _ids(g, "cotacoes") == {"c1": 10, "c2": 11, "c3": None}
    assert _ids(g, "financeiro_parcelas") == {"p1": 10, "p2": None, "p3": None}
    assert _ids(g, "criticidade_rondas") == {"k1": 11}
    assert g.estado["abas"]["ordens_servico"][0]["usina_id"] == "USN-2"
    assert "usina_mestre_id" not in g.estado["abas"]["cronograma_alteracoes"][0]      # o histórico não se reescreve
    assert r["linhas"] == 7 and (r["usinas"], r["ligadas"], r["sem_par"], r["repetidas"]) == (2, 2, [], [])


def test_a_segunda_volta_nao_grava_nada(tmp_path):
    g = _gravador(tmp_path, usinas=[_u("USN-1", "Quimera 1")], cotacoes=[{"id": "c1", "usina": "Quimera 1"}])
    _volta(g)
    assert g.estado["versao"] == 1
    assert _volta(g)["linhas"] == 0 and g.estado["versao"] == 1


def test_o_nome_de_duas_usinas_so_liga_com_o_cliente(tmp_path):
    g = _gravador(tmp_path, usinas=[_u("USN-1", "Cedro", cidade="Cedro"), _u("USN-2", "Cedro", "VentoSul", cidade="Cedro")],
                  periodos=[{"id": "p1", "usina": "Cedro"}, {"id": "p2", "usina": "CEDRO - VENTOSUL"}])
    _volta(g)
    assert _ids(g, "periodos") == {"p1": None, "p2": 15}


def test_a_linha_que_trocou_de_usina_troca_de_id(tmp_path):
    g = _gravador(tmp_path, usinas=[_u("USN-1", "Quimera 1"), _u("USN-2", "Quimera 2")],
                  ordens_servico=[{"id": "o1", "usina_id": "USN-1"}], cotacoes=[{"id": "c1", "usina": "Quimera 1"}])
    _volta(g)
    g.aplicar([{"op": "upsert", "view": "rf_ordens_servico", "linhas": [{"id": "o1", "usina_id": "USN-2"}]},
               {"op": "upsert", "view": "rf_cotacoes", "linhas": [{"id": "c1", "usina": "texto solto"}]}],
              {"status": "aprovado", "papel": "HEAD", "email": "x@x"}, g.estado["versao"])
    assert _ids(g, "ordens_servico") == {"o1": 10}          # o salvamento do app não apaga a coluna do Nexus
    _volta(g)
    assert _ids(g, "ordens_servico") == {"o1": 11} and _ids(g, "cotacoes") == {"c1": None}


def test_a_usina_ligada_que_mudou_de_nome_nao_perde_o_id(tmp_path):
    g = _gravador(tmp_path, usinas=[_u("USN-1", "Nome Novo Qualquer", cidade="Outra", usina_mestre_id=10)])
    assert _volta(g)["linhas"] == 0 and _ids(g, "usinas") == {"USN-1": 10}
    _volta(g, [u for u in CADASTRO if u["usina_id"] != 10])  # saiu do cadastro: o ID apontaria para o nada
    assert _ids(g, "usinas") == {"USN-1": None}


def test_a_usina_excluida_da_zeladoria_nao_liga(tmp_path):
    g = _gravador(tmp_path, usinas=[_u("UFV-1", "Quimera 1", excluido=True), _u("USN-1", "Quimera 1")],
                  periodos=[{"id": "p1", "usina": "Quimera 1"}])
    r = _volta(g)
    assert _ids(g, "usinas") == {"UFV-1": None, "USN-1": 10} and _ids(g, "periodos") == {"p1": 10} and r["repetidas"] == []


def test_a_volta_do_servidor_le_o_registro_mestre_e_com_ele_vazio_nao_grava(tmp_path, monkeypatch):
    g = _gravador(tmp_path, usinas=[_u("USN-1", "Quimera 1")])
    banco = {"usinas": [], "clientes": CLIENTES}
    monkeypatch.setattr(gravacao.livros, "ler", lambda base, s, livro, aba=None: banco[aba])
    assert gravacao.uma_volta_das_usinas(g) == {"linhas": 0, "sem_cadastro": True} and g.estado["versao"] == 0
    banco["usinas"] = CADASTRO
    assert gravacao.uma_volta_das_usinas(g)["linhas"] == 1 and _ids(g, "usinas") == {"USN-1": 10}


def test_as_tabelas_ligadas_sao_as_que_tem_a_coluna_e_ela_vai_em_claro():
    com = {a for a, cols in T.COLUNAS_NOVAS.items() if any(c == T.COLUNA_USINA_MESTRE for c, _t in cols)}
    assert com == {"usinas", *usinas_mestre.LIGACOES} and not com & set(T.HISTORICO)
    assert not T.coluna_cifrada("cotacoes", T.COLUNA_USINA_MESTRE, "bigint")


def test_a_conferencia_diaria_so_olha_a_coluna_do_registro_mestre():
    abas = {(T.LIVRO_APP, "rota_equipe"): {}, (T.LIVRO_APP, "config"): {}}
    assert conferencia.tabelas_a_conferir(abas) == [(T.LIVRO_APP, "rota_equipe", None)]
    linhas = [{"id": 1, "usina_id": "USN-1", "equipe_id": "E9", "usina_mestre_id": 10},
              {"id": 2, "usina_id": "USN-2", "equipe_id": "E9", "usina_mestre_id": 99}]
    t = conferencia.conferir_tabela([linhas], {"usina": {10}, "equipe": {1}}, (), None, T.COLUNA_USINA_MESTRE)
    assert t["colunas"] == {"usina_mestre_id": {"alvo": "usina", "preenchido": 2, "orfaos": 1, "distintos": 1}}
