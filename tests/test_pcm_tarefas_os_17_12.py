"""Tarefas e OS (17/12/2026, Levi): o dia e a hora numa coluna só, com o dia da semana no passar do mouse; o atraso em
três níveis ("de 1 a 3 -> atrasado, 4 e 6 -> atrasado alarmante, de 7 em diante -> crítico"); o filtro do responsável e o
das etiquetas; os filtros no modelo A do Histórico de OS (o painel suspenso, toda lista digitável), o mesmo do Quadro.

A semana do fixture é a W40 de 2026 (28/09 a 02/10). O relógio fica parado (`quadro.hoje`), para o atraso não mudar
sozinho com o tempo (a regra do CLAUDE.md da raiz)."""
import json
from datetime import date

import pytest

from nexus.pcm import quadro as Q
from nexus.pcm import semana as S
from nexus.pcm import tarefas_tela as T
from tests.test_pcm_semana import banco

ETQ_GARANTIA = json.dumps([{"description": "Garantia"}])
ETQ_DUAS = json.dumps([{"description": "Garantia"}, {"description": "Cliente pediu"}])


def _sem():
    s = S.achar(banco(), "2026-W40")
    for r in s["rows"]:
        if r["os_id"] == "15021":
            r["etiquetas"], r["responsavel"] = ETQ_DUAS, "Supervisor B"
        if r["os_id"] == "15031":
            r["etiquetas"] = ETQ_GARANTIA
    return s


def _linhas(hoje):
    s = _sem()
    return {r["os_id"]: r for r in T.linhas(s, hoje)}


# ── o atraso ─────────────────────────────────────────────────────────────────────────────────────────────────
def test_niveis_do_atraso():
    assert [T.nivel(d) for d in (0, 1, 3, 4, 6, 7, 30)] == [
        "", "Atrasada", "Atrasada", "Atrasada alarmante", "Atrasada alarmante", "Crítica", "Crítica"]


def test_a_data_vem_da_semana_e_o_dia_da_semana_vai_no_title():
    r = _linhas(date(2026, 9, 28))["15023"]                 # terça da W40
    assert r["_data"] == date(2026, 9, 29) and r["_dm"] == "29/09" and r["_dia_semana"] == "Terça-feira"


def test_situacao_pelo_atraso_em_dias_corridos():
    L = _linhas(date(2026, 10, 5))                           # a segunda seguinte
    assert L["15020"]["_sit"] == "Finalizada"                # feita não atrasa
    assert L["15021"]["_sit"] == "Crítica" and L["15021"]["_atraso"] == 7         # seg 28/09
    assert L["15023"]["_sit"] == "Atrasada alarmante" and L["15023"]["_atraso"] == 6   # ter 29/09
    assert L["15033"]["_sit"] == "Atrasada alarmante" and L["15033"]["_atraso"] == 4   # qui 01/10
    L = _linhas(date(2026, 10, 1))                           # a quinta da própria semana
    assert L["15033"]["_sit"] == "Não iniciada" and L["15033"]["_atraso"] == 0          # hoje não é atraso
    assert L["15032"]["_sit"] == "Atrasada" and L["15032"]["_atraso"] == 1             # pausada desde ontem
    assert L["15022"]["_sit"] == "Atrasada" and L["15022"]["_atraso"] == 2             # em progresso, da terça
    L = _linhas(date(2026, 9, 28))
    assert L["15022"]["_sit"] == "Em andamento" and L["15021"]["_sit"] == "Não iniciada"


# ── os filtros ───────────────────────────────────────────────────────────────────────────────────────────────
def test_filtra_por_varios_valores_responsavel_e_etiqueta():
    L = T.linhas(_sem(), date(2026, 10, 5))
    so = lambda f: sorted(r["os_id"] for r in T.filtrar(L, f))
    assert so({"resp": "Supervisor B"}) == ["15021"]
    assert so({"etiqueta": "Garantia"}) == ["15021", "15031"]
    assert so({"etiqueta": "Cliente pediu"}) == ["15021"]
    assert so({"situacao": "Crítica|Atrasada alarmante"}) == ["15021", "15022", "15023", "15032", "15033"]
    assert so({"situacao": "Crítica"}) == ["15021"]
    assert so({"dia": "qua"}) == ["15031", "15032"]
    assert so({"q": "tucano", "situacao": "Finalizada"}) == ["15031"]


def test_painel_conta_a_cascata_e_a_etiqueta_e_lista():
    L = T.linhas(_sem(), date(2026, 10, 5))
    p = T.painel(L, {})
    assert p["campos"] == ["equipe", "resp", "dia", "situacao", "rol", "tipo", "etiqueta"]
    assert p["valores"]["situacao"] == ["Finalizada", "Atrasada alarmante", "Crítica"]   # a ordem fixa, não a alfabética
    assert T.painel(T.linhas(_sem(), date(2026, 9, 28)), {})["valores"]["situacao"] == [
        "Não iniciada", "Em andamento", "Finalizada"]
    assert p["valores"]["dia"] == ["seg", "ter", "qua", "qui"]
    k = p["campos"].index("etiqueta")
    ets = [l[k] for l in p["linhas"]]
    assert sorted(map(len, ets)) == [0, 0, 0, 0, 0, 1, 2]   # cada linha leva a LISTA das etiquetas dela
    contas = T.contas(L, {"equipe": "BA Sul 01"})
    assert contas["etiqueta"] == {"Garantia": 1}             # só as da equipe escolhida
    assert contas["equipe"] == {"SP Leste 02": 4, "BA Sul 01": 3}   # o campo não filtra a si mesmo


# ── a tela ───────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def fonte(app, tmp_path, monkeypatch):
    dados = banco()
    for r in dados["semanas"][0]["rows"]:
        if r["os_id"] == "15031":
            r["etiquetas"] = ETQ_GARANTIA
    arq = tmp_path / "banco_dados.json"
    arq.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    app.config["NEXUS_PCM_FONTE"] = str(arq)
    monkeypatch.setattr(Q, "hoje", lambda: date(2026, 10, 5))
    return arq


def test_tela_tem_o_painel_de_filtros_e_o_atraso(logado, fonte):
    html = logado.get("/t/pcm/tarefas?situacao=Cr%C3%ADtica").get_data(as_text=True)
    corpo = html.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    assert "15021" in corpo and "15023" not in corpo and "15020" not in corpo
    assert "data-q-barra" in html and 'id="qf_dados"' in html and "pcm-quadro-filtros.js" in html
    for rot in ("Equipe", "Responsável", "Dia", "Situação", "Tipo", "Etiquetas"):
        assert f">{rot}</span>" in html
    assert 'class="qf-chip"' in html and "Crítica" in html          # o filtro aplicado vira etiqueta com o ×
    assert 'tt-cor--critica' in corpo and 'title="Crítica · há 7 dias"' in corpo   # a cor à esquerda, o texto no mouse
    assert "pcm-sit" not in corpo
    assert 'id="f-equipe"' not in html                               # os selects de antes saíram


def test_tela_dia_e_hora_sem_o_dia_da_semana_a_vista(logado, fonte):
    html = logado.get("/t/pcm/tarefas?equipe=SP+Leste+02").get_data(as_text=True)
    corpo = html.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    assert 'title="Segunda-feira"' in corpo and ">28/09<" in corpo
    assert ">Segunda" not in corpo and ">Terça" not in corpo
    assert "15031" not in corpo


def test_tela_varios_valores_e_etiqueta(logado, fonte):
    html = logado.get("/t/pcm/tarefas?etiqueta=Garantia").get_data(as_text=True)
    corpo = html.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    assert "15031" in corpo and "15020" not in corpo
    html = logado.get("/t/pcm/tarefas?dia=seg&dia=qua").get_data(as_text=True)
    corpo = html.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    assert all(x in corpo for x in ("15020", "15021", "15031", "15032"))
    assert "15023" not in corpo


# ── o painel na página, no node (o DOM de mentira do Histórico; o mesmo arnês do Quadro) ─────────────────────────────
def _no_node(html, cenario):
    from tests.test_pcm_quadro_filtros_painel import _rodar
    return _rodar(html, cenario, pagina="/t/pcm/tarefas?semana=2026-W40")


def test_no_node_a_etiqueta_em_lista_conta_e_filtra_a_cascata(logado, fonte):
    html = logado.get("/t/pcm/tarefas?semana=2026-W40").get_data(as_text=True)
    r = _no_node(html, """(pag) => {
      const s = {};
      s.etq = opcoes("etiqueta"); s.sit = opcoes("situacao");
      pag.clicar("#qf_botao");
      caixa("etiqueta", "Garantia").click();
      s.depois = {sit: opcoes("situacao"), equipe: opcoes("equipe")};
      caixa("dia", "seg").click();
      s.resumo = resumo("dia");
      pag.clicar("#qf_aplicar");
      s.dia = campo("dia"); s.etiqueta = campo("etiqueta");
      return s;
    }""")
    assert r["etq"] == [["Garantia", "1"]]
    assert r["sit"] == [["Finalizada", "2"], ["Atrasada alarmante", "4"], ["Crítica", "1"]]
    assert r["depois"]["sit"] == [["Finalizada", "1"]] and r["depois"]["equipe"] == [["BA Sul 01", "1"]]
    assert r["resumo"] == "Segunda · 28/09"                     # o nome do dia, não o "seg" do valor
    assert r["dia"] == ["seg"] and r["etiqueta"] == ["Garantia"]


def test_no_node_a_tarefa_com_duas_etiquetas_conta_nas_duas(app, logado, fonte):
    dados = json.loads(fonte.read_text(encoding="utf-8"))
    for r in dados["semanas"][0]["rows"]:
        if r["os_id"] == "15021":
            r["etiquetas"] = ETQ_DUAS
    fonte.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    html = logado.get("/t/pcm/tarefas?semana=2026-W40").get_data(as_text=True)
    r = _no_node(html, """(pag) => { pag.clicar("#qf_botao"); caixa("etiqueta", "Cliente pediu").click();
                                     return {etq: opcoes("etiqueta"), sit: opcoes("situacao")}; }""")
    assert r["etq"] == [["Cliente pediu", "1"], ["Garantia", "2"]]  # o campo não filtra a si mesmo
    assert r["sit"] == [["Crítica", "1"]]


# ── a página refeita (18/12/2026, Levi: "refaz essa página aí") ───────────────────────────────────────────────────────
def test_usina_so_com_o_nome():
    assert T.usina_nome("Axis - Petrolina 3 - PE") == "Petrolina 3"
    assert T.usina_nome("Thopen - Santana do Ipanema 1 - AL") == "Santana do Ipanema 1"
    assert T.usina_nome("3C - Tupi Paulista I e 2 - SP") == "Tupi Paulista I e 2"
    assert T.usina_nome("Usina Teste") == "Usina Teste" and T.usina_nome("") == ""


def test_tela_refeita(logado, fonte):
    html = logado.get("/t/pcm/tarefas?semana=2026-W40").get_data(as_text=True)
    assert 'class="pcm-fonte"' not in html                            # o "lê a programação" foi para o "!"
    assert "banco_dados.json" in html.split('class="gc-explica"', 1)[1].split("</details>", 1)[0]
    barra = html.split('id="qf_barra"', 1)[1].split('id="qf_painel"', 1)[0]
    assert 'class="pcm-conta' in barra                                 # a contagem na mesma linha dos filtros
    corpo = html.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    assert '<span class="tt-data">28/09</span><span class="tt-hora gc-dado">' in corpo   # a data em cima, a hora embaixo
    assert "<th>Situação</th>" not in html and "tt-cor--" in corpo


def test_coluna_rolagem(app, logado, fonte):
    """Levi, 18/12/2026: "a coluna de rolagem é quantas vezes aquela tarefa entrou na programação de novo ... isso daí a
    gente já tem no quadro da semana". O mesmo número do cartão do Quadro (`Nº vezes programada`, "3ª sem")."""
    dados = json.loads(fonte.read_text(encoding="utf-8"))
    for r in dados["semanas"][0]["rows"]:
        if r["os_id"] == "15021":
            r["vezes"], r["rolagem"] = 4, "W37, W38, W39, W40"
    fonte.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    html = logado.get("/t/pcm/tarefas?semana=2026-W40").get_data(as_text=True)
    assert "<th>Rolagem</th>" in html
    corpo = html.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    linha = next(l for l in corpo.split("<tr>") if "15021" in l)
    assert 'class="tt-rol q-mal"' in linha and "4ª sem" in linha and 'title="W37, W38, W39, W40"' in linha
    outra = next(l for l in corpo.split("<tr>") if "15020" in l)
    assert "1ª sem" in outra and "q-mal" not in outra


# ── Rolagem no filtro e os KPIs (18/12/2026, Levi: "incluir esses status de rolagem aí nos filtros"; "em cima desses botões
#    de semana poderia ter uns KPIs mostrando quais são severos, críticos") ───────────────────────────────────────────────
def _com_rolagem(fonte):
    dados = json.loads(fonte.read_text(encoding="utf-8"))
    for r in dados["semanas"][0]["rows"]:
        r["vezes"] = {"15021": 4, "15023": 2, "15033": 12}.get(r["os_id"], 1)
    fonte.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")


def test_filtro_de_rolagem(app, logado, fonte):
    _com_rolagem(fonte)
    html = logado.get("/t/pcm/tarefas?semana=2026-W40&rol=4&rol=12").get_data(as_text=True)
    corpo = html.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    assert "15021" in corpo and "15033" in corpo and "15023" not in corpo and "15020" not in corpo
    painel = html.split('data-nome="rol"', 1)[1].split("</details>", 1)[0]
    assert painel.index(">2ª semana<") < painel.index(">4ª semana<") < painel.index(">12ª semana<")   # ordem numérica
    assert ">Rolagem</span>" in html


def test_kpis_da_semana(app, logado, fonte):
    _com_rolagem(fonte)                                         # hoje é 05/10: 1 crítica (15021), 4 alarmantes
    html = logado.get("/t/pcm/tarefas?semana=2026-W40").get_data(as_text=True)
    k = html.split('class="tt-kpis"', 1)[1].split("</section>", 1)[0]
    for rot in ("Finalizadas", "Atrasadas", "Alarmantes", "Críticas", "Rolando 3+ semanas"):
        assert rot in k
    assert 'href="?semana=2026-W40&amp;situacao=Cr%C3%ADtica"' in k                    # o número leva ao filtro
    assert 'href="?semana=2026-W40&amp;rol=4&amp;rol=12"' in k
    num = lambda rot: k.split(rot, 1)[1].split('class="tt-kpi-n', 1)[1].split(">", 1)[1].split("<", 1)[0]
    assert (num("Críticas"), num("Alarmantes"), num("Rolando 3+ semanas")) == ("1", "4", "2")
    # com a equipe escolhida, os KPIs contam só a equipe e o link guarda o filtro dela
    k = logado.get("/t/pcm/tarefas?semana=2026-W40&equipe=SP+Leste+02").get_data(as_text=True)
    k = k.split('class="tt-kpis"', 1)[1].split("</section>", 1)[0]
    assert 'href="?semana=2026-W40&amp;equipe=SP+Leste+02&amp;rol=4"' in k
    assert html.index('class="tt-kpis"') < html.index('class="pcm-semanas"')           # em cima dos botões de semana


def test_filtra_sem_recarregar(logado, fonte):
    """Levi, 18/12/2026: "quando eu clico no KPI ou no filtro, ele atualiza a página. Eu quero que ele só filtre". A página
    marca o topo e o miolo que o pcm-tarefas-vivo.js troca, o formulário avisa em vez de mandar (data-q-vivo), e os
    scripts ficam fora do miolo (carregados uma vez)."""
    html = logado.get("/t/pcm/tarefas?semana=2026-W40").get_data(as_text=True)
    assert 'id="tt-topo"' in html and 'id="tt-corpo"' in html and "data-q-vivo" in html
    corpo = html.split('id="tt-corpo"', 1)[1]
    assert html.count("pcm-tarefas-vivo.js") == 1 and html.count("pcm-quadro-filtros.js") == 1
    miolo = corpo.split("pcm-quadro-filtros.js", 1)[0]
    assert 'class="tt-kpis"' not in miolo and 'id="qf_dados"' in miolo and "<tbody>" in miolo
    assert html.index('class="tt-kpis"') < html.index('id="tt-corpo"')       # os KPIs estão no topo trocado
