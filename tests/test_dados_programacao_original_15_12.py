"""A programação ORIGINAL de cada semana e as atividades fora do plano (15/12/2026, `nexus/dados/programacao_original.py`).

O pedido: comparar o plano original da semana com as extras, as reprogramações e a execução; o `fato_programacao` é foto
(a reprogramação troca as linhas) e deixa as `foraDoPlano` fora. Nomes de mentira (repositório público)."""
from datetime import datetime, timedelta, timezone

from nexus.dados import programacao as P
from nexus.dados import programacao_original as O

BRT = timezone(timedelta(hours=-3))


class Lig:
    def usina(self, nome, codigo):
        return (7, "de-para do Fracttal") if nome else (None, "sem ligação")

    def equipe(self, cluster):
        return 3 if cluster else None


def _linha(os_, dia, h, tarefa="Limpeza", fora=False, **k):
    r = {"os_id": os_, "codigo": "ABC-UFV100-INV1", "tarefa": tarefa, "dia": dia, "h_ini": h, "h_fim": "10:00",
         "usina": "Cliente - Usina 1 - SP", "cluster": "SP 01", "resp_os": "Fulano de Tal", "responsavel": "Beltrano",
         "duracao": 1.5, "desloc": 0.5, "status": "Finalizados" if fora else "Não Iniciada", "statusPai": "Em processo",
         "tipo": "Corretiva", "dataCriacao": "2026-12-01T08:00:00", "dataFinal": "2026-12-15T10:00:00",
         "tempo_total_s": 5400, **k}
    if fora:
        r["foraDoPlano"] = True
    return r


def _dados(rows, week="2026-W51"):
    return {"semanas": [{"week": week, "dates": {"seg": "14/12", "ter": "15/12"}, "geradaEm": "2026-12-11T18:00:00",
                         "rows": rows}]}


PESSOA = {"fulano de tal": [11]}


def _orig(rows, agora_comecou=False, **k):
    return O.fato_original(_dados(rows), Lig(), PESSOA, None, versao_em="2026-12-11T18:00:00",
                           regra=O.REGRA_ANTES, fechada=agora_comecou, lido_em="2026-12-11T18:05:00", **k)[0]


def test_a_original_tem_o_mesmo_id_do_fato_programacao_e_so_o_plano():
    rows = [_linha("100", "Segunda-feira", "08:00"), _linha("101", "Terça-feira", "09:00", fora=True)]
    orig = _orig(rows)
    atual, _ = P.fato_programacao(_dados(rows), Lig(), PESSOA, None, "x")
    assert len(orig) == 1 and len(atual) == 1
    c = O.CAB_ORIGINAL
    assert orig[0][c.index("programacao_id")] == atual[0][P.CAB_PROGRAMACAO.index("programacao_id")]
    assert orig[0][c.index("versao_regra")] == O.REGRA_ANTES and orig[0][c.index("fechada")] == 0
    assert "status_execucao" not in c and "status_os" not in c
    assert orig[0][c.index("pessoa_id_tecnico")] is None or isinstance(orig[0][c.index("pessoa_id_tecnico")], int)


def test_fora_do_plano_so_as_extras_com_as_chaves():
    rows = [_linha("100", "Segunda-feira", "08:00"), _linha("101", "Terça-feira", "09:00", fora=True)]
    linhas, rel = O.fato_fora_do_plano(_dados(rows), Lig(), PESSOA, None, "2026-12-15T11:00:00")
    assert len(linhas) == 1 and rel["linhas"] == 1
    l = dict(zip(O.CAB_FORA, linhas[0]))
    assert l["os"] == 101 and l["data_id_semana"] == 20261214 and l["data_id_execucao"] == 20261215
    assert l["usina_id"] == 7 and l["equipe_id"] == 3 and l["duracao_min"] == 90 and l["tempo_total_min"] == 90
    assert l["status_execucao"] == "finalizada" and l["tarefa_chave"] and l["hora_fim"] == "10:00"
    # nenhum nome em claro em coluna nenhuma
    assert not any(isinstance(v, str) and ("Fulano" in v or "Beltrano" in v) for v in linhas[0])


def _sem(l):
    return l[O.CAB_ORIGINAL.index("data_id_semana")]


def test_antes_da_segunda_a_provisoria_troca_e_depois_fecha_sem_trocar():
    v1 = _orig([_linha("100", "Segunda-feira", "08:00")])
    sexta = datetime(2026, 12, 11, 18, 0, tzinfo=BRT)
    banco = O.mesclar_original([], v1, sexta)
    assert len(banco) == 1 and banco[0][O.CAB_ORIGINAL.index("fechada")] == 0
    # republicada no sábado: troca a provisória
    v2 = _orig([_linha("100", "Segunda-feira", "08:00"), _linha("102", "Terça-feira", "08:00")])
    banco = O.mesclar_original(banco, v2, datetime(2026, 12, 12, 10, 0, tzinfo=BRT))
    assert len(banco) == 2
    # segunda: a reprogramação do painel já mudou o arquivo, mas a original fecha com a de sábado
    v3 = _orig([_linha("100", "Quarta-feira", "08:00")])
    banco = O.mesclar_original(banco, v3, datetime(2026, 12, 14, 7, 0, tzinfo=BRT))
    assert len(banco) == 2 and all(l[O.CAB_ORIGINAL.index("fechada")] == 1 for l in banco)
    # fechada não muda mais
    assert O.mesclar_original(banco, v3, datetime(2026, 12, 16, 7, 0, tzinfo=BRT)) == banco


def test_publicada_depois_de_comecar_entra_fechada_com_a_regra():
    v = _orig([_linha("100", "Segunda-feira", "08:00")])
    banco = O.mesclar_original([], v, datetime(2026, 12, 15, 9, 0, tzinfo=BRT))
    assert banco[0][O.CAB_ORIGINAL.index("fechada")] == 1
    assert banco[0][O.CAB_ORIGINAL.index("versao_regra")] == O.REGRA_ATRASADA


def test_semana_so_do_banco_fica_e_o_banco_em_dicionario_volta_no_tipo():
    antiga = _orig([_linha("90", "Segunda-feira", "08:00")])
    antiga = [dict(zip(O.CAB_ORIGINAL, [str(v) if isinstance(v, int) else v for v in l])) for l in antiga]
    for d in antiga:
        d["data_id_semana"] = "20261207"
        d["fechada"] = "1"
    nova = _orig([_linha("100", "Segunda-feira", "08:00")])
    out = O.mesclar_original(antiga, nova, datetime(2026, 12, 11, 9, 0, tzinfo=BRT))
    assert sorted(_sem(l) for l in out) == [20261207, 20261214]
    assert next(l for l in out if _sem(l) == 20261207)[O.CAB_ORIGINAL.index("fechada")] == 1


def test_fora_mescla_por_semana_e_a_semana_vazia_nao_apaga():
    v1, _ = O.fato_fora_do_plano(_dados([_linha("101", "Segunda-feira", "09:00", fora=True)]), Lig(), PESSOA, None, "a")
    v2, _ = O.fato_fora_do_plano(_dados([_linha("101", "Segunda-feira", "09:00", fora=True),
                                         _linha("103", "Terça-feira", "11:00", fora=True)]), Lig(), PESSOA, None, "b")
    banco = O.mesclar_fora([], v1, {20261214})
    banco = O.mesclar_fora(banco, v2, {20261214})
    assert len(banco) == 2
    # o arquivo degradado: a semana veio sem extra nenhuma, e o banco fica
    assert len(O.mesclar_fora(banco, [], {20261214})) == 2


def test_lido_em_fica_quando_nada_mudou():
    a = _orig([_linha("100", "Segunda-feira", "08:00")])
    b = [l[:-1] + ["2026-12-11T19:05:00"] for l in a]
    out = O.manter_lido_em(b, a, O.CAB_ORIGINAL, "programacao_id")
    assert out[0][-1] == a[0][-1]
    assert O.sha_linhas(a, O.CAB_ORIGINAL) == O.sha_linhas(b, O.CAB_ORIGINAL)


class Leitor:
    """O banco de mentira: {livro: {aba: linhas (dicionários, como a API devolve)}}."""

    def __init__(self, banco=None):
        self.banco = banco or {}
        self.lidos = []

    def abas(self, livro):
        return list(self.banco.get(livro) or {})

    def ler(self, livro, aba):
        self.lidos.append((livro, aba))
        return self.banco[livro][aba]


def _grava(le, gravar):
    for livro, tabs in gravar.items():
        le.banco[livro] = {aba: [dict(zip(cab, l)) for l in linhas] for aba, (cab, linhas) in tabs.items()}


def _carga(le, rows, agora):
    from nexus.dados import carga
    dados = _dados(rows)
    dados["geradoEm"] = "2026-12-11T18:00:00"
    return carga._programacao_original(le, dados, "2026-12-11T18:05:00", Lig(), {"pessoa": PESSOA}, None, agora,
                                       agora.isoformat(), "teste")


def test_a_carga_de_hora_em_hora_grava_fecha_e_depois_nem_rele_o_banco():
    le = Leitor()
    rows = [_linha("100", "Segunda-feira", "08:00"), _linha("101", "Segunda-feira", "09:00", fora=True)]
    gravar, _e, _rel = _carga(le, rows, datetime(2026, 12, 11, 19, 0, tzinfo=BRT))
    assert set(gravar) == {O.LIVRO_ORIGINAL, O.LIVRO_FORA}     # sem pendentes no arquivo, o backlog não nasce
    _grava(le, gravar)
    # mesma leitura na mesma sexta: nada a fazer, sem reler o fato
    le.lidos.clear()
    gravar, _e, _r = _carga(le, rows, datetime(2026, 12, 11, 20, 0, tzinfo=BRT))
    assert gravar == {} and (O.LIVRO_ORIGINAL, O.ABA_ORIGINAL) not in le.lidos
    # segunda: a original fecha com as linhas de sexta, mesmo com o arquivo reprogramado
    mudado = [_linha("100", "Terça-feira", "08:00"), _linha("101", "Segunda-feira", "09:00", fora=True)]
    gravar, _e, _r = _carga(le, mudado, datetime(2026, 12, 14, 8, 0, tzinfo=BRT))
    cab, linhas = gravar[O.LIVRO_ORIGINAL][O.ABA_ORIGINAL]
    assert len(linhas) == 1 and linhas[0][cab.index("fechada")] == 1
    assert linhas[0][cab.index("data_id_programada")] == 20261214
    _grava(le, gravar)
    le.lidos.clear()
    gravar, _e, _r = _carga(le, mudado, datetime(2026, 12, 14, 9, 0, tzinfo=BRT))
    assert O.LIVRO_ORIGINAL not in gravar and (O.LIVRO_ORIGINAL, O.ABA_ORIGINAL) not in le.lidos


def test_a_carga_nao_grava_com_o_fato_do_banco_vazio():
    le = Leitor({O.LIVRO_ORIGINAL: {O.ABA_ORIGINAL: [], "atualizacao": []}})
    gravar, _e, rel = _carga(le, [_linha("100", "Segunda-feira", "08:00")], datetime(2026, 12, 11, 19, 0, tzinfo=BRT))
    assert O.LIVRO_ORIGINAL not in gravar and "não encolhe" in rel[O.ABA_ORIGINAL]["nao_grava"]


def test_a_original_fecha_quando_a_semana_vira_a_ativa_do_app_mesmo_antes_da_segunda():
    """Caso real (W38 e W45): no domingo à noite o robô do PCM faz da semana a ativa e acrescenta as tarefas
    reprogramadas da semana anterior (+498 blocos na W38). Isso não é o plano publicado: a original fecha antes."""
    banco = O.mesclar_original([], _orig([_linha("100", "Segunda-feira", "08:00")]),
                               datetime(2026, 12, 13, 19, 0, tzinfo=BRT))
    virou = _orig([_linha("100", "Segunda-feira", "08:00"), _linha("777", "Terça-feira", "08:00", reprog="Sim")])
    domingo_noite = datetime(2026, 12, 13, 21, 40, tzinfo=BRT)
    out = O.mesclar_original(banco, virou, domingo_noite, ativa="2026-W51")
    assert len(out) == 1 and out[0][O.CAB_ORIGINAL.index("fechada")] == 1
    # sem a semana ativa dizer nada, o domingo ainda é provisório
    assert O.mesclar_original(banco, virou, domingo_noite)[0][O.CAB_ORIGINAL.index("fechada")] == 0
    assert O.congelada("2026-W51", domingo_noite, "2026-W51") and not O.congelada("2026-W52", domingo_noite, "2026-W51")


# ── o backlog da semana: as tarefas que não couberam (pendentes) ───────────────────────────────────────────────────
def _pend(os_, motivo, **k):
    return {"os_id": os_, "codigo": "ABC-UFV100-INV1", "tarefa": "Limpeza", "usina": "Cliente - Usina 1 - SP",
            "cluster": "SP 01", "cliente": "Cliente", "duracao": 0.5, "tipo": "MPM", "motivo": motivo, **k}


def test_o_motivo_do_motor_vira_codigo_e_numeros():
    m = O.motivo_do_motor("[+43d em andamento] Sem folga (70% do dia) nos dias em que a usina pode ser atendida "
                          "(seg, qua); entra na próxima semana")
    assert m == {"nao_coube_codigo": "sem_folga_nos_dias_da_usina", "nao_coube_dias": "seg,qua", "folga_pct": 70,
                 "em_andamento_dias_qtd": 43, "mpm_fim_do_mes": 0,
                 "motivo_texto": "Sem folga (70% do dia) nos dias em que a usina pode ser atendida (seg, qua); entra "
                                 "na próxima semana"}
    u = O.motivo_do_motor('Usina "Cliente - Usina 9 - SP" não recebeu dia na semana (cluster com 4 usinas)')
    assert u["nao_coube_codigo"] == "usina_sem_dia_na_semana" and "Usina 9" not in u["motivo_texto"]
    assert O.motivo_do_motor("MPM do fim do mês: Sem folga (80% do dia) nos dias da semana; entra na próxima semana")[
        "mpm_fim_do_mes"] == 1
    assert O.motivo_do_motor("algo novo do motor")["nao_coube_codigo"] == "outro"
    # o texto do motor de agosto a outubro (o "Modo A"), medido no git em 15/12/2026
    v = O.motivo_do_motor("Modo A: OS 12345 não coube nos dias ['ter', 'qui']")
    assert (v["nao_coube_codigo"], v["nao_coube_dias"]) == ("nao_coube_nos_dias_da_usina", "ter,qui")
    assert O.motivo_do_motor("Modo A: OS 1 não coube nos dias ['qua'] nem forçando")["nao_coube_codigo"] == \
        "nao_coube_nos_dias_da_usina"


def test_pendentes_viram_fato_com_ids_e_sem_nome():
    dados = _dados([_linha("100", "Segunda-feira", "08:00")])
    dados["semanas"][0]["pendentes"] = [
        _pend("200", "Sem capacidade no(s) dia(s) atribuído(s) à usina"),
        _pend("200", "Sem capacidade no(s) dia(s) atribuído(s) à usina")]     # o mesmo duas vezes: dois ids
    linhas, rel = O.fato_pendentes(dados, Lig(), None, versao_em="v", regra=O.REGRA_ANTES, fechada=False, lido_em="t")
    assert len(linhas) == 2 and len({l[0] for l in linhas}) == 2 and rel["repetidos"] == 1
    assert not [c for c in O.CAB_PENDENTE if c.startswith("motivo")]
    l = dict(zip(O.CAB_PENDENTE, linhas[0]))
    assert (l["os"], l["usina_id"], l["equipe_id"], l["duracao_min"], l["nao_coube_codigo"]) == (
        200, 7, 3, 30, "sem_capacidade_no_dia_da_usina")
    assert not any(isinstance(v, str) and "Cliente" in v for v in linhas[0])


def test_pendentes_fecham_na_virada_como_a_original():
    dados = _dados([])
    dados["semanas"][0]["pendentes"] = [_pend("200", "Sem folga (70% do dia) nos dias da semana")]
    sexta, _ = O.fato_pendentes(dados, Lig(), None, versao_em="v1", regra=O.REGRA_ANTES, fechada=False, lido_em="t")
    banco = O.mesclar_original([], sexta, datetime(2026, 12, 11, 19, 0, tzinfo=BRT), cab=O.CAB_PENDENTE)
    dados["semanas"][0]["pendentes"].append(_pend("201", "Sem folga (70% do dia) nos dias da semana"))
    depois, _ = O.fato_pendentes(dados, Lig(), None, versao_em="v2", regra=O.REGRA_ANTES, fechada=False, lido_em="t")
    out = O.mesclar_original(banco, depois, datetime(2026, 12, 13, 21, 40, tzinfo=BRT), ativa="2026-W51",
                             cab=O.CAB_PENDENTE)
    assert len(out) == 1 and out[0][O.CAB_PENDENTE.index("fechada")] == 1


def test_a_carga_grava_o_backlog_e_ele_congela_na_virada():
    le = Leitor()
    from nexus.dados import carga

    def ler(pend, agora, ativa=None):
        dados = _dados([_linha("100", "Segunda-feira", "08:00")])
        dados["semanas"][0]["pendentes"] = pend
        dados["geradoEm"], dados["semana_ativa"] = "2026-12-11T18:00:00", ativa
        return carga._programacao_original(le, dados, "t", Lig(), {"pessoa": PESSOA}, None, agora, agora.isoformat(),
                                           "teste")[0]
    um = [_pend("200", "Sem folga (70% do dia) nos dias da semana")]
    g = ler(um, datetime(2026, 12, 11, 19, 0, tzinfo=BRT))
    assert len(g[O.LIVRO_PENDENTE][O.ABA_PENDENTE][1]) == 1
    _grava(le, g)
    g = ler(um + [_pend("201", "Sem folga (70% do dia) nos dias da semana")], datetime(2026, 12, 13, 22, 0, tzinfo=BRT),
            "2026-W51")
    cab, linhas = g[O.LIVRO_PENDENTE][O.ABA_PENDENTE]
    assert len(linhas) == 1 and linhas[0][cab.index("fechada")] == 1
