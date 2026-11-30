"""Base › Metas e equipamentos, o "Conferir no Nexus" explicado (30/11/2026). Levi, na tabela por tema: "esse registro é o
que? Registro mestre? [...] Aba o quê? Que caralho de aba? [...] Que caralho é Nexus? [...] eu tenho que saber quem é que eu
vou cobrar [...] fractal tá de tal jeito, no registro mestre tá de tal jeito"; o Nome "centralizado e um pouco maior"; e
"quando eu clico na usina [...] recarrega a página inteira".

- cada diferença com o nome do lugar de cada valor (Registro mestre, Equipamentos do Nexus, Fracttal, Aba antiga) e cada
  tema com quem corrige;
- o kWp é Registro × soma dos inversores do Nexus (o que a Sala usa), não Registro × aba: nas 13 usinas de 30/11 a aba e
  a soma eram iguais (medido), e a usina cujo Registro bate com a soma vai para "nada a fazer";
- o Fracttal com a UF do Registro mestre ao lado: a Ponto Belo 1 é de Ponto Belo/ES no Registro e "- BA" no Fracttal;
- a usina abre embaixo sem recarregar (cadastro-equipamentos-abrir.js), com os scripts do painel calando a rodada anterior.
Os nomes de usina são os de 30/11/2026; o resto, de mentira."""
import json
import re
from pathlib import Path

import pytest

from nexus.cadastro import telas_equipamentos as T

RAIZ = Path(__file__).resolve().parents[1] / "nexus"


def _sup(sid, uid, chave, **k):
    return dict({"supervisorio_id": sid, "usina_id": uid, "usina_supervisorio": chave, "excluido": False, "principal": True,
                 "substitui_aba": False, "usina_exibicao": None, "full_om": False, "string_box": False}, **k)


def _inv(iid, uid, sid, kwp):
    return {"inversor_id": iid, "usina_id": uid, "supervisorio_id": sid, "cabine_id": None, "nome": f"Inversor {iid}",
            "ordem": iid, "potencia_kwp": kwp, "excluido": False, "strings_esperadas_qtd": None,
            "equipamento_supervisorio": None, "equipamento_id": None, "codigo_fracttal": None}


# Diamantino: Registro 3.284,4, os 2 inversores somam 6.629,56 (= a aba). Ipixuna: o Registro (3.270) bate com a soma
# (3.250, -0,6%) e só a aba antiga diferia. Aruanã: a chave antiga "Aruanã (56)" na aba, "ARU100" no Nexus.
EST = {"supervisorios": [_sup(1, 79, "Diamantino (31)"), _sup(2, 92, "Ipixuna"), _sup(3, 28, "ARU100"),
                         _sup(4, 31, "Ponto Belo 1"), _sup(5, 147, "Rio do Peixe")],
       "cabines": [],
       "inversores": [_inv(10, 79, 1, 3314.78), _inv(11, 79, 1, 3314.78), _inv(12, 92, 2, 3250.0), _inv(13, 28, 3, 100.0),
                      dict(_inv(14, 79, 1, 999.0), excluido=True)]}
FICHA = {31: {"cidade": "Ponto Belo", "uf": "ES"}, 147: {"cidade": "Rio do Peixe", "uf": "PB"}}
PEND = [
    {"id": 79, "titulo": "Diamantino", "motivos": [
        "o kWp da usina é 6.629,56 kWp na aba e 3.284,4 kWp no Registro mestre (-50%), e a Sala passaria a usar o do "
        "Registro: confira o Registro mestre"]},
    {"id": 92, "titulo": "Ipixuna 1 e 2", "motivos": [
        "o kWp da usina é 3.079,125 kWp na aba e 3.270 kWp no Registro mestre (+6%), e a Sala passaria a usar o do "
        "Registro: confira o Registro mestre"]},
    {"id": 28, "titulo": "Aruanã", "motivos": [
        "a aba Equipamentos tem a usina também na(s) chave(s) “Aruanã (56)”, que o Nexus não tem, e os leitores ficariam "
        "com a usina em dobro (a da aba e a do Nexus): é o nome antigo"]},
    {"id": 31, "titulo": "Ponto Belo 1", "motivos": [
        "Nome no Fracttal: “Axis - Ponto Belo 1 - PE” na aba, “Axis - Ponto Belo 1 - BA” no Nexus"]},
    {"id": 147, "titulo": "Rio do Peixe I e II", "motivos": [
        "Nome no Fracttal: “Apolo - Rio do Peixe - PB” na aba, “Apolo - Rio do Peixe 1 e 2 - PB” no Nexus"]},
]


def _temas(pend=PEND):
    return {t["id"]: t for t in T.temas_da_virada(pend, EST, FICHA)}


def test_o_kwp_e_registro_mestre_contra_a_soma_dos_inversores_do_nexus():
    t = _temas()["kwp"]
    assert t["quem"] == "Registro mestre" and "a Sala usa a soma dos inversores" in t["o_que_fazer"]
    (u,) = t["usinas"]
    (l,) = u["linhas"]
    # o excluído (999 kWp) não soma
    assert l["pares"] == [{"fonte": "Registro mestre", "valor": "3.284,4 kWp"},
                          {"fonte": "Equipamentos do Nexus", "valor": "6.629,56 kWp em 2 inversores"}]
    assert l["nota"] == "o Registro está 50% abaixo da soma"


def test_o_registro_que_bate_com_os_inversores_nao_tem_o_que_corrigir():
    t = _temas()["kwp_aba"]
    assert [u["titulo"] for u in t["usinas"]] == ["Ipixuna 1 e 2"] and t["quem"] == T.NINGUEM
    assert t["o_que_fazer"].startswith("Nada a fazer")
    assert [p["fonte"] for p in t["usinas"][0]["linhas"][0]["pares"]] == ["Registro mestre", "Equipamentos do Nexus", "Aba antiga"]


def test_a_chave_antiga_mostra_a_chave_do_nexus_ao_lado():
    (u,) = _temas()["chave"]["usinas"]
    assert u["detalhe"] == "Equipamentos do Nexus: “ARU100” · Aba antiga: “Aruanã (56)”"


def test_o_fracttal_com_a_uf_do_registro_mestre_e_quem_corrige():
    t = _temas()["Nome no Fracttal"]
    assert t["quem"] == "Fracttal"
    pb, rp = sorted(t["usinas"], key=lambda u: u["id"])
    (l,) = pb["linhas"]
    assert [(p["fonte"], p["valor"]) for p in l["pares"]] == [
        ("Fracttal", "“Axis - Ponto Belo 1 - BA”"), ("Aba antiga", "“Axis - Ponto Belo 1 - PE”"), ("Registro mestre", "Ponto Belo/ES")]
    assert l["nota"] == "a UF do Fracttal (BA) não é a do Registro mestre (ES): corrigir no Fracttal"
    assert rp["linhas"][0]["nota"] == ""                                # a Rio do Peixe: só o nome novo do Fracttal
    # sem nenhuma UF trocada, ninguém corrige
    (s,) = [x for x in T.temas_da_virada([PEND[4]], EST, FICHA) if x["id"] == "Nome no Fracttal"]
    assert s["quem"] == T.NINGUEM


def test_o_bloco_nao_repete_a_chave_antiga_e_conta_as_usinas_da_tabela(monkeypatch):
    monkeypatch.setitem(T._VIRADA, "pendentes", {28: ["A chave “ARU100” não vale no lugar da aba porque: a aba "
                                                      "Equipamentos tem a usina também na(s) chave(s) “Aruanã (56)”, que o "
                                                      "Nexus não tem, e os leitores ficariam em dobro"]})
    monkeypatch.setitem(T._VIRADA, "rodando", False)
    aba = {"chaves": {"Aruanã (56)": {"inversores": [{"nome": "Inversor 1"}]},
                      "Sem Dono": {"inversores": [{"nome": "Inversor 1"}]},
                      "ARU100": {"inversores": [{"nome": "Inversor 1"}]}}}
    v = T._virada(EST, aba, {28: "Aruanã", 79: "Diamantino"}, FICHA)
    assert v["n_com_diferenca"] == 1 and [t["id"] for t in v["temas"]] == ["chave"]
    assert v["fora_do_nexus"] == ["Sem Dono"]                           # a "Aruanã (56)" já está no tema
    # a usina que segue sem motivo aparece com o nome, e não some da conta: a do Registro "sem conferência"; a que tem chave
    # no Nexus e não está no Registro mestre (o `valer_prontas` não a olha), "fora do Registro" (as 259 a 264 de 30/11)
    assert "Diamantino" in v["sem_conferencia"] and "usina 92" not in v["sem_conferencia"]
    assert "usina 92" in v["fora_do_registro"] and "Diamantino" not in v["fora_do_registro"]
    assert "Fora do Registro mestre" in _tela()


def _tela():
    return (RAIZ / "templates" / "cadastro" / "equipamentos.html").read_text(encoding="utf-8")


def test_a_tela_explica_os_quatro_lugares_e_quem_corrige():
    html = _tela()
    for termo in ("<dt>Registro mestre</dt>", "<dt>Equipamentos do Nexus</dt>", "<dt>Fracttal</dt>", "<dt>Aba antiga</dt>"):
        assert termo in html, termo
    assert "a aba Equipamentos do BD_Performance" in html and "Desde 29/11/2026 a Sala de controle lê o cadastro" in html
    assert '<span class="eq-tema-quem-rot">Quem corrige</span> <b>{{ t.quem }}</b>' in html
    assert '<span class="eq-tema-fonte">{{ p.fonte }}</span>' in html
    assert "ainda pela aba Equipamentos" not in html and "Vale na Sala.</strong>" not in html
    css = (RAIZ / "static" / "cadastro.css").read_text(encoding="utf-8")
    regra = css[css.index(".eq-temas tbody th{"):]
    regra = regra[:regra.index("}")]
    assert "16px" in regra and "text-align:center" in regra and "vertical-align:middle" in regra


def test_a_usina_abre_embaixo_sem_recarregar():
    html = _tela()
    # a tabela por tema, a lista e o "Abrir a usina embaixo" do Resolver
    assert html.count('data-eq-abrir="') == 3 and 'id="eq-acoes"' in html and "cadastro-equipamentos-abrir.js" in html
    js = (RAIZ / "static" / "cadastro-equipamentos-abrir.js").read_text(encoding="utf-8")
    for x in ("fetch(href", "DOMParser", "history.pushState", 'getElementById("usina-aberta")', "window.__eqSujo",
              "s.async = false", "location.href = href", "popstate"):
        assert x in js, x
    # os scripts do painel rodam de novo: todo ouvinte do document e da window se cala na rodada anterior
    for nome, chave in (("cadastro-equipamentos.js", "editor"), ("cadastro-depara.js", "depara")):
        fonte = (RAIZ / "static" / nome).read_text(encoding="utf-8")
        assert f"minha = VEZ.{chave} = (VEZ.{chave} || 0) + 1" in fonte
        for m in re.finditer(r"(document|window)\.addEventListener\('[^']+', function \([^)]*\) \{(.{0,80})", fonte, re.S):
            assert "viva()" in m.group(2), (nome, m.group(0))
    dp = (RAIZ / "static" / "cadastro-depara.js").read_text(encoding="utf-8")
    assert dp.index("'use strict';") < dp.index("var VEZ")                # o 'use strict' segue valendo


# ── o Resolver (30/11/2026, Levi: "tem que ter um check [...] aparece já o cardzinho ali só para eu salvar"; "só admin
#    grava o kWp") ────────────────────────────────────────────────────────────────────────────────────────────────────
from nexus.cadastro import conferencia_resolvida as CR  # noqa: E402


def _usina_do(tema, pend=PEND, dp=None, confirmadas=None):
    (t,) = [t for t in T.temas_da_virada(pend, EST, FICHA, confirmadas) if t["id"] == tema]
    for x in t["usinas"]:
        x["resolver"] = T._resolver(tema, x, FICHA, dp)
    return t["usinas"]


def test_o_resolver_do_kwp_sugere_a_soma_e_mostra_o_antes_em_mwp():
    (x,) = _usina_do("kwp")
    r = x["resolver"]
    assert (r["tipo"], r["sugerido"], r["antes_mwp"], r["n_inv"], r["botao"]) == ("kwp", "6.629,56", "3,2844", 2, "Salvar")
    assert r["lugar"] == "Registro mestre › Diamantino › Potência real" and "A Sala passa a usar" in r["motivo_card"]
    assert T._mwp_txt(6629.56) == "6,62956" and T._kwp_digitado("6.629,56") == T._kwp_digitado("6629.56") == 6629.56
    assert T._kwp_digitado("0") is None and T._kwp_digitado("abc") is None
    # o ponto de milhar do pt-BR: "1.200" é 1.200 kWp (o teste da rota pegou 1,2)
    assert T._kwp_digitado("1.200") == 1200 and T._kwp_digitado("6.629") == 6629 and T._kwp_digitado("1000") == 1000


def test_o_check_da_chave_antiga_olha_a_fonte():
    dono = {"usina": "ARU100", "fonte_nome": "API PV", "pior": "ok", "luz": "ok", "chave": "ARU100", "usina_id": 28}
    (x,) = _usina_do("chave", dp={"por_usina": {28: [dono]}, "sem_usina": [], "erro": ""})
    r = x["resolver"]
    assert r["tipo"] == "confirmar" and r["check"] == {"estado": "ok", "texto": "A fonte já chega pela chave do Nexus: "
                                                                                "API PV › “ARU100”."}
    assert r["muda"] == [{"rotulo": "Fica", "valor": "“ARU100”", "onde": "Equipamentos do Nexus", "campo": ""},
                         {"rotulo": "Deixa de ser cobrado", "valor": "“Aruanã (56)”", "onde": "Aba antiga", "campo": ""}]
    # a fonte ainda manda o nome antigo e ele não chega em usina nenhuma: não confirma
    (x,) = _usina_do("chave", dp={"por_usina": {}, "sem_usina": [{"usina": "Aruanã (56)", "fonte_nome": "API PV"}],
                                  "erro": ""})
    assert x["resolver"]["check"]["estado"] == "erro" and "ainda manda “Aruanã (56)”" in x["resolver"]["check"]["texto"]
    (x,) = _usina_do("chave", dp={"por_usina": {}, "sem_usina": [], "erro": ""})
    assert x["resolver"]["check"]["estado"] == "erro"                 # nenhuma fonte chega
    (x,) = _usina_do("chave", dp={"erro": "ConnectionError"})
    assert x["resolver"]["check"]["estado"] == "neutro"               # sem a leitura: confirma pelo que sabe


def test_o_fracttal_com_a_uf_trocada_nao_confirma_daqui():
    pb, rp = sorted(_usina_do("Nome no Fracttal"), key=lambda x: x["id"])
    assert pb["resolver"]["tipo"] == "fora" and "corrigir no Fracttal" in pb["resolver"]["check"]["texto"]
    assert rp["resolver"]["tipo"] == "confirmar" and rp["resolver"]["check"]["estado"] == "ok"


def test_a_confirmacao_tira_a_usina_e_volta_se_a_diferenca_mudar():
    (x,) = _usina_do("chave")
    assert x["diferenca_chave"] == CR.chave(28, "chave", [x["linhas"][0]["texto"]]) and len(x["diferenca_chave"]) == 40
    assert not [t for t in T.temas_da_virada(PEND, EST, FICHA, {x["diferenca_chave"]}) if t["id"] == "chave"]
    outro = [dict(PEND[2], motivos=[PEND[2]["motivos"][0].replace("Aruanã (56)", "Aruanã (57)")])]
    (t,) = T.temas_da_virada(outro, EST, FICHA, {x["diferenca_chave"]})          # outro nome antigo: volta
    assert t["id"] == "chave"


def test_o_livro_esta_no_catalogo():
    from nexus.dados import catalogo, explica
    l = catalogo.LIVRO_POR_NOME[CR.LIVRO]
    assert set(l.abas) == {CR.ABA} and set(l.so_cresce) == {CR.ABA} and catalogo.aba_segue_a_regra(CR.ABA)
    f = next(x for x in catalogo.FATOS if x.id == "diferenca_confirmada")
    assert "1 linha = 1 confirmação" in f.grao and {"data", "usina", "pessoa"} <= set(f.dims)
    assert 15 <= len(explica.RESUMO["diferenca_confirmada"]) <= 75 and explica.PARA_QUE["diferenca_confirmada"].endswith(".")
    assert not {"nome", "email", "texto"} & set(CR.CAB)                # regra 8: a API do banco tem leitura aberta


def test_a_tela_tem_o_resolver_com_check_e_card():
    html = _tela()
    assert 'class="eq-res-abrir"' in html and 'data-res-acao="kwp"' in html and 'data-res-acao="confirmar"' in html
    assert "{% if session.get('admin') %}" in html and "Só o administrador grava o kWp no Registro mestre." in html
    assert "O que vai mudar" in html and "Motivo: {{ r.motivo_card }}" in html and "cadastro-equipamentos-resolver.js" in html
    js = (RAIZ / "static" / "cadastro-equipamentos-resolver.js").read_text(encoding="utf-8")
    assert "d <= 5" in js and "card.hidden = !ok" in js and '"Content-Type": "application/json"' in js


# as rotas, com o cadastro e o banco falsos do test_base_equipamentos.py
from test_base_equipamentos import JSON_, app_eq, banco, cfg, cli  # noqa: E402,F401

from nexus.cadastro import depara_fontes as DF  # noqa: E402

EST_ROTA = {"supervisorios": [_sup(1, 1, "Brodowski"), _sup(2, 2, "Matões 100")], "cabines": [],
            "inversores": [_inv(10, 1, 1, 500.0), _inv(11, 1, 1, 500.0), _inv(12, 2, 2, 400.0)]}
MOT_KWP = ("A chave “Brodowski” não vale no lugar da aba porque: o kWp da usina é 1.000 kWp na aba e 800 kWp no Registro "
           "mestre (-20%), e a Sala passaria a usar o do Registro: confira o Registro mestre. A estrutura ficou gravada")
MOT_CHAVE = ("A chave “Matões 100” não vale no lugar da aba porque: a aba Equipamentos tem a usina também na(s) chave(s) "
             "“Matões (5)”, que o Nexus não tem, e os leitores ficariam em dobro. A estrutura ficou gravada")


@pytest.fixture
def rota(monkeypatch, cli):
    monkeypatch.setattr(T, "_leituras", lambda forcar=False: (EST_ROTA, {"chaves": {}, "erro": ""}))
    monkeypatch.setattr(DF, "ler_lista", lambda cfg, forcar=False: {"fontes": [
        {"id": "apipv", "nome": "API PV", "usinas": [{"usina": "Matões 100", "pior": "ok"}]}], "erro": ""})
    monkeypatch.setitem(T._VIRADA, "pendentes", {1: [MOT_KWP], 2: [MOT_CHAVE]})
    monkeypatch.setitem(T._VIRADA, "rodando", False)
    CR.limpar()
    yield cli
    CR.limpar()


def _chave_na_tela(cli, uid, tema):
    html = cli.get("/t/base/equipamentos").get_data(as_text=True)
    m = re.search(r'data-usina="%d" data-tema="%s" data-chave="([0-9a-f]{40})"' % (uid, re.escape(tema)), html)
    assert m, (uid, tema)
    return m.group(1), html


def test_o_kwp_grava_no_registro_mestre_so_dentro_dos_5_por_cento(rota, app_eq):
    ch, html = _chave_na_tela(rota, 1, "kwp")
    assert 'value="1.000"' in html                                    # a soma dos 2 inversores já vem escrita
    corpo = {"usina": 1, "tema": "kwp", "chave": ch, "acao": "kwp"}
    j = rota.post("/t/base/equipamentos/resolver", json=dict(corpo, kwp="1.200"), headers=JSON_).get_json()
    assert not j["ok"] and "20% longe da soma" in j["erro"]
    j = rota.post("/t/base/equipamentos/resolver", json=dict(corpo, kwp="1.000"), headers=JSON_).get_json()
    assert j["ok"] and "Potência real de 0,8 para 1 MWp" in j["aviso"], j
    from nexus.cadastro.telas import servico
    with app_eq.app_context():
        assert servico().registro("usinas", "1").valores["potencia_real"] == 1.0


def test_o_kwp_sem_administrador_nao_grava(rota):
    ch, _ = _chave_na_tela(rota, 1, "kwp")
    with rota.session_transaction() as s:
        s["admin"] = False
    r = rota.post("/t/base/equipamentos/resolver", json={"usina": 1, "tema": "kwp", "chave": ch, "acao": "kwp",
                                                          "kwp": "1.000"}, headers=JSON_)
    assert r.status_code in (302, 403)                                # a tela fecha, ou a rota recusa


def test_a_confirmacao_grava_no_livro_e_a_usina_sai_da_tabela(rota, banco, monkeypatch):
    ch, html = _chave_na_tela(rota, 2, "chave")
    assert "A fonte já chega pela chave do Nexus: API PV › “Matões 100”." in html
    corpo = {"usina": 2, "tema": "chave", "chave": ch, "acao": "confirmar"}
    j = rota.post("/t/base/equipamentos/resolver", json=corpo, headers=JSON_).get_json()
    assert not j["ok"] and "Entre com o seu login" in j["erro"]        # a senha de administrador não diz quem é
    # a Ana entra pelo login e tem a tela no setor (Performance): `pode_abrir`
    monkeypatch.setattr(T, "pode_abrir", lambda: True)
    with rota.session_transaction() as s:
        s["usuario"] = {"email": "ana@gridco.com.br", "nome": "Ana"}
    r = rota.post("/t/base/equipamentos/resolver", json=corpo, headers=JSON_)
    assert r.is_json, (r.status_code, r.headers.get("Location"), r.get_data(as_text=True)[:300])
    j = r.get_json()
    assert j["ok"] and "Nada mudou no cadastro nem na Sala" in j["aviso"], j
    (l,) = banco.linhas(CR.LIVRO, CR.ABA)
    assert (int(l["usina_id"]), l["tema"], l["diferenca_chave"]) == (2, "chave", ch) and len(l["pessoa_hmac"]) > 10
    assert "ana" not in json.dumps(l)                                  # nada pessoal em claro
    html = rota.get("/t/base/equipamentos").get_data(as_text=True)
    assert f'data-chave="{ch}"' not in html
    # a mesma chave de novo: a diferença já saiu da tabela
    r = rota.post("/t/base/equipamentos/resolver", json=corpo, headers=JSON_)
    assert r.status_code == 409


def test_a_diferenca_que_mudou_nao_grava(rota):
    r = rota.post("/t/base/equipamentos/resolver", json={"usina": 2, "tema": "chave", "chave": "0" * 40,
                                                          "acao": "confirmar"}, headers=JSON_)
    assert r.status_code == 409 and "mudou ou já foi resolvida" in r.get_json()["erro"]
