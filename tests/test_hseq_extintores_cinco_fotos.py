"""Até 5 fotos por conferência de extintor (30/11/2026). A Segurança: "disseram que só estão conseguindo colocar 1 foto
por extintor, podemos aumentar esse número pra 5?"; feito com o chat do App de Campo.

O que estes testes seguram: com o `n` (0 a 4) e a assinatura v2 ("código|dia|ts|n|sha256"), o Nexus guarda as fotos da
conferência; a v1 (sem `n`) segue valendo como a foto 0; a assinatura de outro `n` não passa; `n` fora de 0..4, o
`total` fora de 1..5 e `n` >= `total` são recusados; a conferência refeita no mesmo dia com menos fotos tira as que sobram;
uma conferência mais nova apaga o conjunto anterior, e a mais velha é ignorada; a tabela mostra "Fotos (N)" com as outras
no visualizador; cada foto tem o seu endereço, e o PDF leva a primeira. Fotos geradas na hora."""
import io
import time

from nexus.hseq import fotos as FOT
from test_hseq_extintores import _foto_jpeg, _pedaco, com_livro  # noqa: F401 (fixture)
from test_campo_visao import banco  # noqa: F401 (fixture)

COD = "ALT100-INFC1-PPCI-EXT01"


def _foto(cor):
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (800, 600), cor).save(buf, "JPEG")
    return buf.getvalue()


def _enviar(cliente, app, n, dia="2026-10-08", dados=None, n_assinado=None, codigo=COD, total=3):
    dados = dados or _foto((40 + 30 * (int(n) if str(n).isdigit() else 0), 120, 90))
    ts = int(time.time())
    assinado = n if n_assinado is None else n_assinado
    sig = FOT.assinatura(FOT.chave(app.config), codigo, dia, ts, dados, None if assinado is None else int(assinado),
                         total)
    campos = {"codigo": codigo, "dia": dia, "ts": str(ts), "assinatura": sig, "foto": (io.BytesIO(dados), "f.jpg")}
    if n is not None:
        campos.update({"n": str(n), "total": str(total)})
    return cliente.post("/t/hseq/extintores/foto", data=campos, content_type="multipart/form-data")


def test_ate_cinco_fotos_da_conferencia_com_a_assinatura_v2(com_livro, app, logado, tmp_path):
    app.config["NEXUS_DADOS"] = str(tmp_path)
    anon = app.test_client()
    for n in (0, 1, 2):
        assert _enviar(anon, app, n).status_code == 200
    assert FOT.lista(app.config, COD) == [0, 1, 2] and FOT.ordens(app.config) == {COD: [0, 1, 2]}
    for n in (0, 1, 2):
        r = logado.get(f"/t/hseq/extintores/foto/{COD}/{n}.jpg")
        assert r.status_code == 200 and r.mimetype == "image/jpeg"
    assert logado.get(f"/t/hseq/extintores/foto/{COD}/3.jpg").status_code == 404
    assert anon.get(f"/t/hseq/extintores/foto/{COD}/1.jpg").status_code == 302          # ver pede login
    # a assinatura de outro n não passa, e n fora de 0..4 é recusado
    assert _enviar(anon, app, 3, n_assinado=1, total=4).status_code == 401
    assert _enviar(anon, app, 5, total=5).status_code == 400 and _enviar(anon, app, "x", n_assinado=0).status_code == 400
    assert _enviar(anon, app, 0, total=6).status_code == 400 and _enviar(anon, app, 2, total=2).status_code == 400


def test_a_conferencia_refeita_no_mesmo_dia_com_menos_fotos_tira_as_que_sobram(com_livro, app, tmp_path):
    """O caso do chat do App de Campo: o técnico tirou 3 fotos e refez o extintor no mesmo dia com 2."""
    app.config["NEXUS_DADOS"] = str(tmp_path)
    c = app.test_client()
    for n in (0, 1, 2):
        _enviar(c, app, n, total=3)
    for n in (0, 1):
        assert _enviar(c, app, n, total=2).status_code == 200
    assert FOT.lista(app.config, COD) == [0, 1]
    assert not (tmp_path / "hseq" / "extintores" / "fotos" / f"{COD}~2.jpg").exists()


def test_a_tabela_mostra_as_fotos_no_visualizador(com_livro, app, logado, tmp_path):
    app.config["NEXUS_DADOS"] = str(tmp_path)
    for n in (0, 1, 2):
        _enviar(app.test_client(), app, n)
    html = logado.get("/t/hseq/extintores?ver=extintor").get_data(as_text=True)
    assert ">Fotos (3) 08/10</a>" in html and html.count('class="cn-foto ext-foto-mais"') == 2
    assert f"/t/hseq/extintores/foto/{COD}/2.jpg" in html and "· 3 de 3" in html
    pedaco = _pedaco(logado, logado.get("/t/hseq/extintores").get_data(as_text=True), "Altair")
    assert ">Fotos (3) 08/10</a>" in pedaco


def test_a_v1_segue_valendo_como_a_foto_0(com_livro, app, tmp_path):
    app.config["NEXUS_DADOS"] = str(tmp_path)
    assert _enviar(app.test_client(), app, None).status_code == 200
    assert FOT.lista(app.config, COD) == [0] and FOT.foto(app.config, COD) is not None


def test_conferencia_nova_apaga_o_conjunto_anterior_e_a_velha_e_ignorada(com_livro, app, tmp_path):
    app.config["NEXUS_DADOS"] = str(tmp_path)
    c = app.test_client()
    for n in (0, 1, 2):
        _enviar(c, app, n, dia="2026-10-08")
    # a conferência seguinte chega pela foto 1 antes da 0: o conjunto velho sai inteiro
    _enviar(c, app, 1, dia="2026-10-09")
    pasta = tmp_path / "hseq" / "extintores" / "fotos"
    assert FOT.lista(app.config, COD) == [1] and not (pasta / f"{COD}.jpg").exists()
    assert not (pasta / f"{COD}~2.jpg").exists() and FOT.foto(app.config, COD) == FOT.foto(app.config, COD, 1)
    _enviar(c, app, 0, dia="2026-10-09")
    assert FOT.lista(app.config, COD) == [0, 1]
    # a de um dia mais velho não entra
    r = _enviar(c, app, 3, dia="2026-10-08", total=4)
    assert "mais nova" in r.get_json()["mensagem"] and FOT.lista(app.config, COD) == [0, 1]


def test_o_pdf_leva_a_primeira_foto(com_livro, app, logado, tmp_path):
    import pytest
    pypdf = pytest.importorskip("pypdf")
    app.config["NEXUS_DADOS"] = str(tmp_path)
    for n in (0, 1, 2):
        _enviar(app.test_client(), app, n)
    paginas = pypdf.PdfReader(io.BytesIO(logado.get("/t/hseq/extintores/relatorio.pdf?status=criticos").data)).pages
    assert len([im for p in paginas for im in p.images if im.name.endswith(".jpg")]) == 1
