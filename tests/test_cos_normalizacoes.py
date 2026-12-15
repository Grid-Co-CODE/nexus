"""Torre COS: a tela Normalizações (27/10/2026, Levi: "Gostaria de inserir no COS" a API de normalizações da Ronda COS)
— quando cada usina voltou, pela hora que o COS registrou, e se a OS dela já fechou no Fracttal.

As normalizações vêm do Andamento (`GET /api/normalizacoes`, incremental pelo `cursor`); o Nexus as guarda em memória
pelo `registro` e só filtra e conta (nexus/cos/normalizacoes.py). Nada aqui vai à rede, e os dados são fictícios."""
import urllib.parse

import pytest

from nexus.cos import andamento as AND
from nexus.cos import normalizacoes as NO

CHAVE = "chave-de-teste-do-andamento"
AGORA = AND.instante("2026-10-27T10:00:00-03:00")


def _n(registro, volta="2026-10-27T08:00:00-03:00", inicio="2026-10-27T07:00:00-03:00", fora=60, os="17001",
       cliente="CLIENTE A", usina="Usina Exemplo Um", severidade="ALTO", aberta=None, **mudar):
    n = {"registro": registro, "os": os, "os_relacionadas": [], "cliente": cliente, "usina_codigo": "EX-UM100",
         "usina": usina, "equipamentos": [], "tipo_falha": "FALHA_COMUNICACAO", "tipo_falha_rotulo": "Falha de comunicação",
         "severidade": severidade, "estado": "NORMALIZADO", "normalizada": True, "inicio": inicio, "normalizado_em": volta,
         "fora_min": fora, "hora_real": True, "fim_corrigido": False, "declarada_em": volta, "declarada_por": "pessoa",
         "desfeita_em": None, "encerrada_em": None, "encerrada_por": None, "os_aberta_no_fracttal": aberta,
         "informe": None, "fora_do_escopo_oem": False, "mudou_em": volta,
         "os_aberta_por": "Fulana Operadora", "tecnico": "Beltrano Tecnico"}
    n.update(mudar)
    return n


def _resp(itens, cursor="c1", mais=False, **mudar):
    d = {"versao": 1, "gerado_em": "2026-10-27T10:00:00-03:00", "cursor": cursor, "mais": mais, "normalizacoes": itens}
    d.update(mudar)
    return d


ABERTA = {"status": 2, "concluida_pct": 100, "varrida_em": "2026-10-27T09:43:00-03:00"}
ITENS = [
    _n("r1"),                                                                               # hoje, fechada
    _n("r2", volta="2026-10-19T05:53:00-03:00", inicio="2026-10-19T02:00:00-03:00", fora=233, os="16702",
       usina="Usina Exemplo Dois", cliente="CLIENTE B", severidade="CRITICO", os_aberta_por="Ciclano  Operador",
       tecnico="Tecnica Dois", protecoes=["27ABC", " 59C "], geracao_parou=True,
       detalhes={"descricao": "Ação: Religamento Remoto | Falha: cabine exemplo desligada.", "acao": "Religamento Remoto",
                 "notas": ["Religada remotamente as 06:00, trip exemplo.", "  "]},
       conferencia_da_os={"situacao": "HORA_A_CORRIGIR", "status_os": 1, "tarefas": 2, "concluidas": 2,
                          "inicio_no_fracttal": "2026-10-19T02:00:00-03:00", "diferenca_inicio_min": 0,
                          "conclusao_no_fracttal": "2026-10-19T07:55:00-03:00", "diferenca_fim_min": 122,
                          "finalizada_em": None, "lida_em": "2026-10-27T09:50:00-03:00"},
       aberta={"status": 1, "concluida_pct": 40, "varrida_em": "2026-10-27T09:13:00-03:00"}),   # 8 dias, aberta
    _n("r3", volta="2026-10-26T20:00:00-03:00", fora=30, aberta=ABERTA, geracao_parou=False,
       conferencia_da_os={"situacao": "AGUARDANDO_TECNICO", "tarefas": 3, "concluidas": 1}),                   # ontem, aberta
    _n("r4", volta="2026-10-26T09:00:00-03:00", hora_real=False, fora=0),                   # sem hora real
    _n("r5", volta="2026-10-25T09:00:00-03:00", normalizada=False, estado="TRATATIVA_REMOTA"),   # desfeita
    _n("r6", volta="2026-10-05T09:00:00-03:00", fora=600, os_aberta_por=None, tecnico=None,    # OS só ligada
       tipo_falha="DESLIGAMENTO_CABINE", tipo_falha_rotulo="Desligamento de cabine"),                                  # 22 dias
]


@pytest.fixture(autouse=True)
def _limpa():
    AND.limpar_cache()
    NO.limpar()
    yield
    NO.limpar()


@pytest.fixture
def ligada(app):
    app.config.update(NEXUS_COS_ANDAMENTO_URL="http://andamento.exemplo:3002", NEXUS_COS_ANDAMENTO_CHAVE=CHAVE,
                      NEXUS_COS_ANDAMENTO_CLIENTES="Cliente A")
    return app


def _servir(monkeypatch, *respostas):
    """Cada pedido leva a próxima resposta (a última se repete). Guarda o `desde` de cada pedido."""
    pedidos, fila = [], list(respostas)

    def pedir(f, caminho, timeout=AND.TIMEOUT_S):
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(caminho).query)
        pedidos.append((urllib.parse.urlsplit(caminho).path, q.get("desde", [""])[0], timeout))
        r = fila.pop(0) if len(fila) > 1 else fila[0]
        if isinstance(r, Exception):
            raise r
        return r
    monkeypatch.setattr(AND, "_pedir", pedir)
    return pedidos


def _relida(config):
    """Passado o minuto, a cópia vencida volta na hora e a releitura vai por trás (29/10/2026): espera ela e lê de novo."""
    NO.ler(config, AGORA)
    import time as _t
    fim = _t.perf_counter() + 5
    while any(st.get("renovando") for st in NO._estado.values()):
        assert _t.perf_counter() < fim
        _t.sleep(0.01)
    return NO.ler(config, AGORA)


def _painel(**filtros):
    return NO.painel(AND.Leitura("", {"itens": ITENS, "carregando": False}), AGORA, **filtros)


# --- as contas -------------------------------------------------------------------------------------------------------

def test_o_mes_corrente_no_padrao_e_a_desfeita_sai_da_lista():
    """Levi, 27/10/2026: "Pode tirar esses filtros de 7, 30 dias ou último dia"."""
    p = _painel()
    assert [i["registro"] for i in p.itens] == ["r1", "r3", "r4", "r2", "r6"]      # outubro, a mais recente primeiro
    assert p.desfeitas == 1
    assert NO.mes_pedido("x", AGORA) == NO.mes_pedido("2026-07", AGORA) == "2026-10"
    assert not hasattr(NO, "DIAS") and not hasattr(NO, "SEVERIDADES")


def test_a_faixa_conta_a_os_aberta_e_a_mediana_sem_a_hora_falsa():
    r = _painel().resumo
    assert (r["total"], r["abertas"], r["abertas_pct"], r["abertas_7d"], r["sem_hora_real"]) == (5, 2, 40, 1, 1)
    assert r["mediana"] == "2 h 26"                    # mediana de 60, 233, 30 e 600 (o 0 sem hora real fica fora)
    # o status do Fracttal não muda a faixa (senão a fatia aberta seria sempre 100%)
    assert _painel(status="processo").resumo == r


def test_os_filtros_cliente_usina_status_e_texto():
    """Levi, 27/10/2026: "Filtros: Cliente, Usina, Criado por, Status fracttal, um filtro livre para digitar texto"; o
    Criado por saiu com o Operador ("Não precisa trazer o operador se for ficar puxando um a um no fractal")."""
    def regs(**f):
        return [i["registro"] for i in _painel(**f).itens]
    assert regs(cliente="CLIENTE B") == ["r2"]
    assert regs(usina="Usina Exemplo Dois") == ["r2"]
    assert regs(status="processo") == ["r2"] and regs(status="verificacao") == ["r3"]
    assert regs(status="fechada") == ["r1", "r4", "r6"]
    assert regs(busca="16702") == ["r2"] and regs(busca="exemplo dois") == ["r2"]
    # 28/10/2026: o operador que abriu a OS e o técnico, que a API passou a mandar (o nome com espaço duplo vem limpo)
    assert regs(operador="Ciclano Operador") == ["r2"] and regs(tecnico="Beltrano Tecnico") == ["r1", "r3", "r4"]
    assert regs(busca="tecnica dois") == ["r2"]
    assert regs(busca="trip exemplo") == ["r2"] and regs(busca="religamento remoto") == ["r2"]     # a busca acha os Detalhes
    # 29/10/2026: o tipo de falha (comunicação ou desligamento), pelo rótulo da Ronda COS
    assert regs(falha="Desligamento de cabine") == ["r6"] and regs(falha="Falha de comunicação") == ["r1", "r3", "r4", "r2"]
    assert regs(status="inventado") == regs()                                       # valor estranho: sem o filtro


def test_as_opcoes_dos_filtros_contam_o_mes_antes_dos_filtros():
    p = _painel(cliente="CLIENTE B")
    assert p.contagem == {"cliente": {"CLIENTE A": 4, "CLIENTE B": 1},
                          "usina": {"Usina Exemplo Dois": 1},                        # as usinas do cliente escolhido
                          "status": {"processo": 1, "verificacao": 1, "fechada": 3},
                          "operador": {"Ciclano Operador": 1, "Fulana Operadora": 3},   # a r6 (OS só ligada) fica fora
                          "tecnico": {"Beltrano Tecnico": 3, "Tecnica Dois": 1},
                          "falha": {"Falha de comunicação": 4, "Desligamento de cabine": 1}}


def test_a_os_aberta_diz_ha_quantos_dias_da_volta_e_a_varredura_mais_nova():
    p = _painel()
    i = {x["registro"]: x for x in p.itens}
    assert (i["r2"]["aberta"], i["r2"]["status"], i["r2"]["pct"], i["r2"]["aberta_ha_dias"]) == (True, "Em processo", 40, 8)
    assert (i["r3"]["status_card"], i["r3"]["aberta_ha_dias"]) == ("Em Verificação", 0)
    assert not i["r1"]["aberta"] and p.varredura.strftime("%H:%M") == "09:43"


def test_o_csv_leva_a_lista_filtrada_e_o_que_a_tela_resume():
    """Levi, 27/10/2026: "Botão de exportar csv"."""
    linhas = NO.csv_linhas(_painel(status="processo"))
    assert len(linhas) == 1 and len(linhas[0]) == len(NO.CSV_COLUNAS)
    d = dict(zip(NO.CSV_COLUNAS, linhas[0]))
    assert NO.CSV_COLUNAS[:5] == ("OS", "OS relacionadas", "Indisponível (min)", "Início", "Normalização")
    assert (d["OS"], d["Indisponível (min)"], d["Início"], d["Normalização"]) == ("16702", 233, "19/10/2026 02:00",
                                                                                 "19/10/2026 05:53")
    assert (d["Cliente"], d["Usina"], d["Status no Fracttal"], d["% concluída"]) == (
        "CLIENTE B", "Usina Exemplo Dois", "Em processo", 40)
    assert (d["Aberta por (operador)"], d["Técnico"]) == ("Ciclano Operador", "Tecnica Dois")
    # 29/10/2026: proteções, geração parou e a conferência da OS (Levi: "quero que seja exportável também")
    assert (d["Proteções"], d["Geração parou"], d["Conferência da OS"], d["Tarefas concluídas"]) == (
        "27ABC, 59C", "sim", "Hora a corrigir", "2/2")
    assert (d["Conclusão no Fracttal"], d["Diferença da conclusão (min)"], d["Diferença do início (min)"]) == (
        "19/10/2026 07:55", 122, 0)
    sem = dict(zip(NO.CSV_COLUNAS, NO.csv_linhas(_painel(status="fechada"))[0]))       # a r1: sem os campos novos
    assert (sem["Proteções"], sem["Geração parou"], sem["Conferência da OS"], sem["Conclusão no Fracttal"]) == ("", "", "", "")
    assert "Criado por" not in NO.CSV_COLUNAS
    # 29/10/2026: os Detalhes da Atividade (a ação, a descrição e as notas, juntas por " | "; a nota vazia sai)
    assert (d["Ação"], d["Notas"]) == ("Religamento Remoto", "Religada remotamente as 06:00, trip exemplo.")
    assert d["Descrição da ocorrência"].startswith("Ação: Religamento Remoto | Falha")
    assert d["Severidade"] == "Critico" and d["Dias aberta depois da volta"] == 8 and d["Registrada"] == "registrada pelo COS"


def test_por_mes_o_mes_inteiro_pela_hora_da_volta():
    """Levi, 27/10/2026: "a única mudança que quero é ver por mês"; 29/10/2026: "quero apenas de outubro para frente,
    não precisa carregar os outros meses"."""
    assert [(k, r) for k, r, _i, _f in NO.meses(AGORA)] == [("2026-10", "Outubro")]
    jan = NO.meses(AND.instante("2027-01-10T10:00:00-03:00"))
    assert [m[0] for m in jan] == ["2027-01", "2026-12", "2026-11", "2026-10"] and jan[1][1] == "Dezembro de 2026"
    assert NO.inicio_da_guarda(AGORA) == AND.instante("2026-10-01T00:00:00-03:00")
    itens = ITENS + [_n("s1", volta="2026-09-30T23:59:00-03:00"), _n("o1", volta="2026-10-01T00:00:00-03:00")]
    p = NO.painel(AND.Leitura("", {"itens": itens}), AGORA, mes="2026-10")
    assert [i["registro"] for i in p.itens] == ["r1", "r3", "r4", "r2", "r6", "o1"]       # o mês todo, sem a desfeita
    p = NO.painel(AND.Leitura("", {"itens": itens}), AGORA, mes="2026-09")             # setembro não existe mais: outubro
    assert "s1" not in [i["registro"] for i in p.itens] and len(p.itens) == 6
    assert NO.mes_pedido("2026-07", AGORA) == NO.mes_pedido("2026-09", AGORA) == "2026-10"


def test_a_indisponibilidade_em_minutos_e_horas():
    """Levi, 27/10/2026: "Conta em minutos e horas" (nunca em dias)."""
    assert [NO.duracao(m) for m in (0, 59, 60, 75, 185, 2880, 4520, None, "x")] == [
        "0 min", "59 min", "1 h", "1 h 15", "3 h 05", "48 h", "75 h 20", "—", "—"]


# --- a leitura incremental -----------------------------------------------------------------------------------------

def test_a_primeira_carga_pagina_e_depois_so_o_que_mudou(ligada, monkeypatch):
    pedidos = _servir(monkeypatch, _resp(ITENS[:3], "c1", mais=True), _resp(ITENS[3:], "c2"),
                      _resp([_n("r1", aberta=ABERTA)], "c3"))
    l = NO.ler(ligada.config, AGORA)
    assert len(l.dados["itens"]) == 6 and not l.dados["carregando"]
    # a 1ª carga desde 01/08/2026 (12/11/2026: a releitura que traz as abertas de agosto e setembro), a página seguinte
    # já pelo cursor
    assert pedidos[0][0] == "/api/normalizacoes" and pedidos[0][1] == "2026-08-01T00:00:00-03:00"
    assert [p[1] for p in pedidos[1:]] == ["c1"] and pedidos[0][2] == NO.TIMEOUT_S
    # dentro do minuto não pergunta de novo
    assert NO.ler(ligada.config, AGORA) and len(pedidos) == 2
    # passado o minuto, pergunta pelo cursor, e o mesmo registro que volta SUBSTITUI (não soma)
    monkeypatch.setattr(NO.time, "monotonic", lambda: 10 ** 9)
    l = _relida(ligada.config)
    assert pedidos[-1][1] == "c2" and len(l.dados["itens"]) == 6
    assert next(n for n in l.dados["itens"] if n["registro"] == "r1")["os_aberta_no_fracttal"] == ABERTA


def test_a_carga_longa_continua_no_pedido_seguinte(ligada, monkeypatch):
    monkeypatch.setattr(NO, "PAGINAS_POR_PEDIDO", 2)
    pedidos = _servir(monkeypatch, _resp([_n("a")], "c1", mais=True), _resp([_n("b")], "c2", mais=True),
                      _resp([_n("c")], "c3"))
    l = NO.ler(ligada.config, AGORA)
    assert l.dados["carregando"] and len(l.dados["itens"]) == 2
    l = NO.ler(ligada.config, AGORA)                 # sem esperar o minuto: ainda carregando
    assert not l.dados["carregando"] and len(l.dados["itens"]) == 3 and pedidos[-1][1] == "c2"


def test_a_falha_guarda_o_que_ja_veio_e_explica_o_404(ligada, monkeypatch):
    _servir(monkeypatch, AND.FonteErro("o Andamento não tem este cliente, ou a rota do Nexus está desligada lá", 404))
    l = NO.ler(ligada.config, AGORA)
    assert l.dados is None and "ainda não tem a rota das normalizações" in l.erro
    NO.limpar()
    _servir(monkeypatch, _resp(ITENS), AND.FonteErro("o Andamento não respondeu (TimeoutError)"))
    assert len(NO.ler(ligada.config, AGORA).dados["itens"]) == 6
    monkeypatch.setattr(NO.time, "monotonic", lambda: 10 ** 9)
    l = _relida(ligada.config)
    assert l.velha and len(l.dados["itens"]) == 6 and "não respondeu" in l.erro
    NO.limpar()
    _servir(monkeypatch, _resp(ITENS, versao=2))
    assert "versão 2 das normalizações" in NO.ler(ligada.config, AGORA).erro


def test_o_que_passou_da_janela_sai_da_memoria(ligada, monkeypatch):
    _servir(monkeypatch, _resp(ITENS + [_n("velha", volta="2026-07-31T23:00:00-03:00")]))
    assert {n["registro"] for n in NO.ler(ligada.config, AGORA).dados["itens"]} == {f"r{i}" for i in range(1, 7)}


def test_pede_as_abertas_e_a_aberta_fica_na_memoria_fora_das_normalizadas(ligada, monkeypatch):
    """12/11/2026, o dono da Ronda COS: "é só acrescentar abertas=sim na consulta. Elas vêm com aberta: true,
    normalizado_em: null". A aberta de qualquer data fica (a de julho, que o corte da guarda tiraria), e sai da lista das
    normalizadas: a tela, o Comando e o fato do banco seguem só com elas; a aba das abertas lê `abertas`."""
    consultas = []
    aberta = _n("ab1", volta=None, inicio="2026-07-12T06:00:00-03:00", fora=None, aberta=None)
    aberta.update(aberta=True, normalizada=False, estado="EM_CAMPO", relato_cliente="em andamento")
    fechou = dict(aberta, aberta=False, normalizada=True, estado="NORMALIZADO",
                  normalizado_em="2026-10-27T09:00:00-03:00")

    def pedir(f, caminho, timeout=AND.TIMEOUT_S):
        consultas.append(urllib.parse.parse_qs(urllib.parse.urlsplit(caminho).query))
        return _resp(ITENS + [aberta], "c1") if len(consultas) == 1 else _resp([fechou], "c2")
    monkeypatch.setattr(AND, "_pedir", pedir)
    l = NO.ler(ligada.config, AGORA)
    assert consultas[0]["abertas"] == ["sim"] and consultas[0]["limite"] == [str(NO.PAGINA)]
    assert [n["registro"] for n in l.dados["abertas"]] == ["ab1"]
    assert "ab1" not in {n["registro"] for n in l.dados["itens"]} and len(l.dados["itens"]) == 6
    # a tela das normalizadas não a mostra
    assert "ab1" not in {i["registro"] for i in NO.painel(l, AGORA).itens}
    # normalizou: volta pelo cursor com a volta e passa para as normalizadas (o mesmo registro substitui)
    monkeypatch.setattr(NO.time, "monotonic", lambda: 10 ** 9)
    l = _relida(ligada.config)
    assert consultas[-1]["desde"] == ["c1"] and consultas[-1]["abertas"] == ["sim"]
    assert l.dados["abertas"] == [] and "ab1" in {n["registro"] for n in l.dados["itens"]}


def test_a_aberta_que_a_ronda_cos_nao_lista_mais_sai_da_memoria(ligada, monkeypatch):
    """15/12/2026: a OS 22323 da Fazenda Limão foi cancelada, a Ronda COS APAGOU a ocorrência aberta, e a apagada nunca
    volta pelo cursor; o Nexus a guardava como aberta ("Usina desligada desde 14/12 às 00:40" e 0% no painel). O
    Andamento manda as abertas de agora (`abertas_vigentes`): a que não está lá sai. A normalizada não depende da lista,
    e o Andamento de antes, sem ela, não tira nada. CONTROLE POSITIVO: sem o filtro em `_buscar`, a ab1 fica (vermelho)."""
    def aberta(reg):
        n = _n(reg, volta=None, inicio="2026-10-27T05:00:00-03:00", fora=None, aberta=None)
        n.update(aberta=True, normalizada=False, estado="CONFIRMADO", tipo_falha="DESLIGAMENTO_USINA")
        return n
    respostas = [_resp(ITENS + [aberta("ab1"), aberta("ab2")], "c1", abertas_vigentes=["ab1", "ab2", "outra"]),
                 _resp([], "c2", abertas_vigentes=["ab2", "outra"]),
                 _resp([], "c3")]
    _servir(monkeypatch, *respostas)
    l = NO.ler(ligada.config, AGORA)
    assert [n["registro"] for n in l.dados["abertas"]] == ["ab1", "ab2"] and len(l.dados["itens"]) == 6
    monkeypatch.setattr(NO.time, "monotonic", lambda: 10 ** 9)
    l = _relida(ligada.config)
    assert [n["registro"] for n in l.dados["abertas"]] == ["ab2"]
    assert len(l.dados["itens"]) == 6 and not l.erro                   # as normalizadas não estão na lista, e ficam
    # o Andamento sem a lista (o de antes de 15/12/2026): nada sai
    l = _relida(ligada.config)
    assert [n["registro"] for n in l.dados["abertas"]] == ["ab2"] and len(l.dados["itens"]) == 6


# --- a tela ----------------------------------------------------------------------------------------------------------

def test_a_tela(ligada, logado, monkeypatch):
    monkeypatch.setattr(AND, "agora", lambda: AGORA)
    _servir(monkeypatch, _resp(ITENS))
    html = logado.get("/t/cos/normalizacoes").get_data(as_text=True)
    assert html.index('data-folio="17001"') < html.index('data-folio="16702"')
    assert "Em processo 40%" in html and "aberta 8 dias depois da volta" in html
    assert 'data-status="Em Processo"' in html and "NexusOsCard" in html
    assert "sem hora real" in html and "2 h 26" in html and "fora da lista" in html
    assert "fora 1 h" not in html and '<td class="cos-indisp"><b>3 h 53</b></td>' in html     # a 16702: 233 min
    # as colunas na ordem pedida, sem a severidade; o "Como se conta" na exclamação ao lado do título
    cab = html.split("<thead>", 1)[1].split("</thead>", 1)[0]
    assert [c.split(">")[-1] for c in cab.split("</th>")[:-1]] == ["OS", "Indisp.", "Início", "Normalização",
                                                                  "Cliente", "Usina", "Proteções", "Geração parou",
                                                                  "Operador", "Técnico", "No Fracttal",
                                                                  "Conferência da OS"]
    assert ">27ABC, 59C<" in html and 'cn-pill cn-critico">Sim<' in html and 'cn-pill cn-ok">Não<' in html
    assert 'cn-pill cn-alerta">Hora a corrigir<' in html and "conclusão +122 min no Fracttal" in html
    assert 'cn-pill cn-info">Aguardando técnico<' in html and "1/3 tarefas concluídas" in html
    # os Detalhes: o botão na OS que tem, a linha de baixo fechada, com a ação, a descrição e as notas
    assert html.count('class="cos-det-bt"') == 1 and 'class="cos-det-linha"' in html and " hidden><td colspan=\"12\">" in html
    linha = html.split('class="cos-det-linha"', 1)[1].split("</tr>", 1)[0]
    assert "<dt>Ação</dt><dd>Religamento Remoto</dd>" in linha and "<li>Religada remotamente as 06:00, trip exemplo.</li>" in linha
    assert ">Ciclano Operador<" in html and ">Tecnica Dois<" in html and 'name="criado_por"' in html
    assert "Severidade" not in cab and "Crítico" not in html and 'class="gc-explica"' in html
    assert "Último dia" not in html and "Últimos 7 dias" not in html
    # o Operador vem da API, nunca de uma leitura do Fracttal uma a uma (Levi: "isso vai pesar muito nas requisições!")
    assert "lendo no Fracttal" not in html
    assert "varredura do Fracttal às <b>09:43</b>" in html
    html = logado.get("/t/cos/normalizacoes?mes=2026-10").get_data(as_text=True)
    assert 'aria-current="page">Outubro<' in html and 'data-folio="16702"' in html and "Setembro" not in html
    html = logado.get("/t/cos/normalizacoes?status=processo").get_data(as_text=True)
    # desde 29/10/2026 as linhas do mês vêm todas e as de fora do filtro chegam escondidas (o filtro é da página)
    def _escondida(folio):
        i = html.index(f'data-folio="{folio}"')
        return " hidden" in html[html.rindex("<tr", 0, i):html.index(">", i)]
    assert not _escondida("16702") and _escondida("17001") and "Limpar os filtros" in html
    # o CSV, com os filtros, e o texto que o Excel leria como fórmula vai com apóstrofo
    _servir(monkeypatch, _resp(ITENS + [_n("rx", os="17009", informe={"resumo": "=HYPERLINK(1)"})]))
    NO.limpar()
    r = logado.get("/t/cos/normalizacoes?formato=csv&q=17009")
    corpo = r.data.decode("utf-8")
    assert r.status_code == 200 and r.mimetype == "text/csv" and "ocorrencias-2026-10.csv" in r.headers["Content-Disposition"]
    assert corpo.startswith("\ufeffOS;") and "17009" in corpo and "'=HYPERLINK(1)" in corpo and "17001" not in corpo


def test_a_tela_sem_fonte(ligada, app, logado):
    app.config.update(NEXUS_COS_ANDAMENTO_URL="", NEXUS_COS_ANDAMENTO_CHAVE="")
    assert "não está ligada neste servidor" in logado.get("/t/cos/normalizacoes").get_data(as_text=True)


def test_a_tela_e_a_ocorrencias_e_a_os_em_aberto_abre_por_dentro_dela():
    """12/11/2026, a reorganização do COS pelo dono: a Normalizações vira "Ocorrências" (o id e o endereço ficam), a
    Ocorrências de antes vira "Prazos da R04", e a OS em aberto sai do menu e abre por dentro da Ocorrências."""
    from nexus.torres.cos import TORRE
    assert TORRE.tela("normalizacoes").nome == "Ocorrências" and TORRE.tela("ocorrencias").nome == "Prazos da R04"
    assert TORRE.tela("os-abertas").dentro_de == "normalizacoes"


def test_nao_ha_chave_nem_endereco_na_tela(ligada, logado, monkeypatch):
    monkeypatch.setattr(AND, "agora", lambda: AGORA)
    _servir(monkeypatch, AND.FonteErro("o Andamento recusou a chave do Nexus", 401))
    html = logado.get("/t/cos/normalizacoes").get_data(as_text=True)
    assert "recusou a chave" in html and CHAVE not in html and "andamento.exemplo" not in html


# --- a Ocorrências: as em andamento na mesma lista (12/11/2026) --------------------------------------------------------
# O dono, no protótipo do COS: a tela unificada "segue o padrão da tela de Normalizações", com as em andamento no topo e o
# filtro Situação. Elas vêm da fotografia de cada cliente, com o ciclo de 7 dias e o Panorama das OS abertas.

def _aberta(registro, os="18001", tipo="Desligamento de usina", abertura="2026-10-27T06:00:00-03:00", **mudar):
    o = {"registro": registro, "os": os, "tipo_falha": tipo, "equipamentos": [], "impacto": "",
         "protecao": "Sem proteção ativa", "abertura": abertura, "etapa": "Técnico acionado", "aguardando": [],
         "tipo_tarefa": "Religamento"}
    o.update(mudar)
    return o


def _foto(*ocorrencias):
    return {"usinas": [{"codigo": "EX-UM100", "nome": "Usina Exemplo Um", "ocorrencias": list(ocorrencias)}]}


PANORAMA = {"varredura_em": "2026-10-27T09:30:00-03:00",
            "os": [{"folio": 18001, "status": 1, "concluida_pct": 0, "criada_em": "2026-10-27T06:05:00-03:00",
                    "situacao": "pendente"}]}
CICLO = {"a1": {"inicio": "2026-10-27T05:50:00-03:00", "tipo_falha_codigo": "DESLIGAMENTO_USINA", "protecoes": ["27"],
                "os_aberta_por": "Fulana Operadora", "estado_rotulo": "Técnico acionado"}}


def _em_andamento():
    return NO.andamento([("Cliente A", _foto(
        _aberta("a1"),
        # a sem OS (a fotografia manda o registro curto), aberta há 10 dias, como falha de comunicação com a geração
        # interrompida: pela regra de 09/11/2026 é desligamento, e a tela diz "a conferir"
        _aberta("a2", os="R-a2", tipo="Falha de comunicação", impacto="Geração total interrompida",
                abertura="2026-10-17T06:00:00-03:00", aguardando=["peça"]),
        _aberta("r1"),                                  # já normalizada na memória: conta uma vez, pela normalização
        _aberta("a1")))], CICLO, PANORAMA, AGORA)       # a mesma em duas usinas da fotografia: uma vez


def test_as_em_andamento_no_formato_da_normalizacao():
    a1, a2 = (i for i in _em_andamento() if i["registro"] != "r1")
    assert a1["situacao"] == "andamento" and a1["fora"] == 250 and a1["fora_txt"] == "4 h 10"
    assert a1["protecoes"] == ["27"] and a1["geracao"] == "sim" and a1["operador"] == "Fulana Operadora"
    assert a1["fracttal"]["rotulo"] == "Em processo 0%" and a1["status_filtro"] == "processo" and a1["cliente"] == "CLIENTE A"
    assert a2["os"] == "" and a2["fora_txt"] == "10 dias" and a2["dias_andamento"] == 10 and a2["geracao"] == "conferir"
    assert a2["aguardando"] == "peça" and a2["status_filtro"] == "outro"


def test_a_os_que_a_varredura_ainda_nao_viu_e_nova_e_nao_fechada():
    ciclo = {"n1": {"os_aberta_em": "2026-10-27T09:45:00-03:00"}, "f1": {"os_aberta_em": "2026-10-26T09:00:00-03:00"}}
    n1, f1 = NO.andamento([("Cliente A", _foto(_aberta("n1", os="18002"), _aberta("f1", os="18003",
                                                abertura="2026-10-26T08:00:00-03:00")))], ciclo, PANORAMA, AGORA)
    assert n1["fracttal"]["rotulo"] == "Nova" and n1["status_filtro"] == "processo"
    assert f1["fracttal"]["rotulo"] == "Fechada" and f1["status_filtro"] == "fechada"


def test_a_ocorrencias_leva_as_em_andamento_so_no_mes_corrente():
    lt = AND.Leitura("", {"itens": ITENS, "carregando": False}, lido_em=1.0)
    em = _em_andamento()
    p = NO.painel(lt, AGORA, andamento=em)
    assert p.com_andamento and [i["registro"] for i in p.todos[:3]] == ["a1", "a2", "r1"]
    assert p.contagem["situacao"] == {"andamento": 2, "normalizada": 5}
    assert p.resumo["andamento"] == 2 and p.resumo["andamento_7d"] == 1
    # os números das normalizadas são os mesmos de sem as em andamento
    antes = NO.painel(lt, AGORA)
    das_normalizadas = ("total", "abertas", "abertas_pct", "abertas_7d", "mediana", "sem_hora_real")
    assert all(p.resumo[k] == antes.resumo[k] for k in das_normalizadas) and "situacao" not in antes.contagem
    so = NO.painel(lt, AGORA, situacao="andamento", andamento=em)
    assert {i["situacao"] for i in so.itens} == {"andamento"} and so.resumo["total"] == 0
    assert so.visiveis == {"a1", "a2"}
    # o mês de antes: só as normalizadas, sem a Situação (o mês é o da volta)
    novembro = AND.instante("2026-11-03T10:00:00-03:00")
    out = NO.painel(lt, novembro, mes="2026-10", andamento=em)
    assert not out.com_andamento and not out.andamento and "situacao" not in out.contagem


def test_a_tela_ocorrencias_com_as_em_andamento_e_o_csv(ligada, logado, monkeypatch):
    import nexus.torres.cos as T
    monkeypatch.setattr(AND, "agora", lambda: AGORA)
    _servir(monkeypatch, _resp(ITENS))
    monkeypatch.setattr(T, "_andamento_cos", lambda cfg, agora, leitura=None: (_em_andamento(), [],
                                                                                  ["Cliente B: o Andamento falhou"]))
    html = logado.get("/t/cos/normalizacoes").get_data(as_text=True)
    assert '<h1 class="cn-titulo">Ocorrências</h1>' in html and 'name="situacao"' in html and "Em andamento (2)" in html
    assert html.index('data-f-situacao="andamento"') < html.index('data-f-situacao="normalizada"')
    assert "e contando" in html and "a conferir" in html and "Faltam as em andamento de parte dos clientes" in html
    r = logado.get("/t/cos/normalizacoes?formato=csv&situacao=andamento")
    linhas = r.data.decode("utf-8").lstrip("﻿").splitlines()
    assert linhas[0].endswith(";Situação") and len(linhas) == 3
    assert all(";Em andamento · Técnico acionado" in x for x in linhas[1:])


def test_a_aberta_da_operacao_assistida_vem_da_api_porque_a_fotografia_nao_a_traz():
    """30/11/2026, o dono: "Porque não encontro essa ocorrência de operação assistida?" (Aparecida do Taboado 3, inversor
    1.3, aberta desde 19/10). O Andamento tira as usinas da assistida da fotografia da Thopen; a API das normalizações
    manda a aberta com `fora_do_escopo_oem`. Entra a da assistida que a fotografia não trouxe, uma vez, marcada; a aberta
    de O&M que só a API traz e a normalizada não entram."""
    assistida = {"registro": "x1", "aberta": True, "normalizada": False, "os": None, "cliente": "THOPEN",
                 "usina": "Aparecida do Taboado 3", "usina_codigo": "THPN-ADT300", "fora_do_escopo_oem": True,
                 "equipamentos": [{"codigo": "THPN-ADT300-INVR1.3", "nome": "Inversor 1.3"}],
                 "tipo_falha": "DESLIGAMENTO_INVERSOR", "tipo_falha_rotulo": "Desligamento de inversor",
                 "severidade": "CRITICO", "estado": "EM_CAMPO", "inicio": "2026-10-19T10:20:00-03:00",
                 "protecoes": [], "detalhes": {"acao": "Religamento Local", "descricao": "Inversor desligado",
                                               "notas": ["nota do time"]}}
    oem = dict(assistida, registro="x2", fora_do_escopo_oem=False)
    normalizada = dict(assistida, registro="x3", aberta=False, normalizada=True)
    da_foto = dict(assistida, registro="a1")                    # a fotografia já trouxe: não repete
    itens = NO.andamento([("Cliente A", _foto(_aberta("a1")))], CICLO, PANORAMA, AGORA,
                         [assistida, oem, normalizada, da_foto, "lixo", {"sem": "registro"}])
    assert [i["registro"] for i in itens] == ["a1", "x1"]
    x1 = itens[1]
    assert (x1["situacao"], x1["cliente"], x1["usina"], x1["usina_codigo"]) == (
        "andamento", "THOPEN", "Aparecida do Taboado 3", "THPN-ADT300")
    assert x1["etapa"] == "Técnico acionado · operação assistida" and x1["fora_do_escopo"] is True
    assert x1["falha"] == "Desligamento de inversor" and x1["equipamentos"] == ["Inversor 1.3"]
    assert x1["geracao"] == "sim" and x1["os"] == "" and x1["fracttal"]["rotulo"] == ""
    assert x1["inicio"] == AND.instante("2026-10-19T10:20:00-03:00") and x1["dias_andamento"] == 7
    assert (x1["acao"], x1["descricao"], x1["notas"]) == ("Religamento Local", "Inversor desligado", ["nota do time"])
    # sem as abertas da API, a lista é a de antes
    assert [i["registro"] for i in NO.andamento([("Cliente A", _foto(_aberta("a1")))], CICLO, PANORAMA, AGORA)] == ["a1"]
