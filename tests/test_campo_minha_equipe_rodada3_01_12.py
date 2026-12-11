"""Minha equipe, rodada 3 (01/12/2026): só o necessário, as rondas em cada técnico, Tarefas atrasadas no lugar das
Pendências e o Fora da programação em tabela com o "Voltar para a programação".

Levi, 01/12/2026: "Essa visão de equipe é voltada para campo, voltada para tempo real. [...] OS pausadas mantém, últimas
rondas vai ficar ali junto dos técnicos. Em verificação vai sumir. Pendências, você compara com o backlog e vê o que
realmente é necessário o supervisor está vendo. E fora da programação virou uma tabela abaixo."

O que estes testes seguram:
- a fileira de horas e a linha `cn-sub` saíram; o texto delas foi para o "!" ao lado do título;
- as tarefas sem usina do cadastro (Base → Ligações) saíram da página como texto solto e chegam ao administrador no sino;
- o bloco Últimas rondas saiu: cada técnico (também o que não usa o Nexus Field) leva o indicador das rondas das usinas
  DELE (a atribuição do PCM no Nexus; sem ela, as usinas da equipe dele), e a ordem é pela falta de ronda dentro do mesmo
  estado de posição;
- o Em verificação saiu inteiro (o pedaço, a lista da rota e o JS);
- as Tarefas atrasadas pela régua da Visão do gestor, sem as OS do Backlog, sem as pausadas e sem as canceladas;
- o Fora da programação numa tabela abaixo dos blocos, com o "Voltar para a programação" só para quem `pode_marcar()`,
  que tira o motivo pela mesma conta do PCM e volta à Minha equipe; quem não pode leva 403.

Fixtures: as da Minha equipe (`pagina`: Ciclano Chefe é o Responsável O&M da Altair e da Brodowski 1; a Coração 1 é do
Beltrano Supervisor). Nomes de mentira (repositório público)."""
import copy
import json
from datetime import date, timedelta
from pathlib import Path

import pytest
from test_campo_minha_equipe_01_12 import motivos  # noqa: F401  (fixture)
from test_campo_minha_equipe_30_11 import (ALTAIR, BRODOWSKI, CICLANO, CORACAO, ONDE, URL, _html,  # noqa: F401
                                           _tarefa_gestao, _visivel, pagina)
from test_campo_responsaveis import _responsavel, banco, tela  # noqa: F401  (fixtures)
from test_pcm_publicar import _no_setor, _pessoa

from nexus.cadastro import setor_ids as SID
from nexus.campo import minha_equipe as ME
from nexus.campo import responsaveis as R
from nexus.pcm import fonte
from nexus.pcm import motivos as M
from nexus.torres.campo import equipe_tela as ET
from nexus.torres.campo import minha_equipe_tela as MET

VOLTAR = URL + "/fora/voltar"
RAIZ = Path(__file__).resolve().parents[1]
CONFIRMA = "A tarefa volta para a programação na próxima geração."


@pytest.fixture(autouse=True)
def _copia_limpa(monkeypatch):
    """A cópia curta das tarefas sem usina do cadastro (o aviso do administrador) é uma por processo."""
    monkeypatch.setattr(MET, "_SEM_USINA", {"n": 0, "semana": "", "dia": None, "hora": ""}, raising=False)


def _bloco(html, ancora):
    i = html.index(ancora)
    fim = html.find('<section class="me-bloco', i)
    return html[i:fim if fim > 0 else len(html)]


def _cab(html):
    return html.split('<div class="cn-cab">', 1)[1].split("</div></div>", 1)[0]


def _sino(html):
    if '<details class="sino-topo sino-dem">' not in html:
        return ""
    return html.split('<details class="sino-topo sino-dem">', 1)[1].split("</details>", 1)[0]


def _conteudo(html):
    """A página sem o topo (o sino do topo é do base.html, não da Minha equipe)."""
    return html.split("data-me ", 1)[1]


# ── 1. menos texto ─────────────────────────────────────────────────────────────────────────────────────────────────
def test_sem_a_fileira_de_horas_e_sem_a_linha_de_baixo_do_titulo(pagina, logado):
    html = _html(logado, responsavel=CICLANO)
    assert 'class="me-kpis"' not in html and "pn-kpi" not in _conteudo(html)
    assert 'class="cn-sub"' not in html
    assert ".me-kpis" not in (RAIZ / "nexus" / "static" / "campo.css").read_text(encoding="utf-8")


def test_o_ponto_de_exclamacao_ao_lado_do_titulo(pagina, logado):
    """Levi, 01/12/2026: "poderia estar facilmente como uma exclamação ao lado da palavra equipes, que nem a gente já
    adota esse sistema de disclaimer". O "!" do Nexus (`_explica.html`): um <details>, com rótulo e teclado."""
    cab = _cab(_html(logado, responsavel=CICLANO))
    assert 'class="gc-titulo-explica"' in cab and '<details class="gc-explica">' in cab
    assert 'aria-label="Sobre esta página"' in cab
    caixa = cab.split('class="gc-explica-caixa"', 1)[1]
    assert CICLANO in caixa and "2 equipes" in caixa and "Semana 41" in caixa and "05/10 a 09/10" in caixa
    # a linha das tarefas sem usina do cadastro, com o link para Base → Ligações
    assert "1 tarefa da semana sem usina do cadastro" in caixa and 'href="/t/base/ligacoes"' in caixa


def test_ligacoes_saem_da_pagina_e_viram_aviso_do_administrador(pagina, logado):
    """Levi, 01/12/2026: "Isso aí tem que chegar de notificação para mim. Não tem que estar na parte de equipe." A
    contagem é a da semana (a do recorte), guardada numa cópia curta pela Minha equipe: nenhuma conta nova no sino."""
    html = _html(logado, responsavel=CICLANO)
    assert "me-sem-usina" not in html
    # na página, só dentro do "!"
    fora_do_ponto = _conteudo(html).replace(_cab(html), "")
    assert "sem usina do cadastro: ligue" not in fora_do_ponto
    # o sino do administrador, em outra página
    sino = _sino(logado.get("/t/campo/responsaveis", query_string={"responsavel": CICLANO}).get_data(as_text=True))
    assert "1 tarefa da semana sem usina do cadastro" in sino and 'href="/t/base/ligacoes"' in sino
    assert "Semana 41" in sino


def test_o_aviso_das_ligacoes_e_so_do_administrador(pagina, logado, cliente):
    _html(logado, responsavel=CICLANO)                         # a cópia curta: 1 tarefa
    _responsavel(cliente)
    html = cliente.get("/t/campo/responsaveis", query_string={"responsavel": CICLANO}).get_data(as_text=True)
    assert "sem usina do cadastro" not in _sino(html)
    # a semana pedida (não a da programação que vale) não troca a cópia
    MET._SEM_USINA.update(n=0)
    _html(logado, responsavel=CICLANO, semana="2026-W41")
    assert MET._SEM_USINA["n"] == 0


# ── 2. as rondas em cada técnico ─────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def rondas(monkeypatch):
    """As rondas de cada usina (numa CÓPIA da leitura da Visão): a Altair sem ronda há 12 dias, a Brodowski 1 em dia e a
    Coração 1 (de outro responsável) nunca."""
    real = R.visao_responsaveis
    por_nome = {"Altair": {"tipo": "sem_ronda", "dias": 12, "ultima": "2026-11-19", "tecnico": "Técnico Teste"},
                "Brodowski 1": {"tipo": "em_dia", "dias": 2, "ultima": "2026-11-29", "tecnico": ""},
                "Coração 1": {"tipo": "nunca", "dias": 999}}

    def com_rondas(*a, **k):
        lei = copy.deepcopy(real(*a, **k))
        for u in (lei.dados or {}).get("usinas") or []:
            if u.get("usina") in por_nome:
                u["ronda"] = dict(por_nome[u["usina"]])
        return lei
    monkeypatch.setattr(R, "visao_responsaveis", com_rondas)


def _linha(pid, nome, chave="na_usina", rotulo="Na usina", tom="ok"):
    return {"pid": pid, "nome": nome, "equipe": "SP Norte 01", "s": {"tom": tom, "rotulo": rotulo, "chave": chave},
            "usina_id": None, "perto": "", "onde": "", "hora": "09:40", "q_ponto": {"tecnico": pid}}


@pytest.fixture
def tecnicos(app, tmp_path, monkeypatch):
    """Dois técnicos com o Nexus Field na usina (o Alfa, atribuído à Brodowski 1; o Beta, à Altair e à Coração 1) e uma
    técnica da equipe que não usa o Field (sem atribuição: as usinas da equipe dela)."""
    from nexus.pcm import atribuicoes as A
    linhas = [_linha(92, "Técnico Alfa"), _linha(94, "Técnico Beta")]
    sem_field = [{"pid": 93, "nome": "Técnica Gama", "equipe": "SP Norte 01"}]
    monkeypatch.setattr(ET, "posicoes_do_responsavel",
                        lambda pid: dict(ONDE, linhas=copy.deepcopy(linhas), sem_field=list(sem_field)))
    arq = tmp_path / "atribuicoes.json"

    def dec(uid, pid):
        return {"decidida_em": "2026-11-01T10:00:00Z", "data_id": 20261101, "usina_id": uid, "usina_fracttal": "x",
                "pessoa_id": pid, "pessoa_hmac": "", "papel": "executa", "na_usina": "sim", "de_data_id": "",
                "ate_data_id": "", "origem": "tela", "decidida_por_hmac": "", "dados_cifrados": "", "assinatura": ""}
    arq.write_text(json.dumps({A.ABA: [dec(2, 92), dec(1, 94), dec(3, 94)]}), encoding="utf-8")
    app.config["NEXUS_PCM_ATRIBUICOES_ARQUIVO"] = str(arq)
    A.limpar()
    yield
    A.limpar()


def _lado(html):
    return html.split('<aside class="me-lado"', 1)[1].split("</aside>", 1)[0]


def _tec(lado, nome):
    i = lado.index(nome)
    ini = lado.rfind("<li ", 0, i)
    return lado[ini:lado.find("</li>\n", i)]


def test_sem_o_bloco_ultimas_rondas_e_com_o_indicador_por_tecnico(pagina, rondas, tecnicos, logado):
    html = _html(logado, responsavel=CICLANO)
    assert 'id="me-b-rondas"' not in html and "Últimas rondas" not in html
    lado = _lado(html)
    alfa, beta, gama = (_tec(lado, n) for n in ("Técnico Alfa", "Técnico Beta", "Técnica Gama"))
    # pela atribuição do PCM: o Alfa só a Brodowski 1 (em dia); o Beta a Altair e a Coração 1 (as duas sem ronda)
    assert "me-tec-rondas--ok" in alfa and "rondas em dia" in alfa
    assert "me-tec-rondas--critico" in beta and "2 usinas sem ronda" in beta    # com a unidade (rodada 4)
    assert 'href="/t/campo/rondas/usina/1"' in beta and 'href="/t/campo/rondas/usina/3"' in beta
    # a técnica sem o Nexus Field aparece, sem posição e sem percurso, com as usinas da equipe (e diz isso)
    assert "sem Nexus Field" in gama and "percurso" not in gama and "me-tec--sem-field" in gama
    assert "1 usina sem ronda" in gama and "sem atribuição no Nexus: as usinas da equipe SP Norte 01" in gama
    # a ordem: dentro do mesmo estado (na usina), quem tem mais usina sem ronda primeiro; sem o Field, no fim
    assert lado.index("Técnico Beta") < lado.index("Técnico Alfa") < lado.index("Técnica Gama")
    # o pedaço relido a cada 2 min traz o mesmo indicador
    parte = logado.get(URL + "/onde", query_string={"responsavel": CICLANO}).get_data(as_text=True)
    assert "2 usinas sem ronda" in parte and "Técnica Gama" in parte and "rondas em dia" in parte


def test_o_indicador_abre_com_o_teclado_e_nao_marca_o_tecnico(pagina, rondas, tecnicos, logado):
    """O indicador é um <details>: abre com o teclado e mostra a lista das usinas com a última ronda; o clique nele não
    é o clique que marca as OS do técnico na semana (minha-equipe.js)."""
    beta = _tec(_lado(_html(logado, responsavel=CICLANO)), "Técnico Beta")
    assert '<details class="me-tec-rondas' in beta and "<summary" in beta
    assert "última em 19/11" in beta and "nunca teve ronda pelo App" in beta
    js = (RAIZ / "nexus" / "static" / "minha-equipe.js").read_text(encoding="utf-8")
    assert "closest('.me-tec-rondas')" in js


# ── 3. Tarefas atrasadas no lugar das Pendências; sem o Em verificação ───────────────────────────────────────────────
def _hoje():
    return date.today()


def _t(os_, usina, prog_dias, **kw):
    """Uma tarefa da Gestão PCM programada há `prog_dias` (negativo = no futuro), criada no mesmo dia."""
    d = (_hoje() - timedelta(days=prog_dias)).isoformat()
    return dict(_tarefa_gestao(os_, usina, 0), criacao=d, dataProg=d, estado="Não iniciada", tarefa=f"Tarefa {os_}", **kw)


@pytest.fixture
def gestao_com_atrasadas(app, pagina):
    g = Path(app.config["NEXUS_PCM_GESTAO_FONTE"])
    d = json.loads(g.read_text(encoding="utf-8"))
    d["tarefas"] += [
        _t(19010, ALTAIR, 5),                                       # atrasada há 5 dias
        _t(19017, ALTAIR, 2),                                       # atrasada há 2 dias
        dict(_t(19011, ALTAIR, 1), estado="Em progresso"),          # em progresso e o dia já passou: atrasada
        dict(_t(19012, ALTAIR, 3), estado="Pausada"),               # pausada: fica no bloco das OS pausadas
        dict(_t(19013, ALTAIR, 3), osStatus="Cancelada"),           # cancelada: sai
        dict(_t(19014, ALTAIR, 3), estado="Finalizada"),            # executada
        _t(19015, ALTAIR, -1),                                      # programada para amanhã
        dict(_t(18877, ALTAIR, 4), criacao=(_hoje() - timedelta(days=40)).isoformat()),   # a OS está no Backlog
        _t(19016, CORACAO, 3)]                                      # de outro responsável
    g.write_text(json.dumps(d), encoding="utf-8")


def test_tarefas_atrasadas_pela_regua_do_gestor_sem_backlog_e_sem_pausadas(gestao_com_atrasadas, logado):
    html = _html(logado, responsavel=CICLANO)
    assert 'id="me-b-pendencias"' not in html and "Pendências</h3>" not in html
    bl = _bloco(html, 'id="me-b-atrasadas"')
    assert "Tarefas atrasadas</h3>" in bl
    assert all(f"OS {o}" in bl for o in ("19010", "19017", "19011"))
    for o in ("19012", "19013", "19014", "19015", "18877", "19016"):
        assert f"OS {o}" not in bl, o
    # a mais atrasada em cima, com "programada em dd/mm" e os dias à direita
    assert bl.index("OS 19010") < bl.index("OS 19017") < bl.index("OS 19011")
    assert "Tarefa 19010" in bl and f"programada em {(_hoje() - timedelta(days=5)):%d/%m}" in bl and "5 d</span>" in bl
    # a regra no title do cabeçalho de cada bloco
    assert '<header title="Programada antes de hoje e não executada' in html
    assert '<header title="OS em processo aberta há mais de 25 dias' in html
    assert "OS 18877" in _bloco(html, 'id="me-b-backlog"')


def test_tarefas_atrasadas_com_a_busca_e_a_equipe(gestao_com_atrasadas, logado):
    # desde 11/12/2026 a página leva todas e esconde o que não passa (`hidden`): o que conta é o que está à vista
    bl = _bloco(_visivel(_html(logado, responsavel=CICLANO, q="19017")), 'id="me-b-atrasadas"')
    assert "OS 19017" in bl and "OS 19010" not in bl
    # a Altair é da SP Norte 01: com a SP Norte 02, nenhuma
    bl = _bloco(_visivel(_html(logado, responsavel=CICLANO, equipe="SP Norte 02")), 'id="me-b-atrasadas"')
    assert "OS 19010" not in bl and "Nenhuma tarefa atrasada." in bl


def test_tarefas_atrasadas_sem_a_copia_da_gestao_diz_que_esta_lendo(pagina, logado, monkeypatch):
    monkeypatch.setattr(fonte, "ler_gestao_sem_esperar", lambda cfg: None)
    bl = _bloco(_html(logado, responsavel=CICLANO), 'id="me-b-atrasadas"')
    assert "Lendo a Gestão PCM" in bl and "Nenhuma tarefa atrasada" not in bl


def test_sem_em_verificacao(pagina, logado):
    html = _html(logado, responsavel=CICLANO)
    assert "data-me-verif" not in html and "Em verificação</b>" not in html and "forma=lista" not in html
    assert not (RAIZ / "nexus" / "torres" / "campo" / "templates" / "campo" / "_minha_equipe_verif.html").exists()
    js = (RAIZ / "nexus" / "static" / "minha-equipe.js").read_text(encoding="utf-8")
    assert "data-me-verif" not in js
    # a rota do Painel segue com a tabela dela; o `forma=lista` não existe mais
    painel = logado.get("/t/campo/responsaveis/verificacao",
                        query_string={"responsavel": CICLANO, "forma": "lista"}).get_data(as_text=True)
    assert "<table" in painel and 'class="me-lista' not in painel


def test_tarefas_atrasadas_conta_pura():
    hoje = date(2026, 12, 1)

    def t(os_, usina, dias, **kw):
        d = (hoje - timedelta(days=dias)).isoformat()
        return dict({"os": os_, "usina": usina, "dataProg": d, "estado": "Não iniciada", "osStatus": "Em processo",
                     "tarefa": f"T{os_}", "cluster": "E1"}, **kw)
    tarefas = [t("1", "F1", 3), t("2", "F1", 9), dict(t("3", "F1", 4), estado="Pausada"),
               dict(t("4", "F1", 4), estado="Cancelada"), t("5", "F1", 0), t("6", "F9", 5), t("7", "F1", 8)]
    itens = ME.atrasadas_da_gestao(tarefas, hoje)
    assert sorted(x["os"] for x in itens) == ["1", "2", "6", "7"]
    usinas = [{"usina_id": 1, "usina": "Um"}]
    r = ME.tarefas_atrasadas(itens, usinas, {"F1": 1, "F9": 9}.get, fora_os={"7"})
    assert [(x["os"], x["dias"], x["usina"]) for x in r] == [("2", 9, "Um"), ("1", 3, "Um")]
    assert r[0]["programada"] == "22/11"
    assert [x["os"] for x in ME.tarefas_atrasadas(itens, usinas, {"F1": 1}.get, set(), q="t1")] == ["1"]


def test_rondas_do_tecnico_conta_pura():
    def u(i, tipo, dias):
        return {"usina_id": i, "usina": f"U{i}", "ronda": {"tipo": tipo, "dias": dias}}
    r = ME.rondas_do_tecnico([u(1, "nunca", 999), u(2, "sem_ronda", 9), u(3, "longa_pendente", 3), u(4, "x", 1)])
    assert (r["sem_ronda"], r["longa"], r["tom"], r["texto"]) == (2, 1, "critico", "2 usinas sem ronda · 1 com a longa pendente")
    assert ME.rondas_do_tecnico([u(4, "x", 1)])["texto"] == "rondas em dia"
    assert ME.rondas_do_tecnico([u(3, "longa_pendente", 3)])["tom"] == "alerta"
    assert ME.rondas_do_tecnico([])["tom"] == "neutro"


# ── 4. o Fora da programação em tabela, com o Voltar para a programação ──────────────────────────────────────────────
def _fora(html):
    return html.split('<section class="me-fora"', 1)[1].split("</section>", 1)[0]


def _item(fora, os_):
    linha = fora.split(f'data-folio="{os_}"', 1)[1].split("</tr>", 1)[0]
    return linha.split('name="item" value="', 1)[1].split('"', 1)[0]


def test_fora_da_programacao_em_tabela_abaixo_dos_blocos(motivos, logado):
    html = _html(logado, responsavel=CICLANO)
    assert 'id="me-b-fora"' not in html.split('<section class="me-fora"', 1)[0]
    # fora da grade dos blocos e da coluna: a largura toda, abaixo deles
    assert html.index('<section class="me-fora"') > html.index('<aside class="me-lado"')
    fora = _fora(html)
    assert "<table" in fora and all(f">{c}</th>" in fora for c in ("OS", "Usina", "Tarefa", "Motivo", "Desde"))
    assert "OS 19540" in fora and "Tarefa 19540" in fora and "Aguardando material" in fora
    assert "Prioridade · do App · Técnico Teste" in fora
    assert "OS 19999" not in fora and "OS 18950" not in fora
    # o administrador pode: o botão, com a confirmação e a rota da Minha equipe
    assert "Voltar para a programação" in fora and CONFIRMA in fora
    assert f'action="{VOLTAR}"' in fora and 'name="responsavel" value="Ciclano Chefe"' in fora
    css = (RAIZ / "nexus" / "static" / "campo.css").read_text(encoding="utf-8")
    assert ".me-fora-tab{" in css and "table-layout:fixed" in css


def test_o_botao_so_para_quem_pode_marcar(motivos, app, monkeypatch):
    c = _pessoa(app)
    _no_setor(monkeypatch, SID.PERFORMANCE)
    fora = _fora(_html(c, responsavel=CICLANO))
    assert "OS 19540" in fora and "Voltar para a programação" not in fora and VOLTAR not in fora
    _no_setor(monkeypatch, SID.RESPONSAVEL_UFV)
    assert "Voltar para a programação" in _fora(_html(c, responsavel=CICLANO))


def test_voltar_para_a_programacao_tira_o_motivo_e_volta_para_a_minha_equipe(motivos, logado, app):
    fora = _fora(_html(logado, responsavel=CICLANO))
    item = _item(fora, "19540")
    # o formulário da página inteira (a sem JavaScript, `_html`) leva o `v_inteira` e volta para ela (11/12/2026)
    r = logado.post(VOLTAR, data={"item": item, "responsavel": CICLANO, "v_equipe": "SP Norte 01", "v_q": "x" * 200,
                                  "v_inteira": "1"})
    assert r.status_code == 303
    loc = r.headers["Location"]
    assert loc.startswith("/t/campo/responsaveis/equipe?responsavel=Ciclano+Chefe") and "equipe=SP+Norte+01" in loc
    assert loc.endswith("&inteira=1")
    assert ("q=" + "x" * 80 + "&") in loc + "&" and "x" * 81 not in loc
    assert item not in M.vigentes(app.config, M.ler(app.config, forcar=True))
    html = logado.get(loc.replace("&q=" + "x" * 80, "")).get_data(as_text=True)
    assert "Motivo tirado da OS 19540." in html
    assert "OS 19540" not in _fora(html)
    # a do App também se tira, como no PCM
    item_app = _item(_fora(html), "19541")
    assert logado.post(VOLTAR, data={"item": item_app, "responsavel": CICLANO}).status_code == 303
    assert "OS 19541" not in _fora(_html(logado, responsavel=CICLANO))


def test_voltar_que_nao_acha_a_tarefa_volta_com_o_erro(motivos, logado):
    r = logado.post(VOLTAR, data={"item": "_nada", "responsavel": CICLANO})
    assert r.status_code == 303
    assert "A tarefa não foi achada: atualize a página." in logado.get(r.headers["Location"]).get_data(as_text=True)


def test_quem_nao_pode_leva_403(motivos, app, logado, monkeypatch):
    item = _item(_fora(_html(logado, responsavel=CICLANO)), "19540")
    c = _pessoa(app)
    _no_setor(monkeypatch, SID.PERFORMANCE)
    assert c.post(VOLTAR, data={"item": item, "responsavel": CICLANO}).status_code == 403
    # o pedido de outro site não tira, nem para quem pode
    assert logado.post(VOLTAR, data={"item": item, "responsavel": CICLANO},
                       headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert item in M.vigentes(app.config, M.ler(app.config, forcar=True))
    # o Responsável UFV (o supervisor) pode, como no PCM
    _no_setor(monkeypatch, SID.RESPONSAVEL_UFV)
    assert c.post(VOLTAR, data={"item": item, "responsavel": CICLANO}).status_code == 303
    assert item not in M.vigentes(app.config, M.ler(app.config, forcar=True))


def test_o_tirar_do_painel_do_pcm_segue_igual(motivos, logado, app):
    """A guarda da extração (`pcm.telas.tirar_motivo`, chamada pelas duas rotas): o "Retornar à programação" do painel
    do PCM tira o motivo e diz o mesmo."""
    est = M.ler(app.config, forcar=True)
    item = next(k for k, m in M.vigentes(app.config, est).items() if m["os"] == "19540")
    r = logado.post("/t/pcm/fora-da-programacao/marcar", data={"item": item, "tirar": "1", "v_motivo": "x"})
    assert r.status_code == 303 and r.headers["Location"] == "/t/pcm/fora-da-programacao?motivo=x"
    assert "Motivo tirado da OS 19540." in logado.get("/t/pcm/fora-da-programacao").get_data(as_text=True)
    assert item not in M.vigentes(app.config, M.ler(app.config, forcar=True))


def test_a_copia_do_fora_reflete_o_voltar_na_abertura_seguinte(motivos, logado, app, monkeypatch):
    """No servidor a conta do Fora roda por trás (`_FORA`): a abertura logo depois do "Voltar" não pode servir a conta de
    antes com a tarefa ainda lá. O item sai da cópia na hora; a decisão nova muda a chave e a conta se refaz por trás."""
    from nexus.pcm import telas as PT
    monkeypatch.setattr(MET, "_FORA", {"chave": None, "linhas": [], "lendo": False, "erro": ""})
    monkeypatch.setattr(M, "copia", lambda cfg: M.ler(cfg))
    with app.app_context():
        g = PT._gestao_tarefas(app.config, esperar=False)
    monkeypatch.setattr(PT, "_gestao_tarefas", lambda cfg, esperar=True: g)
    fila = []
    monkeypatch.setattr(MET, "_disparar", lambda alvo, *args: fila.append((alvo, args)))
    app.config["TESTING"] = False
    try:
        _html(logado, responsavel=CICLANO)
        alvo, args = fila.pop()
        alvo(*args)                                         # a 1ª conta, pronta
        item = _item(_fora(_html(logado, responsavel=CICLANO)), "19540")
        assert logado.post(VOLTAR, data={"item": item, "responsavel": CICLANO}).status_code == 303
        fora = _fora(_html(logado, responsavel=CICLANO))
        assert "OS 19540" not in fora and "OS 19541" in fora
        assert len(fila) == 1                                # a chave mudou: a conta nova foi pedida
    finally:
        app.config["TESTING"] = True


def test_tarefas_atrasadas_com_a_gestao_que_nao_abre_avisa(pagina, logado, monkeypatch):
    """A Gestão PCM que não abre é o aviso do bloco (como no Backlog), nunca "Nenhuma tarefa atrasada"."""
    monkeypatch.setattr(fonte, "ler_gestao_sem_esperar", lambda cfg: fonte.Leitura(dados=None, fonte="memória", erro="fora do ar"))
    bl = _bloco(_html(logado, responsavel=CICLANO), 'id="me-b-atrasadas"')
    assert "Não consegui ler as tarefas atrasadas (Gestão PCM) agora (RuntimeError)" in bl
    assert "Nenhuma tarefa atrasada" not in bl and "Lendo a Gestão PCM" not in bl
