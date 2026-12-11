"""Minha equipe: a página inicial leve, o resto num pedaço pedido logo depois, e o HTML sem repetição (11/12/2026).

Os filtros no navegador (commit c8dce299) passaram a trazer a semana inteira do responsável na página: a do responsável de
mais usinas (33 usinas, 472 cartões no kanban) foi de ~660 KB / 0,7 s para 1,8 MB / 1,2 a 11 s no ar. O que estes testes
seguram:

- **a página leve** (o padrão): o kanban, a coluna da equipe e o topo; os blocos (OS pausadas, Tarefas atrasadas,
  Backlog), a tabela do Fora da programação e os cartões do "Não couberam" chegam num PEDAÇO (`/equipe/blocos`, o mesmo
  portão e `no-store`), pedido logo depois; enquanto não chega, "Carregando…" no lugar de cada um. A página leve nem faz
  a conta dos blocos;
- **o pedaço** é a MESMA conta da página inteira: cada parte dele é igual, byte a byte (com o recuo tirado), à da página
  inteira, com qualquer filtro; e não grava a linha da LGPD da coluna nem consome os avisos da página;
- **sem JavaScript** a página inteira continua vindo: o formulário leva `inteira=1` (o servidor decide pelo parâmetro) e
  a página leve manda o navegador sem JavaScript para ela (`<noscript>`);
- **o cartão sem repetição**: na página leve, o cartão do kanban não repete no HTML o que já está nele (o `title` igual
  ao texto, o `aria-label`, o `draggable`/`role`/`tabindex`, o `data-busca` que o navegador refaz e o selo de motivo
  vazio): o kanban leve é o inteiro MENOS exatamente isso. O que saiu volta no navegador (minha-equipe.js);
- **o q-dados sem repetição**: na página leve, os itens da janela vão em colunas (o nome de cada campo uma vez só, os
  textos que se repetem num dicionário), sem os campos que nenhuma janela lê e sem os itens do "Não couberam" (que
  chegam com o pedaço): decodificado, é igual ao da página inteira; o JS decodifica igual ao Python;
- **o Quadro do PCM não muda** (o mesmo kanban e o mesmo pcm-quadro.js).

Fixtures: as da Minha equipe (Ciclano Chefe é o Responsável O&M da Altair e da Brodowski 1). Nomes de mentira
(repositório público)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from test_campo_minha_equipe_01_12 import motivos  # noqa: F401  (fixture)
from test_campo_minha_equipe_30_11 import CICLANO, URL, pagina  # noqa: F401  (fixture)
from test_campo_minha_equipe_rodada3_01_12 import gestao_com_atrasadas  # noqa: F401  (fixture)
from test_campo_responsaveis import banco, tela  # noqa: F401  (fixtures)

import nexus.torres.campo as T
from nexus.campo import minha_equipe as ME
from nexus.torres.campo import minha_equipe_tela as MET

RAIZ = Path(__file__).resolve().parents[1]
JS_REGRA = RAIZ / "nexus" / "static" / "minha-equipe-filtro.js"
JS_PAGINA = RAIZ / "nexus" / "static" / "minha-equipe.js"
JS_QUADRO = RAIZ / "nexus" / "static" / "pcm-quadro.js"
JS_LISTA = RAIZ / "nexus" / "static" / "lista-sugestoes.js"
PEDACO = URL + "/blocos"
PARTES = ("nc", "pausadas", "atrasadas", "backlog", "fora")


@pytest.fixture(autouse=True)
def _copia_limpa(monkeypatch):
    """A cópia curta das tarefas sem usina do cadastro (o aviso do administrador) é uma por processo."""
    monkeypatch.setattr(MET, "_SEM_USINA", {"n": 0, "semana": "", "dia": None, "hora": ""}, raising=False)


def _get(c, caminho, **q):
    r = c.get(caminho, query_string=q)
    assert r.status_code == 200, r.status_code
    return r


def _leve(c, **q):
    return _get(c, URL, **q).get_data(as_text=True)


def _inteira(c, **q):
    return _get(c, URL, inteira="1", **q).get_data(as_text=True)


def _pedaco(c, **q):
    return _get(c, PEDACO, **q).get_data(as_text=True)


def _recuo(s: str) -> str:
    """O recuo entre as tags fora (a página leve e o pedaço saem sem ele: não muda o que a tela mostra)."""
    return re.sub(r">\s*\n\s*<", ">\n<", s)


def _parte(html: str, nome: str) -> str | None:
    m = re.search(r'<section\b[^>]*\bdata-me-parte="' + nome + r'"[^>]*>.*?</section>', html, re.S)
    return m.group(0) if m else None


def _kanban(html: str) -> str:
    """Do kanban até os blocos, sem o "Não couberam" (que na página leve é só o lugar dele)."""
    i = html.index('<section class="me-kanban"')
    s = html[i:html.index('<div class="me-blocos">', i)]
    return re.sub(r'<section\b[^>]*\bdata-me-parte="nc".*?</section>', "", s, flags=re.S).rstrip()


def _json(html: str, abre: str):
    return json.loads(html.split(abre, 1)[1].split("</script>", 1)[0])


def _tags(html, padrao):
    return re.findall(r"<[a-z]+\b[^>]*" + padrao + r"[^>]*>", html)


def _attr(tag, nome):
    m = re.search(r"\s" + nome + r'="([^"]*)"', tag)
    return m.group(1) if m else None


# ── 1. a página leve e o pedaço ─────────────────────────────────────────────────────────────────────────────────────
def test_a_pagina_leve_traz_o_kanban_e_deixa_os_blocos_para_o_pedaco(motivos, gestao_com_atrasadas, logado):
    r = _get(logado, URL, responsavel=CICLANO)
    assert r.headers["Cache-Control"] == "no-store"
    html = r.get_data(as_text=True)
    # o kanban, a coluna e o topo vêm; os blocos, o Fora e os cartões do "Não couberam", não
    assert html.count("data-cartao=") == 4 and "Onde a equipe está agora" in html
    for kind in ("pausada", "atrasada", "backlog", "fora", "pend"):
        assert f'data-me-f="{kind}"' not in html, kind
    assert "data-pend=" not in html and 'id="me-tipos"' not in html
    # no lugar de cada parte, "Carregando…" (nunca "nenhuma"), com o título dela
    for nome, titulo in (("nc", "Não couberam na semana"), ("pausadas", "OS pausadas"), ("atrasadas", "Tarefas atrasadas"),
                         ("backlog", "Backlog"), ("fora", "Fora da programação")):
        p = _parte(html, nome)
        assert p and titulo in p and "Carregando" in p and "data-me-carregando" in p, nome
        assert "Nenhuma" not in p, nome
    # o pedaço: a rota irmã, com o responsável e o filtro do endereço, pedida logo no começo da página
    url = "/t/campo/responsaveis/equipe/blocos?responsavel=Ciclano+Chefe"
    assert f'data-me-pedaco-url="{url}"' in html
    assert html.index("data-me-pedaco-url") < html.index('<section class="me-kanban"')
    # sem JavaScript, a página inteira (o servidor decide pelo parâmetro)
    assert re.search(r'<noscript><meta http-equiv="refresh" content="0; url=/t/campo/responsaveis/equipe\?responsavel='
                     r'Ciclano\+Chefe&amp;inteira=1">', html)
    form = html.split("data-me-filtros", 1)[1].split("</form>", 1)[0]
    assert '<input type="hidden" name="inteira" value="1">' in form


def test_o_pedaco_leva_o_filtro_do_endereco(pagina, logado):
    html = _leve(logado, responsavel=CICLANO, equipe="SP Norte 02", usina="Brodowski 1", q="19", pend="1", todos="1")
    url = re.search(r'data-me-pedaco-url="([^"]*)"', html).group(1).replace("&amp;", "&")
    assert url == ("/t/campo/responsaveis/equipe/blocos?responsavel=Ciclano+Chefe&equipe=SP+Norte+02&q=19&pend=1"
                   "&usina=Brodowski+1")


def test_a_pagina_leve_nao_faz_a_conta_dos_blocos(pagina, logado, monkeypatch):
    """A conta dos blocos e do Fora mora no pedaço: a página leve nem a chama (é ela que pesava)."""
    def nao_pode(*a, **k):
        raise AssertionError("a página leve fez a conta de um bloco")
    for alvo, nome in ((MET, "_radar"), (MET, "_fora"), (MET, "_ids_vigentes"), (ME, "pausadas"), (ME, "backlog"),
                       (ME, "tarefas_atrasadas")):
        monkeypatch.setattr(alvo, nome, nao_pode)
    html = _leve(logado, responsavel=CICLANO)
    assert html.count("data-cartao=") == 4 and "Não consegui ler" not in html


@pytest.mark.parametrize("q", [{}, {"equipe": "SP Norte 02"}, {"q": "fusível"}, {"usina": "Altair"},
                               {"equipe": "SP Norte 01", "q": "19"}, {"pend": "1"}, {"equipe": "Equipe Fantasma"}])
def test_o_pedaco_e_igual_a_pagina_inteira(motivos, gestao_com_atrasadas, logado, q):
    """Cada parte do pedaço é a da página inteira, com o mesmo filtro (as marcas, o `hidden`, os números, as voltas); a
    única diferença é a de propósito: a volta do "Voltar para a programação" da página inteira (a sem JavaScript) leva o
    `inteira`, e a do pedaço (o da página leve), não."""
    inteira, pedaco = _inteira(logado, responsavel=CICLANO, **q), _pedaco(logado, responsavel=CICLANO, **q)
    assert '<input type="hidden" name="v_inteira" value="1">' in inteira and "v_inteira" not in pedaco
    inteira = inteira.replace('<input type="hidden" name="v_inteira" value="1">', "")
    for nome in PARTES:
        a, b = _parte(inteira, nome), _parte(pedaco, nome)
        assert a is not None and b is not None, nome
        assert _recuo(b) == _recuo(a), nome
    # a lista de tipos do Backlog vem com ele
    assert _json(pedaco, 'id="me-tipos">') == _json(inteira, 'id="me-tipos">')


def test_o_pedaco_tem_o_portao_e_nao_mexe_no_que_e_da_pagina(app, motivos, gestao_com_atrasadas, logado, monkeypatch):
    r = _get(logado, PEDACO, responsavel=CICLANO)
    assert r.headers["Cache-Control"] == "no-store"
    # nem a coluna (a linha da LGPD é da página), nem o aviso do "Voltar" que a página mostra
    with logado.session_transaction() as s:
        s[MET.AVISO_FORA] = {"ok": "Motivo tirado da OS 19540.", "erro": ""}
    _pedaco(logado, responsavel=CICLANO)
    with logado.session_transaction() as s:
        assert s.get(MET.AVISO_FORA) == {"ok": "Motivo tirado da OS 19540.", "erro": ""}
    # o nome que não é de responsável: 404 (a página diz no bloco que não conseguiu ler)
    for pedido in ({"responsavel": "Fulano"}, {"responsavel": "*"}, {}):
        assert logado.get(PEDACO, query_string=pedido).status_code == 404, pedido
    # o cliente nunca: o mesmo que a página (o portão do cliente)
    with logado.session_transaction() as s:
        s["via"] = "cliente"
    pag = logado.get(URL, query_string={"responsavel": CICLANO}).status_code
    assert pag != 200 and logado.get(PEDACO, query_string={"responsavel": CICLANO}).status_code == pag


def test_o_pedaco_nao_pede_a_posicao_dos_tecnicos(pagina, logado):
    """A posição dos técnicos (e a linha da LGPD que vai antes dela) é da página e da releitura da coluna: o pedaço não a
    pede (o fixture `pagina` guarda as pessoas pedidas)."""
    _pedaco(logado, responsavel=CICLANO)
    assert pagina == []
    _leve(logado, responsavel=CICLANO)
    assert pagina == [91]


def test_o_portao_do_pedaco_e_o_da_visao_do_responsavel(app, pagina, monkeypatch):
    from nexus.auth import setor_telas as ST
    app.config["NEXUS_ACESSO_POR_SETOR"] = "1"
    c = app.test_client()
    with c.session_transaction() as s:
        s["logado"], s["admin"] = True, False
        s["usuario"] = {"email": "pessoa.teste@exemplo.test", "nome": "Pessoa Teste", "perfil": ""}

    def com(telas):
        return lambda: {"tudo": False, "telas": set(telas), "setor": {"id": 99, "nome": "Outro"}, "erro": ""}
    monkeypatch.setattr(ST, "acesso", com({"cos/ocorrencias"}))
    assert c.get(PEDACO, query_string={"responsavel": CICLANO}).status_code == 403
    monkeypatch.setattr(ST, "acesso", com({"campo/responsaveis"}))
    assert c.get(PEDACO, query_string={"responsavel": CICLANO}).status_code == 200


def test_a_pagina_leve_e_o_pedaco_nao_leem_o_fracttal(pagina, logado, monkeypatch):
    from nexus.cadastro import fracttal_pessoal
    chamadas = []

    def nao_pode(*a, **k):
        chamadas.append(a)
        raise RuntimeError("leu o Fracttal")
    monkeypatch.setattr(fracttal_pessoal, "ler_pessoal", nao_pode)
    monkeypatch.setattr(T, "_verificacao_das", nao_pode)
    assert _leve(logado, responsavel=CICLANO).count("data-cartao=") == 4
    assert "OS 19533" in _pedaco(logado, responsavel=CICLANO)
    assert chamadas == []


# ── 2. sem JavaScript: a página inteira ─────────────────────────────────────────────────────────────────────────────
def test_sem_javascript_a_pagina_inteira(motivos, gestao_com_atrasadas, logado):
    html = _inteira(logado, responsavel=CICLANO, equipe="SP Norte 01")
    # tudo na página, como antes; nada de pedaço
    for kind in ("pausada", "atrasada", "backlog", "fora", "pend"):
        assert f'data-me-f="{kind}"' in html, kind
    assert "data-me-pedaco-url" not in html and "<noscript><meta" not in html and "data-me-carregando" not in html
    # o formulário segue pedindo a inteira, e as voltas e o "mostrar todas" também
    form = html.split("data-me-filtros", 1)[1].split("</form>", 1)[0]
    assert '<input type="hidden" name="inteira" value="1">' in form
    voltas = re.findall(r"<form\b[^>]*data-me-volta[^>]*>(.*?)</form>", html, re.S)
    assert voltas and all('name="v_inteira" value="1"' in f for f in voltas if 'name="item"' in f)
    assert "inteira=1" in re.search(r'<a class="q-mais"[^>]*href="([^"]*)"', html).group(1)
    # o cartão inteiro, com tudo o que tinha
    c = _tags(html, r'\sdata-cartao="')[0]
    assert 'draggable="true" role="button" tabindex="0"' in c and "aria-label=\"Abrir a OS" in c and "data-busca=" in c


def test_a_volta_do_voltar_mantem_a_pagina_inteira(motivos, logado):
    """Sem JavaScript, o "Voltar para a programação" volta para a página inteira (o formulário leva `v_inteira`)."""
    fora = _parte(_inteira(logado, responsavel=CICLANO), "fora")
    item = re.search(r'name="item" value="([^"]+)"', fora.split("OS 19540", 1)[1]).group(1)
    r = logado.post(URL + "/fora/voltar", data={"item": item, "responsavel": CICLANO, "v_equipe": "SP Norte 01",
                                                "v_inteira": "1"})
    assert r.status_code == 303
    assert "inteira=1" in r.headers["Location"] and "equipe=SP+Norte+01" in r.headers["Location"]


def test_o_voltar_da_pagina_leve_volta_para_ela(motivos, logado):
    """Com JavaScript, o "Voltar para a programação" sai do pedaço (sem `v_inteira`) e volta para a página leve: ela dá o
    aviso no topo (o pedaço não o consome) e o pedaço seguinte já não traz a tarefa."""
    fora = _parte(_pedaco(logado, responsavel=CICLANO), "fora")
    assert "v_inteira" not in fora
    item = re.search(r'name="item" value="([^"]+)"', fora.split("OS 19540", 1)[1]).group(1)
    r = logado.post(URL + "/fora/voltar", data={"item": item, "responsavel": CICLANO, "v_equipe": "SP Norte 01"})
    assert r.status_code == 303 and "inteira" not in r.headers["Location"]
    leve = logado.get(r.headers["Location"]).get_data(as_text=True)
    assert "Motivo tirado da OS 19540." in leve and "data-me-pedaco-url" in leve
    fora = _parte(_pedaco(logado, responsavel=CICLANO, equipe="SP Norte 01"), "fora")
    assert "OS 19540" not in fora and "Motivo tirado" not in fora


# ── 3. o cartão do kanban sem repetição ─────────────────────────────────────────────────────────────────────────────
def _sem_a_repeticao(kanban: str, refeitas: set[str]) -> str:
    """O kanban inteiro menos o que a página leve deixa de repetir: o `title` igual ao texto (usina, equipe, tarefa), o
    `aria-label`/`draggable`/`role`/`tabindex` do cartão, o selo de motivo vazio e o `data-busca` refeito pelo navegador."""
    def cartao(m):
        tag = m.group(0)
        i = _attr(tag, "data-cartao")
        tag = re.sub(r' draggable="true" role="button" tabindex="0"\s+aria-label="[^"]*"', "", tag)
        if i in refeitas:
            tag = re.sub(r' data-busca="[^"]*"', "", tag)
        return tag
    s = re.sub(r'<div class="q-cartao [^>]*\bdata-cartao="[^>]*>', cartao, kanban)
    s = re.sub(r'(<div class="q-c-(?:usina|eq|tarefa)") title="[^"]*"', r"\1", s)
    # o "mostrar todas" da página inteira (a sem JavaScript) a mantém; o da leve é do JavaScript
    s = s.replace("&amp;inteira=1&amp;", "&amp;")
    return s.replace('<span class="q-c-mp" data-mp-slot hidden></span>', "")


@pytest.mark.parametrize("q", [{}, {"equipe": "SP Norte 02"}, {"q": "fusível"}, {"usina": "Altair", "todos": "1"}])
def test_o_kanban_leve_e_o_inteiro_sem_a_repeticao(motivos, logado, q):
    leve, inteira = _leve(logado, responsavel=CICLANO, **q), _inteira(logado, responsavel=CICLANO, **q)
    kl = _kanban(leve)
    refeitas = {_attr(t, "data-cartao") for t in _tags(kl, r'\sdata-cartao="') if "data-busca=" not in t}
    assert refeitas, "nenhuma busca ficou para o navegador refazer"
    assert _recuo(kl) == _recuo(_sem_a_repeticao(_kanban(inteira), refeitas))
    # o que saiu do HTML o navegador refaz igual: a busca de cada cartão, das partes que ele já tem (o item da janela, o
    # número da OS e o texto da usina do cadastro)
    cfg = _json(leve, 'id="me-filtro">')
    itens = ME.itens_de(_json(leve, 'id="q-dados">'))
    for t in _tags(inteira, r'\sdata-cartao="'):
        i = _attr(t, "data-cartao")
        if i in refeitas:
            it = itens[int(i)]
            refeita = ME.busca_do_item(it, cfg["usinas_busca"][_attr(t, "data-usina-id")])
            assert refeita == _attr(t, "data-busca").replace("&amp;", "&"), i


def test_o_quadro_do_pcm_segue_com_o_cartao_inteiro(app, logado, tmp_path, monkeypatch):
    from datetime import date

    from test_pcm_quadro import _banco

    from nexus.pcm import quadro as Q
    monkeypatch.setattr(Q, "hoje", lambda: date(2026, 10, 7))
    app.config.update(NEXUS_PCM_FONTE=str(_banco(tmp_path)), NEXUS_PCM_TRABALHO=str(tmp_path / "trab"))
    html = logado.get("/t/pcm/quadro").get_data(as_text=True)
    cartoes = _tags(html, r'\sdata-cartao="')
    assert cartoes and all('draggable="true" role="button" tabindex="0"' in c and 'aria-label="Abrir a OS' in c
                           for c in cartoes)
    assert '<span class="q-c-mp" data-mp-slot hidden></span>' in html and '<div class="q-c-usina" title="' in html
    dados = _json(html, 'id="q-dados">')
    assert isinstance(dados["itens"], list) and "campos" not in dados
    assert "data-me-pedaco" not in html and "data-me-f=" not in html


# ── 4. o q-dados sem repetição ──────────────────────────────────────────────────────────────────────────────────────
def _sem_uso(x: dict) -> dict:
    return {k: v for k, v in x.items() if k not in ME.CAMPOS_SEM_USO}


def test_o_q_dados_leve_e_o_inteiro_em_colunas(motivos, logado):
    leve, inteira = _leve(logado, responsavel=CICLANO), _inteira(logado, responsavel=CICLANO)
    dl, di = _json(leve, 'id="q-dados">'), _json(inteira, 'id="q-dados">')
    assert "itens" not in dl and {"campos", "linhas", "dic", "dic_campos"} <= set(dl)
    # o resto do dado da janela é o mesmo
    assert {k: v for k, v in dl.items() if k not in ("campos", "linhas", "dic", "dic_campos")} == \
        {k: v for k, v in di.items() if k != "itens"}
    # os itens dos cartões do kanban, iguais; os do "Não couberam" vêm com o pedaço
    nos_cartoes = {int(_attr(t, "data-cartao")) for t in _tags(inteira, r'\sdata-cartao="')}
    itens = ME.itens_de(dl)
    assert len(itens) == max(nos_cartoes) + 1
    for i in nos_cartoes:
        assert itens[i] == _sem_uso(di["itens"][i]), i
    pend = {int(_attr(t, "data-pend")) for t in _tags(inteira, r'\sdata-pend="')}
    assert pend and all(i >= len(itens) or itens[i] == {} for i in pend)
    # o pacote do pedaço: os itens do "Não couberam", na ordem dos cartões dele, e as tarefas das OS deles
    pedaco = _pedaco(logado, responsavel=CICLANO)
    pac = _json(pedaco, "data-me-q-itens>")
    assert sorted(pac["idx"]) == sorted(pend)
    for i, x in zip(pac["idx"], ME.itens_de(pac["itens"])):
        assert x == _sem_uso(di["itens"][i]), i
    assert all(di["oss"][o] == v for o, v in pac["oss"].items())


def test_os_itens_compactos_voltam_iguais():
    itens = [{"os": "1", "t": "Troca <do> fusível & 'cabo'", "tp": "Corretiva", "tc": "corretiva", "rol": 2, "rep": True,
              "desl": 0.5, "tl": [{"w": "S40", "st": "Pausada", "v": 1, "ativa": False}], "mp": {"n": "Chuva", "tira": True},
              "sp": "x", "termo": "y", "par": "z", "etq": "e", "nova": "n"},
             {"os": "1", "t": "", "tp": "Corretiva", "tc": "corretiva", "cod": "ABC-1"},
             None,
             {"os": "22", "t": "Inspeção", "tp": "Preventiva", "tc": "preventiva", "rel": "texto\nlongo", "pend": True},
             {"os": "3", "t": "Inspeção", "tp": "MPA", "tc": "corretiva", "h": "7 h"}]
    c = ME.itens_compactos(itens)
    assert "sp" not in c["campos"] and "nova" not in c["campos"]
    assert ME.itens_de(c) == [_sem_uso(x) if x else {} for x in itens]
    # o texto repetido vai uma vez só, no dicionário
    txt = json.dumps(c, ensure_ascii=False)
    assert txt.count('"Corretiva"') == 1 and txt.count('"Inspeção"') == 1
    # vazio
    assert ME.itens_de(ME.itens_compactos([])) == []


def test_o_json_na_pagina_nao_fecha_o_script():
    s = ME.json_na_pagina({"t": "</script><b>&'", "u": "ação"})
    assert "</script>" not in s and "<" not in s and ">" not in s and "&" not in s and "'" not in s
    assert "ação" in s and ", " not in s and ": " not in s
    assert json.loads(s) == {"t": "</script><b>&'", "u": "ação"}


# ── 5. o JS faz o mesmo que o Python ───────────────────────────────────────────────────────────────────────────────
DECODIFICAR = r"""
require(process.argv[1]);
const Q = globalThis.QuadroLinha;
const F = require(process.argv[2]);
const c = JSON.parse(process.argv[3]);
process.stdout.write(JSON.stringify({
  itens: c.compactos.map(function (x) { return Q.itensDe(x); }),
  busca: c.partes.map(function (p) { return F.buscaDe(p); })
}));
"""

PARTES_BUSCA = [["19533", "Thopen - Altair 1 - SP", "Tarefa 19533", "SP Norte 01", "THPN-ALT100-INVR1"],
                ["19600", "thopen - altair 1 - sp", "Troca do fusível", "", None],
                ["", "  Usina   Nova ", "ﬁbra\tótica", "SP  Norte 02 ", ""], ["1", None, None, None, None],
                ["2", "São João · 2", "TÉCNICO\nde\x1ccampo", "emoji 🌞", " x y"], ["", "", "", "", ""],
                ["3", "ÇÃÕ ü", "x" * 200, "a - b", "c-d"]]


@pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
def test_o_js_decodifica_e_refaz_a_busca_como_o_python(motivos, logado):
    leve = _leve(logado, responsavel=CICLANO)
    compactos = [_json(leve, 'id="q-dados">'), _json(_pedaco(logado, responsavel=CICLANO), "data-me-q-itens>")["itens"],
                 ME.itens_compactos([{"os": "9", "t": "a", "rel": "x<y"}, None, {"os": "9", "t": "a", "rol": 3}])]
    cena = {"compactos": compactos, "partes": PARTES_BUSCA}
    r = subprocess.run(["node", "-e", DECODIFICAR, str(JS_QUADRO), str(JS_REGRA), json.dumps(cena)],
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    js = json.loads(r.stdout)
    assert js["itens"] == [ME.itens_de(x) for x in compactos]
    assert js["busca"] == [ME._busca(*p) for p in PARTES_BUSCA]


def test_o_js_pede_o_pedaco_e_aplica_o_filtro_de_agora():
    """O que o navegador faz (a prova da tela é no Edge sem janela): pede o pedaço logo no começo (sem cópia), põe cada
    parte no lugar dela, liga os cartões do "Não couberam" na janela e na fila do Quadro, liga o campo do tipo do Backlog
    sem fechar a lista aberta, aplica o filtro de AGORA e, se falhar, diz no bloco (nunca "nenhuma")."""
    js = JS_PAGINA.read_text(encoding="utf-8")
    assert "data-me-pedaco-url" in js and "no-store" in js and "data-me-parte" in js
    assert "QuadroPagina" in js and "ligarPendentes" in js and "listaSugestoesLigar" in js
    assert "Não consegui ler" in js and "data-me-pedaco" in js and "aplicar(false)" in js
    assert "buscaDe" in js and "usinas_busca" in js and "aria-label" in js
    assert "inteira" in js                     # o endereço que o filtro escreve não leva a página inteira
    quadro = JS_QUADRO.read_text(encoding="utf-8")
    assert "QuadroPagina" in quadro and "itensDe" in quadro and "ligarPendentes" in quadro
    lista = JS_LISTA.read_text(encoding="utf-8")
    assert "listaSugestoesLigar" in lista
