"""As Rondas do técnico como as Rondas do cliente (29/12/2026).

Levi: "na visão do técnico na parte de rondas quero uma visão parecida com as rondas do cliente". O dashboard das usinas dele
abre primeiro, e as rondas feitas, uma a uma, ficam a um clique."""
import re

from test_campo_visao import banco  # noqa: F401
from test_tecnico_visao_25_12 import _como, _html, _txt, campo, eu  # noqa: F401
from test_tecnico_visao_25_12 import COLEGA, OUTRO

from nexus.campo import leitura as LE
from nexus.campo import visao

URL = "/t/tecnico/rondas"


def _miolo(html):
    return html.split("data-rd-vivo", 1)[1].split('id="rd-gaveta"', 1)[0]


def test_abre_no_dashboard_so_com_as_usinas_dele(app, eu):  # noqa: F811
    m = _miolo(_html(eu, URL))
    assert "Usinas por prioridade" in m and "Em dia" in m and "Atrasadas" in m
    assert ">Altair</td>" in m and "Coração" not in m and "Brodowski" not in m       # só a dele
    assert "Brodowski 1" in _miolo(_html(_como(app, COLEGA), URL)) and "Coração 1" in _miolo(_html(_como(app, OUTRO), URL))


def test_o_dashboard_nao_diz_quem_fez_nem_a_nota(eu):  # noqa: F811
    m = _miolo(_html(eu, URL))
    for x in ("Técnico Souza", "Técnico Silva", "71%", "90%", "Supervisor", "Copiar cobrança", "/t/campo/"):
        assert x not in m, x


def test_os_numeros_filtram_a_lista_no_mesmo_endereco(eu):  # noqa: F811
    hrefs = re.findall(r'class="kb-kpi kb-kpi--ir" href="([^"]+)"', _miolo(_html(eu, URL)))
    assert hrefs and all(h.startswith((URL, "?")) for h in hrefs)
    filtrada = _miolo(_html(eu, URL + "?faixa=30"))
    assert "Limpar filtros" in filtrada and ">Altair</td>" not in filtrada           # a ronda dela foi ontem


def test_a_linha_abre_a_ronda_e_passa_as_outras_da_usina(eu):  # noqa: F811
    m = _miolo(_html(eu, URL))
    url = re.search(r'data-detalhe="(/t/tecnico/rondas/1/[\w-]+)"', m).group(1)
    det = _html(eu, url)
    outras = re.findall(r'<option value="([^"]+)"', det)
    assert "rg-outras" in det and len(outras) == 2 and url in outras
    assert all(eu.get(o).status_code == 200 for o in outras)


def test_as_rondas_feitas_trazem_quem_fez_e_a_qualidade_so_da_propria(eu):  # noqa: F811
    t = _txt(eu, URL + "?ver=feitas")
    assert "Rondas feitas" in t and "90%" in t and "71%" not in t and "Você" in t and "Técnico Souza" in t
    minhas = _txt(eu, URL + "?ver=minhas")
    assert "Técnico Souza" not in minhas and "90%" in minhas


def test_o_endereco_antigo_e_o_desconhecido_abrem_o_dashboard(eu):  # noqa: F811
    for ver in ("faltam", "todas", "x"):
        assert "Usinas por prioridade" in _html(eu, f"{URL}?ver={ver}"), ver


def test_ver_todas_da_usina_leva_as_rondas_feitas(eu):  # noqa: F811
    assert f'href="{URL}?ver=feitas"' in _html(eu, "/t/tecnico/usinas/1")


def test_sem_a_leitura_a_tela_avisa_e_nao_mostra_zero(eu, monkeypatch):  # noqa: F811
    monkeypatch.setattr(visao, "rondas", lambda *a, **k: LE.Leitura({}, 0, "fora"))
    for url in (URL, URL + "?ver=feitas"):
        r = eu.get(url)
        m = _miolo(r.get_data(as_text=True))
        assert r.status_code == 200 and "carreg" in m and ">0<" not in m and "Nenhuma ronda" not in m, url


def test_a_ronda_longa_pendente_vai_nas_observacoes(eu, monkeypatch):  # noqa: F811
    lei = visao.rondas()
    cob = [dict(c, falhas=visao.LONGA_PENDENTE) for c in lei.dados["cobertura"]]
    monkeypatch.setattr(visao, "rondas", lambda *a, **k: LE.Leitura({**lei.dados, "cobertura": cob}, 0))
    assert "ede a ronda longa" in _miolo(_html(eu, URL))
