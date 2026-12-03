"""As telas antigas da Performance que saíram em 03/12/2026 (nexus/torres/performance, `telas_que_mudaram`).

Levi, 02-03/12/2026: "Tempo real virou sala de controle [...] Painel NOC, diagnóstico e disponibilidade virou análise das
usinas. E strings e trackers também foi para a sala de controle [...] E o gêmeo digital também". O favorito e o link
antigos levam à tela nova (308, na raiz e debaixo do /nexus), e quem tinha a antiga marcada em Base → Acessos ganha a
nova (`setor_telas.RENOMEADAS`).
"""
import pytest

from nexus.auth import setor_telas as ST
from nexus.performance import porta

from test_porta_moldura import PREFIXO, _cliente

MUDARAM = {"tempo-real": "sala-de-controle", "strings-trackers": "sala-de-controle", "gemeo": "sala-de-controle",
           "noc": "analise-das-usinas", "diagnostico": "analise-das-usinas", "disponibilidade": "analise-das-usinas"}


@pytest.mark.parametrize("prefixo", ["", PREFIXO])
@pytest.mark.parametrize("antiga, nova", MUDARAM.items())
def test_o_endereco_antigo_leva_a_tela_nova(prefixo, antiga, nova):
    cli = _cliente(prefixo)
    r = cli.get(f"{prefixo}/t/performance/{antiga}")
    assert r.status_code == 308 and r.headers["Location"] == f"{prefixo}/t/performance/{nova}"
    assert cli.get(r.headers["Location"]).status_code == 200


@pytest.mark.parametrize("antiga, nova", MUDARAM.items())
def test_a_marca_antiga_em_acessos_vale_para_a_tela_nova(antiga, nova):
    assert ST.RENOMEADAS[f"performance/{antiga}"] == f"performance/{nova}"
    decisoes = [{"setor_id": 7, "tela": f"performance/{antiga}", "liberada": True, "decidida_em": "2026-11-01T10:00"}]
    assert ST.vigentes(decisoes) == {7: {f"performance/{nova}"}}


def test_as_telas_antigas_sairam_do_menu_e_do_mapa(app):
    perf = {t.id for t in next(x for x in app.extensions["nexus_torres"] if x.id == "performance").telas}
    assert not perf & set(MUDARAM) and {"sala-de-controle", "analise-das-usinas"} <= perf
    assert not {t.tela for t in porta.MAPA} & set(MUDARAM)
    # as Rondas de Trackers ficam (desde 18/11 são o mural da ronda do App de Campo)
    assert "monitor-ronda" in perf


def test_a_ponte_do_tempo_real_saiu_com_ele(app):
    """A rota /t/performance/plataforma/... era a reserva do Tempo real (a ponte de 04/10 numa moldura): saiu com ele. O
    módulo nexus/performance/ponte.py fica (o de-para, a Visão do cliente e o sino leem a plataforma por ele)."""
    assert not [r.rule for r in app.url_map.iter_rules() if r.rule.startswith("/t/performance/plataforma")]
