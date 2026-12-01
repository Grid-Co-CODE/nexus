"""As fotos do técnico na tela da contagem (01/12/2026).

O caso: "as fotos que o técnico tira na hora de fazer inventário não estão aparecendo". O App manda as fotos desde 04/11 (cerca
de 150, todas aceitas pelo Nexus: a da peça fora do catálogo, as dos dados dela e a do almoxarifado vazio), mas o Nexus só
as mostrava na Curadoria, e só enquanto a contagem estava aberta: depois de gravada, nenhuma tela mostrava foto nenhuma. Agora
a etapa Contagem de cada contagem tem o cartão "Fotos do técnico", para quem revisa, aberta ou gravada.
"""
from test_pcm_inventario_curadoria import (A, CABO, SID, URL, _contagem, _linha, _no_setor, _pessoa_ms, cur,  # noqa: F401
                                           PECA_DA_LISTA)
from test_campo_visao import _aba, banco  # noqa: F401  (banco é fixture)

from nexus.campo import visao
from nexus.dados import fato_inventario as F
from nexus.pcm.inventario import curadoria as CU

CONTAGEM = "/t/pcm/pecas/inventario/C-1"


def _guardar(cfg, chave):
    from nexus.cadastro.ligacoes import pasta_dados
    destino = pasta_dados(cfg) / "almox_inventario" / "fotos"
    destino.mkdir(parents=True, exist_ok=True)
    (destino / f"{CU.nome_da_foto(chave)}.jpg").write_bytes(b"\xff\xd8\xff jpeg de mentira")
    return CU.nome_da_foto(chave)


def test_a_contagem_mostra_as_fotos_do_tecnico(cur, banco, monkeypatch):  # noqa: F811
    vazio = _linha("L-9", tipo="vazio", contado="", Foto="foto-vazio")
    _aba(banco, A.LIVRO_CONTAGENS, A.ABA_CONTAGENS, _contagem(PECA_DA_LISTA, CABO, vazio))
    visao.limpar()
    F.limpar()
    cabo, prateleira = _guardar(cur.config, "foto-abc"), _guardar(cur.config, "foto-vazio")
    _no_setor(monkeypatch, SID.PCM)
    html = _pessoa_ms(cur).get(CONTAGEM).get_data(as_text=True)
    assert "Fotos do técnico" in html
    assert f"{URL}/foto/{cabo}.jpg" in html and f"{URL}/foto/{prateleira}.jpg" in html
    assert "Fora do catálogo: Cabo azul 6 mm" in html and "Almoxarifado vazio" in html
    assert 'id="cu-caixa"' in html                                   # a caixa de ampliar, a mesma da Curadoria


def test_a_foto_que_nao_chegou_diz_isso(cur, monkeypatch):
    _no_setor(monkeypatch, SID.PCM)
    html = _pessoa_ms(cur).get(CONTAGEM).get_data(as_text=True)
    assert "Fotos do técnico" in html and "ainda não chegou" in html


def test_quem_so_olha_nao_ve_as_fotos(cur, monkeypatch):
    _guardar(cur.config, "foto-abc")
    _no_setor(monkeypatch, SID.ENGENHARIA)
    html = _pessoa_ms(cur).get(CONTAGEM).get_data(as_text=True)
    assert "Fotos do técnico" not in html and "/curadoria/foto/" not in html
