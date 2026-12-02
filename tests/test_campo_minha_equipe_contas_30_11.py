"""As contas da Minha equipe (Levi, 30/11/2026): o recorte pela usina, as pausadas, as rondas pela falta e o backlog.
Tudo puro: o `hoje` e os ligadores entram de fora. As horas e as pendências saíram na rodada 3 (01/12/2026); as Tarefas
atrasadas e as rondas de cada técnico estão em test_campo_minha_equipe_rodada3_01_12."""
from datetime import date, timedelta

from nexus.campo import minha_equipe as M

HOJE = date(2026, 11, 30)


def _usina_de(mapa):
    return lambda t, c: mapa.get(c)


def test_o_recorte_e_pela_usina_e_nao_pela_equipe():
    sem = {"semana": "x", "rows": [
        {"usina": "Thopen - Altair - SP", "codigo": "A1", "cluster": "", "resp_os": "Ana"},
        {"usina": "Thopen - Outra - SP", "codigo": "B1", "cluster": "SP Norte 01"}], "pendentes": []}
    novo, fora = M.recortar_semana(sem, {1}, _usina_de({"A1": 1, "B1": 2}), lambda n: 7 if n == "Ana" else None)
    assert [r["codigo"] for r in novo["rows"]] == ["A1"]
    assert novo["rows"][0]["_uid"] == 1 and novo["rows"][0]["_tid"] == 7
    assert fora == 0 and len(sem["rows"]) == 2  # a original fica como estava


def test_a_linha_sem_usina_do_cadastro_fica_fora_e_e_contada():
    sem = {"rows": [{"usina": "Z", "codigo": "Z1"}, {"usina": "A", "codigo": "A1"}], "pendentes": []}
    novo, fora = M.recortar_semana(sem, {1}, _usina_de({"A1": 1}), lambda n: None)
    assert [r["codigo"] for r in novo["rows"]] == ["A1"]
    assert fora == 1


def test_pausadas_juntam_quadro_e_paradas_uma_vez_por_os():
    usinas = [{"usina_id": 1, "usina": "Altair", "manutencao": {"todas_paradas": [
        {"os": "19533", "wid": 1, "desde": HOJE - timedelta(days=2), "motivo": "aguardando peça", "quem": "Bia"}]}}]
    rows = [{"os_id": "19533", "tarefa": "Limpeza", "status_bd": "Pausada", "_uid": 1, "resp_os": "Ana"},
            {"os_id": "20000", "tarefa": "Poda", "status_bd": "Pausada", "_uid": 1, "resp_os": "Caio"}]
    p = M.pausadas(rows, usinas, HOJE)
    assert [x["os"] for x in p] == ["19533", "20000"]
    assert p[0]["motivo"].startswith("aguardando peça") and p[0]["dias"] == 2 and p[0]["tecnico"] == "Ana"
    assert p[1]["motivo"] == "pausada no Fracttal" and p[1]["dias"] is None and p[1]["usina"] == "Altair"


def test_rondas_pela_falta():
    def u(i, tipo, dias):
        return {"usina_id": i, "usina": f"U{i}", "ronda": {"tipo": tipo, "dias": dias}}
    usinas = [u(1, "em_dia", 2), u(2, "sem_dado", 999), u(3, "sem_ronda", 11), u(4, "nunca", 999)]
    usinas[1]["ronda"] = {}
    r = M.rondas_pela_falta(usinas)
    assert [x["situacao"] if x["situacao"] in ("nunca", "sem_dado") else x["dias"] for x in r] == [
        "nunca", 11, 2, "sem_dado"]


def test_backlog_so_das_usinas_dele():
    itens = [{"os": "1", "usina": "F1", "dias": 5}, {"os": "2", "usina": "F9", "dias": 9},
             {"os": "3", "usina": "F1", "dias": 30}]
    b = M.backlog(itens, {1}, lambda n: {"F1": 1, "F9": 9}.get(n))
    assert [x["os"] for x in b] == ["3", "1"]


def test_equipes_juntam_quadro_e_cadastro_sem_repetir():
    rows = [{"cluster": "SP Norte 01"}, {"cluster": ""}, {"cluster": "Álamo"}]
    usinas = [{"equipe": "SP Norte 01"}, {"equipe": "Sem equipe"}, {"equipe": "Beta"}]
    assert M.equipes(rows, usinas) == ["Álamo", "Beta", "SP Norte 01"]


def test_usinas_do_responsavel():
    us = [{"responsavel": "A", "usina_id": 1}, {"responsavel": "B", "usina_id": 2}]
    assert M.usinas_do_responsavel(us, "A") == [us[0]]
