"""As contas da Minha equipe (Levi, 30/11/2026): o recorte pela usina, as horas, as pausadas, as rondas pela falta, o
backlog e as pendencias. Tudo puro: o `hoje` e os ligadores entram de fora."""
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


def test_as_horas_por_estado():
    rows = [{"status_bd": "Finalizada", "duracao": "2,0"}, {"status_bd": "Finalizada", "duracao": 3.5},
            {"status_bd": "Pausada", "duracao": 4.0}, {"status_bd": "Não iniciada", "duracao": 1.5},
            {"status_bd": "Em progresso", "duracao": 2.0}]
    h = M.horas(rows)
    assert (h["programadas"], h["abertas"], h["pausadas"], h["finalizadas"]) == (13.0, 3.5, 4.0, 5.5)
    assert h["n_abertas"] == 2 and h["n_pausadas"] == 1 and h["n_finalizadas"] == 2
    assert h["n_programadas"] == 5 and h["n_nao_iniciadas"] == 1 and h["n_em_progresso"] == 1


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


def test_pendencias_atrasadas_e_em_verificacao():
    usinas = [{"usina_id": 1, "usina": "Altair", "manutencao": {"todas_atrasadas": [
        {"os": "10", "wid": 1, "dias": 12, "tipo": "preventiva"}]}}]
    ver = [{"os": "11", "usina": "Altair", "titulo": "t", "tecnico": "Ana", "espera_d": 3},
           {"os": "12", "usina": "Outra", "titulo": "t", "tecnico": "Ana", "espera_d": 9}]
    p = M.pendencias(usinas, ver)
    assert [(x["os"], x["situacao"], x["dias"]) for x in p] == [("10", "Atrasada", 12), ("11", "Em verificação", 3)]
    assert p[0]["texto"] == "programada há 12 dias e não feita"
    assert p[1]["texto"] == "em verificação: esperando concluir" and p[1]["usina_id"] == 1


def test_equipes_juntam_quadro_e_cadastro_sem_repetir():
    rows = [{"cluster": "SP Norte 01"}, {"cluster": ""}, {"cluster": "Álamo"}]
    usinas = [{"equipe": "SP Norte 01"}, {"equipe": "Sem equipe"}, {"equipe": "Beta"}]
    assert M.equipes(rows, usinas) == ["Álamo", "Beta", "SP Norte 01"]


def test_usinas_do_responsavel():
    us = [{"responsavel": "A", "usina_id": 1}, {"responsavel": "B", "usina_id": 2}]
    assert M.usinas_do_responsavel(us, "A") == [us[0]]
