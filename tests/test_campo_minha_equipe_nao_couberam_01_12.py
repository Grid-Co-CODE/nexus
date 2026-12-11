"""Minha equipe: o "Não couberam na semana" à vista, em cartões cinza, para o supervisor incluir na semana.

Levi, 01/12/2026: "eu queria aquele não couberam na semana, que fica lá no quadro da semana do PCM, entendeu? E aí vai de
acordo com a equipe. Você pode incluir isso aí, o que não coube, e aí pode ser uma barra com cada cardzinho OS dessa,
cinza, não sei, e aí se o supervisor quiser, ele consegue incluir na semana, algo assim, sabe?"

O que estes testes seguram: a faixa logo abaixo do kanban (não mais o `<details>` fechado dentro do Backlog), com o
resumo no título e um cartão cinza por tarefa (OS, usina, tarefa, tipo, horas e o motivo); ela segue a equipe, a usina e
a busca; vazia, não aparece; e cada cartão tem o que o JS usa: `draggable`, o índice do item da janela (`data-pend`), o
corpo que abre a janela (`data-abrir`), o botão "Incluir na semana" e os controles de dia e turno escondidos. O arrastar
e o incluir (o `pcm-quadro.js` e o `minha-equipe.js`) foram provados num navegador sem janela (relatório da entrega).

Fixtures: as da Minha equipe de 30/11 (`pagina`: Ciclano Chefe é o Responsável O&M da Altair e da Brodowski 1; a 19600
da Altair não coube, a 19601 é da Coração 1, de outro responsável). Nomes de mentira (repositório público)."""
import json

import pytest
from test_campo_minha_equipe_30_11 import BRODOWSKI, CICLANO, _html, _visivel, pagina  # noqa: F401
from test_campo_responsaveis import banco, tela  # noqa: F401  (fixtures)


def _faixa(html):
    """A faixa do "Não couberam na semana" (da abertura da seção até o fim dela)."""
    assert '<section class="me-nc"' in html
    return html.split('<section class="me-nc"', 1)[1].split("</section>", 1)[0]


def _dados(html):
    return json.loads(html.split('id="q-dados">', 1)[1].split("</script>", 1)[0])


@pytest.fixture
def mais_uma(app, pagina):
    """Mais uma que não coube: a 19610 da Brodowski 1 (equipe SP Norte 02), sem motivo."""
    from pathlib import Path
    f = Path(app.config["NEXUS_PCM_FONTE"])
    d = json.loads(f.read_text(encoding="utf-8"))
    d["semanas"][0]["pendentes"].append({
        "os_id": "19610", "usina": BRODOWSKI, "codigo": "THPN-BWK100", "cliente": "Thopen", "cluster": "SP Norte 02",
        "tarefa": "Limpeza do quadro de comando", "tipo": "Preventiva", "duracao": 1.5, "motivo": ""})
    f.write_text(json.dumps(d), encoding="utf-8")


def test_nao_couberam_a_vista_em_cartoes(pagina, logado):
    html = _html(logado, responsavel=CICLANO)
    # não é mais o <details> fechado dentro do Backlog: é a faixa à vista, logo abaixo do kanban
    assert '<details class="me-pend">' not in html
    grade = html.split('<div class="me-grade">', 1)[1]
    assert grade.index('<section class="me-kanban"') < grade.index('<section class="me-nc"') \
        < grade.index('<div class="me-blocos">')
    faixa = _faixa(html)
    # o título com o resumo (o número, as usinas e as horas), uma vez só
    cab = faixa.split("</header>", 1)[0]
    assert "Não couberam na semana" in cab and "1 tarefa de 1 usina · 2,5 h" in cab
    assert faixa.count("Não couberam na semana") == 1
    # o cartão cinza: OS · usina, a tarefa, o tipo, as horas e o motivo; a da Coração 1 não é dele
    assert faixa.count('class="q-cartao me-nc-cartao"') == 1
    assert "OS 19600 · Altair" in faixa and "Troca do fusível" in faixa
    assert "Corretiva" in faixa and "2,5 h" in faixa and "Sem capacidade" in faixa
    assert "19601" not in faixa
    # os cartões numa linha que rola de lado (a geometria foi provada no navegador; aqui, a regra do CSS)
    from pathlib import Path
    css = (Path(__file__).resolve().parents[1] / "nexus" / "static" / "campo.css").read_text(encoding="utf-8")
    regra = css.split(".me-nc-rolo{", 1)[1].split("}", 1)[0]
    assert "overflow-x:auto" in regra and "grid-auto-flow:column" in regra
    assert '"nc lado"' in css


def test_nao_couberam_segue_a_equipe_e_a_usina(mais_uma, logado):
    faixa = _faixa(_html(logado, responsavel=CICLANO))
    assert "OS 19600 · Altair" in faixa and "OS 19610 · Brodowski 1" in faixa
    assert "2 tarefas de 2 usinas · 4,0 h" in faixa
    # a equipe: a SP Norte 02 só tem a da Brodowski 1 (desde 11/12/2026 a faixa leva todas e esconde as outras: o que
    # conta é o que está à vista)
    faixa = _faixa(_visivel(_html(logado, responsavel=CICLANO, equipe="SP Norte 02")))
    assert "OS 19610" in faixa and "OS 19600" not in faixa and "1 tarefa de 1 usina · 1,5 h" in faixa
    # a usina
    faixa = _faixa(_visivel(_html(logado, responsavel=CICLANO, usina="Altair")))
    assert "OS 19600" in faixa and "OS 19610" not in faixa
    # a busca, como no Quadro
    faixa = _faixa(_visivel(_html(logado, responsavel=CICLANO, q="fusível")))
    assert "OS 19600" in faixa and "OS 19610" not in faixa


def test_nao_couberam_vazio_nao_mostra_a_faixa(pagina, logado):
    # a Brodowski 1 não tem nenhuma que não coube; a SP Norte 02 também não
    for q in ({"usina": "Brodowski 1"}, {"equipe": "SP Norte 02"}):
        html = _visivel(_html(logado, responsavel=CICLANO, **q))       # a faixa fica na página, escondida
        assert 'class="me-nc"' not in html and "Não couberam na semana" not in html, q
        assert html.count("data-pend=") == 0, q


def test_o_cartao_cinza_tem_o_incluir_e_e_arrastavel(pagina, logado):
    html = _html(logado, responsavel=CICLANO)
    faixa = _faixa(html)
    cartao = faixa.split('class="q-cartao me-nc-cartao"', 1)[1].split('<div class="q-pend-ctr', 1)[0]
    # o índice do item é o da janela do Quadro (a mesma lista `itens` do q-dados)
    i = int(cartao.split('data-pend="', 1)[1].split('"', 1)[0])
    assert _dados(html)["itens"][i]["os"] == "19600"
    assert 'data-os="19600"' in cartao and 'draggable="true"' in cartao
    # o corpo abre a janela do cartão (o `data-abrir` que o pcm-quadro.js liga), com o teclado
    assert 'data-abrir role="button" tabindex="0"' in cartao and 'aria-label="Abrir a OS 19600: Troca do fusível"' in cartao
    # o botão "Incluir na semana" (um <button>: Enter e espaço de graça) e os controles de dia e turno escondidos
    assert '<button type="button" class="me-nc-incluir" data-me-incluir aria-expanded="false"' in cartao
    assert "Incluir na semana</button>" in cartao
    assert '<div class="q-pend-ctr me-nc-ctr" hidden></div>' in faixa
    # o dia e o turno vêm do mesmo modelo do Quadro
    assert '<template id="q-tpl-pend">' in html and "data-pend-inserir" in html
    # o "na fila" que o `marcar()` do Quadro acende (a classe `q-na-fila` no cartão, pelo data-os)
    assert 'class="me-nc-fila"' in cartao
