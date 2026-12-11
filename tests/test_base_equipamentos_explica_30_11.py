"""Base › Metas e equipamentos, o bloco do alto. Nasceu em 30/11/2026 como "Conferir no Nexus" (Levi: "eu tenho que saber
quem é que eu vou cobrar"; o Nome "centralizado e um pouco maior"; "quando eu clico na usina [...] recarrega a página
inteira") e virou "O que falta no cadastro" em 11/12/2026 (Levi, com os prints da Aruanã e da Taguaí: "está comparando
muito com a aba antiga. O importante é que é o de para funcionar"):

- só o que atrapalha a Sala: a fonte sem de-para (o de-para da plataforma), a chave sem inversor, o kWp dos inversores
  que não fecha com o Registro mestre e o Registro sem kWp; nada vem da aba antiga;
- cada valor com o nome do lugar dele (Registro mestre, Equipamentos do Nexus) e cada tema com quem corrige;
- o kWp é Registro × soma dos inversores do Nexus (o que a Sala usa), e o Resolver grava o kWp no Registro (só admin);
- a usina abre embaixo sem recarregar (cadastro-equipamentos-abrir.js).
Os nomes de usina são os de 30/11/2026; o resto, de mentira."""
import json  # noqa: F401
import re
from pathlib import Path

import pytest

from nexus.cadastro import telas_equipamentos as T
from nexus.cadastro import conferencia_resolvida as CR

RAIZ = Path(__file__).resolve().parents[1] / "nexus"


def _sup(sid, uid, chave, **k):
    return dict({"supervisorio_id": sid, "usina_id": uid, "usina_supervisorio": chave, "excluido": False, "principal": True,
                 "substitui_aba": False, "usina_exibicao": None, "full_om": False, "string_box": False}, **k)


def _inv(iid, uid, sid, kwp):
    return {"inversor_id": iid, "usina_id": uid, "supervisorio_id": sid, "cabine_id": None, "nome": f"Inversor {iid}",
            "ordem": iid, "potencia_kwp": kwp, "excluido": False, "strings_esperadas_qtd": None,
            "equipamento_supervisorio": None, "equipamento_id": None, "codigo_fracttal": None}


# Diamantino: Registro 3.284,4, os 2 inversores somam 6.629,56. Ipixuna: o Registro (3.270) bate com a soma (3.250, -0,6%).
# Aruanã: a chave no Nexus, de-para da fonte ok (o caso de 11/12/2026: só a aba antiga a chamava de "Aruanã (56)").
# Ponto Belo 1: chave sem inversor. Sapopema: Registro sem kWp. Rio do Peixe: a fonte chega sem as strings esperadas.
# Araçoiaba IA e IB: o kWp de uma no Registro da outra. A chave 9 é de uma usina fora do Registro mestre.
EST = {"supervisorios": [_sup(1, 79, "Diamantino (31)"), _sup(2, 92, "Ipixuna"), _sup(3, 28, "ARU100"),
                         _sup(4, 31, "Ponto Belo 1"), _sup(5, 147, "Rio do Peixe"), _sup(6, 200, "Sapopema"),
                         _sup(7, 301, "Araçoiaba IA"), _sup(8, 302, "Araçoiaba IB"), _sup(9, 999, "Sem Registro"),
                         dict(_sup(10, 998, "Apagada"), excluido=True)],
       "cabines": [],
       "inversores": [_inv(10, 79, 1, 3314.78), _inv(11, 79, 1, 3314.78), _inv(12, 92, 2, 3250.0), _inv(13, 28, 3, 100.0),
                      dict(_inv(14, 79, 1, 999.0), excluido=True), _inv(15, 147, 5, 500.0), _inv(16, 200, 6, 750.0),
                      _inv(17, 301, 7, 1000.0), _inv(18, 302, 8, 2000.0)]}
USINAS = [{"id": 79, "titulo": "Diamantino", "nome": "Diamantino", "kwp": 3284.4},
          {"id": 92, "titulo": "Ipixuna 1 e 2", "nome": "Ipixuna", "kwp": 3270.0},
          {"id": 28, "titulo": "Aruanã", "nome": "Aruanã", "kwp": 100.0},
          {"id": 31, "titulo": "Ponto Belo 1", "nome": "Ponto Belo 1", "kwp": 900.0},
          {"id": 147, "titulo": "Rio do Peixe I e II", "nome": "Rio do Peixe", "kwp": 500.0},
          {"id": 200, "titulo": "Sapopema", "nome": "Sapopema", "kwp": None},
          {"id": 301, "titulo": "Araçoiaba da Serra IA", "nome": "Araçoiaba IA", "kwp": 2000.0},
          {"id": 302, "titulo": "Araçoiaba da Serra IB", "nome": "Araçoiaba IB", "kwp": 1000.0}]
DP = {"luzes": {28: "ok", 147: "critico"}, "erro": "",
      "por_usina": {28: [{"fonte": "apipv", "fonte_nome": "API PV", "luz": "ok", "alertas": []}],
                    147: [{"fonte": "apipv", "fonte_nome": "API PV", "luz": "critico",
                           "alertas": [{"nivel": "critico", "texto": "sem strings esperadas: string morta não acusa"}]},
                          {"fonte": "scada", "fonte_nome": "scadaGridco", "luz": "info", "alertas": []}]}}


def _falta(dp=DP):
    return T.o_que_falta(T._montar_lista(USINAS, EST, dp, {}), EST, dp, {u["id"]: u["titulo"] for u in USINAS})


def _temas(dp=DP):
    return {t["id"]: t for t in _falta(dp)["temas"]}


def test_os_temas_sao_so_o_que_atrapalha_a_sala_e_nada_da_aba_antiga():
    f = _falta()
    assert [t["id"] for t in f["temas"]] == ["depara", "sem_inversor", "kwp", "kwp_vazio"]
    assert not re.search(r"\baba\b", json.dumps(f, ensure_ascii=False).lower())
    # a Aruanã (de-para ok, kWp fechando) e a Ipixuna (Registro a 0,6% da soma) não têm o que acertar
    nomes = {u["titulo"] for t in f["temas"] for u in t["usinas"]}
    assert "Aruanã" not in nomes and "Ipixuna 1 e 2" not in nomes
    assert f["n_com_diferenca"] == 6 and f["com_chave"] == 8 and f["tom"] == "critico"
    assert f["fora_do_registro"] == ["Sem Registro"]                   # a chave apagada não conta


def test_a_fonte_sem_de_para_vem_do_de_para_da_plataforma():
    t = _temas()["depara"]
    assert t["quem"] == "Equipamentos do Nexus" and "string morta" in t["o_que_fazer"]
    (u,) = t["usinas"]
    (l,) = u["linhas"]                                                  # a fonte "info" não entra
    assert (u["titulo"], l["rotulo"], l["nota"], l["tom"]) == (
        "Rio do Peixe I e II", "API PV", "sem strings esperadas: string morta não acusa", "critico")
    assert u["resolver"] is None
    # sem a leitura do de-para (a plataforma fora), o tema não aparece
    assert "depara" not in _temas({"luzes": {}, "por_usina": {}, "erro": "sem ponte"})


def test_a_chave_sem_inversor():
    (u,) = _temas()["sem_inversor"]["usinas"]
    assert u["titulo"] == "Ponto Belo 1" and u["linhas"][0]["texto"] == "Equipamentos do Nexus: 1 chave, nenhum inversor"


def test_o_kwp_e_registro_mestre_contra_a_soma_dos_inversores_do_nexus():
    t = _temas()["kwp"]
    assert t["quem"] == "Registro mestre" and "a Sala usa a soma dos inversores" in t["o_que_fazer"]
    dia = next(u for u in t["usinas"] if u["titulo"] == "Diamantino")
    (l,) = dia["linhas"]
    # o excluído (999 kWp) não soma
    assert l["pares"] == [{"fonte": "Registro mestre", "valor": "3.284,4 kWp"},
                          {"fonte": "Equipamentos do Nexus", "valor": "6.629,56 kWp em 2 inversores"}]
    assert l["nota"] == "o Registro está 50% abaixo da soma"
    assert dia["lembrete"] == T.LEMBRETES[79]


def test_o_par_trocado_no_registro_mestre():
    t = _temas()["kwp"]
    ia = next(u for u in t["usinas"] if u["titulo"] == "Araçoiaba da Serra IA")
    assert ia["linhas"][0]["nota"].endswith("parece trocado com Araçoiaba da Serra IB no Registro mestre")


def test_o_registro_sem_kwp_sugere_a_soma():
    (u,) = _temas()["kwp_vazio"]["usinas"]
    r = u["resolver"]
    assert u["titulo"] == "Sapopema" and (r["tipo"], r["sugerido"], r["antes_mwp"]) == ("kwp", "750", "vazio")
    assert u["linhas"][0]["pares"][0] == {"fonte": "Registro mestre", "valor": "sem kWp"}


def test_a_chave_da_diferenca_muda_quando_o_valor_muda():
    dia = next(u for u in _temas()["kwp"]["usinas"] if u["titulo"] == "Diamantino")
    assert dia["diferenca_chave"] == CR.chave(79, "kwp", [dia["linhas"][0]["texto"]]) and len(dia["diferenca_chave"]) == 40
    outra = [dict(u, kwp=3000.0) if u["id"] == 79 else u for u in USINAS]
    f = T.o_que_falta(T._montar_lista(outra, EST, DP, {}), EST, DP, {})
    dia2 = next(u for t in f["temas"] for u in t["usinas"] if u["id"] == 79)
    assert dia2["diferenca_chave"] != dia["diferenca_chave"]


def test_o_resolver_do_kwp_sugere_a_soma_e_mostra_o_antes_em_mwp():
    dia = next(u for u in _temas()["kwp"]["usinas"] if u["titulo"] == "Diamantino")
    r = dia["resolver"]
    assert (r["tipo"], r["sugerido"], r["antes_mwp"], r["n_inv"], r["botao"]) == ("kwp", "6.629,56", "3,2844", 2, "Salvar")
    assert r["lugar"] == "Registro mestre › Diamantino › Potência real" and "A Sala passa a usar" in r["motivo_card"]
    assert T._mwp_txt(6629.56) == "6,62956" and T._kwp_digitado("6.629,56") == T._kwp_digitado("6629.56") == 6629.56
    assert T._kwp_digitado("0") is None and T._kwp_digitado("abc") is None
    # o ponto de milhar do pt-BR: "1.200" é 1.200 kWp (o teste da rota pegou 1,2)
    assert T._kwp_digitado("1.200") == 1200 and T._kwp_digitado("6.629") == 6629 and T._kwp_digitado("1000") == 1000


def _tela():
    return (RAIZ / "templates" / "cadastro" / "equipamentos.html").read_text(encoding="utf-8")


def test_a_tela_diz_quem_corrige_e_nao_fala_da_aba_antiga():
    html = _tela()
    bloco = html[html.index("{% set LUGAR"):html.index('<div class="eq-grade">')]
    for termo in ("'Registro mestre': ", "'Equipamentos do Nexus': "):
        assert termo in bloco, termo
    assert "O que falta no cadastro" in bloco and "Nada falta" in bloco
    for some in ("Aba antiga", "aba antiga", "Conferir no Nexus", "data-res-acao=\"confirmar\"", "sem_conferencia",
                 "fora_do_nexus", "Ligar pela aba"):
        assert some not in re.sub(r"\{#.*?#\}", "", bloco, flags=re.S), some
    assert '<span class="eq-tema-quem-rot">Quem corrige</span> <b>{{ t.quem }}</b>' in html
    assert 'title="{{ LUGAR[p.fonte] }}"' in html and ">{{ p.fonte }}</span>" in html
    assert "Fora do Registro mestre" in html
    for some in ("Ligar pela aba", "Aba Equipamentos lida em", "O que a aba Equipamentos tem para", "na aba: {{",
                 "fora da aba Equipamentos", "Trazer da aba"):
        assert some not in html, some
    css = (RAIZ / "static" / "cadastro.css").read_text(encoding="utf-8")
    regra = css[css.index(".eq-temas tbody th{"):]
    regra = regra[:regra.index("}")]
    assert "16px" in regra and "text-align:center" in regra and "vertical-align:middle" in regra


def test_a_usina_abre_embaixo_sem_recarregar():
    html = _tela()
    # a tabela por tema e a lista (o "Abrir a usina embaixo" do Resolver saiu com os temas da aba antiga, 11/12/2026)
    assert html.count('data-eq-abrir="') == 2 and 'id="eq-acoes"' in html and "cadastro-equipamentos-abrir.js" in html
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
    assert 'class="eq-res-abrir"' in html and 'data-res-acao="kwp"' in html and 'data-res-acao="confirmar"' not in html
    assert "{% if session.get('admin') %}" in html and "Só o administrador grava o kWp no Registro mestre." in html
    assert "O que vai mudar" in html and "Motivo: {{ r.motivo_card }}" in html and "cadastro-equipamentos-resolver.js" in html
    js = (RAIZ / "static" / "cadastro-equipamentos-resolver.js").read_text(encoding="utf-8")
    assert "d <= 5" in js and "card.hidden = !ok" in js and '"Content-Type": "application/json"' in js


# as rotas, com o cadastro e o banco falsos do test_base_equipamentos.py
from test_base_equipamentos import JSON_, app_eq, banco, cfg, cli  # noqa: E402,F401

from nexus.cadastro import depara_fontes as DF  # noqa: E402

EST_ROTA = {"supervisorios": [_sup(1, 1, "Brodowski"), _sup(2, 2, "Matões 100")], "cabines": [],
            "inversores": [_inv(10, 1, 1, 500.0), _inv(11, 1, 1, 500.0), _inv(12, 2, 2, 400.0)]}


@pytest.fixture
def rota(monkeypatch, cli):
    monkeypatch.setattr(T, "_leituras", lambda forcar=False: (EST_ROTA, {"chaves": {}, "erro": ""}))
    monkeypatch.setattr(DF, "ler_lista", lambda cfg, forcar=False: {"fontes": [
        {"id": "apipv", "nome": "API PV", "usinas": [{"usina": "Matões 100", "pior": "ok"}]}], "erro": ""})
    yield cli


def _chave_na_tela(cli, uid, tema):
    html = cli.get("/t/base/equipamentos").get_data(as_text=True)
    m = re.search(r'data-usina="%d" data-tema="%s" data-chave="([0-9a-f]{40})"' % (uid, re.escape(tema)), html)
    assert m, (uid, tema)
    return m.group(1), html


def test_o_kwp_grava_no_registro_mestre_so_dentro_dos_5_por_cento(rota, app_eq):
    """A Matões 100 do cadastro falso: 0,5 MWp no Registro mestre, 1 inversor de 400 kWp no Nexus (25%). A Brodowski
    (1 MWp, 2 de 500) fecha e não aparece."""
    ch, html = _chave_na_tela(rota, 2, "kwp")
    assert 'value="400"' in html and 'data-usina="1" data-tema="kwp"' not in html   # a soma já vem escrita
    corpo = {"usina": 2, "tema": "kwp", "chave": ch, "acao": "kwp"}
    j = rota.post("/t/base/equipamentos/resolver", json=dict(corpo, kwp="480"), headers=JSON_).get_json()
    assert not j["ok"] and "20% longe da soma" in j["erro"]
    j = rota.post("/t/base/equipamentos/resolver", json=dict(corpo, kwp="400"), headers=JSON_).get_json()
    assert j["ok"] and "Potência real de 0,5 para 0,4 MWp" in j["aviso"] and "sai da lista" in j["aviso"], j
    from nexus.cadastro.telas import servico
    with app_eq.app_context():
        assert servico().registro("usinas", "2").valores["potencia_real"] == 0.4
    # resolvida: a usina sai do tema na próxima abertura
    assert 'data-usina="2" data-tema="kwp"' not in rota.get("/t/base/equipamentos").get_data(as_text=True)


def test_o_kwp_sem_administrador_nao_grava(rota):
    ch, _ = _chave_na_tela(rota, 2, "kwp")
    with rota.session_transaction() as s:
        s["admin"] = False
    r = rota.post("/t/base/equipamentos/resolver", json={"usina": 2, "tema": "kwp", "chave": ch, "acao": "kwp",
                                                          "kwp": "400"}, headers=JSON_)
    assert r.status_code in (302, 403)                                # a tela fecha, ou a rota recusa


def test_o_confirmar_saiu_e_a_diferenca_que_mudou_nao_grava(rota):
    ch, _ = _chave_na_tela(rota, 2, "kwp")
    r = rota.post("/t/base/equipamentos/resolver", json={"usina": 2, "tema": "kwp", "chave": ch, "acao": "confirmar"},
                  headers=JSON_)
    assert r.status_code == 400 and "nada foi gravado" in r.get_json()["erro"]
    r = rota.post("/t/base/equipamentos/resolver", json={"usina": 2, "tema": "kwp", "chave": "0" * 40, "acao": "kwp",
                                                          "kwp": "400"}, headers=JSON_)
    assert r.status_code == 409 and "mudou ou já foi resolvida" in r.get_json()["erro"]
