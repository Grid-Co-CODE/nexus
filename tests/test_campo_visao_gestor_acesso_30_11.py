"""Visão do gestor, quem vê (Usinas 360° > Visão do gestor, 30/11/2026; `nexus/torres/campo/gestor_tela.py` e o gancho
em `nexus/auth/setor_telas.py::acesso`).

Levi, 30/11/2026: "só vai aparecer para administradores e gestores de contrato". Não há setor de gestor de contrato: a
pessoa é gestora quando é o `gestor_contrato_id` de alguma usina MOBILIZADA do cadastro. O que estes testes seguram: o
administrador vê; o gestor do cadastro vê e ganha o item do menu (mesmo sem setor); quem não é gestor leva 403 com a
regra; o cliente nunca; e o gestor só de usina não mobilizada não vê. O cadastro é dublado (`visao._Base`): nome de
mentira, nada vai ao banco nem ao Fracttal."""
import pytest
from test_campo_visao import banco  # noqa: F401  (fixture)
from test_setor_telas import ANA, CAIO, _como, setores  # noqa: F401  (fixtures)

from nexus.auth import setor_telas as ST
from nexus.campo import visao
from nexus.torres.campo import gestor_tela as GT

URL = "/t/campo/gestor"
REGRA = "A Visão do gestor é dos administradores e dos gestores de contrato do cadastro"
GESTOR = "gestora@exemplo.test"
PID = 77


class _BaseFalsa:
    """O cadastro de mentira: a pessoa 77 é gestora de contrato da usina 1 (mobilizada); a 88, só da usina 2 (que NÃO
    está mobilizada). O e-mail da gestora acha a 77; o do Caio acha a 88."""
    mobilizadas = {1: {"usina_id": 1, "gestor_contrato_id": PID}}
    por_id = {1: {"usina_id": 1, "gestor_contrato_id": PID}, 2: {"usina_id": 2, "gestor_contrato_id": 88}}

    def pessoa_do_login(self, email, nome=""):
        return {GESTOR: PID, CAIO: 88, ANA: 55}.get(email)

    def nome_da_pessoa(self, pid, papel="Pessoa"):
        return {PID: "Gestora Teste"}.get(pid) or f"{papel} {pid}"


@pytest.fixture(autouse=True)
def _cadastro(monkeypatch):
    monkeypatch.setattr(visao, "_Base", _BaseFalsa)


def test_o_administrador_ve(logado):
    r = logado.get(URL)
    assert r.status_code == 200
    assert "Visão do gestor" in r.get_data(as_text=True)


def test_o_gestor_do_cadastro_ve_e_ganha_o_item_do_menu(app, setores):
    c = _como(app, GESTOR)             # sem setor nenhum: o portão por setor está ligado
    r = c.get(URL)
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "Visão do gestor" in html and "Gestora Teste" in html
    with app.test_request_context(URL):
        from flask import session
        session["logado"], session["admin"] = True, False
        session["usuario"] = {"email": GESTOR, "nome": "Gestora Teste", "perfil": ""}
        assert "campo/gestor" in ST.acesso()["telas"]
    # o item do menu aparece em outra página da torre
    assert 'href="/t/campo/gestor"' in c.get("/t/campo/responsaveis").get_data(as_text=True) or \
        'href="/t/campo/gestor"' in html


def test_quem_nao_e_gestor_leva_403_com_a_regra(app, setores):
    c = _como(app, ANA)                # da Performance, mas gestora de nada
    r = c.get(URL)
    assert r.status_code == 403
    assert REGRA in r.get_data(as_text=True)


def test_o_cliente_nunca(app, setores):
    c = _como(app, GESTOR)             # até quem é gestor: a sessão de cliente nunca vê
    with c.session_transaction() as s:
        s["via"] = "cliente"
    r = c.get(URL)
    assert r.status_code in (403, 404) or "Visão do gestor" not in r.get_data(as_text=True)
    with app.test_request_context(URL):
        from flask import session
        session["logado"], session["admin"], session["via"] = True, False, "cliente"
        session["usuario"] = {"email": GESTOR, "nome": "", "perfil": ""}
        assert GT.quem_ve_o_gestor()["pode"] is False
        assert "campo/gestor" not in ST.acesso()["telas"]


def test_gestor_so_de_usina_nao_mobilizada_nao_ve(app, setores):
    c = _como(app, CAIO)               # gestor da usina 2, que não está mobilizada
    assert c.get(URL).status_code == 403
    with app.test_request_context(URL):
        from flask import session
        session["logado"], session["admin"] = True, False
        session["usuario"] = {"email": CAIO, "nome": "", "perfil": ""}
        assert "campo/gestor" not in ST.acesso()["telas"]
        q = GT.quem_ve_o_gestor()
        assert q["pode"] is False and REGRA in q["aviso"]
