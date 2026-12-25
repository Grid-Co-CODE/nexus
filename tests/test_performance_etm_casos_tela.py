"""A tela dos casos de ETM (Levi, 03/12/2026: um caso por usina, para sempre, com ciclos; "É interessante também que o Kanban
seja no estilo da programação semanal do PCM [...] bora sair do padrão não"): o Quadro e a Lista em `GET /t/performance/etm`,
com a barra e o painel de filtros do Quadro da semana (o `pcm-quadro-filtros.js` roda como está) e os estados especiais
(sem o livro, sem a cópia do Fracttal, sem a virada, sem as filhas).

Banco de mentira (`pg_falso`), as cópias do Fracttal dubladas (o `_dublar` das ações) e um cadastro de mentira com onze
usinas. As horas são relativas a agora: o "há N dias" do cartão e os 30 dias do Resolvido valem em qualquer dia que o teste
rodar. Nenhuma usina, cliente ou pessoa real."""
import json
import re
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from etm_casos_apoio import ev, os_
from test_engenharia_acompanhamento import _como
from test_engenharia_etm import banco  # noqa: F401
from test_performance_etm_casos_acoes import OS_ALFA, PESSOA_A, VIRADA, _BaseFalsa, _dublar
from nexus.auth import setor_telas as ST
from nexus.cadastro import setor_ids as SID
from nexus.performance.etm import acoes, conferencia, fluxo, leitura, livro

URL = "/t/performance/etm"
RAIZ = Path(__file__).resolve().parents[1]
JS = RAIZ / "nexus" / "static" / "etm-casos.js"
BRT = timezone(timedelta(hours=-3))
SAME = {"Sec-Fetch-Site": "same-origin"}
PESSOA_B = {"email": "pessoa.b@exemplo.com", "nome": "Pessoa B"}
PERFORMANCE = {"tudo": False, "telas": {"performance/etm"}, "setor": {"id": SID.PERFORMANCE, "nome": "Performance"},
               "erro": ""}
# quem é de outro setor e tem a tela marcada: lê tudo, não mexe (spec 8.1)
DE_FORA = {"tudo": False, "telas": {"performance/etm"}, "setor": {"id": SID.COS, "nome": "COS"}, "erro": ""}

# o cadastro de mentira: usina_id → (nome, cliente)
USINAS = {11: ("Usina Alfa", "Cliente X"), 12: ("Usina Beta", "Cliente X"), 13: ("Usina Gama", "Cliente X"),
          14: ("Usina Delta", "Cliente Y"), 15: ("Usina Epsilon", "Cliente Y"), 16: ("Usina Zeta", "Cliente Y"),
          21: ("Usina Eta", "Cliente X"), 31: ("Usina Teta", "Cliente Y"), 41: ("Usina Iota", "Cliente X"),
          42: ("Usina Capa", "Cliente X"), 51: ("Usina Lambda", "Cliente Y")}
TEXTO_PERIGOSO = "<script>alert(1)</script> sem leitura"


class _Base(_BaseFalsa):
    por_id = {uid: {"nome": nome} for uid, (nome, _cli) in USINAS.items()}

    def onde(self, uid, nome_da_fonte=""):
        nome, cliente = USINAS.get(uid, ("", ""))
        return {"usina": nome or nome_da_fonte, "cliente": cliente}


def _quando(dias: int) -> str:
    """Agora menos `dias`, no formato do livro (UTC com o Z)."""
    return (datetime.now(timezone.utc) - timedelta(days=dias)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _dia_id(dias: int) -> int:
    return int((datetime.now(BRT) - timedelta(days=dias)).strftime("%Y%m%d"))


def _cid(uid: int) -> str:
    return livro.caso_id_da_usina(uid)


@pytest.fixture
def tela(banco, monkeypatch):  # noqa: F811
    est = _dublar(monkeypatch)
    est.update(base=_Base, acesso=PERFORMANCE, fracttal_pedidos=[])
    monkeypatch.setattr(leitura, "pedir_releitura", lambda app=None, esperar=False, forcar=False:
                        est["fracttal_pedidos"].append((esperar, forcar)))
    monkeypatch.setattr(conferencia, "pedir", lambda app: None)       # a rodada por trás abre uma thread
    monkeypatch.setattr(ST, "acesso", lambda: est["acesso"])
    yield est
    livro.limpar()


def _semear():
    """Seis em Aberto (a Alfa há 40 dias), um Sugerido apontado com o texto perigoso, um Em tratamento, um Resolvido há 2
    dias, um Resolvido há 60 (só na Lista) e um Descartado (só na Lista, com o filtro)."""
    linhas = [ev("migracao", _quando(40), usina_id=11, estado_para="abe")]
    linhas += [ev("migracao", _quando(20), usina_id=u, estado_para="abe") for u in (12, 13, 14, 15, 16)]
    linhas += [ev("migracao", _quando(20), usina_id=31, estado_para="tra"),
               ev("migracao", _quando(20), usina_id=41, estado_para="res", data_id_conclusao=_dia_id(2)),
               ev("migracao", _quando(20), usina_id=42, estado_para="res", data_id_conclusao=_dia_id(60)),
               ev("migracao", _quando(20), usina_id=51, estado_para="des")]
    livro.gravar_com(lambda antes: linhas)
    acoes.apontar(21, TEXTO_PERIGOSO, PESSOA_A)
    livro.limpar()


def _html(cliente, url=URL, quem=PESSOA_A, admin=False, **kw) -> str:
    r = _como(cliente, quem, admin=admin).get(url, **kw)
    assert r.status_code == 200
    return r.get_data(as_text=True)


def _secao(html: str, estado: str) -> str:
    return html.split(f'data-estado="{estado}"', 1)[1].split("</section>", 1)[0]


def _texto(trecho: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", trecho).split())


def _casos(trecho: str) -> list[str]:
    return re.findall(r'data-caso="([0-9a-f]+)"', trecho)


def _json(html: str, eid: str) -> dict:
    return json.loads(html.split(f'<script type="application/json" id="{eid}">', 1)[1].split("</script>", 1)[0])


# ── a barra e o painel do Quadro ──────────────────────────────────────────────────────────────────────────────────────
def test_tela_tem_os_ids_que_o_script_dos_filtros_espera(tela, cliente):
    _semear()
    html = _html(cliente)
    js = (RAIZ / "nexus" / "static" / "pcm-quadro-filtros.js").read_text(encoding="utf-8")
    ids = set(re.findall(r'getElementById\("([^"]+)"\)', js))
    assert {"qf_painel", "qf_dados", "qf_botao", "qf_aplicar", "q"} <= ids
    for i in ids:
        assert f'id="{i}"' in html, i
    assert "data-q-barra" in html and 'id="qf_n"' in html and 'id="qf_etiquetas"' in html
    dados = _json(html, "qf_dados")
    assert set(dados) == {"campos", "valores", "linhas", "fora"}
    assert dados["campos"] == ["cli", "usina", "estado", "origem", "regra", "resp", "mes"]
    for campo in dados["campos"]:
        assert f'class="qf-cel" data-filtro="{campo}"' in html and f'data-nome="{campo}"' in html, campo
    # filtro sempre digitável (Levi, 25/11/2026): nenhum <select> na tela
    assert "<select" not in html
    for arq in ("pcm.css", "etm.css", "pcm-quadro-filtros.js", "lista-sugestoes.js", "etm-casos.js"):
        assert arq in html, arq
    # as abas Casos e Satélite, o segmentado e o Apontar
    # desde 09/12/2026 as abas são as da Validação de dados (a Coletas e as ETMs numa barra só, com o mesmo título)
    assert re.search(r'<nav class="gc-subabas val-abas"[^>]*>.*?<a href="[^"]*/t/performance/etm" aria-current="page">Casos de ETM</a>',
                     html, re.S)
    assert '/t/performance/etm/satelite">Satélite</a>' in html
    assert 'id="bt-apontar"' in html and "Apontar problema" in html


def test_cinco_colunas_com_a_conta(tela, cliente):
    _semear()
    html = _html(cliente)
    assert re.findall(r'<section class="q-col"[^>]*data-estado="(\w+)"', html) == ["sug", "abe", "tra", "con", "res"]
    assert 'style="--cols:5"' in html
    cab = {e: _texto(_secao(html, e).split(">", 1)[1].split("</header>", 1)[0]) for e in ("sug", "abe", "tra", "con", "res")}
    # o nome, o número, o "N entraram hoje" e a barra; o subtítulo de quem age saiu de TODAS as colunas (Levi,
    # 06/12/2026: "Pode tirar a informação das OSs filhas"; tirar só a do Em tratamento desalinharia as colunas, e o
    # "Entenda esta tela" já explica cada uma)
    assert cab["abe"] == "Aberto 6 casos 0 entraram hoje" and cab["sug"] == "Sugerido 1 caso 1 entrou hoje"
    assert cab["tra"] == "Em tratamento 1 caso 0 entraram hoje" and "0 casos" in cab["con"]
    assert "q-col-h" not in html
    for quem in fluxo.QUEM_AGE.values():
        assert quem not in " ".join(cab.values()), quem
    assert [len(_casos(_secao(html, e))) for e in ("sug", "abe", "tra", "con", "res")] == [1, 6, 1, 0, 1]
    # o Resolvido do quadro só tem os últimos 30 dias, e o descartado não é coluna
    quadro = html.split('class="q-rolo"', 1)[1].split('id="etm-dados"', 1)[0]
    assert _cid(42) not in quadro and _cid(51) not in quadro
    assert _casos(_secao(html, "res")) == [_cid(41)]
    # o mais parado em cima, em vermelho a partir de 30 dias
    alfa = _secao(html, "abe").split(f'data-caso="{_cid(11)}"', 1)[1].split('<div class="q-cartao', 1)[0]
    assert _casos(_secao(html, "abe"))[0] == _cid(11) and 'q-c-n q-mal">40 dias' in alfa
    assert "ETM sem cadastro no Fracttal" in alfa and '<span class="e-c-usina">Usina Alfa</span>' in alfa
    # a carga: a coluna mais cheia leva o pico
    assert 'class="q-pico" style="width:100%"' in _secao(html, "abe")
    assert "Nenhum caso." in _secao(html, "con")


def test_o_cartao_diz_ha_quanto_tempo_o_caso_esta_aberto(tela, cliente):
    """I3/R28 (revisão final, 04/12/2026; spec 8.6): a Alfa abriu há 40 dias e foi movida para Em tratamento agora. O
    cartão diz "40 dias" em vermelho (não "hoje"), a coluna conta que ela entrou hoje, o parecer a chama de a mais antiga e
    o "!" explica que o número é o do caso aberto."""
    _semear()
    livro.gravar_com(lambda antes: [ev("movido", _quando(0), usina_id=11, estado_de="abe", estado_para="tra")])
    livro.limpar()
    html = _html(cliente)
    tra = _secao(html, "tra")
    alfa = tra.split(f'data-caso="{_cid(11)}"', 1)[1].split('<div class="q-cartao', 1)[0]
    assert 'q-c-n q-mal">40 dias' in alfa and _casos(tra)[0] == _cid(11)
    assert "1 entrou hoje" in _texto(tra.split("</header>", 1)[0])
    assert '<span class="e-selo-t">Mais antigo: Usina Alfa, 40 dias</span></button>' in html
    assert "há quanto tempo o caso está aberto" in _texto(html) and "está na coluna" not in _texto(html)


def test_quem_e_do_setor_arrasta_e_quem_e_de_fora_nao(tela, cliente):
    _semear()
    html = _html(cliente)
    cartoes = re.findall(r'<div class="q-cartao[^"]*" data-caso="[0-9a-f]+" draggable="(\w+)" role="button" tabindex="0"',
                         html)
    assert len(cartoes) == 9 and set(cartoes) == {"true"}
    assert _json(html, "etm-dados")["pode"] is True and _json(html, "etm-dados")["pessoa"] is True
    tela["acesso"] = DE_FORA
    html = _html(cliente, quem=PESSOA_B)
    assert set(re.findall(r'data-caso="[0-9a-f]+" draggable="(\w+)"', html)) == {"false"}
    assert _json(html, "etm-dados")["pode"] is False and _json(html, "etm-dados")["pessoa"] is True
    # o administrador da senha age, mas não há pessoa a quem atribuir (o Apontar pede o login)
    d = _json(_html(cliente, quem={}, admin=True), "etm-dados")
    assert d["pode"] is True and d["pessoa"] is False


def test_os_dados_da_pagina_e_o_caso_pela_url(tela, cliente):
    _semear()
    d = _json(_html(cliente), "etm-dados")
    assert set(d) == {"pode", "pessoa", "caso", "casos"} and d["caso"] == ""
    # `os`: a OS do cartão, a do Raio X que abre ao lado da gaveta no clique (rodada 4); "" = Sem OS
    assert d["casos"][_cid(21)] == {"usina": "Usina Eta", "estado": "sug", "os": ""}
    assert d["casos"][_cid(51)] == {"usina": "Usina Lambda", "estado": "des", "os": ""} and len(d["casos"]) == 11
    assert _json(_html(cliente, query_string={"caso": _cid(21)}), "etm-dados")["caso"] == _cid(21)
    assert _json(_html(cliente, query_string={"caso": "nao-existe"}), "etm-dados")["caso"] == ""


def test_filtro_pela_url(tela, cliente):
    _semear()
    html = _html(cliente, query_string=[("estado", "Aberto"), ("estado", "Em tratamento")])
    assert len(_casos(_secao(html, "abe"))) == 6 and len(_casos(_secao(html, "tra"))) == 1
    assert not _casos(_secao(html, "sug")) and not _casos(_secao(html, "res"))
    assert "Nenhum caso com esses filtros." in _secao(html, "sug")
    assert re.search(r'name="estado" value="Aberto" checked', html)
    assert re.search(r'name="estado" value="Em tratamento" checked', html)
    assert not re.search(r'name="estado" value="Sugerido" checked', html)
    # a etiqueta do filtro, com o × que tira só ele, e a conta "N de M"
    chip = html.split('<span class="qf-chip" data-filtro="estado">', 1)[1].split("</span></span>", 1)[0]
    assert "2 estados" in chip and 'href="/t/performance/etm"' in chip
    assert 'id="qf_n">1</span>' in html
    # o pé do Sugerido não aparece com o filtro de estado que tira o Descartado
    assert "descartado em 30 dias" not in html


def test_os_links_dos_filtros_seguem_o_prefixo_uma_vez_so(tela, cliente):
    # R21 (revisão da Task 11): os links da tela (Quadro/Lista, o × da etiqueta, Limpar tudo, os descartados) saem do
    # `_url` sem o prefixo e passam pelo `|na_raiz` no template; debaixo do /nexus, ele entra uma vez só
    _semear()
    for raiz in ("", "/nexus"):
        html = _html(cliente, query_string=[("estado", "Aberto")], base_url="http://localhost" + raiz)
        assert f'href="{raiz}/t/performance/etm?estado=Aberto"' in html                        # Quadro
        assert f'href="{raiz}/t/performance/etm?estado=Aberto&amp;visao=lista"' in html        # Lista
        chip = html.split('<span class="qf-chip" data-filtro="estado">', 1)[1].split("</span></span>", 1)[0]
        assert f'href="{raiz}/t/performance/etm"' in chip                                      # o × da etiqueta
        assert f'id="qf_limpar_tudo" href="{raiz}/t/performance/etm"' in html
        assert "/nexus/nexus" not in html
    pe = re.search(r'<a class="q-mais" href="([^"]+)">', _html(cliente, base_url="http://localhost/nexus"))
    assert pe and pe[1].startswith("/nexus/t/performance/etm?estado=Descartado")

def test_lista_tem_descartados_e_resolvidos_antigos(tela, cliente):
    _semear()
    quadro = _html(cliente)
    pe = re.search(r'<a class="q-mais" href="([^"]+)">1 descartado em 30 dias · ver na lista</a>', quadro)
    assert pe and "estado=Descartado" in pe[1] and "visao=lista" in pe[1]
    html = _html(cliente, query_string={"visao": "lista"})
    assert 'class="q-quadro"' not in html and 'class="pcm-tabela"' in html
    linhas = re.findall(r'<tr data-caso="([0-9a-f]+)"', html)
    assert len(linhas) == 10 and _cid(42) in linhas and _cid(51) not in linhas
    assert 'aria-current="page"><i class="ph ph-list" aria-hidden="true"></i>Lista</a>' in html
    assert '<input type="hidden" name="visao" value="lista">' in html
    so_des = _html(cliente, query_string=[("visao", "lista"), ("estado", "Descartado")])
    assert re.findall(r'<tr data-caso="([0-9a-f]+)"', so_des) == [_cid(51)]
    assert "Descartado" in so_des.split(f'<tr data-caso="{_cid(51)}"', 1)[1].split("</tr>", 1)[0]


def test_texto_escapado(tela, cliente):
    _semear()
    html = _html(cliente)
    sug = _secao(html, "sug")
    assert "&lt;script&gt;alert(1)&lt;/script&gt; sem leitura" in sug and "Apontado" in sug
    assert "<script>alert(1)" not in html


# ── a rodada 3 (Levi, 06/12/2026, com a tela no ar e os 64 casos de verdade) ──────────────────────────────────────────
def _cartao_de(html: str, cid: str) -> str:
    """O cartão inteiro (a abertura com as classes inclusive) do caso `cid` no Quadro."""
    i = html.index(f'data-caso="{cid}"')
    ini = html.rindex('<div class="q-cartao', 0, i)
    fim = min(x for x in (html.find('<div class="q-cartao', i), html.find("</section>", i)) if x > 0)
    return html[ini:fim]


class _BaseComGama(_BaseFalsa):
    """O cadastro das ações (Alfa e Beta do Cliente X, Teta da virada) com a Gama, que não tem cliente."""
    por_id = {**_BaseFalsa.por_id, 3: {"nome": "Usina Gama"}}

    def onde(self, uid, nome_da_fonte=""):
        u = super().onde(uid, nome_da_fonte)
        return dict(u, cliente="") if uid == 3 else u


def test_a_usina_em_destaque_na_primeira_linha_do_cartao(tela, cliente):
    """Levi, 06/12/2026: "Gostaria que desse mais ênfase na UFV. Onde tem OS X bota assim 'UFV - OS X'". A 1ª linha do
    cartão é "<usina> · OS N" (ou "· Sem OS"), com a usina em destaque e o selo do sinal à direita; o `title` leva o texto
    inteiro (o nome longo corta com reticências na usina, e o "OS N" nunca some). A linha de baixo fica só com o cliente;
    sem cliente, ela some e o cartão diz isso na classe (as linhas do cartão têm altura fixa)."""
    tela["base"] = _BaseComGama
    tela["os"] = [OS_ALFA]
    livro.gravar_com(lambda antes: [VIRADA, ev("migracao", _quando(5), usina_id=3, estado_para="abe")])
    livro.limpar()
    html = _html(cliente)
    alfa = _cartao_de(html, _cid(1))
    topo = alfa.split('<div class="q-c-topo">', 1)[1].split('<div class="q-c-tipo">', 1)[0]
    assert ('<span class="e-c-id" title="Usina Alfa · OS 18431"><span class="e-c-usina">Usina Alfa</span>'
            '<span class="q-c-os e-c-os gc-num">· OS 18431</span></span>') in topo
    assert topo.index('class="e-c-id"') < topo.index('class="q-st q-st--ale"') and "Em OS" in topo
    assert '<div class="q-c-usina e-c-cli" title="Cliente X">Cliente X</div>' in alfa
    assert "e-sem-cli" not in alfa.split(">", 1)[0]
    gama = _cartao_de(html, _cid(3))
    # sem OS, a 1ª linha é só a usina (10/12/2026, rodadas de QA visual: o "· Sem OS" ao lado do selo tirava o lugar do
    # nome a 1280 px); o title segue com os dois e, quando o selo não diz "Sem OS", ele vai para a 3ª linha
    assert ('<span class="e-c-id" title="Usina Gama · Sem OS"><span class="e-c-usina">Usina Gama</span></span>') in gama
    assert 'title="Sem OS">Sem OS</span>' in gama
    assert "q-c-usina" not in gama and "e-sem-cli" in gama.split(">", 1)[0]
    # a Lista não muda: a OS sozinha na coluna dela (a usina já tem coluna própria)
    lista = _html(cliente, query_string={"visao": "lista"})
    linha = lista.split(f'<tr data-caso="{_cid(1)}"', 1)[1].split("</tr>", 1)[0]
    assert '<td class="e-usina">Usina Alfa</td>' in linha and '<td class="num">OS 18431</td>' in linha


def test_o_topo_so_com_o_que_pede_acao_ao_lado_do_titulo(tela, cliente):
    """Levi, 06/12/2026: "Essa página inicial quase metade é de mera formalidade [...] Ali tem 57 casos abertos e logo
    abaixo tem 64 casos. [...] alguém perguntou isso? [...] bota em paralelo com o título 'ETMs' só as informações
    diretas". Saem o parecer e a conta embaixo da barra; na linha do título, os selos do que pede ação: as sugestões
    (filtram o quadro pelo Sugerido, o filtro que a URL já tem), os que voltaram (só texto: não há filtro para isso) e o
    mais antigo (abre o caso, vermelho a partir de 30 dias). Nenhuma contagem total de casos ou de usinas."""
    _semear()
    html = _html(cliente)
    assert 'class="e-parecer"' not in html and 'id="conta"' not in html and "q-conta" not in html
    assert "com a ETM em caso aberto" not in html
    # o cabeçalho vai até a barra de abas da Validação de dados (a lead saiu em 10/12/2026: o "!" explica)
    cab = html.split('<div class="gc-titulo-explica">', 1)[1].split('<nav class="gc-subabas val-abas"', 1)[0]
    assert cab.index('class="titulo-pagina"') < cab.index('class="gc-explica"') < cab.index('class="e-selos"')
    selos = cab.split('class="e-selos"', 1)[1]
    assert re.search(r'<a class="q-st q-st--info e-selo" href="/t/performance/etm\?estado=Sugerido"[^>]*>'
                     r'<span class="e-selo-t">1 sugestão espera o analista</span></a>', selos)
    assert re.search(rf'<button type="button" class="q-st q-st--crit e-selo" data-abrir-caso="{_cid(11)}"[^>]*>'
                     r'<span class="e-selo-t">Mais antigo: Usina Alfa, 40 dias</span></button>', selos)
    assert "voltou" not in selos and "voltaram" not in selos              # N = 0: o selo não aparece
    assert not re.search(r"\d+ (casos?|usinas?)\b", _texto(selos))
    # o caso que voltou aparece no selo dele, só texto (na cor da volta)
    livro.gravar_com(lambda antes: [ev("reaberto", _quando(1), usina_id=41, ciclo=2)])
    livro.limpar()
    html = _html(cliente, query_string={"visao": "lista"})
    selos = html.split('class="e-selos"', 1)[1].split("</div>", 1)[0]
    assert ('<span class="q-st q-st--ale e-selo" title="1 voltou depois de resolvido"><span class="e-selo-t">1 voltou '
            'depois de resolvido</span></span>') in selos
    # na Lista, o selo das sugestões filtra a Lista
    assert 'href="/t/performance/etm?estado=Sugerido&amp;visao=lista"' in selos


def test_o_css_da_rodada_3():
    """O que o HTML não prova: a usina corta com reticências e o "· OS N" nunca some; o cartão sem cliente mantém a
    altura das outras linhas (as linhas do cartão do Quadro têm altura fixa, `pcm.css`); os selos quebram para baixo do
    título na tela estreita; o "Abrir a OS" do menu tem o desenho dos itens do menu (o menu foi para as linhas de OS da
    linha do tempo na rodada 4); o parecer saiu do CSS."""
    css = (RAIZ / "nexus" / "static" / "etm.css").read_text(encoding="utf-8").replace("\r\n", "\n")

    def regra(sel):
        return css.split("\n" + sel + "{", 1)[1].split("}", 1)[0]
    assert "text-overflow:ellipsis" in regra(".e-c-usina") and "min-width:0" in regra(".e-c-usina")
    assert "flex:none" in regra(".e-c-os")
    assert "min-width:0" in regra(".e-c-id") and "overflow:hidden" in regra(".e-c-id")
    assert "flex:none" in regra(".q-cartao .e-c-id~.q-st")          # o selo do sinal não encolhe: a usina corta antes
    assert "grid-template-rows:16px 14px 28px 15px" in regra(".q-cartao.e-sem-cli")
    assert "flex-wrap:wrap" in regra(".e-selos")
    assert ".e-os-lista a," in css
    assert ".e-parecer" not in css
    # no celular a coluna do PCM (196 px) deixava "Usin…" no cartão: a do quadro da ETM fica mais larga ali
    cel = css.split("@media (max-width:480px){.q-quadro{", 1)[1].split("}", 1)[0]
    assert "minmax(272px,1fr)" in cel and "min-width:calc(var(--cols) * 282px)" in cel


def test_o_pe_do_cartao_nunca_corta_a_idade(tela, cliente):
    """Bancada da rodada 3, 1440 px (06/12/2026): com o nome do responsável comprido, a idade em vermelho saía cortada
    ("53 di…" na Usina Beta, "55 di" na Gama), e o aviso "ETM sem cadastro no Fracttal" cortava o "25 dias" da Eta. A
    idade (e o "em dd/mm" do Resolvido) fica FORA do grupo que encolhe, inteira à direita; dentro dele, o código da ETM e
    o "N OS" ficam inteiros e o nome do responsável é o que encolhe, com reticências e o nome inteiro no `title`. O aviso
    da ETM sem cadastro (não é um código) encolhe como o nome, também com o `title`."""
    longo = "Pessoa Com Um Nome Bem Comprido de Exemplo"
    # de 5 dias atrás, e não de uma data fixa: a de 25/11 fez 30 dias em 25/12/2026, a idade ficou vermelha e o teste caiu
    criada = (datetime.now(BRT) - timedelta(days=5)).strftime("%Y-%m-%dT09:00")
    tela["os"] = [os_("18431", criada=criada, wid=501, responsavel=longo)]
    livro.gravar_com(lambda antes: [VIRADA])
    livro.limpar()
    pe = _cartao_de(_html(cliente), _cid(1)).split('<div class="q-c-pe">', 1)[1].split("</div>", 1)[0]
    assert re.fullmatch(r'<span class="e-c-dados"><span class="gc-dado e-c-etm" title="ALF100-ESTM1">ALF100-ESTM1</span>'
                        rf'<span class="e-c-resp" title="{longo}">{longo}</span></span>'
                        r'<span class="q-c-n">[^<]+</span>', pe), pe
    # o aviso no lugar do código encolhe (a Alfa do _semear não tem ETM no cadastro), e a idade segue fora do grupo
    livro.limpar()
    tela["os"] = []
    _semear()
    pe = _cartao_de(_html(cliente), _cid(11)).split('<div class="q-c-pe">', 1)[1].split("</div>", 1)[0]
    assert pe.startswith('<span class="e-c-dados"><span class="gc-dado e-c-etm e-c-etm--encolhe" '
                         'title="ETM sem cadastro no Fracttal">ETM sem cadastro no Fracttal</span>')
    assert pe.endswith('</span></span><span class="q-c-n q-mal">40 dias</span>'), pe


def test_o_selo_do_topo_corta_e_leva_o_texto_no_title(tela, cliente):
    """Revisão da rodada 3: o `.q-st` não quebra linha (`white-space:nowrap`, pcm.css) e o selo não tinha limite; a
    375 px, "Mais antigo: UFV Aparecida do Taboado II, 120 dias" passa dos ~343 px úteis e a página rolava para o lado.
    O texto vai num span que corta com reticências (no `inline-flex` do `.q-st` o texto solto não ganha reticências), e
    o `title` de cada selo leva o texto inteiro."""
    _semear()
    livro.gravar_com(lambda antes: [ev("reaberto", _quando(1), usina_id=41, ciclo=2)])
    livro.limpar()
    selos = _html(cliente).split('class="e-selos"', 1)[1].split("</div>", 1)[0]
    assert re.search(r'<a class="q-st q-st--info e-selo" href="[^"]+" title="1 sugestão espera o analista: ver só os '
                     r'casos sugeridos"><span class="e-selo-t">1 sugestão espera o analista</span></a>', selos), selos
    assert re.search(r'<button type="button" class="q-st q-st--crit e-selo" data-abrir-caso="[0-9a-f]+" '
                     r'title="Mais antigo: Usina Alfa, 40 dias: abrir o caso"><span class="e-selo-t">Mais antigo: '
                     r'Usina Alfa, 40 dias</span></button>', selos), selos
    assert ('<span class="q-st q-st--ale e-selo" title="1 voltou depois de resolvido"><span class="e-selo-t">1 voltou '
            'depois de resolvido</span></span>') in selos
    css = (RAIZ / "nexus" / "static" / "etm.css").read_text(encoding="utf-8").replace("\r\n", "\n")
    selo = css.split("\n.e-selo{", 1)[1].split("}", 1)[0]
    assert all(x in selo for x in ("max-width:100%", "min-width:0", "overflow:hidden")), selo
    texto = css.split("\n.e-selo-t{", 1)[1].split("}", 1)[0]
    assert all(x in texto for x in ("min-width:0", "overflow:hidden", "text-overflow:ellipsis")), texto
    # a fila dos selos também não passa da linha do título: sem isso ela crescia até o selo inteiro (bancada a 375 px
    # com um nome ainda mais comprido: a página rolava 85 px)
    fila = css.split("\n.e-selos{", 1)[1].split("}", 1)[0]
    assert "min-width:0" in fila and "max-width:100%" in fila, fila


def test_o_css_do_pe_do_cartao():
    """O que o HTML não prova: a idade não encolhe e fica à direita (o `margin-left:auto` do pcm.css); o grupo da ETM,
    do "N OS" e do responsável encolhe e corta por dentro (nunca a idade); ali dentro só o nome e o aviso da ETM sem
    cadastro encolhem, com reticências."""
    css = (RAIZ / "nexus" / "static" / "etm.css").read_text(encoding="utf-8").replace("\r\n", "\n")

    def regra(sel):
        return css.split("\n" + sel + "{", 1)[1].split("}", 1)[0]
    assert "flex:none" in regra(".q-cartao .q-c-pe>.q-c-n")
    grupo = regra(".q-cartao .e-c-dados")
    assert all(x in grupo for x in ("display:flex", "flex:0 1 auto", "min-width:0", "overflow:hidden", "gap:6px")), grupo
    assert "flex:none" in regra(".q-cartao .e-c-dados>*")
    encolhe = regra(".q-cartao .e-c-dados>.e-c-resp,.q-cartao .e-c-dados>.e-c-etm--encolhe")
    assert all(x in encolhe for x in ("flex:0 1 auto", "min-width:0", "overflow:hidden", "text-overflow:ellipsis"))


def test_sem_caso_em_andamento_nao_ha_selo(tela, cliente):
    livro.gravar_com(lambda antes: [ev("migracao", _quando(20), usina_id=41, estado_para="res",
                                       data_id_conclusao=_dia_id(2))])
    livro.limpar()
    html = _html(cliente)
    assert 'class="q-quadro"' in html and 'class="e-selos"' not in html


# ── as contas do painel: cada opção conta o que a visão mostra (spec 8.4) ─────────────────────────────────────────────
# A 1ª versão contava todos os casos nas duas visões: o Quadro dizia "Cliente X (6)" e mostrava 5 cartões (o Resolvido
# de 60 dias e o Descartado não são coluna), e "Cliente X (6)" escolhido dava "5 de 9 casos" (revisão da tarefa 10).
def _opcoes(html: str, campo: str) -> list[tuple[str, int]]:
    """As opções que a página mostra num campo do painel, na ordem da lista, com a conta (a escondida fica de fora)."""
    d = html.split(f'data-nome="{campo}">', 1)[1].split("</details>", 1)[0]
    return [(v, int(n)) for oculta, v, n in re.findall(
        r'<label class="qf-op"( hidden)?[^>]*>\s*<input type="checkbox" name="\w+" value="([^"]*)"[^>]*>\s*'
        r'<span>[^<]*</span><small class="gc-num">(\d+)</small>', d) if not oculta]


def _no_quadro(html: str) -> list[str]:
    return _casos(html.split('class="q-rolo"', 1)[1].split('id="etm-dados"', 1)[0])


def _na_lista(html: str) -> list[str]:
    return re.findall(r'<tr data-caso="([0-9a-f]+)"', html)


def test_as_contas_do_painel_no_quadro_sao_as_dos_cartoes_do_quadro(tela, cliente):
    _semear()
    html = _html(cliente)
    # o Quadro tem 9: o Resolvido de 60 dias (Capa) e o Descartado (Lambda) não entram nem nas opções
    assert _opcoes(html, "cli") == [("Cliente X", 5), ("Cliente Y", 4)]
    assert _opcoes(html, "estado") == [("Sugerido", 1), ("Aberto", 6), ("Em tratamento", 1), ("Resolvido", 1)]
    usinas = [v for v, _n in _opcoes(html, "usina")]
    assert len(usinas) == 9 and "Usina Capa" not in usinas and "Usina Lambda" not in usinas
    dados = _json(html, "qf_dados")
    assert len(dados["linhas"]) == 9 and "padrao" not in dados
    assert len(_no_quadro(html)) == 9
    # escolher uma opção dá exatamente a conta dela; o campo não filtra a si mesmo
    x = _html(cliente, query_string={"cli": "Cliente X"})
    assert len(_no_quadro(x)) == 5
    assert _opcoes(x, "cli") == [("Cliente X", 5), ("Cliente Y", 4)]
    assert _opcoes(x, "estado") == [("Sugerido", 1), ("Aberto", 3), ("Resolvido", 1)]
    res = _html(cliente, query_string={"estado": "Resolvido"})
    assert _no_quadro(res) == [_cid(41)]


def test_as_contas_do_painel_na_lista_sao_as_das_linhas_da_lista(tela, cliente):
    _semear()
    html = _html(cliente, query_string={"visao": "lista"})
    # a Lista tem o Resolvido antigo; o Descartado conta só no próprio Estado (a Lista padrão o esconde)
    assert _opcoes(html, "cli") == [("Cliente X", 6), ("Cliente Y", 4)]
    assert _opcoes(html, "estado") == [("Sugerido", 1), ("Aberto", 6), ("Em tratamento", 1), ("Resolvido", 2),
                                       ("Descartado", 1)]
    assert "Usina Lambda" not in [v for v, _n in _opcoes(html, "usina")]
    assert _json(html, "qf_dados")["padrao"] == {"estado": ["Sugerido", "Aberto", "Em tratamento", "Resolvido"]}
    assert len(_na_lista(html)) == 10
    y = _html(cliente, query_string=[("visao", "lista"), ("cli", "Cliente Y")])
    assert len(_na_lista(y)) == 4
    assert _opcoes(y, "cli") == [("Cliente X", 6), ("Cliente Y", 4)]
    # o "Descartado (1)" escolhido mostra 1, e aí o Descartado conta nos outros campos
    des = _html(cliente, query_string=[("visao", "lista"), ("estado", "Descartado")])
    assert _na_lista(des) == [_cid(51)]
    assert _opcoes(des, "cli") == [("Cliente Y", 1)]
    assert ("Descartado", 1) in _opcoes(des, "estado")


# ── a cascata no node: o pcm-quadro-filtros.js reconta igual ao servidor (o DOM de mentira do Histórico) ────────────
def _rodar_painel(html: str, pagina: str, cenario: str) -> dict:
    from test_pcm_quadro_filtros_painel import AJUDA, FALSA, RODAR
    if not shutil.which("node"):
        pytest.skip("sem node nesta máquina")
    opcoes = {"pagina": pagina, "script_js": str(RAIZ / "nexus" / "static" / "pcm-quadro-filtros.js")}
    pronto = "(pag) => {" + AJUDA + " return (" + cenario + ")(pag); }"
    r = subprocess.run(["node", "-e", RODAR, str(FALSA), json.dumps(opcoes), pronto], input=html,
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout.strip().splitlines()[-1])


def _como_no_node(par: list[tuple[str, int]]) -> list[list[str]]:
    return [[v, str(n)] for v, n in par]


def test_a_cascata_da_lista_esconde_o_descartado_ate_ele_ser_escolhido(tela, cliente):
    _semear()
    html = _html(cliente, query_string={"visao": "lista"})
    r = _rodar_painel(html, URL + "?visao=lista", """(pag) => {
      const s = {cli: opcoes("cli"), estado: opcoes("estado")};
      pag.clicar("#qf_botao");
      caixa("estado", "Descartado").click();
      s.des = {cli: opcoes("cli"), estado: opcoes("estado")};
      caixa("estado", "Descartado").click();
      s.volta = opcoes("cli");
      caixa("estado", "Aberto").click();
      s.abe = {cli: opcoes("cli"), estado: opcoes("estado")};
      return s;
    }""")
    assert r["cli"] == _como_no_node(_opcoes(html, "cli")) and r["estado"] == _como_no_node(_opcoes(html, "estado"))
    assert r["des"]["cli"] == [["Cliente Y", "1"]]
    assert r["volta"] == [["Cliente X", "6"], ["Cliente Y", "4"]]
    assert r["abe"]["cli"] == [["Cliente X", "3"], ["Cliente Y", "3"]]      # Alfa, Beta, Gama · Delta, Epsilon, Zeta
    assert ["Descartado", "1"] in r["abe"]["estado"]


def test_a_cascata_do_quadro_reconta_so_os_cartoes_do_quadro(tela, cliente):
    _semear()
    html = _html(cliente)
    x = _html(cliente, query_string={"cli": "Cliente X"})
    r = _rodar_painel(html, URL, """(pag) => {
      const s = {cli: opcoes("cli"), estado: opcoes("estado")};
      pag.clicar("#qf_botao");
      caixa("cli", "Cliente X").click();
      s.x = {cli: opcoes("cli"), estado: opcoes("estado")};
      return s;
    }""")
    assert r["cli"] == _como_no_node(_opcoes(html, "cli")) and r["estado"] == _como_no_node(_opcoes(html, "estado"))
    assert r["x"] == {"cli": _como_no_node(_opcoes(x, "cli")), "estado": _como_no_node(_opcoes(x, "estado"))}


# ── os estados especiais (R17 do plano, nesta ordem) ──────────────────────────────────────────────────────────────────
# R19: a falha (o livro que não respondeu, o cadastro fora) tem a cor do crítico; a ampulheta é só do "lendo", que é bom
def _aviso(html: str) -> str:
    return re.search(r'<div class="pcm-aviso [^"]*e-aviso"[^>]*><i class="ph ([\w-]+)"', html)[0]


def test_sem_o_livro_nao_desenha_o_quadro(tela, cliente, monkeypatch):
    _semear()
    monkeypatch.setattr(livro, "ler", lambda forcar=False: {"eventos": [], "lido_em": None,
                                                            "erro": "Timeout: banco fora"})
    html = _html(cliente)
    assert ("Os casos não puderam ser lidos agora: o livro dos casos não respondeu agora (Timeout: banco fora). A tela "
            "tenta de novo na próxima visita.") in html
    assert 'class="q-quadro"' not in html and not _casos(html) and "data-q-barra" not in html
    aviso = _aviso(html)
    assert "pcm-aviso--critico" in aviso and 'role="alert"' in aviso and "ph-warning-octagon" in aviso
    assert "ph-hourglass" not in aviso


def test_sem_o_cadastro_nao_desenha_o_quadro_e_diz_que_falhou(tela, cliente):
    # R18: sem o cadastro nenhuma OS liga à usina, e o quadro vazio diria "nenhum caso"
    _semear()

    def fora():
        raise RuntimeError("banco fora")
    tela["base"] = fora
    html = _html(cliente)
    assert ("Os casos não puderam ser lidos agora: o cadastro do Nexus não respondeu agora (RuntimeError: banco fora)"
            ) in html
    assert 'class="q-quadro"' not in html and not _casos(html) and "data-q-barra" not in html
    aviso = _aviso(html)
    assert "pcm-aviso--critico" in aviso and 'role="alert"' in aviso and "ph-hourglass" not in aviso


def test_sem_copia_do_fracttal_nao_desenha_o_quadro(tela, cliente):
    # Review Focus: sem a cópia do Fracttal (a subida a frio) os casos voltariam ao estado da virada; a tela diz e espera
    _semear()
    tela["lido"] = 0
    html = _html(cliente)
    assert "Lendo as OS de ETM no Fracttal: os casos aparecem quando a 1ª leitura terminar." in html
    assert 'class="q-quadro"' not in html and not _casos(html) and "data-q-barra" not in html
    assert "location.reload()" in html                       # a 1ª leitura em curso, sem erro: a tela volta sozinha
    assert tela["fracttal_pedidos"][-1] == (False, False)     # a releitura vai sempre por trás
    aviso = _aviso(html)                                     # ler não é falha: o âmbar com a ampulheta
    assert "pcm-aviso--alerta" in aviso and "ph-hourglass-medium" in aviso and "critico" not in aviso


def test_sem_virada_avisa(tela, cliente):
    html = _html(cliente)                                    # o livro existe e está vazio: a virada não rodou
    assert "Os casos começam na virada, que ainda não rodou." in html
    assert 'class="q-quadro"' not in html and not _casos(html) and 'class="e-selos"' not in html


def test_sem_as_filhas_o_quadro_sai_com_a_linha(tela, cliente):
    _semear()
    tela["filhas_lido"] = 0
    html = _html(cliente)
    assert "As OS filhas ainda estão sendo lidas: um caso pode aparecer em Aberto em vez de Em tratamento." in html
    assert 'class="q-quadro"' in html and len(_casos(html)) == 9


def test_a_releitura_das_filhas_que_falhou_fica_dita_numa_linha(tela, cliente):
    # R31 da revisão final (04/12/2026): o erro da cópia das filhas ficava só no dado (T5); a tela segue, com a linha
    # discreta e o ícone na cor do alerta, como a recusa da releitura das OS de ETM
    _semear()
    tela["filhas_erro"] = "2 OS não puderam ser relidas; ficou a cópia anterior"
    html = _html(cliente)
    linhas = [_texto(x.split("</p>", 1)[0]) for x in html.split('<p class="pcm-conta e-nota" role="status">')[1:]]
    assert ("A releitura das OS filhas e das ligadas à mão não veio inteira (2 OS não puderam ser relidas; ficou a "
            "cópia anterior).") in linhas
    assert 'class="q-quadro"' in html and len(_casos(html)) == 9


def test_sem_erro_nas_filhas_nao_ha_linha(tela, cliente):
    _semear()
    assert "A releitura das OS filhas" not in _html(cliente)


def test_o_passo_sem_hora_e_dito_ao_lado_do_sem_ligacao(tela, cliente):
    # M3 da revisão final: o passo sem hora legível fica fora da dobra (`casos._passos`, sem hora não há ordem) e a tela
    # não dizia; agora a explicação do "Sem ligação" conta os dois
    _semear()
    tela["os"] = [{"os": "18999", "wid": 999, "status": "Em Processo", "titulo": "Corretiva · ETM", "tipo": "Corretiva",
                   "usina": "Cliente X - Usina Alfa - MG", "codigo": "ETM 01", "responsavel": "Pessoa A",
                   "criada_iso": "", "fim_iso": "", "atividade_iso": ""}]
    texto = _texto(_html(cliente))
    assert "Sem hora. 1 passo (do Fracttal ou do livro) não tem hora legível e ficou fora da conta" in texto
    tela["os"] = []
    assert "Sem hora." not in _texto(_html(cliente))


def test_limpar_tudo_tambem_limpa_a_busca(tela, cliente):
    # paridade com o Quadro da semana do PCM (o `url_limpar` de lá não leva o `q`); o × de cada etiqueta segue com a busca
    _semear()
    html = _html(cliente, query_string=[("q", "Alfa"), ("estado", "Aberto")])
    assert 'id="qf_limpar_tudo" href="/t/performance/etm"' in html
    chip = html.split('<span class="qf-chip" data-filtro="estado">', 1)[1].split("</span></span>", 1)[0]
    assert 'href="/t/performance/etm?q=Alfa"' in chip


def test_rotas_antigas_sairam(tela, cliente):
    c = _como(cliente, PESSOA_A)
    r = c.post(URL + "/finalizar", json={"usina": "x", "os": ["1"], "comentario": "ok"}, headers=SAME)
    assert r.status_code in (404, 405)


# ── os scripts ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _node():
    node = shutil.which("node")
    if not node:
        pytest.skip("sem o node nesta máquina")
    return node


def test_os_scripts_da_tela_compilam_no_node(tela, cliente, tmp_path):
    node = _node()
    _semear()
    html = _html(cliente, quem={}, admin=True)               # o administrador também leva o painel do histórico do app
    tela["lido"] = 0
    lendo = _html(cliente, quem={}, admin=True)
    scripts = [s for h in (html, lendo) for s in re.findall(r"<script>(.*?)</script>", h, flags=re.S)
               if "etm/historico" in s or "location.reload()" in s]
    assert len(scripts) >= 2, "os scripts da tela não vieram"
    arqs = [JS]
    for i, s in enumerate(scripts):
        arq = tmp_path / f"etm{i}.js"
        arq.write_text(s, encoding="utf-8")
        arqs.append(arq)
    for arq in arqs:
        r = subprocess.run([node, "--check", str(arq)], capture_output=True, text=True, encoding="utf-8", timeout=60)
        assert r.returncode == 0, (arq, r.stderr)


def test_o_endereco_velho_cai_em_casos(tmp_path):
    # Planner, Histórico, Estações em Aberto e Fechamentos saíram (spec 8): o favorito antigo abre em Casos e o hash some;
    # o ?atualizar=1 (e a volta da OS e da Nova demanda) sai do endereço para o F5 não reler de novo
    node = _node()
    script = """
    require(process.argv[1]);
    const E = globalThis.EtmCasos;
    process.stdout.write(JSON.stringify({
      velhos: ["#planner", "#historico", "#abertas", "#fechamentos"].map(E.hashVelho),
      outros: ["", "#", "#caso"].map(E.hashVelho),
      busca: ["?atualizar=1", "?estado=Aberto&atualizar=1&ok=Salvo", "?releia=3&erro=x&visao=lista", "", "?q=alfa"]
        .map(E.limparBusca)
    }));
    """
    r = subprocess.run([node, "-e", script, str(JS)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == {"velhos": [True] * 4, "outros": [False] * 3,
                                    "busca": ["", "?estado=Aberto", "?visao=lista", "", "?q=alfa"]}
