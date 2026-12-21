"""A aba Usinas do Início e o livro de acessos das usinas (14/12/2026).

Hebert Rabelo sugeriu em 16/11/2026 uma "aba de busca com relação aos ativos"; Levi, 14/12/2026: "Em início quero uma aba
chamada 'Usinas'", "ainda não tá aparecendo as senhas [...] é importante a gente ter isso", "pode até criar um book de
senhas [...] deixe no formato compactado para não ocupar tanto espaço".

O que estes testes seguram: a planilha de senhas é lida pelo cabeçalho (cada aba começa numa coluna), a aba escondida não
entra e nada se perde; o livro vai ao banco com UMA linha por aba, sem senha, usuário, endereço nem nome em claro; a
mesma planilha de novo não grava nada; a planilha pela metade é recusada; a página não traz senha nenhuma; o "Mostrar"
devolve a senha de um acesso só, registra quem viu ANTES (o disco que falha = a senha não sai) e não vale para o
cliente, para outro site nem para a página vencida. Banco falso do test_campo_visao; planilha e valores inventados."""
import io
import json

import openpyxl
import pytest
from test_campo_visao import _aba, banco  # noqa: F401  (fixture)

from nexus.cadastro import acessos_planilha as PL
from nexus.cadastro import acessos_usina as A
from nexus.dados import catalogo, explica
from nexus.inicio import usinas as U

PESSOA = {"email": "fulana@exemplo.test", "nome": "Fulana de Teste", "perfil": ""}
CHEFE = {"email": "chefe@exemplo.test", "nome": "Chefe de Teste", "perfil": ""}
URL = "/?aba=usinas"
SEGREDOS = ("senha-portal-1", "senha-sup-altair", "any-altair", "cmd-altair", "pc-altair", "logger-altair", "any-brodo",
            "any-fantasma", "senha-logger-cor", "any-cor", "senha-geral", "senha-antiga")


def _planilha(sem=()) -> bytes:
    """O molde da planilha do COS, com valores inventados: a aba do cliente 1 começa na coluna B, a do cliente 2 tem a
    coluna IP, a SUP não tem cabeçalho e a Planilha1 é a escondida."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Thopen"
    for linha in (
        (2, [None, "O&M - THOPEN"]),
        (3, [None, "SUPERVISÓRIOS", "PLATAFORMA", "USUÁRIO", "SENHA", "LINK"]),
        (4, [None, "Geral", "Portal Sol", "operacao@exemplo.test", "senha-portal-1", "https://portal.exemplo.test"]),
        (5, [None, "Altair", "Supervisório", "adm", "senha-sup-altair", "-"]),
        (7, [None, "COMANDO REMOTO", "ANYDESK", "ANYDESK(SENHA)", "COMANDO REMOTO", "PC LOCAL(USUÁRIO)",
             "PC LOCAL(SENHA)", "OBS"]),
        (8, [None, "Altair", 111222333.0, "any-altair", "cmd-altair", "usuario.pc", "pc-altair",
             "Logger 10.0.0.5 login admin senha logger-altair"]),
        (9, [None, "Brodowski", "444 555 666", "any-brodo", "Sem comando remoto", "-", "-", "-"]),
        (10, [None, "Usina Fantasma 9", "777888999", "any-fantasma"]),
    ):
        for col, v in enumerate(linha[1], 1):
            ws.cell(row=linha[0], column=col, value=v)
    if "outro" not in sem:
        ws = wb.create_sheet("Outro Cliente")
        for linha in (
            (1, [None, "O&M - OUTRO CLIENTE"]),
            (2, [None, None, "PLATAFORMA", "USUÁRIO", "SENHA", "IP", "OBS"]),
            (3, [None, "Coração 1 e 2", "Logger", "admin", "senha-logger-cor", "10.1.1.1", "trocar em janeiro"]),
            (5, [None, "UFV", "ANYDESK", "ANYDESK(SENHA)", "PC LOCAL(USUÁRIO)", "PC LOCAL(SENHA)"]),
            (6, [None, "Coração 1", 123123123, "any-cor"]),
        ):
            for col, v in enumerate(linha[1], 1):
                ws.cell(row=linha[0], column=col, value=v)
    if "sup" not in sem:
        ws = wb.create_sheet("SUP")
        for n, v in enumerate(("Portal geral", "https://geral.exemplo.test", "usuario.geral", "senha-geral"), 1):
            ws.cell(row=n, column=1, value=v)
    ws = wb.create_sheet("Planilha1")
    ws.sheet_state = "hidden"
    ws.cell(row=1, column=3, value="Acesso a Altair")
    ws.cell(row=1, column=5, value="Senha: senha-antiga")
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


@pytest.fixture
def dados(app, banco, tmp_path, monkeypatch):
    app.config["NEXUS_DADOS"] = str(tmp_path / "dados")
    # o portão confere a cada pedido se a pessoa segue na lista de administradores
    monkeypatch.setattr("nexus.auth._admins", lambda: {CHEFE["email"]})
    # os ativos do Fracttal que o Nexus guarda: 2 trackers e 1 estação na Altair
    _aba(banco, "nexus_equipamentos", "dim_equipamento", [
        {"equipamento_id": 101, "usina_id": 1, "codigo": "THPN-ALT100-TRK01", "familia": "ETKR", "descricao": "Tracker 01"},
        {"equipamento_id": 102, "usina_id": 1, "codigo": "THPN-ALT100-TRK02", "familia": "ETKR", "descricao": "Tracker 02"},
        {"equipamento_id": 103, "usina_id": 1, "codigo": "THPN-ALT100-EST01", "familia": "ESTM", "descricao": "Piranômetro 1"}])
    from nexus.cadastro import estrutura_usina as EU
    for limpa in (A.limpar, U.limpar, EU._CACHE.clear):
        limpa()
    yield tmp_path / "dados"
    for limpa in (A.limpar, U.limpar, EU._CACHE.clear):
        limpa()


def _cliente(app, admin=False, usuario=PESSOA, **sessao):
    c = app.test_client()
    with c.session_transaction() as s:
        s["logado"] = True
        s["admin"] = admin
        if usuario:
            s["usuario"] = dict(usuario)
        s.update(sessao)
    return c


def _base():
    from nexus.campo import visao
    return visao._Base()


def _gravado(app):
    """O livro gravado com a planilha de teste e a cópia da aba lida."""
    res = A.gravar(_planilha(), PESSOA, _base())
    U._C.atualizar(app)
    return res


def _codigo(c) -> str:
    return c.get(URL).get_data(as_text=True).split('data-codigo="', 1)[1].split('"', 1)[0]


def _dados_da_pagina(html: str) -> dict:
    return json.loads(html.split('id="us-dados">', 1)[1].split("</script>", 1)[0])


# ── a planilha ─────────────────────────────────────────────────────────────────────�
def test_a_planilha_e_lida_pelo_cabecalho_e_a_aba_escondida_nao_entra():
    r = PL.ler_arquivo(_planilha())
    assert [(a["aba"], a["titulo"], a["acessos"]) for a in r["abas"]] == [
        ("Thopen", "O&M - THOPEN", 9), ("Outro Cliente", "O&M - OUTRO CLIENTE", 2), ("SUP", "", 1)]
    assert r["fora"] == [{"aba": "Planilha1", "motivo": "aba escondida"}]
    por = {(a["nome"], a["acesso"]): a for a in r["acessos"]}
    assert por[("Geral", "Portal Sol")] == {
        "aba": "Thopen", "linha": 4, "bloco": "portal", "nome": "Geral", "acesso": "Portal Sol",
        "endereco": "https://portal.exemplo.test", "usuario": "operacao@exemplo.test", "senha": "senha-portal-1", "nota": ""}
    # o ID numérico não vira "111222333.0"; o "-" é vazio; a OBS vai inteira à nota, que é segredo como a senha
    assert por[("Altair", "AnyDesk")]["endereco"] == "111222333" and por[("Altair", "AnyDesk")]["senha"] == "any-altair"
    assert por[("Altair", "Supervisório")]["endereco"] == ""
    assert por[("Altair", "Comando remoto")]["senha"] == "cmd-altair"
    assert (por[("Altair", "Computador da usina")]["usuario"], por[("Altair", "Computador da usina")]["senha"]) == (
        "usuario.pc", "pc-altair")
    assert por[("Altair", "Observação")]["nota"].endswith("logger-altair") and not por[("Altair", "Observação")]["senha"]
    # "Sem comando remoto" é a informação, e não a senha; a linha sem PC não inventa o acesso do computador
    assert por[("Brodowski", "Comando remoto")]["endereco"] == "Sem comando remoto"
    assert not por[("Brodowski", "Comando remoto")]["senha"] and ("Brodowski", "Computador da usina") not in por
    # com IP e OBS, o IP é o endereço e a OBS a nota
    assert (por[("Coração 1 e 2", "Logger")]["endereco"], por[("Coração 1 e 2", "Logger")]["nota"]) == (
        "10.1.1.1", "trocar em janeiro")
    # a aba sem cabeçalho: nome, link, usuário e senha
    sup = next(a for a in r["acessos"] if a["aba"] == "SUP")
    assert (sup["bloco"], sup["acesso"], sup["endereco"], sup["usuario"], sup["senha"]) == (
        "solto", "Portal geral", "https://geral.exemplo.test", "usuario.geral", "senha-geral")
    assert "senha-antiga" not in json.dumps(r, ensure_ascii=False)


def test_a_tabelinha_com_cabecalho_proprio_e_o_endereco_do_hiperlink():
    """Dois casos da planilha real (14/12/2026). Na aba Axis, abaixo do bloco por usina, há tabelinhas com o cabeçalho
    delas ("Navegador | IP | USUARIO | SENHA"): eram lidas pelas colunas do bloco de cima (o IP como ID de AnyDesk, o
    usuário como senha) e o cabeçalho virava um acesso. E a coluna de link mostra o nome do portal com o endereço dentro
    do hiperlink (30 células): a tela mostrava "Fusion Solar" onde a pessoa procura o site."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Cliente"
    for n, linha in enumerate((
        [None, None, "PLATAFORMA", "USUÁRIO", "SENHA", "LINK"],
        [None, "Geral", "Portal Lua", "lua@exemplo.test", "senha-lua", "Portal Lua"],
        [None, None, "Portal Mar", "mar@exemplo.test", "senha-mar", "https://mar.exemplo.test"],
        [],
        [None, "UFV", "ANYDESK", "ANYDESK(SENHA)", "COMANDO REMOTO"],
        [None, "Altair", "111 222 333", "any-altair", "cmd-altair"],
        [],
        [None, "Navegador", "IP", None, "SENHA"],
        [None, "Tracker da fazenda", "10.2.2.2", None, "senha-tracker"],
        [None, "Navegador", "IP", "USUARIO", "SENHA"],
        [None, "Logger da fazenda", "10.2.2.3", "root", "senha-logger"],
    ), 1):
        for col, v in enumerate(linha, 1):
            ws.cell(row=n, column=col, value=v)
    ws.cell(row=2, column=6).hyperlink = "https://lua.exemplo.test/login"
    ws.cell(row=3, column=6).hyperlink = "https://mar.exemplo.test/"          # o texto já é o endereço: fica o texto
    ws.cell(row=2, column=4).hyperlink = "mailto:lua@exemplo.test"            # o e-mail que o Excel transforma em link
    b = io.BytesIO()
    wb.save(b)
    r = PL.ler_arquivo(b.getvalue())
    vistos = [(a["bloco"], a["nome"], a["acesso"], a["endereco"], a["usuario"], a["senha"]) for a in r["acessos"]]
    assert vistos == [
        ("portal", "Geral", "Portal Lua", "https://lua.exemplo.test/login", "lua@exemplo.test", "senha-lua"),
        ("portal", "Geral", "Portal Mar", "https://mar.exemplo.test", "mar@exemplo.test", "senha-mar"),
        ("usina", "Altair", "AnyDesk", "111 222 333", "", "any-altair"),
        ("usina", "Altair", "Comando remoto", "", "", "cmd-altair"),
        ("portal", "Tracker da fazenda", "Navegador", "10.2.2.2", "", "senha-tracker"),
        ("portal", "Logger da fazenda", "Navegador", "10.2.2.3", "root", "senha-logger")]
    # na tela, o endereço que é um site vira link (só http ou https) e mostra o servidor
    from pathlib import Path
    js = (Path(__file__).resolve().parents[1] / "nexus" / "static" / "inicio-usinas.js").read_text(encoding="utf-8")
    assert "/^https?:" in js and 'rel="noopener noreferrer"' in js and "endereco(a.e)" in js


def test_arquivo_que_nao_e_planilha_ou_sem_acesso_e_recusado():
    with pytest.raises(PL.Recusada, match="Não consegui abrir"):
        PL.ler_arquivo(b"isto nao e um xlsx")
    wb = openpyxl.Workbook()
    wb.active.cell(row=1, column=1, value="só um texto")
    b = io.BytesIO()
    wb.save(b)
    with pytest.raises(PL.Recusada, match="nenhum acesso"):
        PL.ler_arquivo(b.getvalue())


def test_o_nome_com_lista_liga_a_cada_usina():
    assert A._partes("Guatambu 1,2,3 e 4") == ["Guatambu 1", "Guatambu 2", "Guatambu 3", "Guatambu 4"]
    assert A._partes("Sol Maior GD I a V") == [f"Sol Maior GD {n}" for n in range(1, 6)]
    assert A._partes("Cedro 1/2") == ["Cedro 1", "Cedro 2"] and A._partes("Marabá 100") == []
    # a mesma base com e sem "de/do", com a lista escrita de dois jeitos
    assert A._chave("Córrego do Sapucaia 1 e 2") == ("corrego sapucaia", frozenset({1, 2}))
    assert A._chave("Guatambu 1 a 4")[1] == A._chave("Guatambu 1,2,3 e 4")[1] == frozenset({1, 2, 3, 4})
    assert A._chave("Macaíba - CFTV") == ("macaiba", frozenset())


# ── o livro ────────────────────────────────────────────────────────────────────────�
def test_o_livro_vai_com_uma_linha_por_aba_e_nada_em_claro(app, banco, dados):
    res = _gravado(app)
    assert (res["total"], res["com_senha"], res["gravadas"]) == (12, 10, 3)
    linhas = banco.linhas(A.LIVRO, A.ABA)
    assert len(linhas) == 3 and [tuple(l) for l in linhas] == [A.CAB] * 3
    por = {l["pacote_id"]: l for l in linhas}
    assert por[A.pacote_id("Thopen")]["cliente_id"] == 1 and por[A.pacote_id("Outro Cliente")]["cliente_id"] == 2
    assert por[A.pacote_id("SUP")]["cliente_id"] is None
    assert (por[A.pacote_id("Thopen")]["acessos"], por[A.pacote_id("Thopen")]["com_senha"]) == (9, 7)
    bruto = json.dumps(linhas, ensure_ascii=False, default=str)
    for texto in SEGREDOS + ("usuario.pc", "exemplo.test", "Altair", "Thopen", "Portal Sol", "10.0.0.5", "111222333",
                             "fulana"):
        assert texto not in bruto, texto
    assert all(l["conteudo_cifrado"].startswith("cf1:") and l["pessoa_hmac"] for l in linhas)
    # o que entrou volta inteiro, e comprimido (o formato z1) dentro da cifra
    with app.app_context():
        from nexus.cadastro.cifra import Cofre
        cofre = Cofre(app.config["NEXUS_CHAVE_CADASTRO"])
        linha = por[A.pacote_id("Thopen")]
        assert cofre.decifrar(linha["conteudo_cifrado"], f"banco/acessos_usina/{linha['pacote_id']}").startswith(A.FORMATO)
        d = A.desempacotar(cofre, linha)
    assert (d["aba"], d["titulo"], len(d["itens"])) == ("Thopen", "O&M - THOPEN", 9)
    assert d["itens"][0] == {"bloco": "portal", "nome": "Geral", "acesso": "Portal Sol",
                             "endereco": "https://portal.exemplo.test", "usuario": "operacao@exemplo.test",
                             "senha": "senha-portal-1", "nota": ""}


def test_a_mesma_planilha_de_novo_nao_grava_nada(app, banco, dados):
    _gravado(app)
    antes, syncs = banco.linhas(A.LIVRO, A.ABA), banco.syncs
    res = A.gravar(_planilha(), dict(PESSOA, email="outra@exemplo.test"), _base())
    assert res["gravadas"] == 0 and res["mudam"] == 0 and banco.syncs == syncs
    assert banco.linhas(A.LIVRO, A.ABA) == antes
    assert [a["situacao"] for a in A.conferir(_planilha(), _base())["abas"]] == ["igual"] * 3
    # a aba que sai da planilha sai do livro, e as que não mudaram seguem com a linha de antes (cifra estável)
    res = A.gravar(_planilha(sem=("sup",)), PESSOA, _base())
    assert (res["somem"], res["mudam"], res["gravadas"]) == (1, 0, 1)
    assert banco.linhas(A.LIVRO, A.ABA) == [l for l in antes if l["pacote_id"] != A.pacote_id("SUP")]


def test_a_planilha_pela_metade_e_recusada_e_o_livro_fica(app, banco, dados):
    _gravado(app)
    antes = banco.linhas(A.LIVRO, A.ABA)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Thopen"
    for col, v in enumerate([None, "UFV", "ANYDESK", "ANYDESK(SENHA)"], 1):
        ws.cell(row=1, column=col, value=v)
    for col, v in enumerate([None, "Altair", "999", "outra"], 1):
        ws.cell(row=2, column=col, value=v)
    b = io.BytesIO()
    wb.save(b)
    with pytest.raises(A.Recusada, match="1 acessos e o livro tem 12"):
        A.gravar(b.getvalue(), PESSOA, _base())
    assert banco.linhas(A.LIVRO, A.ABA) == antes


def test_a_senha_de_administrador_nao_grava_e_sem_a_chave_o_livro_nao_abre(app, banco, dados):
    with pytest.raises(A.Recusada, match="senha de administrador não diz quem"):
        A.gravar(_planilha(), {}, _base())
    assert banco.linhas(A.LIVRO, A.ABA) == []
    _gravado(app)
    app.config["NEXUS_CHAVE_CADASTRO"] = ""
    A.limpar()
    assert A.indice(_base()) == {"ok": False, "motivo": pytest.approx} or not A.indice(_base())["ok"]


def test_cada_acesso_vai_ao_lugar_dele_e_o_indice_nao_tem_segredo(app, banco, dados):
    _gravado(app)
    i = A.indice(_base())
    assert i["ok"] and (i["total"], i["com_senha"], i["pacotes"]) == (12, 10, 3) and not i["vazio"]
    # Altair: o supervisório (bloco de portais, mas o rótulo é a usina) e as 4 linhas do bloco por usina
    assert [a["s"] for a in i["por_usina"][1]] == ["Supervisório", "AnyDesk", "Comando remoto", "Computador da usina",
                                                   "Observação"]
    # "Brodowski" liga à Brodowski 1 (a única do cliente com essa base); "Coração 1 e 2" e "Coração 1", à Coração 1
    assert [a["s"] for a in i["por_usina"][2]] == ["AnyDesk", "Comando remoto"]
    assert [a["s"] for a in i["por_usina"][3]] == ["Logger", "AnyDesk"]
    # o portal sem usina vale para o cliente da aba; o que não liga e a aba sem cliente ficam à vista, soltos
    assert [(a["s"], a["o"]) for a in i["por_cliente"]["Thopen"]] == [("Portal Sol", "Geral")]
    assert sorted((a["a"], a["o"], a["s"]) for a in i["soltos"]) == [("SUP", "", "Portal geral"),
                                                                     ("Thopen", "Usina Fantasma 9", "AnyDesk")]
    bruto = json.dumps(i, ensure_ascii=False)
    for s in SEGREDOS:
        assert s not in bruto, s
    obs = next(a for a in i["por_usina"][1] if a["s"] == "Observação")
    assert obs["p"] is True and obs["e"] == "" and obs["u"] == ""      # a nota existe, mas só o "Mostrar" a traz
    sem = next(a for a in i["por_usina"][2] if a["s"] == "Comando remoto")
    assert sem["p"] is False and sem["e"] == "Sem comando remoto"


def test_o_portal_do_cliente_sem_usina_mobilizada_fica_solto_e_nao_some(app, banco, dados):
    """Prova de 14/12/2026 com a planilha real: a Sal Energia tem 5 portais e nenhuma usina mobilizada; como o acesso do
    cliente só aparece na ficha das usinas dele, os 5 não apareciam em lugar nenhum."""
    b = _base()
    b.nome_cliente[77] = "Cliente Sem Usina"
    item = {"bloco": "portal", "nome": "Geral", "acesso": "Portal", "endereco": "", "usuario": "", "senha": "x", "nota": ""}
    d = A._distribuir([{"pacote_id": "abc", "cliente_id": 77, "aba": "Sem Usina", "titulo": "", "itens": [item]},
                       {"pacote_id": "def", "cliente_id": 1, "aba": "Thopen", "titulo": "", "itens": [item]}], b)
    assert [(x["a"], x["s"]) for x in d["soltos"]] == [("Sem Usina", "Portal")]
    assert list(d["por_cliente"]) == ["Thopen"] and d["por_usina"] == {}


def test_o_mostrar_devolve_um_acesso_so_e_recusa_o_livro_que_mudou(app, banco, dados):
    _gravado(app)
    i = A.indice(_base())
    any_altair = next(a for a in i["por_usina"][1] if a["s"] == "AnyDesk")
    r = A.revelar(any_altair["r"])
    assert (r["senha"], r["nota"], r["acesso"], r["nome"], r["cliente_id"]) == ("any-altair", "", "AnyDesk", "Altair", 1)
    obs = next(a for a in i["por_usina"][1] if a["s"] == "Observação")
    assert A.revelar(obs["r"])["nota"].endswith("logger-altair")
    pid, n, marca = any_altair["r"].split(".")
    for ruim in ("", "x", f"{pid}.{n}.00000000", f"{pid}.999.{marca}", f"000000000000.{n}.{marca}",
                 f"{pid}.{int(n) + 1}.{marca}"):
        with pytest.raises(A.Recusada):
            A.revelar(ruim)


# ── a página ───────────────────────────────────────────────────────────────────────
def test_a_aba_aparece_nas_abas_do_inicio_e_a_pagina_nao_traz_senha(app, banco, dados):
    _gravado(app)
    c = _cliente(app)
    for url in ("/", "/?aba=atualizacoes", "/?aba=sugestoes", URL):
        nav = c.get(url).get_data(as_text=True).split('class="gc-subabas"', 1)[1].split("</nav>", 1)[0]
        assert nav.index("Visão geral") < nav.index(">Usinas<") < nav.index("Atualizações") < nav.index(">Sugestões"), url
    html = c.get(URL).get_data(as_text=True)
    assert 'aria-current="page">Usinas</a>' in html and "inicio-usinas.js" in html and "filtros-os.js" in html
    for s in SEGREDOS:
        assert s not in html, s
    d = _dados_da_pagina(html)
    por = {u["n"]: u for u in d["usinas"]}
    assert list(por) == ["Altair", "Brodowski 1", "Coração 1"]          # só as mobilizadas
    alt = por["Altair"]
    assert (alt["c"], alt["cl"], alt["ci"], alt["uf"], alt["eq"]) == ("THPN-ALT100", "Thopen", "Altair", "SP", "SP Norte 01")
    assert (alt["trf"], alt["tr"], alt["est"]) == (2, 2, ["Piranômetro"])   # os trackers e a estação do Fracttal
    assert [a["s"] for a in alt["ac"]][:2] == ["Supervisório", "AnyDesk"] and all("senha" not in a for a in alt["ac"])
    assert list(d["do_cliente"]) == ["Thopen"] and len(d["soltos"]) == 2
    # os cards e o filtro por cliente, na ordem de quem tem mais usina
    assert 'data-cli="Thopen" aria-pressed="false">Thopen <b>2</b>' in html
    assert '<option value="Outro Cliente">Outro Cliente (1)</option>' in html
    # quem não é administrador não vê o envio nem quem viu senhas; vê os acessos sem usina ligada
    assert 'name="arquivo"' not in html and "Quem viu senhas" not in html and "Acessos sem usina ligada" in html


def test_filtra_por_supervisor_de_campo_gestor_de_contrato_e_equipe(app, banco, dados):
    """17/12/2026, Levi: "tem que ter como filtrar por supervisor de campo, gestor de contrato ou equipe". Cada filtro traz
    os nomes da coluna dele com a conta de usinas, digitável (o padrão do Nexus); a usina sem o nome cai em "Sem ..."."""
    import collections
    import html as H
    _gravado(app)
    html = _cliente(app).get(URL).get_data(as_text=True)
    d = _dados_da_pagina(html)
    for campo, rotulo, sem in (("r", "Supervisor de campo", "Sem supervisor"), ("g", "Gestor de contrato", "Sem gestor"),
                               ("eq", "Equipe", "Sem equipe")):
        sel = html.split(f'id="us-p-{campo}"', 1)[1].split("</select>", 1)[0]
        assert f'>{rotulo}</span>' in html and f'data-us-pessoa="{campo}" data-sem="{sem}" multiple' in sel
        esperado = collections.Counter(("" if (u[campo] or "").lower().startswith("sem ") else u[campo]) or sem
                                       for u in d["usinas"])
        opcoes = [(H.unescape(v), int(n)) for v, n in __import__("re").findall(r'<option value="[^"]*">(.*?) \((\d+)\)</option>', sel)]
        assert dict(opcoes) == dict(esperado), campo
        assert all(nome != sem for nome, _n in opcoes[:-1])                # o "Sem ..." só no fim


def test_sem_a_copia_a_pagina_diz_que_esta_lendo_e_nao_espera(app, banco, dados):
    html = _cliente(app).get(URL).get_data(as_text=True)
    assert "Lendo as usinas" in html and "us-dados" not in html and "location.reload" in html


def test_o_cliente_e_o_modo_cliente_nao_veem_a_aba(app, banco, dados):
    _gravado(app)
    conta = _cliente(app, usuario=None, via="cliente", cliente_id=1)
    r = conta.get(URL)
    assert r.status_code in (302, 303, 403) and "us-dados" not in r.get_data(as_text=True)
    r = conta.post(URL + "&acao=mostrar", data={"ref": "x"})          # o portão barra antes da aba
    assert r.status_code in (302, 303, 403) and not (r.get_json(silent=True) or {}).get("ok")
    for usuario in (None, CHEFE):                     # o administrador (pela senha ou pelo login) no Modo cliente
        modo = _cliente(app, admin=True, usuario=usuario, modo_cliente={"id": 1, "nome": "Thopen"})
        r = modo.get(URL)
        assert r.status_code in (302, 303, 403) and "us-dados" not in r.get_data(as_text=True)
        r = modo.post(URL + "&acao=mostrar", data={"ref": "x"})
        assert r.status_code in (302, 303, 403) and not (r.get_json(silent=True) or {}).get("ok")


def test_o_mostrar_registra_quem_viu_antes_e_a_linha_vai_cifrada_ao_banco(app, banco, dados):
    _gravado(app)
    c = _cliente(app)
    codigo = _codigo(c)
    ref = next(a["r"] for a in _dados_da_pagina(c.get(URL).get_data(as_text=True))["usinas"][0]["ac"] if a["s"] == "AnyDesk")
    # outro site, página vencida e pedido torto não levam senha nem deixam linha
    assert c.post(URL + "&acao=mostrar", data={"codigo": codigo, "ref": ref},
                  headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert c.post(URL + "&acao=mostrar", data={"codigo": "errado", "ref": ref}).status_code == 400
    assert c.post(URL + "&acao=mostrar", data={"codigo": codigo, "ref": "torto"}).status_code == 409
    assert c.post(URL + "&acao=outra", data={"codigo": codigo}).status_code == 405
    with app.app_context():
        assert A._fila(app).pendentes() == []
    r = c.post(URL + "&acao=mostrar", data={"codigo": codigo, "ref": ref, "usina": "1"})
    assert r.status_code == 200 and r.get_json() == {"ok": True, "senha": "any-altair", "nota": "",
                                                     "itens": [{"ref": ref, "senha": "any-altair", "nota": ""}]}
    assert "no-store" in r.headers["Cache-Control"]
    with app.app_context():
        fila = A._fila(app).pendentes()
        assert len(fila) == 1 and banco.linhas(A.LIVRO_VISTAS, A.ABA_VISTAS) == []
        # o jornal no disco não tem nada em claro
        texto = (dados / "acessos" / "fila_senhas_vistas.jsonl").read_text(encoding="utf-8")
        assert texto.startswith("cf1:") and "fulana" not in texto and "AnyDesk" not in texto
        assert A.descarregar(app) == 1 and A._fila(app).pendentes() == [] and A.descarregar(app) == 0
    linhas = banco.linhas(A.LIVRO_VISTAS, A.ABA_VISTAS)
    assert len(linhas) == 1 and tuple(linhas[0]) == A.CAB_VISTAS
    x = linhas[0]
    assert (x["usina_id"], x["cliente_id"], x["pacote_id"]) == (1, 1, A.pacote_id("Thopen")) and x["pessoa_hmac"]
    assert str(x["data_id"]).startswith("20") and x["instante"].endswith("Z")
    bruto = json.dumps(linhas, ensure_ascii=False, default=str)
    for texto in ("fulana", "Fulana", "AnyDesk", "Altair", "any-altair"):
        assert texto not in bruto, texto
    # o administrador vê quem viu; a pessoa comum, não
    adm = _cliente(app, admin=True, usuario=CHEFE).get(URL).get_data(as_text=True)
    assert "Quem viu senhas <b>1</b>" in adm and "Fulana de Teste" in adm and "<td>Altair</td><td>AnyDesk</td>" in adm
    assert "Quem viu senhas" not in c.get(URL).get_data(as_text=True)


def test_sem_o_registro_no_disco_a_senha_nao_sai(app, banco, dados, monkeypatch):
    _gravado(app)
    c = _cliente(app)
    codigo = _codigo(c)
    ref = _dados_da_pagina(c.get(URL).get_data(as_text=True))["usinas"][0]["ac"][0]["r"]
    with app.app_context():
        fila = A._fila(app)

    def cheio(linhas):
        raise OSError("disco cheio")
    monkeypatch.setattr(fila, "acrescentar", cheio)
    r = c.post(URL + "&acao=mostrar", data={"codigo": codigo, "ref": ref, "usina": "1"})
    assert r.status_code == 503 and "senha" not in (r.get_json() or {}) and "sem ele a senha não" in r.get_json()["erro"]


def test_o_banco_fora_devolve_as_linhas_a_fila(app, banco, dados, monkeypatch):
    _gravado(app)
    with app.app_context():
        A.registrar_vista(app, PESSOA, 1, {"acesso": "AnyDesk", "nome": "Altair", "cliente_id": 1, "pacote_id": "p"})

        def fora(*a, **k):
            raise ConnectionError("o banco não respondeu")
        monkeypatch.setattr(A.livros, "publicar", fora)
        with pytest.raises(ConnectionError):
            A.descarregar(app)
        assert len(A._fila(app).pendentes()) == 1 and len(A._fila(app).retirar()) == 1     # voltou à fila
    assert A.agendar(app) is False                                                        # nunca nos testes


def test_so_o_administrador_envia_e_o_conferir_nao_grava(app, banco, dados):
    U._C.atualizar(app)
    comum = _cliente(app)
    arq = lambda: {"codigo": None, "arquivo": (io.BytesIO(_planilha()), "Senhas.xlsx")}     # noqa: E731
    assert comum.post(URL + "&acao=gravar", data=dict(arq(), codigo=_codigo(comum)),
                      content_type="multipart/form-data").status_code == 403
    # a senha de administrador confere, mas não grava: ela não diz quem é a pessoa
    senha = _cliente(app, admin=True, usuario=None)
    html = senha.post(URL + "&acao=gravar", data=dict(arq(), codigo=_codigo(senha)),
                      content_type="multipart/form-data").get_data(as_text=True)
    assert "a senha de administrador não diz quem" in html and banco.linhas(A.LIVRO, A.ABA) == []
    adm = _cliente(app, admin=True, usuario=CHEFE)
    codigo = _codigo(adm)
    html = adm.post(URL + "&acao=conferir", data=dict(arq(), codigo=codigo),
                    content_type="multipart/form-data").get_data(as_text=True)
    assert "Nada foi gravado ainda" in html and "<b>12</b> acessos em 3 abas (10 com senha)" in html
    assert "3 usinas com acesso próprio" in html and "Thopen · Usina Fantasma 9" in html
    assert "Planilha1 (aba escondida)" in html and '<details class="us-dobra" id="us-livro" open>' in html
    assert banco.linhas(A.LIVRO, A.ABA) == []
    for s in SEGREDOS:
        assert s not in html, s
    # formulário vencido, outro site e arquivo errado: nada gravado, e a tela diz
    html = adm.post(URL + "&acao=gravar", data=dict(arq(), codigo="errado"),
                    content_type="multipart/form-data").get_data(as_text=True)
    assert "O formulário venceu" in html and banco.linhas(A.LIVRO, A.ABA) == []
    assert adm.post(URL + "&acao=gravar", data=dict(arq(), codigo=codigo), content_type="multipart/form-data",
                    headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    html = adm.post(URL + "&acao=gravar", data={"codigo": codigo, "arquivo": (io.BytesIO(b"nada"), "x.xlsx")},
                    content_type="multipart/form-data").get_data(as_text=True)
    assert "Não consegui abrir a planilha" in html and banco.linhas(A.LIVRO, A.ABA) == []
    # o Gravar grava e a página já sai com os acessos (só o livro é relido)
    html = adm.post(URL + "&acao=gravar", data=dict(arq(), codigo=codigo),
                    content_type="multipart/form-data").get_data(as_text=True)
    assert "Gravado: 3 abas mudaram" in html and len(banco.linhas(A.LIVRO, A.ABA)) == 3
    assert "Livro de acessos <b>12</b>" in html and len(_dados_da_pagina(html)["usinas"][0]["ac"]) == 5
    html = adm.post(URL + "&acao=gravar", data=dict(arq(), codigo=codigo),
                    content_type="multipart/form-data").get_data(as_text=True)
    assert "Nada mudou: o livro já estava igual" in html


# ── o catálogo e a tela ────────────────────────────────────────────────────────────�
def test_os_dois_livros_estao_no_catalogo_antes_da_1a_gravacao():
    l = catalogo.LIVRO_POR_NOME[A.LIVRO]
    assert l.abas == (A.ABA,) and not l.no_banco and l.so_cresce == ()       # a aba que sai da planilha sai do livro
    v = catalogo.LIVRO_POR_NOME[A.LIVRO_VISTAS]
    assert v.abas == (A.ABA_VISTAS,) and v.so_cresce == (A.ABA_VISTAS,) and not v.no_banco
    f = catalogo.POR_ID["senha_vista"]
    assert f.livro == f"{A.LIVRO_VISTAS} · {A.ABA_VISTAS}" and f.chave == ("id",) == A.CAB_VISTAS[:1]
    assert "senha_vista" in explica.RESUMO and "senha_vista" in explica.PARA_QUE


def test_a_tela_segue_o_que_o_levi_aprovou():
    from pathlib import Path
    raiz = Path(__file__).resolve().parents[1] / "nexus"
    html = (raiz / "templates" / "inicio_usinas.html").read_text(encoding="utf-8")
    js = (raiz / "static" / "inicio-usinas.js").read_text(encoding="utf-8")
    css = (raiz / "static" / "inicio-usinas.css").read_text(encoding="utf-8")
    # o recado ao lado do título, e nenhum parágrafo em cima do filtro (Levi: "aqui menos é mais")
    assert 'class="us-topo"><h1 class="titulo-pagina">Início</h1>' in html and 'class="lead"' not in html
    assert html.index("us-recado") < html.index("_inicio_abas.html") < html.index("us-clientes") < html.index("us-filtros")
    # o filtro padrão do Nexus, digitável, com o Cliente, a Usina e (17/12/2026) quem cuida: supervisor de campo, gestor
    # de contrato e equipe, num laço só do template
    assert 'data-fo="local"' in html and html.count("multiple data-todos=") == 3 and "data-us-pessoa" in js
    # as colunas, na ordem aprovada, todas no centro e com a fonte de 9 px
    colunas = ["Usina", "Fracttal", "Cliente", "MWp", "Inversores", "Equipe", "Técnicos", "Supervisor de campo",
               "Gestor de contrato"]
    cab = html.split("<thead>", 1)[1].split("</thead>", 1)[0]
    assert [cab.index(f">{c}<") for c in colunas] == sorted(cab.index(f">{c}<") for c in colunas)
    assert ".us-t{width:100%;border-collapse:collapse;font-size:9px}" in css and "text-align:center" in css
    # na ficha, quem cuida, equipamentos e projetos em cima dos acessos e senhas
    f = js.split("return '<div class=\"us-f\">'", 1)[1]
    assert f.index("Quem cuida") < f.index("Equipamentos") < f.index("Projetos e documentos") < f.index("blocoDeAcessos(")
    # a senha nunca vem na página: o bloco Acessos e senhas abre fechado e, aberto, o script as pede (21/12/2026: antes,
    # um "Mostrar" por senha, com o "Ocultar"); o novo desenho da tabela as tira da tela
    assert "data-mostrar" in html and "fetch(raiz.getAttribute('data-mostrar')" in js and "function revelar(caixa, usina)" in js
    assert "<details class=\"us-sec us-bloco us-bloco--ac\"" in js and "Mostrar</button>" not in js
