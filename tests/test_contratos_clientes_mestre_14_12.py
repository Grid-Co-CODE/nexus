"""O cliente dos Contratos com o nome do Registro mestre (14/12/2026).

Levi, 14/12/2026: "Sempre adapte de acordo com o registro mestre do Nexus [...] adaptar de uma vez por todas para o Nexus
para ficar perfeito e redondo"; e, sobre levar também o cadastro dos Contratos: "Sim, levar". A carga dos Contratos (a
planilha e as fichas, na pasta de dados) escrevia três clientes diferente do Registro mestre, e um deles só ligava às
usinas por uma exceção de nome no código (`gerencial.chave_cliente`).

A regra: o nome entra pela porta da carga (`edicao.carga(..., registro)`), os ids continuam saindo do nome que a carga
tinha (o histórico e os PDFs não ficam órfãos) e a mudança acha o cliente pelo id, nunca pelo nome.

Nomes inventados (o repositório é público): a carga diz "Beta GD", "Gama" e "Solar Alfa"; o Registro mestre, "Beta",
"GAMA" e "Solar Alfa"."""
import json
from datetime import date, timedelta

import pytest
from test_contratos_controle import _planilha
from test_contratos_editavel_18_11 import FICHA, _como, _editar, carga  # noqa: F401 — a fixture da carga na pasta de dados

from nexus.cadastro.clientes_nomes import Clientes
from nexus.contratos import controle as K
from nexus.contratos import edicao as E
from nexus.torres.comando import contratos_tela as CT

MESTRE = [{"cliente_id": 1, "nome": "Beta", "excluido": "não"}, {"cliente_id": 2, "nome": "GAMA", "excluido": "não"},
          {"cliente_id": 3, "nome": "Solar Alfa", "excluido": "não"}, {"cliente_id": 4, "nome": "Delta", "excluido": "não"}]
PROVA = {"motivo": "Pedido do cliente", "prova_texto": "E-mail do cliente com o pedido."}


@pytest.fixture
def com_registro(monkeypatch):
    """Liga e desliga o Registro mestre na porta da carga, como o banco no ar e fora."""
    estado = {"linhas": MESTRE}
    monkeypatch.setattr(CT, "_registro", lambda: Clientes(estado["linhas"]) or None)
    return estado


def _ids(base):
    return {t: sorted(itens) for t, itens in base["itens"].items()}


def test_a_carga_leva_o_nome_do_registro_mestre_e_os_ids_nao_mudam():
    plan = K.ler_planilha(_planilha())
    antes = E.carga(plan, {"fichas": [FICHA]})
    depois = E.carga(plan, {"fichas": [FICHA]}, Clientes(MESTRE))
    assert _ids(depois) == _ids(antes)                    # o histórico aponta para os mesmos itens
    assert sorted(c["_cliente"] for c in depois["itens"]["cliente"].values()) == ["Beta", "GAMA", "Solar Alfa"]
    assert {o["_cliente"] for o in depois["itens"]["obrigacao"].values()} == {"Beta", "Solar Alfa"}
    assert {a["_cliente"] for a in depois["itens"]["adicional"].values()} == {"Beta"}
    assert {k["_cliente"] for k in depois["itens"]["contrato"].values()} == {"Solar Alfa"}
    assert set(depois["info"]["documentos"]) == {"Solar Alfa"}
    # o nome que a carga tinha fica guardado: é dele que sai a pasta dos PDFs
    assert {c["_cliente"]: c["_cliente_carga"] for c in depois["itens"]["cliente"].values()} == \
        {"Beta": "Beta GD", "GAMA": "Gama", "Solar Alfa": "Solar Alfa"}


def test_sem_o_registro_a_carga_fica_como_era():
    plan = K.ler_planilha(_planilha())
    for registro in (None, Clientes([])):
        base = E.carga(plan, {"fichas": [FICHA]}, registro)
        assert sorted(c["_cliente"] for c in base["itens"]["cliente"].values()) == ["Beta GD", "Gama", "Solar Alfa"]


def test_dois_clientes_da_carga_nao_viram_o_mesmo_do_registro():
    """ "Beta GD" e "Beta Solar" começam com "Beta": só o primeiro leva o nome; o segundo fica como a carga escreveu (nome
    que serve a dois não junta dois contratos num)."""
    plan = K.ler_planilha(_planilha())
    plan["contratos"].append({**plan["contratos"][0], "cliente": "Beta Solar"})
    base = E.carga(plan, None, Clientes(MESTRE))
    assert sorted(c["_cliente"] for c in base["itens"]["cliente"].values()) == ["Beta", "Beta Solar", "GAMA", "Solar Alfa"]


def test_a_ficha_com_outro_nome_do_mesmo_cliente_entra_no_cliente_dele():
    """A planilha diz "Beta GD" e o leitor dos PDFs, "Beta" ou "Beta Energia": pelo Registro mestre são o mesmo cliente,
    e a ficha entra nele em vez de nascer um segundo cliente."""
    plan = K.ler_planilha(_planilha())
    for nome_no_pdf in ("Beta", "Beta Energia"):
        base = E.carga(plan, {"fichas": [dict(FICHA, cliente=nome_no_pdf)]}, Clientes(MESTRE))
        assert sorted(c["_cliente"] for c in base["itens"]["cliente"].values()) == ["Beta", "GAMA", "Solar Alfa"]
        assert {k["_cliente"] for k in base["itens"]["contrato"].values()} == {"Beta"}
        assert set(base["info"]["documentos"]) == {"Beta"}
    # sem o Registro, o nome que o PDF escreveu de outro jeito é outro cliente, como sempre foi
    base = E.carga(plan, {"fichas": [dict(FICHA, cliente="Beta Energia")]})
    assert len(base["itens"]["cliente"]) == 4


def test_a_tela_mostra_o_nome_do_registro_e_a_edicao_de_antes_segue_no_cliente(carga, cliente, com_registro):
    adm = _como(cliente, "admin@gridco.com.br", admin=True)
    # antes da troca (o Registro fora): uma obrigação incluída e o aviso prévio editado, gravados com o nome da carga
    com_registro["linhas"] = []
    d = adm.get("/t/comando/contratos/dados.json").get_json()
    beta = next(c for c in d["contratos"] if c["cliente"] == "Beta GD")
    st, r = _editar(adm, item_tipo="obrigacao", evento="inclusao", cliente="Beta GD", **PROVA,
                    valores={"tipo": "Reajuste", "descricao": "Reajuste combinado", "status": "Não iniciado",
                             "vencimento": (date.today() + timedelta(days=120)).isoformat()})
    assert st == 200
    oid = r["item_ids"][0]
    assert _editar(adm, item_tipo="cliente", item_id=beta["id"], evento="alteracao", cliente="Beta GD",
                   valores={"aviso_dias": "60"}, **PROVA)[0] == 200
    # o Registro mestre entra: o cliente muda de nome, o id não, e o que foi editado continua nele
    com_registro["linhas"] = MESTRE
    d = adm.get("/t/comando/contratos/dados.json").get_json()
    assert sorted(c["cliente"] for c in d["contratos"]) == ["Beta", "GAMA", "Solar Alfa"]
    novo = next(c for c in d["contratos"] if c["cliente"] == "Beta")
    assert novo["id"] == beta["id"] and novo["aviso_dias"] == 60 and novo["nome_da_carga"] == "Beta GD"
    assert next(o for o in d["obrigacoes"] if o["_id"] == oid)["cliente"] == "Beta"
    assert {o["cliente"] for o in d["obrigacoes"]} == {"Beta", "Solar Alfa"} and set(d["fichas"]) == {"Solar Alfa"}
    h = adm.get("/t/comando/contratos/historico.json", query_string={"cliente": "Beta"}).get_json()["historico"]
    assert [x["evento"] for x in h] == ["alteracao", "inclusao", "carga"]
    # e segue editável pelo nome novo, gravando o MESMO id de cliente no livro
    assert _editar(adm, item_tipo="obrigacao", item_id=oid, evento="retirada", cliente="Beta", valores={}, **PROVA)[0] == 200
    assert _editar(adm, item_tipo="cliente", item_id=beta["id"], evento="alteracao", cliente="Beta",
                   valores={"aviso_dias": "90"}, **PROVA)[0] == 200
    linhas = E.ler_banco()
    assert len(linhas) == 4 and {l["contrato_chave"] for l in linhas} == {beta["id"]}
    h = adm.get("/t/comando/contratos/historico.json", query_string={"cliente": "Beta"}).get_json()["historico"]
    assert [x["evento"] for x in h] == ["alteracao", "retirada", "alteracao", "inclusao", "carga"]
    # o banco fora de novo: o nome volta ao da carga e NADA do que foi gravado com o nome novo se perde
    com_registro["linhas"] = []
    d = adm.get("/t/comando/contratos/dados.json").get_json()
    velho = next(c for c in d["contratos"] if c["cliente"] == "Beta GD")
    assert velho["id"] == beta["id"] and velho["aviso_dias"] == 90
    h = adm.get("/t/comando/contratos/historico.json", query_string={"cliente": "Beta GD"}).get_json()["historico"]
    assert len(h) == 5


def test_o_item_incluido_com_o_nome_novo_fica_no_cliente_com_o_registro_fora(carga, cliente, com_registro):
    adm = _como(cliente, "admin@gridco.com.br", admin=True)
    st, r = _editar(adm, item_tipo="obrigacao", evento="inclusao", cliente="Beta", **PROVA,
                    valores={"tipo": "Reajuste", "descricao": "Reajuste combinado", "status": "Não iniciado",
                             "vencimento": (date.today() + timedelta(days=120)).isoformat()})
    assert st == 200
    com_registro["linhas"] = []
    d = adm.get("/t/comando/contratos/dados.json").get_json()
    assert next(o for o in d["obrigacoes"] if o["_id"] == r["item_ids"][0])["cliente"] == "Beta GD"


def test_a_pasta_dos_pdfs_segue_a_do_nome_da_carga(carga, cliente, com_registro, app):
    from nexus.torres.comando import contratos_ia as IA
    from nexus.torres.comando import contratos_pdf as PDF
    IA._COPIA.clear()
    with app.test_request_context():
        vis = IA._visao()
        assert "Beta" in IA._clientes(vis)
        assert PDF._pasta("Beta").name == "beta-gd" and PDF._pasta("GAMA").name == "gama"
    IA._COPIA.clear()


def test_as_fichas_novas_nao_trocam_as_do_cliente_editado_com_o_nome_do_registro():
    """`juntar_fichas`: a regra editada com o cliente no nome novo ("Beta") protege a ficha gravada com o nome da carga
    ("Beta GD"); e a ficha que chega com um nome e a que estava com o outro são do mesmo cliente."""
    reg = Clientes(MESTRE)
    atual = {"fichas": [dict(FICHA, cliente="Beta GD")]}
    nova = dict(FICHA, cliente="Beta", contratos=[dict(FICHA["contratos"][0], id="NOVO")])
    doc, entraram, recusados = E.juntar_fichas(atual, [nova], ["Beta"], [{"cliente": "Beta", "item_tipo": "regra"}],
                                               "2026-12-14T10:00", "quem", "f.json", reg)
    assert (entraram, recusados) == ([], ["Beta"]) and len(doc["fichas"]) == 1
    doc, entraram, recusados = E.juntar_fichas(atual, [nova], ["Beta"], [], "2026-12-14T10:00", "quem", "f.json", reg)
    assert entraram == ["Beta"] and [f["contratos"][0]["id"] for f in doc["fichas"]] == ["NOVO"]


def test_o_radar_com_o_nome_do_registro_casa_com_o_contrato(carga, cliente, com_registro, monkeypatch):
    """O que fechava o achado: o Radar da Zeladoria e os Contratos escrevem o cliente como o Registro mestre, e nenhum
    cliente do Radar sobra "sem contrato de mesmo nome"."""
    radar = [{"cliente": "Beta", "ufv": "Usina Um", "nivel_alerta": "atencao", "alerta": "Renovar a roçagem"},
             {"cliente": "GAMA", "ufv": "Usina Dois", "nivel_alerta": "atencao", "alerta": "Lavagem atrasada"}]
    monkeypatch.setattr(CT, "_radar", lambda: radar)
    adm = _como(cliente, "admin@gridco.com.br", admin=True)
    d = adm.get("/t/comando/contratos/dados.json").get_json()
    assert d["radar_sem_contrato"] == []
    com_registro["linhas"] = []                           # com a carga no nome dela, o "Beta" do Radar ficava de fora
    d = adm.get("/t/comando/contratos/dados.json").get_json()
    assert d["radar_sem_contrato"] == ["Beta"]


def test_o_registro_vem_do_cadastro_e_a_leitura_que_falha_nao_derruba_a_tela(app, monkeypatch):
    from nexus.campo import visao
    pedidos = []

    def livro(nome, aba=None):
        pedidos.append((nome, aba))
        return MESTRE
    monkeypatch.setattr(visao, "_livro", livro)
    with app.app_context():
        assert CT._registro().oficial("Beta GD") == "Beta" and pedidos == [("cadastro_nexus", "clientes")]
        monkeypatch.setattr(visao, "_livro", lambda *a: [])
        assert CT._registro() is None                     # cadastro vazio: os nomes ficam os da carga

        def cai(*a):
            raise RuntimeError("banco fora")
        monkeypatch.setattr(visao, "_livro", cai)
        assert CT._registro() is None


def test_a_chave_do_cliente_nao_tem_mais_excecao_de_nome():
    """Sem acento e sem caixa, e mais nada: o nome que difere do Registro mestre se acerta na base (a porta da carga dos
    Contratos, a volta da Zeladoria), não com apelido no código."""
    from nexus.comando.gerencial import chave_cliente
    assert chave_cliente("Sólar  ALFA") == chave_cliente("solar alfa")
    assert chave_cliente("Beta GD") != chave_cliente("Beta")
    import inspect
    assert "{" not in inspect.getsource(chave_cliente).split('"""')[-1]      # nenhum de-para escrito à mão


def test_o_json_da_carga_nao_e_reescrito(carga, cliente, com_registro, tmp_path):
    antes = {p.name: p.read_bytes() for p in (tmp_path / "contratos").iterdir()}
    adm = _como(cliente, "admin@gridco.com.br", admin=True)
    assert adm.get("/t/comando/contratos/dados.json").status_code == 200
    assert {p.name: p.read_bytes() for p in (tmp_path / "contratos").iterdir()} == antes
    assert json.loads(antes[K.ARQUIVO])["contratos"][0]["cliente"] == "Beta GD"


def test_o_link_salvo_com_o_nome_de_antes_abre_o_mesmo_contrato():
    """`contratos.js`: o endereço `#/c/<nome da carga>/...` (o link guardado antes da troca) acha o contrato pelo
    `nome_da_carga` e se acerta para o nome de agora, que é o que a janela da IA lê do endereço."""
    from pathlib import Path
    js = (Path(CT.__file__).parents[2] / "static" / "contratos.js").read_text(encoding="utf-8")
    trecho = js[js.index("function lerEndereco()"):js.index("/* ── a troca de contrato")]
    assert "R.contratos[i].cliente === k" in trecho and "R.contratos[i].nome_da_carga === k" in trecho
    assert "history.replaceState" in trecho and "rota(i, aba)" in trecho
