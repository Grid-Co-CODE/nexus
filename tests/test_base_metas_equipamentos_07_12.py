"""Base › Metas e equipamentos, a rodada de 07/12/2026 (Levi, seis itens com os prints da Boa Esperança do Sul e da
Aruanã):
1. "mudei as strings botei para redistribuir e não desitriubuiu poha nenhuma": o Distribuir potência, sem kWp vazio,
   redistribui pelas strings em cada cabine, com o mesmo total;
2. "Sinto falta de uma barra de carregamento justificando a demora": a faixa no alto com o que acontece e os segundos;
3. "Você clica em ligar a e aparece uma janela pequena onde não tem nem o nome da UFV filtrado": a usina aberta vai para
   a janela da plataforma;
4. "Em escolha a fonte, quero que seja digitável para filtrar": a fonte digitável;
5. "esses problemas de nome no fractal não tem o que fazer, só façamos as ligações e aceitemos, tem que ter na parte da
   fonte de dados a ligação com o fractal": o tema do Fracttal sai e o bloco Fracttal volta em Fontes de dados; e as
   duas diferenças juntas numa frase deixam de virar um texto só (a Lyon I, a Monte Aprazível...).
Mais o aviso do Salvar, que dizia "ainda vale pela aba" depois de 29/11/2026 (a Sala lê só o Nexus)."""
import shutil
import subprocess
from pathlib import Path

import pytest

from nexus.cadastro import telas_equipamentos as T

RAIZ = Path(__file__).resolve().parents[1] / "nexus"


def _js(nome):
    return (RAIZ / "static" / nome).read_text(encoding="utf-8")


def _tela():
    return (RAIZ / "templates" / "cadastro" / "equipamentos.html").read_text(encoding="utf-8")


def test_as_diferencas_juntas_numa_frase_viram_uma_por_vez_e_o_fracttal_e_aceito():
    pend = [{"id": 264, "titulo": "Thopen - Lyon I (Sol Maior I)", "motivos": [
        "Nome no Fracttal: “—” na aba, “Thopen - Sol Maior I - TO” no Nexus; Potência da usina (kWp): 7205.0 na aba, — no "
        "Nexus"]}]
    temas = {t["id"]: t for t in T.temas_da_virada(pend)}
    assert "Nome no Fracttal" not in temas
    (u,) = temas["Potência da usina (kWp)"]["usinas"]
    assert u["detalhe"] == "Equipamentos do Nexus: — · Aba antiga: 7205.0"
    # a frase com "; " que NÃO é uma lista de diferenças (o motivo da chave antiga) segue inteira
    chave = [{"id": 28, "titulo": "Aruanã", "motivos": [
        "a aba Equipamentos tem a usina também na(s) chave(s) “Aruanã (56)”, que o Nexus não tem, e os leitores ficariam em "
        "dobro: é o nome antigo, e sai quando os leitores deixarem a aba; não ligue a chave antiga à usina"]}]
    assert [t["id"] for t in T.temas_da_virada(chave)] == ["chave"]


def test_o_distribuir_redistribui_pelas_strings_com_o_mesmo_total_na_cabine():
    js = _js("cadastro-equipamentos.js")
    i = js.index("function distribuir()")
    corpo = js[i:js.index("function salvar(", i)]
    assert "x.strings_esperadas_qtd / ns" in corpo and "tot * x.strings_esperadas_qtd" in corpo
    assert "kWp redistribuído pelas strings" in corpo and "Nada para redistribuir" in corpo


@pytest.mark.skipif(not shutil.which("node"), reason="sem o node")
def test_a_conta_da_redistribuicao_no_node(tmp_path):
    """A mesma conta do editor, num grupo: a Boa Esperança do Sul 2 com 2.1 a 2.5 em 16 strings e a 2.6 em 20, todas com
    355,696 kWp hoje: o total (2.134,176) fica, e cada um vai a total x strings / soma das strings."""
    js = _js("cadastro-equipamentos.js")
    i = js.index("var grupos = {}, rd = 0;")
    j = js.index("desenhar();", i)
    trecho = js[i:j]
    prog = ("var st = {inversores: [" + ",".join(
        f'{{cabine: "c2", potencia_kwp: 355.696, strings_esperadas_qtd: {s}}}' for s in (16, 16, 16, 16, 16, 20)) + "]};\n"
            + trecho + "\nconsole.log(JSON.stringify({rd: rd, kwp: st.inversores.map(function (x) { return x.potencia_kwp; })}));")
    f = tmp_path / "conta.js"
    f.write_text(prog, encoding="utf-8")
    r = subprocess.run(["node", str(f)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    import json
    out = json.loads(r.stdout)
    assert out["rd"] == 6
    assert out["kwp"][:5] == [341.468] * 5 and out["kwp"][5] == 426.835
    assert abs(sum(out["kwp"]) - 355.696 * 6) < 0.01                   # o total da cabine fica (a menos do arredondamento)


def test_a_faixa_de_carregamento():
    h = _tela()
    assert 'id="eq-carregando"' in h and "eq-carregando.js" in h and 'data-carregando="Lendo de novo' in h
    js = _js("eq-carregando.js")
    assert "window.eqCarregando = function" in js and '"submit"' in js and "pageshow" in js
    assert 'window.eqCarregando("Abrindo a usina…")' in _js("cadastro-equipamentos-abrir.js")
    assert "window.eqCarregando('Salvando a estrutura no banco…')" in _js("cadastro-equipamentos.js")
    css = (RAIZ / "static" / "cadastro.css").read_text(encoding="utf-8")
    assert ".eq-carregando{position:fixed" in css and "top:var(--topo, 60px)" in css and "prefers-reduced-motion:no-preference" in css


def test_a_janela_ligar_a_leva_a_usina_aberta():
    assert "data-usina=\"{{ u.nome }}\"" in (RAIZ / "templates" / "cadastro" / "_depara_painel.html").read_text(encoding="utf-8")
    assert "'&usina=' + encodeURIComponent(us)" in _js("cadastro-depara.js")
    import inspect
    fonte = inspect.getsource(T._janela_depara)
    assert 'q["usina"] = usina' in fonte and "[:120]" in fonte


def test_a_fonte_e_o_fracttal_digitaveis():
    h = _tela()
    form = h.split('class="eq-form eq-guarda eq-fonte-ligar"')[1].split("</form>")[0]
    assert 'data-lista="eq-fontes-livres"' in form and 'name="chave_nova"' in form and "<select" not in form
    assert 'id="passo-fracttal"' in h and 'data-lista="eq-fr-nomes"' in h and "torre_base.equipamentos_fracttal" in h
    assert 'id="eq-fr-nomes">{{ fr_nomes|tojson }}' in h and "lista-sugestoes.js" in h
    js = _js("cadastro-equipamentos.js")
    assert "Escolha a fonte na lista (digite para filtrar)" in js and "stopImmediatePropagation" in js
    assert "raiz.listaSugestoesReligar = function" in _js("lista-sugestoes.js")
    assert "window.listaSugestoesReligar(painel)" in _js("cadastro-equipamentos-abrir.js")


@pytest.mark.skipif(not shutil.which("node"), reason="sem o node")
def test_os_scripts_tem_sintaxe_valida():
    for f in ("eq-carregando.js", "lista-sugestoes.js", "cadastro-equipamentos.js", "cadastro-equipamentos-abrir.js",
              "cadastro-equipamentos-resolver.js", "cadastro-depara.js"):
        r = subprocess.run(["node", "--check", str(RAIZ / "static" / f)], capture_output=True, text=True)
        assert r.returncode == 0, (f, r.stderr)
