"""O SLA de religamento no PR expurgado de quem não tem a conta do relatório (02/12/2026; `kpi_mes.sla_pela_media` e
`relatorio_conta.horas_que_saem`).

Levi, 02/12/2026: "como ficou o expurgo? ele não tá lendo os PRs passados? quando é dentro do SLA não deve entrar no
baixo PR". A Thopen (Visão gerencial) e o histórico das BDs saíam com o PR expurgado igual ao PR (ou vazio); agora a
parada no prazo e a da rede saem da conta pela geração média da usina. Tudo inventado (o repositório é público)."""
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

from nexus.comando import kpi_mes as KM
from nexus.comando import relatorio_conta as C
from nexus.comando import relatorio_kpi as RK

BRT = timezone(timedelta(hours=-3))


def _i(c):
    return KM.CAB.index(c)


def _linha(uid, mes, pr, prod, fonte=KM.FONTE_CONTA, pr_exp=None, cliente="Thopen"):
    l = [""] * len(KM.CAB)
    l[_i("kpi_id")], l[_i("data_id_mes")], l[_i("usina_id")] = f"{uid}-{mes}", int(f"{mes}01"), uid
    l[_i("cliente")], l[_i("pr_pct")], l[_i("prod_kwh")], l[_i("fonte")] = cliente, pr, prod, fonte
    l[_i("pr_exp_pct")] = pr if pr_exp is None else pr_exp
    return l


def _parada(uid, ini, fim, corte="sem", peso=1.0, rede=False):
    a, b = datetime.fromisoformat(ini), datetime.fromisoformat(fim)
    return {"usina_id": uid, "inicio": a, "fim": b, "fim_conta": b, "peso": peso, "rede": rede,
            "corte": None if corte == "sem" else (a if corte == "inicio" else datetime.fromisoformat(corte))}


def test_as_horas_que_saem_se_dividem_no_corte_do_prazo():
    fora = _parada(2, "2026-10-05T08:00", "2026-10-05T16:00", corte="2026-10-05T10:00", peso=0.5)
    h = C.horas_que_saem([fora], 2026, 10, date(2026, 10, 31))
    assert h["sai"] == 1.0 and h["contra"] == 3.0 and h["dias"] == 31          # 2 h no prazo e 6 h depois, à metade
    rede = _parada(2, "2026-10-06T05:00", "2026-10-06T20:00", corte="inicio", rede=True)
    assert C.horas_que_saem([rede], 2026, 10, date(2026, 10, 31))["sai"] == 12.0  # a rede sai inteira, só as horas de sol
    noite = _parada(2, "2026-10-07T20:00", "2026-10-07T23:00")
    assert C.horas_que_saem([noite], 2026, 10, date(2026, 10, 31))["sai"] == 0.0
    assert C.horas_que_saem([fora], 2026, 10, date(2026, 10, 10))["dias"] == 10   # o mês em curso: até ontem


def test_a_parada_no_prazo_sai_do_pr_da_thopen_pela_geracao_media():
    p = _parada(2, "2026-10-05T08:00", "2026-10-05T14:00")                      # no prazo: 6 h de sol saem
    todas = [_linha(2, "202610", 80.0, 3720.0),
             _linha(1, "202610", 70.0, 5000.0, fonte=RK.FONTE_KPI, pr_exp=72.0, cliente="Athon")]
    assert KM.sla_pela_media(todas, [p], date(2026, 10, 31)) == 1
    assert todas[0][_i("pr_exp_pct")] == round(80.0 * (1 + 6 / (12 * 31)), 2)  # 81,29
    assert todas[1][_i("pr_exp_pct")] == 72.0                                   # a da conta do relatório não muda
    assert round(p["e_exp_mwh"], 4) == round(6 * 3720.0 / (12 * 31) / 1000, 4) and p["e_contra_mwh"] == 0


def test_o_mes_sem_registro_de_parada_fica_vazio_e_o_coberto_sem_parada_repete_o_pr():
    p = _parada(2, "2026-10-05T08:00", "2026-10-05T14:00")
    todas = [_linha(2, "202609", 75.0, 3000.0, fonte=KM.FONTE_HIST, pr_exp=""),   # antes da 1ª parada da usina
             _linha(2, "202611", 78.0, 3000.0, fonte=KM.FONTE_HIST, pr_exp="")]   # depois, sem parada no mês
    KM.sla_pela_media(todas, [p], date(2026, 11, 30))
    assert todas[0][_i("pr_exp_pct")] == "" and todas[1][_i("pr_exp_pct")] == 78.0


def test_a_decisao_que_poe_a_culpa_na_grid_desfaz_o_expurgo_mesmo_no_mes_congelado():
    """Refeito a cada volta: o PR expurgado gravado antes (90) não fica quando a parada passa a contar inteira."""
    p = _parada(2, "2026-10-05T08:00", "2026-10-05T14:00", corte="inicio")       # "sim": tudo conta contra a Grid
    todas = [_linha(2, "202610", 80.0, 3720.0, pr_exp=90.0)]
    assert KM.sla_pela_media(todas, [p], date(2026, 11, 30)) == 0
    assert todas[0][_i("pr_exp_pct")] == 80.0 and round(p["e_contra_mwh"] * 1000, 1) == 60.0


def test_acima_de_100_conta():
    # 14/12/2026: o PR expurgado acima de 100% conta (antes ficava o PR); a sinalização vem do PR da linha
    p = _parada(2, "2026-10-01T06:00", "2026-10-20T18:00", rede=True)
    todas = [_linha(2, "202610", 90.0, 1000.0)]
    KM.sla_pela_media(todas, [p], date(2026, 10, 31))
    assert todas[0][_i("pr_exp_pct")] > 100.0


def test_a_disponibilidade_da_thopen_na_janela_do_cliente():
    # uma parada das 06 às 12 sem decisão: na janela 07:30–17:30 contam 4,5 h na bruta e nada na expurgada
    p = _parada(2, "2026-10-05T06:00", "2026-10-05T12:00")
    todas = [_linha(2, "202610", 80.0, 3720.0)]
    todas[0][_i("cliente")] = "Thopen"
    KM.sla_pela_media(todas, [p], date(2026, 10, 31))
    assert todas[0][_i("disp_pct")] == round((1 - 4.5 / 310) * 100, 2) and todas[0][_i("disp_exp_pct")] == 100.0


def test_a_volta_grava_o_pr_expurgado_e_a_energia_na_parada(monkeypatch):
    agora = datetime(2026, 11, 27, 10, 0, tzinfo=BRT)
    g = {"clientes": [{"cliente": "Thopen", "usinas": [
        {"uid": 2, "usina": "Beta", "mwp": 1.0, "meses": {"2026-10": {"pr": 80.0, "disp": 97.0, "prod_kwh": 3720.0}},
         "com_expurgo": {"2026-10": {"pr": 80.0, "disp": 98.0}}}]}]}
    p = _parada(2, "2026-10-05T08:00", "2026-10-05T14:00")
    p.update(parada_id="cos-1-ufv", fonte="cos", equipamento="ufv", classe="queda", situacao="no_prazo", prazo_h=2.0,
             prazo_fim=None, em_analise=False, pot_kwp=1000.0)
    conta = {"linhas": [], "paradas": [p], "rel": {}, "paradas_linhas": ["velha"],
             "cliente_de": lambda uid: ("thopen", "Thopen", "Beta"), "agora": agora.replace(tzinfo=None)}
    gravado, paradas = [], []
    monkeypatch.setattr(KM.livros, "atualizado_em", lambda base, s, livro: None)
    monkeypatch.setattr(KM.livros, "ler", lambda base, s, livro, aba: [])
    monkeypatch.setattr(KM.livros, "publicar", lambda livro, nome, tabelas, **k: gravado.append(tabelas) or {"ok": True})
    monkeypatch.setattr(RK, "publicar_paradas", lambda base, token, s, linhas, ag: paradas.append(linhas) or {"ok": True})
    r = KM.publicar({"GRIDCO_SQL_TOKEN": "t"}, g, sessao=SimpleNamespace(), agora=agora, geracao=[], relatorio=conta)
    assert r["relatorio"]["sla_pela_media"] == 1
    cab, ls = gravado[0][KM.ABA]
    linha = dict(zip(cab, ls[0]))
    assert linha["pr_pct"] == 80.0 and linha["pr_exp_pct"] == round(80.0 * (1 + 6 / (12 * 31)), 2)
    l = dict(zip(RK.CAB_PARADA, paradas[0][0]))                                   # o retrato refeito, com a energia
    assert l["energia_expurgada_kwh"] == round(6 * 3720.0 / (12 * 31)) and l["cliente"] == "Thopen"
