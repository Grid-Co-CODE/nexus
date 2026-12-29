"""As rotas de gravação da torre Zeladoria (etapa 4, 03/11/2026): só onde `NEXUS_ZELADORIA_GRAVA=1`, só da própria
página, com a regra do Radar (aprovado grava; usuários e financeiro, só o HEAD). Banco falso; nomes e e-mails fictícios."""
import pytest

from nexus.cadastro.cifra import Cofre
from nexus.zeladoria import gravacao, leitura
from tests.test_zeladoria_torre import CHAVE, _entrar_como, banco, copiado  # noqa: F401 — as fixtures


@pytest.fixture
def gravando(app, copiado, tmp_path):  # noqa: F811
    app.config.update(NEXUS_ZELADORIA_GRAVA="1", NEXUS_DADOS=str(tmp_path))
    gravacao.esquecer()
    yield copiado
    gravacao.esquecer()


def _sem_o_setor(monkeypatch):
    """No teste o portão por setor fica desligado (vale tudo), e desde 17/12/2026 quem tem a Zeladoria pelo setor entra
    aprovado. Aqui a pessoa chega à torre sem o setor, para provar a régua do servidor com quem não está aprovado."""
    import nexus.torres.zeladoria as Z
    monkeypatch.setattr(Z, "_do_setor", lambda: False)


def _salvar(c, ops, versao=0, **headers):
    return c.post("/t/zeladoria/api/gravar", json={"ops": ops, "versao": versao}, headers=headers)


FORN = [{"op": "upsert", "view": "rf_fornecedores", "linhas": [{"id": "FORN-1", "valor_mes": 950}]}]


def test_sem_a_chave_a_torre_continua_so_leitura(logado, copiado):  # noqa: F811
    assert _salvar(logado, FORN).status_code == 405
    assert logado.get("/t/zeladoria/api/eu").get_json()["grava"] is False
    assert '"somenteLeitura": true' in logado.get("/t/zeladoria/app").get_data(as_text=True)
    assert "só para leitura" in logado.get("/t/zeladoria/visao-geral").get_data(as_text=True)


def test_o_aprovado_salva_e_o_banco_recebe_depois(cliente, gravando, app):
    html = cliente.get("/t/zeladoria/app")          # sem login: o portão leva ao login
    assert html.status_code == 302
    c = _entrar_como(cliente, "fulano@exemplo.com")
    html = c.get("/t/zeladoria/app").get_data(as_text=True)
    assert '"somenteLeitura": false' in html and '"rf_perfis": "user_id"' in html
    tela = c.get("/t/zeladoria/visao-geral").get_data(as_text=True)
    assert "só para leitura" not in tela and "<iframe" in tela
    eu = c.get("/t/zeladoria/api/eu").get_json()
    assert eu["grava"] is True and eu["versao"] == 0
    r = _salvar(c, FORN)
    assert r.status_code == 200 and r.get_json()["versao"] == 1 and r.get_json()["situacao"]["pendente"] is True
    assert c.get("/t/zeladoria/api/rf/rf_fornecedores").get_json()[0]["valor_mes"] == 950    # na hora
    gravacao.do_app(app.config).persistir()
    est = leitura.ler_banco("http://pg.falso", gravando, Cofre(CHAVE))
    assert est["versao"] == 1 and est["abas"]["fornecedores"][0]["valor_mes"] == 950
    assert c.get("/t/zeladoria/api/situacao").get_json()["pendente"] is False


def test_pendente_nao_grava_e_pessoa_nova_espera_o_head(cliente, logado, gravando, monkeypatch):
    _sem_o_setor(monkeypatch)
    p = _entrar_como(cliente, "beltrano@exemplo.com")
    r = _salvar(p, FORN)
    assert r.status_code == 403 and "aprovado" in r.get_json()["erro"]
    novo = _entrar_como(cliente, "novo@exemplo.com")
    novo.get("/t/zeladoria/api/eu")
    novo.get("/t/zeladoria/api/eu")
    head = logado                                  # o administrador vale HEAD
    with head.session_transaction() as s:
        s["admin"] = True
        s["usuario"] = {"email": "", "nome": "Administrador", "perfil": ""}
    perfis = [x for x in head.get("/t/zeladoria/api/rf/rf_perfis").get_json() if x["email"] == "novo@exemplo.com"]
    assert len(perfis) == 1 and perfis[0]["status"] == "pendente"


def test_so_da_propria_pagina(cliente, gravando):
    c = _entrar_como(cliente, "fulano@exemplo.com")
    assert _salvar(c, FORN, **{"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert _salvar(c, FORN, **{"Sec-Fetch-Site": "same-origin"}).status_code == 200


def test_o_financeiro_so_o_head(cliente, logado, gravando):
    corpo = {"args": {"p_cenario_id": "CEN-X", "p_item_ids": ["IT-1"], "p_provisoes": []}, "versao": 0}
    r = logado.post("/t/zeladoria/api/funcao/fin_promover", json=corpo)
    assert r.status_code == 403 and r.get_json()["erro"] == "fin_promover: cenário CEN-X não encontrado"
    c = _entrar_como(cliente, "fulano@exemplo.com")
    r = c.post("/t/zeladoria/api/funcao/fin_promover", json=corpo)
    assert r.status_code == 403 and "só o HEAD" in r.get_json()["erro"]
    assert c.post("/t/zeladoria/api/funcao/fin_inventada", json=corpo).status_code == 403


def test_pedido_torto_e_recusado(cliente, gravando):
    c = _entrar_como(cliente, "fulano@exemplo.com")
    assert c.post("/t/zeladoria/api/gravar", json={"ops": "x"}).status_code == 403
    assert _salvar(c, [{"op": "drop", "view": "rf_fornecedores"}]).status_code == 403
    assert _salvar(c, [{"op": "upsert", "view": "rf_inexistente", "linhas": []}]).status_code in (403, 404)


def test_as_colunas_novas_das_parcelas_gravam_e_voltam(logado, gravando, app):
    """21/12/2026, pedido do HEAD da zeladoria: o pagamento parcial e o novo prazo do financeiro em
    `financeiro_parcelas`, sem mexer na Situação. A cópia do banco não tem as duas colunas: elas entram nos tipos ao ler,
    no fim, e a 1ª gravação as escreve na `atualizacao` do livro. 22/12/2026: `pagamentos_parciais` virou uma lista
    (data + valor de cada pagamento parcial), para o "Já pago" do topo contar cada pedaço no mês em que foi pago."""
    PARC = [{"op": "upsert", "view": "rf_financeiro_parcelas",
             "linhas": [{"id": "P1", "valor_pago_parcial": "350.5", "novo_prazo_financeiro": "2027-01-15",
                         "pagamentos_parciais": [{"data": "2026-12-15", "valor": 70000}]}]}]
    r = _salvar(logado, PARC)
    assert r.status_code == 200, r.get_json()
    gravacao.do_app(app.config).persistir()
    est = leitura.ler_banco("http://pg.falso", gravando, Cofre(CHAVE))
    assert list(est["tipos"]["financeiro_parcelas"])[-4:] == ["valor_pago_parcial", "novo_prazo_financeiro",
                                                              "pagamentos_parciais", "usina_mestre_id"]
    assert est["tipos"]["financeiro_parcelas"]["valor_pago_parcial"] == "numeric"
    assert est["tipos"]["financeiro_parcelas"]["novo_prazo_financeiro"] == "date"
    assert est["tipos"]["financeiro_parcelas"]["pagamentos_parciais"] == "jsonb"
    p1 = next(l for l in est["abas"]["financeiro_parcelas"] if l["id"] == "P1")
    assert (p1["valor_pago_parcial"], p1["novo_prazo_financeiro"]) == (350.5, "2027-01-15")
    assert p1["pagamentos_parciais"] == [{"data": "2026-12-15", "valor": 70000}]
    # número e data ficam em claro no livro, como o `valor_parcela` e a `data_previsto_pagamento`; a lista vai cifrada
    # por padrão, como todo texto/JSON (não é dado pessoal, mas não precisou mexer em `_CLARO` para isso)
    from nexus.zeladoria import tabelas as T
    assert not T.coluna_cifrada("financeiro_parcelas", "valor_pago_parcial", "numeric")
    assert not T.coluna_cifrada("financeiro_parcelas", "novo_prazo_financeiro", "date")
    assert T.coluna_cifrada("financeiro_parcelas", "pagamentos_parciais", "jsonb")
    # o clone manda as três em toda parcela, vazias como nulo/lista vazia (`radar.html`): passa
    vazio = [{"op": "upsert", "view": "rf_financeiro_parcelas",
              "linhas": [{"id": "P3", "valor_pago_parcial": None, "novo_prazo_financeiro": None, "pagamentos_parciais": []}]}]
    assert _salvar(logado, vazio, versao=1).status_code == 200
    # o tipo vale como no Postgres
    ruim = [{"op": "upsert", "view": "rf_financeiro_parcelas", "linhas": [{"id": "P2", "valor_pago_parcial": "abc"}]}]
    assert _salvar(logado, ruim, versao=2).status_code == 403


def test_as_colunas_novas_do_gasto_da_equipe_gravam_e_voltam(logado, gravando, app):
    """28/12/2026, pedido do HEAD da zeladoria: o gasto da Equipe (Primarizado) ganha a mesma Situação do financeiro
    Terceirizado (Pago/Vence em breve/Atrasado) quando `incerto` é true — uma conta lançada sem certeza se já foi
    paga, tipo um aluguel mensal fixo — e `parcela`/`numero_parcelas` marcam um lançamento em série (vários meses de
    uma vez). O gasto comum (a maioria, `incerto` false) não muda: a `data` continua sendo a de verdade, sem Situação."""
    GJ = [{"op": "upsert", "view": "rf_gastos_equipe",
           "linhas": [{"id": "GJ-0001", "incerto": True, "data_previsto_pagamento": "2027-01-10",
                       "data_realizado_pagamento": None, "numero_parcelas": "12", "parcela": "1"}]}]
    r = _salvar(logado, GJ)
    assert r.status_code == 200, r.get_json()
    gravacao.do_app(app.config).persistir()
    est = leitura.ler_banco("http://pg.falso", gravando, Cofre(CHAVE))
    # as 2 colunas de pagamento parcial (29/12/2026) vêm depois destas 5 (28/12/2026) — ver o teste de pagamento
    # parcial abaixo
    assert list(est["tipos"]["gastos_equipe"])[-7:-2] == ["incerto", "data_previsto_pagamento", "data_realizado_pagamento",
                                                           "numero_parcelas", "parcela"]
    assert est["tipos"]["gastos_equipe"]["incerto"] == "boolean"
    assert est["tipos"]["gastos_equipe"]["data_previsto_pagamento"] == "date"
    assert est["tipos"]["gastos_equipe"]["numero_parcelas"] == "numeric"
    g1 = next(l for l in est["abas"]["gastos_equipe"] if l["id"] == "GJ-0001")
    assert (g1["incerto"], g1["data_previsto_pagamento"], g1["numero_parcelas"], g1["parcela"]) == (True, "2027-01-10", 12, 1)
    # o clone manda as cinco em todo gasto, vazias/false como de costume (`radar.html`): passa
    vazio = [{"op": "upsert", "view": "rf_gastos_equipe",
              "linhas": [{"id": "GJ-0002", "incerto": False, "data_previsto_pagamento": None,
                          "data_realizado_pagamento": None, "numero_parcelas": None, "parcela": None}]}]
    assert _salvar(logado, vazio, versao=1).status_code == 200


def test_pagamento_parcial_do_gasto_da_equipe_grava_e_volta(logado, gravando, app):
    """29/12/2026, pedido do HEAD da zeladoria: o mesmo "pagamento parcial" que já existia no financeiro
    Terceirizado (`valor_pago_parcial`/`pagamentos_parciais`, 22/12/2026) agora também no gasto da Equipe — cada
    pedaço pago com sua própria data, pra contar certo no mês em que de fato saiu do caixa."""
    from nexus.zeladoria import tabelas as T
    GJ = [{"op": "upsert", "view": "rf_gastos_equipe",
           "linhas": [{"id": "GJ-0003", "incerto": True, "data_previsto_pagamento": "2026-12-31",
                       "data_realizado_pagamento": None, "numero_parcelas": None, "parcela": None,
                       "valor_pago_parcial": "2000", "pagamentos_parciais": [{"data": "2026-12-29", "valor": 2000}]}]}]
    r = _salvar(logado, GJ)
    assert r.status_code == 200, r.get_json()
    gravacao.do_app(app.config).persistir()
    est = leitura.ler_banco("http://pg.falso", gravando, Cofre(CHAVE))
    assert list(est["tipos"]["gastos_equipe"])[-2:] == ["valor_pago_parcial", "pagamentos_parciais"]
    assert est["tipos"]["gastos_equipe"]["valor_pago_parcial"] == "numeric"
    assert est["tipos"]["gastos_equipe"]["pagamentos_parciais"] == "jsonb"
    g = next(l for l in est["abas"]["gastos_equipe"] if l["id"] == "GJ-0003")
    assert (g["valor_pago_parcial"], g["pagamentos_parciais"]) == (2000, [{"data": "2026-12-29", "valor": 2000}])
    # jsonb/lista vai cifrado por padrão, igual o financeiro_parcelas (22/12/2026); o número continua em claro
    assert T.coluna_cifrada("gastos_equipe", "pagamentos_parciais", "jsonb")
    assert not T.coluna_cifrada("gastos_equipe", "valor_pago_parcial", "numeric")


def test_tabela_nova_nasce_vazia_grava_e_volta_sem_mexer_no_banco(logado, gravando, app, monkeypatch):
    """21/12/2026, Levi: o HEAD da zeladoria cria tabela sem pedir acesso ao banco. A tabela declarada em
    `TABELAS_NOVAS` nasce vazia ao ler (sem ela, "a cópia está incompleta" derrubava a Zeladoria inteira), e a 1ª
    gravação do livro a cria no banco."""
    from nexus.zeladoria import tabelas as T
    monkeypatch.setitem(T.TABELAS, "teste_nova", T.LIVRO_APP)
    monkeypatch.setitem(T.TABELAS_NOVAS, "teste_nova",
                        {"chave": "id", "colunas": [("id", "text"), ("nome", "text"), ("valor", "numeric")]})
    assert logado.get("/t/zeladoria/api/rf/rf_teste_nova").get_json() == []
    ops = [{"op": "upsert", "view": "rf_teste_nova", "linhas": [{"id": "N1", "nome": "Usina Ficticia", "valor": 10}]}]
    assert _salvar(logado, ops).status_code == 200
    gravacao.do_app(app.config).persistir()
    est = leitura.ler_banco("http://pg.falso", gravando, Cofre(CHAVE))
    assert est["abas"]["teste_nova"] == [{"id": "N1", "nome": "Usina Ficticia", "valor": 10}]
    assert est["chaves"]["teste_nova"] == "id" and list(est["tipos"]["teste_nova"]) == ["id", "nome", "valor"]
    # o texto vai cifrado no livro, pela regra de sempre
    assert T.coluna_cifrada("teste_nova", "nome", "text") and not T.coluna_cifrada("teste_nova", "valor", "numeric")


def test_as_declaracoes_de_tabela_e_coluna_nova_estao_em_ordem():
    """O que o HEAD da zeladoria declara sozinho (`nexus/torres/zeladoria/AUTONOMIA.md`) tem de casar com o mapa."""
    from nexus.zeladoria import tabelas as T
    tipos_ok = {"text", "numeric", "integer", "bigint", "boolean", "date", "timestamp with time zone", "jsonb"}
    for aba, d in T.TABELAS_NOVAS.items():
        assert aba in T.TABELAS and T.TABELAS[aba] != T.LIVRO_FRACTTAL, aba
        nomes = [c for c, _t in d["colunas"]]
        assert d["chave"] in nomes and len(nomes) == len(set(nomes)), aba
        assert all(t in tipos_ok for _c, t in d["colunas"]), aba
    for aba, cols in T.COLUNAS_NOVAS.items():
        assert aba in T.TABELAS and aba not in T.TABELAS_NOVAS, aba
        assert all(t in tipos_ok for _c, t in cols), aba
