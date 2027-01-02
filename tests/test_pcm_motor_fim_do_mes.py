"""A última semana do mês no motor do PCM (23/10/2026, Levi: "o programador da w44 jogou a maioria das tarefas para
segunda-feira sem distribuir corretamente, corrija").

A W44 (26 a 30/10) tem o dia 30: é a última semana do mês, e nela a MPM "recebe prioridade de corretiva". O motor fazia
isso FORÇANDO cada MPM no dia da usina, logo no passe 1: a usina ganha os dias pela soma das horas, e uma OS de MPM com
29 subtarefas de 10 min soma 5 h (1 dia), mas ocupa 12 h na agenda (cada tarefa leva os 15 min de troca). Tudo ia para
a segunda com [EXCEDE HH] até as 23 h, e o resto da semana ficava vazio: na W44 publicada, 193 MPM com [EXCEDE HH] e
393 tarefas na segunda contra 79 na sexta (na W43, nenhuma MPM com [EXCEDE HH]).

O que estes testes seguram: na última semana, a MPM tenta caber como as outras e a sobra vai para os dias livres (o
passe de preenchimento); desde 30/11/2026 a que não cabe em dia nenhum vira pendência com o motivo, sem forçar
(até ali entrava forçada no dia da usina com mais folga). A corretiva não é mais forçada (13/11/2026, Levi: "até 70% das horas semanais"): a que
não cabe no dia vai para outro dia ou para as pendências (`test_a_corretiva_respeita_os_70_por_cento_do_dia`).

O motor roda tudo no import (lê o Fracttal), então o escalonador é tirado do arquivo pelo `ast`: as funções e as
constantes de horário, com a semana e as regras do teste no lugar das que ele carrega."""
import ast
import math
import os
import re
import unicodedata
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest

MOTOR = Path(__file__).resolve().parents[1] / "nexus" / "pcm" / "motor" / "programacao_v7.py"
FUNCOES = {"DayCapacity", "alloc_diurno", "alloc_no_turno", "commit_diurno", "alloc_noturno", "agendar_mpa_janela", "commit_noturno",
           "distribute_days", "assign_days_to_usinas", "schedule_team", "_row", "_pend", "t", "norm",
           "haversine_km", "_usina_match", "_norm_usina", "_usina_pode_no_dia", "_os_eh_multi", "_casa_tarefa",
           "_tarefa_excluida", "_norm_resp", "_resp_de_folga"}
CONSTANTES = re.compile(r"^(WORK_|FIRST_OS|LUNCH_|PCM_END|NIGHT_|TERMO_|GAP_|TRAVEL_|DESLOC_|CARGA_MAX|USEFUL_|MPA_|TIER_"
                        r"|PREVENTIVA_ORDER|DIA_SIGLA|POST_NIGHT)")


def _escalonador(semana_inicio: date):
    """O `schedule_team` do motor com a semana dada, sem feriado, sem pin e sem deslocamento."""
    arvore = ast.parse(MOTOR.read_text(encoding="utf-8"))
    nos = []
    for no in arvore.body:
        if isinstance(no, (ast.FunctionDef, ast.ClassDef)) and no.name in FUNCOES:
            nos.append(no)
        elif isinstance(no, ast.Assign) and all(isinstance(a, ast.Name) and CONSTANTES.match(a.id) for a in no.targets):
            nos.append(no)
    dias = [semana_inicio + timedelta(days=i) for i in range(5)]
    ns = {"math": math, "re": re, "os": os, "unicodedata": unicodedata, "pd": pd, "DAYS": dias,
          "DAY_NAMES": ["Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira", "Sexta-feira"],
          "ULTIMA_SEMANA_MES": any(d.day >= 30 for d in dias), "OS_PINS": {}, "USINA_DIAS": {}, "historico": {},
          "AGING_DIAS": 10, "_is_feriado_para_equipe": lambda d, e: False, "_mun_dias_bloqueados": lambda u: set(),
          # a folga de um responsável (21/12/2026): sem regra e sem cadastro, ninguém está de folga
          "RESP_SEM_PROGRAMACAO": {}, "_resolver_responsavel": lambda u: ""}
    exec(compile(ast.Module(body=nos, type_ignores=[]), str(MOTOR), "exec"), ns)   # noqa: S102 — o código do motor
    ns["DESLOC_CALCULA"] = ns["DESLOC_CONSOME"] = False    # sem coordenada no teste: o deslocamento não entra
    return ns


def _tarefa(os_id, usina, n, cat="MPM", corretiva=False, dur_h=10 / 60):
    return {"os_id": os_id, "codigo": f"{usina[:3].upper()}-{n}", "task_key": f"{os_id}|{n}", "ativo": usina,
            "cidade": usina, "coord": None, "tarefa_txt": f"[Grid Co.] - MPM - Item {n}", "estado_antes": "Não Iniciada",
            "tipo_bd": "", "corretiva": corretiva, "zeladoria": False, "termo": False, "mp_cat": cat,
            "mp_order": -1 if corretiva else 3, "rpn": 20, "reprog": False, "tier": 2 if corretiva else 4,
            "aging": False, "idade_dias": None, "boost_mes": False, "dur_h": dur_h, "etiquetas": "", "pin": None}


def _equipe_pa():
    """Como a PA Norte 01 na W44: uma usina com a OS de MPM de 29 subtarefas de 10 min e uma corretiva, e outra usina
    com 5 tarefas."""
    a = [_tarefa(15568, "Usina A", n) for n in range(29)] + [_tarefa(17047, "Usina A", 99, "OUTRA", True, 1.0)]
    b = [_tarefa(15107, "Usina B", n) for n in range(5)]
    return a + b


def _hm(txt):
    h, m = txt.split(" ")[0].split(":")
    return int(h) * 60 + int(m)


def test_ultima_semana_do_mes_espalha_a_mpm_pelos_dias_livres():
    ns = _escalonador(date(2026, 10, 26))                    # a W44: tem o dia 30
    assert ns["ULTIMA_SEMANA_MES"]
    rows, pend = ns["schedule_team"]("PA Teste", _equipe_pa())
    assert pend == []                                          # a MPM do fim do mês continua sem virar pendência
    assert len(rows) == 35
    excede = [r for r in rows if "EXCEDE HH" in r["Dia"]]
    assert excede == [], [(r["Dia"], r["Hora Fim"]) for r in excede]
    assert all(_hm(r["Hora Fim"]) <= 17 * 60 for r in rows)
    por_dia = {}
    for r in rows:
        por_dia[r["DiaIdx"]] = por_dia.get(r["DiaIdx"], 0) + 1
    assert len(por_dia) >= 3 and max(por_dia.values()) < 29, por_dia     # não fica tudo num dia só


def test_a_mpm_que_nao_cabe_em_dia_nenhum_vira_pendencia_com_o_motivo():
    """Mais MPM do que a semana inteira comporta: a sobra vai às pendências com o motivo (30/11/2026; até ali entrava com
    [EXCEDE HH], a regra do fim do mês). A semana fica cheia, sem nenhum dia estourado."""
    ns = _escalonador(date(2026, 10, 26))
    tarefas = [_tarefa(15568, "Usina A", n, dur_h=1.0) for n in range(40)]
    rows, pend = ns["schedule_team"]("PA Teste", tarefas)
    assert len(rows) + len(pend) == 40 and pend
    assert not [r for r in rows if "EXCEDE HH" in r["Dia"]]
    assert len({r["DiaIdx"] for r in rows}) == 5
    assert all(p["Motivo"].startswith("MPM do fim do mês") for p in pend)


def test_fora_da_ultima_semana_nada_muda_a_mpm_que_sobra_e_pendencia():
    ns = _escalonador(date(2026, 10, 19))                    # a W43: sem o dia 30
    assert not ns["ULTIMA_SEMANA_MES"]
    tarefas = [_tarefa(15568, "Usina A", n, dur_h=1.0) for n in range(40)]
    rows, pend = ns["schedule_team"]("PA Teste", tarefas)
    assert not [r for r in rows if "EXCEDE HH" in r["Dia"]]
    assert len(rows) + len(pend) >= 40 and pend


@pytest.mark.parametrize("semana", [date(2026, 10, 26), date(2026, 10, 19)])
def test_a_corretiva_respeita_os_70_por_cento_do_dia(semana):
    """13/11/2026 (Levi: "até 70% das horas semanais [...] essas 44 horas têm que ser divididas de segunda a sexta. E aí
    o resto é resolvido"): a corretiva sem folga no dia da usina não é mais forçada ([EXCEDE HH]) no primeiro dia dela;
    vai aos outros dias e aos dias livres, e o que não couber em dia nenhum vira pendência. Até ali as três de 4 h abaixo
    entravam no mesmo dia (12 h). Nada some: as horas na agenda mais as das pendências são as da semana pedida (a tarefa
    cortada pela capacidade do dia voltava "completa" e o resto sumia, `alloc_diurno`)."""
    ns = _escalonador(semana)
    for n_tarefas, pendentes in ((3, False), (8, True)):                 # 12 h cabem na semana; 32 h, não (5 x 6,15 h)
        tarefas = [_tarefa(900 + n, "Usina A", n, "OUTRA", True, 4.0) for n in range(n_tarefas)]
        rows, pend = ns["schedule_team"]("PA Teste", tarefas)
        por_dia = {}
        for r in rows:
            por_dia[r["DiaIdx"]] = por_dia.get(r["DiaIdx"], 0) + float(r["Duração (h)"])
        assert max(por_dia.values()) <= 6.15 + 1e-9, por_dia
        assert not any("EXCEDE HH" in str(v) for r in rows for v in r.values())
        assert bool(pend) == pendentes
        horas_pend = sum(float(p.get("Duração (h)") or 0) for p in pend)
        assert abs(sum(por_dia.values()) + horas_pend - 4.0 * n_tarefas) < 0.05, (por_dia, horas_pend)


@pytest.mark.parametrize("semana", [date(2026, 10, 26), date(2026, 10, 19)])
def test_o_preenchimento_respeita_o_dia_fixo_da_usina(semana):
    """"@usina X = qua" nas observações: a sobra da usina não vai para outro dia livre (na W44, a Santa Bárbara 1, fixada
    na quarta, ganhou 14 tarefas na sexta pelo passe de preenchimento). Desde 30/11/2026, nas duas, a sobra vira
    pendência, com o motivo dos dias da usina."""
    ns = _escalonador(semana)
    ns["USINA_DIAS"] = {"usina a": {2}}
    tarefas = [_tarefa(15765, "Usina A", n, dur_h=1.0) for n in range(12)] + [_tarefa(15305, "Usina B", 0)]
    rows, pend = ns["schedule_team"]("SP Teste", tarefas)
    dias_a = {r["DiaIdx"] for r in rows if r["Ativo (Usina)"] == "Usina A"}
    assert dias_a == {2}, dias_a
    assert pend and all(p["Ativo"] == "Usina A" for p in pend)
    assert all("(qua)" in p["Motivo"] for p in pend), [p["Motivo"] for p in pend]
    assert not [r for r in rows if "EXCEDE HH" in r["Dia"]]
