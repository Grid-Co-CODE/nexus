"""APR e PT em Segurança · HSEQ (Levi, 09/10/2026): a tela das PT veio do Campo · App com o título "Permissões de
trabalho e Análise Preliminar de Risco", as colunas PT e APR (cada uma com o seu PDF), o detalhe com a assinatura e a
decisão ali mesmo, e quem pode dar o De acordo: o Supervisor de Campo, o gestor de contrato, alguém do COS ou um
administrador. Banco falso do Campo (test_campo_visao.py): a PT-1 é de Altair (Sudeste 03, supervisora de campo 92;
gestor de contrato 90, Beltrano)."""
import base64
import json
import time
from datetime import datetime
from test_campo_visao import ASSINATURA_PNG  # noqa: E402  (a assinatura de teste do De acordo)

import pytest
from test_campo_visao import CHAVE_CADASTRO, _aba, _pessoas, _pt, banco  # noqa: F401  (banco é fixture)

from nexus.cadastro.cifra import Cofre
from nexus.campo import apr_dia, decisao_pt, nota_fracttal, pt_fracttal, visao


def _jwt(email, exp_s=3600):
    corpo = base64.urlsafe_b64encode(json.dumps({"email": email, "exp": time.time() + exp_s}).encode())
    return "x." + corpo.decode().rstrip("=") + ".y"


def _fracttal(app, cliente, email, nome):
    """Quem assina: a pessoa da entrada do Nexus (desde 20/11/2026), e o cookie do OS Creator, como o login do Fracttal
    dele grava (ele segue só para a assinatura do técnico na APR de antes do App)."""
    from nexus.torres.oscreator import ponte
    clone = ponte.clone(app)
    valor = clone.session_interface.get_signing_serializer(clone).dumps(
        {"jwt": _jwt(email), "conta": {"email": email, "nome": nome}})
    cliente.set_cookie("os_sessao", valor, path="/os")
    with cliente.session_transaction() as s:
        s["usuario"] = {"email": email, "nome": nome, "perfil": "Supervisor"}


def _nexus(cliente, admin=False):
    with cliente.session_transaction() as s:
        s.clear()
        s.update(logado=True, admin=admin, usuario={"email": "x@exemplo.test", "nome": "X", "perfil": "Supervisor"})


def _com_cos(banco):
    """Uma pessoa do COS no cadastro (o vínculo é o campo da relação)."""
    cofre = Cofre(CHAVE_CADASTRO)
    _aba(banco, "cadastro_nexus", "pessoas", _pessoas() + [
        {"pessoa_id": 95, "vinculo": "COS", "cargo": None, "equipe_id": None, "status": "Ativo", "supervisor_id": None,
         "excluido": "não", "sensivel_cifrado": cofre.cifrar(json.dumps(
             {"nome": "Operadora Cos", "nome_padrao": "Operadora Cos", "email": "cos@exemplo.test"}), "banco/pessoas/95")}])
    visao.limpar()


def test_a_tela_mora_em_seguranca_com_o_titulo_novo_e_as_colunas_pt_e_apr(banco, logado):
    html = logado.get("/t/hseq/apr-pt?modo=tabela").get_data(as_text=True)
    # o título curto do menu desde 23/11/2026; na tabela das que esperam, o PDF da APR na linha (a PT só tem PDF
    # depois do De acordo, no histórico)
    assert "<h1 class=\"cn-titulo\">APR e PT</h1>" in html
    assert "<th>APR</th>" in html and 'href="/t/campo/pt/PT-1/apr.pdf"' in html
    hist = logado.get("/t/hseq/apr-pt?aba=historico").get_data(as_text=True)
    assert 'href="/t/campo/pt/PT-3/pdf"' in hist and 'href="/t/campo/pt/PT-3/apr.pdf"' in hist
    assert hist.count(">Baixar</a>") == 2                                   # a PT-3 decidida: PT e APR


def test_o_detalhe_traz_a_assinatura_quem_assina_e_a_decisao_que_volta_para_a_lista(banco, logado):
    html = logado.get("/t/hseq/apr-pt?modo=tabela").get_data(as_text=True)
    # a assinatura é pedida pela linha (o login que volta dela cai na mesma linha; revisão de 11/10/2026)
    assert 'data-url="/os/_nexus/pt/PT-1/assinatura-tecnico?ativo=THPN-ALT100-INVR1"' in html
    assert "Executante · assinatura da APR" in html
    assert 'action="/os/_nexus/pt/PT-1/decidir"' in html and '<input type="hidden" name="volta" value="/t/hseq/apr-pt?modo=tabela">' in html
    assert ("Quem assina</dt><dd>O Supervisor de Campo da Sudeste 03 (Supervisora Campo), o gestor de contrato "
            "(Beltrano Supervisor), outro supervisor (de qualquer usina), alguém do COS (de sexta 18h a segunda 6h e nos feriados) ou um administrador") in html
    assert "O App ainda não lê a\n          decisão do Nexus" in html or "O App ainda não lê a" in html


def test_quem_pode_dar_o_de_acordo(banco, app, monkeypatch):
    from datetime import datetime
    p = visao.pt("PT-1")
    assert decisao_pt.pode_decidir(p, "beltrano@exemplo.test")[0] is True              # o gestor de contrato
    assert decisao_pt.pode_decidir(p, "supervisora@exemplo.test")[0] is True           # o Supervisor de Campo
    ok, porque = decisao_pt.pode_decidir(p, "sup@exemplo.test")                        # fora do cadastro
    assert ok is False and porque.startswith("Quem pode dar o De acordo nesta PT: o Supervisor de Campo da Sudeste 03")
    assert decisao_pt.pode_decidir(p, "sup@exemplo.test", admin=True) == (True, "administrador")
    # o coordenador tem papel de supervisor: desde 03/12/2026 um supervisor assina a PT de outro (Levi: "um supervisor
    # pode assinar a PT de outro, pode liberar isso"); antes, só com a vaga de supervisor aberta
    assert decisao_pt.pode_decidir(p, "coordenador@exemplo.test") == (True, "supervisor de outra usina")
    _com_cos(banco)
    # o COS só no plantão, de sexta 18h a segunda 6h (Levi, 14/11/2026); o relógio parado no teste
    monkeypatch.setattr(decisao_pt, "_agora", lambda: datetime(2026, 11, 14, 10, tzinfo=decisao_pt._BRT))   # sábado
    assert decisao_pt.pode_decidir(visao.pt("PT-1"), "cos@exemplo.test") == (True, "COS")
    monkeypatch.setattr(decisao_pt, "_agora", lambda: datetime(2026, 11, 11, 10, tzinfo=decisao_pt._BRT))   # quarta
    ok, porque = decisao_pt.pode_decidir(visao.pt("PT-1"), "cos@exemplo.test")
    assert ok is False and porque.startswith("O COS dá o De acordo só no plantão, de sexta 18h a segunda 6h e nos feriados.")
    assert "alguém do COS (de sexta 18h a segunda 6h e nos feriados) ou um administrador" in decisao_pt.aprovadores(visao.pt("PT-1"))["texto"]


def test_quem_nao_pode_e_recusado_e_quem_pode_decide_pela_lista(banco, app, cliente):
    _nexus(cliente)
    _fracttal(app, cliente, "sup@exemplo.test", "Fulano Sem Papel")
    r = cliente.post("/os/_nexus/pt/PT-1/decidir", data={"decisao": "de_acordo", "assinatura_png": ASSINATURA_PNG, "volta": "/t/hseq/apr-pt?modo=tabela"})
    assert r.status_code == 302 and r.headers["Location"] == "/t/hseq/apr-pt?modo=tabela"
    html = cliente.get("/t/hseq/apr-pt?modo=tabela").get_data(as_text=True)
    assert "PT-1: Quem pode dar o De acordo nesta PT" in html and "nexus_pt_decisoes" not in banco.workbooks
    _fracttal(app, cliente, "beltrano@exemplo.test", "Beltrano Supervisor")
    r = cliente.post("/os/_nexus/pt/PT-1/decidir", data={"decisao": "de_acordo", "assinatura_png": ASSINATURA_PNG, "volta": "/t/hseq/apr-pt?modo=tabela"})
    assert r.headers["Location"] == "/t/hseq/apr-pt?modo=tabela"
    assert "Decisão da PT-1 salva no banco" in cliente.get("/t/hseq/apr-pt?modo=tabela").get_data(as_text=True)
    assert decisao_pt.da_pt("PT-1")["decisao"] == "de_acordo"
    # a volta só vale para o próprio Nexus
    _fracttal(app, cliente, "beltrano@exemplo.test", "Beltrano Supervisor")
    r = cliente.post("/os/_nexus/pt/PT-2/decidir", data={"decisao": "de_acordo", "assinatura_png": ASSINATURA_PNG, "volta": "https://outro.site/x"})
    assert r.headers["Location"].endswith("/t/campo/pt/PT-2?gravada=1")


def test_o_pdf_da_apr_e_o_anexo_mais_perto_da_pt(banco, logado, monkeypatch):
    p = visao.pt("PT-1")
    criada = p["criada"].astimezone(pt_fracttal._BRT)
    perto, longe = criada.strftime("%d-%m-%Y %Hh%M"), "01-01-2026 08h00"
    anexos = [{"description": f"APR OS 700 {longe}", "value": "https://s3/longe.pdf"},
              {"description": f"APR OS 700 {perto}", "value": "https://s3/perto.pdf"},
              {"description": "Permissão de Trabalho PT-1", "value": "https://s3/pt.pdf"},
              {"description": "APR OS 7001 01-01-2026 08h00", "value": "https://s3/outra-os.pdf"}]
    pedidos = []
    monkeypatch.setattr(nota_fracttal, "anexos_da_os", lambda os_, ler=None: anexos)
    monkeypatch.setattr(pt_fracttal, "_baixar", lambda url, limite: pedidos.append(url) or b"%PDF-1.4 apr")
    r = logado.get("/t/campo/pt/PT-1/apr.pdf")
    assert r.status_code == 200 and r.data.startswith(b"%PDF") and pedidos == ["https://s3/perto.pdf"]
    assert r.headers["Content-Disposition"].startswith("attachment;") and "APR-OS-700" in r.headers["Content-Disposition"]
    # sem APR anexada: volta para a tela e diz
    monkeypatch.setattr(nota_fracttal, "anexos_da_os", lambda os_, ler=None: anexos[2:3])
    r = logado.get("/t/campo/pt/PT-1/apr.pdf")
    assert r.status_code == 302 and r.headers["Location"].endswith("/t/hseq/apr-pt")
    assert "ainda não está nos anexos do Fracttal" in logado.get("/t/hseq/apr-pt").get_data(as_text=True)


def test_o_vinculo_cos_e_o_campo_da_relacao_no_cadastro():
    from nexus.cadastro.esquema import VINCULOS, VINCULO_COS
    assert VINCULO_COS == "COS" and VINCULO_COS in VINCULOS
    assert pt_fracttal._quando_apr("APR OS 15223 09-10-2026 07h42 v2") == datetime(2026, 10, 9, 7, 42)
    assert pt_fracttal._quando_apr("APR OS 15223") is None


# ── a APR do dia (Levi, 11/10/2026: "Por qual motivo algumas tarefas aparece como 'APR do dia'? sendo que está ligado a
#    atividade de um ativo no fractal") ──────────────────────────────────────────────────────────────────────────
def test_o_equipamento_vem_do_nome_da_tarefa_do_fracttal():
    assert apr_dia.dia_da_apr("APR do dia 2026-10-11") == "2026-10-11" and apr_dia.dia_da_apr("Troca de string") is None
    assert [apr_dia.equipamento(t) for t in ("[Cabine 2] - Religamento da Cabine 2", "[THPN-FZL100] - Religamento do THPN-FZL100",
                                             "[Grid Co.] - MPM - Transformador Aéreo", "Tarefa modelo", "")] ==         ["Cabine 2", "THPN-FZL100", "Transformador Aéreo", "", ""]


def test_quais_tarefas_entram_na_apr_do_dia():
    ts = [{"tarefa": "a", "dataInicio": "2026-10-10", "dataFinal": "2026-10-10"},
          {"tarefa": "b", "dataInicio": "2026-10-05", "dataFinal": ""},            # aberta desde antes
          {"tarefa": "c", "dataInicio": "2026-10-01", "dataFinal": "2026-10-02"}]
    assert [t["tarefa"] for t in apr_dia.tarefas_no_dia(ts, "2026-10-10")] == ["a"]          # as feitas no dia
    assert [t["tarefa"] for t in apr_dia.tarefas_no_dia(ts, "2026-10-08")] == ["b"]          # sem feita: as abertas
    assert [t["tarefa"] for t in apr_dia.tarefas_no_dia(ts[2:], "2026-10-08")] == ["c"]      # sem nada: todas da OS
    # OS que ainda não chegou ao arquivo: a PT fica como o App mandou, com o dia marcado
    p = {"tarefa": "APR do dia 2026-10-10", "os": "999", "ativo": ""}
    assert apr_dia.completar([p], {}) == 0 and p["tarefa"] == "APR do dia 2026-10-10" and p["apr_dia"] == "10/10"


def test_a_apr_do_dia_mostra_as_tarefas_da_os_do_fracttal(banco, logado, app, tmp_path):
    gestao = tmp_path / "gestao_pcm.json"
    gestao.write_text(json.dumps({"geradoEm": "2026-10-11T23:00:00", "tarefas": [
        {"os": "900", "tarefa": "[Cabine 2] - Religamento da Cabine 2", "estado": "Finalizada",
         "dataInicio": "2026-10-10", "dataFinal": "2026-10-10"},
        {"os": "900", "tarefa": "[Cabine 3] - Religamento da Cabine 3", "estado": "Em progresso",
         "dataInicio": "2026-10-10", "dataFinal": ""},
        {"os": "900", "tarefa": "[Cabine 4] - Religamento da Cabine 4", "estado": "Finalizada",
         "dataInicio": "2026-10-03", "dataFinal": "2026-10-03"}]}), encoding="utf-8")
    app.config["NEXUS_PCM_GESTAO_FONTE"] = str(gestao)
    apr = dict(_pt("PT-9", 50, "de_acordo", 49), **{"OS": "900", "Tarefa": "APR do dia 2026-10-10",
                                                   "Código do ativo": None, "Ativo": None})
    _aba(banco, "pt_app_campo", "PT", [_pt("PT-1", 30), _pt("PT-2", 1), _pt("PT-3", 50, "de_acordo", 49), apr])
    visao.limpar()
    p = next(x for x in visao.pts().dados["historico"] if x["numero"] == "PT-9")
    # as duas tarefas feitas no dia da APR, com o equipamento de cada uma; a de outro dia fica fora
    assert p["tarefa"] == "[Cabine 2] - Religamento da Cabine 2 (+1)" and p["ativo"] == "Cabine 2, Cabine 3"
    assert [t["equipamento"] for t in p["tarefas_os"]] == ["Cabine 2", "Cabine 3"] and p["apr_dia"] == "10/10"
    # a PT de uma tarefa continua igual
    assert next(x for x in visao.pts().dados["historico"] if x["numero"] == "PT-3")["tarefa"] == "Troca de string"
    html = logado.get("/t/hseq/apr-pt?aba=historico").get_data(as_text=True)
    assert "Religamento da Cabine 2 (+1)" in html and "APR do dia 10/10" in html and "Cabine 2, Cabine 3" in html
    assert "APR do dia 2026-10-10" not in html


def test_o_historico_inteiro_de_20_em_20_com_os_filtros(banco, logado):
    """Levi, 24/10/2026: "Quero os mesmos filtros no histórico! Em histórico quero todo o período mostrando de 20 em 20
    para não pesar tanto!". As 25 decididas há 100 dias (fora dos 90 dias de antes) entram todas, em duas páginas."""
    antigas = [_pt(f"PT-{100 + i}", 2400 + i, "de_acordo", 2399 + i) for i in range(25)]
    _aba(banco, "pt_app_campo", "PT", [_pt("PT-1", 30), _pt("PT-2", 1)] + antigas)
    visao.limpar()
    h1 = logado.get("/t/hseq/apr-pt?aba=historico").get_data(as_text=True)
    assert h1.count('class="cn-link cn-os"') == 20 and "1–20 de 25" in h1 and ">Próxima</a>" in h1
    h2 = logado.get("/t/hseq/apr-pt?aba=historico&pag=2").get_data(as_text=True)
    assert h2.count('class="cn-link cn-os"') == 5 and "21–25 de 25" in h2 and ">Anterior</a>" in h2
    assert logado.get("/t/hseq/apr-pt?aba=historico&pag=9").get_data(as_text=True).count('class="cn-link cn-os"') == 5
    # os mesmos filtros, com a conta de cada opção
    assert '<option value="Thopen">Thopen (25)</option>' in h1 and 'id="pt-responsavel"' in h1
    nada = logado.get("/t/hseq/apr-pt?aba=historico&cliente=Outro+Cliente").get_data(as_text=True)
    assert "Nenhuma PT decidida com esses filtros" in nada and '<option value="Outro Cliente" selected>Outro Cliente (0)' in nada


# ── a assinatura da APR feita no App (26/10/2026, Levi: "Gostaria para as APRs que foram feitas via app de campo
#    mostrem sim a assinatura") ────────────────────────────────────────────────────────────────────────────────────
def _pdf_da_apr_do_app() -> bytes:
    """Um PDF como o do App (ReportLab): a foto da equipe (JPEG) na 1ª página e a assinatura (PNG com fundo
    transparente) na página da "Assinatura"."""
    import io

    from PIL import Image
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas
    foto, ass = io.BytesIO(), io.BytesIO()
    Image.new("RGB", (60, 80), (90, 120, 150)).save(foto, format="JPEG")
    Image.new("RGBA", (66, 24), (0, 0, 0, 0)).save(ass, format="PNG")
    foto.seek(0), ass.seek(0)
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(40, 800, "Análise Preliminar de Risco")
    c.drawImage(ImageReader(foto), 40, 500, 60, 80)
    c.showPage()
    c.drawString(40, 800, "Assinatura")
    c.drawImage(ImageReader(ass), 40, 700, 66, 24, mask="auto")
    c.save()
    return buf.getvalue()


def test_a_assinatura_sai_do_pdf_da_apr_do_app():
    img = pt_fracttal.assinatura_do_pdf(_pdf_da_apr_do_app())
    assert img.startswith("data:image/png;base64,")
    from io import BytesIO

    from PIL import Image
    assert Image.open(BytesIO(base64.b64decode(img.split(",", 1)[1]))).size == (66, 24)      # a PNG, não a foto
    with pytest.raises(pt_fracttal.SemArquivo):
        pt_fracttal.assinatura_do_pdf(b"%PDF-1.4 quebrado")


def test_a_apr_do_app_mostra_a_assinatura_sem_o_login_do_fracttal(banco, logado, monkeypatch):
    pt_fracttal.limpar()
    pedidos = []

    def apr_pdf(os_, criada=None, ler=None):
        pedidos.append(os_)
        return _pdf_da_apr_do_app(), f"APR OS {os_} 22-10-2026 11h01"
    monkeypatch.setattr(pt_fracttal, "apr_pdf", apr_pdf)
    j = logado.get("/os/_nexus/pt/PT-1/assinatura-tecnico?ativo=THPN-ALT100-INVR1").get_json()
    assert j["ok"] and j["origem"] == "app" and j["img"].startswith("data:image/png;base64,") and pedidos == ["700"]
    logado.get("/os/_nexus/pt/PT-1/assinatura-tecnico")
    assert pedidos == ["700"]                                       # guardada 1 h: não pede de novo ao Fracttal
    # sem o PDF do App (a APR de antes dele), o caminho do formulário, que pede o login do Fracttal
    pt_fracttal.limpar()

    def sem(os_, criada=None, ler=None):
        raise pt_fracttal.SemArquivo("a APR da OS ainda não está nos anexos")
    monkeypatch.setattr(pt_fracttal, "apr_pdf", sem)
    assert logado.get("/os/_nexus/pt/PT-1/assinatura-tecnico").get_json()["login"] is True
    pt_fracttal.limpar()
