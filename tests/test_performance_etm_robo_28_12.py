"""As OS automáticas de ETM (28/12/2026). Levi: "gerar OSs automáticas" e, na pergunta de como elas abrem, "Com um clique".

O que se prova: a OS só fica pronta com as DUAS fontes (o BD e a estação ao vivo); a que lê ao vivo vira coleta; quem já
tem caso, recebe satélite ou acabou de ganhar OS sai da lista; o clique cria a OS de campo de hoje uma vez só, na sessão do
Fracttal de quem clicou. Nenhuma usina, cliente ou pessoa real; o Fracttal, a plataforma e o banco são de mentira."""
import sys
import types
from contextlib import nullcontext
from datetime import date, datetime, timedelta

import pytest

from test_engenharia_acompanhamento import _como
from test_engenharia_etm import banco  # noqa: F401
from test_performance_etm_casos_acoes import OS_ALFA, PESSOA_A, _BaseFalsa, mesa  # noqa: F401
from nexus.auth import setor_telas as ST
from nexus.cadastro import setor_ids as SID
from nexus.performance.etm import leitura, robo as R
from nexus.torres.oscreator import etm_robo as ER
from nexus.torres.performance import etm_robo_tela as TELA

URL, ABRIR = "/t/performance/etm/automaticas", "/os/_nexus/etm/robo/abrir"
SAME = {"Sec-Fetch-Site": "same-origin"}
ATE = date(2026, 12, 27)
MEIO_DIA = datetime(2026, 12, 28, 12, 0, tzinfo=R.BRT)
COM_ZERO = [{"sem_dados": False, "st": {"poa": "zerado", "ghi": "zerado"}}]
COM_LEITURA = [{"sem_dados": False, "st": {"poa": "ok", "ghi": "ok"}}]


def _dias(ipoa, ghi, g=100.0) -> dict:
    """Os últimos dias até ATE, do mais velho ao mais novo."""
    n = len(ipoa)
    return {ATE - timedelta(days=n - 1 - i): {"g": g, "ipoa": ipoa[i], "ghi": ghi[i]} for i in range(n)}


def _falha(dias=5, regra="sem_leitura"):
    return {"regra": regra, "dias": dias, "ultima": "2026-12-20", "valor": 5.0}


# ── a regra do BD ──
def test_dois_dias_sem_leitura_ainda_nao_e_defeito_e_tres_sao():
    j = R.julgar(_dias([5.1, 5.2, 0, None], [5, 5, 5.1, 5.2]), {"ipoa", "ghi"}, ATE)
    assert j["falhas"] == {} and "ghi" in j["lendo"]
    j = R.julgar(_dias([5.1, 0, None, 0], [5, 5.3, 5.1, 5.2]), {"ipoa", "ghi"}, ATE)
    assert j["falhas"] == {"ipoa": {"regra": "sem_leitura", "dias": 3, "ultima": "2026-12-24"}}


def test_o_dia_sem_geracao_nao_conta_e_a_usina_parada_nao_e_julgada():
    d = _dias([5.1, 0, 0, 0], [5, 5.3, 5.1, 5.2])
    d[ATE]["g"] = 0
    assert R.julgar(d, {"ipoa", "ghi"}, ATE)["falhas"] == {}
    velho = {ATE - timedelta(days=30 + i): {"g": 50, "ipoa": 0, "ghi": 0} for i in range(5)}
    assert R.julgar(velho, {"ipoa", "ghi"}, ATE) is None


def test_o_valor_repetido_por_tres_dias_e_defeito():
    j = R.julgar(_dias([5.1, 6.22, 6.22, 6.22], [5, 5.3, 5.1, 5.2]), {"ipoa", "ghi"}, ATE)
    assert j["falhas"]["ipoa"]["regra"] == "travado" and j["falhas"]["ipoa"]["dias"] == 3


def test_quem_nunca_leu_ghi_nao_e_cobrado_dele():
    j = R.julgar(_dias([5.1, 5.2, 5.3, 5.4], [None] * 4), {"ipoa", "ghi"}, ATE)
    assert j["falhas"] == {} and j["lendo"] == ["ipoa"]


def test_o_ipoa_fora_da_faixa_do_ghi_e_so_sinal():
    j = R.julgar(_dias([4.0, 4.1, 4.2, 4.3, 4.4], [5.0, 5.1, 5.2, 5.3, 5.4]), {"ipoa", "ghi"}, ATE)
    assert j["falhas"] == {} and j["sinais"] == ["IPOA em 81% do GHI"]


def test_as_linhas_da_aba_viram_o_resumo_do_dia():
    linhas = [{"Data": "2026-12-26", "IPOA (kWh/m²)": "5,4", "GHI (kWh/m²)": "", "Inversor 1": 10, "Inversor 2": "20,5"},
              {"Data": "2026-12-28", "IPOA (kWh/m²)": 1, "GHI (kWh/m²)": 1, "Inversor 1": 1, "Inversor 2": 1}]
    dias, tem = R.dias_da_aba(linhas, ATE)
    assert dias == {date(2026, 12, 26): {"g": 30.5, "ipoa": 5.4, "ghi": None}} and tem == {"ipoa", "ghi"}
    assert R.dias_da_aba([], ATE) == ({}, set())


def test_o_sensor_que_a_analista_disse_que_nao_existe_nao_e_cobrado():
    conf = {"BD_Thopen|Alfa|IPOA": {"r": "sem_ipoa", "v": "*"}, "BD_Performance|Beta|GHI@2026-11": {"r": "sem_ghi", "v": ""},
            "BD_Thopen|Gama|IPOA": {"r": "sem_ipoa", "v": "2026-05"}, "BD_Thopen|Teta|GHI": {"r": "fora_op", "v": "*"},
            "BD_Thopen|Zeta|IPOA": {"r": "nao_mob", "v": "2026-12"}, "BD_Thopen|Zeta|Inversor 1": {"r": "nao_mob", "v": "*"}}
    assert R.sem_sensor(conf, ATE) == {("bd_thopen", "Alfa"): {"ipoa"}, ("bd_performance", "Beta"): {"ghi"},
                                       ("bd_thopen", "Zeta"): {"ipoa"}}


def test_duas_abas_so_falham_juntas():
    ruim = {"falhas": {"ipoa": _falha(9)}, "lendo": [], "sinais": []}
    boa = {"falhas": {}, "lendo": ["ipoa"], "sinais": []}
    assert R.juntar_abas([ruim, dict(ruim, falhas={"ipoa": _falha(4)})])["falhas"]["ipoa"]["dias"] == 4
    j = R.juntar_abas([ruim, boa, None])
    assert j["falhas"] == {} and j["misto"] == ["ipoa"]
    assert R.juntar_abas([None]) is None


# ── a estação ao vivo e o cruzamento ──
@pytest.mark.parametrize("estacoes, esperado", [
    (COM_ZERO, "zerado"), (COM_LEITURA, "ok"), ([], ""), ([{"sem_dados": True, "st": {}}], ""),
    (COM_ZERO + COM_LEITURA, ""), (COM_ZERO + [{"sem_dados": False, "st": {"poa": "sem_leitura"}}], "zerado"),
    ([{"sem_dados": False, "st": {"poa": "sem_leitura"}}], "")])
def test_o_veredito_da_estacao(estacoes, esperado):
    assert R.do_sensor(estacoes, "ipoa")[0] == esperado


def test_a_os_so_fica_pronta_com_as_duas_fontes():
    f = {"falhas": {"ipoa": _falha()}, "misto": [], "sinais": []}
    bd = {str(u): f for u in (1, 2, 3, 4, 5, 6)}
    bd["7"] = {"falhas": {}, "misto": [], "sinais": ["PR médio de 120,0%"]}
    bd["8"] = {"falhas": {}, "misto": ["ipoa"], "sinais": []}
    vivo = {"1": COM_ZERO, "2": COM_LEITURA, "4": COM_ZERO, "5": COM_ZERO, "6": COM_ZERO, "8": COM_ZERO}
    c = R.classificar(bd, vivo, {4}, {5}, {6: {"folio": "1"}})
    ids = {k: [x["usina_id"] for x in v] for k, v in c.items()}
    assert ids == {"prontas": [1], "coleta": [2], "sem_confirmacao": [3, 8], "sinais": [7], "com_caso": [4, 6],
                   "satelite": [5]}
    assert R.classificar(bd, None, set(), set())["prontas"] == []          # estação ainda não conferida: nenhuma OS


def test_a_os_leva_so_o_sensor_confirmado():
    bd = {"1": {"falhas": {"ipoa": _falha(6), "ghi": _falha(14)}, "misto": [], "sinais": []}}
    vivo = {"1": [{"sem_dados": False, "st": {"poa": "ok", "ghi": "zerado"}}]}
    (x,) = R.classificar(bd, vivo, set(), set())["prontas"]
    assert [s["sensor"] for s in x["sensores"]] == ["GHI"]
    nota = R.nota_da_os(x["sensores"], "2026-12-27", MEIO_DIA.isoformat())
    assert "GHI: sem leitura há 14 dias, última em 20/12/2026. Estação ao vivo em zero." in nota
    assert nota.endswith("BD até 27/12/2026, estação conferida em 28/12/2026 às 12:00.") and R.MARCA_DA_NOTA in nota


def test_a_conferencia_de_ontem_so_vale_antes_das_10h():
    d = {"vivo": {"1": COM_ZERO}, "vivo_em": (MEIO_DIA - timedelta(days=1)).isoformat()}
    assert R.vivo_valido(d, MEIO_DIA.replace(hour=8)) == d["vivo"] and R.vivo_valido(d, MEIO_DIA) is None
    assert R.vivo_valido({"vivo": {}, "vivo_em": ""}, MEIO_DIA) is None


@pytest.mark.parametrize("volta", [True, False])
def test_a_plataforma_fria_ganha_uma_segunda_chance_e_o_erro_sai_em_portugues(monkeypatch, volta):
    """No ar, em 28/12/2026 às 15h12, logo depois do reinício, nenhuma fonte respondeu; dois minutos depois, 9 de 10."""
    lidas, esperas, guardado = [], [], {}
    d = {"bd": {}, "ate": "2026-12-27", "bd_em": MEIO_DIA.isoformat(), "vivo_em": ""}

    def vivo(cfg, b, andou):
        lidas.append(1)
        return ({"1": COM_ZERO}, ["sunop"]) if volta and len(lidas) == 2 else ({}, list(R.FONTES))
    monkeypatch.setattr("nexus.campo.visao._Base", lambda: None)
    monkeypatch.setattr(R, "_agora", lambda: MEIO_DIA)
    monkeypatch.setattr(R, "ler", lambda cfg: d)
    monkeypatch.setattr(R, "_ler_vivo", vivo)
    monkeypatch.setattr(R, "_guardar", lambda cfg, **k: guardado.update(k))
    monkeypatch.setattr(R, "time", types.SimpleNamespace(sleep=esperas.append, time=lambda: 1000.0))
    monkeypatch.setattr(R.threading, "Thread", lambda target, **k: types.SimpleNamespace(start=target))
    R.limpar()
    R.pedir(types.SimpleNamespace(config={}, app_context=nullcontext))
    assert len(lidas) == 2 and esperas == [R.ESPERA_FRIA_S]
    assert guardado.get("fora") == (["sunop"] if volta else None)
    assert R.andamento()["erro"] == ("" if volta else "a plataforma não respondeu a leitura das estações")
    R.limpar()


# ── a tela e o clique ──
class _Base(_BaseFalsa):
    por_id = {1: {"nome": "Usina Alfa", "responsavel_om_id": 50}, 2: {"nome": "Usina Beta", "responsavel_om_id": 50},
              9: {"nome": "Usina Teta"}}
    pessoas = [{"pessoa_id": 50}]

    def responsavel_da_usina(self, uid):
        return "Pessoa Responsável"


class _Vencida(Exception):
    pass


@pytest.fixture
def robo(app, mesa, monkeypatch, tmp_path):  # noqa: F811
    """A usina 1 (uma ETM) e a 2 (duas ETMs) com o IPOA em zero nas duas fontes; o Fracttal de mentira guarda o pedido."""
    mesa["base"] = _Base
    R.limpar()
    monkeypatch.setattr(R, "_arquivo", lambda cfg: str(tmp_path / "etm_robo.json"))
    monkeypatch.setattr(R, "_agora", lambda: MEIO_DIA)
    monkeypatch.setattr(R, "pedir", lambda app, forcar=False: mesa.setdefault("conferencias", []).append(forcar))
    monkeypatch.setattr(TELA, "com_satelite", lambda cfg: set())
    monkeypatch.setattr(leitura, "pedir_releitura", lambda *a, **k: None)
    monkeypatch.setattr(leitura, "reler_os", lambda f: mesa.setdefault("relidas", []).append(f))
    monkeypatch.setattr(ER, "sessao_do_os", lambda app: {"jwt": mesa.get("jwt", "j"), "conta": {"email": "a@exemplo.com"}})
    monkeypatch.setattr(ER, "responsavel_no_fracttal", lambda cfg, b, uid: (777, ""))
    monkeypatch.setattr(ER, "clone", lambda app: None)
    f = {"falhas": {"ipoa": _falha(6)}, "misto": [], "sinais": []}
    with app.app_context():
        R._guardar(app.config, bd={"1": f, "2": f}, ate="2026-12-27", bd_em=MEIO_DIA.isoformat(),
                   vivo={"1": COM_ZERO, "2": COM_ZERO}, vivo_em=MEIO_DIA.isoformat())
    pedidos = mesa["pedidos_fracttal"] = []

    def criar(etms, titulo, tarefa, subs, **k):
        pedidos.append((etms, titulo, tarefa, subs, k))
        if mesa.get("explode"):
            raise mesa["explode"]
        return mesa.get("resposta") or {"ok": True, "erros": [], "os": {"wo_folio": 24000 + len(pedidos)}}

    class _Contexto:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    api = types.SimpleNamespace(
        SEM_CONEXAO="sem conexão com o Fracttal", SessionExpired=_Vencida, _asset_by_code=lambda c: {"code": c, "id": 1}, _label_id=lambda n: 31,
        responsaveis_ao_vivo=lambda: [{"id_personnel": 777, "name": "Pessoa Responsável"}],
        _classif_ids=lambda a, b: {"id_task_type": 5, "tasks_types_description": a, "id_task_type_2": 6,
                                   "tasks_types_2_description": b},
        create_work_orders_agrupada=criar)
    sessao = types.SimpleNamespace(contexto=lambda jwt, email: _Contexto())
    monkeypatch.setitem(sys.modules, "api", api)
    monkeypatch.setitem(sys.modules, "os_web", types.SimpleNamespace(sessao=sessao))
    monkeypatch.setitem(sys.modules, "os_web.sessao", sessao)
    yield mesa
    R.limpar()


def _abrir(cli, uid):
    return cli.post(ABRIR, json={"usina_id": uid}, headers=SAME)


def test_a_tela_mostra_as_prontas_com_a_os_inteira(logado, robo):
    html = logado.get(URL).get_data(as_text=True)
    assert "2 OS prontas para abrir" in html and "Abrir as 2 OS" in html
    assert R.OS_TITULO in html and "Pessoa Responsável" in html and "ALF100-ESTM1" in html
    assert "BET200-ESTM1, BET200-ESTM2" in html and 'aria-current="page">OS automáticas</a>' in html
    assert robo["conferencias"] == [False]
    assert logado.post(URL + "/conferir", headers=SAME).status_code == 200 and robo["conferencias"] == [False, True]
    assert logado.post(URL + "/conferir", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403


@pytest.mark.parametrize("hora, diz", [(9, True), (15, False)])
def test_sem_a_estacao_ao_vivo_a_tela_so_promete_as_10h_antes_delas(app, logado, robo, monkeypatch, hora, diz):
    with app.app_context():
        R._guardar(app.config, vivo={}, vivo_em="")
    monkeypatch.setattr(R, "_agora", lambda: MEIO_DIA.replace(hour=hora))
    html = logado.get(URL).get_data(as_text=True)
    assert "à espera da estação ao vivo" in html and ("a conferência começa às 10h" in html) is diz


def test_a_usina_com_caso_em_andamento_sai_da_lista(logado, robo):
    robo["os"] = [OS_ALFA]
    html = logado.get(URL).get_data(as_text=True)
    assert "1 OS pronta para abrir" in html and "Já têm caso em andamento" in html
    assert _abrir(logado, 1).status_code == 409 and robo["pedidos_fracttal"] == []


def test_o_clique_cria_a_os_de_campo_uma_vez_so(logado, robo):
    r = _abrir(logado, 1)
    assert r.status_code == 200 and r.get_json() == {"ok": True, "folio": "24001", "aviso": ""}
    ((etms, titulo, tipo, subs, k),) = robo["pedidos_fracttal"]
    assert (etms, titulo, tipo, subs) == (["ALF100-ESTM1"], R.OS_TITULO, "Corretiva", list(R.OS_SUBTAREFAS))
    assert k["id_responsible"] == 777 and k["duracao"] == 5400 and k["etiqueta_ids"] == [31]
    assert k["tipo"] == {"id_priorities": 2, "id_c1": 5, "desc_c1": "Programada", "id_c2": 6, "desc_c2": "Automação e Controle"}
    assert "IPOA: sem leitura há 6 dias" in k["note"] and robo["relidas"] == ["24001"]
    assert _abrir(logado, 1).status_code == 409 and len(robo["pedidos_fracttal"]) == 1      # o 2º clique não repete
    assert "1 OS pronta para abrir" in logado.get(URL).get_data(as_text=True)


def test_duas_estacoes_viram_uma_os_com_duas_tarefas(logado, robo):
    assert _abrir(logado, 2).status_code == 200
    assert robo["pedidos_fracttal"][0][0] == ["BET200-ESTM1", "BET200-ESTM2"]


def test_a_recusa_do_fracttal_devolve_a_usina_a_lista(logado, robo):
    robo["resposta"] = {"ok": False, "erro": "ativo bloqueado"}
    r = _abrir(logado, 1)
    assert r.status_code == 502 and "ativo bloqueado" in r.get_json()["erro"]
    robo["resposta"] = None
    assert _abrir(logado, 1).status_code == 200


@pytest.mark.parametrize("queda", [
    {"explode": TimeoutError("sem resposta")},
    {"resposta": {"ok": False, "erro": "Falha ao criar as tarefas: Erro de conexão (RPC x): Connection aborted"}}])
def test_a_queda_no_meio_segura_a_usina_para_nao_duplicar(logado, robo, queda):
    robo.update(queda)
    assert _abrir(logado, 1).status_code == 502
    robo.update(explode=None, resposta=None)
    assert _abrir(logado, 1).status_code == 409 and len(robo["pedidos_fracttal"]) == 1


def test_a_falha_antes_de_gravar_nao_segura_a_usina(logado, robo, monkeypatch):
    def fora():
        raise ConnectionError("sem rede")
    ao_vivo = sys.modules["api"].responsaveis_ao_vivo
    monkeypatch.setattr(sys.modules["api"], "responsaveis_ao_vivo", fora)
    assert _abrir(logado, 1).status_code == 502 and robo["pedidos_fracttal"] == []
    monkeypatch.setattr(sys.modules["api"], "responsaveis_ao_vivo", ao_vivo)
    robo["resposta"] = {"ok": False, "erro": "Falha: Erro de conexão (RPC x): sem conexão com o Fracttal"}   # nem saiu
    assert _abrir(logado, 1).status_code == 502
    robo["resposta"] = None
    assert _abrir(logado, 1).status_code == 200


def test_a_tarefa_sem_os_avisa_e_nao_repete(logado, robo):
    robo["resposta"] = {"ok": True, "erros": [], "os": {}, "aviso": "a OS não fechou."}
    r = _abrir(logado, 1)
    assert r.status_code == 502 and "Conclua no Fracttal" in r.get_json()["erro"]
    assert _abrir(logado, 1).status_code == 409


def test_sem_o_login_do_fracttal_ou_com_ele_vencido_manda_entrar(logado, robo, monkeypatch):
    robo["jwt"] = ""
    r = _abrir(logado, 1)
    assert r.status_code == 401 and "/os/login" in r.get_json()["login"] and "automaticas" in r.get_json()["login"]
    robo["jwt"] = "j"

    def vencida():
        raise _Vencida()
    ao_vivo = sys.modules["api"].responsaveis_ao_vivo
    monkeypatch.setattr(sys.modules["api"], "responsaveis_ao_vivo", vencida)
    assert _abrir(logado, 1).status_code == 401
    monkeypatch.setattr(sys.modules["api"], "responsaveis_ao_vivo", ao_vivo)
    assert _abrir(logado, 1).status_code == 200
    robo["explode"] = _Vencida()                        # venceu DEPOIS de o pedido sair: não se abre de novo sozinho
    assert _abrir(logado, 2).status_code == 502
    robo["explode"] = None
    assert _abrir(logado, 2).status_code == 409


def test_quem_e_de_outro_setor_le_e_nao_abre(app, robo, monkeypatch):
    monkeypatch.setattr(ST, "acesso", lambda: {"tudo": False, "telas": {"performance/etm"},
                                               "setor": {"id": SID.COS, "nome": "COS"}, "erro": ""})
    c = _como(app.test_client(), PESSOA_A)
    html = c.get(URL).get_data(as_text=True)
    assert "2 OS prontas para abrir" in html and 'id="rb-abrir"' not in html and 'class="rb-m"' not in html
    assert _abrir(c, 1).status_code == 403 and robo["pedidos_fracttal"] == []
    assert c.post(ABRIR, json={"usina_id": 1}, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403


def test_o_responsavel_liga_pela_ficha_e_vale_a_conta_ativa(monkeypatch):
    from nexus.cadastro import fracttal_pessoal as FP
    pessoa = {"nome": "Pessoa Responsável", "email": "", "acesso": "Administrador"}
    contas = [dict(pessoa, id=777, conta_ativa=True), dict(pessoa, id=778, conta_ativa=False)]
    monkeypatch.setattr(FP, "ler_pessoal", lambda: {"pessoas": contas, "erro": ""})
    monkeypatch.setattr(FP, "fichas", lambda p, chave: [{"pessoa_id": 50, "nome": "Pessoa Responsável", "email": "",
                                                         "nome_padrao": "", "equipe_id": None, "status": "Ativo"}])
    assert ER.responsavel_no_fracttal({}, _Base(), 1) == (777, "")
    assert ER.responsavel_no_fracttal({}, _Base(), 9)[0] is None            # sem responsável no Registro mestre
    contas[1]["conta_ativa"] = True
    assert ER.responsavel_no_fracttal({}, _Base(), 1)[0] is None            # duas contas ativas: não se escolhe
