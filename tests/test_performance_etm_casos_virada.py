"""A virada dos casos de ETM (spec 9; Levi, 03/12/2026: "Toda usina com OS de ETM na história ganha o seu caso [...] para
nada sumir com a saída do Histórico"): o plano (puro) sobre a cópia das OS de ETM, as marcações por OS, a cópia das filhas
e a ligação OS → usina; o ensaio em planilha, que vai ao Levi ANTES de gravar; e a gravação, uma vez só, que o
`casos.montar` lê de volta no estado do plano.

Banco de mentira (`pg_falso`), Fracttal dublado (`os_equipe.filhas`, `leitura._reler`) e ligação de mentira ("Alfa" → 1,
"Beta" → 2, "Gama" → 3, "Delta" → 4, "Teta" → 5; o resto não liga). As marcações vêm no formato do `marcas.estado`,
chaveadas pelo `wid` da OS (o `os_id` que o `marcas._evento` grava é o id do Fracttal, não o nº). Nenhuma usina, cliente
ou pessoa real."""
import io
import time
from datetime import datetime, timezone

import pytest
from openpyxl import load_workbook

from etm_casos_apoio import BRT, os_
from test_engenharia_etm import banco  # noqa: F401
from nexus.engenharia import acompanhamento as AC
from nexus.engenharia import os_equipe
from nexus.performance.etm import casos as C
from nexus.performance.etm import filhas, leitura, livro, retrato, virada

USINAS = {"Alfa": 1, "Beta": 2, "Gama": 3, "Delta": 4, "Teta": 5}
NOMES = {uid: f"Usina {nome}" for nome, uid in USINAS.items()}


def _liga(o) -> tuple:
    for nome, uid in USINAS.items():
        if f"Usina {nome} " in o["usina"]:
            return uid, "de-para do Fracttal"
    return None, None


def _os(folio, usina, wid, status, fim=""):
    # `fim_iso` só com o dia, como o `os_equipe._cartao` grava
    return os_(folio, usina=f"Cliente X - Usina {usina} - MG", wid=wid, status=status, fim=fim,
               criada="2026-11-01T08:00")


def _aberta(folio, usina, wid):
    return _os(folio, usina, wid, "Em Processo")


def _concluida(folio, usina, wid, fim="2026-11-20"):
    return _os(folio, usina, wid, "Concluída", fim)


def _cancelada(folio, usina, wid, fim=""):
    return _os(folio, usina, wid, "Cancelada", fim)


def _marca(*, diagnostico=False, finalizado=False, acompanhamento=False) -> dict:
    """Uma OS no formato do `marcas.estado` (só as chaves que a virada lê)."""
    q = datetime(2026, 11, 21, 12, tzinfo=timezone.utc)
    return {"diagnostico_id": 1 if diagnostico else None, "diagnostico_em": q if diagnostico else None,
            "acompanhamento": acompanhamento, "finalizado": finalizado, "finalizado_em": q if finalizado else None}


def _plano(oss, marcas=None, filhas_=None):
    return virada.planejar(oss, marcas or {}, filhas_ or {}, _liga)


def _caso(plano, uid) -> dict:
    return next(c for c in plano["casos"] if c["usina_id"] == uid)


def _valores(wb) -> str:
    return " ".join(str(v) for ws in wb for linha in ws.iter_rows(values_only=True) for v in linha if v is not None)


# ── o plano (spec 9) ──────────────────────────────────────────────────────────────────────────────────────────────────
def test_aberta_vira_aberto():
    plano = _plano([_aberta("18428", "Alfa", 501),
                    # a concluída da mesma usina fica fora do ciclo: no ciclo, só as abertas
                    _concluida("18400", "Alfa", 500)])
    c = _caso(plano, 1)
    assert (c["estado"], c["oss"], c["data_id_conclusao"]) == ("abe", ["18428"], None)
    assert "18428" in c["por"] and "aberta" in c["por"]
    assert plano["contas"] == {"abe": 1, "tra": 0, "con": 0, "res": 0} and plano["sem_ligacao"] == []


def test_aberta_com_filha_vira_tratamento():
    filha = os_("18450", criada="2026-11-12T08:00")
    plano = _plano([_aberta("18431", "Alfa", 502), _aberta("18428", "Alfa", 501),
                    # o "Criar OS filha" feito na própria ETM cai também na cópia de ETM: é filha, não outra OS pai
                    _aberta("18450", "Alfa", 601)], filhas_={"501": [filha]})
    c = _caso(plano, 1)
    assert (c["estado"], c["oss"], c["data_id_conclusao"]) == ("tra", ["18428", "18431"], None)
    assert "filha" in c["por"] and plano["sem_ligacao"] == []
    # sem filha na cópia, a mesma usina é só Aberto
    assert _caso(_plano([_aberta("18428", "Alfa", 501)], filhas_={"999": [filha]}), 1)["estado"] == "abe"


def test_concluida_sem_finalizado_vira_conferencia():
    oss = [_concluida("18300", "Beta", 701), _concluida("18301", "Beta", 702), _concluida("18302", "Beta", 703)]
    # pelo wid: a marcação chaveada pelo nº da OS ("18301") não encerraria nada
    marcas = {"702": _marca(finalizado=True), "703": _marca(diagnostico=True)}
    c = _caso(_plano(oss, marcas), 2)
    # só a que segue aberta para a Performance (sem o finalizado nem o diagnóstico) entra no ciclo
    assert (c["estado"], c["oss"], c["data_id_conclusao"]) == ("con", ["18300"], None)
    assert "18300" in c["por"]
    assert _caso(_plano(oss, {"18301": _marca(finalizado=True), "703": _marca(diagnostico=True)}), 2)["oss"] == \
        ["18300", "18301"]


def test_acompanhamento_sem_finalizado_vira_conferencia():
    oss = [_concluida("18310", "Beta", 711), _concluida("18320", "Gama", 721)]
    marcas = {"711": _marca(diagnostico=True, acompanhamento=True),                  # diagnóstico, mas em acompanhamento
              "721": _marca(diagnostico=True, acompanhamento=True, finalizado=True)}  # acompanhamento já finalizado
    plano = _plano(oss, marcas)
    beta = _caso(plano, 2)
    assert (beta["estado"], beta["oss"]) == ("con", ["18310"]) and "acompanhamento" in beta["por"]
    assert _caso(plano, 3)["estado"] == "res"


def test_tudo_finalizado_vira_resolvido_com_a_data():
    oss = [_concluida("18330", "Delta", 731, fim="2026-11-10"), _concluida("18331", "Delta", 732, fim="2026-11-26"),
           _concluida("18332", "Delta", 733, fim="2026-11-18")]
    marcas = {"731": _marca(finalizado=True), "732": _marca(diagnostico=True), "733": _marca(finalizado=True)}
    c = _caso(_plano(oss, marcas), 4)
    assert (c["estado"], c["oss"], c["data_id_conclusao"]) == ("res", [], 20261126)
    assert "26/11/2026" in c["por"]
    assert _plano(oss, marcas)["contas"] == {"abe": 0, "tra": 0, "con": 0, "res": 1}


def test_cancelada_nao_conta_como_aberta():
    oss = [_concluida("18340", "Alfa", 741, fim="2026-11-20"), _cancelada("18341", "Alfa", 742, fim="2026-11-25"),
           # concluída aberta para a Performance e uma cancelada: Em conferência só com a concluída
           _concluida("18342", "Beta", 743), _cancelada("18343", "Beta", 744),
           # só canceladas: a usina tem OS de ETM na história e ganha o caso, Resolvido no dia da última
           _cancelada("18344", "Gama", 745, fim="2026-11-05"), _cancelada("18345", "Gama", 746, fim="2026-11-07")]
    plano = _plano(oss, {"741": _marca(finalizado=True)})
    alfa, beta, gama = (_caso(plano, u) for u in (1, 2, 3))
    # a data é a da última conclusão, não a do cancelamento depois dela
    assert (alfa["estado"], alfa["oss"], alfa["data_id_conclusao"]) == ("res", [], 20261120)
    assert (beta["estado"], beta["oss"]) == ("con", ["18342"])
    assert (gama["estado"], gama["oss"], gama["data_id_conclusao"]) == ("res", [], 20261107)
    assert "cancelada" in gama["por"]


def test_sem_ligacao_vai_para_a_aba_propria():
    plano = _plano([_aberta("18499", "Zeta", 799), _aberta("18428", "Alfa", 501)])
    assert plano["sem_ligacao"] == ["18499"] and [c["usina_id"] for c in plano["casos"]] == [1]
    wb = load_workbook(io.BytesIO(virada.planilha(plano, NOMES.get)))
    sem = list(wb["Sem ligação"].iter_rows(values_only=True))
    assert len(sem) == 2 and sem[1][0] == 18499 and "Usina Zeta" in sem[1][1]
    contas = {linha[0]: linha[1] for linha in wb["Contas"].iter_rows(min_row=2, values_only=True)}
    assert contas["OS sem ligação (não viram caso)"] == 1 and contas["Total de casos"] == 1


def test_planilha_abre_no_openpyxl():
    plano = _plano([_aberta("18428", "Alfa", 501), _concluida("18300", "Beta", 701),
                    _concluida("18330", "Delta", 731, fim="2026-11-26")], {"731": _marca(finalizado=True)})
    wb = load_workbook(io.BytesIO(virada.planilha(plano, NOMES.get)))
    assert wb.sheetnames == ["Casos", "Sem ligação", "Contas"]
    casos = list(wb["Casos"].iter_rows(values_only=True))
    assert casos[0] == ("Usina", "Estado", "OS no ciclo", "Data da conclusão", "Por quê", "usina_id")
    assert [linha[:4] for linha in casos[1:]] == [("Usina Alfa", "Aberto", "18428", None),
                                                  ("Usina Beta", "Em conferência", "18300", None),
                                                  ("Usina Delta", "Resolvido", None, datetime(2026, 11, 26))]
    assert [linha[5] for linha in casos[1:]] == [1, 2, 4] and all(linha[4] for linha in casos[1:])
    contas = list(wb["Contas"].iter_rows(values_only=True))
    assert contas == [("Estado", "Casos"), ("Aberto", 1), ("Em tratamento", 0), ("Em conferência", 1),
                      ("Resolvido", 1), ("Total de casos", 3), ("OS sem ligação (não viram caso)", 0)]
    # nenhum nome de pessoa (o responsável da OS, "Pessoa A", está na cópia do Fracttal)
    assert "Pessoa A" not in _valores(wb)


# ── a gravação ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _historia():
    """Uma usina em cada estado, com os dois casos do Task 4 que a dobra podia errar pela ordem da gravação: uma OS
    concluída e uma aberta (Aberto) e duas concluídas sem o finalizado (Em conferência)."""
    oss = [_concluida("18400", "Alfa", 500), _aberta("18428", "Alfa", 501),
           _concluida("18301", "Beta", 702), _concluida("18300", "Beta", 701),
           _aberta("18320", "Gama", 721),
           _concluida("18330", "Delta", 731, fim="2026-11-26"),
           _cancelada("18344", "Teta", 745, fim="2026-11-07"),
           _aberta("18499", "Zeta", 799)]
    return oss, {"731": _marca(finalizado=True)}, {"721": [os_("18450", criada="2026-11-12T08:00")]}


def test_gravar_e_montar_concordam(banco):  # noqa: F811
    oss, marcas, fil = _historia()
    plano = virada.planejar(oss, marcas, fil, _liga)
    assert {c["usina_id"]: c["estado"] for c in plano["casos"]} == {1: "abe", 2: "con", 3: "tra", 4: "res", 5: "res"}
    # o plano não depende da ordem da cópia
    assert virada.planejar(list(reversed(oss)), marcas, fil, _liga) == plano
    assert virada.gravar(plano) == 5
    eventos = livro._reler()["eventos"]
    assert sorted((e["evento"], C._folio(e.get("os_folio"))) for e in eventos if e["evento"] == "os_ligada") == \
        [("os_ligada", "18300"), ("os_ligada", "18301"), ("os_ligada", "18320"), ("os_ligada", "18428")]
    assert sum(e["evento"] == "migracao" for e in eventos) == 5
    # a virada é do sistema: sem pessoa e sem texto (regra 8), origem "migracao"
    assert all(e["origem"] == "migracao" and not e.get("pessoa_hmac") and not e.get("dados_cifrados") for e in eventos)
    assert {C._folio(e.get("os_id")) for e in eventos if e["evento"] == "os_ligada"} == {"501", "701", "702", "721"}
    casos, contas = C.montar(eventos, oss, fil, {}, _liga)
    assert set(casos) == {1, 2, 3, 4, 5} and contas["sem_ligacao"] == 1 and contas["ignorados"] == 0
    for p in plano["casos"]:
        c = casos[p["usina_id"]]
        assert (c.estado, c.atual.pais, c.atual.origem, len(c.ciclos)) == (p["estado"], p["oss"], "migracao", 1)
    assert casos[4].atual.resolvido_em == datetime(2026, 11, 26, tzinfo=BRT) and casos[4].atual.resolvido_por == "migracao"
    assert casos[3].atual.filhas == {"18320": ["18450"]}


def test_virada_nao_roda_duas_vezes(banco):  # noqa: F811
    assert virada.gravar(_plano([_aberta("18428", "Alfa", 501)])) == 1
    antes = livro._reler()["eventos"]
    dia = C._hora(antes[0]["registrado_em"], timezone.utc).astimezone(BRT).strftime("%d/%m")
    with pytest.raises(AC.Recusada, match=f"A virada já rodou em {dia}"):
        virada.gravar(_plano([_aberta("18428", "Alfa", 501)]))
    # nem um plano de outras usinas: a virada é uma vez só
    with pytest.raises(AC.Recusada, match="A virada já rodou"):
        virada.gravar(_plano([_aberta("18440", "Beta", 502)]))
    assert len(livro._reler()["eventos"]) == len(antes)


# ── a linha de comando (R13: provada aqui, sem Fracttal nem banco de verdade) ──────────────────────────────────────────
class _Ligador:
    def usina(self, texto, codigo):
        return _liga({"usina": texto or ""})


class _BaseFalsa:
    lig = _Ligador()

    def onde(self, uid, nome_da_fonte=""):
        return {"usina": NOMES.get(uid) or nome_da_fonte, "cliente": "Cliente X"}


@pytest.fixture
def linha(banco, monkeypatch):  # noqa: F811
    """A ferramenta com o Fracttal dublado: `leitura._reler` põe a cópia das OS; `os_equipe.filhas` responde por wid
    (`cai`: os wid que o Fracttal recusa)."""
    from ferramentas import etm_virada
    oss, _marcas, _fil = _historia()
    est = {"oss": oss, "filhas": {721: [os_("18450", criada="2026-11-12T08:00")]}, "cai": set(), "pedidos": []}

    def reler(app):
        leitura._EST.update(os=list(est["oss"]), etms={}, ts=time.time(), erro="", erro_setores="")

    def filhas_de(wid):
        est["pedidos"].append(wid)
        if wid in est["cai"]:
            raise RuntimeError("recusou")
        return list(est["filhas"].get(wid, []))
    monkeypatch.setattr(leitura, "_reler", reler)
    monkeypatch.setattr(os_equipe, "filhas", filhas_de)
    monkeypatch.setattr(retrato, "_base", _BaseFalsa)
    filhas.limpar()
    yield etm_virada, est
    filhas.limpar()
    leitura.limpar()


def test_linha_de_comando_ensaio_nao_grava_e_gravar_grava(app, linha, tmp_path):
    cli, est = linha
    saida = tmp_path / "ensaio.xlsx"
    rel = cli.rodar(app, ensaio=str(saida))
    # sem o finalizado nas marcações (o livro está vazio), a Delta também fica Em conferência
    assert rel["contas"] == {"abe": 1, "tra": 1, "con": 2, "res": 1} and rel["sem_ligacao"] == 1 and not rel["avisos"]
    assert sorted(est["pedidos"]) == [501, 721]                # as filhas só das OS abertas que ligam a uma usina
    assert load_workbook(saida).sheetnames == ["Casos", "Sem ligação", "Contas"]
    assert livro._reler()["eventos"] == []                      # o ensaio não grava nada no banco
    rel = cli.rodar(app, gravar=True)
    assert rel["gravados"] == 5
    assert sum(e["evento"] == "migracao" for e in livro._reler()["eventos"]) == 5


def test_linha_de_comando_nao_grava_com_aviso(app, linha, tmp_path):
    cli, est = linha
    est["cai"] = {721}                         # a filha da Gama não veio: o plano diria Aberto no lugar de Em tratamento
    rel = cli.rodar(app, ensaio=str(tmp_path / "ensaio.xlsx"))
    assert rel["avisos"] and (tmp_path / "ensaio.xlsx").exists()
    with pytest.raises(RuntimeError, match="aviso"):
        cli.rodar(app, gravar=True)
    assert livro._reler()["eventos"] == []
