"""Usinas 360° → Almoxarifado das minhas usinas (21/12/2026, pedido do PCM com o mockup de 18/12): o inventário e as peças
das usinas do Supervisor de Contrato e do Supervisor de Campo, só leitura.

O que estes testes seguram: o recorte por pessoa (o supervisor só vê as usinas em que é o gestor de contrato ou o
responsável O&M; o PCM e o administrador veem todas e escolhem um supervisor), as contas (as mesmas do andamento do PCM,
recortadas), o estado vazio, a leitura recusada (a frase, nunca número pela metade) e quem pode abrir. Dado de mentira:
usinas, clientes e pessoas inventados, sem nome de gente."""
from datetime import datetime, timezone
import re

import pytest
from test_pcm_publicar import _no_setor, _pessoa

from nexus.cadastro import setor_ids as SID
from nexus.campo import visao
from nexus.torres.campo import almox_supervisor as M

URL = "/t/campo/almoxarifado"
AGORA = datetime(2026, 12, 21, 15, 0, tzinfo=timezone.utc)
SUP_CONTRATO, SUP_CAMPO, OUTRO, TEC_UM, TEC_DOIS = 101, 102, 103, 201, 202
DONOS = {1: {"gestor": SUP_CONTRATO, "responsavel": SUP_CAMPO, "tecnico": TEC_UM},
         2: {"gestor": SUP_CONTRATO, "responsavel": None, "tecnico": TEC_UM},
         3: {"gestor": OUTRO, "responsavel": SUP_CAMPO, "tecnico": TEC_DOIS},
         4: {"gestor": OUTRO, "responsavel": None, "tecnico": None},
         5: {"gestor": SUP_CONTRATO, "responsavel": None, "tecnico": TEC_DOIS}}
NOMES = {SUP_CONTRATO: "Supervisor Um", SUP_CAMPO: "Supervisor Dois", OUTRO: "Supervisor Tres", TEC_UM: "Técnico Um",
         TEC_DOIS: "Técnico Dois"}


def _linha(uid, sit, ultima="", recontagem=False, nota=""):
    from nexus.pcm.inventario.andamento import ROTULO, TOM
    return {"id": uid, "nome": f"Usina {'ABCDE'[uid - 1]}", "cliente": "Cliente Alfa", "situacao": sit,
            "rotulo": ROTULO[sit], "tom": TOM[sit], "recontagem": recontagem, "ultima": ultima,
            "almoxarifados": [] if sit == "fora" else [{"id": str(900 + uid), "nome": f"Almox {uid}", "situacao": sit}],
            "nota": nota}


ANDAMENTO = {
    "linhas": [_linha(1, "auditada", "05/12/2026", recontagem=True), _linha(2, "refazer", "10/11/2026"),
               _linha(3, "nunca"), _linha(4, "andamento", "18/12/2026"), _linha(5, "fora", nota="sem almoxarifado")],
    "meses": [{"rotulo": "out", "ids": {1: "auditada", 2: "auditada", 3: "nunca", 4: "refazer", 5: "fora"}},
              {"rotulo": "nov", "ids": {1: "auditada", 2: "refazer", 3: "nunca", 4: "auditada", 5: "fora"}},
              {"rotulo": "dez", "ids": {1: "auditada", 2: "refazer", 3: "nunca", 4: "andamento", 5: "fora"}}],
    "recontagens": [{"tipo": "peca", "contagem_id": "c1", "id_almox": "901", "id_item": "7", "codigo": "SP-77",
                     "quando": "2026-12-18T12:00:00Z", "atendida_por": None},
                    {"tipo": "inteira", "contagem_id": "c3", "id_almox": "903", "id_item": "", "codigo": "",
                     "quando": "2026-12-20T12:00:00Z", "atendida_por": None}],
    "mes": "dezembro"}


def _peca(uid, codigo, saldo, minimo, sit, avariada=False):
    return {"usina_id": uid, "usina": f"Usina {'ABCDE'[uid - 1]}", "id_almox": str(900 + uid), "almox": f"Almox {uid}",
            "id_item": codigo, "codigo": codigo, "nome": f"Peça {codigo}", "saldo": saldo, "minimo": minimo,
            "situacao": sit, "avariada": avariada, "unidade": "un", "falta": max((minimo or 0) - (saldo or 0), 0)}


PECAS = {"estado": "ok", "linhas": [
    _peca(1, "SP-1", 3, 2, "ok"), _peca(1, "SP-2", 1, 2, "abaixo"), _peca(1, "SP-3-AV", 2, 0, "sem_minimo", avariada=True),
    _peca(2, "SP-4", 0, 0, "zerada"), _peca(3, "SP-5", 0, 1, "abaixo"), _peca(4, "SP-6", 5, 5, "no_limite")]}


@pytest.fixture
def tela(app, monkeypatch):
    """As leituras dubladas: o cadastro (de quem é cada usina), o andamento do PCM e as peças."""
    monkeypatch.setattr(M, "ler_cadastro", lambda: {"donos": DONOS, "nomes": NOMES})
    monkeypatch.setattr(M, "ler_andamento", lambda cfg: ANDAMENTO)
    monkeypatch.setattr(M, "ler_pecas", lambda: PECAS)
    monkeypatch.setattr(M, "_agora", lambda: AGORA)
    return app


def _como(app, monkeypatch, setor, pid):
    _no_setor(monkeypatch, setor)
    c = _pessoa(app)
    with c.session_transaction() as s:
        s["amx_pessoa_id"] = pid or 0
    return c


def _html(c, q=""):
    r = c.get(URL + q)
    return r.status_code, r.get_data(as_text=True)


def _linhas(h, a_vista=True):
    """As linhas da lista da aba aberta (`{atributo: valor}`): as que o filtro do endereço deixa à vista, ou todas."""
    trs = re.findall(r"<tr( data-fl-linha[^>]*)>", h)
    return [dict(re.findall(r'data-([\w-]+)="([^"]*)"', t)) for t in trs if not a_vista or not t.endswith(" hidden")]


def _numeros(h):
    """Os números da faixa, pela chave do filtro de cada um."""
    return {k: v for k, v in re.findall(r'data-fl-chip="(\w+)".*?<b class="kb-kpi-v[^>]*>([^<]*)</b>', h, re.S)}


# ── a tela no menu ────────────────────────────────────────────────────────────────────────────────────────────────────

def test_a_tela_mora_no_usinas_360_e_e_dos_quatro_setores():
    from nexus.torres.campo import TORRE
    t = TORRE.tela("almoxarifado")
    assert t.nome == "Almoxarifado das minhas usinas"
    assert set(t.do_setor) == {SID.PCM, SID.SUPERVISAO_CAMPO, SID.RESPONSAVEL_UFV, SID.SUPERVISOR_CONTRATO}


# ── as contas puras ───────────────────────────────────────────────────────────────────────────────────────────────────

def test_a_carteira_e_do_gestor_de_contrato_ou_do_responsavel_om():
    assert M.carteira(DONOS, SUP_CONTRATO) == {1, 2, 5}
    assert M.carteira(DONOS, SUP_CAMPO) == {1, 3}
    assert M.carteira(DONOS, TEC_UM) == set()           # o técnico não é dono: a tela é do supervisor
    assert M.carteira(DONOS, None) == set()


def test_quem_ve_o_que():
    assert M.quem_ve(SID.PCM, False, None, DONOS)["todas"] is True
    assert M.quem_ve(SID.PERFORMANCE, True, None, DONOS)["todas"] is True              # o administrador
    q = M.quem_ve(SID.SUPERVISAO_CAMPO, False, SUP_CAMPO, DONOS)
    assert q["pode"] and not q["todas"] and q["ids"] == {1, 3}
    assert M.quem_ve(SID.RESPONSAVEL_UFV, False, None, DONOS) == {"pode": True, "todas": False, "ids": set(), "minhas": set()}
    assert M.quem_ve(SID.PERFORMANCE, False, TEC_UM, DONOS)["pode"] is False          # outro setor, sem usina
    assert M.quem_ve(SID.PERFORMANCE, False, SUP_CONTRATO, DONOS)["ids"] == {1, 2, 5}  # outro setor, dono de usina


def test_as_contas_recortam_o_andamento_do_pcm():
    d = M.montar_pagina(ANDAMENTO, PECAS, DONOS, NOMES, {1, 2, 5}, AGORA)
    # as mesmas contas do andamento (`andamento.contas`), só das usinas dele: a 5 está fora da conta
    assert {k: d["contas"][k] for k in ("total", "auditada", "refazer", "nunca", "fora", "pct")} == \
        {"total": 2, "auditada": 1, "refazer": 1, "nunca": 0, "fora": 1, "pct": 50}
    assert [m["pct"] for m in d["meses"]] == [100, 50, 50]
    # a pior primeiro, a de fora no fim; o técnico pelo nome do cadastro; a recontagem no rótulo
    assert [x["id"] for x in d["linhas"]] == [2, 1, 5]
    um = next(x for x in d["linhas"] if x["id"] == 1)
    assert um["tecnico"] == "Técnico Um" and um["rotulo"] == "Auditada (recontagem pedida)"
    assert um["pecas"] == {"pecas": 3, "abaixo": 1, "avariadas": 1}
    # só os pedidos das usinas dele, com o que recontar e há quantos dias
    assert d["recontagens"] == [{"usina": "Usina A", "usina_id": 1, "o_que": "a peça SP-77", "pedida": "18/12/2026", "dias": 3,
                                 "oculta": False}]
    assert d["tecnicos"] == [{"nome": "Técnico Um", "auditadas": 1, "usinas": 2, "sem": False}]


def test_a_cobranca_so_na_que_pede_e_sem_telefone():
    d = M.montar_pagina(ANDAMENTO, PECAS, DONOS, NOMES, None, AGORA)
    cob = {x["id"]: x["cobranca"] for x in d["linhas"]}
    assert cob[2] == ("Usina B: o inventário de dezembro ainda não foi feito (a última contagem é de 10/11/2026). Fazer "
                      "pelo App de Campo, em Inventário.")
    assert cob[3] == "Usina C: o PCM pediu para recontar o inventário inteiro. Fazer pelo App de Campo, em Inventário."
    assert cob[1].startswith("Usina A: o PCM pediu para recontar a peça SP-77")
    assert cob[4] == "" and cob[5] == ""                       # em andamento e fora da conta: nada a cobrar


def test_as_pecas_das_minhas_usinas():
    d = M.montar_pagina(ANDAMENTO, PECAS, DONOS, NOMES, {1, 2, 5}, AGORA)
    # as usinas são as que têm peça na lista: a B só tem a zerada, que não entra
    assert d["pecas_contas"] == {"com_saldo": 3, "abaixo": 1, "avariadas": 1, "usinas": 1}
    # a zerada sem mínimo fica só na tela do PCM; a abaixo do mínimo primeiro; o rótulo é o da tela do PCM
    assert [(x["codigo"], x["rotulo"]) for x in d["pecas"]] == [("SP-2", "abaixo do mínimo"), ("SP-3-AV", "sem mínimo"),
                                                                ("SP-1", "em dia")]


def test_sem_as_pecas_a_auditoria_segue_e_as_colunas_ficam_sem_numero():
    d = M.montar_pagina(ANDAMENTO, {"estado": "sem_livro"}, DONOS, NOMES, {1}, AGORA)
    assert not d["pecas_ok"] and d["pecas_aviso"] and d["pecas"] == []
    assert d["linhas"][0]["pecas"] is None and d["contas"]["auditada"] == 1


# ── a leitura recusada ────────────────────────────────────────────────────────────────────────────────────────────────

def test_a_leitura_recusada_vira_a_frase_do_erro(app, monkeypatch):
    from nexus.dados import fato_inventario
    from nexus.pcm.inventario import andamento

    def recusa(cfg, *a, **k):
        raise fato_inventario.Recusada("O livro do inventário não foi lido agora.")
    monkeypatch.setattr(andamento, "montar", recusa)
    visao.limpar()
    with app.app_context():
        assert M.ler_andamento(app.config) == {"erro": "O livro do inventário não foi lido agora."}
    visao.limpar()


def test_a_tela_com_a_leitura_recusada_mostra_a_frase_e_nenhum_numero(tela, monkeypatch):
    monkeypatch.setattr(M, "ler_andamento", lambda cfg: {"erro": "O livro do inventário não foi lido agora."})
    st, h = _html(_como(tela, monkeypatch, SID.SUPERVISAO_CAMPO, SUP_CAMPO))
    assert st == 200 and "O livro do inventário não foi lido agora." in h
    assert "Auditadas no mês" not in h and "Minhas usinas" not in h and "data-fl-chip" not in h


# ── a página ──────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_o_supervisor_so_ve_as_dele(tela, monkeypatch):
    st, h = _html(_como(tela, monkeypatch, SID.SUPERVISAO_CAMPO, SUP_CAMPO))
    assert st == 200
    assert "Usina A" in h and "Usina C" in h and "Usina B" not in h and "Usina D" not in h
    # o filtro Supervisor é só de quem vê todas: nem o campo, nem os nomes nas linhas
    assert 'name="supervisor"' not in h and "data-f-supervisor" not in h and "Supervisor Um" not in h
    assert "Copiar cobrança" in h and "Recontagens pendentes" in h and "Técnico Um" in h
    assert 'class="gc-explica' in h or "gc-titulo-explica" in h


def test_o_supervisor_de_contrato_ve_as_do_contrato(tela, monkeypatch):
    st, h = _html(_como(tela, monkeypatch, SID.SUPERVISOR_CONTRATO, SUP_CONTRATO))
    assert st == 200 and "Usina A" in h and "Usina B" in h and "Usina E" in h and "Usina C" not in h
    assert "amx-fora" in h and "sem almoxarifado" in h          # a de fora da conta, no fim, com a nota


def test_sem_usina_no_nome_o_estado_vazio(tela, monkeypatch):
    st, h = _html(_como(tela, monkeypatch, SID.RESPONSAVEL_UFV, None))
    assert st == 200 and M.VAZIO in h and "Auditadas no mês" not in h


def test_o_pcm_ve_todas_e_filtra_por_supervisor(tela, monkeypatch):
    c = _como(tela, monkeypatch, SID.PCM, None)
    st, h = _html(c)
    assert st == 200 and 'name="supervisor"' in h and {x["f-usina"] for x in _linhas(h)} == {f"Usina {u}" for u in "ABCDE"}
    assert "Supervisor Um" in h and "Supervisor Tres" in h       # as opções do filtro (só na memória da página)
    assert _numeros(h) == {"auditada": "25%", "andamento": "1", "refazer": "1", "nunca": "1"}
    # as linhas vêm todas, com as que o filtro esconde marcadas, e os números são só das que ficam
    st, h = _html(c, "?supervisor=Supervisor+Tres")
    assert st == 200 and {x["f-usina"] for x in _linhas(h)} == {"Usina C", "Usina D"} and len(_linhas(h, False)) == 5
    assert _numeros(h) == {"auditada": "0%", "andamento": "1", "refazer": "0", "nunca": "1"}
    st, h = _html(c, "?supervisor=Ninguem")
    assert st == 200 and _linhas(h) == [] and "Nenhuma usina com esses filtros." in h


def test_a_barra_e_a_do_pcm_a_mesma_nas_duas_abas(tela, monkeypatch):
    """Levi, 22/12/2026: "tem um filtro em cima e mais dois filtros dentro da tabela? padronize". Uma barra só, entre os números
    e a lista; a escolha vai no link da outra aba."""
    c = _como(tela, monkeypatch, SID.PCM, None)
    for aba in ("auditorias", "pecas"):
        st, h = _html(c, f"?aba={aba}&supervisor=Supervisor+Um&usina=Usina+A")
        assert st == 200 and h.count("data-filtro-local") == 1 and h.count("data-fl-texto") == 1
        assert re.findall(r'<select id="amx-f-(\w+)"', h) == ["cliente", "usina", "supervisor"]
        assert h.index("data-fl-chips") < h.index("data-filtro-local") < h.index("data-fl-grupo")
        assert {x["f-usina"] for x in _linhas(h)} == {"Usina A"}
        links = re.findall(r'<a href="\?(aba=[^"]*)"', h)
        assert len(links) == 2 and all("usina=Usina+A" in x and "supervisor=Supervisor+Um" in x for x in links)


def test_a_usina_sem_supervisor_nao_passa_pelo_filtro_do_supervisor(tela, monkeypatch):
    """22/12/2026: na página, 6 usinas sem supervisor no cadastro apareciam em qualquer supervisor (103 no lugar de 97): a linha
    vinha sem o data-f-supervisor, e o filtro-local.js deixa passar a linha que não tem o atributo."""
    monkeypatch.setattr(M, "ler_cadastro", lambda: {"donos": {u: DONOS[u] for u in (1, 2, 5)}, "nomes": NOMES})
    c = _como(tela, monkeypatch, SID.PCM, None)
    for aba in ("auditorias", "pecas"):
        _, h = _html(c, f"?aba={aba}&supervisor=Supervisor+Um")
        todas = {x["f-usina"]: x.get("f-supervisor") for x in _linhas(h, False)}
        assert todas["Usina C"] == "" and None not in todas.values()
        assert "Usina C" not in {x["f-usina"] for x in _linhas(h)}


def test_o_numero_clicado_filtra_sem_mudar_os_numeros(tela, monkeypatch):
    c = _como(tela, monkeypatch, SID.PCM, None)
    _, tudo = _html(c)
    st, h = _html(c, "?situacao=nunca")
    assert st == 200 and [x["f-usina"] for x in _linhas(h)] == ["Usina C"] and _numeros(h) == _numeros(tudo)


def test_o_administrador_ve_todas(tela, logado):
    h = logado.get(URL).get_data(as_text=True)
    assert all(f"Usina {u}" in h for u in "ABCDE") and 'name="supervisor"' in h


def test_a_aba_pecas_pelo_endereco(tela, monkeypatch):
    st, h = _html(_como(tela, monkeypatch, SID.SUPERVISAO_CAMPO, SUP_CAMPO), "?aba=pecas")
    assert st == 200 and 'aria-current="page">Peças</a>' in h and "Minhas usinas (" not in h
    assert "SP-2" in h and "SP-5" in h and "SP-4" not in h and "SP-6" not in h
    assert "quem muda é o PCM" in h
    # os números que filtram a lista (22/12/2026): cada linha diz se está abaixo do mínimo e se é avariada com saldo
    n = _numeros(h)
    assert set(n) == {"saldo", "abaixo", "avariada"}
    for k, v in n.items():
        assert len([x for x in _linhas(h) if k in x["f-situacao"].split("|")]) == int(v)


def test_outro_setor_leva_403_com_a_regra(tela, monkeypatch):
    st, h = _html(_como(tela, monkeypatch, SID.PERFORMANCE, TEC_UM))
    assert st == 403 and M.REGRA in h and "Usina A" not in h


def test_o_cliente_nunca_ve(tela, monkeypatch):
    c = _como(tela, monkeypatch, SID.SUPERVISAO_CAMPO, SUP_CAMPO)
    with c.session_transaction() as s:
        s["via"] = "cliente"
    # o portão do cliente leva à tela dele antes (302, o comportamento da casa); sem ele, a rota diz 403
    r = c.get(URL)
    assert r.status_code in (302, 403) and "Usina A" not in r.get_data(as_text=True)


# ── a revisão de 22/12/2026 ─────────────────────────────────────────────────────────────────────────────────────────────

def test_a_conta_e_a_copia_do_andamento_do_pcm(app, monkeypatch):
    """A tela do supervisor e o Andamento do PCM leem a MESMA cópia: uma leitura só, e o número de um bate com o do outro."""
    from nexus.pcm.inventario import andamento
    lidas = []

    def montar(cfg):
        lidas.append(1)
        return {"almox_lido": True, "marcacoes_lidas": True, "n": len(lidas)}
    monkeypatch.setattr(andamento, "montar", montar)
    visao.limpar()
    try:
        assert andamento.lido(app.config)[0]["n"] == 1 and M.ler_andamento(app.config)["n"] == 1 and len(lidas) == 1
    finally:
        visao.limpar()


def test_a_pessoa_que_nao_se_leu_nao_fica_guardada(app, monkeypatch):
    """O cadastro que falhou por um instante deixava a pessoa "sem usina nenhuma" até sair e entrar de novo."""
    from flask import session

    from nexus.pcm.inventario import quem
    assert quem                                             # o módulo existe; a falha é a do cadastro
    with app.test_request_context(URL):
        session["usuario"] = {"email": "pessoa@exemplo.test", "nome": "Pessoa Teste"}

        class Caiu:
            def __init__(self, *a, **k):
                raise ConnectionError("banco fora (de mentira)")
        monkeypatch.setattr(visao, "_Base", Caiu)
        assert M.pessoa_logada() is None and "amx_pessoa_id" not in session
