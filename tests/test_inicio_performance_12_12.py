"""O Início do setor Performance (Levi, 12/12/2026: "o início vai ser baseado no setor da pessoa [...] vamos começar pela
performance"; "pode implementar para o time de performance, inclusive os administradores").

O bloco aparece para o setor Performance e para o administrador, nunca para o cliente; cada número vem da tela dona (a
plataforma pela ponte, os furos, os casos de ETM e as demandas do Nexus) e a parte que não veio diz que não veio, sem
virar zero. A página nunca espera ninguém: lê a cópia, e nos testes nada é lido sozinho (nem rede, nem banco)."""
from datetime import date

import pytest

from conftest import SENHA_TESTE
from nexus.auth import setor_telas
from nexus.cadastro import setor_ids as SID
from nexus.performance import inicio as IP
from nexus.performance import inicio_vista as IV
from nexus.performance.coletas import furos_resumo as FR


@pytest.fixture(autouse=True)
def _sem_copia():
    IP.limpar()
    yield
    IP.limpar()


# ── o resumo da plataforma (o formato do GET /api/inicio/performance) ────────────────────
def _plataforma(**troca):
    d = {
        "ok": True, "mes": "2026-12", "gerado_em": "2026-12-12 01:00",
        "frescor": {"analise": "00:32:48", "falhas": "2026-12-11 13:46", "periodo": ["2026-12-01", "2026-12-11"],
                    "tempo_real": "00:26:35", "chamados": "2026-12-11T22:37:26Z"},
        "expurgo": {"montando": False, "feitas": 2, "de": 2, "erros": 0, "pendentes": 0, "calculado_em": "2026-12-12 00:40"},
        "resultado": {"ok": True, "n": 3, "com_pr": 2, "abaixo": 1, "abaixo_sem_expurgo": 2, "at": 80.0, "prod": 300.0,
                      "p50": 375.0, "exp": 12.4, "com_expurgo": 1, "pend": 0, "clientes": [
                          {"cliente": "Cliente X", "n": 2, "prx": 70.7, "meta": 80.0, "razao": 0.8838, "sinal": "alerta",
                           "abaixo": 1, "com_pr": 2, "exp": 12.4, "at": 76.0, "pend": 0,
                           "usinas": [{"u": "Sol Nascente 2", "sx": "ok", "prx": 81.0, "meta": 80.0, "pr": 81.0,
                                       "razao": 101.0, "exp": 0, "quedas": 0, "pend": False},
                                      {"u": "Água Boa", "sx": "critico", "prx": 60.0, "meta": 80.0, "pr": 52.0, "razao": 75.0,
                                       "exp": 12.4, "quedas": 2, "pend": False}],
                           "impacto": [{"u": "Água Boa", "falta": 66.0, "at": 60.0, "prx": 60.0, "meta": 80.0,
                                        "of": {"t": "Queda da rede", "mwh": 12.4, "txt": "OS 7"}, "pend": False}]},
                          {"cliente": "Cliente Y", "n": 1, "prx": None, "meta": None, "razao": None, "sinal": "neutro",
                           "abaixo": 0, "com_pr": 0, "exp": 0, "at": None, "pend": 0,
                           "usinas": [{"u": "Sem PR", "sx": "neutro", "prx": None, "meta": None, "pr": None, "razao": None,
                                       "exp": 0, "quedas": 0, "pend": False}], "impacto": []}]},
        "suspeitos": {"ok": True, "n": 1, "pr_alto": 0, "rel_alto": 0, "rel_baixo": 1, "sem_cos": 1,
                      "regua": {"pr": 90.0, "rel_alto": 110.0, "rel_baixo": 65.0},
                      "barras": [["PR acima de 90%", 0], ["PR acima de 110% da meta", 0], ["PR abaixo de 65% da meta", 1]],
                      "regua_txt": "PR acima de 90%, PR acima de 110% da meta de PR ou PR abaixo de 65% da meta de PR",
                      "linhas": [{"u": "Água Boa", "c": "Cliente X", "motivos": ["PR abaixo de 65% da meta"], "pr": 50.0,
                                  "meta": 80.0, "rel": 62.0, "at": 97.0, "quedas": 0, "exp": 0.0, "pend": False}]},
        "trackers": {"ok": True, "total": 1607, "usinas": 3, "sem": 1474, "usinas_sem": 2, "com_chamado": 1,
                     "chamados_lidos": True, "tempo_real_lido": True, "mes_paradas": 4673, "mes_abertas": 1607,
                     "serie": [["2026-12-01", 10, 4], ["2026-12-02", 20, 20]], "ate": "2026-12-11",
                     "fora": {"plantas": 0, "n": 0, "usinas": []},
                     "linhas": [{"usina": "Água Boa", "cliente": "Cliente X", "n": 90, "dias": 11, "cronicos": 0},
                                {"usina": "Sol Nascente 2", "cliente": "Cliente X", "n": 9, "dias": 1, "cronicos": 2}]},
        "strings": {"ok": True, "total": 458, "usinas": 1, "d3": 163, "dias_regua": 3, "mes_paradas": 1282,
                    "mes_abertas": 458, "serie": [["2026-12-01", 5, 5]],
                    "fora": {"plantas": 1, "n": 504, "usinas": ["Planta sem cadastro"]},
                    "linhas": [{"usina": "Água Boa", "cliente": "Cliente X", "n": 255, "d3": 0, "dias": 2}]},
        "comunicacao": {"ok": True, "n": 1, "total": 130, "por_cliente": [{"cliente": "Cliente X", "n": 1}], "lido": "00:26:35",
                        "linhas": [{"usina": "Água Boa", "cliente": "Cliente X", "ultima": "2026-12-11 05:46:00"}]},
        "chamados_trk": {"ok": True, "abertos": 51, "velhos": 23, "dias_regua": 30, "mais_antigo": 283},
    }
    d.update(troca)
    return d


FUROS = {"ok": True, "mes": "2026-12", "ate_dia": 10, "usinas": 149, "com_furo": 12, "dias": 1740, "cap": 4000, "peso": 0.435,
         "toda": 41, "todos_os_dias": 3, "calculando": False, "aviso": "", "feito_em": "12/12 00:50",
         "tipos": [{"id": "ger", "nome": "Geração (inversor)", "usinas": 5, "dias": 33},
                   {"id": "ipoa", "nome": "Irradiação no plano (IPOA)", "usinas": 6, "dias": 40},
                   {"id": "ghi", "nome": "Irradiação global (GHI)", "usinas": 7, "dias": 54}],
         "clientes": [{"cliente": "Cliente X", "usinas": 5, "com": 5, "dias": 50, "cap": 50, "peso": 1.0},
                      {"cliente": "Cliente Y", "usinas": 2, "com": 0, "dias": 0, "cap": 20, "peso": 0.0}]}
NEXUS = {"furos": lambda app: dict(FUROS), "etm": lambda app: {"ok": True, "n": 9, "sug": 4, "abe": 3, "con": 2, "tra": 5},
         "demandas": lambda app: {"ok": True, "abertas": 3, "vencem": 1, "vencidas": 1}}


def _lido(app, plataforma=None, motivo="", fontes=None):
    IP.atualizar(app, leitor=lambda cfg: (plataforma, motivo), fontes=NEXUS if fontes is None else fontes)


def _entrar(cliente, admin=True, via=None):
    assert cliente.post("/entrar", data={"senha": SENHA_TESTE}).status_code == 302
    with cliente.session_transaction() as s:
        s["admin"] = admin
        if via:
            s["via"] = via
    return cliente


def _no_setor(monkeypatch, setor_id, nome="x"):
    monkeypatch.setattr(setor_telas, "acesso", lambda: {"tudo": True, "telas": set(), "erro": "",
                                                        "setor": {"id": setor_id, "nome": nome} if setor_id else None})


# ── quem vê ────────────────────────────────────────────────────────────────────────────
def test_o_administrador_ve_o_inicio_da_performance_e_o_de_antes_fica_fechado_embaixo(app, cliente):
    _lido(app, _plataforma())
    html = _entrar(cliente).get("/?setor=performance").get_data(as_text=True)
    assert '<section class="ip" id="ip" data-espera="0"' in html and "inicio-setor.css" in html
    assert "inicio-setor.js" in html
    # os seis painéis, na ordem do esboço, e as pendências
    ordem = [html.index(f'data-abre="{k}"') for k in ("trk", "str", "com", "cli", "sus", "fur")]
    assert ordem == sorted(ordem)
    assert "Seguem parados <b>1.607 trackers</b>, <b>1.474 sem chamado nem OS de acompanhamento</b>" in html
    assert "<b>1 de 2 usinas</b> estão com o PR com expurgos abaixo da meta" in html
    for rot in ("Chamados de tracker há mais de 30 dias", "Casos de ETM esperando o analista", "Demandas para a Performance"):
        assert rot in html
    # o Início de antes continua na página, dentro do bloco fechado
    assert html.index('<details class="ip-nexus">') < html.index("Telas prontas") < html.index('class="card-torre')
    assert html.index('class="card-torre') < html.rindex("</details>")


def test_o_setor_performance_ve_e_os_outros_setores_seguem_no_inicio_de_antes(app, cliente, monkeypatch):
    _lido(app, _plataforma())
    _no_setor(monkeypatch, SID.PERFORMANCE, "Performance")
    assert 'id="ip"' in _entrar(cliente, admin=False).get("/").get_data(as_text=True)
    _no_setor(monkeypatch, SID.ZELADORIA, "Zeladoria")           # setor sem Início (o PCM ganhou o dele em 12/12/2026)
    html = cliente.get("/").get_data(as_text=True)
    assert 'id="ip"' not in html and "ip-nexus" not in html and "inicio-setor" not in html
    assert "Telas prontas" in html
    assert cliente.get("/?parte=performance").status_code == 404


def test_o_cliente_nunca_ve(app, cliente):
    _lido(app, _plataforma())
    html = _entrar(cliente, via="cliente").get("/").get_data(as_text=True)
    assert 'id="ip"' not in html and "inicio-setor" not in html


# ── a página nunca espera, e diz o que não veio ─────────────────────────────────────────────
def test_sem_leitura_nenhuma_a_pagina_abre_dizendo_que_esta_lendo_e_pede_o_bloco_de_novo(cliente):
    html = _entrar(cliente).get("/?setor=performance").get_data(as_text=True)
    assert 'data-espera="1"' in html and "Lendo a Plataforma de Performance" in html
    assert 'data-abre="trk"' not in html and "ip-kpis" not in html      # nenhum número antes de ler


def test_o_bloco_sozinho_vem_marcado_para_o_script_trocar(app, cliente):
    _lido(app, _plataforma())
    r = _entrar(cliente).get("/?parte=performance")
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and r.headers["X-Nexus-Parte"] == "inicio-performance"
    assert r.headers["Cache-Control"] == "no-store"
    assert html.lstrip().startswith("<section") or '<section class="ip"' in html
    assert "<html" not in html and "Telas prontas" not in html


def test_a_plataforma_fora_nao_esconde_o_que_e_do_nexus(app, cliente):
    _lido(app, None, "A Plataforma de Performance não respondeu agora (ConnectTimeout).")
    html = _entrar(cliente).get("/?setor=performance").get_data(as_text=True)
    assert "A Plataforma de Performance não respondeu agora (ConnectTimeout)." in html
    assert 'data-abre="trk"' not in html and 'data-abre="cli"' not in html
    assert 'data-abre="fur"' in html and "Casos de ETM esperando o analista" in html
    assert "Chamados de tracker em aberto" in html and "sem leitura" in html


def test_a_leitura_que_falha_depois_nao_apaga_a_boa_de_antes(app, cliente):
    _lido(app, _plataforma())
    _lido(app, None, "A Plataforma de Performance não respondeu agora (ReadTimeout).")
    c = IP.copia(app)
    assert c["plataforma"]["trackers"]["total"] == 1607 and "ReadTimeout" in c["motivo"]
    html = _entrar(cliente).get("/?setor=performance").get_data(as_text=True)
    assert 'data-abre="trk"' in html and "Os números da plataforma são da leitura de" in html


def test_a_parte_que_nao_veio_diz_o_motivo_e_nao_vira_zero(app, cliente):
    fontes = dict(NEXUS, etm=lambda app: {"ok": False, "motivo": "A leitura das OS de ETM ainda não terminou."},
                  furos=lambda app: 1 / 0)
    _lido(app, _plataforma(trackers={"ok": False, "motivo": "O pacote de Ocorrências do mês ainda não foi montado."}),
          fontes=fontes)
    html = _entrar(cliente).get("/?setor=performance").get_data(as_text=True)
    assert "O pacote de Ocorrências do mês ainda não foi montado." in html and 'data-abre="trk"' not in html
    assert "A leitura das OS de ETM ainda não terminou." in html
    assert "Não respondeu agora (ZeroDivisionError)." in html and 'data-abre="fur"' not in html
    assert 'data-abre="str"' in html                                  # as outras partes seguem


def test_o_pr_com_expurgos_em_calculo_mantem_a_pagina_perguntando(app, cliente):
    p = _plataforma()
    p["expurgo"]["montando"] = True
    p["resultado"]["pend"] = 4
    _lido(app, p)
    html = _entrar(cliente).get("/?setor=performance").get_data(as_text=True)
    assert 'data-espera="1"' in html and "<b>4</b> em cálculo" in html


def test_nos_testes_a_copia_nao_le_nada_sozinha(app):
    antes = __import__("threading").active_count()
    c = IP.copia(app)
    assert c == {"lido": False, "plataforma": None, "motivo": "", "nexus": {}, "lido_em": "", "renovando": False}
    assert __import__("threading").active_count() == antes


# ── a ponte ────────────────────────────────────────────────────────────────────────────
class _Resp:
    def __init__(self, status=200, corpo=None, marca="1"):
        self.status_code, self._corpo = status, corpo
        self.headers = {"X-Nexus-Leitura-Ok": marca} if marca else {}

    def json(self):
        return self._corpo


def test_a_leitura_pela_ponte_pede_o_caminho_exato_e_so_aceita_a_resposta_marcada(monkeypatch):
    from nexus.performance import ponte
    pedidos = []

    def enviar(**pedido):
        pedidos.append(pedido)
        return resposta[0]
    monkeypatch.setattr(ponte, "enviar", enviar)
    cfg = {"NEXUS_PLATAFORMA_URL": "http://plataforma.falsa", "NEXUS_PLATAFORMA_TOKEN": "t" * 40}
    resposta = [_Resp(corpo={"ok": True, "mes": "2026-12"})]
    assert IP.ler(cfg) == ({"ok": True, "mes": "2026-12"}, "")
    assert pedidos[0]["method"] == "GET" and pedidos[0]["url"].endswith("/api/inicio/performance")
    resposta[0] = _Resp(corpo={"ok": True}, marca="")                 # sem a marca da leitura: não é a plataforma
    assert IP.ler(cfg)[0] is None
    resposta[0] = _Resp(status=404, corpo={})
    assert IP.ler(cfg) == (None, "A Plataforma de Performance não entregou o resumo agora (resposta 404).")
    resposta[0] = _Resp(corpo={"erro": "x"})
    assert IP.ler(cfg)[0] is None

    def cai(**pedido):
        raise ponte.Ocupada()
    monkeypatch.setattr(ponte, "enviar", cai)
    assert IP.ler(cfg) == (None, "A Plataforma de Performance não respondeu agora (Ocupada).")
    assert IP.ler({}) == (None, "A Plataforma de Performance não está ligada a este Nexus (a ponte).")
    assert len(pedidos) == 4


# ── a vista ────────────────────────────────────────────────────────────────────────────
def _vista(plataforma, nexus=None):
    return IV.vista({"lido": True, "plataforma": plataforma, "motivo": "", "lido_em": "12/12 01:30",
                     "nexus": {k: f(None) for k, f in NEXUS.items()} if nexus is None else nexus})


def test_os_links_levam_a_tela_dona_ja_na_usina():
    v = _vista(_plataforma())
    # o `?p=` da moldura não aceita espaço: o nome da usina vai codificado por dentro
    assert v["trk"]["linhas"][0]["url"] == ("/t/performance/sala-de-controle?p=%2Fpainel%2Fsala-de-controle%3Fusina%3D"
                                            "%25C3%2581gua%2520Boa%26aba%3Dtrk")
    assert v["str"]["linhas"][0]["url"].endswith("%26aba%3Dstr")
    assert v["res"]["clientes"][0]["impacto"][0]["url"] == (
        "/t/performance/analise-das-usinas?p=%2Fpainel%2Fanalise-das-usinas%3Fusina%3D%25C3%2581gua%2520Boa%26mes%3D2026-12")
    from nexus.performance import porta
    from urllib.parse import parse_qs, urlsplit
    for url in (v["trk"]["linhas"][0]["url"], v["res"]["clientes"][0]["impacto"][0]["url"], v["com"]["linhas"][0]["url"]):
        p = parse_qs(urlsplit(url).query)["p"][0]
        assert porta.destino_permitido(p) == p, url                  # a moldura aceita o destino
    assert [k["url"] for k in v["pend"]] == ["/t/performance/sala-de-controle", "/t/performance/etm",
                                            "/t/comando/caixa-de-entrada?dem=setor"]
    assert v["urls"]["furos"] == "/t/performance/coletas/furos-de-coleta"


def test_o_cliente_na_tabela_os_quadrados_e_o_maior_impacto():
    v = _vista(_plataforma())
    cx, cy = v["res"]["clientes"]
    assert (cx["prx"], cx["meta"], cx["at"], cx["exp"], cx["sinal"]) == ("70,7%", "80,0%", "76%", "12", "alerta")
    assert [q["sx"] for q in cx["quad"]] == ["critico", "ok"]             # o crítico primeiro
    assert cx["quad"][0]["dica"] == ("Água Boa · Cliente X|PR com expurgos 60,0% · meta 80,0%|PR medido 52,0% · o expurgo "
                                     "de 2 quedas da rede devolveu 12,4 MWh")
    assert cx["quad"][1]["dica"].endswith("sem queda da rede no COS: o PR com expurgos é o PR medido")
    assert cx["impacto"][0]["of"] == {"t": "Queda da rede", "mwh": "12,4", "txt": "OS 7"}
    assert (cy["prx"], cy["meta"], cy["at"]) == ("", "", "") and cy["quad"][0]["dica"] == "Sem PR · Cliente Y|sem PR no mês"
    cols = v["res"]["cols"]
    assert len(cols["cols"]) == 1 and cols["sem_pr"] == 1 and cols["cols"][0]["v"] == "71%"


def test_as_pendencias_dizem_quem_espera_e_o_que_nao_foi_lido():
    v = _vista(_plataforma())
    ch, etm, dem = v["pend"]
    assert (ch["val"], ch["nota"], ch["pede"]) == ("23", "de 51 abertos · o mais antigo, 283 dias", False)
    assert (etm["val"], etm["nota"], etm["pede"]) == ("9", "4 sugeridos · 3 abertos · 2 a conferir", False)
    assert (dem["val"], dem["nota"], dem["pede"]) == ("3", "1 vencida · 1 vence até amanhã", True)
    v = _vista(_plataforma(chamados_trk={"ok": False, "motivo": "lendo os chamados"}),
               {"etm": {"ok": True, "n": 0, "sug": 0, "abe": 0, "con": 0}, "demandas": {"ok": False, "motivo": "lendo"}})
    ch, etm, dem = v["pend"]
    assert ch["val"] is None and ch["nota"] == "lendo os chamados"
    assert (etm["val"], etm["nota"], etm["pede"]) == ("0", "nenhum na vez do analista", False)
    assert dem["val"] is None and not v["fur"]["ok"]


def test_o_dado_suspeito_e_o_pr_sobre_a_meta_de_pr_escrito_pela_plataforma(app, cliente):
    """Levi, 12/12/2026: "Esse PR é calculado com geração e IPOA real. Se tiver alguma divergência pode ser falha nos
    dados". A régua e os rótulos vêm da plataforma; a coluna mostra o PR sobre a meta, e não a geração sobre o P50."""
    s = _vista(_plataforma())["sus"]
    assert [b["r"] for b in s["hb"]] == ["PR acima de 90%", "PR acima de 110% da meta", "PR abaixo de 65% da meta"]
    assert s["coluna"] == "PR sobre a meta" and s["linhas"][0]["rel"] == "62%" and s["linhas"][0]["motivos"] == "PR abaixo de 65% da meta"
    _lido(app, _plataforma())
    html = _entrar(cliente).get("/?setor=performance").get_data(as_text=True)
    assert "Régua: <b>PR acima de 90%, PR acima de 110% da meta de PR ou PR abaixo de 65% da meta de PR</b>" in html
    assert '<th class="ip-d">PR sobre a meta</th>' in html and "Geração × P50</th><th>O que já se sabe" not in html
    assert "o PR medido (geração e irradiância reais, sem expurgo) é comparado com a meta de PR" in html
    assert "a geração é comparada com o P50" not in html


def test_o_pr_anomalo_diz_a_causa_no_quadrado_e_mostra_o_pr_calculado_nos_suspeitos(app, cliente):
    """Levi, 15/12/2026: "Pode marcar esse traço e avisar por que o PR está anômalo [...] E isso tem que conversar com a
    parte inicial também. Mas não é aceitável não aparecer geração, esconder valores". A plataforma tira o PR que não
    vale (`pr` vazio) e manda a causa: o quadrado não diz "sem PR no mês", e o suspeito mostra o PR calculado."""
    p = _plataforma()
    p["resultado"]["clientes"][1]["usinas"].append(
        {"u": "Aparecida 3", "sx": "neutro", "prx": None, "meta": 76.0, "pr": None, "razao": None, "exp": 0, "quedas": 0,
         "pend": False, "anom": "POA negativa"})
    p["suspeitos"]["barras"].append(["PR anômalo (POA ou potência)", 1])
    p["suspeitos"]["linhas"].append(
        {"u": "Aparecida 3", "c": "Cliente Y", "motivos": ["PR anômalo: POA negativa"], "pr": None, "meta": 76.0, "rel": None,
         "at": 42.3, "quedas": 0, "exp": 0.0, "pend": False, "pr_calc": -5677.2, "causa": "poa_negativa",
         "causa_txt": "a POA do mês soma −0,5 kWh/m² (prevista 107,8): o sensor de irradiação lê negativo"})
    v = _vista(p)
    q = next(q for q in v["res"]["clientes"][1]["quad"] if q["dica"].startswith("Aparecida 3"))
    assert q["dica"] == "Aparecida 3 · Cliente Y|PR anômalo: POA negativa|fora do PR do cliente; a causa e o PR calculado na Análise"
    x = v["sus"]["linhas"][-1]
    assert (x["motivos"], x["pr"], x["calc"]) == ("PR anômalo: POA negativa", "", "−5.677,2%")
    assert x["causa"].endswith("o sensor de irradiação lê negativo")
    assert v["sus"]["linhas"][0]["calc"] == "" and v["sus"]["linhas"][0]["causa"] == ""      # a linha normal fica como era
    _lido(app, p)
    html = _entrar(cliente).get("/?setor=performance").get_data(as_text=True)
    assert "calculado −5.677,2%" in html and 'title="a POA do mês soma −0,5 kWh/m²' in html
    assert "PR anômalo (POA ou potência)" in html


def test_a_plataforma_de_antes_da_correcao_segue_dizendo_a_regua_que_ela_contou():
    """Entre o Nexus novo e a plataforma nova no ar (ela só sobe fora do período solar), o resumo ainda vem com a
    geração sobre o P50 e sem os rótulos: o painel escreve a régua que a plataforma de fato aplicou."""
    velho = {"ok": True, "n": 1, "pr_alto": 0, "at_alto": 0, "at_baixo": 1, "sem_cos": 1,
             "regua": {"pr": 90.0, "at_alto": 110.0, "at_baixo": 65.0},
             "linhas": [{"u": "Água Boa", "c": "Cliente X", "motivos": ["Geração abaixo de 65% da meta"], "pr": 52.0,
                         "meta": 80.0, "at": 60.0, "quedas": 0, "exp": 0.0, "pend": False}]}
    s = _vista(_plataforma(suspeitos=velho))["sus"]
    assert [b["r"] for b in s["hb"]] == ["PR acima de 90%", "Geração acima de 110%", "Geração abaixo de 65%"]
    assert s["coluna"] == "Geração × P50" and s["linhas"][0]["rel"] == "60%" and "P50 do mês" in s["frase"] and "P50" in s["nota"]


def test_os_furos_no_painel():
    f = _vista(_plataforma())["fur"]
    assert (f["peso_txt"], f["ate"], f["nome_mes"], f["dias_txt"]) == ("44%", "10/12", "dezembro", "1.740")
    assert [c["nome"] for c in f["cols"]["cols"]] == ["Cliente."]        # só o cliente com furo; o rótulo, em 8 letras
    assert [(b["r"], b["v"]) for b in f["hb"]] == [("Geração (inversor)", "33"), ("IPOA", "40"), ("GHI", "54")]


# ── os furos de coleta: a cópia da regra da tela (coletas-furos.js, calc) ──────────────────────
def _planta(eqs, usina="U1", cliente="Cliente X", src="BD_Performance", dias=4):
    return {"src": src, "usina": usina, "cliente": cliente, "days": list(range(1, dias + 1)),
            "eqs": [{"nome": n, "tipo": "x", "st": st} for n, st in eqs]}


def _res(*plantas):
    return {"months": {"2026-12": {"end": 5, "plants": list(plantas)}}}


def test_o_furo_pendente_e_o_da_tela():
    #            dia:    1    2    3    4
    p = _planta([("IPOA", "o" "d" "o" "p"),          # d = só o estimado: furo só no IPOA; p (usina parada) não é furo
                 ("GHI", "o" "d" "a" "w"),           # o d do GHI não é furo; o anômalo é; w (pendente de carga) não
                 ("Inversor 1", "v" "o" "z" "e"),    # vazio e zerado são furo; e (ausência esperada) não
                 ("Inversor 2", "x" "o" "o" "o")])
    u = FR.da_usina(p, {}, None, "2026-12")
    assert u["cap"] == 4 and u["dias"] == [0, 1, 2]
    assert u["tipos"] == {"ger": 2, "ipoa": 1, "ghi": 1}
    assert u["toda"] == 1                            # no dia 1 os dois inversores estão em furo: a UFV toda


def test_a_parada_do_cos_e_o_caso_de_etm_explicam_o_furo():
    p = _planta([("IPOA", "vvao"), ("Inversor 1", "vzoo"), ("Inversor 2", "ovoo")])
    p["eqs"][1]["cv"] = {"0": [0]}                   # a parada do COS cobre o dia 1 do inversor 1
    p["eqs"][0]["cv"] = {"2": [0]}                   # a parada do COS NÃO explica o anômalo
    etm = {"eqs": {"IPOA": {"0": [0], "2": [0]}}}    # o caso de ETM explica o vazio e o anômalo do IPOA
    u = FR.da_usina(p, {}, etm, "2026-12")
    assert u["tipos"] == {"ger": 1, "ipoa": 1, "ghi": 0} and u["dias"] == [1]
    sem = FR.da_usina(p, {}, None, "2026-12")
    assert sem["tipos"]["ipoa"] == 3


def test_a_validacao_da_equipe_tira_o_dia_do_pendente():
    p = _planta([("IPOA", "vvoo"), ("Inversor 1", "vvoo"), ("Inversor 2", "vvoo")])
    k = "BD_Performance|U1|"
    assert FR.da_usina(p, {}, None, "2026-12")["dias"] == [0, 1]
    # o item inteiro validado para sempre, e o mês dia a dia (só o dia 1 da UFV toda)
    conf = {k + "IPOA": {"v": "*", "r": "sem_ipoa"}, k + FR.UFV_TODA + "@2026-12": {"v": "2026-12", "dm": {"2026-12": {"1": "os"}}}}
    u = FR.da_usina(p, conf, None, "2026-12")
    assert u["dias"] == [1] and u["tipos"] == {"ger": 1, "ipoa": 0, "ghi": 0} and u["toda"] == 1
    # a validação de outro mês não vale; a de todos os inversores no dia vale pela UFV toda
    assert FR.da_usina(p, {k + "IPOA": {"v": "2026-11", "r": "sem_ipoa"}}, None, "2026-12")["tipos"]["ipoa"] == 2
    todos = {k + n: {"v": "*", "r": "fora_op"} for n in ("Inversor 1", "Inversor 2")}
    assert FR.da_usina(p, todos, None, "2026-12")["tipos"]["ger"] == 0


def test_o_resumo_do_mes_por_cliente_e_por_dado():
    r = FR.resumo(_res(_planta([("IPOA", "vvvv"), ("Inversor 1", "oooo")]),
                       _planta([("IPOA", "oooo"), ("Inversor 1", "ooov")], usina="U2"),
                       _planta([("IPOA", "oooo"), ("Inversor 1", "oooo")], usina="U3", cliente="Cliente Y"),
                       _planta([("Inversor 1", "voov")], usina="T1", cliente="", src="BD_Thopen")), mes="2026-12")
    assert (r["usinas"], r["com_furo"], r["dias"], r["cap"], r["peso"], r["todos_os_dias"], r["ate_dia"]) == (4, 3, 7, 16, 0.4375, 1, 4)
    assert [(c["cliente"], c["com"], c["dias"], c["peso"]) for c in r["clientes"]] == [
        ("Cliente X", 2, 5, 0.625), ("Thopen", 1, 2, 0.5), ("Cliente Y", 0, 0, 0.0)]
    assert {t["id"]: (t["usinas"], t["dias"]) for t in r["tipos"]} == {"ger": (2, 3), "ipoa": (1, 4), "ghi": (0, 0)}
    assert FR.resumo({"months": {}}) is None
    assert FR.mes_da_conta({"months": {"2026-11": {}, "2026-12": {}}}, "2026-12") == "2026-12"
    assert FR.mes_da_conta({"months": {"2026-10": {}, "2026-11": {}}}, "2026-12") == "2026-11"


def test_a_conta_guardada_dos_furos_nao_dispara_a_recontagem(tmp_path):
    from datetime import datetime
    from nexus.performance.coletas import furos_fonte as FF
    chamadas = []
    s = FF.Servico(str(tmp_path), lambda: chamadas.append("banco"), lambda agora: chamadas.append("cos"),
                   lambda: datetime(2026, 12, 12, 1, 0))
    assert s.guardado() == (None, False) and chamadas == []


# ── as demandas do setor ───────────────────────────────────────────────────────────────────
def test_as_contas_das_demandas_do_setor_saem_dos_campos_em_claro(app, monkeypatch):
    from nexus.comando import demandas as DM
    did = lambda n: f"d{n:011x}"
    dem = [{"demanda_id": did(1), "para_setor_id": SID.PERFORMANCE, "prazo_dias_uteis": 2, "registrado_em": "2026-12-01T12:00:00Z"},
           {"demanda_id": did(2), "para_setor_id": SID.PERFORMANCE, "prazo_dias_uteis": 2, "registrado_em": "2026-12-11T12:00:00Z"},
           {"demanda_id": did(3), "para_setor_id": SID.PCM, "prazo_dias_uteis": 2, "registrado_em": "2026-12-01T12:00:00Z"},
           {"demanda_id": "torto", "para_setor_id": SID.PERFORMANCE}]
    monkeypatch.setattr(DM, "copia", lambda: {"demandas": dem, "eventos": []})
    monkeypatch.setattr(DM, "passos_validos", lambda l, ev: ev)
    with app.app_context():
        c = DM.contas_do_setor(SID.PERFORMANCE, date(2026, 12, 12))
        assert c["abertas"] == 2 and c["vencidas"] == 1
        monkeypatch.setattr(DM, "copia", lambda: None)
        assert DM.contas_do_setor(SID.PERFORMANCE) is None            # sem a cópia: "lendo", não zero
