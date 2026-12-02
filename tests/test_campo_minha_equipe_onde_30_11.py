"""Onde a equipe está agora, na coluna da Minha equipe (30/11/2026; `posicoes_do_responsavel` em
`nexus/torres/campo/equipe_tela.py` e a rota `/t/campo/responsaveis/equipe/onde`).

Levi, 30/11/2026: "na coluna lateral, uma coluna de localização da equipe" e "onde minha equipe está agora". A coluna
reusa o Mapa de equipe (a mesma regra de quem vê, o mesmo registro da LGPD gravado ANTES de qualquer posição sair);
só os técnicos das equipes em que o responsável é Responsável O&M.

Serviço do Mapa dublado como em `test_equipe_tela.py` (banco de mentira, relógio parado)."""
import pytest
from flask import session
from test_equipe_tela import (ADMIN, ANDANDO, CENTRO, EMAIL, FORA, NA_USINA, NOME, NOME_SUP, PCM, SEM_PERMISSAO,
                              SEM_POSICAO, SEM_SINAL, SUP_CENTRO, SUP_LESTE, USINA_A, _acessos, _entrar, banco,
                              pontos, relogio, setor)  # noqa: F401

from nexus.campo import responsaveis as campo_resp
from nexus.campo.equipe import situacao as SI
from nexus.torres.campo import equipe_tela as ET

URL = "/t/campo/responsaveis/equipe/onde"


class _Leitura:
    erro = ""
    dados = {"responsaveis_por_pessoa": {SUP_CENTRO: NOME_SUP[SUP_CENTRO], SUP_LESTE: NOME_SUP[SUP_LESTE]},
             "usinas": []}


@pytest.fixture
def visao_dublada(monkeypatch):
    monkeypatch.setattr(campo_resp, "visao_responsaveis", lambda: _Leitura())


def _como(app, email, fn, **sessao):
    with app.test_request_context():
        session.update({"logado": True, "usuario": {"email": email, "nome": "Pessoa", "perfil": ""}, **sessao})
        return fn()


def test_so_os_tecnicos_das_equipes_do_responsavel(app, pontos, setor):
    """O Responsável O&M do Centro vê os 4 técnicos da equipe Centro e nenhum da Leste."""
    r = _como(app, EMAIL[PCM], lambda: ET.posicoes_do_responsavel(SUP_CENTRO))
    assert r["pode"] is True
    assert {l["pid"] for l in r["linhas"]} == {NA_USINA, ANDANDO, FORA, SEM_SINAL}
    assert all("q_ponto" in l and "usina_id" in l for l in r["linhas"])
    leste = _como(app, EMAIL[PCM], lambda: ET.posicoes_do_responsavel(SUP_LESTE))
    assert {l["pid"] for l in leste["linhas"]} == {SEM_PERMISSAO, SEM_POSICAO}
    assert r["hora"] and isinstance(r["resumo"], list)


def test_sem_responsavel_nao_ha_posicao(app, pontos, setor):
    r = _como(app, EMAIL[PCM], lambda: ET.posicoes_do_responsavel(None))
    assert r["pode"] is False and r["linhas"] == [] and r["aviso"]


def test_grava_o_registro_antes_de_mostrar(app, pontos, setor):
    _como(app, EMAIL[PCM], lambda: ET.posicoes_do_responsavel(SUP_CENTRO))
    assert [a["acao"] for a in _acessos(pontos)] == ["abriu_mapa"]


def test_sem_registro_nenhuma_posicao(app, pontos, setor, monkeypatch):
    def falha(*a, **k):
        raise OSError("disco cheio")
    monkeypatch.setattr(pontos.registro, "acrescentar", falha)
    r = _como(app, EMAIL[PCM], lambda: ET.posicoes_do_responsavel(SUP_CENTRO))
    assert r["pode"] is False and r["linhas"] == [] and r["aviso"] == ET.SEM_REGISTRO


def test_o_cliente_nao_ve(app, pontos, setor):
    r = _como(app, EMAIL[PCM], lambda: ET.posicoes_do_responsavel(SUP_CENTRO), via="cliente")
    assert r["pode"] is False and r["linhas"] == []
    assert _acessos(pontos) == []                       # nem o registro: nada saiu


def test_na_usina_leva_o_id_da_usina(app, pontos, setor, monkeypatch):
    real = SI.situacao

    def falsa(est, coords, agora, cidade=None):
        s = real(est, coords, agora, cidade=cidade)
        if est is not None and s["chave"] in ("na_usina", "deslocamento"):
            s = {**s, "usina_perto": (7, 300)} if s["chave"] == "na_usina" else s
        return s
    monkeypatch.setattr(SI, "situacao", falsa)
    r = _como(app, EMAIL[PCM], lambda: ET.posicoes_do_responsavel(SUP_CENTRO))
    por = {l["pid"]: l for l in r["linhas"]}
    assert por[NA_USINA]["s"]["chave"] == "na_usina" and por[NA_USINA]["usina_id"] == 7
    assert por[ANDANDO]["s"]["chave"] == "deslocamento" and por[ANDANDO]["usina_id"] is None


def test_a_rota_devolve_o_pedaco_e_nao_guarda_copia(app, cliente, pontos, setor, visao_dublada):
    _entrar(cliente, EMAIL[PCM])
    r = cliente.get(URL, query_string={"responsavel": NOME_SUP[SUP_CENTRO]})
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and r.headers["Cache-Control"] == "no-store"
    assert 'class="me-tecs"' in html and html.count('class="me-tec ') == 4
    assert f'data-tec-id="{NA_USINA}"' in html and 'data-me-onde-hora="' in html and f"tecnico={NA_USINA}" in html
    # 01/12/2026 (Levi: "muito texto pequeno solto"): o aviso da LGPD e o link do Mapa de equipe moram no cabeçalho da
    # coluna, na página, como ícones com rótulo (test_campo_minha_equipe_01_12); o pedaço relido traz só a lista e a hora
    assert "Último ponto do Nexus Field" not in html and f"/t/campo/equipe?supervisor={SUP_CENTRO}" not in html
    assert NOME[SEM_POSICAO] not in html
    assert [a["acao"] for a in _acessos(pontos)] == ["abriu_mapa"]


def test_responsavel_que_nao_existe_e_404(cliente, pontos, setor, visao_dublada):
    _entrar(cliente, EMAIL[PCM])
    assert cliente.get(URL, query_string={"responsavel": "Ninguém"}).status_code == 404
    assert cliente.get(URL).status_code == 404


def test_o_cliente_so_ve_o_aviso(cliente, pontos, setor, visao_dublada):
    _entrar(cliente, EMAIL[PCM])
    with cliente.session_transaction() as s:
        s["via"] = "cliente"
    r = cliente.get(URL, query_string={"responsavel": NOME_SUP[SUP_CENTRO]})
    html = r.get_data(as_text=True)
    # o portão do cliente já barra a rota; e se passasse, o `_quem_ve` dentro dela deixa só o aviso
    assert 'class="me-tec ' not in html and NOME[NA_USINA] not in html
    assert _acessos(pontos) == []


def test_coordenadas_que_nao_abriram_avisam_e_as_linhas_saem(cliente, pontos, setor, visao_dublada, monkeypatch):
    """Como o Mapa: sem as coordenadas das usinas ninguém conta como na usina, e a coluna diz isso em vez de mostrar
    "Parado fora de usina" como se fosse certo."""
    from nexus.campo import mapa_responsaveis as MR
    monkeypatch.setattr(MR, "coordenadas", lambda: ({}, "x"))
    _entrar(cliente, EMAIL[PCM])
    html = cliente.get(URL, query_string={"responsavel": NOME_SUP[SUP_CENTRO]}).get_data(as_text=True)
    assert "Sem as coordenadas das usinas neste servidor (x)" in html
    assert html.count('class="me-tec ') == 4


def test_o_tecnico_sem_o_nexus_field_vem_sem_posicao(app, pontos, setor):
    """Rodada 3 (Levi, 01/12/2026: "Conseguir direcionar quais técnicos estão piores em relação a rondas"): o técnico das
    equipes do responsável que não usa o Nexus Field (fora do piloto) vem em `sem_field`, só com o nome e a equipe, para a
    coluna mostrar as rondas dele; nenhuma posição. A Oeste só tem o técnico de fora do piloto."""
    from test_equipe_tela import SUP_OESTE
    r = _como(app, EMAIL[PCM], lambda: ET.posicoes_do_responsavel(SUP_OESTE))
    assert r["linhas"] == []
    assert r["sem_field"] == [{"pid": 9, "nome": NOME[9], "equipe": "Equipe Oeste Teste"}]
    centro = _como(app, EMAIL[PCM], lambda: ET.posicoes_do_responsavel(SUP_CENTRO))
    assert centro["sem_field"] == []
