"""O Nº de série do almoxarifado (21/12/2026, PCM → Almoxarifado → Estoque → Nº de série, `/t/pcm/pecas/serie`).

O pedido do PCM: os números de série que o técnico manda pelo App de Campo (v428 em diante, inversor, NCU, RSU e TCU contados
por unidade) caem num lugar só, em vez de ficarem escondidos dentro de cada contagem. Uma linha por unidade (série + peça), na
contagem mais nova que a viu, e três alertas: em dois lugares, mudou de almoxarifado e em peças diferentes. Só leitura.
Dado de mentira: séries, códigos, usinas e almoxarifados inventados, sem nome de gente.
"""
import re

from test_campo_visao import banco  # noqa: F401  (banco é fixture)
from test_pcm_inventario_leitura import _iso, _linha, _publicar, inv  # noqa: F401  (inv é fixture)
from test_pcm_inventario_telas import _pcm
from test_setor_telas import ANA, _como, setores  # noqa: F401  (setores é fixture)

from nexus.campo import visao
from nexus.dados import almoxarifado as A
from nexus.dados import fato_inventario as F
from nexus.pcm.inventario import leitura as L
from nexus.pcm.inventario import series as S

URL = "/t/pcm/pecas/serie"


# ── a conta, pura ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _l(id_linha, serie, codigo="SP-INV-1", tipo="item", id_item="21", **mais):
    l = dict.fromkeys(A.COLUNAS_CONTAGENS, "")
    l.update({"Tipo": tipo, "ID do item": id_item, "Código": codigo, "Contado": "1", "ID da linha": id_linha,
              "Número de série": serie})
    l.update(mais)
    return l


def _c(cid, almox, dia, *linhas, estado="nova"):
    return {"contagem_id": cid, "id_almox": almox, "almox": f"Almoxarifado {almox}", "usina": f"Usina {almox}",
            "contada_em": f"2026-12-{dia:02d}T12:00:00Z", "enviada_em": f"2026-12-{dia:02d}T13:00:00Z", "estado": estado,
            "linhas": [dict(l, **{"ID da contagem": cid}) for l in linhas]}


ITENS = {"21": {"codigo": "SP-INV-1", "nome": "Inversor de teste", "unidade": "unidade"},
         "22": {"codigo": "SP-TCU-1", "nome": "TCU de teste", "unidade": "unidade"},
         "33": {"codigo": "SP-INV-1-AV", "nome": "[AVARIADO] Inversor de teste", "unidade": "unidade"}}


def _por_serie(us):
    return {u["serie"]: u for u in us}


def test_a_mesma_serie_em_varias_contagens_e_uma_unidade():
    """A série normalizada (espaço nas pontas, caixa) une as vistas; vale a contagem mais nova, com a primeira e a última data."""
    us = S.unidades([_c("C-2", "10", 18, _l("a", "sn-teste-001 ")), _c("C-1", "10", 10, _l("a", " SN-TESTE-001"))], ITENS)
    (u,) = us
    assert u["serie"] == "SN-TESTE-001" and u["codigo"] == "SP-INV-1" and u["nome"] == "Inversor de teste"
    assert u["contagem_id"] == "C-2" and u["n_contagens"] == 2
    assert u["primeira"] == "10/12/2026" and u["ultima"] == "18/12/2026"
    assert u["situacao"] == "boa" and u["alertas"] == []


def test_o_reenvio_e_a_serie_repetida_na_mesma_contagem_contam_uma_vez():
    c = _c("C-1", "10", 10, _l("a", "SN-1"), _l("a", "SN-1"), _l("b", "SN-1"))
    (u,) = S.unidades([c], ITENS)
    assert u["n_contagens"] == 1


def test_o_na_o_vazio_e_a_cancelada_ficam_de_fora():
    us = S.unidades([_c("C-1", "10", 10, _l("a", "n/a"), _l("b", "N/A"), _l("c", ""), _l("d", "None"), _l("e", "SN-OK")),
                     _c("C-0", "10", 12, _l("a", "SN-CANCELADA"), estado="cancelada")], ITENS)
    assert [u["serie"] for u in us] == ["SN-OK"]


def test_a_avariada_conta_pela_peca_boa():
    """A unidade que quebrou é a mesma unidade: levada ao -AV, ela segue na peça boa (e não "muda de peça")."""
    from nexus.pcm.inventario import avariados as AV
    av = AV.resolver([_l("a", "SN-1", tipo="avariado")], ITENS)
    assert av[0]["ID do item"] == "33"
    us = S.unidades([_c("C-1", "10", 10, _l("a", "SN-1")), _c("C-2", "10", 15, *av)], ITENS)
    (u,) = us
    assert u["codigo"] == "SP-INV-1" and u["situacao"] == "avariada" and u["alertas"] == []
    # a avariada sem o -AV no catálogo também
    (u,) = S.unidades([_c("C-3", "10", 10, _l("a", "SN-9", tipo="avariado", id_item="22", codigo="SP-TCU-1"))], ITENS)
    assert u["codigo"] == "SP-TCU-1" and u["situacao"] == "avariada"


def test_fora_do_catalogo_entra_na_curadoria():
    (u,) = S.unidades([_c("C-1", "10", 10, _l("a", "SN-X", tipo="fora_do_catalogo", id_item="", codigo="",
                                               **{"Descrição": "Placa sem etiqueta"}))], ITENS)
    assert u["situacao"] == "curadoria" and u["codigo"] == "" and u["nome"] == "Placa sem etiqueta"


def test_em_dois_lugares():
    """A última contagem de cada almoxarifado que contou a peça traz a série: a unidade aparece nos dois."""
    us = S.unidades([_c("C-1", "10", 10, _l("a", "SN-1")), _c("C-2", "20", 15, _l("a", "SN-1"))], ITENS)
    (u,) = us
    assert u["almox"] == "Almoxarifado 20"
    assert [a["tipo"] for a in u["alertas"]] == ["dois_lugares"] and "Almoxarifado 10" in u["alertas"][0]["det"]
    assert u["alertas"][0]["selo"] == "critico"


def test_mudou_de_almoxarifado():
    """O almoxarifado 10 contou a peça de novo sem a série: ela saiu de lá, e a linha diz de onde veio."""
    us = S.unidades([_c("C-1", "10", 10, _l("a", "SN-1")), _c("C-2", "20", 15, _l("a", "SN-1")),
                     _c("C-3", "10", 16, _l("a", "SN-2"))], ITENS)
    u = _por_serie(us)["SN-1"]
    assert u["almox"] == "Almoxarifado 20"
    assert [a["tipo"] for a in u["alertas"]] == ["mudou"] and u["alertas"][0]["det"] == "veio de Almoxarifado 10"
    assert _por_serie(us)["SN-2"]["alertas"] == []


def test_a_recontagem_de_outra_peca_nao_diz_que_a_unidade_saiu():
    """A contagem mais nova do 10 só contou a TCU: a do inversor segue sendo a de antes, e a unidade continua lá."""
    us = S.unidades([_c("C-1", "10", 10, _l("a", "SN-1")), _c("C-2", "20", 15, _l("a", "SN-1")),
                     _c("C-3", "10", 16, _l("t", "", id_item="22", codigo="SP-TCU-1", Contado="3"))], ITENS)
    assert [a["tipo"] for a in _por_serie(us)["SN-1"]["alertas"]] == ["dois_lugares"]


def test_em_pecas_diferentes():
    us = S.unidades([_c("C-1", "10", 10, _l("a", "SN-1"), _l("b", "SN-1", id_item="22", codigo="SP-TCU-1"))], ITENS)
    assert len(us) == 2
    for u in us:
        assert [a["tipo"] for a in u["alertas"]] == ["pecas_diferentes"]
    assert {u["alertas"][0]["det"] for u in us} == {"também como SP-INV-1", "também como SP-TCU-1"}


def test_os_kpis():
    from nexus.pcm.inventario import avariados as AV
    us = S.unidades([_c("C-1", "10", 10, _l("a", "SN-1"), _l("b", "SN-2", id_item="22", codigo="SP-TCU-1")),
                     _c("C-2", "20", 12, _l("a", "SN-1"), *AV.resolver([_l("c", "SN-3", tipo="avariado")], ITENS)),
                     _c("C-3", "30", 13, _l("x", "SN-4", tipo="fora_do_catalogo", id_item="", codigo="",
                                            **{"Descrição": "Peça a ver"}))], ITENS)
    assert S.kpis(us) == {"unidades": 4, "pecas": 2, "almoxarifados": 3, "avariadas": 1, "curadoria": 1, "atencao": 1}


# ── a tela ───────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_tela_mostra_a_serie_para_o_pcm(app, inv, monkeypatch):
    _publicar(inv, _linha("C-1", "L1", "501", "1", **{"Número de série": "SN-TESTE-001"}),
              _linha("C-1", "L2", "502", "4"))
    html = _pcm(app, monkeypatch).get(URL).get_data(as_text=True)
    assert "SN-TESTE-001" in html and "SP-501" in html and "/t/pcm/pecas/inventario/C-1" in html
    assert "Pedem atenção" in html and re.search(r'Unidades \(<span data-fl-conta="[^"]+">1</span>\)', html)
    assert "gc-explica" in html                                           # o "!" amarelo
    assert "Nenhuma unidade com número de série chegou ainda" not in html


def test_o_filtro_atencao_no_endereco(app, inv, monkeypatch):
    _publicar(inv, _linha("C-1", "L1", "501", "1", **{"Número de série": "SN-OK-1"}),
              _linha("C-2", "L1", "501", "1", almox="20", **{"Número de série": "SN-DOIS-1"}),
              _linha("C-3", "L1", "501", "1", almox="30", **{"Número de série": "SN-DOIS-1"}))
    html = _pcm(app, monkeypatch).get(URL + "?filtro=atencao").get_data(as_text=True)
    trs = re.findall(r"<tr data-fl-linha[^>]*>.*?</tr>", html, re.S)
    escondida = re.compile(r"<tr[^>]* hidden>")
    (ok,) = [t for t in trs if "SN-OK-1" in t]
    (dois,) = [t for t in trs if "SN-DOIS-1" in t]
    assert escondida.match(ok) and not escondida.match(dois)
    assert 'data-f-filtro="atencao"' in dois and "Em dois lugares" in dois


def test_o_estado_vazio(app, inv, monkeypatch):
    _publicar(inv, _linha("C-1", "L1", "501", "3"))
    html = _pcm(app, monkeypatch).get(URL).get_data(as_text=True)
    assert "Nenhuma unidade com número de série chegou ainda" in html and "peças Rank A" in html


def test_a_leitura_recusada_vira_frase(app, inv, monkeypatch):
    def recusa(cfg, **kw):
        raise F.Recusada("Não consegui ler as contagens do App: tente de novo em instantes.")
    monkeypatch.setattr(L, "ler", recusa)
    visao.limpar()
    r = _pcm(app, monkeypatch).get(URL)
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "Não consegui ler as contagens do App" in html
    assert "Nenhuma unidade com número de série chegou ainda" not in html


def test_quem_nao_e_do_almoxarifado_nao_abre(app, inv, setores):  # noqa: F811
    _publicar(inv, _linha("C-1", "L1", "501", "1", **{"Número de série": "SN-TESTE-001"}))
    assert _como(app, ANA).get(URL).status_code == 403                       # a Ana é da Performance
    assert app.test_client().get(URL).status_code in (302, 303, 401)          # sem login, manda entrar


def test_a_peca_da_curadoria_vai_curta_e_o_filtro_dela_existe(app, inv, monkeypatch):
    """O caso de 21/12/2026: as 67 unidades do banco estavam na curadoria, e a "peça" de algumas era um parágrafo do técnico.
    A tela mostra o começo (o texto inteiro no `title`), conta as da curadoria no alto e tem o filtro delas."""
    texto = "Cabo de rede metálico não blindado categoria 6 com quatro pares trançados rígidos e capa externa cinza"
    _publicar(inv, _linha("C-1", "L1", "", "1", tipo="fora_do_catalogo", **{"Número de série": "SN-9", "Descrição": texto}))
    html = _pcm(app, monkeypatch).get(URL).get_data(as_text=True)
    assert f'title="{texto}"' in html and f">{texto}<" not in html and "…" in html
    assert "Na curadoria" in html and 'data-fl-chip="curadoria"' in html and 'data-f-filtro="curadoria"' in html


# ── a revisão de 22/12/2026: a decisão da Curadoria e a série que ganhou peça ───────────────────────────────────────────

def _fora(id_linha, serie):
    return _l(id_linha, serie, codigo="", tipo="fora_do_catalogo", id_item="", **{"Descrição": "Inversor sem etiqueta"})


def test_a_decisao_da_curadoria_vale_na_serie():
    """A peça fora do catálogo decidida pelo PCM passa a ser a peça da decisão; a descartada sai. Sem isso ela ficaria "na
    curadoria" para sempre."""
    c = _c("C-1", "10", 10, _fora("a", "SN-1"), _fora("b", "SN-2"), _fora("c", "SN-3"), _fora("d", "SN-4"))
    dec = {("C-1", "a"): {"decisao": "e_a_peca", "id_item": "21"}, ("C-1", "b"): {"decisao": "descartar"},
           ("C-1", "c"): {"decisao": "cadastrar", "id_item": "900", "codigo_criado": "SP-INV-9"}}
    us = _por_serie(S.unidades([c], ITENS, dec))
    assert set(us) == {"SN-1", "SN-3", "SN-4"}
    assert (us["SN-1"]["codigo"], us["SN-1"]["situacao"]) == ("SP-INV-1", "boa")
    assert (us["SN-3"]["codigo"], us["SN-3"]["situacao"]) == ("SP-INV-9", "boa")      # o cadastro ainda não veio na varredura
    assert us["SN-4"]["situacao"] == "curadoria"


def test_a_serie_sem_peca_que_ganhou_peca_e_uma_unidade_so():
    """Vista fora do catálogo em dezembro e, na contagem seguinte, com a peça: é a mesma unidade. Com duas peças diferentes não se
    sabe qual é, e nada se junta."""
    (u,) = S.unidades([_c("C-1", "10", 10, _fora("a", "SN-1")), _c("C-2", "10", 18, _l("a", "SN-1"))], ITENS)
    assert (u["codigo"], u["situacao"], u["n_contagens"]) == ("SP-INV-1", "boa", 2)
    assert u["primeira"] == "10/12/2026" and u["alertas"] == []
    us = S.unidades([_c("C-1", "10", 10, _fora("a", "SN-1")), _c("C-2", "10", 18, _l("a", "SN-1")),
                     _c("C-3", "10", 19, _l("a", "SN-1", codigo="SP-TCU-1", id_item="22"))], ITENS)
    assert len(us) == 3


def test_a_barra_de_cliente_e_usina_no_numero_de_serie(app, inv, monkeypatch):
    """A mesma barra das outras partes: a página aberta com `?usina=` já chega com as outras escondidas."""
    _publicar(inv, _linha("C-1", "L1", "501", "1", **{"Número de série": "SN-TESTE-A"}))
    c = _pcm(app, monkeypatch)
    for usina, some in (("Altair", False), ("Outra usina", True)):
        html = c.get(URL, query_string={"usina": usina}).get_data(as_text=True)
        (tr,) = re.findall(r"<tr data-fl-linha[^>]*>", html)
        assert tr.endswith(" hidden>") == some, usina
        assert f'<option value="{usina}" data-rotulo="{usina}" selected>' in html


# ── a unidade sem número legível (App v432, 25/12/2026) ─────────────────────────────────────────────────────────────────
def _sem(id_linha, codigo="SP-INV-1", id_item="21", tipo="item"):
    return _l(id_linha, "n/a", codigo, tipo, id_item, **{"Fotos dos dados": f"serie:inv{id_linha}"})


def test_a_unidade_sem_numero_vale_a_ultima_contagem_da_peca_em_cada_almoxarifado():
    """Sem o número não há como saber se é a mesma unidade: só vale a última contagem que contou a peça em cada almoxarifado (a
    de antes já foi contada de novo). O reenvio não dobra; a contagem de outra peça não apaga."""
    cs = [_c("C-1", "10", 10, _sem("a"), _sem("b")), _c("C-2", "10", 15, _sem("c"), _sem("c"), _l("d", "SN-1")),
          _c("C-3", "10", 18, _l("e", "SN-9", "SP-TCU-1", id_item="22")), _c("C-4", "11", 12, _sem("f"))]
    us = S.sem_numero(cs, ITENS)
    assert [(u["contagem_id"], u["codigo"], u["id_almox"]) for u in us] == [("C-2", "SP-INV-1", "10"), ("C-4", "SP-INV-1", "11")]
    assert all(u["serie"] == "" and u["situacao"] == "boa" and u["alertas"] == [] for u in us)


def test_o_nao_tem_da_curadoria_e_a_cancelada_nao_sao_unidade_sem_numero():
    """Na peça fora do catálogo o "n/a" quer dizer "a peça não tem número"; não é uma plaqueta que faltou ler."""
    cs = [_c("C-1", "10", 10, _l("a", "n/a", "", "fora_do_catalogo", "", **{"Descrição": "Motor", "Fotos dos dados": ""})),
          _c("C-2", "10", 12, _sem("b"), estado="cancelada"), _c("C-3", "10", 13, _l("c", ""))]
    assert S.sem_numero(cs, ITENS) == []


def test_a_tela_mostra_a_unidade_sem_numero(app, inv, monkeypatch):
    _publicar(inv, _linha("C-1", "L1", "501", "1", **{"Número de série": "n/a"}),
              _linha("C-1", "L2", "501", "1", **{"Número de série": "SN-1"}))
    html = _pcm(app, monkeypatch).get(URL + "?filtro=sem_numero").get_data(as_text=True)
    trs = re.findall(r"<tr data-fl-linha[^>]*>.*?</tr>", html, re.S)
    (sem,) = [t for t in trs if "Sem número legível" in t]
    (com,) = [t for t in trs if "SN-1" in t]
    assert 'data-f-filtro="sem_numero"' in sem and " hidden>" not in sem.split("\n")[0] and " hidden>" in com.split("\n")[0]
    assert "Sem número" in html and "SP-501" in sem
