"""O Registro mestre direto da intranet (14/12/2026): as listas da Operação pelo Microsoft Graph, na mesma prévia do CSV.

Levi, com o e-mail da intranet de 23/11 (a leitura direta liberada para o app do login do Nexus, só leitura): "verifique
se dá para mesmo automatizar"; depois, "pode construir, com prévia e clique". Os casos vêm da comparação de 14/12 (o CSV
exportado à mão de 23/11 contra o pacote da intranet do mesmo dia): o CNPJ só com dígitos na lista e com máscara no CSV,
a data em UTC, o modelo "sem modelo", a usina com cinco unidades consumidoras, o transformador auxiliar numa linha à
parte. Tudo aqui é inventado: o repositório é público.
"""
import json
import re

import pytest

from nexus import create_app
from nexus.auth import chaves
from nexus.cadastro import importar_csv as ic
from nexus.cadastro import intranet as I
from nexus.cadastro.cifra import gerar_chave
from nexus.cadastro.servico import Carga

from conftest import SENHA_TESTE

SITE = "exemplo.sharepoint.com,11111111-1111-4111-8111-111111111111,22222222-2222-4222-8222-222222222222"
IDS = {"site": SITE, "listas": {n: "aaaaaaaa-0000-4000-8000-%012d" % i for i, n in enumerate(I.LISTAS)}}
CFG = {"TESTING": True, "NEXUS_MS_TENANT_ID": "33333333-3333-4333-8333-333333333333", "NEXUS_MS_CLIENT_ID": "app",
       "NEXUS_MS_CLIENT_SECRET": "segredo-de-teste", "NEXUS_INTRANET_IDS": json.dumps(IDS)}


def _tabelas():
    """As 12 listas como o Graph as devolve (número, booleano, data em UTC, ligação como texto)."""
    return {
        "Usinas": [
            {"id": "154", "Title": "Brodowski", "IDUsina": "UFV-001", "Codigo": "BRD-001", "Status": "OPERAÇÃO",
             "CapacidadeMWp": 6.93, "CapacidadeMW": 5.0, "AreaHa": 15.274, "NumeroModulos": 10500.0, "NInversores": 20.0,
             "Tipologia": "SOLO TRACKER", "QtdTCUMotor": 110.0, "NCabine": 5.0, "NSkid": 5.0, "NQGBT": 5.0,
             "Endereco": "Rodovia de Teste, km 4", "Latitude": -5.175778, "Longitude": -42.834806,
             "ContratoAssinado": True, "PrazoContratualMeses": 18.0, "ReceitaMensal": 16430.95,
             "DataMobilizacao": "2025-03-11T02:30:00Z", "CodigoInstalacaoCMMS": "D54BG6KO", "CodigoEquipamentoCMMS": "L4PU",
             "AcessoComandoRemoto": True, "AcessoVisualizacao": False, "Databook": None,
             "Maps": "https://maps.example/x", "PotenciaRealMWp": 6.93, "TensaoLinhaKV": 34.5,
             "ClienteRefLookupId": "4", "EquipeRefLookupId": "26", "MunicipioRefLookupId": "5237",
             "ConcessionariaRefLookupId": "15", "ModuloRefLookupId": "93", "InversorRefLookupId": "16",
             "TrackerRefLookupId": "146", "SPEFaturamentoRefLookupId": "12", "GestorContratoRefLookupId": "54"},
            # quase vazia: o que não veio sai vazio (e vazio não apaga o do Nexus)
            {"id": "155", "Title": "Matões 100", "IDUsina": "UFV-002", "Status": "A MOBILIZAR", "CapacidadeMWp": 2.5,
             "ClienteRefLookupId": "4", "EquipeRefLookupId": "27", "MunicipioRefLookupId": "5238"},
            {"id": "156", "Title": "Linha sem ID da usina"},
        ],
        "Clientes": [{"id": "4", "Title": "Thopen"}],
        "Equipes": [{"id": "26", "Title": "SP Leste 01", "LiderRefLookupId": "54"},
                    {"id": "27", "Title": "MA Leste 01", "LiderRefLookupId": "999"}],
        "Equipe_Membros": [
            {"id": "1", "EquipeRefLookupId": "26", "ColaboradorRefLookupId": "60", "Ativo": True},
            {"id": "2", "EquipeRefLookupId": "26", "ColaboradorRefLookupId": "61", "Ativo": True},
            {"id": "3", "EquipeRefLookupId": "26", "ColaboradorRefLookupId": "62", "Ativo": False},   # passagem encerrada
            {"id": "4", "EquipeRefLookupId": "27", "ColaboradorRefLookupId": "60", "Ativo": True},
            {"id": "5", "EquipeRefLookupId": "27", "ColaboradorRefLookupId": "777", "Ativo": True},   # pessoa que não veio
        ],
        "Colaboradores": [
            {"id": "54", "Title": "Fulana Rodrigues Prado", "Cargo": "Supervisora", "Situacao": "Ativo"},
            {"id": "60", "Title": "Ana Maria Lima", "Cargo": "Técnico de O&M", "Situacao": "Ativo"},
            {"id": "61", "Title": "Beltrano Nunes", "Cargo": "Eletricista", "Situacao": "Desligado"},
            {"id": "62", "Title": "Ciclano Araújo", "Cargo": "Mantenedor", "Situacao": "Ativo"}],
        "Modelos_Equipamento": [
            {"id": "93", "Title": "RSM132-8-665BMDG", "FabricanteRefLookupId": "1", "Potencia": 665.0, "SemModelo": False},
            {"id": "16", "Title": "SUN2000-250KTL-H1", "FabricanteRefLookupId": "2", "Potencia": 250.0, "SemModelo": False},
            {"id": "146", "Title": "Brametal (sem modelo)", "FabricanteRefLookupId": "3", "Potencia": None, "SemModelo": True}],
        "Fabricantes": [{"id": "1", "Title": "Risen"}, {"id": "2", "Title": "Huawei"}, {"id": "3", "Title": "Brametal"}],
        "Municipios": [{"id": "5237", "Nome": "Brodowski", "UF": "SP"}, {"id": "5238", "Nome": "Matões", "UF": "MA"}],
        "Concessionarias": [{"id": "15", "Title": "CPFL Paulista"}],
        "SPEs": [{"id": "12", "Title": "HOLDING DE TESTE S/A", "RazaoSocial": "HOLDING DE TESTE S/A", "CNPJ": "11222333000181"},
                 {"id": "13", "Title": "SPE TESTE 201 LTDA", "RazaoSocial": "SPE TESTE 201 LTDA", "CNPJ": "44555666000199"}],
        "Usina_UnidadesConsumidoras": [
            {"id": "2", "Title": "Brodowski 202", "UsinaRefLookupId": "154", "Instalacao": "2000000002",
             "ContaContrato": "3000000002", "SPERefLookupId": "13", "Ativa": True},
            {"id": "1", "Title": "Brodowski 201", "UsinaRefLookupId": "154", "Instalacao": "2000000001",
             "ContaContrato": "3000000001", "SPERefLookupId": "13", "Ativa": True},
            {"id": "3", "Title": "Brodowski 203", "UsinaRefLookupId": "154", "Instalacao": "2000000003",
             "ContaContrato": "", "SPERefLookupId": "13", "Ativa": False}],                # desativada: fica de fora
        "Usina_Transformadores": [
            {"id": "1", "UsinaRefLookupId": "154", "Tipo": "Principal", "Quantidade": 5.0, "PotenciaKVA": None,
             "Isolamento": "Óleo", "Ativo": True},
            {"id": "2", "UsinaRefLookupId": "154", "Tipo": "Auxiliar", "Quantidade": 1.0, "PotenciaKVA": 30.0,
             "Isolamento": None, "Ativo": True}],
    }


@pytest.fixture(autouse=True)
def _limpo():
    for d in (I._TOKEN, I._MUNICIPIOS):
        d.update(v=None, ate=0.0, de=None)
    I._MODO.clear()
    yield
    I._MODO.clear()


class Graph:
    """O Graph de mentira: devolve as tabelas por lista, em páginas, e guarda cada endereço pedido."""

    def __init__(self, tabelas, pagina=2):
        self.t, self.pagina, self.pedidos, self.recusa, self.status = tabelas, pagina, [], {}, {}
        self.nome = {v: k for k, v in IDS["listas"].items()}

    def __call__(self, url, token):
        assert token == "token-de-teste" and url.startswith(I.GRAPH + "/")
        self.pedidos.append(url)
        nome = self.nome[re.search(r"/lists/([^/]+)/items", url).group(1)]
        if nome in self.status:
            return self.status[nome], {"error": {"code": "accessDenied", "message": "fulano@exemplo.com sem acesso"}}, 0
        modo = 0 if "$select=id&" in url else (1 if "fields($select=" in url else 2)
        if modo in self.recusa.get(nome, ()):
            return 400, {"error": {"code": "invalidRequest", "message": "forma recusada"}}, 0
        inicio = int((re.search(r"[?&]pula=(\d+)", url) or [0, 0])[1])
        itens = [{"id": l["id"], "createdBy": {"user": {"email": "quem@exemplo.com"}},
                  "fields": {**{k: v for k, v in l.items() if k != "id"}, "CPF": "000.000.000-00"}}
                 for l in self.t[nome][inicio:inicio + self.pagina]]
        corpo = {"value": itens}
        if inicio + self.pagina < len(self.t[nome]):
            corpo["@odata.nextLink"] = url.split("&pula=")[0] + f"&pula={inicio + self.pagina}"
        return 200, corpo, 0


@pytest.fixture
def graph(monkeypatch):
    g = Graph(_tabelas())
    monkeypatch.setattr(I, "_pedir", g)
    monkeypatch.setattr(I, "_token", lambda cfg: "token-de-teste")
    return g


# ── das listas para as linhas ───────────────────────────────────────────

def test_as_linhas_saem_das_listas_no_formato_do_csv():
    cab, linhas = I.linhas(_tabelas())
    assert [l[ic.ID] for l in linhas] == ["UFV-001", "UFV-002"]              # a linha sem ID da usina fica de fora
    assert not [c for c in list(ic.COLUNAS) + list(ic.REFS) + [ic.COL_PESSOAS] if c not in cab]   # nenhuma coluna a menos
    a = linhas[0]
    assert (a["Nome"], a["Código"], a["Status"], a["Cliente"], a["Equipe"]) == (
        "Brodowski", "BRD-001", "OPERAÇÃO", "Thopen", "SP Leste 01")
    # número como o CSV escreve, com a precisão inteira da lista; inteiro sem ",0"
    assert (a["Potência contratual (MWp)"], a["Área (ha)"], a["Nº de módulos"], a["Latitude"], a["Receita mensal (R$)"]) == (
        "6,93", "15,274", "10500", "-5,175778", "16430,95")
    assert a["Receita contratual (R$)"] == "295757,1" and a["Prazo contratual (meses)"] == "18"
    assert a["Data de mobilização"] == "10/03/2025"                           # 02:30 UTC ainda é dia 10 em Brasília
    assert (a["Contrato assinado"], a["Acesso comando remoto"], a["Acesso visualização"], a["Databook"]) == (
        "Sim", "Sim", "Não", "")
    assert (a["Fabricante dos módulos"], a["Modelo do módulo"], a["Potência do módulo (W)"]) == ("Risen", "RSM132-8-665BMDG", "665")
    assert (a["Fabricante do tracker"], a["Modelo do tracker"]) == ("Brametal", "")       # "sem modelo" não vira modelo
    assert (a["UF"], a["Cidade"], a["Região"], a["Concessionária"]) == ("SP", "Brodowski", "Sudeste", "CPFL Paulista")
    assert a["CNPJ de faturamento"] == "11.222.333/0001-81"                   # a lista guarda só os dígitos
    # as colunas que o CSV exportado à mão parou de trazer em novembro
    assert (a["Tensão de linha"], a["Tipo transformador"], a["Nº transformadores"], a["Transformador auxiliar"]) == (
        "34,5", "Óleo", "5", "1 × 30 kVA")
    assert a["Instalação"] == "2000000001\n2000000002" and a["Conta contrato"] == "3000000001\n3000000002"
    assert a["Nome SPE"] == "SPE TESTE 201 LTDA" and a["CNPJ"] == "44.555.666/0001-99"    # o titular, uma vez só
    assert a["Responsável O&M"] == a["Supervisor de contrato"] == "Fulana Rodrigues Prado"
    assert a[ic.COL_PESSOAS] == "Ana Maria Lima (Técnico de O&M), Beltrano Nunes (Eletricista · Desligado)"
    assert ic.pessoas_da_celula(a[ic.COL_PESSOAS]) == [("Ana Maria Lima", "Técnico O&M", False),
                                                       ("Beltrano Nunes", "Eletricista O&M", True)]


def test_o_que_nao_veio_sai_vazio_e_a_ligacao_que_nao_resolve_nao_tira_ninguem():
    b = I.linhas(_tabelas())[1][1]
    assert b["Nome"] == "Matões 100" and b["Potência contratual (MWp)"] == "2,5" and b["Região"] == "Nordeste"
    vazias = ("Código", "Latitude", "Contrato assinado", "Data de mobilização", "Tensão de linha", "Nº transformadores",
              "Instalação", "CNPJ de faturamento", "Receita contratual (R$)", "Supervisor de contrato")
    assert [b[c] for c in vazias] == [""] * len(vazias)
    assert b["Responsável O&M"] == ""                                         # o líder aponta para quem não veio
    # a equipe tem dois membros ativos e um deles não veio na lista das pessoas: a coluna fica vazia (não mexe), em vez
    # de listar a equipe com um a menos e a regra do CSV tirar o técnico da usina
    assert b[ic.COL_PESSOAS] == ""


def test_os_conversores():
    assert [I._num(v) for v in (5.0, 0, 0.1 + 0.2, -42.834806, None, "", True, "abc")] == [
        "5", "0", "0,3", "-42,834806", "", "", "", "abc"]
    assert [I._data(v) for v in ("2026-11-23T13:39:41Z", "2026-11-23T02:00:00Z", "2026-11-23", "", "x")] == [
        "23/11/2026", "22/11/2026", "23/11/2026", "", ""]
    assert [I._cnpj(v) for v in ("11222333000181", "11.222.333/0001-81", "123", None)] == [
        "11.222.333/0001-81", "11.222.333/0001-81", "123", ""]
    assert [I._id(v) for v in ("154", 154, 154.0, None)] == ["154", "154", "154", ""]


# ── a leitura pelo Graph ────────────────────────────────────────────────

def test_a_leitura_pede_so_as_colunas_e_segue_as_paginas(graph):
    t = I.ler(CFG)
    assert t == _tabelas() or {k: len(v) for k, v in t.items()} == {k: len(v) for k, v in _tabelas().items()}
    assert len(t["Equipe_Membros"]) == 5 and len(t["Usinas"]) == 3            # 3 e 2 páginas de 2
    # o item volta só com o id e as colunas pedidas: o CPF e quem criou a linha, que o Graph de mentira manda, não ficam
    assert set(t["Colaboradores"][0]) == {"id", "Title", "Cargo", "Situacao"}
    pessoas = [u for u in graph.pedidos if IDS["listas"]["Colaboradores"] in u]
    assert pessoas and all("$select=id&$expand=fields($select=Title,Cargo,Situacao)&$top=999" in u for u in pessoas)
    assert all(SITE in u for u in graph.pedidos)
    for nome, colunas in I.LISTAS.items():                                    # nenhuma lista pede dado pessoal
        assert not {"CPF", "Email", "EmailPessoal", "Celular", "DataNascimento", "ResEndereco"} & set(colunas), nome


def test_a_forma_recusada_da_lugar_a_seguinte_menos_na_lista_das_pessoas(graph):
    graph.recusa = {"Clientes": (0, 1), "Fabricantes": (0,)}
    t = I.ler(CFG)
    assert t["Clientes"] == [{"id": "4", "Title": "Thopen"}] and len(t["Fabricantes"]) == 3
    assert I._MODO["Clientes"] == 2 and I._MODO["Fabricantes"] == 1           # e a forma aceita fica lembrada
    antes = len(graph.pedidos)
    I._ler_lista("token-de-teste", SITE, IDS["listas"]["Clientes"], "Clientes")
    assert len(graph.pedidos) == antes + 1                                    # não tenta de novo as recusadas
    # a das pessoas nunca chega à forma de todas as colunas (lá estão CPF, contatos e endereço)
    graph.recusa = {"Colaboradores": (0, 1)}
    I._MODO.clear()
    with pytest.raises(I.LeituraErro, match="recusou o pedido da lista Colaboradores"):
        I.ler(CFG)
    assert not [u for u in graph.pedidos if IDS["listas"]["Colaboradores"] in u and "$expand=fields&" in u]


def test_tudo_ou_nada_e_o_erro_nao_leva_endereco_nem_token(graph):
    graph.status = {"Equipes": 403}
    with pytest.raises(I.LeituraErro) as e:
        I.ler(CFG)
    txt = str(e.value)
    assert "Equipes" in txt and "accessDenied" in txt and "@" not in txt and "token" not in txt
    # o teste da tela diz lista a lista, sem levantar
    r = {x["lista"]: x for x in I.testar(CFG)}
    assert len(r) == len(I.LISTAS) and not r["Equipes"]["ok"] and "leitura na lista Equipes" in r["Equipes"]["erro"]
    assert r["Usinas"]["ok"] and r["Usinas"]["linhas"] == 3 and r["Usinas"]["modo"] == "só as colunas"
    # a lista que não pode vir vazia: leitura errada, não "a intranet esvaziou"
    graph.status, graph.t = {}, {**_tabelas(), "Colaboradores": []}
    with pytest.raises(I.LeituraErro, match="sem linhas em Colaboradores"):
        I.ler(CFG)
    assert not {x["lista"]: x for x in I.testar(CFG)}["Colaboradores"]["ok"]


def test_os_municipios_ficam_guardados(graph):
    I.ler(CFG)
    antes = len(graph.pedidos)
    I.ler(CFG)
    novos = graph.pedidos[antes:]
    assert novos and not [u for u in novos if IDS["listas"]["Municipios"] in u]


def test_o_token_so_vai_ao_graph_e_a_espera_pedida_e_respeitada(monkeypatch):
    import requests
    chamadas = []

    class R:
        def __init__(self, status, corpo, espera=None):
            self.status_code, self._c, self.headers = status, corpo, ({"Retry-After": espera} if espera else {})

        def json(self):
            return self._c
    fila = [R(429, {}, "2"), R(200, {"value": [{"id": "1", "fields": {"Title": "Thopen"}}],
                                     "@odata.nextLink": "https://outro.exemplo.com/roubo"})]

    def get(url, headers=None, timeout=None, allow_redirects=None):
        chamadas.append((url, headers["Authorization"], allow_redirects))
        return fila.pop(0)
    dormiu = []
    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(I.time, "sleep", dormiu.append)
    with pytest.raises(I.LeituraErro, match="não é do Graph"):
        I._paginas(I._endereco(SITE, IDS["listas"]["Clientes"], ("Title",), 0), "tk", "Clientes")
    assert dormiu == [2.0] and len(chamadas) == 2                             # esperou o que o Graph pediu e repetiu
    assert all(u.startswith(I.GRAPH + "/") and a == "Bearer tk" and red is False for u, a, red in chamadas)


def test_o_que_falta_e_o_ids_json(monkeypatch):
    assert I.falta(CFG) == []
    sem = {"TESTING": True}
    f = I.falta(sem)
    assert len(f) == 2 and "NEXUS_MS_CLIENT_SECRET" in f[0] and "Chaves das fontes" in f[1]
    with pytest.raises(I.LeituraErro):
        I.ler(sem)
    assert all(not x["ok"] and x["erro"] for x in I.testar(sem))
    ok = I.conferir_ids(json.dumps({**IDS, "listas": {**IDS["listas"], "Outra_Lista": "x"}}))
    assert ok["site"] == SITE and set(ok["listas"]) == set(I.LISTAS)          # só as que o Nexus lê
    for ruim, motivo in (("isto não é json", "não é JSON"), (json.dumps({"site": SITE}), "site"),
                         (json.dumps({**IDS, "site": "sem-formato"}), "formato do SharePoint"),
                         (json.dumps({"site": SITE, "listas": {**IDS["listas"], "Usinas": "nao-e-guid"}}), "GUID"),
                         (json.dumps({"site": SITE, "listas": {"Usinas": IDS["listas"]["Usinas"]}}), "faltam")):
        with pytest.raises(ValueError, match=motivo):
            I.conferir_ids(ruim)
    # a chave da tela: confere antes de gravar e não mostra o valor
    item = chaves.CHAVES[I.CHAVE_IDS]
    assert "listas" in item["conferir"]("".join(json.dumps(IDS, indent=1).split()))       # colado, sem as quebras
    with pytest.raises(chaves.Recusada, match="nada foi gravado"):
        item["conferir"]("qualquer coisa")
    assert I.falta({**CFG, "NEXUS_INTRANET_IDS": "{}"})[0].startswith("o ids.json gravado")


# ── a tela ──────────────────────────────────────────────────────────────

@pytest.fixture
def app_i(tmp_path):
    app = create_app({"NEXUS_SECRET_KEY": "chave-de-teste", "NEXUS_SENHA_ADMIN": SENHA_TESTE,
                      "NEXUS_CHAVE_CADASTRO": gerar_chave(), "NEXUS_ARMAZEM_LOCAL": str(tmp_path / "cadastro.json"),
                      # o Aplicar da intranet guarda o que ficou de fora e as usinas novas vistas (intranet_diaria, 15/12/2026)
                      "NEXUS_DADOS": str(tmp_path / "dados")})
    app.config["TESTING"] = True
    app.config["SESSION_COOKIE_SECURE"] = False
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
    return app


@pytest.fixture
def cli(app_i):
    c = app_i.test_client()
    assert c.post("/entrar", data={"senha": SENHA_TESTE}).status_code == 302
    return c


def test_a_tela_le_a_intranet_mostra_a_mesma_previa_e_aplica(cli, app_i, graph):
    html = cli.get("/t/base/registro-mestre").get_data(as_text=True)
    assert "/t/base/registro-mestre/atualizar" in html and "Atualizar pela intranet" in html
    html = cli.get("/t/base/registro-mestre/atualizar").get_data(as_text=True)
    assert "Pela intranet" in html and "Pelo CSV" in html and "Falta para ler" not in html
    assert "/t/base/registro-mestre/atualizar/intranet/teste" in html
    r = cli.post("/t/base/registro-mestre/atualizar/intranet")
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "Prévia da atualização" in html and "Intranet, lida em" in html
    assert "<th>Na intranet</th>" in html and "Usinas na intranet" in html and "No CSV" not in html
    assert "na intranet: Fulana Rodrigues Prado" in html                      # a ficha tem o nome curto
    assert "UFV-002" in html                                                  # a que não está no Registro mestre é avisada
    assert "Rodovia de Teste" not in html and "•••" in html                   # sensível mascarado, como no CSV
    token = re.search(r'name="token" value="([^"]+)"', html).group(1)
    campos = re.findall(r'name="campos" value="([^"]+)"', html)
    assert {"status", "tensao_linha", "n_transformador", "instalacao", "responsavel_om"} <= set(campos)
    r = cli.post("/t/base/registro-mestre/atualizar/aplicar", data={"token": token, "campos": campos})
    assert r.status_code == 303
    html = cli.get(r.headers["Location"]).get_data(as_text=True)
    assert "1 usina(s) atualizada(s)</strong> pela intranet" in html
    from nexus.cadastro.telas import servico
    with app_i.app_context():
        srv = servico()
        u = srv.registro("usinas", "1")
        assert (u.valores["status"], u.valores["tensao_linha"], u.valores["n_transformador"]) == ("OPERAÇÃO", "34,5", 5)
        assert u.valores["instalacao"] == "2000000001 2000000002" and u.valores["responsavel_om"] == "1"
        assert any(a.get("acao") == "atualizou pela intranet" for a in srv.auditoria(20))


def test_a_tela_recusa_quem_nao_e_admin_o_pedido_de_fora_e_a_leitura_que_falha(cli, app_i, graph, monkeypatch):
    anon = app_i.test_client()
    assert anon.post("/t/base/registro-mestre/atualizar/intranet").status_code in (302, 401, 403)
    assert not graph.pedidos
    for rota in ("/t/base/registro-mestre/atualizar/intranet", "/t/base/registro-mestre/atualizar/intranet/teste"):
        r = cli.post(rota, headers={"Sec-Fetch-Site": "cross-site"})
        assert r.status_code == 403 and "nada foi lido" in r.get_data(as_text=True)
    assert not graph.pedidos
    graph.status = {"Usinas": 403}
    r = cli.post("/t/base/registro-mestre/atualizar/intranet")
    html = r.get_data(as_text=True)
    assert r.status_code == 502 and "A intranet não foi lida" in html and 'name="token"' not in html
    r = cli.post("/t/base/registro-mestre/atualizar/intranet/teste")
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "1 de 12 listas não vieram" in html and "Equipe_Membros" in html
    graph.status = {}
    assert "As 12 listas vieram" in cli.post("/t/base/registro-mestre/atualizar/intranet/teste").get_data(as_text=True)


def test_sem_a_credencial_a_tela_diz_o_que_falta_e_nao_vai_a_rede(cli, app_i, graph):
    app_i.config["NEXUS_MS_CLIENT_SECRET"] = ""
    html = cli.get("/t/base/registro-mestre/atualizar").get_data(as_text=True)
    assert "Falta para ler a intranet" in html and html.count("disabled") >= 2
    r = cli.post("/t/base/registro-mestre/atualizar/intranet")
    assert r.status_code == 502 and "NEXUS_MS_CLIENT_SECRET" in r.get_data(as_text=True)
    assert not graph.pedidos
