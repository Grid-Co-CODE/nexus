"""O "Caso desta OS" na página da OS de ETM (Levi, 03/12/2026: as marcações saem da OS e passam a ser do caso da usina): a
página mostra o estado do caso, o diagnóstico do ciclo e o link para o quadro; sem caso e com o retrato fora a página
segue, e a rota antiga `marcar` saiu. Banco de mentira, cópias do Fracttal dubladas; nenhuma usina ou pessoa real."""
import re
from datetime import datetime, timezone

import pytest

from etm_casos_apoio import ev, os_
from test_engenharia_acompanhamento import ANA, SAME, _como
from test_engenharia_etm import URL_OS, banco, pagina_etm  # noqa: F401
from test_performance_etm_casos_acoes import _BaseFalsa
from nexus.performance.etm import filhas, leitura, livro, retrato

VIRADA = ev("migracao", "2026-11-20T03:00:00Z", usina_id=9, estado_para="res", data_id_conclusao=20261101)


@pytest.fixture
def casos(pagina_etm, monkeypatch):
    """A cópia do Fracttal com a OS 17003 na Alfa (usina 1); o livro tem a virada e o caso da Alfa."""
    est = {"os": [os_("17003", criada="2026-11-25T09:00", wid=60003)], "lido": 1.0}
    monkeypatch.setattr(leitura, "dados", lambda: {"os": list(est["os"]), "etms": {}, "usinas": {}, "lido": est["lido"],
                                                   "lendo": False, "erro": ""})
    monkeypatch.setattr(filhas, "dados", lambda: {"filhas": {}, "ligadas": {}, "lido": 1.0, "erro": ""})
    monkeypatch.setattr(retrato, "_base", lambda: _BaseFalsa())
    livro.limpar()
    yield est
    livro.limpar()


def _painel(html: str) -> str:
    return html.split("<h2>Caso desta OS</h2>", 1)[1].split("</section>", 1)[0]


def test_pagina_da_os_mostra_o_caso(casos, cliente):
    livro.gravar_com(lambda antes: [VIRADA, ev("migracao", "2026-11-20T03:00:00Z", usina_id=1, estado_para="tra"),
                                    ev("diagnostico", "2026-11-26T12:00:00Z", usina_id=1, diagnostico_id=3)])
    html = _como(cliente, ANA).get(URL_OS).get_data(as_text=True)
    p = _painel(html)
    assert "Em tratamento" in p and "Sujidade" in p
    assert f'href="/t/performance/etm?caso={livro.caso_id_da_usina(1)}"' in p and "Abrir o caso" in p
    assert "<h2>Marcações da Performance</h2>" not in html and "/marcar" not in html
    rot = re.findall(r'<div class="lbl">([^<]+)</div>', html.split('class="eg-ac-kpis"', 1)[1].split("</section>", 1)[0])
    assert rot == ["Em aberto", "Última atualização"]


def test_pagina_da_os_diz_o_nome_do_diagnostico_acrescentado_na_gaveta(casos, cliente):
    """Levi, 05/12/2026: o diagnóstico novo da gaveta (id 5 em diante, no catálogo do livro dos casos) aparece com o nome
    em todo lugar, a página da OS inclusive."""
    from nexus.performance.etm import diagnosticos as D
    livro.gravar_com_catalogo(lambda eventos, dg: (
        [VIRADA, ev("migracao", "2026-11-20T03:00:00Z", usina_id=1, estado_para="tra"),
         ev("diagnostico", "2026-11-26T12:00:00Z", usina_id=1, diagnostico_id=5)],
        [D.nova(dg, "Cabo rompido", None, datetime(2026, 11, 26, 12, 0, tzinfo=timezone.utc))]))
    livro.limpar()
    assert "Cabo rompido" in _painel(_como(cliente, ANA).get(URL_OS).get_data(as_text=True))


def test_pagina_da_os_sem_caso(casos, cliente):
    casos["os"] = [os_("17003", usina="Cliente Z - Usina Zeta - SP", wid=60003)]       # a ligação não acha a usina
    livro.gravar_com(lambda antes: [VIRADA])
    r = _como(cliente, ANA).get(URL_OS)
    p = _painel(r.get_data(as_text=True))
    assert r.status_code == 200 and "Esta OS ainda não está num caso" in p
    assert 'href="/t/performance/etm"' in p and "caso=" not in p


def test_a_os_de_antes_da_virada_diz_que_e_de_antes_e_o_estado_do_caso_da_usina(casos, cliente):
    # M5 da revisão final (04/12/2026): a OS que só está no ciclo 0 (aberta e concluída antes da virada) caía no caso da
    # usina e a página dizia "Estado do caso: Aberto" como se ela fosse desse caso
    casos["os"] = [os_("17003", criada="2026-11-15T09:00", status="Concluída", fim="2026-11-18", wid=60003)]
    livro.gravar_com(lambda antes: [VIRADA, ev("migracao", "2026-11-20T03:00:00Z", usina_id=1, estado_para="abe")])
    p = _painel(_como(cliente, ANA).get(URL_OS).get_data(as_text=True))
    texto = " ".join(re.sub(r"<[^>]+>", " ", p).split())
    assert "Esta OS é de antes dos casos e não entra em nenhum. O caso da usina está em Aberto." in texto
    assert f'href="/t/performance/etm?caso={livro.caso_id_da_usina(1)}"' in p and "Estado do caso" not in p


def test_pagina_da_os_com_o_retrato_fora(casos, cliente):
    casos["lido"] = 0.0
    casos["os"] = []
    r = _como(cliente, ANA).get(URL_OS)
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "O caso não respondeu agora" in _painel(html)
    # o texto é para quem usa a página, não para quem a programou (R31 da revisão final: era "A página segue")
    assert "A página segue" not in html and "o restante da página não depende dele" in _painel(html)
    assert "eg-acomp-aviso" in _painel(html)                    # falha, na cor do crítico: não é espera
    assert "<h2>Checklist da OS</h2>" in html                   # a página segue


def test_a_pagina_com_o_retrato_que_levanta_segue(casos, cliente, monkeypatch):
    def quebra():
        raise RuntimeError("x")
    monkeypatch.setattr(retrato, "retrato", quebra)
    r = _como(cliente, ANA).get(URL_OS)
    assert r.status_code == 200 and "O caso não respondeu agora" in _painel(r.get_data(as_text=True))


def test_marcar_saiu(casos, cliente):
    r = _como(cliente, ANA).post(URL_OS + "/marcar", data={"diagnostico": "2"}, headers=SAME)
    assert r.status_code in (404, 405)


def test_as_marcas_de_antes_seguem_na_linha_do_tempo(casos, cliente):
    from nexus.performance.etm import marcas as M
    os_marcada = {"wid": 60003, "folio": "17003", "codigo": "ALF100-ESTM1", "usina_id": 1}
    M.importar_marcas([{"os_": os_marcada, "evento": "diagnostico", "valor_id": 2, "origem_id": "d1",
                        "quando": datetime(2026, 10, 30, 12, tzinfo=timezone.utc)}], "teste")
    livro.gravar_com(lambda antes: [VIRADA])
    html = _como(cliente, ANA).get(URL_OS).get_data(as_text=True)
    assert "Diagnóstico: Falha de Comunicação" in html.split("<h2>Comentários</h2>", 1)[1]


def test_o_login_do_fracttal_volta_para_a_tela_da_propria_torre(casos, cliente):
    from urllib.parse import unquote
    html = _como(cliente, ANA).get(URL_OS).get_data(as_text=True)
    m = re.search(r'/os/login\?next=([^"&\s]+)', html)
    assert m and "/t/performance/etm/os/17003" in unquote(unquote(m.group(1)))
    assert "/t/engenharia/etm/os" not in unquote(unquote(m.group(1)))


def test_a_cadeia_da_os_de_etm_volta_para_a_rota_da_performance():
    from nexus.torres import engenharia as T
    assert "torre_performance.etm_os" in T._ROTAS_DA_OS and "torre_engenharia.etm_os" not in T._ROTAS_DA_OS
