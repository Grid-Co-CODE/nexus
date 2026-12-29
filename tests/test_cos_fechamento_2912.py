"""Torre COS: Fechamento do mês (29/12/2026) — o que falta corrigir nas ocorrências antes de a disponibilidade congelar.

As regras são as do script que uma pessoa rodava no PC dela (nexus/cos/fechamento.py diz quais). Nada vai à rede, e os
dados são fictícios."""
from datetime import date

import pytest

from nexus.auth import setor_telas as ST
from nexus.cos import andamento as AND
from nexus.cos import fechamento as FE
from nexus.cos import normalizacoes as NO

AGORA = AND.instante("2026-12-29T10:00:00-03:00")
CAUSA = {"rotulo": "Causa exemplo"}


def _n(registro, inicio, volta=None, tipo="DESLIGAMENTO_INVERSOR", equip=("INV1",), usina="Usina Um", codigo="EX-UM100",
       causa=CAUSA, cliente="THOPEN", os="100", **mudar):
    n = {"registro": registro, "os": os, "os_relacionadas": [], "cliente": cliente, "usina": usina, "usina_codigo": codigo,
         "equipamentos": [{"codigo": f"{codigo}-{e}", "nome": f"Equip {e}"} for e in equip], "tipo_falha": tipo,
         "tipo_falha_rotulo": tipo.replace("_", " ").capitalize(), "estado": "NORMALIZADO" if volta else "EM_CAMPO",
         "normalizada": bool(volta), "aberta": not volta, "inicio": f"2026-{inicio}:00-03:00",
         "normalizado_em": f"2026-{volta}:00-03:00" if volta else None, "hora_real": True if volta else None,
         "geracao_parou": None, "causa": causa, "relato_cliente": "Texto do cliente.", "mudou_em": "2026-12-20T10:00:00-03:00"}
    n.update(mudar)
    return n


ITENS = [
    _n("ok", "12-10T09:00", "12-10T11:00"),
    _n("sem-volta", "12-11T09:00", "12-11T11:00", hora_real=False, os="101"),
    _n("muda", "12-12T09:00", "12-12T10:00", tipo="FALHA_COMUNICACAO", os="102"),
    _n("com-parou", "12-13T09:00", "12-13T10:00", tipo="FALHA_COMUNICACAO", geracao_parou=True),
    _n("so-comunicacao", "12-13T12:00", "12-13T13:00", tipo="FALHA_COMUNICACAO", geracao_parou=False),
    _n("tracker", "12-14T09:00", "12-14T10:00", tipo="FALHA_TRACKER", causa=None),
    _n("sem-causa", "12-15T09:00", "12-15T10:00", causa=None),
    _n("longa", "12-16T09:00", "12-17T09:01", equip=("INV2",), os="103"),
    _n("dentro", "12-16T14:00", "12-16T15:00", equip=("INV2",), os="104"),
    _n("outro-equip", "12-16T14:00", "12-16T15:00", equip=("INV3",)),
    _n("novembro", "11-10T09:00", "11-10T11:00"),
    _n("virada", "11-30T16:00", "12-01T09:00", equip=("CAB1",), tipo="DESLIGAMENTO_CABINE", causa=None),
    _n("outro-cliente", "12-10T06:00", "12-10T18:00", cliente="CLIENTE B", usina="Usina B", codigo="EX-B100", causa=None),
    _n("desfeita", "12-18T09:00", "12-18T10:00", normalizada=False, aberta=False),
]
ABERTAS = [_n("aberta", "12-26T12:00", equip=(), tipo="DESLIGAMENTO_USINA", usina="Usina Dois", codigo="EX-DOIS100", os="105")]
LEITURA = AND.Leitura("", {"itens": ITENS, "abertas": ABERTAS, "carregando": False}, lido_em=1.0)


def _p(**k):
    return FE.painel(LEITURA, AGORA, k.pop("mes", "2026-12"), **k)


def _regs(p):
    return {i["registro"] for i in p.itens}


@pytest.mark.parametrize("tipo, normalizada, hora_real, parou, sai", [
    ("DESLIGAMENTO_USINA", True, True, None, "sim"), ("DESLIGAMENTO_QGBT", False, None, None, "sim"),
    ("ATUACAO_PROTECAO", True, True, None, "sim"), ("INVERSOR_OFFLINE", True, True, None, "sim"),
    ("FALHA_CONCESSIONARIA", True, True, None, "sim"), ("DESLIGAMENTO_USINA", True, False, None, "sem_volta"),
    ("FALHA_COMUNICACAO", True, True, True, "sim"), ("FALHA_COMUNICACAO", True, True, None, "sem_resposta"),
    ("FALHA_COMUNICACAO", False, None, None, "sem_resposta"), ("FALHA_COMUNICACAO", True, True, False, "comunicacao"),
    ("FALHA_COMUNICACAO", True, False, True, "sem_volta"), ("FALHA_STRING", True, True, None, "tipo"),
    # a hora_real ausente (None) não é "sem a hora": só o False diz isso
    ("DESLIGAMENTO_USINA", True, None, None, "sim")])
def test_o_que_conta_como_parada(tipo, normalizada, hora_real, parou, sai):
    assert FE.conta(tipo, normalizada, hora_real, parou) == sai


def test_as_cinco_listas_do_mes():
    p = _p()
    assert p.resumo == {"aberta": 1, "sem_volta": 1, "sem_resposta": 1, "sem_causa": 2, "horario": 2}
    assert _regs(p) == {"aberta", "sem-volta", "muda", "sem-causa", "virada", "longa", "dentro"}
    assert (p.n_falta, p.n_todas, p.n_contam) == (7, 12, 8)
    assert _regs(_p(falta="sem_causa")) == {"sem-causa", "virada"}          # o tracker sem causa não é parada
    assert _regs(_p(todas=True)) >= {"ok", "tracker", "so-comunicacao"}
    assert not {"desfeita", "novembro", "outro-cliente"} & _regs(_p(todas=True))


def test_o_que_pesa_mais_vem_primeiro():
    # o que está errado com certeza na frente (a usina inteira primeiro); depois o que é só conferir (a cabine primeiro)
    assert [i["registro"] for i in _p().itens][:4] == ["aberta", "sem-volta", "muda", "virada"]


def test_repetida_e_o_mesmo_equipamento_e_diz_qual():
    por = {i["registro"]: i for i in _p(todas=True).itens}
    assert FE.motivos(por["longa"]) == ["Mais de 24 h", "Repetida com OS 104"]
    assert FE.motivos(por["dentro"]) == ["Repetida com OS 103"]
    assert por["outro-equip"]["falta"] == []
    # a que começa na hora em que a outra termina não se cruza com ela
    seguidas = [_n("a", "12-02T09:00", "12-02T10:00"), _n("b", "12-02T10:00", "12-02T11:00")]
    assert FE.cruzadas(FE.linhas({"itens": seguidas}, AGORA)) == []


def test_o_par_da_repetida_aparece_mesmo_com_o_dia_filtrado():
    p = _p(dia=date(2026, 12, 17))
    assert _regs(p) == {"longa"} and FE.motivos(p.itens[0]) == ["Mais de 24 h", "Repetida com OS 104"]


def test_horas_de_sol_por_cliente_mes_e_dia():
    por = {i["registro"]: i for i in _p(todas=True, cliente=FE.TODOS).itens}
    assert por["ok"]["sol"] == 120
    assert por["virada"]["sol"] == 90                    # de 30/11 16:00 a 01/12 09:00: em dezembro, das 07:30 às 09:00
    assert por["outro-cliente"]["sol"] == 720            # fora da Thopen, das 06:00 às 18:00
    assert por["aberta"]["sol"] == 330 + 600 * 2 + 150   # 26/12 desde 12:00, 27 e 28 inteiros, 29 até as 10:00
    assert _p(dia=date(2026, 12, 27)).itens[0]["sol"] == 600


def test_busca_pela_os_e_sem_acento():
    assert _regs(_p(busca="105")) == {"aberta"} == _regs(_p(busca="OS 105")) == _regs(_p(busca="usina dóis"))


def test_quando_fecha_e_o_mes_que_abre():
    assert FE.fecha_em("2026-12") == date(2027, 1, 10) and FE.fecha_em("2026-11") == date(2026, 12, 10)
    assert FE.mes_padrao(AGORA) == "2026-12"
    # até o dia 9 de janeiro, o que se confere é dezembro
    assert FE.mes_padrao(AND.instante("2027-01-09T12:00:00-03:00")) == "2026-12"
    assert FE.mes_padrao(AND.instante("2027-01-10T00:00:00-03:00")) == "2027-01"
    assert FE.mes_pedido("2026-07", AGORA) == "2026-12" and FE.dia_pedido("2026-11-30", "2026-12") is None


# --- a tela ----------------------------------------------------------------------------------------------------------
@pytest.fixture
def tela(app, monkeypatch, logado):
    app.config.update(NEXUS_COS_ANDAMENTO_URL="http://andamento.exemplo:3002", NEXUS_COS_ANDAMENTO_CHAVE="chave-de-teste",
                      NEXUS_COS_WEB_URL="https://ronda.exemplo")
    monkeypatch.setattr(NO, "ler", lambda cfg, agora=None: LEITURA)
    monkeypatch.setattr(AND, "agora", lambda: AGORA)
    return logado


def test_a_tela_abre_filtra_e_diz_o_prazo(tela):
    h = tela.get("/t/cos/fechamento").get_data(as_text=True)
    assert "Fecha em 10/01; última correção até 09/01" in h
    assert h.count("data-registro=") == 7 and 'data-registro="ok"' not in h
    assert "Fechado em 10/12: não se corrige mais" in tela.get("/t/cos/fechamento?mes=2026-11").get_data(as_text=True)
    todas = tela.get("/t/cos/fechamento?ver=todas").get_data(as_text=True)
    assert 'data-registro="ok"' in todas and "Não conta: falta dizer se o ativo parou" in todas
    # o prazo é da Thopen: com todos os clientes a tela não promete data
    assert "Fecha em" not in tela.get("/t/cos/fechamento?cliente=*").get_data(as_text=True)


def test_o_recorte_sem_pendencia_leva_as_todas(tela):
    h = tela.get("/t/cos/fechamento?q=100&dia=2026-12-10").get_data(as_text=True)
    assert "Nada a conferir neste recorte" in h and "Há 1 ocorrência sem pendência" in h


def test_a_ficha_diz_como_corrigir_e_abre_no_console(tela):
    d = tela.get("/t/cos/fechamento/ficha?registro=sem-volta").get_json()["html"]
    assert "Fim (Conclusão) → Corrigir" in d and "não é a hora real" in d and "Texto do cliente." in d
    assert "/t/cos/console?registro=sem-volta" in d
    longa = tela.get("/t/cos/fechamento/ficha?registro=longa").get_json()["html"]
    assert "OS 104" in longa and "/t/cos/console?registro=dentro" in longa
    assert tela.get("/t/cos/fechamento/ficha?registro=nao-existe").status_code == 404


def test_o_texto_da_ronda_cos_sai_escapado(tela, monkeypatch):
    ruim = AND.Leitura("", {"itens": [_n("x", "12-10T09:00", "12-10T10:00", relato_cliente="<img src=x onerror=1>")],
                            "abertas": []})
    monkeypatch.setattr(NO, "ler", lambda cfg, agora=None: ruim)
    assert "<img" not in tela.get("/t/cos/fechamento/ficha?registro=x").get_json()["html"]


def test_a_planilha_leva_os_filtros(tela):
    r = tela.get("/t/cos/fechamento?falta=sem_volta&formato=csv")
    linhas = r.get_data(as_text=True).lstrip("\ufeff").strip().splitlines()
    assert len(linhas) == 2 and linhas[1].startswith("Usina Um;") and "sem a hora da volta" in linhas[1]


def test_so_a_gestao_ve_ate_alguem_marcar(app):
    """Sem `do_setor`: quem é do setor COS não ganha a tela sozinho; a ficha e a planilha seguem a tela."""
    from nexus.torres.cos import TORRE
    assert not TORRE.tela("fechamento").do_setor and not TORRE.tela("fechamento").do_cliente
    with app.test_request_context("/"):
        for caminho in ("/t/cos/fechamento", "/t/cos/fechamento/ficha"):
            assert not ST.pode(caminho, {"cos/ronda", "cos/normalizacoes", "cos/console"}), caminho
            assert ST.pode(caminho, {"cos/fechamento"}), caminho
