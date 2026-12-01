"""Visão do gestor, quem vê (Usinas 360° > Visão do gestor, 30/11/2026; `nexus/torres/campo/gestor_tela.py`, a lista pronta
em `nexus/campo/gestores.py` e o gancho em `nexus/auth/setor_telas.py::acesso`).

Levi, 30/11/2026: "só vai aparecer para administradores e gestores de contrato". Não há setor de gestor de contrato: a
pessoa é gestora quando o e-mail do login é EXATAMENTE o da ficha do `gestor_contrato_id` de uma usina MOBILIZADA do
cadastro (nunca pelo nome). O que estes testes seguram: o administrador vê; o gestor do cadastro vê e ganha o item do menu
(mesmo sem setor, e sem ganhar o resto do Nexus); quem não é gestor leva 403 com a regra; o cliente (sessão e Modo cliente)
nunca; gestor só de usina não mobilizada, ou só pelo nome, ou sem e-mail, não vê; a marca de setor em Base → Acessos não
dá a tela. O cadastro é dublado nos livros (`visao._livro`), com as fichas cifradas como no banco: nomes de mentira."""
import json

import pytest
from test_campo_visao import CHAVE_CADASTRO, banco  # noqa: F401  (fixture)
from test_setor_telas import ANA, CAIO, _como, _salvar, setores  # noqa: F401  (fixtures)

from nexus.auth import setor_telas as ST
from nexus.cadastro import setor_ids as SID
from nexus.cadastro.cifra import Cofre
from nexus.campo import gestores, visao
from nexus.torres.campo import gestor_tela as GT

URL = "/t/campo/gestor"
REGRA = "A Visão do gestor é dos administradores e dos gestores de contrato do cadastro"
GESTOR = "gestora@exemplo.test"
NOME = "Gestora Teste"
PID = 77


def _ficha(pid, nome, email):
    return {"pessoa_id": pid, "excluido": "não", "sensivel_cifrado": Cofre(CHAVE_CADASTRO).cifrar(
        json.dumps({"nome": nome, "nome_padrao": nome, "email": email}), f"banco/pessoas/{pid}")}


def _usina(uid, gestor, mobilizada=True):
    return {"usina_id": uid, "nome": f"U{uid}", "status": "OPERAÇÃO", "excluido": "não", "gestor_contrato_id": gestor,
            "data_mobilizacao": "2020-01-01" if mobilizada else ""}


# a 77 é gestora da usina 1 (mobilizada); a 88 (Caio), só da 2 (NÃO mobilizada); a 55 (Ana) não é gestora de nada; a 66
# tem outro e-mail e é gestora de uma usina mobilizada: o login pelo NOME da 77 não vale
LIVROS = {"usinas": [_usina(1, PID), _usina(2, 88, mobilizada=False), _usina(3, 66)],
          "pessoas": [_ficha(PID, NOME, GESTOR), _ficha(88, "Caio Teste", CAIO), _ficha(55, "Ana Teste", ANA),
                      _ficha(66, "Outra Pessoa", "outra@exemplo.test")]}


@pytest.fixture(autouse=True)
def _cadastro(app, monkeypatch):
    monkeypatch.setattr(visao, "_livro", lambda nome, aba=None: LIVROS.get(aba, []))
    app.config["NEXUS_CHAVE_CADASTRO"] = CHAVE_CADASTRO
    gestores.esquecer()
    yield
    gestores.esquecer()


def _menu(html):
    return 'href="/t/campo/gestor"' in html


def _contexto(email, nome="", admin=False, **extra):
    from flask import session
    session["logado"], session["admin"] = True, admin
    session["usuario"] = {"email": email, "nome": nome, "perfil": ""}
    session.update(extra)


def test_o_administrador_ve(logado):
    r = logado.get(URL)
    assert r.status_code == 200
    assert "Visão do gestor" in r.get_data(as_text=True)


def test_o_gestor_do_cadastro_ve_e_ganha_o_item_do_menu(app, setores):
    c = _como(app, GESTOR)             # sem setor nenhum: o portão por setor está ligado
    r = c.get(URL)
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "Visão do gestor" in html
    assert _menu(html)                                   # o item do menu, na própria página da casca
    with app.test_request_context(URL):
        _contexto(GESTOR, NOME)
        assert ST.acesso()["telas"] == {"campo/gestor"}
    # e quem não é gestor não ganha o item (a Ana é da Performance, gestora de nada)
    assert not _menu(_como(app, ANA).get("/t/campo/responsaveis").get_data(as_text=True))


def test_quem_nao_e_gestor_leva_403_com_a_regra(app, setores):
    r = _como(app, ANA).get(URL)       # da Performance, mas gestora de nada
    assert r.status_code == 403
    assert REGRA in r.get_data(as_text=True)


def test_o_cliente_nunca(app, setores, monkeypatch):
    from nexus.auth import clientes
    monkeypatch.setattr(clientes, "conta_ativa", lambda *a, **k: True)
    c = _como(app, GESTOR)             # até quem é gestor: a sessão de cliente nunca vê
    with c.session_transaction() as s:
        s.update(via="cliente", cliente_id=1, cliente_ate=4102444800)
    assert c.get(URL).status_code == 403
    with app.test_request_context(URL):
        _contexto(GESTOR, NOME, via="cliente")
        assert GT.quem_ve_o_gestor()["pode"] is False


def test_o_modo_cliente_do_administrador_nunca(app, logado):
    with logado.session_transaction() as s:        # a senha de administrador (sem `usuario`) no Modo cliente
        s["modo_cliente"] = {"id": 1, "nome": "Cliente Teste"}
    assert logado.get(URL).status_code == 403
    with app.test_request_context(URL):
        _contexto(GESTOR, NOME, admin=True, modo_cliente={"id": 1, "nome": "Cliente Teste"})
        assert GT.quem_ve_o_gestor()["pode"] is False


def test_gestor_so_de_usina_nao_mobilizada_nao_ve(app, setores):
    assert _como(app, CAIO).get(URL).status_code == 403
    with app.test_request_context(URL):
        _contexto(CAIO, "Caio Teste")
        assert "campo/gestor" not in ST.acesso()["telas"]
        q = GT.quem_ve_o_gestor()
        assert q["pode"] is False and REGRA in q["aviso"]


def test_so_vale_o_email_da_ficha_nunca_o_nome(app, setores):
    # o nome é o de uma gestora do cadastro, o e-mail não está em ficha nenhuma
    c = _como(app, "desconhecido@exemplo.test")
    with c.session_transaction() as s:
        s["usuario"] = {"email": "desconhecido@exemplo.test", "nome": NOME, "perfil": ""}
    assert c.get(URL).status_code == 403
    with app.test_request_context(URL):
        _contexto("desconhecido@exemplo.test", NOME)
        assert "campo/gestor" not in ST.acesso()["telas"]
        assert GT.quem_ve_o_gestor()["pode"] is False
    # sem e-mail na sessão, nunca
    with app.test_request_context(URL):
        _contexto("", NOME)
        assert GT.quem_ve_o_gestor()["pode"] is False
    assert gestores.gestor_do_login(app, "", esperar=True) is None and gestores.gestor_do_login(app, None) is None
    assert gestores.gestor_do_login(app, GESTOR.upper(), esperar=True)["pessoa_id"] == PID      # caixa não importa


def test_a_lista_fria_responde_nao_sem_esperar_o_banco(app, monkeypatch):
    lido = []
    monkeypatch.setattr(visao, "_livro", lambda nome, aba=None: lido.append(aba) or [])
    app.config["TESTING"] = False                   # como em produção: a montagem vai por trás, o portão não espera
    monkeypatch.setattr(gestores.threading, "Thread",
                        lambda **kw: type("T", (), {"start": lambda self: lido.append("fundo")})())
    assert gestores.gestor_do_login(app, GESTOR) is None
    assert lido == ["fundo"]                         # o banco não foi lido no pedido; a montagem foi pedida por trás
    assert gestores.gestor_do_login(app, GESTOR) is None and lido == ["fundo"]     # e não se repete de imediato


def test_o_gestor_sem_setor_nao_ganha_o_resto_do_nexus(app, setores):
    c = _como(app, GESTOR)
    for caminho in ("/", "/t/campo/pt/qualquer"):
        r = c.get(caminho)
        assert r.status_code == 403 and "Sem setor" in r.get_data(as_text=True), caminho
    r = c.get("/t/campo/pt/qualquer", headers={"Sec-Fetch-Dest": "empty"})
    assert r.status_code == 403 and r.get_json()["erro"].startswith("Sem setor")
    assert c.get(URL).status_code == 200
    # as ações /os/_nexus/* (a rota tem a régua dela antes do portão): o portão, direto, também recusa o gestor sem setor
    for caminho in ("/os/_nexus/pt/1/decidir", "/t/campo/pt/qualquer"):
        with app.test_request_context(caminho):
            _contexto(GESTOR, NOME)
            resposta = ST.portao()
            assert resposta is not None and resposta[1] == 403, caminho


def test_a_marca_do_setor_nao_da_a_tela_a_quem_nao_e_gestor(app, setores, logado):
    assert _salvar(logado, SID.PERFORMANCE, ["campo/gestor", "cos/mesa"]).status_code == 303
    c = _como(app, ANA)
    html = c.get("/t/cos/mesa").get_data(as_text=True)
    assert 'href="/t/cos/mesa"' in html and not _menu(html)           # a marca valeu para o resto, não para esta
    r = c.get(URL)
    assert r.status_code == 403 and REGRA in r.get_data(as_text=True)


# revisão final, 01/12/2026: o portão só deixava passar `torre_campo.gestor`; a gaveta, o ofensor e os dois relatórios do
# gestor sem setor caíam em "Sem setor" mesmo com a rota dele já conferindo `quem_ve_o_gestor()`
SUBROTAS = ("/t/campo/gestor/semana?w=2026-W49", "/t/campo/gestor/ofensor/1", "/t/campo/gestor/relatorio.pdf",
            "/t/campo/gestor/relatorio.xlsx")


def test_o_gestor_sem_setor_abre_as_subrotas_da_propria_tela(app, setores):
    c = _como(app, GESTOR)
    for caminho in SUBROTAS:
        r = c.get(caminho)
        assert r.status_code != 403, (caminho, r.get_data(as_text=True)[:200])


def test_quem_nao_e_gestor_e_sem_setor_leva_403_com_a_regra_nas_subrotas(app, setores):
    c = _como(app, "ninguem@exemplo.test")
    for caminho in SUBROTAS:
        r = c.get(caminho)
        assert r.status_code == 403 and REGRA in r.get_data(as_text=True), caminho


def test_o_gancho_dos_gestores_que_falha_nao_derruba_o_acesso_do_setor(app, setores, monkeypatch):
    def quebra(*a, **k):
        raise RuntimeError("banco fora")
    monkeypatch.setattr(gestores, "gestor_do_login", quebra)
    with app.test_request_context(URL):
        _contexto(ANA, "Ana Teste")
        a = ST.acesso()
        # a Ana segue com as telas do setor dela (Performance); só não ganha a do gestor
        assert a["setor"] is not None and a["telas"] and "campo/gestor" not in a["telas"]
        assert not a["erro"]


def test_a_montagem_que_nao_parte_nao_trava_a_lista_para_sempre(app, monkeypatch):
    app.config["TESTING"] = False

    class _T:
        def __init__(self, **kw): pass
        def start(self): raise RuntimeError("sem threads")
    monkeypatch.setattr(gestores.threading, "Thread", _T)
    monkeypatch.setattr(gestores, "RECARGA_S", 0)
    gestores.gestor_do_login(app, GESTOR)            # não levanta e deixa de estar "montando"
    assert gestores._ESTADO["montando"] is False
