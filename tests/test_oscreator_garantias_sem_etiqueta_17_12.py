"""As OS de acompanhamento no nome de quem está logado sem a etiqueta CHAMADOS (17/12/2026).

O caso: a analista de chamados tinha 15 OS "Acompanhamento de chamado" no nome dela, e oito (as de 30/11) não apareciam em
Garantias: o quadro lê só as OS com a etiqueta CHAMADOS, e essas foram criadas sem ela. Levi: "pode ter um KPI mostrando ali
em garantias as OS que estão no nome da [analista] assim chamadas. Ela abre o histórico, já vem filtrado, e ela coloca a
etiqueta chamados [...] E aí vai aparecer para ela nas garantias."
- a regra (`acomp_web.falta_etiqueta`): título "Acompanhamento de chamado" + tarefa Administrativa (o mesmo do quadro), em
  processo ou em verificação, sem a etiqueta CHAMADOS;
- o número (`/os/api/acomp/sem_etiqueta`), pela MESMA leitura do Histórico (Atribuídas a mim, a janela do quadro, os dois
  status abertos): o clique abre o que já foi lido;
- o Histórico com `sem_etiqueta=1` em Atribuídas a mim mostra só essas, com o aviso e o "Ver todas".
Fracttal FALSO (nada vai à rede); nomes e números de mentira (o repositório é público)."""
import sys

import pytest

from nexus.torres.oscreator import ponte

if ponte.RAIZ_CLONE not in sys.path:
    sys.path.append(ponte.RAIZ_CLONE)

import api  # noqa: E402 — o api.py do clone
from os_web import acomp_web as aw, criar_app, rotas, rotas_acomp  # noqa: E402

JWT = "aaa.eyJlbWFpbCI6InRlc3RlQGV4ZW1wbG8uaW52YWxpZCIsImV4cCI6OTk5OTk5OTk5OX0.sig"   # de mentira
CHAMADOS = {"id": 5, "nome": "CHAMADOS"}
OUTRA = {"id": 6, "nome": "PERFORMANCE"}


def _os(folio, *, etiquetas=(), status_id=1, desc="Acompanhamento de chamado Marca", tarefa="Administrativa"):
    return {"id": 800 + folio % 100, "folio": str(folio), "cliente": "Cliente Teste", "usina": "Usina Teste",
            "tipo": "Inversor", "ativo": "Inversor 1.1", "descricao": desc, "tipo_tarefa": tarefa,
            "etiquetas": [dict(e) for e in etiquetas], "status_id": status_id, "status": api.WO_STATUS.get(status_id),
            "data": "2026-11-30T10:00:00", "atribuido_a": "Analista Teste", "id_atribuido": 900001}


LINHAS = [_os(9101), _os(9102, etiquetas=[OUTRA]), _os(9103, etiquetas=[CHAMADOS]),
          _os(9104, status_id=2), _os(9105, status_id=3), _os(9106, status_id=4),
          _os(9107, desc="Troca de fusível", tarefa="Corretiva")]


# ══ a regra ══════════════════════════════════════════════════════════════════════════════════════════════════════════
@pytest.mark.parametrize("linha, falta", [
    (_os(1), True),
    (_os(1, etiquetas=[OUTRA]), True),
    (_os(1, status_id=2), True),                                            # em verificação: ainda é do quadro
    (_os(1, etiquetas=[CHAMADOS]), False),
    (_os(1, etiquetas=[{"id": None, "nome": " chamados "}]), False),         # o nome sem caixa e sem espaço
    (_os(1, status_id=3), False),                                           # concluída e cancelada: nada a fazer
    (_os(1, status_id=4), False),
    (_os(1, desc="Troca de fusível", tarefa="Corretiva"), False),
    (_os(1, tarefa="Corretiva"), False),                                    # o título sozinho não basta
])
def test_a_regra_da_os_sem_a_etiqueta(linha, falta):
    assert aw.falta_etiqueta(linha) is falta


# ══ o número de Garantias ════════════════════════════════════════════════════════════════════════════════════════════
@pytest.fixture
def cli():
    with rotas._MEMO_LOCK:
        rotas._MEMO.clear()
    c = criar_app(segredo="teste", testing=True).test_client()
    with c.session_transaction() as s:
        s["jwt"] = JWT
        s["conta"] = {"nome": "Pessoa Teste", "email": "teste@exemplo.invalid", "perfil": ""}
    yield c
    with rotas._MEMO_LOCK:
        rotas._MEMO.clear()


def test_o_numero_conta_as_os_no_meu_nome_sem_a_etiqueta(cli, monkeypatch):
    pedidos = []

    def ler(modo, id_account, id_label, de, ate, status_ids, **k):
        pedidos.append((modo, id_account, id_label, de, ate, list(status_ids)))
        return object(), [dict(x) for x in LINHAS], {}, None
    monkeypatch.setattr(rotas, "ler_lista", ler)
    j = cli.get("/os/api/acomp/sem_etiqueta").get_json()
    assert j["ok"] and j["n"] == 3 and j["folios"] == ["9101", "9102", "9104"]
    (modo, conta, etq, de, ate, status), = pedidos
    assert (modo, conta, etq, status) == ("atribuidas", None, None, [1, 2])
    # o link abre o Histórico com a MESMA leitura (a mesma visão, o mesmo período e os mesmos status) e o filtro
    for parte in ("/os/historico?", "modo=atribuidas", "de=" + de, "ate=" + ate, "status=Em+Processo",
                  "status=Em+Verifica%C3%A7%C3%A3o", "sem_etiqueta=1"):
        assert parte in j["url"]


def test_sem_a_leitura_o_numero_nao_sai(cli, monkeypatch):
    monkeypatch.setattr(rotas, "ler_lista", lambda *a, **k: (None, [], {}, "o Fracttal não respondeu"))
    j = cli.get("/os/api/acomp/sem_etiqueta").get_json()
    assert j["ok"] is False and "n" not in j


def test_o_quadro_tem_o_lugar_do_numero_escondido(cli, monkeypatch):
    monkeypatch.setattr(rotas_acomp, "_montar", lambda forcar=False: {
        "q": aw.montar_quadro([], {}, {}, aw.agora_brt()), "d": {"quando": ""}, "erro": None, "erro_obs": "",
        "por_tras": False})
    h = cli.get("/os/chamados/acompanhamento").get_data(as_text=True)
    assert "data-sem-etiqueta" in h and 'href="/os/api/acomp/sem_etiqueta"' not in h
    lugar = h.split("data-sem-etiqueta", 1)[1].split(">", 1)[0]
    assert "hidden" in lugar


# ══ o Histórico filtrado ═════════════════════════════════════════════════════════════════════════════════════════════
@pytest.fixture
def hist(monkeypatch, cli):
    import requests

    def sem_rede(*a, **k):
        raise AssertionError("o teste tentou ir à rede")
    monkeypatch.setattr(requests.Session, "request", sem_rede)
    monkeypatch.setattr(api, "ler_pessoal", lambda *a, **k: [])
    monkeypatch.setattr(api, "get_labels", lambda *a, **k: [{"id": 5, "description": "CHAMADOS"}])
    monkeypatch.setattr(api, "get_pessoas_contas", lambda *a, **k: {"pessoas": [], "eu": 11})
    monkeypatch.setattr(api, "_code_to_loc", lambda *a, **k: {})
    monkeypatch.setattr(api, "_read_asset_cache", lambda *a, **k: [])
    monkeypatch.setattr(api, "load_assets_cached", lambda *a, **k: [])
    monkeypatch.setattr(api, "list_minhas_os", lambda *a, **k: [dict(x) for x in LINHAS])
    return cli


PERIODO = "de=2026-01-01&ate=2026-12-17"


def _folios(h):
    corpo = h.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    return [f for f in ("9101", "9102", "9103", "9104", "9105", "9106", "9107") if ">%s<" % f in corpo]


def test_o_historico_filtrado_mostra_so_as_sem_etiqueta(hist):
    h = hist.get("/os/historico?modo=atribuidas&sem_etiqueta=1&" + PERIODO).get_data(as_text=True)
    assert _folios(h) == ["9101", "9102", "9104"]
    assert "data-aviso-sem-etiqueta" in h and "sem a etiqueta CHAMADOS" in h
    assert '<input type="hidden" name="sem_etiqueta" value="1">' in h      # o Atualizar e os 10 min mantêm o filtro
    assert "Ver todas" in h


def test_sem_o_filtro_o_historico_segue_inteiro(hist):
    h = hist.get("/os/historico?modo=atribuidas&" + PERIODO).get_data(as_text=True)
    assert len(_folios(h)) == 7 and "data-aviso-sem-etiqueta" not in h


def test_o_filtro_so_vale_em_atribuidas_a_mim(hist):
    h = hist.get("/os/historico?modo=criadas&sem_etiqueta=1&" + PERIODO).get_data(as_text=True)
    assert len(_folios(h)) == 7 and "data-aviso-sem-etiqueta" not in h and 'name="sem_etiqueta"' not in h
