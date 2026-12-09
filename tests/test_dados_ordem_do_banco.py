"""A ordem das linhas que já estão no banco (09/12/2026).

A API compara cada linha pela posição (provado pela medição de 09/12: a chave mudou em toda versão do `fato_fechamento`,
do `fato_tarefa_os` e do `fato_normalizacao`). A linha que continua fica na posição dela; a nova ocupa o buraco de uma
que saiu ou vai para o fim. Banco falso (tests/pg_falso.py)."""
from pg_falso import ApiPGFalsa

from nexus.dados import livros

B = "http://pg.falso"
LIVRO, ABA = "nexus_cos_normalizacoes", "fato_normalizacao"      # chave no catálogo: registro


def _k(l):
    return (livros._valor(l[0]),)


def _ordem(chaves):
    return [(livros._valor(c),) for c in chaves]


def test_a_nova_vai_para_o_fim_e_as_outras_nao_andam():
    linhas = [["n0"], ["a"], ["b"], ["c"]]                 # a nova veio na frente (a ordem pelo dia)
    assert livros.na_ordem_do_banco(linhas, _ordem("abc"), _k) == [["a"], ["b"], ["c"], ["n0"]]


def test_a_nova_ocupa_o_buraco_da_que_saiu():
    assert livros.na_ordem_do_banco([["a"], ["n"], ["c"], ["d"]], _ordem("abcd"), _k) == [["a"], ["n"], ["c"], ["d"]]


def test_o_buraco_sem_nova_recebe_a_ultima():
    # saiu a "b": só duas posições mudam (a 2ª recebe a "e", a última some), não todas as de baixo
    assert livros.na_ordem_do_banco([["a"], ["c"], ["d"], ["e"]], _ordem("abcde"), _k) == [["a"], ["e"], ["c"], ["d"]]
    # saíram as duas últimas e a do meio
    assert livros.na_ordem_do_banco([["a"], ["c"]], _ordem("abcde"), _k) == [["a"], ["c"]]
    assert livros.na_ordem_do_banco([], _ordem("ab"), _k) == []


def test_chave_repetida_e_numero_lido_como_texto():
    linhas = [[100, 1], [100, 2], [7, 3]]
    assert livros.na_ordem_do_banco(linhas, _ordem(["7", "100.0"]), _k) == [[7, 3], [100, 1], [100, 2]]


def test_as_chaves_vem_do_catalogo_e_da_familia():
    assert livros._chaves_do_catalogo("nexus_fatos")["fato_fechamento"] == ("fechamento_id",)
    assert livros._chaves_do_catalogo("nexus_cos_normalizacoes")["fato_comentario_dia"] == ("usina_codigo", "data_id")
    assert livros._chaves_do_catalogo("nexus_geracao_inversor_2026_11") == {"fato_geracao_inversor_dia": ("geracao_id",)}
    assert livros._chaves_do_catalogo("livro_que_nao_existe") == {}


def _pub(api, regs):
    return livros.publicar(LIVRO, "teste", {ABA: (["registro", "v"], [[r, 1] for r in regs])}, base=B, token="tk",
                           sessao=api)


def test_publicar_guarda_a_posicao_pela_memoria_e_pelo_banco():
    livros.esquecer_gravadas()
    api = ApiPGFalsa()
    regs = [str(i) for i in range(300)]
    _pub(api, regs)
    assert [l["registro"] for l in api.linhas(LIVRO, ABA)] == regs
    # entrou o "novo" na frente e saiu o "5": as outras 298 ficam na mesma posição
    _pub(api, ["novo"] + [r for r in regs if r != "5"])
    banco = [str(l["registro"]) for l in api.linhas(LIVRO, ABA)]
    assert banco[5] == "novo" and banco[:5] == regs[:5] and banco[6:] == regs[6:]
    # o processo reiniciou: a ordem é lida do banco; saiu o "0" e nada entrou: só a 1ª e a última mudam
    livros.esquecer_gravadas()
    antes = banco
    _pub(api, [r for r in antes if r != "0"])
    banco = [str(l["registro"]) for l in api.linhas(LIVRO, ABA)]
    assert banco[0] == antes[-1] and banco[1:] == antes[1:-1]
    livros.esquecer_gravadas()


def test_a_aba_pequena_vai_como_veio():
    livros.esquecer_gravadas()
    api = ApiPGFalsa()
    _pub(api, ["b", "a"])
    _pub(api, ["c", "a", "b"])                                  # pequena (até ABA_PEQUENA): a ordem que veio
    assert [l["registro"] for l in api.linhas(LIVRO, ABA)] == ["c", "a", "b"]
    livros.esquecer_gravadas()
