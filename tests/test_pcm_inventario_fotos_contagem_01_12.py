"""As fotos do técnico na tela da contagem (01/12/2026).

O caso: "as fotos que o técnico tira na hora de fazer inventário não estão aparecendo". O App manda as fotos desde 04/11 (cerca
de 150, todas aceitas pelo Nexus: a da peça fora do catálogo, as dos dados dela e a do almoxarifado vazio), mas o Nexus só
as mostrava na Curadoria, e só enquanto a contagem estava aberta: depois de gravada, nenhuma tela mostrava foto nenhuma. Agora
a etapa Contagem mostra as fotos para quem revisa, com a contagem aberta ou gravada: desde 25/12/2026 cada uma na linha da
peça dela ("quando vai para a contagem, não tem a foto do item"), e num cartão à parte as que não são de peça nenhuma.
"""
import re
import threading
import time
from pathlib import Path

from test_pcm_inventario_curadoria import (A, CABO, SID, URL, _contagem, _linha, _no_setor, _pessoa_ms, cur,  # noqa: F401
                                           PECA_DA_LISTA)
from test_campo_visao import _aba, banco  # noqa: F401  (banco é fixture)

from nexus.campo import visao
from nexus.dados import fato_inventario as F
from nexus.pcm.inventario import avariados, leitura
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
    assert "<th>Fotos</th>" in html and "Outras fotos do técnico (1)" in html      # a do almoxarifado vazio não é de peça
    (linha,) = [t for t in re.findall(r"<tr[^>]*data-cu-grupo.*?</tr>", html, re.S) if "Cabo azul 6 mm" in t]
    assert f"/foto/{cabo}.jpg" in linha and f"/foto/{prateleira}.jpg" not in linha
    assert f"{URL}/foto/{cabo}.jpg" in html and f"{URL}/foto/{prateleira}.jpg" in html
    assert "Fora do catálogo: Cabo azul 6 mm" in html and "Almoxarifado vazio" in html
    assert 'id="cu-caixa"' in html                                   # a caixa de ampliar, a mesma da Curadoria


def test_a_foto_que_nao_chegou_diz_isso(cur, monkeypatch):
    _no_setor(monkeypatch, SID.PCM)
    html = _pessoa_ms(cur).get(CONTAGEM).get_data(as_text=True)
    assert "<th>Fotos</th>" in html and "foto ainda não chegou" in html and "Outras fotos" not in html


def test_quem_so_olha_nao_ve_as_fotos(cur, monkeypatch):
    _guardar(cur.config, "foto-abc")
    _no_setor(monkeypatch, SID.ENGENHARIA)
    html = _pessoa_ms(cur).get(CONTAGEM).get_data(as_text=True)
    assert "<th>Fotos</th>" not in html and "Outras fotos" not in html and "/curadoria/foto/" not in html


def test_a_foto_vai_para_a_peca_da_linha():
    """A decisão do PCM manda (o achado que é a peça 21), depois a pendência, depois a peça que a linha diz; a descartada sobra.
    O `?linha=` do Abrir marca a peça, mesmo sem foto."""
    itens = [{"id_item": "21", "nome": "", "pendentes": []}, {"id_item": "", "pendentes": ["b"]}, {"id_item": "30", "pendentes": []}]
    linhas = [{"ID da linha": "a", "ID do item": "", "Descrição": "Medidor", "Modelo": "n/a"}, {"ID da linha": "b", "ID do item": ""}, {"ID da linha": "c", "ID do item": "21"},
              {"ID da linha": "d", "ID do item": ""}, {"ID da linha": "e", "ID do item": "30", "Código": "SP-9", "_codigo_av": "SP-9-AV"}]
    dec = {"a": {"decisao": "cadastrar", "id_item": "21"}, "d": {"decisao": "descartar", "id_item": ""}}
    g = [{"titulo": t.upper(), "linha": t, "fotos": [{"rotulo": "Peça", "tem": True}]} for t in "abcd"]
    sobra = CU.fotos_nas_pecas(itens, linhas, dec, g, "e")
    assert [[f["legenda"] for f in x["fotos"]] for x in itens] == [["Peça · A", "Peça · C"], ["Peça · B"], []]
    assert itens[0]["nome"] == "Medidor" and itens[2]["nome"] == "SP-9-AV"   # sem nome no catálogo, o que o técnico escreveu
    assert [x["titulo"] for x in sobra] == ["D"] and [bool(x.get("alvo")) for x in itens] == [False, False, True]


def test_o_abrir_marca_a_peca_de_onde_veio(cur, monkeypatch):
    _no_setor(monkeypatch, SID.PCM)
    c = _pessoa_ms(cur)
    assert "inv-alvo" not in re.sub(r"<script>.*?</script>", "", c.get(CONTAGEM).get_data(as_text=True), flags=re.S)
    html = c.get(CONTAGEM, query_string={"linha": A._id(CABO["ID da linha"])}).get_data(as_text=True)
    (linha,) = re.findall(r'<tr[^>]*inv-alvo.*?</tr>', html, re.S)
    assert "Cabo azul 6 mm" in linha


# ── a caixa que amplia, com o zoom (25/12/2026) ─────────────────────────────────────────────────────────────────────────
def test_a_caixa_da_foto_tem_o_zoom_nas_tres_telas():
    """Uma caixa só (pcm/_foto_caixa.html) para a Curadoria, a contagem e o Nº de série, com o zoom do anexo do OS Creator."""
    raiz = Path(__file__).resolve().parents[1] / "nexus"
    for tela in ("curadoria", "contagem", "series"):
        t = (raiz / f"templates/pcm/inventario_{tela}.html").read_text("utf-8")
        assert t.count('{% include "pcm/_foto_caixa.html" %}') == 1 and "<dialog class=\"cu-caixa\"" not in t, tela
    caixa = (raiz / "templates/pcm/_foto_caixa.html").read_text("utf-8")
    for pedaco in ('data-z="menos"', 'data-z="ajustar"', 'data-z="mais"', "cu-caixa-palco"):
        assert pedaco in caixa, pedaco
    assert caixa.index("filename='foto-zoom.js'") < caixa.index("filename='pcm-fotos.js'")
    js = (raiz / "static/pcm-fotos.js").read_text("utf-8")
    for pedaco in ("FotoZoom.ligar(", "zoom.tecla(ev.key)", "zoom.voltar();", "zoom.arrastou()"):
        assert pedaco in js, pedaco
    css = (raiz / "static/pcm.css").read_text("utf-8")
    assert "touch-action:none" in re.search(r"\.cu-caixa-palco\{([^}]*)\}", css).group(1)


# ── o Abrir que demorava (25/12/2026) ───────────────────────────────────────────────────────────────────────────────────
def test_o_indice_do_catalogo_se_monta_uma_vez_por_leitura(cur, monkeypatch):
    """Era montado para cada contagem (890 peças × 126 contagens), a maior parte do tempo de abrir uma."""
    vezes, de_verdade = [], avariados._por_codigo
    monkeypatch.setattr(avariados, "_por_codigo", lambda i: vezes.append(1) or de_verdade(i))
    with cur.app_context():
        assert leitura.ler(cur.config)["contagens"]
    assert len(vezes) == 1


def test_a_contagem_abre_com_a_copia_vencida_e_renova_por_tras(cur, monkeypatch):
    """Passados os 2 min, quem abria a contagem esperava o banco reler o livro. A cópia vale na hora e se renova por trás; a
    velha demais, e quem não está na tela da contagem, leem na frente."""
    with cur.app_context():
        F.ler(cur.config, forcar=True)
        lidas, de_verdade, soltar = [], F._ler_cru, threading.Event()

        def crua(cfg):
            lidas.append(threading.current_thread().name)
            if lidas[-1] == "nexus-inventario-renovar":
                soltar.wait(10)
            return de_verdade(cfg)
        monkeypatch.setattr(F, "_ler_cru", crua)
        agora = F._relogio()
        monkeypatch.setattr(F, "_relogio", lambda: agora + F.TTL_S + 1)
        with F.copia_pronta():
            F.ler(cur.config)
            F.ler(cur.config)                       # a renovação em curso não se repete
        for _ in range(200):
            if lidas:
                break
            time.sleep(0.01)
        assert lidas == ["nexus-inventario-renovar"]
        soltar.set()
        for _ in range(500):
            if not F._RENOVANDO:
                break
            time.sleep(0.01)
        assert not F._RENOVANDO
        monkeypatch.setattr(F, "_relogio", lambda: agora + 2 * F.PRONTA_S)
        lidas.clear()
        with F.copia_pronta():
            F.ler(cur.config)
        assert lidas == [threading.current_thread().name]
        monkeypatch.setattr(F, "_relogio", lambda: agora + 2 * F.PRONTA_S + F.TTL_S + 1)
        F.ler(cur.config)
        assert lidas == [threading.current_thread().name] * 2
