"""O kanban e a janela do Quadro em pedaços (Levi, 30/11/2026: a Minha equipe reaproveita o mesmo Quadro, com a equipe e o
técnico no cartão). O que estes testes seguram: o Quadro do PCM renderiza igual a antes dos pedaços (as contagens e os
textos dos cartões foram tiradas da página ANTES da mudança, com o fixture da semana em curso dos testes do Quadro), o
cartão leva a usina, o técnico e a equipe, e os atributos que o arrastar da Minha equipe lê."""
import re
from datetime import date

from flask import render_template

from nexus.pcm import quadro as Q
from test_pcm_quadro import _banco


def _pagina(app, logado, tmp_path, monkeypatch):
    monkeypatch.setattr(Q, "hoje", lambda: date(2026, 10, 7))
    app.config.update(NEXUS_PCM_FONTE=str(_banco(tmp_path)), NEXUS_PCM_TRABALHO=str(tmp_path / "trab"))
    return logado.get("/t/pcm/quadro").get_data(as_text=True)


def _contar(html, classe):
    return len(re.findall(r'class="%s[ "]' % classe, html))


def test_o_quadro_renderiza_igual_depois_dos_pedacos(app, logado, tmp_path, monkeypatch):
    html = _pagina(app, logado, tmp_path, monkeypatch)
    # contagens tiradas da página antes de separar os pedaços
    assert {c: _contar(html, c) for c in ("q-cartao", "q-col", "q-fila", "q-det", "q-aviso")} == {
        "q-cartao": 6, "q-col": 3, "q-fila": 1, "q-det": 1, "q-aviso": 1}
    cartoes = re.findall(r'<div class="q-cartao.*?(?=<div class="q-cartao|</div>\s*</section>)', html, re.S)
    textos = [" ".join(re.sub(r"<[^>]+>", " ", x).split()) for x in cartoes]
    assert textos == [
        "OS 2 Não iniciada Corretiva Usina 1 - SP Tarefa 07:30 Manhã 1,5 h 1ª sem",
        "OS 1 Não iniciada Corretiva Usina 1 - SP Tarefa 13:00 Tarde 1,5 h 1ª sem",
        "OS 4 Finalizada MPA Usina 1 - SP Tarefa 08:00 Manhã 1,5 h 1ª sem",
        "OS 3 Não iniciada Corretiva Usina 1 - SP Sem hora Sem horário 1,5 h 1ª sem",
        "OS 5 Não iniciada MPM Reprog. Usina 1 - SP [Grid Co.] - MPM - Cabine 18:30 Noite 1,5 h 3ª sem",
        "OS 5 Não iniciada MPM Usina 1 - SP [Grid Co.] - MPM - Trafo 19:00 Noite 1,5 h 1ª sem"]


def _cartao(**extra):
    linha = {"os_id": "9", "tarefa": "T", "usina": "Usina 1 - SP", "tipo": "Corretiva", "dia": "Segunda-feira",
             "h_ini": "08:00", "duracao": 1, "vezes": 1}
    linha.update(extra)
    q = Q.montar({"week": "2026-W42", "rows": [linha], "pendentes": []}, [], {})
    return next(c for col in q["colunas"] for c in col["cartoes"])


def test_o_cartao_leva_usina_tecnico_e_equipe():
    k = _cartao(_uid=7, _tid=31, cluster="SP Norte 01", resp_os="Rafael Moura")
    assert (k["uid"], k["tid"], k["eq"], k["tec"]) == (7, 31, "SP Norte 01", "Rafael Moura")
    k = _cartao()
    assert (k["uid"], k["tid"], k["eq"], k["tec"]) == (None, None, "", "")


def test_a_coluna_e_o_cartao_tem_os_atributos_do_arrastar(app, logado, tmp_path, monkeypatch):
    html = _pagina(app, logado, tmp_path, monkeypatch)
    assert 'data-dia="seg"' in html and html.count('draggable="true"') == 6
    assert html.count("data-usina-id=") == 6 and html.count("data-tec-id=") == 6


def test_a_linha_da_equipe_so_com_mostrar_equipe(app, logado, tmp_path, monkeypatch):
    assert "q-c-eq" not in _pagina(app, logado, tmp_path, monkeypatch)
    q = Q.montar({"week": "2026-W42", "rows": [dict(
        os_id="9", tarefa="T", usina="Usina 1 - SP", tipo="Corretiva", dia="Segunda-feira", h_ini="08:00", duracao=1,
        vezes=1, _uid=7, _tid=31, cluster="SP Norte 01", resp_os="Rafael Moura")], "pendentes": []}, [], {})
    with app.test_request_context("/t/pcm/quadro"):
        html = render_template("pcm/_quadro_kanban.html", q=q, url_todos="/x", mostrar_equipe=True)
        assert '<div class="q-c-eq" title="SP Norte 01 · Rafael Moura">SP Norte 01 · Rafael Moura</div>' in html
        assert 'data-usina-id="7"' in html and 'data-tec-id="31"' in html
        # o que faltar some, sem o "·" sobrando
        q["colunas"][0]["cartoes"][0].update(eq="", tec="Rafael Moura")
        html = render_template("pcm/_quadro_kanban.html", q=q, url_todos="/x", mostrar_equipe=True)
        assert ">Rafael Moura</div>" in html and "· Rafael" not in html
        q["colunas"][0]["cartoes"][0].update(eq="", tec="")
        assert "q-c-eq" not in render_template("pcm/_quadro_kanban.html", q=q, url_todos="/x", mostrar_equipe=True)
        assert "q-c-eq" not in render_template("pcm/_quadro_kanban.html", q=q, url_todos="/x")
