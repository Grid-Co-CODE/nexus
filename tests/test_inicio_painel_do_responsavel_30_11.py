"""O responsável cai no Painel na 1ª abertura do Nexus (Levi, 30/11/2026: "toda vez que ele abrir o Nexus, ele vai direto
para o painel (...) só na primeira abertura, não precisa ser a cada atualização").

"Abrir o Nexus" = a 1ª página da aba do navegador ser o Início: toda página marca `sessionStorage["nexus.aberto"]`, e o
Início do responsável confere a marca ANTES de marcar. Quem não é responsável, o administrador pela senha (sem `usuario`)
e o cliente nunca são levados."""
import pytest

from conftest import SENHA_TESTE

REDIRECIONA = 'location.replace("/t/campo/responsaveis")'
MARCA = 'sessionStorage.setItem("nexus.aberto"'


def _entrar(cliente, usuario=True, via=None):
    assert cliente.post("/entrar", data={"senha": SENHA_TESTE}).status_code == 302
    with cliente.session_transaction() as s:
        if usuario:
            s["usuario"] = {"email": "beltrano@exemplo.test", "nome": "Beltrano Supervisor", "perfil": ""}
        if via:
            s["via"] = via
    return cliente


def _quem_e(monkeypatch, nome):
    from nexus.torres import campo
    monkeypatch.setattr(campo, "_responsavel_logado_pelo_cadastro", lambda: nome)


def test_o_inicio_do_responsavel_leva_ao_painel(cliente, monkeypatch):
    _quem_e(monkeypatch, "Beltrano Supervisor")
    html = _entrar(cliente).get("/").get_data(as_text=True)
    assert REDIRECIONA in html
    assert 'if (!sessionStorage.getItem("nexus.aberto"))' in html
    # a conferência vem ANTES da marca da casca: senão a marca já existiria quando ela perguntasse
    assert html.count(MARCA) == 2 and html.index(REDIRECIONA) < html.rindex(MARCA)


def test_o_inicio_de_quem_nao_e_responsavel_nao_redireciona(cliente, monkeypatch):
    _quem_e(monkeypatch, "")
    html = _entrar(cliente).get("/").get_data(as_text=True)
    assert REDIRECIONA not in html and MARCA in html


def test_o_administrador_pela_senha_nao_redireciona(cliente, monkeypatch):
    _quem_e(monkeypatch, "Beltrano Supervisor")
    html = _entrar(cliente, usuario=False).get("/").get_data(as_text=True)
    assert REDIRECIONA not in html and MARCA in html


def test_o_cliente_nao_redireciona(cliente, monkeypatch):
    _quem_e(monkeypatch, "Beltrano Supervisor")
    html = _entrar(cliente, via="cliente").get("/").get_data(as_text=True)
    assert REDIRECIONA not in html


def test_falha_no_calculo_nao_derruba_o_inicio(cliente, monkeypatch):
    from nexus.torres import campo

    def quebra():
        raise RuntimeError("cadastro fora")
    monkeypatch.setattr(campo, "_responsavel_logado_pelo_cadastro", quebra)
    r = _entrar(cliente).get("/")
    assert r.status_code == 200 and REDIRECIONA not in r.get_data(as_text=True)


def test_toda_pagina_marca_a_aba(cliente, monkeypatch):
    _quem_e(monkeypatch, "Beltrano Supervisor")
    r = _entrar(cliente).get("/t/campo/responsaveis")
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and MARCA in html
    assert REDIRECIONA not in html


def test_entrar_de_novo_e_abrir_o_nexus(cliente):
    """Entrar de novo na mesma aba conta como abrir o Nexus (Levi: "toda vez que ele abrir o Nexus"): o Entrar, que não
    usa o base.html, TIRA a marca da aba, e o Início depois do login leva o responsável ao Painel de novo. Só na janela de
    cima (na moldura, quem entra é a página de fora)."""
    for pedido in ("/entrar", "/entrar?admin=1", "/entrar?cliente=1"):
        html = cliente.get(pedido).get_data(as_text=True)
        assert 'sessionStorage.removeItem("nexus.aberto")' in html, pedido
        assert MARCA not in html, pedido
        assert "window.top === window.self" in html.split('sessionStorage.removeItem("nexus.aberto")', 1)[0][-300:]
