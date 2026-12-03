"""Engenharia > Mesa do engenheiro (Levi, 18/10/2026): a primeira tela da Engenharia, a mesa de quem entrou (o
administrador escolhe de quem ver), com "Encaminhados para você" (até a pessoa mexer no ativo), "Com você" e "Críticos
sem dono", e a faixa com os três números. O clique abre a gaveta da Confiabilidade. Banco falso; nomes fictícios."""
import re

import pytest
import requests
from test_engenharia_acompanhamento import (ANA, ATIVO, BETO, PESSOAS, _a, _aid, _aid_de, _como,  # noqa: F401
                                            banco, tela)

from nexus.engenharia import acompanhamento as A
from nexus.cadastro import setor_ids as SID

URL = "/t/engenharia/mesa"
CAIO = {"email": "caio.prado@gridco.com.br", "nome": "Caio Prado"}      # administrador fora da Engenharia
INV02 = {"cod": "IBI200-INV02", "usina_id": 1, "usina_ligada_por": "de-para do Fracttal", "nivel": "atencao",
         "nFalha": 2, "n7": 1}


@pytest.fixture
def mesa(tela, monkeypatch):
    """A tela da Confiabilidade de test_engenharia_acompanhamento mais um crítico livre: IBI200-INV05 (4 falhas)."""
    from test_engenharia_confiabilidade import _os

    from nexus.engenharia import os_falhas
    from nexus.torres import engenharia as torre
    linhas = ([_os("IBI200-INVR1.3", d) for d in (1, 2, 3, 10)] + [_os("IBI200-TRK07", d) for d in (5, 20)]
              + [_os("IBI200-INV02", d) for d in (1, 4)] + [_os("IBI200-INV05", d) for d in (1, 2, 3, 4)])
    monkeypatch.setattr(os_falhas, "linhas", lambda: linhas)
    # as OS e as ETMs da pessoa (29/10/2026): o Quadro da equipe e a tela ETMs de mentira, vazios (nada vai à rede)
    from nexus.performance.etm import leitura as ETM
    from nexus.engenharia import os_equipe as OE
    for mod in (OE, ETM):
        monkeypatch.setattr(mod, "pedir_releitura", lambda app=None, esperar=False, forcar=False: None)
        monkeypatch.setattr(mod, "marcar_uso", lambda: None)
    monkeypatch.setattr(OE, "dados", lambda: {"os": [], "equipe": [], "faltam": [], "lido": 1.0, "lendo": False,
                                               "erro": ""})
    monkeypatch.setattr(ETM, "dados", lambda: {"os": [], "usinas": {}, "lido": 1.0, "lendo": False, "erro": "",
                                                "erro_setores": ""})
    torre._CACHE.clear()
    return tela


def _secao(html, titulo):
    """O trecho de uma seção da Mesa, do título até o fim dela."""
    marca = f">{titulo}</h2>"
    return html.split(marca, 1)[1].split("</section>", 1)[0] if marca in html else ""


def test_respondeu_marca_quem_mexeu_depois_de_receber(banco):
    A.pegar(ATIVO, ANA, pode=True)
    assert _a()["respondeu"] is True                                  # quem pega já está mexendo
    A.encaminhar(ATIVO, A.codigo(BETO), ANA, True, PESSOAS())
    assert _a()["respondeu"] is False
    A.comentar(_aid(), "passei para você", ANA, True)                 # quem encaminhou comentar não é resposta
    assert _a()["respondeu"] is False
    A.comentar(_aid(), "vou ver amanhã", BETO, True)
    assert _a()["respondeu"] is True


def test_a_mesa_e_a_primeira_tela_da_engenharia_e_e_do_setor():
    from nexus.auth import pre_carga
    from nexus.torres import engenharia as torre
    t = torre.TORRE.telas[0]
    assert t.id == "mesa" and t.do_setor == SID.ENGENHARIA
    assert "engenharia/mesa" in pre_carga.FORA                        # lê as OS de falha do Fracttal ao abrir


def test_mesa_mostra_o_que_e_meu_e_os_criticos_sem_dono(mesa, cliente):
    html = _como(cliente, ANA).get(URL).get_data(as_text=True)
    assert "IBI200-INVR1.3" in _secao(html, "Críticos com você")
    sem_dono = _secao(html, "Críticos sem dono")
    assert "IBI200-INV05" in sem_dono and "Pegar para acompanhar" in sem_dono
    assert "IBI200-INV02" not in sem_dono and "IBI200-INVR1.3" not in sem_dono      # atenção; e o que tem dono
    assert 'class="eg-gaveta"' in html and 'data-gaveta="g' in html                # o clique abre a gaveta


def test_cada_um_ve_a_sua_mesa(mesa, cliente):
    html = _como(cliente, BETO).get(URL).get_data(as_text=True)
    assert "A sua mesa" in html and ">Críticos com você</h2>" in html
    assert "IBI200-INVR1.3" not in _secao(html, "Críticos com você") and 'name="pessoa"' not in html
    # quem não é administrador não vê a mesa de outra pessoa pelo endereço
    html = cliente.get(URL + "?pessoa=" + A.codigo(ANA)).get_data(as_text=True)
    assert "IBI200-INVR1.3" not in _secao(html, "Críticos com você")


def test_encaminhado_fica_ate_eu_mexer(mesa, cliente):
    A.encaminhar(INV02, A.codigo(ANA), BETO, True, PESSOAS())
    html = _como(cliente, ANA).get(URL).get_data(as_text=True)
    caixa = _secao(html, "Encaminhados para você")
    assert "IBI200-INV02" in caixa and "Encaminhado por Beto Souza" in caixa
    assert "IBI200-INV02" not in _secao(html, "Críticos com você")                       # sem repetir
    A.comentar(_aid_de("IBI200-INV02"), "Vou olhar amanhã", ANA, True)
    html = cliente.get(URL).get_data(as_text=True)
    assert "IBI200-INV02" not in _secao(html, "Encaminhados para você")
    assert "IBI200-INV02" in _secao(html, "Críticos com você")


def test_os_numeros_do_topo(mesa, cliente):
    A.encaminhar(INV02, A.codigo(ANA), BETO, True, PESSOAS())
    html = _como(cliente, ANA).get(URL).get_data(as_text=True)
    faixa = html.split('<section class="kb-kpis', 1)[1].split("</section>", 1)[0]
    rotulos = re.findall(r'<span class="kb-kpi-rot">([^<]+)</span>', faixa)
    valores = re.findall(r'<b class="kb-kpi-v[^"]*">([^<]+)</b>', faixa)
    assert rotulos == ["Encaminhados para você", "Críticos com você", "Críticos sem dono"]
    assert valores == ["1", "1", "1"]                       # INV02; INVR1.3 (o da lista Com você); INV05
    assert 'kb-kpi-v--alerta">1<' in faixa and 'kb-kpi-v--critico">1<' in faixa
    assert "chegou <b>hoje</b>" in faixa and "há 0 dias" not in faixa                # encaminhado agora


def test_administrador_escolhe_de_quem_ver(mesa, cliente, app):
    app.config["NEXUS_ADMINS"] = BETO["email"]                       # administrador é o da lista de agora
    html = _como(cliente, BETO, admin=True).get(URL + "?pessoa=" + A.codigo(ANA)).get_data(as_text=True)
    assert 'name="pessoa"' in html and "IBI200-INVR1.3" in _secao(html, "Críticos com Ana Lima")
    assert "A mesa de Ana Lima" in html
    # a senha de administrador não diz quem é: a Mesa pede para escolher a pessoa
    html = _como(cliente, None, admin=True).get(URL).get_data(as_text=True)
    assert "Escolha de quem ver a mesa" in html and 'name="pessoa"' in html


def test_mesa_com_o_banco_fora(mesa, cliente, monkeypatch):
    monkeypatch.setattr(mesa, "get", lambda *a, **k: (_ for _ in ()).throw(requests.ConnectionError("fora")))
    A.limpar()
    html = _como(cliente, ANA).get(URL).get_data(as_text=True)
    assert "Não consegui ler os acompanhamentos" in html
    # os três números do topo (as OS da pessoa, embaixo, vêm do Fracttal e têm a faixa delas)
    topo = html.split('aria-label="A mesa agora"', 1)[1].split("</section>", 1)[0]
    assert re.findall(r'<b class="kb-kpi-v[^"]*">([^<]+)</b>', topo) == ["—", "—", "—"]
    assert "Pegar para acompanhar" not in html


def test_comentario_com_html_sai_escapado_na_mesa(mesa, cliente):
    A.comentar(_aid_de("IBI200-INVR1.3"), "<script>alert(1)</script>", ANA, True)
    html = _como(cliente, ANA).get(URL).get_data(as_text=True)
    assert "&lt;script&gt;alert(1)" in html and "<script>alert(1)" not in html


def _escolhidas(html):
    sel = html.split('name="pessoa"', 1)[1].split("</select>", 1)[0]
    return sel, re.findall(r"<option[^>]*selected[^>]*>([^<]*)<", sel)


def test_administrador_fora_da_engenharia_escolhe_e_volta_para_a_sua_mesa(mesa, cliente, app, monkeypatch):
    # revisão final: o administrador da Performance não está na lista da Engenharia; o seletor marcava a 1ª pessoa
    # como escolhida (a mesa dela não abria pelo seletor) e não havia como voltar à sua
    from nexus.auth import setor_telas as ST
    monkeypatch.setattr(ST, "acesso", lambda: {"tudo": False, "telas": set(), "setor": {"id": SID.PERFORMANCE, "nome": "Performance"},
                                               "erro": ""})
    app.config["NEXUS_ADMINS"] = CAIO["email"]
    html = _como(cliente, CAIO, admin=True).get(URL).get_data(as_text=True)
    assert "A sua mesa" in html and _escolhidas(html)[1] == ["A sua mesa"]
    html = cliente.get(URL + "?pessoa=" + A.codigo(ANA)).get_data(as_text=True)
    sel, escolhidas = _escolhidas(html)
    assert escolhidas == ["Ana Lima"] and '<option value="">A sua mesa</option>' in sel
    # a mesa de outra pessoa diz de quem é, nos títulos e nos números
    assert "IBI200-INVR1.3" in _secao(html, "Críticos com Ana Lima") and _secao(html, "Críticos com você") == ""
    assert ">Encaminhados para Ana Lima</h2>" in html and ">Encaminhados para você</h2>" not in html
    faixa = html.split('<section class="kb-kpis', 1)[1].split("</section>", 1)[0]
    assert re.findall(r'<span class="kb-kpi-rot">([^<]+)</span>', faixa) == [
        "Encaminhados para Ana Lima", "Críticos com Ana Lima", "Críticos sem dono"]


def test_sem_pessoa_escolhida_os_numeros_dela_sao_traco(mesa, cliente, app):
    # a senha de administrador não diz quem é: "0 · nada esperando você" era um número de ninguém
    app.config["NEXUS_ADMINS"] = BETO["email"]
    html = _como(cliente, None, admin=True).get(URL).get_data(as_text=True)
    faixa = html.split('<section class="kb-kpis', 1)[1].split("</section>", 1)[0]
    assert re.findall(r'<b class="kb-kpi-v[^"]*">([^<]+)</b>', faixa) == ["—", "—", "1"]
    assert _escolhidas(html)[1] == ["Escolha a pessoa"]


def test_leitura_das_os_pela_metade_nao_vira_numero(mesa, cliente, monkeypatch):
    # revisão final: na 1ª leitura das OS a Mesa dizia "todo crítico tem dono" com 0 no número (a Confiabilidade avisa)
    from nexus.engenharia import os_falhas
    monkeypatch.setattr(os_falhas, "estado", lambda: {"lendo": True, "erro": "", "completa": False, "n": 3,
                                                       "vivas_em": None})
    html = _como(cliente, ANA).get(URL).get_data(as_text=True)
    assert "Lendo as OS de falha no Fracttal pela primeira vez" in html
    faixa = html.split('<section class="kb-kpis', 1)[1].split("</section>", 1)[0]
    assert re.findall(r'<b class="kb-kpi-v[^"]*">([^<]+)</b>', faixa)[2] == "—"


def test_numeros_da_mesa_empilham_sem_recuo_no_celular():
    # revisão final: a 900 px a faixa vira uma coluna, mas o .kb-kpi:nth-child(even) ainda recuava o 2º número
    from pathlib import Path
    css = Path("nexus/static/engenharia.css").read_text(encoding="utf-8")
    regra = re.search(r"@media \(max-width:900px\)\{\.eg-mesa-kpis\{[^}]*\}(.*?)\}\s*$", css, re.M | re.S)
    assert regra and ".eg-mesa-kpis .kb-kpi{padding:0;border-left:0}" in regra.group(1)


def test_a_engenharia_age_pela_mesa_sem_marcar_a_confiabilidade(app, monkeypatch):
    # revisão final: a Mesa é do setor Engenharia, mas as ações da gaveta vão para as rotas da Confiabilidade, e o portão
    # do setor pede a marca dela; sem a marca, o Pegar da Mesa voltava "O Nexus não gravou (HTTP 403)"
    from nexus.auth import setor_telas as ST
    monkeypatch.setattr(ST, "escolhas_de_dono", lambda: {})          # sem escolha na Central: vale o do código
    with app.app_context():
        telas = ST.das_do_setor({"id": SID.ENGENHARIA, "nome": "Engenharia"})
        assert ST.pode("/t/engenharia/mesa", telas)
        for acao in ("pegar", "encaminhar", "a1b2c3/salvar", "a1b2c3/comentar"):
            assert ST.pode(f"/t/engenharia/confiabilidade/acompanhamento/{acao}", telas)


def test_etiqueta_longa_quebra_dentro_do_cartao_no_celular():
    # prova a 375 px (18/10/2026): "já acompanhado · Comunicação em 14/10" (sem quebra) alargava a coluna do corpo do
    # cartão e passava da borda; a coluna encolhe e, no celular, a etiqueta quebra a linha
    from pathlib import Path
    css = Path("nexus/static/engenharia.css").read_text(encoding="utf-8")
    assert re.search(r"\.eg-item-corpo\{[^}]*grid-template-columns:minmax\(0,1fr\)", css)
    assert re.search(r"@media \(max-width:480px\)\{[^@]*\.eg-item-tags \.eg-tag\{white-space:normal\}", css)


# ── a Mesa de 29/10/2026: o cartão enxuto, as OS e as ETMs da pessoa ────────────────────────────────────────────────────
def test_criticos_sem_dono_com_o_ativo_e_a_usina_embaixo_sem_o_codigo(mesa, cliente):
    # Levi, 29/10/2026: "Esse nome cinza ao lado do nome do ativo pode ficar abaixo do ativo" e "pode tirar o código do
    # ativo, deixa só ativo e usina"; "esses cards de Crit A B e C podem ser sem essa borda, só a palavra pintada"
    sem_dono = _secao(_como(cliente, ANA).get(URL).get_data(as_text=True), "Críticos sem dono")
    tit = sem_dono.split('class="eg-item-tit"', 1)[1].split("</span>", 1)[0]
    assert "<code>" not in tit and "Ibaté 2" not in tit
    sub = sem_dono.split('class="eg-item-sub"', 1)[1].split("</span>", 1)[0]
    assert "Ibaté 2 - SP" in sub and "IBI200-INV05" not in sub
    assert "eg-tag--sem" in sem_dono and "eg-mesa-sem-dono" in sem_dono


def test_com_voce_traz_o_codigo_e_a_usina_embaixo_do_nome(mesa, cliente):
    com = _secao(_como(cliente, ANA).get(URL).get_data(as_text=True), "Críticos com você")
    sub = com.split('class="eg-item-sub"', 1)[1].split("</span>", 1)[0]
    assert "IBI200-INVR1.3" in sub and "Ibaté 2 - SP" in sub


def _oss_da_ana():
    """As OS da Ana no Quadro da equipe: a 501 a fazer e atrasada, a 502 em execução, a 503 esperando a verificação e a
    504 concluída ontem."""
    from test_engenharia_equipe import AGORA, _w

    from nexus.engenharia import os_equipe as OE
    ontem = (AGORA - __import__("datetime").timedelta(days=1)).isoformat()
    linhas = [_w("501", 1, pid=11, prog_dias=-2), _w("502", 1, task="IN_PROGRESS", pid=11),
              _w("503", 2, task="DONE", pid=11), _w("504", 3, task="DONE", pid=11, fim=ontem)]
    return OE.montar(linhas, {"id": 11, "nome": "Ana Lima"}, AGORA)


def test_as_os_da_pessoa_na_mesa(mesa, cliente, monkeypatch):
    # Levi, 29/10/2026: "Quero informações das OSs daquela pessoa" — as do Quadro da equipe, pela pessoa da mesa
    from nexus.engenharia import os_equipe as OE
    oss = _oss_da_ana()
    monkeypatch.setattr(OE, "dados", lambda: {"os": oss, "equipe": [{"id": 11, "nome": "Ana Lima"}], "faltam": [],
                                               "lido": 1.0, "lendo": False, "erro": ""})
    html = _como(cliente, ANA).get(URL).get_data(as_text=True)
    sec = _secao(html, "As OS de você")
    for n in ("501", "502", "503"):
        assert f'href="/t/engenharia/equipe/os/{n}"' in sec, n
    assert 'href="/t/engenharia/equipe/os/504"' not in sec                 # a concluída conta, mas não vai na lista
    assert re.findall(r'kb-kpi-rot">([^<]+)<', sec)[:2] == ["Em aberto", "Atrasadas"]
    # quem é do setor mas não está na equipe que o Quadro lê não vê zero (revisão de 29/10/2026): o número seria falso
    sec = _secao(_como(cliente, BETO).get(URL).get_data(as_text=True), "As OS de você")
    assert "Nenhuma OS" not in sec and "não está na equipe do Quadro da equipe" in sec


def test_a_leitura_velha_do_quadro_diz_que_o_fracttal_nao_respondeu(mesa, cliente, monkeypatch):
    from nexus.engenharia import os_equipe as OE
    oss = _oss_da_ana()
    monkeypatch.setattr(OE, "dados", lambda: {"os": oss, "equipe": [{"id": 11, "nome": "Ana Lima"}], "faltam": [],
                                               "lido": 1.0, "lendo": False, "erro": "HTTPError: 429"})
    sec = _secao(_como(cliente, ANA).get(URL).get_data(as_text=True), "As OS de você")
    assert "o Fracttal não respondeu agora" in sec


# ── a Mesa de 30/10/2026 ────────────────────────────────────────────────────────────────────────────────────────────
def _oss_de_tipos():
    """As OS da Ana de vários tipos de ativo: um inversor, um relé, uma ETM e a OS de análise de um crítico."""
    from test_engenharia_equipe import AGORA, _w

    from nexus.engenharia import os_equipe as OE
    linhas = [_w("601", 1, pid=11, prog_dias=-1),
              _w("602", 1, pid=11, items_log_description="Relé da Cabine 2 {X-RELE2}", code="X-RELE2"),
              _w("603", 1, pid=11, items_log_description="Estação Meteorológica {X-ETM1}", code="X-ETM1"),
              _w("604", 1, pid=11, items_log_description="Inversor 1.3 {IBI200-INVR1.3}", code="IBI200-INVR1.3",
                 id_work_order=39001)]
    return OE.montar(linhas, {"id": 11, "nome": "Ana Lima"}, AGORA)


def test_as_os_da_pessoa_por_tipo_de_ativo_sem_as_dos_criticos(mesa, cliente, monkeypatch):
    # Levi, 30/10/2026: "conta o total inicialmente e separe por tipo de ativo! Inversor, Tracker, Disjuntor, ETM etc";
    # e a OS do crítico "conta nos críticos e não conta nas OSs"
    from nexus.engenharia import os_equipe as OE
    aid = _aid_de("IBI200-INVR1.3")
    A.gerar_os(aid, {"id": 39001, "folio": "604"}, ANA, True)
    oss = _oss_de_tipos()
    monkeypatch.setattr(OE, "dados", lambda: {"os": oss, "equipe": [{"id": 11, "nome": "Ana Lima"}], "faltam": [],
                                               "lido": 1.0, "lendo": False, "erro": ""})
    sec = _secao(_como(cliente, ANA).get(URL).get_data(as_text=True), "As OS de você")
    assert re.findall(r'class="eg-mesa-tipo">([^<]+)<i>(\d+)</i>', sec) == [("ETM ", "1"), ("Inversor ", "1"),
                                                                           ("Relé ", "1")]
    assert 'href="/t/engenharia/equipe/os/604"' not in sec                     # a do crítico está em Críticos com
    assert re.findall(r'kb-kpi-rot">Em aberto<.*?kb-kpi-v[^>]*>(\d+)<', sec, re.S)[0] == "3"
    assert "As ETMs de você" not in _como(cliente, ANA).get(URL).get_data(as_text=True)


def test_abrir_o_quadro_ja_filtrado_na_pessoa(mesa, cliente, monkeypatch):
    monkeypatch.setattr(A, "pessoas_da_engenharia", lambda: [{"hmac": A.codigo(ANA), "nome": "Ana Lima", "fid": "11"},
                                                            {"hmac": A.codigo(BETO), "nome": "Beto Souza", "fid": "12"}])
    from nexus.engenharia import os_equipe as OE
    oss = _oss_de_tipos()
    monkeypatch.setattr(OE, "dados", lambda: {"os": oss, "equipe": [{"id": 11, "nome": "Ana Lima"}], "faltam": [],
                                               "lido": 1.0, "lendo": False, "erro": ""})
    html = _como(cliente, ANA).get(URL).get_data(as_text=True)
    assert 'href="/t/engenharia/equipe?pessoa=11"' in html
    quadro = cliente.get("/t/engenharia/equipe?pessoa=11").get_data(as_text=True)
    assert "searchParams.get('pessoa')" in quadro or "get('pessoa')" in quadro


def test_criticos_sem_dono_mostra_seis_e_rola(mesa, cliente):
    html = _como(cliente, ANA).get(URL).get_data(as_text=True)
    assert 'class="eg-itens eg-mesa-sem-dono" data-eg-max="6"' in html


def test_o_quadro_marca_a_os_do_critico(mesa, cliente, monkeypatch):
    # Levi, 30/10/2026: "quero que o crítico também tenha um visual diferente no quadro da equipe"
    import json as _json

    from nexus.engenharia import os_equipe as OE
    aid = _aid_de("IBI200-INVR1.3")
    A.gerar_os(aid, {"id": 39001, "folio": "604"}, ANA, True)
    oss = _oss_de_tipos()
    monkeypatch.setattr(OE, "dados", lambda: {"os": oss, "equipe": [{"id": 11, "nome": "Ana Lima"}], "faltam": [],
                                               "lido": 1.0, "lendo": False, "erro": ""})
    html = _como(cliente, ANA).get("/t/engenharia/equipe").get_data(as_text=True)
    dados = _json.loads(html.split('id="kb-dados">', 1)[1].split("</script>", 1)[0])
    criticos = {o["os"] for o in dados["oss"] if o.get("critico")}
    assert criticos == {"604"} and "kb-card--critico" in html

