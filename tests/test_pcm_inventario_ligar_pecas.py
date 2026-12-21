"""Ligar peças do catálogo a um almoxarifado pelo Nexus (01/12/2026, PCM → Almoxarifado → Ligar peças).

O caso: os almoxarifados da Apolo (Iramaia II, Gravatá II, Rio do Peixe I e II e Ibipeba) nasceram vazios no Fracttal, e no
inventário do App o técnico só vê "Almoxarifado vazio". Ligar a peça ao almoxarifado só se fazia na tela do Fracttal; o Levi
perguntou se o PCM podia fazer pelo Nexus ("Pode fazer"). A ligação é a mesma que a Transferência já usa no destino
(`estoque.ligar`, saldo e régua em 0). O Fracttal é o `EstoqueFalso`; o resto, o mesmo da regra da Transferência. Dado de
mentira, sem nome de gente."""
import pytest
from test_campo_visao import banco  # noqa: F401  (banco é fixture)
from test_pcm_inventario_transferencia_regra import ALMOXES, PESSOA, _falso, tr  # noqa: F401  (tr é fixture)

from nexus.dados import fato_inventario as F
from nexus.pcm.inventario import ligar_pecas as LP
from nexus.pcm.inventario import quem
from nexus.pcm.inventario import transferencia as T
from nexus.pcm.inventario.erros import Conflito


def _ligar(app_, falso, almox, itens):
    return LP.ligar(app_.config, falso, T.contexto(app_.config, falso), almox, itens,
                    quem_=quem.colunas(app_.config, PESSOA))


def _eventos(app_):
    return [e for e in F.ler(app_.config, forcar=True)[F.ABA_EVENTO] if e["tipo"].startswith("peca_ligada")]


def test_a_lista_e_o_catalogo_sem_as_ja_ligadas(tr):
    falso = _falso()
    itens = T.nomes_do_app().get("itens", {})
    vazio = {p["id"] for p in LP.pecas_para_ligar(falso, itens, "60")}
    assert {"1", "2", "4"} <= vazio
    no_30 = {p["id"] for p in LP.pecas_para_ligar(falso, itens, "30")}
    assert "1" not in no_30 and "2" not in no_30 and "4" in no_30
    p = next(x for x in LP.pecas_para_ligar(falso, itens, "60") if x["id"] == "1")
    assert p["codigo"] == "SP-1" and p["nome"] == "Fusível 10A"


def test_liga_as_escolhidas_e_anota_no_livro(tr):
    falso = _falso()
    r = _ligar(tr, falso, "60", ["1", "4"])
    assert r["ok"] and r["ligadas"] == ["1", "4"] and r["confirmada"]
    assert {"1", "4"} <= set(falso.ler("60"))
    assert falso.ler("60")["1"]["saldo"] == 0
    ev = _eventos(tr)
    assert [e["tipo"] for e in ev] == ["peca_ligada", "peca_ligada"]
    assert {e["id_item"] for e in ev} == {"1", "4"} and all(e["id_almoxarifado"] == "60" for e in ev)
    assert "2 peças ligadas" in r["mensagem"]


def test_a_ja_ligada_nao_vai_de_novo(tr):
    falso = _falso()
    r = _ligar(tr, falso, "30", ["1", "4"])
    assert r["ligadas"] == ["4"] and r["ja_estavam"] == ["1"]
    assert "já estava" in r["mensagem"]


def test_recusa_antes_de_gravar(tr):
    with pytest.raises(Conflito, match="inativo"):
        _ligar(tr, _falso(inativos=("60",)), "60", ["1"])
    with pytest.raises(ValueError, match="Escolha"):
        _ligar(tr, _falso(), "60", [])
    with pytest.raises(ValueError, match=str(LP.MAX_POR_VEZ)):
        _ligar(tr, _falso(), "60", [str(i) for i in range(1, LP.MAX_POR_VEZ + 2)])
    with pytest.raises(ValueError, match="catálogo"):
        _ligar(tr, _falso(), "60", ["999999"])
    tr.config["NEXUS_INVENTARIO_GRAVAR"] = ""
    with pytest.raises(Conflito):
        _ligar(tr, _falso(), "60", ["1"])
    assert _eventos(tr) == []


def test_o_nao_do_fracttal_para_e_diz_o_que_ficou_feito(tr):
    falso = _falso()

    class Recusa(type(falso)):
        def ligar(self, id_almox, id_item):
            if str(id_item) == "4":
                from nexus.pcm.inventario.estoque import Recusado
                raise Recusado("peça bloqueada (de mentira)", "ligar")
            return super().ligar(id_almox, id_item)
    falso.__class__ = Recusa
    with pytest.raises(LP.Falhou) as ex:
        _ligar(tr, falso, "60", ["1", "4", "2"])
    assert "1 peça ligada" in ex.value.mensagem and "peça bloqueada" in ex.value.mensagem
    assert "1" in falso.ler("60") and "2" not in falso.ler("60")
    tipos = [e["tipo"] for e in _eventos(tr)]
    assert tipos == ["peca_ligada", "peca_ligada_falha"]


# ── a ponte e a tela ─────────────────────────────────────────────────────────────────────────────────────────────────────
BASE = "/os/_nexus/inventario/ligar"


def _pcm(app_, monkeypatch, falso):
    from test_pcm_inventario_curadoria import _pessoa_ms
    from test_pcm_inventario_estoque import com_o_fracttal
    from test_pcm_publicar import _no_setor

    from nexus.cadastro import setor_ids as SID
    from nexus.pcm.inventario import estoque as E
    monkeypatch.setattr(E, "estoque_da_sessao", lambda app: falso)
    _no_setor(monkeypatch, SID.PCM)
    return com_o_fracttal(app_, _pessoa_ms(app_), PESSOA["email"])


def test_a_ponte_lista_e_liga(tr, monkeypatch):
    falso = _falso()
    c = _pcm(tr, monkeypatch, falso)
    j = c.get(f"{BASE}/almoxarifados").get_json()
    assert j["ok"] and "60" in {a["id"] for a in j["almoxarifados"]}
    j = c.get(f"{BASE}/pecas", query_string={"almox": "30"}).get_json()
    assert j["ok"] and j["max"] == LP.MAX_POR_VEZ and "1" not in {p["id"] for p in j["pecas"]}
    r = c.post(BASE, json={"almox": "60", "itens": ["1", "2"]})
    assert r.status_code == 200 and r.get_json()["ok"] and r.get_json()["volta"] == "/t/pcm/pecas/ligar"
    assert {"1", "2"} <= set(falso.ler("60"))


def test_a_ponte_recusa_fora_do_servidor_e_de_outro_setor(tr, monkeypatch):
    from test_pcm_publicar import _no_setor

    from nexus.cadastro import setor_ids as SID
    falso = _falso()
    c = _pcm(tr, monkeypatch, falso)
    monkeypatch.delitem(tr.config, "NEXUS_INVENTARIO_GRAVAR")
    r = c.post(BASE, json={"almox": "60", "itens": ["1"]})
    assert r.status_code == 409 and "servidor" in r.get_json()["erro"]
    assert "1" not in falso.ler("60")
    _no_setor(monkeypatch, SID.PERFORMANCE)
    assert c.post(BASE, json={"almox": "60", "itens": ["1"]}).status_code == 403


def test_a_tela_tem_a_aba_e_o_formulario(tr, monkeypatch):
    c = _pcm(tr, monkeypatch, _falso())
    _ligar(tr, _falso(), "60", ["4"])
    html = c.get("/t/pcm/pecas/ligar").get_data(as_text=True)
    assert 'href="/t/pcm/pecas/ligar" aria-current="page">Ligar peças</a>' in html      # a parte de agora, no grupo Ações
    assert "data-lg-form" in html and "/os/_nexus/inventario/ligar/pecas" in html
    assert "Últimas ligações" in html and "SP-4" in html
