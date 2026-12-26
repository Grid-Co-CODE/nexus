"""O mapa das usinas na Visão geral (18/10/2026, Levi: "Para o mapa podemos usar o IBGE como a performance faz";
decisões dele: Lista | Mapa na Visão geral, a cor do ponto pelo bloco clicado, o clique abre o resumo da usina ao lado,
só as usinas). A coordenada é campo sensível do cadastro e nunca vira texto: o servidor desenha. Coordenadas inventadas."""
import re

import pytest
from test_campo_responsaveis import _com_manut, manut, tela  # noqa: F401  (manut e tela são fixtures)
from test_campo_visao import banco  # noqa: F401  (fixture)

from nexus.campo import mapa_responsaveis as MR

# coordenadas com casas incomuns: se alguma aparecer no texto da tela, o teste acha
COORD = {"1": (-21.123457, -47.987653, "SP"), "2": (-25.432187, -49.276541, "PR")}


def _u(uid, nome, nivel="ok", manut_nivel="ok"):
    return {"usina_id": uid, "usina": nome, "nivel": nivel, "perf": {"nivel": nivel}, "manut": {"nivel": manut_nivel},
            "acomp": {"nivel": "ok"}}


def test_o_desenho_tem_os_pontos_e_nenhuma_coordenada_em_texto():
    d = MR.desenho([_u(1, "A", "critico"), _u(2, "B"), _u(3, "C")], COORD)
    assert [p["usina"] for p in d["pontos"]] == ["B", "A"]            # o crítico por último, desenhado por cima
    assert d["sem_coordenada"] == ["C"] and d["viewbox"].startswith("0 0 1000 ")
    assert {f["sigla"] for f in d["ufs"]} >= {"SP", "PR"}
    texto = repr(d)
    for n in ("123457", "987653", "432187", "276541"):
        assert n not in texto


def test_a_cor_do_ponto_e_a_do_bloco_destacado():
    us = [_u(1, "A", "atencao", manut_nivel="critico")]
    assert MR.desenho(us, COORD, "manut")["pontos"][0]["nivel"] == "critico"
    assert MR.desenho(us, COORD)["pontos"][0]["nivel"] == "atencao"


def test_sem_coordenada_nenhuma_nao_desenha():
    d = MR.desenho([_u(3, "C")], COORD)
    assert d["viewbox"] is None and d["pontos"] == [] and d["sem_coordenada"] == ["C"]


def test_o_mapa_e_o_checklist_sairam_da_visao_em_tabela(manut, logado):  # noqa: F811
    """Levi, 25/12/2026: "E mapa, eu não entendi por que tem essa visão de mapa" e, do checklist, "ainda assim não é
    muito útil. Pode tirar". O endereço guardado abre a lista, sem a troca de visão. O desenho segue no servidor: a Minha
    equipe e o Início do cliente o usam."""
    for q in ("", "&ver=mapa", "&ver=checklist"):
        html = logado.get("/t/campo/responsaveis?responsavel=*&modo=geral" + q).get_data(as_text=True)
        assert 'class="cr-gr-lin' in html and "cr-mapa" not in html and ">Mapa</a>" not in html and "isv" not in html, q
    assert logado.get("/t/campo/responsaveis/insights").status_code == 404
