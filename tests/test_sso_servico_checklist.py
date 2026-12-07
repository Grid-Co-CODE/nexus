"""O checklist do serviço de zeladoria pelo link do terceiro (07/12/2026; Levi: "O terceiro, pelo link"). A inspeção
inicial antes do 1º RDO, o fechamento no Finalizar, a foto só com avaria e o RDO com 5 a 10 fotos. Banco falso, Radar
falso, relógio parado; empresas e usinas fictícias."""
import uuid

from nexus.sso import checklist as K
from nexus.sso import servicos as S
from tests.test_sso_api import banco, sso  # noqa: F401 — as fixtures do SSO
from tests.test_sso_checklist import BASE, TEMA
from tests.test_sso_osg_conta import AGORA, ORIGEM, _apr, _aprovar, _conta_y, conta  # noqa: F401
from tests.test_sso_servicos import HOJE, _passe, _rdo, _url, serv  # noqa: F401

FOTO_URL = "http://localhost/t/sso/storage/v1/object/public/diario-midia/osg/S1/checklist/{}.jpg"


def _foto(n=1):
    return {"name": f"{n}.jpg", "url": FOTO_URL.format(n), "path": f"osg/S1/checklist/{n}.jpg"}


def _novo(app, ck=True, **mais):
    dados = {"usina_id": "u1", "servico": "limpeza_modulos", "fornecedor_id": "f-y", "data_inicio": "2026-12-08",
             "data_fim": "2026-12-12", **mais}
    checklist = K.do_tema("mod_pre", "Módulos — inspeção inicial (pré-lavagem)", TEMA, BASE) if ck else None
    return S.criar(app.g, app.radar, dados, "zeladoria@exemplo.test", hoje=HOJE, checklist=checklist)


INICIAL = {"0": {"valor": "08/12/2026 07:30"}, "1": {"valor": "1"}, "2": {"valor": "Sem danos"},
           # a 2ª foto com a assinatura de 12 h que o envio devolve para a miniatura: vai ao banco sem ela
           "3": {"valor": "2", "fotos": [_foto(1), {**_foto(2), "url": _foto(2)["url"] + "?a=assinatura"}]},
           "4": {"valor": "1"}, "5": {"valor": "Inteira"}}


def _rdo_fotos(n):
    return [{"name": f"r{i}.jpg", "path": f"osg/S1/2026-12-08/r{i}.jpg",
             "url": f"http://localhost/t/sso/storage/v1/object/public/diario-midia/osg/S1/2026-12-08/r{i}.jpg"}
            for i in range(n)]


def _com_apr(app, cli, cab):
    app.g.estado["abas"].setdefault("iv_presencas", []).append(
        {"id": "p1", "nome_completo": "Fulano de Tal", "cpf": "x", "status_aprovacao": "aprovado"})
    assert cli.post(_url(app, "S1", "/apr"), headers=cab, json=_apr("Fulano de Tal")).status_code == 200


def test_o_servico_guarda_a_copia_do_tema_e_o_link_mostra(serv):
    _novo(serv)
    s = S.linha(serv.g.estado["abas"], "S1")
    assert K.ler(s["checklist"])["tema"] == "mod_pre"
    cli = serv.test_client()
    j = cli.get(_url(serv, "S1", "/dia"), headers=_passe(serv, cli, "S1")).get_json()
    ck = j["os"]["checklist"]
    assert ck["nome"].startswith("Módulos") and ck["precisa_inicial"] is True and ck["inicial_em"] is None
    assert [i["momento"] for i in ck["itens"]].count("inicial") == 6 and ck["respostas"] == {}


def test_servico_sem_checklist_segue_como_antes(serv):
    _novo(serv, ck=False)
    cli = serv.test_client()
    j = cli.get(_url(serv, "S1", "/dia"), headers=_passe(serv, cli, "S1")).get_json()
    assert j["os"]["checklist"] is None


def test_a_inspecao_inicial_pelo_link(serv):
    _novo(serv)
    cli = serv.test_client()
    cab = _passe(serv, cli, "S1")
    url = _url(serv, "S1", "/checklist")
    r = cli.post(url, headers=cab, json={"momento": "inicial", "respostas": {**INICIAL, "3": {"valor": "2"}}})
    assert r.status_code == 400 and "foto do local da avaria" in r.get_json()["erro"]
    r = cli.post(url, headers=cab, json={"momento": "inicial", "respostas": INICIAL})
    assert r.status_code == 200, r.get_json()
    ck = K.ler(S.linha(serv.g.estado["abas"], "S1")["checklist"])
    assert ck["inicial_em"] and ck["respostas"]["3"]["fotos"] == [_foto(1), _foto(2)]
    assert ck["respostas"]["5"]["valor"] == "Inteira"
    r = cli.post(url, headers=cab, json={"momento": "inicial", "respostas": INICIAL})
    assert r.status_code == 409                                         # a inspeção inicial é uma vez


def test_foto_de_outra_os_nao_entra_no_checklist(serv):
    _novo(serv)
    cli = serv.test_client()
    cab = _passe(serv, cli, "S1")
    outra = {"name": "x.jpg", "path": "osg/S9/checklist/x.jpg",
             "url": "http://localhost/t/sso/storage/v1/object/public/diario-midia/osg/S9/checklist/x.jpg"}
    r = cli.post(_url(serv, "S1", "/checklist"), headers=cab,
                 json={"momento": "inicial", "respostas": {**INICIAL, "3": {"valor": "2", "fotos": [outra]}}})
    assert r.status_code == 400 and "não veio deste link" in r.get_json()["erro"]


def test_o_rdo_espera_a_inspecao_inicial_e_pede_5_a_10_fotos(serv):
    _novo(serv)
    cli = serv.test_client()
    cab = _passe(serv, cli, "S1")
    _com_apr(serv, cli, cab)
    linha = {"id": str(uuid.uuid4()), "avanco": "trecho", "fotos": _rdo_fotos(5)}
    r = cli.post(_url(serv, "S1", "/rdo"), headers=cab, json={"data": "2026-12-08", "linha": linha})
    assert r.status_code == 409 and "inspeção inicial" in r.get_json()["erro"]
    assert cli.post(_url(serv, "S1", "/checklist"), headers=cab,
                    json={"momento": "inicial", "respostas": INICIAL}).status_code == 200
    r = cli.post(_url(serv, "S1", "/rdo"), headers=cab, json={"data": "2026-12-08", "linha": {**linha, "fotos": _rdo_fotos(4)}})
    assert r.status_code == 400 and "5 a 10 fotos" in r.get_json()["erro"]
    r = cli.post(_url(serv, "S1", "/rdo"), headers=cab, json={"data": "2026-12-08", "linha": {**linha, "fotos": _rdo_fotos(11)}})
    assert r.status_code == 400 and "5 a 10 fotos" in r.get_json()["erro"]
    r = cli.post(_url(serv, "S1", "/rdo"), headers=cab, json={"data": "2026-12-08", "linha": linha})
    assert r.status_code == 200, r.get_json()


def test_finalizar_com_o_fechamento_do_checklist(serv):
    _novo(serv)
    cli = serv.test_client()
    cab = _passe(serv, cli, "S1")
    _com_apr(serv, cli, cab)
    _rdo(serv, "S1", "2026-12-08")
    url = _url(serv, "S1", "/finalizar")
    r = cli.post(url, headers=cab, json={"respostas": {}})
    assert r.status_code == 409 and "inspeção inicial" in r.get_json()["erro"]
    cli.post(_url(serv, "S1", "/checklist"), headers=cab, json={"momento": "inicial", "respostas": INICIAL})
    r = cli.post(url, headers=cab, json={"respostas": {"6": {"valor": "Lavagem de toda a usina"}}})
    assert r.status_code == 400 and "Registro fotográfico" in r.get_json()["erro"]
    r = cli.post(url, headers=cab, json={"respostas": {"6": {"valor": "Lavagem de toda a usina"},
                                                        "7": {"valor": "", "fotos": [_foto(3)]}}})
    assert r.status_code == 200, r.get_json()
    s = S.linha(serv.g.estado["abas"], "S1")
    ck = K.ler(s["checklist"])
    assert s["status"] == "finalizado" and s["final_texto"] == "Lavagem de toda a usina"
    assert ck["final_em"] and ck["respostas"]["7"]["valor"] == "1 foto(s) anexada(s)" and "0" in ck["respostas"]


def test_finalizar_sem_checklist_segue_com_o_texto(serv):
    _novo(serv, ck=False)
    cli = serv.test_client()
    cab = _passe(serv, cli, "S1")
    _com_apr(serv, cli, cab)
    _rdo(serv, "S1", "2026-12-08")
    r = cli.post(_url(serv, "S1", "/finalizar"), headers=cab, json={"texto": "área toda lavada"})
    assert r.status_code == 200 and S.linha(serv.g.estado["abas"], "S1")["final_texto"] == "área toda lavada"


def test_o_checklist_vai_cifrado():
    from nexus.sso import tabelas as T
    assert ("checklist", "jsonb") in T.COLUNAS_SERVICOS and T.coluna_cifrada(T.ABA_SERVICOS, "checklist", "jsonb")
    assert ("checklist", "jsonb") in T.COLUNAS_NOVAS[T.ABA_SERVICOS]
