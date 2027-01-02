"""A visão Por cluster do Quadro da semana (01/01/2027; `nexus/pcm/quadro_cluster.py`): a mesma semana em cartões por
equipe, dia e turno, com o nível P0 a P3, as horas do dia contra o limite do motor e a ordem do dia."""
import json
from datetime import date

import openpyxl
import pytest

from nexus.pcm import geracao as G, insumos as I, quadro as Q, quadro_cluster as QC
from test_pcm_geracao import config, origem  # noqa: F401 (fixtures)
from test_pcm_publicar import GitHubFalso, _com_github, _rodada
from test_pcm_quadro import _banco


def _l(os_, usina="Cliente A - Usina Um 1 - SP", tarefa="[Inversor 1.2] - Recomposição de String", codigo="AAA100-INVR1.2",
       tipo="Corretiva", dia="Segunda-feira", ini="08:00", fim="09:00", dur=1.0, equipe="SP Teste 01", **k):
    return dict({"os_id": str(os_), "usina": usina, "cliente": usina.split(" - ")[0], "cluster": equipe, "tarefa": tarefa,
                 "codigo": codigo, "tipo": tipo, "dia": dia, "h_ini": ini, "h_fim": fim, "duracao": dur,
                 "criticidade": "5", "status": "Não Iniciada", "responsavel": "Responsável Teste", "vezes": 1}, **k)


def _sem(rows, pend=()):
    return {"week": "2027-W02", "rows": rows, "pendentes": list(pend), "dates": {}}


@pytest.mark.parametrize("tipo, tarefa, codigo, nivel", [
    ("Corretiva", "[Tracker 20.102] - Verificação de Tracker Parado", "AAA100-ETKR20.102", 0),
    ("Inspeção", "[Usina Um 1][Inversor 2.7] - Abertura de chamado de garantia", "AAA100-INVR2.7", 0),
    ("Corretiva Emergencial", "Queda da usina", "AAA100", 0),
    ("Corretiva", "[SKID 1] - Verificação da comunicação do relé de temperatura", "AAA100-SKID1", 1),
    ("Religamento Remoto", "Verificação de comunicação", "AAA100", 1),
    ("Religamento", "Religamento", "AAA100", 0),
    ("Corretiva", "Vedação dos postes de CFTV", "AAA100-SSEG1", 1),
    ("MPA", "[Grid Co.] - MPA - Inversor (Noturno)", "AAA100-INVR3.1", 2),
    ("Preventiva", "[Grid Co.] - MPM - Caixa d'água", "AAA100-CXDA1", 2),
    ("Handover", "Handover – Inversores", "AAA100-INVR1.13", 3),
    ("Administrativa", "Coleta de Dados de Geração", "AAA100-INVR3.3", 3),
    ("Inspeção", "Ronda Curta — Cliente A - Usina Um 1 - SP — 28/12/2026", "AAA100", 3),
])
def test_nivel_vem_do_tipo_e_do_equipamento(tipo, tarefa, codigo, nivel):
    assert QC.nivel(tipo, tarefa, codigo) == nivel


@pytest.mark.parametrize("tipo, tarefa, codigo, nome, equip", [
    ("Corretiva", "[Inversor 1.12] - Recomposição de String", "A100-INVR1.12", "Recomposição de String", "Inversor 1.12"),
    ("Corretiva", "[SKID 1] - [Coração] - Verificação do relé", "A100-SKID1", "Verificação do relé", "SKID 1"),
    ("Corretiva", "[IBI200-INVR1.10] - Religamento do IBI200-INVR1.10", "IBI200-INVR1.10", "Religamento", "Inversor 1.10"),
    ("MPA", "[Grid Co.] - MPA - Inversor (Noturno)", "A100-INVR3.1", "Preventiva anual (MPA)", "Inversor 3.1"),
    ("Preventiva", "[Grid Co.] - MPM - QGBT", "A100-QGBT1", "Preventiva mensal (MPM)", "QGBT 1"),
    ("Handover", "Handover – Inversores", "A100-INVR1.13", "Handover (recebimento da usina)", "Inversor 1.13"),
    ("Corretiva", "Verificação de Tracker Parado", "A100-ETKR13.104", "Verificação de Tracker Parado", "Tracker 13.104"),
    ("Corretiva", "Religamento do Inversor 1.8", "A100-INVR1.8", "Religamento", "Inversor 1.8"),
    ("Corretiva", "Verificação de standby do BWK100-INVR1.11", "", "Verificação de standby", ""),
    ("Corretiva", "Instalação da TCU do tracker 27", "A100-ETKR27.100", "Instalação da TCU do tracker 27", "Tracker 27.100"),
    ("Administrativa", "", "", "Sem nome", ""),
])
def test_nome_do_grupo_e_equipamento(tipo, tarefa, codigo, nome, equip):
    assert QC.nome_grupo(tipo, tarefa, codigo) == nome
    assert QC.equipamento(tarefa, codigo) == equip


def test_tarefas_iguais_da_usina_no_mesmo_turno_sao_um_grupo():
    d = QC.montar(_sem([_l(1), _l(2, codigo="AAA100-INVR1.3", tarefa="[Inversor 1.3] - Recomposição de String", dur=0.5),
                        _l(3, ini="14:00", fim="15:00")]))
    assert [(g["t"], len(g["tk"]), g["h"]) for g in d["g"]] == [(0, 2, 1.5), (1, 1, 1.0)]
    assert d["clusters"][0]["nome"] == "SP Teste 01"
    assert d["tps"][d["g"][0]["tk"][0][7]] == "Corretiva"             # a fila precisa do tipo para escrever a linha


def test_turno_segue_a_hora_e_a_mpa_gasta_as_horas_da_noite():
    d = QC.montar(_sem([_l(1), _l(2, tipo="MPA", tarefa="[Grid Co.] - MPA - Inversor (Noturno)", ini="18:00", fim="20:00", dur=2),
                        _l(3, dia="Terça-feira", ini="09:00")]))
    assert [(g["t"], g["tk"][0][6]) for g in d["g"]] == [(0, 0), (2, 1), (0, 0)]          # a MPA não consome o dia


def test_limites_sao_os_do_motor():
    from test_pcm_motor_fim_do_mes import _escalonador
    m = _escalonador(date(2027, 1, 11))
    assert QC.LIMITES == {"dia": m["USEFUL_DAY_MIN"] / 60, "mpa": m["MPA_DAY_USEFUL_MIN"] / 60,
                          "pos_noite": (m["WORK_END_MIN"] - m["POST_NIGHT_START_MIN"]) / 60,
                          "noite": m["NIGHT_CAPACITY_MIN"] / 60, "noite_mpa": m["MPA_CAPACITY_MIN"] / 60}


def test_pendente_fica_fora_da_semana_com_o_motivo_em_palavras():
    p = {k: v for k, v in _l(9).items() if k not in ("dia", "h_ini", "h_fim", "criticidade")}
    d = QC.montar(_sem([_l(1)], [dict(p, motivo='[+21d em andamento] Usina "Cliente A - Usina Um 1 - SP" não recebeu dia na '
                                                 'semana (cluster com 4 usinas)')]))
    g = d["g"][1]
    assert g["b"] == "fora" and g["d"] is None and g["m"] == "Usina sem dia de visita na semana"
    assert d["clusters"][0]["fora"] == 1


@pytest.mark.parametrize("motivo, texto", [
    ("MPA excede a capacidade noturna da semana — reprogramar (defina o dia nas observações)", "Não cabe nas horas da noite"),
    ("Sem folga (70% do dia) nos dias da semana; entra na próxima semana", "Não coube nas horas da equipe"),
    ("Pin: OS 12 não coube no dia 2 (sem capacidade)", "Não coube no dia pedido"),
    ("Pin: dia 4 é feriado", "O dia pedido é feriado"),
    ("", "Não coube nas horas da equipe"),
])
def test_motivo_em_palavras(motivo, texto):
    assert QC.motivo_curto(motivo) == texto


def test_atendimento_do_dia_nao_entra_no_plano_nem_nas_horas():
    d = QC.montar(_sem([_l(1), _l(2, tipo="Religamento", tarefa="Religamento", foraDoPlano=True)]))
    assert [g["b"] for g in d["g"]] == ["plano", "dia"]
    c = QC.montar(_sem([_l(1), _l(2, tipo="Religamento", tarefa="Religamento", foraDoPlano=True)]), {"q": "string"})["clusters"][0]
    assert d["clusters"][0]["do_dia"] == 1 and c["outros"][0] == 0         # nem nas horas do que o filtro escondeu


def test_filtro_mostra_so_o_escolhido_e_as_horas_contam_a_equipe_inteira():
    d = QC.montar(_sem([_l(1), _l(2, usina="Cliente B - Usina Dois - SP", dur=3)]), {"cliente": "Cliente A"})
    assert len(d["g"]) == 1 and d["clusters"][0]["outros"][0] == 3.0
    d = QC.montar(_sem([_l(1), _l(2, usina="Cliente B - Usina Dois - SP", dur=3, ini="18:00", tipo="MPA")]), {"cliente": "Cliente A"})
    c = d["clusters"][0]
    assert (c["outros"][0], c["outros_noite"][0], c["outros_mpa"]) == (0, 3.0, ["seg"])


def test_clusters_pela_urgencia_e_as_dez_usinas():
    d = QC.montar(_sem([_l(1, equipe="RN Leve 01", usina="Cliente A - Leve - RN", tipo="MPM", tarefa="[Grid Co.] - MPM - Tracker"),
                        _l(2, criticidade="1"), _l(3, criticidade="2", tarefa="[Cabine 1] - Troca do relé", codigo="AAA100-CABN1")]))
    assert [c["nome"] for c in d["clusters"]] == ["SP Teste 01", "RN Leve 01"]
    assert [u["u"] for u in d["criticas"]] == ["Usina Um 1"]          # a usina sem P0 nem P1 não é crítica
    assert d["criticas"][0]["p0"] == 2 and d["criticas"][0]["p0_dentro"] == 2


def test_rpn_em_palavra_vira_peso_e_nao_aparece_como_numero():
    assert QC.rpn("7") == 7 and QC.rpn("Muito alto") is None and QC.rpn("") is None and QC.rpn("7.0") == 7
    assert QC.peso("7") == 34 and QC.peso("Muito alto") > QC.peso("Alto") > QC.peso("Médio") > QC.peso("Baixo")


def test_dia_sem_programacao_feriado_e_folga():
    d = QC.montar(_sem([_l(1)]), sem_prog={"qui": "Véspera"}, feriados={"sex": "Confraternização"},
                  folgas={"ter": [{"nome": "Responsável Teste", "motivo": "férias"}]})
    c = d["clusters"][0]
    assert c["fecha"] == {"ter": "Folga do responsável", "qui": "Sem programação: Véspera", "sex": "Feriado: Confraternização"}


def test_ultima_observacao_sai_do_relatorio():
    txt = ("Troca do relé\n\n[20/12/2026 12:46] Pessoa Um: Primeira nota.\n[21/12/2026 12:24] Pessoa  Dois: Segunda nota,\n"
           "na outra linha.")
    assert QC.ultima_obs(txt) == ["21/12", "Segunda nota, na outra linha."]
    assert QC.ultima_obs("") is None and QC.ultima_obs("Só o título da OS") is None


def test_as_tarefas_de_cada_os_vao_contadas_para_a_fila():
    d = QC.montar(_sem([_l(1), _l(1, codigo="AAA100-INVR1.3"), _l(1, tarefa="[Cabine 1] - Limpeza", codigo="AAA100-CABN1"), _l(2)]))
    i = d["tx"].index("[Inversor 1.2] - Recomposição de String")
    assert sorted(d["oss"]["1"]) == sorted([[i, 2], [d["tx"].index("[Cabine 1] - Limpeza"), 1]])
    assert "2" not in d["oss"]                                     # a OS de uma tarefa só não precisa ir


# ── a ordem do dia ────────────────────────────────────────────────────────────────
def _planilha(tmp_path, linhas):
    cab = ["Equipe", "Dia", "OSs ID", "Ativo (Usina)", "Código Equipamento", "Tipo", "Tarefa", "Termografia", "Hora Início",
           "Hora Fim", "Duração (h)", "Paralelo (terceirizada)"]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "SP Teste 01"
    ws.append(cab)
    for l in linhas:
        ws.append(l)
    p = tmp_path / "sombra.xlsx"
    wb.save(p)
    return p


def _pl(os_, ini, fim, dur, tarefa="[Inversor 1.2] - Recomposição de String", cod="A100-INVR1.2", tipo="Corretiva", termo="Não",
        usina="Cliente A - Usina Um 1 - SP", dia="Segunda-feira (11/01)", par="Não"):
    return ["SP Teste 01", dia, os_, usina, cod, tipo, tarefa, termo, ini, fim, dur, par]


def _lidas(p):
    ws = openpyxl.load_workbook(p).worksheets[0]
    return [(r[2].value, r[8].value, r[9].value) for r in ws.iter_rows(min_row=2)]


def _k(nome, usina="Cliente A - Usina Um 1 - SP"):
    return QC.chave(usina, nome)


def test_a_ordem_pedida_muda_as_horas_na_planilha(tmp_path):
    p = _planilha(tmp_path, [_pl(1, "09:30", "10:30", 1), _pl(2, "10:45", "11:45", 1, tarefa="[Cabine 1] - Troca do relé"),
                             _pl(3, "13:12", "14:12", 1, tarefa="Limpeza")])
    r = QC.aplicar_ordem({"SP Teste 01|seg|0": [_k("Troca do relé"), _k("Recomposição de String")]}, p)
    assert _lidas(p) == [(2, "09:30", "10:30"), (1, "10:45", "11:45"), (3, "13:12", "14:12")]
    assert r == {"mudou": 1, "nao_deu": []}


def test_a_ordem_respeita_o_almoco(tmp_path):
    p = _planilha(tmp_path, [_pl(1, "09:30", "11:00", 1.5), _pl(2, "11:15", "13:27", 1, tarefa="Troca do relé")])
    QC.aplicar_ordem({"SP Teste 01|seg|0": [_k("Troca do relé"), _k("Recomposição de String")]}, p)
    assert _lidas(p) == [(2, "09:30", "10:30"), (1, "10:45", "13:27")]         # 1,5 h a partir de 10:45, com 1h12 de almoço


def test_a_tarefa_longa_na_frente_empurra_a_outra_para_depois_do_almoco(tmp_path):
    p = _planilha(tmp_path, [_pl(1, "09:30", "11:00", 1.5), _pl(2, "11:15", "15:27", 3, tarefa="Troca do relé")])
    QC.aplicar_ordem({"SP Teste 01|seg|0": [_k("Troca do relé"), _k("Recomposição de String")]}, p)
    assert _lidas(p) == [(2, "09:30", "13:42"), (1, "13:57", "15:27")]         # termina na mesma hora de antes


def test_a_termografia_nao_sai_da_janela_dela(tmp_path):
    linhas = [_pl(1, "09:30", "10:30", 1), _pl(2, "11:00", "12:00", 1, tarefa="Termografia", termo="Sim")]
    p = _planilha(tmp_path, linhas)
    r = QC.aplicar_ordem({"SP Teste 01|seg|0": [_k("Termografia"), _k("Recomposição de String")]}, p)
    assert _lidas(p) == [(1, "09:30", "10:30"), (2, "11:00", "12:00")]
    assert r["mudou"] == 0 and r["nao_deu"] == ["SP Teste 01, segunda, manhã: a termografia só pode ficar entre 11h e 15h"]


def test_sem_ordem_ou_igual_a_planilha_nao_e_regravada(tmp_path):
    p = _planilha(tmp_path, [_pl(1, "09:30", "10:30", 1), _pl(2, "10:45", "11:45", 1, tarefa="Troca do relé")])
    antes = p.stat().st_mtime_ns
    assert QC.aplicar_ordem({}, p) == {"mudou": 0, "nao_deu": []}
    assert QC.aplicar_ordem({"SP Teste 01|seg|0": [_k("Recomposição de String"), _k("Troca do relé")]}, p)["mudou"] == 0
    assert p.stat().st_mtime_ns == antes


def test_a_tarefa_nova_vai_para_o_fim_do_turno_e_a_paralela_nao_mexe(tmp_path):
    p = _planilha(tmp_path, [_pl(1, "09:30", "10:00", .5), _pl(9, "09:30", "12:00", 2.5, tarefa="Zeladoria", par="Sim"),
                             _pl(2, "10:15", "10:45", .5, tarefa="Troca do relé"), _pl(3, "11:00", "11:30", .5, tarefa="Nova")])
    QC.aplicar_ordem({"SP Teste 01|seg|0": [_k("Troca do relé"), _k("Recomposição de String")]}, p)
    assert sorted(_lidas(p)) == [(1, "10:15", "10:45"), (2, "09:30", "10:00"), (3, "11:00", "11:30"), (9, "09:30", "12:00")]


def test_ordem_que_veio_da_pagina_e_conferida_com_a_semana():
    sem = _sem([_l(1), _l(2, tarefa="Troca do relé")])
    boa, ruim = QC.ordem_valida(sem, {"SP Teste 01|seg|0": [_k("Troca do relé"), _k("Recomposição de String"), "x|y"],
                                      "Equipe Que Não Existe|seg|0": [_k("Troca do relé")], "SP Teste 01|dom|0": [], "lixo": 3})
    assert boa == {"SP Teste 01|seg|0": [_k("Troca do relé"), _k("Recomposição de String")]}
    assert ruim == 4


# ── o que já foi gravado e ainda não virou programação ─────────────────────────────────────────
def test_o_gravado_aparece_no_lugar_novo_ate_a_proxima_geracao():
    linhas = ["1; qua; ; tarde", "2; sem: Troca do relé", "3; não", "4; qui; Limpeza @ AAA100-INVR1.2; noite"]
    rows = [_l(1), _l(2, tarefa="Troca do relé"), _l(2, tarefa="Reaperto"), _l(3), _l(4, tarefa="Limpeza"),
            _l(4, tarefa="Limpeza", codigo="AAA100-INVR9.9")]
    g = {(k[0], d_["tx"][k[1]], k[2]): (k[8] if len(k) > 8 else None) for d_ in [QC.montar(_sem(rows), linhas=linhas)]
         for x in d_["g"] for k in x["tk"]}
    assert g[("1", rows[0]["tarefa"], "AAA100-INVR1.2")] == ["qua", 1]
    assert g[("2", "Troca do relé", "AAA100-INVR1.2")] == "x" and g[("2", "Reaperto", "AAA100-INVR1.2")] is None
    assert g[("3", rows[3]["tarefa"], "AAA100-INVR1.2")] == "x"
    assert g[("4", "Limpeza", "AAA100-INVR1.2")] == ["qui", 2] and g[("4", "Limpeza", "AAA100-INVR9.9")] is None


def test_gravado_da_os_de_plano_casa_pelo_so_e_a_ultima_linha_vence():
    r = _l(5, tipo="MPM", tarefa="[Grid Co.] - MPM - Trafo")
    assert QC.lugar_gravado(["5; seg; MPM; manhã; só: Trafo", "5; ter; MPM; só: Trafo"])(r) == ["ter", -1]
    assert QC.lugar_gravado(["5; seg; MPM; manhã; só: Cabine"])(r) is None
    assert QC.lugar_gravado(["5; sex; MPM; tarde", "5; ter; MPM; só: Trafo"])(r) == ["ter", -1]       # a da tarefa vale mais
    assert QC.lugar_gravado(["# comentário", "@usina Um = seg", ""])(r) is None


def test_gravado_igual_ao_lugar_de_hoje_nao_marca():
    d = QC.montar(_sem([_l(1)]), linhas=["1; seg; ; manhã"])
    assert len(d["g"][0]["tk"][0]) == 8


def test_os_da_fama_entra_so_para_ver():
    f = {"os_id": "FAMA-77", "usina": "Cliente A - Usina Um 1 - SP", "tarefa": "Troca de disjuntor", "tipo": "Corretiva",
         "cluster": "SP Teste 01", "dia": "ter", "h_ini": "13:30", "codigo": "", "ordem": (), "responsavel": "",
         "fama": {"os": "77", "st": "Planejada", "atrasada": False, "marca": "", "prev": "12/01"}}
    d = QC.montar(_sem([_l(1)]), fama=[f, dict(f, fama=dict(f["fama"], atrasada=True, marca="Não coube"))])
    fs = [g for g in d["g"] if g["b"] == "fama"]
    assert [(g["d"], g["t"], g["nome"]) for g in fs] == [("ter", 1, "Troca de disjuntor"), (None, None, "Troca de disjuntor")]
    assert d["na_semana"] == 1 and fs[1]["m"] == "Não coube"


# ── a ordem nos insumos e na geração ─────────────────────────────────────────────────
def test_a_ordem_fica_nos_insumos_da_semana_e_vai_com_a_rodada(tmp_path):
    I.salvar(tmp_path, {"versao": 1, "observacoes": {}})
    I.salvar_ordem(tmp_path, "2027-W02", {"A|seg|0": ["x", "y"], "B|ter|1": ["z"]}, autor="teste")
    I.salvar_ordem(tmp_path, "2027-W02", {"A|seg|0": ["y", "x"]}, autor="teste")
    assert I.ordem(tmp_path, "2027-W02") == {"A|seg|0": ["y", "x"], "B|ter|1": ["z"]}
    assert I.ordem(tmp_path, "2027-W03") == {}                      # a ordem é da semana: não se herda
    rod = tmp_path / "rodada"
    rod.mkdir()
    I.escrever_ordem(tmp_path, rod, "2027-W02")
    assert I.ler_ordem(rod) == {"A|seg|0": ["y", "x"], "B|ter|1": ["z"]}
    I.escrever_ordem(tmp_path, tmp_path, "2027-W03")
    assert not (tmp_path / I.ORDEM).exists() and I.ler_ordem(tmp_path) == {}


# ── a tela ──────────────────────────────────────────────────────────────────────────────
def _dados(html):
    return json.loads(html.split('id="qc-dados">', 1)[1].split("</script>", 1)[0])


@pytest.fixture
def w41(app, tmp_path, monkeypatch):
    """A semana em curso publicada no App, como nos testes do Quadro."""
    monkeypatch.setattr(Q, "hoje", lambda: date(2026, 10, 7))
    app.config.update(NEXUS_PCM_FONTE=str(_banco(tmp_path)), NEXUS_PCM_TRABALHO=str(tmp_path / "trab"))


@pytest.fixture
def rascunho(app, config, origem, monkeypatch):
    """A semana que o Nexus gerou e que ainda vai começar: é nela que a ordem do dia vale."""
    monkeypatch.setattr(Q, "hoje", lambda: date(2026, 10, 2))
    app.config.update({k: v for k, v in config.items() if k != "TESTING"})
    return _rodada(app.config, origem)


def test_a_visao_escolhida_fica_ate_trocar(logado, w41):
    html = logado.get("/t/pcm/quadro").get_data(as_text=True)
    assert "qc-dados" not in html and "data-cartao=" in html and ">Por cluster</a>" in html
    html = logado.get("/t/pcm/quadro?ver=cluster").get_data(as_text=True)
    assert "data-cartao=" not in html and _dados(html)["clusters"]
    assert json.loads(html.split('id="q-dados">', 1)[1].split("</script>", 1)[0])["itens"] == []       # a janela vem por pedido
    assert "qc-dados" in logado.get("/t/pcm/quadro?semana=2026-W41").get_data(as_text=True)
    assert "qc-dados" not in logado.get("/t/pcm/quadro?ver=semana").get_data(as_text=True)
    assert "qc-dados" not in logado.get("/t/pcm/quadro").get_data(as_text=True)


def test_a_janela_da_os_vem_so_com_ela(logado, w41):
    r = logado.get("/t/pcm/quadro/os?semana=2026-W41&os=5")
    j = r.get_json()
    assert r.status_code == 200 and j["itens"] and {i["os"] for i in j["itens"]} == {"5"}
    assert logado.get("/t/pcm/quadro/os?semana=2026-W41&os=99999").status_code == 404
    assert logado.get("/t/pcm/quadro/os?semana=2020-W01&os=5").status_code == 404


def test_o_cliente_nao_ve_a_visao_nem_a_janela(logado, w41, monkeypatch):
    from nexus.auth import setor_telas as ST
    monkeypatch.setattr(ST, "visao_de_cliente", lambda *a, **k: True)
    assert logado.get("/t/pcm/quadro/os?semana=2026-W41&os=5").status_code == 404


def test_grava_a_ordem_junto_com_a_fila_e_o_gravado_aparece(app, logado, rascunho):
    d = _dados(logado.get(f"/t/pcm/quadro?rodada={rascunho}&ver=cluster").get_data(as_text=True))
    g = [x for x in d["g"] if x["b"] == "plano"]
    lugar = f'{d["clusters"][g[0]["c"]]["nome"]}|{g[0]["d"]}|{g[0]["t"]}'
    envio = {"semana": "2026-W41", "rodada": rascunho, "itens": "[]", "ordem": json.dumps({lugar: [g[0]["k"]], "X|seg|0": ["y"]})}
    r = logado.post("/t/pcm/quadro/reprogramar", data=envio)
    assert r.status_code == 303 and "feito=salvo" in r.headers["Location"] and "o=1" in r.headers["Location"]
    trab = G.pasta_trabalho(app.config)
    assert I.ordem(trab, "2026-W41") == {lugar: [g[0]["k"]]}              # a equipe que a semana não tem não entra
    html = logado.get(r.headers["Location"]).get_data(as_text=True)
    assert "a ordem de 1 turno" in html and _dados(html)["ordem"] == {lugar: [g[0]["k"]]}
    # a mudança de dia gravada depois da geração aparece no lugar novo
    os_, tarefa = g[0]["tk"][0][0], d["tx"][g[0]["tk"][0][1]]
    logado.post("/t/pcm/quadro/reprogramar", data={"semana": "2026-W41", "rodada": rascunho, "itens": json.dumps(
        [{"os": os_, "tarefa": tarefa, "dia": "sex", "turno": "noite"}])})
    d = _dados(logado.get(f"/t/pcm/quadro?rodada={rascunho}").get_data(as_text=True))
    assert [k[8] for x in d["g"] for k in x["tk"] if k[0] == os_ and len(k) > 8] == [["sex", 2]]
    # nada na fila e nenhuma ordem que valha: nada é gravado
    assert logado.post("/t/pcm/quadro/reprogramar", data=dict(envio, ordem='{"X|seg|0": ["y"]}')).status_code == 400


def test_na_semana_em_curso_a_ordem_nao_grava(app, logado, w41):
    _com_github(app.config, GitHubFalso({"Observacoes_Semana_Atual.txt": b""}))
    d = _dados(logado.get("/t/pcm/quadro?ver=cluster").get_data(as_text=True))
    g = next(x for x in d["g"] if x["b"] == "plano")
    r = logado.post("/t/pcm/quadro/reprogramar", data={"semana": "2026-W41", "itens": "[]", "confirmo": "1", "ordem": json.dumps(
        {f'{d["clusters"][g["c"]]["nome"]}|{g["d"]}|{g["t"]}': [g["k"]]})})
    assert r.status_code == 400 and "Nada foi gravado" in r.get_data(as_text=True)
    assert I.ordem(G.pasta_trabalho(app.config), "2026-W41") == {}


def test_a_geracao_aplica_a_ordem_e_o_erro_dela_nao_derruba_a_rodada(config, monkeypatch):
    trab = G.pasta_trabalho(config)
    I.salvar_ordem(trab, "2026-W41", {"SP Leste 02|seg|0": ["a|b"]})
    visto = []
    monkeypatch.setattr(QC, "aplicar_ordem", lambda o, p: visto.append(o) or {"mudou": 1, "nao_deu": []})
    st = G.aguardar(config, G.iniciar(config, "2026-W41")["id"], 60)
    assert st["estado"] == "ok" and st["ordem"]["mudou"] == 1 and visto == [{"SP Leste 02|seg|0": ["a|b"]}]
    monkeypatch.setattr(QC, "aplicar_ordem", lambda o, p: 1 / 0)
    st = G.aguardar(config, G.iniciar(config, "2026-W41")["id"], 60)
    assert st["estado"] == "ok" and "ZeroDivisionError" in st["ordem_erro"]
