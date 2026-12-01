"""A página da Visão do gestor (Usinas 360°, 30/11/2026; rota `/t/campo/gestor`, `gestor_tela.gestor`, template
`campo/gestor.html`). Levi: "se inspire na visão dos responsáveis para criar essa visão!". O que estes testes seguram:

- os quadros do desenho aprovado: o raio-x (com as colunas Sujidade e Vegetação e os valores centralizados, menos a
  Usina), os chamados em aberto (Aberto há | Atualizado), as OS por semana (o gráfico do servidor) e os contratos;
  os três números do alto SEM o número de chamados;
- o filtro padrão: sem `gestor=` abre nas usinas do gestor do login (pelo número da pessoa); `gestor=Todos` mostra a
  carteira inteira; o administrador sem usina abre em Todos;
- gestor sem usina e filtro que não acha nada não quebram;
- a Gestão PCM sem cópia na memória diz "carregando" (a página nunca espera o download);
- cada fonte no try dela: a que falha vira o aviso do quadro dela e o resto da página sai;
- os filtros são digitáveis (lista-sugestoes.js, `data-lista`), nunca um <select>.

Todas as fontes são dubladas (nada de rede, nada de Fracttal, nada de plataforma no pedido da página). Usinas, clientes,
equipes e pessoas INVENTADOS (o repositório é público)."""
import re
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from nexus.contratos import edicao as E
from nexus.torres.campo import gestor_tela as GT

URL = "/t/campo/gestor"
BRT = timezone(timedelta(hours=-3))
AGORA = datetime(2026, 12, 2, 10, 0, tzinfo=BRT)          # quarta, semana 2026-W49 (30/11 a 06/12)
GESTORA = {"pode": True, "aviso": "", "pessoa_id": 77, "nome": "Gestora Teste"}
SEM_USINA = {"pode": True, "aviso": "", "pessoa_id": 99, "nome": "Gestor Sem Usina"}
ADMIN = {"pode": True, "aviso": "", "pessoa_id": None, "nome": "Admin"}
USINAS = {"Usina Alfa": 1, "Usina Beta": 2, "Usina Gama": 3}


def _linha(uid, usina, cliente, equipe, gestor, pr, prev, os_ab=0, atras=0, tipos=(), suj=None, veg=None, chamados=()):
    """Uma linha da Visão do responsável, só com o que a página lê."""
    return {"usina_id": uid, "usina": usina, "cidade": "Cidade Teste", "uf": "SP", "cliente": cliente, "equipe": equipe,
            "responsavel": "Responsável Teste", "gestor": gestor, "meta": {"pr": pr, "pr_meta": prev},
            "manutencao": {"os_abertas": os_ab, "atrasadas_os": atras, "tipos_abertos": list(tipos)},
            "limpeza": {"sujidade": suj, "vegetacao": veg},
            "chamados": {"abertos": len(chamados), "lista": list(chamados)}}


def _chamado(os_, ativo, dias, status=""):
    return {"os": os_, "ativo": ativo, "status": status, "situacao": "aberto", "dias": dias}


# a Alfa tem os dois alertas (PR baixo, só preventiva aberta, 6 atrasadas); a Beta está acima do previsto; a Gama é de
# outro gestor e tem uma corretiva aberta (PR baixo, mas mapeado). A gestora aparece na Visão numa grafia diferente da
# ficha ("Gestora T. Teste" x "Gestora Teste"): o padrão tem de achar as usinas dela pelo NÚMERO da pessoa
GRAFIA = "Gestora T. Teste"
LINHAS = [
    _linha(1, "Usina Alfa", "Cliente Um", "Equipe 01", GRAFIA, 72.4, 80.1, os_ab=8, atras=6,
           tipos=("preventiva",), suj=4, veg=2, chamados=[_chamado(51001, "Tracker 3", 26)]),
    _linha(2, "Usina Beta", "Cliente Dois", "Equipe 02", GRAFIA, 82.3, 81.0, os_ab=1, suj=1, veg=None),
    _linha(3, "Usina Gama", "Cliente Três", "Equipe 03", "Outro Gestor", 75.5, 79.2, os_ab=3, atras=1,
           tipos=("corretiva",), suj=2, veg=1, chamados=[_chamado(51002, "Quadro geral", 4, "Aguardando peça")]),
]
POR_ID = {1: {"nome": "Usina Alfa", "gestor_contrato_id": 77}, 2: {"nome": "Usina Beta", "gestor_contrato_id": 77},
          3: {"nome": "Usina Gama", "gestor_contrato_id": 55}}


def _tarefa(os_, usina, prog, tarefa="Limpeza dos módulos", criacao="2026-11-20", final="", estado="Não iniciada"):
    return {"os": os_, "tarefa": tarefa, "tipo": "MPM", "usina": usina, "cluster": "C", "cliente": "Cliente Teste",
            "criacao": criacao, "dataProg": prog, "dataFinal": final, "estado": estado, "osStatus": "Em processo"}


TAREFAS = [_tarefa(1, "Usina Alfa", "2026-12-01"), _tarefa(2, "Usina Alfa", "2026-12-02"),
           _tarefa(3, "Usina Alfa", "2026-12-01", final="2026-12-01", estado="Finalizada"),
           _tarefa(4, "Usina Gama", "2026-12-01"), _tarefa(5, "Usina Beta", "2026-11-24")]


def _contratos():
    """O `edicao.visao` do Comando › Contratos de mentira: o Cliente Um com um BM atrasado."""
    base = E.carga({"contratos": [{"cliente": "Cliente Um", "gestor": "", "recortes": [], "usinas": [],
                                   "inicio": "2025-01-10", "fim": "2028-03-31", "pasta": ""}],
                    "obrigacoes": [{"cliente": "Cliente Um", "tipo": "Medição / faturamento (BM)",
                                    "descricao": "BM de outubro", "vencimento": "2026-11-25", "status": "Em andamento",
                                    "entrega": None, "alerta_dias": None}],
                    "adicionais": [], "parametros": {"alerta_padrao": 7}}, None)
    return E.visao(base, E.aplicar(base, []), AGORA.date(), [], None, False)


@pytest.fixture
def fontes(monkeypatch):
    """Todas as fontes da página dubladas; o teste troca a que quiser em `f`."""
    from nexus.campo import responsaveis as R, visao
    from nexus.pcm import fonte
    f = SimpleNamespace(quem=ADMIN, visao=SimpleNamespace(dados={"usinas": LINHAS, "erros": {}}, erro=None),
                        gestao=SimpleNamespace(dados={"tarefas": TAREFAS}), obs=({"51001": "2026-11-20T09:00:00-03:00"}, ""),
                        contratos=(_contratos(), None))
    monkeypatch.setattr(GT, "quem_ve_o_gestor", lambda: f.quem)
    monkeypatch.setattr(R, "visao_responsaveis", lambda: f.visao)
    monkeypatch.setattr(visao, "_agora", lambda: AGORA)
    monkeypatch.setattr(visao, "_Base", lambda: SimpleNamespace(
        por_id=POR_ID, lig=SimpleNamespace(usina_do_fracttal=USINAS.get)))

    def gestao(cfg):
        if isinstance(f.gestao, Exception):
            raise f.gestao
        return f.gestao
    monkeypatch.setattr(fonte, "ler_gestao_sem_esperar", gestao)

    def obs():
        if isinstance(f.obs, Exception):
            raise f.obs
        return f.obs
    monkeypatch.setattr(GT, "_ultimas_obs", obs)

    def contratos(hoje):
        if isinstance(f.contratos, Exception):
            raise f.contratos
        return f.contratos
    monkeypatch.setattr(GT, "_ler_contratos", contratos)
    return f


def _html(cli, url=URL):
    r = cli.get(url)
    assert r.status_code == 200, r.status_code
    assert "no-store" in r.headers["Cache-Control"]
    return r.get_data(as_text=True)


def _quadro(html, classe):
    """O HTML de um quadro (a <section> com a classe), até o fim dela."""
    i = re.search(r'<section class="[^"]*' + classe + r'[" ]', html).start()
    return html[i:html.index("</section>", i)]


def _campo(html, nome):
    """A tag <input> do filtro `nome`."""
    return re.search(r'<input[^>]* name="' + nome + r'"[^>]*>', html).group(0)


def test_a_pagina_do_gestor(logado, fontes):
    fontes.quem = GESTORA
    html = _html(logado)
    # o cabeçalho: o gestor e a carteira dele (a regra de acesso não aparece para quem vê)
    assert '<h1 class="cn-titulo">Gestora Teste</h1>' in html
    assert "Gestor de contrato · 2 usinas · 2 clientes · 2 equipes" in html
    assert GT.REGRA not in html
    # os três números do alto, e nenhum de chamados ali (Levi: "a parte de chamadas está repetindo")
    topo = html[html.index('class="pn-topo vg-topo"'):html.index('<div class="pn vg-pn">')]
    assert topo.count('class="pn-kpi ') == 3
    assert "Ofensor não mapeado" in topo and "Campo não executando" in topo and "OS em aberto" in topo
    assert "hamado" not in topo
    assert "<b>9</b> · 6 atrasadas" in topo                    # 8 + 1 OS abertas; 6 + 0 atrasadas
    # os quatro quadros
    for titulo in ("Raio-x por usina", "Chamados em aberto", "OS por semana", "Contratos"):
        assert f"</i>{titulo}</h2>" in html, titulo
    # o raio-x: as colunas, com Sujidade e Vegetação, centralizadas menos a Usina
    rx = _quadro(html, "vg-rx")
    assert ('<div class="pn-perf-cab vg-cab" aria-hidden="true"><span>Usina</span><span>PR × previsto</span>'
            '<span>OS abertas</span><span>Atrasadas</span><span>Sujidade</span><span>Vegetação</span>'
            '<span>Alerta</span></div>') in rx
    alfa = rx[rx.index("<b>Usina Alfa</b>"):rx.index("</li>", rx.index("<b>Usina Alfa</b>"))]
    assert '<span class="vg-c vg-pr cn-t-critico"><b>72,4%</b> <small>de 80,1%</small></span>' in alfa
    assert '<span class="vg-c cn-t-critico"><b>4</b></span>' in alfa          # sujidade 4: vermelho
    assert '<span class="vg-c cn-t-alerta"><b>2</b></span>' in alfa           # vegetação 2: amarelo
    # os dois selos juntos, independentes; o do ofensor abre o pedaço da cascata no clique (pelo prefixo do Nexus)
    assert "Ofensor não mapeado" in alfa and "Campo não executando" in alfa
    assert 'data-vg-ofensor="/t/campo/gestor/ofensor/1"' in alfa
    beta = rx[rx.index("<b>Usina Beta</b>"):rx.index("</li>", rx.index("<b>Usina Beta</b>"))]
    assert "Ofensor não mapeado" not in beta and "Campo não executando" not in beta
    assert '<span class="vg-c cn-t-neutro"><b>—</b></span>' in beta           # vegetação sem leitura: neutro
    # os chamados: as duas colunas, o mais antigo, e o "Atualizado" pela última observação (12 dias: vermelho)
    ch = _quadro(html, "vg-chq")
    assert "<span>Usina · chamado</span><span>Aberto há</span><span>Atualizado</span>" in ch
    assert "OS 51001 · Tracker 3" in ch and '<b class="pn-v">26 d</b><b class="pn-v cn-t-critico">12 d</b>' in ch
    assert "51002" not in ch                                    # a Gama não é desta gestora
    # as OS por semana: o gráfico do servidor, a W49 com as datas embaixo, o clique abre a gaveta pela rota da Task 3
    sem = _quadro(html, "vg-semq")
    assert "<svg" in sem and ">W49</text>" in sem and ">30/11 a 06/12</text>" in sem
    assert 'data-vg-w="2026-W49"' in sem and sem.count('class="vg-grupo') == 8
    assert 'data-vg-semana="/t/campo/gestor/semana"' in html
    # os contratos: o cartão do cliente das usinas do filtro, com o atrasado do Comando › Contratos e os botões
    ct = _quadro(html, "vg-ctq")
    assert "<b>Cliente Um</b>" in ct and "atrasado 7 dias" in ct and "Abrir contrato" in ct
    assert "<b>Cliente Dois</b>" in ct and "Sem contrato lido" in ct
    assert "Cliente Três" not in ct
    # o Gerar relatório à direita, com os filtros da tela (a rota é da Task 8)
    assert 'href="/t/campo/gestor/relatorio"' in html and "Gerar relatório" in html
    assert 'src="/static/visao-gestor.js' in html


def test_abre_nas_usinas_do_gestor_e_todos_mostra_a_carteira(logado, fontes):
    fontes.quem = GESTORA
    html = _html(logado)
    rx = _quadro(html, "vg-rx")
    assert "<b>Usina Alfa</b>" in rx and "<b>Usina Beta</b>" in rx
    assert "<b>Usina Gama</b>" not in rx                         # a usina de outro gestor fica fora do padrão
    # o filtro do gestor vem no nome dele (como a Visão escreve) e "Todos" abre a carteira inteira
    assert f'value="{GRAFIA}"' in _campo(html, "gestor")          # o nome como a Visão escreve: o Enter acha
    todos = _html(logado, URL + "?gestor=Todos")
    rx = _quadro(todos, "vg-rx")
    assert all(f"<b>{u}</b>" in rx for u in USINAS)
    assert '<h1 class="cn-titulo">Todos os gestores</h1>' in todos and "3 usinas · 3 clientes · 3 equipes" in todos
    # o chamado da Gama aparece com a carteira inteira
    assert "OS 51002 · Quadro geral" in _quadro(todos, "vg-chq")
    # a gaveta da semana e o relatório levam os filtros da tela
    com = _html(logado, URL + "?gestor=Todos&cliente=Cliente+Um")
    assert 'data-vg-filtros="gestor=Todos&amp;cliente=Cliente+Um"' in com
    assert 'href="/t/campo/gestor/relatorio?gestor=Todos&amp;cliente=Cliente+Um"' in com
    assert "<b>Usina Alfa</b>" in _quadro(com, "vg-rx") and "<b>Usina Gama</b>" not in _quadro(com, "vg-rx")
    # o administrador sem usina dele abre na carteira inteira
    fontes.quem = ADMIN
    rx = _quadro(_html(logado), "vg-rx")
    assert all(f"<b>{u}</b>" in rx for u in USINAS)
    # o gestor digitado vale pelo nome
    rx = _quadro(_html(logado, URL + "?gestor=Outro+Gestor"), "vg-rx")
    assert "<b>Usina Gama</b>" in rx and "<b>Usina Alfa</b>" not in rx


def test_gestor_sem_usina_e_filtro_vazio_nao_quebram(logado, fontes):
    fontes.quem = SEM_USINA
    html = _html(logado)
    assert '<h1 class="cn-titulo">Gestor Sem Usina</h1>' in html and "0 usinas · 0 clientes · 0 equipes" in html
    assert "Nenhuma usina com esses filtros." in _quadro(html, "vg-rx")
    assert "Nenhum chamado em aberto" in _quadro(html, "vg-chq")
    # um filtro que não acha nada
    html = _html(logado, URL + "?gestor=Todos&q=nada-com-isso")
    assert "Nenhuma usina com esses filtros." in _quadro(html, "vg-rx")
    assert "<b>Usina Alfa</b>" not in html
    # um cliente que não existe e o "Todos os clientes" digitado
    assert "Nenhuma usina com esses filtros." in _quadro(_html(logado, URL + "?gestor=Todos&cliente=Ninguem"), "vg-rx")
    rx = _quadro(_html(logado, URL + "?gestor=Todos&cliente=Todos+os+clientes"), "vg-rx")
    assert all(f"<b>{u}</b>" in rx for u in USINAS)


def test_a_gestao_pcm_ainda_nao_lida_diz_carregando(logado, fontes):
    fontes.gestao = None                                         # sem a cópia: a página não espera o GitHub
    html = _html(logado)
    sem = _quadro(html, "vg-semq")
    assert "carregando" in sem and "data-vg-carregando" in sem and "<svg" not in sem
    assert "tento de novo em 15 s" in sem
    # o resto da página sai
    assert "<b>Usina Alfa</b>" in _quadro(html, "vg-rx") and "OS 51001" in _quadro(html, "vg-chq")


def test_uma_fonte_que_falha_vira_aviso_no_quadro(logado, fontes):
    fontes.contratos = RuntimeError("contratos fora")
    fontes.gestao = RuntimeError("gestão fora")
    fontes.obs = RuntimeError("observações fora")
    fontes.visao = SimpleNamespace(dados={"usinas": LINHAS, "erros": {"chamados": "ReadTimeout: banco lento"}}, erro=None)
    html = _html(logado)
    ct = _quadro(html, "vg-ctq")
    assert "Não consegui ler os contratos agora" in ct and "Cliente Um" not in ct
    sem = _quadro(html, "vg-semq")
    assert "Não consegui ler a Gestão PCM agora" in sem and "<svg" not in sem
    ch = _quadro(html, "vg-chq")
    assert "Não consegui ler os chamados agora" in ch and "OS 51001" not in ch
    # o raio-x e os números do alto saem
    assert "<b>Usina Alfa</b>" in _quadro(html, "vg-rx")
    # as observações fora: o "Atualizado" fica sem dado, nunca a abertura no lugar
    fontes.visao = SimpleNamespace(dados={"usinas": LINHAS, "erros": {}}, erro=None)
    ch = _quadro(_html(logado), "vg-chq")
    assert "OS 51001" in ch and '<b class="pn-v">26 d</b><b class="pn-v cn-t-neutro">—</b>' in ch
    assert "observações do OS Creator" in ch
    # o PR fora: os alertas e os números do alto ficam sem dado (nunca zero)
    fontes.visao = SimpleNamespace(dados={"usinas": LINHAS, "erros": {"metas": "ReadTimeout: x"}}, erro=None)
    html = _html(logado)
    topo = html[html.index('class="pn-topo vg-topo"'):html.index('<div class="pn vg-pn">')]
    assert topo.count("<b>—</b>") == 2 and "Não consegui ler o PR do mês" in _quadro(html, "vg-rx")
    # a Visão inteira fora: o raio-x diz, nada de "nenhuma usina"
    fontes.visao = SimpleNamespace(dados={}, erro="Não consegui ler o banco do Nexus (SemBanco)")
    rx = _quadro(_html(logado), "vg-rx")
    assert "Não consegui ler as usinas agora" in rx and "Nenhuma usina" not in rx


def test_os_filtros_sao_digitaveis(logado, fontes):
    fontes.quem = GESTORA
    html = _html(logado)
    i = html.index('class="cn-filtros')
    filtros = html[i:html.index("</form>", i)]
    assert "<select" not in html
    for nome, lista in (("gestor", "vg-gestores"), ("cliente", "vg-clientes"), ("equipe", "vg-equipes")):
        assert f'data-lista="{lista}"' in _campo(filtros, nome), nome
        assert f'<script type="application/json" id="{lista}">' in html, lista
    assert 'type="search"' in _campo(filtros, "q")
    assert '"Todos"' in html[html.index('id="vg-gestores"'):]           # o "Todos" da carteira inteira na lista
    assert "lista-sugestoes.js" in html


def test_a_fonte_guardada_nao_faz_a_pagina_esperar(app, monkeypatch):
    """O cadastro, os contratos e as observações (`gestor_tela._guardada`) como na produção (fora do TESTING): sem cópia,
    lê na hora; dentro da validade, da memória; vencida, a cópia sai na hora e a nova vem por trás (uma por vez); a falha
    fica lembrada 60 s (com o banco fora, cada abertura esperaria o tempo-limite da leitura)."""
    GT.esquecer()
    app.config["TESTING"] = False
    por_tras, lidas, relogio = [], [], [1000.0]
    monkeypatch.setattr(GT.threading, "Thread", lambda target, daemon, name: SimpleNamespace(start=lambda: por_tras.append(target)))
    monkeypatch.setattr(GT.time, "monotonic", lambda: relogio[0])

    def ler():
        lidas.append("ok")
        return f"v{len(lidas)}", ""

    def falha():
        lidas.append("falha")
        raise ConnectionError("banco fora")
    try:
        with app.test_request_context(URL):
            assert GT._guardada("x", ler, 300) == ("v1", "") and lidas == ["ok"]          # sem cópia: na hora
            assert GT._guardada("x", ler, 300) == ("v1", "") and lidas == ["ok"]          # na validade: da memória
            relogio[0] += 301
            assert GT._guardada("x", ler, 300) == ("v1", "") and len(por_tras) == 1        # vencida: a velha, já
            assert GT._guardada("x", ler, 300) == ("v1", "") and len(por_tras) == 1        # uma releitura por vez
            assert lidas == ["ok"]
            por_tras[0]()                                                                  # a releitura roda
            assert GT._guardada("x", ler, 300) == ("v2", "")
            assert GT._guardada("y", falha, 300) == (None, "ConnectionError")
            n = len(lidas)
            assert GT._guardada("y", falha, 300) == (None, "ConnectionError") and len(lidas) == n   # lembrada
            relogio[0] += GT.FALHA_S + 1
            assert GT._guardada("y", falha, 300) == (None, "ConnectionError") and len(lidas) == n + 1
    finally:
        GT.esquecer()


def test_as_tarefas_da_janela_dao_a_mesma_conta_que_a_gestao_inteira():
    """O índice por semana (`_tarefas_da_janela`, feito uma vez por cópia da Gestão) não muda número nenhum: a conta das
    8 semanas sobre as tarefas da janela é a mesma da varredura do ano inteiro, com as setas, as canceladas, as datas
    tortas, as de fora do cadastro e uma cópia nova da Gestão (outra lista: o índice se refaz)."""
    import random
    from datetime import date

    from nexus.campo import visao_gestor as G
    GT.esquecer()
    random.seed(11)
    estados = ["Não iniciada", "Em progresso", "Pausada", "Finalizada", "Cancelada"]

    def uma(k):
        d = date(2026, 1, 1) + timedelta(days=random.randint(0, 364))
        torta = random.random() < 0.03
        return _tarefa(k, random.choice(list(USINAS) + ["Usina Fantasma"]), "31/02/2026" if torta else d.isoformat(),
                       criacao=(d - timedelta(days=random.randint(0, 30))).isoformat() + "T08:00:00",
                       final=(d + timedelta(days=random.randint(0, 9))).isoformat() if random.random() < 0.6 else "",
                       estado=random.choice(estados))
    try:
        for copia in range(2):
            ts = [uma(k) for k in range(3000)]
            for recuo in (0, 8, 16, 40):
                ref = AGORA.date() - timedelta(weeks=recuo)
                ultima = ref - timedelta(days=ref.weekday())
                janela = GT._tarefas_da_janela(ts, ultima - timedelta(weeks=7), ultima)
                assert len(janela) < len(ts)
                assert G.semanas(janela, {1, 2}, USINAS.get, ref) == G.semanas(ts, {1, 2}, USINAS.get, ref), (copia, recuo)
            assert GT._INDICE["lista"] is ts
    finally:
        GT.esquecer()
