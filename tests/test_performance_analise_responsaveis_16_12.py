"""A Análise das usinas (tela da plataforma) filtra pelo supervisor de campo e pelo gestor de contrato (16/12/2026).

Levi, conversando com a Gabriela (Performance): "inclui filtro de supervisor de campo [...] precisa ter isso". Os nomes
das pessoas vão cifrados para o banco; a tela da plataforma pede ao Nexus, pela mesma origem, quem responde por cada
usina (por usina_id). Banco falso de test_campo_visao.py: a Altair (1) é da SP Norte 01, região Sudeste 03, supervisora
de campo 92 e gestor Beltrano; a Coração 1 (3) é da SC Oeste 01, região Sul 01, com a vaga de supervisor aberta.

E a Análise de inversores (o painel de desvio de inversores da Gabriela) entra logo abaixo da Análise das usinas.
"""
from test_campo_visao import banco  # noqa: F401  (o banco falso é fixture)

from nexus.auth import setor_telas
from nexus.cadastro import setor_ids as SID
from nexus.performance import porta
from nexus.torres.performance import TORRE


def test_a_analise_le_o_supervisor_de_campo_e_o_gestor_de_cada_usina(banco, logado, app):
    r = logado.get("/t/performance/analise-das-usinas/responsaveis")
    assert r.status_code == 200 and r.mimetype == "application/json"
    p = r.get_json()["por_uid"]
    assert p["1"] == {"usina": "Altair", "regiao_campo": "Sudeste 03", "supervisor_campo": "Supervisora Campo",
                      "coordenador_campo": "Coordenador Campo", "gestor": "Beltrano Supervisor"}
    assert (p["3"]["usina"], p["3"]["regiao_campo"], p["3"]["supervisor_campo"], p["3"]["gestor"]) == (
        "Coração 1", "Sul 01", "Vaga", "Ciclano Chefe")
    # toda usina do cadastro entra (a Análise mostra as do Gerencial, mobilizadas ou não)
    assert {"1", "2", "3", "4", "5"} <= set(p)
    # o caminho fica debaixo da tela: quem tem a Análise das usinas lê; quem só tem a Sala, não
    with app.test_request_context():
        assert setor_telas.pode("/t/performance/analise-das-usinas/responsaveis", {"performance/analise-das-usinas"})
        assert not setor_telas.pode("/t/performance/analise-das-usinas/responsaveis", {"performance/sala-de-controle"})


def test_a_analise_de_inversores_fica_logo_abaixo_da_analise_das_usinas():
    ids = [t.id for t in TORRE.telas]
    assert ids.index("analise-de-inversores") == ids.index("analise-das-usinas") + 1
    t = TORRE.tela("analise-de-inversores")
    assert t.nome == "Análise de inversores" and SID.PERFORMANCE in (t.do_setor if isinstance(t.do_setor, tuple) else (t.do_setor,))
    m = [x.tela for x in porta.MAPA]
    assert m.index("analise-de-inversores") == m.index("analise-das-usinas") + 1
    assert porta.tela_do_caminho("/painel/analise-de-inversores").tela == "analise-de-inversores"
