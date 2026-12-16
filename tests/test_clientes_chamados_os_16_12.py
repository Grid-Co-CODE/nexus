"""Modo cliente, 16/12/2026 (Levi, olhando o da Athon): os chamados de EQUIPAMENTO no Comando e numa tela Chamados só do
cliente (o conteúdo do relatório das Garantias, com o histórico de cada chamado), e o card INTEIRO da OS no clique (o do
OS Creator, sem as ações), lido do Fracttal pelo Nexus com a conferência da usina antes de ler o resto.

Banco falso do test_campo_responsaveis (Thopen = cliente 1: Altair e Brodowski 1; Outro Cliente: Coração 1). Nomes,
números e respostas de mentira: o repositório é público."""
import datetime as dt
import sys
import time

import pytest
from test_campo_responsaveis import manut, tela  # noqa: F401  (fixtures)
from test_campo_visao import banco  # noqa: F401
from test_campo_visao_cliente_0511 import cliente_tela  # noqa: F401

from nexus.campo import chamados_do_cliente as CDC
from nexus.campo import fracttal
from nexus.campo import os_completa as OC
from nexus.torres.oscreator import ponte


class _Catalogo:
    """O catálogo de ativos do OS Creator: o código do ativo do cartão leva ao nome inteiro da usina no Fracttal."""
    por_codigo = {"THPN-ALT100-INVR1": {"usina": "Thopen - Altair 1 - SP"},
                  "THPN-BWK100-INVR2": {"usina": "Thopen - Brodowski 1 - SP"},
                  "THPN-COR100-INVR1": {"usina": "Outro - Coração 1 - SC"}}


@pytest.fixture
def modo_cliente(app, tmp_path, logado):
    """O administrador no Modo cliente da Thopen, com o Comando e os Chamados marcados para o setor Clientes."""
    from nexus.auth import setor_telas as ST
    from nexus.cadastro import setor_ids as SID
    app.config["NEXUS_DADOS"] = str(tmp_path / "dados")
    ST.limpar()
    with app.test_request_context():
        ST.gravar(SID.CLIENTES, ["campo/cliente", "campo/chamados"], ST.telas_do_cliente_possiveis(), app.config,
                  "http://pg.falso", app.extensions["nexus_dados_sessao"], "admin@exemplo.test")
    ST.limpar()
    with logado.session_transaction() as s:
        s["modo_cliente"] = {"id": 1, "nome": "Thopen"}
    yield logado
    ST.limpar()


def _linha(i, folio, usina, codigo, status=1, cliente="Thopen", criada="2026-12-01T15:00:00"):
    return {"id": i, "folio": str(folio), "cliente": cliente, "usina": usina, "ativo": "Inversor 3", "tipo": "Inversor",
            "tipo_tarefa": "Administrativa", "note": f"[CHAMADO] Acompanhamento — Marca A\nAtivo: {codigo}",
            "descricao": "[Inversor 3] - Acompanhamento de chamado", "status_id": status, "data": criada, "data_fim": "",
            "atribuido_a": "Pessoa Teste", "criado_por": "Pessoa Teste", "id_atribuido": None}


@pytest.fixture
def quadro(app, monkeypatch):
    """O quadro de Garantias guardado pela tela (a cópia TODOS), com uma observação da equipe; nada vai à rede."""
    if ponte.RAIZ_CLONE not in sys.path:
        sys.path.append(ponte.RAIZ_CLONE)
    import chamados_obs_store as obs_store
    from os_web import acomp_web as aw
    from os_web import rotas
    monkeypatch.setattr(aw, "agora_brt", lambda: dt.datetime(2026, 12, 12, 12, 0))
    obs = [{"id": "a", "quando": "2026-12-11T10:00:00-03:00", "os": "9101", "ativo": "", "tipo": "obs",
            "texto": "O fabricante confirmou o envio da placa.", "quem": "Pessoa Teste", "email": "", "extra": {}}]
    monkeypatch.setattr(obs_store, "listar", lambda forcar=False: list(obs))
    app.extensions["nexus_dados_sessao"] = app.extensions.get("nexus_dados_sessao") or object()
    monkeypatch.setattr(CDC, "_catalogo", lambda: _Catalogo())
    linhas = [_linha(1, 9101, "Altair 1", "THPN-ALT100-INVR1"),
              _linha(2, 9102, "Coração 1", "THPN-COR100-INVR1", cliente="Outro"),
              _linha(3, 9103, "Brodowski 1", "THPN-BWK100-INVR2", status=3, criada="2026-11-20T15:00:00")]
    chave = ("acomp", "TODOS")
    with rotas._MEMO_LOCK:
        antes = rotas._MEMO.get(chave)
        rotas._MEMO[chave] = (time.monotonic() - 600, {"linhas": linhas, "tickets": {1: "SR 1", 2: "SR 2", 3: "SR 3"},
                                                       "quando": "12/12/2026 11:50", "total": 3})
    yield rotas
    with rotas._MEMO_LOCK:
        rotas._MEMO.pop(chave, None)
        if antes is not None:
            rotas._MEMO[chave] = antes


# ── os Chamados do cliente ──────────────────────────────────────────────────────────────────────────────────────────
def test_a_tela_chamados_mostra_so_os_do_cliente_com_o_historico(cliente_tela, modo_cliente, quadro):
    html = modo_cliente.get("/t/campo/chamados").get_data(as_text=True)
    assert "Chamados de equipamento" in html
    # a usina pelo catálogo de ativos ("Altair 1" no Fracttal) e com o nome do cadastro, o que o cliente conhece
    assert "OS 9101" in html and "<td>Altair</td>" in html and "Altair 1" not in html
    assert "9102" not in html and "Coração" not in html                  # o chamado de outro cliente não aparece
    assert "OS 9103" in html and 'data-aba="fim"' in html                # o concluído, na aba dele
    # o histórico de status e comentários na linha, com a abertura no fim
    hist = html.split('id="cli-ch-9101"', 1)[1].split("</tr>", 1)[0]
    assert "O fabricante confirmou o envio da placa." in hist and "Abertura do chamado." in hist
    assert "Ticket do fornecedor <b>SR 1</b>" in hist
    numeros = html.split('class="vc-numeros"', 1)[1].split("cli-kb-barra", 1)[0]
    assert "Em andamento</p><p class=\"vc-num-v\"><b>1</b>" in numeros and "Concluídos</p><p class=\"vc-num-v\"><b>1</b>" in numeros
    assert "Pessoa Teste" not in html                                    # o responsável interno não vai ao cliente
    menu = html.split('<nav class="menu"', 1)[1].split("</nav>", 1)[0]
    assert "/t/campo/chamados" in menu and "ph-headset" in menu


def test_o_comando_conta_os_chamados_de_equipamento_do_cliente(cliente_tela, modo_cliente, quadro):
    html = modo_cliente.get("/t/campo/cliente").get_data(as_text=True)
    numeros = html.split('class="vc-numeros"', 1)[1].split('<section class="vc-q"', 1)[0]
    assert "Chamados de equipamento" in numeros and "<b>1</b> em andamento" in numeros
    assert "1 concluído em 90 dias" in numeros
    det = html.split('id="vc-det-1"', 1)[1].split("</section>", 1)[0]
    assert "/t/campo/chamados?os=9101" in det


def test_sem_a_copia_do_quadro_a_tela_avisa_e_o_comando_fica_sem_leitura(cliente_tela, modo_cliente, quadro):
    with quadro._MEMO_LOCK:
        quadro._MEMO.pop(("acomp", "TODOS"), None)
    html = modo_cliente.get("/t/campo/chamados").get_data(as_text=True)
    assert "Os chamados não carregaram agora" in html and "OS 9101" not in html
    html = modo_cliente.get("/t/campo/cliente").get_data(as_text=True)
    assert "Não consegui ler os chamados de equipamento" in html


def test_quem_e_da_grid_vai_a_tela_dona(cliente_tela, logado):
    r = logado.get("/t/campo/chamados")
    assert r.status_code == 302 and r.headers["Location"].endswith("/os/chamados/acompanhamento")


# ── o card inteiro da OS ────────────────────────────────────────────────────────────────────────────────────────────
def _tarefa(tid, site, codigo, estado="DONE", ativo="Inversor 1 {THPN-ALT100-INVR1}", **kw):
    w = {"id_work_orders_tasks": tid, "wo_folio": "5001", "id_status_work_order": 3, "groups_1_description": site,
         "code": codigo, "items_log_description": ativo, "task_status": estado, "description": "Preventiva semestral",
         "note": "Trocar o filtro na próxima visita.", "tasks_log_task_type_main": "Preventiva",
         "created_by": "  Pessoa   Criadora ", "creation_date": "2026-12-01T12:00:00+00:00",
         "personnel_description": "Pessoa Técnica ", "initial_date": "2026-12-02T11:00:00+00:00",
         "final_date": "2026-12-02T13:30:00+00:00", "date_maintenance": "2026-12-02T00:00:00+00:00",
         "real_duration": 5400, "labels": [{"description": "PREVENTIVA"}, {"description": "CAMPO"}]}
    w.update(kw)
    return w


SUBS = [{"id_work_order_task": 1, "order_number": 2, "description": "Estado do inversor", "value": "2",
         "id_task_form_item_type": 4},
        {"id_work_order_task": 1, "order_number": 1, "description": "Inversor ligado?", "value": "true",
         "id_task_form_item_type": 2},
        {"id_work_order_task": 1, "order_number": 3, "description": "Local", "value": "-23.5505,-46.6333",
         "id_task_form_item_type": 6},
        {"id_work_order_task": 2, "order_number": 1, "description": "Observação", "value": "", "id_task_form_item_type": 1}]
ANEXOS = [{"id_work_order_task": 1, "description": "Foto do inversor · GPS -23.5505,-46.6333 · 10:31",
           "value": "https://arquivos.exemplo.test/a.jpg?assinatura=1"},
          {"id_work_order_task": 2, "description": "Relatório", "value": "https://arquivos.exemplo.test/r.pdf?assinatura=1"}]


def test_o_card_monta_as_tarefas_subtarefas_pessoas_etiquetas_e_anexos_sem_o_gps():
    tarefas = [_tarefa(1, "Thopen - Altair 1 - SP", "THPN-ALT100-INVR1"),
               _tarefa(2, "Thopen - Altair 1 - SP", "THPN-ALT100-INVR2", ativo="Inversor 2 {THPN-ALT100-INVR2}",
                       real_duration=600)]
    c = OC.montar(5001, tarefas, SUBS, ANEXOS, ["Altair"])
    assert (c["status"], c["tipo"], c["titulo"], c["usinas"]) == ("Concluída", "Preventiva", "Preventiva semestral", ["Altair"])
    assert (c["criado_por"], c["atribuidos"], c["etiquetas"]) == ("Pessoa Criadora", ["Pessoa Técnica"], ["PREVENTIVA", "CAMPO"])
    assert c["criada"].strftime("%d/%m/%Y %H:%M") == "01/12/2026 09:00"          # UTC → Brasília
    assert (c["evento"].strftime("%H:%M"), c["fim"].strftime("%H:%M"), c["duracao"]) == ("08:00", "10:30", "2 h 30 min")
    g1, g2 = c["tarefas"]
    assert (g1["ativo"], g1["codigo"], g1["situacao"], g1["tempo"], g1["anexos"]) == (
        "Inversor 1", "THPN-ALT100-INVR1", "Concluída", "1 h 30 min", 1)
    # a ordem do formulário, a resposta como o card mostra, e a localização que não vira texto
    assert [(s["pergunta"], s["resposta"]) for s in g1["subtarefas"]] == [
        ("Inversor ligado?", "Sim"), ("Estado do inversor", "Alerta"), ("Local", "registrada")]
    assert (c["n_sub"], c["n_feitas"], c["pct"]) == (4, 3, 75)
    assert [(a["nome"].split(" · ")[0], a["imagem"]) for a in c["anexos"]] == [("Foto do inversor", True), ("Relatório", False)]
    assert "23.55" not in str(c) and "46.63" not in str(c) and "arquivos.exemplo" not in str(c)


class _Base:
    por_id = {1: {"nome": "Altair"}, 3: {"nome": "Coração 1"}}

    class lig:                                  # noqa: N801 — o Ligador do cadastro, de mentira
        @staticmethod
        def usina(site, codigo):
            return {"Thopen - Altair 1 - SP": 1, "Outro - Coração 1 - SC": 3}.get(site), "de-para"


def _fracttal(pedidos, site="Thopen - Altair 1 - SP", codigo="THPN-ALT100-INVR1"):
    def ler(path):
        pedidos.append(path.split("?", 1)[0])
        if path.startswith("work_orders?"):
            return {"data": [_tarefa(1, site, codigo)]}
        if path.startswith("work_orders_subtasks"):
            return {"data": SUBS[:3]}
        return {"data": ANEXOS}
    return ler


def test_a_os_de_outro_cliente_custa_um_pedido_e_nao_abre():
    OC.limpar()
    pedidos = []
    with pytest.raises(OC.OSDeOutro):
        OC.ler(5001, {1, 2}, _Base(), _fracttal(pedidos, site="Outro - Coração 1 - SC", codigo="THPN-COR100-INVR1"))
    assert pedidos == ["work_orders"]                    # nem as subtarefas nem os anexos saíram
    OC.limpar()
    pedidos = []
    c = OC.ler(5001, {1, 2}, _Base(), _fracttal(pedidos))
    assert c["usinas"] == ["Altair"] and pedidos == ["work_orders", "work_orders_subtasks/", "work_orders_attachments"]
    OC.ler(5001, {1, 2}, _Base(), _fracttal(pedidos))   # o mesmo card de novo: da guarda, sem pedido
    assert len(pedidos) == 3
    with pytest.raises(OC.OSDeOutro):                    # a guarda também confere a usina de quem pede
        OC.ler(5001, {3}, _Base(), _fracttal(pedidos))
    OC.limpar()


def test_a_tela_da_os_mostra_o_card_inteiro_e_o_anexo_passa_pelo_nexus(cliente_tela, modo_cliente, monkeypatch):
    OC.limpar()
    pedidos = []
    fracttal.usar_fornecedor(_fracttal(pedidos))
    try:
        r = modo_cliente.get("/t/campo/cliente/os/5001?volta=/t/campo/rondas")
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and "OS 5001" in html and "Ordem de serviço · só leitura" in html
        assert "Tarefas (1)" in html and "Inversor ligado?" in html and "Alerta" in html
        assert "Pessoa Criadora" in html and "Pessoa Técnica" in html and "PREVENTIVA" in html
        assert "Anexos da OS (2)" in html and "/t/campo/cliente/os/5001/anexo/0" in html
        assert "23.55" not in html and "arquivos.exemplo" not in html     # nem o GPS nem o link assinado
        assert 'href="/t/campo/rondas"' in html

        class _Resp:
            content = b"\xff\xd8\xffimagem"
            headers = {"Content-Type": "image/jpeg"}

            def raise_for_status(self):
                return None
        import requests
        baixados = []
        monkeypatch.setattr(requests, "get", lambda url, timeout=30: baixados.append(url) or _Resp())
        a = modo_cliente.get("/t/campo/cliente/os/5001/anexo/0")
        assert a.status_code == 200 and a.mimetype == "image/jpeg" and a.data.startswith(b"\xff\xd8")
        assert baixados == ["https://arquivos.exemplo.test/a.jpg?assinatura=1"]
        assert modo_cliente.get("/t/campo/cliente/os/5001/anexo/9").status_code == 404
        # a OS de usina de outro cliente não abre, nem o anexo dela
        OC.limpar()
        fracttal.usar_fornecedor(_fracttal([], site="Outro - Coração 1 - SC", codigo="THPN-COR100-INVR1"))
        assert modo_cliente.get("/t/campo/cliente/os/5001").status_code == 404
        assert modo_cliente.get("/t/campo/cliente/os/5001/anexo/0").status_code == 404
    finally:
        fracttal.usar_fornecedor(None)
        OC.limpar()
