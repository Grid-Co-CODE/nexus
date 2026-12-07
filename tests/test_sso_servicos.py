"""O serviço de zeladoria (07/12/2026, `nexus/sso/servicos.py`). Levi: "a zeladoria criaria um OS fora do fractal ... o
terceiro faria, e aí ao ele finalizar, que viraria um OS ... com todo o histórico"; "O link é fixo por atividade e
período ... o único por aquela atividade". Banco falso, Radar falso, relógio parado; empresas e usinas fictícias."""
import uuid
from datetime import date

import pytest

from nexus.cadastro.cifra import Cofre
from nexus.sso import leitura
from nexus.sso import osg
from nexus.sso import osg_rotas as O
from nexus.sso import servicos as S
from nexus.sso import tabelas as T
from tests.test_sso_api import banco, sso  # noqa: F401 — as fixtures do SSO
from tests.test_sso_osg_conta import AGORA, ORIGEM, _apr, _aprovar, _conta_y, conta  # noqa: F401

HOJE = AGORA.date()                     # terça, 08/12/2026


@pytest.fixture
def serv(conta):
    conta.radar["usinas"] = [{"id": "u1", "usina": "Usina Teste", "cliente": "Cliente A", "excluido": False},
                             {"id": "u2", "usina": "Usina Velha", "excluido": True}]
    return conta


def _novo(app, **mais):
    dados = {"usina_id": "u1", "servico": "rocagem", "fornecedor_id": "f-y", "data_inicio": "2026-12-08",
             "data_fim": "2026-12-12", **mais}
    return S.criar(app.g, app.radar, dados, "zeladoria@exemplo.test", hoje=HOJE)


def _url(app, codigo, resto=""):
    with app.app_context():
        return f"/t/sso/os/{codigo}/{O.selo_de(codigo)}{resto}"


def _passe(app, cli, codigo):
    _conta_y(app, cli)
    r = cli.post(_url(app, codigo, "/entrar"), headers=ORIGEM, json={"usuario": "empresa.y", "senha": "segredo-da-y"})
    assert r.status_code == 200, r.get_json()
    return {**ORIGEM, "X-OSG-Passe": r.get_json()["passe"]}


def _rdo(app, codigo, dia):
    app.g.aplicar([{"op": "insert", "aba": "diario_registros", "linhas": [{
        "id": str(uuid.uuid4()), "usina": "Usina Teste", "data": dia, "servico": "rocagem", "empresa": "Empresa Y",
        "responsavel": "Fulano de Tal", "os_link": codigo, "fotos": [{"name": "f.jpg", "url": "x", "path": "x"}]}],
        "filtros": []}], {"email": "teste", "status": "aprovado"}, app.g.estado["versao"])


# ── a chave ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_chave_do_servico_nao_casa_com_numero_de_os():
    assert osg.chave_os("S12") == "S12" and osg.chave_os("s012") == "S12" and osg.chave_os("15872") == "15872"
    assert osg.chave_os("OS 15872") == "15872" and osg.eh_servico("S3") and not osg.eh_servico("12")
    assert osg._da_os({"numero_os": "12"}, "S12") == (False, True)          # o número digitado no site é de OS
    assert osg._da_os({"os_link": "S12"}, "12") == (False, False)


# ── criar ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_criar_numera_e_grava_o_prazo(serv):
    a, b = _novo(serv), _novo(serv, servico="limpeza_modulos")
    assert (a["os_link"], b["os_link"]) == ("S1", "S2") and a["status"] == "em_campo" and a["usina"] == "Usina Teste"
    assert a["empresa"] == "Empresa Y" and a["fornecedor_id"] == "f-y"
    prazo = [e for e in serv.g.estado["abas"][T.ABA_OSG] if e["os_link"] == "S1"]
    assert len(prazo) == 1 and prazo[0]["evento"] == "prazo" and prazo[0]["prazo_fim"] == "2026-12-12"
    o = osg.trabalho(serv.radar, serv.g.estado["abas"], "S1")
    assert o["rotulo"] == "Serviço 1" and o["aberta"] and o["inicio"] == date(2026, 12, 8) and o["servico"] == "Roçagem"


def test_um_servico_por_atividade_e_periodo(serv):
    s = _novo(serv)
    with pytest.raises(S.Invalido) as e:
        _novo(serv, data_inicio="2026-12-10", data_fim="2026-12-20")
    assert e.value.status == 409 and "Serviço 1" in e.value.frase
    _novo(serv, data_inicio="2026-12-13", data_fim="2026-12-20")           # depois do fim: outro período, outro serviço
    S.cancelar(serv.g, s["os_link"], "erro de cadastro", "zeladoria@exemplo.test")
    _novo(serv)                                                            # o cancelado não segura o período


@pytest.mark.parametrize("mais, frase", [
    ({"usina_id": "u2"}, "usina"), ({"servico": "pintura"}, "atividade"), ({"servico": "outro"}, "Outro"),
    ({"fornecedor_id": "f-velho"}, "empresa"), ({"data_fim": "2026-12-01"}, "fim vem antes"),
    ({"data_inicio": "2026-11-20"}, "7 dias atrás"), ({"data_fim": "2027-12-12"}, "180 dias"),
])
def test_criar_recusa(serv, mais, frase):
    with pytest.raises(S.Invalido) as e:
        _novo(serv, **mais)
    assert frase in e.value.frase


def test_o_servico_vai_cifrado_e_o_livro_nasce_vazio(serv):
    assert serv.g.estado["abas"].get(T.ABA_SERVICOS) in (None, [])
    assert T.ABA_SERVICOS in leitura._COLUNAS_DO_CODIGO and T.coluna_cifrada(T.ABA_SERVICOS, "empresa", "text")
    assert not T.coluna_cifrada(T.ABA_SERVICOS, "os_link", "text") and not T.coluna_cifrada(T.ABA_SERVICOS, "status", "text")
    assert Cofre is not None


# ── o terceiro pelo link ────────────────────────────────────────────────────────────────────────────────────────────
def test_o_link_do_servico_abre_com_a_conta_da_empresa(serv):
    _novo(serv)
    cli = serv.test_client()
    assert "Serviço 1" in cli.get(_url(serv, "S1")).get_data(as_text=True)
    assert cli.get(_url(serv, "S1").replace("/S1/", "/S2/")).status_code == 404       # o selo é do código
    cab = _passe(serv, cli, "S1")
    j = cli.get(_url(serv, "S1", "/dia"), headers=cab).get_json()
    assert j["os"]["tipo"] == "servico" and j["os"]["rotulo"] == "Serviço 1" and j["os"]["inicio"] == "2026-12-08"
    oss = cli.get("/t/sso/terceiro/oss", headers=cab).get_json()["oss"]
    assert oss[0]["rotulo"] == "Serviço 1" and oss[0]["tipo"] == "servico"


def test_o_servico_de_outra_empresa_nao_abre(serv):
    _novo(serv, fornecedor_id="f-z")
    cli = serv.test_client()
    _conta_y(serv, cli)
    r = cli.post(_url(serv, "S1", "/entrar"), headers=ORIGEM, json={"usuario": "empresa.y", "senha": "segredo-da-y"})
    assert r.status_code == 403


def test_antes_do_inicio_nao_recebe(serv):
    _novo(serv, data_inicio="2026-12-09")
    cli = serv.test_client()
    cab = _passe(serv, cli, "S1")
    r = cli.post(_url(serv, "S1", "/justificar"), headers=cab, json={"data": "2026-12-08", "motivo": "chuva"})
    assert r.status_code == 409 and "começa em 09/12" in r.get_json()["erro"]


def test_finalizar_pede_os_dias_fechados(serv):
    _novo(serv, data_inicio="2026-12-07")
    cli = serv.test_client()
    cab = _passe(serv, cli, "S1")
    r = cli.post(_url(serv, "S1", "/finalizar"), headers=cab, json={})
    assert r.status_code == 409 and "nenhum dia com APR e RDO" in r.get_json()["erro"]
    serv.g.estado["abas"].setdefault("iv_presencas", []).append(
        {"id": "p1", "nome_completo": "Fulano de Tal", "cpf": "x", "status_aprovacao": "aprovado"})
    assert cli.post(_url(serv, "S1", "/apr"), headers=cab, json=_apr("Fulano de Tal")).status_code == 200
    _rdo(serv, "S1", "2026-12-08")
    r = cli.post(_url(serv, "S1", "/finalizar"), headers=cab, json={})
    assert r.status_code == 409 and "07/12: sem APR nem justificativa" in r.get_json()["erro"]
    assert cli.post(_url(serv, "S1", "/justificar"), headers=cab,
                    json={"data": "2026-12-07", "motivo": "chuva"}).status_code == 200
    r = cli.post(_url(serv, "S1", "/finalizar"), headers=cab, json={"texto": "  área toda roçada  "})
    assert r.status_code == 200, r.get_json()
    s = S.linha(serv.g.estado["abas"], "S1")
    assert s["status"] == "finalizado" and s["final_texto"] == "área toda roçada"
    r = cli.post(_url(serv, "S1", "/justificar"), headers=cab, json={"data": "2026-12-08", "motivo": "chuva"})
    assert r.status_code == 409 and "zeladoria está revisando" not in r.get_json()["erro"]
    assert "finalizado" in r.get_json()["erro"]
    assert S.periodo_real(osg.dias(osg.trabalho(serv.radar, serv.g.estado["abas"], "S1"),
                                   *(osg.registros(serv.g.estado["abas"], "S1")[k] for k in ("apr", "rdo", "epi", "eventos")),
                                   HOJE)) == (date(2026, 12, 8), date(2026, 12, 8))


def test_a_zeladoria_devolve_e_o_terceiro_ve_o_motivo(serv):
    _novo(serv)
    s = S.linha(serv.g.estado["abas"], "S1")
    serv.g.aplicar([S._upsert({**s, "status": "finalizado", "finalizado_em": AGORA.isoformat()})],
                   {"email": "t", "status": "aprovado"}, serv.g.estado["versao"], interno=True)
    with pytest.raises(S.Invalido):
        S.devolver(serv.g, "S1", "", "zeladoria@exemplo.test")
    S.devolver(serv.g, "S1", "falta a foto da área sul", "zeladoria@exemplo.test")
    cli = serv.test_client()
    j = cli.get(_url(serv, "S1", "/dia"), headers=_passe(serv, cli, "S1")).get_json()
    assert j["os"]["aberta"] and j["os"]["devolvido_motivo"] == "falta a foto da área sul"


def test_a_os_do_fracttal_nao_se_cria_duas_vezes(serv):
    _novo(serv)
    s = S.linha(serv.g.estado["abas"], "S1")
    serv.g.aplicar([S._upsert({**s, "status": "finalizado"})], {"email": "t", "status": "aprovado"},
                   serv.g.estado["versao"], interno=True)
    S.reservar_os(serv.g, "S1", "z", date(2026, 12, 8), date(2026, 12, 9))
    with pytest.raises(S.Invalido) as e:
        S.reservar_os(serv.g, "S1", "z", date(2026, 12, 8), date(2026, 12, 9))
    assert "já está sendo criada" in e.value.frase
    S.os_falhou(serv.g, "S1", "z", "O Fracttal recusou")
    S.reservar_os(serv.g, "S1", "z", date(2026, 12, 8), date(2026, 12, 9))     # com o erro, tenta de novo
    S.os_criada(serv.g, "S1", "z", "20001", "999")
    assert osg.trabalho(serv.radar, serv.g.estado["abas"], "S1")["status"] == "concluido"
    with pytest.raises(S.Invalido):
        S.cancelar(serv.g, "S1", "x", "z")
