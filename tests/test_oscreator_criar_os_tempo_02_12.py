"""O Tempo estimado da tarefa no Criar OS do zero (02/12/2026, Levi: "Tempo estimado da tarefa em criar OS do zero no OS
Creator ao lado da data programada!"). O campo é o HH:mm da Fila do PCM, ao lado da Data programada; sem mexer, a OS nasce
com o de sempre do `create_os_rpc` (10 min, a janela de 20); com ele, cada OS (ou cada tarefa da agrupada) nasce com o
tempo escolhido. O Fracttal é de mentira; ativos e pessoas inventados."""
import re
import sys

import pytest
from test_oscreator_solic_pcm import WEB, cli  # noqa: F401 — `cli` é a fixture do clone com os dublês

from nexus.torres.oscreator import ponte

if ponte.RAIZ_CLONE not in sys.path:
    sys.path.append(ponte.RAIZ_CLONE)

import api  # noqa: E402 — o api.py do clone
import os_criar  # noqa: E402
import os_juntar  # noqa: E402
from os_web import tradicional_web as trad  # noqa: E402

ATIVOS = [{"id": 11, "code": "TST-INV11", "description": "Inversor 1.1", "usina": "Usina Teste 1", "cliente": "Cliente X",
           "tipo": "Inversor"},
          {"id": 12, "code": "TST-INV12", "description": "Inversor 1.2", "usina": "Usina Teste 1", "cliente": "Cliente X",
           "tipo": "Inversor"}]


def _corpo(**mais):
    c = {"ativos": [11], "desc": "Troca de ventoinha", "subs": ["Trocar"], "tipo": {"id_main": 1, "desc_main": "Corretiva"},
         "responsavel": {"id_personnel": 7, "name": "Pessoa Teste"}, "prog": "2026-12-03T08:00"}
    c.update(mais)
    return c


def test_a_tela_tem_o_tempo_ao_lado_da_data_programada(cli):
    h = cli.get("/os/tradicional").get_data(as_text=True)
    linha = h.split('<div class="trad-linha3">', 1)[1].split('<div class="os-rodape">', 1)[0]
    assert linha.index('id="dt_exec"') < linha.index('id="tempo_est"') < linha.index('id="ospai_in"')
    assert 'data-tempo-padrao="%d"' % api.DURACAO_OS_AVULSA in h
    js = (WEB / "static" / "tradicional.js").read_text(encoding="utf-8")
    assert "duracao: tempoMin !== TEMPO_PADRAO ? tempoMin * 60 : null" in js and "tempoMin = TEMPO_PADRAO;" in js


@pytest.mark.parametrize("dur, esperado, erro", [
    (None, None, ""), ("", None, ""), (5400, 5400, ""), ("1800", 1800, ""),
    (30, None, trad.ERRO_TEMPO), (24 * 3600, None, trad.ERRO_TEMPO), ("1h", None, trad.ERRO_TEMPO)])
def test_o_tempo_vai_ao_motor_nos_dois_jeitos(dur, esperado, erro):
    modo, _args, kw, e = trad.montar_payload(_corpo(duracao=dur), ATIVOS)
    assert e == erro
    if not erro:
        assert modo == "bulk" and kw["duracao"] == esperado
        modo, _args, kw, e = trad.montar_payload(_corpo(duracao=dur, ativos=[11, 12], agrupar=True), ATIVOS)
        assert modo == "agrupada" and kw["duracao"] == esperado


def test_cada_os_e_cada_tarefa_nasce_com_o_tempo(monkeypatch):
    enviados = []

    def criar(asset, desc, task_type, subs, **k):
        enviados.append((asset["id"], k.get("duracao")))
        return {"id_task": 900 + len(enviados), "duracao": k.get("duracao") or api.DURACAO_OS_AVULSA}
    monkeypatch.setattr(api, "create_os_rpc", criar)
    monkeypatch.setattr(os_juntar, "uma_os_por_tarefa", lambda *a, **k: None)
    monkeypatch.setattr(api, "_anexa_imagens_bulk", lambda *a, **k: None)
    os_criar.create_work_orders_bulk(ATIVOS, "T", "Corretiva", ["s"], duracao=5400)
    assert enviados == [(11, 5400), (12, 5400)]
    enviados.clear()
    juntou = []
    monkeypatch.setattr(os_juntar, "juntar_em_os", lambda ids, dur, *a, **k: juntou.append(dict(dur)) or {"ok": True})
    monkeypatch.setattr(os_juntar, "da_os", lambda jun: {"id_work_order": 1, "wo_folio": 10})
    os_criar.create_work_orders_agrupada(ATIVOS, "T", "Corretiva", ["s"], id_responsible=7, duracao=1800)
    assert enviados == [(11, 1800), (12, 1800)] and juntou and set(juntou[0].values()) == {1800}
    # sem o tempo, o de sempre (o create_os_rpc recebe None)
    enviados.clear()
    os_criar.create_work_orders_bulk(ATIVOS[:1], "T", "Corretiva", ["s"])
    assert enviados == [(11, None)]


def test_o_create_os_rpc_usa_o_tempo_na_duracao_e_na_janela(monkeypatch):
    enviado = []

    class _Pedido(Exception):
        pass

    def post(url, headers=None, json=None, timeout=None):
        enviado.append(json)
        raise _Pedido()
    monkeypatch.setattr(api.requests, "post", post)
    monkeypatch.setattr(api, "_rpc_headers", lambda: {})
    import datetime as dt
    prog = dt.datetime(2026, 12, 3, 11, 0, tzinfo=dt.timezone.utc)
    with pytest.raises(_Pedido):
        api.create_os_rpc({"id": 11, "code": "TST-INV11"}, "T", "Corretiva", [], prog_date=prog, duracao=5400)
    p = enviado[0][0]["params"]
    assert p["duration"] == 5400 and re.search(r"12:30:00", str(p)), "a janela termina 1h30 depois da programada"
