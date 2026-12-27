"""Modo cliente, 22/12/2026 (os nove pedidos do Levi): as Ocorrências no formato do COS, o mapa das usinas, todas as
usinas numa tabela só no Comando, o histórico do chamado do mais antigo ao mais novo e aberto no clique da linha, o número
da OS que abre o card, a barra lateral da ronda com as fotos, o Excel e o PDF do almoxarifado e dos extintores, as luvas
dentro das Rondas (a tela EPI e EPC sai do menu dele) e o menu lateral minimalista.

Banco falso do test_campo_visao (Thopen = cliente 1: Altair e Brodowski 1; Outro Cliente = 2: Coração 1). Nomes, números
e respostas de mentira: o repositório é público."""
import io
import json
import re

import pytest
from test_campo_responsaveis import manut, tela  # noqa: F401  (fixtures)
from test_campo_visao import _dia, banco  # noqa: F401
from test_campo_visao_cliente_0511 import cliente_tela  # noqa: F401
from test_clientes_chamados_os_16_12 import quadro  # noqa: F401
from test_cos_normalizacoes import AGORA, _n, _resp, _servir, ligada  # noqa: F401
from test_hseq_epi import luvas  # noqa: F401
from test_hseq_extintores import com_cadastro, com_livro  # noqa: F401
from test_pcm_almoxarifado import almox  # noqa: F401

from nexus.campo import mapa_responsaveis as MR
from nexus.campo import versao_cliente as VCL

TODAS = ["campo/cliente", "campo/chamados", "campo/rondas", "cos/normalizacoes", "pcm/quadro", "pcm/pecas",
         "hseq/extintores"]


@pytest.fixture
def entrar(app, tmp_path, logado):
    """`entrar(telas)`: o administrador no Modo cliente da Thopen, com `telas` marcadas para o setor Clientes."""
    from nexus.auth import setor_telas as ST
    from nexus.cadastro import setor_ids as SID
    app.config["NEXUS_DADOS"] = str(tmp_path / "dados")

    def _entrar(telas=TODAS):
        ST.limpar()
        with app.test_request_context():
            ST.gravar(SID.CLIENTES, telas, ST.telas_do_cliente_possiveis(), app.config, "http://pg.falso",
                      app.extensions["nexus_dados_sessao"], "admin@exemplo.test")
        ST.limpar()
        with logado.session_transaction() as s:
            s["modo_cliente"] = {"id": 1, "nome": "Thopen"}
        return logado
    yield _entrar
    ST.limpar()


def _html(c, url, status=200):
    r = c.get(url)
    assert r.status_code == status, (url, r.status_code)
    return r.get_data(as_text=True)


def _menu(html):
    return html.split('<nav class="menu"', 1)[1].split("</nav>", 1)[0]


# ── o menu ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_menu_do_cliente_traz_as_ocorrencias_depois_do_comando_e_nao_tem_epi(cliente_tela, entrar):  # noqa: F811
    menu = _menu(_html(entrar(), "/t/campo/cliente"))
    assert '<div class="cli-itens">' in menu
    itens = re.findall(r'cli-menu-item" href="([^"]+)".*?<span>([^<]+)</span>', menu, re.S)
    # o Início dele, com o mapa, é o primeiro desde 23/12/2026
    assert [n for _u, n in itens] == ["Início", "Minhas usinas", "Ocorrências", "Chamados", "Rondas", "Quadro da semana",
                                      "Almoxarifado", "Extintores"]
    assert itens[2][0] == "/t/cos/normalizacoes" and "ph-warning-diamond" in menu


def test_as_ocorrencias_abrem_com_o_comando_ate_alguem_decidir():
    from nexus.auth import setor_telas as ST
    from nexus.cadastro import setor_ids as SID
    d = [{"setor_id": SID.CLIENTES, "tela": "campo/cliente", "liberada": True, "decidida_em": "2026-11-09T10:00:00"}]
    assert ST.vigentes(d)[SID.CLIENTES] == {"campo/cliente", "campo/chamados", "cos/normalizacoes"}
    d.append({"setor_id": SID.CLIENTES, "tela": "cos/normalizacoes", "liberada": False, "decidida_em": "2026-12-22T10:00:00"})
    assert "cos/normalizacoes" not in ST.vigentes(d)[SID.CLIENTES]


# ── o Comando: todas as usinas de uma vez; o mapa (no Início do cliente desde 23/12/2026) ─────────────────────────────────────────────────────────────────
def test_o_comando_mostra_todas_as_usinas_numa_tabela_so(cliente_tela, entrar):  # noqa: F811
    html = _html(entrar(), "/t/campo/cliente")
    sec = html.split('aria-labelledby="vc-usinas"', 1)[1].split("</section>", 1)[0]
    assert sec.count("<table") == 1 and re.findall(r'data-vc="(\d+)"', sec) == ["1", "2"]
    assert "<details" not in sec and "sem pendência" not in sec


def test_o_mapa_das_usinas_leva_a_posicao_no_desenho_e_nunca_a_coordenada(cliente_tela, entrar, monkeypatch):  # noqa: F811
    monkeypatch.setattr(MR, "coordenadas", lambda: ({"1": (-20.4321, -49.8765, "SP"), "3": (-26.1, -52.3, "SC")}, ""))
    r = entrar().get("/t/campo/cliente/inicio")
    html, d = r.get_data(as_text=True), r.get_json()
    pts = d["pontos"]
    assert [p["id"] for p in pts] == [1]                                  # só as dele, e só com posição
    p = pts[0]
    assert p["n"] == "Altair" and p["uf"] == "SP" and p["tom"] == "critico" and p["st"] == "Parada"
    assert set(p) == {"id", "n", "uf", "x", "y", "g", "tom", "st", "det"}
    assert "20.4321" not in html and "49.8765" not in html
    assert d["fora"] == ["Brodowski 1"] and "Coração" not in html


def test_a_usina_com_a_coordenada_de_outro_estado_nao_vai_ao_mapa(cliente_tela, entrar, monkeypatch):  # noqa: F811
    """Medido em 22/12/2026: 1 das 175 usinas com posição, do Rio de Janeiro, tem no cadastro uma coordenada do Ceará, e o
    mapa a desenhava a 2 mil km de onde ela está."""
    monkeypatch.setattr(MR, "coordenadas", lambda: ({"1": (-20.4321, -49.8765, "SP"), "2": (-4.9, -39.1, "SP")}, ""))
    d = entrar().get("/t/campo/cliente/inicio").get_json()
    assert [p["id"] for p in d["pontos"]] == [1] and d["fora"] == ["Brodowski 1"]
    # na divisa a folga do contorno simplificado vale: o ponto que cai em MG a 12 km de SP fica
    monkeypatch.setattr(MR, "coordenadas", lambda: ({"1": (-20.4321, -49.8765, "SP"), "2": (-20.3, -47.15, "SP")}, ""))
    d = entrar().get("/t/campo/cliente/inicio").get_json()
    assert len(d["pontos"]) == 2 and d["fora"] == []


def test_a_leitura_que_falhou_nao_diz_que_o_cliente_nao_tem_usina(cliente_tela, entrar, monkeypatch):  # noqa: F811
    from nexus.campo import responsaveis as R
    from types import SimpleNamespace
    monkeypatch.setattr(R, "visao_responsaveis", lambda *a, **k: SimpleNamespace(dados=None, erro="Não consegui ler o banco (ReadTimeout)"))
    html = _html(entrar(), "/t/campo/cliente")
    assert "Parte das informações não carregou agora" in html
    assert "Ainda não há usina ligada" not in html and "ReadTimeout" not in html


def test_sem_posicao_nenhuma_o_inicio_abre_com_os_nomes(cliente_tela, entrar, monkeypatch):  # noqa: F811
    monkeypatch.setattr(MR, "coordenadas", lambda: ({}, "sem o armazém"))
    r = entrar().get("/t/campo/cliente/inicio")
    d = r.get_json()
    assert d["pontos"] == [] and d["fora"] == ["Altair", "Brodowski 1"] and sum(g["n"] for g in d["grupos"]) == 2
    assert "armaz" not in r.get_data(as_text=True)


# ── os Chamados ─────────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_historico_do_chamado_vai_do_mais_antigo_ao_mais_novo(cliente_tela, entrar, quadro):  # noqa: F811
    html = _html(entrar(), "/t/campo/chamados")
    hist = html.split('id="cli-ch-9101"', 1)[1].split("</tr>", 1)[0]
    assert hist.index("Abertura do chamado.") < hist.index("O fabricante confirmou o envio da placa.")


def test_o_numero_da_os_do_chamado_abre_o_card(cliente_tela, entrar, quadro):  # noqa: F811
    html = _html(entrar(), "/t/campo/chamados")
    linha = html.split('data-ch="9101"', 1)[1].split("</tr>", 1)[0]
    assert 'href="/t/campo/cliente/os/9101?volta=/t/campo/chamados"' in linha and ">OS 9101</a>" in linha
    # a linha inteira abre os comentários; o botão da seta fica para o teclado, com o nome do chamado
    assert 'aria-controls="cli-ch-9101"' in linha and 'aria-label="Comentários do chamado 9101"' in linha


# ── as Rondas: a barra lateral com as fotos, e as luvas ─────────────────────────────────────────────────────────────
def _fotos(monkeypatch):
    from nexus.campo import nota_fracttal, ronda_fotos
    anexos = [{"description": "Ronda 2026-10-06 — Thopen - Altair 1 - SP · qualidade 71%", "value": "https://s3/a.jpg?x=1"},
              {"description": "Sujidade dos módulos — 4", "value": "https://s3/b.jpg?x=1"},
              {"description": "As luvas isolantes estão disponíveis? — Não", "value": "https://s3/c.jpg?x=1"}]
    monkeypatch.setattr(nota_fracttal, "anexos_da_os", lambda os_, ler=None: anexos)
    monkeypatch.setattr(ronda_fotos, "_baixar", lambda url: b"IMG:" + url.encode())
    ronda_fotos.limpar()
    return ronda_fotos


def _detalhe(html, uid):
    return re.search(rf'data-detalhe="(/t/campo/cliente/ronda/{uid}/[0-9a-f]+)"', html).group(1)


def test_as_rondas_trazem_as_luvas_com_sim_ou_nao(cliente_tela, luvas, entrar):  # noqa: F811
    html = _html(entrar(), "/t/campo/rondas")
    assert "<th>Luvas isolantes</th>" in html
    alt = html.split(">Altair<", 1)[1].split("</tr>", 1)[0]
    bwk = html.split(">Brodowski 1<", 1)[1].split("</tr>", 1)[0]
    assert '<span class="cn-pill cn-critico">Não</span>' in alt and '<span class="cn-pill cn-ok">Sim</span>' in bwk


def test_a_ronda_abre_a_barra_lateral_com_as_informacoes_e_as_fotos(cliente_tela, luvas, entrar, monkeypatch):  # noqa: F811
    RF = _fotos(monkeypatch)
    try:
        c = entrar()
        html = _html(c, "/t/campo/rondas")
        assert 'id="rd-gaveta"' in html and "cli-ronda-hist" not in html and "window.NexusOsCard =" not in html
        url = _detalhe(html, 1)
        det = _html(c, url)
        assert 'id="rg-titulo">Altair</h2>' in det and "Luvas isolantes" in det
        assert 'href="/t/campo/cliente/os/500?volta=/t/campo/rondas"' in det
        # a outra ronda da usina, a um clique
        assert len(re.findall(rf'<option value="/t/campo/cliente/ronda/1/[0-9a-f]+"', det)) == 2
        # nada do que é da Grid: quem fez, a nota, o veredito, a duração, as falhas e o card com as ações
        for interno in ("Fulano", "Técnico", "Qualidade", "Veredito", "90%", "data-rg-os", "/t/campo/rondas/"):
            assert interno not in det.replace("volta=/t/campo/rondas", ""), interno
        fotos = _html(c, re.search(r'data-fotos-url="([^"]+)"', det).group(1))
        assert "Sujidade dos módulos" in fotos and f'{url}/foto/1' in fotos
        assert "qualidade" not in fotos.lower() and "s3/" not in fotos and "/t/campo/rondas/os" not in fotos
        r = c.get(f"{url}/foto/1")
        assert r.mimetype == "image/jpeg" and r.data == b"IMG:https://s3/b.jpg?x=1"
        assert c.get(f"{url}/foto/9").status_code == 404
    finally:
        RF.limpar()


def test_a_ronda_de_outro_cliente_nao_abre(app, cliente_tela, luvas, entrar, logado):  # noqa: F811
    from test_campo_visao import _aba, _ronda

    from nexus.campo import visao
    _aba(luvas, "rondas_app_campo", "OS de ronda", [
        _ronda(_dia(1)), _ronda(_dia(2), usina="Thopen - Coração 1 - SC", ativo="THPN-COR100", OS="600")])
    visao.limpar()
    c = entrar()
    with app.test_request_context():
        assert not visao.rondas().erro, visao.rondas().erro
        outra = next(VCL.chave_da_ronda(r) for r in visao.rondas().dados["todas"] if r["usina_id"] == 3)
    minha = _detalhe(_html(c, "/t/campo/rondas"), 1)
    for ruim in (f"/t/campo/cliente/ronda/3/{outra}", f"/t/campo/cliente/ronda/1/{outra}",
                 f"/t/campo/cliente/ronda/3/{outra}/fotos", f"/t/campo/cliente/ronda/3/{outra}/foto/0",
                 "/t/campo/cliente/ronda/1/000000000000"):
        assert c.get(ruim).status_code == 404, ruim
    assert c.get(minha).status_code == 200
    # sem as Rondas marcadas para o cliente, a barra não abre pelo endereço
    assert entrar(["campo/cliente"]).get(minha).status_code == 403
    # e a Grid, fora do Modo cliente, tem a tela dela
    with logado.session_transaction() as s:
        s.pop("modo_cliente")
    assert logado.get(minha).status_code == 404


def test_o_epi_sai_das_telas_do_cliente(cliente_tela, luvas, entrar, app):  # noqa: F811
    from nexus.auth import setor_telas as ST
    with app.app_context():
        assert "hseq/epi" not in ST.telas_do_cliente_possiveis()
    assert entrar().get("/t/hseq/epi").status_code == 403


# ── o Excel e o PDF ─────────────────────────────────────────────────────────────────────────────────────────────────
def _planilha(r):
    from openpyxl import load_workbook
    assert r.status_code == 200 and "spreadsheetml" in r.mimetype
    assert r.headers["Content-Disposition"].startswith("attachment") and "no-store" in r.headers["Cache-Control"]
    return load_workbook(io.BytesIO(r.data))


def _texto(wb):
    return "\n".join(str(c.value) for ws in wb for l in ws.iter_rows() for c in l if c.value is not None)


def test_o_almoxarifado_baixa_em_excel_e_em_pdf(cliente_tela, almox, entrar):  # noqa: F811
    c = entrar()
    html = _html(c, "/t/pcm/pecas")
    assert 'href="/t/pcm/pecas?formato=xlsx&amp;almox=10"' in html and 'href="/t/pcm/pecas?formato=pdf&amp;almox=10"' in html
    assert "Baixar Excel" in html and "Baixar PDF" in html
    wb = _planilha(c.get("/t/pcm/pecas?formato=xlsx&almox=10"))
    assert wb.sheetnames[0] == "Peças"
    t = _texto(wb)
    assert "Altair" in t and "SP-1" in t and "Fusível 10A" in t and "R$" not in t and "usto" not in t
    ws = wb["Peças"]
    assert ws["A1"].fill.fgColor.rgb.endswith("090D18")                   # a faixa navy da Grid no alto
    pdf = c.get("/t/pcm/pecas?formato=pdf&almox=10")
    assert pdf.mimetype == "application/pdf" and pdf.data[:5] == b"%PDF-"
    assert 'almoxarifado-altair' in pdf.headers["Content-Disposition"]
    # o almoxarifado que não é dele, e o formato que não existe
    assert c.get("/t/pcm/pecas?formato=xlsx&almox=20").status_code == 404
    assert c.get("/t/pcm/pecas?formato=docx&almox=10").status_code == 404


def test_os_extintores_baixam_em_excel_e_em_pdf(cliente_tela, com_cadastro, entrar):  # noqa: F811
    c = entrar()
    html = _html(c, "/t/hseq/extintores")
    assert 'href="/t/hseq/extintores?formato=xlsx&amp;usina=1"' in html and 'href="/t/hseq/extintores?formato=pdf&amp;usina=1"' in html
    wb = _planilha(c.get("/t/hseq/extintores?formato=xlsx&usina=1"))
    t = _texto(wb)
    assert "Altair" in t and "EXT01" in t and "EXT03" in t and "Técnico Alfa" not in t and "Supervisora" not in t
    pdf = c.get("/t/hseq/extintores?formato=pdf&usina=1")
    assert pdf.mimetype == "application/pdf" and pdf.data[:5] == b"%PDF-"
    assert c.get("/t/hseq/extintores?formato=xlsx&usina=3").status_code == 404          # a Coração 1 é de outro cliente
    assert c.get("/t/hseq/extintores?formato=pdf&usina=abc").status_code == 404


def test_o_pdf_escreve_o_co2_da_classe_do_extintor():
    """A letra do PDF não tem o "₂": a classe "BC CO₂" saía com um quadrado preto (visto no PDF, 22/12/2026)."""
    from pypdf import PdfReader

    from nexus.campo import cliente_relatorio as CR
    d = {"nome": "Extintores", "usina": "Usina Um", "de": "", "resumo": ["1 extintor"],
         "tabelas": [{"titulo": "Extintores (1)", "colunas": [("Classe", 10, 0.5), ("Situação", 10, 0.5)],
                      "linhas": [["BC CO₂", ("São João · 6 kg", "ok")]]}]}
    t = PdfReader(io.BytesIO(CR._pdf(d, "Cliente X", "22/12/2026 10:00"))).pages[0].extract_text()
    assert "BC CO2" in t and "São João · 6 kg" in t


def test_texto_da_planilha_nunca_vira_formula():
    from openpyxl import load_workbook

    from nexus.campo import cliente_relatorio as CR
    a = {"id": "10", "usina": "Usina =Um", "nome": "Almox", "abaixo": 0, "no_limite": 0, "saidas": [],
         "pecas": [{"codigo": "=1+1", "nome": "@soma", "unidade": "un", "saldo": 2.0, "minimo": None, "situacao": "em dia",
                    "tom": "ok"}]}
    ws = load_workbook(io.BytesIO(CR.almoxarifado_xlsx(a, cliente="Cliente X", mes_nome="dezembro de 2026",
                                                       gerado_em="22/12/2026 10:00")))["Peças"]
    achados = {c.value: c.data_type for l in ws.iter_rows() for c in l if c.value in ("=1+1", "@soma", 2)}
    assert achados == {"=1+1": "s", "@soma": "s", 2: "n"}


# ── as Ocorrências ──────────────────────────────────────────────────────────────────────────────────────────────────
OCORRENCIAS = [
    _n("r1", usina="Altair (COS)", usina_codigo="THPN-ALT100", os="17001", protecoes=["27ABC"], geracao_parou=True,
       equipamentos=[{"nome": "Inversor 1"}, {"nome": "Inversor 2"}, {"nome": "Inversor 3"}],
       detalhes={"acao": "Religamento", "descricao": "texto interno do turno", "notas": ["ligar para o Beltrano"]}),
    _n("r2", usina="Coração", usina_codigo="THPN-COR100", os="17002", cliente="OUTRO"),
    _n("r3", usina="Brodowski", usina_codigo="THPN-BWK100", os="", hora_real=False, fora=0,
       volta="2026-10-20T09:00:00-03:00"),
    _n("r4", usina="Altair", usina_codigo="THPN-ALT100", os="17004", volta="2026-10-19T09:00:00-03:00", normalizada=False),
]


@pytest.fixture
def ocorrencias(ligada, monkeypatch):  # noqa: F811
    from nexus.cos import andamento as AND
    from nexus.torres import cos as COS
    from nexus.campo import visao
    from nexus.cos import normalizacoes as NZ
    NZ.limpar()          # a leitura fica guardada 1 min no processo: a de outro arquivo de teste valia aqui (23/12/2026)
    monkeypatch.setattr(AND, "agora", lambda: AGORA)
    monkeypatch.setattr(visao, "_agora", lambda: AGORA)          # o mês do topo é o do mesmo relógio
    _servir(monkeypatch, _resp(OCORRENCIAS))
    aberta = {"registro": "a1", "os": "17010", "usina": "Altair", "usina_codigo": "ALT100", "equipamentos": ["Cabine 1"],
              "falha": "Desligamento de cabine", "situacao": "andamento", "normalizada": False, "inicio": AGORA, "volta": None,
              "data": AGORA, "fora": 90, "fora_txt": "1 h 30", "hora_real": False, "protecoes": ["59C"], "geracao": "sim",
              "etapa": "Técnico acionado", "aguardando": "", "operador": "Fulana Operadora", "tecnico": "Beltrano Tecnico",
              "cliente": "THOPEN", "status_filtro": "processo", "os_relacionadas": [], "resumo": "", "status": "", "acao": "",
              "descricao": "texto interno do turno", "notas": [], "aberta": True, "aberta_ha_dias": None, "varrida_em": None,
              "dias_andamento": 0,
              "fracttal": {"rotulo": "Nova", "tom": "neutro", "det": ""}, "impacto": ""}
    alheia = dict(aberta, registro="a2", os="17011", usina="Coração", usina_codigo="COR100")
    monkeypatch.setattr(COS, "_andamento_cos", lambda cfg, agora, leitura=None: ([aberta, alheia], [], ["Outro Cliente: caiu"]))
    yield ligada
    NZ.limpar()


def test_as_ocorrencias_do_cliente_no_formato_do_cos(cliente_tela, ocorrencias, entrar):  # noqa: F811
    html = _html(entrar(), "/t/cos/normalizacoes")
    assert "Ocorrências nas suas usinas" in html
    corpo = html.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    # só as usinas dele, com o nome do cadastro; as em andamento no alto; a desfeita não é ocorrência
    assert re.findall(r'class="cli-oc-u">([^<]+)<', corpo) == ["Altair", "Altair", "Brodowski 1"]
    assert corpo.index("Em andamento") < corpo.index("17001") and "17002" not in html and "17011" not in html
    assert "17004" not in html and "sem OS" in corpo and "sem hora real" in corpo
    assert "Inversor 1, Inversor 2 e mais 1" in corpo and "27ABC" in corpo and "1 h 30" in corpo
    assert 'href="/t/campo/cliente/os/17001?volta=/t/cos/normalizacoes"' in corpo
    # nada do que é da Grid: pessoas, texto livre do turno, nem o nome de outro cliente no aviso
    for interno in ("Fulana", "Beltrano", "texto interno", "Religamento", "Outro Cliente", "Coração", "Conferência", "varredura"):
        assert interno not in html, interno
    assert "Parte das ocorrências em andamento não carregou agora" in html


def test_a_usina_sem_codigo_liga_pela_raiz_dela_no_fracttal():
    """Medido em 22/12/2026: as 4 usinas da Apolo e 12 da E1 não têm código no cadastro, e o COS manda `APOL-GVT200`. Sem
    esta ligação a tela diria "nenhuma ocorrência" para uma usina com ocorrência."""
    from nexus.dados import fatos as F
    usinas = [{"usina_id": 1, "nome": "Serra Azul 1", "codigo": "ALFA-SRZ100", "excluido": ""},
              {"usina_id": 2, "nome": "Serra Azul", "codigo": None, "excluido": ""},
              {"usina_id": 3, "nome": "Vale Verde", "codigo": "", "excluido": ""}]
    de_para = [{"sistema": F.SISTEMA_FRACTTAL, "chave_externa": "Beta - Serra Azul - MT", "usina_id": 2}]

    class B:
        pass
    b = B()
    b.usinas, b.lig = usinas, F.Ligador(usinas, de_para, [], {})

    class Cat:
        # no Fracttal a descrição da usina traz o endereço dela depois da sigla do estado (27/12/2026)
        lista = ({"code": "BETA-SRZ100", "tipo": "Usina", "description": "Beta - Serra Azul - MT  Estrada Vicinal, km 9 - Zona Rural { BETA-SRZ100 }",
                  "usina": "Alfa - Serra Azul 1 - SP"},              # a usina do item-raiz pode vir trocada (mesmo final)
                 {"code": "BETA-SRZ100-INVR1", "tipo": "Inversor", "description": "Inversor 1", "usina": "x"},
                 {"code": "TESTE100-SKID1", "tipo": "Usina", "description": "SKID 1", "usina": ""})
    usina_de, ligadas = VCL.usina_do_cos(b, Cat())
    assert usina_de("ALFA-SRZ100") == 1 and usina_de("BETA-SRZ100") == 2      # cada cliente com a sua
    assert usina_de("BETA-OUT100") is None and usina_de("") is None and usina_de(None) is None
    assert ligadas == {1, 2}                                                  # a Vale Verde não tem por onde ligar
    # sem o catálogo do Fracttal, só o código do cadastro
    usina_de, ligadas = VCL.usina_do_cos(b, None)
    assert usina_de("BETA-SRZ100") is None and ligadas == {1}


def test_a_usina_que_o_cos_nao_liga_aparece_pelo_nome_e_nao_como_sem_ocorrencia(cliente_tela, ocorrencias, entrar,  # noqa: F811
                                                                               monkeypatch):
    original = VCL.usina_do_cos

    def sem_brodowski(b, catalogo):
        usina_de, ligadas = original(b, catalogo)
        return (lambda cod: None if usina_de(cod) == 2 else usina_de(cod)), ligadas - {2}
    monkeypatch.setattr(VCL, "usina_do_cos", sem_brodowski)
    html = _html(entrar(), "/t/cos/normalizacoes")
    assert "Sem leitura das ocorrências: Brodowski 1." in html and "Coração" not in html
    monkeypatch.setattr(VCL, "usina_do_cos", original)
    assert "Sem leitura das ocorrências" not in _html(entrar(), "/t/cos/normalizacoes")


def test_o_cliente_que_o_cos_nunca_registrou_fica_sem_leitura(cliente_tela, ocorrencias, entrar, banco, monkeypatch):  # noqa: F811
    """27/12/2026: com a usina achada pelo nome no Fracttal, a tela passou a dizer "nenhuma ocorrência" ao cliente que o COS não
    acompanha. Achar a usina não é acompanhá-la: enquanto o COS não registra nada dele, a tela segue "sem leitura"."""
    from nexus.campo import chamados_do_cliente as CDC
    from nexus.campo import visao
    from nexus.cos import normalizacoes as NZ
    from nexus.torres import cos as COS
    from test_campo_visao import USINAS, _aba

    class Cat:
        lista = ({"code": "CLTX-ALT100", "tipo": "Usina", "description": "Cliente X - Altair - SP  Estrada Vicinal, km 9 { CLTX-ALT100 }"},
                 {"code": "CLTX-BWK100", "tipo": "Usina", "description": "Cliente X - Brodowski 1 - SP  Rodovia, km 340 { CLTX-BWK100 }"})
        por_codigo = {}
    monkeypatch.setattr(CDC, "_catalogo", lambda: Cat)
    _aba(banco, "cadastro_nexus", "de_para", [{"usina_id": n, "sistema": "Fracttal · Classificação 1", "chave_externa": f"Cliente X - {u} - SP"}
                                              for n, u in ((1, "Altair"), (2, "Brodowski 1"))])
    aberta = COS._andamento_cos(None, None)[0][0]
    monkeypatch.setattr(COS, "_andamento_cos", lambda cfg, agora, leitura=None: ([], [], []))
    outro = _n("r2", usina="Coração", usina_codigo="THPN-COR100", os="17002", cliente="OUTRO")

    def tela(itens, com_codigo=()):
        _aba(banco, "cadastro_nexus", "usinas", [dict(u, codigo=u["codigo"] if u["usina_id"] in com_codigo else None) if u["usina_id"] in (1, 2)
                                                 else u for u in USINAS])
        visao.limpar(); NZ.limpar()
        _servir(monkeypatch, _resp(itens))
        return _html(entrar(), "/t/cos/normalizacoes")
    def cartao():
        return entrar().get("/t/campo/cliente/inicio").get_json()["cartoes"]["/t/cos/normalizacoes"]
    assert "As suas usinas ainda não têm leitura das ocorrências no COS." in tela([outro]) and cartao() == [None, "sem leitura"]
    # uma ocorrência dele, de qualquer mês: o COS o acompanha, e as outras usinas são "nenhuma"
    dele = _n("r9", usina="Altair", usina_codigo="CLTX-ALT100", os="17009", volta="2026-10-03T09:00:00-03:00")
    html = tela([outro, dele])
    assert "17009" in html and "Sem leitura das ocorrências" not in html and "ainda não têm leitura" not in html
    assert cartao() == ["0", "em andamento"]
    # a que tem o código no cadastro já era lida, e segue
    assert "Sem leitura das ocorrências: Brodowski 1." in tela([outro], com_codigo=(1,)) and cartao() == ["0", "em andamento"]
    # a primeira dele ainda em andamento, que por enquanto só a fotografia da Ronda traz: a tela a mostra, então há leitura
    monkeypatch.setattr(COS, "_andamento_cos", lambda cfg, agora, leitura=None: ([dict(aberta, usina_codigo="CLTX-ALT100")], [], []))
    html = tela([outro])
    assert "17010" in html and "ainda não têm leitura" not in html and "Sem leitura das ocorrências" not in html


def test_as_ocorrencias_do_mes_do_topo(cliente_tela, ocorrencias, entrar):  # noqa: F811
    c = entrar()
    from nexus.auth import setor_telas as ST
    with c.session_transaction() as s:
        s["cliente_mes"] = ST.meses_do_cliente()[-1][0]
    html = _html(c, "/t/cos/normalizacoes")
    assert "O registro das ocorrências começa em outubro de 2026" in html and "17001" not in html


def test_o_csv_e_as_telas_do_cos_nao_abrem_para_o_cliente(cliente_tela, ocorrencias, entrar):  # noqa: F811
    c = entrar()
    r = c.get("/t/cos/normalizacoes?formato=csv")
    assert r.mimetype == "text/html" and "Beltrano" not in r.get_data(as_text=True)
    assert c.get("/t/cos/mesa").status_code == 403


def test_sem_a_fonte_do_cos_a_tela_do_cliente_avisa(cliente_tela, entrar):  # noqa: F811
    html = _html(entrar(), "/t/cos/normalizacoes")
    assert "As ocorrências não carregaram agora" in html and "NEXUS_COS" not in html
