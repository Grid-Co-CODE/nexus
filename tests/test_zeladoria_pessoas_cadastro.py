"""A aba Usinas da Zeladoria × o cadastro central (08/12/2026, nexus/torres/zeladoria/pessoas_cadastro.py).

O que este teste segura: a usina da Zeladoria casada com a do cadastro central pelo nome/cidade/UF/potência (dentro do
mesmo cliente) traz Supervisor de contrato, Supervisor de Campo (Responsável O&M) e Técnico, com telefone; a usina sem
par confiável (nome que não bate com nenhuma, ou cliente diferente) volta "casado": False e nada inventado; sem a
chave de cifra do cadastro, a pessoa não vem, mas o casamento não quebra."""
import json

import pytest

from pg_falso import ApiPGFalsa
from nexus.cadastro.cifra import Cofre, gerar_chave
from nexus.campo import visao
from nexus.torres.zeladoria import pessoas_cadastro as PC

CHAVE_CADASTRO = gerar_chave()


def _aba(api, livro, aba, linhas):
    api.workbooks[livro] = {}
    cab = list(linhas[0]) if linhas else ["vazio"]
    api._id(livro, aba)["linhas"] = [{"headers": cab, "values": [l.get(c) for c in cab]} for l in linhas]


def _pessoa(pid, nome, telefone=None):
    cofre = Cofre(CHAVE_CADASTRO)
    s = {"nome": nome, "nome_padrao": nome}
    if telefone:
        s["telefone_corporativo"] = telefone
    return {"pessoa_id": pid, "sensivel_cifrado": cofre.cifrar(json.dumps(s), f"banco/pessoas/{pid}")}


USINAS_CADASTRO = [
    {"usina_id": 1, "nome": "Ipixuna 1 e 2", "codigo": "THO-IPX", "cliente_id": 1, "cidade": "Ipixuna do Pará",
     "uf": "PA", "potencia_contratual": 3.27, "excluido": "não",
     "gestor_contrato_id": 50, "responsavel_om_id": 51, "tecnico_om_id": 52},
]
PESSOAS_CADASTRO = [_pessoa(50, "Fulana Gestora", "(11) 90000-0001"), _pessoa(51, "Ciclano Supervisor"),
                    _pessoa(52, "Beltrano Técnico", "(11) 90000-0002")]


@pytest.fixture
def banco(app, monkeypatch):
    api = ApiPGFalsa()
    _aba(api, "cadastro_nexus", "usinas", USINAS_CADASTRO)
    _aba(api, "cadastro_nexus", "equipes", [])
    _aba(api, "cadastro_nexus", "clientes", [{"cliente_id": 1, "nome": "Thopen"}])
    _aba(api, "cadastro_nexus", "de_para", [])
    _aba(api, "cadastro_nexus", "pessoas", PESSOAS_CADASTRO)
    _aba(api, "cadastro_nexus", "regioes_campo", [])
    app.config.update(GRIDCO_DB_API="http://pg.falso", NEXUS_CHAVE_CADASTRO=CHAVE_CADASTRO)
    app.extensions["nexus_dados_sessao"] = api
    visao.limpar()
    yield api
    app.extensions.pop("nexus_dados_sessao", None)
    visao.limpar()


def _usina_zeladoria(uid, usina, cliente, cidade=None, uf=None, capacidade_mwp=None, excluido=False):
    return {"id": uid, "usina": usina, "cliente": cliente, "cidade": cidade, "uf": uf,
            "capacidade_mwp": capacidade_mwp, "potencia_real_mwp": None, "excluido": excluido}


def test_usina_casada_traz_as_tres_pessoas_com_telefone(app, banco):
    linhas = [_usina_zeladoria(1, "Ipixuna 1 e 2", "Thopen", "Ipixuna do Pará", "PA", 3.27)]
    with app.test_request_context():
        r = PC.buscar(app.config, linhas)
    assert r["1"]["casado"] is True
    assert r["1"]["supervisorContrato"] == {"nome": "Fulana Gestora", "telefone": "(11) 90000-0001"}
    assert r["1"]["supervisorCampo"] == {"nome": "Ciclano Supervisor", "telefone": ""}
    assert r["1"]["tecnico"] == {"nome": "Beltrano Técnico", "telefone": "(11) 90000-0002"}


def test_usina_sem_par_confiavel_nao_inventa_pessoa(app, banco):
    # nome que não bate com nada do cadastro (nem a potência confirma)
    linhas = [_usina_zeladoria(2, "Usina Que Não Existe Lá", "Thopen", "Ipixuna do Pará", "PA", 9.99)]
    with app.test_request_context():
        r = PC.buscar(app.config, linhas)
    assert r["2"] == {"casado": False, "casouPor": None, "supervisorContrato": None, "supervisorCampo": None,
                      "tecnico": None}


def test_usina_de_outro_cliente_nao_casa_mesmo_com_nome_igual(app, banco):
    linhas = [_usina_zeladoria(3, "Ipixuna 1 e 2", "Outro Cliente", "Ipixuna do Pará", "PA", 3.27)]
    with app.test_request_context():
        r = PC.buscar(app.config, linhas)
    assert r["3"]["casado"] is False


def test_usina_excluida_fica_de_fora_da_resposta(app, banco):
    linhas = [_usina_zeladoria(1, "Ipixuna 1 e 2", "Thopen", "Ipixuna do Pará", "PA", 3.27, excluido=True)]
    with app.test_request_context():
        r = PC.buscar(app.config, linhas)
    assert r == {}


def test_sem_a_chave_do_cadastro_o_casamento_nao_quebra(app, banco):
    app.config.pop("NEXUS_CHAVE_CADASTRO")
    linhas = [_usina_zeladoria(1, "Ipixuna 1 e 2", "Thopen", "Ipixuna do Pará", "PA", 3.27)]
    with app.test_request_context():
        r = PC.buscar(app.config, linhas)
    assert r["1"]["casado"] is True
    assert r["1"]["supervisorContrato"] is None and r["1"]["tecnico"] is None
