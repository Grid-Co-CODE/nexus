"""Os dias sem programação (20/12/2026; o PCM: "alguns feriados coletivos como esse do dia 24/12 não se aplicam na
programação"; Levi: "tem como dar a opção de descartar um dia específico na programação?").

A regra mora nas observações da semana, como as outras: `@sem programação qui = Véspera de Natal`. O motor trata o dia
como feriado nacional (nenhuma equipe programa); a tela do Gerar a semana marca o dia num quadro; o Quadro da semana
diz o motivo na coluna do dia. Não passa de uma semana para a outra (só o `@usina` passa)."""
import ast
import re
import unicodedata
from datetime import date
from pathlib import Path

from nexus.pcm import insumos as I
from nexus.pcm import observacoes as O
from test_pcm_motor_fim_do_mes import _escalonador, _tarefa

MOTOR = Path(__file__).resolve().parents[1] / "nexus" / "pcm" / "motor" / "programacao_v7.py"
_NOMES = {"_norm_usina", "_carregar_pins", "_is_feriado_para_equipe", "relatorio_observacoes", "_casa_tarefa"}


def _leitor(linhas: list[str]) -> dict:
    """O leitor das observações do motor (`_carregar_pins`) e o `_is_feriado_para_equipe`, com estas linhas."""
    arvore = ast.parse(MOTOR.read_text(encoding="utf-8"))
    nos = [n for n in arvore.body if (isinstance(n, ast.FunctionDef) and n.name in _NOMES)
           or (isinstance(n, ast.Assign) and any(getattr(a, "id", "") in ("_RE_SEM_PROG",) for a in n.targets))]
    ns = {"re": re, "unicodedata": unicodedata, "OBSERVACOES_SEMANA": list(enumerate(linhas, 1)), "USINA_DIAS": {},
          "DIAS_SEM_PROGRAMACAO": {}, "OBS_ENTENDIDAS": [], "OBS_PROBLEMAS": [], "OS_TAREFAS_EXCLUIR": {},
          "OS_EXCLUIDAS": set(), "BR_HOLIDAYS_2026": set(), "ESTADUAL_FERIADOS": {}}
    exec(compile(ast.Module(body=nos, type_ignores=[]), str(MOTOR), "exec"), ns)   # noqa: S102 — o código do motor
    ns["pins"] = ns["_carregar_pins"]()
    return ns


def test_o_motor_le_o_dia_sem_programacao():
    ns = _leitor(["@sem programação qui = Véspera de Natal", "@sem programacao seg", "@usina Usina A = seg, qua"])
    assert ns["DIAS_SEM_PROGRAMACAO"] == {3: "Véspera de Natal", 0: ""}
    assert ns["USINA_DIAS"] == {"usina a": {0, 2}}                       # a outra regra continua
    assert any("@sem programação qui" in t and "Véspera de Natal" in t for t in ns["OBS_ENTENDIDAS"])
    feriado = ns["_is_feriado_para_equipe"]
    assert feriado(date(2026, 12, 24), "SP Leste 01") and feriado(date(2026, 12, 21), "AL Oeste 01")
    assert not feriado(date(2026, 12, 22), "SP Leste 01")


def test_o_motor_reclama_do_dia_que_nao_entende():
    ns = _leitor(["@sem programação amanhã"])
    assert ns["DIAS_SEM_PROGRAMACAO"] == {} and ns["OBS_PROBLEMAS"]
    assert "use: @sem programação qui" in ns["OBS_PROBLEMAS"][0][2]


def test_ninguem_programa_no_dia_e_o_que_caberia_vai_para_os_outros():
    """O escalonador com a quinta como feriado (o que o `@sem programação qui` faz): nenhuma tarefa na quinta."""
    ns = _escalonador(date(2026, 12, 21))
    ns["_is_feriado_para_equipe"] = lambda d, e: d.weekday() == 3
    tarefas = [_tarefa(15568, "Usina A", n, dur_h=1.0) for n in range(12)]
    rows, pend = ns["schedule_team"]("SP Teste", tarefas)
    assert rows and 3 not in {r["DiaIdx"] for r in rows}
    assert len(rows) + len(pend) == 12                                   # nada some


def test_o_nexus_le_e_escreve_a_regra():
    r = O.ler_linha("@sem programação qui = Véspera de Natal")
    assert r["tipo"] == "sem_prog" and r["dias"] == ["qui"] and r["motivo"] == "Véspera de Natal" and not r["problema"]
    assert O.escrever_regra(r) == "@sem programação qui = Véspera de Natal"
    assert O.escrever_regra({"tipo": "sem_prog", "dias": ["seg"], "motivo": ""}) == "@sem programação seg"
    assert O.ler_linha("@sem programacao sexta")["dias"] == ["sex"]
    assert O.ler_linha("@sem programação amanhã")["problema"]
    assert O.resumo(O.ler("@sem programação qui\n@sem programação seg = x\n10; não\n"))["sem_prog"] == 2
    assert O.dias_sem_programacao("@sem programação qui = Véspera de Natal\n") == {"qui": "Véspera de Natal"}


def test_nao_passa_para_a_semana_seguinte(tmp_path):
    I.salvar_observacoes(tmp_path, "2026-W52", "@usina Usina A = seg\n@sem programação qui = Véspera de Natal\n")
    texto, de = I.observacoes_efetivas(tmp_path, "2026-W53")
    assert de == "2026-W52" and "@usina Usina A" in texto and "sem programação" not in texto


def test_a_tela_do_gerar_mostra_os_dias_com_o_feriado_travado(app, logado, tmp_path):
    trab = tmp_path / "trab"
    app.config.update(NEXUS_PCM_TRABALHO=str(trab))
    I.salvar_observacoes(trab, "2026-W52", "@sem programação qui = Véspera de Natal\n10; não\n")
    dados = I.carregar(trab)
    dados["feriados"] = {"gerais": [{"tipo": "NACIONAL", "estado": "TODOS", "data": {"$d": "2026-12-25"},
                                     "feriado": "Natal"}], "municipais": []}
    I.salvar(trab, dados)
    html = logado.get("/t/pcm/gerar?semana=2026-W52").get_data(as_text=True)
    bloco = html.split('class="obs-sec obs-sp"', 1)[1].split("data-sp-res", 1)[0]
    assert 'data-sp-dia="qui"' in bloco and 'aria-pressed="true"' in bloco and 'value="Véspera de Natal"' in bloco
    assert 'data-sp-dia="seg"' in bloco and ">21/12<" in bloco and ">24/12<" in bloco
    assert 'data-sp-dia="sex"' not in bloco and "Feriado nacional · Natal" in bloco      # o Natal, travado
    assert 'data-tipo="sem_prog" data-bruta="@sem programação qui = Véspera de Natal"' in bloco
    assert "1 dia sem programação" in html.replace("</b> ", " ").replace('<b class="gc-num">', "")


def test_o_quadro_diz_o_motivo_na_coluna_do_dia(app, logado, tmp_path, monkeypatch):
    from test_pcm_retiradas_17_12 import _semana_em_curso
    _semana_em_curso(app, tmp_path, monkeypatch, obs="@sem programação sex = Recesso coletivo\n")
    html = logado.get("/t/pcm/quadro?semana=2026-W41").get_data(as_text=True)
    sexta = html.split('data-dia="sex"', 1)[1].split('<section class="q-col"', 1)[0]
    assert "Sem programação · Recesso coletivo" in sexta
    outros = html.split('class="q-quadro"', 1)[1].split('data-dia="sex"', 1)[0]
    assert 'data-dia="seg"' in outros and "Sem programação" not in outros     # só a sexta diz
