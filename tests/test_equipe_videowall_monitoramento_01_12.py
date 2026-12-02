"""O Monitoramento com alarme no vídeo wall do Mapa de equipe (01/12/2026).

Levi, 01/12/2026: "ao invés de usinas com problema agora, na parte de monitoramento [...] tem os alarmes, então fica em
vermelho, às vezes em amarelo. Eu quero que você faça uma visão só que está com problema. E aí vai pegar duas telas da
direita"; e antes, sobre os números: "Usina parada, comunicação, inversor fora". A leitura e a régua são as do
Monitoramento do COS (`nexus/cos/monitoramento.py`: o cartão da Ronda COS pelo Andamento); daqui é só o recorte das que
têm alarme, por cliente. Dados fictícios; nada vai à rede."""
from test_cos_monitoramento import AGORA, _curvas, _geracao, _leitura, _u

from nexus.cos import monitoramento as MO


def _painel(**mudar):
    return MO.painel(_leitura(_geracao(**mudar)), _leitura(_curvas()), AGORA, fixa=True)


def test_so_as_usinas_com_alarme_por_cliente_em_ordem_alfabetica_com_o_total():
    """Levi, 01/12/2026: "Tenta mostrar um total por cliente. E aí a gente vai por ordem alfabética"."""
    usinas = _geracao()["usinas"] + [_u("scada-z1", "EX-Z100", "Usina Zeta", "Árvore Energia", chave="PAROU", texto="Parou",
                                        kw=0)]
    a = MO.alarmes(_painel(usinas=usinas))
    assert [c["cliente"] for c in a["clientes"]] == ["Árvore Energia", "Cliente A", "Cliente B"]    # o acento não pesa
    _arvore, um, dois = a["clientes"]
    assert um["por_alarme"] == {"parada": 1, "inversor": 1} and dois["por_alarme"] == {"inversor": 1, "velha": 1}
    assert [(x["nome"], x["alarme"]) for x in um["itens"]] == [("Usina Exemplo Dois", "parada"),
                                                                ("Usina Exemplo Um", "inversor")]
    assert [(x["nome"], x["alarme"]) for x in dois["itens"]] == [("Usina Exemplo SunOP", "inversor"),
                                                                  ("Usina Exemplo Três", "velha")]
    assert (um["usinas"], um["com_alarme"]) == (2, 2)
    parada, inversor = um["itens"]
    assert (parada["palavra"], parada["tom"]) == ("Parada", "critico")
    assert (inversor["palavra"], inversor["tom"]) == ("9 de 10 inversores", "alerta")
    assert dois["itens"][1]["palavra"] == "Sem leitura nova há 42 min" and dois["itens"][1]["tom"] == "neutro"


def test_os_numeros_dizem_o_que_somam():
    """Cada usina conta UMA vez, no alarme mais grave (a parada antes da comunicação, do inversor e da leitura velha)."""
    a = MO.alarmes(_painel())
    k = a["kpis"]
    assert (k["parada"], k["semcom"], k["inversor"], k["velha"]) == (1, 0, 2, 1)
    assert k["com_alarme"] == 4 and k["monitoradas"] == 4
    assert k["kw_agora"] == MO.painel(_leitura(_geracao()), None, AGORA).resumo["kw_agora"]


def test_quem_esta_normal_nao_entra():
    usinas = [_u("scada-x", "EX-X100", "Usina Normal", "Cliente C", inversores_online=10, inversores_total=10),
              _u("scada-y", "EX-Y100", "Usina Sem Contagem", "Cliente C", inversores_online=None, inversores_total=None),
              _u("scada-z", "EX-Z100", "Usina Muda", "Cliente C", kw=None, chave="SEM_COMUNICACAO",
                 texto="Sem comunicação")]
    a = MO.alarmes(_painel(usinas=usinas))
    assert [(x["nome"], x["alarme"], x["tom"]) for c in a["clientes"] for x in c["itens"]] == \
        [("Usina Muda", "semcom", "alerta")]
    assert a["clientes"][0]["usinas"] == 3 and a["kpis"]["semcom"] == 1


def test_de_noite_o_inversor_dormindo_nao_e_alarme():
    """STANDBY é o inversor dormindo sem sol (a régua do Monitoramento): não é falha, e a contagem dos que respondem não
    vira "inversor fora"."""
    usinas = [_u("scada-n", "EX-N100", "Usina Noite", "Cliente D", kw=0, chave="STANDBY", texto="Standby",
                 inversores_online=0, inversores_total=10)]
    assert MO.alarmes(_painel(usinas=usinas))["clientes"] == []


# ── a rota: o painel no vídeo wall ───────────────────────────────────────────────────────────────────────────────────
from pathlib import Path  # noqa: E402

from test_equipe_mapa_ml import com_mapa_base  # noqa: E402,F401
from test_equipe_tela import EMAIL, PCM, USINAS_CADASTRO, _entrar, _html, banco, pontos, relogio, setor  # noqa: E402,F401

RAIZ = Path(__file__).resolve().parents[1]


def _js(nome):
    return (RAIZ / "nexus" / "static" / nome).read_text(encoding="utf-8")


def test_o_painel_no_video_wall_por_cliente_com_o_total_e_as_paginas(cliente, pontos, setor, com_mapa_base,  # noqa: F811
                                                                      monkeypatch):
    from test_cos_monitoramento import _curvas

    from nexus.cos import andamento as AND

    class _Ligada:
        ligada = True
    monkeypatch.setattr(AND, "fonte", lambda cfg: _Ligada())
    monkeypatch.setattr(AND, "ler_geracao", lambda cfg: _leitura(_geracao()))
    monkeypatch.setattr(AND, "ler_curvas", lambda cfg: _leitura(_curvas()))
    monkeypatch.setattr(AND, "agora", lambda: AGORA)
    for _modo in ({"tv": "1"}, {"tv": "1", "telas": "6"}):
        st, html = _html(_entrar(cliente, EMAIL[PCM]), query_string=_modo)
        mon = html.split('class="eqtv-mon"', 1)[1].split('class="eqtv-mapa"', 1)[0]
        assert st == 200 and "Usinas com alarme agora" in mon and "lido às 14:00" in mon
        assert ">4</strong><span>de 4 usinas monitoradas com alarme" in mon
        assert "<span>Paradas</span><strong>1</strong>" in mon and "<span>Inversor fora</span><strong>2</strong>" in mon
        # os clientes em ordem alfabética, com o total de cada um, e as páginas de 10 s
        assert mon.index("Cliente A") < mon.index("Cliente B") and 'data-eqtv-paginas="7.5"' in mon
        assert '<span class="eqtv-mon-tot eqtv-mon-tot--parada"><b>1</b> parada</span>' in mon
        assert "9 de 10 inversores" in mon and "Sem leitura nova há 42 min" in mon and "data-eqtv-pagina" in mon


def test_o_mapa_do_video_wall_de_01_12():
    js = _js("campo-mapa.js")
    nossas = js.split("var L = [", 1)[1].split("];", 1)[0]
    # os focos, os anéis e os avisos ANTES da máscara de fora do Brasil (o de fora fica coberto)
    for camada in ("avisos", "avisos-linha", "focos", "aneis"):
        assert nossas.index(f'id: "{camada}"') < nossas.index('id: "fora"'), camada
    # o aviso só com as linhas, preenchido só no laranja e no vermelho
    assert 'var preenche = ["match", ["get", "nivel"], 1, 0, 2, 0.2, 0.28];' in js and '"fill-opacity": 0.24' not in js
    # o mapa neutro e o satélite entrando com o zoom (8 a 9,5); sem giro; a visão de abertura pelo endereço
    assert "if (D.tv) {" in js.split("function paleta()", 1)[1].split("var P = paleta();", 1)[0]
    assert "var ZOOM_SAT = [8, 9.5];" in js and 'if (fundoBase === "auto") {' in js
    assert "tvGirar" not in js and "TV.giro" not in js and 'get("tipo")' in js
    assert '"clima"' in js and 'data-tv-tipo="chuva"' not in (RAIZ / "nexus/torres/campo/templates/campo/equipe_tv.html").read_text(
        encoding="utf-8")
    # a bolinha redesenhada: a normal pequena e apagada, a crítica com o fio claro
    assert '"ok", mistura(P.t["--ok-cheio"], P.terra, 0.35)' in js and '"critico", P.t["--papel"]' in js


def test_as_paginas_de_10_s_e_o_fim_do_quadro_de_deslocamento():
    vw = _js("campo-videowall.js")
    assert "function paginas(caixa, trilho)" in vw and "function paginar(caixa, trilho)" in vw
    assert 'classList.toggle("eqtv-fora"' in vw and '".eqtv-mon:not(.eqtv-bar)"' in vw and '".eqtv-bar"' in vw
    # 7,5 s desde 02/12/2026: o número com fração, e todas as listas paginadas (o alarme e as barras)
    assert 'parseFloat(caixa.getAttribute("data-eqtv-paginas"))' in vw and 'querySelectorAll("[data-eqtv-paginas]")' in vw
    css = _js("campo.css")
    assert ".eqtv-mon .eqtv-fora{visibility:hidden}" in css and "eqtv-desloc" not in css
    tpl = (RAIZ / "nexus/torres/campo/templates/campo/equipe_tv.html").read_text(encoding="utf-8")
    assert 'class="eqtv-desloc"' not in tpl


# ── as barras por inversor das usinas SEM alarme (02/12/2026) ────────────────────────────────────────────────────────
# Levi, 02/12/2026: o Monitoramento com alarme numa tela só (a de cima, à direita) e, na de baixo, "os gráficos de barra
# por inversor [...] todas menos essas que estão com algum problema [...] por cliente [...] vai ficar atualizando a cada 7
# segundos, 7,5 segundos". A conta das barras é a da tela do COS (`inversores.js`, `barrasDaUsina`).
def _inv(n, pac, cap=None, veredito="GERANDO"):
    return {"id": f"X:{n}", "modbus_id": n, "nome": f"INV{n:02d}", "pac": pac, "capacidade": cap, "veredito": veredito}


def test_as_barras_pela_nominal_com_a_mediana():
    b = MO.barras({"inversores": [_inv(1, 50, 100), _inv(2, 100, 100), _inv(3, 0, 100, "DESLIGADO"), _inv(4, None, 100)]})
    assert b["por_nominal"] and [x["pct"] for x in b["barras"]] == [50, 100, 0, None]
    assert [x["tom"] for x in b["barras"]] == ["ok", "ok", "fora", "sem"]
    assert b["barras"][1]["fracao"] == 1 and b["barras"][0]["fracao"] == 0.5
    assert b["mediana"] == 0.75 and b["mediana_txt"] == "mediana 75%"         # a dos que estão gerando: 50 e 100


def test_as_barras_pelo_kw_quando_falta_a_nominal():
    b = MO.barras({"inversores": [_inv(1, 30), _inv(2, 60, 100), _inv(3, 45, veredito="SEM_COMUNICACAO")]})
    assert not b["por_nominal"] and [round(x["fracao"], 2) for x in b["barras"]] == [0.5, 1, 0.75]
    assert b["barras"][2]["tom"] == "semcom" and b["mediana_txt"] == "mediana 45 kW"


def test_so_as_sem_alarme_por_cliente_em_ordem_alfabetica():
    vivo = {"scada-a1": {"inversores": [_inv(1, 80, 100), _inv(2, 90, 100)]},
            "sunop-mro100": {"inversores": [_inv(1, 30, 50)]}}
    s = MO.sem_alarme_com_barras(_painel(), vivo)
    # o "Usina Exemplo Um" (9 de 10 inversores) e o SunOP têm alarme de inversor fora; a parada e a velha também: no
    # fixture, nenhuma fica; com a contagem cheia, o Um entra com as barras
    assert s["clientes"] == [] and s["usinas"] == 0
    usinas = _geracao()["usinas"]
    usinas[0]["inversores_online"] = 10
    s = MO.sem_alarme_com_barras(_painel(usinas=usinas), vivo)
    assert [c["cliente"] for c in s["clientes"]] == ["Cliente A"] and s["usinas"] == 1
    u = s["clientes"][0]["itens"][0]
    assert u["nome"] == "Usina Exemplo Um" and [x["pct"] for x in u["barras"]["barras"]] == [80, 90]
    assert s["clientes"][0]["kw_agora"] == 812.4


def test_sem_a_leitura_dos_inversores_a_usina_entra_sem_barras():
    usinas = [_u("scada-x", "EX-X100", "Usina Sem Vivo", "Cliente C", inversores_online=10, inversores_total=10)]
    s = MO.sem_alarme_com_barras(_painel(usinas=usinas), {})
    u = s["clientes"][0]["itens"][0]
    assert u["barras"] is None and u["nome"] == "Usina Sem Vivo"


def test_as_barras_na_tela_de_baixo_da_parede(cliente, pontos, setor, com_mapa_base, monkeypatch):  # noqa: F811
    """As barras só na parede de 6 telas (a de 1 tela nem lê os inversores ao vivo), as usinas sem alarme por cliente,
    com as páginas de 7,5 s."""
    from test_cos_monitoramento import _curvas

    from nexus.cos import andamento as AND

    class _Ligada:
        ligada = True
    usinas = _geracao()["usinas"]
    usinas[0]["inversores_online"] = 10                      # o "Usina Exemplo Um" sem alarme
    lidos = []

    def ao_vivo(cfg, caminho, ttl):
        lidos.append(caminho)
        if caminho == "/api/nexus/geracao/scada":
            return {"cartoes": [{"pid": "scada-a1", "inversores": [_inv(1, 80, 100), _inv(2, 40, 100)]}]}, ""
        return None, "fora"
    monkeypatch.setattr(AND, "fonte", lambda cfg: _Ligada())
    monkeypatch.setattr(AND, "ler_geracao", lambda cfg: _leitura(_geracao(usinas=usinas)))
    monkeypatch.setattr(AND, "ler_curvas", lambda cfg: _leitura(_curvas()))
    monkeypatch.setattr(AND, "ler_ao_vivo", ao_vivo)
    monkeypatch.setattr(AND, "agora", lambda: AGORA)
    _entrar(cliente, EMAIL[PCM])
    _st, um = _html(cliente, query_string={"tv": "1"})
    assert 'class="eqtv-mon eqtv-bar"' not in um and lidos == []
    _st, html = _html(cliente, query_string={"tv": "1", "telas": "6"})
    bar = html.split('class="eqtv-mon eqtv-bar"', 1)[1].split("data-eqtv-pagina hidden", 1)[0]
    assert "Usinas sem alarme" in bar and "Usina Exemplo Um" in bar and 'data-eqtv-paginas="7.5"' in bar
    assert bar.count('class="eqtv-b eqtv-b--ok"') == 2 and 'style="--h:100.0%"' in bar and 'style="--h:50.0%"' in bar
    assert "mediana 60%" in bar and "Usina Exemplo Dois" not in bar          # a parada fica no painel de cima
    assert set(lidos) == {"/api/nexus/geracao/scada", "/api/nexus/geracao/sunop", "/api/nexus/geracao/solaredge"}
