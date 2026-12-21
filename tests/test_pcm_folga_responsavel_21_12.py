"""A folga de um responsável (21/12/2026; o programador do PCM: "a opção de excluir dias da programação para todos ou
para um responsável específico [...] às vezes o pessoal tem dias que vai precisar ficar livre"; Levi: "por padrão,
ficaria todos [...] se o cara quiser, ele pode fazer para um responsável específico").

A mesma linha dos dias sem programação, com o nome depois do dia: `@sem programação ter @Marina Souza = Consulta`.
Sem nome (ou `@todos`), vale para todos, como antes. Com nome, o motor tira o dia só das usinas daquele responsável (a
coluna Responsável da programação); as outras equipes programam. Os nomes daqui são inventados."""
import ast
import re
import unicodedata
from datetime import date
from pathlib import Path

from nexus.pcm import observacoes as O
from test_pcm_motor_fim_do_mes import _escalonador, _tarefa

MOTOR = Path(__file__).resolve().parents[1] / "nexus" / "pcm" / "motor" / "programacao_v7.py"
_NOMES = {"_norm_usina", "_norm_resp", "_carregar_pins", "_is_feriado_para_equipe", "relatorio_observacoes",
          "_casa_tarefa", "_resp_de_folga", "_usina_pode_no_dia", "_usina_match", "_conferir_responsaveis_da_folga"}


def _motor(linhas: list[str], responsavel_de: dict | None = None) -> dict:
    """O leitor das observações do motor e as funções que decidem o dia da usina, com estas linhas e este cadastro
    (`responsavel_de`: usina -> responsável)."""
    arvore = ast.parse(MOTOR.read_text(encoding="utf-8"))
    nos = [n for n in arvore.body if (isinstance(n, ast.FunctionDef) and n.name in _NOMES)
           or (isinstance(n, ast.Assign) and any(getattr(a, "id", "") in ("_RE_SEM_PROG",) for a in n.targets))]
    de = responsavel_de or {}
    ns = {"re": re, "unicodedata": unicodedata, "OBSERVACOES_SEMANA": list(enumerate(linhas, 1)), "USINA_DIAS": {},
          "DIAS_SEM_PROGRAMACAO": {}, "RESP_SEM_PROGRAMACAO": {}, "RESP_SEM_PROG_LINHAS": {}, "OBS_ENTENDIDAS": [],
          "OBS_PROBLEMAS": [], "OS_TAREFAS_EXCLUIR": {}, "OS_EXCLUIDAS": set(), "BR_HOLIDAYS_2026": set(),
          "ESTADUAL_FERIADOS": {}, "MAP_RESPONSAVEL": {u.lower(): r for u, r in de.items()},
          "_resolver_responsavel": lambda u: de.get(u, ""), "_mun_dias_bloqueados": lambda u: set()}
    exec(compile(ast.Module(body=nos, type_ignores=[]), str(MOTOR), "exec"), ns)   # noqa: S102 — o código do motor
    ns["pins"] = ns["_carregar_pins"]()
    return ns


def test_o_motor_le_a_folga_do_responsavel_e_o_dia_de_todos_continua():
    ns = _motor(["@sem programação ter, qua @Marina Souza, @Paulo Andrade = Treinamento",
                 "@sem programação qui @todos = Recesso", "@sem programação seg"])
    assert ns["RESP_SEM_PROGRAMACAO"] == {"marina souza": {1: "Treinamento", 2: "Treinamento"},
                                          "paulo andrade": {1: "Treinamento", 2: "Treinamento"}}
    assert ns["DIAS_SEM_PROGRAMACAO"] == {3: "Recesso", 0: ""}                  # @todos é o padrão: todos
    feriado = ns["_is_feriado_para_equipe"]
    assert not feriado(date(2026, 12, 29), "SP Leste 01")                        # a terça não é feriado para a equipe
    assert feriado(date(2026, 12, 31), "SP Leste 01")
    eco = [t for t in ns["OBS_ENTENDIDAS"] if "Marina Souza" in t]
    assert eco and "ter, qua" in eco[0] and "Paulo Andrade" in eco[0] and "Treinamento" in eco[0]


def test_so_as_usinas_do_responsavel_perdem_o_dia():
    ns = _motor(["@sem programação ter @Marina Souza"], {"Usina A": "Marina  SOUZA", "Usina B": "Paulo Andrade"})
    pode = ns["_usina_pode_no_dia"]
    assert not pode("Usina A", 1) and pode("Usina A", 0)                         # caixa e espaço não atrapalham
    assert pode("Usina B", 1) and pode("Usina sem cadastro", 1)


def test_o_motor_reclama_do_responsavel_que_nao_esta_no_cadastro():
    ns = _motor(["@sem programação ter @Fulano Inexistente", "@sem programação qua @Marina Souza"],
                {"Usina A": "Marina Souza"})
    ns["_conferir_responsaveis_da_folga"]()
    assert len(ns["OBS_PROBLEMAS"]) == 1 and ns["OBS_PROBLEMAS"][0][0] == 1
    assert "Fulano Inexistente" in ns["OBS_PROBLEMAS"][0][2] and "cadastro" in ns["OBS_PROBLEMAS"][0][2]


def _escalonador_com_folga(folga: dict, responsavel_de: dict):
    ns = _escalonador(date(2026, 12, 7))                      # semana sem dia 30: sem a regra do fim do mês
    ns["RESP_SEM_PROGRAMACAO"] = folga
    ns["_resolver_responsavel"] = lambda u: responsavel_de.get(u, "")
    return ns


def test_a_usina_do_responsavel_nao_recebe_tarefa_no_dia_da_folga():
    """Uma equipe com a usina de cada responsável: na terça e na quarta só a do outro trabalha; nada some."""
    ns = _escalonador_com_folga({"marina souza": {1: "", 2: ""}}, {"Usina A": "Marina Souza", "Usina B": "Paulo Andrade"})
    tarefas = ([_tarefa(1, "Usina A", n, dur_h=2.0) for n in range(6)]
               + [_tarefa(2, "Usina A", 90, "OUTRA", True, 1.0)]             # a corretiva dela também respeita
               + [_tarefa(3, "Usina B", n, dur_h=2.0) for n in range(6)])
    rows, pend = ns["schedule_team"]("SP Teste", tarefas)
    dias_a = {r["DiaIdx"] for r in rows if r["Ativo (Usina)"] == "Usina A"}
    dias_b = {r["DiaIdx"] for r in rows if r["Ativo (Usina)"] == "Usina B"}
    assert dias_a and not dias_a & {1, 2}
    assert dias_b & {1, 2}                                                   # a outra usina aproveita os dias
    assert {r["OSs ID"] for r in rows} == {1, 2, 3} and not pend              # nada some (tarefa partida = 2 linhas)


def test_a_mpa_noturna_da_usina_tambem_sai_do_dia_da_folga():
    ns = _escalonador_com_folga({"marina souza": {0: "", 1: "", 2: "", 3: ""}}, {"Usina A": "Marina Souza"})
    tarefas = [_tarefa(7, "Usina A", n, cat="MPA", dur_h=1.0) for n in range(3)]
    rows, pend = ns["schedule_team"]("SP Teste", tarefas)
    assert {r["DiaIdx"] for r in rows} == {4} and not pend                   # só a sexta sobrou
    ns = _escalonador_com_folga({"marina souza": dict.fromkeys(range(5), "Férias")}, {"Usina A": "Marina Souza"})
    rows, pend = ns["schedule_team"]("SP Teste", [_tarefa(7, "Usina A", 0, cat="MPA", dur_h=1.0)])
    assert not rows and len(pend) == 1 and "folga" in pend[0]["Motivo"].lower()


def test_o_nexus_le_e_escreve_a_linha_com_responsavel():
    r = O.ler_linha("@sem programação ter, qua @Marina Souza, @Paulo Andrade = Treinamento")
    assert r["tipo"] == "sem_prog" and r["dias"] == ["ter", "qua"] and r["motivo"] == "Treinamento"
    assert r["quem"] == ["Marina Souza", "Paulo Andrade"] and not r["problema"]
    assert O.escrever_regra(r) == "@sem programação ter, qua @Marina Souza, @Paulo Andrade = Treinamento"
    assert O.ler_linha("@sem programação qui")["quem"] == []                 # sem nome: todos
    assert O.ler_linha("@sem programação qui @todos = x")["quem"] == []      # o "@all" do pedido do PCM
    assert O.ler_linha("@sem programação qui @ALL")["quem"] == []
    assert O.escrever_regra({"tipo": "sem_prog", "dias": ["seg"], "motivo": "", "quem": ["Marina Souza"]}) \
        == "@sem programação seg @Marina Souza"


def test_o_dia_de_todos_e_a_folga_ficam_separados():
    texto = ("@sem programação qui = Recesso\n@sem programação ter @Marina Souza = Consulta\n"
             "@sem programação ter @Paulo Andrade = Treinamento\n@sem programação qui @Marina Souza\n")
    assert O.dias_sem_programacao(texto) == {"qui": "Recesso"}               # o Quadro só lista vazia a de todos
    assert O.folgas_de_responsavel(texto) == {"ter": [{"nome": "Marina Souza", "motivo": "Consulta"},
                                                      {"nome": "Paulo Andrade", "motivo": "Treinamento"}]}
    res = O.resumo(O.ler(texto))
    assert res["sem_prog"] == 1 and res["folgas"] == 2                       # 1 dia de todos, 2 responsáveis


def _cadastro(usinas: dict):
    """Um cadastro de teste com a usina e o gestor de contrato dela (o que a AUXILIAR do motor leva)."""
    class _R:
        def __init__(self, n, nome, gestor):
            self.ordem, self.ilegivel, self._v = n, False, {"nome": nome, "gestor_contrato": gestor, "status": "Ativa"}

        def valor(self, campo):
            return self._v.get(campo, "")

    class _Srv:
        def registros(self, livro):
            return [_R(i, u, g) for i, (u, g) in enumerate(usinas.items())] if livro == "usinas" else []

        def titulo_de(self, livro, valor):
            return valor or ""
    return _Srv()


def test_a_tela_do_gerar_oferece_todos_e_os_responsaveis(app, logado, tmp_path):
    from nexus.pcm import insumos as I
    trab = tmp_path / "trab"
    app.config.update(NEXUS_PCM_TRABALHO=str(trab), NEXUS_PCM_CADASTRO_TESTE=_cadastro(
        {"Usina A": "Marina Souza", "Usina B": "Marina Souza", "Usina C": "Paulo Andrade", "Usina D": ""}))
    I.salvar_observacoes(trab, "2026-W53", "@sem programação ter @Marina Souza = Consulta\n@sem programação qui\n")
    html = logado.get("/t/pcm/gerar?semana=2026-W53").get_data(as_text=True)
    bloco = html.split('class="obs-sec obs-sp"', 1)[1].split("data-sp-res", 1)[0]
    ter = bloco.split('data-sp-dia="ter"', 1)[1].split('data-sp-dia="qua"', 1)[0]
    assert 'aria-pressed="true"' in ter and 'value="Consulta"' in ter
    assert 'data-sp-chip="Marina Souza"' in ter and "Folga de 1 responsável" in ter
    assert ">Todos os responsáveis<" in ter                                  # o padrão, sempre à mão
    assert 'value="Marina Souza" disabled>Marina Souza · 2 usinas<' in ter and 'value="Paulo Andrade">Paulo Andrade · 1 usina<' in ter
    qui = bloco.split('data-sp-dia="qui"', 1)[1].split('data-sp-dia="sex"', 1)[0]
    assert "Sem programação" in qui and "data-sp-chip=" not in qui           # sem nome: todos
    plano = html.replace("</b> ", " ").replace('<b class="gc-num">', "")
    assert "1 dia sem programação" in plano and "1 responsável com folga" in plano


def test_o_quadro_diz_quem_esta_de_folga_no_dia(app, logado, tmp_path, monkeypatch):
    from test_pcm_retiradas_17_12 import _semana_em_curso
    _semana_em_curso(app, tmp_path, monkeypatch, obs="@sem programação seg @Marina Souza = Consulta\n")
    html = logado.get("/t/pcm/quadro?semana=2026-W41").get_data(as_text=True)
    seg = html.split('data-dia="seg"', 1)[1].split('<section class="q-col"', 1)[0]
    assert "Folga · Marina Souza (Consulta)" in seg and "Sem programação ·" not in seg
    assert html.count("Folga · Marina Souza") == 1                            # só a segunda diz
