"""Torre COS: a tela Ocorrências (22/10/2026) — cada ocorrência cumpriu as cinco etapas no prazo?

O Andamento da Ronda COS diz quando cada etapa aconteceu (`GET /api/nexus/<cliente>/ocorrencias`); o prazo da spec R04 e
o veredito são do Nexus (nexus/cos/ocorrencias.py). Nada aqui vai à rede, e os dados são fictícios."""
from datetime import datetime

import pytest

from nexus.cos import andamento as AND
from nexus.cos import ocorrencias as OC

CHAVE = "chave-de-teste-do-andamento"
AGORA = datetime(2026, 10, 22, 15, 0, tzinfo=AND._BRT)
ENVIO = {"grupos": "regioes", "desde": "2026-10-21T13:04:00-03:00"}


def _oc(registro="r1", **mudar):
    o = {
        "registro": registro, "os": "90001", "usina": "Usina Exemplo Um", "usina_codigo": "EX-UM100", "regiao": "Região A",
        "equipamentos": [], "tipo_falha": "Desligamento de usina", "severidade": "CRITICO", "severidade_rotulo": "Crítico",
        "estado": "NORMALIZADO", "estado_rotulo": "Normalizada", "aberta": False,
        "inicio": "2026-10-22T09:00:00-03:00", "registrada_em": "2026-10-22T09:10:00-03:00", "registrada_por": "pessoa",
        "os_aberta_em": "2026-10-22T09:12:00-03:00",
        "cliente_informado": {"em": "2026-10-22T09:06:00-03:00", "por": "flash"},
        "campo": {"acionado_em": None, "acionado_por": None, "escalonado_em": None},
        "normalizada": {"fim": "2026-10-22T09:18:00-03:00", "declarada_em": "2026-10-22T09:20:00-03:00", "por": "religamento_remoto"},
        "volta_informada": {"em": "2026-10-22T09:21:00-03:00", "por": "flash"},
        "encerrada_em": None,
    }
    o.update(mudar)
    # Desde 11/11/2026 os prazos contam de quando o COS viu (`detectada_em`): sem dizer, o caso a viu no início da falha,
    # e os vereditos destes testes medem o mesmo de antes. Os casos do relógio novo dizem a hora (mais abaixo).
    o.setdefault("detectada_em", o.get("inicio"))
    return o


def _etapa(o, nome, envio=ENVIO):
    return OC.linha(o, envio, AGORA).etapas[nome]


def _dados(ocorrencias, **mudar):
    d = {"versao": 1, "cliente": "Cliente A", "gerado_em": "2026-10-22T15:00:00-03:00",
         "desde": "2026-10-15T15:00:00-03:00", "envio_ao_cliente": ENVIO, "truncado": False, "ocorrencias": ocorrencias}
    d.update(mudar)
    return d


@pytest.fixture(autouse=True)
def _limpa():
    AND.limpar_cache()
    yield
    AND.limpar_cache()


@pytest.fixture
def ligada(app):
    app.config.update(NEXUS_COS_ANDAMENTO_URL="http://andamento.exemplo:3002", NEXUS_COS_ANDAMENTO_CHAVE=CHAVE,
                      NEXUS_COS_ANDAMENTO_CLIENTES="Cliente A,Cliente B")
    return app


def _servir(monkeypatch, respostas: dict):
    pedidos = []

    def pedir(f, caminho, timeout=AND.TIMEOUT_S):
        pedidos.append(caminho)
        r = respostas.get(caminho)
        if isinstance(r, Exception):
            raise r
        if r is None:
            raise AND.FonteErro("o Andamento não tem este cliente, ou a rota do Nexus está desligada lá")
        return r
    monkeypatch.setattr(AND, "_pedir", pedir)
    return pedidos


# --- o prazo e o veredito ---------------------------------------------------------------------------------------------

def test_os_prazos_sao_os_da_spec_e_contam_do_inicio():
    assert OC.PRAZOS["informado"].minutos == 15 and OC.PRAZOS["campo"].minutos == 30
    assert all(p.porque.startswith("R04") for p in OC.PRAZOS.values())
    assert OC.CONTA_DE == "inicio"


def test_cliente_informado_no_prazo_e_fora_dele():
    e = _etapa(_oc(), "informado")
    assert (e.estado, e.rotulo, e.tom, e.detalhe) == ("no_prazo", "09:06", "ok", "flash · em 6 min")
    e = _etapa(_oc(cliente_informado={"em": "2026-10-22T10:02:00-03:00", "por": "fotografia"},
                   volta_informada={"em": "2026-10-22T10:30:00-03:00", "por": "flash"}), "informado")
    assert (e.estado, e.tom) == ("fora", "critico") and e.detalhe == "fotografia · em 1 h 02 (prazo 15 min)"


def test_cliente_informado_correndo_atrasado_e_nunca():
    aberta = dict(estado="EM_CAMPO", estado_rotulo="Técnico acionado", aberta=True, cliente_informado=None, normalizada=None)
    e = _etapa(_oc(inicio="2026-10-22T14:55:00-03:00", **aberta), "informado")
    assert (e.estado, e.rotulo, e.tom, e.detalhe) == ("pendente", "aguardando", "info", "faltam 10 min")
    e = _etapa(_oc(inicio="2026-10-22T14:00:00-03:00", **aberta), "informado")
    assert (e.estado, e.tom, e.detalhe) == ("atrasada", "critico", "há 1 h 00 (prazo 15 min)")
    e = _etapa(_oc(inicio="2026-10-22T14:00:00-03:00", **{**aberta, "os": None}), "informado")
    assert e.estado == "atrasada" and "ainda sem OS" in e.detalhe
    e = _etapa(_oc(cliente_informado=None, volta_informada=None), "informado")
    assert (e.estado, e.rotulo, e.detalhe) == ("nao_informado", "não avisado", "fechou sem aviso ao cliente")


def test_no_religamento_remoto_o_cliente_sabe_pelo_aviso_da_volta():
    # decisão do dono, 21/10/2026: o religamento remoto vai ao cliente só pela normalização
    e = _etapa(_oc(cliente_informado=None, volta_informada={"em": "2026-10-22T09:04:00-03:00", "por": "flash"}), "informado")
    assert (e.estado, e.rotulo, e.detalhe) == ("no_prazo", "09:04", "flash da volta · em 4 min")
    # a volta avisada DEPOIS do aviso da ocorrência não muda nada
    e = _etapa(_oc(), "informado")
    assert e.detalhe == "flash · em 6 min"


def test_o_prazo_se_compara_em_minutos_inteiros():
    e = _etapa(_oc(campo={"acionado_em": "2026-10-22T09:30:40-03:00", "acionado_por": "pessoa", "escalonado_em": None}), "campo")
    assert (e.estado, e.detalhe) == ("no_prazo", "por pessoa · em 30 min")
    e = _etapa(_oc(campo={"acionado_em": "2026-10-22T09:31:00-03:00", "acionado_por": "pessoa", "escalonado_em": None}), "campo")
    assert (e.estado, e.detalhe) == ("fora", "por pessoa · em 31 min (prazo 30 min)")


def test_cliente_informado_nao_se_mede_antes_do_envio_sem_grupo_e_no_alarme():
    e = _etapa(_oc(inicio="2026-10-20T09:00:00-03:00"), "informado")
    assert (e.estado, e.detalhe) == ("nao_medido", "antes de o Andamento mandar ao cliente")
    e = _etapa(_oc(), "informado", envio={"grupos": "nenhum", "desde": None})
    assert (e.estado, e.detalhe) == ("nao_medido", "o Andamento não manda a este cliente")
    e = _etapa(_oc(estado="DETECTADO", aberta=True, cliente_informado=None), "informado")
    assert e.estado == "nao_medido" and "não confirmado" in e.detalhe


def test_o_escalonamento_automatico_nao_e_acionamento_de_campo():
    e = _etapa(_oc(campo={"acionado_em": None, "acionado_por": None, "escalonado_em": "2026-10-22T09:15:00-03:00"}), "campo")
    assert (e.estado, e.rotulo, e.tom) == ("so_automatico", "só automático", "alerta")
    assert "09:15" in e.detalhe and "sem acionamento registrado por pessoa" in e.detalhe


def test_campo_acionado_nao_precisou_e_sem_campo():
    e = _etapa(_oc(campo={"acionado_em": "2026-10-22T09:20:00-03:00", "acionado_por": "criacao_da_os", "escalonado_em": None}), "campo")
    assert (e.estado, e.rotulo, e.detalhe) == ("no_prazo", "09:20", "OS com religamento local · em 20 min")
    e = _etapa(_oc(campo={"acionado_em": "2026-10-22T09:45:00-03:00", "acionado_por": "pessoa", "escalonado_em": None}), "campo")
    assert (e.estado, e.detalhe) == ("fora", "por pessoa · em 45 min (prazo 30 min)")
    e = _etapa(_oc(), "campo")                                                # voltou em 18 min, de longe
    assert (e.estado, e.rotulo, e.tom, e.detalhe) == ("nao_precisou", "não precisou", "neutro", "normalizada em 18 min")
    e = _etapa(_oc(normalizada={"fim": "2026-10-22T11:10:00-03:00", "declarada_em": None, "por": "pessoa"}), "campo")
    assert (e.estado, e.tom, e.detalhe) == ("sem_campo", "alerta", "normalizada em 2 h 10, sem acionamento")
    e = _etapa(_oc(aberta=True, normalizada=None, inicio="2026-10-22T14:20:00-03:00"), "campo")
    assert (e.estado, e.detalhe) == ("atrasada", "há 40 min (prazo 30 min)")


def test_detectada_normalizada_e_encerrada_dizem_o_que_houve():
    x = OC.linha(_oc(), ENVIO, AGORA)
    assert (x.etapas["detectada"].rotulo, x.etapas["detectada"].detalhe) == ("09:00", "registrada 10 min depois · OS aberta 09:12")
    n = x.etapas["normalizada"]
    assert (n.rotulo, n.tom) == ("09:18", "ok")
    assert n.detalhe == "fora 18 min · declarada 09:20 religamento remoto · cliente avisado 09:21"
    assert (x.etapas["encerrada"].estado, x.etapas["encerrada"].detalhe) == ("aguardando", "a OS ainda não foi finalizada")
    assert OC.linha(_oc(encerrada_em="2026-10-21T10:00:00-03:00"), ENVIO, AGORA).etapas["encerrada"].rotulo == "21/10 10:00"
    assert OC.linha(_oc(os=None, os_aberta_em=None), ENVIO, AGORA).etapas["detectada"].detalhe.endswith("sem OS")


def test_o_placar_conta_so_o_que_se_mede():
    p = OC.painel(AND.Leitura("Cliente A", _dados([
        _oc("a"),                                                                                    # avisada a tempo
        _oc("b", cliente_informado={"em": "2026-10-22T10:00:00-03:00", "por": "fotografia"}),      # avisada tarde
        _oc("c", inicio="2026-10-20T09:00:00-03:00"),                                              # antes do envio: fora da conta
        _oc("d", campo={"acionado_em": None, "acionado_por": None, "escalonado_em": "2026-10-22T09:15:00-03:00"}),
    ])), AGORA)
    assert p.resumo["informado"] == {"cumpriu": 2, "nao_cumpriu": 1, "pendente": 0, "automatico": 0, "medidas": 3, "pct": 67}
    assert p.resumo["campo"]["automatico"] == 1 and p.resumo["campo"]["medidas"] == 0 and p.resumo["campo"]["pct"] is None
    assert p.contagem == {"abertas": 0, "fora": 1, "pendentes": 0, "automatico": 1}
    fora = OC.painel(AND.Leitura("Cliente A", _dados([_oc("a"), _oc("b", cliente_informado=None, volta_informada=None)])), AGORA, "fora")
    assert [x.o["registro"] for x in fora.itens] == ["b"] and fora.total == 2


def test_o_link_abre_a_ocorrencia_no_console_do_nexus():
    assert OC.link_do_console("/t/cos/console", "r 1") == "/t/cos/console?registro=r%201"
    assert OC.link_do_console("", "r1") == "" and OC.link_do_console("/t/cos/console", "") == ""


def test_os_dias():
    assert OC.dias_pedidos("1") == 1 and OC.dias_pedidos("30") == 30
    for v in (None, "", "3", "abc", "31"):
        assert OC.dias_pedidos(v) == 7


# --- a leitura --------------------------------------------------------------------------------------------------------

def test_a_leitura_pede_a_rota_do_ciclo_com_os_dias_e_guarda_a_copia(ligada, monkeypatch):
    pedidos = _servir(monkeypatch, {"/api/nexus/Cliente%20A/ocorrencias?dias=30": _dados([_oc()])})
    lt = AND.ler_ocorrencias(ligada.config, "Cliente A", 30)
    assert lt.dados["ocorrencias"][0]["registro"] == "r1" and not lt.erro
    AND.ler_ocorrencias(ligada.config, "Cliente A", 30)
    assert pedidos == ["/api/nexus/Cliente%20A/ocorrencias?dias=30"]           # 60 s de cópia
    AND.ler_ocorrencias(ligada.config, "Cliente A", 99)                          # fora das opções: o padrão
    assert pedidos[-1].endswith("?dias=7")


def test_outra_versao_das_ocorrencias_e_recusada(ligada, monkeypatch):
    _servir(monkeypatch, {"/api/nexus/Cliente%20A/ocorrencias?dias=7": _dados([], versao=2)})
    lt = AND.ler_ocorrencias(ligada.config, "Cliente A", 7)
    assert lt.dados is None and "versão 2 das ocorrências" in lt.erro


# --- a tela -----------------------------------------------------------------------------------------------------------

def test_a_tela_sem_a_fonte_diz_que_ela_nao_esta_ligada(logado):
    html = logado.get("/t/cos/ocorrencias").get_data(as_text=True)
    assert "ainda não está ligada neste servidor" in html and "NEXUS_COS_ANDAMENTO_CHAVE" in html


def test_a_tela_mostra_o_ciclo_o_placar_e_o_link(ligada, logado, monkeypatch):
    ligada.config["NEXUS_COS_WEB_URL"] = "https://console.exemplo"
    _servir(monkeypatch, {"/api/nexus/Cliente%20A/ocorrencias?dias=7": _dados([
        _oc("r1"),
        _oc("r2", usina="Usina Exemplo Dois", estado="EM_CAMPO", estado_rotulo="Técnico acionado", aberta=True, normalizada=None,
            volta_informada=None, inicio="2026-10-22T13:00:00-03:00", cliente_informado=None,
            campo={"acionado_em": None, "acionado_por": None, "escalonado_em": "2026-10-22T13:15:00-03:00"}),
    ])})
    monkeypatch.setattr(AND, "agora", lambda: AGORA)
    r = logado.get("/t/cos/ocorrencias")
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert "Usina Exemplo Um" in html and "Usina Exemplo Dois" in html and "OS 90001" in html
    assert "só automático" in html and "não avisado" in html and "flash · em 6 min" in html
    assert 'href="/t/cos/console?registro=r1"' in html and ":3000" not in html
    assert "50%" in html                                                         # 1 de 2 avisadas a tempo
    assert 'aria-current="page">Cliente A<' in html and CHAVE not in html
    fora = logado.get("/t/cos/ocorrencias?situacao=fora").get_data(as_text=True)
    # na TABELA: desde 11/11/2026 as usinas do período também aparecem como opção do filtro "Usina"
    tabela = fora.split("<table>", 1)[1]
    assert "Usina Exemplo Dois" in tabela and "Usina Exemplo Um" not in tabela


def test_a_tela_com_o_andamento_fora_do_ar(ligada, logado, monkeypatch):
    _servir(monkeypatch, {})
    html = logado.get("/t/cos/ocorrencias").get_data(as_text=True)
    assert "O Andamento não tem este cliente" in html and CHAVE not in html


# --- o que aconteceu, todos os clientes e o CSV (11/11/2026, pedido do COS) --------------------------------------
# "ajustarmos a visão da aba de ocorrências pra ficar similar a de normalizações (com possibilidade de exportação) … não
# consigo exportar ou ver de bate pronto qq rolou". O Andamento manda o texto com o corte da API das normalizações; aqui
# ele vira a linha curta, o "o que aconteceu" aberto no clique e as colunas do CSV.

def _com_texto(registro="r1", **mudar):
    texto = dict(descricao="UFV: Usina Exemplo Um | Proteção: 27 | Ação: Religamento Remoto | Falha: Usina desligada",
               acao="Religamento Remoto", notas=["Trip 27 no relé", "Religada remotamente"],
               causa={"codigo": "OSCILACAO_REDE_CONCESSIONARIA", "rotulo": "Oscilação na rede da concessionária"},
               informe="Religamento remoto", os_fracttal={"status": 2, "concluida_pct": 40})
    texto.update(mudar)
    return _oc(registro, **texto)


def test_o_que_aconteceu_e_o_status_da_os():
    o = _com_texto()
    assert OC.o_que_aconteceu(o) == "Oscilação na rede da concessionária · Religamento Remoto · Religamento remoto"
    assert OC.status_da_os(o) == "Em verificação"
    assert OC.status_da_os(_oc(os_fracttal=None)) == "Fechada"                   # fora do espelho das abertas
    assert OC.status_da_os(_oc(os=None)) == ""
    # Andamento antigo, sem os campos novos: tudo vazio, e a tela segue como era
    assert OC.o_que_aconteceu(_oc()) == ""


def test_todos_os_clientes_junta_as_leituras_com_o_envio_de_cada_um():
    a = AND.Leitura("Cliente A", _dados([_oc("r1", registrada_em="2026-10-22T09:10:00-03:00")]))
    b = AND.Leitura("Cliente B", _dados([_oc("r2", registrada_em="2026-10-22T11:00:00-03:00")], cliente="Cliente B",
                                        envio_ao_cliente={"grupos": "nenhum", "desde": None}))
    p = OC.painel([a, b], AGORA)
    assert [x.o["registro"] for x in p.itens] == ["r2", "r1"]                    # a registrada mais recente primeiro
    assert [x.cliente for x in p.itens] == ["Cliente B", "Cliente A"]
    # o Cliente B não recebe envio: o aviso dele não se mede; o do A, sim (o envio de cada cliente)
    assert p.itens[0].etapas["informado"].estado != p.itens[1].etapas["informado"].estado
    # a leitura que falhou fica de fora, e as outras seguem
    assert [x.o["registro"] for x in OC.painel([a, AND.Leitura("Cliente C", None, erro="fora")], AGORA).itens] == ["r1"]


def test_o_csv_leva_o_cliente_as_etapas_e_o_que_aconteceu():
    p = OC.painel(AND.Leitura("Cliente A", _dados([_com_texto()])), AGORA)
    [linha] = OC.csv_linhas(p)
    col = dict(zip(OC.CSV_COLUNAS, linha))
    assert col["Cliente"] == "Cliente A" and col["OS"] == "90001" and col["Aberta"] == "não"
    assert col["Início"] == "22/10/2026 09:00" and col["Normalizada"] == "22/10/2026 09:18"
    assert col["Causa"] == "Oscilação na rede da concessionária" and col["Ação"] == "Religamento Remoto"
    assert col["Status no Fracttal"] == "Em verificação" and col["% concluída"] == 40
    assert col["Notas"] == "Trip 27 no relé | Religada remotamente"
    assert len(linha) == len(OC.CSV_COLUNAS)


def test_a_tela_de_todos_os_clientes_mostra_o_que_aconteceu_e_exporta(ligada, logado, monkeypatch):
    _servir(monkeypatch, {
        "/api/nexus/Cliente%20A/ocorrencias?dias=7": _dados([_com_texto("r1")]),
        "/api/nexus/Cliente%20B/ocorrencias?dias=7": _dados([_oc("r2", usina="Usina Exemplo Dois", aberta=True,
                                                                   estado="EM_CAMPO", estado_rotulo="Técnico acionado",
                                                                   normalizada=None)], cliente="Cliente B"),
    })
    monkeypatch.setattr(AND, "agora", lambda: AGORA)
    html = logado.get("/t/cos/ocorrencias?cliente=todos").get_data(as_text=True)
    assert 'aria-current="page">Todos os clientes<' in html
    assert "Usina Exemplo Um" in html and "Usina Exemplo Dois" in html and "Cliente B" in html
    assert "Oscilação na rede da concessionária · Religamento Remoto" in html and "Trip 27 no relé" in html
    # o botão leva ao Excel desde 11/11/2026; o `?formato=csv` continua respondendo (abaixo)
    assert "(Em verificação)" in html and "formato=xlsx" in html
    r = logado.get("/t/cos/ocorrencias?cliente=todos&formato=csv")
    assert r.status_code == 200 and r.mimetype == "text/csv"
    assert 'filename="ocorrencias-todos-7d.csv"' in r.headers["Content-Disposition"]
    texto = r.get_data(as_text=True)
    assert texto.startswith("﻿Cliente;OS;") and "Cliente B" in texto and "Trip 27 no relé | Religada" in texto
    # a situação filtra o CSV como filtra a tela
    so_abertas = logado.get("/t/cos/ocorrencias?cliente=todos&situacao=abertas&formato=csv").get_data(as_text=True)
    assert "Usina Exemplo Dois" in so_abertas and "Usina Exemplo Um" not in so_abertas


def test_a_formula_no_texto_sai_neutralizada_no_csv(ligada, logado, monkeypatch):
    _servir(monkeypatch, {"/api/nexus/Cliente%20A/ocorrencias?dias=7": _dados([_com_texto(notas=["=HYPERLINK(1)"])])})
    texto = logado.get("/t/cos/ocorrencias?cliente=Cliente%20A&formato=csv").get_data(as_text=True)
    assert "'=HYPERLINK(1)" in texto


# --- os filtros da tela Normalizações (11/11/2026, pedido do COS) ---------------------------------------------
# "os filtros que existem em Normalizações, tipo de falha, cliente, usina, criado por, tecnico, status fracttal, lupa de
# pesquisa". Os mesmos nomes no endereço; o cliente é a aba. Os dois nomes vêm da Ronda COS (f860dc3).

def _variadas():
    return [
        _com_texto("r1", os_aberta_por="Operadora Um", tecnico="Tecnico Um"),
        _oc("r2", usina="Usina Exemplo Dois", tipo_falha="Falha de comunicação", os="90002", os_fracttal=None,
            os_aberta_por="Operadora Dois", tecnico="Tecnico Dois", aberta=True, normalizada=None,
            notas=["Roteador reiniciado"]),
        _oc("r3", usina="Usina Exemplo Dois", os=None, os_aberta_por=None, tecnico=None),
    ]


def test_os_filtros_recortam_e_as_opcoes_contam_o_periodo_inteiro():
    lt = AND.Leitura("Cliente A", _dados(_variadas()))
    def ids(**f):
        return [x.o["registro"] for x in OC.painel(lt, AGORA, filtros=f).itens]
    assert ids() == ["r1", "r2", "r3"]
    assert ids(falha="Falha de comunicação") == ["r2"]
    assert ids(usina="Usina Exemplo Dois") == ["r2", "r3"]
    assert ids(criado_por="Operadora Um") == ["r1"] and ids(tecnico="Tecnico Dois") == ["r2"]
    assert ids(status="verificacao") == ["r1"] and ids(status="fechada") == ["r2"] and ids(status="sem_os") == ["r3"]
    assert ids(q="roteador") == ["r2"] and ids(q="90002") == ["r2"] and ids(q="oscilação") == ["r1"]
    assert ids(status="inventado") == ["r1", "r2", "r3"]                         # fora das opções: sem filtro
    p = OC.painel(lt, AGORA, filtros={"usina": "Usina Exemplo Dois"})
    # as opções não encolhem com o filtro; o placar e os números contam o recorte
    assert p.opcoes["usina"] == {"Usina Exemplo Dois": 2, "Usina Exemplo Um": 1}
    assert p.opcoes["criado_por"] == {"Operadora Dois": 1, "Operadora Um": 1}
    assert p.opcoes["status"] == {"processo": 0, "verificacao": 1, "fechada": 1, "sem_os": 1}
    assert p.total == 2 and p.contagem["abertas"] == 1


def test_o_csv_leva_quem_abriu_a_os_e_o_tecnico():
    p = OC.painel(AND.Leitura("Cliente A", _dados(_variadas())), AGORA, filtros={"tecnico": "Tecnico Um"})
    [linha] = OC.csv_linhas(p)
    col = dict(zip(OC.CSV_COLUNAS, linha))
    assert col["Aberta por (operador)"] == "Operadora Um" and col["Técnico"] == "Tecnico Um"


def test_a_tela_tem_os_filtros_e_o_csv_segue_os_filtros(ligada, logado, monkeypatch):
    _servir(monkeypatch, {"/api/nexus/Cliente%20A/ocorrencias?dias=7": _dados(_variadas())})
    monkeypatch.setattr(AND, "agora", lambda: AGORA)
    html = logado.get("/t/cos/ocorrencias?cliente=Cliente%20A&criado_por=Operadora%20Dois").get_data(as_text=True)
    for rotulo in ("Tipo de falha", "Usina", "Criado por", "Técnico", "Status Fracttal", "Limpar os filtros"):
        assert rotulo in html
    assert '<option value="Operadora Dois" selected>' in html
    assert "Usina Exemplo Dois" in html and "OS 90001" not in html
    csv_ = logado.get("/t/cos/ocorrencias?cliente=Cliente%20A&criado_por=Operadora%20Dois&formato=csv").get_data(as_text=True)
    assert "Operadora Dois" in csv_ and "Operadora Um" not in csv_


# --- o Excel e o prazo da leitura (11/11/2026) -----------------------------------------------------------------------
# O dono: "melhora a exportação do CSV, está muito feia" e "Thopen: o Andamento não respondeu (TimeoutError)".

def test_a_leitura_do_ciclo_espera_20_s_e_nao_os_5_das_outras(ligada, monkeypatch):
    prazos = []

    def pedir(f, caminho, timeout=AND.TIMEOUT_S):
        prazos.append(timeout)
        return _dados([_oc()])
    monkeypatch.setattr(AND, "_pedir", pedir)
    AND.ler_ocorrencias(ligada.config, "Cliente A", 30)
    assert prazos == [AND.TIMEOUT_OCORRENCIAS_S] and AND.TIMEOUT_OCORRENCIAS_S == 20 > AND.TIMEOUT_S


def test_o_excel_tem_o_recorte_em_cima_as_horas_como_data_e_o_veredito_em_palavras(ligada, logado, monkeypatch):
    import io
    from datetime import datetime as dt

    from openpyxl import load_workbook

    from nexus.cos import ocorrencias_planilha as OP
    _servir(monkeypatch, {"/api/nexus/Cliente%20A/ocorrencias?dias=7": _dados(_variadas())})
    monkeypatch.setattr(AND, "agora", lambda: AGORA)
    r = logado.get("/t/cos/ocorrencias?cliente=Cliente%20A&tecnico=Tecnico%20Um&formato=xlsx")
    assert r.status_code == 200 and r.mimetype == OP.MIME
    assert 'filename="ocorrencias-cliente-a-7d.xlsx"' in r.headers["Content-Disposition"]
    ws = load_workbook(io.BytesIO(r.data)).active
    linhas = [[c.value for c in row] for row in ws.iter_rows()]
    assert linhas[0][0] == "Ocorrências do COS"
    assert any("Técnico: Tecnico Um" in str(x[0]) for x in linhas[:5])          # o filtro da tela, escrito em cima
    assert any("momento em que o COS viu" in str(x[0]) for x in linhas[:5])     # de onde os prazos contam
    cab = next(i for i, x in enumerate(linhas) if x[0] == "Cliente")
    col = dict(zip(linhas[cab], linhas[cab + 1]))
    assert len(linhas) == cab + 2                                               # só a linha do filtro
    assert col["OS"] == 90001 and col["Técnico"] == "Tecnico Um"
    assert isinstance(col["Início da falha"], dt) and col["Início da falha"] == dt(2026, 10, 22, 9, 0)
    assert col["Aviso no prazo?"] == "No prazo" and col["Minutos até informar"] == 6 and col["Prazo do aviso (min)"] == 15
    assert col["Prazos contam"] == "da hora em que o COS viu"
    assert col["Notas"] == "Trip 27 no relé\nReligada remotamente"
    assert ws.freeze_panes == f"A{cab + 2}" and ws.auto_filter.ref.startswith(f"A{cab + 1}:")
    assert "formato=xlsx" in logado.get("/t/cos/ocorrencias?cliente=Cliente%20A").get_data(as_text=True)


def test_o_texto_que_parece_formula_vai_como_texto_no_excel(ligada, logado, monkeypatch):
    import io

    from openpyxl import load_workbook
    _servir(monkeypatch, {"/api/nexus/Cliente%20A/ocorrencias?dias=7": _dados([_com_texto(notas=["=HYPERLINK(1)"])])})
    ws = load_workbook(io.BytesIO(logado.get("/t/cos/ocorrencias?cliente=Cliente%20A&formato=xlsx").data)).active
    celulas = [c for row in ws.iter_rows() for c in row if c.value == "=HYPERLINK(1)"]
    assert celulas and all(c.data_type == "s" for c in celulas)


# --- o relógio dos prazos: quando o COS viu (11/11/2026, decisão do dono) ----------------------------------------------
# Contando do início da falha, o placar dizia 27% "informado no prazo" com 520 dos 530 "fora" avisados: a falha levava
# 25 min até ser registrada e o cliente era avisado ~2 min depois da abertura da OS. O dono: "segue, com prazo de 60 min
# para os da fotografia". ⚠ Controle positivo, feito à mão: com `quando_o_cos_viu` devolvendo o início, o primeiro caso
# fica vermelho; com `prazo_do_aviso` sempre 15, o terceiro.

def test_o_prazo_conta_de_quando_o_cos_viu_e_nao_do_inicio():
    o = _oc(detectada_em="2026-10-22T09:20:00-03:00",
            cliente_informado={"em": "2026-10-22T09:30:00-03:00", "por": "flash"},
            campo={"acionado_em": "2026-10-22T09:45:00-03:00", "acionado_por": "pessoa", "escalonado_em": None})
    x = OC.linha(o, ENVIO, AGORA)
    assert x.relogio == "detectada"
    assert x.etapas["informado"].estado == "no_prazo"                            # 10 min depois de ver (eram 30)
    assert x.etapas["campo"].estado == "no_prazo"                                # 25 min depois de ver (eram 45)
    assert "COS viu 20 min depois" in x.etapas["detectada"].detalhe              # a demora até ver fica à vista


def test_sem_a_hora_em_que_o_cos_viu_vale_o_registro_e_a_linha_diz():
    o = _oc(detectada_em=None, registrada_em="2026-10-22T09:10:00-03:00",
            cliente_informado={"em": "2026-10-22T09:14:00-03:00", "por": "flash"})
    x = OC.linha(o, ENVIO, AGORA)
    assert x.relogio == "registro" and x.etapas["informado"].estado == "no_prazo"
    assert "do registro" in x.etapas["informado"].detalhe


def test_o_que_so_vai_na_fotografia_tem_60_min_e_o_desligamento_15():
    def veredito(codigo, minutos):
        o = _oc(tipo_falha_codigo=codigo, cliente_informado={"em": f"2026-10-22T09:{minutos:02d}:00-03:00", "por": "fotografia"})
        return OC.prazo_do_aviso(o), OC.linha(o, ENVIO, AGORA).etapas["informado"].estado
    assert veredito("FALHA_COMUNICACAO", 45) == (60, "no_prazo")
    assert veredito("INVERSOR_OFFLINE", 59) == (60, "no_prazo")
    assert veredito("DESLIGAMENTO_USINA", 45) == (15, "fora")
    assert veredito("DESLIGAMENTO_INVERSOR", 14) == (15, "no_prazo")
    assert veredito(None, 45) == (15, "fora")                                     # Andamento antigo, sem o código


def test_o_placar_tem_a_demora_ate_o_cos_ver():
    ocs = [_oc("r1", detectada_em="2026-10-22T09:10:00-03:00"), _oc("r2", detectada_em="2026-10-22T09:30:00-03:00"),
           _oc("r3", detectada_em=None)]
    d = OC.painel(AND.Leitura("Cliente A", _dados(ocs)), AGORA).resumo["deteccao"]
    assert (d["n"], d["sem"]) == (2, 1) and d["mediana"] == OC.duracao(30)       # a mediana alta de 10 e 30


# ⚠ 30/11/2026: o "abrir na Ronda COS" ia a `<host do Andamento>:3000`, e com o Andamento em HTTPS
# (`https://andamento.<IP>.sslip.io`, 27/11) o navegador dava ERR_SSL_PROTOCOL_ERROR. Agora abre o Console do Nexus.
def test_com_o_andamento_em_https_o_link_abre_o_console_do_nexus(ligada, logado, monkeypatch):
    ligada.config["NEXUS_COS_ANDAMENTO_URL"] = "https://andamento.10-0-0-1.sslip.io"
    _servir(monkeypatch, {"/api/nexus/Cliente%20A/ocorrencias?dias=7": _dados([_oc("r1")])})
    monkeypatch.setattr(AND, "agora", lambda: AGORA)
    html = logado.get("/t/cos/ocorrencias").get_data(as_text=True)
    assert 'href="/t/cos/console?registro=r1"' in html
    assert "sslip.io:3000" not in html and "andamento.10-0-0-1.sslip.io/console" not in html


def test_sem_o_site_da_ronda_cos_o_link_nao_aparece(ligada, logado, monkeypatch):
    """O Andamento por um nome (não IP) e sem NEXUS_COS_WEB_URL: a moldura só diria "não ligado", então não há link."""
    _servir(monkeypatch, {"/api/nexus/Cliente%20A/ocorrencias?dias=7": _dados([_oc("r1")])})
    monkeypatch.setattr(AND, "agora", lambda: AGORA)
    html = logado.get("/t/cos/ocorrencias").get_data(as_text=True)
    assert "Usina Exemplo Um" in html and "abrir na Ronda COS" not in html and "/t/cos/console?registro" not in html


def test_quem_nao_abre_o_console_nao_ve_o_link(ligada, logado, monkeypatch):
    from nexus.auth import setor_telas as ST
    ligada.config["NEXUS_COS_WEB_URL"] = "https://console.exemplo"
    _servir(monkeypatch, {"/api/nexus/Cliente%20A/ocorrencias?dias=7": _dados([_oc("r1")])})
    monkeypatch.setattr(AND, "agora", lambda: AGORA)
    monkeypatch.setattr(ST, "acesso", lambda: {"tudo": False, "telas": {ST.chave("cos", "ocorrencias")}, "setor": None,
                                               "erro": ""})
    r = logado.get("/t/cos/ocorrencias")
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "Usina Exemplo Um" in html
    assert "abrir na Ronda COS" not in html and "/t/cos/console?registro" not in html
