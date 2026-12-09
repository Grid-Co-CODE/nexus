"""Contas das empresas (07/12/2026, `nexus/torres/zeladoria/contas_terceiros.py`): a zeladoria gera o link de senha de
cada empresa terceira do Radar, manda pelo WhatsApp, desativa e reativa. Banco falso, Radar falso; empresas fictícias."""
import pytest
from test_setor_telas import ANA, _como, _sem_copias, setores  # noqa: F401 — o portão por setor

from nexus.sso import contas as C
from nexus.sso import osg_rotas as O
from tests.test_sso_api import banco, sso  # noqa: F401 — as fixtures do SSO
from tests.test_zeladoria_seguranca_os import MESMO, _conta_y, mural  # noqa: F401 — o Radar e o SSO do mural

URL = "/t/zeladoria/os-campo/contas"


@pytest.fixture
def contas(mural):
    r = O._radar()
    r["fornecedores"][0]["telefone"] = "(11) 90000-0000"
    r["fornecedores"].append({"id": "f-w", "empresa": "Empresa W", "excluido": False})     # sem OS aberta
    r["fornecedores"].append({"id": "f-x", "empresa": "Empresa Velha", "excluido": True})  # excluída no Radar
    return mural


def test_a_lista_traz_quem_tem_os_aberta_primeiro(contas, logado):
    html = logado.get(URL).get_data(as_text=True)
    assert html.index("Empresa Y") < html.index("Empresa W") and html.index("Empresa Z") < html.index("Empresa W")
    assert "Empresa Velha" not in html
    assert "Gerar link de acesso" in html


def test_o_link_aparece_uma_vez_com_o_whatsapp(contas, logado):
    r = logado.post(URL + "/link", headers=MESMO, data={"fornecedor": "f-y"})
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "/t/sso/conta/" in html and "https://wa.me/5511900000000" in html
    assert "Link de acesso · Empresa Y" in html
    assert "/t/sso/conta/" not in logado.get(URL).get_data(as_text=True)          # não fica guardado na página
    assert C.situacao(C.conta_do_fornecedor(contas.g.estado["abas"], "f-y")) == "link"
    html = logado.post(URL + "/link", headers=MESMO, data={"fornecedor": "f-z"}).get_data(as_text=True)
    assert "Sem telefone no Radar" in html and "wa.me" not in html


def test_com_a_senha_criada_o_link_e_de_senha_nova(contas, logado):
    _conta_y(contas, contas.test_client())
    html = logado.get(URL).get_data(as_text=True)
    assert "empresa.y" in html and "Link de senha nova" in html
    html = logado.post(URL + "/link", headers=MESMO, data={"fornecedor": "f-y"}).get_data(as_text=True)
    assert "Link de senha nova · Empresa Y" in html


def test_desativar_e_reativar(contas, logado):
    _conta_y(contas, contas.test_client())
    cid = C.conta_do_fornecedor(contas.g.estado["abas"], "f-y")["id"]
    r = logado.post(URL + "/ativa", headers=MESMO, data={"conta": cid, "ativa": "0"})
    assert r.status_code == 303 and r.headers["Location"].endswith("ok=desativada")
    assert C.situacao(C.conta_por_id(contas.g.estado["abas"], cid)) == "desativada"
    html = logado.get(URL + "?ok=desativada").get_data(as_text=True)
    assert "Conta desativada." in html and "Reativar" in html and "Link de senha nova" not in html
    logado.post(URL + "/ativa", headers=MESMO, data={"conta": cid, "ativa": "1"})
    assert C.situacao(C.conta_por_id(contas.g.estado["abas"], cid)) == "ativa"


def test_fornecedor_que_nao_existe_e_recusado(contas, logado):
    r = logado.post(URL + "/link", headers=MESMO, data={"fornecedor": "f-x"})
    assert r.status_code == 400 and "/t/sso/conta/" not in r.get_data(as_text=True)


def test_pedido_de_outro_site_e_recusado(contas, logado):
    r = logado.post(URL + "/link", headers={"Origin": "https://malicioso.test"}, data={"fornecedor": "f-y"})
    assert r.status_code == 403 and C.conta_do_fornecedor(contas.g.estado["abas"], "f-y") is None


def test_quem_nao_tem_a_tela_recebe_403(contas, setores):
    c = _como(contas, ANA)                       # setor Performance, sem a tela
    assert c.get(URL).status_code == 403
    assert c.post(URL + "/link", headers=MESMO, data={"fornecedor": "f-y"}).status_code == 403


def test_os_em_campo_marca_a_empresa_sem_conta_e_leva_as_contas(contas, logado):
    html = logado.get("/t/zeladoria/os-campo").get_data(as_text=True)
    assert "Contas do App" in html and html.count(">Sem conta</a>") == 2
    _conta_y(contas, contas.test_client())
    html = logado.get("/t/zeladoria/os-campo").get_data(as_text=True)
    assert html.count(">Sem conta</a>") == 1
    assert "usuário e a senha da empresa" in html and "CPF" not in html


def test_excluir_a_conta_volta_a_empresa_a_sem_conta(contas, logado):
    """09/12/2026 (Levi): a conta de teste se exclui pela tela; a empresa volta a Sem conta e pode ganhar link novo."""
    _conta_y(contas, contas.test_client())
    cid = C.conta_do_fornecedor(contas.g.estado["abas"], "f-y")["id"]
    assert logado.post(URL + "/excluir", headers={"Origin": "https://malicioso.test"}, data={"conta": cid}).status_code == 403
    r = logado.post(URL + "/excluir", headers=MESMO, data={"conta": cid})
    assert r.status_code == 303 and r.headers["Location"].endswith("ok=excluida")
    assert C.conta_do_fornecedor(contas.g.estado["abas"], "f-y") is None
    html = logado.get(URL + "?ok=excluida").get_data(as_text=True)
    assert "Conta excluída." in html and "empresa.y" not in html
    assert logado.post(URL + "/excluir", headers=MESMO, data={"conta": cid}).status_code == 400   # já não existe


def test_a_empresa_a_pessoa_e_o_tipo_em_colunas_com_filtros(contas, logado):
    r = O._radar()
    r["fornecedores"][-2].update({"tipo": "Primarizado", "contato": "Pessoa Ficticia W"})      # a Empresa W
    html = logado.get(URL).get_data(as_text=True)
    assert "zo-numeros" not in html and '<td data-rot="Pessoa">Pessoa Ficticia W</td>' in html and ">Primarizado</span>" in html
    html = logado.get(URL + "?tipo=Primarizado").get_data(as_text=True)
    assert "Empresa W" in html and "Empresa Y" not in html
    _conta_y(contas, contas.test_client())
    html = logado.get(URL + "?conta=com").get_data(as_text=True)
    assert "Empresa Y" in html and "Empresa W" not in html and "Empresa Z" not in html
