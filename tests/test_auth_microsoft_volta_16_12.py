"""A volta da Microsoft que não acha a ida neste navegador (16/12/2026, Levi, com o print: "Tá dando esse erro para quem
tenta logar no Nexus": "O login da Microsoft não começou neste navegador, ou já foi usado").

Cada ida vale uma volta só (o `state` sai da sessão na volta). Gente de verdade cai numa volta sem ida por caminhos
inocentes: o duplo clique no "Continuar como" (as duas idas saem do mesmo cookie e o navegador guarda o Set-Cookie de
uma e segue o endereço da outra), o recarregar a página quando a troca do código demora (em 16/12 a troca passou de
15 s duas vezes seguidas no servidor), o endereço `/entrar?code=` que o histórico do navegador completa. Nenhum desses
é ataque, e a tela de erro só mandava clicar de novo. Agora:
- quem já está dentro vai ao Nexus (nenhum código é trocado);
- quem não está ganha UMA ida nova sozinho (o `state` dela começa com `r.`); se a volta dessa também se perder, aí sim a
  tela diz o que houve, sem laço;
- a volta com `error` da Microsoft (a pessoa cancelou) segue na tela, sem ida nova;
- a troca do código tenta de novo uma vez quando a conexão nem abriu (o código não chegou à Microsoft, então não foi
  gasto); a que abriu e não respondeu não repete (o código pode ter sido gasto).
A Microsoft é a de mentira do test_auth_microsoft."""
from urllib.parse import parse_qs, urlsplit

import requests
from test_auth_microsoft import _b64, _claims, _fora_do_nexus, _ida, _volta, fake, ms  # noqa: F401  (fixtures)

from nexus.auth import microsoft


def _query(r) -> dict:
    return {k: v[0] for k, v in parse_qs(urlsplit(r.headers["Location"]).query).items()}


def test_a_mesma_volta_com_a_pessoa_ja_dentro_vai_ao_nexus(ms, cliente, fake):
    _r, _q, pedido = _ida(cliente, "/t/cos/mesa")
    assert _volta(cliente, fake, pedido).status_code == 302
    # o recarregar, ou a segunda volta do duplo clique: nada de tela de erro, e nenhum código trocado de novo
    r = cliente.get(f"/entrar?code=codigo-de-teste&state={pedido['state']}")
    assert r.status_code == 302 and urlsplit(r.headers["Location"]).path == "/"
    assert len(fake.pedidos) == 1 and cliente.get("/").status_code == 200


def test_volta_sem_ida_refaz_a_ida_uma_vez_e_depois_diz_o_que_houve(ms, cliente, fake):
    r = cliente.get("/entrar?code=codigo-de-teste&state=state-que-este-navegador-nao-tem")
    assert r.status_code == 302 and r.headers["Location"].startswith("https://login.microsoftonline.com/")
    q = _query(r)
    assert q["state"].startswith("r.") and q["prompt"] == "login"
    with cliente.session_transaction() as s:
        assert q["state"] in s["ms_pedidos"]
    assert fake.pedidos == [] and _fora_do_nexus(cliente)
    # a volta da ida refeita também perdida: a tela, sem outra ida (nada de laço)
    r = cliente.get("/entrar?code=codigo-de-teste&state=r.outra-perdida")
    assert r.status_code == 403 and microsoft.TEXTO_SEM_PEDIDO in r.get_data(as_text=True)
    assert fake.pedidos == [] and _fora_do_nexus(cliente)


def test_a_ida_refeita_entra_normalmente(ms, cliente, fake):
    r = cliente.get("/entrar?code=codigo-perdido&state=state-perdido")
    st = _query(r)["state"]
    with cliente.session_transaction() as s:
        pedido = dict(s["ms_pedidos"][st])
    assert _volta(cliente, fake, pedido).status_code == 302 and cliente.get("/").status_code == 200


def test_duplo_clique_a_volta_da_ida_atropelada_entra_pela_ida_refeita(ms, app, fake):
    # as duas idas saem do mesmo cookie: o navegador fica com o Set-Cookie de uma e segue o endereço da outra
    c1 = app.test_client()
    r1 = c1.get("/entrar?ms=1")
    st_perdido = _query(r1)["state"]
    with c1.session_transaction() as s:
        s.clear()                                    # o cookie que ficou não tem esta ida
    r = c1.get(f"/entrar?code=codigo-de-teste&state={st_perdido}")
    assert r.status_code == 302 and _query(r)["state"].startswith("r.") and fake.pedidos == []


def test_volta_com_erro_da_microsoft_e_sem_ida_fica_na_tela(ms, cliente, fake):
    r = cliente.get("/entrar?error=access_denied&state=state-perdido")
    assert r.status_code == 403 and microsoft.TEXTO_SEM_PEDIDO in r.get_data(as_text=True)
    assert fake.pedidos == []


def test_a_troca_tenta_de_novo_quando_a_conexao_nem_abriu(ms, cliente, fake, monkeypatch):
    _r, _q, pedido = _ida(cliente)
    ok = (200, {"id_token": f"{_b64({'alg': 'RS256'})}.{_b64(_claims(pedido['nonce']))}.assin"})
    respostas = [requests.ConnectTimeout("sem conexão"), ok]

    def _post(url, dados):
        fake.pedidos.append((url, dict(dados)))
        resp = respostas.pop(0)
        if isinstance(resp, Exception):
            raise resp
        return type("R", (), {"status_code": resp[0], "json": lambda self, c=resp[1]: c})()

    monkeypatch.setattr(microsoft, "_pedir_token", _post)
    r = cliente.get(f"/entrar?code=codigo-de-teste&state={pedido['state']}")
    assert r.status_code == 302 and len(fake.pedidos) == 2 and cliente.get("/").status_code == 200


def test_a_troca_que_abriu_e_nao_respondeu_nao_repete(ms, cliente, fake):
    _r, _q, pedido = _ida(cliente)
    fake.resposta = requests.ReadTimeout("abriu e não respondeu")
    r = cliente.get(f"/entrar?code=codigo-de-teste&state={pedido['state']}")
    assert r.status_code == 503 and microsoft.TEXTO_SEM_RESPOSTA in r.get_data(as_text=True)
    assert len(fake.pedidos) == 1
