"""Performance › ETMs › Satélite, a rodada de 09/12/2026 (Levi, com três prints da tela):

1. "esses textos que sobram tem que ir para uma exclamação ao lado do nome estações meteorológicas";
2. "fodase esse histórico sinceramente. eu pedi pra guardar?" (sai da tela; o livro segue guardando);
3. "quero tudo centralizado, cabeçalho e células";
4. "essas listas estão feias demais, tem que estar no estilo grid" (a lista do Nexus no lugar do datalist);
5. "Usinas que recebem satélite quero abaixo de Ver o satélite de uma usina e quero recolhido";
6. "tem que ter um botão de 'pesquisar' e uma barra de carregamento" e as cores: POA linha sólida laranja, GHI linha
   sólida azul, SARAH-3 e INPE tracejados vermelhos."""
import json
import re
from pathlib import Path

import pytest

from nexus.performance import satelite_controle as SC

URL = "/t/performance/etm/satelite"
RAIZ = Path(__file__).resolve().parents[1]
USINA_NOVA = {"id": 9001, "nome": "Usina Teste Sul", "cliente": "Cliente Teste", "kwp": 1234.5}


@pytest.fixture
def pagina(app, tmp_path, logado, monkeypatch):
    from nexus.torres.performance import etm_satelite_tela as T
    app.config["NEXUS_ETM_SATELITE_ARQUIVO"] = str(tmp_path / "satelite.json")
    SC.limpar()
    monkeypatch.setattr(T, "_usinas_do_cadastro", lambda: ([USINA_NOVA], ""))
    monkeypatch.setattr(T, "_usinas_com_coordenada",
                        lambda: ([{"id": 42, "nome": "Usina Teste Norte", "cliente": "Cliente Teste"}], {}, ""))
    yield logado.get(URL).get_data(as_text=True)
    SC.limpar()


def _caixa_do_explica(html):
    return html.split('class="gc-explica-caixa"')[1].split("</section>")[0]


def test_os_textos_foram_para_o_exclamacao_ao_lado_do_titulo(pagina):
    titulo = pagina.split('class="gc-titulo-explica"')[1].split("</div>")[0]
    assert "Validação de dados" in titulo and 'class="gc-explica"' in titulo
    caixa = _caixa_do_explica(pagina)
    for txt in ("O coletor preenche toda noite", "Como o satélite é escolhido", "abaixo de 60%",
                "Lista inicial de 02/12/2026", "clique em Pesquisar"):
        assert txt in caixa, txt
    fora = pagina.replace(caixa, "")
    assert "O coletor preenche toda noite" not in fora and "Como o satélite é escolhido" not in fora
    assert 'class="sat-regra"' not in pagina and "cn-pergunta" not in pagina


def test_o_historico_das_decisoes_saiu_da_tela(pagina):
    assert "Histórico das decisões" not in pagina and "sat-hist" not in pagina
    assert "lista inicial do pedido do Levi" not in pagina


def test_a_consulta_vem_primeiro_e_a_lista_embaixo_recolhida(pagina):
    assert pagina.index('id="sat-h-cons"') < pagina.index('id="sat-h-lista"')
    tag = re.search(r'<details[^>]*id="sat-lista"[^>]*>', pagina).group(0)
    assert " open" not in tag
    corpo = pagina.split('id="sat-lista"')[1].split("</details>")[0]
    assert "Usinas que recebem satélite" in corpo and 'id="sat-abrir"' in corpo


def test_a_consulta_busca_no_pesquisar_com_a_barra(pagina):
    form = pagina.split('id="sat-cons-form"')[1].split("</form>")[0]
    assert 'type="submit"' in form and "Pesquisar" in form and 'id="sat-c-pesquisar"' in form
    assert 'id="sat-c-carga"' in pagina and "Buscando no SARAH-3, no INPE, no GOES-19, no LSA SAF e no BD" in pagina
    # mexer na usina ou no período não busca sozinho: só o envio do formulário
    js = pagina.split("var URL_CONS")[1].split("})();")[0]
    assert "addEventListener('submit'" in js and "addEventListener('input', talvez)" not in js and "talvez" not in js


def test_as_listas_sao_as_do_nexus_e_nao_o_datalist(pagina):
    assert "<datalist" not in pagina and " list=" not in pagina
    for lista in ("sat-c-usinas", "sat-usinas", "sat-abas"):
        assert f'data-lista="{lista}"' in pagina and f'<script type="application/json" id="{lista}">' in pagina
    dados = json.loads(pagina.split('id="sat-usinas-dados">')[1].split("</script>")[0])
    assert dados == {"Usina Teste Sul · Cliente Teste": {"id": 9001, "kwp": 1234.5}}
    assert json.loads(pagina.split('id="sat-usinas">')[1].split("</script>")[0]) == ["Usina Teste Sul · Cliente Teste"]
    assert "lista-sugestoes.js" in pagina


def test_a_lista_do_nexus_abre_dentro_da_janela():
    # a janela modal fica numa camada por cima da página: presa ao <body>, a lista abria por trás dela
    js = (RAIZ / "nexus/static/lista-sugestoes.js").read_text(encoding="utf-8")
    assert 'c.closest("dialog")' in js and "dono.appendChild(menu)" in js


def regra_de(css, sel):
    return re.search(re.escape(sel) + r"\{([^}]*)\}", css).group(1)


def test_as_tabelas_centralizadas_e_as_cores_das_linhas():
    css = (RAIZ / "nexus/static/etm_satelite.css").read_text(encoding="utf-8")
    regra = lambda sel: re.search(re.escape(sel) + r"\{([^}]*)\}", css).group(1)       # noqa: E731
    assert "text-align:center" in regra(".sat-tabela th") and "text-align:center" in regra(".sat-tabela td")
    assert "text-align:center" in regra(".sat-n-col,.sat-tabela th.sat-n-col") and "text-align:right" not in css
    poa, ghi = regra(".sat-s-etm-ipoa"), regra(".sat-s-etm")
    sarah, inpe = regra(".sat-s-sarah"), regra(".sat-s-inpe")
    # desde 10/12/2026 as cores são tokens de série (a mesma cor na Satélite e na Análise; severidade não pinta série)
    assert "--serie-poa" in poa and "dasharray" not in poa                         # POA: laranja sólida
    assert "--serie-ghi" in ghi and "dasharray" not in ghi                         # GHI: azul sólida
    assert "--serie-satelite" in sarah and "dasharray" in sarah                    # SARAH-3: vermelha tracejada
    # INPE: amarela pastel tracejada (10/12/2026, Levi: "o satélite do SARAH-3 e do INPE estão com a mesma cor [...] Bota
    # um amarelo meio pastel no INPE")
    assert "--serie-inpe" in inpe and "dasharray" in inpe
    assert sarah.split("dasharray:")[1] != inpe.split("dasharray:")[1]             # e dá para dizer qual é qual
    tokens = (RAIZ / "nexus/static/nexus.css").read_text(encoding="utf-8")
    escuro, claro = tokens.split(':root[data-tema="claro"]{', 1)
    for nome, matiz in (("--serie-poa", "laranja"), ("--serie-ghi", "azul"), ("--serie-satelite", "vermelho"),
                        ("--serie-inpe", "amarelo pastel")):
        assert nome + ":" in escuro and nome + ":" in claro.split("}", 1)[0], (nome, matiz)   # nos dois temas
    analise = (RAIZ / "nexus/static/etm_analise.css").read_text(encoding="utf-8")
    assert "--serie-ghi" in regra_de(analise, ".ea-s-ghi") and "--serie-poa" in regra_de(analise, ".ea-s-poa")
