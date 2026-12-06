"""O catálogo dos diagnósticos do caso de ETM (Levi, 05/12/2026, na rodada 2 da gaveta: o campo de diagnóstico oferece
"Adicionar «nome» como diagnóstico", e o Resolver passa a pedir um diagnóstico e um comentário).

Os 4 da lista do app de ETM (`marcas.DIAGNOSTICOS`, ids 1 a 4) ficam com os mesmos ids (o livro antigo da Engenharia usa
esses ids); os novos ganham id próprio, numa dimensão que só cresce no livro dos casos (`dim_diagnostico_caso_etm`), com
quem criou e quando. Nome repetido (sem diferença de maiúscula, acento ou espaço) não cria outro: usa o existente.

Banco de mentira (`pg_falso`), as cópias do Fracttal dubladas (o `_dublar` das ações). Nenhuma usina, cliente ou pessoa
real."""
from datetime import datetime, timezone

import pytest

from etm_casos_apoio import ev
from pg_falso import Resposta
from test_engenharia_acompanhamento import _como
from test_engenharia_etm import banco  # noqa: F401
from test_performance_etm_casos_acoes import OS_ALFA, PESSOA_A, VIRADA, _dublar
from test_performance_etm_casos_tela import DE_FORA, PERFORMANCE, SAME
from nexus.auth import setor_telas as ST
from nexus.dados import catalogo, livros
from nexus.engenharia import acompanhamento as AC
from nexus.performance.etm import acoes, conferencia, diagnosticos as D, leitura, livro, retrato

URL = "/t/performance/etm"
QUEM = {"nome": "Pessoa A", "email": "pessoa.a@exemplo.com", "hmac": "h-a"}
QUANDO = datetime(2026, 12, 5, 13, 30, tzinfo=timezone.utc)       # 10:30 de Brasília
DIAG_RESOLVER = "Escolha o diagnóstico: o Resolver pede um diagnóstico e um comentário."


# ── o catálogo, puro ──────────────────────────────────────────────────────────────────────────────────────────────────
def test_os_quatro_da_lista_do_app_ficam_com_os_mesmos_ids():
    assert D.catalogo([]) == {1: "Falha de Equipamento", 2: "Falha de Comunicação", 3: "Sujidade", 4: "Outro"}


def test_a_chave_ignora_maiuscula_acento_e_espaco():
    assert D.chave("  Falha de   Comunicação ") == D.chave("falha de comunicacao") == D.chave("FALHADECOMUNICAÇÃO")
    assert D.chave("Cabo rompido") != D.chave("Cabo solto")


def test_o_novo_ganha_o_id_seguinte_e_o_catalogo_os_traz_depois_dos_quatro():
    a = D.nova([], "Cabo rompido", QUEM, QUANDO)
    assert (a["id"], a["nome"], a["origem"], a["pessoa_hmac"]) == (5, "Cabo rompido", "pessoa", "h-a")
    assert (a["registrado_em"], a["data_id"]) == ("2026-12-05T13:30:00Z", 20261205)
    assert set(a) == set(D.CAB)
    b = D.nova([a], "Sensor descalibrado", None, QUANDO)        # o administrador da senha: sem pessoa
    assert b["id"] == 6 and b["pessoa_hmac"] == ""
    # a API do banco devolve número como texto ("5", "5.0"); a ordem é a do id, os quatro primeiro
    lidas = [dict(b, id="6.0"), dict(a, id="5")]
    assert list(D.catalogo(lidas).items())[4:] == [(5, "Cabo rompido"), (6, "Sensor descalibrado")]
    assert D.achar(D.catalogo(lidas), " cabo  ROMPIDO") == 5 and D.achar(D.catalogo(lidas), "sujidade") == 3
    assert D.achar(D.catalogo(lidas), "Cabo solto") is None


def test_o_nome_do_novo_e_uma_linha_e_tem_teto():
    a = D.nova([], "  Cabo\n rompido  ", QUEM, QUANDO)
    assert a["nome"] == "Cabo rompido"
    with pytest.raises(ValueError):
        D.nova([], "x" * (D.NOME_MAX + 1), QUEM, QUANDO)
    with pytest.raises(ValueError):
        D.nova([], "   ", QUEM, QUANDO)


def test_para_gravar_leva_os_quatro_os_lidos_e_os_novos_sem_repetir():
    a = D.nova([], "Cabo rompido", QUEM, QUANDO)
    b = D.nova([a], "Sensor descalibrado", QUEM, QUANDO)
    # o banco já tem os quatro (gravados pela 1ª vez) e o novo `a`; o `b` é o desta gravação
    lidas = [{"id": "1", "nome": "Falha de Equipamento"}, dict(a, id="5")]
    linhas = D.para_gravar(lidas, [b])
    assert [D._id(x) for x in linhas] == [1, 2, 3, 4, 5, 6]
    assert {x["origem"] for x in linhas[:4]} == {"app_etm"} and linhas[4]["nome"] == "Cabo rompido"


# ── o livro: a dimensão vai junto dos eventos, num publicar só ──────────────────────────────────────────────────────
def test_a_dimensao_esta_no_catalogo_do_livro_antes_da_gravacao():
    lv = catalogo.LIVRO_POR_NOME["nexus_etm_casos"]
    assert lv.abas == ("fato_caso_etm_evento", D.ABA) and lv.so_cresce


def test_a_gravacao_leva_a_dimensao_e_nunca_a_apaga(banco):  # noqa: F811
    livro.gravar_com(lambda antes: [ev("comentario", "2026-12-05T10:00", usina_id=7)])
    lido = livro.ler(forcar=True)
    assert len(lido["eventos"]) == 1 and [D._id(x) for x in lido["diagnosticos"]] == [1, 2, 3, 4]
    novos, diags = livro.gravar_com_catalogo(lambda eventos, dg: ([], [D.nova(dg, "Cabo rompido", QUEM, QUANDO)]))
    assert novos == [] and [d["nome"] for d in diags] == ["Cabo rompido"]
    # a gravação seguinte que só traz evento leva a dimensão inteira junto (a troca do livro é integral)
    livro.gravar_com(lambda antes: [ev("comentario", "2026-12-05T11:00", usina_id=7)])
    lido = livro.ler(forcar=True)
    assert len(lido["eventos"]) == 2 and D.catalogo(lido["diagnosticos"])[5] == "Cabo rompido"


def test_o_livro_de_antes_da_rodada_2_ganha_a_aba_do_catalogo_na_1a_gravacao(banco):  # noqa: F811
    """Em produção o livro já existe só com a aba dos eventos (03/12/2026): a 1ª gravação depois do deploy acrescenta a
    do catálogo; a trava do crescer-só aceita a aba nova (só recusa a que sumiria ou encolheria)."""
    from flask import current_app
    base, sessao = AC._banco()
    velho = ev("comentario", "2026-12-04T10:00", usina_id=7)
    livros.publicar(livro.LIVRO, livro.NOME_LIVRO, {livro.ABA: (list(livro.CAB), [[velho.get(c) for c in livro.CAB]])},
                    base=base, token=current_app.config["GRIDCO_SQL_TOKEN"], sessao=sessao)
    assert set(livros.abas(base, sessao, livro.LIVRO, fresca=True)) == {livro.ABA}
    livro.limpar()
    novos, diags = livro.gravar_com_catalogo(lambda ev_, dg: ([ev("comentario", "2026-12-05T10:00", usina_id=7)],
                                                              [D.nova(dg, "Cabo rompido", QUEM, QUANDO)]))
    lido = livro._reler()
    assert len(lido["eventos"]) == 2 and D.catalogo(lido["diagnosticos"])[5] == "Cabo rompido"
    assert set(livros.abas(base, sessao, livro.LIVRO, fresca=True)) == {livro.ABA, D.ABA}


def test_a_releitura_sem_a_aba_do_catalogo_nao_grava_por_cima(banco, monkeypatch):  # noqa: F811
    """O catálogo existe no banco (o "Cabo rompido" é o 5) e a listagem de abas deixa a dele de fora por um instante: a
    releitura acharia o catálogo vazio, o diagnóstico novo pegaria o id 5 e a troca (5 linhas por 5) passaria pela trava
    do crescer-só, trocando o nome do 5 que os eventos já apontam. O /api/workbooks diz quantas abas o livro tem: a
    releitura que trouxe menos é leitura incompleta, e nada se grava."""
    livro.gravar_com_catalogo(lambda ev_, dg: ([ev("comentario", "2026-12-05T10:00", usina_id=7)],
                                               [D.nova(dg, "Cabo rompido", QUEM, QUANDO)]))
    original, syncs = banco.get, banco.syncs

    def sem_o_catalogo(url, **k):              # o /api/sheets (a listagem de abas) sem a do catálogo
        r = original(url, **k)
        if url.endswith("/api/sheets"):
            return Resposta(200, [x for x in r.json() if x["sheet_name"] != D.ABA])
        return r
    monkeypatch.setattr(banco, "get", sem_o_catalogo)
    with pytest.raises(livros.LeituraIncompleta):
        livro.gravar_com_catalogo(lambda ev_, dg: ([ev("comentario", "2026-12-05T11:00", usina_id=7)],
                                                   [D.nova(dg, "Sensor solto", QUEM, QUANDO)]))
    monkeypatch.setattr(banco, "get", original)
    lido = livro._reler()
    assert D.catalogo(lido["diagnosticos"])[5] == "Cabo rompido" and len(lido["eventos"]) == 1
    assert banco.syncs == syncs


@pytest.mark.parametrize("aba", [livro.ABA, D.ABA])
def test_a_pagina_curta_em_qualquer_aba_nao_grava_por_cima(banco, monkeypatch, aba):  # noqa: F811
    """Revisão da rodada 2 (05/12/2026): a listagem traz as duas abas, mas a página de linhas de uma delas volta com uma
    linha a menos do que o `row_count` diz. No catálogo (1 a 6), o diagnóstico novo pegaria o 6 e a troca (6 linhas por
    6) passaria pela trava do crescer-só, trocando o nome do 6 que os eventos apontam; nos eventos (2), a troca levaria
    2 linhas por 2 e o evento que não veio sumiria. A releitura de quem grava compara as linhas lidas com o `row_count`
    das DUAS abas, numa listagem só: a curta é leitura incompleta (a rota responde 503) e nada se grava."""
    for quando, nome in (("2026-12-05T10:00", "Cabo rompido"), ("2026-12-05T10:30", "Sensor solto")):
        livro.gravar_com_catalogo(lambda ev_, dg, q=quando, n=nome: ([ev("comentario", q, usina_id=7)],
                                                                     [D.nova(dg, n, QUEM, QUANDO)]))
    sid, original, syncs = banco.abas[(livro.LIVRO, aba)]["id"], banco.get, banco.syncs

    def curta(url, **k):
        r = original(url, **k)
        if url.endswith(f"/api/sheets/{sid}/rows"):
            return Resposta(200, r.json()[:-1])
        return r
    monkeypatch.setattr(banco, "get", curta)
    with pytest.raises(livros.LeituraIncompleta, match="linhas e o banco diz"):
        livro.gravar_com_catalogo(lambda ev_, dg: ([ev("comentario", "2026-12-05T11:00", usina_id=7)],
                                                   [D.nova(dg, "Fio partido", QUEM, QUANDO)]))
    monkeypatch.setattr(banco, "get", original)
    assert banco.syncs == syncs
    lido = livro._reler()
    assert list(D.catalogo(lido["diagnosticos"]).items())[4:] == [(5, "Cabo rompido"), (6, "Sensor solto")]
    assert len(lido["eventos"]) == 2


# ── as ações: o diagnóstico novo e o Resolver ─────────────────────────────────────────────────────────────────────────
@pytest.fixture
def mesa(banco, monkeypatch):  # noqa: F811
    est = _dublar(monkeypatch)
    est.update(acesso=PERFORMANCE)
    monkeypatch.setattr(leitura, "pedir_releitura", lambda app=None, esperar=False, forcar=False: None)
    monkeypatch.setattr(conferencia, "pedir", lambda app: None)
    monkeypatch.setattr(ST, "acesso", lambda: est["acesso"])
    livro.gravar_com(lambda antes: [VIRADA])
    est["os"] = [OS_ALFA]
    yield est
    livro.limpar()


def _faz(uid, acao, quem=PESSOA_A, pode=True, **dados):
    return acoes.executar(livro.caso_id_da_usina(uid), acao, dados, quem, pode)


def _eventos(uid):
    return [e for e in livro._reler()["eventos"] if AC._int(e.get("usina_id")) == uid]


def _catalogo():
    return D.catalogo(livro._reler()["diagnosticos"])


def test_diagnostico_novo_entra_no_catalogo_e_no_caso(mesa):
    r = _faz(1, "diagnostico", nome="Cabo rompido", novo=True)
    assert r["mensagem"].startswith("Diagnóstico: Cabo rompido.")
    assert _catalogo()[5] == "Cabo rompido"
    (e,) = _eventos(1)
    assert e["evento"] == "diagnostico" and AC._int(e["diagnostico_id"]) == 5
    c = retrato.retrato()
    assert c.casos[1].atual.diagnostico_id == 5 and c.diagnosticos[5] == "Cabo rompido"
    # quem criou e quando, sem nome em claro (a API do banco tem leitura aberta)
    linha = next(x for x in livro._reler()["diagnosticos"] if D._id(x) == 5)
    assert linha["pessoa_hmac"] == AC.codigo(PESSOA_A) and linha["registrado_em"] and "Pessoa A" not in str(linha)


def test_nome_repetido_usa_o_existente(mesa):
    _faz(1, "diagnostico", nome="Cabo rompido", novo=True)
    _faz(1, "diagnostico", diagnostico_id=3)
    # sem diferença de maiúscula, acento ou espaço: o mesmo, não um novo (o fixo inclusive)
    r = _faz(1, "diagnostico", nome="  CABO   rompido ", novo=True)
    assert r["mensagem"].startswith("Diagnóstico: Cabo rompido.")
    _faz(1, "diagnostico", nome="falha de comunicacao", novo=True)
    assert list(_catalogo()) == [1, 2, 3, 4, 5]
    assert [AC._int(e["diagnostico_id"]) for e in _eventos(1)] == [5, 3, 5, 2]


def test_nome_que_nao_existe_so_entra_com_o_adicionar(mesa):
    # o digitado sem o "Adicionar «nome» como diagnóstico" não cria nada: o erro de digitação não vira diagnóstico
    # para sempre (a dimensão só cresce)
    with pytest.raises(AC.Recusada, match="não está na lista"):
        _faz(1, "diagnostico", nome="Cabo rompdo")
    with pytest.raises(AC.Recusada, match="Escolha o diagnóstico"):
        _faz(1, "diagnostico", diagnostico_id=9)
    with pytest.raises(AC.Recusada, match="Até 60 caracteres"):
        _faz(1, "diagnostico", nome="x" * 61, novo=True)
    assert _eventos(1) == [] and list(_catalogo()) == [1, 2, 3, 4]


def test_quem_e_de_fora_nao_cria_diagnostico(mesa):
    with pytest.raises(AC.Recusada, match="Só o setor Performance"):
        _faz(1, "diagnostico", pode=False, nome="Cabo rompido", novo=True)
    assert list(_catalogo()) == [1, 2, 3, 4]


def test_o_resolver_pede_o_diagnostico(mesa):
    with pytest.raises(AC.Recusada) as erro:
        _faz(1, "resolver", texto="o cabo foi trocado")
    assert str(erro.value) == DIAG_RESOLVER
    with pytest.raises(AC.Recusada, match="comentário"):
        _faz(1, "resolver", texto="  ", diagnostico_id=3)
    assert _eventos(1) == []
    # com o diagnóstico que o caso já tem, basta o comentário
    _faz(1, "diagnostico", diagnostico_id=3)
    assert _faz(1, "resolver", texto="limpeza do piranômetro")["mensagem"] == "Caso resolvido."
    assert [e["evento"] for e in _eventos(1)] == ["diagnostico", "resolvido"]


def test_o_resolver_com_diagnostico_novo_grava_os_dois_num_publicar(mesa, monkeypatch):
    publicados = []
    original = livros.publicar

    def conta(*a, **k):
        publicados.append(a[0])
        return original(*a, **k)
    monkeypatch.setattr(livros, "publicar", conta)
    r = _faz(1, "resolver", texto="o cabo foi trocado", nome="Cabo rompido", novo=True)
    assert r["mensagem"] == "Caso resolvido." and publicados == ["nexus_etm_casos"]
    d, res = _eventos(1)
    assert (d["evento"], AC._int(d["diagnostico_id"]), res["evento"]) == ("diagnostico", 5, "resolvido")
    assert d["registrado_em"] == res["registrado_em"]
    c = retrato.retrato().casos[1]
    assert (c.estado, c.atual.diagnostico_id) == ("res", 5)
    assert livro.abrir(AC._cofre(), res)["texto"] == "o cabo foi trocado"


def test_o_resolver_com_o_mesmo_diagnostico_grava_so_o_resolvido(mesa):
    _faz(1, "diagnostico", diagnostico_id=1)
    _faz(1, "resolver", texto="trocado", diagnostico_id=1)
    assert [e["evento"] for e in _eventos(1)] == ["diagnostico", "resolvido"]


def test_soltar_no_resolvido_pede_a_janela_com_diagnostico_e_comentario(mesa):
    with pytest.raises(acoes.Conflito) as erro:
        _faz(1, "mover", de="abe", para="res")
    assert erro.value.janela == "resolver" and "diagnóstico e um comentário" in str(erro.value)


def test_a_rota_do_resolver_sem_diagnostico_e_400_com_a_frase(mesa, cliente):
    c = _como(cliente, PESSOA_A)
    r = c.post(f"{URL}/caso/{livro.caso_id_da_usina(1)}", json={"acao": "resolver", "texto": "trocado"}, headers=SAME)
    assert r.status_code == 400 and r.get_json()["erro"] == DIAG_RESOLVER
    mesa["acesso"] = DE_FORA
    r = c.post(f"{URL}/caso/{livro.caso_id_da_usina(1)}",
               json={"acao": "diagnostico", "nome": "Cabo rompido", "novo": True}, headers=SAME)
    assert r.status_code == 403 and list(_catalogo()) == [1, 2, 3, 4]


def test_o_novo_aparece_em_todas_as_gavetas_e_na_linha_do_tempo(mesa, cliente):
    _faz(1, "diagnostico", nome="Cabo rompido", novo=True)
    livro.limpar()
    acoes.apontar(2, "lê zero", PESSOA_A)
    livro.limpar()
    c = _como(cliente, PESSOA_A)
    g2 = c.get(f"{URL}/caso/{livro.caso_id_da_usina(2)}").get_json()
    assert [5, "Cabo rompido"] in g2["diagnosticos"] and g2["diagnostico"] is None
    g1 = c.get(f"{URL}/caso/{livro.caso_id_da_usina(1)}").get_json()
    assert g1["diagnostico"] == {"id": 5, "nome": "Cabo rompido"}
    assert {"texto": "Diagnóstico: Cabo rompido", "tom": ""} in g1["etiquetas"]
    titulos = [p["titulo"] for b in g1["linha_do_tempo"] for p in b["passos"]]
    assert "definiu o diagnóstico Cabo rompido" in titulos


# ── a revisão da rodada 2 (05/12/2026): o "sem nome", a chave igual à da tela e a ordem do Resolver ──────────────────
# os nomes em que a chave antiga do Python (que jogava fora todo caractere fora do ASCII) e a da tela (que só tirava o
# acento do NFD) discordavam: "Falha ±" era a "Falha" no servidor, e o "Sensor 1º" era outro na tela
NOMES_DIFICEIS = ["Falha de Comunicação", "  FALHA de  comunicacao ", "Sensor 1º", "Falha ±", "Falha", "Ｃａｂｏ rompido",
                  "Ação ß", "İnversor", "Cabo\u00a0rompido", "Ψ sensor", "ﬁo partido", "Cabo ½", "\u0301\u0301"]


def test_a_chave_tira_so_o_acento_e_e_a_mesma_da_tela_no_node():
    from test_performance_etm_casos_gaveta import _no_node
    assert D.chave("Falha ±") != D.chave("Falha") and D.chave("Ψ sensor") == "ψsensor"
    assert D.chave("Ｃａｂｏ  Rompido") == D.chave("cabo rompido") == "caborompido" and D.chave("Sensor 1º") == "sensor1o"
    assert D.chave("\u0301\u0301") == ""
    script = """
    require(process.argv[1]);
    process.stdout.write(JSON.stringify(JSON.parse(process.argv[2]).map(globalThis.EtmCasos.chaveDoDiagnostico)));
    """
    import json
    assert _no_node(script, json.dumps(NOMES_DIFICEIS)) == [D.chave(n) for n in NOMES_DIFICEIS]


def test_o_nome_de_chave_vazia_e_o_sem_nome_nao_viram_diagnostico(mesa):
    with pytest.raises(AC.Recusada, match="letras ou números"):
        _faz(1, "diagnostico", nome="\u0301\u0301", novo=True)
    for nome in ("sem nome", "  SEM  Nome "):
        with pytest.raises(AC.Recusada, match="«sem nome» não serve"):
            _faz(1, "diagnostico", nome=nome, novo=True)
        with pytest.raises(AC.Recusada, match="«sem nome» não serve"):
            _faz(1, "resolver", texto="trocado", nome=nome, novo=True)
    for nome in ("\u0301", "sem nome"):
        with pytest.raises(ValueError):
            D.nova([], nome, QUEM, QUANDO)
    assert _eventos(1) == [] and list(_catalogo()) == [1, 2, 3, 4]


def test_o_diagnostico_de_nome_desconhecido_vem_vazio_para_a_janela(mesa, cliente):
    """O id do caso que não está no catálogo: a etiqueta diz "sem nome", mas o JSON leva o nome vazio, e a janela do
    Resolver não vem preenchida com "sem nome" (o que ofereceria "Adicionar «sem nome»")."""
    _faz(1, "diagnostico", diagnostico_id=3)
    (e,) = _eventos(1)
    livro.gravar_com(lambda antes: [dict(e, id="d9d9d9d9d9d9", diagnostico_id=9)])
    livro.limpar()
    g = _como(cliente, PESSOA_A).get(f"{URL}/caso/{livro.caso_id_da_usina(1)}").get_json()
    assert g["diagnostico"] == {"id": 9, "nome": ""}
    assert {"texto": "Diagnóstico: sem nome", "tom": ""} in g["etiquetas"]
    from test_performance_etm_casos_gaveta import _no_node
    import json
    script = """
    require(process.argv[1]);
    const E = globalThis.EtmCasos, g = JSON.parse(process.argv[2]);
    process.stdout.write(JSON.stringify([E.diagnosticoDaJanela(g), E.diagnosticoDaJanela(Object.assign({}, g,
      {diagnostico: {id: 9, nome: "sem nome"}})), E.diagnosticoDaJanela(Object.assign({}, g,
      {diagnostico: {id: 3, nome: "Sujidade"}})), E.diagnosticoDaJanela(Object.assign({}, g, {diagnostico: null}))]));
    """
    assert _no_node(script, json.dumps(g)) == ["", "", "Sujidade", ""]


def test_sem_diagnostico_o_resolver_diz_o_diagnostico_antes_do_texto(mesa, cliente):
    # a mesma ordem da janela: o diagnóstico é o 1º campo, e a recusa dele vem mesmo sem o texto
    for dados in ({}, {"texto": "   "}, {"texto": "x" * 5000}):
        with pytest.raises(AC.Recusada) as erro:
            _faz(1, "resolver", **dados)
        assert str(erro.value) == DIAG_RESOLVER
    with pytest.raises(AC.Recusada) as erro:
        _faz(1, "resolver", texto="  ", diagnostico_id=3)
    assert str(erro.value) == acoes.SEM_TEXTO_RESOLVER
    r = _como(cliente, PESSOA_A).post(f"{URL}/caso/{livro.caso_id_da_usina(1)}", json={"acao": "resolver"},
                                      headers=SAME)
    assert r.status_code == 400 and r.get_json()["erro"] == DIAG_RESOLVER
    assert _eventos(1) == []
