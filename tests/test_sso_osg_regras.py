"""As regras da OS pelo link do terceiro (06/12/2026, reunião de 25/11): o selo do link, o CPF, a APR do dia, o RDO, a
justificativa e os dias da OS. Módulo puro: sem banco, relógio parado. Pessoas, empresas e usinas fictícias."""
import io
from datetime import date, datetime, timedelta, timezone

import pytest

from nexus.sso import osg
from nexus.sso.tabelas import ABA_OSG as T_ABA

BRT = timezone(timedelta(hours=-3))
AGORA = datetime(2026, 12, 8, 9, 0, tzinfo=BRT)          # terça
HOJE = AGORA.date()
K = "chave-de-teste"


@pytest.fixture(autouse=True)
def _sem_corte(monkeypatch):
    """As regras dos dias se provam sem o corte do lançamento (o teste do corte o põe de volta)."""
    monkeypatch.setattr(osg, "COBRA_DESDE", date(2026, 1, 1))


def _os(**mais):
    base = {"numero": "15872", "usina": "Usina Teste", "servico": "Roçagem", "empresa": "Empresa Y",
            "data": date(2026, 12, 7), "data_fracttal": None, "concluida_em": None, "aberta": True}
    return {**base, **mais}


def _apr(dia, recebida=None, **mais):
    recebida = recebida or f"{dia}T08:00:00-03:00"
    return {"id": f"apr-{dia}", "os_link": "15872", "numero_os": "15872", "data_liberacao": dia,
            "responsavel": "Fulano Responsável", "assinaturas": [{"nome": "A"}, {"nome": "B"}, {"nome": "C"}],
            "aberta_em": f"{dia}T07:30:00-03:00", "criado_em": recebida, **mais}


def _rdo(dia, **mais):
    return {"id": f"rdo-{dia}", "os_link": "15872", "data": dia, "avanco": "trecho norte", "avanco_pct": 40,
            "pendencias": "faltou a cerca", "fotos": ["a.jpg", "b.jpg"], "videos": [], "fotos_datas": [dia, dia], **mais}


def _just(dia, motivo="chuva", texto="Chuva forte desde cedo"):
    return {"os_link": "15872", "data": dia, "evento": "justificativa", "motivo": motivo, "texto": texto}


def _dia(lista, d):
    return next(x for x in lista if x["data"] == d)


# ── o link e o CPF ──────────────────────────────────────────────────────────────────────────────────────────────────
def test_selo_confere_so_o_proprio_numero():
    s = osg.selo(K, "15872")
    assert len(s) == 10 and s == s.lower()
    assert osg.selo_confere(K, "15872", s)
    assert not osg.selo_confere(K, "15873", s)
    assert not osg.selo_confere("outra-chave", "15872", s)
    assert not osg.selo_confere(K, "", osg.selo(K, ""))


def test_cpf_com_mascara_casa_com_a_presenca():
    abas = {"iv_presencas": [{"id": "p1", "cpf": "000.000.000-00", "status_aprovacao": "aprovado",
                              "nome_completo": "Fulano"},
                             {"id": "p2", "cpf": "111.111.111-11", "status_aprovacao": "pendente"}]}
    assert osg.presenca_aprovada(abas, " 00000000000 ")["id"] == "p1"
    assert osg.presenca_aprovada(abas, "111.111.111-11") is None
    assert osg.presenca_aprovada(abas, "") is None
    assert osg.cpf_hmac(K, "000.000.000-00") == osg.cpf_hmac(K, "00000000000")
    assert "00000000000" not in osg.cpf_hmac(K, "000.000.000-00")


def test_cpf_liberado_vale_ate_o_dia():
    h = osg.cpf_hmac(K, "22222222222")
    ev = [{"evento": "excecao_cpf", "os_link": "15872", "cpf_hmac": h, "ate": "2026-12-10"}]
    assert osg.cpf_liberado(ev, "15872", h, HOJE)
    assert osg.cpf_liberado(ev, "15872", h, date(2026, 12, 11)) is None
    assert osg.cpf_liberado(ev, "15873", h, HOJE) is None


def test_os_do_radar():
    abas = {"ordens_servico": [
        {"id": 1, "numero": "OS 15872", "usina_texto": "Usina Teste", "servico": "Roçagem", "fornecedor_texto": "Empresa Y",
         "data": "2026-12-07", "status": "aberta", "fracttal": {"data_marcada": "2026-12-05"}, "excluido": False},
        {"id": 2, "numero": "15999", "status": "concluida", "concluida_em": "2026-12-01", "excluido": False},
        {"id": 3, "numero": "16000", "status": "aberta", "excluido": True}]}
    o = osg.os_do_radar(abas, "15872")
    assert (o["numero"], o["usina"], o["empresa"], o["data"], o["data_fracttal"], o["aberta"]) == (
        "15872", "Usina Teste", "Empresa Y", date(2026, 12, 7), date(2026, 12, 5), True)
    assert osg.os_do_radar(abas, "15999")["aberta"] is False
    assert osg.os_do_radar(abas, "16000") is None                       # excluída
    assert osg.os_do_radar(abas, "1") is None


def test_servico_epi():
    assert osg.servico_epi("Supressão Vegetal") == "rocagem"
    assert osg.servico_epi("ROÇAGEM") == "rocagem"
    assert osg.servico_epi("Poda química") == "poda_quimica"
    assert osg.servico_epi("Lavagem") == "limpeza_modulos"
    assert osg.servico_epi("Limpeza de módulos") == "limpeza_modulos"
    assert osg.servico_epi("Drenagem") is None
    assert osg.servico_epi(None) is None


# ── a APR do dia ────────────────────────────────────────────────────────────────────────────────────────────────────
def test_apr_sem_sinal_conta_no_dia_que_abriu():
    """Revisão: a usina sem sinal. Aberta às 23:50 de 07/12 e enviada às 09:00 de 08/12: vale, no dia 07, "depois"."""
    aberta = datetime(2026, 12, 7, 23, 50, tzinfo=BRT)
    assert osg.apr_recusa(date(2026, 12, 7), aberta, AGORA, set()) is None
    lista = osg.dias(_os(), [_apr("2026-12-07", recebida="2026-12-08T09:00:00-03:00")], [], [], [], HOJE)
    d7 = _dia(lista, date(2026, 12, 7))
    assert (d7["apr"], d7["depois"], d7["estado"]) == (1, True, "amarelo")


def test_apr_retroativa_recusada_e_liberada_aceita():
    aberta = datetime(2026, 12, 8, 8, 0, tzinfo=BRT)
    assert osg.apr_recusa(date(2026, 12, 5), aberta, AGORA, set())
    assert osg.apr_recusa(date(2026, 12, 5), aberta, AGORA, {date(2026, 12, 5)}) is None


def test_apr_de_mais_de_36h_recusada():
    aberta = datetime(2026, 12, 6, 20, 0, tzinfo=BRT)                    # 37 h antes de AGORA
    assert osg.apr_recusa(date(2026, 12, 6), aberta, AGORA, set())


def test_apr_futura_recusada():
    assert osg.apr_recusa(date(2026, 12, 9), datetime(2026, 12, 9, 7, 0, tzinfo=BRT), AGORA, set())
    assert osg.apr_recusa(date(2026, 12, 8), datetime(2026, 12, 8, 9, 30, tzinfo=BRT), AGORA, set())   # relógio adiante
    assert osg.apr_recusa(date(2026, 12, 8), datetime(2026, 12, 8, 9, 3, tzinfo=BRT), AGORA, set()) is None  # 5 min


def test_duas_aprs_no_mesmo_dia_sao_um_dia():
    """Revisão: a troca de equipe manda uma 2ª APR no mesmo dia; é o mesmo dia, com as duas contadas."""
    aprs = [_apr("2026-12-07"), _apr("2026-12-07", id="apr-2")]
    lista = osg.dias(_os(), aprs, [_rdo("2026-12-07")], [], [], HOJE)
    assert [x["data"] for x in lista].count(date(2026, 12, 7)) == 1
    d7 = _dia(lista, date(2026, 12, 7))
    assert (d7["apr"], d7["assinaturas"], d7["estado"]) == (2, 6, "verde")


# ── o RDO e a justificativa ─────────────────────────────────────────────────────────────────────────────────────────
def test_rdo_sem_apr_do_dia_recusado():
    assert osg.rdo_recusa(date(2026, 12, 7), HOJE, set(), set())
    assert osg.rdo_recusa(date(2026, 12, 7), HOJE, {date(2026, 12, 7)}, set()) is None


def test_rdo_de_8_dias_atras_recusado():
    d = HOJE - timedelta(days=8)
    assert osg.rdo_recusa(d, HOJE, {d}, set())
    d7 = HOJE - timedelta(days=7)
    assert osg.rdo_recusa(d7, HOJE, {d7}, set()) is None
    assert osg.rdo_recusa(HOJE + timedelta(days=1), HOJE, {HOJE + timedelta(days=1)}, set())


def test_segundo_rdo_do_dia_recusado():
    d = date(2026, 12, 7)
    assert osg.rdo_recusa(d, HOJE, {d}, {d})


def test_justificativa():
    d = date(2026, 12, 7)
    assert osg.justificativa_recusa(d, HOJE, set(), set()) is None
    assert osg.justificativa_recusa(d, HOJE, set(), {d})                 # já justificado
    assert osg.justificativa_recusa(d, HOJE, {d}, set())                 # teve APR: houve trabalho
    assert osg.justificativa_recusa(HOJE - timedelta(days=8), HOJE, set(), set())
    assert osg.justificativa_recusa(HOJE + timedelta(days=1), HOJE, set(), set())


# ── os dias ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_estados_do_dia():
    o = _os(data=date(2026, 12, 1), concluida_em=date(2026, 12, 28), aberta=False)
    aprs = [_apr("2026-12-01"), _apr("2026-12-02")]
    rdos = [_rdo("2026-12-01")]
    ev = [_just("2026-12-03")]
    lista = osg.dias(o, aprs, rdos, [], ev, date(2026, 12, 28))
    e = {x["data"]: x["estado"] for x in lista}
    assert e[date(2026, 12, 1)] == "verde"
    assert e[date(2026, 12, 2)] == "amarelo"
    assert e[date(2026, 12, 3)] == "azul"
    assert e[date(2026, 12, 4)] == "vermelho"                            # sexta útil sem nada
    assert e[date(2026, 12, 5)] == "cinza"                               # sábado
    assert e[date(2026, 12, 25)] == "cinza"                              # Natal
    assert _dia(lista, date(2026, 12, 3))["motivo"] == "chuva"
    assert not _dia(lista, date(2026, 12, 5))["util"]


def test_dia_vazio_antes_do_link_nao_cobra(monkeypatch):
    """A prova de 06/12/2026 no Radar real: 96 das 131 OS abertas vermelhas por dias em que o link ainda não existia."""
    monkeypatch.setattr(osg, "COBRA_DESDE", date(2026, 12, 7))
    lista = osg.dias(_os(data=date(2026, 12, 1)), [_apr("2026-12-02")], [], [], [], HOJE)
    e = {x["data"]: x["estado"] for x in lista}
    assert e[date(2026, 12, 1)] == "antes"                               # terça útil, antes do link
    assert e[date(2026, 12, 2)] == "amarelo"                             # o que chegou antes do link aparece
    assert e[date(2026, 12, 5)] == "antes"                               # sábado antes do link
    assert e[date(2026, 12, 7)] == "vermelho"                            # do lançamento em diante, cobra
    c = osg.contagens(lista, [])
    assert (c["desde_inicio"], c["vazios"]) == (3, 1)                    # 02, 07 e 08/12; o 07/12 sem nada


def test_registro_com_data_absurda_nao_estica_o_periodo():
    """Revisão final de 06/12/2026: uma APR do site (POST anônimo, ou 2027 digitado no lugar de 2026) com data 1900 ou
    9999 alargava o período sem limite: 46 mil dias por OS a cada abertura do mural, e 9999 dava OverflowError. Nem
    depois de hoje, nem mais de PERIODO_MAX_DIAS para trás; o registro de fora não estica a grade."""
    for absurda in ("1900-01-01", "2027-12-08", "0001-01-01", "9999-12-30"):
        lista = osg.dias(_os(data=date(2026, 12, 1)), [_apr(absurda)], [_rdo(absurda)], [], [], HOJE)
        assert lista[-1]["data"] == HOJE, absurda
        assert len(lista) <= osg.PERIODO_MAX_DIAS + 1, absurda
        assert osg.contagens(lista, [])["vazios"] <= 6, absurda
    lista = osg.dias(_os(data=date(1900, 1, 1)), [], [], [], [], HOJE)       # o Radar com a data errada também
    assert len(lista) == osg.PERIODO_MAX_DIAS + 1


def test_nome_com_integracao():
    aprovados = osg.nomes_aprovados({"iv_presencas": [
        {"nome_completo": "José da Silva Souza", "status_aprovacao": "aprovado"},
        {"nome_completo": "Maria Pendente", "status_aprovacao": "pendente"}]})
    assert osg.tem_integracao("JOSE SILVA", aprovados)                   # partes a menos, sem acento nem caixa
    assert osg.tem_integracao("josé da silva souza", aprovados)
    assert not osg.tem_integracao("José", aprovados)                     # uma parte só não basta
    assert not osg.tem_integracao("José Pereira", aprovados)
    assert not osg.tem_integracao("Maria Pendente", aprovados)           # pendente não vale


def test_periodo_comeca_no_mais_cedo_e_vai_ate_hoje():
    lista = osg.dias(_os(data=date(2026, 12, 7), data_fracttal=date(2026, 12, 4)), [], [], [], [], HOJE)
    assert (lista[0]["data"], lista[-1]["data"]) == (date(2026, 12, 4), HOJE)
    lista = osg.dias(_os(data=None), [_apr("2026-12-07")], [], [], [], HOJE)
    assert lista[0]["data"] == date(2026, 12, 7)


def test_linha_pelo_site_conta():
    apr = _apr("2026-12-07", numero_os="OS 15872")
    apr.pop("os_link")
    lista = osg.dias(_os(), [apr, _apr("2026-12-07", id="x", os_link="", numero_os="99999")], [], [], [], HOJE)
    d7 = _dia(lista, date(2026, 12, 7))
    assert (d7["apr"], d7["pelo_site"]) == (1, True)


def test_apr_liberada_e_foto_de_outro_dia_marcadas():
    ev = [{"os_link": "15872", "data": "2026-12-04", "evento": "excecao_apr"}]
    rdo = _rdo("2026-12-04", fotos_datas=["2026-12-04", "2026-12-01"])
    lista = osg.dias(_os(data=date(2026, 12, 4)), [_apr("2026-12-04", recebida="2026-12-08T08:00:00-03:00")], [rdo],
                     [], ev, HOJE)
    d4 = _dia(lista, date(2026, 12, 4))
    assert (d4["liberada"], d4["foto_outro_dia"], d4["estado"]) == (True, True, "verde")


def test_contagens_e_prazo():
    o = _os(data=date(2026, 12, 1))
    ev = [_just("2026-12-03"),
          {"os_link": "15872", "evento": "prazo", "prazo_fim": "2026-12-10", "criado_em": "2026-12-01T08:00:00-03:00"},
          {"os_link": "15872", "evento": "prazo", "prazo_fim": "2026-12-15", "criado_em": "2026-12-05T08:00:00-03:00"}]
    lista = osg.dias(o, [_apr("2026-12-01"), _apr("2026-12-02")], [_rdo("2026-12-01")], [], ev, HOJE)
    c = osg.contagens(lista, ev)
    assert c["desde_inicio"] == 8 and c["completos"] == 1 and c["justificados"] == 1
    assert c["vazios"] == 2                                              # 04/12 e 07/12; o 08/12 é hoje
    assert (c["prazo_previsto"], c["prazo_atual"]) == (date(2026, 12, 10), date(2026, 12, 15))


def test_linha_da_nota_sem_nome():
    lista = osg.dias(_os(), [_apr("2026-12-07")], [_rdo("2026-12-07")], [], [_just("2026-12-08")], HOJE)
    n7 = osg.linha_da_nota(_dia(lista, date(2026, 12, 7)))
    assert n7.startswith("[07/12/2026] APR ok (3 assinaturas)")
    assert "avanço 40%" in n7 and "pendências: faltou a cerca" in n7 and "Fotos: 2" in n7
    assert "Fulano" not in n7
    assert osg.linha_da_nota(_dia(lista, HOJE)) == "[08/12/2026] Sem atividade: Chuva (Chuva forte desde cedo)"


# ── a data da foto ──────────────────────────────────────────────────────────────────────────────────────────────────
def test_data_da_foto():
    from PIL import Image
    img = Image.new("RGB", (8, 8))
    exif = Image.Exif()
    exif.get_ifd(0x8769)[36867] = "2026:12:06 10:15:00"
    b = io.BytesIO()
    img.save(b, "JPEG", exif=exif)
    assert osg.data_da_foto(b.getvalue()) == date(2026, 12, 6)
    assert osg.data_da_foto(b"nao e foto") is None
    sem = io.BytesIO()
    img.save(sem, "JPEG")
    assert osg.data_da_foto(sem.getvalue()) is None


def test_registros_da_os_e_liberadas():
    abas = {"apr_submissoes": [_apr("2026-12-07"), _apr("2026-12-07", id="z", os_link="15999")],
            "diario_registros": [_rdo("2026-12-07")], "epi_submissoes": [{"os_link": "15872", "data": "2026-12-07"}],
            T_ABA: [_just("2026-12-05"), {"os_link": "15872", "data": "2026-12-04", "evento": "excecao_apr"},
                    {"os_link": "15872", "data": "2026-12-07", "evento": "excecao_apr"},
                    {"os_link": "15999", "data": "2026-12-03", "evento": "excecao_apr"}]}
    r = osg.registros(abas, "15872")
    assert (len(r["apr"]), len(r["rdo"]), len(r["epi"]), len(r["eventos"])) == (1, 1, 1, 3)
    assert r["dias_apr"] == {date(2026, 12, 7)} and r["dias_rdo"] == {date(2026, 12, 7)}
    assert r["dias_justificados"] == {date(2026, 12, 5)}
    assert r["liberadas"] == {date(2026, 12, 4)}                       # a de 07/12 já foi usada


def test_epi_usa_a_regra_do_dia_sem_falar_de_apr():
    m = osg.apr_recusa(date(2026, 12, 5), datetime(2026, 12, 8, 8, 0, tzinfo=BRT), AGORA, set(), o_que="O EPI")
    assert m.startswith("O EPI") and "APR" not in m
