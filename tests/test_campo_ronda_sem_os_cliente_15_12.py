"""A ronda SEM OS por regra do cliente (15/12/2026). A equipe que atende a Élis não tem conta no Fracttal da Grid, e o
App pedia a conexão para abrir a ronda (a supervisão da equipe: "Só preciso que eles façam as rondas"). O Levi liberou a
ronda sem OS para esse cliente, com as informações no banco, compactas, "mas que dê para abrir a foto". O App v424
grava a ronda no livro com a "Situação da OS" = "Sem OS (regra do cliente)", a "Referência das fotos" (20 hex) e o
rótulo de cada foto ("Fotos da ronda"); o Nexus:
- lê a situação como o domínio `sem_os_cliente` (não é "fora do domínio" na qualidade do fato);
- mostra a ronda como FEITA, sem a pendência "sem OS no Fracttal", com "sem OS (regra do cliente)" na coluna da OS;
- mostra as fotos no mesmo pedaço da OS (sujidade, vegetação e as demais por tipo), baixando do App pela rota assinada
  (HMAC da NEXUS_PESSOA_HMAC com o rótulo `nexus:campo:fotos-ronda`, 5 min); o endereço do App não sai para o navegador.
Sem a chave: sem foto e sem erro. Nomes e usinas de teste são inventados; banco falso."""
import hashlib
import hmac
import io
from urllib.parse import parse_qs, urlsplit

import pytest
from test_campo_visao import CHAVE, _aba, _dia, _ronda, banco  # noqa: F401  (fixture)
from test_dados_ronda_pt import _app as _app_fato
from test_dados_ronda_pt import _ronda as _ronda_fato

from nexus.campo import ronda_fotos, visao
from nexus.dados import dominios as DOM

REF = "0123456789abcdef0123"
ROTULOS = ("Sujidade dos módulos", "Altura da vegetação", "Sujidade da vala de drenagem", "Pragas", "Pragas (depois)",
           "Zona Z1", "Zona Z1 faixa F2")
SITUACAO = "Sem OS (regra do cliente)"


def _sem_os_do_cliente(dia, **kw):
    """A ronda como o App v424 grava a do cliente sem conta no Fracttal: sem OS, sem ID, com o ativo da usina."""
    return _ronda(dia, OS=None, **{"ID da OS no Fracttal": None, "Situação da OS": SITUACAO,
                                   "Referência das fotos": REF, "Fotos da ronda": " | ".join(ROTULOS), **kw})


@pytest.fixture
def com_cliente(banco):  # noqa: F811
    """O livro de rondas do `banco` com mais uma: a sem OS por regra do cliente, na Altair, 4 dias atrás."""
    # a do cliente primeiro: o banco falso tira o cabeçalho da 1ª linha, e as duas colunas novas vão no fim (v424)
    _aba(banco, "rondas_app_campo", "OS de ronda", [
        _sem_os_do_cliente(_dia(4)),
        _ronda(_dia(1), Falhas="ronda longa pendente; item sem foto de evidência"),
        _ronda(_dia(3), Falhas="ronda longa pendente"),
        _ronda(_dia(2), usina="Thopen - Brodowski 1 - SP", ativo="THPN-BWK100", OS=None,
               **{"Situação da OS": "Não criada — Fracttal: Conecte"})])
    visao.limpar()
    ronda_fotos.limpar()
    yield banco
    ronda_fotos.limpar()


class _Resposta:
    def __init__(self, status, corpo=b""):
        self.status_code, self.content = status, corpo

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def _jpeg() -> bytes:
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (1280, 1700), (90, 120, 60)).save(b, "JPEG")
    return b.getvalue()


@pytest.fixture
def app_falso(app, monkeypatch):
    """O App do outro lado: guarda cada endereço pedido e devolve a foto (ou o status combinado)."""
    import requests
    estado = {"pedidos": [], "status": 200, "corpo": _jpeg()}

    def get(url, timeout=None, headers=None):
        estado["pedidos"].append(url)
        return _Resposta(estado["status"], estado["corpo"] if estado["status"] == 200 else b"")
    monkeypatch.setattr(requests, "get", get)
    app.config["NEXUS_APP_RELATOS_URL"] = "https://app.exemplo.test/api/app/nexus/relatos"
    monkeypatch.setitem(ronda_fotos._APP, "base", "")
    monkeypatch.setitem(ronda_fotos._APP, "k", None)
    return estado


# ── domínio e fato ────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_situacao_do_cliente_e_um_dominio_e_nao_conta_como_fora():
    assert DOM.os_situacao(SITUACAO) == "sem_os_cliente" and "sem_os_cliente" in DOM.OS_SITUACAO
    assert DOM.os_situacao("sem os (regra do cliente) — aviso") == "sem_os_cliente"
    assert DOM.os_situacao("Não criada — conta desconectada") == "nao_criada"         # a falha segue falha
    app = _app_fato(OS=None, **{"ID da OS no Fracttal": None, "Situação da OS": SITUACAO,
                                "Referência das fotos": REF, "Fotos da ronda": " | ".join(ROTULOS)})
    d, linhas, oq = _ronda_fato([app])
    assert (d[0]["origem"], d[0]["os"], d[0]["os_situacao"]) == ("app_sem_os", None, "sem_os_cliente")
    # a qualidade do fato não conta a situação do cliente como "fora do domínio"
    import json

    import nexus.dados.fato_ronda as FR
    extra = json.loads(FR.qualidade_ronda(linhas, oq, "2026-12-15T12:00:00", "2026-12-15T12:00:00")["extra"])
    assert extra["os_situacao_fora"] == 0


# ── a tela: ronda feita, não pendência ─────────────────────────────────────────────────────────────────────────────
def test_a_ronda_do_cliente_e_feita_e_nao_pendencia_sem_os(com_cliente, logado):
    todas = visao.rondas().dados["todas"]
    r = next(x for x in todas if x["data"] == _dia(4))
    assert (r["sem_os"], r["sem_os_cliente"], r["os"]) == (False, True, None)
    assert r["pendencia"] == "" and "OS não criada" not in r["pend_obs"]
    assert (r["fotos_ref"], r["fotos_data"], r["fotos_rotulos"]) == (REF, _dia(4), ROTULOS)
    # a falha do Fracttal continua pendência, com o motivo
    nao = next(x for x in todas if x["data"] == _dia(2))
    assert nao["sem_os"] is True and nao["pendencia"] == "sem_os" and "fotos_ref" not in nao
    assert visao.motivo_sem_os(SITUACAO) == SITUACAO
    # a contagem "sem OS" do período não leva a do cliente
    d = visao.rondas().dados
    assert visao.painel_rondas(todas, d["cobertura"], 30, d["hoje"])["kpi"]["sem_os"] == 1
    pag = logado.get("/t/campo/rondas/usina/1").get_data(as_text=True)
    assert "sem OS (regra do cliente)" in pag
    det = logado.get(f"/t/campo/rondas/usina/1/ronda?data={_dia(4)}&ini=07:00").get_data(as_text=True)
    assert "sem OS (regra do cliente)" in det and "Sem OS no Fracttal" not in det
    assert f'data-fotos-url="/t/campo/rondas/app/{REF}/{_dia(4)}/fotos"' in det
    assert "as fotos ficam só no App" not in det


# ── as fotos, do App pela rota assinada ────────────────────────────────────────────────────────────────────────────
def test_as_fotos_da_ronda_sem_os_vem_do_app_assinadas_e_separadas(com_cliente, logado, app_falso):
    html = logado.get(f"/t/campo/rondas/app/{REF}/{_dia(4)}/fotos").get_data(as_text=True)
    # o mesmo pedaço da OS: sujidade, vegetação e as demais por tipo
    assert '<h3>Sujidade dos módulos <span class="mudo">1</span></h3>' in html
    assert '<h3>Vegetação <span class="mudo">1</span></h3>' in html
    assert '<h3>Vala de drenagem <span class="mudo">1</span></h3>' in html
    assert '<h3>Pragas, dejetos e módulos trincados <span class="mudo">2</span></h3>' in html
    assert '<h3>Zonas percorridas <span class="mudo">2</span></h3>' in html
    assert f"/t/campo/rondas/app/{REF}/{_dia(4)}/foto/0?v=" in html and "app.exemplo.test" not in html
    assert "assinatura" not in html
    # o `preparar` (na hora nos testes) já baixou as 7, uma vez cada
    assert len(app_falso["pedidos"]) == len(ROTULOS)
    u = urlsplit(app_falso["pedidos"][0])
    assert (u.scheme, u.netloc, u.path) == ("https", "app.exemplo.test", "/api/rondas/foto-nexus")
    q = {k: v[0] for k, v in parse_qs(u.query).items()}
    k = hmac.new(CHAVE.encode("utf-8"), b"nexus:campo:fotos-ronda", hashlib.sha256).digest()
    msg = f"{q['ref']}|{q['data']}|{q['i']}|{q['ts']}".encode("utf-8")
    assert (q["ref"], q["data"]) == (REF, _dia(4))
    assert q["assinatura"] == hmac.new(k, msg, hashlib.sha256).hexdigest()
    import time
    assert abs(time.time() - int(q["ts"])) <= 300
    # a foto: a de tela, a miniatura e a original saem da cópia, sem pedir de novo ao App
    antes = len(app_falso["pedidos"])
    r = logado.get(f"/t/campo/rondas/app/{REF}/{_dia(4)}/foto/1")
    assert r.status_code == 200 and r.mimetype == "image/jpeg"
    assert logado.get(f"/t/campo/rondas/app/{REF}/{_dia(4)}/foto/1?mini=1").status_code == 200
    assert logado.get(f"/t/campo/rondas/app/{REF}/{_dia(4)}/foto/1?original=1").data == app_falso["corpo"]
    assert len(app_falso["pedidos"]) == antes
    assert logado.get(f"/t/campo/rondas/app/{REF}/{_dia(4)}/foto/7").status_code == 404     # só há 7 (0 a 6)


def test_a_rota_so_abre_ronda_conhecida_e_o_app_fora_nao_quebra(com_cliente, logado, app_falso):
    # referência ou dia que nenhuma ronda lida tem: 404, e nada é pedido ao App
    assert logado.get(f"/t/campo/rondas/app/{'f' * 20}/{_dia(4)}/fotos").status_code == 404
    assert logado.get(f"/t/campo/rondas/app/{REF}/{_dia(5)}/foto/0").status_code == 404
    assert app_falso["pedidos"] == []
    # o App sem a foto: 404; o App recusando: 502 (a grade pede de novo), nunca 500
    app_falso["status"] = 404
    assert logado.get(f"/t/campo/rondas/app/{REF}/{_dia(4)}/foto/2").status_code == 404
    app_falso["status"] = 401
    assert logado.get(f"/t/campo/rondas/app/{REF}/{_dia(4)}/foto/3").status_code == 502
    # a png que o App devolve sai como png
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (40, 40), (1, 2, 3)).save(b, "PNG")
    app_falso.update(status=200, corpo=b.getvalue())
    r = logado.get(f"/t/campo/rondas/app/{REF}/{_dia(4)}/foto/4?original=1")
    assert r.status_code == 200 and r.mimetype == "image/png"


def test_sem_a_chave_nao_ha_foto_nem_erro(com_cliente, logado, app_falso, app):
    app.config["NEXUS_PESSOA_HMAC"] = ""
    r = logado.get(f"/t/campo/rondas/app/{REF}/{_dia(4)}/fotos")
    assert r.status_code == 200 and "as fotos ficam no App" in r.get_data(as_text=True)
    assert logado.get(f"/t/campo/rondas/app/{REF}/{_dia(4)}/foto/0").status_code == 404
    assert app_falso["pedidos"] == []


def test_a_ronda_com_os_segue_pelo_fracttal(com_cliente, logado):
    """A referência das fotos só vale para a ronda SEM OS: a com OS tem as fotos no Fracttal."""
    _aba(com_cliente, "rondas_app_campo", "OS de ronda", [
        _ronda(_dia(1), **{"Referência das fotos": REF, "Fotos da ronda": "Sujidade dos módulos"})])
    visao.limpar()
    r = visao.rondas().dados["todas"][0]
    assert r["os"] == "500" and "fotos_ref" not in r and r["sem_os_cliente"] is False
    det = logado.get(f"/t/campo/rondas/usina/1/ronda?os=500&data={_dia(1)}").get_data(as_text=True)
    assert 'data-fotos-url="/t/campo/rondas/os/500/fotos"' in det and "/rondas/app/" not in det


def test_rotulo_vazio_no_meio_nao_desloca_o_indice():
    r = visao._fotos_do_app({"Referência das fotos": REF.upper(), "Data": "2026-12-15",
                             "Fotos da ronda": "Sujidade dos módulos |  | Zona Z1"})
    assert r == {"fotos_ref": REF, "fotos_data": "2026-12-15",
                 "fotos_rotulos": ("Sujidade dos módulos", "Foto 2", "Zona Z1")}
    assert visao._fotos_do_app({"Referência das fotos": "nao-e-hex", "Data": "2026-12-15", "Fotos da ronda": "A"}) == {}
    assert visao._fotos_do_app({"Referência das fotos": REF, "Data": "2026-12-15", "Fotos da ronda": ""}) == {}
