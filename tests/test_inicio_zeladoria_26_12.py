"""O Início do setor Zeladoria (Levi, 26/12/2026: "faz uma visão de início focada na zeladoria, puxando ali programações,
o que está mais urgente. Dá uma olhada em tudo que está, todas as abas da zeladoria e puxa o que foi importante ali para o
início deles"; com o esboço na tela: "Pode implementar"). O que se prova: a semana do painel é a de agora e, no sábado e
no domingo, a que começa; cada número é o que a conta do Radar entregou (a vista só arruma); a parte que não veio diz
"sem leitura agora" e não vira zero; sem os nomes de cliente reservados a fonte diz que não leu; nos testes nada é lido
sozinho; cada link do bloco abre uma tela que existe; nome de fornecedor e de pessoa não sai para a página; e o Início
nasce só para o administrador. Os dados são inventados (`zeladoria_radar_extrato.rf_de_mentira`)."""
import json
import re
import threading
from datetime import date

import pytest

import zeladoria_radar_extrato as X
from conftest import SENHA_TESTE
from nexus.inicio import zeladoria as Z
from nexus.inicio import zeladoria_vista as V
from nexus.zeladoria import contas_radar as CR

QUARTA = "2026-12-23"                       # a semana de 21/12 a 27/12
HOJE_RADAR = "2026-12-26"


@pytest.fixture(autouse=True)
def _sem_copia():
    Z.limpar()
    yield
    Z.limpar()


def _entrar(cliente, admin=True):
    assert cliente.post("/entrar", data={"senha": SENHA_TESTE}).status_code == 302
    with cliente.session_transaction() as s:
        s["admin"] = admin
    return cliente


# ── as partes de mentira, na forma em que as fontes as entregam ───────────────────────────
def _prog(usina, ini, fim, status="confirmado", atrasado=False, fonte="contrato", cliente="Cliente A", servico="ROÇAGEM"):
    return {"usina": usina, "cliente": cliente, "servico": servico, "inicio": ini, "fim": fim, "plan_ini": ini,
            "plan_fim": fim, "status": status, "atrasado": atrasado, "fonte": fonte}


def _serv(tipo, situacao, texto, atrasado=False, faltas=0, vencidas=0, usina="Cliente A - Usina Um - SP",
          servico="ROÇAGEM"):
    return {"tipo": tipo, "usina": usina, "cliente": "Cliente A", "servico": servico, "situacao": situacao,
            "texto": texto, "faltas": faltas, "vencidas": vencidas, "atrasado": atrasado}


def _cot(usina, servico, quem, dias, cliente="Cliente A"):
    return {"usina": usina, "cliente": cliente, "servico": servico, "quem": quem, "dias": dias}


def _crit(usina, pont, classe, veg=None, suj=None, dias=0, ultima="", recente=False):
    return {"usina": usina, "cliente": "Cliente B", "pont": pont, "classe": classe, "veg": veg, "suj": suj, "dias": dias,
            "ultima": ultima, "recente": recente}


def _partes():
    programacao = {"ok": True, "hoje": QUARTA, "itens": [
        _prog("Cliente A - Usina Um - SP", "2026-12-21", "2026-12-24", "execucao"),
        _prog("USINA DOIS DE CAMPOS 2", "2026-12-27", "2026-12-29", "standby", fonte="rota"),   # pega as duas semanas
        _prog("Usina Três", "2026-12-28", "2026-12-30", "proposto", fonte="planejado", cliente=""),
        _prog("Usina Quatro", "2026-12-01", "2026-12-05", atrasado=True, fonte="cotacao", servico="LIMPEZA DE MÓDULOS"),
        _prog("Usina Cinco", "2027-01-12", "2027-01-13", "proposto"),
        _prog("Usina Seis", "", "", "proposto")]}                                              # sem data: fora das semanas
    andamento = {"ok": True, "aviso_app": "", "paradas": 2, "itens": [
        _serv("os", "comecar", "Atrasado para começar · faltam 3 etapas", True, 3),
        _serv("cot", "execucao", "Em execução · faltam 2 etapas", True, 2, 1, servico="LIMPEZA DE MÓDULOS"),
        _serv("rota", "fechar", "Executado · faltam 1 etapa", faltas=1),
        _serv("plan", "comecar", "A começar"),
        _serv("app", "execucao", "Em execução")]}
    cotacoes = {"ok": True, "head_usinas": 2, "rodadas": {"Aberto": 1, "Expirado": 4, "Fechado": 2}, "itens": [
        _cot("Usina Um", "ROÇAGEM", "analista", 3), _cot("Usina Um", "ROÇAGEM", "head", 31),
        _cot("Usina Um", "ROÇAGEM", "head", 12), _cot("Usina Dois", "LIMPEZA DE MÓDULOS", "head", 8),
        _cot("Usina Três", "PODA QUÍMICA", "analista", 0)]}
    criticidade = {"ok": True, "ra": {"total": 40, "ok": 25, "atrasadas": 15, "f15": 6, "f30": 4, "f60": 2, "f90": 1,
                                      "nunca": 1, "fora": 1},
                   "linhas": [_crit("Usina A", 14, "tint-critical", 5, 4, 35, "2026-11-18"),
                              _crit("Usina B", 11, "tint-critical", 3, 2, 42, "2026-11-11"),
                              _crit("Usina C", 142, "tint-critical", dias=999),                  # nunca teve ronda
                              _crit("Usina D", 12, "tint-critical", 4, 4, 28, "2026-11-25", recente=True),
                              _crit("Usina E", 6, "tint-warn", 2, 2, 14, "2026-12-09"),
                              _crit("Usina F", 1, "tint-good", 0, 1, 2, "2026-12-21")]}
    cont = {k: 0 for k in CR.ANALISE_IND}
    cont.update(sv_win=20, sv_antes=6, sv_venc=1, sv_pend=10, lm_win=9, lm_antes=5, lm_venc=3, lm_pend=14, na=7, none_exp=1)
    farol = {"ok": True, "n": 40, "do_cliente": 4, "cont": cont, "vencidas": [
        {"usina": "Cliente B - Usina G - PR", "cliente": "Cliente B", "dias_lm": 400, "venceu_ha": 35, "sv": "feito_periodo"},
        {"usina": "Usina H", "cliente": "Cliente B", "dias_lm": None, "venceu_ha": 120, "sv": "nao_feita_vencido"},
        {"usina": "Usina I", "cliente": "Cliente A", "dias_lm": 500, "venceu_ha": 9, "sv": "faltou_antes"}]}
    pagamentos = {"ok": True, "cont": {"Atrasado": 2, "Vence em breve": 2, "A vencer": 5, "Sem data prevista": 1, "Pago": 9},
                  "valor": {}, "atrasadas": [{"cliente": "Cliente A", "prev": "2026-12-10", "valor": 1500.5, "dias": 13},
                                             {"cliente": "", "prev": "2026-11-01", "valor": 20000, "dias": 52}],
                  "breve": [{"cliente": "Cliente B", "prev": "2026-12-28", "valor": 800, "dias": 5},
                            {"cliente": "Cliente A", "prev": "2026-12-23", "valor": 300, "dias": 0}]}
    pendencias = {"ok": True, "nao_liberados": 3, "nao_liberados_em_servico": 1, "docs_vencidos": 20,
                  "docs_vencidos_colab": 18, "danos": 4, "danos_mais30": 2, "danos_modulos": 1164, "fila": 9,
                  "fila_sem_cotacao": 5, "contratos": 2, "contratos_com_alerta": 1, "contratos_usinas": 7}
    return {"programacao": programacao, "andamento": andamento, "cotacoes": cotacoes, "criticidade": criticidade,
            "farol": farol, "pagamentos": pagamentos, "pendencias": pendencias}


def _fontes(partes=None, **troca):
    partes = dict(partes or _partes(), **troca)
    return {k: (lambda _app, p=p: p) for k, p in partes.items()}


def _vista(**troca):
    return V.vista({"lido": True, "partes": dict(_partes(), **troca), "lido_em": "23/12 10:00", "renovando": False})


# ── a vista ───────────────────────────────────────────────────────────────────
def test_a_semana_do_painel_e_a_de_agora_e_no_fim_de_semana_a_que_comeca():
    seg = lambda d: V.semana_de(date.fromisoformat(d))[0].isoformat()      # noqa: E731
    assert V.semana_de(date(2026, 12, 23)) == (date(2026, 12, 21), date(2026, 12, 27))
    assert seg("2026-12-21") == "2026-12-21" and seg("2026-12-25") == "2026-12-21"            # de segunda a sexta
    assert seg("2026-12-26") == "2026-12-28" and seg("2026-12-27") == "2026-12-28"            # sábado e domingo
    assert seg("2026-12-28") == "2026-12-28"
    sabado = _vista(programacao=dict(_partes()["programacao"], hoje="2026-12-26"))["prog"]
    assert (sabado["de"], sabado["ate"], sabado["n"], sabado["seguinte"]) == ("28/12", "03/01", 2, 0)


def test_a_programacao_conta_a_semana_a_seguinte_e_os_atrasados():
    g = _vista()["prog"]
    assert (g["de"], g["ate"], g["ate2"]) == ("21/12", "27/12", "03/01")
    assert (g["n"], g["exec"], g["par"], g["seguinte"], g["total"], g["par_total"], g["atras"]) == (2, 1, 1, 1, 6, 1, 1)
    # o serviço que atravessa as duas semanas conta numa só na lista (e nas duas colunas do gráfico, uma por semana)
    assert g["n_duas"] == 3 and [c["valor"] for c in g["graf"]["cols"]] == [2, 2, 0, 1, 0, 0, 0, 0]
    assert [c["rot"] for c in g["graf"]["cols"]][:2] == ["21/12", "28/12"] and "1 parado" in g["graf"]["cols"][0]["dica"]
    assert [(x["usina"], x["sit"], x["origem"]) for x in g["linhas"]] == [
        ("Usina Um", "Em execução", "Contrato anual"), ("Usina Dois de Campos 2", "Parado", "Rota da equipe"),
        ("Usina Três", "Proposto", "Planejado")]
    assert g["atrasados"] == [{"usina": "Usina Quatro", "cliente": "Cliente A", "servico": "Limpeza de módulos",
                               "inicio": "01/12", "fim": "05/12", "plan": "01/12 a 05/12", "sit": "Confirmado",
                               "atrasado": True, "origem": "Cotação"}]


def test_a_lista_da_programacao_corta_nas_primeiras():
    itens = [_prog(f"Usina {n:02d}", "2026-12-22", "2026-12-23") for n in range(14)]
    g = _vista(programacao={"ok": True, "hoje": QUARTA, "itens": itens})["prog"]
    assert g["n"] == 14 and g["n_duas"] == 14 and len(g["linhas"]) == V.LISTA_PROG and g["linhas"][0]["usina"] == "Usina 00"
    assert _vista(programacao={"ok": True, "itens": []})["prog"] == {"ok": False, "motivo": "O cronograma veio sem a data de hoje."}


def test_o_nome_da_usina_sai_sem_o_cliente_sem_a_uf_e_sem_gritar():
    assert V.usina("Cliente A - Usina Um - SP", "Cliente A") == "Usina Um"
    assert V.usina("cliente a - Usina Um", "Cliente A") == "Usina Um" and V.usina("Usina Um - PR") == "Usina Um"
    assert V.usina("USINA DOIS DE CAMPOS 2") == "Usina Dois de Campos 2" and V.usina("UFV SOL II") == "Ufv Sol II"
    assert V.usina("Gama", "Gama") == "Gama" and V.usina("") == "" and V.usina(None) == ""    # nunca fica vazio à toa
    assert V.servico("LIMPEZA DE MÓDULOS") == "Limpeza de módulos" and V.servico(None) == ""


def test_os_servicos_atrasados_sao_os_que_a_fonte_marcou_e_os_em_execucao_vem_primeiro():
    a = _vista()["serv"]
    assert (a["n"], a["atras"], a["fechar"]) == (5, 2, 1)
    assert (a["de_cotacao"], a["de_rota"], a["planejados"], a["do_app"]) == (2, 1, 1, 1)
    assert [(b["r"], b["v"]) for b in a["hb"]] == [("A começar", "2"), ("Em execução", "2"), ("Executado, a fechar", "1")]
    assert [(x["servico"], x["sit"], x["faltas"], x["vencidas"]) for x in a["linhas"]] == [
        ("Limpeza de módulos", "Em execução", 2, 1), ("Roçagem", "Atrasado para começar", 3, 0)]
    assert [(b["r"], b["v"]) for b in a["por_servico"]] == [("Roçagem", "4"), ("Limpeza de módulos", "1")]


def test_as_cotacoes_por_tempo_de_espera_e_por_usina():
    c = _vista()["cot"]
    assert (c["n"], c["an"], c["hd"], c["hd_usinas"], c["max"], c["n_pares"]) == (5, 2, 3, 2, 31, 3)
    assert [(b["r"], b["v"], b["al"]) for b in c["hb"]] == [("até 7 dias", "2", False), ("8 a 15 dias", "2", False),
                                                            ("16 a 30 dias", "0", False), ("mais de 30 dias", "1", True)]
    assert (c["abertas"], c["vencidas"], c["fechadas"]) == (1, 4, 2)
    um = c["linhas"][0]                             # as três da mesma usina e serviço numa linha: a espera é a da mais antiga
    assert (um["usina"], um["servico"], um["n"], um["quem"], um["dias"], um["pede"], um["p"]) == \
        ("Usina Um", "Roçagem", 3, "Analista e Head", 31, True, 100.0)
    assert [(x["usina"], x["dias"], x["pede"]) for x in c["linhas"][1:]] == [("Usina Dois", 8, False), ("Usina Três", 0, False)]


def test_a_usina_critica_e_a_de_10_pontos_sem_servico_recente():
    k = _vista()["crit"]
    assert (k["n"], k["total"], k["nota"], k["sem_ronda"]) == (3, 6, 2, 1)
    # a marcada "com serviço recente" fica fora do ranking, como na tela; a barra "Crítico" diz o número do painel
    assert [(b["r"], b["v"], b["al"]) for b in k["hb"]] == [("Crítico", "3", True), ("Atenção", "1", False), ("OK", "1", False),
                                                            ("Com serviço recente", "1", False)]
    assert [(x["usina"], x["pont"], x["veg_pede"], x["suj_pede"], x["dias"], x["ultima"]) for x in k["linhas"]] == [
        ("Usina A", 14, True, True, 35, "18/11"), ("Usina B", 11, False, False, 42, "11/11")]   # a sem ronda não entra na lista
    assert (k["ra"]["atrasadas"], k["ra"]["ok"], k["ra"]["total"]) == (15, 25, 40)
    assert [b["v"] for b in k["ra"]["hb"]] == ["6", "4", "2", "1", "1", "1"]
    sem = _vista(criticidade=dict(_partes()["criticidade"], linhas=[_crit("Usina F", 1, "tint-good")]))["crit"]
    assert sem["n"] == 0 and [b["r"] for b in sem["hb"]] == ["Crítico", "Atenção", "OK"] and sem["linhas"] == []


def test_a_lavagem_vencida_pela_mais_antiga_e_por_cliente():
    f = _vista()["farol"]
    assert (f["n"], f["total"], f["cont"]["sv_venc"], f["cont"]["na"]) == (3, 40, 1, 7)
    assert [(x["usina"], x["dias_lm"], x["venceu_ha"], x["sv"]) for x in f["linhas"]] == [
        ("Usina H", None, 120, "Vencida, não feita"), ("Usina G", 400, 35, "Completa"),
        ("Usina I", 500, 9, "Faltou no ano anterior")]
    assert [(c["rot"], c["valor"]) for c in f["graf"]["cols"]] == [("Cliente B", 2), ("Cliente A", 1)]
    assert _vista(farol=dict(_partes()["farol"], vencidas=[]))["farol"]["graf"] is None       # sem coluna, sem gráfico


def test_os_pagamentos_atrasados_e_os_que_vencem_em_7_dias():
    p = _vista()["pag"]
    assert (p["n"], p["valor"], p["valor_mil"], p["breve"], p["valor_breve"]) == (2, "R$ 21.500", "R$ 21,5 mil", 2, "R$ 1.100")
    assert [(b["r"], b["v"], b["al"]) for b in p["hb"]] == [("Atrasadas", "2", True), ("Vencem em 7 dias", "2", False),
                                                            ("A vencer", "5", False), ("Sem data prevista", "1", False)]
    assert [(x["cliente"], x["prev"], x["dias"], x["valor"]) for x in p["linhas"]] == [
        ("", "01/11", 52, "R$ 20.000"), ("Cliente A", "10/12", 13, "R$ 1.500")]                # a mais atrasada primeiro
    assert [(x["cliente"], x["em"]) for x in p["linhas_breve"]] == [("Cliente A", "hoje"), ("Cliente B", "em 5 dias")]


def test_as_pendencias_e_os_links_delas():
    pend = _vista()["pend"]
    assert [(k["rot"], k["val"], k["pede"]) for k in pend] == [
        ("Fornecedores não liberados", "3", True), ("Documentos vencidos", "20", True), ("Danos em aberto", "4", False),
        ("Fila de prioridades", "9", False), ("Contratos anuais com alerta", "1", False), ("Segurança das OS", None, False)]
    assert [k["nota"] for k in pend[:5]] == ["1 com serviço em andamento", "de fornecedores · 18 de colaboradores",
                                             "1.164 módulos a repor · 2 há mais de 30 dias", "5 ainda sem cotação",
                                             "de 2 · 7 usinas com alerta"]
    assert [k["url"] for k in pend] == [V.URLS[u] for u in ("fornecedores", "documentacao", "danos", "prioridades",
                                                           "contratos", "seguranca")]
    # a Segurança das OS fica dita sem número: o mural ainda marca quase toda OS, e um número na capa seria alarme falso
    assert pend[5]["sem"] == "a ligar"
    limpo = _vista(pendencias=dict(_partes()["pendencias"], nao_liberados=0, docs_vencidos=0, docs_vencidos_colab=0,
                                   danos=0, fila=0))["pend"]
    assert [(k["val"], k["pede"], k["nota"]) for k in limpo[:4]] == [("0", False, "todos liberados"), ("0", False, "de fornecedores"),
                                                                     ("0", False, "nenhum dano em aberto"), ("0", False, "fila vazia")]


def test_a_parte_que_nao_veio_diz_o_motivo_e_nao_vira_zero():
    fora = {"ok": False, "motivo": "A cópia do Radar não está neste Nexus."}
    v = _vista(**{k: fora for k in _partes()})
    for parte in ("prog", "serv", "cot", "crit", "farol", "pag"):
        assert v[parte] == fora, parte
    assert [(k["val"], k["sem"]) for k in v["pend"]] == [(None, "sem leitura")] * 5 + [(None, "a ligar")]
    assert all(k["nota"] == fora["motivo"] for k in v["pend"][:5])
    v = V.vista({"lido": True, "partes": {}, "lido_em": "", "renovando": True})                # nem veio: o motivo padrão
    assert v["espera"] and v["prog"] == {"ok": False, "motivo": "O cronograma da Zeladoria não foi lido agora."}
    assert v["pag"]["motivo"] == "As parcelas do Financeiro não foram lidas agora." and v["pend"][0]["nota"] == "sem leitura agora"
    assert V.vista({"lido": False}) == {"lido": False, "espera": True}


# ── a página ───────────────────────────────────────────────────────────────────
def test_o_administrador_abre_o_inicio_da_zeladoria_pelo_seletor(app, cliente):
    Z.atualizar(app, _fontes())
    html = _entrar(cliente).get("/?setor=zeladoria").get_data(as_text=True)
    assert 'id="ip"' in html and 'data-espera="0"' in html and "inicio-zeladoria.css" in html and "inicio-setor.css" in html
    for texto in ("Programação · semana de 21/12 a 27/12", "Serviços atrasados", "Cotações esperando decisão",
                  "Usinas em estado crítico", "Lavagem vencida, não feita", "Pagamentos atrasados", "Vencem em 7 dias",
                  "Fornecedores não liberados", "Documentos vencidos", "Danos em aberto", "Fila de prioridades",
                  "Contratos anuais com alerta", "Segurança das OS", "De onde vêm os números"):
        assert texto in html, texto
    assert "A semana de 21/12 a 27/12 tem <b>2 serviços programados</b> e o cronograma carrega <b>1 atrasado</b>." in html
    assert "Dos 5 serviços em andamento, <b>2 estão atrasados</b>." in html
    assert "Esperam decisão <b>5 cotações</b> (2 com o Analista e 3 com o Head) e <b>3 usinas</b> estão em estado crítico" in html
    for gaveta in ("prog", "serv", "cot", "crit", "farol", "pag"):
        assert f'data-abre="{gaveta}"' in html and f'id="ip-gav-{gaveta}" hidden' in html
    assert "1 rodada está aberta: 4 venceram sem fechar e 2 foram fechadas." in html
    assert "1 usina está sem roçagem nem lavagem, com um ano de contrato já fechado." in html
    assert "sem lavagem registrada" in html and "o orçamento do mês contra a meta" in html      # dito: ficou de fora


def test_nasce_so_para_o_administrador_o_setor_zeladoria_ainda_nao_ve(app, cliente, monkeypatch):
    """26/12/2026: o Início nasce como os outros nasceram, só para o administrador ("Ver o Início como"); vai ao time da
    Zeladoria quando o Levi olhar no ar e mandar liberar (aí o `False` do registro vira `True`, e este teste muda)."""
    from nexus import inicio as INI
    from nexus.auth import setor_telas
    from nexus.cadastro import setor_ids as SID
    assert ("zeladoria", "ZELADORIA", "nexus.inicio.zeladoria", False) in INI.INICIOS
    assert INI.disponiveis(False, SID.ZELADORIA) == []
    assert "zeladoria" in [d["parte"] for d in INI.disponiveis(True, None)]
    Z.atualizar(app, _fontes())
    monkeypatch.setattr(setor_telas, "acesso", lambda: {"tudo": True, "telas": set(), "erro": "",
                                                        "setor": {"id": SID.ZELADORIA, "nome": "Zeladoria"}})
    c = _entrar(cliente, admin=False)
    html = c.get("/?setor=zeladoria").get_data(as_text=True)
    assert 'id="ip"' not in html and "Telas prontas" in html and c.get("/?parte=zeladoria").status_code == 404


def test_o_bloco_sozinho_vem_marcado_para_o_script_trocar(app, cliente):
    Z.atualizar(app, _fontes())
    r = _entrar(cliente).get("/?parte=zeladoria")
    assert r.headers.get("X-Nexus-Parte") == "inicio-zeladoria"
    html = r.get_data(as_text=True)
    assert html.lstrip().startswith("<section") and "<html" not in html and "Serviços atrasados" in html


def test_sem_leitura_nenhuma_a_pagina_abre_dizendo_que_esta_lendo(cliente):
    html = _entrar(cliente).get("/?setor=zeladoria").get_data(as_text=True)
    assert 'data-espera="1"' in html and "Lendo o cronograma" in html and "ip-fileira--zel" not in html


def test_na_pagina_a_parte_que_nao_veio_diz_sem_leitura_agora(app, cliente):
    fora = {"ok": False, "motivo": "Os nomes de cliente reservados da Zeladoria não foram lidos agora."}
    Z.atualizar(app, _fontes(farol=fora, pendencias=fora))
    html = _entrar(cliente).get("/?setor=zeladoria").get_data(as_text=True)
    assert html.count("sem leitura agora") == 1 and html.count(">sem leitura<") == 5 and fora["motivo"] in html
    assert "Serviços atrasados" in html and 'data-abre="farol"' not in html and 'id="ip-gav-farol"' not in html
    assert 'data-abre="crit"' in html and ">a ligar<" in html


def test_a_fonte_que_quebra_nao_derruba_as_outras(app, cliente):
    def quebra(_app):
        raise RuntimeError("fora do ar")
    Z.atualizar(app, dict(_fontes(), cotacoes=quebra))
    v = Z.bloco(app)
    assert v["cot"] == {"ok": False, "motivo": "Não respondeu agora (RuntimeError)."} and v["prog"]["ok"] and v["pag"]["ok"]
    assert _entrar(cliente).get("/?setor=zeladoria").status_code == 200


def test_a_leitura_que_falha_depois_nao_apaga_a_boa_de_antes(app):
    Z.atualizar(app, _fontes())
    Z.atualizar(app, _fontes(andamento={"ok": False, "motivo": "Os serviços em andamento não foram lidos agora."}))
    v = Z.bloco(app)
    assert v["serv"]["ok"] and v["serv"]["n"] == 5 and "andamento" in v["atrasos"]


def test_nos_testes_a_copia_nao_le_nada_sozinha(app, monkeypatch):
    chamadas = []
    monkeypatch.setattr(Z._C, "fontes", {k: (lambda _a, k=k: chamadas.append(k) or {"ok": True}) for k in Z.FONTES})
    assert Z.bloco(app) == {"lido": False, "espera": True} and chamadas == []


def test_cada_link_do_bloco_abre_uma_tela_da_zeladoria_que_existe(app, cliente):
    Z.atualizar(app, _fontes())
    html = _entrar(cliente).get("/?parte=zeladoria").get_data(as_text=True)
    links = {u.replace("&amp;", "&") for u in re.findall(r'href="(/t/[^"]+)"', html)}
    assert links == set(V.URLS.values())                           # as seis gavetas e as seis pendências, e mais nada
    no_menu = {f"/t/{t.id}/{tela.id}" for t in app.extensions["nexus_torres"] for tela in t.telas}
    mapa = app.url_map.bind("localhost")
    for url in sorted(links):
        caminho = url.split("?")[0]
        mapa.match(caminho, method="GET")                          # NotFound se a rota não existir
        assert caminho in no_menu and caminho.startswith("/t/zeladoria/"), url
    assert "/t/zeladoria/servicos?sub=andamento" in links          # a sub-aba dona dos serviços atrasados


# ── as fontes, sobre um Radar de mentira ─────────────────────────────────────────────────────
@pytest.fixture
def radar(monkeypatch):
    rf, apps = X.rf_de_mentira(1, HOJE_RADAR)
    r = CR.Radar(CR.estado.montar(rf), HOJE_RADAR, CR.apelidos_de_cliente(X.APELIDOS))
    monkeypatch.setattr(Z, "_radar", lambda app: r)
    monkeypatch.setattr(Z, "_servicos_app", lambda app: (apps, ""))
    return r, apps


def test_cada_fonte_diz_o_numero_que_a_conta_do_radar_deu(app, radar):
    r, apps = radar
    p = {k: f(app) for k, f in Z.FONTES.items()}
    assert all(x["ok"] for x in p.values())
    json.dumps(p, allow_nan=False)                                  # vai para a página: sem NaN e sem objeto do Radar
    linha = [i for i in r.itensLinhaDoTempo() if i["status"] != "feito"]
    assert len(p["programacao"]["itens"]) == len(linha) > 20 and date.fromisoformat(p["programacao"]["hoje"])
    assert not any(i["status"] == "feito" for i in p["programacao"]["itens"])
    ea = r.emAndamento(apps)
    tipos = [x["tipo"] for x in p["andamento"]["itens"]]
    assert len(tipos) == len(ea["cot"]) + len(ea["rota"]) + len(ea["plan"]) + len(ea["app"])
    assert (tipos.count("rota"), tipos.count("plan"), tipos.count("app")) == (len(ea["rota"]), len(ea["plan"]), len(apps))
    assert p["andamento"]["paradas"] == ea["rotaParadas"] and p["andamento"]["aviso_app"] == ""
    assert any(x["atrasado"] for x in p["andamento"]["itens"]) and all(x["atrasado"] for x in p["andamento"]["itens"] if x["vencidas"])
    ativas = [c for c in r.cotacoesComRank()]
    assert sum(1 for c in p["cotacoes"]["itens"] if c["quem"] == "analista") == \
        sum(1 for c in ativas if c["statusAnalista"] == "Aguardando Análise") > 0
    assert p["cotacoes"]["head_usinas"] == r.familiaPendencias()["head"]
    assert sum(p["cotacoes"]["rodadas"].values()) == len(r.periodosAtivos())
    assert all(isinstance(c["dias"], int) and c["dias"] >= 0 for c in p["cotacoes"]["itens"])
    k = p["criticidade"]
    assert len(k["linhas"]) == len(r.criticidadeAtivos())
    assert sum(1 for x in k["linhas"] if x["classe"] == "tint-critical" and not x["recente"]) == len(r.criticidadeCriticas())
    f, d = p["farol"], r.analiseFiltrados()
    assert (f["n"], f["do_cliente"]) == (len(d["semCliente"]), len(d["comCliente"])) and set(f["cont"]) == set(CR.ANALISE_IND)
    assert len(f["vencidas"]) == f["cont"]["lm_venc"] and all(x["venceu_ha"] >= 0 for x in f["vencidas"])
    g = p["pagamentos"]
    assert sum(g["cont"].values()) == len(r.financeiroAtivos())
    assert (len(g["atrasadas"]), len(g["breve"])) == (g["cont"].get("Atrasado", 0), g["cont"].get("Vence em breve", 0))
    assert all(x["dias"] > 0 for x in g["atrasadas"]) and all(0 <= x["dias"] <= 7 for x in g["breve"])
    q = p["pendencias"]
    assert q["nao_liberados"] >= q["nao_liberados_em_servico"] and q["danos"] >= q["danos_mais30"]
    assert q["fila"] == len(r.filaPrioridadeAtiva()) >= q["fila_sem_cotacao"] and q["contratos"] == len(r.contratosAtivos())


def test_a_espera_do_head_conta_da_analise_e_a_analisada_hoje_espera_zero_dias(app, monkeypatch):
    """A do Head conta da análise; sem essa data (ou com ela ilegível), da cotação. O caso que os dados de mentira
    acharam em 26/12/2026: a analisada hoje caía na data da cotação (o 0 valia "sem data"), e a de amanhã dava -1."""
    def cot(data, analista, status="Aprovado p/ Head Zeladoria"):
        return {"usina": "Usina Um", "servico": "ROÇAGEM", "data": data, "dataAnalista": analista,
                "statusAnalista": status, "statusHead": "Aguardando Decisão"}

    class Radar:
        hoje = lambda self: HOJE_RADAR                                              # noqa: E731
        usinasAtivas = periodosAtivos = lambda self: []                             # noqa: E731
        usinaPorNome = lambda self, nome: None                                      # noqa: E731
        familiaPendencias = lambda self: {"head": 1}                                # noqa: E731
        cotacoesComRank = lambda self: [                                            # noqa: E731
            cot("2026-12-01", HOJE_RADAR), cot("2026-12-01", "2026-12-20T12:30:00Z"), cot("2026-12-01", None),
            cot("2026-12-01", "sem data"), cot("2026-12-01", "2026-12-27"), cot("2026-12-16", None, "Aguardando Análise"),
            cot("2026-12-01", "2026-12-02", "Reprovado")]
    monkeypatch.setattr(Z, "_radar", lambda app: Radar())
    p = Z.FONTES["cotacoes"](app)
    assert [(c["quem"], c["dias"]) for c in p["itens"]] == [("head", 0), ("head", 6), ("head", 25), ("head", 25),
                                                            ("head", 0), ("analista", 10)]


def test_nome_de_fornecedor_e_de_pessoa_nao_sai_da_fonte_nem_chega_a_pagina(app, cliente, radar):
    """O dado da Zeladoria é reservado (o fornecedor MEI é o nome de uma pessoa): a capa mostra a usina, o cliente e o
    serviço. Nos dados de mentira todo fornecedor é "Fornecedor NN" e todo colaborador, "Colaborador NN"."""
    texto = json.dumps({k: f(app) for k, f in Z.FONTES.items()}, ensure_ascii=False)
    assert "Fornecedor " not in texto and "Colaborador " not in texto
    Z.atualizar(app)                                                # as fontes de verdade, sobre o Radar de mentira
    html = _entrar(cliente).get("/?setor=zeladoria").get_data(as_text=True)
    assert 'data-espera="0"' in html and "sem leitura agora" not in html
    assert "Fornecedor 0" not in html and "Fornecedor 1" not in html and "Colaborador 0" not in html
    assert "Alfa Solar" in html                                     # o cliente aparece


def test_sem_o_livro_do_app_os_outros_servicos_seguem_com_o_aviso(app, cliente, radar, monkeypatch):
    monkeypatch.setattr(Z, "_servicos_app", lambda app: ([], "o Nexus está lendo os dados do SSO agora"))
    p = Z.FONTES["andamento"](app)
    assert p["ok"] and p["aviso_app"] and not any(x["tipo"] == "app" for x in p["itens"]) and len(p["itens"]) > 20
    Z.atualizar(app)
    assert "Os serviços do App não entraram nesta leitura." in _entrar(cliente).get("/?setor=zeladoria").get_data(as_text=True)


# ── de onde o Radar do servidor sai ─────────────────────────────────────────────────────────
def _torre_de_mentira(monkeypatch, apelidos=X.APELIDOS, gravando=False):
    """A leitura da torre e os textos reservados, de mentira: devolve as chamadas feitas."""
    from nexus.dados import textos_reservados as TR
    from nexus.zeladoria import gravacao, leitura
    from nexus.zeladoria import tabelas as T
    rf, _apps = X.rf_de_mentira(2, HOJE_RADAR)
    feito = {"estado": 0, "linhas": [], "trava": 0}
    dentro = threading.local()

    class Trava:
        def __enter__(self):
            dentro.sim = True
            feito["trava"] += 1

        def __exit__(self, *a):
            dentro.sim = False
            return False

    def estado(config):
        feito["estado"] += 1
        return {"abas": {T.aba_da_view(v): linhas for v, linhas in rf.items()}}
    de_verdade = leitura.linhas

    def linhas(est, view, filtros, ordem, quem):
        feito["linhas"].append((view, getattr(dentro, "sim", False), quem))
        return de_verdade(est, view, filtros, ordem, quem)
    monkeypatch.setattr(leitura, "estado", estado)
    monkeypatch.setattr(leitura, "linhas", linhas)
    monkeypatch.setattr(gravacao, "ativo", lambda config: gravando)
    monkeypatch.setattr(gravacao, "do_app", lambda config: type("G", (), {"_trava": Trava()})())
    monkeypatch.setattr(TR, "ler", lambda area: {"textos": {CR.FICHA_DOS_APELIDOS: apelidos} if apelidos else {},
                                                 "erro": "" if apelidos else "Recusada: sem a chave"})
    return feito, rf


def test_o_radar_do_servidor_le_o_estado_da_torre_uma_vez_por_releitura(app, monkeypatch):
    feito, rf = _torre_de_mentira(monkeypatch)
    with app.app_context():
        p = {k: f(app) for k, f in Z.FONTES.items() if k != "andamento"}        # seis fontes, um Radar só
        assert all(x["ok"] for x in p.values()) and feito["estado"] == 1 and feito["trava"] == 0
        assert [v for v, _d, _q in feito["linhas"]] == list(CR.estado.VIEWS)    # só as tabelas que as contas usam
        assert all(q == {"status": "aprovado", "papel": "HEAD"} for _v, _d, q in feito["linhas"])
        r = Z._radar(app)
        assert r.hoje() == CR.agora_do_clone() and len(r.state["usinas"]) == len(rf["rf_usinas"])
        Z.limpar()                                                              # a cópia limpa relê o estado
        assert Z._radar(app) is not r and feito["estado"] == 2


def test_com_a_gravacao_ligada_as_linhas_sao_copiadas_com_a_trava_do_gravador(app, monkeypatch):
    """O estado com a gravação ligada é o vivo do gravador: sem a trava, a conta leria uma linha no meio de uma gravação."""
    feito, _rf = _torre_de_mentira(monkeypatch, gravando=True)
    with app.app_context():
        assert Z.FONTES["pendencias"](app)["ok"]
    assert feito["trava"] == 1 and len(feito["linhas"]) == len(CR.estado.VIEWS) and all(d for _v, d, _q in feito["linhas"])


def test_sem_os_nomes_de_cliente_reservados_a_fonte_diz_que_nao_leu(app, monkeypatch):
    """Sem os apelidos de cliente o Farol e as cotações casariam menos usinas do que a tela: melhor "sem leitura agora"
    do que um número que a tela desmente."""
    _torre_de_mentira(monkeypatch, apelidos="")
    with app.app_context():
        for nome, fonte in Z.FONTES.items():
            p = fonte(app)
            assert p["ok"] is False and p["motivo"].startswith("Os nomes de cliente reservados da Zeladoria não foram lidos"), nome


def test_sem_a_copia_do_radar_a_fonte_diz_o_motivo_em_portugues(app, monkeypatch):
    from nexus.zeladoria import leitura

    def fora(config):
        raise leitura.BancoFora("o banco da Zeladoria não respondeu agora")
    monkeypatch.setattr(leitura, "estado", fora)
    with app.app_context():
        assert Z.FONTES["farol"](app) == {"ok": False, "motivo": "O banco da Zeladoria não respondeu agora"}
    Z.atualizar(app)                                                # e a página inteira abre, parte a parte sem leitura
    v = Z.bloco(app)
    assert v["lido"] and not any(v[k]["ok"] for k in ("prog", "serv", "cot", "crit", "farol", "pag"))
    assert [k["sem"] for k in v["pend"]] == ["sem leitura"] * 5 + ["a ligar"]


def test_os_servicos_do_app_vem_do_livro_do_app_sem_os_links_da_tela(app, monkeypatch):
    from nexus.sso import gravacao as SG
    from nexus.torres.zeladoria import os_campo
    pedidos = []

    def sem_link(abas, hoje):
        pedidos.append((abas, hoje))
        return [{"codigo": "S7", "status": "em_campo"}]
    monkeypatch.setattr(os_campo, "em_andamento_sem_link", sem_link)
    monkeypatch.setattr(SG, "do_app", lambda config: type("G", (), {"_trava": threading.RLock(), "estado": {"abas": {"x": 1}}})())
    assert Z._servicos_app(app) == ([{"codigo": "S7", "status": "em_campo"}], "")
    assert pedidos[0][0] == {"x": 1} and isinstance(pedidos[0][1], date)
    # a rota do clone segue entregando os dois links de cada serviço (a tela dele e a revisão)
    with app.test_request_context("/t/zeladoria/os-campo"):
        s = os_campo.em_andamento({}, date(2026, 12, 26))[0]
    assert s["tela"].endswith("/t/zeladoria/os-campo?q=S7") and s["revisar"].endswith("/t/zeladoria/os-campo/servico/S7")

    def fora(config):
        raise SG.ForaDoAr("este Nexus não guarda o SSO")
    monkeypatch.setattr(SG, "do_app", fora)
    assert Z._servicos_app(app) == ([], "este Nexus não guarda o SSO")


def test_o_modulo_cumpre_o_contrato_do_registro(app):
    from pathlib import Path
    assert (Z.NOME, Z.TEMPLATE, Z.CSS) == ("Zeladoria", "_inicio_zeladoria.html", "inicio-zeladoria.css")
    assert set(Z.FONTES) == {"programacao", "andamento", "cotacoes", "criticidade", "farol", "pagamentos", "pendencias"}
    assert Z.VALIDADE_S == 300 and callable(Z.aquecer) and callable(Z.bloco)
    assert (Path(app.static_folder) / Z.CSS).is_file() and app.jinja_env.get_template(Z.TEMPLATE)
    assert set(V.vista({"lido": True, "partes": _partes()})) == {"lido", "espera", "lido_em", "urls", "prog", "serv", "cot",
                                                                "crit", "farol", "pag", "pend", "atrasos"}
