"""A página Minha equipe (Usinas 360° > Visão do responsável, 30/11/2026; a rota `/t/campo/responsaveis/equipe`, a
montagem em `nexus/torres/campo/minha_equipe_tela.py`).

Levi, 30/11/2026: "Kanban da programação semanal do quadro da semana do PCM [...] vai estar escrito ali qual é a equipe
[...] a pessoa pode filtrar por equipe. E embaixo desse Kanban aí pode ter OS pausadas, últimas rondas, backlog,
pendências da equipe. Na coluna lateral, uma coluna de localização da equipe".

O que estes testes seguram: o kanban só com as usinas DO responsável (a da outra pessoa e a linha sem usina do cadastro
ficam fora, e a página diz quantas ficaram), a equipe e o técnico no cartão, os blocos, a coluna da posição, a janela e a
fila do Quadro com a volta para cá, o filtro de equipe (as horas mudam junto), as horas com vírgula, a volta ao Painel
sem um responsável, o portão da Visão do responsável e o Quadro do PCM igual a antes sem o recorte.

A Visão é a dos testes do Painel (`tela`: Ciclano Chefe é o Responsável O&M da Altair e da Brodowski 1; Beltrano
Supervisor, da Coração 1); a semana do PCM é um banco_dados.json de mentira; a posição e as OS em verificação são dubladas
(as delas têm testes próprios). Nomes de mentira (repositório público)."""
import json
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path

import pytest
from flask import session
from test_campo_responsaveis import _responsavel, banco, tela  # noqa: F401  (fixtures)
from werkzeug.datastructures import ImmutableMultiDict

import nexus.torres.campo as T
from nexus.pcm import quadro as Q
from nexus.pcm import telas as PT
from nexus.torres.campo import equipe_tela as ET

URL = "/t/campo/responsaveis/equipe"
SEMANA = "2026-W41"
HOJE_Q = date(2026, 10, 7)          # a quarta da W41: a semana em curso, que o Reprogramar grava nos ajustes dela
ALTAIR, BRODOWSKI, CORACAO = "Thopen - Altair 1 - SP", "Thopen - Brodowski 1 - SP", "Thopen - Coração 1 - SC"
CICLANO = "Ciclano Chefe"


def _l(os_, dia, usina, codigo, cluster, status, horas, **kw):
    return dict({"os_id": str(os_), "dia": dia, "h_ini": "08:00", "h_fim": "", "tarefa": f"Tarefa {os_}",
                 "tipo": "Corretiva", "cluster": cluster, "usina": usina, "codigo": codigo, "cliente": "Thopen",
                 "duracao": horas, "status": status, "vezes": 1, "reprog": "Não", "responsavel": "Beltrano Supervisor",
                 "resp_os": ""}, **kw)


# a semana: quatro tarefas das usinas do Ciclano (a Brodowski 1 com a equipe SP Norte 02 no PCM), uma da Coração 1 (de
# outro responsável) e uma de usina que o cadastro não liga
ROWS = [
    _l(19533, "Segunda-feira", ALTAIR, "THPN-ALT100-INVR1", "SP Norte 01", "Pausado", 3.0, resp_os="Supervisora Campo"),
    _l(19540, "Terça-feira", ALTAIR, "THPN-ALT100", "SP Norte 01", "Não Iniciada", 4.0),
    _l(19541, "Quarta-feira", BRODOWSKI, "THPN-BWK100-TRK7", "SP Norte 02", "Em progresso", 4.0),
    _l(19542, "Segunda-feira", BRODOWSKI, "THPN-BWK100", "SP Norte 02", "Finalizados", 2.0),
    _l(19999, "Terça-feira", CORACAO, "THPN-COR100", "SC Oeste 01", "Não Iniciada", 5.0),
    _l(19998, "Quinta-feira", "Cliente X - Usina Fantasma - XX", "", "SP Norte 01", "Não Iniciada", 1.0),
]
PEND = [{"os_id": "19600", "usina": ALTAIR, "codigo": "THPN-ALT100", "cliente": "Thopen", "cluster": "SP Norte 01",
         "tarefa": "Troca do fusível", "tipo": "Corretiva", "duracao": 2.5, "motivo": "Sem capacidade"},
        {"os_id": "19601", "usina": CORACAO, "codigo": "THPN-COR100", "cliente": "Thopen", "cluster": "SC Oeste 01",
         "tarefa": "Outra", "tipo": "Corretiva", "duracao": 1.0, "motivo": ""}]


def _tarefa_gestao(os_, usina, dias_atras):
    criada = (date.today() - timedelta(days=dias_atras)).isoformat()
    return {"os": str(os_), "osStatus": "Em processo", "estado": "Aberta", "criacao": criada, "dataProg": criada,
            "tipo": "Corretiva", "usina": usina, "cluster": "SP Norte 01", "responsavel": "X", "tarefa": "Troca do cabo"}


ONDE = {"pode": True, "aviso": "", "aviso_dado": "", "linhas": [], "resumo": [], "hora": "09:42"}


@pytest.fixture
def pagina(app, tela, tmp_path, monkeypatch):
    """A semana do PCM, a Gestão PCM (o Radar de Backlog), a posição e as OS em verificação dubladas."""
    monkeypatch.setattr(Q, "hoje", lambda: HOJE_Q)
    # a cópia curta das tarefas sem usina do cadastro (o aviso do administrador no sino): cada página aberta a grava, e
    # ela vazava para os testes seguintes (01/12/2026: o sino do administrador pela senha no test_comando_demandas, que
    # falhava só na rodada da área, também no origin/main)
    from nexus.torres.campo import minha_equipe_tela as MET
    monkeypatch.setattr(MET, "_SEM_USINA", {"n": 0, "semana": "", "dia": None, "hora": ""}, raising=False)
    sem = {"week": SEMANA, "num": 41, "label": "Semana 41", "rows": ROWS, "pendentes": PEND,
           "geradaEm": "2026-10-02T21:54:41Z",
           "dates": {"seg": "05/10", "ter": "06/10", "qua": "07/10", "qui": "08/10", "sex": "09/10"}}
    fonte = tmp_path / "banco_dados.json"
    fonte.write_text(json.dumps({"geradoEm": "2026-10-07T12:00:00Z", "semana_ativa": SEMANA, "semanas": [sem]}),
                     encoding="utf-8")
    gestao = tmp_path / "gestao_pcm.json"
    gestao.write_text(json.dumps({"geradoEm": "2026-10-07T12:00:00Z", "tarefas": [
        _tarefa_gestao(18877, ALTAIR, 40), _tarefa_gestao(18900, CORACAO, 60)]}), encoding="utf-8")
    app.config.update(NEXUS_PCM_FONTE=str(fonte), NEXUS_PCM_GESTAO_FONTE=str(gestao),
                      NEXUS_PCM_TRABALHO=str(tmp_path / "trab"))
    pedidos = []

    def onde(pid):
        pedidos.append(pid)
        return dict(ONDE)
    monkeypatch.setattr(ET, "posicoes_do_responsavel", onde)
    # a fila da rota do Painel (`responsaveis_verificacao`), que a página pede DEPOIS de abrir
    monkeypatch.setattr(T, "_verificacao_das", lambda nomes: {
        "r": {"lista": [{"os": "777", "id_wo": 9777, "usina": "Altair", "espera_d": 2, "espera": "2 d", "titulo": "T"}]
              if "Altair" in nomes else [], "fora": {"etiqueta": 0, "cos": 0}},
        "pronta": True, "lida": "07/10 09:00", "cos": None, "erro_cos": ""})
    return pedidos


def _html(c, **q):
    """A página INTEIRA (`inteira=1`): desde 11/12/2026 o padrão é a página leve, com os blocos, o Fora e o "Não couberam"
    num pedaço pedido depois (test_campo_minha_equipe_peso_11_12.py prova que a leve e o pedaço são a inteira, parte a
    parte); a inteira é a do formulário sem JavaScript, com tudo, e é ela que estes testes leem."""
    q.setdefault("inteira", "1")
    r = c.get(URL, query_string=q)
    assert r.status_code == 200, r.status_code
    return r.get_data(as_text=True)


# Desde 11/12/2026 os filtros filtram no navegador (Levi: "Os filtros recarregam a página ao invés de só mostrar os dados
# filtrados, corrija!"): a página leva TODOS os dados do responsável e o filtro do endereço esconde o que não passa com o
# atributo `hidden`. O que a pessoa vê é o HTML sem os elementos escondidos (e o que eles têm dentro).
_VAZIAS = frozenset("area base br col embed hr img input link meta source track wbr".split())


class _Escondidos(HTMLParser):
    """Os trechos [início, fim) do HTML de cada elemento com o atributo `hidden`, do `<` da abertura ao `>` do fecho."""

    def __init__(self, html: str):
        super().__init__(convert_charrefs=False)
        self.html, self.trechos, self._pilha = html, [], []
        self._linhas = [0] + [i + 1 for i, ch in enumerate(html) if ch == "\n"]
        self.feed(html)
        self.close()

    def _aqui(self) -> int:
        linha, col = self.getpos()
        return self._linhas[linha - 1] + col

    def _vazio(self, attrs) -> None:
        if any(k == "hidden" for k, _v in attrs):
            i = self._aqui()
            self.trechos.append((i, i + len(self.get_starttag_text())))

    def handle_starttag(self, tag, attrs):
        if tag in _VAZIAS:
            self._vazio(attrs)
            return
        self._pilha.append((tag, self._aqui() if any(k == "hidden" for k, _v in attrs) else None))

    def handle_startendtag(self, tag, attrs):
        self._vazio(attrs)

    def handle_endtag(self, tag):
        if not any(t == tag for t, _i in self._pilha):
            return
        fim = self.html.index(">", self._aqui()) + 1
        while self._pilha:
            t, ini = self._pilha.pop()
            if ini is not None:
                self.trechos.append((ini, fim))
            if t == tag:
                break


def _visivel(html: str) -> str:
    """O HTML sem os elementos escondidos (`hidden`): o que a pessoa vê, com ou sem JavaScript."""
    partes, pos = [], 0
    for ini, fim in sorted(_Escondidos(html).trechos):
        if ini < pos:
            continue                    # dentro de um escondido que já saiu
        partes.append(html[pos:ini])
        pos = fim
    partes.append(html[pos:])
    return "".join(partes)


def _bloco(html, titulo):
    """O trecho de um bloco (do título até o próximo bloco)."""
    i = html.index(titulo)
    fim = html.find('<section class="me-bloco', i)
    return html[i:fim if fim > 0 else len(html)]


def test_a_minha_equipe_do_responsavel(pagina, logado):
    html = _html(logado, responsavel=CICLANO)
    # só os cartões das usinas dele: a Coração 1 é do Beltrano, e a linha sem usina do cadastro não é de ninguém
    assert html.count("data-cartao=") == 4
    assert all(f'data-os="{o}"' in html for o in ("19533", "19540", "19541", "19542"))
    assert 'data-os="19999"' not in html and 'data-os="19998"' not in html
    # o cartão com a equipe e o técnico (Levi: "vai estar escrito ali qual é a equipe"), a usina e o técnico do cadastro
    assert 'class="q-c-eq"' in html and "SP Norte 01 · Supervisora Campo" in html
    assert 'data-usina-id="1"' in html and 'data-tec-id="92"' in html
    # rodada 3 (01/12/2026): as Últimas rondas foram para cada técnico e as Pendências viraram as Tarefas atrasadas
    for titulo in ("OS pausadas", "Tarefas atrasadas", "Backlog", "Onde a equipe está agora"):
        assert titulo in html, titulo
    # o filtro digitável do Nexus, com as equipes dele (a do PCM e a do cadastro)
    assert 'data-lista="me-equipes"' in html
    equipes = json.loads(html.split('id="me-equipes">', 1)[1].split("</script>", 1)[0])
    assert equipes == ["Todas as equipes", "SP Norte 01", "SP Norte 02"]
    # a janela e a fila do Quadro, com o mesmo pcm-quadro.js; o Gravar volta para cá
    assert 'id="q-dados"' in html and 'id="q-det"' in html and "pcm-quadro.js" in html and "minha-equipe.js" in html
    assert f'name="volta_equipe" value="{CICLANO}"' in html
    dados = json.loads(html.split('id="q-dados">', 1)[1].split("</script>", 1)[0])
    assert {i["os"] for i in dados["itens"]} == {"19533", "19540", "19541", "19542", "19600"}
    # os blocos com o dado de cada tela dona
    assert "OS 19533" in _bloco(html, "OS pausadas") and "pausada no Fracttal" in _bloco(html, "OS pausadas")
    backlog = _bloco(html, 'id="me-b-backlog"')
    assert "OS 18877" in backlog and "OS 18900" not in backlog            # a da Coração 1 não é dele
    # as que não couberam saíram do Backlog para a faixa debaixo do kanban (Levi, 01/12/2026)
    assert "Não couberam na semana" not in backlog
    nc = html.split('<section class="me-nc"', 1)[1].split("</section>", 1)[0]
    assert "Não couberam na semana" in nc and "19600" in nc and "19601" not in nc
    # o Em verificação saiu da página na rodada 3 (Levi, 01/12/2026: "E essas em verificação aí, tem que sair"); a rota
    # do Painel segue
    assert "OS 777" not in html and "data-me-verif" not in html
    lista = logado.get("/t/campo/responsaveis/verificacao", query_string={"responsavel": CICLANO}).get_data(as_text=True)
    assert "OS 777" in lista and 'data-pv-wo="9777"' in lista
    # a coluna da posição: o pedaço do Mapa de equipe, montado para a pessoa do responsável (91), e a rota que a relê
    assert pagina == [91] and "Nenhum técnico de campo nas equipes deste responsável." in html
    assert 'data-me-onde-url="/t/campo/responsaveis/equipe/onde?responsavel=Ciclano+Chefe"' in html
    # o "Abrir no Quadro da semana" com as equipes dele
    assert "/t/pcm/quadro?semana=2026-W41&amp;equipe=SP+Norte+01&amp;equipe=SP+Norte+02" in html


def test_o_pedido_da_pagina_nao_le_o_fracttal(pagina, logado, monkeypatch):
    """A regra do plano: nenhum pedido ao Fracttal no pedido da página. As OS em verificação passam por quem é do COS
    (`_verificacao_das` -> `criadores_cos` -> `fracttal_pessoal.ler_pessoal`), que lê o pessoal do Fracttal quando a cópia
    de 1 h dele está fria (depois de cada deploy): a página não os chama (desde a rodada 3, 01/12/2026, ela nem mostra
    mais o Em verificação)."""
    from nexus.cadastro import fracttal_pessoal
    chamadas = []

    def nao_pode(*a, **k):
        chamadas.append(a)
        raise RuntimeError("leu o Fracttal no pedido da página")
    monkeypatch.setattr(fracttal_pessoal, "ler_pessoal", nao_pode)
    monkeypatch.setattr(T, "_verificacao_das", nao_pode)
    html = _html(logado, responsavel=CICLANO)
    assert chamadas == [] and html.count("data-cartao=") == 4


def test_todos_ou_sem_responsavel_volta_ao_painel(pagina, logado):
    for pedido in ({"responsavel": "*"}, {"responsavel": "Fulano"}, {"responsavel": ""}, {}):
        r = logado.get(URL, query_string=pedido)
        assert r.status_code == 302, pedido
        assert r.headers["Location"].startswith("/t/campo/responsaveis?") and "aviso=minha_equipe" in r.headers["Location"]


def test_sem_responsavel_no_endereco_vale_o_do_login(pagina, cliente):
    _responsavel(cliente, email="beltrano@exemplo.test", nome="Beltrano Supervisor")
    html = _html(cliente)
    # o responsável no "!" do título (rodada 3: a linha `cn-sub` saiu)
    assert "<p><b>Beltrano Supervisor</b>" in html and 'data-os="19999"' in html and 'data-os="19533"' not in html


def test_o_filtro_de_equipe(pagina, logado):
    # desde 11/12/2026 a página leva tudo e esconde o que não passa no filtro (`hidden`): conta-se o que está à vista
    html = _visivel(_html(logado, responsavel=CICLANO, equipe="SP Norte 02"))
    assert html.count("data-cartao=") == 2 and 'data-os="19541"' in html and 'data-os="19542"' in html
    assert 'value="SP Norte 02"' in html
    # "Todas as equipes" é o mesmo que sem filtro
    assert _visivel(_html(logado, responsavel=CICLANO, equipe="Todas as equipes")).count("data-cartao=") == 4
    # o Abrir no Quadro leva só a equipe escolhida
    assert "/t/pcm/quadro?semana=2026-W41&amp;equipe=SP+Norte+02" in html


def test_a_semana_sem_usina_do_cadastro_avisa(pagina, logado):
    """Desde a rodada 3 (01/12/2026), no "!" do título e no sino do administrador (test_campo_minha_equipe_rodada3_01_12)."""
    html = _html(logado, responsavel=CICLANO)
    assert "1 tarefa da semana sem usina do cadastro" in html


def test_o_portao_e_o_da_visao_do_responsavel(app, pagina, monkeypatch):
    """Quem não abre a Visão do responsável (Base > Acessos) não abre a Minha equipe: ela mora debaixo de
    /t/campo/responsaveis/ e herda o portão."""
    from nexus.auth import setor_telas as ST
    app.config["NEXUS_ACESSO_POR_SETOR"] = "1"
    c = app.test_client()
    with c.session_transaction() as s:
        s["logado"], s["admin"] = True, False
        s["usuario"] = {"email": "pessoa.teste@exemplo.test", "nome": "Pessoa Teste", "perfil": ""}

    def com(telas):
        return lambda: {"tudo": False, "telas": set(telas), "setor": {"id": 99, "nome": "Outro"}, "erro": ""}
    monkeypatch.setattr(ST, "acesso", com({"cos/ocorrencias"}))
    assert c.get(URL, query_string={"responsavel": CICLANO}).status_code == 403
    assert c.get(URL + "/pedir", query_string={"responsavel": CICLANO}).status_code == 403
    monkeypatch.setattr(ST, "acesso", com({"campo/responsaveis"}))
    assert c.get(URL, query_string={"responsavel": CICLANO}).status_code == 200


def test_o_quadro_do_pcm_nao_mudou(app, tmp_path, monkeypatch):
    """Sem o recorte, o `_ctx_quadro` é o de antes (os números tirados antes da mudança, com o fixture da semana em curso
    dos testes do Quadro); com ele, o recorte vale antes das contas."""
    from test_pcm_quadro import _banco
    monkeypatch.setattr(Q, "hoje", lambda: date(2026, 10, 7))
    app.config.update(NEXUS_PCM_FONTE=str(_banco(tmp_path)), NEXUS_PCM_TRABALHO=str(tmp_path / "trab"))
    with app.test_request_context("/t/pcm/quadro"):
        session["logado"], session["admin"] = True, True
        ctx = PT._ctx_quadro(app.config, ImmutableMultiDict())
        assert (ctx["q"]["total"], ctx["q"]["horas"], ctx["q"]["pend_total"]) == (6, "9 h", 2)
        ctx = PT._ctx_quadro(app.config, ImmutableMultiDict([("equipe", "RN Sul 01")]))
        assert (ctx["q"]["total"], ctx["q"]["horas"]) == (1, "1,5 h")
        igual = PT._ctx_quadro(app.config, ImmutableMultiDict(), recorte=lambda s: s)
        assert (igual["q"]["total"], igual["q"]["horas"]) == (6, "9 h")
        so_duas = PT._ctx_quadro(app.config, ImmutableMultiDict(),
                                 recorte=lambda s: dict(s, rows=s["rows"][:2], pendentes=[]))
        assert (so_duas["q"]["total"], so_duas["q"]["horas"], so_duas["q"]["pend_total"]) == (2, "3 h", 0)


def test_o_feito_do_quadro_aparece_aqui(pagina, logado):
    """O Gravar da fila volta com `feito` e `n` (Task 3): a frase é a do Quadro."""
    html = _html(logado, responsavel=CICLANO, feito="aplicado", n="2", commit="abc1234")
    assert "2 linhas gravadas nos ajustes da semana em curso (commit abc1234)" in html


def test_pedir_a_um_setor_sem_login_de_pessoa_fica_apagado(pagina, logado):
    html = _html(logado, responsavel=CICLANO)
    assert 'title="Pedir a um setor exige o login de pessoa (Microsoft ou Fracttal)"' in html
    assert "data-me-jan=" not in html                    # nenhum "Pedir" das linhas abre a janela


def test_pedir_a_um_setor_com_a_pessoa(pagina, cliente):
    """A linha leva a janela "Pedir a um setor" da usina (a do prontuário) com a OS; o botão do alto, a Nova demanda da
    Caixa de entrada, que volta para cá."""
    _responsavel(cliente)
    html = _html(cliente, responsavel=CICLANO)
    assert 'data-me-jan="/t/comando/conversa/usina/1/janela?aba=pedir&amp;os=19533"' in html
    assert 'data-me-pedir="/t/campo/responsaveis/equipe/pedir?responsavel=Ciclano+Chefe"' in html
    r = cliente.get(URL + "/pedir", query_string={"responsavel": CICLANO})
    corpo = r.get_data(as_text=True)
    assert r.status_code == 200 and r.headers["Cache-Control"] == "no-store"
    assert 'action="/t/comando/caixa-de-entrada/demandas/nova?equipe=Ciclano+Chefe"' in corpo
    assert "data-pessoas-url=" in corpo and 'name="para_setor_id"' in corpo
    assert cliente.get(URL + "/pedir", query_string={"responsavel": "Fulano"}).status_code == 404


def test_a_demanda_da_minha_equipe_volta_para_ela(pagina, cliente):
    """O Enviar vai à rota de sempre (`demandas.abrir`) e volta à Minha equipe, com o aviso nela (o formulário vencido,
    aqui: nada é gravado)."""
    _responsavel(cliente)
    r = cliente.post("/t/comando/caixa-de-entrada/demandas/nova?equipe=Ciclano+Chefe", data={"codigo": "outro"})
    assert r.status_code == 303
    assert r.headers["Location"].startswith("/t/campo/responsaveis/equipe?responsavel=Ciclano+Chefe&erro=")
    html = cliente.get(r.headers["Location"]).get_data(as_text=True)
    assert "O formulário venceu" in html


# ── a revisão final (30/11/2026) ──────────────────────────────────────────────────────────────────────────────────
def _reescrever(app, mudar):
    """Muda o banco_dados.json do `pagina` antes do 1º pedido (a semana do PCM que a página lê)."""
    caminho = Path(app.config["NEXUS_PCM_FONTE"])
    d = json.loads(caminho.read_text(encoding="utf-8"))
    mudar(d)
    caminho.write_text(json.dumps(d), encoding="utf-8")


def _com_zeladoria(d):
    # a 19540 com o "Zeladoria" das semanas de antes do motor corrigido: o Quadro consulta a Gestão PCM pelo tipo
    d["semanas"][0]["rows"][1]["tipo"] = "Zeladoria"


def _esperou(cfg):
    raise RuntimeError("esperou o download da Gestão PCM")


def test_a_minha_equipe_nao_espera_a_gestao_pcm(app, pagina, logado, monkeypatch):
    """A Minha equipe é porta de entrada: não espera o download da Gestão PCM (14,9 MB, até 30 s do GitHub, o caso de
    16/11/2026) para trocar o tipo "Zeladoria". Com a cópia fria (logo depois de um deploy), a página abre com o tipo da
    planilha; o Quadro do PCM segue lendo a Gestão PCM como antes."""
    from nexus.pcm import fonte
    _reescrever(app, _com_zeladoria)
    chamadas = []

    def esperou(cfg):
        chamadas.append(1)
        _esperou(cfg)
    monkeypatch.setattr(fonte, "ler_gestao", esperou)
    monkeypatch.setattr(fonte, "ler_gestao_sem_esperar", lambda cfg: None)
    html = _html(logado, responsavel=CICLANO)
    assert chamadas == []
    assert html.count("data-cartao=") == 4 and "Lendo a Gestão PCM" in html
    # sem o recorte, nada muda: o Quadro do PCM lê a Gestão PCM (e abre com o tipo da planilha quando ela falha)
    r = logado.get("/t/pcm/quadro", query_string={"semana": SEMANA})
    assert r.status_code == 200 and chamadas


def test_a_minha_equipe_troca_o_zeladoria_pela_copia_que_ja_esta_na_memoria(app, pagina, logado, monkeypatch):
    """Com a cópia da Gestão PCM na memória, o tipo do Fracttal vale na Minha equipe como no Quadro."""
    from nexus.pcm import fonte
    _reescrever(app, _com_zeladoria)
    copia = fonte.Leitura(dados={"tarefas": [{"os": "19540", "tarefa": "Tarefa 19540", "tipo": "Corretiva"}]},
                          fonte="memória", baixado_em=1.0)
    monkeypatch.setattr(fonte, "ler_gestao", _esperou)
    monkeypatch.setattr(fonte, "ler_gestao_sem_esperar", lambda cfg: copia)
    html = _html(logado, responsavel=CICLANO)
    dados = json.loads(html.split('id="q-dados">', 1)[1].split("</script>", 1)[0])
    assert {i["os"]: i["tp"] for i in dados["itens"]}["19540"] == "Corretiva"


def test_a_minha_equipe_segue_a_semana_pedida(app, pagina, logado):
    """O Gravar volta com a semana (`semana=`): a página mostra ESSA semana e a frase do Gravar diz a semana certa."""
    def mais_uma(d):
        w41 = d["semanas"][0]
        d["semanas"].append(dict(w41, week="2026-W42", num=42, label="Semana 42", pendentes=[],
                                 rows=[_l(19700, "Terça-feira", ALTAIR, "THPN-ALT100", "SP Norte 01", "Não Iniciada", 2.0)],
                                 dates={"seg": "12/10", "ter": "13/10", "qua": "14/10", "qui": "15/10", "sex": "16/10"}))
    _reescrever(app, mais_uma)
    html = _html(logado, responsavel=CICLANO, semana="2026-W42", feito="salvo", n="1")
    assert html.count("data-cartao=") == 1 and 'data-os="19700"' in html
    assert "1 linha gravada nas observações da 2026-W42" in html
    # o filtro de equipe (o formulário do alto) não perde a semana
    form = html.split("data-me-filtros", 1)[1].split("</form>", 1)[0]
    assert 'name="semana" value="2026-W42"' in form


def test_o_backlog_que_falha_nao_derruba_a_pagina(pagina, logado, monkeypatch):
    """O ligador da usina do Fracttal que estoura no Backlog vira o aviso do bloco (a regra da página: nunca um 500)."""
    from nexus.campo import visao
    real = visao._Base

    class LigQuebrado:
        def __init__(self, lig):
            self._lig = lig

        def __getattr__(self, k):
            return getattr(self._lig, k)

        def usina_do_fracttal(self, texto):
            raise RuntimeError("de-para fora")

    def base():
        b = real()
        b.lig = LigQuebrado(b.lig)
        return b
    monkeypatch.setattr(visao, "_Base", base)
    html = _html(logado, responsavel=CICLANO)
    backlog = _bloco(html, 'id="me-b-backlog"')
    assert "Não consegui ler o Radar de Backlog (Gestão PCM) agora (RuntimeError)" in backlog
    assert "Nenhuma OS aberta há mais de 25 dias" not in backlog
    assert html.count("data-cartao=") == 4            # o resto da página segue


def test_a_busca_nao_mexe_nas_pausadas(pagina, logado):
    """A busca vale só no kanban e nas horas (como no Quadro): as OS pausadas são da equipe, não da busca."""
    html = _visivel(_html(logado, responsavel=CICLANO, q="19540"))
    assert html.count("data-cartao=") == 1                       # o kanban com a busca
    pausadas = _bloco(html, "OS pausadas")
    assert "OS 19533" in pausadas and "pausada no Fracttal" in pausadas
    # o filtro de equipe segue valendo nelas
    assert "OS 19533" not in _bloco(_visivel(_html(logado, responsavel=CICLANO, equipe="SP Norte 02")), "OS pausadas")


def test_equipe_que_nao_e_dele_e_ignorada_com_aviso(pagina, logado):
    """O texto que não é equipe dele (digitado e não confirmado, e o Enter na busca mandou) não esvazia o quadro: a
    equipe sai do filtro e a página diz por quê, como o aviso do JS."""
    for pedida in ("Equipe Fantasma", "SC Oeste 01"):           # a 2ª existe, mas é das usinas do Beltrano
        html = _html(logado, responsavel=CICLANO, equipe=pedida, q="")
        assert html.count("data-cartao=") == 4, pedida
        assert f"A equipe {pedida} não é das usinas deste responsável" in html
        assert 'id="me-eq" name="equipe" data-lista="me-equipes" value=""' in html
    # com uma boa e uma de fora, vale a boa
    html = _visivel(_html(logado, responsavel=CICLANO, equipe=["SP Norte 02", "Equipe Fantasma"]))
    assert html.count("data-cartao=") == 2 and "A equipe Equipe Fantasma não é das usinas deste responsável" in html
    # a equipe dele, mesmo com outra grafia, não leva aviso
    html = _visivel(_html(logado, responsavel=CICLANO, equipe="sp norte 02"))
    assert html.count("data-cartao=") == 2 and "não é das usinas deste responsável" not in html


def test_varias_equipes_no_campo_com_o_separador_do_quadro(pagina, logado):
    """Duas equipes (a volta do Gravar leva "A|B"): o campo as junta com o "|" do Quadro (`Q.SEP`), que é o que o
    servidor separa, e não com ", "."""
    html = _html(logado, responsavel=CICLANO, equipe=["SP Norte 01", "SP Norte 02"])
    assert 'id="me-eq" name="equipe" data-lista="me-equipes" value="SP Norte 01|SP Norte 02"' in html
    assert html.count("data-cartao=") == 4
    html = _html(logado, responsavel=CICLANO, equipe="SP Norte 01|SP Norte 02")
    assert html.count("data-cartao=") == 4 and "não é das usinas deste responsável" not in html
