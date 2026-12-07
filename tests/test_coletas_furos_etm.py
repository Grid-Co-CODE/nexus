# -*- coding: utf-8 -*-
"""O caso de ETM explica o furo de coleta do mesmo canal (Levi, 07/12/2026, rodada 5: "caso a pessoa aponte que o
problema está no GHI, a partir da data do evento, da OS aberta naquele período, a parte do furo da coleta no GHI vai ser
desconsiderado").

A regra é pura (`performance/etm/onde.janelas` dá a janela de cada ciclo com canal apontado; `coletas/furos_etm.cruzar`
põe a janela nos furos do mês): a janela começa no evento da OS pai do ciclo (o `evento_local` da cópia; sem ele, a
abertura da OS; sem OS, a abertura do ciclo) e vai até o "Resolvido em" (o ciclo aberto, até hoje), com os dois dias
inclusive. Explica só o furo do MESMO canal na MESMA usina (o `usina_id` do cadastro, que o caso tem pela ligação da OS
e os furos pelo de-para da aba: nunca pelo nome), e só o estado que a parada do COS também explica ("vxzpd"; o coletado
e o anômalo nunca mudam). Não grava nada nos furos: é leitura cruzada na hora, como o COS.

Nenhuma usina, cliente ou pessoa real."""
import os
from datetime import date
from types import SimpleNamespace

import pytest

from etm_casos_apoio import ev, os_
from nexus.performance.coletas import furos_etm as FE
from nexus.performance.etm import onde
from nexus.performance.etm.casos import montar

HOJE = date(2026, 11, 9)
VIRADA = ev("migracao", "2026-10-01T03:00:00Z", usina_id=9, estado_para="res", data_id_conclusao=20260901)
DIAS = list(range(1, 11))


def _liga(o):
    """A ligação da OS com a usina do cadastro (o `Ligador.usina` do retrato): pelo nome do Fracttal, usina 1 e 2 têm
    nomes parecidos de propósito."""
    return {"Cliente X - Usina Alfa - MG": (1, "teste"), "Cliente X - Usina Alfa 2 - MG": (2, "teste")}.get(
        o["usina"], (None, None))


def _os(folio, criada, evento_local="", usina="Cliente X - Usina Alfa - MG"):
    o = os_(folio, usina=usina, criada=criada)
    o["evento_local"] = evento_local
    return o


def _onde(quando, usina_id=1, ciclo=1, **canais):
    cols = {c: 0 for c in onde.COLUNAS}
    cols.update({f"onde_{k}": v for k, v in canais.items()})
    return ev("problema_onde", quando, usina_id=usina_id, ciclo=ciclo, **cols)


def _planta(usina, uid, ghi="v" * 10, ipoa="o" * 10, src="BD_Performance"):
    return {"src": src, "usina": usina, "days": list(DIAS), "cad": {"uid": uid} if uid else {},
            "eqs": [{"nome": "IPOA", "tipo": "ipoa", "st": ipoa}, {"nome": "GHI", "tipo": "ghi", "st": ghi},
                    {"nome": "Inversor 1", "tipo": "inv", "st": "o" * 10}]}


def _meses(*plantas):
    return {"2026-11": {"end": 10, "plants": list(plantas)}}


def _url(cid):
    return f"/t/performance/etm?caso={cid}"


def _cruzar(eventos, oss, plantas, hoje=HOJE):
    casos, _ = montar([VIRADA, *eventos], oss, {}, {}, _liga)
    janelas = onde.janelas(casos, {o["os"]: o for o in oss}, hoje)
    return FE.cruzar(_meses(*plantas), janelas, _url), janelas


def _dias(res, usina, eq, src="BD_Performance"):
    x = ((res.get("2026-11") or {}).get(f"{src}|{usina}") or {}).get("eqs") or {}
    return sorted(int(k) + 1 for k in (x.get(eq) or {}))          # o índice da célula → o dia do mês


# ── a janela ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_antes_do_evento_nao_dentro_sim_e_depois_do_resolvido_nao():
    # a OS pai aberta em 04/11 com o incidente em 03/11; o GHI apontado em 05/11; resolvido em 07/11 às 15:00
    oss = [_os("18401", "2026-11-04T09:00", "2026-11-03T10:00")]
    res, (j,) = _cruzar([_onde("2026-11-05T10:00", ghi=1), ev("resolvido", "2026-11-07T15:00", usina_id=1)], oss,
                        [_planta("Alfa", 1)])
    assert (j["de"], j["ate"], j["os"], j["aberto"]) == (date(2026, 11, 3), date(2026, 11, 7), "18401", False)
    assert _dias(res, "Alfa", "GHI") == [3, 4, 5, 6, 7]                 # 01 e 02 antes; 08 a 10 depois do Resolvido
    p = res["2026-11"]["BD_Performance|Alfa"]
    assert p["eqs"]["GHI"]["2"] == [0]
    (c,) = p["casos"]
    assert c["motivos"] == {"GHI": "Caso de ETM: problema no GHI (OS 18401)"}
    assert c["url"] == _url(c["caso"]) and (c["de"], c["ate"], c["aberto"]) == ("03/11", "07/11", False)


def test_o_ciclo_aberto_vai_ate_hoje():
    oss = [_os("18401", "2026-11-04T09:00", "2026-11-03T10:00")]
    res, (j,) = _cruzar([_onde("2026-11-05T10:00", ghi=1)], oss, [_planta("Alfa", 1)])
    assert j["ate"] == HOJE and j["aberto"]
    assert _dias(res, "Alfa", "GHI") == [3, 4, 5, 6, 7, 8, 9]             # o 10 é depois de hoje
    assert res["2026-11"]["BD_Performance|Alfa"]["casos"][0]["ate"] == "em aberto"


def test_sem_o_incidente_vale_a_abertura_da_os_e_sem_os_a_abertura_do_ciclo():
    oss = [_os("18401", "2026-11-04T09:00")]                           # a cópia sem o evento_local
    res, (j,) = _cruzar([_onde("2026-11-05T10:00", ghi=1)], oss, [_planta("Alfa", 1)])
    assert j["de"] == date(2026, 11, 4) and _dias(res, "Alfa", "GHI")[0] == 4
    # sem OS: o caso apontado em 06/11 às 23:30 de Brasília (já 07/11 em UTC) começa no dia 06 de Brasília
    res, (j,) = _cruzar([ev("apontado", "2026-11-06T23:30", usina_id=1), _onde("2026-11-07T08:00", ghi=1)], [],
                        [_planta("Alfa", 1)])
    assert (j["de"], j["os"]) == (date(2026, 11, 6), "") and _dias(res, "Alfa", "GHI") == [6, 7, 8, 9]
    assert res["2026-11"]["BD_Performance|Alfa"]["casos"][0]["motivos"] == {"GHI": "Caso de ETM: problema no GHI"}


def test_com_duas_os_pai_vale_o_evento_mais_antigo():
    oss = [_os("18401", "2026-11-04T09:00", "2026-11-04T08:00"), _os("18410", "2026-11-06T09:00", "2026-11-02T07:00")]
    res, (j,) = _cruzar([_onde("2026-11-06T10:00", ghi=1)], oss, [_planta("Alfa", 1)])
    assert (j["de"], j["os"]) == (date(2026, 11, 2), "18410") and _dias(res, "Alfa", "GHI")[0] == 2


def test_sem_apontado_nao_explica():
    oss = [_os("18401", "2026-11-04T09:00", "2026-11-03T10:00")]
    res, janelas = _cruzar([], oss, [_planta("Alfa", 1)])
    assert janelas == [] and res == {}
    # o apontado limpo (os quatro em 0) também não
    res, janelas = _cruzar([_onde("2026-11-05T10:00", ghi=1), _onde("2026-11-05T11:00")], oss, [_planta("Alfa", 1)])
    assert janelas == [] and res == {}


def test_temperatura_nao_mexe_no_furo_de_ghi_e_o_canal_certo_sim():
    oss = [_os("18401", "2026-11-04T09:00", "2026-11-03T10:00")]
    res, (j,) = _cruzar([_onde("2026-11-05T10:00", temperatura=1, chuva=1)], oss, [_planta("Alfa", 1, ipoa="v" * 10)])
    assert j["canais"] == ("temperatura", "chuva") and res == {}          # os furos hoje são só IPOA e GHI
    res, _ = _cruzar([_onde("2026-11-05T10:00", ipoa=1)], oss, [_planta("Alfa", 1, ipoa="v" * 10)])
    assert _dias(res, "Alfa", "IPOA") == [3, 4, 5, 6, 7, 8, 9] and _dias(res, "Alfa", "GHI") == []
    assert res["2026-11"]["BD_Performance|Alfa"]["casos"][0]["motivos"] == {"IPOA": "Caso de ETM: problema no IPOA (OS "
                                                                                     "18401)"}


def test_a_regra_fica_pronta_para_o_furo_de_temperatura_quando_a_tela_tiver():
    """Hoje a tela não tem furo de Temperatura nem de Chuva (não se cria furo novo); o dia em que a conta tiver um
    equipamento desse tipo, o caso que apontou o canal já o explica."""
    oss = [_os("18401", "2026-11-04T09:00", "2026-11-03T10:00")]
    p = _planta("Alfa", 1)
    p["eqs"].append({"nome": "Temperatura", "tipo": "temperatura", "st": "v" * 10})
    res, _ = _cruzar([_onde("2026-11-05T10:00", temperatura=1)], oss, [p])
    assert _dias(res, "Alfa", "Temperatura") == [3, 4, 5, 6, 7, 8, 9] and _dias(res, "Alfa", "GHI") == []
    assert res["2026-11"]["BD_Performance|Alfa"]["casos"][0]["motivos"] == {
        "Temperatura": "Caso de ETM: problema na Temperatura (OS 18401)"}


def test_a_usina_casa_pelo_id_do_cadastro_nunca_pelo_nome():
    """O caso é da usina 1 (a OS "Cliente X - Usina Alfa - MG" liga a ela no cadastro); a aba "Alfa 2" do banco é a
    usina 2 pelo de-para, e a aba sem usina no de-para não liga a nenhuma: nenhuma das duas ganha a explicação, por
    mais parecido que seja o nome. A aba com outro nome que o de-para liga à usina 1 ganha."""
    oss = [_os("18401", "2026-11-04T09:00", "2026-11-03T10:00")]
    plantas = [_planta("Alfa 2", 2), _planta("Alfa", None), _planta("UFV Alfa (aba antiga)", 1, src="BD_Thopen")]
    res, _ = _cruzar([_onde("2026-11-05T10:00", ghi=1)], oss, plantas)
    assert list(res["2026-11"]) == ["BD_Thopen|UFV Alfa (aba antiga)"]
    assert _dias(res, "UFV Alfa (aba antiga)", "GHI", src="BD_Thopen") == [3, 4, 5, 6, 7, 8, 9]


def test_so_o_que_a_parada_do_cos_tambem_explica():
    # o coletado (o) e o anômalo (a) nunca mudam; o vazio, a linha ausente, o zerado, a usina parada e o IPOA só
    # estimado sim
    oss = [_os("18401", "2026-10-31T09:00", "2026-10-31T08:00")]
    res, _ = _cruzar([_onde("2026-11-01T10:00", ghi=1)], oss, [_planta("Alfa", 1, ghi="ovxzpdawoo")])
    assert _dias(res, "Alfa", "GHI") == [2, 3, 4, 5, 6]


def test_o_reaberto_vale_com_o_apontado_dele_e_o_descartado_nao_explica():
    oss = [_os("18401", "2026-11-01T09:00", "2026-11-01T08:00")]
    eventos = [_onde("2026-11-01T10:00", ghi=1), ev("resolvido", "2026-11-03T10:00", usina_id=1),
               ev("reaberto", "2026-11-06T10:00", usina_id=1, ciclo=2), _onde("2026-11-06T11:00", ciclo=2, ipoa=1)]
    res, janelas = _cruzar(eventos, oss, [_planta("Alfa", 1, ipoa="v" * 10)])
    assert [(j["ciclo"], j["canais"], j["de"], j["ate"]) for j in janelas] == [
        (1, ("ghi",), date(2026, 11, 1), date(2026, 11, 3)), (2, ("ipoa",), date(2026, 11, 6), HOJE)]
    assert _dias(res, "Alfa", "GHI") == [1, 2, 3] and _dias(res, "Alfa", "IPOA") == [6, 7, 8, 9]
    # o ciclo descartado (a entrega do robô): o problema não era da ETM, e nada se explica
    casos, _ = montar([VIRADA, ev("apontado", "2026-11-02T10:00", usina_id=1), _onde("2026-11-02T11:00", ghi=1)], [],
                      {}, {}, _liga)
    casos[1].atual.estado = "des"
    assert onde.janelas(casos, {}, HOJE) == []


def test_a_janela_que_comeca_no_mes_anterior_e_o_mes_seguinte():
    oss = [_os("18401", "2026-10-20T09:00", "2026-10-20T08:00")]
    casos, _ = montar([VIRADA, _onde("2026-10-21T10:00", ghi=1), ev("resolvido", "2026-11-02T10:00", usina_id=1)],
                      oss, {}, {}, _liga)
    janelas = onde.janelas(casos, {"18401": oss[0]}, HOJE)
    meses = {"2026-10": {"end": 31, "plants": [dict(_planta("Alfa", 1), days=list(range(1, 32)),
                                                    eqs=[{"nome": "GHI", "tipo": "ghi", "st": "v" * 31}])]},
             "2026-11": {"end": 10, "plants": [_planta("Alfa", 1)]}}
    res = FE.cruzar(meses, janelas, _url)
    assert sorted(int(k) + 1 for k in res["2026-10"]["BD_Performance|Alfa"]["eqs"]["GHI"]) == list(range(20, 32))
    assert _dias(res, "Alfa", "GHI") == [1, 2]


def test_cruzar_nao_mexe_na_conta_guardada():
    oss = [_os("18401", "2026-11-04T09:00", "2026-11-03T10:00")]
    casos, _ = montar([VIRADA, _onde("2026-11-05T10:00", ghi=1)], oss, {}, {}, _liga)
    meses = _meses(_planta("Alfa", 1))
    antes = repr(meses)
    FE.cruzar(meses, onde.janelas(casos, {"18401": oss[0]}, HOJE), _url)
    assert repr(meses) == antes


# ── a rota e a tela ──────────────────────────────────────────────────────────────────────────────────────────────────
from test_coletas_furos_r01 import BancoDeMentira, _dados, furos  # noqa: E402,F401


class BancoComCadastro(BancoDeMentira):
    """O banco dos furos com o `cadastro_nexus`: a aba "U" do BD_Performance é a usina 1 pelo de-para."""

    def abas(self):
        out = super().abas()
        out["cadastro_nexus"] = {"de_para": {"id": "c:dp"}, "usinas": {"id": "c:us"}}
        return out

    def linhas(self, sid):
        if sid == "c:dp":
            return [{"headers": ["usina_id", "sistema", "chave_externa"], "values": [1, "BD_Performance · aba", "U"]}]
        if sid == "c:us":
            return [{"headers": ["usina_id", "nome", "codigo"], "values": [1, "Usina U", "CLI-U100"]}]
        return super().linhas(sid)


@pytest.fixture
def furos_etm(furos, app, monkeypatch):  # noqa: F811
    from nexus.performance.etm import retrato
    app.config["NEXUS_COLETAS_BANCO"] = BancoComCadastro
    oss = [_os("18401", "2026-11-01T09:00", "2026-11-01T08:00", usina="Cliente X - Usina Alfa - MG")]
    casos, _ = montar([VIRADA, _onde("2026-11-01T10:00", ghi=1)], oss, {}, {}, _liga)
    est = {"r": SimpleNamespace(casos=casos, oss={"18401": oss[0]}, erro="", lido=True), "chamadas": 0}

    def falso():
        est["chamadas"] += 1
        if isinstance(est["r"], Exception):
            raise est["r"]
        return est["r"]
    monkeypatch.setattr(retrato, "retrato", falso)
    return est


def test_a_rota_dos_furos_traz_o_caso_que_explica_sem_mexer_na_conta(furos, furos_etm, app):  # noqa: F811
    from nexus.torres.performance import furos_tela as FT
    d = _dados(furos)
    # o GHI da U: "ovpxoooo" (01 coletado, 02 vazio, 03 usina parada, 04 sem linha): o caso aberto desde 01/11 explica
    # os dias 02 a 04; o coletado não muda
    x = d["etm"]["2026-11"]["BD_Performance|U"]
    assert x["eqs"] == {"GHI": {"1": [0], "2": [0], "3": [0]}}
    (c,) = x["casos"]
    assert c["motivos"] == {"GHI": "Caso de ETM: problema no GHI (OS 18401)"}
    assert c["url"] == "/t/performance/etm?caso=" + c["caso"] and d["etm_aviso"] == ""
    # a conta guardada não ganhou nada: a explicação vai à parte, e o COS segue no `cv`
    res, _ = FT.servico(app).resultado()
    p = next(p for p in res["months"]["2026-11"]["plants"] if p["usina"] == "U")
    assert not any("ec" in e or "etm" in e for e in p["eqs"]) and "etm" not in res
    assert next(e for e in p["eqs"] if e["nome"] == "GHI")["st"] == "ovpxoooo"


def test_o_link_do_caso_segue_o_prefixo_e_o_retrato_e_lido_uma_vez_por_minuto(furos, furos_etm, app):  # noqa: F811
    from nexus.torres.performance import furos_tela as FT
    _dados(furos)
    res, _ = FT.servico(app).resultado()
    antes = furos_etm["chamadas"]
    with app.test_request_context("/t/x", base_url="http://localhost/nexus/"):
        etm, aviso = FT.etm_dos_furos(res)
    c = etm["2026-11"]["BD_Performance|U"]["casos"][0]
    assert c["url"] == "/nexus/t/performance/etm?caso=" + c["caso"] and aviso == ""
    # a tela pergunta de 4 em 4 s enquanto a conta roda: o retrato dos casos é guardado por 1 minuto
    assert furos_etm["chamadas"] == antes


def test_os_casos_fora_nao_derrubam_os_furos(furos, furos_etm, app):  # noqa: F811
    from nexus.torres.performance import furos_tela as FT
    furos_etm["r"] = RuntimeError("livro fora")
    FT.limpar_etm(app)
    d = _dados(furos)
    assert d["pronto"] and d["etm"] == {} and "casos de ETM" in d["etm_aviso"]
    # sem a cópia do Fracttal o retrato vem sem casos e com o erro: os furos seguem, com o aviso
    furos_etm["r"] = SimpleNamespace(casos={}, oss={}, erro="A leitura do Fracttal falhou (x).", lido=False)
    FT.limpar_etm(app)
    d = _dados(furos)
    assert d["etm"] == {} and "Fracttal" in d["etm_aviso"]


def test_a_tela_dos_furos_aplica_o_caso_como_a_parada_do_cos():
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    js = open(os.path.join(raiz, "nexus", "static", "coletas-furos.js"), encoding="utf-8").read()
    # o caso entra no mesmo lugar da parada do COS (o "e", ausência esperada), pela mesma chave "Parada ... Explica"
    assert "e.ec = x && x.eqs ? x.eqs[e.nome] || null : null;" in js
    assert '[e.cv, e.ec].forEach(function (c) { if (c) Object.keys(c).forEach(function (k) { if ("vxzpd".indexOf(a[k]) ' \
           '>= 0) a[k] = "e"; }); });' in js
    # o motivo no title da célula e o link do caso na gaveta da usina
    assert "p.ec[j].motivos[e.nome]" in js and 'data-etm-caso="' in js and "Abrir o caso" in js
    assert "Parada do COS, OS, ticket ou caso de ETM" in js
    # a explicação muda sem a conta mudar: a releitura aplica de novo
    assert "if (novo || etmMudou) applyOS();" in js
