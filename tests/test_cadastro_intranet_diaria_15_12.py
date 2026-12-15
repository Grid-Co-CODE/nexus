"""A análise diária da intranet e a cópia do banco junto com o Aplicar (15/12/2026).

Levi, 15/12/2026, depois de aplicar a 1ª atualização do Registro mestre pela intranet: "Ué, mas esse botão que eu apertei
de aplicar a atualização do registro não foi? [...] tem que dar para subir direto no registro mestre hoje. E outra, todo
dia ao entrar no Nexus de manhã, tem que ter rodado essa análise do intranet para eu analisar e ver se aprova ou não. Aí
aparece só para mim, mas tem que ter diariamente". Os dados são inventados (os do teste da leitura, de 14/12).
"""
import io
import json
import re
from datetime import datetime, timedelta

import pytest

from nexus import create_app
from nexus.cadastro import banco as B
from nexus.cadastro import importar_csv as ic
from nexus.cadastro import intranet as I
from nexus.cadastro import intranet_diaria as D
from nexus.cadastro import ligacoes as L
from nexus.cadastro import publicacao as P
from nexus.cadastro.cifra import gerar_chave
from nexus.cadastro.servico import Carga

from conftest import SENHA_TESTE
from test_cadastro_intranet_14_12 import CFG, Graph, _limpo, _tabelas  # noqa: F401 — o _limpo é fixture automática

ATUALIZAR = "/t/base/registro-mestre/atualizar"
FONTES = {"Fracttal · Classificação 1": [{"chave": "Thopen - Brodowski - SP", "codigo": "BRD-001",
                                          "nome": "Thopen - Brodowski - SP"}]}
DIA = datetime(2026, 12, 16, 6, 5, tzinfo=D._BRT)


@pytest.fixture
def graph(monkeypatch):
    g = Graph(_tabelas())
    monkeypatch.setattr(I, "_pedir", g)
    monkeypatch.setattr(I, "_token", lambda cfg: "token-de-teste")
    return g


@pytest.fixture
def relogio(monkeypatch):
    """O relógio dos dois módulos, que o teste adianta."""
    r = {"agora": DIA}
    monkeypatch.setattr(D, "_agora", lambda: r["agora"])
    monkeypatch.setattr(P, "_agora", lambda: r["agora"])
    return r


@pytest.fixture
def app_d(tmp_path):
    app = create_app({"NEXUS_SECRET_KEY": "chave-de-teste", "NEXUS_SENHA_ADMIN": SENHA_TESTE,
                      "NEXUS_CHAVE_CADASTRO": gerar_chave(), "NEXUS_ARMAZEM_LOCAL": str(tmp_path / "cadastro.json"),
                      "NEXUS_DADOS": str(tmp_path / "dados")})
    app.config.update({"TESTING": True, "SESSION_COOKIE_SECURE": False, "NEXUS_LIGACOES_FONTES_TESTE": FONTES})
    app.config.update({k: v for k, v in CFG.items() if k != "TESTING"})
    from nexus.cadastro.telas import servico
    with app.app_context():
        servico().aplicar_carga(Carga(
            entidades={
                "equipes": [{"id": "1", "ordem": 1, "valores": {"nome": "SP Leste 01"}}],
                "pessoas": [{"id": "1", "ordem": 1, "valores": {"nome": "Fulana Prado", "vinculo": "Supervisor"}},
                            {"id": "2", "ordem": 2, "valores": {"nome": "Ana Maria Lima",
                                                                "vinculo": "Colaborador de campo"}}],
                "clientes": [{"id": "1", "ordem": 1, "valores": {"nome": "Thopen"}}],
                "usinas": [{"id": "1", "ordem": 1, "valores": {
                    "nome": "Brodowski", "codigo": "BRD-001", "id_bd": "UFV-001", "status": "A MOBILIZAR",
                    "potencia_contratual": 6.93, "uf": "SP", "equipe": "1", "cliente": "1", "tensao_linha": "34,5 kV",
                    "n_transformador": 4}}],
            },
            listas={"status_usina": ["OPERAÇÃO", "A MOBILIZAR"], "uf": ["SP", "MA"], "regiao": ["Sudeste", "Nordeste"],
                    "vinculo": ["Colaborador de campo", "Supervisor"]},
        ))
        L.calcular(app.config, servico())
    return app


@pytest.fixture
def cli(app_d):
    c = app_d.test_client()
    assert c.post("/entrar", data={"senha": SENHA_TESTE}).status_code == 302
    return c


def _srv(app):
    from nexus.cadastro.telas import servico
    return servico()


def _rodar(app):
    with app.app_context():
        return D.rodar(app.config, _srv(app), [])


def _previa(cli, rota=ATUALIZAR + "/intranet", metodo="post"):
    r = getattr(cli, metodo)(rota)
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "Prévia da atualização" in html, html[:600]
    return (html, re.search(r'name="token" value="([^"]+)"', html).group(1),
            re.findall(r'name="campos" value="([^"]+)"', html))


def _aplicar(cli, token, campos):
    r = cli.post(ATUALIZAR + "/aplicar", data={"token": token, "campos": campos})
    assert r.status_code == 303
    return cli.get(r.headers["Location"]).get_data(as_text=True)


def _banco(app, monkeypatch, no_banco=()):
    """O banco de mentira (o do teste das Ligações): devolve a lista do que a publicação mandou."""
    enviados = []
    app.config["GRIDCO_SQL_TOKEN"] = "token-de-teste"
    monkeypatch.setattr(B, "ler_anteriores", lambda base, sessao=None: {})
    monkeypatch.setattr(B, "ler_de_para", lambda base, sessao=None: list(no_banco))
    monkeypatch.setattr(B, "sincronizar", lambda conteudo, base, token, sessao=None: enviados.append(conteudo)
                        or {"inserted": 0, "updated": 1})
    return enviados


def _aba(conteudo: bytes, aba: str) -> list[dict]:
    from openpyxl import load_workbook
    ws = load_workbook(io.BytesIO(conteudo), read_only=True)[aba]
    linhas = list(ws.iter_rows(values_only=True))
    return [dict(zip(linhas[0], l)) for l in linhas[1:]]


def _sino(cli) -> str:
    """O HTML da bandeja de notificações de uma página qualquer."""
    html = cli.get(ATUALIZAR).get_data(as_text=True)
    m = re.search(r'<details class="sino-topo.*?</details>', html, re.S)
    return m.group(0) if m else ""


# ── a cópia do banco sai junto com o Aplicar ────────────────────────────────────────────────────────────────────────

def test_o_aplicar_publica_a_copia_do_banco(cli, app_d, graph, monkeypatch, relogio):
    """O caso de 15/12: 153 usinas aplicadas e o banco com o cadastro de 08/12. Agora o que foi aplicado chega ao banco no
    mesmo clique, pelas regras do botão das Ligações."""
    enviados = _banco(app_d, monkeypatch)
    _, token, campos = _previa(cli)
    html = _aplicar(cli, token, campos)
    assert "1 usina(s) atualizada(s)</strong> pela intranet" in html
    assert "Publicado no banco em 16/12 06:05" in html and "não foi publicada" not in html
    assert len(enviados) == 1
    usina = next(u for u in _aba(enviados[0], "usinas") if u["nome"] == "Brodowski")
    assert usina["status"] == "OPERAÇÃO"                                   # o banco recebe o que o Aplicar gravou
    with app_d.app_context():
        e = P.estado(app_d.config)
        assert e["ok"] and not e["andando"] and "a atualização do Registro mestre" in e["origem"]
        assert P.aviso(app_d.config) is None
    assert "não foi publicado no banco" not in _sino(cli)


def test_a_publicacao_que_perderia_ligacao_nao_sai_sozinha_e_o_administrador_e_avisado(cli, app_d, graph, monkeypatch,
                                                                                         relogio):
    """O que só a pessoa decide continua dela: a publicação que deixaria sem usina uma chave que o banco liga não sai por
    causa do Aplicar. A tela da atualização diz, o sino do administrador avisa, e o aviso some quando a publicação sai."""
    with app_d.app_context():
        srv = _srv(app_d)
        app_d.config["NEXUS_LIGACOES_FONTES_TESTE"] = {"Fracttal · Classificação 1": FONTES["Fracttal · Classificação 1"] + [
            {"chave": "Thopen - Sem Par - SP", "codigo": "ZZZ999", "nome": "Thopen - Sem Par - SP"}]}
        L.calcular(app_d.config, srv)
        novas = B.de_para(srv, L.ler(app_d.config)["fontes"], L.carregar_regras(app_d.config))
    sem = next(l for l in novas if l[0] in (None, ""))                      # o buraco desta máquina
    no_banco = [dict(zip(B.CAB_DE_PARA, l)) for l in novas if l is not sem]
    no_banco.append({"usina_id": 1, "sistema": sem[1], "chave_externa": sem[2], "casou_por": "manual (27/10)"})
    enviados = _banco(app_d, monkeypatch, no_banco)
    _, token, campos = _previa(cli)
    html = _aplicar(cli, token, campos)
    assert enviados == [] and "1 usina(s) atualizada(s)" in html           # o Registro mestre gravou; o banco, não
    assert "A cópia do banco não foi publicada" in html and "perderia ligações do de-para" in html
    assert "/t/base/governanca#ligacoes" in html
    sino = _sino(cli)
    assert "O cadastro não foi publicado no banco" in sino and "/t/base/governanca#ligacoes" in sino
    # quem não é administrador não recebe
    app_d.config["NEXUS_SENHA"] = "senha-do-time"
    outro = app_d.test_client()
    outro.post("/entrar", data={"senha": "senha-do-time"})
    assert "não foi publicado no banco" not in outro.get("/").get_data(as_text=True)
    # o botão que recusa não cria pendência nova, e o que publica tira o aviso
    monkeypatch.setattr(B, "ler_de_para", lambda base, sessao=None: [])
    r = cli.post("/t/base/ligacoes/publicar", data={})
    assert "Publicado no banco" in r.headers["Location"].replace("+", " ") and len(enviados) == 1
    assert "não foi publicado no banco" not in _sino(cli)
    assert "A cópia do banco não foi publicada" not in cli.get(ATUALIZAR).get_data(as_text=True)


def test_sem_o_token_ou_com_a_chave_desligada_o_aplicar_nao_publica(cli, app_d, graph, monkeypatch, relogio):
    """A máquina sem o token do banco (o PC) não publica nem cria pendência; a chave do ambiente desliga no servidor."""
    _, token, campos = _previa(cli)
    html = _aplicar(cli, token, campos)
    assert "atualizada(s)" in html and "banco" not in html.split("Pela intranet")[0].lower()
    with app_d.app_context():
        assert P.estado(app_d.config) is None and not P.ligado(app_d.config)
    enviados = _banco(app_d, monkeypatch)
    app_d.config["NEXUS_CADASTRO_PUBLICAR_AO_APLICAR"] = "0"
    with app_d.app_context():
        assert not P.ligado(app_d.config) and P.publicar_por_tras(app_d, _srv(app_d), "teste") is False
    assert enviados == []


def test_a_publicacao_que_o_reinicio_cortou_vira_aviso(app_d, relogio):
    """O Nexus reinicia a cada deploy: a publicação que ficou "andando" há mais de 10 min não terminou, e avisa."""
    cfg = app_d.config
    with app_d.app_context():
        P.registrar(cfg, {"ok": False}, "a atualização do Registro mestre", andando=True)
        assert P.para_a_tela(cfg)["fase"] == "andando" and P.aviso(cfg) is None
        relogio["agora"] = DIA + timedelta(minutes=11)
        assert P.para_a_tela(cfg)["fase"] == "falhou" and "reiniciou" in P.para_a_tela(cfg)["msg"]
        assert "não terminou" in P.aviso(cfg)["detalhe"]
        relogio["agora"] = DIA + timedelta(days=8)                          # depois de uma semana é história
        assert P.aviso(cfg) is None
        # a recusa por falta do token não é publicação tentada
        P.registrar(cfg, {"ok": False, "motivo": "sem_token", "msg": "x"}, "o botão")
        assert P.estado(cfg)["andando"] is True


# ── a análise diária ────────────────────────────────────────────────────────────────────────────────────────────────

def test_a_analise_roda_uma_vez_por_dia_das_seis_em_diante(app_d, graph, relogio):
    cfg = app_d.config
    with app_d.app_context():
        relogio["agora"] = DIA.replace(hour=5, minute=59)
        assert not D.devido(cfg)
        relogio["agora"] = DIA
        assert D.devido(cfg) and D.ligado(cfg)
    d = _rodar(app_d)
    assert d["erro"] == "" and d["tentativas"] == 1 and d["resumo"]["mudam"] == 1
    with app_d.app_context():
        assert not D.devido(cfg)                                            # já rodou hoje: o deploy não repete
        relogio["agora"] = DIA + timedelta(days=1)
        assert D.devido(cfg)                                                # amanhã, de novo
        assert D.guardada(cfg) is None and D.aviso(cfg) is None             # a de ontem não é a de hoje
        cfg["NEXUS_INTRANET_DIARIA"] = "0"
        assert not D.ligado(cfg)
        cfg["NEXUS_INTRANET_DIARIA"] = "1"
        cfg["NEXUS_MS_CLIENT_SECRET"] = ""                                  # sem a credencial não liga
        assert not D.ligado(cfg)


def test_o_que_fica_guardado_e_o_resumo_em_claro_e_a_previa_cifrada(app_d, graph, relogio):
    """O resumo só tem contagens e nomes de coluna; a prévia (CNPJ, endereço, ficha de pessoa) fica cifrada e abre igual."""
    with app_d.app_context():
        viva = D.analisar(app_d.config, _srv(app_d), [])
    d = _rodar(app_d)
    r = d["resumo"]
    assert r["usinas"] == 2 and r["casadas"] == 1 and r["mudam"] == 1 and r["novas"] == 1 and r["pessoas"] >= 1
    assert {c["campo"] for c in r["colunas"]} >= {"status", "tensao_linha", "instalacao"}
    pasta = D.caminho(app_d.config).parent
    guardado = "".join(p.read_text(encoding="utf-8") for p in pasta.glob("intranet_diaria*"))
    for segredo in ("Rodovia de Teste", "2000000001", "44555666000199", "Fulana", "Ana Maria", "HOLDING DE TESTE"):
        assert segredo not in guardado
    with app_d.app_context():
        aberta = D.previa(app_d.config, _srv(app_d))
    assert aberta["diaria"] == "2026-12-16" and aberta["arquivo"] == "Intranet, análise de 16/12 às 06:05"
    for k in ("mudancas", "por_campo", "pessoas", "sem_par", "novos_valores", "equipes_novas", "vazios"):
        assert aberta[k] == json.loads(json.dumps(viva[k], ensure_ascii=False)), k


def test_o_administrador_recebe_o_aviso_abre_a_previa_pronta_e_aprova(cli, app_d, graph, relogio):
    """O caminho inteiro do pedido: de manhã o aviso está no sino, só do administrador; o clique abre a prévia guardada
    (sem ler a intranet de novo); o Aplicar grava como o da leitura na hora, e o aviso sai."""
    assert "Intranet:" not in _sino(cli)                                     # antes da análise, nada
    _rodar(app_d)
    pedidos = len(graph.pedidos)
    sino = _sino(cli)
    assert "Intranet: 1 usina muda" in sino and "1 usina nova" in sino and "análise das 06:05" in sino
    assert ATUALIZAR + "/hoje" in sino and "Ver e aprovar" in sino
    html = cli.get(ATUALIZAR).get_data(as_text=True)
    assert "Análise de hoje, 06:05: 1 usina muda" in html and ATUALIZAR + "/hoje" in html
    # quem não é administrador não recebe o aviso nem abre a prévia
    app_d.config["NEXUS_SENHA"] = "senha-do-time"
    outro = app_d.test_client()
    outro.post("/entrar", data={"senha": "senha-do-time"})
    assert "Intranet:" not in outro.get("/").get_data(as_text=True)
    assert "Prévia da atualização" not in outro.get(ATUALIZAR + "/hoje").get_data(as_text=True)
    html, token, campos = _previa(cli, ATUALIZAR + "/hoje", "get")
    assert len(graph.pedidos) == pedidos                                     # a prévia veio do disco
    assert "Intranet, análise de 16/12 às 06:05" in html and "Não aprovar" in html and "UFV-002" in html
    assert {"status", "tensao_linha", "n_transformador", "instalacao", "responsavel_om"} <= set(campos)
    html = _aplicar(cli, token, campos)
    assert "1 usina(s) atualizada(s)</strong> pela intranet" in html and "não aprovada" not in html
    with app_d.app_context():
        u = _srv(app_d).registro("usinas", "1")
        assert (u.valores["status"], u.valores["tensao_linha"], u.valores["n_transformador"]) == ("OPERAÇÃO", "34,5", 5)
        assert u.valores["instalacao"] == "2000000001 2000000002" and u.valores["responsavel_om"] == "1"
        assert D.guardada(app_d.config)["decidida"]["como"] == "aplicada"
    assert "Intranet:" not in _sino(cli)
    assert cli.get(ATUALIZAR + "/hoje").status_code == 302                   # decidida: não abre de novo
    assert "(aprovada)" in cli.get(ATUALIZAR).get_data(as_text=True)
    # no dia seguinte, com tudo aplicado e a usina nova já vista, não há o que avisar
    relogio["agora"] = DIA + timedelta(days=1)
    d = _rodar(app_d)
    assert d["resumo"]["mudam"] == 0 and d["resumo"]["novas"] == 0 and d["resumo"]["pessoas"] == 0
    assert "Intranet:" not in _sino(cli)
    assert "Análise de hoje, 06:05: nada a mudar" in cli.get(ATUALIZAR).get_data(as_text=True)


def test_nao_aprovar_guarda_a_recusa_ate_a_intranet_mudar_o_valor(cli, app_d, graph, relogio):
    """O caso da UFV-046: a diferença que o administrador não aprova não volta no sino toda manhã; volta só se a intranet
    mudar aquele valor. O valor recusado não fica escrito."""
    _rodar(app_d)
    html, token, _ = _previa(cli, ATUALIZAR + "/hoje", "get")
    r = cli.post(ATUALIZAR + "/recusar", data={"token": token}, headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403
    r = cli.post(ATUALIZAR + "/recusar", data={"token": token})
    assert r.status_code == 303 and "nao=" in r.headers["Location"]
    html = cli.get(r.headers["Location"]).get_data(as_text=True)
    assert "não aprovadas" in html and "Voltar a propor" in html and "(não aprovada)" in html
    assert cli.post(ATUALIZAR + "/recusar", data={"token": token}).status_code == 410     # vale uma vez
    with app_d.app_context():
        assert _srv(app_d).registro("usinas", "1").valores["status"] == "A MOBILIZAR"    # nada foi gravado
        guardado = D.caminho_recusas(app_d.config).read_text(encoding="utf-8")
        assert "UFV-001|status" in guardado and "OPERAÇÃO" not in guardado and "2000000001" not in guardado
    assert "Intranet:" not in _sino(cli)
    # amanhã a intranet diz o mesmo: nada é proposto, nada avisa
    relogio["agora"] = DIA + timedelta(days=1)
    d = _rodar(app_d)
    assert d["resumo"]["mudam"] == 0 and d["resumo"]["pessoas"] == 0 and d["resumo"]["recusadas"] >= 5
    assert "Intranet:" not in _sino(cli)
    # a leitura na hora também respeita, e diz por que ficou de fora
    html = cli.post(ATUALIZAR + "/intranet").get_data(as_text=True)
    assert "Nada a mudar" in html and "Não aprovada por você" in html
    # a intranet muda UM valor recusado: só ele volta a ser proposto
    graph.t["Usinas"][0]["TensaoLinhaKV"] = 13.8
    relogio["agora"] = DIA + timedelta(days=2)
    d = _rodar(app_d)
    assert d["resumo"]["mudam"] == 1 and [c["campo"] for c in d["resumo"]["colunas"]] == ["tensao_linha"]
    assert "Intranet: 1 usina muda" in _sino(cli)
    # "Voltar a propor" esquece as recusas
    r = cli.post(ATUALIZAR + "/repropor")
    assert r.status_code == 303 and "voltam=" in r.headers["Location"]
    assert "voltam a ser propostas" in cli.get(r.headers["Location"]).get_data(as_text=True)
    html, _, campos = _previa(cli)
    assert {"status", "tensao_linha", "instalacao"} <= set(campos)


def test_a_coluna_desmarcada_no_aplicar_fica_como_nao_aprovada(cli, app_d, graph, relogio):
    """Em 15/12 o Levi aplicou 11 de 12 colunas: a que ficou de fora é o "não aprovo" dela, e não volta amanhã."""
    _rodar(app_d)
    _, token, campos = _previa(cli, ATUALIZAR + "/hoje", "get")
    html = _aplicar(cli, token, [c for c in campos if c != "status"])
    assert "1 diferença desmarcada ficou como não aprovada" in html
    with app_d.app_context():
        u = _srv(app_d).registro("usinas", "1")
        assert u.valores["status"] == "A MOBILIZAR" and u.valores["n_transformador"] == 5
    relogio["agora"] = DIA + timedelta(days=1)
    d = _rodar(app_d)
    assert d["resumo"]["mudam"] == 0 and d["resumo"]["recusadas"] == 1
    assert "Intranet:" not in _sino(cli)


def test_a_usina_nova_da_intranet_avisa_uma_vez(cli, app_d, graph, relogio):
    """A atualização não cria usina, mas a que aparece na intranet não passa calada: avisa até ser vista, e só de novo
    quando aparecer outra."""
    _rodar(app_d)
    _, token, campos = _previa(cli, ATUALIZAR + "/hoje", "get")
    _aplicar(cli, token, campos)
    graph.t["Usinas"].append({"id": "157", "Title": "Usina Inventada 3", "IDUsina": "UFV-003", "Status": "A MOBILIZAR",
                              "ClienteRefLookupId": "4"})
    relogio["agora"] = DIA + timedelta(days=1)
    d = _rodar(app_d)
    assert d["resumo"]["mudam"] == 0 and d["resumo"]["novas"] == 1
    sino = _sino(cli)
    assert "Intranet: 1 usina nova" in sino
    html = cli.get(ATUALIZAR).get_data(as_text=True)
    assert "1 usina nova na intranet" in html
    # só usina nova, nada a aprovar: abrir a prévia é o visto
    html = cli.get(ATUALIZAR + "/hoje").get_data(as_text=True)
    assert "UFV-003" in html and "Nada a mudar" in html
    assert "Intranet:" not in _sino(cli)
    relogio["agora"] = DIA + timedelta(days=2)
    assert _rodar(app_d)["resumo"]["novas"] == 0


def test_a_leitura_que_falha_tenta_de_novo_e_so_entao_avisa(cli, app_d, graph, relogio):
    graph.status = {"Usinas": 503}
    cfg = app_d.config
    for n in range(1, D.TENTATIVAS + 1):
        with app_d.app_context():
            assert D.devido(cfg)
        d = _rodar(app_d)
        assert d["erro"] and d["tentativas"] == n and d["resumo"] is None
        if n < D.TENTATIVAS:
            assert "análise da intranet" not in _sino(cli)                   # uma falha não acende o sino
    with app_d.app_context():
        assert not D.devido(cfg)                                            # chegou ao teto: para de tentar hoje
    sino = _sino(cli)
    assert "A análise da intranet de hoje não rodou" in sino
    assert "token-de-teste" not in sino and "sharepoint" not in sino.lower()
    assert "não leu a intranet" in cli.get(ATUALIZAR).get_data(as_text=True)
    assert cli.get(ATUALIZAR + "/hoje").status_code == 302
    # a intranet volta: a análise do dia seguinte roda normal
    graph.status = {}
    relogio["agora"] = DIA + timedelta(days=1)
    assert _rodar(app_d)["erro"] == ""


def test_a_previa_guardada_nao_abre_se_o_registro_mudou_depois(cli, app_d, graph, relogio):
    _rodar(app_d)
    with app_d.app_context():
        srv = _srv(app_d)
        u = srv.registro("usinas", "1")
        srv.salvar("usinas", "1", {"n_transformador": "7"}, u.versao, "teste")
        assert srv.registro("usinas", "1").versao != u.versao
    r = cli.get(ATUALIZAR + "/hoje")
    html = r.get_data(as_text=True)
    assert "O Registro mestre mudou depois da análise de hoje" in html and "Prévia da atualização" not in html


def test_a_diferenca_recusada_nao_cria_valor_de_lista_nem_equipe(app_d, graph):
    """A diferença recusada não deixa rastro no cadastro: o status novo não entra na lista e a equipe nova não nasce."""
    graph.t["Usinas"][0]["Status"] = "EM COMISSIONAMENTO"
    graph.t["Equipes"][0]["Title"] = "SP Oeste 09"
    with app_d.app_context():
        srv = _srv(app_d)
        livre = D.analisar(app_d.config, srv, [])
        assert livre["novos_valores"] and "SP Oeste 09" in livre["equipes_novas"]
        assert D.recusar(app_d.config, livre, "teste") >= 2
        de_novo = D.analisar(app_d.config, srv, [])
    assert de_novo["mudancas"] == [] and de_novo["pessoas"] == []
    assert de_novo["novos_valores"] == {} and de_novo["equipes_novas"] == []
    assert sum(de_novo["recusados"].values()) >= 2 and ic.ROTULO_PESSOAS in de_novo["recusados"]


def test_a_previa_do_csv_nao_tem_o_nao_aprovar(cli, app_d):
    csv = "ID da usina;Status\nUFV-001;OPERAÇÃO\n".encode("utf-8-sig")
    r = cli.post(ATUALIZAR, data={"arquivo": (io.BytesIO(csv), "operacao.csv")}, content_type="multipart/form-data")
    html = r.get_data(as_text=True)
    assert "Prévia da atualização" in html and "Não aprovar" not in html and "csv-recusar" not in html
    token = re.search(r'name="token" value="([^"]+)"', html).group(1)
    assert cli.post(ATUALIZAR + "/recusar", data={"token": token}).status_code == 400


def test_o_laco_roda_a_analise_uma_vez_e_so_o_servidor_o_liga(app_d, graph, relogio, monkeypatch):
    """Uma volta do laço roda a análise devida e a seguinte não repete; quem liga o laço é o servir.py, nunca o create_app
    (teste não fala com a rede), e nos testes a thread não nasce com a análise desligada."""
    from pathlib import Path
    with app_d.app_context():
        d = D.uma_volta(app_d)
        assert d["erro"] == "" and d["resumo"]["mudam"] == 1
        assert D.uma_volta(app_d) is None
    assert D._LACO["thread"] is None                                         # o create_app não ligou nada
    # sem a credencial a volta não roda (e passa a rodar quando ela chega, sem reinício)
    relogio["agora"] = DIA + timedelta(days=1)
    segredo = app_d.config["NEXUS_MS_CLIENT_SECRET"]
    app_d.config["NEXUS_MS_CLIENT_SECRET"] = ""
    with app_d.app_context():
        assert D.uma_volta(app_d) is None
        app_d.config["NEXUS_MS_CLIENT_SECRET"] = segredo
        assert D.uma_volta(app_d)["dia"] == "2026-12-17"
    app_d.config["NEXUS_INTRANET_DIARIA"] = "0"
    D.ligar(app_d)
    assert D._LACO["thread"] is None
    raiz = Path(__file__).resolve().parent.parent
    assert "intranet_diaria.ligar(app)" in (raiz / "servir.py").read_text(encoding="utf-8")
    assert "intranet_diaria" not in (raiz / "nexus" / "__init__.py").read_text(encoding="utf-8")


def test_a_ficha_nova_recusada_volta_se_uma_usina_ainda_aponta_para_ela(app_d, graph):
    """Recusadas só as fichas das pessoas (a caixa desmarcada) e aplicado o resto: a usina que ganharia um responsável
    sem ficha não pode ficar com uma mudança que aparece todo dia e nunca grava; a ficha nova volta com ela."""
    graph.t["Colaboradores"][0]["Title"] = "Pessoa Inventada Nova"          # o gestor da usina, sem ficha no Nexus
    with app_d.app_context():
        srv = _srv(app_d)
        livre = D.analisar(app_d.config, srv, [])
        novas = [m for m in livre["pessoas"] if m["acao"] == "criar"]
        assert novas and any(str(v).startswith(ic.NOVA_PESSOA) for m in livre["mudancas"] for v in m["formulario"].values())
        D.recusar(app_d.config, {"pessoas": livre["pessoas"]}, "teste")     # só a caixa das pessoas ficou de fora
        de_novo = D.analisar(app_d.config, srv, [])
    apontadas = {str(v) for m in de_novo["mudancas"] for v in m["formulario"].values() if str(v).startswith(ic.NOVA_PESSOA)}
    assert apontadas and {ic.NOVA_PESSOA + m["chave"] for m in de_novo["pessoas"] if m["acao"] == "criar"} >= apontadas


def test_a_falha_inesperada_vai_ao_log_e_a_tela_so_recebe_o_tipo(cli, app_d, graph, relogio, monkeypatch):
    """A mensagem de um erro que não é da leitura pode levar endereço (o do login tem o id do tenant): ao arquivo e ao
    sino vai só o tipo."""
    def quebra(cfg):
        raise OSError("https://login.exemplo/33333333-3333-4333-8333-333333333333/token recusou")
    monkeypatch.setattr(I, "ler", quebra)
    d = _rodar(app_d)
    assert d["erro"] == "falha inesperada (OSError): veja o log do Nexus"
    assert "33333333" not in D.caminho(app_d.config).read_text(encoding="utf-8")
    assert "33333333" not in cli.get(ATUALIZAR).get_data(as_text=True)
