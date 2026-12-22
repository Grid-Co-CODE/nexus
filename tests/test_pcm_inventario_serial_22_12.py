"""A peça "Controlado por serial" na Curadoria e na gravação da contagem (22/12/2026). O PCM: "Hoje isso faz falta porque o
Fracttal só deixa ligar o serial em peça que ainda não teve movimento. Como a contagem já lança o saldo, depois não dá mais para
ligar, e eu preciso criar a mesma peça duas vezes."

Provado no Fracttal de verdade (almoxarifado de teste, desfeito): a peça nasce com o controle pelo `item_insert`; o ajuste só com
a quantidade é recusado no fechamento e deixa o almoxarifado INTEIRO no modo 2; com uma série por unidade, fecha. O
`EstoqueFalso` imita isso, e os testes provam que nenhum caminho deixa o almoxarifado travado. Dado de mentira."""
import re

import pytest
from estoque_falso import EstoqueFalso
from test_campo_visao import banco  # noqa: F401  (fixture)
from test_pcm_inventario_curadoria import (PESSOA, URL, _cartao, _falso, _livro, _pessoa_ms, _so, cur)  # noqa: F401
from test_pcm_inventario_curadoria import _linha as _achado
from test_pcm_inventario_estoque import (ALMOX, CRIAR, ITEM, PECA_DE_TESTE, PECAS, SALDOS, UNIDADES, Fracttal, em_paginas,
                                         estoque, ok)
from test_pcm_inventario_gravacao import (_catalogo_sem_avariada_marcada, _continuar, _eventos, _iniciar,  # noqa: F401
                                          grav)
from test_pcm_inventario_leitura import _linha, inv  # noqa: F401  (inv é fixture)
from test_pcm_inventario_gravacao import CONTADA
from test_pcm_publicar import _no_setor

from nexus.cadastro import setor_ids as SID
from nexus.pcm.inventario import contas as C
from nexus.pcm.inventario import curadoria as CU
from nexus.pcm.inventario import estoque as E
from nexus.pcm.inventario import gravacao as G
from nexus.pcm.inventario import leitura as L
from nexus.pcm.inventario.erros import Conflito

SERIE = "Número de série"


# ── o adaptador ──────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_a_peca_nasce_com_o_controle_ligado():
    fr = Fracttal({UNIDADES: ok([{"id": 362334, "description": "UNIDADE"}]), PECAS: em_paginas([]), CRIAR: ok({"id": 53248312})})
    estoque(fr).criar_peca("SP-TST-001", "Peça", serial=True)
    assert fr.pedidos[-1][1]["is_serial_control"] is True and fr.pedidos[-1][1]["is_lot_control"] is False


def test_o_adaptador_fala_das_series_como_a_tela():
    linhas = [{"id": 11, "description": "SN-1", "waiting_delete": False}, {"id": 12, "description": " SN-2 "},
              {"id": 13, "description": "SN-3", "waiting_delete": True}]
    fr = Fracttal({SALDOS: em_paginas([dict(PECA_DE_TESTE, is_serial_control=True)]), E.SERIES: em_paginas(linhas),
                   E.INCLUIR_SERIE: ok({"id": 14}), E.TIRAR_SERIE: ok(None)})
    est = estoque(fr)
    est.ler(ALMOX)
    n = len(fr.pedidos)
    assert est.controle(ALMOX, ITEM) == "serial" and len(fr.pedidos) == n          # da leitura guardada, sem outro pedido
    assert est.series(ALMOX, ITEM) == {"SN-1": "11", "SN-2": "12"}                 # a que espera a saída já não conta
    assert {k: fr.pedidos[-1][1][k] for k in ("id_warehouse", "id_item")} == {"id_warehouse": int(ALMOX), "id_item": int(ITEM)}
    est.incluir_serie(ALMOX, ITEM, " SN-9 ")
    corpo = fr.pedidos[-1][1]
    assert corpo["id"] == corpo["idInternal"] and re.fullmatch(r"[0-9a-f-]{36}", corpo["id"])
    assert (corpo["description"], corpo["id_warehouse"], corpo["id_item"]) == ("SN-9", int(ALMOX), int(ITEM))
    est.tirar_serie("11")
    assert fr.pedidos[-1] == (E.TIRAR_SERIE, {"id": 11})


def test_o_controle_da_linha():
    assert E.controle_da_linha({}) == "" and E.controle_da_linha(None) == ""
    assert E.controle_da_linha({"is_serial_control": True}) == "serial"
    assert E.controle_da_linha({"is_lot_control": True, "is_serial_control": True}) == "lote"


# ── as contas: de que peça é cada série ──────────────────────────────────────────────────────────────────────────────────

def test_series_do_texto():
    assert C.series_do_texto("SN 1\r\n sn-2 ;SN-3,  sn 1") == ["SN 1", "sn-2", "SN-3"]
    assert C.series_do_texto("n/a") == C.series_do_texto("None") == C.series_do_texto(None) == C.series_do_texto(" ") == []


def test_a_serie_segue_a_unidade():
    """Pelo mesmo caminho do contado: a linha da peça, o achado que o PCM decidiu e o genérico confirmado. O descartado, o por
    decidir e a unidade que não foi contada não levam série a lugar nenhum."""
    linhas = [_linha("C-1", "A", "501", "1", **{SERIE: "S1"}), _linha("C-1", "B", "501", "1", **{SERIE: "S2"}),
              _linha("C-1", "C", "", "1", Tipo="fora_do_catalogo", **{SERIE: "S3"}),
              _linha("C-1", "D", "", "2", Tipo="fora_do_catalogo", **{SERIE: "lida"}),
              _linha("C-1", "E", "", "1", Tipo="fora_do_catalogo", **{SERIE: "S6"}),
              _linha("C-1", "F", "9", "1", Tipo="identificar", **{SERIE: "S7"}),
              _linha("C-1", "G", "502", "0", **{SERIE: "S8"}), _linha("C-1", "H", "503", "1", **{SERIE: "n/a"}),
              _linha("C-1", "I", "", "1", Tipo="fora_do_catalogo", **{SERIE: "S9"})]
    cur_ = {"C": {"decisao": "e_a_peca", "id_item": "501"}, "D": {"decisao": "cadastrar", "id_item": "77", "series": ["S4", "S5"]},
            "E": {"decisao": "descartar"}, "F": {"decisao": "confirmar", "id_item": "88"}}
    assert C.series_das_pecas(linhas, cur_) == {"501": ["S1", "S2", "S3"], "77": ["S4", "S5"], "88": ["S7"]}


# ── a gravação ───────────────────────────────────────────────────────────────────────────────────────────────────────────

def _com_serie(series, saldo=None, **kw):
    """A peça 501 de serial no almoxarifado 10, com as `series` e o saldo delas, e a 502 comum."""
    n = len(series) if saldo is None else saldo
    return EstoqueFalso({"10": {"501": n, "502": 5}}, series={"501": {"10": series}}, **kw)


def _unidades(*series, item="501"):
    return [_linha("C-1", f"U{n}", item, "1", contada=CONTADA, **{SERIE: s}) for n, s in enumerate(series, 1)]


COMUM = _linha("C-1", "Z", "502", "7", contada=CONTADA)


def _estado(app):
    return {i: v["estado"] for i, v in G._controle(app.config, "C-1")["itens"].items()}


def _motivo(app):
    return G._controle(app.config, "C-1")["itens"]["501"]["motivo"]


def _fechou(f, series, saldo, comum=7):
    """O almoxarifado normal, as séries e os saldos certos."""
    assert f.modo("10") == 0
    assert sorted(f.series("10", "501")) == sorted(series)
    assert f.ler("10")["501"]["saldo"] == saldo and f.ler("10")["502"]["saldo"] == comum


def test_grava_as_series_com_o_saldo(app, grav):  # noqa: F811
    f = _com_serie(["S1", "S2"])
    _iniciar(grav, f, linhas=[*_unidades("s1", "S3", "S4"), COMUM])
    _fechou(f, ["S1", "S3", "S4"], 3)                       # a S1 ficou como está no Fracttal (a caixa não é outra série)
    assert _estado(app) == {"501": "gravada", "502": "gravada"}
    assert f.chamadas.index("incluir_serie") < f.chamadas.index("tirar_serie")        # põe antes de tirar


def test_zerar_a_peca_de_serial_tira_as_series(app, grav):  # noqa: F811
    f = _com_serie(["S1", "S2"])
    _iniciar(grav, f, linhas=[_linha("C-1", "U1", "501", "0", contada=CONTADA), COMUM])
    _fechou(f, [], 0)


@pytest.mark.parametrize("linhas, tem, n", [
    (_unidades("S3", "", "S4"), 2, 3),                      # uma unidade sem a série
    (_unidades("S3", "s3", "S4"), 2, 3),                    # a mesma plaqueta em duas unidades
    ([_linha("C-1", "U1", "501", "3", contada=CONTADA)], 0, 3),
    ([_linha("C-1", "U1", "501", "1,5", contada=CONTADA, **{SERIE: "S1"})], 1, "1,5")])
def test_sem_uma_serie_por_unidade_e_conflito_e_nao_trava(app, grav, linhas, tem, n):  # noqa: F811
    """O caso que travaria: o Fracttal aceita a quantidade e recusa o fechamento de TODAS as peças do lote."""
    f = _com_serie(["S1", "S2"])
    _iniciar(grav, f, linhas=[*linhas, COMUM])
    _fechou(f, ["S1", "S2"], 2)
    assert _estado(app) == {"501": "conflito", "502": "gravada"}
    assert f"tem {tem} de {n} números de série" in _motivo(app)
    assert [e["id_item"] for e in _eventos(app, "conflito")] == ["501"]


def test_peca_de_lote_e_conflito(app, grav):  # noqa: F811
    f = EstoqueFalso({"10": {"501": 2, "502": 5}}, com_lote=("501",))
    _iniciar(grav, f, {"501": 3, "502": 7})
    assert f.modo("10") == 0 and f.ler("10")["501"]["saldo"] == 2 and f.ler("10")["502"]["saldo"] == 7
    assert _motivo(app) == G.COM_LOTE


def test_a_peca_sem_controle_ignora_a_serie(app, grav):  # noqa: F811
    f = EstoqueFalso({"10": {"501": 2, "502": 5}})
    _iniciar(grav, f, linhas=[*_unidades("S1", "", "S3"), COMUM])
    assert f.ler("10")["501"]["saldo"] == 3 and "series" not in f.chamadas


def test_a_serie_que_e_de_outra_peca_volta_tudo(app, grav):  # noqa: F811
    """O Fracttal recusa a série que já está noutro almoxarifado: as que entraram antes saem, e o resto do lote fecha."""
    f = EstoqueFalso({"10": {"501": 2, "502": 5}, "20": {"501": 1}}, series={"501": {"10": ["S1", "S2"], "20": ["S9"]}})
    _iniciar(grav, f, linhas=[*_unidades("S1", "S3", "S9"), COMUM])
    _fechou(f, ["S1", "S2"], 2)
    assert _estado(app) == {"501": "conflito", "502": "gravada"} and "ITEM_SERIAL_DUPLICATED" in _motivo(app)


@pytest.mark.parametrize("onde", ["incluir_serie", "tirar_serie", "gravar_saldo", "series"])
def test_a_resposta_perdida_no_meio_da_peca_nao_trava(app, grav, onde):  # noqa: F811
    """A conexão cai com as séries e o saldo desencontrados. Antes de fechar, a parada termina a peça (só a diferença); o
    Continuar grava o que faltou."""
    f = _com_serie(["S1", "S2"], perder_resposta={onde})
    _iniciar(grav, f, linhas=[*_unidades("S1", "S3", "S4"), COMUM])
    assert f.modo("10") == 0
    assert sorted(f.series("10", "501")) == ["S1", "S3", "S4"] and f.ler("10")["501"]["saldo"] == 3
    _continuar(grav, f)
    _fechou(f, ["S1", "S3", "S4"], 3)
    assert _estado(app) == {"501": "gravada", "502": "gravada"}


def test_o_login_que_morre_em_cada_ponto_se_retoma(app, grav):  # noqa: F811
    """O login expira na N-ésima chamada, para todo N da gravação: outra sessão continua e termina, sem travar nem duplicar."""
    linhas = [*_unidades("S1", "S3", "S4"), COMUM]
    inteira = _com_serie(["S1", "S2"])
    _iniciar(grav, inteira, linhas=linhas)
    total = inteira.chamadas.index("voltar_ao_normal") + 1
    assert total > 12
    for n in range(1, total + 1):
        G._apagar(G._caminho(app.config, "C-1"))
        app.config["NEXUS_ALMOX_INVENTARIO_ARQUIVO"] += "x"             # um livro novo por volta
        f = _com_serie(["S1", "S2"], expirar_em=n)
        # a aprovação lê o saldo antes; a contagem das chamadas começa na gravação
        _iniciar(grav, f, linhas=linhas, aprovado={"501": {"saldo": 2.0}, "502": {"saldo": 5.0}})
        f._expira_em = None
        _continuar(grav, f)
        _fechou(f, ["S1", "S3", "S4"], 3)
        assert _estado(app) == {"501": "gravada", "502": "gravada"}, n


# ── a Curadoria ──────────────────────────────────────────────────────────────────────────────────────────────────────────

INVERSOR = _achado("L-2", Descrição="Inversor de teste", contado="2", Fabricante="Fabricante X", **{SERIE: "SN-LIDA-1"})


def _cadastrar(cfg, falso, series="SN-1\nSN-2", **mais):
    return CU.decidir(cfg, "C-1", "L-2", "cadastrar", sigla="CAB", nome="Inversor de teste", unidade="UNIDADE", estoque=falso,
                      pessoa=PESSOA, **{"serial": True, "series": series, **mais})


def test_cadastrar_com_serial_cria_e_guarda_as_series(cur):  # noqa: F811
    _so(cur, INVERSOR)
    f = _falso()
    r = _cadastrar(cur.config, f)
    f.ligar(ALMOX, r["id_item"])
    assert f.controle(ALMOX, r["id_item"]) == "serial" and "controlada por serial" in r["texto"]
    assert "SN-1" not in str(_livro(cur.config, L.F.ABA_CURADORIA))                         # só no `dados` cifrado
    assert L.series_digitadas(cur.config, "C-1") == {"L-2": ["SN-1", "SN-2"]}
    p = CU.pendencias(cur.config)[0]
    assert p["decisao"]["serial"] is True
    assert "Fabricante" in p["completar_no_fracttal"] and "SN-LIDA-1" not in p["completar_no_fracttal"]


def test_sem_a_opcao_nada_muda(cur):  # noqa: F811
    _so(cur, INVERSOR)
    f = _falso()
    r = _cadastrar(cur.config, f, serial=False)
    f.ligar(ALMOX, r["id_item"])
    assert f.controle(ALMOX, r["id_item"]) == "" and L.series_digitadas(cur.config, "C-1") == {}
    assert "SN-LIDA-1" in CU.pendencias(cur.config)[0]["completar_no_fracttal"]


@pytest.mark.parametrize("series, frase", [("SN-1", "a contagem tem 2 e vieram 1"), ("SN-1, sn-1", "vieram 1"),
                                           ("", "vieram 0"), (None, "vieram 0"), ("a\nb\nc", "vieram 3"),
                                           ("a\n" + "b" * 81, "passa de 80 letras")])
def test_uma_serie_por_unidade_antes_do_fracttal(cur, series, frase):  # noqa: F811
    _so(cur, INVERSOR)
    f = _falso()
    with pytest.raises(ValueError, match=frase):
        _cadastrar(cur.config, f, series)
    assert "criar_peca" not in f.chamadas


def test_quantidade_quebrada_nao_e_de_serial(cur):  # noqa: F811
    _so(cur, dict(INVERSOR, Contado="1,5"))
    f = _falso()
    with pytest.raises(ValueError, match="unidade inteira"):
        _cadastrar(cur.config, f, "SN-1")
    assert f.chamadas == []


def test_a_reserva_guarda_o_serial(cur):  # noqa: F811
    """O criar perdeu a resposta: a peça existe com o controle, e repetir sem ele registraria um fato falso."""
    _so(cur, INVERSOR)
    f = _falso(perder_resposta={"criar_peca"})
    with pytest.raises(ConnectionError):
        _cadastrar(cur.config, f)
    assert CU.pendencias(cur.config)[0]["reserva"]["serial"] is True
    with pytest.raises(Conflito, match="Controlado por serial"):
        _cadastrar(cur.config, f, serial=False)
    assert _cadastrar(cur.config, f)["criada"] is False
    assert f.chamadas.count("criar_peca") == 1


def test_a_reserva_de_antes_e_de_peca_sem_serial(cur):  # noqa: F811
    CU._conferir_a_reserva({"codigo": "X", "sigla": "CAB", "nome": "a", "unidade": "UNIDADE"}, "CAB", "a", "UNIDADE")
    with pytest.raises(Conflito, match="Controlado por serial"):
        CU._conferir_a_reserva({"codigo": "X", "sigla": "CAB", "nome": "a", "unidade": "UNIDADE"}, "CAB", "a", "UNIDADE",
                               serial=True)


def test_a_tela_traz_a_opcao_com_as_series_lidas(cur, monkeypatch):  # noqa: F811
    _so(cur, INVERSOR, _achado("L-3", Descrição="Sensor de teste", contado="1", **{SERIE: "n/a"}))
    _no_setor(monkeypatch, SID.PCM)
    html = _pessoa_ms(cur).get(URL).get_data(as_text=True)
    inversor, sensor = _cartao(html, "Inversor de teste"), _cartao(html, "Sensor de teste")
    assert 'name="serial" value="1">' in inversor and "Controlado por serial" in inversor
    assert re.search(r'<textarea[^>]*name="series"[^>]*>SN-LIDA-1</textarea>', inversor)
    com = re.search(r'cu-com-serial">(.*?)</p>', inversor, re.S).group(1)
    assert "Fabricante X" in com and "SN-LIDA-1" not in com                # a série vai com a contagem: não há o que completar
    assert re.search(r'<input class="gc-campo"[^>]*name="series"[^>]*value="">', sensor)


def test_quem_so_olha_nao_ve_as_series(cur, monkeypatch):  # noqa: F811
    _so(cur, INVERSOR)
    _no_setor(monkeypatch, SID.ENGENHARIA)
    assert "SN-LIDA-1" not in _pessoa_ms(cur).get(URL).get_data(as_text=True)


# ── de ponta a ponta ─────────────────────────────────────────────────────────────────────────────────────────────────────

def test_a_contagem_lanca_as_series_digitadas_na_curadoria(app, grav, monkeypatch):  # noqa: F811
    """O pedido inteiro: a peça nova nasce com o controle na Curadoria e a contagem a liga ao almoxarifado, com o saldo e as
    séries que o PCM digitou."""
    f = _com_serie(["S1"])
    novo = f.criar_peca("SP-CAB-013", "Inversor de teste", serial=True)
    monkeypatch.setattr(L, "series_digitadas", lambda cfg, cid: {"N": ["SN-1", "SN-2"]})
    linhas = [_linha("C-1", "N", "", "2", contada=CONTADA, Tipo="fora_do_catalogo", **{SERIE: "outra leitura"}), COMUM]
    _iniciar(grav, f, linhas=linhas, curadoria={"N": {"decisao": "cadastrar", "id_item": novo, "codigo": "SP-CAB-013"}})
    assert f.modo("10") == 0 and sorted(f.series("10", novo)) == ["SN-1", "SN-2"] and f.ler("10")[novo]["saldo"] == 2
    assert _estado(app) == {novo: "gravada", "502": "gravada"}
