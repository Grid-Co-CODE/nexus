"""Modo cliente, 16/12/2026 (Levi, olhando o da Athon): os chamados de EQUIPAMENTO no Comando e numa tela Chamados só do
cliente (o conteúdo do relatório das Garantias, com o histórico de cada chamado), e o card INTEIRO da OS no clique (o do
OS Creator, sem as ações), lido do Fracttal pelo Nexus com a conferência da usina antes de ler o resto.

Banco falso do test_campo_responsaveis (Thopen = cliente 1: Altair e Brodowski 1; Outro Cliente: Coração 1). Nomes,
números e respostas de mentira: o repositório é público."""
import datetime as dt
import re
import sys
import time

import pytest
from test_campo_responsaveis import manut, tela  # noqa: F401  (fixtures)
from test_campo_visao import _aba, banco  # noqa: F401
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
    assert "OS 9101" in html and 'title="Altair">Altair</td>' in html and "Altair 1" not in html
    assert "9102" not in html and "Coração" not in html                  # o chamado de outro cliente não aparece
    fim = modo_cliente.get("/t/campo/chamados?ver=fim").get_data(as_text=True)
    assert "OS 9103" in fim and "OS 9103" not in html and "OS 9101" not in fim      # o concluído, no número dele
    # o histórico de status e comentários na linha, com a abertura no fim
    hist = html.split('id="cli-ch-9101"', 1)[1].split("</template>", 1)[0]
    assert "O fabricante confirmou o envio da placa." in hist and "Abertura do chamado." in hist
    assert "<dt>Ticket do fornecedor</dt><dd>SR 1</dd>" in hist
    numeros = html.split("cli-ch-kpis", 1)[1].split("</nav>", 1)[0]
    assert dict(re.findall(r'kb-kpi-rot">([^<]+)</span>\s*<span class="kb-kpi-linha"><b class="[^"]*">(\d+)</b>', numeros)) == {
        "Em andamento": "1", "Com o fabricante": "0", "Com a Grid": "0", "Com você": "0", "Recebidos": "1", "Concluídos": "1"}
    assert "Pessoa Teste" not in html                                    # o responsável interno não vai ao cliente
    menu = html.split('<nav class="menu"', 1)[1].split("</nav>", 1)[0]
    assert "/t/campo/chamados" in menu and "ph-headset" in menu


def test_o_comando_conta_os_chamados_de_equipamento_do_cliente(cliente_tela, modo_cliente, quadro):
    html = modo_cliente.get("/t/campo/cliente").get_data(as_text=True)
    numeros = html.split('class="vc-numeros"', 1)[1].split('<section class="vc-q"', 1)[0]
    assert "Chamados de equipamento" in numeros and "<b>1</b> em andamento" in numeros
    assert "em 90 dias" not in numeros                                   # 22/12/2026: o concluído fica na tela Chamados
    det = html.split('id="vc-det-1"', 1)[1].split("</section>", 1)[0]
    assert "/t/campo/chamados?os=9101" in det


def test_sem_a_copia_do_quadro_e_sem_o_banco_a_tela_avisa_e_o_comando_fica_sem_leitura(cliente_tela, modo_cliente, quadro,
                                                                                       tela):  # noqa: F811
    _aba(tela, "nexus_chamados", "fato_chamado", [])    # com o fato, valem os chamados do banco (22/12/2026)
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
    w = {"id_work_orders_tasks": tid, "wo_folio": "5001", "id_work_order": 77001, "id_status_work_order": 3,
         "groups_1_description": site, "code": codigo, "items_log_description": ativo, "task_status": estado,
         "description": "Preventiva semestral", "note": "Trocar o filtro na próxima visita.",
         "tasks_log_task_type_main": "Preventiva", "tasks_log_types_description": "Elétrica",
         "priorities_description": "VERY_HIGH", "created_by": "  Pessoa   Criadora ", "creation_date": "2026-12-01T12:00:00+00:00",
         "personnel_description": "Pessoa Técnica ", "initial_date": "2026-12-02T11:00:00+00:00",
         "final_date": "2026-12-02T13:30:00+00:00", "date_maintenance": "2026-12-02T00:00:00+00:00",
         "real_duration": 5400, "labels": [{"description": "PREVENTIVA", "color": "#4A9EF5"},
                                           {"description": "CAMPO", "color": "red;background:url(x)"}]}
    w.update(kw)
    return w


SUBS = [{"id_work_order_task": 1, "order_number": 2, "description": "Estado do inversor", "value": "2",
         "id_task_form_item_type": 4},
        {"id_work_order_task": 1, "order_number": 1, "description": "Inversor ligado?", "value": "true",
         "id_task_form_item_type": 2},
        {"id_work_order_task": 1, "order_number": 3, "description": "Local", "value": "-23.5505,-46.6333",
         "id_task_form_item_type": 6},
        {"id_work_order_task": 1, "order_number": 4, "description": "Foto do inversor", "value": "",
         "id_task_form_item_type": 9},
        {"id_work_order_task": 2, "order_number": 1, "description": "Observação", "value": "", "id_task_form_item_type": 1}]
# a descrição que o App grava na foto: o nome da subtarefa, o GPS e a hora
ANEXOS = [{"id_work_order_task": 1, "description": "Foto do inversor · GPS -23.5505,-46.6333 · 2026-12-02T10:31:00",
           "value": "https://arquivos.exemplo.test/a.jpg?assinatura=1"},
          {"id_work_order_task": 2, "description": "Relatório", "value": "https://arquivos.exemplo.test/r.pdf?assinatura=1"}]


def test_o_card_monta_como_o_do_os_creator_sem_o_gps():
    tarefas = [_tarefa(2, "Thopen - Altair 1 - SP", "THPN-ALT100-INVR2", ativo="Inversor 2 {THPN-ALT100-INVR2}",
                       real_duration=600, task_status="IN_PROGRESS", final_date=None),
               _tarefa(1, "Thopen - Altair 1 - SP", "THPN-ALT100-INVR1")]
    c = OC.montar(5001, tarefas, SUBS, ANEXOS, ["Altair"], solicitacao="SS-123")
    # o status e a cor do card do OS Creator; a OS concluída tem fim, a duração no formato do card
    assert (c["status"], c["status_cor"], c["tipo"], c["titulo"], c["usinas"]) == (
        "Concluída", "#48D07A", "Preventiva", "Preventiva semestral", ["Altair"])
    assert (c["evento"], c["fim"], c["duracao"], c["duracao_ajuda"]) == (
        "02/12/2026 08:00", "02/12/2026 10:30", "2h 30m", "do evento ao fim")         # UTC → Brasília
    assert (c["criada_data"], c["criada_hora"], c["criado_por"], c["solicitacao"]) == (
        "01/12/2026", "às 09:00", "Pessoa Criadora", "SS-123")
    assert c["atribuidos"] == [{"nome": "Pessoa Técnica", "iniciais": "PT"}]
    # a cor da etiqueta só vai ao style quando é um hexadecimal de verdade
    assert c["etiquetas"] == [{"nome": "PREVENTIVA", "cor": "#4A9EF5"}, {"nome": "CAMPO", "cor": ""}]
    assert c["ativos"] == ["Inversor 1", "Inversor 2"] and c["varias"]
    assert c["registro"] == [("Tipo de tarefa", "Preventiva"), ("Classificação", "Elétrica"), ("Criticidade", "Muito alta")]
    g1, g2 = c["tarefas"]                                                   # na ordem das tarefas do Fracttal
    assert (g1["n"], g1["ativo"], g1["situacao"], g1["sit"], g1["tempo"], g1["execucao"], g1["programada"]) == (
        1, "Inversor 1", "Finalizada", "ok", "1h 30m", "02/12 08:00 → 02/12 10:30", "01/12")
    assert (g2["situacao"], g2["sit"], g2["execucao"]) == ("Iniciada", "and", "02/12 08:00 → em aberto")
    # a ordem do formulário, a resposta como o card mostra, a localização que não vira texto e a foto na subtarefa dela
    assert [(s["descricao"], s["tipo"], s["resposta"], s["feita"], s["fotos"]) for s in g1["subtarefas"]] == [
        ("Inversor ligado?", "Sim/Não", "Sim", True, []), ("Estado do inversor", "Verificação", "Alerta", True, []),
        ("Local", "Localização", "Localização registrada", True, []), ("Foto do inversor", "Foto", "", True, [0])]
    assert (c["feito"]["feitas"], c["feito"]["total"], c["feito"]["pct"], c["feito"]["classe"]) == (4, 5, 80, "parcial")
    assert [(a["nome"], a["imagem"], a["da_sub"]) for a in c["anexos"]] == [
        ("Foto do inversor", True, True), ("Relatório", False, False)]
    assert (c["n_anexos_sub"], c["n_anexos_os"]) == (1, 1)
    assert "23.55" not in str(c) and "46.63" not in str(c) and "arquivos.exemplo" not in str(c)
    # a OS cancelada leva o motivo; a que ainda não fechou fica sem fim e diz isso
    c4 = OC.montar(5001, [_tarefa(1, "x", "y", id_status_work_order=4, task_status="IN_PROGRESS",
                                  work_orders_status_custom_description="Duplicada")], [], [], [])
    assert (c4["status"], c4["fim"], c4["duracao_ajuda"], c4["cancelamento"], c4["feito"]["classe"]) == (
        "Cancelada", "—", "OS ainda sem data de fim", "Duplicada", "vazia")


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
            return {"data": SUBS[:4]}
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


# o que o card do OS Creator tem e o do cliente NÃO pode ter (Levi, 16/12/2026: "não coloca esses botões")
ACOES = ("Fluxo", "Enviar para verificação", "Concluir OS", "Cancelar OS", "Abrir chamado", "Fazer OS",
         "Retornar para responsável", "Incluir anexo", ">trocar<", ">editar<", ">definir<", "data-acao")


def test_a_janela_mostra_o_card_sem_as_acoes_com_o_pdf_e_a_solicitacao(cliente_tela, modo_cliente, monkeypatch):
    OC.limpar()
    fracttal.usar_fornecedor(_fracttal([]))
    monkeypatch.setattr(OC, "_solicitacao", lambda wid: "SS-123" if wid == 77001 else "")
    try:
        r = modo_cliente.get("/t/campo/cliente/os/5001?parcial=1")
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and "<html" not in html and html.lstrip().startswith("<section class=\"det\"")
        assert "OS 5001" in html and "Ordem de serviço" in html and ">Concluída<" in html and "#48D07A" in html
        assert "Subtarefas" in html and "Inversor ligado?" in html and "Alerta" in html and "Localização registrada" in html
        assert "Pessoa Criadora" in html and "Pessoa Técnica" in html and "PREVENTIVA" in html
        assert "Solicitação <i>SS-123</i>" in html and 'href="/t/campo/cliente/os/5001/pdf"' in html
        assert 'data-fechar>Fechar</button>' in html
        assert "/t/campo/cliente/os/5001/anexo/0" in html and "Anexos das subtarefas" in html
        assert "red;background" not in html                                 # a cor que não é cor não vai ao style
        for acao in ACOES:
            assert acao not in html, acao
        assert "23.55" not in html and "arquivos.exemplo" not in html     # nem o GPS nem o link assinado
        # a página da OS (o link aberto direto): o mesmo card, e o Fechar volta para a tela de onde veio
        p = modo_cliente.get("/t/campo/cliente/os/5001?volta=/t/campo/rondas").get_data(as_text=True)
        assert 'class="osx osx-pagina"' in p and '<a class="det-b ghost" href="/t/campo/rondas">Fechar</a>' in p
        # sem a solicitação conhecida, sem o selo (nunca um número inventado)
        OC.limpar()
        monkeypatch.setattr(OC, "_solicitacao", lambda wid: "")
        assert "Solicitação" not in modo_cliente.get("/t/campo/cliente/os/5001?parcial=1").get_data(as_text=True)
        # a OS de usina de outro cliente: a janela recebe 404 e vai para a página, que diz que não achou
        OC.limpar()
        fracttal.usar_fornecedor(_fracttal([], site="Outro - Coração 1 - SC", codigo="THPN-COR100-INVR1"))
        assert modo_cliente.get("/t/campo/cliente/os/5001?parcial=1").status_code == 404
        assert modo_cliente.get("/t/campo/cliente/os/5001").status_code == 404
    finally:
        fracttal.usar_fornecedor(None)
        OC.limpar()


def _fora(path):
    raise RuntimeError("o Fracttal não respondeu")


def test_sem_o_fracttal_o_card_e_o_mesmo_com_o_resumo_do_banco(cliente_tela, modo_cliente):
    """16/12/2026, o Levi vendo a página antiga (a do retrato do banco): "essa tela ridícula aqui de feia". Sem o Fracttal,
    o mesmo card (janela e página), só com o que o banco tem, o aviso, e sem o PDF; a OS de outro cliente segue 404."""
    OC.limpar()
    fracttal.usar_fornecedor(_fora)
    try:
        for url in ("/t/campo/cliente/os/901?parcial=1", "/t/campo/cliente/os/901"):
            r = modo_cliente.get(url)
            html = r.get_data(as_text=True)
            assert r.status_code == 200, url
            assert '<section class="det"' in html and "OS 901" in html and "o Fracttal não respondeu" in html, url
            assert "Aberta em" in html and "Programada para" in html and "Tarefas (" in html, url
            assert "/pdf" not in html and "cn-pill" not in html and "cos-datas" not in html, url
        assert modo_cliente.get("/t/campo/cliente/os/902?parcial=1").status_code == 404
        p = modo_cliente.get("/t/campo/cliente/os/902")
        assert p.status_code == 404 and 'class="osx osx-pagina"' in p.get_data(as_text=True)
        # sem o Fracttal não dá para dizer que a OS não existe (22/12/2026)
        assert "não carregou agora" in p.get_data(as_text=True) and "Não achamos" not in p.get_data(as_text=True)
    finally:
        fracttal.usar_fornecedor(None)
        OC.limpar()


def test_os_chamados_abrem_com_o_comando_do_cliente_ate_alguem_decidir():
    """Levi, 16/12/2026: "Também não incluiu a parte de chamados. Tem que incluir". Marcado o Comando do setor Clientes,
    os Chamados vêm junto; a decisão gravada da tela dos Chamados (desmarcar em Base › Acessos) vale por cima."""
    from nexus.auth import setor_telas as ST
    from nexus.cadastro import setor_ids as SID

    def d(tela, liberada, quando, setor=SID.CLIENTES):
        return {"setor_id": setor, "tela": tela, "liberada": liberada, "decidida_em": quando}
    # e as Ocorrências pela mesma regra, desde 22/12/2026
    assert ST.vigentes([d("campo/cliente", True, 1)])[SID.CLIENTES] == {"campo/cliente", "campo/chamados",
                                                                        "cos/normalizacoes"}
    assert ST.vigentes([d("campo/cliente", True, 1), d("campo/chamados", False, 2),
                        d("cos/normalizacoes", False, 2)])[SID.CLIENTES] == {"campo/cliente"}
    assert SID.CLIENTES not in ST.vigentes([d("campo/cliente", False, 1)])
    assert ST.vigentes([d("campo/cliente", True, 1, setor=SID.PCM)]) == {SID.PCM: {"campo/cliente"}}


def test_as_telas_do_cliente_carregam_a_janela_e_as_da_grid_nao(cliente_tela, modo_cliente, logado):
    html = modo_cliente.get("/t/campo/cliente").get_data(as_text=True)
    assert "cliente-os.js" in html and "os-card.css" in html
    with logado.session_transaction() as s:
        s.pop("modo_cliente")                                            # de volta ao Nexus da Grid
    assert "cliente-os.js" not in logado.get("/").get_data(as_text=True)


class _Resp:
    content = b"\xff\xd8\xffimagem"
    headers = {"Content-Type": "image/jpeg"}

    def raise_for_status(self):
        return None


def test_o_anexo_passa_pelo_nexus(cliente_tela, modo_cliente, monkeypatch):
    OC.limpar()
    fracttal.usar_fornecedor(_fracttal([]))
    try:
        import requests
        baixados = []
        monkeypatch.setattr(requests, "get", lambda url, timeout=30: baixados.append(url) or _Resp())
        a = modo_cliente.get("/t/campo/cliente/os/5001/anexo/0")
        assert a.status_code == 200 and a.mimetype == "image/jpeg" and a.data.startswith(b"\xff\xd8")
        assert baixados == ["https://arquivos.exemplo.test/a.jpg?assinatura=1"]
        assert modo_cliente.get("/t/campo/cliente/os/5001/anexo/9").status_code == 404
        OC.limpar()
        fracttal.usar_fornecedor(_fracttal([], site="Outro - Coração 1 - SC", codigo="THPN-COR100-INVR1"))
        assert modo_cliente.get("/t/campo/cliente/os/5001/anexo/0").status_code == 404
    finally:
        fracttal.usar_fornecedor(None)
        OC.limpar()


def _jpeg() -> bytes:
    from io import BytesIO

    from PIL import Image
    b = BytesIO()
    Image.new("RGB", (40, 30), (90, 120, 160)).save(b, "JPEG")
    return b.getvalue()


def test_o_pdf_e_o_do_os_creator_sem_os_recursos(cliente_tela, modo_cliente, monkeypatch):
    from io import BytesIO

    from pypdf import PdfReader
    OC.limpar()
    fracttal.usar_fornecedor(_fracttal([]))
    monkeypatch.setattr(OC, "_solicitacao", lambda wid: "SS-123")
    foto = _jpeg()
    monkeypatch.setattr(OC, "_baixar", lambda url: foto)
    try:
        r = modo_cliente.get("/t/campo/cliente/os/5001/pdf")
        assert r.status_code == 200 and r.mimetype == "application/pdf" and r.data.startswith(b"%PDF")
        assert "attachment" in r.headers["Content-Disposition"] and "OS%205001.pdf" in r.headers["Content-Disposition"]
        texto = " ".join(p.extract_text() for p in PdfReader(BytesIO(r.data)).pages)
        assert "5001" in texto and "Preventiva semestral" in texto and "Inversor ligado?" in texto
        assert "SS-123" in texto and "Pessoa Técnica" in texto and "Elétrica" in texto
        assert "Recursos" not in texto and "recurso" not in texto.lower()    # o recurso traz custo: a seção sai
        assert "23.55" not in texto and "arquivos.exemplo" not in texto
        OC.limpar()
        fracttal.usar_fornecedor(_fracttal([], site="Outro - Coração 1 - SC", codigo="THPN-COR100-INVR1"))
        assert modo_cliente.get("/t/campo/cliente/os/5001/pdf").status_code == 404
    finally:
        fracttal.usar_fornecedor(None)
        OC.limpar()


def test_o_pdf_da_grid_segue_com_os_recursos():
    """A troca no os_pdf (recursos=False tira a seção) não muda o PDF do OS Creator: None e [] seguem dizendo."""
    from io import BytesIO

    from pypdf import PdfReader
    os_pdf = ponte.modulo_do_clone("os_web.os_pdf")
    for recursos, frase in ((None, "Não consegui ler os recursos"), ([], "Nenhum recurso lançado")):
        m = os_pdf.modelo({"folio": "1", "descricao": "x"}, recursos=recursos)
        texto = " ".join(p.extract_text() for p in PdfReader(BytesIO(os_pdf.gerar(m))).pages)
        assert "Recursos" in texto and frase in texto
