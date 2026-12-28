"""Rondas no padrão de tela do Nexus (Levi, 23/12/2026, vendo o esboço: "achei muito melhor essa versão que você fez").
Da tela de antes: "esses KPIs [...] ocupam muito espaço", "você tem que dar um scroll gigante para ir para a próxima
página" e "não é para itens, não. São para as pessoas de campo que querem facilidade". O pager tem o teste dele
(test_paginas_lista_js.py); a regra geral, o test_padrao_de_tela_2312.py. Banco falso do test_campo_visao."""
import csv
import io
import re
from pathlib import Path

from test_campo_visao import _aba, _dia, _ronda, banco  # noqa: F401  (fixture)

from nexus.campo import visao

STATIC = Path(__file__).resolve().parents[1] / "nexus" / "static"


def _csv(cliente, q):
    r = cliente.get("/t/campo/rondas?aba=registros" + q.replace("?", "&"))
    texto = r.get_data(as_text=True)
    assert texto.startswith("\ufeff")                                          # o Excel abre com acento
    linhas = list(csv.DictReader(io.StringIO(texto[1:]), delimiter=";"))
    return r.headers["Content-Disposition"], linhas


def test_uma_faixa_uma_barra_e_uma_tabela_com_o_que_troca_num_pedaco_so(banco, logado):
    html = logado.get("/t/campo/rondas?aba=registros").get_data(as_text=True)
    vivo = html.split("<div data-rd-vivo>", 1)[1].split('id="cn-dica-flut"', 1)[0]
    # de cima para baixo: o título, os números (que o botão KPIs abre), as abas, a barra e a lista; tudo no pedaço que o campo-rondas.js troca
    ordem = [vivo.index(x) for x in ('class="cn-titulo"', 'class="kb-kpis', 'class="gc-subabas rd-abas"', "data-rd-form data-fo", "data-paginas-caixa")]
    assert ordem == sorted(ordem) and vivo.count("<table") == 1 and vivo.count("data-paginas>") == 1
    # a gaveta, a dica e os scripts ficam de fora: trocar a lista não os desliga
    for fora in ('id="rd-gaveta"', "paginas-lista.js", "campo-rondas.js", 'id="rd-lista-usinas"'):
        assert fora not in vivo and fora in html, fora
    # nada solto: sem o texto de paginação de antes, sem a linha do pendente e sem o aviso da mobilização
    for saiu in ("próximas", "página 1 de", "sem data de mobilização", 'class="rd-pend"', "cn-avatar"):
        assert saiu not in vivo, saiu


def test_a_linha_e_uma_so_e_a_cor_so_no_que_pede_acao(banco, logado):
    html = logado.get("/t/campo/rondas?aba=registros").get_data(as_text=True)
    linhas = re.findall(r'<tr class="rd-linha".*?</tr>', html, re.S)
    assert len(linhas) == 3 and all(x.count("<td") == 11 for x in linhas)
    # 90% de qualidade com pendência: amarelo na nota e no veredito; a duração de 1 h, neutra
    assert '<span class="rd-a">90%</span>' in linhas[0] and '<span class="rd-a">Atenção</span>' in linhas[0]
    assert "rd-r" not in "".join(linhas)
    # a ronda sem OS diz isso, em amarelo
    assert sum('<span class="rd-a">sem OS</span>' in x for x in linhas) == 1
    # o celular mostra o cartão com estas cinco células; as outras ficam na gaveta
    assert all(f'c{n}' in " ".join(re.findall(r'<td class="([^"]*)"', linhas[0])).split() for n in range(1, 6))
    css = (STATIC / "campo.css").read_text(encoding="utf-8")
    assert ".rd-t{width:100%;border-collapse:collapse;table-layout:fixed" in css
    assert ".rd-t td{height:38px;" in css


def test_a_planilha_e_a_lista_que_esta_na_tela(banco, logado):
    nome, todas = _csv(logado, "?csv=1")
    assert "rondas-30d.csv" in nome and len(todas) == 3
    # a busca como a da tela: cada palavra, sem acento e sem caixa, em qualquer dos campos
    assert [x["Usina"] for x in _csv(logado, "?csv=1&q=BRODOWSKI+fulano")[1]] == ["Brodowski 1"]
    assert _csv(logado, "?csv=1&q=xique")[1] == []
    assert len(_csv(logado, "?csv=1&dia=ontem")[1]) == 1
    # com as usinas sem ronda à vista, a planilha é a delas
    nome, sem = _csv(logado, "?csv=1&cob=sem")
    assert "usinas-sem-ronda-sem.csv" in nome
    assert [(x["Usina"], x["Última ronda"], x["Dias sem ronda"]) for x in sem] == [("Coração 1", "nunca", "")]


def test_os_trackers_sao_as_mesmas_rondas_e_seguem_os_filtros(banco, logado):  # noqa: F811
    """Levi: "E os trackers são separados mesmo das rondas, né? Eu achei bom": a aba lista as rondas em
    que a Performance apontou trackers, com quantos o técnico respondeu."""
    trk = {"Trackers apontados": 8, "Trackers respondidos": 2}
    _aba(banco, "rondas_app_campo", "OS de ronda", [
        _ronda(_dia(1), **trk), _ronda(_dia(3)),
        _ronda(_dia(2), usina="Thopen - Brodowski 1 - SP", ativo="THPN-BWK100", **dict(trk, **{"Trackers respondidos": 0}))])
    visao.limpar()
    h = logado.get("/t/campo/rondas?aba=trackers").get_data(as_text=True)
    assert "rd-t--trackers" in h and '<input type="hidden" name="aba" value="trackers">' in h
    assert h.count("<tr data-busca=") == 2 and "Trackers <b>2</b>" in h
    # respondeu parte: amarelo; nenhum: vermelho
    assert '<span class="rd-a">25%</span>' in h and '<span class="rd-r">0%</span>' in h
    assert logado.get("/t/campo/rondas?aba=trackers&usina=2").get_data(as_text=True).count("<tr data-busca=") == 1
    # o número do alto volta às Rondas, e a aba Rondas sai dos Trackers
    faixa = h.split('<nav class="kb-kpis', 1)[1].split("</nav>", 1)[0]
    assert "aba=trackers" not in faixa and re.search(r'href="\?aba=registros" data-troca [^>]*>Rondas <b>3</b>', h)
