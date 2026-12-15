"""A fila das fotos e o link guardado (15/12/2026). Uma pessoa do PCM esperou 300 s para criar uma OS, e ela falhou. No
Raio-X, às 9 h, o Nexus tinha mandado 639 pedidos num minuto ao Fracttal (a cota da empresa é 200); nas horas de dezembro
com pico acima da cota, as rotas das fotos (a lista de anexos do card e o PDF da OS) foram a maior origem em 18 de 29: um
`companies.s3_object_get` por foto, 8 de uma vez, como clique (2 s de espera no máximo). As provas:
- o porteiro (`casca/fracttal_conta.py`) segura as fotos em 60 por minuto, sem recusar nenhuma pelo envio comum, e quem
  pode ficar sem o link (`vez_da_foto` com prazo) não pede nada sem a vez;
- o link pedido fica guardado (`api.s3_get_url`): a lista, o PDF e o card de novo não pedem a mesma foto duas vezes;
- a lista de anexos, o PDF e a foto da galeria pedem dentro do prazo deles; a foto sem a vez vai com o link que renova,
  e a rota que renova responde 429 na hora ao <img> (a galeria tenta de novo sozinha).
Nada sai da máquina: o Fracttal é de mentira. Números e caminhos inventados."""
import contextlib
import sys
import time
from pathlib import Path

import pytest
from test_casca_porteiro import _API, _RPC, _Fracttal, _linha, _sessao, relogio  # noqa: F401  (fixture)
from test_oscreator_os_pdf import _fracttal_da_os, _jpeg, cli  # noqa: F401  (fixture)

from nexus.casca import fracttal_conta as C
from nexus.torres.oscreator import ponte

if ponte.RAIZ_CLONE not in sys.path:
    sys.path.append(ponte.RAIZ_CLONE)

import api  # noqa: E402 — o api.py do clone
from os_web import os_acoes_web as regra  # noqa: E402
from os_web import rotas_os_acoes  # noqa: E402

_LISTA = "/os/api/os/<n>/anexos-lista"
_S3 = "companies.s3_object_get"


def _link(s, n=1):
    """`n` pedidos do link de uma foto, como o `api.s3_get_url` manda (o RPC com o método do S3)."""
    for _ in range(n):
        corpo = [{"id": "1", "jsonrpc": "2.0", "method": _S3, "params": {"name": ".ot/9301/a.jpg"}}]
        assert s.post(_RPC, json=corpo).status_code == 200


# ── o porteiro ───────────────────────────────────────────────────────────────────────────────────────────────────────
def test_os_numeros_da_fila_das_fotos():
    # 60 dos 150 do Nexus para os links das fotos; a foto pelo envio comum espera no máximo 5 s (prende pouco a vaga do OS
    # Creator) e segue
    assert C.TETO_FOTOS_POR_MINUTO == 60 < C.TETO_POR_MINUTO
    assert C.METODOS_DE_FOTO == {_S3} and C.ESPERA_FOTO_MAX_S == 5


def test_a_foto_pelo_envio_espera_ate_5_s_e_segue(relogio):
    f = _Fracttal(relogio)
    s = _sessao(f)
    t0 = relogio.t
    with C.origem(_LISTA):
        _link(s, 60)                                            # 60 links no minuto: o teto das fotos
    assert relogio.esperas == []
    with C.origem("/os/api/solic/criar"):                       # o clique não espera as fotos: o Nexus está em 60 de 150
        assert s.get(_API).status_code == 200
    assert relogio.esperas == []
    with C.origem(_LISTA):
        _link(s)                                                # o 61º espera os 5 s dele e sai: nunca é recusado
    assert relogio.t - t0 == pytest.approx(C.ESPERA_FOTO_MAX_S)
    assert len(f.chegadas) == 62
    assert _linha(_LISTA, _S3)["esperas_qtd"] == 1 and _linha(_LISTA, _S3)["pedidos_qtd"] == 61
    assert C.estado()["fotos_ultimo_minuto"] == 61 and C.estado()["ultimo_minuto"]["todos"] == 62


def test_a_foto_que_pode_ficar_sem_o_link_nao_sai_sem_a_vez(relogio):
    f = _Fracttal(relogio)
    s = _sessao(f)
    t0 = relogio.t
    with C.origem(_LISTA):
        _link(s, 60)
        with C.vez_da_foto(0) as tem_vez:                       # prazo 0: só confere, e não há vaga
            assert tem_vez is False
        assert relogio.esperas == []
        with C.vez_da_foto(3) as tem_vez:                       # espera os 3 s do prazo, e nada
            assert tem_vez is False
        assert relogio.t - t0 == pytest.approx(3)
        assert C.estado()["fotos_ultimo_minuto"] == 60 and len(f.chegadas) == 60     # nada entrou nem saiu
        # com um prazo que alcança a vaga: espera os 60 de t0 saírem da janela, e o pedido de dentro conta uma vez só
        with C.vez_da_foto(60) as tem_vez:
            assert tem_vez is True
            _link(s)
    assert relogio.t - t0 == pytest.approx(60)
    assert len(f.chegadas) == 61 and C.estado()["fotos_ultimo_minuto"] == 1 and C.estado()["ultimo_minuto"]["todos"] == 1
    assert _linha(_LISTA, _S3)["pedidos_qtd"] == 61 and _linha(_LISTA, _S3)["esperas_qtd"] == 1


def test_sem_o_gancho_a_vez_da_foto_e_dada():
    # o PC e os testes sem o gancho: não há porteiro, e a lista pede como sempre
    with C.vez_da_foto(0) as tem_vez:
        assert tem_vez is True


def test_o_link_sem_a_vez_nao_chega_ao_porteiro(relogio, monkeypatch):
    # de ponta a ponta: o `api.s3_get_url` dentro do prazo, com a fila cheia, nem chega ao envio
    monkeypatch.setattr(api, "_rpc_headers", lambda: {})
    s = _sessao(_Fracttal(relogio))
    with C.origem(_LISTA):
        _link(s, 60)
        with api.prazo_dos_links(0):
            assert api.s3_get_url(".ot/9301/b.jpg") is None
    assert C.estado()["fotos_ultimo_minuto"] == 60 and relogio.esperas == []


# ── o link guardado ──────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_link_fica_guardado_e_o_que_falha_e_esquecido(monkeypatch):
    pedidos = []
    monkeypatch.setattr(api, "_s3_pedir_link", lambda name: pedidos.append(name) or "https://s3.exemplo.invalid/" + name)
    # o link vale 24 h (medido pelo App de Campo); guardado bem menos que isso
    assert 0 < api.LINK_GUARDADO_S <= 6 * 3600
    assert api.s3_get_url(".ot/1/a.jpg") == api.s3_get_url(".ot/1/a.jpg") == "https://s3.exemplo.invalid/.ot/1/a.jpg"
    assert pedidos == [".ot/1/a.jpg"]
    api.esquecer_link(".ot/1/a.jpg")                            # o link que falhou ao baixar: o próximo pede um novo
    api.s3_get_url(".ot/1/a.jpg")
    assert pedidos == [".ot/1/a.jpg"] * 2
    monkeypatch.setattr(api, "LINK_GUARDADO_S", 0)              # vencido o tempo de guarda, pede de novo
    api.s3_get_url(".ot/1/a.jpg")
    assert len(pedidos) == 3
    # o que falhou (None) não fica guardado
    monkeypatch.setattr(api, "LINK_GUARDADO_S", 3600)
    monkeypatch.setattr(api, "_s3_pedir_link", lambda name: pedidos.append(name) and None)
    assert api.s3_get_url(".ot/1/b.jpg") is None and api.s3_get_url(".ot/1/b.jpg") is None
    assert pedidos[-2:] == [".ot/1/b.jpg"] * 2


def test_a_guarda_tem_teto(monkeypatch):
    monkeypatch.setattr(api, "LINKS_GUARDADOS_MAX", 2)
    pedidos = []
    monkeypatch.setattr(api, "_s3_pedir_link", lambda name: pedidos.append(name) or "https://s3.exemplo.invalid/" + name)
    for nome in ("a", "b", "c", "b", "a"):
        api.s3_get_url(nome)
    assert pedidos == ["a", "b", "c", "a"]                       # o "a", o mais velho, saiu quando o "c" entrou


def test_dentro_do_prazo_sem_a_vez_nao_pede(monkeypatch):
    pedidos, prazos = [], []
    monkeypatch.setattr(api, "_s3_pedir_link", lambda name: pedidos.append(name) or "https://s3.exemplo.invalid/x")

    def vez_da_foto(espera):
        prazos.append(espera)
        return contextlib.nullcontext(False)
    monkeypatch.setattr(api, "_vez_da_foto", vez_da_foto)
    with api.prazo_dos_links(20):
        assert api.s3_get_url("a.jpg") is None
    assert pedidos == [] and len(prazos) == 1 and 19 < prazos[0] <= 20
    # fora do prazo é o envio comum (o porteiro segura no envio), e o link fica guardado: dentro do prazo, nem pede a vez
    assert api.s3_get_url("a.jpg")
    with api.prazo_dos_links(0):
        assert api.s3_get_url("a.jpg")
    assert pedidos == ["a.jpg"] and len(prazos) == 1


# ── a lista, o PDF e a galeria ───────────────────────────────────────────────────────────────────────────────────────
def test_a_lista_manda_a_foto_sem_a_vez_com_o_link_que_renova(monkeypatch):
    itens = [{"id_work_order_task": 7, "id_work_orders_tasks_form_items": 9, "description": "Foto do inversor",
              "num_attachments": 3}]
    monkeypatch.setattr(api, "_leitura_da_os", lambda metodo, wid, params: itens)
    monkeypatch.setattr(api, "_rpc_call", lambda metodo, params, **kw: {"data": [
        {"type": 1, "value": ".ot/9301/a%d.jpg" % k, "description": ""} for k in range(3)]})
    monkeypatch.setattr(api, "_s3_pedir_link", lambda name: "https://s3.exemplo.invalid/" + name)
    dadas, prazos = iter([True, False, True]), []

    def vez_da_foto(espera):
        prazos.append(espera)
        return contextlib.nullcontext(next(dadas))
    monkeypatch.setattr(api, "_vez_da_foto", vez_da_foto)
    anexos = api.get_os_subtarefa_anexos(9301)
    assert sorted(bool(a["url"]) for a in anexos) == [False, True, True]
    assert len(prazos) == 3 and all(0 <= p <= api.PRAZO_DOS_LINKS_S for p in prazos)
    sem = next(a for a in anexos if not a["url"])
    foto = next(x for x in regra.itens_subtarefas(anexos, 9301) if x["nome"] == sem["nome"])
    assert foto["tipo"] == "imagem" and foto["url"].startswith("/os/api/os/9301/anexo?value=") and \
        foto["url"].endswith("&abrir=1")


def test_o_pdf_pede_os_links_dentro_do_prazo_das_fotos(cli, monkeypatch):  # noqa: F811
    _fracttal_da_os(monkeypatch, foto=_jpeg())
    prazos = []
    real = rotas_os_acoes._baixar_anexo

    def baixar(item):
        prazos.append(api._PRAZO_DOS_LINKS.get())
        return real(item)
    monkeypatch.setattr(rotas_os_acoes, "_baixar_anexo", baixar)
    antes = time.monotonic()
    r = cli.post("/os/api/os/pdf", json={"folio": "9102"})
    assert r.status_code == 200 and r.get_json()["ok"]
    assert prazos and all(p is not None and antes < p <= antes + rotas_os_acoes.PRAZO_FOTOS_S + 5 for p in prazos)


def test_o_pdf_esquece_o_link_que_falhou_antes_de_renovar(monkeypatch):
    esquecidos = []
    monkeypatch.setattr(api, "esquecer_link", esquecidos.append)
    monkeypatch.setattr(api, "baixar_imagem", lambda url: (_ for _ in ()).throw(api.FracttalError("HTTP 403"))
                        if "velho" in url else b"foto")
    monkeypatch.setattr(api, "s3_get_url", lambda name: "https://s3.exemplo.invalid/novo")
    assert rotas_os_acoes._baixar_anexo({"url": "https://s3.exemplo.invalid/velho", "value": ".ot/1/a.jpg"}) == b"foto"
    assert esquecidos == [".ot/1/a.jpg"]


def test_a_foto_da_galeria_sem_a_vez_volta_429_na_hora(cli, monkeypatch):  # noqa: F811
    prazos = []

    def vez_da_foto(espera):
        prazos.append(espera)
        return contextlib.nullcontext(False)
    monkeypatch.setattr(api, "_vez_da_foto", vez_da_foto)
    monkeypatch.setattr(api, "_s3_pedir_link", lambda name: pytest.fail("pediu o link sem a vez"))
    url = "/os/api/os/9202/anexo?value=.ot/9202/foto.jpg&nome=foto.jpg&abrir=1"
    r = cli.get(url, headers={"Sec-Fetch-Dest": "image"})
    assert r.status_code == 429 and r.headers["Retry-After"] == "5" and prazos == [0]
    # o Abrir do clique (a aba, não o <img>) espera a vez pelo envio comum e mostra a foto
    monkeypatch.setattr(api, "_s3_pedir_link", lambda name: "https://s3.exemplo.invalid/foto")
    monkeypatch.setattr(api, "baixar_imagem", lambda u: b"\xff\xd8foto")
    r = cli.get(url, headers={"Sec-Fetch-Dest": "document"})
    assert r.status_code == 200 and r.data == b"\xff\xd8foto" and prazos == [0]
    # e o <img> da mesma foto, com o link já guardado, nem pede a vez
    r = cli.get(url + "&fila=1", headers={"Sec-Fetch-Dest": "image"})
    assert r.status_code == 200 and prazos == [0]


def test_a_galeria_tenta_de_novo_a_foto_na_fila():
    texto = (Path(ponte.RAIZ_CLONE) / "os_web" / "static" / "os_acoes.js").read_text(encoding="utf-8")
    assert "FILA_TENTATIVAS" in texto and "abrir=1" in texto and "na fila das fotos do Fracttal" in texto
