"""Nenhuma tarefa forçada acima do limite do dia (30/11/2026).

Reunião do PCM: o teto é de 6 h de atividade por técnico e dia (o motor usa 70% do expediente, 6,15 h), e equipes com
muita tarefa chegavam a 24 h na grade. Além da zeladoria (que saiu da grade, `test_pcm_motor_zeladoria_fora_30_11.py`),
três regras ainda FORÇAVAM a tarefa no dia cheio, com [EXCEDE HH]: a coleta de geração no dia programado, a OS com dia
fixo do PCM (pin da observação, modo A) e a MPM da última semana do mês. Levi, 30/11: "se lotou um dia, passa pro
próximo e vai passando pro próximo. E se não caber na semana, tem que explicar o motivo". Agora nenhuma força: o dia
cheio passa ao seguinte da semana e, sem dia, a tarefa vai às pendências com o motivo escrito. Nada some: as horas da
grade mais as das pendências são as pedidas."""
from datetime import date

from test_pcm_motor_coleta import _coleta, _com_constante
from test_pcm_motor_fim_do_mes import _escalonador, _tarefa


def _horas(rows, pend):
    return (sum(float(r.get("Duração (h)") or 0) for r in rows), sum(float(p.get("Duração (h)") or 0) for p in pend))


def _sem_excede(rows):
    assert not [r["Dia"] for r in rows if "EXCEDE" in r["Dia"]], [r["Dia"] for r in rows if "EXCEDE" in r["Dia"]]


def test_coleta_com_dia_cheio_passa_ao_proximo_dia_nunca_antes():
    ns = _escalonador(date(2026, 11, 30))
    tarefas = [_coleta(20100 + n, "Usina A", 1, n, dur_h=1.0) for n in range(9)]     # 9 h numa terça
    rows, pend = ns["schedule_team"]("PA Teste", tarefas)
    _sem_excede(rows)
    assert pend == [] and len(rows) == 9
    dias = {r["DiaIdx"] for r in rows}
    assert min(dias) == 1 and len(dias) >= 2, dias                # terça e a quarta, nunca a segunda


def test_coleta_que_nao_cabe_ate_sexta_vai_as_pendencias_com_o_motivo():
    ns = _escalonador(date(2026, 11, 30))
    tarefas = [_coleta(20200 + n, "Usina A", 4, n, dur_h=1.0) for n in range(9)]     # 9 h numa sexta
    rows, pend = ns["schedule_team"]("PA Teste", tarefas)
    _sem_excede(rows)
    assert rows and pend and {r["DiaIdx"] for r in rows} == {4}
    assert all("Coleta de geração" in p["Motivo"] and "próxima semana" in p["Motivo"] for p in pend), pend
    feitas, pendentes = _horas(rows, pend)
    assert abs(feitas + pendentes - 9.0) < 0.05


def test_mpm_do_fim_do_mes_sem_dia_vai_as_pendencias_com_o_motivo():
    ns = _escalonador(date(2026, 10, 26))                                            # a W44: tem o dia 30
    tarefas = [_tarefa(15568, "Usina A", n, dur_h=1.0) for n in range(40)]          # 40 h numa semana de ~30 h
    rows, pend = ns["schedule_team"]("PA Teste", tarefas)
    _sem_excede(rows)
    assert pend and all("fim do mês" in p["Motivo"] for p in pend), [p["Motivo"] for p in pend]
    feitas, pendentes = _horas(rows, pend)
    assert abs(feitas + pendentes - 40.0) < 0.05


def test_os_com_dia_fixo_cheio_passa_aos_dias_seguintes_e_o_resto_e_pendencia():
    ns = _com_constante(_com_constante(_escalonador(date(2026, 11, 30)), "SIGLAS_MULTI"), "_RE_SIGLA")
    ns["OS_PINS"] = {15568: [{"dia": 2, "tarefas": None, "start_min": None}]}       # a OS fixada na quarta
    ns["OS_TAREFAS_EXCLUIR"] = {}
    tarefas = [dict(_tarefa(15568, "Usina A", n, dur_h=1.0), pin=ns["OS_PINS"][15568]) for n in range(20)]
    rows, pend = ns["schedule_team"]("PA Teste", tarefas)
    _sem_excede(rows)
    dias = {r["DiaIdx"] for r in rows}
    assert min(dias) == 2 and dias <= {2, 3, 4}, dias            # quarta, quinta e sexta; nunca antes do dia pedido
    assert pend and all("Dia fixo pelo PCM (qua)" in p["Motivo"] for p in pend), [p["Motivo"] for p in pend]
    feitas, pendentes = _horas(rows, pend)
    assert abs(feitas + pendentes - 20.0) < 0.05
