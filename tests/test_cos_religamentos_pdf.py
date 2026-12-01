"""Torre COS: o relatório dos religamentos remotos que falharam ou não foram tentados, por cliente (01/12/2026, o dono:
"coloca uma opção de download desses relatorios por cliente no nexus").

A lista e os prints vêm do Andamento da Ronda COS (`GET /api/nexus/<cliente>/religamentos-remotos` e `.../print/<id>`);
o PDF é de nexus/cos/religamentos_pdf.py. Nada aqui vai à rede, e os dados são fictícios. O que não pode errar: o PDF é
do cliente pedido e do período pedido, o print que sumiu vira frase (e não derruba o relatório), a falha do Andamento
volta à tela com o aviso, e o download só abre para quem abre a tela Religamentos."""
import io
from datetime import date, datetime

import pytest
from PIL import Image as PILImage
from pypdf import PdfReader

from nexus.auth import setor_telas as ST
from nexus.cos import andamento as AND
from nexus.cos import religamentos_pdf as RP

CHAVE = "chave-de-teste-do-andamento"
P1 = "11111111-1111-4111-8111-111111111111"
P2 = "22222222-2222-4222-8222-222222222222"
P3 = "33333333-3333-4333-8333-333333333333"


def _png(cor=(200, 30, 30)) -> bytes:
    buf = io.BytesIO()
    PILImage.new("RGB", (640, 360), cor).save(buf, "PNG")
    return buf.getvalue()


def _r(registro, tentativas=2, resultado="RELE_OFFLINE", motivo=None, prints=(), **mudar):
    r = {"registro": registro, "inicio": "2026-11-20T09:00:00-03:00", "fim": "2026-11-20T11:00:00-03:00",
         "estado": "NORMALIZADO", "estado_rotulo": "Normalizada", "usina_codigo": "EX-UM100", "usina": "Usina Exemplo Um",
         "equipamentos": ["Cabine 1"], "tipo_falha": "DESLIGAMENTO_CABINE", "tipo_falha_rotulo": "Desligamento de cabine",
         "os": 90001, "tentativas": tentativas,
         "resultado": resultado if tentativas else None,
         "resultado_rotulo": {"RELE_OFFLINE": "Relé Offline", "OUTROS": "Outros"}.get(resultado) if tentativas else None,
         "motivo": motivo if not tentativas else None,
         "motivo_rotulo": {"SEM_COMUNICACAO": "Sem comunicação com a usina"}.get(motivo) if not tentativas else None,
         "detalhe": None,
         "prints": [{"id": p, "mime": "image/png", "largura": 640, "altura": 360, "criado_em": "2026-11-20T09:05:00-03:00"}
                    for p in prints]}
    r.update(mudar)
    return r


def _dados(religamentos, **mudar):
    d = {"versao": 1, "cliente": "Cliente A", "gerado_em": "2026-12-01T09:00:00-03:00", "desde": "2026-11-13",
         "ate": "2026-12-01", "religamentos": religamentos}
    d.update(mudar)
    return d


def _texto(pdf: bytes) -> str:
    return " ".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(pdf)).pages)


# --- o período -------------------------------------------------------------------------------------------------------

def test_o_periodo_padrao_e_o_que_se_recusa():
    hoje = date(2026, 12, 1)
    assert RP.periodo_pedido(None, None, hoje) == (date(2026, 11, 2), hoje)           # os últimos 30 dias
    assert RP.periodo_pedido("2026-11-13", "2026-11-30", hoje) == (date(2026, 11, 13), date(2026, 11, 30))
    assert RP.periodo_pedido("2026-11-30", "2026-11-13", hoje) is None                # invertido
    assert RP.periodo_pedido("2026-13-01", None, hoje) is None                        # data inválida
    assert RP.periodo_pedido("2026-01-01", "2026-12-01", hoje) is None                # mais de seis meses
    assert RP.nome_do_arquivo("Apolo Energia", date(2026, 11, 13), date(2026, 12, 1)) == \
        "religamentos-remotos-apolo-energia-20261113-20261201.pdf"


# --- o PDF -----------------------------------------------------------------------------------------------------------

def test_o_pdf_traz_as_duas_secoes_os_prints_e_o_que_sumiu():
    rs = [_r("a", prints=(P1,), detalhe="Relé não responde ao comando"),
          _r("b", tentativas=0, motivo="SEM_COMUNICACAO", prints=(P2, P3), usina="Usina Exemplo Dois",
             equipamentos=[], inicio="2026-11-21T10:00:00-03:00"),
          _r("c", tentativas=4, resultado="OUTROS", equipamentos=["Cabine 1", "Cabine 2"], os=None)]
    pdf = RP.montar(_dados(rs), {P1: _png(), P2: _png((30, 30, 200))}, datetime(2026, 12, 1, 9, 30))
    assert pdf.startswith(b"%PDF")
    texto = _texto(pdf)
    for esperado in ("Cliente A", "13/11/2026 a 01/12/2026", "Tentativas que não religaram (2)", "Não houve tentativa (1)",
                     "Relé Offline", "Sem comunicação com a usina", "Relé não responde ao comando", "OS 90001",
                     "Usina Exemplo Dois — Usina", "Cabine 1 e Cabine 2", "4 ou mais", "Normalizada em 20/11 11:00",
                     "Print anexado em 20/11 09:05", "Sem print anexado", "1 print não está mais no servidor"):
        assert esperado in texto, esperado
    # dois prints entraram (P1 e P2, reduzidos a JPEG); a P3 não veio do Andamento. O logo do cabeçalho é PNG.
    prints = [i.name for p in PdfReader(io.BytesIO(pdf)).pages for i in p.images if i.name.endswith(".jpg")]
    assert len(prints) == 2


def test_o_periodo_sem_nenhuma_e_o_print_corrompido():
    texto = _texto(RP.montar(_dados([]), {}, datetime(2026, 12, 1, 9, 30)))
    assert "Nenhuma ocorrência no período" in texto
    # um print que não abre como imagem vira a frase, e o relatório sai
    texto = _texto(RP.montar(_dados([_r("a", prints=(P1,))]), {P1: b"nao e imagem"}, datetime(2026, 12, 1, 9, 30)))
    assert "1 print não está mais no servidor" in texto


# --- a leitura dos prints --------------------------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def _limpa():
    AND.limpar_cache()
    yield
    AND.limpar_cache()


@pytest.fixture
def ligada(app):
    app.config.update(NEXUS_COS_ANDAMENTO_URL="http://andamento.exemplo:3002", NEXUS_COS_ANDAMENTO_CHAVE=CHAVE,
                      NEXUS_COS_ANDAMENTO_CLIENTES="Cliente A,Cliente B")
    return app


def _servir(monkeypatch, respostas: dict, arquivos: dict):
    pedidos = []

    def pedir(f, caminho, timeout=AND.TIMEOUT_S):
        pedidos.append(caminho)
        r = respostas.get(caminho)
        if r is None:
            raise AND.FonteErro("o Andamento não respondeu (URLError)")
        return r

    def pedir_bytes(f, caminho, timeout=AND.TIMEOUT_DO_PRINT_S):
        pedidos.append(caminho)
        if caminho not in arquivos:
            return None
        a = arquivos[caminho]
        if isinstance(a, Exception):
            raise a
        return a
    monkeypatch.setattr(AND, "_pedir", pedir)
    monkeypatch.setattr(AND, "_pedir_bytes", pedir_bytes)
    return pedidos


BASE = "/api/nexus/Cliente%20A/religamentos-remotos"


def test_os_prints_so_os_validos_so_imagem_e_o_que_sumiu_fica_de_fora(ligada, monkeypatch):
    pedidos = _servir(monkeypatch, {}, {f"{BASE}/print/{P1}": ("image/png", b"png"),
                                        f"{BASE}/print/{P2}": ("text/html", b"<html>")})
    with ligada.app_context():
        lidos = AND.ler_prints_dos_religamentos(ligada.config, "Cliente A", [P1, P2, P3, P1, "../../etc/passwd"])
    assert lidos == {P1: b"png"}                                   # P2 não é imagem; P3 não existe (404)
    assert sorted(pedidos) == sorted(f"{BASE}/print/{p}" for p in (P1, P2, P3))   # sem repetir, sem o caminho torto


# --- a rota ----------------------------------------------------------------------------------------------------------

def test_baixa_o_pdf_do_cliente_e_do_periodo_pedido(ligada, logado, monkeypatch):
    lista = f"{BASE}?desde=2026-11-13&ate=2026-11-30"
    pedidos = _servir(monkeypatch, {lista: _dados([_r("a", prints=(P1,))], ate="2026-11-30")},
                      {f"{BASE}/print/{P1}": ("image/png", _png())})
    r = logado.get("/t/cos/religamentos/remotos.pdf?cliente=Cliente+A&desde=2026-11-13&ate=2026-11-30")
    assert r.status_code == 200 and r.mimetype == "application/pdf"
    assert r.headers["Content-Disposition"] == \
        'attachment; filename="religamentos-remotos-cliente-a-20261113-20261130.pdf"'
    assert r.headers["Cache-Control"] == "private, no-store"
    assert pedidos == [lista, f"{BASE}/print/{P1}"]
    assert "Usina Exemplo Um" in _texto(r.get_data())


def test_cliente_de_fora_periodo_ruim_e_andamento_fora_do_ar(ligada, app, logado, monkeypatch):
    _servir(monkeypatch, {}, {})
    assert logado.get("/t/cos/religamentos/remotos.pdf?cliente=Cliente+Z").status_code == 404
    r = logado.get("/t/cos/religamentos/remotos.pdf?cliente=Cliente+A&desde=2026-11-30&ate=2026-11-13")
    assert r.status_code == 302 and r.headers["Location"].endswith("/t/cos/religamentos?cliente=Cliente+A&pdf=periodo#relatorio")
    r = logado.get("/t/cos/religamentos/remotos.pdf?cliente=Cliente+A&desde=2026-11-13&ate=2026-11-30")
    assert r.status_code == 302 and r.headers["Location"].endswith("&pdf=falhou#relatorio")
    app.config.update(NEXUS_COS_ANDAMENTO_URL="", NEXUS_COS_ANDAMENTO_CHAVE="")
    assert logado.get("/t/cos/religamentos/remotos.pdf?cliente=Cliente+A").status_code == 404


def test_a_tela_oferece_o_download_e_diz_a_falha(ligada, logado, monkeypatch):
    _servir(monkeypatch, {}, {})
    html = logado.get("/t/cos/religamentos?cliente=Cliente+B&pdf=falhou").get_data(as_text=True)
    assert 'action="/t/cos/religamentos/remotos.pdf"' in html and 'name="cliente" value="Cliente B"' in html
    assert "Baixar PDF" in html and 'min="2026-11-13"' in html
    assert "Não consegui montar o relatório agora" in html


def test_o_download_segue_a_marca_da_tela_religamentos(app):
    with app.test_request_context():
        assert ST.pode("/t/cos/religamentos/remotos.pdf", {"cos/religamentos"})
        assert not ST.pode("/t/cos/religamentos/remotos.pdf", {"cos/ocorrencias"})
