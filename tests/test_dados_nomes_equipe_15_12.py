"""Os nomes da equipe com chave própria (15/12/2026, `nexus/dados/nomes_equipe.py`).

O pedido: quem lê o banco por fora (a ferramenta de acompanhamento do PCM) quer o nome ao lado do `pessoa_id` "sem
precisar utilizar a chave geral". Provas: a chave dos nomes abre o nome e só ele (a do cadastro não abre o livro, e a dos
nomes não abre o cadastro); a cifra é presa à linha; o mesmo nome dá a mesma cifra (nada de versão nova na API a cada
hora); a carga não grava sem as duas chaves, com o cadastro vazio nem quando nada mudou; nenhum nome vai em claro.
Nada vai à rede: o banco é dublado. Nomes fictícios."""
import json
from pathlib import Path

import pytest

from nexus.auth import chaves as K
from nexus.cadastro.cifra import CifraErro, Cofre, gerar_chave
from nexus.dados import catalogo, livros
from nexus.dados import nomes_equipe as N

CHAVE_CAD = gerar_chave()
CHAVE_NOMES = gerar_chave()


def _pessoa(pid, segredo, **mais):
    cofre = Cofre(CHAVE_CAD)
    return {"pessoa_id": pid, "cargo": "Técnico", "equipe": "Equipe Teste",
            "sensivel_cifrado": cofre.cifrar(json.dumps(segredo), f"banco/pessoas/{pid}"), **mais}


PESSOAS = [
    _pessoa(1, {"nome": "Fulano de Tal Teste", "nome_padrao": "Fulano Teste", "cpf": "000.000.000-00"}),
    _pessoa(2, {"nome": "Ciclana Exemplo da Silva"}),                      # sem o Nome padrão: calculado
    _pessoa(3, {"nome": "Beltrano Excluido"}, excluido="sim"),
    {"pessoa_id": 4, "sensivel_cifrado": ""},                              # sem a parte cifrada
    {"pessoa_id": 5, "sensivel_cifrado": Cofre(gerar_chave()).cifrar("{}", "banco/pessoas/5")},   # de outra chave
]


def test_a_chave_dos_nomes_abre_o_nome_e_so_ele():
    c = N.cifrar("Fulano Teste", 1, CHAVE_NOMES)
    assert c.startswith("cf1:") and "Fulano" not in c
    assert N.decifrar(c, 1, CHAVE_NOMES) == "Fulano Teste"
    with pytest.raises(CifraErro):
        N.decifrar(c, 2, CHAVE_NOMES)                 # copiada para a linha de outra pessoa, não abre
    with pytest.raises(CifraErro):
        N.decifrar(c, 1, gerar_chave())               # outra chave
    with pytest.raises(CifraErro):
        Cofre(CHAVE_CAD).decifrar(c, N.contexto(1))   # a chave do cadastro não abre o livro dos nomes
    with pytest.raises(CifraErro):                    # e a dos nomes não abre o cadastro
        N.decifrar(PESSOAS[0]["sensivel_cifrado"], 1, CHAVE_NOMES)


def test_o_mesmo_nome_da_a_mesma_cifra_e_outro_nome_outra():
    a = N.cifrar("Fulano Teste", 1, CHAVE_NOMES)
    assert N.cifrar("Fulano Teste", 1, CHAVE_NOMES) == a
    assert N.cifrar("Fulano Teste", 2, CHAVE_NOMES) != a
    assert N.cifrar("Fulano Outro", 1, CHAVE_NOMES) != a


def test_chave_que_nao_tem_32_bytes_e_recusada():
    with pytest.raises(CifraErro):
        N.cifrar("x", 1, "curta")


def test_o_nome_operacional_e_o_nome_padrao_e_so_o_nome_sai_do_cadastro():
    nomes, falhas = N.nomes_do_cadastro(PESSOAS, CHAVE_CAD)
    assert nomes == {1: "Fulano Teste", 2: "Ciclana Silva"}
    assert falhas == 1
    assert N.nome_operacional({"nome": "Fulano"}) == "Fulano"       # uma palavra só: o nome


@pytest.fixture
def banco(monkeypatch):
    """O banco dublado: o cadastro de pessoas e o livro dos nomes; o publicar guarda o que iria."""
    estado = {"pessoas": list(PESSOAS), "livro": [], "gravados": []}

    def ler(base, sessao, livro, aba=None):
        if (livro, aba) == (N.CADASTRO, N.CADASTRO_PESSOAS):
            return list(estado["pessoas"])
        if (livro, aba) == (N.LIVRO, N.ABA):
            return list(estado["livro"])
        raise AssertionError((livro, aba))

    def publicar(livro, nome, tabelas, *, base, token, sessao):
        cab, linhas = tabelas[N.ABA]
        estado["gravados"].append((livro, cab, linhas))
        estado["livro"] = [dict(zip(cab, l)) for l in linhas]
        return {N.ABA: len(linhas)}

    monkeypatch.setattr(livros, "ler", ler)
    monkeypatch.setattr(livros, "publicar", publicar)
    return estado


def _cfg(**mais):
    return {"TESTING": True, "NEXUS_CHAVE_CADASTRO": CHAVE_CAD, "NEXUS_CHAVE_NOMES_EQUIPE": CHAVE_NOMES,
            "GRIDCO_SQL_TOKEN": "token-de-teste", "GRIDCO_DB_API": "http://banco.invalido", **mais}


def test_a_carga_grava_so_o_id_e_o_nome_cifrado_e_nao_regrava_o_que_nao_mudou(banco):
    rel = N.gerar(_cfg(), sessao=object())
    assert rel["pessoas"] == 2 and rel["gravado"] == {N.ABA: 2}
    livro, cab, linhas = banco["gravados"][0]
    assert livro == N.LIVRO and tuple(cab) == N.CAB
    assert [l[0] for l in linhas] == [1, 2]
    texto = json.dumps(linhas)
    for pedaco in ("Fulano", "Ciclana", "Silva", "000.000"):
        assert pedaco not in texto
    assert N.decifrar(linhas[1][1], 2, CHAVE_NOMES) == "Ciclana Silva"

    rel = N.gerar(_cfg(), sessao=object())
    assert rel["pulou"] == "nada mudou" and len(banco["gravados"]) == 1

    banco["pessoas"].append(_pessoa(6, {"nome": "Novo Colega Teste"}))
    rel = N.gerar(_cfg(), sessao=object())
    assert rel["pessoas"] == 3 and len(banco["gravados"]) == 2


@pytest.mark.parametrize("cfg, motivo", [
    ({"NEXUS_CHAVE_NOMES_EQUIPE": ""}, "NEXUS_CHAVE_NOMES_EQUIPE"),
    ({"NEXUS_CHAVE_CADASTRO": ""}, "NEXUS_CHAVE_CADASTRO"),
])
def test_sem_uma_das_chaves_nao_grava(banco, cfg, motivo):
    rel = N.gerar(_cfg(**cfg), sessao=object())
    assert motivo in rel["pulou"] and not banco["gravados"]


def test_cadastro_vazio_ou_que_nao_abre_nao_grava(banco):
    banco["pessoas"] = []
    assert "vazio" in N.gerar(_cfg(), sessao=object())["pulou"]
    banco["pessoas"] = [PESSOAS[4]]
    assert "nenhum nome abriu" in N.gerar(_cfg(), sessao=object())["pulou"]
    assert not banco["gravados"]


def test_o_livro_esta_no_catalogo_e_a_chave_na_tela():
    assert any(l.nome == N.LIVRO and l.abas == (N.ABA,) for l in catalogo.LIVROS)
    item = K.CHAVES[N.CHAVE]
    assert "32 bytes" in item["conferir"](CHAVE_NOMES)
    for ruim in ("curta", "x" * 44, ""):
        with pytest.raises(K.Recusada):
            item["conferir"](ruim)
    raiz = Path(__file__).resolve().parent.parent
    assert f"{N.CHAVE}=" in raiz.joinpath(".env.example").read_text("utf-8")
