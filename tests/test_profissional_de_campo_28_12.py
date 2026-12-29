"""O setor Profissional de campo (28/12/2026). Levi: "sempre que um profissional de campo logar no Nexus, ele vai ter aquela
visão ali do técnico [...] a visão dele vai ser limitada a isso. Um check qualquer porta que ele possa acessar que não seja da
responsabilidade dele".

O caso: o setor passava pelo portão dos setores de escritório, que só tranca o que é de torre. Com as 39 telas marcadas e as "de
todos", 315 das 718 portas (rota × método) abriam para ele, 106 delas de gravar. O teste das portas percorre TODA rota do Nexus:
a rota nova nasce fechada para ele, e quem a abrir tem de passar por aqui. Banco falso; nomes de mentira."""
import re

import pytest
from test_campo_visao import banco  # noqa: F401
from test_tecnico_visao_25_12 import (ACESSOS, CAIXA, CHEFE, EU, TELAS, _como, _demanda, _h, _html, _main, campo,  # noqa: F401
                                      chefe, eu)

from nexus.auth import ROTAS_PUBLICAS
from nexus.auth import setor_telas as ST
from nexus.cadastro import setor_ids as SID
from nexus.cadastro import setores as S
from nexus.campo import tecnicos

BASE = "http://pg.falso"
SEM_USINA = "sem-usina@exemplo.test"
# fora da torre dele: entrar, sair, o tema, a saúde, os arquivos da página e o fim da janela de login
LIVRES = {"auth.entrar", "auth.sair", "casca.tema", "casca.saude", "static", "casca.janela_entrou"}


@pytest.fixture
def setor(app, campo):          # noqa: F811
    """O setor 14 no banco falso, com o técnico 1 e uma pessoa que não executa em usina nenhuma. As telas do setor estão
    marcadas como estavam em produção: de propósito, a marca não vale."""
    n = 1
    while n < SID.PROFISSIONAL_CAMPO:
        n = S.criar("Profissional de Campo" if n == SID.PROFISSIONAL_CAMPO - 1 else f"Setor {n + 1}", app.config, BASE,
                    campo)["setor_id"]
    S.definir([{"id": 801, "email": EU, "ficha": None, "por": ""}, {"id": 802, "email": SEM_USINA, "ficha": None, "por": ""}],
              SID.PROFISSIONAL_CAMPO, app.config, BASE, campo)
    with app.app_context():
        velhas = {"zeladoria/financeiro", "campo/rondas", "os/historico", "chamados/garantias"}
        ST.gravar(SID.PROFISSIONAL_CAMPO, velhas, velhas, app.config, BASE, campo)
    ST.limpar()
    return campo


def _portas(app, email):
    """{(método, rota)} que o portão deixa passar. Só o `before_request` roda: nenhuma tela executa."""
    import time

    from flask import session
    abertas = set()
    for r in app.url_map.iter_rules():
        valores = {a: 1 if type(r._converters.get(a)).__name__ in ("IntegerConverter", "FloatConverter") else "x" for a in r.arguments}
        for m in r.methods - {"HEAD", "OPTIONS"}:
            with app.test_request_context(r.build(valores, append_unknown=False)[1], method=m):
                session.update(logado=True, admin=False, via="microsoft", ms_ate=time.time() + 3600,
                               usuario={"email": email, "nome": "X", "perfil": ""})
                if app.preprocess_request() is None and r.endpoint not in ROTAS_PUBLICAS:
                    abertas.add((m, r.rule, r.endpoint))
    return abertas


def test_so_a_torre_dele_abre_em_toda_rota_do_nexus(app, setor):
    abertas = _portas(app, EU)
    fora = {x for x in abertas if not x[1].startswith("/t/tecnico/") and x[2] not in LIVRES}
    assert not fora, sorted(fora)
    da_torre = {x for x in abertas if x[1].startswith("/t/tecnico/")}
    assert {f"/t/tecnico/{t}" for t in TELAS} <= {x[1] for x in da_torre}
    # as quatro de gravar: a pergunta e a sugestão dos pontos, a resposta da demanda dele e o motivo da tarefa não feita
    assert {x[1] for x in da_torre if x[0] != "GET"} == {"/t/tecnico/pontos/perguntar", "/t/tecnico/pontos/sugerir",
                                                         "/t/tecnico/caixa/<demanda_id>/passo",
                                                         "/t/tecnico/os/<int:numero>/justificar"}


def test_ele_entra_no_inicio_do_tecnico_com_as_oito_telas_e_sem_marca_nenhuma(app, setor):
    c = _como(app, EU)
    assert c.get("/").headers["Location"].endswith("/t/tecnico/inicio")
    casca = _html(c, "/t/tecnico/inicio").split("<main", 1)[0]
    menu = casca.split('<nav class="menu"', 1)[1]
    assert set(re.findall(r'href="(/t/[^"]+)"', menu)) == {f"/t/tecnico/{t}" for t in TELAS}
    assert "Profissional de Campo" in casca and "data-abre-sino" not in casca
    # o que as marcas velhas, as telas "de todos" e as livres dos setores abririam
    for url in ("/t/zeladoria/financeiro", "/t/campo/rondas", "/os/", "/t/campo/equipe", "/t/comando/contratos",
                "/t/comando/caixa-de-entrada", "/t/base/personalizacao", "/t/sso/voltar?para=x", "/t/menu/busca"):
        assert c.get(url).status_code == 403, url


def test_quem_nao_executa_em_usina_nenhuma_nao_ganha_porta(app, setor):
    assert {x[2] for x in _portas(app, SEM_USINA)} <= LIVRES
    r = _como(app, SEM_USINA).get("/")
    html = r.get_data(as_text=True)
    assert r.status_code == 403 and "ainda não tem usina" in html and "Técnicos por usina" in html
    assert not re.search(r'href="/t/(?!tecnico)', html.split("</header>", 1)[1])          # nem um link para onde ele não entra


def test_sem_ler_os_tecnicos_fecha_e_diz_que_e_leitura(app, setor, monkeypatch):
    def fora(*a):
        raise tecnicos.SemLeitura("banco fora")
    monkeypatch.setattr(tecnicos, "tecnico_do_login", fora)
    r = _como(app, EU).get("/t/tecnico/os")
    assert r.status_code == 403 and "Não consegui ler" in r.get_data(as_text=True)


def test_o_radar_e_a_visao_do_gestor_nao_somam_nada(app, setor, monkeypatch):
    from nexus.campo import gestores
    from nexus.zeladoria import acesso as ZA
    monkeypatch.setattr(ZA, "aprovado", lambda *a: True)
    monkeypatch.setattr(gestores, "gestor_do_login", lambda app, email, esperar=False: {"pessoa_id": 1, "nome": "X"})
    c = _como(app, EU)
    for url in ("/t/campo/gestor", "/t/zeladoria/visao-geral"):
        assert c.get(url).status_code == 403, url
    # o passe que ele já tivesse do SSO dos fornecedores não abre a Gestão pelas marcas velhas da Zeladoria
    with app.app_context():
        assert ST.telas_do_email(app.config, EU) == {f"tecnico/{t}" for t in TELAS}


def test_o_tecnico_sem_setor_tambem_perde_as_livres_dos_setores(app, campo):         # noqa: F811
    c = _como(app, EU)
    assert c.get("/t/tecnico/inicio").status_code == 200
    for url in ("/t/base/personalizacao", "/t/sso/voltar?para=x", "/t/menu/busca"):
        assert c.get(url).status_code == 403, url


def test_em_acessos_o_setor_mostra_as_telas_fixas_e_nao_grava(app, setor, logado):
    html = _main(_html(logado, f"{ACESSOS}?setor={SID.PROFISSIONAL_CAMPO}"))
    assert "Sempre as telas do técnico" in html and "Salvar as telas de" not in html
    assert html.count("data-do-setor checked disabled") == len(TELAS) and 'name="tela" value=' not in html
    assert "ainda sem setor também entra com elas (hoje, 2)" in re.sub(r"\s+", " ", html) and "Técnicos sem setor" not in html
    cod = re.search(r'name="codigo" value="([^"]+)"', html).group(1)
    antes = len(ST.ler(BASE, setor, forcar=True)["decisoes"])
    r = logado.post(ACESSOS, data={"codigo": cod, "acao": "telas_setor", "setor": str(SID.PROFISSIONAL_CAMPO), "tela": ["pcm/quadro"]})
    assert r.status_code == 400 and "nada foi gravado" in r.get_data(as_text=True)
    # o "Aplicar a todos os setores" passa por fora dele
    logado.post(ACESSOS, data={"codigo": cod, "acao": "secao_todos", "setor": "1", "torre": "pcm", "tela": ["pcm/quadro"]})
    novas = ST.ler(BASE, setor, forcar=True)["decisoes"][antes:]
    assert novas and SID.PROFISSIONAL_CAMPO not in {d["setor_id"] for d in novas}


def test_ele_recebe_a_demanda_como_tecnico(app, chefe, setor, logado):          # noqa: F811
    """Recebe como técnico, como os sem setor, e não aparece como setor de escritório."""
    j = _como(app, CHEFE["email"], CHEFE["nome"]).get("/t/comando/caixa-de-entrada/demandas/pessoas").get_json()
    assert _h(EU).lower() in {p["hmac"] for p in j["tecnicos"]}
    assert _h(EU).lower() not in {p["hmac"] for p in j["pessoas"]}
    _demanda(app, chefe)
    html = _html(_como(app, EU), CAIXA)
    assert "Foto do trafo" in html and '<b class="menu-conta"' in html
