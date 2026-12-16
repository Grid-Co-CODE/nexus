"""A vigência da fonte na geração em linhas (16/12/2026): a usina que troca de base (do BD_Thopen para o BD_Performance)
tem a geração de cada dia vinda de UMA fonte. Caso real: as 9 usinas que saíram da operação da Thopen em dezembro/2026
passaram a ter aba no BD_Performance com o mesmo nome, e as duas bases trazem os mesmos dias de dezembro. Ligada a aba
nova, `copias` desligaria as DUAS abas (a usina perderia a geração inteira, histórico incluído) e, sem ela, dezembro
contaria em dobro pelo usina_id."""
from collections import Counter
from datetime import date

from nexus.dados import carga, catalogo
from nexus.dados import geracao as G

TH, PF = "BD_Thopen · aba", "BD_Performance · aba"
HOJE = date(2026, 12, 16)
VIG = (G.Vigencia("bd_thopen", frozenset({5}), None, date(2026, 11, 30), "teste"),
       G.Vigencia("bd_performance", frozenset({5}), date(2026, 12, 1), None, "teste"))


def _dia(d: date, base=100.0):
    return {"Data": d.isoformat(), "Inversor 1.1": base + d.day, "Inversor 1.2": base * 2 + d.day,
            "Multimedidor": base * 3 + d.day}


def _dias(de: date, ate: date):
    return [date.fromordinal(o) for o in range(de.toordinal(), ate.toordinal() + 1)]


def _fontes():
    """A aba velha (BD_Thopen) de 20/11 a 10/12 e a nova (BD_Performance) de 01/12 a 10/12, com os MESMOS números em
    dezembro (o que as duas bases tinham em 16/12/2026); uma terceira usina, sem vigência declarada, de controle."""
    velha = [_dia(d) for d in _dias(date(2026, 11, 20), date(2026, 12, 10))]
    nova = [_dia(d) for d in _dias(date(2026, 12, 1), date(2026, 12, 10))]
    outra = [_dia(d, 50.0) for d in _dias(date(2026, 11, 20), date(2026, 12, 10))]
    return {"bd_thopen": {"Usina A": velha, "Usina B": outra, "Aba solta": velha},
            "bd_performance": {"Usina A": nova}}


DP = [{"usina_id": 5, "sistema": TH, "chave_externa": "Usina A", "casou_por": "código"},
      {"usina_id": 5, "sistema": PF, "chave_externa": "Usina A", "casou_por": "manual (16/12)"},
      {"usina_id": 6, "sistema": TH, "chave_externa": "Usina B", "casou_por": "código"}]


def _linhas(t):
    cab, linhas = t[G.ABA_USINA]
    return [dict(zip(cab, l)) for l in linhas]


def test_fora_da_vigencia_dias_inclusivos_e_ponta_aberta():
    assert not G.fora_da_vigencia("bd_thopen", 5, date(2026, 11, 30), VIG)
    assert G.fora_da_vigencia("bd_thopen", 5, date(2026, 12, 1), VIG)
    assert not G.fora_da_vigencia("bd_performance", 5, date(2026, 12, 1), VIG)
    assert G.fora_da_vigencia("bd_performance", 5, date(2026, 11, 30), VIG)
    assert not G.fora_da_vigencia("bd_thopen", 6, date(2026, 12, 1), VIG)       # usina sem vigência: tudo vale
    assert not G.fora_da_vigencia("bd_thopen", None, date(2026, 12, 1), VIG)    # aba sem usina: nada a cortar
    # duas vigências da mesma fonte e usina: vale estar em qualquer uma (a usina que sai e volta)
    volta = VIG + (G.Vigencia("bd_thopen", frozenset({5}), date(2027, 3, 1), None, "voltou"),)
    assert G.fora_da_vigencia("bd_thopen", 5, date(2027, 2, 28), volta)
    assert not G.fora_da_vigencia("bd_thopen", 5, date(2027, 3, 1), volta)


def test_sem_a_vigencia_as_duas_abas_viram_copia_e_a_usina_perde_o_historico():
    """O risco que a vigência resolve, medido: a usina 5 fica sem nenhuma linha ligada, novembro incluído."""
    t, _i, rel = G.montar(_fontes(), DP, [], HOJE, "agora")
    ls = _linhas(t)
    assert rel["abas_copia"] == 2
    assert not [l for l in ls if l["usina_id"] == 5]
    assert {l["usina_motivo"] for l in ls if l["aba"] == "Usina A"} == {G.MOTIVO_COPIA}


def test_com_a_vigencia_nao_ha_copia_falsa_nem_dia_em_dobro():
    t, inv, rel = G.montar(_fontes(), DP, [], HOJE, "agora", vigencias=VIG)
    ls = _linhas(t)
    assert rel["abas_copia"] == 0
    da_5 = [l for l in ls if l["usina_id"] == 5]
    # cada dia da usina uma vez só: novembro do BD_Thopen, dezembro do BD_Performance
    assert max(Counter(l["data_id"] for l in da_5).values()) == 1
    assert {l["fonte"] for l in da_5 if l["data_id"] < 20261201} == {"bd_thopen"}
    assert {l["fonte"] for l in da_5 if l["data_id"] >= 20261201} == {"bd_performance"}
    assert len(da_5) == 21                                           # 20/11 a 10/12
    # o dezembro do BD_Thopen fica no fato, sem usina e com o motivo: a fonte tem, a usina não soma
    cortadas = [l for l in ls if l["fonte"] == "bd_thopen" and l["aba"] == "Usina A" and l["data_id"] >= 20261201]
    assert len(cortadas) == 10
    assert {(l["usina_id"], l["usina_ligada_por"], l["usina_motivo"]) for l in cortadas} == {
        (None, None, G.MOTIVO_FORA_DA_VIGENCIA)}
    # o inversor × dia segue o mesmo corte
    i = {c: G.CAB_INVERSOR_DIA.index(c) for c in ("usina_id", "fonte", "data_id")}
    assert not [r for r in inv if r[i["usina_id"]] == 5 and r[i["fonte"]] == "bd_thopen" and r[i["data_id"]] >= 20261201]
    assert len([r for r in inv if r[i["usina_id"]] == 5 and r[i["data_id"]] >= 20261201]) == 20      # 10 dias × 2
    # a conta diz quanto foi cortado, e o corte não pesa na régua dos 98%
    assert rel["contagens"]["dia_fora_da_vigencia"] == 10
    assert rel["linhas_sem_usina_por_motivo"][G.MOTIVO_FORA_DA_VIGENCIA] == 10
    assert G.MOTIVO_FORA_DA_VIGENCIA not in rel["abas_sem_usina_por_motivo"]
    q = dict(zip(*[t["qualidade"][0], t["qualidade"][1][0]]))
    assert "Usina A" not in str(q["sem_usina_exemplos"])


def test_a_vigencia_nao_mexe_em_outra_usina_nem_em_aba_sem_usina_e_a_aba_nao_encolhe():
    sem, _i, _r = G.montar(_fontes(), DP, [], HOJE, "agora")
    com, _i, _r = G.montar(_fontes(), DP, [], HOJE, "agora", vigencias=VIG)
    a, b = _linhas(sem), _linhas(com)
    assert [l for l in a if l["aba"] in ("Usina B", "Aba solta")] == [l for l in b if l["aba"] in ("Usina B", "Aba solta")]
    # a aba cortada tem os mesmos dias no fato (sem usina nos de fora): a carga seguinte não a vê encolher
    assert G.encolhidas(G.dias_por_aba(sem[G.ABA_USINA][1]), G.dias_por_aba(com[G.ABA_USINA][1])) == []


def test_o_catalogo_declara_a_vigencia_das_9_usinas():
    ids = {4, 72, 108, 109, 110, 123, 124, 128, 130}
    por_fonte = {v.fonte: v for v in catalogo.VIGENCIA_DA_FONTE}
    assert set(por_fonte) == {"bd_thopen", "bd_performance"}
    assert por_fonte["bd_thopen"].usinas == ids and por_fonte["bd_thopen"].ate == date(2026, 11, 30)
    assert por_fonte["bd_thopen"].de is None
    assert por_fonte["bd_performance"].usinas == ids and por_fonte["bd_performance"].de == date(2026, 12, 1)
    assert por_fonte["bd_performance"].ate is None
    assert all(v.porque for v in catalogo.VIGENCIA_DA_FONTE)
    assert all(v.fonte in G.FONTES for v in catalogo.VIGENCIA_DA_FONTE)


def test_a_carga_monta_com_a_vigencia_do_catalogo(monkeypatch):
    class Leitor:
        atualizado = {}

        def __init__(self, base, sessao):
            pass

        def abas(self, livro):
            return {}

        def ler(self, livro, aba):
            return []

    pegou = {}

    def montar(*a, **kw):
        pegou.update(kw)
        return {}, [], {}

    monkeypatch.setattr(carga, "_Leitor", Leitor)
    monkeypatch.setattr(carga.geracao, "montar", montar)
    carga.montar_geracao({"GRIDCO_DB_API": "http://banco.test"}, object(), apelidos=[])
    assert pegou["vigencias"] is catalogo.VIGENCIA_DA_FONTE
