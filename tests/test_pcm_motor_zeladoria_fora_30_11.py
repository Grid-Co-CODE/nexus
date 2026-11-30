"""A zeladoria sai da programação semanal (30/11/2026).

Reunião do PCM: a zeladoria ocupava ~200 h da grade e distorcia os indicadores do time e da empresa: atividades longas
(8 h, 2 h), abertas de 3 a 5 semanas, com OS começando às 23h15, meia-noite e 2h da manhã, porque duram o serviço
inteiro e a equipe não abre nem fecha direito. Decisão: a zeladoria (roçada, verificação, inspeção; o TIPO da tarefa no
Fracttal, `is_zeladoria`) não entra na grade nem nas pendências; no App de Campo ela aparece em acompanhamento.
Até 30/11 o motor a punha "paralela na segunda", empilhada a partir das 07h30 (daí as horas da madrugada)."""
from datetime import date

from tests.test_pcm_motor_fim_do_mes import _escalonador, _tarefa


def _zeladoria(os_id, usina, n, dur_h=8.0):
    return dict(_tarefa(os_id, usina, n, cat="OUTRA", dur_h=dur_h), zeladoria=True,
                tarefa_txt=f"[Grid Co.] - Roçada - Item {n}", mp_order=99, tier=5)


def test_a_zeladoria_nao_entra_na_grade_nem_nas_pendencias():
    ns = _escalonador(date(2026, 12, 7))
    tarefas = [_zeladoria(900 + n, "Usina A", n) for n in range(4)] + [_tarefa(15107, "Usina B", n) for n in range(3)]
    rows, pend = ns["schedule_team"]("PA Teste", tarefas)
    assert len(rows) == 3                                       # só as três da Usina B
    assert not any(r["Tipo"] == "Zeladoria" for r in rows)
    assert not any("ZELADORIA" in r["Dia"] for r in rows)
    assert all(p.get("OSs ID", p.get("os_id")) < 900 for p in pend) if pend else True


def test_o_motor_nao_tem_mais_o_passo_da_zeladoria_paralela():
    """O texto do motor: nada de agendar a zeladoria (o `zeladoria=True` do `_row` era só desse passo)."""
    from tests.test_pcm_motor_fim_do_mes import MOTOR
    texto = MOTOR.read_text(encoding="utf-8")
    assert "zeladoria=True)" not in texto
