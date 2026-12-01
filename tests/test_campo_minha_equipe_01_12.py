"""Minha equipe, rodada de 01/12/2026: o filtro de usina digitável, o "Fora da programação" das usinas dele e o "Em
verificação" em lista que cabe na coluna.

Levi, 01/12/2026: "Na visão do responsável, na parte de equipes, eu quero um filtro para a usina, com a lista no estilo
grid, e eu também quero que apareça as OS que estão fora da programação. [...] Outro ponto, ali na parte de pendências
mostra uma tabela toda pequena que claramente não cabe no kanban, melhore isso!"

O que estes testes seguram: a usina escolhida vale em tudo da página (o kanban, as horas, as rondas, as pendências, o
Backlog, o Fora da programação e o Em verificação) e a lista de equipes segue completa; a usina que não é dele sai do
filtro com o aviso; o Fora da programação só com as usinas dele (a de outro responsável e a finalizada no Fracttal ficam
fora, a que não liga é contada), sem esperar a Gestão PCM; o painel do PCM igual; e o Em verificação em `me-lista`, sem a
tabela, com o Painel seguindo com a dele.

Fixtures: as da Minha equipe de 30/11 (`pagina`: Ciclano Chefe é o Responsável O&M da Altair e da Brodowski 1; a Coração
1 é do Beltrano Supervisor). Nomes de mentira (repositório público)."""
import copy
import json
from datetime import timedelta
from pathlib import Path

import pytest
from test_campo_minha_equipe_30_11 import (ALTAIR, BRODOWSKI, CICLANO, CORACAO, URL, _html,  # noqa: F401
                                           _tarefa_gestao, pagina)
from test_campo_responsaveis import banco, tela  # noqa: F401  (fixtures)

import nexus.torres.campo as T
from nexus.campo import responsaveis as R
from nexus.pcm import fonte
from nexus.pcm import motivos as M

PESSOA = {"email": "pessoa.teste@exemplo.test", "nome": "Pessoa Teste"}
TECNICO = {"email": "tecnico.teste@exemplo.test", "nome": "Técnico Teste"}
FANTASMA = "Cliente X - Usina Fantasma - XX"
VERIF = "/t/campo/responsaveis/verificacao"


def _bloco(html, ancora):
    """O trecho de um bloco, do id do título até o próximo bloco (o título sozinho também está no menu)."""
    i = html.index(ancora)
    fim = html.find('<section class="me-bloco', i)
    return html[i:fim if fim > 0 else len(html)]


def _lista(html, id_):
    return json.loads(html.split(f'id="{id_}">', 1)[1].split("</script>", 1)[0])


@pytest.fixture
def atrasadas(monkeypatch):
    """Uma OS atrasada em cada usina do Ciclano (a Visão dos testes do Painel não traz nenhuma): numa CÓPIA da leitura,
    para não mexer na que a Visão guarda."""
    real = R.visao_responsaveis

    def com_atrasadas(*a, **k):
        lei = copy.deepcopy(real(*a, **k))
        for u in (lei.dados or {}).get("usinas") or []:
            if u.get("usina") in ("Altair", "Brodowski 1"):
                u["manutencao"] = dict(u.get("manutencao") or {},
                                       todas_atrasadas=[{"os": f"1700{u['usina_id']}", "dias": 40}])
        return lei
    monkeypatch.setattr(R, "visao_responsaveis", com_atrasadas)


@pytest.fixture
def motivos(app, pagina, tmp_path, monkeypatch):
    """O livro dos motivos num arquivo, com: a 19540 da Altair (Aguardando material, a mais antiga), a 19541 da Brodowski
    1 justificada pelo App (Prioridade, hoje), a 19999 da Coração 1 (de outro responsável), a 18950 da Altair finalizada no
    Fracttal e a 19998 de uma usina que o cadastro não liga."""
    cfg = app.config
    M.limpar()
    cfg["NEXUS_PCM_MOTIVOS_ARQUIVO"] = str(tmp_path / "motivos.json")
    g = Path(cfg["NEXUS_PCM_GESTAO_FONTE"])
    d = json.loads(g.read_text(encoding="utf-8"))
    d["tarefas"].append(dict(_tarefa_gestao(18950, ALTAIR, 5), estado="Finalizada", osStatus="Finalizada",
                             tarefa="Troca do disjuntor"))
    g.write_text(json.dumps(d), encoding="utf-8")
    est = M.ler(cfg)
    am, pr = (next(m["id"] for m in M.ativos(est) if m["nome"] == n) for n in ("Aguardando material", "Prioridade"))
    real = M._agora
    monkeypatch.setattr(M, "_agora", lambda: real() - timedelta(days=3))
    M.marcar(cfg, {"os": "19540", "codigo": "THPN-ALT100", "tarefa": "Tarefa 19540", "usina": ALTAIR}, am,
             "falta o disjuntor", PESSOA)
    monkeypatch.setattr(M, "_agora", real)
    M.marcar(cfg, {"os": "19541", "codigo": "THPN-BWK100-TRK7", "tarefa": "Tarefa 19541", "usina": BRODOWSKI}, pr,
             "fui para a parada da outra usina", TECNICO, origem="app")
    M.marcar(cfg, {"os": "19999", "codigo": "THPN-COR100", "tarefa": "Tarefa 19999", "usina": CORACAO}, am, "", PESSOA)
    M.marcar(cfg, {"os": "18950", "codigo": "", "tarefa": "Troca do disjuntor", "usina": ALTAIR}, am, "", PESSOA)
    M.marcar(cfg, {"os": "19998", "codigo": "", "tarefa": "Tarefa 19998", "usina": FANTASMA}, am, "", PESSOA)
    yield
    M.limpar()


# ── 1. o filtro de usina ──────────────────────────────────────────────────────────────────────────────────────────
def test_o_filtro_de_usina_e_digitavel_e_recorta_tudo(pagina, atrasadas, logado):
    html = _html(logado, responsavel=CICLANO)
    form = html.split("data-me-filtros", 1)[1].split("</form>", 1)[0]
    # a lista digitável do Nexus (a regra de ouro: filtro sempre digitável), nunca um <select>
    assert 'id="me-us" name="usina" data-lista="me-usinas" value=""' in form and "<select" not in form
    assert _lista(html, "me-usinas") == ["Todas as usinas", "Altair", "Brodowski 1"]
    assert html.count("data-cartao=") == 4 and "OS 17002" in _bloco(html, 'id="me-b-pendencias"')

    html = _html(logado, responsavel=CICLANO, usina="Altair")
    assert 'id="me-us" name="usina" data-lista="me-usinas" value="Altair"' in html
    # o kanban e as horas: só as da Altair (3 h pausada + 4 h não iniciada)
    assert html.count("data-cartao=") == 2 and 'data-os="19533"' in html and 'data-os="19540"' in html
    kpis = html.split('class="me-kpis"', 1)[1].split('class="me-grade"', 1)[0]
    assert "<b>7,0 h</b>" in kpis and "2 tarefas na semana" in kpis
    # as rondas, as pendências, o Backlog e as que não couberam: só a Altair
    rondas = _bloco(html, 'id="me-b-rondas"')
    assert "Altair" in rondas and "Brodowski" not in rondas
    pend = _bloco(html, 'id="me-b-pendencias"')
    assert "OS 17001" in pend and "OS 17002" not in pend
    backlog = _bloco(html, 'id="me-b-backlog"')
    assert "OS 18877" in backlog
    assert "OS 19600 · Altair" in html.split('<section class="me-nc"', 1)[1].split("</section>", 1)[0]
    # a lista de equipes segue a dele inteira (a Brodowski 1 é a SP Norte 02)
    assert _lista(html, "me-equipes") == ["Todas as equipes", "SP Norte 01", "SP Norte 02"]
    # o Em verificação pede a lista com a usina; o "Abrir no Quadro" segue sem ela (o Quadro não filtra por usina)
    assert 'data-me-verif-url="/t/campo/responsaveis/verificacao?responsavel=Ciclano+Chefe&amp;forma=lista&amp;usina=Altair"' in html
    assert "/t/pcm/quadro?semana=2026-W41&amp;equipe=SP+Norte+01&amp;equipe=SP+Norte+02\"" in html

    # sem acento e sem caixa vale; "Todas as usinas" tira o filtro
    assert _html(logado, responsavel=CICLANO, usina="brodowski 1").count("data-cartao=") == 2
    assert _html(logado, responsavel=CICLANO, usina="Todas as usinas").count("data-cartao=") == 4
    # a usina e a equipe somam: a Altair na SP Norte 02 não tem tarefa
    assert _html(logado, responsavel=CICLANO, usina="Altair", equipe="SP Norte 02").count("data-cartao=") == 0


def test_usina_que_nao_e_dele_sai_do_filtro_com_aviso(pagina, logado):
    for pedida in ("Usina Fantasma", "Coração 1"):              # a 2ª existe, mas é do Beltrano
        html = _html(logado, responsavel=CICLANO, usina=pedida)
        assert html.count("data-cartao=") == 4, pedida
        assert f"A usina {pedida} não é deste responsável: a página mostra todas." in html
        assert 'id="me-us" name="usina" data-lista="me-usinas" value=""' in html
    assert "não é deste responsável" not in _html(logado, responsavel=CICLANO, usina="altair")


# ── 2. o Fora da programação ──────────────────────────────────────────────────────────────────────────────────────
def test_fora_da_programacao_mostra_as_tarefas_das_usinas_dele(motivos, logado):
    html = _html(logado, responsavel=CICLANO)
    fora = _bloco(html, 'id="me-b-fora"')
    assert "ph-calendar-x" in fora and "Fora da programação</h3>" in fora
    assert "OS 19540" in fora and "Tarefa 19540" in fora and "Aguardando material" in fora
    assert "OS 19541" in fora and "Prioridade · do App · Técnico Teste" in fora
    assert "OS 19999" not in fora                                # da Coração 1: de outro responsável
    assert "OS 18950" not in fora                                # finalizada no Fracttal
    assert "1 tarefa sem usina do cadastro" in fora              # a 19998 não liga
    assert fora.index("OS 19540") < fora.index("OS 19541")      # a mais antiga em cima
    assert 'href="/t/pcm/fora-da-programacao"' in fora and "Abrir o Fora da programação" in fora
    assert "data-me-pedir" not in fora and "Pedir a um setor exige o login de pessoa" in fora
    # a equipe e a usina valem nele
    so_eq = _bloco(_html(logado, responsavel=CICLANO, equipe="SP Norte 02"), 'id="me-b-fora"')
    assert "OS 19541" in so_eq and "OS 19540" not in so_eq
    so_us = _bloco(_html(logado, responsavel=CICLANO, usina="Altair"), 'id="me-b-fora"')
    assert "OS 19540" in so_us and "OS 19541" not in so_us


def test_fora_da_programacao_vazio_diz(pagina, logado, app, tmp_path):
    M.limpar()
    app.config["NEXUS_PCM_MOTIVOS_ARQUIVO"] = str(tmp_path / "vazio.json")
    fora = _bloco(_html(logado, responsavel=CICLANO), 'id="me-b-fora"')
    assert "Nenhuma tarefa fora da programação." in fora
    M.limpar()


def test_fora_da_programacao_sem_gestao_avisa_e_nao_espera(motivos, logado, monkeypatch):
    chamadas = []

    def esperou(cfg):
        chamadas.append(1)
        raise RuntimeError("esperou o download da Gestão PCM")
    monkeypatch.setattr(fonte, "ler_gestao", esperou)
    monkeypatch.setattr(fonte, "ler_gestao_sem_esperar", lambda cfg: None)
    html = _html(logado, responsavel=CICLANO)
    assert chamadas == []
    fora = _bloco(html, 'id="me-b-fora"')
    assert "Sem a Gestão PCM agora: pode haver tarefa já finalizada na lista." in fora
    # sem a Gestão não há como saber que a 18950 foi finalizada: ela fica, com o aviso
    assert "OS 19540" in fora and "OS 18950" in fora


def test_fora_da_programacao_que_falha_avisa_no_bloco(motivos, logado, monkeypatch):
    from nexus.pcm import telas as PT

    def quebra(*a, **k):
        raise RuntimeError("banco dos motivos fora")
    monkeypatch.setattr(PT, "linhas_fora", quebra)
    html = _html(logado, responsavel=CICLANO)
    fora = _bloco(html, 'id="me-b-fora"')
    assert "Não consegui ler o Fora da programação (PCM) agora (RuntimeError)" in fora
    assert "Nenhuma tarefa fora da programação." not in fora
    assert html.count("data-cartao=") == 4


def test_o_painel_fora_da_programacao_nao_mudou(motivos, logado):
    """A guarda da extração (`linhas_fora`): o painel do PCM mostra o mesmo (as das outras usinas também, e a que não
    liga; a finalizada sai e é contada). Os testes do PCM (`test_pcm_motivos`, `test_pcm_fora_*`) seguram o resto."""
    html = " ".join(logado.get("/t/pcm/fora-da-programacao").get_data(as_text=True).split())
    for os_ in ("19540", "19541", "19999", "19998"):
        assert f'data-os="{os_}"' in html, os_
    assert 'data-os="18950"' not in html and "1 finalizada no Fracttal saiu daqui" in html


# ── 3. o Em verificação em lista ──────────────────────────────────────────────────────────────────────────────────
def _verif_das(nomes):
    lista = [{"os": str(700 + i), "id_wo": 9700 + i, "usina": n, "espera_d": 8, "espera": "8 d",
              "titulo": f"Título da OS da {n}", "tecnico": "Técnico Teste", "criada_txt": "05/10/2026", "ativos": 2,
              "cliente": "Thopen"} for i, n in enumerate(sorted(nomes))]
    return {"r": {"lista": lista, "fora": {"etiqueta": 1, "cos": 0}}, "pronta": True, "lida": "07/10 09:00",
            "cos": None, "erro_cos": ""}


def test_em_verificacao_em_lista_cabe_na_coluna(pagina, logado, monkeypatch):
    monkeypatch.setattr(T, "_verificacao_das", _verif_das)
    lista = logado.get(VERIF, query_string={"responsavel": CICLANO, "forma": "lista"}).get_data(as_text=True)
    assert 'class="me-lista' in lista and "<table" not in lista
    assert "Título da OS da Altair" in lista and "Título da OS da Brodowski 1" in lista
    assert "Técnico Teste · criada em 05/10" in lista and 'cn-t-alerta' in lista and "sem conclusão" in lista
    assert 'data-pv-wo="9700"' in lista and "data-pv-os" in lista
    assert "data-pv-concluir" not in lista and "data-pv-pdf" not in lista      # Concluir e PDF ficam no Painel
    assert "fila do Fracttal lida às 07/10 09:00" in lista and "Cliente" not in lista
    # recorta pela usina (sem acento e sem caixa)
    so = logado.get(VERIF, query_string={"responsavel": CICLANO, "forma": "lista", "usina": "altair"}).get_data(as_text=True)
    assert "Título da OS da Altair" in so and "Brodowski" not in so
    # sem `forma`, o Painel segue com a tabela e sem recorte de usina
    painel = logado.get(VERIF, query_string={"responsavel": CICLANO, "usina": "Altair"}).get_data(as_text=True)
    assert "<table" in painel and "Título da OS da Brodowski 1" in painel and "data-pv-concluir" in painel
    # o número do Painel (`so=n`) não muda
    assert logado.get(VERIF, query_string={"responsavel": CICLANO, "so": "n"}).get_json()["n"] == 2


# ── 4. só o texto necessário e a coluna de onde a equipe está na linha dos cartões ─────────────────────────────────
LGPD = "Último ponto do Nexus Field; cada abertura fica registrada (LGPD)"


def _tecnicos(monkeypatch):
    from nexus.torres.campo import equipe_tela as ET
    from test_campo_minha_equipe_30_11 import ONDE
    linha = {"pid": 92, "nome": "Técnico Teste", "equipe": "SP Norte 01", "s": {"tom": "ok", "rotulo": "Na usina"},
             "usina_id": 1, "perto": "Altair", "onde": "", "hora": "09:40", "q_ponto": {"tecnico": 92}}
    monkeypatch.setattr(ET, "posicoes_do_responsavel",
                        lambda pid: dict(ONDE, linhas=[linha], resumo=[(1, "na usina", "ok")]))


def test_so_o_texto_necessario_acima_da_semana(pagina, logado):
    """Levi, 01/12/2026: "Esses textos aqui em cima da programação semanal [...] Se a gente já tiver informação, não
    precisa ficar repetindo". O número de tarefas já está em "Programadas": a linha só volta quando a busca ou a usina
    estreitam a semana; o "clique e arraste" é o title da semana."""
    html = _html(logado, responsavel=CICLANO)
    assert "me-conta" not in html and "arraste para outro dia</p>" not in html
    assert 'title="Clique na tarefa para ver e reprogramar, ou arraste para outro dia"' in html
    assert '<b class="gc-num">1</b> de 4 tarefas com a busca "19540"' in _html(logado, responsavel=CICLANO, q="19540")
    assert '<b class="gc-num">2</b> de 4 tarefas na Altair' in _html(logado, responsavel=CICLANO, usina="Altair")
    # o aviso que falta (a linha sem usina do cadastro) fica, mais curto
    assert "1 tarefa da semana sem usina do cadastro: ligue em" in html


def test_so_o_texto_necessario_na_coluna_de_onde_a_equipe_esta(pagina, logado, monkeypatch):
    """Levi, 01/12/2026: "os textos ali debaixo de onde a equipe está. Eu quero que tenha só o que é necessário mesmo".
    A contagem por situação sai (a lista já diz); a frase de baixo do título vira o title do cabeçalho; a hora vai ao canto
    do cabeçalho; o Mapa de equipe e a LGPD viram ícones. O aviso da LGPD não some: fica no rótulo do ícone."""
    _tecnicos(monkeypatch)
    html = _html(logado, responsavel=CICLANO)
    lado = html.split('<aside class="me-lado"', 1)[1].split("</aside>", 1)[0]
    cab = lado.split("</header>", 1)[0]
    assert "1 na usina" not in lado and "me-onde-resumo" not in lado
    assert '<span class="mudo">atualiza sozinha' not in lado and "abrir no Mapa de equipe</a>" not in lado
    assert "Cada abertura fica registrada (LGPD).</p>" not in lado
    assert 'title="Atualiza sozinha a cada 2 min; clique num técnico para marcar na semana as OS do lugar dele"' in cab
    assert "atualizado às 09:42" in cab and 'aria-label="Abrir no Mapa de equipe"' in cab
    assert f'role="img" tabindex="0" title="{LGPD}" aria-label="{LGPD}"' in cab
    # o pedaço relido a cada 2 min leva a hora para o cabeçalho, e nada do texto solto
    parte = logado.get(URL + "/onde", query_string={"responsavel": CICLANO}).get_data(as_text=True)
    assert 'data-me-onde-hora="09:42"' in parte and "Técnico Teste" in parte
    assert "Atualizado às" not in parte and "1 na usina" not in parte and "abrir no Mapa" not in parte


def test_a_coluna_de_onde_a_equipe_esta_comeca_na_linha_da_semana(pagina, logado):
    """O alinhamento (Levi, 01/12/2026: "Não está na mesma linha dos cards"): os avisos da semana ficam numa faixa só da
    esquerda, fora da linha da semana, e a coluna é irmã da semana na grade (não mais dentro de uma coluna com os
    blocos). A prova pela geometria foi no Edge sem janela (relatório de 01/12/2026)."""
    html = _html(logado, responsavel=CICLANO, q="19540")
    grade = html.split('<div class="me-grade">', 1)[1]
    ordem = [grade.index(x) for x in ('<div class="me-topo">', '<section class="me-kanban"', '<div class="me-blocos">',
                                      '<aside class="me-lado"')]
    assert ordem == sorted(ordem) and "me-esq" not in html
    assert grade.index("me-conta") < grade.index('<section class="me-kanban"')     # a linha da busca, acima da semana
    css = (Path(__file__).resolve().parents[1] / "nexus" / "static" / "campo.css").read_text(encoding="utf-8")
    assert '"kanban lado"' in css and ".me-pagina .q-col-cab{height:var(--me-cab-h)" in css
    assert ".me-lado-cab{height:var(--me-cab-h)" in css



def _fora_zerado(monkeypatch):
    from nexus.torres.campo import minha_equipe_tela as MET
    monkeypatch.setattr(MET, "_FORA", {"chave": None, "linhas": [], "lendo": False, "erro": ""})
    return MET


def test_fora_da_programacao_conta_por_tras_e_nao_no_pedido(motivos, logado, app, monkeypatch):
    """Medido no ar em 01/12/2026: a página ia de 0,6 s a 23 s com a conta no pedido. Fora dos testes, a conta vai para a
    thread (`_disparar`) e o pedido só lê a cópia do livro (`M.copia`): sem conta pronta, o bloco diz "lendo"; a conta
    pronta aparece na abertura seguinte."""
    from nexus.pcm import motivos as M
    from nexus.pcm import telas as PT
    MET = _fora_zerado(monkeypatch)
    est = M.ler(app.config)
    monkeypatch.setattr(M, "copia", lambda cfg: est)
    no_pedido, fila = [], []
    real = PT.linhas_fora

    def contada(*a, **k):
        no_pedido.append(1)
        return real(*a, **k)
    monkeypatch.setattr(PT, "linhas_fora", contada)
    monkeypatch.setattr(MET, "_disparar", lambda alvo, *args: fila.append((alvo, args)))
    # no servidor a cópia da Gestão PCM é o MESMO objeto enquanto vale; o arquivo do teste se relê a cada pedido
    with app.app_context():
        g = PT._gestao_tarefas(app.config, esperar=False)
    monkeypatch.setattr(PT, "_gestao_tarefas", lambda cfg, esperar=True: g)
    app.config["TESTING"] = False
    try:
        html = _html(logado, responsavel=CICLANO)
        fora = _bloco(html, 'id="me-b-fora"')
        assert "Lendo o Fora da programação" in fora and no_pedido == [] and len(fila) == 1
        _html(logado, responsavel=CICLANO)
        assert len(fila) == 1                      # uma conta por vez: a 2ª abertura não dispara outra
        alvo, args = fila[0]
        alvo(*args)                                # a thread roda
        assert no_pedido == [1] and MET._FORA["lendo"] is False
        fora = _bloco(_html(logado, responsavel=CICLANO), 'id="me-b-fora"')
        assert "OS 19540" in fora and "Lendo o Fora" not in fora and len(fila) == 1
    finally:
        app.config["TESTING"] = True


def test_fora_da_programacao_sem_o_livro_ainda_diz_lendo(motivos, logado, app, monkeypatch):
    from nexus.pcm import motivos as M
    MET = _fora_zerado(monkeypatch)
    monkeypatch.setattr(M, "copia", lambda cfg: None)
    monkeypatch.setattr(MET, "_disparar", lambda *a: (_ for _ in ()).throw(AssertionError("não devia contar")))
    app.config["TESTING"] = False
    try:
        fora = _bloco(_html(logado, responsavel=CICLANO), 'id="me-b-fora"')
    finally:
        app.config["TESTING"] = True
    assert "Lendo o Fora da programação" in fora and "Nenhuma tarefa fora" not in fora


def test_fora_da_programacao_conta_que_falhou_sem_nenhuma_boa_avisa(motivos, logado, app, monkeypatch):
    from nexus.pcm import motivos as M
    from nexus.pcm import telas as PT
    MET = _fora_zerado(monkeypatch)
    est = M.ler(app.config)
    monkeypatch.setattr(M, "copia", lambda cfg: est)
    monkeypatch.setattr(PT, "linhas_fora", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("livro torto")))
    monkeypatch.setattr(MET, "_disparar", lambda alvo, *args: alvo(*args))
    app.config["TESTING"] = False
    try:
        fora = _bloco(_html(logado, responsavel=CICLANO), 'id="me-b-fora"')
    finally:
        app.config["TESTING"] = True
    assert "Não consegui ler o Fora da programação (PCM) agora (RuntimeError)" in fora
    assert MET._FORA["lendo"] is False
