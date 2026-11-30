"""Os chamados em aberto da Visão do gestor (30/11/2026), puro: por usina, o mais antigo primeiro, com "Aberto há" e
"Atualizado" (a última observação do OS Creator; sem ela, a abertura). Usinas e OS inventadas."""
from datetime import date

from nexus.campo import visao_gestor as G

HOJE = date(2026, 12, 2)


def _u(uid, nome, lista, cliente="Cliente Fictício", equipe="Equipe Norte", verificacao=0):
    return {"usina_id": uid, "usina": nome, "cliente": cliente, "equipe": equipe,
            "chamados": {"lista": lista, "verificacao": verificacao}}


def _c(os_, dias, ativo="Inversor 1", situacao="aberto", status="Aguardando fabricante"):
    return {"os": os_, "ativo": ativo, "equip": ativo + " marca", "situacao": situacao, "status": status, "dias": dias}


def test_atualizado_pela_ultima_observacao():
    r = G.chamados([_u(1, "Usina Alfa", [_c(100, 30)])], {"100": "2026-11-27T10:00:00"}, HOJE)
    it = r["grupos"][0]["itens"][0]
    assert it["aberto_ha"] == 30 and it["atualizado_ha"] == 5 and it["atualizado_cor"] == ""
    assert it["equipamento"] == "Inversor 1" and it["status"] == "Aguardando fabricante"
    g = r["grupos"][0]
    assert (g["usina"], g["cliente"], g["equipe"]) == ("Usina Alfa", "Cliente Fictício", "Equipe Norte")


def test_sem_observacao_vale_a_abertura():
    r = G.chamados([_u(1, "Usina Alfa", [_c(100, 8)])], {}, HOJE)
    it = r["grupos"][0]["itens"][0]
    assert it["atualizado_ha"] == it["aberto_ha"] == 8 and it["atualizado_cor"] == ""


def test_dez_dias_sem_atualizacao_fica_vermelho():
    r = G.chamados([_u(1, "Usina Alfa", [_c(100, 40), _c(101, 40), _c(102, 12)])],
                   {"100": "2026-11-22T08:00:00", "101": "2026-11-23T08:00:00"}, HOJE)
    por_os = {i["os"]: i for i in r["grupos"][0]["itens"]}
    assert por_os[100]["atualizado_ha"] == 10 and por_os[100]["atualizado_cor"] == "critico"
    assert por_os[101]["atualizado_ha"] == 9 and por_os[101]["atualizado_cor"] == ""
    assert por_os[102]["atualizado_cor"] == "critico"          # sem observação: vale a abertura (12)
    assert r["sem_atualizacao_10"] == 2


def test_o_mais_antigo_primeiro():
    usinas = [_u(1, "Usina Alfa", [_c(1, 5), _c(2, 20)]), _u(2, "Usina Beta", [_c(3, 60)]),
              _u(3, "Usina Gama", [_c(4, 9, situacao="verificacao"), _c(5, 1, situacao="concluido")])]
    r = G.chamados(usinas, {}, HOJE)
    assert [g["usina"] for g in r["grupos"]] == ["Usina Beta", "Usina Alfa"]       # Gama não tem aberto
    assert [i["os"] for i in r["grupos"][1]["itens"]] == [2, 1]
    assert (r["n"], r["n_usinas"]) == (3, 2)
