"""O Início por setor: o registro, o seletor do administrador e a cópia (Levi, 12/12/2026: "já começa a montar o de
chamados e o de segurança [...] e o de PCM [...] as bases que você usou, todo o background construído, eu quero que seja
passado para os demais"). A base mora em `nexus/inicio`; o Início da Performance tem os testes dele."""
import sys
import types

import pytest

from conftest import SENHA_TESTE
from nexus import inicio as INI
from nexus.auth import setor_telas
from nexus.cadastro import setor_ids as SID
from nexus.inicio import kit
from nexus.inicio.copia import Copia
from nexus.performance import inicio as IP


@pytest.fixture(autouse=True)
def _sem_copia():
    IP.limpar()
    yield
    IP.limpar()


def _entrar(cliente, admin=True):
    assert cliente.post("/entrar", data={"senha": SENHA_TESTE}).status_code == 302
    with cliente.session_transaction() as s:
        s["admin"] = admin
    return cliente


def _no_setor(monkeypatch, setor_id, nome="x"):
    monkeypatch.setattr(setor_telas, "acesso", lambda: {"tudo": True, "telas": set(), "erro": "",
                                                        "setor": {"id": setor_id, "nome": nome} if setor_id else None})


def _modulo_de_mentira(monkeypatch, caminho, nome, bloco):
    """Um Início de setor mínimo: o template é o próprio bloco da Performance, vazio, só para a página ter o que incluir."""
    m = types.ModuleType(caminho)
    m.NOME, m.TEMPLATE, m.bloco = nome, "_inicio_de_teste.html", bloco
    monkeypatch.setitem(sys.modules, caminho, m)
    return m


@pytest.fixture()
def _template_de_teste(app):
    from jinja2 import ChoiceLoader, DictLoader
    antes = app.jinja_loader
    app.jinja_loader = ChoiceLoader([DictLoader({"_inicio_de_teste.html":
        '<section class="ip" id="ip" data-espera="0" data-url="{{ url_for(\'casca.inicio\', parte=v.parte) }}">'
        '<p class="ip-parecer">{{ v.frase }}</p></section>'}), antes])
    app.jinja_env.cache.clear() if app.jinja_env.cache is not None else None
    yield
    app.jinja_loader = antes


# ── o registro ───────────────────────────────────────────────────────────────────────────
def test_o_setor_sem_modulo_ainda_nao_aparece_e_nao_derruba_os_outros():
    reg = (("performance", "PERFORMANCE", "nexus.performance.inicio", True),
           ("fantasma", "ZELADORIA", "nexus.inicio.nao_existe_ainda", True))
    assert [d["parte"] for d in INI.disponiveis(True, None, reg)] == ["performance"]
    assert INI.disponiveis(False, SID.ZELADORIA, reg) == []


def test_o_setor_ve_o_dele_so_depois_de_liberado_e_o_administrador_ve_todos(monkeypatch):
    _modulo_de_mentira(monkeypatch, "nexus.inicio.de_teste", "PCM", lambda app: {"parte": "pcm", "frase": "x"})
    reg = (("performance", "PERFORMANCE", "nexus.performance.inicio", True),
           ("pcm", "PCM", "nexus.inicio.de_teste", False))
    assert INI.disponiveis(False, SID.PCM, reg) == []                                   # não liberado: o Início de antes
    assert [d["parte"] for d in INI.disponiveis(True, None, reg)] == ["performance", "pcm"]
    lib = (reg[0], ("pcm", "PCM", "nexus.inicio.de_teste", True))
    assert [d["parte"] for d in INI.disponiveis(False, SID.PCM, lib)] == ["pcm"]
    assert [d["parte"] for d in INI.disponiveis(False, SID.PERFORMANCE, lib)] == ["performance"]


def test_o_pedido_escolhe_o_do_setor_e_o_administrador_troca(app, monkeypatch):
    _modulo_de_mentira(monkeypatch, "nexus.inicio.de_teste", "PCM", lambda app: {"parte": "pcm", "frase": "x"})
    reg = (("performance", "PERFORMANCE", "nexus.performance.inicio", True), ("pcm", "PCM", "nexus.inicio.de_teste", True))
    with app.app_context():
        assert INI.do_pedido(app, False, SID.PCM, None, reg)["parte"] == "pcm"
        assert INI.do_pedido(app, False, SID.PCM, "performance", reg)["parte"] == "pcm"     # pedir o do outro não abre
        p = INI.do_pedido(app, True, None, None, reg)
        assert p["parte"] == "performance" and [(s["parte"], s["atual"]) for s in p["setores"]] == [
            ("performance", True), ("pcm", False)]
        assert INI.do_pedido(app, True, None, "pcm", reg)["parte"] == "pcm"
        assert INI.do_pedido(app, True, SID.PCM, None, reg)["parte"] == "pcm"            # administrador de um setor: o dele
        assert INI.do_pedido(app, False, SID.ZELADORIA, None, reg) is None
        assert INI.do_pedido(app, False, SID.PCM, None, reg)["setores"] == []            # um só: sem seletor


def test_o_bloco_que_levanta_nao_leva_o_inicio_junto(app, monkeypatch):
    def quebrado(app):
        raise RuntimeError("fonte fora")
    _modulo_de_mentira(monkeypatch, "nexus.inicio.de_teste", "PCM", quebrado)
    reg = (("pcm", "PCM", "nexus.inicio.de_teste", True),)
    with app.app_context():
        p = INI.do_pedido(app, True, None, None, reg)
    assert p["parte"] == "pcm" and p["v"] is None


# ── a página ─────────────────────────────────────────────────────────────────────────────
def test_o_administrador_troca_de_setor_pelo_seletor_e_a_escolha_fica(app, cliente, monkeypatch, _template_de_teste):
    _modulo_de_mentira(monkeypatch, "nexus.inicio.de_teste", "PCM", lambda app: {"parte": "pcm", "frase": "Início do PCM"})
    monkeypatch.setattr(INI, "INICIOS", (("performance", "PERFORMANCE", "nexus.performance.inicio", True),
                                         ("pcm", "PCM", "nexus.inicio.de_teste", False)))
    html = _entrar(cliente).get("/").get_data(as_text=True)
    assert 'class="ip-setores"' in html and 'href="/?setor=pcm"' in html
    assert "Lendo a Plataforma de Performance" in html and "Início do PCM" not in html     # o primeiro do registro
    html = cliente.get("/?setor=pcm").get_data(as_text=True)
    assert "Início do PCM" in html and 'href="/?setor=pcm" class="ip-on" aria-current="page"' in html
    assert "Início do PCM" in cliente.get("/").get_data(as_text=True)                       # lembrado na sessão
    r = cliente.get("/?parte=pcm")
    assert r.status_code == 200 and r.headers["X-Nexus-Parte"] == "inicio-pcm" and "<html" not in r.get_data(as_text=True)
    assert cliente.get("/?parte=nao-existe").status_code == 404


def test_o_setor_nao_liberado_segue_no_inicio_de_antes_e_sem_seletor(app, cliente, monkeypatch, _template_de_teste):
    _modulo_de_mentira(monkeypatch, "nexus.inicio.de_teste", "PCM", lambda app: {"parte": "pcm", "frase": "Início do PCM"})
    monkeypatch.setattr(INI, "INICIOS", (("performance", "PERFORMANCE", "nexus.performance.inicio", True),
                                         ("pcm", "PCM", "nexus.inicio.de_teste", False)))
    _no_setor(monkeypatch, SID.PCM, "PCM")
    html = _entrar(cliente, admin=False).get("/").get_data(as_text=True)
    assert 'id="ip"' not in html and "ip-setores" not in html and "Telas prontas" in html
    assert cliente.get("/?parte=pcm").status_code == 404 and cliente.get("/?setor=pcm").status_code == 200
    _no_setor(monkeypatch, SID.PERFORMANCE, "Performance")
    html = cliente.get("/").get_data(as_text=True)
    assert 'id="ip"' in html and "ip-setores" not in html                                  # quem é do setor não escolhe


def test_o_registro_de_verdade_libera_os_quatro_setores_ao_time():
    """Segurança, Chamados e PCM nasceram só para o administrador e foram liberados em 12/12/2026 (Levi, depois de ver
    os três: "Boa, pode montar e subir todos"; perguntado se liberava para os times: "Liberar para os times")."""
    assert [(p, s, lib) for p, s, _m, lib in INI.INICIOS] == [("comando", None, False),          # o do administrador, sem setor
                                                              ("performance", "PERFORMANCE", True), ("seguranca", "SEGURANCA", True),
                                                              ("chamados", "CHAMADOS", True), ("pcm", "PCM", True),
                                                              # o da Zeladoria nasceu em 26/12/2026 só para o administrador
                                                              ("zeladoria", "ZELADORIA", False)]
    for _p, nome_sid, _m, _l in INI.INICIOS:
        assert nome_sid is None or isinstance(getattr(SID, nome_sid), int)


# ── a cópia ──────────────────────────────────────────────────────────────────────────────
def test_a_copia_nao_espera_e_cada_parte_diz_o_que_nao_veio(app):
    def fora(app):
        raise TimeoutError("banco")
    c = Copia("teste", {"a": lambda app: {"ok": True, "n": 3}, "b": fora})
    assert c.ler(app) == {"lido": False, "partes": {}, "lido_em": "", "renovando": False}   # nos testes nada é lido sozinho
    c.atualizar(app)
    lido = c.ler(app)
    assert lido["lido"] and lido["partes"]["a"] == {"ok": True, "n": 3}
    assert lido["partes"]["b"] == {"ok": False, "motivo": "Não respondeu agora (TimeoutError)."}


def test_a_leitura_que_falha_nao_apaga_a_boa_de_antes(app):
    c = Copia("teste", {})
    c.atualizar(app, {"a": lambda app: {"ok": True, "n": 3}})
    c.atualizar(app, {"a": lambda app: {"ok": False, "motivo": "O banco não respondeu."}})
    assert c.ler(app)["partes"]["a"] == {"ok": True, "n": 3, "atrasado": "O banco não respondeu."}
    c.atualizar(app, {"a": lambda app: {"ok": True, "n": 5}})
    assert c.ler(app)["partes"]["a"] == {"ok": True, "n": 5}
    c.limpar()
    assert c.ler(app)["lido"] is False


# ── o kit ────────────────────────────────────────────────────────────────────────────────
def test_o_kit_de_desenho():
    assert (kit.mil(1607), kit.virg(73.94), kit.pl(1), kit.pl(2), kit.dia_mes("2026-12-11")) == ("1.607", "73,9", "", "s", "11/12")
    assert kit.curto("Greenyellow", 8) == "Greenye." and kit.curto("Axis", 8) == "Axis"
    g = kit.serie_do_mes([("2026-12-10", 10, 4), ("2026-12-11", 20, 20)], "venceram", "seguem vencidos")
    assert [b["dica"] for b in g["barras"]] == ["10/12: 10 venceram, 4 seguem vencidos", "11/12: 20 venceram, 20 seguem vencidos"]
    assert g["barras"][1]["ht"] == g["h"] and kit.serie_do_mes([]) is None
    assert kit.barras_deitadas([("A", 10), ("B", 5)]) == [{"r": "A", "v": "10", "p": 100.0}, {"r": "B", "v": "5", "p": 50.0}]
