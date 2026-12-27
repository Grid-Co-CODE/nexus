"""As Rondas no Nexus Pocket (27/12/2026): o JSON do celular (`nexus/pocket/rondas.py`) e as rotas dele
(`torres/campo/rondas_pocket_tela.py`), sobre as contas da tela Rondas. Banco falso, nomes inventados, nenhum pedido ao
Fracttal nem ao App."""
import json

import pytest
from test_campo_fatos_nas_telas import _avulsa
from test_campo_ronda_sem_os_cliente_15_12 import REF, ROTULOS, _sem_os_do_cliente, app_falso  # noqa: F401  (fixture)
from test_campo_visao import _aba, _dia, _ronda, banco  # noqa: F401  (fixture)
from test_setor_telas import ANA, CAIO, DADOS, _como, _sem_copias, setores  # noqa: F401  (fixtures)

from nexus.campo import aprovacao, nota_fracttal, ronda_checklist, ronda_fotos, visao
from nexus.pocket import rondas as RP

RAIZ = "/t/campo/rondas/pocket"


@pytest.fixture(autouse=True)
def _sem_leitura_por_tras(monkeypatch):
    monkeypatch.setattr(ronda_checklist, "pedir_releitura", lambda app=None: None)
    monkeypatch.setattr(aprovacao, "_pedir_releitura", lambda: None)
    ronda_fotos.limpar()
    yield
    ronda_fotos.limpar()


@pytest.fixture
def livro(banco):  # noqa: F811
    """Altair (1): ontem com a OS 500, há 3 dias com a 501 (6 min), há 4 sem OS por regra do cliente e há 100 dias.
    Brodowski 1 (2): há 2 dias com a OS "Não criada" e uma avulsa há 5. Coração 1 (3): nunca."""
    _aba(banco, "rondas_app_campo", "OS de ronda", [
        _sem_os_do_cliente(_dia(4)),
        _ronda(_dia(1), Falhas="ronda longa pendente; item sem foto de evidência",
               **{"Trackers apontados": 6, "Trackers respondidos": 4}),
        _ronda(_dia(3), OS="501", Fim=f"{_dia(3)}T10:06:00.000Z", **{"Nota da ronda": 82}),
        _ronda(_dia(100), OS="400"),
        _ronda(_dia(2), usina="Thopen - Brodowski 1 - SP", ativo="THPN-BWK100", OS=None,
               **{"Situação da OS": "Não criada — Fracttal: Conecte sua conta Fracttal"})])
    _aba(banco, "nexus_rondas_avulsas", "fato_ronda_avulsa", [_avulsa("a1", _dia(5), 2, origem=""), _avulsa("v1", _dia(1), 1)])
    visao.limpar()
    return banco


def _get(c, caminho="", status=200):
    r = c.get(RAIZ + caminho, headers=DADOS)
    assert r.status_code == status and r.is_json, (r.status_code, r.get_data(as_text=True)[:300])
    assert r.headers["Cache-Control"] == "private, no-store"
    return r.get_json()


def _id(c, usina, dia):
    return next(x["id"] for x in _get(c, "?dias=30")["ultimas"] if x["usina"] == usina and x["data"] == dia)


def _ver(c, usina, dia):
    return _get(c, "/ronda/" + _id(c, usina, dia))


def test_a_lista_traz_as_ultimas_e_as_sem_ronda(livro, logado):
    d = _get(logado)
    assert [(x["usina"], x["data"], x["nota"], x["tom"], x["avulsa"]) for x in d["ultimas"]] == [
        ("Altair", _dia(1), 90, "alerta", False), ("Brodowski 1", _dia(2), 90, "alerta", False),
        ("Altair", _dia(3), 82, "critico", False), ("Altair", _dia(4), 90, "alerta", False),
        ("Brodowski 1", _dia(5), None, "", True)]
    assert d["sem_ronda"] == [{"usina_id": 3, "usina": "Coração 1", "dias": None, "ultima": None, "tom": "critico"}]
    assert (d["filtro"], d["hoje"], d["dias"]) == ("", _dia(0), 7)
    assert set(d["ultimas"][0]) == {"id", "usina_id", "usina", "data", "ini", "fim", "tecnico", "nota", "tom", "avulsa"}
    assert [x["data"] for x in _get(logado, "?dias=2")["ultimas"]] == [_dia(1)]                    # hoje e ontem
    assert [_get(logado, "?dias=" + q)["dias"] for q in ("999", "0", "abc")] == [30, 1, 7]


def test_a_usina_com_as_rondas_de_90_dias(livro, logado, monkeypatch):
    monkeypatch.setattr(ronda_checklist, "respostas", lambda: {"500": {"sujidade": 4, "vegetacao": 5, "sensores_sujos": []}})
    d = _get(logado, "/usina/1")
    assert [(x["data"], x["sujidade"], x["vegetacao"]) for x in d["rondas"]] == [
        (_dia(1), 4, 5), (_dia(3), None, None), (_dia(4), None, None)]                             # a de 100 dias fica fora
    u = d["usina"]
    assert (u["nome"], u["dias"], u["ultima"], u["cobrada"], u["tom"], u["ultima_os"]["os"]) == ("Altair", 1, _dia(1), True, "", "800")
    nunca = _get(logado, "/usina/3")
    assert nunca["rondas"] == [] and (nunca["usina"]["dias"], nunca["usina"]["tom"]) == (None, "critico")
    assert _get(logado, "/usina/4")["usina"] is None                                              # a mobilizar


def test_o_detalhe_da_ronda_com_os(livro, logado, monkeypatch):
    monkeypatch.setattr(ronda_checklist, "respostas", lambda: {"500": ronda_checklist.ler_nota(
        "x — Sujidade dos módulos: 3; Altura da vegetação: 4; Sujidade da vala de drenagem: Obstruída; Piranômetro IPOA (a): Sujo")})
    d = _ver(logado, "Altair", _dia(1))
    assert d["checklist"] == {"sujidade": 3, "tom_sujidade": "", "vegetacao": 4, "tom_vegetacao": "alerta", "vala": "Obstruída",
                              "tom_vala": "critico", "sensores_sujos": ["IPOA"]}
    assert (d["os"], d["os_texto"], d["tem_fotos"], d["tipo"], d["dur_min"], d["tom_dur"]) == ("500", "500", True, "curta", 60, "")
    assert d["trackers"] == {"apontados": 6, "respondidos": 4}
    assert d["pendencias"] == ["ronda longa pendente", "item sem foto de evidência"]
    assert d["revisada"] == {"sujidade": 5, "vegetacao": 4}      # a revisão por foto do dia; o nome de quem revisou nenhuma tela mostra
    # a OS que o Nexus ainda não leu, e a ronda de 6 minutos
    d = _ver(logado, "Altair", _dia(3))
    assert d["checklist"] is None and d["checklist_aviso"].startswith("A OS 501 ainda não foi lida") and d["revisada"] is None
    assert (d["dur_min"], d["tom_dur"], d["trackers"]) == (6, "critico", None)
    assert _get(logado, "/ronda/naoexiste", 404)["erro"] == "Esta ronda não está mais na lista do App, que guarda 90 dias."


def test_o_detalhe_da_ronda_sem_os(livro, logado):
    d = _ver(logado, "Brodowski 1", _dia(2))                                                      # a OS que não nasceu
    assert (d["os"], d["os_texto"], d["tem_fotos"]) == ("", "Sem OS", False)
    assert d["pendencias"] == ["OS não criada: o técnico não tinha conectado a conta Fracttal dele no App"]
    assert d["fotos_aviso"] == "Ronda sem OS no Fracttal: as fotos ficam só no App."
    d = _ver(logado, "Altair", _dia(4))                                                           # feita, por regra do cliente
    assert (d["os_texto"], d["pendencias"], d["tem_fotos"], d["fotos_aviso"]) == ("Sem OS (regra do cliente)", [], True, "")
    d = _ver(logado, "Brodowski 1", _dia(5))                                                      # a avulsa
    assert (d["os_texto"], d["nota"], d["tom"], d["tem_fotos"]) == ("Ronda avulsa", None, "", False)
    assert (d["checklist"]["sujidade"], d["checklist"]["vala"]) == (5, "Obstruída") and d["fotos_aviso"].startswith("Ronda avulsa:")
    assert not {"pessoa_id", "avulsa_hmac", "tecnico_codigo", "fotos_ref"} & set(d)


def test_a_os_lida_sem_respostas_cai_no_checklist_do_app():
    """`ler_nota` de um texto sem respostas devolve um dicionário cheio de None, que é verdadeiro."""
    vazia = ronda_checklist.ler_nota("OS de ronda")
    r = {"os": "500", "checklist": {"sujidade": 5, "vegetacao": 1, "vala": "Limpa", "sombreamento": "", "sensores_sujos": []}}
    assert visao.resposta_da_ronda(r, {"500": vazia}) is vazia                                     # a tela de hoje mostra "—"
    assert RP.checklist(r, {"500": vazia})["sujidade"] == 5
    assert RP.checklist(dict(r, checklist=None), {"500": vazia}) is None


def test_as_fotos_da_os(livro, logado, monkeypatch):
    anexos = [{"description": "Ronda 2026-10-06 — Thopen - Altair 1 - SP · qualidade 90%", "value": "https://s3/a.jpg?x=1"},
              {"description": "Sujidade dos módulos — 4", "value": "https://s3/b.jpg?x=1"},
              {"description": "Piranômetro IPOA (estação) — sujo", "value": "https://s3/c.jpeg?x=1"},
              {"description": "Relatório", "value": "https://s3/e.pdf?x=1"}]
    monkeypatch.setattr(nota_fracttal, "anexos_da_os", lambda os_, ler=None: anexos)
    monkeypatch.setattr(ronda_fotos, "_baixar", lambda url: b"IMG")
    fotos = f"/ronda/{_id(logado, 'Altair', _dia(1))}/fotos"
    d = _get(logado, fotos)
    assert d["total"] == 3 and [g["titulo"] for g in d["grupos"]] == ["Sujidade dos módulos", "Sensores", "Capa da ronda"]
    f = d["grupos"][0]["fotos"][0]
    assert (f["legenda"], f["resposta"]) == ("Sujidade dos módulos — 4", "4") and "s3" not in json.dumps(d)
    assert f["mini"].startswith("/t/campo/rondas/os/500/foto/1?") and "mini=1" in f["mini"] and "mini" not in f["tela"]
    assert [logado.get(f[k]).status_code for k in ("mini", "tela")] == [200, 200]
    ronda_fotos.limpar()
    monkeypatch.setattr(nota_fracttal, "anexos_da_os", lambda os_, ler=None: [])
    assert _get(logado, fotos) == {"total": 0, "grupos": [], "aviso": "A OS 500 não tem fotos anexadas no Fracttal."}
    ronda_fotos.limpar()

    def recusa(os_, ler=None):
        raise RuntimeError("HTTP 429")
    monkeypatch.setattr(nota_fracttal, "anexos_da_os", recusa)
    assert _get(logado, fotos, 503)["erro"] == "O Fracttal recusou agora por excesso de pedidos; tente de novo em 1 minuto."


def test_as_fotos_que_ficam_no_app(livro, logado, app, app_falso):
    fotos = f"/ronda/{_id(logado, 'Altair', _dia(4))}/fotos"
    d = _get(logado, fotos)
    f = d["grupos"][0]["fotos"][0]
    assert d["total"] == len(ROTULOS) and f["mini"].startswith(f"/t/campo/rondas/app/{REF}/{_dia(4)}/foto/0?")
    assert logado.get(f["mini"]).status_code == 200 and "app.exemplo" not in json.dumps(d)
    app.config["NEXUS_PESSOA_HMAC"] = ""                                                           # sem a chave: diz onde estão
    assert "sem a chave" in _get(logado, fotos)["aviso"]
    assert _get(logado, f"/ronda/{_id(logado, 'Brodowski 1', _dia(2))}/fotos")["total"] == 0       # sem OS e sem fotos no livro


def test_o_filtro_de_quem_entrou_e_o_todas(livro, logado):
    with logado.session_transaction() as s:
        s["supervisor_padrao"] = {"pessoa_id": 92, "nome": "Supervisora Campo", "papel": "supervisor_campo", "regioes": ["Sul 01"]}
    d = _get(logado)
    assert (d["filtro"], d["ultimas"], [x["usina"] for x in d["sem_ronda"]]) == ("Sul 01", [], ["Coração 1"])
    d = _get(logado, "?todas=1")
    assert d["filtro"] == "" and len(d["ultimas"]) == 5


def test_o_banco_fora_vira_503_com_o_motivo(livro, logado, monkeypatch):
    visao.limpar()
    monkeypatch.setattr(visao, "_Base", lambda *a, **k: (_ for _ in ()).throw(ConnectionError("x")))
    for c in ("", "/usina/1", "/ronda/abc", "/ronda/abc/fotos"):
        assert _get(logado, c, 503) == {"ok": False, "erro": "Não foi possível ler o banco do Nexus."}


def test_so_abre_para_quem_tem_a_tela_rondas(app, livro, setores, monkeypatch):  # noqa: F811
    from nexus.auth import clientes, setor_telas as ST
    from nexus.cadastro import setor_ids as SID
    assert app.test_client().get(RAIZ, headers=DADOS).status_code == 302                          # sem login: o /entrar, em HTML
    for quem in (ANA, CAIO):                                                                      # sem a tela, e sem setor
        r = _como(app, quem).get(RAIZ, headers=DADOS)
        assert r.status_code == 403 and r.get_json()["ok"] is False
    with app.app_context():
        ST.gravar(SID.PERFORMANCE, ["campo/rondas"], ["campo/rondas"], app.config, "http://pg.falso", livro)
    ST.limpar()
    assert _como(app, ANA).get(RAIZ, headers=DADOS).status_code == 200
    monkeypatch.setattr(clientes, "conta_ativa", lambda *a, **k: True)
    c = _como(app, ANA)
    with c.session_transaction() as s:
        s.update(via="cliente", cliente_id=1, cliente_ate=4102444800)
    assert c.get(RAIZ, headers=DADOS).status_code == 403                                          # o cliente, nunca


def test_nada_muda_na_memoria_que_as_outras_telas_usam(livro, logado):
    antes = json.dumps(visao.rondas().dados, default=str, sort_keys=True)
    for c in ("", "?dias=30", "/usina/1", "/ronda/" + _id(logado, "Altair", _dia(1))):
        _get(logado, c)
    assert json.dumps(visao.rondas().dados, default=str, sort_keys=True) == antes
