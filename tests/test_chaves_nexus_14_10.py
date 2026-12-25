"""Base → Chaves do Nexus (14/10/2026). Levi, sobre a chave das contestações no servidor: "Se precisa de TI então vou ter
que mandar um arquivo novo de deploy para a TI ué!" — escolheu a tela: o administrador cola a chave uma vez, sem a T.I. e
sem reiniciar.

Provas: só administrador; a chave colada é conferida (formato e, havendo contestação no banco, que abra uma) e gravada
CIFRADA na pasta de dados (o arquivo não tem o valor); vale na hora nas Contestações e vence a do .env; "Apagar" volta à
do .env; NEXUS_SECRET_KEY trocada = a gravada não abre e a tela diz; o formulário de outro site ou vencido não grava; a
tela nunca devolve o valor. Nada vai ao banco nem à rede (o livro das contestações é dublado)."""
import json
import re

import pytest
from test_contratos_contestacoes import _cifrar, _par

from conftest import SENHA_TESTE
from nexus import create_app
from nexus.auth import chaves as K
from nexus.contratos import contestacoes as CT

URL = "/t/base/chaves-nexus"               # o formulário (POST)
PAGINA = "/t/base/chaves-fontes?aba=nexus"  # a página: a aba "Nexus" das Chaves das fontes (14/10/2026)
NOME = "NEXUS_CONTESTACAO_CHAVE_PRIVADA"
PRIV, PUB = _par()
OUTRA_PRIV, _OUTRA_PUB = _par()


def _linha(i=1, pub=PUB):
    dados = json.dumps({"nome": "Cliente Teste", "contato": "contato@exemplo.test", "mensagem": "olhar o dia 06"})
    return {"id": i, "contestacao_id": f"c{i}", "recebida_em": "2026-10-13T12:00:00Z", "usina": "Usina Teste",
            "setor": "performance", "data_id_contestada_ini": 20261006, "itens": "geracao", "avisado_teams": "sim",
            "dados_cifrados": _cifrar(dados, CT.contexto(i), pub)}


@pytest.fixture(autouse=True)
def _limpa():
    K._CACHE.clear()
    yield
    K._CACHE.clear()


@pytest.fixture
def livro(monkeypatch):
    """O livro das contestações dublado: a conferência da chave e a tela leem daqui."""
    linhas = [_linha(1), _linha(2)]
    monkeypatch.setattr(CT.livros, "ler", lambda *a, **k: list(linhas))
    return linhas


@pytest.fixture
def app(tmp_path):
    app = create_app({"NEXUS_SECRET_KEY": "chave-de-teste-" + "x" * 20, "NEXUS_SENHA_ADMIN": SENHA_TESTE,
                      "NEXUS_DADOS": str(tmp_path / "dados")})
    app.config.update(TESTING=True, SESSION_COOKIE_SECURE=False)
    app.extensions["nexus_dados_sessao"] = object()   # o "banco": o livro.ler é dublado em cada teste, nada vai à rede
    return app


@pytest.fixture
def admin(app):
    c = app.test_client()
    assert c.post("/entrar", data={"senha": SENHA_TESTE}).status_code == 302
    return c


def _codigo(c) -> str:
    return re.search(r'name="codigo" value="([^"]+)"', c.get(PAGINA).get_data(as_text=True)).group(1)


def _gravar(c, valor, codigo=None, **headers):
    return c.post(URL, data={"codigo": codigo if codigo is not None else _codigo(c), "chave": NOME, "acao": "gravar",
                             "valor": valor}, headers=headers)


def test_so_administrador(app):
    assert app.test_client().get(PAGINA).status_code == 302                    # sem login: vai ao Entrar
    c = app.test_client()
    with c.session_transaction() as s:
        s["logado"], s["admin"] = True, False
        s["usuario"] = {"email": "pessoa@exemplo.test", "nome": "Pessoa", "perfil": ""}
    r = c.get(PAGINA)
    assert r.status_code == 403 and "só para administradores" in r.get_data(as_text=True)
    assert c.post(URL, data={"chave": NOME, "acao": "gravar", "valor": PRIV}).status_code == 403


def test_grava_cifrada_vale_na_hora_e_a_tela_nunca_mostra_o_valor(app, admin, livro, tmp_path):
    h = admin.get(PAGINA).get_data(as_text=True)
    assert "Não posta" in h and 'type="password"' in h
    r = _gravar(admin, f"  {PRIV}\n")                                           # espaço e quebra colados junto
    assert r.status_code == 303
    h = admin.get(PAGINA).get_data(as_text=True)
    assert "abre 2 de 2 contestações" in h and "Posta pela tela" in h and "senha de administrador" in h
    assert PRIV not in h and PRIV[:12] not in h
    arquivo = (tmp_path / "dados" / K.ARQUIVO).read_text(encoding="utf-8")
    assert PRIV not in arquivo and NOME in arquivo                             # cifrada no disco
    with app.app_context():
        assert K.valor(NOME) == PRIV
        d = CT.contestacoes()
    assert not d["sem_chave"] and d["por_setor"]["performance"][0]["nome"] == "Cliente Teste"


def test_chave_que_nao_e_chave_ou_de_outro_par_nao_grava(app, admin, livro, tmp_path):
    for ruim, trecho in (("isto não é chave", "não é a chave privada"), ("QUJD" * 3, "não é a chave privada"),
                         (OUTRA_PRIV, "não abre nenhuma das 2 contestações")):
        r = _gravar(admin, ruim)
        assert r.status_code == 400 and trecho in r.get_data(as_text=True), trecho
        assert ruim not in r.get_data(as_text=True)
    assert not (tmp_path / "dados" / K.ARQUIVO).exists()
    r = admin.post(URL, data={"codigo": _codigo(admin), "chave": "NEXUS_SECRET_KEY", "acao": "gravar", "valor": "x"})
    assert r.status_code == 400 and "Chave desconhecida" in r.get_data(as_text=True)   # a tela não edita o .env


def test_sem_contestacao_no_banco_grava_e_diz_que_nao_conferiu(app, admin, monkeypatch):
    monkeypatch.setattr(CT.livros, "ler", lambda *a, **k: [])
    assert _gravar(admin, PRIV).status_code == 303
    assert "ainda não há contestação no banco" in admin.get(PAGINA).get_data(as_text=True)


def test_a_da_tela_vence_a_do_env_e_apagar_volta_a_ela(app, admin, livro):
    app.config[NOME] = OUTRA_PRIV
    assert "Posta no .env do servidor" in admin.get(PAGINA).get_data(as_text=True)
    assert _gravar(admin, PRIV).status_code == 303
    h = admin.get(PAGINA).get_data(as_text=True)
    assert "Posta pela tela" in h and "O .env também tem uma; vale a da tela." in h
    with app.app_context():
        assert K.valor(NOME) == PRIV
    r = admin.post(URL, data={"codigo": _codigo(admin), "chave": NOME, "acao": "apagar"})
    assert r.status_code == 303 and "vale a do .env" in admin.get(PAGINA).get_data(as_text=True)
    with app.app_context():
        assert K.valor(NOME) == OUTRA_PRIV


def test_secret_key_trocada_a_gravada_nao_abre_e_a_tela_diz(app, admin, livro):
    assert _gravar(admin, PRIV).status_code == 303
    app.config["NEXUS_SECRET_KEY"] = "outra-chave-de-teste-" + "y" * 20
    K._CACHE.clear()
    with app.app_context():
        assert K.valor(NOME) is None                                          # não vale, e não quebra a tela
        assert K.estado(app.config)[0]["nao_abre"] is True


def test_formulario_vencido_ou_de_outro_site_nao_grava(app, admin, livro, tmp_path):
    assert _gravar(admin, PRIV, codigo="outro").status_code == 403
    assert _gravar(admin, PRIV, **{"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert not (tmp_path / "dados" / K.ARQUIVO).exists()


def test_as_chaves_moram_na_aba_nexus_das_chaves_das_fontes(app, admin, monkeypatch):
    """14/10/2026, Levi: "bote essa informação na seção Chave das fontes!": sem item próprio no menu; a página é a aba
    "Nexus" das Chaves das fontes, e o endereço da 1ª versão leva a ela."""
    monkeypatch.setattr(CT.livros, "ler", lambda *a, **k: [_linha(1)])
    menu = admin.get("/").get_data(as_text=True).split('class="menu"', 1)[1].split("</nav>", 1)[0]
    assert "chaves-nexus" not in menu and 'href="/t/base/chaves-fontes"' in menu
    h = admin.get(PAGINA).get_data(as_text=True)
    assert '<a href="/t/base/chaves-fontes">Fontes da Performance</a>' in h
    assert '<a href="/t/base/chaves-fontes?aba=nexus" aria-current="page">Nexus</a>' in h
    assert 'action="/t/base/chaves-nexus"' in h and 'aria-current="page">Chaves das fontes</a>' in h   # o menu acende
    r = admin.get(URL)
    assert r.status_code == 302 and r.headers["Location"].endswith(PAGINA)
    # a aba da plataforma (a moldura) mostra as mesmas abas no topo
    h = admin.get("/t/base/chaves-fontes").get_data(as_text=True)
    assert '<a href="/t/base/chaves-fontes" aria-current="page">Fontes da Performance</a>' in h
    # 13/11/2026 (Levi: "Essa fonte do tempo real, deixa junto de chave das fontes, aí vira mais uma abinha"): as Fontes
    # do tempo real são a 3ª aba, fora do menu; a moldura delas mostra as mesmas abas, e o menu acende as Chaves
    assert '<a href="/t/base/fontes-tempo-real">Fontes do tempo real</a>' in h
    assert 'href="/t/base/fontes-tempo-real"' not in menu
    h = admin.get("/t/base/fontes-tempo-real").get_data(as_text=True)
    assert '<a href="/t/base/fontes-tempo-real" aria-current="page">Fontes do tempo real</a>' in h
    assert '<a href="/t/base/chaves-fontes">Fontes da Performance</a>' in h
    assert '<a href="/t/base/chaves-fontes?aba=nexus">Nexus</a>' in h and 'aria-current="page">Chaves das fontes</a>' in h
    h = admin.get(PAGINA).get_data(as_text=True)
    assert '<a href="/t/base/fontes-tempo-real">Fontes do tempo real</a>' in h
    h = admin.get("/t/comando/contestacoes").get_data(as_text=True)
    assert "Este Nexus não tem a chave das contestações." in h and "/t/base/chaves-nexus" in h


# ── o token do GitHub do repositório do PCM (16/10/2026: o servidor não tinha; o Publicar no App parava) ───────────
class _Resp:
    def __init__(self, status, corpo=None, headers=None):
        self.status_code, self._corpo, self.headers = status, corpo or {}, headers or {}

    def json(self):
        return self._corpo


class _GitHub:
    """O GitHub que só responde ao GET do repositório (a conferência da tela só lê)."""

    def __init__(self, resp):
        self.resp, self.pedidos = resp, []

    def get(self, url, headers=None, params=None, timeout=None):
        self.pedidos.append(url)
        return self.resp


TOKEN = "ghp_" + "a1B2" * 9


def _gravar_token(c, valor):
    return c.post(URL, data={"codigo": _codigo(c), "chave": "NEXUS_PCM_GITHUB_TOKEN", "acao": "gravar", "valor": valor})


def test_o_token_do_github_do_pcm_pela_tela(app, admin, tmp_path):
    from nexus.pcm import publicar as PB
    gh = _GitHub(_Resp(200, {"permissions": {"push": True}}, {"X-OAuth-Scopes": "repo, gist"}))
    app.config["NEXUS_PCM_GITHUB_SESSAO"] = gh
    assert PB.token(app.config) == ("", "")
    r = _gravar_token(admin, TOKEN)
    assert r.status_code == 303 and gh.pedidos == ["https://api.github.com/repos/fillipefigueiro-source/gridco-pcm-data"]
    h = admin.get(PAGINA).get_data(as_text=True)
    assert "GitHub do PCM" in h and "pode gravar nele" in h and TOKEN not in h
    assert TOKEN not in (tmp_path / "dados" / K.ARQUIVO).read_text(encoding="utf-8")
    with app.app_context():
        assert PB.token(app.config) == (TOKEN, "Base → Chaves do Nexus")


@pytest.mark.parametrize("valor, resp, pedaco", [
    ("abc123", None, "não parece um token do GitHub"),
    (TOKEN, _Resp(401), "recusou o token"),
    (TOKEN, _Resp(404), "não enxerga o repositório"),
    (TOKEN, _Resp(200, {"permissions": {"push": False}}), "só lê o repositório"),
    (TOKEN, _Resp(200, {"permissions": {"push": True}}, {"X-OAuth-Scopes": "gist, read:org"}), "não tem o escopo repo"),
])
def test_token_do_github_que_nao_serve_nao_grava(app, admin, valor, resp, pedaco):
    from nexus.pcm import publicar as PB
    app.config["NEXUS_PCM_GITHUB_SESSAO"] = _GitHub(resp or _Resp(200, {"permissions": {"push": True}}))
    r = _gravar_token(admin, valor)
    assert r.status_code == 400 and pedaco in r.get_data(as_text=True)
    assert PB.token(app.config) == ("", "") and "Chaves das fontes" in PB.SEM_TOKEN


# ── a aba IA: as 3 vagas da NVIDIA (14/11/2026) ────────────────────────────────────────────────────────────────────────
def test_a_aba_ia_tem_as_tres_vagas_do_openrouter_e_confere_antes_de_gravar(app, admin, monkeypatch):
    """Levi, 14/11/2026: "Cria um campo no nexus chamado de IA [...] BOTE SLOTS PARA 3 CHAVES, QUANDO UMA ACABAR USE A
    OUTRA"; depois, "troca as keys da nvidea pelo do openrouter mesmo! aí fica 3"."""
    from nexus.auth import chaves as CHV
    from nexus.comando import ia as IA
    h = admin.get("/t/base/chaves-fontes?aba=ia").get_data(as_text=True)
    assert '<a href="/t/base/chaves-fontes?aba=ia" aria-current="page">IA</a>' in h
    # as 3 da Nexus IA e a 4ª, só do OS Creator (15/11/2026)
    assert h.count('name="chave" value="OPENROUTER_API_KEY') == 4 and "NVIDIA_API_KEY" not in h
    assert 'name="chave" value="OPENROUTER_API_KEY_OS_CREATOR"' in h and "chave 4 (só para o OS Creator)" in h
    assert "NEXUS_CONTESTACAO" not in h and "OPENROUTER_API_KEY" not in admin.get(PAGINA).get_data(as_text=True)
    codigo = re.search(r'name="codigo" value="([^"]+)"', h).group(1)

    class R:
        status_code = 200
    monkeypatch.setattr("requests.get", lambda url, **k: R())
    chave2 = "sk-or-v1-" + "2" * 40
    r = admin.post(URL, data={"codigo": codigo, "chave": "OPENROUTER_API_KEY_2", "acao": "gravar", "valor": chave2})
    assert r.status_code == 303 and r.headers["Location"].endswith("/t/base/chaves-fontes?aba=ia")
    with app.app_context():
        assert IA.vagas(app.config, "openrouter") == [("chave 2", chave2)]      # a 1 vazia: a 2 responde
        assert IA.padrao(app.config) == "nemotron"
    # a recusada (401) não grava
    R.status_code = 401
    r = admin.post(URL, data={"codigo": codigo, "chave": "OPENROUTER_API_KEY_3", "acao": "gravar",
                              "valor": "sk-or-v1-" + "3" * 40})
    assert r.status_code == 400 and "recusou a chave" in r.get_data(as_text=True)
    assert CHV.CHAVES["OPENROUTER_API_KEY_3"]["grupo"] == "ia" and "NVIDIA_API_KEY_1" not in CHV.CHAVES


def test_a_chave_do_openrouter_pela_aba_ia_vence_a_do_env(app, admin, monkeypatch):
    """14/11/2026, Levi: "bora pela openrouter": uma vaga do OpenRouter na aba IA, conferida pela página da chave (sem
    gastar pedido); a da tela vence a do .env, e sem ela vale a do .env."""
    from nexus.comando import ia as IA
    h = admin.get("/t/base/chaves-fontes?aba=ia").get_data(as_text=True)
    assert 'name="chave" value="OPENROUTER_API_KEY"' in h
    codigo = re.search(r'name="codigo" value="([^"]+)"', h).group(1)
    r = admin.post(URL, data={"codigo": codigo, "chave": "OPENROUTER_API_KEY", "acao": "gravar", "valor": "nvapi-errada-1234567890"})
    assert r.status_code == 400 and "começa com sk-or-" in r.get_data(as_text=True)

    class R:
        status_code = 200
    vistos = []
    monkeypatch.setattr("requests.get", lambda url, **k: vistos.append((url, k["headers"]["Authorization"])) or R())
    chave = "sk-or-v1-" + "c" * 40
    app.config["OPENROUTER_API_KEY"] = "sk-or-v1-do-env"
    with app.app_context():
        assert IA.chave(app.config, "openrouter") == "sk-or-v1-do-env"          # sem a da tela, a do .env
    r = admin.post(URL, data={"codigo": codigo, "chave": "OPENROUTER_API_KEY", "acao": "gravar", "valor": chave})
    assert r.status_code == 303 and r.headers["Location"].endswith("?aba=ia")
    assert vistos == [("https://openrouter.ai/api/v1/key", f"Bearer {chave}")]
    with app.app_context():
        assert IA.chave(app.config, "openrouter") == chave and IA.padrao(app.config) == "nemotron"
    assert chave not in admin.get("/t/base/chaves-fontes?aba=ia").get_data(as_text=True)


def test_a_chave_4_e_so_do_os_creator(app, admin, monkeypatch):
    """15/11/2026, Levi: "esse 4° slot terá o objetivo de servir demandas do OS Creator": a Nexus IA não a usa e o OS
    Creator a lê por `ia.chave_os_creator`."""
    from nexus.comando import ia as IA

    class R:
        status_code = 200
    monkeypatch.setattr("requests.get", lambda url, **k: R())
    h = admin.get("/t/base/chaves-fontes?aba=ia").get_data(as_text=True)
    codigo = re.search(r'name="codigo" value="([^"]+)"', h).group(1)
    chave4 = "sk-or-v1-" + "4" * 40
    r = admin.post(URL, data={"codigo": codigo, "chave": "OPENROUTER_API_KEY_OS_CREATOR", "acao": "gravar", "valor": chave4})
    assert r.status_code == 303
    with app.app_context():
        assert IA.chave_os_creator(app.config) == chave4
        assert IA.vagas(app.config, "openrouter") == [] and IA.chave(app.config, "openrouter") == ""


def test_a_chave_da_anthropic_e_conferida_pela_ficha_do_haiku(monkeypatch):
    """18/11/2026, Levi: "consegui uma chave API do claude [...] onde devo colar?" (Base › Chaves das fontes › IA). A
    conferência lê a ficha do Claude Haiku 5.5 (não gasta crédito); a recusada e o formato errado não gravam."""
    import sys
    import types

    from nexus.auth import chaves as CH
    assert CH.CHAVES["ANTHROPIC_API_KEY"]["grupo"] == "ia"
    pedidos = []

    class _Erro(Exception):
        status_code = 401

    class _Cli:
        def __init__(self, **kw):
            self.models = types.SimpleNamespace(retrieve=lambda mid: pedidos.append((kw["api_key"], mid)))
    falso = types.ModuleType("anthropic")
    falso.Anthropic = _Cli
    for nome in ("AuthenticationError", "PermissionDeniedError", "NotFoundError", "APIStatusError", "APIConnectionError"):
        setattr(falso, nome, type(nome, (_Erro,), {}))
    monkeypatch.setitem(sys.modules, "anthropic", falso)
    chave = "sk-ant-api03-" + "a" * 40
    dito = CH._conferir_anthropic(chave)                     # os dois que o Nexus usa: a pergunta e a madrugada
    assert "Sonnet 5.6" in dito and "Haiku 5.5" in dito
    assert {m for _c, m in pedidos} == {"claude-sonnet-5-6", "claude-haiku-5-5"} and {c for c, _m in pedidos} == {chave}
    with pytest.raises(CH.Recusada, match="sk-ant-"):
        CH._conferir_anthropic("sk-or-v1-" + "a" * 40)                  # a do OpenRouter no lugar errado

    def recusa(mid):
        raise falso.AuthenticationError("x")
    _Cli.__init__ = lambda self, **kw: setattr(self, "models", types.SimpleNamespace(retrieve=recusa))
    with pytest.raises(CH.Recusada, match="recusou"):
        CH._conferir_anthropic(chave)


def test_a_tela_e_uma_lista_que_abre_a_linha_recusada(app, admin, livro):
    """15/12/2026, Levi: "tá crescendo muito e tá tendo que scrollar demais". Eram 21 cartões com o formulário aberto;
    agora é uma linha por chave, fechada, com a faixa do que falta no alto. A chave recusada volta com a linha dela
    aberta e o erro dentro dela, não no alto da página."""
    h = admin.get(PAGINA).get_data(as_text=True)
    assert 'class="chv-kpis"' in h and 'id="chv-busca"' in h and "Só as que faltam" in h
    linhas = re.findall(r'<details class="chv-linha" id="([A-Z0-9_]+)"[^>]*data-falta="[01]"( open)?>', h)
    nexus = [n for n, d in K.CHAVES.items() if not d.get("grupo")]
    assert sorted(n for n, _ in linhas) == sorted(nexus)                  # uma linha por chave da aba
    assert not any(aberta for _, aberta in linhas)                       # todas fechadas
    assert "Ligar nesta máquina" in h and "Chaves e endereços" in h
    r = _gravar(admin, "isto não é chave")
    h = r.get_data(as_text=True)
    assert r.status_code == 400
    abertas = re.findall(r'<details class="chv-linha" id="([A-Z0-9_]+)"[^>]*data-falta="[01]" open>', h)
    assert abertas == [NOME]
    linha = h[h.index(f'<details class="chv-linha" id="{NOME}"'):]
    assert "não é a chave privada" in linha[:linha.index("</details>")]     # o erro dentro da linha
    assert h.count("Nada mudou.") == 1                                    # e não repetido no alto
