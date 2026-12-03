"""Porta única (09/10/2026): as telas da Plataforma de Performance numa moldura do Nexus (nexus/torres/moldura.py).

Levi: "a partir de segunda quero o Nexus como link principal; o Nexus será o centro de tudo, precisamos trazer o tempo
real de performance painel para o Nexus". Aqui se prova o lado Nexus da spec 2026-10-09 (seções 5.2, 5.5 a 5.7 e 7):
- cada tela do mapa abre a moldura com o formulário certo (POST do passe a /painel/nexus/entrar, alvo na moldura);
- o passe muda a cada abertura, vence em 60 s e diz quem é (e-mail, nome, admin), e nunca vai na URL;
- sem login vai ao Entrar; sem a chave (ou com a configuração errada) a tela avisa e nada quebra;
- o `?p=` do mapa abre a tela naquele caminho; de outro item, leva ao item dono; fora do mapa, a tela padrão;
- Chaves das fontes só para admin (a reserva do Tempo real pela ponte de 04/10 saiu com ele em 03/12/2026);
- o Sair passa por /painel/nexus/sair quando a chave existe; sem ela, é o de sempre.
Tudo nos dois modos: na raiz (o PC e a fase 4) e debaixo do /nexus (o servidor, com o Caddy cortando o caminho).
"""
import base64
import hashlib
import hmac
import html as _html
import json
import re
import time

import pytest
from werkzeug.test import Client

from nexus import create_app
from nexus.performance import porta

from conftest import SENHA_TESTE

CHAVE = "c" * 40
PREFIXO = "/nexus"


def _app(prefixo="", **extra):
    cfg = {"NEXUS_SECRET_KEY": "chave-de-teste", "NEXUS_SENHA_ADMIN": SENHA_TESTE, "NEXUS_SSO_CHAVE": CHAVE, **extra}
    if prefixo:
        cfg["NEXUS_PREFIXO"] = prefixo
    cfg = {k: v for k, v in cfg.items() if v is not None}
    app = create_app(cfg)
    app.config.update(TESTING=True, SESSION_COOKIE_SECURE=False)
    return app


def _caddy_corta(app):
    """O Caddy do servidor de hoje: /nexus/* vai ao Nexus sem o /nexus; o resto seria a plataforma."""
    def wsgi(environ, start_response):
        caminho = environ.get("PATH_INFO") or "/"
        if caminho == PREFIXO or caminho.startswith(PREFIXO + "/"):
            environ["PATH_INFO"] = caminho[len(PREFIXO):] or "/"
            return app(environ, start_response)
        start_response("599 PLATAFORMA", [("Content-Type", "text/plain")])
        return [b"isto seria a plataforma"]
    return wsgi


def _cliente(prefixo="", logar=True, **extra):
    app = _app(prefixo, **extra)
    cli = Client(_caddy_corta(app) if prefixo else app)
    if logar:
        assert cli.post(prefixo + "/entrar", data={"senha": SENHA_TESTE}).status_code == 302
    return cli


def _fracttal(monkeypatch, email="pessoa@exemplo.test", nome="Pessoa Teste", admins=None, prefixo=""):
    from nexus.auth import fracttal
    monkeypatch.setattr(fracttal, "entrar", lambda app, e, s: {"email": e, "nome": nome, "perfil": "",
                                                                  "cookie": ("os_sessao", "valor", 3600)})
    cli = _cliente(prefixo, logar=False, NEXUS_ADMINS=admins)
    assert cli.post(prefixo + "/entrar", data={"email": email, "senha": "x"}).status_code == 302
    return cli


def _form(html: str) -> dict | None:
    """O formulário do passe da página: action, target e o passe."""
    m = re.search(r'<form id="porta-passe"[^>]*>', html)
    if not m:
        return None
    tag = m.group(0)
    passe = re.search(r'<input type="hidden" name="passe" value="([^"]*)">', html).group(1)
    return {"action": re.search(r'action="([^"]*)"', tag).group(1), "target": re.search(r'target="([^"]*)"', tag).group(1),
            "method": re.search(r'method="([^"]*)"', tag).group(1), "passe": _html.unescape(passe)}


def _ler(passe: str) -> dict:
    corpo_b64, assin_b64 = passe.split(".")
    corpo = base64.urlsafe_b64decode(corpo_b64 + "=" * (-len(corpo_b64) % 4))
    assin = base64.urlsafe_b64decode(assin_b64 + "=" * (-len(assin_b64) % 4))
    assert hmac.compare_digest(assin, hmac.new(CHAVE.encode(), corpo, hashlib.sha256).digest())
    return json.loads(corpo)


def _dados(html: str) -> dict:
    m = re.search(r'<script type="application/json" id="porta-dados">(.*?)</script>', html, re.S)
    return json.loads(m.group(1)) if m else {}


def test_toda_tela_do_mapa_e_um_item_do_menu_com_a_moldura(app):
    """Cada tela do mapa está declarada na torre (é o que entra no menu) e o endereço dela cai na moldura, e não no
    placeholder. Os ids que já existiam (gerencial, relatorio, monitor-ronda) não mudam: viraram endereço e favorito."""
    torres = {t.id: t for t in app.extensions["nexus_torres"]}
    rotas = app.url_map.bind("localhost")
    for t in porta.MAPA:
        assert torres[t.torre].tela(t.tela) is not None, t
        assert torres[t.torre].tela(t.tela).nome == t.nome, t
        endpoint, _ = rotas.match(f"/t/{t.torre}/{t.tela}", method="GET")
        assert endpoint == f"torre_{t.torre}.moldura_{t.tela.replace('-', '_')}", (t, endpoint)


def _item_do_menu(t) -> str:
    """O item do menu que acende com a tela do mapa aberta: o dela; o da Central de emissão nos relatórios (13/10/2026);
    o da tela de dentro da qual ela se abre (`Tela.dentro_de`: as Fontes do tempo real nas Chaves das fontes, 13/11/2026)."""
    from nexus.torres import descobrir_torres
    if t.torre == "relatorios":
        return f"{t.torre}/central"
    decl = next(x for x in descobrir_torres() if x.id == t.torre).tela(t.tela)
    return f"{t.torre}/{decl.dentro_de or t.tela}"


# ── cada tela do mapa abre a moldura com o formulário certo ─────────────────────────────────────────────────────────
@pytest.mark.parametrize("prefixo", ["", PREFIXO])
@pytest.mark.parametrize("t", porta.MAPA, ids=lambda t: f"{t.torre}-{t.tela}")
def test_cada_tela_do_mapa_abre_a_moldura_com_o_formulario_certo(prefixo, t):
    cli = _cliente(prefixo)
    r = cli.get(f"{prefixo}/t/{t.torre}/{t.tela}")
    assert r.status_code == 200
    assert r.headers["Cache-Control"] == "no-store"            # o passe não fica em cache (voltar gera outro)
    h = r.get_data(as_text=True)
    assert t.nome in h and 'class="menu"' in h and "Em construção" not in h
    # o relatório abre por dentro da Central de emissão (13/10/2026): acende o item dela
    no_menu = _item_do_menu(t)
    assert f'href="{prefixo}/t/{no_menu}" class="com-conteudo" aria-current="page"' in h
    dados = _dados(h)
    assert dados["url"] == f"{prefixo}/t/{t.torre}/{t.tela}" and dados["plataforma"] == ""
    assert all(x["url"].startswith(f"{prefixo}/t/") for x in dados["telas"]) and len(dados["telas"]) == len(porta.MAPA)
    assert f'src="{prefixo}/static/porta.js"' in h
    form = _form(h)
    assert form == {"action": "/painel/nexus/entrar", "target": "porta-moldura", "method": "post",
                    "passe": form["passe"]}
    assert 'name="porta-moldura"' in h and '<iframe class="porta-moldura"' in h
    p = _ler(form["passe"])
    assert p["destino"] == t.caminho and p["admin"] is True       # a senha de administrador
    assert p["email"] == porta.EMAIL_DA_SENHA_DE_ADMIN
    # sem "Abrir em outra aba" (Levi, 11/10/2026: "é só Nexus e já era!"): a tela da plataforma só abre na moldura
    assert "Abrir em outra aba" not in h and "porta-fora" not in h and f'href="{t.caminho}"' not in h
    assert "passe_lista" not in dados and "tv" not in dados and form["passe"] not in r.headers.get("Location", "")
    # sem o modo TV nem o seletor de usina, que saíram com o Painel NOC e o Diagnóstico (03/12/2026)
    assert 'id="porta-tv"' not in h and 'id="porta-usina"' not in h and "porta-faixa" not in h


def test_o_passe_muda_a_cada_abertura_e_vence_em_60_s():
    cli = _cliente()
    antes = time.time()
    passes = [_form(cli.get("/t/performance/sala-de-controle").get_data(as_text=True))["passe"]
              for _ in range(3)]
    assert len(set(passes)) == 3
    lidos = [_ler(p) for p in passes]
    assert len({p["numero"] for p in lidos}) == 3
    assert all(antes + 59 <= p["vence"] <= time.time() + 60 for p in lidos)


def test_o_passe_diz_quem_entrou_pelo_fracttal(monkeypatch):
    cli = _fracttal(monkeypatch)
    p = _ler(_form(cli.get("/t/performance/gerencial").get_data(as_text=True))["passe"])
    assert (p["email"], p["nome"], p["admin"], p["destino"]) == ("pessoa@exemplo.test", "Pessoa Teste", False,
                                                                   "/gerencial")
    adm = _fracttal(monkeypatch, admins="pessoa@exemplo.test")
    assert _ler(_form(adm.get("/t/performance/gerencial").get_data(as_text=True))["passe"])["admin"] is True


def test_a_url_da_plataforma_configurada_vai_no_formulario():
    cli = _cliente(NEXUS_PLATAFORMA_URL="http://127.0.0.1:5150/")
    h = cli.get("/t/performance/sala-de-controle").get_data(as_text=True)
    assert _form(h)["action"] == "http://127.0.0.1:5150/painel/nexus/entrar"
    assert _dados(h)["plataforma"] == "http://127.0.0.1:5150"
    assert 'href="http://127.0.0.1:5150/painel/sala-de-controle"' not in h     # sem "Abrir em outra aba" (11/10/2026)


# ── sem login, sem chave, sem configuração ───────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("prefixo", ["", PREFIXO])
def test_sem_login_vai_ao_entrar(prefixo):
    cli = _cliente(prefixo, logar=False)
    for t in porta.MAPA:
        r = cli.get(f"{prefixo}/t/{t.torre}/{t.tela}?p=/gerencial")
        assert r.status_code == 302 and r.headers["Location"].startswith(f"{prefixo}/entrar?next=")
        assert "passe" not in r.get_data(as_text=True)


@pytest.mark.parametrize("extra, motivo", [
    ({"NEXUS_SSO_CHAVE": None}, "falta a NEXUS_SSO_CHAVE"),
    ({"NEXUS_SSO_CHAVE": "curta-demais"}, "menos de 32 caracteres"),
    ({"NEXUS_PLATAFORMA_URL": "http://plataforma.exemplo.test"}, "https fora da máquina local"),
    ({"NEXUS_PLATAFORMA_URL": "https://x.test\\@127.0.0.1"}, "barra invertida"),
])
def test_sem_configuracao_a_tela_avisa_e_nada_quebra(extra, motivo):
    cli = _cliente(**extra)
    for t in porta.MAPA:
        r = cli.get(f"/t/{t.torre}/{t.tela}")
        h = r.get_data(as_text=True)
        assert r.status_code == 200, t
        assert "Performance ainda não ligada neste servidor" in h and motivo in h, t
        assert _form(h) is None and "porta-dados" not in h and "curta-demais" not in h
    assert cli.get("/t/campo/clima").status_code == 200            # o resto do Nexus segue
    assert cli.get("/").status_code == 200


# ── o ?p= (favorito, F5, o endereço que acompanhou a moldura) ────────────────────────────────────────────────────────
@pytest.mark.parametrize("prefixo", ["", PREFIXO])
def test_p_do_mapa_abre_a_moldura_naquele_caminho(prefixo):
    cli = _cliente(prefixo)
    destino = "/painel/sala-de-controle?usina=Usina%20Teste&aba=strings"
    h = cli.get(f"{prefixo}/t/performance/sala-de-controle", query_string={"p": destino}).get_data(as_text=True)
    assert _ler(_form(h)["passe"])["destino"] == destino and _dados(h)["destino"] == destino


@pytest.mark.parametrize("prefixo", ["", PREFIXO])
def test_p_de_outro_item_leva_ao_item_dono(prefixo):
    cli = _cliente(prefixo)
    r = cli.get(f"{prefixo}/t/performance/sala-de-controle", query_string={"p": "/painel/analise-das-usinas"})
    assert r.status_code == 302
    assert r.headers["Location"] == f"{prefixo}/t/performance/analise-das-usinas?p=%2Fpainel%2Fanalise-das-usinas"
    r = cli.get(f"{prefixo}/t/performance/sala-de-controle", query_string={"p": "/cos"})
    assert r.headers["Location"] == f"{prefixo}/t/cos/acompanhamento?p=%2Fcos"


@pytest.mark.parametrize("ruim", ["//evil.example/x", "https://evil.example/gerencial", "/login", "/os/",
                                  "/painel/nexus/entrar", "/gerencial'", "javascript:alert(1)", "/api/macro",
                                  "/gerencial#x", "/gerencial x", "/painel", "/tempo-real",
                                  "/gerencial/%2e%2e/tokens", "/gerencial/%2e%2e/%2e%2e/nexus/sair"])
def test_p_fora_do_mapa_cai_na_tela_padrao(ruim):
    """Também o ponto CODIFICADO (revisão de 10/10/2026: ?p=/gemeo/%252e%252e/<caminho> virava o destino
    '/gemeo/%2e%2e/<caminho>' no passe, e o navegador o resolve como '..') e o caminho das telas que saíram."""
    cli = _cliente()
    r = cli.get("/t/performance/sala-de-controle", query_string={"p": ruim})
    assert r.status_code == 200
    h = r.get_data(as_text=True)
    assert _ler(_form(h)["passe"])["destino"] == "/painel/sala-de-controle" and "%2e" not in h.lower()


# ── só admin, menu ───────────────────────────────────────────────────────────────────────────────────────
def test_chaves_das_fontes_so_para_admin(monkeypatch):
    cli = _fracttal(monkeypatch)
    r = cli.get("/t/base/chaves-fontes")
    h = r.get_data(as_text=True)
    assert r.status_code == 403 and "Só administradores do Nexus" in h and _form(h) is None and "porta-dados" not in h
    # o ?p= de outro item também não atravessa
    assert cli.get("/t/performance/sala-de-controle", query_string={"p": "/tokens"}).headers["Location"] \
        == "/t/base/chaves-fontes?p=%2Ftokens"
    adm = _fracttal(monkeypatch, admins="pessoa@exemplo.test")
    h = adm.get("/t/base/chaves-fontes").get_data(as_text=True)
    p = _ler(_form(h)["passe"])
    assert p["destino"] == "/tokens" and p["admin"] is True


def test_o_menu_traz_as_telas_novas_e_acende_o_item():
    h = _cliente().get("/t/performance/gerencial").get_data(as_text=True)
    for t in porta.MAPA:
        # os relatórios abrem pela Central de emissão (13/10/2026): o item é o dela
        assert f'href="/t/{_item_do_menu(t)}"' in h, t
    assert re.search(r'<details class="torre com-conteudo" data-torre="performance"[^>]*open', h)
    assert h.count('aria-current="page"') == 1


# ── o Sair ───────────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("prefixo", ["", PREFIXO])
def test_o_sair_passa_pela_plataforma_quando_a_chave_existe(prefixo):
    cli = _cliente(prefixo)
    r = cli.get(prefixo + "/sair")
    h = r.get_data(as_text=True)
    assert r.status_code == 200 and r.headers["Cache-Control"] == "no-store"
    assert 'action="/painel/nexus/sair"' in h and f'name="volta" value="{prefixo}/entrar"' in h
    assert f'data-entrar="{prefixo}/entrar"' in h
    assert any(c.startswith("os_sessao=;") for c in r.headers.getlist("Set-Cookie"))
    # a sessão do Nexus acabou: a próxima tela vai ao Entrar
    assert cli.get(prefixo + "/t/performance/sala-de-controle").status_code == 302


def test_o_sair_sem_a_chave_e_o_de_sempre():
    cli = _cliente(NEXUS_SSO_CHAVE=None)
    r = cli.get("/sair")
    assert r.status_code == 302 and r.headers["Location"] == "/entrar"


# ── a convivência com a camada da T.I. (que reescreve a resposta no servidor de hoje) ────────────────────────────────
def test_a_camada_do_servidor_nao_mexe_nos_enderecos_da_plataforma():
    """A camada fora do repositório põe /nexus nos caminhos DO NEXUS escritos no HTML; os da plataforma (o passe e o
    Sair) ficam como estão, e nada sai /nexus/nexus. (O "Abrir em outra aba" saiu em 11/10/2026.)"""
    import importlib.util
    from pathlib import Path
    arq = Path(__file__).resolve().parent.parent / "ferramentas" / "porta_local.py"
    spec = importlib.util.spec_from_file_location("porta_local", arq)
    pl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pl)
    cli = _cliente(PREFIXO)
    for t in porta.MAPA:
        h = pl.reescreve_corpo(cli.get(f"{PREFIXO}/t/{t.torre}/{t.tela}").get_data(as_text=True), True)
        assert "/nexus/nexus" not in h, t
        if porta.concreto(t):
            assert _form(h)["action"] == "/painel/nexus/entrar" and f'href="{t.caminho}"' not in h, t
        assert all(x["url"].startswith("/nexus/t/") for x in _dados(h)["telas"])
    h = pl.reescreve_corpo(cli.get(PREFIXO + "/sair").get_data(as_text=True), True)
    assert 'action="/painel/nexus/sair"' in h and "/nexus/nexus" not in h
    # o Entrar (que encerra a sessão do passe de quem estava antes) também fica com o endereço da plataforma
    h = pl.reescreve_corpo(_cliente(PREFIXO, logar=False).get(PREFIXO + "/entrar").get_data(as_text=True), True)
    assert 'id="porta-sair-ao-entrar" method="post" action="/painel/nexus/sair"' in h and "/nexus/nexus" not in h


# ── o passe não vai à máquina de quem visita (revisão de 10/10/2026) ─────────────────────────────────────────────────
def _script_do_sair(h: str) -> str:
    return re.findall(r"<script>(.*?)</script>", h, re.S)[-1]


def _rodar_sair(script: str, acao: str, id_form: str = "sair-plataforma") -> dict:
    import shutil
    import subprocess
    from pathlib import Path
    if not shutil.which("node"):
        pytest.skip("sem node nesta máquina")
    falsa = Path(__file__).resolve().parent / "porta_pagina_falsa.js"
    cfg = {"modo": "sair", "pagina": "https://app.exemplo.test/nexus/sair", "acao": acao, "script": script,
           "id": id_form}
    r = subprocess.run(["node", str(falsa), str(falsa), json.dumps(cfg)], capture_output=True, text=True,
                       encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_com_a_url_interna_e_o_nexus_aberto_por_fora_a_porta_fica_desligada():
    """NEXUS_PLATAFORMA_URL em loopback (o endereço interno do servidor, que a ponte de 04/10 pode usar) e o Nexus aberto
    por um endereço de fora: o formulário levaria o passe, com o e-mail, à porta local da máquina de quem visita. A tela
    diz que não está ligada (a reserva do Tempo real pela ponte saiu com ele em 03/12/2026)."""
    cfg = {"NEXUS_PLATAFORMA_URL": "http://127.0.0.1:5050", "NEXUS_PLATAFORMA_TOKEN": "segredo-xyz"}
    app = _app(**cfg)
    fora = Client(app)
    assert fora.post("/entrar", data={"senha": SENHA_TESTE}, base_url="https://app.exemplo.test").status_code == 302
    h = fora.get("/t/performance/sala-de-controle", base_url="https://app.exemplo.test").get_data(as_text=True)
    assert _form(h) is None and "porta-dados" not in h and "Performance ainda não ligada" in h
    assert "127.0.0.1:5050/painel" not in h
    r = fora.get("/sair", base_url="https://app.exemplo.test")
    assert r.status_code == 302                                   # sem POST à máquina de quem visita
    # no PC (o Nexus aberto em localhost), a mesma URL é a da cópia local: segue valendo
    local = _cliente(**cfg)
    assert _form(local.get("/t/performance/sala-de-controle").get_data(as_text=True))["action"] \
        == "http://127.0.0.1:5050/painel/nexus/entrar"


def test_o_sair_nao_manda_post_a_outra_origem():
    cli = _cliente(NEXUS_PLATAFORMA_URL="https://outra.exemplo.test")
    h = cli.get("/sair").get_data(as_text=True)
    feito = _rodar_sair(_script_do_sair(h), "https://outra.exemplo.test/painel/nexus/sair")
    assert feito["pedidos"] == [] and feito["foiPara"] == "/nexus/entrar"
    feito = _rodar_sair(_script_do_sair(_cliente().get("/sair").get_data(as_text=True)), "/painel/nexus/sair")
    assert feito["pedidos"] == [{"url": "https://app.exemplo.test/painel/nexus/sair", "metodo": "POST"}]


# ── sem a chave, o menu e as telas não mudam para quem usa (revisão de 10/10/2026) ───────────────────────────────────
def _verde(h: str, url: str) -> bool:
    return re.search(r'<a href="' + re.escape(url) + r'"[^>]*class="com-conteudo"', h) is not None


def test_sem_a_chave_as_molduras_nao_ficam_verdes_no_menu(monkeypatch):
    """O verde do menu ("uma marca esquecida não mente", 04/10) mentia: sem a chave, os itens que eram "Em construção"
    (Painel NOC, Diagnóstico...) e os novos ficavam verdes e abriam o aviso; com a chave, todos verdes."""
    ponte = {"NEXUS_PLATAFORMA_URL": "https://plat.exemplo.test", "NEXUS_PLATAFORMA_TOKEN": "segredo-xyz"}
    h = _cliente(NEXUS_SSO_CHAVE=None, **ponte).get("/").get_data(as_text=True)
    for t in porta.MAPA:
        if _item_do_menu(t) == f"{t.torre}/{t.tela}":
            assert not _verde(h, f"/t/{t.torre}/{t.tela}"), t
    h = _cliente(**ponte).get("/").get_data(as_text=True)
    assert all(_verde(h, f"/t/{_item_do_menu(t)}") for t in porta.MAPA if t.torre != "relatorios")
    assert _verde(h, "/t/relatorios/central")              # os relatórios abrem por ela (13/10/2026)


def test_sem_a_chave_o_nome_da_variavel_so_aparece_para_admin(monkeypatch):
    """O aviso dizia "falta a NEXUS_SSO_CHAVE no .env do Nexus" a qualquer pessoa logada, técnico inclusive. Agora quem
    não é admin lê só que ainda não está ligada; o admin lê o que falta."""
    ponte = {"NEXUS_PLATAFORMA_URL": "https://plat.exemplo.test", "NEXUS_PLATAFORMA_TOKEN": "segredo-xyz"}
    from nexus.auth import fracttal
    monkeypatch.setattr(fracttal, "entrar", lambda app, e, s: {"email": e, "nome": "Pessoa", "perfil": "",
                                                                  "cookie": ("os_sessao", "valor", 3600)})
    tecnico = _cliente(logar=False, NEXUS_SSO_CHAVE=None, **ponte)
    assert tecnico.post("/entrar", data={"email": "tecnico@exemplo.test", "senha": "x"}).status_code == 302
    h = tecnico.get("/t/performance/sala-de-controle").get_data(as_text=True)
    assert "Performance ainda não ligada neste servidor" in h and "NEXUS_SSO_CHAVE" not in h and ".env" not in h
    admin = _cliente(NEXUS_SSO_CHAVE=None, **ponte)
    assert "falta a NEXUS_SSO_CHAVE" in admin.get("/t/performance/sala-de-controle").get_data(as_text=True)


# ── o Entrar encerra a sessão do passe de quem estava antes (revisão de 10/10/2026) ─────────────────────────────────
def _script_do_entrar(h: str) -> str | None:
    m = re.search(r'<form id="porta-sair-ao-entrar"[^>]*action="([^"]*)"', h)
    if not m:
        return None
    return next(x for x in re.findall(r"<script>(.*?)</script>", h, re.S) if "porta-sair-ao-entrar" in x), m.group(1)


@pytest.mark.parametrize("prefixo", ["", PREFIXO])
def test_o_entrar_encerra_a_sessao_do_passe_de_quem_estava_antes(prefixo):
    """PC compartilhado (sala do NOC): A não clica em Sair e a sessão dele no Nexus vence; B entra no Nexus. A sessão do
    passe de A na plataforma valia mais 12 h: até B abrir um item da Performance, todo acesso direto à plataforma
    (favorito, aba aberta) era feito como A, e o diário gravava o e-mail de A. A página do Entrar, com a porta ligada,
    faz o POST em /painel/nexus/sair da plataforma (mesma origem; a sessão da senha da plataforma fica)."""
    cli = _cliente(prefixo, logar=False)
    script, acao = _script_do_entrar(cli.get(prefixo + "/entrar").get_data(as_text=True))
    assert acao == "/painel/nexus/sair"                                  # endereço da plataforma, sem o prefixo do Nexus
    feito = _rodar_sair(script, acao, "porta-sair-ao-entrar")
    assert feito["pedidos"] == [{"url": "https://app.exemplo.test/painel/nexus/sair", "metodo": "POST"}]
    assert feito["foiPara"] is None                                      # a pessoa fica no Entrar
    # a página de erro do Entrar (senha errada) faz o mesmo
    h = cli.post(prefixo + "/entrar", data={"senha": "errada"}).get_data(as_text=True)
    assert _script_do_entrar(h) is not None


def test_o_entrar_sem_a_chave_e_o_de_sempre_e_em_outra_origem_nada_sai():
    assert "porta-sair-ao-entrar" not in _cliente(logar=False, NEXUS_SSO_CHAVE=None).get("/entrar").get_data(as_text=True)
    cli = _cliente(logar=False, NEXUS_PLATAFORMA_URL="https://outra.exemplo.test")
    script, acao = _script_do_entrar(cli.get("/entrar").get_data(as_text=True))
    assert _rodar_sair(script, acao, "porta-sair-ao-entrar")["pedidos"] == []

