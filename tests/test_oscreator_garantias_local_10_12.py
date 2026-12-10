"""Garantias, o local da falha (Levi, 10/12/2026: "Na parte de chamados, em dados, tem que ter a opção de escolher onde
foi a falha ... às vezes é motor, às vezes é no próprio inversor, às vezes é no próprio tracker, às vezes é alguma coisa
específica"; "que não tiver, fica vazio").

Um ou mais locais da lista, no banco da Gridco como o status (`chamados_obs_store`, tipo "local"), com quem e quando;
sem escolha, a tela mostra a sugestão pela nota para confirmar. As regras da sugestão vêm do levantamento dos 168
chamados de tracker abertos em 10/12/2026; os casos abaixo imitam os reais com texto de mentira.

Fracttal e banco FALSOS (nada vai à rede). Nomes e números de mentira: o repositório é público."""
import sys

import pytest

from nexus.torres.oscreator import ponte

if ponte.RAIZ_CLONE not in sys.path:
    sys.path.append(ponte.RAIZ_CLONE)

from os_web import acomp_local as L  # noqa: E402
from os_web import acomp_web as aw  # noqa: E402

JWT = "aaa.eyJlbWFpbCI6InRlc3RlQGV4ZW1wbG8uaW52YWxpZCIsImV4cCI6OTk5OTk5OTk5OX0.sig"   # de mentira


def _n(campos=None, demais=None, info=None, historico=None):
    return {"campos": [{"chave": k, "valor": v} for k, v in (campos or {}).items()],
            "demais": [{"pergunta": k, "resposta": v} for k, v in (demais or {}).items()],
            "info": [{"rotulo": k, "valor": v} for k, v in (info or {}).items()],
            "historico": [{"data": d, "texto": t} for d, t in (historico or [])]}


TRACKER = {"tipo": "Estrutura Trackers", "code": "TESTE-ABC100-ETKR1", "ativo_nome": "Estrutura Trackers"}


# ── as opções ────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_as_opcoes_dependem_do_tipo_do_chamado_e_as_comuns_vem_sempre():
    assert L.opcoes(TRACKER)[:7] == list(L.DO_TRACKER)
    inv = L.opcoes({"tipo": "Inversor", "code": "TESTE-ABC100-INV1.1"})
    assert inv == [L.INVERSOR, L.VENTOINHA] + list(L.COMUNS)
    assert L.opcoes({"tipo": "Estação Meteorológica", "code": "TESTE-ABC100-EM1"}) == [L.EQUIPAMENTO] + list(L.COMUNS)
    assert L.OUTRO == L.opcoes(TRACKER)[-1]
    # o escolhido de outro grupo não some da tela
    assert L.MOTOR in L.opcoes({"tipo": "Inversor"}, [L.MOTOR])


def test_a_escolha_so_da_lista_na_ordem_dela_e_o_outro_pede_o_texto():
    assert L.limpar([L.MOTOR, L.TCU, L.MOTOR], "") == ([L.TCU, L.MOTOR], "")
    assert L.limpar([L.TCU], "texto que sobrou") == ([L.TCU], "")              # sem "Outro", o texto vai fora
    assert L.limpar([L.OUTRO], "  Trilho   do carro ") == ([L.OUTRO], "Trilho do carro")
    assert L.limpar([], "") == ([], "")                                         # nenhum = retirado
    for ruim in (([L.OUTRO], ""), (["Inventado"], ""), ([L.OUTRO], "x" * 121)):
        with pytest.raises(ValueError):
            L.limpar(*ruim)
    assert L.texto([L.TCU, L.OUTRO], "Trilho") == "TCU (controlador do tracker) + Outro: Trilho"


def test_vale_a_ultima_escolha_e_o_retirado_tambem_vale():
    obs = [{"tipo": "local", "quem": "A", "quando": "1", "extra": {"locais": [L.TCU]}},
           {"tipo": "obs", "extra": {}},
           {"tipo": "local", "quem": "B", "quando": "2", "extra": {"locais": [L.MOTOR, L.OUTRO], "outro": "Trilho"}}]
    e = L.escolhido(obs)
    assert (e["locais"], e["outro"], e["texto"], e["quem"]) == ([L.MOTOR, L.OUTRO], "Trilho",
                                                                 "Motor / atuador + Outro: Trilho", "B")
    assert L.escolhido(obs + [{"tipo": "local", "extra": {"locais": []}}])["texto"] == ""
    assert e["por"] == "tela"
    assert L.escolhido([{"tipo": "local", "extra": {"locais": [L.NCU], "por": "levantamento"}}])["por"] == "levantamento"
    assert L.escolhido([{"tipo": "obs"}]) is None


# ── a sugestão pela nota (só texto explícito; sem ele, nada) ───────────────────────────────────────────────────────
def test_o_que_o_tecnico_marcou_vale_primeiro():
    s = L.sugerir(TRACKER, _n({"tipo_equip": "TCU", "problema": "Bateria baixa"}))
    assert s["locais"] == [L.TCU] and "Componente com falha" in s["de"]


def test_o_ativo_ncu_ou_rsu_e_o_proprio_local():
    assert L.sugerir({"tipo": "Tracker", "code": "TESTE-ABC100-RSU1"}, _n())["locais"] == [L.RSU]
    assert L.sugerir({"tipo": "NCU", "code": "TESTE-ABC100-NCU1"}, _n())["locais"] == [L.NCU]


def test_os_campos_com_forma_vem_antes_do_texto_livre():
    assert L.sugerir(TRACKER, _n(info={"Equipamento": "Motor"}))["locais"] == [L.MOTOR]
    assert L.sugerir(TRACKER, _n({"modelo": "TCU01-AL"}))["locais"] == [L.TCU]          # o modelo da TCU
    # dois no mesmo campo valem os dois
    assert L.sugerir(TRACKER, _n(info={"Equipamento": "Diversos trackers (3 TCUs e 2 motores)"}))["locais"] == \
        [L.TCU, L.MOTOR]
    assert L.sugerir(TRACKER, _n(info={"Equipamento": "Estrutura de tracker"}))["locais"] == [L.ESTRUTURA]


def test_o_nome_do_modelo_nao_e_o_local():
    assert L.sugerir(TRACKER, _n(), "[Tracker 03.104 Marca Bi-motor] - Acompanhamento de chamado Marca") is None
    assert L.sugerir(TRACKER, _n(), "[Tracker 28.100 Marca 1V (um eixo de rotação horizontal)] - Acompanhamento") is None


def test_o_auxilio_da_bateria_e_teste_nao_local():
    s = L.sugerir(TRACKER, _n({"problema": "Depois dos testes o motor só gira com auxílio da bateria"}))
    assert s["locais"] == [L.MOTOR] and "auxílio" in s["trecho"]


def test_texto_livre_com_mais_de_um_local_fica_sem_sugestao():
    assert L.sugerir(TRACKER, _n({"problema": "TCUs sem comunicação e algumas com bateria; análise da antena da NCU"})) \
        is None


def test_varios_trackers_no_equipamento_nao_viram_so_a_rsu():
    n = _n(info={"Equipamento": "trackers 4, 5, 12 + RSU 1 e RSU 2"})
    assert L.sugerir(TRACKER, n, "[Estrutura Trackers · trackers 4, 5, 12 + RSU 1 e RSU 2] - Acompanhamento") is None


def test_o_historico_do_rma_e_da_troca():
    assert L.sugerir(TRACKER, _n(historico=[("23/03/2026", "RMA aprovado. Motor e TCU")]))["locais"] == [L.TCU, L.MOTOR]
    s = L.sugerir(TRACKER, _n(historico=[("27/04/2026", "Abertura do chamado"),
                                          ("30/04/2026", "Fabricante solicitou a troca da TCU")]))
    assert s["locais"] == [L.TCU] and s["de"].startswith("o histórico do chamado (30/04/2026)")
    # a linha que só cita, sem troca nem RMA, não sugere
    assert L.sugerir(TRACKER, _n(historico=[("10/09/2026", "NCU normalizada")])) is None


def test_sem_nada_escrito_fica_vazio():
    assert L.sugerir(TRACKER, _n(info={"Equipamento": "Tracker 49"}), "[Tracker 49.200] - Acompanhamento") is None


def test_a_ventoinha_do_inversor_pelo_tipo():
    s = L.sugerir({"tipo": "Inversor (ventoinhas externas)", "code": "TESTE-INV1"}, _n())
    assert s["locais"] == [L.VENTOINHA]


# ── a tela e a gravação ──────────────────────────────────────────────────────────────────────────────────────────────
NOTA_TCU = ("[CHAMADO] Acompanhamento — Marca · Tracker\nOS de campo: 12002 · Inspeção: 12003 · Ativo: TESTE-ABC100-ETKR1\n"
            "Campos do formulário do fabricante (coletados na inspeção):\n  problema: TCU queimada.\n")


def _linha(i, folio, nota="", status=1):
    return {"id": i, "folio": str(folio), "cliente": "Cliente Teste", "usina": "Usina Teste",
            "ativo": "Estrutura Trackers", "tipo": "Estrutura Trackers", "tipo_tarefa": "Administrativa", "note": nota,
            "descricao": "[Tracker 1.100] - Acompanhamento de chamado Marca", "status_id": status, "status": "",
            "data": "2026-12-01T13:00:00", "data_fim": "", "atribuido_a": "Analista Teste", "id_atribuido": None,
            "criado_por": "Pessoa Que Criou"}


@pytest.fixture
def tela(monkeypatch):
    import api
    import chamados_obs_store as obs_store
    import gridco_abas as ga
    from os_web import criar_app, rotas
    with rotas._MEMO_LOCK:
        rotas._MEMO.clear()
    linhas = [_linha(1, 9201, NOTA_TCU), _linha(2, 9202), _linha(3, 9203, status=4)]
    banco = []
    monkeypatch.setattr(api, "_code_to_loc", lambda: {})
    monkeypatch.setattr(api, "list_chamados", lambda **k: [dict(x) for x in linhas])
    monkeypatch.setattr(api, "total_chamados", lambda de=None: 3)
    monkeypatch.setattr(api, "tickets_os3_em_massa", lambda ids: {i: "" for i in ids})
    monkeypatch.setattr(api, "get_os_detalhes",
                        lambda wid: {"folio": 9200 + wid, "notas": linhas[wid - 1]["note"],
                                     "code": "TESTE-ABC100-ETKR1", "subtarefas": [], "criado_por": "Pessoa Que Criou",
                                     "status_id": linhas[wid - 1]["status_id"]})
    monkeypatch.setattr(obs_store, "listar", lambda forcar=False: list(banco))
    monkeypatch.setattr(ga, "pode_gravar", lambda: True)

    def adicionar(folio, texto, tipo="obs", **k):
        reg = {"id": "r%d" % len(banco), "quando": "2026-12-10T10:00:%02d-03:00" % len(banco), "os": str(folio),
               "tipo": tipo, "texto": texto, "quem": k.get("quem", ""), "email": "", "ativo": k.get("ativo", ""),
               "extra": dict(k.get("extra") or {})}
        banco.append(reg)
        return reg
    monkeypatch.setattr(obs_store, "adicionar", adicionar)
    c = criar_app(segredo="teste", testing=True).test_client()
    with c.session_transaction() as s:
        s["jwt"] = JWT
        s["conta"] = {"nome": "Analista Teste", "email": "teste@exemplo.invalid", "perfil": ""}
    yield c, banco
    with rotas._MEMO_LOCK:
        rotas._MEMO.clear()


def _dados(h):
    return h.split("<h2>Dados</h2>", 1)[1].split("</section>", 1)[0]


def test_sem_escolha_os_dados_mostram_a_sugestao_pela_nota_para_confirmar(tela):
    c, _ = tela
    d = _dados(c.get("/os/chamados/acompanhamento/9201").get_data(as_text=True))
    assert "<dt>Local da falha</dt>" in d and "data-local-abrir" in d and ">escolher</button>" in d
    assert "Pela nota: <b>TCU (controlador do tracker)</b>" in d and "data-local-confirmar" in d
    assert "De onde veio: a descrição do problema" in d                                         # de onde veio, no passar do mouse
    for o in L.DO_TRACKER + L.COMUNS:
        assert 'data-local-op="%s"' % o in d
    assert 'data-local-op="TCU (controlador do tracker)" aria-pressed="true"' in d     # a sugestão já marcada
    # sem nada na nota, sem sugestão
    assert "Pela nota" not in _dados(c.get("/os/chamados/acompanhamento/9202").get_data(as_text=True))


def test_escolher_grava_no_banco_aparece_nos_dados_e_na_linha_do_tempo(tela):
    c, banco = tela
    r = c.post("/os/api/acomp/9202/local", json={"locais": [L.MOTOR, L.TCU], "wid": 2})
    assert r.status_code == 200 and r.get_json()["ok"] is True
    assert [(b["os"], b["tipo"], b["texto"], b["extra"]) for b in banco] == \
        [("9202", "local", "Local da falha: TCU (controlador do tracker) + Motor / atuador",
          {"locais": [L.TCU, L.MOTOR], "outro": ""})]
    h = c.get("/os/chamados/acompanhamento/9202").get_data(as_text=True)
    assert "<span data-local-txt>TCU (controlador do tracker) + Motor / atuador</span>" in _dados(h)
    assert ">trocar</button>" in _dados(h) and "Pela nota" not in h
    assert "Local da falha: TCU (controlador do tracker) + Motor / atuador" in h.split('id="tl"', 1)[1]


def test_o_outro_grava_o_texto_e_fora_da_lista_nao_grava(tela):
    c, banco = tela
    assert c.post("/os/api/acomp/9202/local", json={"locais": ["Inventado"], "wid": 2}).status_code == 400
    assert c.post("/os/api/acomp/9202/local", json={"locais": [L.OUTRO], "wid": 2}).status_code == 400
    assert banco == []
    c.post("/os/api/acomp/9202/local", json={"locais": [L.OUTRO], "outro": "Trilho do carro", "wid": 2})
    assert banco[-1]["extra"] == {"locais": [L.OUTRO], "outro": "Trilho do carro"}


def test_a_mesma_escolha_nao_grava_de_novo_e_nenhum_retira(tela):
    c, banco = tela
    c.post("/os/api/acomp/9202/local", json={"locais": [L.TCU], "wid": 2})
    assert c.post("/os/api/acomp/9202/local", json={"locais": [L.TCU], "wid": 2}).get_json()["ok"] is True
    assert len(banco) == 1
    c.post("/os/api/acomp/9202/local", json={"locais": [], "wid": 2})
    assert banco[-1]["texto"] == "Local da falha retirado" and banco[-1]["extra"] == {"locais": [], "outro": ""}
    # retirado vale como escolha: a sugestão não volta
    assert "Pela nota" not in c.get("/os/chamados/acompanhamento/9202").get_data(as_text=True)


def test_o_gravado_pelo_levantamento_tem_a_marca_e_o_trocar_de_uma_pessoa_tira(tela):
    c, banco = tela
    banco.append({"id": "lev", "quando": "2026-12-10T09:00:00-03:00", "os": "9202", "tipo": "local",
                  "texto": "Local da falha: NCU", "quem": "Levantamento", "email": "", "ativo": "",
                  "extra": {"locais": [L.NCU], "outro": "", "por": "levantamento"}})
    d = _dados(c.get("/os/chamados/acompanhamento/9202").get_data(as_text=True))
    assert 'class="loc-lev"' in d and "levantamento das notas de 10/12/2026" in d and ">trocar</button>" in d
    # a pessoa que confirma o mesmo local grava, e a marca sai
    c.post("/os/api/acomp/9202/local", json={"locais": [L.NCU], "wid": 2})
    assert len(banco) == 2 and banco[-1]["extra"] == {"locais": [L.NCU], "outro": ""}
    assert 'class="loc-lev"' not in _dados(c.get("/os/chamados/acompanhamento/9202").get_data(as_text=True))


def test_os_cancelada_nao_grava_o_local(tela):
    c, banco = tela
    assert c.post("/os/api/acomp/9203/local", json={"locais": [L.TCU], "wid": 3}).status_code == 400
    assert banco == []


def test_no_raio_x_da_os_o_local_tem_caixa_propria(tela):
    c, _ = tela
    h = c.get("/os/chamados/acompanhamento/9201?blocos=1").get_data(as_text=True)
    assert "<h2>Dados</h2>" not in h
    caixa = h.split("<h2>Local da falha</h2>", 1)[1].split("</section>", 1)[0]
    assert "data-local-abrir" in caixa and "data-local-ed" in caixa and "Pela nota" in caixa


def test_a_escolha_entra_como_evento_na_linha_do_tempo():
    e = aw.entrada({"tipo": "local", "texto": "Local da falha: NCU", "quando": "2026-12-10T10:00:00-03:00"})
    assert e["ev"] is True and e["editavel"] is False


def test_a_carga_do_levantamento_nao_conta_como_atualizacao_do_chamado(monkeypatch):
    """Gravada de uma vez nos 129 chamados, ela zeraria o "há N dias sem atualização" e o pulso de todos."""
    import chamados_obs_store as obs_store
    linhas = [{"id": "a", "quando": "2026-12-01T10:00:00-03:00", "os": "9301", "tipo": "obs", "texto": "x", "extra": {}},
              {"id": "b", "quando": "2026-12-10T15:00:00-03:00", "os": "9301", "tipo": "local", "texto": "y",
               "extra": {"locais": [L.TCU], "por": "levantamento"}},
              {"id": "c", "quando": "2026-12-10T15:00:00-03:00", "os": "9302", "tipo": "local", "texto": "z",
               "extra": {"locais": [L.TCU]}}]
    monkeypatch.setattr(obs_store, "listar", lambda forcar=False: linhas)
    assert obs_store.ultima_por_os() == {"9301": "2026-12-01T10:00:00-03:00", "9302": "2026-12-10T15:00:00-03:00"}
    assert obs_store.ultima_atualizacao(linhas[:2]) == "2026-12-01T10:00:00-03:00"
    assert obs_store.ultima_atualizacao(linhas[1:2]) == ""
