"""As três rotas do contrato do Mapa de equipe com o Nexus Field (08/11/2026; `nexus/torres/campo/equipe_tela.py` e o
estado do processo em `nexus/campo/equipe/servico.py`).

O contrato (seção 8 do desenho, confirmado pela casca): a PÁGINA do App de Campo registra o aparelho com o ID token da
Microsoft (CORS só para a origem do App) e recebe a chave; o NATIVO manda as posições e revoga a chave com ela. 401 só
quando a chave ou o token não valem (a casca apaga a chave); 503 quando o servidor não tem como decidir agora (a
Microsoft ou o banco fora, a configuração faltando): a casca guarda a fila e a chave e tenta de novo.

Nada vai à rede: o token é trocado por um falso (`token_ms.conferir`), salvo nos testes que provam a configuração com o
conferidor de verdade; o banco é o `ApiPGFalsa`; o relógio é parado (`servico._agora`). Pessoas, e-mails e GUIDs de
mentira."""
import hashlib
import json
import logging
import threading
from datetime import date, datetime, timedelta, timezone

import pytest
import requests
import test_equipe_token as TT          # o par RSA, o JWKS e o token assinado de verdade, para o conferidor real
from pg_falso import ApiPGFalsa
from test_campo_visao import _aba

from nexus.auth import ROTAS_PUBLICAS
from nexus.cadastro.cifra import Cofre, gerar_chave
from nexus.campo import visao
from nexus.campo.equipe import (ABA_APARELHOS, ABA_PILOTO, CAB_APARELHOS, LIVRO_APARELHOS, LIVRO_PILOTO, MAX_PONTOS,
                                ORIGEM_APP)
from nexus.campo.equipe import servico as S
from nexus.campo.equipe import token_ms as T

DIRETORIO = "11111111-2222-3333-4444-555555555555"
CLIENTE = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
CHAVE_CADASTRO = gerar_chave()
AGORA = datetime(2026, 11, 8, 15, 0, tzinfo=timezone.utc)          # 12:00 em Brasília: dentro da janela das 6h às 22h
URL_APARELHO = "/t/campo/equipe/aparelho"
URL_POSICOES = "/t/campo/equipe/posicoes"
URL_REVOGAR = "/t/campo/equipe/aparelho/revogar"
OUTRA_ORIGEM = "https://outro-site.exemplo.test"
LAT, LON = -23.5505, -46.6333                                       # a coordenada de mentira dos pontos

# as pessoas do cadastro: o técnico do piloto, um técnico fora dele, uma supervisora (no piloto, mas não é técnica de
# campo) e um técnico desligado (no piloto)
TECNICO, FORA_DO_PILOTO, SUPERVISORA, DESLIGADO = 1, 2, 3, 4
EMAIL = {TECNICO: "tecnico.um@gridco.com.br", FORA_DO_PILOTO: "tecnico.dois@gridco.com.br",
         SUPERVISORA: "supervisora.campo@gridco.com.br", DESLIGADO: "tecnico.saiu@gridco.com.br"}


HOMONIMO = 5            # a 5ª ficha, que cada teste da identidade monta do seu jeito


def _ficha(pid, nome, email, vinculo="Colaborador de campo", status="Ativo", excluido="não"):
    """Uma linha de `cadastro_nexus · pessoas` como no banco: o nome e o e-mail só dentro da cifra."""
    sensivel = {"nome": nome, "nome_padrao": nome, **({"email": email} if email is not None else {})}
    return {"pessoa_id": pid, "vinculo": vinculo, "cargo": "Técnico O&M", "equipe_id": 10, "status": status,
            "excluido": excluido,
            "sensivel_cifrado": Cofre(CHAVE_CADASTRO).cifrar(json.dumps(sensivel), f"banco/pessoas/{pid}")}


def _pessoas(desligar=(), extra=()):
    fichas = [_ficha(TECNICO, "Técnico Um Teste", EMAIL[TECNICO]),
              _ficha(FORA_DO_PILOTO, "Técnico Dois Teste", EMAIL[FORA_DO_PILOTO]),
              _ficha(SUPERVISORA, "Supervisora Campo Teste", EMAIL[SUPERVISORA], vinculo="Supervisor de Campo"),
              _ficha(DESLIGADO, "Técnico Saiu Teste", EMAIL[DESLIGADO], status="Desligado"), *extra]
    for f in fichas:
        if f["pessoa_id"] in desligar:
            f["status"] = "Desligado"
    return fichas


def _decisao(pid, no_piloto, instante="2026-11-07T12:00:00Z"):
    return {"decisao_id": f"D{pid}{instante[11:13]}", "instante": instante, "data_id": 20261107, "pessoa_id": pid,
            "no_piloto": no_piloto, "decidida_por_hmac": "hmac-de-teste"}


PILOTO = [_decisao(TECNICO, "sim"), _decisao(SUPERVISORA, "sim"), _decisao(DESLIGADO, "sim")]


class Relogio:
    def __init__(self):
        self.agora = AGORA

    def andar(self, **kw):
        self.agora += timedelta(**kw)


class MicrosoftFalsa:
    """O `token_ms.conferir` de mentira: "token:<e-mail>" é o ID token do App de Campo daquela pessoa; o resto é
    recusado. Guarda cada chamada (a ida à Microsoft, para o teto) com o que a rota passou."""

    def __init__(self):
        self.chamadas, self.fora = [], False

    def conferir(self, token, *, cliente, diretorio, dominios=("gridco.com.br",), chaves_jwks=None, agora=None):
        self.chamadas.append({"cliente": cliente, "diretorio": diretorio, "dominios": tuple(dominios), "agora": agora})
        if self.fora:
            # o download das chaves que falhou de verdade (o `_baixar`), o único que liga o teto
            raise T.JwksSemResposta("chaves da Microsoft: ConnectionError")
        if not token.startswith("token:"):
            raise T.TokenRecusado("assinatura não confere")
        return token.removeprefix("token:")


class SessaoFora:
    """O banco fora do ar: todo pedido levanta, como a rede caída."""

    def get(self, *a, **k):
        raise requests.ConnectionError("banco fora (teste)")

    post = get


@pytest.fixture
def relogio(monkeypatch):
    r = Relogio()
    monkeypatch.setattr(S, "_agora", lambda: r.agora)
    return r


@pytest.fixture
def banco(app, tmp_path, monkeypatch, relogio):
    api = ApiPGFalsa()
    _aba(api, "cadastro_nexus", "pessoas", _pessoas())
    _aba(api, LIVRO_PILOTO, ABA_PILOTO, PILOTO)
    app.config.update(GRIDCO_DB_API="http://pg.falso", NEXUS_CHAVE_CADASTRO=CHAVE_CADASTRO,
                      NEXUS_DADOS=str(tmp_path / "dados"), NEXUS_EQUIPE_MS_CLIENT_ID=CLIENTE,
                      NEXUS_EQUIPE_MS_TENANT_ID=DIRETORIO)
    app.extensions["nexus_dados_sessao"] = api

    def a_rede(url):
        raise AssertionError(f"pedido de verdade à Microsoft: {url}")
    monkeypatch.setattr(T, "_pedir_jwks", a_rede)
    visao.limpar()
    T._GUARDADAS.clear()
    T._RELEITURA.clear()
    yield api
    visao.limpar()
    T._GUARDADAS.clear()
    T._RELEITURA.clear()


@pytest.fixture
def ms(monkeypatch):
    m = MicrosoftFalsa()
    monkeypatch.setattr(T, "conferir", m.conferir)
    return m


def _registrar(cliente, pid=TECNICO, aparelho="aparelho-1", origem=ORIGEM_APP, token=None, app="NexusField/1.2.0"):
    h = {"Authorization": f"Bearer {token or 'token:' + EMAIL[pid]}"}
    if origem:
        h["Origin"] = origem
    return cliente.post(URL_APARELHO, json={"aparelho": aparelho, "app": app}, headers=h)


def _chave(cliente, pid=TECNICO, aparelho="aparelho-1") -> str:
    r = _registrar(cliente, pid, aparelho)
    assert r.status_code == 200 and r.get_json()["coleta"] is True, r.get_data(as_text=True)
    return r.get_json()["chave"]


def _ponto(minutos_atras=0, mov=False):
    t = int((AGORA - timedelta(minutes=minutos_atras)).timestamp() * 1000)
    return {"t": t, "lat": LAT, "lon": LON, "prec": 8.0, "vel": 1.5 if mov else 0.0, "mov": mov}


def _posicoes(cliente, chave, pontos=(), aparelho="aparelho-1", **extra):
    corpo = {"aparelho": aparelho, "fuso": -180, "pontos": list(pontos), **extra}
    return cliente.post(URL_POSICOES, json=corpo, headers={"Authorization": f"Bearer {chave}"})


def _revogar(cliente, chave, aparelho="aparelho-1"):
    h = {"Authorization": f"Bearer {chave}"} if chave else {}
    return cliente.post(URL_REVOGAR, json={"aparelho": aparelho}, headers=h)


def _reiniciar(app):
    """O Nexus reinicia ANTES da gravação em lote, sem publicar nada (revisão final de 08/11/2026: a gravação é a cada
    5 min e todo push reinicia o servidor). O serviço sai da memória, e o próximo pedido o cria de novo do diário e do
    jornal das filas em disco (cifrados) e do livro do banco."""
    app.extensions.pop("nexus_equipe")


def _gravar(app, relogio):
    """Uma rodada do gravador em lote (a cada 5 min no servidor), com o banco falso e sem coordenada de usina."""
    from nexus.campo.equipe.gravador import Gravador
    app.config["GRIDCO_SQL_TOKEN"] = "token-de-teste"
    Gravador(app, S.do_app(app), usinas=lambda: {}).rodada(relogio.agora)


# ── CORS: só a página do App ──────────────────────────────────────────────────────────────────────────────────────────
def test_o_preflight_so_abre_para_a_origem_do_app(cliente, banco):
    pede = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization, content-type"}
    r = cliente.options(URL_APARELHO, headers={"Origin": ORIGEM_APP, **pede})
    assert r.status_code == 204
    assert r.headers["Access-Control-Allow-Origin"] == ORIGEM_APP
    cab = {x.strip().lower() for x in r.headers["Access-Control-Allow-Headers"].split(",")}
    assert {"authorization", "content-type"} <= cab
    assert "POST" in r.headers["Access-Control-Allow-Methods"]
    assert "Origin" in r.headers.get("Vary", "")
    assert "Access-Control-Allow-Credentials" not in r.headers          # o token vai no cabeçalho; cookie nenhum
    # outra origem, a que só começa igual e o pedido sem origem: sem o cabeçalho, o navegador barra
    for origem in (OUTRA_ORIGEM, ORIGEM_APP + ".exemplo.test", "null", None):
        h = {**pede, **({"Origin": origem} if origem else {})}
        r = cliente.options(URL_APARELHO, headers=h)
        assert "Access-Control-Allow-Origin" not in r.headers, origem
    # as rotas do nativo não abrem CORS para ninguém, nem para a página do App
    for url in (URL_POSICOES, URL_REVOGAR):
        r = cliente.options(url, headers={"Origin": ORIGEM_APP, **pede})
        assert "Access-Control-Allow-Origin" not in r.headers, url


def test_o_post_leva_o_cors_da_origem_do_app_em_toda_resposta(cliente, banco, ms):
    """A página só lê o código da resposta com o cabeçalho: sem ele no 401, ela não saberia que tem de pedir de novo."""
    for r in (_registrar(cliente), _registrar(cliente, token="token-forjado")):
        assert r.status_code in (200, 401)
        assert r.headers["Access-Control-Allow-Origin"] == ORIGEM_APP and "Origin" in r.headers["Vary"]
    r = _registrar(cliente, origem=OUTRA_ORIGEM)
    assert r.status_code == 200 and "Access-Control-Allow-Origin" not in r.headers
    assert "Origin" in r.headers["Vary"]                                  # a cópia de um proxy não serve à outra origem


# ── o registro do aparelho ───────────────────────────────────────────────────────────────────────────────────────────
def test_registro_do_tecnico_do_piloto_devolve_a_chave(app, cliente, banco, ms):
    r = _registrar(cliente)
    assert r.status_code == 200
    corpo = r.get_json()
    assert set(corpo) == {"coleta", "chave"} and corpo["coleta"] is True
    chave = corpo["chave"]
    assert len(chave) == 43 and "=" not in chave
    assert "no-store" in r.headers["Cache-Control"]                       # a chave não fica em cache nenhum
    # a rota passou a configuração e os domínios da Grid ao conferidor
    assert ms.chamadas[-1]["cliente"] == CLIENTE and ms.chamadas[-1]["diretorio"] == DIRETORIO
    assert ms.chamadas[-1]["dominios"] == ("gridco.com.br",)
    # o banco só verá o hash; a chave em claro não está no evento
    ev = [dict(zip(CAB_APARELHOS, x)) for x in S.do_app(app).chaveiro.eventos_novos()]
    assert [(e["evento"], e["pessoa_id"], e["aparelho"], e["app"]) for e in ev] == [
        ("emitida", TECNICO, "aparelho-1", "NexusField/1.2.0")]
    assert ev[0]["chave_hash"] == hashlib.sha256(chave.encode()).hexdigest() and chave not in str(ev)


def test_registro_de_quem_nao_e_tecnico_de_campo_ativo_devolve_coleta_false(app, cliente, banco, ms):
    # no piloto mas não é técnico de campo; no piloto mas desligado; e-mail que o cadastro não conhece; e o técnico fora
    # do piloto que não chama de dentro do Nexus Field (sem o app no corpo)
    for token in ("token:" + EMAIL[SUPERVISORA], "token:" + EMAIL[DESLIGADO], "token:ninguem.aqui@gridco.com.br"):
        r = _registrar(cliente, token=token)
        assert r.status_code == 200 and r.get_json() == {"coleta": False}, token
    r = _registrar(cliente, token="token:" + EMAIL[FORA_DO_PILOTO], app="")
    assert r.status_code == 200 and r.get_json() == {"coleta": False}
    assert S.do_app(app).chaveiro.eventos_novos() == []                    # ninguém recebeu chave


def test_o_tecnico_que_abre_o_nexus_field_pela_primeira_vez_recebe_a_chave_na_hora(app, cliente, banco, ms):
    """26/11/2026: técnicos instalaram o Nexus Field e abriram uma vez; o Nexus respondeu coleta false porque o livro do
    App (quem instalou) só sai de hora em hora, e a casca só pergunta de novo 6 h depois. Sem a chave não vinham o
    termo, a trava nem a coleta. O Levi: "a gente não está mais no modo piloto [...] Tem que receber a chave, né?". O
    pedido que vem de dentro do Nexus Field (o app no corpo) já é a prova de que a pessoa tem o app."""
    r = _registrar(cliente, token="token:" + EMAIL[FORA_DO_PILOTO])         # fora do piloto e fora do livro do App
    assert r.status_code == 200 and r.get_json()["coleta"] is True and r.get_json()["chave"]
    chave = r.get_json()["chave"]
    # a coleta segue nos lotes seguintes: a chave ativa conta como ter o app
    assert _posicoes(cliente, chave, [_ponto(1)], aparelho="aparelho-1").get_json() == {"aceitos": 1, "coleta": True}
    # só o técnico de campo ativo: a supervisora e o desligado seguem fora, mesmo de dentro do Nexus Field
    assert _registrar(cliente, token="token:" + EMAIL[SUPERVISORA]).get_json() == {"coleta": False}
    assert _registrar(cliente, token="token:" + EMAIL[DESLIGADO]).get_json() == {"coleta": False}


def test_quem_o_administrador_parou_nao_recebe_a_chave_nem_de_dentro_do_nexus_field(app, cliente, banco, ms):
    _aba(banco, LIVRO_PILOTO, ABA_PILOTO, PILOTO + [_decisao(FORA_DO_PILOTO, "não", "2026-11-08T12:00:00Z")])
    visao.limpar()
    S.do_app(app).esquecer_piloto()
    r = _registrar(cliente, token="token:" + EMAIL[FORA_DO_PILOTO])
    assert r.status_code == 200 and r.get_json() == {"coleta": False}
    assert S.do_app(app).chaveiro.eventos_novos() == []



def test_quem_instalou_o_app_registra_e_e_coletado_sem_estar_no_piloto(app, cliente, banco, ms):
    """17/11/2026, Levi: "Quero que os técnicos que apareçam no mapa sejam os mesmos que instalaram o app e não só os
    que botei no piloto!". O técnico fora do piloto que aparece no livro do App (instalou e entrou com login) ganha a
    chave e a coleta; a saída que o administrador grava para a coleta dele mesmo com o app."""
    from nexus.cadastro.ligacao_campo import codigo_da_pessoa
    from nexus.campo import field_aparelhos as NF
    hmac_ = "h" * 32
    app.config.update(NEXUS_PESSOA_HMAC=hmac_)
    _aba(banco, NF.LIVRO, NF.ABA, [{NF.C_PESSOA: codigo_da_pessoa(hmac_, EMAIL[FORA_DO_PILOTO]), NF.C_APARELHO: "Moto G35",
                                    NF.C_VERSAO: "NexusField/1.2.4", NF.C_INSTALADO: "2026-11-10T08:00:00",
                                    NF.C_ACESSO: "2026-11-17T08:00:00"}])
    visao.limpar()
    r = _registrar(cliente, token="token:" + EMAIL[FORA_DO_PILOTO])
    assert r.status_code == 200 and r.get_json()["coleta"] is True and r.get_json()["chave"]
    # o desligado e a supervisora seguem fora, mesmo que instalem: só o técnico de campo ativo
    assert _registrar(cliente, token="token:" + EMAIL[DESLIGADO]).get_json() == {"coleta": False}
    # o administrador para a coleta dele: vale mesmo com o app
    _aba(banco, LIVRO_PILOTO, ABA_PILOTO, PILOTO + [_decisao(FORA_DO_PILOTO, "não", "2026-11-17T12:00:00Z")])
    visao.limpar()
    S.do_app(app).esquecer_piloto()
    assert _registrar(cliente, token="token:" + EMAIL[FORA_DO_PILOTO]).get_json() == {"coleta": False}

# ── quem é: só o e-mail exato da ficha ───────────────────────────────────────────────────────────────────────────────
def _com_a_5a_ficha(banco, ficha):
    """O cadastro com a 5ª ficha, que entra no piloto como técnica de campo ativa (só a identidade decide)."""
    _aba(banco, "cadastro_nexus", "pessoas", _pessoas(extra=[ficha]))
    _aba(banco, LIVRO_PILOTO, ABA_PILOTO, PILOTO + [_decisao(HOMONIMO, "sim")])
    visao.limpar()


@pytest.mark.parametrize("email_da_ficha", ["outro.endereco@gridco.com.br", None], ids=["outro_email", "sem_email"])
def test_o_registro_nao_acha_a_pessoa_pelo_nome_tirado_do_email(app, cliente, banco, ms, email_da_ficha):
    """O login do Fracttal (`pessoa_do_login`) aceita o nome de UMA pessoa quando o e-mail não está no cadastro, e o
    nome sai do próprio e-mail (fulana.souza@ -> "fulana souza"). No registro do aparelho isso deixaria outra conta da
    Grid, de nome igual ao de um técnico do piloto, mandar posições no lugar dele (decisão do controlador, 08/11/2026):
    aqui a pessoa é só a ficha com o e-mail exato."""
    _com_a_5a_ficha(banco, _ficha(HOMONIMO, "Técnico Homônimo", email_da_ficha))
    email = "tecnico.homonimo@gridco.com.br"
    with app.app_context():
        assert visao.pessoa_do_login(email) == HOMONIMO                    # o caminho do nome a acharia
    r = _registrar(cliente, token="token:" + email)
    assert r.status_code == 200 and r.get_json() == {"coleta": False}
    assert S.do_app(app).chaveiro.eventos_novos() == []


def test_o_email_exato_da_ficha_registra_sem_diferenca_de_maiuscula_nem_espaco(app, cliente, banco, ms):
    _com_a_5a_ficha(banco, _ficha(HOMONIMO, "Técnico Cinco Teste", "  Tecnico.Cinco@GridCo.com.br "))
    r = _registrar(cliente, token="token:tecnico.cinco@gridco.com.br")
    assert r.status_code == 200 and r.get_json()["coleta"] is True
    ev = [dict(zip(CAB_APARELHOS, x)) for x in S.do_app(app).chaveiro.eventos_novos()]
    assert [e["pessoa_id"] for e in ev] == [HOMONIMO]


def test_duas_fichas_com_o_mesmo_email_nao_registram(app, cliente, banco, ms):
    _com_a_5a_ficha(banco, _ficha(HOMONIMO, "Outra Pessoa Teste", EMAIL[TECNICO]))
    r = _registrar(cliente)
    assert r.status_code == 200 and r.get_json() == {"coleta": False}
    assert S.do_app(app).chaveiro.eventos_novos() == []


def test_a_ficha_excluida_nao_conta_nem_como_pessoa_nem_como_repetida(app, cliente, banco, ms):
    """A ficha excluída do cadastro (a repetida que o administrador tirou) não é pessoa, como no `pessoa_do_login`:
    não registra e não deixa o técnico de verdade, de mesmo e-mail, sem chave."""
    _com_a_5a_ficha(banco, _ficha(HOMONIMO, "Técnico Repetido Teste", EMAIL[TECNICO], excluido="sim"))
    assert _registrar(cliente).get_json()["coleta"] is True
    ev = [dict(zip(CAB_APARELHOS, x)) for x in S.do_app(app).chaveiro.eventos_novos()]
    assert [e["pessoa_id"] for e in ev] == [TECNICO]
    _com_a_5a_ficha(banco, _ficha(HOMONIMO, "Técnico Excluído Teste", "tecnico.excluido@gridco.com.br",
                                  excluido="sim"))
    assert _registrar(cliente, token="token:tecnico.excluido@gridco.com.br").get_json() == {"coleta": False}


def test_a_pessoa_pelo_email_exato_e_uma_so():
    fichas = [(1, "a@gridco.com.br"), (2, " B@GridCo.com.br "), (3, ""), (4, None)]
    assert S.pessoa_pelo_email("a@gridco.com.br", fichas) == 1
    assert S.pessoa_pelo_email(" A@GRIDCO.COM.BR ", fichas) == 1
    assert S.pessoa_pelo_email("b@gridco.com.br", fichas) == 2
    assert S.pessoa_pelo_email("c@gridco.com.br", fichas) is None
    assert S.pessoa_pelo_email("", fichas) is None and S.pessoa_pelo_email(None, fichas) is None
    assert S.pessoa_pelo_email("a@gridco.com.br", fichas + [(5, "a@gridco.com.br")]) is None   # duas: ninguém
    assert S.pessoa_pelo_email("a@gridco.com.br", fichas + [(1, "a@gridco.com.br")]) == 1      # a mesma, duas vezes


def test_token_invalido_e_401_e_microsoft_fora_e_503(cliente, banco, ms):
    assert _registrar(cliente, token="token-forjado").status_code == 401
    sem = cliente.post(URL_APARELHO, json={"aparelho": "aparelho-1", "app": "NexusField/1.2.0"},
                       headers={"Origin": ORIGEM_APP})
    assert sem.status_code == 401 and sem.headers["Access-Control-Allow-Origin"] == ORIGEM_APP
    ms.fora = True
    r = _registrar(cliente)
    assert r.status_code == 503 and "erro" in r.get_json()                  # 503, nunca 401: a casca não apaga a chave
    assert r.headers["Access-Control-Allow-Origin"] == ORIGEM_APP


def test_microsoft_fora_tem_teto_de_1_min(cliente, banco, ms, relogio):
    """Sem a cópia das chaves e com a Microsoft fora, cada registro esperaria 10 s pela Microsoft: depois de uma falha,
    o próximo minuto responde 503 na hora, sem ir a ela."""
    ms.fora = True
    assert _registrar(cliente).status_code == 503 and len(ms.chamadas) == 1
    assert _registrar(cliente).status_code == 503 and len(ms.chamadas) == 1
    relogio.andar(seconds=59)
    assert _registrar(cliente).status_code == 503 and len(ms.chamadas) == 1
    relogio.andar(seconds=2)                                               # 61 s depois da falha: tenta de novo
    assert _registrar(cliente).status_code == 503 and len(ms.chamadas) == 2
    ms.fora = False
    relogio.andar(seconds=61)
    assert _registrar(cliente).status_code == 200 and len(ms.chamadas) == 3


def _token_de_verdade(relogio, kid=None):
    """O ID token do técnico do piloto assinado com a chave da "Microsoft" do `test_equipe_token` (o conferidor de
    verdade confere a assinatura); com `kid`, o forjado de quem não tem credencial nenhuma: um kid que ela não publica."""
    assert (TT.DIRETORIO, TT.CLIENTE) == (DIRETORIO, CLIENTE)
    return TT._token(cab={"kid": kid} if kid else None, em=relogio.agora.timestamp(),
                     preferred_username=EMAIL[TECNICO])


def test_o_kid_desconhecido_com_a_releitura_em_curso_nao_vira_teto_para_quem_vale(app, cliente, banco, relogio,
                                                                                  monkeypatch):
    """A revisão de 08/11/2026: o `token_ms` marca a releitura do kid desconhecido como "sem resposta" ANTES de ir à
    Microsoft, e o token que chega nesse meio recebe `MicrosoftForaDoAr`. Se isso ligasse o teto, dois tokens forjados
    juntos, sem credencial nenhuma, dariam 1 min de 503 a todo registro, a cada 5 min. Com o conferidor de verdade."""
    idas, em_curso, soltar = [], threading.Event(), threading.Event()

    def pedir(url):
        idas.append(url)
        if len(idas) > 1:                       # a releitura do kid forjado fica presa até o teste soltar
            em_curso.set()
            soltar.wait(10)
        return TT._Resposta(200, TT.JWKS)
    monkeypatch.setattr(T, "_pedir_jwks", pedir)
    assert _registrar(cliente, token=_token_de_verdade(relogio)).get_json()["coleta"] is True   # a cópia de 24 h
    relogio.andar(minutes=6)                    # a cópia já não é "recém-chegada": o kid desconhecido relê
    forjado = _token_de_verdade(relogio, kid="kid-forjado")
    outro = {}
    t = threading.Thread(target=lambda: outro.update(r=_registrar(app.test_client(), token=forjado)))
    t.start()
    try:
        assert em_curso.wait(10)
        assert _registrar(cliente, token=forjado).status_code == 503       # a releitura em curso: 503 só para ele
        r = _registrar(cliente, token=_token_de_verdade(relogio))          # o kid da cópia nunca precisa da Microsoft
        assert r.status_code == 200 and r.get_json()["coleta"] is True
    finally:
        soltar.set()
        t.join(10)
    assert outro["r"].status_code == 401 and len(idas) == 2               # a releitura respondeu: o kid é forjado


def test_a_releitura_em_curso_nao_liga_o_teto_nem_com_a_copia_a_ponto_de_vencer(app, cliente, banco, relogio,
                                                                                monkeypatch):
    """O 503 da releitura em curso não foi download nenhum: se ligasse o teto, a cópia que vence no minuto seguinte
    deixaria quem vale sem registro, com a Microsoft no ar."""
    idas = []
    monkeypatch.setattr(T, "_pedir_jwks", lambda url: idas.append(url) or TT._Resposta(200, TT.JWKS))
    assert _registrar(cliente, token=_token_de_verdade(relogio)).status_code == 200 and len(idas) == 1
    relogio.andar(hours=24, seconds=-30)
    T._RELEITURA[DIRETORIO] = (relogio.agora.timestamp(), False)   # a de outro pedido: o token_ms marca antes de ir
    assert _registrar(cliente, token=_token_de_verdade(relogio, kid="kid-forjado")).status_code == 503
    assert len(idas) == 1
    relogio.andar(seconds=31)                                         # a cópia de 24 h venceu
    assert _registrar(cliente, token=_token_de_verdade(relogio)).status_code == 200 and len(idas) == 2


def test_a_falha_de_verdade_da_microsoft_liga_o_teto_mas_a_copia_fresca_nunca_espera(app, cliente, banco, relogio,
                                                                                   monkeypatch):
    idas, fora = [], {"sim": False}

    def pedir(url):
        idas.append(url)
        if fora["sim"]:
            raise requests.ConnectionError("Microsoft fora (teste)")
        return TT._Resposta(200, TT.JWKS)
    monkeypatch.setattr(T, "_pedir_jwks", pedir)
    assert _registrar(cliente, token=_token_de_verdade(relogio)).status_code == 200 and len(idas) == 1
    fora["sim"] = True
    relogio.andar(minutes=6)
    # o forjado relê, e a Microsoft não responde de verdade: 503 para ele...
    assert _registrar(cliente, token=_token_de_verdade(relogio, kid="kid-forjado")).status_code == 503
    assert len(idas) == 2
    # ...mas o kid da cópia fresca registra, sem ir a ela
    assert _registrar(cliente, token=_token_de_verdade(relogio)).status_code == 200 and len(idas) == 2
    # passaram as 24 h da cópia, com a Microsoft fora: a 1ª tentativa espera por ela (10 s no servidor) e liga o teto...
    relogio.andar(hours=24)
    assert _registrar(cliente, token=_token_de_verdade(relogio)).status_code == 503 and len(idas) == 3
    # ...e o minuto seguinte responde 503 sem ir a ela
    assert _registrar(cliente, token=_token_de_verdade(relogio)).status_code == 503 and len(idas) == 3
    relogio.andar(seconds=61)
    assert _registrar(cliente, token=_token_de_verdade(relogio)).status_code == 503 and len(idas) == 4
    fora["sim"] = False
    relogio.andar(seconds=61)
    assert _registrar(cliente, token=_token_de_verdade(relogio)).status_code == 200 and len(idas) == 5


def test_id_da_configuracao_que_nao_e_guid_e_503_e_nao_vai_a_microsoft(app, cliente, banco):
    """Com o conferidor de verdade: o GUID errado na configuração é erro do servidor (503, com o nome da chave), não
    token ruim (401 apagaria a chave da casca). O `_pedir_jwks` do fixture quebra o teste se for à Microsoft."""
    for nome in ("NEXUS_EQUIPE_MS_CLIENT_ID", "NEXUS_EQUIPE_MS_TENANT_ID"):
        app.config.update(NEXUS_EQUIPE_MS_CLIENT_ID=CLIENTE, NEXUS_EQUIPE_MS_TENANT_ID=DIRETORIO)
        app.config[nome] = "gridco.com.br"
        r = _registrar(cliente, token="a.b.c")
        assert r.status_code == 503 and nome in r.get_json()["erro"], nome
        assert "gridco.com.br" not in r.get_json()["erro"]                  # o valor colado não volta na resposta


@pytest.mark.parametrize("falta", ["NEXUS_CHAVE_CADASTRO", "NEXUS_EQUIPE_MS_CLIENT_ID", "NEXUS_EQUIPE_MS_TENANT_ID"])
def test_sem_configuracao_as_tres_rotas_respondem_503_com_o_que_falta(app, cliente, banco, ms, falta):
    chave = _chave(cliente)
    app.extensions.pop("nexus_equipe")
    app.config[falta] = ""
    respostas = [_registrar(cliente), _posicoes(cliente, chave, [_ponto()]), _revogar(cliente, chave)]
    for r in respostas:
        assert r.status_code == 503 and falta in r.get_json()["erro"], (falta, r.request.path)
    assert respostas[0].headers["Access-Control-Allow-Origin"] == ORIGEM_APP


@pytest.mark.parametrize("corpo", [
    "isto não é JSON", "[1, 2]", "[" * 30000,                               # o JSON fundo demais não vira 500
    {"app": "NexusField/1.2.0"}, {"aparelho": "", "app": "NexusField/1.2.0"},
    {"aparelho": "a" * 65, "app": "NexusField/1.2.0"}, {"aparelho": "aparelho 1", "app": "NexusField/1.2.0"},
    {"aparelho": 123, "app": "NexusField/1.2.0"}, {"aparelho": "aparelho-1", "app": "N" * 41},
    {"aparelho": "aparelho-1", "app": "=HYPERLINK(\"x\")"}, {"aparelho": "aparelho-1", "app": "NexusField\n1.2"},
    {"aparelho": "aparelho-1", "app": 12}])
def test_corpo_ruim_no_registro_e_400(cliente, banco, ms, corpo):
    h = {"Authorization": "Bearer token:" + EMAIL[TECNICO], "Origin": ORIGEM_APP}
    if isinstance(corpo, str):
        r = cliente.post(URL_APARELHO, data=corpo, content_type="application/json", headers=h)
    else:
        r = cliente.post(URL_APARELHO, json=corpo, headers=h)
    assert r.status_code == 400 and "erro" in r.get_json()
    assert r.headers["Access-Control-Allow-Origin"] == ORIGEM_APP
    assert ms.chamadas == []                                               # nem chegou a conferir o token


# ── as posições ──────────────────────────────────────────────────────────────────────────────────────────────────────
def test_posicoes_com_a_chave_gravam_e_respondem_aceitos(app, cliente, banco, ms, tmp_path):
    chave = _chave(cliente)
    fora_da_janela = _ponto(7 * 60)                                        # 05:00 em Brasília
    velho = _ponto(7 * 24 * 60 + 10)                                       # mais de 7 dias
    r = _posicoes(cliente, chave, [_ponto(10), _ponto(5, mov=True), fora_da_janela, velho])
    assert r.status_code == 200 and r.get_json() == {"aceitos": 2, "coleta": True}
    assert "no-store" in r.headers["Cache-Control"]
    srv = S.do_app(app)
    dia = srv.diario.do_dia(date(2026, 11, 8))
    assert [p["instante"] for p in dia] == ["2026-11-08T14:50:00Z", "2026-11-08T14:55:00Z"]
    # no disco, nada da coordenada em claro
    texto = "".join(a.read_text(encoding="utf-8") for a in (tmp_path / "dados" / "equipe").glob("*.jsonl"))
    assert texto and str(LAT) not in texto and str(LON) not in texto
    e = srv.estado_de(TECNICO)
    assert e["ultimo"]["instante"] == "2026-11-08T14:55:00Z" and e["ultimo"]["mov"] is True
    assert e["permissao"] == "ok" and e["desde"] == AGORA
    # o lote repetido (a casca reenvia sem sinal) não duplica o diário
    assert _posicoes(cliente, chave, [_ponto(10), _ponto(5, mov=True)]).get_json() == {"aceitos": 2, "coleta": True}
    assert len(srv.diario.do_dia(date(2026, 11, 8))) == 2


def test_chave_revogada_ou_desconhecida_e_401(cliente, banco, ms):
    assert _posicoes(cliente, "x" * 43, [_ponto()]).status_code == 401
    sem = cliente.post(URL_POSICOES, json={"aparelho": "aparelho-1", "fuso": -180, "pontos": []})
    assert sem.status_code == 401
    velha = _chave(cliente)
    nova = _chave(cliente)                                                 # o mesmo par pede de novo: a velha cai
    assert _posicoes(cliente, velha, [_ponto()]).status_code == 401
    assert _posicoes(cliente, nova, [_ponto()]).status_code == 200
    assert _revogar(cliente, nova).status_code == 204
    r = _posicoes(cliente, nova, [_ponto()])
    assert r.status_code == 401 and "erro" in r.get_json()


def test_chave_de_outro_aparelho_e_401(cliente, banco, ms):
    chave = _chave(cliente, aparelho="aparelho-1")
    assert _posicoes(cliente, chave, [_ponto()], aparelho="aparelho-2").status_code == 401
    assert _posicoes(cliente, chave, [_ponto()], aparelho="aparelho-1").status_code == 200


def test_tecnico_que_saiu_do_piloto_recebe_coleta_false(app, cliente, banco, ms, relogio):
    chave = _chave(cliente)
    assert _posicoes(cliente, chave, [_ponto(1)]).get_json() == {"aceitos": 1, "coleta": True}
    # o administrador tira o técnico do piloto (a decisão nova, mais recente, no livro)
    _aba(banco, LIVRO_PILOTO, ABA_PILOTO, PILOTO + [_decisao(TECNICO, "não", "2026-11-08T15:00:00Z")])
    relogio.andar(seconds=30)                                              # a cópia do piloto vale 1 min
    assert _posicoes(cliente, chave, []).get_json() == {"aceitos": 0, "coleta": True}
    relogio.andar(seconds=31)
    r = _posicoes(cliente, chave, [_ponto(0)])
    assert r.status_code == 200 and r.get_json() == {"aceitos": 0, "coleta": False}
    assert len(S.do_app(app).diario.do_dia(date(2026, 11, 8))) == 1        # o ponto de quem saiu não entra
    # e quem não é mais técnico de campo ativo (desligado no cadastro) também para, na cópia de 5 min
    _aba(banco, LIVRO_PILOTO, ABA_PILOTO, PILOTO)
    relogio.andar(seconds=61)
    assert _posicoes(cliente, chave, [_ponto(0)]).get_json()["coleta"] is True
    _aba(banco, "cadastro_nexus", "pessoas", _pessoas(desligar={TECNICO}))
    visao.limpar()
    relogio.andar(minutes=5)
    assert _posicoes(cliente, chave, [_ponto(0)]).get_json() == {"aceitos": 0, "coleta": False}


def test_lote_grande_ou_corpo_acima_de_64_kb_e_413(cliente, banco, ms):
    chave = _chave(cliente)
    r = _posicoes(cliente, chave, [_ponto(i) for i in range(MAX_PONTOS)])
    assert r.status_code == 200 and r.get_json() == {"aceitos": MAX_PONTOS, "coleta": True}
    assert _posicoes(cliente, chave, [_ponto(i) for i in range(MAX_PONTOS + 1)]).status_code == 413
    lixo = "x" * (64 * 1024)
    assert _posicoes(cliente, chave, [], lixo=lixo).status_code == 413
    r = cliente.post(URL_APARELHO, json={"aparelho": "aparelho-1", "app": "NexusField/1.2.0", "lixo": lixo},
                     headers={"Authorization": "Bearer token:" + EMAIL[TECNICO], "Origin": ORIGEM_APP})
    assert r.status_code == 413 and r.headers["Access-Control-Allow-Origin"] == ORIGEM_APP
    r = cliente.post(URL_REVOGAR, json={"aparelho": "aparelho-1", "lixo": lixo},
                     headers={"Authorization": f"Bearer {chave}"})
    assert r.status_code == 413
    assert _posicoes(cliente, chave, [_ponto()]).status_code == 200        # a chave segue valendo


@pytest.mark.parametrize("corpo", ["não é JSON", "[]", "[" * 30000, {"fuso": -180, "pontos": []},
                                   {"aparelho": 7, "fuso": -180, "pontos": []},
                                   {"aparelho": "aparelho-1", "fuso": -180, "pontos": {"t": 1}},
                                   {"aparelho": "aparelho-1", "pontos": [_ponto()]},              # sem o fuso
                                   {"aparelho": "aparelho-1", "fuso": "Brasília", "pontos": [_ponto()]},
                                   {"aparelho": "aparelho-1", "fuso": 15 * 60, "pontos": [_ponto()]},
                                   # o inteiro que não cabe num float (OverflowError): 400, nunca 503 com ERROR no log
                                   {"aparelho": "aparelho-1", "fuso": 10 ** 400, "pontos": [_ponto()]}])
def test_corpo_ruim_nas_posicoes_e_400(cliente, banco, ms, corpo):
    chave = _chave(cliente)
    h = {"Authorization": f"Bearer {chave}"}
    if isinstance(corpo, str):
        r = cliente.post(URL_POSICOES, data=corpo, content_type="application/json", headers=h)
    else:
        r = cliente.post(URL_POSICOES, json=corpo, headers=h)
    assert r.status_code == 400 and "erro" in r.get_json()


def test_o_inteiro_gigante_num_ponto_so_tira_o_ponto(cliente, banco, ms, caplog):
    """`float(10**400)` levanta OverflowError, que o `pontos._num` não pegava: o lote inteiro virava 503 com uma linha
    ERROR no log, sem autenticação nenhuma antes (revisão final de 08/11/2026)."""
    chave = _chave(cliente)
    with caplog.at_level(logging.WARNING):
        r = _posicoes(cliente, chave, [{**_ponto(2), "lat": 10 ** 400}, {**_ponto(1), "t": 10 ** 400}, _ponto(0)])
    assert r.status_code == 200 and r.get_json() == {"aceitos": 1, "coleta": True}
    assert not [x for x in caplog.records if x.levelno >= logging.ERROR]


def test_permissao_sem_fica_no_estado(app, cliente, banco, ms, relogio):
    chave = _chave(cliente)
    r = _posicoes(cliente, chave, [], permissao="sem")
    assert r.status_code == 200 and r.get_json() == {"aceitos": 0, "coleta": True}
    srv = S.do_app(app)
    est = srv.estado_de(TECNICO)
    assert {k: est[k] for k in ("ultimo", "permissao", "desde")} == {"ultimo": None, "permissao": "sem", "desde": AGORA}
    assert est["expediente"]["expediente"] is None              # a casca antiga: sem o expediente (17/12/2026)
    relogio.andar(minutes=30)                                              # a casca repete o aviso a cada 30 min
    _posicoes(cliente, chave, [], permissao="sem")
    assert srv.estado_de(TECNICO)["desde"] == AGORA                        # "sem permissão desde" a 1ª vez
    relogio.andar(minutes=10)
    _posicoes(cliente, chave, [_ponto(0)])                                 # a permissão voltou: chegam pontos
    e = srv.estado_de(TECNICO)
    assert e["permissao"] == "ok" and e["desde"] == AGORA + timedelta(minutes=40) and e["ultimo"] is not None
    # quem nunca mandou nada
    assert srv.estado_de(FORA_DO_PILOTO) == {"ultimo": None, "permissao": "ok", "desde": None, "expediente": None}


def test_o_ultimo_ponto_com_mais_de_7_dias_nao_e_usado(app, cliente, banco, ms):
    chave = _chave(cliente)
    _posicoes(cliente, chave, [_ponto(0)])
    srv = S.do_app(app)
    assert srv.estado_de(TECNICO, AGORA + timedelta(days=6))["ultimo"] is not None
    assert srv.estado_de(TECNICO, AGORA + timedelta(days=7, minutes=1))["ultimo"] is None


# ── a revogação ──────────────────────────────────────────────────────────────────────────────────────────────────────
def test_revogar_e_204_sempre(app, cliente, banco, ms):
    chave = _chave(cliente)
    # chave desconhecida, sem chave, chave de outro aparelho: 204, e nada muda (sem oráculo)
    for r in (_revogar(cliente, "x" * 43), _revogar(cliente, None), _revogar(cliente, chave, "aparelho-2")):
        assert r.status_code == 204 and r.get_data() == b""
    assert _posicoes(cliente, chave, [_ponto()]).status_code == 200
    srv = S.do_app(app)
    srv.chaveiro.eventos_novos()
    assert _revogar(cliente, chave).status_code == 204
    assert _posicoes(cliente, chave, [_ponto()]).status_code == 401
    assert _revogar(cliente, chave).status_code == 204                     # de novo: 204
    ev = [dict(zip(CAB_APARELHOS, x)) for x in srv.chaveiro.eventos_novos()]
    assert [(e["evento"], e["pessoa_id"], e["aparelho"]) for e in ev] == [("revogada", TECNICO, "aparelho-1")]


# ── as rotas públicas ────────────────────────────────────────────────────────────────────────────────────────────────
def test_as_rotas_publicas_nao_pedem_login_e_as_outras_sim(app, cliente, banco):
    nomes = {"torre_campo.equipe_aparelho": URL_APARELHO, "torre_campo.equipe_posicoes": URL_POSICOES,
             "torre_campo.equipe_revogar": URL_REVOGAR}
    assert set(nomes) <= ROTAS_PUBLICAS
    regras = {r.endpoint: r for r in app.url_map.iter_rules() if r.endpoint in nomes}
    assert {e: r.rule for e, r in regras.items()} == nomes
    assert all("GET" not in r.methods and "POST" in r.methods for r in regras.values())
    # sem sessão: responde a rota (sem token, 401; a revogação, 204), nunca o Entrar
    r = cliente.post(URL_APARELHO, json={"aparelho": "aparelho-1", "app": "NexusField/1.2.0"})
    assert r.status_code == 401
    r = cliente.post(URL_POSICOES, json={"aparelho": "aparelho-1", "fuso": -180, "pontos": []})
    assert r.status_code == 401
    assert cliente.post(URL_REVOGAR, json={"aparelho": "aparelho-1"}).status_code == 204
    # as outras telas do Campo seguem atrás do login
    r = cliente.get("/t/campo/atencao")
    assert r.status_code == 302 and "/entrar" in r.headers["Location"]
    r = cliente.post("/t/campo/responsaveis/usina/1/observacao")
    assert r.status_code == 302 and "/entrar" in r.headers["Location"]


# ── o reinício e o banco fora ────────────────────────────────────────────────────────────────────────────────────────
def test_o_reinicio_le_as_chaves_e_o_diario_do_disco(app, cliente, banco, ms):
    chave = _chave(cliente)
    assert _posicoes(cliente, chave, [_ponto(20), _ponto(3)]).get_json()["aceitos"] == 2
    _reiniciar(app)
    srv = S.do_app(app)
    assert srv.estado_de(TECNICO)["ultimo"]["instante"] == "2026-11-08T14:57:00Z"     # do diário, antes de chegar ponto
    assert _posicoes(cliente, chave, [_ponto(1)]).get_json() == {"aceitos": 1, "coleta": True}
    assert len(srv.diario.do_dia(date(2026, 11, 8))) == 3


def test_a_chave_emitida_e_a_revogada_sobrevivem_ao_reinicio_antes_da_gravacao(app, cliente, banco, ms, relogio,
                                                                              tmp_path):
    """A gravação em lote é a cada 5 min e todo push reinicia o servidor (revisão final de 08/11/2026): a chave emitida
    há menos de 5 min sumia no reinício (o celular recebia 401 e parava até a próxima abertura) e a revogação se perdia
    (a chave velha, que o livro conhece, voltava a valer). O jornal cifrado em disco leva as duas ao próximo boot."""
    velha = _chave(cliente)
    _gravar(app, relogio)                                   # a emitida da velha já está no livro do banco
    assert len(banco.linhas(LIVRO_APARELHOS, ABA_APARELHOS)) == 1
    nova = _chave(cliente)                                  # o mesmo par pede de novo: a velha cai, só na memória
    _reiniciar(app)
    assert _posicoes(cliente, nova, [_ponto(1)]).get_json() == {"aceitos": 1, "coleta": True}
    assert _posicoes(cliente, velha, [_ponto(0)]).status_code == 401
    # o Sair também: a revogação que ainda não foi ao banco não deixa a chave voltar a valer
    assert _revogar(cliente, nova).status_code == 204
    _reiniciar(app)
    assert _posicoes(cliente, nova, [_ponto(0)]).status_code == 401
    # no disco, nada em claro: nem o hash da chave nem o aparelho
    jornal = (tmp_path / "dados" / "equipe" / "fila_aparelhos.jsonl").read_text(encoding="utf-8")
    assert jornal and hashlib.sha256(nova.encode()).hexdigest() not in jornal and "aparelho-1" not in jornal
    # a gravação leva tudo, uma vez cada (o id não repete), e apara o jornal: o boot seguinte não tem o que publicar
    _gravar(app, relogio)
    ev = banco.linhas(LIVRO_APARELHOS, ABA_APARELHOS)
    assert sorted(e["evento"] for e in ev) == ["emitida", "emitida", "revogada", "revogada"]
    assert len({e["evento_id"] for e in ev}) == 4
    _reiniciar(app)
    assert S.do_app(app).chaveiro.eventos_novos() == []


def test_banco_fora_no_reinicio_nao_e_chave_invalida(app, cliente, banco, ms, relogio):
    """Sem ler o livro das chaves, o Nexus não sabe se a chave vale: 503 (a casca guarda a fila e a chave), nunca o 401
    que a faria apagar a chave e parar até a próxima abertura. O livro é relido no máximo uma vez por minuto."""
    chave = _chave(cliente)
    _reiniciar(app)
    app.extensions["nexus_dados_sessao"] = SessaoFora()
    assert _posicoes(cliente, chave, [_ponto()]).status_code == 503
    assert _registrar(cliente).status_code == 503                         # nem chave nova antes de ler as velhas
    app.extensions["nexus_dados_sessao"] = banco
    assert _posicoes(cliente, chave, [_ponto()]).status_code == 503        # o teto: só tenta de novo depois de 1 min
    relogio.andar(seconds=61)
    assert _posicoes(cliente, chave, [_ponto()]).get_json() == {"aceitos": 1, "coleta": True}


def test_a_listagem_que_omite_o_livro_das_chaves_nao_e_livro_vazio(app, cliente, banco, ms, relogio):
    """A listagem do banco omite um livro por um instante (achado 6 da revisão de 05/11/2026): lida como livro vazio,
    toda chave daria 401. O `sheet_count` do /api/workbooks pega a falta."""
    chave = _chave(cliente)
    _gravar(app, relogio)                                   # o livro existe no banco (e o jornal foi aparado)
    _reiniciar(app)
    banco.omitir.add(LIVRO_APARELHOS)
    assert _posicoes(cliente, chave, [_ponto()]).status_code == 503
    banco.omitir.clear()
    relogio.andar(seconds=61)
    assert _posicoes(cliente, chave, [_ponto()]).status_code == 200


def test_piloto_que_nao_se_le_sem_copia_e_503_e_a_copia_boa_vale_com_ela(app, cliente, banco, ms, relogio):
    """Sem nenhuma leitura boa do piloto o Nexus não sabe quem está nele: 503 (a casca tenta de novo), e não o coleta
    false, que a faria parar até a próxima abertura do App (revisão final de 08/11/2026: depois de um reinício com o
    banco piscando, todo registro do minuto seguinte saía coleta false)."""
    banco.omitir.add(LIVRO_PILOTO)
    r = _registrar(cliente)
    assert r.status_code == 503 and "piloto" in r.get_json()["erro"]
    assert r.headers["Access-Control-Allow-Origin"] == ORIGEM_APP
    banco.omitir.clear()
    relogio.andar(seconds=61)
    chave = _chave(cliente)
    # com a cópia boa, a falha seguinte não tira ninguém do piloto (o banco fora não é "fora do piloto")
    banco.omitir.add(LIVRO_PILOTO)
    relogio.andar(seconds=61)
    assert _posicoes(cliente, chave, [_ponto(0)]).get_json() == {"aceitos": 1, "coleta": True}


def test_o_cadastro_que_volta_sem_tecnico_nenhum_e_falha_e_nao_a_equipe_que_sumiu(app, cliente, banco, ms, relogio):
    chave = _chave(cliente)
    banco.omitir.add("cadastro_nexus")                 # a listagem omite o cadastro: todas as abas dele leem vazio
    visao.limpar()
    relogio.andar(minutes=5, seconds=1)
    assert _posicoes(cliente, chave, [_ponto(0)]).get_json() == {"aceitos": 1, "coleta": True}


def test_o_cadastro_sem_nenhuma_leitura_boa_e_503_e_nao_coleta_false(app, cliente, banco, ms, relogio):
    """Depois de um reinício, sem nenhuma leitura boa do cadastro, o Nexus não sabe quem é técnico de campo nem quem é
    a pessoa do e-mail: 503, e não o coleta false que pararia o celular até a próxima abertura (revisão final de
    08/11/2026). A listagem que omite o cadastro é falha, não "ninguém"."""
    chave = _chave(cliente)
    _reiniciar(app)
    banco.omitir.add("cadastro_nexus")
    visao.limpar()
    r = _posicoes(cliente, chave, [_ponto(0)])
    assert r.status_code == 503 and "erro" in r.get_json()
    r = _registrar(cliente)                                 # a pessoa do e-mail também não se acha sem o cadastro
    assert r.status_code == 503 and "cadastro" in r.get_json()["erro"]
    banco.omitir.clear()
    visao.limpar()
    relogio.andar(seconds=61)
    assert _posicoes(cliente, chave, [_ponto(0)]).get_json() == {"aceitos": 1, "coleta": True}
    assert _registrar(cliente).get_json()["coleta"] is True


def test_as_rotas_respondem_503_onde_o_gravador_nao_liga(app, cliente, banco, ms):
    """Quem recebe tem de ser quem grava (revisão final de 08/11/2026): na máquina sem NEXUS_EQUIPE_GRAVA=1 a chave
    emitida e os pontos ficariam só na memória e no disco dela e nunca chegariam ao banco. Nos testes (TESTING) o
    gravador nunca liga e as rotas valem."""
    chave = _chave(cliente)
    app.config.update(TESTING=False, NEXUS_PRE_CARGA="0")
    try:
        respostas = [_registrar(cliente), _posicoes(cliente, chave, [_ponto()]), _revogar(cliente, chave)]
        for r in respostas:
            assert r.status_code == 503 and "não grava nesta máquina" in r.get_json()["erro"], r.request.path
        assert respostas[0].headers["Access-Control-Allow-Origin"] == ORIGEM_APP
        app.config["NEXUS_EQUIPE_GRAVA"] = "1"
        assert _posicoes(cliente, chave, [_ponto()]).get_json() == {"aceitos": 1, "coleta": True}
    finally:
        app.config["TESTING"] = True


def test_as_variaveis_do_mapa_vao_do_env_ao_app_config(tmp_path):
    """O .env só chega ao app.config pelas OPCIONAIS (revisão final de 08/11/2026: sem elas os dois IDs do Entra só
    valiam pela tela Base → Chaves, e o NEXUS_EQUIPE_GRAVA=1 do .env nunca ligava o gravador nem abria as rotas)."""
    from conftest import SENHA_TESTE
    from nexus import create_app
    from nexus.campo.equipe import gravador as G
    a = create_app({"NEXUS_SECRET_KEY": "chave-de-teste", "NEXUS_SENHA_ADMIN": SENHA_TESTE,
                    "NEXUS_DADOS": str(tmp_path / "dados"), "NEXUS_EQUIPE_MS_CLIENT_ID": CLIENTE,
                    "NEXUS_EQUIPE_MS_TENANT_ID": DIRETORIO, "NEXUS_EQUIPE_GRAVA": "1"})
    assert (a.config["NEXUS_EQUIPE_MS_CLIENT_ID"], a.config["NEXUS_EQUIPE_MS_TENANT_ID"]) == (CLIENTE, DIRETORIO)
    # o gravador (ligado pelo `campo.instalar` do servidor, nunca pelo create_app) e as rotas veem o "1" do .env
    assert a.config["NEXUS_EQUIPE_GRAVA"] == "1" and G.ativo(a.config)


def test_o_log_nao_leva_token_chave_email_nem_coordenada(app, cliente, banco, ms, relogio, caplog):
    caplog.set_level(logging.DEBUG)
    chave = _chave(cliente)
    _posicoes(cliente, chave, [_ponto(1)])
    _registrar(cliente, token="token-forjado")
    ms.fora = True
    _registrar(cliente)
    _reiniciar(app)
    app.extensions["nexus_dados_sessao"] = SessaoFora()
    _posicoes(cliente, chave, [_ponto(0)])
    texto = caplog.text
    assert texto                                                           # as falhas foram ao log...
    for segredo in (chave, "token-forjado", EMAIL[TECNICO], str(LAT), str(LON)):
        assert segredo not in texto, segredo                               # ...sem nada disto
