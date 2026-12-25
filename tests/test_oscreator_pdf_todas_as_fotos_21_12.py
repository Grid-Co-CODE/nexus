"""O PDF da OS com todas as fotos (21/12/2026). O caso: uma OS de preventiva baixada pelo Nexus para mandar ao cliente veio
com fotos faltando ("quando eu baixo o pdf pelo NEXUS ela vem com as imagens incompleta"), e o PDF do Fracttal vinha
completo. Desde a fila das fotos (15/12/2026) o link de cada foto sai a 60 por minuto, e o PDF só esperava 45 s dentro do
pedido: a OS com mais fotos saía com o resto como "não veio". Agora o pedido só começa o PDF; ele segue por trás, na fila,
até ter todas as fotos, e a tela pergunta de novo até ficar pronto. A fila daqui é a do servidor em escala (uma vez a cada
`passo` s); o Fracttal é de mentira."""

import contextlib
import threading
import time

import pytest
from test_oscreator_os_pdf import _fracttal_da_os, _jpeg, cli  # noqa: F401  (fixture)

import api
from os_web import rotas_os_acoes

FOTOS = [{"url": None, "value": ".ot/9202/foto%02d.jpg" % i, "nome": "foto%02d.jpg" % i, "descricao": "foto %d" % i,
          "subtarefa": "Fotos do inversor", "is_image": True, "is_text": False} for i in range(30)]


_S3_REAL = api.s3_get_url


class _Fila:
    """A fila das fotos de mentira: uma vez a cada `passo` segundos, como os 60 por minuto do servidor, e sem a vez no
    prazo de quem pede, nada (a regra do `fracttal_conta.vez_da_foto`)."""

    def __init__(self, passo):
        self.passo, self.prox, self.trava, self.dadas = passo, time.monotonic(), threading.Lock(), 0

    @contextlib.contextmanager
    def __call__(self, espera_s):
        with self.trava:
            agora = time.monotonic()
            vez = max(self.prox, agora)
            tem = vez - agora <= espera_s
            if tem:
                self.prox, self.dadas = vez + self.passo, self.dadas + 1
        if tem:
            time.sleep(max(0.0, vez - time.monotonic()))
        yield tem


@pytest.fixture
def os_de_30_fotos(cli, monkeypatch):  # noqa: F811
    _fracttal_da_os(monkeypatch, foto=_jpeg())
    monkeypatch.setattr(api, "get_os_subtarefa_anexos", lambda wid: [dict(a) for a in FOTOS])
    monkeypatch.setattr(api, "get_os_anexos", lambda wid: [])
    monkeypatch.setattr(api, "s3_get_url", _S3_REAL)       # o de verdade: o link guardado, o prazo e a vez da fila
    monkeypatch.setattr(api, "_s3_pedir_link", lambda name: "https://s3.exemplo.invalid/" + name)
    with api._LINKS_TRAVA:
        api._LINKS.clear()
    fila = _Fila(0.05)                                     # 30 fotos: ~1,5 s na fila
    monkeypatch.setattr(api, "_vez_da_foto", fila)
    monkeypatch.setattr(rotas_os_acoes, "PDF_ESPERA_S", 0.3)
    monkeypatch.setattr(rotas_os_acoes, "PDF_ESPERA_DE_NOVO_S", 0.2)
    rotas_os_acoes._PDFS.clear()
    cli.fila = fila
    yield cli
    for p in list(rotas_os_acoes._PDFS.values()):         # o que ficou montando por trás termina antes do teste seguinte
        p["pronto"].wait(10)
    rotas_os_acoes._PDFS.clear()


def _ate_ficar_pronto(cli, corpo, teto_s=10):  # noqa: F811
    respostas = []
    fim = time.monotonic() + teto_s
    while time.monotonic() < fim:
        r = cli.post("/os/api/os/pdf", json=corpo)
        respostas.append((r.status_code, r.get_json()))
        if r.status_code != 202:
            return respostas
        time.sleep(0.05)
    return respostas


def test_o_pedido_nao_espera_a_fila_inteira_e_o_pdf_sai_com_todas_as_fotos(os_de_30_fotos, monkeypatch):
    cli = os_de_30_fotos
    antes = time.monotonic()
    r = cli.post("/os/api/os/pdf", json={"folio": "9102"})
    assert time.monotonic() - antes < 1.2                 # o pedido responde sem esperar as 30 fotos da fila
    j = r.get_json()
    assert r.status_code == 202 and j["andando"] and j["total"] == 30 and 0 <= j["feitas"] < 30
    assert "de 30 fotos" in j["aviso"]
    respostas = _ate_ficar_pronto(cli, {"folio": "9102"})
    status, fim = respostas[-1]
    assert status == 200 and fim["ok"] and (fim["fotos"], fim["falhas"]) == (30, 0)
    assert all(s == 202 for s, _ in respostas[:-1])
    b = cli.get(fim["url"])
    assert b.status_code == 200 and b.data.startswith(b"%PDF")
    # entregue, o próximo clique monta de novo (a OS pode ter mudado), agora com os links guardados. Aqui não se mede o tempo
    # (os 0,3 s de cima não bastam para montar o PDF com o computador cheio, 24/12/2026)
    monkeypatch.setattr(rotas_os_acoes, "PDF_ESPERA_S", 10)
    r = cli.post("/os/api/os/pdf", json={"folio": "9102"})
    assert r.status_code == 200 and r.get_json()["falhas"] == 0


def test_a_foto_que_nao_tem_a_vez_no_prazo_da_fila_sai_dizendo_que_nao_veio(os_de_30_fotos, monkeypatch):
    monkeypatch.setattr(rotas_os_acoes, "PRAZO_FOTOS_S", 0.6)
    status, fim = _ate_ficar_pronto(os_de_30_fotos, {"folio": "9102"})[-1]
    assert status == 200 and fim["ok"] and 0 < fim["falhas"] < 30 and fim["fotos"] + fim["falhas"] == 30


def test_o_pdf_de_uma_pessoa_nao_e_entregue_a_outra(os_de_30_fotos):
    import base64
    cli = os_de_30_fotos
    assert cli.post("/os/api/os/pdf", json={"folio": "9102"}).status_code == 202
    outra = base64.urlsafe_b64encode(b'{"email":"outra@exemplo.invalid","exp":9999999999}').decode().rstrip("=")
    with cli.session_transaction() as s:
        s["jwt"] = "aaa.%s.sig" % outra
        s["conta"] = {"nome": "Outra Pessoa", "email": "outra@exemplo.invalid", "perfil": ""}
    r = cli.post("/os/api/os/pdf", json={"folio": "9102"})
    assert r.status_code == 202 and r.get_json()["feitas"] <= 30     # o dela, começado do zero (os links já guardados)
    status, fim = _ate_ficar_pronto(cli, {"folio": "9102"})[-1]
    assert status == 200 and fim["falhas"] == 0


def test_o_pdf_pronto_que_ninguem_buscou_vale_so_1_minuto(os_de_30_fotos, monkeypatch):
    """A pessoa que fechou a tela e voltou depois de mexer na OS não recebe o PDF velho: ele é montado de novo."""
    cli = os_de_30_fotos
    assert cli.post("/os/api/os/pdf", json={"folio": "9102"}).status_code == 202
    pdf = next(iter(rotas_os_acoes._PDFS.values()))
    assert pdf["pronto"].wait(10)
    monkeypatch.setattr(rotas_os_acoes, "_PDF_PRONTO_TTL", 0)
    monkeypatch.setattr(rotas_os_acoes, "PDF_ESPERA_S", 10)
    time.sleep(0.01)
    r = cli.post("/os/api/os/pdf", json={"folio": "9102"})
    assert r.status_code == 200 and next(iter(rotas_os_acoes._PDFS.values()), None) is not pdf


# A foto que falha no download ganha uma 2ª tentativa, com um link novo (21/12/2026). O caso: na prova no ar, a mesma OS
# saiu com 143 de 144 fotos na 1ª vez e com 144 na 2ª; a que faltou era uma imagem grande dos anexos da OS, que passou dos
# 30 s do download (`api.baixar_imagem`). Falha de rede é de momento: tentar de novo na hora resolve.

def _download_que_falha(monkeypatch, quantas_vezes):
    from test_oscreator_os_pdf import _jpeg as jpeg
    foto, pedidos = jpeg(), []

    def baixar(url):
        pedidos.append(url)
        if url.endswith("foto07.jpg") and sum(1 for u in pedidos if u.endswith("foto07.jpg")) <= quantas_vezes:
            raise api.FracttalError("Erro ao baixar a imagem: Read timed out. (read timeout=30)")
        return foto
    monkeypatch.setattr(api, "baixar_imagem", baixar)
    return pedidos


def test_a_foto_que_falha_no_download_tenta_de_novo_e_o_pdf_sai_completo(os_de_30_fotos, monkeypatch):
    pedidos = _download_que_falha(monkeypatch, quantas_vezes=1)
    status, fim = _ate_ficar_pronto(os_de_30_fotos, {"folio": "9102"})[-1]
    assert status == 200 and (fim["fotos"], fim["falhas"]) == (30, 0)
    assert sum(1 for u in pedidos if u.endswith("foto07.jpg")) == 2


def test_a_foto_que_falha_duas_vezes_sai_dizendo_que_nao_veio_sem_terceira_tentativa(os_de_30_fotos, monkeypatch):
    pedidos = _download_que_falha(monkeypatch, quantas_vezes=99)
    status, fim = _ate_ficar_pronto(os_de_30_fotos, {"folio": "9102"})[-1]
    assert status == 200 and (fim["fotos"], fim["falhas"]) == (29, 1)
    assert sum(1 for u in pedidos if u.endswith("foto07.jpg")) == 2   # duas tentativas, não um laço na fila das fotos
