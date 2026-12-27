"""A Performance no App de Campo (Minhas usinas, 11/12/2026): o cálculo puro do pacote (`nexus/campo/perf_campo.py`)."""
from datetime import date, datetime, timedelta, timezone

import pytest

from nexus.campo import perf_campo as P
from nexus.dados import fato_chamado_aberto as F

BRT = timezone(timedelta(hours=-3))
AGORA = datetime(2026, 12, 11, 14, 20, tzinfo=BRT)
CHAVE = "chave-de-teste-hmac"


def tr(status="ok", ativas=100, esp=100, lido="2026-12-11 14:10:00", falta=None, **extra):
    """A linha da usina como a plataforma manda: o `strings_faltando` já vem somado por inversor."""
    d = {"status": status, "strings_ativas": ativas, "str_esp": esp, "ultima_leitura": lido, "causa": "Normal",
         "strings_faltando": falta or 0, "inv_off": 0, "qtd_inversores": 10}
    if falta:
        d["causa"] = f"{falta} string(s) abaixo do esperado"
    return {**d, **extra}


def _sit(t, agora=AGORA):
    s = P.situacao(t, agora)
    return s["chave"], s["grau"], s["parados"], s["faltam"]


# ── a cor é a da Sala de controle (27/12/2026): o status que a plataforma já decidiu ─────────────────────────────────
def test_um_inversor_parado_e_critico_mesmo_com_as_strings_em_dia():
    """A plataforma tira as strings do inversor parado das esperadas: a conta de antes (85% das strings) dava 100%, Normal."""
    t = tr(status="critico", ativas=126, esp=126, inv_off=1, causa="1 inversor(es) parado(s)")
    assert _sit(t) == ("abaixo", "critico", 1, 0)
    assert P.motivo(t, P.situacao(t, AGORA), 0) == "1 de 10 inversores parados"


def test_de_1_a_4_strings_e_atencao_e_com_5_e_critico():
    assert _sit(tr(status="atencao", ativas=216, esp=220, falta=4)) == ("abaixo", "atencao", 0, 4)
    assert _sit(tr(status="critico", ativas=190, esp=220, falta=30)) == ("abaixo", "critico", 0, 30)       # 86%: antes, Normal


def test_a_sobra_de_um_inversor_nao_paga_a_falta_de_outro():
    t = tr(status="critico", ativas=220, esp=220, falta=5)
    assert _sit(t) == ("abaixo", "critico", 0, 5)
    assert P.motivo(t, P.situacao(t, AGORA), 0) == "5 strings abaixo do esperado"
    t = tr(status="atencao", ativas=220, esp=220, falta=1)
    assert P.motivo(t, P.situacao(t, AGORA), 0) == "1 string abaixo do esperado"


def test_a_usina_parada_vem_antes_de_tudo_mesmo_com_a_leitura_velha():
    """Ela para de mandar porque parou: a leitura de horas atrás não a esconde em "Sem leitura"."""
    t = tr(status="sem_producao", ativas=0, inv_off=10, lido="2026-12-11 11:00:00", causa="Sem produção · 10/10 inversores parados")
    assert _sit(t) == ("abaixo", "parada", 10, None)
    assert P.motivo(t, P.situacao(t, AGORA), 0) == "Usina parada · 10 de 10 inversores parados"
    t = tr(status="desligada", ativas=0, causa="Usina desligada · texto do cadastro")
    assert _sit(t)[:2] == ("abaixo", "parada") and P.motivo(t, P.situacao(t, AGORA), 0) == "Usina desligada"


@pytest.mark.parametrize("causa, chave, nota", [
    ("Sem sol na usina (fora da janela solar) — nada a julgar ao vivo", "sem_sol", "Sem sol agora."),
    ("Baixa irradiância", "normal", "Pouca luz agora")])
@pytest.mark.parametrize("esp", [100, 0])
def test_a_falta_de_sol_nao_acusa_string_nem_inversor(causa, chave, nota, esp):
    """De noite e com pouca luz a plataforma manda todos os inversores como parados: é a falta de sol."""
    t = tr(ativas=0, esp=esp, inv_off=10, causa=causa)
    assert _sit(t) == (chave, "", None, None)
    assert P.motivo(t, P.situacao(t, AGORA), 0) == nota
    est = dict(_estado(), tr={1: t})
    d = P.detalhe(est, 1)
    assert d["inversores"] == {"parados": None, "total": 10} and d["strings"] == {"ativas": None, "esperadas": None}


def test_a_usina_de_varias_plantas_a_noite():
    """A soma das plantas escreve "18 inversor(es) parado(s)" no fim da tarde, com a usina verde: vale a causa de cada uma."""
    t = tr(ativas=0, inv_off=18, qtd_inversores=18, causa="18 inversor(es) parado(s)",
           partes=[{"causa": "Sem sol na usina (fora da janela solar)"}, {"causa": "Sem sol na usina (fora da janela solar)"}])
    assert _sit(t) == ("sem_sol", "", None, None)
    t["partes"][1]["causa"] = "Baixa irradiância"
    assert _sit(t) == ("normal", "", None, None)


def test_com_pouca_luz_o_inversor_desligado_de_verdade_continua_critico():
    t = tr(status="critico", ativas=0, inv_off=10, causa="Baixa irradiância · 2 inversor(es) desligado(s)")
    assert _sit(t) == ("abaixo", "critico", 2, None)
    assert P.motivo(t, P.situacao(t, AGORA), 0) == "2 de 10 inversores parados"


def test_a_usina_sem_leitura_por_string_mostra_so_os_inversores():
    t = tr(ativas=0, esp=0, qtd_inversores=20, causa="Sem visão por string (combiner não exposta)")
    assert _sit(t) == ("normal", "", 0, None)
    assert P.motivo(t, P.situacao(t, AGORA), 0) == "Sem leitura por string"
    t["inv_off"] = 20                                    # todos de uma vez, com a usina verde: é a luz, não a parada
    assert _sit(t) == ("normal", "", None, None)
    assert _sit(tr(ativas=None, esp=None)) == ("normal", "", 0, None)


def test_o_inversor_abaixo_do_padrao_dele():
    causa = "Inversor 1.6 a 84 % do padrão de 102 % (-18 pp, ontem) · +2 inversor(es) abaixo do padrão"
    t = tr(status="atencao", causa=causa)
    assert _sit(t) == ("abaixo", "atencao", 0, 0)
    assert P.motivo(t, P.situacao(t, AGORA), 0) == "Inversor 1.6 rendeu abaixo do padrão dele ontem, e mais 2"
    # à noite ele continua valendo (é do dia de ontem), e o resto não é julgado
    noite = tr(status="critico", ativas=0, inv_off=10, causa="Inversor 1.6 a 60 % do padrão de 102 % (-42 pp, 09/12)")
    assert _sit(noite) == ("abaixo", "critico", None, None)
    assert P.motivo(noite, P.situacao(noite, AGORA), 0) == "Inversor 1.6 rendeu abaixo do padrão dele em 09/12"


def test_o_que_o_cos_leu_vale_quando_a_fonte_da_usina_calou():
    """`via_cos`: a fonte não manda leitura nova, e o logger do COS lê a usina agora. A hora é a do COS."""
    cos = {"lido": "14:05"}
    ok = tr(lido="2026-12-11 09:30:00", ativas=None, inv_off=None, via_cos=cos, causa="A API PV não respondeu · o COS lê 8/10 inversores")
    s = P.situacao(ok, AGORA)
    assert (s["chave"], s["lido"], s["parados"], s["faltam"]) == ("normal", "14:05", None, None)
    parou = tr(status="critico", lido="2026-12-11 09:30:00", ativas=None, inv_off=3, via_cos=cos,
               causa="A API PV não respondeu · o COS lê 7/10 inversores, 800 kW às 14:05 · 3 inversor(es) parado(s)")
    assert _sit(parou) == ("abaixo", "critico", 3, None)
    alarme = dict(parou, inv_off=None, causa="A API PV não respondeu · alarme de parada no COS: inversor parado")
    assert _sit(alarme) == ("abaixo", "critico", None, None)
    assert P.motivo(alarme, P.situacao(alarme, AGORA), 0) == "O COS tem alarme de inversor parado"


def test_sem_dado_nao_vira_numero():
    s = P.situacao(None, AGORA)
    assert (s["chave"], s["grau"], s["parados"], s["faltam"], s["lido"], s["idade_min"]) == ("sem_leitura", "", None, None, "", None)
    assert _sit(tr(status="sem_comm", ativas=0)) == ("sem_leitura", "", None, None)
    assert _sit(tr(status="situação nova")) == ("sem_leitura", "", None, None)
    # a leitura com mais de 60 min sai da conta, e a de outro dia leva a data
    velha = P.situacao(tr(status="critico", falta=9, lido="2026-12-11 13:18:00"), AGORA)
    assert (velha["chave"], velha["faltam"], velha["lido"]) == ("sem_leitura", None, "13:18")
    assert P.situacao(tr(lido="2026-12-11 13:28:00"), AGORA)["chave"] == "normal"         # 52 min ainda vale
    ontem = P.situacao(tr(lido="2026-12-10 17:40:00"), AGORA)
    assert (ontem["chave"], ontem["lido"]) == ("sem_leitura", "10/12 17:40")
    assert P.situacao(tr(lido=""), AGORA)["chave"] == "sem_leitura"


def test_o_motivo_em_uma_linha():
    t = tr(status="critico", ativas=92, esp=100, falta=8, inv_off=1, qtd_inversores=12, trk_parados=4,
           causa="1 inversor(es) parado(s) · 8 string(s) abaixo do esperado")
    assert P.motivo(t, P.situacao(t, AGORA), 3) == \
        "1 de 12 inversores parados · 8 strings abaixo do esperado · 4 trackers parados · 3 chamados abertos"
    t = tr(status="sem_comm")
    assert P.motivo(t, P.situacao(t, AGORA), 0).startswith("O supervisório parou de mandar dado")
    # com a SunOp pausada (domingo, teto do dia) quem parou foi a leitura da Performance: não acusa a comunicação da usina
    t = tr(status="sem_comm", lido="2026-12-10 23:38:00", fonte_pausada="SunOp pausada (domingo)")
    s = P.situacao(t, AGORA)
    assert (s["chave"], P.motivo(t, s, 0)) == ("sem_leitura", "Leitura pausada hoje. Última leitura: 10/12 23:38.")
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
            "tr": {1: tr(status="critico", ativas=59, esp=100, falta=41, inv_off=1, qtd_inversores=12,
                         causa="1 inversor(es) parado(s) · 41 string(s) abaixo do esperado"),
                   2: tr(status="atencao", ativas=97, esp=100, falta=3),
                   3: tr(status="sem_comm"), 4: tr()},
            "tr_erro": "", "chamados": {1: [{"x": 1}, {"x": 2}, {"x": 3}]}, "chamados_ok": True, "chamados_lido": "14:10",
            "atribs": {(1, 10, "executa"): {}, (2, 10, "executa"): {}, (3, 10, "executa"): {}, (4, 10, "executa"): {}},
            "responsavel": {1: 20, 2: 20, 3: 20, 4: 20}, "todas": {1, 2, 3, 4}}


def test_a_lista_vem_na_ordem_de_atencao_com_as_contagens_e_sem_pessoa():
    corpo = P.lista(_estado(), 10, "minhas", False)
    assert [(u["nome"], u["sit"], u["grau"], u["faltam"]) for u in corpo["usinas"]] == [
        ("Irecê 2", "abaixo", "critico", 41), ("Fazenda Limão", "abaixo", "atencao", 3), ("Marialva", "sem_leitura", "", None),
        ("Boa Vista", "normal", "", 0)]
    assert corpo["contagens"] == {"abaixo": 2, "sem_leitura": 1, "normal": 1, "sem_sol": 0, "critico": 1, "atencao": 1}
    # o App no ar só conhece estes quatro valores de `sit` e escreve o `pct` quando ele existe: o laranja vai no `grau`
    assert {u["sit"] for u in corpo["usinas"]} <= {"abaixo", "sem_leitura", "normal", "sem_sol"}
    assert not any("pct" in u for u in corpo["usinas"])
    assert corpo["usinas"][0]["chamados"] == 3 and corpo["leitura"] == "14:20" and corpo["tem_equipe"] is False
    texto = str(corpo)
    assert "pessoa" not in texto and "@" not in texto
    assert len(str(corpo).encode()) < 3000


def test_a_ordem_parada_critica_atencao():
    linhas = [dict(P.linha_da_usina(i, n, t, None, AGORA)) for i, (n, t) in enumerate((
        ("Atenção", tr(status="atencao", falta=4)), ("Dez strings", tr(status="critico", falta=10)),
        ("Dois inversores", tr(status="critico", inv_off=2, causa="2 inversor(es) parado(s)")),
        ("Cinco strings", tr(status="critico", falta=5)), ("Normal", tr()),
        ("Parada", tr(status="sem_producao", ativas=0, inv_off=1, qtd_inversores=1, causa="Sem produção · 1/1 inversores parados"))))]
    assert [x["nome"] for x in P.ordenar(linhas)] == ["Parada", "Dois inversores", "Dez strings", "Cinco strings", "Atenção", "Normal"]
    assert P.contagens(linhas)["critico"] == 4                      # a parada conta no vermelho


def test_chamados_sem_foto_fresca_nao_viram_zero():
    est = dict(_estado(), chamados_ok=False)
    linha = P.lista(est, 10, "minhas", False)["usinas"][0]
    assert linha["chamados"] is None and "chamado" not in linha["motivo"]
    det = P.detalhe(est, 1)
    assert det["chamados"] is None and det["chamados_ok"] is False


def test_o_detalhe_da_usina():
    det = P.detalhe(_estado(), 1)
    assert det["usina"]["faltam"] == 41 and det["strings"] == {"ativas": 59, "esperadas": 100}
    assert det["inversores"] == {"parados": 1, "total": 12} and len(det["chamados"]) == 3
    # o App escreve os inversores e os trackers pelos números e depois a `causa`: ela traz só o que falta dizer
    assert det["causa"] == "41 strings abaixo do esperado"
    assert P.detalhe(_estado(), 4)["causa"] == ""


def test_a_marca_do_conteudo_e_estavel():
    a = P.lista(_estado(), 10, "minhas", False)
    assert P.etag(a) == P.etag(dict(a)) and P.etag(a) != P.etag(dict(a, modo="equipe"))


# ── as rotas (o HTTP): o token e o estado são trocados por fixos; o conferir do token já é provado no Mapa de equipe ──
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
    assert r.status_code == 200 and r.get_json()["usina"]["faltam"] == 41
    # o GET não casa com a rota do POST: o portão de login responde (nunca o dado)
    assert cliente.get("/t/campo/perf/usina/1/conferir", headers=H).status_code in (302, 405)


def test_o_que_quebra_vira_503_e_nunca_500(cliente, rotas, monkeypatch):
    def quebra(cfg, forcar=False):
        raise RuntimeError("banco fora (teste)")
    monkeypatch.setattr(P, "estado", quebra)
    r = cliente.get("/t/campo/perf/usinas", headers=H)
    assert r.status_code == 503 and r.headers["Access-Control-Allow-Origin"] == ORIGEM_APP
