"""O "Cadastro errado?" do inventário (03/12/2026; o contrato fechado com o App de Campo, v401).

O caso: o PCM pediu "um espaço para o técnico avisar quando um material já cadastrado precisa de ajuste no nome, no fabricante
ou no modelo". O App manda, na 1ª linha da peça (item, identificar ou avariado), três colunas novas no FIM do livro das
contagens: "Ajuste do cadastro" ("nome:…|fabricante:…|modelo:…", só os marcados), "Foto do ajuste" (a chave da foto, pela mesma
rota das fotos do inventário) e "Observação" (até 300). A observação da contagem inteira vem numa linha a mais, Tipo
"observacao", sem item. O Nexus mostra tudo na contagem e na Curadoria, e a linha "observacao" nunca vira peça (não conta, não
grava). Dado de mentira."""
from test_pcm_inventario_curadoria import (A, CABO, SID, URL, _contagem, _linha, _no_setor, _pessoa_ms, cur,  # noqa: F401
                                           PECA_DA_LISTA)
from test_campo_visao import _aba, banco  # noqa: F401  (banco é fixture)

from nexus.campo import visao
from nexus.dados import fato_inventario as F
from nexus.pcm.inventario import curadoria as CU

CONTAGEM = "/t/pcm/pecas/inventario/C-1"
LISTA = "/t/pcm/pecas/inventario"


def _semear(banco):
    peca = dict(PECA_DA_LISTA, **{"Ajuste do cadastro": "nome:Fusível 10A gG|fabricante:Marca Certa",
                                 "Foto do ajuste": "foto-ajuste", "Observação": "Etiqueta com o nome antigo"})
    obs = _linha("o1", tipo="observacao", contado="", Observação="Prateleira 3 sem identificação")
    _aba(banco, A.LIVRO_CONTAGENS, A.ABA_CONTAGENS, _contagem(peca, CABO, obs))
    visao.limpar()
    F.limpar()


def _guardar(cfg, chave):
    from nexus.cadastro.ligacoes import pasta_dados
    destino = pasta_dados(cfg) / "almox_inventario" / "fotos"
    destino.mkdir(parents=True, exist_ok=True)
    (destino / f"{CU.nome_da_foto(chave)}.jpg").write_bytes(b"\xff\xd8\xff jpeg de mentira")
    return CU.nome_da_foto(chave)


def test_o_contrato_ganha_as_tres_colunas_no_fim():
    assert A.COLUNAS_CONTAGENS[-3:] == ("Ajuste do cadastro", "Foto do ajuste", "Observação")
    assert A.COLUNAS_CONTAGENS[18] == "Recontagem de"                 # as de antes não mudam de lugar
    assert A.ajustes_do_cadastro("nome:Fusível 10A|fabricante: Marca  |lixo:x|modelo:") == {
        "nome": "Fusível 10A", "fabricante": "Marca"}
    assert A.ajustes_do_cadastro(None) == {} and A.ajustes_do_cadastro("None") == {}


def test_a_contagem_mostra_o_ajuste_a_observacao_e_a_foto(cur, banco, monkeypatch):  # noqa: F811
    _semear(banco)
    foto = _guardar(cur.config, "foto-ajuste")
    _no_setor(monkeypatch, SID.PCM)
    html = _pessoa_ms(cur).get(CONTAGEM).get_data(as_text=True)
    assert "Prateleira 3 sem identificação" in html                    # a observação da contagem
    assert "cadastro errado: nome → Fusível 10A gG; fabricante → Marca Certa" in html
    assert "Etiqueta com o nome antigo" in html
    assert f"{URL}/foto/{foto}.jpg" in html and "Ajuste do cadastro" in html


def test_a_linha_observacao_nao_e_peca(cur, banco, monkeypatch):  # noqa: F811
    _semear(banco)
    _no_setor(monkeypatch, SID.PCM)
    html = _pessoa_ms(cur).get(LISTA).get_data(as_text=True)
    # as duas peças de verdade (a da lista e o cabo fora do catálogo); a observação não é contada nem em branco
    assert 'Contagens recebidas (<span data-fl-conta="ct-f">1</span>)' in html
    from nexus.pcm.inventario import leitura
    c = next(x for x in leitura.ler(cur.config)["contagens"] if x["contagem_id"] == "C-1")
    sem_obs = [l for l in c["linhas"] if l.get("Tipo") != "observacao"]
    assert leitura._conta_as_linhas(c["linhas"], {}) == leitura._conta_as_linhas(sem_obs, {})
    assert leitura.observacao_da_contagem(c) == "Prateleira 3 sem identificação"


def test_a_curadoria_lista_os_ajustes_pedidos(cur, banco, monkeypatch):  # noqa: F811
    _semear(banco)
    _no_setor(monkeypatch, SID.PCM)
    html = _pessoa_ms(cur).get(URL).get_data(as_text=True)
    assert "Ajustes de cadastro pedidos" in html
    assert "SP-1" in html and "Fusível 10A gG" in html and "Marca Certa" in html
