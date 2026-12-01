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
          3: {"nome": "Usina Gama", "gestor_contrato_id": 55}, 4: {"nome": "Usina Delta", "gestor_contrato_id": 55}}
# um homônimo: a Delta é de OUTRA pessoa (a 55) com o mesmo nome escrito na Visão. Pelo número da pessoa ela fica fora das
# usinas da gestora; pelo nome, entraria (o teste que prova qual dos dois caminhos a página usou)
HOMONIMO = _linha(4, "Usina Delta", "Cliente Um", "Equipe 01", GRAFIA, 70.0, 80.0, os_ab=2, suj=1, veg=1)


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
    assert ('<div class="pn-perf-cab vg-cab"><span>Usina</span><span>PR × previsto</span>'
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
    # os rótulos das colunas para o leitor de tela também (sem aria-hidden)
    assert '<div class="pn-perf-cab vg-ch-cab"><span>Usina · chamado</span><span>Aberto há</span><span>Atualizado</span>' in ch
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
    # o relatório à direita, em PDF e Excel, com os filtros da tela (as rotas e o conteúdo: test_campo_visao_gestor_relatorio)
    assert 'href="/t/campo/gestor/relatorio.pdf"' in html and 'href="/t/campo/gestor/relatorio.xlsx"' in html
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
    assert 'href="/t/campo/gestor/relatorio.pdf?gestor=Todos&amp;cliente=Cliente+Um"' in com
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


class _Relogio:
    """O relógio e o disparo por trás do `gestor_tela` (as costuras `_agora` e `_disparar`): nada do processo inteiro
    (`time`, `threading`) é trocado."""

    def __init__(self, monkeypatch, inicio=AGORA.timestamp()):
        self.t, self.por_tras = inicio, []
        monkeypatch.setattr(GT, "_agora", lambda: self.t)
        monkeypatch.setattr(GT, "_disparar", lambda fn, nome: self.por_tras.append(fn))


@pytest.fixture
def producao(app, monkeypatch):
    """A cópia guardada como na produção (fora do TESTING), limpa antes e depois."""
    GT.esquecer()
    app.config["TESTING"] = False
    with app.test_request_context(URL):
        yield _Relogio(monkeypatch)
    GT.esquecer()


def test_a_fonte_guardada_nao_faz_a_pagina_esperar(producao):
    """O cadastro, os contratos e as observações (`gestor_tela._guardada`) como na produção: sem cópia, lê na hora; dentro
    da validade, da memória; vencida, a cópia sai na hora e a nova vem por trás (uma por vez); a falha fica lembrada 60 s
    (com o banco fora, cada abertura esperaria o tempo-limite da leitura)."""
    lidas = []

    def ler():
        lidas.append("ok")
        return f"v{len(lidas)}", ""

    def falha():
        lidas.append("falha")
        raise ConnectionError("banco fora")
    assert GT._guardada("x", ler, 300) == ("v1", "") and lidas == ["ok"]           # sem cópia: na hora
    assert GT._guardada("x", ler, 300) == ("v1", "") and lidas == ["ok"]           # na validade: da memória
    producao.t += 301
    assert GT._guardada("x", ler, 300) == ("v1", "") and len(producao.por_tras) == 1   # vencida: a velha, já
    assert GT._guardada("x", ler, 300) == ("v1", "") and len(producao.por_tras) == 1   # uma releitura por vez
    assert lidas == ["ok"]
    producao.por_tras[0]()                                                          # a releitura roda
    assert GT._guardada("x", ler, 300) == ("v2", "")
    assert GT._guardada("y", falha, 300) == (None, "ConnectionError")
    n = len(lidas)
    assert GT._guardada("y", falha, 300) == (None, "ConnectionError") and len(lidas) == n    # lembrada
    producao.t += GT.FALHA_S + 1
    assert GT._guardada("y", falha, 300) == (None, "ConnectionError") and len(lidas) == n + 1


def test_a_copia_velha_vem_com_o_aviso_da_hora(producao):
    """A cópia passada de 3 validades sai com a hora dela (UTC-3) e o porquê: a releitura que falhou não vira uma leitura
    de agora (sem dado não se inventa)."""
    def ler():
        return "v1", ""

    def falha():
        raise ConnectionError("banco fora")
    assert GT._guardada("c", ler, 300) == ("v1", "")                       # lida às 10:00 (UTC-3)
    producao.t += 301
    assert GT._guardada("c", falha, 300) == ("v1", "")                     # vencida, ainda dentro de 3 validades
    producao.por_tras.pop()()                                              # a releitura falha
    producao.t += 2 * 300                                                  # 15 min e 1 s depois da leitura boa
    assert GT._guardada("c", falha, 300) == ("v1", "cópia de 10:00 (a leitura nova falhou)")
    # ninguém abriu a página por uma hora: a cópia velha também diz a hora dela, e a nova está a caminho
    assert GT._guardada("d", ler, 300) == ("v1", "")
    producao.t += 3600
    assert GT._guardada("d", ler, 300) == ("v1", "cópia de 10:15 (a leitura nova está a caminho)")


def test_a_copia_velha_aparece_no_quadro_dela(logado, fontes):
    fontes.contratos = (_contratos(), "cópia de 10:00 (a leitura nova falhou)")
    fontes.obs = ({"51001": "2026-11-20T09:00:00-03:00"}, "cópia de 09:30 (a leitura nova falhou)")
    html = _html(logado)
    assert "Contratos: cópia de 10:00 (a leitura nova falhou)." in _quadro(html, "vg-ctq")
    ch = _quadro(html, "vg-chq")
    assert "Observações do OS Creator: cópia de 09:30 (a leitura nova falhou)." in ch and "12 d" in ch


def test_a_leitura_fria_e_uma_so(producao, app):
    """Depois de um deploy, duas aberturas juntas não fazem a mesma leitura fria duas vezes (o caso do visao._fria,
    19/10/2026): a 2ª espera a 1ª e leva o mesmo valor."""
    import threading
    import time
    solta, contas, saidas = threading.Event(), [], []

    def ler():
        contas.append(1)
        solta.wait(5)
        return "cadastro", ""

    def abrir():
        with app.app_context():
            saidas.append(GT._guardada("fria", ler, 300))
    a = threading.Thread(target=abrir)
    a.start()
    limite = time.monotonic() + 5
    while not contas and time.monotonic() < limite:
        time.sleep(0.01)
    b = threading.Thread(target=abrir)
    b.start()
    time.sleep(0.2)                         # a 2ª abertura chegou com a 1ª ainda lendo
    solta.set()
    a.join(5)
    b.join(5)
    assert contas == [1] and saidas == [("cadastro", ""), ("cadastro", "")]


def test_o_disparo_que_falha_nao_trava_a_releitura(producao, monkeypatch):
    """Se a thread da releitura não sobe, a fonte não fica marcada "lendo" para sempre: a próxima abertura tenta de novo."""
    assert GT._guardada("t", lambda: ("v1", ""), 300) == ("v1", "")
    producao.t += 301

    def nao_sobe(fn, nome):
        raise RuntimeError("can't start new thread")
    monkeypatch.setattr(GT, "_disparar", nao_sobe)
    assert GT._guardada("t", lambda: ("v2", ""), 300) == ("v1", "")
    assert GT._FONTES["t"]["lendo"] is False
    monkeypatch.setattr(GT, "_disparar", lambda fn, nome: producao.por_tras.append(fn))
    assert GT._guardada("t", lambda: ("v2", ""), 300) == ("v1", "") and len(producao.por_tras) == 1


def test_o_esquecer_da_visao_tira_o_cadastro_guardado(producao, monkeypatch):
    """O cadastro guardado da página segue a invalidação da casa: `visao.esquecer` (e o `limpar`) o tira, e o gestor
    trocado em Base aparece em até 5 min (`CADASTRO_S`) e antes se uma decisão de PT ou ronda avulsa limpar a Visão."""
    from nexus.campo import visao
    montadas = []
    monkeypatch.setattr(visao, "_Base", lambda: montadas.append(1) or SimpleNamespace(por_id={}, lig=None))
    GT._base_guardada()
    GT._base_guardada()
    assert len(montadas) == 1
    visao.esquecer()
    GT._base_guardada()
    assert len(montadas) == 2


def test_sem_as_os_nao_ha_alerta_inventado(logado, fontes):
    """As OS fora (`erros["manut"]`; a linha vem sem o bloco Manutenção): "nenhuma OS que mapeie a perda" seria inventado,
    então nenhum selo, as colunas de OS e os três números do alto em "—"."""
    sem_manut = [dict(l, manutencao={}) for l in LINHAS]
    fontes.visao = SimpleNamespace(dados={"usinas": sem_manut, "erros": {"manut": "ReadTimeout: banco lento"}}, erro=None)
    html = _html(logado)
    rx = _quadro(html, "vg-rx")
    assert 'class="vg-al cn-t-critico"' not in rx and 'class="vg-al cn-t-alerta"' not in rx
    assert "Não consegui ler as OS agora (ReadTimeout: banco lento)" in rx
    assert rx.count('<span class="vg-c cn-t-neutro">—</span>') == 2 * len(LINHAS)
    topo = html[html.index('class="pn-topo vg-topo"'):html.index('<div class="pn vg-pn">')]
    assert topo.count("<b>—</b>") == 3 and "<b>—</b> · — atrasadas" in topo


def test_sem_a_limpeza_as_notas_ficam_sem_dado(logado, fontes):
    sem_limpeza = [dict(l, limpeza=None) for l in LINHAS]
    fontes.visao = SimpleNamespace(dados={"usinas": sem_limpeza, "erros": {"limpeza": "ReadTimeout: x"}}, erro=None)
    rx = _quadro(_html(logado), "vg-rx")
    assert "Não consegui ler a sujidade e a vegetação das rondas agora" in rx
    assert rx.count('<span class="vg-c cn-t-neutro"><b>—</b></span>') == 2 * len(LINHAS)


def test_o_cadastro_fora_filtra_pelo_nome_e_as_semanas_dizem(logado, fontes, monkeypatch):
    """Sem o cadastro, o padrão do gestor cai no NOME (o homônimo entra: é o que o nome acha) e o raio-x avisa; as
    semanas dizem que as tarefas não ligam às usinas, sem gráfico."""
    def fora():
        raise RuntimeError("cadastro fora")
    monkeypatch.setattr(GT, "_base_guardada", fora)
    fontes.quem = dict(GESTORA, nome=GRAFIA)
    fontes.visao = SimpleNamespace(dados={"usinas": LINHAS + [HOMONIMO], "erros": {}}, erro=None)
    html = _html(logado)
    rx = _quadro(html, "vg-rx")
    assert "<b>Usina Delta</b>" in rx and "<b>Usina Alfa</b>" in rx and "<b>Usina Gama</b>" not in rx
    assert "o filtro do gestor vale pelo nome" in rx
    sem = _quadro(html, "vg-semq")
    assert "as tarefas não ligam às usinas" in sem and "<svg" not in sem


def test_a_gestao_sem_dados_diz_que_nao_leu(logado, fontes):
    fontes.gestao = SimpleNamespace(dados=None, erro="HTTPError: 404")
    sem = _quadro(_html(logado), "vg-semq")
    assert "Não consegui ler a Gestão PCM agora (HTTPError: 404)" in sem
    assert "<svg" not in sem and "data-vg-carregando" not in sem


def test_a_busca_com_o_gestor_padrao_segue_pelo_numero_da_pessoa(logado, fontes):
    """A busca envia o formulário com o campo do gestor ainda no padrão (o nome como a Visão escreve): o filtro segue
    pelo NÚMERO da pessoa (o homônimo fica fora), o título segue o da ficha e o gestor não vai adiante na gaveta."""
    fontes.quem = GESTORA
    fontes.visao = SimpleNamespace(dados={"usinas": LINHAS + [HOMONIMO], "erros": {}}, erro=None)
    html = _html(logado, URL + "?" + __import__("urllib.parse").parse.urlencode({"gestor": GRAFIA, "q": "usina"}))
    rx = _quadro(html, "vg-rx")
    assert "<b>Usina Alfa</b>" in rx and "<b>Usina Beta</b>" in rx and "<b>Usina Delta</b>" not in rx
    assert '<h1 class="cn-titulo">Gestora Teste</h1>' in html
    assert 'data-vg-filtros="q=usina"' in html
    # o campo diz ao JS qual é o padrão, para ele não mandar o gestor na busca
    assert f'data-vg-padrao="{GRAFIA}"' in _campo(html, "gestor")


def test_cancelada_igual_a_regra_antiga_com_qualquer_primeira_letra():
    """O `_cancelada` rápido (o tirar acento guardado por texto) dá o mesmo que a regra de antes, inclusive com acento
    ou marca combinante na primeira letra ("Ćancelada", "\u0301cancelada")."""
    from nexus.campo import visao_gestor as G

    def antiga(t):
        return any(G._sem_acento(t.get(c)).startswith("cancel") for c in ("osStatus", "estado"))
    textos = [chr(cp) + "ancelada" for cp in range(0x20, 0x3000)]
    textos += ["Ćancelada", "\u0301cancelada", "c\u0301ancelados", "  CANCELADA", "Cancelados", "Não iniciada", "", None, 0]
    for x in textos:
        for t in ({"osStatus": x, "estado": "Não iniciada"}, {"osStatus": "Em processo", "estado": x}):
            assert G._cancelada(t) == antiga(t), repr(x)


def test_a_coluna_pequena_aparece():
    """Uma conta acima de zero nunca vira coluna de altura zero ao lado de uma grande (o mínimo de 2 px)."""
    s = {"w": "2026-W49", "rot": "W49", "de": "30/11", "ate": "06/12", "programadas": 1000, "criadas": 1, "executadas": 0}
    barras = {b["campo"]: b["h"] for b in GT._grafico([s])["grupos"][0]["barras"]}
    assert barras["programadas"] == 170 and barras["criadas"] >= 2 and barras["executadas"] == 0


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


# revisão final, 01/12/2026: livro de origem vazio (`publicado` False) é fonte fora, não "zero OS" nem "nenhum chamado"
def _com_info(fontes, **info):
    sem_manut = [dict(l, manutencao={}) for l in LINHAS] if info.get("manut", {}).get("publicado") is False else LINHAS
    fontes.visao = SimpleNamespace(dados={"usinas": sem_manut, "erros": {}, "info": info}, erro=None)


def _topo(html):
    return html[html.index('class="pn-topo vg-topo"'):html.index('<div class="pn vg-pn">')]


def test_livro_das_os_nao_publicado_nao_vira_alerta_nem_zero(logado, fontes):
    _com_info(fontes, manut={"publicado": False})
    html = _html(logado)
    rx = _quadro(html, "vg-rx")
    assert 'class="vg-al cn-t-critico"' not in rx and 'class="vg-al cn-t-alerta"' not in rx
    assert "As OS do Fracttal ainda não chegaram ao banco" in rx
    assert "<b>—</b> · — atrasadas" in _topo(html) and _topo(html).count("<b>—</b>") == 3


def test_metas_nao_publicadas_valem_como_o_pr_fora(logado, fontes):
    _com_info(fontes, metas={"publicado": False})
    html = _html(logado)
    assert "A meta do mês ainda não chegou ao banco" in _quadro(html, "vg-rx")
    assert 'class="vg-al cn-t-critico"' not in _quadro(html, "vg-rx")
    assert _topo(html).count("<b>—</b>") == 2


def test_chamados_nao_publicados_dizem_que_nao_chegaram(logado, fontes):
    _com_info(fontes, chamados={"publicado": False})
    ch = _quadro(_html(logado), "vg-chq")
    assert "Os chamados ainda não chegaram ao banco" in ch and "Nenhum chamado em aberto" not in ch


def test_info_ausente_ou_publicado_segue_normal(logado, fontes):
    _com_info(fontes, manut={"publicado": True}, metas={}, chamados={"publicado": True})
    html = _html(logado)
    assert "ainda não chegaram" not in html and "ainda não chegou" not in html
    assert 'class="vg-al cn-t-critico"' in _quadro(html, "vg-rx")


def test_sem_nenhuma_usina_avaliavel_os_numeros_nao_viram_zero_verde(logado, fontes):
    sem_pr = [dict(l, meta={"pr": None, "pr_meta": None}) for l in LINHAS]
    fontes.visao = SimpleNamespace(dados={"usinas": sem_pr, "erros": {}}, erro=None)
    html = _html(logado)
    topo = _topo(html)
    assert topo.count("<b>—</b>") == 2 and "pn-kpi--ok" not in topo
    rx = _quadro(html, "vg-rx")
    assert '<b class="cn-t-neutro">—</b>' in rx and 'cn-t-ok">0<' not in rx


def test_chamados_sem_usina_ligada_ficam_numa_linha_discreta(logado, fontes):
    fontes.visao = SimpleNamespace(dados={"usinas": LINHAS, "erros": {}, "info": {"chamados": {
        "publicado": True, "sem_usina": 3}}}, erro=None)
    ch = _quadro(_html(logado, URL + "?gestor=Todos"), "vg-chq")
    assert "3 chamados sem usina ligada ficam fora" in ch
    fontes.quem = GESTORA
    assert "sem usina ligada" not in _quadro(_html(logado), "vg-chq")      # só na carteira inteira
