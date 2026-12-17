"""A versão 6 do termo do Nexus Field no Mapa de equipe (17/12/2026).

O jurídico reprovou o termo da versão 5 e mandou a 6 (o pedido #978 do Jurídico na Intranet; o parecer não vem para o
repositório, que é público: aqui só o comportamento). O Levi passou a mudança pela sessão Nexus Field:
- a coleta vale do Iniciar expediente ao Encerrar expediente (as 22h só de trava), e fora do expediente o mapa não
  mostra posição, só "Fora do expediente";
- o contrato da casca 1.3.0: o `expediente` em todo lote e o `termoEm` nos ajustes, com o corpo antigo ainda valendo;
- a ciência do termo guardada também no Nexus (o livro `nexus_equipe_ciencias`);
- as guardas de 6 meses (a régua no código, a poda desligada: a carta à T.I. espera o jurídico).
Quem vê o quê por setor tem a prova em `test_equipe_tela.py`. Pessoas e aparelhos de mentira; nada vai à rede."""
import json
import logging
from datetime import datetime, timedelta, timezone

import pytest
from test_equipe_rotas import (AGORA, LAT, LON, TECNICO, URL_POSICOES, _chave, _ponto, _posicoes,  # noqa: F401
                               _reiniciar, banco, ms, relogio)

from nexus.campo import equipe as EQ
from nexus.campo.equipe import TERMO_ATUAL
from nexus.campo.equipe import celulares as CE
from nexus.campo.equipe import ciencias as CI
from nexus.campo.equipe import expediente as EX
from nexus.campo.equipe import pontos as PT
from nexus.campo.equipe import servico as S
from nexus.campo.equipe import situacao as SI

USINAS = {"7": (-16.612345, -49.187654, "GO")}
NA_USINA = (-16.605173, -49.187654)


def _ms(dt) -> int:
    return int(dt.timestamp() * 1000)


INICIO = _ms(AGORA - timedelta(hours=4))                               # 08:00 de Brasília
ABERTO = {"inicio": INICIO, "fim": None, "por": None}
PRONTO = {"termo": TERMO_ATUAL, "localizacao": "precisa", "tempoTodo": True, "bateriaSemRestricao": True,
          "notificacao": True}


# ── o contrato ───────────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_expediente_do_lote_conferido_contra_o_contrato():
    assert EX.ler(ABERTO) == ABERTO
    fim = _ms(AGORA)
    for por in ("tecnico", "trava", "sair"):
        assert EX.ler({"inicio": INICIO, "fim": fim, "por": por}) == {"inicio": INICIO, "fim": fim, "por": por}
    assert EX.ler({"inicio": float(INICIO), "fim": None, "por": None}) == ABERTO      # o JSON 1.0 também vale
    # o torto vale como se não tivesse vindo (o 400 apagaria o lote na casca)
    for torto in (None, "x", [], {}, {"inicio": INICIO, "fim": None},                  # falta a chave
                  {"inicio": INICIO, "fim": None, "por": "tecnico"},                    # o "por" só com o fim
                  {"inicio": INICIO, "fim": fim, "por": None},                          # o fim sem o "por"
                  {"inicio": INICIO, "fim": fim, "por": "outro"},
                  {"inicio": INICIO, "fim": INICIO - 1, "por": "tecnico"},              # o fim antes do início
                  {"inicio": True, "fim": None, "por": None}, {"inicio": "1", "fim": None, "por": None},
                  {"inicio": INICIO + 0.5, "fim": None, "por": None}, {"inicio": -1, "fim": None, "por": None},
                  {"inicio": float("nan"), "fim": None, "por": None}):
        assert EX.ler(torto) is None, torto


def test_o_lote_fora_de_ordem_nao_reabre_o_expediente_encerrado():
    fechado = {"inicio": INICIO, "fim": _ms(AGORA), "por": "tecnico"}
    assert EX.vence(None, ABERTO) and EX.vence(ABERTO, fechado) and not EX.vence(fechado, ABERTO)
    novo = {"inicio": INICIO + 1, "fim": None, "por": None}
    assert EX.vence(fechado, novo) and not EX.vence(novo, fechado)      # o início novo é outro expediente


def test_o_ponto_fora_do_expediente_cai():
    lote = {"fuso": -180, "pontos": [{"t": _ms(AGORA - timedelta(hours=m)), "lat": NA_USINA[0], "lon": NA_USINA[1],
                                      "prec": 8.0, "vel": 0.0, "mov": False} for m in (5, 3, 1)]}
    cofre = type("C", (), {"cifrar": lambda self, t, ctx: "x"})()
    assert len(PT.aceitar(TECNICO, lote, AGORA, cofre)) == 3                                  # a casca antiga
    assert len(PT.aceitar(TECNICO, lote, AGORA, cofre, expediente=ABERTO)) == 2               # o das 07:00 cai
    fechado = {"inicio": INICIO, "fim": _ms(AGORA - timedelta(hours=2)), "por": "tecnico"}
    assert len(PT.aceitar(TECNICO, lote, AGORA, cofre, expediente=fechado)) == 1              # só o das 09:00


# ── fora do expediente ───────────────────────────────────────────────────────────────────────────────────────────────
def test_quem_esta_fora_do_expediente():
    reg = lambda exp, fuso=-180: {"expediente": exp, "fuso": fuso}           # noqa: E731
    assert not EX.fora(reg(ABERTO), False, AGORA)
    assert EX.fora(reg({**ABERTO, "fim": _ms(AGORA), "por": "tecnico"}), True, AGORA)        # encerrou
    assert EX.fora(reg({**ABERTO, "inicio": _ms(AGORA - timedelta(days=1))}), True, AGORA)   # o de ontem, aberto
    assert EX.fora(reg(ABERTO), True, AGORA.replace(hour=1, minute=30) + timedelta(days=1))  # 22:30 de Brasília
    # Mato Grosso (UTC-4): às 22:30 de Brasília ainda são 21:30 lá
    mt = AGORA.replace(hour=1, minute=30) + timedelta(days=1)
    assert not EX.fora(reg({**ABERTO, "inicio": _ms(mt - timedelta(hours=2))}, -240), True, mt)
    # a casca antiga: dentro de quem mandou ponto hoje, até as 22h
    assert EX.fora(None, False, AGORA) and not EX.fora(None, True, AGORA)
    assert not EX.fora(reg(None), True, AGORA)


def test_fora_do_expediente_o_mapa_nao_mostra_nada():
    u = {"instante": (AGORA - timedelta(minutes=2)).strftime("%Y-%m-%dT%H:%M:%SZ"), "lat": NA_USINA[0],
         "lon": NA_USINA[1], "mov": False}
    est = lambda exp, **kw: {"ultimo": u, "permissao": "ok", "desde": None,                 # noqa: E731
                             "expediente": {"expediente": exp, "fuso": -180}, **kw}
    s = SI.situacao(est(ABERTO), USINAS, AGORA)
    assert (s["chave"], s["no_mapa"], s["rota"]) == ("na_usina", True, True)
    s = SI.situacao(est({**ABERTO, "fim": _ms(AGORA - timedelta(minutes=1)), "por": "tecnico"}), USINAS, AGORA)
    assert (s["chave"], s["rotulo"], s["tom"]) == ("fora_expediente", "Fora do expediente", "neutro")
    assert (s["no_mapa"], s["rota"], s["ultima"], s["usina_perto"], s["idade_min"]) == (False, False, None, None, None)
    # o sem permissão com o expediente aberto segue sem permissão; com ele encerrado, fora
    assert SI.situacao(est(ABERTO, permissao="sem"), USINAS, AGORA)["chave"] == "sem_permissao"
    fechado = {**ABERTO, "fim": _ms(AGORA), "por": "sair"}
    assert SI.situacao(est(fechado, permissao="sem"), USINAS, AGORA)["chave"] == "fora_expediente"


# ── pelas rotas ──────────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_corpo_novo_e_o_antigo_valem_e_o_torto_nunca_e_400(app, cliente, banco, ms, relogio):
    chave = _chave(cliente)
    srv = S.do_app(app)
    r = _posicoes(cliente, chave, [_ponto(0), _ponto(5 * 60)], expediente=ABERTO, ajustes=PRONTO)
    assert r.status_code == 200 and r.get_json() == {"aceitos": 1, "coleta": True}        # o das 07:00 caiu
    assert srv.estado_de(TECNICO)["expediente"] == {"expediente": ABERTO, "fuso": -180, "nova": True}
    for torto in ({"inicio": "x"}, "aberto", 3, None):
        r = _posicoes(cliente, chave, [_ponto(1)], expediente=torto)
        assert r.status_code == 200 and r.get_json()["aceitos"] == 1, torto                 # vale a regra antiga
    assert srv.estado_de(TECNICO)["expediente"]["expediente"] == ABERTO                     # e não apaga o que se sabia
    # o lote de encerramento: sem pontos, com o fuso; o técnico sai do mapa
    fechado = {**ABERTO, "fim": _ms(AGORA), "por": "tecnico"}
    r = _posicoes(cliente, chave, [], expediente=fechado)
    assert r.status_code == 200 and r.get_json() == {"aceitos": 0, "coleta": True}
    est = srv.estado_de(TECNICO)
    assert est["expediente"]["expediente"] == fechado
    assert SI.situacao(est, USINAS, AGORA)["chave"] == "fora_expediente"
    # o lote atrasado, ainda aberto, não reabre
    _posicoes(cliente, chave, [], expediente=ABERTO)
    assert srv.estado_de(TECNICO)["expediente"]["expediente"] == fechado


# ── os corpos de exemplo da casca 1.3.0 ───────────────────────────────────────────────────────────────────────────────
# Gerados pelo código da casca e mandados pela sessão Nexus Field (17/12/2026); aparelho, chave e coordenadas falsos, o
# termo ainda "5". Os instantes são os de lá (14 a 16/12/2026), trazidos para perto do AGORA dos testes por `_trazer`.
def _p(t):
    return {"t": t, "lat": -15.6, "lon": -56.1, "prec": 8, "vel": 0, "mov": False}


EXEMPLOS = {
    "lote-no-meio-do-expediente": {
        "expediente": {"inicio": 1797246000000, "fim": None, "por": None}, "pontos": [_p(1797251400000)]},
    "encerramento-pelo-tecnico": {
        "expediente": {"inicio": 1797246000000, "fim": 1797278400000, "por": "tecnico"}, "pontos": [_p(1797278280000)]},
    "encerramento-pela-trava": {
        "expediente": {"inicio": 1797332400000, "fim": 1797382800000, "por": "trava"}, "pontos": [_p(1797382740000)]},
    "encerramento-pelo-sair": {
        "expediente": {"inicio": 1797418800000, "fim": 1797429600000, "por": "sair"}, "pontos": []},
    "aviso-sem-permissao-com-o-expediente-aberto": {
        "expediente": {"inicio": 1797246000000, "fim": None, "por": None}, "permissao": "sem", "pontos": []},
}
AJUSTES_DO_EXEMPLO = {"termo": "5", "termoEm": 1797245700000, "localizacao": "sem", "tempoTodo": False,
                      "bateriaSemRestricao": False, "notificacao": False, "inicioAutomatico": None}


def _trazer(nome) -> dict:
    """O corpo do exemplo no aparelho dos testes, com todos os instantes andados juntos até o mais novo cair 1 min antes
    do AGORA (o ponto do futuro e o de dias atrás teriam outras regras)."""
    c = json.loads(json.dumps({"aparelho": "aparelho-1", "fuso": -180, **EXEMPLOS[nome],
                               "ajustes": AJUSTES_DO_EXEMPLO}))
    exp = c["expediente"]
    passo = _ms(AGORA - timedelta(minutes=1)) - max([exp["inicio"], exp["fim"] or 0, *(p["t"] for p in c["pontos"])])
    exp["inicio"] += passo
    exp["fim"] = exp["fim"] and exp["fim"] + passo
    for p in c["pontos"]:
        p["t"] += passo
    c["ajustes"]["termoEm"] += passo
    return c


@pytest.mark.parametrize("nome", list(EXEMPLOS))
def test_os_corpos_de_exemplo_da_casca_1_3_0(app, cliente, banco, ms, relogio, caplog, nome):
    chave = _chave(cliente)
    corpo = _trazer(nome)
    with caplog.at_level(logging.INFO):
        r = cliente.post(URL_POSICOES, json=corpo, headers={"Authorization": f"Bearer {chave}"})
    assert r.status_code == 200 and r.get_json() == {"aceitos": len(corpo["pontos"]), "coleta": True}
    assert "fora do contrato" not in caplog.text
    est = S.do_app(app).estado_de(TECNICO)
    assert est["expediente"] == {"expediente": corpo["expediente"], "fuso": -180, "nova": True}
    chave_situacao = SI.situacao(est, USINAS, AGORA)["chave"]
    if corpo["expediente"]["fim"] is not None:
        assert chave_situacao == "fora_expediente"
    elif corpo.get("permissao") == "sem":
        assert chave_situacao == "sem_permissao"
    else:
        assert chave_situacao not in ("fora_expediente", "sem_permissao", "sem_posicao")


# ── os quatro comportamentos da casca 1.3.0 (a sessão Nexus Field, 17/12/2026) ────────────────────────────────────────
def test_1_a_conta_que_nunca_iniciou_manda_o_expediente_nulo(app, cliente, banco, ms, relogio, caplog):
    """O aviso "sem permissão" antes do primeiro Iniciar leva `"expediente": null`: o lote vale como sem o campo (200, sem
    aviso de contrato), e o técnico fica fora do expediente; a casca antiga, sem o campo, segue a regra antiga."""
    chave = _chave(cliente)
    srv = S.do_app(app)
    with caplog.at_level(logging.INFO):
        r = _posicoes(cliente, chave, [], expediente=None, permissao="sem", ajustes=PRONTO)
    assert r.status_code == 200 and "fora do contrato" not in caplog.text
    est = srv.estado_de(TECNICO)
    assert est["expediente"] == {"expediente": None, "fuso": -180, "nova": True} and est["permissao"] == "sem"
    assert SI.situacao(est, USINAS, AGORA)["chave"] == "fora_expediente"
    _posicoes(cliente, chave, [], permissao="sem")
    est = srv.estado_de(TECNICO)
    assert est["expediente"]["nova"] is False
    assert SI.situacao(est, USINAS, AGORA)["chave"] == "sem_permissao"


def test_a_fila_da_1_2_sobe_com_o_expediente_nulo_e_os_pontos_valem(app, cliente, banco, ms, relogio):
    """A atualização para a 1.3.0 com pontos na fila do celular (pergunta da sessão Nexus Field, 17/12/2026): a casca
    manda primeiro o lote antigo com `"expediente": null` e os pontos dentro. Os pontos valem pela regra antiga (são da
    1.2.x, coletados antes do termo 6), mesmo os de antes do Iniciar; o lote seguinte, com o expediente, põe o técnico de
    volta no mapa."""
    chave = _chave(cliente)
    srv = S.do_app(app)
    r = _posicoes(cliente, chave, [_ponto(300), _ponto(280)], expediente=None)        # 07:00, antes do Iniciar das 08:00
    assert r.status_code == 200 and r.get_json()["aceitos"] == 2
    assert SI.situacao(srv.estado_de(TECNICO), USINAS, AGORA)["chave"] == "fora_expediente"   # até o próximo lote
    assert _posicoes(cliente, chave, [_ponto(40)], expediente=ABERTO).get_json()["aceitos"] == 1
    assert SI.situacao(srv.estado_de(TECNICO), USINAS, AGORA)["chave"] != "fora_expediente"


def test_2_depois_de_encerrado_os_lotes_levam_o_mesmo_expediente(app, cliente, banco, ms, relogio):
    chave = _chave(cliente)
    srv = S.do_app(app)
    fechado = {**ABERTO, "fim": _ms(AGORA - timedelta(minutes=30)), "por": "tecnico"}
    assert _posicoes(cliente, chave, [_ponto(40)], expediente=ABERTO).get_json()["aceitos"] == 1
    assert _posicoes(cliente, chave, [_ponto(31)], expediente=fechado).get_json()["aceitos"] == 1
    r = _posicoes(cliente, chave, [], expediente=fechado, permissao="sem")          # o aviso depois do Encerrar
    assert r.status_code == 200
    est = srv.estado_de(TECNICO)
    assert est["expediente"]["expediente"] == fechado and est["permissao"] == "sem"
    assert SI.situacao(est, USINAS, AGORA)["chave"] == "fora_expediente"


def test_3_o_encerramento_em_mais_de_um_lote(app, cliente, banco, ms, relogio):
    """Mais de 200 pontos na fila (o dia sem sinal): todos os lotes daquele expediente levam o mesmo `fim`; o ponto no
    próprio instante do fim vale."""
    chave = _chave(cliente)
    fim = AGORA - timedelta(minutes=1)
    fechado = {**ABERTO, "fim": _ms(fim), "por": "trava"}
    pontos = [{"t": _ms(fim - timedelta(seconds=30 * i)), "lat": LAT, "lon": LON, "prec": 8.0, "vel": 0.0,
               "mov": False} for i in range(250)][::-1]
    r1 = _posicoes(cliente, chave, pontos[:PT.MAX_PONTOS], expediente=fechado)
    r2 = _posicoes(cliente, chave, pontos[PT.MAX_PONTOS:], expediente=fechado)
    assert (r1.status_code, r2.status_code) == (200, 200)
    assert (r1.get_json()["aceitos"], r2.get_json()["aceitos"]) == (PT.MAX_PONTOS, 250 - PT.MAX_PONTOS)
    assert S.do_app(app).estado_de(TECNICO)["expediente"]["expediente"] == fechado


def test_4_o_encerramento_atrasado_chega_antes_do_expediente_novo(app, cliente, banco, ms, relogio):
    """O técnico encerra e inicia de novo antes de o encerramento subir: o lote do encerramento antigo chega antes dos
    lotes do expediente novo, e cada um vale com o seu expediente."""
    chave = _chave(cliente)
    srv = S.do_app(app)
    a = {"inicio": _ms(AGORA - timedelta(hours=4)), "fim": None, "por": None}
    a_fim = {**a, "fim": _ms(AGORA - timedelta(hours=2)), "por": "tecnico"}
    b = {"inicio": _ms(AGORA - timedelta(hours=1)), "fim": None, "por": None}
    assert _posicoes(cliente, chave, [_ponto(200)], expediente=a).get_json()["aceitos"] == 1
    assert _posicoes(cliente, chave, [_ponto(130)], expediente=a_fim).get_json()["aceitos"] == 1
    assert srv.estado_de(TECNICO)["expediente"]["expediente"] == a_fim
    assert _posicoes(cliente, chave, [_ponto(5)], expediente=b).get_json()["aceitos"] == 1
    est = srv.estado_de(TECNICO)
    assert est["expediente"]["expediente"] == b
    s = SI.situacao(est, USINAS, AGORA)
    assert s["chave"] != "fora_expediente" and s["no_mapa"]


def test_4_dois_expedientes_encerrados_chegam_juntos(app, cliente, banco, ms, relogio):
    """O dia sem sinal com dois expedientes (a manhã e a tarde; a casca guarda até 10 encerramentos): chegam juntos, do
    mais antigo ao mais novo, um lote por expediente com os pontos dele. O ponto confere contra o expediente do PRÓPRIO
    lote: os da manhã não caem pelo expediente da tarde."""
    chave = _chave(cliente)
    srv = S.do_app(app)
    manha = {"inicio": _ms(AGORA - timedelta(hours=5)), "fim": _ms(AGORA - timedelta(hours=3)), "por": "tecnico"}
    tarde = {"inicio": _ms(AGORA - timedelta(hours=2)), "fim": _ms(AGORA - timedelta(minutes=30)), "por": "tecnico"}
    assert _posicoes(cliente, chave, [_ponto(240), _ponto(190)], expediente=manha).get_json()["aceitos"] == 2
    assert _posicoes(cliente, chave, [_ponto(60), _ponto(40)], expediente=tarde).get_json()["aceitos"] == 2
    est = srv.estado_de(TECNICO)
    assert est["expediente"]["expediente"] == tarde
    assert SI.situacao(est, USINAS, AGORA)["chave"] == "fora_expediente"


def test_4_a_repeticao_do_encerramento_antigo_nao_derruba_o_novo(app, cliente, banco, ms, relogio):
    """Depois de um lote do expediente novo, chega a repetição do encerramento do antigo (o 200 que se perdeu): não
    reabre, não volta o último ponto e não muda a permissão de agora."""
    chave = _chave(cliente)
    srv = S.do_app(app)
    a = {"inicio": _ms(AGORA - timedelta(hours=4)), "fim": _ms(AGORA - timedelta(hours=2)), "por": "tecnico"}
    b = {"inicio": _ms(AGORA - timedelta(hours=1)), "fim": None, "por": None}
    assert _posicoes(cliente, chave, [_ponto(200)], expediente=a).get_json()["aceitos"] == 1
    assert _posicoes(cliente, chave, [_ponto(5)], expediente=b).get_json()["aceitos"] == 1
    assert _posicoes(cliente, chave, [], expediente=b, permissao="sem").status_code == 200
    antes = srv.estado_de(TECNICO)
    assert _posicoes(cliente, chave, [_ponto(200)], expediente=a).status_code == 200        # a repetição
    depois = srv.estado_de(TECNICO)
    assert depois["expediente"]["expediente"] == b
    assert depois["ultimo"]["instante"] == antes["ultimo"]["instante"]
    assert depois["permissao"] == "sem"
    assert SI.situacao(depois, USINAS, AGORA)["chave"] == "sem_permissao"


def test_4_o_fim_igual_ao_inicio_vale(app, cliente, banco, ms, relogio):
    """A trava fecha com o `fim` igual ao `inicio` o expediente que ficou aberto com a data errada (o relógio do celular
    adiantado e depois corrigido)."""
    t = _ms(AGORA - timedelta(hours=3))
    zero = {"inicio": t, "fim": t, "por": "trava"}
    assert EX.ler(zero) == zero
    chave = _chave(cliente)
    r = _posicoes(cliente, chave, [], expediente=zero)
    assert r.status_code == 200
    est = S.do_app(app).estado_de(TECNICO)
    assert est["expediente"]["expediente"] == zero
    assert SI.situacao(est, USINAS, AGORA)["chave"] == "fora_expediente"


# ── a ordem pelo número do expediente (a sessão Nexus Field, 17/12/2026) ──────────────────────────────────────────────
# O relógio do celular 4 h adiantado: o A começa "às 14:00", a rede acerta o relógio, a casca fecha o A "às 14:20" e o
# técnico inicia o C às 10:21, com o início MENOR que o do A. Pelo início, o A encerrado valeria o dia todo.
A_ADIANTADO = {"n": 2, "inicio": _ms(AGORA + timedelta(hours=2)), "fim": _ms(AGORA + timedelta(hours=2, minutes=20)),
               "por": "trava"}
C_ACERTADO = {"n": 3, "inicio": _ms(AGORA - timedelta(minutes=99)), "fim": None, "por": None}


def _sem_n(e):
    return {k: v for k, v in e.items() if k != "n"}


def test_vale_o_expediente_de_numero_maior():
    assert EX.ler(A_ADIANTADO) == A_ADIANTADO and EX.ler(C_ACERTADO) == C_ACERTADO
    assert EX.vence(A_ADIANTADO, C_ACERTADO) and not EX.vence(C_ACERTADO, A_ADIANTADO)
    assert EX.vence(C_ACERTADO, {**C_ACERTADO, "fim": _ms(AGORA), "por": "tecnico"})        # o mesmo n, encerrado
    assert not EX.vence({**C_ACERTADO, "fim": _ms(AGORA), "por": "tecnico"}, C_ACERTADO)
    # o n torto vale como sem o número: o expediente continua valendo, pela regra do início
    for torto in (0, -1, True, 1.5, "2", None, float("nan"), float("inf")):
        assert EX.ler({**C_ACERTADO, "n": torto}) == _sem_n(C_ACERTADO), torto
    assert EX.vence(_sem_n(C_ACERTADO), _sem_n(A_ADIANTADO))                                 # sem o n, o início
    assert EX.vence(A_ADIANTADO, _sem_n(C_ACERTADO)) is False                                # só um com o n: o início
    assert EX.vence(C_ACERTADO, A_ADIANTADO, por_n=False)                                     # entre aparelhos


def test_o_relogio_acertado_nao_tira_o_tecnico_do_mapa(app, cliente, banco, ms, relogio):
    chave = _chave(cliente)
    srv = S.do_app(app)
    assert _posicoes(cliente, chave, [], expediente=A_ADIANTADO).status_code == 200
    assert _posicoes(cliente, chave, [_ponto(5)], expediente=C_ACERTADO).get_json()["aceitos"] == 1
    est = srv.estado_de(TECNICO)
    assert est["expediente"]["expediente"] == C_ACERTADO
    s = SI.situacao(est, USINAS, AGORA)
    assert s["chave"] != "fora_expediente" and s["no_mapa"]
    # a repetição do encerramento do A (n menor) não mexe no estado; o ponto do lote de n menor vale pelo próprio lote
    assert _posicoes(cliente, chave, [], expediente=A_ADIANTADO).status_code == 200
    assert srv.estado_de(TECNICO)["expediente"]["expediente"] == C_ACERTADO
    antigo = {"n": 1, "inicio": _ms(AGORA - timedelta(hours=4)), "fim": _ms(AGORA - timedelta(hours=3)), "por": "tecnico"}
    assert _posicoes(cliente, chave, [_ponto(200)], expediente=antigo).get_json()["aceitos"] == 1
    assert srv.estado_de(TECNICO)["expediente"]["expediente"] == C_ACERTADO


def test_o_expediente_sobrevive_ao_reinicio(app, cliente, banco, ms, relogio):
    chave = _chave(cliente)
    _posicoes(cliente, chave, [_ponto(0)], expediente=ABERTO)
    _reiniciar(app)
    assert S.do_app(app).estado_de(TECNICO)["expediente"] == {"expediente": ABERTO, "fuso": -180, "nova": True}


def test_a_ciencia_do_termo_vai_ao_jornal_uma_vez_por_versao(app, cliente, banco, ms, relogio):
    chave = _chave(cliente)
    srv = S.do_app(app)
    em = _ms(AGORA - timedelta(days=2))
    for _ in range(3):                                                    # a casca repete a ciência em todo lote
        r = _posicoes(cliente, chave, [_ponto(0)], ajustes={**PRONTO, "termoEm": em})
        assert r.status_code == 200
    linhas = srv.ciencias.novos()
    assert len(linhas) == 1
    d = dict(zip(EQ.CAB_CIENCIAS, linhas[0]))
    assert (d["pessoa_id"], d["aparelho"], d["termo"]) == (TECNICO, "aparelho-1", TERMO_ATUAL)
    assert d["ciencia_em"] == (AGORA - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    assert d["ciencia_id"] == CI.ciencia_id(TECNICO, "aparelho-1", TERMO_ATUAL, em) and d["data_id"] == 20261106
    srv.ciencias.confirmar(linhas)
    # a ciência nova (o termo de novo, outra hora) é outra linha; sem o termoEm, nenhuma
    _posicoes(cliente, chave, [_ponto(0)], ajustes={**PRONTO, "termoEm": em + 60_000})
    _posicoes(cliente, chave, [_ponto(0)], ajustes={**PRONTO, "termoEm": None})
    _posicoes(cliente, chave, [_ponto(0)], ajustes=PRONTO)
    assert len(srv.ciencias.novos()) == 1


def test_o_termoem_nao_derruba_o_celular_pronto():
    """O `celulares.ler` de antes recusava a chave desconhecida: o `termoEm` da casca 1.3.0 zeraria o Celular pronto de
    todo mundo. Por isso o Nexus sobe antes da 1.3.0."""
    em = _ms(AGORA)
    assert CE.ler({**PRONTO, "termoEm": em}) == {**PRONTO, "termoEm": em}
    assert CE.faltas(CE.ler({**PRONTO, "termoEm": em})) == []
    assert CE.ler({**PRONTO, "termoEm": "ontem"}) == {**PRONTO, "termoEm": None}           # o torto vale como null
    assert CE.faltas(CE.ler({**PRONTO, "termoEm": None})) == ["termo novo"]                 # termo sem ciência
    assert CE.faltas(CE.ler(PRONTO)) == []                                                  # a casca antiga


def test_as_guardas_de_6_meses_e_a_carta_que_espera():
    assert EQ.GUARDA_DESLOC_DIAS == EQ.GUARDA_ACESSOS_DIAS == 183 and EQ.GUARDA_PONTOS_DIAS == 7
    assert EQ.TERMO_ATUAL == "5"                    # passa a "6" quando a sessão Nexus Field anunciar a 1.3.0
    from pathlib import Path
    carta = (Path(__file__).resolve().parents[1] / "docs" / "mapa-equipe-pedido-ti.md").read_text(encoding="utf-8")
    assert "A guarda de 6 meses" in carta and "NÃO MANDAR AINDA" in carta
