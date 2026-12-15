"""O De acordo da PT salvo na hora e gravado por trás (15/12/2026). Um supervisor pelo Teams: "a aprovação de APR é muito
lenta, o que fazer pra melhorar?", com o card parado em "Enviando...". Medido no dia: o clique esperava a gravação do
livro inteiro de decisões (6 a 13 s entre a assinatura chegar ao App e a decisão chegar a ele) e a releitura de todas as
PTs (1,2 a 3 s). O que estes testes seguram: o clique não grava o livro nem relê as PTs, e a decisão vai para a fila
(memória e disco); na fila ela já conta como decidida (o primeiro vale) e o card diz "Gravando no banco"; o gravador grava
todas numa publicação só e entrega ao App depois do banco; o banco fora não perde a decisão (fica na fila e grava na
volta); o reinício no meio também não; a gravação que o banco fez e não confirmou não duplica; duas da mesma linha na
fila, vale a primeira; a linha decidida no App entre o clique e a gravação vira um aviso para quem assinou, uma vez. App
falso, banco falso e nomes de mentira."""
import inspect

import pytest

from nexus.campo import decisao_pt as DP
from nexus.campo import visao
from nexus.dados import livros
from test_campo_pt_desenho import FORM, _cliente, _decisoes, pasta  # noqa: F401 (fixture)
from test_campo_pt_assinar import CARD_PT1, com_responsavel  # noqa: F401 (fixture)
from test_campo_pt_entrega import app_campo  # noqa: F401 (fixture)
from test_campo_visao import ASSINATURA_PNG, _aba, _pt, banco  # noqa: F401 (fixture)

DE_ACORDO = dict(FORM, decisao="de_acordo", assinatura_png=ASSINATURA_PNG)


@pytest.fixture
def segurado(monkeypatch):
    """O gravador não roda dentro do POST: fica guardado, e o teste o solta quando quer (a thread do servidor)."""
    guardados = []
    monkeypatch.setattr(DP, "_disparar", lambda app, fn: guardados.append(fn))
    return guardados


def _soltar(guardados):
    while guardados:
        guardados.pop(0)()


def test_o_clique_volta_sem_gravar_o_livro_e_o_gravador_grava_depois(app, com_responsavel, pasta, app_campo, segurado,
                                                                      monkeypatch):
    relidas, original = [], visao.esquecer_pt
    monkeypatch.setattr(visao, "esquecer_pt", lambda: (relidas.append(1), original()))
    antes = com_responsavel.syncs
    c = _cliente(app)
    assert c.post("/os/_nexus/pt/PT-1/decidir", data=DE_ACORDO).status_code == 302
    # o clique: nada publicado, nenhuma releitura das PTs, nada entregue ao App; a decisão na fila e no disco
    assert _decisoes(com_responsavel) == [] and com_responsavel.syncs == antes and relidas == []
    assert app_campo.decisoes == []
    [na] = DP._da_fila(app.config)
    assert (na["pt"], na["codigo_ativo"], na["decisao"], na["_pendente"]) == ("PT-1", "THPN-ALT100-INVR1",
                                                                              "de_acordo", True)
    assert (pasta.parent / "pt_decisoes" / "fila.json").exists()
    # na fila já conta: o card diz "Gravando no banco" sem o formulário, e a 2ª decisão da linha é recusada
    html = c.get(CARD_PT1).get_data(as_text=True)
    assert "Gravando no banco" in html and "/decidir" not in html
    c.post("/os/_nexus/pt/PT-1/decidir", data=dict(FORM, decisao="negada", motivo="Falta o bloqueio"))
    assert "já tem decisão gravada pelo Nexus" in c.get(CARD_PT1).get_data(as_text=True)
    assert len(DP._da_fila(app.config)) == 1
    # o gravador: grava, sai da fila e entrega ao App DEPOIS do banco
    _soltar(segurado)
    assert _decisoes(com_responsavel) == [("PT-1", "de_acordo")] and DP._da_fila(app.config) == []
    # nem o gravador relê as PTs (no ar, 15/12 15:34: a releitura a cada leva deixava o técnico 22 a 26 s esperando)
    assert relidas == []
    [e] = app_campo.decisoes
    assert e["no_banco"] == [("PT-1", "de_acordo")]
    html = c.get(CARD_PT1).get_data(as_text=True)
    assert "Salva no banco" in html and "Gravando no banco" not in html


def test_as_decisoes_na_fila_gravam_numa_publicacao_so(app, com_responsavel, pasta, app_campo, segurado):
    antes = com_responsavel.syncs
    c = _cliente(app)
    c.post("/os/_nexus/pt/PT-1/decidir", data=DE_ACORDO)
    c.post("/os/_nexus/pt/PT-2/decidir", data=dict(DE_ACORDO, volta="/t/campo/pt/PT-2/assinar?ativo=THPN-ALT100-INVR1"))
    assert len(DP._da_fila(app.config)) == 2 and com_responsavel.syncs == antes
    _soltar(segurado)
    assert sorted(_decisoes(com_responsavel)) == [("PT-1", "de_acordo"), ("PT-2", "de_acordo")]
    assert com_responsavel.syncs == antes + 1
    [e] = app_campo.decisoes
    assert sorted(x["pt"] for x in e["corpo"]["linhas"]) == ["PT-1", "PT-2"]


def test_o_banco_fora_nao_perde_a_decisao(app, com_responsavel, pasta, app_campo, monkeypatch):
    original = livros.publicar

    def fora(*a, **k):
        raise ConnectionError("banco fora")
    monkeypatch.setattr(livros, "publicar", fora)
    c = _cliente(app)
    c.post("/os/_nexus/pt/PT-1/decidir", data=DE_ACORDO)
    html = c.get(CARD_PT1).get_data(as_text=True)
    assert "Nada foi salvo" not in html and "Gravando no banco" in html
    assert _decisoes(com_responsavel) == [] and len(DP._da_fila(app.config)) == 1 and app_campo.decisoes == []
    # o banco volta: a próxima página acorda o gravador, que grava e entrega
    monkeypatch.setattr(livros, "publicar", original)
    c.get(CARD_PT1)
    assert _decisoes(com_responsavel) == [("PT-1", "de_acordo")] and DP._da_fila(app.config) == []
    assert len(app_campo.decisoes) == 1


def test_o_reinicio_no_meio_nao_perde_a_decisao(app, com_responsavel, pasta, app_campo, segurado, monkeypatch):
    _cliente(app).post("/os/_nexus/pt/PT-1/decidir", data=DE_ACORDO)
    DP.esquecer_fila()          # o processo parou antes de o gravador rodar: a memória se foi, o disco ficou
    monkeypatch.setattr(DP, "_disparar", lambda app_, fn: fn())
    DP.retomar(app)
    assert _decisoes(com_responsavel) == [("PT-1", "de_acordo")] and DP._da_fila(app.config) == []
    assert len(app_campo.decisoes) == 1
    # e o boot chama o retomar
    from nexus import campo
    assert "decisao_pt.retomar(app)" in inspect.getsource(campo.instalar)


def test_a_gravacao_que_o_banco_fez_e_nao_confirmou_nao_duplica(app, com_responsavel, pasta, app_campo, monkeypatch):
    original = livros.publicar

    def grava_e_cai(*a, **k):
        original(*a, **k)
        raise TimeoutError("o banco gravou e não respondeu")
    monkeypatch.setattr(livros, "publicar", grava_e_cai)
    _cliente(app).post("/os/_nexus/pt/PT-1/decidir", data=DE_ACORDO)
    assert _decisoes(com_responsavel) == [("PT-1", "de_acordo")] and len(DP._da_fila(app.config)) == 1
    monkeypatch.setattr(livros, "publicar", original)
    DP._acordar(app)
    assert _decisoes(com_responsavel) == [("PT-1", "de_acordo")] and DP._da_fila(app.config) == []
    assert len(app_campo.decisoes) == 1


def test_duas_na_fila_para_a_mesma_linha_vale_a_primeira(app, com_responsavel, pasta, app_campo, segurado):
    _cliente(app).post("/os/_nexus/pt/PT-1/decidir", data=DE_ACORDO)
    [a] = DP._da_fila(app.config)
    outra = {c: a.get(c) for c in DP.CAB}
    outra.update(decidida_por_hmac="b" * 24, decidida_em="2099-01-01T00:00:00Z")
    DP._enfileirar(app.config, outra, "PT-1")
    _soltar(segurado)
    [d] = com_responsavel.linhas(DP.LIVRO, DP.ABA)
    assert d["decidida_por_hmac"] == a["decidida_por_hmac"] and DP._da_fila(app.config) == []
    assert [x["quem"] for x in DP._FILA["avisos"]] == ["b" * 24]


def test_a_linha_decidida_no_app_antes_de_gravar_vira_aviso_para_quem_assinou(app, com_responsavel, pasta, app_campo,
                                                                               segurado):
    c = _cliente(app)
    c.post("/os/_nexus/pt/PT-1/decidir", data=DE_ACORDO)
    c.get(CARD_PT1)                                     # o "salvo" da sessão sai aqui
    # o painel do App decidiu a linha entre o clique e a gravação
    _aba(com_responsavel, "pt_app_campo", "PT", [_pt("PT-1", 30, "de_acordo", 1), _pt("PT-2", 1),
                                                 _pt("PT-3", 50, "de_acordo", 49)])
    visao.esquecer_pt()                                 # a cópia de 5 min se renovou antes da gravação
    _soltar(segurado)
    assert _decisoes(com_responsavel) == [] and DP._da_fila(app.config) == [] and app_campo.decisoes == []
    html = c.get(CARD_PT1).get_data(as_text=True)
    assert "A decisão da PT-1 não foi gravada: PT-1 já foi decidida no App (de_acordo)." in html
    assert "não foi gravada" not in c.get(CARD_PT1).get_data(as_text=True)      # uma vez
