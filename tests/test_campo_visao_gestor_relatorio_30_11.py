"""O relatório da Visão do gestor em PDF e Excel (Usinas 360°, 30/11/2026; rotas `/t/campo/gestor/relatorio.pdf` e
`/t/campo/gestor/relatorio.xlsx`, `gestor_tela.gestor_relatorio_*`, PDF em `nexus/campo/gestor_relatorio.py`).

O que estes testes seguram:
- os dois arquivos saem das MESMAS contas e dos MESMOS avisos da página (`_pagina`), com os filtros dela;
- o PDF abre (`%PDF`), traz os filtros escritos no topo, o resumo e os cinco quadros, com números certos;
- o Excel abre com as abas "Raio-x" e "Chamados" e os cabeçalhos da tela, números como números (a pasta não tem datas: a tela só mostra "há N dias");
- o filtro vale: a usina de outro gestor NÃO está no padrão e ESTÁ com `gestor=Todos`;
- sem poder, 403 com a regra (nenhum arquivo); fonte que falha escreve o aviso e nunca um número.

Fontes todas dubladas (as da página). Dados INVENTADOS (o repositório é público)."""
import io
import zipfile
import xml.etree.ElementTree as ET

import fitz
import openpyxl

from nexus.torres.campo import gestor_tela as GT
from tests.test_campo_visao_gestor_30_11 import ADMIN, GESTORA, GRAFIA, LINHAS, SimpleNamespace, fontes  # noqa: F401

PDF, XLSX = "/t/campo/gestor/relatorio.pdf", "/t/campo/gestor/relatorio.xlsx"


def _pdf(cli, url=PDF):
    r = cli.get(url)
    assert r.status_code == 200, r.status_code
    assert r.mimetype == "application/pdf" and r.data[:4] == b"%PDF"
    assert "no-store" in r.headers["Cache-Control"]
    disp = r.headers["Content-Disposition"]
    assert disp.startswith("attachment") and "visao-do-gestor-" in disp and ".pdf" in disp
    return " ".join("".join(p.get_text() for p in fitz.open(stream=r.data, filetype="pdf")).split())


def _xlsx(cli, url=XLSX):
    r = cli.get(url)
    assert r.status_code == 200, r.status_code
    assert "spreadsheetml" in r.mimetype
    assert "no-store" in r.headers["Cache-Control"]
    disp = r.headers["Content-Disposition"]
    assert disp.startswith("attachment") and "visao-do-gestor-" in disp and ".xlsx" in disp
    return openpyxl.load_workbook(io.BytesIO(r.data))


def test_o_pdf_abre_e_traz_os_quadros(logado, fontes):
    fontes.quem = GESTORA
    t = _pdf(logado)
    # os filtros aplicados escritos no topo ("Todos" quando vazio)
    assert f"Gestor de contrato: {GRAFIA}" in t
    assert "Cliente: Todos" in t and "Equipe: Todas" in t and "Busca: nenhuma" in t
    # o resumo e os cinco quadros
    for titulo in ("Ofensor não mapeado", "Campo não executando", "OS em aberto", "Raio-x por usina",
                   "Chamados em aberto", "OS por semana", "Contratos"):
        assert titulo in t, titulo
    # números da página: 8 + 1 OS abertas, 6 atrasadas; PR da Alfa em pt-BR; os dois alertas; o chamado e a semana
    assert "9 · 6 atrasadas" in t
    assert "72,4% de 80,1%" in t
    assert "Usina Alfa" in t and "Ofensor não mapeado + Campo não executando" in t
    assert "OS 51001" in t and "Tracker 3" in t and "26 d" in t and "12 d" in t
    assert "W49 · 30/11 a 06/12" in t
    assert "Cliente Um" in t and "atrasado 7 dias" in t and "Sem contrato lido" in t
    # a usina de outro gestor fica fora do padrão
    assert "Usina Gama" not in t and "51002" not in t


def test_o_excel_abre_com_as_duas_abas(logado, fontes):
    fontes.quem = GESTORA
    wb = _xlsx(logado)
    assert wb.sheetnames == ["Raio-x", "Chamados"]
    rx, ch = wb["Raio-x"], wb["Chamados"]
    assert [c.value for c in rx[1]] == ["Usina", "Cliente", "Equipe", "PR", "PR previsto", "OS abertas", "Atrasadas",
                                        "Sujidade", "Vegetação", "Alertas"]
    assert [c.value for c in ch[1]] == ["Usina", "Cliente", "OS", "Equipamento", "Status", "Aberto há (dias)",
                                        "Atualizado há (dias)"]
    assert all(c.font.bold for c in rx[1]) and all(c.font.bold for c in ch[1])
    assert rx.freeze_panes == "A2" and ch.freeze_panes == "A2"
    # números como números, nunca texto; o alerta em texto, os dois quando os dois valem
    alfa = next(l for l in rx.iter_rows(min_row=2, values_only=True) if l[0] == "Usina Alfa")
    assert alfa[3] == 72.4 and alfa[4] == 80.1 and alfa[5] == 8 and alfa[6] == 6 and alfa[7] == 4 and alfa[8] == 2
    assert alfa[9] == "Ofensor não mapeado + Campo não executando"
    beta = next(l for l in rx.iter_rows(min_row=2, values_only=True) if l[0] == "Usina Beta")
    assert beta[8] is None and beta[9] in (None, "")                  # sem leitura: vazio, nunca zero
    linha = next(ch.iter_rows(min_row=2, values_only=True))
    assert linha[0] == "Usina Alfa" and linha[2] == 51001 and linha[3] == "Tracker 3" and linha[5] == 26 and linha[6] == 12
    # os filtros ficam nas propriedades da pasta (o cabeçalho não ganha linha por cima)
    assert "Gestor de contrato" in (wb.properties.description or "")


def test_os_filtros_valem_no_relatorio(logado, fontes):
    fontes.quem = GESTORA
    # padrão: só as usinas da gestora (pelo número da pessoa)
    t = _pdf(logado)
    assert "Usina Alfa" in t and "Usina Beta" in t and "Usina Gama" not in t
    nomes = [l[0] for l in _xlsx(logado)["Raio-x"].iter_rows(min_row=2, values_only=True)]
    assert "Usina Gama" not in nomes and "Usina Alfa" in nomes
    # gestor=Todos: a carteira inteira, com o filtro escrito
    t = _pdf(logado, PDF + "?gestor=Todos")
    assert "Usina Gama" in t and "Gestor de contrato: Todos" in t and "51002" in t
    nomes = [l[0] for l in _xlsx(logado, XLSX + "?gestor=Todos")["Raio-x"].iter_rows(min_row=2, values_only=True)]
    assert {"Usina Alfa", "Usina Beta", "Usina Gama"} <= set(nomes)
    # cliente e busca, escritos no topo
    t = _pdf(logado, PDF + "?gestor=Todos&cliente=Cliente+Três&q=gama")
    assert "Cliente: Cliente Três" in t and "Busca: gama" in t
    assert "Usina Gama" in t and "Usina Alfa" not in t


def test_sem_poder_e_403_sem_arquivo(logado, fontes):
    fontes.quem = {"pode": False, "aviso": GT.REGRA, "pessoa_id": None, "nome": ""}
    for url in (PDF, XLSX):
        r = logado.get(url)
        assert r.status_code == 403 and GT.REGRA in r.get_data(as_text=True)
        assert "no-store" in r.headers["Cache-Control"] and "attachment" not in r.headers.get("Content-Disposition", "")
        assert r.data[:4] != b"%PDF" and r.data[:2] != b"PK"


def test_fonte_que_falha_escreve_o_aviso_e_nenhum_numero(logado, fontes):
    fontes.quem = ADMIN
    fontes.contratos = RuntimeError("contratos fora")
    fontes.gestao = RuntimeError("gestão fora")
    fontes.visao = SimpleNamespace(dados={"usinas": LINHAS, "erros": {"chamados": "ReadTimeout: banco lento",
                                                                    "manut": "banco fora"}}, erro=None)
    t = _pdf(logado)
    assert "Não consegui ler os contratos agora" in t and "atrasado 7 dias" not in t
    assert "Não consegui ler a Gestão PCM agora" in t and "W49" not in t
    assert "Não consegui ler os chamados agora" in t and "OS 51001" not in t
    assert "Não consegui ler as OS agora" in t
    # sem as OS os números do alto e os alertas ficam "—", nunca zero
    assert "OS em aberto —" in t and "9 · 6" not in t
    wb = _xlsx(logado)
    alfa = next(l for l in wb["Raio-x"].iter_rows(min_row=2, values_only=True) if l[0] == "Usina Alfa")
    assert alfa[5] is None and alfa[6] is None and alfa[9] in (None, "")
    # a fonte falhou: o cabeçalho segue na linha 1 e UMA linha diz "Sem dado: ..." (revisão final, 01/12/2026: o aviso não
    # fica escondido nas propriedades da pasta, e a aba não parece "nada a reportar")
    assert wb["Chamados"].max_row == 2
    assert wb["Chamados"]["A1"].value == "Usina"
    assert wb["Chamados"]["A2"].value.startswith("Sem dado: Não consegui ler os chamados")
    assert wb["Chamados"]["A2"].data_type == "s"
    rx_notas = [l[0] for l in wb["Raio-x"].iter_rows(min_row=2, values_only=True) if str(l[0]).startswith("Sem dado")]
    assert len(rx_notas) == 1 and "Não consegui ler as OS" in rx_notas[0]


def test_a_gestao_sem_copia_diz_que_ainda_nao_foi_lida(logado, fontes):
    fontes.quem = ADMIN
    fontes.gestao = None
    t = _pdf(logado)
    assert "a Gestão PCM ainda não foi lida" in t and "W49" not in t


def test_o_botao_oferece_pdf_e_excel_com_os_filtros(logado, fontes):
    fontes.quem = GESTORA
    html = logado.get("/t/campo/gestor?gestor=Todos&cliente=Cliente+Um").get_data(as_text=True)
    assert 'href="/t/campo/gestor/relatorio.pdf?gestor=Todos&amp;cliente=Cliente+Um"' in html
    assert 'href="/t/campo/gestor/relatorio.xlsx?gestor=Todos&amp;cliente=Cliente+Um"' in html
    assert 'gestor/relatorio"' not in html and 'gestor/relatorio?' not in html          # o marcador antigo saiu


def _com(linhas_extra, chamado_os=51001, ativo="Tracker 3", status="", cab_nome=None):
    """As linhas da Visão com a Alfa de nome/equipamento/status trocados (texto de gente: Fracttal e cadastro)."""
    alfa = dict(LINHAS[0], usina=linhas_extra)
    alfa["chamados"] = {"abertos": 1, "lista": [{"os": chamado_os, "ativo": ativo, "status": status,
                                                 "situacao": "aberto", "dias": 3}]}
    return [alfa] + LINHAS[1:]


def test_texto_nunca_vira_formula_no_excel(logado, fontes):
    fontes.quem = ADMIN
    for perigo in ("=HYPERLINK(\"http://x\",\"a\")", "+1+1", "-2+3", "@SOMA(1)", "=cmd"):
        fontes.visao = SimpleNamespace(dados={"usinas": _com(perigo, ativo=perigo, status=perigo), "erros": {}}, erro=None)
        wb = _xlsx(logado)
        achou = 0
        for ws in wb:
            for linha in ws.iter_rows():
                for c in linha:
                    if isinstance(c.value, str) and c.value == perigo:
                        achou += 1
                        assert c.data_type == "s", (ws.title, c.coordinate, perigo)
                    assert c.data_type != "f", (ws.title, c.coordinate)
        assert achou >= 4, perigo          # usina nas duas abas, equipamento e status


def test_controle_nao_corrompe_o_arquivo(logado, fontes):
    fontes.quem = ADMIN
    fontes.visao = SimpleNamespace(dados={"usinas": _com("Usina Alfa"), "erros": {}}, erro=None)
    r = logado.get(XLSX)
    assert r.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(r.data))
    assert any(l[0] == "Usina Alfa" for l in wb["Raio-x"].iter_rows(min_row=2, values_only=True))
    z = zipfile.ZipFile(io.BytesIO(r.data))
    for nome in z.namelist():
        if nome.endswith(".xml"):
            ET.fromstring(z.read(nome))
    # o nome do cabeçalho (cab.nome) também passa pela limpeza
    from nexus.campo import gestor_relatorio as G
    d = {"cab": {"nome": "Gestor"}, "filtro": {"gestor": "G", "cliente": "", "equipe": "", "q": ""},
         "rx": {"linhas": []}, "ch": None, "ch_aviso": "", "rx_avisos": []}
    z = zipfile.ZipFile(io.BytesIO(G.gerar_xlsx(d, gerado_em="x")))
    ET.fromstring(z.read("docProps/core.xml"))
    assert "" not in z.read("docProps/core.xml").decode()


def test_os_com_digito_que_nao_e_numero_nao_derruba(logado, fontes):
    fontes.quem = ADMIN
    for os_, esperado in (("²", "²"), ("51001", 51001), ("1" * 16, "1" * 16), ("12 3", "12 3")):
        fontes.visao = SimpleNamespace(dados={"usinas": _com("Usina Alfa", chamado_os=os_), "erros": {}}, erro=None)
        linha = next(l for l in _xlsx(logado)["Chamados"].iter_rows(min_row=2, values_only=True) if l[0] == "Usina Alfa")
        assert linha[2] == esperado and type(linha[2]) is type(esperado), os_


def test_pdf_com_e_comercial_e_menor_no_nome(logado, fontes):
    fontes.quem = ADMIN
    fontes.visao = SimpleNamespace(dados={"usinas": _com("Usina A&B <Norte>", ativo="Quadro <1> & 2"), "erros": {}},
                                   erro=None)
    t = _pdf(logado)
    assert "Usina A&B <Norte>" in t and "Quadro <1> & 2" in t


def test_xlsx_sem_as_usinas_escreve_uma_linha_de_sem_dado_no_raio_x(logado, fontes):
    fontes.quem = ADMIN
    fontes.visao = SimpleNamespace(dados={}, erro="Não consegui ler o banco do Nexus (SemBanco)")
    wb = _xlsx(logado)
    rx = wb["Raio-x"]
    assert rx.max_row == 2 and rx["A1"].value == "Usina"
    assert rx["A2"].value.startswith("Sem dado: Não consegui ler as usinas") and rx["A2"].data_type == "s"
    assert wb["Chamados"]["A2"].value.startswith("Sem dado:")


def test_xlsx_chamados_sem_as_observacoes_avisa_embaixo_dos_dados(logado, fontes):
    fontes.quem = ADMIN
    fontes.obs = RuntimeError("observações fora")
    ch = _xlsx(logado)["Chamados"]
    ultima = [c.value for c in ch[ch.max_row]]
    assert ch.max_row >= 3 and str(ultima[0]).startswith("Sem dado: a coluna Atualizado")
