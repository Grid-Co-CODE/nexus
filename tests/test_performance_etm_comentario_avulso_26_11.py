"""Performance › ETMs: o comentário avulso da usina, sem OS (Levi, 26/11/2026: "Na parte de ETMs, deve ser possível uma
pessoa adicionar um comentário. Daí tem daquela usina, ele já vai para o usuário e o comentário. Não precisa ser OS alguma,
mas é bom ter esse comentário avulso, certo? Para a gente ter um acompanhamento").

Desde 03/12/2026 (a gaveta do caso de ETM, R6 do plano) a rota do comentário avulso e o "Chat da usina" saíram: o comentário
novo vai para o caso, e os avulsos que já existem entram na linha do tempo do caso pela fonte `avulsos`
(`linha_do_tempo.fontes`). Aqui fica o livro: gravar (`comentarios.comentar`), ler pela chave do nome ou pelo id da usina, e
a fonte com o banco fora. Banco falso; nomes de mentira."""
import hashlib

import pytest

from nexus.performance.etm import comentarios as EC
from nexus.performance.etm import linha_do_tempo as LT
from test_engenharia_acompanhamento import ANA
from test_engenharia_etm import U, banco  # noqa: F401 (a fixture do banco falso)

USINA = {"nome": U, "usina_id": 42, "usina_ligada_por": "OS de ETM da usina"}


@pytest.fixture
def livro(banco):
    EC.limpar()
    yield banco
    EC.limpar()


def test_o_comentario_avulso_grava_com_quem_e_entra_na_fonte_da_linha_do_tempo(livro):
    EC.comentar(USINA, "Estação sem sinal desde ontem; cliente avisado", ANA, True)
    f = LT.fontes({"id": 42, "nomes": [U]}, set())
    assert f["erro_avulsos"] == "" and len(f["avulsos"]) == 1
    a = f["avulsos"][0]
    assert (a["nome"], a["texto"]) == ("Ana Lima", "Estação sem sinal desde ontem; cliente avisado") and a["quando"]
    # no banco (leitura aberta): a usina pela chave e pelo id, quem e o texto só cifrados
    (l,) = livro.linhas(EC.LIVRO, EC.ABA)
    assert l["usina_chave"] == hashlib.sha1(" ".join(U.split()).casefold().encode()).hexdigest()
    assert int(float(l["usina_id"])) == 42 and l["usina_ligada_por"] == "OS de ETM da usina" and l["pessoa_hmac"]
    assert "Ana" not in str(l) and "sem sinal" not in str(l) and "ana.lima" not in str(l)


def test_o_comentario_de_outra_usina_nao_aparece_e_o_id_tambem_liga(livro):
    EC.comentar(USINA, "da Alfa", ANA, True)
    lu = EC.ler(forcar=True)
    assert EC.da_usina(lu["eventos"], "Outra usina")[0] == []
    assert [c["texto"] for c in EC.da_usina(lu["eventos"], "  " + U.upper() + " ")[0]] == ["da Alfa"]   # caixa e espaço não mudam a chave
    # a gaveta do caso procura por todos os nomes da usina no Fracttal e pelo id do cadastro
    assert [c["texto"] for c in EC.da_usina(lu["eventos"], ["Outro nome"], 42)[0]] == ["da Alfa"]
    assert EC.da_usina(lu["eventos"], [], None) == ([], 0)


def test_recusas(livro):
    with pytest.raises(EC.Recusada):
        EC.comentar(USINA, "   ", ANA, True)                                   # sem texto
    with pytest.raises(EC.Recusada):
        EC.comentar(USINA, "x" * (EC.TEXTO_MAX + 1), ANA, True)               # passou do teto
    with pytest.raises(EC.Recusada):
        EC.comentar(dict(USINA, nome=""), "oi", ANA, True)                     # sem a usina
    with pytest.raises(EC.Recusada, match="Performance"):
        EC.comentar(USINA, "oi", ANA, False)                                   # de fora do setor
    assert livro.linhas(EC.LIVRO, EC.ABA) == []


def test_o_banco_fora_tira_so_os_avulsos_da_linha_do_tempo(livro, monkeypatch):
    from nexus.engenharia import os_acompanhamento as O
    monkeypatch.setattr(O, "ler", lambda forcar=False: {"lido_em": "agora", "eventos": []})
    monkeypatch.setattr(EC, "ler", lambda forcar=False: {"eventos": [], "lido_em": None, "erro": "ConnectionError: fora"})
    f = LT.fontes({"id": 42, "nomes": [U]}, {"1"})
    assert f["erro_avulsos"] == "ConnectionError" and f["avulsos"] == []
    assert f["erro_comentarios_os"] == ""                          # os comentários das OS seguem
    assert LT.erros(f)["avulsos"] == "Os comentários avulsos da usina não vieram agora (ConnectionError)."


def test_catalogo_registra_o_livro():
    from nexus.dados import catalogo, explica
    l = catalogo.LIVRO_POR_NOME[EC.LIVRO]
    assert set(l.abas) == {EC.ABA} and set(l.so_cresce) == {EC.ABA} and catalogo.aba_segue_a_regra(EC.ABA)
    f = next(x for x in catalogo.FATOS if x.id == "comentario_etm_usina")
    assert "1 linha = 1 comentário avulso" in f.grao and {"data", "usina", "pessoa"} <= set(f.dims)
    assert 15 <= len(explica.RESUMO["comentario_etm_usina"]) <= 70 and explica.PARA_QUE["comentario_etm_usina"].endswith(".")
