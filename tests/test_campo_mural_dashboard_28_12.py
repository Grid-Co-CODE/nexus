"""A visão Dashboard do Mural de rondas, as abas e o botão KPIs (Levi, 28/12/2026: "eu quero duas visões do mural. Mural
visão dashboard e visão Kanban"; "O padrão seria abrir no mural"; "mostre o que está pendente por cliente"). A conta
(nexus/campo/mural_rondas.py), a rota e o HTML. Mesmo banco falso do Mural; nomes fictícios (o repositório é público)."""
import html as HTML
import json
import re
from datetime import date

import pytest
from test_campo_mural_rondas_28_12 import (BELTRANO, CICLANO, _c, _csv, abrir, mural)  # noqa: F401  (fixtures)
from test_campo_visao import banco  # noqa: F401  (fixture)

from nexus.campo import mural_rondas as MU
from nexus.campo import responsaveis, visao

DIA = date(2026, 12, 28)


def _leitura(s, v, sensores=(), data="2026-12-20"):
    return {"sujidade": s, "vegetacao": v, "sensores_sujos": list(sensores), "data": data}


# ── o índice: a régua do painel que o Levi mandou ─────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("dias, s, v, sensores, vale", [
    (0, 1, 1, 0, 0), (12, 5, 5, 0, 73), (28, 3, 3, 0, 70), (6, 5, 5, 0, 64), (17, 3, 3, 0, 53), (25, 2, 2, 0, 51),
    (999, None, None, 0, 45), (30, None, None, 0, 45), (40, 5, 5, 2, 100), (0, 1, 1, 1, 3), (0, 1, 1, 3, 5)])
def test_o_indice_de_prioridade(dias, s, v, sensores, vale):
    assert MU.indice(dias, s, v, sensores) == vale


def test_onde_atacar_primeiro_junta_o_atraso_a_sujidade_e_a_vegetacao():
    cob = [_c(1, 6), _c(2, 20), _c(3, 999), _c(4, 0)]
    m = MU.montar(cob, hoje=DIA, leituras={1: _leitura(5, 5), 2: _leitura(2, 1), 4: _leitura(1, 1)})
    # a usina em dia, mas suja e com mato, vem na frente da atrasada; a em dia e limpa fica no fim
    assert [(x["usina_id"], x["indice"]) for x in m["prioridade"]] == [(1, 64), (3, 45), (2, 37), (4, 0)]
    assert [x["usina_id"] for x in m["lista"]] == [3, 2]                                   # o Kanban segue só com as pendentes
    assert (m["prioridade"][1]["sujidade"], m["prioridade"][1]["leitura"]) == (None, None)
    json.dumps(m)


def test_a_matriz_cruza_sujidade_e_vegetacao_e_conta_as_sem_leitura():
    cob = [_c(1, 1), _c(2, 9), _c(3, 9), _c(4, 9)]
    leituras = {1: _leitura(4, 2), 2: _leitura(4, 2), 3: _leitura(1, None)}
    z = MU.montar(cob, hoje=DIA, leituras=leituras)["matriz"]
    assert [x["vegetacao"] for x in z["linhas"]] == [5, 4, 3, 2, 1]                        # o pior em cima
    assert z["linhas"][3]["casas"] == [0, 0, 0, 2, 0] and (z["com"], z["sem"], z["maior"]) == (2, 2, 2)


def test_escolher_uma_casa_da_matriz_recorta_a_tela_e_nao_a_matriz():
    cob = [_c(1, 9), _c(2, 9), _c(3, 9)]
    leituras = {1: _leitura(4, 2), 2: _leitura(4, 3), 3: _leitura(1, 1)}
    m = MU.montar(cob, hoje=DIA, leituras=leituras, sujidade=4, vegetacao=2)
    assert [x["usina_id"] for x in m["prioridade"]] == [1] == [x["usina_id"] for x in m["lista"]]
    assert (m["total"], m["colunas"][0]["n"], m["matriz"]["com"]) == (1, 1, 3)


def test_o_pendente_de_cada_cliente_nao_some_quando_um_e_escolhido():
    cob = [_c(1, 9), _c(2, 40), _c(3, 1), _c(4, 999, cliente="Outro"), _c(5, 0, cliente="Em Dia")]
    m = MU.montar(cob, hoje=DIA)
    assert [(c["nome"], c["n"], c["carteira"]) for c in m["clientes"]] == [("Thopen", 2, 3), ("Outro", 1, 1)]
    m = MU.montar(cob, hoje=DIA, cliente="Outro")
    assert [(c["nome"], c["n"]) for c in m["clientes"]] == [("Thopen", 2), ("Outro", 1)]
    assert (m["cobradas"], m["total"], [x["usina_id"] for x in m["lista"]]) == (1, 1, [4])
    # o escolhido fica à vista mesmo sem nada pendente: sem ele, não haveria onde clicar para tirar
    assert [(c["nome"], c["n"]) for c in MU.montar(cob, hoje=DIA, cliente="Em Dia")["clientes"]][-1] == ("Em Dia", 0)
    assert [(c["nome"], c["n"]) for c in MU.montar(cob, hoje=DIA, faixa="30")["clientes"]] == [("Thopen", 1)]


def test_sem_ronda_nos_ultimos_30_dias_por_supervisor_de_contrato():
    cob = [_c(1, 29), _c(2, 30), _c(3, 999), _c(4, 50, gestor=CICLANO), _c(5, 60, gestor=visao.SEM_GESTOR), _c(6, 0)]
    g = MU.montar(cob, "campo", hoje=DIA)["sem_30"]                                         # por contrato, seja qual for o `por`
    assert [(x["nome"], x["n"], x["carteira"], [u["usina_id"] for u in x["usinas"]]) for x in g] == [
        (BELTRANO, 2, 4, [3, 2]), (CICLANO, 1, 1, [4]), ("Sem supervisor de contrato", 1, 1, [5])]


# ── a rota ────────────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def limpeza(monkeypatch):
    """A última leitura de cada usina, sem ler checklist nem Fracttal. Por fora de `responsaveis.limpeza`, que é a conta da
    Visão do responsável: as duas telas dizem o mesmo nível."""
    lidas = {1: _leitura(4, 2), 2: _leitura(5, 5, ["IPOA"])}
    monkeypatch.setattr(responsaveis, "limpeza", lambda: (lidas, {"com_leitura": len(lidas)}))
    return lidas


def test_a_tela_abre_no_mural_na_visao_dashboard(limpeza, abrir):  # noqa: F811
    html = abrir("")
    abas = re.search(r'<nav class="[^"]*" id="abas".*?</nav>', html, re.S).group(0)
    assert re.findall(r">(Mural|Rondas|Trackers) <b>", abas) == ["Mural", "Rondas", "Trackers"]
    assert re.search(r'aria-current="page"[^>]*>Mural <b>', abas) and "rm-painel" in html and "rm-quadro" not in html
    assert "Onde atacar primeiro" in html and "Sem ronda nos últimos 30 dias" in html


# ── os KPIs: em dia, nunca tiveram e atrasadas (Levi, 28/12/2026) ─────────────────────────────────────────────────────
def _numeros(html):
    """{rótulo: número} da faixa dos KPIs, na ordem da tela."""
    faixa = re.search(r'id="rd-kpis".*?</nav>', html, re.S).group(0)
    return {r: int(n) for r, n in re.findall(r'kb-kpi-rot">([^<]*)</span>\s*<span class="kb-kpi-linha"><b[^>]*>(\d+)', faixa)}


def test_em_dia_nunca_e_atrasadas_somam_as_usinas_do_filtro():
    """Levi: "filtrei aqui as 16 [...] nos KPIs aparece 7 sem ronda, 4 de 14 a 29 dias e 3 de 7 a 13. Qual é o sentido
    disso?". As 9 em dia não apareciam em número nenhum."""
    cob = [_c(i, 2) for i in range(1, 10)] + [_c(i, 8) for i in (10, 11, 12)] + [_c(i, 20) for i in (13, 14, 15, 16)]
    leituras = {i: _leitura(1, 1) for i in range(1, 17)}
    fora = [_c(17, 40), _c(18, 999), _c(19, 0)]
    m = MU.montar(cob + fora, hoje=DIA, leituras=leituras, sujidade=1, vegetacao=1)
    assert (m["cobradas"], m["em_dia"], m["faixas"]["nunca"], m["atrasadas"]) == (16, 9, 0, 7)
    assert m["faixas"] == {"7": 3, "14": 4, "30": 0, "nunca": 0} and m["atrasadas"] == 3 + 4 + 0
    m = MU.montar(cob + fora, hoje=DIA, leituras=leituras)
    assert (m["cobradas"], m["em_dia"], m["faixas"]["nunca"], m["atrasadas"]) == (19, 10, 1, 8)
    assert m["em_dia"] + m["faixas"]["nunca"] + m["atrasadas"] == m["cobradas"]


@pytest.mark.parametrize("faixa, ids", [("dia", [2, 1]), ("nunca", [6]), ("atr", [5, 4, 3]), ("7", [3]), ("14", [4]),
                                        ("30", [5])])
def test_cada_numero_abre_as_usinas_que_ele_conta(faixa, ids):
    cob = [_c(1, 0), _c(2, 6), _c(3, 7), _c(4, 14), _c(5, 30), _c(6, 999)]
    m = MU.montar(cob, hoje=DIA, faixa=faixa)
    n = {"dia": m["em_dia"], "atr": m["atrasadas"], **m["faixas"]}[faixa]
    assert m["faixa"] == faixa and n == len(ids)
    assert [x["usina_id"] for x in m["lista"]] == ids and sorted(x["usina_id"] for x in m["prioridade"]) == sorted(ids)
    assert m["clientes"][0]["n"] == n and sum(c["n"] for c in m["colunas"]) == n
    assert (m["em_dia"], m["atrasadas"], m["total"]) == (2, 3, 4)                          # os números não mudam com o clique
    assert bool(m["colunas"][0]["cobranca"]) == (faixa != "dia")                          # em dia não se cobra


def test_a_cobranca_das_atrasadas_diz_que_e_das_atrasadas():
    t = MU.montar([_c(1, 8), _c(2, 999)], hoje=DIA, faixa="atr")["colunas"][0]["cobranca"]
    assert "Usinas com a ronda atrasada, de 7 dias ou mais: 1 (de 2 com ronda cobrada)" in t and "Usina 02" not in t


def test_os_kpis_do_mural_na_ordem_crescente_e_batendo_com_o_filtro(limpeza, abrir):  # noqa: F811
    n = _numeros(abrir(""))
    assert list(n) == ["Em dia", "Nunca tiveram ronda", "Atrasadas", "7 a 13 dias", "14 a 29 dias", "30 dias ou mais"]
    assert list(n.values()) == [1, 1, 3, 1, 1, 1] and "de 5 usinas" in abrir("")
    n = _numeros(abrir("?cliente=Outro+Cliente"))
    assert list(n.values()) == [0, 1, 0, 0, 0, 0]
    html = abrir("?faixa=atr")
    assert len(re.findall(r"<tr data-busca=", html)) == 3
    ativo = re.search(r'<a class="kb-kpi[^>]*aria-current="page"[^>]*>', html).group(0)
    assert "faixa=" not in ativo                                                           # o clique de novo tira
    opcoes = re.search(r'<select [^>]*name="faixa".*?</select>', html, re.S).group(0)
    assert re.findall(r'<option value="([^"]*)"', opcoes) == ["", "dia", "nunca", "atr", "7", "14", "30"]


def test_o_kanban_das_em_dia_nao_oferece_cobranca(limpeza, abrir):  # noqa: F811
    html = abrir("?ver=quadro&faixa=dia")
    assert "Em Dia" in html and "data-rm-copiar" not in html and "2 dias" in html
    assert "Nenhuma usina sem ronda" not in html


@pytest.mark.parametrize("q, aba", [("", "mural"), ("cliente=Thopen", "mural"), ("aba=registros", "registros"),
                                    ("cob=atrasadas", "registros"), ("dia=hoje", "registros"), ("pend=sem_os", "registros"),
                                    ("ind=qualidade", "registros"), ("aba=sem", "registros"), ("aba=sujidade", "registros"),
                                    ("aba=trackers", "trackers"), ("ver=lista", "mural")])
def test_os_enderecos_guardados_abrem_a_aba_deles(limpeza, mural, logado, monkeypatch, q, aba):  # noqa: F811
    """O link com filtro de ronda feita (o de antes de o Mural ser o padrão) segue abrindo as Rondas."""
    from nexus.torres import campo
    pego = {}
    monkeypatch.setattr(campo, "render_template", lambda nome, **k: (pego.update(k), "ok")[-1])
    assert logado.get("/t/campo/rondas?" + q).status_code == 200 and pego["aba"] == aba


def test_os_kpis_nascem_escondidos_com_o_botao_ao_lado_de_baixar_planilha(limpeza, abrir):  # noqa: F811
    for q in ("", "?aba=registros", "?aba=trackers", "?ver=quadro"):
        html = abrir(q)
        acoes = html.split('class="rd-acoes"')[1].split("</div>")[0]
        assert acoes.index("KPIs") < acoes.index("Baixar planilha") < acoes.index("Ronda avulsa"), q
        assert 'aria-expanded="false" aria-controls="rd-kpis"' in acoes and re.search(r'id="rd-kpis"[^>]*>\s*<nav class="kb-kpis', html), q


def test_os_clientes_ficam_na_barra_e_filtram(limpeza, abrir):  # noqa: F811
    html = abrir("")
    faixa = re.search(r'<nav class="rm-clientes".*?</nav>', html, re.S).group(0)
    assert re.findall(r">([^<>]+) <b>(\d+)</b>", faixa) == [("Thopen", "3"), ("Outro Cliente", "1")]
    assert 'cliente=Outro+Cliente"' in faixa
    escolhido = re.search(r'<nav class="rm-clientes".*?</nav>', abrir("?cliente=Outro+Cliente"), re.S).group(0)
    marcado = re.search(r'<a [^>]*aria-current="true"[^>]*>Outro Cliente', escolhido).group(0)
    assert "cliente=" not in marcado                                                        # o clique de novo tira
    # o painel dos Filtros segue com a lista de clientes de verdade, sem a etiqueta que só repetiria o aceso
    assert re.search(r'<select [^>]*name="cliente"[^>]*data-fo-sem-etiqueta>', html) and "&lt;select" not in html
    rondas = abrir("?aba=registros")
    assert "rm-clientes" not in rondas and "data-fo-sem-etiqueta" not in rondas


def test_a_casa_da_matriz_e_um_filtro(limpeza, abrir):  # noqa: F811
    html = abrir("")
    casa = HTML.unescape(re.search(r'<a class="rm-casa[^"]*"[^>]*href="([^"]*sujidade=4[^"]*)"', html).group(1))
    assert "vegetacao=2" in casa
    html = abrir("?sujidade=4&vegetacao=2")
    assert re.findall(r'<td class="rd-us c1"><a [^>]*>([^<]*)</a>', html) == ["Altair"]
    assert 'aria-current="true"' in re.search(r'<table class="rm-mat".*?</table>', html, re.S).group(0)
    # a casa vazia não é link
    assert len(re.findall(r'<a class="rm-casa', html)) == 2


def test_o_nivel_escolhido_vai_escrito_na_cobranca(limpeza, abrir):  # noqa: F811
    html = abrir("?ver=quadro&sujidade=4")
    texto = HTML.unescape(re.search(r'data-rm-copiar="([^"]*)"', html).group(1))
    assert "Recorte: sujidade nível 4" in texto and "- Altair" in texto and "Brodowski" not in texto


def test_o_dashboard_mostra_o_atraso_e_os_niveis_da_usina(limpeza, abrir):  # noqa: F811
    linhas = re.findall(r"<tr data-busca=.*?</tr>", abrir(""), re.S)
    assert len(linhas) == 5                                                                 # as 5 cobradas, em dia inclusive
    bro = linhas[0]
    assert ">Brodowski 1</a>" in bro and "8 dias" in bro and bro.count("cn-nivel--5") == 2
    assert CICLANO in bro and re.search(r'data-ordem="70"', bro)


def test_sem_a_leitura_de_limpeza_a_tela_diz_que_o_indice_e_so_do_atraso(mural, abrir, monkeypatch):  # noqa: F811
    def cai():
        raise visao.SemBanco("sem banco")
    monkeypatch.setattr(responsaveis, "limpeza", cai)
    html = abrir("")
    assert "o índice conta só o atraso" in html and "Onde atacar primeiro" in html
    assert "o índice conta só o atraso" not in abrir("?ver=quadro")


def test_as_outras_abas_nao_pagam_a_conta_da_limpeza(mural, abrir, monkeypatch):  # noqa: F811
    monkeypatch.setattr(responsaveis, "limpeza", lambda: pytest.fail("só o Mural lê"))
    abrir("?aba=registros")
    abrir("?aba=trackers")


def test_a_planilha_do_dashboard_e_a_lista_da_tela(limpeza, mural, logado):  # noqa: F811
    nome, linhas = _csv(logado)
    assert "onde-atacar-primeiro.csv" in nome and [x["Usina"] for x in linhas][:2] == ["Brodowski 1", "Altair"]
    assert (linhas[0]["Índice"], linhas[0]["Sujidade"], linhas[0]["Vegetação"], len(linhas)) == ("70", "5", "5", 5)


def test_o_voltar_da_pagina_da_usina_leva_a_aba_de_onde_se_veio(mural, logado):  # noqa: F811
    def volta(ref):
        html = logado.get("/t/campo/rondas/usina/1", headers={"Referer": "http://localhost" + ref}).get_data(as_text=True)
        a = re.search(r'<p class="cn-voltar"><a class="cn-link" href="([^"]*)">([^<]*)</a>', html)
        return HTML.unescape(a.group(1)), a.group(2)
    assert volta("/t/campo/rondas") == ("/t/campo/rondas?aba=mural", "Voltar para o Mural")
    assert volta("/t/campo/rondas?ver=quadro&por=contrato&sujidade=4") == (
        "/t/campo/rondas?aba=mural&ver=quadro&por=contrato&sujidade=4", "Voltar para o Mural")
    assert volta("/t/campo/rondas?aba=registros&dia=hoje") == ("/t/campo/rondas?aba=registros", "Voltar para Rondas")
    assert volta("/t/campo/rondas?cob=sem") == ("/t/campo/rondas?aba=registros", "Voltar para Rondas")
