"""O mesmo ativo com o código antigo e o de hoje (25/12/2026).

O caso: em 23/12/2026 o PCM padronizou os códigos do Fracttal para cliente-usina-número (11.539 ativos de 70 usinas num dia:
"ABC100-INVR1.1" virou "ZETA-ABC100-INVR1.1"). O número interno do ativo não muda, e é por ele que a base de equipamentos liga
os dois (`equipamento_atual_id`), sem regravar os fatos. Sem a ligação: a leitura da noite era recusada e a foto do banco parou;
11 dos 61 ativos com sinal sumiriam da Confiabilidade; e 1.334 colunas de geração perderiam o inversor. Usinas inventadas."""
import sys
import time
from datetime import datetime, timedelta, timezone

import pytest
from pg_falso import ApiPGFalsa
from test_campo_visao import _aba

from nexus.dados import equipamento as eq
from nexus.engenharia import acompanhamento as A
from nexus.engenharia import confiabilidade as C
from nexus.engenharia import fmea as F
from nexus.torres.oscreator import ponte

if ponte.RAIZ_CLONE not in sys.path:
    sys.path.append(ponte.RAIZ_CLONE)

import ativos_central as AC  # noqa: E402
import ativos_leitor as AL  # noqa: E402

USINAS = [{"usina_id": 1, "codigo": "ZETA-ABC100", "excluido": None}]
ANTIGO, NOVO = "ABC100-INVR1.1", "ZETA-ABC100-INVR1.1"


def _f(item, codigo, fora=None, foto="2026-09-22", tipo="INVR"):
    return dict(zip(eq.CAB_FOTO, [item, codigo, "Inversor 1.1", 7, tipo, foto, 2, None, fora]))


def _dim(foto, fontes=None):
    return {m[1]: dict(zip(eq.CAB_DIM, m)) for m in eq.membros(foto, fontes or {}, USINAS)}


RENOMEADO = [_f(11, ANTIGO, fora=20261225, foto="2026-12-25"), _f(11, NOVO, foto="2026-12-25"),
             _f(12, "ZETA-ABC100-INVR1.2")]


# ── a base de equipamentos ───────────────────────────────────────────────────────────────────────────────────────────
def test_o_codigo_antigo_aponta_para_o_de_hoje_e_os_ids_nao_mudam():
    d = _dim(RENOMEADO, {"pt": [ANTIGO, "ABC100-INVR9.9"]})
    assert eq.CAB_DIM[-1] == "equipamento_atual_id"                       # coluna nova só no fim: o livro é para sempre
    assert d[ANTIGO]["equipamento_id"] == eq.equipamento_id(ANTIGO)       # o fato gravado com ele continua ligado
    assert d[ANTIGO]["equipamento_atual_id"] == eq.equipamento_id(NOVO) == d[NOVO]["equipamento_atual_id"]
    for c in ("ZETA-ABC100-INVR1.2", "ABC100-INVR9.9"):                   # sem troca, e o que nunca esteve no Fracttal
        assert d[c]["equipamento_atual_id"] == d[c]["equipamento_id"]
    assert eq.codigos_de_hoje(list(d.values())) == {ANTIGO: NOVO}
    # a dimensão gravada antes de 25/12 não tem a coluna: cada código segue valendo por si
    assert eq.codigos_de_hoje([{k: v for k, v in x.items() if k != "equipamento_atual_id"} for x in d.values()]) == {}


def test_o_codigo_que_hoje_e_de_outro_ativo_nao_liga():
    """O item 11 era o INVR1.1 e virou o INVR1.2; o código velho passou para o item 13: quem o tem hoje é o 13."""
    d = _dim([_f(11, "ZETA-ABC100-INVR1.1", fora=20261225), _f(11, "ZETA-ABC100-INVR1.2"), _f(13, "ZETA-ABC100-INVR1.1")])
    assert all(x["equipamento_atual_id"] == x["equipamento_id"] for x in d.values())


def test_o_ativo_que_saiu_inteiro_fica_com_o_ultimo_codigo():
    d = _dim([_f(11, "ZETA-ABC100-INVR1.1", fora=20261101), _f(11, "OMG-ABC100-INVR1.1", fora=20261220)])
    assert {x["equipamento_atual_id"] for x in d.values()} == {eq.equipamento_id("OMG-ABC100-INVR1.1")}


def test_a_usina_que_trocou_de_cliente_leva_os_ativos_dela():
    """O Registro tem ZETA-ABC100 e o Fracttal passou para OMG-ABC100: o ativo é o mesmo, a usina também. O INVR1.2 nasceu
    já com o código novo e vai junto, pela prova dos outros. Antes eles ficavam sem usina (697 ativos em 25/12/2026)."""
    foto = [_f(11, "ZETA-ABC100-INVR1.1", fora=20261225), _f(11, "OMG-ABC100-INVR1.1"), _f(12, "OMG-ABC100-INVR1.2")]
    d = _dim(foto)
    assert {c: x["usina_id"] for c, x in d.items()} == dict.fromkeys(d, 1) and len(d) == 3
    assert d["OMG-ABC100-INVR1.2"]["usina_ligada_por"] == eq.MESMO_ATIVO and d["OMG-ABC100-INVR1.2"]["motivo_sem_usina"] is None
    assert d["ZETA-ABC100-INVR1.1"]["usina_ligada_por"] == eq.CHEIO
    # o Registro corrigido depois: o código antigo é que passa a ter o prefixo de outro cliente, e segue na usina
    d = {m[1]: m[3] for m in eq.membros(foto, {}, [{"usina_id": 1, "codigo": "OMG-ABC100", "excluido": None}])}
    assert set(d.values()) == {1}


def test_sem_a_prova_o_prefixo_de_outro_cliente_nao_liga():
    d = _dim([_f(12, "OMG-ABC100-INVR1.2"), _f(11, "ZETA-ABC100-INVR1.1")])          # dois ativos: nada prova que é a mesma usina
    assert d["OMG-ABC100-INVR1.2"]["usina_id"] is None and d["OMG-ABC100-INVR1.2"]["motivo_sem_usina"] == eq.PREFIXO_DIFERENTE
    # o ativo que mudou de USINA (peça levada para outra) também não leva a usina de antes
    d = _dim([_f(11, "ZETA-ABC100-INVR1.1", fora=20261225), _f(11, "OMG-XYZ200-INVR1.1")])
    assert d["OMG-XYZ200-INVR1.1"]["usina_id"] is None


def test_a_coluna_da_geracao_segue_no_mesmo_id():
    """O inversor com o código antigo e o novo é um só, e o dia gravado continua com o ID que já tinha."""
    col = [{"livro": "bd_performance", "aba": "ABC100", "coluna": "Inversor 1.1", "usina_id": 1}]
    conta = {}
    antes = eq.apelidos([], [], col, eq.membros([_f(11, ANTIGO)], {}, [dict(USINAS[0], codigo="ABC100")]), {})
    depois = eq.apelidos([], [], col, eq.membros(RENOMEADO, {}, USINAS), conta)
    assert [a[0] for a in antes] == [a[0] for a in depois] == [eq.equipamento_id(ANTIGO)]
    assert not conta["BD_Performance · coluna"].get("2+ códigos do inversor")


def test_as_listas_da_usina_mostram_o_ativo_uma_vez():
    from nexus.cadastro import estrutura_usina as EU
    api = ApiPGFalsa()
    linhas = eq.membros(RENOMEADO, {}, USINAS)
    _aba(api, *EU.ABA_ATIVOS, [dict(zip(eq.CAB_DIM, l)) for l in linhas])
    EU._CACHE.pop("ativos", None)
    try:
        d = EU.dimensao("http://pg.falso", api)
        assert sorted(a["codigo"] for a in d["por_usina"][1]) == [NOVO, "ZETA-ABC100-INVR1.2"]
        assert {ANTIGO, NOVO} <= set(d["por_codigo"])                     # o que já foi gravado com o antigo segue valendo
    finally:
        EU._CACHE.pop("ativos", None)


# ── a leitura da noite ───────────────────────────────────────────────────────────────────────────────────────────────
def _r(i, code):
    return {"id": i, "code": code, "description": "Inversor", "cliente": "Zeta", "usina": "Zeta - Usina Alfa 1 - PA",
            "tipo": "Inversor", "id_parent": 1, "id_type_item": 2, "id_group_task": None, "path": ""}


@pytest.mark.parametrize("primeira", [False, True])
def test_a_troca_em_massa_nao_recusa_a_leitura(primeira):
    ref = {f"ABC100-INVR1.{i}": _r(i, f"ABC100-INVR1.{i}") for i in range(1, 41)}
    novos = [_r(i, f"ZETA-ABC100-INVR1.{i}") for i in range(1, 41)]
    medidas = {}
    vale, motivo, pct = AL.conferir_paridade(novos, ref, primeira=primeira, medidas=medidas)
    assert vale and pct == 100.0 and "40 com o código trocado" in motivo and medidas["renomeados"] == 40
    # o ativo que o catálogo não tem (outro código E outro número) segue recusando, e o renomeado de outra usina também
    assert not AL.conferir_paridade(novos + [_r(900 + i, f"X-{i}") for i in range(10)], ref, primeira=primeira)[0]
    assert not AL.conferir_paridade([dict(r, usina="Outra") for r in novos], ref, primeira=primeira)[0]


# ── a Confiabilidade, o acompanhamento e a FMEA ──────────────────────────────────────────────────────────────────────
AGORA = datetime(2026, 12, 28, 15, 0, tzinfo=timezone.utc)


def _os(cod, item, dias):
    cr = AGORA - timedelta(days=dias)
    return {"wo_folio": f"{item}-{dias}", "id_work_order": 100 + dias, "id_work_orders_tasks": f"{item}|{dias}", "code": cod,
            "id_item": item, "items_log_description": "Inversor 1.1 {" + cod + "}", "groups_1_description": "",
            "tasks_log_task_type_main": "Corretiva", "description": "Inversor desligado", "task_note": "",
            "creation_date": cr.isoformat(), "event_date": cr.isoformat(), "initial_date": cr.isoformat(),
            "final_date": (cr + timedelta(hours=3)).isoformat(), "task_status": "DONE"}


def _onde(texto, cod):
    return {"usina_id": 1, "usina": "Alfa", "cliente": "Zeta", "cluster": "", "uf": "PA", "equipe": "", "mobilizacao": None,
            "ligada_por": ""}


def test_as_falhas_de_antes_e_de_depois_sao_do_mesmo_ativo():
    d = C.calcular([_os(ANTIGO, 11, 20), _os(ANTIGO, 11, 12), _os(NOVO, 11, 2), _os(NOVO, 11, 1)], _onde, AGORA)
    (s,) = d["sinais"]
    assert (s["cod"], s["nFalha"], s["nivel"]) == (NOVO, 4, "critico")
    assert d["codigoHoje"] == {ANTIGO: NOVO} and len(d["falhasEm"][NOVO]) == 4 and list(d["porAtivo"]) == [NOVO]


def test_o_codigo_que_foi_de_dois_ativos_nao_traduz():
    linhas = [_os("X-INVR1", 21, 20), _os("X-INVR2", 21, 2), _os("X-INVR1", 22, 1)]
    d = C.calcular(linhas, _onde, AGORA)
    assert d["codigoHoje"] == {} and {k: len(v) for k, v in d["porAtivo"].items()} == {"X-INVR2": 2, "X-INVR1": 1}


ANA = {"email": "ana.lima@gridco.com.br", "nome": "Ana Lima"}
HOJE = {ANTIGO: NOVO}


@pytest.fixture
def banco(app):
    from nexus.cadastro.cifra import gerar_chave
    app.config.update(GRIDCO_DB_API="http://pg.falso", NEXUS_CHAVE_CADASTRO=gerar_chave(), NEXUS_PESSOA_HMAC="hmac-teste",
                      GRIDCO_SQL_TOKEN="tk")
    app.extensions["nexus_dados_sessao"] = api = ApiPGFalsa()
    A.limpar()
    with app.app_context():
        yield api
    A.limpar()
    app.extensions.pop("nexus_dados_sessao", None)


def test_o_ativo_pego_com_o_codigo_antigo_segue_acompanhado(banco):
    """Sem a tradução ele voltava a Ativos com sinal, sem dono, e quem o pegasse criaria outra OS no Fracttal."""
    ativo = {"cod": ANTIGO, "usina_id": 1, "usina_ligada_por": "", "nivel": "critico", "nFalha": 4, "n7": 2}
    A.pegar(ativo, ANA, pode=True)
    ev = A.ler(forcar=True)["eventos"]
    assert A.aberto_de(A.estado(ev), NOVO) is None
    for cod in (ANTIGO, NOVO):
        assert A.aberto_de(A.estado(ev, HOJE), cod, HOJE)["cod"] == NOVO
    with pytest.raises(A.Recusada):
        A.pegar(dict(ativo, cod=NOVO), ANA, pode=True, hoje=HOJE)
    assert ev[0]["codigo_ativo"] == ANTIGO                                # o livro não é regravado


def test_o_relatorio_emitido_com_o_codigo_antigo_e_do_ativo():
    rels = [{"ultima": {"cod": ANTIGO, "n": 1}}]
    assert list(F.por_ativo(rels, HOJE)) == [NOVO] and list(F.por_ativo(rels)) == [ANTIGO]


def test_a_nova_revisao_do_relatorio_aceita_o_codigo_de_hoje(banco):
    ativo = {"cod": ANTIGO, "nome": "Inversor 1.1", "usina": "Alfa", "usina_id": 1, "ligada_por": "", "nFalha": 4, "os": []}
    campos = {"modo_1": "Inversor desligado", "sev": "5", "det": "4"}
    F.limpar()
    r = F.emitir("fmea", ativo, campos, ANA, pode=True)
    with pytest.raises(F.Recusada, match="outro ativo"):
        F.emitir("fmea", dict(ativo, cod="ZETA-ABC100-INVR1.2"), campos, ANA, pode=True, de=r["numero"], hoje=HOJE)
    assert F.emitir("fmea", dict(ativo, cod=NOVO), campos, ANA, pode=True, de=r["numero"], hoje=HOJE)["revisao"] == 1


# ── o OS Creator: a usina que trocou de cliente ──────────────────────────────────────────────────────────────────────
@pytest.fixture
def catalogo():
    AC.reiniciar()
    AC.trocar([_r(1, "CGC-SAP100-INVR1.1"), _r(2, "CGC-SAP100-INVR1.2")], "rpc", lido_em=time.time())
    yield
    AC.ligar_antigos({})
    AC.reiniciar()


def test_a_os_da_usina_que_trocou_de_cliente_acha_o_ativo(catalogo):
    velho = "THPN-SAP100-INVR1.1"
    assert AC.registro(velho) is None                                     # a sigla do cliente mudou: só o número liga
    AC.ligar_antigos({velho: 1, "SAP100-INVR1.1": 1, "THPN-SAP100-INVR9.9": 99})
    assert AC.codigo_atual(velho) == "CGC-SAP100-INVR1.1" == AC.codigo_atual("SAP100-INVR1.1")
    assert AC.registro("THPN-SAP100-INVR9.9") is None                     # o ativo saiu do catálogo
    assert AC.codigos_da_os("CGC-SAP100-INVR1.1") == {"CGC-SAP100-INVR1.1", velho, "SAP100-INVR1.1"}
    assert AC.codigos_da_os("CGC-SAP100-INVR1.2") >= {"CGC-SAP100-INVR1.2"}


def test_a_volta_dos_chamados_entrega_os_codigos_antigos(catalogo):
    from nexus.torres.oscreator import chamados_abertos as CA
    api = ApiPGFalsa()
    usinas = [{"usina_id": 1, "codigo": "CGC-SAP100", "excluido": None}]
    linhas = eq.membros([_f(1, "THPN-SAP100-INVR1.1", fora=20261225), _f(1, "CGC-SAP100-INVR1.1"), _f(2, "CGC-SAP100-INVR1.2")],
                        {}, usinas)
    _aba(api, "nexus_equipamentos", "dim_equipamento", [dict(zip(eq.CAB_DIM, l)) for l in linhas])
    antes = CA._ESTADO["dim"]
    CA._ESTADO["dim"] = None
    try:
        d = CA.dimensao("http://pg.falso", api)
        assert d["THPN-SAP100-INVR1.1"][0] == eq.equipamento_id("THPN-SAP100-INVR1.1")   # o livro do App segue como está
        assert AC.codigo_atual("THPN-SAP100-INVR1.1") == "CGC-SAP100-INVR1.1"
    finally:
        CA._ESTADO["dim"] = antes
