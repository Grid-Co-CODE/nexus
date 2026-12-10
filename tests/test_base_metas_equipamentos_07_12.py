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
    # desde 10/12/2026 o cartão não abre mais a janela (o par se decide nele: test_base_equipamentos_ligar_no_cartao_10_12);
    # a rota ficou, e segue levando a usina aberta
    assert "abrirJanela" not in _js("cadastro-depara.js")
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


# --- a segunda rodada do mesmo dia (07/12/2026, Levi, com os prints da Aruanã) ---

def test_fontes_de_dados_enxuta_e_o_fracttal_numa_linha():
    """"Essa parte onde tem fonte de dados de Fractal é comicamente grande [...] olha quanto espaço vazio tem"."""
    h = _tela()
    sec = h.split('id="fontes"')[1].split("</section>")[0]
    assert 'class="eq-corpo eq-fontes-corpo"' in sec
    assert '<label class="dpx-sr" for="eq-fonte">' in sec and "Ligar uma fonte: digite o nome ou a chave" in sec
    assert "Já vem a mais parecida com esta usina.</p>" not in sec             # virou a dica do campo
    fr = sec.split('id="passo-fracttal"')[1]
    assert fr.count('class="eq-fr-linha"') == 2 and "<h3" not in fr            # um cartão de uma linha, sem título à parte
    assert 'data-fr-trocar aria-controls="eq-fr-ligar"' in fr and 'id="eq-fr-ligar"' in fr and "{% if u.fracttal %} hidden{% endif %}" in fr
    css = (RAIZ / "static" / "cadastro.css").read_text(encoding="utf-8")
    assert ".eq-fontes-corpo>.dpx--embutido{display:contents}" in css and ".eq-fontes-corpo .dpx-cartoes{padding:0" in css
    assert ".eq-fracttal{margin-top:16px" not in css
    js = _js("cadastro-equipamentos.js")
    assert "document.querySelector('[data-fr-trocar]')" in js and "f.hidden = !abre" in js
    # o cadastro-depara.js acha o lido, o Ler de novo e os cartões DENTRO do #dpx: o display:contents não tira do DOM
    assert "document.getElementById('dpx')" in _js("cadastro-depara.js")


def test_o_que_falta_nasce_recolhido_sem_o_texto_de_abertura():
    """"Essas informações que ficam no início não servem pra porra nenhuma. Ninguém lê isso [...] Eu quero que essa
    planilha aí de o que falta, ela seja recolhível"."""
    h = _tela()
    abre = h.split('id="eq-virada"')[1].split(">")[0]
    assert " open" not in abre                                                # nasce recolhido
    assert "eq-virada-intro" not in h and "eq-virada-legenda" not in h and "De onde vem cada valor" not in h
    assert "Ver o que falta" in h and "Recolher" in h
    js = _js("cadastro-equipamentos-resolver.js")
    assert 'localStorage.getItem(CHAVE) === "1"' in js and '"toggle"' in js
    css = (RAIZ / "static" / "cadastro.css").read_text(encoding="utf-8")
    assert ".eq-virada[open] .eq-va-recolher{display:inline}" in css and "eq-virada-legenda" not in css


def test_o_nao_leu_hoje_diz_o_que_e_e_so_com_a_leitura_de_hoje():
    """Levi: "Inversor 08. Hoje no 1.8. Não leu hoje. Como assim não leu hoje?"."""
    js = _js("cadastro-equipamentos.js")
    assert "não leu hoje'" not in js and "' · hoje no '" not in js
    assert "' · ligado ao ' + exib(outro)" in js and "(l.hoje || !f.leuHoje ? '' : ' · não mandou dado hoje')" in js
    assert "leuHoje: !c.fonte_hoje_erro" in _js("eq-ligacao.js")


@pytest.mark.skipif(not shutil.which("node"), reason="sem o node")
def test_sem_a_leitura_de_hoje_nenhum_inversor_diz_que_nao_mandou(tmp_path):
    """O Nexus não abre a API PV: a plataforma devolve `fonte_hoje_erro` e todo `na_fonte_hoje` falso. Antes, TODOS os
    inversores diziam "não leu hoje"; agora nenhum (não se sabe). Com a leitura, só o que faltou."""
    import json
    prog = (_js("eq-ligacao.js") + "\nvar L = globalThis.EqLigacao;\n"
            "function cart(err){return [{supervisorio_id: 7, fonte: 'pv', plant_id: 1, fonte_nome: 'API PV', edita_inversor: true,"
            " fonte_hoje_erro: err, alvos: [{nome: 'INVERSOR08'}], linhas: [{id: '8', fonte: 'Inversor 08', na_fonte_hoje: false,"
            " alvo: {nome: 'INVERSOR08'}}]}];}\n"
            "var a = L.fontesPorChave(cart('pedido só de leitura do Nexus: sem abrir a API PV'))[7][0];\n"
            "var b = L.fontesPorChave(cart(''))[7][0];\n"
            "console.log(JSON.stringify({a: a.leuHoje, b: b.leuHoje, hoje: b.linhas[0].hoje}));")
    f = tmp_path / "hoje.js"
    f.write_text(prog, encoding="utf-8")
    r = subprocess.run(["node", str(f)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == {"a": False, "b": True, "hoje": False}
