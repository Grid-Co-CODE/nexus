"""A conta da empresa terceira no link da OS de zeladoria (07/12/2026; desenho em
`docs/superpowers/specs/2026-12-07-conta-empresa-terceira-design.md`). Levi: "o jeito que tá aí com o CPF não dá certo
não"; "Uma conta por empresa (nome de usuário e fodase!)"; "Pro cara fazer a APR ele tem que fazer a integração";
"Quando esquece a senha a zeladoria pode criar um link novo". Banco falso, Radar falso, relógio parado; empresas,
pessoas e usinas fictícias."""
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from nexus.cadastro.cifra import Cofre
from nexus.sso import contas as C
from nexus.sso import gravacao as G
from nexus.sso import leitura
from nexus.sso import limite
from nexus.sso import osg
from nexus.sso import osg_rotas as O
from nexus.sso import tabelas as T
from tests.test_sso_api import CHAVE, SITE, _cab, banco, sso  # noqa: F401 — as fixtures do SSO

BRT = timezone(timedelta(hours=-3))
AGORA = datetime(2026, 12, 8, 9, 0, tzinfo=BRT)          # terça
ORIGEM = {"Origin": "http://localhost"}
SENHA = "segredo-da-y"
RADAR = {
    "ordens_servico": [
        {"id": 1, "numero": "15872", "usina_texto": "Usina Teste", "servico": "Roçagem", "fornecedor_texto": "EMPRESA Y",
         "data": "2026-12-07", "status": "aberta", "excluido": False},
        {"id": 2, "numero": "15999", "usina_texto": "Usina Dois", "servico": "Lavagem", "fornecedor_texto": "Empresa Z",
         "data": "2026-12-07", "status": "aberta", "excluido": False},
        {"id": 3, "numero": "16001", "usina_texto": "Usina Três", "servico": "Poda", "fornecedor_texto": "Empresa Y",
         "data": "2026-12-01", "status": "concluida", "excluido": False}],
    "fornecedores": [
        {"id": "f-y", "empresa": "Empresa Y", "contato": "Contato Y", "telefone": "(85) 90000-0001", "excluido": False},
        {"id": "f-z", "empresa": "Empresa Z", "contato": "Contato Z", "telefone": None, "excluido": False},
        {"id": "f-velho", "empresa": "Empresa Velha", "excluido": True}],
}


@pytest.fixture
def conta(sso, monkeypatch):
    radar = {k: [dict(x) for x in v] for k, v in RADAR.items()}
    monkeypatch.setattr(O, "_radar", lambda: radar)
    monkeypatch.setattr(O, "_agora", lambda: AGORA)
    with sso.app_context():
        sso.g = G.do_app(sso.config)
    sso.radar = radar
    return sso


def _link(app, fornecedor="f-y", por="zeladoria@exemplo.test"):
    with app.test_request_context():                                      # a zeladoria gera pela tela (o endereço público)
        return C.gerar_link(app.g, fornecedor, por)


def _caminho(url):
    return url[url.index("/t/sso/"):]


def _criar(app, cli, url, usuario="empresa.y", senha=SENHA, senha2=None):
    return cli.post(_caminho(url), headers=ORIGEM, json={"usuario": usuario, "senha": senha,
                                                         "senha2": senha if senha2 is None else senha2})


def _conta_y(app, cli):
    r = _criar(app, cli, _link(app))
    assert r.status_code == 200, r.get_json()
    return r


def _url_os(app, numero="15872", resto=""):
    with app.app_context():
        return f"/t/sso/os/{numero}/{O.selo_de(numero)}{resto}"


def _entrar(app, cli, numero="15872", usuario="empresa.y", senha=SENHA):
    return cli.post(_url_os(app, numero, "/entrar"), headers=ORIGEM, json={"usuario": usuario, "senha": senha})


def _cab_os(app, cli, numero="15872"):
    r = _entrar(app, cli, numero)
    assert r.status_code == 200, r.get_json()
    return {**ORIGEM, "X-OSG-Passe": r.get_json()["passe"]}


def _aprovar(app, nome="Fulano de Tal", empresa="EMPRESA Y "):
    p = next(x for x in app.g.estado["abas"]["iv_presencas"] if x["nome_completo"] == nome)
    p.update(status_aprovacao="aprovado", empresa_contratada=empresa)


def _apr(*nomes, **mais):
    return {"data": "2026-12-08", "aberta_em": "2026-12-08T08:30:00-03:00",
            "linha": {"id": str(uuid.uuid4()), "descricao_tarefa": "Roçagem da área norte",
                      "atividades": ["Roçagem e limpeza de vegetação"], "instalacoes_desenergizadas": [],
                      "epis": ["Capacete com jugular"], "riscos": {"Superfície quente": "conforme"},
                      "assinaturas": [{"nome": n, "assinatura_base64": "data:image/png;base64,AAAA"} for n in nomes],
                      "observacoes": None, "desvios_urls": []}, **mais}


# ── o link de senha ─────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_link_cria_a_conta_e_vale_uma_vez(conta):
    cli = conta.test_client()
    url = _link(conta)
    assert "/t/sso/conta/" in url
    pagina = cli.get(_caminho(url)).get_data(as_text=True)
    assert "Empresa Y" in pagina and "segredo" not in pagina
    r = _criar(conta, cli, url, usuario=" Empresa.Y ")
    j = r.get_json()
    assert r.status_code == 200 and j["ok"] and j["passe"] and j["ir"].endswith("/t/sso/terceiro")
    c = C.conta_do_fornecedor(conta.g.estado["abas"], "f-y")
    assert c["usuario"] == "empresa.y" and c["senha_hash"].startswith("scrypt:") and SENHA not in c["senha_hash"]
    assert C.situacao(c) == "ativa"
    de_novo = _criar(conta, cli, url, usuario="outro.nome")
    assert de_novo.status_code == 410 and "já foi usado" in de_novo.get_json()["erro"]
    assert cli.get(_caminho(url)).status_code == 410


def test_o_link_novo_mata_o_velho(conta):
    cli = conta.test_client()
    velho = _link(conta)
    novo = _link(conta)
    assert velho != novo
    assert _criar(conta, cli, velho).status_code == 410
    assert _criar(conta, cli, novo).status_code == 200
    assert C.situacao(C.conta_do_fornecedor(conta.g.estado["abas"], "f-y")) == "ativa"


def test_o_link_vence_em_7_dias(conta, monkeypatch):
    url = _link(conta)
    monkeypatch.setattr(C, "LINK_S", -1)
    r = _criar(conta, conta.test_client(), url)
    assert r.status_code == 410 and "venceu" in r.get_json()["erro"]


def test_o_link_mexido_e_404(conta):
    assert conta.test_client().get("/t/sso/conta/nada-disso").status_code == 404


@pytest.mark.parametrize("usuario, senha, senha2, frase", [
    ("ab", SENHA, None, "usuário"),
    ("tem espaço", SENHA, None, "usuário"),
    ("empresa.y", "curta", None, "8"),
    ("empresa.y", SENHA, "outra-senha", "não são iguais"),
])
def test_usuario_e_senha_fora_da_regra(conta, usuario, senha, senha2, frase):
    r = _criar(conta, conta.test_client(), _link(conta), usuario=usuario, senha=senha, senha2=senha2)
    assert r.status_code == 400 and frase in r.get_json()["erro"]


def test_usuario_nao_se_repete_entre_empresas(conta):
    cli = conta.test_client()
    _conta_y(conta, cli)
    r = _criar(conta, cli, _link(conta, "f-z"), usuario="EMPRESA.Y")
    assert r.status_code == 400 and "já é de outra empresa" in r.get_json()["erro"]


def test_fornecedor_excluido_ou_que_nao_existe_nao_ganha_link(conta):
    for f in ("f-velho", "f-nenhum"):
        with conta.test_request_context(), pytest.raises(C.Invalido):
            C.gerar_link(conta.g, f, "zeladoria@exemplo.test")


# ── entrar ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_entrar_na_os_com_usuario_e_senha(conta):
    cli = conta.test_client()
    _conta_y(conta, cli)
    cab = _cab_os(conta, cli)
    r = cli.get(_url_os(conta, resto="/dia"), headers=cab)
    assert r.status_code == 200 and r.get_json()["os"]["numero"] == "15872"


def test_o_cpf_nao_entra_mais(conta):
    cli = conta.test_client()
    _conta_y(conta, cli)
    r = cli.post(_url_os(conta, resto="/entrar"), headers=ORIGEM, json={"cpf": "000.000.000-00"})
    assert r.status_code == 400 and "usuário" in r.get_json()["erro"]


def test_senha_errada_nao_entra(conta):
    cli = conta.test_client()
    _conta_y(conta, cli)
    r = _entrar(conta, cli, senha="errada-123")
    assert r.status_code == 401 and r.get_json()["erro"] == "Usuário ou senha não conferem."
    r = _entrar(conta, cli, usuario="ninguem")
    assert r.status_code == 401 and r.get_json()["erro"] == "Usuário ou senha não conferem."


def test_os_de_outra_empresa_recusada(conta):
    cli = conta.test_client()
    _conta_y(conta, cli)
    r = _entrar(conta, cli, "15999")
    assert r.status_code == 403 and "outra empresa" in r.get_json()["erro"]
    cab = _cab_os(conta, cli)
    assert cli.get(_url_os(conta, "15999", "/dia"), headers=cab).status_code == 403


def test_conta_desativada_sai_de_todos_os_celulares(conta):
    cli = conta.test_client()
    _conta_y(conta, cli)
    cab = _cab_os(conta, cli)
    c = C.conta_do_fornecedor(conta.g.estado["abas"], "f-y")
    with conta.app_context():
        C.desativar(conta.g, c["id"], "zeladoria@exemplo.test")
    assert cli.get(_url_os(conta, resto="/dia"), headers=cab).status_code == 401
    r = _entrar(conta, cli)
    assert r.status_code == 403 and "desativada" in r.get_json()["erro"]
    with conta.app_context():
        C.reativar(conta.g, c["id"], "zeladoria@exemplo.test")
    assert _entrar(conta, cli).status_code == 200


def test_senha_nova_derruba_o_passe_antigo(conta):
    cli = conta.test_client()
    _conta_y(conta, cli)
    cab = _cab_os(conta, cli)
    assert _criar(conta, cli, _link(conta), senha="outra-senha-1").status_code == 200   # esqueceu: link novo
    assert cli.get(_url_os(conta, resto="/dia"), headers=cab).status_code == 401
    assert _entrar(conta, cli, senha="outra-senha-1").status_code == 200


def test_o_passe_antigo_do_cpf_nao_vale(conta):
    cli = conta.test_client()
    with conta.app_context():
        velho = O._passe_serializador().dumps({"n": "15872", "c": "hmac", "nome": "Fulano", "p": None})
    r = cli.get(_url_os(conta, resto="/dia"), headers={**ORIGEM, "X-OSG-Passe": velho})
    assert r.status_code == 401 and "usuário" in r.get_json()["erro"]


def test_tentativas_de_entrar_tem_teto(conta):
    cli = conta.test_client()
    _conta_y(conta, cli)
    codigos = [_entrar(conta, cli, senha="errada-123").status_code for _ in range(limite.TETOS["entrar"] + 1)]
    assert codigos[-1] == 429 and set(codigos[:-1]) == {401}
    limite.zerar()


# ── a lista das OS da empresa ───────────────────────────────────────────────────────────────────────────────────────
def test_a_empresa_ve_so_as_proprias_os_abertas(conta):
    cli = conta.test_client()
    r = _conta_y(conta, cli)
    cab = {**ORIGEM, "X-OSG-Passe": r.get_json()["passe"]}
    j = cli.get("/t/sso/terceiro/oss", headers=cab).get_json()
    assert j["empresa"] == "Empresa Y"
    assert [o["numero"] for o in j["oss"]] == ["15872"]                   # a 15999 é da Z; a 16001 fechou
    with conta.app_context():
        assert j["oss"][0]["link"].endswith(f"/t/sso/os/15872/{O.selo_de('15872')}")
    assert cli.get("/t/sso/terceiro/oss", headers=ORIGEM).status_code == 401
    pagina = cli.get("/t/sso/terceiro").get_data(as_text=True)
    assert "15872" not in pagina and "Empresa Y" not in pagina             # a página não leva dado antes do login


def test_entrar_pela_lista_das_os(conta):
    cli = conta.test_client()
    _conta_y(conta, cli)
    r = cli.post("/t/sso/terceiro/entrar", headers=ORIGEM, json={"usuario": "empresa.y", "senha": SENHA})
    assert r.status_code == 200 and r.get_json()["empresa"] == "Empresa Y"
    assert cli.post("/t/sso/terceiro/entrar", headers={"Origin": "https://outro.test"},
                    json={"usuario": "empresa.y", "senha": SENHA}).status_code == 403


# ── a APR só com integração ─────────────────────────────────────────────────────────────────────────────────────────
def test_a_apr_so_com_quem_tem_integracao(conta):
    cli = conta.test_client()
    _conta_y(conta, cli)
    cab = _cab_os(conta, cli)
    _aprovar(conta)
    r = cli.post(_url_os(conta, resto="/apr"), headers=cab, json=_apr("Fulano Tal", "Sem Integracao Nenhuma"))
    assert r.status_code == 400
    erro = r.get_json()["erro"]
    assert "Sem Integracao Nenhuma" in erro and "Fulano" not in erro and "integração" in erro
    r = cli.post(_url_os(conta, resto="/apr"), headers=cab, json=_apr("Fulano Tal"))
    assert r.status_code == 200, r.get_json()
    apr = [a for a in conta.g.estado["abas"]["apr_submissoes"] if a.get("os_link") == "15872"][0]
    assert apr["responsavel"] == "Fulano Tal" and apr["empresa_contratada"] == "EMPRESA Y"


def test_o_dia_sugere_a_equipe_com_integracao(conta):
    cli = conta.test_client()
    _conta_y(conta, cli)
    _aprovar(conta)
    _aprovar(conta, "Ciclano Importado", empresa="Empresa Z")
    j = cli.get(_url_os(conta, resto="/dia"), headers=_cab_os(conta, cli)).get_json()
    assert j["equipe"] == ["Fulano de Tal"]                                # a pessoa da Z não aparece para a Y


def test_o_rdo_leva_o_responsavel_da_apr_do_dia(conta):
    cli = conta.test_client()
    _conta_y(conta, cli)
    cab = _cab_os(conta, cli)
    _aprovar(conta)
    assert cli.post(_url_os(conta, resto="/apr"), headers=cab, json=_apr("Fulano de Tal")).status_code == 200
    foto = "http://localhost/t/sso/storage/v1/object/public/diario-midia/osg/15872/2026-12-08/f{}.jpg"
    r = cli.post(_url_os(conta, resto="/rdo"), headers=cab, json={"data": "2026-12-08", "linha": {
        "id": str(uuid.uuid4()), "fotos": [{"name": f"f{i}.jpg", "url": foto.format(i),
                                            "path": f"osg/15872/2026-12-08/f{i}.jpg"} for i in range(5)],
        "avanco": "trecho", "avanco_pct": 10}})
    assert r.status_code == 200, r.get_json()
    rdo = [x for x in conta.g.estado["abas"]["diario_registros"] if x.get("os_link") == "15872"][0]
    assert rdo["responsavel"] == "Fulano de Tal"


# ── o dado ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_conta_vai_cifrada_ao_banco_e_volta(conta, banco):
    cli = conta.test_client()
    _conta_y(conta, cli)
    conta.g.persistir()
    bruto = banco.linhas(T.LIVRO_TERCEIROS, T.ABA_CONTAS)
    assert len(bruto) == 1
    b = bruto[0]
    assert b["fornecedor_id"] == "f-y"
    assert Cofre.eh_cifrado(b["usuario"]) and Cofre.eh_cifrado(b["senha_hash"]) and Cofre.eh_cifrado(b["empresa"])
    volta = leitura.ler_banco("http://pg.falso", banco, Cofre(CHAVE))["abas"][T.ABA_CONTAS][0]
    assert volta["usuario"] == "empresa.y" and volta["senha_hash"].startswith("scrypt:")


def test_o_banco_sem_o_livro_das_contas_carrega_vazio(banco):
    assert not [k for k in banco.abas if k[0] == T.LIVRO_TERCEIROS]
    est = leitura.ler_banco("http://pg.falso", banco, Cofre(CHAVE))
    assert est["abas"][T.ABA_CONTAS] == [] and est["tipos"][T.ABA_CONTAS]["geracao"] == "integer"


def test_a_api_do_site_nao_le_as_contas(conta):
    cli = conta.test_client()
    _conta_y(conta, cli)
    r = cli.get(f"/t/sso/api/v/{T.ABA_CONTAS}", headers=_cab(conta, "gestor@exemplo.test"))
    assert r.status_code >= 400 and "scrypt" not in r.get_data(as_text=True)


def test_o_livro_das_contas_tem_dono_no_catalogo():
    from nexus.dados import catalogo
    livro = next(lv for lv in catalogo.LIVROS if lv.nome == T.LIVRO_TERCEIROS)
    assert T.ABA_CONTAS in livro.abas


def test_rotas_novas_sao_publicas_e_estao_na_lista():
    from nexus.auth import ROTAS_PUBLICAS
    from nexus.sso import api
    novas = {"sso.conta_pagina", "sso.conta_criar", "sso.terceiro_pagina", "sso.terceiro_entrar", "sso.terceiro_oss"}
    assert novas <= api.PUBLICAS and novas <= ROTAS_PUBLICAS


def test_a_empresa_da_os_casa_pelo_nome_sem_acento_caixa_nem_espaco():
    assert osg.chave_empresa(" EMPRESA  Ý ") == osg.chave_empresa("empresay")
    assert osg.chave_empresa("Empresa Y") != osg.chave_empresa("Empresa Z")
