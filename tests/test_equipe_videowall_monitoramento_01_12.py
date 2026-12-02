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
        assert mon.index("Cliente A") < mon.index("Cliente B") and 'data-eqtv-paginas="10"' in mon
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
    assert 'classList.toggle("eqtv-fora"' in vw and '".eqtv-mon"' in vw
    css = _js("campo.css")
    assert ".eqtv-mon .eqtv-fora{visibility:hidden}" in css and "eqtv-desloc" not in css
    tpl = (RAIZ / "nexus/torres/campo/templates/campo/equipe_tv.html").read_text(encoding="utf-8")
    assert 'class="eqtv-desloc"' not in tpl
