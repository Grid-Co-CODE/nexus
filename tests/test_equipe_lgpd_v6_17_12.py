"""A versão 6 do termo do Nexus Field no Mapa de equipe (17/12/2026).

O jurídico reprovou o termo da versão 5 e mandou a 6 (o pedido #978 do Jurídico na Intranet; o parecer não vem para o
repositório, que é público: aqui só o comportamento). O Levi passou a mudança pela sessão Nexus Field:
- a coleta vale do Iniciar expediente ao Encerrar expediente (as 22h só de trava), e fora do expediente o mapa não
  mostra posição, só "Fora do expediente";
- o contrato da casca 1.3.0: o `expediente` em todo lote e o `termoEm` nos ajustes, com o corpo antigo ainda valendo;
- a ciência do termo guardada também no Nexus (o livro `nexus_equipe_ciencias`);
- as guardas de 6 meses (a régua no código, a poda desligada: a carta à T.I. espera o jurídico).
Quem vê o quê por setor tem a prova em `test_equipe_tela.py`. Pessoas e aparelhos de mentira; nada vai à rede."""
from datetime import datetime, timedelta, timezone

import pytest
from test_equipe_rotas import (AGORA, TECNICO, _chave, _ponto, _posicoes, _reiniciar, banco,  # noqa: F401
                               ms, relogio)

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
    assert srv.estado_de(TECNICO)["expediente"] == {"expediente": ABERTO, "fuso": -180}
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


def test_o_expediente_sobrevive_ao_reinicio(app, cliente, banco, ms, relogio):
    chave = _chave(cliente)
    _posicoes(cliente, chave, [_ponto(0)], expediente=ABERTO)
    _reiniciar(app)
    assert S.do_app(app).estado_de(TECNICO)["expediente"] == {"expediente": ABERTO, "fuso": -180}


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
