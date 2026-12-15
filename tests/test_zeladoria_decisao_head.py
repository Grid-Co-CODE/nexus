"""A decisão do Head também no servidor (10/12/2026): o clone recusa na tela, mas a gravação é a última palavra.
Só o HEAD muda o `status_head` da cotação, e a rodada tem um "Fornecedor Escolhido" só. Estado montado à mão; nomes e
e-mails fictícios."""
import pytest

from nexus.cadastro.cifra import Cofre, gerar_chave
from nexus.zeladoria import gravacao

HEAD = {"id": "u-head", "email": "head@exemplo.com", "papel": "HEAD", "status": "aprovado"}
ANALISTA = {"id": "u-an", "email": "fulano@exemplo.com", "papel": "Analista", "status": "aprovado"}
ESC, AGU, NAO = "Fornecedor Escolhido", "Aguardando Decisão", "Não Escolhido"


def _cot(id_, periodo, head, **extra):
    return {"id": id_, "fornecedor_id": "F1", "periodo_id": periodo, "usina": "Usina A", "servico": "Roçagem",
            "status_analista": "Aprovado p/ Head Zeladoria", "status_head": head, "valor": 100, "excluido": False,
            **extra}


@pytest.fixture
def g(tmp_path):
    tipos = {"cotacoes": {"id": "text", "fornecedor_id": "text", "periodo_id": "text", "usina": "text",
                          "servico": "text", "status_analista": "text", "status_head": "text", "valor": "numeric",
                          "excluido": "boolean"},
             "log": {"id": "bigint", "em": "date", "quem": "text", "acao": "text", "alvo": "text", "obs": "text"}}
    abas = {"cotacoes": [_cot("C1", "P1", AGU), _cot("C2", "P1", AGU), _cot("C3", None, ESC),
                         _cot("C4", None, AGU), _cot("C5", "P9", ESC), _cot("C6", "P9", ESC),
                         _cot("C7", "P2", ESC, excluido=True), _cot("C8", "P2", AGU)],
            "log": []}
    g = gravacao.Gravador(base="http://pg.falso", token="t", sessao=None, cofre=Cofre(gerar_chave()),
                          diario=tmp_path / "diario.jsonl")
    g.carregar({"abas": abas, "tipos": tipos, "chaves": {a: "id" for a in abas}, "versao": 0, "versoes": {}})
    return g


def _head(g, id_):
    return next(c for c in g.estado["abas"]["cotacoes"] if c["id"] == id_)["status_head"]


def _por(linhas):
    return [{"op": "upsert", "view": "rf_cotacoes", "linhas": linhas}]


def test_so_o_head_muda_a_decisao(g):
    for novo in (ESC, NAO):
        with pytest.raises(gravacao.Recusa, match="só o HEAD"):
            g.aplicar(_por([{"id": "C1", "status_head": novo}]), ANALISTA, 0)
    with pytest.raises(gravacao.Recusa, match="só o HEAD"):
        g.aplicar(_por([{"id": "C3", "status_head": AGU}]), ANALISTA, 0)      # nem desfazer
    g.aplicar(_por([{"id": "C3", "valor": 120}]), ANALISTA, 0)                # o resto da linha segue livre
    g.aplicar(_por([{"id": "C9", "fornecedor_id": "F1", "periodo_id": "P1", "status_head": AGU}]), ANALISTA, 0)
    with pytest.raises(gravacao.Recusa, match="só o HEAD"):
        g.aplicar(_por([{"id": "C10", "fornecedor_id": "F1", "periodo_id": "P3", "status_head": ESC}]), ANALISTA, 0)
    g.aplicar(_por([{"id": "C1", "status_head": ESC}, {"id": "C2", "status_head": NAO}]), HEAD, 0)
    assert (_head(g, "C1"), _head(g, "C2")) == (ESC, NAO)


def test_a_rodada_tem_um_escolhido_so(g):
    with pytest.raises(gravacao.Recusa, match="já tem um fornecedor escolhido"):
        g.aplicar(_por([{"id": "C1", "status_head": ESC}, {"id": "C2", "status_head": ESC}]), HEAD, 0)
    with pytest.raises(gravacao.Recusa, match="já tem um fornecedor escolhido"):        # sem rodada: usina e serviço
        g.aplicar(_por([{"id": "C4", "status_head": ESC}]), HEAD, 0)
    with pytest.raises(gravacao.Recusa, match="já tem um fornecedor escolhido"):        # mudar de rodada também
        g.aplicar(_por([{"id": "C3", "periodo_id": "P9"}]), HEAD, 0)
    g.aplicar(_por([{"id": "C8", "status_head": ESC}]), HEAD, 0)              # o excluído não conta
    g.aplicar(_por([{"id": "C5", "valor": 90}]), HEAD, 0)                     # a rodada antiga com dois não trava
    assert _head(g, "C8") == ESC and _head(g, "C4") == AGU
