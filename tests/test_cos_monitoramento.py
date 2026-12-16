"""Torre COS: o Monitoramento (09/11/2026) — a geração em kW ao vivo e a curva do dia das usinas com logger e do SunOP.

O kW, a situação e a curva vêm prontos da Ronda COS, pelo Andamento (`GET /api/nexus/geracao` e `/geracao/curvas`); daqui
são os filtros, a faixa e o desenho da curva (nexus/cos/monitoramento.py). Nada vai à rede, e os dados são fictícios."""
import gzip
import json
import urllib.parse

import pytest

from nexus.cadastro import setor_ids as SID
from nexus.cos import andamento as AND
from nexus.cos import monitoramento as MO
from nexus.torres.cos import TORRE

CHAVE = "chave-de-teste-do-andamento"
AGORA = AND.instante("2026-11-09T14:01:00-03:00")


def _u(id_, codigo, nome, cliente, kw=812.4, chave="GERANDO", texto="Gerando", fresca=True, minutos=0, fonte="SCADA",
       tem_curva=True, **mudar):
    u = {"id": id_, "fonte": fonte, "usina_codigo": codigo, "nome": nome, "sub_usina": None, "cliente": cliente, "kw": kw,
         "inversores_online": 9, "inversores_total": 10, "situacao": {"chave": chave, "texto": texto},
         "lido_em": "2026-11-09T17:00:20.000Z", "minutos_atras": minutos, "fresca": fresca, "tem_curva": tem_curva}
    u.update(mudar)
    return u


def _geracao(**mudar):
    d = {"versao": 1, "gerado_em": "2026-11-09T14:00:30-03:00",
         "fontes": {"scada": {"configurado": True, "ok": True, "motivo": None, "canal_calado": False},
                    "sunop": {"configurado": True, "ok": False, "motivo": "1 de 10 plantas sem leitura do portal agora.",
                              "sem_leitura": ["sunop-xyz100"]}},
         "usinas": [
             _u("scada-a1", "EX-UM100", "Usina Exemplo Um", "Cliente A", kw=812.4),
             _u("scada-b1", "EX-DOIS100", "Usina Exemplo Dois", "Cliente A", kw=0, chave="PAROU", texto="Parou"),
             # sem leitura nova há 42 min: fica fora da soma do "Gerando agora"
             _u("scada-c1", "EX-TRES100", "Usina Exemplo Três", "Cliente B", kw=1500.0, fresca=False, minutos=42),
             _u("sunop-mro100", "EX-MRO100", "Usina Exemplo SunOP", "Cliente B", kw=300, fonte="SUNOP", tem_curva=False),
         ]}
    d.update(mudar)
    return d


def _curvas():
    # de 15 em 15 min desde a meia-noite: o índice 20 é 05:00; às 05:30 não há amostra (o trecho quebra ali)
    return {"versao": 1, "gerado_em": "2026-11-09T14:00:40-03:00", "dia": "2026-11-09", "hoje": True, "passo_min": 15,
            "inicio": "2026-11-09T00:00:00-03:00",
            "curvas": [{"id": "scada-a1", "kw": [None] * 20 + [10, 50, None, 120]}], "sem_serie": []}


def _leitura(d):
    return AND.Leitura("", d, lido_em=1.0)


# --- a regra -----------------------------------------------------------------------------------------------------------

def test_o_kw_em_pt_br_e_em_mw_a_partir_de_mil():
    assert MO.kw_txt(812.4) == "812 kW" and MO.kw_txt(1234) == "1,2 MW" and MO.kw_txt(0) == "0 kW"
    assert MO.kw_txt(None) == "—"      # a Ronda COS não sabe: nunca zero no lugar


def test_a_curva_quebra_onde_falta_amostra_e_acha_o_maximo():
    c = MO.curva([None] * 20 + [10, 50, None, 120], AND.instante("2026-11-09T00:00:00-03:00"), 15)
    # dois trechos (05:00–05:15 e 05:45): sem ponte por cima da falta
    assert c.linha.count("M") == 2 and c.area.count("Z") == 2
    assert c.maximo == 120 and c.maximo_em == "05:45"
    assert c.pontos[:4] == [("05:00", 10), ("05:15", 50), ("05:30", None), ("05:45", 120)]
    # a escala é a da própria usina: o máximo encosta em cima (1 px de folga), o zero embaixo
    assert c.linha.endswith(f",{1.0}")
    # sem amostra nenhuma na janela: sem desenho
    assert MO.curva([None] * 30, AND.instante("2026-11-09T00:00:00-03:00"), 15).linha == ""
    assert MO.curva([], None, 15).linha == ""


def test_a_parada_vem_primeiro_e_a_soma_so_conta_a_leitura_nova():
    p = MO.painel(_leitura(_geracao()), _leitura(_curvas()), AGORA)
    assert [x["id"] for x in p.itens] == ["scada-b1", "scada-a1", "sunop-mro100", "scada-c1"]
    # 812,4 + 0 + 300: a Três (1.500 kW sem leitura nova) fica fora
    assert p.resumo["kw_agora"] == pytest.approx(1112.4)
    assert p.resumo == {**p.resumo, "usinas": 4, "gerando": 3, "paradas": 1, "velhas": 1}
    um = next(x for x in p.itens if x["id"] == "scada-a1")
    assert um["curva"].maximo == 120 and um["codigo"] == "EX-UM100"
    assert next(x for x in p.itens if x["id"] == "sunop-mro100")["curva"] is None
    # a fonte que falhou em parte diz, com o motivo da Ronda COS
    assert p.avisos == ["SunOP: 1 de 10 plantas sem leitura do portal agora"]


def test_os_filtros_contam_antes_e_a_faixa_conta_o_filtrado():
    p = MO.painel(_leitura(_geracao()), None, AGORA, cliente="Cliente A")
    assert [x["id"] for x in p.itens] == ["scada-b1", "scada-a1"] and p.resumo["kw_agora"] == pytest.approx(812.4)
    assert p.clientes == [("Cliente A", 2), ("Cliente B", 2)]       # as opções contam todas, antes do filtro
    p = MO.painel(_leitura(_geracao()), None, AGORA, grupo="velhas")
    assert [x["id"] for x in p.itens] == ["scada-c1"] and p.contagem["velhas"] == 1 and p.contagem["todas"] == 4
    p = MO.painel(_leitura(_geracao()), None, AGORA, busca="sunop")
    assert [x["id"] for x in p.itens] == ["sunop-mro100"]


# --- a leitura do Andamento --------------------------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def _limpa():
    AND.limpar_cache()
    yield
    AND.limpar_cache()


@pytest.fixture
def ligada(app):
    app.config.update(NEXUS_COS_ANDAMENTO_URL="http://andamento.exemplo:3002", NEXUS_COS_ANDAMENTO_CHAVE=CHAVE,
                      NEXUS_COS_ANDAMENTO_CLIENTES="Cliente A,Cliente B")
    return app


def _servir(monkeypatch, respostas):
    pedidos = []

    def pedir(f, caminho, timeout=AND.TIMEOUT_S):
        pedidos.append((caminho, timeout))
        r = respostas.get(urllib.parse.urlsplit(caminho).path)
        if isinstance(r, Exception):
            raise r
        if r is None:
            raise AND.FonteErro("o Andamento não tem este cliente, ou a rota do Nexus está desligada lá", 404)
        return r
    monkeypatch.setattr(AND, "_pedir", pedir)
    monkeypatch.setattr(AND, "agora", lambda: AGORA)
    return pedidos


def test_a_api_fora_diz_e_a_ultima_leitura_boa_fica(ligada, monkeypatch):
    respostas = {"/api/nexus/geracao": _geracao()}
    pedidos = _servir(monkeypatch, respostas)
    with ligada.app_context():
        assert AND.ler_geracao(ligada.config).dados["usinas"]
        # o Andamento espera a API até 12 s: o Nexus espera mais que isso, e não os 5 s das outras rotas
        assert pedidos[-1] == ("/api/nexus/geracao", AND.TIMEOUT_GERACAO_S) and AND.TIMEOUT_GERACAO_S > 12
        AND._cache[(AND.fonte(ligada.config).url, "|geracao")] = (-1e9, *AND._cache[(AND.fonte(ligada.config).url,
                                                                                        "|geracao")][1:])
        respostas["/api/nexus/geracao"] = AND.FonteErro("o Andamento respondeu 503", 503)
        lt = AND.ler_geracao(ligada.config)
        assert lt.velha and lt.dados["usinas"] and lt.erro == "a API da Ronda COS não respondeu ao Andamento"
        AND.limpar_cache()
        respostas["/api/nexus/geracao"] = None
        lt = AND.ler_geracao(ligada.config)
        assert lt.dados is None and "ainda não tem a rota da geração" in lt.erro


# --- a tela ------------------------------------------------------------------------------------------------------------

@pytest.fixture
def tela(ligada, logado, monkeypatch):
    _servir(monkeypatch, {"/api/nexus/geracao": _geracao(), "/api/nexus/geracao/curvas": _curvas()})
    return logado


def test_a_tela_e_o_corpo_que_se_atualiza(tela):
    r = tela.get("/t/cos/monitoramento")
    html = r.get_data(as_text=True)
    # o "Gerando agora" da faixa (16/12/2026, no desenho do v2) escreve a unidade menor, ao lado do número
    assert r.status_code == 200 and "Usina Exemplo Um" in html and "812 kW" in html
    assert '<span class="n">1,1</span><small class="u">MW</small>' in html
    assert 'class="cos-curva"' in html and 'data-kw="10|50||120"' in html and "máx. 120 kW às 05:45" in html
    assert "sem curva: a Ronda COS ainda não gravou esta usina" in html and "SunOP: 1 de 10 plantas sem leitura" in html
    # o nome leva à ficha da usina; o corpo se atualiza pelo static/cos/monitoramento.js
    assert '/t/cos/usina/EX-UM100"' in html and "cos/monitoramento.js" in html
    r = tela.get("/t/cos/monitoramento?parcial=1&cliente=Cliente%20A")
    d = r.get_json()
    assert r.status_code == 200 and r.headers["Cache-Control"] == "private, no-store"
    assert "Usina Exemplo Um" in d["html"] and "Usina Exemplo Três" not in d["html"] and "<h1" not in d["html"]
    # os links do corpo são os da página, nunca os do pedaço
    assert "parcial" not in d["html"] and "situacao=parada" in d["html"]


def test_a_tela_e_do_setor_cos_e_entra_no_menu_sem_mexer_na_ordem():
    tela = TORRE.tela("monitoramento")
    assert tela.do_setor == SID.COS
    ids = [t.id for t in TORRE.telas]
    # o Acompanhamento segue a 1ª tela (o cartão do COS no Início); desde 12/11/2026 (a reorganização do COS pelo dono)
    # o que se usa no turno vem logo depois dele: o Console e o Monitoramento
    assert ids[:3] == ["acompanhamento", "console", "monitoramento"]


# --- o videowall (?tv=1) -----------------------------------------------------------------------------------------------

def test_o_videowall_tem_ordem_fixa_os_clientes_e_a_atencao():
    g = _geracao()
    g["usinas"].append(_u("scada-d1", "EX-QUA100", "Usina Exemplo Quatro", "Cliente B", kw=None, chave="SEM_COMUNICACAO",
                          texto="Sem comunicação"))
    p = MO.painel(_leitura(g), None, AGORA, fixa=True)
    # a ordem da parede é sempre a mesma (cliente e nome): a que cai não troca de lugar
    assert [x["id"] for x in p.itens] == ["scada-b1", "scada-a1", "scada-d1", "sunop-mro100", "scada-c1"]
    w = MO.parede(p)
    assert [(c["cliente"], len(c["itens"]), c["anormais"]) for c in w["clientes"]] == [("Cliente A", 2, 1), ("Cliente B", 3, 2)]
    assert w["clientes"][0]["kw_agora"] == pytest.approx(812.4)
    # a atenção: a parada, depois a sem comunicação, depois a sem leitura nova
    assert [(x["id"], MO.anormal(x)) for x in w["atencao"]] == [("scada-b1", "parada"), ("scada-d1", "semcom"),
                                                               ("scada-c1", "velha")]


def test_a_escala_da_parede_fica_entre_os_limites():
    assert MO.escala_pedida("0,5") == 0.5 and MO.escala_pedida("1.25") == 1.25
    assert MO.escala_pedida(None) == 1 and MO.escala_pedida("abc") == 1 and MO.escala_pedida("0") == 1
    assert MO.escala_pedida("9") == MO.ESCALA_MAX and MO.escala_pedida("0.1") == MO.ESCALA_MIN


def test_a_tela_do_videowall_sem_a_casca_e_o_corpo_que_se_atualiza(tela):
    r = tela.get("/t/cos/monitoramento?tv=1&escala=0.5")
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and 'class="cos-tv-html"' in html and 'style="--escala:0.5"' in html
    # sem o menu e o topo do Nexus; com a coluna da atenção, o relógio e o JavaScript da parede
    assert 'class="topo"' not in html and "Atenção agora" in html and 'id="cos-tv-hora"' in html
    assert "cos/monitoramento-tv.js" in html and "Usina Exemplo Dois" in html and "Parada" in html
    d = tela.get("/t/cos/monitoramento?tv=1&parcial=1").get_json()
    assert "cos-tv-grade" in d["html"] and "<html" not in d["html"] and 'id="cos-tv-hora"' not in d["html"]
    # a página normal leva à parede, e a parede volta para ela
    assert "tv=1" in tela.get("/t/cos/monitoramento").get_data(as_text=True)
    assert 'href="?"' in html or "Sair do videowall" in html


# --- a visão por usina e os inversores (12/11/2026) --------------------------------------------------------------------

def test_um_cartao_por_usina_com_a_atencao_e_os_inversores_pelo_servidor_do_nexus(tela):
    html = tela.get("/t/cos/monitoramento").get_data(as_text=True)
    assert html.count('<article class="cos-mon-u') == 4 and 'data-gid="scada-a1"' in html
    assert "Atenção agora" in html and html.index("Atenção agora") < html.index('<article class="cos-mon-u')
    # 12/11/2026: sem NEXUS_COS_API_URL, o ao vivo vem pelo servidor do Nexus (sem login da Ronda COS): o cartão abre
    # os inversores, e a janela lê /t/cos/monitoramento/ronda-api
    assert 'id="cos-inv-dlg"' in html and "cos/inversores.js" in html and 'role="button"' in html
    assert 'api: "/t/cos/monitoramento/ronda-api",' in html and "pelaPorta: true," in html
    assert "cos/fluido.js" in html


def test_sem_a_fonte_do_andamento_nao_ha_janela_dos_inversores(logado):
    html = logado.get("/t/cos/monitoramento").get_data(as_text=True)
    assert "cos-inv-dlg" not in html and 'role="button"' not in html


def test_os_inversores_ao_vivo_pelo_servidor_do_nexus(ligada, logado, monkeypatch):
    scada = {"versao": 1, "configurado": True, "canal_calado": False, "cartoes": [{"pid": "p1", "inversores": [{"modbus_id": 1}]}]}
    curva = {"versao": 1, "dia": "2026-11-09", "pontos": [], "inversores": [{"modbus_id": 1, "pontos": []}]}
    pedidos = _servir(monkeypatch, {"/api/nexus/geracao/scada": scada, "/api/nexus/geracao/scada-curva": curva})
    r = logado.get("/t/cos/monitoramento/ronda-api/scada/monitoramento?entradas=separadas")
    assert r.status_code == 200 and r.get_json()["cartoes"][0]["inversores"] == [{"modbus_id": 1}]
    assert r.headers["Cache-Control"] == "private, no-store"
    # a mesma leitura serve a todos por 2 s: o segundo pedido não vai ao Andamento
    logado.get("/t/cos/monitoramento/ronda-api/scada/monitoramento?entradas=separadas")
    assert [p[0] for p in pedidos] == ["/api/nexus/geracao/scada"]
    r = logado.get("/t/cos/monitoramento/ronda-api/scada/curva/EXA01,EXA02?dia=2026-11-09")
    assert r.status_code == 200 and r.get_json()["inversores"][0]["modbus_id"] == 1
    assert pedidos[-1][0] == "/api/nexus/geracao/scada-curva?ids=EXA01%2CEXA02&dia=2026-11-09"
    # só os dois caminhos; o dia fora do formato é recusado
    assert logado.get("/t/cos/monitoramento/ronda-api/registros").status_code == 404
    assert logado.get("/t/cos/monitoramento/ronda-api/scada/curva/../auth").status_code == 404
    assert logado.get("/t/cos/monitoramento/ronda-api/scada/curva/EXA01?dia=ontem").status_code == 400


def test_a_leitura_ao_vivo_vai_em_gzip_ao_navegador_feita_uma_vez_por_leitura(ligada, logado, monkeypatch):
    """15/12/2026, o dono com a janela da Rio do Peixe I parada em "Lendo os inversores na Ronda COS…": a leitura ao
    vivo tinha 1,78 MB de JSON e ia inteira a cada pedido da tela. Com `Accept-Encoding: gzip` ela vai comprimida, os
    mesmos dados; sem o cabeçalho, como antes. E a compressão é uma por leitura: dois pedidos na mesma cópia, um gzip."""
    scada = {"versao": 1, "configurado": True, "canal_calado": False,
             "cartoes": [{"pid": f"p{i}", "inversores": [{"modbus_id": m, "pac": 100.5} for m in range(20)]} for i in range(40)]}
    _servir(monkeypatch, {"/api/nexus/geracao/scada": scada})
    feitos = []
    comprimir = gzip.compress
    monkeypatch.setattr(AND.gzip, "compress", lambda dados, **kw: feitos.append(1) or comprimir(dados, **kw))
    url = "/t/cos/monitoramento/ronda-api/scada/monitoramento?entradas=separadas"
    r = logado.get(url, headers={"Accept-Encoding": "gzip, deflate, br"})
    assert r.status_code == 200 and r.headers["Content-Encoding"] == "gzip" and "Accept-Encoding" in r.headers["Vary"]
    assert r.headers["Cache-Control"] == "private, no-store" and r.mimetype == "application/json"
    assert json.loads(gzip.decompress(r.data)) == scada
    sem = logado.get(url)
    assert "Content-Encoding" not in sem.headers and sem.get_json() == scada
    assert len(r.data) < len(sem.data) / 4
    logado.get(url, headers={"Accept-Encoding": "gzip"})
    assert len(feitos) == 1                       # a mesma leitura, a mesma compressão
    # q=0 recusa o gzip
    assert "Content-Encoding" not in logado.get(url, headers={"Accept-Encoding": "gzip;q=0"}).headers


def test_o_nexus_pede_gzip_ao_andamento_e_abre_o_que_vem(monkeypatch):
    """15/12/2026: o urllib não manda `Accept-Encoding` nem abre gzip sozinho. `_pedir` manda e abre; a resposta sem
    compressão (o Andamento de antes) segue igual."""
    vistos = []

    class _Resp:
        def __init__(self, corpo, encoding):
            self._corpo, self.headers = corpo, ({"Content-Encoding": encoding} if encoding else {})

        def read(self):
            return self._corpo

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    dados = {"cartoes": [{"pid": "p1"}]}
    respostas = [_Resp(gzip.compress(json.dumps(dados).encode()), "gzip"), _Resp(json.dumps(dados).encode(), None)]

    def abrir(req, timeout=None):
        vistos.append(req.get_header("Accept-encoding"))
        return respostas.pop(0)
    monkeypatch.setattr(AND, "_abrir", abrir)       # 16/12/2026: o urlopen com a conexão reaproveitada
    f = AND.Fonte(url="http://andamento.exemplo:3002", chave="x", clientes=[])
    assert AND._pedir(f, "/api/nexus/geracao/scada") == dados
    assert AND._pedir(f, "/api/nexus/geracao/scada") == dados
    assert vistos == ["gzip", "gzip"]


def test_o_historico_das_entradas_e_o_dia_que_passou_pelo_servidor_do_nexus(ligada, logado, monkeypatch):
    """13/11/2026, o dono: "como faço pra ver os gráficos de ontem ? precisamos armazenar por pelo menos 40 dias". O
    histórico das strings e dos MPPT de UM inversor num dia vem do Andamento (`/api/nexus/geracao/scada-entradas`), e a
    curva de um dia que passou leva o `?dia=`. O dia que passou não muda: uma hora de cópia; o de hoje, 60 s."""
    entradas = {"versao": 1, "usina_id": "EXA01", "modbus_id": 2, "dia": "2026-11-08", "strings": [], "mppts": [], "pontos": []}
    curva = {"versao": 1, "dia": "2026-11-08", "pontos": [], "inversores": []}
    pedidos = _servir(monkeypatch, {"/api/nexus/geracao/scada-entradas": entradas, "/api/nexus/geracao/scada-curva": curva})
    relogio = [1000.0]
    monkeypatch.setattr(AND.time, "monotonic", lambda: relogio[0])
    base = "/t/cos/monitoramento/ronda-api/scada/"
    r = logado.get(base + "entradas/EXA01/2?dia=2026-11-08")
    assert r.status_code == 200 and r.get_json()["usina_id"] == "EXA01" and r.headers["Cache-Control"] == "private, no-store"
    assert pedidos[-1][0] == "/api/nexus/geracao/scada-entradas?logger=EXA01&modbus=2&dia=2026-11-08"
    logado.get(base + "entradas/EXA01/2")                              # hoje (o AGORA dos testes é 09/11): sem o dia
    assert pedidos[-1][0] == "/api/nexus/geracao/scada-entradas?logger=EXA01&modbus=2"
    logado.get(base + "curva/EXA01?dia=2026-11-08")
    assert pedidos[-1][0] == "/api/nexus/geracao/scada-curva?ids=EXA01&dia=2026-11-08"
    # dois minutos depois: o dia que passou (as entradas e a curva) sai da cópia; o de hoje é relido
    relogio[0] += 120
    antes = len(pedidos)
    logado.get(base + "entradas/EXA01/2?dia=2026-11-08")
    logado.get(base + "curva/EXA01?dia=2026-11-08")
    assert len(pedidos) == antes
    logado.get(base + "entradas/EXA01/2")
    assert len(pedidos) == antes + 1
    # o inversor sem o número, o caminho torto e o dia fora do formato
    assert logado.get(base + "entradas/EXA01/dois").status_code == 404
    assert logado.get(base + "entradas/EXA01").status_code == 404
    assert logado.get(base + "entradas/../auth/2").status_code == 404
    assert logado.get(base + "entradas/EXA01/2?dia=ontem").status_code == 400


def test_os_inversores_do_sunop_pelo_servidor_do_nexus(ligada, logado, monkeypatch):
    """25/11/2026, o print do dono da aba Athon: a janela de uma usina do SunOP não mostrava gráfico nenhum. Os inversores
    dela vêm do Andamento (`/api/nexus/geracao/sunop`), com 15 s de cópia (o portal é lido uma vez por minuto na Ronda
    COS), e a curva de cada um pelo caminho de sempre, com o id da série gravada (`SUNOP-<código>`)."""
    sunop = {"versao": 1, "fonte": {"configurado": True, "ok": True}, "cartoes": [
        {"pid": "sunop-exa100", "fonte": "SUNOP", "usina_id": "SUNOP-EXA100", "usina_ids": ["SUNOP-EXA100"],
         "inversores_online": 14, "inversores_total": 14, "inversores": [{"id": "SUNOP-EXA100:1", "modbus_id": 1, "pac": 180}]}]}
    curva = {"versao": 1, "dia": "2026-11-09", "usina_ids": ["SUNOP-EXA100"],
             "inversores": [{"usina_id": "SUNOP-EXA100", "modbus_id": 1, "pontos": []}]}
    pedidos = _servir(monkeypatch, {"/api/nexus/geracao/sunop": sunop, "/api/nexus/geracao/scada-curva": curva})
    relogio = [1000.0]
    monkeypatch.setattr(AND.time, "monotonic", lambda: relogio[0])
    r = logado.get("/t/cos/monitoramento/ronda-api/sunop/monitoramento")
    assert r.status_code == 200 and r.get_json()["cartoes"][0]["inversores_online"] == 14
    assert r.headers["Cache-Control"] == "private, no-store"
    relogio[0] += 10                                     # dentro dos 15 s: a mesma leitura
    logado.get("/t/cos/monitoramento/ronda-api/sunop/monitoramento")
    assert [p[0] for p in pedidos] == ["/api/nexus/geracao/sunop"]
    relogio[0] += 10                                     # passou dos 15 s: lê de novo
    logado.get("/t/cos/monitoramento/ronda-api/sunop/monitoramento")
    assert [p[0] for p in pedidos] == ["/api/nexus/geracao/sunop"] * 2
    r = logado.get("/t/cos/monitoramento/ronda-api/scada/curva/SUNOP-EXA100")
    assert r.status_code == 200 and pedidos[-1][0] == "/api/nexus/geracao/scada-curva?ids=SUNOP-EXA100"
    assert logado.get("/t/cos/monitoramento/ronda-api/sunop/curva").status_code == 404


def test_os_inversores_do_solaredge_pelo_servidor_do_nexus(ligada, logado, monkeypatch):
    """30/11/2026, o dono com a Crateús 1 aberta: "não abre". As usinas da RenoGrid vêm do Andamento
    (`/api/nexus/geracao/solaredge`) nos campos do SunOP, com a mesma cópia de 15 s, e a curva pelo caminho de sempre
    (`SOLAREDGE-<código>`)."""
    solaredge = {"versao": 1, "fonte": {"configurado": True, "ok": True}, "cartoes": [
        {"pid": "solaredge-cts100", "fonte": "SOLAREDGE", "usina_id": "SOLAREDGE-CTS100", "usina_ids": ["SOLAREDGE-CTS100"],
         "inversores_online": 50, "inversores_total": 50,
         "inversores": [{"id": "SOLAREDGE-CTS100:1", "modbus_id": 1, "pac": 1.6}]}]}
    curva = {"versao": 1, "dia": "2026-11-30", "usina_ids": ["SOLAREDGE-CTS100"],
             "inversores": [{"usina_id": "SOLAREDGE-CTS100", "modbus_id": 1, "pontos": []}]}
    pedidos = _servir(monkeypatch, {"/api/nexus/geracao/solaredge": solaredge, "/api/nexus/geracao/scada-curva": curva})
    relogio = [1000.0]
    monkeypatch.setattr(AND.time, "monotonic", lambda: relogio[0])
    r = logado.get("/t/cos/monitoramento/ronda-api/solaredge/monitoramento")
    assert r.status_code == 200 and r.get_json()["cartoes"][0]["inversores_online"] == 50
    assert r.headers["Cache-Control"] == "private, no-store"
    relogio[0] += 10                                     # dentro dos 15 s: a mesma leitura
    logado.get("/t/cos/monitoramento/ronda-api/solaredge/monitoramento")
    assert [p[0] for p in pedidos] == ["/api/nexus/geracao/solaredge"]
    r = logado.get("/t/cos/monitoramento/ronda-api/scada/curva/SOLAREDGE-CTS100")
    assert r.status_code == 200 and pedidos[-1][0] == "/api/nexus/geracao/scada-curva?ids=SOLAREDGE-CTS100"
    assert logado.get("/t/cos/monitoramento/ronda-api/solaredge/curva").status_code == 404


def test_o_seletor_curva_ou_barras_so_com_o_ao_vivo_e_comeca_na_curva(tela):
    """25/11/2026, o pedido do cliente: escolher entre a curva de hoje e as barras por inversor, para comparar os
    inversores. O seletor nasce escondido e na curva (quem nunca escolheu não muda nada); o JavaScript mostra e aplica a
    escolha guardada. Sem o ao vivo dos inversores (sem a fonte do Andamento), não há barras a desenhar: não há seletor."""
    html = tela.get("/t/cos/monitoramento").get_data(as_text=True)
    assert html.count("data-cos-vista-sel") == 1 and 'data-vista="curva" aria-pressed="true"' in html
    assert 'data-vista="barras" aria-pressed="false"' in html and "Barras por inversor" in html
    assert 'class="det cos-curva-det"' in html        # a linha do máximo some junto com a curva nas barras
    assert "Curva ou barras." in html                 # a explicação no "!" da tela
    corpo = tela.get("/t/cos/monitoramento?parcial=1").get_json()["html"]
    assert "data-cos-vista-sel" not in corpo          # o seletor fica fora do corpo trocado a cada 30 s


def test_sem_a_fonte_nao_ha_seletor_de_barras(logado):
    assert "data-cos-vista-sel" not in logado.get("/t/cos/monitoramento").get_data(as_text=True)


def test_o_numero_de_serie_passa_pelo_servidor_do_nexus(ligada, logado, monkeypatch):
    """26/11/2026, o pedido do dono: o serial de cada inversor na janela da usina. A Ronda COS o manda em `numero_serie`
    (a chave nem vem quando não há), e o servidor do Nexus repassa o cartão como veio, sem remontar o inversor campo a
    campo (onde o campo novo sumiria calado)."""
    scada = {"versao": 1, "configurado": True, "canal_calado": False, "cartoes": [{"pid": "scada-exa01", "inversores": [
        {"id": "EXA01:1", "modbus_id": 1, "pac": 86, "numero_serie": "EXA0000001"}, {"id": "EXA01:2", "modbus_id": 2, "pac": 84}]}]}
    _servir(monkeypatch, {"/api/nexus/geracao/scada": scada})
    invs = logado.get("/t/cos/monitoramento/ronda-api/scada/monitoramento?entradas=separadas").get_json()["cartoes"][0]["inversores"]
    assert invs[0]["numero_serie"] == "EXA0000001" and "numero_serie" not in invs[1]


# --- o nome de campo do inversor (26/11/2026) -----------------------------------------------------------------------------
# O dono: "quero renomear esse INV 2 para INV3 (que seria o correto em campo). Caso o inversor tivesse sido substituido, eu
# colocaria o SN do inversor Novo e já buscaria em tempo real". Quem grava e decide é a API da Ronda COS, pelo Andamento; o
# Nexus repassa, com o `quem` de quem está logado aqui, e deixa a recusa passar com a frase da API.

def _enviar_falso(monkeypatch, respostas):
    pedidos = []

    def enviar(f, metodo, caminho, corpo=None):
        pedidos.append((metodo, caminho, corpo))
        return respostas.get((metodo, urllib.parse.urlsplit(caminho).path), (404, {"erro": "sem rota", "codigo": "X"}))
    monkeypatch.setattr(AND, "_enviar", enviar)
    return pedidos


def _como(cliente, nome):
    with cliente.session_transaction() as sess:
        sess["usuario"] = {**(sess.get("usuario") or {}), "nome": nome}


def test_o_nome_de_campo_grava_pelo_andamento_com_quem_esta_logado(ligada, logado, monkeypatch):
    base = "/t/cos/monitoramento/ronda-api/inversor-campo"
    resp = {"versao": 1, "ok": True, "gravado": True, "nome": "INV3", "numero_serie": "EXA0000002", "ao_vivo": None,
            "esperando": False, "troca": None}
    pedidos = _enviar_falso(monkeypatch, {("PUT", "/api/nexus/inversor-campo"): (200, resp)})
    _como(logado, "  Operador   Exemplo ")
    # a cópia do ao vivo dos cartões é esquecida: a leitura seguinte já vem com o nome novo
    chave = (AND.fonte(ligada.config).url, "/api/nexus/geracao/scada")
    AND._ao_vivo[chave] = (AND.time.monotonic(), {"cartoes": []}, "")
    r = logado.put(base, json={"cartao": "scada-exa01", "serie_atual": "EXA0000001", "nome": "INV3", "numero_serie": "EXA0000002",
                               "quem": "outra pessoa qualquer"})
    assert r.status_code == 200 and r.get_json()["nome"] == "INV3" and r.headers["Cache-Control"] == "private, no-store"
    assert pedidos == [("PUT", "/api/nexus/inversor-campo", {"cartao": "scada-exa01", "serie_atual": "EXA0000001", "nome": "INV3",
                                                             "numero_serie": "EXA0000002", "quem": "Operador Exemplo"})]
    assert chave not in AND._ao_vivo


def test_a_recusa_da_api_passa_com_a_frase_e_sem_esquecer_o_ao_vivo(ligada, logado, monkeypatch):
    base = "/t/cos/monitoramento/ronda-api/inversor-campo"
    recusa = {"versao": 1, "erro": "Já existe um INV3 nesta usina.", "codigo": "NOME_EM_USO"}
    _enviar_falso(monkeypatch, {("PUT", "/api/nexus/inversor-campo"): (409, recusa)})
    chave = (AND.fonte(ligada.config).url, "/api/nexus/geracao/scada")
    AND._ao_vivo[chave] = (AND.time.monotonic(), {"cartoes": []}, "")
    r = logado.put(base, json={"cartao": "scada-exa01", "serie_atual": None, "nome": "INV3", "numero_serie": "EXA0000002"})
    assert r.status_code == 409 and r.get_json() == recusa
    assert chave in AND._ao_vivo
    # o pedido que não é JSON nem chega ao Andamento
    assert logado.put(base, data="nome=INV3").status_code == 400
    # de outra página (outro site), 403
    assert logado.put(base, json={"cartao": "scada-exa01"}, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403


def test_a_busca_o_remover_e_o_historico_do_nome(ligada, logado, monkeypatch):
    base = "/t/cos/monitoramento/ronda-api/inversor-campo"
    achado = {"versao": 1, "serie": "EXA0000002", "ao_vivo": {"cartao": "scada-exa01", "logger": "EXA01", "modbus_id": 4}, "no_mesmo_cartao": True,
              "nome_de_campo": None}
    hist = {"versao": 1, "cartao": "scada-exa01", "historico": [{"id": 1, "nome_antes": None, "nome_depois": "INV3"}]}
    pedidos = _enviar_falso(monkeypatch, {("GET", "/api/nexus/inversor-campo/serie"): (200, achado),
                                          ("POST", "/api/nexus/inversor-campo/remover"): (200, {"versao": 1, "ok": True}),
                                          ("GET", "/api/nexus/inversor-campo/historico"): (200, hist)})
    _como(logado, "Operador Exemplo")
    r = logado.get(base + "/serie?serie=EXA0000002&cartao=scada-exa01")
    assert r.status_code == 200 and r.get_json()["ao_vivo"]["modbus_id"] == 4
    assert pedidos[-1] == ("GET", "/api/nexus/inversor-campo/serie?serie=EXA0000002&cartao=scada-exa01", None)
    r = logado.post(base + "/remover", json={"cartao": "scada-exa01", "numero_serie": "EXA0000002", "quem": "x"})
    assert r.status_code == 200 and pedidos[-1] == ("POST", "/api/nexus/inversor-campo/remover",
                                                    {"cartao": "scada-exa01", "numero_serie": "EXA0000002", "quem": "Operador Exemplo"})
    r = logado.get(base + "/historico?cartao=scada-exa01")
    assert r.status_code == 200 and r.get_json()["historico"][0]["nome_depois"] == "INV3"
    antes = len(pedidos)
    # a forma errada nem vai ao Andamento
    assert logado.get(base + "/serie?serie=a b").status_code == 400
    assert logado.get(base + "/serie?serie=EXA0000002&cartao=../auth").status_code == 400
    assert logado.get(base + "/historico?cartao=sunop-exa100").status_code == 400
    assert len(pedidos) == antes


def test_sem_a_fonte_o_nome_de_campo_diz_por_que(logado):
    r = logado.get("/t/cos/monitoramento/ronda-api/inversor-campo/serie?serie=EXA0000002")
    assert r.status_code == 503 and "não está ligada" in r.get_json()["erro"]


def test_o_andamento_fora_e_503_com_o_motivo(ligada, logado, monkeypatch):
    _servir(monkeypatch, {"/api/nexus/geracao/scada": AND.FonteErro("o Andamento respondeu 503", 503)})
    r = logado.get("/t/cos/monitoramento/ronda-api/scada/monitoramento")
    assert r.status_code == 503 and "503" in r.get_json()["error"]


def test_com_o_endereco_da_api_o_cartao_abre_os_inversores(tela, ligada):
    ligada.config["NEXUS_COS_API_URL"] = "https://api.exemplo/"
    ligada.config["NEXUS_COS_WEB_URL"] = "https://console.exemplo"
    html = tela.get("/t/cos/monitoramento").get_data(as_text=True)
    assert 'id="cos-inv-dlg"' in html and "cos/inversores.js" in html and 'role="button"' in html
    # o "Console" da janela dos inversores é o do Nexus (30/11/2026: a porta 3000 do Andamento não existe em HTTPS)
    assert 'api: "https://api.exemplo",' in html and 'console: "/t/cos/console",' in html
    assert "inversoresAbertos: {}" in html


def test_a_janela_tem_o_detalhe_do_inversor_escondido_com_o_voltar(tela):
    """13/11/2026, o dono: clicar num inversor e ver o gráfico dele e o das strings. O detalhe mora na mesma janela,
    escondido até o clique; o título recebe o foco (tabindex -1) e o "Voltar à usina" é botão de verdade. Também no
    videowall, que inclui a mesma janela."""
    for url in ("/t/cos/monitoramento", "/t/cos/monitoramento?tv=1"):
        html = tela.get(url).get_data(as_text=True)
        dlg = html[html.index('id="cos-inv-dlg"'):html.index("</dialog>")]
        assert '<section class="cos-inv-det" id="cos-inv-det" aria-labelledby="cos-inv-det-titulo" hidden>' in dlg
        assert '<h3 class="cos-inv-det-titulo" id="cos-inv-det-titulo" tabindex="-1">' in dlg
        assert '<button type="button" class="gc-btn gc-btn--contorno cos-inv-voltar">' in dlg and "Voltar à usina" in dlg
        assert 'class="cos-inv-det-corpo"' in dlg
        # o corpo da usina vem antes do detalhe e continua o mesmo (o JavaScript troca um pelo outro)
        assert dlg.index('class="cos-inv-corpo"') < dlg.index('class="cos-inv-det"')
        # 13/11/2026: o dia dos gráficos no topo fixo da janela (Hoje, Ontem e uma data), escondido até a usina abrir
        topo = dlg[dlg.index('<header class="cos-inv-topo">'):dlg.index("</header>")]
        assert '<div class="cos-inv-dias" role="group" aria-label="O dia dos gráficos" hidden>' in topo
        assert 'data-dia="hoje" aria-pressed="true">Hoje</button>' in topo and 'data-dia="ontem"' in topo
        assert '<input type="date" class="gc-campo cos-inv-dia-data"' in topo
        # 13/11/2026: o zoom no horário, com os controles visíveis e de teclado ("−", "+", "Dia inteiro" e o trecho)
        assert '<div class="cos-inv-zoom" role="group" aria-label="Zoom no horário dos gráficos" hidden' in topo
        assert 'cos-inv-zoom-menos" aria-label="Afastar: mostrar mais horas"' in topo and 'cos-inv-zoom-mais' in topo
        assert '>Dia inteiro</button>' in topo and 'class="cos-inv-zoom-trecho gc-num" aria-live="polite"' in topo


def test_as_usinas_da_assistida_da_thopen_que_a_ronda_cos_manda_sem_cliente():
    """O dono, 12/11/2026: as usinas com logger sem cadastro na Ronda COS (sem cliente) são da "Thopen - Operação
    Assistida", e só no Monitoramento. O cliente que a Ronda COS mandar vale primeiro."""
    g = _geracao()
    g["usinas"] += [_u("scada-noig", None, "Usina Exemplo Assistida", None),
                    _u("scada-arbr", None, "Usina Exemplo Assistida B", "Cliente C")]
    p = MO.painel(_leitura(g), None, AGORA)
    cli = {x["id"]: x["cliente"] for x in p.itens}
    assert cli["scada-noig"] == "Thopen - Operação Assistida" and cli["scada-arbr"] == "Cliente C"


def test_as_abertas_de_inversor_pela_fotografia():
    foto = {"usinas": [
        {"codigo": "EX-UM100", "ocorrencias": [
            {"tipo_falha": "Inversor offline", "equipamentos": ["Inversor 1.2"], "os": "17001",
             "abertura": "2026-11-09T08:00:00-03:00"},
            {"tipo_falha": "Desligamento de usina", "equipamentos": [], "os": "17002",
             "abertura": "2026-11-09T09:00:00-03:00"},
            {"tipo_falha": "Falha de comunicação", "equipamentos": ["Inversor 1.3"], "os": "R-abc",
             "abertura": "2026-11-08T10:00:00-03:00"}]},
        {"codigo": None, "ocorrencias": [{"tipo_falha": "Inversor offline", "equipamentos": [], "os": "1"}]}]}
    assert MO.abertas_de_inversor([foto]) == {"EX-UM100": [["Inversor 1.2", "Inversor offline", "17001", "2026-11-09"],
                                                           ["Inversor 1.3", "Falha de comunicação", "", "2026-11-08"]]}


def test_a_busca_ignora_acento_e_maiuscula_dos_dois_lados():
    # 13/11/2026, o dono: digitar o nome e só aparecer depois do Enter "fica incomodando". A tela filtra ao digitar
    # (static/cos/monitoramento.js) com a MESMA regra do servidor: toda palavra, sem acento ("tres" acha a "Três").
    for busca in ("tres", "TRÊS", "exemplo três", "ex-tres100"):
        p = MO.painel(_leitura(_geracao()), None, AGORA, busca=busca)
        assert [x["id"] for x in p.itens] == ["scada-c1"], busca
    assert MO.dobrar("Ribeirão Cascalheiras") == "ribeirao cascalheiras"


def test_a_tela_filtra_enquanto_digita_com_a_mesma_regra(tela):
    import shutil
    import subprocess
    from pathlib import Path
    js = Path(__file__).resolve().parents[1] / "nexus" / "static" / "cos" / "monitoramento.js"
    texto = js.read_text(encoding="utf-8")
    assert 'corpo.addEventListener("input"' in texto and "trocarEmVoltaDoFormulario" in texto
    assert 'e.key === "Enter"' in texto and "e.preventDefault()" in texto          # o Enter não recarrega a página
    if not shutil.which("node"):
        pytest.skip("sem node nesta máquina")
    script = ("require(process.argv[1]); const B = globalThis.NexusCosBusca;"
              "console.log(JSON.stringify([B.combina('UFV Ribeirão Cascalheiras THPN-RCS100 Thopen', B.palavrasDa('ribeirao thopen')),"
              " B.combina('Usina Exemplo Um EX-UM100 Cliente A', B.palavrasDa('dois')), B.palavrasDa('  Três  usinas ')]))")
    r = subprocess.run(["node", "-e", script, str(js)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    import json
    assert json.loads(r.stdout) == [True, False, ["tres", "usinas"]]


# --- o que o Monitoramento do COS lê, para a Sala de controle da Performance (16/11/2026) -----------------------------
def test_a_sala_de_controle_le_a_lista_e_os_inversores_do_cos(ligada, logado, monkeypatch, app):
    """Levi: "A lista de usinas do Monitoramento do COS [...] puxe a lista". A Sala (tela da plataforma) lê do Nexus, que
    tem a chave da Ronda COS: as usinas do Monitoramento e os inversores de agora, para conferir a fonte dela contra o
    logger. Abre para quem tem a tela da Sala, sem depender de ter o Monitoramento do COS."""
    from nexus.auth import setor_telas
    scada = {"versao": 1, "cartoes": [{"pid": "scada-exa", "pac_total_kw": 812.4, "situacao": {"chave": "GERANDO", "texto": "Gerando"},
                                       "inversores": [{"id": "EXA01:1", "nome": "Inversor 1.1", "modbus_id": 1, "pac": 61.2, "estado": "ok",
                                                       "veredito": "GERANDO", "mppts": [{"indice": 1, "strings": [{"indice": 1, "corrente": 6.1}, {"indice": 2, "corrente": 0}]}],
                                                       "strings_sem_mppt": [{"indice": 3, "corrente": 5.9}, {"corrente": None}]}]}]}
    _servir(monkeypatch, {"/api/nexus/geracao": _geracao(), "/api/nexus/geracao/scada": scada})
    r = logado.get("/t/performance/sala-de-controle/cos/usinas")
    assert r.status_code == 200
    us = r.get_json()["usinas"]
    assert "Usina Exemplo Um" in [u["nome"] for u in us] and all("curva" not in u for u in us)
    assert {u["fonte"] for u in us} <= {"SCADA Grid", "SunOP"} and all("kw" in u and "situacao" in u for u in us)
    r = logado.get("/t/performance/sala-de-controle/cos/inversores")
    assert r.status_code == 200
    assert r.get_json()["cartoes"] == [{"pid": "scada-exa", "kw": 812.4, "situacao": "Gerando", "inversores": [
        {"id": "EXA01:1", "nome": "Inversor 1.1", "modbus_id": 1, "kw": 61.2, "estado": "ok", "veredito": "GERANDO",
         "strings": 4, "com_corrente": 2, "ss": [[1, 6.1], [2, 0], [3, 5.9]]}]}]      # a string sem índice não entra na conferência
    with app.test_request_context():
        assert setor_telas.pode("/t/performance/sala-de-controle/cos/usinas", {"performance/sala-de-controle"})
        assert not setor_telas.pode("/t/performance/sala-de-controle/cos/usinas", {"cos/monitoramento"})


def test_a_sala_le_as_strings_do_dia_pelo_logger_com_a_copia_do_monitoramento(ligada, logado, monkeypatch, app):
    """Levi, 16/11/2026: "a leitura das strings e inversores na API COS > MONITORAMENTO é super rápida [...] aplique". A
    curva de strings da Sala vem do histórico gravado pela Ronda COS (5 em 5 min), pela mesma leitura e a mesma cópia da
    janela dos inversores do Monitoramento: hoje sem o dia (60 s), o dia que passou com 1 h, e um pedido só no Andamento."""
    from nexus.auth import setor_telas
    entradas = {"versao": 1, "usina_id": "EXA01", "modbus_id": 2, "dia": "2026-11-08", "passo_min": 5,
                "strings": [{"indice": 1, "mppt": 1}, {"indice": 2, "mppt": 1}], "mppts": [{"indice": 1}],
                "pontos": [{"em": "2026-11-08T13:00:00.000Z", "s": [612, 0]}]}
    pedidos = _servir(monkeypatch, {"/api/nexus/geracao/scada-entradas": entradas})
    relogio = [1000.0]
    monkeypatch.setattr(AND.time, "monotonic", lambda: relogio[0])
    base = "/t/performance/sala-de-controle/cos/entradas"
    r = logado.get(base + "?inv=EXA01:2&dia=2026-11-08")
    assert r.status_code == 200 and r.get_json()["pontos"][0]["s"] == [612, 0]
    assert pedidos[-1][0] == "/api/nexus/geracao/scada-entradas?logger=EXA01&modbus=2&dia=2026-11-08"
    relogio[0] += 600                                              # dez minutos depois, o dia que passou sai da cópia
    logado.get(base + "?inv=EXA01:2&dia=2026-11-08")
    assert len(pedidos) == 1
    logado.get(base + "?inv=EXA01:2&dia=" + AGORA.date().isoformat())   # hoje vai sem o dia (a cópia da janela do COS)
    assert pedidos[-1][0] == "/api/nexus/geracao/scada-entradas?logger=EXA01&modbus=2"
    logado.get(base + "?inv=EXA01:2")
    assert len(pedidos) == 2
    relogio[0] += 61                                               # hoje vence em 60 s
    logado.get(base + "?inv=EXA01:2")
    assert len(pedidos) == 3
    for ruim in ("?inv=EXA01", "?inv=../auth:1", "?inv=EXA01:2&dia=ontem", ""):
        assert logado.get(base + ruim).status_code == 400
    assert len(pedidos) == 3                                       # pedido torto nem sai daqui
    with app.test_request_context():
        assert setor_telas.pode(base, {"performance/sala-de-controle"}) and not setor_telas.pode(base, {"cos/monitoramento"})


def test_sem_a_ronda_cos_a_sala_recebe_o_motivo(logado):
    r = logado.get("/t/performance/sala-de-controle/cos/usinas")
    assert r.status_code == 503 and "não está ligada" in r.get_json()["erro"]
    assert logado.get("/t/performance/sala-de-controle/cos/inversores").status_code == 503
    assert logado.get("/t/performance/sala-de-controle/cos/entradas?inv=EXA01:2").status_code == 503


def test_a_usina_do_portal_solaredge_sai_com_o_selo_dela_e_a_fonte_avisa():
    """30/11/2026: as usinas da RenoGrid vêm do portal SolarEdge (`fonte: "SOLAREDGE"`). Antes, tudo que não era SunOP
    saía "SCADA Grid" no cartão; e a fonte que falha diz, com o motivo da Ronda COS, como as outras."""
    d = _geracao()
    d["fontes"]["solaredge"] = {"configurado": True, "ok": False, "motivo": "1 de 7 usinas sem leitura do portal agora.",
                                "sem_leitura": ["solaredge-cld200"]}
    d["usinas"].append(_u("solaredge-cts100", "EX-CTS100", "Usina Exemplo SolarEdge", "Cliente C", kw=900,
                          fonte="SOLAREDGE"))
    p = MO.painel(_leitura(d), None, AGORA)
    fontes = {x["id"]: x["fonte"] for x in p.itens}
    assert fontes["solaredge-cts100"] == "SolarEdge"
    assert fontes["sunop-mro100"] == "SunOP" and fontes["scada-a1"] == "SCADA Grid"
    assert "SolarEdge: 1 de 7 usinas sem leitura do portal agora" in p.avisos


# --- o inversor desligado no topo (15/12/2026) -------------------------------------------------------------------------
# O dono: "em casos em que existe 1 inversor desligado, o card não sobe pro topo, é essencial que tenha isso, assim como
# alarme do desligamento". A usina gerando com um inversor parado tem a situação GERANDO; quem separa é o ALARME da Ronda
# COS, que vem na linha desde a mesma data (nexus/cos/monitoramento.py, `alarme_da_linha` e `grupo_da_linha`).

_ALARME_INV = {"motivo": "PAROU", "texto": "1 de 10 inversores sem gerar (INV03) há 12 min", "desde_min": 12,
               "inversores_fora": 1, "total_inversores": 10}


def _com_inversor_desligado():
    g = _geracao()
    g["usinas"].append(_u("scada-e1", "EX-CIN100", "Usina Exemplo Cinco", "Cliente A", kw=700.0, alarme=_ALARME_INV))
    g["usinas"].append(_u("scada-d1", "EX-QUA100", "Usina Exemplo Quatro", "Cliente B", kw=None, chave="SEM_COMUNICACAO",
                          texto="Sem comunicação"))
    return g


def test_o_inversor_desligado_sobe_logo_depois_da_parada_e_e_alerta():
    p = MO.painel(_leitura(_com_inversor_desligado()), None, AGORA)
    # a parada, o inversor desligado, a sem comunicação, e só depois as que geram
    assert [x["id"] for x in p.itens] == ["scada-b1", "scada-e1", "scada-d1", "scada-a1", "sunop-mro100", "scada-c1"]
    e = next(x for x in p.itens if x["id"] == "scada-e1")
    assert (e["grupo"], e["tom"], MO.anormal(e)) == ("inversor", "critico", "inversor")
    assert e["alarme"]["texto"] == _ALARME_INV["texto"] and p.contagem["inversor"] == 1
    # é alerta na parede: entra na "Atenção agora", depois da parada e antes da sem comunicação, e conta "com alerta"
    w = MO.parede(MO.painel(_leitura(_com_inversor_desligado()), None, AGORA, fixa=True))
    assert [(x["id"], MO.anormal(x)) for x in w["atencao"]] == [("scada-b1", "parada"), ("scada-e1", "inversor"),
                                                               ("scada-d1", "semcom"), ("scada-c1", "velha")]
    assert [(c["cliente"], c["anormais"]) for c in w["clientes"]] == [("Cliente A", 2), ("Cliente B", 2)]
    # e no vídeo wall de alarmes a palavra é a do alarme, e não "10 de 10 inversores" (o inversor parado responde)
    al = MO.alarmes(MO.painel(_leitura(_com_inversor_desligado()), None, AGORA))
    itens = [i for c in al["clientes"] for i in c["itens"]]
    assert any(i["id"] == "scada-e1" and i["alarme"] == "inversor" for i in itens)


def test_so_o_alarme_de_parada_sobe_a_usina_que_gera():
    # o alarme de comunicação parcial (um coletor de dois, "N fora da leitura") segue no grupo da situação, como antes
    sem = {**_ALARME_INV, "motivo": "SEM_COMUNICACAO", "texto": "1 de 2 coletores (PAR02) sem enviar"}
    u = _u("scada-e1", "EX-CIN100", "Usina Exemplo Cinco", "Cliente A", alarme=sem)
    assert MO.grupo_da_linha(u, MO.alarme_da_linha(u)) == ("gerando", "ok")
    # a parada continua parada (o alarme não a rebaixa), e a API de antes, sem o campo, é a tela de antes
    u = _u("scada-b1", "EX-DOIS100", "Usina Exemplo Dois", "Cliente A", kw=0, chave="PAROU", alarme=_ALARME_INV)
    assert MO.grupo_da_linha(u, MO.alarme_da_linha(u)) == ("parada", "critico")
    assert MO.alarme_da_linha(_u("scada-a1", "EX-UM100", "Usina Exemplo Um", "Cliente A")) is None
    assert MO.alarme_da_linha({"alarme": {"motivo": "OUTRO", "texto": "x"}}) is None


def test_o_cartao_do_inversor_desligado_na_tela_e_no_videowall(ligada, logado, monkeypatch):
    _servir(monkeypatch, {"/api/nexus/geracao": _com_inversor_desligado(), "/api/nexus/geracao/curvas": _curvas()})
    html = logado.get("/t/cos/monitoramento").get_data(as_text=True)
    assert 'class="cos-mon-u cos-mon-u--inversor"' in html and 'class="st st--inversor"' in html
    assert _ALARME_INV["texto"] in html and "Inversor desligado<b>1</b>" in html
    assert "parada, inversor desligado, sem comunicação ou sem leitura nova" in html
    tv = logado.get("/t/cos/monitoramento?tv=1").get_data(as_text=True)
    assert "cos-tv-u--inversor" in tv and "Inversor desligado" in tv
