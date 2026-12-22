"""A aba Inventário do PCM (26/10/2026, Levi): a lista das contagens que o técnico enviou pelo App, a contagem aberta com o
Sistema (o saldo do Fracttal lido na hora) × Contado × Δ × Situação, os seis grupos da confirmação e a revisão (tirar uma peça
do lote, corrigir o número, pedir a recontagem), que só o setor PCM faz. Desenho:
docs/superpowers/specs/2026-10-26-inventario-almoxarifado-design.md (seção 4.2). O banco é o falso do Campo, o livro do
inventário é um arquivo local e o Fracttal é o `EstoqueFalso`: nada vai à rede. Dado de mentira, sem nome de gente."""
import re
import time
from datetime import timedelta, timezone
from html import unescape
from pathlib import Path

import pytest
from estoque_falso import EstoqueFalso
from test_campo_visao import CHAVE, _aba, banco  # noqa: F401  (banco é fixture)
from test_pcm_almoxarifado import _semear as _semear_almox
from test_pcm_inventario_leitura import _de_hoje, _ev, _gravar, _iso, _linha, _publicar, inv  # noqa: F401  (inv é fixture)
from test_pcm_publicar import _no_setor
from test_setor_telas import ANA, _como, setores  # noqa: F401  (setores é fixture)

from nexus.campo import visao
from nexus.cadastro.ligacao_campo import codigo_da_pessoa
from nexus.dados import almoxarifado as A
from nexus.dados import fato_inventario as F
from nexus.pcm.inventario import estoque as E
from nexus.pcm.inventario import leitura as L
from nexus.cadastro import setor_ids as SID

LISTA = "/t/pcm/pecas/inventario"
RAIZ = Path(__file__).resolve().parent.parent
EMAIL = "supervisora@exemplo.test"            # a ficha 92 do cadastro do `banco`: o pessoa_id sai do e-mail pelo HMAC


def _cenario(api, hoje=False, mais=()):
    """Uma contagem (C-1) no almoxarifado 10 (a Altair), com uma peça de cada situação:
    501 sobe (10 → 12), 502 desce (5 → 3), 503 zera (4 → 0), 504 igual (7), 505 em branco, 506 com contado negativo,
    507 genérico por identificar, um achado fora do catálogo, 508 nunca ligada ao almoxarifado (→ 3) e 509 ligada com o
    saldo vazio no Fracttal (→ 2). `hoje`: o livro como o App de hoje (v321) o publica, sem as cinco colunas novas da revisão
    de 30/10/2026 (o App que não lê os pedidos de recontagem nem manda as fotos). `mais`: outras linhas no mesmo livro (outra
    contagem)."""
    linhas = [_linha("C-1", "L1", "501", "12"), _linha("C-1", "L2", "502", "3"), _linha("C-1", "L3", "503", "0"),
              _linha("C-1", "L4", "504", "7"), _linha("C-1", "L5", "505", ""), _linha("C-1", "L6", "506", "-2"),
              _linha("C-1", "L7", "507", "4", tipo="identificar", **{"Identificado como": "501"}),
              _linha("C-1", "L8", "", "2", tipo="fora_do_catalogo", Descrição="peça sem etiqueta, caixa azul"),
              _linha("C-1", "L9", "508", "3"), _linha("C-1", "L10", "509", "2")] + list(mais)
    _publicar(api, *(_de_hoje(*linhas) if hoje else linhas))
    itens = [{"ID do item": str(i), "Código": f"SP-{i}", "Nome": nome, "Unidade": un, "Família": "Teste", "Avariado": "Não",
              "Ferramenta": "Não", "Início do ciclo": "x", "Lido": "Sim"}
             for i, nome, un in ((501, "Fusível 10A", "UNIDADE"), (502, "Cabo 6 mm", "METRO"), (503, "Relé", "UNIDADE"),
                                 (504, "Disjuntor", "UNIDADE"), (505, "Terminal", "UNIDADE"), (506, "Conector", "UNIDADE"),
                                 (507, "Genérico de proteção", "UNIDADE"), (508, "Chave seccionadora", "UNIDADE"),
                                 (509, "Sensor", "UNIDADE"))]
    _aba(api, A.LIVRO_ITENS, A.ABA_ITENS, itens)
    _aba(api, A.LIVRO_SALDO, A.ABA_SALDO, [{"ID do item": "501", "Código": "SP-501", "ID do almoxarifado": "10",
                                            "Almoxarifado": "Almoxarifado Altair", "Início do ciclo": "x",
                                            "Local do almoxarifado": "// Thopen/ Thopen - Altair 1 - SP/", "Saldo": "10",
                                            "Mínimo": "2"}])
    visao.limpar()


def _estoque(**mais):
    return EstoqueFalso({"10": {"501": {"saldo": 10, "codigo": "SP-501"}, "502": 5, "503": 4, "504": 7, "505": 9, "506": 3,
                                 "507": 20, "509": {"saldo": None}}}, **mais)


@pytest.fixture
def falso(monkeypatch):
    """O `EstoqueFalso` no lugar do `estoque_da_sessao` (que, de verdade, abre o login do Fracttal de quem está no pedido)."""
    f = _estoque()
    monkeypatch.setattr(E, "estoque_da_sessao", lambda app: f)
    return f


def _via(c, via="microsoft"):
    """De onde nasceu a sessão do Nexus. A que nasceu do login do Fracttal (`via="fracttal"`) acaba junto com o dele: nos pedidos
    de /os o portão confere o cookie `os_sessao` e, sem o JWT, encerra a sessão (`nexus.auth._fim_do_fracttal`). Os testes da
    ponte sem o cookie usam a da Microsoft, que não cai com a do Fracttal e é a que de fato chega ao "entre pelo Fracttal"."""
    with c.session_transaction() as s:
        s["via"] = via
        if via == "microsoft":
            s["ms_ate"] = time.time() + 3600
    return c


def _pcm(app, monkeypatch, email=EMAIL, setor=SID.PCM, via="microsoft"):
    """Uma pessoa do setor `setor`, entrando com o e-mail de uma ficha do cadastro (o pessoa_id sai dela)."""
    _no_setor(monkeypatch, setor)
    return _via(_como(app, email), via)


def _grupos(html):
    """{grupo: n} dos seis grupos da confirmação, pelo que a página diz de cada um."""
    return {g: int(n) for g, n in re.findall(r'data-grupo="(\w+)" data-n="(\d+)"', html)}


def _eventos(app):
    return F.ler(app.config, forcar=True)[F.ABA_EVENTO]


def _revisar(c, corpo, contagem="C-1"):
    return c.post(f"{LISTA}/{contagem}/revisar", json=corpo)


LOTE = "/os/_nexus/inventario/{}/lote"


def _lote(c, contagem="C-1"):
    """O pedaço da contagem que depende do Fracttal, pela ponte (o único lugar onde o login do Fracttal chega)."""
    return c.get(LOTE.format(contagem))


# ── a lista e a contagem ─────────────────────────────────────────────────────────────────────────────────────────────────
def test_lista_e_contagem(app, inv, falso, monkeypatch):
    """A lista mostra a contagem com o almoxarifado, a usina e as contas. A PÁGINA da contagem mostra o contado e NÃO lê o
    Fracttal (o login dele só chega nas rotas de /os); o Sistema vem pela ponte, lido na hora (uma leitura só), e as dez peças
    caem nos seis grupos com os números certos."""
    _cenario(inv)
    c = _pcm(app, monkeypatch)
    html = c.get(LISTA).get_data(as_text=True)
    assert "Almoxarifado Altair" in html and "Altair" in html and f"{LISTA}/C-1" in html
    assert ">Nova<" in html and 'Contagens recebidas (<span data-fl-conta="ct-f">1</span>)' in html
    # a página: o contado, e o lugar onde a ponte põe o resto
    r = c.get(f"{LISTA}/C-1")
    pagina = r.get_data(as_text=True)
    assert r.status_code == 200 and falso.chamadas == []
    assert 'data-url="/os/_nexus/inventario/C-1/lote"' in pagina and "lendo o saldo do Fracttal…" in pagina
    assert "data-grupo" not in pagina and ">Sistema</th>" not in pagina and "Gravar" not in pagina
    assert "Fusível 10A" in pagina and re.search(r'data-item="501".*?>12<', pagina, re.S)
    # o pedaço que depende do Fracttal, pela ponte
    r = _lote(c)
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and falso.chamadas == ["ler"] and "<html" not in html
    assert r.headers["Cache-Control"] == "no-store"
    assert _grupos(html) == {"para_cima": 3, "para_baixo": 1, "zerar": 1, "sem_alteracao": 1, "nao_tocada": 2, "curadoria": 2}
    assert "Gravar 5 alterações" in html
    # o zerar abre já aberto e destacado; os outros começam fechados
    assert re.search(r'<details[^>]*data-grupo="zerar"[^>]*\bopen\b', html)
    assert not re.search(r'<details[^>]*data-grupo="para_cima"[^>]*\bopen\b', html)
    assert "inv-grupo--zerar" in html
    # Sistema × Contado × Δ × Situação, com o código e o nome da peça
    for cabeca in ("Sistema", "Contado", "Δ", "Situação"):
        assert f">{cabeca}</th>" in html
    linha = {m.group(1): m.group(0) for m in re.finditer(r'<tr[^>]*data-item="(\d+)".*?</tr>', html, re.S)}
    assert set(linha) == {"501", "502", "503", "504", "505", "506", "507", "508", "509"}
    assert "Fusível 10A" in linha["501"] and "+2" in linha["501"] and "10" in linha["501"] and "12" in linha["501"]
    assert "-2" in linha["502"] and "-4" in linha["503"]
    assert "contado inválido" in linha["506"] and "em branco" in linha["505"]
    # o saldo que o Fracttal não disse: o Δ não inventa um "+2" contra um 0 que ninguém viu (a nota diz que vale 0 na conta)
    assert "saldo não informado" in linha["509"] and "não informado</span>" in linha["509"]
    assert re.search(r'data-r="Δ"[^>]*><span class="alm-v">—<', linha["509"]) and "inv-delta--mais" not in linha["509"]
    # a peça nunca ligada ao almoxarifado: o Sistema diz que não está ligada, em vez de um "0" pelado
    assert "não ligada (0)" in linha["508"] and "não ligada ao almoxarifado" in linha["508"]
    assert "entre pelo Fracttal" not in html
    # o botão grava (Task 7): ligado, pela ponte do Fracttal (/os/_nexus), com o N que a tela mostrou
    assert re.search(r'<button[^>]*\bdata-gravar="/os/_nexus/inventario/C-1/gravar"[^>]*>\s*Gravar 5 alterações', html)


def test_o_lote_no_desenho_do_mockup(app, inv, monkeypatch):
    """O pedaço da ponte no desenho do mockup do Spare Parts (Levi, 27/10/2026): a coluna Crit. pela criticidade que o
    `Estoque.ler` traz (o quadradinho com o nível; sem ela, "–"); a cobertura e as maiores divergências num bloco que a página
    leva para a etapa Contagem (com o número de divergentes); a busca e o filtro por situação do filtro-local.js; o "Revisar
    lote" que abre os seis grupos (escondidos até lá), com o zerar e o "não será tocada" abertos; e o resumo do rodapé (as
    alterações em lotes de até 50, as que não serão tocadas e as da curadoria)."""
    _cenario(inv)
    f = EstoqueFalso({"10": {"501": {"saldo": 10, "codigo": "SP-501", "criticidade": "1.Crítico"},
                             "502": {"saldo": 5, "criticidade": "2.Necessário"}, "503": {"saldo": 4, "criticidade": "7.Outro"},
                             "504": 7, "505": 9, "506": 3, "507": 20, "509": {"saldo": None}}})
    monkeypatch.setattr(E, "estoque_da_sessao", lambda app_: f)
    html = _lote(_pcm(app, monkeypatch)).get_data(as_text=True)
    assert "<th><abbr" in html and ">Crit.</abbr></th>" in html
    linha = {m.group(1): m.group(0) for m in re.finditer(r'<tr[^>]*data-item="(\d+)".*?</tr>', html, re.S)}
    assert re.search(r'class="inv-crit inv-crit--1" title="Crítico">1<', linha["501"])
    assert "inv-crit--2" in linha["502"] and 'inv-crit--4" title="Outro">7<' in linha["503"]   # do 4 em diante, neutro
    assert 'title="sem criticidade no Fracttal">–<' in linha["504"] and "inv-crit" not in linha["504"]
    # as colunas na ordem do mockup, e cada linha com o que o filtro olha
    cab = re.findall(r"<th[^>]*>(.*?)</th>", html.split('id="inv-lote-f"')[1].split("</thead>")[0])
    # a 1ª é a caixa de "marcar todas" (a recontagem só das marcadas, 30/10/2026), sem texto: o nome dela é o aria-label
    assert [re.sub(r"<[^>]+>", "", x) for x in cab] == ["", "Código", "Peça", "Crit.", "Sistema", "Contado", "Δ", "Situação"]
    assert 'data-f-situacao="para_cima"' in linha["501"] and 'data-f-situacao="zerar"' in linha["503"]
    assert 'data-f-busca="sp-501 fusivel 10a para cima critico"' in linha["501"]
    assert re.search(r'<form[^>]*id="inv-lote-f"[^>]*data-filtro-local', html) and 'name="situacao"' in html
    assert re.search(r'<option value="zerar" data-rotulo="Zerar o estoque">Zerar o estoque \(1\)', html)
    # a etapa Contagem: a cobertura e as divergências, num bloco à parte, com o número de divergentes (as 5 que gravam)
    bloco = re.search(r'<div[^>]*data-ponte-para="contagem"[^>]*>', html).group(0)
    assert 'data-divergentes="5"' in bloco and "Cobertura do inventário" in html and "% contado" in html
    divergencias = html.split('data-ponte-para="contagem"')[1].split('class="inv-tiles')[0]
    assert divergencias.index("Relé") < divergencias.index("Fusível 10A")         # a maior Δ primeiro (-4 antes de +2)
    assert "data-item" not in divergencias                                       # a linha da peça é só a da tabela
    # o "Revisar lote" abre a confirmação, escondida até lá; o zerar e o "não será tocada" abrem abertos
    assert re.search(r'<button[^>]*data-revisar-lote[^>]*aria-expanded="false"', html)
    assert re.search(r'<div class="inv-confirma"[^>]*data-confirma hidden', html)
    for g in ("zerar", "nao_tocada"):
        assert re.search(rf'<details[^>]*data-grupo="{g}"[^>]*\bopen\b', html), g
    for g in ("para_cima", "para_baixo", "sem_alteracao", "curadoria"):
        assert not re.search(rf'<details[^>]*data-grupo="{g}"[^>]*\bopen\b', html), g
    assert "grava · atenção" in html.split('data-grupo="zerar"')[1].split("</summary>")[0]
    resumo = re.sub(r"\s+", " ", re.search(r'<p class="inv-confirma-resumo">(.*?)</p>', html, re.S).group(1))
    assert "<b>5 alterações</b> em 1 lote de até 50" in resumo and "2 peças não serão tocadas" in resumo
    assert "2 ficam na curadoria" in resumo and "no seu login do Fracttal" in resumo


def test_a_contagem_nas_quatro_etapas(app, inv, falso, monkeypatch):
    """A página da contagem no desenho do mockup: a barra das quatro etapas (o tablist, com a etapa aberta pelo estado da
    contagem e a marca "agora"), as quatro telas, e a etapa Auditoria só com os eventos desta contagem. A etapa que espera o PCM
    é a Aprovação para quem lê o saldo; para os outros setores, a Contagem; a gravada abre na Auditoria."""
    _publicar(inv, _linha("C-1", "L1", "501", "12"), _linha("C-1", "L2", "502", "3"),
              _linha("C-2", "M1", "501", "3", almox="11"))
    F.acrescentar(app.config, F.ABA_EVENTO, [
        {"tipo": "peca_tirada", "contagem_id": "C-1", "id_almoxarifado": "10", "id_item": "502", "pessoa_hmac": "a" * 24},
        {"tipo": "aprovada", "contagem_id": "C-2", "id_almoxarifado": "11", "id_item": "501", "pessoa_hmac": "a" * 24},
        {"tipo": "peca_gravada", "contagem_id": "C-2", "id_almoxarifado": "11", "id_item": "501", "pessoa_hmac": "a" * 24}])
    c = _pcm(app, monkeypatch)
    html = c.get(f"{LISTA}/C-1").get_data(as_text=True)
    nav = re.search(r'<nav class="inv-fluxo" role="tablist".*?</nav>', html, re.S).group(0)
    abas = re.findall(r'<button type="button" role="tab" id="inv-etapa-(\w+)" aria-controls="inv-tela-\1" '
                      r'aria-selected="(true|false)"', nav)
    assert abas == [("contagem", "false"), ("aprovacao", "true"), ("gravacao", "false"), ("auditoria", "false")]
    assert re.findall(r"<b>(.*?)</b>", nav) == ["1 · Contagem", "2 · Aprovação", "3 · Gravação", "4 · Auditoria"]
    assert nav.count("inv-fluxo-agora") == 1 and re.search(r'data-etapa="aprovacao">.*?inv-fluxo-agora', nav, re.S)
    for t in ("contagem", "aprovacao", "gravacao", "auditoria"):
        assert re.search(rf'<section class="inv-tela" id="inv-tela-{t}" role="tabpanel" aria-labelledby="inv-etapa-{t}"'
                         + ("" if t == "aprovacao" else " hidden"), html), t
    # a etapa Auditoria: só o evento desta contagem (os da C-2 ficam fora), sem a coluna "Onde"
    etapa = html.split('id="inv-tela-auditoria"')[1]
    assert etapa.count("data-fl-linha ") == 1 and 'data-f-tipo="peca_tirada"' in etapa and ">Onde</th>" not in etapa
    assert "filtro-local.js" in html and "data-filtro-local" in etapa
    assert "Nada foi gravado no Fracttal ainda" in html and "estado.json" not in html
    # o outro setor (sem o saldo): a etapa aberta é a Contagem
    outro = _pcm(app, monkeypatch, setor=SID.PERFORMANCE).get(f"{LISTA}/C-1").get_data(as_text=True)
    assert re.search(r'id="inv-etapa-contagem" aria-controls="inv-tela-contagem" aria-selected="true"', outro)
    # a gravada abre na Auditoria, sem buscar o lote na ponte
    gravada = c.get(f"{LISTA}/C-2").get_data(as_text=True)
    assert re.search(r'id="inv-etapa-auditoria" aria-controls="inv-tela-auditoria" aria-selected="true"', gravada)
    assert "data-lote" not in gravada and gravada.split('id="inv-tela-auditoria"')[1].count("data-fl-linha ") == 2


def test_a_curadoria_aberta_avisa_e_nao_bloqueia(app, inv, falso, monkeypatch):
    """O achado por decidir e o genérico por identificar avisam, dizendo que decidir depois soma ao contado da peça escolhida;
    a aprovação (o "Gravar N") não é barrada (o desenho 4.2 põe a curadoria como um dos seis grupos, que não mexe)."""
    _cenario(inv)
    c = _pcm(app, monkeypatch)
    html = c.get(f"{LISTA}/C-1").get_data(as_text=True)
    assert "1 achado por decidir na curadoria; decidir depois soma ao contado da peça escolhida" in html
    assert "genérico SP-507" in html and "decidir depois soma ao contado da peça escolhida" in html
    assert "peça sem etiqueta, caixa azul" in _lote(c).get_data(as_text=True)
    assert "Gravar 5 alterações" in _lote(c).get_data(as_text=True)


def test_a_curadoria_ja_decidida_nao_avisa_mais(app, inv, falso, monkeypatch):
    _cenario(inv)
    F.acrescentar(app.config, F.ABA_CURADORIA, [
        {"contagem_id": "C-1", "chave_linha": "L8", "decisao": "e_a_peca", "id_item": "501"},
        {"contagem_id": "C-1", "chave_linha": "L7", "decisao": "confirmar", "id_item": "501"}])
    c = _pcm(app, monkeypatch)
    assert "por decidir na curadoria" not in c.get(f"{LISTA}/C-1").get_data(as_text=True)
    html = _lote(c).get_data(as_text=True)
    # as 2 achadas e as 4 do genérico confirmado entram no contado de 501 (12 + 2 + 4 = 18); o genérico fica com 0 contra o
    # saldo 20 do Fracttal, e o zerar passa a ter a peça dele (o que o PCM confere aberto e destacado)
    g = _grupos(html)
    assert g["curadoria"] == 0 and g["zerar"] == 2 and g["para_cima"] == 3
    assert ">18<" in re.search(r'data-item="501".*?</tr>', html, re.S).group(0)


def test_contagem_que_nao_se_aprova_nao_le_o_fracttal(app, inv, falso, monkeypatch):
    """A de 91 dias, a substituída e a recontagem pedida só mostram o contado e o porquê: não gastam a cota do Fracttal, nem
    a página (que nem pede o lote) nem a ponte (que responde 409)."""
    _publicar(inv, _linha("C-VELHA", "L1", "501", "3", contada=_iso(dias_atras=91)))
    c = _pcm(app, monkeypatch)
    html = c.get(f"{LISTA}/C-VELHA").get_data(as_text=True)
    assert falso.chamadas == [] and "mais de 90 dias" in html and "data-grupo" not in html and "data-lote" not in html
    assert 'data-item="501"' in html and "Gravar" not in html
    r = _lote(c, "C-VELHA")
    assert r.status_code == 409 and "mais de 90 dias" in r.get_json()["erro"] and falso.chamadas == []


def test_contagem_do_app_fora_do_contrato_nao_mostra_comparacao(app, inv, falso, monkeypatch):
    """"ID da linha" vazio: as contas juntariam as linhas e perderiam unidades. A tela diz o que o App mandou de errado e não
    mostra número pela metade (nem a ponte devolve o lote)."""
    _publicar(inv, _linha("C-1", "", "501", "3"), _linha("C-1", "None", "502", "4"))
    c = _pcm(app, monkeypatch)
    html = c.get(f"{LISTA}/C-1").get_data(as_text=True)
    assert "o App mandou linha sem ID da linha" in html and "data-grupo" not in html and falso.chamadas == []
    assert 'data-rev="' not in html and "data-lote" not in html
    assert _lote(c).status_code == 409 and falso.chamadas == []


def test_contagem_que_nao_existe(app, inv, falso, monkeypatch):
    _cenario(inv)
    c = _pcm(app, monkeypatch)
    assert c.get(f"{LISTA}/C-9").status_code == 404
    assert _lote(c, "C-9").status_code == 404


def test_a_lista_sem_o_livro_do_app(app, inv, monkeypatch):
    visao.limpar()
    html = _pcm(app, monkeypatch).get(LISTA).get_data(as_text=True)
    # a tela vazia: os números em 0, a lista com o aviso de que o App ainda não publica, e as 4 etapas e as regras no "!"
    # (22/12/2026; o desenho de 27/10 as punha soltas na tela)
    assert "O App ainda não publica as contagens do inventário" in html and 'Contagens recebidas (<span data-fl-conta="ct-f">0</span>)' in html
    assert "1 · Contagem" in html and "4 · Auditoria" in html and "Contagem cega." in html


def test_o_livro_que_nao_le_nao_derruba_a_tela(app, inv, falso, monkeypatch, tmp_path):
    """O livro do inventário que não deu para ler: a tela diz (200), nunca 500 nem "nenhuma contagem"; a ponte diz 502."""
    _cenario(inv)
    (tmp_path / "inventario.json").write_text("{não é json", encoding="utf-8")
    F.limpar()
    c = _pcm(app, monkeypatch)
    for rota in (LISTA, f"{LISTA}/C-1"):
        r = c.get(rota)
        assert r.status_code == 200 and "Não consegui ler o livro do inventário" in r.get_data(as_text=True)
    r = _lote(c)
    assert r.status_code == 502 and "Não consegui ler o livro do inventário" in r.get_json()["erro"]


def test_a_hora_sem_fuso_e_utc_na_tela(app, inv, falso, monkeypatch):
    """Um "Contada em" sem fuso é UTC (o App grava assim), na janela de aprovação e na tela: 12:00 vira 09:00 em Brasília. A
    tela lia como Brasília (`visao._dt`) e mostrava 12:00 onde a janela contava 09:00."""
    _publicar(inv, _linha("C-1", "L1", "501", "3", contada="2026-10-26T12:00:00", enviada="2026-10-26T13:30:00"))
    c = _pcm(app, monkeypatch)
    html = c.get(f"{LISTA}/C-1").get_data(as_text=True)
    assert "contada em 26/10/2026 às 09:00 (Brasília), enviada em 26/10/2026 às 10:30 (Brasília)" in html
    assert "26/10/2026 09:00" in c.get(LISTA).get_data(as_text=True)


# ── sem o login do Fracttal ──────────────────────────────────────────────────────────────────────────────────────────────
def test_sem_login_do_fracttal_nao_grava_nem_le(app, inv, monkeypatch):
    """Quem entrou pela senha de administrador (ou cuja sessão do Fracttal acabou) vê o que o técnico contou, sem Sistema
    nem Δ, e a tela diz como ter o saldo (a ponte responde 401 com o link para entrar pelo Fracttal); nada é lido do Fracttal e
    nada se grava (nem a revisão: sem login não se sabe quem revisa)."""
    from nexus.pcm.inventario.estoque import SemLogin
    _cenario(inv)
    chamadas = []

    def sem_login(app_):
        chamadas.append(1)
        raise SemLogin("sem o login do Fracttal nesta sessão")
    monkeypatch.setattr(E, "estoque_da_sessao", sem_login)
    c = _pcm(app, monkeypatch)
    r = c.get(f"{LISTA}/C-1")
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "entre pelo Fracttal para ver o saldo do sistema e gravar" in html and not chamadas
    assert "data-grupo" not in html and ">Sistema</th>" not in html and ">Δ</th>" not in html
    assert "Fusível 10A" in html and re.search(r'data-item="501".*?>12<', html, re.S)   # o contado do técnico segue na tela
    assert "Gravar" not in html
    # a ponte: 401 com o link do login do Fracttal, que volta para esta página
    r = _lote(c)
    j = r.get_json()
    assert r.status_code == 401 and "entre pelo Fracttal" in j["erro"] and len(chamadas) == 1
    assert j["login"].startswith("/os/login?next=") and "%2Ft%2Fpcm%2Fpecas%2Finventario%2FC-1" in j["login"]
    # a senha de administrador: não é uma pessoa, e a revisão fica no nome de quem a faz
    admin = app.test_client()
    with admin.session_transaction() as s:
        s["logado"], s["admin"] = True, True
    r = _revisar(admin, {"acao": "recontagem", "motivo": "teste"})
    assert r.status_code == 409 and "entre com o seu login do Fracttal" in r.get_json()["erro"]
    assert _eventos(app) == []


def test_o_fracttal_pediu_pausa_ou_caiu(app, inv, monkeypatch):
    """429 e queda de rede são mensagens na tela (a ponte diz o que houve em JSON, e a página a põe no lugar do lote), nunca
    500; a página em si segue de pé, com o contado."""
    from nexus.pcm.inventario.estoque import ErroFracttal, Limite
    _cenario(inv)
    c = _pcm(app, monkeypatch)
    for erro, status, texto in ((Limite("RPC HTTP 429"), 429, "o Fracttal pediu uma pausa; tente de novo em 1 minuto"),
                                (ErroFracttal("ASSET_ERRADO", "inventories.warehouses_items_stock"), 502,
                                 "O Fracttal recusou a leitura do saldo"),
                                (ConnectionError("rede"), 502, "Não consegui ler o saldo do Fracttal agora")):
        def cair(app_, erro=erro):
            raise erro
        monkeypatch.setattr(E, "estoque_da_sessao", cair)
        r = _lote(c)
        assert r.status_code == status and texto in r.get_json()["erro"]
        pagina = c.get(f"{LISTA}/C-1")
        assert pagina.status_code == 200 and "Fusível 10A" in pagina.get_data(as_text=True)


# ── a ponte: o login do Fracttal só chega em /os ─────────────────────────────────────────────────────────────────────────
def test_a_ponte_ve_o_login_do_fracttal_e_a_rota_do_pcm_nao(app, inv, monkeypatch):
    """O defeito da revisão das Tasks 5 e 6: o cookie `os_sessao` (o login do Fracttal) é gravado com `Path=/os`, e o navegador
    não o manda para `/t/pcm/...`: o `estoque_da_sessao` numa rota do PCM dava `SemLogin` SEMPRE, e o Sistema nunca aparecia em
    produção (os outros testes trocam o `estoque_da_sessao`). Aqui o `estoque_da_sessao` é o DE VERDADE e o cookie vai com o
    `Path=/os` que o Nexus grava; só o `requests.post` do `api` do clone é de mentira (nada vai ao Fracttal)."""
    from flask import jsonify
    from test_pcm_inventario_estoque import _jwt, _result, linha_de_saldo

    from nexus.torres.oscreator import ponte

    @app.route("/t/pcm/__sonda")                 # uma rota do PCM que pede o login do Fracttal, como a página pedia
    def sonda():
        try:
            E.estoque_da_sessao(app)
            return jsonify(login=True)
        except E.SemLogin:
            return jsonify(login=False)

    _cenario(inv)
    clone = ponte.clone(app)
    import api as os_api
    jwt, pedidos = _jwt(), []

    def post(url, headers=None, json=None, timeout=None):
        pedidos.append((headers["Authorization"], json[0]["method"], json[0]["params"].get("id_warehouse")))
        linhas = [linha_de_saldo(f"90{i}", i, f"SP-{i}", saldo, 0, 0) for i, saldo in
                  ((501, 10), (502, 5), (503, 4), (504, 7), (505, 9), (506, 3), (507, 20), (509, None))]
        return _result({"success": True, "data": linhas, "total": len(linhas)})
    monkeypatch.setattr(os_api.requests, "post", post)
    valor = clone.session_interface.get_signing_serializer(clone).dumps({"jwt": jwt, "conta": {"email": EMAIL}})
    c = _pcm(app, monkeypatch, via="fracttal")             # a sessão que nasceu do login do Fracttal, a que traz o cookie
    c.set_cookie("os_sessao", valor, path="/os")           # o que o Nexus grava no login (nexus.auth.os_cookie_path)
    assert c.get("/t/pcm/__sonda").get_json() == {"login": False}                  # a rota do PCM NÃO vê o login
    assert c.get(f"{LISTA}/C-1").status_code == 200 and pedidos == []             # e a página nem tenta ler o Fracttal
    r = _lote(c)                                                                    # a ponte vê o login e lê o Sistema
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and pedidos == [(f"Bearer {jwt}", "inventories.warehouses_items_stock", 10)]
    assert _grupos(html)["para_cima"] == 3 and re.search(r'data-item="501".*?>10<', html, re.S)
    # sem o cookie, a ponte pede o login: quem entrou pela Microsoft não tem o do Fracttal (e a sessão que nasceu do Fracttal,
    # sem o JWT, o portão do Nexus já encerrou: o fetch recebe o 401 de sessão encerrada, com o link do Entrar do Nexus)
    outro = _pcm(app, monkeypatch)
    r = _lote(outro)
    assert r.status_code == 401 and r.get_json()["login"].startswith("/os/login?next=") and len(pedidos) == 1
    caida = _pcm(app, monkeypatch, via="fracttal")
    r = caida.get(LOTE.format("C-1"), headers={"Sec-Fetch-Dest": "empty"})
    j = r.get_json()
    assert r.status_code == 401 and j["sessao_encerrada"] is True and j["entrar"].startswith("/entrar") and len(pedidos) == 1
    # o cookie de um navegador que o mandou para a raiz (Path=/) chegaria à rota do PCM: a premissa do teste vale
    controle = _pcm(app, monkeypatch, via="fracttal")
    controle.set_cookie("os_sessao", valor, path="/")
    assert controle.get("/t/pcm/__sonda").get_json() == {"login": True}


def test_a_ponte_e_so_do_setor_pcm_e_de_dentro_do_site(app, inv, falso, monkeypatch):
    """O portão por setor só olha `/t/...`: a ponte confere sozinha quem pode (o saldo da empresa não vai a qualquer pessoa
    logada) e que o pedido veio de uma página deste endereço (um site de fora não gasta a cota do Fracttal)."""
    _cenario(inv)
    for setor in ("Performance", "Responsáveis UFV"):
        r = _lote(_pcm(app, monkeypatch, setor=setor))
        assert r.status_code == 403 and "setor PCM" in r.get_json()["erro"]
    assert falso.chamadas == []
    c = _pcm(app, monkeypatch, setor=SID.PCM)
    r = c.get(LOTE.format("C-1"), headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403 and falso.chamadas == []
    assert c.get(LOTE.format("C-1"), headers={"Sec-Fetch-Site": "same-origin"}).status_code == 200
    # quem não entrou no Nexus nem chega à ponte
    assert app.test_client().get(LOTE.format("C-1")).status_code in (302, 303, 401)
    assert falso.chamadas == ["ler"]


# ── a revisão ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_revisar_tirar_corrigir_recontagem(app, inv, falso, monkeypatch):
    """Cada ação grava o evento no livro do inventário no nome de quem a fez, com o motivo SÓ cifrado, e a tela passa a mostrar
    a contagem revisada; a revisão nunca fala com o Fracttal."""
    _cenario(inv)
    c = _pcm(app, monkeypatch)
    cfg = app.config
    # 1. tirar a peça 502 do lote
    r = _revisar(c, {"acao": "tirar", "id_item": "502", "motivo": "peça contada no almoxarifado errado"})
    assert r.status_code == 200 and r.get_json()["ok"] is True
    ev = _eventos(app)
    assert [e["tipo"] for e in ev] == ["peca_tirada"]
    e = ev[0]
    assert (e["contagem_id"], e["id_almoxarifado"], e["id_item"], e["codigo"]) == ("C-1", "10", "502", "SP-502")
    assert float(e["contado_qtd"]) == 3 and str(e["usina_id"]) in ("1", "1.0") and e["usina_ligada_por"] == "de-para do Fracttal"
    assert e["pessoa_hmac"] == codigo_da_pessoa(CHAVE, EMAIL) and str(e["pessoa_id"]) in ("92", "92.0")
    assert F.decifrar(cfg, F.ABA_EVENTO, e) == {"motivo": "peça contada no almoxarifado errado"}
    # 2. corrigir o número da 501 (vírgula ou ponto, os dois valem)
    r = _revisar(c, {"acao": "corrigir", "id_item": "501", "valor": "11,5", "motivo": "o técnico errou o dedo"})
    assert r.status_code == 200
    e = _eventos(app)[1]
    assert e["tipo"] == "numero_corrigido" and e["id_item"] == "501"
    assert (float(e["de_qtd"]), float(e["para_qtd"]), float(e["contado_qtd"])) == (12, 11.5, 12)
    assert F.decifrar(cfg, F.ABA_EVENTO, e) == {"motivo": "o técnico errou o dedo"}
    # a tela: 502 saiu do lote (Gravar 4), 501 vale 11,5 (Δ +1,5), e a contagem está revisada
    assert ">Revisada<" in c.get(f"{LISTA}/C-1").get_data(as_text=True)
    html = _lote(c).get_data(as_text=True)
    assert "Gravar 4 alterações" in html
    g = _grupos(html)
    assert g["para_baixo"] == 0 and g["nao_tocada"] == 3                       # a tirada vai a "não será tocada"
    l501 = re.search(r'data-item="501".*?</tr>', html, re.S).group(0)
    assert "11,5" in l501 and "+1,5" in l501 and "o técnico contou 12" in l501
    assert "tirada do lote" in re.search(r'data-item="502".*?</tr>', html, re.S).group(0)
    # 3. pedir a recontagem recusa a contagem inteira
    r = _revisar(c, {"acao": "recontagem", "motivo": "as fotos estão ilegíveis"})
    assert r.status_code == 200
    e = _eventos(app)[2]
    assert e["tipo"] == "recontagem_pedida" and not e["id_item"] and e["contagem_id"] == "C-1"
    assert F.decifrar(cfg, F.ABA_EVENTO, e) == {"motivo": "as fotos estão ilegíveis"}
    # o motivo da recontagem chega ao técnico no App (12/11/2026): a cópia cifrada para ele; a peça tirada e o número
    # corrigido não levam
    assert F.motivo_do_tecnico(cfg, e) == "as fotos estão ilegíveis"
    assert [bool(x.get("motivo_tecnico")) for x in _eventos(app)] == [False, False, True]
    assert L.contagens(cfg)[0]["estado"] == "recontagem_pedida"
    html = c.get(f"{LISTA}/C-1").get_data(as_text=True)
    assert "recontagem pedida" in html.lower() and 'data-rev="' not in html and "data-lote" not in html
    assert _lote(c).status_code == 409
    # só o lote da contagem revisada leu o saldo (a recontagem pedida não se aprova: nem lê); revisar não chamou o Fracttal
    assert falso.chamadas == ["ler"]


def test_cancelar_a_contagem(app, inv, falso, monkeypatch):
    """O PCM, 16/11/2026: "colocar um botão no inventário de cancelar auditoria". O técnico manda de novo o inventário que já
    tinha feito no mês (em produção, a mesma pessoa contou o mesmo almoxarifado em 12/11 e em 16/11), e a repetida esperava a
    revisão do PCM. Cancelar grava o `contagem_cancelada` no nome de quem cancelou, com o motivo só cifrado e sem a cópia para o
    técnico (o App não recebe pedido nenhum); a contagem sai da revisão, nada vai ao Fracttal, e cancelar de novo é 409."""
    _cenario(inv)
    c = _pcm(app, monkeypatch)
    html = c.get(f"{LISTA}/C-1").get_data(as_text=True)
    assert 'data-rev="cancelar"' in html and ">Cancelar a contagem</button>" in html
    assert _revisar(c, {"acao": "cancelar", "motivo": ""}).status_code == 400            # o motivo é obrigatório
    r = _revisar(c, {"acao": "cancelar", "motivo": "contagem repetida no mês"})
    assert r.status_code == 200 and r.get_json()["estado"] == "cancelada"
    assert "Contagem cancelada" in r.get_json()["mensagem"]
    e = _eventos(app)[-1]
    assert e["tipo"] == "contagem_cancelada" and not e["id_item"] and e["contagem_id"] == "C-1"
    assert e["pessoa_hmac"] == codigo_da_pessoa(CHAVE, EMAIL)
    assert F.decifrar(app.config, F.ABA_EVENTO, e) == {"motivo": "contagem repetida no mês"} and not e.get("motivo_tecnico")
    assert L.contagens(app.config)[0]["estado"] == "cancelada"
    html = c.get(f"{LISTA}/C-1").get_data(as_text=True)
    assert ">Cancelada<" in html and 'data-rev="' not in html
    assert ">Cancelada<" in c.get(LISTA).get_data(as_text=True)                           # na lista também
    assert _lote(c).status_code == 409                                                    # nada a aprovar
    assert _revisar(c, {"acao": "cancelar", "motivo": "de novo"}).status_code == 409
    assert falso.chamadas == []                                                           # cancelar não fala com o Fracttal


def test_o_motivo_so_existe_cifrado(app, inv, falso, monkeypatch, tmp_path):
    """O motivo é texto livre e a API do banco tem leitura aberta: nem o arquivo do livro, nem uma coluna em claro o guarda."""
    _cenario(inv)
    c = _pcm(app, monkeypatch)
    _revisar(c, {"acao": "tirar", "id_item": "502", "motivo": "texto livre do PCM que ninguém pode ler"})
    cru = (tmp_path / "inventario.json").read_text("utf-8")
    assert "texto livre do PCM" not in cru and "dados_cifrados" in cru
    assert "@" not in cru and "supervisora" not in cru           # nem o e-mail de quem revisou: só o HMAC


@pytest.mark.parametrize("valor", ["-1", "", "   ", "abc", "1,2,3", "1e3", None, True, "nan", "inf",
                                   -1, -0.5, float("nan"), float("inf")])         # o número no JSON vale como o texto
def test_corrigir_so_aceita_numero_nao_negativo(app, inv, falso, monkeypatch, valor):
    _cenario(inv)
    r = _revisar(_pcm(app, monkeypatch), {"acao": "corrigir", "id_item": "501", "valor": valor, "motivo": "teste"})
    assert r.status_code == 400 and r.get_json()["ok"] is False and r.get_json()["erro"]
    assert _eventos(app) == []


def test_corrigir_para_zero_vale(app, inv, falso, monkeypatch):
    """O 0 é número: o PCM pode dizer que a peça acabou. Só o vazio e o negativo não valem."""
    _cenario(inv)
    c = _pcm(app, monkeypatch)
    assert _revisar(c, {"acao": "corrigir", "id_item": "501", "valor": "0", "motivo": "acabou"}).status_code == 200
    assert _grupos(_lote(c).get_data(as_text=True))["zerar"] == 2


def test_corrigir_resolve_o_contado_invalido(app, inv, falso, monkeypatch):
    """A peça com contado negativo (a 506) não mexe; o PCM diz o número certo e ela entra no lote."""
    _cenario(inv)
    c = _pcm(app, monkeypatch)
    assert _revisar(c, {"acao": "corrigir", "id_item": "506", "valor": "4", "motivo": "era 4, saiu -2"}).status_code == 200
    html = _lote(c).get_data(as_text=True)
    assert "Gravar 6 alterações" in html
    g = _grupos(html)
    assert g["nao_tocada"] == 1 and g["para_cima"] == 4
    # a nota de "não será gravada" sai (a peça entrou no lote); fica a que diz o que houve, sem repetir um "contou —"
    l506 = re.search(r'data-item="506".*?</tr>', html, re.S).group(0)
    assert "contado inválido (negativo)" not in l506 and "não será gravada" not in l506
    assert "o técnico contou um valor inválido; o PCM corrigiu para 4 (era 4, saiu -2)" in l506
    na_lista = html.split('data-grupo="para_cima"')[1].split("</details>")[0]
    assert "não será gravada" not in na_lista and "corrigiu para 4" in na_lista
    # a peça em branco que o PCM preenche: o técnico não contou, e a nota diz isso
    assert _revisar(c, {"acao": "corrigir", "id_item": "505", "valor": "6", "motivo": "contei na prateleira"}).status_code == 200
    l505 = re.search(r'data-item="505".*?</tr>', _lote(c).get_data(as_text=True), re.S).group(0)
    assert "o técnico deixou em branco; o PCM informou 6 (contei na prateleira)" in l505
    assert "em branco: o técnico não contou" not in l505


@pytest.mark.parametrize("corpo, status", [
    ({"acao": "tirar", "id_item": "502", "motivo": ""}, 400),                        # o motivo é obrigatório
    ({"acao": "tirar", "id_item": "502", "motivo": "   "}, 400),
    ({"acao": "tirar", "id_item": "502"}, 400),
    ({"acao": "recontagem", "motivo": ""}, 400),
    ({"acao": "corrigir", "id_item": "501", "valor": "5"}, 400),
    ({"acao": "tirar", "id_item": "999", "motivo": "x"}, 400),                       # peça que não está na contagem
    ({"acao": "tirar", "id_item": "", "motivo": "x"}, 400),
    ({"acao": "tirar", "id_item": "50 1", "motivo": "x"}, 400),
    ({"acao": "corrigir", "id_item": "507", "valor": "5", "motivo": "x"}, 409),      # genérico por identificar: decide a curadoria
    ({"acao": "apagar", "id_item": "502", "motivo": "x"}, 400),
    ({"acao": "tirar", "id_item": "502", "motivo": "x" * 1001}, 400),
    ({}, 400),
])
def test_revisar_recusa_o_que_nao_vale(app, inv, falso, monkeypatch, corpo, status):
    _cenario(inv)
    r = _revisar(_pcm(app, monkeypatch), corpo)
    assert r.status_code == status and r.get_json()["ok"] is False
    assert _eventos(app) == []


def test_revisar_sem_json_e_contagem_que_nao_existe(app, inv, falso, monkeypatch):
    _cenario(inv)
    c = _pcm(app, monkeypatch)
    assert c.post(f"{LISTA}/C-1/revisar", data="acao=tirar").status_code == 400
    assert _revisar(c, {"acao": "recontagem", "motivo": "x"}, contagem="C-9").status_code == 404
    assert _eventos(app) == []


def test_tirar_duas_vezes_a_mesma_peca(app, inv, falso, monkeypatch):
    _cenario(inv)
    c = _pcm(app, monkeypatch)
    assert _revisar(c, {"acao": "tirar", "id_item": "502", "motivo": "x"}).status_code == 200
    r = _revisar(c, {"acao": "tirar", "id_item": "502", "motivo": "x"})
    assert r.status_code == 409 and len(_eventos(app)) == 1


def test_contagem_que_nao_se_aprova_nao_se_revisa(app, inv, falso, monkeypatch):
    """Recontagem já pedida, substituída, gravada ou velha: 409 com o porquê, e nada é gravado."""
    _publicar(inv,
              _linha("C-1", "L1", "501", "3", almox="10"),
              _linha("C-2", "L1", "501", "3", almox="11", contada=_iso(dias_atras=91)),
              _linha("C-3", "L1", "501", "3", almox="12"))
    _gravar(app, {"tipo": "recontagem_pedida", "contagem_id": "C-1", "id_almoxarifado": "10"},
            {"tipo": "aprovada", "contagem_id": "C-3", "id_almoxarifado": "12", "id_item": "501"})
    c = _pcm(app, monkeypatch)
    antes = len(_eventos(app))
    for cid, motivo in (("C-1", "recontagem pedida"), ("C-2", "mais de 90 dias"), ("C-3", "já gravada")):
        for corpo in ({"acao": "tirar", "id_item": "501", "motivo": "x"},
                      {"acao": "recontagem_itens", "itens": ["501"], "motivo": "x"}):
            r = _revisar(c, corpo, contagem=cid)
            assert r.status_code == 409 and motivo in r.get_json()["erro"], (cid, corpo, r.get_json())
    assert len(_eventos(app)) == antes


def test_a_revisao_depois_do_controle_da_gravacao_e_recusada(app, inv, falso, monkeypatch, tmp_path):
    """O `iniciar` cria o controle da gravação ANTES de registrar a aprovação no livro: se o registro falhou no meio, os
    eventos ainda dizem "nova", mas o lote já foi congelado. Revisar ali seria gravar um evento que a gravação ignora: 409
    "a contagem já foi para a gravação", e nada é gravado (a re-revisão de 27/10/2026). O controle ilegível também recusa."""
    from nexus.pcm.inventario import gravacao as G
    _cenario(inv)
    app.config["NEXUS_DADOS"] = str(tmp_path / "dados")
    c = _pcm(app, monkeypatch)
    assert L.contagens(app.config)[0]["estado"] == "nova"
    G._gravar_json(G._caminho(app.config, "C-1"), {"contagem_id": "C-1", "id_almox": "10", "estado": "parada",
                                                     "lotes": [], "itens": {}})
    for corpo in ({"acao": "tirar", "id_item": "502", "motivo": "x"}, {"acao": "recontagem", "motivo": "x"},
                  {"acao": "corrigir", "id_item": "501", "valor": "11", "motivo": "x"},
                  {"acao": "recontagem_itens", "itens": ["501", "502"], "motivo": "x"}):
        r = _revisar(c, corpo)
        assert r.status_code == 409 and "já foi para a gravação" in r.get_json()["erro"], corpo
    G._caminho(app.config, "C-1").write_text("{não é json", encoding="utf-8")
    assert _revisar(c, {"acao": "recontagem", "motivo": "x"}).status_code == 409
    assert _eventos(app) == [] and falso.chamadas == []


def test_so_o_setor_pcm_revisa(app, inv, falso, monkeypatch):
    """Como o `test_pcm_publicar`: administrador e setor PCM revisam e leem o saldo do sistema; os outros setores (o
    Responsáveis UFV inclusive) veem o que o técnico contou, sem os botões nem o lote, e levam 403 ao tentar revisar ou ler o
    saldo pela ponte."""
    _cenario(inv)
    corpo = {"acao": "tirar", "id_item": "502", "motivo": "x"}
    for setor in ("Performance", "Responsáveis UFV"):
        c = _pcm(app, monkeypatch, setor=setor)
        assert _revisar(c, corpo).status_code == 403
        assert _lote(c).status_code == 403
        html = c.get(f"{LISTA}/C-1").get_data(as_text=True)
        assert 'data-rev="' not in html and "revisa o lote" in html and "Pedir recontagem" not in html
        assert "data-lote" not in html and "Fusível 10A" in html
    assert _eventos(app) == [] and falso.chamadas == []
    c = _pcm(app, monkeypatch, setor=SID.PCM)
    pagina = c.get(f"{LISTA}/C-1").get_data(as_text=True)
    assert 'data-rev="recontagem"' in pagina and "data-lote" in pagina
    lote = _lote(c).get_data(as_text=True)
    assert 'data-rev="tirar"' in lote and 'data-rev="corrigir"' in lote
    assert _revisar(c, corpo).status_code == 200
    # o administrador pela lista de administradores também (a sessão do Fracttal, com e-mail e administrador)
    adm = app.test_client()
    with adm.session_transaction() as s:
        s["logado"], s["admin"] = True, True
        s["usuario"] = {"email": EMAIL, "nome": "Pessoa Teste"}
    assert _revisar(adm, {"acao": "recontagem", "motivo": "x"}).status_code == 200


def test_o_motivo_do_pcm_so_aparece_para_quem_revisa(app, inv, falso, monkeypatch):
    """O motivo é texto livre (pode citar gente): o PCM o lê na tela; os outros setores leem só "tirada do lote" e "corrigida
    pelo PCM"."""
    _cenario(inv)
    c = _pcm(app, monkeypatch)
    _revisar(c, {"acao": "tirar", "id_item": "502", "motivo": "peça contada no almoxarifado errado"})
    _revisar(c, {"acao": "corrigir", "id_item": "501", "valor": "11", "motivo": "o técnico errou o dedo"})
    pagina = c.get(f"{LISTA}/C-1").get_data(as_text=True)
    lote = _lote(c).get_data(as_text=True)
    for html in (pagina, lote):
        assert "tirada do lote: peça contada no almoxarifado errado" in html
        assert "o técnico contou 12; o PCM corrigiu para 11 (o técnico errou o dedo)" in html
    for setor in ("Performance", "Responsáveis UFV"):
        html = _pcm(app, monkeypatch, setor=setor).get(f"{LISTA}/C-1").get_data(as_text=True)
        assert "tirada do lote" in html and "corrigida pelo PCM" in html
        assert "almoxarifado errado" not in html and "errou o dedo" not in html and "o técnico contou 12" not in html


@pytest.mark.parametrize("extra, status", [
    ({"valor": "900"}, 200),                                  # até 1000 passa sempre (o contado é 12)
    ({"valor": "1000"}, 200),                                 # o limite é "mais de"
    ({"valor": "1001"}, 400),
    ({"valor": "5000"}, 400),
    ({"valor": "5000", "confirmo": True}, 200),               # "confirmo": true aceita
    ({"valor": "5000", "confirmo": "sim"}, 400),              # só o true de verdade
    ({"valor": "4500", "sistema": "500"}, 200),               # o saldo que a página mostrou sobe o limite a 10 x 500
    ({"valor": "6000", "sistema": "500"}, 400),
    ({"valor": "6000", "sistema": "texto"}, 400),             # saldo ilegível não vale: fica o contado
])
def test_corrigir_exagerado_pede_confirmacao(app, inv, falso, monkeypatch, extra, status):
    """Um número mais de 10 vezes o maior entre o contado (12) e o saldo do sistema, e acima de 1000, é quase sempre um zero a
    mais, e iria ao estoque da empresa: 400 pedindo a confirmação (`"confirmo": true`)."""
    _cenario(inv)
    r = _revisar(_pcm(app, monkeypatch), {"acao": "corrigir", "id_item": "501", "motivo": "teste", **extra})
    assert r.status_code == status, r.get_json()
    if status == 400:
        j = r.get_json()
        assert j["confirmar"] is True and "confirme" in j["erro"] and _eventos(app) == []
    else:
        assert len(_eventos(app)) == 1


def test_o_servidor_sem_a_chave_da_pessoa_diz_isso(app, inv, falso, monkeypatch):
    """Sem a NEXUS_PESSOA_HMAC no servidor ninguém tem o código para a auditoria: a mensagem não manda a pessoa "entrar pelo
    Fracttal" (ela já entrou), manda avisar a T.I."""
    _cenario(inv)
    c = _pcm(app, monkeypatch)
    app.config["NEXUS_PESSOA_HMAC"] = ""
    r = _revisar(c, {"acao": "recontagem", "motivo": "x"})
    erro = r.get_json()["erro"]
    assert r.status_code == 409 and "não está configurado" in erro and "T.I." in erro and "login do Fracttal" not in erro
    assert _eventos(app) == []


def test_pedido_de_outro_site_nao_revisa(app, inv, falso, monkeypatch):
    _cenario(inv)
    c = _pcm(app, monkeypatch)
    r = c.post(f"{LISTA}/C-1/revisar", json={"acao": "recontagem", "motivo": "x"}, headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403 and _eventos(app) == []


# ── a recontagem só das peças marcadas (item 4 das melhorias de 30/10/2026) ──────────────────────────────────────────────
PARCIAL = "recontagem_itens"


def _dia_do_evento(e):
    """O dia/mês de Brasília da hora do evento (a nota "recontagem pedida em dd/mm" da tela)."""
    return E.instante(e["quando"]).astimezone(timezone(timedelta(hours=-3))).strftime("%d/%m")


def test_recontagem_parcial_um_evento_por_peca(app, inv, falso, monkeypatch, tmp_path):
    """Um evento `recontagem_item_pedida` por peça marcada, todos de uma vez, na contagem em que o PCM pediu: com o ID e o código
    da peça, o almoxarifado, a usina pela de-para, quem pediu (`pessoa_hmac` e `pessoa_id`) e o motivo SÓ cifrado. A peça
    repetida na lista vale uma vez. A contagem segue viva (revisada, e se aprova), e nada fala com o Fracttal."""
    _cenario(inv)
    c = _pcm(app, monkeypatch)
    r = _revisar(c, {"acao": PARCIAL, "itens": ["501", "505", 501], "motivo": "caixas lacradas na prateleira de cima"})
    assert r.status_code == 200 and r.get_json()["ok"] is True and r.get_json()["n"] == 2, r.get_json()
    ev = _eventos(app)
    assert [e["tipo"] for e in ev] == ["recontagem_item_pedida"] * 2 and [e["id_item"] for e in ev] == ["501", "505"]
    assert len({e["evento_id"] for e in ev}) == 2
    for e in ev:
        assert (e["contagem_id"], e["id_almoxarifado"], e["codigo"]) == ("C-1", "10", f"SP-{e['id_item']}")
        assert str(e["usina_id"]) in ("1", "1.0") and e["usina_ligada_por"] == "de-para do Fracttal"
        assert e["pessoa_hmac"] == codigo_da_pessoa(CHAVE, EMAIL) and str(e["pessoa_id"]) in ("92", "92.0")
        assert F.decifrar(app.config, F.ABA_EVENTO, e) == {"motivo": "caixas lacradas na prateleira de cima"}
    cru = (tmp_path / "inventario.json").read_text("utf-8")
    assert "caixas lacradas" not in cru and "supervisora" not in cru
    est = L.contagens(app.config)[0]
    assert est["estado"] == "revisada" and est["aprovavel"]
    assert falso.chamadas == []


def test_recontagem_parcial_sai_do_gravar(app, inv, falso, monkeypatch):
    """As peças marcadas saem do lote desta contagem: vão para "não será tocada" com a nota "recontagem pedida em dd/mm" (e o
    motivo, só para o PCM), saem do N do "Gravar", perdem a caixa e os botões de tirar e corrigir, e o selo diz "Em
    recontagem". O resto da contagem segue: o lote ainda se lê e grava as outras."""
    _cenario(inv)
    c = _pcm(app, monkeypatch)
    assert "Gravar 5 alterações" in _lote(c).get_data(as_text=True)
    assert _revisar(c, {"acao": PARCIAL, "itens": ["501", "502"], "motivo": "conferir as caixas"}).status_code == 200
    dia = _dia_do_evento(_eventos(app)[0])
    r = _lote(c)
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "Gravar 3 alterações" in html
    g = _grupos(html)
    assert (g["para_cima"], g["para_baixo"], g["nao_tocada"]) == (2, 0, 4)
    nao = html.split('data-grupo="nao_tocada"')[1].split("</details>")[0]
    assert f"recontagem pedida em {dia}: conferir as caixas" in nao and nao.count("recontagem pedida em") == 2
    l501 = re.search(r'<tr[^>]*data-item="501".*?</tr>', html, re.S).group(0)
    assert ">Em recontagem<" in l501 and "data-marcar=" not in l501 and f"recontagem pedida em {dia}" in l501
    assert 'class="inv-tirada"' in l501
    for acao in ("tirar", "corrigir"):
        assert f'data-rev="{acao}" data-item="501"' not in html and f'data-rev="{acao}" data-item="502"' not in html
    # a página (sem o Fracttal) diz o mesmo; o outro setor lê a nota sem o motivo (texto livre, pode citar gente)
    assert f"recontagem pedida em {dia}: conferir as caixas" in c.get(f"{LISTA}/C-1").get_data(as_text=True)
    outro = _pcm(app, monkeypatch, setor=SID.PERFORMANCE).get(f"{LISTA}/C-1").get_data(as_text=True)
    assert f"recontagem pedida em {dia}" in outro and "conferir as caixas" not in outro


@pytest.mark.parametrize("corpo, status", [
    ({"acao": PARCIAL, "itens": [], "motivo": "x"}, 400),                     # nenhuma peça marcada
    ({"acao": PARCIAL, "motivo": "x"}, 400),
    ({"acao": PARCIAL, "itens": "501", "motivo": "x"}, 400),                  # a lista, não um texto
    ({"acao": PARCIAL, "itens": ["501"], "motivo": ""}, 400),                 # o motivo é obrigatório
    ({"acao": PARCIAL, "itens": ["501"]}, 400),
    ({"acao": PARCIAL, "itens": ["501"], "motivo": "x" * 1001}, 400),
    ({"acao": PARCIAL, "itens": ["999"], "motivo": "x"}, 400),                # peça que não está na contagem
    ({"acao": PARCIAL, "itens": ["501", "999"], "motivo": "x"}, 400),         # tudo ou nada: a 501 também não entra
    ({"acao": PARCIAL, "itens": [""], "motivo": "x"}, 400),                   # o achado fora do catálogo não tem ID do item
    ({"acao": PARCIAL, "itens": ["L8"], "motivo": "x"}, 400),                 # nem pela linha dele
    ({"acao": PARCIAL, "itens": [None], "motivo": "x"}, 400),
    ({"acao": PARCIAL, "itens": ["501", "507"], "motivo": "x"}, 409),         # o genérico por identificar: decide a curadoria
    ({"acao": PARCIAL, "itens": ["501"] * 11, "motivo": "x"}, 400),           # mais peças que as 10 linhas da contagem
])
def test_recontagem_parcial_recusa_o_que_nao_vale(app, inv, falso, monkeypatch, corpo, status):
    _cenario(inv)
    r = _revisar(_pcm(app, monkeypatch), corpo)
    assert r.status_code == status and r.get_json()["ok"] is False and r.get_json()["erro"], r.get_json()
    assert _eventos(app) == []


def test_recontagem_parcial_marca_a_em_branco_e_a_que_bate(app, inv, falso, monkeypatch):
    """A em branco (505) e a que bate com o sistema (504) também se marcam (recontar o duvidoso inclui o que ninguém contou e o
    que parece certo), e o servidor aceita as duas."""
    _cenario(inv)
    c = _pcm(app, monkeypatch)
    tabela = _lote(c).get_data(as_text=True).split('id="inv-lote-f"')[1].split("</table>")[0]
    assert {"504", "505"} <= set(re.findall(r'data-marcar="(\d+)"', tabela))
    r = _revisar(c, {"acao": PARCIAL, "itens": ["504", "505"], "motivo": "conferir"})
    assert r.status_code == 200 and r.get_json()["n"] == 2, r.get_json()
    assert [e["id_item"] for e in _eventos(app)] == ["504", "505"]


def test_o_marcar_todas_acompanha_cada_filtragem():
    """O "marcar todas" se refaz no evento "filtro-local" que o filtro-local.js manda depois de CADA filtragem (a busca, o
    filtro e o "Limpar"), e não num tempo depois da digitação: o "Limpar" não é digitação, e deixava o estado velho."""
    pagina = (RAIZ / "nexus" / "templates" / "pcm" / "inventario_contagem.html").read_text("utf-8")
    assert "addEventListener('filtro-local'" in pagina and "f.id === 'inv-lote-f'" in pagina
    assert "setTimeout(contar" not in pagina
    assert 'dispatchEvent(new CustomEvent("filtro-local"' in (RAIZ / "nexus" / "static" / "filtro-local.js").read_text("utf-8")


def test_avariados_na_aprovacao(app, inv, falso, monkeypatch):
    """A aba Avariados do App (30/10/2026, item 5): a avariada da 501 com a SP-501-AV no catálogo conta nela; contada também
    direto, é "contado em dobro" (fora do lote até o PCM corrigir, com o botão de corrigir); a avariada da 502, sem o -AV no
    catálogo, fica na curadoria como "avariada sem cadastro", com o -AV que falta."""
    _cenario(inv)
    _aba(inv, A.LIVRO_ITENS, A.ABA_ITENS, [
        {"ID do item": i, "Código": cod, "Nome": nome, "Unidade": "UNIDADE", "Família": "Teste", "Avariado": "Não",
         "Ferramenta": "Não", "Início do ciclo": "x", "Lido": "Sim"}
        for i, cod, nome in (("501", "SP-501", "Fusível 10A"), ("502", "SP-502", "Cabo 6 mm"),
                             ("591", "SP-501-AV", "[AVARIADO] Fusível 10A"))])
    _publicar(inv, _linha("C-1", "L1", "501", "12"), _linha("C-1", "L2", "591", "1"),
              _linha("C-1", "L3", "501", "2", tipo="avariado"), _linha("C-1", "L4", "502", "3", tipo="avariado"))
    c = _pcm(app, monkeypatch)
    html = _lote(c).get_data(as_text=True)
    l591 = re.search(r'<tr[^>]*data-item="591".*?</tr>', html, re.S).group(0)
    assert "contado em dobro: o -AV veio direto e pela aba Avariados" in l591 and "inválido" not in l591
    assert 'data-rev="corrigir" data-item="591"' in html
    assert "Avariada sem cadastro: SP-502-AV" in html and "Fora do catálogo" not in html
    # corrigido, entra no lote com a nota de onde veio
    assert _revisar(c, {"acao": "corrigir", "id_item": "591", "valor": "3", "motivo": "a mesma caixa"}).status_code == 200
    html = _lote(c).get_data(as_text=True)
    l591 = re.search(r'<tr[^>]*data-item="591".*?</tr>', html, re.S).group(0)
    assert "o -AV veio em dobro (direto e pela aba Avariados); o PCM corrigiu para 3" in l591


def test_sem_o_catalogo_lido_a_contagem_com_avariada_espera(app, inv, falso, monkeypatch):
    """O catálogo do App que não se leu agora: a contagem com avariada não se revisa nem lê o saldo (409 na ponte), e a página
    diz que é a leitura, não o App fora do contrato (não manda avisar quem cuida do App)."""
    _cenario(inv)
    _publicar(inv, _linha("C-1", "L1", "501", "12"), _linha("C-1", "L3", "501", "2", tipo="avariado"))
    original = visao._livro

    def livro(nome, aba=None):
        if nome == A.LIVRO_ITENS:
            raise ConnectionError("banco fora")
        return original(nome, aba)
    monkeypatch.setattr(visao, "_livro", livro)
    visao.limpar()
    c = _pcm(app, monkeypatch)
    pagina = c.get(f"{LISTA}/C-1").get_data(as_text=True)
    assert "o catálogo do App não foi lido agora" in pagina and "não pode ser revisada agora" in pagina
    assert "Avise quem cuida do App" not in pagina and "fora do contrato" not in pagina
    assert _lote(c).status_code == 409
    assert falso.chamadas == []


def test_sem_o_catalogo_lido_a_gravacao_parada_continua_na_tela(app, inv, falso, monkeypatch, tmp_path):
    """O aviso do catálogo que não se leu é só da contagem que ainda se revisa (nova ou revisada). A que já foi aprovada (aqui,
    parada no meio da gravação, com o almoxarifado travado em ajuste no Fracttal) segue com a etapa Gravação, o Continuar e o
    Encerrar de quem aprovou e a Auditoria: esconder isso por até 5 min deixaria o almoxarifado travado sem caminho na tela.
    As peças contadas (que dependem das avariadas resolvidas) esperam o catálogo, sem número pela metade."""
    from nexus.pcm.inventario import gravacao as G
    _cenario(inv)
    _publicar(inv, _linha("C-1", "L1", "501", "12"), _linha("C-1", "L3", "501", "2", tipo="avariado"))
    app.config["NEXUS_DADOS"] = str(tmp_path / "dados")
    G._gravar_json(G._caminho(app.config, "C-1"), {
        "contagem_id": "C-1", "id_almox": "10", "estado": "parada", "motivo": "limite do Fracttal",
        "atualizado_em": "2026-10-26T14:00:00Z", "lotes": [{"n": 1, "estado": "aberto", "itens": ["501"]}],
        "itens": {"501": {"estado": "pendente", "codigo": "SP-501"}},
        "aprovador": {"pessoa_hmac": codigo_da_pessoa(app.config.get("NEXUS_PESSOA_HMAC"), EMAIL)}})
    _gravar(app, {"tipo": "aprovada", "contagem_id": "C-1", "id_almoxarifado": "10", "id_item": "501"})
    original = visao._livro

    def livro(nome, aba=None):
        if nome == A.LIVRO_ITENS:
            raise ConnectionError("banco fora")
        return original(nome, aba)
    monkeypatch.setattr(visao, "_livro", livro)
    visao.limpar()
    c1 = L.contagens(app.config)[0]
    assert (c1["estado"], c1["aviso"]) == ("gravando", "") and c1["linhas"][1].get("_sem_catalogo") is True
    c = _pcm(app, monkeypatch)
    pagina = c.get(f"{LISTA}/C-1").get_data(as_text=True)
    assert "não pode ser revisada agora" not in pagina
    assert re.search(r'<section[^>]*id="inv-tela-gravacao"(?![^>]*hidden)[^>]*>', pagina)       # a etapa aberta
    assert re.search(r"<button[^>]*data-grav-continuar(?![^>]*hidden)[^>]*>", pagina)
    assert re.search(r"<button[^>]*data-grav-encerrar(?![^>]*hidden)[^>]*>", pagina)
    assert 'id="inv-tela-auditoria"' in pagina
    assert "O catálogo do App não foi lido agora" in pagina and "Nenhuma peça nesta contagem" not in pagina
    assert falso.chamadas == []


def test_recontagem_parcial_de_peca_ja_pedida_ou_tirada(app, inv, falso, monkeypatch):
    """A peça com a recontagem já pedida nesta contagem já está fora do lote dela: pedir de novo é 409 (a contagem nova é que
    a traz); a peça tirada também; e tirar ou corrigir a peça em recontagem, 409. Tudo ou nada: com uma peça recusada na
    lista, nenhuma entra."""
    _cenario(inv)
    c = _pcm(app, monkeypatch)
    assert _revisar(c, {"acao": "tirar", "id_item": "502", "motivo": "x"}).status_code == 200
    assert _revisar(c, {"acao": PARCIAL, "itens": ["501"], "motivo": "x"}).status_code == 200
    antes = len(_eventos(app))
    for corpo, texto in (({"acao": PARCIAL, "itens": ["501"], "motivo": "x"}, "já foi pedida"),
                         ({"acao": PARCIAL, "itens": ["503", "501"], "motivo": "x"}, "já foi pedida"),
                         ({"acao": PARCIAL, "itens": ["502"], "motivo": "x"}, "fora do lote"),
                         ({"acao": "corrigir", "id_item": "501", "valor": "4", "motivo": "x"}, "em recontagem"),
                         ({"acao": "tirar", "id_item": "501", "motivo": "x"}, "em recontagem")):
        r = _revisar(c, corpo)
        assert r.status_code == 409 and texto in r.get_json()["erro"], (corpo, r.get_json())
    assert len(_eventos(app)) == antes


def test_recontagem_parcial_so_do_pcm(app, inv, falso, monkeypatch):
    """Como as outras ações: outro setor e outro site, 403; a senha de administrador (não é uma pessoa), 409."""
    _cenario(inv)
    corpo = {"acao": PARCIAL, "itens": ["501"], "motivo": "x"}
    assert _revisar(_pcm(app, monkeypatch, setor=SID.PERFORMANCE), corpo).status_code == 403
    c = _pcm(app, monkeypatch)
    assert c.post(f"{LISTA}/C-1/revisar", json=corpo, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    admin = app.test_client()
    with admin.session_transaction() as s:
        s["logado"], s["admin"] = True, True
    assert _revisar(admin, corpo).status_code == 409
    assert _eventos(app) == []


def test_recontagem_inteira_continua(app, inv, falso, monkeypatch):
    """A recontagem da contagem INTEIRA de hoje (`recontagem_pedida`, o botão "Recontar a contagem inteira") continua: depois de
    uma parcial ela ainda recusa a contagem toda, e nada dela é gravado."""
    _cenario(inv)
    c = _pcm(app, monkeypatch)
    assert _revisar(c, {"acao": PARCIAL, "itens": ["501"], "motivo": "x"}).status_code == 200
    r = _revisar(c, {"acao": "recontagem", "motivo": "as fotos estão ilegíveis"})
    assert r.status_code == 200 and "nada será gravado" in r.get_json()["mensagem"]
    assert [e["tipo"] for e in _eventos(app)] == ["recontagem_item_pedida", "recontagem_pedida"]
    assert L.contagens(app.config)[0]["estado"] == "recontagem_pedida"
    assert _lote(c).status_code == 409


def test_a_aprovacao_tem_as_caixas(app, inv, falso, monkeypatch):
    """Na Aprovação, uma caixa de marcar por peça marcável (a que aceita ação: com o ID do item e fora da curadoria; o genérico
    507 e o achado fora do catálogo ficam na curadoria, e a em branco, a de contado inválido e a que bate também se marcam), a
    de "marcar todas" e o botão "Pedir recontagem das marcadas (N)", que só liga com alguma marcada e abre o mesmo painel de
    motivo das outras ações. O botão da contagem inteira passa a se chamar "Recontar a contagem inteira"."""
    _cenario(inv)
    c = _pcm(app, monkeypatch)
    html = _lote(c).get_data(as_text=True)
    tabela = html.split('id="inv-lote-f"')[1].split("</table>")[0]
    assert sorted(re.findall(r'<input type="checkbox"[^>]*\bdata-marcar="(\d+)"', tabela)) == [
        "501", "502", "503", "504", "505", "506", "508", "509"]
    caixa = re.search(r'<input[^>]*data-marcar="501"[^>]*>', tabela).group(0)
    assert 'aria-label="Marcar SP-501 Fusível 10A para recontar"' in caixa
    assert re.search(r'<th class="inv-marca"><input type="checkbox"[^>]*\bdata-marcar-todas\b[^>]*aria-label="[^"]+"', tabela)
    assert 'colspan="8"' in tabela                                          # a linha do "nenhuma peça" com a coluna nova
    assert re.search(r'<button type="button"[^>]*data-rev="recontagem_itens"[^>]*disabled[^>]*>\s*Pedir recontagem das '
                     r'marcadas \(0\)</button>', html)
    pagina = c.get(f"{LISTA}/C-1").get_data(as_text=True)
    assert re.search(r'<button[^>]*data-rev="recontagem"[^>]*>Recontar a contagem inteira</button>', pagina)
    assert ">Pedir recontagem<" not in pagina
    # o painel de revisão da página conhece a ação nova (o mesmo motivo, a mesma rota) e as caixas que chegam pela ponte
    assert "recontagem_itens: [" in pagina and "corpo.itens = atual.itens" in pagina and "[data-marcar-todas]" in pagina
    # pedida a recontagem, a peça sai das marcáveis
    assert _revisar(c, {"acao": PARCIAL, "itens": ["501"], "motivo": "x"}).status_code == 200
    tabela = _lote(c).get_data(as_text=True).split('id="inv-lote-f"')[1].split("</table>")[0]
    assert "501" not in re.findall(r'data-marcar="(\d+)"', tabela) and len(re.findall(r'data-marcar="', tabela)) == 7


def test_a_lista_diz_recontagem_de(app, inv, falso, monkeypatch):
    """A contagem que veio de uma recontagem diz de qual contagem é, na lista e na página (com o link para a original); a
    original segue como contagem inteira. A original que a lista não tem (fora da janela, ou de outro lugar) aparece pelo ID."""
    _publicar(inv, _linha("C-ORIG", "L1", "501", "3", contada="2026-10-26T12:00:00Z"),
              _linha("C-ORIG", "L2", "502", "4", contada="2026-10-26T12:00:00Z"),
              _linha("C-REC", "L1", "501", "5", contada="2026-10-26T14:00:00Z", **{"Recontagem de": "C-ORIG"}),
              _linha("C-SO", "L1", "501", "5", almox="11", contada="2026-10-26T14:00:00Z", **{"Recontagem de": "C-SUMIU"}))
    c = _pcm(app, monkeypatch)
    html = c.get(LISTA).get_data(as_text=True)
    linhas = {cid: tr for tr in re.findall(r"<tr data-fl-linha.*?</tr>", html, re.S)
              for cid in ("C-ORIG", "C-REC", "C-SO") if f"/inventario/{cid}\"" in tr}
    assert "recontagem da contagem de 26/10/2026 09:00" in linhas["C-REC"]
    assert "recontagem da contagem C-SUMIU" in linhas["C-SO"] and "recontagem" not in linhas["C-ORIG"].lower()
    assert linhas["C-ORIG"].count(">Nova<") == 1 and linhas["C-REC"].count(">Nova<") == 1
    pagina = c.get(f"{LISTA}/C-REC").get_data(as_text=True)
    assert re.search(r'recontagem da <a href="/t/pcm/pecas/inventario/C-ORIG">contagem de 26/10/2026 às 09:00</a>', pagina)


# ── os textos dizem o que o App faz, pela versão do livro (04/11/2026) ──────────────────────────────────────────────────────
# Caso real: uma pessoa do PCM pediu a recontagem de uma peça e perguntou "aparece alguma coisa dizendo que voltou pro técnico?
# não sei pra onde foi essa informação". O App de hoje (v321) não lê os pedidos de recontagem: a tela dizia que a peça voltava
# ao técnico. O livro com a coluna "Recontagem de" é o App que lê ("novo"); sem ela, o de hoje.
AJUDA_MARCAR = {
    "hoje": 'Marque as peças duvidosas: só elas saem deste lote (ficam em "não será tocada", com o motivo) e o resto da '
            'contagem segue para aprovar e gravar. O App ainda não avisa o técnico: combine a recontagem com ele e grave o resto '
            'antes de ele mandar a contagem nova.',
    "novo": "Marque as peças duvidosas: só elas saem deste lote e voltam ao técnico no App; o resto da contagem segue para "
            "aprovar e gravar."}
CAIXA_MARCADAS = {
    "hoje": 'Só as peças marcadas saem deste lote (ficam em "não será tocada") e o resto da contagem segue para aprovar e '
            'gravar. O App ainda não avisa o técnico: combine a recontagem com ele e grave o resto antes de ele mandar a '
            'contagem nova (a contagem nova substitui a que ainda não foi gravada). O motivo vale para todas e fica na '
            'auditoria; o pedido aparece em "Recontagens pedidas", na lista do Inventário.',
    "novo": 'Só as peças marcadas voltam ao técnico no App e saem deste lote (ficam em "não será tocada"); o resto da contagem '
            'segue para aprovar e gravar. O motivo vale para todas e fica na auditoria; o pedido aparece em "Recontagens '
            'pedidas", na lista do Inventário, até a recontagem chegar.'}
INTEIRA = {
    "hoje": "Recusa a contagem inteira: nada é gravado. O App ainda não avisa o técnico: combine com ele uma contagem nova "
            "deste almoxarifado. Para recontar só algumas peças, marque-as na Aprovação.",
    "novo": "Recusa a contagem inteira: nada é gravado, e o técnico recebe no App o pedido de contar este almoxarifado de novo. "
            "Para recontar só algumas peças, marque-as na Aprovação."}
NOTA_DO_CARTAO = {
    "hoje": "O App ainda não avisa o técnico: o pedido fica aqui até uma contagem nova do almoxarifado contar a peça.",
    "novo": "O técnico vê o pedido no App; fica aqui até a recontagem chegar."}
FIM_DO_AVISO = {"hoje": " O App ainda não avisa o técnico: combine com ele.", "novo": " O técnico vê o pedido no App."}


@pytest.mark.parametrize("versao", ["hoje", "novo"])
def test_os_textos_da_recontagem_dizem_o_que_o_app_faz(app, inv, falso, monkeypatch, versao):
    """A ajuda da Aprovação (no pedaço da ponte), a caixa do "Pedir recontagem das marcadas" e a da contagem inteira (a ajuda do
    botão e a caixa) dizem a verdade sozinhas: o livro sem a coluna "Recontagem de" é o App que não avisa o técnico; com ela, o
    que avisa. O texto da outra versão não aparece."""
    outra = "novo" if versao == "hoje" else "hoje"
    _cenario(inv, hoje=versao == "hoje")
    c = _pcm(app, monkeypatch)
    lote = _lote(c).get_data(as_text=True)
    ajuda = re.search(r'<span class="alm-ajuda" id="inv-recontar-ajuda">(.*?)</span>', lote, re.S).group(1)
    assert ajuda == AJUDA_MARCAR[versao]
    pagina = c.get(f"{LISTA}/C-1").get_data(as_text=True)
    assert f"recontagem_itens: ['Pedir recontagem das marcadas', '{CAIXA_MARCADAS[versao]}', 'Pedir recontagem']" in pagina
    assert f"recontagem: ['Recontar a contagem inteira', '{INTEIRA[versao]}', 'Recontar a contagem inteira']" in pagina
    assert re.search(r'data-rev="recontagem">Recontar a contagem inteira</button>\s*<span class="alm-ajuda">'
                     + re.escape(INTEIRA[versao]) + "</span>", pagina)
    for texto in (AJUDA_MARCAR[outra], CAIXA_MARCADAS[outra], INTEIRA[outra]):
        assert texto not in pagina and texto not in lote
    if versao == "hoje":
        assert "voltam ao técnico" not in pagina + lote and "recebe no App" not in pagina
    else:
        assert "ainda não avisa" not in pagina + lote


@pytest.mark.parametrize("versao", ["hoje", "novo"])
def test_o_aviso_fixo_da_recontagem_na_aprovacao(app, inv, falso, monkeypatch, versao):
    """Com peças em recontagem pedida, a Aprovação tem um aviso FIXO (da página, não do pedaço da ponte: fica mesmo sem o saldo),
    acima da tabela: quantas e quais (os códigos), o dia do pedido (com vários dias, o mais recente), onde elas estão e, pela
    versão do App, se o técnico vê o pedido. 1 peça diz "1 peça". Sem pedido, nada."""
    _cenario(inv, hoje=versao == "hoje")
    c = _pcm(app, monkeypatch)
    assert "Recontagem pedida para" not in unescape(c.get(f"{LISTA}/C-1").get_data(as_text=True))
    _gravar(app, _ev("C-1", "recontagem_item_pedida", 501, codigo="SP-501", quando="2026-10-24T13:00:00Z"),
            _ev("C-1", "recontagem_item_pedida", 502, codigo="SP-502", quando="2026-10-26T13:00:00Z"))
    pagina = unescape(c.get(f"{LISTA}/C-1").get_data(as_text=True))
    aprovacao = pagina.split('id="inv-tela-aprovacao"')[1].split('id="inv-tela-gravacao"')[0]
    esperado = ('Recontagem pedida para 2 peças (SP-501, SP-502) em 26/10. Elas estão em "não será tocada" e na lista '
                '"Recontagens pedidas" do Inventário.' + FIM_DO_AVISO[versao])
    assert esperado in aprovacao and aprovacao.index(esperado) < aprovacao.index("data-lote")
    assert FIM_DO_AVISO["novo" if versao == "hoje" else "hoje"] not in aprovacao
    assert "Recontagem pedida para" not in pagina.split('id="inv-tela-aprovacao"')[0]       # só na Aprovação
    # uma peça: "1 peça"
    _cenario(inv, hoje=versao == "hoje")
    F.limpar()
    (Path(app.config["NEXUS_ALMOX_INVENTARIO_ARQUIVO"])).unlink()
    _gravar(app, _ev("C-1", "recontagem_item_pedida", 504, codigo="SP-504", quando="2026-10-25T13:00:00Z"))
    pagina = unescape(c.get(f"{LISTA}/C-1").get_data(as_text=True))
    assert ('Recontagem pedida para 1 peça (SP-504) em 25/10. Ela está em "não será tocada" e na lista "Recontagens pedidas" '
            'do Inventário.' + FIM_DO_AVISO[versao]) in pagina


def _cenario_das_recontagens(api, hoje=False):
    """Três almoxarifados com pedidos de recontagem: na Altair (10), a C-1 com a recontagem da 501 (atendida pela C-2, que a
    contou depois) e da 502 (esperando: a C-2 a deixou em branco); na Usina Z (20), a C-5 com o pedido da contagem inteira
    (esperando) e a C-6 com o da inteira atendido pela C-7."""
    linhas = [_linha("C-1", "L1", "501", "3", contada=_iso(horas=30)), _linha("C-1", "L2", "502", "4", contada=_iso(horas=30)),
              _linha("C-2", "L1", "501", "6", contada=_iso(horas=20)), _linha("C-2", "L2", "502", "", contada=_iso(horas=20)),
              _linha("C-6", "L1", "501", "1", almox="30", contada=_iso(dias_atras=3)),
              _linha("C-7", "L1", "501", "1", almox="30", contada=_iso(dias_atras=1)),
              _linha("C-5", "L1", "501", "2", almox="20", contada=_iso(horas=8), usina="Nenhuma - Usina Z - MT")]
    _publicar(api, *(_de_hoje(*linhas) if hoje else linhas))
    _aba(api, A.LIVRO_ITENS, A.ABA_ITENS, [
        {"ID do item": i, "Código": f"SP-{i}", "Nome": nome, "Unidade": "UNIDADE", "Família": "Teste", "Avariado": "Não",
         "Ferramenta": "Não", "Início do ciclo": "x", "Lido": "Sim"} for i, nome in (("501", "Fusível 10A"), ("502", "Cabo 6 mm"))])
    _aba(api, A.LIVRO_SALDO, A.ABA_SALDO, [{"ID do item": "501", "Código": "SP-501", "ID do almoxarifado": a, "Almoxarifado": nome,
                                            "Início do ciclo": "x", "Local do almoxarifado": "x", "Saldo": "1", "Mínimo": "0"}
                                           for a, nome in (("10", "Almoxarifado Altair"), ("20", "Almoxarifado Usina Z"))])
    visao.limpar()


def _cartao_das_recontagens(html):
    m = re.search(r'<section class="inv-card"[^>]*data-recontagens[^>]*>(.*?)</section>', html, re.S)
    return m.group(1) if m else ""


@pytest.mark.parametrize("versao", ["hoje", "novo"])
def test_o_cartao_recontagens_pedidas_na_lista(app, inv, falso, monkeypatch, versao):
    """O cartão "Recontagens pedidas" na lista do Inventário (no mesmo visual: a tabela que vira cartão a 375 px): os pedidos
    esperando, os mais velhos primeiro, com o almoxarifado e a usina, a peça (na inteira, "a contagem inteira"), a hora do pedido
    (Brasília), o link para a contagem e a situação; as atendidas num <details> fechado, com o dia e o link da contagem que
    atendeu. A nota diz, pela versão do App, se o técnico vê o pedido. O motivo não aparece aqui."""
    _cenario_das_recontagens(inv, hoje=versao == "hoje")
    c = _pcm(app, monkeypatch)
    assert "Recontagens pedidas" not in c.get(LISTA).get_data(as_text=True)               # sem pedido, sem cartão
    _gravar(app, _ev("C-1", "recontagem_item_pedida", 501, codigo="SP-501", quando=_iso(horas=28),
                     dados={"motivo": "caixa lacrada na prateleira"}),
            _ev("C-1", "recontagem_item_pedida", 502, codigo="SP-502", quando=_iso(horas=28)),
            _ev("C-5", "recontagem_pedida", almox="20", quando=_iso(horas=6)),
            _ev("C-6", "recontagem_pedida", almox="30", quando=_iso(dias_atras=2)))
    html = c.get(LISTA).get_data(as_text=True)
    cartao = _cartao_das_recontagens(html)
    assert cartao and "<h3>Recontagens pedidas (2 esperando)</h3>" in cartao
    assert f'<span class="inv-card-nota">{NOTA_DO_CARTAO[versao]}</span>' in cartao
    assert NOTA_DO_CARTAO["novo" if versao == "hoje" else "hoje"] not in cartao
    esperando, atendidas = cartao.split("<details")
    linhas = re.findall(r"<tr>\s*<td.*?</tr>", esperando, re.S)
    assert len(linhas) == 2
    # o mais velho primeiro: a 502 da Altair (pedida há 28 h) e depois a inteira da Usina Z (há 6 h)
    assert "Almoxarifado Altair" in linhas[0] and "Altair" in linhas[0] and "SP-502" in linhas[0] and "Cabo 6 mm" in linhas[0]
    assert "25/10 às 08:00" in linhas[0]                                                  # 11:00 UTC de 25/10, em Brasília
    assert f'href="{LISTA}/C-1"' in linhas[0] and "esperando o técnico" in linhas[0]
    assert "Almoxarifado Usina Z" in linhas[1] and "Nenhuma - Usina Z - MT" in linhas[1] and "a contagem inteira" in linhas[1]
    assert f'href="{LISTA}/C-5"' in linhas[1] and "esperando o técnico" in linhas[1]
    for tr in linhas:
        assert all(f'data-r="{r}"' in tr for r in ("Almoxarifado", "Peça", "Pedida em", "Contagem", "Situação"))
    # as atendidas: fechadas, a mais nova primeiro, com o dia e o link da contagem que atendeu
    assert re.match(r'[^>]*>\s*<summary>Atendidas nos últimos 30 dias \(2\)</summary>', atendidas)
    assert not re.match(r"[^>]*\bopen\b", atendidas)
    feitas = re.findall(r"<tr>\s*<td.*?</tr>", atendidas, re.S)
    assert "SP-501" in feitas[0] and "atendida em 25/10" in feitas[0] and f'href="{LISTA}/C-2"' in feitas[0]
    assert "a contagem inteira" in feitas[1] and "atendida em 25/10" in feitas[1] and f'href="{LISTA}/C-7"' in feitas[1]
    assert "caixa lacrada" not in html                                                    # o motivo não aparece aqui


def test_o_cartao_recontagens_sem_almoxarifado_de_teste_e_sem_esperando(app, inv, falso, monkeypatch):
    """O almoxarifado de teste fica de fora (como no resto). Só com atendidas, o cartão diz que nenhuma espera."""
    _cenario_das_recontagens(inv)
    app.config.update(NEXUS_ALMOX_TESTE_IDS="20")
    _gravar(app, _ev("C-5", "recontagem_pedida", almox="20", quando=_iso(horas=6)),
            _ev("C-6", "recontagem_pedida", almox="30", quando=_iso(dias_atras=2)))
    cartao = _cartao_das_recontagens(_pcm(app, monkeypatch).get(LISTA).get_data(as_text=True))
    assert "<h3>Recontagens pedidas (0 esperando)</h3>" in cartao and "Nenhuma recontagem esperando o técnico" in cartao
    assert "C-5" not in cartao and "Atendidas nos últimos 30 dias (1)" in cartao


# ── a 1ª rodada de correções da revisão (04/11/2026): o aviso segue o pedido ─────────────────────────────────────────────────
FIM_DA_INTEIRA = {"hoje": " O App ainda não avisa o técnico: combine com ele uma contagem nova deste almoxarifado.",
                  "novo": " O técnico vê o pedido no App."}
ABERTURA = {
    "hoje": "Com o App de hoje, a recontagem chega como uma contagem nova inteira e substitui a que ainda não foi gravada: grave o "
            "resto antes.",
    "novo": "a recontagem só de algumas peças não substitui ninguém, e a contagem em que ela foi pedida segue com as outras."}


def _aviso_fixo(html, marca="data-aviso-recontagem"):
    """O texto do aviso fixo (sem as tags: o link da contagem que atendeu vira o texto dele), ou "" sem o aviso."""
    m = re.search(rf"<div[^>]*\b{marca}\b[^>]*>(.*?)</div>", html, re.S)
    return unescape(re.sub(r"<[^>]+>", "", m.group(1))) if m else ""


def _dia(iso):
    """O dia/mês de Brasília de uma hora UTC do livro, como os avisos o escrevem."""
    return E.instante(iso).astimezone(timezone(timedelta(hours=-3))).strftime("%d/%m")


def test_o_aviso_fixo_diz_quando_a_recontagem_chegou(app, inv, falso, monkeypatch):
    """O aviso segue o pedido: com o App novo a recontagem (a C-3, "Recontagem de" C-1) conta a peça e a C-1 segue se aprovando;
    com todos os pedidos dela atendidos, o aviso diz quando e por qual contagem, com o link, sem o "combine" e sem a frase da
    lista. Com algum pedido ainda esperando (a 502 ficou em branco na C-3), volta o texto de esperando."""
    c3 = [_linha("C-3", "R1", "501", "11", contada=_iso(horas=1), **{"Recontagem de": "C-1"}),
          _linha("C-3", "R2", "502", "", contada=_iso(horas=1), **{"Recontagem de": "C-1"})]
    _cenario(inv, mais=c3)
    _gravar(app, _ev("C-1", "recontagem_item_pedida", 501, codigo="SP-501", quando=_iso(horas=2)))
    c = _pcm(app, monkeypatch)
    pagina = c.get(f"{LISTA}/C-1").get_data(as_text=True)
    assert _aviso_fixo(pagina) == (f"Recontagem pedida para 1 peça (SP-501) em {_dia(_iso(horas=2))}: atendida em "
                                   f"{_dia(_iso(horas=1))} (contagem de {_dia(_iso(horas=1))}).")
    assert f'href="{LISTA}/C-3"' in re.search(r"<div[^>]*\bdata-aviso-recontagem\b[^>]*>(.*?)</div>", pagina, re.S).group(1)
    _gravar(app, _ev("C-1", "recontagem_item_pedida", 502, codigo="SP-502", quando=_iso(horas=2)))
    texto = _aviso_fixo(c.get(f"{LISTA}/C-1").get_data(as_text=True))
    assert texto.startswith("Recontagem pedida para 2 peças (SP-501, SP-502) em ") and texto.endswith(FIM_DO_AVISO["novo"])
    assert "atendida" not in texto


def test_o_aviso_atendido_fora_do_cartao_nao_fala_da_lista(app, inv, falso, monkeypatch):
    """Atendida há mais de 30 dias, a recontagem já saiu do cartão "Recontagens pedidas": o aviso da contagem (que ainda se aprova,
    com 50 dias) diz que ela foi atendida e não que está na lista."""
    _publicar(inv, _linha("C-1", "L1", "501", "12", contada=_iso(dias_atras=50)),
              _linha("C-1", "L2", "502", "3", contada=_iso(dias_atras=50)),
              _linha("C-3", "R1", "501", "11", contada=_iso(dias_atras=40), **{"Recontagem de": "C-1"}))
    _gravar(app, _ev("C-1", "recontagem_item_pedida", 501, codigo="SP-501", quando=_iso(dias_atras=49)))
    c = _pcm(app, monkeypatch)
    assert "Recontagens pedidas" not in c.get(LISTA).get_data(as_text=True)
    assert _aviso_fixo(c.get(f"{LISTA}/C-1").get_data(as_text=True)) == (
        f"Recontagem pedida para 1 peça (SP-501) em {_dia(_iso(dias_atras=49))}: atendida em {_dia(_iso(dias_atras=40))} "
        f"(contagem de {_dia(_iso(dias_atras=40))}).")


def test_com_o_app_de_hoje_a_contagem_nova_atende_e_o_combine_sai(app, inv, falso, monkeypatch):
    """O fluxo de hoje: a C-1 tem a 501 em recontagem; o técnico manda a C-2 inteira, que conta a 501 e substitui a C-1. O cartão
    diz "atendida" pela C-2, e a página da C-1 (substituída: sem a tabela do lote) não diz mais "combine com ele"."""
    _cenario(inv, hoje=True, mais=[_linha("C-2", "N1", "501", "11", contada=_iso(horas=1))])
    _gravar(app, _ev("C-1", "recontagem_item_pedida", 501, codigo="SP-501", quando=_iso(horas=2)))
    c = _pcm(app, monkeypatch)
    pagina = c.get(f"{LISTA}/C-1").get_data(as_text=True)
    assert ">Substituída<" in pagina and "data-aviso-recontagem" not in pagina and "combine com ele" not in pagina
    cartao = _cartao_das_recontagens(c.get(LISTA).get_data(as_text=True))
    assert "(0 esperando)" in cartao and f"atendida em {_dia(_iso(horas=1))}" in cartao and f'href="{LISTA}/C-2"' in cartao


@pytest.mark.parametrize("versao", ["hoje", "novo"])
def test_o_aviso_fixo_da_contagem_inteira(app, inv, falso, monkeypatch, versao):
    """A recontagem da contagem inteira também tem o aviso fixo, no alto da página da contagem recusada (ela não tem tabela do
    lote, e abre na etapa Contagem): esperando, com o que o App faz; atendida por uma contagem inteira nova, com o dia e o link.
    Só para quem pode revisar."""
    _cenario(inv, hoje=versao == "hoje")
    _gravar(app, _ev("C-1", "recontagem_pedida", quando=_iso(horas=2)))
    pagina = _pcm(app, monkeypatch).get(f"{LISTA}/C-1").get_data(as_text=True)
    assert _aviso_fixo(pagina, "data-aviso-inteira") == (f"Recontagem da contagem inteira pedida em {_dia(_iso(horas=2))}."
                                                        + FIM_DA_INTEIRA[versao])
    assert pagina.index("data-aviso-inteira") < pagina.index("data-fluxo")          # no alto, antes das etapas
    assert "data-aviso-recontagem" not in pagina
    assert "data-aviso-inteira" not in _pcm(app, monkeypatch, setor=SID.PERFORMANCE).get(f"{LISTA}/C-1").get_data(as_text=True)
    _cenario(inv, hoje=versao == "hoje", mais=[_linha("C-2", "N1", "501", "11", contada=_iso(horas=1))])
    pagina = _pcm(app, monkeypatch).get(f"{LISTA}/C-1").get_data(as_text=True)
    assert _aviso_fixo(pagina, "data-aviso-inteira") == (f"Recontagem da contagem inteira pedida em {_dia(_iso(horas=2))}: "
                                                        f"atendida em {_dia(_iso(horas=1))} (contagem de {_dia(_iso(horas=1))}).")
    assert f'href="{LISTA}/C-2"' in re.search(r"<div[^>]*\bdata-aviso-inteira\b[^>]*>(.*?)</div>", pagina, re.S).group(1)


def test_o_aviso_das_pecas_so_para_quem_revisa_e_com_a_tabela(app, inv, falso, monkeypatch):
    """O aviso das peças fala do "não será tocada" da tabela do lote: só para quem revisa (o setor PCM) e só na contagem que mostra
    a tabela (a que se aprova). Na que não se aprova (aqui, velha de 91 dias), nada."""
    _cenario(inv)
    _gravar(app, _ev("C-1", "recontagem_item_pedida", 501, codigo="SP-501", quando=_iso(horas=2)))
    assert "data-aviso-recontagem" in _pcm(app, monkeypatch).get(f"{LISTA}/C-1").get_data(as_text=True)
    outro = _pcm(app, monkeypatch, setor=SID.PERFORMANCE).get(f"{LISTA}/C-1").get_data(as_text=True)
    assert "data-aviso-recontagem" not in outro and "Recontagem pedida para" not in outro
    _publicar(inv, _linha("C-9", "L1", "501", "3", almox="11", contada=_iso(dias_atras=91)))
    _gravar(app, _ev("C-9", "recontagem_item_pedida", 501, almox="11", codigo="SP-501", quando=_iso(dias_atras=91, horas=-1)))
    pagina = _pcm(app, monkeypatch).get(f"{LISTA}/C-9").get_data(as_text=True)
    assert "mais de 90 dias" in pagina and "data-aviso-recontagem" not in pagina


@pytest.mark.parametrize("versao", ["hoje", "novo"])
def test_a_abertura_da_lista_diz_como_a_recontagem_chega(app, inv, falso, monkeypatch, versao):
    """A abertura da lista do Inventário dizia que a recontagem só de algumas peças não substitui ninguém: falso com o App de hoje,
    em que a recontagem chega como uma contagem inteira e substitui a que ainda não foi gravada. Pela versão do App."""
    _cenario(inv, hoje=versao == "hoje")
    html = " ".join(_pcm(app, monkeypatch).get(LISTA).get_data(as_text=True).split())
    assert ABERTURA[versao] in html and ABERTURA["novo" if versao == "hoje" else "hoje"] not in html


def test_o_cartao_usa_o_nome_do_almoxarifado_sem_contagem_na_lista(app, inv, falso, monkeypatch):
    """O pedido de um almoxarifado sem contagem na lista (a contagem já saiu da janela do livro do App) mostra o nome que o livro
    do saldo dá, e não "Almoxarifado <ID>"."""
    _cenario_das_recontagens(inv)
    _aba(inv, A.LIVRO_SALDO, A.ABA_SALDO, [
        {"ID do item": "501", "Código": "SP-501", "ID do almoxarifado": a, "Almoxarifado": nome, "Início do ciclo": "x",
         "Local do almoxarifado": "x", "Saldo": "1", "Mínimo": "0"}
        for a, nome in (("10", "Almoxarifado Altair"), ("20", "Almoxarifado Usina Z"), ("50", "Almoxarifado Usina V"))])
    visao.limpar()
    _gravar(app, _ev("C-SUMIU", "recontagem_pedida", almox="50", quando=_iso(horas=6)))
    cartao = _cartao_das_recontagens(_pcm(app, monkeypatch).get(LISTA).get_data(as_text=True))
    assert "Almoxarifado Usina V" in cartao and "Almoxarifado 50" not in cartao and "C-SUMIU" in cartao


def test_a_tela_e_do_setor_pcm(app, inv, falso, setores):  # noqa: F811
    """A lista e a contagem são sub-rotas da tela Almoxarifado, que é do setor PCM (outros, pela marca em Base → Acessos)."""
    _cenario(inv)
    assert _como(app, ANA).get(LISTA).status_code == 403                       # a Ana é da Performance
    assert _como(app, ANA).get(f"{LISTA}/C-1").status_code == 403
    assert _como(app, ANA).get(f"{LISTA}/auditoria").status_code == 403
    assert _como(app, ANA).post(f"{LISTA}/C-1/revisar", json={"acao": "recontagem", "motivo": "x"}).status_code == 403
    # o portão por setor só olha /t/...: a ponte (/os/_nexus) confere o setor sozinha
    assert _lote(_via(_como(app, ANA))).status_code == 403


def test_sem_login_a_tela_manda_entrar(app, inv, falso):
    c = app.test_client()
    assert c.get(LISTA).status_code in (302, 303, 401) and c.get(f"{LISTA}/C-1").status_code in (302, 303, 401)
    assert c.post(f"{LISTA}/C-1/revisar", json={}).status_code in (302, 303, 401)


# ── a aba no Almoxarifado ────────────────────────────────────────────────────────────────────────────────────────────────
def _rotulos(pedacos) -> list[str]:
    """O texto de cada aba, sem o ícone nem o número."""
    sem_numero = (re.sub(r'<i class="alm-sub-n">.*?</i>', "", a) for a in pedacos)
    return [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", a)).split(" (")[0].strip() for a in sem_numero]


def test_os_quatro_grupos_e_a_fila_na_entrada(app, inv, falso, monkeypatch):
    """A navegação do Almoxarifado em 4 grupos (21/12/2026, o layout pedido pelo PCM: "11 abas viram 4"): Minha fila, Estoque,
    Inventário (com quantas contagens esperam o PCM) e Ações. Na tela principal a fila e as quatro do estoque trocam no lugar
    (`data-aba`), e a fila diz o que espera o PCM; das outras páginas, cada parte do estoque é um endereço (`?aba=`)."""
    _semear_almox(inv)
    _publicar(inv, _linha("C-1", "L1", "501", "3"))
    c = _pcm(app, monkeypatch)
    html = c.get("/t/pcm/pecas").get_data(as_text=True)
    nav = html.split('class="alm-abas"')[1].split("</nav>")[0]
    assert _rotulos(re.findall(r'<(?:button|a)[^>]*class="alm-aba"[^>]*>(.*?)</(?:button|a)>', nav, re.S)) == GRUPOS
    assert re.search(r'<a[^>]*href="/t/pcm/pecas/inventario"[^>]*>.*?Inventário \(1\)', nav, re.S)
    sub = html.split('data-alm-sub="estoque"')[1].split("</nav>")[0]
    assert re.findall(r'data-aba="([a-z]+)"', sub) == ["almoxarifados", "reposicao", "catalogo", "avariadas"]
    # a Minha fila é a entrada, e a contagem que espera aparece nela, com o botão que leva ao Inventário
    fila = html.split('data-painel="fila"')[1].split('data-painel="')[0]
    assert "Contagens esperando aprovação" in fila and 'href="/t/pcm/pecas/inventario"' in fila
    assert re.search(r'class="alm-fila-n alm-fila-n--info">1</b>', fila)
    assert "searchParams.get('aba') || 'fila'" in html
    # o Mínimo e máximo saiu da navegação (Levi, 21/12/2026: "pode tirar o max e min")
    assert "Mínimo e máximo" not in nav and "/inventario/regua" not in html
    pagina = c.get(LISTA).get_data(as_text=True)
    assert 'href="/t/pcm/pecas?aba=fila"' in pagina and 'href="/t/pcm/pecas?aba=almoxarifados"' in pagina
    assert "aba=consumo" not in pagina and "aba=cadastro" not in pagina
    assert re.search(r'aria-selected="true"[^>]*href="/t/pcm/pecas/inventario"', pagina)


GRUPOS = ["Minha fila", "Estoque", "Inventário", "Ações"]
PARTES_DO_INVENTARIO = ["Contagens", "Curadoria", "Auditoria", "Andamento"]


def test_as_partes_do_inventario_ficam_juntas(app, inv, falso, monkeypatch):
    """As partes do inventário (Contagens, Curadoria, Auditoria e Andamento) ficam juntas na fila de baixo, em toda página
    delas, com a de agora marcada e o grupo Inventário marcado em cima. A página da régua, que saiu da navegação em 21/12/2026,
    segue no endereço dela, com o grupo marcado e nenhuma parte."""
    _semear_almox(inv)
    _cenario(inv)
    c = _pcm(app, monkeypatch)
    for caminho, marcada in ((LISTA, LISTA), (f"{LISTA}/C-1", LISTA), (f"{LISTA}/regua", None),
                             (f"{LISTA}/curadoria", f"{LISTA}/curadoria"), (f"{LISTA}/auditoria", f"{LISTA}/auditoria")):
        html = c.get(caminho).get_data(as_text=True)
        nav = re.search(r'<nav class="alm-abas".*?</nav>', html, re.S).group(0)
        assert _rotulos(re.findall(r'<a[^>]*class="alm-aba"[^>]*>(.*?)</a>', nav, re.S)) == GRUPOS, caminho
        assert re.findall(r'<a[^>]*aria-selected="true"[^>]*href="([^"]+)"', nav) == [LISTA], caminho
        sub = re.search(r'<nav class="pg-seg alm-sub".*?</nav>', html, re.S).group(0)
        assert _rotulos(re.findall(r'<a[^>]*class="alm-suba"[^>]*>(.*?)</a>', sub, re.S)) == PARTES_DO_INVENTARIO, caminho
        assert re.findall(r'href="([^"]+)" aria-current="page"', sub) == ([marcada] if marcada else []), caminho
        assert "rg-nav" not in html, caminho


def test_a_aba_nao_quebra_se_o_inventario_nao_le(app, inv, falso, monkeypatch, tmp_path):
    _semear_almox(inv)
    (tmp_path / "inventario.json").write_text("{não é json", encoding="utf-8")
    F.limpar()
    visao.limpar()
    r = _pcm(app, monkeypatch).get("/t/pcm/pecas")
    assert r.status_code == 200 and 'href="/t/pcm/pecas/inventario"' in r.get_data(as_text=True)


# ── a auditoria ──────────────────────────────────────────────────────────────────────────────────────────────────────────
AUDITORIA = f"{LISTA}/auditoria"


def _historia(app):
    """Uma história no almoxarifado 10 (a Altair), do mais velho ao mais novo: a peça tirada (com motivo), a aprovação, a
    peça gravada (com o movimento do Fracttal), um conflito (com motivo) e a régua gravada. E um evento no almoxarifado de
    teste (99), que fica fora das telas."""
    quem = {"pessoa_hmac": codigo_da_pessoa(CHAVE, EMAIL), "pessoa_id": 92, "id_almoxarifado": "10"}
    F.acrescentar(app.config, F.ABA_EVENTO, [
        dict(quem, tipo="peca_tirada", contagem_id="C-1", id_item="506", codigo="SP-506", quando="2026-10-26T12:00:00Z",
             dados={"motivo": "motivo secreto da peça tirada"}),
        dict(quem, tipo="aprovada", contagem_id="C-1", id_item="501", codigo="SP-501", de_qtd=10, para_qtd=12,
             situacao="para_cima", quando="2026-10-26T12:10:00Z"),
        dict(quem, tipo="peca_gravada", contagem_id="C-1", id_item="501", codigo="SP-501", de_qtd=10, para_qtd=12,
             movimento_fracttal="4321", lote=1, quando="2026-10-26T12:20:00Z"),
        dict(quem, tipo="conflito", contagem_id="C-1", id_item="502", codigo="SP-502", de_qtd=5, para_qtd=3,
             quando="2026-10-26T12:21:00Z", dados={"motivo": "a peça se moveu no Fracttal depois da contagem"}),
        dict(quem, tipo="regua_gravada", id_item="501", codigo="SP-501", de_qtd=2, para_qtd=3, quando="2026-10-26T13:00:00Z"),
        dict(quem, tipo="peca_gravada", contagem_id="T-1", id_almoxarifado="99", id_item="777", codigo="SP-TST-001",
             de_qtd=5, para_qtd=3, movimento_fracttal="9999", quando="2026-10-26T14:00:00Z"),
    ])


def _linhas_da_auditoria(html):
    return re.findall(r'<tr[^>]*\bdata-fl-linha\b[^>]*>.*?</tr>', html, re.S)


def _visiveis(html):
    return [l for l in _linhas_da_auditoria(html) if not re.match(r'<tr[^>]*\bhidden\b', l)]


def test_auditoria_lista_e_filtra(app, inv, falso, monkeypatch):
    """A aba Auditoria (desenho 4.6): os eventos do livro do inventário, do mais novo ao mais velho, com o tipo (cor E palavra),
    o almoxarifado, a peça, a contagem e os números (de → para, o movimento do Fracttal). O filtro por tipo e a busca são da
    própria página (filtro-local.js: cada linha leva o data-f-tipo e o data-f-busca sem acento nem caixa), e o endereço com
    ?tipo= e ?busca= já chega filtrado. O motivo nunca aparece (é cifrado; a contagem aberta o mostra a quem revisa), o
    almoxarifado de teste fica de fora, e o nome de quem fez só vai a quem pode revisar (o PCM)."""
    from nexus.pcm.inventario import revisao as R
    assert set(R.ROTULO_EVENTO) == set(F.TIPOS_EVENTO)                       # todo tipo do livro tem nome na tela
    _cenario(inv)
    app.config["NEXUS_ALMOX_TESTE_IDS"] = "99"
    _historia(app)
    c = _pcm(app, monkeypatch)
    r = c.get(AUDITORIA)
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and falso.chamadas == []                     # a auditoria não fala com o Fracttal
    linhas = _linhas_da_auditoria(html)
    assert [re.search(r'data-f-tipo="(\w+)"', l).group(1) for l in linhas] == [
        "regua_gravada", "conflito", "peca_gravada", "aprovada", "peca_tirada"]
    assert "SP-TST-001" not in html and "9999" not in html                   # o almoxarifado de teste fica de fora
    gravada = linhas[2]
    assert "Peça gravada" in gravada and "SP-501" in gravada and "Fusível 10A" in gravada and "Almoxarifado Altair" in gravada
    # o de para, o movimento do Fracttal na coluna do retorno, o lote, e o link para a etapa Auditoria da contagem
    assert re.search(r"10\s*para\s*12", gravada) and 'href="/t/pcm/pecas/inventario/C-1#auditoria"' in gravada
    assert re.search(r'data-r="Retorno do Fracttal"><span class="alm-v">movimento 4321<', gravada)
    assert re.search(r'data-r="Lote" class="num"><span class="alm-v">1<', gravada)
    assert "26/10/2026 09:20" in gravada                                     # a hora de Brasília
    assert "Supervisora Campo" in gravada                                    # quem: o nome da ficha, para o PCM
    assert "fusivel 10a" in re.search(r'data-f-busca="([^"]*)"', gravada).group(1)
    # o selo pela família do evento (a cor só reforça a palavra): a gravação em verde, o conflito em vermelho, a revisão em azul
    assert "inv-selo--ok" in gravada and "inv-selo--info" in linhas[3] and "inv-selo--info" in linhas[4]
    assert "Conflito" in linhas[1] and "inv-selo--critico" in linhas[1] and "não gravada" in linhas[1]
    assert "Régua gravada" in linhas[0] and re.search(r"2\s*para\s*3", linhas[0]) and "C-1" not in linhas[0]
    # o motivo nunca (é cifrado no livro); a tela só diz que ele existe
    assert "motivo secreto" not in html and "se moveu no Fracttal" not in html
    assert "motivo cifrado" in linhas[4] and "motivo cifrado" not in linhas[2]
    # o filtro na própria página
    assert re.search(r'<select[^>]*name="tipo"[^>]*data-fl\b', html) and 'data-fl-texto="contem"' in html
    assert "filtro-local.js" in html and re.search(r'<option value="conflito"[^>]*>Conflito \(1\)', html)
    filtrada = c.get(f"{AUDITORIA}?tipo=conflito").get_data(as_text=True)
    assert [re.search(r'data-f-tipo="(\w+)"', l).group(1) for l in _visiveis(filtrada)] == ["conflito"]
    assert re.search(r'<option value="conflito"[^>]*\bselected\b', filtrada)
    buscada = c.get(f"{AUDITORIA}?busca=FUSÍVEL").get_data(as_text=True)
    assert len(_visiveis(buscada)) == 3 and 'value="FUSÍVEL"' in buscada      # as três da peça 501 (a régua também)
    # quem só olha (outro setor com a tela marcada): os eventos, sem o nome de quem fez
    from nexus.pcm import telas
    monkeypatch.setattr(telas, "pode_programar", lambda: False)
    olha = c.get(AUDITORIA).get_data(as_text=True)
    assert "Peça gravada" in olha and "Supervisora Campo" not in olha
    assert "ficha 92" not in olha and ">Quem</th>" not in olha               # nem o número da ficha, nem na busca


def test_auditoria_sem_livro_diz_e_nao_quebra(app, inv, falso, monkeypatch, tmp_path):
    """O livro do inventário que não se lê: a tela diz, e não mostra "nenhum evento" (seria mentira)."""
    _cenario(inv)
    (tmp_path / "inventario.json").write_text("{não é json", encoding="utf-8")
    F.limpar()
    r = _pcm(app, monkeypatch).get(AUDITORIA)
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "Auditoria do inventário" in html
    assert re.search(r'class="cn-erro" role="alert">[^<]*livro do inventário', html) and "Nenhum evento" not in html


# ── o visual ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_sem_cor_fora_de_token():
    """Cor só por token do nexus.css (nos dois temas): nada de #hex nem rgba() nos templates novos, nem no CSS do inventário."""
    base = RAIZ / "nexus" / "templates" / "pcm"
    for nome in ("inventario.html", "inventario_contagem.html", "_inventario_lote.html", "_almox_abas.html",
                 "inventario_auditoria.html", "_inventario_auditoria.html"):
        t = (base / nome).read_text("utf-8")
        assert not re.search(r"#[0-9a-fA-F]{3,8}\b", t) and "rgba(" not in t and "rgb(" not in t, nome
    css = (RAIZ / "nexus" / "static" / "pcm.css").read_text("utf-8")
    bloco = css[css.index("Inventário do almoxarifado (26/10/2026"):]
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", bloco) and "rgba(" not in bloco and "rgb(" not in bloco


def test_o_css_do_pcm_fecha_toda_chave():
    """Toda chave aberta no pcm.css se fecha (fora dos comentários). Caso real (26/10/2026): a junção das Tasks 8/9 com a 5/6
    perdeu o `}` do `@media (max-width:640px)` do fim do inventário, e o CSS da régua e da curadoria, que vinha depois, passou a
    valer só abaixo de 640 px: na tela larga a lista dos almoxarifados e os cartões da curadoria saíam sem estilo."""
    css = re.sub(r"/\*.*?\*/", "", (RAIZ / "nexus" / "static" / "pcm.css").read_text("utf-8"), flags=re.S)
    nivel = 0
    for ch in css:
        nivel += {"{": 1, "}": -1}.get(ch, 0)
        assert nivel >= 0
    assert nivel == 0


def test_o_401_da_sessao_encerrada_nao_vira_endereco():
    """O 401 do portão do Nexus nos pedidos de /os (a sessão que nasceu do Fracttal e perdeu o cookie dele) traz `login: true`
    e o endereço em `entrar`. Caso da revisão de 27/10/2026: o gravar, o continuar e o encerrar faziam `location.href =
    r.j.login`, e a página ia para "/true"; a régua e a curadoria punham "true" no link. Toda tela da ponte trata o
    `sessao_encerrada` à parte e só usa o `login` quando ele é texto."""
    contagem = (RAIZ / "nexus" / "templates" / "pcm" / "inventario_contagem.html").read_text("utf-8")
    ponte = (RAIZ / "nexus" / "static" / "pcm-ponte-inventario.js").read_text("utf-8")
    assert "location.href = r.j.login" not in contagem and contagem.count("entrarDeNovo(r.j)") == 3
    assert "j.sessao_encerrada && window.nexusEntrarDeNovo" in contagem and "typeof j.login === 'string'" in contagem
    assert "x.d.sessao_encerrada" in ponte and 'typeof login === "string"' in ponte


def test_a_sessao_que_caiu_recarrega_e_nao_injeta_a_pagina_de_login():
    """O pedaço do lote vem por `fetch` da ponte; com a sessão do Nexus caída, o portão manda ao /entrar, o `fetch` segue o
    redirecionamento e recebe 200 com a página de login, que ia parar DENTRO da contagem (estacionado da revisão das Tasks 5 e
    6, corrigido na revisão final de 27/10/2026). O `r.redirected` recarrega a página: o portão leva ao login com a volta."""
    contagem = (RAIZ / "nexus" / "templates" / "pcm" / "inventario_contagem.html").read_text("utf-8")
    i = contagem.index("fetch((window.nexusRota || String)(cx.dataset.url)")
    trecho = contagem[i:contagem.index("cx.innerHTML = html", i)]
    assert "if (r.redirected) { window.location.reload(); return; }" in trecho


def test_os_enderecos_nao_partem_da_raiz():
    """Endereço do Nexus nunca a partir da raiz (ele pode rodar debaixo de um prefixo): `{{ raiz }}` nos links e formulários."""
    base = RAIZ / "nexus" / "templates" / "pcm"
    for nome in ("inventario.html", "inventario_contagem.html", "_inventario_lote.html", "_almox_abas.html",
                 "inventario_auditoria.html", "_inventario_auditoria.html"):
        t = (base / nome).read_text("utf-8")
        assert not re.search(r'(?:href|action|src)="/(?!/)', t), nome
        assert not re.search(r"(?:fetch|location\.href\s*=)\s*\(?\s*['\"]/", t), nome


def test_a_peca_da_contagem_leva_o_nome_inteiro(app, inv, falso, monkeypatch):
    """O PCM, 16/11/2026: "Eu queria poder ver o nome da peça inteiro". Com a coluna Descrição no livro de itens do App, a peça
    da contagem leva o nome inteiro (`almoxarifado.nome_da_peca`) na leitura, que é de onde a Aprovação e a Auditoria tiram o
    nome; sem a coluna, o "Nome" de sempre."""
    _cenario(inv)
    assert L.ler(app.config)["itens"]["501"]["nome"] == "Fusível 10A"
    itens = [{"ID do item": str(i), "Código": f"SP-{i}", "Nome": nome, "Unidade": "UNIDADE", "Família": "Teste",
              "Avariado": "Não", "Ferramenta": "Não", "Início do ciclo": "x", "Lido": "Sim", "Descrição": desc}
             for i, nome, desc in ((501, "Fusível 10A", "Fusível 10A NH00 retardado"), (502, "Cabo 6 mm", ""))]
    _aba(inv, A.LIVRO_ITENS, A.ABA_ITENS, itens)
    visao.limpar()
    nomes = L.ler(app.config)["itens"]
    assert nomes["501"]["nome"] == "Fusível 10A NH00 retardado" and nomes["502"]["nome"] == "Cabo 6 mm"


def test_o_filtro_por_usina(app, inv, falso, monkeypatch):
    """03/12/2026, o PCM: "Nexus, inventário: filtro por usina. Hoje não dá para filtrar a lista por usina." Desde 22/12/2026 é a
    barra de todas as partes, na própria página: as linhas vêm todas, e o endereço com `?usina=` já chega com as outras
    escondidas. A usina que a lista não tem continua escolhida (o filtro que veio de outra parte não some calado)."""
    _cenario(inv)
    c = _pcm(app, monkeypatch)
    html = c.get(LISTA).get_data(as_text=True)
    opcao = '<option value="{0}" data-rotulo="{0}"{1}>{0}</option>'
    assert 'name="usina"' in html and opcao.format("Altair", "") in html
    so = c.get(LISTA, query_string={"usina": "Altair"}).get_data(as_text=True)
    assert 'Contagens recebidas (<span data-fl-conta="ct-f">1</span>)' in so and opcao.format("Altair", " selected") in so
    outra = c.get(LISTA, query_string={"usina": "Outra usina"}).get_data(as_text=True)
    assert 'Contagens recebidas (<span data-fl-conta="ct-f">0</span>)' in outra and opcao.format("Outra usina", " selected") in outra
    assert re.search(r'<tr data-fl-linha[^>]* data-f-ver="esperam" hidden>', outra)
    assert "Nenhuma contagem com esses filtros." in outra


def test_os_numeros_das_contagens_sao_filtros(app, inv, falso, monkeypatch):
    """Os números do alto (22/12/2026) contam e filtram: cada linha diz a situação dela, e o endereço com `?ver=` chega com o
    número marcado e as outras linhas escondidas. Um `ver` que não existe é ignorado. São quatro, no molde de Garantias: o total
    está no título da lista, não num número."""
    _cenario(inv)
    c = _pcm(app, monkeypatch)
    def linhas(ver):
        html = c.get(LISTA, query_string={"ver": ver}).get_data(as_text=True)
        return html, re.findall(r'<tr data-fl-linha[^>]*>', html)
    html, trs = linhas("")
    chips = dict(re.findall(r'data-fl-chip="(\w*)".*?<b class="kb-kpi-v[^"]*">(\d+)</b>', html, re.S))
    assert chips == {"esperam": "1", "gravando": "0", "gravada": "0", "conflito": "0"}
    assert 'Contagens recebidas (<span data-fl-conta="ct-f">1</span>)' in html
    assert len(trs) == 1 and "hidden" not in trs[0]
    html, trs = linhas("gravada")
    assert re.search(r'data-fl-chip="gravada" aria-current="page"', html) and trs[0].endswith(" hidden>")
    html, trs = linhas("inventada")
    assert not re.search(r'data-fl-chip="\w+" aria-current="page"', html) and "hidden" not in trs[0]


def test_o_andamento_abre_no_grupo_inventario_com_a_conta_do_mes(app, inv, falso, monkeypatch):
    """Inventário → Andamento (21/12/2026): a auditoria do mês por cliente e por usina, só leitura. A conta é a do
    `andamento.py` (provada em tests/test_pcm_inventario_andamento.py); aqui, que a página abre, marca a parte dela e traz os
    números e a lista, e que o filtro de situação que não existe é ignorado."""
    _semear_almox(inv)
    _publicar(inv, _linha("C-1", "L1", "501", "3"))
    c = _pcm(app, monkeypatch)
    r = c.get("/t/pcm/pecas/inventario/andamento")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    sub = html.split('aria-label="Partes do inventário"')[1].split("</nav>")[0]
    assert re.search(r'href="/t/pcm/pecas/inventario/andamento" aria-current="page">Andamento', sub)
    for texto in ("Auditadas no mês", "Em andamento", "A refazer", "Nunca auditadas", "Por cliente"):
        assert texto in html
    assert c.get("/t/pcm/pecas/inventario/andamento?situacao=inventada").status_code == 200


def test_o_estoque_filtra_por_cliente_e_usina(app, inv, falso, monkeypatch):
    """O filtro de cliente e de usina do Estoque (21/12/2026, o PCM: "filtro por cliente e por usina na tela principal"): os
    dois campos no filtro da página, e o Por almoxarifado dentro do filtro (a linha de cada almoxarifado diz o cliente e a
    usina dela)."""
    _semear_almox(inv)
    c = _pcm(app, monkeypatch)
    html = c.get("/t/pcm/pecas").get_data(as_text=True)
    filtro = html.split('data-alm-filtro')[1].split("</form>")[0]
    assert 'name="cliente"' in filtro and 'name="usina"' in filtro and 'name="almox"' in filtro
    lista = html.split('data-fl-nome="alm-lista"')[1].split("</table>")[0]
    assert re.search(r'<tr data-fl-linha data-f-almox="[^"]+" data-f-cliente="[^"]*" data-f-usina="[^"]*"', lista)
