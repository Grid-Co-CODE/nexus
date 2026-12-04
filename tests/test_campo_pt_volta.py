"""Depois de assinar, o card volta para a tela de onde a pessoa veio (30/11/2026). Um supervisor: "não tem como depois que
eu assinar uma PT ele voltar justamente pra tela que estava? toda PT que eu assino ele volta pro Início, aí preciso
voltar lá, botar o filtro de novo pra ver as que estão pra mim e assinar".

O que estes testes seguram: o Assinar da lista leva o `de` com o filtro; o card guarda o `de` no Voltar e, vindo da APR e
PT ou da lista do celular, assinar volta direto para a lista, com o filtro e o "salvo"; vindo de outra tela, o card fica
com o salvo e o Voltar leva à tela de antes; endereço de fora não vira volta. Banco falso e nomes de mentira."""
from urllib.parse import quote

from test_campo_pt_assinar import RESP, _sessao, com_responsavel  # noqa: F401 (fixture)
from test_campo_visao import ASSINATURA_PNG, banco  # noqa: F401 (fixture)

LISTA = "/t/hseq/apr-pt?responsavel=Respons%C3%A1vel+Exemplo"
CARD = "/t/campo/pt/PT-1/assinar?ativo=THPN-ALT100-INVR1"


def test_o_assinar_da_lista_leva_o_de_com_o_filtro(app, com_responsavel):
    html = _sessao(app, RESP, "Responsável Exemplo").get(LISTA).get_data(as_text=True)
    assert f"{CARD}&amp;de=/t/hseq/apr-pt%3Fresponsavel%3D" in html


def test_vindo_da_apr_e_pt_assinar_volta_para_a_lista_com_o_filtro(app, com_responsavel):
    c = _sessao(app, RESP, "Responsável Exemplo")
    de = "/t/hseq/apr-pt?responsavel=Respons%C3%A1vel+Exemplo"
    card = c.get(CARD + "&de=" + quote(de, safe="")).get_data(as_text=True)
    assert '>Voltar</a>' in card and f'value="{de}"' in card                  # o formulário volta para a lista
    r = c.post("/os/_nexus/pt/PT-1/decidir", data={"decisao": "de_acordo", "assinatura_png": ASSINATURA_PNG,
                                                   "codigo": "THPN-ALT100-INVR1", "volta": de, "card": "1"})
    assert r.status_code == 302 and r.headers["Location"].endswith(de)
    lista = c.get(de).get_data(as_text=True)
    assert "Decisão da PT-1 salva no banco" in lista


def test_vindo_de_outra_tela_o_card_fica_e_o_voltar_leva_a_ela(app, com_responsavel):
    c = _sessao(app, RESP, "Responsável Exemplo")
    card = c.get(CARD + "&de=" + quote("/t/pcm/quadro", safe="")).get_data(as_text=True)
    assert 'href="/t/pcm/quadro" aria-label="Voltar à tela de antes">Voltar</a>' in card
    assert f'name="volta" value="{CARD}&amp;de=%2Ft%2Fpcm%2Fquadro"' in card


def test_endereco_de_fora_nao_vira_volta(app, com_responsavel):
    c = _sessao(app, RESP, "Responsável Exemplo")
    for ruim in ("//outro.site/x", "https://outro.site/x"):
        card = c.get(CARD + "&de=" + quote(ruim, safe="")).get_data(as_text=True)
        assert 'aria-label="Voltar à tela de antes"' not in card and 'aria-label="Fechar e ir para o início' in card
        assert 'href="//outro.site' not in card and 'href="https://outro.site' not in card


def test_a_lista_do_celular_mostra_o_salvo_ao_voltar(app, com_responsavel):
    c = _sessao(app, RESP, "Responsável Exemplo")
    lista = c.get("/t/campo/pt/assinar").get_data(as_text=True)
    assert "&amp;de=/t/campo/pt/assinar" in lista
    c.post("/os/_nexus/pt/PT-1/decidir", data={"decisao": "de_acordo", "assinatura_png": ASSINATURA_PNG,
                                               "codigo": "THPN-ALT100-INVR1", "volta": "/t/campo/pt/assinar"})
    assert "De acordo da PT-1 salvo." in c.get("/t/campo/pt/assinar").get_data(as_text=True)


# a janela da PT na Visão do responsável (04/12/2026, o print de dois supervisores): o Voltar do card, depois de assinar,
# abria o pedaço da janela cru, sem a moldura nem o estilo, porque o `de` era o endereço do pedaço
JANELA = "/t/campo/responsaveis/pt/PT-1?ativo=THPN-ALT100-INVR1&volta=" + quote("/t/campo/responsaveis?u=1", safe="")


def test_o_assinar_da_janela_volta_para_a_visao_do_responsavel(app, com_responsavel):
    html = _sessao(app, RESP, "Responsável Exemplo").get(JANELA).get_data(as_text=True)
    assert f"{CARD}&amp;de=/t/campo/responsaveis?u%3D1" in html
    assert "de=/t/campo/responsaveis/pt" not in html and "de=%2Ft%2Fcampo%2Fresponsaveis%2Fpt" not in html


def test_a_janela_aberta_como_pagina_vira_o_card(app, com_responsavel):
    c = _sessao(app, RESP, "Responsável Exemplo")
    r = c.get(JANELA, headers={"Sec-Fetch-Dest": "document"})
    assert r.status_code == 302
    assert r.headers["Location"].startswith("/t/campo/pt/PT-1/assinar?")
    assert "ativo=THPN-ALT100-INVR1" in r.headers["Location"] and "de=/t/campo/responsaveis?u%3D1" in r.headers["Location"]
    # pelo fetch da janela, o pedaço segue
    assert c.get(JANELA, headers={"Sec-Fetch-Dest": "empty"}).status_code == 200
