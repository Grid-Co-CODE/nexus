"""As semanas da programação do PCM, lidas da aba inteira (25/12/2026).

O caso: a leitura vinha do fim para trás e parava na 1ª página sem a semana pedida, contando com as semanas novas juntas
no fim. Desde 09/12/2026 (`livros.na_ordem_do_banco`) a linha nova ocupa o buraco de uma que saiu, e as semanas se
misturam: na cópia de 23/12, a semana de 21/12 estava nas páginas 19, 20, 25 e 26 e saía com 541 das 679 linhas, na
Visão do cliente, no dossiê da usina e em Técnicos por usina."""
import time
from datetime import timedelta

import pytest
from test_campo_pre_leitura_19_10 import _Banco
from test_campo_responsaveis import HOJE, tela  # noqa: F401  (fixture)
from test_campo_visao import _aba, banco  # noqa: F401  (fixture)

from nexus.campo import programacao_semanas as PS
from nexus.campo import responsaveis as R
from nexus.campo import visao
from nexus.dados import livros
from nexus.dados import programacao as PG
from nexus.dados.calendario import data_id

SEG = HOJE - timedelta(days=HOJE.weekday())
CORRENTE, PASSADA, SEGUINTE = data_id(SEG), data_id(SEG - timedelta(days=7)), data_id(SEG + timedelta(days=7))
VELHA = data_id(SEG - timedelta(days=70))


def _misturada():
    """Seis páginas: a semana corrente na 1ª, na 3ª e na última, com páginas inteiras só de semana velha entre elas (o
    formato do banco de 23/12)."""
    def bloco(semana, n, de):
        return [{"programacao_id": f"p{de + i}", "data_id_semana": semana, "usina_id": 1, "pessoa_id_tecnico": 10}
                for i in range(n)]
    linhas = []
    for semana, n in ((CORRENTE, 16), (VELHA, 2100), (CORRENTE, 57), (PASSADA, 40), (VELHA, 2200), (SEGUINTE, 5),
                      (CORRENTE, 65)):
        linhas += bloco(semana, n, len(linhas))
    return linhas


@pytest.fixture
def ctx(tela):  # noqa: F811
    visao.limpar()
    _aba(tela, PG.LIVRO, PG.ABA, _misturada())
    yield tela
    visao.limpar()


def _ids(linhas):
    return sorted(x["programacao_id"] for x in linhas)


def _da_aba(*semanas):
    return _ids(x for x in _misturada() if x["data_id_semana"] in semanas)


def test_semana_espalhada_sai_inteira(ctx):
    assert len(_da_aba(CORRENTE)) == 138
    assert _ids(R._programacao_recente({CORRENTE})) == _da_aba(CORRENTE)
    assert _ids(R._programacao_recente({CORRENTE, SEGUINTE})) == _da_aba(CORRENTE, SEGUINTE)
    assert _ids(R._programacao_recente({PASSADA, CORRENTE})) == _da_aba(PASSADA, CORRENTE)


def test_semana_antiga_tambem_sai_inteira(ctx):
    """A cópia guarda só da semana passada em diante; quem pede uma mais velha recebe a dela, não vazio."""
    R._programacao_recente({CORRENTE})
    assert _ids(R._programacao_recente({VELHA})) == _da_aba(VELHA)


def test_uma_leitura_serve_a_todos_e_a_copia_so_guarda_o_recente(ctx):
    b = _Banco(ctx)
    R._programacao_recente({CORRENTE})
    sid = ctx.abas[(PG.LIVRO, PG.ABA)]["id"]
    paginas = [p for p in b.paginas if p[0] == sid]
    assert sorted(o for _s, o in paginas) == [0, 1000, 2000, 3000, 4000]        # cada página uma vez, todas
    R._programacao_recente({PASSADA, CORRENTE})
    R._programacao_recente({CORRENTE, SEGUINTE})
    assert [p for p in b.paginas if p[0] == sid] == paginas
    guardadas = [v[1] for k, v in visao._LIVROS.items() if k[0] == PG.LIVRO and isinstance(v[1], list)]
    assert [len(g) for g in guardadas] == [16 + 57 + 40 + 5 + 65]                # sem as 4.300 linhas velhas


def test_a_gravacao_nova_aparece_quando_a_copia_vence(ctx, monkeypatch):
    marca = {"v": "2026-12-25T10:00:00"}
    monkeypatch.setattr(visao, "_marca_agora", lambda livro: marca["v"])
    assert len(R._programacao_recente({CORRENTE})) == 138
    _aba(ctx, PG.LIVRO, PG.ABA, _misturada() + [{"programacao_id": "nova", "data_id_semana": CORRENTE}])

    def vencer():
        for k, v in list(visao._LIVROS.items()):
            if k[0] == PG.LIVRO:
                visao._LIVROS[k] = (time.time() - visao.LIVRO_S - 1, v[1])
    vencer()
    b = _Banco(ctx)
    assert len(R._programacao_recente({CORRENTE})) == 138 and not b.paginas      # a marca não andou: vale a cópia
    marca["v"] = "2026-12-25T11:00:00"
    vencer()
    assert len(R._programacao_recente({CORRENTE})) == 139                        # andou: relê


def test_leitura_que_vem_menor_que_a_contagem_nao_passa(ctx):
    """Número pela metade não vai para a tela: a página que veio curta no meio é erro (a tela diz), não semana menor."""
    sid = ctx.abas[(PG.LIVRO, PG.ABA)]["id"]

    def cortar(url, r):
        if url.endswith(f"/api/sheets/{sid}/rows"):
            linhas = r.json()
            r.json = lambda: linhas[:500]
        return r
    _Banco(ctx, cortar)
    with pytest.raises(livros.LeituraIncompleta):
        R._programacao_recente({CORRENTE})
    assert not [k for k, v in visao._LIVROS.items() if k[0] == PG.LIVRO and isinstance(v[1], list)]


def test_a_aba_que_cresceu_depois_da_listagem(ctx):
    """A listagem guardada (60 s) diz menos linhas: segue até a página incompleta."""
    sid = ctx.abas[(PG.LIVRO, PG.ABA)]["id"]
    meta = {(PG.LIVRO, PG.ABA): (sid, 1999)}
    assert _ids(R._programacao_recente({CORRENTE}, meta)) == _da_aba(CORRENTE)


def test_livro_que_nao_existe_e_vazio(tela):  # noqa: F811
    visao.limpar()
    assert PS.das_semanas({CORRENTE}) == []
