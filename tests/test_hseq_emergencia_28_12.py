"""A ficha de emergência na mão da Segurança (28/12/2026). Levi: "criar um campo ali na parte de segurança, onde a pessoa possa
alterar informações, adicionar, vindo dela". O que estes testes seguram: só a Segurança e o administrador editam; abrir e salvar
sem mexer não muda nada; o que ela corrigiu vence a planilha enviada depois; o dado que faria o COS ligar errado é recusado e
volta com o que ela escreveu; ninguém grava por cima da correção de outro. Dados inventados."""
import json

import pytest
from test_campo_visao import banco  # noqa: F401  (fixture)
from test_emergencia_28_12 import BOA, _planilha, _tres, dados  # noqa: F401  (fixture)
from test_inicio_usinas_14_12 import CHEFE, PESSOA, _base, _cliente

from nexus.cadastro import emergencia as E
from nexus.hseq import emergencia as EMG

URL = "/t/hseq/emergencia"


@pytest.fixture
def chefe(app, dados):      # noqa: F811
    with app.app_context():
        E.gravar(_planilha(*_tres()), CHEFE, _base())
    return _cliente(app, usuario=CHEFE, admin=True)


def _ficha(app, uid=1):
    with app.app_context():
        return E.uma(uid, _base())


def _form(app, uid=1, **muda):
    f, versao = _ficha(app, uid)
    v = dict(EMG.valores(f), versao=versao, **muda)
    v["pipa_nome"], v["pipa_tel"] = map(list, zip(*(v.pop("pipa") + [("", "")])))
    return v


def test_abrir_e_salvar_sem_mexer_nao_muda_nada(app, chefe):
    for uid in (1, 2, 3):
        f, _v = _ficha(app, uid)
        novo = EMG.do_formulario(EMG.valores(f), f)
        assert {q: E.bloco(f, q) for q in E.BLOCOS} == novo
    versao = _ficha(app)[1]
    r = chefe.post(f"{URL}/1", data=_form(app))
    assert r.status_code == 303 and "Nada+mudou" in r.headers["Location"] and _ficha(app)[1] == versao


def test_a_correcao_grava_aparece_na_janela_e_vence_a_planilha(app, chefe):
    antes = _ficha(app)[0]
    r = chefe.post(f"{URL}/1", data=_form(app, hospital_tel="17 3000 0099, 0800 700 1234", hospital_nota="Ramal 9"))
    assert r.status_code == 303 and "Hospital" in r.headers["Location"]
    f = _ficha(app)[0]
    assert f["hospital"]["tel"] == ["1730000099", "08007001234"] and list(f["mao"]) == ["hospital"]
    assert f["bombeiros"] == antes["bombeiros"] and f["hospital"]["km"] == 0.8
    j = chefe.get("/t/emergencia").get_json()
    x = next(x for x in j["fichas"] if x["id"] == 1)
    assert x["hospital"]["tel"][0] == "1730000099" and x["seg"] and j["editar"] is True
    # a planilha enviada depois muda o resto e não desfaz o hospital dela
    with app.app_context():
        nova = _planilha(dict(BOA, **{"Hospital - Telefone": "+55 17 3000-0001", "Endereço UFV": "Outro acesso"}), *_tres()[1:])
        assert E.conferir(nova, _base())["da_seguranca"]
        E.gravar(nova, CHEFE, _base())
    f = _ficha(app)[0]
    assert f["hospital"]["tel"][0] == "1730000099" and f["end"] == "Outro acesso"
    # e a usina que sai da planilha com dado dela não sai do livro
    with app.app_context():
        res = E.gravar(_planilha(*_tres()[1:]), CHEFE, _base())
    assert not res["saem"] and _ficha(app)[0]["hospital"]["tel"][0] == "1730000099"


def test_a_usina_sem_ficha_pode_ser_preenchida(app, dados):      # noqa: F811
    with app.app_context():
        E.gravar(_planilha(*_tres()[1:]), CHEFE, _base())
    c = _cliente(app, usuario=CHEFE, admin=True)
    assert EMG.pendencias({"hospital": None}) == ["sem_ficha"]
    r = c.post(f"{URL}/1", data=_form(app, hospital_nome="Hospital Novo", hospital_tel="(17) 3000-0055", coord="-20,5 -49,05"))
    f = _ficha(app)[0]
    assert r.status_code == 303 and f["hospital"]["nome"] == "Hospital Novo" and (f["lat"], f["lon"]) == (-20.5, -49.05)
    assert f["id_bd"] == "UFV-901" and set(f["mao"]) == {"hospital", "local"}


@pytest.mark.parametrize("muda, diz", [
    ({"hospital_tel": "3000-0001"}, "não reconheci o telefone"), ({"upa_nome": "", "upa_tel": "(17) 3000-0001"}, "informe o nome"),
    ({"hospital_tel": "(17) 3000-0001 ramal 5"}, "observação"), ({"coord": "20.5, 49.05"}, "sinal de menos"),
    ({"coord": "-20.5"}, "latitude e a longitude"), ({"policia_km": "perto"}, "número em km")])
def test_o_que_faria_ligar_errado_e_recusado_e_volta_escrito(app, chefe, muda, diz):
    versao = _ficha(app)[1]
    r = chefe.post(f"{URL}/1", data=_form(app, **muda, bombeiros_nota="o que eu escrevi"))
    t = r.get_data(as_text=True)
    assert r.status_code == 422 and diz in t and "o que eu escrevi" in t and _ficha(app)[1] == versao


def test_ninguem_grava_por_cima_da_correcao_de_outro(app, chefe):
    velho = _form(app, hospital_nota="a minha")
    velho["versao"] = "2026-01-01T00:00:00Z"
    r = chefe.post(f"{URL}/1", data=velho)
    assert r.status_code == 422 and "alterada depois que você a abriu" in r.get_data(as_text=True)
    assert _ficha(app)[0]["hospital"]["nota"] == ""


def test_a_distancia_do_lugar_antigo_nao_fica_no_novo(app, chefe):
    f = _ficha(app)[0]
    v = EMG.valores(f)
    assert EMG.do_formulario(dict(v, hospital_nome="Hospital de TESTE"), f)["hospital"]["km"] == 0.8
    assert EMG.do_formulario(dict(v, hospital_nome="Outro", hospital_end="Rua Dois, 2"), f)["hospital"]["km"] is None
    assert EMG.do_formulario(dict(v, hospital_nome="Outro", hospital_end="Rua Dois, 2", hospital_km="3,4"), f)["hospital"]["km"] == 3.4


def test_quem_nao_e_da_seguranca_nao_edita(app, chefe):
    c = _cliente(app, usuario=PESSOA)
    assert c.get(f"{URL}/1").status_code in (302, 403) and c.post(f"{URL}/1", data=_form(app)).status_code in (302, 403)
    assert c.get("/t/emergencia").get_json()["editar"] is False
    assert chefe.post(f"{URL}/1", data=_form(app), headers={"Origin": "https://outro.exemplo"}).status_code == 403


def test_a_lista_filtra_pelo_que_falta(app, chefe):
    t = chefe.get(URL).get_data(as_text=True)
    assert "Posto no lugar do hospital" in t and "Sem hospital" in t and f'href="{URL}/1"' in t
    um = chefe.get(URL + "?f=posto").get_data(as_text=True)
    assert f'href="{URL}/2"' in um and f'href="{URL}/3"' not in um
    assert f'href="{URL}/1"' in chefe.get(URL + "?q=hospital+de+teste").get_data(as_text=True)


def test_o_banco_segue_recebendo_tudo_cifrado(app, chefe, dados):      # noqa: F811
    chefe.post(f"{URL}/1", data=_form(app, hospital_nome="Hospital Segredo", hospital_tel="(17) 3000-0077"))
    from nexus.dados import livros
    with app.app_context():
        linhas = json.dumps(livros.ler(*E._banco(), E.LIVRO, E.ABA), default=str)
    assert "Segredo" not in linhas and "30000077" not in linhas and "mao" not in linhas
