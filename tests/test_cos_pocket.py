"""As Ocorrências do COS no Nexus Pocket (27/12/2026): as contas (`nexus/pocket/ocorrencias.py`) e as duas rotas da torre COS.
Os dados são os do test_cos_normalizacoes, fictícios; nada vai à rede."""
import json

import pytest
from test_campo_visao import banco  # noqa: F401  (fixture)
from test_cos_normalizacoes import (AGORA, CICLO, ITENS, PANORAMA, _aberta, _em_andamento, _foto, _limpa, _n, _resp,  # noqa: F401
                                    _servir, ligada)
from test_setor_telas import ANA, CAIO, DADOS, _como, _salvar, _sem_copias, setores  # noqa: F401  (fixtures)

import nexus.torres.cos as T
from nexus.cadastro import setor_ids as SID
from nexus.cos import andamento as AND
from nexus.cos import normalizacoes as NO
from nexus.pocket import ocorrencias as PK

RAIZ = "/t/cos/normalizacoes/pocket"
PESSOAS_E_TEXTO = ("Fulana", "Beltrano", "Ciclano", "Tecnica Dois", "cabine exemplo", "Religada remotamente")


def _lt(itens=ITENS, **k):
    return AND.Leitura("", {"itens": itens, "carregando": False}, lido_em=AGORA.timestamp() - 35, **k)


def _so_a_um(i):
    return [12] if i.get("usina_codigo") == "EX-UM100" else []


# --- as contas -------------------------------------------------------------------------------------------------------

def test_a_lista_e_a_mesma_da_tela_do_computador():
    abertas, fechadas = PK.separar(_lt(), _em_andamento(), AGORA)
    p = NO.painel(_lt(), AGORA, andamento=_em_andamento())
    assert [i["registro"] for i in abertas + fechadas] == [i["registro"] for i in p.todos]
    assert [i["registro"] for i in abertas] == ["a1", "a2"]                   # a que já voltou conta uma vez, na volta
    # o computador não mostra as em andamento sem as normalizadas; no celular a leitura que falhou não esconde a outra
    assert {i["registro"] for i in PK.separar(AND.Leitura("fora", None), _em_andamento(), AGORA)[0]} == {"a1", "a2", "r1"}
    novembro = AND.instante("2026-11-03T10:00:00-03:00")                      # outro mês: só as que voltaram nele
    assert PK.separar(_lt(), None, novembro)[1] == [] and len(PK.separar(_lt(), None, novembro, "2026-10")[1]) == 5


def test_a_linha_diz_o_tempo_e_a_geracao_sem_chamar_de_gerando():
    a1, a2 = PK.separar(_lt(), _em_andamento(), AGORA)[0]
    x = PK.linha(a1, [12], {12: "Serra Alta 1"})
    assert (x["registro"], x["usina"], x["usinas"], x["falha"]) == ("a1", "Serra Alta 1", [12], "Desligamento de usina")
    assert (x["tempo"], x["tempo_det"], x["tom"], x["quando"], x["os"], x["os_status"]) == (
        "4 h 10", "sem gerar", "critico", "Técnico acionado", "18001", "Em processo 0%")
    y = PK.linha(a2, [], {})
    assert (y["usina"], y["tempo_det"], y["tom"], y["quando"], y["os"], y["os_status"]) == (
        "Usina Exemplo Um", "a conferir", "alerta", "Técnico acionado, aguarda peça", "", "")
    assert not {"operador", "tecnico", "descricao", "notas", "acao"} & set(x)
    # sem o Panorama das OS abertas ninguém sabe que a OS fechou
    f1 = NO.andamento([("Cliente A", _foto(_aberta("f1", os="18003", abertura="2026-10-26T08:00:00-03:00")))],
                      {"f1": {"os_aberta_em": "2026-10-26T09:00:00-03:00"}}, PANORAMA, AGORA)[0]
    assert (PK.linha(f1, [], {})["os_status"], PK.linha(f1, [], {}, False)["os_status"]) == ("Fechada", "")


def test_a_linha_da_normalizada_e_a_paginacao():
    muitas = [_n(f"m{k}", volta=f"2026-10-{1 + k % 26:02d}T08:00:00-03:00") for k in range(75)]
    r = PK.lista(_lt(muitas), [], AGORA, _so_a_um, {12: "Serra Alta 1"})["normalizadas"]
    assert (r["total"], r["pagina"], r["paginas"], len(r["linhas"])) == (75, 1, 3, 30)
    r = PK.lista(_lt(muitas), [], AGORA, _so_a_um, {}, pagina=9)["normalizadas"]
    assert (r["pagina"], len(r["linhas"])) == (3, 75)                          # além do fim, a última; e sempre da 1ª até ela
    r = PK.lista(_lt(muitas), [], AGORA, _so_a_um, {}, pagina=2)["normalizadas"]
    assert (r["pagina"], len(r["linhas"])) == (2, 60)
    x = {i["registro"]: PK.linha(i, [], {}) for i in PK.separar(_lt(), [], AGORA)[1]}
    assert (x["r2"]["tempo"], x["r2"]["tempo_det"], x["r2"]["quando"]) == ("3 h 53", "fora", "Voltou 19/10 05:53")
    assert (x["r4"]["tempo"], x["r4"]["tempo_det"]) == ("sem hora real", "")
    assert PK.lista(_lt(), _em_andamento(), AGORA, _so_a_um, {}, usina=99)["andamento"]["total"] == 0


def test_a_ficha_leva_os_nomes_as_notas_e_o_status_da_os():
    f = PK.ficha(PK.achar("r2", _lt(), [], AGORA), [], {})
    assert (f["tempo_rotulo"], f["tempo"], f["inicio"], f["volta"], f["geracao"]) == (
        "Ficou fora", "3 h 53", "19/10 02:00", "19/10 05:53", {"texto": "Parou", "tom": "critico"})
    assert f["protecoes"] == "27ABC, 59C" and f["tecnico"] == "Tecnica Dois" and f["os_status"]["tom"] == "critico"
    assert [n["texto"] for n in f["notas"]] == ["Religada remotamente as 06:00, trip exemplo."]
    a = PK.ficha(PK.achar("a2", _lt(), _em_andamento(), AGORA), [12], {12: "Serra Alta 1"})
    assert (a["tempo_rotulo"], a["tempo"], a["tom"], a["aguardando"], a["os"], a["os_status"]) == (
        "Fora há", "10 dias", "alerta", "Peça", "", None)
    assert PK.achar("r1", _lt(), _em_andamento(), AGORA)["situacao"] == "normalizada"          # a volta vence a fotografia
    assert PK.achar("r5", _lt(), [], AGORA) is None and PK.achar("nada", _lt(), [], AGORA) is None       # a desfeita


# --- as rotas --------------------------------------------------------------------------------------------------------

@pytest.fixture
def cos(ligada, monkeypatch):  # noqa: F811
    """O COS ligado, com uma fotografia, e a usina EX-UM100 ligada à 12 do Registro mestre."""
    monkeypatch.setattr(AND, "agora", lambda: AGORA)
    _servir(monkeypatch, _resp(ITENS))
    foto, vazia, pan = AND.Leitura("", _foto(_aberta("a1")), lido_em=1.0), AND.Leitura("", {}, lido_em=1.0), AND.Leitura("", PANORAMA, lido_em=1.0)
    monkeypatch.setattr(T, "_andamento_cos", lambda cfg, agora, leitura=None: (_em_andamento(), [foto, vazia, pan], []))
    monkeypatch.setattr(T, "_ligar_as_usinas", lambda: (_so_a_um, {12: "Serra Alta 1", 13: "Serra Alta 2"}, {12, 13}, ""))
    return ligada


def _get(c, caminho="", status=200):
    r = c.get(RAIZ + caminho, headers=DADOS)
    assert r.status_code == status and r.is_json, (r.status_code, r.get_data(as_text=True)[:300])
    assert "no-store" in r.headers["Cache-Control"]
    return r.get_json()


def test_a_rota_da_lista(cos, logado):
    d = _get(logado)
    assert (d["ligada"], d["mes"], d["mes_nome"], d["avisos"], d["usina"]) == (True, "2026-10", "Outubro", [], None)
    assert d["andamento"]["lida"] and [x["registro"] for x in d["andamento"]["linhas"]] == ["a1", "a2"]
    assert d["normalizadas"]["lida"] and [x["registro"] for x in d["normalizadas"]["linhas"]] == ["r1", "r3", "r4", "r2", "r6"]
    cru = json.dumps(d, ensure_ascii=False)
    assert not [p for p in PESSOAS_E_TEXTO if p in cru]                       # nome e texto livre, só na ficha


def test_a_usina_sem_leitura_nao_vira_sem_ocorrencia(cos, logado, monkeypatch):
    d = _get(logado, "?usina=12")
    assert d["usina_nome"] == "Serra Alta 1" and d["andamento"]["lida"] and d["andamento"]["total"] == 2
    d = _get(logado, "?usina=13")                                              # nenhuma fotografia trouxe a 13, e o COS nunca a registrou
    assert (d["andamento"]["lida"], d["andamento"]["total"]) == (False, 0) and d["normalizadas"]["lida"] is False
    monkeypatch.setattr(T, "_ligar_as_usinas", lambda: (lambda i: [13] if i.get("usina_codigo") == "EX-UM100" else [], {13: "Serra Alta 2"}, {13}, ""))
    monkeypatch.setattr(T, "_andamento_cos", lambda cfg, agora, leitura=None: ([], [AND.Leitura("", {"usinas": []}, lido_em=1.0)] * 3, []))
    monkeypatch.setattr(AND, "agora", lambda: AND.instante("2026-11-03T10:00:00-03:00"))
    d = _get(logado, "?usina=13")                                              # registrada em outubro: novembro é "nenhuma"
    assert (d["mes"], d["andamento"]["lida"], d["normalizadas"]["lida"], d["normalizadas"]["total"]) == ("2026-11", False, True, 0)
    assert _get(logado, "?usina=99")["normalizadas"]["lida"] is False          # o COS não tem por onde ligar esta usina
    assert logado.get(RAIZ + "?usina=abc").status_code == 400                  # senão viriam as de todas, como se fossem dela
    monkeypatch.setattr(T, "_andamento_cos", lambda cfg, agora, leitura=None: ([], [AND.Leitura("fora", None)] * 3, ["Cliente A: falhou"]))
    d = _get(logado)
    assert d["andamento"]["lida"] is False and "Não foi possível ler as ocorrências em andamento agora." in d["avisos"]


def test_a_usina_da_operacao_assistida_e_lida_mesmo_sem_nada_em_aberto(cos, logado, monkeypatch):
    """27/12/2026: a fotografia do cliente de O&M nunca traz a usina da assistida. Quando ela não tinha ocorrência em aberto a
    tela dizia "o COS não trouxe a leitura desta usina", todo dia, para uma usina que o COS acompanha."""
    monkeypatch.setattr(T, "_ligar_as_usinas", lambda: (lambda i: [13] if i.get("usina_codigo") == "EX-AST200" else _so_a_um(i),
                                                        {12: "Serra Alta 1", 13: "Serra Alta 2"}, {12, 13}, ""))
    dela = _n("v9", usina_codigo="EX-AST200", fora_do_escopo_oem=True, volta="2026-10-02T09:00:00-03:00")
    for carregando, lida in ((False, True), (True, False)):                    # na 1ª carga ainda não dá para dizer
        monkeypatch.setattr(NO, "ler", lambda cfg, agora, c=carregando: AND.Leitura("", {"itens": ITENS + [dela], "carregando": c}, lido_em=1.0))
        d = _get(logado, "?usina=13")["andamento"]
        assert (d["lida"], d["total"]) == (lida, 0), carregando


def test_a_contagem_com_um_cliente_a_menos_se_diz_pela_metade(cos, logado, monkeypatch):
    assert _get(logado)["andamento"]["parcial"] is False
    lidas = [AND.Leitura("", _foto(_aberta("a1")), lido_em=1.0), AND.Leitura("fora", None), AND.Leitura("", PANORAMA, lido_em=1.0)]
    monkeypatch.setattr(T, "_andamento_cos", lambda cfg, agora, leitura=None: (_em_andamento(), lidas, ["Cliente B: falhou (URLError)"]))
    d = _get(logado)
    assert d["andamento"]["lida"] is True and d["andamento"]["parcial"] is True
    assert d["avisos"][0] == "Faltam as em andamento de parte dos clientes: Cliente B: falhou."
    assert _get(logado, "?usina=12")["andamento"]["parcial"] is False          # a usina em foco veio na fotografia dela


def test_a_primeira_carga_ainda_nao_diz_que_o_mes_esta_vazio(cos, logado, monkeypatch):
    velhas = AND.Leitura("", {"itens": [_n("v1", volta="2026-07-02T09:00:00-03:00")], "carregando": True}, lido_em=AGORA.timestamp())
    monkeypatch.setattr(NO, "ler", lambda cfg, agora=None: velhas)
    d = _get(logado)
    assert d["carregando"] and (d["normalizadas"]["lida"], d["normalizadas"]["total"]) == (False, 0)


def test_a_rota_da_ficha(cos, logado, monkeypatch):
    f = _get(logado, "/a1")["ficha"]
    assert f["registro"] == "a1" and f["usina"] == "Serra Alta 1" and f["operador"] == "Fulana Operadora"
    assert _get(logado, "/r2")["ficha"]["acao"] == "Religamento Remoto"
    assert _get(logado, "/naoexiste", 404)["erro"] == "Esta ocorrência não está mais na lista do COS."
    monkeypatch.setattr(T, "_andamento_cos", lambda cfg, agora, leitura=None: ([], [AND.Leitura("fora", None)] * 3, ["Cliente A: falhou"]))
    assert _get(logado, "/naoexiste", 503)["erro"] == "Não foi possível ler esta ocorrência agora."       # não veio tudo: não é "saiu"


def test_sem_a_fonte_ligada(app, logado):
    d = _get(logado)
    assert d["ligada"] is False and d["avisos"] and "andamento" not in d
    assert _get(logado, "/a1", 503)["erro"] == "A leitura do COS ainda não está ligada neste servidor."


def test_a_ligacao_e_a_do_registro_mestre(ligada, banco, logado, monkeypatch):  # noqa: F811
    monkeypatch.setattr(AND, "agora", lambda: AGORA)
    _servir(monkeypatch, _resp([_n("x1", usina_codigo="THPN-ALT100", usina="ALTAIR - SP")]))
    monkeypatch.setattr(T, "_andamento_cos", lambda cfg, agora, leitura=None: ([], [], []))
    x = _get(logado, "?usina=1")["normalizadas"]["linhas"]
    assert [(i["registro"], i["usinas"], i["usina"]) for i in x] == [("x1", [1], "Altair")]


def test_so_abre_para_quem_tem_a_tela_ocorrencias(app, cos, setores, logado, monkeypatch):  # noqa: F811
    from nexus.auth import clientes
    assert _como(app, CAIO).get(RAIZ, headers=DADOS).status_code == 403                             # sem setor
    assert _salvar(logado, SID.PERFORMANCE, ["campo/rondas"]).status_code == 303
    for c in ("", "/a1"):
        assert _como(app, ANA).get(RAIZ + c, headers=DADOS).status_code == 403                     # com o Pocket, sem esta opção
    assert _salvar(logado, SID.PERFORMANCE, ["cos/normalizacoes"]).status_code == 303
    assert _como(app, ANA).get(RAIZ, headers=DADOS).status_code == 200
    monkeypatch.setattr(clientes, "conta_ativa", lambda *a, **k: True)
    c = _como(app, ANA)
    with c.session_transaction() as s:
        s.update(via="cliente", cliente_id=1, cliente_ate=4102444800)
    assert c.get(RAIZ, headers=DADOS).status_code == 403                                            # o cliente, nunca
