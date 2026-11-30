"""O raio-x por usina da Visão do gestor (30/11/2026), puro: PR contra o previsto, OS, zeladoria pela nota e os dois
alertas do Levi (ofensor sem OS que mapeie; campo sem executar). Usinas inventadas."""
from datetime import date

from nexus.campo import manutencao as M
from nexus.campo import visao_gestor as G
from nexus.dados import fatos as D


def _u(uid, pr=71.2, prev=79.0, tipos=("preventiva",), atras=0, suj=None, veg=None, nome=None):
    return {"usina_id": uid, "usina": nome or f"Usina {uid}", "cliente": "Cliente Fictício", "equipe": "Equipe A",
            "gestor": "Fulana Fictícia", "meta": {"pr": pr, "pr_meta": prev},
            "manutencao": {"os_abertas": len(tipos), "atrasadas_os": atras, "tipos_abertos": list(tipos)},
            "limpeza": {"sujidade": suj, "vegetacao": veg}}


def _l(u):
    return G.raio_x([u])["linhas"][0]


def test_pr_baixo_sem_os_que_mapeia_e_ofensor():
    l = _l(_u(1, tipos=["preventiva"]))
    assert (l["pr_baixo"], l["alerta"]) == (True, "ofensor")


def test_religamento_aberto_mapeia():
    assert _l(_u(1, tipos=["religamento_remoto"]))["alerta"] == ""


def test_cinco_os_atrasadas_e_campo():
    assert _l(_u(1, tipos=["corretiva"], atras=5))["alerta"] == "campo"
    assert _l(_u(1, tipos=["corretiva"], atras=4))["alerta"] == ""


def test_sem_pr_ou_sem_previsto_fica_fora_dos_alertas():
    for u in (_u(1, pr=None), _u(2, prev=None)):
        l = _l(u)
        assert (l["alerta"], l["sem_dado"], l["pr_baixo"]) == ("", True, None)


def test_cor_da_nota():
    assert [G.cor_da_nota(n) for n in (1, 2, 3, 5, None)] == ["ok", "alerta", "critico", "critico", "neutro"]
    l = _l(_u(1, suj=2, veg=4))
    assert (l["sujidade_cor"], l["vegetacao_cor"]) == ("alerta", "critico")


def test_a_ordem_do_raio_x():
    r = G.raio_x([_u(1, pr=None, nome="Sem dado"), _u(2, pr=85, prev=80, nome="Na meta"),
                  _u(3, pr=75, prev=80, nome="Pouco"), _u(4, pr=60, prev=80, nome="Muito")])
    assert [l["usina"] for l in r["linhas"]] == ["Muito", "Pouco", "Na meta", "Sem dado"]
    assert (r["n_pr_baixo"], r["n_ofensor"], r["n_campo"]) == (2, 2, 0)


def test_tipos_abertos_na_manutencao():
    def t(tid, os_, tipo, estado="nao_iniciada", status="em_processo"):
        return {"fracttal_tarefa_id": tid, "os": os_, "fracttal_os_id": 50000 + os_, "tarefa_chave": D.tarefa_chave("x"),
                "codigo_ativo": "THPN-ALT100-INVR1", "usina_id": 1, "data_id_programada": 20261020, "data_id_fim": None,
                "tipo_tarefa": tipo, "status_os": status, "estado_tarefa": estado, "do_backoffice": 0}
    r = M.tarefas_por_usina([t(1, 100, "preventiva"), t(2, 101, "corretiva"), t(3, 102, "religamento", "finalizada")],
                            [], set(), date(2026, 10, 21))[1]
    assert r["tipos_abertos"] == ["corretiva", "preventiva"]
    assert M._vazio()["tipos_abertos"] == []


def test_ofensor_e_campo_juntos():
    r = G.raio_x([_u(1, tipos=["preventiva"], atras=6)])
    l = r["linhas"][0]
    assert (l["alertas"], l["alerta"]) == (["ofensor", "campo"], "ofensor")
    assert (r["n_ofensor"], r["n_campo"]) == (1, 1)


def test_pr_igual_ao_previsto_nao_e_baixo_e_previsto_zero_e_sem_dado():
    assert _l(_u(1, pr=79.0, prev=79.0))["pr_baixo"] is False
    l = _l(_u(2, pr=70.0, prev=0))
    assert (l["sem_dado"], l["alertas"]) == (True, [])


def test_os_em_verificacao_nao_entra_nos_tipos_abertos():
    t = {"fracttal_tarefa_id": 1, "os": 100, "fracttal_os_id": 50100, "tarefa_chave": D.tarefa_chave("x"),
         "codigo_ativo": "THPN-ALT100-INVR1", "usina_id": 1, "data_id_programada": 20261020, "data_id_fim": 20261020,
         "tipo_tarefa": "corretiva", "status_os": "em_verificacao", "estado_tarefa": "finalizada", "do_backoffice": 0}
    r = M.tarefas_por_usina([t], [], set(), date(2026, 10, 21))[1]
    assert (r["os_abertas"], r["tipos_abertos"]) == (1, [])
