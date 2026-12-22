"""A revisão de desenho da Usinas 360°, 3ª entrega (12/11/2026): a Central de atenção e as Rondas, cada número com a
sua tela dona. A proposta ao Levi: "'Nunca tiveram ronda' e 'rondas pendentes' estão hoje nas duas telas. Central fica
com o que está pendente (quem está sem ronda). Rondas fica só com o que foi feito (cobertura, duração e qualidade)";
a resposta: "ok". A Central saiu do menu em 22/12/2026: o pendente é da Visão do responsável. Banco falso do test_campo_visao."""
import re

from test_campo_visao import banco  # noqa: F401  (fixture)


# ── as Rondas ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_as_rondas_ficam_com_o_que_foi_feito_e_levam_a_visao_pelo_pendente(banco, logado):
    html = logado.get("/t/campo/rondas").get_data(as_text=True)
    faixa = html.split('class="cn-numeros cn-numeros--filtro rd-numeros">', 1)[1].split("</div>", 1)[0]
    for feito in ("Rondas finalizadas", "Cobertura de usinas", "Qualidade média", "Duração média"):
        assert feito in faixa, feito
    assert "Nunca tiveram ronda" not in faixa and "Usina mais atrasada" not in faixa
    # o pendente tem a tela dona dele: uma linha diz o total daqui e leva até lá
    pend = html[html.index('class="rd-pend"'):][:600]
    assert "/t/campo/responsaveis" in pend and "Visão do responsável" in pend
    assert re.search(r"<b>1</b> usina nunca teve ronda", pend)                 # a Coração 1 do banco falso
    # quem quiser a lista aqui continua tendo o "Mostrar" dos Filtros
    assert 'value="nunca"' in html
