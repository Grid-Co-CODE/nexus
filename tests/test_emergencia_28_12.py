"""A janela Emergência e o livro das fichas das usinas (28/12/2026).

Levi: "endereço de hospital, telefones de emergência, para que se caso aconteça alguma coisa, o COS saiba para onde ligar".
O que estes testes seguram: a usina liga pelo ID do BD; o que a planilha não achou não passa por lugar nem por telefone de
hospital; o banco recebe tudo cifrado e a mesma planilha não regrava; o arquivo pela metade é recusado; a janela é de todo
setor, menos do cliente e do técnico; só o administrador envia. Banco falso do test_campo_visao; dados inventados."""
import io
import json

import openpyxl
import pytest
from test_campo_visao import _aba, banco  # noqa: F401  (fixture)
from test_inicio_usinas_14_12 import CHEFE, PESSOA, _base, _cliente, _codigo

from nexus.auth import setor_telas as ST
from nexus.cadastro import emergencia as E
from nexus.cadastro import emergencia_planilha as PL
from nexus.dados import catalogo

COLS = [*PL.COLUNAS, "Equipe", "Polícia - Telefone", "SAMU - Telefone"]
BOA = {"UFV ID": "UFV-901", "UFV Nome": "Altair (planilha)", "Cidade": "Altair", "UF": "SP", "Endereço UFV": "Sítio de Teste, s/n",
       "Latitude": "-20.5", "Longitude": -49.05, "Hospital - Nome": "Hospital de Teste", "Hospital - Endereço": "Rua Inventada, 10",
       "Hospital - Telefone": "+55 17 3000-0001 / +55 17 3000-0002", "Hospital - Dist. (km, linha reta)": 0.8,
       "UPA - Nome": "UPA / Pronto atendimento mais próximo não identificado", "UPA - Endereço": "endereço não identificado",
       "Bombeiros - Nome": "Corpo de Bombeiros mais próximo não identificado",
       "Bombeiros - Observação": "sem unidade local · contato alternativo: +55 17 3000-0003",
       "Bombeiros - Telefone mostrado": "193", "Polícia - Nome": "Polícia Militar de Teste",
       "Caminhão-pipa - Contato": "Água de Teste (Altair) +55 17 99000-0004 / Pipa Dois +55 17 99000-0005"}
SEGREDOS = ("Hospital de Teste", "Rua Inventada", "3000-0001", "1730000001", "Sítio de Teste", "-20.5", "Água de Teste")


def _planilha(*linhas, cols=COLS) -> bytes:
    wb = openpyxl.Workbook()
    wb.active.title = "Notas"
    ws = wb.create_sheet("Fichas de Emergência")
    ws.append(cols)
    for x in linhas:
        ws.append([x.get(c) for c in cols])
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def _tres():
    return [BOA, dict(BOA, **{"UFV ID": "ufv-902", "Hospital - Nome": "UBS de Teste (posto de saúde, não é hospital)"}),
            dict(BOA, **{"UFV ID": "UFV-903", "Hospital - Nome": "não encontrado (só a prefeitura)", "Hospital - Telefone": "+55 49 3000-0009"})]


@pytest.fixture
def dados(app, banco, tmp_path, monkeypatch):      # noqa: F811
    app.config["NEXUS_DADOS"] = str(tmp_path / "dados")
    monkeypatch.setattr("nexus.auth._admins", lambda: {CHEFE["email"]})
    _aba(banco, "cadastro_nexus", "de_para", [{"usina_id": u, "sistema": "BD_Operações", "chave_externa": f"UFV-90{u}"} for u in (1, 2, 3)])
    from nexus.campo import visao
    from nexus.inicio import usinas as U
    for m in (E, U, visao):
        m.limpar()
    yield banco
    for m in (E, U):
        m.limpar()


def test_o_que_a_planilha_nao_achou_nao_vira_lugar():
    a, posto, sem = PL.ler(io.BytesIO(_planilha(*_tres())))
    assert a["hospital"] == {"nome": "Hospital de Teste", "end": "Rua Inventada, 10", "tel": ["1730000001", "1730000002"],
                             "km": 0.8, "nota": "", "nao_e": False}
    assert (a["lat"], a["lon"]) == (-20.5, -49.05)
    assert a["upa"]["nome"] == a["upa"]["end"] == "" and a["upa"]["tel"] == []
    assert a["bombeiros"]["nome"] == "" and a["bombeiros"]["tel"] == ["1730000003"] and "alternativo" in a["bombeiros"]["nota"]
    assert a["pipa"] == [{"nome": "Água de Teste (Altair)", "tel": ["17990000004"]}, {"nome": "Pipa Dois", "tel": ["17990000005"]}]
    assert posto["hospital"]["nao_e"] and posto["hospital"]["nome"] == "UBS de Teste"
    # o telefone da prefeitura não aparece como o do hospital: vai à observação, e o cartão mostra o 192
    assert sem["hospital"]["nome"] == "" and sem["hospital"]["tel"] == [] and "(49) 3000-0009" in sem["hospital"]["nota"]


@pytest.mark.parametrize("linhas, cols, diz", [([BOA, BOA], COLS, "duas vezes"), ([BOA], COLS[1:], "UFV ID"),
                                               ([BOA], [c for c in COLS if c != "Hospital - Telefone"], "Hospital - Telefone")])
def test_planilha_torta_e_recusada(linhas, cols, diz):
    with pytest.raises(PL.PlanilhaInvalida, match=diz):
        PL.ler(io.BytesIO(_planilha(*linhas, cols=cols)))


def test_grava_cifrado_liga_pelo_id_e_nao_regrava(app, dados):
    planilha = _planilha(*_tres(), dict(BOA, **{"UFV ID": "UFV-999", "UFV Nome": "Fantasma"}))
    r = E.conferir(planilha, _base())
    assert (r["total"], r["novas"], r["fora"]) == (3, 3, ["UFV-999 Fantasma"])
    assert r["sem_hospital"] == ["Brodowski 1", "Coração 1"]
    assert E._do_banco(*E._banco()) == []                    # conferir não grava
    assert E.gravar(planilha, CHEFE, _base())["novas"] == 3
    linhas = E._do_banco(*E._banco())
    assert len(linhas) == 3 and not [s for s in SEGREDOS if s in json.dumps(linhas, ensure_ascii=False)]
    r = E.gravar(planilha, CHEFE, _base())
    assert (r["novas"], r["mudam"], r["saem"]) == (0, 0, []) and E._do_banco(*E._banco()) == linhas
    # uma ficha muda: só a linha dela ganha outra cifra
    E.gravar(_planilha(dict(BOA, **{"Hospital - Telefone": "+55 17 3000-0007"}), *_tres()[1:]), CHEFE, _base())
    depois = E._do_banco(*E._banco())
    assert [a["conteudo_cifrado"] == b["conteudo_cifrado"] for a, b in zip(linhas, depois)] == [False, True, True]


def test_a_planilha_pela_metade_e_recusada(app, dados):
    E.gravar(_planilha(*_tres()), CHEFE, _base())
    with pytest.raises(E.Recusada, match="pela metade"):
        E.gravar(_planilha(BOA), CHEFE, _base())
    assert len(E._do_banco(*E._banco())) == 3


def test_a_janela_traz_o_nome_do_cadastro_e_a_usina_sem_ficha(app, dados):
    E.gravar(_planilha(BOA), CHEFE, _base())
    j = _cliente(app, usuario=CHEFE, admin=True).get("/t/emergencia")
    f = {x["id"]: x for x in j.get_json()["fichas"]}
    assert f[1]["n"] == "Altair" and f[1]["cl"] and f[1]["hospital"]["tel"][0] == "1730000001"
    assert set(f) == {1, 2, 3} and "hospital" not in f[2]     # a mobilizada sem ficha aparece, e a janela manda ligar 192
    assert "no-store" in j.headers["Cache-Control"]


def test_de_todo_setor_menos_do_cliente_e_do_tecnico(app, dados):
    assert "casca.emergencia" in ST.LIVRES and "casca.emergencia" not in ST.LIVRES_CLIENTE | ST.LIVRES_TECNICO
    assert app.test_client().get("/t/emergencia").status_code in (302, 401)
    html = _cliente(app, usuario=CHEFE, admin=True).get("/?aba=usinas").get_data(as_text=True)
    assert 'id="emg"' in html and "topo-emg" in html
    assert all(f'href="tel:{n}"' in html for n in (190, 192, 193))      # à vista sem esperar a leitura
    c = _cliente(app, usuario=CHEFE, admin=True, modo_cliente={"id": 1, "nome": "Thopen"})
    assert c.get("/t/emergencia").status_code == 403
    assert 'id="emg"' not in c.get("/").get_data(as_text=True)


def test_so_o_administrador_envia(app, dados):
    url = "/?aba=usinas&acao={}&livro=emergencia"

    def manda(c, acao, codigo):
        return c.post(url.format(acao), data={"codigo": codigo, "arquivo": (io.BytesIO(_planilha(*_tres())), "f.xlsx")},
                      content_type="multipart/form-data")
    assert manda(_cliente(app, usuario=PESSOA), "gravar", "x").status_code == 403
    from nexus.inicio import usinas as U
    U._C.atualizar(app)                       # o pé da aba só existe com a cópia lida
    c = _cliente(app, usuario=CHEFE, admin=True)
    cod = _codigo(c)
    assert "Nada foi gravado ainda" in manda(c, "conferir", cod).get_data(as_text=True) and not E._do_banco(*E._banco())
    html = manda(c, "gravar", cod).get_data(as_text=True)
    assert "Gravado." in html and "Sem hospital identificado (2)" in html and len(E._do_banco(*E._banco())) == 3
    assert "venceu" in manda(c, "gravar", "errado").get_data(as_text=True)


def test_o_livro_esta_no_catalogo():
    livro = catalogo.LIVRO_POR_NOME[E.LIVRO]
    assert livro.abas == (E.ABA,) and not livro.no_banco and livro.so_cresce == ()      # a usina que sai da planilha sai do livro
