"""O vídeo wall de 6 telas (01/12/2026; `?tv=1&telas=6`).

Levi, 01/12/2026: "eu queria que a gente tivesse uma vista para 6 telas, certo? E aí o mapa é em 3x2 [...] 3 em cima, 3
embaixo [...] o mapa pegaria as 2 do meio. As 2 da direita ficariam ali pelas ocorrências mais recentes e localização
dos técnicos, e a da esquerda ficaria o que está em aberto". A página ocupa a parede inteira numa janela só: a grade é
3 x 2 exata (cada coluna 1/3 da largura, cada linha metade da altura), sem espaço entre as células, e cada painel tem a
margem dentro da própria tela: nada cai na emenda. A de 1 tela segue como era."""
from pathlib import Path

from test_equipe_mapa_ml import com_mapa_base  # noqa: F401
from test_equipe_parede import _cos_falso
from test_equipe_tela import EMAIL, PCM, _entrar, _html, banco, pontos, relogio, setor  # noqa: F401

RAIZ = Path(__file__).resolve().parents[1]


def test_seis_telas_em_3x2(cliente, pontos, setor, com_mapa_base, monkeypatch):  # noqa: F811
    _cos_falso(monkeypatch)
    st, html = _html(_entrar(cliente, EMAIL[PCM]), query_string={"tv": "1", "telas": "6"})
    assert st == 200 and 'class="eqtv eqtv--seis"' in html
    meio = html.split('<main class="eqtv-meio eqtv-seis">', 1)[1]
    # o HTML: o Monitoramento com alarme, o mapa, as ocorrências e os técnicos (a posição na parede é do CSS: desde
    # 01/12/2026 as ocorrências e os técnicos à esquerda e o Monitoramento nas 2 telas da direita)
    posicoes = [meio.index(x) for x in ('class="eqtv-mon"', 'class="eqtv-mapa"', 'eqtv-tl eqtv-tl--oc', 'eqtv-tl eqtv-tl--tec')]
    assert posicoes == sorted(posicoes)
    oc = meio.split("eqtv-tl eqtv-tl--oc", 1)[1].split("eqtv-tl eqtv-tl--tec", 1)[0]
    tec = meio.split("eqtv-tl eqtv-tl--tec", 1)[1]
    assert "Ocorrências mais recentes" in oc and "Queda total" in oc and "Naira Teste na usina desde" in oc
    assert "Técnicos agora" in tec and "Naira Teste" in tec and "na Usina Alfa Teste desde" in tec
    # as duas à vista ao mesmo tempo: sem os botões de troca e sem a visão escondida
    assert "data-tv-visao-bt" not in html and 'data-tv-visao="' not in html
    assert '<div class="eqtv-visao" data-tv-visao-so="tecnicos">' in tec
    assert '<div class="eqtv-visao" data-tv-visao-so="ocorrencias">' in oc
    # o título e o relógio no alto do mapa (o cabeçalho de cima atravessaria as 3 telas), uma vez só
    mapa = meio.split('class="eqtv-mapa"', 1)[1].split("eqtv-tl eqtv-tl--oc", 1)[0]
    assert html.count('class="eqtv-hora"') == 1 and 'class="eqtv-hora"' in mapa and "eqtv-estado" in mapa
    assert 'href="/t/campo/equipe"' in mapa or "Sair" in mapa
    # o mapa e o resto do vídeo wall de sempre (o Brasil inteiro, a contagem)
    assert 'data-tv-tipo="usinas" aria-pressed="true"' in mapa and "data-tv-brasil" in mapa and "críticas" in mapa


def test_a_de_uma_tela_segue_igual(cliente, pontos, setor, com_mapa_base, monkeypatch):  # noqa: F811
    _cos_falso(monkeypatch)
    _entrar(cliente, EMAIL[PCM])
    for q in ({"tv": "1"}, {"tv": "1", "telas": "9"}):
        _st, html = _html(cliente, query_string=q)
        assert "eqtv--seis" not in html and '<main class="eqtv-meio eqtv-tres">' in html
        assert 'data-tv-visao-bt="tecnicos"' in html and 'data-tv-visao-so="tecnicos" hidden' in html
        assert html.index('<header class="eqtv-cab">') < html.index("<main")


def test_o_botao_do_video_wall_de_6_telas(cliente, pontos, setor, com_mapa_base):  # noqa: F811
    _st, html = _html(_entrar(cliente, EMAIL[PCM]))
    assert "tv=1&amp;telas=6" in html and "6 telas" in html


def test_a_grade_3x2_sem_espaco_entre_as_telas():
    css = (RAIZ / "nexus" / "static" / "campo.css").read_text(encoding="utf-8")
    bloco = css.split(".eqtv-seis{", 1)[1].split("}", 1)[0]
    assert "grid-template-columns:repeat(3,minmax(0,1fr))" in bloco and "grid-template-rows:repeat(2,minmax(0,1fr))" in bloco
    assert "gap:0" in bloco
    # 01/12/2026 (Levi: "Ocorrências mais recentes e técnicos agora vão para o lado esquerdo e usinas com problema agora
    # vão para o lado direito"; e o Monitoramento no lugar delas: "vai pegar duas telas da direita")
    # 02/12/2026: o Monitoramento com alarme só na tela de cima, à direita, e as barras na de baixo
    for regra in (".eqtv--seis .eqtv-mon{grid-column:3;grid-row:1}", ".eqtv--seis .eqtv-bar{grid-column:3;grid-row:2}",
                  ".eqtv--seis .eqtv-mapa{grid-column:2;grid-row:1 / span 2",
                  ".eqtv--seis .eqtv-tl--oc{grid-column:1;grid-row:1", ".eqtv--seis .eqtv-tl--tec{grid-column:1;grid-row:2",
                  ".eqtv-tres > .eqtv-tl{grid-column:1;grid-row:1}", ".eqtv-tres > .eqtv-mon{grid-column:3;grid-row:1}"):
        assert regra in css, regra
