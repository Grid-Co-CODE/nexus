"""O desligamento programado pela Nova demanda (05/12/2026, a sugestão se43a2e7f3b1 de 10/11, área COS: "Fluxo de
solicitação de abertura de chamados para desligamentos programados, vindo do PCM para o COS, e a devolutiva do COS com a
confirmação de data e numero da solicitação junto a concessionaria").

O que segura: o tema "Desligamento programado" (o padrão do COS, ou um criado com o mesmo nome) pede na abertura a usina e
a data e a hora desejadas (futuras); o "Responder e finalizar" dele pede a data confirmada e o protocolo da concessionária
(o texto fica opcional), e o Pedir informação segue como sempre; os três vão só no cifrado (o protocolo guarda o zero da
frente); a Caixa mostra o campo na Nova demanda e a devolutiva no detalhe. Banco falso, pessoas fictícias."""
from datetime import datetime, timedelta, timezone

import pytest
from test_comando_demandas import ANA, CAIXA, JU, _cliente, _codigo, _det, _form, cena  # noqa: F401  (cena é fixture)
from test_campo_visao import banco  # noqa: F401  (fixture)

from nexus.comando import demandas as D
from nexus.comando import temas_padrao as TP

_BRT = timezone(timedelta(hours=-3))
DEPOIS = (datetime.now(_BRT) + timedelta(days=10)).replace(hour=8, minute=0, second=0, microsecond=0)
QUANDO = DEPOIS.strftime("%Y-%m-%dT%H:%M")


@pytest.fixture
def deslig(app, cena):
    """O tema do desligamento no setor de quem recebe (o nome vale; o setor do teste é o 1)."""
    with app.test_request_context():
        t = D.salvar_tema(1, "Desligamento programado", 2, JU)
    D.limpar()
    return dict(cena, deslig=t["tema_id"])


def _pedido(cena, **kw):
    f = _form(cena, tema_id=cena["deslig"], titulo="Desligamento na Altair", os="",
              descricao="Troca do transformador elevador.", desligamento_em=QUANDO)
    f.update(kw)
    return f


def test_o_tema_e_padrao_do_cos_e_se_reconhece_pelo_nome():
    assert ("", "Desligamento programado", 2) in TP.PADRAO["cos"]
    faltam = TP.para_criar([{"setor_id": 7, "nome": "COS"}], [])
    assert "Desligamento programado" in [x["nome"] for x in faltam]
    assert D.eh_desligamento("Desligamento Programado") and D.eh_desligamento(" desligamento  programado ")
    assert not D.eh_desligamento("Religamento remoto")


def test_a_abertura_pede_a_usina_e_a_data_futura(app, deslig):
    with app.test_request_context():
        assert [t["desligamento"] for t in D.temas(1) if t["tema_id"] == deslig["deslig"]] == [True]
        sem_campo = _pedido(deslig)
        del sem_campo["desligamento_em"]
        with pytest.raises(D.Recusada, match="Nova demanda da Caixa de entrada"):
            D.abrir(sem_campo, [], ANA)                       # a gaveta dos Contratos, a IA: não têm o campo
        with pytest.raises(D.Recusada, match="usina do desligamento"):
            D.abrir(_pedido(deslig, usinas=[]), [], ANA)
        with pytest.raises(D.Recusada, match="data e a hora desejadas"):
            D.abrir(_pedido(deslig, desligamento_em=""), [], ANA)
        with pytest.raises(D.Recusada, match="já passaram"):
            D.abrir(_pedido(deslig, desligamento_em="2020-01-01T08:00"), [], ANA)
        assert not deslig["banco"].linhas(D.LIVRO, D.ABA_DEMANDA)
        D.abrir(_pedido(deslig), [], ANA)
        # o outro tema não pede nada disso
        D.abrir(_form(deslig, usinas=[], os="", novo_id="d00000000002"), [], ANA)
    linhas = deslig["banco"].linhas(D.LIVRO, D.ABA_DEMANDA)
    assert len(linhas) == 2 and QUANDO not in str(linhas)                  # a data vai só no cifrado
    D.limpar()
    with app.test_request_context():
        d = next(x for x in D.lista() if x["demanda_id"] == "d00000000001")
        assert d["desligamento"] == {"desejado": QUANDO, "desejado_txt": DEPOIS.strftime("%d/%m/%Y %H:%M"),
                                     "confirmado_txt": "", "protocolo": ""}
        assert next(x for x in D.lista() if x["demanda_id"] == "d00000000002")["desligamento"] is None


def test_a_resposta_do_cos_pede_a_data_confirmada_e_o_protocolo(app, deslig):
    with app.test_request_context():
        did = D.abrir(_pedido(deslig), [], ANA)["demanda_id"]
        with pytest.raises(D.Recusada, match="confirmadas pela concessionária"):
            D.registrar(did, "respondeu", "Feito.", JU, extra={"protocolo": "0012345"})
        with pytest.raises(D.Recusada, match="protocolo"):
            D.registrar(did, "respondeu", "Feito.", JU, extra={"confirmado": QUANDO, "protocolo": "  "})
        # o Pedir informação segue com o texto obrigatório e sem a data
        with pytest.raises(D.Recusada, match="Escreva o texto"):
            D.registrar(did, "pediu_informacao", "", JU)
        D.registrar(did, "pediu_informacao", "Pode ser no sábado?", JU)
        D.registrar(did, "informou", "Pode.", ANA)
        # o texto é opcional na resposta com a data e o protocolo; o protocolo guarda o zero da frente
        D.registrar(did, "respondeu", "", JU, extra={"confirmado": "2026-12-19T07:30", "protocolo": "0012345"})
    evs = deslig["banco"].linhas(D.LIVRO, D.ABA_EVENTO)
    assert [e["evento"] for e in evs] == ["pediu_informacao", "informou", "respondeu"]
    assert "0012345" not in str(evs)                                    # só no cifrado
    D.limpar()
    with app.test_request_context():
        d = next(x for x in D.lista() if x["demanda_id"] == did)
    assert (d["desligamento"]["confirmado_txt"], d["desligamento"]["protocolo"]) == ("19/12/2026 07:30", "0012345")
    assert d["estado"]["situacao"] == "finalizada" and d["passos"][-1]["protocolo"] == "0012345"


def test_a_caixa_mostra_o_campo_e_a_devolutiva(app, deslig):
    ana, ju = _cliente(app, ANA), _cliente(app, JU)
    html = ana.get(CAIXA).get_data(as_text=True)
    assert f'value="{deslig["deslig"]}"' in html and 'data-desligamento="1"' in html
    assert 'name="desligamento_em"' in html and 'type="datetime-local"' in html
    r = ana.post(CAIXA + "/demandas/nova", data=dict(_pedido(deslig), codigo=_codigo(html), usinas="1"))
    assert r.status_code == 303 and len(deslig["banco"].linhas(D.LIVRO, D.ABA_DEMANDA)) == 1
    did = "d00000000001"
    # quem recebe vê os campos da resposta, com a data pedida na nota
    h = ju.get(CAIXA + "?d=" + did).get_data(as_text=True)
    det = _det(h, did)
    assert 'name="confirmado"' in det and 'name="protocolo"' in det and DEPOIS.strftime("%d/%m/%Y %H:%M") in det
    assert "aguarda o COS" in det
    r = ju.post(f"{CAIXA}/demandas/{did}/passo", data={"codigo": _codigo(h), "acao": "respondeu", "aba": "para",
                                                       "texto": "", "confirmado": "2026-12-19T07:30",
                                                       "protocolo": "0012345", "novo_id": "e00000000001"})
    assert r.status_code == 303
    # quem pediu vê a devolutiva: a data confirmada e o protocolo, no detalhe e no andamento
    det = _det(ana.get(CAIXA + "?dem=pedi&d=" + did).get_data(as_text=True), did)
    assert "<b>19/12/2026 07:30</b>" in det and "<b>0012345</b>" in det
    assert "Confirmado para 19/12/2026 07:30, protocolo 0012345" in det
