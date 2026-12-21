# -*- coding: utf-8 -*-
"""A União 1 e 2 (Levi, 21/12/2026, Base › Metas e equipamentos): "Tinha esse da União 1 e 2, que estava escrito 0
inversores na estrutura. Aí eu tive que ligar uma chave, escolhi União [...] Qual o sentido disso?"

O caso, no banco: em 10/12 o Levi desligou a chave UNI, e o Desligar deixou os 12 inversores que chegavam por ela SEM
chave. A "União 1 e 2" ficou sendo a única chave da usina e dizia "0 inversores na estrutura" (era verdade no banco),
enquanto a tabela, pela regra de 17/11 (com uma chave só, o inversor sem chave entra nela no rascunho), mostrava os 12
na "União 1 e 2". Só o Salvar das 14:14 de 21/12 gravou. Ligar a "União" da aba antiga (nome parecido, 12 inv. NA ABA)
não ligava inversor nenhum: era uma 2ª chave, com 0.

A regra agora mora no servidor: a usina que fica com UMA chave (ao desligar outra, ou ao ligar a primeira) põe nela os
inversores sem chave, já gravados. Com duas ou mais, a escolha segue da pessoa, e a faixa "Faltam" diz quantos estão
sem chave."""
from nexus.cadastro import estrutura_usina as E
from nexus.cadastro import telas_equipamentos as T
from test_base_equipamentos import BASE, _editor, _estado, banco, cfg  # noqa: F401 — as fixtures


def _inv(banco):
    return {i["nome"]: i for i in _estado(banco)["inv"]}


def test_desligar_a_chave_com_uma_so_que_fica_passa_os_inversores_para_ela(cfg, banco):
    uni = E.ligar_supervisorio(1, "UNI", cfg, BASE, banco)["supervisorio_id"]
    uniao = E.ligar_supervisorio(1, "União 1 e 2", cfg, BASE, banco)["supervisorio_id"]
    E.salvar_usina(1, {"inversores": [
        {"nome": "Inversor 1.1", "chave": uni, "equipamento_supervisorio": "UNI_Inv_1.1"},
        {"nome": "Inversor 1.2", "chave": uni, "equipamento_supervisorio": "UNI_Inv_1.2"}]},
        E.selo(_editor(cfg, banco, 1)), cfg, BASE, banco)
    r = E.desligar_supervisorio(uni, 1, cfg, BASE, banco)
    assert r["inversores_sem_chave"] == 0 and r["passaram_para"] == "União 1 e 2" and r["passaram"] == 2
    inv = _inv(banco)
    # na chave que ficou, gravados, e sem o nome da fonte desligada (o "UNI_Inv_1.1" não liga a nada na fonte nova)
    assert {i["supervisorio_id"] for i in inv.values()} == {uniao}
    assert {i["equipamento_supervisorio"] or "" for i in inv.values()} == {""}
    # o que a tela conta é o que o banco tem: a chave da usina com os 2, nenhum sem chave
    u = _editor(cfg, banco, 1)
    assert E.resumo(u)["sem_chave"] == 0
    assert "2 inversor(es) passaram para a chave União 1 e 2" in r["log"]


def test_desligar_com_duas_que_ficam_deixa_a_escolha_para_a_pessoa(cfg, banco):
    a = E.ligar_supervisorio(1, "Altair 1", cfg, BASE, banco)["supervisorio_id"]
    E.ligar_supervisorio(1, "Altair 2", cfg, BASE, banco)
    E.ligar_supervisorio(1, "Altair 3", cfg, BASE, banco)
    E.salvar_usina(1, {"inversores": [{"nome": "Inversor 1.1", "chave": a}]}, E.selo(_editor(cfg, banco, 1)), cfg,
                   BASE, banco)
    r = E.desligar_supervisorio(a, 1, cfg, BASE, banco)
    assert r["inversores_sem_chave"] == 1 and r["passaram"] == 0 and r["passaram_para"] == ""
    assert _inv(banco)["Inversor 1.1"]["supervisorio_id"] is None


def test_desligar_a_ultima_chave_deixa_sem_chave_como_antes(cfg, banco):
    s = E.ligar_supervisorio(1, "Brodowski 1 (90)", cfg, BASE, banco)["supervisorio_id"]
    E.salvar_usina(1, {"inversores": [{"nome": "Inversor 1.1", "chave": s}]}, E.selo(_editor(cfg, banco, 1)), cfg,
                   BASE, banco)
    r = E.desligar_supervisorio(s, 1, cfg, BASE, banco)
    assert r["inversores_sem_chave"] == 1 and r["passaram"] == 0
    assert _inv(banco)["Inversor 1.1"]["supervisorio_id"] is None


def test_ligar_a_primeira_chave_poe_nela_os_inversores_sem_chave(cfg, banco):
    """O caso da Rio do Peixe I e II (17/11/2026): os inversores nasceram antes da chave."""
    s = E.ligar_supervisorio(1, "Rio do Peixe", cfg, BASE, banco)["supervisorio_id"]
    E.salvar_usina(1, {"inversores": [{"nome": "Inversor 1.1", "chave": s}, {"nome": "Inversor 1.2", "chave": s}]},
                   E.selo(_editor(cfg, banco, 1)), cfg, BASE, banco)
    E.desligar_supervisorio(s, 1, cfg, BASE, banco)                      # a usina fica sem chave nenhuma
    r = E.ligar_supervisorio(1, "Rio do Peixe I e II", cfg, BASE, banco)
    assert r["passaram"] == 2 and r["passaram_para"] == "Rio do Peixe I e II"
    assert {i["supervisorio_id"] for i in _inv(banco).values()} == {r["supervisorio_id"]}


def test_ligar_uma_segunda_chave_nao_mexe_nos_inversores(cfg, banco):
    s = E.ligar_supervisorio(1, "União 1 e 2", cfg, BASE, banco)["supervisorio_id"]
    E.salvar_usina(1, {"inversores": [{"nome": "Inversor 1.1", "chave": s}]}, E.selo(_editor(cfg, banco, 1)), cfg,
                   BASE, banco)
    r = E.ligar_supervisorio(1, "União", cfg, BASE, banco)
    assert r["novo"] and r["passaram"] == 0
    assert _inv(banco)["Inversor 1.1"]["supervisorio_id"] == s


def test_a_faixa_diz_quantos_inversores_estao_sem_chave():
    x = {"id": 7, "kwp": 1000.0, "pot": "fecha", "fracttal": ["Thopen - X - SP"],
         "resumo": {"chaves": 2, "inversores": 12, "kwp_inversores": 1000.0, "sem_chave": 12}}
    falt = T.faltas_da_usina(x, {"fontes": [{"luz": "ok"}]})
    assert falt == [{"texto": "12 inversores sem chave do supervisório: escolha a Usina Supervisório deles na estrutura "
                              "e salve", "onde": "passo-estrutura", "tom": "critico"}]
    x["resumo"]["sem_chave"] = 1
    assert T.faltas_da_usina(x, {"fontes": [{"luz": "ok"}]})[0]["texto"].startswith("1 inversor sem chave do supervisório")
    x["resumo"]["sem_chave"] = 0
    assert T.faltas_da_usina(x, {"fontes": [{"luz": "ok"}]}) == []
