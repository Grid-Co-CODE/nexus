"""A ronda da E1 deixa de ser cobrada (Levi, 11/12/2026: "Gostaria que o app parasse de cobrar ronda de usinas da E1, tanto
nos indicadores quanto no app de campo").

A regra é do CLIENTE (`visao.cobra_ronda`, `visao._Base.ronda_cobrada`): a usina da E1 sai da cobertura (do total e das
cobertas), do sem ronda, do nunca teve, da longa pendente, das pendências da Central, da regra R11, do Painel, da Minha
equipe, do e-mail de pendências e da nota do gerencial. A ronda feita nela segue na lista de rondas e no histórico da
usina; o EPI (a luva conferida na ronda) continua cobrado. Banco falso do test_campo_visao (pela fixture `tela` da Visão
do responsável) com três usinas a mais: a "Poconé" da E1 e a "Poconé 1" da Thopen, as duas com a última ronda há 30
dias (a mesma cidade, como no cadastro real), e a "Brasília", da E1 sem `cliente_id`, que só o nome do Fracttal ("E1 -
Brasília - DF") reconhece."""
import re

import pytest
from test_campo_responsaveis import tela  # noqa: F401  (fixture: o banco do test_campo_visao com a Visão do responsável)
from test_campo_visao import CLIENTES, USINAS, _MOB, _aba, _dia, _ronda, banco  # noqa: F401  (banco é fixture)

from nexus.campo import minha_equipe as ME
from nexus.campo import painel_responsavel as P
from nexus.campo import responsaveis as R
from nexus.campo import visao
from nexus.comando import gerencial as G

E1, THOPEN = 15, 1
RESPONSAVEL = {1: 91, 2: 91, 3: 90, 6: 91, 7: 91, 8: 91}
FRACTTAL = "Fracttal · Classificação 1"


def _usina(uid, nome, cliente_id, codigo=""):
    return {"usina_id": uid, "nome": nome, "codigo": codigo, "status": "OPERAÇÃO", "equipe_id": 10,
            "data_mobilizacao": _MOB, "uf": "MT" if uid != 8 else "DF", "cidade": nome.split(" ")[0],
            "cliente_id": cliente_id, "cluster": "MT Sul", "gestor_contrato_id": 90,
            "responsavel_om_id": RESPONSAVEL[uid]}


@pytest.fixture
def e1(tela):
    _aba(tela, "cadastro_nexus", "clientes", CLIENTES + [{"cliente_id": E1, "nome": "E1"}])
    _aba(tela, "cadastro_nexus", "usinas",
         [dict(u, responsavel_om_id=RESPONSAVEL.get(u["usina_id"])) for u in USINAS]
         + [_usina(6, "Poconé", E1), _usina(7, "Poconé 1", THOPEN, "THPN-PCN100"), _usina(8, "Brasília", None)])
    _aba(tela, "cadastro_nexus", "de_para", [
        {"usina_id": 1, "sistema": FRACTTAL, "chave_externa": "Thopen - Altair 1 - SP"},
        {"usina_id": 2, "sistema": "BD_Thopen · aba", "chave_externa": "Brodowski I A"},
        {"usina_id": 2, "sistema": "BD_Thopen · aba", "chave_externa": "Brodowski I B"},
        {"usina_id": 6, "sistema": FRACTTAL, "chave_externa": "E1 - Poconé - MT"},
        {"usina_id": 7, "sistema": FRACTTAL, "chave_externa": "Thopen - Poconé 1 - MT"},
        {"usina_id": 8, "sistema": FRACTTAL, "chave_externa": "E1 - Brasília - DF"}])
    d30 = _dia(30)
    _aba(tela, "rondas_app_campo", "OS de ronda", [
        _ronda(_dia(1), Falhas="ronda longa pendente; item sem foto de evidência"),
        _ronda(_dia(3), Falhas="ronda longa pendente"),
        _ronda(_dia(2), usina="Thopen - Brodowski 1 - SP", ativo="THPN-BWK100", OS=None,
               **{"Situação da OS": "Não criada — Fracttal: Conecte"}),
        # a mesma situação nas duas Poconé: a última ronda há 30 dias (horas diferentes: o `Início` é a chave da ronda)
        _ronda(d30, usina="E1 - Poconé - MT", ativo="E1EN-PCN100", OS="910"),
        _ronda(d30, usina="Thopen - Poconé 1 - MT", ativo="THPN-PCN100", OS="911",
               **{"Início": f"{d30}T13:00:00.000Z", "Fim": f"{d30}T14:00:00.000Z"})])
    visao.limpar()
    return tela


def test_a_regra_e_pelo_cliente_e_a_reserva_pelo_nome_do_fracttal():
    assert not visao.cobra_ronda("E1") and not visao.cobra_ronda(" e1 ") and not visao.cobra_ronda("E1 Energia")
    assert visao.cobra_ronda("Thopen") and visao.cobra_ronda("Elis Energia") and visao.cobra_ronda("Faro Energy")
    # o cliente decide: com ele, o nome não importa (nem para tirar, nem para pôr)
    assert visao.cobra_ronda("Thopen", "E1 - Poconé - MT") and not visao.cobra_ronda("E1", "Poconé")
    # sem o cliente, a reserva é o nome "E1 - Cidade - UF"; nunca a cidade nem o código do ativo
    assert not visao.cobra_ronda("", "Brasília", "E1 - Brasília - DF")
    assert visao.cobra_ronda("", "Poconé 1", "Thopen - Poconé 1 - MT") and visao.cobra_ronda("", "E1EN-PCN100")
    assert visao.cobra_ronda("") and visao.cobra_ronda("", "Poconé")


def test_a_e1_sai_da_cobertura_mas_a_ronda_feita_segue_na_lista(e1):
    d = visao.rondas().dados
    cob = {c["usina"]: c for c in d["cobertura"]}
    assert set(cob) == {"Altair", "Brodowski 1", "Coração 1", "Poconé 1"}       # a E1 fora do denominador
    assert cob["Poconé 1"]["dias"] == 30 and cob["Poconé 1"]["cobrada"]          # a Thopen igual continua cobrada
    mob = {c["usina"]: c for c in d["mobilizadas"]}
    assert mob["Poconé"]["dias"] == 30 and mob["Poconé"]["cobrada"] is False and mob["Brasília"]["cobrada"] is False
    feitas = {(r["usina"], r["os"]) for r in d["todas"]}
    assert ("Poconé", "910") in feitas and ("Poconé 1", "911") in feitas         # a ronda feita na E1 segue na lista
    k = visao.painel_rondas(d["todas"], d["cobertura"], 30, d["hoje"])["kpi"]
    # 4 usinas no total; nunca teve = só a Coração 1 (a Brasília, da E1, nunca teve e não conta); sem ronda há 7 dias
    # ou mais = a Coração 1 e a Poconé 1 (a Poconé da E1, há 30 dias, não)
    assert (k["usinas"], k["nunca"], k["sem_ronda_alerta"]) == (4, 1, 2)


def test_a_e1_fora_das_pendencias_da_central_e_da_regra_r11(app, e1):
    at = visao.atencao(14).dados
    assert {p["usina"]: p["tipo"] for p in at["pendentes"]} == {
        "Coração 1": "nunca", "Altair": "longa_pendente", "Poconé 1": "sem_ronda"}
    assert {u["usina"] for u in at["usinas"]} == {"Altair", "Brodowski 1", "Coração 1", "Poconé 1"}
    assert {u["usina"] for u in at["usinas_sem_cobranca"]} == {"Poconé", "Brasília"}
    cartao = {s["responsavel"]: s for s in visao.por_responsavel(at["usinas"], at["pendentes"])}["Ciclano Chefe"]
    assert (cartao["usinas"], cartao["pendentes"], cartao["sem_ronda"]) == (3, 2, 1)   # a E1 nem no total nem pendente
    from nexus.comando import motor
    r11 = motor._r11(app.config, "", None)
    assert {x["usina_id"] for x in r11} == {3, 7}                                # Coração 1 e Poconé 1


def test_a_visao_do_responsavel_o_painel_a_minha_equipe_e_o_email_nao_cobram_a_e1(e1):
    us = {u["usina"]: u for u in R.visao_responsaveis().dados["usinas"]}
    poc, tho, bsb = us["Poconé"], us["Poconé 1"], us["Brasília"]
    # a última ronda da E1 fica, sem régua: nem tipo, nem alerta, nem o 999 de "nunca teve"
    assert poc["ronda"]["cobrada"] is False and "tipo" not in poc["ronda"] and poc["ronda"]["dias"] == 30
    assert bsb["ronda"]["cobrada"] is False and bsb["ronda"]["dias"] is None
    assert not [a for a in poc["acomp"]["alertas"] if a["area"] == "ronda"]
    assert [a["titulo"] for a in tho["acomp"]["alertas"] if a["area"] == "ronda"] == ["Sem ronda há 30 dias"]
    assert R.FILTROS_GERAL["acomp.rondas"][2](tho) and not R.FILTROS_GERAL["acomp.rondas"][2](poc)
    rd = P.montar("", list(us.values()))["rondas"]
    assert (rd["usinas"], rd["sem_7"], rd["nunca"]) == (4, 2, 1)
    assert {x["usina"] for x in rd["linhas"]} == {"Altair", "Brodowski 1", "Coração 1", "Poconé 1"}
    so_e1 = ME.rondas_do_tecnico([poc, bsb])
    assert (so_e1["sem_ronda"], so_e1["lista"], so_e1["texto"], so_e1["tom"]) == (0, [], "sem cobrança de ronda", "neutro")
    assert ME.rondas_do_tecnico([tho])["sem_ronda"] == 1
    from nexus.emails import fontes
    html, tem = fontes.pendencias(list(us.values()), "http://nexus.test/painel")
    assert tem and "Usinas sem ronda há 7 dias ou mais (2)" in html
    assert "Poconé 1" in html and html.count("Poconé") == html.count("Poconé 1") and "Brasília" not in html


def test_a_nota_do_gerencial_tira_a_ronda_da_e1_e_cobra_a_da_thopen():
    def rotinas(cobrada, atual, m):
        u = {"ronda_dias": 30, "nunca_rondada": False, "ronda_cobrada": cobrada, "os_abertas": 0}
        nota = G.nota_do_contrato(None, {"meta": 95.0, **m}, u, atual, 4)
        return next(i for i in nota["itens"] if i["nome"] == "Rotinas")
    e1_vigente, thopen_vigente = rotinas(False, True, {}), rotinas(True, True, {})
    assert e1_vigente["nota"] is None and "não cobrada" in e1_vigente["mediu"]
    assert thopen_vigente["nota"] == 0                       # 23 dias além dos 7, cada um tira 10
    e1_fechado, thopen_fechado = rotinas(False, False, {"rondas": 0}), rotinas(True, False, {"rondas": 0})
    assert e1_fechado["nota"] is None and e1_fechado["mediu"] == "A ronda não é cobrada nesta usina."
    assert thopen_fechado["nota"] == 0


def test_o_epi_e_a_regua_de_7_dias_nao_mudam(e1):
    from nexus.hseq import epi
    assert epi.DIAS_SEM_VERIFICAR == visao.DIAS_SEM_RONDA_ALERTA == 7
    luvas = {u["usina"]: u for u in epi.luvas().dados["usinas"]}
    # a luva da E1 continua cobrada: a usina segue na conta, sem verificação
    assert luvas["Poconé"]["mobilizada"] and luvas["Poconé"]["situacao"] == "sem_verificacao"
    assert luvas["Brasília"]["situacao"] == "sem_verificacao"


def test_a_tela_de_rondas_sem_a_e1_no_sem_ronda_e_com_o_historico_dela(e1, logado):
    html = logado.get("/t/campo/rondas?cob=atrasadas").get_data(as_text=True)
    sem = html[html.index("<h2>Sem ronda</h2>"):]
    sem = sem[:sem.index("</table>")]
    assert "2 de 4 usinas de ronda cobrada" in sem and ">Poconé 1</a>" in sem and ">Poconé</a>" not in sem
    assert ">Brasília</a>" not in sem
    # o cliente sem cobrança segue no filtro, e a faixa diz que não há cobertura para ele
    cli = logado.get("/t/campo/rondas?cliente=E1").get_data(as_text=True)
    assert "sem cobrança de ronda" in cli and re.search(r'<option value="E1"', cli)
    # o histórico da usina da E1, com a ronda feita
    hist = logado.get("/t/campo/rondas/usina/6")
    assert hist.status_code == 200 and "Poconé" in hist.get_data(as_text=True) and "910" in hist.get_data(as_text=True)
