"""A Performance no App de Campo (Minhas usinas, 11/12/2026): o cálculo puro do pacote (`nexus/campo/perf_campo.py`)."""
from datetime import date, datetime, timedelta, timezone

from nexus.campo import perf_campo as P
from nexus.dados import fato_chamado_aberto as F

BRT = timezone(timedelta(hours=-3))
AGORA = datetime(2026, 12, 11, 14, 20, tzinfo=BRT)
CHAVE = "chave-de-teste-hmac"


def tr(status="ok", ativas=100, esp=100, lido="2026-12-11 14:10:00", **extra):
    return {"status": status, "strings_ativas": ativas, "str_esp": esp, "ultima_leitura": lido, "causa": "", **extra}


def test_o_numero_e_a_parte_das_strings_gerando():
    assert P.pct_strings(tr(ativas=59, esp=100)) == 59
    assert P.pct_strings(tr(ativas=0, esp=40)) == 0
    assert P.pct_strings(tr(ativas=10, esp=0)) is None           # sem string esperada não há conta
    assert P.pct_strings({"strings_ativas": None, "str_esp": 10}) is None
    assert P.pct_strings({"strings_ativas": float("nan"), "str_esp": 10}) is None
    assert P.pct_strings(None) is None


def test_abaixo_e_menos_de_85_e_85_ja_e_normal():
    assert P.situacao(tr(ativas=84, esp=100), AGORA)["chave"] == "abaixo"
    assert P.situacao(tr(ativas=85, esp=100), AGORA)["chave"] == "normal"
    s = P.situacao(tr(ativas=59, esp=100), AGORA)
    assert (s["chave"], s["pct"], s["lido"], s["idade_min"]) == ("abaixo", 59, "14:10", 10)


def test_sem_dado_nao_vira_numero():
    assert P.situacao(None, AGORA) == {"chave": "sem_leitura", "pct": None, "lido": "", "idade_min": None}
    s = P.situacao(tr(status="sem_comm", ativas=0), AGORA)
    assert (s["chave"], s["pct"]) == ("sem_leitura", None)
    # a leitura com mais de 60 min sai da conta, e a de outro dia leva a data
    velha = P.situacao(tr(lido="2026-12-11 13:18:00"), AGORA)
    assert (velha["chave"], velha["pct"], velha["lido"]) == ("sem_leitura", None, "13:18")
    assert P.situacao(tr(lido="2026-12-11 13:28:00"), AGORA)["chave"] == "normal"         # 52 min ainda vale
    ontem = P.situacao(tr(lido="2026-12-10 17:40:00"), AGORA)
    assert (ontem["chave"], ontem["lido"]) == ("sem_leitura", "10/12 17:40")
    assert P.situacao(tr(lido=""), AGORA)["chave"] == "sem_leitura"


def test_parada_e_abaixo_com_zero_e_a_noite_nao_e_abaixo():
    assert P.situacao(tr(status="desligada", ativas=0), AGORA)["pct"] == 0
    assert P.situacao(tr(status="sem_producao", ativas=0), AGORA)["chave"] == "abaixo"
    noite = P.situacao(tr(causa="Sem sol (noite)", ativas=0), AGORA)
    assert (noite["chave"], noite["pct"]) == ("sem_sol", None)


def test_sem_as_contagens_o_status_decide_sem_numero():
    assert P.situacao(tr(status="critico", ativas=None, esp=None), AGORA) == {
        "chave": "abaixo", "pct": None, "lido": "14:10", "idade_min": 10}
    assert P.situacao(tr(ativas=None, esp=None), AGORA)["chave"] == "normal"


def test_o_motivo_em_uma_linha():
    t = tr(ativas=92, esp=100, inv_off=1, qtd_inversores=12, trk_parados=4)
    assert P.motivo(t, P.situacao(t, AGORA), 3) == \
        "1 de 12 inversores parados · 8 strings sem gerar · 4 trackers parados · 3 chamados abertos"
    t = tr(status="sem_comm")
    assert P.motivo(t, P.situacao(t, AGORA), 0).startswith("O supervisório parou de mandar dado")
    assert P.motivo(None, P.situacao(None, AGORA), 1) == \
        "A plataforma não trouxe esta usina agora. · 1 chamado aberto"


def _chamado(uid=7, coluna="ticket_aberto", di=20261202, insp="20602", adm="20605", codigo="INV-3.1", eid=31):
    linha = {"inspecao_folio": insp, "adm_folio": adm, "codigo": codigo, "equipamento_id": eid, "usina_id": uid,
             "coluna": coluna, "data_id_inspecao": di, "atualizado_em": "2026-12-11T17:10:00Z"}
    linha["assinatura"] = F.assinatura(linha, CHAVE)
    return linha


def test_os_chamados_so_valem_com_a_assinatura_e_o_mais_antigo_vem_primeiro():
    boa_velha, boa_nova = _chamado(di=20261202), _chamado(coluna="aguardando_inspecao", di=20261208, insp="20755", adm="")
    forjada = dict(_chamado(uid=9), usina_id=9, coluna="chegaram")
    forjada["usina_id"] = 7                           # mudou depois de assinar
    nome = lambda eid, cod: {31: "Inversor 3.1"}.get(eid) or cod
    out = P.chamados_por_usina([boa_nova, forjada, boa_velha], CHAVE, nome, date(2026, 12, 8))
    assert list(out) == [7]
    assert [(c["situacao"], c["inspecao"], c["acompanhamento"], c["desde"], c["dias"], c["ativo"]) for c in out[7]] == [
        ("Ticket aberto", "20602", "20605", "02/12", 6, "Inversor 3.1"),
        ("Aguardando inspeção", "20755", "", "08/12", 0, "Inversor 3.1")]
    assert P.chamados_por_usina([boa_velha], "", nome, date(2026, 12, 8)) == {}    # sem a chave, nada vale


def test_a_foto_dos_chamados_com_mais_de_30_min_nao_vale():
    fresca = [{"gerado_em": "2026-12-11T17:10:00Z"}]          # 14:10 em Brasília
    assert P.chamados_frescos(fresca, AGORA) == (True, "14:10")
    velha = [{"gerado_em": "2026-12-11T16:40:00Z"}]
    assert P.chamados_frescos(velha, AGORA) == (False, "13:40")
    assert P.chamados_frescos([], AGORA) == (False, "")


def test_quem_ve_o_que():
    atribs = {(1, 10, "executa"): {}, (2, 10, "executa"): {}, (3, 11, "executa"): {}}
    resp = {1: 20, 2: 20, 3: 21, 4: 20}
    todas = {1, 2, 3, 4}
    assert P.usinas_de(10, "minhas", atribs, resp, todas, False) == {1, 2}
    assert P.usinas_de(20, "equipe", atribs, resp, todas, False) == {1, 2, 4}
    assert P.usinas_de(10, "equipe", atribs, resp, todas, False) == set()
    assert P.usinas_de(99, "equipe", atribs, resp, todas, True) == todas
    assert P.usinas_de(None, "minhas", atribs, resp, todas, False) == set()
    assert P.usinas_de(10, "minhas", atribs, resp, {1}, False) == {1}            # a usina fora do cadastro ativo sai


def _estado():
    return {"agora": AGORA, "nome": {1: "Irecê 2", 2: "Fazenda Limão", 3: "Marialva", 4: "Boa Vista"},
            "tr": {1: tr(ativas=59, esp=100, inv_off=1, qtd_inversores=12), 2: tr(ativas=71, esp=100),
                   3: tr(status="sem_comm"), 4: tr()},
            "tr_erro": "", "chamados": {1: [{"x": 1}, {"x": 2}, {"x": 3}]}, "chamados_ok": True, "chamados_lido": "14:10",
            "atribs": {(1, 10, "executa"): {}, (2, 10, "executa"): {}, (3, 10, "executa"): {}, (4, 10, "executa"): {}},
            "responsavel": {1: 20, 2: 20, 3: 20, 4: 20}, "todas": {1, 2, 3, 4}}


def test_a_lista_vem_na_ordem_de_atencao_com_as_contagens_e_sem_pessoa():
    corpo = P.lista(_estado(), 10, "minhas", False)
    assert [(u["nome"], u["sit"], u["pct"]) for u in corpo["usinas"]] == [
        ("Irecê 2", "abaixo", 59), ("Fazenda Limão", "abaixo", 71), ("Marialva", "sem_leitura", None),
        ("Boa Vista", "normal", 100)]
    assert corpo["contagens"] == {"abaixo": 2, "sem_leitura": 1, "normal": 1, "sem_sol": 0}
    assert corpo["usinas"][0]["chamados"] == 3 and corpo["leitura"] == "14:20" and corpo["tem_equipe"] is False
    texto = str(corpo)
    assert "pessoa" not in texto and "@" not in texto
    assert len(str(corpo).encode()) < 3000


def test_chamados_sem_foto_fresca_nao_viram_zero():
    est = dict(_estado(), chamados_ok=False)
    linha = P.lista(est, 10, "minhas", False)["usinas"][0]
    assert linha["chamados"] is None and "chamado" not in linha["motivo"]
    det = P.detalhe(est, 1)
    assert det["chamados"] is None and det["chamados_ok"] is False


def test_o_detalhe_da_usina():
    det = P.detalhe(_estado(), 1)
    assert det["usina"]["pct"] == 59 and det["strings"] == {"ativas": 59, "esperadas": 100}
    assert det["inversores"] == {"parados": 1, "total": 12} and len(det["chamados"]) == 3


def test_a_marca_do_conteudo_e_estavel():
    a = P.lista(_estado(), 10, "minhas", False)
    assert P.etag(a) == P.etag(dict(a)) and P.etag(a) != P.etag(dict(a, modo="equipe"))


# ── as rotas (o HTTP): o token e o estado são trocados por fixos; o conferir do token já é provado no Mapa de equipe ──
import pytest

from nexus.campo.equipe import ORIGEM_APP
from nexus.torres.campo import perf_tela as R


@pytest.fixture
def rotas(monkeypatch):
    quem = {"pid": 10, "admin": False}

    def _quem(cfg):
        from flask import request
        if not request.headers.get("Authorization", "").startswith("Bearer "):
            raise R._Recusa(401, "falta o token da Microsoft (Authorization: Bearer)")
        return quem["pid"], quem["admin"]
    monkeypatch.setattr(R, "_quem", _quem)
    monkeypatch.setattr(P, "estado", lambda cfg, forcar=False: _estado())
    monkeypatch.setattr(P, "conferir", lambda cfg: _estado())
    return quem


H = {"Authorization": "Bearer token-de-teste", "Origin": ORIGEM_APP}


def test_as_rotas_sao_publicas_e_pedem_o_token(cliente, rotas):
    r = cliente.get("/t/campo/perf/usinas", headers={"Origin": ORIGEM_APP})
    assert r.status_code == 401 and r.headers["Access-Control-Allow-Origin"] == ORIGEM_APP    # não redireciona ao login
    r = cliente.get("/t/campo/perf/usinas", headers=H)
    assert r.status_code == 200 and r.get_json()["usinas"][0]["nome"] == "Irecê 2"
    assert r.headers["ETag"] and "no-cache" in r.headers["Cache-Control"]


def test_o_preflight_e_a_outra_origem(cliente, rotas):
    r = cliente.open("/t/campo/perf/usinas", method="OPTIONS", headers={"Origin": ORIGEM_APP})
    assert r.status_code == 204 and "GET" in r.headers["Access-Control-Allow-Methods"]
    assert "If-None-Match" in r.headers["Access-Control-Allow-Headers"] and r.headers["Access-Control-Expose-Headers"] == "ETag"
    r = cliente.get("/t/campo/perf/usinas", headers=dict(H, Origin="https://outro-site.exemplo.test"))
    assert "Access-Control-Allow-Origin" not in r.headers


def test_nada_mudou_responde_304(cliente, rotas):
    marca = cliente.get("/t/campo/perf/usinas", headers=H).headers["ETag"]
    r = cliente.get("/t/campo/perf/usinas", headers=dict(H, **{"If-None-Match": marca}))
    assert r.status_code == 304 and r.data == b"" and r.headers["ETag"] == marca
    r = cliente.get("/t/campo/perf/usinas?modo=equipe", headers=dict(H, **{"If-None-Match": marca}))
    assert r.status_code == 200                                  # outro conteúdo, outra marca


def test_so_a_usina_que_a_pessoa_ve(cliente, rotas):
    assert cliente.get("/t/campo/perf/usina/1", headers=H).get_json()["usina"]["nome"] == "Irecê 2"
    rotas["pid"] = 99
    r = cliente.get("/t/campo/perf/usina/1", headers=H)
    assert r.status_code == 404 and "erro" in r.get_json()
    assert cliente.get("/t/campo/perf/usina/abc", headers=H).status_code == 404
    rotas["admin"] = True                                        # o administrador do Nexus vê todas
    assert cliente.get("/t/campo/perf/usina/1", headers=H).status_code == 200


def test_o_conferir_e_post(cliente, rotas):
    r = cliente.post("/t/campo/perf/usina/1/conferir", headers=H)
    assert r.status_code == 200 and r.get_json()["usina"]["pct"] == 59
    # o GET não casa com a rota do POST: o portão de login responde (nunca o dado)
    assert cliente.get("/t/campo/perf/usina/1/conferir", headers=H).status_code in (302, 405)


def test_o_que_quebra_vira_503_e_nunca_500(cliente, rotas, monkeypatch):
    def quebra(cfg, forcar=False):
        raise RuntimeError("banco fora (teste)")
    monkeypatch.setattr(P, "estado", quebra)
    r = cliente.get("/t/campo/perf/usinas", headers=H)
    assert r.status_code == 503 and r.headers["Access-Control-Allow-Origin"] == ORIGEM_APP
