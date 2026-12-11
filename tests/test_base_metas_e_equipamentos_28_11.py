"""Base › Metas e equipamentos, a rodada de 28/11/2026 (Levi, itens 6 a 6.8):
- o "o que falta" das usinas que seguem com a aba agrupado por tema, em Nome | Usinas | O que falta, a usina em verde
  abrindo no editor (6.1 a 6.4);
- o cadastro da UFV num botão (6.5);
- o filtro da lista na própria página, sem recarregar (6.6);
- nas Metas: as usinas sem meta no ano, sem o filtro de ano, e a usina filtrando as listas (6.7, 6.8).
Nomes de usina dos motivos reais de 28/11/2026; o resto de mentira."""
import shutil
import subprocess
from pathlib import Path

import pytest

from nexus.cadastro import telas_equipamentos as T
from nexus.torres.base import metas_tela as MT

RAIZ = Path(__file__).resolve().parents[1] / "nexus"

# Os temas da aba antiga desta rodada (o kWp contra a aba, o nome antigo da chave, o nome de exibição, só na aba, outras
# diferenças) saíram em 11/12/2026: o bloco do alto virou "O que falta no cadastro", sem a aba antiga (os testes dele em
# test_base_equipamentos_explica_30_11.py).


def _tela():
    return (RAIZ / "templates" / "cadastro" / "equipamentos.html").read_text(encoding="utf-8")


def test_a_tabela_dos_temas_e_o_botao_do_cadastro():
    html = _tela()
    assert "<th>Nome</th><th>Usinas</th><th>O que falta</th>" in html and "Usina que segue com a aba" not in html
    assert "_anchor='usina-aberta'" in html and 'id="usina-aberta"' in html           # o link abre a usina no editor
    # desde 07/12/2026 nasce recolhido e o navegador lembra se a pessoa o deixou aberto (Levi: "seja recolhível")
    assert "{% if virada.temas or virada.fora_do_nexus %} open" not in html and 'localStorage.getItem(CHAVE)' in (RAIZ / "static" / "cadastro-equipamentos-resolver.js").read_text(encoding="utf-8")
    css = (RAIZ / "static" / "cadastro.css").read_text(encoding="utf-8")
    assert ".eq-tema-usinas a{color:var(--verde-texto);text-decoration:none" in css
    assert "Ver cadastro da UFV" in html and "abrir a ficha no Registro mestre" not in html


def test_o_filtro_vale_na_pagina():
    html = _tela()
    assert 'data-fo="local" id="eq-filtros"' in html and "cadastro-equipamentos-filtro.js" in html
    assert 'data-sit="{{ x.sit|join(\' \') }}"' in html and "{% if not x.passa %} hidden{% endif %}" in html
    js = (RAIZ / "static" / "cadastro-equipamentos-filtro.js").read_text(encoding="utf-8")
    assert "ev.preventDefault()" in js and "history.replaceState" in js
    assert "busca.addEventListener('input'" not in (RAIZ / "static" / "cadastro-equipamentos.js").read_text(encoding="utf-8")


@pytest.mark.skipif(not shutil.which("node"), reason="sem o node")
def test_os_scripts_novos_tem_sintaxe_valida():
    for f in ("cadastro-equipamentos-filtro.js", "metas.js", "cadastro-equipamentos.js", "cadastro-equipamentos-abrir.js",
              "cadastro-depara.js"):
        r = subprocess.run(["node", "--check", str(RAIZ / "static" / f)], capture_output=True, text=True)
        assert r.returncode == 0, (f, r.stderr)


# ── Metas ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _u(i, nome, cliente, status):
    return {"id": str(i), "nome": nome, "rotulo": nome, "cliente": cliente, "status": status, "kwp": None}


def test_as_usinas_sem_meta_por_cliente_as_em_operacao_primeiro(monkeypatch):
    from nexus.performance import metas_pvsyst as M
    us = [_u(1, "Alfa", "Faro", "A MOBILIZAR"), _u(2, "Beta", "Faro", "OPERAÇÃO"), _u(3, "Gama", "E1", "A MOBILIZAR"),
          _u(4, "Delta", "E1", "OPERAÇÃO"), _u(5, "Eta", "Qair", "OPERAÇÃO")]
    monkeypatch.setattr(M, "linha_da_info_mensal", lambda nome, exib, mensal: nome)
    mh = {"mensal": {"Delta": {"2026-01": {}}}, "exibicoes": {}}
    monkeypatch.setattr(M, "meta_de_hoje", lambda meses, ano: [{"p50_mwh": 1.0 if meses else None}])
    salvas = {M.chave_meta("5", 2026): {"meta": []}}                    # a Eta tem a meta salva no Nexus
    r = MT.sem_meta(us, 2026, mh, salvas)
    assert (r["n"], r["total"]) == (3, 5)
    assert [(c["cliente"], [u["nome"] for u in c["usinas"]]) for c in r["clientes"]] == [("Faro", ["Beta", "Alfa"]), ("E1", ["Gama"])]
    assert r["por_status"] == [("OPERAÇÃO", 1), ("A MOBILIZAR", 2)]


def test_a_pagina_das_metas_sem_o_ano_e_com_o_filtro_por_usina():
    html = (RAIZ / "templates" / "metas_usinas.html").read_text(encoding="utf-8")
    assert 'id="mt-ano"' not in html and "mt-lista-anos" not in html
    assert "Sem meta em {{ faltam.ano }}" in html and "data-filtro-usina" in html and 'data-abrir="{{ u.id }}"' in html
    js = (RAIZ / "static" / "metas.js").read_text(encoding="utf-8")
    assert 'mt-ano' not in js and "function filtrar()" in js and '$("mt-usina").addEventListener("input", filtrar)' in js


# ── a rodada da tarde (28/11/2026, Levi: "5 chaves -> OK"; "Diamantino e Linhares 1 [...] só deixa um disclaimer para eu
#    não esquecer"; "Nobres vou ver mas faça aí") ───────────────────────────────────────────────────────────────────────
def test_o_nome_do_fracttal_aceito_nao_segura_a_nobres():
    from nexus.cadastro import estrutura_usina as E
    u = {"cabines": [], "inversores": []}
    item = lambda n: {"itens": [{"tipo": "fracttal", "nexus": n, "texto": f"Nome no Fracttal: “x” na aba, “{n}” no Nexus."}]}
    assert E.fora_da_regra(item("RenoGrid - Nobres 1 - CE"), u) == []
    assert E.fora_da_regra(item("Apolo - Gravatá 2 - PE"), u) == ["Nome no Fracttal: “x” na aba, “Apolo - Gravatá 2 - PE” no Nexus."]


def test_a_chave_antiga_nao_manda_mais_cadastrar():
    """Ligar a chave antiga à usina DOBRAVA a usina nos leitores (a simulação de 28/11/2026 com o `sobrepor`: Aruanã de 10
    para 20 inversores, União de 12 para 24, Segredo de 40 para 72): o conselho saiu, do motivo e do tema."""
    import inspect

    from nexus.cadastro import estrutura_usina as E
    fonte = inspect.getsource(E.segura_a_usina)
    assert "não ligue a chave antiga à usina" in fonte and ": cadastre essa chave na usina, na Base" not in fonte
    assert not hasattr(E, "chave_renomeada")


def test_o_lembrete_da_diamantino_e_da_linhares():
    """O lembrete segue no "O que falta no cadastro" (11/12/2026), no kWp das duas."""
    assert T.LEMBRETES[79] == T.LEMBRETES[96] == "Levi vai acertar o kWp no Registro mestre (28/11)"
    assert '{% if u.lembrete %}<span class="eq-tema-lembrete"' in _tela()
