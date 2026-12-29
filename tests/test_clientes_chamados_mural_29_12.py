"""Os Chamados do cliente como um dashboard no molde das Rondas dele (29/12/2026).

Levi: "Quero uma visão de chamados parecido com o de rondas". Os números fecham e filtram, a lista vai do mais antigo ao mais
novo, e com quem × dias em aberto e as últimas atualizações ficam ao lado. O conteúdo segue o do relatório das Garantias."""
import re

import pytest
from test_campo_responsaveis import manut, tela  # noqa: F401
from test_campo_visao import banco  # noqa: F401
from test_campo_visao_cliente_0511 import cliente_tela  # noqa: F401
from test_clientes_chamados_os_16_12 import modo_cliente, quadro  # noqa: F401

from nexus.campo import chamados_do_cliente as CDC


def _c(os_, com, dias, cdi="2026-12-20", usina="Usina 1", **kw):
    return dict({"os": str(os_), "uid": usina, "usina": usina, "ativo": "Inversor 1", "tipo": "Inversor", "forn": "Marca A",
                 "ticket": "", "st": "Aguardando", "com": com, "dias": dias, "cm": f"Nota {os_}", "cd": "20/12/2026", "cdi": cdi,
                 "hist": [{"d": "20/12/2026", "t": f"Nota {os_}"}, {"d": "01/12/2026", "t": "Abertura do chamado."}],
                 "osc": "", "insp": "", "fechado": ""}, **kw)


def _dados(**kw):
    return dict({"abertos": [_c(1, "Fabricante", 10, "2026-12-28"), _c(2, "Fabricante", 95, "2026-12-01", "Usina 2"),
                             _c(3, "Grid", 45), _c(4, "Cliente", 200, usina="Usina 3"), _c(5, "Cliente", 61),
                             _c(6, "Sem status", None, cm="")],
                 "concluidos": [_c(7, "Fabricante", 30, fechado="2026-12-02"), _c(8, "Grid", 5, fechado="2026-12-15")],
                 "resumido": False, "lidoEm": "29/12/2026 15:00"}, **kw)


# ── as contas ──
def test_os_numeros_fecham_e_nao_mudam_com_o_filtro():
    todos = CDC.mural(_dados())
    assert (todos["n"], todos["concluidos"], todos["usinas"]) == (6, 2, 3)
    assert [(q["quem"], q["n"]) for q in todos["quem"]] == [("fabricante", 2), ("grid", 1), ("voce", 2), ("recebido", 1)]
    assert sum(q["n"] for q in todos["quem"]) == todos["n"] == len(todos["linhas"])
    f = CDC.mural(_dados(), com="voce", faixa="mais")
    assert f["quem"] == todos["quem"] and f["matriz"] == todos["matriz"] and [x["os"] for x in f["linhas"]] == ["4"]


def test_a_lista_vai_do_mais_antigo_ao_mais_novo_e_o_sem_data_no_fim():
    assert [x["os"] for x in CDC.mural(_dados())["linhas"]] == ["4", "2", "5", "3", "1", "6"]


def test_os_concluidos_vao_do_mais_novo_ao_mais_antigo():
    m = CDC.mural(_dados(), ver="fim", com="voce", faixa="30")
    assert m["ver"] == "fim" and not m["com"] and not m["faixa"] and [x["os"] for x in m["linhas"]] == ["8", "7"]


@pytest.mark.parametrize("dias, faixa", [(0, "30"), (30, "30"), (31, "60"), (60, "60"), (61, "90"), (90, "90"), (91, "mais")])
def test_as_beiradas_das_faixas(dias, faixa):
    m = CDC.mural(_dados(abertos=[_c(1, "Grid", dias)]))
    assert [f for f, n in next(x for x in m["matriz"]["linhas"] if x["quem"] == "grid")["casas"] if n] == [faixa]


def test_a_casa_do_quadro_diz_quantos_a_lista_mostra():
    for linha in CDC.mural(_dados())["matriz"]["linhas"]:
        for faixa, n in linha["casas"]:
            assert len(CDC.mural(_dados(), com=linha["quem"], faixa=faixa)["linhas"]) == n, (linha["quem"], faixa)


def test_o_chamado_que_o_endereco_pede_vence_os_filtros():
    assert CDC.mural(_dados(), com="grid", aberta="7")["ver"] == "fim"
    m = CDC.mural(_dados(), ver="fim", com="grid", faixa="30", aberta="4")
    assert not m["ver"] and not m["com"] and not m["faixa"] and "4" in [x["os"] for x in m["linhas"]]
    assert CDC.mural(_dados(), com="grid", aberta="999")["com"] == "grid"       # o que não é dele não muda nada


def test_valor_desconhecido_cai_no_padrao():
    m = CDC.mural(_dados(), ver="x", com="'; drop", faixa="1000")
    assert (m["ver"], m["com"], m["faixa"]) == ("", "", "") and len(m["linhas"]) == 6


def test_as_ultimas_atualizacoes_so_de_quem_tem_e_da_mais_nova():
    ultimas = [x["os"] for x in CDC.mural(_dados())["ultimas"]]
    assert ultimas[0] == "1" and ultimas[-1] == "2" and "6" not in ultimas


# ── a tela ──
def _tela(c, monkeypatch, url="/t/campo/chamados", **kw):
    monkeypatch.setattr(CDC, "relatorio", lambda *a, **k: _dados(**kw))
    r = c.get(url)
    assert r.status_code == 200
    return r.get_data(as_text=True)


def test_a_tela_e_o_dashboard(cliente_tela, modo_cliente, quadro, monkeypatch):  # noqa: F811
    html = _tela(modo_cliente, monkeypatch)
    miolo = html.split("data-rd-vivo", 1)[1].split('id="rd-gaveta"', 1)[0]
    assert "Com quem × dias em aberto" in miolo and "Últimas atualizações" in miolo and "campo-rondas.js" in html
    assert re.findall(r'data-ch="(\d+)"', miolo) == ["4", "2", "5", "3", "1", "6"]
    # cada linha tem a barra lateral dela na própria página, com o histórico do mais antigo ao mais novo
    for n in "123456":
        assert f'data-detalhe="#cli-ch-{n}"' in miolo and f'<template id="cli-ch-{n}">' in miolo
    um = miolo.split('<template id="cli-ch-1">', 1)[1].split("</template>", 1)[0]
    assert um.index("Abertura do chamado.") < um.index("Nota 1")
    assert "Limpar filtros" not in miolo


def test_o_filtro_da_tela_e_o_link_direto(cliente_tela, modo_cliente, quadro, monkeypatch):  # noqa: F811
    filtrada = _tela(modo_cliente, monkeypatch, "/t/campo/chamados?com=voce")
    assert re.findall(r'data-ch="(\d+)"', filtrada) == ["4", "5"] and "Limpar filtros" in filtrada
    direto = _tela(modo_cliente, monkeypatch, "/t/campo/chamados?os=7&com=voce")
    assert re.search(r'data-ch="7"[^>]*data-rg-abrir', direto) and "Chamados concluídos" in direto
    assert "os=7" not in "".join(re.findall(r'href="([^"]*)" data-troca', direto))   # filtrar depois não reabre a barra


def test_com_poucos_chamados_a_lista_basta(cliente_tela, modo_cliente, quadro, monkeypatch):  # noqa: F811
    html = _tela(modo_cliente, monkeypatch, abertos=[_c(1, "Grid", 3)], concluidos=[])
    assert "rm-lado" not in html and "data-rd-form" not in html and 'data-ch="1"' in html


def test_sem_chamado_a_tela_diz_isso(cliente_tela, modo_cliente, quadro, monkeypatch):  # noqa: F811
    html = _tela(modo_cliente, monkeypatch, abertos=[], concluidos=[])
    assert "Nenhum chamado de equipamento nas suas usinas nos últimos 90 dias." in html and "kb-kpis" not in html
    so_fim = _tela(modo_cliente, monkeypatch, abertos=[])
    assert "Nenhum chamado em andamento" in so_fim and "Concluídos" in so_fim
