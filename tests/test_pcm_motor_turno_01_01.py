"""O turno pedido na visão Por cluster do Quadro (01/01/2027): "à tarde" e "à noite" valem no motor sem estragar o resto do
dia. Antes, a corretiva fixada à noite ia para as pendências ("não coube no dia": o motor a procurava no expediente, que
acaba às 17h) e ainda empurrava o relógio do dia para as 18h; e uma fixada à tarde deixava a manhã inteira vazia, porque
as outras tarefas só entravam depois dela."""
from datetime import date

from nexus.pcm import quadro as Q
from test_pcm_motor_coleta import _com_constante
from test_pcm_motor_fim_do_mes import _escalonador, _tarefa

TARDE, NOITE = 13 * 60, 18 * 60


def _ns(pins):
    ns = _com_constante(_com_constante(_escalonador(date(2027, 1, 11)), "SIGLAS_MULTI"), "_RE_SIGLA")
    ns["OS_PINS"] = pins
    ns["OS_TAREFAS_EXCLUIR"] = {}
    return ns


def _corretiva(os_, n, pins, usina="Usina A", dur_h=1.0):
    t = dict(_tarefa(os_, usina, n, dur_h=dur_h), corretiva=True, mp_cat="OUTRA", tarefa_txt=f"Troca do item {n}")
    if os_ in pins:
        t["pin"] = pins[os_]
    return t


def _turnos(rows):
    return {(int(r["OSs ID"]), r["DiaIdx"], Q.turno(r["Hora Início"])) for r in rows}


def _sem_encavalar(rows):
    por = {}
    for r in rows:
        ini, fim = Q._minutos(r["Hora Início"]), Q._minutos(r["Hora Fim"])
        por.setdefault(r["DiaIdx"], []).append((ini, fim if fim > ini else fim + 1440))
    for v in por.values():
        v.sort()
        assert all(b[0] >= a[1] for a, b in zip(v, v[1:])), v


def test_corretiva_fixada_a_noite_vai_a_noite_e_o_dia_continua_valendo():
    pins = {100: [{"dia": 1, "tarefas": None, "start_min": NOITE}]}
    ns = _ns(pins)
    rows, pend = ns["schedule_team"]("PA Teste", [_corretiva(100, 0, pins)] + [_corretiva(200 + n, n + 1, pins) for n in range(4)])
    assert pend == []
    assert (100, 1, "Noite") in _turnos(rows)
    assert all(t != "Noite" for os_, _d, t in _turnos(rows) if os_ != 100)
    _sem_encavalar(rows)


def test_fixada_a_tarde_nao_deixa_a_manha_vazia():
    pins = {100: [{"dia": 1, "tarefas": None, "start_min": TARDE}], 200: [{"dia": 1, "tarefas": None, "start_min": None}]}
    ns = _ns(pins)
    rows, pend = ns["schedule_team"]("PA Teste", [_corretiva(100, 0, pins), _corretiva(200, 1, pins), _corretiva(200, 2, pins)])
    assert pend == []
    assert _turnos(rows) == {(100, 1, "Tarde"), (200, 1, "Manhã")}
    _sem_encavalar(rows)


def test_duas_a_tarde_ficam_uma_depois_da_outra_e_a_capacidade_do_dia_e_a_mesma():
    pins = {100: [{"dia": 2, "tarefas": None, "start_min": TARDE}], 300: [{"dia": 2, "tarefas": None, "start_min": None}]}
    ns = _ns(pins)
    tarefas = [_corretiva(100, n, pins) for n in range(2)] + [_corretiva(300, 10 + n, pins) for n in range(8)]
    rows, pend = ns["schedule_team"]("PA Teste", tarefas)
    _sem_encavalar(rows)
    do_dia = [r for r in rows if r["DiaIdx"] == 2]
    assert sum(float(r["Duração (h)"]) for r in do_dia) <= 6.15
    assert len([1 for r in do_dia if int(r["OSs ID"]) == 100 and Q.turno(r["Hora Início"]) == "Tarde"]) == 2
    assert len(rows) + len(pend) == 10                                 # nada some


def test_plano_fixado_a_tarde_tambem_deixa_a_manha_livre():
    pins = {15568: [{"dia": 3, "tarefas": None, "start_min": TARDE}], 200: [{"dia": 3, "tarefas": None, "start_min": None}]}
    ns = _ns(pins)
    plano = [dict(_tarefa(15568, "Usina A", n, dur_h=1.0), pin=pins[15568]) for n in range(2)]
    rows, pend = ns["schedule_team"]("PA Teste", plano + [_corretiva(200, 9, pins)])
    assert pend == [] and _turnos(rows) == {(15568, 3, "Tarde"), (200, 3, "Manhã")}
    _sem_encavalar(rows)


def test_sem_turno_pedido_o_motor_fica_igual():
    ns = _ns({})
    rows, _ = ns["schedule_team"]("PA Teste", [_corretiva(200 + n, n, {}) for n in range(6)])
    assert [r["Hora Início"] for r in rows][:2] == ["09:30", "10:45"]
