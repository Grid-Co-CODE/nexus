"""O Console e a Conferência de OS da Ronda COS dentro do Nexus (12/11/2026; o dono, no protótipo do COS), e a
Validação das normalizações (07/12/2026).

Só a moldura: o site da Ronda COS em HTTPS (o Nexus é HTTPS, e o navegador barra página HTTP dentro dele), pelo endereço
da variável ou, sem ela, o do Andamento por IP no sslip.io. Os endereços são de documentação (192.0.2.x, RFC 5737)."""
import pytest

from nexus.cadastro import setor_ids as SID
from nexus.cos import andamento as AND
from nexus.torres.cos import TORRE


@pytest.fixture
def ligada(app):
    app.config.update(NEXUS_COS_ANDAMENTO_URL="http://192.0.2.10:3002", NEXUS_COS_ANDAMENTO_CHAVE="chave-de-teste")
    return app


def test_as_duas_telas_do_setor_cos_logo_depois_do_acompanhamento():
    ids = [t.id for t in TORRE.telas]
    assert ids[:4] == ["acompanhamento", "console", "monitoramento", "conferencia-os"]
    assert TORRE.tela("console").do_setor == SID.COS and TORRE.tela("conferencia-os").do_setor == SID.COS


def test_o_endereco_do_site_pela_variavel_ou_pelo_ip_do_andamento(ligada):
    assert AND.web_da_ronda(ligada.config) == "https://console.192-0-2-10.sslip.io"
    ligada.config["NEXUS_COS_WEB_URL"] = "https://console.exemplo/"
    assert AND.web_da_ronda(ligada.config) == "https://console.exemplo"
    ligada.config.update(NEXUS_COS_WEB_URL="", NEXUS_COS_ANDAMENTO_URL="http://andamento.exemplo:3002")
    assert AND.web_da_ronda(ligada.config) == ""          # um nome, e não IP: só pela variável


def test_o_andamento_em_https_pelo_sslip_tambem_da_o_console(ligada):
    # 27/11/2026: gravar o Andamento em HTTPS (`andamento.<IP com hífens>.sslip.io`) derrubava o Console.
    ligada.config.update(NEXUS_COS_WEB_URL="", NEXUS_COS_ANDAMENTO_URL="https://andamento.192-0-2-10.sslip.io")
    assert AND.web_da_ronda(ligada.config) == "https://console.192-0-2-10.sslip.io"
    ligada.config["NEXUS_COS_ANDAMENTO_URL"] = "https://Andamento.192-0-2-10.SSLIP.io/"
    assert AND.web_da_ronda(ligada.config) == "https://console.192-0-2-10.sslip.io"
    # o que não é IP no rótulo, ou outro domínio, continua só pela variável
    for url in ("https://andamento.999-0-2-10.sslip.io", "https://andamento.192-0-2.sslip.io",
                "https://andamento.192-0-2-10.exemplo.io", "https://a.b.192-0-2-10.sslip.io"):
        ligada.config["NEXUS_COS_ANDAMENTO_URL"] = url
        assert AND.web_da_ronda(ligada.config) == "", url


def test_a_moldura_do_console_e_da_conferencia(ligada, logado):
    html = logado.get("/t/cos/console?registro=abc 1&x=2").get_data(as_text=True)
    assert 'src="https://console.192-0-2-10.sslip.io/console?registro=abc+1"' in html
    assert 'class="porta-moldura"' in html and "<h1" not in html.split('id="porta"', 1)[1].split("</div>", 1)[0]
    # o tema vai só para a origem do site
    assert 'var origem = "https://console.192-0-2-10.sslip.io";' in html and '"*"' not in html.split("var origem", 1)[1]
    html = logado.get("/t/cos/conferencia-os").get_data(as_text=True)
    assert 'src="https://console.192-0-2-10.sslip.io/conferencia-os"' in html and "Conferência de OS" in html


def test_sem_o_endereco_a_tela_diz_e_nao_abre_moldura(app, logado):
    html = logado.get("/t/cos/console").get_data(as_text=True)
    assert "ainda não ligado neste servidor" in html and "cos-ronda-moldura" not in html

# 07/12/2026 (sugestão do supervisor): a Validação das normalizações da Ronda COS, na mesma moldura, logo depois da
# Conferência de OS. 09/12/2026, o dono: "Liberar para o COS" (era só da gestão, marcada à mão em Base → Acessos).
def test_a_validacao_depois_da_conferencia_e_do_setor_cos():
    ids = [t.id for t in TORRE.telas]
    assert ids[:5] == ["acompanhamento", "console", "monitoramento", "conferencia-os", "validacao"]
    v = TORRE.tela("validacao")
    assert v.nome == "Validação" and not v.dentro_de
    # do setor COS: aparece para o setor inteiro sem marcar nada em Base → Acessos, como o Console e a Conferência
    assert v.do_setor == SID.COS


def test_a_moldura_da_validacao(ligada, logado):
    html = logado.get("/t/cos/validacao?registro=abc").get_data(as_text=True)
    # o `registro` é só do Console: a Validação abre a página dela, sem parâmetro
    assert 'src="https://console.192-0-2-10.sslip.io/validacao"' in html and "Validação" in html
    assert 'var origem = "https://console.192-0-2-10.sslip.io";' in html


def test_sem_o_endereco_a_validacao_diz_e_nao_abre_moldura(app, logado):
    html = logado.get("/t/cos/validacao").get_data(as_text=True)
    assert "ainda não ligado neste servidor" in html and "cos-ronda-moldura" not in html
