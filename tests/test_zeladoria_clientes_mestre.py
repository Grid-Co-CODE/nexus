"""O cliente das tabelas da Zeladoria com o nome do Registro mestre (14/12/2026). Estado montado à mão, com o gravador
de verdade; nomes fictícios."""
from datetime import date

from nexus.cadastro.cifra import Cofre, gerar_chave
from nexus.zeladoria import clientes_mestre, gravacao

HOJE = date(2026, 12, 14)
MESTRE = [
    {"cliente_id": 1, "nome": "Sol Norte", "excluido": "não"},
    {"cliente_id": 2, "nome": "VentoSul", "excluido": "não"},
    {"cliente_id": 3, "nome": "Rio Claro Energia", "excluido": "não"},
]
TIPOS = {
    "usinas": {"id": "bigint", "usina": "text", "cliente": "text"},
    "zeladoria_contratual": {"id": "bigint", "cliente": "text", "ufv": "text", "rocagens_ano": "numeric"},
    "zeladoria_contratual_docs": {"id": "bigint", "cliente": "text", "titulo": "text"},
    "financeiro_parcelas": {"id": "bigint", "cliente": "text", "valor": "numeric"},
    "financeiro_historico": {"id": "bigint", "cliente": "text", "acao": "text"},
    "cotacoes": {"id": "text", "usina": "text"},
    "log": {"id": "bigint", "em": "date", "quem": "text", "acao": "text", "alvo": "text", "cotacao_id": "text",
            "obs": "text"},
}


def _gravador(tmp_path, **abas):
    abas = {a: list(abas.get(a) or []) for a in TIPOS}
    g = gravacao.Gravador(base="http://pg.falso", token="t", sessao=None, cofre=Cofre(gerar_chave()),
                          diario=tmp_path / "diario.jsonl")
    g.carregar({"abas": abas, "tipos": TIPOS, "chaves": {a: "id" for a in abas}, "versao": 0, "versoes": {}})
    return g


def _clientes(g, aba):
    return [l["cliente"] for l in sorted(g.estado["abas"][aba], key=lambda l: l["id"])]


def test_o_nome_proprio_da_zeladoria_vira_o_do_registro_mestre(tmp_path):
    g = _gravador(
        tmp_path,
        zeladoria_contratual=[{"id": 1, "cliente": "Sol Norte Energia", "ufv": "Usina A", "rocagens_ano": 4},
                              {"id": 2, "cliente": "Sol Norte Energia", "ufv": "Usina B", "rocagens_ano": 4},
                              {"id": 3, "cliente": "VENTOSUL", "ufv": "Usina C", "rocagens_ano": 2},
                              {"id": 4, "cliente": "Rio Claro Energia", "ufv": "Usina D", "rocagens_ano": 3}],
        zeladoria_contratual_docs=[{"id": 1, "cliente": "Sol Norte (Associação XYZ)", "titulo": "Contrato"}],
        financeiro_parcelas=[{"id": 1, "cliente": "ventosul", "valor": 10}])
    r = clientes_mestre.sincronizar(g, MESTRE, HOJE)
    assert _clientes(g, "zeladoria_contratual") == ["Sol Norte", "Sol Norte", "VentoSul", "Rio Claro Energia"]
    assert _clientes(g, "zeladoria_contratual_docs") == ["Sol Norte"]
    assert _clientes(g, "financeiro_parcelas") == ["VentoSul"]
    assert r["linhas"] == 5 and g.estado["versao"] == 1
    # o resto da linha fica como estava
    assert g.estado["abas"]["zeladoria_contratual"][0] == {"id": 1, "cliente": "Sol Norte", "ufv": "Usina A",
                                                            "rocagens_ano": 4}


def test_cada_troca_deixa_rastro_no_registro(tmp_path):
    g = _gravador(tmp_path,
                  zeladoria_contratual=[{"id": 1, "cliente": "Sol Norte Energia", "ufv": "A", "rocagens_ano": 4},
                                        {"id": 2, "cliente": "Sol Norte Energia", "ufv": "B", "rocagens_ano": 4}],
                  financeiro_parcelas=[{"id": 1, "cliente": "ventosul", "valor": 10}])
    clientes_mestre.sincronizar(g, MESTRE, HOJE)
    log = sorted(g.estado["abas"]["log"], key=lambda l: l["alvo"])
    assert [l["alvo"] for l in log] == ["financeiro_parcelas", "zeladoria_contratual"]
    assert all(l["acao"] == clientes_mestre.ACAO and l["quem"] == clientes_mestre.SISTEMA["email"]
               and l["em"] == "2026-12-14" for l in log)
    assert log[1]["obs"] == "Sol Norte Energia → Sol Norte (2 linhas)"
    assert log[0]["obs"] == "ventosul → VentoSul (1 linha)"


def test_a_segunda_volta_nao_grava_nada(tmp_path):
    g = _gravador(tmp_path, zeladoria_contratual=[{"id": 1, "cliente": "Sol Norte Energia", "ufv": "A",
                                                   "rocagens_ano": 4}])
    clientes_mestre.sincronizar(g, MESTRE, HOJE)
    r = clientes_mestre.sincronizar(g, MESTRE, HOJE)
    assert r["linhas"] == 0 and g.estado["versao"] == 1 and len(g.estado["abas"]["log"]) == 1


def test_o_que_nao_e_cliente_do_cadastro_fica_e_a_volta_diz(tmp_path):
    g = _gravador(tmp_path,
                  financeiro_parcelas=[{"id": 1, "cliente": "Vários", "valor": 1}, {"id": 2, "cliente": "Vários", "valor": 2},
                                       {"id": 3, "cliente": None, "valor": 3}, {"id": 4, "cliente": "Sol Norte", "valor": 4}],
                  zeladoria_contratual=[{"id": 1, "cliente": "VentoSul / Sol Norte", "ufv": "A", "rocagens_ano": 1}])
    r = clientes_mestre.sincronizar(g, MESTRE, HOJE)
    assert r["linhas"] == 0 and g.estado["versao"] == 0
    assert r["sem_registro"] == {"Vários": 2, "VentoSul / Sol Norte": 1}
    assert _clientes(g, "financeiro_parcelas") == ["Vários", "Vários", None, "Sol Norte"]


def test_o_historico_e_a_tabela_sem_cliente_nao_sao_tocados(tmp_path):
    g = _gravador(tmp_path, financeiro_historico=[{"id": 1, "cliente": "Sol Norte Energia", "acao": "criou"}],
                  cotacoes=[{"id": "C1", "usina": "Usina A"}])
    r = clientes_mestre.sincronizar(g, MESTRE, HOJE)
    assert r["linhas"] == 0 and g.estado["abas"]["financeiro_historico"][0]["cliente"] == "Sol Norte Energia"


def test_sem_o_cadastro_lido_nada_muda(tmp_path):
    """O banco fora do ar devolve o cadastro vazio: a volta não pode tomar isso por "nenhum cliente existe"."""
    g = _gravador(tmp_path, zeladoria_contratual=[{"id": 1, "cliente": "Sol Norte Energia", "ufv": "A",
                                                   "rocagens_ano": 4}])
    r = clientes_mestre.sincronizar(g, [], HOJE)
    assert r == {"linhas": 0, "trocas": [], "sem_registro": {}, "sem_cadastro": True}
    assert g.estado["versao"] == 0


def test_o_ensaio_diz_as_trocas_sem_gravar(tmp_path):
    g = _gravador(tmp_path, zeladoria_contratual=[{"id": 1, "cliente": "Sol Norte Energia", "ufv": "A",
                                                   "rocagens_ano": 4}])
    por_aba, trocas, sem = clientes_mestre.trocas(g.estado["abas"], g.estado["tipos"], MESTRE)
    assert trocas == [("zeladoria_contratual", "Sol Norte Energia", "Sol Norte", 1)] and sem == {}
    assert por_aba == {"zeladoria_contratual": [{"id": 1, "cliente": "Sol Norte"}]}
    assert g.estado["abas"]["zeladoria_contratual"][0]["cliente"] == "Sol Norte Energia"


def test_a_volta_do_servidor_le_os_clientes_do_registro_mestre_no_banco(tmp_path, monkeypatch):
    g = _gravador(tmp_path, zeladoria_contratual=[{"id": 1, "cliente": "Sol Norte Energia", "ufv": "A",
                                                   "rocagens_ano": 4}])
    pedidos = []

    def ler(base, sessao, livro, aba=None):
        pedidos.append((base, livro, aba))
        return MESTRE

    monkeypatch.setattr(gravacao.livros, "ler", ler)
    r = gravacao.uma_volta_dos_clientes(g)
    assert pedidos == [("http://pg.falso", "cadastro_nexus", "clientes")]
    assert r["linhas"] == 1 and _clientes(g, "zeladoria_contratual") == ["Sol Norte"]


def test_a_volta_do_servidor_com_o_cadastro_vazio_nao_grava(tmp_path, monkeypatch):
    g = _gravador(tmp_path, zeladoria_contratual=[{"id": 1, "cliente": "Sol Norte Energia", "ufv": "A",
                                                   "rocagens_ano": 4}])
    monkeypatch.setattr(gravacao.livros, "ler", lambda *a, **k: [])
    assert gravacao.uma_volta_dos_clientes(g)["sem_cadastro"] is True
    assert g.estado["versao"] == 0 and _clientes(g, "zeladoria_contratual") == ["Sol Norte Energia"]


def test_a_troca_vai_pela_chave_da_tabela_e_nunca_cria_linha():
    """A tabela com outra chave troca por ela; a que tem o cliente como chave fica de fora (o nome novo seria outra
    linha, e a velha ficaria)."""
    abas = {"por_codigo": [{"codigo": "A1", "cliente": "Sol Norte Energia"}],
            "por_cliente": [{"cliente": "Sol Norte Energia", "regra": "x"}]}
    tipos = {"por_codigo": {"codigo": "text", "cliente": "text"}, "por_cliente": {"cliente": "text", "regra": "text"}}
    por_aba, lista, _sem = clientes_mestre.trocas(abas, tipos, MESTRE, {"por_codigo": "codigo", "por_cliente": "cliente"})
    assert por_aba == {"por_codigo": [{"codigo": "A1", "cliente": "Sol Norte"}]}
    assert lista == [("por_codigo", "Sol Norte Energia", "Sol Norte", 1)]


def test_a_volta_nao_muda_a_quantidade_de_linhas(tmp_path):
    g = _gravador(tmp_path,
                  zeladoria_contratual=[{"id": i, "cliente": "Sol Norte Energia", "ufv": f"U{i}", "rocagens_ano": 1}
                                        for i in range(1, 6)],
                  usinas=[{"id": 1, "usina": "U1", "cliente": "Sol Norte"}])
    antes = {a: len(ls) for a, ls in g.estado["abas"].items() if a != "log"}
    clientes_mestre.sincronizar(g, MESTRE, HOJE)
    assert {a: len(ls) for a, ls in g.estado["abas"].items() if a != "log"} == antes
    assert sorted(l["id"] for l in g.estado["abas"]["zeladoria_contratual"]) == [1, 2, 3, 4, 5]
