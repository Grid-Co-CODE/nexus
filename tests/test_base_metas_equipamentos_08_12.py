"""Base › Metas e equipamentos, a rodada de 08/12/2026 (Levi, com os prints das Chaves do supervisório):
1. "falei que tudo o que tivesse lista fosse digitável / a poha do ligar a chave de metas e equipamentos aparece todo
   bugado e nem dá para digitar": o <select> nativo + o campo "ou" viraram UM campo digitável (lista-sugestoes.js), com a
   opção de ligar uma chave nova que não está na aba;
2. "gostaria que destacasse o que falta na tela, além dessas barras do lado do nome": a faixa "Faltam N coisas nesta
   usina" no alto da usina aberta, cada item levando à seção que resolve, e a seção com a borda da cor."""
import shutil
import subprocess
from pathlib import Path

import pytest

from nexus.cadastro import telas_equipamentos as T
# os autouse que limpam as cópias guardadas (o livro por 1 min, o De-para por 2): sem eles, a usina ligada aqui vazava
# para o teste do Ligar pela aba, que roda depois e via "nada a ligar"
from test_base_equipamentos import JSON_, _sem_copias, app_eq, banco, cfg, cli  # noqa: F401
from test_base_equipamentos_depara_fontes import CFG, _limpo, plataforma  # noqa: F401

RAIZ = Path(__file__).resolve().parents[1] / "nexus"


def _js(nome):
    return (RAIZ / "static" / nome).read_text(encoding="utf-8")


def _tela():
    return (RAIZ / "templates" / "cadastro" / "equipamentos.html").read_text(encoding="utf-8")


def test_opcoes_da_chave_sugeridas_primeiro_e_a_ja_ligada_com_o_dono():
    sug = [{"chave": "Pedra do Sal", "porque": "nome parecido", "inversores": 1}]
    todas = [{"chave": "Pedra do Sal", "usina_aba": "Pedra do Sal", "inversores": 1, "dono": ""},
             {"chave": "Brodowski 1 (90)", "usina_aba": "Brodowski", "inversores": 2, "dono": "Thopen - Brodowski"},
             {"chave": "Aruanã", "usina_aba": "Aruanã", "inversores": 10, "dono": ""}]
    ops = T.opcoes_chave(sug, todas)
    assert [o["rotulo"] for o in ops] == [
        "Pedra do Sal · nome parecido (1 inv.)",                     # a sugerida, uma vez só
        "Brodowski 1 (90) · Brodowski (2 inv.) · já ligada a Thopen - Brodowski",
        "Aruanã (10 inv.)"]                                          # usina_aba igual à chave: não repete
    assert ops[1]["dono"] == "Thopen - Brodowski" and ops[0]["dono"] == ops[2]["dono"] == ""
    assert all(o["rotulo"].startswith(o["chave"]) for o in ops)     # digita-se pela chave


def _x(**kw):
    x = {"id": 7, "kwp": 1000.0, "pot": "fecha", "fracttal": ["Thopen - X - SP"],
         "resumo": {"chaves": ["X"], "inversores": 4, "kwp_inversores": 1000.0}}
    x.update(kw)
    return x


def test_faltas_cada_luz_vira_frase_com_a_secao_que_resolve():
    painel = {"fontes": []}
    falt = T.faltas_da_usina(_x(fracttal=[], resumo={"chaves": [], "inversores": 0, "kwp_inversores": 0}), painel, {})
    assert [(f["onde"], f["tom"]) for f in falt] == [
        ("fontes", "critico"), ("passo-fracttal", "critico"), ("passo-chave", "critico"), ("passo-estrutura", "alerta")]
    assert falt[0]["texto"] == "Nenhuma fonte de dados chega a esta usina"
    # sem a leitura do De-para (a plataforma fora), "nenhuma fonte" não se afirma
    assert all(f["onde"] != "fontes" for f in T.faltas_da_usina(_x(), painel, {}, dp_erro="sem ponte"))


def test_faltas_kwp_que_nao_fecha_com_a_conta_e_a_fonte_com_alerta():
    painel = {"fontes": [{"fonte_nome": "API PV", "luz": "alerta", "alertas": [{"texto": "2 inversores sem ligação"}]}]}
    falt = T.faltas_da_usina(_x(pot="nao_fecha", kwp=1000.0, resumo={"chaves": ["X"], "inversores": 4,
                                                                      "kwp_inversores": 800.0}), painel, {})
    assert falt[0] == {"texto": "API PV: 2 inversores sem ligação", "onde": "fontes", "tom": "alerta"}
    assert falt[1]["onde"] == "passo-estrutura" and falt[1]["tom"] == "critico"
    assert "(800 kWp nos inversores, 1.000 kWp no Registro mestre)" in falt[1]["texto"]
    assert "kWp kWp" not in falt[1]["texto"]


def test_faltas_leva_o_tema_do_conferir_so_quando_pede_alguem():
    virada = {"temas": [{"nome": "Potência da usina (kWp)", "quem": "Performance", "usinas": [{"id": 7}]},
                        {"nome": "Chave antiga na aba", "quem": T.NINGUEM, "usinas": [{"id": 7}]},
                        {"nome": "UF", "quem": "Fracttal", "usinas": [{"id": 8}]}]}
    falt = T.faltas_da_usina(_x(), {"fontes": [{"luz": "ok"}]}, virada)
    assert falt == [{"texto": "Conferir no Nexus: Potência da usina (kWp) (quem corrige: Performance)",
                     "onde": "eq-virada", "tom": "alerta"}]
    assert T.faltas_da_usina(_x(), {"fontes": [{"luz": "ok"}]}, {}) == []      # nada falta


def test_a_chave_e_um_campo_digitavel_sem_select():
    h = _tela()
    form = h.split('class="eq-form eq-guarda eq-chave-ligar"')[1].split("</form>")[0]
    assert "<select" not in form and 'name="chave_nova"' not in form and "eq-ou" not in h
    assert 'id="eq-chave"' in form and 'data-lista="eq-chaves-aba"' in form and 'type="hidden" name="chave"' in form
    assert 'data-novo="Ligar a chave nova “{}” (não está na aba)"' in form
    assert 'id="eq-chaves-aba">{{ painel.opcoes_chave|tojson }}' in form
    js = _js("cadastro-equipamentos.js")
    assert "porRot[o.rotulo] = o; porChave[semC(o.chave)] = o;" in js
    assert "chavesEl.textContent = JSON.stringify(opsC.map(function (o) { return o.rotulo; }));" in js


def test_a_faixa_do_que_falta_e_as_secoes_com_a_cor():
    h = _tela()
    assert 'class="eq-faltas' in h and 'data-eq-falta="{{ f.onde }}"' in h and "Nada falta nesta usina" in h
    for sec in ('id="fontes"', 'id="passo-fracttal"', 'id="passo-chave"', 'id="passo-estrutura"'):
        trecho = h.split(sec)[0][-400:] + h.split(sec)[1][:400]
        assert "eq-secao-falta" in trecho, sec
    css = (RAIZ / "static" / "cadastro.css").read_text(encoding="utf-8")
    assert ".eq-falta--critico" in css and ".eq-faltas--alerta" in css and ".eq-secao-falta" in css
    assert ".eq-chave-nova" not in css and ".eq-ou" not in css
    js = _js("cadastro-equipamentos.js")                                # o clique abre o <details> fechado
    assert "closest('[data-eq-falta]')" in js and "if (n.tagName === 'DETAILS') n.open = true;" in js


def test_a_tela_renderiza_a_faixa_e_o_campo(app_eq, cli, plataforma):  # noqa: F811
    app_eq.config.update(CFG)
    assert cli.post("/t/base/equipamentos/ligar-aba", data={}).status_code in (302, 303)
    html = cli.get("/t/base/equipamentos?usina=2").get_data(as_text=True)
    assert '<select id="eq-chave"' not in html and 'id="eq-chaves-aba"' in html
    assert "Faltam " in html and "coisas nesta usina" in html and "Sem chave do supervisório" in html
    assert 'href="#passo-chave"' in html and "eq-secao-falta--critico" in html


@pytest.mark.skipif(not shutil.which("node"), reason="sem o node")
def test_o_script_tem_sintaxe_valida():
    r = subprocess.run(["node", "--check", str(RAIZ / "static" / "cadastro-equipamentos.js")], capture_output=True,
                       text=True)
    assert r.returncode == 0, r.stderr
